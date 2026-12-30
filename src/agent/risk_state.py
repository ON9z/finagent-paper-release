"""Account-level risk state: NORMAL / REDUCE_ONLY / HALT_ALL.

REDUCE_ONLY is an account/strategy-level state, not an order filter: it blocks
new/increased exposure but allows cancel + reduce-only sells. HALT_ALL is only
entered by a human break-glass, never automatically in O0.

Recovery is a state-machine edge, not a plain write (spec §4.7 / I17): a
degraded account returns to NORMAL only with the approval the spec names --
human break-glass from HALT_ALL, or the risk officer plus two passing health
checks from REDUCE_ONLY. Agents cannot talk themselves back to NORMAL.
"""
from __future__ import annotations

import sqlite3
from enum import Enum

from src.agent.decision_ledger import append_event, utc_now
from src.utils.logging_config import get_logger

logger = get_logger(__name__)


class RiskState(str, Enum):
    NORMAL = "NORMAL"
    REDUCE_ONLY = "REDUCE_ONLY"
    HALT_ALL = "HALT_ALL"


_SCHEMA = """
CREATE TABLE IF NOT EXISTS agent_risk_state (
    account      TEXT PRIMARY KEY,
    state        TEXT NOT NULL CHECK (state IN ('NORMAL','REDUCE_ONLY','HALT_ALL')),
    reason       TEXT NOT NULL DEFAULT '',
    changed_by   TEXT NOT NULL DEFAULT '',
    changed_at   TEXT NOT NULL
);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA)
    conn.commit()


def get_state(conn: sqlite3.Connection, account: str = "agent_paper") -> RiskState:
    row = conn.execute("SELECT state FROM agent_risk_state WHERE account=?", (account,)).fetchone()
    return RiskState(row["state"]) if row else RiskState.NORMAL


def set_state(conn: sqlite3.Connection, state: RiskState, reason: str,
              actor: str, account: str = "agent_paper", *,
              approver: str | None = None, health_checks: int = 0) -> None:
    """Persist a transition, enforcing the recovery rule from spec §4.7.

    Every transition is allowed except recovery to NORMAL:

    * ``HALT_ALL -> NORMAL`` requires ``approver == "human"`` (break-glass);
    * ``REDUCE_ONLY -> NORMAL`` requires ``approver == "risk_officer"`` and at
      least two consecutive passing health checks.

    A **non-human** attempt to leave HALT_ALL is ignored entirely (no state
    change, no event): a human break-glass halt outranks every automatic
    transition, so an agent failure must not silently weaken it.

    A forbidden transition raises ``ValueError`` **before** any write, so both
    the stored state and the append-only event log stay unchanged.
    """
    current = get_state(conn, account)
    if (current == RiskState.HALT_ALL and actor != "human"
            and state != RiskState.HALT_ALL):
        logger.info(
            "risk state change ignored: HALT_ALL is human-only "
            "(target=%s actor=%s account=%s reason=%s)",
            state.value, actor, account, reason)
        return
    if state == RiskState.NORMAL and current == RiskState.HALT_ALL:
        if approver != "human":
            raise ValueError(
                "HALT_ALL -> NORMAL requires human approval "
                f"(approver={approver!r})"
            )
    elif state == RiskState.NORMAL and current == RiskState.REDUCE_ONLY:
        try:
            checks = int(health_checks)
        except (TypeError, ValueError):
            checks = 0
        if approver != "risk_officer" or checks < 2:
            raise ValueError(
                "REDUCE_ONLY -> NORMAL requires risk_officer approval and "
                f">=2 health checks (approver={approver!r}, "
                f"health_checks={health_checks!r})"
            )

    now = utc_now()
    conn.execute(
        "INSERT INTO agent_risk_state(account,state,reason,changed_by,changed_at)"
        " VALUES(?,?,?,?,?) ON CONFLICT(account) DO UPDATE SET"
        " state=excluded.state, reason=excluded.reason, changed_by=excluded.changed_by,"
        " changed_at=excluded.changed_at",
        (account, state.value, reason, actor, now),
    )
    # ``approver`` is published when one was named, not only enforced in
    # process: ``kill_switch.clearable_halt`` reads it to decide whether a
    # halt was cleared by a human recovery. An automatic transition has no
    # approver, so no key is written (the payload shape for it is unchanged).
    payload = {
        "account": account, "state": state.value, "reason": reason,
        "actor": actor,
    }
    if approver is not None:
        payload["approver"] = approver
    append_event(conn, "RiskStateChanged", payload, actor=actor)
    conn.commit()


def classify_order(side: str, qty: int, available_qty: int) -> int:
    """Risk delta: +1 = opens/increases exposure, -1 = reduce-only sell.

    A SELL above ``available_qty`` is +1 because it needs stock the account
    does not hold (A-share long-only, T+1): it is not a reduce.
    """
    if side == "BUY":
        return +1
    if side == "SELL":
        return -1 if int(qty) <= int(available_qty) else +1
    raise ValueError(f"invalid side: {side!r}")


def _available(conn: sqlite3.Connection, account: str, symbol: str) -> int:
    row = conn.execute(
        "SELECT s.available_qty FROM sim_positions s JOIN sim_portfolios p"
        " ON p.id=s.portfolio_id WHERE p.name=? AND s.symbol=?", (account, symbol),
    ).fetchone()
    return int(row["available_qty"] or 0) if row else 0


def check_order(conn: sqlite3.Connection, intent, market_conn: sqlite3.Connection) -> tuple[bool, str]:
    """Decide whether ``intent`` may go to the broker in the current state.

    Two independent rules, in this order:

    1. **An oversell is refused in every state, including NORMAL.** A SELL above
       ``available_qty`` would need stock the account does not hold (T+1 /
       long-only); the shadow broker does not catch it, so the gate must.
    2. The state filter: HALT_ALL refuses every automatic order, REDUCE_ONLY
       refuses anything with a positive risk delta (:func:`classify_order`).
    """
    state = get_state(conn, intent.account)
    # Only a SELL needs the position lookup; a BUY never depends on market_conn.
    avail = _available(market_conn, intent.account, intent.symbol) \
        if intent.side == "SELL" else 0
    # classify_order is the single encoding of the +1 / -1 exposure policy:
    # BUY (=+1) and SELL above available (=+1) carry positive risk.
    delta = classify_order(intent.side, intent.quantity, avail)
    if intent.side == "SELL" and delta > 0:
        return False, "over_available"
    if state == RiskState.HALT_ALL:
        return False, "risk_state_halt_all"
    if state == RiskState.NORMAL:
        return True, ""
    if delta > 0:
        return False, "risk_state_reduce_only"
    return True, ""
