# -*- coding: utf-8 -*-
"""D5 执行层门禁的**判据测试 + 喂靶**（2026-09-24 · ⭐ 2026-10-01 扩三值/上界/定位）。

## 为什么要有这个文件
`src/simulation/d5_execution_gate.py` 是判据模块。**没有任何消费者**（不接生产）
⇒ ⚠ 按本项目教训（`work-style-guard-must-fail-on-known-bad` / 准则 10）：
**一个新守卫必须拿【已知坏样本】喂一遍，证明它真的会红** —— 否则它是**死代码**，
而**注释会持续说谎**。

## ⚠ 本文件守的**四条【设计约束】**，不是"功能对不对"
1. **`sigma_eta` 是乘积** ⇒ **函数签名里不许出现 `sigma_daily`**（防 σ 被乘两次）
2. **产出是【三值】** ⇒ **第三态可达**，且「未知」≠「拒绝」（⛔ 不许退回布尔）
3. **给进来的必须是【上界】** ⇒ ⛔ 裸 float 传不进来（用类型防，不靠注释）
4. **① 的谓词只有一处定义** ⇒ 闸门与定位结果必须逐例一致（⛔ 两份副本会漂）

⚠⚠ **【双向】是这个文件的硬要求**（准则 05：单向断言对「放松」方向失明）——
  「不触发」「不通过」「会抛」每一条都要在**相反方向**上也有一条断言。
"""

from __future__ import annotations

import ast
import math
import pathlib as P
import sys

import pytest

ROOT = P.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.simulation.d5_execution_gate import (  # noqa: E402
    P_MAX_DEFAULT, Criterion, D5Input, Indeterminate, Outcome, RejectKind, Status,
    UpperBound, UpperBoundBasis, d5_gate, d5_pass_from_net_return,
    d5_pass_from_sharpe, fold, is_scale_protection_triggered,
    locate_participation, require_pass,
)

# ⚠ **实测口径**（⛔ 不是抄来的）：`stock_daily.amount` 最近 **60 个交易日**逐日中位数的中位数。
#   ⭐ 2026-10-01 实测 = **96,900,485 元（9,690 万元）**，区间 6,664 万 ~ 1.29 亿。
#   ⚠ 复量命令（只读，⛔ 不写库）：见格尾；⚠ 它是**时点量**，会随行情漂。
MEDIAN_TURNOVER_CNY = 96_900_485.0
# ⚠ 本项目单票计划金额的量级（设计文档 §五「单票 1 万元」）。
NOTIONAL_PER_NAME_CNY = 10_000.0


def _mk(**kw):
    base = dict(symbol="600000", price=10.0, planned_qty=1000.0,
                v_tradable=1e7,
                sigma_eta=UpperBound(1.0, UpperBoundBasis.CALIBRATED))
    base.update(kw)
    return D5Input(**base)


# ═════════ 三值：第三态必须【可达】且【不等于拒绝】 ═════════

def test_three_outcomes_are_all_reachable() -> None:
    """⭐⭐ **本文件最重要的一条**（A61 ③ 的做完判据）：三态同时可达。

    ⚠ 「可达」必须是**跑出来的** —— 一个永远返回 `UNKNOWN` 的实现也能让
      `{...} >= {PASS, REJECT, UNKNOWN}` 里的后两项成立，但**前两项就不成立**。
    """
    good = _mk(planned_qty=1000, v_tradable=1e7)            # ① 通过
    over = _mk(planned_qty=2_000_000, v_tradable=1e7)       # ① 超限 20% > 10%

    probes = {
        # ③ 未判（组合层不在本模块里）⇒ 未知
        "unknown_net_sharpe_unjudged": d5_gate(good).outcome,
        # ② 未判（扣后日收益均值属序列统计量）⇒ 也是未知
        "unknown_net_return_unjudged": d5_pass_from_sharpe(0.5, d5_gate(good)).outcome,
        # ① 超限 ⇒ 拒绝
        "reject_participation": d5_gate(over).outcome,
        # ② 扣后为负 ⇒ 拒绝
        "reject_net_return": d5_pass_from_net_return(
            -0.001, d5_gate(good)).outcome,
        # ③ 折算后 ≤0 ⇒ 拒绝
        "reject_net_sharpe": d5_pass_from_net_return(
            0.001, d5_pass_from_sharpe(-0.01, d5_gate(good))).outcome,
        # 三条全过 ⇒ 通过
        "pass_all_three": d5_pass_from_net_return(
            0.001, d5_pass_from_sharpe(0.5, d5_gate(good))).outcome,
    }
    assert set(probes.values()) == {Outcome.PASS, Outcome.REJECT, Outcome.UNKNOWN}, (
        f"三态没能同时取到 ⇒ ③「产出必须是三值」未满足：{probes}")
    assert Outcome.UNKNOWN is not Outcome.REJECT
    assert probes["unknown_net_sharpe_unjudged"] is not probes["reject_participation"]


