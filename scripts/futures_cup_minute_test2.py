# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 用 1 分钟线精确检验层 3 的【可执行性】（⚠ 修正版）。

## ⚠ 上一版的 bug（⚠ 已查清）
⭐ 时间戳格式 = `YYYY-MM-DD HH:MM:SS`（✅ 对）⇒ ⚠️ **但"21:00"落在【前一自然日】**
```
⭐ 实测 au 2026-09-24 的时段：00~02 点（夜盘续）· 09~11 点 · 13~14 点
⇒ ⛔ **该日【没有 21:00】** ⇒ ⚠️ 因为 21:00 属【2026-09-23】那一天的记录
⇒ ⭐ 所以"交易日 D 的夜盘起点" = **`(D−1) 21:00:00`**（⚠️ 与我的意图一致）
   ⇒ ⚠️ 但我的代码用了 `D−1` 拼接 `21:00` ⇒ ⭐ **应该能找到** ⇒ ⚠️ 那为何 0 条？
   ⇒ ⭐ 因为【很多品种 21:00 那一根不存在】或 **`21:00:00` 的实际首根是 `21:01:00`**
```
## ⚠ 修正做法
⭐ **不猜时间戳** ⇒ ⭐ **每个交易日的夜盘首根 = 该日 21:00~23:59 的第一根**（⚠️ 跨两个自然日）✓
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
MDB = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
COST = 0.00020
FVARS = ["sc", "fu", "bu", "TA", "p", "y", "OI", "ni", "cu", "ru", "ag",
         "b", "zn", "CF", "al", "m", "rb", "hc", "au", "i", "c", "v", "l", "pp"]


def st(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, 0)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2016-01-01")
    a = ap.parse_args()
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)
    conn = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    print("⭐⭐⭐⭐⭐ 用 1 分钟线精确检验层 3 的可执行性（⚠ 修正版）")
    print("═" * 104)
    # ⭐ 版本定义：⭐ (进场规则, 出场规则)
    #    进场/出场都用【某个"时段锚"】⇒ 取该锚的 open/close
    vers = {
        "A 夜盘首根 → 当日尾根": ("night_first_open", "day_last_close"),
        "B 09:00 → 14:59": ("0900_open", "day_last_close"),
        "C 09:01 → 14:59": ("0901_open", "day_last_close"),
        "D 10:00 → 14:59": ("1000_open", "day_last_close"),
    }
    results = {k: [] for k in vers}
    for v in FVARS:
        rows = list(conn.execute(
            "SELECT ts, open, close FROM futures_minute WHERE symbol=? "
            "AND ts >= ? ORDER BY ts", (v, a.start)))
        if len(rows) < 5000:
            continue
        # ⭐ 按【交易日】分组：⭐ 夜盘（21:00~23:59 于 D−1）+ 日盘（D）
        #    ⇒ ⭐ 归属交易日 = 21:00 那天的【次日】；而 00:00~02:30 属 21:00 的同一次夜盘
        byday = collections.defaultdict(dict)
        for ts, o, c in rows:
            d, t = ts[:10], ts[11:19]
            hh = int(t[:2])
            if hh >= 21:
                # ⭐ 夜盘 ⇒ 交易日 = 次日
                td = (dt.date.fromisoformat(d) + dt.timedelta(days=1)).isoformat()
                key = "night_first_open"
                if key not in byday[td]:
                    byday[td][key] = o
                byday[td].setdefault("night_first_close", c)
            elif hh < 3:
                td = d          # ⭐ 凌晨属【同一交易日】
                byday[td].setdefault("night_last_close", c)
            else:
                td = d
                if hh == 9 and t[3:5] == "00":
                    byday[td].setdefault("0900_open", o)
                if hh == 9 and t[3:5] == "01":
                    byday[td].setdefault("0901_open", o)
                if hh == 10 and t[3:5] == "00":
                    byday[td].setdefault("1000_open", o)
                byday[td]["day_last_close"] = c
        for td, dd in byday.items():
            cand = [x for x in cds if x <= (dt.date.fromisoformat(td) - dt.timedelta(days=1)).isoformat()]
            if not cand:
                continue
            fr = cl[cand[-1]]
            if abs(fr) < 0.01:
                continue
            side = 1.0 if fr > 0 else -1.0
            for ver, (kin, kout) in vers.items():
                if kin not in dd or kout not in dd:
                    continue
                pin, pout = dd[kin], dd[kout]
                if not pin or not pout:
                    continue
                seg = pout / pin - 1.0
                if abs(seg) > 0.15:
                    continue
                results[ver].append((td, v, side * seg - COST))
    print("  ⭐ 四个版本（⚠ 真实分钟价）")
    print("     %-24s %8s %12s %9s %10s" % ("版本", "n", "净收益", "t", "胜率"))
    print("     " + "-" * 68)
    for ver in vers:
        ys = [x[2] for x in results[ver]]
        mu, t, n = st(ys)
        win = sum(1 for y in ys if y > 0) / len(ys) if ys else 0
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     %-24s %8d %+11.4f%% %+8.2f %9.1f%% %s" % (ver, n, mu * 100, t, win * 100, vd))
    print()
    # ⭐ 分段（⚠ 对可执行版本）
    for ver in ("B 09:00 → 14:59", "A 夜盘首根 → 当日尾根"):
        if not results[ver]:
            continue
        print("  ── ⭐ %s 的分段 ──" % ver)
        for lab, lo, hi in (("2016~2020", "2016", "2020"), ("2021~2023", "2021", "2023"),
                            ("⭐ 2024~2026", "2024", "2026")):
            sub = [x[2] for x in results[ver] if lo <= x[0][:4] <= hi]
            if len(sub) < 30:
                continue
            m2, t2, n2 = st(sub)
            print("         ⭐ %-12s n=%-5d 净 %+.4f%% · t **%+.2f**" % (lab, n2, m2 * 100, t2))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    for ver in ("A 夜盘首根 → 当日尾根", "B 09:00 → 14:59"):
        if results[ver]:
            ys = [x[2] for x in results[ver]]
            mu, t, n = st(ys)
            print("     ⭐ %-24s **%+.4f%% · t=%+.2f**" % (ver, mu * 100, t))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **分钟库到 2026-09-24**（⚠️ 3 天缺口）")
    print("     ② ⚠ **主连未复权** ⇒ ⚠️ 换月日有噪声")
    print("     ③ ⛔ 本器不下单")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
