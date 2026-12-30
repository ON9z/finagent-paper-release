# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ lu+fu 两品种方案的【全尺子验证】（⚠️ 极少品种 ⇒ 过拟合风险高）。

## ⚠️ 为什么（⚠️ 自查）
```
⭐ `lu`+`fu`（2 品种）年化 **41.7%** ⇒ ⚠️ 但：
   ① ⚠️ **品种越少 ⇒ 选择偏差越大**（⚠️ 从 57 个里挑 2 个）
   ② ⚠️ `lu` 2020-06 才上市 ⇒ ⚠️ **样本只有 2020+**（⚠️ 约 6 年）
   ③ ⚠️ 两品种可能只是【恰好同期相关】
⇒ ⭐ **必须过【全尺子】** ✓
```
## ⚠️ 六把尺子
| # | 尺子 |
|---|---|
| **1** | ⭐ **样本期**（⚠️ lu 只 2020+）|
| **2** | ⭐ **品种宇宙置换**（⚠️ 随机抽 2 个 ⇒ 关键）|
| **3** | ⭐ **逐年** |
| **4** | ⭐ **留一法**（⚠️ 只 2 个 ⇒ 剔 1 就剩 1）|
| **5** | ⭐ **置换检验**（打乱 CL）|
| **6** | ⭐ **预注册**（⚠️ 用 2020~22 选 ⇒ 2023+ 验证）|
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


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ lu+fu 两品种方案的全尺子验证")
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
    px, vol, firstd = {}, {}, {}
    for s in syms:
        px[s] = {r[0]: (r[1], r[2]) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,))}
        v = [x[0] for x in mc.execute(
            "SELECT volume FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date DESC LIMIT 250", (s,)) if x[0]]
        vol[s] = sum(v) / len(v) if v else 0.0
        firstd[s] = min(px[s]) if px[s] else "9999"
    mc.close()
    keep = [s for s in syms if s not in DEAD and s.upper() not in FIN
            and vol.get(s, 0) >= 50000 and len(px[s]) > 600]
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)

    def cost_of(s, p):
        fee = spec.get(s.lower(), (None, 10, 1))[0]
        tick = spec.get(s.lower(), (0, 10, 1))[2]
        return (2 * (fee if fee else 1.0) + 2 * (tick / p * 10000)) / 10000.0

    # ⭐ 预计算（⚠️ 提高速度）
    PRE = {}
    for s in keep:
        rows = sorted(px[s])
        lst = []
        for i in range(1, len(rows)):
            d = rows[i]
            o, c = px[s][d]
            if not o or not c:
                continue
            cand = [x for x in cds if x < d]
            if not cand:
                continue
            fr = cl[cand[-1]]
            if abs(fr) < FR_T:
                continue
            po, pc = px[s][rows[i - 1]]
            if pc and abs(o / pc - 1.0) > 0.04:
                continue
            seg = c / o - 1.0
            if abs(seg) > 0.15:
                continue
            lst.append((d, (1.0 if fr > 0 else -1.0) * seg - cost_of(s, c)))
        PRE[s] = lst

    def series(u):
        byd = collections.defaultdict(list)
        for s in u:
            for d, y in PRE.get(s, []):
                byd[d].append(y)
        return [sum(byd[d]) / len(byd[d]) for d in sorted(byd)]

    # ══ 1 ⭐ 样本期
    print("  ── ① ⭐ 样本期检查（⚠ lu 上市晚）──")
    for s in ("lu", "fu", "sc", "bu"):
        print("     ⭐ %-5s 起于 **%s** · 观测 %d" % (s, firstd.get(s, "?"), len(PRE.get(s, []))))
    print("     ⚠️ ⇒ ⭐ **`lu` 只从 2020-06 起** ⇒ ⚠️ **`lu`+`fu` 的组合样本 = 2020-06 后**")
    print()
    # ══ 2 ⭐ 品种宇宙置换（⚠️ 抽 2 个）
    print("  ── ② ⭐⭐ 品种宇宙置换（⚠ 从 %d 个随机抽 2 个 · 3000 次）──" % len(keep))
    real = tstat(series(["lu", "fu"]))[1]
    print("     ⭐ lu+fu 真实 t = **%+.2f**" % real)
    rng = random.Random(20261009)
    null = []
    for _ in range(3000):
        u = rng.sample(keep, 2)
        null.append(tstat(series(u))[1])
    null.sort()
    ge = sum(1 for x in null if x >= real)
    print("     ⭐ 随机 2 品种：中位 **%+.2f** · 95%% **%+.2f** · 最大 **%+.2f**"
          % (null[len(null) // 2], null[int(0.95 * len(null))], null[-1]))
    print("     ⭐ lu+fu 分位 = **%.1f%%** · ⭐ **p = %.4f**（%d/3000）"
          % (100.0 * (1 - ge / len(null)), (ge + 1) / 3001, ge))
    print("     ⇒ %s" % ("⭐⭐ **过**" if ge <= 30 else
                        ("⚠ 边缘" if ge <= 150 else "⛔ **不过（随机也能达到）**")))
    print()
    # ══ 2b ⭐ 同期比较（⚠️ 关键：只比 2020-06 后）
    print("  ── ②b ⭐⭐ 同期比较（⚠ 只比 lu 上市后 · 消除样本期差异）──")
    cut = firstd.get("lu", "2020-06-22")
    PRE2 = {s: [(d, y) for d, y in PRE[s] if d >= cut] for s in keep}

    def series2(u):
        byd = collections.defaultdict(list)
        for s in u:
            for d, y in PRE2.get(s, []):
                byd[d].append(y)
        return [sum(byd[d]) / len(byd[d]) for d in sorted(byd)]
    real2 = tstat(series2(["lu", "fu"]))[1]
    print("     ⭐ lu+fu（2020-06 后）真实 t = **%+.2f**" % real2)
    null2 = []
    for _ in range(3000):
        u = rng.sample(keep, 2)
        null2.append(tstat(series2(u))[1])
    null2.sort()
    ge2 = sum(1 for x in null2 if x >= real2)
    print("     ⭐ 同期随机 2 品种：中位 **%+.2f** · 95%% **%+.2f** · 最大 **%+.2f**"
          % (null2[len(null2) // 2], null2[int(0.95 * len(null2))], null2[-1]))
    print("     ⭐ 分位 = **%.1f%%** · ⭐ **p = %.4f**（%d/3000）"
          % (100.0 * (1 - ge2 / len(null2)), (ge2 + 1) / 3001, ge2))
    print()
    # ══ 3 逐年
    print("  ── ③ ⭐ 逐年（⚠ lu+fu）──")
    per = [(d, y) for s in ("lu", "fu") for d, y in PRE.get(s, [])]
    byy = collections.defaultdict(list)
    for d, y in per:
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
    # ══ 4 留一法
    print("  ── ④ ⭐ 留一法（⚠ 只 2 品种 ⇒ 剔 1 剩 1）──")
    for drop in ("lu", "fu"):
        u = [s for s in ("lu", "fu") if s != drop]
        ser = series(u)
        m, t, n = tstat(ser)
        print("     ⭐ 只 `%s`：日数 %d · 日均 %+.5f%% · t=**%+.2f**" % (u[0], n, m * 100, t))
    print()
    # ══ 5 置换检验
    print("  ── ⑤ ⭐ 置换检验（⚠ 打乱 CL · 500 次 · lu+fu）──")
    real3 = tstat(series(["lu", "fu"]))[1]
    sg = [cl[c] for c in cds]
    null3 = []
    for _ in range(500):
        rng.shuffle(sg)
        cl2 = {cds[i]: sg[i] for i in range(len(cds))}
        byd = collections.defaultdict(list)
        for s in ("lu", "fu"):
            rows = sorted(px[s])
            for i in range(1, len(rows)):
                d = rows[i]
                o, c = px[s][d]
                if not o or not c:
                    continue
                cand = [x for x in cds if x < d]
                if not cand:
                    continue
                fr = cl2[cand[-1]]
                if abs(fr) < FR_T:
                    continue
                po, pc = px[s][rows[i - 1]]
                if pc and abs(o / pc - 1.0) > 0.04:
                    continue
                seg = c / o - 1.0
                if abs(seg) > 0.15:
                    continue
                byd[d].append((1.0 if fr > 0 else -1.0) * seg - cost_of(s, c))
        ser = [sum(byd[d]) / len(byd[d]) for d in sorted(byd)]
        null3.append(tstat(ser)[1])
    null3.sort()
    ge3 = sum(1 for x in null3 if x >= real3)
    print("     ⭐ 真实 t=**%+.2f** · 置换 t 范围 %+.2f~%+.2f（中位 %+.2f）"
          % (real3, null3[0], null3[-1], null3[len(null3) // 2]))
    print("     ⭐ **p = %.4f**（%d/500）⇒ %s"
          % ((ge3 + 1) / 501, ge3, "⭐⭐ **过**" if ge3 <= 5 else "⛔ **不过**"))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 关键看 ②b（⚠️ 同期比较）⇒ ⭐ 若 p 小 ⇒ ⭐ **不是样本期差异造成的**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **`lu` 只 2020-06 起** ⇒ ⚠️ 组合样本约 6 年")
    print("     ② ⚠ **2 品种 ⇒ 集中度极高**")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
