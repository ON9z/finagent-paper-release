# -*- coding: utf-8 -*-
"""账本 `44` 残项（情绪反转那半）：把「极端情绪反向」的**前向收益口径**从不可交易指数
换成**可交易标的**，并沿【规模/风格阶梯】做一次分解 —— ⚠ 判「换口径翻符号」是现象还是机制。

做法（⚠ 刻意不复制事件识别逻辑）：
  ① ⭐ 事件集合**原样取自** `src/agent/sentiment_extreme_backtester.py`（复用它的 `load()`/`run()`；
     ⛔ 不另写一套阈值/事件定义）；
  ② ⭐ 本脚本**重推导**一遍 z-score 只为拿【事件的下标】，并**当场断言**它与模块自报的
     事件数 / 指数口径数值**逐项相等** ⇒ ⚠ 两套实现若缓慢分叉，这里会【红】，不会静默漂走
     （这是外部复核明确点出的风险：另立对照脚本的代价就是实现分叉）；
  ③ 只换【度量标的】：指数 / 各规模 ETF / **等权全 A**（由 stock_daily 当日截面合成，
     ⛔ 不受 ETF 覆盖年限限制）；
  ④ ⭐ 入场时点给两种：**T+0 收盘**（现行）与 **T+1 收盘**（⚠ 信号当日收盘才知 ⇒ T+0 是前视）；
  ⑤ 附一个**粗略**的 t 值，⚠ 并**明确标注它偏乐观**（事件重叠 ⇒ 未做 block bootstrap）。

用法:
  python -X utf8 scripts/sentiment_rerun_etf_vs_index.py
⚠ 只读连生产库。
"""
from __future__ import annotations

import argparse
import sqlite3
import sys

import numpy as np
import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.agent.sentiment_extreme_backtester import (  # noqa: E402
    DB, SentimentConfig, SentimentExtremeBacktester,
)

# 规模/风格阶梯：代码 · 类别 · 说明
LADDER = [
    ("000001", "index", "上证综指（⛔ 只覆盖沪市 —— 事件集含深市 ⇒ 基准错配）"),
    ("510050", "etf", "上证50ETF（超大盘）"),
    ("510300", "etf", "沪深300ETF（大盘）"),
    ("510500", "etf", "中证500ETF（中盘）"),
    ("159915", "etf", "创业板ETF（成长/中小）"),
    ("__EQ_ALL__", "synth", "等权全A（当日截面均值，小盘倾斜的合成篮子）"),
]

EQ_ALL_SQL = """
SELECT date, AVG(change_pct) AS eq_pct, COUNT(*) AS n_codes
FROM stock_daily
WHERE date >= ? AND (code LIKE '60%' OR code LIKE '00%' OR code LIKE '30%' OR code LIKE '688%')
GROUP BY date ORDER BY date
"""


def _series(c: sqlite3.Connection, code: str, start: str) -> pd.DataFrame:
    """返回 date, close 两列的 DataFrame（合成篮子按等权日均收益累乘重建）。"""
    if code == "__EQ_ALL__":
        d = pd.read_sql_query(EQ_ALL_SQL, c, params=(start,))
        d["close"] = (1.0 + d["eq_pct"] / 100.0).cumprod()
        return d[["date", "close"]]
    tbl = "index_daily" if code.startswith("000") and len(code) == 6 and code in (
        "000001", "000300", "000852", "000905") else "stock_daily"
    return pd.read_sql_query(
        "SELECT date, close FROM %s WHERE code=? AND date>=? ORDER BY date" % tbl,
        c, params=(code, start))


