"""Five-day shadow scorecard for the agent org (read-only).

The O3 stop condition is "five trading days, five syncs each, every day
``clean``". The sidecar writes one JSON line per sync into
``logs/agent_org/FinAgent_Org_<Task>.log`` and the control DB holds the
agenda, order/prediction events and dead letters. This script joins the two
into one scorecard row per ``(date, sync)``, one verdict per date, and a final
``clean_days=N/M``.

It is strictly read-only:

* the control DB is opened with ``file:...?mode=ro`` (a missing file is
  reported as "no tables", never created);
* the logs are only read;
* no network, no org-runtime import -- ``sqlite3`` plus
  ``src.utils.calendar.TradingCalendar`` only.

Usage::

    python -X utf8 scripts/agent_org_shadow_report.py
    python -X utf8 scripts/agent_org_shadow_report.py --days 5 --end-date 2026-12-05
    python -X utf8 scripts/agent_org_shadow_report.py --json
    python -X utf8 scripts/agent_org_shadow_report.py --allow-live-fills

Exit codes: ``0`` when the whole window (>= 5 trading days) is clean, ``1``
otherwise, ``2`` for an unusable argument (``--days < 1``, bad ``--end-date``).

``--allow-live-fills`` (default off) is for a window that ran the sidecar with
``--live``: ``OrderFilled > 0`` is the expected paper execution there, so it no
longer makes a sync/day unclean. The fill is still counted and shown in
``orders``/``orders_filled`` and in the row's ``reasons`` (as a non-blocking
``orders_filled``), so the evidence is not erased -- only the verdict changes.
Keep it off for the five clean **shadow** days that gate activation.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:  # run-from-anywhere bootstrap
    sys.path.insert(0, str(ROOT))

SYNCS = ("preopen", "midday", "decision", "close", "night")

# One scheduled task / one append-only log file per sync.
TASK_BY_SYNC = {
    "preopen": "FinAgent_Org_PreOpen",
    "midday": "FinAgent_Org_Midday",
    "decision": "FinAgent_Org_Decision",
    "close": "FinAgent_Org_Close",
    "night": "FinAgent_Org_Night",
}

REQUIRED_CLEAN_DAYS = 5
ACCOUNT = "agent_paper"

DEFAULT_CONTROL_DB = r"<EXCLUDED_DATA_ROOT>\database\agent_events.db"
DEFAULT_LOG_DIR = ROOT / "logs" / "agent_org"

# Reasons that block a ``clean`` verdict. ``log_missing`` is deliberately NOT
# here: an absent log is reported, but a missing log does not by itself turn a
# day unclean (the contract says so explicitly).
NON_BLOCKING_REASONS = frozenset({"log_missing"})

RISK_MAP = {"NORMAL": "normal", "REDUCE_ONLY": "reduce_only", "HALT_ALL": "halt_all"}

# Scan bound when walking back for trading days. Generous enough for a long
# holiday block, bounded so a calendar that answers False forever cannot hang.
_MIN_SCAN_DAYS = 366


# ------------------------------------------------------------------ db ----

def _open_control_db(path: str | Path) -> tuple[sqlite3.Connection | None, str | None]:
    """Open the control DB read-only.

    Returns ``(conn, status)`` where ``status`` is ``None`` (opened),
    ``"missing"`` (no such file -- never created by this script) or
    ``"unreadable"`` (exists but is not a usable SQLite DB). ``sqlite3.connect``
    alone would *create* a missing file and opens lazily, so a garbage file
    only fails on the first read -- the ``sqlite_master`` probe forces that
    failure at open time.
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


def _table_exists(conn: sqlite3.Connection | None, name: str) -> bool:
    if conn is None:
        return False
    try:
        row = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (name,)).fetchone()
        return row is not None
    except sqlite3.Error:
        return False


# -------------------------------------------------------------- calendar ----

