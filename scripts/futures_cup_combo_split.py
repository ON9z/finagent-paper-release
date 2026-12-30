# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 组合的【训练/留出】分割验证 —— ⚠ 排除"在 5 个权重里挑最好的"。

## 为什么（⚠ 自我质疑）
⭐ 上一轮：组合 IR **1.39**（商品0.25/国债0.75）⇒ ⚠ **而我在 5 个权重里选了这个** ✓
⇒ ⛔ **所以必须验证它不是"挑出来的"** ✓

## ⚠ 设计（⚠ 写死）
⭐ **只用训练段**（≤2024-01-01）选权重 ⇒ ⭐ **在留出段**（>2024-01-01）**只看一次** ✓
⭐ 并报**每个权重在【两段】上的 IR**（⚠ 全报，⛔ 不挑）✓

## ⚠ 预注册判据（⛔ 不改）
⭐ **训练段选出的权重，在留出段 IR 仍 ≥0.8** ⇒ ⭐ 才算通过 ✓
⚠ 若**留出段 IR 明显低于训练段** ⇒ ⛔ 判"挑出来的" ✓
"""
from __future__ import annotations

import argparse
import collections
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
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
ANN = math.sqrt(250)
VOLWIN = 60
TOPN = 8
SPLIT = "2024-01-01"
BUDGET_DD = 0.06
FEE_COMM = 0.70
FIN_OPEN = {"TS": 0.227, "TF": 0.363, "T": 0.356, "TL": 0.337}
FIN_CLOSE = {"TS": 0.080, "TF": 0.080, "T": 0.080, "TL": 0.080}
FIN = ["TS", "TF", "T", "TL"]


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close FROM futures_daily "
        "WHERE trade_date>='2018-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, hi, lo, cl in rows:
        if cl is None or cl <= 0:
            continue
        k = sym.upper()
        if k in FIN or sym.lower() not in deny:
            S[k].append((d, op, hi, lo, cl))
    C = [s for s in S if s not in FIN]
    IDX = {s: {x[0]: i for i, x in enumerate(S[s])} for s in S}
    print("⭐⭐⭐⭐ 组合的训练/留出分割验证（⚠ 排除挑选）")
    print("═" * 100)
    print("  商品 %d 品种 · 国债 %d 品种 · ⭐ 分割点 **%s**" % (len(C), len(FIN), SPLIT))

    def vol(s, d):
        i = IDX[s].get(d)
        if i is None or i < VOLWIN + 1:
            return None
        seg = [S[s][j][4] / S[s][j - 1][4] - 1.0 for j in range(i - VOLWIN, i)
               if S[s][j - 1][4] and S[s][j][4]]
        if len(seg) < VOLWIN // 2:
            return None
        m = sum(seg) / len(seg)
        sd = math.sqrt(sum((x - m) ** 2 for x in seg) / (len(seg) - 1))
        return sd if sd > 1e-9 else None

    recs = []
    cd = sorted({d for s in C for d, *_ in S[s]})
    fd = sorted({d for s in FIN for d, *_ in S[s]})
    for d in sorted(set(cd) & set(fd)):
        sig = {}
        for s in C:
            i = IDX[s].get(d)
            if i is None or i < 1:
                continue
            op = S[s][i][1]
            if not op or op <= 0:
                continue
            it = S[s][i][4] / op - 1.0
            if abs(it) < 0.12:
                sig[s] = -it
        g_c = None
        if len(sig) >= 2 * TOPN:
            v = list(sig.values())
            mu = sum(v) / len(v)
            sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
            z = {s: (x - mu) / sd for s, x in sig.items()}
            order = sorted(z, key=lambda s: -z[s])
            w = {}
            for s in order[:TOPN]:
                vv = vol(s, d)
                if vv:
                    w[s] = min(3.0, (0.06 / ANN) / vv)
            for s in order[-TOPN:]:
                vv = vol(s, d)
                if vv:
                    w[s] = -min(3.0, (0.06 / ANN) / vv)
            if w:
                g0 = sum(abs(x) for x in w.values()) or 1.0
                w = {s: x / g0 for s, x in w.items()}
                tot, ok = 0.0, True
                for s, wv in w.items():
                    i = IDX[s].get(d)
                    if i is None or i + 1 >= len(S[s]):
                        ok = False
                        break
                    p0, p1 = S[s][i][4], S[s][i + 1][4]
                    if not p0 or not p1:
                        ok = False
                        break
                    tot += wv * (p1 / p0 - 1.0)
                if ok:
                    g_c = tot - sum(abs(x) for x in w.values()) * 2 * FEE_COMM / 10000.0
        wf = {}
        for s in FIN:
            i = IDX[s].get(d)
            if i is None or i < 1:
                continue
            op = S[s][i][1]
            if not op or op <= 0:
                continue
            it = S[s][i][4] / op - 1.0
            if abs(it) > 0.12:
                continue
            vv = vol(s, d)
            if vv:
                wf[s] = (-1.0 if it > 0 else 1.0) * min(3.0, (0.06 / ANN) / vv)
        g_f = None
        if wf:
            g0 = sum(abs(x) for x in wf.values()) or 1.0
            wf = {s: x / g0 for s, x in wf.items()}
            tot, cost, ok = 0.0, 0.0, True
            for s, wv in wf.items():
                i = IDX[s].get(d)
                if i is None or i + 1 >= len(S[s]):
                    ok = False
                    break
                p0, p1 = S[s][i][4], S[s][i + 1][4]
                if not p0 or not p1:
                    ok = False
                    break
                tot += wv * (p1 / p0 - 1.0)
                cost += abs(wv) * (FIN_OPEN[s] + FIN_CLOSE[s]) / 10000.0
            if ok:
                g_f = tot - cost
        if g_c is not None and g_f is not None:
            recs.append((d, g_c, g_f))
    tr = [r for r in recs if r[0] <= SPLIT]
    ho = [r for r in recs if r[0] > SPLIT]
    print("  训练段 **%d** 日（%s → %s）· 留出段 **%d** 日（%s → %s）"
          % (len(tr), tr[0][0], tr[-1][0], len(ho), ho[0][0], ho[-1][0]))

    def norm(seg):
        gc = [r[1] for r in seg]
        gf = [r[2] for r in seg]
        mc, mf = sum(gc) / len(gc), sum(gf) / len(gf)
        sc = math.sqrt(sum((x - mc) ** 2 for x in gc) / (len(gc) - 1))
        sf = math.sqrt(sum((x - mf) ** 2 for x in gf) / (len(gf) - 1))
        return gc, gf, sc, sf

    def st(v):
        if len(v) < 40:
            return None
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in v:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        return {"ann": nav ** (250.0 / len(v)) - 1.0, "mdd": mdd,
                "ir": (mu / sd) * ANN if sd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(v))) if sd > 0 else 0.0, "n": len(v),
                "sd": sd * ANN}

    gc_t, gf_t, sc_t, sf_t = norm(tr)
    gc_h, gf_h, sc_h, sf_h = norm(ho)
    # ⚠ 杠杆用【训练段】波动估（⛔ 不用留出段）
    lev_c = (0.06 / ANN) / sc_t if sc_t > 0 else 0.0
    lev_f = (0.06 / ANN) / sf_t if sf_t > 0 else 0.0

    print()
    print("  ── ⭐ 逐权重 × 两段（⚠ 全报，⛔ 不挑）──")
    print("  %-16s %10s %9s %8s %10s %9s %8s %8s"
          % ("权重", "训练年化", "训练回撤", "训练IR", "留出年化", "留出回撤", "留出IR",
             "留出t"))
    print("  " + "─" * 88)
    rows_out = []
    for wc in (0.0, 0.25, 0.5, 0.75, 1.0):
        v_t = [wc * x * lev_c + (1 - wc) * y * lev_f for x, y in zip(gc_t, gf_t)]
        v_h = [wc * x * lev_c + (1 - wc) * y * lev_f for x, y in zip(gc_h, gf_h)]
        rt, rh = st(v_t), st(v_h)
        if rt is None or rh is None:
            continue
        rows_out.append((wc, rt, rh))
        print("  %-16s %9.2f%% %8.2f%% %+7.2f %9.2f%% %8.2f%% %+7.2f %+7.2f"
              % ("商品%.2f/国债%.2f" % (wc, 1 - wc), rt["ann"] * 100, rt["mdd"] * 100,
                 rt["ir"], rh["ann"] * 100, rh["mdd"] * 100, rh["ir"], rh["t"]))

    print()
    print("  ── ⭐⭐ 判据（⚠ 训练段选权重 ⇒ 留出段只看一次）──")
    tr_ok = [r for r in rows_out if r[1]["ir"] >= 0.8 and r[1]["mdd"] <= BUDGET_DD]
    if not tr_ok:
        print("     ⛔ 训练段无权重过门槛 ⇒ ⚠ 无法选")
    else:
        best = max(tr_ok, key=lambda r: r[1]["ir"])
        wc, rt, rh = best
        print("     ⭐ 训练段最好：商品 **%.2f** / 国债 **%.2f**（训练 IR %+.2f）"
              % (wc, 1 - wc, rt["ir"]))
        print("     ⭐⭐ **留出段**：年化 **%+.2f%%** · 回撤 **%.2f%%** · **IR %+.2f** · t %+.2f"
              % (rh["ann"] * 100, rh["mdd"] * 100, rh["ir"], rh["t"]))
        ok = rh["ir"] >= 0.8
        print("     ⇒ %s" % ("⭐ **留出段 IR ≥0.8 ⇒ 通过**" if ok
                            else "⛔ **留出段 IR <0.8 ⇒ 判「挑出来的」**"))
        print("     ⚠ 训练→留出 IR 变化：**%+.2f → %+.2f**（%+.2f）"
              % (rt["ir"], rh["ir"], rh["ir"] - rt["ir"]))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ 杠杆用**训练段波动**估（✅ 无前视）⇒ ⚠ 但实盘须滚动更新")
    print("     ② ⚠ 留出段 **%d** 日（⚠ 约 1.8 年）⇒ ⚠ 观测有限" % len(ho))
    print("     ③ ⚠ 商品腿的**滑点余量问题未解**（⚠ 已证 <0.5 bps）")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
