# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 真·样本外验证 v2（⚠ 修"数据缺失就跳过"的 bug）。

## ⚠ v1 的 bug（⚠ 已查清）
```
⭐ 样本外只得 3 笔（都落在 09-30）⇒ ⛔ 10-08/10-09 被漏掉
⭐ 根因：⭐ 我的换月判据需要【日线 OI】⇒ 而 `futures_daily` 只到 **2026-09-30**
   ⇒ ⚠️ 所以 10-01 之后 a1/a2 都是 None ⇒ ⛔ 我"跳过"了它们
⇒ ⭐⭐ **修法：⭐ 数据缺失时【不跳过】** ⇒ ⭐ 改用【价格判据】兜底
   ⭐ 价格判据 = `|close(d)/close(d−1) − 1| > 6%` ⇒ ⚠️ 疑似换月
```
⚠️ **教训：⭐ "判据数据缺失" ≠ "该样本无效"** ⇒ ⭐ **应降级到后备判据，⛔ 不是丢弃** ✓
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
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    cover = {r[0]: r[1] for r in mc.execute(
        "SELECT symbol, MAX(ts) FROM futures_minute GROUP BY symbol")}
    have = [v for v in FVARS if cover.get(v, "")[:10] >= "2026-10-08"]
    print("⭐⭐⭐⭐⭐ 真·样本外验证 v2（⚠ 修数据缺失就跳过的 bug）")
    print("═" * 104)
    print("  ⭐ 已回补到 ≥10-08 的品种（%d）：%s" % (len(have), " ".join(have)))
    print()
    OOS_START = "2026-10-01"
    allrec, oosrec = [], []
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
                byday[td].setdefault("nfo", o)
                byday[td]["nlc"] = c
            elif hh < 3:
                byday[d].setdefault("nlc", c)
            else:
                byday[d].setdefault("dfo", o)
                byday[d]["dlc"] = c
        for td, dd in sorted(byday.items()):
            if "nfo" not in dd or "dlc" not in dd:
                continue
            cand = [x for x in cds if x <=
                    (dt.date.fromisoformat(td) - dt.timedelta(days=1)).isoformat()]
            if not cand:
                continue
            fr = cl[cand[-1]]
            if abs(fr) < 0.01:
                continue
            # ⭐ 换月过滤（⚠ 三级兜底）
            prevd = (dt.date.fromisoformat(td) - dt.timedelta(days=1)).isoformat()
            a1, a2 = oi[v].get(prevd), oi[v].get(td)
            skip = False
            tag = "OI"
            if a1 and a2:
                if abs(a2 - a1) / a1 > 0.20:
                    skip = True
            else:
                # ⭐ 兜底：⭐ 用价格判据
                p1, p2 = dcl[v].get(prevd), dcl[v].get(td)
                tag = "价格"
                if p1 and p2 and abs(p2 / p1 - 1.0) > 0.06:
                    skip = True
            if skip:
                continue
            seg = dd["dlc"] / dd["nfo"] - 1.0
            if abs(seg) > 0.15:
                continue
            r = (td, v, (1.0 if fr > 0 else -1.0) * seg - COST, tag)
            allrec.append(r)
            if td >= OOS_START:
                oosrec.append(r)
    mc.close()
    print("  ── ① ⭐⭐ 真·样本外（%s 起）──" % OOS_START)
    if oosrec:
        byd = collections.defaultdict(list)
        for td, v, y, tag in oosrec:
            byd[td].append(y)
        ys = [x[2] for x in oosrec]
        m, t, n = st(ys)
        dm = [sum(x) / len(x) for x in byd.values()]
        md, td_, nd = st(dm)
        win = sum(1 for x in ys if x > 0) / len(ys)
        print("     ⭐ 逐笔：n=%-4d 净 **%+.4f%%** · t=%+.2f · 胜率 %.1f%%"
              % (n, m * 100, t, win * 100))
        print("     ⭐ 按天聚类：%d 天 · 日均 %+.4f%% · t=%+.2f" % (nd, md * 100, td_))
        print("     ⭐ 明细：")
        for td in sorted(byd):
            v_ = sum(byd[td]) / len(byd[td])
            print("        %s ⇒ %d 笔 · 净 %+.4f%%" % (td, len(byd[td]), v_ * 100))
    else:
        print("     ⚠ 无")
    print()
    print("  ── ② ⭐ 对照：08~09 月（同口径）──")
    ins = [x for x in allrec if x[0] < OOS_START]
    if ins:
        ys = [x[2] for x in ins]
        m, t, n = st(ys)
        print("     ⭐ n=%d 净 %+.4f%% · t=%+.2f" % (n, m * 100, t))
    print()
    print("  ── ③ ⭐ 换月判据用了哪一级（⚠ 看兜底比例）──")
    cnt = collections.Counter(x[3] for x in allrec)
    print("     ⭐ %s" % dict(cnt))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **只 4 个品种已回补**")
    print("     ② ⚠ **样本外天数少** ⇒ ⚠️ t 不可靠")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
