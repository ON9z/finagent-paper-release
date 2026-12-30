# -*- coding: utf-8 -*-
"""Read-only audit of existing shadow agent orders."""
from __future__ import annotations

import sqlite3


def audit(db_path: str) -> dict:
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        accounts = {name: {"mode": mode, "enabled": bool(enabled)}
                    for name, mode, enabled in conn.execute(
                        "SELECT name, mode, enabled FROM agent_accounts")}
        orders = {}
        for account, status, n in conn.execute(
                "SELECT account, status, COUNT(*) FROM agent_order_projection"
                " GROUP BY account, status"):
            orders.setdefault(account, {})[status] = n
        filled = conn.execute(
            "SELECT COUNT(*) FROM agent_order_projection"
            " WHERE fill_json IS NOT NULL AND fill_json!=''").fetchone()[0]
        events = {t: n for t, n in conn.execute(
            "SELECT event_type, COUNT(*) FROM agent_events GROUP BY event_type")}
    finally:
        conn.close()
    agent_paper = orders.get("agent_paper", {})
    return {
        "accounts": accounts,
        "orders": orders,
        "fill_payload_rows": int(filled),
        "events": events,
        "checks": {
            "agent_paper_no_fills": agent_paper.get("FILLED", 0) == 0,
            "no_real_account": all(a.get("mode") != "real"
                                   for a in accounts.values()),
            "no_fill_payload": int(filled) == 0,
        },
    }
