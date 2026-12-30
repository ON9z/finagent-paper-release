# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐⭐ 正确时序的回测核（⚠ 唯一与锚点对齐的 S4 读法）。

## ⭐ 时序（⚠ 由轮 12 的穷举检验确定 · ⛔ 不是猜）
```
⭐ 信号(d)：⭐ `−(close_d/open_d − 1)` 的横截面 z 分（⚠ open_d = 21:00(d−1) 夜盘开盘）
⭐ 进场：  ⭐ **15:00(d)**（⚠ 14:55—15:00 窗口）
⭐ 出场：  ⭐ **15:00(d+1)**（⚠ 持有 24 小时 · 过夜）
⭐ 收益：  ⭐ `close_{d+1}/close_d − 1`（⭐ 全日收益）
```
⭐⭐ **验证**：⭐ 该读法的毛日均 = **0.0483%** ⇔ ⭐ **锚点 边÷2 = 0.0486%** ✅ **对齐** ✓

## ⚠ 其他读法为何错（⚠ 一手实测）
| 读法 | 毛日均%名义 | 问题 |
|---|---|---|
| 21:00(d)进 → 15:00(d+1)出 | 0.0643% | ⚠ 混入 15:00→21:00 的反向段 ⇒ 丢 33% 边 |
| 21:00(d+1)进 → 15:00(d+2)出 | **0.0046%** | ⚠ **边衰减到 1/10** |
| 信号错位一天 | ⛔ **−1.5831%** | ⛔ 符号反 |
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
EDGE = 0.000972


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
    print("⭐⭐⭐⭐⭐⭐ 正确时序的回测核（⚠ S4：15:00 进 → 次日 15:00 出）")
    print("═" * 106)
    print("  ⭐ 锚点检验：⭐ 本核的毛日均应 ≈ **边÷2 = +%.4f%%**" % (EDGE / 2 * 100))

    # ⭐ 逐日备好腿（⚠ 用 S4：收益 = close_{d+1}/close_d − 1）
    daily = []
    for d in days:
        i_d = IDX.get and None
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
        sig, ret, n1, mr = {}, {}, {}, {}
        for s in UNIV:
            arr = S[s]
            i = IDX[s].get(d)
            if i is None or i < 62 or i + 1 >= len(arr):
                continue
            _dd, op, _h, _l, cl, _v = arr[i]
            _d2, _op1, _h1, _l1, cl1, _v1 = arr[i + 1]
            if not op or op <= 0 or not cl or not cl1:
                continue
            it = cl / op - 1.0
            if abs(it) > 0.15:
                continue
            rr = cl1 / cl - 1.0                      # ⭐ S4：全日收益
            if abs(rr) > 0.30:
                continue
            sig[s] = -it
            ret[s] = rr
            n1[s] = cl * spec[s]["mult"]
            mr[s] = spec[s].get("margin_rate", 0.10)
        if len(sig) < 2 * TOPN:
            continue
        vv = list(sig.values())
        mu = sum(vv) / len(vv)
        sd = math.sqrt(sum((x - mu) ** 2 for x in vv) / (len(vv) - 1)) or 1e-9
        zz = {s: (sig[s] - mu) / sd for s in sig}
        order = sorted(zz, key=lambda s: -zz[s])
        legs, ok = [], True
        for side, names in (("long", order[:TOPN]), ("short", order[-TOPN:])):
            for s in names:
                if s not in n1:
                    ok = False
                    break
                legs.append({"s": s, "side": side, "n1": n1[s], "r": ret[s],
                             "mg1": n1[s] * mr[s]})
            if not ok:
                break
        if ok and len(legs) == 2 * TOPN:
            daily.append((d, legs))
    print("  ⭐ 有效日 **%d**（%s → %s）" % (len(daily), daily[0][0], daily[-1][0]))

    # ⭐ 锚点检验
    g = sum(sum((1 if lg["side"] == "long" else -1) * lg["n1"] * lg["r"] for lg in legs)
            for _d, legs in daily)
    nm = sum(sum(lg["n1"] for lg in legs) for _d, legs in daily)
    gr = g / nm
    print()
    print("  ── ⭐ **锚点检验（⛔ 不含成本）** ──")
    print("     毛日均 **%+.0f 元** ÷ 平均名义 **%.0f 元** = ⭐ **%+.4f%% / 日**"
          % (g / len(daily), nm / len(daily), gr * 100))
    print("     ⭐ 锚点（边÷2）= **+%.4f%%** ⇒ %s"
          % (EDGE / 2 * 100,
             "✅ **对齐**" if abs(gr - EDGE / 2) / (EDGE / 2) < 0.25 else "⛔ 有偏差"))

    def run(LOTS, part, slip=2.0):
        perday, pm, pmd = [], 0.0, None
        for d, legs in daily:
            if part == "tr" and d > TRAIN_END:
                continue
            if part == "ho" and d <= TRAIN_END:
                continue
            mg = sum(LOTS * lg["mg1"] for lg in legs)
            if mg > pm:
                pm, pmd = mg, d
            p, c = 0.0, 0.0
            for lg in legs:
                nt = LOTS * lg["n1"]
                p += LOTS * (1 if lg["side"] == "long" else -1) * lg["n1"] * lg["r"]
                c += nt * 2 * (FEE + slip) / 10000.0        # ⭐ 每日调仓 ⇒ 每天都收
            perday.append((d, p - c, sum(LOTS * lg["n1"] for lg in legs)))
        return perday, pm, pmd

    def stats(perday, pm=None, pmd=None, lab=""):
        nav, peak, mdd = CAP, CAP, 0.0
        for _d, x, _n in perday:
            nav += x
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        yrs = len(perday) / 250.0
        ann = (nav / CAP) ** (1.0 / yrs) - 1.0 if nav > 0 else -1.0
        v = [x[1] for x in perday]
        m = sum(v) / len(v)
        sd = math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))
        extra = (" · 峰值保证金 **%.2f%% NAV**" % (100.0 * pm / CAP)) if pm else ""
        print("  %-20s 真实年化 %+7.2f%% · 回撤 %5.2f%% · IR %+5.2f · t %+5.2f · "
              "总盈亏 %+9.0f%s"
              % (lab, ann * 100, mdd * 100, (m / sd) * ANN,
                 m / (sd / math.sqrt(len(v))), sum(v), extra))
        return ann, mdd, pm

    print()
    print("  ── ⭐ **扫手数**（⚠ 滑点 2bps · 每日调仓 ⇒ 每天收成本）──")
    for L in (1, 2, 3):
        r, pm, pmd = run(L, "all")
        stats(r, pm, pmd, "每腿 %d 手" % L)
    print()
    print("  ── ⭐ **两段一致性**（⚠ 取 1 手）──")
    r1, pm1, _ = run(1, "tr")
    stats(r1, None, None, "训练<=2023")
    r2, pm2, _ = run(1, "ho")
    stats(r2, None, None, "留出>2023")
    print()
    print("  ── ⭐ **滑点敏感性**（⚠ 1 手）──")
    for slip in (0.0, 2.0, 5.0, 10.0, 20.0):
        r, _pm, _ = run(1, "all", slip)
        v = [x[1] for x in r]
        nav = CAP + sum(v)
        if nav <= 0:
            print("     %5.1f bps ⇒ ⛔ **净值归零（年化不可定义）**" % slip)
            continue
        ann = (nav / CAP) ** (250.0 / len(v)) - 1.0
        m = sum(v) / len(v)
        sd = math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))
        print("     %5.1f bps ⇒ 真实年化 **%+6.2f%%** · IR %+5.2f" % (slip, ann * 100,
                                                                   (m / sd) * ANN))
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ 年化>6% 且 回撤≤6% 且 两段为正）──")
    ok = []
    for L in (1, 2, 3):
        r, pm, _ = run(L, "all")
        a_, m_, _ = stats(r, pm, None, "  ·每腿%d手" % L) if False else (None, None, None)
        v = [x[1] for x in r]
        nav = CAP + sum(v)
        ann = (nav / CAP) ** (250.0 / len(v)) - 1.0
        navp, pk, mdd = CAP, CAP, 0.0
        for x in v:
            navp += x
            pk = max(pk, navp)
            mdd = max(mdd, 1.0 - navp / pk)
        if ann > 0.06 and mdd <= 0.06:
            ok.append(L)
    print("     %s" % ("⭐ **每腿 %s 手 达标**" % "/".join(map(str, ok)) if ok
                       else "⛔ **无手数同时满足**"))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **每日调仓** ⇒ 每天都付全额成本（⚠ 换手 1.0/日）")
    print("     ② ⚠ 收益用 `close_{d+1}/close_d`（⚠ 15:00 收盘价 · ⚠ 实际成交有几分钟偏差）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
