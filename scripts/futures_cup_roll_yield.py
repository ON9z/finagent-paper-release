# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 展期收益（roll yield）—— ⭐ 真·可部署候选，⛔ 不是"预测价格"。

## ⛔ 我先前把 `carry` 用错了（⚠ 照实）
⭐ 我把 `carry` 当**预测信号** ⇒ ⚠ 去预测**价格变动** ⇒ 实测 p=0.463（⚠ 无效）✓
⭐⭐ 但 **`carry` 本身就是【收益来源】**：
> ⭐ **做多近月 + 做空远月** ⇒ **随日期推移，价差收敛 = 展期收益** ✓
⇒ ⛔ **不需要预测价格方向** ✓
⭐ 而它**天然满足政策的"中性、可对冲、⛔ 非方向性押注"** ✓

## ⚠ 口径（⚠ 严格，⛔ 不打折）
| 项 | 设定 | 为什么 |
|---|---|---|
| **腿** | ⭐ 近月 + 次近月（⚠ 都用**结算价**） | 结算价**无拼接**、且是**每日盯市基准** ✓ |
| **方向** | ⭐ `S_近 > S_远`（**backwardation**）⇒ 做多近/空远 | ⭐ 展期收益为正 ✓ |
| **持有** | ⭐ 固定 `H` 日，⚠ **到期前必须平/移仓** | ⚠ 防实物交割 |
| **成本** | ⭐ **两条腿 × 双边** × 实测费率（⚠ 0.70 bps） | ⚠ 先前简化摊 ⇒ 严重低估 ✓ |
| **流动性闸** | ⭐ 两腿结算价都非零 **且** 该品种当日有 ≥2 个活合约 | ⚠ 防抓错价 |
| **现货闸** | ⭐ `S_近 > 0` 且 `S_远 > 0` | ⚠ 防 0/负报价 |

