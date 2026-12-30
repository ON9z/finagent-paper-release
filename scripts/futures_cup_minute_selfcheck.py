# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 自查：⭐ 刚才的分钟线测试【漏了什么】（⚠ 用户要求）。

## ⚠ 我立刻想到的【严重遗漏】
| # | 遗漏 | ⚠️ 为什么致命 |
|---|---|---|
| **1** | ⭐ **未剔换月** | ⭐ `futures_minute` 是 **`KQ.m@`（主连未复权）** ⇒ ⚠️ **换月日价格跳空** ⇒ ⭐ **"夜盘首根→尾根"会包含【跨合约的假收益】** |
| **2** | ⚠️ **"夜盘首根"的定义** | ⚠️ 我取的是 `21:00~23:59` 的第一根 ⇒ ⚠️ 但【不同品种夜盘收盘时间不同】|
| **3** | ⚠️ **成交价假设** | ⚠️ 我用【首根 open】⇒ ⚠️ 实际要【开盘瞬间下单】|
| **4** | ⚠️ **成本** | ⚠️ 我用了 2 bps ⇒ ⚠️ 但 09:00 段的成本可能更高 |
| **5** | ⚠️ **样本重叠** | ⚠️ 同一天多品种 ⇒ ⚠️ 未按天聚类 |
| **6** | ⚠️ **分钟库与日线库的品种名不一致** | ⚠️ 日线用 `rb`，分钟库用 `rb` ⇒ ✅ 一致；⚠️ 但分钟库有 88 个 symbol |
| **7** | ⚠️ **时间戳的夜盘归属** | ⚠️ 我按"21:00 ⇒ 次日交易日"归 ⇒ ⚠️ 但【凌晨 00:00~02:30 归当日】⇒ ⚠️ 需验证 |

