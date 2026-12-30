# -*- coding: utf-8 -*-
"""精确二项（符号检验）功效/样本量计算（S5 决策用，补充 _mc4_eval_power.py 的正态近似）。
用法:
  python -X utf8 scripts/_mc4_exact_power.py --selftest
  python -X utf8 scripts/_mc4_exact_power.py --table
  python -X utf8 scripts/_mc4_exact_power.py --n 107 --p1 0.65
定义：配对胜率 tie=0.5，非平局对做双侧精确符号检验 H0: p=0.5；alpha=0.05。
"""
from __future__ import annotations
import argparse, math
from math import comb

def reject_regions(n: int, p0: float = 0.5, alpha: float = 0.05):
    pmf = [comb(n, k) * (p0 ** k) * ((1 - p0) ** (n - k)) for k in range(n + 1)]
    cum = 0.0; k_low = -1
    for k in range(n + 1):
        if cum + pmf[k] <= alpha / 2 + 1e-15:
            cum += pmf[k]; k_low = k
        else:
            break
    cum = 0.0; k_high = n + 1
    for k in range(n, -1, -1):
        if cum + pmf[k] <= alpha / 2 + 1e-15:
            cum += pmf[k]; k_high = k
        else:
            break
    return k_low, k_high

def power(n: int, p1: float = 0.65, p0: float = 0.5, alpha: float = 0.05) -> float:
    if n <= 0:
        return 0.0
    kl, kh = reject_regions(n, p0, alpha)
    pw = 0.0
    for k in range(0, kl + 1):
        pw += comb(n, k) * (p1 ** k) * ((1 - p1) ** (n - k))
    for k in range(kh, n + 1):
        pw += comb(n, k) * (p1 ** k) * ((1 - p1) ** (n - k))
    return pw

def min_n(p1: float = 0.65, target: float = 0.8, p0: float = 0.5, alpha: float = 0.05, nmax: int = 500):
    for n in range(1, nmax + 1):
        if power(n, p1, p0, alpha) >= target:
            return n
    return None

def mde_at_n(n: int, target: float = 0.8, p0: float = 0.5, alpha: float = 0.05):
    # smallest p1 > p0 with power >= target, scan 0.001
    for i in range(1, 500):
        p1 = p0 + i / 1000.0
        if power(n, p1, p0, alpha) >= target:
            return round(p1 - p0, 3), round(p1, 3)
    return None

def selftest() -> int:
    # monotone power in n and p1; exact known values recomputed
    p85, p90, p107, p108 = power(85), power(90), power(107), power(108)
    n80 = min_n(0.65, 0.8)
    ok = (p85 < p90 < p107 < p108) and (n80 == 90) and (0.80 <= pored(p90) <= 0.83)
    print("EXACT_POWER_SELFTEST", "PASS" if ok else "FAIL",
          {"p85": round(p85, 4), "p90": round(p90, 4), "p107": round(p107, 4),
           "p108": round(p108, 4), "min_n_80": n80, "mde_n27": mde_at_n(27)})
    return 0 if ok else 1

def pored(x: float) -> float:
    return round(x, 4)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--table", action="store_true")
    ap.add_argument("--n", type=int); ap.add_argument("--p1", type=float, default=0.65)
    ap.add_argument("--p0", type=float, default=0.5); ap.add_argument("--alpha", type=float, default=0.05)
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if a.table:
        for n in [27, 85, 90, 100, 107, 108, 115, 135]:
            print(n, round(power(n, a.p1, a.p0, a.alpha), 4))
        print("min_n p1=0.65 target0.8:", min_n(0.65, 0.8, a.p0, a.alpha))
        print("mde_at_n 27 target0.8:", mde_at_n(27))
        print("mde_at_n 107 target0.8:", mde_at_n(107))
        return 0
    if a.n:
        print({"n": a.n, "p1": a.p1, "power": round(power(a.n, a.p1, a.p0, a.alpha), 4),
               "reject": reject_regions(a.n, a.p0, a.alpha)})
        return 0
    print(__doc__); return 2

if __name__ == "__main__":
    raise SystemExit(main())
