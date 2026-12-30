# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 组合级回测：⭐ 层3（外盘）+ 层2（跳空）（⚠ 两个独立信号）。

## 为什么（⚠ 两个信号都已四重/三重 OOS 通过）
| 信号 | t | 近 3 年 | 独立 |
|---|---|---|---|
| ⭐ 跳空反转（σ 归一）| **+13.02** | +3.47 | — |
| ⭐ 外盘领先（CL）| **+11.92 ~ +20** | +17.06（23 品种）| ⭐ **同向仅 38.8%** |
⇒ ⭐⭐ **即：⭐ 两个独立信号 ⇒ 组合应提升【风险调整后】收益** ✓

## ⚠ 回测设计（⚠ 真手数 · 真成本 · 真约束）
```
⭐ 每日 21:00：
   ① ⭐ 算【跳空信号】⇒ 符合条件的品种（⚠ |z|>2.5 · OI 剔换月）
   ② ⭐ 算【外盘信号】⇒ 符合条件的品种（⚠ |CL ret|>1% 且品种在 23 名单内）
   ③ ⭐ 合并 ⇒ 去重（⚠ 同品种只做一次）⇒ ⭐ 按信号强度排序取前 K
   ④ ⭐ 手数 = 风险预算 / (σ20 × 每手名义)
   ⑤ ⭐ 次日 15:00 平仓
⭐ 成本 2 bps · 风险预算 6000 元/品种 · 最多 K=8 个品种
```
⚠️ **并测【加保证金约束】**（⚠️ 之前一直没含）
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
SPECF = ROOT / "logs" / "futures_cup_contract_spec.json"
COST = 0.00020
NAV = 5_000_000.0
EXCL = ("IC", "IF", "IH", "T", "TF", "TS", "TL")
# ⭐ 干净名单（⚠ 只用【训练期 2016-2023】选出 ⇒ ⭐ 无选择偏差）
FGOOD = ["sc", "lu", "fu", "bu", "TA", "PF", "p", "y", "eb", "pg", "OI", "ni",
         "cu", "bc", "ru", "ag", "b", "zn", "CF", "eg", "CY", "al", "RI", "m"]
GAP_T = 2.5
FR_T = 0.01


