# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 健康监控 v2（⚠️ 用【新浪日线】补最近）

## ⛔ v1 的问题（⚠️ 照实）
```
⚠️ v1 用 `fresh_daily_cache.json` 但 ⚠️ **缓存只到 2026-10-08**（⚠️ 同步未完成）
⇒ ⚠️ 而 ⚠️ **新浪分钟库不完整**（⚠️ `lu` 从 09-29 11:06 起 ⇒ ⚠️ 缺上午）
⇒ ⭐ **改用【新浪日线】**（⚠️ 完整 · 到 2026-10-09）✓
```
## ⭐ 数据源优先级
| # | ⭐ 源 | ⚠️ 覆盖 |
|---|---|---|
| **1** | ⭐ 本地 `futures_daily` | 2016 ~ **2026-09-30**（⭐ 完整）|
| **2** | ⭐ **`ak.futures_zh_daily_sina`** | ⭐ **到 2026-10-09**（⭐ 补最近）|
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
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
VJ = ROOT / "logs" / "fuyao_varieties.json"
OUT = ROOT / "logs" / "health_monitor.json"
SINA = ROOT / "logs" / "sina_daily.json"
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
    print("══════════════════════════════════════════════════════════════")
    print("策略健康监控 v2（新浪日线补充）  %s" % dt.datetime.now().isoformat(timespec="seconds"))
    print("══════════════════════════════════════════════════════════════")
    # ⭐ 抓新浪日线（⚠ 落盘）
    import akshare as ak
    sina = {}
    for code, sym in (("lu", "LU0"), ("fu", "FU0")):
        try:
            d = ak.futures_zh_daily_sina(symbol=sym)
            rec = {}
            for _, r in d.iterrows():
                rec[str(r["date"])[:10]] = [float(r["open"]), float(r["high"]),
                                            float(r["low"]), float(r["close"])]
            sina[code] = rec
            print("  ⭐ %s（%s）⇒ %d 行 · 最新 **%s**" % (code, sym, len(rec), sorted(rec)[-1]))
        except Exception as e:
            print("  ⛔ %s ⇒ %s" % (code, str(e)[:50]))
    SINA.write_text(json.dumps(sina, ensure_ascii=False), encoding="utf-8")
    print()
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
        d = {}
        for r in mc.execute("SELECT trade_date, open, close FROM futures_daily "
                            "WHERE symbol=?", (s,)):
            d[r[0]] = (r[1], r[2])
        mc_rows = len(d)
        # ⭐ 用新浪补最近（⚠️ 覆盖同名日）
        n_new = 0
        for dd, v in sina.get(s, {}).items():
            if dd > "2026-09-30":
                d[dd] = (v[0], v[3])
                n_new += 1
        PX[s] = d
        print("  ⭐ %s：本地 %d 日 + 新浪补 **%d 日** ⇒ 最新 **%s**"
              % (s, mc_rows, n_new, sorted(d)[-1]))
    mc.close()
    print()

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
    print("  ⭐ 信号日 = %d（%s ~ **%s**）" % (len(days), days[0], days[-1]))
    print()
    print("  ── ⭐⭐ 监控指标 ──")
    m_all, t_all, n_all = tstat(ser)
    print("     ⭐ 全样本：n=%d · 日均 %+.4f%% · t=**%+.2f**" % (n_all, m_all * 100, t_all))
    alarms = []
    for w, thr in ((30, 1.0), (60, 1.8), (120, 1.8), (250, 2.5)):
        sub = ser[-w:]
        if len(sub) < 10:
            continue
        m, t, n = tstat(sub)
        ok = t >= thr
        if not ok:
            alarms.append("最近 %d 日 t=%+.2f" % (w, t))
        print("     %s 最近 %-3d 日：n=%d · 日均 %+.4f%% · ⭐ **t=%+.2f**（警戒 %.1f）"
              % ("⭐" if ok else "⚠️", w, n, m * 100, t, thr))
    print()
    for w in (5, 10, 20):
        eq = 1.0
        for x in ser[-w:]:
            eq *= (1 + x * LEV)
        ok = (eq - 1) >= -0.05
        if not ok:
            alarms.append("最近 %d 日累计 %.2f%%" % (w, (eq - 1) * 100))
        print("     %s 最近 %-3d 日累计（0.25x）：**%+.2f%%**" % ("⭐" if ok else "⚠️", w, (eq - 1) * 100))
    print()
    for w in (30, 60, 250):
        sub = ser[-w:]
        if len(sub) < 10:
            continue
        wr = sum(1 for x in sub if x > 0) / len(sub)
        ok = wr >= 0.45
        if not ok:
            alarms.append("最近 %d 日胜率 %.1f%%" % (w, wr * 100))
        print("     %s 最近 %-3d 日胜率：**%.1f%%**" % ("⭐" if ok else "⚠️", w, wr * 100))
    print()
    print("  ── ⭐⭐⭐ 健康判定 ──")
    if not alarms:
        print("     ⭐⭐ **全部绿灯** ⇒ ⭐ 策略健康")
    else:
        print("     ⚠️ **%d 个告警**：%s" % (len(alarms), " · ".join(alarms)))
    print()
    # ⭐ 最近 8 个信号日明细
    print("  ── ⭐ 最近 8 个信号日 ──")
    for d in days[-8:]:
        print("     ⭐ %s ⇒ %+.4f%%（0.25x：%+.4f%%）"
              % (d, sum(byd[d]) / len(byd[d]) * 100, sum(byd[d]) / len(byd[d]) * LEV * 100))
    print()
    OUT.write_text(json.dumps(dict(ts=dt.datetime.now().isoformat(), signal_days=len(days),
                                   last_day=days[-1], full_t=t_all, alarms=alarms),
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **新浪日线 ≠ 本地库口径**（⚠️ 主连合约可能不同）")
    print("     ② ⚠ **只补 10-08 与 10-09**（⚠️ 其余用本地）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
