# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 账户级权益曲线（⚠ 直接算，⛔ 不折算）+ 小名义品种优先。

## 为什么（⚠ 我两次折算都错）
⚠ 我先把"策略收益率"当账户收益率（⛔ 错）⇒ 又说"按保证金折 0.95%"（⛔ 也错，
⭐ 因为**期货盈亏按【名义】计**）⇒ ⭐ **本器【直接】算账户权益** ✓

## ⚠ 口径（⛔ 不改）
⭐ 账户初值 **500 万**（⚠ 比赛虚拟资金）✓
⭐ 每腿 **1 手** ⇒ ⭐ **按真实一手名义算盈亏（元）** ✓
⭐ 日盈亏 = `Σ 方向 × 手数 × 一手名义 × 次日日盘收益 − 成本`（⚠ 单位：元）✓
⭐ 账户收益 = 日盈亏 ÷ **期初净值**（⚠ 复利）✓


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
    print("⭐⭐⭐⭐⭐ 账户级权益曲线（⚠ 直接算 · ⛔ 不折算）")
    print("═" * 104)
    print("  ⭐ 账户初值 **%.0f 元** · 每腿 **1 手** ⇒ ⭐ 按【真实一手名义】算盈亏（元）"
          % CAPITAL)

    # ⭐ 逐日备好腿（⚠ 含一手名义）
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
                px = S[s][IDX[s][d]][4]
                legs.append({"s": s, "side": side, "n1": px * sp["mult"],
                             "m1": px * sp["mult"] * sp["margin_rate"], "r": nxt[s]})
            if not ok:
                break
        if not ok or len(legs) != 2 * TOPN:
            continue
        daily.append((d, legs))
    print("  ⭐ 有效日 **%d**（%s → %s）" % (len(daily), daily[0][0], daily[-1][0]))

    def run(n1_cap=None, slip=2.0):
        nav = CAPITAL
        peak = nav
        mdd = 0.0
        recs = []
        for d, legs0 in daily:
            legs = legs0
            if n1_cap is not None:
                cand = [lg for lg in legs if lg["n1"] <= n1_cap]
                nL = sum(1 for lg in cand if lg["side"] == "long")
                if nL < TOPN or len(cand) - nL < TOPN:
                    recs.append((d, 0.0, 0.0, 0.0, nav))
                    continue
                legs = ([lg for lg in cand if lg["side"] == "long"][:TOPN]
                        + [lg for lg in cand if lg["side"] == "short"][:TOPN])
            pnl = 0.0
            cost = 0.0
            notl = 0.0
            marg = 0.0
            for lg in legs:
                sgn = 1 if lg["side"] == "long" else -1
                pnl += sgn * lg["n1"] * lg["r"]
                cost += lg["n1"] * 2 * (FEE + slip) / 10000.0
                notl += lg["n1"]
                marg += lg["m1"]
            net = pnl - cost
            r = net / nav if nav > 0 else 0.0
            nav += net
            peak = max(peak, nav)
            if peak > 0:
                mdd = max(mdd, 1.0 - nav / peak)
            recs.append((d, r, notl, marg, nav))
        return recs, mdd

    def st(recs, mdd):
        v = [x[1] for x in recs]
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        nav_end = recs[-1][4]
        ann = (nav_end / CAPITAL) ** (250.0 / len(v)) - 1.0 if nav_end > 0 else -1.0
        act = [x for x in recs if x[2] > 0]
        return {"ann": ann, "sd": sd * ANN, "mdd": mdd, "nav_end": nav_end,
                "ir": (mu / sd) * ANN if sd > 1e-12 else 0.0,
                "t": mu / (sd / math.sqrt(len(v))) if sd > 1e-12 else 0.0,
                "n": len(v), "win": sum(1 for x in v if x > 0) / len(v),
                "notl": (sum(x[2] for x in act) / len(act)) if act else 0.0,
                "marg": (sum(x[3] for x in act) / len(act)) if act else 0.0,
                "act": len(act)}

    print()
    print("  ── ① ⭐ **基准（每腿 1 手 · 无过滤 · 滑点 2bps）** ──")
    recs, mdd = run()
    r = st(recs, mdd)
    print("     ⭐ **账户级年化 %+.2f%%** · **账户级最大回撤 %.2f%%** · 波动 %.2f%% · IR %+.2f · t %+.2f"
          % (r["ann"] * 100, r["mdd"] * 100, r["sd"] * 100, r["ir"], r["t"]))
    print("     期末净值 **%.0f 元**（⚠ 初值 %.0f）· 日胜率 %.1f%% · n=%d"
          % (r["nav_end"], CAPITAL, r["win"] * 100, r["n"]))
    print("     平均名义 **%.0f 元**（%.1f%% NAV）· 平均保证金 **%.0f 元**（%.2f%% NAV）"
          % (r["notl"], 100.0 * r["notl"] / CAPITAL, r["marg"], 100.0 * r["marg"] / CAPITAL))
    print()
    print("     ⭐ **逐年（账户级）**：")
    byy = collections.defaultdict(list)
    for x in recs:
        byy[x[0][:4]].append(x)
    npos = 0
    print("     %-6s %7s %12s %11s %9s %13s" % ("年", "观测", "账户年化", "账户回撤", "IR", "期末净值"))
    for y in sorted(byy):
        seg = byy[y]
        base = CAPITAL
        vv = [x[1] for x in seg]
        mu = sum(vv) / len(vv)
        sd = math.sqrt(sum((x - mu) ** 2 for x in vv) / (len(vv) - 1)) if len(vv) > 1 else 0
        n2 = 1.0
        p2 = 1.0
        m2 = 0.0
        for x in vv:
            n2 *= (1 + x)
            p2 = max(p2, n2)
            m2 = max(m2, 1 - n2 / p2)
        ann = (n2 ** (250.0 / len(vv)) - 1.0) if n2 > 0 else -1.0
        if ann > 0:
            npos += 1
        print("     %-6s %7d %+11.2f%% %10.2f%% %+8.2f %13.0f"
              % (y, len(vv), ann * 100, m2 * 100,
                 (mu / sd) * ANN if sd > 0 else 0.0, CAPITAL * n2))
    print("     ⭐ **年度为正 %d / %d**" % (npos, len(byy)))

    print()
    print("  ── ② ⭐⭐ **小名义品种优先**（⚠ 试把账户回撤压到 6%）──")
    print("  %-16s %11s %12s %11s %8s %12s %12s"
          % ("一手名义上限", "账户年化", "**账户回撤**", "IR", "日胜率", "平均名义", "平均保证金"))
    print("  " + "─" * 92)
    best = None
    for cap_ in (50_000, 80_000, 120_000, 200_000, 300_000, None):
        recs2, mdd2 = run(n1_cap=cap_)
        r2 = st(recs2, mdd2)
        lab = ("≤%.0f 万" % (cap_ / 10000)) if cap_ else "无上限"
        ok = r2["mdd"] <= 0.06 and r2["ann"] > 0
        print("  %-16s %+10.2f%% %11.2f%% %+10.2f %7.1f%% %11.0f %12.0f %s"
              % (lab, r2["ann"] * 100, r2["mdd"] * 100, r2["ir"], r2["win"] * 100,
                 r2["notl"], r2["marg"], "⭐" if ok else ""))
        if ok and (best is None or r2["ir"] > best[2]["ir"]):
            best = (lab, recs2, r2)
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ 账户级：年化>6% 且 回撤≤6%）──")
    if best:
        lab, recs2, r2 = best
        print("     ⭐ **%s**：账户年化 **%+.2f%%** · **账户回撤 %.2f%%** · IR %+.2f"
              % (lab, r2["ann"] * 100, r2["mdd"] * 100, r2["ir"]))
    else:
        print("     ⛔ **无上限档同时满足（⚠ 账户年化>6% 且 账户回撤≤6%）**")
        # ⚠ 报最接近
        alls = []
        for cap_ in (50_000, 80_000, 120_000, 200_000, 300_000, None):
            recs2, mdd2 = run(n1_cap=cap_)
            alls.append((("≤%.0f 万" % (cap_ / 10000)) if cap_ else "无上限", st(recs2, mdd2)))
        b2 = min(alls, key=lambda kv: kv[1]["mdd"])
        print("     ⚠ **回撤最低**：%s ⇒ %.2f%%（⚠ 年化 %+.2f%%）"
              % (b2[0], b2[1]["mdd"] * 100, b2[1]["ann"] * 100))
        b3 = max(alls, key=lambda kv: kv[1]["ann"])
        print("     ⚠ **年化最高**：%s ⇒ %+.2f%%（⚠ 回撤 %.2f%%）"
              % (b3[0], b3[1]["ann"] * 100, b3[1]["mdd"] * 100))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **不扣隔夜保证金追缴/强平**（⚠ 已实测保证金仅 3.85% NAV ⇒ 风险低）")
    print("     ② ⚠ 用**主连价格**估一手名义（⚠ 真实合约价略有差）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
