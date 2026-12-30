"""Nightly daily gate for the agent org (C4).

At 21:30 on trading days the gate judges **one day's** five org syncs by
reusing the read-only scorecard (``scripts.agent_org_shadow_report``) and the
account-level shadow gate (``scripts.agent_shadow_gate``). It is the automated
counterpart of the operator's five-day scorecard: a bad day alerts a human and,
only while an operator-armed live window is active, demotes ``agent_paper``
(revokes the window and clears ``sim_portfolios.is_active``) so live trading
cannot continue after a bad day.

Exit-code contract (``main``)::

    0  clean day (or skipped outside the run window)
    1  failed day
    2  configuration / database error

The gate only judges inside the local clock window ``[20:30, 23:30]``. The
scheduled task has ``StartWhenAvailable``; a missed 21:30 firing must not run
at 08:30-09:30 the next morning, judge an empty day and revoke the window.
Outside the window the run returns ``status="skipped_outside_window"`` with one
JSONL row, no verdict, no alert and no demotion.

A day is **failed** when any of these holds:

* a sync is missing (no ``org_agenda`` rows for it);
* the shadow report marks the day unclean (failed/pending step, fill when
  fills are not allowed, non-normal risk state, dead letters, unclean or
  missing logs, ...);
* dead letters exist for the date;
* the day carries a blocking reason;
* no ``DecisionProposed`` for the account on the date;
* a ``HaltTriggered`` event for the date, or the day's risk state is
  ``HALT_ALL``;
* **while the live window is armed**, an ``OrderRejected`` for this account
  whose reason is outside ````{"shadow_no_execution"}```` (e.g.
  ``pretrade:no_today_quote``, ``stale_snapshot``, ``zero_size:*``), reported as
  ``rejected:<reason>``. In shadow, rejections are ignored.

Liveness rules:

* a clean, non-expiring day **never** constructs a ``Notifier`` -- the alert is
  skipped before ``org_alerts.send`` is reached;
* a failed day sends exactly one alert through ``src.agent.org_alerts`` (which
  lazily builds ``Notifier`` only when a real failure needs one);
* a clean day whose armed window ``until`` is within
  ``WINDOW_EXPIRY_WARN_DAYS`` calendar days sends exactly one
  ``window_expiring:<until>`` alert through ``Notifier`` -- no demotion, no rc
  change. An already-expired window is not "armed" (``is_armed`` is false), so
  the expiry branch does not fire; if that day failed, the normal failure path
  covers it (and demotion is skipped because it is not armed);
* demotion only runs when ``src.agent.live_window.is_armed`` says the date is
  inside an armed window; the window is revoked (``revoked_at`` timestamp) and
  ``sim_portfolios.is_active`` is set to 0, each in its own transaction. The
  reason for the demotion lives in this result / the JSONL row / the alert;
  ``revoked_at`` itself stays a timestamp.

Every run appends exactly one JSON line to ``<log_dir>/daily_gate.jsonl``
(clean, failed and configuration-error runs alike), so the gate always leaves
an audit trail.

Live fills: the sidecar runs live inside an armed window, so a fill is the
expected paper execution there. The gate therefore treats fills as expected
when the window is armed for the date (the plan's "live 后加
``--allow-live-fills``") while an unarmed (shadow) day still fails on any fill.
``--allow-live-fills`` forces the same behaviour even without a window.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:  # run-from-anywhere bootstrap
    sys.path.insert(0, str(ROOT))

from scripts import agent_org_shadow_report as shadow  # noqa: E402
from scripts.agent_shadow_gate import check_shadow_days  # noqa: E402
from src.agent import live_window, org_alerts  # noqa: E402

ACCOUNT = "agent_paper"
JSONL_NAME = "daily_gate.jsonl"
# Visibility only (a note, never an alert): flag an armed window whose ``until``
# is this close so the operator sees it in the JSONL row before it lapses.
WINDOW_EXPIRY_WARN_DAYS = 5

# The gate only judges inside this local clock window. The scheduled task has
# StartWhenAvailable: a missed 21:30 firing must not run at 08:30-09:30 the
# next morning, judge an empty day and revoke the live window.
GATE_WINDOW_START = time(20, 30)
GATE_WINDOW_END = time(23, 30)

# While the live window is armed, an OrderRejected outside this allowlist means
# the day did not execute as intended (e.g. pretrade:no_today_quote,
# stale_snapshot, zero_size:*). In shadow, rejections are ignored.
ALLOWED_REJECTIONS = frozenset({"shadow_no_execution"})

DEFAULT_CONTROL_DB = r"<EXCLUDED_DATA_ROOT>\database\agent_events.db"
DEFAULT_MARKET_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DEFAULT_LOG_DIR = ROOT / "logs" / "agent_org"


class GateError(RuntimeError):
    """A configuration / database problem: ``main`` maps this to rc 2."""


# ----------------------------------------------------------------- helpers ----

def _normalise_now(now) -> str | None:
    """``now`` as an ISO timestamp string (``None`` means "use the wall clock")."""
    if now is None:
        return None
    if isinstance(now, datetime):
        return now.isoformat(timespec="seconds")
    return str(now)


def _today_from(now_iso: str | None) -> date | None:
    """The calendar date of ``now`` (``None`` when it cannot be parsed)."""
    if not now_iso:
        return None
    try:
        return date.fromisoformat(now_iso[:10])
    except ValueError:
        return None


def _now_datetime(now) -> datetime:
    """``now`` as a datetime (naive local clock); the wall clock when ``None``.

    The clock component of the value is used as given: an injected
    ``...T09:00:00+08:00`` reads as 09:00. Production (``now=None``) uses the
    machine's local time.
    """
    if isinstance(now, datetime):
        return now
    if now:
        try:
            return datetime.fromisoformat(str(now).replace("Z", "+00:00"))
        except ValueError:
            pass
    return datetime.now()


def _in_gate_window(moment: datetime) -> bool:
    """Is ``moment``'s clock inside ``[20:30, 23:30]`` (inclusive)?"""
    clock = moment.time()
    return GATE_WINDOW_START <= clock <= GATE_WINDOW_END


