"""
SQLAlchemy 2.0 ORM models for the Chinese Financial Market AI Agent system.

All 28 tables covering stocks, funds, bonds, indices, northbound flows,
margin trading, dragon tiger, news, policies, market regimes, strategy signals,
sector performance, simulation/backtest, agent memory, and trading calendar.
"""

from datetime import date, datetime, time
from typing import Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    Integer,
    LargeBinary,
    String,
    Text,
    Time,
    TypeDecorator,
    UniqueConstraint,
)
from sqlalchemy import Index as SAIndex
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _loose_date_parse(value) -> Optional[date]:
    """把 `date` / ISO 文本 / `YYYYMMDD`（**整数或文本**）统一成 `date`；认不出回 `None`。"""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, (bytes, bytearray)):
        value = value.decode("ascii", "ignore")
    if isinstance(value, int):
        value = str(value)
    if isinstance(value, str):
        s = value.strip()
        for fmt in ("%Y-%m-%d", "%Y%m%d", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S"):
            try:
                return datetime.strptime(s[:len(fmt) + 2].strip(), fmt).date()
            except ValueError:
                continue
    return None


class LooseDate(TypeDecorator):
    """`Date` 的**读取容错**版：同时接受 `date` / ISO 文本 / `YYYYMMDD`（**整数或文本**）。

    为什么需要（2026-09-19 实测, `finagent analyze screen` **直接崩**）:
      `stocks.list_date` / `stocks.delist_date` 在 ORM 里是 `Date`, 但库里**两种形态并存**:
        文本 ISO `'2020-07-27'`（正确） 与 **整数** `20260820`
        （**560** 行 `list_date` + **100** 行 `delist_date`, 全是 ETF 代码
         `159xxx`/`158xxx`/`510xxx` —— 某 ETF 采集器写进去的 `YYYYMMDD`）。
      SQLAlchemy 的 SQLite `Date` 结果处理器是 `datetime.date.fromisoformat(value)`
      ⇒ 遇到 `int` 抛 `TypeError: fromisoformat: argument must be str`。
      后果**不是**「返回空」而是**整条 ORM 读崩**:
        `StockRepo.get_all()` / `get_by_code('159001')` 全挂 ⇒ `analyze screen`
        **五个预设一个都跑不起来**（`get_all()` 是第一步）。

    影响面（已穷举，不是抽样）: 对全库所有表所有含 `date` 的列做
    `typeof(col)='integer'` 扫描 ⇒ **只有 `stocks` 这两列**有整数形态，别处没有。

    实现要点：**直接覆写 `result_processor`**。只覆写 `process_result_value` 是不够的 ——
    SQLAlchemy 的 SQLite 方言通过 `colspecs` 把 `Date` 映射成 `sqlite.DATE`，
    其 `str_to_date` 处理器会**先于**外层拿到值运行（实测 traceback:
    `type_api.py:2162 fixed_impl_processor` → `processors.str_to_date`）⇒ 整数还没到
    我的代码就抛了。覆写 `result_processor` 即**绕开**那层组合。
    DDL 仍由 `impl = Date` 生成 `DATE`（**无 schema 漂移**），绑定侧仍走 `Date` 的渲染
    ⇒ **本类只加读取容错，不改任何写行为**。

    ⚠ 解析不出来 ⇒ 回 `None`（=**未知**，不是伪造值）。当前 660 个标量值**全部**是
    可解析的 8 位整数（实测）⇒ 这条兜底在现网数据上**不触发**。
    """
    impl = Date
    cache_ok = True

    def result_processor(self, dialect, coltype):  # noqa: D102
        return _loose_date_parse


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""
    pass


# =============================================================================
# 1. Stock
# =============================================================================
class Stock(Base):
    __tablename__ = "stocks"

    code: Mapped[str] = mapped_column(String(16), primary_key=True, comment="Stock code")
    name: Mapped[str] = mapped_column(String(64), comment="Stock name")
    market: Mapped[str] = mapped_column(String(4), comment="Market: SH/SZ/BJ")
    industry_sw_l1: Mapped[Optional[str]] = mapped_column(String(64), comment="Shenwan Level 1 industry")
    industry_sw_l2: Mapped[Optional[str]] = mapped_column(String(64), comment="Shenwan Level 2 industry")
    industry_sw_l3: Mapped[Optional[str]] = mapped_column(String(64), comment="Shenwan Level 3 industry")
    area: Mapped[Optional[str]] = mapped_column(String(32), comment="Registration region (province), from tushare stock_basic")
    # ⚠ `LooseDate` 而非 `Date`：库里两列同时存在 ISO 文本与整数 `YYYYMMDD` 形态，
    #   用原生 `Date` 会让**任何** Stock 读取抛 TypeError（见 LooseDate docstring）。
    list_date: Mapped[Optional[date]] = mapped_column(LooseDate, comment="Listing date")
    delist_date: Mapped[Optional[date]] = mapped_column(LooseDate, comment="Delisting date")
    is_st: Mapped[Optional[int]] = mapped_column(Integer, default=0, comment="ST status: 0=normal, 1=ST, 2=*ST")
    total_shares: Mapped[Optional[float]] = mapped_column(Float, comment="Total shares")
    float_shares: Mapped[Optional[float]] = mapped_column(Float, comment="Float shares")
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, comment="Last update time")

    def __repr__(self) -> str:
        return f"<Stock(code={self.code!r}, name={self.name!r}, market={self.market!r})>"


