# -*- coding: utf-8 -*-
"""生成并冻结「金融预测面」契约（12 元组）+ contract_hash。

纪律：
- hash 只覆盖 payload（不含 contract_hash / contract_hash_scope / generated_at）；
- 写入后回读并重算，必须与写入的 hash 一致（[32] 量到的 = 写下的）；
- 本件不跑数据、不调 API、不改生产库。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
from datetime import datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "logs/tmp/_mc4/_prediction_contract.json"


def build() -> dict:
    return {
        "face_id": "mc4_predict_cs_ashare_v1",
        "version": "1.0",
        "status": "frozen",
        "frozen_at": "2026-12-13",
        "frozen_by": "user: 按默认冻结，跑 E1",
        "freeze_note": "默认：主判据=绝对净超额；月频主判决+周频功效；底模+当前adapter为主，deepseek-flash作老师/上限；i问财/妙想仅配额内。",
        "created": "2026-12-13",
        "primary_decision": "A股横截面选股/前向超额",
        "U": {
            "name": "A-share PIT cross-section",
            "rule": "stock_daily_qfq 当日有成交；上市≥60交易日；当日未退市；成交额≥5e7；价≤200；入场涨停/停牌顺延≤3日",
            "st_mode": "none",
            "survivorship": "含之后退市者；不用当前 stocks 快照回填历史",
            "source": "scripts/_mc4_fwd_eval.py:prepare",
        },
        "F": {
            "name": "PIT information set at t close",
            "fields": "价量 + 本地基本面/资金流/事件；v1 不含文本/新闻",
            "as_of": "t 收盘",
            "no_future": True,
        },
        "Y": {
            "name": "forward excess return vs same-universe equal weight",
            "primary": "h=10 trading days",
            "secondary": [1, 5, 20],
        },
        "H": {
            "primary": 10,
            "secondary": [1, 5, 20],
            "monthly_decision": True,
            "weekly_power_supplement": True,
        },
        "A": {
            "action": "long-only top decile equal weight；不卖空；不加杠杆",
            "rebalance": "月度主判决；周频仅功效补充",
        },
        "L": {
            "loss": "成本后净超额；回撤；换手",
            "primary": "mean_excess_net",
        },
        "S": {
            "primary": ["mean_excess_net", "t_net", "dsr"],
            "secondary": ["rank_ic", "ic_ir", "hit_rate", "turnover", "max_dd"],
            "proper_scoring_later": ["log_score", "crps", "brier", "ece"],
        },
        "T": {
            "primary_hypotheses": 6,
            "exploratory_hypotheses": 4,
            "trial_budget": "全搜索空间；每假设的主检验计 1；参数尝试逐条进 _trial_ledger.jsonl",
            "dsr_n_trials": 6,
        },
        "C": {
            "cost_model": "turnover*(2*0.001+illiq)",
            "illiq": "clip(0.001*median_amount/stock_amount,0,0.0075)",
            "t_plus_1": True,
            "limit_up_down": True,
            "suspension": True,
            "capacity": "单票≤当日成交额1%",
        },
        "Q": {
            "v1": "point/rank only；不输出校准概率",
            "later": "Brier/log/CRPS/ECE；拒答曲线",
        },
        "R": {
            "split": {"design": "2024", "validation": "2025", "test": "2026-01..2026-11"},
            "regime": ["volatility", "turnover", "subperiod"],
            "same_sign_min": 0.70,
        },
        "D": {
            "known_gaps": [
                "PIT ST/名称历史缺失（stocks.is_st 全0，无 name history）",
                "估值/市值 2026-09 断供",
                "行业只有当前快照（非 PIT）",
                "订单簿/日内高频不可得",
            ],
            "handling": "显式标注；不回填；断供段单独报；缺字段不做主判决",
        },
        "primary_criterion": {
            "annualized_net_excess_min": 0.02,
            "annualized_net_excess_target": 0.04,
            "t_net_min": 3.0,
            "dsr_min": 0.95,
            "pbo_max": 0.5,
            "note": "老师不作成功判据；老师仅在 G0/G2 作弱基线/负控",
        },
        "teacher_role": {
            "primary": False,
            "diagnostic": True,
            "g0_skill_gate": "BSS≥0.05；方向准确率≥多数类+5pp 且 McNemar p<0.05；波动/事件过持续基线",
        },
        "hypotheses": [
            {
                "id": "H1",
                "role": "primary",
                "name": "短周期反转",
                "signal": "-1 * ret(days=5)",
                "params": {"days": 5},
                "direction": "negative",
                "horizon": 10,
                "neutralize": "sector+size",
                "falsification": "中性化后 IC≥0 或净 t<0",
                "expected": "IC -0.02~-0.04；净 t<0",
                "trials": 1,
            },
            {
                "id": "H2",
                "role": "primary",
                "name": "低波溢价",
                "signal": "idio_vol(days=20)",
                "params": {"days": 20},
                "direction": "positive",
                "horizon": 10,
                "neutralize": "sector+size",
                "falsification": "中性化后 IC≤0 或净 t<1",
                "expected": "IC +0.03~+0.06；净 t<1",
                "trials": 1,
            },
            {
                "id": "H3",
                "role": "primary",
                "name": "异常换手负向",
                "signal": "-1 * turnover_zscore(days=20)",
                "params": {"days": 20},
                "direction": "negative",
                "horizon": 10,
                "neutralize": "sector+size",
                "falsification": "条件分层后单调性消失",
                "expected": "IC -0.01~-0.03",
                "trials": 1,
            },
            {
                "id": "H4",
                "role": "primary",
                "name": "质量/成长中长端",
                "signal": "roe + revenue_growth",
                "params": {},
                "direction": "positive",
                "horizon": 20,
                "neutralize": "sector+size",
                "falsification": "20d 净 t<1 或仅 2024 有效",
                "expected": "IC +0.01~+0.03；净 t<1",
                "trials": 1,
            },
            {
                "id": "H5",
                "role": "primary",
                "name": "资金流事件条件子集",
                "signal": "dt_inst_net / main_net_flow / block_premium / insider_net",
                "params": {},
                "direction": "mixed",
                "horizon": 10,
                "neutralize": "event-conditioned",
                "falsification": "事件条件子集仍不可测/无增量",
                "expected": "覆盖率<50% ⇒ 不可测",
                "trials": 1,
            },
            {
                "id": "H6",
                "role": "primary",
                "name": "分析师修正慢扩散",
                "signal": "rating_upgrade / analyst_upside",
                "params": {},
                "direction": "positive",
                "horizon": 20,
                "neutralize": "sector+size",
                "falsification": "覆盖率<30% 或增量 IC≈0",
                "expected": "覆盖稀疏；增量≈0",
                "trials": 1,
            },
            {
                "id": "H7",
                "role": "exploratory",
                "name": "regime 条件反号",
                "signal": "ret(days=20) conditioned on volatility/turnover regime",
                "params": {"days": 20},
                "direction": "conditional",
                "horizon": 10,
                "neutralize": "sector+size",
                "falsification": "分 regime 方向不稳定/样本不足",
                "expected": "子样本同号<70% ⇒ 不稳定",
                "trials": 1,
            },
            {
                "id": "H8",
                "role": "exploratory",
                "name": "非线性交互",
                "signal": "size x liquidity x volatility interaction; GBDT vs linear",
                "params": {},
                "direction": "conditional",
                "horizon": 10,
                "neutralize": "sector+size",
                "falsification": "样本外增量净超额<MDE",
                "expected": "增量<MDE",
                "trials": 1,
            },
            {
                "id": "H9",
                "role": "exploratory",
                "name": "老师叙事增量",
                "signal": "LLM announcement sentiment/uncertainty",
                "params": {},
                "direction": "positive",
                "horizon": 10,
                "neutralize": "sector+size",
                "falsification": "同信息下增量 IC≈0 或不可复现",
                "expected": "v1 数据不足 ⇒ 标数据缺",
                "trials": 0,
            },
            {
                "id": "H10",
                "role": "exploratory",
                "name": "宏观/跨资产条件变量",
                "signal": "index momentum / northbound / FX / rates as regime",
                "params": {},
                "direction": "conditional",
                "horizon": 20,
                "neutralize": "regime",
                "falsification": "独立截面因子无增量",
                "expected": "主要作 regime 分层",
                "trials": 0,
            },
        ],
        "gates": [
            {
                "id": "E1",
                "experiment": "仪器审计 + 合成正控",
                "pass_when": "合成信号净 t>3 且 DSR≥0.95；零模型毛 t≈0；翻转镜像；截断 max|Δ|=0；已知坏样本红",
                "stop_when": "合成正控失败或成本未扣/顺延未触发 ⇒ 停止所有研究",
                "check_date": "2026-12-16",
                "check_command": "python -X utf8 scripts/_mc4_instrument_selftest.py --json logs/tmp/_mc4/_instrument_selftest_20261213.json",
            },
            {
                "id": "E2",
                "experiment": "MDE/成本复现",
                "pass_when": "MDE 可复现且写死；月度/周频/面板三种口径都报",
                "stop_when": "MDE > 可投资年化 4% ⇒ 降级为低功效，改周频/延长样本",
                "check_date": "2026-12-18",
                "check_command": "python -X utf8 scripts/_mc4_mde.py --json logs/tmp/_mc4/_mde_20261213.json",
            },
            {
                "id": "E3",
                "experiment": "6 条机制紧凑检验（不跑 61 因子全量）",
                "pass_when": "H1-H6 中至少一条过 BH q≤0.1 且 DSR≥0.95 且净 t≥3",
                "stop_when": "6 条 BH-FDR 后 0 通过 ⇒ 停止扩因子，转仪器/数据",
                "check_date": "2026-12-21",
                "check_command": "python -X utf8 scripts/_mc4_mechanism_test.py --json logs/tmp/_mc4/_mechanism_test_20261213.json",
            },
            {
                "id": "E4",
                "experiment": "老师同信息基线",
                "pass_when": "老师 BSS≥0.05 或方向≥多数类+5pp 且 McNemar p<0.05；波动/事件过持续基线",
                "stop_when": "老师无技能 ⇒ 只作负控；超越老师不作成功判据",
                "check_date": "2026-12-24",
                "check_command": "python -X utf8 scripts/_mc4_teacher_baseline.py --json logs/tmp/_mc4/_teacher_baseline_20261213.json",
            },
            {
                "id": "E5",
                "experiment": "简单组合前向净超额",
                "pass_when": "年化净超额≥2% 且净 t≥3 且 DSR≥0.95",
                "stop_when": "不达标 ⇒ 不经济；不启动训练臂",
                "check_date": "2026-12-27",
                "check_command": "python -X utf8 scripts/_mc4_simple_portfolio.py --json logs/tmp/_mc4/_simple_portfolio_20261213.json",
            },
        ],
        "abandon_list": [
            {"item": "PIT ST/名称历史", "reason": "stocks.is_st 全0、无名称历史", "handling": "不做 ST 事件/改名/历史 ST 中性；默认 st_mode=none"},
            {"item": "历史行业中性/行业轮动", "reason": "行业只有当前快照", "handling": "只做当前行业分层并标 limited_pit"},
            {"item": "估值/规模 2026-09 后", "reason": "估值/市值断供", "handling": "分段报；不把断供读成 alpha 消失"},
            {"item": "订单簿/日内高频", "reason": "数据不可得", "handling": "不做微观结构 alpha"},
            {"item": "6 个事件因子主判决", "reason": "覆盖率<50%", "handling": "退出主判决，只做子样本探索并降权"},
            {"item": "分析师修正主判决", "reason": "无免费 PIT", "handling": "只做探索；有 PIT 再升级"},
        ],
        "closed_lines": [
            "61_factor_sweep: 0/61 pass t_net>=3 & DSR>=0.95; do not rerun full sweep; no E3 stage"
        ],
        "evidence_level": "document_readings_pending_stage0_recompute",
        "resolved_decisions": {
            "primary_criterion": "absolute_net_excess; teacher_diagnostic_only",
            "frequency": "monthly_primary + weekly_power_supplement",
            "student_teacher": "base+current_adapter primary; deepseek-flash teacher/upper; iwencai/miaoxiang quota-only",
            "text_news_v1": "excluded; H9 marked data_missing",
            "negative_result_accepted": True,
            "61_factor_full_rerun": "closed; do not rerun",
        },
    }


def canon(d: dict) -> bytes:
    return json.dumps(d, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def main() -> int:
    c = build()
    h = hashlib.sha256(canon(c)).hexdigest()
    c["contract_hash"] = h
    c["contract_hash_scope"] = ("sha256 over payload excluding "
                                "contract_hash/contract_hash_scope/generated_at")
    c["generated_at"] = datetime.now().isoformat(timespec="seconds")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(c, ensure_ascii=False, indent=1, sort_keys=True),
                   encoding="utf-8")

    back = json.loads(OUT.read_text(encoding="utf-8"))
    payload = {k: v for k, v in back.items()
               if k not in ("contract_hash", "contract_hash_scope", "generated_at")}
    h2 = hashlib.sha256(canon(payload)).hexdigest()
    ok = h2 == back.get("contract_hash")
    print(json.dumps({"out": str(OUT), "contract_hash": h, "recomputed": h2,
                      "ok": ok, "bytes": OUT.stat().st_size}, ensure_ascii=False))
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