def _table_exists(conn: sqlite3.Connection | None, name: str) -> bool:
    if conn is None:
        return False
    try:
        return conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (name,)).fetchone() is not None
    except sqlite3.Error:
        return False


def _open_control_db(path) -> sqlite3.Connection:
    """Open the control DB read/write and prove it is usable.

    A missing file is never created (``sqlite3.connect`` would) and an
    unreadable/corrupt file fails at the ``sqlite_master`` probe, so both map
    to a configuration error instead of being mistaken for "no syncs".
    """
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(str(p))
    conn = sqlite3.connect(str(p), timeout=5)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone()
    except sqlite3.Error:
        conn.close()
        raise
    return conn


def _halt_triggered_for_date(
        conn: sqlite3.Connection, trade_date: str) -> tuple[bool, str | None]:
    """``(halted, error_label)`` for ``trade_date``; **fail closed**.

    A missing ``agent_events`` table or any query error returns ``True`` (a halt
    whose history cannot be read must be treated as active) plus a note label.
    """
    if not _table_exists(conn, "agent_events"):
        return True, "halt_check_error:no_agent_events"
    try:
        row = conn.execute(
            "SELECT 1 FROM agent_events WHERE event_type='HaltTriggered'"
            " AND substr(ts, 1, 10)=? LIMIT 1",
            (trade_date,)).fetchone()
    except sqlite3.Error as exc:
        return True, f"halt_check_error:{type(exc).__name__}"
    return row is not None, None


def _rejected_reasons_for_day(
        conn: sqlite3.Connection, trade_date: str,
        account: str) -> tuple[list[str], str | None]:
    """``(reasons, error_label)`` for ``trade_date``'s ``OrderRejected`` rows.

    Only this account's rejections are read (the payload carries ``account``).
    Any sqlite/JSON error fails closed: the day cannot be shown to have executed
    cleanly, so the caller fails it.
    """
    if not _table_exists(conn, "agent_events"):
        return [], "reject_scan_error:no_agent_events"
    try:
        rows = conn.execute(
            "SELECT payload_json FROM agent_events"
            " WHERE event_type='OrderRejected' AND substr(ts, 1, 10)=?"
            "   AND json_extract(payload_json, '$.account')=?",
            (trade_date, account)).fetchall()
    except sqlite3.Error as exc:
        return [], f"reject_scan_error:{type(exc).__name__}"
    reasons: list[str] = []
    for (payload_json,) in rows:
        try:
            payload = json.loads(payload_json)
        except (TypeError, ValueError):
            reasons.append("unreadable")
            continue
        if not isinstance(payload, dict):
            reasons.append("unreadable")
            continue
        reason = payload.get("reason")
        reasons.append(str(reason) if reason else "no_reason")
    return reasons, None


