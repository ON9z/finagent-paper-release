# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 核实老提醒里的断言（⚠️ 可能推翻 v13）。

## ⚠️ 老提醒的断言（⚠️ 我从未验证）
```
⚠️ "收益【全部来自夜盘】（21:00→02:30）：净 +0.2054% · t=+24.05 · 胜率 55.5%
⛔ 日盘（09:00→15:00）：净 −0.0257% · t=−4.52（负的！）
⇒ 所以【必须在 21:00 建仓】"
```
## ⚠️ 为什么这要紧
```
⭐ v13 说：⭐ 进场 = (D−1) 21:00 · 出场 = **D 15:00**（⚠️ 含整个日盘）
⚠️ 而老提醒说：⭐ 日盘是**负的** ⇒ ⚠️ 那我【不该持到 15:00】
⇒ ⭐ **若老提醒对 ⇒ v13 是错的** ⇒ ⭐ **必须核实** ✓
```
## ⭐ 检验（⚠️ 用分钟库 · 正确的 session 映射）
| 段 | ⭐ 时刻 |
|---|---|
| **夜盘** | ⭐ `21:00 → 次日 02:30`（⚠️ 但 `fu` 是 23:00 收）|
| **日盘** | ⭐ `09:00 → 15:00` |
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import math
import pathlib
import sqlite3
import sys
import warnings

warnings.filterwarnings("ignore")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
MBAR = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
VJ = ROOT / "logs" / "fuyao_varieties.json"
FR_T = 0.01
LEV = 0.25


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 核实老提醒的断言（夜盘 vs 日盘）")
    print("═" * 110)
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("transaction_fee_rate"),
                        x.get("contract_multiplier") or 10,
                        x.get("tick_size") or 1)
    c = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    cds = sorted(c["CL"])
    for i in range(1, len(cds)):
        p, cc = c["CL"][cds[i - 1]][1], c["CL"][cds[i]][1]
        if p:
            cl[cds[i]] = cc / p - 1.0
    rds = sorted(cl)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    CAL = sorted({r[0] for r in mc.execute(
        "SELECT DISTINCT trade_date FROM futures_daily WHERE symbol='fu'")})
    mc.close()
    mb = sqlite3.connect(f"file:{MBAR}?mode=ro", uri=True)
    rows = list(mb.execute(
        "SELECT ts, open, close FROM futures_minute WHERE symbol='fu' ORDER BY ts"))
    mb.close()
    # ⭐ 按【日历日】索引（⚠️ 不做归日 · 直接按时刻取价）
    bycal = collections.defaultdict(dict)
    for ts, o, cc in rows:
        bycal[ts[:10]][ts[11:16]] = (o, cc)
    print("  ⭐ 分钟库 fu = %d 根（%s ~ %s）" % (len(rows), rows[0][0][:10], rows[-1][0][:10]))
    print()

    def cost_of(p):
        fee = spec.get("fu", (None, 10, 1))[0]
        return (2 * (fee if fee else 1.0) + 1.8) / 10000.0

    # ⭐ 建观测：⭐ 进场 = 交易日 D 的前一【日历日】21:00（⚠️ 实证映射）
    #    ⭐ 老提醒说进场 = (D−1) 21:00 而 D 是交易日 ⇒ ⭐ 用 CAL
    obs = []
    for k in range(1, len(CAL)):
        d = CAL[k]
        pbd = dt.date.fromisoformat(CAL[k - 1])
        # ⭐ 夜盘在【上一交易日】的 21:00
        night_day = CAL[k - 1]
        if night_day not in bycal or d not in bycal:
            continue
        nb, db = bycal[night_day], bycal[d]
        if "21:00" not in nb:
            continue
        # ⭐ 找夜盘收（⚠️ fu 到 23:00）
        nclose = None
        for t in ("22:59", "22:58", "23:00", "22:57"):
            if t in nb:
                nclose = nb[t][1]
                break
        cand = [x for x in rds if x < d]
        if not cand:
            continue
        fr = cl[cand[-1]]
        if abs(fr) < FR_T:
            continue
        pin = nb["21:00"][0]
        dopen = db.get("09:00", (None,))[0]
        dclose = db.get("14:59", (None, None))[1]
        if not (pin and nclose and dclose):
            continue
        sg = 1.0 if fr > 0 else -1.0
        c = cost_of(nclose)
        obs.append(dict(d=d, sg=sg,
                        night=sg * (nclose / pin - 1.0) - 2 * c,
                        day=(sg * (dclose / dopen - 1.0) - 2 * c) if dopen else None,
                        full=sg * (dclose / pin - 1.0) - 2 * c,
                        gap=(sg * (dopen / nclose - 1.0)) if dopen else None))
    sub = [x for x in obs if x["d"][:4] >= "2018"]
    print("  ⭐ 2018+ 观测 = %d" % len(sub))
    print()
    # ══ 三段对照
    print("  ── ⭐⭐ 三段拆解（⚠ 老提醒的断言在这里）──")
    print("     %-30s %8s %14s %9s %12s %10s"
          % ("段", "笔数", "每笔", "t", "年化(0.25x)", "胜率"))
    print("     " + "-" * 92)
    for lab, key in (("⭐ 夜盘 21:00 → 22:59（fu 收盘）", "night"),
                     ("⭐ 日盘 09:00 → 14:59", "day"),
                     ("⭐ 全程 21:00 → 次日 14:59（v13）", "full"),
                     ("⚠️ 跳空 22:59 → 次日 09:00", "gap")):
        xs = [x[key] for x in sub if x.get(key) is not None]
        if len(xs) < 50:
            print("     ⚠️ %-28s 样本不足（%d）" % (lab, len(xs)))
            continue
        m, t, n = tstat(xs)
        win = sum(1 for v in xs if v > 0) / n
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ %-28s %8d %+13.4f%% %+8.2f %+11.1f%% %9.1f%% %s"
              % (lab, n, m * 100, t, m * LEV * 244 * 100, win * 100, vd))
    print()
    # ══ 逐年（⚠️ 看夜盘是否稳定为正）
    print("  ── ⭐ 逐年：夜盘 vs 日盘 ──")
    print("     %-6s %14s %9s %14s %9s" % ("年", "夜盘每笔", "t", "日盘每笔", "t"))
    print("     " + "-" * 62)
    for y in range(2018, 2027):
        a = [x["night"] for x in sub if x["d"][:4] == str(y)]
        b = [x["day"] for x in sub if x["d"][:4] == str(y) and x["day"] is not None]
        if len(a) < 20:
            continue
        ma, ta, _ = tstat(a)
        mb2, tb, _ = tstat(b)
        print("     ⭐ %-4d %+13.4f%% %+8.2f %+13.4f%% %+8.2f"
              % (y, ma * 100, ta, mb2 * 100, tb))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【夜盘为正而日盘为负】⇒ ⚠️ **老提醒对 ⇒ v13 的出场时刻该改**")
    print("     ⛔ 若【日盘也为正】⇒ ⭐ **v13 不用改**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **`fu` 夜盘到 23:00**（⛔ 不是 02:30 ⇒ 与老提醒的品种不同）")
    print("     ② ⚠ **夜盘只 2 小时**（⚠️ 而 `sc`/`au` 到 02:30）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
