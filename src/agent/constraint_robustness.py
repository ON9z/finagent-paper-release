# -*- coding: utf-8 -*-
"""L3.5 决策门 — T1 候选四层穿透检验 (P3.5)。

六关 judge 只回答「约束在 Val 上有无增量」; 但 T1 候选不能直接铺开, 必须穿透四层:

第一层 多重比较: 参数搜索空间(24) × 跨约束干预(12) 的全局 Bonferroni + BH-FDR 乐观下界。
第二层 稳健性: Val 起点滚动 / 块长 h/2·h·2h / 成本 1x·2x·3x / 延迟 1 日 / 参数邻域。
第三层 杠杆中性: mean_F vs mean_FC(门只降敞口还是加了收益) + ΔMaxDD/ΔCVaR/ΔSortino(下行尾部)。
第四层 经济成本: 年化 + 扣成本后 Δ净收益是否仍 >0。

决策门(09-11 用户): 若 BH-FDR q<0.10 且 杠杆中性后 Δsharpe>0.05 且 成本后 Δ净收益>0
→ T1 shadow(纸面跟踪, 非 T2); 否则 → T0 descriptive。

诚实边界:
- 杠杆中性: vol-scaling(F×C 波动率缩到 F)数学上 Δmean = σ_F·Δsharpe, 符号恒等于 Δsharpe,
  故纯 vol-scaling 是 Sharpe 比较的重述, 不产生新信息。真正判别「低波 β 马甲 vs 真避回撤」的是
  ① mean_FC vs mean_F(门是否减了总收益) ② ΔMaxDD/ΔCVaR/ΔSortino(下降的是下行尾部还是整体波动)。
- BH-FDR/DSR 需全量 sweep p 值向量(不在注册中心), 此处用 Bonferroni 保守替代 + BH 乐观下界(rank=1)。

spec: docs/dynamic-constraint-evolution.md; 用户 09-11 三统计误读纠正 + 四层穿透。
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent import constraint_judge as cj

_H = 20
_PERIODS = 250 / _H                 # 年化期数(每 h=20 交易日一个入场)
_EXTRA_COST = [0.0, 0.0015, 0.003, 0.0045]   # 附加摩擦压力(1x=一个双边成本, 相对 baseline 多扣)


# ── 下行指标 ────────────────────────────────────────────────────────────────
def _maxdd(x: np.ndarray) -> float:
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    nav = np.cumsum(x)
    dd = nav - np.maximum.accumulate(nav)
    return float(dd.min()) if len(dd) else 0.0


def _cvar(x: np.ndarray, q: float = 0.05) -> float:
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    if len(x) == 0:
        return 0.0
    thr = np.percentile(x, 100 * q)
    tail = x[x <= thr]
    return float(tail.mean()) if len(tail) else float(thr)


def _sortino(x: np.ndarray) -> float:
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    if len(x) < 30:
        return 0.0
    down = x[x < 0]
    dd = float(np.sqrt(np.mean(down ** 2))) if len(down) else 0.0
    return float(x.mean() / dd) if dd > 1e-12 else 0.0


# ── 四层 ────────────────────────────────────────────────────────────────────
def _layer1_multiplicity(p_pos: float) -> dict:
    """第一层: 全局多重比较(Bonferroni 保守 + BH-FDR 乐观下界)。

    参数非预注册 → k = 参数搜索空间(24) × 跨约束干预(12) = 288。
    BH-FDR 需全量 p 值, 给 rank=1 乐观下界 q = p×k(与 Bonferroni 同), 实际 q ≥ 此。
    """
    k_total = cj._PARAM_SEARCH_N * cj._N_INTERVENTIONS
    p_bonf = min(1.0, p_pos * k_total)
    q_bh = min(1.0, p_pos * k_total)   # rank=1 乐观下界
    return {
        "p_pos": round(p_pos, 4),
        "k_within": cj._PARAM_SEARCH_N, "k_cross": cj._N_INTERVENTIONS, "k_total": k_total,
        "p_bonferroni": round(p_bonf, 4), "q_bh_fdr_lower": round(q_bh, 4),
        "pass_bonf": p_bonf < 0.05, "pass_bh": q_bh < 0.10,
        "note": "BH/DSR 需全量 sweep p 值(不在注册中心); Bonferroni 保守替代; rank=1 乐观下界仍 >= 此",
    }


def _layer2_robustness(net, dates, market, constraint_id, param, h, split, w) -> dict:
    """第二层: 稳健性矩阵(Val 起点滚动 / 块长 / 成本 / 延迟 / 参数邻域)。"""
    out = {}
    net_val, w_val = net[split:], w[split:]

    # (a) Val 起点滚动: 同一 w(全序列因果, 每 w[t] 只用 ≤t), 不同 split 切点直接重切
    # 基准 = SPLIT_TUNE(0.70, 三段切分 validate 边界); 围绕 0.7 扫 0.50~0.80(>0.80 只剩 <20% 样本)
    rolls = []
    for sf in (0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80):
        s = int(len(net) * sf)
        nv, wv = net[s:], w[s:]
        b = cj._block_bootstrap_delta(nv, wv, h)
        rolls.append({"split": sf, "d_sharpe": round(b["mean"], 4), "p_pos": round(b["p_pos"], 4)})
    out["val_start_roll"] = rolls
    out["val_roll_frac_pos"] = round(sum(1 for x in rolls if x["d_sharpe"] > 0) / len(rolls), 2)

    # (b) 块长: h/2 / h / 2h
    blks = []
    for blk in (max(1, h // 2), h, 2 * h):
        b = cj._block_bootstrap_delta(net_val, w_val, blk)
        blks.append({"block": blk, "d_sharpe": round(b["mean"], 4), "p_pos": round(b["p_pos"], 4)})
    out["block_length"] = blks

    # (c) 成本压力: 每期多扣 1x/2x/3x 双边摩擦
    costs = []
    for ec in _EXTRA_COST:
        b = cj._block_bootstrap_delta(net_val - ec, w_val, h)
        costs.append({"extra_cost": ec, "d_sharpe": round(b["mean"], 4), "p_pos": round(b["p_pos"], 4)})
    out["cost_stress"] = costs

    # (d) 延迟 1 日: 用昨日权重执行
    w_delay = np.concatenate([[w_val[0]], w_val[:-1]])
    b = cj._block_bootstrap_delta(net_val, w_delay, h)
    out["delay_1d"] = {"d_sharpe": round(b["mean"], 4), "p_pos": round(b["p_pos"], 4)}

    # (e) 参数邻域: win ± 5/±10
    neigh = []
    for win in (param - 10, param - 5, param, param + 5, param + 10):
        wv = cj._weight_series(constraint_id, win, net, dates, market, h)[split:]
        b = cj._block_bootstrap_delta(net_val, wv, h)
        neigh.append({"win": int(win), "d_sharpe": round(b["mean"], 4), "p_pos": round(b["p_pos"], 4)})
    out["param_neighborhood"] = neigh
    return out


def _layer3_leverage(net_val, w_val) -> dict:
    """第三层: 杠杆中性分解。判别低波 β 马甲 vs 真避回撤。"""
    f = net_val[~np.isnan(net_val)]
    fc = (net_val * w_val)[~np.isnan(net_val)]
    mean_f, mean_fc = float(f.mean()), float(fc.mean())
    std_f, std_fc = float(f.std(ddof=1)), float(fc.std(ddof=1))
    sharpe_f, sharpe_fc = cj._sharpe(f), cj._sharpe(fc)
    mdd_f, mdd_fc = _maxdd(f), _maxdd(fc)
    cvar_f, cvar_fc = _cvar(f), _cvar(fc)
    sort_f, sort_fc = _sortino(f), _sortino(fc)
    keep = float((w_val > 0).mean())
    return {
        "mean_F": round(mean_f, 5), "mean_FC": round(mean_fc, 5),
        "mean_delta": round(mean_fc - mean_f, 5),
        "std_F": round(std_f, 5), "std_FC": round(std_fc, 5),
        "sharpe_F": round(sharpe_f, 4), "sharpe_FC": round(sharpe_fc, 4),
        "delta_sharpe": round(sharpe_fc - sharpe_f, 4),
        "maxDD_F": round(mdd_f, 4), "maxDD_FC": round(mdd_fc, 4),
        "delta_maxDD": round(mdd_fc - mdd_f, 4),   # >0 = 回撤变浅
        "CVaR_F": round(cvar_f, 4), "CVaR_FC": round(cvar_fc, 4),
        "sortino_F": round(sort_f, 4), "sortino_FC": round(sort_fc, 4),
        "delta_sortino": round(sort_fc - sort_f, 4),
        "keep": round(keep, 3),
        "verdict": "加收益(反低波马甲)" if mean_fc > mean_f else "降收益(疑低波马甲)",
    }


def _layer4_economic(mean_f, mean_fc, sharpe_fc, keep) -> dict:
    """第四层: 年化 + 扣成本后 Δ净收益(换手率感知)。

    excess_net 已扣实际摩擦; 额外成本压力按换手率分摊: F 每期满换手(×1), F×C 只持 keep 期(×keep)。
    故 Δnet_stress = (mean_fc − extra·keep) − (mean_f − extra) = Δraw + extra·(1−keep) ≥ Δraw。
    即「门降低换手(keep<1)」本身就是扣成本后的额外红利, 不是成本劣势——此前把 extra 全扣 F×C、F 不扣
    是错的(把门当成满换手, 得出假 ❌)。
    """
    ann_ret_f = mean_f * _PERIODS
    ann_ret_fc = mean_fc * _PERIODS
    ann_sharpe = sharpe_fc * np.sqrt(_PERIODS)
    extra = _EXTRA_COST[1]
    delta_raw = mean_fc - mean_f
    delta_stress = delta_raw + extra * (1.0 - keep)
    return {
        "keep": round(keep, 3),
        "annualized_return_F": round(ann_ret_f, 4),
        "annualized_return_FC": round(ann_ret_fc, 4),
        "annualized_sharpe_FC": round(ann_sharpe, 4),
        "periods_per_year": _PERIODS,
        "delta_net_raw": round(delta_raw, 5),
        "delta_net_after_cost_1x": round(delta_stress, 5),
        "pass_cost": delta_stress > 0,
        "note": "门降换手(keep<1)→扣成本后 Δ 扩大, 非劣势",
    }


# ── 主入口 ──────────────────────────────────────────────────────────────────
def robustness(constraint_id: str, factor_id: str = "dt_inst_net", direction: str = "high",
               param: float | None = None, horizon: int = _H) -> dict:
    """对 (约束, 因子) 做四层穿透, 返回 {层结果, decision_gate, verdict}。"""
    c = cj.C.CONSTRAINT_REGISTRY.get(constraint_id)
    if c is None:
        return {"verdict": "unknown_constraint"}
    if param is None:
        spec = cj.pt.INTERVENTIONS.get(constraint_id)
        param = c.param if c.param is not None else ((spec["lo"] + spec["hi"]) / 2 if spec else 0.0)

    r, market = cj._load_daily(factor_id, direction, horizon)
    dates = pd.to_datetime(r["date"])
    net = r["excess_net"].to_numpy(dtype=float)
    w = cj._weight_series(constraint_id, param, net, dates, market, horizon)
    split = int(len(net) * cj._SPLIT_FRAC)
    net_val, w_val = net[split:], w[split:]

    base = cj._block_bootstrap_delta(net_val, w_val, horizon)

    L1 = _layer1_multiplicity(base["p_pos"])
    L2 = _layer2_robustness(net, dates, market, constraint_id, param, horizon, split, w)
    L3 = _layer3_leverage(net_val, w_val)
    L4 = _layer4_economic(L3["mean_F"], L3["mean_FC"], L3["sharpe_FC"], L3["keep"])

    gate = bool(L1["pass_bh"] and L3["delta_sharpe"] > 0.05 and L4["pass_cost"])
    verdict = "T1_shadow" if gate else "T0_descriptive"

    return {
        "constraint": constraint_id, "factor": factor_id, "param": float(param),
        "base": {"d_sharpe": round(base["mean"], 4), "ci": [round(base["ci_low"], 4), round(base["ci_high"], 4)],
                 "p_pos": round(base["p_pos"], 4)},
        "layer1_multiplicity": L1,
        "layer2_robustness": L2,
        "layer3_leverage": L3,
        "layer4_economic": L4,
        "decision_gate": gate, "verdict": verdict,
    }


def render(res: dict) -> str:
    L = []
    L.append(f"P3.5 决策门: {res['constraint']} × {res['factor']} param={res['param']} → {res['verdict']}")
    b = res["base"]
    L.append(f"  基础 Δsharpe={b['d_sharpe']} CI={b['ci']} p_pos={b['p_pos']}")

    L1 = res["layer1_multiplicity"]
    L.append(f"[1 多重比较] k={L1['k_total']}({L1['k_within']}参数×{L1['k_cross']}干预) "
             f"Bonferroni p={L1['p_bonferroni']} BH-FDR下界 q={L1['q_bh_fdr_lower']} "
             f"→ {'✅' if L1['pass_bh'] else '❌'}({L1['note']})")

    L2 = res["layer2_robustness"]
    L.append(f"[2 稳健性] Val起点滚动 正增量占比={L2['val_roll_frac_pos']}")
    L.append("   " + " | ".join(f"split{x['split']}:{x['d_sharpe']}(p{x['p_pos']})" for x in L2["val_start_roll"]))
    L.append("   block: " + " | ".join(f"{x['block']}:{x['d_sharpe']}(p{x['p_pos']})" for x in L2["block_length"]))
    L.append("   cost:  " + " | ".join(f"+{x['extra_cost']}:{x['d_sharpe']}(p{x['p_pos']})" for x in L2["cost_stress"]))
    L.append(f"   delay1d: {L2['delay_1d']['d_sharpe']}(p{L2['delay_1d']['p_pos']})")
    L.append("   param邻域: " + " | ".join(f"{x['win']}:{x['d_sharpe']}(p{x['p_pos']})" for x in L2["param_neighborhood"]))

    L3 = res["layer3_leverage"]
    L.append(f"[3 杠杆中性] mean F={L3['mean_F']} → F×C={L3['mean_FC']} (Δ={L3['mean_delta']}) "
             f"→ {L3['verdict']}")
    L.append(f"   sharpe {L3['sharpe_F']}→{L3['sharpe_FC']}(Δ{L3['delta_sharpe']}) "
             f"maxDD {L3['maxDD_F']}→{L3['maxDD_FC']}(Δ{L3['delta_maxDD']}) "
             f"CVaR {L3['CVaR_F']}→{L3['CVaR_FC']} sortino {L3['sortino_F']}→{L3['sortino_FC']}(Δ{L3['delta_sortino']})")

    L4 = res["layer4_economic"]
    L.append(f"[4 经济成本] 年化收益 F={L4['annualized_return_F']} F×C={L4['annualized_return_FC']} "
             f"年化sharpe {L4['annualized_sharpe_FC']} keep={L4['keep']} "
             f"Δ净收益 raw={L4['delta_net_raw']} 扣1x后={L4['delta_net_after_cost_1x']} "
             f"→ {'✅' if L4['pass_cost'] else '❌'}({L4['note']})")

    L.append(f"决策门: BH-FDR {'✅' if L1['pass_bh'] else '❌'} ∧ Δsharpe>0.05 "
             f"{'✅' if L3['delta_sharpe'] > 0.05 else '❌'} ∧ 成本后Δ净收益>0 "
             f"{'✅' if L4['pass_cost'] else '❌'} → {res['verdict']}")
    return "\n".join(L)


def main():
    constraint_id = sys.argv[1] if len(sys.argv) > 1 else "ma_filter"
    param = float(sys.argv[2]) if len(sys.argv) > 2 else 115.0
    print(render(robustness(constraint_id, param=param)), flush=True)


if __name__ == "__main__":
    main()