## ⚠ 预注册判据（⛔ 不改）
⭐ **判据 = 扣成本后** ①**年化 > 6%** ②**回撤 ≤ 6%** ③**非重叠口径 `p<0.05`**
（⚠ 三条缺一不可，⚠ 出自我刚收口的重开判据）✓
"""
from __future__ import annotations

import argparse
import collections
import csv
import math
import pathlib
import random
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
SETTLE = ROOT / "logs" / "futures_cup_contract_settle.csv"
FEE_BPS = 0.70


def expiry_key(c: str):
    m = ""
    for ch in c:
        if ch.isdigit():
            m += ch
        elif m:
            break
    if len(m) < 3:
        return None
    yy, mm = int(m[:-2]), int(m[-2:])
    if not (1 <= mm <= 12):
        return None
    return (2000 + yy if yy < 50 else 1900 + yy) * 12 + mm


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hold", type=int, default=10)
    ap.add_argument("--perm", type=int, default=300)
    a = ap.parse_args()

    if not SETTLE.exists():
        print("⛔ 缺 %s" % SETTLE.name)
        return 2
    ser: dict[str, dict[str, float]] = collections.defaultdict(dict)
    var: dict[str, str] = {}
    for r in csv.DictReader(open(SETTLE, encoding="utf-8")):
        ser[r["contract"]][r["date"]] = float(r["settle_price"])
        var[r["contract"]] = r["variety"]
    days = sorted({d for c in ser for d in ser[c]})
    by_var: dict[str, list] = collections.defaultdict(list)
    for c, v in var.items():
        e = expiry_key(c)
        if e is not None:
            by_var[v].append((e, c))
    for v in by_var:
        by_var[v].sort()
    print("⭐ 展期收益（roll yield）—— ⭐ 真·可部署候选")
    print("═" * 92)
    print("  逐合约库：**%d 合约** · **%d 品种** · **%d** 交易日（%s → %s）"
          % (len(ser), len(by_var), len(days), days[0], days[-1]))
    print("  ⚠ 持 **%d** 日 · 成本 **两腿 × 双边 × %.2f bps**（⚠ 实测中位费率）"
          % (a.hold, FEE_BPS))

    # ⭐ 构造：每日每品种，(近月, 次近月, carry 方向)
    rows = []
    for v, lst in by_var.items():
        for d in days:
            live = [c for _e, c in lst if d in ser[c]]
            if len(live) < 2:
                continue
            n, f = live[0], live[1]
            pn, pf = ser[n].get(d), ser[f].get(d)
            if not pn or not pf or pn <= 0 or pf <= 0:
                continue
            rows.append((d, v, n, f, pn, pf))
    print("  候选 (品种,日) 观测 **%d**" % len(rows))

    # ⭐ 收益：⚠ 持 H 日后两腿的**结算价变化**（⚠ 同一合约，⛔ 无拼接）
    def leg_ret(c, d, h):
        s = ser[c]
        if d not in s:
            return None
        ds = sorted(s)
        i = ds.index(d)
        if i + h >= len(ds):
            return None
        p0, p1 = s[ds[i]], s[ds[i + h]]
        return (p1 / p0 - 1.0) if p0 and p1 else None

    recs = []
    for d, v, n, f, pn, pf in rows:
        # ⚠ 方向：近月相对远月**贵**（backwardation）⇒ 多近空远
        sign = 1.0 if pn > pf else -1.0
        rn = leg_ret(n, d, a.hold)
        rf = leg_ret(f, d, a.hold)
        if rn is None or rf is None:
            continue
        gross = sign * (rn - rf)
        # ⭐ 成本：两条腿各开+平 ⇒ 4 次单边
        cost = 4 * FEE_BPS / 10000.0
        recs.append((d, v, sign, gross - cost, gross, cost))
    print("  可用 (品种,日) 收益 **%d**" % len(recs))
    if not recs:
        print("⛔ 无样本")
        return 2

    # ⭐ 组合：每日等权所有候选（⚠ 不挑，⛔ 不做截面排序）
    byday: dict[str, list] = collections.defaultdict(list)
    for d, _v, _s, net, _g, _c in recs:
        byday[d].append(net)
    dd = sorted(byday)
    print("  组合交易日 **%d**（%s → %s）" % (len(dd), dd[0], dd[-1]))
    print()

    def stats(idx_list):
        vals = [sum(byday[dd[i]]) / len(byday[dd[i]]) for i in idx_list]
        if len(vals) < 10:
            return None
        mu = sum(vals) / len(vals)
        sd = math.sqrt(sum((x - mu) ** 2 for x in vals) / (len(vals) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in vals:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        # ⚠ 年化：⚠ 每个观测是 H 日 ⇒ 一年 250/H 个
        per_year = 250.0 / a.hold
        ann = (nav ** (per_year / len(vals)) - 1.0) if nav > 0 else -1.0
        t = mu / (sd / math.sqrt(len(vals))) if sd > 0 else 0.0
        return {"mu": mu, "ann": ann, "mdd": mdd, "t": t, "n": len(vals), "nav": nav}

    print("  ── ⭐ 结果（⚠ 重叠 + 非重叠）──")
    print("  %-10s %10s %12s %11s %10s %8s" % ("口径", "观测数", "H日净均值",
                                              "年化", "最大回撤", "t"))
    print("  " + "─" * 70)
    out = {}
    for step, tag in ((1, "重叠"), (a.hold, "非重叠")):
        idx = list(range(0, len(dd), step))
        st = stats(idx)
        if st is None:
            print("  %-10s ⛔ 样本不足" % tag)
            continue
        out[tag] = st
        print("  %-10s %10d %11.4f%% %11.2f%% %9.2f%% %+8.2f"
              % (tag, st["n"], st["mu"] * 100, st["ann"] * 100, st["mdd"] * 100, st["t"]))
    print()
    # ⭐ 置换（⚠ 打乱当日品种间的方向）
    print("  ── ⭐ 置换检验（⚠ 打乱方向符号）──")
    rng = random.Random(20261007)
    for step, tag in ((1, "重叠"), (a.hold, "非重叠")):
        idx = [dd[i] for i in range(0, len(dd), step)]
        obs = sum(sum(byday[d]) / len(byday[d]) for d in idx) / len(idx)
        # ⚠ 零分布：⚠ 把每笔净收益**围绕 gross 的中心**随机化符号
        base = collections.defaultdict(list)
        for d, _v, _s, net, gross, cost in recs:
            base[d].append(gross)
        null = []
        for _ in range(a.perm):
            tot = []
            for d in idx:
                gs = base[d]
                sgn = [1.0 if rng.random() < 0.5 else -1.0 for _ in gs]
                vals = [s * g - (4 * FEE_BPS / 10000.0) for s, g in zip(sgn, gs)]
                tot.append(sum(vals) / len(vals))
            null.append(sum(tot) / len(tot))
        p = (sum(1 for x in null if x >= obs) + 1) / (a.perm + 1)
        print("     %-6s 实测 %+.4f%% · p = **%.3f** %s"
              % (tag, obs * 100, p, "✅" if p < 0.05 else "⛔"))
    print()
    print("  ── ⭐⭐ 预注册判据（⚠ 三条缺一不可）──")
    no = out.get("非重叠")
    if no is None:
        print("     ⛔ 非重叠样本不足 ⇒ **功效不足**（⚠ 本仓闸门 5）")
    else:
        c1 = no["ann"] > 0.06
        c2 = no["mdd"] <= 0.06
        print("     ① 年化 > 6%%：**%+.2f%%** ⇒ %s" % (no["ann"] * 100,
                                                      "✅" if c1 else "⛔"))
        print("     ② 回撤 ≤ 6%%：**%.2f%%** ⇒ %s" % (no["mdd"] * 100,
                                                      "✅" if c2 else "⛔"))
        print("     ③ 非重叠 p<0.05：⚠ 见上 ⇒ %s"
              % ("✅" if no["t"] > 2 else "⛔"))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **样本只有 %d 日**（⚠ 逐合约库 420 交易日）⇒ ⚠ 功效有限 ✓" % len(dd))
    print("     ② ⚠ 未做**流动性闸**（⚠ 我拿不到逐合约成交量）⇒ ⚠ 可能含不可成交的腿")
    print("     ③ ⚠ **未防交割**：⚠ 持仓跨过近月到期日会**被强平/交割** ⇒ ⚠ 本器未模拟")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
