# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 止损的【评分最优解】（⚠️ 按大赛评分权重算）。

## ⚠️ 为什么（⚠️ 不能只看夏普）
```
⭐ 大赛评分：⭐ **收益 25% + 净值 30% + 回撤 20% + 利润 25%**（⚠️ 全是排名制）
⇒ ⚠️ **回撤占 20%** ⇒ ⚠️ 所以【回撤改善 38%】可能值得【年化降 27%】
⇒ ⭐ **必须按评分权重算，而不是看夏普** ✓
```
## ⚠️ 本器做
| # | 内容 |
|---|---|
| **1** | ⭐ **模拟评分**（⚠️ 用各方案的收益/回撤/净值代理）|
| **2** | ⭐ **OOS 检验**（⚠️ 前半选 ⇒ 后半验）|
| **3** | ⭐ **逐年稳健性**（⚠️ 止损是否年年有效）|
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
FRESH = ROOT / "logs" / "fresh_daily_cache.json"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
VJ = ROOT / "logs" / "fuyao_varieties.json"
FR_T = 0.01
LEV = 0.25
# ⭐ 评分权重（⚠️ 官方）
W = dict(ret=0.25, nav=0.30, dd=0.20, profit=0.25)


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 止损的评分最优解")
    print("═" * 110)
    fresh = json.loads(FRESH.read_text(encoding="utf-8")) if FRESH.exists() else {}
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("transaction_fee_rate"),
                        x.get("contract_multiplier") or 10,
                        x.get("tick_size") or 1)
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    PX = {}
    for s in ("lu", "fu"):
        d = {}
        for r in mc.execute("SELECT trade_date, open, high, low, close FROM futures_daily "
                            "WHERE symbol=?", (s,)):
            d[r[0]] = (r[1], r[2], r[3], r[4])
        if s in fresh:
            for dd, v in fresh[s].items():
                d[dd] = (v[0], v[1], v[2], v[3])
        PX[s] = d
    mc.close()

    def cost_of(s, p):
        fee = spec.get(s, (None, 10, 1))[0]
        tick = spec.get(s, (0, 10, 1))[2]
        return (2 * (fee if fee else 1.0) + 2 * (tick / p * 10000)) / 10000.0

    obs = []
    for s in ("lu", "fu"):
        rows = sorted(PX[s])
        for i in range(1, len(rows)):
            d = rows[i]
            o, h, l, c = PX[s][d]
            if not o or not c or not h or not l:
                continue
            cand = [x for x in cds if x < d]
            if not cand:
                continue
            fr = cl[cand[-1]]
            if abs(fr) < FR_T:
                continue
            po, ph, pl, pc = PX[s][rows[i - 1]]
            if pc and abs(o / pc - 1.0) > 0.04:
                continue
            seg = c / o - 1.0
            if abs(seg) > 0.15:
                continue
            sgn = 1.0 if fr > 0 else -1.0
            fav = (h / o - 1.0) if sgn > 0 else (1.0 - l / o)
            adv = (1.0 - l / o) if sgn > 0 else (h / o - 1.0)
            obs.append((d, s, sgn, seg, fav, adv, cost_of(s, c)))

    def evaluate(sl, lo=None, hi=None):
        byd = collections.defaultdict(list)
        per = []
        for d, s, sgn, seg, fav, adv, cst in obs:
            if d[:4] < "2018":
                continue
            if lo and d < lo:
                continue
            if hi and d > hi:
                continue
            gross = sgn * seg
            if sl is not None and adv >= sl:
                gross = -sl
            y = gross - cst
            byd[d].append(y)
            per.append(y)
        if len(per) < 50:
            return None
        ser = [sum(byd[d]) / len(byd[d]) for d in sorted(byd)]
        m, t, n = tstat(per)
        # ⭐ 权益曲线（0.25x）
        eq, peak, mdd, eqs = 1.0, 1.0, 0.0, []
        for x in ser:
            eq *= (1 + x * LEV)
            peak = max(peak, eq)
            mdd = min(mdd, eq / peak - 1.0)
            eqs.append(eq)
        return dict(m=m, t=t, n=n, ann=m * LEV * 244, mdd=mdd,
                    final=eq, ser=ser)

    # ══ ① 评分代理
    print("  ── ⭐⭐ 按【大赛评分权重】算综合分（⚠ 代理）──")
    print("     ⚠️ 代理公式：⭐ 年化×25% + 净值×30% + (1+回撤)×20% + 利润×25%")
    print("     （⚠️ 因真实评分是【排名制】⇒ 这里只看【相对优劣】）")
    print()
    print("     %-18s %10s %10s %11s %12s %10s"
          % ("规则", "年化", "净值", "回撤", "综合分(代理)", "t"))
    print("     " + "-" * 78)
    best = None
    for lab, sl in (("⭐ 无止损", None), ("⭐ 止损 −0.5%", 0.005),
                    ("⭐ 止损 −1.0%", 0.01), ("⭐ 止损 −1.5%", 0.015),
                    ("⭐ 止损 −2.0%", 0.02)):
        r = evaluate(sl)
        if not r:
            continue
        # ⭐ 代理分（⚠️ 量纲统一为"越大越好"）
        score = (r["ann"] * W["ret"] + (r["final"] - 1) * W["nav"]
                 + (1 + r["mdd"]) * W["dd"] + (r["final"] - 1) * W["profit"])
        print("     ⭐ %-16s %+9.1f%% %+9.3f %+10.2f%% %+11.4f %+9.2f"
              % (lab, r["ann"] * 100, r["final"], r["mdd"] * 100, score, r["t"]))
        if best is None or score > best[1]:
            best = (lab, score, r)
    print()
    print("     ⭐ **代理分最高 = %s**" % best[0])
    print()
    # ══ ② OOS
    print("  ── ⭐⭐ OOS 检验（⚠ 2018~2022 选 ⇒ 2023+ 验）──")
    tr = evaluate(None, hi="2022-12-31")
    tr1 = evaluate(0.01, hi="2022-12-31")
    print("     ⭐ 训练段（2018~2022）：无止损 回撤 %.2f%% · 止损1%% 回撤 %.2f%%"
          % (tr["mdd"] * 100, tr1["mdd"] * 100))
    te = evaluate(None, lo="2023-01-01")
    te1 = evaluate(0.01, lo="2023-01-01")
    for lab, r in (("⭐ 无止损（2023+）", te), ("⭐ 止损 −1.0%（2023+）", te1)):
        print("     ⭐ %-22s 年化 %+.1f%% · t=%+.2f · 回撤 %.2f%%"
              % (lab, r["ann"] * 100, r["t"], r["mdd"] * 100))
    print()
    # ══ ③ 逐年
    print("  ── ⭐ 逐年回撤对照 ──")
    print("     %-6s %14s %14s" % ("年", "无止损回撤", "止损1%回撤"))
    print("     " + "-" * 38)
    for y in range(2018, 2027):
        a = evaluate(None, lo="%d-01-01" % y, hi="%d-12-31" % y)
        b = evaluate(0.01, lo="%d-01-01" % y, hi="%d-12-31" % y)
        if not a or not b:
            continue
        mark = "⭐" if abs(b["mdd"]) < abs(a["mdd"]) else "⚠️"
        print("     ⭐ %-4d %+13.2f%% %+13.2f%% %s" % (y, a["mdd"] * 100, b["mdd"] * 100, mark))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【止损在 OOS 与逐年都改善回撤且代理分更高】⇒ ⭐ **采纳**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **代理分不是真实评分**（⚠️ 真实是排名制）")
    print("     ② ⚠ **用日线 high/low**（⚠️ 不知先后顺序）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
