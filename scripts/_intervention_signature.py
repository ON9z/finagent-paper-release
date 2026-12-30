"""#6 干预效应签名 + 耦合矩阵(方法论第1层「验证影响先」的落地)。

用户 09-09 三点方法论:
  (1) 一个滑块动多个指标(回撤/sharpe/keep/换手/net/t_nw 是举例, 不止这些), 要组合来平衡 → 先验证影响。
  (2) 死区控制: 指标在合理带内不动, 掉出才调; 带 = plateau 区(主指标对参数不敏感处)。
  (3) 不可能一条直线 → 带吸收噪声, 不追完美。

对每个干预在 spec[lo,hi] 上扫 N=25 点(均匀, 比 tune 的 9 粗扫更密以拿干净曲线), 输出:
  - response curves: 6 指标随参数的整条曲线(不是标量)
  - plateau_band: 主指标在 max-tol 内的参数区间(合理带/死区; tol 与 tune 同口径 TOL)
  - sensitivity: 每指标对参数的 swing(全扫程 range) + direction(线性斜率符号) + slope
  - coupling matrix: 12 干预 × 6 指标 的 signed swing, 回答「超带时拧哪颗螺丝、往哪拧」

换手率(turnover)= overlay 权重序列的 mean|Δw|(二值闸门=翻转率, 连续闸门=平均调仓量),
回答「这个滑块会带来多少交易」。注意: 这是叠加层自身的换手, 不含底层因子自己的换手。

读 _rawseries_*.npz 缓存, 秒级, 不回测, 内存 ~100MB。

用法(项目根目录, 可指定因子子集, 默认全部 28 因子):
  python scripts/_intervention_signature.py dt_inst_net
  python scripts/_intervention_signature.py dt_inst_net size ma_filter  # 因子名过滤
"""
from __future__ import annotations

import json
import sys
from datetime import date

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent import param_tuner as pt

H = 20
N_SWEEP = 25
METRICS = ["sharpe", "max_dd", "keep", "turnover", "net", "t_nw"]
OUT = "scripts/_intervention_signature.json"

# 28 因子: 5 观察 + 23 已证伪(方向 = 各 description 声明的原始 alpha 假设方向)
FACTORS = {
    "dt_inst_net": "high", "size": "low", "analyst_upside": "high",
    "insider_net": "low", "smart_analyst": "high",
    "ret": "high", "rel_ret": "high", "turnover_avg": "high",
    "turnover_zscore": "high", "vol_ratio": "high", "close_pos": "high",
    "ret_vol": "high", "gap": "low",
    "pe_ttm": "low", "pb": "low", "ps_ttm": "low", "pcf_ncf": "low",
    "main_net_flow": "high", "super_large_flow": "high", "moneyflow_surge": "high",
    "roe": "high", "roa": "high", "net_margin": "high",
    "revenue_growth": "high", "profit_growth": "high", "debt_to_asset": "low",
    "analyst_rating": "low", "rating_upgrade": "high",
}


def _turnover(w: np.ndarray) -> float:
    """overlay 权重序列的 mean|Δw|: 二值闸门≈翻转率, 连续闸门≈平均调仓量。"""
    w = np.nan_to_num(np.asarray(w, dtype=float))
    if len(w) < 2:
        return 0.0
    return float(np.mean(np.abs(np.diff(w))))


def _eval_full(net, w, h):
    m = pt._eval(net, w, h)
    m["turnover"] = _turnover(w)
    return m


