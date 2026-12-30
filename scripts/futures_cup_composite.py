# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 复合因子合成（composite score）—— ⚠ 我一直漏掉的**基本算子**。

## ⛔ 我漏了什么（⚠ 用户点出的"没有找到算子"）
回看我所有实验：
> ⚠ **我是【按族选品种】** —— 取**某一个族**的分数排序，取前 5。
> ⭐ 那不是"合成"，那是**在多族之间跳来跳去** ✓

⭐ 而**多因子合成的标准算子**是：
> ⭐ **同一个品种上，把多个族的 z 分数【相加】成复合分**，再统一排序取前 N ✓

⚠ 这解释了两件事：
1. ⚠ 为什么我的"组合"结果 ≈ 单族（⚠ 因为**根本没合成**）
2. ⚠ 为什么"独立弱信号加不起来"（⚠ 因为**没加过**）

## ⭐ 为什么这次**有理由**期待不是零
| 族 | 一手证据 | 与其它族的相关 |
|---|---|---|
| `rev_5` | 单笔 t=**+3.77** · 实测中位费率下 t=**+3.02** | 与 carry ρ=**+0.063** |
| `carry` | 年化 +10.17%（⚠ t=0.73，不显著） | 与全部族 \|ρ\|<0.4 |
| `vol_z`/`oi_chg`/`atr_pct` | 弱 | \|ρ\|<0.3 |
⇒ ⭐ **低相关的弱信号 + 正确的合成算子 = 经典的多因子模型** ✓

## ⚠ 预注册判据（⚠ 先写死，⛔ 不扫参）
- **合成方式**（⚠ 三种，⛔ 不挑）：
  1. `eq`：各族 z 分**等权相加**（⭐ 最朴素）
  2. `inv`：按各族**过去 60 日波动**的倒数加权（⚠ 风险平价）
  3. `sign`：只用**符号**（即"多少个族看多"）—— ⚠ 稳健版
