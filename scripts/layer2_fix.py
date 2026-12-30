# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 修层 2 口径（⚠️ 组合回测里 −0.0312% vs 单独测 t=+13~19 ⇒ 矛盾）。

## ⚠️ 矛盾（⚠️ 照实）
| 场景 | 结果 |
|---|---|
| ⚠️ 单独测（我的层 2 脚本）| ⭐ **t=+13.46 ~ +19（四重 OOS）** |
| ⚠️ 组合回测里 | ⛔ **−0.0312% · t=−1.49** |
⇒ ⭐ **必须查清：⭐ 是口径错还是我之前的结论错** ✓

## ⚠️ 口径分析（⚠️ 关键）
```
⭐ 层 2 = σ归一跳空反转
⭐ 信号 = `gap_z(d) = (open(d)/close(d−1) − 1) / σ20`
⭐ 方向 = 反转（z>0 ⇒ 做空）
⭐ 目标 = 【当日 D 的日段】 = `close(d)/open(d) − 1`
⇒ ⭐ **即：⭐ 信号与目标【同一天】**（⚠️ gap 在开盘时已知 ⇒ ✅ 无前视）
⇒ ⛔ **而我在组合回测里用了 `d` 的信号预测 `d+1`** ⇒ ⚠️ **错了一天** ✓
"""
from __future__ import annotations

import collections
import math
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
COST = 0.00020
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}


def st(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 修层2口径（⚠ 查 −0.0312% vs t=+13~19 的矛盾）")
    print("═" * 104)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    syms = [s for s in syms if s not in DEAD]
    px = {}
    for s in syms:
        px[s] = list(mc.execute(
            "SELECT trade_date, open, close, volume FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date", (s,)))
    mc.close()
    print("  ⭐ 品种 = %d" % len(syms))
    print()
    # ⭐ 建观测（⚠️ 两套口径对比）
    obs_same = []   # ⭐ 口径 A：⭐ 信号 gap(d) ⇒ 目标 seg(d)  ← ⚠️ 我原来的
    obs_next = []   # ⭐ 口径 B：⭐ 信号 gap(d) ⇒ 目标 seg(d+1) ← ⚠️ 组合回测里的
    for s in syms:
        rows = [r for r in px[s] if r[1] and r[2] and r[3]]
        if len(rows) < 300:
            continue
        # ⭐ 流动性（⚠️ 剔除死品种）
        vol = sum(r[3] for r in rows[-250:]) / 250
        if vol < 5000:
            continue
        # ⚠️ 注意：`gs` 必须与 `rows` 等长（⚠️ 下标一一对应）
        gs = [0.0] * len(rows)
        for i in range(1, len(rows)):
            pc = rows[i - 1][2]
            op = rows[i][1]
            gs[i] = (op / pc - 1.0) if pc else 0.0
        for i in range(21, len(rows)):
            w = gs[i - 20:i]
            mu = sum(w) / len(w)
            sd = math.sqrt(sum((x - mu) ** 2 for x in w) / (len(w) - 1))
            if not sd:
                continue
            gz = (gs[i] - mu) / sd
            if abs(gz) <= 2.5:
                continue
            # ⭐ 口径 A：⭐ 同日
            o, c = rows[i][1], rows[i][2]
            seg = c / o - 1.0
            if abs(seg) > 0.15:
                continue
            obs_same.append((rows[i][0], s, gz, -1.0 if gz > 0 else 1.0, seg))
            # ⭐ 口径 B：⭐ 次日
            if i + 1 < len(rows):
                o2, c2 = rows[i + 1][1], rows[i + 1][2]
                seg2 = c2 / o2 - 1.0
                if abs(seg2) <= 0.15:
                    obs_next.append((rows[i + 1][0], s, gz,
                                     -1.0 if gz > 0 else 1.0, seg2))
    print("  ── ⭐⭐ 两套口径对比 ──")
    for nm, ob in (("⭐ A 口径：信号 gap(d) ⇒ 目标 seg(d)  ← ⚠️ 我的原版",
                    obs_same),
                   ("⚠️ B 口径：信号 gap(d) ⇒ 目标 seg(d+1) ← 组合回测版",
                    obs_next)):
        ys = [x[3] * x[4] - COST for x in ob]
        m, t, n = st(ys)
        win = sum(1 for y in ys if y > 0) / n if n else 0
        print("     %-44s n=%-6d 净 %+.4f%% · t **%+.2f** · 胜率 %.1f%%"
              % (nm[:44], n, m * 100, t, win * 100))
    print()
    # ⭐ 口径 A 的完整纪律
    ob = obs_same
    print("  ── ⭐ 口径 A 的完整纪律 ──")
    # ① 分档
    print("     ① ⭐ 按 |z| 分档：")
    for thr in (2.5, 3.0, 3.5, 4.0, 4.5, 5.0):
        sub = [x for x in ob if abs(x[2]) >= thr]
        if len(sub) < 20:
            continue
        ys = [x[3] * x[4] - COST for x in sub]
        m, t, n = st(ys)
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("        ⭐ |z|≥%.1f n=%-5d 净 %+.4f%% · t **%+.2f** %s"
              % (thr, n, m * 100, t, vd))
    # ② 逐年
    print("     ② ⭐ 逐年（⚠ |z|≥2.5）：")
    byy = collections.defaultdict(list)
    for d, s, gz, sg, seg in ob:
        byy[d[:4]].append(sg * seg - COST)
    for y in sorted(byy):
        m, t, n = st(byy[y])
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "")
        print("        ⭐ %s n=%-5d 净 %+.4f%% · t **%+.2f** %s" % (y, n, m * 100, t, vd))
    # ③ 逐品种
    print("     ③ ⭐ 逐品种：")
    byv = collections.defaultdict(list)
    for d, s, gz, sg, seg in ob:
        byv[s].append(sg * seg - COST)
    rws = [(v, *st(x)) for v, x in byv.items() if len(x) >= 50]
    rws.sort(key=lambda r: -r[2])
    pos = sum(1 for _, m, _, _ in rws if m > 0)
    print("        ⭐ 品种 %d · ⭐ **正 %d（%.0f%%）**" % (len(rws), pos,
          100.0 * pos / len(rws) if rws else 0))
    # ④ 毛/净
    gross = [x[3] * x[4] for x in ob]
    m, t, n = st(gross)
    print("     ④ ⭐ 毛（⚠ 无成本）：%+.4f%% · t **%+.2f** ⇒ ⭐ 成本占毛 %.0f%%"
          % (m * 100, t, COST / m * 100 if m else 0))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    ys = [x[3] * x[4] - COST for x in ob]
    m, t, n = st(ys)
    print("     ⭐ 口径 A（⚠ 同日）：**%+.4f%% · t=%+.2f**" % (m * 100, t))
    ys2 = [x[3] * x[4] - COST for x in obs_next]
    m2, t2, n2 = st(ys2)
    print("     ⚠️ 口径 B（⚠ 次日）：%+.4f%% · t=%+.2f" % (m2 * 100, t2))
    if abs(t) > 2.5 and abs(t2) < 2.5:
        print("     ⭐⭐ **即：⭐ 我原来的结论对（口径 A）· ⛔ 组合回测用错了（口径 B）**")
    print()
    print("  ⚠ 两条边界（照实）：")
    print("     ① ⚠ **流动性门槛 = 近 250 日均量 > 5000 手**")
    print("     ② ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
