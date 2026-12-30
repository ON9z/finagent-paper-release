"""重放宇宙对齐（阶段②）。

真实盘扫描池**不是全宇宙**（trading_daemon.py:688-734）：
- 核心扫描(每个 tick)：持仓 + 活跃池(Top60) + **流动性股票池(Top50)** + **流动性 ETF 池(Top15)**。
- 全量扫描(每 FULL_SCAN_EVERY_N tick)：轮询 750 只全宇宙分批 + 热点池(Top80)。

⚠⚠ **2026-10-03 订正 —— 下面这段「关键发现」与现码【相反】，⛔ 别再照它推。**
（旧结论：`%10==0` 全扫只落在一个账户 ⇒「猎豹稳态只跑核心扫描」。）
现码的全扫判定走**每账户** `_acct_tick`（`trading_daemon.py` 的 `__init__` 逐字记着原因：
`_tick_counter % 10`「只有其中一个账户能命中，另一个**永远轮不到全扫**」），
且 `_full_phase = 0 if portfolio_name == "portfolio_2" else FULL_SCAN_EVERY_N // 2`
（`FULL_SCAN_EVERY_N = 10`）⇒ 相位错开半周期（猎豹 5 / 鳄鱼 0）
⇒ **两个账户各自每 10 个「自己的」tick 全扫一次**，750 轮转**不再**是鳄鱼独有。
⚠ 核心扫描池仍基于 `MAX(date) WHERE close>0`(=前一日收盘, 盘中恒定) ⇒ 真实盘猎豹的
宇宙 =「核心有界池(每 tick)」+「750 轮转分批(每 10 tick)」+ 热点注入。
⭐ **2026-10-06 —— 补轮转【已实现】**（账本 `57` / 2026-09-28 外部裁定「最小正确粒度 =
决策时刻的可见性」，`docs/audit-staleness-20260925/deepseek-replay-universe-granularity-20260928.md`）：
- `hunter_visible_pool(day, decision_time)` = 核心池 ∪ **该时刻已扫过的 750-轮转批**；
- 轮转可见性由本模块**唯一一份**调度函数给出（`scanned_batch_indices` / `rotation_batch_index` /
  `is_full_scan_tick` / `hunter_tick_at`），与 `trading_daemon.py` 的
  `_acct_tick`/`_full_phase`/`offset` **逐字同源**，并有 parity 测试锁住那份一致；
- ⛔ `hunter_core_pool` 仍只 = 「核心池」（每 tick 都可见的那部分），其语义**未改**；
- ⚠ `hunter_scan_pool(day)`（**不传** `decision_time`）仍**只给核心池** = 旧行为（对猎豹是**低估**）。
  ⛔ 默认不纳入轮转 = **有意**：纳入会改变 replay 回测结果, 属『一个决定』（账本 `57`），
  须显式传 `decision_time` 才启用。

本模块复刻该固定池的三分量（活跃/流动性股/流动性ETF），持仓由重放账户逐帧累积后前置。
时点口径：重放日 X 对应 `MAX(date) WHERE date<X AND close>0`，无未来函数。

注意：`stock_daily.turnover`(换手率) 在 08-20~08-24 几乎全为 0(数据源间歇性缺失)，
导致活跃池 `turnover>0.01` 过滤后为空——真实盘 `build_activity_pool` 同样看到空，
故重放空活跃池是**忠实**的，非 bug。
"""

from __future__ import annotations

import sqlite3
from datetime import date, datetime as _dt, time as _time, timedelta
from typing import Optional

from src.utils.st_filter import SQL_NOT_ST_NAME   # ⭐ 总账 #201：ST 判定单一事实源

MARKET_DATA_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# ── 轮转调度常量：⛔ 必须与 src/agent/trading_daemon.py 同值（见下方 parity 说明） ──
FULL_SCAN_EVERY_N = 10        # ← trading_daemon.py:43（全扫周期, 单位 = 该账户自己的 tick）
ROTATION_BATCH_SIZE = 750     # ← trading_daemon.py:41 MAX_SYMBOLS（每批轮转只数）
HUNTER_FULL_PHASE = FULL_SCAN_EVERY_N // 2   # ← portfolio_name != "portfolio_2" ⇒ 猎豹相位 5
CROCODILE_FULL_PHASE = 0                     # ← portfolio_name == "portfolio_2" ⇒ 鳄鱼相位 0

