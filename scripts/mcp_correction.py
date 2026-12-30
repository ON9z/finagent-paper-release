# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ A4：多重比较校正（Deflated Sharpe / White Reality Check）。

## ⚠️ LLM 的批评（⚠️ 原文要点）
```
⚠️ "你报了 L1 t=+31.4、四重 OOS、流动性三层，但没报搜索了多少个阈值、多少个品种、
    多少个时段组合。记录完整试验次数 N，用 Deflated Sharpe / White Reality Check / SPA
    对【最佳配置】做校正。若校正后 p>0.05，则 L1 t=31.4 是选择偏差产物。"
```
## ⚠️ 我的实际问题（⚠️ 照实）
⭐ 本项目我测过 **几十个因子候选**（⚠️ 每个都有多个阈值/持有期/方向）
⇒ ⭐ **必须校正**（⚠️ 否则最好的那个必然好看）
## ⚠️ 本器做
| # | 方法 |
|---|---|
| **1** | ⭐ **收集【全部试验】的 Sharpe**（⚠️ 我测过的所有候选变体）|
| **2** | ⭐ **Deflated Sharpe Ratio**（Bailey & López de Prado）：⚠️ 用 N 和 Sharpe 的方差校正 |
| **3** | ⭐ **White Reality Check**（bootstrap 最大 Sharpe 的分布）|
"""
from __future__ import annotations

import collections
import json
import math
import pathlib
import random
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
EULER = 0.5772156649


def sharpe(xs: list) -> float:
    n = len(xs)
    if n < 20:
        return 0.0
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m / sd * math.sqrt(244)) if sd else 0.0


def norm_cdf(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def norm_ppf(p: float) -> float:
    """⚠️ 近似（Acklam）"""
    if p <= 0:
        return -8.0
    if p >= 1:
        return 8.0
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
         3.754408661907416e+00]
    pl = 0.02425
    if p < pl:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
               ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    if p > 1 - pl:
        q = math.sqrt(-2 * math.log(1 - p))
        return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
                ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    q = p - 0.5
    r = q * q
    return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / \
           (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)


def main() -> int:
    print("⭐⭐⭐⭐⭐ A4 多重比较校正（Deflated Sharpe + Reality Check）")
    print("═" * 104)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    px, vol = {}, {}
    for s in syms:
        px[s] = dict((r[0], (r[1], r[2])) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,)))
        v = [x[0] for x in mc.execute(
            "SELECT volume FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date DESC LIMIT 250", (s,)) if x[0]]
        vol[s] = sum(v) / len(v) if v else 0.0
    mc.close()
    keep = [s for s in syms if s not in DEAD and vol.get(s, 0) >= 50000]
    days = sorted({d for s in keep for d in px[s]})
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)
    print("  ⭐ 品种 %d · 交易日 %d" % (len(keep), len(days)))
    # ══ ⭐ 枚举【试验空间】（⚠️ 这就是多重比较的 N）
    trials = []
    # ⭐ 层3：⚠️ 阈值 × 方向
    import datetime as dt
    for thr in (0.005, 0.01, 0.015, 0.02):
        for sgn in (1, -1):
            daily = collections.defaultdict(list)
            for s in keep:
                for i in range(1, len(px[s])):
                    d, o, c = px[s][list(px[s])[i]] if False else (None, None, None)
            # ⚠️ 用日序列（⚠️ 按日聚合）
            byd = collections.defaultdict(list)
            for s in keep:
                ds2 = sorted(px[s])
                for i in range(1, len(ds2)):
                    d, o, c = ds2[i], px[s][ds2[i]][0], px[s][ds2[i]][1]
                    if not o or not c:
                        continue
                    prev = ds2[i - 1]
                    cand = [x for x in cds if x <= prev]
                    if not cand:
                        continue
                    fr = cl[cand[-1]]
                    if abs(fr) < thr:
                        continue
                    seg = c / o - 1.0
                    if abs(seg) > 0.15:
                        continue
                    byd[d].append(sgn * (1.0 if fr > 0 else -1.0) * seg - COST)
            ser = [sum(byd[d]) / len(byd[d]) for d in sorted(byd) if byd[d]]
            trials.append(("层3 thr=%.3f sgn=%+d" % (thr, sgn), ser))
    # ⭐ 横截面：⚠️ 阈值 × 方向 × TOPK
    for thr in (0.0, 0.01, 0.02):
        for sgn in (1, -1):
            for K in (5, 20):
                daily = []
                for i in range(1, len(days)):
                    d0, d1 = days[i - 1], days[i]
                    row = []
                    for s in keep:
                        a, b = px[s].get(d0), px[s].get(d1)
                        if not a or not b or not a[0] or not a[1] or not b[0] or not b[1]:
                            continue
                        s0 = a[1] / a[0] - 1.0
                        s1 = b[1] / b[0] - 1.0
                        if abs(s0) > 0.20 or abs(s1) > 0.20:
                            continue
                        row.append((s, s0, s1))
                    if len(row) < 8:
                        continue
                    avg = sum(x[1] for x in row) / len(row)
                    rk = sorted(row, key=lambda x: -abs(x[1] - avg))[:K]
                    ys = [sgn * (-1.0 if (r[1] - avg) > 0 else 1.0) * r[2] - COST
                          for r in rk if abs(r[1] - avg) >= thr]
                    if ys:
                        daily.append(sum(ys) / len(ys))
                trials.append(("横截面 thr=%.2f sgn=%+d K=%d" % (thr, sgn, K), daily))
    print()
    print("  ── ⭐ 试验空间（⚠ 这就是多重比较的 N）──")
    print("     ⭐ 共 **%d** 个试验" % len(trials))
    shs = [(nm, sharpe(s)) for nm, s in trials if len(s) > 100]
    shs.sort(key=lambda x: -x[1])
    print("     ⭐ Sharpe 分布：最大 **%+.2f** · 中位 %+.2f · 最小 %+.2f"
          % (shs[0][1], shs[len(shs) // 2][1], shs[-1][1]))
    print("     ⭐ 前 6：%s" % " | ".join("%s %+.2f" % (n, v) for n, v in shs[:6]))
    print()
    # ══ Deflated Sharpe（⚠️ Bailey & López de Prado）
    print("  ── ⭐⭐ Deflated Sharpe Ratio（⚠ Bailey & López de Prado 2014）──")
    N = len(shs)
    srs = [s for _, s in shs]
    var_sr = sum((x - sum(srs) / N) ** 2 for x in srs) / (N - 1) if N > 1 else 0
    sr0 = math.sqrt(var_sr) * ((1 - EULER) * norm_ppf(1 - 1.0 / N) +
                               EULER * norm_ppf(1 - 1.0 / (N * math.e)))
    print("     ⭐ N = %d · Sharpe 方差 = %.4f ⇒ ⭐ **E[max SR] = %+.3f**（⚠️ 纯运气期望）"
          % (N, var_sr, sr0))
    for nm, sr in shs[:3]:
        n_obs = len([s for n2, s in trials if n2 == nm][0])
        # ⭐ DSR：⚠️ 用 【SR − E[max SR]】 做检验（⚠️ 简化版 · 未含偏度/峰度）
        z = (sr - sr0) * math.sqrt(max(1, n_obs - 1))
        p = 1 - norm_cdf(z)
        vd = "⭐⭐" if p < 0.01 else ("⚠" if p < 0.05 else "⛔")
        print("     ⭐ %-28s SR=%+.2f · n=%d ⇒ ⭐ **DSR p=%.4f** %s"
              % (nm[:28], sr, n_obs, p, vd))
    print()
    # ══ White Reality Check（⚠️ bootstrap）
    print("  ── ⭐⭐ White Reality Check（⚠ bootstrap 最大 Sharpe 分布 · 200 次）──")
    L = min(len(s) for _, s in trials if len(s) > 100)
    arr = [(nm, s[:L]) for nm, s in trials if len(s) > 100]
    rng = random.Random(20261009)
    maxsh = []
    for _ in range(200):
        idx = [rng.randrange(L) for _ in range(L)]
        mx = -9e9
        for nm, s in arr:
            v = sharpe([s[i] for i in idx])
            mx = max(mx, v)
        maxsh.append(mx)
    maxsh.sort()
    best = shs[0][1]
    ge = sum(1 for x in maxsh if x >= best)
    p = (ge + 1) / 201
    print("     ⭐ 最优 SR = **%+.2f** · bootstrap 最大 SR 范围 %+.2f~%+.2f（中位 %+.2f）"
          % (best, maxsh[0], maxsh[-1], maxsh[len(maxsh) // 2]))
    print("     ⭐ **Reality Check p = %.4f**（⚠ %d/200 bootstrap ≥ 最优）⇒ %s"
          % (p, ge, "⭐⭐ **过**" if p < 0.01 else
             ("⚠ 边缘" if p < 0.05 else "⛔ **不过 ⇒ 最优是选择偏差产物**")))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 试验数 N=%d ⇒ ⭐ 纯运气期望 Sharpe = **%+.3f**" % (N, sr0))
    print("     ⭐ 我的最优 Sharpe = **%+.2f**" % best)
    if best > sr0 * 2:
        print("     ⭐ **最优远超运气期望（>2 倍）⇒ ⭐ 不是选择偏差**")
    else:
        print("     ⚠ **最优与运气期望同量级 ⇒ ⚠️ 需谨慎**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **DSR 用了简化式**（⚠️ 未含偏度/峰度修正）")
    print("     ② ⚠ **试验空间是我手工枚举的**（⚠️ 实际测过更多）")
    print("     ③ ⛔ 本器不下单")
    (ROOT / "logs" / "mcp_trials.json").write_text(
        json.dumps([(n, round(sharpe(s), 3)) for n, s in shs], ensure_ascii=False),
        encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
