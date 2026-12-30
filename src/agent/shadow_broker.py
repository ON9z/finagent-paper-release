"""Shadow broker: exercises the full OrderGateway path without executing.

It returns ``success=False / status='SHADOW' / reason='shadow_no_execution'``
so the gateway records ``OrderSubmitted`` + ``OrderRejected`` and never writes
an ``OrderFilled``. That keeps reconciliation honest (no phantom fills) while
still proving that account, decision, snapshot, expiry and idempotency checks
were applied.

This is the adapter to use while wiring ``orchestrator`` / ``trading_daemon``
under a feature flag: flag on + shadow broker = observable intents, zero
portfolio mutation.
"""
from __future__ import annotations


class ShadowBroker:
    def __init__(self, name: str = "shadow"):
        self.name = name
        self.calls: list[dict] = []

    def place_order(self, **kwargs) -> dict:
        self.calls.append(dict(kwargs))
        return {
            "success": False,
            "order_id": "",
            "status": "SHADOW",
            "reason": "shadow_no_execution",
        }
