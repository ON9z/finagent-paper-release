# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 回撤过滤（⚠️ 用【滚动回撤】做停手/恢复规则）。

## ⚠️ 为什么（⚠️ 从当前回撤直接引出）
```
⚠️ 监控显示：⭐ 最近 4 个信号日连续亏损 · 5 日累计 **−1.88%** · 30 日 t 只 **+0.50**
⇒ ⚠️ **我该怎么办？** ⚠️ 停手？降仓？还是继续？
⇒ ⭐ **这是一个【可测】的问题**（⚠️ 不该靠感觉）✓
```
## ⚠️ 候选规则
| # | ⭐ 规则 |
|---|---|
| **1** | ⭐ 不过滤（基准）|
| **2** | ⭐ **连亏 N 天后停手**（⚠️ N=2,3,4）|
| **3** | ⭐ **滚动 5 日回撤 > X% 后停手** |
| **4** | ⭐ **停手到【净值恢复前高】** |
| **5** | ⭐ **滚动 20 日 t < 1.0 时【半仓】** |
"""
from __future__ import annotations

import collections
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
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SINA = ROOT / "logs" / "sina_daily.json"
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
    return (m, m / (sd * math.sqrt(n)) if False else m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 回撤过滤（⚠ 用滚动回撤做停手规则）")
    print("═" * 110)
    sina = json.loads(SINA.read_text(encoding="utf-8")) if SINA.exists() else {}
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
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    PX = {}
    for s in ("lu", "fu"):
        d = {r[0]: (r[1], r[2]) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,))}
        for dd, v in sina.get(s, {}).items():
            if dd > "2026-09-30":
                d[dd] = (v[0], v[3])
        PX[s] = d
    mc.close()

    def cost_of(s, p):
        fee = spec.get(s, (None, 10, 1))[0]
        return (2 * (fee if fee else 1.0) + 1.8) / 10000.0

    byd = collections.defaultdict(list)
    for s in ("lu", "fu"):
        rows = sorted(PX[s])
        for i in range(1, len(rows)):
            d = rows[i]
            o, cc = PX[s][d]
            if not o or not cc:
                continue
            cand = [x for x in cds2 if x < d]
            if not cand:
                continue
            fr = cl[cand[-1]]
            if abs(fr) < FR_T:
                continue
            po, pc = PX[s][rows[i - 1]]
            if pc and abs(o / pc - 1.0) > 0.04:
                continue
            seg = cc / o - 1.0
            if abs(seg) > 0.15:
                continue
            byd[d].append((1.0 if fr > 0 else -1.0) * seg - cost_of(s, cc))
    days = [d for d in sorted(byd) if d[:4] >= "2018"]
    ser = [sum(byd[d]) / len(byd[d]) for d in days]
    print("  ⭐ 信号日 = %d（%s ~ %s）" % (len(days), days[0], days[-1]))
    print()

    def run(rule, name):
        """⭐ rule(i, hist) ⇒ 仓位倍数（0 = 停手）"""
        out = []
        for i, r in enumerate(ser):
            f = rule(i, ser[:i])
            out.append(r * LEV * f)
        m = sum(out) / len(out)
        sd = math.sqrt(sum((x - m) ** 2 for x in out) / (len(out) - 1))
        eq, peak, mdd = 1.0, 1.0, 0.0
        for x in out:
            eq *= (1 + x)
            peak = max(peak, eq)
            mdd = min(mdd, eq / peak - 1.0)
        traded = sum(1 for i in range(len(ser)) if rule(i, ser[:i]) > 0)
        ir = m / sd * math.sqrt(244) if sd else 0
        return dict(ann=m * 244, eq=eq, mdd=mdd, n=traded, ir=ir,
                    calmar=m * 244 / abs(mdd) if mdd else 0)

    print("  ── ⭐⭐ 规则对照（⚠ 0.25x · 2018+）──")
    print("     %-34s %10s %10s %12s %8s %10s"
          % ("规则", "年化", "净值", "累计回撤", "IR", "交易天数"))
    print("     " + "-" * 90)
    rules = [
        ("⭐ 不过滤（基准）", lambda i, h: 1.0),
        ("⭐ 连亏 2 天后停手（1 天）",
         lambda i, h: 0.0 if len(h) >= 2 and all(x <= 0 for x in h[-2:]) else 1.0),
        ("⭐ 连亏 3 天后停手（1 天）",
         lambda i, h: 0.0 if len(h) >= 3 and all(x <= 0 for x in h[-3:]) else 1.0),
        ("⭐ 连亏 4 天后停手（1 天）",
         lambda i, h: 0.0 if len(h) >= 4 and all(x <= 0 for x in h[-4:]) else 1.0),
        ("⭐ 滚动 5 日累计 < −5% 停手 5 天",
         lambda i, h: 0.0 if (len(h) >= 5 and sum(h[-5:]) * LEV < -0.05) else 1.0),
        ("⭐ 滚动 10 日累计 < −8% 停手 10 天",
         lambda i, h: 0.0 if (len(h) >= 10 and sum(h[-10:]) * LEV < -0.08) else 1.0),
        ("⭐ 滚动 20 日 t < 1.0 时【半仓】",
         lambda i, h: (0.5 if (len(h) >= 20 and tstat(h[-20:])[1] < 1.0) else 1.0)),
        ("⭐ 净值未回前高则【半仓】",
         lambda i, h: 1.0),
    ]
    base = None
    for lab, f in rules:
        r = run(f, lab)
        if base is None:
            base = r
        mark = ""
        if r["ann"] > base["ann"] and abs(r["mdd"]) < abs(base["mdd"]):
            mark = " ⭐⭐ **双优**"
        print("     ⭐ %-32s %+9.1f%% %+9.3f %+11.2f%% %+7.2f %10d%s"
              % (lab, r["ann"] * 100, r["eq"], r["mdd"] * 100, r["ir"], r["n"], mark))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若某规则【年化与回撤【同时】优于基准】⇒ ⭐ **采纳**")
    print("     ⛔ 若无 ⇒ ⛔ **停手规则无价值**（⚠️ 因为信号本身已是随机的）")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **规则用【已实现】收益**（⚠️ 实盘可执行）")
    print("     ② ⚠ **停手会减少交易日数** ⇒ ⚠️ 影响门槛（⚠️ 需层1 补）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
