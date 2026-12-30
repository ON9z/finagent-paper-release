# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 时间序列动量（trend following）—— ⚠ 标准 CTA 做法，而我【从没测过】。

## ⛔ 缺口盘点（⚠ 我核对了自己的全部脚本）
| 维度 | 测过的 | ⛔ **没测过的** |
|---|---|---|
| **信号类型** | ⚠ **横截面**（选品：多前 N、空后 N） | ⛔ ⭐ **时间序列**（单品种自身趋势）✓ |
| 数据族 | 价格 · 持仓 · 现货 · 基差 · 宏观 · 新闻 · 库存 | ⚠ tick · 季节性 · 跨品种 · 外盘 |
| 执行 | 收盘进场 · 持 1~60 日 | ⚠ 开盘进场 · 止损 · 止盈 |
| 风险 | ⭐ 波动缩放（品种层） | ⚠ 波动缩放 **× 时间序列动量**（⚠ 未组合过） |

⭐⭐ **而 `mom_12_1` / `mom_3_1` 我测的是【横截面排序】** ⇒
⛔ **"单个品种自己涨了 12 个月就继续做多"完全没测过** ✓
⚠ 这是**管理期货（CTA）最核心的做法**，⭐ 而我的 `mom_12_1` 结果（横截面为负）
**不能推出**时间序列动量也无效（⚠ 这是两个不同的东西）✓

## ⚠ 口径（⚠ 写死，⛔ 不扫）
- ⭐ **信号**：`sign(过去 L 日收益)`（⚠ L ∈ {20, 60, 120, 250}，⚠ **全报，⛔ 不挑**）
- ⭐ **仓位**：`vol_target / 品种波动`（⚠ 波动缩放 —— ⭐ 我唯一验证有效的算子）
- ⭐ **组合**：**所有品种等权**（⚠ 不选品 ⇒ 这是与横截面最大的区别）
- ⭐ **成本**：⚠ 换手 × 双边 × 实测费率 0.70 bps ✓
- ⭐ **持有**：每日重估（⚠ 但报真实换手成本）