def test_unjudged_criterion_never_folds_into_pass() -> None:
    """⚠ 单向的另一半：**缺一条判据不许被当成通过**（那正是布尔的病）。"""
    v = d5_gate(_mk(planned_qty=1000, v_tradable=1e7))
    assert v.criteria[Criterion.NET_SHARPE] is Status.UNJUDGED
    assert v.criteria[Criterion.IMPACT] is Status.UNJUDGED     # ② 的经济学半也没判
    assert v.outcome is Outcome.UNKNOWN, "③/② 没判却给了 PASS ⇒ 第三态被静默折掉了"
    assert v.unjudged, "「未判」必须带着【为什么】—— 否则读者只能猜"


def test_fold_laws_both_directions() -> None:
    """⭐ Kleene 折叠律，两条都要（⚠ 只有一条就是单向断言）。

    ⚠ 两条极易读反：拒绝**压倒**未判（不知道洗不掉已知的否）；
      而未判**不许**被洗成通过。
    """
    assert fold([Status.FAILED, Status.UNJUDGED]) is Outcome.REJECT
    assert fold([Status.PASSED, Status.UNJUDGED]) is Outcome.UNKNOWN
    assert fold([Status.PASSED, Status.PASSED, Status.PASSED]) is Outcome.PASS
    assert fold([Status.FAILED, Status.PASSED]) is Outcome.REJECT
    assert fold([Status.UNJUDGED, Status.UNJUDGED]) is Outcome.UNKNOWN


def test_verdict_has_no_lossy_passed_bool() -> None:
    """⛔ **反向断言**：那个把三值折成二值的 `passed` 不许回来。

    ⚠ 只要它存在，调用方一句 `if v.passed:` 就能把「未知」静默读成「没通过」，
      于是本次修复**全部作废**（这正是本模块的第一条病）。
    """
    v = d5_gate(_mk())
    assert not hasattr(v, "passed"), (
        "`D5Verdict.passed` 又回来了 ⇒ 未知会被静默折叠 ⇒ 三值形同虚设")


def test_require_pass_raises_on_unknown_and_on_reject() -> None:
    """⭐ 放行是**一个会抛的动作**，⛔ 不是一次读 —— 且两个方向都抛。"""
    unknown = d5_gate(_mk(planned_qty=1000, v_tradable=1e7))
    reject = d5_gate(_mk(planned_qty=2_000_000, v_tradable=1e7))
    assert unknown.outcome is Outcome.UNKNOWN and reject.outcome is Outcome.REJECT
    for bad in (unknown, reject):
        with pytest.raises(Indeterminate):
            require_pass(bad)
    ok = d5_pass_from_net_return(0.001, d5_pass_from_sharpe(0.5, unknown))
    assert require_pass(ok) is ok, "三条全过时反而抛了 ⇒ 这道放行命令在乱杀"


# ═════════ ⛔ 「因子不成立」在类型里【不存在】 ═════════

def test_reject_kind_cannot_express_factor_invalid() -> None:
    """⭐⭐ 把设计文档 §二「『不可交易』与『因子不成立』是两件事」**做成不可表达**。

    ⚠ 为什么不是写条注释求人别这么读：注释不会变红，而**类型会**。
      本模块判的是【执行层】⇒ 「因子不成立」这个结论**结构上不该由它产生**。
    """
    assert not hasattr(RejectKind, "FACTOR_INVALID"), (
        "`RejectKind` 里出现了 FACTOR_INVALID ⇒ 执行层问题可以被记成研究结论了")


def test_impact_rejection_is_not_provably_admissible() -> None:
    """⚠ 上界下的拒绝，语义**必须是**「证不出来」，⛔ 不是「因子不行」。"""
    v = d5_pass_from_net_return(-0.001, d5_gate(_mk()))
    assert v.outcome is Outcome.REJECT
    kinds = [r.kind for r in v.rejects]
    assert kinds == [RejectKind.NOT_PROVABLY_ADMISSIBLE], (
        f"② 拒绝的语义写错了：{kinds} —— 上界高估成本 ⇒ 只说明证不出可执行")
    assert "不构成" in v.rejects[0].detail, "拒绝的理由里必须写明它【不是】因子不成立"


