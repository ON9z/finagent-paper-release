# -*- coding: utf-8 -*-
"""G-5 组合层 shadow 的纯函数守卫 —— 只测 `judge / corr / ir`，⛔ 不跑回测。

用户 2026-10-18 裁决逐字：「建组合层检验（族间相关 <0.5 且组合 IR > 单族最大 IR），先 shadow」。
⚠ 这些断言**在自动通路上**（pytest），比脚本自己的 `--selftest` 更难被忘掉。

## 两个方向都喂（准则 18）
· 只测「会判不过」⇒ 一条恒 False 的实现也能全绿；
· 只测「会判过」  ⇒ 一条恒 True 的实现也能全绿。
⇒ 每个判据都同时喂**该过的**与**该不过的**。
"""
from __future__ import annotations

import importlib.util as _ilu
from pathlib import Path

_p = Path(__file__).resolve().parent.parent / "scripts" / "g5_portfolio_shadow.py"
_spec = _ilu.spec_from_file_location("g5_portfolio_shadow", _p)
g5 = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(g5)


def test_corr_is_plus_one_and_minus_one():
    base = [0.01, -0.005, 0.004, 0.012, -0.003, 0.006, 0.002, -0.001]
    assert abs(g5.corr(base, [x * 2 for x in base]) - 1.0) < 1e-9
    assert abs(g5.corr(base, [-x for x in base]) + 1.0) < 1e-9


def test_corr_of_uncorrelated_is_near_zero_not_one():
    """⚠ 反向对照：如果 corr 恒返回 1，前一条仍绿 —— 这一条会红。"""
    a = [1.0, -1.0, 1.0, -1.0, 1.0, -1.0]
    b = [1.0, 1.0, -1.0, -1.0, 1.0, 1.0]
    c = g5.corr(a, b)
    assert c is not None and abs(c) < 0.5, c


def test_corr_undefined_cases_are_none_not_zero():
    """样本不足 / 常数列 ⇒ None（⚠ 判不了 ≠ 0，⛔ 不许让它静默变成「过」）。"""
    assert g5.corr([1.0, 2.0], [1.0, 3.0]) is None
    assert g5.corr([1.0] * 5, [1.0, 2.0, 3.0, 4.0, 5.0]) is None


def test_ir_undefined_cases_are_none():
    assert g5.ir([0.01, 0.02]) is None
    assert g5.ir([0.01] * 5) is None


def test_ir_sign_follows_mean():
    up = g5.ir([0.01, 0.02, 0.015, 0.03, 0.005])
    down = g5.ir([-0.01, -0.02, -0.015, -0.03, -0.005])
    assert up is not None and down is not None and up > 0 > down


def test_abs_corr_threshold_cannot_be_bypassed_by_negative_sign():
    """ρ=−0.9 同样违反「|ρ| < 0.5」—— ⛔ 不拿「负相关更好」替它挡掉阈值。"""
    for rho in (0.9, -0.9):
        j = g5.judge({"a": 2.0, "b": 2.0}, {"a|b": rho}, 2.5)
        assert j["corr_ok"] is False and j["pass"] is False, rho


def test_combined_ir_must_strictly_exceed_the_best_single():
    eq = g5.judge({"a": 2.0, "b": 1.0}, {"a|b": 0.1}, 2.0)   # 相等 ⇒ 不过
    gt = g5.judge({"a": 2.0, "b": 1.0}, {"a|b": 0.1}, 2.5)   # 严格大 ⇒ 过
    assert eq["ir_ok"] is False and eq["pass"] is False
    assert gt["ir_ok"] is True and gt["pass"] is True


def test_undefined_inputs_never_pass():
    """空表 / 组合 IR 缺失 ⇒ pass=False（⚠ 判不了 ⛔ 不许读成「过」）。"""
    assert g5.judge({}, {}, None)["pass"] is False
    assert g5.judge({"a": 1.0}, {"a|b": 0.1}, None)["pass"] is False
