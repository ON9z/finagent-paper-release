# -*- coding: utf-8 -*-
"""§5④ 成本/容量附条件 —— 机制测试（含【双向】自证）。

框架 `docs/factor-composite-framework.md` §5.4 逐字:
    「每个代理级结论都带『在什么换手/容量预算下成立』」

⚠ 本文件不只是「验它能跑」, 而是要证明这条机制【可证伪】:
   · **紧方向**: 容量【远超】阈值时 `deployable` 仍必须 False
     —— 否则等于放行一个【已被 C13 证伪】的阈值。
   · **松方向**: monkeypatch 单点开关 `_PREMISES_OK` 后, `deployable` / `cost_verified`
     / 渲染行【必须跟着变】—— 若不变, 说明那条判据是【恒真的字面量】(教训 [06])。
   · **合取方向**: 三闸里少一闸就必须拦住「维度级」结论。

不触库、不跑回测(纯合成 dict) —— 回测单次要数分钟且吃 GBs, 见 `_amihud_capacity_probe`。
"""
from __future__ import annotations

from src.agent import composite_definer as cd
from src.agent import proxy_family as pf


def _res(cap):
    """合成一个 backtest 结果 —— 本机制只读 `full.capacity_med_amount` 与 `full.cost_model`。"""
    full = {"cost_model": {"base": 0.001, "illiq": 0.001, "cap": 0.0075}}
    if cap is not None:
        full["capacity_med_amount"] = cap
    return {"full": full}


# ── 1. 紧方向: 容量再大也不放行 ────────────────────────────────────────────

def test_deployable_is_false_even_when_capacity_far_exceeds_threshold():
    c = cd.conditions_of(_res(1e12))
    assert c["capacity_pass_at_falsified_threshold"] is True, "该值确实过了那个阈值"
    assert c["deployable"] is False, "过了【已证伪】的阈值 ⇒ 仍不许部署"
    assert c["deployable_reason"], "必须写明为什么不许"


def test_deployable_is_false_without_any_capacity_measurement():
    c = cd.conditions_of(_res(None))
    assert c["capacity_med_amount"] is None
    assert c["capacity_pass_at_falsified_threshold"] is None, "测不出 ⇒ 三值里的「未知」, 不是 False"
    assert c["deployable"] is False


def test_conditions_name_the_falsified_premises():
    c = cd.conditions_of(_res(5e6))
    assert "C13" in c["capacity_threshold_status"], "容量阈值已证伪这件事必须被点名"
    assert "C14" in c["cost_layer_status"], "成本层不可用这件事必须被点名"
    assert c["turnover_regime"], "换手口径必须被声明"


def test_threshold_is_imported_from_the_authority_not_retyped():
    """阈值单一事实源在 factor_backtester —— ⛔ 不许在本模块重打一遍数字。"""
    from src.agent.factor_backtester import CAPACITY_MIN_AMOUNT
    assert cd.conditions_of(_res(1.0))["capacity_threshold"] == CAPACITY_MIN_AMOUNT


def test_conditions_of_tolerates_garbage():
    """上游给奇怪值时不许炸 —— 退回「未知」, 且仍不许部署。"""
    for bad in ("x", {}, None):
        c = cd.conditions_of({"full": {"capacity_med_amount": bad}})
        assert c["capacity_med_amount"] is None
        assert c["deployable"] is False


# ── 2. 松方向: 单点开关一翻, 下游必须跟着变（证明链路不是死的） ──────────────

def test_flipping_the_premise_switch_flips_the_conclusion(monkeypatch):
    monkeypatch.setattr(cd, "_PREMISES_OK", True)
    c = cd.conditions_of(_res(1e12))
    assert c["deployable"] is True, "开关没接上 ⇒ 上面那条「恒 False」的断言是恒真的"
    assert c["deployable_reason"] == ""
    assert "deployable=True" in cd.conditions_line(c)


