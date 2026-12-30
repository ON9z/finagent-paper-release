"""BH step-up 回归测试（09-20 修 #108）。

缺陷: `backtest_overfit.bh_adjust` 在第一次未通过阈值处 `break` —— 那是 **step-down**，
不是 Benjamini-Hochberg step-up。BH 的阈值 `alpha*i/n` 随 rank **递增**，故「rank i 不通过」
**不能**推出「rank j>i 也不通过」。

判别性反例（n=2, p=[0.03, 0.04]）:
    阈值 = [0.025, 0.05]；正确 BH 最大通过 rank = 2（0.04 ≤ 0.05）⇒ 拒绝 2 个
    break 版在 rank1 停下 ⇒ 拒绝 **0** 个
方向为**保守**（漏拒），但使报告自称的 FDR 水平失真、功效被无谓损耗。

本文件同时锁死:
  1. 判别性反例必须被拒绝（step-up 语义）。
  2. **已知坏版本喂一遍必须 FAIL** —— `test_known_bad_stepdown_fails_this_suite`
     内联复刻原 `break` 实现，断言它在本文件的核心断言上失败（证明这套判据真的能抓到该缺陷，
     而不是「改了就算修了」）。
  3. property: 拒绝集恒为**前缀**（按 p 升序），且拒绝数 ≥ break 版（单调不劣）。
"""
from __future__ import annotations

import numpy as np
import pytest

from src.agent.backtest_overfit import bh_adjust


# ── 已知坏版本(原实现, 逐字复刻) —— 只用于证明本套判据有效 ─────────────────────
def _bh_stepdown_KNOWN_BAD(pvalues, alpha: float = 0.05) -> list[bool]:
    n = len(pvalues)
    if n == 0:
        return []
    idx = sorted(range(n), key=lambda i: (pvalues[i] is None, pvalues[i]))
    significant = [False] * n
    max_rank = 0
    for rank, i in enumerate(idx, start=1):
        p = pvalues[i]
        if p is None:
            continue
        if p <= alpha * rank / n:
            max_rank = rank
        else:
            break                      # ← 缺陷本体
    for rank, i in enumerate(idx, start=1):
        if rank <= max_rank and pvalues[i] is not None:
            significant[i] = True
    return significant


def _ref_bh(pvalues, alpha: float = 0.05) -> list[bool]:
    """独立参考实现(不共享被测代码路径): 定义式 step-up。"""
    n = len(pvalues)
    if n == 0:
        return []
    order = sorted(range(n), key=lambda i: (pvalues[i] is None, pvalues[i]))
    live = [i for i in order if pvalues[i] is not None]
    kstar = 0
    for rank, i in enumerate(live, start=1):
        if pvalues[i] <= alpha * rank / n:
            kstar = rank
    out = [False] * n
    for rank, i in enumerate(live, start=1):
        if rank <= kstar:
            out[i] = True
    return out


# ── 1. 判别性反例 ────────────────────────────────────────────────────────────
def test_discriminating_case_rejects_both():
    """n=2, p=[0.03,0.04]: 正确 BH 拒绝 2 个; break 版拒绝 0 个(#108 本体)。"""
    ps = [0.03, 0.04]
    got = bh_adjust(ps)
    assert got == [True, True], (
        f"n=2 p=[0.03,0.04] 应拒 2 个(阈值 0.025/0.05), 得 {got} —— step-up 退化回 step-down 了(#108 回归)"
    )


def test_later_rank_can_pass_after_earlier_fails():
    """rank1 未过、rank2 过: 后续 rank 必须仍被考虑。"""
    ps = [0.03, 0.04] + [0.9] * 8            # n=10, 阈值 rank2=0.01 —— 此例 rank2 仍不过
    # 构造 rank1 不过 / rank3 过的显式例子
    ps2 = [0.021, 0.022, 0.029] + [0.99] * 7  # n=10: 阈值 .005/.010/.015/.020... rank3=0.015? 见下方断言
    ps3 = [0.05, 0.06, 0.07] + [0.99] * 37   # n=40: 阈值 rank3=0.05*3/40=0.00375 …
    # 直接给一个确定性的判别例: n=4, 阈值 [.0125,.025,.0375,.05]
    ps4 = [0.02, 0.03, 0.04, 0.049]          # rank1 不过(.02>.0125), rank4 过(.049<=.05)
    got = bh_adjust(ps4)
    assert got == [True, True, True, True], (
        f"n=4 p=[.02,.03,.04,.049] 应在 rank4 通过后拒绝全部 4 个, 得 {got}(#108 回归)"
    )
    assert sum(bh_adjust(ps)) == 0 and sum(bh_adjust(ps2)) == 0 and sum(bh_adjust(ps3)) == 0


# ── 2. 与独立参考实现逐点一致 ────────────────────────────────────────────────
@pytest.mark.parametrize("n", [1, 2, 3, 5, 20, 50, 300])
def test_matches_independent_reference(n):
    rng = np.random.default_rng(20260920 + n)
    ps = list(rng.random(n))
    assert bh_adjust(ps) == _ref_bh(ps), f"n={n} 与参考实现不一致"


def test_matches_reference_with_nones():
    ps = [None, 0.001, 0.4, None, 0.02, 0.3]
    assert bh_adjust(ps) == _ref_bh(ps)
    assert bh_adjust([None, None]) == [False, False]
    assert bh_adjust([]) == []