# 猎豹实际被调用 `_execute_trading_cycle` 的 session（trading_daemon.py:778 的 gate，
# 与 driver.py:351 `_HUNTER_TRADE_SESSIONS` 同集合）。
HUNTER_TRADE_SESSIONS = frozenset({"normal_trading", "closing_rush", "morning_close"})
# 各 session 的 tick 间隔（秒）：trading_daemon.py:434-441 的 sleep（不含 cycle 时长）。
_SESSION_TICK_SECONDS = {"closing_rush": 45, "normal_trading": 60, "morning_close": 60}

# ⚠ `_detect_session` 惰性缓存（首调时才 import trading_daemon，避免模块导入期副作用）。
_DETECT_SESSION = None


def prev_trading_day(day: date, db: str = MARKET_DATA_DB) -> Optional[str]:
    """day 之前的最近一个「有 close>0 收盘 bar」的交易日（字符串，供 SQL 复用）。"""
    conn = sqlite3.connect(db, timeout=10)
    try:
        row = conn.execute(
            "SELECT MAX(date) FROM stock_daily WHERE date<? AND close>0",
            (day.isoformat(),)).fetchone()
        return row[0] if row and row[0] else None
    finally:
        conn.close()


def _pool_query(sql: str, prev: str, db: str) -> list[str]:
    conn = sqlite3.connect(db, timeout=10)
    try:
        return [r[0] for r in conn.execute(sql, (prev,))]
    finally:
        conn.close()


def hunter_stock_pool(day: date, db: str = MARKET_DATA_DB) -> list[str]:
    """Top50 流动性股票（非 ETF/非北交所，amount>1000万，按 amount 降序）。

    与 trading_daemon.py:717-721 的 `_cached_stock_pool` 同口径，仅把「最新收盘日」
    换成「重放日前一交易日」。
    """
    prev = prev_trading_day(day, db)
    if not prev:
        return []
    sql = (
        "SELECT code FROM stock_daily WHERE date=? AND close>0 AND amount>10000000 "
        "AND code NOT LIKE '1%' AND code NOT LIKE '5%' AND code NOT LIKE '8%' "
        "AND code NOT LIKE '92%' "
        "ORDER BY amount DESC LIMIT 50"
    )
    return _pool_query(sql, prev, db)


def hunter_etf_pool(day: date, db: str = MARKET_DATA_DB) -> list[str]:
    """Top15 流动性 ETF（51%/15%/58% 前缀，非债券 ETF 511%，amount>500万）。

    与 trading_daemon.py:722-726 的 `_cached_etf_pool` 同口径。
    """
    prev = prev_trading_day(day, db)
    if not prev:
        return []
    sql = (
        "SELECT code FROM stock_daily WHERE date=? AND close>0 AND amount>5000000 "
        "AND (code LIKE '51%' OR code LIKE '15%' OR code LIKE '58%') "
        "AND code NOT LIKE '511%' ORDER BY amount DESC LIMIT 15"
    )
    return _pool_query(sql, prev, db)


def hunter_activity_pool(
    day: date,
    db: str = MARKET_DATA_DB,
    min_amount: float = 20_000_000,
    min_turnover: float = 0.01,
    pool_size: int = 60,
) -> list[str]:
    """Top N 活跃股（复刻 HunterStrategy.build_activity_pool，时点化）。

    activity score = norm(amount)×0.4 + norm(turnover)×0.3 + norm(|change_pct|)×0.3。
    真实盘用 `MAX(date) WHERE close>0`(=盘中读到的最新收盘 bar=前一日, 全天恒定)，
    重放日 X 对应 `MAX(date) WHERE date<X`。默认用 DEFENSIVE 参数(min_amount=2000万/
    turnover=1%/pool_size=60)；aggressive 模式阈值更松(1000万/0.5%/80)，阶段②按模式切换。
    """
    prev = prev_trading_day(day, db)
    if not prev:
        return []
    conn = sqlite3.connect(db, timeout=10)
    try:
        rows = conn.execute(
            "SELECT sd.code, sd.amount, sd.turnover, sd.change_pct "
            "FROM stock_daily sd JOIN stocks s ON s.code=sd.code "
            "WHERE sd.date=? AND sd.close>0 AND sd.amount>? AND sd.turnover>? "
            "AND " + SQL_NOT_ST_NAME + " AND sd.code NOT LIKE '92%' "
            "AND sd.code NOT LIKE '8%' AND sd.code NOT LIKE '4%'",
            (prev, min_amount, min_turnover)).fetchall()
    finally:
        conn.close()
    if not rows:
        return []

    amounts = [r[1] for r in rows]
    turnovers = [r[2] or 0 for r in rows]
    changes = [abs(r[3] or 0) for r in rows]

    def _norm(vals):
        vmin, vmax = min(vals), max(vals)
        if vmax == vmin:
            return [0.5] * len(vals)
        return [(v - vmin) / (vmax - vmin) for v in vals]

    n_a, n_t, n_c = _norm(amounts), _norm(turnovers), _norm(changes)
    scored = [(rows[i][0], n_a[i] * 0.4 + n_t[i] * 0.3 + n_c[i] * 0.3)
              for i in range(len(rows))]
    scored.sort(key=lambda x: x[1], reverse=True)
    return [s[0] for s in scored[:pool_size]]


