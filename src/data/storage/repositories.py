"""Repository pattern for database queries.

Each repository class encapsulates queries for a specific domain.
All methods accept an optional session; if None, a new session is created.
"""

from datetime import date, datetime, timedelta
from typing import Optional

from sqlalchemy import func, select, text, and_, desc, or_, not_
from sqlalchemy.orm import Session

from src.data.storage.database import get_session
from src.data.storage.models import (
    Stock, StockDaily,
    Fund, FundDaily,
    Bond, BondDaily,
    Index as MarketIndex, IndexDaily,
    NorthboundFlow, NorthboundStock,
    MarginTrading,
    DragonTiger,
    NewsArticle, NewsSentiment,
    PolicyEvent,
    MarketRegime,
    StrategySignal,
    SectorPerformance,
    SimPortfolio, SimPosition, SimOrder, SimTrade, SimDailySnapshot,
    BacktestRun,
    AgentMemory,
    DailyBriefing,
    AgentDecision,
    TradingCalendar,
)


class BaseRepository:
    """Base repository with session management."""

    def __init__(self, session: Optional[Session] = None):
        self._session = session
        self._own_session = session is None

    @property
    def session(self) -> Session:
        if self._session is None:
            self._session = get_session()
        return self._session

    def close(self):
        if self._own_session and self._session:
            self._session.close()
            self._session = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


# ============================================================
# Market Data Repositories
# ============================================================

