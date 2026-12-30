"""Compose and send one alert for a completed daily org-sync summary.

The sidecar is quiet on a normal day: five syncs a day must not become five
messages nobody reads. ``compose_alert`` is a pure function that decides
whether a human needs to look; ``send`` only builds a ``Notifier`` (lazy
import, so a clean run never touches ``.env`` or the network) when the answer
is yes.

Nothing here may fail a sync: ``send`` returns the error in its result instead
of raising, and a missing bookkeeping table is reported as ``0`` /
``"unknown"`` rather than breaking the caller.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

_MISSING = "-"

# One row per (trade date, reason) that was *attempted*. The key is the
# reason, not the message: a reason already alerted today is not sent again by
# a later sync, and the next trade date starts clean.
_SCHEMA = """
CREATE TABLE IF NOT EXISTS agent_alerts_sent (
    trade_date TEXT NOT NULL,
    reason     TEXT NOT NULL,
    sent_at    TEXT NOT NULL,
    PRIMARY KEY (trade_date, reason)
);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA)
    conn.commit()


def sent_reasons(conn: sqlite3.Connection, trade_date: str) -> set[str]:
    """Reasons already attempted for ``trade_date``; empty when unreadable."""
    try:
        rows = conn.execute(
            "SELECT reason FROM agent_alerts_sent WHERE trade_date=?",
            (trade_date,)).fetchall()
    except sqlite3.Error:
        return set()
    return {str(row[0]) for row in rows}


def mark_sent(conn: sqlite3.Connection, trade_date: str, reasons,
              sent_at: str | None = None) -> list[str]:
    """Record attempted reasons; returns the ones newly inserted.

    Called after an attempt (delivered or not) so a failing channel cannot
    alert on the same reason at every sync. Fail-soft: a missing table or a
    write error returns ``[]`` and never breaks the sync.
    """
    stamp = sent_at or datetime.now(timezone.utc).isoformat(timespec="seconds")
    inserted: list[str] = []
    try:
        for reason in reasons:
            cursor = conn.execute(
                "INSERT OR IGNORE INTO agent_alerts_sent"
                "(trade_date, reason, sent_at) VALUES(?, ?, ?)",
                (trade_date, str(reason), stamp))
            if cursor.rowcount > 0:
                inserted.append(str(reason))
        conn.commit()
    except sqlite3.Error:
        return []
    return inserted


def _text_value(value) -> str:
    """Render one field for the body; ``None`` (or a container) becomes ``-``."""
    if value is None or isinstance(value, (dict, list, tuple, set)):
        return _MISSING
    return str(value)


def _flag(summary: dict, key: str) -> str:
    value = summary.get(key)
    return str(value) if isinstance(value, bool) else _MISSING


def _lower_text(summary: dict, key: str) -> str | None:
    """The normalized string value of ``key``, or ``None`` when unusable."""
    value = summary.get(key)
    if not isinstance(value, str):
        return None
    normalized = value.strip().lower()
    return normalized or None


def _steps_block(summary: dict) -> dict:
    steps = summary.get("steps")
    return steps if isinstance(steps, dict) else {}


def _int_or_missing(value) -> str:
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    return _MISSING


def compose_alert(summary: dict) -> dict:
    """Decide whether ``summary`` needs a human, and render title + body.

    Trigger reasons are collected in this order (all of them, never the first
    one only): ``clean_false``, ``risk_state:<v>``, ``dead_letters``,
    ``cost:<v>``. A missing field or a wrong type never triggers -- absence is
    not an alarm, and a bad value is never silently read as normal either
    (any present, non-``normal`` state triggers).
    """
    reasons: list[str] = []

    if summary.get("clean") is False:
        reasons.append("clean_false")

    risk = _lower_text(summary, "risk_state")
    if risk is not None and risk != "normal":
        reasons.append(f"risk_state:{risk}")

    dead = summary.get("dead_letters")
    if isinstance(dead, int) and not isinstance(dead, bool) and dead > 0:
        reasons.append("dead_letters")

    cost = _lower_text(summary, "cost")
    if cost is not None and cost != "normal":
        reasons.append(f"cost:{cost}")

    steps = _steps_block(summary)
    llm = summary.get("llm") if isinstance(summary.get("llm"), dict) else {}
    done = steps.get("done")
    steps_processed = (
        str(len(done)) if isinstance(done, (list, tuple)) else _MISSING)
    reason = steps.get("reason")
    execution_reason = reason if isinstance(reason, str) and reason else _MISSING

    title = (
        f"FinAgent[{_text_value(summary.get('sync'))}]"
        f" {_text_value(summary.get('date'))}"
        f" clean={'true' if summary.get('clean') is True else 'false'}")

    lines = [
        f"ok={_flag(summary, 'ok')}"
        f" clean={_flag(summary, 'clean')}"
        f" risk={risk if risk is not None else _MISSING}"
        f" dead_letters={_text_value(dead)}"
        f" cost={cost if cost is not None else _MISSING}",
        f"steps_processed={steps_processed}"
        f" steps_total={_int_or_missing(steps.get('total'))}",
        f"execution_reason={execution_reason}",
        f"llm_called={_int_or_missing(llm.get('called'))}"
        f" llm_proposals={_int_or_missing(llm.get('proposals'))}",
    ]
    return {
        "should_notify": bool(reasons),
        "title": title,
        "text": "\n".join(lines),
        "reasons": reasons,
    }


def _error_label(prefix: str, exc: BaseException) -> str:
    """A fixed, redacted label: the exception *type* only.

    ``str(exc)`` can embed a webhook URL -- and with it a ServerChan SendKey or
    a bot token -- because ``notify._post`` raises before its own try block on
    a malformed URL. The summary is printed to stdout and stored, so only the
    class name may leave this function.
    """
    return f"{prefix}:{type(exc).__name__}"


def send(summary: dict, notifier=None, already_sent=()) -> dict:
    """Compose and (only if warranted) send the alert. Never raises.

    A clean summary returns immediately with ``sent: false`` and does not
    construct ``Notifier`` at all. ``already_sent`` names reasons already
    alerted for this trade date; a reason in it is skipped, and when every
    reason is skipped nothing is sent (returned ``reasons`` are the ones this
    call attempted). ``sent`` means an attempt was made and ``ok`` means
    delivery succeeded: a raised notifier is ``sent: true, ok: false``; a
    ``Notifier`` construction failure is ``sent: false`` because nothing was
    attempted. ``error`` is a redacted ``<label>:<ExceptionType>`` -- never the
    exception text, which can carry credentials in a URL.
    """
    plan = compose_alert(summary)
    title = plan["title"]
    done = {str(reason) for reason in (already_sent or ())}
    reasons = [reason for reason in plan["reasons"] if reason not in done]
    if not reasons:
        return {"sent": False, "reasons": [], "title": title, "error": ""}

    if notifier is None:
        try:
            # Lazy import: a quiet run must never load ``.env`` or build a client.
            from src.utils.notify import Notifier
            notifier = Notifier()
        except Exception as exc:
            return {"sent": False, "reasons": reasons, "title": title,
                    "error": _error_label("NotifierInitFailed", exc)}

    try:
        ok = bool(notifier.send(title, plan["text"]))
    except Exception as exc:
        return {"sent": True, "ok": False, "reasons": reasons,
                "title": title, "error": _error_label("SendFailed", exc)}
    return {"sent": True, "ok": ok, "reasons": reasons,
            "title": title, "error": ""}
