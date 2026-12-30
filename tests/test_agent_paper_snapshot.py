import sqlite3
from scripts.agent_paper_snapshot import write_snapshot


def _market(tmp_path):
    c = sqlite3.connect(tmp_path / "m.db")
    c.row_factory = sqlite3.Row
    c.executescript("""
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT, cash REAL, initial_capital REAL);
    CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER, symbol TEXT,
      total_qty INTEGER, market_value REAL);
    CREATE TABLE sim_trades(id INTEGER PRIMARY KEY, portfolio_id INTEGER, executed_at TEXT);
    CREATE TABLE sim_daily_snapshots(portfolio_id INTEGER, date TEXT, total_value REAL,
      cash REAL, positions_value REAL, daily_pnl REAL, cumulative_pnl REAL,
      daily_return REAL, cumulative_return REAL, num_positions INTEGER,
      num_trades_today INTEGER, PRIMARY KEY(portfolio_id, date));
    INSERT INTO sim_portfolios VALUES(1,'agent_paper',100000.0,100000.0);
    INSERT INTO sim_positions VALUES(1,1,'600000',1000,12000.0);
    """)
    c.commit()
    return c


def test_snapshot_writes_nav_and_returns(tmp_path):
    c = _market(tmp_path)
    out = write_snapshot(c, "2026-12-01")
    row = c.execute("SELECT * FROM sim_daily_snapshots WHERE portfolio_id=1").fetchone()
    assert out["total_value"] == 112000.0
    assert row["total_value"] == 112000.0
    assert row["num_positions"] == 1
    assert row["daily_pnl"] == 12000.0

def test_second_day_uses_previous_snapshot(tmp_path):
    c = _market(tmp_path)
    write_snapshot(c, "2026-12-01")
    c.execute("UPDATE sim_positions SET market_value=15000.0 WHERE portfolio_id=1")
    c.commit()
    write_snapshot(c, "2026-12-02")
    row = c.execute("SELECT * FROM sim_daily_snapshots WHERE date='2026-12-02'").fetchone()
    assert row["daily_pnl"] == 3000.0
