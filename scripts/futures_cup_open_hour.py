# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 定位：中国主连日线的 `open` 到底是【哪个钟点】？

## 为什么（⚠ 这是全部异常的最终解释）
⭐ 上一轮定位到：⛔ **`p`（棕榈）的 ρ(外盘→日盘) = −0.13**，
⚠ **而回测声称该映射命中率 73%** ⇒ ⛔ **两者测的不是同一段时间** ✓
⭐ 我的推断：⭐ **主连日线的 `open` = 【前夜 21:00 的夜盘开盘】**（⛔ 不是 09:00 日盘开盘）✓
⇒ ⛔ **而 21:00 早于外盘信息产生** ⇒ **回测里的"开盘进场"根本不可能执行** ✓

## ⚠ 本器（⚠ 用分钟数据直接量）
1. ⭐ 取某日的**分钟序列**（⚠ 含夜盘与日盘）
2. ⭐ 比对该日**日线的 `open`** 等于**分钟序列的哪一根**
3. ⭐ 同样比对 `close`
"""
from __future__ import annotations

import collections
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def main() -> int:
    import warnings
    warnings.filterwarnings("ignore")
    import akshare as ak
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    print("⭐⭐⭐⭐⭐ 定位：主连日线的 `open` 是【哪个钟点】？")
    print("═" * 100)
    for code, cns in (("CU0", "cu"), ("RB0", "rb"), ("P0", "p"), ("AU0", "au")):
        try:
            df = ak.futures_zh_minute_sina(symbol=code, period="1")
        except Exception as e:                                   # noqa: BLE001
            print("  %-5s ⛔ 拉取失败 %s" % (cns, str(e)[:40]))
            continue
        if df is None or len(df) < 50:
            continue
        df = df.copy()
        df["dt"] = df["datetime"].astype(str)
        df["op"] = df["open"].astype(float)
        df["cl"] = df["close"].astype(float)
        days = sorted({d[:10] for d in df["dt"]})
        # ⭐ 取最近 3 天
        for d in days[-3:]:
            sub = df[df["dt"].str[:10] == d].sort_values("dt")
            if len(sub) < 20:
                continue
            row = list(conn.execute(
                "SELECT trade_date, open, high, low, close FROM futures_daily "
                "WHERE symbol=? AND trade_date=?", (cns, d)))
            if not row:
                print("  %-5s %s ⚠ 日线无该日" % (cns, d))
                continue
            _td, do, dh, dl, dc = row[0]
            first_dt = sub["dt"].iloc[0]
            last_dt = sub["dt"].iloc[-1]
            first_op = sub["op"].iloc[0]
            last_cl = sub["cl"].iloc[-1]
            # ⭐ 在分钟序列里找【哪一根的 open 等于日线 open】
            match_op = sub[abs(sub["op"] - float(do)) < 1e-6]
            match_cl = sub[abs(sub["cl"] - float(dc)) < 1e-6]
            print("  %-5s %s  日线 open=%.1f close=%.1f" % (cns, d, float(do), float(dc)))
            print("        分钟序列范围：%s → %s（%d 根）" % (first_dt, last_dt, len(sub)))
            print("        分钟首根 open=%.1f · 末根 close=%.1f" % (first_op, last_cl))
            if len(match_op):
                print("        ⭐ **日线 open 命中分钟序列的：%s**"
                      % " ".join(str(x) for x in match_op["dt"].tolist()[:4]))
            else:
                print("        ⚠ 日线 open 未命中任何分钟 open")
            if len(match_cl):
                print("        ⭐ **日线 close 命中分钟序列的：%s**"
                      % " ".join(str(x) for x in match_cl["dt"].tolist()[:4]))
            else:
                print("        ⚠ 日线 close 未命中任何分钟 close")
            print()
    conn.close()
    print("  ── ⭐⭐⭐ 判读 ──")
    print("     ⭐ 若 **日线 open = 前夜 21:00 的那根** ⇒ ⛔ **回测的「开盘进场」不可能执行** ✓")
    print("     ⭐ 若 **日线 open = 当日 09:00 的那根** ⇒ ⭐ 那么回测的进场点是可交易的 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
