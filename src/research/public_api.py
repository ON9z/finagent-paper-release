# -*- coding: utf-8 -*-
"""Pure read-only helpers behind the beta gateway's /api/v1 surface."""
from __future__ import annotations

import csv
import io
import json
import math
import re
from pathlib import Path
from typing import Any, Iterable

CATALOG_FILES = {
    "factors": "factor_catalog.json",
    "strategies": "strategy_catalog.json",
    "experiments": "experiment_catalog.json",
    "paper": "paper_catalog.json",
}
PANEL_FILES = {
    "beta": "beta.json",
    "daily_digest": "daily_digest.json",
    "realtime": "realtime.json",
    "stock_names": "stock_names.json",
    "backtests": "backtests.json",
    "selection_windows": "selection_windows.json",
    "factor_usage": "factor_usage.json",
    "agents": "agents.json",
    "scheduler": "scheduler.json",
    "selection": "selection.json",
    "validated3f_selection": "validated3f_selection.json",
    "forecast": "forecast.json",
    "forecast_scores": "forecast_scores.json",
    "structure": "structure.json",
    "strategy_allocation": "strategy_allocation.json",
    "risk_gate": "risk_gate.json",
    "sector_forecast": "sector_forecast.json",
    "tradability": "tradability.json",
    "weight_arms": "weight_arms.json",
}
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_HORIZONS = {1, 5, 20}

CSV_COLUMNS = {
    "factors": ["name", "state", "direction", "unit", "available_since",
                 "in_library", "in_registry", "description"],
    "strategies": ["name", "version", "state", "verdict", "dsr", "pbo",
                    "rank_ic", "paper_ready", "paper_block_reason",
                    "spec_hash"],
    "experiments": ["experiment_id", "verdict", "mechanism_family",
                     "data_start", "data_end", "rank_ic", "dsr", "pbo",
                     "created_at"],
    "selection": ["rank", "symbol", "name", "score", "close", "industry"],
    "forecast": ["rank", "symbol", "name", "direction", "p_up", "q10", "q50",
                  "q90", "confidence"],
    "paper_trades": ["date", "symbol", "direction", "quantity", "price",
                      "amount", "total_cost"],
}


def load_catalog(panel: str | Path, name: str) -> dict:
    filename = CATALOG_FILES.get(name)
    if filename is None:
        return {"ok": False, "status": "error", "error": "unknown_catalog"}
    path = Path(panel) / filename
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError:
        return {"ok": False, "status": "missing", "error": "catalog_missing"}
    except ValueError:
        return {"ok": False, "status": "error", "error": "catalog_invalid"}
    if not isinstance(data, dict):
        return {"ok": False, "status": "error", "error": "catalog_invalid"}
    if data.get("status") in ("error", "missing"):
        return {"ok": False, "status": str(data.get("status")),
                "error": "catalog_missing" if data.get("status") == "missing"
                else "catalog_error",
                "reason": data.get("reason"), "catalog": data}
    return {"ok": True, "status": str(data.get("status") or "ok"),
            "catalog": data}


def load_panel(panel: str | Path, name: str) -> dict:
    """Read an allowlisted panel JSON; never accept a caller-supplied path."""
    filename = PANEL_FILES.get(name)
    if filename is None:
        return {"ok": False, "status": "error", "error": "panel_not_allowed"}
    path = Path(panel) / filename
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError:
        return {"ok": False, "status": "missing", "error": "panel_missing"}
    except ValueError:
        return {"ok": False, "status": "error", "error": "panel_invalid"}
    if not isinstance(data, dict):
        return {"ok": False, "status": "error", "error": "panel_invalid"}
    return {"ok": True, "status": "ok", "catalog": data}


def _int(value: Any, name: str, default: int) -> int:
    if value is None or value == "":
        return default
    try:
        out = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(name) from exc
    return out


