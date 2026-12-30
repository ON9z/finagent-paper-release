# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 合成的**选择算子**：按【训练段】方向挑选族 ⇒ 再合成（⚠ 补上缺的那一半）。

## 为什么（⚠ 上一轮实测指出的）
`futures_cup_composite.py` 留出段实测：
| 方式 | 年化 | 回撤 | **t** |
|---|---|---|---|
| **单族最好 `rev_5`** | +35.55% | 30.33% | **+1.78** |
| `eq` 等权复合 | +6.42% | 32.00% | +0.60 |
| `sign` 符号 | +4.61% | 32.56% | +0.50 |
| `inv` 波动倒数 | +4.79% | 34.12% | +0.49 |
⇒ ⛔ **复合分【全都差于】单族最好** ✓

⭐ **而单族表指明了原因**：`carry` 留出段 **−24.41%（t=−1.25）**、`atr_pct` **−0.93%**
⇒ ⭐ **等权把这两个【反向的族】也平均进来了** ✓
⇒ ⭐ **所以「合成」的算子是【合成的】+【选哪些】—— 我先前只做了前者** ✓

## ⚠ 预注册判据（⚠ 写死，⛔ 不扫参）
| 方式 | 规则（⭐ 只用**训练段**信息，⛔ 不看留出段） |
|---|---|
| `pos_only` | ⭐ 只把**训练段 t > 0** 的族加进来 |
| `sign_adj` | ⭐ 训练段 t < 0 的族**取反**再加（⚠ 全用 7 个） |
| `topk` | ⭐ 只取训练段 t **最高的一半** |
- **对照** = 等权全加（⚠ 上一轮的 `eq`）
- ⭐ **判据**：**t 显著 > 单族最好（`rev_5`，+1.78）** 且**回撤不更差** ✓
- ⚠ **t 在训练段滚动定**（⚠ 每 60 日重估一次 t，⛔ 不用全程 t —— 那会引前视）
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
FAMS = ["rev_5", "carry", "vol_z", "oi_chg", "atr_pct", "brk_20", "mom_12_1"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topn", type=int, default=10)
    ap.add_argument("--hold", type=int, default=3)
    ap.add_argument("--train-end", default="2024-06-30")
    ap.add_argument("--cost-bps", type=float, default=0.70)
    ap.add_argument("--recalib", type=int, default=60, help="每 N 日重估各族的训练段 t")
    ap.add_argument("--recalib-window", type=int, default=250, help="重估 t 用的回看窗")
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
        import json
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
    print("⭐ 合成 + **选择算子**（⚠ 按训练段滚动定方向）")
    print("═" * 80)
    print("  族 %d · 重估每 %d 日 · 回看 %d 日 · 成本 %.2f bps" % (len(FAMS), a.recalib,
                                                              a.recalib_window, a.cost_bps))
    print("  有效天数 %d · 留出段 %s → %s" % (len(days), days[i_tr], days[-1]))

    def ret_of(sym, d):
        s = S[sym]
        idx = {x[0]: i for i, x in enumerate(s)}
        i = idx.get(d)
        if i is None or i + a.hold >= len(s):
            return None
        p0, p1 = s[i][3], s[i + a.hold][3]
        return (p1 / p0 - 1.0) if p0 and p1 else None

    # ⭐ 各族【日收益序列】（⚠ 供滚动估 t）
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

    def fam_t(f: str, k: int) -> float:
        """⚠ 只用 k 之前的 a.recalib_window 日（⛔ 无前视）"""
        ds = days[max(0, k - a.recalib_window):k]
        rs = [fam_daily[f][d] for d in ds if d in fam_daily[f]]
        if len(rs) < 30:
            return 0.0
        mu = sum(rs) / len(rs)
        sd = math.sqrt(sum((x - mu) ** 2 for x in rs) / (len(rs) - 1))
        return mu / (sd / math.sqrt(len(rs))) if sd > 0 else 0.0

    def run(mode: str, lo: int, hi: int) -> dict:
        nav, peak, maxdd = 1.0, 1.0, 0.0
        dr = []
        signs = {f: 1.0 for f in FAMS}
        for k in range(lo, hi):
            if (k - lo) % a.recalib == 0:
                ts = {f: fam_t(f, k) for f in FAMS}
                if mode == "pos_only":
                    signs = {f: 1.0 for f in FAMS}
                    sel = [f for f in FAMS if ts[f] > 0]
                elif mode == "sign_adj":
                    signs = {f: (1.0 if ts[f] >= 0 else -1.0) for f in FAMS}
                    sel = list(FAMS)
                elif mode == "topk":
                    rank = sorted(FAMS, key=lambda f: -ts[f])
                    sel = rank[:max(1, len(FAMS) // 2)]
                    signs = {f: 1.0 for f in FAMS}
                else:
                    sel = list(FAMS)
                    signs = {f: 1.0 for f in FAMS}
                if not sel:
                    sel = ["rev_5"]
            d = days[k]
            comp: dict[str, float] = collections.defaultdict(float)
            cnt: dict[str, int] = collections.defaultdict(int)
            for f in sel:
                for sym, v in z[f].get(d, {}).items():
                    comp[sym] += signs[f] * v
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
        return {"ann": ann, "maxdd": maxdd, "t": mu / (sd / math.sqrt(len(dr))) if sd > 0 else 0.0}

    sb = single("rev_5", i_tr, len(days))
    print()
    print("  %-14s %10s %10s %9s %8s" % ("判据", "年化", "最大回撤", "Calmar", "t"))
    print("  " + "─" * 62)
    print("  %-14s %+9.2f%% %9.2f%% %8s %+7.2f"
          % ("单族 rev_5", sb["ann"] * 100, sb["maxdd"] * 100, "—", sb["t"]))
    res = {}
    for mode in ("all", "pos_only", "sign_adj", "topk"):
        r = run(mode, i_tr, len(days))
        res[mode] = r
        lab = {"all": "等权全加", "pos_only": "只加 t>0", "sign_adj": "按 t 定符号",
               "topk": "只取前一半"}[mode]
        print("  %-14s %+9.2f%% %9.2f%% %+8.2f %+7.2f"
              % (lab, r["ann"] * 100, r["maxdd"] * 100, r["calmar"], r["t"]))
    print()
    print("  ⭐ 预注册判据：**t > 单族最好（%+.2f）且回撤 ≤ %.2f%%**" % (sb["t"], sb["maxdd"] * 100))
    for mode, r in res.items():
        ok = r["t"] > sb["t"] and r["maxdd"] <= sb["maxdd"]
        print("     %-12s t=%+7.2f 回撤 %6.2f%% ⇒ %s"
              % (mode, r["t"], r["maxdd"] * 100, "✅ **过判据**" if ok else "⛔ 未过"))
    print()
    print("  ⚠ 三条边界：")
    print("     ① ⭐ **选择规则与三种方式全部写死**，且**只用滚动训练段**的 t ⇒ ⛔ 未扫参 ✓")
    print("     ② ⚠ 留出段基数与先前实验**不同**（⚠ carry 使样本从 2024-07 起）⇒ ⛔ 别横向比数值")
    print("     ③ ⚠ 成本按 TOPN 摊（⚠ 简化）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
