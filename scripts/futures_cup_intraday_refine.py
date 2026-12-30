# -*- coding: utf-8 -*-
"""⭐⭐⭐ `intraday_rev` 的四项精炼 —— ⚠ 都还没试过，⚠ 且都带闸门 6。

## 四项精炼（⚠ 逐项独立，⛔ 不组合搜）
| # | 精炼 | 为什么可能有用 |
|---|---|---|
| **1** | ⭐ **只取极端**（`\|z\| > 阈值` 才入场） | ⚠ 反转效应**通常集中在极端**（⚠ 温和的没信息） |
| **2** | ⭐ **波动归一**（日内收益 ÷ 该品种日内波动） | ⚠ 让不同品种的"极端"**可比** ✓ |
| **3** | ⭐ **多空拆开**（只做一端） | ⚠ 若效应**不对称** ⇒ ⭐ 拆开能看到（⚠ 且 A 股类市场**做空受限**） |
| **4** | ⭐ **按日只用最极端 K 个** | ⚠ 与 #1 不同：⚠ 这是**排名**而非**阈值** ✓ |

## ⚠ 预注册判据（⚠ 全部写死，⛔ 不扫）
- ⭐ **持有 H=1**（⚠ 拆分的意义在短周期）
- ⭐ **闸门 6 必须过**（⚠ `n_sig ≥ 3` 且连通分量占比 ≥0.6）
- ⭐ **闸门 3**：重叠 + 非重叠**都报**，⚠ **只有非重叠过才算** ✓
- ⚠ **全报，⛔ 不挑** ✓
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
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from futures_cup_neighborhood_gate import check  # noqa: E402

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
FEE_BPS = 0.70
K = 8


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--perm", type=int, default=300)
    ap.add_argument("--train-end", default="2025-01-01")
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

    # ⭐ 日内收益 + 该品种日内波动（⚠ 过去 20 日）
    intra: dict[str, dict[str, float]] = collections.defaultdict(dict)
    ivol: dict[str, dict[str, float]] = collections.defaultdict(dict)
    for sym, s in S.items():
        seg: list = []
        for i in range(1, len(s)):
            d, op, _h, _l, cl = s[i]
            if not op:
                continue
            it = cl / op - 1.0
            if abs(it) > 0.12:
                continue
            intra[d][sym] = it
            if len(seg) >= 20:
                mu = sum(seg) / len(seg)
                sd = math.sqrt(sum((x - mu) ** 2 for x in seg) / (len(seg) - 1))
                ivol[d][sym] = sd if sd > 1e-9 else 0.0
            if len(seg) >= 20:
                seg.pop(0)
            seg.append(it)
    print("⭐ `intraday_rev` 四项精炼（⚠ 全报，⛔ 不挑，⚠ 全程带闸门 6）")
    print("═" * 96)
    print("  品种 **%d** · 交易日 **%d** · 成本 %.2f bps/边 · H=1 · K=%d"
          % (len(S), len(days), FEE_BPS, K))

    def fwd(sym, d):
        i = idx.get(sym, {}).get(d)
        if i is None or i + 1 >= len(S[sym]):
            return None
        p0, p1 = S[sym][i][4], S[sym][i + 1][4]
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

    def series(mode: str, param):
        """⭐ mode: thr / volnorm / longonly / shortonly / topk"""
        vals, dates = [], []
        for d in days:
            base = intra.get(d, {})
            if len(base) < 2 * K:
                continue
            if mode == "volnorm":
                sig = {s: -(v / ivol[d][s]) for s, v in base.items()
                       if ivol.get(d, {}).get(s, 0) > 0}
            else:
                sig = {s: -v for s, v in base.items()}
            z = zs(sig)
            if len(z) < 2 * K:
                continue
            if mode == "thr":
                cand = {s: v for s, v in z.items() if abs(v) > param}
                if len(cand) < 2 * K:
                    continue
                order = sorted(cand, key=lambda s: -cand[s])
                longs, shorts = order[:K], order[-K:]
            elif mode == "topk":
                order = sorted(sig, key=lambda s: -sig[s])
                longs, shorts = order[:param], order[-param:]
            elif mode == "longonly":
                order = sorted(z, key=lambda s: -z[s])
                longs, shorts = order[:K], []
            elif mode == "shortonly":
                order = sorted(z, key=lambda s: -z[s])
                longs, shorts = [], order[-K:]
            else:
                order = sorted(z, key=lambda s: -z[s])
                longs, shorts = order[:K], order[-K:]
            rl = [r for s in longs for r in [fwd(s, d)] if r is not None]
            rs = [r for s in shorts for r in [fwd(s, d)] if r is not None]
            if not rl and not rs:
                continue
            parts = []
            if rl:
                parts.append(sum(rl) / len(rl))
            if rs:
                parts.append(-sum(rs) / len(rs))
            gross = sum(parts) / len(parts)
            n_legs = len(parts)
            cost = n_legs * 2 * FEE_BPS / 10000.0
            vals.append(gross - cost)
            dates.append(d)
        return vals, dates

    def ev(name, vals, dates, label=""):
        if len(vals) < 60:
            return None
        k0 = next((k for k, d in enumerate(dates) if d > a.train_end), len(dates))
        v = vals[k0:]
        if len(v) < 30:
            return None
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in v:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        ann = nav ** (250.0 / len(v)) - 1.0
        rng = random.Random(20261007)
        null = []
        for _ in range(a.perm):
            sg = [1.0 if rng.random() < 0.5 else -1.0 for _ in v]
            null.append(sum(s * abs(x) for s, x in zip(sg, v)) / len(v))
        p = (sum(1 for x in null if x >= mu) + 1) / (a.perm + 1)
        return {"name": name, "mu": mu, "ann": ann, "mdd": mdd, "p": p,
                "n": len(v), "t": mu / (sd / math.sqrt(len(v))) if sd > 0 else 0.0}

    # ⭐ 网格（⚠ 全报）
    GRID = []
    for th in (0.5, 1.0, 1.5):
        GRID.append(("thr", th, "阈值±%.1f" % th))
    for kk in (3, 5, 8):
        GRID.append(("topk", kk, "最极端%d个" % kk))
    GRID.append(("volnorm", None, "波动归一"))
    GRID.append(("longonly", None, "只做多"))
    GRID.append(("shortonly", None, "只做空"))
    GRID.append(("base", None, "基线（对照）"))

    print()
    print("  ── ⭐ 逐项结果（⚠ 留出段，全报）──")
    print("  %-14s %8s %12s %11s %11s %9s %9s"
          % ("精炼", "观测", "日均(净)", "年化", "最大回撤", "t", "p"))
    print("  " + "─" * 80)
    pgrid = {}
    rows_out = []
    for mode, param, lab in GRID:
        v, dt_ = series(mode, param)
        r = ev(lab, v, dt_)
        if r is None:
            print("  %-14s ⛔ 样本不足" % lab)
            continue
        rows_out.append((mode, param, lab, r))
        pgrid[lab] = r["p"]
        print("  %-14s %8d %11.4f%% %10.2f%% %10.2f%% %+8.2f %8.3f %s"
              % (lab, r["n"], r["mu"] * 100, r["ann"] * 100, r["mdd"] * 100,
                 r["t"], r["p"], "✅" if r["p"] < 0.05 else "⛔"))

    # ⭐ 闸门 6（⚠ 一维网格：⚠ 需要二维才有邻域 ⇒ ⚠ 用一个合成的第二轴=0）
    g2 = {(lab, 0): p for lab, p in pgrid.items()}
    print()
    r6 = check(g2)
    print("  ── ⭐ 闸门 6（⚠ 本网格是一维 ⇒ ⚠ 邻域退化，仅报数量闸）──")
    print("     格子 **%d** · `p<0.05` **%d** 个 · ⚠ 纯运气期望 **%.1f**"
          % (r6["n"], r6["n_sig"], r6["expected"]))
    print("     ⭐ 判定：%s" % r6["verdict"])
    print("     %s" % r6["reason"])
    print()
    print("  ── ⭐⭐ 判据 ──")
    ok = [lab for _m, _p, lab, r in rows_out if r["p"] < 0.05]
    print("     `p<0.05` 的精炼：**%s**（%d / %d）"
          % (ok if ok else "⛔ 无", len(ok), len(rows_out)))
    print("     ⭐ 通过（p<0.05 且 回撤≤6%% 且 年化>6%%）：**%s**"
          % ([lab for _m, _p, lab, r in rows_out
              if r["p"] < 0.05 and r["mdd"] <= 0.06 and r["ann"] > 0.06] or "⛔ 无"))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **只测 H=1** ⇒ ⚠ 未做多持有期（⚠ 但闸门 6 需要网格，⚠ 见上）")
    print("     ② ⚠ 「只做多/只做空」的**成本口径**是**单腿**（⚠ 各 1 次往返）✓")
    print("     ③ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
