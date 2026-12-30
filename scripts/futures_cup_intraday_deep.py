# -*- coding: utf-8 -*-
"""⭐⭐⭐ `intraday_rev` 做深：⚠ 多持有期 + 状态条件 + 波动缩放（⛔ 全报不挑）。

## 为什么做这一件（⚠ 由上一轮的方向性结果推出）
⭐ 上一轮：`intraday_rev`（= −日内收益）留出段**年化 +28.28%**、**但 p=0.076**、
⚠ 且**回撤 21.11%**（⚠ 远超 6% 预算）✓
⇒ ⭐ **单一策略的 21% 回撤 ⇒ 说明它【在某些时期是反向的】** ✓
⇒ ⭐ **那正是"动态调理/状态条件"该解决的问题** ✓

## 本器做三件（⚠ 顺序固定，⛔ 不跳）
### ① 多持有期（⚠ 我立的纪律：**两个以上都要好**才许报）
⚠ H ∈ {1, 2, 3, 5}（⚠ **全报，⛔ 不挑**）✓
### ② ⭐ 状态条件（⚠ 用**可观测**的状态，⛔ 无前视）
⭐ 状态 = **市场日内波动 × 市场隔夜波动**（⚠ 都是当日可得）✓
⚠ 分成 4 个状态格（⚠ 各自等权）⇒ ⭐ **看信号在哪格里最强** ✓
### ③ ⭐ 波动缩放（⚠ 我唯一验证有效的算子）
⭐ 仓位 ∝ `目标波动 ÷ 品种波动` ✓

## ⚠ 预注册判据（⛔ 不改）
⭐ **至少两个 H** 满足 **非重叠 `p<0.05`** ⇒ ⭐ 才许说"值得追" ✓
⚠ 并报**回撤**（⚠ 政策预算 6%）✓
"""
from __future__ import annotations

