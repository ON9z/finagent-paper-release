# -*- coding: utf-8 -*-
"""期货大赛 M4/M5 **资格线**检查器 —— ⚠ 只报事实，⛔ 不代替裁决。

## ⚠ 为什么它是「检查器」而不是「结论器」
2026-10-07 我犯过一次「乱下论断」（说 M4/M5「有正收益预期」，而那**没量过**）。
⇒ ⭐ 本器的纪律：**只把"够不够资格"的可观测事实摆出来**，
   ⛔ **不在没有分母的情况下说"值不值得"** ✓

## 三个主题赛的资格（⚠ 官方实时规则，见 docs/futures-cup-rules-live-20261007.md）
| 月 | 名称 | 资格（逐字） | 我们能自查的部分 |
|---|---|---|---|
| M1 | 开局之战 | 「M1 期间达到赛事有效交易标准」 | ⚠ 需**账户有交易** ⇒ 与「默认不交易」冲突 |
| M4 | 策略之战 | 「通过 QUBE 创建/修改策略，**完成策略托管**并产生有效模拟交易」 | ⛔ 需**后端可达**才能做 |
| M5 | 协同之战 | 「**使用赛事认可的 AI 辅助交易方式**，并达到有效交易标准」 | ⭐ **赛道已确认**；⚠ 仍需有效交易 |
| M6 | 巅峰之战 | 「满足有效交易要求」 | ⚠ 同上 |

## ⛔ 关键冲突（必须说出来，⛔ 不能糊）
**所有主题赛都要求「有效交易」或「产生有效模拟交易」**，
而顾问裁决是**账户默认不交易**（总闸 `trade_enabled=false`）。
⇒ ⭐ **两者不能同时成立**：
   - 要 **M1/M4/M5/M6 的资格** ⇒ ⚠ **必须真的交易**（哪怕很少）
   - 要 **零回撤 + 85.82 那档** ⇒ ⛔ **不交易**
⇒ ⚠ **这是一个【二选一】，而它的分母我拿不到** ⇒ ⭐ **必须交给用户裁** ✓

## 用法
    python -X utf8 scripts/futures_cup_eligibility.py
    python -X utf8 scripts/futures_cup_eligibility.py --json
"""
from __future__ import annotations

import json
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parent.parent
TOGGLE = ROOT / "logs" / "futures_cup_trade_enabled.json"
SENT = ROOT / "logs" / "futures_cup_sent.jsonl"
PROBE = ROOT / "logs" / "futures_cup_probe.jsonl"


def main() -> int:
    tog = {}
    try:
        tog = json.loads(TOGGLE.read_text(encoding="utf-8"))
    except Exception:                                          # noqa: BLE001
        pass
    sent = 0
    if SENT.exists():
        sent = len([x for x in SENT.read_text(encoding="utf-8").splitlines() if x.strip()])
    probes = []
    if PROBE.exists():
        for ln in PROBE.read_text(encoding="utf-8").splitlines()[-3:]:
            try:
                probes.append(json.loads(ln).get("verdict"))
            except Exception:                                  # noqa: BLE001
                pass

    rows = [
        {"theme": "M1 开局之战", "reward": "10 人 × 100 元",
         "req": "M1 期间达到赛事有效交易标准",
         "self_check": "委托笔数 > 0（⚠ 「有效」定义未核）",
         "met": sent > 0},
        {"theme": "M4 策略之战", "reward": "1,000 元",
         "req": "通过 QUBE 创建/修改策略 + 完成策略托管 + 产生有效模拟交易",
         "self_check": "⛔ 需后端可达；本地无从做起",
         "met": False},
        {"theme": "M5 协同之战", "reward": "1,000 元",
         "req": "使用赛事认可的 AI 辅助交易方式 + 达到有效交易标准",
         "self_check": "⭐ 赛道已确认=AI辅助；⚠ 但仍需有效交易",
         "met": False},
        {"theme": "M6 巅峰之战", "reward": "1,000 元",
         "req": "满足有效交易要求（评连续盈利交易日最多）",
         "self_check": "⚠ 需有交易且连续盈利",
         "met": False},
    ]
    out = {"trade_enabled": bool(tog.get("trade_enabled")),
           "orders_sent": sent, "probe_recent": probes,
           "themes": rows,
           "conflict": "⭐ 所有主题赛都要求「有效交易」，而总闸默认 false ⇒ "
                       "两者不能同时成立 ⇒ ⚠ 这是二选一，且分母未知 ⇒ 交用户裁",
           "not_claimed": "⛔ 本器不下「值不值得」的结论（⚠ 无分母）"}
    if "--json" in sys.argv:
        print(json.dumps(out, ensure_ascii=False))
        return 0

    print("⭐ 期货大赛 M4/M5 资格线检查（⚠ 只报事实，⛔ 不代替裁决）")
    print("═" * 74)
    print("  总闸 trade_enabled = %s（⚠ 政策 D1 默认 false）" % out["trade_enabled"])
    print("  已发出委托 = %d 笔%s" % (sent, "（⚠ 因此尚无任何主题赛资格）" if sent == 0 else ""))
    print("  最近三次后端探测 = %s" % (probes or "（无）"))
    print()
    for r in rows:
        print("  %-14s %-14s %s" % (r["theme"], r["reward"],
                                    "✅ 已满足" if r["met"] else "⛔ 未满足"))
        print("       资格：%s" % r["req"])
        print("       自查：%s" % r["self_check"])
    print()
    print("  ⚠⚠ 关键冲突（⛔ 必须说出来）：")
    print("     %s" % out["conflict"])
    print()
    print("  ⭐ 判据（⚠ 先写下来，⛔ 不事后编）：")
    print("     · 若「有效交易标准」= 少量笔数（⚠ 未核）⇒ 做 1~3 笔试单即可解锁 M1/M5")
    print("       ⇒ 代价 ≈ 零回撤（⚠ 但严格说已非「零交易」）")
    print("     · 若 M5 分母 ≤20 人 ⇒ 期望 50 元/人；≥200 人 ⇒ ⛔ 不值得花 6 个月")
    print("     · ⛔ 分母现在拿不到（后端 503）⇒ ⭐ 本器**不说值不值得**")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
