# -*- coding: utf-8 -*-
"""回归锁: `_verdict` 的 `direction_signal`（MC-2, 2026-10-08 用户签字的冻结面②订正案）。

存在理由（逐字见 `docs/anchor/MECH-FROZEN.md` 2026-10-08 第六次解冻 · ② 订正）:
    11 道判决闸保持原语义，不改。
    `_verdict` 新增 `direction_signal` 字段：
      `|te_t| >= 2` 时，按 `sign(te_ex)` 输出 `+1` / `-1`，否则 `None`。
    该字段只报告测量方向，不改变 PASS/FAIL。
    负显著因子若希望获得 PASS，必须作为新的反向候选重新预注册、
    重新计入 trial 数、重新过全部判决闸。

⚠ 为什么订正成「只加字段、不改闸」（先量后改，⛔ 不是猜的）:
  「只把闸① 改双侧」的**判决翻转数 = 0**（三条独立通路同结论: 真数据 42 行 · 真数据 99 行 ·
  合成样本直接喂 `_verdict`）—— 闸②(`te_net > 0`) 与闸⑦(DSR, `sr = te_ex/te_std` 带符号)
  **也是符号耦合的**, 改完闸① 负显著样本**仍挂这 2 道闸**。⛔ 所以「负显著绿」落不了地;
  ⭐ 且外部材料: 符号翻转是一次**新试验**, 该走新预注册, ⛔ 不该由原闸免费发绿。

⭐ 本文件的两个职责（准则 05「双向夹逼」）:
  ① **正向**: 字段在四个已知样本上都对（含反向的那一半 —— `-1` 必须真的可达,
     ⛔ 否则一个「恒为 +1 或恒为 None」的坏实现也会全绿）;
  ② **闸未被改动**: 闸清单**逐字冻结** + verdict 仍可由 failed_gates 纯函数复算。
"""
from __future__ import annotations

import copy
import inspect

import pytest

from src.agent import factor_backtester as fb
from src.agent.factor_backtester import _verdict

# ── 闸清单（⭐ 逐字取自 `_verdict` 源码; ⛔ 改一个字符串, 下面两条测试都必须变红）──────────
GATE_1 = "test超额>0且|t|>=2"
GATE_2 = "test动态成本后净超额显著为正(net_t>=2)"
GATE_3 = "train/test同号"
GATE_4 = "子区间符号一致>=0.75"
GATE_5 = "置换p<0.05"
GATE_6 = "vs最强单分量有增量"
GATE_8 = "覆盖>=20%(非覆盖子集因子)"
GATE_9 = "缺失机制随机(覆盖子集无系统偏倚)"
GATE_10 = "数据契约(时点宇宙/价格健全/因子有限)"
GATE_11 = "容量闸门(选中股中位日成交额>=1000万)"


def _gate7() -> str:
    """gate⑦ 的名字内嵌 T ⇒ 由常量派生（⛔ 不硬编码 45 —— 改库后该数会变）。"""
    return f"DSR>=0.95(去膨胀,T={fb.DSR_N_TRIALS})"


# ⚠ 闸的**清单**是 11 条（= 冻结面② 说的「11 道判决闸」的所指, 见 `_verdict` docstring 的 1..11）,
#   其中 gate⑥「vs最强单分量有增量」**只在组合因子上才被 append**（`if vs is not None`）。
#   ⇒ 非组合样本上实际**发出 10 条**, 组合样本上 11 条。
#   ⚠ 实测订正（2026-10-08, 本文件第一次跑就红）: 我原先在非组合的期望表里**也**放了 GATE_6
#     ⇒ 闸数断言报「10 != 11」。**错的是期望表, ⛔ 不是源码** —— 源码从来只 append 10 条。
EXPECTED_GATES_NONCOMPOSITE = [GATE_1, GATE_2, GATE_3, GATE_4, GATE_5,
                               _gate7(), GATE_8, GATE_9, GATE_10, GATE_11]
EXPECTED_GATES_COMPOSITE = (EXPECTED_GATES_NONCOMPOSITE[:5] + [GATE_6]
                            + EXPECTED_GATES_NONCOMPOSITE[5:])
# ⚠ 11 条的名字**全集** —— 源码字面量核对用（不论是否 append, 名字都必须在源码里）
ALL_GATE_NAMES = sorted(EXPECTED_GATES_COMPOSITE)