# ── 3. 性质: 拒绝集是前缀 + 单调不劣于 step-down ──────────────────────────────
@pytest.mark.parametrize("seed", range(20))
def test_rejected_set_is_a_prefix(seed):
    rng = np.random.default_rng(seed)
    n = int(rng.integers(2, 40))
    ps = list(rng.random(n))
    sig = bh_adjust(ps)
    order = sorted(range(n), key=lambda i: ps[i])
    k = sum(sig)
    for rank, i in enumerate(order):
        if rank < k:
            assert sig[i], "拒绝集不是 p 升序前缀 —— BH 语义被破坏"
        else:
            assert not sig[i], "拒绝集不是 p 升序前缀 —— BH 语义被破坏"


@pytest.mark.parametrize("seed", range(20))
def test_never_rejects_fewer_than_stepdown(seed):
    """修后必须 ⊇ 修前(step-up 只会多拒, 不会少拒)。"""
    rng = np.random.default_rng(1000 + seed)
    n = int(rng.integers(2, 60))
    ps = list(rng.random(n))
    fixed = bh_adjust(ps)
    bad = _bh_stepdown_KNOWN_BAD(ps)
    assert sum(fixed) >= sum(bad), f"修后拒绝数少于 break 版: {sum(fixed)} < {sum(bad)}"
    for i in range(n):
        if bad[i]:
            assert fixed[i], "修后丢掉了 break 版曾拒绝的假设 —— 不应发生"


def test_tolerance_zero_and_one_extremes():
    assert bh_adjust([1e-9, 1e-9]) == [True, True]
    assert bh_adjust([0.9, 0.95], alpha=0.0) == [False, False]


# ── 4. 守卫自证: 拿已知坏版本喂一遍, 核心判据必须 FAIL ────────────────────────
def test_known_bad_stepdown_fails_this_suite():
    """证明本套判据真能抓到 #108: 同一批判据喂给 break 版必须失败。

    区分度实测（**这就是缺陷的实际杀伤面**）:
      · 穷举网格 n=3,4（p ∈ {0.005..0.10} 步长 0.005）: **21317/168000 = 12.7%** 的组合上
        坏版本与正确 BH 判决**不同**。
      · 均匀随机 p~U(0,1)（n∈[2,40), 2000 次）: 仅 **4/2000 = 0.2%** —— 几乎不触发。
      · 边缘信号密集 p=0.1·Beta(1,5)（「若干因子都在 p≈0.01~0.05」的研究场景）: **280/2000 = 14%**。
    ⇒ 缺陷不是「无害保守」，而是**只在 p 值贴近 BH 阈值线时**发作；而那正是「一次提多条边缘假设」
      这个 BH 存在的**唯一理由**所在的场景。故用穷举网格做自证，而不是均匀随机（后者无区分度）。
    """
    from itertools import product

    # (a) 判别性反例
    assert _bh_stepdown_KNOWN_BAD([0.03, 0.04]) == [False, False], "坏版本应在此例上漏拒"
    with pytest.raises(AssertionError):
        assert _bh_stepdown_KNOWN_BAD([0.03, 0.04]) == [True, True]

    # (b) 穷举网格: 必须存在分歧, 且分歧比例可观(否则本套判据无区分度)
    grid = [0.005 * i for i in range(1, 21)]
    mism = tot = 0
    for n in (3, 4):
        for ps in product(grid, repeat=n):
            ps = list(ps)
            tot += 1
            if _bh_stepdown_KNOWN_BAD(ps) != _ref_bh(ps):
                mism += 1
    rate = mism / tot
    assert mism > 0, "穷举网格未找到坏版本与参考实现的分歧 —— 本套判据无区分度"
    assert rate > 0.05, f"分歧率仅 {rate:.3%}, 判据区分度不足(期望 >5%)"

    # (c) 均匀随机确实几乎不触发 —— 记录为证据, 防止将来用「随机测过」冒充「已覆盖」
    rng = np.random.default_rng(7)
    u_mism = 0
    for _ in range(2000):
        n = int(rng.integers(2, 40))
        ps = list(rng.random(n))          # 同一批 p 喂两个实现(勿各抽一次)
        if _bh_stepdown_KNOWN_BAD(ps) != _ref_bh(ps):
            u_mism += 1
    assert u_mism < 200, "均匀随机下分歧率异常高, 与实测 0.2% 不符"


# ── 5. 消费方: family_wise 的三档判决随 step-up 变化 ─────────────────────────
def test_family_wise_consumes_fixed_bh():
    """family_wise 走 bo.bh_adjust; 反例必须体现在它的家族显著位上。"""
    import json
    import os
    import sqlite3
    import tempfile

    from src.agent import family_wise as fw

    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        c = sqlite3.connect(path)
        c.execute("""CREATE TABLE factor_hypotheses (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, factor TEXT,
            direction TEXT, horizon_days INTEGER, status TEXT DEFAULT 'pending',
            metrics TEXT)""")
        # 2 个家族, min p = 0.03 / 0.04 → n=2 家族, 阈值 .025/.05 → 两者都应显著(step-up)
        rows = [(f"h{i}", f"f{i}", "high", 20, json.dumps(
            {"p_value_permuted": p, "verdict": {"verdict": "PASS"}}))
            for i, p in enumerate([0.03, 0.04])]
        c.executemany("INSERT INTO factor_hypotheses (name,factor,direction,horizon_days,metrics)"
                      " VALUES (?,?,?,?,?)", rows)
        c.commit()
        c.close()
        d = fw.adjust(db=path)
        assert d["n_families"] == 2
        assert all(f["bh_sig"] for f in d["families"]), (
            "family_wise 家族显著位未享受 step-up 修复(#108 回归): "
            f"{[f['bh_sig'] for f in d['families']]}"
        )
    finally:
        os.remove(path)