def test_cost_verified_follows_the_switch(monkeypatch):
    """`cost_verified`(第③闸) 必须由条件派生 —— 开关翻它就得翻。"""
    assert cd.conditions_of(_res(1e12))["deployable"] is False
    monkeypatch.setattr(cd, "_PREMISES_OK", True)
    assert cd.conditions_of(_res(1e12))["deployable"] is True


# ── 3. 渲染行: 条件必须真的落在【被读的输出】里（教训 [9]） ─────────────────

def test_conditions_line_reports_value_and_status():
    line = cd.conditions_line(cd.conditions_of(_res(1.0e4 * 1234)))
    assert "1,234 万元" in line, "实测容量值必须出现(不只出现状态)"
    assert "C13" in line and "C14" in line
    assert "deployable=False" in line


def test_conditions_line_handles_missing():
    assert "未测得" in cd.conditions_line(None)


# ── 4. 摘要行把条件带上（⛔ 不只带绩效数） ─────────────────────────────────

def test_row_head_carries_capacity_and_deployable():
    h = pf._row_head({"label": "x", "net_excess": 0.01, "net_t": 3.0,
                      "verdict": "PASS", "coverage": 0.1,
                      "conditions": cd.conditions_of(_res(2e7))})
    assert h["capacity_med_amount"] == 2e7
    assert h["deployable"] is False


# ── 5. 三闸是【合取】: 少一闸就不许吐「维度级」 ────────────────────────────

def _concl(**kw):
    return pf._dimension_conclusion(n_pos=3, n_neg=0, sign_consistent=True,
                                    median=0.01, n_net_t2=3, n_constructs=2, **kw)


def _is_dimension_level(s: str) -> bool:
    """⛔ 判据【不能】写成 `"维度级" in s` —— 实测踩到:

        「候选(族一致为正, 2 构念, 但独立性未验/未预注册/未成本容量; 净t≥2=3;
          待三闸全过升级**维度级**)」

    候选文本里【也含】「维度级」三个字 ⇒ 子串判据对**否定方向失明**(教训 [05]/[06],
    与 `work-style-status-cell-natural-language` 同族)。
    ✅ 正确判据 = 读【首标记】: 强结论以「维度级{正|负}向」开头, 候选以「候选」开头。
    """
    return s.startswith("维度级")


def test_three_gates_are_a_conjunction():
    assert not _is_dimension_level(_concl())
    assert not _is_dimension_level(_concl(independent=True))
    assert not _is_dimension_level(_concl(preregistered=True))
    assert not _is_dimension_level(_concl(cost_verified=True))
    assert not _is_dimension_level(_concl(independent=True, preregistered=True))
    assert not _is_dimension_level(_concl(independent=True, cost_verified=True))
    assert not _is_dimension_level(_concl(preregistered=True, cost_verified=True))
    assert _is_dimension_level(_concl(independent=True, preregistered=True, cost_verified=True))


def test_thin_family_blocked_even_with_all_gates():
    """构念<2 = 同构念换窗口(非独立复现) ⇒ 即使三闸全过也必须拦。"""
    assert not _is_dimension_level(pf._dimension_conclusion(
        n_pos=3, n_neg=0, sign_consistent=True, median=0.01, n_net_t2=3,
        n_constructs=1, independent=True, preregistered=True, cost_verified=True))


def test_disagreeing_family_blocked_even_with_all_gates():
    """族内正负不一致 ⇒ 符号只是代理口径, 不是维度属性。"""
    assert not _is_dimension_level(pf._dimension_conclusion(
        n_pos=2, n_neg=1, sign_consistent=False, median=0.01, n_net_t2=2,
        n_constructs=2, independent=True, preregistered=True, cost_verified=True))


def test_substring_criterion_is_dead():
    """反向对照: 证明【子串判据】确实会误判 —— 否则上面那条修正没有依据。

    ⚠ 这一条是「判据的判据」: 它保证 `_is_dimension_level` 不是白改的。
    """
    cand = _concl()                       # 候选态
    assert "维度级" in cand, "候选文本里确实含这三个字(所以子串判据不可用)"
    assert not _is_dimension_level(cand)
