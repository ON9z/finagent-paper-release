"""#5 单数学干预效应矩阵: 12 干预 × 23 已证伪因子 的 Δsharpe/verdict/keep。

对应方法论第 1 层「基于单数学，推断出对其影响」: 对每个死因子, 逐个 12 干预单扫(tune),
看每个干预把 baseline sharpe 往哪推(Δsharpe)、是平台还是边界(verdict)、keep 缩到多少。
全部从 _rawseries_*.npz 缓存读(不回测、不加载 qfq df, 秒级), 内存 ~100MB。

输出 scripts/_single_math_effects.json + 打印「干预 × 因子」效应矩阵 + 每干预汇总。
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent import param_tuner as pt

H = 20
DEAD_FACTORS = {
    "ret": "high", "rel_ret": "high", "turnover_avg": "high",
    "turnover_zscore": "high", "vol_ratio": "high", "close_pos": "high",
    "ret_vol": "high", "gap": "low",
    "pe_ttm": "low", "pb": "low", "ps_ttm": "low", "pcf_ncf": "low",
    "main_net_flow": "high", "super_large_flow": "high", "moneyflow_surge": "high",
    "roe": "high", "roa": "high", "net_margin": "high",
    "revenue_growth": "high", "profit_growth": "high", "debt_to_asset": "low",
    "analyst_rating": "low", "rating_upgrade": "high",
}
OUT = "scripts/_single_math_effects.json"


def main():
    market = pt._load_market()
    out = {}
    # 矩阵行 = 因子, 列 = 干预的 Δsharpe; 另存 verdict
    for name, direction in DEAD_FACTORS.items():
        net, dates, _, _ = pt._backtest_factor(name, direction, H)  # 读 npz 缓存
        inp = pt._prep_inputs(net, dates, market)
        b = pt._eval(net, np.ones(len(net)), H)
        b_sharpe = b["sharpe"]
        rec = {"baseline_sharpe": b_sharpe, "baseline_max_dd": b["max_dd"], "iv": {}}
        for iv in pt.INTERVENTIONS:
            t = pt.tune(net, inp, iv, H)
            m = t.get("metrics") or {}
            dsharpe = None
            if m.get("sharpe") is not None and b_sharpe is not None:
                dsharpe = round(m["sharpe"] - b_sharpe, 4)
            rec["iv"][iv] = {
                "verdict": t.get("verdict"), "tuned": t.get("tuned"),
                "dsharpe": dsharpe, "sharpe": m.get("sharpe"),
                "keep": m.get("keep"), "max_dd": m.get("max_dd"),
                "plateau_frac": t.get("plateau_frac"),
            }
        out[name] = rec

    with open(OUT, "w", encoding="utf-8") as fp:
        json.dump(out, fp, ensure_ascii=False, indent=2, default=str)

    # ── 打印 1: Δsharpe 矩阵(因子 × 干预) ──
    ivs = list(pt.INTERVENTIONS)
    print("\n=== Δsharpe 矩阵(行=因子, 列=干预; 正=改善/负=恶化) ===")
    hdr = "因子".ljust(16) + "base".ljust(8) + "".join(f"{i[:4]:>7}" for i in ivs)
    print(hdr)
    for name in DEAD_FACTORS:
        rec = out[name]
        line = name.ljust(16) + f"{rec['baseline_sharpe']:>7.3f} "
        for iv in ivs:
            d = rec["iv"][iv]["dsharpe"]
            line += f"{d:>7.3f}" if d is not None else "   —  "
        print(line)

    # ── 打印 2: 每干预汇总(有多少因子 Δsharpe>0 / verdict 分布) ──
    print("\n=== 每干预汇总: 正效应因子数 / verdict 分布 ===")
    print(f"{'干预':14s} {'正Δ>0':>6s} {'plateau':>8s} {'peak':>6s} {'boundary':>9s} {'no_data':>8s}")
    for iv in ivs:
        pos = sum(1 for n in DEAD_FACTORS
                  if (out[n]["iv"][iv]["dsharpe"] or 0) > 0)
        vd = {}
        for n in DEAD_FACTORS:
            v = out[n]["iv"][iv]["verdict"] or "none"
            vd[v] = vd.get(v, 0) + 1
        print(f"{iv:14s} {pos:>6d} {vd.get('plateau',0):>8d} {vd.get('peak',0):>6d} "
              f"{vd.get('boundary',0):>9d} {vd.get('no_data',0):>8d}")

    # ── 打印 3: 每因子「单数学最强改善」TOP3(供推断) ──
    print("\n=== 每因子单数学 Δsharpe 最强 TOP3 ===")
    for name in DEAD_FACTORS:
        rec = out[name]
        ranked = sorted(rec["iv"].items(), key=lambda kv: -(kv[1]["dsharpe"] or -99))
        top = [(k, v["dsharpe"], v["verdict"], v["keep"]) for k, v in ranked[:3]]
        print(f"{name:16s} " + "  ".join(
            f"{k}({d:+.3f}/{vd}/k={kp if kp is None else round(kp,2)})"
            for k, d, vd, kp in top))
    print(f"\n完成 → {OUT}", flush=True)


if __name__ == "__main__":
    main()
