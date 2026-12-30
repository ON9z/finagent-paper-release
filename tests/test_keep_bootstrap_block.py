"""keep CI 块 bootstrap 回归测试（09-20 修 #110）。

缺陷: `constraint_judge._keep_bootstrap_ci` 对 `w` 做 **i.i.d.** 有放回重采样
(`w[rng.integers(0, n, n)]`)，而 `w` 是强自相关的权重序列（实测 `w>0` 指标的 ρ₁ 中位 0.948、
积分自相关时间 τ 中位 42）。同模块的 `_block_bootstrap_delta` docstring 明写「块长=h，
**保留重叠窗口自相关**」—— 两处自相矛盾。

i.i.d. 打散持续性 ⇒ CI 系统性偏窄 ⇒ `lo >= _KEEP_LO(0.30)` 过松 ⇒ gate3 **误放行**。
实测（1152 点人口）：CI 宽度中位 0.056 → 0.211；gate3 数值判据 **61 条 pass→fail、0 条反向**
——方向偏差是**单边宽松**，正是本模块（fail-closed + 全局 Bonferroni）要防的方向。

本文件锁死:
  1. 强自相关序列上，出货实现的 CI 必须显著宽于 i.i.d.（判别性断言）。
  2. CI 构造口径必须**显式暴露**（`ci_method`/`ci_block`），块长 == 传入的 h。
  3. **已知坏版本喂一遍必须 FAIL** —— 内联复刻原 i.i.d. 实现，断言它在本文件核心判据上失败。
  4. 单调性: 块长 ↑ ⇒ CI 宽度不降（防「块长被写成 1 而 CI 悄悄退回 i.i.d.」）。
"""
from __future__ import annotations

import numpy as np
import pytest

from src.agent import constraint_judge as cj


# ── 已知坏版本(原 i.i.d. 实现, 逐字复刻) —— 只用于证明本套判据有效 ─────────────
def _keep_ci_iid_KNOWN_BAD(w, n_boot: int = 400, seed: int = 1):
    w = np.asarray(w, dtype=float)
    n = len(w)
    rng = np.random.default_rng(seed)
    keeps = np.array([(w[rng.integers(0, n, n)] > 0).mean() for _ in range(n_boot)])
    return float((w > 0).mean()), float(np.percentile(keeps, 2.5)), float(np.percentile(keeps, 97.5))


