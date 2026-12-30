# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 层3 的【进场时刻敏感性】（⚠️ LLM 指出的真实风险 A2）。

## ⚠️ LLM 的批评（⚠️ 原文要点）
```
⚠️ "21:00 开盘价建仓假设你能在集合竞价/开盘瞬间以该价成交。
    夜盘开盘常有跳空，开盘价往往是瞬时极值。
    检验：把建仓价改为 21:00 后第 1/2/5 分钟 VWAP 或收盘价，重算 +0.2054% 与 t。
    若衰减 >50%，说明收益来自不可成交的开盘瞬时价。"
```
## ⚠️ 我的实测（⚠️ 已确认风险存在）
```
⚠️ 21:00→21:01 平均变动：TA −0.2185% · sc +0.1269% · bu −0.1116%
⇒ ⚠️ **部分品种的开盘 1 分钟变动 > 我全部成本（2bps）** ⇒ ⭐ 必须测推迟的代价
```
## ⚠️ 本器测（⚠️ 用分钟库）
| 版本 | ⭐ 进场 |
|---|---|
| V0 | ⭐ **21:00 开盘价**（⚠️ 我原来的假设）|
| V1 | ⭐ **21:01 开盘价** |
| V2 | ⭐ **21:05 开盘价** |
| V3 | ⭐ **21:00~21:04 的 VWAP**（⭐ 更真实）|
| V4 | ⭐ **21:15 开盘价** |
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
MBAR = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
COST = 0.00020
FR_T = 0.01
VARS = ["sc", "fu", "bu", "TA", "rb", "cu", "ru", "au", "ag", "i", "m", "y",
        "p", "ni", "al", "zn", "hc", "v", "pp", "l", "eg", "OI", "CF", "SR"]


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2024-01-01")
    a = ap.parse_args()
    print("⭐⭐⭐⭐⭐ 层3 进场时刻敏感性（⚠ LLM 指出的 A2）")
    print("═" * 104)
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)
    mb = sqlite3.connect(f"file:{MBAR}?mode=ro", uri=True)
    cov = {r[0]: r[1] for r in mb.execute(
        "SELECT symbol, MAX(ts) FROM futures_minute GROUP BY symbol")}
    print("  ⭐ CL %d 日 · 分钟库 %d 品种" % (len(cds), len(cov)))
    print()
    # ⭐ 为每个品种建【交易日 → 21:00 起各时刻价】
    panels = {}
    for v in VARS:
        if v not in cov:
            continue
        rows = list(mb.execute(
            "SELECT ts, open, close, volume FROM futures_minute WHERE symbol=? "
            "AND ts >= ? ORDER BY ts", (v, a.start)))
        if len(rows) < 2000:
            continue
        byday = collections.defaultdict(dict)
        for ts, o, c, vol in rows:
            d, t = ts[:10], ts[11:19]
            hh = int(t[:2])
            if hh >= 21:
                td = (dt.date.fromisoformat(d) + dt.timedelta(days=1)).isoformat()
                byday[td].setdefault(t, (o, c, vol or 0))
                byday[td]["_last"] = (o, c, vol or 0)
            elif hh < 3:
                byday[d].setdefault(t, (o, c, vol or 0))
                byday[d]["_last"] = (o, c, vol or 0)
            else:
                byday[d].setdefault(t, (o, c, vol or 0))
                byday[d]["_last"] = (o, c, vol or 0)
        panels[v] = byday
    print("  ⭐ 有分钟面板的品种 = %d" % len(panels))
    print()
    # ⭐ 五个进场版本
    vers = [("V0 21:00 开盘", "open", "21:00:00"),
            ("V1 21:01 开盘", "open", "21:01:00"),
            ("V2 21:05 开盘", "open", "21:05:00"),
            ("V3 21:00~21:04 VWAP", "vwap", None),
            ("V4 21:15 开盘", "open", "21:15:00")]
    print("  ── ⭐ 五个进场版本（⚠ 出场固定 = 当日尾根 close）──")
    print("     %-22s %8s %14s %9s %10s" % ("版本", "n", "净收益", "t", "胜率"))
    print("     " + "-" * 68)
    res = {}
    for nm, kind, key in vers:
        obs = []
        for v, bd in panels.items():
            for td, dd in bd.items():
                # ⭐ 外盘（⚠️ 用日历日 ≤ D−1 的最近 CL）
                cand = [x for x in cds
                        if x <= (dt.date.fromisoformat(td) - dt.timedelta(days=1)).isoformat()]
                if not cand:
                    continue
                fr = cl[cand[-1]]
                if abs(fr) < FR_T:
                    continue
                # ⭐ 进场价
                if kind == "open":
                    if key not in dd:
                        continue
                    pin = dd[key][0]
                else:
                    # ⭐ VWAP（⚠️ 用 close 的均值近似 · 权重 = volume）
                    num = den = 0.0
                    ok = False
                    for hh in ("21:00:00", "21:01:00", "21:02:00", "21:03:00", "21:04:00"):
                        if hh in dd:
                            c_ = dd[hh][1]
                            vol_ = dd[hh][2] or 1.0
                            num += c_ * vol_
                            den += vol_
                            ok = True
                    if not ok or not den:
                        continue
                    pin = num / den
                if not pin:
                    continue
                # ⭐ 出场：该交易日尾根 close
                if "_last" not in dd:
                    continue
                pout = dd["_last"][1]
                if not pout:
                    continue
                seg = pout / pin - 1.0
                if abs(seg) > 0.15:
                    continue
                obs.append((td, v, (1.0 if fr > 0 else -1.0) * seg - COST))
        ys = [x[2] for x in obs]
        m, t, n = tstat(ys)
        win = sum(1 for y in ys if y > 0) / n if n else 0
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        res[nm] = (m, t, n)
        print("     %-22s %8d %+13.4f%% %+8.2f %9.1f%% %s" % (nm, n, m * 100, t, win * 100, vd))
    print()
    print("  ── ⭐⭐⭐ 判定（⚠ LLM 的判据：衰减 >50% ⇒ 收益来自不可成交价）──")
    if "V0 21:00 开盘" in res and "V1 21:01 开盘" in res:
        m0, t0, n0 = res["V0 21:00 开盘"]
        m1, t1, n1 = res["V1 21:01 开盘"]
        decay = (1 - m1 / m0) * 100 if m0 else 0
        print("     ⭐ V0 → V1 衰减 = **%.0f%%**（⚠️ 判据 >50%% 则不可用）" % decay)
        if decay > 50:
            print("     ⛔ **衰减 >50% ⇒ ⭐ 收益主要来自不可成交的开盘瞬时价**")
        else:
            print("     ⭐ **衰减 ≤50% ⇒ ⭐ 收益不是开盘瞬时价造成**")
    if "V2 21:05 开盘" in res:
        m2, t2, n2 = res["V2 21:05 开盘"]
        print("     ⭐ V2（21:05）：净 %+.4f%% · t=%+.2f" % (m2 * 100, t2))
    if "V3 21:00~21:04 VWAP" in res:
        m3, t3, n3 = res["V3 21:00~21:04 VWAP"]
        print("     ⭐ V3（VWAP）：净 %+.4f%% · t=%+.2f  ← ⭐ **最可信的版本**" % (m3 * 100, t3))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **分钟库是 KQ.m@ 主连**（⚠️ 换月日有假跳空）")
    print("     ② ⚠ **VWAP 用 close×volume 近似**（⚠️ 非真 VWAP）")
    print("     ③ ⛔ 本器不下单")
    mb.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
