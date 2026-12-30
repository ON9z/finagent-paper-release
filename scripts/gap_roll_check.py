# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 夜盘跳空的【换月假象】检验（⚠️ 关键 · 决定 +114.9% 是否真实）。

## ⛔ 疑点（⚠️ 照实）
```
⭐ 分钟口径：⭐ **PB 21:00 → D 15:00 ⇒ +114.9%/年（t=+20.57）**
⚠️ 而 ⚠️ 只做【夜盘内 21:00→22:59】只 **+18.6%**
⇒ ⭐ 即：⭐ **收益的 84% 来自【隔夜跳空 + 次日日盘】**
⚠️ 而 ⚠️ **主连的【换月】会造成假跳空**
⇒ ⭐ **必须检验**（⚠️ 否则 +114.9% 是伪造的）
```
## ⚠️ 检验
| # | ⭐ 方法 |
|---|---|
| **1** | ⭐ **次日 09:00 开盘 vs 前夜 22:59 收盘 的跳空**（⚠️ 换月会显示异常大跳空）|
| **2** | ⭐ **剔除异常跳空（>3%）后重算** |
| **3** | ⭐ **用【日线库的次日 open】对照**（⚠️ 若两者一致 ⇒ 无假跳空）|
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
    print("⭐⭐⭐⭐⭐ 夜盘跳空的换月假象检验")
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
    cds2 = sorted(cl)
    mb = sqlite3.connect(f"file:{MBAR}?mode=ro", uri=True)
    rows = list(mb.execute(
        "SELECT ts, open, high, low, close FROM futures_minute WHERE symbol='fu' ORDER BY ts"))
    mb.close()
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    DL = {r[0]: (r[1], r[2], r[3], r[4]) for r in mc.execute(
        "SELECT trade_date, open, high, low, close FROM futures_daily WHERE symbol='fu'")}
    mc.close()
    # ⭐ 按交易日聚合
    trade = collections.defaultdict(dict)
    for ts, o, h, l, cc in rows:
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
        trade[td.isoformat()][t] = (o, h, l, cc)
    tds = sorted(trade)
    fee = spec.get("fu", (None, 10, 1))[0]
    cost = (2 * (fee if fee else 1.0) + 1.8) / 10000.0
    # ⭐ 建观测：⭐ 带【跳空】= 次日 09:00 / 前夜 22:59
    obs = []
    for td in tds:
        d0 = dt.date.fromisoformat(td)
        pbd = d0 - dt.timedelta(days=1)
        while pbd.weekday() >= 5:
            pbd -= dt.timedelta(days=1)
        pb = pbd.isoformat()
        if pb not in trade or td not in trade:
            continue
        b1, b2 = trade[pb], trade[td]
        if "21:00" not in b1 or "14:59" not in b2:
            continue
        cand = [x for x in cds2 if x <= pb]
        if not cand:
            continue
        cd = cand[-1]
        fr = cl[cd]
        if abs(fr) < FR_T:
            continue
        pin = b1["21:00"][0]
        pout = b2["14:59"][3]
        if not pin or not pout:
            continue
        # ⭐ 夜盘收（⚠️ 22:59）与次日开（09:00）
        nclose = b1.get("22:59", (None, None, None, None))[3]
        dopen = b2.get("09:00", (None,))[0]
        gap = (dopen / nclose - 1.0) if (nclose and dopen) else None
        # ⭐ 日线库的次日 open 对照
        dlo = DL.get(td, (None,))[0]
        obs.append(dict(td=td, pb=pb, pin=pin, pout=pout, fr=fr,
                        y=(1.0 if fr > 0 else -1.0) * (pout / pin - 1.0) - cost,
                        gap=gap, dopen=dopen, dlo=dlo))
    sub = [x for x in obs if x["td"][:4] >= "2018"]
    print("  ⭐ 2018+ 观测 = %d" % len(sub))
    print()
    # ══ ① 跳空分布
    gaps = [abs(x["gap"]) for x in sub if x["gap"] is not None]
    if gaps:
        gs = sorted(gaps)
        print("  ── ⭐ 隔夜跳空分布（⚠ |次日 09:00 / 前夜 22:59 − 1|）──")
        for q, lab in ((0.5, "中位"), (0.9, "90%"), (0.95, "95%"), (0.99, "99%")):
            print("     ⭐ %-6s **%.3f%%**" % (lab, gs[int(q * len(gs))] * 100))
        print("     ⭐ 最大 **%.3f%%**" % (gs[-1] * 100))
        big = sum(1 for g in gaps if g > 0.03)
        print("     ⚠️ 跳空超过 3%% 的笔数 = %d / %d = %.1f%%"
              % (big, len(gaps), 100.0 * big / len(gaps)))
    print()
    # ══ ② 分钟 09:00 vs 日线 open 对照（⚠️ 换月会不一致）
    print("  ── ⭐⭐ 分钟 09:00 vs 日线 open 的对照（⚠ 检验换月）──")
    mism = [x for x in sub if x["dopen"] and x["dlo"] and abs(x["dopen"] / x["dlo"] - 1.0) > 0.005]
    print("     ⭐ 不一致（>0.5%%）= **%d / %d（%.1f%%）**"
          % (len(mism), len([x for x in sub if x["dopen"] and x["dlo"]]),
             100.0 * len(mism) / max(1, len([x for x in sub if x["dopen"] and x["dlo"]]))))
    for x in mism[:5]:
        print("        ⚠️ %s：分钟 09:00 = %.0f · 日线 open = %.0f（⚠️ 差 %.1f%%）"
              % (x["td"], x["dopen"], x["dlo"], (x["dopen"] / x["dlo"] - 1) * 100))
    print()
    # ══ ③ 基准 vs 剔异常跳空
    print("  ── ⭐⭐ 基准 vs 剔除异常跳空 ──")
    print("     %-34s %8s %14s %9s %12s" % ("规则", "笔数", "每笔", "t", "年化"))
    print("     " + "-" * 78)
    for lab, f in (("⭐ 基准（全部）", lambda x: True),
                   ("⭐ 剔 |跳空|>3%", lambda x: x["gap"] is None or abs(x["gap"]) <= 0.03),
                   ("⭐ 剔 |跳空|>2%", lambda x: x["gap"] is None or abs(x["gap"]) <= 0.02),
                   ("⭐ 剔 分钟与日线不一致的日",
                    lambda x: not (x["dopen"] and x["dlo"] and abs(x["dopen"] / x["dlo"] - 1.0) > 0.005))):
        sel = [x["y"] for x in sub if f(x)]
        if len(sel) < 100:
            print("     ⚠️ %-32s 样本不足（%d）" % (lab, len(sel)))
            continue
        m, t, n = tstat(sel)
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ %-32s %8d %+13.4f%% %+8.2f %+11.1f%% %s"
              % (lab, n, m * 100, t, m * LEV * 244 * 100, vd))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【剔异常跳空与剔不一致日后仍强】⇒ ⭐ **+114.9% 不是换月假象**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **只用 `fu`**（⚠️ `lu` 分钟只到 09-24）")
    print("     ② ⚠ **跳空用 22:59 收盘**（⚠️ `fu` 夜盘到 23:00）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
