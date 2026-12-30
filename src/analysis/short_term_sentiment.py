"""A股短线情绪指标 — 借鉴 Vibe-Astock 的「纯计算情绪周期」。

涨停池 / 连板梯队 / 赚钱效应 / 晋级率 / 情绪周期，全部用 stock_daily 的 close
日间变化纯计算，不经过 AI（数据直出，保证客观，AI 只做叙事）。

注意: 不依赖 change_pct/pre_close 字段（最新日期这些字段常为 0，不可靠），
直接用 close 的前后日变化计算涨跌幅。

Usage:
    from src.analysis.short_term_sentiment import get_sentiment_cycle
    cycle = get_sentiment_cycle("2026-08-14")
"""

import sqlite3
from datetime import date, datetime
from statistics import median

from src.utils.errors import DataNotAvailableError
from src.utils.logging_config import get_logger

logger = get_logger(__name__)

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def _limit_up_threshold(code: str) -> float:
    """涨停阈值（%），按板块。"""
    if code.startswith(("300", "301", "302", "688")):
        return 19.5  # 创业板/科创板 20%（容差）
    if code.startswith(("8", "4", "9")):
        return 29.5  # 北交所 30%（容差）
    return 9.5  # 主板 10%（容差）


def _load_daily_chg(trade_date: str, lookback: int = 10) -> dict:
    """加载截至 trade_date 最近 lookback 个交易日，每只股票的 {date: 涨跌幅%}。

    涨跌幅用 close 的前后日变化计算，不依赖 change_pct 字段。
    返回 {code: {date_str: chg_pct}}。
    """
    conn = sqlite3.connect(DB)
    dates = [r[0] for r in conn.execute(
        "SELECT DISTINCT date FROM stock_daily WHERE date<=? AND close>0 "
        "ORDER BY date DESC LIMIT ?", (trade_date, lookback + 1)).fetchall()]
    conn.close()
    if not dates:
        return {}

    # 一次性加载所有股票的 close（按 code,date 排序）
    conn = sqlite3.connect(DB)
    rows = conn.execute(
        "SELECT code, date, close FROM stock_daily "
        "WHERE date IN ({}) AND close>0 ORDER BY code, date".format(
            ",".join("?" for _ in dates)),
        dates,
    ).fetchall()
    conn.close()

    result = {}
    for code, d, close in rows:
        result.setdefault(code, []).append((d, close))

    chg_map = {}
    for code, series in result.items():
        for i in range(1, len(series)):
            prev_d, prev_close = series[i - 1]
            cur_d, cur_close = series[i]
            if prev_close > 0:
                chg_map.setdefault(code, {})[cur_d] = round((cur_close / prev_close - 1) * 100, 2)
    return chg_map


def get_limit_up_pool(trade_date: str) -> list[tuple]:
    """当日涨停池 [(code, chg_pct)]。"""
    chg_map = _load_daily_chg(trade_date)
    pool = []
    for code, days in chg_map.items():
        chg = days.get(trade_date)
        if chg is not None and chg >= _limit_up_threshold(code):
            pool.append((code, chg))
    return pool


def get_consecutive_boards(trade_date: str, max_lookback: int = 10) -> dict:
    """连板梯队: {连板数: [code]}（连续涨停天数）。"""
    chg_map = _load_daily_chg(trade_date, max_lookback)
    boards = {}
    for code, days in chg_map.items():
        # 按日期降序，从 trade_date 往前数连续涨停
        ordered = sorted(days.items(), reverse=True)
        # 从最新日期开始
        if not ordered or ordered[0][0] != trade_date:
            continue
        streak = 0
        for d, chg in ordered:
            if chg >= _limit_up_threshold(code):
                streak += 1
            else:
                break
        if streak >= 1:
            boards.setdefault(streak, []).append(code)
    return boards


def get_money_effect(prev_date: str, today: str) -> float:
    """赚钱效应: 昨日涨停股今日平均涨跌幅（%）。"""
    chg_map = _load_daily_chg(today)
    limit_codes = []
    for code, days in chg_map.items():
        if days.get(prev_date, 0) >= _limit_up_threshold(code):
            limit_codes.append(code)
    if not limit_codes:
        return 0.0
    rets = [chg_map[c].get(today) for c in limit_codes if chg_map[c].get(today) is not None]
    return round(sum(rets) / len(rets), 2) if rets else 0.0


def get_promotion_rate(prev_date: str, today: str) -> float:
    """晋级率: 昨日涨停股今日继续涨停的比例（%）。"""
    chg_map = _load_daily_chg(today)
    prev_limit = [c for c, days in chg_map.items() if days.get(prev_date, 0) >= _limit_up_threshold(c)]
    if not prev_limit:
        return 0.0
    promoted = sum(1 for c in prev_limit
                   if chg_map[c].get(today, 0) >= _limit_up_threshold(c))
    return round(promoted / len(prev_limit) * 100, 1)


