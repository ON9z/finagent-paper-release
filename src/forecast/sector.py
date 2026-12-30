# -*- coding: utf-8 -*-
"""行业/题材级预测汇总（record-only）。

输入是逐股 forecast JSON 的 rows；按 ``features.industry`` 分组，输出成员数、
平均 p_up、平均 q50、平均预测波动与宽度（p_up>0.5 占比）。⛔ 不接订单。
"""
from __future__ import annotations

import json
from pathlib import Path

__all__ = ["build_sector_forecast"]


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def build_sector_forecast(rows, *, as_of: str, min_members: int = 3) -> dict:
    groups: dict[str, list[dict]] = {}
    for row in rows or []:
        feats = row.get("features") or {}
        ind = str(feats.get("industry") or "unknown")
        groups.setdefault(ind, []).append(row)
    sectors = []
    for ind, members in sorted(groups.items()):
        if ind == "unknown" or len(members) < int(min_members):
            continue
        p = [_num(m.get("p_up")) for m in members]
        q50 = [_num(m.get("q50")
                    if m.get("q50") is not None
                    else (m.get("expected") or {}).get("q50"))
               for m in members]
        vol = [_num(m.get("vol_pred")) for m in members]
        p = [x for x in p if x is not None]
        q50 = [x for x in q50 if x is not None]
        vol = [x for x in vol if x is not None]
        sectors.append({
            "industry": ind, "n_members": len(members),
            "p_up_mean": (sum(p) / len(p)) if p else None,
            "breadth_up": (sum(1 for x in p if x > 0.5) / len(p)) if p else None,
            "q50_mean": (sum(q50) / len(q50)) if q50 else None,
            "vol_mean": (sum(vol) / len(vol)) if vol else None,
        })
    sectors.sort(key=lambda s: (s["p_up_mean"] is None, -(s["p_up_mean"] or 0.0)))
    return {"as_of": as_of, "status": "ok" if sectors else "no_data",
            "method": "equal-weight aggregation of per-stock forecasts",
            "sectors": sectors,
            "note": "record-only; industry is the current stocks snapshot"}


def load_forecast(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))
