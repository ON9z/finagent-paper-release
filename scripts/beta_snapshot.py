# -*- coding: utf-8 -*-
"""Aggregate read-only beta dashboard data into panel/beta.json."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

PANEL = _ROOT / "logs" / "research" / "panel"


def _read(name: str, *, panel: Path | None = None) -> dict:
    try:
        p = (Path(panel) if panel is not None else PANEL) / name
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _catalogs(panel: Path) -> dict:
    out = {}
    for filename in ("factor_catalog.json", "strategy_catalog.json",
                     "experiment_catalog.json", "paper_catalog.json"):
        payload = _read(filename, panel=panel)
        out[filename.replace("_catalog.json", "")] = {
            "status": payload.get("status"),
            "count": payload.get("count"),
            "generated_at": payload.get("generated_at"),
        }
    return out


def _paper_accounts(payload: dict) -> dict | None:
    accounts = payload.get("accounts") if isinstance(payload, dict) else None
    if not isinstance(accounts, dict):
        return None
    out = {}
    for name, account in accounts.items():
        if not isinstance(account, dict):
            continue
        item = dict(account)
        item.pop("error", None)
        for key in ("risk", "tca", "attribution"):
            part = item.get(key)
            if isinstance(part, dict) and "flags" in part:
                part = dict(part)
                seen = []
                for flag in part.get("flags") or []:
                    label = str(flag).split(":", 1)[0]
                    if label not in seen:
                        seen.append(label)
                part["flags"] = seen
                item[key] = part
        out[str(name)] = item
    return out


def build(*, panel: Path | None = None) -> dict:
    global PANEL
    path = Path(panel) if panel is not None else PANEL
    if panel is not None:
        PANEL = path
    digest = _read("daily_digest.json", panel=path)
    selection = _read("selection.json", panel=path)
    v3 = _read("validated3f_selection.json", panel=path)
    structure = _read("structure.json", panel=path)
    from src.research import public_api
    forecast_got = public_api.load_forecast(path, 5)
    forecast = (forecast_got.get("catalog") if forecast_got.get("ok")
                else _read("forecast.json", panel=path))
    scores = _read("forecast_scores.json", panel=path)
    scorecard = public_api.load_scorecard(path)
    if scorecard.get("ok"):
        h5 = (scorecard.get("horizons") or {}).get("5") or {}
        scores = {"status": h5.get("status") or scorecard.get("status"),
                  "as_of": scorecard.get("as_of"),
                  "metrics": {"brier_skill": h5.get("bss_min_of_dates")}}
    paper = _read("paper_accounts.json", panel=path)
    paper_cat = _read("paper_catalog.json", panel=path)
    alloc = _read("strategy_allocation.json", panel=path)
    risk = _read("risk_gate.json", panel=path)
    ops = _read("ops.json", panel=path)
    library = ops.get("library") if isinstance(ops, dict) else None
    forecast_horizon = forecast.get("horizon")
    if forecast_horizon is None and isinstance(forecast.get("meta"), dict):
        forecast_horizon = forecast["meta"].get("horizon")
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "disclaimer": ("Paper research only; not investment advice. "
                       "Single-tenant; data may be stale; WEAK_PASS is not a "
                       "strong promotion."),
        "digest": {"status": digest.get("status"),
                   "failed": digest.get("failed"),
                   "warned": digest.get("warned")},
        "selection": {"as_of": selection.get("as_of"),
                      "status": selection.get("status"),
                      "top10": [r.get("symbol") for r in
                                (selection.get("rows") or [])[:10]],
                      "coverage": selection.get("coverage")},
        "validated3f": {"as_of": v3.get("as_of"), "ok": v3.get("ok"),
                        "coverage": v3.get("coverage"),
                        "term_coverage": v3.get("term_coverage"),
                        "registry_states": v3.get("registry_states"),
                        "analyst_report_max_date": v3.get(
                            "analyst_report_max_date"),
                        "top10": v3.get("top10")},
        "structure": {"as_of": structure.get("as_of"),
                      "status": structure.get("status"),
                      "regime": structure.get("regime")},
        "forecast": {"as_of": forecast.get("as_of"),
                     "horizon": forecast_horizon,
                     "status": scores.get("status") if scores else None,
                     "score_as_of": scores.get("as_of") if scores else None,
                     "brier_skill": (scores.get("metrics") or {}).get(
                         "brier_skill") if scores else None},
        "paper": {"as_of": paper.get("as_of"),
                  "paper_status": paper_cat.get("paper_status"),
                  "accounts": _paper_accounts(paper)},
        "paper_status": paper_cat.get("paper_status") or "unknown",
        "allocator": {"status": alloc.get("status"),
                      "reason": alloc.get("reason"),
                      "weak_pass": alloc.get("weak_pass"),
                      "weights": alloc.get("weights")},
        "risk_gate": {"as_of": risk.get("as_of"),
                      "mode": (risk.get("risk_gate") or {}).get("mode"),
                      "ok": (risk.get("risk_gate") or {}).get("ok")},
        "strategy": library or [],
        "catalogs": _catalogs(path),
        "data": {"dataset": "local dataset",
                 "note": "as_of fields are the authoritative freshness markers"},
    }


def write(out: dict, panel: Path | None = None) -> Path:
    path = Path(panel) if panel is not None else PANEL
    path.mkdir(parents=True, exist_ok=True)
    target = path / "beta.json"
    target.write_text(
        json.dumps(out, ensure_ascii=False, sort_keys=True, default=str) + "\n",
        encoding="utf-8", newline="\n")
    return target


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--panel", default=None)
    args = ap.parse_args(argv)
    panel = Path(args.panel) if args.panel else None
    out = build(panel=panel)
    write(out, panel=panel)
    print(json.dumps({"generated_at": out["generated_at"],
                      "digest": out["digest"]["status"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
