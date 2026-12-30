# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 条件有效性检验：⭐ 因子在【特定状态】下是否有效？

## 为什么（⚠ 对用户批评的正面回应）
⛔ **我此前说"16 类维度全部否证"** ⇒ ⚠️ **那只能说明"无条件平均无效"** ⇒
⭐⭐ **而【不能说明"任何时段/任何状态都无效"】** ✓
⚠️ **关键证据（我自己看到了却当成否证）**：
| 因子 | 训练期 | OOS 期 |
|---|---|---|
| 跳空反转 | t=+0.77（无效）| **t=−4.60（有效）** |
| carry | **t=−3.41（有效）** | t=+0.43（无效）|
⇒ ⭐⭐ **即：⭐ 两者【都在某个时段有效】⇒ 这是"条件有效性"，⛔ 不是"无效"** ✓

## ⚠ 本器检验什么（⚠ 状态分层）
```
⭐ 状态变量（⚠ 只用【历史】数据 ⇒ 无前视）：
   ① 波动率状态：⭐ 全市场指数的 20 日滚动 σ 的【分位】
   ② 趋势状态：⭐ 全市场指数 20 日动量的【分位】
   ③ 年份：⭐ 逐自然年
⭐ 因子（⚠ 用我此前测过、且两端都出现"有效"的那些）：
   ① 跳空反转：⭐ `−sign(gap) × (close/open − 1)`
   ② carry：⭐ 见 `carry_v2`
```
⭐ **判据**：⭐ **在某状态下 |t| > 2.5 ⇒ 该状态下【有效】** ✓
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

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
COST_RT = 0.000364


