"""#312 收口: 追加 supersede 条目(第4条) — 更正 #PR-002 的构念测量错误, 三口径都不冻结。

背景: #PR-002 (id c8a53b8f7e85) 以「机构龙虎榜净买入负向回避」预注册, 但其活跃定义用了
dt_inst_net.notna()(= 龙虎榜可见性, 任何机构活动含净卖), 不是「净买入」。这是测量错误(批评③
proxy≠dimension)。2026-09-15 三口径×三horizon 会员效应复验结果(scripts/_dtinstnet_membership_3defs_3h.py):

  口径          覆盖    h5        h10       h20       NW-t(h5) NW-t(h10) NW-t(h20) 慢漂移 年化
  notna()可见性 3.87%  -0.117%   -0.456%   -1.187%    -1.16    -2.62     -4.50    ✓      +0.56%/年
  >0 净买入     1.70%  +0.029%   -0.177%   -0.773%    +0.26    -0.92     -2.51    ✗      +0.16%/年
  <0 净卖出     2.17%  -0.200%   -0.593%   -1.384%    -1.98    -3.47     -5.62    ✓      +0.37%/年

结论: 不冻结任何口径。dt_inst_net 只剩微观结构描述价值, 不构成可交易信号。

用法: python scripts/preregister_dtinstnet_supersede.py  (只 append 一次, 幂等=已登记则跳过)
"""
from __future__ import annotations

import sys

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent.preregistry import Preregistry

SUPERSEDED_ID = "c8a53b8f7e85"
SUPERSEDED_HEAD = "6f890ce02d1b360ee023795adf4ca2714ed7cbdb8f03a30eb323a2cf7f449aaa"


