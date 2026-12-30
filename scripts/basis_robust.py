# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 基差因子【稳健化 + 查矛盾】（⚠️ 两个样本结论相反 ⇒ 必须查清）。

## ⚠️ 矛盾（⚠️ 照实）
| 样本 | 观测 | 品种 | 结果 |
|---|---|---|---|
| ⚠️ 第一轮 | 33,174 | ⚠️ **只 5~8 个** | ⭐ **+0.0402% · t=+4.10** |
| ⚠️ 第二轮 | 43,067 | **19 个** | ⛔ **−0.0409% · t=−4.89** |
⇒ ⭐ **本器查清：⭐ 是不是被【几个坏品种】驱动** ✓

## ⚠️ 做法
① ⭐ **剔流动性差的品种**（`wr` 线材 · `ZC` 动力煤 · `SF` 硅铁 … 几乎无成交）
② ⭐ **逐个剔品种看稳定性**（⚠️ 留一法）
③ ⭐ **按 `close_basis` 与 `close_basis_rate` 分别测**（⚠️ 符号可能不一致）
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
# ⚠️ 已知几乎无成交/已退的合约
DEAD = {"wr", "ZC", "SF", "SM", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH", "CY"}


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
    print("⭐⭐⭐⭐⭐ 基差因子稳健化（⚠ 查两样本矛盾）")
    print("═" * 104)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = set(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    px = {}
    for s in syms:
        px[s] = dict((d, (o, c)) for d, o, c in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,)))
    # ⭐ 流动性（⚠️ 成交量均值的分位）
    liq = {}
    for s in syms:
        v = [x[0] for x in mc.execute(
            "SELECT volume FROM futures_daily WHERE symbol=? ORDER BY trade_date DESC LIMIT 250", (s,))
            if x[0]]
        liq[s] = sum(v) / len(v) if v else 0.0
    mc.close()
    bc = sqlite3.connect(f"file:{BDB}?mode=ro", uri=True)
    bas = list(bc.execute(
        "SELECT thscode, spot_indicator_id, date, close_basis_rate, close_basis "
        "FROM futures_basis WHERE close_basis_rate IS NOT NULL ORDER BY thscode, date"))
    bc.close()
    print("  ⭐ 基差记录 = %d" % len(bas))
    # ⭐ 建观测（⚠️ 同时记录两个字段的符号）
    obs = []
    for ts, sid, d, br, cb in bas:
        var = mapvar(ts, syms)
        if not var:
            continue
        ds = sorted(px[var])
        nxt = [x for x in ds if x > d]
        if not nxt:
            continue
        o, c = px[var].get(nxt[0], (None, None))
        if not o or not c:
            continue
        seg = c / o - 1.0
        if abs(seg) > 0.20:
            continue
        obs.append((d, var, br, cb, seg))
    print("  ⭐ 观测 = %d · 品种 = %d" % (len(obs), len({x[1] for x in obs})))
    print()
    # ⭐ 流动性排名
    allv = sorted({x[1] for x in obs}, key=lambda v: -liq.get(v, 0))
    print("  ── ⭐ 品种流动性（⚠ 近 250 日均量）──")
    for v in allv:
        print("     %-6s %12.0f %s" % (v, liq.get(v, 0), "⚠ 低" if liq.get(v, 0) < 20000 else ""))
    print()
    # ══ ① 剔死品种
    print("  ── ① ⭐ 剔掉低流动性品种后 ──")
    for tag, keep in (("⚠️ 全样本", lambda v: True),
                      ("⭐ 剔 |量|<20000", lambda v: liq.get(v, 0) >= 20000),
                      ("⭐ 剔 |量|<50000", lambda v: liq.get(v, 0) >= 50000),
                      ("⭐ 只留|量|>100000", lambda v: liq.get(v, 0) >= 100000)):
        sub = [x for x in obs if keep(x[1])]
        # ⭐ 实证方向：close_basis_rate < 0 ⇒ 做多
        ys = [(1.0 if (x[2] or 0) < 0 else -1.0) * x[4] - COST for x in sub]
        m, t, n = st(ys)
        print("     %-18s n=%-6d 品种=%-3d 净 %+.4f%% · t **%+.2f**"
              % (tag, n, len({x[1] for x in sub}), m * 100, t))
    print()
    # ══ ② 两种字段对比
    print("  ── ② ⭐ `close_basis_rate` vs `close_basis`（⚠ 符号可能不一致）──")
    for fld, idx in (("close_basis_rate", 2), ("close_basis", 3)):
        sub = [x for x in obs if x[idx] is not None]
        pos = sum(1 for x in sub if x[idx] > 0)
        # ⭐ 方向 A：<0 做多
        ysA = [(1.0 if x[idx] < 0 else -1.0) * x[4] - COST for x in sub]
        mA, tA, nA = st(ysA)
        # ⭐ 方向 B：>0 做多
        ysB = [(-1.0 if x[idx] < 0 else 1.0) * x[4] - COST for x in sub]
        mB, tB, nB = st(ysB)
        print("     ⭐ %-18s n=%-6d 正号占 %.1f%% · ⭐ A(<0做多) %+.4f%% t=%+.2f · B(>0做多) %+.4f%% t=%+.2f"
              % (fld, nA, 100.0 * pos / len(sub) if sub else 0, mA * 100, tA, mB * 100, tB))
    print()
    # ══ ③ 留一法
    print("  ── ③ ⭐ 留一法（⚠ 剔掉任意一个品种后的 t · 看是否被单个驱动）──")
    vs = sorted({x[1] for x in obs})
    res = []
    for v in vs:
        sub = [x for x in obs if x[1] != v]
        ys = [(1.0 if (x[2] or 0) < 0 else -1.0) * x[4] - COST for x in sub]
        m, t, n = st(ys)
        res.append((v, m, t))
    res.sort(key=lambda r: r[2])
    print("     ⭐ 剔后 t 的范围：**%+.2f ~ %+.2f**（⚠ 若跨 0 ⇒ 不稳）"
          % (res[0][2], res[-1][2]))
    print("     ⭐ 剔掉后 t 最正的 3 个：%s" % " ".join("%s(t=%+.2f)" % (r[0], r[2]) for r in res[-3:]))
    print("     ⭐ 剔掉后 t 最负的 3 个：%s" % " ".join("%s(t=%+.2f)" % (r[0], r[2]) for r in res[:3]))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    sub = [x for x in obs if liq.get(x[1], 0) >= 50000]
    ys = [(1.0 if (x[2] or 0) < 0 else -1.0) * x[4] - COST for x in sub]
    m, t, n = st(ys)
    if abs(t) > 2.5:
        print("     ⭐ 剔低流动性后仍 |t|=%.2f ⇒ ⭐ **显著（方向为 %s）**"
              % (abs(t), "现货贴水做多" if m > 0 else "现货升水做多"))
    else:
        print("     ⚠ 剔低流动性后 |t|=%.2f ⇒ ⚠️ **不显著**" % abs(t))
    print()
    print("  ⚠ 两条边界（照实）：")
    print("     ① ⚠ **流动性用近 250 日均量**（⚠️ 非当时）")
    print("     ② ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
