"""新闻事件驱动闸门 — 盘中新闻→假设, 实时行情→确认(两段闸门)。

Stage 1 (新闻→假设): 盘中定时采财联社电报(唯一带时间戳+正文的免费实时源),
  用 extract_market_event 泛化提取事件(政策/IPO/发射/板块热点), 映射到申万行业
  →候选股票, 进观察池, **不下单**。
Stage 2 (行情→确认): 每个 daemon tick 用实时价量裁决观察池:
  价格沿事件方向 + 放量 → 升级为交易信号; 否则随窗口衰减丢弃。

设计目的: 新闻→行情传导是概率性且快速衰减的("相连性强/弱不定"), 绝不明牌下单。
用行情自身反应裁决新闻是否值得信, 只交易被行情确认的新闻, 杜绝追热点追顶。

负面规避:
  - 只交易被行情确认的新闻(未确认一律不进仓)。
  - 事件信号置信度封顶 0.85(低于信号层 90% 封顶), 且 score 温和, 不抢 top 主导权。
  - 确认窗口 30 分钟内衰减丢弃, 不追隔夜旧闻。
  - 熊市不追新闻 BUY(只允许 SELL 减仓)。
"""

from __future__ import annotations

import time
from datetime import datetime, timedelta

from src.utils.logging_config import get_logger
from src.utils.st_filter import SQL_NOT_ST_NAME   # ⭐ 总账 #201：ST 判定单一事实源

logger = get_logger(__name__)

# 确认窗口: 事件诞生后多少分钟内有效(超时衰减丢弃)。
CONFIRM_WINDOW_MINUTES = 30
# 事件影响下限: 影响分低于此不触发(过滤例行/中性新闻)。
# 注: analyze_sentiment_rule 对短标题的 score 天然被分词长度稀释(见实测 0.16~0.29),
# 故阈值需设低; 真正的过滤交给第二阶段「行情确认」(价+量), 而非这里的情感分。
MIN_IMPACT = 0.10
# 单事件最多映射的候选股票数(控制成本, 不扫全行业)。
MAX_CANDIDATES_PER_EVENT = 10
# 观察池上限(防内存膨胀)。
MAX_WATCH_EVENTS = 20
# 盘中采集节流: 每隔多少秒采一次财联社电报(避免每 tick 打 API 限流)。
SCRAPE_INTERVAL_SECONDS = 180

# 放量确认阈值(成交额, 元): 股票 5000 万 / ETF 1000 万。
CONFIRM_AMOUNT_STOCK = 5e7
CONFIRM_AMOUNT_ETF = 1e7


