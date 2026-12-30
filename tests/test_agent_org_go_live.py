"""C2 go-live gate + operator-armed live window (temp DBs only).

Every test builds its own temp control / market / minute DB and a temp log
dir. The calendar is injected, so nothing here can load a real calendar or
reach the network. The I4 guard is a temp module (the production guard is
owned by C5 and is absent at the time of writing).

Negative controls that must bite:

* 4,999 codes and 19.99 average bars (strict floor 5,000 / 20.0);
* an expired ``until`` and an ``until`` beyond the calendar range;
* ``REDUCE_ONLY`` risk state and an unreadable control DB;
* the wrong confirm token (nothing written);
* a red shadow window with a fill (``is_active`` and the window row unchanged);
* a missing I4 guard (``i4_guard_missing``).
"""
from __future__ import annotations

import json
import shutil
import sqlite3
from datetime import date

import pytest

from scripts import agent_org_go_live as go_live
from src.agent import live_window

# 2026-11-24 Tue .. 2026-11-30 Mon (11-28/29 is a weekend).
DATES = [date(2026, 11, 24), date(2026, 11, 25), date(2026, 11, 26),
         date(2026, 11, 27), date(2026, 11, 30)]
END = DATES[-1]
END_ISO = END.isoformat()
ACCOUNT = "agent_paper"
SYNCS = ("preopen", "midday", "decision", "close", "night")


class SetCal:
    """Only the listed dates are trading days; exposes the loaded range."""

    is_fallback = False

    def __init__(self, days):
        self._trading_dates = sorted(days)
        self._days = {d.isoformat() for d in days}

    def is_trading_day(self, d):
        return d.isoformat() in self._days

    def most_recent_trading_day(self):
        return self._trading_dates[-1]


# ------------------------------------------------------------ db builders --

