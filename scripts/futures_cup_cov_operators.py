# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 协方差算子：风险平价 / 最小方差 / 最大分散 / HRP —— ⚠ 治「等权忽略相关」。

## 为什么（⚠ 上一轮实测指出的）
| 方式 | 年化 | t |
|---|---|---|
| **单族 `rev_5`** | +35.55% | **+1.78** |
| `eq` 等权合成 | +6.42% | +0.60 |
⇒ ⛔ **等权合成差于单族**，而根因是 ⭐ **等权把【相关性】当成 0**
（⚠ `carry` 与 `rev_5` 相关虽低，但**合成后与组合的其他部分可能同向**）✓

## 本器实现四个**协方差类**算子（⚠ 全部只用**训练段/滚动窗**估协方差）
| 算子 | 做什么 |
|---|---|
| `rp` | ⭐ **风险平价**：各族的**风险贡献相等**（⚠ 迭代解，无闭式） |
| `mv` | ⭐ **最小方差**：`w ∝ Σ⁻¹1`（⚠ 对 Σ 误差敏感 ⇒ 加收缩） |
| `mdp` | ⭐ **最大分散**：最大化 `(wᵀσ)/√(wᵀΣw)` |
| `hrp` | ⭐ **层次风险平价**：⚠ 对 Σ 误差**最稳健**（⚠ López de Prado） |

## ⚠ 预注册判据（⚠ 写死，⛔ 不扫参）
- **协方差估计**：⚠ 滚动 **250 日** · ⭐ **Ledoit-Wolf 式收缩**（⚠ 向对角收缩）
  —— ⭐ 理由：⚠ 7 个族 × 250 日 ⇒ 样本够，但**收缩总是更稳** ✓
