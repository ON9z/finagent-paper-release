"""Weekly read-only review of the agent org (C8).

The five-day scorecard (``agent_org_shadow_report.py``) answers "was every
sync clean?"; the weekly review adds the two things a human wants once a week:

* the night audits that the runtime itself wrote (``agent_artifacts``:
  ``MetaAuditReport.ok/findings`` and ``LearningReport.predictions``), one
  entry per trading day in the window;
* the account NAV path (``sim_daily_snapshots`` for the ``agent_paper``
  portfolio), reduced to start/end, cumulative return and max drawdown.

The scorecard is **imported, never re-implemented**: ``build_report`` is called
as-is and its whole result is nested under ``shadow``. This script only adds
the artifact and NAV joins.

Strictly read-only:

* both DBs are opened with ``file:...?mode=ro`` plus ``PRAGMA query_only=ON``
  (a missing file is reported as "missing", never created);
* no network; the calendar is the scorecard's own (injectable in tests);
* a missing table is reported as ``null`` plus a note, never an exception.

Usage::

    python -X utf8 scripts/agent_org_weekly_review.py
    python -X utf8 scripts/agent_org_weekly_review.py --days 5 --end-date 2026-12-05
    python -X utf8 scripts/agent_org_weekly_review.py --json
    python -X utf8 scripts/agent_org_weekly_review.py --no-allow-live-fills

Exit codes: ``0`` when the scorecard window is ok (the full requested window,
>= 5 trading days, every day clean), ``1`` otherwise, ``2`` for an unusable
argument (``--days < 1``, bad ``--end-date``).

``--allow-live-fills`` defaults **on** here (a weekly review often covers a
live window); pass ``--no-allow-live-fills`` for the shadow gate. The shadow
report keeps its own default (off) -- the flag only changes what is handed to
``build_report``.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:  # run-from-anywhere bootstrap
    sys.path.insert(0, str(ROOT))

from scripts import agent_org_shadow_report as shadow_report  # noqa: E402

DEFAULT_CONTROL_DB = shadow_report.DEFAULT_CONTROL_DB
DEFAULT_LOG_DIR = shadow_report.DEFAULT_LOG_DIR
DEFAULT_MARKET_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

ACCOUNT = "agent_paper"

ARTIFACT_TYPES = ("MetaAuditReport", "LearningReport")


# ------------------------------------------------------------------ db ----

def _open_readonly(path: str | Path) -> tuple[sqlite3.Connection | None, str | None]:
    """Open a SQLite DB read-only (``(conn, None)``) or explain why not.

    ``"missing"`` means there is no such file -- this script never creates it.
    ``"unreadable"`` means the file exists but is not a usable SQLite DB (the
    ``sqlite_master`` probe forces that failure at open time instead of
    letting the first read fail).
    """
    p = Path(path)
    if not p.is_file():
        return None, "missing"
    conn = None
    try:
        conn = sqlite3.connect(p.resolve().as_uri() + "?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only=ON")
        conn.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone()
        return conn, None
    except (OSError, sqlite3.Error):
        if conn is not None:
            conn.close()
        return None, "unreadable"


# ------------------------------------------------------------ artifacts ----

def _iso_date(value) -> str | None:
    """``value[:10]`` when it is a real ISO date, else ``None``."""
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value[:10]).isoformat()
    except ValueError:
        return None


def _artifact_date(payload: dict, effect_id, as_of) -> str | None:
    """The artifact's trade date, most authoritative source first.

    ``LearningReport`` carries ``payload["trade_date"]``; every artifact's
    ``effect_id`` is ``<trade_date>:<sync>:<step>:<agent>`` (the message id the
    sidecar mints), which is what ``MetaAuditReport`` has instead. ``as_of`` is
    the wall clock and is only a last resort: a night run that crosses UTC
    midnight would otherwise be attributed to the wrong trading day.
    """
    own = _iso_date(payload.get("trade_date"))
    if own is not None:
        return own
    if isinstance(effect_id, str):
        head = effect_id.split(":", 1)[0]
        from_effect = _iso_date(head)
        if from_effect is not None:
            return from_effect
    return _iso_date(as_of)


def _load_artifacts(control_db: str | Path,
                    window: list[str]) -> tuple[list | None, list | None,
                                                 list[str]]:
    """One ``MetaAuditReport``/``LearningReport`` entry per window day.

    Returns ``(meta_audit, learning, notes)``. Both lists are ``None`` when
    ``agent_artifacts`` is absent (a missing table is not an empty week).
    A day without an artifact is an explicit ``null`` entry -- never silently
    omitted -- and is summarised in one note per type.
    """
    notes: list[str] = []
    conn, status = _open_readonly(control_db)
    if status == "missing":
        # build_report already notes control_db_missing; still say why the
        # artifact lists are null.
        return None, None, ["agent_artifacts_missing"]
    if status == "unreadable":
        return None, None, ["agent_artifacts_unreadable"]
    try:
        if not shadow_report._table_exists(conn, "agent_artifacts"):
            return None, None, ["agent_artifacts_missing"]
        try:
            rows = conn.execute(
                "SELECT artifact_id, effect_id, type, payload_json, as_of,"
                " created_at FROM agent_artifacts"
                " WHERE type IN (?, ?)", ARTIFACT_TYPES).fetchall()
        except sqlite3.Error:
            return None, None, ["agent_artifacts_unreadable"]
    finally:
        conn.close()

    wanted = set(window)
    # date -> (sort_key, row_payload, artifact_id); a later retry for the same
    # (date, type) wins, but its existence is noted instead of hidden.
    latest: dict[str, dict[str, tuple]] = {
        "MetaAuditReport": {}, "LearningReport": {}}
    duplicates: dict[str, set[str]] = {
        "MetaAuditReport": set(), "LearningReport": set()}
    unreadable: dict[str, set[str]] = {
        "MetaAuditReport": set(), "LearningReport": set()}

    for row in rows:
        artifact_type = str(row["type"])
        artifact_id = str(row["artifact_id"])
        try:
            payload = json.loads(row["payload_json"])
        except (TypeError, ValueError):
            payload = None
        if not isinstance(payload, dict):
            # Cannot attribute an unreadable payload; date it from the id if
            # possible so the day is still flagged.
            trade_date = _artifact_date({}, row["effect_id"], row["as_of"])
            if trade_date in wanted:
                unreadable[artifact_type].add(trade_date)
            continue
        trade_date = _artifact_date(payload, row["effect_id"], row["as_of"])
        if trade_date is None or trade_date not in wanted:
            continue
        sort_key = (str(row["as_of"] or ""), str(row["created_at"] or ""),
                    artifact_id)
        bucketed = latest[artifact_type]
        if trade_date in bucketed:
            duplicates[artifact_type].add(trade_date)
            if sort_key <= bucketed[trade_date][0]:
                continue
        bucketed[trade_date] = (sort_key, payload, artifact_id)

    meta_audit = []
    learning = []
    missing_meta: list[str] = []
    missing_learning: list[str] = []
    for trade_date in window:
        meta_row = latest["MetaAuditReport"].get(trade_date)
        if meta_row is None:
            entry_ok, entry_findings = None, None
            missing_meta.append(trade_date)
        else:
            payload = meta_row[1]
            ok = payload.get("ok")
            findings = payload.get("findings")
            entry_ok = ok if isinstance(ok, bool) else None
            entry_findings = findings if isinstance(findings, list) else None
        meta_audit.append({"date": trade_date, "ok": entry_ok,
                           "findings": entry_findings})

        learn_row = latest["LearningReport"].get(trade_date)
        if learn_row is None:
            predictions = None
            missing_learning.append(trade_date)
        else:
            predictions = learn_row[1].get("predictions")
            if not isinstance(predictions, dict):
                predictions = None
        learning.append({"date": trade_date, "predictions": predictions})

    if missing_meta:
        notes.append("meta_audit_missing:" + ",".join(missing_meta))
    if missing_learning:
        notes.append("learning_missing:" + ",".join(missing_learning))
    for artifact_type, key in (("MetaAuditReport", "meta_audit"),
                               ("LearningReport", "learning")):
        if duplicates[artifact_type]:
            notes.append(f"{key}_duplicate:" + ",".join(
                sorted(duplicates[artifact_type])))
        if unreadable[artifact_type]:
            notes.append(f"{key}_payload_unreadable:" + ",".join(
                sorted(unreadable[artifact_type])))
    return meta_audit, learning, notes


# ------------------------------------------------------------------ nav ----

def _max_drawdown(values: list[float]) -> float:
    """Peak-to-trough decline as a positive fraction of the running peak.

    Same convention as ``src/simulation/metrics._compute_max_drawdown``:
    ``max((peak - value) / peak)`` over the series, starting from the first
    value. A monotonically rising series is ``0.0``, not negative.
    """
    if len(values) < 2:
        return 0.0
    peak = values[0]
    worst = 0.0
    for value in values:
        if value > peak:
            peak = value
            continue
        if peak > 0:
            drawdown = (peak - value) / peak
            if drawdown > worst:
                worst = drawdown
    return worst


def _load_nav(market_db: str | Path,
              window: list[str]) -> tuple[dict | None, list[str]]:
    """``{start,end,ret,max_drawdown}`` for ``agent_paper`` over the window.

    The portfolio is resolved by name in ``sim_portfolios``; snapshots are
    bounded to the window dates so an older row cannot move the start. Any
    missing table / portfolio / snapshot is ``None`` plus a note.
    """
    if not window:
        return None, ["nav_no_window"]
    conn, status = _open_readonly(market_db)
    if status == "missing":
        return None, ["market_db_missing"]
    if status == "unreadable":
        return None, ["market_db_unreadable"]
    try:
        if not shadow_report._table_exists(conn, "sim_portfolios"):
            return None, ["sim_portfolios_missing"]
        if not shadow_report._table_exists(conn, "sim_daily_snapshots"):
            return None, ["sim_daily_snapshots_missing"]
        try:
            row = conn.execute(
                "SELECT id FROM sim_portfolios WHERE name=?",
                (ACCOUNT,)).fetchone()
            if row is None:
                return None, ["agent_paper_portfolio_missing"]
            portfolio_id = int(row["id"])
            rows = conn.execute(
                "SELECT date, total_value FROM sim_daily_snapshots"
                " WHERE portfolio_id=? AND date>=? AND date<=?"
                " ORDER BY date",
                (portfolio_id, window[0], window[-1])).fetchall()
        except sqlite3.Error:
            return None, ["nav_unreadable"]
    finally:
        conn.close()

    try:
        values = [float(r["total_value"]) for r in rows]
    except (TypeError, ValueError):
        return None, ["nav_unreadable"]
    if not values:
        return None, ["nav_no_snapshots"]

    notes: list[str] = []
    start, end = values[0], values[-1]
    if start == 0:
        ret = None
        notes.append("nav_start_zero")
    else:
        ret = end / start - 1.0
    if len(values) < 2:
        notes.append("nav_single_point")
    return {"start": start, "end": end, "ret": ret,
            "max_drawdown": _max_drawdown(values)}, notes


# --------------------------------------------------------------- review ----

def build_review(*, control_db: str | Path = DEFAULT_CONTROL_DB,
                 market_db: str | Path = DEFAULT_MARKET_DB,
                 log_dir: str | Path = DEFAULT_LOG_DIR, days: int = 5,
                 end_date: str | None = None, calendar=None,
                 today: date | None = None,
                 allow_live_fills: bool = True) -> dict:
    """Build the weekly review object (the ``--json`` payload)."""
    if days < 1:
        raise ValueError("--days must be >= 1")

    # Reuse, do not re-score: the whole scorecard goes under ``shadow``.
    shadow = shadow_report.build_report(
        control_db=control_db, log_dir=log_dir, days=days,
        end_date=end_date, calendar=calendar, today=today,
        allow_live_fills=allow_live_fills)

    window = list(shadow["window"])
    meta_audit, learning, notes = _load_artifacts(control_db, window)
    nav, nav_notes = _load_nav(market_db, window)
    notes.extend(nav_notes)

    return {
        "window": window,
        "shadow": shadow,
        "meta_audit": meta_audit,
        "learning": learning,
        "nav": nav,
        "notes": notes,
    }


def _render(review: dict) -> str:
    shadow = review["shadow"]
    lines = [
        "date        meta_audit  findings  learning(predictions)  shadow",
    ]
    meta_by_date = {entry["date"]: entry for entry in review["meta_audit"] or []}
    learn_by_date = {entry["date"]: entry
                     for entry in review["learning"] or []}
    shadow_by_date = {day["date"]: day for day in shadow["days"]}
    for trade_date in review["window"]:
        meta = meta_by_date.get(trade_date, {})
        learn = learn_by_date.get(trade_date, {})
        ok = meta.get("ok")
        ok_text = "null" if ok is None else str(ok).lower()
        findings = meta.get("findings")
        n_findings = "null" if findings is None else str(len(findings))
        predictions = learn.get("predictions")
        if predictions is None:
            pred_text = "null"
        else:
            pred_text = (f"events={predictions.get('events')}"
                         f" scored={predictions.get('scored')}"
                         f" brier={predictions.get('brier')}")
        day = shadow_by_date.get(trade_date, {})
        lines.append(f"{trade_date}  {ok_text:<10}  {n_findings:<8}  "
                     f"{pred_text:<22}  {day.get('status', 'null')}")
    nav = review["nav"]
    if nav is None:
        lines.append("nav: null")
    else:
        lines.append(
            f"nav: start={nav['start']:.2f} end={nav['end']:.2f}"
            f" ret={nav['ret']:.6f} max_drawdown={nav['max_drawdown']:.6f}"
            if nav["ret"] is not None else
            f"nav: start={nav['start']:.2f} end={nav['end']:.2f}"
            f" ret=null max_drawdown={nav['max_drawdown']:.6f}")
    lines.append(
        f"clean_days={shadow['clean_days']}/{len(review['window'])}"
        f" (required {shadow['required']})"
        f" ok={str(shadow['ok']).lower()}")
    for note in review["notes"]:
        lines.append(f"note: {note}")
    for note in shadow["notes"]:
        lines.append(f"shadow note: {note}")
    return "\n".join(lines)


# ------------------------------------------------------------------ CLI ----

def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Read-only weekly review of the agent org.")
    parser.add_argument("--control-db", default=None,
                        help=f"control DB (default: {DEFAULT_CONTROL_DB})")
    parser.add_argument("--market-db", default=None,
                        help=f"market DB (default: {DEFAULT_MARKET_DB})")
    parser.add_argument("--log-dir", default=None,
                        help=f"sidecar log dir (default: {DEFAULT_LOG_DIR})")
    parser.add_argument("--days", type=int, default=shadow_report.REQUIRED_CLEAN_DAYS,
                        help="trading days in the window (default: 5)")
    parser.add_argument("--end-date", default=None,
                        help="window end YYYY-MM-DD (default: most recent "
                             "trading day; today + calendar_fallback note "
                             "when the calendar is unavailable)")
    parser.add_argument("--allow-live-fills",
                        action=argparse.BooleanOptionalAction, default=True,
                        help="treat OrderFilled>0 as expected paper execution "
                             "(default: on here; use --no-allow-live-fills "
                             "for the shadow gate)")
    parser.add_argument("--json", action="store_true",
                        help="print one JSON object instead of the table")
    return parser


def main(argv: list[str] | None = None, *, calendar=None,
         today: date | None = None) -> int:
    args = _build_parser().parse_args(argv)

    if args.days < 1:
        print("ERROR: --days must be >= 1", file=sys.stderr)
        return 2

    try:
        review = build_review(
            control_db=args.control_db or DEFAULT_CONTROL_DB,
            market_db=args.market_db or DEFAULT_MARKET_DB,
            log_dir=args.log_dir or DEFAULT_LOG_DIR,
            days=args.days, end_date=args.end_date,
            calendar=calendar, today=today,
            allow_live_fills=args.allow_live_fills)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(review, ensure_ascii=False, indent=2))
    else:
        print(_render(review))
    return 0 if review["shadow"]["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