def paginate(rows: Iterable[dict], limit: Any = 100,
             offset: Any = 0) -> tuple[list[dict], dict]:
    lim = _int(limit, "limit", 100)
    off = _int(offset, "offset", 0)
    if lim < 1 or lim > 500:
        raise ValueError("limit")
    if off < 0:
        raise ValueError("offset")
    data = list(rows)
    return data[off:off + lim], {"limit": lim, "offset": off,
                                 "total": len(data)}


def filter_factors(rows: Iterable[dict], *, q: str = "",
                   state: str = "") -> list[dict]:
    needle = (q or "").strip().casefold()[:64]
    wanted = (state or "").strip().lower()
    out = []
    for row in rows:
        if wanted and str(row.get("state") or "").lower() != wanted:
            continue
        if needle:
            hay = " ".join(str(row.get(k) or "") for k in
                           ("name", "description", "unit", "direction"))
            if needle not in hay.casefold():
                continue
        out.append(row)
    return out


def filter_experiments(rows: Iterable[dict], *, verdict: str = "",
                       family: str = "") -> list[dict]:
    wanted = (verdict or "").strip().upper()
    fam = (family or "").strip()
    out = []
    for row in rows:
        if wanted and str(row.get("verdict") or "").upper() != wanted:
            continue
        if fam and str(row.get("mechanism_family") or "") != fam:
            continue
        out.append(row)
    return out


def paper_account(accounts: dict | None, name: str) -> dict | None:
    if not isinstance(accounts, dict):
        return None
    value = accounts.get(name)
    return value if isinstance(value, dict) else None


def strategy_rows(catalog: dict) -> list[dict]:
    rows = []
    for group in catalog.get("strategies") or []:
        for version in group.get("versions") or []:
            metrics = version.get("metrics") or {}
            rows.append({
                "name": version.get("name") or group.get("name"),
                "version": version.get("version"),
                "state": version.get("state"),
                "verdict": version.get("verdict"),
                "dsr": metrics.get("dsr"),
                "pbo": metrics.get("pbo"),
                "rank_ic": metrics.get("rank_ic"),
                "paper_ready": version.get("paper_ready"),
                "paper_block_reason": version.get("paper_block_reason"),
                "spec_hash": version.get("spec_hash"),
            })
    return rows


def _csv_cell(value: Any) -> Any:
    if isinstance(value, str):
        text = value.replace("\x00", "")
        if text[:1] in ("=", "+", "-", "@", "\t", "\r"):
            return "'" + text
        return text
    if isinstance(value, float) and not math.isfinite(value):
        return ""
    return value


def csv_bytes(resource: str, rows: Iterable[dict]) -> tuple[bytes, int]:
    columns = CSV_COLUMNS.get(resource)
    if columns is None:
        raise ValueError("resource")
    data = list(rows)
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\r\n")
    writer.writerow(columns)
    for row in data:
        writer.writerow([_csv_cell(row.get(col)) for col in columns])
    return ("﻿" + buf.getvalue()).encode("utf-8"), len(data)


def load_selection(panel: str | Path, date: str | None = None) -> dict:
    panel = Path(panel)
    if date:
        if not _DATE_RE.match(date):
            return {"ok": False, "status": "error", "error": "bad_date"}
        candidates = (panel.parent.parent / "selection" / f"{date}.json",
                      # Docker bundle: /app/panel -> /app/selection/<date>.json
                      panel.parent / "selection" / f"{date}.json")
        path = next((p for p in candidates if p.is_file()), candidates[0])
    else:
        path = panel / "selection.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError:
        return {"ok": False, "status": "missing", "error": "selection_missing"}
    except ValueError:
        return {"ok": False, "status": "error", "error": "selection_invalid"}
    return {"ok": True, "status": str(data.get("status") or "ok"),
            "as_of": data.get("as_of"), "catalog": data}


def load_validated3f(panel: str | Path) -> dict:
    path = Path(panel) / "validated3f_selection.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError:
        return {"ok": False, "status": "missing", "error": "selection_missing"}
    except ValueError:
        return {"ok": False, "status": "error", "error": "selection_invalid"}
    return {"ok": True, "status": "ok", "as_of": data.get("as_of"),
            "catalog": data}


