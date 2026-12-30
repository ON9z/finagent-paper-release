# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 实时数据校验 + 层3 信号重算（⚠️ 本地库滞后 6 日！）。

## ⛔ 严重发现（⚠️ 照实）
```
⛔ **本地 `futures_daily` 的商品期货只到 2026-09-30**（⚠️ 滞后 6 个交易日）
   ⚠️ 而金融期货与贵金属到 2026-10-08
⇒ ⚠️ **我的层3 信号会用 9 月 30 日的数据** ⇒ ⭐ **必须用实时源** ✓

⭐ 而 akshare `futures_zh_daily_sina` 有 10-08：
   ⭐ `LU0` ⇒ o 5416 · c **5723**（⚠️ 从 5162 涨 **10.9%**！）
   ⭐ `FU0` ⇒ o 4700 · c **5179**（⚠️ 从 4434 涨 **16.8%**！）
```
## ⚠️ 本器做
| # | 内容 |
|---|---|
| **1** | ⭐ **抓 lu/fu 的最新日线**（⚠️ akshare 新浪）|
| **2** | ⭐ **对比本地库**（⚠️ 量化滞后）|
| **3** | ⭐ **重算 CL 信号**（⚠️ 用最新）|
"""
from __future__ import annotations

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
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
OUT = ROOT / "logs" / "fresh_daily.json"


def main() -> int:
    print("⭐⭐⭐⭐⭐ 实时数据校验（⚠ 本地库滞后）")
    print("═" * 110)
    import akshare as ak
    fresh = {}
    print("  ── ① ⭐ 抓 lu/fu 的最新日线（⚠ akshare 新浪主连）──")
    for s, sym in (("lu", "LU0"), ("fu", "FU0"), ("sc", "SC0"), ("bu", "BU0")):
        try:
            d = ak.futures_zh_daily_sina(symbol=sym)
            rec = {}
            for _, r in d.iterrows():
                rec[str(r["date"])[:10]] = [float(r["open"]), float(r["high"]),
                                            float(r["low"]), float(r["close"])]
            fresh[s] = rec
            ds = sorted(rec)
            print("     ⭐ %-4s（%s）⇒ ✅ **%d 行** · 最新 = **%s**" % (s, sym, len(rec), ds[-1]))
            for d2 in ds[-3:]:
                print("        %s o=%.0f h=%.0f l=%.0f c=%.0f" % (d2, *rec[d2]))
        except Exception as e:
            print("     ⛔ %-4s（%s）⇒ %s" % (s, sym, str(e)[:60]))
    OUT.write_text(json.dumps(fresh, ensure_ascii=False), encoding="utf-8")
    print()
    print("  ── ② ⭐ 对比本地库（⚠ 量化滞后）──")
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    for s in fresh:
        loc = {r[0]: r[4] for r in mc.execute(
            "SELECT trade_date, open, high, low, close FROM futures_daily WHERE symbol=?", (s,))}
        lds = sorted(loc)
        fds = sorted(fresh[s])
        print("     ⭐ %-4s：本地最新 %s · ⭐ akshare 最新 **%s**" % (s, lds[-1], fds[-1]))
        # ⭐ 重叠期的收盘对比
        ov = sorted(set(lds) & set(fds))[-3:]
        for d in ov:
            a, b = loc[d], fresh[s][d][3]
            dd = (a - b) / b * 100 if b else 0
            print("        %s：本地 %.0f · akshare %.0f · ⚠️ 差 **%+.2f%%**" % (d, a, b, dd))
    mc.close()
    print()
    print("  ── ③ ⭐ CL 信号（⚠ 用最新）──")
    try:
        cl = ak.futures_foreign_hist(symbol="CL")
        rec = {}
        for _, r in cl.iterrows():
            rec[str(r["date"])[:10]] = float(r["close"])
        ds = sorted(rec)
        print("     ⭐ CL 最新 3 日：%s" % " · ".join("%s=%.2f" % (d, rec[d]) for d in ds[-3:]))
        r1 = rec[ds[-1]] / rec[ds[-2]] - 1.0
        print("     ⭐ **CL %s 收益 = %+.4f%%**" % (ds[-1], r1 * 100))
        print("     ⭐ 层3 触发（|ret|≥1%%）：**%s**" % ("✅ 是" if abs(r1) >= 0.01 else "⛔ 否"))
    except Exception as e:
        print("     ⛔ CL ⇒ %s" % str(e)[:60])
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **新浪主连是【不复权】** ⇒ ⚠️ 换月点会跳（⚠️ 需过滤）")
    print("     ② ⚠ **akshare 只有日线**（⚠️ 无分钟 ⇒ 滑点模型仍用旧数据）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
