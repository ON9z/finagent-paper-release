# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 执行时序精算：⭐ 外盘信号在 21:00 到底可不可得？

## 为什么（⚠ 我发现的对齐问题）
| 事实 | 值 |
|---|---|
| 平台把"10-08 晚 21:00 开的市场"标为 **tradeDate=20261009** | ✅ 实测 |
| ⭐ CL 的 "10-08" 收盘 ≈ 北京 **10-09 凌晨 3 点** | ⚠️ 推断 |
⇒ ⚠️ **所以国内 10-09 日段（10-08 21:00 → 10-09 15:00）【开始时】，CL 10-08 还没收盘** ⇒
⭐⭐ **我此前"用 d 之前最近的 CL 日"的对齐 = 可能前视** ✓

## ⚠ 本器测三种【可严格执行】的对齐
| 对齐 | 含义 | ⚠️ 何时可得 |
|---|---|---|
| **L1** | ⭐ 用 CL 的【日历日 = D−1】 | ⭐ **D 凌晨 3 点 ⇒ 在 D−1 的 21:00 之后** ⚠️ 仍偏晚 |
| **L2** | ⭐ 用 CL 的【日历日 = D−2】 | ⭐ **D−1 凌晨 3 点 ⇒ 早于 D−1 的 21:00** ✅ **严格可得** |
| **L3** | ⚠ 用 CL 的【日历日 = D】（⚠ 我此前近似）| ⛔ **D 凌晨 3 点 ⇒ 段开始后才得** ⇒ **前视** |
⚠️ **注意 D = 国内【交易日】**（⚠ 而夜盘在 D−1 的 21:00）
⇒ ⭐ **判据：⭐ 若 L2 显著 ⇒ 真实可交易；若只有 L3 显著 ⇒ ⛔ 不可交易** ✓
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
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
COST = 0.00020

FVARS = ["sc", "lu", "fu", "bu", "TA", "PF", "p", "y", "eb", "pg", "OI", "ni",
         "cu", "bc", "ru", "ag", "b", "zn", "CF", "eg", "CY", "al", "RI", "m"]


def st(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, 0)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def add_days(s: str, k: int) -> str:
    return (dt.date.fromisoformat(s) + dt.timedelta(days=k)).isoformat()


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    data = {}
    for v in FVARS:
        data[v] = list(conn.execute(
            "SELECT trade_date, open, close, close_oi FROM futures_daily "
            "WHERE symbol=? ORDER BY trade_date", (v,)))
    conn.close()
    print("⭐⭐⭐⭐⭐ 执行时序精算：外盘信号在 21:00 可不可得？")
    print("═" * 104)
    print("  ⭐ D = 国内【交易日】（⚠ 其夜盘在 D−1 的 21:00）")
    print("  ⭐ L1：用 CL 日历日 = D−1 ｜ L2：= D−2（⭐ 严格可得）｜ L3：= D（⚠ 前视）")
    print()
    print("  %-12s %8s %12s %9s %10s | %12s %9s | %12s %9s"
          % ("段", "n", "L1 净", "L1 t", "L1 胜率", "L2 净", "L2 t", "L3 净", "L3 t"))
    print("  " + "-" * 104)

    def collect(delta: int):
        out = []
        for v in FVARS:
            rows = data[v]
            if len(rows) < 30:
                continue
            ser, prev = {}, None
            for d, o, c, oi in rows:
                if c and prev:
                    ser[d] = dict(o=o, c=c, pc=prev, oi=oi)
                prev = c if c else prev
            dds = sorted(ser)
            for i in range(21, len(dds)):
                D = dds[i]
                oip = ser[dds[i - 1]]["oi"]
                r = ser[D]
                oich = (abs(r["oi"] - oip) / oip) if (r["oi"] and oip) else None
                gap = r["o"] / r["pc"] - 1.0
                if abs(gap) > 0.10:
                    continue
                if abs(gap) > 0.04 and (oich is not None and oich > 0.20):
                    continue
                # ⭐ 目标：⭐ D 日的段
                seg = r["c"] / r["o"] - 1.0
                if abs(seg) > 0.12:
                    continue
                # ⭐ 外盘：⭐ 找日历日 ≤ target 的最近 CL 日
                target = add_days(D, delta)
                cand = [x for x in cds if x <= target]
                if not cand:
                    continue
                F = cand[-1]
                fr = cl[F]
                if abs(fr) > 0.12:
                    continue
                out.append((D, v, fr, seg))
        return out

    for nm, delta in (("L1 (D−1)", -1), ("L2 (D−2)", -2), ("L3 (D)", 0)):
        o = collect(delta)
        sub = [x for x in o if abs(x[2]) > 0.01]
        ys = [(1.0 if fr > 0 else -1.0) * seg - COST for _, _, fr, seg in sub]
        mu, t, n = st(ys)
        win = sum(1 for y in ys if y > 0) / len(ys) if ys else 0
        print("  %-12s %8d %+11.4f%% %+8.2f %9.1f%%"
              % (nm, n, mu * 100, t, win * 100))
    print()
    # ⭐ 逐对齐详细
    print("  ── ⭐ 每个对齐的【分段】──")
    for nm, delta in (("L1", -1), ("L2", -2), ("L3", 0)):
        o = [x for x in collect(delta) if abs(x[2]) > 0.01]
        print("     ⭐ %s（n=%d）：" % (nm, len(o)))
        for lab, lo, hi in (("2016~2020", "2016", "2020"), ("2021~2023", "2021", "2023"),
                            ("⭐ 2024~2026", "2024", "2026")):
            sub = [x for x in o if lo <= x[0][:4] <= hi]
            ys = [(1.0 if fr > 0 else -1.0) * seg - COST for _, _, fr, seg in sub]
            m2, t2, n2 = st(ys)
            print("         ⭐ %-12s n=%-5d 净 %+.4f%% · t **%+.2f**" % (lab, n2, m2 * 100, t2))
    print()
    print("  ── ⭐⭐⭐ 判据 ──")
    print("     ⭐ 若 **L2 显著** ⇒ ⭐ **严格可得 ⇒ 真实可交易** ✓")
    print("     ⛔ 若 **只有 L3 显著** ⇒ ⛔ **前视 ⇒ 我的层 3 结论必须撤回**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **CL 收盘时刻是我【推断】的（约北京 3 点）** ⇒ ⚠️ 可再核")
    print("     ② ⚠ **未考虑美盘假日与国内假日差**")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
