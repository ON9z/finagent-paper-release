"""Daily data pipeline orchestrator.

Coordinates the full data ingestion workflow:
  1. Fetch market data (stocks, indices, funds)
  2. Fetch money flow (northbound, margin, dragon tiger)
  3. Scrape and analyze news
  4. Extract policy signals
  5. Validate and store all data

Can be run standalone or via CLI: finagent data fetch --all
"""

import json
import os
from datetime import date, datetime, timedelta
from typing import Optional

import pandas as pd

from src.data.sources.akshare_client import AKShareClient
from src.data.storage.database import get_session
from src.data.storage.repositories import (
    StockRepo, FundRepo, IndexRepo,
    NorthboundRepo, MarginRepo, DragonTigerRepo,
    NewsRepo, PolicyRepo,
    PortfolioRepo,
)
from src.utils.calendar import get_calendar
from src.utils.logging_config import get_logger

logger = get_logger(__name__)

# ══ 「从未有过任何日线」的代码 —— 带 TTL 的跳过表（2026-09-22）══════════════════
# WHY（实测，非推断）：2026-09-22 跑 `data fetch --date 2026-09-21` 那轮，
#   `_need` = **752 只**，而那 752 只**全部是从未有过任何日线的 ETF/LOF**
#   （`51` 658 / `56` 39 / `16` 31 / `15` 17 / `58` 7）；
#   该轮 `sina_kline.ok_rate = 6.2%`（100 成功 / ~1604 次尝试）
#   ⇒ **94% 的取数动作花在产不出数据的代码上**，整轮 34 分钟里约 16 分钟是白跑。
#
# ⚠ 为什么**不能**按「近期无数据」剔：那会把**新上市 / 新入池**的票永久挡在门外。
#   而 `stocks.list_date` / `updated_at` 对这批**全是 NULL**（实测 752/752），
#   且全表 `updated_at` 只有一个值（2026-09-01 一次性批量写）⇒ **日期列不可靠，不能当判据**。
# ⇒ 故用**带 TTL 的跳过表**（与 `src/data/market/limitup_pool_mairui.py` 的 `_mark_empty` 同款）：
#   条目到期自动失效 ⇒ 源端一旦有数据，**至多 7 天**就自动回到 `_need`。
#
# ⚠ 只标记「**在 stock_daily 里一行都没有**」的代码 —— 有历史的代码即使本轮网络失败
#   也**绝不**进跳过表（否则一次网络抖动换 7 天数据缺失）。
_SKIP_FILE = os.path.join("logs", ".stock_daily_never_codes.json")
_SKIP_TTL_DAYS = 7

# ══ A97 甲：存量日线污染的【历史维度】哨兵（2026-10-06）══════════════════════════
# WHY（实测，⛔ 非推断）：现有两道哨兵都只覆盖「当日」——
#   `_check_data_quality` 只看 600519 最新一根 close>0；`_check_zzshare_crosscheck`
#   只看 `target_date` 那一天的若干 canary ⇒ ⭐ **历史存量污染对两道闸结构性不可见**
#   （#229 科创板 volume ×100 就是「某天写错、之后一直在库里」的形态）。
#
# 判据（本地结构判据，⛔ 不依赖外部源 —— 外部源在历史日期上根本不可得）：
#   隐含成交均价 `amount/volume` 与当日均价 `(high+low+close)/3` 的比值
#   落在带外（< LO 或 > HI）⇒ 该 (code,date) 是候选。
#   ⚠ 真量纲错（volume×100）会把比值推到 ≈0.01 或 ≈100 ⇒ **远在带外**。
#
# ⚠⚠ 已知边界（实测，⛔ 不假装它干净）：
#   · 全历史 11,630,148 行普查 ⇒ **5 个候选**，全部落在**极端振幅日**
#     （如 301487 2023-08-09 盟固利 IPO 首日 h=202.15/l=20.40、300847 2020-07-21
#     一字板 h=l=c ⇒ `(h+l+c)/3` 在那种日子**不是成交均价的良好估计**）。
#   → ⭐ 所以本哨兵**⛔ 不是闸**：它做的是 **基线 + 只报新增**（顾问裁定的形状）——
#     已在基线里的候选**不再报**，只有**新出现**的指纹才出声。
#   · `circ_mv` **全表 NULL**（实测 11,630,148/11,630,148）⇒ 换手率那支判据**不可用**，
#     ⛔ 不要退回去用它。`turnover` 有 603,053 行 NULL，同样不作判据。
#
# 成本（实测）：全历史扫描 **57s**（一次，建基线）；之后按日期增量（`ix_stock_daily_date`
#   索引在，0.07s 量级）。⇒ ⛔ 不每次全扫。
_POLLUTION_RATIO_LO = 0.30
_POLLUTION_RATIO_HI = 3.30
# ⚠ 产物落 `data/cache/`（`.gitignore:147` 已忽略）—— ⛔ 不落源码树内：
#   生成物写进被跟踪的目录会让每次运行都脏掉工作树（本仓已有 `src/agent/unattributable_days.json`
#   这个反例）。⚠ 用**仓根锚定**而⛔ 不用本文件上面 `_SKIP_FILE` 那种 cwd 相对路径 ——
#   基线文件一旦落到别处，每次运行都会「重新建基线」⇒ **永远报不出新增**，且**无声**。
_POLLUTION_BASELINE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "data", "cache", "history_pollution_baseline.json")

# 候选行的筛选 SQL（⭐ 判据只写一遍：全历史与增量只差一个 `date >` 子句）
_POLLUTION_SQL = """
SELECT code, date, close, high, low, volume, amount
FROM stock_daily
WHERE volume > 0 AND amount > 0 AND (high + low + close) > 0
  AND ( (amount / volume) / ((high + low + close) / 3.0) < :lo
     OR (amount / volume) / ((high + low + close) / 3.0) > :hi )
  {date_filter}
"""


def _pollution_fingerprint(code: str, day: str) -> str:
    """候选的稳定指纹 —— ⭐ 用于「只报新增」的差集。"""
    return f"{code}|{day}"


def _load_pollution_baseline() -> dict:
    """读基线；读不到 ⇒ 空基线（⚠ 空基线 = 首轮会全量报一次，⛔ 不是静默通过）。"""
    try:
        with open(_POLLUTION_BASELINE, encoding="utf-8") as f:
            v = json.load(f)
        if isinstance(v, dict):
            v.setdefault("fingerprints", [])
            return v
    except Exception:
        pass
    return {"scanned_through": "", "n_rows": 0, "fingerprints": []}


def _save_pollution_baseline(payload: dict) -> None:
    """落基线（先写临时文件再 `os.replace` —— 与本仓 `_mark_fully_pulled` 同款原子写）。

    ⚠ 半截写入会让下次读成「空基线」⇒ 把已知道的 5 个又报一次 —— 噪声可接受，
      但**静默丢指纹**不可接受 ⇒ 故不原地 `open(...,'w')` 直写。
    """
    os.makedirs(os.path.dirname(_POLLUTION_BASELINE), exist_ok=True)
    tmp = _POLLUTION_BASELINE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
    os.replace(tmp, _POLLUTION_BASELINE)


def _load_never_skip() -> set[str]:
    """读跳过表（过期项丢弃）。读不到 = 空集 —— 只影响省不省时间，不影响正确性。"""
    try:
        with open(_SKIP_FILE, encoding="utf-8") as f:
            v = json.load(f)
        if not isinstance(v, dict):
            return set()
        cutoff = (date.today() - timedelta(days=_SKIP_TTL_DAYS)).isoformat()
        return {k for k, d in v.items() if isinstance(d, str) and d > cutoff}
    except Exception:
        return set()


def _mark_never(codes: list) -> None:
    """把「从未有过任何日线且本轮仍失败」的代码记入跳过表（调用方负责只传这类码）。"""
    if not codes:
        return
    try:
        v = {}
        try:
            with open(_SKIP_FILE, encoding="utf-8") as f:
                j = json.load(f)
            if isinstance(j, dict):
                v = j
        except Exception:
            pass
        today = date.today().isoformat()
        cutoff = (date.today() - timedelta(days=_SKIP_TTL_DAYS)).isoformat()
        v = {k: d for k, d in v.items() if isinstance(d, str) and d > cutoff}
        for c in codes:
            v[str(c)] = today
        os.makedirs(os.path.dirname(_SKIP_FILE) or ".", exist_ok=True)
        with open(_SKIP_FILE, "w", encoding="utf-8") as f:
            json.dump(v, f, ensure_ascii=False, indent=0)
        logger.info("跳过表已更新：共 %d 只「从未有过任何日线」的代码（TTL %d 天）",
                    len(v), _SKIP_TTL_DAYS)
    except Exception:
        logger.debug("写跳过表失败（不影响采集）", exc_info=True)


