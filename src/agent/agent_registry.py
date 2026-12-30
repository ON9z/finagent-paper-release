"""Explicit account registry for the order gateway.

Replaces the old denylist (``FAST_TRACK_ACCOUNTS``) with an allowlist:
unknown accounts are rejected, and every account carries an explicit mode.
"""
from __future__ import annotations

import sqlite3

ACCOUNT_MODES = frozenset({"paper_agent", "paper_research", "real"})


class UnknownAccount(LookupError):
    pass


class AccountDisabled(PermissionError):
    pass


_SCHEMA = """
CREATE TABLE IF NOT EXISTS agent_accounts (
    name            TEXT PRIMARY KEY,
    mode            TEXT NOT NULL CHECK (mode IN ('paper_agent','paper_research','real')),
    enabled         INTEGER NOT NULL DEFAULT 0,
    initial_capital REAL NOT NULL,
    notes           TEXT NOT NULL DEFAULT ''
);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA)
    conn.commit()


def register_account(
    conn: sqlite3.Connection, name: str, mode: str, initial_capital: float,
    *, enabled: bool = False, notes: str = "",
) -> None:
    if mode not in ACCOUNT_MODES:
        raise ValueError(f"invalid account mode: {mode!r}")
    conn.execute(
        "INSERT INTO agent_accounts(name, mode, enabled, initial_capital, notes)"
        " VALUES(?,?,?,?,?)"
        " ON CONFLICT(name) DO UPDATE SET mode=excluded.mode,"
        " enabled=excluded.enabled, initial_capital=excluded.initial_capital,"
        " notes=excluded.notes",
        (name, mode, 1 if enabled else 0, float(initial_capital), notes),
    )
    conn.commit()


def get_account(conn: sqlite3.Connection, name: str) -> dict:
    row = conn.execute("SELECT * FROM agent_accounts WHERE name=?", (name,)).fetchone()
    if row is None:
        raise UnknownAccount(f"account not registered: {name!r}")
    return dict(row)


def set_enabled(conn: sqlite3.Connection, name: str, enabled: bool) -> None:
    get_account(conn, name)
    conn.execute("UPDATE agent_accounts SET enabled=? WHERE name=?",
                 (1 if enabled else 0, name))
    conn.commit()


def seed_defaults(conn: sqlite3.Connection) -> None:
    """Seed the three known accounts; all start disabled."""
    register_account(conn, "main_paper", "paper_research", 50_000.0,
                     enabled=False, notes="猎豹研究轨：只产信号")
    register_account(conn, "portfolio_2", "paper_research", 500_000.0,
                     enabled=False, notes="鳄鱼研究轨：只产信号")
    register_account(conn, "agent_paper", "paper_agent", 100_000.0,
                     enabled=False, notes="完全体纸面账户：P1 前保持禁用")
