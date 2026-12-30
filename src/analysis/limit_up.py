"""涨停识别辅助 — 判定个股是否涨停, 以及「昨日涨停集合」的日级缓存。

用于「涨停次日不追」硬过滤:
  回测(17K 样本)证明涨停的"次日溢价"全是隔夜跳空, 次日开盘追入 = 负期望
  (开盘买→收盘 -0.2%~-0.8%, 胜率 <46%, 连板越高越差)。故猎豹盘中禁止
  买入「昨日涨停」的股票, 直接从源头掐掉"追高尾段"。

涨停判定按板块区分:
  主板 10% / 创业板·科创板 20% / 北交所 30% / ST 5%。
"""

import threading
from datetime import date

from src.utils.st_filter import is_st_name   # ⭐ 总账 #201/#200：ST 判定单一事实源

_DB_PATH = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# 日级缓存: (缓存日期, 昨日涨停集合)
_cache: dict = {"date": None, "set": None}
_lock = threading.Lock()


def limit_pct(code: str, is_st: int = 0) -> float:
    """个股涨跌停幅度(%)。

    ⚠ 2026-09-28 修（`D-ST-2`）: `is_st` 分支原来**排在板块判断之前、无条件返回 5.0**
      ⇒ 对**创业板/科创板/北交所**的 ST 股是错的 —— 那些板块 ST **不适用 5%**，
      仍是 20%/20%/30%。权威形状 = `constraints._get_price_limit_pct_for_symbol`
      （记忆 `finagent-st-gate-dead` 逐字：「symbol 前缀先(300/301/302=20%, 688=20%)
      → BJ 30% → **主板 ST 5%** → 主板 10%」）⇒ 本函数**与它对齐**（板块优先）。
    ⚠ 生产侧**不受本改动影响**（惰性）: 三处调用点全部传 `0`（该参数恒非 ST）——
      `factor_backtester.py:788`、`trading_daemon.py:3465`、
      `get_prev_day_limitup_set`。真正受影响的是
      `factor_backtester._limit_pct_by_code` 的外层 `np.where`（已同步修）。

    ⚠ 2026-10-08（总账 `#201`）: `get_prev_day_limitup_set` 的 `st_map` 已改成
      **名字前缀**口径（`src/utils/st_filter.is_st_name`），⛔ 不再读那一列。
    """
    if code.startswith(("30", "68", "689")):      # 创业板 / 科创板（ST 亦 20%）
        return 20.0
    if code.startswith(("8", "4", "92")):         # 北交所（ST 亦 30%）
        return 30.0
    return 5.0 if is_st else 10.0                 # 主板: ST 5% / 普通 10%


def is_limit_up(code: str, is_st: int, change_pct) -> bool:
    """change_pct 是否达到涨停(容忍四舍五入, 9.7% 视为 10% 板)。"""
    if change_pct is None:
        return False
    try:
        chg = float(change_pct)
    except (TypeError, ValueError):
        return False
    return chg >= limit_pct(code, is_st) - 0.3


def get_prev_day_limitup_set(db_path: str = _DB_PATH) -> set:
    """返回「最近一个完整交易日涨停」的股票代码集合(日级缓存)。

    盘中调用时 stock_daily 尚未写入当日数据(每日收盘后由日线流水线落库),
    故 MAX(date) 即昨日, 天然命中「涨停次日」判定。缓存一天, 避免每次扫描
    都全表查询。
    """
    import sqlite3

    today = date.today().isoformat()
    with _lock:
        if _cache["date"] == today and _cache["set"] is not None:
            return _cache["set"]

        try:
            c = sqlite3.connect(db_path)
            c.execute("PRAGMA busy_timeout=5000")
            try:
                latest = c.execute(
                    "SELECT MAX(date) FROM stock_daily WHERE close>0").fetchone()[0]
                st_map = {r[0]: (1 if is_st_name(r[1]) else 0) for r in
                          c.execute("SELECT code, name FROM stocks").fetchall()}
                rows = c.execute(
                    "SELECT code, change_pct FROM stock_daily "
                    "WHERE date=? AND close>0", (latest,)).fetchall()
            finally:
                c.close()

            s = set()
            for code, chg in rows:
                if is_limit_up(code, st_map.get(code, 0), chg):
                    s.add(code)
            _cache["date"] = today
            _cache["set"] = s
            return s
        except Exception:
            # 失败返回空集(不拦截), 避免因单次查询异常阻断整条交易链
            return set()
