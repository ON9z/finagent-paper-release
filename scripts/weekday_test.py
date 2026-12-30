# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 星期效应（⚠️ 从未测过 · 而【我能选择哪天做】）。

## ⚠️ 为什么（⚠️ 未测的可选项）
```
⚠️ 我的层3 在【所有日子】都做（⚠️ 只要 |CL| ≥ 1%）
⇒ ⚠️ 但【我可以选择星期几做】⇒ ⚠️ **若某些天明显更差 ⇒ ⭐ 该剔除** ✓
```
## ⚠️ 本器测
| # | 内容 |
|---|---|
| **1** | ⭐ **按星期几分组**（⚠️ 一~五）|
| **2** | ⭐ **剔除最差的那天** 后的表现 |
| **3** | ⚠️ **前视警告**（⚠️ 用全样本选 ⇒ 必须 OOS 验证）|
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
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
FRESH = ROOT / "logs" / "fresh_daily_cache.json"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
VJ = ROOT / "logs" / "fuyao_varieties.json"
FR_T = 0.01
LEV = 0.25
WD = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 星期效应（2018+）")
    print("═" * 110)
    fresh = json.loads(FRESH.read_text(encoding="utf-8")) if FRESH.exists() else {}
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
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    PX = {}
    for s in ("lu", "fu"):
        d = {r[0]: (r[1], r[2]) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,))}
        if s in fresh:
            for dd, v in fresh[s].items():
                d[dd] = (v[0], v[3])
        PX[s] = d
    mc.close()

    def cost_of(s, p):
        fee = spec.get(s, (None, 10, 1))[0]
        tick = spec.get(s, (0, 10, 1))[2]
        return (2 * (fee if fee else 1.0) + 2 * (tick / p * 10000)) / 10000.0

    byd = collections.defaultdict(list)
    for s in ("lu", "fu"):
        rows = sorted(PX[s])
        for i in range(1, len(rows)):
            d = rows[i]
            o, c = PX[s][d]
            if not o or not c:
                continue
            cand = [x for x in cds if x < d]
            if not cand:
                continue
            fr = cl[cand[-1]]
            if abs(fr) < FR_T:
                continue
            po, pc = PX[s][rows[i - 1]]
            if pc and abs(o / pc - 1.0) > 0.04:
                continue
            seg = c / o - 1.0
            if abs(seg) > 0.15:
                continue
            byd[d].append((1.0 if fr > 0 else -1.0) * seg - cost_of(s, c))
    days = [d for d in sorted(byd) if d[:4] >= "2018"]
    print("  ⭐ 2018+ 信号日 = %d" % len(days))
    print()
    # ⭐ 按星期
    print("  ── ⭐ 按星期（⚠ 0.25x）──")
    print("     %-8s %8s %14s %9s %12s %10s"
          % ("星期", "日数", "日均", "t", "年化", "胜率"))
    print("     " + "-" * 68)
    byw = collections.defaultdict(list)
    for d in days:
        w = dt.date.fromisoformat(d).weekday()
        byw[w].append(sum(byd[d]) / len(byd[d]))
    for w in sorted(byw):
        xs = byw[w]
        m, t, n = tstat(xs)
        win = sum(1 for x in xs if x > 0) / n
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ %-6s %8d %+13.5f%% %+8.2f %+11.1f%% %9.1f%% %s"
              % (WD[w], n, m * LEV * 100, t, m * LEV * 244 * 100, win * 100, vd))
    print()
    # ⭐ 剔除最差
    print("  ── ⭐⭐ 剔除最差星期后的表现（⚠️ 有前视 ⇒ 仅参考）──")
    base = tstat([sum(byd[d]) / len(byd[d]) for d in days])
    print("     ⭐ 基准（全部）：日均 %+.5f%% · t=**%+.2f** · 年化 %+.1f%%"
          % (base[0] * LEV * 100, base[1], base[0] * LEV * 244 * 100))
    ws = sorted(byw, key=lambda w: tstat(byw[w])[0])
    for drop in ws[:2]:
        xs = [x for d in days if dt.date.fromisoformat(d).weekday() != drop
              for x in [sum(byd[d]) / len(byd[d])]]
        m, t, n = tstat(xs)
        print("     ⭐ 剔 %-4s ⇒ 日均 %+.5f%% · t=**%+.2f** · 年化 %+.1f%%（⚠️ 丢掉 %d 天）"
              % (WD[drop], m * LEV * 100, t, m * LEV * 244 * 100,
                 len(days) - n))
    print()
    # ⭐ OOS 验证（⚠️ 用前半选，后半测）
    print("  ── ⭐⭐ 前视检验（⚠ 用 2018~2021 选 ⇒ 2022+ 验证）──")
    tr = [d for d in days if d[:4] <= "2021"]
    te = [d for d in days if d[:4] >= "2022"]
    trw = collections.defaultdict(list)
    for d in tr:
        trw[dt.date.fromisoformat(d).weekday()].append(sum(byd[d]) / len(byd[d]))
    worst = min(trw, key=lambda w: tstat(trw[w])[0])
    print("     ⭐ 2018~2021 的最差星期 = **%s**（⚠️ t=%+.2f）"
          % (WD[worst], tstat(trw[worst])[1]))
    for lab, sel in (("⭐ 全部（2022+）", te),
                     ("⭐ 剔 %s（2022+）" % WD[worst],
                      [d for d in te if dt.date.fromisoformat(d).weekday() != worst])):
        xs = [sum(byd[d]) / len(byd[d]) for d in sel]
        m, t, n = tstat(xs)
        print("     ⭐ %-18s n=%-5d 日均 %+.5f%% · t=**%+.2f** · 年化 %+.1f%%"
              % (lab, n, m * LEV * 100, t, m * LEV * 244 * 100))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【OOS 验证也显示剔除有改善】⇒ ⭐ **采纳**")
    print("     ⛔ 若【只有全样本显示改善】⇒ ⛔ **是过拟合 ⇒ 不采纳**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **星期效应可能是【节气/结算】的代理**")
    print("     ② ⚠ **样本 2018+ 只 8 年** ⇒ ⚠️ 每年 52 周 ⇒ ⚠️ 每组约 170 天")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