def _snap_trading_day(calendar, requested: date) -> date:
    """The most recent trading day on/before ``requested`` (bounded scan).

    ``agent_org_shadow_report.build_window`` snaps the same way; this mirrors it
    so ``is_armed`` is evaluated on the day the gate actually judges.
    """
    d = requested
    for _ in range(getattr(shadow, "_MIN_SCAN_DAYS", 366)):
        try:
            if calendar.is_trading_day(d):
                return d
        except Exception:  # noqa: BLE001 - an unusable calendar: no snap
            break
        d -= timedelta(days=1)
    return requested


def _set_portfolio_inactive(market_db, account: str) -> int:
    """One transaction: ``sim_portfolios.is_active=0`` for exactly one row.

    Returns the number of updated rows. A missing DB file is never created.
    """
    p = Path(market_db)
    if not p.is_file():
        raise FileNotFoundError(str(p))
    conn = sqlite3.connect(str(p), timeout=5)
    try:
        with conn:
            cursor = conn.execute(
                "UPDATE sim_portfolios SET is_active=0 WHERE name=?", (account,))
            return cursor.rowcount
    finally:
        conn.close()


def _base_result(date_iso: str | None) -> dict:
    return {
        "date": date_iso,
        "status": "clean",
        "reasons": [],
        "clean_days": 0,
        "demoted": False,
        "notes": [],
        "alert": None,
    }


def _append_note(notes: list[str], value: str) -> None:
    if value and value not in notes:
        notes.append(value)


def _append_jsonl(log_dir, payload: dict) -> None:
    """Append exactly one JSON line (creating the log dir if needed)."""
    target = Path(log_dir)
    target.mkdir(parents=True, exist_ok=True)
    line = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    with (target / JSONL_NAME).open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def _send_expiry_alert(notifier, day_iso: str, until: str,
                       remaining: int) -> dict:
    """One ``window_expiring:<until>`` alert on an otherwise clean day.

    Deliberately not routed through ``org_alerts.compose_alert``: that composer
    only fires on failure-shaped summaries (clean_false / non-normal risk /
    dead letters / cost), and an expiring window on a clean day is not a
    failure. It uses the same ``Notifier`` transport and never raises (a dead
    channel must not change the day's verdict or rc).
    """
    reason = f"window_expiring:{until}"
    title = f"FinAgent[daily_gate] {day_iso} {reason}"
    text = "\n".join([
        f"clean=true window_until={until} remaining_days={remaining}",
        f"the agent_paper live window expires on {until}; live stops then.",
        "re-arm with: scripts/agent_org_go_live.py --activate --until <date> "
        "--confirm ARM:agent_paper:<date>",
    ])
    if notifier is None:
        try:
            from src.utils.notify import Notifier
            notifier = Notifier()
        except Exception as exc:  # noqa: BLE001
            return {"sent": False, "reasons": [reason], "title": title,
                    "error": f"NotifierInitFailed:{type(exc).__name__}"}
    try:
        ok = bool(notifier.send(title, text))
    except Exception as exc:  # noqa: BLE001
        return {"sent": True, "ok": False, "reasons": [reason],
                "title": title, "error": f"SendFailed:{type(exc).__name__}"}
    return {"sent": True, "ok": ok, "reasons": [reason], "title": title,
            "error": ""}


