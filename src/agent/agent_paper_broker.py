"""Broker wrapper that only serves the ``agent_paper`` portfolio.

It refuses any other portfolio name, so wiring the agent path cannot
accidentally place an order in the two research accounts.
"""
from __future__ import annotations


class AgentPaperBroker:
    def __init__(self, portfolio, *, broker_factory=None, allowed=None):
        self._name = (
            getattr(portfolio, "_pf_name", None)
            or getattr(portfolio, "name", None)
            or ""
        )
        # The guard is the point: a wrong portfolio (research accounts) must be
        # refused. The basket path passes its own single-account allowlist; the
        # default remains exactly ``agent_paper``.
        self._allowed = frozenset(allowed) if allowed else frozenset({"agent_paper"})
        if broker_factory is None:
            from src.simulation.paper_broker import PaperBroker
            broker_factory = PaperBroker
        self._broker = broker_factory(portfolio)

    @property
    def account_name(self) -> str:
        return self._name

    def place_order(self, **kwargs) -> dict:
        if self._name not in self._allowed:
            raise PermissionError(
                f"AgentPaperBroker refuses account {self._name!r}; "
                f"allowed={sorted(self._allowed)}"
            )
        return self._broker.place_order(**kwargs)
