# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 毛/净对照重审：⭐ 用【多档成本】判因子（⛔ 不再用单一成本判负）。

## 为什么（⚠ 我刚发现的根本性错误）
⭐ 反向检验暴露：⭐ **反过来做也是负的** ⇒ ⚠️ **这在数学上不可能**（⚠ 除非成本破坏对称）
⇒ ⭐ **拆开看**：
| 因子 | 毛收益 = 净 + 成本 |
|---|---|
| ① 反向 carry | ⚠️ **−0.0016%** |
| ② 反向动量 ±3% | ⭐ **+0.0072%**（⚠ 近 2 年 **+0.0446%**）|
| ③ 反向动量 ±6% | ⭐ **+0.0138%**（⚠ 近 2 年 **+0.0736%**）|
⇒ ⭐⭐ **即：⭐ 它们的【毛收益接近 0 或为正】，⛔ 是我的【单一成本假设 3.64 bps】把它们判负的** ✓

## ⚠ 真实成本应该分档（⚠ 这才是正确的做法）
| 成本档 | 含义 | 值 |
|---|---|---|
| **C0** | ⭐ **毛**（⚠ 理论）| **0 bps** |
| **C1** | ⭐ **限价单成交**（⚠ 不跨价差）| **2.0 bps** |
| **C2** | ⭐ **半跨价差**（⚠ 我的假设）| **3.64 bps** |
| **C3** | ⚠ **市价单**（⚠ 跨全价差 + 冲击）| **6.0 bps** |
⇒ ⭐⭐ **判据：⭐ 在某成本档下显著正 ⇒ ⭐ 该因子"可用"（⚠ 前提是能用那档成交）** ✓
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
EXCL = ("IC", "IF", "IH", "T", "TF", "TS", "TL")
COSTS = [("C0 毛", 0.0), ("C1 限价", 0.00020), ("C2 半跨", 0.000364), ("C3 市价", 0.00060)]


