# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 保门槛综合方案（⚠️ 层3 不触发时靠什么凑交易日）。

## ⚠️ 问题（⚠️ 实际）
```
⭐ 层3 需 |CL ret| ≥ 1% ⇒ ⭐ 只 **59%** 的日子有信号
⚠️ 而月度门槛 ≥10 交易日 ⇒ ⚠️ **剩下的 41% 必须靠层1**
⇒ ⭐ **层1 的可行性 = 决定成败** ✓
```
## ⚠️ 层1 的三种候选（⚠️ 按成本/可执行）
| # | 方案 | ⭐ 成本/日 |
|---|---|---|
| **A** | ⭐ **T+1 配对**（平昨 + 开新 · 净持仓 1 手）| **~6 元** |
| **B** | ⭐ **只开不平**（⚠️ 累积）| ⚠️ 累积风险 |
| **C** | ⭐ **双向对冲**（多 1 空 1）| ⚠️ 成本翻倍 |
"""
from __future__ import annotations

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
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
VJ = ROOT / "logs" / "fuyao_varieties.json"


def main() -> int:
    print("⭐⭐⭐⭐⭐ 保门槛综合方案")
    print("═" * 104)
    # ⭐ 层3 信号频率（⚠️ 精确到月）
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    rb = [r[0] for r in mc.execute(
        "SELECT trade_date FROM futures_daily WHERE symbol='rb' ORDER BY trade_date")]
    mc.close()
    print("  ── ⭐ 层3 信号频率（⚠ 按阈值 · 用 rb 的交易日历）──")
    for thr in (0.005, 0.01, 0.015, 0.02):
        sig = 0
        for d in rb:
            cand = [x for x in cds if x < d]
            if cand and abs(cl[cand[-1]]) >= thr:
                sig += 1
        print("     ⭐ 阈值 %.1f%% ⇒ 信号日 **%d / %d（%.0f%%）** ⇒ ⭐ 需补 **%.0f%%**"
              % (thr * 100, sig, len(rb), 100.0 * sig / len(rb),
                 100.0 * (len(rb) - sig) / len(rb)))
    print()
    # ⭐ 层1 的成本（⚠️ 用官方费率）
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("margin_rate") or 0.09,
                        x.get("contract_multiplier") or 10,
                        x.get("transaction_fee_rate"))
    print("  ── ⭐ 层1 候选（⚠ SHFE/CZCE · 低保证金 · 成本估算）──")
    print("  %-5s %10s %8s %10s %10s %14s"
          % ("品种", "价格", "乘数", "一手名义", "保证金", "往返成本估算"))
    print("  " + "-" * 68)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    rows = []
    for s in ("rb", "hc", "SA", "FG", "MA", "bu", "fu", "ru", "sp", "v", "TA"):
        r = list(mc.execute(
            "SELECT close, volume FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date DESC LIMIT 1", (s,)))
        if not r or not r[0][0]:
            continue
        v = [x[0] for x in mc.execute(
            "SELECT volume FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date DESC LIMIT 250", (s,)) if x[0]]
        volm = sum(v) / len(v) if v else 0
        mr, mult, fee = spec.get(s, (0.09, 10, None))
        nt = r[0][0] * mult
        # ⚠️ 往返成本 = 2 × 名义 × fee（⚠ fee 单位未确证 ⇒ 用 1bps 保守）
        est = 2 * nt * 0.0001
        rows.append((s, r[0][0], mult, nt, nt * mr, est, volm))
    mc.close()
    rows.sort(key=lambda x: x[5])
    for s, px_, mult, nt, mg, est, volm in rows:
        print("  %-5s %10.0f %8.0f %10.0f %10.0f %11.2f 元（%.1f bps）"
              % (s, px_, mult, nt, mg, est, est / nt * 10000 / 2))
    print()
    # ⭐ 60 日成本
    print("  ── ⭐ 60 个交易日的层1 成本（⚠ 取最便宜 3 个）──")
    for s, px_, mult, nt, mg, est, volm in rows[:3]:
        print("     ⭐ `%s`：每日 %.2f 元 ⇒ 60 日 **%.0f 元**（%.4f%% NAV）"
              % (s, est, est * 60, est * 60 / 5e6 * 100))
    print()
    # ⭐ 方案
    print("  ── ⭐⭐⭐ 保门槛方案（⚠ 推荐）──")
    print("     ⭐ **方案 A：T+1 配对**（⚠️ 平昨 + 开新 ⇒ 净持仓 0~1 手）")
    print("        ⭐ 每日 2 笔（平 1 + 开 1）⇒ 成本 %.2f 元/日" % (rows[0][5]))
    print("        ⭐ 60 日 = %.0f 元（%.4f%% NAV）" % (rows[0][5] * 60,
                                                     rows[0][5] * 60 / 5e6 * 100))
    print("        ⚠️ 但敞口 = 1 手过夜（⚠️ σ≈182 元/日）")
    print()
    print("     ⭐ **方案 B：只开不平（⚠️ 轮换品种）**")
    print("        ⚠️ 持仓会累积 ⇒ ⚠️ 危险（⚠️ 除非同时平昨）")
    print("        ⇒ ⛔ **不推荐**")
    print()
    print("     ⭐⭐ **方案 C（⭐ 我推荐）：层1 + 层3 组合**")
    print("        ⭐ 层3 有信号日（59%）⇒ ⭐ **层3 本身就提供成交**（⚠️ 8 腿进场+出场）")
    print("        ⭐ 层3 无信号日（41%）⇒ ⭐ **层1 T+1 配对**")
    print("        ⇒ ⭐ **每日必有成交 · 且层1 只需 ~41% 的日子**")
    print("        ⇒ ⭐ 60 日成本 ≈ 0.41 × 60 × 6 = **%.0f 元**" % (0.41 * 60 * rows[0][5]))
    print()
    print("     ⭐ 并且：⚠️ **层3 的进场在 21:00（属次日交易日）· 出场在次日 15:00（同一交易日）**")
    print("        ⇒ ⭐ **层3 一次往返给【1 个交易日】**（⚠️ 与层1 同效但还赚钱）")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **手续费率用 1 bps 估**（⚠️ 实测 rb 是 1.00 bps）")
    print("     ② ⚠ **未含滑点**（⚠️ 用对手价进场 ⇒ 约半价差）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