class WeekdayCalendar:
    """Last-resort calendar: Mon-Fri only, no holiday exclusion.

    Mirrors ``TradingCalendar``'s own fallback so the report can still build a
    window when the real calendar cannot be loaded at all.
    """

    is_fallback = True

    def is_trading_day(self, d: date) -> bool:
        return d.weekday() < 5


def _calendar_cache_path() -> Path | None:
    """The trading-calendar cache path, or ``None`` if the module is unusable."""
    try:
        from src.utils.calendar import CALENDAR_CACHE_FILE
        return Path(CALENDAR_CACHE_FILE)
    except Exception:
        return None


def _load_calendar() -> tuple[object, list[str]]:
    """Load the production calendar, or the weekday fallback plus a note.

    Constructing ``TradingCalendar`` is cheap, but ``load()`` on a missing
    cache falls through to an akshare request with a 5-second timeout. When
    the cache file is absent there is nothing useful to wait for, so the
    weekday fallback is used without constructing the calendar at all.
    """
    cache = _calendar_cache_path()
    if cache is None or not cache.is_file():
        return WeekdayCalendar(), ["calendar_fallback"]
    try:
        from src.utils.calendar import TradingCalendar
        cal = TradingCalendar()
        cal.load()
    except Exception:  # import/load/network failure all mean "unavailable"
        return WeekdayCalendar(), ["calendar_fallback"]
    notes = ["calendar_fallback"] if getattr(cal, "is_fallback", False) else []
    return cal, notes


def _most_recent_trading_day(calendar, today: date) -> date:
    """The calendar's most recent trading day on/before ``today``.

    Prefers ``most_recent_trading_day()`` but does not require it: an injected
    test calendar may only implement ``is_trading_day``.
    """
    fn = getattr(calendar, "most_recent_trading_day", None)
    if callable(fn):
        try:
            return fn()
        except Exception:
            pass
    d = today
    for _ in range(_MIN_SCAN_DAYS):
        try:
            if calendar.is_trading_day(d):
                return d
        except Exception:
            break
        d -= timedelta(days=1)
    return today


def build_window(calendar, end: date, days: int) -> tuple[list[date], list[str]]:
    """The last ``days`` trading days ending at ``end`` (inclusive), ascending.

    A short result (calendar range exhausted, or a calendar that answers False
    everywhere) is explicit in the returned notes, never silently padded.
    """
    found: list[date] = []
    d = end
    limit = max(_MIN_SCAN_DAYS, days * 7 + 31)
    scanned = 0
    while len(found) < days and scanned < limit:
        try:
            trading = bool(calendar.is_trading_day(d))
        except Exception:
            break
        if trading:
            found.append(d)
        d -= timedelta(days=1)
        scanned += 1
    found.reverse()
    notes: list[str] = []
    if len(found) < days:
        notes.append(
            f"window_short: found {len(found)} of {days} trading days "
            f"ending {end.isoformat()}")
    if not found:
        notes.append("window_empty: no trading day found in the scan range")
    return found, notes


# ------------------------------------------------------------- log lines ----