def _error_side_effects(*, control_db, market_db, account: str, result: dict,
                        notifier, now_iso) -> None:
    """Best effort on a config/DB error: alert, then revoke an armed window.

    Never raises: the caller is already on the rc-2 path. If the control DB is
    unreadable there is nothing to revoke, so the alert is still attempted and
    the skip is noted.
    """
    judged = result.get("date") or _fallback_date_iso(None, None)
    summary = {
        "sync": "daily_gate", "date": judged, "clean": False, "ok": False,
        "risk_state": "unknown", "dead_letters": 0,
    }
    try:
        result["alert"] = org_alerts.send(summary, notifier=notifier)
    except Exception as exc:  # noqa: BLE001 - alert is best effort
        result["alert"] = {
            "sent": False, "ok": False, "reasons": [], "title": "",
            "error": f"AlertFailed:{type(exc).__name__}",
        }
        _append_note(result["notes"], f"alert_error:{type(exc).__name__}")

    try:
        conn = _open_control_db(control_db)
    except Exception as exc:  # noqa: BLE001 - cannot read/reach the window
        _append_note(
            result["notes"],
            f"revoke_skipped:control_db_unreadable:{type(exc).__name__}")
        return
    try:
        armed, reason = live_window.is_armed(conn, account, judged)
        _append_note(result["notes"], f"error_window_armed={armed}:{reason}")
        if not armed:
            return
        try:
            live_window.revoke(conn, account,
                               now=now_iso or live_window.utc_now())
        except Exception as exc:  # noqa: BLE001
            _append_note(result["notes"],
                         f"window_revoke_error:{type(exc).__name__}")
            return
        try:
            rows = _set_portfolio_inactive(market_db, account)
        except Exception as exc:  # noqa: BLE001
            _append_note(result["notes"],
                         f"portfolio_error:{type(exc).__name__}")
            return
        if rows == 1:
            result["demoted"] = True
            _append_note(result["notes"], "demoted:window_revoked,is_active=0")
        else:
            _append_note(result["notes"], "demote_failed:is_active")
    finally:
        conn.close()


def _best_effort_error_side_effects(**kwargs) -> None:
    """``_error_side_effects`` that can itself never raise (rc-2 path)."""
    try:
        _error_side_effects(**kwargs)
    except Exception as exc:  # noqa: BLE001 - the caller is already rc 2
        kwargs["result"]["notes"].append(
            f"error_side_effects_failed:{type(exc).__name__}")


# ----------------------------------------------------------------- evaluate ---

