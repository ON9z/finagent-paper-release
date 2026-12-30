# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ CL 信号时点的【实证裁决】（⚠️ 关键 · 决定今晚做多还是做空）。

## ⛔ 分歧（⚠️ 照实）
```
⭐ 进场 = PB 21:00（⚠️ 属交易日 D）· 出场 = D 15:00
⚠️ 问题：⭐ 信号该用 CL 的哪个收盘？
   ① ⭐ **PB 收盘**（⚠️ 在 PB 02:30 已定 ⇒ 领先进场 18.5 小时）
   ② ⭐ **PB−1 收盘**（⚠️ 领先 42.5 小时 · 更保守）
⇒ ⭐ **本器实证对比（⚠️ 用分钟库交易日聚合）** ✓
```
"""
from __future__ import annotations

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
VJ = ROOT / "logs" / "fuyao_varieties.json"
FR_T = 0.01


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ CL 信号时点实证裁决")
    print("═" * 110)
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("transaction_fee_rate"),
                        x.get("contract_multiplier") or 10,
                        x.get("tick_size") or 1)
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)
    mb = sqlite3.connect(f"file:{MBAR}?mode=ro", uri=True)
    for s in ("fu", "lu"):
        rows = list(mb.execute(
            "SELECT ts, open, close FROM futures_minute WHERE symbol=? ORDER BY ts", (s,)))
        if len(rows) < 100000:
            print("  ⚠️ %s 分钟数只 %d ⇒ 跳过" % (s, len(rows)))
            continue
        # ⭐ 按交易日聚合
        trade = collections.defaultdict(dict)
        for ts, o, c in rows:
            d = dt.date.fromisoformat(ts[:10])
            t = ts[11:16]
            if t >= "21:00":
                td = d + dt.timedelta(days=1)
                while td.weekday() >= 5:
                    td += dt.timedelta(days=1)
            elif t <= "15:00":
                td = d
            else:
                continue
            trade[td.isoformat()][t] = (o, c)
        tds = sorted(trade)
        fee = spec.get(s, (None, 10, 1))[0]
        tick = spec.get(s, (0, 10, 1))[2]
        print()
        print("  ══ ⭐ %s（交易日 %d · %s ~ %s）══" % (s, len(tds), tds[0], tds[-1]))
        print("     %-30s %8s %14s %9s %12s"
              % ("信号口径 → 进出场", "笔数", "每笔", "t", "年化(0.25x)"))
        print("     " + "-" * 78)
        for lab, sigoff in (("⭐ 信号 = PB 收盘", 0), ("⭐ 信号 = PB−1 收盘", 1),
                            ("⚠️ 信号 = PB−2 收盘", 2)):
            obs = []
            for td in tds:
                b = trade[td]
                if "21:00" not in b or "14:59" not in b:
                    continue
                # ⭐ PB = 交易日 D 的前一个交易日（⚠️ 近似：用日历日回退）
                d0 = dt.date.fromisoformat(td)
                pbd = d0 - dt.timedelta(days=1)
                while pbd.weekday() >= 5:
                    pbd -= dt.timedelta(days=1)
                for _ in range(sigoff):
                    pbd -= dt.timedelta(days=1)
                    while pbd.weekday() >= 5:
                        pbd -= dt.timedelta(days=1)
                cand = [x for x in cds if x <= pbd.isoformat()]
                if not cand:
                    continue
                fr = cl[cand[-1]]
                if abs(fr) < FR_T:
                    continue
                pin = b["21:00"][0]
                pout = b["14:59"][1]
                if not pin or not pout:
                    continue
                cst = (2 * (fee if fee else 1.0) + 2 * (tick / pin * 10000)) / 10000.0
                obs.append((1.0 if fr > 0 else -1.0) * (pout / pin - 1.0) - cst)
            if len(obs) < 100:
                print("     ⚠️ %-30s 样本不足（%d）" % (lab, len(obs)))
                continue
            m, t, n = tstat(obs)
            vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
            print("     ⭐ %-30s %8d %+13.4f%% %+8.2f %+11.1f%% %s"
                  % (lab, n, m * 100, t, m * 0.25 * 244 * 100, vd))
    mb.close()
    print()
    print("  ── ⭐⭐⭐ 裁决 ──")
    print("     ⭐ 取 t 最高的口径 ⇒ ⭐ **这才是正确的信号时点**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **PB 用日历日回退推**（⚠️ 未用真实交易日历）")
    print("     ② ⚠ **`lu` 分钟只到 09-24** ⇒ ⚠️ 结论主要来自 `fu`")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
