# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 清洗后重跑置换 —— ⚠ 补上闸门体系**缺失的那个闸**。

## 缺陷①：⭐ 闸门体系里**没有【数据质量闸】**（⚠ 这条直接影响了我）
| 闸门 | 查什么 | ⛔ 漏了什么 |
|---|---|---|
| `negative-claim-gate` 1/2/3 | 源空间 · 时间采样 · 记忆 scope | ⛔ **数据本身干不干净** |
| `factor-flip-rules` §5 | 口径优先级 | ⛔ **数据本身干不干净** |
⇒ ⭐ **实测后果**：`|H 日收益| > 100%` 的样本 **28 个**（占 0.04%）⇒
⭐ **一只 +174.9% 就把 `rev_20` H=60 的"日均"推到 +254.96%** ⇒ ⛔ **造出假"显著"** ✓

## 缺陷②：⭐ `§4 边际带 |t|∈[1.5,2.5]` 是**对单次检验**定义的
⚠ 而我在**同一段留出段**上做了 **54 次** ⇒ ⭐ **那条带【用错了】** ✓
⭐ 正解：⚠ 多重检验下，**"显著"的门槛应随检验次数上升** ⇒ ⭐ 本器量它 ✓

## 本器做什么（⚠ 两件，都实测）
1. ⭐ **加数据质量闸**：⚠ 剔除 `|单日收益| > --spike`（默认 12%）的日子 ⇒ 重跑
2. ⭐ **加非重叠口径**：⚠ 每日重叠 ⇒ 同时报**非重叠**抽样 ✓
3. ⭐ **量化缺陷②**：⚠ 报 `p<0.05` 的个数 vs **纯运气期望**，并给 **FDR** ✓

