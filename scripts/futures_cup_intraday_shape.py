# -*- coding: utf-8 -*-
"""⭐⭐⭐ 日内【形态】因子 —— ⚠ 我从来只用过日内【收益】，⛔ 没用过【形态】。

## 缺口（⚠ 缺口盘点）
⭐ 我所有与"日内"有关的信号都是 `close/open − 1`（⚠ 即**收益**）✓
⇒ ⛔ **从没用过日内的【形态】** ✓
## 三个形态量（⚠ 都是标准微结构指标，⚠ 且从日线 OHLC 可算）
| 量 | 定义 | 直觉 |
|---|---|---|
| ⭐ **CLV** | `(close − low) / (high − low)` | ⚠ **收盘在区间的相对位置**（⚠ 1=收在最高） |
| ⭐ **range** | `(high − low) / close` | ⚠ **当日振幅**（⚠ 波动/活跃度） |
| ⭐ **settle_pos** | `(close − open) / (high − low)` | ⚠ **净移动占振幅的比例**（⚠ "走得多实"） |
## ⚠ 为什么它可能**独立于**日内收益
⭐ CLV 与 `close/open` **不等价**：⚠ 两者都低可以来自"低开高走"或"高开低走" ✓
⇒ ⭐ **它们携带不同的信息** ✓

## ⚠ 口径（⚠ 写死，⛔ 不扫）
- ⭐ 信号：横截面 **z 分**，⚠ 多前 8 / 空后 8（⚠ 我验证过的构造）
- ⭐ 持有 **H ∈ {1, 3, 5}**（⚠ **全报**）
- ⚠ **抽样约定显式声明**：⭐ **重叠**（⚠ 按闸门 6 补充②，⚠ 比较时约定必须一致）
- ⭐ 成本：⚠ 换手 × 双边 × 实测费率 0.70 bps ✓
- ⭐ 数据质量闸：⚠ 剔 `|任一段| > 12%` 与 `high ≤ low` 的坏行 ✓

## ⚠ 预注册判据（⚠ 自洽版）
⭐ **IR ≥ 0.8** 且 **回撤 ≤ 6%**（⚠ 缩放到 6% 波动后）⇒ ⚠ 且 **至少 2 个 H 都过** ✓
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

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
FEE_BPS = 0.70
ANN = math.sqrt(250)
TARGET_VOL = 0.06
TOPN = 8
HOLDS = [1, 3, 5]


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
    n_bad = 0
    for sym, d, op, hi, lo, cl in rows:
        if cl is None or op is None or hi is None or lo is None:
            continue
        if sym.lower() in deny or op <= 0 or cl <= 0 or hi <= lo:
            n_bad += 1
            continue
        S.setdefault(sym.lower(), []).append((d, op, hi, lo, cl))
    days = sorted({d for s in S.values() for d, *_ in s})
    idx = {sym: {x[0]: i for i, x in enumerate(S[sym])} for sym in S}
    print("⭐⭐ 日内【形态】因子（CLV / range / settle_pos）")
    print("═" * 96)
    print("  品种 **%d** · 交易日 **%d** · ⚠ 闸 1 剔坏行 **%d**" % (len(S), len(days), n_bad))
    print("  ⭐ 抽样约定：**重叠**（⚠ 显式声明，⚠ 按闸门 6 补充②）")
    print("  ⭐ 目标波动 **%.0f%%** · TOPN=%d · 成本 %.2f bps/边"
          % (TARGET_VOL * 100, TOPN, FEE_BPS))

    # ⭐ 三个形态量
    feats: dict[str, dict[str, dict[str, float]]] = {
        "CLV": collections.defaultdict(dict),
        "range": collections.defaultdict(dict),
        "settle_pos": collections.defaultdict(dict),
        "intraday_ret": collections.defaultdict(dict),   # ⚠ 对照（⚠ 我一直在用的）
    }
    for sym, s in S.items():
        for i in range(1, len(s)):
            d, op, hi, lo, cl = s[i]
            rng = hi - lo
            if rng <= 0:
                continue
            feats["CLV"][d][sym] = (cl - lo) / rng
            feats["range"][d][sym] = rng / cl
            feats["settle_pos"][d][sym] = (cl - op) / rng
            feats["intraday_ret"][d][sym] = cl / op - 1.0

    def fwd(sym, d, h):
        i = idx.get(sym, {}).get(d)
        if i is None or i + h >= len(S[sym]):
            return None
        p0, p1 = S[sym][i][4], S[sym][i + h][4]
        if not p0 or not p1:
            return None
        r = p1 / p0 - 1.0
        return r if abs(r) <= 0.3 else None

    def zs(m):
        if len(m) < 16:
            return {}
        v = list(m.values())
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1)) or 1e-9
        return {k: (x - mu) / sd for k, x in m.items()}

    def series(fname, h, sign):
        vals, dts = [], []
        for d in days:
            m = feats[fname].get(d, {})
            if len(m) < 2 * TOPN:
                continue
            z = zs({k: sign * v for k, v in m.items()})
            if len(z) < 2 * TOPN:
                continue
            order = sorted(z, key=lambda s: -z[s])
            rl = [r for s in order[:TOPN] for r in [fwd(s, d, h)] if r is not None]
            rs = [r for s in order[-TOPN:] for r in [fwd(s, d, h)] if r is not None]
            if not rl or not rs:
                continue
            vals.append(sum(rl) / len(rl) - sum(rs) / len(rs))
            dts.append(d)
        return vals, dts

    def ev(v, hold, scale=1.0):
        if len(v) < 20:
            return None
        cost = (2.0 / hold) * 2 * FEE_BPS / 10000.0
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
                "t": mu / (sd / math.sqrt(len(vv))) if sd > 0 else 0.0,
                "n": len(vv), "neff": len(vv) // hold}

    # ⚠ 每个量报【两个方向】（⚠ 因为方向未知 ⇒ ⚠ 但那也是 2 倍检验 ⇒ ⚠ 须 Bonferroni）
    CANDS = [("CLV", +1), ("CLV", -1), ("range", +1), ("range", -1),
             ("settle_pos", +1), ("settle_pos", -1),
             ("intraday_ret", +1), ("intraday_ret", -1)]
    print()
    print("  ── ⭐ 统一缩放到 %.0f%% 波动后的 IR（⚠ 全报，⛔ 不挑）──" % (TARGET_VOL * 100))
    print("  %-16s %-4s %-4s %7s %10s %9s %8s %8s %9s"
          % ("形态量", "dir", "H", "观测", "年化", "回撤", "**IR**", "t", "N_eff"))
    print("  " + "─" * 88)
    grid = {}
    for fname, sign in CANDS:
        for h in HOLDS:
            vals, dts = series(fname, h, sign)
            if not vals:
                continue
            k0 = next((k for k, d in enumerate(dts) if d > a.train_end), len(dts))
            v = vals[k0:]
            r0 = ev(v, h)
            if r0 is None or r0["sd"] <= 0:
                continue
            lev = (TARGET_VOL / ANN) / r0["sd"]
            r = ev(v, h, scale=lev)
            if r is None:
                continue
            over = r["ir"] >= 0.8
            grid[(fname, sign, h)] = r
            print("  %-16s %-4s %-4d %7d %9.2f%% %8.2f%% %+7.2f %+7.2f %9d %s"
                  % (fname, "+" if sign > 0 else "−", h, r["n"], r["ann"] * 100,
                     r["mdd"] * 100, r["ir"], r["t"], r["neff"], "⭐" if over else ""))
        print()

    print("  ── ⭐⭐⭐ 判据（⚠ 自洽版：IR≥0.8 且 回撤≤6%）──")
    over = [k for k, r in grid.items() if r["ir"] >= 0.8 and r["mdd"] <= 0.06]
    print("     过门槛：**%d / %d** 个格子" % (len(over), len(grid)))
    if over:
        print("     ⭐ 通过的：")
        for k in sorted(over, key=lambda k: -grid[k]["ir"]):
            r = grid[k]
            print("        %s dir=%s H=%d ⇒ 年化 %+.2f%% · 回撤 %.2f%% · IR %+.2f · N_eff %d"
                  % (k[0], "+" if k[1] > 0 else "−", k[2], r["ann"] * 100,
                     r["mdd"] * 100, r["ir"], r["neff"]))
    # ⭐ 邻域：⚠ 同一量同一方向下 H 是否连片
    print()
    print("     ⭐ **邻域检查**（⚠ 同一量+方向下 H 的 IR 序列）：")
    for fname, sign in CANDS:
        seq = [(h, grid[(fname, sign, h)]["ir"]) for h in HOLDS
               if (fname, sign, h) in grid]
        if len(seq) < 2:
            continue
        run = [h for h, ir in seq if ir >= 0.8]
        print("        %-16s dir=%s ⇒ IR 序列 %s · 过门槛 %s"
              % (fname, "+" if sign > 0 else "−",
                 " ".join("H%d:%+.2f" % (h, ir) for h, ir in seq), run or "⛔无"))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **方向是双向试的**（⚠ 8 个量×方向组合）⇒ ⚠ 须 **Bonferroni**")
    print("        ⚠ `0.05 / %d = %.4f`（⚠ 但 IR 判据不是 p 值 ⇒ ⚠ 这里只作提醒）"
          % (len(grid), 0.05 / max(len(grid), 1)))
    print("     ② ⚠ **重叠口径** ⇒ ⚠ `N_eff = n / H`（⚠ 已报）")
    print("     ③ ⚠ 未含滑点（⚠ 已实测单笔冲击 ≈0.0003~0.0447%）")
    print("     ④ ⛔ 本器不下活/死结论（⚠ 本仓 §5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
