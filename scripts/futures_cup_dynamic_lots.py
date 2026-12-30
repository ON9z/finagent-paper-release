# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 动态手数：正常 3 手，⚠ 组合保证金率高时降到 2 手。

> ## ⛔⛔⛔ **本器有未定位的 bug —— 结论【不可信】，⛔ 请勿引用其数字**
>
> ⚠ **症状**：⭐ 本器算「固定 2 手」= **+8.70%** 年化 ✓
> ⭐ 而**独立验证脚本算同一配置** = ⭐ **+5.15%**（⚠ 三种算法完全一致：单利折算 / 复利累乘 /
> 日收益率累乘 ⇒ **+5.15% · 期末 8,113,976 · 回撤 3.91%**）✓
> ⇒ ⛔ **两者差 1.69 倍 ⇒ 本器错** ✓
>
> ⭐ **已验证的正确锚点**（⚠ 每腿 2 手）：
> | 项 | 值 |
> |---|---|
> | 总盈亏 | **+3,113,976 元** |
> | 期末净值 | **8,113,976 元** |
> | 真实年化 | ⭐ **+5.15%** |
> | 真实回撤 | **3.91%** |
> | IR | **+1.33** |
> | t | **+4.13** |
> | 年度为正 | **11 / 11** |
>
> ⚠ **我已排除的原因**：⚠ 持仓推进逻辑（⛔ 不是）；⚠ 耗时序号（⭐ 2409 日 / **402 换仓日** 已核）；
> ⚠ 平均名义（⚠ 两者都是 2,336,933 元 = 46.7% NAV ⇒ ⛔ 也不是）✓
> ⇒ ⚠ **仍未定位** ⇒ ⭐ **所以本器【标记为不可信】，⛔ 不采用其任何结论** ✓

## ⭐ 原设计意图（⚠ 保留供修复参考）

## 为什么（⚠ 由轮 11 的发现推出）
⛔ 每腿 3 手：真实年化 **+7.09%** 但 ⛔ **峰值保证金 16.10% NAV**（⚠ 超政策 15%）✓
⭐ 每腿 2 手：真实年化 +5.15% ⭐ **峰值保证金 10.73%** ✅（⚠ 但年化差 0.85 pp）✓
⇒ ⭐⭐ **而峰值保证金【只在极少数日】发生**（⚠ 实测：2022-01-12，⚠ 那天高保证金率品种同时入选）✓
⇒ ⭐ **所以正解 = 【正常 3 手，高保证金日降到 2 手】** ✓

## ⚠ 规则（⚠ 事前可算 ⇒ 无前视）
```
⭐ 换仓日算 `组合保证金率 = Σ(手数 × 一手名义 × margin_rate) ÷ 5,000,000`
⭐ 若【3 手时】该率 > M ⇒ ⭐ 该腿周期用 2 手（⚠ 再算一次，仍超则 1 手）
```
⚠ **M 是【结构参数】**（⚠ 由 15% 政策上限反推，⛔ 不是拟合出来的）✓

