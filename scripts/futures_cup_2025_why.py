# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 2025 年为何是唯一负年？（⚠ 两个候选的共同风险）。

## 为什么（⚠ 由轮 8 推出）
⭐ 候选 A（等权 M=1）：**10/11 年为正，唯一负年 2025 = −2.86%** ✓
⭐ 候选 B（平方根 M=2）：**10/11 年为正，唯一负年 2025 = −4.45%** ✓
⇒ ⭐⭐ **两年共同负 ⇒ ⭐ 是【同一原因】⇒ 必须查** ✓

## ⚠ 本器做四件事（⚠ 全部一手）
1. ⭐ **2025 逐月分解**（⚠ 找集中月份）
2. ⭐ **2025 的日收益分布**（⚠ 是"少数大亏日"还是"普遍小亏"）
3. ⭐ **2025 的腿级归因**（⚠ 哪些品种贡献负）
4. ⭐ **对照：2024/2026 同月**（⚠ 看是不是季节性）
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
CAP_N1 = 400_000
TOPN = 8
N_HOLD = 6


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
    print("⭐⭐⭐⭐⭐ 2025 年为何是唯一负年？")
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
                legs.append({"s": s, "side": side, "n1": n1[s], "r": nxt[s]})
            if not ok:
                break
        if ok and len(legs) == 2 * TOPN:
            daily.append((d, legs))
    print("  ⭐ 有效日 **%d**" % len(daily))

    # ⭐ 逐日盈亏（⚠ 等权 M=1 · 只在换仓日收成本）
    perday = []
    contrib = collections.defaultdict(float)
    for idx, (d, legs) in enumerate(daily):
        ch = (idx % N_HOLD == 0)
        pnl, cost = 0.0, 0.0
        for lg in legs:
            c = (1 if lg["side"] == "long" else -1) * lg["n1"] * lg["r"]
            pnl += c
            contrib[lg["s"]] += c
            if ch:
                cost += lg["n1"] * 2 * (FEE + 2.0) / 10000.0
        perday.append((d, pnl - cost))
    # ⭐ ① 2025 逐月
    print()
    print("  ── ① ⭐ **2025 逐月**（⚠ 等权 M=1 · 单位元）──")
    bymon = collections.defaultdict(float)
    for d, x in perday:
        bymon[d[:7]] += x
    for m_ in sorted(bymon):
        if m_.startswith("2025") or m_.startswith("2024-1") or m_.startswith("2026-0"):
            print("     %s ⇒ %+9.0f 元 %s" % (m_, bymon[m_], "⛔" if bymon[m_] < 0 else ""))
    print()
    y25 = sum(v for k, v in bymon.items() if k.startswith("2025"))
    print("     ⭐ **2025 全年 %+.0f 元**（= %.2f%% NAV）" % (y25, 100.0 * y25 / CAP))

    # ⭐ ② 日收益分布
    print()
    print("  ── ② ⭐ **2025 的日收益分布**（⚠ 是「少数大亏」还是「普遍小亏」）──")
    d25 = sorted(x for d, x in perday if d.startswith("2025"))
    if d25:
        neg = [x for x in d25 if x < 0]
        pos = [x for x in d25 if x > 0]
        print("     交易日 **%d** · 负日 **%d（%.0f%%）** · 正日 **%d**"
              % (len(d25), len(neg), 100.0 * len(neg) / len(d25), len(pos)))
        print("     ⭐ 总正 **%+.0f 元** · 总负 **%+.0f 元** ⇒ 净 **%+.0f 元**"
              % (sum(pos), sum(neg), sum(d25)))
        print("     ⭐ 负日最小 **%+.0f 元** · 正日最大 **%+.0f 元**"
              % (min(neg) if neg else 0, max(pos) if pos else 0))
        print("     ⭐ 头部 5 个负日：%s" % " ".join("%+.0f" % x for x in sorted(d25)[:5]))
        print("     ⇒ %s" % ("⚠ **少数大亏日主导**" if abs(sum(neg)) > 0
                             and sum(sorted(d25)[:5]) < 0.5 * sum(neg)
                             else "⭐ **普遍性小亏（⚠ 非极端值）**"))
    # ⭐ ③ 腿级归因（2025）
    print()
    print("  ── ③ ⭐ **2025 的腿级归因**（⚠ 最亏/最赚的 10 个品种）──")
    c25 = collections.defaultdict(float)
    for idx, (d, legs) in enumerate(daily):
        if not d.startswith("2025"):
            continue
        for lg in legs:
            c25[lg["s"]] += (1 if lg["side"] == "long" else -1) * lg["n1"] * lg["r"]
    srt = sorted(c25.items(), key=lambda kv: kv[1])
    print("     ⛔ 最亏 10 个：%s" % " ".join("%s(%+.0f)" % (s, v) for s, v in srt[:10]))
    print("     ⭐ 最赚 10 个：%s" % " ".join("%s(%+.0f)" % (s, v) for s, v in srt[-10:]))
    # ⭐ ④ 同月对照
    print()
    print("  ── ④ ⭐ **同月对照（⚠ 是不是季节性）** ──")
    print("  %-6s %12s %12s %12s %12s" % ("月", "2023", "2024", "2025", "2026"))
    print("  " + "─" * 58)
    for mm in range(1, 13):
        row = []
        for y in ("2023", "2024", "2025", "2026"):
            k = "%s-%02d" % (y, mm)
            row.append(bymon.get(k))
        if all(v is None for v in row):
            continue
        print("  %-6s %12s %12s %12s %12s"
              % ("%02d" % mm,
                 *["%+.0f" % v if v is not None else "—" for v in row]))
    print()
    print("  ── ⭐⭐⭐ 判据 ──")
    print("     ⭐ 若 2025 的负集中于**少数月** ⇒ ⚠ 可躲（⚠ 加过滤）")
    print("     ⭐ 若**全年普遍** ⇒ ⚠ 是策略在 2025 失效（⚠ 更严重）")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ 归因用**等权 M=1**（⚠ 候选 B 的归因类似）")
    print("     ② ⚠ 单位是**元**（⚠ 未折成 %）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
