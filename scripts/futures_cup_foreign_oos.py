# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 外盘信号的【决定性检验】：⭐ OOS + 与跳空信号的相关性。

## 为什么（⚠ 必须做才能用）
| # | 问题 | 为什么关键 |
|---|---|---|
| **1** | ⭐ **A（lag 1）的样本外** | ⚠️ 无 OOS 就不能用 |
| **2** | ⭐ **与"σ 归一跳空反转"的相关性** | ⚠️ 若高度相关 ⇒ 融合无意义（⚠ 我已踩过一次）|
| **3** | ⭐ **近期是否仍有效** | ⚠️ 2024~2026 才是要交易的时段 |
| **4** | ⭐ **可交易性**（⚠️ `sc` 名义 65 万/手 ⇒ ⚠️ 太大）| ⚠️ 需挑便宜品种 |

## ⚠ 品种可交易性（⚠ 一手名义）
| 品种 | 一手名义 | ⚠️ 判定 |
|---|---|---|
| `sc` 原油 | ≈ **657,000** | ⛔ **太大**（13% NAV）|
| `fu` 燃油 | ≈ **51,000** | ⭐ 可用 |
| `bu` 沥青 | ≈ **54,000** | ⭐ 可用 |
| `TA` PTA | ≈ **24,000** | ⭐ **便宜** |
| `MA` 甲醇 | ≈ **25,000** | ⭐ 便宜 |
| `cu` 铜 | ≈ **548,000** | ⛔ 太大 |
| `al` 铝 | ≈ **117,000** | ⚠️ 偏大 |
| `zn` 锌 | ≈ **129,000** | ⚠️ 偏大 |
| `ag` 白银 | ≈ **216,000** | ⛔ 太大 |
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
MAP = {"CL": ["fu", "bu", "TA", "MA", "pp", "l", "eg", "sc"],
       "GC": ["au", "ag"], "HG": ["cu", "al", "zn", "ni"],
       "SI": ["ag", "au"], "NG": ["PG", "l"]}