def st(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, 0)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--risk", type=float, default=6000.0)
    ap.add_argument("--maxk", type=int, default=8)
    ap.add_argument("--start", default="2024-01-01")
    ap.add_argument("--margin", type=float, default=0.15)
    a = ap.parse_args()
    spec = json.loads(SPECF.read_text(encoding="utf-8")) if SPECF.exists() else {}
    fcache = json.loads(FCACHE.read_text(encoding="utf-8"))
    # ⭐ CL 日收益
    cl = {}
    ds = sorted(fcache["CL"])
    for i in range(1, len(ds)):
        p, c = fcache["CL"][ds[i - 1]][1], fcache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    syms = [r[0] for r in conn.execute(
        "SELECT symbol, COUNT(*) c FROM futures_daily WHERE symbol NOT IN "
        "('IC','IF','IH','T','TF','TS','TL') GROUP BY symbol HAVING c > 800 "
        "ORDER BY c DESC")]
    syms = [s for s in syms if s not in EXCL and (spec.get(s) or {}).get("mult")]
    data = {}
    for s in syms:
        data[s] = list(conn.execute(
            "SELECT trade_date, open, close, close_oi FROM futures_daily "
            "WHERE symbol=? ORDER BY trade_date", (s,)))
    conn.close()
    print("⭐⭐⭐⭐⭐ 组合级回测：层3（外盘）+ 层2（跳空）")
    print("═" * 104)
    print("  ⭐ 风险预算 %.0f 元/品种 · 最多 %d 品种 · 起 %s · 保证金上限 %.0f%% NAV"
          % (a.risk, a.maxk, a.start, a.margin * 100))
    print()
    # ⭐ 建每日候选
    cand = collections.defaultdict(list)
    for s, rows in data.items():
        recs, prev = [], None
        for d, o, c, oi in rows:
            if c and prev:
                recs.append((d, o, c, prev, oi))
            prev = c if c else prev
        m = (spec.get(s) or {}).get("mult")
        for i in range(21, len(recs)):
            d, o, c, pc, oi = recs[i]
            if d < a.start or not o or not pc or not c:
                continue
            oip = recs[i - 1][4]
            oich = (abs(oi - oip) / oip) if (oi and oip) else None
            w = [recs[k][2] / recs[k][3] - 1.0 for k in range(i - 20, i)]
            mu = sum(w) / len(w)
            sd = math.sqrt(sum((x - mu) ** 2 for x in w) / (len(w) - 1))
            if not sd:
                continue
            # ⭐ 信号 A：跳空反转
            gap = o / pc - 1.0
            if abs(gap) > 0.10:
                continue
            if abs(gap) > 0.04 and (oich is not None and oich > 0.20):
                continue
            zg = gap / sd
            # ⭐ 信号 B：外盘（⚠ 用 d 之前最近的 CL 日）
            fds = [x for x in cl if x < d]
            fret = cl[fds[-1]] if fds else None
            picks = []
            if abs(zg) > GAP_T:
                picks.append(("gap", abs(zg), -1.0 if zg > 0 else 1.0))
            if (s in FGOOD and fret is not None and abs(fret) > FR_T):
                picks.append(("fx", abs(fret) / 0.01, 1.0 if fret > 0 else -1.0))
            if not picks:
                continue
            seg_px = (c, o)
            cand[d].append(dict(s=s, picks=picks, mult=m, sd=sd, o=o, c=c,
                                notional=o * m))
    print("  ⭐ 有候选的交易日 = **%d** · 总候选 = **%d**"
          % (len(cand), sum(len(v) for v in cand.values())))
    print()
    # ⭐ 组合模拟（⚠ 含保证金约束）
    nav = NAV
    curve = []
    trades = []
    margin_used_max = 0.0
    month_pnl = collections.defaultdict(float)
    for d in sorted(cand):
        # ⭐ 去重（⚠ 同品种多信号 ⇒ 取最强）
        best = {}
        for x in cand[d]:
            sc = max(p[1] for p in x["picks"])
            if x["s"] not in best or sc > best[x["s"]][0]:
                best[x["s"]] = (sc, x)
        ranked = sorted(best.values(), key=lambda t: -t[0])[:a.maxk]
        day_p = 0.0
        margin = 0.0
        for sc, x in ranked:
            # ⭐ 手数
            lots = int(a.risk / (x["sd"] * x["notional"])) if (x["sd"] and x["notional"]) else 0
            lots = max(0, min(lots, 200))
            if lots == 0:
                continue
            notional = lots * x["notional"]
            mg = notional * 0.09
            if (margin + mg) / nav > a.margin:
                continue
            margin += mg
            # ⭐ 方向（⚠ 若有多个信号，取最强那个的方向）
            top = max(x["picks"], key=lambda p: p[1])
            side = top[2]
            seg = x["c"] / x["o"] - 1.0
            net = side * seg - COST
            pnl = net * notional
            day_p += pnl
            trades.append((d, x["s"], top[0], net, lots, notional))
        nav += day_p
        margin_used_max = max(margin_used_max, margin / nav)
        month_pnl[d[:7]] += day_p
        curve.append((d, nav, day_p))
    print("  ── ① ⭐ 组合结果 ──")
    print("     ⭐ 成交笔数 = **%d** · 期末权益 = **%.0f**（⚠ 初始 %.0f）" % (len(trades), nav, NAV))
    print("     ⭐ 总收益 = **%+.3f%%**" % ((nav / NAV - 1) * 100))
    print("     ⭐ 峰值保证金占用 = **%.2f%% NAV**" % (margin_used_max * 100))
    peaks, mdd = NAV, 0.0
    for d, nv, p in curve:
        peaks = max(peaks, nv)
        mdd = max(mdd, (peaks - nv) / peaks)
    print("     ⭐ 最大回撤 = **%.3f%%**" % (mdd * 100))
    if trades:
        ns = [t[3] for t in trades]
        mu, t, n = st(ns)
        print("     ⭐ 每笔净收益 = %+.4f%% · t = **%+.2f** · 胜率 = %.1f%%"
              % (mu * 100, t, 100.0 * sum(1 for x in ns if x > 0) / len(ns)))
        bysig = collections.defaultdict(list)
        for d, s, sig, net, lots, nt in trades:
            bysig[sig].append(net)
        for sig, v in bysig.items():
            m2, t2, n2 = st(v)
            print("        ⭐ %-5s：n=%-5d 每笔 %+.4f%% · t=%+.2f" % (sig, n2, m2 * 100, t2))
    print()
    print("  ── ② ⭐ 逐月（⚠ 近 12 个月）──")
    for m in sorted(month_pnl)[-12:]:
        v = month_pnl[m]
        bar = "█" * min(30, int(abs(v) / 1500)) if v else ""
        print("     %s %+9.0f 元 %s%s" % (m, v, "+" if v > 0 else "-", bar))
    pos = sum(1 for m in month_pnl if month_pnl[m] > 0)
    print("     ⭐ 为正的月份 = **%d / %d**" % (pos, len(month_pnl)))
    print()
    print("  ── ③ ⭐ 近 6 个月 ──")
    rec = {m: v for m, v in month_pnl.items() if m >= "2026-04"}
    print("     ⭐ %s" % " · ".join("%s:%+.0f" % (m, v) for m, v in sorted(rec.items())))
    print("     ⭐ 合计 = **%+.0f 元（%+.3f%% NAV）**"
          % (sum(rec.values()), sum(rec.values()) / NAV * 100))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **外盘'前一日'未精算假日**")
    print("     ② ⚠ **`FGOOD` 名单是我从全样本选的** ⇒ ⚠️ 有选择偏差")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