def hunter_core_pool(day: date, db: str = MARKET_DATA_DB) -> set[str]:
    """猎豹核心扫描宇宙 = 活跃池(Top60) + 流动性股票池(Top50) + 流动性 ETF 池(Top15)。

    这是真实盘猎豹在【核心扫描】那个 tick 实际喂给 _scan_signals 的股票集合(不含持仓——
    持仓跨日状态，由重放账户逐帧累积)。盘中恒定(都基于前一日收盘)。
    ⚠ 2026-10-03 订正：原文写「非全市场、非 750 轮转(那是鳄鱼行为)」——**与现码相反**。
    真实盘猎豹也走全扫（每 `FULL_SCAN_EVERY_N` 个自己的 tick，见 `trading_daemon.py`
    的 `_acct_tick` / `_full_phase`）⇒ 本函数**只覆盖核心扫描**，用作猎豹宇宙时是低估的。
    ⚠ 补轮转 = 架构决定，见账本 `57`；⛔ 本轮不动实现。
    """
    return set(hunter_activity_pool(day, db)
               + hunter_stock_pool(day, db)
               + hunter_etf_pool(day, db))


def hunter_scan_pool(
    day: date,
    decision_time=None,
    db: str = MARKET_DATA_DB,
    account: str = "hunter",
    include_rotation: bool = True,
) -> set[str]:
    """核心扫描宇宙；传 `decision_time` 时**并入该时刻已扫过的 750-轮转批**。

    ⚠ `decision_time=None`（默认）⇒ **只返回核心池** = 旧行为（对猎豹是**低估**）。
    ⛔ 默认不改 = 有意：把轮转纳入会改变 replay 回测结果，属『一个决定』（账本 `57`）。
    要看「含轮转」的真实可见宇宙，显式传 `decision_time`（见 `hunter_visible_pool`）。
    保留 `day` 位置形参以兼容 driver 的 `universe="pool"` 调用。
    """
    if decision_time is None or not include_rotation:
        return hunter_core_pool(day, db)
    return hunter_visible_pool(day, decision_time, account=account, db=db)


# =====================================================================
# 750-轮转的【可见性调度】—— 本模块唯一一份，live 与 replay 必须共用
# ---------------------------------------------------------------------
# 外部裁定逐字（docs/audit-staleness-20260925/deepseek-replay-universe-granularity-20260928.md）:
#   「最小正确粒度是【决策时刻的可见性】……正确抽象：`universe(day, decision_time)`，
#     主循环可日频，但每次决策/成交必须查该时刻是否已扫过」；
#   「等价不要求全 tick 重放，但必须共用同一可见性调度函数」。
# ⇒ 下面 4 个纯函数就是那份「共用调度函数」。⛔ 别在别处重写 `% FULL_SCAN_EVERY_N`
#   或 `// FULL_SCAN_EVERY_N % num_batches` —— 两处各写一份必然分叉。
# ⚠ 交易端目前**尚未 import** 本段（改实盘 tick 路径 = 另一个决定）；为防分叉，
#   `tests/test_replay_rotation_parity.py` 用**解析交易端源码**的方式锁住两处同式。
# =====================================================================

def is_full_scan_tick(at: int, phase: int) -> bool:
    """该账户第 `at` 个 tick 是否落全扫。与 `trading_daemon.py:914` 逐字同式。"""
    return (at % FULL_SCAN_EVERY_N) == phase


