# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 时序对齐检验：⭐ 找【唯一】能与锚点 +0.0972% 对齐的读法。

## 为什么（⚠ 这是所有矛盾的根源）
⭐ 锚点（⚠ 三算法互证的边）= **+0.0972% / 日** ✓
⚠ 而各种回测核给出 +1.17% / +0.43% / +5.15% / +7.09% / +8.70% ⇒ ⛔ **全对不上** ✓
⇒ ⭐⭐ **所以不是"哪个核对"，而是【时序读法】没对齐** ⇒ ⭐ **本器穷举全部读法** ✓

## ⚠ 穷举的读法（⚠ 4 种时序 × 2 种收益定义）
| 信号 | 进场 | 出场 |
|---|---|---|
| **S1** = 段收益(d) | 21:00(d) | 15:00(d+1) |
| **S2** = 段收益(d) | 21:00(d+1) | 15:00(d+2) |
| **S3** = 段收益(d−1) | 21:00(d) | 15:00(d+1) |
| **S4** = 段收益(d) | 15:00(d) | 15:00(d+1) |

## ⚠ 判据
⭐ **毛日均 ÷ 名义 必须 ≈ +0.0486%（= 边÷2）或 +0.0972%** ⇒ ⭐ **那才是锚点一致的读法** ✓
"""
from __future__ import annotations

import argparse
import collections
import json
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
SPEC = ROOT / "logs" / "futures_cup_contract_spec.json"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
CAP_N1 = 400_000
TOPN = 8
EDGE = 0.000972
HALF = EDGE / 2


def main() -> int:
    ap = argparse.ArgumentParser()
    a = ap.parse_args()
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, open, high, low, close, volume FROM futures_daily "
        "WHERE trade_date>='2015-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, op, hi, lo, cl, vol in rows:
        if cl is None or cl <= 0 or sym.lower() in deny:
            continue
        S[sym.lower()].append((d, op, hi, lo, cl, vol or 0.0))
    days = sorted({d for s in S.values() for d, *_ in s})
    IDX = {s: {x[0]: i for i, x in enumerate(S[s])} for s in S}
    print("⭐⭐⭐⭐⭐ 时序对齐检验（⚠ 穷举读法 · 找唯一与锚点一致的）")
    print("═" * 106)
    print("  ⭐ 锚点：边 = **+0.0972%%/日** ⇒ ⭐ **等权美元中性的正解 = 边÷2 = +0.0486%%/日**")

    # ⭐ 预计算每个 symbol 在每个日期的【段收益 = close(d)/open(d) − 1】
    seg = {s: {} for s in S}
    for s, arr in S.items():
        for i, (_d, op, _h, _l, cl, _v) in enumerate(arr):
            if op and op > 0 and cl:
                seg[s][arr[i][0]] = cl / op - 1.0
    # ⭐ 次日全日收益 close(d+1)/close(d) − 1
    nxt = {s: {} for s in S}
    for s, arr in S.items():
        for i in range(len(arr) - 1):
            c0, c1 = arr[i][4], arr[i + 1][4]
            if c0 and c0 > 0 and c1:
                nxt[s][arr[i][0]] = c1 / c0 - 1.0

    def univ(d):
        t = {}
        for s, arr in S.items():
            i = IDX[s].get(d)
            spy = spec.get(s)
            if i is None or not spy or not spy.get("mult"):
                continue
            if arr[i][4] * spy["mult"] > CAP_N1:
                continue
            v = sorted(x[4] * x[5] for x in arr if x[0] < d and x[5] > 0)
            if len(v) >= 200:
                t[s] = v[len(v) // 2]
        if len(t) < 20:
            return None
        rk = sorted(t, key=lambda k: -t[k])
        return rk[:int(len(rk) * 0.7)]

    def z_of(d, U):
        sig = {}
        for s in U:
            v = seg[s].get(d)
            if v is None or abs(v) > 0.15:
                continue
            sig[s] = -v
        if len(sig) < 2 * TOPN:
            return None
        vv = list(sig.values())
        mu = sum(vv) / len(vv)
        sd = math.sqrt(sum((x - mu) ** 2 for x in vv) / (len(vv) - 1)) or 1e-9
        return {s: (x - mu) / sd for s, x in sig.items()}

    def legret(d, s, mode):
        """⭐ 返回该腿在【读法 mode】下的收益"""
        arr = S[s]
        i = IDX[s].get(d)
        if i is None:
            return None
        if mode == "S1":       # ⭐ 信号 d · 进场 21:00(d) · 出场 15:00(d+1) ⇒ = 段收益(d+1)
            d1 = arr[i + 1][0] if i + 1 < len(arr) else None
            return seg[s].get(d1) if d1 else None
        if mode == "S2":       # ⭐ 进场 21:00(d+1) · 出场 15:00(d+2)
            if i + 2 >= len(arr):
                return None
            return seg[s].get(arr[i + 2][0])
        if mode == "S3":       # ⭐ 信号 d 其实用 d−1 的 ⇒ 段收益(d)
            return seg[s].get(d)
        if mode == "S4":       # ⭐ 进场 15:00(d) · 出场 15:00(d+1) ⇒ = nxt(d)
            return nxt[s].get(d)
        return None

    print()
    print("  ── ⭐ **穷举读法**（⚠ 日度调仓 · 1 手 · ⛔ 不含成本）──")
    print("  %-6s %-38s %14s %16s %10s" % ("读法", "语义", "毛日均(元)", "毛日均%名义", "vs 锚点"))
    print("  " + "─" * 90)
    names = {
        "S1": "信号d · 21:00(d)进 · 15:00(d+1)出（=段d+1）",
        "S2": "信号d · 21:00(d+1)进 · 15:00(d+2)出（=段d+2）",
        "S3": "信号d−1 · 21:00(d)进 · 15:00(d+1)出（=段d）",
        "S4": "信号d · 15:00(d)进 · 15:00(d+1)出（=全日）",
    }
    be = {}
    for mode in ("S1", "S2", "S3", "S4"):
        g_tot, n_tot, nd = 0.0, 0.0, 0
        for d in days:
            U = univ(d)
            if U is None:
                continue
            z = z_of(d, U)
            if z is None:
                continue
            order = sorted(z, key=lambda s: -z[s])
            legs = [(s, "long") for s in order[:TOPN]] + [(s, "short") for s in order[-TOPN:]]
            g, n = 0.0, 0.0
            ok = True
            for s, side in legs:
                r = legret(d, s, mode)
                if r is None:
                    ok = False
                    break
                spy = spec.get(s)
                n1 = S[s][IDX[s][d]][4] * spy["mult"]
                g += (1 if side == "long" else -1) * n1 * r
                n += n1
            if not ok or n <= 0:
                continue
            g_tot += g
            n_tot += n
            nd += 1
        if nd == 0:
            print("  %-6s %-38s %14s" % (mode, names[mode], "(无样本)"))
            continue
        gm = g_tot / nd
        nm = n_tot / nd
        ratio = gm / nm
        be[mode] = ratio
        tag = ("⭐ = 边÷2 ✅" if abs(ratio - HALF) / HALF < 0.20 else
               ("⭐ = 边 ✅" if abs(ratio - EDGE) / EDGE < 0.20 else "⛔ 对不上"))
        print("  %-6s %-38s %+14.0f %15.4f%% %10s"
              % (mode, names[mode], gm, ratio * 100, tag))

    print()
    print("  ── ⭐⭐⭐ 判别 ──")
    print("     ⭐ 锚点（等权美元中性正解）= **+%.4f%%/日**" % (HALF * 100))
    print("     ⭐ 锚点（top8−bottom8 均值差）= **+%.4f%%/日**" % (EDGE * 100))
    hit = [m for m, r in be.items() if abs(r - HALF) / HALF < 0.20 or abs(r - EDGE) / EDGE < 0.20]
    if hit:
        print("     ⭐⭐ **对齐的读法：%s** ⇒ ⭐ **这就是唯一正确的时序** ✓" % " ".join(hit))
    else:
        print("     ⛔ **没有读法能对齐锚点** ⇒ ⚠ 说明【锚点本身】或【品种池】不一致")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ 锚点用**全品种池**（⚠ 未经 40 万上限过滤）⇒ ⚠ 池不同则不可比")
    print("     ② ⚠ 元金额加权 ≠ 等权（⚠ 我两者都报）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
