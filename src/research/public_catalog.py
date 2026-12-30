# -*- coding: utf-8 -*-
"""Read-only public catalogs for the research beta.

Builds small JSON artifacts from existing facts:

* factor library + factor_registry
* strategy library + research ledger
* paper accounts in the market DB + panel audit summary

Every DB connection is ``mode=ro``. The builder never writes the market DB,
never computes factors, and never fabricates missing values. Catalog output is
sanitized *before* it is written because ``panel_server`` serves ``panel/*.json``
verbatim on loopback.
"""
from __future__ import annotations

import json
import math
import os
import re
import sqlite3
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from src.research import protocol, strategy_library

_PATH_RE = re.compile(
    r"(?:[A-Za-z]:[\\/][^\n\r\"']*|\\\\[^\s\"']+|(?<![\w])/(?:Users|home|tmp|var)/[^\s\"']*)"
)
_DROP_KEYS = {"secret", "token", "password", "api_key", "authorization"}
_MAX_TEXT = 600


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _today() -> str:
    return date.today().isoformat()


def _clean(value: Any) -> Any:
    if isinstance(value, str):
        text = value.replace("\x00", "")
        text = _PATH_RE.sub("<redacted-path>", text)
        return text[:_MAX_TEXT]
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if str(key).lower() in _DROP_KEYS:
                continue
            out[str(key)] = _clean(item)
        return out
    if isinstance(value, (list, tuple)):
        return [_clean(item) for item in value]
    return value


def _json_obj(raw: Any) -> dict:
    if not raw:
        return {}
    try:
        obj = json.loads(raw)
    except (TypeError, ValueError):
        return {"_parse_error": "invalid_json"}
    return obj if isinstance(obj, dict) else {"_parse_error": "not_object"}


def _read_json(path: Path) -> dict:
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return obj if isinstance(obj, dict) else {}


def _connect_ro(path: Path | str) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{Path(path)}?mode=ro", uri=True)


def _market_db(market_db: str | Path | None) -> Path:
    return Path(market_db) if market_db is not None else protocol.default_db_path()


def _research_root(library_root: str | Path | None) -> Path:
    return Path(library_root) if library_root is not None else protocol.research_dir()


def _ledger_db(ledger_db: str | Path | None, root: Path) -> Path:
    return Path(ledger_db) if ledger_db is not None else root / "ledger.db"


def _paper_daily(panel: Path) -> tuple[str, dict]:
    """Latest paper_daily record (panel is <research>/panel)."""
    daily = panel.parent / "paper_daily"
    try:
        files = sorted(daily.glob("*.json"))
    except OSError:
        return "", {}
    if not files:
        return "", {}
    latest = files[-1]
    return latest.stem, _read_json(latest)


def _paper_status(panel: Path) -> tuple[str, str, dict]:
    day, payload = _paper_daily(panel)
    if not payload:
        return "pending", day, {}
    ran = payload.get("ran") or []
    skipped = payload.get("skipped") or []
    if ran:
        return "filled", day, payload
    if skipped:
        return "skipped", day, payload
    return "pending", day, payload


def build_factor_catalog(*, market_db: str | Path | None = None) -> dict:
    """Union of the 61-factor library and the 63-row registry."""
    generated = _now()
    try:
        from src.agent import factor_library

        library = {f["name"]: f for f in factor_library.list_factors()}
    except Exception as exc:  # noqa: BLE001 - catalog must report, not crash
        return {"generated_at": generated, "as_of": _today(),
                "status": "error", "reason": type(exc).__name__,
                "count": 0, "live_count": 0, "factors": []}

    registry: dict[str, dict] = {}
    registry_error = None
    try:
        conn = _connect_ro(_market_db(market_db))
        try:
            rows = conn.execute(
                "SELECT factor, state, since, note, updated_at"
                " FROM factor_registry ORDER BY factor").fetchall()
            registry = {
                str(row[0]): {"state": row[1], "since": row[2],
                              "note": row[3], "updated_at": row[4]}
                for row in rows
            }
        finally:
            conn.close()
    except sqlite3.Error as exc:
        registry_error = type(exc).__name__

    names = sorted(set(library) | set(registry))
    factors = []
    for name in names:
        lib = library.get(name, {})
        reg = registry.get(name, {})
        factors.append({
            "name": name,
            "description": lib.get("description", ""),
            "direction": lib.get("direction"),
            "unit": lib.get("unit"),
            "inputs": lib.get("inputs"),
            "params": lib.get("params"),
            "available_since": lib.get("available_since"),
            "in_library": name in library,
            "in_registry": name in registry,
            "state": reg.get("state"),
            "state_since": reg.get("since"),
            "note": reg.get("note"),
        })
    live = sum(1 for f in factors if f.get("state") == "live")
    out = {
        "generated_at": generated,
        "as_of": max((str(r.get("updated_at") or "") for r in registry.values()),
                     default=_today()) or _today(),
        "status": "ok" if registry_error is None else "partial",
        "count": len(factors),
        "live_count": live,
        "states": {
            state: sum(1 for f in factors if f.get("state") == state)
            for state in sorted({str(f.get("state")) for f in factors
                                 if f.get("state")})
        },
        "factors": factors,
    }
    if registry_error:
        out["reason"] = f"registry_{registry_error}"
    return out


