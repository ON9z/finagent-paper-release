# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 实盘成交价 vs 回测价（⚠️ 自审发现的【双重计算】风险）。

## ⛔ 自审发现的疑点（⚠️ 照实）
```
⚠️ 我的回测：⭐ 用【开盘价】进场（⚠️ 主连日线的 open）
⚠️ 我的实盘：⭐ 用【卖一价】下单（⚠️ = 开盘价 + 半价差）⇒ ⭐ 立即成交
⭐ 我又在成本里加了【半价差】⇒ ⚠️ **可能双重计算**
⇒ ⭐ **必须实测**：⭐ 我的真实成交价 vs 当时市价差多少 ✓
```
## ⚠️ 本器做
⭐ 用【我今天的 3 笔真实成交】对比【分钟库的当时价 + 日线开盘价】
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import sqlite3
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
MBAR = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
PANDA = r"C:/Users/<USER>\AppData\Roaming\npm\panda.cmd"


def main() -> int:
    print("⭐⭐⭐⭐⭐ 实盘成交价 vs 回测价")
    print("═" * 104)
    # ⭐ ① 我的真实成交
    p = subprocess.run([PANDA, "trades", "--json"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=90)
    j = json.loads((p.stdout or "").strip())
    print("  ── ① ⭐ 我的真实成交（%d 笔）──" % len(j["data"]))
    for t in j["data"]:
        print("     %s %-12s %s手 @ **%s**" % (t.get("tradeTime"), t.get("contractCode"),
                                              t.get("volume"), t.get("price")))
    print()
    # ⭐ ② 逐笔对比分钟价
    mb = sqlite3.connect(f"file:{MBAR}?mode=ro", uri=True)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    print("  ── ② ⭐⭐ 成交价 vs 分钟库当时价（⚠ 量化真实滑点）──")
    print("     %-22s %-10s %10s %10s %12s %12s"
          % ("成交时刻", "品种", "我的成交", "分钟open", "分钟close", "滑点(bps)"))
    print("     " + "-" * 82)
    for t in j["data"]:
        ts = str(t.get("tradeTime") or "")
        cc = str(t.get("contractCode") or "")
        px_ = t.get("price")
        if not ts or not px_:
            continue
        sym = cc.split(".")[0]
        # ⚠️ 品种名映射（⚠️ rb2701 ⇒ rb）
        base = "".join(ch for ch in sym if ch.isalpha())
        mins = list(mb.execute(
            "SELECT ts, open, close FROM futures_minute WHERE symbol=? AND ts LIKE ? "
            "ORDER BY ts LIMIT 3", (base, ts[:16] + "%")))
        if not mins:
            # ⚠️ 试前一分钟
            t0 = dt.datetime.strptime(ts[:19], "%Y-%m-%d %H:%M:%S") - dt.timedelta(minutes=1)
            mins = list(mb.execute(
                "SELECT ts, open, close FROM futures_minute WHERE symbol=? AND ts LIKE ? "
                "ORDER BY ts LIMIT 3", (base, t0.strftime("%Y-%m-%d %H:%M") + "%")))
        if not mins:
            print("     %-22s %-10s %10s %10s %12s %12s ⚠️ 分钟库无此数据"
                  % (ts[:19], sym, px_, "-", "-", "-"))
            continue
        m0 = mins[0]
        slip = (px_ - m0[1]) / m0[1] * 10000 if m0[1] else 0
        print("     %-22s %-10s %10s %10s %12s %+12.2f"
              % (ts[:19], sym, px_, m0[1], m0[2], slip))
    print()
    # ⭐ ③ 对比日线开盘价
    print("  ── ③ ⭐ 成交价 vs 【日线开盘价】（⚠ 我回测用的价）──")
    print("     %-10s %12s %12s %12s" % ("品种", "日线open", "我的成交", "差(bps)"))
    print("     " + "-" * 50)
    for t in j["data"]:
        ts = str(t.get("tradeTime") or "")
        cc = str(t.get("contractCode") or "")
        px_ = t.get("price")
        sym = "".join(ch for ch in cc.split(".")[0] if ch.isalpha()).lower()
        d = ts[:10]
        r = list(mc.execute(
            "SELECT open FROM futures_daily WHERE symbol=? AND trade_date=?", (sym, d)))
        if not r or not r[0][0]:
            continue
        op = r[0][0]
        print("     %-10s %12s %12s %+12.2f" % (sym, op, px_, (px_ - op) / op * 10000))
    mb.close()
    mc.close()
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【滑点 ≈ 0】⇒ ⭐ **回测的开盘价 = 我的实际成交价**")
    print("        ⇒ ⭐ **成本里【不该】再加半价差** ⇒ ⭐ 效应/成本 = 11.7（过）")
    print("     ⚠️ 若【滑点 ≈ 半价差】⇒ ⚠️ **成本要算半价差** ⇒ ⭐ 5.8（不过）")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **只 3 笔样本**（⚠️ 不足以定论）")
    print("     ② ⚠ **我用的限价有时高于市价**（⚠️ hc 用了 3274 而市价 3241）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
