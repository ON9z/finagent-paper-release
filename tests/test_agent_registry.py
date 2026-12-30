from __future__ import annotations

import pytest

from src.agent.agent_registry import (
    UnknownAccount, get_account, init_schema,
    register_account, seed_defaults, set_enabled,
)
from src.agent.decision_ledger import connect


@pytest.fixture()
def conn(tmp_path):
    c = connect(tmp_path / "events.db")
    init_schema(c)
    yield c
    c.close()


def test_register_and_get(conn):
    register_account(conn, "agent_paper", "paper_agent", 100_000.0, enabled=True)
    a = get_account(conn, "agent_paper")
    assert a["mode"] == "paper_agent"
    assert a["enabled"] == 1
    assert a["initial_capital"] == 100_000.0


def test_unknown_account_raises(conn):
    with pytest.raises(UnknownAccount):
        get_account(conn, "nope")


def test_invalid_mode_rejected(conn):
    with pytest.raises(ValueError):
        register_account(conn, "x", "yolo", 1.0)


def test_seed_defaults_keeps_research_read_only(conn):
    seed_defaults(conn)
    assert get_account(conn, "main_paper")["mode"] == "paper_research"
    assert get_account(conn, "portfolio_2")["enabled"] == 0
    assert get_account(conn, "agent_paper")["enabled"] == 0


def test_set_enabled(conn):
    register_account(conn, "agent_paper", "paper_agent", 1.0, enabled=False)
    set_enabled(conn, "agent_paper", True)
    assert get_account(conn, "agent_paper")["enabled"] == 1