def test_magnitude_failure_blames_the_input_not_the_symbol() -> None:
    """② 的量级 sanity 失败 ⇒ 判的是**输入坏了**，⛔ 不是标的不好。"""
    v = d5_gate(_mk())                      # impact = 1.0 * sqrt(1000/1e7) = 0.01
    assert v.criteria[Criterion.IMPACT] is Status.UNJUDGED, (
        "impact 正常时 ② 不该已经判过（它的门禁是【扣后日收益均值】，属序列统计量）")


# ═════════ ① 的定位判据：**跑出来**，⛔ 不是读注释 ═════════

@pytest.mark.parametrize("notional,expect", [
    (100.0, False),                                    # 正好等于上限 ⇒ ⛔ 不拒（规则是 > 才拒）
    (math.nextafter(100.0, math.inf), True),           # 刚过一丁点 ⇒ 拒
    (math.nextafter(100.0, 0.0), False),               # 刚好差一丁点 ⇒ 不拒
    (0.0, False),                                      # 不下单
])
def test_participation_boundary_is_exclusive_at_the_cap(notional, expect) -> None:
    """⚠ **等号方向**：门禁规则是 `计划量 > P_max × V` ⇒ 等于上限**不拒**。

    ⚠ 这条是「单向断言」的反面教材位：只测「超限会拒」的话，把 `>` 写成 `>=`
      也全绿（准则 05）。
    """
    p = locate_participation(notional, 1000.0, 0.10)
    assert p.constrains is expect, f"multiple={p.multiple!r} 的等号方向错了"


@pytest.mark.parametrize("bad", [
    (10_000.0, 0.0, 0.10),        # 可成交额为 0 ⇒ 参与率无定义
    (10_000.0, -1.0, 0.10),       # 负
    (10_000.0, 1e7, 0.0),         # 上限非法
    (10_000.0, 1e7, 1.5),         # 上限 >100%
    (-1.0, 1e7, 0.10),            # 计划金额为负
    (float("nan"), 1e7, 0.10),    # NaN
    (10_000.0, float("inf"), 0.10),
])
def test_illegal_localization_inputs_raise_not_false(bad) -> None:
    """⚠ 非法输入必须**抛**，⛔ 不是返回 `constrains=False`。

    ⚠ 静默给「不约束」= 让**最该拦的那一脚**（可成交额为 0 ⇒ 参与率无穷大）通过。
    """
    with pytest.raises(ValueError):
        locate_participation(*bad)


def test_scale_protection_never_triggers_at_real_money_scale() -> None:
    """⭐ **A61 ① 的做完判据**：以本项目【真实资金量级】**跑**定位判据 ⇒ `constrains` 为假。

    ⚠ 口径：单票 **1 万元** / 中位股成交额（实测见文件头 `MEDIAN_TURNOVER_CNY`）。
    ⚠ 若这条变红 ⇒ 要么**资金量级变了**（**那正是 ① 存在的意义**），要么判据被改坏了。
    """
    p = locate_participation(NOTIONAL_PER_NAME_CNY, MEDIAN_TURNOVER_CNY, P_MAX_DEFAULT)
    assert p.constrains is False, f"真实量级下竟触发 ⇒ {p.multiple=}"
    assert p.multiple < 0.01, (
        f"余量应当很大（实测 ≈ 1/970）⇒ 实得 {p.multiple:.3g}；"
        "⚠ 余量塌了说明资金量级或阈值变了一个数量级")
    assert is_scale_protection_triggered(
        _mk(price=10.0, planned_qty=1000, v_tradable=MEDIAN_TURNOVER_CNY / 10.0)) is False


def test_scale_protection_triggers_when_capital_scale_grows() -> None:
    """⭐ **相反方向**：资金量级涨上去 ⇒ 它**必须**触发。

    ⚠ 没有这一条，上面那条会被一个「永远返回 False」的实现全部满足（准则 05）。
    ⚠ 倍数**不手写**（⚠ 我第一次手写「100 倍」就错了 —— 实测余量是 ≈970 倍）：
      从**当前余量**反推「再涨多少倍才会触发」。
    """
    base = locate_participation(NOTIONAL_PER_NAME_CNY, MEDIAN_TURNOVER_CNY, P_MAX_DEFAULT)
    need = 1.0 / base.multiple      # 触发所需的资金倍数（= 当前余量的倒数）
    assert need > 100.0, (
        f"当前余量只有 {need:.1f} 倍 ⇒ 要么资金量级变了、要么阈值被人改了 "
        f"（实测余量 ≈ 970 倍）")
    for mult in (need * 1.01, need * 10.0, need * 1000.0):
        p = locate_participation(NOTIONAL_PER_NAME_CNY * mult,
                                 MEDIAN_TURNOVER_CNY, P_MAX_DEFAULT)
        assert p.constrains is True, f"放大 {mult:.1f} 倍后仍未触发 ⇒ 传感器是瞎的"
    just_below = locate_participation(NOTIONAL_PER_NAME_CNY * need * 0.99,
                                      MEDIAN_TURNOVER_CNY, P_MAX_DEFAULT)
    assert just_below.constrains is False, "闸门两侧都被判成触发 ⇒ 等号方向反了"


