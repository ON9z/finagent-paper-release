# -*- coding: utf-8 -*-
import sqlite3

from src.thesis import shadow_audit


def test_shadow_audit_detects_shadow_no_fill(tmp_path):
    db = tmp_path / "e.db"
    c = sqlite3.connect(db)
    c.executescript("""
    CREATE TABLE agent_accounts(name TEXT, mode TEXT, enabled INT);
    CREATE TABLE agent_order_projection(account TEXT, status TEXT, fill_json TEXT);
    CREATE TABLE agent_events(event_type TEXT);
    INSERT INTO agent_accounts VALUES('agent_paper','paper_agent',1);
    INSERT INTO agent_order_projection VALUES('agent_paper','REJECTED',NULL);
    INSERT INTO agent_events VALUES('OrderSubmitted');
    INSERT INTO agent_events VALUES('OrderRejected');
    """)
    c.commit(); c.close()
    out = shadow_audit.audit(str(db))
    assert out["checks"] == {
        "agent_paper_no_fills": True,
        "no_real_account": True,
        "no_fill_payload": True}
