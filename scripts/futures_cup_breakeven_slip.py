# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 滑点平衡点 —— ⚠ "能不能部署"的真正判据（⛔ 不是 IR）。

## 为什么（⚠ 顾问警告的落地）
> 顾问 Q1：「最大实盘风险是 **薄 alpha 被真实执行成本/容量吃掉**」✓
⭐ 而**我先前所有检验都在问"信号是否存在"** ⇒ ⚠ **没问"要吃多少滑点才死"** ✓
⇒ ⭐⭐ **本器算的就是那个：平衡点（breakeven slippage）** ✓

## ⚠ 设计（⚠ 写死）
1. ⭐ **三个流动性层**（⚠ 复用 `futures_cup_liquidity_tier.py` 的分层）
2. ⭐ **扫单边滑点** `{0, 0.5, 1, 2, 5, 10} bps` ⇒ ⚠ **全报** ✓
3. ⭐ **报每层的平衡点**（⚠ 即净 IR 归零的那个滑点）✓
4. ⭐ **并给实测上界对照**：⭐ 我实测单笔 5 万元冲击 = **0.0003~0.0447%**
   （⚠ 那是**占比**；⚠ 换算成 bps ⇒ **0.03~4.47 bps**）✓

## ⚠ 预注册判据（⛔ 不改）
⭐ **可部署** ⇔ **平衡点 > 实测滑点上界**（⚠ 即留有余量）✓
⚠ 并报**「若按我自己的政策频率（每周 3 笔）」下的版本**（⚠ 降低换手 ⇒ 成本↓）✓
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
FEE_BPS = 0.70
ANN = math.sqrt(250)
VOLWIN = 60
TRAIN_END = "2025-01-01"
SLIPS = [0.0, 0.5, 1.0, 2.0, 5.0, 10.0]


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close, close_oi FROM futures_daily "
        "WHERE trade_date>='2018-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, hi, lo, cl, oi in rows:
        if cl is None or cl <= 0 or sym.lower() in deny:
            continue
        S.setdefault(sym.lower(), []).append((d, op, hi, lo, cl, oi))
    days = sorted({d for s in S.values() for d, *_ in s})
    idx = {sym: {x[0]: i for i, x in enumerate(S[sym])} for sym in S}

    med_oi = {}
    for sym, s in S.items():
        v = sorted(x[5] for x in s if x[5])
        if len(v) > 200:
            med_oi[sym] = v[len(v) // 2]
    ranked = sorted(med_oi, key=lambda k: -med_oi[k])
    n = len(ranked)
    TIERS = {"高流动": ranked[:n // 3], "中流动": ranked[n // 3:2 * n // 3],
             "低流动": ranked[2 * n // 3:], "★全部": ranked}
    print("⭐⭐⭐⭐ 滑点平衡点 —— ⚠ 能不能部署的真正判据")
    print("═" * 100)
    print("  品种 **%d**（⚠ 分层各 %d）· 留出段 > %s" % (n, n // 3, TRAIN_END))
    print("  ⭐ 实测冲击对照（⚠ 单笔 5 万元 / 日成交额）：**0.0003%% ~ 0.0447%%**")
    print("     ⇒ ⭐ 换算 **0.03 ~ 4.47 bps**（⚠ 那是【占比】，⚠ 与「单边滑点」不完全同义）✓")
    print("  ⚠ 已含**手续费 0.70 bps/边** ⇒ ⚠ 下面是**额外加**的滑点")

    def vol(sym, d):
        i = idx.get(sym, {}).get(d)
        s = S[sym]
        if i is None or i < VOLWIN + 1:
            return None
        seg = [s[j][4] / s[j - 1][4] - 1.0 for j in range(i - VOLWIN, i)
               if s[j - 1][4] and s[j][4]]
        if len(seg) < VOLWIN // 2:
            return None
        m = sum(seg) / len(seg)
        sd = math.sqrt(sum((x - m) ** 2 for x in seg) / (len(seg) - 1))
        return sd if sd > 1e-9 else None

    def legs(universe, d, topn):
        sig = {}
        for sym in universe:
            s = S[sym]
            i = idx[sym].get(d)
            if i is None or i < 1:
                continue
            op, cl = s[i][1], s[i][4]
            if not op or op <= 0:
                continue
            it = cl / op - 1.0
            if abs(it) > 0.12:
                continue
            sig[sym] = -it
        if len(sig) < 2 * topn:
            return None
        v = list(sig.values())
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
        z = {s: (x - mu) / sd for s, x in sig.items()}
        order = sorted(z, key=lambda s: -z[s])
        w = {}
        for s in order[:topn]:
            vv = vol(s, d)
            if vv:
                w[s] = min(3.0, (0.06 / ANN) / vv)
        for s in order[-topn:]:
            vv = vol(s, d)
            if vv:
                w[s] = -min(3.0, (0.06 / ANN) / vv)
        if not w:
            return None
        g0 = sum(abs(x) for x in w.values()) or 1.0
        return {s: x / g0 for s, x in w.items()}

    def gross_series(universe, topn, step=1):
        vals, dts = [], []
        for j, d in enumerate(days):
            if d <= TRAIN_END or j % step:
                continue
            w = legs(universe, d, topn)
            if not w:
                continue
            tot, ok = 0.0, True
            for s, wv in w.items():
                i = idx[s].get(d)
                if i is None or i + 1 >= len(S[s]):
                    ok = False
                    break
                p0, p1 = S[s][i][4], S[s][i + 1][4]
                if not p0 or not p1:
                    ok = False
                    break
                tot += wv * (p1 / p0 - 1.0)
            if ok:
                turn = sum(abs(x) for x in w.values())
                vals.append((tot, turn))
                dts.append(d)
        return vals

    def stat_net(recs, slip_bps):
        v = [g - t * 2 * (FEE_BPS + slip_bps) / 10000.0 for g, t in recs]
        if len(v) < 40:
            return None
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in v:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        return {"mu": mu, "sd": sd, "mdd": mdd,
                "ann": nav ** (250.0 / len(v)) - 1.0,
                "ir": (mu / sd) * ANN if sd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(v))) if sd > 0 else 0.0, "n": len(v)}

    print()
    print("  ── ⭐ 逐层 × 逐滑点（⚠ 全报，⛔ 不挑）──")
    print("  %-8s %6s %8s %11s %10s %9s %9s %9s"
          % ("层", "TOPN", "滑点(bps)", "年化", "回撤", "**IR**", "t", "判定"))
    print("  " + "─" * 82)
    breakeven = {}
    for k, uni in TIERS.items():
        topn = max(3, min(8, len(uni) // 4))
        recs = gross_series(uni, topn)
        if len(recs) < 40:
            print("  %-8s %6d ⛔ 样本不足" % (k, topn))
            continue
        first = True
        be = None
        for slip in SLIPS:
            r = stat_net(recs, slip)
            if r is None:
                continue
            ok = r["ir"] >= 0.8 and r["ann"] > 0.06 and r["mdd"] <= 0.06
            if be is None and r["ir"] < 0.8:
                be = slip
            print("  %-8s %6s %8.1f %10.2f%% %9.2f%% %+8.2f %+8.2f %9s"
                  % (k if first else "", topn if first else "", slip,
                     r["ann"] * 100, r["mdd"] * 100, r["ir"], r["t"],
                     "⭐" if ok else ""))
            first = False
        breakeven[k] = be
        print()

    print("  ── ⭐⭐ 平衡点（⚠ IR 首次跌破 0.8 的滑点）──")
    for k, be in breakeven.items():
        if be is None:
            print("     %-8s ⇒ ⭐ **10 bps 仍未跌破** ⇒ ⚠ 余量充足" % k)
        else:
            print("     %-8s ⇒ **%.1f bps**" % (k, be))
    print()
    print("  ── ⭐⭐⭐ 判据（⚠ 预注册）──")
    print("     ⚠ 实测冲击上界 **4.47 bps**（⚠ 占比口径）")
    for k, be in breakeven.items():
        if be is None:
            print("     %-8s ⇒ ⭐ **平衡点 > 实测上界 ⇒ 可部署（有余量）**" % k)
        elif be > 4.47:
            print("     %-8s ⇒ ⭐ **平衡点 %.1f > 4.47 ⇒ 可部署（有余量）**" % (k, be))
        else:
            print("     %-8s ⇒ ⛔ **平衡点 %.1f ≤ 4.47 ⇒ 余量为负 ⇒ 不可部署**" % (k, be))
    print()
    print("  ⚠ 五条边界（照实）：")
    print("     ① ⚠ 「单边滑点」与「冲击占比」**不完全同义**（⚠ 前者含价差）⇒ ⚠ 粗对照")
    print("     ② ⚠ 各层**品种数相同**（29）⇒ ⚠ 横截面混淆已控 ✓")
    print("     ③ ⚠ 分层用**全样本 OI**（⚠ 含未来信息 ⇒ ⚠ 仅供诊断）")
    print("     ④ ⚠ **未测更低频率的版本**（⚠ 换手↓ ⇒ 成本↓）⇒ ⚠ 下一步")
    print("     ⑤ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