def resolve_turnover(volume, raw_turnover, float_shares) -> Optional[float]:
    """决定一行 `stock_daily.turnover` 该写什么 —— **绝不用伪造值代替缺失值**。

    ## 为什么单独抽成函数（#104）

    原逻辑散在 `_store_one` 的闭包里, **没法写守卫**。抽出来后
    `tests/test_turnover_fabricated_zero.py` 才能拿已知坏版本喂它证明会 FAIL。

    ## 病根（2026-09-20 实测）

    09-19 那版只挡 `None`：`None if r.get("turnover") is None else float(...)`。
    但上游**从不给 None, 给的是 0.0** —— `sina_client` 各路径对缺失列一律
    `df[col] = 0.0`（`_fetch_daily_etf_sina_native:1394` 的注释自认
    「turnover 它给不到(需流通股本)」, 然后照样填 0.0）⇒ 那版守卫**从未触发**。
    实据: `stock_daily` 有 61,772 行 `volume>0 且 turnover=0.0`（09-18 单日 6,731/6,891）。

    ## 本函数的判据

    1. `raw_turnover` 为 `None` ⇒ 未知。**有成交**(`volume > 0`)⇒ 尝试补真值;
       无成交 ⇒ NULL。
    2. `raw_turnover <= 0` 且 `volume > 0` ⇒ **是伪造值, 不是真 0 换手**
       （有成交就不可能有 0 换手）⇒ 丢弃, 尝试补真值。
    3. 补真值: `volume / float_shares`。实测 400/400 与 `stock_daily_qfq.turnover`
       相对差 <2%（`scripts/_probe_turnover_formula.py`）。
       ⚠ **只对当日行成立**: `float_shares` 是当前快照, 算历史行会错。
    4. 补不出 ⇒ **NULL**（未知 ≠ 零）。
    5. `volume == 0`（停牌）⇒ **原样保留源值**（含 0.0 —— 真 0 换手是对的,
       也与 09-19 前的行为一致, 不制造无谓 churn）。

    Returns:
        要写入的值。除「停牌且源给 0.0」外, 只可能是**正值**或 `None`。
    """
    vol = float(volume or 0)
    tov = float(raw_turnover) if raw_turnover is not None else 0.0

    if tov > 0:
        return tov                      # 源给了真值 ⇒ 原样透传
    if vol == 0 and tov == 0.0:
        return 0.0                      # 停牌且源说 0 ⇒ 真 0 换手, 保留
    if vol > 0:                         # 有成交 ⇒ 当前值必是伪造/未知, 补真值
        fs = float(float_shares) if float_shares else 0.0
        if fs > 0:
            return vol / fs
    return None                         # 补不出 ⇒ 未知(含负数等非法值)


def resolve_pre_close(raw_pre_close) -> Optional[float]:
    """决定一行 `stock_daily.pre_close` 该写什么 —— **绝不用 0 代替缺失值**。

    ## 与 `resolve_turnover` 的关系（同一个病的第二处）

    `#104` 修的是 `turnover`，并在注释里**显式声明了不扩大面**：
    「只改 turnover（上面 open/high/low/… 源头总是给值, 不扩大面）」。

    ⚠⚠ **那句前提对 `pre_close` 已被实测推翻**（2026-09-26，只读复量）：
    `stock_daily` 11,608,890 行里 `pre_close <= 0` 有 **760** 行，
    而 `close <= 0` 是 **0** 行（早被 `_store_one` 的 `if close <= 0: return False` 挡掉）
    ⇒ **0 在这一列不是合法值** —— 收盘价不可能是 0。

    ## 为什么【只】改 pre_close，⛔ 不改 volume/amount（这是有意的，别再扩大）

    处方的原文是「及同块 open/high/low/amount/volume」都改成「<=0 即缺失」。
    ⛔ **对 `volume`/`amount` 那是错的**，且与本模块自己已定的规矩冲突：

    1. **实测**：`volume <= 0` 的 1017 行全部是 `open == high == low == close`
       且 `volume == amount == 0.0` —— 这是**停牌**的指纹（价格横盘、无成交），
       每个交易日约 12–14 只。⇒ **0 是【事实】，⛔ 不是缺失**。
    2. **本模块已裁过**：`resolve_turnover` 的 docstring 第 5 条逐字写着
       「`volume == 0`（停牌）⇒ **原样保留源值**（含 0.0 —— 真 0 换手是对的……）」
       ⇒ 改成 None 会**与它自己那条裁决直接冲突**。

    ⇒ 判据取**语义**而不是「取字面值是否 <= 0」：`pre_close` 的 0 只能是缺失
    （价格不可能是 0），而 `volume`/`amount` 的 0 是「真的没有成交」。
    ⚠ 同族教训见 `work-style-guard-wrong-missing-value`：守卫猜错「缺失长什么样」
    会比没有守卫更坏。

    ## NULL 在本列是【既有且合法】的值

    `stock_daily.pre_close IS NULL` 实测 **11,924** 行，其中整条序列全 NULL 的
    标的（如 `301491` 连续 240 行）—— ⇒ 写 None **不引入任何新的表示法**。
    且下游已在按「假值 = 缺失」消费：`_store_one` 的补数分支逐字
    `if not existing_daily.pre_close: existing_daily.pre_close = _q_prev`。

    ## 本函数的判据

    1. 源没给 / 给 `None` ⇒ `None`（未知）。
    2. `float(raw) <= 0` ⇒ `None`（**伪造值**，不是真 0）。
    3. 其余 ⇒ 原样透传（含负数以外的非法值由上面一条兜住）。
    4. **取不到数值**（字符串/NaN 等）⇒ `None` —— ⛔ 不抛，采集路径不该因一行坏死。

    Returns:
        正值 或 `None`。⛔ 永不返回 0。
    """
    if raw_pre_close is None:
        return None
    try:
        v = float(raw_pre_close)
    except (TypeError, ValueError):
        return None
    if v != v:                          # NaN
        return None
    return v if v > 0 else None


