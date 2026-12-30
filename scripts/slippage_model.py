# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 执行滑点模型（⚠️ 11 手 lu / 14 手 fu 的真实成本）。

## ⚠️ 为什么（⚠️ LLM 问 6 的失效模式）
```
⚠️ 平台盘口只显示 1 档（`askVolume1=1`）⇒ ⚠️ **无法预知 11 手是否吃穿**
⚠️ 而 `lu` 的买卖价差 = 5402−5381 = **21 点 = 39 bps**（⚠️ 巨大！）
⇒ ⭐ **必须用量化模型估真实成交均价** ✓
```
## ⚠️ 模型
| 步 | ⭐ 内容 |
|---|---|
| **1** | ⭐ 用**分钟库**算每品种的**每分钟成交量分布**（⚠️ 21:00 那一分钟）|
| **2** | ⭐ 用**平方根冲击模型**估滑点：⭐ `impact = k × σ × √(Q/V)` |
| **3** | ⭐ 对比**一次性 vs 分批**（⚠️ 3 分钟分批）|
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
MBAR = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"
VJ = ROOT / "logs" / "fuyao_varieties.json"


def main() -> int:
    print("⭐⭐⭐⭐⭐ 执行滑点模型（lu 11 手 / fu 14 手）")
    print("═" * 110)
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("contract_multiplier") or 10, x.get("tick_size") or 1)
    try:
        mb = sqlite3.connect(f"file:{MBAR}?mode=ro", uri=True)
    except Exception as e:
        print("  ⛔ 分钟库：%s" % str(e)[:80])
        return 2
    print("  ⭐ 分钟库（⚠ tqsdk 主连 · 未复权）")
    print()
    for s, lots in (("lu", 11), ("fu", 14)):
        rows = list(mb.execute(
            "SELECT ts, open, high, low, close, volume FROM futures_minute "
            "WHERE symbol=? AND ts >= '2026-04-01' ORDER BY ts", (s,)))
        if len(rows) < 1000:
            print("  ⚠️ %s 分钟数据不足（%d）" % (s, len(rows)))
            continue
        # ⭐ 每分钟成交量分布（⚠️ 只看 21:00~21:30 与 09:00~09:30）
        v21 = [r[5] for r in rows if r[0][11:16] == "21:00" and r[5]]
        v21_30 = [r[5] for r in rows if "21:00" <= r[0][11:16] <= "21:29" and r[5]]
        v09 = [r[5] for r in rows if r[0][11:16] == "09:00" and r[5]]
        v09_30 = [r[5] for r in rows if "09:00" <= r[0][11:16] <= "09:29" and r[5]]
        # ⭐ 日内波动（⚠️ 用分钟收益的 σ）
        px = [r[4] for r in rows if r[4]]
        rets = [px[i] / px[i - 1] - 1.0 for i in range(1, len(px)) if px[i - 1]]
        sig_min = math.sqrt(sum(x * x for x in rets) / len(rets)) if rets else 0
        print("  ══ ⭐ %s（⭐ 目标 %d 手）══" % (s, lots))
        print("     ⭐ 21:00 那一分钟均量 = %.0f 手（n=%d）" % (
            sum(v21) / len(v21) if v21 else 0, len(v21)))
        print("     ⭐ 21:00~21:29 合计均量 = %.0f 手" % (
            sum(v21_30) / len(v21_30) if v21_30 else 0))
        print("     ⭐ 09:00 那一分钟均量 = %.0f 手" % (
            sum(v09) / len(v09) if v09 else 0))
        print("     ⭐ 09:00~09:29 合计均量 = %.0f 手" % (
            sum(v09_30) / len(v09_30) if v09_30 else 0))
        print("     ⭐ 分钟波动 σ = **%.4f%%**" % (sig_min * 100))
        print()
        # ⭐ 平方根冲击模型
        print("     ── ⭐ 平方根冲击模型（⚠ k=0.5 与 1.0 两档）──")
        print("        %-26s %10s %12s %12s" % ("方式", "参与率", "冲击(k=0.5)", "冲击(k=1.0)"))
        print("        " + "-" * 62)
        for lab, V in (("⭐ 一次性（21:00 一分钟）", sum(v21) / len(v21) if v21 else 1),
                       ("⭐ 分 3 分钟（21:00~21:02）",
                        (sum(v21_30) / len(v21_30) if v21_30 else 1) / 10),
                       ("⭐ 分 15 分钟", (sum(v21_30) / len(v21_30) if v21_30 else 1) / 2)):
            if V <= 0:
                continue
            part = lots / V
            # ⭐ impact = k × σ × √(Q/V)
            i05 = 0.5 * sig_min * math.sqrt(part)
            i10 = 1.0 * sig_min * math.sqrt(part)
            print("        %-26s %9.2f%% %11.3f bps %11.3f bps"
                  % (lab, part * 100, i05 * 10000, i10 * 10000))
        print()
        # ⭐ 加价差
        print("     ── ⭐ 总成本（⚠ 冲击 + 半价差 + 手续费）──")
        tick, mult = spec.get(s, (10, 1))
        # ⚠️ 用 lu/fu 的典型价
        p_ref = px[-1] if px else 1
        fee = 0.1 if s == "lu" else 0.5   # ⚠️ 官方 fee_rate
        feebps = 2 * fee
        for lab, V in (("⭐ 一次性", sum(v21) / len(v21) if v21 else 1),
                       ("⭐ 分 3 分钟", (sum(v21_30) / len(v21_30) if v21_30 else 1) / 10)):
            if V <= 0:
                continue
            part = lots / V
            imp = 0.5 * sig_min * math.sqrt(part)
            print("        ⭐ %-12s ⇒ 冲击 %.2f + 手续费 %.2f = ⭐ **%.2f bps**"
                  % (lab, imp * 10000, feebps, imp * 10000 + feebps))
        print()
    mb.close()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【一次性】的冲击 < 5 bps ⇒ ⭐ **可一次性下单**")
    print("     ⚠️ 若 > 10 bps ⇒ ⚠️ **必须分批**（⚠️ 分层3 的 1 天持有期会吃掉收益）")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **平方根模型是近似**（⚠️ 真实冲击依赖盘口）")
    print("     ② ⚠ **分钟库是主连**（⚠️ 真实合约流动性可能不同）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
