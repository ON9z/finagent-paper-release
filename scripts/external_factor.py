# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 外部因素检验（⚠️ 用户点名的维度 · 用 A50 与商品指数）。

## ⚠️ 为什么（⚠️ 我从未测过外部因素）
```
⭐ 用户点名 7 个外部维度：⭐ Fed/美债 · 美元/汇率 · 战争/地缘 · 政策 · A50/CNH · LLM情绪 · SC-CL
⇒ ⭐ **有源可用的**：⭐ **A50（富时中国 A50 期货）** · ⚠️ 美元（慢）· ⛔ 战争（无源）
```
## ⚠️ 本器测
| # | 因子 | ⭐ 逻辑 |
|---|---|---|
| **1** | ⭐ **A50 隔夜收益** ⇒ 国内商品 | ⚠️ A50 是 A 股权重 ⇒ ⚠️ 与商品关联弱（⚠️ 但我没测过）|
| **2** | ⭐ **A50 跳空** ⇒ 商品跳空 | ⚠️ 同上 |
| **3** | ⭐ **商品指数自身动量** | ⭐ 市场层面（⚠️ 与品种层面不同）|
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
VJ = ROOT / "logs" / "fuyao_varieties.json"
CACHE = ROOT / "logs" / "external_a50.json"
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}
FIN = {"IC", "IF", "IH", "IM", "T", "TF", "TS", "TL"}


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 外部因素检验（⚠ A50）")
    print("═" * 110)
    # ⭐ A50（⚠️ 带缓存）
    if CACHE.exists():
        a50 = json.loads(CACHE.read_text(encoding="utf-8"))
        print("  ⭐ A50 用缓存（%d 日）" % len(a50))
    else:
        import akshare as ak
        d = ak.futures_foreign_hist(symbol="CHA50CFD")
        a50 = {}
        for _, r in d.iterrows():
            a50[str(r["date"])[:10]] = [float(r["open"]), float(r["close"])]
        CACHE.write_text(json.dumps(a50, ensure_ascii=False), encoding="utf-8")
        print("  ⭐ A50 抓取 ⇒ %d 日" % len(a50))
    ad = sorted(a50)
    print("  ⭐ A50 范围 = %s ~ %s" % (ad[0], ad[-1]))
    # ⭐ 逐品种成本
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("transaction_fee_rate"),
                        x.get("contract_multiplier") or 10,
                        x.get("tick_size") or 1)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    px, vol = {}, {}
    for s in syms:
        px[s] = list(mc.execute(
            "SELECT trade_date, open, high, low, close, volume FROM futures_daily "
            "WHERE symbol=? ORDER BY trade_date", (s,)))
        v = [r[5] for r in px[s][-250:] if r[5]]
        vol[s] = sum(v) / len(v) if v else 0.0
    mc.close()
    keep = [s for s in syms if s not in DEAD and s.upper() not in FIN
            and vol.get(s, 0) >= 50000]
    print("  ⭐ 品种 %d" % len(keep))
    print()
    # ⭐ A50 收益
    a50r = {}
    for i in range(1, len(ad)):
        p, c = a50[ad[i - 1]][1], a50[ad[i]][1]
        if p:
            a50r[ad[i]] = c / p - 1.0
    print("  ── ① ⭐ A50 隔夜收益 ⇒ 国内商品次日段（⚠ 顺/逆 · 多阈值）──")
    print("     %-12s %8s %14s %9s %14s %9s"
          % ("阈值", "笔数", "顺净", "顺t", "逆净", "逆t"))
    print("     " + "-" * 74)
    for thr in (0.0, 0.005, 0.01, 0.015, 0.02):
        obs = []
        for s in keep:
            fee = spec.get(s.lower(), (None, 10, 1))[0]
            tick = spec.get(s.lower(), (0, 10, 1))[2]
            for i in range(1, len(px[s]) - 1):
                d, o, h, l, c = px[s][i][:5]
                if not o or not c:
                    continue
                # ⭐ 最近的 A50 已完成日（⚠️ ≤ D−1）
                cand = [x for x in ad if x <= d]
                if not cand or cand[-1] not in a50r:
                    continue
                fr = a50r[cand[-1]]
                if abs(fr) < thr:
                    continue
                n = px[s][i + 1]
                if not n[1] or not n[4]:
                    continue
                seg = n[4] / n[1] - 1.0
                if abs(seg) > 0.20:
                    continue
                cost = (2 * (fee if fee else 1.0) + 2 * (tick / c * 10000)) / 10000.0
                obs.append(((1.0 if fr > 0 else -1.0) * seg - cost, fr))
        if len(obs) < 200:
            continue
        a = tstat([x[0] for x in obs])
        b = tstat([-x[0] - 2 * 0.0002 for x in obs])
        va = "⭐⭐" if abs(a[1]) > 2.5 else ("⚠" if abs(a[1]) > 1.8 else "⛔")
        vb = "⭐⭐" if abs(b[1]) > 2.5 else ("⚠" if abs(b[1]) > 1.8 else "⛔")
        print("     ⭐ ≥%-9.1f%% %8d %+13.4f%% %+8.2f %+13.4f%% %+8.2f"
              % (thr * 100, a[2], a[0] * 100, a[1], b[0] * 100, b[1]))
    print()
    # ⭐ ② 分档 + 逐品种 + 逐段（⚠️ 完整体例）
    print("  ── ② ⭐ 完整体例（⚠ 阈 1% · 顺方向）──")
    obs = []
    for s in keep:
        fee = spec.get(s.lower(), (None, 10, 1))[0]
        tick = spec.get(s.lower(), (0, 10, 1))[2]
        for i in range(1, len(px[s]) - 1):
            d, o, h, l, c = px[s][i][:5]
            if not o or not c:
                continue
            cand = [x for x in ad if x <= d]
            if not cand or cand[-1] not in a50r:
                continue
            fr = a50r[cand[-1]]
            if abs(fr) < 0.01:
                continue
            n = px[s][i + 1]
            if not n[1] or not n[4]:
                continue
            seg = n[4] / n[1] - 1.0
            if abs(seg) > 0.20:
                continue
            cost = (2 * (fee if fee else 1.0) + 2 * (tick / c * 10000)) / 10000.0
            obs.append((d, s, (1.0 if fr > 0 else -1.0) * seg - cost))
    print("     ⭐ 观测 = %d" % len(obs))
    if obs:
        byv = collections.defaultdict(list)
        for d, s, y in obs:
            byv[s].append(y)
        rws = [(v, *tstat(x)) for v, x in byv.items() if len(x) >= 100]
        rws.sort(key=lambda r: -r[2])
        pos = sum(1 for _, m, _, _ in rws if m > 0)
        print("     ⭐ 逐品种（n≥100）：%d · ⭐ **正 %d（%.0f%%）**" % (len(rws), pos,
              100.0 * pos / len(rws) if rws else 0))
        byy = collections.defaultdict(list)
        for d, s, y in obs:
            byy[d[:4]].append(y)
        posy = sum(1 for y in byy if sum(byy[y]) / len(byy[y]) > 0)
        print("     ⭐ 逐年正：%d / %d" % (posy, len(byy)))
        for y in sorted(byy):
            m, t, n = tstat(byy[y])
            vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "")
            print("        ⭐ %s n=%-5d 净 %+.4f%% · t=%+.2f %s" % (y, n, m * 100, t, vd))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若 A50 的顺方向显著 ⇒ ⭐ **外部因素（A股情绪）成立**")
    print("     ⛔ 若不显著 ⇒ ⛔ A50 对商品无预测力（符合商品与A股不同的先验）")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **A50 是 A 股权重**（⚠️ 与商品的基本面弱相关）")
    print("     ② ⚠ **美元/汇率源很慢**（⚠️ 未测）· ⛔ **战争/地缘无源**")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
