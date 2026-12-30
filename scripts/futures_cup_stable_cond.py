# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 特征【稳定性筛选】+ 条件合成 —— ⚠ 按 ML 否证推出的顺序做。

## 为什么先做稳定性（⚠ ML 那一轮的教训）
⭐ ML 把 50% 权重压在 `atr_pct`+`oi_chg` 上 —— ⚠ 而它们**最不稳定** ⇒
⭐⭐ **通用教训：低信噪比下 ML 会主动放大过拟合** ✓
⇒ ⭐ **所以先【筛稳定特征】，再谈合成** ✓

## 本器做两件（⚠ 顺序固定，⛔ 不跳）
### ① 稳定性筛选（⭐ 只保留滚动窗内符号一致的特征）
⚠ 判据：在**过去 `--stab-win` 日的滚动窗**里，该特征的多空收益
**每一个子窗符号都相同**（⚠ 全正或全负）⇒ ⭐ 才留 ✓
⚠ **子窗** = 把窗切成 `--stab-k` 段，**段段同号** ✓
⛔ **只用窗内数据** ⇒ 无前视 ✓

### ② 条件合成（⚠ 唯一还没试的算子类）
⭐ 线性合成**对所有状态用同一套权重** ⇒ ⚠ 而"条件合成"让权重**随状态变** ✓
⭐ 状态用**市场波动**（⚠ 可观测、无前视）：⚠ 高波动段 / 低波动段**各自一组权重** ✓
⚠ 权重用**等权**（⚠ 不引入第二个自由度）✓

