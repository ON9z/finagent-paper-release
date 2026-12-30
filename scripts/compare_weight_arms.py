# -*- coding: utf-8 -*-
"""Descriptive NAV sensitivity: equal / score / vol_inv on the same panel.

    python -X utf8 -m scripts.compare_weight_arms --spec spec.json \
        --start 2024-01-01 --end 2024-06-30

**Descriptive only.** The three arms share one score matrix, so they are NOT
independent trials; costs are the Backtester defaults, not paper fills; there
is no portfolio-NAV gate, so no DSR / no ledger verdict / no basket default
change. The sidecar records the spec hashes, window and that rule.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.agent import factor_library as fl  # noqa: E402
from src.research import panel  # noqa: E402
from src.research.spec import canonical_hash, validate_spec  # noqa: E402
from src.research.strategy_engine import run_spec  # noqa: E402

DEFAULT_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
WEIGHTINGS = ("equal", "score", "vol_inv")
WEIGHTINGS_V2 = WEIGHTINGS + ("risk_parity",)


def required_columns(spec: dict) -> list[str]:
    need = {"close", "open", "amount", "industry", "is_st"}
    if spec.get("spec_version") == 2:
        need |= {"pre_close", "volume", "list_date"}
    for term in spec["score"]["terms"]:
        need |= set(fl.FACTORS[term["factor"]]["inputs"])
    return sorted(need)


def _nav_stats(result: dict) -> dict:
    nav = result["nav"].copy()
    values = [float(v) for v in nav["nav"].tolist() if v is not None]
    if len(values) < 2:
        return {"n_days": len(values), "error": "nav_too_short"}
    rets = pd.Series(values).pct_change().dropna()
    total = values[-1] / values[0] - 1.0
    years = max(len(values) / 252.0, 1e-9)
    annual = (1.0 + total) ** (1.0 / years) - 1.0 if total > -1 else -1.0
    vol = float(rets.std(ddof=1) * math.sqrt(252)) if len(rets) > 1 else None
    sharpe = (float(rets.mean() * 252 / vol) if vol and vol > 0 else None)
    peak = values[0]
    max_dd = 0.0
    for value in values:
        peak = max(peak, value)
        max_dd = min(max_dd, value / peak - 1.0 if peak > 0 else 0.0)
    daily = result.get("daily")
    turnover = None
    if daily is not None and "turnover" in daily.columns:
        turnover = float(daily["turnover"].mean())
    return {"n_days": len(values), "total_return": round(total, 6),
            "annualized": round(annual, 6),
            "vol_annual": round(vol, 6) if vol is not None else None,
            "sharpe": round(sharpe, 6) if sharpe is not None else None,
            "max_drawdown": round(max_dd, 6),
            "turnover_mean": round(turnover, 6) if turnover is not None else None,
            "final_nav": round(values[-1], 2)}


def compare(spec: dict, *, start: str, end: str, db_path: str,
            out_root: str | Path | None = None,
            initial_capital: float = 1_000_000.0) -> dict:
    spec = validate_spec(spec)
    spec = validate_spec({**spec, "start": start, "end": end})
    arms = (WEIGHTINGS_V2 if spec["spec_version"] == 2 else WEIGHTINGS)
    variants = []
    for weighting in arms:
        variant = json.loads(json.dumps(spec))
        variant["portfolio"]["weighting"] = weighting
        variants.append(validate_spec(variant))
    df = panel.load_panel(date.fromisoformat(start), date.fromisoformat(end),
                          columns=required_columns(spec),
                          universe=spec["universe"], db_path=db_path)
    rows = []
    for weighting, variant in zip(arms, variants):
        result = run_spec(df, variant, initial_capital=initial_capital)
        rows.append({"weighting": weighting,
                     "spec_hash": canonical_hash(variant),
                     "stats": _nav_stats(result),
                     "blocked": (result.get("meta") or {}).get("blocked"),
                     "weighting_fallback_counts": (result.get("meta") or {}).get(
                         "weighting_fallback_counts")})
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H%M%SZ")
    by_stats: dict[str, list[str]] = {}
    for row in rows:
        key = json.dumps(row["stats"], sort_keys=True)
        by_stats.setdefault(key, []).append(row["weighting"])
    identical = sorted(group for group in by_stats.values() if len(group) > 1)
    report = {
        "as_of": stamp, "window": [start, end], "universe": spec["universe"],
        "spec": {"score": spec["score"], "portfolio": spec["portfolio"],
                 "risk": spec["risk"], "execution": spec["execution"]},
        "disclaimer": ("descriptive sensitivity only; one shared score => not "
                       "independent trials; Backtester default costs; no NAV "
                       "gate; no DSR; no ledger verdict; basket default "
                       "unchanged"),
        "identical_stats": identical,
        "note": (("arms sharing identical stats; with winsor upper="
                  f"{spec['score']['winsor'][1]} and top_k="
                  f"{spec['portfolio']['top_k']}, a top_k far inside the "
                  "(1-upper) tail clips every selected score to one quantile "
                  "value (tie) => the score arm collapses to equal and "
                  "selection is tie-broken by symbol")
                 if identical else "all arms differ"),
        "arms": rows,
    }
    root = Path(out_root) if out_root else (
        _ROOT / "logs" / "research" / "weight_arms")
    root.mkdir(parents=True, exist_ok=True)
    sidecar = root / f"{stamp}.json"
    sidecar.write_text(json.dumps(report, ensure_ascii=False, sort_keys=True)
                       + "\n", encoding="utf-8", newline="\n")
    panel_dir = (Path(out_root) / "panel") if out_root else (
        _ROOT / "logs" / "research" / "panel")
    panel_dir.mkdir(parents=True, exist_ok=True)
    (panel_dir / "weight_arms.json").write_text(
        json.dumps(report, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="weight-arm NAV sensitivity")
    parser.add_argument("--spec", required=True)
    parser.add_argument("--start", required=True)
    parser.add_argument("--end", required=True)
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    report = compare(spec, start=args.start, end=args.end, db_path=args.db,
                     out_root=args.out)
    print(json.dumps({"window": report["window"],
                      "arms": [{k: r[k] for k in ("weighting", "stats")}
                               for r in report["arms"]]},
                     ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
