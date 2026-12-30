# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 层3 的【真实成本】核算（⚠️ 自审发现的缺口）。

## ⛔ 自审发现的问题（⚠️ 照实）
| # | 问题 |
|---|---|
| **1** | ⛔ **效应/成本比 = 4.8**（⚠️ 我自己的判据需 > 10）⇒ ⚠️ **经济显著性不足** |
| **2** | ⛔ **回测用【开盘价】，实盘用【对手价】** ⇒ ⚠️ **半价差没算** |
| **3** | ⚠️ **只用过 rb 的实测成本**（⚠️ 其他是假设）|
## ⚠️ 本器做
| # | 内容 |
|---|---|
| **1** | ⭐ **用分钟库测【真实半价差】**（⚠️ 买卖价差 = 从 1 分钟 OHLC 估）|
| **2** | ⭐ **用官方 fee_rate（⚠️ 单位=万分之一）算逐品种成本** |
| **3** | ⭐ **只用【低费品种】重算层3**（⚠️ 看能否过 10:1）|
"""
from __future__ import annotations

import collections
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
MBAR = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
VJ = ROOT / "logs" / "fuyao_varieties.json"
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}
FR_T = 0.01


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 层3 真实成本核算")
    print("═" * 104)
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("margin_rate") or 0.09,
                        x.get("contract_multiplier") or 10,
                        x.get("transaction_fee_rate"),
                        x.get("tick_size") or 1)
    # ══ ① 真实半价差（⚠️ 用分钟 OHLC 估 Roll 价差）
    print("  ── ① ⭐ 真实半价差（⚠ 用分钟库的 Roll 估计）──")
    print("     ⭐ Roll 价差 = 2×√(−Cov(Δp_t, Δp_{t−1}))（⚠ 若 Cov>0 则不可估）")
    try:
        mb = sqlite3.connect(f"file:{MBAR}?mode=ro", uri=True)
        print("     %-6s %10s %12s %12s %10s" % ("品种", "tick", "Roll价差", "半价差(bps)", "样本"))
        print("     " + "-" * 56)
        for s in ("rb", "hc", "fu", "bu", "sp", "ru", "sc", "ag", "cu", "al",
                  "i", "m", "v", "TA", "MA", "FG", "SA", "RM"):
            rows = list(mb.execute(
                "SELECT ts, close FROM futures_minute WHERE symbol=? "
                "AND ts >= '2026-04-01' ORDER BY ts LIMIT 60000", (s,)))
            if len(rows) < 5000:
                continue
            px = [r[1] for r in rows if r[1]]
            d = [px[i] - px[i - 1] for i in range(1, len(px))]
            if len(d) < 1000:
                continue
            mu = sum(d) / len(d)
            cov = sum((d[i] - mu) * (d[i - 1] - mu) for i in range(1, len(d))) / (len(d) - 1)
            tick = spec.get(s, (0, 0, 0, 1))[3]
            if cov >= 0:
                print("     %-6s %10s %12s %12s %10d ⚠️ Cov>0 不可估"
                      % (s, tick, "-", "-", len(d)))
                continue
            spread = 2 * math.sqrt(-cov)
            mid = sum(px) / len(px)
            half_bps = (spread / 2) / mid * 10000 if mid else 0
            print("     %-6s %10s %12.4f %12.3f %10d"
                  % (s, tick, spread, half_bps, len(d)))
        mb.close()
    except Exception as e:
        print("     ⛔ 分钟库失败：%s" % str(e)[:80])
    print()
    print("     ⚠️ **注意**：⭐ 我做的是主连分钟收盘 ⇒ ⚠️ Roll 估的价差含【跳空噪声】")
    print("        ⇒ ⭐ **偏大**（⚠️ 所以是保守估计）")
    print()
    # ══ ② 逐品种真实成本
    print("  ── ② ⭐ 逐品种【往返成本】（⚠ = 手续费 + 半价差 ×2）──")
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    print("     %-6s %8s %12s %12s %12s %s"
          % ("品种", "fee_rate", "手续费(bps)", "半价差×2", "总往返(bps)", "判定"))
    print("     " + "-" * 72)
    rows = []
    for s in sorted(spec):
        if s in DEAD:
            continue
        fee = spec[s][2]
        if not fee:
            continue
        r = list(mc.execute(
            "SELECT close FROM futures_daily WHERE symbol=? ORDER BY trade_date DESC LIMIT 1", (s,)))
        if not r or not r[0][0]:
            continue
        # ⚠️ 半价差估（⭐ 用 tick/价 的保守代理 · ⚠️ 因分钟库只 24 品种）
        mult = spec[s][1]
        tick = spec[s][3]
        nt = r[0][0] * mult
        # ⚠️ 用【1 个 tick 的往返】当作价差上界（⭐ 最保守）
        tick_rt = 2 * tick / r[0][0] * 10000 if r[0][0] else 0
        tot = 2 * fee + tick_rt
        rows.append((s, fee, 2 * fee, tick_rt, tot, nt, r[0][0], tick))
    rows.sort(key=lambda x: x[4])
    for s, fee, f2, trt, tot, nt, px_, tick in rows[:14]:
        vd = "⭐⭐" if tot < 8 else ("⚠" if tot < 12 else "⛔")
        print("     %-6s %8s %12.2f %12.2f %12.2f %s"
              % (s, fee, f2, trt, tot, vd))
    mc.close()
    print()
    print("     ⚠️ 上表用【1 tick 往返】作价差上界（⭐ 最保守）⇒ ⭐ 实际应更小")
    print()
    # ══ ③ 用真实成本重算层3
    print("  ── ③ ⭐⭐ 用【三种成本档】重算层3（⚠ 判据：效应/成本 > 10）──")
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    px, vol = {}, {}
    for s in syms:
        px[s] = list(mc.execute(
            "SELECT trade_date, open, high, low, close, volume, close_oi "
            "FROM futures_daily WHERE symbol=? ORDER BY trade_date", (s,)))
        v = [r[5] for r in px[s][-250:] if r[5]]
        vol[s] = sum(v) / len(v) if v else 0.0
    mc.close()
    keep = [s for s in syms if s not in DEAD and vol.get(s, 0) >= 50000]
    #
    def layer3(only_fee=None):
        obs = []
        for s in keep:
            if only_fee is not None and s not in only_fee:
                continue
            rows = [r for r in px[s] if r[1] and r[2] and r[3] and r[4]]
            for i in range(1, len(rows)):
                d, o, h, l, c = rows[i][:5]
                prev = rows[i - 1]
                cand = [x for x in cds if x < d]
                if not cand:
                    continue
                fr = cl[cand[-1]]
                if abs(fr) < FR_T:
                    continue
                if prev[6] and rows[i][6] and abs(rows[i][6] - prev[6]) / prev[6] > 0.20:
                    continue
                if prev[4] and abs(o / prev[4] - 1.0) > 0.04:
                    continue
                rng = h - l
                if rng > 0 and ((o - l) / rng < 0.02 or (h - o) / rng < 0.02):
                    continue
                seg = c / o - 1.0
                if abs(seg) > 0.15:
                    continue
                obs.append((1.0 if fr > 0 else -1.0) * seg)
        return obs
    gross = layer3()
    mg = sum(gross) / len(gross)
    print("     ⭐ 层3 毛收益 = **%+.4f%%**（n=%d）" % (mg * 100, len(gross)))
    print()
    for nm, cost in (("⭐ 只有手续费（1 bps · 最便宜档）", 0.0001),
                     ("⭐ 手续费 + 半价差（2 bps · 我原假设）", 0.0002),
                     ("⭐ 手续费 + 半价差（3 bps · 保守）", 0.0003),
                     ("⚠️ 手续费 + 半价差（5 bps · 很保守）", 0.0005)):
        ratio = mg / cost
        vd = "⭐⭐ **过**" if ratio > 10 else ("⚠ 不过" if ratio < 10 else "?")
        print("     %-36s ⇒ ⭐ **效应/成本 = %5.1f** ⇒ %s" % (nm, ratio, vd))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 层3 毛 **%+.4f%%** ⇒ ⭐ **效应/成本 > 10 要求成本 < %.2f bps**"
          % (mg * 100, mg / 10 * 10000))
    print("     ⭐ 而 rb+半价差往返实测 = **3.64 bps**（⚠️ 我此前实测）")
    print("     ⇒ ⭐ **%s**" % ("✅ 过" if 3.64 < mg / 10 * 10000 else
                            "⛔ **不过（⚠️ 按我自己的判据经济显著性不足）**"))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **Roll 价差在主连上偏大**（⚠️ 含跳空噪声）")
    print("     ② ⚠ **fee_rate 单位已由 rb 实测确证 = 万分之一**")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