def _flag_names(flags: Any) -> list[str]:
    out: list[str] = []
    for flag in flags or []:
        text = str(flag).split(":", 1)[0]
        if text not in out:
            out.append(text)
    return out


def _clean_audit(payload: dict) -> dict:
    out = dict(payload or {})
    if "flags" in out:
        out["flags"] = _flag_names(out.get("flags"))
    out.pop("error", None)
    return out


def _paper_ready(name: str, version: int, is_latest: bool, state: str,
                 paper_day: str, paper_payload: dict) -> tuple[bool, str | None]:
    if not is_latest:
        return False, "not_latest_version"
    if state != "validated":
        return False, f"state_{state}"
    mismatched = False
    for item in paper_payload.get("skipped") or []:
        if (item.get("name") == name and int(item.get("version") or 0) == version
                and item.get("reason") == "protocol_hash_mismatch"):
            mismatched = True
            break
    if mismatched:
        return False, "protocol_hash_mismatch"
    return True, None


def build_strategy_catalog(*, library_root: str | Path | None = None,
                           ledger_db: str | Path | None = None,
                           panel: str | Path | None = None) -> dict:
    generated = _now()
    root = _research_root(library_root)
    db = _ledger_db(ledger_db, root)
    panel_path = Path(panel) if panel is not None else root / "panel"
    paper_day, paper_payload = _paper_daily(panel_path)
    try:
        names = strategy_library.names(root=root)
    except Exception as exc:  # noqa: BLE001
        return {"generated_at": generated, "as_of": paper_day or _today(),
                "status": "error", "reason": type(exc).__name__,
                "count": 0, "strategies": []}

    strategies = []
    total = 0
    for name in names:
        try:
            entries = strategy_library.versions(name, root=root)
        except Exception as exc:  # noqa: BLE001
            strategies.append({"name": name, "latest_version": None,
                               "versions": [], "error": type(exc).__name__})
            continue
        latest_version = entries[-1]["version"] if entries else None
        versions_out = []
        for entry in entries:
            total += 1
            version = int(entry["version"])
            try:
                st = strategy_library.status(name, version, root=root,
                                             db_path=db)
            except Exception as exc:  # noqa: BLE001
                st = {"state": "error", "reason": type(exc).__name__}
            detail = None
            try:
                detail = strategy_library.ledger_detail(entry, db_path=db)
            except Exception:  # noqa: BLE001
                detail = None
            spec_ok = False
            spec_error = None
            spec = None
            try:
                spec = strategy_library.load_spec(name, version, root=root)
                spec_ok = True
            except Exception as exc:  # noqa: BLE001
                spec_error = type(exc).__name__
            state = str(st.get("state") or "unknown")
            ready, block = _paper_ready(
                name, version, version == latest_version, state,
                paper_day, paper_payload)
            versions_out.append({
                "name": name,
                "version": version,
                "latest": version == latest_version,
                "spec_hash": entry.get("spec_hash"),
                "protocol_id": entry.get("protocol_id"),
                "data_start": entry.get("data_start"),
                "data_end": entry.get("data_end"),
                "state": state,
                "reason": st.get("reason"),
                "verdict": (detail or {}).get("verdict"),
                "metrics": _json_obj((detail or {}).get("metrics_json")),
                "gates": _json_obj((detail or {}).get("gate_margins_json")),
                "created_at": (detail or {}).get("created_at"),
                "spec_present": spec_ok,
                "spec_error": spec_error,
                "spec": spec,
                "equity_curve": "not_stored",
                "paper_ready": ready,
                "paper_block_reason": block,
            })
        strategies.append({"name": name, "latest_version": latest_version,
                           "versions": versions_out})
    return {
        "generated_at": generated,
        "as_of": paper_day or _today(),
        "status": "ok",
        "count": total,
        "paper_day": paper_day,
        "strategies": strategies,
    }


