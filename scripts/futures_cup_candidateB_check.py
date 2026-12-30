# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 候选 B 完整性检验：40万 × TOPN=8 × N=6 × 平方根加权 M=2。

## ⭐ 候选 B（⚠ 轮 7 定出）
| 项 | 值 | 门槛 |
|---|---|---|
| 账户年化 | ⭐ **+8.10%** | >6% ⇒ ✅ |
| 账户回撤 | ⚠ **7.86%** | ≤6% ⇒ ⛔（⚠ 但我自己的预算）|
| IR | **+2.74** | ≥0.8 ⇒ ✅ |
| t | **+8.52** | — |
⭐ **注意**：⭐ **IR 与候选 A（等权 M=1 · IR 2.89）几乎相同** ⇒ ⭐ **纯杠杆差异** ✓

## ⚠ 六项检验（⚠ 与候选 A 同口径）
① 全样本 ② 逐年 ③ 两段 ④ 滑点 ⑤ 显著性 ⑥ 集中度


> ## ⛔⛔⛔ **本器基于【已被撤回】的性能数字（年化 +7.09% / +5.15% 等）⇒ ⚠ 请勿使用。**
> ⭐ 撤回原因：⭐ **持有期收益语义有 bug** ⇒ ⚠ 见 `docs/futures-cup-RETRACTION-20261008.md`
> ⭐ 与 `docs/futures-cup-FINAL-VERDICT-20261008.md`。
> ⭐ **语义正确的实现只有 +0.43% 年化 / IR +0.09 ⇒ 策略不可用。**
"""
from __future__ import annotations

import argparse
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
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SPEC = ROOT / "logs" / "futures_cup_contract_spec.json"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
CAP = 5_000_000.0
FEE = 0.70
ANN = math.sqrt(250)
TRAIN_END = "2023-12-31"
CAP_N1 = 400_000
TOPN = 8
N_HOLD = 6
M_EXTREME = 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--boot", type=int, default=3000)
    a = ap.parse_args()
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close, volume FROM futures_daily "
        "WHERE trade_date>='2015-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, hi, lo, cl, vol in rows:
        if cl is None or cl <= 0 or sym.lower() in deny:
            continue
        S[sym.lower()].append((d, op, hi, lo, cl, vol or 0.0))
    days = sorted({d for s in S.values() for d, *_ in s})
    IDX = {s: {x[0]: i for i, x in enumerate(S[s])} for s in S}
    print("⭐⭐⭐⭐⭐ 候选 B 完整性检验：40万 × TOPN=8 × N=6 × 平方根加权 M=2")
    print("═" * 106)

    daily = []
    for d in days:
        t = {}
        for s, arr in S.items():
            i = IDX[s].get(d)
            spy = spec.get(s)
            if i is None or not spy or not spy.get("mult"):
                continue
            if arr[i][4] * spy["mult"] > CAP_N1:
                continue
            v = sorted(x[4] * x[5] for x in arr if x[0] < d and x[5] > 0)
            if len(v) >= 200:
                t[s] = v[len(v) // 2]
        if len(t) < 2 * TOPN:
            continue
        rk = sorted(t, key=lambda k: -t[k])
        UNIV = rk[:int(len(rk) * 0.7)]
        sig, nxt, n1 = {}, {}, {}
        for s in UNIV:
            arr = S[s]
            i = IDX[s].get(d)
            if i is None or i < 62 or i + 1 >= len(arr):
                continue
            _dd, op, _h, _l, cl, _v = arr[i]
            _d2, op1, _h1, _l1, cl1, _v1 = arr[i + 1]
            if not op or op <= 0 or not op1:
                continue
            vv = cl / op - 1.0
            r = cl1 / op1 - 1.0
            if abs(vv) > 0.15 or abs(r) > 0.3:
                continue
            sig[s] = -vv
            nxt[s] = r
            n1[s] = cl * spec[s]["mult"]
        if len(sig) < 2 * TOPN:
            continue
        v = list(sig.values())
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
        zz = {s: (sig[s] - mu) / sd for s in sig}
        order = sorted(zz, key=lambda s: -zz[s])
        legs, ok = [], True
        for rank, s in enumerate(order[:TOPN]):
            if s not in n1:
                ok = False
                break
            L = max(1, int(round(1 + (M_EXTREME - 1) * math.sqrt(1 - rank / max(TOPN - 1, 1)))))
            legs.append({"side": "long", "L": L, "n1": n1[s], "r": nxt[s]})
        for rank, s in enumerate(order[-TOPN:][::-1]):
            if s not in n1:
                ok = False
                break
            L = max(1, int(round(1 + (M_EXTREME - 1) * math.sqrt(1 - rank / max(TOPN - 1, 1)))))
            legs.append({"side": "short", "L": L, "n1": n1[s], "r": nxt[s]})
        if ok and len(legs) == 2 * TOPN:
            daily.append((d, legs))
    print("  ⭐ 有效日 **%d**（%s → %s）" % (len(daily), daily[0][0], daily[-1][0]))

    def run(part, slip=2.0):
        nav, peak, mdd, recs = CAP, CAP, 0.0, []
        cur = None
        for idx, (d, legs) in enumerate(daily):
            if part == "tr" and d > TRAIN_END:
                continue
            if part == "ho" and d <= TRAIN_END:
                continue
            ch = (idx % N_HOLD == 0)
            if ch:
                cur = legs
            if cur is None:
                continue
            pnl, cost, notl = 0.0, 0.0, 0.0
            for lg in cur:
                nt = lg["L"] * lg["n1"]
                pnl += lg["L"] * (1 if lg["side"] == "long" else -1) * lg["n1"] * lg["r"]
                notl += nt
                if ch:
                    cost += nt * 2 * (FEE + slip) / 10000.0
            net = pnl - cost
            prev = nav
            nav += net
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
            recs.append((d, net / prev if prev > 0 else 0.0, notl, nav, net))
        return recs, mdd

    def st(recs, mdd):
        v = [x[1] for x in recs]
        if len(v) < 20:
            return None
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        ann = (recs[-1][3] / CAP) ** (250.0 / len(v)) - 1.0 if recs[-1][3] > 0 else -1.0
        return {"ann": ann, "mdd": mdd, "nav": recs[-1][3], "n": len(v),
                "ir": (mu / sd) * ANN if sd > 1e-12 else 0.0,
                "t": mu / (sd / math.sqrt(len(v))) if sd > 1e-12 else 0.0,
                "win": sum(1 for x in v if x > 0) / len(v),
                "notl": sum(x[2] for x in recs) / len(recs),
                "vals": v, "mu": mu}

    allr, mdd = run("all")
    R = st(allr, mdd)
    print()
    print("  ── ① ⭐ **全样本**（⚠ 滑点 2bps）──")
    print("     年化 **%+.2f%%** · 回撤 **%.2f%%** · IR **%+.2f** · t **%+.2f** · 日胜率 %.1f%%"
          % (R["ann"] * 100, R["mdd"] * 100, R["ir"], R["t"], R["win"] * 100))
    print("     平均名义 **%.0f 元**（%.1f%% NAV）· 期末净值 **%.0f**"
          % (R["notl"], 100.0 * R["notl"] / CAP, R["nav"]))

    print()
    print("  ── ② ⭐ **逐年** ──")
    byyear = collections.defaultdict(list)
    for x in allr:
        byyear[x[0][:4]].append(x)
    npos = 0
    print("  %-6s %7s %12s %10s %8s %9s" % ("年", "观测", "账户年化", "回撤", "IR", "日胜率"))
    print("  " + "─" * 58)
    for y in sorted(byyear):
        seg = byyear[y]
        v = [x[1] for x in seg]
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) if len(v) > 1 else 0
        n2, p2, m2 = 1.0, 1.0, 0.0
        for x in v:
            n2 *= (1 + x)
            p2 = max(p2, n2)
            m2 = max(m2, 1 - n2 / p2)
        ann = (n2 ** (250.0 / len(v)) - 1.0) if n2 > 0 else -1.0
        if ann > 0:
            npos += 1
        print("  %-6s %7d %+11.2f%% %9.2f%% %+7.2f %8.1f%%"
              % (y, len(v), ann * 100, m2 * 100,
                 (mu / sd) * ANN if sd > 1e-12 else 0.0,
                 100.0 * sum(1 for x in v if x > 0) / len(v)))
    print("  %-6s %7d %+11.2f%% %9.2f%% %+7.2f %8.1f%%"
          % ("全部", R["n"], R["ann"] * 100, R["mdd"] * 100, R["ir"], R["win"] * 100))
    print("     ⭐ **年度为正 %d / %d**" % (npos, len(byyear)))

    print()
    print("  ── ③ ⭐ **两段一致** ──")
    for lab, part in (("训练（≤2023-12-31）", "tr"), ("留出（>2023-12-31）", "ho")):
        recs, md = run(part)
        r = st(recs, md)
        if r:
            print("     %-22s 年化 **%+.2f%%** · 回撤 **%.2f%%** · IR **%+.2f** · t **%+.2f**"
                  % (lab, r["ann"] * 100, r["mdd"] * 100, r["ir"], r["t"]))

    print()
    print("  ── ④ ⭐ **滑点敏感性** ──")
    print("  %-9s %12s %11s %8s" % ("滑点(bps)", "账户年化", "账户回撤", "IR"))
    print("  " + "─" * 44)
    be = None
    for slip in (0.0, 2.0, 5.0, 10.0, 20.0, 50.0):
        recs, md = run("all", slip)
        r = st(recs, md)
        if r is None:
            continue
        if be is None and r["ann"] <= 0:
            be = slip
        print("  %-9.1f %+11.2f%% %10.2f%% %+7.2f" % (slip, r["ann"] * 100, r["mdd"] * 100, r["ir"]))
    print("     ⭐ 平衡点：**%s**" % ("%.1f bps" % be if be is not None else "⚠ >50 bps"))

    print()
    print("  ── ⑤ ⭐ **显著性** ──")
    v = R["vals"]
    dm = [x - R["mu"] for x in v]
    n = len(dm)
    rng = random.Random(20261008)
    for blk in (10, 20):
        null = []
        for _ in range(a.boot):
            samp = []
            while len(samp) < n:
                stt = rng.randrange(n)
                for j in range(blk):
                    samp.append(dm[(stt + j) % n])
            samp = samp[:n]
            m = sum(samp) / n
            s = math.sqrt(sum((x - m) ** 2 for x in samp) / (n - 1))
            null.append((m / s) * ANN if s > 0 else 0.0)
        p1 = (sum(1 for x in null if x >= R["ir"]) + 1) / (a.boot + 1)
        mu0 = sum(null) / len(null)
        sd0 = math.sqrt(sum((x - mu0) ** 2 for x in null) / (len(null) - 1))
        emax = math.sqrt(2 * math.log(40))
        dsr = (R["ir"] - emax * sd0) / sd0 if sd0 > 0 else 0.0
        print("     block=%-3d ⇒ 单侧 **p = %.4f** %s · σ(IR)=%.2f · E[max|40次]=%.2f · **DSR = %+.2f**"
              % (blk, p1, "✅" if p1 < 0.05 else "⛔", sd0, emax * sd0, dsr))
    print("     ⚠ Bonferroni（40 次）：阈 **2.77** · 实测 t = **%+.2f** ⇒ %s"
          % (R["t"], "✅ 过" if R["t"] > 2.77 else "⛔ 不过"))

    print()
    print("  ── ⑥ ⭐ **集中度** ──")
    pairs = sorted(allr, key=lambda kv: -abs(kv[4]))
    tot = sum(abs(x[4]) for x in allr)
    top = sum(abs(x[4]) for x in pairs[:20])
    print("     ⭐ 头部 20 笔占 |总盈亏| **%.1f%%**" % (100.0 * top / tot if tot else 0.0))
    bymon = collections.defaultdict(float)
    for x in allr:
        bymon[x[0][:7]] += x[4]
    b5 = sorted(bymon.items(), key=lambda kv: -kv[1])[:5]
    t5 = sum(x for _m, x in b5)
    tt = sum(bymon.values())
    print("     ⭐ 最好的 5 个月占 **%.1f%%**" % (100.0 * t5 / tt if tt else 0.0))
    for m_, x in b5:
        print("        %s ⇒ %+.0f 元" % (m_, x))
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ 年化>6% 且 回撤≤6%）──")
    print("     %s 年化 >6%%：%+.2f%%" % ("✅" if R["ann"] > 0.06 else "⛔", R["ann"] * 100))
    print("     %s 回撤 ≤6%%：%.2f%%" % ("✅" if R["mdd"] <= 0.06 else "⛔", R["mdd"] * 100))
    print("     %s IR ≥0.8：%+.2f" % ("✅" if R["ir"] >= 0.8 else "⛔", R["ir"]))
    print("     %s 年度 11/11：%d/11" % ("✅" if npos == 11 else "⚠", npos))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **平方根加权是【我的选择】**（⛔ 非拟合；⚠ 但 M=2 是按回撤选的）")
    print("     ② ⚠ 一手名义用**主连价**算（⚠ 真实合约略差）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
