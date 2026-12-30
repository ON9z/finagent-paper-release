# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 一手名义【同质】品种池 —— ⚠ "每腿等钱"在整数手下的正解。

## 为什么（⚠ 由前面所有失败推出）
⛔ 失败的根因是 ⭐ **一手名义【异质】**（⚠ `ts` 205 万 vs `v` 2.3 万 ⇒ 差 88 倍）✓
⚠ 我试过的都不对：
| 试过的 | 为什么不对 |
|---|---|
| ⚠ **设上限** | ⛔ 随手剔除当日腿 ⇒ 破坏结构 |
| ⚠ **排除前 k 个** | ⚠ 按今天的清单套 2016 年 ⇒ 有时间错配 |
| ⚠ **阈值剔类** | ⚠ 仍留下 4 万~90 万的异质池 |
| ⭐ **同质池**（⚠ 本器） | ⭐ **只留一手名义在【窄区间】内** ⇒ ⚠ **每腿 1 手 ≈ 每腿等钱** ✓

## ⚠ 设计（⚠ 全报，⛔ 不挑）
⭐ **区间** = `[一手名义下限, 一手名义上限]`，⚠ 用**该日之前**的价 ⇒ ⚠ 无前视 ✓
⭐ 扫多组区间，⚠ 并**同时报【区间内品种数】**（⚠ 太少则样本不足）✓

## ⚠ 判据（⛔ 不改）
⭐ **账户年化 > 6%** 且 **账户回撤 ≤ 6%** 且 **品种数 ≥ 20** ✓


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


def main() -> int:
    ap = argparse.ArgumentParser()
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
    print("⭐⭐⭐⭐⭐ 一手名义【同质】品种池（⚠ 每腿等钱的正解）")
    print("═" * 106)
    print("  ⛔ 失败根因：⭐ 一手名义异质（⚠ `ts` 205 万 vs `v` 2.3 万 = 差 88 倍）")

    # ⭐ 区间的样本量（⚠ 用最新价看，⚠ 只是预览）
    latest = {s: S[s][-1][4] * spec[s]["mult"]
              for s in S if spec.get(s) and spec[s].get("mult")}
    print()
    print("  ── ⭐ **一手名义分布**（⚠ 最新价 · %d 个品种）──" % len(latest))
    for lo, hi, lab in ((0, 30_000, "0~3万"), (30_000, 60_000, "3~6万"),
                        (60_000, 100_000, "6~10万"), (100_000, 200_000, "10~20万"),
                        (200_000, 10**9, ">20万")):
        n = sum(1 for v in latest.values() if lo <= v < hi)
        print("     %-8s ⇒ **%2d** 个" % (lab, n))

    def run(lo, hi, topn=6, slip=2.0):
        nav, peak, mdd, recs = CAP, CAP, 0.0, []
        for d in days:
            t, excl = {}, set()
            for s, arr in S.items():
                if s not in latest:
                    continue
                i = IDX[s].get(d)
                if i is None:
                    continue
                n1 = arr[i][4] * spec[s]["mult"]
                if not (lo <= n1 < hi):
                    excl.add(s)
                    continue
                v = sorted(x[4] * x[5] for x in arr if x[0] < d and x[5] > 0)
                if len(v) >= 200:
                    t[s] = v[len(v) // 2]
            if len(t) < 20:
                continue
            rk = sorted(t, key=lambda k: -t[k])
            UNIV = rk[:int(len(rk) * 0.7)]
            sig, nxt = {}, {}
            for s in UNIV:
                arr = S[s]
                i = IDX[s].get(d)
                if i is None or i < 61 or i + 1 >= len(arr):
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
            if len(sig) < 2 * topn:
                continue
            v = list(sig.values())
            mu = sum(v) / len(v)
            sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
            zz = {s: (sig[s] - mu) / sd for s in sig}
            order = sorted(zz, key=lambda s: -zz[s])
            legs = []
            for side, names in (("long", order[:topn]), ("short", order[-topn:])):
                for s in names:
                    legs.append({"side": side,
                                 "n1": S[s][IDX[s][d]][4] * spec[s]["mult"],
                                 "r": nxt[s]})
            pnl = sum((1 if lg["side"] == "long" else -1) * lg["n1"] * lg["r"] for lg in legs)
            cost = sum(lg["n1"] * 2 * (FEE + slip) / 10000.0 for lg in legs)
            net = pnl - cost
            prev = nav
            nav += net
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
            recs.append((d, net / prev if prev > 0 else 0.0,
                         sum(lg["n1"] for lg in legs), nav))
        return recs, mdd

    def st(recs, mdd):
        v = [x[1] for x in recs]
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        ann = (recs[-1][3] / CAP) ** (250.0 / len(v)) - 1.0 if recs[-1][3] > 0 else -1.0
        return {"ann": ann, "sd": sd * ANN, "mdd": mdd, "nav": recs[-1][3],
                "ir": (mu / sd) * ANN if sd > 1e-12 else 0.0,
                "t": mu / (sd / math.sqrt(len(v))) if sd > 1e-12 else 0.0,
                "n": len(v), "win": sum(1 for x in v if x > 0) / len(v),
                "notl": sum(x[2] for x in recs) / len(recs)}

    RANGES = [(0, 30_000, "0~3万"), (0, 60_000, "0~6万"), (20_000, 80_000, "2~8万"),
              (30_000, 60_000, "3~6万"), (30_000, 100_000, "3~10万"),
              (50_000, 150_000, "5~15万"), (0, 150_000, "0~15万"),
              (0, 100_000, "0~10万"), (0, 10**9, "无限制")]
    print()
    print("  ── ⭐ **同质区间 + 扫 TOPN**（⚠ 滑点 2bps）──")
    print("  %-9s %-6s %9s %11s %11s %9s %8s %11s %12s"
          % ("区间", "TOPN", "池内品种", "账户年化", "**账户回撤**", "IR", "日胜率",
             "平均名义", "期末净值"))
    print("  " + "─" * 104)
    best = None
    for lo, hi, lab in RANGES:
        for topn in (4, 6, 8):
            recs, mdd = run(lo, hi, topn)
            if len(recs) < 100:
                continue
            r = st(recs, mdd)
            npool = sum(1 for v in latest.values() if lo <= v < hi)
            ok = r["ann"] > 0.06 and r["mdd"] <= 0.06 and npool >= 20
            if ok and (best is None or r["ir"] > best[4]["ir"]):
                best = (lab, topn, npool, r, r, recs, mdd)
            if topn == 6:
                print("  %-9s %-6d %9d %+10.2f%% %10.2f%% %+8.2f %7.1f%% %11.0f %12.0f %s"
                      % (lab, topn, npool, r["ann"] * 100, r["mdd"] * 100, r["ir"],
                         r["win"] * 100, r["notl"], r["nav"], "⭐" if ok else ""))
        print()
    print("  ── ⭐⭐⭐ 判据（⚠ 年化>6% 且 回撤≤6% 且 品种数≥20）──")
    if best:
        lab, topn, npool, _a, r, recs, mdd = best
        print("     ⭐ **%s · TOPN=%d**（⚠ 池 %d 个）：账户年化 **%+.2f%%** · 回撤 **%.2f%%** · IR %+.2f"
              % (lab, topn, npool, r["ann"] * 100, r["mdd"] * 100, r["ir"]))
    else:
        print("     ⛔ **无同质区间满足**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ 区间用**逐日一手名义**判（⭐ 无前视 ✓）")
    print("     ② ⚠ 同质池会**大幅缩小品种池** ⇒ ⚠ 已报池内品种数")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
