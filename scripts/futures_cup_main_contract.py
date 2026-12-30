# -*- coding: utf-8 -*-
"""⭐⭐⭐ 用【主连的 underlying_symbol】一次拿到真主力 —— ⚠ O(28) 而不是 O(387)。

## 为什么换这条（⚠ 两条实测教训）
1. ⛔ **逐合约取 OI 又慢又废**：实测 3 日 × 387 合约 ⇒ **10 分钟只拿到 2 日 × 11 个**
   ⇒ ⭐ `get_quote_list` 大批量会**等待/超时**（⚠ 且已到期合约多为空）✓
2. ⭐ **tqsdk 主连自带 `underlying_symbol`**（⚠ 我早先实测：`KQ.m@SHFE.rb` ⇒ `SHFE.rb2701`）
   ⇒ ⭐ **每个品种问一次就知道真主力是谁** ⇒ **O(28)** ✓

## 这解决了什么（⚠ 与先前做法的根本区别）
| | 先前 | 本器 |
|---|---|---|
| 主力识别 | ⛔ 启发式（"孤立大单日"，⚠ 召回率一度只有 3%） | ⭐ **官方直给** |
| 取数成本 | ⛔ 387 合约 | ⭐ **28 次** |
| 可审计性 | ⛔ 黑箱 | ⭐ **主力合约代码是明写的** |

## 用法
    python -X utf8 scripts/futures_cup_main_contract.py
"""
from __future__ import annotations

import collections
import csv
import datetime as dt
import pathlib
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
SETTLE = ROOT / "logs" / "futures_cup_contract_settle.csv"
OUT = ROOT / "logs" / "futures_cup_main_contract.csv"
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# ⚠ 交易所前缀（⚠ 注意 tqsdk 用大写所名）
EX_OF = {}


def main() -> int:
    import sqlite3
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT DISTINCT symbol, exchange FROM futures_daily ORDER BY symbol"))
    conn.close()
    for sym, ex in rows:
        EX_OF.setdefault(sym, ex)
    print("⭐ 用主连的 underlying_symbol 直取真主力（⚠ O(%d)）" % len(EX_OF))
    print("═" * 78)

    env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    from tqsdk import TqApi, TqAuth
    api = TqApi(auth=TqAuth(env["TQ_USER"].strip(), env["TQ_PASSWORD"].strip()))
    got: list = []
    try:
        for sym, ex in sorted(EX_OF.items()):
            code = "KQ.m@%s.%s" % (ex.upper(), sym)
            try:
                q = api.get_quote(code)
                u = q.get("underlying_symbol")
                oi = q.get("open_interest")
                lp = q.get("last_price")
                if u:
                    got.append({"variety": sym, "exchange": ex.upper(),
                                "continuous": code, "main": str(u),
                                "oi": (float(oi) if oi == oi and oi else None),
                                "last": (float(lp) if lp == lp and lp else None)})
            except Exception as e:                             # noqa: BLE001
                got.append({"variety": sym, "exchange": ex.upper(), "continuous": code,
                            "main": "", "oi": None, "last": None,
                            "err": str(e)[:50]})
    finally:
        api.close()

    ok = [g for g in got if g.get("main")]
    print("  问询 %d 个品种 ⇒ **拿到主力 %d 个**" % (len(got), len(ok)))
    print()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["variety", "exchange", "continuous", "main",
                                          "oi", "last"],
                           extrasaction="ignore")
        w.writeheader()
        w.writerows(got)
    print("  %-8s %-7s %-14s %12s %12s" % ("品种", "交易所", "**主力合约**", "OI", "最新价"))
    print("  " + "─" * 58)
    for g in ok[:34]:
        print("  %-8s %-7s %-14s %12s %12s"
              % (g["variety"], g["exchange"], g["main"],
                 ("%.0f" % g["oi"]) if g["oi"] else "-",
                 ("%.1f" % g["last"]) if g["last"] else "-"))
    if len(ok) > 34:
        print("  … 另有 %d 个" % (len(ok) - 34))
    miss = [g for g in got if not g.get("main")]
    if miss:
        print()
        print("  ⚠ 未拿到主力的 %d 个：%s" % (len(miss), " ".join(g["variety"] for g in miss[:20])))
    print()
    print("  产物 = %s" % OUT.name)
    print()
    print("  ⭐ 这份表的用法（⚠ 结构性价值）：")
    print("     ① ⭐ **主力合约代码是明写的** ⇒ 换月点可审计（⛔ 不再靠启发式）")
    print("     ② ⭐ 配合 `futures_cup_contract_settle.csv`（逐合约结算价）")
    print("        ⇒ **可以用【结算价】算持仓收益**，⛔ 不必再从主连里「剔跳空」 ✓")
    print("     ③ ⚠ 每日跑一次即可（⚠ 28 次调用，秒级）⇒ ⭐ 可接进每日例程 ✓")
    print()
    print("  ⚠ 三条边界：")
    print("     ① ⚠ 这是**当前**主力 ⇒ ⛔ 不是历史（⚠ 历史要把本表逐日累积）")
    print("     ② ⚠ `KQ.m@` 的 `underlying_symbol` 是 tqsdk 口径 ⇒ ⚠ 与交易所公布的可能差 1 日")
    print("     ③ ⛔ **DCE 品种不在 settle 表里**（⚠ `futures_settle_*` 无大商所）✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