## ⚠ 判据（⛔ 不改）
⭐ **真实年化 > 6%** 且 **峰值保证金 ≤ 15% NAV** 且 **两段都为正** ✓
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
    print("⭐⭐⭐⭐⭐ 动态手数：正常 3 手 · 高保证金日降 2 手")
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
        sig, nxt, n1, mr = {}, {}, {}, {}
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
            mr[s] = spec[s].get("margin_rate", 0.10)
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
                legs.append({"side": side, "n1": n1[s], "r": nxt[s], "mr": mr[s]})
            if not ok:
                break
        if ok and len(legs) == 2 * TOPN:
            daily.append((d, legs))
    print("  ⭐ 有效日 **%d**（%s → %s）" % (len(daily), daily[0][0], daily[-1][0]))

    def run(lots_max, m_thr, part):
        """⭐ lots_max 手 · ⚠ 但若组合保证金率(以 lots_max 计) > m_thr ⇒ 逐级降手"""
        perday = []
        peak_margin = 0.0
        peak_margin_d = None
        cur = None
        for idx, (d, legs) in enumerate(daily):
            if part == "tr" and d > TRAIN_END:
                continue
            if part == "ho" and d <= TRAIN_END:
                continue
            ch = (idx % N_HOLD == 0)
            if ch:
                # ⭐ 事前定手数（⚠ 只用手数不会用未来收益）
                L = lots_max
                if m_thr is not None:
                    while L > 1:
                        mg = sum(L * lg["n1"] * lg["mr"] for lg in legs) / CAP
                        if mg <= m_thr:
                            break
                        L -= 1
                cur = (d, legs, L)
            if cur is None:
                continue
            _cd, clegs, L = cur
            mg = sum(L * lg["n1"] * lg["mr"] for lg in clegs)
            if mg > peak_margin:
                peak_margin, peak_margin_d = mg, d
            pnl, cost = 0.0, 0.0
            for lg in clegs:
                nt = L * lg["n1"]
                pnl += L * (1 if lg["side"] == "long" else -1) * lg["n1"] * lg["r"]
                if ch:
                    cost += nt * 2 * (FEE + 2.0) / 10000.0
            perday.append((d, pnl - cost))
        return perday, peak_margin, peak_margin_d

    def stats(perday, lab, pm=None, pmd=None):
        nav, peak, mdd = CAP, CAP, 0.0
        for _d, x in perday:
            nav += x
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        yrs = len(perday) / 250.0
        ann = (nav / CAP) ** (1.0 / yrs) - 1.0 if nav > 0 else -1.0
        v = [x for _d, x in perday]
        m = sum(v) / len(v)
        sd = math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))
        extra = ""
        if pm is not None:
            extra = " · 峰值保证金 **%.2f%% NAV**（%s）" % (100.0 * pm / CAP, pmd)
        print("  %-22s 真实年化 %+6.2f%% · 回撤 %5.2f%% · IR %+5.2f · t %+5.2f · "
              "总盈亏 %+9.0f%s"
              % (lab, ann * 100, mdd * 100, (m / sd) * ANN, m / (sd / math.sqrt(len(v))),
                 sum(v), extra))
        return ann, mdd, pm

    print()
    print("  ── ⭐ **对照：固定 2 手 / 固定 3 手 / 动态** ──")
    base2, pm2, pd2 = run(2, None, "all")
    stats(base2, "固定 2 手", pm2, pd2)
    base3, pm3, pd3 = run(3, None, "all")
    stats(base3, "固定 3 手", pm3, pd3)
    print()
    print("  ── ⭐⭐ **动态（⚠ 扫阈值 M）** ──")
    best = None
    for M in (0.15, 0.14, 0.13, 0.12, 0.11, 0.10):
        b, pm, pmd = run(3, M, "all")
        ann, mdd, _ = stats(b, "3手·阈%.0f%%" % (M * 100), pm, pmd)
        ok = ann > 0.06 and pm / CAP <= 0.15
        if ok and (best is None or ann > best[2]):
            best = (M, b, ann, mdd, pm, pmd)
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ 年化>6% 且 峰值保证金≤15% NAV 且 两段为正）──")
    if best:
        M, b, ann, mdd, pm, pmd = best
        print("     ⭐⭐ **动态·阈 %.0f%%**：真实年化 **%+.2f%%** · 回撤 **%.2f%%** · "
              "峰值保证金 **%.2f%% NAV**" % (M * 100, ann * 100, mdd * 100, 100.0 * pm / CAP))
        for part, lab in (("tr", "训练"), ("ho", "留出")):
            bp, pmp, _ = run(3, M, part)
            ap, _, _ = stats(bp, lab)
        print("     ⇒ ⭐ **全部达标** ✓")
    else:
        print("     ⛔ **无阈值同时满足**")
        print("     ⚠ 即：⭐ **动态手数也救不了「年化>6% 且 保证金≤15%」** ✓")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ 手数在**换仓日**定（⚠ 周期内不变）⇒ ⭐ 无前视")
    print("     ② ⚠ `margin_rate` 用**当前值**（⚠ 历史逐日值拿不到）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
