"""The only path through which a paper order may be submitted.

Validation order is fixed and observable:
account -> mode -> decision -> decision/intent consistency -> snapshot ->
expiry -> idempotency -> risk -> submit -> fill/reject.

LLM code never imports this module's ``submit`` with an order it built itself;
LLM output is a proposal, not an order.
"""
from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from src.agent.agent_registry import UnknownAccount, get_account
from src.agent.decision_ledger import append_event, reserve_order_key, utc_now
from src.agent.kill_switch import SOURCE_MAX_AGE_SECONDS
from src.agent.pit_snapshot import SnapshotNotFound, get_snapshot, is_fresh
from src.utils.logging_config import get_logger

logger = get_logger(__name__)

REAL_TRADING_ENABLED = False

UNKNOWN_ACCOUNT = "unknown_account"
ACCOUNT_DISABLED = "account_disabled"
REAL_TRADING_DISABLED = "real_trading_disabled"
DECISION_NOT_FOUND = "decision_not_found"
DECISION_MISMATCH = "decision_mismatch"
MISSING_SNAPSHOT = "missing_snapshot"
STALE_SNAPSHOT = "stale_snapshot"
EXPIRED = "expired"
DUPLICATE_KEY = "duplicate_key"
RISK_REJECTED = "risk_rejected"
INVALID_INTENT = "invalid_intent"


@dataclass(frozen=True)
class OrderIntent:
    decision_id: str
    account: str
    symbol: str
    side: str
    quantity: int
    data_snapshot_id: str
    expires_at: str
    idempotency_key: str
    order_type: str = "MARKET"
    limit_price: float | None = None
    notes: str = ""


@dataclass(frozen=True)
class OrderResult:
    success: bool
    status: str
    order_id: str
    reason: str


class BrokerProtocol(Protocol):
    def place_order(self, **kwargs) -> dict: ...


class RiskChecker(Protocol):
    def check(self, conn: sqlite3.Connection, intent: OrderIntent) -> tuple[bool, str]: ...


class RiskStateChecker(Protocol):
    def __call__(
        self, conn: sqlite3.Connection, intent: OrderIntent,
    ) -> tuple[bool, str]: ...


class AllowAllRisk:
    def check(self, conn: sqlite3.Connection, intent: OrderIntent) -> tuple[bool, str]:
        return True, ""


def _parse_tz(value: str, field: str) -> datetime:
    try:
        dt = datetime.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{field} must be ISO-8601: {value!r}") from exc
    if dt.tzinfo is None:
        raise ValueError(f"{field} must include a timezone: {value!r}")
    return dt


def _reject(conn, intent, reason: str, detail: str = "") -> OrderResult:
    append_event(conn, "OrderRejected", {
        "decision_id": intent.decision_id, "account": intent.account,
        "symbol": intent.symbol, "reason": reason, "detail": detail,
        "idempotency_key": intent.idempotency_key,
    }, decision_id=intent.decision_id, actor="order_gateway")
    return OrderResult(False, "REJECTED", "", reason)