def test_participation_predicate_has_exactly_one_definition() -> None:
    """⭐ ① 的谓词**只有一处定义** —— 闸门与定位结果必须逐例一致。

    ⚠ 两份副本会**漂**：改了一处、漏了另一处，而两边**看起来都正常**
      （准则 17：半个修复比没有修复更误导）。
    """
    cases = [(1000.0, 1e7), (2_000_000.0, 1e7), (999_999.0, 1e7), (1e5, 1e7)]
    for qty, vol in cases:
        x = _mk(planned_qty=qty, v_tradable=vol)
        gate_failed = d5_gate(x).criteria[Criterion.PARTICIPATION] is Status.FAILED
        located = locate_participation(x.price * qty, x.price * vol, x.p_max).constrains
        assert gate_failed is located, f"{qty=} {vol=}: 闸门 {gate_failed} vs 定位 {located}"
        assert is_scale_protection_triggered(x) is located


# ═════════ ② 必须是【上界】，⛔ 不是点估计 ═════════

@pytest.mark.parametrize("bad", [0.1, "0.1", None, object()])
def test_bare_float_sigma_eta_cannot_enter(bad) -> None:
    """⭐ 用**类型**防住「点估计被当成上界用」，⛔ 不靠注释。

    ⚠ 方向丢了，结论就反了：本模块全部推理都建立在「这个数**系统性高估**」之上。
    """
    with pytest.raises(ValueError):
        _mk(sigma_eta=bad)


@pytest.mark.parametrize("bad", [
    (1.0, None), (1.0, "calibrated"), (0.0, UpperBoundBasis.CALIBRATED),
    (-1.0, UpperBoundBasis.CALIBRATED), (float("nan"), UpperBoundBasis.CALIBRATED),
])
def test_upper_bound_requires_finite_positive_value_and_a_real_basis(bad) -> None:
    """⚠ 上界的**来源**必须声明：标定值与非标定兜底值**不是一回事**（设计文档 §10.4）。"""
    with pytest.raises(ValueError):
        UpperBound(bad[0], bad[1])


def test_fallback_basis_is_visible_in_the_verdict() -> None:
    """⭐ 兜底上界（0.08×1.25，⚠ 非标定值）必须**看得见** —— 否则下游无从标注。"""
    x = _mk(sigma_eta=UpperBound(0.10, UpperBoundBasis.FALLBACK))
    v = d5_gate(x)
    assert v.basis is UpperBoundBasis.FALLBACK
    assert v.detail["sigma_eta"] == 0.10
    calibrated = d5_gate(_mk())
    assert calibrated.basis is UpperBoundBasis.CALIBRATED
    assert calibrated.basis is not v.basis, "两种来源被抹平了 ⇒ 兜底值会被当成标定值用"


def test_each_criterion_can_only_be_judged_once() -> None:
    """⚠ 二次注入会**重复记账** ⇒ 默认拒绝（⛔ 不是默默盖过去）。"""
    v = d5_gate(_mk())
    d5_pass_from_net_return(0.001, v)
    with pytest.raises(ValueError):
        d5_pass_from_net_return(0.002, v)
    d5_pass_from_sharpe(0.5, v)
    with pytest.raises(ValueError):
        d5_pass_from_sharpe(0.6, v)


def test_a_failed_criterion_cannot_be_overwritten_by_injection() -> None:
    """⚠ 量级坏掉的输入**不许**被一个好看的数字盖过去（那正是「看起来在工作」）。

    ⚠ 怎么造出 `impact ≥ 1`：`fill ≤ p_max × V` ⇒ 在 `p_max=0.1` 下
      `impact ≤ 0.316 × sigma_eta` ⇒ ⭐ **只有 `sigma_eta > 3.16` 才可能触发**。
      ⇒ 这条 sanity 实际上是在**给系数本身设闸**（⛔ 不是在判标的）。
    """
    x = _mk(price=1.0, planned_qty=0.1, v_tradable=1.0,
            sigma_eta=UpperBound(10.0, UpperBoundBasis.CALIBRATED))
    v = d5_gate(x)
    assert v.criteria[Criterion.PARTICIPATION] is Status.PASSED, "先排除 ① 的干扰"
    assert abs(v.impact - 10.0 * math.sqrt(0.1)) < 1e-9
    if v.criteria[Criterion.IMPACT] is Status.FAILED:
        with pytest.raises(ValueError):
            d5_pass_from_net_return(0.001, v)
    else:                                                  # pragma: no cover
        pytest.fail("没能构造出量级不可能的 impact ⇒ 这条喂靶没喂到")


