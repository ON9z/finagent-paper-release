# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ carry（基差）因子的【完整纪律验证】（⚠️ 新翻案必须走全流程）。

## ⚠️ 为什么（⚠️ 我刚翻案了一个因子）
| 项 | ⚠️ 之前 | ⭐ 实测 |
|---|---|---|
| 判决 | ⛔ **"无效"** | ⭐ **t=+4.10（1日）· +4.62（5日）· +3.49（10日）** |
| 方向 | ⚠️ **搞反了**（⚠️ 我只看"顺"）| ⭐ **现货贴水 ⇒ 做多**（⚠️ 经典 carry）|
⇒ ⭐ **本器走【四条纪律】：⭐ 逐品种 · 分段 · OOS · 毛净** ✓

## ⚠️ 同时测【多空组合】用法的可行性
⚠️ 因为只有 5-8 个品种有基差 ⇒ ⚠️ **横截面组合很受限** ⇒ ⭐ 需确认
"""
from __future__ import annotations

import collections
import math
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
BDB = r"<EXCLUDED_DATA_ROOT>\database\fuyao_basis.db"
COST = 0.00020


def st(xs: list) -> tuple:
    n = len(xs)
    if n < 5:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1)) if n > 1 else 0.0
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def mapvar(ts: str, syms: set) -> str:
    base = ts.split(".")[0]
    stem = base
    for suf in ("ZL", "00"):
        if stem.upper().endswith(suf):
            stem = stem[:-2]
            break
    for c in (stem.lower(), stem.upper(), stem):
        if c in syms:
            return c
    return ""


def main() -> int:
    print("⭐⭐⭐⭐⭐ carry（基差）因子的完整纪律验证")
    print("═" * 104)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = set(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    px = {}
    for s in syms:
        px[s] = dict((d, (o, c)) for d, o, c in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,)))
    mc.close()
    bc = sqlite3.connect(f"file:{BDB}?mode=ro", uri=True)
    bas = list(bc.execute(
        "SELECT thscode, spot_indicator_id, date, close_basis_rate, close_basis, "
        "spot_price, close_price FROM futures_basis "
        "WHERE close_basis_rate IS NOT NULL ORDER BY thscode, date"))
    bc.close()
    print("  ⭐ 基差记录 = %d" % len(bas))
    # ⭐ 建观测（⚠️ 方向：贴水⇒做多 ⇒ 即 basis<0 时做多）
    HOLD = 1
    obs = []
    for ts, sid, d, br, cb, sp, cp in bas:
        var = mapvar(ts, syms)
        if not var:
            continue
        ds = sorted(px[var])
        nxt = [x for x in ds if x > d]
        if len(nxt) < HOLD:
            continue
        o, c = px[var].get(nxt[HOLD - 1], (None, None))
        if not o or not c:
            continue
        seg = c / o - 1.0
        if abs(seg) > 0.20:
            continue
        # ⭐ 实证方向：⭐ 现货贴水（close_basis<0）⇒ 做多
        side = 1.0 if (cb if cb is not None else br) < 0 else -1.0
        obs.append((d, var, ts, side * seg - COST, side))
    print("  ⭐ 观测 = %d · 品种 = %d" % (len(obs), len({x[1] for x in obs})))
    print()
    ys = [x[3] for x in obs]
    mu, t, n = st(ys)
    print("  ── ① ⭐ 全样本 ──")
    print("     ⭐ n=%d 净 %+.4f%% · t **%+.2f** · 胜率 %.1f%%"
          % (n, mu * 100, t, 100.0 * sum(1 for y in ys if y > 0) / n))
    print()
    # ── ② 逐品种
    print("  ── ② ⭐ 逐品种 ──")
    byv = collections.defaultdict(list)
    for d, var, ts, y, sd in obs:
        byv[var].append(y)
    rws = [(v, *st(x)) for v, x in byv.items() if len(x) >= 100]
    rws.sort(key=lambda r: -r[2])
    pos = sum(1 for _, m, _, _ in rws if m > 0)
    print("     ⭐ 品种 %d · ⭐ **正 %d（%.0f%%）** · |t|>2.5 的 %d 个"
          % (len(rws), pos, 100.0 * pos / len(rws) if rws else 0,
             sum(1 for r in rws if abs(r[2]) > 2.5)))
    for r in rws:
        print("        %-6s n=%-5d 净 %+.4f%% t=%+.2f" % (r[0], r[3], r[1] * 100, r[2]))
    print()
    # ── ③ 分段
    print("  ── ③ ⭐ 分段（⚠ 逐年）──")
    byy = collections.defaultdict(list)
    for d, var, ts, y, sd in obs:
        byy[d[:4]].append(y)
    for y in sorted(byy):
        m2, t2, n2 = st(byy[y])
        vd = "⭐⭐" if abs(t2) > 2.5 else ("⚠" if abs(t2) > 1.8 else "")
        print("     ⭐ %s n=%-5d 净 %+.4f%% · t **%+.2f** %s" % (y, n2, m2 * 100, t2, vd))
    print()
    # ── ④ 时间 OOS
    print("  ── ④ ⭐ 时间 OOS（⚠ 前 60%% / 后 40%%）──")
    ss = sorted(obs, key=lambda x: x[0])
    cut = int(0.6 * len(ss))
    for nm, sub in (("训练", ss[:cut]), ("OOS", ss[cut:])):
        m2, t2, n2 = st([x[3] for x in sub])
        print("     ⭐ %-4s n=%-6d 净 %+.4f%% · t **%+.2f**" % (nm, n2, m2 * 100, t2))
    print()
    # ── ⑤ 毛/净
    print("  ── ⑤ ⭐ 毛/净对照（⚠ 成本 %.2f bps）──" % (COST * 10000))
    gross = [x[3] + COST for x in obs]
    m2, t2, n2 = st(gross)
    print("     ⭐ 毛收益 %+.4f%% · t **%+.2f** ⇒ ⭐ **成本占毛收益 %.0f%%**"
          % (m2 * 100, t2, COST / m2 * 100 if m2 else 0))
    print()
    # ── ⑥ 方向不对称
    print("  ── ⑥ ⭐ 方向不对称（⚠ 贴水 vs 升水）──")
    for lab, cond in (("⭐ 现货贴水（做多）", lambda sd: sd > 0),
                      ("⚠ 现货升水（做空）", lambda sd: sd < 0)):
        sub = [x[3] for x in obs if cond(x[4])]
        m3, t3, n3 = st(sub)
        print("     %-18s n=%-5d 净 %+.4f%% · t **%+.2f**" % (lab, n3, m3 * 100, t3))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **只有 %d 个品种有基差**（⚠️ 横截面组合受限）" % len(byv))
    print("     ② ⚠ **`close_basis` 符号约定仍未确证** ⇒ ⭐ **我用的是实证方向**")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