def _evaluate(*, control_db, log_dir, trade_date, allow_live_fills, notifier,
              now_iso, today, market_db, calendar, account) -> dict:
    """Judge the day and (on failure, while armed) demote. May raise GateError."""
    cal = calendar
    cal_notes: list[str] = []
    if cal is None:
        cal, cal_notes = shadow._load_calendar()

    # Resolve the requested date, then snap it to the trading day the report
    # will actually judge: ``is_armed`` must be evaluated on the judged date
    # (a non-trading --date must not read as "expired").
    if trade_date is not None:
        try:
            requested = date.fromisoformat(str(trade_date))
        except ValueError as exc:
            raise GateError(f"invalid_trade_date:{trade_date}") from exc
    else:
        requested = today or date.today()
    day_iso = _snap_trading_day(cal, requested).isoformat()

    result = _base_result(day_iso)
    for note in cal_notes:
        _append_note(result["notes"], note)

    try:
        conn = _open_control_db(control_db)
    except Exception as exc:  # noqa: BLE001 - every failure is a config error
        raise GateError(
            f"control_db_unreadable:{type(exc).__name__}: {exc}") from exc

    try:
        armed, armed_reason = live_window.is_armed(conn, account, day_iso)
        _append_note(result["notes"], f"window_armed={armed}:{armed_reason}")
        allow_fills = bool(allow_live_fills or armed)

        report = shadow.build_report(
            control_db=control_db, log_dir=log_dir, days=1,
            end_date=day_iso, calendar=cal, today=today,
            allow_live_fills=allow_fills)
        for note in report.get("notes") or []:
            _append_note(result["notes"], str(note))

        days = report.get("days") or []
        if not days:
            raise GateError("no_trading_day_in_window")
        day = days[0]
        result["date"] = day.get("date") or day_iso
        result["clean_days"] = int(report.get("clean_days") or 0)
        # The demotion / expiry verdict is always evaluated on the day the
        # report actually judged (a non-trading --date snaps backwards).
        armed, armed_reason = live_window.is_armed(conn, account, result["date"])
        _append_note(result["notes"],
                     f"window_armed_judged={armed}:{armed_reason}")

        # An armed window inside the expiry warning band is alerted once below,
        # on a clean day only (it is not a failure: no demotion, rc unchanged).
        # An already-expired window is not armed, so this branch cannot fire;
        # if that day failed, the normal failure path covers it.
        window = live_window.read_window(conn, account)
        until_raw = window.get("until") if (armed and window) else None
        remaining: int | None = None
        if until_raw is not None:
            _append_note(result["notes"], f"window_until={until_raw}")
            try:
                remaining = (date.fromisoformat(str(until_raw))
                             - date.fromisoformat(result["date"])).days
            except ValueError:
                remaining = None
            if (remaining is not None
                    and 0 <= remaining <= WINDOW_EXPIRY_WARN_DAYS):
                _append_note(result["notes"], f"window_expiring:{until_raw}")

        syncs = day.get("syncs") or []
        missing = [str(row.get("sync")) for row in syncs
                   if row.get("status") == "missing"]
        dead = max((int(row.get("dead_letters") or 0) for row in syncs),
                   default=0)
        risk_states = {str(row.get("risk_state") or "unknown") for row in syncs}
        halt_all = "halt_all" in risk_states
        halt_event, halt_error = _halt_triggered_for_date(
            conn, result["date"])
        if halt_error:
            _append_note(result["notes"], halt_error)

        # While live (armed), an unexpected OrderRejected means the day did not
        # execute as intended. A rejection outside the allowlist (e.g.
        # pretrade:no_today_quote, stale_snapshot, zero_size:*) fails the day.
        # In shadow, rejections are ignored entirely.
        reject_reasons: list[str] = []
        reject_error: str | None = None
        if armed:
            reject_reasons, reject_error = _rejected_reasons_for_day(
                conn, result["date"], account)
            if reject_error:
                _append_note(result["notes"], reject_error)
            for reason in reject_reasons:
                if reason not in ALLOWED_REJECTIONS:
                    _append_note(result["notes"], f"rejected:{reason}")

        # Account-level shadow gate for the single day: a day with no
        # DecisionProposed (or a halt) is not a live day. Its fill count is
        # deliberately ignored here -- the shadow report already applies the
        # allow-live-fills rule, and in a live window fills are expected.
        # **Fail closed**: any exception (including a malformed ``payload_json``
        # row anywhere, which makes ``json_extract`` raise) fails the day
        # instead of silently skipping the decision/halt counts.
        sg_decisions: int | None = None
        sg_halts = 0
        sg_error: str | None = None
        try:
            gate_day = check_shadow_days(
                conn, min_days=1, end_date=result["date"],
                calendar=cal, account=account)
            gate_days = gate_day.get("days") or []
            if not gate_days:
                raise RuntimeError("no_shadow_gate_days")
            sg_decisions = int(gate_days[0].get("decisions") or 0)
            sg_halts = int(gate_days[0].get("halts") or 0)
        except Exception as exc:  # noqa: BLE001 - fail closed
            sg_error = f"shadow_gate_error:{type(exc).__name__}"
            _append_note(result["notes"], sg_error)

        reasons: list[str] = []
        if missing:
            reasons.append("missing_sync:" + ",".join(missing))
        if not bool(day.get("clean")):
            for reason in day.get("reasons") or []:
                if str(reason) not in reasons:
                    reasons.append(str(reason))
        if dead > 0 and "dead_letters" not in reasons:
            reasons.append("dead_letters")
        if sg_decisions == 0 and "no_decisions" not in reasons:
            reasons.append("no_decisions")
        if sg_error and sg_error not in reasons:
            reasons.append(sg_error)
        if halt_event and "halt_triggered" not in reasons:
            reasons.append("halt_triggered")
        if sg_halts > 0 and "halt_triggered" not in reasons:
            reasons.append("halt_triggered")
        if halt_all and "risk_state_halt_all" not in reasons:
            reasons.append("risk_state_halt_all")
        for reason in reject_reasons:
            if reason in ALLOWED_REJECTIONS:
                continue
            tag = f"rejected:{reason}"
            if tag not in reasons:
                reasons.append(tag)
        if reject_error and reject_error not in reasons:
            reasons.append(reject_error)

        failed = (bool(missing)
                  or not bool(day.get("clean"))
                  or dead > 0
                  or bool(day.get("reasons"))
                  or sg_decisions == 0
                  or sg_error is not None
                  or halt_event
                  or halt_all
                  or sg_halts > 0
                  or any(reason not in ALLOWED_REJECTIONS
                         for reason in reject_reasons)
                  or reject_error is not None)
        result["reasons"] = reasons

        if failed:
            result["status"] = "failed"
            if halt_all or halt_event or sg_halts > 0:
                risk_label = "halt_all"
            elif risk_states == {"normal"}:
                risk_label = "normal"
            elif risk_states == {"unknown"}:
                risk_label = "unknown"
            else:
                risk_label = sorted(risk_states)[0]
            summary = {
                "sync": "daily_gate",
                "date": result["date"],
                "clean": False,
                "ok": False,
                "risk_state": risk_label,
                "dead_letters": dead,
            }
            # Failure only: a clean day never reaches org_alerts, so it never
            # constructs a Notifier. A broken alert channel must never block
            # the safety action below, so its failure is recorded, not raised.
            try:
                result["alert"] = org_alerts.send(summary, notifier=notifier)
            except Exception as exc:  # noqa: BLE001 - alert is best effort
                result["alert"] = {
                    "sent": False, "ok": False, "reasons": [], "title": "",
                    "error": f"AlertFailed:{type(exc).__name__}",
                }
                _append_note(result["notes"],
                             f"alert_error:{type(exc).__name__}")

            if armed:
                stamp = now_iso or live_window.utc_now()
                try:
                    revoked = live_window.revoke(conn, account, now=stamp)
                except Exception as exc:  # noqa: BLE001 - safety action failed
                    _append_note(result["notes"],
                                 f"window_revoke_error:{type(exc).__name__}")
                    result["status"] = "error"
                    return result
                _append_note(result["notes"], f"window_revoked={revoked}")
                try:
                    rows = _set_portfolio_inactive(market_db, account)
                except Exception as exc:  # noqa: BLE001 - safety action failed
                    _append_note(result["notes"],
                                 f"portfolio_error:{type(exc).__name__}")
                    result["status"] = "error"
                    return result
                _append_note(result["notes"], f"portfolio_rows={rows}")
                if rows == 1:
                    result["demoted"] = True
                    _append_note(result["notes"],
                                 "demoted:window_revoked,is_active=0")
                else:
                    # The window is revoked but the market flag could not be
                    # cleared: the demotion did not verify. Stay failed and say
                    # so (the normal failure alert already fired).
                    result["demoted"] = False
                    result["status"] = "failed"
                    reason = "demote_failed:is_active"
                    if reason not in result["reasons"]:
                        result["reasons"].append(reason)
                    _append_note(result["notes"], reason)
            else:
                _append_note(result["notes"],
                             f"demotion_skipped:not_armed:{armed_reason}")
        elif (until_raw is not None and remaining is not None
              and 0 <= remaining <= WINDOW_EXPIRY_WARN_DAYS):
            # Clean day + armed window about to lapse: exactly one alert, no
            # demotion, rc stays 0. A broken channel does not change the
            # verdict (the helper returns the error instead of raising).
            result["alert"] = _send_expiry_alert(
                notifier, result["date"], str(until_raw), remaining)
            _append_note(result["notes"], f"expiry_alert_sent:{until_raw}")

        return result
    finally:
        conn.close()


