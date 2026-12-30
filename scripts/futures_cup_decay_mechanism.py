# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 邻域不成立的【机制解释】检验 —— ⚠ 日频衰减 vs 筛选。

## 为什么要（⚠ 治我候选的最大弱点）
⭐ 候选：日内反转 **H=1 · IR 1.06 · 年化 9.80% · 回撤 6.00%** ✓
⛔ **弱点：H=3/5/10 的 IR 全负（−0.28 / −0.10 / −0.35）** ⇒ ⚠ **邻域不成立** ✓
⚠ **两种解释，必须区分**：
| 解释 | 含义 | 后果 |
|---|---|---|
| ⭐ **A 日频衰减** | 效应在第 1 日**被吃掉** ⇒ ⚠ H≥2 自然无 | ⭐ **正常现象，机制清楚** |
| ⛔ **B 筛选** | H=1 只是**众多格子里的侥幸** | ⛔ **候选作废** |

## ⚠ 三个判决性检验（⚠ 都写死，⛔ 不挑）
### ① ⭐ **收益衰减曲线**（⚠ 核心）
⭐ 把「日内信号」的**累计收益**按持有日分解：
`r(1)`, `r(2)`, `r(3)`...（⚠ 即"第 k 日的增量收益"）
- ⭐ 若 **A**：`r(1)` 大而正，`r(2), r(3)` **≈0 或负**（⚠ 效应已消失）
- ⛔ 若 **B**：`r(1)` 也是噪声的一部分，⚠ 与 `r(2)` 无系统差别
### ② ⭐ **降频但保持 H=1 信号**
⭐ **不在 H 上换**，而是**每 k 日才调仓一次**（⚠ 持有仍 1 日）⇒
⭐ 若日频效应真 ⇒ **每次调仓仍赚**，⚠ 只是次数少了 ⇒ **年化 ↓ 但 IR 不变**
⛔ 若筛选 ⇒ ⚠ IR 会随 k 剧烈波动
### ③ ⭐ **成本归零对照**
⚠ 把成本设 0 ⇒ ⭐ 看**毛利**的邻域形状（⚠ 排除"成本把 H≥2 吃掉"的可能）