def _read_log_lines(path: Path) -> list[str]:
    """Non-empty, stripped physical lines of a log file (oldest first)."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except (OSError, ValueError):
        return []
    out = []
    for raw in text.splitlines():
        line = raw.strip().lstrip("\ufeff")
        if line:
            out.append(line)
    return out


def _parse_line(line: str) -> dict | None:
    try:
        obj = json.loads(line)
    except (TypeError, ValueError):
        return None
    return obj if isinstance(obj, dict) else None


def read_log_clean(log_dir: str | Path, sync: str, trade_date: str) -> bool | None:
    """The last verdict for ``(date, sync)`` from this task's log file.

    The log is append-only **across days**, so the newest matching line wins:
    a line naming a different ``date``/``sync`` is skipped. Lines that cannot
    be attributed (no ``date`` key -- e.g. a fatal one-liner) are only used if
    no dated verdict exists, so a crash on a later day cannot shadow an earlier
    day's recorded verdict.

    A final physical line that does not parse means the writer died mid-line.
    If the newest dated line for this sync names the requested date, that
    incomplete append may be a newer re-run for the same day, so the older
    complete line is not trusted either: ``None``. (A truncated tail naming a
    *later* date leaves the requested date's verdict intact.)

    A final line that parses to JSON with ``"ok": false`` and no boolean
    ``clean`` (the sidecar's fatal one-liner) is a **failed** re-run, not
    noise: the same-dated verdict becomes ``False`` instead of being skipped.
    A missing file, no matching line, or a matching line without a boolean
    ``clean`` all return ``None``.
    """
    path = Path(log_dir) / f"{TASK_BY_SYNC[sync]}.log"
    if not path.is_file():
        return None

    lines = _read_log_lines(path)
    if not lines:
        return None
    tail_obj = _parse_line(lines[-1])
    tail_broken = tail_obj is None
    tail_failed = (isinstance(tail_obj, dict)
                   and tail_obj.get("ok") is False
                   and not isinstance(tail_obj.get("clean"), bool))
    parsed = [obj for obj in (_parse_line(line) for line in lines)
              if obj is not None]

    # The newest dated line for this sync (any trade date).
    newest_dated: str | None = None
    for obj in reversed(parsed):
        if "date" not in obj:
            continue
        if "sync" in obj and str(obj.get("sync")) != sync:
            continue
        newest_dated = str(obj.get("date"))
        break

    for obj in reversed(parsed):
        if "date" not in obj or str(obj.get("date")) != trade_date:
            continue
        if "sync" in obj and str(obj.get("sync")) != sync:
            continue
        if tail_broken and newest_dated == trade_date:
            return None
        if tail_failed and newest_dated == trade_date:
            # The failed re-run's fatal line follows this verdict in the log,
            # so the run did not finish clean even if the older line says so.
            return False
        clean = obj.get("clean")
        return clean if isinstance(clean, bool) else None

    # No dated verdict: an unattributable line is the only evidence there is.
    for obj in reversed(parsed):
        if "date" in obj:
            continue
        if "sync" in obj and str(obj.get("sync")) != sync:
            continue
        clean = obj.get("clean")
        if isinstance(clean, bool):
            return clean
    return None


# --------------------------------------------------------------- counts ----

def _agenda_counts(conn: sqlite3.Connection | None, trade_date: str,
                   sync: str) -> dict:
    out = {"rows": 0, "done": 0, "failed": 0, "pending": 0}
    if not _table_exists(conn, "org_agenda"):
        return out
    try:
        rows = conn.execute(
            "SELECT status, COUNT(*) FROM org_agenda"
            " WHERE trade_date=? AND sync=? GROUP BY status",
            (trade_date, sync)).fetchall()
    except sqlite3.Error:
        return out
    for status, n in rows:
        n = int(n or 0)
        out["rows"] += n
        key = str(status or "").strip().lower()
        if key == "done":
            out["done"] += n
        elif key == "failed":
            out["failed"] += n
        else:
            # Any non-terminal status (pending/running/unknown) blocks clean:
            # an unrecognised status must not be read as success.
            out["pending"] += n
    return out


def _event_counts(conn: sqlite3.Connection | None, trade_date: str, sync: str,
                  event_types: tuple[str, ...]) -> dict[str, int]:
    counts = {name: 0 for name in event_types}
    if not _table_exists(conn, "agent_events"):
        return counts
    # C7b: a decision-sync order may cite the exit decision
    # (``"{date}:exit:{symbol}"``) instead of the sync key. The predicate is
    # shared with the sidecar so the two copies cannot drift; the import is
    # local so a read-only scorecard run loads the sidecar only when it scores
    # orders. No cycle: the sidecar imports this module lazily inside a
    # function, never at module import time.
    from scripts.agent_org_daily import _order_decision_prefixes

    prefixes = _order_decision_prefixes(trade_date, sync)
    clause = " OR ".join("substr(decision_id, 1, ?)=?" for _ in prefixes)
    params = [*event_types,
              *(value for prefix in prefixes for value in (len(prefix), prefix))]
    placeholders = ",".join("?" for _ in event_types)
    try:
        rows = conn.execute(
            "SELECT event_type, COUNT(*) FROM agent_events"
            f" WHERE event_type IN ({placeholders})"
            f"   AND ({clause})"
            " GROUP BY event_type",
            params).fetchall()
    except sqlite3.Error:
        return counts
    for name, n in rows:
        if name in counts:
            counts[str(name)] = int(n or 0)
    return counts


def _orders(conn: sqlite3.Connection | None, trade_date: str, sync: str) -> dict:
    counts = _event_counts(conn, trade_date, sync,
                           ("OrderSubmitted", "OrderFilled"))
    return {"submitted": counts["OrderSubmitted"],
            "filled": counts["OrderFilled"]}


def _prediction_id(decision_id: str | None, payload: dict) -> str | None:
    """The ledger-wide prediction key ``f"{decision_id}:h{horizon_days}"``."""
    horizon = payload.get("horizon_days")
    did = decision_id or payload.get("decision_id")
    if not did or horizon is None:
        return None
    return f"{did}:h{horizon}"


def _predictions(conn: sqlite3.Connection | None, trade_date: str) -> dict:
    """Predictions emitted on ``trade_date`` and how many of them are scored.

    Counted by the payload's ``entry_date`` across **all** syncs of that date,
    not by a ``decision_id`` prefix: a preopen/night proposal carries a
    ``dec-<uuid>`` id that encodes no sync, and a prefix rule misses it. A
    ``PredictionScored`` event is attributed to the date its prediction was
    emitted (via the scored payload's ``prediction_id``/``decision_id``), not
    to the night that happened to score it. Both sides are distinct prediction
    ids, so a crash-retry cannot double count, and ``scored <= emitted``.
    """
    out = {"emitted": 0, "scored": 0}
    if not _table_exists(conn, "agent_events"):
        return out
    try:
        rows = conn.execute(
            "SELECT event_type, decision_id, payload_json FROM agent_events"
            " WHERE event_type IN ('Prediction','PredictionScored')"
            " ORDER BY event_id").fetchall()
    except sqlite3.Error:
        return out

    origin: dict[str, str] = {}
    for event_type, decision_id, payload_json in rows:
        if event_type != "Prediction":
            continue
        try:
            payload = json.loads(payload_json)
        except (TypeError, ValueError):
            continue
        if not isinstance(payload, dict):
            continue
        entry = str(payload.get("entry_date") or "")[:10]
        prediction_id = _prediction_id(decision_id, payload)
        if not entry or prediction_id is None:
            continue
        origin.setdefault(prediction_id, entry)

    emitted = {pid for pid, entry in origin.items() if entry == trade_date}
    scored: set[str] = set()
    for event_type, decision_id, payload_json in rows:
        if event_type != "PredictionScored":
            continue
        try:
            payload = json.loads(payload_json)
        except (TypeError, ValueError):
            continue
        if not isinstance(payload, dict):
            continue
        prediction_id = payload.get("prediction_id") or _prediction_id(
            payload.get("decision_id") or decision_id, payload)
        if not prediction_id:
            continue
        entry = origin.get(prediction_id) or str(
            payload.get("entry_date") or "")[:10]
        if entry == trade_date:
            scored.add(prediction_id)
    return {"emitted": len(emitted), "scored": len(scored & emitted)}


def _dead_letters(conn: sqlite3.Connection | None, trade_date: str) -> int:
    """Dead letters for the whole trade date (the table has no sync column).

    The runbook already defines this as a cross-sync, per-date total, so every
    sync row of that date reports the same number. A missing table is ``0``.
    """
    if not (_table_exists(conn, "agent_messages")
            and _table_exists(conn, "agent_message_state")):
        return 0
    try:
        row = conn.execute(
            "SELECT COUNT(*) FROM agent_messages m"
            " JOIN agent_message_state s ON s.message_id=m.message_id"
            " WHERE m.trade_date=? AND s.status='failed'",
            (trade_date,)).fetchone()
    except sqlite3.Error:
        return 0
    return int(row[0] or 0) if row else 0


def _alerts_sent(conn: sqlite3.Connection | None, trade_date: str) -> int:
    """Alerts recorded for the trade date (date-level; ``0`` when absent)."""
    if not _table_exists(conn, "agent_alerts_sent"):
        return 0
    try:
        row = conn.execute(
            "SELECT COUNT(*) FROM agent_alerts_sent WHERE trade_date=?",
            (trade_date,)).fetchone()
    except sqlite3.Error:
        return 0
    return int(row[0] or 0) if row else 0


def _risk_state(conn: sqlite3.Connection | None, trade_date: str) -> str:
    """Account risk state as of the end of ``trade_date``.

    ``agent_risk_state`` holds only the *current* state, so the history is
    replayed from ``RiskStateChanged`` events with an event date <= the trade
    date (append-only ledger). With no persisted state at all the runtime
    default is NORMAL; an unreadable DB is ``unknown`` (fail closed, never
    silently "normal").
    """
    if conn is None:
        return "unknown"
    has_events = _table_exists(conn, "agent_events")
    has_state = _table_exists(conn, "agent_risk_state")
    if not has_events and not has_state:
        # Nothing in this DB persists a risk state: the runtime default applies.
        return "normal"

    if has_events:
        try:
            rows = conn.execute(
                "SELECT payload_json FROM agent_events"
                " WHERE event_type='RiskStateChanged' AND substr(ts, 1, 10)<=?"
                " ORDER BY event_id DESC",
                (trade_date,)).fetchall()
        except sqlite3.Error:
            rows = []
        for (payload_json,) in rows:
            try:
                payload = json.loads(payload_json)
            except (TypeError, ValueError):
                continue
            if not isinstance(payload, dict):
                continue
            if str(payload.get("account", ACCOUNT)) != ACCOUNT:
                continue
            raw = str(payload.get("state", "")).upper()
            if raw in RISK_MAP:
                return RISK_MAP[raw]
            # An explicit but unrecognised state (e.g. "PAUSED") is never
            # silently "normal": that is exactly how a degraded account would
            # read green. Fail closed and let the caller see "unknown".
            return "unknown"

    if has_state:
        try:
            row = conn.execute(
                "SELECT state, changed_at FROM agent_risk_state WHERE account=?",
                (ACCOUNT,)).fetchone()
        except sqlite3.Error:
            return "unknown"
        if row is not None:
            changed = str(row["changed_at"] or "")[:10]
            # A state transition after this trade date must not leak backwards.
            if changed and changed <= trade_date:
                return RISK_MAP.get(str(row["state"] or "").upper(), "unknown")
    return "normal"


# ------------------------------------------------------------- scorecard ----

def _blocking(reason: str) -> bool:
    return reason not in NON_BLOCKING_REASONS


def _sync_row(conn: sqlite3.Connection | None, *, trade_date: str, sync: str,
              log_dir: str | Path, risk_state: str, dead_letters: int,
              alerts_sent: int, predictions: dict,
              allow_live_fills: bool = False) -> dict:
    agenda = _agenda_counts(conn, trade_date, sync)
    orders = _orders(conn, trade_date, sync)
    log_clean = read_log_clean(log_dir, sync, trade_date)

    reasons: list[str] = []
    if agenda["failed"] > 0:
        reasons.append("agenda_failed")
    if agenda["pending"] > 0:
        reasons.append("agenda_pending")
    if orders["filled"] > 0:
        # Still recorded even when allowed; the flag only stops it blocking.
        reasons.append("orders_filled")
    if risk_state != "normal":
        reasons.append("risk_state" if risk_state == "unknown"
                       else f"risk_state_{risk_state}")
    if dead_letters > 0:
        reasons.append("dead_letters")
    if log_clean is False:
        reasons.append("log_unclean")
    if log_clean is None:
        reasons.append("log_missing")

    status = "clean"
    if agenda["rows"] == 0:
        status = "missing"
        reasons.insert(0, "agenda_missing")
    elif any(_blocking(r) and not (allow_live_fills and r == "orders_filled")
             for r in reasons):
        status = "unclean"

    return {
        "date": trade_date,
        "sync": sync,
        "status": status,
        "agenda": {"done": agenda["done"], "failed": agenda["failed"],
                   "pending": agenda["pending"]},
        "orders": orders,
        # Date-level (all syncs of the date), like dead_letters/alerts_sent:
        # the ledger does not record which sync emitted a dec-<uuid> proposal.
        "predictions": dict(predictions),
        "risk_state": risk_state,
        "dead_letters": dead_letters,
        "alerts_sent": alerts_sent,
        "log_clean": log_clean,
        "reasons": reasons,
    }


def _day_result(trade_date: str, rows: list[dict],
                *, logs_missing: bool = False,
                allow_live_fills: bool = False) -> dict:
    filled = sum(r["orders"]["filled"] for r in rows)
    dead = max((r["dead_letters"] for r in rows), default=0)
    all_clean = all(r["status"] == "clean" for r in rows)
    # No log evidence at all for the day (absent/misdirected/rotated log dir)
    # must never certify green: with all five verdicts unknown, the day is
    # unclean instead of relying on the agenda alone.
    clean = (all_clean and (allow_live_fills or filled == 0)
             and dead == 0 and not logs_missing)
    reasons = {reason for r in rows for reason in r["reasons"]
               if _blocking(reason)
               and not (allow_live_fills and reason == "orders_filled")}
    if logs_missing:
        reasons.add("logs_missing")
    return {
        "date": trade_date,
        "status": "clean" if clean else "unclean",
        "clean": clean,
        "orders_filled": filled,
        "reasons": sorted(reasons),
        "syncs": rows,
    }


def build_report(*, control_db: str | Path = DEFAULT_CONTROL_DB,
                 log_dir: str | Path = DEFAULT_LOG_DIR, days: int = 5,
                 end_date: str | None = None, calendar=None,
                 today: date | None = None,
                 allow_live_fills: bool = False) -> dict:
    """Build the scorecard object (the ``--json`` payload)."""
    if days < 1:
        raise ValueError("--days must be >= 1")

    today = today or date.today()
    notes: list[str] = []
    if calendar is None:
        calendar, fallback_notes = _load_calendar()
        notes.extend(fallback_notes)

    if end_date is not None:
        end = date.fromisoformat(end_date)  # ValueError -> caller returns 2
    elif getattr(calendar, "is_fallback", False):
        # A weekday-only calendar cannot name the most recent true trading
        # day, so the contract says use today and mark it.
        end = today
        if "calendar_fallback" not in notes:
            notes.append("calendar_fallback")
    else:
        end = _most_recent_trading_day(calendar, today)

    window, window_notes = build_window(calendar, end, days)
    notes.extend(window_notes)

    conn, db_status = _open_control_db(control_db)
    if db_status == "missing":
        notes.append("control_db_missing")
    elif db_status == "unreadable":
        notes.append("control_db_unreadable")
    try:
        day_results = []
        for d in window:
            trade_date = d.isoformat()
            risk_state = _risk_state(conn, trade_date)
            dead = _dead_letters(conn, trade_date)
            alerts = _alerts_sent(conn, trade_date)
            predictions = _predictions(conn, trade_date)
            rows = [
                _sync_row(conn, trade_date=trade_date, sync=sync,
                          log_dir=log_dir, risk_state=risk_state,
                          dead_letters=dead, alerts_sent=alerts,
                          predictions=predictions,
                          allow_live_fills=allow_live_fills)
                for sync in SYNCS
            ]
            logs_missing = all(row["log_clean"] is None for row in rows)
            day_results.append(_day_result(
                trade_date, rows, logs_missing=logs_missing,
                allow_live_fills=allow_live_fills))
    finally:
        if conn is not None:
            conn.close()

    if any(day["status"] != "clean" and "logs_missing" in day["reasons"]
           for day in day_results):
        notes.append("logs_missing")

    clean_days = sum(1 for day in day_results if day["clean"])
    days_with_missing_log = sum(
        1 for day in day_results
        if any(row["log_clean"] is None for row in day["syncs"]))
    # "Five consecutive trading days, every sync clean": the whole requested
    # window (which must be at least the required 5 days) has to be clean.
    # A short window can never be ok -- "found 3 of 5" is missing evidence,
    # not three clean days.
    ok = (len(window) == days
          and len(window) >= REQUIRED_CLEAN_DAYS
          and clean_days >= REQUIRED_CLEAN_DAYS
          and clean_days == len(window))

    return {
        "window": [d.isoformat() for d in window],
        "days": day_results,
        "clean_days": clean_days,
        "required": REQUIRED_CLEAN_DAYS,
        "ok": ok,
        "notes": notes,
        "days_with_missing_log": days_with_missing_log,
    }


def _render(report: dict) -> str:
    header = ("date        sync      status   agenda      orders    predictions"
              "  risk          dead  alerts  log    reasons")
    lines = [header]
    for day in report["days"]:
        for row in day["syncs"]:
            agenda = f"{row['agenda']['done']}/{row['agenda']['failed']}/{row['agenda']['pending']}"
            orders = f"{row['orders']['submitted']}/{row['orders']['filled']}"
            preds = f"{row['predictions']['emitted']}/{row['predictions']['scored']}"
            log = "null" if row["log_clean"] is None else str(row["log_clean"]).lower()
            reasons = ",".join(row["reasons"])
            lines.append(
                f"{row['date']}  {row['sync']:<8} {row['status']:<8} "
                f"{agenda:<10}  {orders:<8}  {preds:<11}  {row['risk_state']:<12}  "
                f"{row['dead_letters']:<4}  {row['alerts_sent']:<6}  "
                f"{log:<5}  {reasons}")
        lines.append(
            f"{day['date']}  DAY      {day['status']:<8} "
            f"orders_filled={day['orders_filled']} "
            f"reasons={','.join(day['reasons']) or '-'}")
    lines.append("")
    lines.append(
        f"clean_days={report['clean_days']}/{len(report['window'])}"
        f" (required {report['required']}) ok={str(report['ok']).lower()}")
    lines.append(f"days_with_missing_log={report['days_with_missing_log']}")
    for note in report["notes"]:
        lines.append(f"note: {note}")
    return "\n".join(lines)


# ------------------------------------------------------------------ CLI ----

def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Read-only five-day shadow scorecard for the agent org.")
    parser.add_argument("--control-db", default=None,
                        help=f"control DB (default: {DEFAULT_CONTROL_DB})")
    parser.add_argument("--log-dir", default=None,
                        help=f"sidecar log dir (default: {DEFAULT_LOG_DIR})")
    parser.add_argument("--days", type=int, default=REQUIRED_CLEAN_DAYS,
                        help="trading days in the window (default: 5)")
    parser.add_argument("--end-date", default=None,
                        help="window end YYYY-MM-DD (default: most recent "
                             "trading day; today + calendar_fallback note "
                             "when the calendar is unavailable)")
    parser.add_argument("--json", action="store_true",
                        help="print one JSON object instead of the table")
    parser.add_argument("--allow-live-fills", action="store_true",
                        help="treat OrderFilled>0 as expected paper execution "
                             "(live window); fills are still reported, but they "
                             "no longer mark a sync/day unclean (default: off)")
    return parser


def main(argv: list[str] | None = None, *, calendar=None,
         today: date | None = None) -> int:
    args = _build_parser().parse_args(argv)

    if args.days < 1:
        print("ERROR: --days must be >= 1", file=sys.stderr)
        return 2

    try:
        report = build_report(
            control_db=args.control_db or DEFAULT_CONTROL_DB,
            log_dir=args.log_dir or DEFAULT_LOG_DIR,
            days=args.days, end_date=args.end_date,
            calendar=calendar, today=today,
            allow_live_fills=args.allow_live_fills)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(_render(report))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