class StockRepo(BaseRepository):
    """Stock master data and daily prices."""

    def get_all(self, exclude_st: bool = True) -> list[Stock]:
        stmt = select(Stock)
        if exclude_st:
            # ⭐ 总账 #201：ST 按**名字前缀**判（那一列从不填充）。
            # ⚠ `coalesce` 是为了 NULL 名字不被 `NOT(...)` 顺手剔掉（`NULL LIKE …` 非真）。
            _nm = func.coalesce(Stock.name, "")
            stmt = stmt.where(not_(or_(
                _nm.like("ST%"), _nm.like("*ST%"), _nm.like("SST%"))))
        return list(self.session.execute(stmt).scalars().all())

    def get_by_code(self, code: str) -> Optional[Stock]:
        return self.session.get(Stock, code)

    def get_daily(self, code: str, start: date, end: date) -> list[StockDaily]:
        stmt = (
            select(StockDaily)
            .where(StockDaily.code == code)
            .where(StockDaily.date >= start)
            .where(StockDaily.date <= end)
            .order_by(StockDaily.date)
        )
        return list(self.session.execute(stmt).scalars().all())

    def get_latest_daily(self, code: str) -> Optional[StockDaily]:
        stmt = (
            select(StockDaily)
            .where(StockDaily.code == code)
            .order_by(StockDaily.date.desc())
            .limit(1)
        )
        return self.session.execute(stmt).scalars().first()

    def get_daily_by_date(self, d: date, limit: int = 5000) -> list[StockDaily]:
        """⚠ **不要用它做估值/市值类筛选**（#96）。

        `stock_daily` 的 `pe_ttm`/`pb`/`total_mv`/`circ_mv` 四列**全表 100% 为 NULL**
        （2026-09-19 13:04 实测：11,580,600 行，`count(pe_ttm)=count(pb)=count(total_mv)=0`），
        且本方法默认 `limit=5000` 会**截断**掉 6,879 的宇宙。
        全市场有值的日线在 `stock_daily_qfq` ⇒ 用 `get_daily_qfq_by_date()`。
        （保留本方法：`stock_daily` 仍是其他域的合法来源；见 work-style-tier-not-delete。）
        """
        stmt = (
            select(StockDaily)
            .where(StockDaily.date == d)
            .limit(limit)
        )
        return list(self.session.execute(stmt).scalars().all())

    # `stock_daily_qfq` **有 ORM 模型**（models.py 里没有它的类），故走 text() 只读 SELECT。
    # 列顺序即下游 dict 的键序，勿随意重排。
    _QFQ_SELECT = (
        "SELECT code, close, change_pct, volume, amount, turnover, "
        "pe_ttm, pb, total_mv, circ_mv FROM stock_daily_qfq WHERE date = :d"
    )

    def latest_qfq_date(self, on_or_before: Optional[date] = None) -> Optional[date]:
        """`stock_daily_qfq` 里 **≤ on_or_before** 的最近交易日；无则 None。

        为什么需要它：`analyze screen` 原写死 `date.today()` —— **周末/节假日/盘前**
        当天没有任何行 ⇒ 命令打印「No daily data」并**静默返回空**（与 #96 同一症状，
        根因不同：那个是读错表 + `or 0`，这个是**日期没落在交易日上**）。
        静默空结果与「筛出来就是 0 只」无法区分 ⇒ 必须回退到最近交易日**并把它打印出来**。
        """
        d = on_or_before or date.today()
        # ⚠ 走 `exec_driver_sql`（裸 DBAPI）而**不是** `text(...)`：`stock_daily_qfq.date`
        #   的存储形态在各写入路径间不统一（`2026-09-18` / `20260918` 两种历史都出现过），
        #   SQLAlchemy 一旦把该列推断成 Date 类型就会在结果侧挂 `str_to_date` 处理器，
        #   于 `20260918` 上直接抛 `TypeError: fromisoformat: argument must be str`。
        #   这里只要「字符串比大小」这一件事（两种形态都按字典序可比），不需要类型转换。
        row = self.session.connection().exec_driver_sql(
            "SELECT MAX(date) FROM stock_daily_qfq WHERE date <= ?", (d.isoformat(),)
        ).scalar()
        if row is None:
            return None
        if isinstance(row, datetime):
            return row.date()
        if isinstance(row, date):
            return row
        return date.fromisoformat(str(row)[:10])

    def get_daily_qfq_by_date(self, d: date) -> list[dict]:
        """某交易日的**全市场**日线（读 `stock_daily_qfq`）→ list[dict]。

        为什么读它（#96）: `stock_daily` 的四个估值列全表为 NULL（见 `get_daily_by_date`
        docstring），而全市场有值的日线在这里。

        **单位（逐股对账过，不是猜的）** —— 2026-09-19 13:2x 用
        `stocks.total_shares/float_shares × close` 反算:
            000001: total_shares×close/1e4 = 22,704,924.3  vs  total_mv = 22,704,924.294
            000001: float_shares×close/1e4 = 22,704,651.4  vs  circ_mv  = 22,704,651.45
            000001: volume/float_shares     = 0.004396      vs  turnover = 0.0044
        ⇒ `total_mv`/`circ_mv` = **万元**；`turnover` = **分数**（0.0044 = 0.44%）；
          `amount` = 元；`volume` = 股；`close` = 元。
        ⇒ 与 `src/analysis/screening.py` 的量纲约定**逐字一致**，调用方**不得再乘/除**。

        **缺失值语义**：源为 NULL 就回 `None`，**不填默认值**。⚠ 尤其**不要 `or 0`**:
        `pe_ttm=0` 会**通过** `min_pe=0`/`max_pe=100` 两道闸，把「亏损/异常」伪造成一个
        **真值**送进打分；而 NaN 比较恒 False ⇒ 被保守剔除（这才是要的语义）。
        ⚠ 2026-09-19 **订正**：本处原写「`_compute_composite_score` 里
        `rank(ascending=True)` 最低 ⇒ 被当成最便宜的排到第一」—— 那是**对 pandas 语义的
        误解**（`rank(pct=True, ascending=True)` 把 **1.0 给最大值**，即给贵的加分）。
        **结论不变**（伪造 0 就是错的），但理由已按实测订正，免得后人照错的理解改代码。

        **覆盖面（09-18 实测）**：6,879 行里 5,209 行有 `total_mv`（股票），
        1,670 行无（ETF —— 它们本就没有市值）⇒ **NULL 是正确语义，不是缺失**。
        """
        rows = self.session.execute(text(self._QFQ_SELECT), {"d": d})
        return [dict(r) for r in rows.mappings()]

    def get_qfq_ohlcv_window(self, end: date, trading_days: int = 120) -> list[dict]:
        """`[end 往前 N 个交易日, end]` 的**全市场** OHLCV 窗口 —— 供 MA/RSI 等指标计算。

        为什么按**交易日数**取而不是日历天数：均线/RSI 的周期单位都是「交易日」
        （MA60 = 最近 60 个交易日），按日历天取会在长假前后凑不够 60 根。

        为什么连 OHLCV 一起取、不只取 close：`technical._validate_df` 要求
        `date/open/high/low/close/volume` **六列齐全**，缺一即 raise。

        ⚠ 只取 ISO 形态的日期（`date LIKE '%-%'`）：该列历史上出现过 `20260918`
          形态，两种形态混在一起**按字符串排序会错位**（`-`=0x2D < `0`=0x30）；
          窗口内只取一种形态才可比。先取日期列表、再按 `IN` 取行，避免任何排序假设。
        """
        n = max(int(trading_days), 2)
        conn = self.session.connection()
        rows = conn.exec_driver_sql(
            "SELECT DISTINCT date FROM stock_daily_qfq "
            "WHERE date <= ? AND date LIKE '%-%' ORDER BY date DESC LIMIT ?",
            (end.isoformat(), n),
        ).fetchall()
        days = [r[0] for r in rows]
        if not days:
            return []
        ph = ",".join("?" * len(days))
        out = conn.exec_driver_sql(
            f"SELECT code, date, open, high, low, close, volume "
            f"FROM stock_daily_qfq WHERE date IN ({ph})",
            tuple(days),
        ).mappings()
        return [dict(r) for r in out]

    def upsert_daily(self, record: StockDaily) -> None:
        """Insert or update a daily stock record."""
        existing = self.session.execute(
            select(StockDaily).where(
                StockDaily.code == record.code,
                StockDaily.date == record.date,
            )
        ).scalars().first()
        if existing:
            for key, value in record.__dict__.items():
                if key not in ("_sa_instance_state", "id", "code", "date"):
                    setattr(existing, key, value)
        else:
            self.session.add(record)
        self.session.flush()  # Flush only — caller controls commit when batching

    def bulk_insert_daily(self, records: list[StockDaily]) -> int:
        """Bulk insert daily records. Returns count of inserted."""
        self.session.add_all(records)
        self.session.commit()
        return len(records)