# --------------------------------------------------------------------- api ----

def run_gate(*, control_db=DEFAULT_CONTROL_DB, log_dir=DEFAULT_LOG_DIR,
             trade_date=None, allow_live_fills: bool = False, notifier=None,
             now=None, market_db=None, calendar=None,
             account: str = ACCOUNT) -> dict:
    """Evaluate one day, alert/demote on failure, append one JSONL line.

    Returns ``{date, status, reasons, clean_days, demoted, notes, alert}``.

    ``market_db`` / ``calendar`` / ``account`` are optional overrides for
    tests and for the CLI; the scheduled task passes only ``--control-db`` and
    ``--log-dir``, so the production market DB and calendar are used there.
    """
    now_dt = _now_datetime(now)
    now_iso = _normalise_now(now)
    today = _today_from(now_iso) or now_dt.date()
    market_db = market_db or DEFAULT_MARKET_DB

    # The task has StartWhenAvailable: a missed 21:30 firing must not run at
    # 08:30-09:30 next morning, judge an empty day and revoke the window.
    # Outside the window: no verdict, no alert, no demotion, rc 0.
    if not _in_gate_window(now_dt):
        result = _base_result(_fallback_date_iso(trade_date, today))
        result["status"] = "skipped_outside_window"
        result["notes"].append(
            f"gate_window_outside:{now_dt.strftime('%H:%M')} "
            f"(runs {GATE_WINDOW_START.strftime('%H:%M')}-"
            f"{GATE_WINDOW_END.strftime('%H:%M')})")
        try:
            _append_jsonl(log_dir, result)
        except Exception as exc:  # noqa: BLE001
            result["status"] = "error"
            _append_note(result["notes"],
                         f"jsonl_write_failed:{type(exc).__name__}")
        return result

    try:
        result = _evaluate(
            control_db=control_db, log_dir=log_dir, trade_date=trade_date,
            allow_live_fills=allow_live_fills, notifier=notifier,
            now_iso=now_iso, today=today, market_db=market_db,
            calendar=calendar, account=account)
    except GateError as exc:
        result = _base_result(
            _fallback_date_iso(trade_date, today))
        result["status"] = "error"
        result["reasons"].append(str(exc))
        result["notes"].append("configuration_or_db_error")
        _best_effort_error_side_effects(
            control_db=control_db, market_db=market_db, account=account,
            result=result, notifier=notifier, now_iso=now_iso)
    except Exception as exc:  # noqa: BLE001 - never crash without a record
        result = _base_result(
            _fallback_date_iso(trade_date, today))
        result["status"] = "error"
        result["reasons"].append(f"gate_error:{type(exc).__name__}")
        result["notes"].append("unexpected_error")
        _best_effort_error_side_effects(
            control_db=control_db, market_db=market_db, account=account,
            result=result, notifier=notifier, now_iso=now_iso)

    try:
        _append_jsonl(log_dir, result)
    except Exception as exc:  # noqa: BLE001 - no audit trail is a config error
        result["status"] = "error"
        _append_note(result["notes"], f"jsonl_write_failed:{type(exc).__name__}")
    return result