def _make_control_db(path, *, enabled=1, risk=None, fill_day=None,
                     halt_day=None, account=ACCOUNT):
    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE agent_events (
            event_id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL,
            decision_id TEXT,
            event_type TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            actor TEXT NOT NULL DEFAULT 'test'
        );
        CREATE TABLE org_agenda (trade_date TEXT, sync TEXT, status TEXT);
        CREATE TABLE agent_accounts (
            name TEXT PRIMARY KEY, mode TEXT, enabled INTEGER,
            initial_capital REAL, notes TEXT
        );
        CREATE TABLE agent_risk_state (
            account TEXT PRIMARY KEY, state TEXT, reason TEXT,
            changed_by TEXT, changed_at TEXT
        );
    """)
    conn.execute(
        "INSERT INTO agent_accounts(name, mode, enabled, initial_capital, notes)"
        " VALUES(?,?,?,?,?)",
        (account, "paper_agent", enabled, 100000.0, "test"))
    payload = json.dumps({"account": account})
    for day in DATES:
        key = day.isoformat()
        for sync in SYNCS:
            conn.execute("INSERT INTO org_agenda VALUES(?,?,?)",
                         (key, sync, "done"))
        conn.execute(
            "INSERT INTO agent_events(ts, decision_id, event_type, payload_json,"
            " actor) VALUES(?,?,?,?,?)",
            (f"{key}T14:00:00+08:00", f"{key}:decision:dec-1",
             "DecisionProposed", payload, "test"))
    if fill_day is not None:
        key = fill_day.isoformat()
        conn.execute(
            "INSERT INTO agent_events(ts, decision_id, event_type, payload_json,"
            " actor) VALUES(?,?,?,?,?)",
            (f"{key}T14:05:00+08:00", f"{key}:decision:ord-1",
             "OrderFilled", payload, "test"))
    if halt_day is not None:
        key = halt_day.isoformat()
        conn.execute(
            "INSERT INTO agent_events(ts, decision_id, event_type, payload_json,"
            " actor) VALUES(?,?,?,?,?)",
            (f"{key}T10:00:00+08:00", None, "HaltTriggered", payload, "test"))
    if risk is not None:
        conn.execute(
            "INSERT INTO agent_risk_state VALUES(?,?,?,?,?)",
            (account, risk, "test", "test", f"{DATES[0].isoformat()}T00:00:00"))
    conn.commit()
    conn.close()


def _make_market_db(path, *, is_active=0, account=ACCOUNT):
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE sim_portfolios (id INTEGER PRIMARY KEY, name TEXT UNIQUE,"
        " cash REAL, initial_capital REAL, is_active INTEGER DEFAULT 0)")
    conn.execute(
        "INSERT INTO sim_portfolios(name, cash, initial_capital, is_active)"
        " VALUES(?,?,?,?)", (account, 100000.0, 100000.0, is_active))
    conn.commit()
    conn.close()


def _write_logs(log_dir, days):
    log_dir.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps({"date": d.isoformat(), "sync": "preopen",
                         "clean": True}) for d in days]
    (log_dir / "FinAgent_Org_PreOpen.log").write_text(
        "\n".join(lines) + "\n", encoding="utf-8")


def _make_minute_db(path, codes=5000, bars=20):
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE minute_bars (code TEXT, timestamp TEXT, open REAL,"
        " high REAL, low REAL, close REAL, volume REAL, amount REAL,"
        " PRIMARY KEY (code, timestamp))")
    conn.execute("CREATE INDEX idx_mb_code ON minute_bars(code)")
    conn.execute("CREATE INDEX idx_mb_ts ON minute_bars(timestamp)")
    rows = []
    for i in range(codes):
        code = f"{600000 + i:06d}"
        for j in range(bars):
            ts = f"{END_ISO} 09:{30 + j:02d}:00"
            rows.append((code, ts, 10.0, 10.0, 10.0, 10.0, 0.0, 0.0))
    conn.executemany("INSERT INTO minute_bars VALUES(?,?,?,?,?,?,?,?)", rows)
    conn.commit()
    conn.close()


@pytest.fixture(scope="session")
def minute_ok(tmp_path_factory):
    path = tmp_path_factory.mktemp("minute_ok") / "minute_bars.db"
    _make_minute_db(path, codes=5000, bars=20)
    return path


@pytest.fixture(scope="session")
def minute_4999(minute_ok, tmp_path_factory):
    path = tmp_path_factory.mktemp("minute_4999") / "minute_bars.db"
    shutil.copyfile(minute_ok, path)
    conn = sqlite3.connect(path)
    conn.execute(
        "DELETE FROM minute_bars WHERE code = (SELECT code FROM minute_bars"
        " GROUP BY code ORDER BY code DESC LIMIT 1)")
    conn.commit()
    conn.close()
    return path


@pytest.fixture(scope="session")
def minute_19_99(minute_ok, tmp_path_factory):
    """5,000 codes, one bar removed from 50 codes => 99,950/5,000 = 19.99."""
    path = tmp_path_factory.mktemp("minute_19_99") / "minute_bars.db"
    shutil.copyfile(minute_ok, path)
    conn = sqlite3.connect(path)
    codes = [r[0] for r in conn.execute(
        "SELECT DISTINCT code FROM minute_bars ORDER BY code LIMIT 50")]
    for code in codes:
        conn.execute(
            "DELETE FROM minute_bars WHERE rowid IN (SELECT rowid FROM"
            " minute_bars WHERE code=? ORDER BY timestamp LIMIT 1)", (code,))
    conn.commit()
    conn.close()
    return path


@pytest.fixture()
def good_guard(tmp_path):
    """Stands in for C5's tests/test_i4_call_site_guard.py (absent today)."""
    path = tmp_path / "test_i4_call_site_guard.py"
    path.write_text("def check_i4_guard():\n    return True\n", encoding="utf-8")
    return path


# ---------------------------------------------------------------- helpers ---

def _env(tmp_path, **kwargs):
    control = tmp_path / "agent_events.db"
    garbled = kwargs.pop("garbled_control", None)
    is_active = kwargs.pop("is_active", 0)
    if garbled is not None:
        control.write_bytes(garbled)
    else:
        _make_control_db(control, **kwargs)
    market = tmp_path / "market_data.db"
    _make_market_db(market, is_active=is_active)
    log_dir = tmp_path / "logs"
    _write_logs(log_dir, DATES)
    return {"control_db": control, "market_db": market, "log_dir": log_dir}


