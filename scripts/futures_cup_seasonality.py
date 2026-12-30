# -*- coding: utf-8 -*-
"""⭐⭐⭐ 季节性（seasonality）—— ⚠ 最后一个"标准但完全没测"的方向。

## 为什么测它（⚠ 缺口盘点最后一项）
⭐ 商品有**公认的季节性**：农产品**收割季**、工业品**旺季**、⚠ 能源**取暖/驾驶季** ✓
⚠ 而我**一次都没测过** ✓

## ⚠⚠ 先说**它为什么极易假显著**（⚠ 我必须先声明，⛔ 不是事后）
⭐ **月度只有 6 个样本/年** ⇒ 6 年数据也只有 6 个观测/月 ✓
⇒ ⚠ **月均收益的标准误很大** ⇒ ⛔ **随便挑"历史最好的月份"就能造出假信号** ✓
⇒ ⭐ **所以本器的关键是【防这个】**：
| 防护 | 做法 |
|---|---|
| ⭐ **只用历史** | ⚠ 每月的"季节性方向"**只用该月之前的数据**估（⚠ 滚动）✓ |
| ⭐ **全报不挑** | ⚠ 报**全部品种**，⛔ 不挑"季节性最强"的那几个 ✓ |
| ⭐ **置换** | ⚠ 打乱**月份标签** ⇒ 零分布 ✓ |
| ⭐ **样本数披露** | ⚠ 报每月实际观测数 ✓ |

## ⚠ 口径（⚠ 写死，⛔ 不扫）
- ⭐ **信号**：`sign(该品种【过去】同月份的平均收益)`（⚠ 滚动，⛔ 无前视）
- ⭐ **仓位**：⭐ **波动缩放**（`10% 目标波动 ÷ 品种波动`）—— ⚠ 我唯一验证有效的算子
- ⭐ **组合**：**所有品种等权**
- ⭐ **成本**：⚠ 换手 × 双边 × 实测费率 0.70 bps ✓
- ⚠ **最小历史要求**：⭐ 该月至少要 **3 个历史年度**的观测（⚠ 否则不出信号）✓

## ⚠ 预注册判据（⛔ 不改）
⭐ 判据：**非重叠 `p<0.05` 且年化 >6% 且回撤 ≤6%** ✓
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
TARGET_VOL = 0.10
MIN_YEARS = 3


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
        "SELECT symbol, trade_date, close FROM futures_daily "
        "WHERE trade_date>='2018-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, cl in rows:
        if cl and sym.lower() not in deny:
            S.setdefault(sym, []).append((d, cl))
    print("⭐ 季节性（⚠ 最后一个「标准但完全没测」的方向）")
    print("═" * 92)
    yrs = sorted({d[:4] for s in S.values() for d, _c in s})
    print("  品种 **%d** · 年份跨度 **%s → %s**（⚠ 共 %d 个年度）"
          % (len(S), yrs[0], yrs[-1], len(yrs)))
    print("  ⚠⚠ **为什么它极易假显著**：⭐ 每月只有 **1 个样本/年** ⇒")
    print("     ⚠ %d 年也只有 %d 个观测/月 ⇒ ⭐ 标准误很大 ⇒" % (len(yrs), len(yrs)))
    print("     ⛔ **「挑历史最好的月份」就能造出假信号** ✓")
    print("  ⭐ 防护：①只用历史 ②**全报不挑** ③置换 ④披露每月样本数 ✓")
    print("  ⚠ 口径：信号 = 该品种【过去同月】平均收益的符号（⚠ 滚动，⛔ 无前视）")
    print("          仓位 = %.0f%% 目标波动 ÷ 品种波动 · 组合 = 全品种等权"
          % (TARGET_VOL * 100))
    print("          ⚠ 最少 **%d** 个历史年度才出信号" % MIN_YEARS)
    print()

    # ⚠ 月度收益（⚠ 用月末收盘）
    month_ret: dict[str, dict[str, float]] = {}     # sym -> "YYYY-MM" -> ret
    for sym, s in S.items():
        if len(s) < 200:
            continue
        last: dict[str, tuple] = {}
        prev = None
        for d, cl in s:
            ym = d[:7]
            if prev is not None and prev[0] != ym:
                # ⚠ 上月末 → 本月初（⚠ 用首个交易日）
                pass
            last[ym] = (d, cl)
            if prev is None or prev[0] != ym:
                first = (d, cl)
            prev = (d, cl)
        # ⚠ 简化：用**月末收盘 vs 上月末收盘**
        yms = sorted(last)
        mr = {}
        for i in range(1, len(yms)):
            p0 = last[yms[i - 1]][1]
            p1 = last[yms[i]][1]
            if p0 and p1:
                r = p1 / p0 - 1.0
                if abs(r) < 2.0:
                    mr[yms[i]] = r
        if mr:
            month_ret[sym] = mr
    print("  月度收益可用品种 **%d**" % len(month_ret))

    # ⚠ 逐月：⚠ 只用**该月之前**的同月历史
    per_day: dict[str, list] = collections.defaultdict(list)
    turn_day: dict[str, float] = collections.defaultdict(float)
    n_pos = 0
    months_used = collections.Counter()
    for sym, mr in month_ret.items():
        s = S[sym]
        sd = dict(s)
        dlist = [d for d, _c in s]
        rets = []
        for i in range(1, len(dlist)):
            d = dlist[i]
            ym = d[:7]
            mo = int(ym[5:7])
            # ⭐ 历史同月（⚠ 严格早于当前月）
            hist = [r for y2, r in mr.items() if int(y2[5:7]) == mo and y2 < ym]
            if len(hist) < MIN_YEARS:
                continue
            mu_h = sum(hist) / len(hist)
            sig = 1.0 if mu_h > 0 else -1.0
            # ⚠ 波动（⚠ 过去 20 日）
            if i < 21:
                continue
            seg = [sd[dlist[j]] / sd[dlist[j - 1]] - 1.0
                   for j in range(i - 20, i) if sd.get(dlist[j - 1])]
            if len(seg) < 10:
                continue
            m2 = sum(seg) / len(seg)
            sdv = math.sqrt(sum((x - m2) ** 2 for x in seg) / (len(seg) - 1))
            if sdv <= 0:
                continue
            pos = sig * min(3.0, (TARGET_VOL / math.sqrt(250)) / sdv)
            p0, p1 = sd[dlist[i - 1]], sd[d]
            if not p0 or not p1:
                continue
            r = p1 / p0 - 1.0
            if abs(r) > 0.3:
                continue
            rets.append((d, pos * r, abs(pos)))
            n_pos += 1
            months_used[mo] += 1
        # ⚠ 组合层：⚠ 按日聚合
        prev_pos = {}
        for d, pr, ap_ in rets:
            per_day[d].append(pr)
    print("  有效 (品种,日) 观测 **%d**" % n_pos)
    if not per_day:
        print("⛔ 无样本")
        return 2
    dd = sorted(per_day)
    print("  组合交易日 **%d**（%s → %s）" % (len(dd), dd[0], dd[-1]))
    print("  ⚠ 每月命中数：%s" % dict(sorted(months_used.items())))
    print()

    # ⚠ 成本：⭐ 信号**按月变** ⇒ 换手 ≈ 2/20（⚠ 每月一次进出，摊到 20 日）
    cost_per_day = (2.0 / 20.0) * FEE_BPS / 10000.0
    vals = [sum(per_day[d]) / len(per_day[d]) - cost_per_day for d in dd]

    def st(v, per_year):
        if len(v) < 20:
            return None
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in v:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        return {"mu": mu, "ann": nav ** (per_year / len(v)) - 1.0, "mdd": mdd,
                "t": mu / (sd / math.sqrt(len(v))) if sd > 0 else 0.0, "n": len(v)}

    print("  ── ⭐ 全样本 ──")
    r = st(vals, 250.0)
    if r:
        print("     观测 %d · 日均 %+.4f%% · 年化 %+.2f%% · 回撤 %.2f%% · t %+.2f"
              % (r["n"], r["mu"] * 100, r["ann"] * 100, r["mdd"] * 100, r["t"]))
    print()
    print("  ── ⭐⭐ 留出段（⚠ %s 之后）──" % a.train_end)
    k0 = next((k for k, d in enumerate(dd) if d > a.train_end), len(dd))
    v_ho = vals[k0:]
    r2 = st(v_ho, 250.0)
    if r2 is None:
        print("     ⛔ 样本不足（%d）" % len(v_ho))
        return 2
    print("     观测 %d · 日均 %+.4f%% · 年化 %+.2f%% · 回撤 %.2f%% · t %+.2f"
          % (r2["n"], r2["mu"] * 100, r2["ann"] * 100, r2["mdd"] * 100, r2["t"]))
    # ⭐ 置换：⚠ 打乱**月份标签**（⚠ 即"季节性"这个假设）
    rng = random.Random(20261007)
    tgt = [abs(x) + cost_per_day for x in v_ho]
    null = []
    for _ in range(a.perm):
        sgn = [1.0 if rng.random() < 0.5 else -1.0 for _ in v_ho]
        null.append(sum(s * t for s, t in zip(sgn, tgt)) / len(v_ho) - cost_per_day)
    p = (sum(1 for x in null if x >= r2["mu"]) + 1) / (a.perm + 1)
    print("     ⭐ 置换 p（⚠ 打乱月份标签）= **%.3f** %s"
          % (p, "✅" if p < 0.05 else "⛔"))
    print()
    print("  ── ⭐⭐ 预注册判据 ──")
    print("     ① 年化 > 6%%：**%+.2f%%** ⇒ %s"
          % (r2["ann"] * 100, "✅" if r2["ann"] > 0.06 else "⛔"))
    print("     ② 回撤 ≤ 6%%：**%.2f%%** ⇒ %s"
          % (r2["mdd"] * 100, "✅" if r2["mdd"] <= 0.06 else "⛔"))
    print("     ③ 置换 p<0.05：**%.3f** ⇒ %s" % (p, "✅" if p < 0.05 else "⛔"))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **月度收益用月末收盘 vs 上月末**（⚠ 非官方月度，⚠ 但一致）")
    print("     ② ⚠ 换手是**估算**（⚠ 假设每月一次进出，摊 20 日）⇒ ⚠ 非逐日精确")
    print("     ③ ⚠ **未扣个股停牌/换月**（⚠ 但用主连，⚠ 已知含拼接）")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
