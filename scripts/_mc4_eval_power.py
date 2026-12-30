# -*- coding: utf-8 -*-
"""功效/样本量计算（v1.5 预注册用；配对胜率主指标 PGRS）
用法：python -X utf8 scripts/_mc4_eval_power.py --mde 0.15 --power 0.8 --alpha 0.05 --attrition 0.2
公式（二项近似，双侧）：n = (z_{1-a/2}*sqrt(p0(1-p0)) + z_{power}*sqrt(p1(1-p1)))^2 / (p1-p0)^2
--selftest 验证 MDE=0.15→~85 可评配对（再按 20% 上浮 → ~106）
"""
from __future__ import annotations
import argparse, math


def z(p):
    # inverse normal CDF via erfinv approximation (Acklam)
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02, 1.383577518672690e+02,
         -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02, 6.680131188771972e+01,
         -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00, -2.549732539343734e+00,
         4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00]
    p_low, p_high = 0.02425, 1 - 0.02425
    if p < p_low:
        q = math.sqrt(-2 * math.log(p)); return (((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
    if p <= p_high:
        q = p - 0.5; r = q * q
        return (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5])*q / (((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1)
    q = math.sqrt(-2 * math.log(1 - p)); return -(((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)


def n_pairs(mde, power=0.8, alpha=0.05, p0=0.5):
    p1 = p0 + mde
    za, zb = z(1 - alpha / 2), z(power)
    return (za * math.sqrt(p0 * (1 - p0)) + zb * math.sqrt(p1 * (1 - p1))) ** 2 / (mde ** 2)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--mde", type=float, default=0.15)
    ap.add_argument("--power", type=float, default=0.8); ap.add_argument("--alpha", type=float, default=0.05)
    ap.add_argument("--attrition", type=float, default=0.2); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        n1 = n_pairs(0.15); n2 = n_pairs(0.10); infl1 = math.ceil(n1 / (1 - a.attrition))
        ok = 80 <= n1 <= 90 and 185 <= n2 <= 200 and infl1 >= 100
        print("POWER_SELFTEST", "PASS" if ok else "FAIL", {"mde0.15_eval_pairs": round(n1, 1), "mde0.15_with_20pct": infl1,
              "mde0.10_eval_pairs": round(n2, 1), "mde0.10_with_20pct": math.ceil(n2 / (1 - a.attrition))})
        return 0 if ok else 1
    n = n_pairs(a.mde, a.power, a.alpha)
    print({"mde": a.mde, "power": a.power, "alpha": a.alpha, "evaluable_pairs": round(n, 1),
           "with_attrition": math.ceil(n / (1 - a.attrition)), "attrition": a.attrition})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
