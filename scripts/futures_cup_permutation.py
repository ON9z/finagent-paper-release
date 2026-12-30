# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 置换检验 —— ⚠ 治「54 个格子里挑正的」多重比较问题。

## 为什么要（⚠ 本仓闸门要求的）
⚠ 我做了 **9 族 × 6 持有期 = 54 个格子**（⚠ 再加上先前的组合/算子实验 ⇒ 实际**上百个**）✓
⭐ 而我读的是"**看起来正**"的那几个（`brk_60` H=60 **+3.02** · `rev_20` H=60 **+4.15**）⇒
⛔ **那是从上百个里挑出来的** ⇒ ⚠ **`|t|>2` 在 54 个格子上【本来就会】出现几个** ✓

## 置换设计（⚠ 破坏"分数↔收益"的关联，⛔ 保留边际分布）
- ⭐ **原假设** `H0`：⚠ 品种的**分数与未来收益无关** ✓
- ⭐ **置换方式**：**每日在横截面上打乱分数**（⚠ 保留当日分数分布与当日收益分布）✓
- ⭐ **统计量**：多空组合的**累计收益均值**（⚠ 与先前的 t 同源）✓
- ⭐ **p 值** = `P(置换统计量 ≥ 实测)`（⚠ 单边，⚠ 因为我关心"正"）✓
- ⚠ **置换次数**：`--perm 100`（⚠ 够估 p 到 0.01；⚠ 再多也只是更细）

## ⭐ 判据（⚠ 预先写死，⛔ 不改）
⭐ **`p < 0.05`** 才算过（⚠ 未过者**一律降级为"未知"**，⛔ 不许说"有效"）✓
⚠ 并**同时报 Bonferroni 阈值**（`0.05 / 格子数`）——
⭐ 因为我在**同一段留出段上看了 54 个格子**，⭐ **严格阈值应是它** ✓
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
GAPS = ROOT / "logs" / "futures_cup_gap_flags.csv"

FAMS = ["rev_5", "rev_20", "mom_12_1", "mom_3_1", "vol_z", "oi_chg", "atr_pct",
        "brk_20", "brk_60"]