class OrderGateway:
    def __init__(
        self, conn: sqlite3.Connection, broker_factory,
        *, risk_checker: RiskChecker | None = None,
        risk_state_checker: RiskStateChecker | None = None,
        max_snapshot_age_seconds: int = 900, now_fn=utc_now,
    ):
        self._conn = conn
        self._broker_factory = broker_factory
        self._risk = risk_checker or AllowAllRisk()
        self._risk_state = risk_state_checker
        self._max_age = int(max_snapshot_age_seconds)
        self._now = now_fn

    def submit(self, intent: OrderIntent) -> OrderResult:
        """Run the fixed validation chain, then place the order.

        A risk-rejected order has already burned its idempotency key by design.
        """
        if intent.side not in ("BUY", "SELL") or int(intent.quantity) <= 0:
            return _reject(self._conn, intent, INVALID_INTENT,
                           "side must be BUY/SELL and quantity > 0")

        try:
            account = get_account(self._conn, intent.account)
        except UnknownAccount:
            return _reject(self._conn, intent, UNKNOWN_ACCOUNT, intent.account)

        if account["mode"] == "real":
            if not REAL_TRADING_ENABLED:
                return _reject(self._conn, intent, REAL_TRADING_DISABLED, "")
        elif account["mode"] == "paper_research" or not int(account["enabled"]):
            return _reject(self._conn, intent, ACCOUNT_DISABLED,
                           f"mode={account['mode']} enabled={account['enabled']}")

        row = self._conn.execute(
            "SELECT payload_json FROM agent_events WHERE decision_id=?"
            " AND event_type='DecisionProposed' ORDER BY event_id LIMIT 1",
            (intent.decision_id,),
        ).fetchone()
        if row is None:
            return _reject(self._conn, intent, DECISION_NOT_FOUND, intent.decision_id)

        # The order must be the one the decision proposed. Without this the
        # gateway only proves *a* decision exists, so a portfolio_2 SELL
        # decision would authorise an agent_paper BUY on a different symbol.
        # A field absent from (or null in) the proposal is not a mismatch:
        # legacy/manual decisions may carry only ``account``.
        try:
            proposal = json.loads(row[0])
        except (TypeError, ValueError):
            proposal = {}
        if not isinstance(proposal, dict):
            proposal = {}
        for field, expected in (("account", intent.account),
                                ("symbol", intent.symbol),
                                ("intent", intent.side)):
            actual = proposal.get(field)
            if actual is not None and actual != expected:
                return _reject(
                    self._conn, intent, DECISION_MISMATCH,
                    f"{field}: decision={actual!r} intent={expected!r}")

        if not intent.data_snapshot_id:
            return _reject(self._conn, intent, MISSING_SNAPSHOT, "")
        try:
            snap = get_snapshot(self._conn, intent.data_snapshot_id)
        except SnapshotNotFound:
            return _reject(self._conn, intent, MISSING_SNAPSHOT, intent.data_snapshot_id)
        # Use the source's own budget: a daily/decision snapshot is fresh for a
        # day, an intraday feed for minutes. One global budget rejects both too
        # eagerly and (worse) can accept an intraday source that should be stale.
        max_age = SOURCE_MAX_AGE_SECONDS.get(
            str(snap.get("source") or ""), self._max_age)
        if not is_fresh(snap, max_age, now=self._now()):
            return _reject(self._conn, intent, STALE_SNAPSHOT, snap["event_time"])

        try:
            expires = _parse_tz(intent.expires_at, "expires_at")
            now = _parse_tz(self._now(), "now")
        except ValueError as exc:
            return _reject(self._conn, intent, INVALID_INTENT, str(exc))
        if now > expires:
            return _reject(self._conn, intent, EXPIRED, intent.expires_at)

        if not reserve_order_key(self._conn, intent.idempotency_key, intent.decision_id):
            return _reject(self._conn, intent, DUPLICATE_KEY, intent.idempotency_key)

        if self._risk_state is not None:
            try:
                ok, why = self._risk_state(self._conn, intent)
            except Exception as exc:  # a broken checker rejects, never aborts the tick
                logger.exception("risk_state_checker failed")
                return _reject(self._conn, intent, "risk_state_checker_error", repr(exc))
            append_event(self._conn, "GateEvaluated", {
                "gate": "risk_state", "passed": bool(ok), "reason": why,
            }, decision_id=intent.decision_id, actor="risk_state")
            if not ok:
                return _reject(self._conn, intent, why, why)

        ok, why = self._risk.check(self._conn, intent)
        append_event(self._conn, "RiskChecked", {
            "passed": ok, "reason": why,
        }, decision_id=intent.decision_id, actor="risk")
        if not ok:
            return _reject(self._conn, intent, RISK_REJECTED, why)

        # Replay/audit needs the exact PIT snapshot and expiry the order was
        # bound to, plus the account mode used to authorise it.
        order_payload = {
            "decision_id": intent.decision_id, "account": intent.account,
            "symbol": intent.symbol, "side": intent.side,
            "quantity": intent.quantity, "order_type": intent.order_type,
            "limit_price": intent.limit_price, "idempotency_key": intent.idempotency_key,
            "data_snapshot_id": intent.data_snapshot_id,
            "expires_at": intent.expires_at,
            "account_mode": account["mode"],
        }
        append_event(self._conn, "OrderIntent", dict(order_payload),
                     decision_id=intent.decision_id, actor="order_gateway")
        append_event(self._conn, "OrderSubmitted", dict(order_payload),
                     decision_id=intent.decision_id, actor="order_gateway")

        # Broker construction can fail (bad account config, missing portfolio):
        # it must produce an OrderRejected too, not leave a phantom submit.
        try:
            broker = self._broker_factory(intent.account)
        except Exception as exc:
            logger.exception("broker_factory failed")
            append_event(self._conn, "OrderRejected", {
                "decision_id": intent.decision_id, "account": intent.account,
                "symbol": intent.symbol, "reason": "broker_factory_exception",
                "detail": repr(exc), "idempotency_key": intent.idempotency_key,
            }, decision_id=intent.decision_id, actor="order_gateway")
            return OrderResult(False, "REJECTED", "", "broker_factory_exception")

        try:
            raw = broker.place_order(
                symbol=intent.symbol, direction=intent.side,
                quantity=intent.quantity, order_type=intent.order_type,
                limit_price=intent.limit_price, notes=intent.notes,
            )
        except Exception as exc:  # broker failure must be visible, not silent
            logger.exception("broker.place_order failed")
            append_event(self._conn, "OrderRejected", {
                "decision_id": intent.decision_id, "account": intent.account,
                "symbol": intent.symbol, "reason": "broker_exception",
                "detail": repr(exc), "idempotency_key": intent.idempotency_key,
            }, decision_id=intent.decision_id, actor="order_gateway")
            return OrderResult(False, "REJECTED", "", f"broker_exception: {exc!r}")

        order_id = str(raw.get("order_id", ""))
        if raw.get("success"):
            append_event(self._conn, "OrderFilled", {
                "decision_id": intent.decision_id, "account": intent.account,
                "symbol": intent.symbol, "order_id": order_id,
                "status": raw.get("status", "FILLED"),
                "idempotency_key": intent.idempotency_key,
                "raw": raw,
            }, decision_id=intent.decision_id, actor="broker")
            return OrderResult(True, raw.get("status", "FILLED"), order_id, "")

        append_event(self._conn, "OrderRejected", {
            "decision_id": intent.decision_id, "account": intent.account,
            "symbol": intent.symbol, "order_id": order_id,
            "reason": raw.get("reason", "broker_rejected"),
            "idempotency_key": intent.idempotency_key,
        }, decision_id=intent.decision_id, actor="broker")
        return OrderResult(False, raw.get("status", "REJECTED"), order_id,
                           raw.get("reason", "broker_rejected"))