CHEAP = {"fu", "bu", "TA", "MA", "pp", "l", "eg", "v", "PG", "rb", "hc", "c", "m", "a"}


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
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    spec = json.loads(SPECF.read_text(encoding="utf-8")) if SPECF.exists() else {}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    dom = {}
    for c in sorted({v for vs in MAP.values() for v in vs}):
        rows = list(conn.execute(
            "SELECT trade_date, open, close, close_oi FROM futures_daily "
            "WHERE symbol=? ORDER BY trade_date", (c,)))
        ser, prev = {}, None
        for d, o, cc, oi in rows:
            if cc and prev:
                ser[d] = dict(o=o, c=cc, pc=prev, oi=oi)
            prev = cc if cc else prev
        dom[c] = ser
    conn.close()
    print("⭐⭐⭐⭐⭐ 外盘信号的决定性检验（OOS + 相关性 + 近期）")
    print("═" * 104)
    # ⭐ 记录每个 (外盘,国内) 的全部观测
    allobs = {}
    for fc, dcs in MAP.items():
        if fc not in cache:
            continue
        fdate = {d: (cache[fc][d][1] / cache[fc][d][0] - 1.0)
                 for d in cache[fc] if cache[fc][d][0]}
        fdays = sorted(fdate)
        for dc in dcs:
            if dc not in dom or not dom[dc]:
                continue
            ser = dom[dc]
            dds = sorted(ser)
            rows = []
            for i in range(1, len(dds)):
                d = dds[i]
                pf = [x for x in fdays if x < d]
                if not pf:
                    continue
                fr = fdate[pf[-1]]
                if abs(fr) > 0.12:
                    continue
                seg = ser[d]["c"] / ser[d]["o"] - 1.0 if ser[d]["o"] else None
                if seg is None or abs(seg) > 0.12:
                    continue
                # ⭐ σ 归一跳空 z（⚠ 与主策略同源）
                w = []
                for k in range(max(1, i - 20), i):
                    dd0, dd1 = dds[k - 1], dds[k]
                    if ser[dd0]["c"] and ser[dd1]["c"]:
                        w.append(ser[dd1]["c"] / ser[dd0]["c"] - 1.0)
                zgap = None
                if len(w) >= 15 and ser[d]["o"] and ser[d]["pc"]:
                    mu = sum(w) / len(w)
                    sd = math.sqrt(sum((x - mu) ** 2 for x in w) / (len(w) - 1))
                    if sd:
                        zgap = (ser[d]["o"] / ser[d]["pc"] - 1.0) / sd
                rows.append((d, fr, seg, zgap))
            if len(rows) >= 200:
                allobs[(fc, dc)] = rows
    print("  ⭐ 配对数 = **%d**" % len(allobs))
    print()
    # ══ 1 时间 OOS
    print("  ── ① ⭐ 时间 OOS（⚠ 前 60% / 后 40%）──")
    print("     %-10s %8s %12s %8s | %8s %12s %8s | %8s %8s"
          % ("配对", "训练n", "训练净", "训练t", "OOSn", "OOS净", "OOS t", "近3年n", "近3年t"))
    print("     " + "-" * 92)
    summary = []
    for (fc, dc), rows in sorted(allobs.items()):
        rs = sorted(rows, key=lambda x: x[0])
        cut = int(0.6 * len(rs))
        tr = [(1.0 if fr > 0 else -1.0) * seg - COST for d, fr, seg, z in rs[:cut]]
        oo = [(1.0 if fr > 0 else -1.0) * seg - COST for d, fr, seg, z in rs[cut:]]
        re = [(1.0 if fr > 0 else -1.0) * seg - COST for d, fr, seg, z in rs if d[:4] >= "2024"]
        m1, t1, n1 = st(tr)
        m2, t2, n2 = st(oo)
        m3, t3, n3 = st(re)
        flag = "⭐⭐" if (t1 > 2.5 and t2 > 2.5 and t3 > 2.5) else ("⚠" if t2 > 1.5 else "⛔")
        print("     %-10s %8d %+11.4f%% %+7.2f | %8d %+11.4f%% %+7.2f | %8d %+7.2f %s"
              % ("%s→%s" % (fc, dc), n1, m1 * 100, t1, n2, m2 * 100, t2, n3, t3, flag))
        summary.append((fc, dc, n1, t1, t2, t3, m3))
    print()
    # ══ 2 与跳空信号的相关性（⚠ 决定能否叠加）
    print("  ── ② 与 sigma 归一跳空反转的相关性（决定能否叠加）──")
    for (fc, dc), rows in sorted(allobs.items()):
        pairs = [(fr, z) for d, fr, seg, z in rows if z is not None and abs(z) > 2.5]
        if len(pairs) < 30:
            continue
        fs = [1.0 if a > 0 else -1.0 for a, _ in pairs]
        zs = [-1.0 if b > 0 else 1.0 for _, b in pairs]
        same = sum(1 for x, y in zip(fs, zs) if x == y) / len(pairs)
        print("     ⭐ %-10s 两者|z|>2.5 时 n=%-5d ⭐ **同向比例 = %.1f%%**（⚠ 50%% = 独立）"
              % ("%s→%s" % (fc, dc), len(pairs), same * 100))
    print()
    # ══ 3 只做便宜品种
    print("  ── ③ ⭐ 只用【便宜品种】（⚠ 一手名义小 ⇒ 可实盘）──")
    print("     %-10s %8s %12s %8s" % ("配对", "数量", "净收益", "t"))
    print("     " + "-" * 44)
    for (fc, dc), rows in sorted(allobs.items()):
        if dc not in CHEAP:
            continue
        ys = [(1.0 if fr > 0 else -1.0) * seg - COST for d, fr, seg, z in rows]
        mu, t, n = st(ys)
        print("     %-10s %8d %+11.4f%% %+7.2f %s"
              % ("%s→%s" % (fc, dc), n, mu * 100, t, "⭐⭐" if t > 2.5 else ""))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    ok = [s for s in summary if s[3] > 2.5 and s[4] > 2.5]
    print("     ⭐ **训练与 OOS 同时显著**的配对 = **%d / %d**" % (len(ok), len(summary)))
    for fc, dc, n1, t1, t2, t3, m3 in ok:
        cost_tag = "⭐ 便宜" if dc in CHEAP else "⚠ 名义大"
        print("        ⭐ %s→%s：训练 t=%+.1f · OOS t=%+.1f · 近3年 t=%+.1f %s"
              % (fc, dc, t1, t2, t3, cost_tag))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **外盘'前一交易日'是近似**（⚠ 未精算假日）")
    print("     ② ⚠ **`sc`/`cu`/`ag` 一手名义太大** ⇒ ⚠️ 可能不可用")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