def _run(env, minute_db, guard, **overrides):
    kwargs = dict(
        control_db=str(env["control_db"]),
        market_db=str(env["market_db"]),
        minute_db=str(minute_db),
        log_dir=str(env["log_dir"]),
        calendar=SetCal(DATES),
        end_date=END_ISO,
        i4_guard_path=str(guard),
    )
    kwargs.update(overrides)
    return go_live.run_checks(**kwargs)


def _cli(env, minute_db, guard, *extra):
    return [
        "--control-db", str(env["control_db"]),
        "--market-db", str(env["market_db"]),
        "--minute-db", str(minute_db),
        "--log-dir", str(env["log_dir"]),
        "--end-date", END_ISO,
        "--i4-guard", str(guard),
        *extra,
    ]


def _check(result, name):
    return next(c for c in result["checks"] if c["name"] == name)


def _window_row(control_db, account=ACCOUNT):
    conn = sqlite3.connect(str(control_db))
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute(
            'SELECT * FROM agent_org_live_window WHERE account=?',
            (account,)).fetchone()
        return dict(row) if row is not None else None
    except sqlite3.OperationalError:
        return None
    finally:
        conn.close()


def _is_active(market_db, account=ACCOUNT):
    conn = sqlite3.connect(str(market_db))
    try:
        row = conn.execute(
            "SELECT is_active FROM sim_portfolios WHERE name=?",
            (account,)).fetchone()
        return int(row[0] or 0) if row else None
    finally:
        conn.close()


