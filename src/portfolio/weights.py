# -*- coding: utf-8 -*-
"""组合权重：ERC（等风险贡献）求解器。

只依赖 numpy/pandas。``risk_parity_weights`` 接受 ``date × symbol`` 的收益率
DataFrame，返回 ``({symbol: weight}, "")`` 或 ``(None, reason)``；调用方必须
在 ``None`` 时**回退等权并把原因写进产物**（⛔ 不静默）。

口径：样本不足 / 协方差含 NaN / 方差为 0 / 迭代不收敛 ⇒ ``None``。
权重只覆盖传入的 symbols（调用方先做 top-N 与 caps）。
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

import numpy as np

__all__ = ["risk_parity_weights"]


def risk_parity_weights(symbols: Sequence[str], returns: Any, *,
                        window: int = 60, min_periods: int = 20,
                        max_iter: int = 1000,
                        tol: float = 1e-10) -> tuple[dict[str, float] | None, str]:
    """等风险贡献权重；``(None, reason)`` 表示无法计算。"""
    cols = [str(s) for s in symbols]
    if len(cols) < 2:
        return None, "insufficient_symbols"
    if returns is None or not hasattr(returns, "columns"):
        return None, "no_returns"
    missing = [s for s in cols if s not in returns.columns]
    if missing:
        return None, f"missing_columns:{','.join(missing[:5])}"
    data = returns[cols].tail(int(window))
    if len(data.dropna(how="all")) < int(min_periods):
        return None, "insufficient_history"
    cov = data.cov(min_periods=int(min_periods))
    values = cov.to_numpy(dtype=float)
    if not np.isfinite(values).all():
        return None, "cov_nan"
    variance = np.diag(values).copy()
    if (variance <= 0).any():
        return None, "zero_variance"
    sigma = np.sqrt(variance)
    w = (1.0 / sigma)
    w = w / w.sum()
    n = len(cols)
    for _ in range(int(max_iter)):
        mrc = values @ w
        port_var = float(w @ mrc)
        if not math.isfinite(port_var) or port_var <= 0:
            return None, "nonpositive_variance"
        target = port_var / n
        new = w.copy()
        for i in range(n):
            a = variance[i]
            b = float(values[i] @ w) - a * w[i]
            disc = b * b + 4.0 * a * target
            new[i] = (-b + math.sqrt(disc)) / (2.0 * a) if a > 0 else 0.0
        total = float(new.sum())
        if not math.isfinite(total) or total <= 0:
            return None, "degenerate"
        new = np.clip(new, 0.0, None)
        new = new / new.sum()
        if float(np.max(np.abs(new - w))) < float(tol):
            w = new
            break
        w = new
    else:
        return None, "not_converged"
    return {cols[i]: float(w[i]) for i in range(n)}, ""
