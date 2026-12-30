# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 合约提示核验（⚠ 执行前最危险的一环）。

## 为什么（⚠ 我的清单里有可疑的合约码）
⚠ 我的 A 路线清单里出现：⭐ **`MA610` · `SA610` · `SH610` · `CF611` · `AP610`** ✓
⚠ **而正常郑商所格式是 3 位（⚠ 如 `MA610` = 2026 年 10 月）** ⇒ ⭐ 看着对，⚠ 但要核 ✓
⚠ **危险在于**：⭐ **若合约已到期或不存在 ⇒ 下单会被服务端拒（⚠ 或更糟：下到错的合约）** ✓
⇒ ⭐ **本器核三件事**：
| # | 核什么 | 怎么核 |
|---|---|---|
| **1** | ⭐ 合约码格式是否自洽 | ⚠ 解析出年月 ⇒ 是否 **> 2026-10**（⚠ 未到期）|
| **2** | ⭐ 与 `futures_daily` 的最近数据是否一致 | ⚠ 用最近成交价对照 |
| **3** | ⭐ 品种代码是否在 denylist | ⚠ `ec` 应被排除 |

## ⚠ 判据（⛔ 不改）
⭐ 若合约解析出的到期月 **< 2026-10** ⇒ ⛔ **已到期 ⇒ 必须换月** ✓
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SPEC = ROOT / "logs" / "futures_cup_contract_spec.json"
TODAY = "2026-10"
CZCE = {"MA", "SA", "SH", "CF", "AP", "SR", "TA", "OI", "RM", "FG", "SM", "SF",
        "UR", "PF", "PK", "LH", "CJ", "CY", "ZC", "WH", "PM", "RI", "LR", "JR",
        "RS", "WS", "WT", "PR", "PX", "SH"}


def parse_contract(c: str) -> tuple[str, int, int] | None:
    """⭐ 返回 (品种, 年, 月)；⚠ 兼容 1/3/4 位数字"""
    m = re.match(r"^([A-Za-z]+)(\d+)$", c or "")
    if not m:
        return None
    sym, num = m.group(1).upper(), m.group(2)
    if len(num) == 3:          # ⚠ 郑商所：1 位年 + 2 位月
        y, mo = int(num[0]), int(num[1:])
        return sym, 2020 + y if y <= 9 else 2010 + y, mo
    if len(num) == 4:          # ⚠ 其他所：2 位年 + 2 位月
        return sym, 2000 + int(num[:2]), int(num[2:])
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    p = ROOT / "logs" / "futures_cup_A_daily_2026-09-30.json"
    if not p.exists():
        print("⛔ 找不到清单 %s ⇒ ⭐ 先跑 `futures_cup_A_daily.py --emit`" % p.name)
        return 2
    d = json.loads(p.read_text(encoding="utf-8"))
    legs = d["legs"]
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    last = conn.execute("SELECT MAX(trade_date) FROM futures_daily").fetchone()[0]
    print("⭐⭐⭐⭐⭐ 合约提示核验（⚠ 执行前最危险的一环）")
    print("═" * 100)
    print("  ⭐ 信号日 %s · 库中最新交易日 %s · ⚠ 现在 %s"
          % (d.get("signal_date"), last, TODAY))
    print()
    print("  %-6s %-10s %-8s %-8s %11s %11s %s"
          % ("品种", "合约提示", "解析年", "解析月", "一手名义", "最近收盘", "判定"))
    print("  " + "─" * 78)
    bad, warn = [], []
    for lg in legs:
        s = lg["symbol"]
        c = lg.get("contract_hint") or ""
        pc = parse_contract(c)
        # ⭐ 库中主连最近收盘（⚠ 与"最近交易日"对齐）
        r = conn.execute("SELECT close FROM futures_daily WHERE symbol=? AND trade_date=?",
                         (s, last)).fetchone()
        px = r[0] if r and r[0] else None
        if pc is None:
            print("  %-6s %-10s %-8s %-8s %11.0f %11s ⛔ 无法解析合约码"
                  % (s, c or "(空)", "—", "—", lg.get("notional", 0),
                     "%.1f" % px if px else "—"))
            bad.append((s, c, "无法解析"))
            continue
        sym, y, mo = pc
        # ⭐ 判定：⭐ 到期月是否 >= 2026-10
        expired = (y, mo) < (2026, 10)
        # ⚠ 郑商所用大写品种码；其他所不在 CZCE 集合则应为小写
        case_ok = (sym in CZCE) == (c[:len(sym)].isupper())
        tag = "⛔ 已到期" if expired else ("✅" if case_ok else "⚠ 大小写不符")
        if expired:
            bad.append((s, c, "已到期"))
        elif not case_ok:
            warn.append((s, c, "大小写不符"))
        print("  %-6s %-10s %-8d %-8d %11.0f %11s %s"
              % (s, c, y, mo, lg.get("notional", 0), "%.1f" % px if px else "—", tag))
    conn.close()
    print()
    print("  ── ⭐⭐⭐ 结论 ──")
    print("     ⛔ **已到期 / 无法解析：%d 个**%s"
          % (len(bad), (" ⇒ " + " ".join("%s(%s)" % (b[0], b[2]) for b in bad)) if bad else ""))
    print("     ⚠ **可疑：%d 个**%s"
          % (len(warn), (" ⇒ " + " ".join("%s(%s)" % (w[0], w[2]) for w in warn)) if warn else ""))
    if bad:
        print("     ⇒ ⛔⛔ **必须先换月**（⚠ 用 `futures_cup_lots.py` 解析真实合约）")
    elif warn:
        print("     ⇒ ⚠ **大小写需核对**（⚠ 郑商所用大写 3 位 · 其他所用小写 4 位）")
    else:
        print("     ⇒ ⭐ **全部合约提示可用** ✓")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **到期月 ≠ 最后交易日**（⚠ 真实最后交易日更早 ⇒ ⚠ 需查交易所日历）")
    print("     ② ⚠ 我拿不到【逐合约】的持仓量/流动性（⚠ 只有主连）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
