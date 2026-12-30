# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 分钟数据回补 v2（⭐ 用【新浪】替代 tqsdk 免费版）。

## ⛔ 为什么（⚠️ 照实）
```
⛔ tqsdk 免费版：`get_kline_data_series 仅限专业版` ⇒ ⚠️ **`lu` 分钟只到 2026-09-24**
⇒ ⭐ 而 **`lu` 是层3 的核心品种** ⇒ ⭐ 必须补 ✓
```
## ⭐ 新方案
```
⭐ `ak.futures_zh_minute_sina(symbol="LU2701", period="1")`
   ⇒ ⭐ 实测 **1,023 根** · 最新 **2026-10-09 14:59** ✓
   ⚠️ 但 ⚠️ **只给【当前合约】的近期**（⚠️ 约 1,000 根 ≈ 7 个交易日）
⇒ ⭐ **策略：⭐ 每日累积**（⚠️ 每天跑一次 ⇒ 逐步建立历史）✓
```
## ⚠️ 本器做
| # | 内容 |
|---|---|
| **1** | ⭐ 抓**当前主力合约**的分钟（⚠️ 用 `panda quote` 确认主力）|
| **2** | ⭐ 落盘到**独立表**（⛔ 不污染 `futures_minute`）|
| **3** | ⭐ 幂等（⚠️ 重复运行不重复写）|
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import sqlite3
import sys
import warnings

warnings.filterwarnings("ignore")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
ALTDB = r"<EXCLUDED_DATA_ROOT>\minute_bars_sina.db"
# ⭐ 层3 核心 + 层1 轮换（⚠️ 用【具体合约】· 新浪要大写）
WATCH = {
    "lu": "LU2701", "fu": "FU2701", "eb": "EB2701", "pp": "PP2701",
    "l": "L2701", "eg": "EG2701", "rb": "RB2701", "hc": "HC2701",
    "v": "V2701", "bu": "BU2701", "sc": "SC2612",
}


def main() -> int:
    print("⭐⭐⭐⭐⭐ 分钟数据回补 v2（新浪）")
    print("═" * 100)
    import akshare as ak
    db = sqlite3.connect(ALTDB)
    db.execute("""CREATE TABLE IF NOT EXISTS minute_sina (
        variety TEXT, contract TEXT, ts TEXT, open REAL, high REAL,
        low REAL, close REAL, volume REAL, hold REAL,
        PRIMARY KEY (variety, contract, ts))""")
    db.commit()
    print("  ⭐ 库 = %s · 表 = minute_sina" % ALTDB)
    print()
    print("  %-5s %-9s %8s %10s %10s %s" % ("品种", "合约", "根数", "最新", "最早", "状态"))
    print("  " + "-" * 66)
    ok = bad = 0
    for v, sym in WATCH.items():
        try:
            d = ak.futures_zh_minute_sina(symbol=sym, period="1")
            rows = []
            for _, r in d.iterrows():
                rows.append((v, sym, str(r["datetime"])[:19], float(r["open"]),
                             float(r["high"]), float(r["low"]), float(r["close"]),
                             float(r["volume"]), float(r["hold"])))
            db.executemany("INSERT OR REPLACE INTO minute_sina VALUES (?,?,?,?,?,?,?,?,?)", rows)
            db.commit()
            ds = sorted(str(r["datetime"])[:19] for _, r in d.iterrows())
            print("  ⭐ %-5s %-9s %8d %10s %10s ✅" % (v, sym, len(rows), ds[-1][:16], ds[0][:16]))
            ok += 1
        except Exception as e:
            print("  ⛔ %-5s %-9s ⇒ %s" % (v, sym, str(e)[:40]))
            bad += 1
    print()
    # ⭐ 汇总
    n = list(db.execute("SELECT variety, COUNT(*), MAX(ts) FROM minute_sina GROUP BY variety"))
    print("  ── ⭐⭐ 库内累计 ──")
    tot = 0
    for v, c, mx in sorted(n):
        tot += c
        print("     ⭐ %-5s %8d 根 · 最新 %s" % (v, c, mx))
    print("     ⭐ **合计 %d 根**" % tot)
    db.close()
    print()
    print("  ⭐ 本次成功 %d · 失败 %d" % (ok, bad))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **新浪只给当前合约的近期**（⚠️ 约 1,000 根）")
    print("     ② ⚠ **落到独立库**（⛔ 不污染 `futures_minute`）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
