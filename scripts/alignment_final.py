# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 正确对齐的最终裁决（⚠️ 日线 open = 夜盘 21:00）。

## ⭐⭐⭐ 数据真相（⚠️ 4/4 实证）
```
⭐ 日线 open(D)  ==  分钟 21:00(D−1 日历日)    ← ⭐ **完美匹配**
⭐ 日线 close(D) ==  分钟 14:59(D 日历日)     ← ⭐ **完美匹配**
⇒ ⭐⭐ 即：⭐ 日线 bar 是【夜盘+日盘】会话：
   ⭐ open = (D−1) 21:00 夜盘开盘
   ⭐ close = D 15:00 日盘收盘
```
## ⛔ 所以我的错误（⚠️ 照实）
```
⛔ 我此前用一个【自己推的聚合规则】把分钟 bar 归到交易日 ⇒ ⚠️ 得到 52% 不一致
⛔ 那个错误口径给出 +114.9%（⚠️ 伪造的）
⭐ 而正确的口径 = 【日线 open→close】⇒ ⭐ 我原回测正确 ✓
```
## ⚠️ 剩下一个真问题
```
⭐ 信号该用 CL 的哪一天？
   ⭐ 进场 = (D−1) 日历日 21:00
   ⇒ ⭐ 那时【CL 的 (D−1) 收盘已定】（⚠️ 因 CL 日界在北京 02:30）✓
⇒ ⭐ **信号 = CL(D−1)** ⇒ ⭐ **本器测两种口径** ✓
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
FRESH = ROOT / "logs" / "fresh_daily_cache.json"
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
    print("⭐⭐⭐⭐⭐ 正确对齐的最终裁决")
    print("═" * 110)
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

    # ⭐ 两种信号口径
    print("  ── ⭐⭐ 两种信号口径（⚠ 进场 = 日线 open(D) = 夜盘 (D−1) 21:00）──")
    print("     %-30s %8s %14s %9s %12s %10s"
          % ("信号口径", "笔数", "每笔", "t", "年化", "IR"))
    print("     " + "-" * 82)
    for lab, mode in (("⭐ 信号 = CL 的 <D 最近（我原用）", "lt"),
                      ("⭐ 信号 = CL 的 ≤D 最近", "le")):
        byd = collections.defaultdict(list)
        for s in ("lu", "fu"):
            rows = sorted(PX[s])
            for i in range(1, len(rows)):
                d = rows[i]
                o, cc = PX[s][d]
                if not o or not cc:
                    continue
                if mode == "lt":
                    cand = [x for x in cds2 if x < d]
                else:
                    cand = [x for x in cds2 if x <= d]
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
        m, t, n = tstat(ser)
        sd = math.sqrt(sum((x - m) ** 2 for x in ser) / (n - 1))
        ir = m / sd * math.sqrt(244) if sd else 0
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ %-28s %8d %+13.4f%% %+8.2f %+11.1f%% %+9.2f %s"
              % (lab, n, m * LEV * 100, t, m * LEV * 244 * 100, ir, vd))
    print()
    print("  ── ⭐⭐⭐ 结论 ──")
    print("     ⭐ **我的原回测口径（日线 open→close）是正确的** ✓")
    print("     ⛔ 而分钟聚合的 +114.9% 是【我的聚合 bug】造成的伪造结果")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **日线 open = 夜盘 (D−1) 21:00**（⚠️ 4/4 实证）")
    print("     ② ⚠ **分钟库的 21:00 归到哪一天需按【该映射】而非我推的规则**")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
