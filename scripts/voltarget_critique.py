# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ vol target 的三个致命检验（⚠️ LLM 指出）。

## ⛔ LLM 的三个攻击（⚠️ 照实）
| # | ⛔ 攻击 | ⭐ 我的检验 |
|---|---|---|
| **1** | ⚠️ **用 vol target 改善【由波动率定义的指标】（单日回撤）⇒ 同义反复** | ⭐ **改看【累计回撤】与 Calmar** |
| **2** | ⚠️ **单次 OOS 切分 = 1 个观测** | ⭐ **walk-forward（逐年滚动）** |
| **3** | ⚠️ **随机杠杆对照**（⚠️ 同分布但打乱时序）| ⭐ **关键检验** |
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
FRESH = ROOT / "logs" / "fresh_daily_cache.json"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
VJ = ROOT / "logs" / "fuyao_varieties.json"
FR_T = 0.01
LEV = 0.25
CLIP = (0.5, 2.0)


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ vol target 的三个致命检验")
    print("═" * 110)
    fresh = json.loads(FRESH.read_text(encoding="utf-8")) if FRESH.exists() else {}
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("transaction_fee_rate"),
                        x.get("contract_multiplier") or 10,
                        x.get("tick_size") or 1)
    c = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    cds = sorted(c["CL"])
    for i in range(1, len(cds)):
        p, cc = c["CL"][cds[i - 1]][1], c["CL"][cds[i]][1]
        if p:
            cl[cds[i]] = cc / p - 1.0
    cds2 = sorted(cl)
    vol = {}
    for i in range(20, len(cds2)):
        rs = [cl[cds2[k]] for k in range(i - 20, i)]
        m = sum(rs) / len(rs)
        vol[cds2[i]] = math.sqrt(sum((x - m) ** 2 for x in rs) / (len(rs) - 1))
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    PX = {}
    for s in ("lu", "fu"):
        d = {r[0]: (r[1], r[2]) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,))}
        if s in fresh:
            for dd, v in fresh[s].items():
                d[dd] = (v[0], v[3])
        PX[s] = d
    mc.close()

    def cost_of(s, p):
        fee = spec.get(s, (None, 10, 1))[0]
        return (2 * (fee if fee else 1.0) + 1.8) / 10000.0

    byd = collections.defaultdict(list)
    for s in ("lu", "fu"):
        rows = sorted(PX[s])
        for i in range(1, len(rows)):
            d = rows[i]
            o, cc = PX[s][d]
            if not o or not cc:
                continue
            cand = [x for x in cds2 if x < d]
            if not cand:
                continue
            cd = cand[-1]
            fr = cl[cd]
            if abs(fr) < FR_T:
                continue
            po, pc = PX[s][rows[i - 1]]
            if pc and abs(o / pc - 1.0) > 0.04:
                continue
            seg = cc / o - 1.0
            if abs(seg) > 0.15:
                continue
            byd[d].append((1.0 if fr > 0 else -1.0) * seg - cost_of(s, cc))
    days = [d for d in sorted(byd) if d[:4] >= "2018"]
    vols = [vol[[x for x in sorted(vol) if x < d][-1]] for d in days]
    med = sorted(v for v in vols if v > 0)[len([v for v in vols if v > 0]) // 2]
    print("  ⭐ 2018+ 信号日 = %d · 中位波动 = %.5f" % (len(days), med))
    print()

    def metrics(ser):
        m = sum(ser) / len(ser)
        n = len(ser)
        sd = math.sqrt(sum((x - m) ** 2 for x in ser) / (n - 1))
        ir = m / sd * math.sqrt(244) if sd else 0
        eq, peak, mdd, eqs = 1.0, 1.0, 0.0, []
        for x in ser:
            eq *= (1 + x)
            peak = max(peak, eq)
            mdd = min(mdd, eq / peak - 1.0)
            eqs.append(eq)
        # ⭐ 累计回撤（⚠️ 与单日区分）
        return dict(m=m, ir=ir, ann=m * 244, eq=eq, cumdd=mdd, t=tstat(ser)[1])

    # ══ ① 累计回撤 vs 单日回撤
    print("  ── ① ⛔ 攻击 1：⭐ 累计回撤（⛔ 不是单日）──")
    print("     ⚠️ LLM 说：⭐ 单日回撤由波动率定义 ⇒ 用 vol target 改善它是【同义反复】")
    print("     ⇒ ⭐ 所以看【累计回撤】与 Calmar")
    print()
    print("     %-26s %10s %12s %12s %10s %12s"
          % ("规则", "年化", "累计回撤", "Calmar", "IR", "单日回撤"))
    print("     " + "-" * 88)
    for lab, f in (("⭐ 固定 0.25x（基准）", lambda i: LEV),
                   ("⭐ vol target（我的）",
                    lambda i: LEV * min(CLIP[1], max(CLIP[0], med / vols[i])))):
        ser = [sum(byd[d]) / len(byd[d]) * f(i) for i, d in enumerate(days)]
        r = metrics(ser)
        # ⭐ 单日回撤（⚠️ 平台口径）
        daily_dd = min(ser)
        calmar = r["ann"] / abs(r["cumdd"]) if r["cumdd"] else 0
        print("     ⭐ %-24s %+9.1f%% %+11.2f%% %+11.2f %+9.2f %+11.2f%%"
              % (lab, r["ann"] * 100, r["cumdd"] * 100, calmar, r["ir"], daily_dd * 100))
    print()
    # ══ ② 随机杠杆对照（⚠️ 关键）
    print("  ── ② ⭐⭐ 攻击 3：⭐ 随机杠杆对照（⚠ 同分布但打乱时序）──")
    print("     ⚠️ 若【随机杠杆也提升】⇒ ⭐ 说明是【杠杆效应】⛔ 不是 vol targeting")
    true_f = [min(CLIP[1], max(CLIP[0], med / vols[i])) for i in range(len(days))]
    base = metrics([sum(byd[d]) / len(byd[d]) * LEV for d in days])
    vt = metrics([sum(byd[d]) / len(byd[d]) * LEV * true_f[i] for i, d in enumerate(days)])
    print("     ⭐ 基准：IR %.2f · 累计回撤 %.2f%%" % (base["ir"], base["cumdd"] * 100))
    print("     ⭐ vol target：IR **%.2f** · 累计回撤 **%.2f%%**" % (vt["ir"], vt["cumdd"] * 100))
    rng = random.Random(20261009)
    null_ir, null_dd = [], []
    for _ in range(300):
        sh = true_f[:]
        rng.shuffle(sh)
        ser = [sum(byd[d]) / len(byd[d]) * LEV * sh[i] for i, d in enumerate(days)]
        r = metrics(ser)
        null_ir.append(r["ir"])
        null_dd.append(r["cumdd"])
    null_ir.sort()
    null_dd.sort()
    ge = sum(1 for x in null_ir if x >= vt["ir"])
    print("     ⭐ 随机杠杆的 IR 分布：中位 **%.2f** · 95%% **%.2f** · 最大 **%.2f**"
          % (null_ir[len(null_ir) // 2], null_ir[int(0.95 * len(null_ir))], null_ir[-1]))
    print("     ⭐ **p = %.4f**（%d/300 ≥ 真实）⇒ %s"
          % ((ge + 1) / 301, ge,
             "⭐⭐ **过（vol target 优于随机杠杆）**" if ge <= 15 else
             "⛔ **不过（随机杠杆也能达到 ⇒ 是杠杆效应）**"))
    print()
    # ══ ③ walk-forward
    print("  ── ③ ⭐⭐ 攻击 2：⭐ walk-forward（⚠ 逐年滚动 · 中位用【历史】）──")
    print("     %-6s %14s %14s %10s %10s %s"
          % ("年", "基准 IR", "vt IR", "基准累计回撤", "vt 累计回撤", "vt 胜?"))
    print("     " + "-" * 74)
    win = tot = 0
    for y in range(2018, 2027):
        idx = [i for i, d in enumerate(days) if d[:4] == str(y)]
        if len(idx) < 25:
            continue
        # ⭐ 中位只用【该年之前】的历史（⚠️ 无前视）
        prior = [vols[i] for i in range(len(days)) if days[i][:4] < str(y) and vols[i] > 0]
        if len(prior) < 50:
            continue
        md = sorted(prior)[len(prior) // 2]
        ff = [min(CLIP[1], max(CLIP[0], md / vols[i])) for i in idx]
        a = metrics([sum(byd[days[i]]) / len(byd[days[i]]) * LEV for i in idx])
        b = metrics([sum(byd[days[i]]) / len(byd[days[i]]) * LEV * ff[k]
                     for k, i in enumerate(idx)])
        ok = b["cumdd"] > a["cumdd"]
        if ok:
            win += 1
        tot += 1
        print("     ⭐ %-4s %+13.2f %+13.2f %+11.2f%% %+11.2f%% %s"
              % (y, a["ir"], b["ir"], a["cumdd"] * 100, b["cumdd"] * 100, "⭐" if ok else "⚠️"))
    print("     ⭐ **vt 累计回撤更小的年份 = %d / %d**" % (win, tot))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【① 累计回撤也改善 + ② 随机杠杆 p 小 + ③ walk-forward 多数年赢】⇒ ⭐ 采纳")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **随机杠杆用同一分布**（⚠️ 只打乱时序）")
    print("     ② ⚠ **walk-forward 的中位用历史**（⚠️ 早期年份样本少）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
