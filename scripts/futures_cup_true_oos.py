# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 用【刚回补的新数据】做真·样本外验证（⚠ 从未见过的 15 天）。

## 为什么（⚠ 这是真正的"未来数据"）
⭐ 之前的分钟线只到 **2026-09-24** ⇒ ⚠️ 而 09-25~10-09 是**我从未看过的**
⭐ 我刚回补了 sc/fu/bu/TA 到 10-09 ⇒ ⭐ **这 15 天是【真正的样本外】** ✓
⇒ ⭐ **用它验证层 3**（⚠️ 换月已剔 · 按天聚类）✓

## ⚠ 同时也验证【层 1 的 rb】
⚠️ 但 `rb` 还没回补 ⇒ ⭐ 我先补 rb 再测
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
    if n < 3:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1)) if n > 1 else 0.0
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    oi = {}
    for v in FVARS:
        oi[v] = dict(conn.execute(
            "SELECT trade_date, close_oi FROM futures_daily WHERE symbol=?", (v,)))
    conn.close()
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    print("⭐⭐⭐⭐⭐ 真·样本外验证：刚回补的 15 天")
    print("═" * 104)
    # ⭐ 各品种的最新覆盖（⚠ 看哪些已回补）
    cover = {r[0]: r[1] for r in mc.execute(
        "SELECT symbol, MAX(ts) FROM futures_minute GROUP BY symbol")}
    have = [v for v in FVARS if cover.get(v, "")[:10] >= "2026-10-08"]
    print("  ⭐ 已回补到 ≥10-08 的品种（%d）：%s" % (len(have), " ".join(have)))
    print()
    if not have:
        mc.close()
        print("  ⛔ 无可用品种 ⇒ 先跑回补")
        return 2
    # ⭐ 只取【样本外】= 2026-09-25 之后
    OOS_START = "2026-09-25"
    rows_out = []
    rows_all = []
    for v in have:
        rows = list(mc.execute(
            "SELECT ts, open, close FROM futures_minute WHERE symbol=? "
            "AND ts >= '2026-08-01' ORDER BY ts", (v,)))
        byday = collections.defaultdict(dict)
        for ts, o, c in rows:
            d, t = ts[:10], ts[11:19]
            hh = int(t[:2])
            if hh >= 21:
                td = (dt.date.fromisoformat(d) + dt.timedelta(days=1)).isoformat()
                byday[td].setdefault("night_first_open", o)
                byday[td]["night_last_close"] = c
            elif hh < 3:
                byday[d].setdefault("night_last_close", c)
            else:
                byday[d].setdefault("day_first_open", o)
                byday[d]["day_last_close"] = c
        for td, dd in byday.items():
            if "night_first_open" not in dd or "day_last_close" not in dd:
                continue
            # ⭐ 外盘（⚠ 用日历日 ≤ D−1 的最近 CL）
            cand = [x for x in cds if x <=
                    (dt.date.fromisoformat(td) - dt.timedelta(days=1)).isoformat()]
            if not cand:
                continue
            fr = cl[cand[-1]]
            if abs(fr) < 0.01:
                continue
            # ⭐ 剔换月（⚠ OI 跳 >20%）
            prevd = (dt.date.fromisoformat(td) - dt.timedelta(days=1)).isoformat()
            a1, a2 = oi[v].get(prevd), oi[v].get(td)
            if a1 and a2 and abs(a2 - a1) / a1 > 0.20:
                continue
            seg = dd["day_last_close"] / dd["night_first_open"] - 1.0
            if abs(seg) > 0.15:
                continue
            rec = (td, v, (1.0 if fr > 0 else -1.0) * seg - COST)
            rows_all.append(rec)
            if td >= OOS_START:
                rows_out.append(rec)
    mc.close()
    print("  ── ① ⭐⭐ 真·样本外（%s 起 · ⚠ 我从未见过的）──" % OOS_START)
    if rows_out:
        byd = collections.defaultdict(list)
        for td, v, y in rows_out:
            byd[td].append(y)
        ys = [x[2] for x in rows_out]
        m, t, n = st(ys)
        dm = [sum(x) / len(x) for x in byd.values()]
        md, td_, nd = st(dm)
        win = sum(1 for x in ys if x > 0) / len(ys)
        print("     ⭐ 逐笔：n=%-4d 净 **%+.4f%%** · t=%+.2f · 胜率 %.1f%%"
              % (n, m * 100, t, win * 100))
        print("     ⭐ 按天聚类：%d 天 · 日均 %+.4f%% · ⭐ **t=%+.2f**" % (nd, md * 100, td_))
        print("     ⭐ 明细：")
        for td in sorted(byd):
            v_ = sum(byd[td]) / len(byd[td])
            print("        %s ⇒ %d 笔 · 净 %+.4f%%" % (td, len(byd[td]), v_ * 100))
    else:
        print("     ⚠ 样本外无数据（⚠️ 可能回补未覆盖 09-25 后）")
    print()
    print("  ── ② ⭐ 对照：同口径的【样本内】（08 月）──")
    ins = [x for x in rows_all if x[0] < OOS_START]
    if ins:
        ys = [x[2] for x in ins]
        m, t, n = st(ys)
        print("     ⭐ n=%d 净 %+.4f%% · t=%+.2f" % (n, m * 100, t))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **只 4 个品种**（⚠️ 其余未回补）")
    print("     ② ⚠ **样本外只 ~10 个交易日** ⇒ ⚠️ t 不可靠")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