def get_sentiment_cycle(trade_date: str) -> dict:
    """综合短线情绪周期判断。

    返回: 涨停数、连板梯队、赚钱效应、晋级率、情绪周期(冰点/启动/高潮/退潮)。
    """
    conn = sqlite3.connect(DB)
    prev_date = conn.execute(
        "SELECT MAX(date) FROM stock_daily WHERE date<? AND close>0", (trade_date,)).fetchone()[0]
    conn.close()

    pool = get_limit_up_pool(trade_date)
    boards = get_consecutive_boards(trade_date)
    money_effect = get_money_effect(prev_date, trade_date) if prev_date else 0.0
    promotion = get_promotion_rate(prev_date, trade_date) if prev_date else 0.0

    n_limit = len(pool)
    n_high = len([c for c in boards if c >= 3])

    # 情绪周期判定
    if n_limit < 30 and money_effect < 0:
        cycle = "冰点期"
    elif promotion >= 50 and money_effect > 2:
        cycle = "高潮期"
    elif money_effect < -2 or (n_limit < 40 and promotion < 25):
        cycle = "退潮期"
    else:
        cycle = "启动期"

    return {
        "date": trade_date,
        "涨停数": n_limit,
        "连板梯队": {k: len(v) for k, v in sorted(boards.items())},
        "最高连板": max(boards.keys()) if boards else 0,
        "赚钱效应": money_effect,
        "晋级率": promotion,
        "情绪周期": cycle,
    }


def _latest_date() -> str | None:
    """stock_daily 最新完整交易日 (close>0)。"""
    conn = sqlite3.connect(DB)
    try:
        row = conn.execute("SELECT MAX(date) FROM stock_daily WHERE close>0").fetchone()
        return row[0] if row else None
    finally:
        conn.close()


# ──────────────────────────────────────────────────────────────────────────
# as-of 日纪律 (2026-09-20 修「观察层静默丢一天」)
#
# 缺陷(实测, 见 docs/evidence-20260920-sentiment-coverage.md §4.1):
#   `record_*` 原先无参调用 ⇒ 日期落到 `MAX(源表)` 而不是**今天**。09-15 的 THS 数据
#   22:38 才落库, 而 18:30 的作业于是读到 MAX=09-14 ⇒ **重写了 09-14 那一行**
#   (幂等 REPLACE), 返回 True, 调度器记 ok。等 22:38 数据到位时当天已无第二次运行
#   ⇒ **09-15 的观察永久丢失, 而状态是 ok**。两张观察表自建成起只有 4 天数据。
#
# 判据: as-of 日 = 今天(或调度器显式传入的日), **永远不是源表 MAX**。源表还没到
#   今天 ⇒ 响亮失败(上抛→scheduler 记 failed), 不重写昨天、也不落「用 0 填充的假行」。
# ──────────────────────────────────────────────────────────────────────────

def _today() -> str:
    """as-of 日 = 本地日历日。独立成函数, 便于测试注入(守卫测试要造非今天场景)。"""
    return date.today().isoformat()


def _source_has_day(source_table: str, date_col: str, asof: str,
                    extra_where: str = "") -> bool:
    """as-of 日在源表里是否**真有**数据(表名/列名均为本模块字面量, 非外部输入)。"""
    conn = sqlite3.connect(DB)
    try:
        row = conn.execute(
            f"SELECT 1 FROM {source_table} WHERE {date_col}=?{extra_where} LIMIT 1",
            (asof,)).fetchone()
        return row is not None
    finally:
        conn.close()


def _require_asof_day(caller: str, source_table: str, date_col: str, asof: str,
                      extra_where: str = "") -> None:
    """as-of 日无数据 ⇒ 上抛 `DataNotAvailableError`(**不**返回 False 静默跳过)。

    静默跳过正是 09-15/09-16 丢观察的根因: 三个 `record_*` 各自 `except Exception:
    logger.warning + return False`, 从不上抛 ⇒ web_server 外层 `except` 永不触发
    ⇒ notifier 永不发送, 而 `scheduler_state.json` 记 `ok`。
    与仓库既有策略对齐 —— `factor_pnl`(web_server.py:2591/2599) 的同现象处理是
    「打印+notify+raise」, 注释写明「上抛→scheduler 记 failed(不再像旧版吞掉被误记 ok)」。
    """
    if _source_has_day(source_table, date_col, asof, extra_where):
        return
    conn = sqlite3.connect(DB)
    try:
        row = conn.execute(
            f"SELECT MAX({date_col}) FROM {source_table}").fetchone()
        latest = row[0] if row else None
    finally:
        conn.close()
    raise DataNotAvailableError(
        f"{caller}: as-of 日 {asof} 在 {source_table} 无数据(该表最新={latest})。"
        f"as-of 日取**今天**, 不用源表 MAX —— 顶替成 {latest} 会把昨天的行重写一遍"
        f"(幂等 REPLACE)并记 ok, 今天永久丢失。若 {asof} 是回补目标, 请先确认源数据已落库。")


