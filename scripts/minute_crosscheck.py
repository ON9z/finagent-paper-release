# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 用【分钟数据】独立验证整个策略（⚠️ 交叉验证）。

## ⚠️ 为什么（⚠️ 这是最强的检验）
```
⭐ 我所有的策略数字都来自【日线库】（⚠️ open/close 两列）
⇒ ⚠️ 若日线的 open/close 与实际【21:00 / 次日 15:00】不符 ⇒ ⚠️ 全部数字都错
⇒ ⭐ **本器用【分钟库】独立重建**（⚠️ 从 812,865 根 fu 分钟）
   ⭐ 并验证：⭐ 信号 + vol target + 成本 三者的一致
```
## ⚠️ 数据
⭐ `minute_bars.db` 的 `fu`：**812,865 根**（2016-01-05 ~ 2026-10-08）✓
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
CLIP = (0.5, 2.0)


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 用分钟数据独立验证策略")
    print("═" * 110)
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("transaction_fee_rate"),
                        x.get("contract_multiplier") or 10,
                        x.get("tick_size") or 1)
    # ⭐ CL 信号 + 波动
    c = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    cds = sorted(c["CL"])
    for i in range(1, len(cds)):
        p, cc = c["CL"][cds[i - 1]][1], c["CL"][cds[i]][1]
        if p:
            cl[cds[i]] = cc / p - 1.0
    cds2 = sorted(cl)
    vol = {}
    for i in range(20, len(cds2)):
        rs = [cl[cds2[k]] for k in range(i - 20, i)]
        m = sum(rs) / len(rs)
        vol[cds2[i]] = math.sqrt(sum((x - m) ** 2 for x in rs) / (len(rs) - 1))
    # ⭐ 分钟库：⭐ 按交易日聚合 fu（⚠️ 夜盘 21:00+ 归次日）
    mb = sqlite3.connect(f"file:{MBAR}?mode=ro", uri=True)
    rows = list(mb.execute(
        "SELECT ts, open, close FROM futures_minute WHERE symbol='fu' ORDER BY ts"))
    mb.close()
    print("  ⭐ 分钟库 fu = %d 根（%s ~ %s）" % (len(rows), rows[0][0][:10], rows[-1][0][:10]))
    trade = collections.defaultdict(dict)
    for ts, o, cc in rows:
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
        trade[td.isoformat()][t] = (o, cc)
    tds = sorted(trade)
    print("  ⭐ 交易日 = %d（%s ~ %s）" % (len(tds), tds[0], tds[-1]))
    print()
    # ⭐ 建观测：⭐ PB 21:00 进场 → D 15:00 出场
    fee = spec.get("fu", (None, 10, 1))[0]
    cost = (2 * (fee if fee else 1.0) + 1.8) / 10000.0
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
        pout = b2["14:59"][1]
        if not pin or not pout:
            continue
        y = (1.0 if fr > 0 else -1.0) * (pout / pin - 1.0) - cost
        obs.append((td, y, vol.get(cd, 0.0)))
    sub = [x for x in obs if x[0][:4] >= "2018"]
    print("  ── ⭐⭐ 分钟口径的层3（⚠ 2018+）──")
    ys = [y for _, y, _ in sub]
    m, t, n = tstat(ys)
    print("     ⭐ 笔数 %d · 每笔 %+.4f%% · ⭐ **t = %+.2f** · 年化(0.25x) **%+.1f%%**"
          % (n, m * 100, t, m * LEV * 244 * 100))
    win = sum(1 for y in ys if y > 0) / n
    print("     ⭐ 胜率 %.1f%%" % (win * 100))
    print()
    # ⭐ vol target
    vols = [v for _, _, v in sub if v > 0]
    med = sorted(vols)[len(vols) // 2]
    f = [min(CLIP[1], max(CLIP[0], med / v)) if v > 0 else 1.0 for _, _, v in sub]
    ser_fix = [y * LEV for _, y, _ in sub]
    ser_vt = [y * LEV * f[i] for i, (_, y, _) in enumerate(sub)]
    print("  ── ⭐⭐ vol target（⚠ 分钟口径）──")
    for lab, ser in (("⭐ 固定 0.25x", ser_fix), ("⭐ vol target", ser_vt)):
        mm, tt, nn = tstat(ser)
        sd = math.sqrt(sum((x - mm) ** 2 for x in ser) / (nn - 1))
        eq, peak, mdd = 1.0, 1.0, 0.0
        for x in ser:
            eq *= (1 + x)
            peak = max(peak, eq)
            mdd = min(mdd, eq / peak - 1.0)
        print("     ⭐ %-16s 年化 **%+.1f%%** · t=%+.2f · IR **%+.2f** · 累计回撤 **%+.2f%%**"
              % (lab, mm * 244 * 100, tt, mm / sd * math.sqrt(244), mdd * 100))
    print()
    # ⭐ 逐年
    print("  ── ⭐ 逐年（⚠ 分钟口径 · 固定 0.25x）──")
    byy = collections.defaultdict(list)
    for d, y, _ in sub:
        byy[d[:4]].append(y)
    pos = 0
    for y in sorted(byy):
        mm, tt, nn = tstat(byy[y])
        if mm > 0:
            pos += 1
        vd = "⭐⭐" if abs(tt) > 2.5 else ("⚠" if abs(tt) > 1.8 else "")
        print("     ⭐ %s n=%-4d 每笔 %+.4f%% · t=%+.2f %s" % (y, nn, mm * 100, tt, vd))
    print("     ⭐ 逐年正：**%d / %d**" % (pos, len(byy)))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【分钟口径与日线口径一致】⇒ ⭐ **策略经得起独立数据验证**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **只用 `fu`**（⚠️ `lu` 分钟库只到 09-24）")
    print("     ② ⚠ **分钟库是主连**（⚠️ 换月有假跳空）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