class NewsEventGate:
    """新闻事件观察池 + 行情确认裁决器。长驻 daemon 进程, 观察池在内存中。"""

    def __init__(self):
        self._watch: dict[str, dict] = {}   # fingerprint -> event dict
        self._last_scrape = 0.0             # 上次采集的 epoch 秒

    # ------------------------------------------------------------------
    # Stage 1: 盘中采集 + 事件提取 + 板块映射
    # ------------------------------------------------------------------
    def collect_intraday_events(self, force: bool = False) -> None:
        """节流采集新浪财经新闻, 提取事件进观察池(每 SCRAPE_INTERVAL_SECONDS 一次)。

        注: 原用财联社(scrape_cls), 其端点 /api/telegraph/list 已 404 下线,
        2026-08-30 改接健康的新浪 RSS 源。
        """
        now = time.time()
        if not force and now - self._last_scrape < SCRAPE_INTERVAL_SECONDS:
            return
        self._last_scrape = now
        try:
            from src.data.news.scraper import scrape_sina, scrape_eastmoney_fast
            from src.data.news.policy_extractor import extract_market_event

            # sina 主源, 东财 7×24 快讯降级备份(分钟级 showTime)
            articles = scrape_sina(limit=50) or scrape_eastmoney_fast(limit=50)
            added = 0
            for a in articles:
                pt = a.get("publish_time")
                if pt is None:
                    continue
                # 只采最近 N 分钟内的电报, 丢弃旧闻。
                if (datetime.now() - pt).total_seconds() > CONFIRM_WINDOW_MINUTES * 60:
                    continue
                ev = extract_market_event(
                    a.get("title", ""), a.get("content", ""),
                    a.get("source"), pt,
                )
                if not ev or ev.get("direction") == 0:
                    continue
                if ev.get("impact", 0) < MIN_IMPACT:
                    continue
                if self._add_event(ev):
                    added += 1
            if added:
                logger.info("新闻事件闸门: 新增 %d 观察事件, 观察池 %d",
                            added, len(self._watch))
        except Exception as e:
            logger.debug("新闻事件采集失败: %s", e)

    def _add_event(self, ev: dict) -> bool:
        """事件→假设, 映射到候选股票, 加入观察池。返回是否新增。"""
        fp = _fingerprint(ev)
        if fp in self._watch:
            return False
        stocks = _map_event_to_stocks(ev.get("sectors", []), MAX_CANDIDATES_PER_EVENT)
        if not stocks:
            return False  # 映射不到股票的事件无交易价值, 丢弃
        if len(self._watch) >= MAX_WATCH_EVENTS:
            # 淘汰最旧事件, 防内存膨胀。
            oldest = min(self._watch.values(), key=lambda x: x["created_at"])
            self._watch.pop(oldest["fp"], None)
        self._watch[fp] = {
            "fp": fp,
            "title": ev.get("title", "")[:120],
            "direction": ev.get("direction"),
            "impact": ev.get("impact", 0),
            "stocks": stocks,            # [(code, name), ...]
            "created_at": ev.get("publish_time") or datetime.now(),
            "confirmed": set(),          # 已确认(升级)的股票, 避免重复出信号
            "anchor_chg": {},            # 事件发生时各股 change_pct 锚点(判事件后相对涨跌)
        }
        return True

    def get_watch_symbols(self) -> list[str]:
        """观察池里尚未确认的候选股票代码, 供 daemon 纳入本次扫描。"""
        syms = []
        for ev in self._watch.values():
            for code, _name in ev["stocks"]:
                if code not in ev["confirmed"]:
                    syms.append(code)
        return syms

    # ------------------------------------------------------------------
    # Stage 2: 实时行情裁决
    # ------------------------------------------------------------------
    def confirm_candidates(self, quotes, regime: str | None = None) -> list[dict]:
        """用实时价量裁决观察池, 返回升级后的交易信号。"""
        self._prune_expired()
        signals: list[dict] = []
        if not self._watch or quotes is None or len(quotes) == 0:
            return signals

        qmap = {}
        try:
            for r in quotes.itertuples():
                try:
                    qmap[str(r.code)] = r
                except Exception:
                    continue
        except Exception:
            return signals

        chg_min = _regime_chg_threshold(regime)
        bear = regime in ("STRONG_BEAR", "WEAK_BEAR")
        for fp, ev in list(self._watch.items()):
            direction = ev["direction"]
            anchor = ev.setdefault("anchor_chg", {})
            for code, name in ev["stocks"]:
                if code in ev["confirmed"]:
                    continue
                r = qmap.get(code)
                if r is None:
                    continue
                try:
                    chg = float(getattr(r, "change_pct", 0) or 0)
                    amount = float(getattr(r, "amount", 0) or 0)
                    price = float(getattr(r, "price", 0) or 0)
                except (TypeError, ValueError):
                    continue
                if price <= 0:
                    continue
                # 事件相对涨跌: 首次见到该股立 change_pct 锚点, 此后判「自事件起」的相对涨跌,
                # 避免把「事件前已涨完」的当日累计涨跌误当新闻确认(假确认)。
                if code not in anchor:
                    anchor[code] = chg
                    continue
                rel_chg = chg - anchor[code]
                is_etf = code[0] in ("1", "5")
                amount_min = CONFIRM_AMOUNT_ETF if is_etf else CONFIRM_AMOUNT_STOCK
                # 熊市不追新闻 BUY(只允许 SELL 减仓)。
                if direction > 0 and bear:
                    continue
                # 确认: 价格沿事件方向(相对涨跌) + 放量。
                if direction > 0 and rel_chg >= chg_min and amount >= amount_min:
                    ev["confirmed"].add(code)
                    signals.append(self._make_signal(
                        code, name, "BUY", price, rel_chg, amount, ev))
                elif direction < 0 and rel_chg <= -chg_min and amount >= amount_min:
                    ev["confirmed"].add(code)
                    signals.append(self._make_signal(
                        code, name, "SELL", price, rel_chg, amount, ev))
        return signals

    @staticmethod
    def _make_signal(code, name, direction, price, chg, amount, ev) -> dict:
        # 事件信号: 置信度受事件影响分约束, 封顶 0.85(事件单不追高)。
        conf = min(0.85, 0.55 + ev.get("impact", 0) * 0.4)
        return {
            "symbol": code, "name": name, "code": code,
            "source": "news_event", "strategy_name": "news_event",
            "direction": direction, "price": price,
            "confidence": conf, "priority": 0.9,
            "reason": (f"📰事件[{ev['title'][:30]}]"
                       f"{'确认涨' if direction == 'BUY' else '确认跌'}"
                       f"{chg:+.1f}% 额{amount / 1e8:.1f}亿"),
            "score": abs(chg) * 0.4 + ev.get("impact", 0) * 0.3,
        }

    def _prune_expired(self) -> None:
        cutoff = datetime.now() - timedelta(minutes=CONFIRM_WINDOW_MINUTES)
        expired = [fp for fp, ev in self._watch.items() if ev["created_at"] < cutoff]
        for fp in expired:
            self._watch.pop(fp, None)


