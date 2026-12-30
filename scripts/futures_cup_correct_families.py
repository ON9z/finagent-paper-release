# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 正确的"信号族 × 持有期"（⚠ S4 时序 · 判据 = 毛收益 > 成本）。

## 为什么（⚠ 轮 12 定案后唯一剩下的研究路）
⭐ 正确核（S4）给出：⭐ **毛 +0.0473%/日** vs **成本 0.0540%/日** ⇒ ⛔ 净 −0.0067%/日 ✓
⇒ ⭐ **所以判据变成**：⭐ **毛日均必须 > 0.0540%** ⇒ ⚠ 即**比现状高 14%** ✓
⭐ **而提高毛收益的两条路**：
| # | 路 | 换手 | 成本 |
|---|---|---|---|
| **1** | ⭐ **降低换手**（⚠ 持有 N 日 ⇒ 成本 ÷N） | 1/N | 0.054/N |
| **2** | ⭐ **换信号族**（⚠ 找毛收益更高的） | 1.0 | 0.054 |

⇒ ⭐⭐ **本器同时扫两者**（⚠ 用【正确 S4 时序】）✓

## ⚠ S4 时序（⚠ 轮 12 验过唯一与锚点对齐）
```
⭐ 信号(d)：⭐ 段收益(d) 的横截面 z 分取负（⚠ 段收益 = close_d/open_d − 1）
⭐ 进场：  ⭐ **15:00(d)**   出场：⭐ **15:00(d+1)**（⚠ 持 24h）
⭐ 收益：  ⭐ `close_{d+1}/close_d − 1`
```
⚠ **持有 N 日的正解**：⭐ **腿固定 N 日** ⇒ ⭐ **收益 = `close_{d+N}/close_d − 1`**（⚠ 每天仍按当日盯市估值）✓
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
CAP = 5_000_000.0
FEE = 0.70
ANN = math.sqrt(250)
TRAIN_END = "2023-12-31"
CAP_N1 = 400_000
TOPN = 8
EDGE = 0.000972
# ⚠⚠ 我此前把这里写成 0.0000540 ⇒ ⛔ 差 10 倍！
# ⭐ 正确：`2 × (0.70 + 2.0) bps = 5.4 bps = 0.054% = 0.000540`
COST_DAILY = 0.000540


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
    print("⭐⭐⭐⭐⭐ 正确的信号族 × 持有期（⚠ S4 时序）")
    print("═" * 108)
    print("  ⭐ 判据：⭐ **毛日均 > %.4f%%**（⚠ 成本 · 换手 1.0）" % (COST_DAILY * 100))
    print("  ⭐ 现状：⭐ 毛 +0.0473%% ⇒ ⛔ **净 −0.0067%%/日**")

    def fam_sig(s, d, fam, L):
        """⭐ 信号（⚠ 事前可得 · S4 时序）"""
        arr = S[s]
        i = IDX[s].get(d)
        if i is None or i < L + 62:
            return None
        tot = 0.0
        for j in range(L):
            k = i - j
            if k < 1:
                return None
            _d1, o1, _h1, _l1, c1, _v1 = arr[k]
            p0 = arr[k - 1][4]
            if fam == "A":
                if not o1 or o1 <= 0 or not c1:
                    return None
                tot += c1 / o1 - 1.0
            elif fam == "B":
                if not o1 or not p0:
                    return None
                tot += o1 / p0 - 1.0
            elif fam == "C":
                if not c1 or not p0:
                    return None
                tot += c1 / p0 - 1.0
            else:
                if not c1 or not p0:
                    return None
                tot += c1 / p0 - 1.0
        return tot

    # ⭐ 预计算：每个 symbol 的 close 序列
    def close_at(s, d, off):
        arr = S[s]
        i = IDX[s].get(d)
        if i is None or i + off >= len(arr):
            return None
        return arr[i + off][4]

    print()
    print("  ── ⭐ **扫 信号族 × 形成期 L × 持有 N**（⚠ 毛日均%名义）──")
    print("  %-5s %-4s %-4s %12s %14s %14s %10s"
          % ("族", "L", "N", "毛日均(元)", "毛日均%名义", "成本%名义", "净"))
    print("  " + "─" * 70)
    best = None
    for fam, flab in (("A", "A段反转"), ("B", "B夜盘反转"), ("C", "C全日反转"),
                      ("D", "D动量")):
        for L in (1, 2, 3):
            for N in (1, 2, 3, 6, 10, 15):
                g_tot, n_tot, nd = 0.0, 0.0, 0
                for d in days:
                    # ⭐ 品种池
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
                    if len(t) < 2 * TOPN:
                        continue
                    rk = sorted(t, key=lambda k: -t[k])
                    UNIV = rk[:int(len(rk) * 0.7)]
                    sig, n1 = {}, {}
                    for s in UNIV:
                        sv = fam_sig(s, d, fam, L)
                        if sv is None or abs(sv) > 0.5:
                            continue
                        c0 = close_at(s, d, 0)
                        cN = close_at(s, d, N)
                        if c0 is None or cN is None or c0 <= 0:
                            continue
                        sig[s] = -sv if fam != "D" else sv
                        n1[s] = c0 * spec[s]["mult"]
                    if len(sig) < 2 * TOPN:
                        continue
                    vv = list(sig.values())
                    mu = sum(vv) / len(vv)
                    sd = math.sqrt(sum((x - mu) ** 2 for x in vv) / (len(vv) - 1)) or 1e-9
                    zz = {s: (sig[s] - mu) / sd for s in sig}
                    order = sorted(zz, key=lambda s: -zz[s])
                    g, n, ok = 0.0, 0.0, True
                    for side, names in (("long", order[:TOPN]), ("short", order[-TOPN:])):
                        for s in names:
                            c0 = close_at(s, d, 0)
                            cN = close_at(s, d, N)
                            if c0 is None or cN is None or c0 <= 0:
                                ok = False
                                break
                            rr = cN / c0 - 1.0
                            if abs(rr) > 0.6:
                                ok = False
                                break
                            g += (1 if side == "long" else -1) * n1[s] * rr
                            n += n1[s]
                        if not ok:
                            break
                    if not ok or n <= 0:
                        continue
                    g_tot += g / N          # ⚠ 摊到每日
                    n_tot += n
                    nd += 1
                if nd < 500:
                    continue
                gm = g_tot / nd
                nm = n_tot / nd
                gr = gm / nm
                cd = COST_DAILY / N
                net = gr - cd
                if best is None or net > best[0]:
                    best = (net, fam, L, N, gr, cd)
                if net > 0 or (fam == "A" and L == 1):
                    print("  %-5s %-4d %-4d %+12.0f %13.4f%% %13.4f%% %10s"
                          % (flab, L, N, gm, gr * 100, cd * 100,
                             ("⭐ +%.4f%%" % (net * 100)) if net > 0
                             else ("⛔ %.4f%%" % (net * 100))))
        print()
    print("  ── ⭐⭐⭐ 判据（⚠ 毛日均 − 成本 > 0）──")
    if best:
        net, fam, L, N, gr, cd = best
        print("     ⭐ **最优：族 %s · L=%d · N=%d** ⇒ 毛 **%.4f%%** − 成本 **%.4f%%** = "
              "**%+.4f%%/日**" % (fam, L, N, gr * 100, cd * 100, net * 100))
        print("     ⇒ %s" % ("⭐⭐ **净为正 ⇒ 可继续研究**" if net > 0
                             else "⛔ **净仍为负 ⇒ 全空间无解**"))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ 持有期的毛收益按 `close_{d+N}/close_d` 摊到 N 日（⚠ 近似）")
    print("     ② ⚠ 成本按 0.0540%%/N（⚠ 换手 1/N）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