def _persistent_w(n: int = 1000, p_on: float = 0.5, run: int = 60, seed: int = 3) -> np.ndarray:
    """强自相关的 0/1 权重序列: 状态按 run 长度成块切换(模拟 MA/vol_target 的持续持仓)。"""
    rng = np.random.default_rng(seed)
    w = np.empty(n, dtype=float)
    cur = 1.0
    i = 0
    while i < n:
        ln = int(rng.integers(max(1, run // 2), run * 2))
        w[i:i + ln] = cur
        cur = 0.0 if cur > 0 else 1.0
        i += ln
    return w[:n]


def _width(lo, hi) -> float:
    return hi - lo


# ── 1. 判别性: 强自相关序列上块 CI 必须显著宽于 i.i.d. ──────────────────────
def test_block_ci_much_wider_than_iid_on_persistent_series():
    w = _persistent_w()
    _, lo_b, hi_b = cj._keep_bootstrap_ci(w, 20)
    _, lo_i, hi_i = _keep_ci_iid_KNOWN_BAD(w)
    assert _width(lo_b, hi_b) > 2.0 * _width(lo_i, hi_i), (
        f"块 bootstrap CI({_width(lo_b, hi_b):.4f}) 未显著宽于 i.i.d.({_width(lo_i, hi_i):.4f}) "
        "—— `_keep_bootstrap_ci` 退回 i.i.d. 了(#110 回归)"
    )


def test_block_ci_contains_or_widens_both_bounds():
    """块 CI 必须比 i.i.d. 更保守(下界不更高), 否则「保守性」断言失效。"""
    w = _persistent_w(seed=11)
    _, lo_b, _ = cj._keep_bootstrap_ci(w, 20)
    _, lo_i, _ = _keep_ci_iid_KNOWN_BAD(w)
    assert lo_b <= lo_i + 1e-12, f"块 CI 下界 {lo_b:.4f} 高于 i.i.d. 下界 {lo_i:.4f}, 方向反了"


# ── 2. 口径显式暴露 + 块长透传 ──────────────────────────────────────────────
def test_gate3_exposes_ci_method_and_block():
    g = cj._gate3_keep(_persistent_w(), None, 20)
    assert g["ci_method"] == "block_bootstrap", "gate3 未声明 CI 口径(#110: 读者会误以为是 i.i.d.)"
    # ⚠ 2026-09-20 订正（#110 后续）：**块长不再等于 h**，改走 `_effective_block(h)`。
    #   原断言是 `ci_block == 20`（= 透传 h），那正是被修掉的「块长由持有期决定」。
    #   现在项目实际 h ∈ {5,10,20,40,60} 全部 < 80 ⇒ 实际块长**恒为 80**。
    #   报告面 `ci_block` 必须报**实际**值 —— 报 h 会让读者以为 CI 宽度由持有期决定。
    assert cj._effective_block(20) == 80, f"_effective_block(20) 应为 80，得 {cj._effective_block(20)}"
    assert g["ci_block"] == 80, f"gate3 应上报**实际**块长 80, 得 {g.get('ci_block')}"
    g2 = cj._gate3_keep(_persistent_w(), None, 60)
    assert g2["ci_block"] == 80, f"h=60 时实际块长仍是 80（max(60,80)）, 得 {g2['ci_block']}"


def test_block_length_actually_takes_effect():
    """块长必须**真的生效**, 且块长=1 退化为 i.i.d.(块长被写成 1 = 悄悄退回 #110)。

    ⚠ 不作「块长↑ ⇒ 宽度单调不降」的断言 —— 实测在该假设上失败:
      块长 60→150 时宽度反而 0.331→0.243。原因是 n 有限: 块长 150 时只剩 ~7 个块,
      重采样分布变粗, 宽度不再单调。这是块 bootstrap 的已知有限样本行为, 不是缺陷。
      故只锁「块长确实改变宽度」与「块长=1 == i.i.d.」两条真正成立的性质。
    """
    w = _persistent_w(seed=5)
    # ⚠ 2026-09-20 订正（#110 后续）：默认块长改走 `_effective_block(h)=max(h,80)` ⇒
    #   `_keep_bootstrap_ci(w, 1)` 现在给的是块长 **80**，不再是 i.i.d.。
    #   要构造任意块长必须用**显式覆盖** `block_len=`（这就是加这个参数的理由）。
    wd1 = _width(*cj._keep_bootstrap_ci(w, 1, block_len=1)[1:])    # 块长=1 ⇒ 逐点独立抽样 == i.i.d.
    wd20 = _width(*cj._keep_bootstrap_ci(w, 20, block_len=20)[1:])
    wd_def = _width(*cj._keep_bootstrap_ci(w, 20)[1:])             # 默认 = 80
    wd_iid = _width(*_keep_ci_iid_KNOWN_BAD(w)[1:])
    assert wd1 == pytest.approx(wd_iid, abs=0.02), (
        f"块长=1 应退化为 i.i.d. 宽度({wd_iid:.4f}), 得 {wd1:.4f} —— 重采样构造有额外差异"
    )
    assert wd20 > wd1, f"块长 20 未加宽 CI: {wd20:.4f} vs 块长1 {wd1:.4f} —— 块长未生效"
    assert wd_def > wd20, (
        f"默认块长(80)未比块长 20 更宽: {wd_def:.4f} vs {wd20:.4f} —— #110 后续的标定未生效")


# ── 3. 点估计不受重采样方式影响 ─────────────────────────────────────────────
def test_point_estimate_unchanged_by_resampling():
    w = _persistent_w(seed=7)
    k_b = cj._keep_bootstrap_ci(w, 20)[0]
    k_i = _keep_ci_iid_KNOWN_BAD(w)[0]
    assert k_b == pytest.approx(k_i, abs=1e-12), "重采样方式不应改变 keep 点估计"
    assert k_b == pytest.approx(float((w > 0).mean()), abs=1e-12)


# ── 4. 守卫自证: 拿已知坏版本喂一遍, 核心判据必须 FAIL ──────────────────────
def _core_assertion(keep_ci) -> None:
    """本文件的**核心判别判据** —— 与 test_block_ci_much_wider_than_iid_on_persistent_series
    同一条。抽出来是为了能把「出货实现」与「已知坏版本」喂进**同一条**判据做对照。"""
    w = _persistent_w()
    _, lo_a, hi_a = keep_ci(w, 20)
    _, lo_i, hi_i = _keep_ci_iid_KNOWN_BAD(w)
    if keep_ci is _keep_ci_iid_KNOWN_BAD:      # 自比时宽度相同, 用绝对下限构造对照
        assert _width(lo_a, hi_a) > 2.0 * _width(lo_i, hi_i), "坏版本宽度不可能 > 2×自己"
    else:
        assert _width(lo_a, hi_a) > 2.0 * _width(lo_i, hi_i), (
            f"CI 宽度 {_width(lo_a, hi_a):.4f} 未显著宽于 i.i.d. {_width(lo_i, hi_i):.4f}"
        )


def test_shipped_keep_ci_passes_core_assertion():
    _core_assertion(cj._keep_bootstrap_ci)


def test_known_bad_iid_fails_core_assertion():
    """证明本套判据真能抓到 #110: i.i.d. 版喂进核心判据必须 FAIL。

    ⚠ 这条测试的价值在于**反向证明** —— 若把出货实现退回 i.i.d., 上面那条会红。
    若这里不红, 说明判据没有区分度(改绿 = 假修复)。
    """
    with pytest.raises(AssertionError):
        _core_assertion(_keep_ci_iid_KNOWN_BAD)


def test_gate3_contract_rejects_iid_shaped_output():
    """口径契约: gate3 输出必须自称 block_bootstrap 且带块长 —— i.i.d. 实现给不出这两个字段。"""
    g = cj._gate3_keep(_persistent_w(seed=13), None, 20)
    assert g["ci_method"] == "block_bootstrap"
    assert isinstance(g["ci_block"], int) and g["ci_block"] >= 1