def load_forecast(panel: str | Path, horizon: int = 5) -> dict:
    try:
        horizon = int(horizon)
    except (TypeError, ValueError):
        return {"ok": False, "status": "error", "error": "bad_horizon"}
    if horizon not in _HORIZONS:
        return {"ok": False, "status": "error", "error": "bad_horizon"}
    panel = Path(panel)
    roots = (panel.parent.parent / "forecast",
             # Docker bundle: /app/panel -> /app/forecast/*.hN.json
             panel.parent / "forecast")
    candidates = []
    try:
        for root in roots:
            if horizon in (1, 20):
                candidates += list(root.glob(f"*.h{horizon}.json"))
            else:
                candidates += [p for p in root.glob("*.json")
                               if not p.name.endswith((".h1.json",
                                                       ".h20.json"))]
        if horizon == 5:
            candidates.append(panel / "forecast.json")
        candidates = sorted(
            {p for p in candidates if p.exists()},
            key=lambda p: p.stat().st_mtime, reverse=True)
    except OSError:
        candidates = []
    data = None
    path = None
    for candidate in candidates:
        try:
            raw = json.loads(candidate.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        found = raw.get("horizon")
        if found is None and isinstance(raw.get("meta"), dict):
            found = raw["meta"].get("horizon")
        if found not in (None, horizon):
            continue
        data = raw
        path = candidate
        break
    if data is None:
        return {"ok": False, "status": "missing", "error": "forecast_missing"}
    return {"ok": True, "status": str(data.get("status") or "ok"),
            "as_of": data.get("as_of"), "catalog": data,
            "path": path.name}


def load_scorecard(panel: str | Path) -> dict:
    """Forecast maturity per horizon from logs/forecast/scorecard/latest.json.

    Missing or broken file is reported as such; it is never turned into an
    empty "everything is immature" payload.
    """
    root = Path(panel)
    candidates = (
        root.parent.parent / "forecast" / "scorecard" / "latest.json",
        # Docker bundle: /app/panel -> /app/forecast/scorecard/latest.json
        root.parent / "forecast" / "scorecard" / "latest.json",
    )
    path = next((p for p in candidates if p.is_file()), candidates[0])
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError:
        return {"ok": False, "status": "missing", "error": "scorecard_missing"}
    except ValueError:
        return {"ok": False, "status": "error", "error": "scorecard_invalid"}
    if not isinstance(data, dict):
        return {"ok": False, "status": "error", "error": "scorecard_invalid"}
    horizons = data.get("horizons")
    if not isinstance(horizons, dict):
        horizons = {}
    return {"ok": True, "status": "ok", "as_of": data.get("as_of"),
            "horizons": horizons, "catalog": data}


def selection_rows(data: dict, *, top: int = 50) -> list[dict]:
    rows = data.get("rows") or []
    out = []
    for rank, row in enumerate(rows[:max(1, min(int(top), 500))], 1):
        out.append({
            "rank": rank,
            "symbol": row.get("symbol"),
            "name": row.get("name"),
            "score": row.get("score"),
            "close": row.get("close"),
            "industry": row.get("industry"),
        })
    return out


def forecast_rows(data: dict) -> list[dict]:
    out = []
    source = data.get("top") or data.get("rows") or []
    for rank, row in enumerate(source, 1):
        out.append({
            "rank": rank,
            "symbol": row.get("symbol"),
            "name": row.get("name"),
            "direction": row.get("direction"),
            "p_up": row.get("p_up"),
            "q10": row.get("q10"),
            "q50": row.get("q50"),
            "q90": row.get("q90"),
            "confidence": row.get("confidence"),
        })
    return out


def paper_trade_rows(account: dict | None) -> list[dict]:
    if not isinstance(account, dict):
        return []
    out = []
    for row in account.get("trades") or []:
        out.append({
            "date": row.get("executed_at"),
            "symbol": row.get("symbol"),
            "direction": row.get("direction"),
            "quantity": row.get("quantity"),
            "price": row.get("price"),
            "amount": row.get("amount"),
            "total_cost": row.get("total_cost"),
        })
    return out
