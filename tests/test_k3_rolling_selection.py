# -*- coding: utf-8 -*-
"""`K3` 的「滚动择优」层：**它产出的 `h` 必须过本仓自己的校验器**（⚠ 双向）。

## 出处（⛔ 不是我发明的形状）
账本 `K3`：「**「滚动优选 + 众数投票」在横截面上是否有增量 —— 候选，先检验**」
来源 `docs/knowledge-sellside-quant-20260920.md` 的 `### 1.3`（`:46-58`）✓

## 本测试守什么
⭐ 判据 = **它产出的 `h` 过 `factor_researcher.validate()`**（⚠ 谁定契约谁校验，⛔ 不维护第二份理解）
⚠ 而**双向**（准则 05/10）：
  · ✅ 好样本必须过 ⇒ 契约对上了
  · ⛔ 坏样本必须被拒 ⇒ 「过了」才有意义
  ⭐ **且必须【红在对的理由】上** —— ⚠ 我第一版没做这条：四个坏样本**全被 `semantic` 那一关拒掉**，
      ⇒ **它们根本没走到组合校验** ⇒ ⭐「被拒了」什么也证明不了 ✓

## ⚠⚠ 一个我（2026-09-28）踩过的真坑（写在这里防复发）
⭐ **权重属于【每个分量内部】**（`comp["weight"]`），⛔ **不是顶层 `h["weights"]`** ——
  `_validate_composite` 会 `comp.get("weight", 1)` **覆盖**顶层那个字段。
  ⚠ 我第一版写在顶层 ⇒ ⭐ **3 个 `-1` 被静默吞成 `+1`**（实测：`[1×10,-1,-1,-1]` → `[1×13]`）。
  ⭐ 而它**自己的注释**早写了（`factor_researcher.py:212`：「weight 写在每个 component 内」）。
"""
from __future__ import annotations

import math

import pandas as pd
import pytest

from src.agent import factor_library as fl
from src.agent.rolling_selection import select_top_n, selfcheck, trailing_ic

NAMES = list(fl.FACTORS)
# ⚠ 判据要能回答「这个检查在什么输入下会为假」⇒ 下界：因子集不得少于 10（⛔ 防解析塌了还全绿）
MIN_FACTORS = 10

# ⭐ 显式配对（⛔ 不用子串查表 —— ⚠ 我上一版 `next(k for k in WANT if k in label)`
#    在「未知因子（应报未知分量）」上先命中了 `分量` ⇒ 误报「红错地方」）
CASES = [("不在 {-1,0,1}", "权重含 0.5",
          {"components": [{"factor": NAMES[0], "params": {}, "weight": 1},
                          {"factor": NAMES[1], "params": {}, "weight": 0.5}]}),
         ("至少 2 个分量", "只 1 个分量",
          {"components": [{"factor": NAMES[0], "params": {}, "weight": 1}]}),
         ("未知分量因子", "未知因子",
          {"components": [{"factor": "__NOPE__", "params": {}, "weight": 1},
                          {"factor": NAMES[1], "params": {}, "weight": -1}]}),
         ("退化为单因子", "只 1 个非零权重",
          {"components": [{"factor": NAMES[0], "params": {}, "weight": 0},
                          {"factor": NAMES[1], "params": {}, "weight": 1}]}),
         ("禁 horizon<", "horizon_days 太小", {"horizon_days": 1}),
         ("超出 [0.01,0.5]", "selection 太大", {"selection": 0.9}),
         ("应 high/low", "direction 非法", {"direction": "up"}),
         ("缺 semantic 五字段", "去掉 semantic", {"semantic": None})]


def _good_h():
    ics = {n: (0.05 if i % 2 == 0 else -0.03) for i, n in enumerate(NAMES[:20])}
    return select_top_n(ics, n=13)


def test_factor_universe_is_not_empty():
    """⚠ 下界：因子集塌了 ⇒ 下面所有断言都没意义（准则：数出来的闸必须断下界）。"""
    assert len(NAMES) >= MIN_FACTORS, "FACTORS 只解析出 %d 个 ⇒ 塌了" % len(NAMES)


def test_good_sample_passes_the_repo_validator():
    """✅ 正向：产出的 `h` 必须过 `validate()`（⚠ 谁定契约谁校验）。"""
    h = _good_h()
    ok, msg = selfcheck(h)
    assert ok, f"⛔ 产出的 h 没过本仓校验 ⇒ 契约没对上：{msg}"


def test_weights_are_only_pm1_and_keep_their_signs():
    """⭐⭐ 符号必须**保住**（⚠ 这正是我踩过的坑：顶层字段会被覆盖）。"""
    h = _good_h()
    ws = list(h["weights"])
    assert set(ws) <= {-1, 1}, f"⛔ 出现契约外的权重：{sorted(set(ws))}"
    assert ws.count(-1) == 3, (
        f"⛔ 负 IC 的因子应被投成 -1（期望 3 个）⇒ 实得 {ws.count(-1)} 个。"
        "⚠ 最可能的原因：权重写在了顶层 `h['weights']` 而不是 `comp['weight']`")


def test_validator_does_not_mutate_the_weights():
    """⭐ 反向：`validate()` 跑一遍后权重**不许变**（⚠ 它以前把 3 个 -1 吞成 +1）。"""
    h = _good_h()
    before = list(h["weights"])
    selfcheck(h)
    assert list(h["weights"]) == before, (
        f"⛔ validate 改动了权重：{before} → {list(h['weights'])}")


def test_bad_samples_are_rejected_for_the_right_reason():
    """⛔ 喂靶（准则 10）：坏样本必须被拒，**且红在对的理由上**。"""
    base = _good_h()
    for want, label, patch in CASES:
        bad = {**base, **patch}
        if patch.get("semantic", "x") is None:
            bad.pop("semantic", None)
        ok, msg = selfcheck(bad)
        assert not ok, f"⛔ 「{label}」竟然过了校验"
        assert want in msg, (
            f"⛔ 「{label}」红在【错的地方】：期望理由含「{want}」，实得「{msg}」\n"
            "    ⚠ 典型错法：被 semantic 那一关先拒掉 ⇒ 根本没走到组合校验 ⇒ "
            "「被拒了」什么也证明不了")


def test_nan_ic_is_not_coerced_to_zero():
    """⚠ nan 不许被当 0 硬凑（那会造出一个假的合法组合）。"""
    h = select_top_n({n: float("nan") for n in NAMES[:5]}, n=13)
    assert len(h.get("components") or []) == 0, "⛔ nan 被当 0 硬凑了"


def test_trailing_ic_boundaries():
    a = pd.Series([1.0, 2, 3, 4, 5])
    b = pd.Series([2.0, 4, 6, 8, 10])
    assert abs(trailing_ic(a, b) - 1.0) < 1e-9
    assert math.isnan(trailing_ic(a[:2], b[:2])), "少于 3 点应返回 nan"
    assert math.isnan(trailing_ic(a, pd.Series([1.0, 1, 1, 1, 1]))), "零方差应返回 nan"
