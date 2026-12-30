# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 层3【专一化】：能源系组合（⚠️ 机制驱动的集中）。

## ⚠️ 依据（⚠️ 上一轮发现）
```
⭐ `lu` +1.018%（t=+11.5）· `sc` +0.978%（t=+13.7）· `fu` +0.549%（t=+8.9）· `bu` +0.408%（t=+7.3）
⭐ 而基准只 +0.031% ⇒ ⭐ **能源系强约 30 倍**
⭐ 机制：⭐ **CL 是原油 ⇒ 对能源系的信息量最大** ⇒ ⭐ **这是机制驱动的专一化** ✓
```
## ⚠️ 本器做
| # | 内容 |
|---|---|
| **1** | ⭐ **能源系 vs 全品种 vs 非能源** 对照 |
| **2** | ⭐ **交割月过滤** 在能源系上的效果 |
| **3** | ⭐ **逐年 + 逐品种 + 留一法**（⚠️ 能源系只 4~8 个品种 ⇒ ⚠️ 留一法极关键）|
| **4** | ⭐ **置换检验** |
| **5** | ⭐ **专一化 vs 分散** 的风险对比（⚠️ 回撤/IR）|
"""
from __future__ import annotations

import collections
import json
import math
import pathlib
import random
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
FR_T = 0.01
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}
FIN = {"IC", "IF", "IH", "IM", "T", "TF", "TS", "TL"}
# ⭐ 能源系（⚠️ 由机制定义：⭐ 与原油直接相关）
ENERGY = ["sc", "lu", "fu", "bu", "pg", "eb", "l", "pp", "v", "eg", "TA", "PF", "MA", "UR"]
# ⭐ 核心能源（⚠️ 上一轮 t 最高的 4 个）
CORE = ["sc", "lu", "fu", "bu"]


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 层3 专一化：能源系组合")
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
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)
    allkeep = [s for s in syms if s not in DEAD and s.upper() not in FIN
               and vol.get(s, 0) >= 50000]

    def cost_of(s, p):
        fee = spec.get(s.lower(), (None, 10, 1))[0]
        tick = spec.get(s.lower(), (0, 10, 1))[2]
        return (2 * (fee if fee else 1.0) + 2 * (tick / p * 10000)) / 10000.0

    def series(univ, no_near=False):
        """⭐ 返回 (日序列, 每笔列表)"""
        byd = collections.defaultdict(list)
        per = []
        for s in univ:
            rows = [r for r in px[s] if r[1] and r[2] and r[3] and r[4]]
            for i in range(1, len(rows)):
                d, o, h, l, c = rows[i][:5]
                prev = rows[i - 1]
                if no_near and int(d[5:7]) in (1, 5, 9, 10):
                    continue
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
                y = (1.0 if fr > 0 else -1.0) * seg - cost_of(s, c)
                byd[d].append(y)
                per.append((d, s, y))
        ser = [sum(byd[d]) / len(byd[d]) for d in sorted(byd)]
        return ser, per

    # ══ ① 四组对照
    print("  ── ① ⭐⭐ 四组对照（⚠ 日序列 · 0.25x）──")
    print("     %-28s %8s %8s %14s %9s %12s %10s %10s"
          % ("组合", "品种", "日数", "日均", "t", "年化", "IR", "最大回撤"))
    print("     " + "-" * 96)
    groups = [("⭐ 核心能源（sc/lu/fu/bu）", CORE, False),
              ("⭐ 能源系全（14 个）", ENERGY, False),
              ("⭐ 能源系全 + 剔交割月", ENERGY, True),
              ("⭐ 核心能源 + 剔交割月", CORE, True),
              ("⚠️ 全品种（58 个）", allkeep, False),
              ("⚠️ 全品种 + 剔交割月", allkeep, True)]
    results = {}
    for nm, univ, no_near in groups:
        u = [s for s in univ if s in px and vol.get(s, 0) >= 50000]
        if len(u) < 2:
            continue
        ser, per = series(u, no_near)
        if len(ser) < 50:
            continue
        m, t, n = tstat(ser)
        ann = m * 0.25 * 244
        sd = math.sqrt(sum((x - m) ** 2 for x in ser) / (len(ser) - 1)) if len(ser) > 1 else 0
        ir = (m / sd * math.sqrt(244)) if sd else 0
        # ⭐ 最大回撤
        eq, peak, mdd = 1.0, 1.0, 0.0
        for x in ser:
            eq *= (1 + x * 0.25)
            peak = max(peak, eq)
            mdd = min(mdd, eq / peak - 1.0)
        results[nm] = (ser, per, m, t, ir, mdd)
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     %-28s %8d %8d %+13.5f%% %+8.2f %+11.1f%% %+9.2f %+9.2f%% %s"
              % (nm, len(u), n, m * 0.25 * 100, t, ann * 100, ir, mdd * 100, vd))
    print()
    # ══ ② 逐年（⚠️ 能源系）
    print("  ── ② ⭐ 逐年（⚠ 核心能源 + 剔交割月）──")
    nm = "⭐ 核心能源 + 剔交割月"
    if nm in results:
        ser, per, _, _, _, _ = results[nm]
        byy = collections.defaultdict(list)
        for d, s, y in per:
            byy[d[:4]].append(y)
        posy = 0
        for y in sorted(byy):
            m, t, n = tstat(byy[y])
            if m > 0:
                posy += 1
            vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "")
            print("     ⭐ %s n=%-5d 每笔 %+.4f%% · t=%+.2f %s" % (y, n, m * 100, t, vd))
        print("     ⭐ 逐年正：**%d / %d**" % (posy, len(byy)))
    print()
    # ══ ③ 留一法（⚠️ 能源系只 4 个 ⇒ 关键）
    print("  ── ③ ⭐⭐ 留一法（⚠ 核心能源只 4 个品种 ⇒ 剔一即剔 25%）──")
    for nm2, univ, nn in (("核心能源", CORE, False), ("核心能源+剔交割月", CORE, True)):
        u = [s for s in univ if s in px]
        base_m, base_t, _ = tstat(series(u, nn)[0])
        print("     ⭐ %s 基准：t=%+.2f" % (nm2, base_t))
        for drop in u:
            u2 = [s for s in u if s != drop]
            ser2, _ = series(u2, nn)
            m2, t2, n2 = tstat(ser2)
            print("        ⭐ 剔 %-4s ⇒ t=**%+.2f**（⚠️ 变化 %+.2f）" % (drop, t2, t2 - base_t))
    print()
    # ══ ④ 置换检验
    print("  ── ④ ⭐⭐ 置换检验（⚠ 打乱 CL 信号 · 200 次 · 核心能源）──")
    u = [s for s in CORE if s in px]
    real_ser, real_per = series(u, False)
    real_t = tstat(real_ser)[1]
    sg = [cl[c] for c in cds]
    rng = random.Random(20261009)
    null = []
    for _ in range(200):
        rng.shuffle(sg)
        cl2 = {cds[i]: sg[i] for i in range(len(cds))}
        byd = collections.defaultdict(list)
        for s in u:
            rows = [r for r in px[s] if r[1] and r[2] and r[3] and r[4]]
            for i in range(1, len(rows)):
                d, o, h, l, c = rows[i][:5]
                prev = rows[i - 1]
                cand = [x for x in cds if x < d]
                if not cand:
                    continue
                fr = cl2[cand[-1]]
                if abs(fr) < FR_T:
                    continue
                if prev[6] and rows[i][6] and abs(rows[i][6] - prev[6]) / prev[6] > 0.20:
                    continue
                if prev[4] and abs(o / prev[4] - 1.0) > 0.04:
                    continue
                rng2 = h - l
                if rng2 > 0 and ((o - l) / rng2 < 0.02 or (h - o) / rng2 < 0.02):
                    continue
                seg = c / o - 1.0
                if abs(seg) > 0.15:
                    continue
                byd[d].append((1.0 if fr > 0 else -1.0) * seg - cost_of(s, c))
        ser2 = [sum(byd[d]) / len(byd[d]) for d in sorted(byd)]
        null.append(tstat(ser2)[1])
    null.sort()
    ge = sum(1 for x in null if x >= real_t)
    print("     ⭐ 真实 t = **%+.2f** · 置换 t 范围 %+.2f~%+.2f（中位 %+.2f）"
          % (real_t, null[0], null[-1], null[len(null) // 2]))
    print("     ⭐ **p = %.4f**（%d/200）⇒ %s"
          % ((ge + 1) / 201, ge, "⭐⭐ **过**" if ge <= 2 else "⛔ **不过**"))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【核心能源的 t 与 IR 明显高于全品种】且【留一法不跨 0】且【置换过】")
    print("        ⇒ ⭐ **专一化成立** ⇒ ⭐ 层3 只用能源系")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **能源系只 4~14 个品种** ⇒ ⚠️ **集中度风险高**")
    print("     ② ⚠ **未含保证金约束**（⚠️ sc 一手名义 711,000）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
