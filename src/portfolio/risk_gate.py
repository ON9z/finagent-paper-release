# -*- coding: utf-8 -*-
"""组合风险闸（纯函数）：projected 权重 → 通过 / 影子记录 / 拒绝。

默认 ``mode="shadow"``：只记录违规，不改目标。``mode="enforce"`` 时任何明确违规
或不可判的 VaR（历史不足）都不放行；调用方负责把 ``adjusted`` 为空读成拒绝。

⛔ 这里不读库、不下单；阈值来自 ``config/portfolio_risk.json`` 或显式入参。
"""
from __future__ import annotations

from typing import Any, Mapping

__all__ = ["DEFAULT_LIMITS", "evaluate_targets"]

DEFAULT_LIMITS = {
    "max_single": 0.10,
    "max_industry": 0.30,
    "max_gross": 0.95,
    "max_top5": 0.60,
    "max_hhi": 0.25,
    "max_var95": 0.03,
    "min_var_history": 20,
}


def _weights(positions: Mapping[str, Any], prices: Mapping[str, float],
             nav: float) -> dict[str, float]:
    out = {}
    if nav <= 0:
        return out
    for sym, pos in (positions or {}).items():
        qty = pos.get("qty", pos.get("total_qty", 0)) if isinstance(pos, dict) else pos
        try:
            qty = float(qty)
        except (TypeError, ValueError):
            continue
        px = float(prices.get(str(sym), 0.0) or 0.0)
        if qty > 0 and px > 0:
            out[str(sym)] = qty * px / nav
    return out


def _var95(returns, min_n: int) -> tuple[float | None, str]:
    if returns is None:
        return None, "no_returns"
    # A date x symbol DataFrame is a *matrix*, not a 1-D return series. Iterating
    # it yields column names, which used to become "bad_returns" or worse.
    if hasattr(returns, "columns") and hasattr(returns, "mean"):
        try:
            returns = returns.mean(axis=1)
        except Exception:
            return None, "bad_returns"
    try:
        vals = [float(x) for x in returns if x is not None]
    except TypeError:
        return None, "bad_returns"
    vals = [x for x in vals if x == x]  # NaN
    if len(vals) < int(min_n):
        return None, "insufficient_history"
    vals.sort()
    idx = max(int(len(vals) * 0.05) - 1, 0)
    return max(0.0, -vals[idx]), ""


def evaluate_targets(current_positions: Mapping[str, Any],
                     target_weights: Mapping[str, float],
                     prices: Mapping[str, float],
                     industries: Mapping[str, str],
                     *, nav: float, cash: float | None = None,
                     returns=None,
                     limits: Mapping[str, Any] | None = None,
                     mode: str = "shadow") -> dict:
    """返回 ``{ok, mode, adjusted, reasons, metrics}``。

    ``reasons`` 是 ``[{code, detail}]``；``ok=False`` 表示至少一项明确违规，
    或 enforce 下 VaR 不可判。shadow 仍把 ``adjusted`` 保持为目标，便于对比。
    """
    if mode not in ("shadow", "enforce"):
        raise ValueError(f"mode={mode!r} 须为 shadow|enforce")
    lim = dict(DEFAULT_LIMITS)
    lim.update(dict(limits or {}))
    current = _weights(current_positions, prices, float(nav))
    targets = {str(s): float(w) for s, w in (target_weights or {}).items()
               if float(w) > 0}
    reasons: list[dict] = []

    def breach(code: str, value: float, limit: float, detail: str) -> None:
        reasons.append({"code": code, "value": round(float(value), 6),
                        "limit": float(limit), "detail": detail})

    for sym, w in targets.items():
        if w > float(lim["max_single"]) + 1e-12:
            breach("max_single", w, lim["max_single"],
                   f"{sym} projected {w:.2%} > {lim['max_single']:.0%}")

    by_ind: dict[str, float] = {}
    for sym, w in targets.items():
        ind = str(industries.get(sym, "unknown"))
        by_ind[ind] = by_ind.get(ind, 0.0) + w
    for ind, w in by_ind.items():
        if ind != "unknown" and w > float(lim["max_industry"]) + 1e-12:
            breach("max_industry", w, lim["max_industry"],
                   f"{ind} projected {w:.2%} > {lim['max_industry']:.0%}")

    gross = sum(targets.values())
    if gross > float(lim["max_gross"]) + 1e-12:
        breach("max_gross", gross, lim["max_gross"],
               f"gross projected {gross:.2%} > {lim['max_gross']:.0%}")
    top5 = sum(sorted(targets.values(), reverse=True)[:5])
    if top5 > float(lim["max_top5"]) + 1e-12:
        breach("max_top5", top5, lim["max_top5"],
               f"top5 projected {top5:.2%} > {lim['max_top5']:.0%}")
    hhi = sum(w * w for w in targets.values())
    if hhi > float(lim["max_hhi"]) + 1e-12:
        breach("max_hhi", hhi, lim["max_hhi"],
               f"HHI projected {hhi:.4f} > {lim['max_hhi']}")

    var, var_reason = _var95(returns, int(lim["min_var_history"]))
    if var is not None and var > float(lim["max_var95"]) + 1e-12:
        breach("max_var95", var, lim["max_var95"],
               f"VaR95 {var:.2%} > {lim['max_var95']:.2%}")
    if var is None:
        reasons.append({"code": "var_unknown", "value": None,
                        "limit": float(lim["max_var95"]),
                        "detail": var_reason})

    explicit = [r for r in reasons if r["code"] != "var_unknown"]
    ok = not explicit
    if mode == "enforce" and var is None:
        ok = False
    adjusted = dict(targets) if (mode == "shadow" or ok) else {}
    return {
        "ok": bool(ok), "mode": mode, "adjusted": adjusted,
        "reasons": reasons,
        "metrics": {"nav": float(nav), "cash": cash,
                    "current_weights": current, "target_gross": gross,
                    "top5": top5, "hhi": hhi,
                    "var95": var, "var_status": (var_reason or "ok"),
                    "industries": by_ind},
    }