def _fallback_date_iso(trade_date, today: date | None) -> str | None:
    if trade_date is not None:
        try:
            return date.fromisoformat(str(trade_date)).isoformat()
        except ValueError:
            return str(trade_date)
    return (today or date.today()).isoformat()


# -------------------------------------------------------------------- cli ----

def _render(result: dict) -> str:
    lines = [
        f"date={result.get('date')} status={result.get('status')}"
        f" clean_days={result.get('clean_days')}"
        f" demoted={str(bool(result.get('demoted'))).lower()}",
        f"reasons={','.join(result.get('reasons') or []) or '-'}",
    ]
    alert = result.get("alert")
    if isinstance(alert, dict):
        lines.append(
            f"alert sent={alert.get('sent')} ok={alert.get('ok')} "
            f"reasons={','.join(alert.get('reasons') or []) or '-'}"
            f" error={alert.get('error') or '-'}")
    for note in result.get("notes") or []:
        lines.append(f"note: {note}")
    return "\n".join(lines)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Nightly daily gate for the agent org: judge one day's "
                    "five syncs, alert on failure, demote an armed live "
                    "window, and append one JSONL row.")
    parser.add_argument("--control-db", default=DEFAULT_CONTROL_DB,
                        help=f"control DB (default: {DEFAULT_CONTROL_DB})")
    parser.add_argument("--log-dir", default=str(DEFAULT_LOG_DIR),
                        help=f"sidecar log dir (default: {DEFAULT_LOG_DIR})")
    parser.add_argument("--market-db", default=DEFAULT_MARKET_DB,
                        help=f"market DB holding sim_portfolios "
                             f"(default: {DEFAULT_MARKET_DB})")
    parser.add_argument("--date", dest="trade_date", default=None,
                        help="trade date YYYY-MM-DD (default: most recent "
                             "trading day)")
    parser.add_argument("--allow-live-fills", action="store_true",
                        help="treat OrderFilled>0 as expected paper execution "
                             "(also implied while the live window is armed)")
    parser.add_argument("--account", default=ACCOUNT)
    parser.add_argument("--now", default=None, metavar="ISO8601",
                        help="clock for the demotion timestamp / default date")
    parser.add_argument("--json", action="store_true",
                        help="print the result object instead of a summary")
    return parser


def main(argv: list[str] | None = None, *, calendar=None) -> int:
    args = _build_parser().parse_args(argv)
    result = run_gate(
        control_db=args.control_db, log_dir=args.log_dir,
        trade_date=args.trade_date, allow_live_fills=args.allow_live_fills,
        now=args.now, market_db=args.market_db, calendar=calendar,
        account=args.account)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    else:
        print(_render(result))
    status = result.get("status")
    if status in ("clean", "skipped_outside_window"):
        return 0
    if status == "failed":
        return 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