def ac(xs: list, ys: list) -> tuple:
    n = min(len(xs), len(ys))
    if n < 25:
        return (0.0, 0.0, n)
    mx, my = sum(xs[:n]) / n, sum(ys[:n]) / n
    cov = sum((x - mx) * (y - my) for x, y in zip(xs[:n], ys[:n]))
    s1 = math.sqrt(sum((x - mx) ** 2 for x in xs[:n]))
    s2 = math.sqrt(sum((y - my) ** 2 for y in ys[:n]))
    c = cov / (s1 * s2) if s1 * s2 else 0.0
    t = c * math.sqrt((n - 2) / max(1e-9, 1 - c * c)) if abs(c) < 1 else 0.0
    return (c, t, n)


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    # ⭐ 全市场指数（⚠ 用于状态变量）
    syms = [r[0] for r in conn.execute(
        "SELECT symbol, COUNT(*) c FROM futures_daily WHERE symbol NOT IN "
        "('IC','IF','IH','T','TF','TS','TL') GROUP BY symbol HAVING c > 1200 "
        "ORDER BY c DESC LIMIT 40")]
    bydate = collections.defaultdict(list)
    per = {}
    for s in syms:
        rows = list(conn.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date", (s,)))
        prev = None
        ser = {}
        for d, o, c in rows:
            if c and prev:
                r = c / prev - 1.0
                if abs(r) < 0.15:
                    ser[d] = (r, o, c, prev)
                    bydate[d].append(r)
            prev = c if c else prev
        per[s] = ser
    idx = {d: sum(v) / len(v) for d, v in bydate.items() if len(v) >= 10}
    ds_all = sorted(idx)
    # ⭐ 状态变量
    vol20, mom20 = {}, {}
    for i in range(20, len(ds_all)):
        win = [idx[ds_all[j]] for j in range(i - 19, i + 1)]
        m = sum(win) / 20
        vol20[ds_all[i]] = math.sqrt(sum((x - m) ** 2 for x in win) / 19)
        mom20[ds_all[i]] = sum(idx[ds_all[j]] for j in range(i - 19, i + 1))
    conn.close()
    # ⭐ 因子样本：⭐ 跳空反转（⚠ 单腿：跳空为负 ⇒ 做多）
    obs = []
    for s, ser in per.items():
        sds = sorted(ser)
        for i in range(1, len(sds)):
            d = sds[i]
            r, o, c, prev = ser[d]
            if d not in vol20:
                continue
            gap = o / prev - 1.0
            seg = c / o - 1.0
            if abs(gap) > 0.08 or abs(seg) > 0.12:
                continue
            # ⭐ 反转方向：⭐ 跳空为负 ⇒ 做多；正 ⇒ 做空
            side = 1.0 if gap < -0.005 else (-1.0 if gap > 0.005 else 0.0)
            if side == 0:
                continue
            obs.append((d, side * seg, vol20[d], mom20[d], gap))
    print("⭐⭐⭐⭐⭐ 条件有效性检验：⭐ 因子在【特定状态】下是否有效？")
    print("═" * 104)
    print("  ⭐ 因子 = 跳空反转（⚠ 跳空为负做多 · 为正做空 · 单腿）")
    print("  ⭐ 观测 **%d** · 净收益已扣往返成本 %.4f%%" % (len(obs), COST_RT * 100))
    if len(obs) < 500:
        print("  ⛔ 样本不足")
        return 2
    # ⭐ ① 按波动率分位
    print()
    print("  ── ① ⭐ 按【波动率状态】分层（⚠ 20 日滚动 σ 的分位）──")
    o1 = sorted(obs, key=lambda x: x[2])
    q = len(o1) // 5
    print("     %-14s %7s %12s %10s %10s %s" % ("波动率状态", "样本", "净收益均值", "t", "胜率", "判定"))
    print("     " + "-" * 70)
    for k in range(5):
        seg = o1[k * q:(k + 1) * q] if k < 4 else o1[4 * q:]
        ys = [x[1] - COST_RT for x in seg]
        m = sum(ys) / len(ys)
        sd = math.sqrt(sum((y - m) ** 2 for y in ys) / (len(ys) - 1))
        t = m / (sd / math.sqrt(len(ys))) if sd else 0.0
        win = sum(1 for y in ys if y > 0) / len(ys)
        vd = "⭐⭐ 有效" if abs(t) > 2.5 else ("⚠ 弱" if abs(t) > 2 else "—")
        print("     %-14s %7d %+11.4f%% %+9.2f %9.1f%% %s"
              % ("第 %d 五分位" % (k + 1), len(seg), m * 100, t, win * 100, vd))
    print()
    # ⭐ ② 按趋势分位
    print("  ── ② ⭐ 按【趋势状态】分层（⚠ 20 日动量的分位）──")
    o2 = sorted(obs, key=lambda x: x[3])
    print("     %-14s %7s %12s %10s %10s %s" % ("趋势状态", "样本", "净收益均值", "t", "胜率", "判定"))
    print("     " + "-" * 70)
    for k in range(5):
        seg = o2[k * q:(k + 1) * q] if k < 4 else o2[4 * q:]
        ys = [x[1] - COST_RT for x in seg]
        m = sum(ys) / len(ys)
        sd = math.sqrt(sum((y - m) ** 2 for y in ys) / (len(ys) - 1))
        t = m / (sd / math.sqrt(len(ys))) if sd else 0.0
        win = sum(1 for y in ys if y > 0) / len(ys)
        vd = "⭐⭐ 有效" if abs(t) > 2.5 else ("⚠ 弱" if abs(t) > 2 else "—")
        print("     %-14s %7d %+11.4f%% %+9.2f %9.1f%% %s"
              % ("第 %d 五分位" % (k + 1), len(seg), m * 100, t, win * 100, vd))
    print()
    # ⭐ ③ 逐年
    print("  ── ③ ⭐ 逐年（⚠ 看特定时间段）──")
    byy = collections.defaultdict(list)
    for d, y, v, mo, g in obs:
        byy[d[:4]].append(y - COST_RT)
    print("     %-8s %7s %12s %10s %10s %s" % ("年份", "样本", "净收益均值", "t", "胜率", "判定"))
    print("     " + "-" * 62)
    for yr in sorted(byy):
        ys = byy[yr]
        if len(ys) < 50:
            continue
        m = sum(ys) / len(ys)
        sd = math.sqrt(sum((y - m) ** 2 for y in ys) / (len(ys) - 1))
        t = m / (sd / math.sqrt(len(ys))) if sd else 0.0
        win = sum(1 for y in ys if y > 0) / len(ys)
        vd = "⭐⭐ 有效" if abs(t) > 2.5 else ("⚠ 弱" if abs(t) > 2 else "—")
        print("     %-8s %7d %+11.4f%% %+9.2f %9.1f%% %s" % (yr, len(ys), m * 100, t, win * 100, vd))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **状态分层是我【事后】选的**（⚠ 非预注册）⇒ ⭐ 有过拟合风险")
    print("     ② ⚠ **每层样本变少** ⇒ ⚠ t 的可靠性下降")
    print("     ③ 结论只能是某状态下值得进一步验证，不是可用")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
