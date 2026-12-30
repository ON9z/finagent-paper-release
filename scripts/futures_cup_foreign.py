# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 跨市场新维度：⭐ 外盘隔夜 ⇒ 国内商品（⚠️ 库外数据 · 首次可得）。

## 为什么（⚠ 我刚实测到源）
⭐ `ak.futures_foreign_hist` ✅ **可用**：
| 代码 | 行数 | 起止 |
|---|---|---|
| `CL`（WTI 原油）| **7,691** | **1996-10-08 → 2026-10-08** |
| `GC`（COMEX 黄金）| 2,589 | 2016-10-10 → 2026-10-08 |
| `HG`（COMEX 铜）| 2,590 | 同上 |
⇒ ⭐⭐ **即：⭐ 我此前说"外盘无源"是【错的】** ⇒ ⭐ **立刻用它做跨市场测试** ✓

## ⚠ 逻辑（⚠ 无前视）
```
⭐ 外盘 d 日（美东）收盘 ⇒ ⭐ 国内 d+1 交易日的【21:00 夜盘开盘~15:00】段
⚠ 时区：⭐ 美盘 CL 的 "d 日" 收盘 = 北京时间 d+1 凌晨 ⇒
   ⭐ 所以外盘 d 日的变动【先于】国内 d+1 夜盘 ⇒ ⭐ 可用 ✓
```
## ⚠ 品种映射（⚠ 我自定 · 需谨慎）
| 外盘 | 国内 |
|---|---|
| `CL` 原油 | `sc` `fu` `bu` `TA` `MA` `pp` `l` `v` `eg` |
| `GC` 黄金 | `au` `ag` |
| `HG` 铜 | `cu` `al` `zn` |
| `SI` 白银 | `ag` |
| `ZS` 大豆 | `m` `a` `y` `p`（⚠ 该源取不到）|
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import pathlib
import sqlite3
import sys
import time
import warnings

warnings.filterwarnings("ignore")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
import akshare as ak

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
OUT = ROOT / "logs" / "futures_cup_foreign.json"
CODES = ["CL", "GC", "HG", "SI", "NG", "ZC", "ZW", "ZS", "ZC"]
MAP = {
    "CL": ["sc", "fu", "bu", "TA", "MA", "pp", "l", "v", "eg", "PG"],
    "GC": ["au", "ag"],
    "HG": ["cu", "al", "zn", "ni"],
    "SI": ["ag", "au"],
    "NG": ["PG", "l"],
}


def st(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, 0)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true")
    a = ap.parse_args()
    print("⭐⭐⭐⭐⭐ 跨市场新维度：外盘隔夜 ⇒ 国内商品（⚠ 库外数据）")
    print("═" * 104)
    # ══ 抓取（⚠ 带缓存）
    if OUT.exists() and not a.fetch:
        cache = json.loads(OUT.read_text(encoding="utf-8"))
        print("  ⭐ 用缓存 %s（%d 个代码）" % (OUT.name, len(cache)))
    else:
        cache = {}
        for c in dict.fromkeys(CODES):
            try:
                d = ak.futures_foreign_hist(symbol=c)
                cache[c] = {str(r["date"])[:10]: [float(r["open"]), float(r["close"])]
                            for _, r in d.iterrows()
                            if r.get("close") and r.get("open")}
                print("  ✅ %-4s ⇒ %d 日" % (c, len(cache[c])))
            except Exception as e:
                print("  ⛔ %-4s ⇒ %s" % (c, str(e)[:60]))
            time.sleep(1.5)
        OUT.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
        print("  ✅ 落盘 %s（%.0f KB）" % (OUT.name, OUT.stat().st_size / 1024))
    print()
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    # ⭐ 国内序列
    dom = {}
    for c in {v for vs in MAP.values() for v in vs}:
        rows = list(conn.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date", (c,)))
        ser, prev = {}, None
        for d, o, cc in rows:
            if cc and prev:
                ser[d] = dict(o=o, c=cc, pc=prev)
            prev = cc if cc else prev
        dom[c] = ser
    conn.close()
    print("  ⭐ 国内品种：%d 个" % len(dom))
    print()
    # ⭐ 逐映射测
    print("  ── ⭐ 外盘收益 ⇒ 国内次日（⚠ 21:00→15:00 段）──")
    print("     %-6s %-6s %8s %12s %9s %10s" % ("外盘", "国内", "数量", "净收益", "t", "胜率"))
    print("     " + "-" * 60)
    allpairs = []
    for fc, dcs in MAP.items():
        if fc not in cache:
            continue
        fs = sorted(cache[fc])
        fdate = {d: (cache[fc][d][1] / cache[fc][d][0] - 1.0) for d in fs if cache[fc][d][0]}
        fdays = sorted(fdate)
        for dc in dcs:
            if dc not in dom or not dom[dc]:
                continue
            ser = dom[dc]
            dds = sorted(ser)
            obs = []
            for i in range(1, len(dds)):
                d = dds[i]
                # ⭐ 找【最近的外盘日】< d（⚠ 保守 · 无前视）
                prev_f = [x for x in fdays if x < d]
                if not prev_f:
                    continue
                fr = fdate[prev_f[-1]]
                if abs(fr) > 0.12:
                    continue
                seg = ser[d]["c"] / ser[d]["o"] - 1.0 if ser[d]["o"] else None
                if seg is None or abs(seg) > 0.12:
                    continue
                obs.append((d, fr, seg))
            if len(obs) < 200:
                continue
            # ⭐ 顺向（外盘涨 ⇒ 国内跟涨）
            ys = [(1.0 if fr > 0 else -1.0) * seg for _, fr, seg in obs]
            mu, t, n = st(ys)
            win = sum(1 for y in ys if y > 0) / len(ys)
            flag = "⭐⭐" if t > 2.5 else ("⚠" if t > 1.5 else "—")
            print("     %-6s %-6s %8d %+11.4f%% %+8.2f %9.1f%% %s"
                  % (fc, dc, n, mu * 100, t, win * 100, flag))
            allpairs.append((fc, dc, n, mu, t))
    print()
    print("  ── ⭐⭐⭐ 汇总 ──")
    sig = [p for p in allpairs if abs(p[4]) > 2.5]
    print("     ⭐ 配对总数 %d · ⭐ **|t|>2.5 的 %d 个**" % (len(allpairs), len(sig)))
    if sig:
        for fc, dc, n, mu, t in sorted(sig, key=lambda x: -abs(x[4]))[:8]:
            print("        ⭐ %s→%s：n=%d 净 %+.4f%% t=%+.2f" % (fc, dc, n, mu * 100, t))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **品种映射是我自定的**（⚠ 未做严格产业链校验）")
    print("     ② ⚠ **外盘'最近日'可能滞后 1 日**（⚠ 时区/假日未精算）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
