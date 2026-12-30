# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 能源系的三个终检（⚠️ LLM 剩下的批评）。

## ⚠️ 三个检验（⚠️ 上轮 LLM 指出）
| # | 检验 | ⭐ 目的 |
|---|---|---|
| **1** | ⭐⭐ **品种宇宙置换** | ⚠️ 从 58 个随机抽 4 个 ⇒ ⭐ **看能源系的 t 在分布中的分位** |
| **2** | ⭐ **预注册式检验** | ⭐ 用 2016~19 选品种 ⇒ ⭐ **2020+ 纯 OOS 验证** |
| **3** | ⭐ **块自助法（block bootstrap）** | ⭐ 保留序列相关算 t 分布 |
⇒ ⭐ **三个都做** ✓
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
CORE = ["sc", "lu", "fu", "bu"]


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 能源系的三个终检")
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
        px[s] = {r[0]: (r[1], r[2]) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,))}
        v = [x[0] for x in mc.execute(
            "SELECT volume FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date DESC LIMIT 250", (s,)) if x[0]]
        vol[s] = sum(v) / len(v) if v else 0.0
    mc.close()
    keep = [s for s in syms if s not in DEAD and s.upper() not in FIN
            and vol.get(s, 0) >= 50000 and len(px[s]) > 500]
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)
    print("  ⭐ 候选品种 = %d" % len(keep))

    def cost_of(s, p):
        fee = spec.get(s.lower(), (None, 10, 1))[0]
        tick = spec.get(s.lower(), (0, 10, 1))[2]
        return (2 * (fee if fee else 1.0) + 2 * (tick / p * 10000)) / 10000.0

    # ⭐ 预计算：⭐ 每品种每日的信号-收益对（⚠️ 避免重复计算）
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

    def series(univ):
        byd = collections.defaultdict(list)
        for s in univ:
            for d, y in PRE.get(s, []):
                byd[d].append(y)
        return [sum(byd[d]) / len(byd[d]) for d in sorted(byd)]

    # ══ ① 品种宇宙置换
    print("  ── ① ⭐⭐ 品种宇宙置换（⚠ 从 %d 个随机抽 4 个 · 2000 次）──" % len(keep))
    real = tstat(series(CORE))[1]
    print("     ⭐ 能源系（sc/lu/fu/bu）真实 t = **%+.2f**" % real)
    rng = random.Random(20261009)
    null = []
    for _ in range(2000):
        u = rng.sample(keep, 4)
        ser = series(u)
        null.append(tstat(ser)[1])
    null.sort()
    ge = sum(1 for x in null if x >= real)
    pct = 100.0 * (1 - ge / len(null))
    print("     ⭐ 随机 4 品种的 t 分布：最小 %+.2f · 中位 **%+.2f** · 95%% %+.2f · 最大 **%+.2f**"
          % (null[0], null[len(null) // 2], null[int(0.95 * len(null))], null[-1]))
    print("     ⭐ 能源系 t 的分位 = **%.1f%%** · ⭐ **p = %.4f**（%d/2000 ≥ 真实）"
          % (pct, (ge + 1) / 2001, ge))
    print("     ⇒ %s" % ("⭐⭐ **过（能源系显著优于随机）**" if ge <= 20 else
                        ("⚠ 边缘" if ge <= 100 else "⛔ **不过（随机也能达到）**")))
    print()
    # ══ ② 预注册式检验
    print("  ── ② ⭐ 预注册式检验（⚠ 用 2016~2019 选品种 ⇒ 2020+ 纯 OOS）──")
    # ⭐ 在 2016~2019 上选【t 最高的 4 个】
    tr_end = "2019-12-31"
    scores = {}
    for s in keep:
        ys = [y for d, y in PRE[s] if d <= tr_end]
        if len(ys) < 100:
            continue
        scores[s] = tstat(ys)[1]
    rk = sorted(scores.items(), key=lambda x: -x[1])
    pick4 = [s for s, _ in rk[:4]]
    print("     ⭐ 2016~2019 选出的前 4 = **%s**（⚠️ 而能源系是 %s）"
          % (" ".join(pick4), " ".join(CORE)))
    for lab, u in (("⭐ 预注册选品（%s）" % " ".join(pick4), pick4),
                   ("⭐ 能源系（sc/lu/fu/bu）", CORE)):
        sub = [y for s in u for d, y in PRE.get(s, []) if d > tr_end]
        if len(sub) < 100:
            print("     %-30s ⚠️ OOS 样本不足" % lab)
            continue
        m, t, n = tstat(sub)
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     %-30s OOS n=%-5d 每笔 %+.4f%% · t=**%+.2f** %s" % (lab, n, m * 100, t, vd))
    print()
    # ══ ③ 块自助法
    print("  ── ③ ⭐ 块自助法（block bootstrap · ⭐ 保留序列相关）──")
    ser = series(CORE)
    real_t = tstat(ser)[1]
    n = len(ser)
    for blk in (5, 10, 20, 40):
        null2 = []
        nb = n // blk
        for _ in range(500):
            s2 = []
            for _ in range(nb):
                st = rng.randrange(0, n - blk)
                s2.extend(ser[st:st + blk])
            null2.append(tstat(s2)[1])
        null2.sort()
        ge2 = sum(1 for x in null2 if x >= real_t)
        print("     ⭐ 块长 %-3d：t 分布 %+.2f~%+.2f（中位 %+.2f）· ⭐ **p=%.4f**（%d/500）"
              % (blk, null2[0], null2[-1], null2[len(null2) // 2], (ge2 + 1) / 501, ge2))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【品种宇宙置换过】⇒ ⭐ **不是随机选品的结果**")
    print("     ⭐ 若【预注册选品的 OOS 也强】⇒ ⭐ **可复制**")
    print("     ⭐ 若【块自助法 p 小】⇒ ⭐ **不是序列自相关的假象**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **品种宇宙置换保持 4 个品种**（⚠️ 与能源系同数）")
    print("     ② ⚠ **预注册用 2016~2019**（⚠️ 该段 lu/sc 未上市 ⇒ 选品受限）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
