# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ IR 邻域检验 —— ⚠ 治我那个候选的【虚弱点 2/4】。

## 为什么（⚠ 上一轮的候选有致命脆弱点）
⭐ 上一轮唯一候选：**日内反转 · H=3 · IR=+0.92** ✓
⚠ **但 `H=1` 的 IR 是 【−0.00】**（⚠ 缩放到 6% 波动后）⇒
⛔ **邻域不一致** ⇒ ⭐ **按闸门 6，它不许被报为"发现"** ✓
⇒ ⭐ **所以必须把 IR 也做邻域检验** ✓

## ⚠ 关键设计（⚠ 治我先前发现的一个陷阱）
⭐⭐ **必须在【同一波动目标】下比 IR** ——
⚠ 因为**未缩放口径的 IR 会被【成本占比】污染**：
- ⚠ 缩放小 ⇒ 成本也小 ⇒ ⚠ 净 IR 被抬高
- ⭐ 而**缩放一致**（都到 6% 波动）⇒ ⚠ 成本占比才可比 ✓
⇒ ⭐ **本器对【每个 H】都缩放到同一目标波动**，⛔ 不比未缩放的 IR ✓

## ⚠ 预注册判据（⚠ 纪律：**至少 3 个 H** 的 IR ≥ 0.8 才算成团）
⭐ 且**报 `t`**（⚠ 但 `t` 只作参考，⛔ 不否决）✓
"""
from __future__ import annotations

import argparse
import collections
import math
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from futures_cup_neighborhood_gate import check  # noqa: E402

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
FEE_BPS = 0.70
ANN = math.sqrt(250)
TARGET_VOL = 0.06
HOLDS = [1, 2, 3, 5, 8, 10]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--train-end", default="2025-01-01")
    a = ap.parse_args()

    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close FROM futures_daily "
        "WHERE trade_date>='2021-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, hi, lo, cl in rows:
        if cl is not None and op is not None and op > 0 and sym.lower() not in deny:
            S.setdefault(sym.lower(), []).append((d, op, hi, lo, cl))
    days = sorted({d for s in S.values() for d, *_ in s})
    idx = {sym: {x[0]: i for i, x in enumerate(S[sym])} for sym in S}
    print("⭐⭐ IR 邻域检验（⚠ 治候选的虚弱点：H=1 与 H=3 结论相反）")
    print("═" * 96)
    print("  ⚠⚠ **关键**：⭐ 对【每个 H】都缩放到同一目标波动（%.0f%%）后再比 IR" %
          (TARGET_VOL * 100))
    print("     ⚠ 理由：未缩放口径下【成本占比随仓位变】⇒ ⛔ IR 不可比 ✓")

    def fwd(sym, d, h):
        i = idx.get(sym, {}).get(d)
        if i is None or i + h >= len(S[sym]):
            return None
        p0, p1 = S[sym][i][4], S[sym][i + h][4]
        if not p0 or not p1:
            return None
        r = p1 / p0 - 1.0
        return r if abs(r) <= 0.3 else None

    def raw_series(h):
        """⭐ 未缩放（⚠ 杠杆=1）的日序列"""
        vals, dts = [], []
        for d in days:
            sig = {}
            for sym in S:
                s = S[sym]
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
            if len(sig) < 16:
                continue
            v = list(sig.values())
            mu = sum(v) / len(v)
            sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
            z = {k: (x - mu) / sd for k, x in sig.items()}
            order = sorted(z, key=lambda s: -z[s])
            rl = [r for s in order[:8] for r in [fwd(s, d, h)] if r is not None]
            rs = [r for s in order[-8:] for r in [fwd(s, d, h)] if r is not None]
            if not rl or not rs:
                continue
            g = sum(rl) / len(rl) - sum(rs) / len(rs)
            vals.append(g)
            dts.append(d)
        return vals, dts

    def ev(v, hold, scale=1.0, cost_per_day=None):
        if len(v) < 20:
            return None
        cost = cost_per_day if cost_per_day is not None else (2.0 / hold) * 2 * FEE_BPS / 10000.0
        vv = [x * scale - cost for x in v]
        mu = sum(vv) / len(vv)
        sd = math.sqrt(sum((x - mu) ** 2 for x in vv) / (len(vv) - 1))
        nav, peak, mdd = 1.0, 1.0, 0.0
        for x in vv:
            nav *= (1 + x)
            peak = max(peak, nav)
            mdd = max(mdd, 1.0 - nav / peak)
        return {"mu": mu, "sd": sd, "mdd": mdd,
                "ann": nav ** (250.0 / (len(vv) * hold)) - 1.0,
                "ir": (mu / sd) * math.sqrt(250.0 / hold) if sd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(vv))) if sd > 0 else 0.0, "n": len(vv)}

    print()
    print("  ── ① ⭐ 未缩放（⚠ 供对照，⛔ 不用它比 IR）──")
    print("  %-6s %7s %11s %11s %10s %9s %8s" % ("H", "观测", "年化", "年化波动", "回撤", "IR", "t"))
    print("  " + "─" * 70)
    store = {}
    for h in HOLDS:
        vals, dts = raw_series(h)
        k0 = next((k for k, d in enumerate(dts) if d > a.train_end), len(dts))
        v = vals[k0:]
        r = ev(v, h)
        if r is None:
            print("  %-6d ⛔ 样本不足" % h)
            continue
        store[h] = (vals, dts)
        print("  %-6d %7d %10.2f%% %10.2f%% %9.2f%% %+8.2f %+7.2f"
              % (h, r["n"], r["ann"] * 100, r["sd"] * ANN * 100, r["mdd"] * 100,
                 r["ir"], r["t"]))

    print()
    print("  ── ② ⭐⭐ **统一缩放到 %.0f%% 波动**后再比 IR（⚠ 这才是可比口径）──"
          % (TARGET_VOL * 100))
    print("  %-6s %7s %11s %11s %10s %9s %8s %8s %7s"
          % ("H", "观测", "年化", "年化波动", "回撤", "**IR**", "t", "杠杆", "过?"))
    print("  " + "─" * 88)
    ir_grid = {}
    for h in HOLDS:
        if h not in store:
            continue
        vals, dts = store[h]
        k0 = next((k for k, d in enumerate(dts) if d > a.train_end), len(dts))
        v = vals[k0:]
        r0 = ev(v, h)
        if r0 is None or r0["sd"] <= 0:
            continue
        lev = (TARGET_VOL / ANN) / r0["sd"]
        r = ev(v, h, scale=lev)
        if r is None:
            continue
        ok = r["ir"] >= 0.8
        ir_grid[h] = r
        print("  %-6d %7d %10.2f%% %10.2f%% %9.2f%% %+8.2f %+7.2f %+8.3f %7s"
              % (h, r["n"], r["ann"] * 100, r["sd"] * ANN * 100, r["mdd"] * 100,
                 r["ir"], r["t"], lev, "⭐" if ok else "⛔"))

    print()
    print("  ── ③ ⭐⭐⭐ IR 的邻域结构（⚠ 本器的产出）──")
    if len(ir_grid) >= 2:
        hs = sorted(ir_grid)
        print("     IR 序列（⚠ 按 H 排）：")
        for h in hs:
            r = ir_grid[h]
            bar = "█" * max(0, int(r["ir"] * 10)) if r["ir"] > 0 else ""
            print("       H=%-3d IR=%+6.2f  %s" % (h, r["ir"], bar))
        # ⭐ 邻域判定：⚠ 符号一致 + 过门槛的格子数
        pos = [h for h in hs if ir_grid[h]["ir"] > 0]
        neg = [h for h in hs if ir_grid[h]["ir"] <= 0]
        over = [h for h in hs if ir_grid[h]["ir"] >= 0.8]
        print()
        print("     ⭐ **符号**：正 %d 个（%s）· 负 %d 个（%s）"
              % (len(pos), pos, len(neg), neg))
        print("     ⭐ **过 IR≥0.8 门槛**：**%s**（%d / %d）" % (over, len(over), len(hs)))
        # ⭐ 最大【连续】区间
        best_run, cur = [], []
        for h in hs:
            if ir_grid[h]["ir"] >= 0.8:
                cur.append(h)
            else:
                if len(cur) > len(best_run):
                    best_run = cur
                cur = []
        if len(cur) > len(best_run):
            best_run = cur
        print("     ⭐ **最长连续过门槛区间**：**%s**（%d 个）"
              % (best_run if best_run else "⛔ 无", len(best_run)))
        print()
        print(c("     ⭐⭐⭐ 判定：%s" % (
            "✅ **IR 邻域成团**（⚠ 连片过门槛）⇒ ⚠ 值得进一步查"
            if len(best_run) >= 3 else
            ("⚠ **只有 %d 个连续** ⇒ ⚠ 按闸门 6 判【不成团】" % len(best_run))
            if best_run else "⛔ **无连续区间 ⇒ 判【噪声】**")))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ 缩放是**事后用留出段波动**算的 ⇒ ⚠ 实盘要用滚动估计")
    print("     ② ⚠ **成本口径是估算**（`2/H × 双边`）⇒ ⚠ 未逐日精确")
    print("     ③ ⚠ 各 H 的**观测数不同** ⇒ ⚠ IR 的可信度不同（⚠ 已报 n）")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


def c(s: str) -> str:
    return s


if __name__ == "__main__":
    raise SystemExit(main())