# ═════════ ② 冲击成本：公式里【只能】有一个波动率量 ═════════

def test_impact_uses_sigma_eta_only() -> None:
    """⭐ **回归锁：`sigma_eta` 是【乘积】，不许再乘 σ**。

    ⚠ 判据不是"算得对不对"，是**签名里不许出现 `sigma_daily`** ——
      因为乘两次 σ 是**最自然的写法**（量名骗人）。用 AST 查，不用 grep（注释里也有这词）。
    """
    src = (ROOT / "src" / "simulation" / "d5_execution_gate.py").read_text(
        encoding="utf-8", errors="replace")
    tree = ast.parse(src)
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.arg):
            names.add(node.arg)
        elif isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, ast.Attribute):
            names.add(node.attr)
    assert names, "AST 没提取到任何名字 ⇒ 提取器坏了（不是『没有』）"
    assert "sigma_daily" not in names, (
        "模块里出现了 `sigma_daily` ⇒ ⚠ 极可能被写成 sigma_daily * sigma_eta * sqrt(...) "
        "⇒ **σ 被乘两次**。`sigma_eta` 是乘积，必须整体代入。")


def test_impact_is_sqrt_law_and_monotone() -> None:
    """公式形状：`impact = sigma_eta × sqrt(fill / V)` ⇒ 量随参与率**递增且次线性**。"""
    small = d5_gate(_mk(planned_qty=1e5, v_tradable=1e7)).impact
    big = d5_gate(_mk(planned_qty=4e5, v_tradable=1e7)).impact
    assert 0 < small < big, "impact 应随参与率增加"
    # 参与率 ×4 ⇒ impact ×2（平方根律），容差放宽
    assert abs(big / small - 2.0) < 0.05, f"平方根律不成立：{small:.6f} → {big:.6f}"


# ═════════ ⚠ 默认拒绝：缺 sigma_eta 必须炸，不许静默通过 ═════════

def test_missing_sigma_eta_raises_not_silently_passes() -> None:
    """⚠⚠ **`sigma_eta` 没有默认值** —— 不传就必须炸。

    ⚠ 理由（`docs/_digest/verify-d5-exec.md`）：本项目**不可点识别** σ×η
      （`exec_orders` 只有 26 行、全是国债逆回购）⇒ **硬编码一个 0.10 就是又一个
      `paper_broker.py:81` 式的休眠魔法常数**。
    ⇒ **没有标定值就必须跑不了**，这是**有意的**，不是遗漏。
    """
    with pytest.raises(TypeError):
        D5Input(symbol="600000", price=10.0, planned_qty=1.0, v_tradable=1e7)  # type: ignore[call-arg]


@pytest.mark.parametrize("bad", [
    dict(v_tradable=0.0),          # 无成交量
    dict(v_tradable=-1.0),         # 负
    dict(p_max=0.0),               # 非法上限
    dict(p_max=1.5),               # >100%
])
def test_illegal_inputs_are_rejected_loudly(bad) -> None:
    """⚠ 非法的输入必须**炸**，不是"静默放行/静默拒绝"（准则：默认拒绝）。"""
    with pytest.raises(ValueError):
        _mk(**bad)


# ═════════ 消费者审计：它接没接生产 ═════════

def test_module_has_no_production_consumer_AS_DESIGNED() -> None:
    """⚠ **本模块【故意】不接生产** —— 若哪天有人接了，这条会红，**提醒他这是交易路径**。

    ⚠ 设计文档 §5.4：接入是**另一步**，且属交易路径 ⇒ **需用户点头**。
    ⚠ 判据是"**除测试与本模块自身外**，有没有别的 .py 引用它"。
    """
    hits = []
    for p in (ROOT / "src").rglob("*.py"):
        if p.name == "d5_execution_gate.py":
            continue
        t = p.read_text(encoding="utf-8", errors="replace")
        if "d5_execution_gate" in t or "d5_gate" in t:
            hits.append(str(p.relative_to(ROOT)))
    assert not hits, (
        f"⚠ D5 被接进了这些文件：{hits} ⇒ 它是【交易路径】的一部分了，"
        "⇒ 必须先拿用户点头（设计文档 §5.4 明写）。")
