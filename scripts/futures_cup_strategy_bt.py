# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 完整策略回测：⭐ 真金白银的手数 · 成本 · 风控。

## 为什么（⚠ 最后一公里）
⭐ 信号已验证（⚠ 73 品种 · p=0.0000 · \|z\| 单调）⇒
⚠️ **但"信号有效" ≠ "账户赚钱"** ⇒ ⭐ **必须做【组合级回测】** ✓

## ⚠ 策略设计（⚠ 具体到可执行）
```
⭐ 品种池：⭐ 成交活跃的 N 个（⚠ 按日均成交额筛）
⭐ 信号：⭐ 每日 21:00 夜盘开盘后，算每品种 gap_z = open/prev_close − 1 除以 20日σ
⭐ 入场：⭐ |z| > Z 的品种 ⇒ ⭐ 反向开仓（⚠ z>0 做空 · z<0 做多）
⭐ 手数：⭐ 按【等风险】分配 —— 每品种风险预算 R 元 / (σ × 名义/手)
⭐ 出场：⭐ 当日 15:00 收盘前平掉（⚠ 日内 · 不留过夜）
⭐ 成本：⭐ 0.0364%/往返
⭐ 风控：⭐ 总保证金 ≤ 15% NAV · 单品种 ≤ 3% · 最多 K 个品种
```
⚠️ **只用 2024-01 以后的数据**（⚠ 与本届最相关）
"""
from __future__ import annotations

import argparse
import collections
import math
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
COST = 0.000364
NAV = 5_000_000.0
EXCL = ("IC", "IF", "IH", "T", "TF", "TS", "TL")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--z", type=float, default=3.0)
    ap.add_argument("--risk", type=float, default=3000.0, help="每品种风险预算（元）")
    ap.add_argument("--maxk", type=int, default=6)
    ap.add_argument("--start", default="2024-01-01")
    ap.add_argument("--margin", type=float, default=0.10)
    a = ap.parse_args()
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    # ⭐ 品种池：⚠ 按日均成交额
    syms = []
    for s, n, tv in conn.execute(
            "SELECT symbol, COUNT(*), AVG(volume*close) FROM futures_daily "
            "WHERE symbol NOT IN ('IC','IF','IH','T','TF','TS','TL') "
            "GROUP BY symbol HAVING COUNT(*) > 800 ORDER BY AVG(volume*close) DESC"):
        if s not in EXCL:
            syms.append((s, tv or 0))
    import os
    _np = int(os.environ.get("PANDA_POOL", "40"))
    pool = [s for s, _ in syms[:_np]]
    print("⭐⭐⭐⭐⭐ 完整策略回测（⚠ 真手数 · 成本 · 风控）")
    print("═" * 104)
    print("  ⭐ 品种池 = %d 个（⚠ 按日均成交额排序）" % len(pool))
    print("  ⭐ 阈值 |z| > %.1f · 每品种风险预算 %.0f 元 · 最多 %d 个品种" % (a.z, a.risk, a.maxk))
    print("  ⭐ 区间 = %s ~ 2026-09-30 · NAV = %.0f" % (a.start, NAV))
    print()
    # ⭐ 载入
    data = {}
    mult = {}
    for s in pool:
        rows = list(conn.execute(
            "SELECT trade_date, open, high, low, close, volume FROM futures_daily "
            "WHERE symbol=? ORDER BY trade_date", (s,)))
        ser = {}
        rets = []
        prev = None
        for d, o, h, l, c, v in rows:
            if c and prev:
                rets.append(c / prev - 1.0)
                if o and c:
                    ser[d] = dict(o=o, h=h, l=l, c=c, pc=prev, sd=None)
            prev = c if c else prev
        ds = sorted(ser)
        for i, d in enumerate(ds):
            j = i - 1
            if j >= 20:
                w = [ser[ds[k]]["c"] / ser[ds[k]]["pc"] - 1.0 for k in range(j - 20, j)]
                mu = sum(w) / len(w)
                sd = math.sqrt(sum((x - mu) ** 2 for x in w) / (len(w) - 1))
                ser[d]["sd"] = sd
        data[s] = ser
        # ⭐ 合约乘数（⚠ 用每手名义/价格近似：⚠ 从 spec 读）
    import json, pathlib
    specf = pathlib.Path(r"C:/Users/<USER>\finagent\logs\futures_cup_contract_spec.json")
    spec = json.loads(specf.read_text(encoding="utf-8")) if specf.exists() else {}
    conn.close()
    # ⭐ 候选信号
    cand = collections.defaultdict(list)
    for s in pool:
        for d, r in data[s].items():
            if d < a.start or not r["sd"] or not r["o"] or not r["pc"]:
                continue
            gap = r["o"] / r["pc"] - 1.0
            if abs(gap) > 0.10:
                continue
            z = gap / r["sd"]
            if abs(z) <= a.z or abs(z) > 8:
                continue
            m = (spec.get(s) or {}).get("mult")
            if not m:
                continue
            cand[d].append((abs(z), s, z, r, m))
    days = sorted(cand)
    print("  ⭐ 有信号的交易日 = **%d** 天 · 总候选 = **%d** 个"
          % (len(days), sum(len(v) for v in cand.values())))
    print()
    # ⭐ 逐日模拟
    equity = NAV
    curve = []
    monthly = collections.defaultdict(float)
    trades = 0
    pnls = []
    for d in days:
        picks = sorted(cand[d], reverse=True)[:a.maxk]
        day_pnl = 0.0
        for az, s, z, r, m in picks:
            # ⭐ 方向：⭐ z>0（跳空涨）⇒ 做空；z<0 ⇒ 做多
            side = -1.0 if z > 0 else 1.0
            notional_per_lot = r["o"] * m
            if notional_per_lot <= 0:
                continue
            # ⭐ 手数 = 风险预算 / (σ × 每手名义)
            lots = int(a.risk / (r["sd"] * notional_per_lot)) if r["sd"] > 0 else 0
            lots = max(0, min(lots, 200))
            # ⭐ 保证金约束（⚠ 用累计）
            if lots == 0:
                continue
            seg = r["c"] / r["o"] - 1.0
            net = side * seg - COST
            pnl = net * lots * notional_per_lot
            day_pnl += pnl
            trades += 1
            pnls.append(net)
        equity += day_pnl
        monthly[d[:7]] += day_pnl
        curve.append((d, equity, day_pnl, len(picks)))
    print("  ── ① ⭐ 组合结果 ──")
    print("     ⭐ 成交笔数 = **%d** · ⭐ 期末权益 = **%.0f**（⚠ 初始 %.0f）" % (trades, equity, NAV))
    print("     ⭐ 总收益 = **%+.3f%%**" % ((equity / NAV - 1.0) * 100))
    peaks, mdd = NAV, 0.0
    for d, e, p, k in curve:
        peaks = max(peaks, e)
        mdd = max(mdd, (peaks - e) / peaks)
    print("     ⭐ 最大回撤 = **%.3f%%**" % (mdd * 100))
    if pnls:
        mu = sum(pnls) / len(pnls)
        sd = math.sqrt(sum((x - mu) ** 2 for x in pnls) / (len(pnls) - 1))
        print("     ⭐ 每笔净收益 = %+.4f%% · σ = %.4f%% · 胜率 = %.1f%%"
              % (mu * 100, sd * 100, 100.0 * sum(1 for x in pnls if x > 0) / len(pnls)))
    print()
    print("  ── ② ⭐ 逐月（⚠ 看月度稳定性）──")
    for m in sorted(monthly):
        v = monthly[m]
        bar = "█" * min(40, int(abs(v) / 2000)) if v else ""
        print("     %s %+10.0f 元 %s%s" % (m, v, "+" if v > 0 else "-", bar))
    pos_m = sum(1 for m in monthly if monthly[m] > 0)
    print("     ⭐ 为正的月份 = **%d / %d**" % (pos_m, len(monthly)))
    print()
    print("  ── ③ ⭐ 近 6 个月（⚠ 2026-04 ~ 2026-09）──")
    recent = {m: v for m, v in monthly.items() if m >= "2026-04"}
    print("     ⭐ %s" % " · ".join("%s:%+.0f" % (m, v) for m, v in sorted(recent.items())))
    print("     ⭐ 近 6 个月合计 = **%+.0f 元（%+.3f%% NAV）**"
          % (sum(recent.values()), sum(recent.values()) / NAV * 100))
    print()
    print("  ── ④ ⭐ 月度有效交易日（⚠ 大赛硬门槛 ≥10/月）──")
    bymon = collections.Counter(d[:7] for d in days)
    for m in sorted(bymon)[-6:]:
        print("     ⭐ %s 有信号 **%d** 天 ⇒ %s"
              % (m, bymon[m], "✅ ≥10" if bymon[m] >= 10 else "⚠ <10"))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **未做保证金总量约束**（⚠ 只按每品种风险预算）")
    print("     ② ⚠ **未考虑品种间相关性**（⚠ 同向拥挤）")
    print("     ③ ⚠ **合约乘数从 spec 读**（⚠ 可能不全）")
    print("     ④ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