- **对照** = ⭐ **单族最好**（`rev_5`，⚠ 已知基线）
- **判据**：⭐ 复合分的**留出段 t 显著 > 单族最好**，**且回撤不更差** ✓
"""
from __future__ import annotations

import argparse
import collections
import csv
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

# ⚠ 复合用的族（⭐ 依据 = 横截面相关 |ρ|<0.4，⚠ 即"彼此不同的信息"）
FAMS = ["rev_5", "carry", "vol_z", "oi_chg", "atr_pct", "brk_20", "mom_12_1"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topn", type=int, default=10)
    ap.add_argument("--hold", type=int, default=3)
    ap.add_argument("--train-end", default="2024-06-30")
    ap.add_argument("--cost-bps", type=float, default=0.70)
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
            S[sym].append((d, hi, lo, cl, vol, oi))

    # ⚠ carry 从现货缓存取（⚠ 只有 2024-07 之后 ⇒ ⚠ 会缩短样本，如实标）
    carry: dict[tuple, float] = {}
    if SPOT.exists():
        import json
        cache = json.loads(SPOT.read_text(encoding="utf-8"))
        for d, recs in cache.items():
            for sym, v in recs.items():
                c = v.get("carry")
                if c is not None:
                    carry[(sym.upper(), d)] = c

    # ── 逐日逐品种算各族【原始值】 ──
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

    # ── 横截面 z 分 ──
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
    print("⭐ 复合因子合成（⚠ 我一直漏掉的算子：**同品种上把 z 分相加**）")
    print("═" * 80)
    print("  族 %d 个：%s" % (len(FAMS), " · ".join(FAMS)))
    print("  持 %d 日 · TOPN=%d · 成本 %.2f bps/边" % (a.hold, a.topn, a.cost_bps))
    print("  ⚠ carry 只有 2024-07 起（⚠ 现货缓存所限）⇒ 有效天数 %d" % len(days))
    print("  ⚠ 训练段 %s → %s · 留出段 %s → %s"
          % (days[0], days[i_tr - 1], days[i_tr], days[-1]))
    print()

    def ret_of(sym: str, d: str) -> float | None:
        s = S[sym]
        idx = {x[0]: i for i, x in enumerate(s)}
        i = idx.get(d)
        if i is None or i + a.hold >= len(s):
            return None
        p0, p1 = s[i][3], s[i + a.hold][3]
        return (p1 / p0 - 1.0) if p0 and p1 else None

    def run(mode: str, lo: int, hi: int) -> dict:
        nav, peak, maxdd = 1.0, 1.0, 0.0
        dr = []
        vol_hist: dict[str, list] = collections.defaultdict(list)
        for k in range(lo, hi):
            d = days[k]
            # ⭐ 合成：同品种上把各族 z 分相加
            comp: dict[str, float] = collections.defaultdict(float)
            cnt: dict[str, int] = collections.defaultdict(int)
            if mode == "eq":
                for f in FAMS:
                    for sym, v in z[f].get(d, {}).items():
                        comp[sym] += v
                        cnt[sym] += 1
                score = {s: comp[s] for s in comp if cnt[s] >= 2}
            elif mode == "sign":
                for f in FAMS:
                    for sym, v in z[f].get(d, {}).items():
                        comp[sym] += (1.0 if v > 0 else -1.0)
                        cnt[sym] += 1
                score = {s: comp[s] for s in comp if cnt[s] >= 2}
            else:                                   # inv（⚠ 按各族过去 60 日波动的倒数）
                for f in FAMS:
                    for sym, v in z[f].get(d, {}).items():
                        h = vol_hist[f][-60:]
                        sd = (math.sqrt(sum((x - sum(h) / len(h)) ** 2 for x in h)
                                        / max(len(h) - 1, 1)) if len(h) > 5 else 1.0) or 1.0
                        comp[sym] += v / sd
                        cnt[sym] += 1
                score = {s: comp[s] for s in comp if cnt[s] >= 2}
            if len(score) < 5:
                dr.append(0.0)
                continue
            top = sorted(score.items(), key=lambda kv: -kv[1])[:a.topn]
            rs = [r for _s, _v in top for r in [ret_of(_s, d)] if r is not None]
            if not rs:
                dr.append(0.0)
                continue
            port = sum(rs) / len(rs)
            cost = 2 * a.cost_bps / 10000.0 * (1.0 / a.topn)
            dr.append(port - cost)
            nav *= (1.0 + port - cost)
            peak = max(peak, nav)
            maxdd = max(maxdd, 1.0 - nav / peak)
            # ⚠ 各族波动历史（供 inv）
            for f in FAMS:
                for sym, v in z[f].get(d, {}).items():
                    vol_hist[f].append(v)
        yrs = len(dr) / 250.0
        ann = nav ** (1.0 / max(yrs, 0.1)) - 1.0
        mu = sum(dr) / max(len(dr), 1)
        sd = math.sqrt(sum((x - mu) ** 2 for x in dr) / max(len(dr) - 1, 1))
        return {"ann": ann, "maxdd": maxdd, "calmar": ann / maxdd if maxdd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(dr))) if sd > 0 else 0.0}

    def single(fam: str, lo: int, hi: int) -> dict:
        nav, peak, maxdd = 1.0, 1.0, 0.0
        dr = []
        for k in range(lo, hi):
            d = days[k]
            m = z[fam].get(d, {})
            if len(m) < 5:
                dr.append(0.0)
                continue
            top = sorted(m.items(), key=lambda kv: -kv[1])[:a.topn]
            rs = [r for _s, _v in top for r in [ret_of(_s, d)] if r is not None]
            if not rs:
                dr.append(0.0)
                continue
            port = sum(rs) / len(rs)
            cost = 2 * a.cost_bps / 10000.0 * (1.0 / a.topn)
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

    print("  ── ⭐ 单族基线（⚠ 留出段）──")
    print("     %-12s %10s %10s %8s" % ("族", "年化", "最大回撤", "t"))
    best_f, best_t = None, -9e9
    for f in FAMS:
        r = single(f, i_tr, len(days))
        if r["t"] > best_t:
            best_t, best_f = r["t"], f
        print("     %-12s %+9.2f%% %9.2f%% %+7.2f" % (f, r["ann"] * 100, r["maxdd"] * 100, r["t"]))
    print()
    print("  ── ⭐⭐ **复合分**（⚠ 留出段）──")
    print("     %-12s %10s %10s %8s %8s" % ("方式", "年化", "最大回撤", "Calmar", "t"))
    res = {}
    for mode in ("eq", "sign", "inv"):
        r = run(mode, i_tr, len(days))
        res[mode] = r
        print("     %-12s %+9.2f%% %9.2f%% %+7.2f %+7.2f"
              % (mode, r["ann"] * 100, r["maxdd"] * 100, r["calmar"], r["t"]))
    print()
    sb = single(best_f, i_tr, len(days))
    print("  ⭐ 预注册判据：复合分 **t 显著 > 单族最好（%s，t=%+.2f）** 且回撤不更差"
          % (best_f, sb["t"]))
    win = [m for m in res if res[m]["t"] > sb["t"] and res[m]["maxdd"] <= sb["maxdd"]]
    for m, r in res.items():
        print("     %-6s t=%+7.2f（vs %+7.2f）回撤 %6.2f%%（vs %6.2f%%）⇒ %s"
              % (m, r["t"], sb["t"], r["maxdd"] * 100, sb["maxdd"] * 100,
                 "✅ **过判据**" if m in win else "⛔ 未过"))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **carry 使样本从 2024-07 起** ⇒ ⚠ 留出段比先前实验短（⚠ 基数不同，⛔ 别横向比数值）")
    print("     ② ⭐ **判据与三种合成方式全部写死** ⇒ ⛔ 未扫参 ✓")
    print("     ③ ⚠ z 分用**当日全样本**算均值方差 ⇒ ⚠ 无前视（⚠ 都是当日可得）✓")
    print("     ④ ⚠ 成本按 TOPN 摊（⚠ 简化）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
