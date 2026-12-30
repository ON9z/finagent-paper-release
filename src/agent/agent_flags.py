"""Feature flags for the agent control plane.

All default to OFF so importing/wiring this module cannot change behavior.
Set the environment variable to ``1/true/yes/on`` to enable.
"""
from __future__ import annotations

import os

_TRUE = {"1", "true", "yes", "on"}


def flag(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in _TRUE


AGENT_LEDGER_ENABLED = flag("AGENT_LEDGER_ENABLED", False)
AGENT_GATEWAY_ENABLED = flag("AGENT_GATEWAY_ENABLED", False)
AGENT_SHADOW_MODE = flag("AGENT_SHADOW_MODE", True)
