# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 桥：把 A 路线委托 JSON 转成 `order_gate` 的逐笔调用。

## ⚠ 定位（⛔ 重要）
⛔ **本器【不下单】** —— ⭐ 它只**打印**每一笔应过的闸命令 ⇒ ⭐ **由你逐笔执行** ✓
⭐ 理由：⭐ `order_gate` 是**唯一的合法下单入口**（⚠ 它做 4 道本地闸 + 参数存在性闸 +
`panda order --dry-run`）⇒ ⛔ **绕过它就违反流程** ✓

## ⚠ 映射（⚠ 方向语义）
| 我们的 | `--direction` | `--offset` |
|---|---|---|
| `long`（多） | **`buy`** | `open` |
| `short`（空） | **`sell`** | `open` |

## ⚠ 用法
```
python -X utf8 scripts/futures_cup_A_bridge.py --file logs/futures_cup_A_daily_2026-10-08.json
```
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
PY = r"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", required=True, help="⚠ A 路线委托 JSON")
    ap.add_argument("--strategy", default="day_session_reversal")
    ap.add_argument("--one", type=int, default=0,
                    help="⚠ 只打印第 N 笔（1-based；0=全部）")
    a = ap.parse_args()
    p = pathlib.Path(a.file)
    if not p.is_absolute():
        p = ROOT / p
    if not p.exists():
        print("⛔ 找不到 %s" % p)
        return 2
    d = json.loads(p.read_text(encoding="utf-8"))
    legs = d.get("legs", [])
    print("⭐⭐⭐⭐⭐ A 路线下单桥（⚠ 只打印命令 · ⛔ 不下单）")
    print("═" * 104)
    print("  ⭐ 信号日 **%s** · 建仓日 **%s** · 窗口 **%s**"
          % (d.get("signal_date"), d.get("entry_date"), d.get("entry_window", "14:55-15:00")))
    print("  ⭐ 持有 **%s 个交易日** ⇒ %s" % (d.get("hold_trading_days"),
                                              d.get("exit_rule", "")))
    print("  ⭐ 总名义 **%.0f 元** · 真实保证金 **%.0f 元**"
          % (d.get("total_notional", 0), d.get("real_margin", 0)))
    print("  ⚠ 定位：⛔ 不指望收益 ⇒ ⭐ 只为攒满 60 个有效交易日")
    print()
    print("  ── ⭐ **前置（⛔ 别跳）** ──")
    print("     ① `panda whoami --json`（⚠ 确认账户 **3394**）")
    print("     ② `%s -X utf8 scripts/futures_cup_reconcile.py --expect-flat`" % PY)
    print("     ③ 读 `docs/futures-cup-path-a-policy-20261007.md` ⇒ 开总闸")
    print("     ④ ⭐ **1 手试单验通道**（⚠ 核对手续费 = 交易所 ×1.5）")
    print()
    print("  ── ⭐ **逐笔过闸命令（⚠ %d 笔）** ──" % len(legs))
    print()
    n = 0
    for lg in legs:
        n += 1
        if a.one and n != a.one:
            continue
        direction = "buy" if lg["side"] == "long" else "sell"
        sym = lg.get("contract_hint") or lg["symbol"]
        px = lg.get("ref_px") or 0
        lots = lg.get("lots", 1)
        print("  # ⭐ %d/%d · %s · %s · z=%s · 参考价 %.1f · 名义 %.0f"
              % (n, len(legs), lg["symbol"], "多" if lg["side"] == "long" else "空",
                 lg.get("z"), px, lg.get("notional", 0)))
        print("  %s -X utf8 scripts/futures_cup_order_gate.py --symbol %s "
              "--direction %s --offset open --volume %d --price %.1f --strategy %s"
              % (PY, sym, direction, lots, px, a.strategy))
        print()
    print("  ⚠ 五条边界（照实）：")
    print("     ① ⛔ **本器不下单** ⇒ 上面每条都要【逐笔过闸】")
    print("     ② ⚠ `--symbol` 用**合约提示**（⚠ 真实合约请先用 `futures_cup_lots.py` 确认）")
    print("     ③ ⚠ `--price` 是**参考价**（⚠ 实际成交价由闸/服务端定）")
    print("     ④ ⚠ 平仓（⚠ 20 交易日后）**另跑一次**本器并把 `--offset` 改 `close`、方向反转")
    print("     ⑤ ⛔ **不指望收益**（⚠ 实测年化 +1.36%）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