def rotation_batch_index(at: int, n_batches: int) -> int:
    """第 `at` 个 tick（若为全扫 tick）扫到的批号。与 `trading_daemon.py:936` 逐字同式。"""
    return (at // FULL_SCAN_EVERY_N) % max(1, n_batches)


def scanned_batch_indices(at: int, n_batches: int, phase: int) -> set[int]:
    """截至该账户第 `at` 个 tick，**已经扫过**的批号集合（含恰在 `at` 扫的那批）。

    ⚠ 只收「扫描 tick ≤ at」的批 ⇒ 这是 **as-of 可见性**，无未来函数。
    """
    out: set[int] = set()
    k = 0
    while True:
        tick = phase + FULL_SCAN_EVERY_N * k
        if tick > at:
            break
        if tick >= 1:                      # tick 从 1 起（_acct_tick 首调 = 1）
            out.add(rotation_batch_index(tick, n_batches))
        k += 1
    return out


def _as_time(v) -> _time:
    """把 `time`/`datetime`/"HH:MM"/"HH:MM:SS"/"YYYY-MM-DD HH:MM:SS" 归一成 `time`。"""
    if isinstance(v, _dt):
        return v.time()
    if isinstance(v, _time):
        return v
    s = str(v).strip()
    if " " in s:                           # 带日期前缀 ⇒ 取时刻
        s = s.split(" ")[-1]
    hms = s.split(":")
    hh = int(hms[0])
    mm = int(hms[1]) if len(hms) > 1 else 0
    ss = int(hms[2]) if len(hms) > 2 else 0
    return _time(hh, mm, ss)


def hunter_tick_at(decision_time, sessions: frozenset = HUNTER_TRADE_SESSIONS) -> int:
    """把「决策时刻」投影到猎豹当日第几个**可扫 tick**（1-based，≈ live `_acct_tick`）。

    ⚠⚠ **这是一座【近似桥】，⛔ 不是精确复刻**：live 的 tick 间隔 = `sleep + cycle 时长`
      （`SCAN_INTERVAL=60s`；`closing_rush` 走 45s，见 `trading_daemon.py:434-441`），
      而 cycle 时长随网络/批量不定。本函数按「**每个可扫分钟 = 60/tick_seconds 个 tick**」
      累加（`_SESSION_TICK_SECONDS`），再向下取整。
    ⚠ 据此：❌ 只可用于【研究 / 同分布】口径的 replay（裁定 §3）；
      ⛔ **不可**用于可执行订单 / 容量 / 风控 / 逐笔对账 —— 那种场合必须【等价】=
      与 live 共用同一 tick 源（裁定 §3），而本函数只是它的日频近似。
    ⚠ 「扫描到 ≠ 可交易」（裁定 §5）：本函数只管**可见性**，不管停牌/涨跌停/报价延迟。
    """
    global _DETECT_SESSION
    if _DETECT_SESSION is None:
        from src.agent.trading_daemon import _detect_session
        _DETECT_SESSION = _detect_session
    t = _as_time(decision_time)
    if t < MORNING_OPEN:
        return 0
    if t > AFTERNOON_CLOSE:
        t = AFTERNOON_CLOSE
    ticks = 0.0
    cur = MORNING_OPEN
    while cur <= t:
        sess = _DETECT_SESSION(cur)
        if sess in sessions:
            ticks += 60.0 / _SESSION_TICK_SECONDS.get(sess, 60)
        cur = (_dt.combine(date(2000, 1, 1), cur) + timedelta(minutes=1)).time()
    return int(ticks)


# 交易时段界（⛔ 与 trading_daemon.py:30-35 同值；本模块不 import 它以保持轻量）。
MORNING_OPEN = _time(9, 30)
AFTERNOON_CLOSE = _time(15, 0)


def hunter_rotation_universe(day: Optional[date] = None, db: str = MARKET_DATA_DB) -> list[str]:
    """750-轮转的底层**有序**宇宙（= `trading_daemon.py:926-931` 的 `stocks` 全表 SQL）。

    ⚠ 与现码逐字同口径：排除退市 + 北交所(4/8/92 前缀)；`ORDER BY code`（轮转靠 OFFSET 切片）。
    ⚠ `day` 不参与该 SQL（`stocks` 是当日快照表，无日期列）——保留形参只为 API 一致。
    """
    conn = sqlite3.connect(db, timeout=10)
    try:
        rows = conn.execute(
            "SELECT code FROM stocks "
            "WHERE (delist_date IS NULL OR delist_date = '') "
            "AND code NOT LIKE '4%' AND code NOT LIKE '8%' AND code NOT LIKE '92%' "
            "ORDER BY code").fetchall()
    finally:
        conn.close()
    return [str(r[0]).zfill(6) for r in rows]


def hunter_rotation_batches(
    day: Optional[date] = None,
    db: str = MARKET_DATA_DB,
    batch_size: int = ROTATION_BATCH_SIZE,
) -> list[list[str]]:
    """轮转宇宙按 `batch_size` 切批（= 现码 `num_batches = ceil(total/750)` 的切片）。

    ⚠ 用 **ceil** 切（尾批不满 750 也保留）—— 与 `trading_daemon.py:933` 的
      `-(-total // MAX_SYMBOLS)` 同口径；整除切会**静默丢尾批**（现码注释逐字记着这个坑）。
    """
    uni = hunter_rotation_universe(day, db)
    return [uni[i:i + batch_size] for i in range(0, len(uni), batch_size)] or [[]]


def hunter_scanned_rotation(
    day: Optional[date] = None,
    at: int = 0,
    account: str = "hunter",
    db: str = MARKET_DATA_DB,
) -> list[str]:
    """截至该账户第 `at` 个 tick，**已扫过**的轮转票（按批号升序拼接，批内保序）。"""
    batches = hunter_rotation_batches(day, db)
    phase = HUNTER_FULL_PHASE if account == "hunter" else CROCODILE_FULL_PHASE
    idxs = sorted(scanned_batch_indices(at, len(batches), phase))
    return [c for i in idxs for c in batches[i]]


def hunter_visible_pool(
    day: date,
    decision_time=None,
    account: str = "hunter",
    db: str = MARKET_DATA_DB,
    include_rotation: bool = True,
) -> set[str]:
    """⭐ 宇宙 API 的【决策时刻】版本（裁定 §2 的形状）。

    返回「在 `decision_time` 这一刻，实盘猎豹**实际可见**的股票集合」=
        核心池（每 tick 可见, 基于前一日收盘）
      ∪ 已扫过的 750-轮转批（每 `FULL_SCAN_EVERY_N` 个该账户 tick 扫一批）。

    `decision_time=None` 或 `include_rotation=False` ⇒ 退化为 `hunter_core_pool`（旧行为）。
    """
    core = hunter_core_pool(day, db)
    if not include_rotation or decision_time is None:
        return core
    at = hunter_tick_at(decision_time)
    return core | set(hunter_scanned_rotation(day, at, account, db))


# ─────────────────────────────────────────────────────────────────────
# D12：replay 通过判据（账本 `57` 逐字「没写测什么/几天/什么算过 ⇒ 永不闭」）
# ---------------------------------------------------------------------
# 依 2026-09-28 外部裁定 §1/§3 落成【可复跑】三件：replay 什么 / 几天 / 什么算过。
# ⚠ 阈值是【默认值】；裁定只说「超过容忍度」，未给数 ⇒ 这里是本模块自拟的默认,
#   若某天要让结论上线, 须把这几个数当『一个决定』另行裁定（⛔ 别默认它们成立）。
# ─────────────────────────────────────────────────────────────────────
D12_REPLAY_CRITERION = {
    "subject": (
        "A/B：同一批交易日、同一 rng_seed 下，跑猎豹盘中逐帧 replay 两次 —— "
        "(旧) universe 只给核心池 [hunter_scan_pool(day)] "
        "vs (新) universe 给『核心池 ∪ 决策时刻已扫过的轮转批』"
        "[hunter_visible_pool(day, decision_time=frame_ts)]。"
        "差异 = 轮转批带来的『额外可见标的』对信号/订单的影响。"
    ),
    "days": (
        "重放窗口 = 该窗口内**全部非稀疏**交易日（HistoricalQuotes.is_sparse == False，"
        "逐帧重放才有意义）；**下限 10 日**。稀疏日按 driver 的口径降级、不计入判据。"
    ),
    "pass": (
        "①【结构性, 恒须成立】逐日断言：可见集随 decision_time **单调不减**；"
        "任一批在**其扫描 tick 之前**不可见（无未来函数）；"
        "收盘时可见集 ⊇ 轮转宇宙（当日 121+ 个可扫 tick ⇒ ≥11 次全扫 ⇒ 11 批全覆盖）。"
        "②【统计性, 裁定 §3】把轮转相位/批次种子随机化 K≥5 组，比较每日 BUY 笔数与信号集："
        "若【中位日 BUY 笔数偏移 > 20%】或【信号集 Jaccard < 0.8】⇒ 判为『必须等价』"
        "（则通过 = replay 与 live 共用同一可见性调度函数且逐 (day, decision_time) 符号集一致）；"
        "否则『同分布』即通过。"
    ),
    "tolerance": {"median_daily_buy_shift_pct": 20.0, "signal_set_jaccard_min": 0.8,
                  "phase_seed_replicates": 5},
    "not_covered": (
        "本判据只管【轮转可见性】。⛔ 不覆盖：停牌/涨跌停/报价延迟（裁定 §5『扫描到≠可交易』）、"
        "以及换手/成本/容量/风控限额的同步重估（裁定 §4）。"
    ),
}
