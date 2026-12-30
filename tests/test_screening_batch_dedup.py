# -*- coding: utf-8 -*-
"""`_screening` 的**批内去重**回归锁（账本 `#114`）。

## 缺陷（两个共用一行 `return True, ""`）

`_screening` 的组合分支原来只与 **`past`（历史库）** 比分量集合：
```
for p_ in past: ...          # ⚠ 只有历史
return True, ""
```
⇒ ⭐ **同一次运行里提两遍同一个组合（同分量、换权重），两边都过** —— **批内重复不被拦**。

## ⚠⚠ 而本条【另一半】做不了，本文件把它钉住

处方要求「组合也要过**相关级**闸门（`|r| >= NOVELTY_CORR_THRESHOLD`）」——
⚠ **但那需要两个【组合的取值序列】算相关系数**，而本仓**没有这个入口**：
`backtest_composite` 返回的是**整份回测 dict**（不是序列）· `factor_series` **只服务单因子**。
⇒ ⭐ 所以本条的处置是：**能做的一半（批内去重）做掉** ·
**不能做的一半改成出声**（`[combo_novelty_gate=skipped]`），⛔ **不假装它过了闸、也不静默跳过**
（本仓原则：**静默放行 = 无闸门**）。

⭐ 判据：本文件 `test_combo_gate_is_visible` 断言**那行输出确实打出来** ——
⚠ 因为「缺入口」这件事**必须看得见**，否则下一个人会以为相关级闸门在工作。
"""
from __future__ import annotations

import pandas as pd
import pytest

from src.agent.factor_researcher import _screening

COMBO = {"name": "combo_A", "components": [{"factor": "ret", "params": {}},
                                           {"factor": "gap", "params": {}}],
         "weights": [1, 1], "direction": "high", "horizon_days": 5}


def _combo(name, weights=(1, 1), components=None):
    h = dict(COMBO)
    h["name"] = name
    h["weights"] = list(weights)
    if components is not None:
        h["components"] = components
    return h


# ── ① ⭐ 判据：同批 + 同分量 + 换权重 ⇒ 必须被拦 ─────────────────────
def test_same_batch_same_components_is_rejected():
    h1 = _combo("combo_A", weights=(1, 1))
    h2 = _combo("combo_B", weights=(2, 1))          # ⭐ 同分量、换权重
    ok, why = _screening(None, h2, [], pd.DataFrame(), [], [h1])
    assert ok is False, "⛔ 批内重复没被拦（#114 未修）"
    assert "本批已产出" in why, "拦截理由没说明是【批内】：%r" % why


# ── ② 反向：⛔ 别把闸收太紧 —— 不同分量仍须放行 ──────────────────────
def test_different_components_still_pass():
    h1 = _combo("combo_A")
    other = _combo("combo_C", components=[{"factor": "pe_ttm", "params": {}}])
    ok, _ = _screening(None, other, [], pd.DataFrame(), [], [h1])
    assert ok is True, "⛔ 不同分量的组合被误拦"


# ── ③ ⚠ 与旧行为一致：⛔ 不传 batch ⇒ 不批内比（只为证明①确实新增了东西）──
def test_no_batch_keeps_old_behavior():
    h2 = _combo("combo_B", weights=(2, 1))
    ok, _ = _screening(None, h2, [], pd.DataFrame(), [], None)
    assert ok is True, "⚠ 不传 batch 时行为变了 —— 那①就不是「新增的一半」"


# ── ④ ⭐ 可见性：缺「组合序列」入口这件事【必须打出来】──────────────
class _FakeBT:
    """⚠ 只实现 `composite_series` —— 组合分支只需要它。"""
    def __init__(self, s):
        self._s = s

    def composite_series(self, comps, weights, nan_zero=False):
        return self._s


def test_combo_correlation_gate_NOW_WORKS():
    """⭐⭐ 2026-09-26 **另一半落地**：组合现在【也过】相关级闸门。

    ⚠ 本条原来叫 `test_combo_gate_is_visible`，断言的是「**相关级闸门未生效**」——
    ⭐ **那个断言的前提是错的**：我当时以为「本仓没有组合序列的入口」，
    而 `factor_library.compute_composite` **就是那个入口**（⚠ 我按【猜的名字】grep 才得零命中）。
    ⇒ 现在断言反过来：**闸生效**，且**双向**。
    """
    import numpy as np
    import pandas as pd
    idx = pd.RangeIndex(300)
    base = pd.Series(np.random.RandomState(0).randn(300), index=idx)
    h = dict(COMBO, components=[{"factor": "ret", "params": {}}], weights=[1])

    # ⭐ 与默认因子 'ret' 完全同向 ⇒ |r| = 1 ⇒ 必须被拦
    ok, why = _screening(_FakeBT(base), h, [], pd.DataFrame({"ret": base}), [], None)
    assert ok is False, "⛔ 组合与默认因子同向却没被相关级闸门拦住（#114 另一半未修）"
    assert "高度相关" in why, "拦截理由没提相关性：%r" % why

    # ✅ 反向：与默认因子无关 ⇒ 必须放行（⛔ 别把闸收太紧）
    other = pd.Series(np.random.RandomState(9).randn(300), index=idx)
    ok2, _ = _screening(_FakeBT(base), h, [], pd.DataFrame({"ret": other}), [], None)
    assert ok2 is True, "⛔ 无关的组合被误拦"


def test_uncomputable_combo_series_still_speaks_up(capsys):
    """⚠ 算不出组合序列时【仍须出声】 —— ⛔ 静默放行 = 无闸门。

    ⚠ 传 `bt=None`（没有 `composite_series`）⇒ 走异常分支。
    """
    _screening(None, _combo("combo_X"), [], pd.DataFrame(), [], None)
    out = capsys.readouterr().out
    assert "combo_novelty_gate=skipped" in out, (
        "⛔ 组合序列算不出却【没有出声】⇒ 静默放行")
