# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 污染排查：⭐ "假跳空"（主力切换）对结论的影响有多大？

## 为什么（⚠ 我刚抓到真问题）
⭐ 实测发现：⭐ **库的 `futures_daily` 是【主连】** ⇒ ⚠️ **主力切换日会出现【假跳空】**：
| 例 | 跳空 |
|---|---|
| `fb` 2019-12-02 | ⛔ **+1700%** |
| `bb` 2020-09-07 | ⛔ **+61.48%**（vol=2）|
| `ec` 2026-09-29 | ⛔ **+39.15%** |
| `ec` 2026-07-30 | ⛔ **−38.65%** |
| ⭐ **`fu` 今晚实时** | ⛔ **+17.659%**（open=5217 vs 库 close=4434）|
⇒ ⛔ **而我此前的过滤只有 `|跳空| > 10%`** ⇒ ⚠️ **8~10% 的假跳空【全部没被剔】** ⇒
⭐⭐ **而 σ 归一后，一个 5% 的跳空在低波动品种上就能触发 z>2.5** ⇒ ⛔ **污染严重** ✓

## ⚠ 本器做什么
```
⭐ ① 用【多档换月判据】重新过滤（⚠ 逐步加严）
     判据 A：|跳空| > 10%（⚠ 我此前的）
     判据 B：|跳空| > 6%
     判据 C：|跳空| > 6% 且【量比 < 80% 或 仓量降 > 10%】（⚠ 双条件）
     判据 D：|跳空| > 4% 且【量比 < 80% 或 仓量降 > 10%】
⭐ ② 每个判据下重跑信号 ⇒ ⭐ **看 t 与每笔收益如何变化**
```
⚠️ **判据：⭐ 若收益在严判据下【崩塌】⇒ ⭐ 之前的高 t 是【假跳空贡献的】** ✓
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
COST = 0.00020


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
    data = {}
    for s in syms:
        data[s] = list(conn.execute(
            "SELECT trade_date, open, close, volume, open_oi, close_oi "
            "FROM futures_daily WHERE symbol=? ORDER BY trade_date", (s,)))
    conn.close()
    print("⭐⭐⭐⭐⭐ 污染排查：假跳空（主力切换）对结论的影响")
    print("═" * 104)

    def build(rule: str, thr: float = 2.5):
        out = []
        for s, rows in data.items():
            recs, rets = [], []
            prev = None
            for d, o, c, v, oi, coi in rows:
                if c and prev:
                    recs.append((d, o, c, prev, v, coi))
                prev = c if c else prev
            for i in range(21, len(recs)):
                d, o, c, pc, v, coi = recs[i]
                if not o or not pc or not c:
                    continue
                gap = o / pc - 1.0
                # ⭐ 换月过滤（⚠ 多档）
                hv = [recs[k][4] for k in range(max(0, i - 20), i) if recs[k][4]]
                hm = (sum(hv) / len(hv)) if hv else None
                vr = (v / hm) if (hm and v) else None
                oip = [recs[k][5] for k in range(max(0, i - 5), i) if recs[k][5]]
                oiprev = recs[i - 1][5] if i >= 1 else None
                oidrop = None
                if oiprev and coi:
                    oidrop = 1.0 - coi / oiprev
                if rule == "A" and abs(gap) > 0.10:
                    continue
                if rule in ("B", "C", "D") and abs(gap) > 0.06:
                    continue
                if rule in ("C", "D"):
                    lowvol = (vr is not None and vr < 0.8)
                    oidown = (oidrop is not None and oidrop > 0.10)
                    if lowvol or oidown:
                        continue
                if rule == "D" and abs(gap) > 0.04:
                    lowvol = (vr is not None and vr < 0.8)
                    oidown = (oidrop is not None and oidrop > 0.10)
                    if lowvol or oidown:
                        continue
                w = [recs[k][2] / recs[k][3] - 1.0 for k in range(i - 20, i)]
                mu = sum(w) / len(w)
                sd = math.sqrt(sum((x - mu) ** 2 for x in w) / (len(w) - 1))
                if not sd:
                    continue
                z = gap / sd
                if abs(z) <= thr or abs(z) > 8:
                    continue
                out.append((d, s, (-1.0 if z > 0 else 1.0) * (c / o - 1.0) - COST, z))
        return out

    print("  ── ① ⭐ 多档换月判据（⚠ 阈 2.5）──")
    print("     %-12s %8s %12s %9s %10s %s"
          % ("判据", "数量", "净收益", "t", "胜率", "说明"))
    print("     " + "-" * 74)
    base = None
    for rule, desc in (("A", "⚠ 仅 |跳空|>10%（我此前的）"),
                       ("B", "|跳空|>6%"),
                       ("C", "|跳空|>6% + 量/仓双条件"),
                       ("D", "|跳空|>4% + 量/仓双条件")):
        o = build(rule)
        ys = [x[2] for x in o]
        mu, t, n = st(ys)
        win = sum(1 for y in ys if y > 0) / len(ys) if ys else 0
        print("     %-12s %8d %+11.4f%% %+8.2f %9.1f%% %s" % (rule, n, mu * 100, t, win * 100, desc))
        if base is None:
            base = (n, mu, t)
    print()
    # ⭐ ② 严判据下的分段与近期
    print("  ── ② ⭐ 判据 C 的分段（⚠ 最严）──")
    o = build("C")
    for nm, lo, hi in (("2016~2020", "2016", "2020"), ("2021~2023", "2021", "2023"),
                       ("⭐ 2024~2026", "2024", "2026")):
        ys = [x[2] for x in o if lo <= x[0][:4] <= hi]
        mu, t, n = st(ys)
        print("     ⭐ %-14s n=%-5d 净 %+.4f%% · t **%+.2f**" % (nm, n, mu * 100, t))
    print()
    # ⭐ ③ 判据 C 的逐品种
    print("  ── ③ ⭐ 判据 C 的逐品种（⚠ 看是否仍一致）──")
    bys = collections.defaultdict(list)
    for d, s, p, z in o:
        bys[s].append(p)
    rows = [(s, *st(v)) for s, v in bys.items() if len(v) >= 20]
    pos = sum(1 for _, m2, _, _ in rows if m2 > 0)
    print("     ⭐ 品种数 %d · ⭐ **正 %d（%.0f%%）** · |t|>2.5 的 %d 个"
          % (len(rows), pos, 100.0 * pos / len(rows) if rows else 0,
             sum(1 for r in rows if abs(r[2]) > 2.5)))
    print()
    # ⭐ ④ 判据 C 的置信区间
    ys = [x[2] for x in o]
    mu, t, n = st(ys)
    sd = math.sqrt(sum((y - mu) ** 2 for y in ys) / (n - 1))
    se = sd / math.sqrt(n)
    print("  ── ④ ⭐ 判据 C 的 95%% CI ──")
    print("     ⭐ n=%d · 均值 %+.4f%% · **95%% CI = [%+.4f%%, %+.4f%%]**"
          % (n, mu * 100, (mu - 1.96 * se) * 100, (mu + 1.96 * se) * 100))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    nA, muA, tA = base
    nC, muC, tC = st(ys)
    print("     ⭐ 我此前（判据 A）：n=%d · %+.4f%% · t=%+.2f" % (nA, muA * 100, tA))
    print("     ⭐ 严格（判据 C）：  n=%d · %+.4f%% · t=%+.2f" % (nC, muC * 100, tC))
    if abs(tC) > 2.5:
        print("     ⭐⭐ **严判据下仍显著 ⇒ 结论【稳健】** ⇒ ⭐ 我此前的过滤【够用】 ✓")
    else:
        print("     ⛔ **严判据下不再显著 ⇒ 我此前的高 t 【部分是假跳空贡献】** ⇒ ⭐ 必须修正结论 ✓")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **量/仓判据是我自定的**（⚠ 无官方换月日）")
    print("     ② ⚠ **主连本身无合约信息** ⇒ ⛔ 无法精确剔换月")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