def _signature(net, inp, name, h, n=N_SWEEP):
    spec = pt.INTERVENTIONS[name]
    xs = np.linspace(spec["lo"], spec["hi"], n)
    curves = {k: [] for k in METRICS}
    for x in xs:
        w = pt._weight(name, float(x), inp)
        m = _eval_full(net, w, h)
        for k in METRICS:
            curves[k].append(m.get(k))
    # 灵敏度: swing(全扫程 range) + direction(线性斜率符号) + slope
    sens = {}
    for k in METRICS:
        y = np.array(curves[k], dtype=float)
        finite = np.isfinite(y)
        if finite.sum() < 2:
            sens[k] = {"swing": None, "direction": None, "slope": None}
            continue
        swing = float(np.nanmax(y) - np.nanmin(y))
        slope = float(np.polyfit(xs[finite], y[finite], 1)[0])
        sens[k] = {"swing": round(swing, 4),
                   "direction": 1 if slope > 0 else -1,
                   "slope": round(slope, 6)}
    # 主指标 plateau 区(合理带): 平滑后主指标在 max-tol 内的参数区间
    primary = spec["primary"]
    obj = np.array(curves[primary], dtype=float)
    if spec["dir"] == "min":
        obj = -obj
    sm = pd.Series(obj).rolling(3, min_periods=1, center=True).mean().values
    tol = pt.TOL[primary]
    best = np.nanmax(sm)
    band_idx = np.where(sm >= best - tol)[0]
    plateau_band = ([float(xs[int(band_idx[0])]), float(xs[int(band_idx[-1])])]
                    if len(band_idx) else None)
    return {"dim": spec["dim"], "param": spec["param"], "primary": primary,
            "dir": spec["dir"], "lo": spec["lo"], "hi": spec["hi"],
            "xs": [round(float(x), 4) for x in xs],
            "curves": {k: [None if v is None else round(float(v), 4)
                           for v in curves[k]] for k in METRICS},
            "plateau_band": plateau_band,
            "plateau_frac": round(float(len(band_idx) / len(sm)), 3),
            "sensitivity": sens}


def _coupling_matrix(sigs: dict) -> list:
    """12 干预 × 6 指标 的 signed swing(swing × direction)。"""
    rows = []
    for name, s in sigs.items():
        row = {"intervention": name, "dim": s["dim"]}
        for k in METRICS:
            sen = s["sensitivity"][k]
            sw = sen["swing"]
            row[k] = None if sw is None else round(sw * sen["direction"], 4)
        rows.append(row)
    return rows


def main():
    if len(sys.argv) > 1:
        keep = set(sys.argv[1:])
        factors = {k: v for k, v in FACTORS.items() if k in keep}
    else:
        factors = FACTORS

    market = pt._load_market()
    out = {"asof": date.today().isoformat(), "h": H, "n_sweep": N_SWEEP,
           "metrics": METRICS, "factors": {}}

    for name, direction in factors.items():
        net, dates, _, _ = pt._backtest_factor(name, direction, H)
        if len(net) == 0:
            out["factors"][name] = {"error": "无样本"}
            print(f"\n=== {name}: 无样本, 跳过 ===", flush=True)
            continue
        if not dates.is_monotonic_increasing:
            idx = np.argsort(dates.values)
            net, dates = net[idx], dates[idx]
        inp = pt._prep_inputs(net, dates, market)
        baseline = _eval_full(net, np.ones(len(net)), H)
        sigs = {iv: _signature(net, inp, iv, H) for iv in pt.INTERVENTIONS}
        out["factors"][name] = {
            "direction": direction, "baseline": baseline, "interventions": sigs,
            "coupling": _coupling_matrix(sigs)}

        # ── 打印: 该因子耦合矩阵(12 × 6 signed swing) ──
        print(f"\n=== {name}  基线 sharpe={baseline['sharpe']} maxDD={baseline['max_dd']} "
              f"keep={baseline['keep']} turnover={baseline['turnover']} ===")
        hdr = "干预".ljust(16) + "".join(f"{m:>10}" for m in METRICS)
        print(hdr)
        for r in out["factors"][name]["coupling"]:
            line = f"{r['intervention']}({r['dim'][:1]})".ljust(16)
            for k in METRICS:
                v = r[k]
                line += (f"{v:>10.4f}" if v is not None else "       —  ")
            print(line)

    with open(OUT, "w", encoding="utf-8") as fp:
        json.dump(out, fp, ensure_ascii=False, indent=2, default=str)
    print(f"\n完成 → {OUT}", flush=True)


if __name__ == "__main__":
    main()
