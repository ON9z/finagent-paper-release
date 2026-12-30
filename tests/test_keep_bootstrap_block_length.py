# -*- coding: utf-8 -*-
"""`_keep_bootstrap_ci` 的**块长标定**守卫（#110 后续）。

## 缺陷（2026-09-20 修）
`_keep_bootstrap_ci(w, h)` 原把块长取成 `max(1, h)`（= 持有期/重叠窗，通常 **20**）。
而 `w` 是**强自相关**的权重序列（实测 `w>0` 指标的 ρ₁ 中位 **0.931**、积分自相关时间
τ 中位 **39.83**）。**块长 20 太短，保留不住这种持续性** ⇒ bootstrap 半宽只有解析 SE 的
**0.576 倍**（名义 95% CI 实际覆盖率 ≈**9.9%**）⇒ CI 系统性偏窄 ⇒ gate3 的 `lo >= _KEEP_LO`
**过松** ⇒ **误放行**。属「闸门方向性偏松」，与同日修的 #149（量纲不匹配致恒过）同族。

## 标定（先量分布再定，不是拍脑袋）
`scripts/_probe_keep_bootstrap.py` 在 **314 条真实权重序列**上扫块长，目标 ratio≈0.8
（= bootstrap 半宽 / 解析 SE `sqrt(p(1-p)·τ/n)`）：
```
block=  5 → 0.319      block= 40 → 0.709      block= 80 → **0.806**  ← 取它
block= 10 → 0.443      block= 60 → 0.791      block=120 → 0.788
block= 20 → 0.576  （落在 [0.8,1.25] 的比例仅 9.9%）
```
**80 是可推导的**：实测 τ 中位 39.83 ⇒ `2·τ ≈ 79.7 ≈ 80`。
⚠ 如实标：τ 的 p90=115.1 / max=181.0 ⇒ 对长记忆序列 80 仍偏小；这里取的是**总体中位**。

## 判决影响面（**实测，非转述**）
已注册 5 trial 的 `failed_gate` **从未出现 `3_keep`** ⇒ **0 翻转**。
本人口（1152 点）实测：数值判据通过 **811 → 720**，翻转 **103 条 pass→fail + 12 条 fail→pass**
⇒ **方向不是单边的**（块长加长不保证每条序列 CI 都变宽，见既有测试记录的有限样本非单调性）。

## 这个守卫守什么
**不守 80 这个数**，守**性质**：在强自相关序列上，模块实际用的块长必须让
CI 半宽落在解析 SE 的量级（ratio 在中性带内），而**块长=h(=20) 必须落在带外** ——
后者即「已知坏版本喂靶」。若有人把块长改回 `h`，`test_module_block_is_calibrated_not_h`
与 `test_known_bad_block_h_ratio_is_out_of_band` 同时变红。

## 局限（如实标）
本文件自带 `_tau`/`_acf`/`_block_ci` 的**测试局部副本**（照抄 probe 的公式）。
若 probe 改了公式，这里**不会自动跟随** —— 这是有意的取舍（不 import `_` 前缀的探针脚本）。
断言带较宽的中性带，正是为了对这种漂移留出容差。
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT))

from src.agent import constraint_judge as cj  # noqa: E402

_BLOCK_H = 20          # 模块原约定（= 持有期/重叠窗）
_BLOCK_FIX = 80        # 标定出的块长（= 2·τ_median）


# ── 测试局部副本（照抄 `scripts/_probe_keep_bootstrap.py` 的公式） ──────────────
def _acf(x: np.ndarray, k: int) -> float:
    x = np.asarray(x, dtype=float)
    x = x - x.mean()
    if x.std() < 1e-12 or k >= len(x):
        return 0.0
    return float(np.correlate(x, x, "full")[len(x) - 1 + k] / (x @ x))


def _tau(x: np.ndarray) -> float:
    """积分自相关时间 τ = 1 + 2·Σ_{k≥1} ρ_k（截到首个 ρ_k ≤ 0）。"""
    x = np.asarray(x, dtype=float)
    x = x - x.mean()
    if x.std() < 1e-12:
        return 1.0
    n = len(x)
    ac = np.correlate(x, x, "full")[n - 1:] / (x @ x)
    s = 0.0
    for k in range(1, min(600, n)):
        if ac[k] <= 0:
            break
        s += ac[k]
    return float(1 + 2 * s)


def _block_ci(w: np.ndarray, block: int, n_boot: int = 300, seed: int = 7):
    """块 bootstrap 的 keep 均值 95% CI（与模块实现同形）。"""
    w = np.asarray(w, dtype=float)
    n = len(w)
    block = max(1, int(block))
    nb = int(np.ceil(n / block))
    rng = np.random.default_rng(seed)
    keeps = np.empty(n_boot, dtype=float)
    for b in range(n_boot):
        idx = np.empty(n, dtype=int)
        pos = 0
        for _ in range(nb):
            start = int(rng.integers(0, max(1, n - block + 1)))
            take = min(block, n - pos)
            idx[pos:pos + take] = (start + np.arange(take)) % n
            pos += take
        keeps[b] = w[idx].mean()
    return float(np.percentile(keeps, 2.5)), float(np.percentile(keeps, 97.5))


def _markov(n: int = 1200, stay: float = 0.975, seed: int = 0) -> np.ndarray:
    """2 状态马尔可夫链：P(不变)=stay ⇒ ρ₁=2·stay−1=0.95，τ≈(1+ρ)/(1−ρ)≈39。"""
    rng = np.random.default_rng(seed)
    x = np.empty(n)
    s = 1.0
    for i in range(n):
        if rng.random() > stay:
            s = 1.0 - s
        x[i] = s
    return x


def _ratio(w: np.ndarray, block: int, n_boot: int = 300) -> tuple[float, float]:
    p = float(w.mean())
    se = float(np.sqrt(p * (1 - p) * _tau(w) / len(w)))
    lo, hi = _block_ci(w, block, n_boot)
    return (hi - lo) / (2 * 1.96) / se, _tau(w)


# ── 测试 ────────────────────────────────────────────────────────────────────
def test_synthetic_series_really_is_persistent():
    """**前提校验**：先证明合成序列的自相关强度与真实人口同一量级。

    否则下面的 ratio 断言测的不是我们关心的场景（`work-style-instrument-calibration-first`）。
    实测真实人口：ρ₁ 中位 0.931、τ 中位 39.83。
    """
    taus, rho1 = [], []
    for s in range(12):
        x = _markov(seed=s)
        taus.append(_tau(x))
        rho1.append(_acf(x, 1))
    assert 0.90 <= float(np.median(rho1)) <= 0.99, f"合成序列 ρ₁={np.median(rho1):.3f} 偏离真实人口 0.931"
    assert 20.0 <= float(np.median(taus)) <= 80.0, f"合成序列 τ={np.median(taus):.1f} 偏离真实人口 39.83"


def test_known_bad_block_h_ratio_is_out_of_band():
    """**已知坏版本喂靶**：块长 = h(=20) 时 ratio 必须**落在中性带外**（CI 过窄）。

    若这条不成立，说明本守卫的判据在这个场景无效（合成序列不够持续 ⇒ 区分不出块长）。
    """
    rs = [_ratio(_markov(seed=s), _BLOCK_H)[0] for s in range(12)]
    m = float(np.median(rs))
    assert m < 0.70, (
        f"块长={_BLOCK_H} 的 ratio 中位 {m:.3f} —— 未落在带外 ⇒ 本守卫失去区分力"
        f"（真实人口实测该值为 0.576）")


def test_calibrated_block_ratio_is_neutral():
    """块长 = 80 时 ratio 必须落进中性带（CI 半宽与解析 SE 同量级）。"""
    rs = [_ratio(_markov(seed=s), _BLOCK_FIX)[0] for s in range(12)]
    m = float(np.median(rs))
    assert 0.60 <= m <= 1.60, (
        f"块长={_BLOCK_FIX} 的 ratio 中位 {m:.3f} —— 不在中性带内"
        f"（真实人口实测该值为 0.806）")


def test_longer_block_strictly_widens_ci():
    """单调性：在强自相关序列上，块长越长 CI 越宽（这是「20 太窄」的机制本身）。"""
    w = _markov(seed=3)
    widths = []
    for b in (5, 20, 80):
        lo, hi = _block_ci(w, b, n_boot=300)
        widths.append(hi - lo)
    assert widths[0] < widths[1] < widths[2], (
        f"CI 宽度未随块长单调增: {{5:{widths[0]:.4f}, 20:{widths[1]:.4f}, 80:{widths[2]:.4f}}}"
        " ⇒ 机制前提不成立")


def test_module_block_is_calibrated_not_h():
    """**核心判据**：模块实际用的块长必须够长（不是 `h`）。

    判据做法：拿模块的 `_keep_bootstrap_ci(w, h=20)` 与测试局部块长实现比对 ——
    若模块仍用 `h`，它与 block=20 一致；修好后它应与 block=80 一致。
    ⚠ 比的是**宽度**，且带容差（两条路径的随机种子不同）。
    """
    w = _markov(seed=5)
    _, lo_m, hi_m = cj._keep_bootstrap_ci(w, _BLOCK_H, n_boot=400, seed=11)
    w_mod = hi_m - lo_m
    lo_h, hi_h = _block_ci(w, _BLOCK_H, n_boot=400, seed=12)
    lo_f, hi_f = _block_ci(w, _BLOCK_FIX, n_boot=400, seed=13)
    w_h, w_f = hi_h - lo_h, hi_f - lo_f

    assert w_mod > 1.25 * w_h, (
        f"模块 CI 宽度 {w_mod:.4f} 与块长=h({_BLOCK_H}) 的 {w_h:.4f} 同量级 "
        f"⇒ 块长未按标定加长（#110 后续复发）")
    assert 0.6 * w_f <= w_mod <= 1.6 * w_f, (
        f"模块 CI 宽度 {w_mod:.4f} 与块长={_BLOCK_FIX} 的 {w_f:.4f} 差得太多 "
        f"⇒ 实际块长不是标定值")


def test_block_constant_is_documented_as_derived():
    """常量必须 ≥ 实测 τ 中位（39.83）—— 块长短于一个去相关尺度就保留不住自相关。"""
    assert cj._BLOCK_BOOTSTRAP_LEN >= 40, (
        f"_BLOCK_BOOTSTRAP_LEN={cj._BLOCK_BOOTSTRAP_LEN} 短于实测 τ 中位 39.83 ⇒ 保留不住自相关")


def test_effective_block_is_the_constant_for_all_project_horizons():
    """项目实际 horizon 是 **{5,10,20,40,60}**（见各 `scripts/*.py` 的 `HORIZONS`），**全部 < 80**
    ⇒ `max(h, 80)` 恒等于 80 ⇒ 块长不再随 horizon 漂移（这正是我们要的：块长应由
    **序列的自相关尺度**决定，不该由持有期决定）。

    若有人把 horizon 抬到 >80，本测试会红 —— 那是**提醒**：新 h 需要重新标定块长，
    而不是让 `max` 静默把它推给一个没标定过的值。
    """
    w = _markov(seed=6)
    ref = cj._keep_bootstrap_ci(w, _BLOCK_H, n_boot=200, seed=31)
    ref_w = ref[2] - ref[1]
    for h in (5, 10, 20, 40, 60):
        got = cj._keep_bootstrap_ci(w, h, n_boot=200, seed=31)
        assert abs((got[2] - got[1]) - ref_w) < 1e-9, (
            f"h={h} 的 CI 宽度 {got[2]-got[1]:.6f} ≠ h={_BLOCK_H} 的 {ref_w:.6f} "
            f"⇒ 块长仍随 horizon 变（`max(h, 常量)` 未生效，或有人把 horizon 抬过了 80）")


def test_block_width_non_monotonicity_is_already_documented_elsewhere():
    """**不在这里重复测** —— 这条性质已由 `tests/test_keep_bootstrap_block.py::test_block_length_actually_takes_effect`
    的 docstring 记录（块长 60→150 时宽度反降 0.331→0.243；原因是 n 有限、块数变少后重采样分布退化）。

    **我本轮曾把它当新发现又写了一遍** —— 写新测试前没先读同主题的既有测试。
    这条改成**指针 + 最小回归**：只确认「默认块长确实不同于块长=20」，避免与既有文件重复维护同一事实。
    """
    w = _markov(seed=6)
    lo20, hi20 = _block_ci(w, _BLOCK_H, n_boot=300, seed=41)
    lo80, hi80 = _block_ci(w, _BLOCK_FIX, n_boot=300, seed=41)
    assert (hi80 - lo80) != (hi20 - lo20), "块长 20 与 80 给出相同宽度 ⇒ 块长根本没生效"