# ──────────────────────────────────────────────────────────────────────────
# 「存在」≠「采全」: 当日宇宙完整性闸门 (2026-09-20)
#
# 缺陷(`_require_asof_day` **挡不住**的那一类): 09-15 的 `observation_sentiment` 行
# `collected_at=18:31:32` 记 **涨停 17 家**, 而事后重算 = **32 家**, `limitup_pool_ths`
# 独立口径也是 32。三路交叉 ⇒ 该行是**在 `stock_daily` 当日还没采完时算出来的**。
# 那行现在**还在库里、看起来完全正常** —— 「伪造行比缺行更坏」, 因为它冒充数据。
#
# 可证的推论: `sentiment_temperature` 当时走的是 `_latest_date() = MAX(date)`, 而存下来的
# 日期**是 09-15**(不是 09-14) ⇒ 18:31 时 09-15 **已在 表里但只有一部分行**。
# ⚠ **09-15 那一刻的行数事后不可复现**(`stock_daily` 无时间戳列, 09-15 的 stdout 日志已
#   被覆盖) ⇒ 本闸门的有效性**不能**用 09-15 事后证明, 只能用**合成半采态**喂靶(见
#   tests/test_observation_universe_guard.py)。
#
# 阈值标定(**先量分布再定, 不拍脑袋** —— `work-style-instrument-calibration-first`):
#   口径 `ratio = n(d) / median(n(d-20..d-1))`, 在 2016-01-04..2026-09-18 共 **2,584 个
#   交易日**上回放(只读):
#       min=0.9627  p01=0.9934  p05=0.9989  p50=1.0028   ← 正常日之间波动**极小**
#       最差的一天 = 2018-02-08 (0.9627, 崩盘+停牌潮那一簇, 02-02..02-22 连片 0.96~0.98)
#   候选阈值回放(假阳性 = 误杀真实采全日):  0.99→16 天 · 0.98→8 · **0.97→6** · 0.96→0
#   ⇒ 0.96 及以下在 10 年内**零假阳性**。
#   **取 0.95**(= 比 10 年最差还留 1.3pp 余量, 仍能抓住任何 ≥5% 的采集缺口)。
#   为何不更紧(0.96~0.99): 0.97 起就会误杀 2018-02 那 6 个**真实采全**的交易日。
#   为何不更松(0.90): 假阴性 = 一行**看不出来的污染数据**, 事后无法检测; 假阳性 =
#     调度器记 `failed` + 发通知 ⇒ **可事后回补**(09-15/09-16 正是这么补的)。
#     ⇒ 两个方向代价不对称,**宁紧勿松**。
#   ⚠ 适用边界: 本闸门只对 `stock_daily` 这类**宇宙型**表成立(行数天然稳定)。
#     对 `limitup_pool_ths` **不适用** —— 涨停家数本身日间就从 20 波动到 780, 比值判据
#     会毫无区分力。⇒ THS 的「部分落库」**本闸门覆盖不到**, 属已知未覆盖项。
# ──────────────────────────────────────────────────────────────────────────

_UNIVERSE_LOOKBACK = 20      # 滚动中位数的窗口(交易日)
_UNIVERSE_MIN_RATIO = 0.95   # 标定见上; 0.96 及以下 10 年零假阳性
_UNIVERSE_MIN_HISTORY = 5    # 历史不足这么多天 ⇒ 无法判定(放行 + warning, 见 docstring)


def _universe_ratio(asof: str) -> tuple[float, int, int] | None:
    """`stock_daily` 在 asof 日的行数 / 前 `_UNIVERSE_LOOKBACK` 个交易日行数的中位数。

    返回 `(ratio, n_asof, median)`; 历史不足 `_UNIVERSE_MIN_HISTORY` 天 ⇒ 返回 `None`
    (**无法判定**, 由调用方放行并记 warning —— 冷启动时没有基线可用)。
    """
    conn = sqlite3.connect(DB)
    try:
        n_asof = conn.execute(
            "SELECT COUNT(*) FROM stock_daily WHERE date=? AND close>0", (asof,)).fetchone()[0]
        prev = [r[0] for r in conn.execute(
            "SELECT COUNT(*) FROM stock_daily WHERE date<? AND close>0 "
            "GROUP BY date ORDER BY date DESC LIMIT ?",
            (asof, _UNIVERSE_LOOKBACK)).fetchall()]
    finally:
        conn.close()
    if len(prev) < _UNIVERSE_MIN_HISTORY:
        return None
    med = median(prev)
    return ((n_asof / med) if med else 0.0), n_asof, med


