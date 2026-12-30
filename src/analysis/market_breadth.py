"""市场宽度 (market breadth) 独立维度 — 涨跌家数 / 中位数 / 微盘股 / 行业宽度。

监控层长期用「市值加权指数」代理「市场」, 于是「权重股护盘撑指数、八成个股崩塌」对
系统不可见 (09-10 缩量普跌: 上证仅 -0.35% 但 81% 个股跌、中位数 -1.01%, 被双双漏判)。
见 [[finagent-index-vs-breadth-blindspot]]。

与 :func:`src.analysis.regime.compute_market_breadth` 的「% 站上 MA20」(趋势宽度, 慢)
不同, 这里的宽度是「当日方向」口径:
  - ``up_down_ratio``   — 当日上涨家数占比 (0-1), 抓「多少只涨」而非「指数涨多少」。
  - ``median_change_pct`` — 全市场个股涨跌幅中位数, 抓「典型个股跌多狠」。
  - ``microcap_median``  — 后 20% 流通市值个股中位涨跌, 抓「微盘股是否崩塌」。
  - ``by_sector``        — 每个申万 L1 行业内部涨跌家数/上涨率, 抓「避险指纹」(银行95%涨)。

三个正交项 (涨跌家数/中位数/微盘股) 中, 涨跌家数 (up_down_ratio) 是唯一的截面标量、
可直接进 regime 加权总分; 中位数/微盘股与其在尾部高度相关, 作为简报口径呈现, 不重复
加权 (见 regime.detect_regime 内注释)。
"""

import sqlite3
from datetime import date
from typing import Optional

from src.utils.logging_config import get_logger
from src.utils.st_filter import is_st_name   # ⭐ 总账 #201：ST 判定单一事实源

logger = get_logger(__name__)


def _market_db() -> str:
    """stock_daily / index_daily 所在的库 (<EXCLUDED_DATA_ROOT>/database/market_data.db)。"""
    from src.utils.config_loader import get_storage_path
    return str(get_storage_path("database.market_db"))


def _minute_db() -> str:
    """market_state_daily 所在的库 (<EXCLUDED_DATA_ROOT>/minute_bars.db)。"""
    from src.utils.config_loader import get_data_dir
    from pathlib import Path
    p = Path(get_data_dir()) / "minute_bars.db"
    return str(p)


def _limit_thresholds(code: str, is_st: int) -> tuple[float, float]:
    """按板块/ST 返回 (涨停阈值, 跌停阈值), 单位为**百分比** (与 change_pct 同口径)。

    change_pct 是百分数 (如 +3.41 表示 +3.41%), 故阈值也取百分数。涨停判定本就是近似
    (收盘价是否触及板), 阈值取「板位 - 0.5%」以覆盖四舍五入后的封板收盘 (如 +10% 板实际
    收 +9.99%)。北交所 (8/4 开头) 日线常不在 stock_daily 采集中, 但保留分支防漏。
    """
    if is_st:
        return 4.5, -4.5          # ST / *ST ±5%
    if code[:2] in ("30", "68"):
        return 19.5, -19.5        # 创业板 / 科创板 ±20%
    if code[:1] in ("8", "4"):
        return 29.5, -29.5        # 北交所 ±30%
    return 9.5, -9.5              # 主板 ±10%