def _stats(close: np.ndarray, idxs: np.ndarray, h: int, entry_lag: int,
           n: int) -> tuple[float, float, int]:
    """返回 (事件均值, 粗略t, n)。entry_lag=0 ⇒ 事件日收盘入场；1 ⇒ T+1 收盘入场。"""
    rets = []
    for i in idxs:
        a, b = i + entry_lag, i + entry_lag + h
        if b < n:
            rets.append(close[b] / close[a] - 1.0)
    if not rets:
        return float("nan"), float("nan"), 0
    a = np.asarray(rets, dtype=float)
    t = float(a.mean() / (a.std(ddof=1) / np.sqrt(len(a)))) if len(a) > 1 and a.std(ddof=1) > 0 else float("nan")
    return float(a.mean()), t, len(a)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--market", default="000001")
    ap.add_argument("--start", default="2016-01-01")
    ap.add_argument("--sigma", type=float, default=2.0)
    ap.add_argument("--roll", type=int, default=250)
    ap.add_argument("--cost-bps", type=float, default=30.0,
                    help="单边成本(bp)，用于对照表里的净值扣费提示（默认 30bp）")
    args = ap.parse_args()

    cfg = SentimentConfig(market=args.market, start=args.start, roll=args.roll, sigma=args.sigma)
    bt = SentimentExtremeBacktester(cfg)
    if not bt.load():
        print("⛔ load 失败")
        return 2
    m = bt.run()
    b = bt.breadth
    n = len(b)

    # ---- ② 重推导事件下标 + 同口径自查（⚠ 不对就红）----
    z = {}
    for col in ("limit_up", "limit_down"):
        s = b[col]
        mu = s.rolling(cfg.roll, min_periods=cfg.roll).mean().shift(1)
        sd = s.rolling(cfg.roll, min_periods=cfg.roll).std().shift(1)
        z[col] = (s - mu) / sd.replace(0, np.nan)
    idx_up = np.where((z["limit_up"] > cfg.sigma).values)[0]   # 亢奋顶
    idx_dn = np.where((z["limit_down"] > cfg.sigma).values)[0]  # 恐慌

    checks = [
        (len(idx_up) == m["n_亢奋顶"], "亢奋顶事件数 我=%d 模块=%d" % (len(idx_up), m["n_亢奋顶"])),
        (len(idx_dn) == m["n_恐慌"], "恐慌事件数   我=%d 模块=%d" % (len(idx_dn), m["n_恐慌"])),
    ]
    ic = b["close"].values
    for h in cfg.horizons:
        mine = np.mean([ic[i + h] / ic[i] - 1.0 for i in idx_dn if i + h < n])
        checks.append((abs(mine - m["恐慌_%d" % h]) < 1e-9,
                       "指数口径 恐慌_%d 我=%.6f 模块=%.6f" % (h, mine, m["恐慌_%d" % h])))
    print("=== 环节②：同口径自查（⛔ 任一 False 即中止）===")
    for ok, msg in checks:
        print("  %s %s" % ("✅" if ok else "⛔", msg))
    if not all(ok for ok, _ in checks):
        print("⛔ 我的事件/口径与模块不一致 ⇒ 中止（⛔ 不出一张错口径的对照表）")
        return 2

    print("\n样本 %s → %s · %d 个交易日 · 事件 亢奋顶=%d 恐慌=%d"
          % (b["date"].iloc[0], b["date"].iloc[-1], n, len(idx_up), len(idx_dn)))
    print("单边成本参考 %.0fbp（往返 %.0fbp ⇒ 10 日口径下 ≈ %.3fpp）"
          % (args.cost_bps, 2 * args.cost_bps, 2 * args.cost_bps / 10000 * 100))

    c = sqlite3.connect("file:%s?mode=ro" % DB.replace("\\", "/"), uri=True)

    for lag, lagname in ((0, "T+0 收盘入场（⚠ 现行口径 = 前视：信号当日收盘才知）"),
                         (1, "T+1 收盘入场（可交易）")):
        print("\n" + "=" * 100)
        print("### 入场口径：%s" % lagname)
        print("=" * 100)
        for h in cfg.horizons:
            print("\n--- horizon %d 日 ---" % h)
            print("  %-34s %9s %10s %10s %10s %8s %8s" %
                  ("度量标的", "基线", "亢奋顶", "恐慌", "Δ亢奋", "t亢奋", "n"))
            for code, kind, label in LADDER:
                s = _series(c, code, cfg.start)
                mg = b[["date"]].merge(s, on="date", how="inner")
                if len(mg) != n:
                    print("  %-34s ⚠ 对齐后 %d 行 != %d ⇒ 跳过（口径不同）" % (label[:34], len(mg), n))
                    continue
                cl = mg["close"].values
                base = [cl[i + lag + h] / cl[i + lag] - 1.0
                        for i in range(n - lag - h)]
                up_m, up_t, _ = _stats(cl, idx_up, h, lag, n)
                dn_m, _dn_t, _ = _stats(cl, idx_dn, h, lag, n)
                print("  %-34s %+8.2f%% %+9.2f%% %+9.2f%% %+9.2f%% %+8.1f %8d" %
                      (label[:34], np.mean(base) * 100, up_m * 100, dn_m * 100,
                       (up_m - np.mean(base)) * 100, up_t, len(idx_up)))
        if lag == 0:
            print("\n  ⚠ 上面这块是**现行口径**（前视）。判它只用下面的 T+1 块。")

    c.close()
    print("\n" + "=" * 100)
    print("⚠ 判读纪律：")
    print("  · 押跌(亢奋顶)要 Δ<0；押涨(恐慌)要 Δ>0。⛔ 绝对值大小不是判决，符号 + 显著性才是。")
    print("  · t 值**偏乐观**（事件重叠，未做 block bootstrap / Newey-West）⇒ ⛔ 别当显著性证据。")
    print("  · Δ 必须盖过往返成本（≈ %.1fpp @ %dbp）才谈得上可交易。" % (2 * args.cost_bps / 100, args.cost_bps))
    print("  · ⚠ 本表**不主张因果**：上证综指只覆盖沪市，而事件集含深市 ⇒ 换基准即换【域】。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
