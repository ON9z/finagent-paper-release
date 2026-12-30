"""Deterministic kill switch: drawdown, daily loss, stale data.

Any breach produces a reason; the caller must halt (default HOLD) and write a
``HaltTriggered`` event. This module never places an order.
"""
from __future__ import annotations

import sqlite3

from src.agent.decision_ledger import append_event
from src.agent.pit_snapshot import is_fresh

DRAWDOWN_LIMIT = 0.15
DAILY_LOSS_LIMIT = -0.03
DATA_MAX_AGE_SECONDS = 900

# Per-source freshness budget (seconds). An intraday feed is stale in minutes;
# a daily / index feed is only stale after a full trading day. Unknown sources
# fall back to the caller's ``data_max_age_seconds``.
SOURCE_MAX_AGE_SECONDS = {
    "minute_bars": 900,
    "daemon_signal": 900,
    "daily": 86400,
    "index_daily": 86400,
    "news": 86400,
    "orchestrator_decide": 86400,
}


def _max_age_for_source(source: str | None, default: int) -> int:
    return SOURCE_MAX_AGE_SECONDS.get(str(source or ""), int(default))


def _portfolio_id(market_conn: sqlite3.Connection, account: str) -> int | None:
    row = market_conn.execute(
        "SELECT id FROM sim_portfolios WHERE name=?", (account,)
    ).fetchone()
    return int(row["id"]) if row else None


def _latest_snapshot(market_conn: sqlite3.Connection, pid: int):
    return market_conn.execute(
        "SELECT * FROM sim_daily_snapshots WHERE portfolio_id=?"
        " ORDER BY date DESC LIMIT 1", (pid,),
    ).fetchone()


def _peak_value(market_conn: sqlite3.Connection, pid: int) -> float | None:
    row = market_conn.execute(
        "SELECT MAX(total_value) FROM sim_daily_snapshots WHERE portfolio_id=?",
        (pid,),
    ).fetchone()
    return float(row[0]) if row and row[0] is not None else None


def _latest_data_snapshot(conn: sqlite3.Connection) -> tuple[str, str] | None:
    row = conn.execute(
        "SELECT source, event_time FROM data_snapshots"
        " ORDER BY event_time DESC LIMIT 1"
    ).fetchone()
    return (str(row["source"] or ""), str(row["event_time"])) if row else None


def _latest_time_for_source(conn: sqlite3.Connection, source: str) -> str | None:
    row = conn.execute(
        "SELECT event_time FROM data_snapshots WHERE source=?"
        " ORDER BY event_time DESC LIMIT 1", (source,),
    ).fetchone()
    return str(row[0]) if row and row[0] is not None else None


def _check_required_sources(
    conn: sqlite3.Connection, required_sources: dict[str, int], *, now: str | None,
) -> list[str]:
    """Validate each required source's own watermark against its own budget.

    Reading only the global latest snapshot lets a fresh unrelated source mask
    a stale feed (e.g. a fresh ``daemon_signal`` hiding stale ``minute_bars``).
    """
    reasons: list[str] = []
    for source, max_age in required_sources.items():
        ts = _latest_time_for_source(conn, source)
        if not ts:
            reasons.append(f"stale_snapshot:missing:{source}")
            continue
        try:
            fresh = is_fresh({"event_time": ts}, int(max_age), now=now)
        except ValueError:
            reasons.append(f"stale_snapshot:{source}:bad_time:{ts}")
            continue
        if not fresh:
            reasons.append(f"stale_snapshot:{source}:{ts}")
    return reasons