def compute_daily_breadth(asof: Optional[str] = None, min_stocks: int = 1000) -> Optional[dict]:
    """当日市场宽度横截面快照 (涨跌家数/中位数/微盘/行业), 取最新 ≥min_stocks 只的交易日。

    Args:
        asof: ISO 日期 (YYYY-MM-DD)。None = 最新完整交易日。
        min_stocks: 参与统计的最小个股数 (与 regime.compute_market_breadth 同门槛, 避免
            盘中只有零星几十行时算出荒谬值)。

    Returns:
        dict, 数据不足返回 None:
        {
            "date", "total", "up", "down", "flat",
            "up_down_ratio", "median_change_pct", "avg_change_pct",
            "limit_up_count", "limit_down_count", "total_turnover",   # total_turnover 单位亿元
            "microcap_median", "microcap_vs_all",
            "by_sector": [{industry, total, up, down, up_ratio, mean_change}, ...]  # 按 up_ratio 降序
        }
    """
    conn = sqlite3.connect(_market_db())
    conn.execute("PRAGMA busy_timeout=5000")
    try:
        # 最新完整交易日 (ISO 日期, 与 stock_daily.date 存储口径一致)
        day = asof
        if day is None:
            row = conn.execute(
                "SELECT date FROM stock_daily WHERE close>0 GROUP BY date "
                "HAVING COUNT(*)>=? ORDER BY date DESC LIMIT 1", (min_stocks,)).fetchone()
            if not row:
                return None
            day = row[0]

        rows = conn.execute(
            """
            SELECT s.code, s.industry_sw_l1, s.name, s.float_shares,
                   d.change_pct, d.close, d.amount
            FROM stock_daily d
            LEFT JOIN stocks s ON s.code = d.code
            WHERE d.date = ? AND d.close > 0 AND d.change_pct IS NOT NULL
            """, (day,)).fetchall()
        if len(rows) < min_stocks:
            return None

        total = len(rows)
        changes = [r[4] for r in rows]
        up = sum(1 for c in changes if c > 0)
        down = sum(1 for c in changes if c < 0)
        flat = total - up - down

        # 中位数 / 均值 (用 numpy 避免再引入 statistics 依赖)
        import numpy as np
        arr = np.asarray(changes, dtype=float)
        median = float(np.median(arr))
        avg = float(np.mean(arr))

        # 涨停 / 跌停家数 (板位近似)
        limit_up = limit_down = 0
        for r in rows:
            code, is_st, chg = r[0], (1 if is_st_name(r[2]) else 0), r[4]
            up_t, down_t = _limit_thresholds(code, is_st)
            if chg >= up_t:
                limit_up += 1
            elif chg <= down_t:
                limit_down += 1

        # 总成交额 (亿元)
        total_turnover = float(sum(r[6] for r in rows if r[6])) / 1e8

        # 微盘股: 后 20% 流通市值 (close * float_shares) 的中位涨跌, 对比全市场中位数
        microcap_median = None
        microcap_vs_all = None
        mv_rows = [(r[5] * r[3], r[4]) for r in rows if r[3] and r[3] > 0 and r[5]]
        if len(mv_rows) >= 100:
            mv_rows.sort(key=lambda x: x[0])
            k = max(1, len(mv_rows) // 5)
            micro_median = float(np.median([x[1] for x in mv_rows[:k]]))
            microcap_median = micro_median
            microcap_vs_all = micro_median - median

        # 行业宽度 (申万 L1)
        by_sector = []
        sector_map: dict[str, list[float]] = {}
        for r in rows:
            ind = r[1]
            if not ind:
                continue
            sector_map.setdefault(ind, []).append(r[4])
        for ind, chgs in sector_map.items():
            n = len(chgs)
            upn = sum(1 for c in chgs if c > 0)
            dwn = sum(1 for c in chgs if c < 0)
            by_sector.append({
                "industry": ind, "total": n, "up": upn, "down": dwn,
                "up_ratio": upn / n, "mean_change": float(np.mean(chgs)),
            })
        by_sector.sort(key=lambda x: -x["up_ratio"])

        return {
            "date": day, "total": total, "up": up, "down": down, "flat": flat,
            "up_down_ratio": up / total,
            "median_change_pct": median, "avg_change_pct": avg,
            "limit_up_count": limit_up, "limit_down_count": limit_down,
            "total_turnover": total_turnover,
            "microcap_median": microcap_median, "microcap_vs_all": microcap_vs_all,
            "by_sector": by_sector,
        }
    finally:
        conn.close()


def write_market_state(target_date: Optional[str] = None) -> bool:
    """把当日市场宽度落库到 minute_bars.db 的 market_state_daily (宽度监控恢复每日更新)。

    该表自 08-10 停更 (历史只有 9 行, 且无 writer), 是监控层宽度盲区的直接证据。
    幂等: trade_date 为 PRIMARY KEY, INSERT OR REPLACE 重复运行不产生重复行。
    """
    conn_mkt = sqlite3.connect(_market_db())
    conn_mkt.execute("PRAGMA busy_timeout=5000")
    conn_min = sqlite3.connect(_minute_db())
    conn_min.execute("PRAGMA busy_timeout=5000")
    try:
        b = compute_daily_breadth(asof=target_date)
        if not b:
            logger.warning("market_state 落库跳过: 当日宽度不足 min_stocks")
            return False
        day = b["date"]

        # 上证 000001 收盘 + 20 日均线
        sh_close = sh_ma20 = None
        row = conn_mkt.execute(
            "SELECT close FROM index_daily WHERE code='000001' AND date=? "
            "ORDER BY date DESC LIMIT 1", (day,)).fetchone()
        if row:
            sh_close = row[0]
            ma = conn_mkt.execute(
                "SELECT AVG(close) FROM (SELECT close FROM index_daily WHERE "
                "code='000001' AND date<=? ORDER BY date DESC LIMIT 20)", (day,)).fetchone()
            sh_ma20 = ma[0] if ma else None

        # market_trend: 真实 regime 字符串 (延迟 import 避免与 regime.py 循环依赖)。
        market_trend = "RANGING"
        try:
            from src.analysis.regime import detect_regime, compute_market_breadth
            hist = conn_mkt.execute(
                "SELECT date, close, COALESCE(volume,0), COALESCE(change_pct,0) "
                "FROM index_daily WHERE code='000001' AND date<=? ORDER BY date",
                (day,)).fetchall()
            if len(hist) >= 20:
                import pandas as pd
                df = pd.DataFrame([{
                    "date": h[0], "close": h[1], "volume": h[2], "change_pct": h[3],
                } for h in hist])
                market_trend = detect_regime(
                    df, market_breadth=compute_market_breadth(asof=day),
                    daily_breadth=b["up_down_ratio"])["regime"]
        except Exception:
            market_trend = "WEAK_BULL" if (sh_close and sh_ma20 and sh_close > sh_ma20) else "WEAK_BEAR"

        conn_min.execute(
            """
            INSERT OR REPLACE INTO market_state_daily
                (trade_date, sh_close, sh_ma20, market_trend, up_down_ratio,
                 limit_up_count, limit_down_count, total_turnover)
            VALUES (?,?,?,?,?,?,?,?)
            """,
            (day, sh_close, sh_ma20, market_trend, b["up_down_ratio"],
             b["limit_up_count"], b["limit_down_count"], b["total_turnover"]),
        )
        conn_min.commit()
        logger.info("market_state_daily 落库", date=day, regime=market_trend,
                    up_ratio=round(b["up_down_ratio"], 3),
                    limit_up=b["limit_up_count"], limit_down=b["limit_down_count"])
        return True
    finally:
        conn_mkt.close()
        conn_min.close()


def breadth_decay_signal(asof: Optional[str] = None, now_max: float = 0.40,
                         prior_min: float = 0.50, gap_days: int = 2,
                         min_stocks: int = 1000) -> Optional[dict]:
    """宽度衰减(普涨→普跌)领先信号 — 用于防御性降仓/退出, 非追涨信号。

    这是「次日牛熊切换」的领先代理: 上涨家数占比在 gap_days 日内从健康(>=prior_min)
    塌到弱(<=now_max), 说明市场内部在指数崩前已开始走弱(二八分化后的普跌确认)。

    口径(严格无前视): 只用 <=asof 的已完成交易日数据, 无未来函数。asof=None 时取最新
    完整交易日(>=min_stocks 只), 即盘后算、次日盘前/盘中可用 —— 正好满足「前一天盘后→
    第二天盘前预测第二天牛熊」。

    09-07→09-11 实测标定: 09-09 up_ratio=0.356(前两日 09-07=0.577)触发, 抢在 09-11 底部
    前退出; 09-02 up_ratio=0.192(前 08-31=0.566)也触发(该日确为普跌, 防御性正确)。

    Returns:
        None (数据不足) 或 {
            "date", "prior_date", "up_ratio_now", "up_ratio_prior",
            "decay" (prior - now, >=0 越大越崩), "is_decay" (bool)
        }
    """
    conn = sqlite3.connect(_market_db())
    conn.execute("PRAGMA busy_timeout=5000")
    try:
        # 取近 gap_days+8 个交易日(倒序), 覆盖 now 与 gap_days 前两个点, 且过滤零散日
        lim = gap_days + 8
        if asof:
            rows = conn.execute(
                """SELECT date, SUM(CASE WHEN change_pct>0 THEN 1 ELSE 0 END) AS up,
                          COUNT(*) AS n
                   FROM stock_daily
                   WHERE date<=? AND close>0 AND change_pct IS NOT NULL
                   GROUP BY date HAVING COUNT(*)>=? ORDER BY date DESC LIMIT ?""",
                (asof, min_stocks, lim)).fetchall()
        else:
            rows = conn.execute(
                """SELECT date, SUM(CASE WHEN change_pct>0 THEN 1 ELSE 0 END) AS up,
                          COUNT(*) AS n
                   FROM stock_daily
                   WHERE close>0 AND change_pct IS NOT NULL
                   GROUP BY date HAVING COUNT(*)>=? ORDER BY date DESC LIMIT ?""",
                (min_stocks, lim)).fetchall()
    finally:
        conn.close()

    if len(rows) < gap_days + 1:
        return None
    now, prior = rows[0], rows[gap_days]
    up_now = now[1] / now[2] if now[2] else 0.0
    up_prior = prior[1] / prior[2] if prior[2] else 0.0
    return {
        "date": now[0],
        "prior_date": prior[0],
        "up_ratio_now": round(up_now, 4),
        "up_ratio_prior": round(up_prior, 4),
        "decay": round(up_prior - up_now, 4),
        "is_decay": (up_prior >= prior_min) and (up_now <= now_max),
    }
