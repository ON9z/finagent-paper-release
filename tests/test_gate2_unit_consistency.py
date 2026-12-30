# -*- coding: utf-8 -*-
"""关 2（`_gate2_aux`）的量纲一致性 + **闸门真的会 FAIL** 的行为守卫（#149）。

## 缺陷（2026-09-20 已修，OPT-A）
`src/agent/constraint_judge.py` 的关 2 原为
```python
    pass_ = net_fc >= net_f - _UTIL_TOL
```
`_UTIL_TOL` 派生自 `param_tuner.TOL["sharpe"]`（**Sharpe 量纲**），而 `net_f`/`net_fc` 是
**每期 excess_net 均值**（收益量纲）—— **单元不匹配**。

**实证后果**：1152 点人口（32 因子×12 干预×3 参数，val 段）通过率 **99.91%**（仅 1 条 FAIL）。
**根因**：容差 `0.02` **大于 `net_F` 全体绝对值的上界 `0.018`** ⇒ 除非发生灾难性反转，恒过
⇒ **这一关形同虚设**。

**修法**：改为同量纲比较 `sharpe_FC >= sharpe_F - _UTIL_TOL` ⇒ 通过率 79.51%（236 FAIL）。
已注册 5 trial 的 `failed_gate` 从未出现 `2_aux` ⇒ **0 翻转**（不改历史判决）。

## 这一类缺陷为什么值得一个常驻守卫
它是 `work-style-guard-must-fail-on-known-bad` 的另一面：**不是守卫不能 FAIL，而是守卫的判据
量纲不匹配 ⇒ 它对绝大多数输入恒 PASS**。同族于一个「不可能为真」的守卫（如把有生产者的表
列进 `NO_PRODUCER`）—— **买走注意力**。

## 已知坏版本喂靶
本文件第一个测试**同时**跑新旧两个公式，并断言「旧 PASS / 新 FAIL」。
若有人把关 2 改回收益量纲，`test_gate2_fails_on_sharpe_degradation` 立刻红。
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT))

from src.agent import constraint_judge as cj  # noqa: E402


def _degrading_case():
    """构造一个**判别性**用例：`w` 专挑坏日子持仓。

    `net` = 前半 +0.02 / 后半 -0.01（200 点）
      · Sharpe(net) ≈ 0.333
    `w` = 前半 0 / 后半 1 ⇒ `net*w` = 前半 0 / 后半 -0.01
      · Sharpe(net*w) = -1.0        ⇒ **ΔSharpe ≈ -1.333**（远低于 -0.02 ⇒ 必须 FAIL）

    而**收益量纲**下：net_f = +0.005、net_fc = -0.005 ⇒ Δ = **-0.01 > -0.02** ⇒ 旧式 **PASS**。
    """
    net = np.concatenate([np.full(100, 0.02), np.full(100, -0.01)])
    w = np.concatenate([np.zeros(100), np.ones(100)])
    return net, w


def test_gate2_fails_on_sharpe_degradation():
    """**核心判据**：Sharpe 被 `w` 大幅打坏时，关 2 必须 FAIL。"""
    net, w = _degrading_case()
    g = cj._gate2_aux(net, w, 20)
    assert g["sharpe_FC"] < g["sharpe_F"] - cj._UTIL_TOL, (
        f"本用例的构造前提不成立: sharpe_F={g['sharpe_F']} sharpe_FC={g['sharpe_FC']}")
    assert g["pass"] is False, (
        f"Sharpe 从 {g['sharpe_F']} 塌到 {g['sharpe_FC']}（Δ={g['sharpe_delta']}），"
        f"关 2 却判 PASS ⇒ 闸门形同虚设（#149 复发）")


def test_gate2_known_bad_version_would_pass_this_case():
    """**已知坏版本喂靶**：同一个用例，**修前的收益量纲公式**必须 PASS。

    这证明上面那条断言**不是恒真** —— 它真的能区分修前/修后。
    """
    net, w = _degrading_case()
    f = net[~np.isnan(net)]
    fc = (net * w)[~np.isnan(net)]
    old_pass = bool(fc.mean() >= f.mean() - cj._UTIL_TOL)          # 修前公式（收益量纲）
    new_pass = cj._gate2_aux(net, w, 20)["pass"]                    # 修后公式（Sharpe 量纲）
    assert old_pass is True, (
        "修前公式在本用例上竟然 FAIL —— 该用例失去区分力，本守卫退化为恒真")
    assert new_pass is False, "修后公式在本用例上竟然 PASS"
    assert old_pass != new_pass, "新旧两式在本用例上结论相同 ⇒ 本守卫无区分力"


def test_gate2_passes_when_weight_does_not_degrade_sharpe():
    """反向：`w` 全 1（不改变任何东西）⇒ Sharpe 不变 ⇒ 必须 PASS（防守卫改成恒 FAIL）。"""
    net = np.concatenate([np.full(100, 0.02), np.full(100, -0.01)])
    g = cj._gate2_aux(net, np.ones(200), 20)
    assert g["pass"] is True, (
        f"w 恒 1 时 Sharpe 应不变，却判 FAIL（sharpe_F={g['sharpe_F']} "
        f"sharpe_FC={g['sharpe_FC']}）—— 守卫过严")


def test_gate2_tolerance_is_in_sharpe_unit():
    """量纲的一致性必须**可机检**：比较量必须是 Sharpe 差值，不是收益均值差。"""
    net, w = _degrading_case()
    g = cj._gate2_aux(net, w, 20)
    assert g["cmp_unit"] == "sharpe" == g["tol_unit"]
    # 该用例里 |收益均值差| = 0.01 **小于** 容差，而 |Sharpe 差| = 1.333 **远大于**容差
    # ⇒ 只有 Sharpe 口径才会 FAIL。这条断言把「用的是哪个口径」钉死。
    assert abs(g["net_FC"] - g["net_F"]) < cj._UTIL_TOL < abs(g["sharpe_delta"]), (
        f"net 口径差 {abs(g['net_FC'] - g['net_F'])} 与 Sharpe 口径差 {abs(g['sharpe_delta'])} "
        f"必须分居容差 {cj._UTIL_TOL} 两侧，否则本文件失去区分力")


@pytest.mark.parametrize("n", [200, 260, 400])
def test_gate2_sharpe_floor_is_not_hit(n):
    """`_sharpe` 在样本 <30 时返回 0.0 —— 样本量必须够，否则两侧同为 0 ⇒ 恒 PASS。

    这条是**前提校验**（`work-style-instrument-calibration-first`）：若某天有人把关 2 的
    输入裁到 <30 点，闸门会重新变成恒 PASS，而上面的测试**发现不了**（它用的是 200 点）。
    """
    net, w = _degrading_case()
    net = np.tile(net, 2)[:n]
    w = np.tile(w, 2)[:n]
    g = cj._gate2_aux(net, w, 20)
    assert not (g["sharpe_F"] == 0.0 and g["sharpe_FC"] == 0.0), (
        f"n={n} 时两侧 Sharpe 同为 0 ⇒ 闸门在样本不足时恒 PASS（需在关 2 内显式处理）")