def build_experiment_catalog(*, ledger_db: str | Path | None = None,
                             limit: int = 500) -> dict:
    generated = _now()
    root = _research_root(None)
    db = _ledger_db(ledger_db, root)
    if not Path(db).exists():
        return {"generated_at": generated, "as_of": _today(),
                "status": "missing", "reason": "ledger_missing",
                "count": 0, "experiments": []}
    try:
        conn = _connect_ro(db)
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(
                "SELECT experiment_id, protocol_id, data_start, data_end,"
                " mechanism_family, metrics_json, gate_margins_json, verdict,"
                " duration_s, rss_peak_mb, created_at"
                " FROM research_experiments ORDER BY created_at DESC"
                " LIMIT ?", (max(1, min(int(limit), 500)),)).fetchall()
        finally:
            conn.close()
    except sqlite3.Error as exc:
        return {"generated_at": generated, "as_of": _today(),
                "status": "error", "reason": type(exc).__name__,
                "count": 0, "experiments": []}
    experiments = [{
        "experiment_id": row["experiment_id"],
        "protocol_id": row["protocol_id"],
        "data_start": row["data_start"],
        "data_end": row["data_end"],
        "mechanism_family": row["mechanism_family"],
        "verdict": row["verdict"],
        "metrics": _json_obj(row["metrics_json"]),
        "gates": _json_obj(row["gate_margins_json"]),
        "created_at": row["created_at"],
        "duration_s": row["duration_s"],
        "rss_peak_mb": row["rss_peak_mb"],
    } for row in rows]
    return {
        "generated_at": generated,
        "as_of": max((str(e.get("created_at") or "") for e in experiments),
                     default=_today()) or _today(),
        "status": "ok",
        "count": len(experiments),
        "experiments": experiments,
    }


def _account_rows(conn: sqlite3.Connection, table: str, portfolio_id: int,
                  limit: int) -> list[dict]:
    rows = conn.execute(
        f"SELECT * FROM {table} WHERE portfolio_id=?"
        f" ORDER BY id DESC LIMIT ?", (portfolio_id, limit)).fetchall()
    return [dict(row) for row in rows]


def build_paper_catalog(*, market_db: str | Path | None = None,
                        panel: str | Path | None = None) -> dict:
    generated = _now()
    panel_path = Path(panel) if panel is not None else (
        protocol.research_dir() / "panel")
    panel_paper = _read_json(panel_path / "paper_accounts.json")
    paper_status, paper_day, paper_payload = _paper_status(panel_path)
    db = _market_db(market_db)
    try:
        conn = _connect_ro(db)
        conn.row_factory = sqlite3.Row
        try:
            portfolios = conn.execute(
                "SELECT id, name, initial_capital, cash, created_at, is_active"
                " FROM sim_portfolios ORDER BY id").fetchall()
            accounts = {}
            for pf in portfolios:
                pid = int(pf["id"])
                name = str(pf["name"])
                positions = [{
                    k: p.get(k) for k in (
                        "symbol", "total_qty", "available_qty", "avg_cost",
                        "current_price", "market_value", "unrealized_pnl",
                        "realized_pnl", "holding_days")
                } for p in _account_rows(conn, "sim_positions", pid, 100)]
                trades = [{
                    k: t.get(k) for k in (
                        "executed_at", "symbol", "direction", "quantity",
                        "price", "amount", "total_cost")
                } for t in _account_rows(conn, "sim_trades", pid, 100)]
                snaps = [{
                    k: s.get(k) for k in (
                        "date", "total_value", "cash", "positions_value",
                        "daily_pnl", "cumulative_pnl", "num_positions")
                } for s in _account_rows(conn, "sim_daily_snapshots", pid, 60)]
                latest_snap = snaps[0] if snaps else None
                audit = (panel_paper.get("accounts") or {}).get(name) or {}
                risk = _clean_audit(audit.get("risk") or {})
                accounts[name] = {
                    "id": pid,
                    "initial_capital": pf["initial_capital"],
                    "cash": pf["cash"],
                    "created_at": pf["created_at"],
                    "is_active": pf["is_active"],
                    "as_of": (latest_snap or {}).get("date"),
                    "prices_as_of": (latest_snap or {}).get("date"),
                    "nav": risk.get("nav") or (latest_snap or {}).get(
                        "total_value"),
                    "risk": risk,
                    "tca": _clean_audit(audit.get("tca") or {}),
                    "attribution": _clean_audit(
                        audit.get("attribution") or {}),
                    "positions": positions,
                    "trades": trades,
                    "snapshots": snaps,
                    "counts": {"positions": len(positions),
                               "trades": len(trades),
                               "snapshots": len(snaps)},
                }
        finally:
            conn.close()
    except sqlite3.Error as exc:
        return {"generated_at": generated, "as_of": paper_day or _today(),
                "status": "error", "reason": type(exc).__name__,
                "paper_status": paper_status, "paper_day": paper_day,
                "count": 0, "accounts": {}}
    as_of = max((str(a.get("as_of") or "") for a in accounts.values()),
                default="") or paper_day or _today()
    return {
        "generated_at": generated,
        "as_of": as_of,
        "status": "ok",
        "paper_status": paper_status,
        "paper_day": paper_day,
        "paper_ran": len(paper_payload.get("ran") or []),
        "paper_skipped": len(paper_payload.get("skipped") or []),
        "count": len(accounts),
        "accounts": accounts,
    }


