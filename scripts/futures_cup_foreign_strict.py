# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 严格版跨市场：⭐ 排查前视偏差（⚠ 68.5% 胜率太可疑）。

## 为什么（⚠ 我的警觉）
⭐ 上一版结果：⭐ **18 个配对里 14 个 |t|>2.5**，⭐ **`CL→sc` 胜率 68.5%** ⇒
⛔ **这【太好】了** ⇒ ⚠️ **极可能有【前视偏差】** ✓

## ⚠ 可能的偏差来源
| # | 偏差 | 说明 |
|---|---|---|
| **1** | ⚠ **时区** | 美盘 `d` 日收盘 = 北京 `d+1` 凌晨 ⇒ ⚠ 我在 `d` 就用了 ⇒ **未卜先知** |
| **2** | ⚠ **"最近外盘日"** | ⚠ 我用 `x < d` ⇒ 但 `d` 与 `x` **同一天**时也算"已知" |
| **3** | ⚠ **`sc` 与 `CL` 高度同源** | ⚠ 上期所原油直接跟 WTI ⇒ ⚠ **相关性是【同期】而非预测** |

## ⚠ 严格检验设计
```
⭐ 时区模型：⭐ 美盘 F 日（美东）收盘 ⇒ 北京时间 F+1 凌晨 ⇒
   ⭐ 所以它【先于】国内 (F+1) 日的夜盘（21:00）⇒
   ⭐ 严格映射：⭐ 用 F 的外盘 ⇒ 预测【国内 F+1 日】的（21:00→15:00）段 ✓
⚠ 而国内数据里的 `d` 日【夜盘在 d−1 的 21:00】⇒ ⚠ 所以 d 日段 = (d−1 21:00 → d 15:00)
   ⇒ ⭐ 那么"先于"它的外盘是【d−1】的 ⇒ ⭐ 我要用 F = d−1 ✓
```
⭐ **并测【对照组】**：⭐ 用 `F = d`（⚠ 当天）⇒ ⚠️ 若它显著更强 ⇒ ⭐ **证实前视** ✓
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import math
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
MAP = {
    "CL": ["sc", "fu", "bu", "TA", "MA", "pp", "l", "eg"],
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
    a = ap.parse_args()
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    dom = {}
    for c in sorted({v for vs in MAP.values() for v in vs}):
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
    print("⭐⭐⭐⭐⭐ 严格版跨市场（⭐ 排查前视偏差）")
    print("═" * 104)
    print("  ⭐ 三种时区假设（⚠ 关键）")
    print("     A：⭐ 严格（用 F = 国内日的【前一交易日】）—— ⭐ 真实可得")
    print("     B：⚠ 同日（用 F = 国内日【同日】）—— ⚠️ 若更强 ⇒ 前视")
    print("     C：⚠ 滞后 2 日（用 F = 前【两】交易日）—— ⚠️ 更保守")
    print()
    print("  %-6s %-6s %10s %12s %8s | %10s %12s %8s | %10s %8s"
          % ("外盘", "国内", "A 数量", "A 净收益", "A t", "B 净收益", "B t", "C t", "", ""))
    print("  " + "-" * 96)
    for fc, dcs in MAP.items():
        if fc not in cache:
            continue
        fdate = {d: (cache[fc][d][1] / cache[fc][d][0] - 1.0)
                 for d in cache[fc] if cache[fc][d][0]}
        fdays = sorted(fdate)
        fidx = {d: i for i, d in enumerate(fdays)}
        for dc in dcs:
            if dc not in dom or not dom[dc]:
                continue
            ser = dom[dc]
            dds = sorted(ser)
            res = {}
            for tag, lag in (("A", 1), ("B", 0), ("C", 2)):
                ys = []
                for i in range(1, len(dds)):
                    d = dds[i]
                    # ⭐ 找 d 之前（或含 d）第 lag 个外盘日（⚠ 越界则跳过）
                    prev_f = [x for x in fdays if x < d]
                    if tag == "B":
                        # ⚠ 同日：F = d 当天（若存在），否则跳过
                        F = d if d in fdate else None
                    else:
                        F = prev_f[-lag] if len(prev_f) >= lag else None
                    if F is None:
                        continue
                    fr = fdate[F]
                    if abs(fr) > 0.12:
                        continue
                    seg = ser[d]["c"] / ser[d]["o"] - 1.0 if ser[d]["o"] else None
                    if seg is None or abs(seg) > 0.12:
                        continue
                    ys.append((1.0 if fr > 0 else -1.0) * seg)
                res[tag] = st(ys)
            a1, b1, c1 = res["A"], res["B"], res["C"]
            if a1[2] < 100:
                continue
            mk = "⭐⭐" if abs(a1[1]) > 2.5 else ("⚠" if abs(a1[1]) > 1.5 else "  ")
            print("  %-6s %-6s %10d %+11.4f%% %+7.2f | %+9.4f%% %+7.2f | %+9.2f %s"
                  % (fc, dc, a1[2], a1[0] * 100, a1[1], b1[0] * 100, b1[1], c1[1], mk))
    print()
    print("  ── ⭐⭐⭐ 判据 ──")
    print("     ⭐ 若 **A 显著且 B 不比 A 强很多** ⇒ ⭐ **真实（可交易）**")
    print("     ⛔ 若 **B 远强于 A** ⇒ ⚠️ **存在前视 ⇒ 上一版结论作废**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **外盘'前一交易日'不等于'前一自然日'** ⇒ ⚠ 仍可能差 1 日")
    print("     ② ⚠ **未考虑外盘与国内的假日差**")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
