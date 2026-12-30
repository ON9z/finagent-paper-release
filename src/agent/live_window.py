"""Operator-armed live window for the agent org (fail closed).

The sidecar must not decide on its own whether live trading is allowed. The
operator arms a *window* -- an account and an inclusive ``until`` date -- and
only the operator (``scripts/agent_org_go_live.py``) writes it. The sidecar is
a **reader**: :func:`is_armed` answers ``(bool, reason)`` and every failure --
missing table, malformed row, revoked window, expired window, any exception --
reads as **not armed**.

Reason vocabulary (stable; the sidecar may log it verbatim):

``ok`` · ``no_window`` · ``revoked`` · ``expired:<until>`` · ``malformed`` ·
``error:<ExceptionType>``

Table::

    agent_org_live_window(
        account       TEXT PRIMARY KEY,
        until         TEXT NOT NULL,   -- inclusive ISO date (YYYY-MM-DD)
        activated_at  TEXT,
        activated_by  TEXT,
        confirm_token TEXT,
        revoked_at    TEXT
    )
"""
from __future__ import annotations

import sqlite3
from datetime import date, datetime, timezone

ACCOUNT_DEFAULT = "agent_paper"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS agent_org_live_window (
    account       TEXT PRIMARY KEY,
    "until"       TEXT NOT NULL,
    activated_at  TEXT,
    activated_by  TEXT,
    confirm_token TEXT,
    revoked_at    TEXT
);
"""

_COLUMNS = ("account", '"until"', "activated_at", "activated_by",
            "confirm_token", "revoked_at")


def utc_now() -> str:
    """UTC timestamp with second precision (same shape as the event ledger)."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def init_schema(conn: sqlite3.Connection) -> None:
    """Create the window table (idempotent). Commits."""
    conn.executescript(_SCHEMA)
    conn.commit()


def _iso_date(value) -> str:
    """Normalise a date/ISO string to ``YYYY-MM-DD``; ValueError otherwise."""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return date.fromisoformat(str(value)).isoformat()


def _row_to_dict(cursor: sqlite3.Cursor, row) -> dict | None:
    if row is None:
        return None
    if isinstance(row, sqlite3.Row):
        return dict(row)
    if hasattr(row, "keys"):
        return {key: row[key] for key in row.keys()}
    names = [col[0] for col in cursor.description or ()]
    return dict(zip(names, row))


def read_window(conn: sqlite3.Connection, account: str) -> dict | None:
    """The account's window row, or ``None`` when absent (also: table absent)."""
    try:
        cursor = conn.execute(
            'SELECT account, "until", activated_at, activated_by,'
            " confirm_token, revoked_at"
            " FROM agent_org_live_window WHERE account=?",
            (account,),
        )
        row = cursor.fetchone()
    except sqlite3.OperationalError as exc:
        if "no such table" in str(exc).lower():
            return None
        raise
    return _row_to_dict(cursor, row)


def is_armed(conn: sqlite3.Connection, account: str,
             trade_date) -> tuple[bool, str]:
    """Is ``account`` armed for ``trade_date``? **Fail closed on anything.**

    ``trade_date`` is inclusive: a window with ``until == trade_date`` still
    covers that day.
    """
    try:
        if not isinstance(account, str) or not account:
            return False, "malformed"
        try:
            day = date.fromisoformat(_iso_date(trade_date))
        except (TypeError, ValueError):
            return False, "error:ValueError"

        window = read_window(conn, account)
        if window is None:
            return False, "no_window"
        if window.get("revoked_at"):
            return False, "revoked"
        try:
            until = date.fromisoformat(_iso_date(window.get("until")))
        except (TypeError, ValueError):
            return False, "malformed"
        if day > until:
            return False, f"expired:{until.isoformat()}"
        return True, "ok"
    except Exception as exc:  # noqa: BLE001 - fail closed by contract
        return False, f"error:{type(exc).__name__}"


def arm(conn: sqlite3.Connection, account: str, until, *,
        activated_by: str = "operator", confirm_token: str | None = None,
        now: str | None = None) -> dict:
    """Write (or replace) the window for ``account``.

    Refuses before any write unless ``confirm_token`` is exactly
    ``ARM:<account>:<until>``. ``until`` is normalised to ``YYYY-MM-DD``; a
    malformed date raises ``ValueError``. Commits inside this call, so the row
    and its commit are one transaction.
    """
    if not isinstance(account, str) or not account:
        raise ValueError("account must be a non-empty string")
    until_iso = _iso_date(until)
    expected = f"ARM:{account}:{until_iso}"
    if confirm_token != expected:
        raise ValueError(
            f"confirm token mismatch: expected {expected!r}, "
            f"got {confirm_token!r}")
    stamp = now or utc_now()
    conn.execute(
        'INSERT INTO agent_org_live_window'
        ' (account, "until", activated_at, activated_by, confirm_token,'
        "  revoked_at)"
        " VALUES(?,?,?,?,?,NULL)"
        " ON CONFLICT(account) DO UPDATE SET"
        '   "until"=excluded."until",'
        "   activated_at=excluded.activated_at,"
        "   activated_by=excluded.activated_by,"
        "   confirm_token=excluded.confirm_token,"
        "   revoked_at=NULL",
        (account, until_iso, stamp, activated_by, confirm_token),
    )
    conn.commit()
    return read_window(conn, account) or {}


def revoke(conn: sqlite3.Connection, account: str,
           now: str | None = None) -> bool:
    """Revoke an armed window. Idempotent: an already-revoked window keeps its
    first ``revoked_at``. Returns ``True`` only when this call revoked it.

    A missing table means there is nothing to revoke (``False``, no error), so
    ``--deactivate`` still clears the market-side flag on a fresh tree.
    """
    stamp = now or utc_now()
    try:
        cursor = conn.execute(
            "UPDATE agent_org_live_window SET revoked_at=?"
            " WHERE account=? AND revoked_at IS NULL",
            (stamp, account),
        )
    except sqlite3.OperationalError as exc:
        if "no such table" in str(exc).lower():
            return False
        raise
    conn.commit()
    return cursor.rowcount > 0