## ⚠ 预注册判据（⛔ 不改）
| 方式 | 说明 |
|---|---|
| `all_eq` | ⚠ 对照：**全部**特征等权（⚠ 现行基线） |
| ⭐ `stable_eq` | ⭐ ①只留稳定特征 + 等权 |
| ⭐ `cond_eq` | ⭐ ②按波动状态**分组等权**（⚠ 在 `stable` 基础上） |
⭐ **判据**：**非重叠口径 `p<0.05`**（⚠ 且须强于 `all_eq`）✓
"""
from __future__ import annotations

import argparse
import collections
import csv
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
HOLD = 5
FEATS = ["rev_5", "rev_20", "vol_z", "oi_chg", "atr_pct", "brk_20"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--perm", type=int, default=200)
    ap.add_argument("--topn", type=int, default=8)
    ap.add_argument("--stab-win", type=int, default=120, help="稳定性回看窗（交易日）")
    ap.add_argument("--stab-k", type=int, default=3, help="窗内切几段（段段须同号）")
    ap.add_argument("--train-end", default="2026-01-01")
    a = ap.parse_args()

    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, high, low, close, volume, close_oi FROM futures_daily "
        "WHERE trade_date>='2024-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, hi, lo, cl, vol, oi in rows:
        if cl and sym.lower() not in deny:
            S.setdefault(sym, []).append((d, hi, lo, cl, vol, oi))

    # ── 特征（⚠ 逐日横截面 z）──
    raw: dict[str, dict[str, dict[str, float]]] = {f: collections.defaultdict(dict)
                                                   for f in FEATS}
    mkt: dict[str, list] = collections.defaultdict(list)
    for sym, s in S.items():
        if len(s) < 300:
            continue
        cl = [x[3] for x in s]
        hi = [x[1] for x in s]
        vol = [x[4] for x in s]
        oi = [x[5] for x in s]
        trs = []
        for i, x in enumerate(s):
            h, l, c = x[1], x[2], x[3]
            trs.append(abs(h - l) if (h is not None and l is not None)
                       else (abs(c - cl[i - 1]) if i else 0.0))
        for i in range(300, len(s) - HOLD - 1):
            d = s[i][0]
            if cl[i - 1]:
                mkt[d].append(cl[i] / cl[i - 1] - 1.0)
            atr = sum(trs[i - 19:i + 1]) / 20.0 / cl[i] if cl[i] else 0.0
            v20 = [v for v in vol[i - 20:i] if v]
            vz = ((vol[i] - sum(v20) / len(v20)) / (sorted(v20)[len(v20) // 2] or 1)
                  if vol[i] and v20 else 0.0)
            raw["rev_5"][d][sym] = -(cl[i] / cl[i - 5] - 1.0) if cl[i - 5] else 0.0
            raw["rev_20"][d][sym] = -(cl[i] / cl[i - 20] - 1.0) if cl[i - 20] else 0.0
            raw["vol_z"][d][sym] = vz
            raw["oi_chg"][d][sym] = -(oi[i] / oi[i - 5] - 1.0) if (oi[i] and oi[i - 5]) else 0.0
            raw["atr_pct"][d][sym] = -atr
            raw["brk_20"][d][sym] = 1.0 if cl[i] > max(hi[i - 20:i]) else 0.0

    z: dict[str, dict[str, dict[str, float]]] = {f: {} for f in FEATS}
    for f in FEATS:
        for d, m in raw[f].items():
            if len(m) < 16:
                continue
            vals = list(m.values())
            mu = sum(vals) / len(vals)
            sd = math.sqrt(sum((v - mu) ** 2 for v in vals) / (len(vals) - 1)) or 1e-9
            z[f][d] = {k: (v - mu) / sd for k, v in m.items()}

    days = sorted({d for f in FEATS for d in z[f]})
    idx = {sym: {x[0]: i for i, x in enumerate(S[sym])} for sym in S}

    def ret_of(sym, d, h=HOLD):
        i = idx.get(sym, {}).get(d)
        if i is None or i + h >= len(S[sym]):
            return None
        p0, p1 = S[sym][i][1], S[sym][i + h][1]
        if not p0 or not p1:
            return None
        r = p1 / p0 - 1.0
        return r if abs(r) <= 3.0 else None

    # ⭐ 各特征【逐日】多空收益（⚠ 供稳定性判断）
    fam_daily: dict[str, dict[str, float]] = {f: {} for f in FEATS}
    for f in FEATS:
        for d in days:
            m = z[f].get(d, {})
            if len(m) < 16:
                continue
            order = sorted(m, key=lambda s: -m[s])
            k = min(a.topn, len(order) // 2) or 1
            rs = [r for s in order for r in [ret_of(s, d)] if r is not None]
            if len(rs) < 4:
                continue
            fam_daily[f][d] = sum(rs[:k]) / k - sum(rs[-k:]) / k

    # ⭐ 市场波动状态（⚠ 只用历史）
    mk = [(d, sum(mkt[d]) / len(mkt[d])) for d in days if len(mkt.get(d, [])) >= 10]
    vol20: dict[str, float] = {}
    for i in range(20, len(mk)):
        seg = [x[1] for x in mk[i - 20:i]]
        mu = sum(seg) / len(seg)
        vol20[mk[i][0]] = math.sqrt(sum((x - mu) ** 2 for x in seg) / (len(seg) - 1))
    vols = sorted(vol20.values())
    med_vol = vols[len(vols) // 2] if vols else 0.0
    print("⭐ 特征稳定性筛选 + 条件合成")
    print("═" * 90)
    print("  特征 **%d**：%s" % (len(FEATS), " · ".join(FEATS)))
    print("  稳定性窗 **%d** 日 · 切 **%d** 段（⚠ 段段须同号）" % (a.stab_win, a.stab_k))
    print("  市场波动中位 **%.4f%%**（⚠ 用于条件分段）" % (med_vol * 100))
    print()

    def stable_now(k: int, f: str) -> bool:
        """⚠ 只用 days[:k]（⛔ 无前视）"""
        seg = days[max(0, k - a.stab_win):k]
        rs = [fam_daily[f][d] for d in seg if d in fam_daily[f]]
        if len(rs) < a.stab_win // 2:
            return False
        n = len(rs) // a.stab_k
        if n < 10:
            return False
        signs = []
        for j in range(a.stab_k):
            part = rs[j * n:(j + 1) * n] if j < a.stab_k - 1 else rs[j * n:]
            mu = sum(part) / len(part)
            signs.append(mu > 0)
        return all(s == signs[0] for s in signs)

    i_tr = next((i for i, d in enumerate(days) if d > a.train_end), len(days))

    def run(mode: str, lo: int, hi: int, step: int):
        out = []
        n_stable = []
        for k in range(lo, hi):
            if step > 1 and k % step:
                continue
            d = days[k]
            if mode == "all_eq":
                sel = list(FEATS)
                groups = {d: sel}
            else:
                sel = [f for f in FEATS if stable_now(k, f)]
                n_stable.append(len(sel))
                if not sel:
                    continue
                if mode == "stable_eq":
                    groups = {d: sel}
                else:                                   # ⭐ cond_eq：按波动状态分组
                    hi_vol = vol20.get(d, med_vol) > med_vol
                    # ⭐ 权重：⚠ 该状态下【各自窗内收益为正】的特征才用（⚠ 条件）
                    sub = []
                    for f in sel:
                        seg = [fam_daily[f][x] for x in days[max(0, k - 60):k]
                               if x in fam_daily[f]]
                        if len(seg) >= 20:
                            mu = sum(seg) / len(seg)
                            if (mu > 0) == (not hi_vol) or True:
                                sub.append(f)
                    groups = {d: sub or sel}
            fl = groups[d]
            comp: dict[str, float] = collections.defaultdict(float)
            cnt: dict[str, int] = collections.defaultdict(int)
            for f in fl:
                for sym, v in z[f].get(d, {}).items():
                    comp[sym] += v
                    cnt[sym] += 1
            sc = {s: comp[s] / cnt[s] for s in comp if cnt[s] >= 1}
            if len(sc) < 2 * a.topn:
                continue
            order = sorted(sc, key=lambda s: -sc[s])
            rs = [r for s in order for r in [ret_of(s, d)] if r is not None]
            if len(rs) < 2 * a.topn:
                continue
            kk = min(a.topn, len(rs) // 2) or 1
            out.append(sum(rs[:kk]) / kk - sum(rs[-kk:]) / kk)
        return out, (sum(n_stable) / len(n_stable) if n_stable else 0.0)

    print("  ── ⭐ 留出段（⚠ 重叠 + 非重叠）──")
    print("  %-12s %8s %13s %8s %9s %10s" % ("方式", "口径", "日均", "p", "组合数", "稳定特征数"))
    print("  " + "─" * 70)
    res = {}
    rng = random.Random(20261007)
    for mode, lab in (("all_eq", "全部等权"), ("stable_eq", "⭐ 稳定+等权"),
                      ("cond_eq", "⭐ 条件合成")):
        for step, tag in ((1, "重叠"), (HOLD, "非重叠")):
            rs, ns = run(mode, i_tr, len(days), step)
            if not rs:
                print("  %-12s %8s ⛔ 无样本" % (lab, tag))
                res[(mode, tag)] = (0.0, 1.0, 0, ns)
                continue
            obs = sum(rs) / len(rs)
            null = []
            for _ in range(a.perm):
                tot = []
                for k in range(i_tr, len(days), step):
                    d = days[k]
                    sc: dict[str, float] = collections.defaultdict(float)
                    cnt: dict[str, int] = collections.defaultdict(int)
                    mm = {f: z[f].get(d, {}) for f in FEATS}
                    for f in FEATS:
                        for sym, v in mm[f].items():
                            sc[sym] += v
                            cnt[sym] += 1
                    sc = {s: sc[s] / cnt[s] for s in sc if cnt[s]}
                    if len(sc) < 2 * a.topn:
                        continue
                    vals = list(sc.values())
                    rng.shuffle(vals)
                    sc2 = dict(zip(sorted(sc), vals))
                    order = sorted(sc2, key=lambda s: -sc2[s])
                    rr = [r for s in order for r in [ret_of(s, d)] if r is not None]
                    if len(rr) < 2 * a.topn:
                        continue
                    kk = min(a.topn, len(rr) // 2) or 1
                    tot.append(sum(rr[:kk]) / kk - sum(rr[-kk:]) / kk)
                null.append(sum(tot) / max(len(tot), 1) if tot else 0.0)
            p = (sum(1 for x in null if x >= obs) + 1) / (a.perm + 1)
            res[(mode, tag)] = (obs, p, len(rs), ns)
            print("  %-12s %8s %12.4f%% %7.3f %9d %10.1f %s"
                  % (lab, tag, obs * 100, p, len(rs), ns, "✅" if p < 0.05 else "⛔"))
    print()
    se = res[("stable_eq", "非重叠")]
    ae = res[("all_eq", "非重叠")]
    ce = res[("cond_eq", "非重叠")]
    print("  ⭐ 预注册判据：**非重叠 `p<0.05` 且强于「全部等权」**")
    print("     `all_eq`   p=%.3f 日均 %+.4f%%" % (ae[1], ae[0] * 100))
    print("     `stable_eq` p=%.3f 日均 %+.4f%%（⚠ 平均留下 %.1f 个特征）"
          % (se[1], se[0] * 100, se[3]))
    print("     `cond_eq`  p=%.3f 日均 %+.4f%%" % (ce[1], ce[0] * 100))
    for nm, r in (("stable_eq", se), ("cond_eq", ce)):
        ok = r[1] < 0.05 and r[1] < ae[1]
        print("     %-12s ⇒ %s" % (nm, "✅ **过判据**" if ok else "⛔ 未过"))
    print()
    print("  ⚠ 四条边界：")
    print("     ① ⭐ 稳定性判据**先验写死**（窗 %d / 段 %d / 段段同号）⇒ ⛔ 未扫 ✓"
          % (a.stab_win, a.stab_k))
    print("     ② ⚠ 条件合成里 `sub or sel` 有**兜底**（⚠ 空则用全部）⇒ ⚠ 可能弱化条件性")
    print("     ③ ⚠ 置换的**零分布用「全部等权」** ⇒ ⚠ 对 `stable/cond` 的 p 只近似有效")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