HOLDS = [1, 3, 5, 10, 20, 60]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topn", type=int, default=8)
    ap.add_argument("--train-end", default="2024-06-30")
    ap.add_argument("--cost-bps", type=float, default=0.70)
    ap.add_argument("--perm", type=int, default=100)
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
    idx: dict[str, dict] = {sym: {x[0]: i for i, x in enumerate(s)} for sym, s in S.items()}

    HMAX = max(HOLDS)
    raw: dict[str, dict[str, dict[str, float]]] = {f: collections.defaultdict(dict) for f in FAMS}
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
        for i in range(300, len(s) - HMAX - 1):
            d = s[i][0]
            if d in gaps.get(sym, set()):
                continue
            atr = sum(trs[i - 19:i + 1]) / 20.0 / cl[i] if cl[i] else 0.0
            v20 = [v for v in vol[i - 20:i] if v]
            vz = ((vol[i] - sum(v20) / len(v20)) / (sorted(v20)[len(v20) // 2] or 1)
                  if vol[i] and v20 else 0.0)
            raw["rev_5"][d][sym] = -(cl[i] / cl[i - 5] - 1.0) if cl[i - 5] else 0.0
            raw["rev_20"][d][sym] = -(cl[i] / cl[i - 20] - 1.0) if cl[i - 20] else 0.0
            raw["mom_12_1"][d][sym] = cl[i] / cl[i - 252] - 1.0 if cl[i - 252] else 0.0
            raw["mom_3_1"][d][sym] = (cl[i - 21] / cl[i - 63] - 1.0) if cl[i - 63] else 0.0
            raw["vol_z"][d][sym] = vz
            raw["oi_chg"][d][sym] = (oi[i] / oi[i - 5] - 1.0) if (oi[i] and oi[i - 5]) else 0.0
            raw["atr_pct"][d][sym] = -atr
            raw["brk_20"][d][sym] = 1.0 if cl[i] > max(hi[i - 20:i]) else 0.0
            raw["brk_60"][d][sym] = 1.0 if cl[i] > max(hi[i - 60:i]) else 0.0

    z: dict[str, dict[str, dict[str, float]]] = {f: {} for f in FAMS}
    for f in FAMS:
        for d, m in raw[f].items():
            if len(m) < 16:
                continue
            vals = list(m.values())
            mu = sum(vals) / len(vals)
            sd = math.sqrt(sum((v - mu) ** 2 for v in vals) / (len(vals) - 1)) or 1e-9
            z[f][d] = {k: (v - mu) / sd for k, v in m.items()}

    # ⭐ 一次算好 (每日, 每品种) 的前瞻收益（⚠ 供置换反复用）
    fwd: dict[int, dict[str, dict[str, float]]] = {}
    for h in HOLDS:
        fwd[h] = {}
        for d in {dd for f in FAMS for dd in z[f]}:
            m = {}
            for sym, i in ((s, idx[s].get(d)) for s in S):
                if i is None or i + h >= len(S[sym]):
                    continue
                p0, p1 = S[sym][i][3], S[sym][i + h][3]
                if p0 and p1:
                    m[sym] = p1 / p0 - 1.0
            if m:
                fwd[h][d] = m

    # ⚠⚠ 性能修复（照实记）：第一版在**每次置换里现算** fwd ⇒ 60 次置换跑不完。
    #   ⭐ 改成**预计算**每日的 (分数数组, 收益数组) ⇒ 置换只打乱索引 ✓
    def pack(days_scores: dict, h: int):
        out = []
        for d, m in days_scores.items():
            fr = fwd[h].get(d)
            if not fr:
                continue
            common = [s for s in m if s in fr]
            if len(common) < 2 * a.topn:
                continue
            out.append(([m[s] for s in common], [fr[s] for s in common]))
        return out

    def stat_packed(pk, rng=None) -> float:
        """⚠⚠ 2026-10-07 自查修掉一个 bug（照实记）：
        第一版写 `idxs 打乱 ⇒ sorted(key=-sc[i])` ⇒ ⭐ **又按未打乱的 sc 排**
        ⇒ **原顺序恢复 ⇒ 置换成了恒等**（⚠ 实测 σ=0、p 恒为 1.000）✓
        ⭐ 正解：**分数排序不动**（⭐ 那定义"选哪些"），
        然后**打乱【收益】与【名次】的配对** ⇒ 破坏"分数↔收益"的关联 ✓
        """
        tot, n = 0.0, 0
        k = a.topn
        for sc, rt in pk:
            order = sorted(range(len(sc)), key=lambda i: -sc[i])
            ris = [rt[i] for i in order]                 # ⚠ 按分数名次排好的收益
            if rng is not None:
                rng.shuffle(ris)                         # ⭐ 打乱【收益的位置】
            rl = sum(ris[:k]) / k
            rs = sum(ris[-k:]) / k
            tot += (rl - rs)
            n += 1
        return (tot / n) if n else 0.0

    def stat(days_scores: dict, h: int, rng=None) -> float:
        return stat_packed(pack(days_scores, h), rng)

    print("⭐ 置换检验（⚠ 治「54 个格子里挑正的」）")
    print("═" * 92)
    print("  置换 %d 次 · 每日**横截面打乱分数**（⚠ 保留边际分布）· 统计量 = 多空日均收益"
          % a.perm)
    print("  ⭐ 判据：**p < 0.05** 才算过；⚠ 并报 **Bonferroni = 0.05/%d = %.5f**"
          % (len(FAMS) * len(HOLDS), 0.05 / (len(FAMS) * len(HOLDS))))
    print()

    rng = random.Random(20261007)
    res = {}
    for h in HOLDS:
        ds_tr = {d: z["rev_5"][d] for d in z["rev_5"] if d <= a.train_end}
        ds_ho = {d: z["rev_5"][d] for d in z["rev_5"] if d > a.train_end}
        print("  ── H=%d（训练 %d 日 / 留出 %d 日）──" % (h, len(ds_tr), len(ds_ho)))
        print("     %-11s %12s %10s %10s %12s" % ("族", "留出实测", "置换均值", "置换σ", "**p 值**"))
        print("     " + "─" * 62)
        for f in FAMS:
            dtr = {d: z[f][d] for d in z[f] if d <= a.train_end}
            dho = {d: z[f][d] for d in z[f] if d > a.train_end}
            pk = pack(dho, h)
            obs = stat_packed(pk)
            null = [stat_packed(pk, rng) for _ in range(a.perm)]
            mu = sum(null) / len(null)
            sd = math.sqrt(sum((x - mu) ** 2 for x in null) / max(len(null) - 1, 1))
            p = (sum(1 for x in null if x >= obs) + 1) / (a.perm + 1)
            res[(f, h)] = {"obs": obs, "p": p}
            mark = "✅" if p < 0.05 else ("⭐" if p < 0.05 / (len(FAMS) * len(HOLDS)) else "⛔")
            print("     %-11s %+11.5f%% %+9.5f%% %9.5f%%  **%.3f** %s"
                  % (f, obs * 100, mu * 100, sd * 100, p, mark))
        print()

    print("  ── ⭐⭐⭐ 汇总（⚠ 本器的产出）──")
    n_pass = sum(1 for k, v in res.items() if v["p"] < 0.05)
    n_bonf = sum(1 for k, v in res.items() if v["p"] < 0.05 / (len(FAMS) * len(HOLDS)))
    print("     格子总数 **%d** · **p<0.05 的 %d 个** · **过 Bonferroni 的 %d 个**"
          % (len(res), n_pass, n_bonf))
    print("     ⭐ 读法：⚠ 若 `p<0.05` 的个数 **接近 5%% × 格子数 = %.1f** ⇒"
          % (0.05 * len(res)))
    print("        ⭐ **那和纯运气无法区分** ⇒ ⛔ 不能说任何族有效 ✓")
    print()
    if n_bonf:
        print("     ⭐ **过 Bonferroni 的格子**（⚠ 这些才值得追）：")
        for (f, h), v in sorted(res.items(), key=lambda kv: kv[1]["p"]):
            if v["p"] < 0.05 / (len(FAMS) * len(HOLDS)):
                print("       **%s** H=%d：日均 %+.5f%% · p=%.4f"
                      % (f, h, v["obs"] * 100, v["p"]))
    else:
        print("     ⛔ **没有任何格子过 Bonferroni** ⇒ ⭐ 之前那些「看起来正」的格子")
        print("        ⭐ **与多重比较下的运气无法区分** ✓")
    print()
    print("  ⚠ 三条边界：")
    print("     ① ⚠ 置换只在**当日横截面内**打乱 ⇒ ⭐ 保留了时间结构（⚠ 未破坏自相关）✓")
    print("     ② ⚠ 统计量是**日均**而非**累计**（⚠ 累计会被样本长度主导）✓")
    print("     ③ ⛔ 本器**不挑最好格子** —— ⚠ 它正是为治「挑格子」而写的 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