def base_res(sign: int = 1) -> dict:
    """一个【逐闸全绿】的合成样本; sign=-1 ⇒ 整条序列反向（均值/t/skew 翻号, std/kurt/sfc/p 不变）。

    ⭐ 「整条序列反向」才是一个「显著为负」因子的**真实形状** ——
    ⛔ 不是把 `excess_per_horizon` 单独取负（那会造出一个世界里不存在的样本）。
    """
    return {
        "test": {
            "excess_per_horizon": 0.005 * sign,
            "excess_t": 3.0 * sign,
            "excess_net_per_horizon": 0.003 * sign,
            "excess_net_t": 2.5 * sign,
            "excess_std": 0.02,                      # sr = ±0.25
            "n_eff": 500, "n_dates": 500,
            "excess_skew": 0.0 * sign,               # y = -x ⇒ skew 翻号, kurt 不变
            "excess_kurt": 3.0,
        },
        "train": {"excess_per_horizon": 0.004 * sign},
        "stability": {"sign_consistent_frac": 1.0},   # y = -x ⇒ 符号一致率不变
        "p_value_permuted": 0.001,                    # 置换 p 本就双侧 ⇒ 翻转后不变
        "full": {"coverage": 0.90, "capacity_med_amount": 5e7},
        "missing_audit": {},
        "data_contract": {"all_pass": True},
    }


# ══ ① 字段的正向/反向两半 ═══════════════════════════════════════════════════════════════

def test_positive_significant_is_green_and_plus_one():
    """正显著样本 ⇒ PASS 且 direction_signal == +1（⭐ 判据有下界: ⛔ 不是恒红）。"""
    v = _verdict(base_res(+1))
    assert v["verdict"] == "PASS", f"全绿样本竟判 {v['verdict']}, failed={v['failed_gates']}"
    assert v["failed_gates"] == []
    assert v["direction_signal"] == 1


def test_negative_significant_is_red_and_minus_one():
    """⭐⭐ **反向的那一半**: 负显著 ⇒ 仍 FAIL（⛔ 订正案**没有**给它发绿）且 direction_signal == -1。

    ⚠ 这一条同时是「恒为 +1 / 恒为 None 的坏实现」的探针 —— 少了它, 那条错会全绿。
    """
    v = _verdict(base_res(-1))
    assert v["verdict"] == "FAIL", (
        f"负显著因子竟判 {v['verdict']} —— 冻结面②订正案明确要求它**仍然 FAIL**"
        f"（要 PASS 必须走新的反向候选预注册）, failed={v['failed_gates']}")
    assert v["direction_signal"] == -1
    # ⭐ 逐字钉住「为什么它仍红」: 闸① 之外**还**挂着闸②⑦（这就是「只改闸① 爆炸半径=0」）
    assert set(v["failed_gates"]) == {GATE_1, GATE_2, _gate7()}, (
        f"负显著样本的失败闸集合变了: {sorted(v['failed_gates'])} —— "
        f"若闸②/⑦ 被改成双侧, 「只改闸① 翻转数=0」这条测量就不再成立, 需重新走流程")


def test_not_significant_has_no_direction_signal():
    """不显著 ⇒ `direction_signal is None`（⛔ 不宣布方向）。"""
    res = base_res(+1)
    res["test"]["excess_t"] = 1.9          # |t| < 2
    v = _verdict(res)
    assert v["direction_signal"] is None
    assert v["verdict"] == "FAIL"          # 闸① 不过 ⇒ 仍 FAIL（字段不救它）


def test_missing_t_field_is_none_not_crash():
    """`excess_t` 缺失(=0.0 兜底) ⇒ None, ⛔ 不抛、⛔ 不假装有方向。"""
    res = base_res(+1)
    res["test"].pop("excess_t")
    assert _verdict(res)["direction_signal"] is None


def test_zero_excess_with_large_t_declares_no_direction():
    """边界: `te_ex == 0` 而 `|t| >= 2`（现实中罕见）⇒ None, ⛔ 不默认成 -1。"""
    res = base_res(+1)
    res["test"]["excess_per_horizon"] = 0.0
    v = _verdict(res)
    assert v["direction_signal"] is None


# ══ ② 边界 `|t| = 2`（定义锁死: 算显著, 用 `>=`）═══════════════════════════════════════

@pytest.mark.parametrize("t,excess,expect", [
    (2.0, +0.005, 1),        # ⭐ 边界**正好**取到 ⇒ 算显著
    (2.0000001, +0.005, 1),
    (1.9999999, +0.005, None),   # ⭐ 边界内侧 ⇒ 不算显著（⛔ 若把 `>=` 写成 `>`, 上面第一行会红）
    (-2.0, -0.005, -1),
    (-1.9999999, -0.005, None),
])
def test_boundary_two_is_significant(t, excess, expect):
    """`|t| = 2` **算显著**（`>=`）—— 与冻结面② 的逐字定义一致。

    ⚠ `excess` 与 `t` **必须同号** —— 真实样本里 `te_t = 均值/标准差 * sqrt(n)` ⇒ 两者必然同号;
    本文件第一次跑时我**只**翻了 `t` 而没翻 `excess`, 造出一个 `te_ex>0 ∧ te_t<0` 的**不可能样本**,
    于是断言红在「我造错了样本」上, ⛔ 不是源码错。
    """
    res = base_res(+1)
    res["test"]["excess_t"] = t
    res["test"]["excess_per_horizon"] = excess
    assert _verdict(res)["direction_signal"] == expect