# ----------------------------------------------------------------------
# 模块级辅助
# ----------------------------------------------------------------------
def _fingerprint(ev: dict) -> str:
    return str(ev.get("source", "")) + ":" + str(ev.get("title", ""))[:40]


def _map_event_to_stocks(sectors: list[str], limit: int) -> list[tuple[str, str]]:
    """概念 → 申万行业 → 候选股票(按最近交易日成交额降序, 取活跃龙头)。

    用成交额排序而非代码序: 新闻驱动的往往是板块内活跃/龙头个股,
    按代码序取前 10 可能全是冷门股, 与事件无关, 导致确认闸门几乎不触发。
    """
    import sqlite3

    from src.data.news.policy_extractor import CONCEPT_TO_SW_INDUSTRY

    conn = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
    codes: list[tuple[str, str]] = []
    seen: set[str] = set()
    try:
        for concept in sectors:
            for ind in CONCEPT_TO_SW_INDUSTRY.get(concept, []):
                rows = conn.execute(
                    "SELECT s.code, s.name FROM stocks s "
                    "JOIN stock_daily sd ON sd.code = s.code "
                    "WHERE s.industry_sw_l1 = ? AND " + SQL_NOT_ST_NAME + " "
                    "AND sd.date = (SELECT MAX(date) FROM stock_daily WHERE close>0) "
                    "AND sd.close > 0 AND sd.amount > 0 "
                    "ORDER BY sd.amount DESC LIMIT 20",
                    (ind,),
                ).fetchall()
                for code, name in rows:
                    if code in seen:
                        continue
                    seen.add(code)
                    codes.append((code, name))
                    if len(codes) >= limit:
                        return codes
    finally:
        conn.close()
    return codes


def _regime_chg_threshold(regime: str | None) -> float:
    """相连性状态自适应: 趋势市传导天然强→降门槛; 震荡/熊市→抬门槛。"""
    if regime in ("STRONG_BULL", "WEAK_BULL"):
        return 0.8
    if regime in ("STRONG_BEAR", "WEAK_BEAR"):
        return 2.0
    return 1.5  # RANGING 默认
