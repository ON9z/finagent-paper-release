# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 策略健康监控（⚠️ 每日跑 · 检测 edge 衰减）。

## ⚠️ 为什么（⚠️ 我的失效模式地图发现的唯一风险）
```
⚠️ 失效地图显示：⭐ edge 在【波动率·油价·月份】全部有效
   ⇒ ⚠️ **唯一的告警是【时间维度】**：⭐ **最近 30 日 t 只 +0.63**（⚠️ 而 60 日 +2.11）
⇒ ⭐ **必须建监控**（⚠️ 否则不知道何时该停手）✓
```
## ⚠️ 监控项（⚠️ 5 个阈值）
| # | ⭐ 指标 | ⚠️ 警戒线 |
|---|---|---|
| **1** | ⭐ **最近 30 个信号日的 t** | ⚠️ < +1.0 |
| **2** | ⭐ **最近 60 个信号日的 t** | ⚠️ < +1.8 |
| **3** | ⭐ **最近 20 日的累计收益** | ⚠️ < −5% |
| **4** | ⭐ **滚动 OOS t**（⚠️ 最近 250 日 vs 全样本） | ⚠️ 掉 50% |
| **5** | ⭐ **胜率** | ⚠️ < 45% |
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
OUT = ROOT / "logs" / "health_monitor.json"
FR_T = 0.01
LEV = 0.25
HIST = 244


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("══════════════════════════════════════════════════════════════")
    print("策略健康监控  %s" % dt.datetime.now().isoformat(timespec="seconds"))
    print("══════════════════════════════════════════════════════════════")
    fresh = json.loads(FRESH.read_text(encoding="utf-8")) if FRESH.exists() else {}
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
        if s in fresh:
            for dd, v in fresh[s].items():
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
    # ══ 监控
    print("  ── ⭐⭐ 五个监控指标 ──")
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
            alarms.append("最近 %d 日 t=%+.2f < %.1f" % (w, t, thr))
        print("     %s 最近 %-3d 日：n=%d · 日均 %+.4f%% · ⭐ **t=%+.2f**（⚠️ 警戒 %.1f）"
              % ("⭐" if ok else "⚠️", w, n, m * 100, t, thr))
    print()
    # ⭐ 累计收益
    for w in (5, 10, 20):
        eq = 1.0
        for x in ser[-w:]:
            eq *= (1 + x * LEV)
        ok = (eq - 1) >= -0.05
        if not ok:
            alarms.append("最近 %d 日累计 %.2f%%" % (w, (eq - 1) * 100))
        print("     %s 最近 %-3d 日累计收益（0.25x）：**%+.2f%%**"
              % ("⭐" if ok else "⚠️", w, (eq - 1) * 100))
    print()
    # ⭐ 胜率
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
    # ══ 结论
    print("  ── ⭐⭐⭐ 健康判定 ──")
    if not alarms:
        print("     ⭐⭐ **全部绿灯** ⇒ ⭐ 策略健康 ⇒ ⭐ 按计划执行")
    else:
        print("     ⚠️ **%d 个告警**：%s" % (len(alarms), " · ".join(alarms)))
        print("     ⚠️ 建议：⚠️ 复查是否【制度变化】⇒ ⚠️ 若持续则【降杠杆或停手】")
    print()
    OUT.write_text(json.dumps(dict(ts=dt.datetime.now().isoformat(),
                                   signal_days=len(days), last_day=days[-1],
                                   full_t=t_all, alarms=alarms),
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **用【已实现】信号日**（⚠️ 非持仓）")
    print("     ② ⚠ **新鲜数据是新浪主连**")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
