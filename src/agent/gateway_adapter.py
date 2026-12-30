"""Glue between trading code and the OrderGateway.

Keeps the trading modules thin: they provide a signal, this module builds a
deterministic ``OrderIntent`` (decision id, PIT snapshot, expiry, idempotency),
routes the account to a broker (shadow / agent_paper / reject), and submits.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone

from src.agent import risk_state as _risk_state
from src.agent.agent_paper_broker import AgentPaperBroker
from src.agent.decision_ledger import append_event, utc_now
from src.agent.kill_switch import check_kill_switch
from src.agent.order_gateway import OrderGateway, OrderIntent, OrderResult
from src.agent.shadow_broker import ShadowBroker


def build_intent(
    *, decision_id: str, account: str, symbol: str, side: str, quantity: int,
    snapshot_id: str, ttl_seconds: int = 300, order_type: str = "MARKET",
    limit_price: float | None = None, notes: str = "",
    now: datetime | None = None,
) -> OrderIntent:
    if ttl_seconds <= 0:
        raise ValueError("ttl_seconds must be > 0")
    base = now or datetime.now(timezone.utc)
    expires = base + timedelta(seconds=ttl_seconds)
    # Stable business idempotency key: it doubles as the client-side order id
    # (stored in agent_order_keys.idempotency_key). Retries and attempts reuse
    # it unchanged; never derive a new key per attempt.
    key = f"{decision_id}:{symbol}:{side}:{int(quantity)}:{order_type}"
    return OrderIntent(
        decision_id=decision_id,
        account=account,
        symbol=symbol,
        side=side,
        quantity=int(quantity),
        data_snapshot_id=snapshot_id,
        expires_at=expires.isoformat(timespec="seconds"),
        idempotency_key=key,
        order_type=order_type,
        limit_price=limit_price,
        notes=notes,
    )


PAPER_ACCOUNTS = frozenset({"agent_paper", "basket_paper"})
STRATEGY_PAPER_PREFIX = "strategy_paper_"


def is_paper_account(account: str) -> bool:
    """Set membership plus the per-version strategy paper prefix."""
    return (isinstance(account, str)
            and (account in PAPER_ACCOUNTS
                 or account.startswith(STRATEGY_PAPER_PREFIX)))


def broker_factory(account: str, *, shadow: bool, portfolio_loader):
    if shadow:
        return ShadowBroker()
    if is_paper_account(account):
        portfolio = portfolio_loader(account)
        # The broker keeps a per-account allowlist, so a loader bug cannot route
        # the basket order into the org account (or vice versa).
        return AgentPaperBroker(portfolio, allowed={account})
    raise ValueError(
        f"refusing to place orders for account {account!r}: "
        f"paper accounts are {sorted(PAPER_ACCOUNTS)} or "
        f"{STRATEGY_PAPER_PREFIX}* when shadow=False"
    )


def backfill_decision_id(market_conn: sqlite3.Connection, order_id, decision_id: str) -> bool:
    """Attach decision_id to sim_orders; return True if written.

    If the migration has not been applied yet, this is a no-op (the column is
    added by a separate migration task).
    """
    try:
        cur = market_conn.execute(
            "UPDATE sim_orders SET decision_id=? WHERE id=?",
            (decision_id, int(order_id)),
        )
        market_conn.commit()
        return cur.rowcount > 0
    except sqlite3.OperationalError as exc:
        if "no such column" in str(exc):
            return False
        raise


def submit_signal(
    conn: sqlite3.Connection,
    *,
    intent_kwargs: dict,
    shadow: bool = True,
    portfolio_loader,
    market_conn: sqlite3.Connection | None = None,
    risk_checker=None,
    max_snapshot_age_seconds: int = 900,
    now_fn=utc_now,
    required_sources: dict[str, int] | None = None,
) -> OrderResult:
    """Build an intent and route it through the gateway.

    ``market_conn`` is the market/portfolio DB the risk-state checker reads. It
    is required when ``shadow=False``: omitting it would silently disable the
    REDUCE_ONLY/HALT_ALL gate (fail-open). With ``shadow=True`` it may be
    omitted, because no real order can be placed on that path.

    When ``required_sources`` is given (source -> max-age seconds) and
    ``market_conn`` is available, the kill switch first validates each source's
    own watermark, so a fresh unrelated feed cannot mask a stale one.
    """
    if not shadow and market_conn is None:
        raise ValueError("market_conn is required when shadow=False")
    intent = build_intent(**intent_kwargs)

    if required_sources is not None and market_conn is not None:
        reasons = check_kill_switch(
            conn, market_conn=market_conn,
            required_sources=required_sources, now=now_fn())
        if reasons:
            append_event(conn, "OrderRejected", {
                "decision_id": intent.decision_id, "account": intent.account,
                "symbol": intent.symbol, "reason": "stale_snapshot",
                "detail": ";".join(reasons),
                "idempotency_key": intent.idempotency_key,
            }, decision_id=intent.decision_id, actor="gateway_adapter")
            return OrderResult(False, "REJECTED", "", "stale_snapshot")

    gw = OrderGateway(
        conn,
        lambda account: broker_factory(
            account, shadow=shadow, portfolio_loader=portfolio_loader),
        risk_checker=risk_checker,
        risk_state_checker=(lambda c, i: _risk_state.check_order(c, i, market_conn))
        if market_conn is not None else None,
        max_snapshot_age_seconds=max_snapshot_age_seconds,
        now_fn=now_fn,
    )
    result = gw.submit(intent)
    if result.success and market_conn is not None and result.order_id:
        backfill_decision_id(market_conn, result.order_id, intent.decision_id)
    return result