def _logical_snapshot(db_path):
    """Table names + row count per table (schema/row-level equality)."""
    conn = sqlite3.connect(str(db_path))
    try:
        tables = [r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        counts = {t: conn.execute(
            f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] for t in tables}
        return tables, counts
    finally:
        conn.close()


def _arm_window(control_db, until_iso=END_ISO, account=ACCOUNT):
    conn = sqlite3.connect(str(control_db))
    conn.row_factory = sqlite3.Row
    try:
        live_window.init_schema(conn)
        live_window.arm(conn, account, until_iso,
                        confirm_token=f"ARM:{account}:{until_iso}")
    finally:
        conn.close()


# ---------------------------------------------- live_window unit contract ---

def test_is_armed_no_window_and_missing_table(tmp_path):
    conn = sqlite3.connect(tmp_path / "fresh.db")
    assert live_window.read_window(conn, ACCOUNT) is None
    assert live_window.is_armed(conn, ACCOUNT, END_ISO) == (False, "no_window")
    conn.close()


def test_is_armed_window_until_boundary_and_expiry(tmp_path):
    conn = sqlite3.connect(tmp_path / "w.db")
    conn.row_factory = sqlite3.Row
    live_window.init_schema(conn)
    live_window.arm(conn, ACCOUNT, END_ISO,
                    confirm_token=f"ARM:{ACCOUNT}:{END_ISO}")
    # inclusive: the last armed day itself is armed
    assert live_window.is_armed(conn, ACCOUNT, END_ISO) == (True, "ok")
    assert live_window.is_armed(
        conn, ACCOUNT, "2026-12-01") == (False, f"expired:{END_ISO}")
    conn.close()


def test_revoke_is_idempotent_and_blocks_arming(tmp_path):
    conn = sqlite3.connect(tmp_path / "w.db")
    live_window.init_schema(conn)
    live_window.arm(conn, ACCOUNT, END_ISO,
                    confirm_token=f"ARM:{ACCOUNT}:{END_ISO}")
    assert live_window.revoke(conn, ACCOUNT) is True
    assert live_window.revoke(conn, ACCOUNT) is False  # keeps first revoked_at
    assert live_window.is_armed(conn, ACCOUNT, END_ISO) == (False, "revoked")
    conn.close()


def test_arm_rejects_wrong_confirm_before_writing(tmp_path):
    conn = sqlite3.connect(tmp_path / "w.db")
    live_window.init_schema(conn)
    with pytest.raises(ValueError):
        live_window.arm(conn, ACCOUNT, END_ISO, confirm_token="ARM:other:x")
    assert live_window.read_window(conn, ACCOUNT) is None
    conn.close()


def test_malformed_until_row_fails_closed(tmp_path):
    conn = sqlite3.connect(tmp_path / "w.db")
    live_window.init_schema(conn)
    conn.execute(
        'INSERT INTO agent_org_live_window(account, "until") VALUES(?,?)',
        (ACCOUNT, "garbage"))
    conn.commit()
    assert live_window.is_armed(conn, ACCOUNT, END_ISO) == (False, "malformed")
    conn.close()


def test_exception_fails_closed():
    class Broken:
        def execute(self, *a, **k):
            raise RuntimeError("boom")

    armed, reason = live_window.is_armed(Broken(), ACCOUNT, END_ISO)
    assert armed is False
    assert reason == "error:RuntimeError"


# ------------------------------------------------------- go-live read gate ---

def test_all_green_check_is_ready(tmp_path, minute_ok, good_guard, capsys):
    env = _env(tmp_path)
    result = _run(env, minute_ok, good_guard)
    assert result["ok"] is True, result
    assert all(c["ok"] for c in result["checks"])
    rc = go_live.main(_cli(env, minute_ok, good_guard, "--check"),
                      calendar=SetCal(DATES))
    assert rc == 0
    out = capsys.readouterr().out
    assert "RESULT: READY" in out


def test_coverage_floor_5000_20_passes(tmp_path, minute_ok, good_guard):
    env = _env(tmp_path)
    row = _check(_run(env, minute_ok, good_guard), "minute_coverage")
    assert row["ok"] is True, row
    assert "codes=5000" in row["detail"] and "avg=20.00" in row["detail"]


def test_coverage_4999_codes_fails(tmp_path, minute_4999, good_guard):
    env = _env(tmp_path)
    row = _check(_run(env, minute_4999, good_guard), "minute_coverage")
    assert row["ok"] is False
    assert "codes=4999" in row["detail"]


def test_coverage_19_99_avg_bars_fails(tmp_path, minute_19_99, good_guard):
    env = _env(tmp_path)
    row = _check(_run(env, minute_19_99, good_guard), "minute_coverage")
    assert row["ok"] is False
    # 99,950 / 5,000 = 19.99: the rounded display value must not save it.
    assert "avg=19.99" in row["detail"]
    assert "codes=5000" in row["detail"]


def test_reduce_only_risk_state_fails(tmp_path, minute_ok, good_guard):
    env = _env(tmp_path, risk="REDUCE_ONLY")
    result = _run(env, minute_ok, good_guard)
    assert _check(result, "risk_state")["ok"] is False
    assert "REDUCE_ONLY" in _check(result, "risk_state")["detail"]
    assert result["ok"] is False


def test_unreadable_control_db_fails(tmp_path, minute_ok, good_guard):
    env = _env(tmp_path, garbled_control=b"this is not a sqlite database")
    result = _run(env, minute_ok, good_guard)
    assert result["ok"] is False
    assert _check(result, "shadow_report")["ok"] is False
    assert _check(result, "shadow_gate")["ok"] is False
    assert _check(result, "account")["ok"] is False


def test_missing_i4_guard_is_failure(tmp_path, minute_ok):
    env = _env(tmp_path)
    missing = tmp_path / "does_not_exist_guard.py"
    result = _run(env, minute_ok, missing)
    row = _check(result, "i4_guard")
    assert row["ok"] is False
    assert row["detail"] == "i4_guard_missing"
    assert result["ok"] is False


def test_until_beyond_calendar_range_fails(tmp_path, minute_ok, good_guard):
    env = _env(tmp_path)
    result = _run(env, minute_ok, good_guard, until="2027-01-05")
    row = _check(result, "until")
    assert row["ok"] is False
    assert "outside" in row["detail"]
    assert go_live.main(
        _cli(env, minute_ok, good_guard, "--activate",
             "--until", "2027-01-05",
             "--confirm", f"ARM:{ACCOUNT}:2027-01-05"),
        calendar=SetCal(DATES)) == 2
    assert _window_row(env["control_db"]) is None
    assert _is_active(env["market_db"]) == 0


def test_expired_until_fails_and_writes_nothing(tmp_path, minute_ok, good_guard):
    env = _env(tmp_path)
    result = _run(env, minute_ok, good_guard, until="2026-11-20")
    assert _check(result, "until")["ok"] is False
    assert go_live.main(
        _cli(env, minute_ok, good_guard, "--activate",
             "--until", "2026-11-20",
             "--confirm", f"ARM:{ACCOUNT}:2026-11-20"),
        calendar=SetCal(DATES)) == 2
    assert _window_row(env["control_db"]) is None
    assert _is_active(env["market_db"]) == 0


def test_wrong_confirm_writes_nothing(tmp_path, minute_ok, good_guard):
    env = _env(tmp_path)
    rc = go_live.main(
        _cli(env, minute_ok, good_guard, "--activate",
             "--until", END_ISO,
             "--confirm", f"ARM:portfolio_2:{END_ISO}"),
        calendar=SetCal(DATES))
    assert rc == 2
    assert _window_row(env["control_db"]) is None
    assert _is_active(env["market_db"]) == 0


def test_red_shadow_window_writes_nothing(tmp_path, minute_ok, good_guard):
    env = _env(tmp_path, fill_day=END)
    result = _run(env, minute_ok, good_guard)
    assert _check(result, "shadow_gate")["ok"] is False
    assert _check(result, "shadow_report")["ok"] is False
    rc = go_live.main(
        _cli(env, minute_ok, good_guard, "--activate",
             "--until", END_ISO,
             "--confirm", f"ARM:{ACCOUNT}:{END_ISO}"),
        calendar=SetCal(DATES))
    assert rc == 2
    assert _window_row(env["control_db"]) is None
    assert _is_active(env["market_db"]) == 0


# ----------------------------------------------------- activation lifecycle --

def test_same_day_until_passes_and_lifecycle(tmp_path, minute_ok, good_guard):
    env = _env(tmp_path)
    result = _run(env, minute_ok, good_guard, until=END_ISO)
    assert _check(result, "until")["ok"] is True
    assert result["ok"] is True, result

    argv = _cli(env, minute_ok, good_guard, "--activate",
                "--until", END_ISO,
                "--confirm", f"ARM:{ACCOUNT}:{END_ISO}")
    cal = SetCal(DATES)
    assert go_live.main(argv, calendar=cal) == 0

    window = _window_row(env["control_db"])
    assert window is not None
    assert window["until"] == END_ISO
    assert window["revoked_at"] is None
    assert window["confirm_token"] == f"ARM:{ACCOUNT}:{END_ISO}"
    assert _is_active(env["market_db"]) == 1

    conn = sqlite3.connect(str(env["control_db"]))
    conn.row_factory = sqlite3.Row
    try:
        assert live_window.is_armed(conn, ACCOUNT, END_ISO) == (True, "ok")
    finally:
        conn.close()

    # idempotent re-activate: rc 1, nothing changes
    assert go_live.main(argv, calendar=cal) == 1
    assert _window_row(env["control_db"])["revoked_at"] is None

    # deactivate revokes the window and clears is_active
    deact = _cli(env, minute_ok, good_guard, "--deactivate")
    assert go_live.main(deact, calendar=cal) == 0
    assert _window_row(env["control_db"])["revoked_at"] is not None
    assert _is_active(env["market_db"]) == 0

    conn = sqlite3.connect(str(env["control_db"]))
    conn.row_factory = sqlite3.Row
    try:
        assert live_window.is_armed(conn, ACCOUNT, END_ISO) == (False, "revoked")
    finally:
        conn.close()

    # idempotent deactivate
    assert go_live.main(deact, calendar=cal) == 0
    assert _is_active(env["market_db"]) == 0


def test_activate_requires_until(tmp_path, minute_ok, good_guard):
    env = _env(tmp_path)
    rc = go_live.main(
        _cli(env, minute_ok, good_guard, "--activate",
             "--confirm", f"ARM:{ACCOUNT}:{END_ISO}"),
        calendar=SetCal(DATES))
    assert rc == 2
    assert _window_row(env["control_db"]) is None


def test_check_json_output(tmp_path, minute_ok, good_guard, capsys):
    env = _env(tmp_path)
    rc = go_live.main(
        _cli(env, minute_ok, good_guard, "--check", "--json"),
        calendar=SetCal(DATES))
    assert rc == 0
    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert payload["ok"] is True and payload["rc"] == 0
    names = {c["name"] for c in payload["checks"]}
    assert {"calendar", "until", "shadow_report", "shadow_gate",
            "minute_coverage", "risk_state", "account",
            "i4_guard"} <= names


# ------------------------------------------------------------ fix round 1 ---

def test_until_mismatch_refuses_without_writing(tmp_path, minute_ok,
                                                good_guard, capsys):
    """An armed window with a different until is a new decision: rc 2."""
    cal = SetCal(DATES + [date(2026, 12, 1)])
    env = _env(tmp_path)
    first = _cli(env, minute_ok, good_guard, "--activate",
                 "--until", END_ISO, "--confirm", f"ARM:{ACCOUNT}:{END_ISO}")
    assert go_live.main(first, calendar=cal) == 0
    before = _window_row(env["control_db"])
    assert before is not None and before["until"] == END_ISO

    second = _cli(env, minute_ok, good_guard, "--activate",
                  "--until", "2026-12-01",
                  "--confirm", f"ARM:{ACCOUNT}:2026-12-01")
    assert go_live.main(second, calendar=cal) == 2
    out = capsys.readouterr().out
    assert "until_mismatch" in out

    after = _window_row(env["control_db"])
    assert after == before                       # untouched
    assert after["revoked_at"] is None
    assert _is_active(env["market_db"]) == 1     # untouched


def test_reactivate_repairs_is_active_after_kill_between_commits(
        tmp_path, minute_ok, good_guard, capsys):
    """Window armed + is_active=0 (crash between commits) is repaired, rc 0."""
    cal = SetCal(DATES)
    env = _env(tmp_path)
    argv = _cli(env, minute_ok, good_guard, "--activate",
                "--until", END_ISO, "--confirm", f"ARM:{ACCOUNT}:{END_ISO}")
    assert go_live.main(argv, calendar=cal) == 0
    window_before = _window_row(env["control_db"])
    assert _is_active(env["market_db"]) == 1

    # Simulate the kill-between-commits residue: window armed, flag still 0.
    conn = sqlite3.connect(str(env["market_db"]))
    conn.execute("UPDATE sim_portfolios SET is_active=0 WHERE name=?",
                 (ACCOUNT,))
    conn.commit()
    conn.close()

    assert go_live.main(argv, calendar=cal) == 0
    out = capsys.readouterr().out
    assert "repaired" in out
    assert _is_active(env["market_db"]) == 1
    assert _window_row(env["control_db"]) == window_before  # window not rewritten

    # Now genuinely armed: the idempotent branch returns rc 1.
    assert go_live.main(argv, calendar=cal) == 1
    assert "already_armed" in capsys.readouterr().out


def test_market_write_failure_leaves_no_residue(tmp_path, minute_ok,
                                                good_guard, monkeypatch):
    """A failed market write undoes the window write; both DBs unchanged."""
    env = _env(tmp_path)
    control_before = _logical_snapshot(env["control_db"])
    market_before = _logical_snapshot(env["market_db"])

    def boom(*args, **kwargs):
        raise RuntimeError("injected market write failure")

    monkeypatch.setattr(go_live, "_set_portfolio_active", boom)
    argv = _cli(env, minute_ok, good_guard, "--activate",
                "--until", END_ISO, "--confirm", f"ARM:{ACCOUNT}:{END_ISO}")
    assert go_live.main(argv, calendar=SetCal(DATES)) == 2

    assert _window_row(env["control_db"]) is None
    assert _is_active(env["market_db"]) == 0
    assert _logical_snapshot(env["control_db"]) == control_before
    assert _logical_snapshot(env["market_db"]) == market_before


def test_market_write_failure_restores_a_revoked_window(tmp_path, minute_ok,
                                                        good_guard, monkeypatch):
    """When a (revoked) row existed before, compensation restores it exactly."""
    env = _env(tmp_path)
    _arm_window(env["control_db"])
    conn = sqlite3.connect(str(env["control_db"]))
    conn.execute("UPDATE agent_org_live_window SET revoked_at='2026-11-20T00:00:00+00:00'")
    conn.commit()
    conn.close()
    before = _window_row(env["control_db"])
    assert before["revoked_at"] is not None

    def boom(*args, **kwargs):
        raise RuntimeError("injected market write failure")

    monkeypatch.setattr(go_live, "_set_portfolio_active", boom)
    argv = _cli(env, minute_ok, good_guard, "--activate",
                "--until", END_ISO, "--confirm", f"ARM:{ACCOUNT}:{END_ISO}")
    assert go_live.main(argv, calendar=SetCal(DATES)) == 2
    assert _window_row(env["control_db"]) == before


def test_deactivate_with_missing_account_row_revokes_window(
        tmp_path, minute_ok, good_guard, capsys):
    env = _env(tmp_path)
    _arm_window(env["control_db"])
    conn = sqlite3.connect(str(env["market_db"]))
    conn.execute("DELETE FROM sim_portfolios WHERE name=?", (ACCOUNT,))
    conn.commit()
    conn.close()

    rc = go_live.main(_cli(env, minute_ok, good_guard, "--deactivate"),
                      calendar=SetCal(DATES))
    assert rc == 0
    out = capsys.readouterr().out
    assert "account_row_absent" in out
    assert _window_row(env["control_db"])["revoked_at"] is not None


def test_i4_skip_without_absence_reason_fails(tmp_path):
    """A skipping guard with no callable must NOT count as PASS."""
    guard = tmp_path / "skipping_guard.py"
    guard.write_text(
        "import pytest\n"
        "def test_ok():\n    assert True\n"
        "@pytest.mark.skip(reason='not exercised')\n"
        "def test_skipped():\n    pass\n",
        encoding="utf-8")
    ok, detail = go_live._check_i4_guard(guard)
    assert ok is False
    assert "skip_without_absence" in detail
    assert "skipped=1" in detail


def test_i4_absence_skip_reason_is_accepted(tmp_path):
    """The one accepted skip: the guard's own 'no call sites at HEAD' reason."""
    guard = tmp_path / "absent_guard.py"
    guard.write_text(
        "import pytest\n"
        "@pytest.mark.skip(reason='HEAD:src/agent/trading_daemon.py has no "
        "proposal_builder.propose(...) call yet; worktree-only')\n"
        "def test_head_call_sites():\n    pass\n",
        encoding="utf-8")
    ok, detail = go_live._check_i4_guard(guard)
    assert ok is True
    assert "absent_call_sites" in detail
    assert "skipped=1" in detail


def _head_status_guard(tmp_path, status, detail="detail"):
    path = tmp_path / f"guard_{status}.py"
    path.write_text(
        "def head_call_site_status():\n"
        f"    return {status!r}, {detail!r}\n",
        encoding="utf-8")
    return path


def test_i4_head_absent_passes_with_shadow_default_true(tmp_path,
                                                        monkeypatch):
    monkeypatch.delenv("AGENT_SHADOW_MODE", raising=False)
    guard = _head_status_guard(tmp_path, "absent",
                               "no proposal_builder.propose call sites at HEAD")
    ok, detail = go_live._check_i4_guard(guard)
    assert ok is True
    assert "i4_not_applicable_head_no_call_sites" in detail
    assert "AGENT_SHADOW_MODE=True" in detail


def test_i4_head_absent_requires_shadow_flag(tmp_path, monkeypatch):
    monkeypatch.setattr(
        go_live, "_shadow_flag_status",
        lambda: (False, "i4_shadow_flag_unverified:unimportable:Boom"))
    guard = _head_status_guard(tmp_path, "absent")
    ok, detail = go_live._check_i4_guard(guard)
    assert ok is False
    assert "i4_shadow_flag_unverified" in detail


def test_i4_head_ok_passes(tmp_path):
    guard = _head_status_guard(tmp_path, "ok", "2 call site(s) keyed")
    ok, detail = go_live._check_i4_guard(guard)
    assert ok is True
    assert "i4_head_call_sites_ok" in detail


def test_i4_head_missing_fails(tmp_path):
    guard = _head_status_guard(
        tmp_path, "missing", "HEAD:src/agent/orchestrator.py:12:missing:decision_key")
    ok, detail = go_live._check_i4_guard(guard)
    assert ok is False
    assert "i4_head_call_sites_missing" in detail
    assert "missing:decision_key" in detail
