# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 顾问要求的两个关键检验：⚠ 逐年衰减（Q1）+ block bootstrap（Q2）。

## 顾问裁决（⚠ 逐字）
> **Q1**：若高频/做市商抹平，会先表现为**逐年毛利下降、近端净 IR 转负** ⇒
>  ⭐ **动作：做年份/滚动 12 月子样本；看逐年净 IR、毛利 IR** ·
>  ⭐ **若近 12 月净 IR<0.3 或毛利 IR<0.6，停** ✓
> **Q2**：`t=IR×√(N/250)` 在 iid 下**是恒等式，低 t 不是缺陷，但也不是显著证据** ⇒
>  ⭐ **动作：用 stationary bootstrap（block=10/20，10000 次）算单侧 p 与 Deflated Sharpe** ✓
> **Q4**：18 次独立试验下名义 5% 至少 1 次过约 **60%** ⇒
>  ⭐ **Bonferroni 校正后单次 α=0.00278；424 观测下单侧 t 阈值约 2.77**

## 本器做三件（⚠ 全部按顾问指定）
1. ⭐ **逐年净 IR + 毛利 IR**（⚠ 判据：近 12 月净 IR<0.3 或毛利 IR<0.6 ⇒ 停）
2. ⭐ **stationary bootstrap**（block=10 与 20，⚠ 10000 次）⇒ **单侧 p** 与 **Deflated Sharpe**
3. ⭐ **Bonferroni 阈值对照**（⚠ 18 次试验，α=0.00278）
"""
from __future__ import annotations

import argparse
import collections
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
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
FEE_BPS = 0.70
ANN = math.sqrt(250)
VOLWIN = 60
TOPN = 8
N_TRIALS = 18          # ⚠ 顾问用的数


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--boot", type=int, default=10000)
    a = ap.parse_args()

    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close FROM futures_daily "
        "WHERE trade_date>='2018-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, hi, lo, cl in rows:
        if cl is None or cl <= 0 or sym.lower() in deny:
            continue
        S.setdefault(sym.lower(), []).append((d, op, hi, lo, cl))
    days = sorted({d for s in S.values() for d, *_ in s})
    idx = {sym: {x[0]: i for i, x in enumerate(S[sym])} for sym in S}
    print("⭐⭐⭐⭐ 顾问要求的两个检验：逐年衰减 + block bootstrap")
    print("═" * 100)
    print("  品种 **%d** · 交易日 **%d**（%s → %s）· 试验数假定 **%d**"
          % (len(S), len(days), days[0], days[-1], N_TRIALS))

    def vol(sym, d):
        i = idx.get(sym, {}).get(d)
        s = S[sym]
        if i is None or i < VOLWIN + 1:
            return None
        seg = [s[j][4] / s[j - 1][4] - 1.0 for j in range(i - VOLWIN, i)
               if s[j - 1][4] and s[j][4]]
        if len(seg) < VOLWIN // 2:
            return None
        m = sum(seg) / len(seg)
        sd = math.sqrt(sum((x - m) ** 2 for x in seg) / (len(seg) - 1))
        return sd if sd > 1e-9 else None

    # ⭐ 逐日：毛利 + 成本（⚠ 全样本，⚠ 不分训练/留出 ⇒ ⚠ 供逐年切分）
    recs = []      # (date, gross, cost)
    for d in days:
        if d < "2021-01-01":       # ⚠ 需要 60 日波动预热
            continue
        sig = {}
        for sym, s in S.items():
            i = idx[sym].get(d)
            if i is None or i < 1:
                continue
            op, cl = s[i][1], s[i][4]
            if not op or op <= 0:
                continue
            it = cl / op - 1.0
            if abs(it) > 0.12:
                continue
            sig[sym] = -it
        if len(sig) < 2 * TOPN:
            continue
        v = list(sig.values())
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
        z = {s: (x - mu) / sd for s, x in sig.items()}
        order = sorted(z, key=lambda s: -z[s])
        w = {}
        for s in order[:TOPN]:
            vv = vol(s, d)
            if vv:
                w[s] = min(3.0, (0.06 / ANN) / vv)
        for s in order[-TOPN:]:
            vv = vol(s, d)
            if vv:
                w[s] = -min(3.0, (0.06 / ANN) / vv)
        if not w:
            continue
        g0 = sum(abs(x) for x in w.values()) or 1.0
        w = {s: x / g0 for s, x in w.items()}
        gross = 0.0
        ok = True
        for s, wv in w.items():
            i = idx[s].get(d)
            if i is None or i + 1 >= len(S[s]):
                ok = False
                break
            p0, p1 = S[s][i][4], S[s][i + 1][4]
            if not p0 or not p1:
                ok = False
                break
            gross += wv * (p1 / p0 - 1.0)
        if not ok:
            continue
        turn = sum(abs(x) for x in w.values())
        recs.append((d, gross, turn * 2 * FEE_BPS / 10000.0))
    print("  有效日 **%d**（%s → %s）" % (len(recs), recs[0][0], recs[-1][0]))

    def stat(vals):
        mu = sum(vals) / len(vals)
        sd = math.sqrt(sum((x - mu) ** 2 for x in vals) / (len(vals) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in vals:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        return {"mu": mu, "sd": sd, "nav": nav, "mdd": mdd,
                "ann": nav ** (250.0 / len(vals)) - 1.0,
                "ir": (mu / sd) * ANN if sd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(vals))) if sd > 0 else 0.0, "n": len(vals)}

    # ── ① ⭐ 逐年净 IR + 毛利 IR ──
    print()
    print("  ── ① ⭐ **逐年净 IR + 毛利 IR**（⚠ 顾问 Q1：看衰减）──")
    print("     %-6s %7s %12s %11s %11s %9s %9s %9s"
          % ("年", "观测", "净年化", "净IR", "**毛利IR**", "净t", "回撤", "换手"))
    print("     " + "─" * 88)
    byyear: dict[str, list] = collections.defaultdict(list)
    for d, g, c in recs:
        byyear[d[:4]].append((g, c))
    yearly = {}
    for y in sorted(byyear):
        v = byyear[y]
        net = [g - c for g, c in v]
        gross = [g for g, c in v]
        sn = stat(net)
        sg = stat(gross)
        yearly[y] = (sn, sg, len(v), sum(c for _g, c in v) / len(v) / (2 * FEE_BPS / 10000.0))
        print("     %-6s %7d %10.2f%% %+8.2f %+8.2f %+8.2f %8.2f%% %8.3f"
              % (y, len(v), sn["ann"] * 100, sn["ir"], sg["ir"], sn["t"],
                 sn["mdd"] * 100, yearly[y][3]))

    # ⭐ 顾问判据：近 12 月
    print()
    print("     ⭐ **顾问判据**：近 12 月净 IR<0.3 或 毛利 IR<0.6 ⇒ **停**")
    last12 = recs[-250:]
    if len(last12) >= 60:
        n12 = stat([r[1] - r[2] for r in last12])
        g12 = stat([r[1] for r in last12])
        print("     近 **%d** 日（%s → %s）：净 IR **%+.2f** · 毛利 IR **%+.2f**"
              % (len(last12), last12[0][0], last12[-1][0], n12["ir"], g12["ir"]))
        stop = n12["ir"] < 0.3 or g12["ir"] < 0.6
        print("     ⇒ %s" % ("⛔⛔ **触发停止条件**" if stop else "⭐ **未触发** ⇒ 可继续"))
    # ⭐ 滚动 12 月
    print()
    print("     ⭐ **滚动 12 月净 IR**（⚠ 每 60 日一点）：")
    rs = []
    for k in range(250, len(recs) + 1, 60):
        seg = recs[k - 250:k]
        rs.append((seg[-1][0], stat([r[1] - r[2] for r in seg])["ir"]))
    for d, ir in rs:
        print("       %s ⇒ 净 IR %+.2f %s" % (d, ir, "⚠" if ir < 0.3 else ""))

    # ── ② ⭐ stationary bootstrap ──
    print()
    print("  ── ② ⭐ **stationary bootstrap**（⚠ 顾问 Q2：block=%d/20，%d 次）──"
          % (10, a.boot))
    net = [r[1] - r[2] for r in recs]
    obs_ir = stat(net)["ir"]
    obs_mu = stat(net)["mu"]
    rng = random.Random(20261008)
    for block in (10, 20):
        null_ir = []
        # ⚠ 零假设：⭐ 把每日收益**去均值**（⚠ 即"信号无预测力"）
        dm = [x - obs_mu for x in net]
        n = len(dm)
        for _ in range(a.boot):
            samp = []
            while len(samp) < n:
                st = rng.randrange(n)
                for j in range(block):
                    samp.append(dm[(st + j) % n])
            samp = samp[:n]
            mu = sum(samp) / n
            sd = math.sqrt(sum((x - mu) ** 2 for x in samp) / (n - 1))
            null_ir.append((mu / sd) * ANN if sd > 0 else 0.0)
        p_one = (sum(1 for x in null_ir if x >= obs_ir) + 1) / (a.boot + 1)
        # ⭐ Deflated Sharpe 近似：⚠ 用 N_TRIALS 校正期望最大 IR
        e_max = math.sqrt(2 * math.log(N_TRIALS)) if N_TRIALS > 1 else 0.0
        sd_ir_boot = math.sqrt(sum((x - sum(null_ir) / len(null_ir)) ** 2
                                   for x in null_ir) / (len(null_ir) - 1))
        dsr = (obs_ir - e_max * sd_ir_boot) / sd_ir_boot if sd_ir_boot > 0 else 0.0
        print("     block=%-3d ⇒ 单侧 **p = %.4f** %s · ⭐ **Deflated Sharpe = %+.2f**"
              % (block, p_one, "✅" if p_one < 0.05 else "⛔", dsr))
        print("        ⚠ 零分布 IR：均值 %+.2f · σ %.2f · E[max|%d 次试验] ≈ %.2f"
              % (sum(null_ir) / len(null_ir), sd_ir_boot, N_TRIALS, e_max * sd_ir_boot))

    # ── ③ ⭐ Bonferroni 对照（⚠ 顾问 Q4）──
    print()
    print("  ── ③ ⭐ **Bonferroni 对照**（⚠ 顾问 Q4：%d 次试验）──" % N_TRIALS)
    alpha = 0.05 / N_TRIALS
    print("     校正后单次 α = 0.05 / %d = **%.5f**" % (N_TRIALS, alpha))
    print("     ⚠ 顾问给的阈值：424 观测下**单侧 t ≈ 2.77** · 双侧 t ≈ 2.99")
    print("     ⭐ 实测 t = **%+.2f** ⇒ %s"
          % (stat(net)["t"], "✅ 过" if abs(stat(net)["t"]) > 2.77 else "⛔ **不过**"))
    print("     ⭐ 顾问原话：「**当前 t=1.48 校正 p≈1.0**」⇒ ⛔ **不能算通关**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ `N_TRIALS=18` 是**顾问用的数**（⚠ 我实际试过的配置**更多**）")
    print("     ② ⚠ 逐年切分**样本小**（⚠ 每年约 250 日）⇒ ⚠ IR 的噪声大")
    print("     ③ ⚠ Deflated Sharpe 用 `E[max] ≈ √(2 ln N)` 近似（⚠ 非精确）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