## ⚠ 预注册判据（⛔ 不改）
⭐ **A（日频衰减）成立** ⇔ `r(1) > 0` 且 `r(1) > r(2)` 且 `r(1) > r(3)`
⭐ **且** 检验②下 IR 在 k=1..5 上**保持 ≥0.8** ✓
"""
from __future__ import annotations

import argparse
import collections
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
FEE_BPS = 0.70
ANN = math.sqrt(250)
VOLWIN = 60
TOPN = 8
TRAIN_END = "2025-01-01"


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()

    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close FROM futures_daily "
        "WHERE trade_date>='2018-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, hi, lo, cl in rows:
        if cl is None or cl <= 0 or sym.lower() in deny:
            continue
        S.setdefault(sym.lower(), []).append((d, op, hi, lo, cl))
    days = sorted({d for s in S.values() for d, *_ in s})
    idx = {sym: {x[0]: i for i, x in enumerate(S[sym])} for sym in S}
    print("⭐⭐⭐⭐ 邻域不成立的机制解释：⭐ 日频衰减 vs ⛔ 筛选")
    print("═" * 100)
    print("  品种 **%d** · 交易日 **%d**" % (len(S), len(days)))

    def ret_at(sym, d, k):
        """⭐ 第 k 日的**增量**收益（⚠ 相对 d 日收盘）"""
        i = idx.get(sym, {}).get(d)
        if i is None or i + k >= len(S[sym]):
            return None
        p0, p1 = S[sym][i][4], S[sym][i + k][4]
        if not p0 or not p1:
            return None
        r = p1 / p0 - 1.0
        return r if abs(r) <= 0.5 else None

    def vol(sym, d):
        i = idx.get(sym, {}).get(d)
        s = S[sym]
        if i is None or i < VOLWIN + 1:
            return None
        seg = [s[j][4] / s[j - 1][4] - 1.0 for j in range(i - VOLWIN, i)
               if s[j - 1][4] and s[j][4]]
        if len(seg) < VOLWIN // 2:
            return None
        m = sum(seg) / len(seg)
        sd = math.sqrt(sum((x - m) ** 2 for x in seg) / (len(seg) - 1))
        return sd if sd > 1e-9 else None

    # ⭐ 建每日权重（⚠ 与候选完全一致）
    W: dict[str, dict[str, float]] = {}
    for d in days:
        if d <= TRAIN_END:
            continue
        sig = {}
        for sym, s in S.items():
            i = idx[sym].get(d)
            if i is None or i < 1:
                continue
            op, cl = s[i][1], s[i][4]
            if not op or op <= 0:
                continue
            it = cl / op - 1.0
            if abs(it) > 0.12:
                continue
            sig[sym] = -it
        if len(sig) < 2 * TOPN:
            continue
        v = list(sig.values())
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
        z = {s: (x - mu) / sd for s, x in sig.items()}
        order = sorted(z, key=lambda s: -z[s])
        w = {}
        for s in order[:TOPN]:
            vv = vol(s, d)
            if vv:
                w[s] = min(3.0, (0.06 / ANN) / vv)
        for s in order[-TOPN:]:
            vv = vol(s, d)
            if vv:
                w[s] = -min(3.0, (0.06 / ANN) / vv)
        if w:
            g0 = sum(abs(x) for x in w.values()) or 1.0
            W[d] = {s: x / g0 for s, x in w.items()}
    wd = sorted(W)
    print("  权重日 **%d**（⚠ 留出段）" % len(wd))

    # ── ① ⭐ 收益衰减曲线：⚠ 第 k 日【增量】收益 ──
    print()
    print("  ── ① ⭐ **收益衰减曲线**（⚠ 核心判决）──")
    print("     ⚠ 定义：`r(k)` = 第 k 日的**增量**组合收益（⚠ 只用当日权重的品种）")
    print("     %-6s %12s %12s %10s %9s" % ("k", "增量收益(均值)", "累计", "t", "N"))
    print("     " + "─" * 56)
    incs = {}
    for k in range(1, 8):
        vals = []
        for d in wd:
            i0 = idx[next(iter(W[d]))].get(d)
            r1 = 0.0
            ok = True
            for s, wv in W[d].items():
                i = idx[s].get(d)
                if i is None:
                    ok = False
                    break
                p_a = S[s][i + k - 1][4] if i + k - 1 < len(S[s]) else None
                p_b = S[s][i + k][4] if i + k < len(S[s]) else None
                if not p_a or not p_b:
                    ok = False
                    break
                r1 += wv * (p_b / p_a - 1.0)
            if ok:
                vals.append(r1)
        if len(vals) < 30:
            print("     %-6d ⛔ 样本不足" % k)
            continue
        mu = sum(vals) / len(vals)
        sd = math.sqrt(sum((x - mu) ** 2 for x in vals) / (len(vals) - 1))
        incs[k] = mu
        cum = sum(incs[j] for j in incs if j <= k)
        print("     %-6d %11.4f%% %11.4f%% %+9.2f %9d"
              % (k, mu * 100, cum * 100, mu / (sd / math.sqrt(len(vals))) if sd > 0 else 0,
                 len(vals)))
    print()
    if 1 in incs and 2 in incs and 3 in incs:
        a1, a2, a3 = incs[1], incs[2], incs[3]
        print("     ⭐ 判据：`r(1) > 0` 且 `r(1) > r(2)` 且 `r(1) > r(3)`")
        print("        r(1)=%+.4f%% · r(2)=%+.4f%% · r(3)=%+.4f%%" % (a1 * 100, a2 * 100, a3 * 100))
        ok = a1 > 0 and a1 > a2 and a1 > a3
        print("        ⇒ %s" % ("⭐ **A（日频衰减）成立** ⇒ ⚠ 机制清楚" if ok
                               else "⛔ **A 不成立** ⇒ ⚠ 偏向 B（筛选）"))

    # ── ② ⭐ 降频但保持 H=1 信号 ──
    print()
    print("  ── ② ⭐ **降频检验**（⚠ 持有仍 1 日，但每 k 日才调仓一次）──")
    print("     %-6s %8s %11s %11s %10s %9s %8s"
          % ("k", "调仓次数", "年化", "年化波动", "回撤", "**IR**", "过?"))
    print("     " + "─" * 74)
    for step in (1, 2, 3, 5):
        vals = []
        for j, d in enumerate(wd):
            if j % step != 0:
                continue
            tot = 0.0
            ok = True
            for s, wv in W[d].items():
                r = ret_at(s, d, 1)
                if r is None:
                    ok = False
                    break
                tot += wv * r
            if ok:
                vals.append(tot - 2 * FEE_BPS / 10000.0)
        if len(vals) < 20:
            print("     %-6d ⛔ 样本不足" % step)
            continue
        mu = sum(vals) / len(vals)
        sd = math.sqrt(sum((x - mu) ** 2 for x in vals) / (len(vals) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in vals:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        # ⚠ 年化：⚠ 每 step 日一个观测 ⇒ 一年 250/step 个
        ann = nav ** ((250.0 / step) / len(vals)) - 1.0
        ir = (mu / sd) * math.sqrt(250.0 / step) if sd > 0 else 0.0
        print("     %-6d %8d %10.2f%% %10.2f%% %9.2f%% %+8.2f %7s"
              % (step, len(vals), ann * 100, sd * math.sqrt(250.0 / step) * 100,
                 mdd * 100, ir, "⭐" if ir >= 0.8 else "⛔"))

    # ── ③ ⭐ 成本归零对照 ──
    print()
    print("  ── ③ ⭐ **毛利**（⚠ 成本=0）下的邻域形状 ──")
    print("     %-6s %12s %12s %9s" % ("H", "毛利(含成本前)", "年化", "IR"))
    print("     " + "─" * 44)
    for h in (1, 2, 3, 5):
        vals = []
        for j, d in enumerate(wd):
            if j % h != 0:
                continue
            tot = 0.0
            ok = True
            for s, wv in W[d].items():
                r = ret_at(s, d, h)
                if r is None:
                    ok = False
                    break
                tot += wv * r
            if ok:
                vals.append(tot)
        if len(vals) < 20:
            continue
        mu = sum(vals) / len(vals)
        sd = math.sqrt(sum((x - mu) ** 2 for x in vals) / (len(vals) - 1))
        nav = 1.0
        for x in vals:
            nav *= (1 + x)
        ann = nav ** ((250.0 / h) / len(vals)) - 1.0
        print("     %-6d %11.4f%% %10.2f%% %+8.2f"
              % (h, mu * 100, ann * 100, (mu / sd) * math.sqrt(250.0 / h) if sd > 0 else 0))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ 口径①的 `r(k)` 用**同一批权重**（⚠ 持仓未滚动）⇒ ⚠ 是「衰减曲线」的近似")
    print("     ② ⚠ 口径②的**年化换算假设 k 日一观测**（⚠ 复利基数不同）")
    print("     ③ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
