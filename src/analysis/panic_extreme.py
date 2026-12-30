"""极端情绪反向 — 实盘信号模块 (恐慌 z>2 = 逆势加仓提醒)。

回测结论 (sentiment_extreme_backtester.py, 上证 2016-01-04~2026-09-18 共 2604 天,
**2026-09-18 重跑**): 恐慌(跌停家数 z>2, n=67)后 20 日 指数 **+1.31%** vs 无条件基线
**+0.31%**(=4.2x), 反转命中率 57% vs 基线涨概率 52% → 真实边际; 亢奋顶反向证伪
(涨停 z>2 后延续上涨, 非顶)。
⚠ 本数值**随数据窗口漂移** —— 09-04 首跑时为 +1.33%。**引用时必须带窗口+日期**,
   否则同一信号的两个数会被当成「文档不一致」(这就是 #87 的成因: 不是矛盾, 是旧值)。
定位 = **提醒级信号**(非重仓、非自动交易): 恐慌极端时提醒「别人恐慌我贪婪」
的逆势加仓/入场时机。

本模块把回测的 z-score 计算搬到实盘(盘后 15:05+ 运行)。**复用回测器同一套 change_pct +
板块阈值 SQL**(主板±9.8% / 科创688±19.8% / 创业板30 在 2020-08-24 注册制后±19.8%、之前
±9.8%), 保证回测验证能平移到实盘。点-in-time (z 用前 roll 日 mean/std, shift(1) 防前视)。

数据口径: 已验证 change_pct 在最新日期可靠(96% 非零, close 前后日变化 vs change_pct 仅
5/6857 行差异>0.1%), 故直接用 change_pct(与回测一致)。

09-04 落地背景: 网格被结构性否决([[finagent-grid-structural-rejection]]), 本信号作为
「下跌中敢买」的正确载体接进决策链。

Usage:
    from src.analysis.panic_extreme import get_panic_extreme
    sig = get_panic_extreme(date(2026, 9, 4))
    # -> {date, limit_up, limit_down, z_limit_up, z_limit_down,
    #     is_panic, is_euphoria, signal, text}
"""
from __future__ import annotations

import sqlite3
from datetime import date, timedelta

import numpy as np
import pandas as pd

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# 创业板注册制 20% 涨跌停生效日(此前创业板与主板同为 10%)
GEM_20PCT_DATE = "2020-08-24"

# 宽度恐慌阈值: 当日上涨家数占比 < 15%(≈85% 个股下跌)=普跌恐慌。09-11 实测 up_ratio=10.2%,
# 跌停仅 23 只(z=0.18)却 88% 个股跌, 是「普跌但少跌停」的恐慌形态, 跌停 z 抓不到。
# 回测(scripts/_breadth_panic_backtest.py, 10年2599交易日): up_ratio<0.15 后 20 日
# 上证+0.82% / 沪深300+0.92% / 中证1000+1.44%(基线 +0.31/0.41/0.19%), 命中 56-60% →
# 正向边际(约为跌停信号一半强度), 抓的是与跌停正交的「宽度恐慌」形态。阈值取 0.15(非 0.10)
# 才能覆盖 09-11(10.2%)。定位=提醒级补充触发源, 非重仓。
BREADTH_PANIC_RATIO = 0.15

# 与 sentiment_extreme_backtester._LIMITUP_SQL 同口径(去掉 adv/dec, 只要涨跌停家数)
_LIMIT_SQL = """
SELECT date,
  SUM(CASE WHEN (code LIKE '60%' OR code LIKE '00%') AND change_pct >= 9.8 THEN 1 ELSE 0 END) AS lu_main,
  SUM(CASE WHEN code LIKE '688%' AND change_pct >= 19.8 THEN 1 ELSE 0 END) AS lu_star,
  SUM(CASE WHEN code LIKE '30%' AND change_pct >= 19.8 AND date >= ? THEN 1 ELSE 0 END) AS lu_gem20,
  SUM(CASE WHEN code LIKE '30%' AND change_pct >= 9.8 AND date < ? THEN 1 ELSE 0 END) AS lu_gem10,
  SUM(CASE WHEN (code LIKE '60%' OR code LIKE '00%') AND change_pct <= -9.8 THEN 1 ELSE 0 END) AS ld_main,
  SUM(CASE WHEN code LIKE '688%' AND change_pct <= -19.8 THEN 1 ELSE 0 END) AS ld_star,
  SUM(CASE WHEN code LIKE '30%' AND change_pct <= -19.8 AND date >= ? THEN 1 ELSE 0 END) AS ld_gem20,
  SUM(CASE WHEN code LIKE '30%' AND change_pct <= -9.8 AND date < ? THEN 1 ELSE 0 END) AS ld_gem10,
  SUM(CASE WHEN change_pct > 0 THEN 1 ELSE 0 END) AS adv,
  SUM(CASE WHEN change_pct < 0 THEN 1 ELSE 0 END) AS dec
FROM stock_daily
WHERE date >= ? AND date <= ?
  AND (code LIKE '60%' OR code LIKE '00%' OR code LIKE '30%' OR code LIKE '688%')
GROUP BY date ORDER BY date
"""