def _atomic_write(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(_clean(payload), ensure_ascii=False, sort_keys=True,
                      default=str) + "\n"
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp",
                               dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def build_factor_usage(*, library_root: str | Path | None = None) -> dict:
    """factor -> [strategy version/weight/transform] from registered specs."""
    generated = _now()
    root = _research_root(library_root)
    factors: dict[str, list[dict]] = {}
    try:
        names = strategy_library.names(root=root)
    except Exception as exc:  # noqa: BLE001
        return {"generated_at": generated, "status": "error",
                "reason": type(exc).__name__, "count": 0, "factors": {}}
    for name in names:
        try:
            entries = strategy_library.versions(name, root=root)
        except Exception:  # noqa: BLE001
            continue
        for entry in entries:
            try:
                spec = strategy_library.load_spec(
                    name, int(entry["version"]), root=root)
            except Exception:  # noqa: BLE001
                continue
            score = spec.get("score") or {}
            if "code_hash" in score:
                continue
            for term in score.get("terms") or []:
                factor = str(term.get("factor") or "")
                if not factor:
                    continue
                factors.setdefault(factor, []).append({
                    "name": name, "version": int(entry["version"]),
                    "weight": term.get("weight"),
                    "transform": term.get("transform") or "z",
                })
    for items in factors.values():
        items.sort(key=lambda x: (x["name"], -x["version"]))
    return {"generated_at": generated, "status": "ok",
            "count": len(factors), "factors": factors}


def build_stock_names(*, market_db: str | Path | None = None) -> dict:
    """code -> display name. Derived lookup only; never prices or holdings."""
    generated = _now()
    db = _market_db(market_db)
    try:
        conn = _connect_ro(db)
        try:
            rows = conn.execute(
                "SELECT code, name FROM stocks WHERE code IS NOT NULL"
                " ORDER BY code").fetchall()
        finally:
            conn.close()
    except sqlite3.Error as exc:
        return {"generated_at": generated, "as_of": _today(),
                "status": "error", "reason": type(exc).__name__,
                "count": 0, "names": {}}
    names = {}
    for code, name in rows:
        code = str(code)
        text = str(name or "").strip()
        if code and text:
            names[code] = text
    return {"generated_at": generated, "as_of": _today(),
            "status": "ok", "count": len(names), "names": names}


def build_all(*, panel: str | Path,
              library_root: str | Path | None = None,
              ledger_db: str | Path | None = None,
              market_db: str | Path | None = None) -> dict:
    panel_path = Path(panel)
    panel_path.mkdir(parents=True, exist_ok=True)
    root = _research_root(library_root)
    db = _ledger_db(ledger_db, root)
    builders = {
        "factor_catalog.json": lambda: build_factor_catalog(
            market_db=market_db),
        "strategy_catalog.json": lambda: build_strategy_catalog(
            library_root=root, ledger_db=db, panel=panel_path),
        "experiment_catalog.json": lambda: build_experiment_catalog(
            ledger_db=db),
        "paper_catalog.json": lambda: build_paper_catalog(
            market_db=market_db, panel=panel_path),
        "stock_names.json": lambda: build_stock_names(market_db=market_db),
        "factor_usage.json": lambda: build_factor_usage(library_root=root),
    }
    summary = {}
    payloads = {}
    for filename, builder in builders.items():
        try:
            payloads[filename] = builder()
        except Exception as exc:  # noqa: BLE001
            payloads[filename] = {
                "generated_at": _now(), "as_of": _today(),
                "status": "error", "reason": type(exc).__name__,
                "count": 0,
            }
        summary[filename] = {
            "status": payloads[filename].get("status"),
            "count": payloads[filename].get("count", 0),
            "generated_at": payloads[filename].get("generated_at"),
        }
    for filename, payload in payloads.items():
        _atomic_write(panel_path / filename, payload)
    return summary
