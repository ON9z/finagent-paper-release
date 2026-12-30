# -*- coding: utf-8 -*-
"""`_block_bootstrap_delta` 的 **p 值诚实性 + 分辨率**守卫。

## 缺陷（2026-09-20 发现并修复；与 #149 / #110后 **同族：闸门判据可被「空满足」**）
```python
p_pos = float((deltas <= 0).mean())          # 原式
```
`deltas` 有 `_BOOTSTRAP_N` 个样本。**全为正时它返回恰好 `0.0`** —— 而
**有限次重采样的 p 值不可能是 0**（正确上界是 `1/(B+1)`）。

**为什么这是闸门缺陷**：gate1 判据是
```python
p_bonf = min(1.0, p_pos * k_total);  pass_ = (mean > 0) and (p_bonf < _ALPHA)
```
`k_total = _PARAM_SEARCH_N × _N_INTERVENTIONS × k_factor ≥ 288`
⇒ **`p_pos = 0` 时 `p_bonf = 0 < 0.05` 恒过。**

**实测（1152 点人口）**：**gate1 通过的全部 69 个点（5.99%），`p_pos` 全部恰好为 0**；
用诚实 p 值 ⇒ **gate1 通过 0/1152**。⇒ 那 69 个「通过」是**数值假象**。

## 第二层：**分辨率**——B 太小则闸门结构上通过不了
阈值 `p_pos < _ALPHA / k_total = 0.05/288 = 1.736e-4`，
而 `B=800` 时最小可分辨 p = `1/801 = 1.248e-3` **> 阈值**
⇒ **除非 p 恰好算成 0，这个闸门永远通不过**。要让阈值可分辨需 `B > k_total/_ALPHA = 5760`。
⇒ 修法**两件必须一起做**：诚实 p 值 **+** `_BOOTSTRAP_N` 800→6000。
（只修前者 ⇒ gate1 变成 0/1152 的死闸；只修后者 ⇒ 留下 p=0 假象。）

## 第二个消费者
`constraint_robustness.py:79-85` 也做 `pass_bonf = p_pos * k_total < 0.05`（`k_total` 固定 288）
⇒ **修在 `_block_bootstrap_delta` 源头，两个消费者一起被修正**。

## 喂靶
`test_naive_proportion_reports_exactly_zero` **实测复刻旧公式**在同一数据上得到 `0.0` ——
证明本文件的断言**不是恒真**。
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT))

from src.agent import constraint_judge as cj  # noqa: E402


def _all_positive_case(n: int = 400, seed: int = 0):
    """构造「每一次重采样 Δsharpe 都为正」的场景。

    `net` 是噪声；`w = (net > 0)` ⇒ `net*w` = 只在正收益日持有 ⇒ Sharpe 必然高于 `net`。
    `w` 由 `net` 派生 ⇒ 重采样时配对保持，**每个 replicate 的 Δ 都为正** ⇒ 旧公式必得 0。
    """
    rng = np.random.default_rng(seed)
    net = rng.normal(0.0, 1.0, n)
    w = (net > 0).astype(float)
    return net, w


def test_naive_proportion_reports_exactly_zero():
    """**已知坏版本喂靶**：旧公式 `(deltas<=0).mean()` 在同一数据上**恰好返回 0.0**。

    若这条不成立 ⇒ 本用例失去区分力，下面那条断言也就没有意义。
    """
    net, w = _all_positive_case()
    # 复刻旧实现（与 `_block_bootstrap_delta` 同形，只是 p 的算法用旧式）
    n = len(net)
    block = max(1, int(20))
    n_blocks = int(np.ceil(n / block))
    rng = np.random.default_rng(cj._BOOTSTRAP_SEED)
    n_boot = 200          # 喂靶用小 B 提速；结论与 B 无关（全正 ⇒ 恒 0）
    deltas = np.empty(n_boot)
    for b in range(n_boot):
        idx = np.empty(n, dtype=int)
        pos = 0
        for _ in range(n_blocks):
            start = int(rng.integers(0, max(1, n - block + 1)))
            take = min(block, n - pos)
            idx[pos:pos + take] = np.arange(start, start + take)
            pos += take
        nb, wb = net[idx], w[idx]
        deltas[b] = cj._sharpe(nb * wb) - cj._sharpe(nb)
    assert (deltas > 0).all(), f"喂靶构造失败：并非全部 replicate 为正（{(deltas>0).mean():.2%}）"
    naive = float((deltas <= 0).mean())
    assert naive == 0.0, f"旧公式竟然没返回 0（得 {naive}）⇒ 本条失去区分力"


def test_honest_p_value_never_zero():
    """**核心判据**：全正时 p 必须是**上界** `1/(B+1)`，不是 0。"""
    net, w = _all_positive_case()
    b = cj._block_bootstrap_delta(net, w, 20)
    assert b["p_pos"] > 0.0, (
        f"p_pos 仍为 0（={b['p_pos']}）—— 有限重采样的 p 不可能为 0；"
        f"那会让 gate1 的 `p_pos × k_total < 0.05` 恒过")
    assert abs(b["p_pos"] - 1.0 / (cj._BOOTSTRAP_N + 1)) < 1e-12 or b["p_pos"] >= 1.0 / (cj._BOOTSTRAP_N + 1), (
        f"全正时 p_pos 应恰为 1/(B+1)={1.0/(cj._BOOTSTRAP_N+1):.3e}，得 {b['p_pos']:.3e}")


def test_bootstrap_resolution_covers_the_bonferroni_threshold():
    """**B 必须大到阈值可分辨** —— 否则闸门结构上通过不了（除非 p 恰好为 0）。

    这是**本该拦住原始缺陷的那条断言**：阈值 `_ALPHA/k_total` 必须 ≥ 最小可分辨 p `1/(B+1)`。
    """
    k_total = cj._PARAM_SEARCH_N * cj._N_INTERVENTIONS
    need = k_total / cj._ALPHA          # 0.05/288 ⇒ 5760
    assert cj._BOOTSTRAP_N >= need, (
        f"_BOOTSTRAP_N={cj._BOOTSTRAP_N} < k_total/_ALPHA={need:.0f} "
        f"⇒ 最小可分辨 p={1/(cj._BOOTSTRAP_N+1):.3e} 高于阈值 {cj._ALPHA/k_total:.3e} "
        f"⇒ **gate1 结构上通过不了，除非 p 恰好算成 0**（这正是被修的缺陷）")


def test_gate1_p_bonferroni_is_nonzero_on_maximal_evidence():
    """端到端：最大证据（Δ 全正）下 `p_bonferroni` **不为 0** —— 旧式会给出 0 ⇒ 恒过。"""
    net, w = _all_positive_case()
    g = cj._gate1_incremental(net, w, 20, cj.trial_count("__nonexistent__", "__none__") + 1)
    assert g["p_pos"] > 0, f"端到端 p_pos 仍为 0：{g}"
    assert g["p_bonferroni"] > 0, (
        f"p_bonferroni 仍为 0（={g['p_bonferroni']}）⇒ `p_bonf < _ALPHA` 恒真 ⇒ 闸门空满足")
