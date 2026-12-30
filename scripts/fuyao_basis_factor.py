# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 基差因子检验：⭐ 我此前只有 152 观测 ⇒ 现在每品种 1,240 条（5 年）。

## 为什么（⚠ 商品最经典的因子）
| 项 | ⚠️ 我此前 | ⭐ 现在 |
|---|---|---|
| 观测 | ⚠️ **152**（⚠️ 每品种×近月只取首日）| ⭐ **每品种 ~1,240**（⚠️ 2021-10 起 · 我新建的 `fuyao_basis.db`）|
| 结论 | ⛔ **"样本不足"** | ⭐ **可以真正检验** |

## ⚠ 因子定义（⚠ 三个版本）
| 版本 | 定义 |
|---|---|
| **C1** | ⭐ `close_basis_rate` 的**水平**（⚠️ 升水/贴水）|
| **C2** | ⭐ `close_basis_rate` 的 **20 日变化**（⚠️ 走强/走弱）|
| **C3** | ⭐ `close_basis_rate` 的 **60 日 z 分** |
⚠️ **目标**：⭐ 次日段收益 `close(d)/open(d) − 1`（⚠️ 与主策略同口径）
"""
from __future__ import annotations

import collections
import datetime as dt
import math
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
BDB = r"<EXCLUDED_DATA_ROOT>\database\fuyao_basis.db"
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
COST = 0.00020


def st(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, 0)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 基差因子检验（⚠ 每品种 1,240 条 · 5 年）")
    print("═" * 104)
    bc = sqlite3.connect(f"file:{BDB}?mode=ro", uri=True)
    rows = list(bc.execute(
        "SELECT thscode, variety, spot_indicator_id, date, close_basis_rate "
        "FROM futures_basis WHERE close_basis_rate IS NOT NULL ORDER BY thscode, date"))
    bc.close()
    print("  ⭐ 基差记录 = **%d 条**" % len(rows))
    byser = collections.defaultdict(list)
    for ts, vn, sid, d, br in rows:
        byser[(ts, sid)].append((d, br))
    print("  ⭐ 序列数（thscode × 现货源）= **%d**" % len(byser))
    print()
    # ⭐ 国内行情（⚠ 用主连）
    conn = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    px = {}
    for s, in conn.execute("SELECT DISTINCT symbol FROM futures_daily"):
        px[s] = list(conn.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date", (s,)))
    conn.close()
    # ⭐ thscode（RBZL.SHF）⇒ 品种（rb）⚠️ 去 `ZL` 后缀 + 试小写/大写
    obs = []
    for (ts, sid), ser in byser.items():
        base = ts.split(".")[0]
        stem = base[:-2] if base.upper().endswith("ZL") else base
        var = None
        for cand in (stem.lower(), stem.upper(), stem):
            if cand in px:
                var = cand
                break
        if var is None:
            continue
        if len(ser) < 300:
            continue
        ser = sorted(ser)
        dates = [d for d, _ in ser]
        vals = [b for _, b in ser]
        p = {d: (o, c) for d, o, c in px[var]}
        ds = sorted(p)
        for i in range(61, len(ser) - 1):
            d, br = ser[i]
            # ⭐ 目标：⭐ 次日段
            nxt = [x for x in ds if x > d]
            if not nxt:
                continue
            nd = nxt[0]
            o, c = p[nd]
            if not o or not c:
                continue
            seg = c / o - 1.0
            if abs(seg) > 0.15:
                continue
            # ⭐ 因子
            w20 = vals[i - 20:i]
            w60 = vals[max(0, i - 60):i]
            chg = br - vals[i - 20] if len(w20) >= 20 else None
            mu = sum(w60) / len(w60) if w60 else 0
            sd = math.sqrt(sum((x - mu) ** 2 for x in w60) / (len(w60) - 1)) if len(w60) > 2 else 0
            z = (br - mu) / sd if sd else None
            obs.append((d, var, br, chg, z, seg))
    print("  ⭐ 观测 **%d** · 品种 **%d**" % (len(obs), len({x[1] for x in obs})))
    print()
    if len(obs) < 200:
        print("  ⛔ 样本不足（⚠️ 可能基差还没抓完 ⇒ 后台在跑）")
        return 2
    print("  ── ⭐ 三个版本（⚠ 顺/逆 都测）──")
    print("     %-26s %8s %12s %9s %10s" % ("因子", "数量", "净收益", "t", "胜率"))
    print("     " + "-" * 68)
    vers = [
        ("C1 水平 顺（升水→做多）", lambda x: 1.0 if x[2] > 0 else -1.0),
        ("C1 水平 逆（升水→做空）", lambda x: -1.0 if x[2] > 0 else 1.0),
        ("C2 20日变化 顺", lambda x: (1.0 if x[3] > 0 else -1.0) if x[3] is not None else 0.0),
        ("C2 20日变化 逆", lambda x: (-1.0 if x[3] > 0 else 1.0) if x[3] is not None else 0.0),
        ("C3 z分 顺", lambda x: (1.0 if x[4] > 0 else -1.0) if x[4] is not None else 0.0),
        ("C3 z分 逆", lambda x: (-1.0 if x[4] > 0 else 1.0) if x[4] is not None else 0.0),
    ]
    for nm, sf in vers:
        ys = [sf(x) * x[5] - COST for x in obs if sf(x) != 0]
        mu, t, n = st(ys)
        win = sum(1 for y in ys if y > 0) / len(ys) if ys else 0
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     %-26s %8d %+11.4f%% %+8.2f %9.1f%% %s" % (nm, n, mu * 100, t, win * 100, vd))
    print()
    # ⭐ 分段
    print("  ── ⭐ C1 水平顺 的分段 ──")
    for lab, lo, hi in (("2021~2022", "2021", "2022"), ("2023~2024", "2023", "2024"),
                        ("⭐ 2025~2026", "2025", "2026")):
        sub = [(1.0 if x[2] > 0 else -1.0) * x[5] - COST for x in obs if lo <= x[0][:4] <= hi]
        mu, t, n = st(sub)
        print("     ⭐ %-12s n=%-5d 净 %+.4f%% · t **%+.2f**" % (lab, n, mu * 100, t))
    print()
    # ⭐ 逐品种
    print("  ── ⭐ C1 水平顺 的逐品种 ──")
    byv = collections.defaultdict(list)
    for x in obs:
        byv[x[1]].append((1.0 if x[2] > 0 else -1.0) * x[5] - COST)
    rws = [(v, *st(x)) for v, x in byv.items() if len(x) >= 200]
    rws.sort(key=lambda r: -r[2])
    pos = sum(1 for _, m, _, _ in rws if m > 0)
    print("     ⭐ 品种 %d · ⭐ **正 %d（%.0f%%）**" % (len(rws), pos,
          100.0 * pos / len(rws) if rws else 0))
    print("     ⭐ 最好 6：%s" % " ".join("%s:%+.3f%%(t=%+.1f)" % r[:3] for r in rws[:6]))
    print("     ⛔ 最差 4：%s" % " ".join("%s:%+.3f%%(t=%+.1f)" % r[:3] for r in rws[-4:]))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **`close_basis_rate` 符号约定待确证**")
    print("     ② ⚠ **现货价可能有发布延迟**（⚠️ `spot_publish_date`）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