def main():
    reg = Preregistry()
    # 幂等: 若已登记过 supersede, 直接打印现状退出
    for e in reg.entries():
        if e.get("action") == "supersede" and e.get("supersedes") == SUPERSEDED_ID:
            print(f"[已登记, 跳过] supersede 条目已存在 id={e['id']}")
            v = reg.verify()
            print(f"  链 {v['n_entries']} 条, head={v['head'][:12]}..., ok={v['ok']}")
            return

    entry = {
        "action": "supersede",                          # 本条是更正, 非新预注册冻结
        "supersedes": SUPERSEDED_ID,                    # 被更正的 #PR-002
        "superseded_chain_head": SUPERSEDED_HEAD,       # 更正前链头(3条链)
        "dimension": "机构事件·龙虎榜机构净买入",       # 保持维度(必填, 结论变更)
        "construct": "更正 #PR-002 构念测量错误: dt_inst_net.notna()=龙虎榜可见性(任何机构席位活动, 净买OR净卖) ≠ 净买入; 正确净买入构念 = dt_inst_net>0 (inst_net>0 ⟺ dt_inst_net>0, amount>0 恒成立)",
        "factor": "dt_inst_net",
        "windows": [10],
        "direction": "low",                             # 原被检验方向; 本条不冻结, 仅记录
        "tier": "medium",                               # 被更正的原 #PR-002 属 medium(回避), 本条同层
        "construct_data_check": {
            "tables": ["dragon_tiger_seat(→inst_net)", "stock_daily_qfq(→amount/total_mv)"],
            "key_assumptions": ["inst_net=SUM(net) WHERE seat_type='机构', net=buy-sell(源表字段)",
                                 "amount=成交额(元), 与 inst_net 同量纲", "龙虎榜盘后发布→shift(1)无前视"],
            "sample_checks": "V4.1 前未做数据层抽样(本轮补的缺口); 实现层已核对 notna()≠净买入(>0)",
            "result": "实现层错已修; 数据层(inst_net/net 语义/单位/复权)仍未独立核对, 留 #310 构念快照核对补",
        },

        "measurement_error": {
            "wrong": "活跃定义用 dt_inst_net.notna() = 龙虎榜可见性(近10日任何机构席位活动, 含净买与净卖)",
            "correct": "机构龙虎榜净买入 = dt_inst_net>0 (机构专用席位净买入)",
            "consequence": "原 #PR-002 的 h20 -1.187%/NW-t -4.50 是「可见性」效应, 被误记为「净买入」效应",
            "critique_ref": "批评③ proxy≠dimension: 可见性(是否有机构活动)≠净买入(机构净方向)"
        },

        "correct_construct_result": {
            "active": "dt_inst_net>0 (净买入, 覆盖均值 1.70%)",
            "membership_effect": {
                "h5_mean_pct": +0.029, "h5_nw_t": +0.26,
                "h10_mean_pct": -0.177, "h10_nw_t": -0.92,
                "h20_mean_pct": -0.773, "h20_nw_t": -2.51
            },
            "slow_drift": False,   # h5 转正 → 慢漂移签名(单调非递增)不成立
            "criterion_b_violated": "判据(b) horizon单调非递增(h5≤0 且 |h5|≤|h10|≤|h20|) 样本内即违反: h5 +0.029% 转正"
        },

        "three_way_comparison": {
            "measured_at": "2026-09-15",
            "statistic": "会员效应(活跃子集 vs 非活跃子集 未来h日横截面均值差, %) + NW-t(L=20 Bartlett, 日频)",
            "constructs": {
                "notna_visibility": {
                    "label": "notna() 龙虎榜可见性",
                    "coverage_pct": 3.87,
                    "h5_mean_pct": -0.117, "h5_nw_t": -1.16,
                    "h10_mean_pct": -0.456, "h10_nw_t": -2.62,
                    "h20_mean_pct": -1.187, "h20_nw_t": -4.50,
                    "slow_drift": True, "annualized_pct": 0.56,
                    "note": "原 #PR-002 误登记口径(把可见性当净买入); 强信号但构念错"
                },
                "gt0_netbuy": {
                    "label": ">0 净买入(正确构念)",
                    "coverage_pct": 1.70,
                    "h5_mean_pct": +0.029, "h5_nw_t": +0.26,
                    "h10_mean_pct": -0.177, "h10_nw_t": -0.92,
                    "h20_mean_pct": -0.773, "h20_nw_t": -2.51,
                    "slow_drift": False, "annualized_pct": 0.16,
                    "note": "h5 转正 → 判据(b)样本内违反; 净买入负向回避假设在正确口径下不成立"
                },
                "lt0_netsell": {
                    "label": "<0 净卖出(事后才测)",
                    "coverage_pct": 2.17,
                    "h5_mean_pct": -0.200, "h5_nw_t": -1.98,
                    "h10_mean_pct": -0.593, "h10_nw_t": -3.47,
                    "h20_mean_pct": -1.384, "h20_nw_t": -5.62,
                    "slow_drift": True, "annualized_pct": 0.37,
                    "note": "最强负信号但事后构念(post-hoc construct selection) = 预注册要防的选择偏差"
                }
            }
        },

        "no_freeze_rationale": [
            "原 #PR-002 的 -1.187%/NW-t -4.50 是 notna()(可见性)口径, 不是净买入; 属测量错误(批评③ proxy≠dimension)",
            "正确构念 >0 净买入: h5 +0.029% 转正, 慢漂移签名✗, 判据(b) horizon单调非递增 样本内即违反 → 负向回避在正确口径下不成立",
            "唯一存活的强负信号 <0 净卖出 是事后才测的构念(post-hoc), 正是预注册(事前冻结)要消除的选择偏差",
            "经济意义三口径全 ≤0.56%/年(正确净买入仅 0.16%/年), 远低于可交易阈值, 归零",
            "结论: 三口径都不冻结; dt_inst_net 无论净买/可见性/净卖都构不成可交易负向回避"
        ],

        "economic_significance": {
            "formula": "覆盖 × |h20会员效应| × (244/20) 年化",
            "notna_visibility_pct_per_year": 0.56,
            "gt0_netbuy_pct_per_year": 0.16,
            "lt0_netsell_pct_per_year": 0.37,
            "verdict": "全部 <0.6%/年, 经济意义归零; 组合可交易性(改善<0.3%/年)更弱"
        },

        "conclusion": "dt_inst_net 只剩微观结构描述价值(机构活动/净买/净卖的前瞻分布), 不构成可交易信号; #PR-002 作废(不冻结, superseded)"
    }

    rec = reg.append(entry)
    print(f"[已登记 supersede] id={rec['id']} @ {rec['registered_at']}")
    print(f"  supersedes={rec['supersedes']} (prev chain head {SUPERSEDED_HEAD[:12]}...)")
    print(f"  prev_hash={rec['prev_hash']}")

    v = reg.verify()
    print(f"[verify] {v['n_entries']} 条, ok={v['ok']}, 新链头={v['head']}")
    for err in v.get("errors", []):
        print(f"  ! {err}")


if __name__ == "__main__":
    main()
