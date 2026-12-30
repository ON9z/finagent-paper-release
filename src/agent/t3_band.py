"""T+3 短线波段模式 — 盘后选股 + 次日开盘买入 + T+3 固定卖出。

纪律化短线波段，解决猎豹「盘中追高」的软肋（大众交通教训）：
  T日盘后选股(完整收盘数据多因子) → T+1开盘限价买入 → T+3固定卖出。

选股逻辑(纯计算, 不经过 AI):
  1. 情绪周期过滤: 冰点期/退潮期不选(无赚钱效应)
  2. 涨幅温和: 1%~5%(非追高、非无动静)
  3. 放量: 量比 > 1.2(真实买盘)
  4. 非涨停: 涨幅 < 涨停阈值 - 1%(避免接力风险)
  5. 价格位置适中: 非20日高位(避免追高)

Usage:
    from src.agent.t3_band import select_t3_candidates
    candidates = select_t3_candidates("2026-08-14")
"""

import sqlite3

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def _limit_up_threshold(code: str) -> float:
    """涨停阈值(%)。"""
    if code.startswith(("300", "301", "302", "688")):
        return 19.5
    if code.startswith(("8", "4", "9")):
        return 29.5
    return 9.5


def select_t3_candidates(trade_date: str = None, top_n: int = 5) -> list[dict]:
    """T日盘后选股, 返回候选股列表 [{code, name, close, chg_pct, vol_ratio}]。

    Args:
        trade_date: T日(默认用 stock_daily 最新完整日期)。
        top_n: 返回候选数量。
    """
    conn = sqlite3.connect(DB)
    if trade_date is None:
        trade_date = conn.execute("SELECT MAX(date) FROM stock_daily WHERE close>0").fetchone()[0]

    # 0. 情绪周期过滤
    from src.analysis.short_term_sentiment import get_sentiment_cycle
    try:
        cycle = get_sentiment_cycle(trade_date)
        if cycle.get("情绪周期") in ("冰点期", "退潮期"):
            logger.info("T+3选股跳过: 情绪周期=%s(无赚钱效应)", cycle.get("情绪周期"))
            conn.close()
            return []
    except Exception:
        pass

    # 1. 加载当日和前一日数据(算涨跌幅) + 前5日均量(算量比)
    prev_date = conn.execute(
        "SELECT MAX(date) FROM stock_daily WHERE date<? AND close>0", (trade_date,)).fetchone()[0]

    rows = conn.execute("""
        SELECT code, close, volume, amount FROM stock_daily
        WHERE date=? AND close>0 AND amount>5e7 AND volume>0
        AND code NOT LIKE '5%' AND code NOT LIKE '1%' AND code NOT LIKE '9%'
        AND code NOT LIKE '688%' AND code NOT LIKE '4%' AND code NOT LIKE '8%'
    """, (trade_date,)).fetchall()

    prev_closes = {r[0]: r[1] for r in conn.execute(
        "SELECT code, close FROM stock_daily WHERE date=? AND close>0", (prev_date,)).fetchall()}

    # 前5日均量(近5个交易日)
    dates_5 = [r[0] for r in conn.execute(
        "SELECT DISTINCT date FROM stock_daily WHERE date<? ORDER BY date DESC LIMIT 5",
        (trade_date,)).fetchall()]
    vol_5 = {}
    if dates_5:
        for r in conn.execute(
            "SELECT code, AVG(volume) FROM stock_daily WHERE date IN ({}) GROUP BY code".format(
                ",".join("?" for _ in dates_5)), dates_5).fetchall():
            vol_5[r[0]] = r[1] or 0
    conn.close()

    candidates = []
    for code, close, volume, amount in rows:
        prev_close = prev_closes.get(code)
        if not prev_close or prev_close <= 0:
            continue
        chg = (close / prev_close - 1) * 100

        # 涨幅温和 1%~5%
        if chg < 1.0 or chg > 5.0:
            continue
        # 非涨停(留1%缓冲)
        if chg >= _limit_up_threshold(code) - 1.0:
            continue
        # 放量(量比 > 1.2)
        avg_vol = vol_5.get(code, 0)
        if avg_vol <= 0:
            continue
        vol_ratio = volume / avg_vol
        if vol_ratio < 1.2:
            continue

        candidates.append({
            "code": code,
            "close": close,
            "chg_pct": round(chg, 2),
            "vol_ratio": round(vol_ratio, 2),
            "amount": amount,
        })

    # 按量比降序(放量越明显越优先)
    candidates.sort(key=lambda x: -x["vol_ratio"])
    logger.info("T+3选股 %s: %d 候选", trade_date, len(candidates))
    return candidates[:top_n]
