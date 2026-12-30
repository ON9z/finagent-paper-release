"""资金流追高预注册 — 检验力修正条目(append 到 cd286fe0391c 之后, #311 收口)。

用户 round-5 抓到的矛盾: 原条目 power_analysis 写「IC自相关≈0 (σ_STEP5≈σ_STEP20差~5%)」+「N_eff=48→956交易日≈3.9年」。
每日(非 STEP 采样) rank IC 实测: ρ_1≈+0.91 强短滞后按 ~10 滞后衰减 → 「自相关≈0」是 σ_STEP5 vs σ_STEP20 都在
lag≥5 采样漏掉 ρ_1..ρ_4 的测量伪影。真依赖源=10 日滚动因子窗口(ρ_k≈(10-k)/10 吻合), 非 20 日 horizon。

正确: block≈10 日, NW 膨胀≈9.2, 检验力≈466 交易日≈1.9 年(main) / 414≈1.7 年(super)。判据(a)(b)(c)不变。

用法(前台): python -m scripts.prereg_flow_chase_correction
"""
from __future__ import annotations

from src.agent.preregistry import Preregistry

ENTRY = {
    "dimension": "资金流追高",
    "construct": "检验力修正(附 cd286fe0391c): IC自相关非≈0, 是强短滞后(滚动窗口)",
    "factor": "main_net_flow_10, super_large_flow_10",
    "windows": [10, 10],
    "direction": "low",

    "correction": {
        "supersedes_power_analysis_of": "cd286fe0391c",
        "wrong_claim": "原条目 overlap_note 称 'IC自相关≈0 (σ_STEP5=0.1013 vs σ_STEP20=0.1062差~5%)' 且 power_analysis.result='N_eff=48→956交易日≈3.9年≈~2030'",
        "why_wrong": "σ_STEP5 与 σ_STEP20 都在 lag>=5 采样, 结构性漏掉最强短滞后 ρ_1..ρ_4; 每日 IC 实测 ρ_1=+0.91, 自相关根本不是 0",
        "correct_measurement_daily_ic": {
            "main_net_flow_10": {
                "n": 2574, "mean_IC": -0.0418, "sigma_daily": 0.1004, "ICIR_daily": -0.416,
                "rho_1": 0.910, "rho_5": 0.518, "rho_6_20_mean": 0.096,
                "nw_inflation": 9.153, "n_eff_existing": 281, "nw_t": -6.98},
            "super_large_flow_10": {
                "n": 2574, "mean_IC": -0.0307, "sigma_daily": 0.0681, "ICIR_daily": -0.451,
                "rho_1": 0.898, "rho_5": 0.528, "rho_6_20_mean": 0.135,
                "nw_inflation": 9.551, "n_eff_existing": 269, "nw_t": -7.41},
        },
        "source_of_autocorrelation": (
            "主导=10日滚动因子窗口(因子暴露持续性): ρ_k≈(10-k)/10 三角自相关, ρ_1≈0.9/ρ_5≈0.5/ρ_10≈0 实测吻合; "
            "20日horizon收益重叠贡献弱(横截面离散被近期异质冲击主导, 快速去相关); "
            "横截面相关(日内)被 σ_IC 吸收, 不直接贡献跨日自相关"),
        "block_length": "≈10 交易日(滚动窗口), 非 20(horizon) 非 1(naive)",
        "effective_cross_sectional_width": "存量每日 2574 观察 ÷ NW 膨胀 ~9.2 → N_eff≈281(main)/269(super), NW t=-6.98/-7.41 仍高度显著",
        "corrected_power": {
            "main_net_flow_10": {"N_power_ind": 51, "days": 466, "years": 1.92, "month": 21.7},
            "super_large_flow_10": {"N_power_ind": 43, "days": 414, "years": 1.70, "month": 19.2},
            "binding": "且(a)两level同显著 → 取更长 main 466 交易日 ≈1.9 年 (2026-09-14 起 ≈2028-08)",
        },
        "verdict_on_original_956days": "原 '×HORIZON=×20' 过度(应 ×NW膨胀≈9.2); 原方向正确(多年级), 数字下调 3.9年→1.9年",
    },

    # —— 不变(引用原条目, 不重写) ——
    "criteria_unchanged": "判据(a)两level各自NW-t≤-2.13且(b)PC1投影负且(c)Top20%-全A成本后净超额<0 不变; 方向low/回避规则/成本/极端日/surge警告 不变",
    "conditional_power": (
        "估算假设未来效应=全样本(ICIR=0.416/0.451); 若结构性衰减但非0, 按实际ICIR重算(N∝1/ICIR²); "
        "若衰减到0, 永不确认"),
    "data_insufficiency_threshold": "未来交易日 <466(main) 只记录不判定; 满 466 一次性判定(a)",
    "conclusion_ceiling": "不变: 候选(事后构念+事前冻结+独立检验+成本容量), 非维度级",
    "oos_lock": "2026-09-14",
}


def main() -> int:
    reg = Preregistry()
    rec = reg.append(ENTRY)
    print(f"[已登记修正] {rec['id']} @ {rec['registered_at']}")
    v = reg.verify()
    print(f"  链头 hash = {v['head']}")
    print(f"  对账: {'✅ 链完整' if v['ok'] else '❌ ' + str(v['errors'])}  条目数={v['n_entries']}")
    return 0 if v["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
