"""#312 dt_inst_net 负向回避预注册 — 冻结并哈希进不可变登记簿 (#PR-002)。

冻结对象 = dt_inst_net(days=10) 机构龙虎榜净买入 membership 的负向回避假设。
与 #311(资金流追高, cd286fe0391c) 并列, 同「机构/资金流事件」宽维度下的独立子通道。

三层认知(均实测):
  1. 稀疏 membership(~4%): 「Top20%」病态, 正确统计量=会员效应(活跃vs非活跃收益差)。
  2. 慢漂移非快反转: 会员效应随持有期累积(-0.12%h5 → -0.46%h10 → -1.19%h20),
     短窗口不显著, 只有 h20 显著。判据(b) 由「三horizon同号」加强为「horizon单调非递增」。
  3. 检验力(#311 教训 ρ_1 强短滞后): 日频+NW校正, 绑定 h20 ICIR_daily -0.286 → 4.6年;
     不重叠独立部分(活跃\\flow顶20) 1.9年可独立确认。

用法(前台):
    python -m scripts.preregister_dtinstnet
"""
from __future__ import annotations

from src.agent.preregistry import Preregistry

ENTRY = {
    "dimension": "机构事件·龙虎榜机构净买入",
    "construct": "dt_inst_net(days=10) 机构专用席位净买入/成交额 membership(近10日有机构净买入=活跃子集, ~4%稀疏)",
    "factor": "dt_inst_net",
    "windows": [10],
    "direction": "low",  # 负向回避: 剔除活跃子集(机构净买入 membership), 非 rank、非 Top20%
    "tier": "medium",  # 回避/过滤器, V4.1 分层; 本条已被 supersede(aaab9564a740)
    "construct_data_check": {
        "tables": ["dragon_tiger_seat(→SUM(net) WHERE seat_type='机构')", "stock_daily_qfq(→amount/total_mv)"],
        "key_assumptions": ["net=buy-sell(源表字段, 未对照东财独立源)", "inst_net=SUM(net)机构席位聚合", "龙虎榜盘后发布→shift(1)"],
        "sample_checks": "V4.1 前未做; 实现层错 notna()≠净买入 已修",
        "result": "构念测量错误在实现层(notna vs >0)非数据层; 数据层 net 语义待 #310 构念快照核对补",
    },

    # —— 证据级别与构念性质 ——
    "evidence_level_declaration": (
        "本预注册不改变已有结论证据级别; 2016-2026 已见数据为事后探索(选择碰test+方向全样本), "
        "本登记只约束 2026-09-15 起未来数据"),
    "post_hoc_construct_ack": (
        "冻结消除'冻结后继续调', 消除不了'为何选此构念'的选择偏差(事后构念+事前冻结悖论)"),

    # —— 口径修正(3 缺陷) ——
    "criterion_corrections": {
        "A_sparse_top20": (
            "原'剔除Top20%'病态: 覆盖仅3.88%, 'Top20%'=顶20%of4%活跃=0.8%市场无意义; "
            "改为剔除活跃子集(非NaN, ~4%)"),
        "B_rank_ic_wrong_statistic": (
            "rank IC 是稠密排序统计量, 稀疏membership上噪声大(-0.04~-0.17)且被非单调U/J尾污染; "
            "正确统计量=会员效应(活跃vs非活跃收益差), h20 NW-t -4.50 干净一个量级"),
        "C_slow_drift_not_uniform": (
            "三horizon会员效应非均匀: h5 -0.12%(NW-t -1.16 不显著) h10 -0.46%(-2.62) "
            "h20 -1.19%(-4.50); 慢漂移信号(逐日-0.02~-0.06%/日), '三horizon同号'是弱判据, "
            "加强为'horizon单调非递增'"),
    },

    # —— 会员效应(正确统计量) ——
    "membership_effect": {
        "definition": "活跃子集(近10日有机构专用席位净买入) vs 非活跃子集 未来h日横截面均值差",
        "h5": {"mean_per_5d": -0.00117, "nw_t": -1.16, "sigma_daily": 0.02181,
               "rho_1": 0.795, "nw_vif": 5.56, "n_eff": 466},
        "h10": {"mean_per_10d": -0.00456, "nw_t": -2.62, "sigma_daily": 0.03029,
                "rho_1": 0.856, "nw_vif": 8.51, "n_eff": 304},
        "h20": {"mean_per_20d": -0.01187, "nw_t": -4.50, "sigma_daily": 0.04155,
                "rho_1": 0.859, "nw_vif": 10.36, "n_eff": 249},
        "slow_drift": "逐日漂移 h5 -0.023%/日 → h10 -0.046%/日 → h20 -0.059%/日; "
                      "慢漂移累积, h<20 未显著(机构拉高出货需时间走完)",
        "overlap_with_flow_chase": {
            "overlap_rate": 0.494,  # |活跃∩flow顶20|/|活跃|
            "jaccard": 0.089,
            "incremental_nonoverlap_h20": {
                "mean_per_20d": -0.01418, "nw_t": -6.94, "sigma_daily": 0.03642,
                "rho_1": 0.793, "nw_vif": 8.10, "icir_daily": -0.389,
                "note": "不重叠51%独立负alpha更强(活跃\\flow顶20), 非flow-chase马甲, 1.9年可独立确认"},
        },
    },

    # —— 成败判据(AND, 修正后) ——
    "success_criteria": {
        "a": "h=20 会员效应(活跃vs非活跃)显著为负: 单侧 NW-t <= -2.13 (Bonferroni k=3, alpha=0.05)",
        "b": "horizon 单调非递增(慢漂移非快反转): 会员效应 h=5/10/20 均<=0 且 |h5|<=|h10|<=|h20| "
             "(涵盖并加强原'三horizon同号')",
        "c": "剔除活跃子集后 h=20 组合成本后净超额 > 全A等权基准(每20交易日重平衡, 双侧同款成本)",
    },
    "failure_criteria": "任一 (a) h20会员效应不显著(含转正) 或 (b) horizon反转(h5转正) 或 (c) 成本后转正",

    # —— 回避操作 ——
    "avoidance_rule": (
        "剔除=dt_inst_net活跃子集(近10日机构专用席位净买入>0, ~4%); 基准=全A等权多头; "
        "不冻结rank(非Top20%); 再平衡=h20(20交易日)"),
    "universe": "当日有龙虎榜机构席位+stock_daily_qfq数据, 剔除ST/停牌/上市<30日",
    "pit_convention": "沿用 factor_backtester PIT: 因子 t 日收盘可得 → 作用于 t+1 起 forward 收益, 无前视",

    # —— 成本假设(同 #311) ——
    "cost_assumptions": (
        "factor_backtester 动态成本模型冻结: BASE=0.10%(印花0.05%卖+佣金0.025%x2+过户0.002%) "
        "+ ILLIQ冲击(中位成交额+0.10%, 封顶 COST_CAP), 往返约 0.20%~0.40%, cost_scale=1.0"),

    # —— 检验力(#311 教训: ρ_1 强短滞后, 日频+NW校正, 勿 STEP=20) ——
    "power_analysis": {
        "sigma_source": "会员效应日频序列(每日活跃vs非活跃横截面均值差), 日频+NW校正(#311教训: STEP=20采样漏ρ_1..ρ_4)",
        "h20_binding": {
            "mean_per_20d": -0.01187, "sigma_daily": 0.04155, "rho_1": 0.859,
            "nw_vif": 10.36, "n_eff_existing": 249, "nw_t": -4.50,
            "icir_daily": -0.2856, "N_power_eff": 108, "days": 1122, "years": 4.60},
        "nonoverlap_faster": (
            "活跃\\flow顶20(独立部分) h20: mean -1.42%/20日, ICIR_daily -0.389, VIF 8.10, "
            "独立确认需 472交易日 ≈ 1.9年"),
        "result": "绑定约束=h20会员效应 ICIR_daily -0.286 → N_eff=108 → 1122交易日≈4.6年(2026-09-15起≈2031); 慢漂移在h<20不可检测",
        "conditional": "估算假设效应为真; 若实为全样本伪影, 未来差异≈0, 永不确认",
    },

    # —— 结论上限 + 停止规则 ——
    "conclusion_ceiling": (
        "通过后='机构龙虎榜净买入是负向回避候选(稀疏membership~4%, 慢漂移h20显著)'; "
        "不推'机构净买入维度选股alpha'; 交易含义=月度再平衡回避, 非短线"),
    "stop_rule": "一次性判定不中途改判据; 数据不足(<1122交易日)只记录不判定",
    "oos_lock": "2026-09-15",
}


def main() -> int:
    reg = Preregistry()
    if any(e.get("factor") == ENTRY["factor"] and e.get("action") != "supersede"
           for e in reg.entries()):
        print(f"[已登记, 跳过] factor={ENTRY['factor']}")
        return 0
    rec = reg.append(ENTRY)
    print(f"[已登记] {rec['id']} @ {rec['registered_at']}")
    v = reg.verify()
    print(f"  链头 hash = {v['head']}")
    print(f"  对账: {'✅ 链完整' if v['ok'] else '❌ ' + str(v['errors'])}  条目数={v['n_entries']}")
    return 0 if v["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
