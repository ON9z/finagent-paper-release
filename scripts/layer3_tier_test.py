# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 层3（外盘领先）的【流动性分层判据】（⚠️ 补最后一把尺子）。

## ⚠️ 为什么（⚠️ 我承诺要补）
```
⭐ 层3 已过：四重 OOS · 分钟级 · 时点（L1 t=+31.39）
⚠️ 但 ⚠️ **没跑 FinAgent 的权威流动性分层判据** ⇒ ⭐ 本器补 ✓
⭐ 判据：⭐ 高流动层 IR ≥ 中/低层 ⇒ 真效应 ｜ 最低 ⇒ 流动性假象 ⇒ 作废
```
## ⚠️ 注意（⚠️ 层3 是【单品种方向】而非横截面）
⭐ 所以每层**独立**跑：⭐ 用 CL 信号 ⇒ 层内所有品种同向 ⇒ ⭐ 按【等权】组合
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
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
COST = 0.00020
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}
FR_T = 0.01


def main() -> int:
    print("⭐⭐⭐⭐⭐ 层3 的流动性分层判据（⚠ 补最后一把尺子）")
    print("═" * 104)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    oi = {}
    for s in syms:
        v = [x[0] for x in mc.execute(
            "SELECT close_oi FROM futures_daily WHERE symbol=? AND close_oi IS NOT NULL",
            (s,))]
        if v:
            v.sort()
            oi[s] = v[len(v) // 2]
    px = {}
    for s in syms:
        px[s] = list(mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date", (s,)))
    mc.close()
    have = [s for s in syms if s in oi and s not in DEAD and len(px[s]) > 600]
    have.sort(key=lambda s: -oi[s])
    n = len(have) // 3
    tiers = [("⭐ 高流动", have[:n]), ("⭐ 中流动", have[n:2 * n]),
             ("⭐ 低流动", have[2 * n:])]
    print("  ⭐ 品种 %d ⇒ 高%d/中%d/低%d" % (len(have), len(tiers[0][1]),
                                             len(tiers[1][1]), len(tiers[2][1])))
    # ⭐ 外盘 CL
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)
    print("  ⭐ CL 序列 = %d 日" % len(cds))
    print()
    print("  ── ⭐ 各层独立跑层3（⚠ 层内等权 · TOPN=全部）──")
    print("  %-10s %6s %8s %10s %12s %10s %10s %8s %8s"
          % ("层", "品种", "笔数", "每笔净", "年化", "波动", "最大回撤", "IR", "t"))
    print("  " + "-" * 92)
    irs = {}
    for nm, vs in tiers:
        if len(vs) < 3:
            continue
        per, daily = [], []
        for s in vs:
            d = px[s]
            for i in range(1, len(d)):
                td, o, c = d[i]
                if not o or not c:
                    continue
                # ⭐ 用【信号日 ≤ D−1】的最近已收盘 CL（⚠️ 与时点规则一致）
                from datetime import date, timedelta
                cut = (date.fromisoformat(td) - timedelta(days=1)).isoformat()
                cand = [x for x in cds if x <= cut]
                if not cand:
                    continue
                fr = cl[cand[-1]]
                if abs(fr) < FR_T:
                    continue
                seg = c / o - 1.0
                if abs(seg) > 0.15:
                    continue
                per.append((1.0 if fr > 0 else -1.0) * seg - COST)
        if len(per) < 300:
            continue
        m = sum(per) / len(per)
        sd = math.sqrt(sum((x - m) ** 2 for x in per) / (len(per) - 1)) if len(per) > 1 else 0
        t = m / (sd / math.sqrt(len(per))) if sd else 0.0
        # ⭐ 按日聚合（⚠️ 等权组合）
        byd = collections.defaultdict(list)
        for s in vs:
            d = px[s]
            for i in range(1, len(d)):
                td, o, c = d[i]
                if not o or not c:
                    continue
                from datetime import date, timedelta
                cut = (date.fromisoformat(td) - timedelta(days=1)).isoformat()
                cand = [x for x in cds if x <= cut]
                if not cand:
                    continue
                fr = cl[cand[-1]]
                if abs(fr) < FR_T:
                    continue
                seg = c / o - 1.0
                if abs(seg) > 0.15:
                    continue
                byd[td].append((1.0 if fr > 0 else -1.0) * seg - COST)
        daily = [sum(x) / len(x) for x in byd.values()]
        dm = sum(daily) / len(daily) if daily else 0
        dsd = math.sqrt(sum((x - dm) ** 2 for x in daily) / (len(daily) - 1)) if len(daily) > 1 else 0
        ann = dm * 244
        vol = dsd * math.sqrt(244)
        ir = ann / vol if vol else 0.0
        # ⭐ 最大回撤（⚠️ 日序列累计）
        eq, peak, mdd = 0.0, 0.0, 0.0
        for x in daily:
            eq += x
            peak = max(peak, eq)
            mdd = min(mdd, eq - peak)
        irs[nm] = ir
        print("  %-10s %6d %8d %+9.4f%% %+9.2f%% %+9.2f%% %+9.2f%% %+8.2f %+8.2f"
              % (nm, len(vs), len(per), m * 100, ann * 100, vol * 100, mdd * 100, ir, t))
    print()
    print("  ── ⭐⭐ 判据（⚠ 与 FinAgent 权威实现相同 · 预注册）──")
    if len(irs) >= 3:
        ks = ["⭐ 高流动", "⭐ 中流动", "⭐ 低流动"]
        print("     IR：%s" % " · ".join("%s **%+.2f**" % (k, irs.get(k, 0)) for k in ks))
        hi, others = irs.get(ks[0], 0), [irs.get(k, 0) for k in ks[1:]]
        if hi >= min(others):
            print("     ⭐ **高流动层 IR ≥ 中/低 ⇒ 偏【真效应】⇒ 层3 可用**")
        else:
            print("     ⛔ **高流动层 IR 最低 ⇒ 偏【流动性假象】⇒ ⛔ 层3 作废**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **层内等权**（⚠️ 未按风险预算）")
    print("     ② ⚠ **分层用全样本 OI 中位**（⚠️ 含未来信息 ⇒ 仅供诊断）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
