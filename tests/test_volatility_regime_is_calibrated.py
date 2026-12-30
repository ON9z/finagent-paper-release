# -*- coding: utf-8 -*-
"""`volatility_regime` 的分档阈值**已按实测分布校准**（账本 `A101` / `#70` 的续项）。

## 缺陷（⚠ 两段，⚠ 第二段是第一段的镜像）

1. **旧**：算的是「跨标的混合序列」的波动率 ⇒ 值虚高（实测 `17.34`）⇒ **恒判 `high`**。
2. ⭐ **修好 1 之后**：改算**截面中位数**（实测中位 **0.0363**），⚠ **而阈值仍是旧的 `0.15/0.25`**
   ⇒ `< 0.15` 把**几乎所有日子**判成 `low` ⇒ ⛔ **仍然是一个常数**（只是从「恒 high」翻成「恒 low」）。
   ⚠ 代码里的注释当时就写着这件事、并明确「⛔ 我没有擅自改阈值（那是校准决策）」。

## ⭐ 校准依据（实测，⛔ 非推断）

**中位 0.0363 · p10 0.0185 · p90 0.0722** ⇒ ⭐ 取 **p10 / p90** 作两刀 ⇒ 三档各占 ≈ **10% / 80% / 10%**。

## ⚠ 版本断点（照咨询里那条「历史不可比 ⇒ 先标断点/版本化，⛔ 禁止混用」）

`volatility_regime` 会进 scenario key ⇒ ⭐ **本版前后算出的分桶不可直接相比** ⇒ 比较必须带 `REGIME_CALIB_VER`。
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "agent" / "review_system.py"

_MEDIAN, _P10, _P90 = 0.0363, 0.0185, 0.0722


def _m():
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import importlib
    return importlib.import_module("src.agent.review_system")


def test_three_regimes_are_all_reachable():
    """⭐ 核心：**三档都要能被取到** —— ⛔ 「恒 high」和「恒 low」是同一个病的两面。"""
    m = _m()
    vals = [0.005, _P10 / 2, _MEDIAN, _P90 * 2, 0.5]
    got = {m._vol_regime(v) for v in vals}
    assert got == {"low", "medium", "high"}, "⛔ 分档不是三态可达: %s" % got


def test_the_measured_median_lands_in_medium():
    """⭐ 实测中位必须落在**中间档**（⛔ 若落在端点 ⇒ 那一档就是常数）。"""
    m = _m()
    assert m._vol_regime(_MEDIAN) == "medium"


def test_p10_and_p90_are_the_two_cuts():
    """⭐ 阈值必须**贴着实测的 p10/p90**（⚠ 而不是取整过的 0.15/0.25）。"""
    m = _m()
    assert abs(m._VOL_LOW - _P10) < 1e-9 or abs(m._VOL_LOW - 0.018) < 1e-9, \
        "⛔ 低档阈值不在实测 p10 附近: %r" % m._VOL_LOW
    assert abs(m._VOL_HIGH - _P90) < 1e-9 or abs(m._VOL_HIGH - 0.072) < 1e-9, \
        "⛔ 高档阈值不在实测 p90 附近: %r" % m._VOL_HIGH
    assert m._VOL_LOW < m._VOL_HIGH


def test_old_thresholds_would_have_been_a_constant():
    """⭐ **自证（⛔ 不是"我说它会红"）**：拿**旧阈值 0.15** 喂同一批值 ⇒ 必须**取不到 low 以外**。

    ⚠ 这正是「修 1 之后仍然是一个常数」那个镜头的复现。
    """
    vals = [_P10 / 2, _MEDIAN, _P90, 0.1]          # ⚠ 全是修好分组之后**真实会出现**的量级
    old = ["low" if v < 0.15 else ("medium" if v < 0.25 else "high") for v in vals]
    assert set(old) == {"low"}, "⚠ 旧阈值居然能分出多档 ⇒ 本自证的前提不成立，请复核: %s" % old

    m = _m()
    new = [m._vol_regime(v) for v in vals]
    assert len(set(new)) > 1, "⛔ 新阈值也是常数"


def test_none_does_not_claim_an_endpoint_regime():
    """⚠ 取不到值 ⇒ 给**中间档**（⛔ 不给端点档 —— 那会假装有信息）。"""
    m = _m()
    assert m._vol_regime(None) == "medium"


def test_version_break_is_declared():
    """⚠ 跨期比较必须能带上版本（照「历史不可比 ⇒ 先标断点」）。"""
    m = _m()
    assert getattr(m, "REGIME_CALIB_VER", ""), "⛔ 没有版本号 ⇒ 历史分桶会被静默混用"
    src = SRC.read_text(encoding="utf-8")
    assert "scenario key" in src and "REGIME_CALIB_VER" in src, \
        "⚠ 版本断点必须写在【用到它的地方】附近（⛔ 只定义不用 = 仪式）"
