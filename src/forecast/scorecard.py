# -*- coding: utf-8 -*-
"""Forecast scorecard: aggregate matured forecast scores, per horizon.

Per-date `score_forecast` already exists but had no consumer. This module
enumerates dated forecast files, scores the matured ones, and reports per-date
metrics plus a horizon-local pooled view. Horizons are never pooled together.

Status is asymmetric on purpose: **negative skill is evidence even on one
matured date** (n>=30 and BSS<=0 => fail); positive skill needs sample
(>=3 matured dates, pooled n>=100, min BSS>0, coverage in [0.75,0.95]).
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

from src.forecast import score as score_mod

__all__ = ["build_scorecard"]

_DATE_FILE = re.compile(r"^(\d{4}-\d{2}-\d{2})(?:\.h(\d+))?\.json$")


def _load_meta(path: Path) -> dict:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    meta = payload.get("meta") or {}
    return meta if isinstance(meta, dict) else {}


def _pool(rows: list[dict]) -> dict:
    matured = [r for r in rows if r.get("status") == "ok" and r.get("metrics")]
    if not matured:
        return {"n": 0, "brier": None, "coverage": None}
    total = sum(int(r["metrics"].get("n") or 0) for r in matured)
    def weighted(key):
        values = [(float(r["metrics"][key]), int(r["metrics"].get("n") or 0))
                  for r in matured if r["metrics"].get(key) is not None]
        if not values or sum(w for _, w in values) <= 0:
            return None
        return sum(v * w for v, w in values) / sum(w for _, w in values)
    return {"n": total, "brier": weighted("brier"),
            "coverage": weighted("quantile_coverage")}


def build_scorecard(forecast_dir: str | Path, market_db: str, *,
                     as_of: str | None = None,
                     out_dir: str | Path | None = None,
                     dry_run: bool = False) -> dict:
    fdir = Path(forecast_dir)
    as_of = as_of or date.today().isoformat()
    files = sorted(
        (m.group(1), p.name, int(m.group(2)) if m.group(2) else None)
        for p in fdir.glob("*.json")
        if (m := _DATE_FILE.match(p.name)) and m.group(1) <= as_of)
    rows: list[dict] = []
    for day, filename, tag_h in files:
        path = fdir / filename
        meta = _load_meta(path)
        horizon = int(meta.get("horizon") or tag_h or 5)
        result = score_mod.score_forecast(
            day, horizon=horizon, market_db=market_db,
            forecast_dir=str(fdir), filename=filename, dry_run=True)
        rows.append({
            "as_of": day, "horizon": horizon, "file": filename,
            "status": result.get("status"),
            "reason": result.get("reason"),
            "exit_day": result.get("exit_day"),
            "metrics": result.get("metrics"),
        })
    by_horizon: dict[int, list[dict]] = {}
    for row in rows:
        by_horizon.setdefault(row["horizon"], []).append(row)
    horizons = {}
    for horizon, group in sorted(by_horizon.items()):
        matured = [r for r in group if r["status"] == "ok"]
        pending = [r for r in group if r["status"] == "pending"]
        empty = [r for r in group if r["status"] == "NO_DATA"]
        bss = [float(r["metrics"]["brier_skill"]) for r in matured
               if r["metrics"].get("brier_skill") is not None]
        pooled = _pool(group)
        total_n = int(pooled["n"] or 0)
        min_bss = min(bss) if bss else None
        coverage = pooled.get("coverage")
        if matured and total_n >= 30 and min_bss is not None and min_bss <= 0:
            status = "fail"
        elif len(matured) >= 3 and total_n >= 100 and min_bss is not None \
                and min_bss > 0 and coverage is not None \
                and 0.75 <= float(coverage) <= 0.95:
            status = "ok"
        elif matured:
            status = "warn"
        elif pending:
            status = "warn"
            status = "warn"
        else:
            status = "empty"
        event_signal = "none"
        precisions = [r["metrics"].get("event_precision") for r in matured
                      if r["metrics"].get("event_precision") is not None]
        if precisions:
            event_signal = "defined"
        horizons[str(horizon)] = {
            "status": status,
            "matured_dates": [r["as_of"] for r in matured],
            "pending_dates": [r["as_of"] for r in pending],
            "empty_dates": [r["as_of"] for r in empty],
            "pooled": pooled,
            "bss_values": bss,
            "bss_min_of_dates": min_bss,
            "coverage_pooled": coverage,
            "event_signal": event_signal,
            "rows": group,
        }
    if not horizons:
        overall = "warn"
    elif any(h["status"] == "fail" for h in horizons.values()):
        overall = "fail"
    elif any(h["status"] in ("warn", "empty") for h in horizons.values()):
        overall = "warn"
    else:
        overall = "ok"
    report = {"as_of": as_of, "status": overall, "horizons": horizons,
              "forecast_files": sorted({r["as_of"] for r in rows}),
              "note": ("negative skill can fail on one matured date; positive "
                       "skill needs >=3 dates / pooled n>=100")}
    if not dry_run:
        root = Path(out_dir) if out_dir else fdir / "scorecard"
        root.mkdir(parents=True, exist_ok=True)
        text = json.dumps(report, ensure_ascii=False, sort_keys=True,
                          default=str) + "\n"
        (root / f"{as_of}.json").write_text(text, encoding="utf-8", newline="\n")
        (root / "latest.json").write_text(text, encoding="utf-8", newline="\n")
    return report