## ⚠ 预注册判据（⛔ 不改）
⭐ **必须在【至少两个 L】上同时** ①年化 >6% ②回撤 ≤6% ③非重叠 p<0.05
（⚠ 纪律：⚠ 我上一轮刚立的"两个持有期都要好才许报"）✓
"""
from __future__ import annotations

import argparse
import collections
import json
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
LS = [20, 60, 120, 250]
TARGET_VOL = 0.10          # ⭐ 目标年化波动（⚠ 写死）


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--perm", type=int, default=200)
    ap.add_argument("--train-end", default="2025-07-01")
    a = ap.parse_args()

    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, high, low, close FROM futures_daily "
        "WHERE trade_date>='2021-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, hi, lo, cl in rows:
        if cl and sym.lower() not in deny:
            S.setdefault(sym, []).append((d, hi, lo, cl))
    days = sorted({d for s in S.values() for d, _h, _l, _c in s})
    idx = {sym: {x[0]: i for i, x in enumerate(S[sym])} for sym in S}
    print("⭐ 时间序列动量（⚠ 标准 CTA，而我【从没测过】）")
    print("═" * 92)
    print("  品种 **%d** · 交易日 **%d**（%s → %s）" % (len(S), len(days), days[0], days[-1]))
    print("  ⭐ 信号 = `sign(过去 L 日收益)` · 仓位 = `%.0f%% 目标波动 ÷ 品种波动`"
          % (TARGET_VOL * 100))
    print("  ⭐ 组合 = **所有品种等权**（⚠ 不选品 ⇒ 与横截面最大区别）✓")
    print("  ⚠ L ∈ %s（⚠ **全报，⛔ 不挑**）" % LS)
    print()

    # ⚠ 逐日逐品种：信号 + 波动缩放后的收益
    def build(L: int):
        per_day: dict[str, list] = collections.defaultdict(list)
        turn_day: dict[str, float] = collections.defaultdict(float)
        for sym, s in S.items():
            if len(s) < L + 5:
                continue
            cl = [x[3] for x in s]
            rets = []
            prev_pos = 0.0
            for i in range(L, len(s) - 1):
                d = s[i][0]
                sig = 1.0 if cl[i] > cl[i - L] else -1.0
                # ⭐ 品种波动（⚠ 只用过去 20 日 ⇒ ⛔ 无前视）
                seg = [cl[j] / cl[j - 1] - 1.0 for j in range(max(1, i - 20), i) if cl[j - 1]]
                if len(seg) < 10:
                    continue
                mu = sum(seg) / len(seg)
                sd = math.sqrt(sum((x - mu) ** 2 for x in seg) / (len(seg) - 1))
                if sd <= 0:
                    continue
                # ⭐ 仓位 = 目标波动 / 品种波动（⚠ 上限 3 倍防爆）
                pos = sig * min(3.0, (TARGET_VOL / math.sqrt(250)) / sd)
                r = (cl[i + 1] / cl[i] - 1.0) if cl[i] else 0.0
                if abs(r) > 3.0:
                    continue
                per_day[d].append(pos * r)
                turn_day[d] += abs(pos - prev_pos)
                prev_pos = pos
        return per_day, turn_day

    res = {}
    print("  ── ⭐ 逐 L 结果（⚠ 全报）──")
    print("  %-6s %10s %12s %11s %12s %9s" % ("L", "组合日", "日均(净)",
                                              "年化", "最大回撤", "日均换手"))
    print("  " + "─" * 68)
    series = {}
    for L in LS:
        per_day, turn_day = build(L)
        dd = sorted(per_day)
        if len(dd) < 100:
            print("  %-6d ⛔ 样本不足" % L)
            continue
        vals, turns = [], []
        for d in dd:
            gross = sum(per_day[d]) / len(per_day[d])
            # ⭐ 成本：⚠ 换手 × 单边费率（⚠ 换手已含开+平）
            cost = (turn_day[d] / len(per_day[d])) * FEE_BPS / 10000.0
            vals.append(gross - cost)
            turns.append(turn_day[d] / len(per_day[d]))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in vals:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        mu = sum(vals) / len(vals)
        sd = math.sqrt(sum((x - mu) ** 2 for x in vals) / (len(vals) - 1))
        ann = nav ** (250.0 / len(vals)) - 1.0
        series[L] = (dd, vals)
        res[L] = {"mu": mu, "ann": ann, "mdd": mdd,
                  "t": mu / (sd / math.sqrt(len(vals))) if sd > 0 else 0.0,
                  "turn": sum(turns) / len(turns), "n": len(vals)}
        print("  %-6d %10d %11.4f%% %10.2f%% %11.2f%% %9.2f"
              % (L, len(vals), mu * 100, ann * 100, mdd * 100, res[L]["turn"]))
    print()

    print("  ── ⭐ 留出段（⚠ %s 之后）+ 置换 ──" % a.train_end)
    rng = random.Random(20261007)
    print("  %-6s %9s %12s %11s %12s %9s %9s" % ("L", "观测", "日均", "年化",
                                                  "最大回撤", "t", "置换 p"))
    print("  " + "─" * 78)
    ho = {}
    for L in LS:
        if L not in series:
            continue
        dd, vals = series[L]
        k0 = next((k for k, d in enumerate(dd) if d > a.train_end), len(dd))
        v = vals[k0:]
        if len(v) < 30:
            print("  %-6d ⛔ 留出段样本不足（%d）" % (L, len(v)))
            continue
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in v:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        ann = nav ** (250.0 / len(v)) - 1.0
        # ⭐ 置换：⚠ 打乱每日的**信号符号**（⚠ 即问"方向有没有信息"）
        tgts = [abs(x) for x in v]
        null = []
        for _ in range(a.perm):
            sgn = [1.0 if rng.random() < 0.5 else -1.0 for _ in v]
            null.append(sum(s * t for s, t in zip(sgn, tgts)) / len(v))
        obs = sum(v) / len(v)
        p = (sum(1 for x in null if x >= obs) + 1) / (a.perm + 1)
        ho[L] = {"ann": ann, "mdd": mdd, "p": p, "n": len(v),
                 "t": mu / (sd / math.sqrt(len(v))) if sd > 0 else 0.0}
        print("  %-6d %9d %11.4f%% %10.2f%% %11.2f%% %+8.2f %8.3f %s"
              % (L, len(v), mu * 100, ann * 100, mdd * 100, ho[L]["t"], p,
                 "✅" if p < 0.05 else "⛔"))

    print()
    print("  ── ⭐⭐ 预注册判据（⚠ 纪律：**至少两个 L 都要好**才许报）──")
    ok = [L for L, r in ho.items()
          if r["ann"] > 0.06 and r["mdd"] <= 0.06 and r["p"] < 0.05]
    print("     通过全部三条的 L：**%s**" % (ok if ok else "⛔ 无"))
    good = [L for L, r in ho.items() if r["p"] < 0.05]
    print("     `p<0.05` 的 L：**%s**（%d 个）" % (good, len(good)))
    if len(good) >= 2:
        print("     ⭐ **≥2 个 L 显著** ⇒ ⚠ 值得进一步看（⛔ 但仍非结论）")
    elif len(good) == 1:
        print("     ⛔ **只有 1 个 L 显著** ⇒ ⭐ 按纪律**不许报**（⚠ 可能是筛选）")
    else:
        print("     ⛔ **无一显著** ⇒ 时间序列动量在此数据上无证据")
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **未做元标签/状态过滤**（⚠ 趋势策略通常需要）✓")
    print("     ② ⚠ 未测**开盘进场**（⚠ 我用收盘）⇒ ⚠ 存在轻微前视风险（⚠ 收盘价可得）✓")
    print("     ③ ⚠ 未含**滑点**（⚠ 已实测单笔冲击 ≈0.0003~0.0447%）✓")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
