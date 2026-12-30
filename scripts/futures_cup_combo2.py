# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 双因子融合：⭐ 跳空反转 + 日内反转（⚠ 时点兼容 · 权重扫描）。

## 为什么（⚠ 用户的洞察）
⭐ **单因子很难全能**（⚠ 某方面强、某方面差）⇒ ⭐ **需要融合/权重配置** ✓
⭐ **关键：两个因子的时点【兼容】**
```
⭐ 日内反转信号 = close(d−1)/open(d−1) − 1   ⇒ 15:00(d−1) 已知
⭐ 跳空反转信号 = open(d)/close(d−1) − 1     ⇒ 21:00(d) 已知
⇒ ⭐⭐ **两者都在 21:00(d) 可得 ⇒ 可融合** ✓
```
⚠️ **且两者看的段【不同】**：
| 因子 | 看哪一段 | 预测哪一段 |
|---|---|---|
| 跳空反转 | 15:00(d−1) → 21:00(d) | 21:00(d) → 15:00(d) |
| 日内反转 | 21:00(d−1) → 15:00(d−1) | 21:00(d) → 15:00(d) |

## ⚠ 本器测什么
| # | 组合方式 |
|---|---|
| **1** | ⭐ **单因子基准**（各自）|
| **2** | ⭐ **一致性**：⭐ 两者同向 ⇒ 做 · 反向 ⇒ 不做 |
| **3** | ⭐ **权重扫描**：⭐ `w·z_gap + (1−w)·z_seg` |
| **4** | ⭐ **composite 分层**（⚠ 看单调性）|
| **5** | ⭐ **近期验证** |
"""
from __future__ import annotations

import argparse
import math
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
EXCL = ("IC", "IF", "IH", "T", "TF", "TS", "TL")
COST = 0.00020        # ⭐ C1 限价档


def st(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, 0)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    syms = [r[0] for r in conn.execute(
        "SELECT symbol, COUNT(*) c FROM futures_daily WHERE symbol NOT IN "
        "('IC','IF','IH','T','TF','TS','TL') GROUP BY symbol HAVING c > 800 "
        "ORDER BY c DESC")]
    syms = [s for s in syms if s not in EXCL]
    print("⭐⭐⭐⭐⭐ 双因子融合：跳空反转 + 日内反转（⚠ 时点兼容）")
    print("═" * 104)
    obs = []
    for s in syms:
        rows = list(conn.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date", (s,)))
        recs, prev = [], None
        for d, o, c in rows:
            if c and prev:
                recs.append((d, o, c, prev))
            prev = c if c else prev
        for i in range(21, len(recs) - 1):
            d, o, c, pc = recs[i]
            nd, no, nc, npc = recs[i + 1]
            if not o or not pc or not no:
                continue
            w = [recs[k][2] / recs[k][3] - 1.0 for k in range(i - 20, i)]
            mu = sum(w) / len(w)
            sd = math.sqrt(sum((x - mu) ** 2 for x in w) / (len(w) - 1))
            if not sd:
                continue
            gap = no / c - 1.0
            if abs(gap) > 0.10:
                continue
            zg = max(-5.0, min(5.0, gap / sd))
            zs = max(-5.0, min(5.0, (c / o - 1.0) / sd))
            seg_nd = nc / no - 1.0
            if abs(seg_nd) > 0.12:
                continue
            obs.append(dict(d=nd, s=s, zg=zg, zs=zs, seg=seg_nd))
    print("  ⭐ 观测 **%d** · 品种 **%d** · 成本档 C1=%.0f bps"
          % (len(obs), len({x["s"] for x in obs}), COST * 10000))
    print()

    def run(sel, sidef):
        ys = [sidef(x) * x["seg"] - COST for x in sel if sidef(x) != 0]
        return st(ys), ys

    print("  ── ① ⭐ 单因子基准 ──")
    print("     %-22s %8s %12s %9s %10s" % ("因子", "数量", "净收益", "t", "胜率"))
    print("     " + "-" * 62)
    for nm, key in (("跳空反转", "zg"), ("日内反转", "zs")):
        for thr in (1.5, 2.5):
            (mu, t, n), ys = run([x for x in obs if abs(x[key]) > thr],
                                 lambda x, k=key: (-1.0 if x[k] > 0 else 1.0))
            win = sum(1 for y in ys if y > 0) / len(ys) if ys else 0
            print("     %-22s %8d %+11.4f%% %+8.2f %9.1f%%"
                  % ("%s |z|>%.1f" % (nm, thr), n, mu * 100, t, win * 100))
    print()
    print("  ── ② ⭐ 一致性过滤（⚠ 两因子同向才做）──")
    for thr in (1.5, 2.5):
        sel = [x for x in obs if abs(x["zg"]) > thr and abs(x["zs"]) > thr]
        agree = [x for x in sel if (x["zg"] > 0) == (x["zs"] > 0)]
        (mu, t, n), ys = run(agree, lambda x: (-1.0 if x["zg"] > 0 else 1.0))
        win = sum(1 for y in ys if y > 0) / len(ys) if ys else 0
        (mu2, t2, n2), _ = run(sel, lambda x: (-1.0 if x["zg"] > 0 else 1.0))
        print("     ⭐ 同向 |z|>%.1f：数量 %-5d 净 **%+.4f%%** · t **%+.2f** · 胜率 %.1f%%"
              % (thr, n, mu * 100, t, win * 100))
        print("        ⚠ 对照（不论同向）：%-5d 净 %+.4f%% · t %+.2f" % (n2, mu2 * 100, t2))
    print()
    print("  ── ③ ⭐⭐ 权重扫描（⚠ composite = w·z_gap + (1−w)·z_seg · 阈 2.0）──")
    print("     %-10s %8s %12s %9s %10s %s" % ("w_gap", "数量", "净收益", "t", "胜率", "判定"))
    print("     " + "-" * 66)
    best = None
    for w in (0.0, 0.25, 0.4, 0.5, 0.6, 0.75, 1.0):
        cf = (lambda x, ww=w: ww * x["zg"] + (1 - ww) * x["zs"])
        sel = [x for x in obs if abs(cf(x)) > 2.0]
        (mu, t, n), ys = run(sel, lambda x, f=cf: (-1.0 if f(x) > 0 else 1.0))
        win = sum(1 for y in ys if y > 0) / len(ys) if ys else 0
        vd = "⭐⭐" if t > 2.5 else ("⚠" if t > 1.5 else "⛔")
        print("     %-10.2f %8d %+11.4f%% %+8.2f %9.1f%% %s" % (w, n, mu * 100, t, win * 100, vd))
        if best is None or t > best[2]:
            best = (w, mu, t, n)
    print("     ⭐ **最优 w_gap = %.2f**（⚠ 按 t 最大）" % best[0])
    print()
    w = best[0]
    cf = (lambda x: w * x["zg"] + (1 - w) * x["zs"])
    print("  ── ④ ⭐ composite 分层（⚠ w_gap=%.2f）──" % w)
    sc = sorted(obs, key=cf)
    q = len(sc) // 5
    print("     %-14s %8s %12s %9s %10s" % ("分位", "数量", "净收益", "t", "胜率"))
    print("     " + "-" * 58)
    for k in range(5):
        seg = sc[k * q:(k + 1) * q] if k < 4 else sc[4 * q:]
        ys = [(-1.0 if cf(x) > 0 else 1.0) * x["seg"] - COST for x in seg]
        mu, t, n = st(ys)
        win = sum(1 for y in ys if y > 0) / len(ys)
        print("     %-14s %8d %+11.4f%% %+8.2f %9.1f%%"
              % ("第 %d 分位" % (k + 1), n, mu * 100, t, win * 100))
    print()
    print("  ── ⑤ ⭐⭐ 近期验证（⚠ 2025-01 起）──")
    rec = [x for x in obs if x["d"] >= "2025-01-01"]
    for nm, key in (("跳空反转", "zg"), ("日内反转", "zs")):
        (mu, t, n), _ = run([x for x in rec if abs(x[key]) > 2.5],
                            lambda x, k=key: (-1.0 if x[k] > 0 else 1.0))
        print("     %-16s 数量 %-5d 净 %+.4f%% · t **%+.2f**" % (nm, n, mu * 100, t))
    sel = [x for x in rec if abs(cf(x)) > 2.0]
    (mu, t, n), _ = run(sel, lambda x: (-1.0 if cf(x) > 0 else 1.0))
    print("     ⭐ **composite**   数量 %-5d 净 **%+.4f%%** · t **%+.2f**" % (n, mu * 100, t))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **权重是在同一批数据上选的** ⇒ ⚠ 有过拟合风险 ⇒ ⭐ 必须做 OOS")
    print("     ② ⚠ **两因子可能非独立**（⚠ 都含日内信息）")
    print("     ③ ⛔ 本器不下单")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