def _load_counts(start_date: str, end_date: str) -> pd.DataFrame:
    """加载 [start_date, end_date] 每日涨停/跌停家数 → DataFrame[date, limit_up, limit_down]。"""
    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA busy_timeout=60000")
    gd = GEM_20PCT_DATE
    df = pd.read_sql_query(
        _LIMIT_SQL, conn, params=(gd, gd, gd, gd, start_date, end_date))
    conn.close()
    if df.empty:
        return df
    df["limit_up"] = df["lu_main"] + df["lu_star"] + df["lu_gem20"] + df["lu_gem10"]
    df["limit_down"] = df["ld_main"] + df["ld_star"] + df["ld_gem20"] + df["ld_gem10"]
    denom = (df["adv"] + df["dec"]).replace(0, np.nan)
    df["up_ratio"] = df["adv"] / denom
    return df[["date", "limit_up", "limit_down", "up_ratio"]]


def get_panic_extreme(trade_date, roll: int = 250, sigma: float = 2.0) -> dict | None:
    """计算 trade_date 的极端情绪反向信号(恐慌/亢奋), 点-in-time 无前视。

    Args:
        trade_date: date 对象或 ISO 字符串(如 date(2026,9,4) 或 "2026-09-04")。
        roll: 滚动窗口(交易日)算 z-score, 默认 250(与回测一致)。
        sigma: 极值阈值(z-score), 默认 2.0。

    Returns:
        dict {date, limit_up, limit_down, z_limit_up, z_limit_down, up_ratio,
              is_panic(跌停 OR 宽度), is_panic_breadth, panic_type("跌停"/"宽度"/"跌停+宽度"),
              is_euphoria, signal, text}, 数据不足返回 None。
    """
    if isinstance(trade_date, date):
        end = trade_date.isoformat()
    else:
        end = str(trade_date)
    start = (date.fromisoformat(end) - timedelta(days=max(roll * 2, 500))).isoformat()

    df = _load_counts(start, end)
    if df.empty:
        return None

    # 点-in-time z-score: 用前 roll 日的 mean/std(shift(1) 排除当日, 无前视)
    for col in ("limit_up", "limit_down"):
        s = df[col].astype(float)
        mu = s.rolling(roll, min_periods=roll).mean().shift(1)
        sd = s.rolling(roll, min_periods=roll).std().shift(1)
        df[f"z_{col}"] = (s - mu) / sd.replace(0, np.nan)

    last = df.iloc[-1]
    lu = int(last["limit_up"])
    ld = int(last["limit_down"])
    z_up = float(last["z_limit_up"]) if not pd.isna(last["z_limit_up"]) else None
    z_down = float(last["z_limit_down"]) if not pd.isna(last["z_limit_down"]) else None
    up_ratio = float(last["up_ratio"]) if not pd.isna(last["up_ratio"]) else None

    # 恐慌两个正交触发源(OR): ①跌停踩踏(深尾) ②宽度普跌(浅跌但广)。09-11 是②: 跌停仅 23 只
    # (z=0.18)却 88% 个股跌(up_ratio=10.2%), ①抓不到, ②能抓到。
    is_panic_ld = z_down is not None and z_down > sigma
    is_panic_breadth = up_ratio is not None and up_ratio < BREADTH_PANIC_RATIO
    is_panic = is_panic_ld or is_panic_breadth
    is_euphoria = z_up is not None and z_up > sigma

    if is_panic:
        signal = "恐慌极值"
        if is_panic_ld and is_panic_breadth:
            panic_type = "跌停+宽度"
        elif is_panic_breadth:
            panic_type = "宽度"
        else:
            panic_type = "跌停"
        parts = []
        if is_panic_ld:
            parts.append(f"跌停家数 {ld} (z={z_down:.2f}>+{sigma}) 踩踏恐慌")
        if is_panic_breadth:
            parts.append(f"上涨家数占比 {up_ratio*100:.1f}% (<{BREADTH_PANIC_RATIO*100:.0f}%) 普跌恐慌")
        text = ("、".join(parts) + "。历史恐慌极值后 20 日指数反弹(跌停踩踏 +1.31% / "
                f"宽度普跌 +0.82%~+1.44%) → 逆势加仓/入场时机(别人恐慌我贪婪)。"
                f"提醒级信号, 非重仓梭哈。")
    elif is_euphoria:
        panic_type = ""
        signal = "亢奋极值"
        text = (f"涨停家数 {lu} (z={z_up:.2f}>+{sigma}) 赚钱效应扩散。历史证伪「顶」, 极值后"
                f"延续上涨 → 勿反向做空/减仓(踏空)。")
    else:
        panic_type = ""
        signal = "正常"
        text = ""

    return {
        "date": str(last["date"]),
        "limit_up": lu,
        "limit_down": ld,
        "z_limit_up": round(z_up, 2) if z_up is not None else None,
        "z_limit_down": round(z_down, 2) if z_down is not None else None,
        "up_ratio": round(up_ratio, 4) if up_ratio is not None else None,
        "is_panic": is_panic,
        "is_panic_breadth": is_panic_breadth,
        "panic_type": panic_type,
        "is_euphoria": is_euphoria,
        "signal": signal,
        "text": text,
    }


if __name__ == "__main__":
    import sys
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    d = date.today()
    sig = get_panic_extreme(d)
    if sig:
        print(f"日期 {sig['date']} | 涨停 {sig['limit_up']} (z={sig['z_limit_up']}) "
              f"跌停 {sig['limit_down']} (z={sig['z_limit_down']})")
        print(f"信号: {sig['signal']}")
        if sig["text"]:
            print(sig["text"])
    else:
        print("数据不足")