class FundRepo(BaseRepository):
    """Fund master data and NAV."""

    def get_all(self) -> list[Fund]:
        return list(self.session.execute(select(Fund)).scalars().all())

    def get_by_code(self, code: str) -> Optional[Fund]:
        return self.session.get(Fund, code)

    def get_daily(self, code: str, start: date, end: date) -> list[FundDaily]:
        stmt = (
            select(FundDaily)
            .where(FundDaily.code == code)
            .where(FundDaily.date >= start)
            .where(FundDaily.date <= end)
            .order_by(FundDaily.date)
        )
        return list(self.session.execute(stmt).scalars().all())


class IndexRepo(BaseRepository):
    """Market indices."""

    def get_all(self) -> list[MarketIndex]:
        return list(self.session.execute(select(MarketIndex)).scalars().all())

    def get_daily(self, code: str, start: date, end: date) -> list[IndexDaily]:
        stmt = (
            select(IndexDaily)
            .where(IndexDaily.code == code)
            .where(IndexDaily.date >= start)
            .where(IndexDaily.date <= end)
            .order_by(IndexDaily.date)
        )
        return list(self.session.execute(stmt).scalars().all())

    def get_latest_date(self, code: str) -> Optional[date]:
        stmt = (
            select(func.max(IndexDaily.date))
            .where(IndexDaily.code == code)
        )
        return self.session.execute(stmt).scalar()


# ============================================================
# Money Flow Repositories
# ============================================================

