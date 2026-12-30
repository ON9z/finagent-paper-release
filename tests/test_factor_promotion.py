"""C4 — near-miss ranking, human-only promotion, cooldown demotion."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from scripts import factor_promotion as fp
from src.agent import factor_registry as fr

DAY = "2026-12-04"


def _market(tmp_path, rows):
    path = tmp_path / "market.db"
    c = sqlite3.connect(str(path))
    c.executescript("""
    CREATE TABLE factor_hypotheses(id INTEGER PRIMARY KEY, name TEXT,
      factor TEXT, status TEXT, metrics TEXT, horizon_days INTEGER,
      direction TEXT);
    CREATE TABLE observation_factor_pnl(factor TEXT, date TEXT, pnl REAL);
    """)
    for i, (factor, gates) in enumerate(rows, 1):
        verdict = {"verdict": "PASS" if all(gates) else "FAIL",
                   "failed_gates": [f"g{j}" for j, ok in enumerate(gates) if not ok],
                   "gates": [{"gate": f"g{j}", "pass": bool(ok)}
                             for j, ok in enumerate(gates)]}
        c.execute("INSERT INTO factor_hypotheses VALUES(?,?,?,?,?,?,?)",
                  (i, factor, factor, "pending", json.dumps({"verdict": verdict}),
                   5, "high"))
    c.commit()
    c.close()
    return str(path)


class _Prereg:
    def __init__(self, entries):
        self._entries = entries

    def entries(self):
        return self._entries


def test_near_miss_ranks_by_gates_passed(tmp_path):
    db = _market(tmp_path, [("weak", [False, False, False]),
                            ("close", [True, True, False]),
                            ("pass", [True, True, True])])
    result = fp.near_miss(db)
    assert result["ok"] is True
    assert result["n_pass"] == 1
    order = [row["factor"] for row in result["rows"]]
    assert order[0] == "pass" and order[-1] == "weak"
    assert result["rows"][0]["passed"] == 3


def test_promote_refuses_without_a_pass(tmp_path):
    db = _market(tmp_path, [("x", [True, False])])
    out = fp.promote("x", approver="a", reviewer="b",
                     replay_path=str(tmp_path / "missing.json"), market_db=db)
    assert out == {"ok": False, "reason": "not_pass",
                   "detail": {"id": 1, "verdict": "FAIL",
                              "failed_gates": ["g1"], "passed": 1, "total": 2}}


def test_promote_requires_distinct_humans(tmp_path):
    db = _market(tmp_path, [("x", [True])])
    out = fp.promote("x", approver="a", reviewer="a",
                     replay_path="x", market_db=db)
    assert out["reason"] == "two_distinct_humans_required"


def test_promote_happy_path_with_replay_and_prereg(tmp_path, monkeypatch):
    db = _market(tmp_path, [("x", [True, True, True])])
    replay = tmp_path / "replay.json"
    replay.write_text(json.dumps({"old": {"net_sharpe": 0.2},
                                  "new": {"net_sharpe": 0.4},
                                  "holdout": True}), encoding="utf-8")
    monkeypatch.setattr(fp, "Preregistry", lambda: _Prereg([{"factor": "x"}]))
    monkeypatch.setattr(fr, "DB", str(tmp_path / "registry.db"))
    monkeypatch.setattr(fp, "STATE", tmp_path / "state.json")
    monkeypatch.setattr(fp, "AUDIT", tmp_path / "audit.jsonl")

    out = fp.promote("x", approver="alice", reviewer="bob",
                     replay_path=str(replay), market_db=db)
    assert out["ok"] is True
    assert fr.state("x")["state"] == "live"


def test_replay_must_beat_old_and_verify_holdout(tmp_path, monkeypatch):
    db = _market(tmp_path, [("x", [True])])
    monkeypatch.setattr(fp, "Preregistry", lambda: _Prereg([{"factor": "x"}]))
    monkeypatch.setattr(fr, "DB", str(tmp_path / "registry.db"))
    replay = tmp_path / "replay.json"
    replay.write_text(json.dumps({"old": {"net_sharpe": 0.4},
                                  "new": {"net_sharpe": 0.3},
                                  "holdout": True}), encoding="utf-8")
    out = fp.promote("x", approver="a", reviewer="b",
                     replay_path=str(replay), market_db=db)
    assert out["reason"] == "replay_not_better"
    replay.write_text(json.dumps({"old": {"net_sharpe": 0.2},
                                  "new": {"net_sharpe": 0.4},
                                  "holdout": False}), encoding="utf-8")
    out = fp.promote("x", approver="a", reviewer="b",
                     replay_path=str(replay), market_db=db)
    assert out["reason"] == "replay_holdout_not_verified"


def test_demote_opens_a_cooldown(tmp_path, monkeypatch):
    db = _market(tmp_path, [("x", [True])])
    monkeypatch.setattr(fr, "DB", str(tmp_path / "registry.db"))
    monkeypatch.setattr(fp, "STATE", tmp_path / "state.json")
    monkeypatch.setattr(fp, "AUDIT", tmp_path / "audit.jsonl")
    monkeypatch.setattr(fp, "Preregistry", lambda: _Prereg([{"factor": "x"}]))

    assert fp.demote("x", reason="coverage", approver="alice")["ok"] is True
    out = fp.promote("x", approver="alice", reviewer="bob",
                     replay_path="x", market_db=db)
    assert out["reason"] == "cooldown"