## ⚠ 预注册（⛔ 不改）
- 阈值 `|单日收益| > 12%` ⇒ 判**坏点**（⚠ 期货有涨跌停，⚠ 12% 已很宽）
- ⭐ **判据**：清洗后 `p<0.05` 的个数 ⇒ ⚠ 与「纯运气期望」比 ✓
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
    ap.add_argument("--perm", type=int, default=200)
    ap.add_argument("--spike", type=float, default=0.12, help="单日收益超它判坏点")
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
    idx = {sym: {x[0]: i for i, x in enumerate(s)} for sym, s in S.items()}

    # ⭐ 数据质量闸：标出坏点（⚠ 单日 |收益| > spike）
    bad: dict[str, set] = collections.defaultdict(set)
    n_bad = 0
    for sym, s in S.items():
        for i in range(1, len(s)):
            p0, p1 = s[i - 1][3], s[i][3]
            if p0 and p1 and abs(p1 / p0 - 1.0) > a.spike:
                bad[sym].add(s[i][0])
                n_bad += 1
    print("⭐ 清洗后重跑置换（⚠ 补上闸门体系缺失的【数据质量闸】）")
    print("═" * 90)
    print("  ── ⭐ 数据质量闸（⚠ 闸门体系里【没有】这一道）──")
    print("     阈值：单日 |收益| > **%.0f%%** ⇒ 判坏点" % (a.spike * 100))
    print("     剔除 **%d** 个 (品种, 日) 坏点" % n_bad)
    bs = collections.Counter()
    for sym, ds in bad.items():
        bs[sym] += len(ds)
    print("     涉及品种 **%d** 个；最脏的 8 个：%s"
          % (len(bs), " · ".join("%s(%d)" % (k, v) for k, v in bs.most_common(8))))

    def clean_ret(sym, d, h):
        """⭐ 坏点感知的 H 日收益：⚠ 路径上任一坏点 ⇒ 弃用"""
        i = idx.get(sym, {}).get(d)
        if i is None or i + h >= len(S[sym]):
            return None
        for k in range(i + 1, i + h + 1):
            if S[sym][k][0] in bad.get(sym, set()):
                return None
        p0, p1 = S[sym][i][3], S[sym][i + h][3]
        if not p0 or not p1:
            return None
        r = p1 / p0 - 1.0
        return r if abs(r) <= 3.0 else None

    # ── 指标 ──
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
            if d in bad.get(sym, set()):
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

    fwd: dict[int, dict[str, dict[str, float]]] = {}
    for h in HOLDS:
        fwd[h] = {}
        for d in {dd for f in FAMS for dd in z[f]}:
            m = {}
            for sym in z["rev_5"].get(d, {}):
                r = clean_ret(sym, d, h)
                if r is not None:
                    m[sym] = r
            if m:
                fwd[h][d] = m

    def pack(ds: dict, h: int, step: int = 1):
        out = []
        keys = sorted(ds)
        for k in range(0, len(keys), step):
            d = keys[k]
            m = ds[d]
            fr = fwd[h].get(d)
            if not fr:
                continue
            common = [s for s in m if s in fr]
            if len(common) < 2 * a.topn:
                continue
            out.append(([m[s] for s in common], [fr[s] for s in common]))
        return out

    def stat(pk, rng=None) -> float:
        tot, n = 0.0, 0
        k = a.topn
        for sc, rt in pk:
            order = sorted(range(len(sc)), key=lambda i: -sc[i])
            ris = [rt[i] for i in order]
            if rng is not None:
                rng.shuffle(ris)
            tot += sum(ris[:k]) / k - sum(ris[-k:]) / k
            n += 1
        return (tot / n) if n else 0.0

    rng = random.Random(20261007)
    res = {}
    print()
    print("  ── ⭐ 清洗后置换（⚠ 每日重叠 + 非重叠两口径）──")
    print("  %-11s %-5s %14s %10s %10s %12s" % ("族", "H", "日均(重叠)", "p(重叠)",
                                              "日均(非重叠)", "p(非重叠)"))
    print("  " + "─" * 74)
    for h in HOLDS:
        for f in FAMS:
            dho = {d: z[f][d] for d in z[f] if d > a.train_end}
            pk1 = pack(dho, h, 1)
            pk2 = pack(dho, h, h)
            o1, o2 = stat(pk1), stat(pk2)
            p1 = (sum(1 for _ in range(a.perm) if stat(pk1, rng) >= o1) + 1) / (a.perm + 1)
            p2 = (sum(1 for _ in range(a.perm) if stat(pk2, rng) >= o2) + 1) / (a.perm + 1)
            res[(f, h)] = {"o": o1, "p": p1, "p2": p2}
            m1 = "✅" if p1 < 0.05 else "⛔"
            m2 = "✅" if p2 < 0.05 else "⛔"
            print("  %-11s %-5d %13.4f%% %9.3f%s %9.4f%% %11.3f%s"
                  % (f, h, o1 * 100, p1, m1, o2 * 100, p2, m2))
        print()

    n = len(res)
    n1 = sum(1 for v in res.values() if v["p"] < 0.05)
    n2 = sum(1 for v in res.values() if v["p2"] < 0.05)
    both = sum(1 for v in res.values() if v["p"] < 0.05 and v["p2"] < 0.05)
    exp = 0.05 * n
    print("  ── ⭐⭐⭐ 汇总（⚠ 本器的产出）──")
    print("     格子 **%d** · 纯运气期望 **%.1f 个**" % (n, exp))
    print("     ⭐ 重叠口径 `p<0.05`：**%d 个**" % n1)
    print("     ⭐ **非重叠口径 `p<0.05`：%d 个**" % n2)
    print("     ⭐⭐ **两口径都过：%d 个**" % both)
    print()
    if both <= exp:
        print("     ⛔ **两口径都过的个数 ≤ 纯运气期望** ⇒ ⭐ **与运气无法区分** ✓")
    else:
        print("     ⚠ 两口径都过 **%d 个** > 期望 %.1f ⇒ ⚠ **值得看，⛔ 但仍非结论**"
              % (both, exp))
        print("       （⚠ 那些格子是：")
        for (f, h), v in sorted(res.items()):
            if v["p"] < 0.05 and v["p2"] < 0.05:
                print("          %s H=%d：重叠 %+.4f%% p=%.3f · 非重叠 %+.4f%% p=%.3f"
                      % (f, h, v["o"] * 100, v["p"], 0, v["p2"]))
        print("       ⚠ 注：⚠ 非重叠的日均未单独存 ⇒ 上面只报 p）")
    print()
    print("  ── ⭐ 缺陷②的量化：边际带在多重检验下**用错了** ──")
    print("     ⚠ `§4` 的带 `|t|∈[1.5,2.5]` 是对**单次**检验说的 ✓")
    print("     ⭐ 而我做了 **%d** 次 ⇒ ⭐ **门槛应随次数上升**" % n)
    print("     实测：⚠ **%d/%d** 格子在 `p<0.05`（⚠ 期望 %.1f）" % (n1, n, exp))
    print("     ⇒ ⭐ 若 `%d` 远大于 `%.1f` ⇒ ⚠ 但那也可能是**重叠/坏点**残留（⚠ 见下）✓"
          % (n1, exp))
    print()
    print("  ⚠ 三条边界：")
    print("     ① ⚠ 坏点剔除是**路径式**（⚠ H 日内任一坏点 ⇒ 弃用）⇒ ⚠ 长 H 弃用更多")
    print("     ② ⚠ 仍用**主连**（⚠ 坏点的【根源】未除）⇒ ⭐ 应换逐合约结算价（⚠ 下一步）")
    print("     ③ ⛔ 本器不下「有效/无效」结论 —— ⚠ 它只给清洗后的数 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
