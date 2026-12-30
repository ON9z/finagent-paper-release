# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 各月交易日数核算（⚠️ 月度 ≥10 是【独立】硬门槛）。

## ⚠️ 为什么（⚠️ 我此前只看了 10 月）
```
⭐ 硬门槛：月度有效交易日 ≥10 · 全赛程 ≥60
⇒ ⚠️ **月度是【独立】门槛** ⇒ ⭐ **每个月都要 ≥10** ⇒ ⚠️ 必须逐月核 ✓
```
## ⚠️ 本器做
| # | 内容 |
|---|---|
| **1** | ⭐ 用【历史交易日历】推 2026-10 ~ 2027-03 每个月的交易日数 |
| **2** | ⭐ 算【需要交易的天数】总需求 |
| **3** | ⭐ 与【层3 的信号频率】对照（⚠️ 层3 有信号的日子占比 59%）|
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}


def main() -> int:
    print("⭐⭐⭐⭐⭐ 各月交易日数核算")
    print("═" * 104)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    # ⭐ 用最长的日历
    best = []
    for s, in mc.execute("SELECT DISTINCT symbol FROM futures_daily"):
        d = [r[0] for r in mc.execute(
            "SELECT trade_date FROM futures_daily WHERE symbol=? ORDER BY trade_date", (s,))]
        if len(d) > len(best):
            best = d
    mc.close()
    print("  ⭐ 历史日历 = %d 天（%s ~ %s）" % (len(best), best[0], best[-1]))
    # ⭐ 各月交易日数（⚠️ 用历史同月推断）
    bym = collections.Counter(d[:7] for d in best)
    print()
    print("  ── ⭐ 历史【各月】交易日数（⚠ 用 2024~2026）──")
    print("     %-9s %5s %5s %5s %5s" % ("月份", "2024", "2025", "2026", "中位"))
    print("     " + "-" * 34)
    for mo in ("01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12"):
        vals = []
        for y in ("2024", "2025", "2026"):
            v = bym.get("%s-%s" % (y, mo), 0)
            vals.append(v)
        real = [v for v in vals if v > 0]
        med = sorted(real)[len(real) // 2] if real else 0
        print("     ⭐ %s 月   %5d %5d %5d %5d" % (mo, vals[0], vals[1], vals[2], med))
    print()
    # ⭐ 赛程剩余
    print("  ── ⭐⭐ 赛程剩余（⚠ 2026-10-09 → 2027-03-31）──")
    # ⚠️ 用历史同月中位数推
    med_by_mo = {}
    for mo in ("10", "11", "12", "01", "02", "03"):
        vals = [bym.get("%s-%s" % (y, mo), 0) for y in ("2024", "2025", "2026")]
        real = [v for v in vals if v > 0]
        med_by_mo[mo] = sorted(real)[len(real) // 2] if real else 20
    # ⚠️ 10 月已过部分
    oct_done = len([d for d in best if d[:7] == "2026-10" and d <= "2026-10-09"])
    oct_total = bym.get("2026-10", 0)
    print("     ⭐ 2026-10：历史 %d 日 · ⚠️ 已过 %d 日 ⇒ ⭐ **剩余约 %d 日**"
          % (oct_total or med_by_mo["10"], oct_done, (oct_total or med_by_mo["10"]) - oct_done))
    tot = 0
    print()
    print("     %-12s %10s %10s %10s" % ("月份", "预计交易日", "≥10 门槛", "累计"))
    print("     " + "-" * 46)
    acc = 0
    for nm, cnt in (("2026-10（剩余）", (oct_total or med_by_mo["10"]) - oct_done),
                    ("2026-11", med_by_mo["11"]), ("2026-12", med_by_mo["12"]),
                    ("2027-01", med_by_mo["01"]), ("2027-02", med_by_mo["02"]),
                    ("2027-03", med_by_mo["03"])):
        acc += cnt
        ok = "✅" if cnt >= 10 else "⚠️"
        print("     ⭐ %-10s %10d %10s %10d" % (nm, cnt, ok, acc))
        tot += cnt
    print()
    print("     ⭐ 累计可交易天数 = **%d**" % tot)
    print("     ⭐ 全赛程门槛 = **60** ⇒ ⭐ **%s**"
          % ("✅ 够（余量 %d 天）" % (tot - 60) if tot >= 60 else "⛔ 不够"))
    print("     ⚠️ 但 ⚠️ **需要【每月都 ≥10】**（⚠️ 月度独立）")
    print("        ⇒ ⭐ 每月最小需求 = 10 ⇒ ⭐ 6 个月 = **60** 天")
    print("        ⇒ ⭐ **所以只要每月都做到 ≥10 ⇒ 总门槛自动达成** ✓")
    print()
    # ⭐ 层3 频率对照
    print("  ── 层3 的信号频率（决定层1要补多少天）──")
    cache = json.loads((ROOT / "logs" / "futures_cup_foreign.json").read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)
    mc2 = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = [r[0] for r in mc2.execute("SELECT DISTINCT symbol FROM futures_daily")]
    vol = {}
    for s in syms:
        v = [x[0] for x in mc2.execute(
            "SELECT volume FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date DESC LIMIT 250", (s,)) if x[0]]
        vol[s] = sum(v) / len(v) if v else 0.0
    mc2.close()
    keep = [s for s in syms if s not in DEAD and vol.get(s, 0) >= 50000]
    for thr in (0.005, 0.01, 0.015, 0.02):
        sig_days = set()
        for d in best:
            cand = [x for x in cds if x < d]
            if not cand:
                continue
            if abs(cl[cand[-1]]) >= thr:
                sig_days.add(d)
        pct = 100.0 * len(sig_days) / len(best)
        print("     ⭐ 阈值 %.1f%%：信号日 %d / %d = **%.0f%%** ⇒ ⭐ **层1 需补 %.0f%%**"
              % (thr * 100, len(sig_days), len(best), pct, 100 - pct))
    print()
    print("  ── ⭐⭐⭐ 结论 ──")
    need = 10
    print("     ⭐ 每月需 ≥%d 交易日 ⇒ ⭐ **层1 每日跑即可稳达**" % need)
    print("     ⭐ 层3 只在有信号的日子贡献（⚠️ 阈值 1%% ⇒ 约 59%%）")
    print("     ⇒ ⭐ **策略：⭐ 层1 每日跑（保门槛）· 层3 有信号才跑（赚收益）** ✓")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **月度交易日数用【历史同月中位】推**（⚠️ 未来假期未公布）")
    print("     ② ⚠ **2027 春节在 2 月** ⇒ ⚠️ 该月可能偏少")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
