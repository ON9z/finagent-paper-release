# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 层3 提纯（⚠️ 用【交割月过滤】+【成本优先选品种】）。

## ⚠️ 为什么要提纯（⚠️ 层3 是唯一实盘因子）
| # | 我发现的 | ⭐ 能否用来提纯层3 |
|---|---|---|
| **1** | ⭐ **交割月收益更差**（−0.1039% vs −0.0590% · 差 −0.0449%）| ⭐ **剔交割月** |
| **2** | ⭐ **品种成本差 10 倍**（`bc` 0.2bps vs `FG` 5.2bps）| ⭐ **只选低成本品种** |
| **3** | ⭐ **高流动层最强**（IR 2.30）| ⭐ 保持 |
⇒ ⭐ 三个一起测 ⇒ ⭐ **看能否把层3 从 5.8 提升到 >10 的效应/成本比** ✓
"""
from __future__ import annotations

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
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
VJ = ROOT / "logs" / "fuyao_varieties.json"
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}
FIN = {"IC", "IF", "IH", "IM", "T", "TF", "TS", "TL"}
FR_T = 0.01
LEV = 0.25


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 层3 提纯（交割月 + 成本优先）")
    print("═" * 110)
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("transaction_fee_rate"),
                        x.get("contract_multiplier") or 10,
                        x.get("tick_size") or 1)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    px, vol = {}, {}
    for s in syms:
        px[s] = list(mc.execute(
            "SELECT trade_date, open, high, low, close, volume, close_oi "
            "FROM futures_daily WHERE symbol=? ORDER BY trade_date", (s,)))
        v = [r[5] for r in px[s][-250:] if r[5]]
        vol[s] = sum(v) / len(v) if v else 0.0
    mc.close()
    keep = [s for s in syms if s not in DEAD and s.upper() not in FIN
            and vol.get(s, 0) >= 50000]
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)
    print("  ⭐ 品种 %d" % len(keep))

    def cost_of(s, p):
        fee = spec.get(s.lower(), (None, 10, 1))[0]
        tick = spec.get(s.lower(), (0, 10, 1))[2]
        return (2 * (fee if fee else 1.0) + 2 * (tick / p * 10000)) / 10000.0

    # ⭐ 建观测（⚠️ 带 月份 + 成本）
    obs = []
    for s in keep:
        rows = [r for r in px[s] if r[1] and r[2] and r[3] and r[4]]
        for i in range(1, len(rows)):
            d, o, h, l, c = rows[i][:5]
            prev = rows[i - 1]
            cand = [x for x in cds if x < d]
            if not cand:
                continue
            fr = cl[cand[-1]]
            if abs(fr) < FR_T:
                continue
            if prev[6] and rows[i][6] and abs(rows[i][6] - prev[6]) / prev[6] > 0.20:
                continue
            if prev[4] and abs(o / prev[4] - 1.0) > 0.04:
                continue
            rng = h - l
            if rng > 0 and ((o - l) / rng < 0.02 or (h - o) / rng < 0.02):
                continue
            seg = c / o - 1.0
            if abs(seg) > 0.15:
                continue
            mo = int(d[5:7])
            obs.append((d, s, (1.0 if fr > 0 else -1.0) * seg, cost_of(s, c),
                        mo in (1, 5, 9, 10), vol.get(s, 0)))
    print("  ⭐ 观测 = %d" % len(obs))
    print()
    # ══ ① 四个变体
    print("  ── ① ⭐⭐ 四个变体（⚠ 逐品种成本 · 日序列）──")
    print("     %-30s %8s %14s %9s %12s %10s"
          % ("变体", "日数", "日均", "t", "年化(0.25x)", "效应/成本"))
    print("     " + "-" * 90)
    variants = [
        ("⭐ 基准（全部品种）", lambda x: True),
        ("⭐ 剔交割月（1/5/9/10）", lambda x: not x[4]),
        ("⭐ 剔交割月 + 成本 <3bps", lambda x: (not x[4]) and x[3] < 0.0003),
        ("⭐ 剔交割月 + 成本 <2bps", lambda x: (not x[4]) and x[3] < 0.0002),
        ("⚠️ 只剔成本 <3bps（⚠ 不剔交割月）", lambda x: x[3] < 0.0003),
    ]
    for nm, f in variants:
        sub = [x for x in obs if f(x)]
        if len(sub) < 500:
            print("     %-30s ⚠️ 样本不足" % nm)
            continue
        byd = collections.defaultdict(list)
        for d, s, y, c, near, v in sub:
            byd[d].append(y)
        ser = [sum(byd[d]) / len(byd[d]) for d in sorted(byd)]
        m, t, n = tstat(ser)
        mgross = sum(x[2] for x in sub) / len(sub)
        mc_avg = sum(x[3] for x in sub) / len(sub)
        ratio = mgross / mc_avg if mc_avg else 0
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     %-30s %8d %+13.5f%% %+8.2f %+11.1f%% %9.1f %s"
              % (nm, n, m * LEV * 100, t, m * LEV * 244 * 100, ratio, vd))
    print()
    # ══ ② 逐品种（⚠️ 剔交割月后）
    print("  ── ② ⭐ 逐品种（⚠ 剔交割月 · n≥200）──")
    byv = collections.defaultdict(list)
    for d, s, y, c, near, v in obs:
        if not near:
            byv[s].append(y - c)
    rws = [(v, *tstat([x for x in byv[v]])) for v in byv if len(byv[v]) >= 200]
    rws.sort(key=lambda r: -r[2])
    pos = sum(1 for _, m, _, _ in rws if m > 0)
    print("     ⭐ 品种 %d · ⭐ **正 %d（%.0f%%）**" % (len(rws), pos,
          100.0 * pos / len(rws) if rws else 0))
    print("     ⭐ 最好 6：%s" % " ".join("%s(%+.3f%%,t=%+.1f)" % (r[0], r[1] * 100, r[2])
                                        for r in rws[:6]))
    print("     ⛔ 最差 4：%s" % " ".join("%s(%+.3f%%,t=%+.1f)" % (r[0], r[1] * 100, r[2])
                                        for r in rws[-4:]))
    print()
    # ══ ③ 逐年（⚠️ 剔交割月）
    print("  ── ③ ⭐ 逐年（⚠ 剔交割月）──")
    byy = collections.defaultdict(list)
    for d, s, y, c, near, v in obs:
        if not near:
            byy[d[:4]].append(y - c)
    posy = 0
    for y in sorted(byy):
        m, t, n = tstat(byy[y])
        if m > 0:
            posy += 1
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "")
        print("     ⭐ %s n=%-5d 净 %+.4f%% · t=%+.2f %s" % (y, n, m * 100, t, vd))
    print("     ⭐ 逐年正：**%d / %d**" % (posy, len(byy)))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【剔交割月】提升 t 或效应/成本 ⇒ ⭐ **采纳**")
    print("     ⭐ 若【剔低成本】提升 ⇒ ⭐ **层3 选品种改为成本优先**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **交割月判定用【公历月 ∈ 1/5/9/10】**（⚠️ 粗代理）")
    print("     ② ⚠ **成本用【已确证费率 + 1tick】**（⚠️ 未含冲击）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
