# -*- coding: utf-8 -*-
"""组合权重纯函数：``vol_inv`` 的唯一实现（引擎与篮子共用）。

口径与 ``strategy_engine._targets`` 原先的 vol_inv 分支逐字一致：
``1/vol``；缺失/非有限/≤0 的标的用**当日已选标的的 1/vol 中位数**补；
全部缺失 ⇒ 等权。⛔ 不在这里做 caps —— 上限由调用方的 ``_apply_caps`` 管。
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any


def _finite(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def vol_inv_weights(symbols: Sequence[str],
                    vols: Mapping[str, Any]) -> dict[str, float]:
    """``{symbol: 1/vol}`` 归一化；缺失用有效逆波动率的中位数补。"""
    selected = [str(s) for s in symbols]
    if not selected:
        return {}
    inv: dict[str, float] = {}
    seen: list[float] = []
    for symbol in selected:
        vol = vols.get(symbol) if isinstance(vols, Mapping) else None
        number = _finite(vol)
        if number is None or number <= 0:
            continue
        inv[symbol] = 1.0 / number
        seen.append(inv[symbol])
    if not inv:
        return {s: 1.0 / len(selected) for s in selected}
    seen.sort()
    mid = len(seen) // 2
    med = (seen[mid] if len(seen) % 2
           else (seen[mid - 1] + seen[mid]) / 2.0)
    for symbol in selected:
        inv.setdefault(symbol, med)
    total = sum(inv.values())
    if total <= 0:
        return {s: 1.0 / len(selected) for s in selected}
    return {s: v / total for s, v in inv.items()}