## ⚠ 本器做
⭐ **① 用【日线库】的 OI 判据，剔掉分钟线里的换月日** ⇒ ⭐ **重测**
⭐ **② 按【天】聚类**（⚠ 处理多品种重叠）
⭐ **③ 分别算【夜盘段】与【日盘段】的换月率**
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
MDB = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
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
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    # ⭐ 日线的 OI（⚠ 判换月）+ close（⚠ 判价格跳）
    oi, dcl = {}, {}
    for v in FVARS:
        oi[v] = dict(conn.execute(
            "SELECT trade_date, close_oi FROM futures_daily WHERE symbol=?", (v,)))
        dcl[v] = dict(conn.execute(
            "SELECT trade_date, close FROM futures_daily WHERE symbol=?", (v,)))
    conn.close()
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)
    mconn = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    print("⭐⭐⭐⭐⭐ 自查：分钟线测试漏了什么")
    print("═" * 104)
    # ⭐ 建每品种的"交易日 → 夜盘首根/尾根/日盘首根"
    rows_all = {}
    for v in FVARS:
        rows = list(mconn.execute(
            "SELECT ts, open, close FROM futures_minute WHERE symbol=? "
            "AND ts >= '2016-01-01' ORDER BY ts", (v,)))
        if len(rows) < 5000:
            continue
        rows_all[v] = rows
    print("  ⭐ 有分钟数据的品种 = **%d**" % len(rows_all))
    print()

    def build(v):
        byday = collections.defaultdict(dict)
        for ts, o, c in rows_all[v]:
            d, t = ts[:10], ts[11:19]
            hh = int(t[:2])
            if hh >= 21:
                td = (dt.date.fromisoformat(d) + dt.timedelta(days=1)).isoformat()
                if "night_first_open" not in byday[td]:
                    byday[td]["night_first_open"] = o
                byday[td]["night_last_close"] = c
            elif hh < 3:
                byday[d].setdefault("night_last_close", c)
            else:
                byday[d].setdefault("day_first_open", o)
                byday[d]["day_last_close"] = c
        return byday

    # ══ ① 换月率（⚠ 关键）
    print("  ── ① ⭐ 分钟线里的【换月日】占比（⚠ 用日线 OI 判据）──")
    n_roll = n_all = 0
    for v in rows_all:
        bd = build(v)
        for td, dd in bd.items():
            if "night_first_open" not in dd or "day_last_close" not in dd:
                continue
            n_all += 1
            o_prev = oi[v].get((dt.date.fromisoformat(td) - dt.timedelta(days=1)).isoformat())
            o_now = oi[v].get(td)
            if o_prev and o_now and abs(o_now - o_prev) / o_prev > 0.20:
                n_roll += 1
    print("     ⭐ 全部交易日 = %d · ⭐ **疑似换月 = %d（%.1f%%）**"
          % (n_all, n_roll, 100.0 * n_roll / n_all if n_all else 0))
    print()
    # ══ ② 三种过滤下的重测
    print("  ── ② ⭐⭐ 三种过滤下的【夜盘段】与【日盘段】──")
    for tag, rollf in (("⚠️ 不剔换月（我此前的）", lambda v, td: True),
                       ("⭐ 剔 OI 跳 >20%", lambda v, td: not (
                           (oi[v].get((dt.date.fromisoformat(td) - dt.timedelta(days=1)).isoformat()) and
                            oi[v].get(td)) and
                           abs(oi[v][td] - oi[v][(dt.date.fromisoformat(td) - dt.timedelta(days=1)).isoformat()])
                           / oi[v][(dt.date.fromisoformat(td) - dt.timedelta(days=1)).isoformat()] > 0.20)),
                       ("⭐ 剔 OI 跳 >20% 且 |日收益|>4%", None)):
        for segname, kin, kout in (("⭐ 夜盘段（首根→尾根）", "night_first_open", "day_last_close"),
                                   ("⛔ 日盘段（09:00→15:00）", "day_first_open", "day_last_close")):
            obs = []
            for v in rows_all:
                bd = build(v)
                for td, dd in bd.items():
                    if kin not in dd or kout not in dd:
                        continue
                    # ⭐ 时间对齐（⚠ 用日历日 ≤ D−1 的最近 CL）
                    cand = [x for x in cds if x <=
                            (dt.date.fromisoformat(td) - dt.timedelta(days=1)).isoformat()]
                    if not cand:
                        continue
                    fr = cl[cand[-1]]
                    if abs(fr) < 0.01:
                        continue
                    # ⭐ 换月过滤
                    if rollf is not None and not rollf(v, td):
                        continue
                    if rollf is None:
                        prevd = (dt.date.fromisoformat(td) - dt.timedelta(days=1)).isoformat()
                        a1, a2 = dcl[v].get(prevd), dcl[v].get(td)
                        if not (a1 and a2):
                            continue
                        if abs(a2 / a1 - 1.0) > 0.04:
                            continue
                    seg = dd[kout] / dd[kin] - 1.0
                    if abs(seg) > 0.15:
                        continue
                    obs.append((td, v, (1.0 if fr > 0 else -1.0) * seg - COST))
            # ⭐ 按天聚类（⚠ 处理重叠）
            byd = collections.defaultdict(list)
            for td, v, y in obs:
                byd[td].append(y)
            daymeans = [sum(x) / len(x) for x in byd.values()]
            mu, t, n = st([x[2] for x in obs])
            md, td_, nd = st(daymeans)
            vd = "⭐⭐" if abs(td_) > 2.5 else ("⚠" if abs(td_) > 1.8 else "⛔")
            print("     %-22s %-24s n=%-6d 净 %+.4f%% t=%+.2f | ⭐按天聚类 t=**%+.2f** %s"
                  % (tag, segname, n, mu * 100, t, td_, vd))
    print()
    print("  ── ⭐⭐⭐ 判据 ──")
    print("     ⭐ 若【剔换月后夜盘段仍显著】⇒ ⭐ 我此前的结论成立")
    print("     ⛔ 若【塌了】⇒ ⛔ **分钟线结论作废**（⚠ 因为换月假跳空）")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **分钟库是 KQ.m@ 主连（未复权）** ⇒ ⚠️ 换月必然污染")
    print("     ② ⚠ **OI 判据用日线库**（⚠ 两者品种名一致）")
    print("     ③ ⛔ 本器不下单")
    mconn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