class NorthboundRepo(BaseRepository):
    """Northbound fund flow."""

    def get_flow(self, start: date, end: date) -> list[NorthboundFlow]:
        stmt = (
            select(NorthboundFlow)
            .where(NorthboundFlow.date >= start)
            .where(NorthboundFlow.date <= end)
            .order_by(NorthboundFlow.date)
        )
        return list(self.session.execute(stmt).scalars().all())

    def get_latest_flow(self) -> Optional[NorthboundFlow]:
        stmt = (
            select(NorthboundFlow)
            .order_by(NorthboundFlow.date.desc())
            .limit(1)
        )
        return self.session.execute(stmt).scalars().first()

    def get_top_stocks(self, d: date, limit: int = 10) -> list[NorthboundStock]:
        stmt = (
            select(NorthboundStock)
            .where(NorthboundStock.date == d)
            .order_by(NorthboundStock.net_flow.desc())
            .limit(limit)
        )
        return list(self.session.execute(stmt).scalars().all())


class MarginRepo(BaseRepository):
    """Margin trading data."""

    def get_all(self, start: date, end: date) -> list[MarginTrading]:
        stmt = (
            select(MarginTrading)
            .where(MarginTrading.date >= start)
            .where(MarginTrading.date <= end)
            .order_by(MarginTrading.date)
        )
        return list(self.session.execute(stmt).scalars().all())


class DragonTigerRepo(BaseRepository):
    """Dragon tiger list."""

    def get_by_date(self, d: date) -> list[DragonTiger]:
        stmt = select(DragonTiger).where(DragonTiger.date == d)
        return list(self.session.execute(stmt).scalars().all())


# ============================================================
# News Repositories
# ============================================================

class NewsRepo(BaseRepository):
    """News articles and sentiment."""

    def get_recent(self, days: int = 7, limit: int = 100) -> list[NewsArticle]:
        from datetime import datetime, timedelta
        cutoff = datetime.now() - timedelta(days=days)
        stmt = (
            select(NewsArticle)
            .where(NewsArticle.publish_time >= cutoff)
            .order_by(NewsArticle.publish_time.desc())
            .limit(limit)
        )
        return list(self.session.execute(stmt).scalars().all())

    def add_article(self, article: NewsArticle) -> NewsArticle:
        """Insert a new article. Returns the article with id."""
        self.session.add(article)
        self.session.commit()
        return article

    def add_sentiment(self, sentiment: NewsSentiment) -> NewsSentiment:
        """Insert sentiment analysis result."""
        self.session.add(sentiment)
        self.session.commit()
        return sentiment

    def mark_analyzed(self, article_id: int) -> None:
        """Mark an article as analyzed."""
        article = self.session.get(NewsArticle, article_id)
        if article:
            article.is_analyzed = 1
            self.session.commit()

    def search(self, keyword: str, limit: int = 50) -> list[NewsArticle]:
        stmt = (
            select(NewsArticle)
            .where(
                (NewsArticle.title.contains(keyword))
                | (NewsArticle.content.contains(keyword))
            )
            .order_by(NewsArticle.publish_time.desc())
            .limit(limit)
        )
        return list(self.session.execute(stmt).scalars().all())

    def get_article_by_url(self, source: str, url: str) -> Optional[NewsArticle]:
        stmt = select(NewsArticle).where(
            and_(NewsArticle.source == source, NewsArticle.url == url)
        )
        return self.session.execute(stmt).scalars().first()


class PolicyRepo(BaseRepository):
    """Policy events."""

    def get_recent(self, days: int = 30) -> list[PolicyEvent]:
        from datetime import date, timedelta
        cutoff = date.today() - timedelta(days=days)
        stmt = (
            select(PolicyEvent)
            .where(PolicyEvent.publish_date >= cutoff)
            .order_by(PolicyEvent.publish_date.desc())
        )
        return list(self.session.execute(stmt).scalars().all())

    def get_by_department(self, department: str, limit: int = 50) -> list[PolicyEvent]:
        stmt = (
            select(PolicyEvent)
            .where(PolicyEvent.department == department)
            .order_by(PolicyEvent.publish_date.desc())
            .limit(limit)
        )
        return list(self.session.execute(stmt).scalars().all())


# ============================================================
# Simulation Repositories
# ============================================================

