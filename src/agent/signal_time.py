"""Resolve the data time a trading signal refers to.

Point-in-time freshness must be judged against the DATA's own time, not the
moment a signal happened to be mirrored or fetched. Using the fetch/mirror
wall clock as ``event_time`` makes every PIT check vacuous: a stale feed looks
fresh every time it is ingested.

Signals have historically carried their timestamp under one of a few keys; when
they carry none, the symbol's own quote data time is the data clock. If that is
also missing the signal is *uncertified* and must be skipped -- a wall clock is
never accepted as a data time.
"""
from __future__ import annotations

import sqlite3


def signal_data_time(
    sig: dict, symbol_data_time: str | None, fallback: str | None,
) -> str | None:
    """Return the signal's data time, or ``None`` when uncertified.

    Precedence: ``data_time`` -> ``ts`` -> ``timestamp`` -> ``symbol_data_time``
    -> ``fallback``. Empty/None values fall through. Callers in the order path
    pass ``fallback=None``, so an absent data time yields ``None`` and the
    signal must be skipped rather than stamped with ``now``.
    """
    value = (
        sig.get("data_time")
        or sig.get("ts")
        or sig.get("timestamp")
        or symbol_data_time
        or fallback
    )
    return str(value) if value else None


def register_minute_bar_snapshot(
    conn: sqlite3.Connection, bar_ts: str | None, today: str, now: str,
) -> str | None:
    """Register the ``minute_bars`` PIT watermark, or nothing when absent.

    A missing/unreadable bar must leave *no* snapshot: fabricating one at
    ``now`` would make ``MAX(event_time)`` permanently mask the real stale bar,
    so a stale feed would look fresh (N2). Returns the snapshot id, or None.
    """
    if not bar_ts:
        return None
    from src.agent.pit_snapshot import register_data_snapshot
    return register_data_snapshot(
        conn, "minute_bars", str(bar_ts), f"minute_bars:{today}", now=now)
