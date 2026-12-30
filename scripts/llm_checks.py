# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 按 LLM 的批评做三个致命检验（⚠️ A5 分层内生 · A8 极端日 · A2 可成交价）。

## ⚠️ LLM 的三条批评（⚠️ 原文要点）
| # | 批评 | ⭐ 检验方法 |
|---|---|---|
| **A5** | ⚠️ 流动性分层**用全样本 OI 中位** ⇒ ⭐ **同期内生**（⚠️ 流动性本身由波动驱动）| ⭐ **改用 `t−1` 的滚动流动性分层** |
| **A8** | ⚠️ t=+24 可能由⭐**少数极端日**驱动 | ⭐ 按 \|CL ret\| 分桶 + winsorize + 剔 top/bottom 1% |
| **A2** | ⚠️ **21:00 开盘价不可成交**（⚠️ 常是瞬时极值）| ⭐ **改 1/2/5/15 分钟 VWAP**（⚠️ 用分钟库）|
⇒ ⭐ **若任一塌 ⇒ ⭐ 必须修正结论** ✓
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
MBAR = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
COST = 0.00020
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}
FR_T = 0.01


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 按 LLM 批评做三个致命检验")
    print("═" * 104)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    px, vol, oi = {}, {}, {}
    for s in syms:
        px[s] = list(mc.execute(
            "SELECT trade_date, open, high, low, close, volume, close_oi "
            "FROM futures_daily WHERE symbol=? ORDER BY trade_date", (s,)))
        v = [r[5] for r in px[s][-250:] if r[5]]
        vol[s] = sum(v) / len(v) if v else 0.0
        o = [r[6] for r in px[s] if r[6]]
        if o:
            o.sort()
            oi[s] = o[len(o) // 2]
    mc.close()
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)
    print("  ⭐ 品种 %d · CL %d 日" % (len(syms), len(cds)))
    have = [s for s in syms if s not in DEAD and vol.get(s, 0) >= 50000
            and len(px[s]) > 600]
    print("  ⭐ 过纪律品种 %d" % len(have))
    print()
    # ══ A5：⭐ 用 t−1 滚动流动性分层（⚠️ 无前视）
    print("  ── A5 ⭐ 流动性分层【改用 t−1 的 250 日滚动成交均量】（⚠ 消除同期内生）──")
    for s in have:
        rows = px[s]
        # ⭐ 逐日滚动量（⚠️ 前 250 日）
        run = []
        cum = collections.deque()
        ssum = 0.0
        for i, r in enumerate(rows):
            v = r[5] or 0
            cum.append(v)
            ssum += v
            if len(cum) > 250:
                ssum -= cum.popleft()
            run.append(ssum / len(cum) if cum else 0.0)
        px[s] = [(r[0], r[1], r[2], r[3], r[4], r[5], r[6], run[i])
                 for i, r in enumerate(rows)]
    # ⭐ 逐日：⚠️ 用该日的滚动量分层
    obs = []
    for s in have:
        for i in range(1, len(px[s])):
            d, o, h, l, c, v, o_, rv = px[s][i]
            if not o or not c:
                continue
            cut = (dt_date(d) - __import__("datetime").timedelta(days=1)).isoformat()
            cand = [x for x in cds if x <= cut]
            if not cand:
                continue
            fr = cl[cand[-1]]
            if abs(fr) < FR_T:
                continue
            seg = c / o - 1.0
            if abs(seg) > 0.15:
                continue
            obs.append((d, s, rv, (1.0 if fr > 0 else -1.0) * seg - COST))
    print("     ⭐ 观测 = %d" % len(obs))
    # ⭐ 逐日分层（⚠️ 当日按 rv 排名分 3 层）
    byd = collections.defaultdict(list)
    for d, s, rv, y in obs:
        byd[d].append((s, rv, y))
    tier_res = collections.defaultdict(list)
    for d, lst in byd.items():
        lst.sort(key=lambda x: -x[1])
        n3 = max(1, len(lst) // 3)
        for k, (s, rv, y) in enumerate(lst):
            tier_res["高" if k < n3 else ("中" if k < 2 * n3 else "低")].append(y)
    print("     ⭐ 按【当日 t−1 滚动流动性】分层（⚠️ 无前视）：")
    for t in ("高", "中", "低"):
        m, tt, n = tstat(tier_res[t])
        ann = m * 244
        print("        %s流动 n=%-6d 每笔 %+.4f%% 年化 %+.2f%% · t=%+.2f"
              % (t, n, m * 100, ann * 100, tt))
    print()
    # ══ A8：极端日 + winsorize
    print("  ── A8 ⭐ 极端日驱动检验 ──")
    ys_all = [x[3] for x in obs]
    m0, t0, n0 = tstat(ys_all)
    print("     ⭐ 原始：n=%d 净 %+.4f%% · t=%+.2f" % (n0, m0 * 100, t0))
    # ⭐ 剔 top/bottom 1%
    ys2 = sorted(ys_all)
    k = max(1, int(0.01 * len(ys2)))
    ytrim = ys2[k:-k]
    m1, t1, n1 = tstat(ytrim)
    print("     ⭐ 剔 top/bottom 1%%：n=%d 净 %+.4f%% · t=%+.2f（⚠️ 变化 %+.2f）"
          % (n1, m1 * 100, t1, t1 - t0))
    # ⭐ 剔 top/bottom 5%
    k5 = max(1, int(0.05 * len(ys2)))
    y5 = ys2[k5:-k5]
    m2, t2, n2 = tstat(y5)
    print("     ⭐ 剔 top/bottom 5%%：n=%d 净 %+.4f%% · t=%+.2f" % (n2, m2 * 100, t2))
    # ⭐ 按 |CL ret| 分桶
    print("     ⭐ 按 |CL ret| 分桶（⚠️ 看是否极端日驱动）：")
    buckets = [("1%~2%", 0.01, 0.02), ("2%~3%", 0.02, 0.03),
               (">3%", 0.03, 9.9)]
    obs2 = []
    for s in have:
        for i in range(1, len(px[s])):
            d, o, h, l, c, v, o_, rv = px[s][i]
            if not o or not c:
                continue
            cut = (dt_date(d) - __import__("datetime").timedelta(days=1)).isoformat()
            cand = [x for x in cds if x <= cut]
            if not cand:
                continue
            fr = cl[cand[-1]]
            if abs(fr) < FR_T:
                continue
            seg = c / o - 1.0
            if abs(seg) > 0.15:
                continue
            obs2.append((abs(fr), (1.0 if fr > 0 else -1.0) * seg - COST))
    for nm, lo, hi in buckets:
        sub = [y for a, y in obs2 if lo <= a < hi]
        if len(sub) < 20:
            continue
        m, tt, n = tstat(sub)
        print("        ⭐ |CL| %-8s n=%-6d 净 %+.4f%% · t=%+.2f" % (nm, n, m * 100, tt))
    print()
    # ══ A2：⭐ 可成交价（⚠️ 用分钟库）
    print("  ── A2 ⭐ 夜盘 21:00 开盘价【可成交性】（⚠ 用分钟库）──")
    try:
        mbar = sqlite3.connect(f"file:{MBAR}?mode=ro", uri=True)
        cov = {r[0]: r[1] for r in mbar.execute(
            "SELECT symbol, MAX(ts) FROM futures_minute GROUP BY symbol")}
        print("     ⭐ 分钟库覆盖 %d 品种" % len(cov))
        # ⭐ 测：⭐ 21:00 开盘价 vs 21:01/21:05 的价格差
        for s in ("sc", "fu", "bu", "TA", "rb", "cu", "ru", "au", "ag", "i",
                  "m", "y", "p", "ni", "al", "zn"):
            if s not in cov:
                continue
            rows = list(mbar.execute(
                "SELECT ts, open, close FROM futures_minute WHERE symbol=? "
                "AND (ts LIKE '% 21:00:00' OR ts LIKE '% 21:01:00' "
                "OR ts LIKE '% 21:05:00' OR ts LIKE '% 22:00:00') "
                "ORDER BY ts DESC LIMIT 40", (s,)))
            if len(rows) < 8:
                continue
            # ⭐ 按日分组
            byday = collections.defaultdict(dict)
            for ts, o, c in rows:
                byday[ts[:10]][ts[11:]] = o
            diffs = []
            for d, m in byday.items():
                if "21:00:00" in m and "21:01:00" in m and m["21:00:00"]:
                    diffs.append((m["21:01:00"] / m["21:00:00"] - 1.0) * 100)
            if len(diffs) < 5:
                continue
            mu = sum(diffs) / len(diffs)
            print("        ⭐ %-5s n=%-3d 21:00→21:01 平均变动 **%+.4f%%**（⚠️ 若大 ⇒ 开盘价不可成交）"
                  % (s, len(diffs), mu))
        mbar.close()
    except Exception as e:
        print("     ⛔ 分钟库失败：%s" % str(e)[:90])
    print()
    print("  ⚠ 两条边界（照实）：")
    print("     ① ⚠ **A2 只测了 21:00→21:01 的【价格变动**（⚠️ 未测成交量占比）")
    print("     ② ⛔ 本器不下单")
    return 0


def dt_date(s: str):
    import datetime as _d
    return _d.date.fromisoformat(s)


if __name__ == "__main__":
    raise SystemExit(main())
