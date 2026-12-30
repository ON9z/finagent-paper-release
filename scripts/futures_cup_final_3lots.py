# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 主定案：每腿 3 手（scale=2.8）· 真实口径 · 两段验证。

## ⭐ 为什么是 3 手（⚠ 由轮 9 推出）
⭐ 真实口径下（⚠ 直接量权益曲线）扫杠杆：
| scale | 真实年化 | 真实回撤 | IR |
|---|---|---|---|
| 1.0 | +2.85% | 2.12% | +1.33 |
| **2.5** | **+6.16%** | **4.71%** | +1.33 |
| ⭐ **2.8** | ⭐ **+6.72%** | ⭐ **5.17%** | **+1.33** |
| 3.0 | +7.09% | 5.46% | +1.33 |
| 3.5 | +7.95% | 6.15% | +1.33 |
⇒ ⭐ **IR 恒定 1.33 ⇒ 纯杠杆** ⇒ ⭐ **2.8（≈3 手）首次同时满足"年化>6% 且 回撤≤6%"** ✓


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
TRAIN_END = "2023-12-31"
CAP_N1 = 400_000
TOPN = 8
N_HOLD = 6
LOTS = 3
MARGIN_RATE = 0.10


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
    print("⭐⭐⭐⭐⭐ 主定案：每腿 %d 手 · 真实口径 · 两段验证" % LOTS)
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
        for side, names in (("long", order[:TOPN]), ("short", order[-TOPN:])):
            for s in names:
                if s not in n1:
                    ok = False
                    break
                legs.append({"side": side, "n1": n1[s], "r": nxt[s]})
            if not ok:
                break
        if ok and len(legs) == 2 * TOPN:
            daily.append((d, legs))
    print("  ⭐ 有效日 **%d**（%s → %s）" % (len(daily), daily[0][0], daily[-1][0]))

    base = []
    for idx, (d, legs) in enumerate(daily):
        ch = (idx % N_HOLD == 0)
        pnl, cost = 0.0, 0.0
        for lg in legs:
            nt = LOTS * lg["n1"]
            pnl += LOTS * (1 if lg["side"] == "long" else -1) * lg["n1"] * lg["r"]
            if ch:
                cost += nt * 2 * (FEE + 2.0) / 10000.0
        base.append((d, pnl - cost))

    def seg_stats(seg, label):
        nav, peak, mdd = CAP, CAP, 0.0
        for _d, x in seg:
            nav += x
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        yrs = len(seg) / 250.0
        ann = (nav / CAP) ** (1.0 / yrs) - 1.0 if nav > 0 else -1.0
        v = [x / CAP for _d, x in seg]
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        t = mu / (sd / math.sqrt(len(v))) if sd > 1e-12 else 0.0
        print("  %-14s 总盈亏 %+10.0f · 期末 %9.0f · **真实年化 %+6.2f%%** · 回撤 %5.2f%% · "
              "IR %+5.2f · t %+5.2f · n=%d"
              % (label, sum(x for _d, x in seg), nav, ann * 100, mdd * 100,
                 (mu / sd) * ANN if sd > 1e-12 else 0.0, t, len(seg)))
        return ann, mdd

    print()
    print("  ── ⭐ **两段一致性** ──")
    a_all = seg_stats(base, "全样本")
    a_tr = seg_stats([x for x in base if x[0] <= TRAIN_END], "训练<=2023")
    a_ho = seg_stats([x for x in base if x[0] > TRAIN_END], "留出>2023")

    print()
    print("  ── ⭐ **逐年** ──")
    print("  %-6s %12s %11s %11s" % ("年", "总盈亏(元)", "真实年化", "年内回撤"))
    print("  " + "─" * 46)
    byyear = collections.defaultdict(list)
    for d, x in base:
        byyear[d[:4]].append(x)
    npos = 0
    for y in sorted(byyear):
        v = byyear[y]
        tot = sum(v)
        yrs = len(v) / 250.0
        ann = ((CAP + tot) / CAP) ** (1.0 / yrs) - 1.0 if CAP + tot > 0 else -1.0
        nav2, p2, m2 = 1.0, 1.0, 0.0
        for x in v:
            nav2 *= (1 + x / CAP)
            p2 = max(p2, nav2)
            m2 = max(m2, 1 - nav2 / p2)
        if ann > 0:
            npos += 1
        print("  %-6s %+12.0f %+10.2f%% %10.2f%%" % (y, tot, ann * 100, m2 * 100))
    print("     ⭐ **年度为正 %d / %d**" % (npos, len(byyear)))

    print()
    print("  ── ⭐ **保证金复核**（⚠ 保守 %d%% 保证金率）──" % (MARGIN_RATE * 100))
    mgs = [sum(LOTS * lg["n1"] * MARGIN_RATE for lg in legs) for _d, legs in daily]
    nms = [sum(LOTS * lg["n1"] for lg in legs) for _d, legs in daily]
    print("     平均名义 **%.0f 元**（%.1f%% NAV）· 峰值 **%.0f 元**（%.1f%% NAV）"
          % (sum(nms) / len(nms), 100.0 * sum(nms) / len(nms) / CAP,
             max(nms), 100.0 * max(nms) / CAP))
    print("     平均保证金 **%.0f 元**（%.2f%% NAV）· 峰值 **%.0f 元**（%.2f%% NAV）"
          % (sum(mgs) / len(mgs), 100.0 * sum(mgs) / len(mgs) / CAP,
             max(mgs), 100.0 * max(mgs) / CAP))
    print("     ⭐ 政策上限 15%% NAV ⇒ %s"
          % ("✅ 远低于" if max(mgs) / CAP < 0.15 else "⛔ 超"))

    print()
    print("  ── ⭐⭐⭐ 判据（⚠ 真实年化>6% 且 真实回撤≤6% 且 两段都为正）──")
    ok = a_all[0] > 0.06 and a_all[1] <= 0.06 and a_tr[0] > 0 and a_ho[0] > 0
    print("     %s 真实年化 >6%%：%+.2f%%" % ("✅" if a_all[0] > 0.06 else "⛔", a_all[0] * 100))
    print("     %s 真实回撤 ≤6%%：%.2f%%" % ("✅" if a_all[1] <= 0.06 else "⛔", a_all[1] * 100))
    print("     %s 两段都为正：训练 %+.2f%% / 留出 %+.2f%%"
          % ("✅" if a_tr[0] > 0 and a_ho[0] > 0 else "⛔", a_tr[0] * 100, a_ho[0] * 100))
    print("     ⇒ %s" % ("⭐⭐⭐⭐ **全部达标**" if ok else "⛔ 未全达标"))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **保证金率用保守 10%%**（⚠ 真实按品种异）")
    print("     ② ⚠ **LOTS 固定 3**（⚠ 未按品种风险调整）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
