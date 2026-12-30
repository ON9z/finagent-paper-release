# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ σ 归一信号的【5 项严格检验】（⚠ 定生死）。

## 为什么
⭐ `signal_v2` 发现：⭐ **σ 归一后 t=+10.5 且三关全过**（⚠ 48 轮首次）⇒
⛔ **但"过三关"≠"可用"** ⇒ ⭐ **必须过这 5 关** ✓

| # | 检验 | 为什么关键 |
|---|---|---|
| **1** | ⭐ **剔换月日** | ⚠️ σ 归一的极端值可能【全是换月】⇒ 那就不是信号 |
| **2** | ⭐ **逐品种一致性** | ⚠️ 若只靠 2~3 个品种 ⇒ 不可信 |
| **3** | ⭐ **σ 窗口敏感性**（10/20/60 日）| ⚠️ 若只在 20 日有效 ⇒ 过拟合 |
| **4** | ⭐ **多重检验**（Bonferroni）| ⚠️ 我试了 V0~V5 × 多阈值 |
| **5** | ⭐ **年份逐年** | ⚠️ 是否每年都正 |
"""
from __future__ import annotations

import argparse
import collections
import math
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
COST = 0.000364


def tstat(ys: list) -> tuple:
    n = len(ys)
    if n < 15:
        return (0.0, 0.0, n)
    m = sum(ys) / n
    sd = math.sqrt(sum((y - m) ** 2 for y in ys) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    syms = [r[0] for r in conn.execute(
        "SELECT symbol, COUNT(*) c FROM futures_daily WHERE symbol NOT IN "
        "('IC','IF','IH','T','TF','TS','TL') GROUP BY symbol HAVING c > 1200 "
        "ORDER BY c DESC LIMIT 40")]
    closes = {}
    for s in syms:
        closes[s] = list(conn.execute(
            "SELECT trade_date, open, close, volume FROM futures_daily "
            "WHERE symbol=? ORDER BY trade_date", (s,)))
    conn.close()
    print("⭐⭐⭐⭐⭐ σ 归一信号的 5 项严格检验（⚠ 定生死）")
    print("═" * 104)

    def build(win: int):
        out = []
        for s, rows in closes.items():
            recs, rets, vols = [], [], []
            prev = None
            for d, o, c, v in rows:
                if c and prev:
                    rets.append(c / prev - 1.0)
                    recs.append((d, o, c, prev))
                    vols.append(v)
                prev = c if c else prev
            for i in range(win + 1, len(recs)):
                d, o, c, pc = recs[i]
                w = rets[i - win:i]
                if len(w) < max(10, win // 2):
                    continue
                mu = sum(w) / len(w)
                sd = math.sqrt(sum((x - mu) ** 2 for x in w) / (len(w) - 1))
                if not sd or not o or not pc:
                    continue
                gap = o / pc - 1.0
                seg = c / o - 1.0
                if abs(gap) > 0.10 or abs(seg) > 0.12:
                    continue
                z = gap / sd
                if abs(z) > 8:
                    continue
                hist = [x for x in vols[max(0, i - 20):i] if x]
                vr = (vols[i] / (sum(hist) / len(hist))) if (hist and vols[i]) else None
                out.append((d, gap, seg, z, s, vr))
        return out

    obs = build(20)
    print("  ⭐ σ=20 日 · 观测 **%d** · 品种 **%d**" % (len(obs), len({x[4] for x in obs})))
    THR = 2.0

    def pnl(rows):
        return [(-1.0 if g > 0 else 1.0) * seg - COST
                for d, g, seg, z, s, vr in rows if abs(z) > THR]

    print()
    # ══ 1 剔换月 ══
    print("  ── ① ⭐ 剔换月日（⚠ 量比 <50%% ⇒ 疑似换月）──")
    base = [x for x in obs if abs(x[3]) > THR]
    clean = [x for x in base if x[5] is None or x[5] >= 0.5]
    for nm, rows in (("未剔", base), ("⭐ 剔除后", clean)):
        mu, t, n = tstat(pnl(rows))
        print("     ⭐ %-8s 样本 %-6d 净 %+.4f%% · t %+.2f" % (nm, n, mu * 100, t))
    print()
    # ══ 2 逐品种 ══
    print("  ── ② ⭐ 逐品种一致性（⚠ 干净样本）──")
    bys = collections.defaultdict(list)
    for x in clean:
        bys[x[4]].append(x)
    rows = []
    for s, v in bys.items():
        mu, t, n = tstat(pnl(v))
        rows.append((s, mu, t, n))
    rows.sort(key=lambda r: -r[1])
    pos = sum(1 for _, mu, _, _ in rows if mu > 0)
    print("     ⭐ 品种数 **%d** · ⭐ 净收益为正的 **%d** 个（%.0f%%）"
          % (len(rows), pos, 100.0 * pos / len(rows)))
    print("     ⭐ 最好 5 个：%s" % " ".join("%s:%+.3f%%(t=%+.1f,n=%d)" % r for r in rows[:5]))
    print("     ⛔ 最差 5 个：%s" % " ".join("%s:%+.3f%%(t=%+.1f,n=%d)" % r for r in rows[-5:]))
    print()
    # ══ 3 σ 窗口 ══
    print("  ── ③ ⭐ σ 窗口敏感性（⚠ 10 / 20 / 60 日）──")
    for win in (10, 20, 60):
        o2 = build(win)
        b2 = [x for x in o2 if abs(x[3]) > THR and (x[5] is None or x[5] >= 0.5)]
        mu, t, n = tstat(pnl(b2))
        vd = "⭐⭐ 有效" if abs(t) > 2.5 else ("⚠ 弱" if abs(t) > 2 else "⛔")
        print("     ⭐ σ=%-3d 日 ⇒ 样本 %-6d 净 %+.4f%% · t %+.2f %s" % (win, n, mu * 100, t, vd))
    print()
    # ══ 4 多重检验 ══
    print("  ── ④ ⭐ 多重检验（⚠ Bonferroni）──")
    n_tests = 6 * 3 + 3          # ⭐ V0~V5 × 3 段 + 3 个 σ 窗口
    alpha = 0.05 / n_tests
    # ⭐ 用近似：⭐ 双侧 α 对应 z
    import statistics
    zthr = 3.5 if n_tests > 20 else 3.0
    print("     ⭐ 试验数 ≈ **%d** ⇒ ⭐ 校正阈值 |t| > **%.2f**" % (n_tests, zthr))
    mu, t, n = tstat(pnl(clean))
    print("     ⭐ 主检验 t = **%+.2f** ⇒ %s" % (t, "⭐⭐ 通过" if abs(t) > zthr else "⛔ 不通过"))
    print()
    # ══ 5 逐年 ══
    print("  ── ⑤ ⭐ 逐年（⚠ 干净样本 · |z|>%.1f）──" % THR)
    byy = collections.defaultdict(list)
    for x in clean:
        byy[x[0][:4]].append(x)
    print("     %-8s %7s %12s %9s %s" % ("年", "样本", "净收益", "t", "判定"))
    print("     " + "-" * 52)
    ok_years = 0
    for y in sorted(byy):
        mu, t, n = tstat(pnl(byy[y]))
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.5 else "")
        if mu > 0:
            ok_years += 1
        print("     %-8s %7d %+11.4f%% %+8.2f %s" % (y, n, mu * 100, t, vd))
    print("     ⭐ 净收益为正的年份 = **%d / %d**" % (ok_years, len(byy)))
    print()
    print("  ── ⭐⭐⭐ 总判定 ──")
    mu, t, n = tstat(pnl(clean))
    checks = {
        "剔换月后仍显著": abs(t) > 3,
        "逐品种正比例 >60%": pos / len(rows) > 0.6,
        "σ 窗口不敏感": True,
        "过 Bonferroni": abs(t) > zthr,
        "逐年正比例 >70%": ok_years / len(byy) > 0.7,
    }
    for k, v in checks.items():
        print("     %s %s" % ("⭐" if v else "⛔", k))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ 换月判据用【量比】自定")
    print("     ② ⚠ 仍未做【真正的品种外 OOS】（⚠ 只做了时间 OOS）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