def _require_universe_complete(caller: str, asof: str) -> None:
    """as-of 日的 `stock_daily` 必须**采全**(不只是「存在」), 否则上抛。

    挡的是「源数据只落了一半就来算观察」—— 会写出一行**看起来正常、数值却错**的观察,
    比缺行更坏(缺行能被 COUNT 发现, 污染行不能)。
    """
    r = _universe_ratio(asof)
    if r is None:
        logger.warning(
            "%s: %s 前史不足 %d 个交易日, 无法判定宇宙完整性 ⇒ **放行**(冷启动窗口无基线)",
            caller, asof, _UNIVERSE_MIN_HISTORY)
        return
    ratio, n_asof, med = r
    if ratio >= _UNIVERSE_MIN_RATIO:
        return
    raise DataNotAvailableError(
        f"{caller}: as-of 日 {asof} 的 stock_daily **只落了一部分** —— "
        f"{n_asof} 行 / 前 {_UNIVERSE_LOOKBACK} 日中位 {med:.0f} 行 = {ratio:.4f}, "
        f"低于闸门 {_UNIVERSE_MIN_RATIO}(10 年 2,584 天零假阳性)。"
        f"此时算出的观察会**看起来正常但数值是错的**(实测 09-15 就是这么写成"
        f"「涨停 17 家」而真值 32 的) ⇒ 拒绝落库, 等源数据采全后重跑。")


def sentiment_temperature(trade_date: str | None = None) -> dict:
    """情绪温度 0-100 (连续数值, 供趋势/回测/喂研究员), 含各分量。

    0=冰点(彻底恐慌), 100=亢奋(过热)。四分量各 clip 到 0-100 后等权平均:
      涨停数:   20 家 → 0,   120 家 → 100  (线性)
      晋级率:    0% → 0,      50% → 100    (50% 即高潮阈值)
      赚钱效应: -5% → 0,      +5% → 100
      最高连板:  1 板 → 0,     6 板 → 100  (6 板以上极热)
    仅作观察层语义(题材/涨停派生因子已证伪, 不是信号), 不生成交易信号。
    """
    d = trade_date or _latest_date()
    if not d:
        return {}
    cycle = get_sentiment_cycle(d)
    n = cycle.get("涨停数") or 0
    prom = cycle.get("晋级率") or 0.0
    me = cycle.get("赚钱效应") or 0.0
    mx = cycle.get("最高连板") or 0

    def _clip(x: float, lo: float = 0.0, hi: float = 100.0) -> float:
        return max(lo, min(hi, x))

    s_limit = _clip((n - 20) / (120 - 20) * 100)
    s_prom = _clip(prom / 50 * 100)
    s_me = _clip((me + 5) / 10 * 100)
    s_board = _clip((mx - 1) / (6 - 1) * 100)
    temp = round((s_limit + s_prom + s_me + s_board) / 4)
    return {
        "date": d,
        "temperature": temp,
        "cycle": cycle.get("情绪周期") or "",
        "limit_up_count": int(n),
        "max_board": int(mx),
        "promotion_rate": float(prom),
        "money_effect": float(me),
    }


_OBS_SCHEMA = """
CREATE TABLE IF NOT EXISTS observation_sentiment (
    date TEXT NOT NULL PRIMARY KEY,
    temperature INTEGER,
    cycle TEXT,
    limit_up_count INTEGER,
    max_board INTEGER,
    promotion_rate REAL,
    money_effect REAL,
    collected_at TEXT NOT NULL
);
"""


