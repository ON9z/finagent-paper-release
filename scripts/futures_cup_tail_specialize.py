# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 极端尾部专一化：只交易 |z| 最大的少数几只（⚠ 用户强调的"专一化"）。

## 为什么（⚠ 由我的失败推出）
⛔ 我试过 `z 阈值 ≥0.5/1.0/1.5` ⇒ ⚠ **都失败**（⚠ 因为**腿数不足 ⇒ 组合结构坏**）✓
⭐ 但**换一个角度**：⭐ **不做横截面组合，只做【|z| 最大的 n 只】** ⇒
⭐ 那样 ⭐ **腿数少、名义小、⛔ 不需要"等钱"** ✓
⇒ ⭐ **而且信号应集中在尾部**（⚠ 这是可检验的假设）✓

## ⚠ 设计（⚠ 全报，⛔ 不挑）
| # | 方案 | 规则 |
|---|---|---|
| **A** | ⭐ **只做 \|z\| 最大的 n 只**（n ∈ {2,4,6,8,12}） | ⚠ 每只 1 手 · 多空各半 |
| **B** | ⭐ **只做 \|z\| 最大 n 只，⚠ 且按符号** | ⚠ 允许不对冲 |
| **C** | ⭐ **尾部对（⚠ 最强多 vs 最强空）** | ⚠ 严格配对 |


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
    print("⭐⭐⭐⭐⭐ 极端尾部专一化：只交易 |z| 最大的少数几只")
    print("═" * 106)
    print("  ⚠ 与「横截面组合」不同：⭐ 不做 16 腿等钱 ⇒ ⛔ 不需要分数手")

    # ⭐ 逐日备好 (z 排序, 次日收益, 一手名义)
    daily = []
    for d in days:
        t = {}
        for s, arr in S.items():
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
        if len(sig) < 8:
            continue
        v = list(sig.values())
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
        zz = {s: (sig[s] - mu) / sd for s in sig}
        order = sorted(zz, key=lambda s: -zz[s])
        daily.append((d, [(s, nxt[s], zz[s]) for s in order]))
    print("  ⭐ 有效日 **%d**（%s → %s）" % (len(daily), daily[0][0], daily[-1][0]))

    def run(mode, n, slip=2.0):
        nav, peak, mdd, recs = CAP, CAP, 0.0, []
        for d, lst in daily:
            legs = []
            if mode == "tail_pair":
                # ⭐ 最强多 vs 最强空（⚠ n 对）
                for k in range(n):
                    for s, r, z in (lst[k], lst[-1 - k]):
                        legs.append({"s": s, "side": "long" if z > 0 else "short", "r": r})
            elif mode == "both":
                for s, r, z in lst[:n]:
                    legs.append({"s": s, "side": "long" if z > 0 else "short", "r": r})
                for s, r, z in lst[-n:]:
                    legs.append({"s": s, "side": "long" if z > 0 else "short", "r": r})
            else:   # longshort
                for s, r, _z in lst[:n]:
                    legs.append({"s": s, "side": "long", "r": r})
                for s, r, _z in lst[-n:]:
                    legs.append({"s": s, "side": "short", "r": r})
            # ⚠ 去重（⚠ 尾部可能重叠）
            seen = set()
            legs = [lg for lg in legs if not (lg["s"] in seen or seen.add(lg["s"]))]
            if len(legs) < 2:
                continue
            pnl, cost, notl, ok = 0.0, 0.0, 0.0, True
            for lg in legs:
                sp = spec.get(lg["s"])
                if not sp or not sp.get("mult"):
                    ok = False
                    break
                n1 = S[lg["s"]][IDX[lg["s"]][d]][4] * sp["mult"]
                pnl += (1 if lg["side"] == "long" else -1) * n1 * lg["r"]
                cost += n1 * 2 * (FEE + slip) / 10000.0
                notl += n1
            if not ok:
                continue
            net = pnl - cost
            prev = nav
            nav += net
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
            recs.append((d, net / prev if prev > 0 else 0.0, notl, nav, len(legs)))
        return recs, mdd

    def st(recs, mdd):
        v = [x[1] for x in recs]
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        ann = (recs[-1][3] / CAP) ** (250.0 / len(v)) - 1.0 if recs[-1][3] > 0 else -1.0
        nav2, p2, m2 = 1.0, 1.0, 0.0
        for x in v:
            nav2 *= (1 + x)
            p2 = max(p2, nav2)
            m2 = max(m2, 1 - nav2 / p2)
        return {"ann": ann, "sd": sd * ANN, "mdd": mdd, "nav": recs[-1][3],
                "ir": (mu / sd) * ANN if sd > 1e-12 else 0.0,
                "t": mu / (sd / math.sqrt(len(v))) if sd > 1e-12 else 0.0,
                "n": len(v), "win": sum(1 for x in v if x > 0) / len(v),
                "notl": sum(x[2] for x in recs) / len(recs),
                "legs": sum(x[4] for x in recs) / len(recs)}

    print()
    print("  ── ⭐ **方案 A：只做 |z| 最大 n 只（⚠ 多空各 n）** ──")
    print("  %-6s %11s %11s %9s %9s %11s %11s %7s"
          % ("n", "账户年化", "**账户回撤**", "IR", "日胜率", "平均名义", "期末净值", "腿数"))
    print("  " + "─" * 82)
    best = None
    for mode, lab in (("longshort", "A 多空各 n"), ("both", "B 只 |z| 最大 n（按符号）"),
                      ("tail_pair", "C 尾部 n 对")):
        print("  ── %s ──" % lab)
        for n in (1, 2, 3, 4, 6, 8, 12):
            recs, mdd = run(mode, n)
            if len(recs) < 100:
                continue
            r = st(recs, mdd)
            ok = r["ann"] > 0.06 and r["mdd"] <= 0.06
            print("  %-6d %+10.2f%% %10.2f%% %+8.2f %8.1f%% %11.0f %11.0f %7.1f %s"
                  % (n, r["ann"] * 100, r["mdd"] * 100, r["ir"], r["win"] * 100,
                     r["notl"], r["nav"], r["legs"], "⭐" if ok else ""))
            if ok and (best is None or r["ir"] > best[4]["ir"]):
                best = (mode, n, r, r, r, recs, mdd)
        print()
    print("  ── ⭐⭐⭐ 判据（⚠ 账户级：年化>6% 且 回撤≤6%）──")
    if best:
        mode, n, _a, _b, r, recs, mdd = best
        print("     ⭐ **%s · n=%d**：账户年化 **%+.2f%%** · 回撤 **%.2f%%** · IR %+.2f"
              % (mode, n, r["ann"] * 100, r["mdd"] * 100, r["ir"]))
    else:
        print("     ⛔ **无方案满足**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ 尾部品种可能**重叠**（⚠ 已去重）")
    print("     ② ⚠ 名义不等（⭐ 这就是「专一化」的本意）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
