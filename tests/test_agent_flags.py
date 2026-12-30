from __future__ import annotations

from src.agent.agent_flags import AGENT_GATEWAY_ENABLED, AGENT_SHADOW_MODE, flag


def test_defaults_are_off(monkeypatch):
    monkeypatch.delenv("AGENT_GATEWAY_ENABLED", raising=False)
    assert flag("AGENT_GATEWAY_ENABLED") is False
    assert AGENT_GATEWAY_ENABLED is False
    assert AGENT_SHADOW_MODE is True


def test_env_true(monkeypatch):
    monkeypatch.setenv("AGENT_GATEWAY_ENABLED", "1")
    assert flag("AGENT_GATEWAY_ENABLED") is True


def test_env_falsey_strings(monkeypatch):
    for raw in ("0", "false", "no", "off", ""):
        monkeypatch.setenv("AGENT_GATEWAY_ENABLED", raw)
        assert flag("AGENT_GATEWAY_ENABLED") is False