# =============================================================================
# 2. StockDaily
# =============================================================================
class StockDaily(Base):
    __tablename__ = "stock_daily"
    __table_args__ = (
        UniqueConstraint("code", "date", name="uq_stock_daily_code_date"),
        SAIndex("ix_stock_daily_date", "date"),
        SAIndex("ix_stock_daily_code_date", "code", "date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(16), comment="Stock code")
    date: Mapped[date] = mapped_column(Date, comment="Trading date")
    open: Mapped[Optional[float]] = mapped_column(Float, comment="Opening price")
    high: Mapped[Optional[float]] = mapped_column(Float, comment="Highest price")
    low: Mapped[Optional[float]] = mapped_column(Float, comment="Lowest price")
    close: Mapped[Optional[float]] = mapped_column(Float, comment="Closing price")
    pre_close: Mapped[Optional[float]] = mapped_column(Float, comment="Previous closing price")
    volume: Mapped[Optional[float]] = mapped_column(Float, comment="Trading volume")
    amount: Mapped[Optional[float]] = mapped_column(Float, comment="Trading amount")
    turnover: Mapped[Optional[float]] = mapped_column(Float, comment="Turnover rate")
    change_pct: Mapped[Optional[float]] = mapped_column(Float, comment="Change percentage")
    pe_ttm: Mapped[Optional[float]] = mapped_column(Float, comment="PE TTM")
    pb: Mapped[Optional[float]] = mapped_column(Float, comment="PB ratio")
    total_mv: Mapped[Optional[float]] = mapped_column(Float, comment="Total market value")
    circ_mv: Mapped[Optional[float]] = mapped_column(Float, comment="Circulating market value")
    amplitude: Mapped[Optional[float]] = mapped_column(Float, comment="Amplitude")
    limit_up: Mapped[Optional[float]] = mapped_column(Float, comment="Limit-up price")
    limit_down: Mapped[Optional[float]] = mapped_column(Float, comment="Limit-down price")

    def __repr__(self) -> str:
        return f"<StockDaily(code={self.code!r}, date={self.date!r})>"


# =============================================================================
# 3. Fund
# =============================================================================
class Fund(Base):
    __tablename__ = "funds"

    code: Mapped[str] = mapped_column(String(16), primary_key=True, comment="Fund code")
    name: Mapped[str] = mapped_column(String(128), comment="Fund name")
    fund_type: Mapped[str] = mapped_column(
        String(32),
        comment="Fund type: 股票型/混合型/债券型/货币型/指数型/ETF/LOF/QDII/FOF",
    )
    company: Mapped[Optional[str]] = mapped_column(String(128), comment="Fund company")
    manager: Mapped[Optional[str]] = mapped_column(String(64), comment="Fund manager")
    inception_date: Mapped[Optional[date]] = mapped_column(Date, comment="Inception date")
    benchmark: Mapped[Optional[str]] = mapped_column(String(128), comment="Benchmark index")
    risk_level: Mapped[Optional[str]] = mapped_column(String(16), comment="Risk level")
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, comment="Last update time")

    def __repr__(self) -> str:
        return f"<Fund(code={self.code!r}, name={self.name!r}, fund_type={self.fund_type!r})>"


# =============================================================================
# 4. FundDaily
# =============================================================================
class FundDaily(Base):
    __tablename__ = "fund_daily"
    __table_args__ = (
        UniqueConstraint("code", "date", name="uq_fund_daily_code_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(16), comment="Fund code")
    date: Mapped[date] = mapped_column(Date, comment="Trading date")
    nav: Mapped[Optional[float]] = mapped_column(Float, comment="Net asset value")
    acc_nav: Mapped[Optional[float]] = mapped_column(Float, comment="Accumulated NAV")
    daily_return: Mapped[Optional[float]] = mapped_column(Float, comment="Daily return")
    total_assets: Mapped[Optional[float]] = mapped_column(Float, comment="Total assets")
    fund_size: Mapped[Optional[float]] = mapped_column(Float, comment="Fund size")
    subscription: Mapped[Optional[float]] = mapped_column(Float, comment="Subscription amount")
    redemption: Mapped[Optional[float]] = mapped_column(Float, comment="Redemption amount")

    def __repr__(self) -> str:
        return f"<FundDaily(code={self.code!r}, date={self.date!r})>"


# =============================================================================
# 5. Bond
# =============================================================================
class Bond(Base):
    __tablename__ = "bonds"

    code: Mapped[str] = mapped_column(String(16), primary_key=True, comment="Bond code")
    name: Mapped[str] = mapped_column(String(128), comment="Bond name")
    bond_type: Mapped[str] = mapped_column(
        String(32),
        comment="Bond type: 国债/企业债/可转债/地方债/金融债",
    )
    issuer: Mapped[Optional[str]] = mapped_column(String(128), comment="Issuer")
    issue_date: Mapped[Optional[date]] = mapped_column(Date, comment="Issue date")
    maturity_date: Mapped[Optional[date]] = mapped_column(Date, comment="Maturity date")
    coupon_rate: Mapped[Optional[float]] = mapped_column(Float, comment="Coupon rate")
    par_value: Mapped[Optional[float]] = mapped_column(Float, default=100.0, comment="Par value")
    rating: Mapped[Optional[str]] = mapped_column(String(16), comment="Credit rating")
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, comment="Last update time")

    def __repr__(self) -> str:
        return f"<Bond(code={self.code!r}, name={self.name!r}, bond_type={self.bond_type!r})>"


# =============================================================================
# 6. BondDaily
# =============================================================================
class BondDaily(Base):
    __tablename__ = "bond_daily"
    __table_args__ = (
        UniqueConstraint("code", "date", name="uq_bond_daily_code_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(16), comment="Bond code")
    date: Mapped[date] = mapped_column(Date, comment="Trading date")
    close: Mapped[Optional[float]] = mapped_column(Float, comment="Closing price")
    ytm: Mapped[Optional[float]] = mapped_column(Float, comment="Yield to maturity")
    volume: Mapped[Optional[float]] = mapped_column(Float, comment="Trading volume")
    change_pct: Mapped[Optional[float]] = mapped_column(Float, comment="Change percentage")

    def __repr__(self) -> str:
        return f"<BondDaily(code={self.code!r}, date={self.date!r})>"


# =============================================================================
# 7. Index (Market Index)
# =============================================================================
class Index(Base):
    __tablename__ = "market_indices"

    code: Mapped[str] = mapped_column(String(16), primary_key=True, comment="Index code, e.g. 000001 for 上证综指")
    name: Mapped[str] = mapped_column(String(128), comment="Index name")
    market: Mapped[Optional[str]] = mapped_column(String(4), comment="Market: SH/SZ/BJ")
    index_type: Mapped[Optional[str]] = mapped_column(String(32), comment="Index type")
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, comment="Last update time")

    def __repr__(self) -> str:
        return f"<Index(code={self.code!r}, name={self.name!r})>"


# =============================================================================
# 8. IndexDaily
# =============================================================================
class IndexDaily(Base):
    __tablename__ = "index_daily"
    __table_args__ = (
        UniqueConstraint("code", "date", name="uq_index_daily_code_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(16), comment="Index code")
    date: Mapped[date] = mapped_column(Date, comment="Trading date")
    open: Mapped[Optional[float]] = mapped_column(Float, comment="Opening value")
    high: Mapped[Optional[float]] = mapped_column(Float, comment="Highest value")
    low: Mapped[Optional[float]] = mapped_column(Float, comment="Lowest value")
    close: Mapped[Optional[float]] = mapped_column(Float, comment="Closing value")
    pre_close: Mapped[Optional[float]] = mapped_column(Float, comment="Previous closing value")
    volume: Mapped[Optional[float]] = mapped_column(Float, comment="Trading volume")
    amount: Mapped[Optional[float]] = mapped_column(Float, comment="Trading amount")
    change_pct: Mapped[Optional[float]] = mapped_column(Float, comment="Change percentage")
    pe: Mapped[Optional[float]] = mapped_column(Float, comment="PE ratio")
    pb: Mapped[Optional[float]] = mapped_column(Float, comment="PB ratio")

    def __repr__(self) -> str:
        return f"<IndexDaily(code={self.code!r}, date={self.date!r})>"


# =============================================================================
# 9. NorthboundFlow
# =============================================================================
class NorthboundFlow(Base):
    __tablename__ = "northbound_flow"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date: Mapped[date] = mapped_column(Date, unique=True, comment="Trading date")
    net_flow_rmb: Mapped[Optional[float]] = mapped_column(Float, comment="Net flow in RMB")
    buy_amount: Mapped[Optional[float]] = mapped_column(Float, comment="Buy amount")
    sell_amount: Mapped[Optional[float]] = mapped_column(Float, comment="Sell amount")
    cumulative: Mapped[Optional[float]] = mapped_column(Float, comment="Cumulative net flow")
    quota_balance: Mapped[Optional[float]] = mapped_column(Float, comment="Quota balance")
    sh_net: Mapped[Optional[float]] = mapped_column(Float, comment="Shanghai net flow")
    sz_net: Mapped[Optional[float]] = mapped_column(Float, comment="Shenzhen net flow")
    created_at: Mapped[Optional[datetime]] = mapped_column(DateTime, comment="Record creation time")

    def __repr__(self) -> str:
        return f"<NorthboundFlow(date={self.date!r}, net_flow_rmb={self.net_flow_rmb!r})>"


# =============================================================================
# 10. NorthboundStock
# =============================================================================
class NorthboundStock(Base):
    __tablename__ = "northbound_stock"
    __table_args__ = (
        UniqueConstraint("date", "code", name="uq_northbound_stock_date_code"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date: Mapped[date] = mapped_column(Date, comment="Trading date")
    code: Mapped[str] = mapped_column(String(16), comment="Stock code")
    name: Mapped[Optional[str]] = mapped_column(String(64), comment="Stock name")
    net_flow: Mapped[Optional[float]] = mapped_column(Float, comment="Net capital flow")
    hold_shares: Mapped[Optional[float]] = mapped_column(Float, comment="Shares held")
    hold_ratio: Mapped[Optional[float]] = mapped_column(Float, comment="Holding ratio")
    change_ratio: Mapped[Optional[float]] = mapped_column(Float, comment="Change ratio")

    def __repr__(self) -> str:
        return f"<NorthboundStock(date={self.date!r}, code={self.code!r})>"


# =============================================================================
# 11. MarginTrading
# =============================================================================
class MarginTrading(Base):
    __tablename__ = "margin_trading"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date: Mapped[date] = mapped_column(Date, unique=True, comment="Trading date")
    margin_balance: Mapped[Optional[float]] = mapped_column(Float, comment="Margin balance")
    margin_buy: Mapped[Optional[float]] = mapped_column(Float, comment="Margin buy amount")
    margin_repay: Mapped[Optional[float]] = mapped_column(Float, comment="Margin repayment")
    short_balance: Mapped[Optional[float]] = mapped_column(Float, comment="Short selling balance")
    short_sell: Mapped[Optional[float]] = mapped_column(Float, comment="Short sell amount")
    short_repay: Mapped[Optional[float]] = mapped_column(Float, comment="Short repayment")
    total_balance: Mapped[Optional[float]] = mapped_column(Float, comment="Total balance")
    created_at: Mapped[Optional[datetime]] = mapped_column(DateTime, comment="Record creation time")

    def __repr__(self) -> str:
        return f"<MarginTrading(date={self.date!r}, total_balance={self.total_balance!r})>"


# =============================================================================
# 12. DragonTiger
# =============================================================================
class DragonTiger(Base):
    __tablename__ = "dragon_tiger"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date: Mapped[date] = mapped_column(Date, comment="Trading date")
    code: Mapped[str] = mapped_column(String(16), comment="Stock code")
    name: Mapped[Optional[str]] = mapped_column(String(64), comment="Stock name")
    reason: Mapped[Optional[str]] = mapped_column(String(256), comment="Reason for listing")
    buy_amount: Mapped[Optional[float]] = mapped_column(Float, comment="Total buy amount")
    sell_amount: Mapped[Optional[float]] = mapped_column(Float, comment="Total sell amount")
    net_amount: Mapped[Optional[float]] = mapped_column(Float, comment="Net amount")
    turnover_today: Mapped[Optional[float]] = mapped_column(Float, comment="Today's turnover")
    close: Mapped[Optional[float]] = mapped_column(Float, comment="Closing price")
    change_pct: Mapped[Optional[float]] = mapped_column(Float, comment="Change percentage")
    detail_json: Mapped[Optional[str]] = mapped_column(Text, comment="Detail JSON")
    created_at: Mapped[Optional[datetime]] = mapped_column(DateTime, comment="Record creation time")

    def __repr__(self) -> str:
        return f"<DragonTiger(date={self.date!r}, code={self.code!r}, name={self.name!r})>"


# =============================================================================
# 13. NewsArticle
# =============================================================================
class NewsArticle(Base):
    __tablename__ = "news_articles"
    __table_args__ = (
        UniqueConstraint("source", "url", name="uq_news_articles_source_url"),
        SAIndex("ix_news_articles_publish_time", "publish_time"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source: Mapped[str] = mapped_column(String(64), comment="News source")
    title: Mapped[str] = mapped_column(String(512), comment="News title")
    content: Mapped[Optional[str]] = mapped_column(Text, comment="Full content")
    summary: Mapped[Optional[str]] = mapped_column(Text, comment="News summary")
    url: Mapped[str] = mapped_column(String(1024), default="", comment="Original URL")
    publish_time: Mapped[Optional[datetime]] = mapped_column(DateTime, comment="Publication time")
    crawl_time: Mapped[Optional[datetime]] = mapped_column(DateTime, comment="Crawl time")
    category: Mapped[Optional[str]] = mapped_column(String(64), comment="News category")
    tags_json: Mapped[Optional[str]] = mapped_column(Text, comment="Tags as JSON string")
    is_analyzed: Mapped[int] = mapped_column(Integer, default=0, comment="Whether sentiment analysis is done")

    # Relationships
    sentiment = relationship("NewsSentiment", backref="article", uselist=False,
                             primaryjoin="NewsArticle.id == foreign(NewsSentiment.article_id)",
                             viewonly=True)

    def __repr__(self) -> str:
        return f"<NewsArticle(id={self.id!r}, source={self.source!r}, title={self.title!r})>"


# =============================================================================
# 14. NewsSentiment
# =============================================================================
class NewsSentiment(Base):
    __tablename__ = "news_sentiments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    article_id: Mapped[int] = mapped_column(Integer, unique=True, comment="FK to news_articles.id")
    sentiment_score: Mapped[Optional[float]] = mapped_column(Float, comment="Sentiment score: -1 to 1")
    sentiment_label: Mapped[Optional[str]] = mapped_column(
        String(16), comment="Sentiment label: positive/neutral/negative"
    )
    keywords_json: Mapped[Optional[str]] = mapped_column(Text, comment="Keywords as JSON")
    entities_json: Mapped[Optional[str]] = mapped_column(Text, comment="Entities as JSON")
    market_impact: Mapped[Optional[float]] = mapped_column(Float, comment="Market impact score: 0 to 1")
    analyzed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, comment="Analysis time")

    def __repr__(self) -> str:
        return f"<NewsSentiment(article_id={self.article_id!r}, sentiment_label={self.sentiment_label!r})>"


# =============================================================================
# 15. PolicyEvent
# =============================================================================
class PolicyEvent(Base):
    __tablename__ = "policy_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(512), comment="Policy title")
    source: Mapped[Optional[str]] = mapped_column(String(128), comment="Source")
    department: Mapped[Optional[str]] = mapped_column(String(128), comment="Issuing department")
    publish_date: Mapped[Optional[date]] = mapped_column(Date, comment="Publish date")
    effective_date: Mapped[Optional[date]] = mapped_column(Date, comment="Effective date")
    category: Mapped[Optional[str]] = mapped_column(
        String(32),
        comment="Policy category: monetary/fiscal/regulatory/industrial/tax/trade",
    )
    summary: Mapped[Optional[str]] = mapped_column(Text, comment="Policy summary")
    impact_score: Mapped[float] = mapped_column(Float, default=0.0, comment="Market impact score")
    affected_sectors_json: Mapped[Optional[str]] = mapped_column(Text, comment="Affected sectors as JSON")
    affected_stocks_json: Mapped[Optional[str]] = mapped_column(Text, comment="Affected stocks as JSON")
    full_text: Mapped[Optional[str]] = mapped_column(Text, comment="Full policy text")
    url: Mapped[Optional[str]] = mapped_column(String(1024), comment="Source URL")
    created_at: Mapped[Optional[datetime]] = mapped_column(DateTime, comment="Record creation time")

    def __repr__(self) -> str:
        return f"<PolicyEvent(id={self.id!r}, title={self.title!r}, category={self.category!r})>"


# =============================================================================
# 16. MarketRegime
# =============================================================================
class MarketRegime(Base):
    """⚠ 死 ORM 模型(仅 schema, 无写入路径, 表恒空)。

    真实 regime 存 minute_bars.db 的 market_state_daily, 由
    analysis.market_breadth.write_market_state 每日写; 盘中使用
    replay.driver.get_current_regime 读上证指数日线 detect_regime。
    此表勿「修复」空表问题——它从未被接线, 见 replay/driver.py:92-94。
    """
    __tablename__ = "market_regimes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    start_date: Mapped[date] = mapped_column(Date, comment="Start date of regime")
    end_date: Mapped[Optional[date]] = mapped_column(Date, comment="End date of regime (null if ongoing)")
    regime: Mapped[str] = mapped_column(
        String(32),
        comment="Market regime: STRONG_BULL/WEAK_BULL/RANGING/WEAK_BEAR/STRONG_BEAR",
    )
    confidence: Mapped[Optional[float]] = mapped_column(Float, comment="Detection confidence")
    indicators_json: Mapped[Optional[str]] = mapped_column(Text, comment="Indicators as JSON")
    detected_at: Mapped[Optional[datetime]] = mapped_column(DateTime, comment="Detection time")

    def __repr__(self) -> str:
        return f"<MarketRegime(start_date={self.start_date!r}, regime={self.regime!r})>"


# =============================================================================
# 17. StrategySignal
# =============================================================================
class StrategySignal(Base):
    __tablename__ = "strategy_signals"
    __table_args__ = (
        UniqueConstraint("date", "symbol", "strategy_name", name="uq_strategy_signals_date_symbol_strategy"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date: Mapped[date] = mapped_column(Date, comment="Signal date")
    symbol: Mapped[str] = mapped_column(String(16), comment="Stock/fund/bond code")
    strategy_name: Mapped[str] = mapped_column(String(64), comment="Strategy name")
    signal_type: Mapped[str] = mapped_column(String(8), comment="Signal type: BUY/SELL/HOLD")
    strength: Mapped[Optional[float]] = mapped_column(Float, comment="Signal strength")
    confidence: Mapped[Optional[float]] = mapped_column(Float, comment="Signal confidence")
    reason: Mapped[Optional[str]] = mapped_column(Text, comment="Signal reason")
    params_json: Mapped[Optional[str]] = mapped_column(Text, comment="Strategy params as JSON")
    is_executed: Mapped[int] = mapped_column(Integer, default=0, comment="Whether executed")
    executed_trade_id: Mapped[Optional[int]] = mapped_column(Integer, comment="FK to sim_trades.id")
    created_at: Mapped[Optional[datetime]] = mapped_column(DateTime, comment="Creation time")

    def __repr__(self) -> str:
        return f"<StrategySignal(date={self.date!r}, symbol={self.symbol!r}, strategy_name={self.strategy_name!r}, signal_type={self.signal_type!r})>"


# =============================================================================
# 18. SectorPerformance
# =============================================================================
class SectorPerformance(Base):
    __tablename__ = "sector_performances"
    __table_args__ = (
        UniqueConstraint("date", "sector_code", name="uq_sector_performances_date_sector_code"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date: Mapped[date] = mapped_column(Date, comment="Trading date")
    sector_code: Mapped[str] = mapped_column(String(32), comment="Sector code")
    sector_name: Mapped[Optional[str]] = mapped_column(String(64), comment="Sector name")
    change_pct: Mapped[Optional[float]] = mapped_column(Float, comment="Change percentage")
    turnover: Mapped[Optional[float]] = mapped_column(Float, comment="Turnover")
    net_flow: Mapped[Optional[float]] = mapped_column(Float, comment="Net capital flow")
    strength_rank: Mapped[Optional[int]] = mapped_column(Integer, comment="Strength ranking")
    momentum_score: Mapped[Optional[float]] = mapped_column(Float, comment="Momentum score")

    def __repr__(self) -> str:
        return f"<SectorPerformance(date={self.date!r}, sector_code={self.sector_code!r}, sector_name={self.sector_name!r})>"


# =============================================================================
# 19. SimPortfolio
# =============================================================================
class SimPortfolio(Base):
    __tablename__ = "sim_portfolios"
    __table_args__ = (
        SAIndex("ix_sim_portfolios_name", "name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), comment="Portfolio name")
    initial_capital: Mapped[float] = mapped_column(Float, comment="Initial capital")
    cash: Mapped[float] = mapped_column(Float, comment="Available cash")
    commission_rate: Mapped[float] = mapped_column(Float, default=0.00025, comment="Commission rate")
    min_commission: Mapped[float] = mapped_column(Float, default=5.0, comment="Minimum commission")
    stamp_tax_rate: Mapped[float] = mapped_column(Float, default=0.0005, comment="Stamp tax rate")
    created_at: Mapped[Optional[datetime]] = mapped_column(DateTime, comment="Creation time")
    is_active: Mapped[int] = mapped_column(Integer, default=1, comment="Whether portfolio is active")

    def __repr__(self) -> str:
        return f"<SimPortfolio(id={self.id!r}, name={self.name!r}, is_active={self.is_active!r})>"


# =============================================================================
# 20. SimPosition
# =============================================================================
class SimPosition(Base):
    __tablename__ = "sim_positions"
    __table_args__ = (
        UniqueConstraint("portfolio_id", "symbol", name="uq_sim_positions_portfolio_symbol"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    portfolio_id: Mapped[int] = mapped_column(Integer, comment="FK to sim_portfolios.id")
    symbol: Mapped[str] = mapped_column(String(16), comment="Stock symbol")
    total_qty: Mapped[float] = mapped_column(Float, comment="Total quantity")
    available_qty: Mapped[float] = mapped_column(Float, comment="Available (sellable) quantity")
    avg_cost: Mapped[float] = mapped_column(Float, comment="Average cost per share")
    current_price: Mapped[Optional[float]] = mapped_column(Float, comment="Current market price")
    market_value: Mapped[Optional[float]] = mapped_column(Float, comment="Market value")
    unrealized_pnl: Mapped[float] = mapped_column(Float, default=0.0, comment="Unrealized P&L")
    realized_pnl: Mapped[float] = mapped_column(Float, default=0.0, comment="Realized P&L")
    total_dividend: Mapped[float] = mapped_column(Float, default=0.0, comment="Total dividend")
    holding_days: Mapped[int] = mapped_column(Integer, default=0, comment="Holding days")

    def __repr__(self) -> str:
        return f"<SimPosition(portfolio_id={self.portfolio_id!r}, symbol={self.symbol!r}, total_qty={self.total_qty!r})>"


# =============================================================================
# 21. SimOrder
# =============================================================================
class SimOrder(Base):
    __tablename__ = "sim_orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    portfolio_id: Mapped[int] = mapped_column(Integer, comment="FK to sim_portfolios.id")
    symbol: Mapped[str] = mapped_column(String(16), comment="Stock symbol")
    direction: Mapped[str] = mapped_column(String(4), comment="Order direction: BUY/SELL")
    order_type: Mapped[str] = mapped_column(
        String(16), comment="Order type: MARKET/LIMIT/STOP_LOSS/STOP_LIMIT"
    )
    quantity: Mapped[float] = mapped_column(Float, comment="Order quantity")
    limit_price: Mapped[Optional[float]] = mapped_column(Float, comment="Limit price (for limit orders)")
    status: Mapped[str] = mapped_column(
        String(16),
        default="PENDING",
        comment="Order status: PENDING/PARTIAL/FILLED/CANCELLED/REJECTED",
    )
    reason: Mapped[Optional[str]] = mapped_column(String(256), comment="Order reason")
    placed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, comment="Order placement time")
    filled_at: Mapped[Optional[datetime]] = mapped_column(DateTime, comment="Order fill time")
    fill_price: Mapped[Optional[float]] = mapped_column(Float, comment="Fill price (average)")
    filled_qty: Mapped[Optional[float]] = mapped_column(Float, comment="Filled quantity")
    strategy_id: Mapped[Optional[int]] = mapped_column(Integer, comment="Strategy ID that generated this order")
    signal_id: Mapped[Optional[int]] = mapped_column(Integer, comment="FK to strategy_signals.id")
    notes: Mapped[Optional[str]] = mapped_column(Text, comment="Additional notes")

    def __repr__(self) -> str:
        return f"<SimOrder(id={self.id!r}, portfolio_id={self.portfolio_id!r}, symbol={self.symbol!r}, direction={self.direction!r}, status={self.status!r})>"


# =============================================================================
# 22. SimTrade
# =============================================================================
class SimTrade(Base):
    __tablename__ = "sim_trades"
    __table_args__ = (
        SAIndex("ix_sim_trades_portfolio_executed", "portfolio_id", "executed_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(Integer, comment="FK to sim_orders.id")
    portfolio_id: Mapped[int] = mapped_column(Integer, comment="FK to sim_portfolios.id")
    symbol: Mapped[str] = mapped_column(String(16), comment="Stock symbol")
    direction: Mapped[str] = mapped_column(String(4), comment="Trade direction: BUY/SELL")
    quantity: Mapped[float] = mapped_column(Float, comment="Traded quantity")
    price: Mapped[float] = mapped_column(Float, comment="Execution price")
    amount: Mapped[float] = mapped_column(Float, comment="Trade amount (price * quantity)")
    commission: Mapped[float] = mapped_column(Float, comment="Commission fee")
    stamp_tax: Mapped[float] = mapped_column(Float, comment="Stamp tax")
    transfer_fee: Mapped[float] = mapped_column(Float, comment="Transfer fee")
    total_cost: Mapped[float] = mapped_column(Float, comment="Net cash flow (BUY=amount+fees, SELL=amount-fees)")
    executed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, comment="Execution time")

    def __repr__(self) -> str:
        return f"<SimTrade(id={self.id!r}, order_id={self.order_id!r}, symbol={self.symbol!r}, direction={self.direction!r})>"


# =============================================================================
# 23. SimDailySnapshot
# =============================================================================
class SimDailySnapshot(Base):
    __tablename__ = "sim_daily_snapshots"
    __table_args__ = (
        UniqueConstraint("portfolio_id", "date", name="uq_sim_daily_snapshots_portfolio_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    portfolio_id: Mapped[int] = mapped_column(Integer, comment="FK to sim_portfolios.id")
    date: Mapped[date] = mapped_column(Date, comment="Snapshot date")
    total_value: Mapped[float] = mapped_column(Float, comment="Total portfolio value")
    cash: Mapped[float] = mapped_column(Float, comment="Cash balance")
    positions_value: Mapped[float] = mapped_column(Float, comment="Total positions market value")
    daily_pnl: Mapped[float] = mapped_column(Float, default=0.0, comment="Daily P&L")
    cumulative_pnl: Mapped[float] = mapped_column(Float, default=0.0, comment="Cumulative P&L")
    daily_return: Mapped[Optional[float]] = mapped_column(Float, comment="Daily return rate")
    cumulative_return: Mapped[Optional[float]] = mapped_column(Float, comment="Cumulative return rate")
    sharpe_rolling: Mapped[Optional[float]] = mapped_column(Float, comment="Rolling Sharpe ratio")
    max_drawdown: Mapped[Optional[float]] = mapped_column(Float, comment="Maximum drawdown")
    num_positions: Mapped[Optional[int]] = mapped_column(Integer, comment="Number of positions")
    num_trades_today: Mapped[int] = mapped_column(Integer, default=0, comment="Number of trades today")
    turnover_rate: Mapped[Optional[float]] = mapped_column(Float, comment="Turnover rate")

    def __repr__(self) -> str:
        return f"<SimDailySnapshot(portfolio_id={self.portfolio_id!r}, date={self.date!r}, total_value={self.total_value!r})>"


# =============================================================================
# 24. BacktestRun
# =============================================================================
class BacktestRun(Base):
    __tablename__ = "backtest_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_name: Mapped[str] = mapped_column(String(128), comment="Run name")
    strategy_name: Mapped[str] = mapped_column(String(64), comment="Strategy name")
    start_date: Mapped[date] = mapped_column(Date, comment="Backtest start date")
    end_date: Mapped[date] = mapped_column(Date, comment="Backtest end date")
    initial_capital: Mapped[float] = mapped_column(Float, comment="Initial capital")
    final_capital: Mapped[Optional[float]] = mapped_column(Float, comment="Final capital")
    total_return: Mapped[Optional[float]] = mapped_column(Float, comment="Total return rate")
    annual_return: Mapped[Optional[float]] = mapped_column(Float, comment="Annualized return rate")
    sharpe_ratio: Mapped[Optional[float]] = mapped_column(Float, comment="Sharpe ratio")
    sortino_ratio: Mapped[Optional[float]] = mapped_column(Float, comment="Sortino ratio")
    max_drawdown: Mapped[Optional[float]] = mapped_column(Float, comment="Maximum drawdown")
    calmar_ratio: Mapped[Optional[float]] = mapped_column(Float, comment="Calmar ratio")
    win_rate: Mapped[Optional[float]] = mapped_column(Float, comment="Win rate")
    avg_win: Mapped[Optional[float]] = mapped_column(Float, comment="Average winning trade")
    avg_loss: Mapped[Optional[float]] = mapped_column(Float, comment="Average losing trade")
    profit_factor: Mapped[Optional[float]] = mapped_column(Float, comment="Profit factor")
    total_trades: Mapped[Optional[int]] = mapped_column(Integer, comment="Total number of trades")
    winning_trades: Mapped[Optional[int]] = mapped_column(Integer, comment="Number of winning trades")
    losing_trades: Mapped[Optional[int]] = mapped_column(Integer, comment="Number of losing trades")
    params_json: Mapped[Optional[str]] = mapped_column(Text, comment="Strategy params as JSON")
    equity_curve_json: Mapped[Optional[str]] = mapped_column(Text, comment="Equity curve as JSON")
    trade_log_json: Mapped[Optional[str]] = mapped_column(Text, comment="Trade log as JSON")
    notes: Mapped[Optional[str]] = mapped_column(Text, comment="Additional notes")
    created_at: Mapped[Optional[datetime]] = mapped_column(DateTime, comment="Creation time")

    def __repr__(self) -> str:
        return f"<BacktestRun(id={self.id!r}, run_name={self.run_name!r}, strategy_name={self.strategy_name!r})>"


# =============================================================================
# 25. AgentMemory
# =============================================================================
class AgentMemory(Base):
    __tablename__ = "agent_memories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date: Mapped[Optional[date]] = mapped_column(Date, comment="Memory date")
    category: Mapped[str] = mapped_column(
        String(32),
        comment="Memory category: trade_decision/market_observation/lesson_learned/policy_impact/risk_event/pattern_recognition",
    )
    title: Mapped[str] = mapped_column(String(256), comment="Memory title")
    content: Mapped[Optional[str]] = mapped_column(Text, comment="Memory content")
    context_json: Mapped[Optional[str]] = mapped_column(Text, comment="Context as JSON")
    embedding: Mapped[Optional[bytes]] = mapped_column(LargeBinary, comment="Embedding vector as numpy BLOB")
    outcome: Mapped[Optional[str]] = mapped_column(Text, comment="Outcome")
    outcome_detail: Mapped[Optional[str]] = mapped_column(Text, comment="Detailed outcome")
    reflection: Mapped[Optional[str]] = mapped_column(Text, comment="Agent reflection")
    importance: Mapped[float] = mapped_column(Float, default=0.5, comment="Importance score")
    access_count: Mapped[int] = mapped_column(Integer, default=0, comment="Access count")
    last_accessed: Mapped[Optional[datetime]] = mapped_column(DateTime, comment="Last access time")
    created_at: Mapped[Optional[datetime]] = mapped_column(DateTime, comment="Creation time")

    def __repr__(self) -> str:
        return f"<AgentMemory(id={self.id!r}, category={self.category!r}, title={self.title!r})>"


# =============================================================================
# 26. DailyBriefing
# =============================================================================
class DailyBriefing(Base):
    __tablename__ = "daily_briefings"
    __table_args__ = (
        SAIndex("ix_daily_briefings_date", "date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date: Mapped[date] = mapped_column(Date, unique=False, comment="Briefing date")
    market_summary: Mapped[Optional[str]] = mapped_column(Text, comment="Market summary text")
    index_perf_json: Mapped[Optional[str]] = mapped_column(Text, comment="Index performance as JSON")
    sector_rot_json: Mapped[Optional[str]] = mapped_column(Text, comment="Sector rotation as JSON")
    northbound_json: Mapped[Optional[str]] = mapped_column(Text, comment="Northbound flow as JSON")
    policy_json: Mapped[Optional[str]] = mapped_column(Text, comment="Policy info as JSON")
    key_news_json: Mapped[Optional[str]] = mapped_column(Text, comment="Key news as JSON")
    sentiment_json: Mapped[Optional[str]] = mapped_column(Text, comment="Sentiment as JSON")
    risk_events_json: Mapped[Optional[str]] = mapped_column(Text, comment="Risk events as JSON")
    opportunities_json: Mapped[Optional[str]] = mapped_column(Text, comment="Opportunities as JSON")
    signals_json: Mapped[Optional[str]] = mapped_column(Text, comment="Strategy signals as JSON")
    llm_model: Mapped[Optional[str]] = mapped_column(String(64), comment="LLM model used")
    llm_tokens: Mapped[Optional[int]] = mapped_column(Integer, comment="LLM token usage")
    generated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, comment="Generation time")

    def __repr__(self) -> str:
        return f"<DailyBriefing(id={self.id!r}, date={self.date!r})>"


# =============================================================================
# 27. AgentDecision
# =============================================================================
class AgentDecision(Base):
    __tablename__ = "agent_decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date: Mapped[Optional[date]] = mapped_column(Date, comment="Decision date")
    session_id: Mapped[Optional[str]] = mapped_column(String(64), comment="Session identifier")
    step: Mapped[str] = mapped_column(
        String(32),
        comment="Decision step: observing/analyzing/thinking/deciding/reflecting",
    )
    input_json: Mapped[Optional[str]] = mapped_column(Text, comment="Input data as JSON")
    output_json: Mapped[Optional[str]] = mapped_column(Text, comment="Output data as JSON")
    llm_model: Mapped[Optional[str]] = mapped_column(String(64), comment="LLM model used")
    llm_tokens: Mapped[Optional[int]] = mapped_column(Integer, comment="LLM token usage")
    llm_cost: Mapped[Optional[float]] = mapped_column(Float, comment="LLM cost")
    latency_ms: Mapped[Optional[int]] = mapped_column(Integer, comment="Latency in milliseconds")
    created_at: Mapped[Optional[datetime]] = mapped_column(DateTime, comment="Creation time")

    def __repr__(self) -> str:
        return f"<AgentDecision(id={self.id!r}, session_id={self.session_id!r}, step={self.step!r})>"


# =============================================================================
# 28. TradingCalendar
# =============================================================================
class TradingCalendar(Base):
    __tablename__ = "trading_calendar"

    date: Mapped[date] = mapped_column(Date, primary_key=True, comment="Calendar date")
    is_trading_day: Mapped[bool] = mapped_column(Boolean, comment="Whether it is a trading day")
    pre_market_open: Mapped[Optional[time]] = mapped_column(Time, comment="Pre-market open time")
    morning_open: Mapped[Optional[time]] = mapped_column(Time, comment="Morning session open")
    morning_close: Mapped[Optional[time]] = mapped_column(Time, comment="Morning session close")
    afternoon_open: Mapped[Optional[time]] = mapped_column(Time, comment="Afternoon session open")
    afternoon_close: Mapped[Optional[time]] = mapped_column(Time, comment="Afternoon session close")
    note: Mapped[Optional[str]] = mapped_column(String(256), comment="Note (e.g., holiday name)")

    def __repr__(self) -> str:
        return f"<TradingCalendar(date={self.date!r}, is_trading_day={self.is_trading_day!r})>"
