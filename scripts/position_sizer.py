# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 仓位计算器（⚠️ 用 Fuyao 官方保证金率 + 0.25x 目标杠杆）。

## ⚠️ 为什么（⚠️ 实盘必需）
```
⭐ 我已确定：⭐ 最优杠杆 = 0.25x（⚠️ 因净值 30% + 回撤 20% 的权重）
⚠️ 但 ⚠️ **`futures_cup_fx_exec.py` 用的是风险预算法**（`--risk 6000`）
   ⇒ ⚠️ **那个不是 0.25x** ⇒ ⭐ **本器算真正的 0.25x 仓位** ✓
```
## ⚠️ 口径
| 项 | ⭐ 值 |
|---|---|
| NAV | ⭐ **5,000,000**（⚠️ 平台给的）|
| 目标杠杆 | ⭐ **0.25x** ⇒ ⭐ **名义 ≤ 1,250,000 元** |
| 保证金 | ⭐ **Fuyao 官方逐品种率** |
| ⭐ 关键 | ⚠️ **名义 = 价 × 乘数 × 手数** |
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
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
VJ = ROOT / "logs" / "fuyao_varieties.json"
NAV = 5_000_000
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lev", type=float, default=0.25, help="⭐ 目标杠杆")
    ap.add_argument("--topk", type=int, default=8)
    ap.add_argument("--nav", type=float, default=NAV)
    a = ap.parse_args()
    print("⭐⭐⭐⭐⭐ 仓位计算器（⚠ 官方保证金率 · 目标 %.2fx）" % a.lev)
    print("═" * 104)
    target_notional = a.nav * a.lev
    print("  ⭐ NAV = %.0f 元 ⇒ ⭐ **目标名义 = %.0f 元**（%.2fx）" % (a.nav, target_notional, a.lev))
    print()
    # ⭐ 官方规格
    spec = {}
    try:
        for x in json.loads(VJ.read_text(encoding="utf-8")):
            vc = str(x.get("variety_code") or "").lower()
            if vc:
                spec[vc] = (x.get("margin_rate") or 0.09,
                            x.get("contract_multiplier") or 1,
                            x.get("tick_size") or 1)
    except Exception as e:
        print("  ⚠ 缺官方规格：%s ⇒ ⚠️ 用默认 9%%" % str(e)[:60])
    print("  ⭐ 官方规格覆盖 **%d** 个品种" % len(spec))
    # ⭐ 行情 + 流动性
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    rows_by_var = {}
    for s in syms:
        if s in DEAD:
            continue
        r = list(mc.execute(
            "SELECT trade_date, close, volume FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date DESC LIMIT 250", (s,)))
        if not r:
            continue
        px_ = r[0][1]
        v = [x[2] for x in r if x[2]]
        volm = sum(v) / len(v) if v else 0.0
        if not px_ or volm < 50000:
            continue
        rows_by_var[s] = (px_, volm)
    mc.close()
    print("  ⭐ 过纪律品种（量≥5万） = **%d**" % len(rows_by_var))
    print()
    # ⭐ 计算每个品种的"一手名义"
    out = []
    for s, (px_, volm) in rows_by_var.items():
        mr, mult, tick = spec.get(s, (0.09, 10, 1))
        nt = px_ * mult
        out.append((s, px_, mult, mr, tick, nt, volm))
    out.sort(key=lambda x: x[5])       # ⚠️ 从便宜的开始
    print("  ── ⭐ 一手名义最便宜的 16 个（⚠ 适合小资金分散）──")
    print("  %-6s %10s %8s %10s %12s %10s %10s"
          % ("品种", "价格", "乘数", "保证金率", "一手名义", "一手保证金", "流动性"))
    print("  " + "-" * 76)
    tot1 = 0.0
    totm = 0.0
    for s, px_, mult, mr, tick, nt, volm in out[:16]:
        print("  %-6s %10.1f %8.0f %9.1f%% %12.0f %10.0f %10.0f"
              % (s, px_, mult, mr * 100, nt, nt * mr, volm))
    print()
    # ⭐ 构造 0.25x 组合（⚠️ 用最便宜的前 K 个 × 手数）
    print("  ── ⭐⭐ 构造 %.2fx 组合（⚠ 取最便宜的前 %d 个 · 逐品种加手数至接近目标）──"
          % (a.lev, a.topk))
    picks = out[:a.topk]
    # ⭐ 等权分配名义
    per = target_notional / len(picks) if picks else 0
    print("     ⭐ 每品种目标名义 = **%.0f 元**" % per)
    print("  %-6s %10s %8s %12s %12s %10s" % ("品种", "一手名义", "手数", "实际名义", "保证金", "占比"))
    print("  " + "-" * 68)
    tot_n = tot_m = 0.0
    for s, px_, mult, mr, tick, nt, volm in picks:
        lots = max(1, int(per / nt)) if nt > 0 else 1
        lots = min(lots, 500)
        nn = nt * lots
        mm = nn * mr
        tot_n += nn
        tot_m += mm
        print("  %-6s %10.0f %8d %12.0f %12.0f %9.2f%%"
              % (s, nt, lots, nn, mm, nn / a.nav * 100))
    print()
    print("  ⭐ 合计：名义 **%.0f 元（%.2fx）** · 保证金 **%.0f 元（%.2f%% NAV）**"
          % (tot_n, tot_n / a.nav, tot_m, tot_m / a.nav * 100))
    print()
    # ⭐ 校验
    print("  ── ⭐ 校验 ──")
    print("     ⭐ 目标名义 %.0f ⇒ 实际 %.0f ⇒ ⭐ **偏差 %+.1f%%**"
          % (target_notional, tot_n, (tot_n / target_notional - 1) * 100 if target_notional else 0))
    print("     ⭐ 保证金占用 %.2f%% NAV ⇒ ⭐ **%s**"
          % (tot_m / a.nav * 100,
             "✅ 安全" if tot_m / a.nav < 0.5 else "⚠️ 偏高"))
    print()
    print("  ── ⭐⭐⭐ 执行清单（⚠ 层3 · 次日 21:00）──")
    for s, px_, mult, mr, tick, nt, volm in picks:
        lots = max(1, int(per / nt)) if nt > 0 else 1
        print("     ⭐ `%s` ⇒ **%d 手**" % (s, lots))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **保证金率是【交易所基准】**（⚠️ 平台可能加收 ⇒ ⚠️ 实际占用更高）")
    print("     ② ⚠ **未含【日内浮亏】**（⚠️ 需预留缓冲）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