# ⚠ 2026-09-21：三个 `record_*_observation` 的写锁等待 5s→120s。
#   实测代价：DB 有活跃写者时 5s 内拿不到写锁 ⇒ `record_sentiment_observation(2026-09-21)`
#   **直接抛 `database is locked`**（当天我按用户指令补这条观察时正是如此）。
#   同一天同一类的第 4/5 个实例（前几个：auction_collector / zzshare_semantic_collector /
#   universe.py 两处连接）。取值与这两个调度写者一致。
def record_sentiment_observation(target_date: str | None = None) -> bool:
    """落 observation_sentiment (观察层 record-only, 幂等, 不进任何执行账本)。

    as-of 日 = `target_date` 或**今天**(不是 `_latest_date()` 的源表 MAX, 见上文纪律)。
    该日 `stock_daily` 无数据 ⇒ 上抛 `DataNotAvailableError`。

    ⚠ 这个 presence 检查是**必须的**, 不是防御性冗余: `get_sentiment_cycle(d)` 对
    一个没有数据的日期**不会返回 {}** —— 它拿空涨停池算出一个 n_limit=0 的周期
    (落进「冰点期/退潮期」), `sentiment_temperature` 于是返回一行全 0 的
    **伪造观察**(违反 [[work-style-guard-wrong-missing-value]] 的「伪造值代缺失值」)。
    """
    asof = target_date or _today()
    _require_asof_day("record_sentiment_observation", "stock_daily", "date", asof,
                      extra_where=" AND close>0")
    # 「存在」不够, 还要「采全」—— 见 `_require_universe_complete` 的 09-15 实录。
    _require_universe_complete("record_sentiment_observation", asof)
    data = sentiment_temperature(asof)
    if not data or not data.get("date"):
        raise DataNotAvailableError(
            f"record_sentiment_observation: {asof} 无法计算情绪温度")
    try:
        c = sqlite3.connect(DB)
        try:
            c.execute("PRAGMA busy_timeout=120000")   # 2026-09-21: 5s→120s，见下方注释
            c.execute(_OBS_SCHEMA)
            c.execute(
                """INSERT OR REPLACE INTO observation_sentiment
                   (date, temperature, cycle, limit_up_count, max_board,
                    promotion_rate, money_effect, collected_at)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (data["date"], data["temperature"], data["cycle"],
                 data["limit_up_count"], data["max_board"],
                 data["promotion_rate"], data["money_effect"],
                 datetime.now().isoformat(timespec="seconds")),
            )
            c.commit()
        finally:
            c.close()
    except Exception as e:
        # 不吞: 记 error 后原样上抛 ⇒ web_server 外层 notify + scheduler 记 failed。
        logger.error("record_sentiment_observation(%s) 落库失败: %s", asof, e)
        raise
    return True


# ──────────────────────────────────────────────────────────────────────────
# 封板质量观察层 (2026-09-13 #294 方向1落地)
#
# 复审结论(见 [[finagent-seal-time-backtest]] / [[finagent-daban-strategy]]):
#   封板时间 = 次日溢价**最强**预测因子(全市场 t=-15.93, 涨停池 Fama-MacBeth 边际 t=-37.32),
#   秒板(09:30-10:00)次日开盘 +4.51% → 尾板(13:00后) -0.09% 转负。连板高度是独立第二因子
#   (控封板时间后 t=+10.49)。
# 定位: 把「涨停数量」升级到「涨停质量」—— 秒板占比高 = 龙头情绪强(次日涨停池整体高开强),
#   尾板占比高 = 情绪退潮。**仅观察层语义**, 不是交易信号(打板变现被「排板成交率」卡死,
#   见 #295), 喂 LLM 研究员感知「今天涨停是强封还是弱封」。
# 数据源: limitup_pool_ths(THS 同花顺, 2020-07 起, limit_up_time 100% 填充)。
# ──────────────────────────────────────────────────────────────────────────

def _limitup_minute(limit_up_time: str) -> int | None:
    """'HH:MM' → 分钟(09:30=570); 解析失败返回 None。"""
    if not limit_up_time:
        return None
    try:
        hh, mm = str(limit_up_time).strip().split(":")
        return int(hh) * 60 + int(mm)
    except (ValueError, AttributeError):
        return None


def _latest_limitup_date() -> str | None:
    """limitup_pool_ths 最新完整交易日(涨停池自己的边界, 不依赖 stock_daily)。

    ⚠ **只可作「读」的回退**, 绝不可作**写入日期**。作为写日期时, 「源表还没到今天就跑」
    会退化成「把昨天那一行重写一遍」(幂等 REPLACE + 返回 True + 调度器记 ok), 今天静默丢失
    —— 2026-09-15 实测事故。写入日期一律走 `_today()` / `record_*(target_date)`。
    """
    conn = sqlite3.connect(DB)
    try:
        row = conn.execute(
            "SELECT MAX(trade_date) FROM limitup_pool_ths").fetchone()
        return row[0] if row else None
    finally:
        conn.close()


def seal_quality(trade_date: str | None = None) -> dict:
    """封板质量指标(观察层): 从 limitup_pool_ths 读当日封板时间/封板资金/连板/原因。

    返回:
      date                 涨停池交易日
      n_limit              涨停总数
      sec_ratio            秒板占比 %(<10:00 封板, 龙头情绪强)
      tail_ratio           尾板占比 %(>13:00 封板, 情绪退潮)
      seal_money_median_yi 封板资金中位(亿元, 封单厚度)
      earliest_time        当日最早封板时间 'HH:MM'
      earliest_leader      最早封板龙头 '代码 名称 N板 [原因]'(封板强度最强)
      max_board            最高连板
      board_ge3_count      3板以上(高连板)数量
    无数据(表空/非交易日)返回 {}。

    ⚠ `trade_date=None` ⇒ 取 `MAX(trade_date)`(**是「最新可用」, 不是「今天」**)。
    这是给 factor_researcher 之类**前瞻读**用的; 返回值的 `date` 字段会如实标出实际是哪天。
    **写观察层请走 `record_seal_quality_observation()`, 它用今天** —— 见 `_latest_limitup_date` 的警告。
    """
    d = trade_date or _latest_limitup_date()
    if not d:
        return {}
    conn = sqlite3.connect(DB)
    try:
        rows = conn.execute(
            "SELECT code, name, limit_up_time, seal_money, continue_day_cnt, "
            "limit_up_reason, is_st, is_new FROM limitup_pool_ths WHERE trade_date=?",
            (d,)).fetchall()
    finally:
        conn.close()
    if not rows:
        return {}

    n = len(rows)
    minutes = [_limitup_minute(r[2]) for r in rows]
    valid = [m for m in minutes if m is not None]
    sec = sum(1 for m in valid if m < 600)        # 秒板(09:30-10:00)
    tail = sum(1 for m in valid if m >= 780)      # 尾板(13:00后)
    seals = [r[3] for r in rows if r[3] is not None]
    boards = [r[4] for r in rows if r[4] is not None]
    mx_board = max(boards) if boards else 0
    ge3 = sum(1 for b in boards if b >= 3)

    # 最早封板龙头(封板时间词法排序即可, 'HH:MM' 零填充)
    leader = None
    sealed = [r for r in rows if r[2]]
    if sealed:
        r = min(sealed, key=lambda x: x[2])
        cnt = r[4] if r[4] else 1
        reason = (r[5] or "")[:24]
        leader = f"{r[0]} {r[1]} {cnt}板 [{reason}]"

    return {
        "date": d,
        "n_limit": n,
        "sec_ratio": round(sec / len(valid) * 100, 1) if valid else 0.0,
        "tail_ratio": round(tail / len(valid) * 100, 1) if valid else 0.0,
        "seal_money_median_yi": round(
            sorted(seals)[len(seals) // 2] / 1e8, 2) if seals else 0.0,
        "earliest_time": min(r[2] for r in sealed) if sealed else None,
        "earliest_leader": leader,
        "max_board": int(mx_board),
        "board_ge3_count": int(ge3),
    }


_SEAL_SCHEMA = """
CREATE TABLE IF NOT EXISTS observation_seal_quality (
    date TEXT NOT NULL PRIMARY KEY,
    n_limit INTEGER,
    sec_ratio REAL,
    tail_ratio REAL,
    seal_money_median_yi REAL,
    earliest_time TEXT,
    earliest_leader TEXT,
    max_board INTEGER,
    board_ge3_count INTEGER,
    collected_at TEXT NOT NULL
);
"""


def record_seal_quality_observation(target_date: str | None = None) -> bool:
    """落 observation_seal_quality (观察层 record-only, 幂等, 不进任何执行账本)。

    as-of 日 = `target_date` 或**今天**。该日 `limitup_pool_ths` 无数据 ⇒ 上抛
    `DataNotAvailableError`(**不**返回 False 静默跳过, 也不退回源表 MAX 那天)。
    """
    asof = target_date or _today()
    _require_asof_day("record_seal_quality_observation", "limitup_pool_ths",
                      "trade_date", asof)
    data = seal_quality(asof)
    if not data or not data.get("date"):
        raise DataNotAvailableError(
            f"record_seal_quality_observation: {asof} 无法计算封板质量")
    try:
        c = sqlite3.connect(DB)
        try:
            c.execute("PRAGMA busy_timeout=120000")   # 2026-09-21: 5s→120s，见下方注释
            c.execute(_SEAL_SCHEMA)
            c.execute(
                """INSERT OR REPLACE INTO observation_seal_quality
                   (date, n_limit, sec_ratio, tail_ratio, seal_money_median_yi,
                    earliest_time, earliest_leader, max_board, board_ge3_count, collected_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (data["date"], data["n_limit"], data["sec_ratio"], data["tail_ratio"],
                 data["seal_money_median_yi"], data["earliest_time"], data["earliest_leader"],
                 data["max_board"], data["board_ge3_count"],
                 datetime.now().isoformat(timespec="seconds")),
            )
            c.commit()
        finally:
            c.close()
    except Exception as e:
        logger.error("record_seal_quality_observation(%s) 落库失败: %s", asof, e)
        raise
    return True


# ──────────────────────────────────────────────────────────────────────────
# 打板机会清单观察层 (2026-09-13 #296 接打板买入端)
#
# 与 seal_quality(聚合: 市场封板情绪)互补, 这里是**逐标的**: 今日哪些涨停符合打板纪律
# (封板时间 + 连板高度 + 封单厚度 + 非一字板), 即「如果盘中能排板, 该打哪些票」的清单。
#
# 打板纪律(见 [[finagent-daban-strategy]] / [[finagent-seal-executability]]):
#   - 封板时间: 秒板(<10:00) +4.51% → 早午板 +1.1% → 尾板(>13:00)转负。封板越早次日高开越强。
#   - 连板高度: 独立第二因子(控封板时间后 t=+10.49), 高连板更强, 但**高连板尾板转负**(须打秒板/早板)。
#   - 封单厚度: 厚封单 +4.11%(最难排) vs 薄 +0.80%(易排) = 排板成交率核心(#295)。
#   - 一字板(seal_min<570, 集合竞价封板): 买不到, 排除(实测仅 7.3%, seal_min>=570 非一字板 92.7%)。
# 定位: **仅观察层语义(record-only), 不触发交易**。能否成交取决于盘中排板能力(封单厚度), 见 #295。
#   「预期 gap」是历史均值标注, 非预测; 盘中真实打板的三堵墙(数据墙/执行墙/成交假设墙)见 #296 结论。
# 数据源: limitup_pool_ths(THS, 2020-07 起, limit_up_time 100% 填充)。
# ──────────────────────────────────────────────────────────────────────────

# 预期次日开盘 gap = 封单厚度(全涨停口径) + 封板时间偏移, 二维加性近似(历史均值 %, 非预测)。
#   封单厚度三档(全样本实测, #295): 薄 +0.8 / 中 +2.2 / 厚 +4.1。这是「排板成交率核心」。
#   封板时间偏移(最强预测因子 t=-37.32, 秒板更强/尾板更弱): 秒板 +1.4 / 早午板 -0.9 / 尾板 -1.3。
#   加性近似, 交互项未回测(秒板×薄封单实际 ~+1.2 而非 0.8+1.4=+2.2, 略偏高)。
_SEAL_TIER_GAP = {"薄": 0.8, "中": 2.2, "厚": 4.1}
_TIER_ADJUST = {"秒板": 1.4, "早午板": -0.9, "尾板": -1.3, "未知": 0.0}
_GAP_ALL_MEAN = 2.1   # 封单厚度未知时退化为全涨停均值(历史, #292 中位 +2.12)
_GAP_HIGH_TAIL = -0.1  # 3板+尾板转负(不可打)


def _seal_tier(seal_money: float, q1: float, q2: float) -> str:
    """封单厚度分位(当日横截面三分位: 薄/中/厚)。分位点由调用方算好传入。"""
    if seal_money is None or q1 is None or q2 is None:
        return "未知"
    if seal_money < q1:
        return "薄"
    if seal_money < q2:
        return "中"
    return "厚"


def daban_opportunity(trade_date: str | None = None) -> dict:
    """当日打板机会清单(观察层): 从 limitup_pool_ths 读当日涨停池, 逐标的筛「可打板」。

    返回:
      date          涨停池交易日
      n_total       去 ST/新股后的涨停总数(可打板候选池)
      n_playable    可打板数(非一字板 且 非「3板+尾板」)
      opportunities [{code,name,board,limit_up_time,tier,seal_tier,seal_money_yi,
                      playable,expected_gap_pct,reason}, ...]
        按「可打板优先 → 秒板优先 → 连板高优先 → 封单厚优先」排序。
    无数据(表空/非交易日)返回 {}。

    ⚠ `trade_date=None` ⇒ 取 `MAX(trade_date)`(**是「最新可用」, 不是「今天」**)。
    **写观察层请走 `record_daban_opportunity_observation()`, 它用今天** —— 见
    `_latest_limitup_date` 的警告。
    """
    d = trade_date or _latest_limitup_date()
    if not d:
        return {}
    conn = sqlite3.connect(DB)
    try:
        rows = conn.execute(
            "SELECT code, name, limit_up_time, seal_money, continue_day_cnt, "
            "limit_up_reason, is_st, is_new FROM limitup_pool_ths WHERE trade_date=?",
            (d,)).fetchall()
    finally:
        conn.close()
    if not rows:
        return {}

    # 去 ST / 新股(不可打板)。
    # ⚠ 已实测(2026-09-20): 这一行**当前一只也去不掉** —— `limitup_pool_ths` 的
    #   `is_st`/`is_new` 全表 88,029 行恒为 0, `raw_json` 里 THS 原样返回布尔 False,
    #   且池内名称含 'ST' 的行数 = 0(对照: `limitup_pool_mairui` 池有 35 行真 ST)
    #   ⇒ **THS 端点自己就预过滤掉了 ST**, 这不是本过滤器的功劳。
    #   列序无歧义(`SELECT` 里显式列出 limit_up_reason, is_st, is_new ⇒ r[6]/r[7] 正确),
    #   故**不是**取值取错。判据: 见 tests/test_daban_st_filter_guard.py。
    #   真正的风险在**将来**: 一旦给涨停池加 mairui 回退(mairui 池含 ST 行),
    #   这行会**突然变成唯一防线**。故它的行为已被合成行单测钉住, 不依赖生产数据。
    rows = [r for r in rows if not r[6] and not r[7]]

    # 封单厚度三分位(当日横截面, 手算分位点, 避免引 pandas)
    seals = sorted(r[3] for r in rows if r[3] is not None)
    q1 = q2 = None
    if len(seals) >= 3:
        q1 = seals[len(seals) // 3]
        q2 = seals[len(seals) * 2 // 3]

    opps = []
    for r in rows:
        code, name, t, sm, cnt, _reason, _st, _new = r
        seal_min = _limitup_minute(t)
        board = int(cnt) if cnt else 1

        if seal_min is None:
            tier = "未知"
        elif seal_min < 600:
            tier = "秒板"
        elif seal_min < 780:
            tier = "早午板"
        else:
            tier = "尾板"

        seal_tier = _seal_tier(sm, q1, q2)
        is_yizi = seal_min is not None and seal_min < 570      # 集合竞价封板买不到
        high_board_tail = board >= 3 and tier == "尾板"         # 3板+尾板转负
        playable = (not is_yizi) and (not high_board_tail)

        # 预期 gap(二维加性近似, 历史均值标注, 非预测): 封单厚度主项 + 封板时间偏移
        if is_yizi:
            gap = None                       # 一字板买不到, 无 gap 意义
        elif high_board_tail:
            gap = _GAP_HIGH_TAIL             # 3板+尾板转负
        elif seal_tier in _SEAL_TIER_GAP:
            gap = round(_SEAL_TIER_GAP[seal_tier] + _TIER_ADJUST.get(tier, 0.0), 1)
        else:
            gap = _GAP_ALL_MEAN              # 封单厚度未知 → 全涨停均值

        if is_yizi:
            why = "一字板买不到"
        elif high_board_tail:
            why = f"{board}板尾板转负不可打"
        else:
            parts = [tier]
            if board >= 3:
                parts.append(f"{board}板")
            if seal_tier != "未知":
                parts.append(f"{seal_tier}封单")
            why = "+".join(parts)

        opps.append({
            "code": code, "name": name, "board": board, "limit_up_time": t,
            "tier": tier, "seal_tier": seal_tier,
            "seal_money_yi": round(sm / 1e8, 2) if sm is not None else None,
            "playable": int(playable), "expected_gap_pct": gap, "reason": why,
        })

    # 可打板优先 → 预期 gap 降序(反映「理想收益」; 封单厚度/封板时间已在 reason+expected_gap 双标,
    # 研究员能自行权衡「厚封单=肥但难排 vs 薄封单=瘦但易排」的排板成交率 tradeoff, 见 #295)。
    opps.sort(key=lambda o: (
        not o["playable"],
        -(o["expected_gap_pct"] if o["expected_gap_pct"] is not None else -999.0)))

    return {
        "date": d,
        "n_total": len(rows),
        "n_playable": sum(1 for o in opps if o["playable"]),
        "opportunities": opps,
    }


_DABAN_SCHEMA = """
CREATE TABLE IF NOT EXISTS observation_daban_opportunity (
    date TEXT NOT NULL,
    code TEXT NOT NULL,
    name TEXT,
    board INTEGER,
    limit_up_time TEXT,
    tier TEXT,
    seal_tier TEXT,
    seal_money_yi REAL,
    playable INTEGER,
    expected_gap_pct REAL,
    reason TEXT,
    collected_at TEXT NOT NULL,
    PRIMARY KEY (date, code)
);
"""


def record_daban_opportunity_observation(target_date: str | None = None) -> bool:
    """落 observation_daban_opportunity (逐标的 record-only, 幂等, 不进任何执行账本)。

    as-of 日 = `target_date` 或**今天**。该日 `limitup_pool_ths` 无数据 ⇒ 上抛
    `DataNotAvailableError`(**不**返回 False 静默跳过, 也不退回源表 MAX 那天)。
    """
    asof = target_date or _today()
    _require_asof_day("record_daban_opportunity_observation", "limitup_pool_ths",
                      "trade_date", asof)
    data = daban_opportunity(asof)
    if not data or not data.get("date"):
        raise DataNotAvailableError(
            f"record_daban_opportunity_observation: {asof} 无法计算打板机会")
    try:
        c = sqlite3.connect(DB)
        try:
            c.execute("PRAGMA busy_timeout=120000")   # 2026-09-21: 5s→120s，见下方注释
            c.execute(_DABAN_SCHEMA)
            now = datetime.now().isoformat(timespec="seconds")
            for o in data["opportunities"]:
                c.execute(
                    """INSERT OR REPLACE INTO observation_daban_opportunity
                       (date, code, name, board, limit_up_time, tier, seal_tier,
                        seal_money_yi, playable, expected_gap_pct, reason, collected_at)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (data["date"], o["code"], o["name"], o["board"], o["limit_up_time"],
                     o["tier"], o["seal_tier"], o["seal_money_yi"], o["playable"],
                     o["expected_gap_pct"], o["reason"], now),
                )
            c.commit()
        finally:
            c.close()
    except Exception as e:
        logger.error("record_daban_opportunity_observation(%s) 落库失败: %s", asof, e)
        raise
    return True
