# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 近交割月效应（⚠️ 我从未测过的维度）。

## ⚠️ 为什么（⚠️ 由主力合约之争引出）
```
⚠️ 实测：⭐ `fu2611` 保证金 **22%** · 最后交易日 **20261030**（⚠️ 只剩 21 天）
       ⭐ `fu2701` 保证金 **18%** · 最后交易日 **20261231**
⇒ ⚠️ **主力（`fu2611`）反而【近交割】** ⇒ ⚠️ 这引出两个我从未测的问题：
   ① ⭐ **交割月临近时 edge 会衰减吗？**（⚠️ 因价格向现货收敛）
   ② ⭐ **保证金上调（18%→22%）会吃掉多少收益？**（⚠️ 资金占用 +22%）
⇒ ⭐ **本器测 ①**（⚠️ 用日线库的 fu 序列 · 按自然月切）✓
```
## ⚠️ 方法
```
⭐ 日线库 `fu` = 主连 ⇒ ⚠️ **没有合约月份标记**
⇒ ⭐ 改用【自然月】代理：⭐ **交割月 = 1/11 月**（⚠️ fu 的主力合约是 1/5/9/11）
   ⭐ 并测【年内各月】的表现 ⇒ ⚠️ 若交割月显著更差 ⇒ ⭐ 需过滤
```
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
LEV = 0.25


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 近交割月效应（⚠ 我从未测过）")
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
    rds = sorted(cl)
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
        return (2 * (fee if fee else 1.0) + 3.6) / 10000.0

    byd = collections.defaultdict(list)
    for s in ("lu", "fu"):
        rows = sorted(PX[s])
        for i in range(1, len(rows)):
            d = rows[i]
            o, cc = PX[s][d]
            if not o or not cc:
                continue
            cand = [x for x in rds if x < d]
            if not cand:
                continue
            fr = cl[cand[-1]]
            if abs(fr) < 0.01:
                continue
            po, pc = PX[s][rows[i - 1]]
            if pc and abs(o / pc - 1.0) > 0.04:
                continue
            seg = cc / o - 1.0
            if abs(seg) > 0.15:
                continue
            byd[d].append((1.0 if fr > 0 else -1.0) * seg - cost_of(s, cc))
    days = [d for d in sorted(byd) if d[:4] >= "2018"]
    print("  ⭐ 信号日 = %d" % len(days))
    print()
    # ══ ① 按自然月
    print("  ── ⭐⭐ 按【自然月】（⚠ 交割月候选 = 1 月 / 11 月 · 因 fu 主力是 1/5/9/11）──")
    print("     %-12s %8s %14s %9s %12s"
          % ("月", "笔数", "每笔", "t", "年化"))
    print("     " + "-" * 58)
    bym = collections.defaultdict(list)
    for d in days:
        bym[int(d[5:7])].append(sum(byd[d]) / len(byd[d]))
    for m in range(1, 13):
        xs = bym.get(m, [])
        if len(xs) < 30:
            continue
        mm, t, n = tstat(xs)
        tag = " ⚠️ 交割月候选" if m in (1, 11) else ""
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ %-10s %8d %+13.4f%% %+8.2f %+11.1f%% %s%s"
              % ("%d 月" % m, n, mm * LEV * 100, t, mm * 2 * 12 * 11 * LEV * 100 / 100, vd, tag))
    print()
    # ══ ② 交割月 vs 非交割月
    print("  ── ⭐⭐ 交割月候选 vs 其他 ──")
    for lab, f in (("⭐ 1 月 + 11 月（交割月候选）", lambda m: m in (1, 11)),
                   ("⭐ 其他 10 个月", lambda m: m not in (1, 11))):
        xs = [v for d in days if f(int(d[5:7])) for v in [sum(byd[d]) / len(byd[d])]]
        mm, t, n = tstat(xs)
        sd = math.sqrt(sum((x - mm) ** 2 for x in xs) / (n - 1))
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ %-28s n=%-5d 每笔 %+.4f%% · t=%+.2f · IR=%.2f %s"
              % (lab, n, mm * LEV * 100, t, mm / sd * math.sqrt(244), vd))
    print()
    # ══ ③ 保证金上调的影响（⚠️ 资金占用）
    print("  ── ⭐⭐ 保证金上调的资金成本（⚠ 18% → 22%）──")
    for marg in (0.18, 0.22, 0.25):
        # ⚠️ 名义不变 ⇒ 收益不变 · 但【可用资金】减少 ⇒ 机会成本
        print("     ⭐ 保证金 %-5.0f%% ⇒ 每 100 万名义占用 **%.0f 万**（⚠️ 比 18%% 多 **%.0f 万**）"
              % (marg * 100, marg * 100, (marg - 0.18) * 100))
    print("     ⚠️ 而 ⚠️ **收益按名义算不变** ⇒ ⭐ **保证金上调【不直接吃收益】**")
    print("     ⚠️ 但 ⚠️ **它降低【可用资金】⇒ ⚠️ 提高强制平仓风险**（⚠️ 若权益下跌）")
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【交割月候选显著更差】⇒ ⭐ **需过滤**（⚠️ 但我此前测过'不剔'）")
    print("     ⛔ 若【无差异】⇒ ⛔ **不需过滤**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **用【自然月】代理交割月**（⚠️ 主连无合约标记 ⇒ 近似）")
    print("     ② ⚠ **保证金上调不改变名义收益**（⚠️ 只改资金占用）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