import argparse
import collections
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
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
FEE_BPS = 0.70
TOPN = 8
HOLDS = [1, 2, 3, 5]
TARGET_VOL = 0.10


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--perm", type=int, default=300)
    ap.add_argument("--train-end", default="2025-01-01")
    ap.add_argument("--min-oi", type=float, default=0.0,
                    help="⭐ 流动性闸：⚠ 只留【主连 OI 中位 ≥ 它】的品种（0=不过滤）")
    a = ap.parse_args()

    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close FROM futures_daily "
        "WHERE trade_date>='2021-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, hi, lo, cl in rows:
        if cl is not None and op is not None and op > 0 and sym.lower() not in deny:
            S.setdefault(sym, []).append((d, op, hi, lo, cl))
    days = sorted({d for s in S.values() for d, *_ in s})
    idx = {sym: {x[0]: i for i, x in enumerate(S[sym])} for sym in S}
    # ⭐ 流动性闸（⚠ 品种层代理：⚠ 主连 OI 中位，⚠ 只用该品种自身历史）
    if a.min_oi > 0:
        import sqlite3 as _s
        c2 = _s.connect(f"file:{DB}?mode=ro", uri=True)
        oirows = list(c2.execute(
            "SELECT symbol, close_oi FROM futures_daily WHERE close_oi IS NOT NULL"))
        c2.close()
        bys = collections.defaultdict(list)
        for sy, o in oirows:
            bys[sy.lower()].append(float(o))
        keep = set()
        for sy, v in bys.items():
            v.sort()
            if v[len(v) // 2] >= a.min_oi:
                keep.add(sy)
        before = len(S)
        S = {k: v for k, v in S.items() if k.lower() in keep}
        print("  ⭐ 流动性闸（OI 中位 ≥ %.0f）：品种 **%d → %d**" % (a.min_oi, before, len(S)))

    # ⭐ 日内 / 隔夜（⚠ 闸 1：剔坏点）
    intra: dict[str, dict[str, float]] = collections.defaultdict(dict)
    n_bad = 0
    for sym, s in S.items():
        for i in range(1, len(s)):
            d, op, _h, _l, cl = s[i]
            pc = s[i - 1][4]
            if not pc or not op:
                continue
            ov = op / pc - 1.0
            it = cl / op - 1.0
            if abs(ov) > 0.12 or abs(it) > 0.12:
                n_bad += 1
                continue
            intra[d][sym] = it
    print("⭐ `intraday_rev` 做深（⚠ 多持有期 + 状态条件 + 波动缩放）")
    print("═" * 92)
    print("  品种 **%d** · 交易日 **%d** · ⚠ 闸 1：剔坏点 **%d**"
          % (len(S), len(days), n_bad))

    # ⭐ 市场状态：⚠ 当日全市场日内波动的**中位数** vs 隔夜波动的中位数
    mkt_intra: dict[str, float] = {}
    mkt_over: dict[str, float] = {}
    for sym, s in S.items():
        for i in range(1, len(s)):
            d, op, _h, _l, cl = s[i]
            pc = s[i - 1][4]
            if not pc or not op:
                continue
            mkt_intra.setdefault(d, 0.0)
            mkt_over.setdefault(d, 0.0)
    acc_i: dict[str, list] = collections.defaultdict(list)
    acc_o: dict[str, list] = collections.defaultdict(list)
    for sym, s in S.items():
        for i in range(1, len(s)):
            d, op, _h, _l, cl = s[i]
            pc = s[i - 1][4]
            if not pc or not op:
                continue
            acc_i[d].append(cl / op - 1.0)
            acc_o[d].append(op / pc - 1.0)
    for d in acc_i:
        vi = sorted(abs(x) for x in acc_i[d])
        vo = sorted(abs(x) for x in acc_o[d])
        mkt_intra[d] = vi[len(vi) // 2] if vi else 0.0
        mkt_over[d] = vo[len(vo) // 2] if vo else 0.0
    mi = sorted(mkt_intra.values())
    mo = sorted(mkt_over.values())
    thr_i = mi[len(mi) // 2] if mi else 0.0
    thr_o = mo[len(mo) // 2] if mo else 0.0
    print("  ⭐ 状态阈值（⚠ 全样本中位，⚠ **含未来** ⇒ ⚠ 如实标为【诊断口径】**）：")
    print("     日内波动中位 **%.3f%%** · 隔夜波动中位 **%.3f%%**"
          % (thr_i * 100, thr_o * 100))

    def fwd(sym, d, h):
        i = idx.get(sym, {}).get(d)
        if i is None or i + h >= len(S[sym]):
            return None
        p0, p1 = S[sym][i][4], S[sym][i + h][4]
        if not p0 or not p1:
            return None
        r = p1 / p0 - 1.0
        return r if abs(r) <= 0.3 else None

    def zs(m):
        if len(m) < 16:
            return {}
        v = list(m.values())
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
        return {k: (x - mu) / sd for k, x in m.items()}

    def run(h: int, state: str, vol_scale: bool):
        """⭐ state ∈ {'all', 'ii', 'io', 'oi', 'oo'}（⚠ 日内高/低 × 隔夜高/低）"""
        vals, dates = [], []
        for d in days:
            hi_i = mkt_intra.get(d, 0.0) > thr_i
            hi_o = mkt_over.get(d, 0.0) > thr_o
            tag = ("i" if hi_i else "o") + ("i" if hi_o else "o")
            if state != "all" and tag != state:
                continue
            z = zs({s: -v for s, v in intra.get(d, {}).items()})
            if len(z) < 2 * TOPN:
                continue
            order = sorted(z, key=lambda s: -z[s])
            def w_of(sym):
                if not vol_scale:
                    return 1.0
                s_ = S[sym]
                i = idx[sym].get(d)
                if i is None or i < 21:
                    return 0.0
                seg = [s_[j][4] / s_[j - 1][4] - 1.0 for j in range(i - 20, i)
                       if s_[j - 1][4]]
                if len(seg) < 10:
                    return 0.0
                mu = sum(seg) / len(seg)
                sd = math.sqrt(sum((x - mu) ** 2 for x in seg) / (len(seg) - 1))
                if sd <= 0:
                    return 0.0
                return min(3.0, (TARGET_VOL / math.sqrt(250)) / sd)
            longs, shorts = order[:TOPN], order[-TOPN:]
            gl = [w_of(s) * r for s in longs for r in [fwd(s, d, h)] if r is not None]
            gs = [w_of(s) * r for s in shorts for r in [fwd(s, d, h)] if r is not None]
            wl = [w_of(s) for s in longs if fwd(s, d, h) is not None]
            ws_ = [w_of(s) for s in shorts if fwd(s, d, h) is not None]
            if not gl or not gs or sum(wl) <= 0 or sum(ws_) <= 0:
                continue
            gross = sum(gl) / sum(wl) - sum(gs) / sum(ws_)
            # ⚠ 成本：⚠ 换手 ≈ 2/H（⚠ H 日持一次）
            cost = (2.0 / h) * 2 * FEE_BPS / 10000.0
            vals.append(gross - cost)
            dates.append(d)
        return vals, dates

    def report(name, vals, dates, h):
        if len(vals) < 30:
            return None
        k0 = next((k for k, d in enumerate(dates) if d > a.train_end), len(dates))
        v = [vals[i] for i in range(k0, len(vals), h)]     # ⭐ 非重叠
        if len(v) < 12:
            return None
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in v:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        ann = nav ** (250.0 / (len(v) * h)) - 1.0
        rng = random.Random(20261007)
        tgt = [abs(x) + (2.0 / h) * 2 * FEE_BPS / 10000.0 for x in v]
        null = []
        for _ in range(a.perm):
            sg = [1.0 if rng.random() < 0.5 else -1.0 for _ in v]
            null.append(sum(s * t for s, t in zip(sg, tgt)) / len(v)
                        - (2.0 / h) * 2 * FEE_BPS / 10000.0)
        p = (sum(1 for x in null if x >= mu) + 1) / (a.perm + 1)
        return {"n": len(v), "mu": mu, "ann": ann, "mdd": mdd, "p": p,
                "t": mu / (sd / math.sqrt(len(v))) if sd > 0 else 0.0}

    print()
    print("  ── ① ⭐ **多持有期**（⚠ 纪律：两个以上都要好才许报）──")
    print("  %-8s %8s %12s %11s %11s %9s %9s"
          % ("H", "观测", "日均(净)", "年化", "最大回撤", "t", "置换 p"))
    print("  " + "─" * 74)
    res = {}
    for h in HOLDS:
        v, dt_ = run(h, "all", False)
        r = report("H%d" % h, v, dt_, h)
        if r is None:
            print("  %-8d ⛔ 样本不足" % h)
            continue
        res[h] = r
        print("  %-8d %8d %11.4f%% %10.2f%% %10.2f%% %+8.2f %8.3f %s"
              % (h, r["n"], r["mu"] * 100, r["ann"] * 100, r["mdd"] * 100,
                 r["t"], r["p"], "✅" if r["p"] < 0.05 else "⛔"))
    sig = [h for h, r in res.items() if r["p"] < 0.05]
    print()
    print("     ⭐ `p<0.05` 的 H：**%s**（%d / %d）"
          % (sig if sig else "⛔ 无", len(sig), len(res)))
    print("     ⭐ **判据（至少两个 H）**：%s"
          % ("✅ **过**" if len(sig) >= 2 else "⛔ **未过**"))

    print()
    print("  ── ② ⭐ 状态条件（⚠ 分 4 格；⚠ 状态阈值用全样本 ⇒ ⚠ 诊断口径）──")
    print("  %-6s %-6s %8s %12s %11s %11s %9s %9s"
          % ("H", "状态", "观测", "日均", "年化", "最大回撤", "t", "p"))
    print("  " + "─" * 80)
    best = None
    for h in (1, 3):
        for st in ("all", "ii", "io", "oi", "oo"):
            v, dt_ = run(h, st, False)
            r = report("s", v, dt_, h)
            if r is None:
                print("  %-6d %-6s ⛔ 样本不足" % (h, st))
                continue
            m = "✅" if r["p"] < 0.05 else "⛔"
            print("  %-6d %-6s %8d %11.4f%% %10.2f%% %10.2f%% %+8.2f %8.3f %s"
                  % (h, st, r["n"], r["mu"] * 100, r["ann"] * 100, r["mdd"] * 100,
                     r["t"], r["p"], m))
            if r["p"] < 0.05 and (best is None or r["t"] > best[2]["t"]):
                best = (h, st, r)

    print()
    print("  ── ③ ⭐ 波动缩放（⚠ 我唯一验证有效的算子）──")
    print("  %-8s %8s %12s %11s %11s %9s %9s"
          % ("H", "观测", "日均", "年化", "最大回撤", "t", "p"))
    print("  " + "─" * 74)
    for h in (1, 3):
        v, dt_ = run(h, "all", True)
        r = report("v", v, dt_, h)
        if r is None:
            print("  %-8d ⛔ 样本不足" % h)
            continue
        print("  %-8d %8d %11.4f%% %10.2f%% %10.2f%% %+8.2f %8.3f %s"
              % (h, r["n"], r["mu"] * 100, r["ann"] * 100, r["mdd"] * 100,
                 r["t"], r["p"], "✅" if r["p"] < 0.05 else "⛔"))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **状态阈值用全样本中位** ⇒ ⭐ 含未来信息 ⇒ ⚠ **只能当诊断**（⛔ 不可部署）")
    print("     ② ⚠ 「日内」= `open→close`（⚠ 含夜盘段）· ⚠ 未做开盘进场的执行仿真")
    print("     ③ ⚠ 成本是**估算**（⚠ 2/H × 双边）⇒ ⚠ 非逐日精确")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