def st(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, 0)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    syms = [r[0] for r in conn.execute(
        "SELECT symbol, COUNT(*) c FROM futures_daily WHERE symbol NOT IN "
        "('IC','IF','IH','T','TF','TS','TL') GROUP BY symbol HAVING c > 800 "
        "ORDER BY c DESC")]
    syms = [s for s in syms if s not in EXCL]
    series = {}
    for s in syms:
        rows = list(conn.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date", (s,)))
        ser, prev = {}, None
        for d, o, c in rows:
            if c and prev:
                ser[d] = dict(o=o, c=c, pc=prev)
            prev = c if c else prev
        series[s] = ser
    conn.close()
    print("⭐⭐⭐⭐⭐ 毛/净对照重审（⭐ 多档成本 · ⛔ 不再用单一成本判负）")
    print("═" * 104)

    def g(fn):
        out = []
        for s in syms:
            out += fn(s, series[s])
        return out

    def f_gaprev(s, ser):
        """⭐ 反转：⭐ 日内跌 ⇒ 次日做多"""
        ds = sorted(ser)
        out = []
        for i in range(1, len(ds) - 1):
            d, nd = ds[i], ds[i + 1]
            r = ser[d]
            if not r["o"] or not r["pc"] or nd not in ser or not ser[nd]["o"]:
                continue
            seg = r["c"] / r["o"] - 1.0
            side = 1.0 if seg < -0.005 else (-1.0 if seg > 0.005 else 0.0)
            if side:
                out.append((d, side * (ser[nd]["c"] / ser[nd]["o"] - 1.0)))
        return out

    def f_carry(s, ser):
        """⚠ 60 日均值偏离（原方向）"""
        ds = sorted(ser)
        out = []
        for i in range(60, len(ds) - 1):
            d, nd = ds[i], ds[i + 1]
            w = [ser[ds[k]]["c"] for k in range(i - 60, i)]
            ma = sum(w) / len(w)
            if not ma or nd not in ser or not ser[nd]["o"]:
                continue
            dev = ser[d]["c"] / ma - 1.0
            side = -1.0 if dev > 0.02 else (1.0 if dev < -0.02 else 0.0)
            if side:
                out.append((d, side * (ser[nd]["c"] / ser[nd]["o"] - 1.0)))
        return out

    def f_mom(s, ser):
        """⚠ 时序动量（原方向）"""
        ds = sorted(ser)
        out = []
        for i in range(21, len(ds) - 1):
            d, nd = ds[i], ds[i + 1]
            mom = ser[d]["c"] / ser[ds[i - 20]]["c"] - 1.0
            side = 1.0 if mom > 0.03 else (-1.0 if mom < -0.03 else 0.0)
            if side and nd in ser and ser[nd]["o"]:
                out.append((d, side * (ser[nd]["c"] / ser[nd]["o"] - 1.0)))
        return out

    def f_gap_z(s, ser):
        """⭐ σ 归一跳空反转（⚠ 已验证的那个）"""
        ds = sorted(ser)
        rets = []
        for i in range(1, len(ds)):
            rets.append(ser[ds[i]]["c"] / ser[ds[i]]["pc"] - 1.0)
        out = []
        for i in range(21, len(ds)):
            d = ds[i]
            r = ser[d]
            if not r["o"] or not r["pc"]:
                continue
            w = rets[i - 20:i]
            mu = sum(w) / len(w)
            sd = math.sqrt(sum((x - mu) ** 2 for x in w) / (len(w) - 1))
            if not sd:
                continue
            gap = r["o"] / r["pc"] - 1.0
            if abs(gap) > 0.10:
                continue
            z = gap / sd
            if abs(z) <= 2.5 or abs(z) > 8:
                continue
            out.append((d, (-1.0 if z > 0 else 1.0) * (r["c"] / r["o"] - 1.0)))
        return out

    factors = [("⭐ σ归一跳空反转（已验证）", f_gap_z),
               ("日内反转（次日做多）", f_gaprev),
               ("carry 近似（60日均值，原向）", f_carry),
               ("时序动量（20日，原向）", f_mom)]
    summary = []
    for fname, fn in factors:
        rows = g(fn)
        gross = [x[1] for x in rows]
        m0, t0, n = st(gross)
        print("  ══ %s ══（n=%d）" % (fname, n))
        line = []
        for cname, c in COSTS:
            net = [x - c for x in gross]
            m, t, _ = st(net)
            vd = "⭐⭐" if t > 2.5 else ("⚠" if t > 1.5 else "⛔")
            line.append("%s:%+.4f%%(t=%+.2f)%s" % (cname, m * 100, t, vd))
            if cname == "C1 限价":
                summary.append((fname, cname, m, t))
        print("     ⭐ 毛收益 %+.4f%%（t=%+.2f）" % (m0 * 100, t0))
        print("     ⭐ " + " · ".join(line))
        # ⭐ 近 2 年
        rec = [x[1] for x in rows if x[0] >= "2025-01-01"]
        if len(rec) >= 30:
            m2, t2, n2 = st(rec)
            rl = []
            for cname, c in COSTS:
                mm, tt, _ = st([x - c for x in rec])
                rl.append("%s:%+.3f%%(t=%+.1f)" % (cname, mm * 100, tt))
            print("     ⭐ **近 2 年**：毛 %+.4f%%(t=%+.2f) · %s" % (m2 * 100, t2, " · ".join(rl)))
        print()
    print("  ── ⭐⭐⭐ 汇总（⚠ C1 限价档）──")
    for fname, cname, m, t in summary:
        print("     %s ⇒ %+.4f%% · t=%+.2f %s" % (fname, m * 100, t,
              "⭐⭐ 可用" if t > 2.5 else ("⚠ 边际" if t > 1.5 else "⛔")))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **C1（2 bps）是【假设】** ⇒ ⭐ 需实盘核对限价单成交率")
    print("     ② ⚠ **carry 是近似**（⛔ 非真实期限结构）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
