# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 日线数据自动补充器（⚠️ 解决本地库滞后 6 天）。

## ⛔ 为什么（⚠️ 2026-10-09 发现）
```
⛔ 本地 `futures_daily` 的【商品期货只到 2026-09-30】（⚠️ 滞后 6 个交易日）
   ⚠️ 而金融期货与贵金属到 2026-10-08
⇒ ⚠️ **我的层3 信号会用 9 月 30 日的数据** ⇒ ⭐ 已改用 akshare 实时 ✓
⇒ ⭐ **但每晚手工抓不可靠** ⇒ ⭐ **本器自动补充** ✓
```
## ⚠️ 本器做
| # | 内容 |
|---|---|
| **1** | ⭐ 抓 akshare 新浪主连（⭐ `RB0`/`LU0`/`FU0` 等）|
| **2** | ⭐ **落盘到【独立文件】**（⛔ **不写主库** · 避免污染）|
| **3** | ⭐ 输出每品种的最新日期（⚠️ 与前值对比）|
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import sys
import warnings

warnings.filterwarnings("ignore")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
OUT = ROOT / "logs" / "fresh_daily_cache.json"
# ⭐ 层3 与层1 的品种（⚠️ 加能源系全 13 个用于研究）
WATCH = {
    # ⭐ 层3 核心
    "lu": "LU0", "fu": "FU0", "sc": "SC0", "bu": "BU0", "pg": "PG0",
    # ⭐ 能源系其余
    "eb": "EB0", "l": "L0", "pp": "PP0", "v": "V0", "eg": "EG0",
    "TA": "TA0", "PF": "PF0", "MA": "MA0",
    # ⭐ 层1 轮换
    "rb": "RB0", "hc": "HC0",
    # ⭐ 贵金属（⚠️ 对照）
    "ag": "AG0", "au": "AU0",
}


def main() -> int:
    print("⭐⭐⭐⭐⭐ 日线数据自动补充器")
    print("═" * 100)
    print("  ⭐ 目标 = %d 个品种" % len(WATCH))
    cache = {}
    if OUT.exists():
        try:
            cache = json.loads(OUT.read_text(encoding="utf-8"))
        except Exception:
            cache = {}
    import akshare as ak
    ok = bad = 0
    print()
    print("  %-5s %-7s %10s %10s %12s %s"
          % ("品种", "新浪码", "行数", "最新日期", "最新收盘", "状态"))
    print("  " + "-" * 66)
    for v, sym in WATCH.items():
        try:
            d = ak.futures_zh_daily_sina(symbol=sym)
            rec = {}
            for _, r in d.iterrows():
                rec[str(r["date"])[:10]] = [float(r["open"]), float(r["high"]),
                                            float(r["low"]), float(r["close"])]
            old = cache.get(v, {})
            old_ds = sorted(old)
            cache[v] = rec
            ds = sorted(rec)
            chg = ""
            if old_ds and ds[-1] != old_ds[-1]:
                chg = "⭐ 新 %s" % ds[-1]
            print("  ⭐ %-5s %-7s %10d %10s %12.0f %s"
                  % (v, sym, len(rec), ds[-1], rec[ds[-1]][3], chg))
            ok += 1
        except Exception as e:
            print("  ⛔ %-5s %-7s ⇒ %s" % (v, sym, str(e)[:44]))
            bad += 1
    OUT.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    print()
    print("  ⭐ 成功 %d · 失败 %d ⇒ 已写 **%s**" % (ok, bad, OUT.name))
    print()
    # ⭐ 汇总
    print("  ── ⭐⭐ 最新日期分布 ──")
    import collections
    g = collections.defaultdict(list)
    for v, rec in cache.items():
        if rec:
            g[sorted(rec)[-1]].append(v)
    for d in sorted(g, reverse=True):
        print("     ⭐ %s ⇒ %s" % (d, " ".join(g[d])))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **新浪主连是【不复权】** ⇒ ⚠️ 换月点会跳")
    print("     ② ⚠ **主连口径可能与本地库不同**（⚠️ `lu` 已证实差 5.95%）")
    print("     ③ ⛔ **本器不写主库**（⚠️ 独立文件 ⇒ 避免污染）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