def test_inconsistent_pair_follows_sign_of_excess_literally():
    """⚠ 退化分支建档: 若 `te_ex` 与 `te_t` **异号**（真实样本里不可能）, 字段按 **`sign(te_ex)`** 走。

    ⭐ 钉住它是因为: 一个 `if te_ex > 0: +1 else: -1` 的写法在这个输入上会给 `-1`
    （把「不显著/无方向」错报成「负显著」）, 而本仓的写法给 `-1` **只**当 `te_ex < 0`。
    两者在**所有真实样本上完全相同** ⇒ 只有这种退化输入才分得开。
    """
    res = base_res(+1)
    res["test"]["excess_t"] = -3.0          # |t| >= 2 但经济量是正的
    assert _verdict(res)["direction_signal"] == 1


# ══ ③ 闸未被改动（「11 道判决闸一字不改」的机读形式）════════════════════════════════════

def test_gate_inventory_is_frozen_noncomposite():
    """⭐ 非组合因子的闸清单必须**逐字**等于那 10 条（= 11 条全集 去掉条件闸⑥）。

    ⚠ 报告里必须打出**分母**(准则: 数出来的闸必须同时给下界, 否则塌到 1 也全绿)。
    """
    v = _verdict(base_res(+1))
    got = [g["gate"] for g in v["gates"]]
    assert len(got) == 10, f"闸数 = {len(got)}（期望 10）: {got}"
    assert got == EXPECTED_GATES_NONCOMPOSITE, (
        "闸清单被改动了（冻结面②订正案: 11 道判决闸一字不改）\n"
        f"  期望: {EXPECTED_GATES_NONCOMPOSITE}\n  实得: {got}")


def test_composite_adds_exactly_one_gate():
    """组合因子**只**多 gate⑥ ⇒ 11 条 —— 锁住「条件闸只有一条」, ⛔ 防止别处悄悄多一条。"""
    res = base_res(+1)
    res["vs_best_single"] = {"increment": 0.002}
    got = [g["gate"] for g in _verdict(res)["gates"]]
    assert len(got) == 11, f"组合样本闸数 = {len(got)}（期望 11）: {got}"
    assert got == EXPECTED_GATES_COMPOSITE, got


def test_gate_names_are_literal_in_source_not_reconstructed():
    """⚠ 源码级: 那 11 条**字面量**必须真的出现在 `_verdict` 源码里。

    ⛔ 防的是「测试从别处抄了一份期望值」—— 期望值必须与被测对象同源,
    否则测试与实现可以**一起**漂移而全绿。
    """
    src = inspect.getsource(fb._verdict)
    for name in ALL_GATE_NAMES:
        if name == _gate7():
            assert "DSR>=0.95(去膨胀,T={n_trials})" in src, "gate⑦ 的 f-string 模板变了"
            continue
        assert f'"{name}"' in src, f"闸名字面量 {name!r} 不在 _verdict 源码里"


def test_verdict_is_a_pure_function_of_failed_gates():
    """⭐ `verdict` 仍**只**由 `failed_gates` / `narrow_note` 决定 —— 新字段⛔ 不参与判决。

    ⚠ 这是「不改 PASS/FAIL」的直接机读形式: 若有人让 `direction_signal` 影响 verdict, 这里变红。
    """
    for sign in (+1, -1):
        v = _verdict(base_res(sign))
        expected = ("PASS" if not v["failed_gates"]
                    else ("NARROW" if v["narrow_note"] else "FAIL"))
        assert v["verdict"] == expected, f"sign={sign}: verdict 不再由 failed_gates 决定"
        # ⛔ 字段名不许混进闸名（否则「闸清单冻结」会被一个改名绕过）
        assert all("direction_signal" not in g["gate"] for g in v["gates"])


def test_field_does_not_mutate_its_input():
    """`_verdict` 不得就地改写入参（下游会把 res 存库/复用）。"""
    res = base_res(+1)
    before = copy.deepcopy(res)
    _verdict(res)
    assert res == before, "⛔ _verdict 就地改了入参"


def test_returned_dict_advertises_the_field():
    """接线≠生效: 字段必须真的**出现在返回的那份输出里**（不是只在内部算了一下）。"""
    v = _verdict(base_res(+1))
    assert "direction_signal" in v, f"返回字典缺 direction_signal, 实有键 = {sorted(v)}"