class PortfolioRepo(BaseRepository):
    """Simulated portfolio management."""

    def get_active(self) -> Optional[SimPortfolio]:
        stmt = select(SimPortfolio).where(SimPortfolio.is_active == 1)
        return self.session.execute(stmt).scalars().first()

    def get_positions(self, portfolio_id: int) -> list[SimPosition]:
        stmt = select(SimPosition).where(SimPosition.portfolio_id == portfolio_id)
        return list(self.session.execute(stmt).scalars().all())

    def get_position(self, portfolio_id: int, symbol: str) -> Optional[SimPosition]:
        stmt = select(SimPosition).where(
            and_(
                SimPosition.portfolio_id == portfolio_id,
                SimPosition.symbol == symbol,
            )
        )
        return self.session.execute(stmt).scalars().first()

    def get_snapshots(self, portfolio_id: int, start: date, end: date) -> list[SimDailySnapshot]:
        stmt = (
            select(SimDailySnapshot)
            .where(SimDailySnapshot.portfolio_id == portfolio_id)
            .where(SimDailySnapshot.date >= start)
            .where(SimDailySnapshot.date <= end)
            .order_by(SimDailySnapshot.date)
        )
        return list(self.session.execute(stmt).scalars().all())

    def create_portfolio(self, name: str, initial_capital: float) -> SimPortfolio:
        p = SimPortfolio(name=name, initial_capital=initial_capital, cash=initial_capital)
        self.session.add(p)
        self.session.commit()
        return p


class OrderRepo(BaseRepository):
    """Order management."""

    def get_pending_orders(self, portfolio_id: int) -> list[SimOrder]:
        stmt = select(SimOrder).where(
            and_(
                SimOrder.portfolio_id == portfolio_id,
                SimOrder.status == "PENDING",
            )
        )
        return list(self.session.execute(stmt).scalars().all())

    def create_order(self, order: SimOrder) -> SimOrder:
        self.session.add(order)
        self.session.commit()
        return order

    def update_status(self, order_id: int, status: str, **kwargs) -> None:
        order = self.session.get(SimOrder, order_id)
        if order:
            order.status = status
            for key, value in kwargs.items():
                setattr(order, key, value)
            self.session.commit()


# ============================================================
# Agent Repositories
# ============================================================

class MemoryRepo(BaseRepository):
    """Agent memory management."""

    def get_recent(self, limit: int = 50) -> list[AgentMemory]:
        stmt = (
            select(AgentMemory)
            .order_by(AgentMemory.created_at.desc())
            .limit(limit)
        )
        return list(self.session.execute(stmt).scalars().all())

    def get_by_category(self, category: str, limit: int = 20) -> list[AgentMemory]:
        stmt = (
            select(AgentMemory)
            .where(AgentMemory.category == category)
            .order_by(AgentMemory.importance.desc())
            .limit(limit)
        )
        return list(self.session.execute(stmt).scalars().all())

    def get_important(self, threshold: float = 0.6, limit: int = 100) -> list[AgentMemory]:
        stmt = (
            select(AgentMemory)
            .where(AgentMemory.importance >= threshold)
            .order_by(AgentMemory.importance.desc())
            .limit(limit)
        )
        return list(self.session.execute(stmt).scalars().all())

    def add_memory(self, memory: AgentMemory) -> AgentMemory:
        self.session.add(memory)
        self.session.commit()
        return memory

    def update_access(self, memory_id: int) -> None:
        memory = self.session.get(AgentMemory, memory_id)
        if memory:
            memory.access_count = (memory.access_count or 0) + 1
            memory.last_accessed = datetime.now()
            self.session.commit()


class BriefingRepo(BaseRepository):
    """Daily briefing."""

    def get_by_date(self, d: date) -> Optional[DailyBriefing]:
        stmt = select(DailyBriefing).where(DailyBriefing.date == d)
        return self.session.execute(stmt).scalars().first()

    def save_briefing(self, briefing: DailyBriefing) -> DailyBriefing:
        existing = self.get_by_date(briefing.date)
        if existing:
            for key, value in briefing.__dict__.items():
                if key not in ("_sa_instance_state", "id", "date"):
                    setattr(existing, key, value)
        else:
            self.session.add(briefing)
        self.session.commit()
        return existing or briefing
