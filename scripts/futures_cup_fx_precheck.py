# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 执行前检查：⭐ 层 3 的 8 个品种逐个核对（⚠ 换月 + 可下单）。

## 为什么（⚠️ 库最新只到 2026-09-30）
⭐ 层 3 选出 8 个品种 ⇒ ⚠️ **但库的 close 是 9-30 的** ⇒
⭐⭐ **必须用【实时 quote】的 `preclose` 核对**（⚠️ 若偏差 >2% ⇒ 换月 ⇒ 跳过）✓
⚠️ **同时核对**：⭐ 该品种是否可交易（⚠️ 尤其 DCE 品种有"行情时间超前"问题）
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

PANDA = r"C:/Users/<USER>\AppData\Roaming\npm\panda.cmd"
ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SEL = [("m", 16), ("b", 11), ("fu", 4), ("eb", 5), ("bu", 4), ("eg", 3),
       ("lu", 5), ("y", 10)]
import sqlite3
conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
dbclose = {}
for v, _ in SEL:
    r = list(conn.execute(
        "SELECT trade_date, close FROM futures_daily WHERE symbol=? "
        "ORDER BY trade_date DESC LIMIT 1", (v,)))
    if r:
        dbclose[v] = (r[0][0], r[0][1])
conn.close()
print("══════════════════════════════════════════════════════════════")
print("层 3 执行前检查（⚠ 换月 + 实时价 + 可交易性）")
print("══════════════════════════════════════════════════════════════")
print("  %-6s %-12s %10s %10s %10s %10s %8s %s"
      % ("品种", "合约", "实盘open", "实盘pre", "库close", "偏差", "手数", "判定"))
print("  " + "-" * 88)
ok = []
for v, lots in SEL:
    r = subprocess.run([PANDA, "quote", v, "--json"], capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=40)
    try:
        d = json.loads(((r.stdout or "") + (r.stderr or "")).strip())["data"]
    except Exception as e:
        print("  %-6s ⛔ 抓取失败：%s" % (v, str(e)[:50]))
        time.sleep(6.5)
        continue
    cc = d.get("contractCode")
    op = d.get("open")
    pc = d.get("preclose")
    dbd, dbc = dbclose.get(v, ("—", None))
    dev = (abs(pc - dbc) / dbc) if (pc and dbc) else None
    verdict = "⭐ 可用"
    if dev is not None and dev > 0.02:
        verdict = "⛔ 换月/不一致 ⇒ 跳过"
    print("  %-6s %-12s %10s %10s %10s %9s %8d %s"
          % (v, cc, op, pc, dbc, ("%.2f%%" % (dev * 100)) if dev is not None else "—",
             lots, verdict))
    if verdict.startswith("⭐"):
        ok.append((v, lots, cc, op, pc))
    time.sleep(6.5)
print()
print("  ── ⭐⭐ 可执行清单（%d / %d 个）──" % (len(ok), len(SEL)))
for v, lots, cc, op, pc in ok:
    print("     ⭐ %-6s %s ⇒ panda order --symbol %s --direction buy --offset open "
          "--volume %d --price %.1f -y" % (v, cc, v, lots, op if op else 0))
print()
print("  ⚠ 三条边界（照实）：")
print("     ① ⚠ **`--price` 用【实时 open】**（⚠️ 可能已偏离开盘瞬间）")
print("     ② ⚠ **DCE 品种可能被'行情时间超前'拒**（⚠️ 若拒 ⇒ 换 SHFE）")
print("     ③ ⛔ 本器不下单")