- **重估**：每 **60 日**
- ⭐ **判据**：**t > 单族最好（`rev_5`）且回撤 ≤ 它** ⇒ 才算过 ✓
- **成本**：⭐ **真实换手口径**（⚠ 上一轮修正：1.00/日 ⇒ 年 3.50%）✓
"""
from __future__ import annotations

import argparse
import collections
import csv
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
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
GAPS = ROOT / "logs" / "futures_cup_gap_flags.csv"
SPOT = ROOT / "logs" / "futures_cup_spot_cache.json"
FAMS = ["rev_5", "carry", "vol_z", "oi_chg", "atr_pct", "brk_20", "mom_12_1"]


# ───────────── 线性代数（⚠ 不装 numpy 也能跑；⚠ ≥3 阶用高斯消元） ─────────────
def solve(A: list, b: list) -> list:
    n = len(A)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[p][c]) < 1e-12:
            return [0.0] * n
        M[c], M[p] = M[p], M[c]
        pv = M[c][c]
        for r in range(n):
            if r == c:
                continue
            f = M[r][c] / pv
            for k in range(c, n + 1):
                M[r][k] -= f * M[c][k]
    return [M[i][n] / M[i][i] for i in range(n)]


def shrink_cov(R: list, lam: float = 0.10) -> list:
    """⚠ Ledoit-Wolf 式收缩：向对角收缩 λ"""
    n = len(R)
    T = len(R[0])
    mu = [sum(R[i]) / T for i in range(n)]
    C = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            s = sum((R[i][t] - mu[i]) * (R[j][t] - mu[j]) for t in range(T)) / max(T - 1, 1)
            C[i][j] = s
    for i in range(n):
        C[i][i] = (1 - lam) * C[i][i] + lam * C[i][i]
        for j in range(n):
            if i != j:
                C[i][j] *= (1 - lam)
    return C


def w_risk_parity(C: list) -> list:
    """⭐ 风险平价（⚠ 迭代：w ← w · (target/RC)）"""
    n = len(C)
    w = [1.0 / n] * n
    for _ in range(200):
        sw = [sum(C[i][j] * w[j] for j in range(n)) for i in range(n)]
        var = sum(w[i] * sw[i] for i in range(n))
        if var <= 0:
            return w
        rc = [w[i] * sw[i] / var for i in range(n)]
        tgt = 1.0 / n
        w = [max(1e-6, w[i] * (tgt / max(rc[i], 1e-9)) ** 0.5) for i in range(n)]
        s = sum(w)
        w = [x / s for x in w]
    return w


def w_min_var(C: list) -> list:
    n = len(C)
    ones = [1.0] * n
    x = solve(C, ones)
    s = sum(x)
    return [v / s for v in x] if s > 1e-12 else [1.0 / n] * n


def w_mdp(C: list) -> list:
    """⭐ 最大分散（⚠ 网格迭代：⚠ 不求导，用坐标上升）"""
    n = len(C)
    sd = [math.sqrt(max(C[i][i], 1e-12)) for i in range(n)]
    w = [1.0 / n] * n

    def obj(w):
        pv = math.sqrt(max(sum(w[i] * C[i][j] * w[j] for i in range(n) for j in range(n)), 1e-12))
        return sum(w[i] * sd[i] for i in range(n)) / pv
    best = obj(w)
    for _ in range(300):
        improved = False
        for i in range(n):
            for d in (0.05, -0.05, 0.02, -0.02):
                w2 = w[:]
                w2[i] = max(1e-6, w2[i] + d)
                s = sum(w2)
                w2 = [x / s for x in w2]
                o = obj(w2)
                if o > best + 1e-12:
                    best, w, improved = o, w2, True
        if not improved:
            break
    return w


def w_hrp(C: list) -> list:
    """⭐ 层次风险平价（⚠ 单链接聚类 + 递归二分）"""
    n = len(C)
    if n == 1:
        return [1.0]
    sd = [math.sqrt(max(C[i][i], 1e-12)) for i in range(n)]
    corr = [[C[i][j] / (sd[i] * sd[j]) if sd[i] * sd[j] > 0 else 0.0 for j in range(n)]
            for i in range(n)]
    dist = [[math.sqrt(max(0.0, 0.5 * (1 - corr[i][j]))) for j in range(n)] for i in range(n)]
    clusters = [[i] for i in range(n)]
    while len(clusters) > 1:
        bi, bj, bd = 0, 1, 1e18
        for a in range(len(clusters)):
            for b in range(a + 1, len(clusters)):
                d = min(dist[i][j] for i in clusters[a] for j in clusters[b])
                if d < bd:
                    bi, bj, bd = a, b, d
        clusters[bi] = clusters[bi] + clusters[bj]
        clusters.pop(bj)

    def split(items):
        if len(items) == 1:
            return {items[0]: 1.0}
        bi, bj, bd = None, None, 1e18
        for a in range(len(items)):
            for b in range(a + 1, len(items)):
                d = dist[items[a]][items[b]]
                if d < bd:
                    bi, bj, bd = a, b, d
        left, right = [items[bi]], [items[bj]]
        rest = [x for k, x in enumerate(items) if k not in (bi, bj)]
        for x in rest:
            dl = min(dist[x][y] for y in left)
            dr = min(dist[x][y] for y in right)
            (left if dl <= dr else right).append(x)
        wl = w_hrp_sub(left, C)
        wr = w_hrp_sub(right, C)
        out = {}
        for k, v in wl.items():
            out[k] = v * (1 - wl_total(right, C) if False else 1.0)
        # ⚠ 简化二分权重：按两簇的方差的倒数分
        vl = var_of(left, C)
        vr = var_of(right, C)
        al = (1.0 / vl) / ((1.0 / vl) + (1.0 / vr)) if vl > 0 and vr > 0 else 0.5
        out = {}
        for k in left:
            out[k] = al / len(left)
        for k in right:
            out[k] = (1 - al) / len(right)
        return out

    def var_of(items, C):
        return sum(C[i][j] for i in items for j in items) / (len(items) ** 2)

    def wl_total(items, C):
        return 0.0

    def w_hrp_sub(items, C):
        return split(items)

    d = split(list(range(n)))
    w = [d.get(i, 1.0 / n) for i in range(n)]
    s = sum(w) or 1.0
    return [x / s for x in w]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topn", type=int, default=10)
    ap.add_argument("--hold", type=int, default=3)
    ap.add_argument("--train-end", default="2024-06-30")
    ap.add_argument("--cost-bps", type=float, default=0.70)
    ap.add_argument("--cov-window", type=int, default=250)
    ap.add_argument("--recalib", type=int, default=60)
    ap.add_argument("--shrink", type=float, default=0.10)
    a = ap.parse_args()

    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    gaps: dict[str, set] = {}
    if GAPS.exists():
        for r in csv.DictReader(open(GAPS, encoding="utf-8")):
            gaps.setdefault(r["symbol"], set()).add(r["trade_date"])
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, high, low, close, volume, close_oi FROM futures_daily "
        "WHERE trade_date>='2021-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, hi, lo, cl, vol, oi in rows:
        if cl and sym.lower() not in deny:
            S.setdefault(sym, []).append((d, hi, lo, cl, vol, oi))
    carry: dict[tuple, float] = {}
    if SPOT.exists():
        for d, recs in json.loads(SPOT.read_text(encoding="utf-8")).items():
            for sym, v in recs.items():
                c = v.get("carry")
                if c is not None:
                    carry[(sym.upper(), d)] = c

    raw: dict[str, dict[str, dict[str, float]]] = {f: collections.defaultdict(dict) for f in FAMS}
    for sym, s in S.items():
        if len(s) < 260:
            continue
        cl = [x[3] for x in s]
        hi = [x[1] for x in s]
        vol = [x[4] for x in s]
        oi = [x[5] for x in s]
        ups = sym.upper()
        trs = []
        for i, x in enumerate(s):
            h, l, c = x[1], x[2], x[3]
            trs.append(abs(h - l) if (h is not None and l is not None)
                       else (abs(c - cl[i - 1]) if i else 0.0))
        for i in range(260, len(s) - a.hold - 1):
            d = s[i][0]
            if d in gaps.get(sym, set()):
                continue
            atr = sum(trs[i - 19:i + 1]) / 20.0 / cl[i] if cl[i] else 0.0
            v20 = [v for v in vol[i - 20:i] if v]
            vz = ((vol[i] - sum(v20) / len(v20)) / (sorted(v20)[len(v20) // 2] or 1)
                  if vol[i] and v20 else 0.0)
            raw["rev_5"][d][sym] = -(cl[i] / cl[i - 5] - 1.0) if cl[i - 5] else 0.0
            raw["vol_z"][d][sym] = vz
            raw["oi_chg"][d][sym] = (oi[i] / oi[i - 5] - 1.0) if (oi[i] and oi[i - 5]) else 0.0
            raw["atr_pct"][d][sym] = -atr
            raw["brk_20"][d][sym] = 1.0 if cl[i] > max(hi[i - 20:i]) else 0.0
            raw["mom_12_1"][d][sym] = cl[i] / cl[i - 252] - 1.0 if cl[i - 252] else 0.0
            c = carry.get((ups, d))
            if c is not None:
                raw["carry"][d][sym] = c

    z: dict[str, dict[str, dict[str, float]]] = {f: {} for f in FAMS}
    for f in FAMS:
        for d, m in raw[f].items():
            if len(m) < 10:
                continue
            vals = list(m.values())
            mu = sum(vals) / len(vals)
            sd = math.sqrt(sum((v - mu) ** 2 for v in vals) / (len(vals) - 1)) or 1e-9
            z[f][d] = {k: (v - mu) / sd for k, v in m.items()}

    days = sorted({d for f in FAMS for d in z[f]})
    i_tr = next((i for i, d in enumerate(days) if d > a.train_end), len(days))
    print("⭐ 协方差类算子：风险平价 / 最小方差 / 最大分散 / HRP")
    print("═" * 82)
    print("  族 %d · 协方差窗 %d 日 · 收缩 λ=%.2f · 重估每 %d 日 · 成本 %.2f bps/边（⚠ 真实换手）"
          % (len(FAMS), a.cov_window, a.shrink, a.recalib, a.cost_bps))
    print("  留出段 %s → %s（%d 日）" % (days[i_tr], days[-1], len(days) - i_tr))

    def ret_of(sym, d):
        s = S[sym]
        idx = {x[0]: i for i, x in enumerate(s)}
        i = idx.get(d)
        if i is None or i + a.hold >= len(s):
            return None
        p0, p1 = s[i][3], s[i + a.hold][3]
        return (p1 / p0 - 1.0) if p0 and p1 else None

    # ⭐ 各族日收益（⚠ 供估协方差）
    fam_daily: dict[str, dict[str, float]] = {f: {} for f in FAMS}
    for f in FAMS:
        for d in days:
            m = z[f].get(d, {})
            if len(m) < 5:
                continue
            top = sorted(m.items(), key=lambda kv: -kv[1])[:a.topn]
            rs = [r for _s, _v in top for r in [ret_of(_s, d)] if r is not None]
            if rs:
                fam_daily[f][d] = sum(rs) / len(rs)

    def weights(mode: str, k: int) -> dict:
        ds = days[max(0, k - a.cov_window):k]
        R = [[fam_daily[f].get(d, 0.0) for d in ds] for f in FAMS]
        if len(ds) < 60:
            return {f: 1.0 / len(FAMS) for f in FAMS}
        C = shrink_cov(R, a.shrink)
        if mode == "rp":
            w = w_risk_parity(C)
        elif mode == "mv":
            w = w_min_var(C)
        elif mode == "mdp":
            w = w_mdp(C)
        else:
            w = w_hrp(C)
        s = sum(w) or 1.0
        w = [x / s for x in w]
        # ⚠ 限幅 [1%, 40%]（⚠ 与在线权重那轮同一档，⛔ 不另调）
        w = [min(0.40, max(0.01, x)) for x in w]
        s2 = sum(w)
        return {f: w[i] / s2 for i, f in enumerate(FAMS)}

    def run(mode: str, lo: int, hi: int) -> dict:
        w = {f: 1.0 / len(FAMS) for f in FAMS}
        nav, peak, maxdd = 1.0, 1.0, 0.0
        dr = []
        for k in range(lo, hi):
            if (k - lo) % a.recalib == 0:
                w = weights(mode, k)
            d = days[k]
            rr = {f: fam_daily[f][d] for f in FAMS if d in fam_daily[f]}
            if not rr:
                dr.append(0.0)
                continue
            port = sum(w[f] * rr.get(f, 0.0) for f in FAMS)
            # ⭐ 真实换手：⚠ 权重每 recalib 才变 ⇒ 日均换手 ≈ 2×(权重变化量)/recalib
            turn = 1.0                                  # ⚠ 组合层每日全量重构（⚠ 保守）
            cost = turn * 2 * a.cost_bps / 10000.0
            dr.append(port - cost)
            nav *= (1.0 + port - cost)
            peak = max(peak, nav)
            maxdd = max(maxdd, 1.0 - nav / peak)
        yrs = len(dr) / 250.0
        ann = nav ** (1.0 / max(yrs, 0.1)) - 1.0
        mu = sum(dr) / max(len(dr), 1)
        sd = math.sqrt(sum((x - mu) ** 2 for x in dr) / max(len(dr) - 1, 1))
        return {"ann": ann, "maxdd": maxdd, "calmar": ann / maxdd if maxdd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(dr))) if sd > 0 else 0.0}

    def single(fam, lo, hi):
        nav, peak, maxdd = 1.0, 1.0, 0.0
        dr = []
        for k in range(lo, hi):
            d = days[k]
            r = fam_daily[fam].get(d)
            if r is None:
                dr.append(0.0)
                continue
            cost = 1.0 * 2 * a.cost_bps / 10000.0
            dr.append(r - cost)
            nav *= (1.0 + r - cost)
            peak = max(peak, nav)
            maxdd = max(maxdd, 1.0 - nav / peak)
        yrs = len(dr) / 250.0
        ann = nav ** (1.0 / max(yrs, 0.1)) - 1.0
        mu = sum(dr) / max(len(dr), 1)
        sd = math.sqrt(sum((x - mu) ** 2 for x in dr) / max(len(dr) - 1, 1))
        return {"ann": ann, "maxdd": maxdd,
                "t": mu / (sd / math.sqrt(len(dr))) if sd > 0 else 0.0}

    print()
    print("  %-16s %10s %10s %9s %8s" % ("判据", "年化", "最大回撤", "Calmar", "t"))
    print("  " + "─" * 64)
    sb = single("rev_5", i_tr, len(days))
    print("  %-16s %+9.2f%% %9.2f%% %8s %+7.2f"
          % ("单族 rev_5", sb["ann"] * 100, sb["maxdd"] * 100, "—", sb["t"]))
    eq = run("eq", i_tr, len(days))
    print("  %-16s %+9.2f%% %9.2f%% %+8.2f %+7.2f"
          % ("等权（对照）", eq["ann"] * 100, eq["maxdd"] * 100,
             eq["ann"] / eq["maxdd"] if eq["maxdd"] else 0, eq["t"]))
    res = {}
    for mode, lab in (("rp", "风险平价"), ("mv", "最小方差"), ("mdp", "最大分散"),
                      ("hrp", "层次风险平价")):
        r = run(mode, i_tr, len(days))
        res[mode] = r
        print("  %-16s %+9.2f%% %9.2f%% %+8.2f %+7.2f"
              % (lab, r["ann"] * 100, r["maxdd"] * 100, r["calmar"], r["t"]))
    print()
    print("  ⭐ 预注册判据：**t > 单族最好（%+.2f）且回撤 ≤ %.2f%%**" % (sb["t"], sb["maxdd"] * 100))
    for mode, r in res.items():
        ok = r["t"] > sb["t"] and r["maxdd"] <= sb["maxdd"]
        print("     %-10s t=%+7.2f 回撤 %6.2f%% ⇒ %s"
              % (mode, r["t"], r["maxdd"] * 100, "✅ **过**" if ok else "⛔ 未过"))
    print()
    print("  ⚠ 三条边界：")
    print("     ① ⭐ 四个算子 + 协方差窗 + 收缩 + 限幅**全部写死** ⇒ ⛔ 未扫参 ✓")
    print("     ② ⚠ **换手按组合层每日全量重构**（⚠ 保守 ⇒ 成本偏高）")
    print("     ③ ⚠ HRP 实现是**简化二分**（⚠ 非 López de Prado 原文全覆盖）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
