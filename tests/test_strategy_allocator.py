# -*- coding: utf-8 -*-
"""Cross-strategy allocation: eligibility, caps, honest no_eligible."""
from __future__ import annotations

import json
import sqlite3

from src.portfolio.allocator import build_allocation
from src.research import ledger, strategy_library as lib, strategy_paper as sp
from src.research.spec import canonical_hash, validate_spec


def _db(tmp_path, short=True):
    p = tmp_path / "m.db"
    c = sqlite3.connect(p)
    c.executescript("""
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT);
    CREATE TABLE sim_daily_snapshots(portfolio_id INTEGER, date TEXT,
      total_value REAL, daily_return REAL);
    INSERT INTO sim_portfolios VALUES(10,'strategy_paper_a_v1');
    INSERT INTO sim_portfolios VALUES(11,'strategy_paper_b_v1');
    INSERT INTO sim_portfolios VALUES(12,'strategy_paper_c_v1');
    INSERT INTO sim_portfolios VALUES(13,'basket_paper');
    """)
    for pid, drift in ((10, 0.001), (11, -0.001)):
        for i in range(25):
            c.execute("INSERT INTO sim_daily_snapshots VALUES(?,?,?,?)",
                      (pid, f"2026-11-{i + 1:02d}", 200000 + drift * i * 100,
                       drift))
    if short:
        c.execute("INSERT INTO sim_daily_snapshots VALUES(12,'2026-11-01',"
                  "200000,0.0)")
    else:
        for i in range(25):
            c.execute("INSERT INTO sim_daily_snapshots VALUES(12,?,?,?)",
                      (f"2026-11-{i + 1:02d}", 200000, 0.0))
    c.commit()
    c.close()
    return p


def test_eligible_accounts_are_weighted_with_caps(tmp_path):
    out = build_allocation(str(_db(tmp_path)), as_of="2026-12-07",
                           min_days=20, max_single=0.40,
                           require_verdict=False)
    assert out["status"] == "ok"
    assert set(out["weights"]) == {"strategy_paper_a_v1", "strategy_paper_b_v1"}
    assert sum(out["weights"].values()) <= 1.0 + 1e-12
    assert max(out["weights"].values()) <= 0.40 + 1e-12
    rejected = {r["name"]: r["reason"] for r in out["rejected"]}
    assert "strategy_paper_c_v1" in rejected
    assert "basket_paper" not in out["weights"]


def test_no_eligible_is_an_explicit_state(tmp_path):
    p = _db(tmp_path, short=True)
    out = build_allocation(str(p), as_of="2026-12-07", min_days=100, require_verdict=False)
    assert out["status"] == "no_eligible"
    assert out["weights"] == {}
    assert out["rejected"]


def test_no_eligible_is_persisted(tmp_path):
    p = _db(tmp_path, short=True)
    out = build_allocation(str(p), as_of="2026-12-07", min_days=100,
                           out_dir=tmp_path / "allocator", require_verdict=False)
    assert out["status"] == "no_eligible"
    assert (tmp_path / "allocator" / "2026-12-07.json").is_file()
    assert (tmp_path / "panel" / "strategy_allocation.json").is_file()


def _weak_fixture(tmp_path, verdict="WEAK_PASS"):
    root = tmp_path / "research"; root.mkdir()
    spec = validate_spec({
        "spec_version": 1, "universe": "all", "start": "2024-01-01",
        "end": "2024-06-30",
        "score": {"terms": [{"factor": "ret", "params": {"days": 5},
                             "weight": 1.0, "transform": "rank"}],
                  "winsor": [0.0, 1.0], "nan_policy": "drop"},
        "portfolio": {"top_k": 5, "weighting": "equal", "rebalance_days": 5,
                      "max_weight": 1.0, "industry_cap": 1.0},
        "regime": None,
        "risk": {"stop_loss_pct": None, "trailing_pct": None,
                 "time_stop_days": None, "cash_floor": 0.0},
        "execution": {"signal_lag_days": 1, "fill": "next_close", "lot": 100},
        "benchmark": "000300"})
    lib.create("w", spec, protocol_id="abcdef123456",
               data_start=spec["start"], data_end=spec["end"],
               git_sha="deadbeef", author="human", root=root)
    conn = sqlite3.connect(root / "ledger.db")
    ledger.init_schema(conn)
    ledger.record(conn, {
        "protocol_id": "abcdef123456", "spec_hash": canonical_hash(spec),
        "git_sha": "deadbeef", "data_start": spec["start"],
        "data_end": spec["end"], "mechanism_family": "w",
        "metrics_json": {"verdict": verdict, "dsr": 0.253, "pbo": 0.333},
        "gate_margins_json": {"dsr": {"passed": False},
                              "pbo": {"passed": False}},
        "verdict": verdict, "duration_s": 0.0,
    }, jsonl_path=root / "experiments.jsonl")
    conn.close()
    market = tmp_path / "market.db"
    c = sqlite3.connect(market)
    c.executescript("""
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT);
    CREATE TABLE sim_daily_snapshots(portfolio_id INTEGER, date TEXT,
      total_value REAL, daily_return REAL);
    """)
    account = sp.account_for("w", 1)
    c.execute("INSERT INTO sim_portfolios VALUES(1,?)", (account,))
    for i in range(25):
        c.execute("INSERT INTO sim_daily_snapshots VALUES(1,?,?,?)",
                  (f"2026-11-{i + 1:02d}", 200000, 0.001))
    c.commit(); c.close()
    return market, root


def test_weak_pass_is_not_silently_allocated(tmp_path):
    market, root = _weak_fixture(tmp_path)
    out = build_allocation(str(market), as_of="2026-12-07",
                           research_root=str(root),
                           ledger_db=str(root / "ledger.db"))
    assert out["status"] == "no_eligible"
    assert out["weights"] == {}
    rejected = out["rejected"][0]
    assert rejected["reason"] == "weak_pass"
    assert rejected["ledger_verdict"] == "WEAK_PASS"
    assert "dsr" in rejected["failed_gates"]


def test_weak_pass_is_capped_only_with_explicit_opt_in(tmp_path):
    market, root = _weak_fixture(tmp_path)
    out = build_allocation(str(market), as_of="2026-12-07",
                           research_root=str(root),
                           ledger_db=str(root / "ledger.db"),
                           allow_weak_pass=True, weak_cap=0.05)
    assert out["status"] == "weak_only"
    assert out["weak_pass"] == [sp.account_for("w", 1)]
    assert out["weights"]
    assert max(out["weights"].values()) <= 0.05 + 1e-12


def test_missing_ledger_match_fails_closed(tmp_path):
    market, root = _weak_fixture(tmp_path)
    # different git sha in the library entry means no exact ledger row
    lib.create("w", lib.load_spec("w", 1, root=root),
               protocol_id="abcdef123456", data_start="2024-01-01",
               data_end="2024-06-30", git_sha="other", author="human",
               parent=1, root=root)
    out = build_allocation(str(market), as_of="2026-12-07",
                           research_root=str(root),
                           ledger_db=str(root / "ledger.db"))
    assert out["status"] == "no_eligible"
    assert any(r.get("reason") in ("no_library_entry", "library_unvalidated",
                                   "no_ledger_match")
               for r in out["rejected"])
