"""资金流追高负向预注册 — 冻结并哈希进不可变登记簿 (#311, v3 最终)。

冻结对象 = 资金流追高「事后构念」的 3 个冻结构念 + 成败判据 + 回避规则 + 成本 + 检验力。
只有这一条登记 (不追溯提升已有结论证据级别), dt_inst_net 冻结推迟到 #312 窗口修复后。

用法(前台):
    python -m scripts.preregister_flow_chase
"""
from __future__ import annotations

from src.agent.preregistry import Preregistry

ENTRY = {
    "dimension": "资金流追高",
    "construct": "事后构念: 2水平负(main/super)+1弱方向(surge≈0)",
    "factor": "main_net_flow_10, super_large_flow_10, moneyflow_surge_20",
    "windows": [10, 10, 20],
    "direction": "low",  # 负向: 高因子值=低未来收益, 只做多回避(不做空, A股不可空)
    "tier": "medium",  # 回避/过滤器(非上组合), V4.1 分层
    "construct_data_check": {
        "tables": ["money_flow_daily(→main_net/super_large)", "stock_daily_qfq(→total_mv/amount)"],
        "key_assumptions": ["main_net=主力净流入占比(%), 盘后即知无前视", "total_mv 单位万元"],
        "sample_checks": "见 #311 复现; 源码注释: 已按东财口径对账",
        "result": "数据层已对账(东财); 实现层 main_net 已核对",
    },

    # —— 证据级别与构念性质(不改变已有结论) ——
    "evidence_level_declaration": (
        "本预注册不改变已有结论证据级别; 2016-2026 已见数据为事后探索(选择碰test+方向全样本), "
        "本登记只约束 2026-09-14 起未来数据"),
    "post_hoc_construct_ack": (
        "冻结消除'冻结后继续调', 消除不了'为何选此构念'的选择偏差(事后构念+事前冻结悖论)"),

    # —— 3 冻结构念 + 假设类型 ——
    "constructs": [
        {"name": "main_net_flow_10", "def": "主力净流入 近10日均值",
         "hypothesis": "负向 H1: IC<0"},
        {"name": "super_large_flow_10", "def": "超大单净流入 近10日均值",
         "hypothesis": "负向 H2: IC<0"},
        {"name": "moneyflow_surge_20", "def": "主力净流入突变 z变换",
         "hypothesis": "零假设 H3: IC≈0(非负, 不入主判据)"},
    ],

    # —— PC1 主方向(冻结 + 符号约定) ——
    "pc1_definition": {
        "source": "3 构念 2016-2026 全样本时间平均 Spearman 相关矩阵第一特征向量",
        "frozen": True,
        "sign_convention": "eigh 特征向量符号任意, 按 main_net_flow 载荷>0 标准化后冻结",
        "reuse": "未来仅把 rank 标准化的 3 构念投影到冻结载荷, 不重估载荷、不重标准化",
    },
    "rank_standardization": "当期横截面 rank → [0,1] (percentile=(rank-1)/(n-1)), 无历史参数",
    "universe": "当日有 money_flow_daily + stock_daily_qfq 数据, 剔除 ST/停牌/上市<30日",
    "pit_convention": "沿用 factor_backtester PIT: 因子 t 日收盘可得 → 作用于 t+1 起 forward 收益, 无前视",

    # —— 成败判据(且, AND: 三项同满足) ——
    "success_criteria": {
        "a": "main_net_flow_10 与 super_large_flow_10 各自未来 rank IC 显著为负: "
             "单侧 NW-t <= -2.13 (Bonferroni k=3, alpha=0.05) [双侧 |NW-t|>=2.39]",
        "b": "PC1 投影(冻结载荷)未来 rank IC 符号为负(sign check, 不要求独立显著)",
        "c": "Top20% 等权组合未来成本后累计净超额 < 全A等权基准未来成本后累计净超额 "
             "(每20交易日重平衡, 双侧同款成本模型)",
    },
    "failure_criteria": "任一 (a) level 构念 IC 不显著(含转正) 或 (b) PC1 翻号 或 (c) 成本后转正",

    # —— 回避操作定义 ——
    "avoidance_rule": (
        "追高得分=PC1投影; 剔除=追高得分 Top20% 等权剔除; 基准=全A等权多头; "
        "比例 20% 冻结不随 OOS 调; Bottom20%-全A 仅记录不作判据"),

    # —— 成本假设(具体 bps) ——
    "cost_assumptions": (
        "factor_backtester 动态成本模型冻结: BASE=0.10%(印花0.05%卖+佣金0.025%x2+过户0.002%) "
        "+ ILLIQ冲击(中位成交额+0.10%, 封顶 COST_CAP), 往返约 0.20%~0.40%, cost_scale=1.0"),

    # —— 极端时段与 surge 警告 ——
    "extreme_days_rule": (
        "异常日=全A涨跌停股票数>全样本90分位; 记录日期/涨跌停数/Top20%组合收益; "
        "不剔除、不影响判据"),
    "surge_warning_rule": (
        "surge 仅记录 IC 与 NW-t; 若 NW-t >= +2.13 作构念选择偏差警告, "
        "不自动推翻 main/super, 但结论标注"),

    # —— 检验力(实测 σ, 非重叠) ——
    "power_analysis": {
        "sigma_source": "每日 rank IC (t日因子值 vs 未来20日收益横截面 Spearman), 非重叠 STEP=20 采样 n=129",
        "main_net_flow_10": {"mean_IC": -0.0456, "sigma": 0.1062, "ICIR_ind": -0.430},
        "super_large_flow_10": {"mean_IC": -0.0343, "sigma": 0.0693, "ICIR_ind": -0.496},
        "moneyflow_surge_20": {"mean_IC": -0.0066, "sigma": 0.0919, "ICIR_ind": -0.072,
                              "note": "符号随采样翻转, 确证零假设"},
        "overlap_note": "重叠不吹大 sigma (IC自相关≈0): sigma_STEP5=0.1013 vs sigma_STEP20=0.1062 差~5%; 重叠只影响 raw t 的 n(515 vs 129)",
        "result": "绑定约束=main_net_flow_10 ICIR 0.430, 单侧 k=3 alpha=0.05 power80% -> N_eff=48 -> 956交易日 ≈3.9年 ≈~2030",
        "conditional": "估算假设效应为真; 若实为全样本伪影, 未来 IC≈0, 永不确认",
    },

    # —— 结论上限 + 停止规则 ——
    "conclusion_ceiling": (
        "通过后='候选(事后构念+事前冻结+独立检验+成本容量)', 不推'资金流追高维度为负'; "
        "维度级需 >=2 组不同事前机制构念各自 OOS 为负"),
    "stop_rule": "一次性判定不中途改判据; 数据不足则等待不提前判死",
    "oos_lock": "2026-09-14",
}


def main() -> int:
    reg = Preregistry()
    if any(e.get("factor") == ENTRY["factor"] and e.get("action") != "supersede"
           for e in reg.entries()):
        print(f"[已登记, 跳过] factor={ENTRY['factor']}")
        return 0
    rec = reg.append(ENTRY)
    print(f"[已登记] {rec['id']} @ {rec['registered_at']}")
    print(f"  链头 hash = {reg.verify()['head']}")
    v = reg.verify()
    print(f"  对账: {'✅ 链完整' if v['ok'] else '❌ ' + str(v['errors'])}  条目数={v['n_entries']}")
    return 0 if v["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
