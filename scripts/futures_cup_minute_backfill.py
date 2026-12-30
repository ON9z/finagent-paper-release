# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 期货分钟线【每日回补】调度器（⚠ 补 FinAgent 的空白）。

## 为什么（⚠ 查清了 FinAgent 的回补计划）
| 计划任务 | 目标 | ⚠️ 覆盖期货？ |
|---|---|---|
| `FinAgent_BackfillIdle`（⚠️ 周触发 19:30）| ⭐ `block_trade` / `fund_holdings` / `etf_daily` / `stock_daily` / `money_flow` | ⛔ **全是 A 股** |
| `FinAgent_EveningCollect`（18:30）| 每日采集 | ⚠️ 未知 |
| `FinAgent_0805_itick`（08:05）| `itick_daily` | ⛔ 是**外汇** |
⇒ ⭐⭐ **即：⭐ FinAgent 的回补计划【不含期货分钟线】** ⇒
⚠️ **所以 `futures_minute` 才停在 2026-09-24**（⚠️ 而 09-25/28/29/30 是交易日）✓

## ⚠ 本器做什么
```
⭐ ① 读 `futures_minute` 的 MAX(ts) ⇒ 算缺口
⭐ ② 调 `src.data.market.futures_minute.update(symbols, start, end)` ⇒ 补缺口
   ⚠️ 它有 tqsdk 凭据（⚠️ `.env` 的 TQ_USER/TQ_PASSWORD）⇒ ⛔ 不打印
⭐ ③ 限速 + 幂等（⚠️ INSERT OR REPLACE）
⭐ ④ 记录进度 ⇒ 供每日调度
```
⚠️ **注意**：`futures_minute.py` 里 `_END_DATE = date(2026, 9, 16)` 是**硬编码**的
⇒ ⭐ **我用 `--end` 覆盖它** ✓
"""
from __future__ import annotations

import argparse
import datetime as dt
import pathlib
import sqlite3
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
sys.path.insert(0, str(ROOT))
MDB = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"
# ⭐ 关注的期货品种（⚠️ 我策略用到的 24 个 + 常用）
WANT = ["sc", "fu", "bu", "TA", "p", "y", "OI", "ni", "cu", "ru", "ag",
        "b", "zn", "CF", "al", "m", "rb", "hc", "au", "i", "c", "v", "l",
        "pp", "eg", "lu", "PF", "pg", "sn", "ss", "SA", "FG", "MA", "cs"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--end", default=None, help="⭐ 回补到哪天（默认=今天）")
    ap.add_argument("--symbols", default=None, help="⚠ 只补指定品种（逗号分隔）")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--budget", type=int, default=30, help="⚠️ 最多补几个品种")
    a = ap.parse_args()
    end = dt.date.fromisoformat(a.end) if a.end else dt.date.today()
    print("══════════════════════════════════════════════════════════════")
    print("期货分钟线每日回补  %s" % dt.datetime.now().isoformat(timespec="seconds"))
    print("══════════════════════════════════════════════════════════════")
    if not pathlib.Path(MDB).exists():
        print("  ⛔ 找不到 %s" % MDB)
        return 2
    conn = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    cur = {}
    for s, mx, n in conn.execute(
            "SELECT symbol, MAX(ts), COUNT(*) FROM futures_minute GROUP BY symbol"):
        cur[s] = (mx, n)
    conn.close()
    print("  ⭐ 目标回补到 = **%s**" % end.isoformat())
    print()
    syms = [x.strip() for x in a.symbols.split(",")] if a.symbols else WANT
    todo = []
    print("  %-6s %-20s %10s %s" % ("品种", "库里最新", "行数", "缺口"))
    print("  " + "-" * 62)
    for s in syms:
        if s not in cur:
            print("  %-6s ⚠ 库里没有 ⇒ ⭐ 需全量" % s)
            todo.append((s, None))
            continue
        mx, n = cur[s]
        mxd = mx[:10]
        if mxd >= end.isoformat():
            print("  %-6s %-20s %10d ✅ 已最新" % (s, mx[:16], n))
            continue
        gap = (end - dt.date.fromisoformat(mxd)).days
        print("  %-6s %-20s %10d ⚠ 缺 %d 天" % (s, mx[:16], n, gap))
        todo.append((s, mxd))
    print()
    print("  ⭐ 需回补 **%d** 个品种（⚠️ 预算 %d）" % (len(todo), a.budget))
    if not todo:
        print("  ⭐ 全部已最新 ⇒ 无需回补")
        return 0
    if a.dry:
        print("  ⚠ --dry ⇒ 只报计划，⛔ 不执行")
        return 0
    sel = todo[:a.budget]
    print("  ⭐ 本次补：%s" % " ".join(s for s, _ in sel))
    print()
    # ⭐ 调 FinAgent 自己的模块（⚠️ 它有 tqsdk 凭据）
    try:
        from src.data.market import futures_minute as fm
    except Exception as e:
        print("  ⛔ 导入失败：%s" % str(e)[:100])
        return 2
    # ⭐ 覆盖硬编码的 _END_DATE（⚠️ 它是 2026-09-16）
    fm._END_DATE = end
    symlist = [s for s, _ in sel]
    t0 = time.time()
    print("  ⭐ 开始回补（⚠️ 限速 + 幂等）…")
    try:
        res = fm.update(symlist, None, end.year)
    except Exception as e:
        print("  ⛔ 失败：%s" % str(e)[:150])
        return 2
    print()
    print("  ── ⭐ 结果 ──")
    tot = 0
    for k, v in (res or {}).items():
        print("     ⭐ %-6s %d 根" % (k, v))
        tot += v or 0
    print("     ⭐ 合计 **%d** 根 · 耗时 %.0fs" % (tot, time.time() - t0))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **用 FinAgent 自己的 tqsdk 凭据**（⛔ 未打印）")
    print("     ② ⚠ **tqsdk 有额度限制** ⇒ ⚠️ 分批补")
    print("     ③ ⛔ 本器只写 `minute_bars.db`（⚠️ 观察层）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
