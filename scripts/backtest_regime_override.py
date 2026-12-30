"""A/B 回测: 生产 detect_regime 的「急变强制覆盖(short-Sharpe ±2σ)」是否有信号。

比较 上证指数 000001 日线上, 每根 K 线:
  - before = detect_regime(apply_short_sharpe_override=False)  ← 旧行为(慢窗)
  - after  = detect_regime(apply_short_sharpe_override=True)   ← 新行为(接入了急变覆盖)

对每个「覆盖触发日」(before != after), 记录翻转方向 + 未来 5/10 日指数收益。
判据: 覆盖是否「提前抓住」了真实移动 —— 向上翻(BULL方向)后未来收益应>0,
向下翻(BEAR方向)后未来收益应<0。这是「信号」判据(与 ML 的 forward-return 方向性同标准),
不是完整 P&L 模拟(那需接入纸面引擎+置信度衰减)。
"""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.data.storage.repositories import IndexRepo
from src.analysis.regime import detect_regime

ORDER = {"STRONG_BULL": 4, "WEAK_BULL": 3, "RANGING": 2, "WEAK_BEAR": 1, "STRONG_BEAR": 0}


def load_index(years: int = 6) -> pd.DataFrame:
    """上证指数日线。优先 akshare sina 源拉长历史(DB index_daily 仅 ~64 天); 失败回退 DB。"""
    try:
        import akshare as ak
        raw = ak.stock_zh_index_daily(symbol="sh000001")
        df = pd.DataFrame({
            "date": pd.to_datetime(raw["date"]).dt.date,
            "close": raw["close"].astype(float),
            "volume": raw["volume"].astype(float),
        })
        df["change_pct"] = df["close"].pct_change() * 100.0
        if len(df) >= 130:
            cutoff = date.today() - timedelta(days=years * 365)
            df = df[df["date"] >= cutoff].reset_index(drop=True)
            return df
    except Exception as e:
        print(f"[warn] akshare 拉指数失败, 回退 DB: {e}", file=sys.stderr)

    with IndexRepo() as repo:
        daily = repo.get_daily("000001", date.today() - timedelta(days=years * 365), date.today())
    df = pd.DataFrame([{
        "date": d.date, "close": float(d.close),
        "volume": float(d.volume or 0), "change_pct": float(d.change_pct or 0),
    } for d in daily])
    return df.sort_values("date").reset_index(drop=True)


def fwd_ret(close, i, k):
    """未来 k 日收益(评估用未来信息, 非交易)。"""
    if i + k >= len(close):
        return None
    return close[i + k] / close[i] - 1.0


def main() -> int:
    df = load_index()
    if len(df) < 130:
        print(f"指数数据不足: 仅 {len(df)} 根, 需 >=130", file=sys.stderr)
        return 1
    close = df["close"].values
    dates = df["date"].values

    flips = []  # (date, before, after, dir, fwd5, fwd10)
    for i in range(60, len(df)):
        window = df.iloc[: i + 1]
        before = detect_regime(window, apply_short_sharpe_override=False)["regime"]
        after = detect_regime(window, apply_short_sharpe_override=True)["regime"]
        if before == after:
            continue
        d = 1 if ORDER[after] > ORDER[before] else -1
        flips.append((dates[i], before, after, d, fwd_ret(close, i, 5), fwd_ret(close, i, 10)))

    if not flips:
        print("覆盖从未触发(样本内无 ±2σ 急变), 无法评估。")
        return 0

    up = [f for f in flips if f[3] == 1]
    down = [f for f in flips if f[3] == -1]

    def mean(xs):
        xs = [x for x in xs if x is not None]
        return np.mean(xs) if xs else float("nan")

    def hit_rate(rows, k):
        """方向正确率: up 未来>0 / down 未来<0 的占比。"""
        vals = [(f[4] if k == 5 else f[5]) for f in rows]
        n = sum(1 for v in vals if v is not None)
        if n == 0:
            return float("nan"), 0
        correct = sum(
            1 for f, v in zip(rows, vals)
            if v is not None and ((f[3] == 1 and v > 0) or (f[3] == -1 and v < 0))
        )
        return (correct / n), n

    # 基线: 全样本未来收益(所有有效日)
    all_fwd5 = [fwd_ret(close, i, 5) for i in range(60, len(df))]
    all_fwd10 = [fwd_ret(close, i, 10) for i in range(60, len(df))]
    base5 = mean(all_fwd5)
    base10 = mean(all_fwd10)

    print(f"样本: {dates[0]} ~ {dates[-1]}, {len(df)} 根, 评估窗口 {len(df)-60} 日")
    print(f"覆盖触发(翻转)次数: {len(flips)}  ({len(up)} 向上翻 / {len(down)} 向下翻)")
    print(f"  触发率: {len(flips)/(len(df)-60):.2%}")
    print()
    print(f"基线(全部日)未来收益: 5日 {base5:+.2%}  10日 {base10:+.2%}")
    print()
    print("向上翻(→更牛)后:")
    print(f"  未来5日 {mean([f[4] for f in up]):+.2%}  未来10日 {mean([f[5] for f in up]):+.2%}")
    print(f"  方向正确率(涨): 5日 {hit_rate(up,5)[0]:.1%}(n={hit_rate(up,5)[1]})  10日 {hit_rate(up,10)[0]:.1%}(n={hit_rate(up,10)[1]})")
    print("向下翻(→更熊)后:")
    print(f"  未来5日 {mean([f[4] for f in down]):+.2%}  未来10日 {mean([f[5] for f in down]):+.2%}")
    print(f"  方向正确率(跌): 5日 {hit_rate(down,5)[0]:.1%}(n={hit_rate(down,5)[1]})  10日 {hit_rate(down,10)[0]:.1%}(n={hit_rate(down,10)[1]})")
    print()
    print("最近 20 次触发明细(日期 | 旧→新 | 未来5日 | 未来10日):")
    for f in flips[-20:]:
        d5 = f"{f[4]:+.2%}" if f[4] is not None else "  N/A"
        d10 = f"{f[5]:+.2%}" if f[5] is not None else "  N/A"
        print(f"  {f[0]} | {f[1]:>12}→{f[2]:<12} | {d5} | {d10}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
