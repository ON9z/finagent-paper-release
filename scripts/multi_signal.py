# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 多信号叠加（⚠️ P6 · CL + 能源系持仓量变化）。

## ⚠️ 为什么（⚠️ 我此前因数据缺失没测成）
```
⚠️ 失效模式地图里【持仓量变化】维度显示"样本不足(0)"
   ⇒ ⚠️ 因为 `fresh_daily_cache.json` 只存 open/high/low/close 而无 volume/close_oi
⭐ 而【本地日线库】有 volume 与 close_oi（⚠️ 但只到 2026-09-30）
⇒ ⭐ **用本地库补测**（⚠️ 2018~2026-09）✓
```
## ⚠️ 逻辑
| # | 信号 | ⭐ 含义 |
|---|---|---|
| **1** | ⭐ CL 幅度（⚠️ 主信号）| 外盘领先 |
| **2** | ⭐ **能源系 OI 变化** | ⚠️ 资金流入 ⇒ 趋势可信 |
| **3** | ⭐ **基差**（⚠️ `fuyao_basis.db`）| ⚠️ 现货 vs 期货 |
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
BDB = r"<EXCLUDED_DATA_ROOT>\database\fuyao_basis.db"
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
    print("⭐⭐⭐⭐⭐ 多信号叠加（CL + OI）")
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
    cds = sorted(cache["CL"])
    for i in range(1, len(cds)):
        p, c = cache["CL"][cds[i - 1]][1], cache["CL"][cds[i]][1]
        if p:
            cl[cds[i]] = c / p - 1.0
    cds2 = sorted(cl)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    PX = {}
    for s in ("lu", "fu"):
        PX[s] = {r[0]: r for r in mc.execute(
            "SELECT trade_date, open, close, volume, close_oi FROM futures_daily "
            "WHERE symbol=?", (s,))}
    mc.close()

    def cost_of(s, p):
        fee = spec.get(s, (None, 10, 1))[0]
        return (2 * (fee if fee else 1.0) + 1.8) / 10000.0

    # ⭐ 建观测（⚠️ 带 OI 变化）
    obs = []
    for s in ("lu", "fu"):
        rows = sorted(PX[s])
        for i in range(1, len(rows)):
            d = rows[i]
            rec = PX[s][d]
            o, c, vol, oi = rec[1], rec[2], rec[3], rec[4]
            if not o or not c:
                continue
            cand = [x for x in cds2 if x < d]
            if not cand:
                continue
            fr = cl[cand[-1]]
            if abs(fr) < FR_T:
                continue
            po, pc, pvol, poi = PX[s][rows[i - 1]][1:5]
            if pc and abs(o / pc - 1.0) > 0.04:
                continue
            seg = c / o - 1.0
            if abs(seg) > 0.15:
                continue
            oichg = (oi / poi - 1.0) if (oi and poi) else 0.0
            obs.append(dict(d=d, s=s, y=(1.0 if fr > 0 else -1.0) * seg - cost_of(s, c),
                            fr=abs(fr), oichg=oichg))
    sub = [x for x in obs if x["d"][:4] >= "2018"]
    print("  ⭐ 2018+ 观测 = %d 笔" % len(sub))
    ois = [abs(x["oichg"]) for x in sub]
    if ois:
        med = sorted(ois)[len(ois) // 2]
        print("     ⭐ |OI 变化| 中位 = %.4f" % med)
    print()
    # ══ ① 基准 vs 加 OI 过滤
    print("  ── ⭐⭐ 基准 vs OI 过滤 ──")
    print("     %-34s %8s %14s %9s %12s" % ("规则", "笔数", "每笔", "t", "年化"))
    print("     " + "-" * 72)
    rules = [
        ("⭐ 基准（只用 CL）", lambda x: True),
        ("⭐ OI 增（>+0.5%）", lambda x: x["oichg"] > 0.005),
        ("⭐ OI 减（<-0.5%）", lambda x: x["oichg"] < -0.005),
        ("⭐ 只做 OI 增（⚠️ 过滤）", lambda x: x["oichg"] > 0.005),
        ("⭐ 只做 |OI| 大（>中位）", lambda x: abs(x["oichg"]) > med),
        ("⭐ 只做 |OI| 小（<中位）", lambda x: abs(x["oichg"]) <= med),
    ]
    for lab, f in rules:
        sel = [x["y"] for x in sub if f(x)]
        if len(sel) < 60:
            print("     ⚠️ %-32s 样本不足（%d）" % (lab, len(sel)))
            continue
        m, t, n = tstat(sel)
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ %-32s %8d %+13.4f%% %+8.2f %+11.1f%% %s"
              % (lab, n, m * LEV * 100, t, m * LEV * 244 * 100, vd))
    print()
    # ══ ② 交互（⚠️ CL 方向 × OI 方向）
    print("  ── ⭐⭐ 交互（⚠ CL 方向 × OI 方向）──")
    for lab, f in (("⭐ CL 大（>2%）+ OI 增", lambda x: x["fr"] > 0.02 and x["oichg"] > 0.005),
                   ("⭐ CL 大（>2%）+ OI 减", lambda x: x["fr"] > 0.02 and x["oichg"] < -0.005),
                   ("⭐ CL 小（<1.5%）+ OI 增",
                    lambda x: x["fr"] < 0.015 and x["oichg"] > 0.005),
                   ("⭐ CL 小（<1.5%）+ OI 减",
                    lambda x: x["fr"] < 0.015 and x["oichg"] < -0.005)):
        sel = [x["y"] for x in sub if f(x)]
        if len(sel) < 50:
            print("     ⚠️ %-28s 样本不足（%d）" % (lab, len(sel)))
            continue
        m, t, n = tstat(sel)
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ %-28s n=%-5d 每笔 %+.4f%% · t=**%+.2f** %s"
              % (lab, n, m * LEV * 100, t, vd))
    print()
    # ══ ③ 逐年（⚠️ 用 OI 过滤）
    print("  ── ⭐ OI 过滤的逐年（⚠ >+0.5%）──")
    sel_all = [x["y"] for x in sub]
    sel_oi = [x["y"] for x in sub if x["oichg"] > 0.005]
    m1, t1, n1 = tstat(sel_all)
    m2, t2, n2 = tstat(sel_oi)
    print("     ⭐ 基准：n=%d 每笔 %+.4f%% · t=%+.2f" % (n1, m1 * LEV * 100, t1))
    print("     ⭐ OI 增：n=%d 每笔 %+.4f%% · t=%+.2f" % (n2, m2 * LEV * 100, t2))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【OI 过滤的 t 或每笔明显更高】⇒ ⭐ **可作辅助确认**")
    print("     ⛔ 若【无改善】⇒ ⛔ **OI 无增量信息**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **OI 只在本地库到 2026-09-30**（⚠️ 缺最近 6 日）")
    print("     ② ⚠ **OI 变化可能是【换月】** ⇒ ⚠️ 需过滤")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
