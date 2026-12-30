# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 每腿 1 手 · 真实回撤 + 降暴露的替代手段。

## 为什么（⚠ 由上一轮推出）
⛔ **整数手约束把"暴露择时"堵了**（⚠ 每腿 1 手是最小单位 ⇒ ⛔ 无法调阶梯）⇒
⭐ 而**回撤占评分 20%** ⇒ ⚠ **必须有替代手段** ✓

## ⚠ 四个替代手段（⚠ 全报，⛔ 不挑）
| # | 手段 | 规则 |
|---|---|---|
| **1** | ⭐ **只用【小名义】品种**（⚠ 一手名义 ≤20 万） | ⚠ 直接压低组合规模 |
| **2** | ⭐ **手数取整方向**（⚠ `floor` 而非 `round`） | ⚠ 顺势压规模 |
| **3** | ⭐ **回撤刹车**（⚠ 组合回撤 >x% ⇒ 只做半个组合） | ⚠ 动态 |
| **4** | ⭐ **波动过滤**（⚠ 事前波动 >y% ⇒ 空仓） | ⚠ 动态 |

## ⚠ 判据（⛔ 不改）
⭐ **回撤 ≤6%** 且 **年化 >0** 且 **两段都为正** ✓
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
ANN = math.sqrt(250)
TOPN = 8
CAPITAL = 5_000_000.0
FEE = 0.70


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
    print("⭐⭐⭐⭐⭐ 每腿 1 手 · 真实回撤 + 降暴露的替代手段")
    print("═" * 106)

    # ⭐ 逐日选腿（⚠ 只保留可解析一手名义的）
    daysel = []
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
        if len(sig) < 2 * TOPN:
            continue
        v = list(sig.values())
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
        z = {s: (x - mu) / sd for s, x in sig.items()}
        order = sorted(z, key=lambda s: -z[s])
        legs = []
        ok = True
        for side, names in (("long", order[:TOPN]), ("short", order[-TOPN:])):
            for s in names:
                sp = spec.get(s)
                if not sp or not sp.get("mult"):
                    ok = False
                    break
                n1 = S[s][IDX[s][d]][4] * sp["mult"]
                legs.append({"s": s, "side": side, "n1": n1, "r": nxt[s],
                             "m1": n1 * sp["margin_rate"]})
            if not ok:
                break
        if not ok or len(legs) != 2 * TOPN:
            continue
        daysel.append((d, legs))
    print("  ⭐ 有效日 **%d**（%s → %s）" % (len(daysel), daysel[0][0], daysel[-1][0]))

    def build(mode, cap_n1=None, floor=False, dd_brake=None, vol_filter=None):
        """⭐ 返回逐日 (日期, 收益, 名义, 保证金)"""
        out, nav, peak, hist = [], 1.0, 1.0, []
        for d, legs0 in daysel:
            legs = legs0
            # ⭐ 手段 1：只用小名义品种
            if cap_n1 is not None:
                cand = [lg for lg in legs if lg["n1"] <= cap_n1]
                # ⚠ 需保持多空腿数 ⇒ 若一侧不足则跳过该日
                nL = sum(1 for lg in cand if lg["side"] == "long")
                if nL < TOPN or len(cand) - nL < TOPN:
                    continue
                legs = cand[:TOPN] + [lg for lg in cand if lg["side"] == "short"][:TOPN]
            # ⭐ 手段 4：波动过滤（⚠ 事前 = 过去 20 日组合收益 sd）
            if vol_filter is not None:
                if len(hist) >= 20:
                    m = sum(hist[-20:]) / 20
                    s_ = math.sqrt(sum((x - m) ** 2 for x in hist[-20:]) / 19)
                    if s_ * ANN > vol_filter:
                        out.append((d, 0.0, 0.0, 0.0))
                        hist.append(0.0)
                        continue
            # ⭐ 手段 3：回撤刹车（⚠ 只做半个组合）
            half = False
            if dd_brake is not None and peak > 0:
                if 1.0 - nav / peak > dd_brake:
                    half = True
            pnl, cost, notl, marg = 0.0, 0.0, 0.0, 0.0
            for lg in legs:
                w = 1.0
                if half:
                    w = 0.5
                lots = w
                if floor and lots < 1:
                    lots = 0.0
                nt = lots * lg["n1"]
                pnl += (1 if lg["side"] == "long" else -1) * nt * lg["r"]
                cost += nt * 2 * (FEE + 2.0) / 10000.0
                notl += nt
                marg += lots * lg["m1"]
            r = (pnl - cost) / CAPITAL
            out.append((d, r, notl, marg))
            nav *= (1 + r)
            peak = max(peak, nav)
            hist.append(r)
        return out

    def st(pairs):
        v = [x[1] for x in pairs if x[1] != 0.0 or True]
        v = [x[1] for x in pairs]
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in v:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        return {"ann": (nav ** (250.0 / len(v)) - 1.0) if nav > 0 else -1.0,
                "sd": sd * ANN, "mdd": min(mdd, 1.0),
                "ir": (mu / sd) * ANN if sd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(v))) if len(v) > 1 else 0.0,
                "n": len(v), "win": sum(1 for x in v if x > 0) / len(v),
                "notl": sum(x[2] for x in pairs) / len(pairs),
                "marg": sum(x[3] for x in pairs) / len(pairs)}

    print()
    print("  ── ⭐ **基准：每腿 1 手（⚠ 无任何手段）** ──")
    base = build("base")
    rb = st(base)
    print("     年化 **%+.2f%%** · 波动 **%.2f%%** · **回撤 %.2f%%** · IR %+.2f · t %+.2f · 日胜率 %.1f%%"
          % (rb["ann"] * 100, rb["sd"] * 100, rb["mdd"] * 100, rb["ir"], rb["t"], rb["win"] * 100))
    print("     平均名义 **%.0f 元**（%.1f%% NAV）· 平均保证金 **%.0f 元**（%.2f%% NAV）"
          % (rb["notl"], 100.0 * rb["notl"] / CAPITAL, rb["marg"], 100.0 * rb["marg"] / CAPITAL))
    tr = [x for x in base if x[0] <= "2023-12-31"]
    ho = [x for x in base if x[0] > "2023-12-31"]
    if tr and ho:
        print("     ⭐ 训练段 年化 %+.2f%% / 回撤 %.2f%% / IR %+.2f · 留出段 年化 %+.2f%% / 回撤 %.2f%% / IR %+.2f"
              % (st(tr)["ann"] * 100, st(tr)["mdd"] * 100, st(tr)["ir"],
                 st(ho)["ann"] * 100, st(ho)["mdd"] * 100, st(ho)["ir"]))

    print()
    print("  ── ⭐ **四个替代手段**（⚠ 全报）──")
    print("  %-34s %10s %9s %9s %8s %9s %10s"
          % ("手段", "年化", "波动", "**回撤**", "IR", "日胜率", "平均名义%NAV"))
    print("  " + "─" * 92)
    cands = [("基准（每腿1手）", {}),
             ("① 只用小名义 ≤30万", {"cap_n1": 300_000}),
             ("① 只用小名义 ≤20万", {"cap_n1": 200_000}),
             ("① 只用小名义 ≤10万", {"cap_n1": 100_000}),
             ("③ 回撤刹车 2%", {"dd_brake": 0.02}),
             ("③ 回撤刹车 4%", {"dd_brake": 0.04}),
             ("③ 回撤刹车 6%", {"dd_brake": 0.06}),
             ("④ 波动过滤 25%", {"vol_filter": 0.25}),
             ("④ 波动过滤 35%", {"vol_filter": 0.35}),
             ("① ≤20万 + ③ 2%", {"cap_n1": 200_000, "dd_brake": 0.02}),
             ("① ≤20万 + ④ 25%", {"cap_n1": 200_000, "vol_filter": 0.25})]
    out = {}
    for lab, kw in cands:
        full = build("m", **kw)
        if len(full) < 100:
            print("  %-34s ⛔ 样本不足" % lab)
            continue
        r = st(full)
        out[lab] = (full, r)
        flag = "⭐" if (r["mdd"] <= 0.06 and r["ann"] > 0) else ""
        print("  %-34s %+9.2f%% %8.2f%% %8.2f%% %+7.2f %8.1f%% %9.1f%% %s"
              % (lab, r["ann"] * 100, r["sd"] * 100, r["mdd"] * 100, r["ir"],
                 r["win"] * 100, 100.0 * r["notl"] / CAPITAL, flag))
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ 回撤≤6% 且 年化>0 且 两段都为正）──")
    good = []
    for lab, (full, r) in out.items():
        tr = [x for x in full if x[0] <= "2023-12-31"]
        ho = [x for x in full if x[0] > "2023-12-31"]
        if len(tr) < 100 or len(ho) < 100:
            continue
        at, ah = st(tr), st(ho)
        if r["mdd"] <= 0.06 and r["ann"] > 0 and at["ann"] > 0 and ah["ann"] > 0:
            good.append((lab, r, at, ah))
    if good:
        for lab, r, at, ah in good:
            print("     ⭐ **%s**：年化 %+.2f%% · **回撤 %.2f%%** · IR %+.2f"
                  % (lab, r["ann"] * 100, r["mdd"] * 100, r["ir"]))
            print("        训练 年化 %+.2f%%/回撤 %.2f%% · 留出 年化 %+.2f%%/回撤 %.2f%%"
                  % (at["ann"] * 100, at["mdd"] * 100, ah["ann"] * 100, ah["mdd"] * 100))
    else:
        print("     ⛔ **无手段同时满足**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ 「只用小名义」需**两侧都有足够腿**（⚠ 否则跳过该日）")
    print("     ② ⚠ 回撤刹车用**组合自身净值**（⚠ 无前视 ✓）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
