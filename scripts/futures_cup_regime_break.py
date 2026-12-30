# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 追线索：⭐ **2025-03 是不是市场结构断点？**

## 为什么（⚠ 两个独立因子都指向它）
| # | 因子 | 数据源 | 训练期 | OOS 期 |
|---|---|---|---|---|
| **1** | 跳空反转（时序）| `percontract_cache`（新浪逐合约）| t=+0.77（无）| **t=−4.60**（有）|
| **2** | carry（期限结构）| 同上 | **t=−3.41**（有）| t=+0.43（无）|
⇒ ⭐⭐ **两者的切分点都在 `2025-03` 附近** ⇒ ⭐ **可能是【真实的结构变化】** ✓

## ⚠ 本器检验什么（⚠ 用最干净的统计）
```
⭐ H1：⭐ 波动率在 2025-03 前后变了（⚠ 用主连日收益的滚动 σ）
⭐ H2：⭐ 自相关变了（⚠ 用日收益的一阶自相关）
⭐ H3：⭐ 趋势/反转强度变了（⚠ 用 5 日动量的自相关）
⭐ H4：⭐ 换月跳空的分布变了（⚠ 用主连 open/prev_close 的尾部）
```
⚠️ **判据**：⭐ **若某一项在 2025-03 前后有【显著差异】⇒ 断点存在** ✓
"""
from __future__ import annotations

import argparse
import collections
import math
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
CUT = "2025-03-01"


def stat(xs: list) -> tuple:
    n = len(xs)
    if n < 3:
        return (0.0, 0.0)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, sd)


def welch(a: list, b: list) -> float:
    """⭐ Welch t（⚠ 不等方差）"""
    if len(a) < 5 or len(b) < 5:
        return 0.0
    ma, sa = stat(a)
    mb, sb = stat(b)
    se = math.sqrt(sa ** 2 / len(a) + sb ** 2 / len(b))
    return (ma - mb) / se if se else 0.0


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    syms = [r[0] for r in conn.execute(
        "SELECT symbol, COUNT(*) c FROM futures_daily GROUP BY symbol "
        "HAVING c > 1200 ORDER BY c DESC LIMIT 30")]
    print("⭐⭐⭐⭐⭐ 追线索：2025-03 是不是市场结构断点？")
    print("═" * 104)
    print("  ⭐ 品种 **%d** 个（⚠ 库中历史最长的 30 个）· 断点 = **%s**" % (len(syms), CUT))
    print()
    pre_sig, post_sig = [], []
    pre_ac, post_ac = [], []
    pre_mom, post_mom = [], []
    pre_gap, post_gap = [], []
    for s in syms:
        rows = list(conn.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date", (s,)))
        if len(rows) < 800:
            continue
        cl = [(d, c) for d, o, c in rows if c]
        rets = []
        for i in range(1, len(cl)):
            if cl[i - 1][1]:
                rets.append((cl[i][0], cl[i][1] / cl[i - 1][1] - 1.0))
        gaps = [(d, o / pc - 1.0) for (d, o, c), (pd, po, pc) in
                zip(rows[1:], rows[:-1]) if pc and o]
        pre_r = [r for d, r in rets if d < CUT]
        post_r = [r for d, r in rets if d >= CUT]
        if len(pre_r) < 100 or len(post_r) < 100:
            continue
        pre_sig.append(stat(pre_r)[1])
        post_sig.append(stat(post_r)[1])
        # ⭐ 一阶自相关
        def ac1(xs):
            m = sum(xs) / len(xs)
            num = sum((xs[i] - m) * (xs[i - 1] - m) for i in range(1, len(xs)))
            den = sum((x - m) ** 2 for x in xs)
            return num / den if den else 0.0
        pre_ac.append(ac1(pre_r))
        post_ac.append(ac1(post_r))
        # ⭐ 5 日动量自相关（⚠ 反转/动量强度）
        def mom_ac(xs, k=5):
            if len(xs) < 2 * k + 20:
                return 0.0
            m5 = [sum(xs[i - k:i]) for i in range(k, len(xs))]
            f1 = xs[k:]
            n = min(len(m5), len(f1))
            return ac1([m5[i] + f1[i] for i in range(n)])
        pre_mom.append(mom_ac(pre_r))
        post_mom.append(mom_ac(post_r))
        pg = [g for d, g in gaps if d < CUT]
        qg = [g for d, g in gaps if d >= CUT]
        pre_gap.append(stat(pg)[1] if len(pg) > 50 else 0.0)
        post_gap.append(stat(qg)[1] if len(qg) > 50 else 0.0)
    conn.close()
    print("  ── ⭐ 检验（⚠ Welch t · ⭐ |t|>2.58 ⇒ 显著）──")
    print("  %-28s %12s %12s %10s %s" % ("量", "断点前", "断点后", "t", "判定"))
    print("  " + "-" * 70)
    rows = [
        ("⭐ 日波动率（均值）", pre_sig, post_sig),
        ("⭐ 一阶自相关（均值）", pre_ac, post_ac),
        ("⭐ 5日动量自相关（均值）", pre_mom, post_mom),
        ("⭐ 跳空波动率（均值）", pre_gap, post_gap),
    ]
    for name, x, y in rows:
        mx, _ = stat(x)
        my, _ = stat(y)
        t = welch(x, y)
        vd = "⭐ 显著" if abs(t) > 2.58 else ("⚠ 弱" if abs(t) > 2 else "—")
        print("  %-28s %+12.6f %+12.6f %+10.2f %s" % (name, mx, my, t, vd))
    print()
    print("  ── ⭐⭐ 结论 ──")
    ts = [abs(welch(x, y)) for _, x, y in rows]
    if max(ts) > 2.58:
        print("     **至少一项在 2025-03 前后显著不同 ⇒ 支持结构断点假设**")
    else:
        print("     四项都不显著 ⇒ 不支持简单的波动率或自相关断点")
        print("     ⇒ ⭐ 那么两个因子的符号反转更可能是【噪声】或【我构造的伪影】")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **断点日期 `2025-03-01` 是我【从两个因子的 OOS 切分点】反推的**（⚠ 非外生）")
    print("     ② ⚠ 只测了 4 个统计量（⚠ 非穷尽）")
    print("     ③ 若找不到断点 ⇒ 那两个因子的符号反转就是噪声")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