def check_kill_switch(
    conn: sqlite3.Connection, *, account: str = "agent_paper",
    market_conn: sqlite3.Connection | None = None,
    now: str | None = None,
    drawdown_limit: float = DRAWDOWN_LIMIT,
    daily_loss_limit: float = DAILY_LOSS_LIMIT,
    data_max_age_seconds: int = DATA_MAX_AGE_SECONDS,
    require_fresh_snapshot: bool = True,
    required_sources: dict[str, int] | None = None,
) -> list[str]:
    mc = market_conn or conn
    reasons: list[str] = []

    pid = _portfolio_id(mc, account)
    if pid is None:
        reasons.append(f"missing_portfolio:{account}")
    else:
        latest = _latest_snapshot(mc, pid)
        peak = _peak_value(mc, pid)
        if latest is not None and peak and peak > 0:
            total = float(latest["total_value"] or 0)
            dd = (peak - total) / peak
            if dd > drawdown_limit:
                reasons.append(f"drawdown:{dd:.4f}>{drawdown_limit}")
        if latest is not None:
            daily_ret = float(latest["daily_return"] or 0.0)
            if daily_ret < daily_loss_limit:
                reasons.append(f"daily_loss:{daily_ret:.4f}<{daily_loss_limit}")

    if require_fresh_snapshot:
        if required_sources is not None:
            reasons.extend(_check_required_sources(conn, required_sources, now=now))
        else:
            latest_snap = _latest_data_snapshot(conn)
            if not latest_snap:
                reasons.append("stale_snapshot:missing")
            else:
                source, ts = latest_snap
                max_age = _max_age_for_source(source, data_max_age_seconds)
                try:
                    # is_fresh rejects both stale and future event_time; a naive
                    # timestamp is not proof of freshness, so it is rejected too.
                    if not is_fresh({"event_time": ts}, max_age, now=now):
                        reasons.append(f"stale_snapshot:{ts}")
                except ValueError:
                    reasons.append(f"stale_snapshot:bad_time:{ts}")
    return reasons


def check_snapshot_freshness(
    conn: sqlite3.Connection, snapshot_ids: list[str], max_age_seconds: int,
    *, now: str | None = None,
) -> list[str]:
    from src.agent.pit_snapshot import get_snapshot, is_fresh, SnapshotNotFound
    reasons: list[str] = []
    for sid in snapshot_ids:
        try:
            snap = get_snapshot(conn, sid)
        except SnapshotNotFound:
            reasons.append(f"stale_snapshot:missing:{sid}")
            continue
        if not is_fresh(snap, max_age_seconds, now=now):
            reasons.append(f"stale_snapshot:{snap['source']}:{snap['event_time']}")
    return reasons


def halt(
    conn: sqlite3.Connection, reason: str, *, scope: str = "agent_paper",
    run_id: str | None = None,
) -> None:
    append_event(conn, "HaltTriggered", {
        "reason": reason, "scope": scope, "run_id": run_id,
    }, actor="kill_switch")


def is_halted(
    conn: sqlite3.Connection, *, scope: str, since: str,
) -> bool:
    row = conn.execute(
        "SELECT 1 FROM agent_events WHERE event_type='HaltTriggered'"
        " AND ts>=? AND json_extract(payload_json,'$.scope')=? LIMIT 1",
        (since, scope),
    ).fetchone()
    return row is not None


def clearable_halt(conn: sqlite3.Connection, *, scope: str) -> bool:
    """True when ``scope`` carries a halt a human has not cleared since.

    The ledger is append-only and event order is its truth, so "later than" is
    compared by ``event_id`` (never by text ``ts``: two events written in the
    same second have equal timestamps, and a back-dated clock would invert a
    real recovery). A halt is clearable only by a ``RiskStateChanged`` whose
    payload is ``state=NORMAL`` **and** ``approver='human'`` -- the same token
    ``risk_state.set_state`` requires for a break-glass recovery.

    Recovery is **per account**: a human NORMAL recorded for another account
    cannot clear this scope's halt (the payload carries ``account``). No halt
    at all -> False. A missing/unreadable ``agent_events`` table or any query
    error -> True: a halt whose history cannot be read must be treated as
    still active (fail closed), never silently cleared.
    """
    try:
        row = conn.execute(
            "SELECT"
            " (SELECT MAX(event_id) FROM agent_events"
            "   WHERE event_type='HaltTriggered'"
            "     AND json_extract(payload_json,'$.scope')=?) AS halt_id,"
            " (SELECT MAX(event_id) FROM agent_events"
            "   WHERE event_type='RiskStateChanged'"
            "     AND json_extract(payload_json,'$.state')='NORMAL'"
            "     AND json_extract(payload_json,'$.approver')='human'"
            "     AND json_extract(payload_json,'$.account')=?)"
            "   AS human_normal_id",
            (scope, scope),
        ).fetchone()
    except sqlite3.Error:
        return True
    if row is None:
        return True
    halt_id, human_normal_id = row[0], row[1]
    if halt_id is None:
        return False
    return human_normal_id is None or int(halt_id) > int(human_normal_id)
