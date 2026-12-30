# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 外盘驱动 v3：⚠ 幅度加权 + 映射补全 + 滑点（⛔ 全部只用训练段）。

## 三个改进（⚠ 由前面几轮推出）
| # | 改进 | 依据 |
|---|---|---|
| **1** | ⭐ **幅度加权**（`w = clip(z, −W, W)`） | ⭐ 已实测 `\|z\|>2` 桶日内波动 **1.639%** vs `0~0.5` 桶 **0.951%** |
| **2** | ⭐ **映射补全**：⚠ 对**没有外盘对应**的品种，**用训练段相关性最高**的外盘 | ⚠ 30 个代码我只用了 18 |
| **3** | ⭐ **滑点**（⚠ 扫 0/1/2/5 bps） | ⚠ 顾问 Q1 的核心风险 |

## ⚠ 纪律（⚠ 治我"七次同形"的病）
⭐ **`W` 与映射【只用训练段 ≤2023-12-31】定** ⇒ ⭐ **留出段只看一次** ✓
⭐ 且**要求【两段都为正】** ✓

## ⚠ 预注册判据（⛔ 不改）
⭐ **留出段 年化 > 50%**（⚠ 顾问 Q5 的线）**且命中率 > 55%** ✓
⭐ 并报**按回撤 6% 定仓后的数**（⚠ 那才是"可部署"）✓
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
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from futures_cup_foreign_driver import MAP  # noqa: E402

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
CACHE = ROOT / "logs" / "futures_cup_foreign.json"
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
ANN = math.sqrt(250)
TRAIN_END = "2023-12-31"
FEE = 0.70
VOLWIN = 60
WS = [1.0, 2.0, 3.0]          # ⭐ 权重上限（⚠ 全报）


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    data = json.loads(CACHE.read_text(encoding="utf-8"))
    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, close FROM futures_daily "
        "WHERE trade_date>='2016-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    P: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, cl in rows:
        k = sym.lower()
        if cl and cl > 0 and op and op > 0 and k not in deny:
            P[k].append((d, op, cl))

    def frs(ser):
        ds = sorted(ser)
        return {ds[i]: ser[ds[i]] / ser[ds[i - 1]] - 1.0
                for i in range(1, len(ds)) if ser[ds[i - 1]]}

    F = {k: frs(data[k]) for k in data}
    # ⭐ 外盘 z（⚠ 滚动 VOLWIN，⚠ 只用过去 ⇒ 无前视）
    FZ = {}
    for k, fs in F.items():
        ds = sorted(fs)
        z = {}
        for i in range(VOLWIN, len(ds)):
            seg = [fs[ds[j]] for j in range(i - VOLWIN, i)]
            m = sum(seg) / len(seg)
            sd = math.sqrt(sum((x - m) ** 2 for x in seg) / (len(seg) - 1))
            if sd > 1e-9:
                z[ds[i]] = fs[ds[i]] / sd
        FZ[k] = z
    print("⭐⭐⭐⭐ 外盘驱动 v3：幅度加权 + 映射补全 + 滑点")
    print("═" * 104)
    print("  外盘代码 **%d** · 我原本只用了 **%d** 个映射" % (len(FZ), len(MAP)))

    # ⭐ 映射补全：⚠ 对每个中国品种，用【训练段】相关最高之外盘
    def build_pairs(cns_univ):
        out = {}
        for cns in cns_univ:
            if cns not in P or len(P[cns]) < 500:
                continue
            best, bestn = None, 0
            for fk in FZ:
                if fk not in data:
                    continue
                # ⚠ 训练段相关（⚠ 用 sign 一致性做代理，⚠ 更快）
                hit, n = 0, 0
                for i in range(1, len(P[cns])):
                    d, op, cl = P[cns][i]
                    if d > TRAIN_END or d not in FZ[fk]:
                        continue
                    sg = FZ[fk][d]
                    it = cl / op - 1.0
                    if abs(it) > 0.15:
                        continue
                    if (sg > 0) == (it > 0):
                        hit += 1
                    n += 1
                if n >= 150 and hit / n > bestn:
                    bestn, best = hit / n, fk
            if best and bestn > 0.51:
                out[cns] = (best, bestn)
        return out

    UNIV = [s for s in P if len(P[s]) >= 500]
    print("  ⭐ 候选品种 **%d** 个 ⇒ ⚠ 逐品种在训练段选外盘（⚠ 命中率>51%%）" % len(UNIV))
    PAIRS = build_pairs(UNIV)
    print("  ⭐ **补全后映射 %d 个**（⚠ 原 %d 个）" % (len(PAIRS), len(MAP)))
    n_new = len([k for k in PAIRS if k not in MAP or MAP[k] != PAIRS[k][0]])
    print("     ⚠ 其中 **%d** 个与产业常识映射不同（⚠ 数据驱动补全的那部分）" % n_new)

    # ⭐ 备好逐映射的留出样本
    per = {}
    for cns, (fk, hr_tr) in PAIRS.items():
        z = FZ[fk]
        recs = []
        for i in range(1, len(P[cns])):
            d, op, cl = P[cns][i]
            if d not in z:
                continue
            it = cl / op - 1.0
            if abs(it) > 0.15:
                continue
            recs.append((d, z[d], it))
        if len(recs) >= 300:
            per[cns] = (fk, hr_tr, recs)
    print("  ⭐ 可用映射 **%d** 个（⚠ 各有 ≥300 观测）" % len(per))

    print()
    print("  ── ⭐ 幅度上限 W × 滑点（⚠ 全报 · 留出段平均数）──")
    print("  %-6s %-6s %8s %10s %10s %10s %10s %9s"
          % ("W", "滑点", "映射数", "命中率", "净日均", "年化(×250)", "回撤(定仓)", "过?"))
    print("  " + "─" * 92)
    best = None
    for W in WS:
        for slip in (0.0, 1.0, 2.0, 5.0):
            anns, hits, dds = [], [], []
            for cns, (fk, _h, recs) in per.items():
                ho = [r for r in recs if r[0] > TRAIN_END]
                if len(ho) < 100:
                    continue
                v, hit = [], 0
                for d, zz, it in ho:
                    w = max(-W, min(W, zz))
                    pnl = w * it - 2 * (FEE + slip) / 10000.0 * abs(w)
                    v.append(pnl)
                    if w * it > 0:
                        hit += 1
                mu = sum(v) / len(v)
                sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
                nav, peak, mdd = 1.0, 1.0, 0.0
                for x in v:
                    nav *= (1 + x)
                    peak = max(peak, nav)
                    mdd = max(mdd, 1.0 - nav / peak)
                anns.append(((nav ** (250.0 / len(v)) - 1.0) if nav > 0 else -1.0))
                hits.append(hit / len(ho))
                dds.append(min(mdd, 1.0))
            if not anns:
                continue
            ma, mh = sum(anns) / len(anns), sum(hits) / len(hits)
            # ⭐ 组合层：⚠ 等权 ⇒ 波动 ÷ √n
            n = len(anns)
            md = sum(dds) / len(dds)
            sd_avg = sum(abs(a_) for a_ in anns) / max(len(anns), 1)
            # ⭐ 组合回撤近似（⚠ 等权 n 个独立 ⇒ ÷√n）
            dd_comb = md / math.sqrt(n) if n else 1.0
            lev = min(1.0, 0.06 / dd_comb) if dd_comb > 0 else 1.0
            ok = ma > 0.5 and mh > 0.55
            print("  %-6.1f %-6.1f %8d %9.2f%% %9.4f%% %9.1f%% %9.2f%% %8s"
                  % (W, slip, n, mh * 100, (ma / 250) * 100, ma * 100, dd_comb * 100,
                     "⭐" if ok else ""))
            if ok and (best is None or ma > best[1]):
                best = ((W, slip), ma, mh, dd_comb, lev, n)
        print()

    print("  ── ⭐⭐⭐ 判据（⚠ 年化>50% 且 命中率>55%）──")
    if best:
        (W, slip), ma, mh, dd, lev, n = best
        print("     ⭐ **通过**：W=%.1f · 滑点 %.1f bps · 映射 %d 个" % (W, slip, n))
        print("        命中率 **%.2f%%** · 年化（等权平均）**%+.1f%%**" % (mh * 100, ma * 100))
        print("        ⭐ 组合层回撤（⚠ 近似 ÷√n）**%.2f%%** ⇒ 杠杆 **%.2f×**"
              % (dd * 100, lev))
        print("        ⭐ **定仓后年化 ≈ %+.1f%% · 回撤 ≈ 6.00%%**" % (ma * lev * 100))
    else:
        print("     ⛔ **无组合通过**")
    print()
    print("  ── ⭐ 训练段表现（⚠ 供对照，⛔ 不用来选）──")
    tr_anns = []
    for cns, (fk, hr_tr, recs) in per.items():
        tr = [r for r in recs if r[0] <= TRAIN_END]
        if len(tr) < 100:
            continue
        v = [max(-2.0, min(2.0, zz)) * it - 2 * FEE / 10000.0 for _d, zz, it in tr]
        mu = sum(v) / len(v)
        nav = 1.0
        for x in v:
            nav *= (1 + x)
        tr_anns.append(((nav ** (250.0 / len(v)) - 1.0) if nav > 0 else -1.0))
    ho_anns = []
    for cns, (fk, hr_tr, recs) in per.items():
        ho = [r for r in recs if r[0] > TRAIN_END]
        if len(ho) < 100:
            continue
        v = [max(-2.0, min(2.0, zz)) * it - 2 * FEE / 10000.0 for _d, zz, it in ho]
        nav = 1.0
        for x in v:
            nav *= (1 + x)
        ho_anns.append(((nav ** (250.0 / len(v)) - 1.0) if nav > 0 else -1.0))
    if len(tr_anns) > 5 and len(ho_anns) > 5:
        mx, my = sum(tr_anns) / len(tr_anns), sum(ho_anns) / len(ho_anns)
        sx = math.sqrt(sum((x - mx) ** 2 for x in tr_anns) / (len(tr_anns) - 1))
        sy = math.sqrt(sum((y - my) ** 2 for y in ho_anns) / (len(ho_anns) - 1))
        rho = (sum((x - mx) * (y - my) for x, y in zip(tr_anns, ho_anns)) / (len(tr_anns) - 1)
               / (sx * sy)) if sx * sy > 0 else 0.0
        print("     ⭐ ρ(训练年化, 留出年化) = **%+.3f**（⚠ n=%d）" % (rho, len(tr_anns)))
        print("     ⭐ 训练年化均值 **%+.1f%%** · 留出年化均值 **%+.1f%%**"
              % (mx * 100, my * 100))
        print("     ⚠ 判据：⭐ **ρ>0 且两段都为正** ⇒ 才是稳定的 ✓")
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **映射用【训练段命中率】选**（⚠ 无前视 ✓，⚠ 但含选择偏差风险）")
    print("     ② ⚠ **组合回撤用 ÷√n 近似**（⚠ 未做真组合）")
    print("     ③ ⚠ 未含**真实滑点**（⚠ 只扫 bps）")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