class DailyPipeline:
    """Orchestrates daily data ingestion from all sources.

    Supports context manager for proper session cleanup:

        with DailyPipeline() as pipeline:
            pipeline.run(date=date.today())
    """

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def close(self):
        """Clean up resources and close database sessions."""
        # Close the shared session held by this pipeline
        if hasattr(self, '_session') and self._session:
            try:
                self._session.close()
            except Exception:
                pass
        logger.debug("Pipeline resources closed")

    def __init__(self, config: Optional[dict] = None, use_sina_primary: bool = True):
        self.config = config or {}
        self.use_sina_primary = use_sina_primary
        # Sina direct API (fast, reliable — primary)
        self._sina_client = None
        # akshare wrapper (comprehensive but may timeout on eastmoney)
        self._akshare_client = None
        self.calendar = get_calendar()
        self._init_repos()

    @property
    def sina_client(self):
        if self._sina_client is None:
            try:
                from src.data.sources.sina_client import SinaClient
                self._sina_client = SinaClient(cache_enabled=True)
            except ImportError:
                self._sina_client = None
        return self._sina_client

    @property
    def akshare_client(self):
        if self._akshare_client is None:
            try:
                from src.data.sources.akshare_client import AKShareClient
                self._akshare_client = AKShareClient(
                    cache_enabled=True,
                    rate_limit_per_minute=self.config.get("rate_limit", {}).get(
                        "max_requests_per_minute", 10
                    ),
                )
            except ImportError:
                self._akshare_client = None
        return self._akshare_client

    def _init_repos(self):
        """Initialize repository instances."""
        self._session = get_session()
        self.stock_repo = StockRepo(self._session)
        self.fund_repo = FundRepo(self._session)
        self.index_repo = IndexRepo(self._session)
        self.northbound_repo = NorthboundRepo(self._session)
        self.margin_repo = MarginRepo(self._session)
        self.dragon_tiger_repo = DragonTigerRepo(self._session)
        self.news_repo = NewsRepo(self._session)
        self.policy_repo = PolicyRepo(self._session)
        self.portfolio_repo = PortfolioRepo(self._session)

    def run(
        self,
        target_date: Optional[date] = None,
        stages: Optional[list[str]] = None,
    ) -> dict:
        """Run the complete daily pipeline.

        Args:
            target_date: Target date (default: most recent trading day).
            stages: List of stages to run. None = all stages.
                    Options: market_data, money_flow, news, policy, validation

        Returns:
            Dict with stage results and timing.
        """
        if target_date is None:
            target_date = self.calendar.most_recent_trading_day()

        date_str = target_date.strftime("%Y%m%d")
        logger.info("DailyPipeline starting", date=date_str)

        all_stages = ["market_data", "news"]  # money_flow needs akshare (skip)
        if stages is None:
            stages = all_stages

        results = {}
        start_time = datetime.now()

        # Stage 0: Update stock/ETF list (daily check for new listings)
        if "market_data" in stages:
            try:
                from src.data.market.etf_scanner import update_etf_database
                etf_result = update_etf_database()
                results["etf_scan"] = etf_result
            except Exception as e:
                logger.warning("ETF scan skipped", error=str(e))

        # Stage 1: Market data
        if "market_data" in stages:
            results["market_data"] = self.fetch_market_data(target_date)

        # Stage 2: Money flow
        if "money_flow" in stages:
            results["money_flow"] = self.fetch_money_flow(target_date)

        # Stage 3: News
        if "news" in stages:
            results["news"] = self.fetch_and_analyze_news()

        # Stage 4: Policy
        if "policy" in stages:
            results["policy"] = self.extract_policy_events(target_date)

        elapsed = (datetime.now() - start_time).total_seconds()
        results["elapsed_seconds"] = round(elapsed, 1)
        results["date"] = str(target_date)

        logger.info(
            "DailyPipeline complete",
            date=date_str,
            elapsed=elapsed,
            results={k: v for k, v in results.items() if k != "elapsed_seconds"},
        )

        return results

    # ============================================================
    # Stage 1: Market Data
    # ============================================================

    def fetch_market_data(self, target_date: date) -> dict:
        """Fetch all market data, preferring Sina direct API for speed/reliability."""
        date_str = target_date.strftime("%Y%m%d")
        result = {}

        # === Stocks via Sina (fast, reliable) ===
        if self.sina_client:
            try:
                stock_list = self.sina_client.get_stock_list()
                if stock_list is not None and len(stock_list) > 0:
                    from src.data.storage.models import Stock
                    from sqlalchemy import select as _select

                    # Bulk-load existing codes (single query instead of N+1)
                    new_codes = [str(r.get("code", "")) for _, r in stock_list.iterrows()]
                    existing_codes = set(
                        r[0] for r in
                        self.stock_repo.session.execute(
                            _select(Stock.code).where(Stock.code.in_(new_codes))
                        ).fetchall()
                    )

                    count = 0
                    for _, row in stock_list.iterrows():
                        code = str(row.get("code", ""))
                        if code and code not in existing_codes:
                            s = Stock(
                                code=code,
                                name=str(row.get("name", "")),
                                market=str(row.get("market", "SZ")),
                            )
                            self.stock_repo.session.add(s)
                            count += 1
                    if count > 0:
                        self.stock_repo.session.commit()
                    result["stocks_master"] = count
                    logger.info("Stock list via Sina", new=count, total=len(new_codes))
            except Exception as e:
                logger.warning("Sina stock list failed", error=str(e))
                result["stocks_master"] = 0
        else:
            result["stocks_master"] = 0

        # === 股票宇宙同步: 补新股/新ETF + 标退 + 识僵 (每日一次, 幂等) ===
        try:
            from src.data.universe import sync_stock_universe
            uni = sync_stock_universe(target_date=target_date, backfill=True)
            result["universe"] = {
                "new": len(uni["new"]), "gone": len(uni["gone"]),
                "zombies": len(uni["zombies"]), "backfilled_bars": uni["backfilled_bars"],
            }
            if uni["new"]:
                logger.info("股票宇宙: 新增 %d 只 (已回补日线)", len(uni["new"]))
            if uni["gone"]:
                logger.info("股票宇宙: 标记退市 %d 只", len(uni["gone"]))
            if uni["zombies"]:
                logger.warning("股票宇宙: 僵尸 %d 只", len(uni["zombies"]))
        except Exception as e:
            logger.warning("股票宇宙同步失败(非致命)", error=str(e))

        # === Stock daily data via Sina (all non-ETF, non-zombie stocks) ===
        try:
            import sqlite3 as _sql, time as _time
            _c = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
            # All active stocks + ETFs, excluding BJ/B股 + 已退市(标 delist_date 的跳过,
            # 否则每只经 akshare 兜底卡 15-23s, 盘后采集尾部多耗 ~20min)
            # ★ 2026-10-14（用户逐字批准）：采集顺序改为**股票优先，基金/ETF 垫底**。
            #   WHY: 本列表**只喂下面 `_need`**（决定「先抓谁」）⇒ ⛔ 不改集合、只改顺序。
            #   实测 10-13 缺口（一次性算出）：need=3648 = 股票 2730（'3'=445/'6'=2285）
            #   + 基金 918（'1'=46/'5'=872），而 `ORDER BY code` 让 '1'/'5' 前缀**排最前**
            #   （实测 need 头 = 159503/159579/…）；当前东财 `fund_etf_hist_em` 被 WAF 熔断
            #   (`RemoteDisconnected`) ⇒ 每只基金 ~90s 才失败 ⇒ 进程**卡在开头基金**，
            #   永远到不了 '6'/'3' 股票（缺口主体、也是下游 observation_* 依赖的宇宙）。
            #   ⇒ 把「非 1/5 前缀」全部前置、基金后缀：进程若被 timeout/watchdog 截断，
            #   已落库的是**股票宇宙**；基金只是**推迟到下一轮**，⛔ 非丢弃。
            #   集合不变 ⇒ 幂等语义逐字节不变。
            _all_codes = [r[0] for r in _c.execute(
                "SELECT code FROM stocks WHERE code NOT LIKE '8%' AND code NOT LIKE '4%' AND code NOT LIKE '9%' "
                "AND delist_date IS NULL "
                "ORDER BY CASE WHEN code LIKE '1%' OR code LIKE '5%' THEN 1 ELSE 0 END, code").fetchall()]
            # ★ #104（第二半）: 流通股本, 用于 `turnover = volume / float_shares` 补真值。
            #   一次查完(与 _all_codes 同一个连接), 不给每只股票再加一次查询。
            #   ⚠ **只对「当日行」成立**: `float_shares` 是**当前快照**, 拿它算历史行
            #   会错(历史某日流通股本可能不同)。历史行的修复走 `stock_daily_qfq`(PIT 口径)。
            _float_shares = {r[0]: r[1] for r in _c.execute(
                "SELECT code, float_shares FROM stocks WHERE float_shares > 0").fetchall()}
            _c.close()
            # Skip codes already fetched today
            _existing_today = set()
            try:
                _existing_today = {r[0] for r in self.stock_repo.session.execute(
                    __import__('sqlalchemy').text("SELECT DISTINCT code FROM stock_daily WHERE date=:d"),
                    {"d": target_date}).fetchall()}
            except: pass
            # ★ 2026-09-22：先剔掉「已确认从未有过任何日线」的代码（带 TTL 的跳过表，
            #   见本文件顶部 `_load_never_skip` 的 WHY）。实测这一步省掉 752 只 × 每只取数
            #   尝试 ≈ **16 分钟/轮**，且不改变正确性（那批代码本来一行都产不出）。
            _never_skip = _load_never_skip()
            _need = [c for c in _all_codes
                     if c not in _existing_today and c not in _never_skip]
            if _never_skip:
                logger.info("跳过 %d 只「从未有过任何日线」的代码（TTL %d 天，过期自动回来）",
                            len(_never_skip), _SKIP_TTL_DAYS)
            # 基线=今日已落库的 stock_daily 数。盘后补跑(如服务器重启 catch-up)时 _need 常为空,
            # 若不留基线则 stocks_daily 未赋值 → 飞书「全市场日线: 0 只」误报(实则数据早已采完)。
            result["stocks_daily"] = len(_existing_today)
            if _need and self.sina_client:
                from src.data.storage.models import StockDaily

                # 新浪 K线反爬健康度: 采集前后各取一次快照, 差值=**本轮**的口径
                # (计数器是进程级累计, 直接读会混进前几轮的旧数)。取不到不影响采集。
                _kline_before = None
                try:
                    from src.data.sources.sina_client import get_sina_kline_stats
                    _kline_before = get_sina_kline_stats()
                except Exception:
                    pass

                # 未落库的 staged 行(存成 dict, 撞锁 rollback 后可重加, 不丢数据)
                pending_rows: list[dict] = []

                def _store_one(code: str, df) -> bool:
                    """写一条 stock_daily, 成功返回 True(close>0), 无数据/异常返回 False。"""
                    if df is None or len(df) == 0:
                        return False
                    r = df.iloc[0]
                    close = float(r.get("close", 0))
                    if close <= 0:
                        return False
                    _tov = resolve_turnover(r.get("volume"), r.get("turnover"),
                                            _float_shares.get(code))
                    # ★ 2026-09-26 修（账本 `N6`）：**原来这里是 `float(... or 0)`** ——
                    #   `or 0` 把「键缺失 / None / 真的 0」三种情况**全塌成 0**，
                    #   于是「缺失」被写成**伪造值 0**。实测该列有 760 行 <= 0，
                    #   而 close<=0 是 0 行 ⇒ 这一列的 0 必是伪造（见 resolve_pre_close
                    #   的 docstring：为什么【只】改这一列，⛔ 不碰 volume/amount）。
                    _pc = resolve_pre_close(r.get("pre_close"))
                    row = dict(
                        code=code, date=target_date,
                        open=float(r.get("open", 0) or 0), high=float(r.get("high", 0) or 0),
                        low=float(r.get("low", 0) or 0), close=close,
                        pre_close=_pc,
                        volume=float(r.get("volume", 0) or 0),
                        amount=float(r.get("amount", 0) or 0),
                        change_pct=float(r.get("change_pct", 0) or 0),
                        # ★ 09-19 修 #104：**`or 0` 会把 None 吞成 0** —— 缺失被写成伪造值。
                        #   只改 turnover（上面 open/high/low/… 源头总是给值，不扩大面）。
                        #   09-20 追加: 上游给的是 0.0 不是 None ⇒ 判据搬进
                        #   `resolve_turnover()`（可测, 见 tests/test_turnover_fabricated_zero.py）。
                        turnover=_tov)
                    self.stock_repo.session.add(StockDaily(**row))
                    pending_rows.append(row)
                    return True

                def _commit_batch() -> bool:
                    """提交 staged 行。撞 SQLite database-is-locked 时 rollback+重加后退避重试。

                    WAL 单写者 + NullPool(每线程一连接): 并发进程(daemon/scheduler)短暂持写锁,
                    busy_timeout=30s 内 commit 抛 'database is locked'。flush 失败会令共享 session
                    进入 rollback-only 状态, 必须先 rollback 复位, 否则毒化后续 indices/funds 等 stage
                    (09-04 正是因此整条链全报 'transaction has been rolled back')。返回是否成功落库。
                    """
                    max_attempts = 5
                    for attempt in range(max_attempts):
                        try:
                            self.stock_repo.session.commit()
                            pending_rows.clear()
                            return True
                        except Exception as e:
                            locked = "locked" in str(e).lower()
                            try:
                                self.stock_repo.session.rollback()
                            except Exception:
                                pass
                            if locked:
                                # 撞锁(瞬时并发写): 重加 staged 行, 退避重试, 不丢数据
                                for row in pending_rows:
                                    self.stock_repo.session.add(StockDaily(**row))
                                if attempt < max_attempts - 1:
                                    _time.sleep(3.0 * (attempt + 1))
                                    continue
                            else:
                                # 非锁错误(数据/schema, 理论不该发生): 复位 session, 放弃本批并记日志。
                                # 若只 rollback 不清 pending_rows, 下一次 commit 会因 session 已空而
                                # 「假成功」并清空 pending_rows, 导致本批静默丢失。
                                logger.warning("stock_daily commit 非锁错误, 放弃本批 %d 行: %s",
                                               len(pending_rows), e)
                                pending_rows.clear()
                            return False
                    return False

                stored = 0
                failed = []
                for i, code in enumerate(_need):
                    ok = False
                    try:
                        df = self.sina_client.get_stock_daily(code, date_str, date_str)
                        ok = _store_one(code, df)
                    except Exception:
                        ok = False
                    if ok:
                        stored += 1
                    else:
                        failed.append(code)
                    if len(pending_rows) >= 500:
                        _commit_batch()
                        _time.sleep(0.5)  # Rate limit cushion
                # 一轮重试: ETF 走 akshare fund_etf_hist_sina, 盘后窗口瞬时限流/超时常见
                # (08-20 曾漏 145 只 ETF, 夜间补采全成功)。对失败码再试一次。
                if failed:
                    _time.sleep(2.0)  # 让限流窗口释放
                    retried = 0
                    _still = []          # ★ 2026-09-22：要记**哪些**没成，不只数量
                    for code in failed:
                        try:
                            df = self.sina_client.get_stock_daily(code, date_str, date_str)
                            if _store_one(code, df):
                                stored += 1
                                retried += 1
                            else:
                                _still.append(code)
                        except Exception:
                            _still.append(code)
                    still_failed = len(_still)
                    result["stocks_daily_retried"] = retried
                    result["stocks_daily_failed"] = still_failed
                    if still_failed:
                        logger.warning("Stock daily fetch missed %d codes (retried %d)",
                                       still_failed, retried)
                    # ★ 2026-09-22：只把「本轮仍失败 **且** 在 stock_daily 里一行都没有」的
                    #   代码记入跳过表。**有历史的代码绝不入表** —— 否则一次网络抖动
                    #   会换来 7 天数据缺失。判据是一次 NOT EXISTS 查询（约数秒），
                    #   换来下一轮省 ≈16 分钟。
                    if _still:
                        try:
                            _c3 = _sql.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
                            _ever_empty = {r[0] for r in _c3.execute(
                                "SELECT code FROM stocks WHERE NOT EXISTS "
                                "(SELECT 1 FROM stock_daily d WHERE d.code=stocks.code)").fetchall()}
                            _c3.close()
                            _to_mark = [c for c in _still if c in _ever_empty]
                            if _to_mark:
                                _mark_never(_to_mark)
                        except Exception:
                            logger.debug("跳过表标记失败（不影响采集）", exc_info=True)
                if pending_rows:
                    if not _commit_batch():
                        logger.warning("Stock daily 末次提交撞锁超时, 未落库 %d 行",
                                       len(pending_rows))
                result["stocks_daily"] = len(_existing_today) + stored
                logger.info("Stock daily via Sina", count=stored, needed=len(_need))

                # ── 盘后体检: 本轮新浪 K线反爬状态 ──────────────────────────
                # 接到这里的原因: `DailyPipeline.run` 会把 result 原样落进
                # `logger.info("DailyPipeline complete", results=...)`, 所以这一项会**出现在
                # 盘后日志里**, 且随 `/api/scheduler` 可见 —— 不是又一个没人读的字段。
                # 坏了会怎样: 整段包在 try/except 里, 统计失败**绝不影响采集**(下面的
                # `result["stocks_daily"]` 已在上方赋值, 采集结果不受牵连)。
                try:
                    from src.data.sources.sina_client import get_sina_kline_stats
                    _after = get_sina_kline_stats()
                    if _kline_before is not None:
                        delta = {k: _after.get(k, 0) - _kline_before.get(k, 0)
                                 for k in ("ok", "empty", "http_456", "http_429",
                                           "timeout", "net_err", "circuit_skip")}
                        delta["circuit_open"] = _after.get("circuit_open")
                        delta["ok_rate"] = (
                            round(delta["ok"] / max(1, delta["ok"] + delta["empty"]
                                                    + delta["http_456"] + delta["http_429"]
                                                    + delta["timeout"] + delta["net_err"]), 4)
                        )
                        result["sina_kline"] = delta
                        if delta["http_456"] or delta["http_429"]:
                            # 反爬熔断是可观测事件, 不能只当一行数字埋在 results 里
                            logger.warning(
                                "新浪K线本轮触发反爬限流: 456×%d 429×%d (IP 级, 冷却中=%s); "
                                "期间 K线源短路, 日线由 tencent/baostock 等独立源承接",
                                delta["http_456"], delta["http_429"],
                                _after.get("circuit_open"),
                            )
                except Exception as _e_stats:
                    logger.debug("新浪K线统计快照失败(不影响采集): %s", _e_stats)
        except Exception as e:
            logger.warning("Stock daily fetch failed", error=str(e))
            result["stocks_daily"] = 0

        # === Indices via Sina ===
        if self.sina_client:
            try:
                # 7 大指数(与 indices.py MAJOR_INDEX_CODES / scripts/backfill_index_daily.py 对齐);
                # 原漏 000852(中证1000), 致其 08-31 起整周缺库(09-07 回补)。
                major_idx = ["000001", "399001", "399006", "000016", "000300", "000688", "000852"]
                idx_quotes = self.sina_client.get_index_quotes(major_idx)
                if idx_quotes is not None and len(idx_quotes) > 0:
                    from src.data.storage.models import Index, IndexDaily
                    for _, row in idx_quotes.iterrows():
                        try:
                            # Upsert index master
                            existing = self.index_repo.session.get(Index, str(row.get("code", "")))
                            if not existing:
                                idx = Index(code=str(row.get("code", "")), name=str(row.get("name", "")))
                                self.index_repo.session.add(idx)
                            # Check existing to avoid UNIQUE constraint on (code, date)
                            code = str(row.get("code", ""))
                            from sqlalchemy import select as _sel
                            existing_daily = self.index_repo.session.execute(
                                _sel(IndexDaily).where(
                                    IndexDaily.code == code, IndexDaily.date == target_date
                                )).scalars().first()
                            # ⚠⚠ 2026-09-19 修（实测根因）：
                            #   `sina_client.get_index_quotes()` 是**实时快照**，对**指数**
                            #   它**根本没有「今开/最高/最低」** —— 实测返回：
                            #     code 000300: open=4460.1557  prev_close=4460.1557
                            #                  high=low=price=4507.3926
                            #   即 **open == prev_close、high == low == price**。
                            #   而原代码把这四个字段**直接覆盖**进 `index_daily`
                            #   ⇒ **把 `fetch_index_daily`(akshare) 写对的真 OHLC 盖掉**。
                            #   实测后果：2026-08/09 共 **93 行**变成
                            #   `open=前收 · high=low=close`（振幅信息全丢），涉及
                            #   000001/000016/000300/000688/000852/399001/399006 等主要指数。
                            #
                            #   ⇒ 口径：**快照只写它真正携带的字段**（close=最新价、volume、
                            #     amount、change_pct）；**open/high/low/pre_close 一律不碰**
                            #     —— 它们由 akshare 那条真源负责。若该行是新建的（没有真源数据），
                            #     快照值只作**兜底**，且**只在缺值时**填。
                            _q_open = float(row.get("open", 0) or 0)
                            _q_high = float(row.get("high", 0) or 0)
                            _q_low = float(row.get("low", 0) or 0)
                            _q_price = float(row.get("price", 0) or 0)
                            _q_prev = float(row.get("prev_close", 0) or 0)
                            # 快照「没有真高低」的判据（实测形状：high==low==price）
                            _degraded = (_q_high == _q_low == _q_price) or _q_price <= 0
                            if existing_daily:
                                existing_daily.close = _q_price
                                existing_daily.volume = float(row.get("volume", 0))
                                existing_daily.amount = float(row.get("amount", 0))
                                existing_daily.change_pct = float(row.get("change_pct", 0))
                                # open/high/low/pre_close **只在原本为空时**才兜底
                                if not existing_daily.open:
                                    existing_daily.open = _q_open
                                if not existing_daily.pre_close:
                                    existing_daily.pre_close = _q_prev
                                if not _degraded:      # 快照真带高低时才写
                                    if not existing_daily.high:
                                        existing_daily.high = _q_high
                                    if not existing_daily.low:
                                        existing_daily.low = _q_low
                            else:
                                daily = IndexDaily(
                                    code=code, date=target_date,
                                    open=_q_open,
                                    # 退化快照 ⇒ 高低用 close 兜底**但明确记一笔**，不装作真高低
                                    high=(_q_high if not _degraded else _q_price),
                                    low=(_q_low if not _degraded else _q_price),
                                    close=_q_price,
                                    pre_close=_q_prev,
                                    volume=float(row.get("volume", 0)),
                                    amount=float(row.get("amount", 0)),
                                    change_pct=float(row.get("change_pct", 0)),
                                )
                                self.index_repo.session.add(daily)
                                if _degraded:
                                    logger.warning(
                                        "index quote degraded (no real high/low) for %s on %s "
                                        "-- wrote close-only row; akshare 路径应以真 OHLC 覆盖",
                                        code, target_date)
                        except Exception:
                            continue
                    self.index_repo.session.commit()
                    result["indices"] = len(idx_quotes)
                    logger.info("Indices via Sina", count=len(idx_quotes))
            except Exception as e:
                logger.warning("Sina indices failed", error=str(e))
                result["indices"] = 0
        else:
            result["indices"] = 0

        # 5 个中证指数(红利低波价格/全收益等)不在 sina 7 核心里, 走 tushare。
        # 见 scripts/backfill_csi_index_gap.py(一次性回补同源, 09-08 起接进每日自愈)。
        result["csi_indices"] = self._fetch_csi_indices(target_date)

        result["funds"] = 0  # Funds not available via Sina, skip for now

        # Fallback: DB already has stocks from initial import, skip akshare
        if result.get("stocks_master", 0) == 0:
            result["stocks_skip"] = "using cached DB (existing stocks)"

        # ── Data quality sentinel: spot-check latest stock_daily ──
        self._check_data_quality()

        # ── zzshare 交叉核对哨兵: 抽样对照 close+volume, 抓 close-only 检查漏掉的
        #    volume 膨胀类存量污染 (#229 科创板 ×100 的根因, _check_data_quality 只查
        #    close>0 对 volume 失明) ──
        self._check_zzshare_crosscheck(target_date)

        # ── A97 甲：存量日线污染的【历史维度】哨兵（全历史结构判据 + 基线只报新增）──
        # ⚠ 上面两道哨兵只覆盖「当天」⇒ 历史存量污染对它们结构性不可见。
        # ⭐ 结果必须**被消费**：写进 `result`，由 `web_server` 打印并推送 ServerChan
        #   （⛔ 只打日志 = 本仓「接了线但从未被看见」那一类）。
        # ⚠ 非致命：任何异常都吞在方法内，⛔ 绝不 raise。
        result["history_pollution"] = self._check_history_pollution(target_date)

        # ── 市场宽度落库 (market_state_daily): 涨跌家数/涨跌停/成交额, 每日盘后自愈 ──
        # 09-10 实锤: 该表自 08-10 停更 (历史只有 9 行), 宽度监控死了一个月, 导致
        # 「权重股护盘撑指数、八成个股崩塌」对 regime/简报不可见。这里在 stock_daily +
        # index_daily 都落库后补写当日宽度, 幂等 (INSERT OR REPLACE)。见
        # [[finagent-index-vs-breadth-blindspot]]。
        try:
            from src.analysis.market_breadth import write_market_state
            write_market_state(target_date.isoformat())
        except Exception as e:  # noqa: BLE001
            logger.warning("市场宽度落库失败(非致命)", error=str(e))

        # ── L0 环境编码器落库 (environment_daily): 5 干预轴(趋势/回撤/波动率/宽度/杠杆) ──
        # 动态约束超级进化 P0。因果扩展分位桶(无前视), 供 L1 描述层 + L3 干预层 gate。
        # 幂等 INSERT OR REPLACE。见 [[finagent-dynamic-constraint-design]]。
        try:
            from src.agent.environment_encoder import write_daily as write_environment_daily
            write_environment_daily()
        except Exception as e:  # noqa: BLE001
            logger.warning("环境编码器落库失败(非致命)", error=str(e))

        # ── 涨停池落库 (缺口1 领先题材识别数据墙): 双源互补, 每日盘后自愈 ──
        # 东财 `limitup_pool_daily`(首次封板时间 HH:MM:SS + 连板数 + 炸板次数, 但接口只留
        # ~1 个月) + 同花顺 `limitup_pool_ths`(封板时间 HH:MM + 连板数 + 涨停原因/题材催化,
        # ~6 年历史)。两者都幂等 INSERT OR REPLACE、非致命、record-only(不碰账本)。
        # 见 docs/leading-theme-data-wall.md / [[finagent-limitup-pool-collector]]。
        try:
            from src.data.market.limitup_pool import collect as collect_limitup_pool_em
            em_count = collect_limitup_pool_em(target_date.isoformat())
            result["limitup_pool_em"] = em_count
        except Exception as e:  # noqa: BLE001
            logger.warning("东财涨停池落库失败(非致命)", error=str(e))

        try:
            from src.data.market.limitup_pool_ths import collect as collect_limitup_pool_ths
            ths_count = collect_limitup_pool_ths(target_date.isoformat())
            result["limitup_pool_ths"] = ths_count
        except Exception as e:  # noqa: BLE001
            logger.warning("同花顺涨停池落库失败(非致命)", error=str(e))

        return result

    def _check_data_quality(self):
        """Spot-check latest stock_daily rows for zero-price corruption."""
        try:
            from sqlalchemy import text
            s = self.stock_repo.session
            # Check 600519 as canary
            result = s.execute(text(
                "SELECT close FROM stock_daily WHERE code='600519' "
                "ORDER BY date DESC LIMIT 1"
            )).scalar()
            if result is None:
                logger.warning("DATA QUALITY: 600519 has no stock_daily data")
            elif result <= 0:
                logger.critical(
                    "DATA QUALITY ALERT: 600519 latest close=%.2f — "
                    "data source may be corrupted! Check akshare/Sina API.",
                    result
                )
        except Exception:
            pass  # Non-critical: don't break pipeline for quality check

    # 交叉核对哨兵: 用 zzshare(已验证真实源, close/vol 与本地零差)抽样对照本地 stock_daily。
    # 目的: 抓 close-only 检查漏掉的 volume 膨胀类存量污染 —— #229 科创板 volume ×100 的
    # 根因正是 tencent fallback 单位 bug, 而 _check_data_quality 只查 600519 close>0,
    # 对这种 100x volume 污染完全失明。log-only 哨兵(只报警不修, 修走 baostock 回补)。
    # ⭐⭐ 2026-09-27（账本 `105`）：**从「写死 5 只」改成「锚点 + 分层轮换」**。
    #   ⚠ 残余（审计 `AUDIT-S4.json#105` 逐字）：「哨兵自身**只覆盖 5 只 canary × 单日**」⇒ 实测未动。
    #   ⭐ 形状来自 2026-09-27 的 DeepSeek 咨询（已抽象化落盘）：**「昂贵检查用【分层抽样 + 轮转】」**
    #     （⚠ 这里是**昂贵检查** —— 每只一次外部请求 ⇒ ⛔ 不宜全量）。
    #   ⚠ 而**锚点固定、⛔ 不轮换**：轮换**板块覆盖**就等于**丢掉**这一层的本意。
    #     ⭐ 轮换的是【宽度】（每板块每天取几只），⛔ 不是【板块】。
    _CANARY_ANCHORS = ("600519", "688981", "300750", "000001", "601318")
    #: ⚠ 每板块每天轮换几只（⛔ 不是总数 —— 总数 = 4 板块 × 此值 + 锚点）
    _ROTATE_PER_BAND = 8
    #: ⚠ 各板块前缀（⚠ 与锚点那 5 只覆盖的板块一致）
    _ROTATE_BANDS = ("60%", "688%", "00%", "30%")

    def _canaries_for(self, target_date: date) -> tuple:
        """⭐ 锚点（固定，保板块覆盖）+ 分层轮换（按日期，扩宽度）。

        ⚠ 轮换池**运行时从库里取**（⛔ 不写死 —— 写死的名单会腐烂，且与「谁是新的大票」脱节）。
        ⚠ 取不到就**退化成只有锚点**（⛔ 不抛 —— 哨兵⛔ 绝不能把流水线带崩）。
        """
        out = list(self._CANARY_ANCHORS)
        try:
            from sqlalchemy import text
            for pat in self._ROTATE_BANDS:
                rows = self.stock_repo.session.execute(text(
                    "SELECT code FROM stock_daily WHERE date=:d AND code LIKE :p "
                    "ORDER BY amount DESC LIMIT 60"
                ), {"d": target_date, "p": pat}).fetchall()
                codes = [r[0] for r in rows]
                if not codes:
                    continue
                k = min(self._ROTATE_PER_BAND, len(codes))
                # ⭐ 轮转：偏移由日期定 ⇒ 每天换一批，而【同一个 target_date 永远同一批】（可复现）
                off = target_date.toordinal() % len(codes)
                out += [codes[(off + i) % len(codes)] for i in range(k)]
        except Exception as e:  # noqa: BLE001
            logger.debug("轮换池取样跳过（退化为只用锚点）: %s", e)
        return tuple(dict.fromkeys(out))       # ⚠ 去重保序（锚点可能也在轮换池里）

    def _check_zzshare_crosscheck(self, target_date: date) -> None:
        try:
            from sqlalchemy import text
            from src.data.sources.zzshare_client import get_stock_daily as _zz
            date_str = target_date.strftime("%Y%m%d")
            for code in self._canaries_for(target_date):
                try:
                    df = _zz(code, date_str, date_str)
                except Exception:
                    continue
                if df is None or df.empty:
                    continue
                r = df.iloc[0]
                zz_close = float(r.get("close", 0) or 0)
                zz_vol = float(r.get("volume", 0) or 0)
                if zz_close <= 0 or zz_vol <= 0:
                    continue
                local = self.stock_repo.session.execute(text(
                    "SELECT close, volume FROM stock_daily WHERE code=:c AND date=:d"
                ), {"c": code, "d": target_date}).fetchone()
                if local is None:
                    continue
                lc, lv = local
                # close 偏差 > 2% 报警; volume 比值 > 2x 或 < 0.5x 报警(#229 的 100x 会触发)
                close_off = abs(lc - zz_close) / zz_close if zz_close else 0.0
                vol_ratio = (lv / zz_vol) if zz_vol else 1.0
                if close_off > 0.02:
                    logger.critical(
                        "CROSSCHECK close 偏差: %s local=%.3f zzshare=%.3f (%.1f%%)",
                        code, lc, zz_close, close_off * 100)
                if vol_ratio > 2.0 or vol_ratio < 0.5:
                    logger.critical(
                        "CROSSCHECK volume 偏差: %s local=%.0f zzshare=%.0f (ratio %.3f) — 疑似量纲 bug",
                        code, lv, zz_vol, vol_ratio)
        except Exception as e:  # noqa: BLE001
            logger.debug("zzshare 交叉核对跳过: %s", e)

    # A97 甲：存量日线污染的【历史维度】哨兵。
    #   ⚠ 与上面那道 zzshare 哨兵的分工：那道查**当天**的 close/volume（外源对照），
    #     这道查**全历史**的 隐含均价/均价（本地结构判据）⇒ 覆盖的是「某天写错、
    #     之后一直躺在库里」那一类（#229 的形态）。
    #   ⭐ 形状（外部顾问裁定）：**基线 + 只报新增**、**一次运行一行摘要**、
    #     **结构化产物**、**⛔ 不是 FATAL 闸**、**必须被消费**（返回值进 `result`，
    #     由 `web_server` 打印并推送 —— ⛔ 只打日志 = 「接了线但从未被看见」）。
    def _check_history_pollution(self, target_date: date) -> dict:
        """全历史结构判据扫描：`amount/volume` vs `(high+low+close)/3`。

        ⛔ 绝不 raise（哨兵把流水线带崩比漏报更坏）；⛔ 不给 FAIL。
        返回 `{scanned, checked_rows, candidates_total, new_count, new, baseline_file}`。

        ⚠ **增量与全量的一致性**（准则 15/20：修一个口径会移掉一条依赖它的隐性路径）：
        历史**回补**会往旧日期插行 ⇒ 只按 `date > scanned_through` 增量就会**看不见**它。
        故先比行数：`n_now - n_prev > (date > scanned_through 的行数)` ⇒ 有旧日期被回补
        ⇒ **强制全量重扫**。（两个计数都走索引，实测 0.13s / 0.07s 量级。）
        """
        out = {"scanned": None, "checked_rows": 0, "candidates_total": 0,
               "new_count": 0, "new": [], "baseline_file": _POLLUTION_BASELINE}
        try:
            from sqlalchemy import text
            s = self.stock_repo.session
            base = _load_pollution_baseline()
            known = set(base.get("fingerprints") or [])
            scanned_through = str(base.get("scanned_through") or "")
            n_prev = int(base.get("n_rows") or 0)

            n_now = int(s.execute(text("SELECT COUNT(*) FROM stock_daily")).scalar() or 0)
            if scanned_through:
                n_after = int(s.execute(text(
                    "SELECT COUNT(*) FROM stock_daily WHERE date > :d"
                ), {"d": scanned_through}).scalar() or 0)
            else:
                n_after = n_now
            # 需要全量重扫的三种情形（⛔ 缺任一条都会静默失明）
            need_full = (not scanned_through) or (n_now < n_prev) or (n_now - n_prev > n_after)

            params = {"lo": _POLLUTION_RATIO_LO, "hi": _POLLUTION_RATIO_HI}
            if need_full:
                sql = _POLLUTION_SQL.format(date_filter="")
                out["scanned"] = "full"
            else:
                sql = _POLLUTION_SQL.format(date_filter="AND date > :since")
                params["since"] = scanned_through
                out["scanned"] = "incremental"
            rows = s.execute(text(sql), params).fetchall()
            out["checked_rows"] = len(rows)

            found = {_pollution_fingerprint(r[0], r[1]) for r in rows}
            fresh = sorted(found - known)
            out["candidates_total"] = len(known | found)
            out["new_count"] = len(fresh)
            out["new"] = fresh

            # 基线滚动更新：新指纹并入；`n_rows` 取**本次真正扫过的时点**的库行数
            max_d = s.execute(text("SELECT MAX(date) FROM stock_daily")).scalar()
            _save_pollution_baseline({
                "scanned_through": str(max_d or scanned_through or ""),
                "n_rows": n_now,
                "fingerprints": sorted(known | found),
            })

            # ⭐ 一次运行一行摘要（无论有无新增都打 —— 否则「没跑」与「没发现」同形）
            if fresh:
                logger.warning(
                    "HISTORY POLLUTION: 新增 %d 个存量污染候选(基线 %d) — %s "
                    "（判据: amount/volume 与 (h+l+c)/3 比值出 [%.2f,%.2f]；"
                    "⚠ 极端振幅日会假阳性，先看 K 线再定性）",
                    len(fresh), len(known), ", ".join(fresh[:5]), _POLLUTION_RATIO_LO,
                    _POLLUTION_RATIO_HI)
            else:
                logger.info(
                    "HISTORY POLLUTION: 无新增（%s 扫描 %d 行，累计候选 %d）",
                    out["scanned"], len(rows), out["candidates_total"])
        except Exception as e:  # noqa: BLE001
            out["error"] = str(e)
            logger.debug("历史污染哨兵跳过: %s", e)
        return out


    # 5 个中证指数: 红利低波价格/全收益等。不在 sina 实时源(尤其 H20269/H20955 全收益
    # 指数无行情), 唯一覆盖源是 tushare pro.index_daily(ts_code=*.CSI)。09-08 之前这些
    # 指数靠一次性回补脚本喂、会滞后, 现接进每日盘后自愈(只补缺失日期, 不覆盖既有行)。
    _CSI_INDEX_CODES = ("000922", "930955", "H20269", "H20955", "H30269")

    def _fetch_csi_indices(self, target_date: date) -> int:
        """Fetch 5 CSI indices via tushare, insert-only (never overwrite existing).

        Self-healing: 拉最近 5 个自然日(覆盖周末 + tushare 发布延迟), 只补 (code,date)
        缺失行。失败不致命 —— 7 核心指数已由 sina 采好, 这里只 log warning 不 raise。
        """
        try:
            import math
            import os

            # 2026-11-05（`W10`）：凭据已移出仓库；顺序/回退/SUNSET 见 `src/utils/env_boot.py`。
            from src.utils.env_boot import load_env
            # ⚠ 2026-10-08：原来是裸 `load_dotenv(".env")` —— ⛔ cwd 相关（cwd ≠ 仓根时静默加载不到
            #   ⇒ 随后 token="" 走下面那条 "CSI indices skipped: no TUSHARE_TOKEN" warning，
            #   现象像「token 没配」而不是「路径没找对」）。
            #   ⇒ 由 `__file__` 推绝对路径（本仓已裁口径 `A-5e` D：锚定【项目根】，⛔ 不是 cwd）。
            _env_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            load_env(_env_root)
            import tushare as ts
            from sqlalchemy import select as _sel
            from src.data.storage.models import IndexDaily

            token = os.getenv("TUSHARE_TOKEN", "")
            if not token:
                logger.warning("CSI indices skipped: no TUSHARE_TOKEN")
                return 0
            ts.set_token(token)
            pro = ts.pro_api()

            def _f(v):
                try:
                    fv = float(v)
                    return None if math.isnan(fv) else fv
                except (TypeError, ValueError):
                    return None

            start = (target_date - timedelta(days=5)).strftime("%Y%m%d")
            end = target_date.strftime("%Y%m%d")
            count = 0
            for code in self._CSI_INDEX_CODES:
                try:
                    df = pro.index_daily(ts_code=code + ".CSI",
                                         start_date=start, end_date=end)
                except Exception as e:  # noqa: BLE001
                    logger.warning("tushare index_daily failed", code=code, error=str(e))
                    continue
                if df is None or len(df) == 0:
                    continue
                for _, r in df.iterrows():
                    td = str(r["trade_date"])
                    if len(td) != 8:
                        continue
                    trade_date = date(int(td[:4]), int(td[4:6]), int(td[6:8]))
                    existing = self.index_repo.session.execute(
                        _sel(IndexDaily).where(
                            IndexDaily.code == code, IndexDaily.date == trade_date)
                    ).scalars().first()
                    if existing is not None:
                        continue  # insert-only, 不覆盖既有行(保留原 eastmoney/tushare 口径)
                    self.index_repo.session.add(IndexDaily(
                        code=code, date=trade_date,
                        open=_f(r.get("open")), high=_f(r.get("high")),
                        low=_f(r.get("low")), close=_f(r.get("close")),
                        pre_close=_f(r.get("pre_close")), volume=_f(r.get("vol")),
                        amount=_f(r.get("amount")), change_pct=_f(r.get("pct_chg")),
                    ))
                    count += 1
            self.index_repo.session.commit()
            if count:
                logger.info("CSI indices via tushare", count=count)
            return count
        except Exception as e:  # noqa: BLE001
            try:
                self.index_repo.session.rollback()
            except Exception:
                pass
            logger.warning("CSI indices fetch failed", error=str(e))
            return 0

    # ============================================================
    # Stage 2: Money Flow
    # ============================================================

    def fetch_money_flow(self, target_date: date) -> dict:
        """Fetch money flow data.

        Args:
            target_date: Trading date.

        Returns:
            Dict with counts.
        """
        date_str = target_date.strftime("%Y%m%d")
        lookback_start = (target_date - timedelta(days=30)).strftime("%Y%m%d")
        result = {}

        # ★ 2026-09-22（用户指令：「已经不再公布，所以不用拉数据，之前的数据留着」）
        #   **北向资金自 2024-08-19 起停止披露**（沪深港通取消实时净买入额）——
        #   源端此后只返回「只有日期、各字段全 NULL」的行。
        #   ⇒ **不再拉取、不写任何新行**；2024-08 及之前的历史**原样保留**。
        #
        #   ⚠ 原实现调 `fetch_northbound_flow/stocks`，而 `akshare_client.py:595` 用的是
        #     `symbol="北上"` —— akshare 1.18.79 只认 `北向资金 / 沪股通 / 深股通`
        #     ⇒ **恒 KeyError**，被原来的 bare except 吞成 0 行。
        #   ⚠⚠ **那个 KeyError 从此不算缺陷** —— 我们本来就不要这份数据。
        #     **不要为了「消掉报错」去改那个 symbol**：那会让源端那些只有日期的占位行
        #     重新写进 `northbound_flow`（2025 年已有 237 行这样的噪音）。
        #   ✅ 历史回补入口仍保留且**未改动**：`backfill_northbound.py`（它用的是正确 symbol，
        #     是 2024 及以前那批数据当初的来源）。
        result["northbound_flow"] = "skipped: 2024-08-19 起停披露（用户 2026-09-22 指令，历史保留）"
        result["northbound_stocks"] = "skipped: 同上"

        # Margin trading
        try:
            from src.data.market.margin import fetch_margin_data
            margin_count = fetch_margin_data(
                self.akshare_client, self.margin_repo, lookback_start, date_str,
            )
            result["margin"] = margin_count
        except ImportError:
            logger.warning("Margin module not available yet")
        except Exception as e:
            logger.error("Margin fetch failed", error=str(e))

        # Dragon tiger (母表)
        try:
            from src.data.market.dragon_tiger import fetch_dragon_tiger
            dt_count = fetch_dragon_tiger(
                self.akshare_client, self.dragon_tiger_repo, target_date,
            )
            result["dragon_tiger"] = dt_count
        except ImportError:
            logger.warning("Dragon tiger module not available yet")
        except Exception as e:
            logger.error("Dragon tiger fetch failed", error=str(e))

        # Dragon tiger 席位明细(dragon_tiger_seat): dt_inst_net/smart_analyst 因子的
        # inst_net 输入来源。fetch_dragon_tiger_seats 是独立函数(urllib 直连东财 datacenter,
        # 不依赖 akshare_client/repo), 幂等(先 DELETE 当日再 INSERT)。
        # 09-08 修复: 此前该函数是孤儿(全库无调用点), 席位明细靠不稳定旁路 → 07-03~08-23
        # 断档 53 天, dt_inst_net/smart_analyst 信号停在 07-16(见 [[finagent-csi-index-daily-wiring]]
        # 同批「检查昨日数据」)。现接进每日管线自愈, 与母表各自独立 try(一处失败不拖另一处)。
        try:
            from src.data.market.dragon_tiger import fetch_dragon_tiger_seats
            seat_count = fetch_dragon_tiger_seats(target_date)
            result["dragon_tiger_seats"] = seat_count
        except ImportError:
            logger.warning("Dragon tiger seats module not available yet")
        except Exception as e:
            logger.error("Dragon tiger seats fetch failed", error=str(e))

        return result

    # ============================================================
    # Stage 3: News
    # ============================================================

    def fetch_and_analyze_news(self) -> dict:
        """Scrape news from all sources and run NLP analysis.

        Returns:
            Dict with article count and analysis stats.
        """
        from src.data.news.scraper import scrape_all_sources
        from src.data.news.nlp_pipeline import (
            extract_keywords, extract_entities, detect_category,
        )
        from src.data.news.sentiment import (
            analyze_sentiment_rule, estimate_market_impact,
        )
        from src.data.news.policy_extractor import is_policy_article
        from src.data.storage.models import NewsArticle, NewsSentiment, PolicyEvent

        result = {"articles_scraped": 0, "analyzed": 0, "policy_detected": 0}

        try:
            # Scrape
            articles = scrape_all_sources(max_per_source=100)
            result["articles_scraped"] = len(articles)

            # --- Phase 1: bulk dedup check (single query instead of 200) ---
            article_urls = [(a["source"], a.get("url", "")) for a in articles[:200]]
            existing_urls = set()
            if article_urls:
                from sqlalchemy import select as _select2
                existing_rows = self.news_repo.session.execute(
                    _select2(NewsArticle.source, NewsArticle.url)
                    .where(NewsArticle.url != "")
                ).fetchall()
                existing_urls = {(r[0], r[1]) for r in existing_rows}

            # --- Phase 2: batch add articles, then flush once ---
            new_articles = []  # (article_obj, article_data_dict)
            seen_batch = set()  # 批内 (source,url) 去重: 语义去重(0.7阈值)抓不到同 url 异标题
            for article_data in articles[:200]:
                key = (article_data["source"], article_data.get("url", ""))
                if key in existing_urls and key[1]:
                    continue
                if key in seen_batch:
                    continue
                seen_batch.add(key)
                category = detect_category(
                    (article_data.get("title", "") + " " +
                     article_data.get("content", ""))
                )
                article = NewsArticle(
                    source=article_data["source"],
                    title=article_data["title"],
                    content=article_data.get("content", ""),
                    summary=article_data.get("summary", ""),
                    url=article_data.get("url", ""),
                    publish_time=article_data.get("publish_time") or datetime.now(),
                    category=category,
                    # ⚠⚠ 2026-09-25（`W48` 普查）：**这一处与 `:1033/:1034/:1055/:1056` 是同一类** ——
                    #   列名以 `_json` 结尾、而写者用 `str()`（Python repr，**不是 JSON**）。
                    #   ⇒ 任何 `json.loads` 消费方必抛。实测：`entities_json` 非法 1,823/2,711、
                    #   **`keywords_json` 非法 2,711/2,711（100%）**。
                    #   ⛔ 只修分片报的那一列 = **半个修复** ⇒ 本类的 5 处一起改。
                    tags_json=json.dumps(article_data.get("tags", ""), ensure_ascii=False),
                    is_analyzed=False,
                )
                new_articles.append((article, article_data))

            if new_articles:
                # 幂等批量落库: 单条 (source,url) 冲突静默跳过(ON CONFLICT DO NOTHING),
                # 避免一条重复 abort 整批 → analyzed 全 0 + 当天新闻 0 入库(09-11 实锤)。
                from sqlalchemy import tuple_ as _tuple_na
                from sqlalchemy import select as _sel_na
                from sqlalchemy.dialects.sqlite import insert as sqlite_insert
                rows = [{
                    "source": a.source, "title": a.title, "content": a.content,
                    "summary": a.summary, "url": a.url, "publish_time": a.publish_time,
                    "category": a.category, "tags_json": a.tags_json, "is_analyzed": False,
                } for a, _ in new_articles]
                self.news_repo.session.execute(
                    sqlite_insert(NewsArticle).on_conflict_do_nothing(
                        index_elements=["source", "url"]),
                    rows,
                )
                self.news_repo.session.flush()

                # 拿本次真正落库行的 id(冲突被跳过的行查不到 → 不进 sentiment)
                id_by_key = {}
                keys = [(a.source, a.url) for a, _ in new_articles]
                if keys:
                    got = self.news_repo.session.execute(
                        _sel_na(NewsArticle.id, NewsArticle.source, NewsArticle.url)
                        .where(_tuple_na(NewsArticle.source, NewsArticle.url).in_(keys))
                    ).fetchall()
                    id_by_key = {(r[1], r[2]): r[0] for r in got}

                sentiment_batch = []
                policy_count = 0
                for article, article_data in new_articles:
                    article_id = id_by_key.get((article.source, article.url))
                    if article_id is None:
                        continue  # 该条 (source,url) 冲突被跳过, 不进 sentiment
                    article.id = article_id
                    try:
                        text = article.title
                        if article.content:
                            text += " " + article.content[:2000]
                        sentiment_result = analyze_sentiment_rule(text)
                        keywords = extract_keywords(text)
                        entities = extract_entities(text)
                        impact = estimate_market_impact(
                            sentiment_result["score"],
                            sentiment_result["confidence"],
                            article.category or "general",
                        )
                        sentiment_batch.append(NewsSentiment(
                            article_id=article.id,
                            sentiment_score=sentiment_result["score"],
                            sentiment_label=sentiment_result["label"],
                            # Analysis time: was never written, so every row
                            # had analyzed_at NULL and a "when was this
                            # scored" question had no answer.
                            analyzed_at=datetime.now(),
                            # ⚠ 同 `:977` 那一类（`_json` 列用 `str()` 落库 ⇒ 不是 JSON）。
                            #   ⛔ 不加 `default=str`：那会把「不可序列化的值」**静默字符串化**
                            #   ⇒ 宁可在这里响亮失败，也别再造一列「看着是 JSON 其实不是」。
                            keywords_json=json.dumps(keywords, ensure_ascii=False),
                            entities_json=json.dumps(entities, ensure_ascii=False),
                            market_impact=impact,
                        ))
                        article.is_analyzed = True
                        result["analyzed"] += 1

                        if is_policy_article(article.title, article.content):
                            from src.data.news.policy_extractor import extract_policy_event
                            policy = extract_policy_event(
                                article.title, article.content,
                                article.source,
                                article.publish_time.date() if article.publish_time else date.today(),
                            )
                            if policy:
                                pe = PolicyEvent(
                                    title=policy["title"], source=policy["source"],
                                    department=policy["department"],
                                    publish_date=policy["publish_date"],
                                    category=policy["category"],
                                    summary=policy["summary"],
                                    impact_score=policy["impact_score"],
                                    # ⚠ 同 `:977` / `:1033` 那一类（`_json` 列用 `str()` 落库）。
                                    affected_sectors_json=json.dumps(policy["affected_sectors"], ensure_ascii=False),
                                    affected_stocks_json=json.dumps(policy["affected_stocks"], ensure_ascii=False),
                                    url=article.url,
                                )
                                self.policy_repo.session.add(pe)
                                policy_count += 1
                    except Exception as e:
                        logger.debug("Article analysis failed", error=str(e)[:100])
                        continue

                if sentiment_batch:
                    self.news_repo.session.add_all(sentiment_batch)
                self.news_repo.session.commit()
                if policy_count > 0:
                    self.policy_repo.session.commit()
                    result["policy_detected"] += policy_count

        except Exception as e:
            logger.error("News scraping failed", error=str(e))
            result["error"] = str(e)

        logger.info(
            "News pipeline complete",
            scraped=result["articles_scraped"],
            analyzed=result["analyzed"],
            policies=result["policy_detected"],
        )

        return result

    # ============================================================
    # Stage 4: Policy Extraction
    # ============================================================

    def extract_policy_events(self, target_date: date) -> dict:
        """Extract policy events from recent news.

        Args:
            target_date: Target date.

        Returns:
            Dict with policy count.
        """
        # Policy extraction is done inline during news analysis (Stage 3)
        # This stage exists for when you want to re-extract from stored articles
        return {"note": "Policy extraction done inline in Stage 3 (news)"}
