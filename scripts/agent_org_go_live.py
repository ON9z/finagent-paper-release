"""Operator go-live gate + arming window for ``agent_paper`` (O3 / C2).

Three mutually exclusive actions, one exit-code contract:

``--check``
    Run every activation prerequisite and print one compact table. Read-only.
    rc 0 = ready, rc 1 = a check failed, rc 2 = unusable arguments.

``--activate --until YYYY-MM-DD --confirm ARM:<account>:<until>``
    Re-run the same checks; only a fully green table writes anything. Writes
    the operator window row (control DB) and ``sim_portfolios.is_active=1``
    (market DB), each in its own transaction. A failed check, a bad confirm
    token, an expired/out-of-calendar ``until``, or a failed write writes
    **nothing** and exits 2. Re-activating while a window is already armed is
    idempotent and exits 1 (reason ``already_armed``).

``--deactivate``
    Revoke the window and set ``sim_portfolios.is_active=0``. Idempotent; rc 0.

Checks (all must pass):

* ``calendar``      -- a real (non-fallback) cached calendar whose loaded range
                       contains the trade date;
* ``until``         -- requested only for ``--until``: a trading day inside the
                       calendar range, not before the trade date;
* ``shadow_report`` -- ``agent_org_shadow_report.build_report`` over the last
                       five trading days is ``ok`` (strictly read-only);
* ``shadow_gate``   -- ``agent_shadow_gate.check_shadow_days``: per trading day
                       at least one decision, zero fills, zero halts;
* ``minute_coverage`` -- ``MinuteBarCollector.validate_minute_coverage`` with
                       the STRICT floor: >= 5000 codes and >= 20.0 bars/code
                       (``DEGRADED`` is a failure; the rounded display value is
                       never used for the verdict);
* ``risk_state``    -- ``risk_state.get_state`` is ``NORMAL``;
* ``account``       -- ``agent_accounts`` row is ``mode='paper_agent'`` and
                       ``enabled=1``; the ``sim_portfolios`` row exists;
* ``i4_guard``      -- the AST call-site guard (``tests/test_i4_call_site_guard.py``
                       or ``--i4-guard``) passes. **Absent = failure**
                       (``i4_guard_missing``): the go-live gate is never green
                       before C5 lands.

``window_state`` is informational only (never blocks).

The sidecar never calls this script and never writes the window; it only
reads it through :func:`src.agent.live_window.is_armed` (fail closed).
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sqlite3
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:  # run-from-anywhere bootstrap
    sys.path.insert(0, str(ROOT))

from src.agent import live_window, risk_state  # noqa: E402

ACCOUNT = "agent_paper"
DAYS = 5
MIN_CODES = 5000
MIN_BARS_PER_CODE = 20.0

DEFAULT_CONTROL_DB = os.environ.get(
    "AGENT_EVENTS_DB", r"<EXCLUDED_DATA_ROOT>\database\agent_events.db")
DEFAULT_MARKET_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DEFAULT_MINUTE_DB = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"
DEFAULT_LOG_DIR = ROOT / "logs" / "agent_org"
I4_GUARD_PATH = ROOT / "tests" / "test_i4_call_site_guard.py"


# ------------------------------------------------------------------ helpers --

def _ro_connect(path) -> sqlite3.Connection:
    """Open a SQLite DB read-only and prove it is readable immediately.

    ``mode=ro`` guarantees this module cannot create or modify the file; the
    ``sqlite_master`` probe makes a corrupt/missing file fail here instead of
    inside an individual check.
    """
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(str(p))
    conn = sqlite3.connect(p.resolve().as_uri() + "?mode=ro", uri=True,
                           timeout=5)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()
    except sqlite3.Error:
        conn.close()
        raise
    return conn


def _table_exists(conn: sqlite3.Connection | None, name: str) -> bool:
    if conn is None:
        return False
    try:
        return conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (name,)).fetchone() is not None
    except sqlite3.Error:
        return False


def _load_calendar():
    """The production calendar (or the weekday fallback plus a note)."""
    from scripts import agent_org_shadow_report as shadow
    return shadow._load_calendar()


def _calendar_range(calendar) -> tuple[date | None, date | None]:
    """Cached loaded range as ``(first, last)``; ``(None, None)`` if unknown."""
    dates = getattr(calendar, "_trading_dates", None)
    if not dates:
        return None, None
    try:
        values = [d if isinstance(d, date) and not hasattr(d, "hour")
                  else date.fromisoformat(str(d)[:10]) for d in dates]
    except (TypeError, ValueError):
        return None, None
    return min(values), max(values)


def _is_trading_day(calendar, day: date) -> bool:
    try:
        return bool(calendar.is_trading_day(day))
    except Exception:
        return False


def _check(name, fn) -> dict:
    try:
        ok, detail = fn()
    except Exception as exc:  # noqa: BLE001 - a check error is a failed check
        ok, detail = False, f"error:{type(exc).__name__}: {exc}"
    return {"name": name, "ok": bool(ok), "detail": str(detail)}


# ------------------------------------------------------------------- checks --

def _check_minute_coverage(minute_db, day: date) -> tuple[bool, str]:
    p = Path(minute_db)
    if not p.is_file():
        return False, "coverage_db_missing"
    from src.ml.minute_collector import MinuteBarCollector
    # Reuse the collector's own verdict but skip ``__init__`` (``_init_db``
    # runs CREATE IF NOT EXISTS): ``--check`` must not write, and the method
    # itself only runs SELECTs against ``self.db_path``.
    collector = object.__new__(MinuteBarCollector)
    collector.db_path = str(p)
    cov = collector.validate_minute_coverage(day.isoformat())
    codes = int(cov.get("codes") or 0)
    bars = int(cov.get("bars") or 0)
    avg = (bars / codes) if codes else 0.0
    # Strict on the RAW counts: ``avg_bars_per_code`` is rounded for display
    # (19.99 would print 20.0) and must not decide the gate.
    ok = (codes >= MIN_CODES
          and avg >= MIN_BARS_PER_CODE
          and str(cov.get("status")) == "OK")
    detail = (f"day={day.isoformat()} codes={codes} avg={avg:.2f} bars={bars} "
              f"status={cov.get('status')} "
              f"strict>={MIN_CODES}/{MIN_BARS_PER_CODE:g}")
    return ok, detail


def _interpret_guard_outcome(outcome) -> bool:
    if outcome is None:
        return True
    if isinstance(outcome, bool):
        return outcome
    if isinstance(outcome, dict):
        for key in ("ok", "ready", "passed", "clean"):
            if key in outcome:
                return bool(outcome[key])
        return False
    if isinstance(outcome, (tuple, list)) and outcome:
        return bool(outcome[0])
    return bool(outcome)


#: Skip reason (from the guard's HEAD test) that means "the I4 call sites do
#: not exist at HEAD yet". It is the ONLY skip the pytest fallback may accept.
ABSENT_SKIP_MARKER = "has no proposal_builder.propose(...) call yet"


def _shadow_flag_status() -> tuple[bool, str]:
    """The worktree's ``agent_flags.AGENT_SHADOW_MODE`` must be True.

    Used only on the "no I4 call sites at HEAD" path: with nothing to key, the
    compensating control is that the sidecar still defaults to shadow. The
    flag is read from the **worktree** (HEAD may lag); the file must exist
    there and be importable, otherwise the gate fails closed
    (``i4_shadow_flag_unverified``).
    """
    if not (ROOT / "src" / "agent" / "agent_flags.py").is_file():
        return False, "i4_shadow_flag_unverified:untracked"
    try:
        from src.agent import agent_flags
    except Exception as exc:  # noqa: BLE001
        return False, f"i4_shadow_flag_unverified:unimportable:{type(exc).__name__}"
    value = getattr(agent_flags, "AGENT_SHADOW_MODE", None)
    if value is not True:
        return False, f"i4_shadow_flag_unverified:AGENT_SHADOW_MODE={value!r}"
    return True, "AGENT_SHADOW_MODE=True"


def _run_guard_as_pytest(path: Path) -> tuple[bool, str]:
    """Run the guard as a pytest file and judge the verdict conservatively.

    A pytest exit 0 proves nothing by itself: a guard whose every tooth is
    skipped also exits 0. Skips are accepted only when the reason is the
    guard's own "no call sites at HEAD yet" message; any other skip fails.
    """
    try:
        proc = subprocess.run(
            [sys.executable, "-X", "utf8", "-m", "pytest", str(path), "-q",
             "-rs", "--no-header", "-p", "no:cacheprovider"],
            cwd=str(ROOT), capture_output=True, text=True, timeout=180,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"i4_guard_error:{type(exc).__name__}"
    stdout = proc.stdout or ""
    match = re.search(r"(\d+) skipped", stdout)
    skipped = int(match.group(1)) if match else 0
    reasons = [
        m.group(1) for line in stdout.splitlines()
        if (m := re.match(r"SKIPPED \[\d+\] .*?:\d+: (.*)", line.strip()))
    ]
    absence_only = (skipped > 0 and len(reasons) == skipped
                    and all(ABSENT_SKIP_MARKER in r for r in reasons))
    if proc.returncode == 0:
        if skipped == 0:
            return True, "i4_guard_pytest:pass skipped=0"
        if absence_only:
            return True, (f"i4_guard_pytest:pass skipped={skipped} "
                          "absent_call_sites")
        return False, (f"i4_guard_pytest:skip_without_absence "
                       f"skipped={skipped}")
    if proc.returncode == 5:
        return False, f"i4_guard_no_tests skipped={skipped}"
    tail = stdout.strip().splitlines() or (proc.stderr or "").splitlines()
    return False, (f"i4_guard_pytest:fail rc={proc.returncode} "
                   f"skipped={skipped} {tail[-1] if tail else ''}").strip()


def _judge_head_status(status: str, detail: str) -> tuple[bool, str]:
    """Map ``head_call_site_status()`` to the gate verdict."""
    status = str(status or "")
    if status == "ok":
        return True, f"i4_head_call_sites_ok skipped=0 ({detail})"
    if status == "missing":
        return False, f"i4_head_call_sites_missing: {detail}"
    if status == "absent":
        flag_ok, flag_detail = _shadow_flag_status()
        if not flag_ok:
            return False, flag_detail
        return True, (f"i4_not_applicable_head_no_call_sites skipped=0 "
                      f"({flag_detail}; {detail})")
    return False, f"i4_guard_unknown_status:{status!r}"


def _check_i4_guard(path) -> tuple[bool, str]:
    p = Path(path)
    if not p.is_file():
        # Chosen policy: the gate stays red until the guard exists (C5), rather
        # than silently skipping the one check that proves the call sites are
        # patched. An absent guard is never "ready".
        return False, "i4_guard_missing"
    try:
        spec = importlib.util.spec_from_file_location(
            "_finagent_i4_guard_under_test", p)
        if spec is None or spec.loader is None:
            return False, "i4_guard_error:spec"
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    except Exception:  # noqa: BLE001 - fall back to running it as pytest
        return _run_guard_as_pytest(p)

    # Preferred: the guard exposes the HEAD-status callable, so the decision is
    # made by AST, not by pytest's exit code (which is 0 even when everything
    # skips).
    head_fn = getattr(module, "head_call_site_status", None)
    if callable(head_fn):
        try:
            outcome = head_fn()
        except Exception as exc:  # noqa: BLE001
            return False, f"i4_guard_error:{type(exc).__name__}"
        if (isinstance(outcome, (tuple, list)) and len(outcome) == 2):
            return _judge_head_status(outcome[0], str(outcome[1]))
        return False, "i4_guard_error:head_status_shape"

    for name in ("check_i4_guard", "check", "run_checks", "check_all"):
        fn = getattr(module, name, None)
        if not callable(fn):
            continue
        try:
            outcome = fn()
        except SystemExit as exc:
            return (exc.code in (0, None)), f"i4_guard_exit:{exc.code}"
        except Exception as exc:  # noqa: BLE001
            return False, f"i4_guard_error:{type(exc).__name__}"
        return _interpret_guard_outcome(outcome), f"i4_guard_{name} skipped=0"
    return _run_guard_as_pytest(p)


def _check_risk_state(control_db, account) -> tuple[bool, str]:
    conn = _ro_connect(control_db)
    try:
        if not _table_exists(conn, "agent_risk_state"):
            return True, "NORMAL (no state table; runtime default)"
        try:
            state = risk_state.get_state(conn, account)
        except (sqlite3.Error, ValueError) as exc:
            return False, f"risk_state_unreadable:{type(exc).__name__}"
        return state == risk_state.RiskState.NORMAL, state.value
    finally:
        conn.close()


def _check_account(control_db, market_db, account) -> tuple[bool, str]:
    ok = True
    details: list[str] = []
    conn = _ro_connect(control_db)
    try:
        if not _table_exists(conn, "agent_accounts"):
            ok = False
            details.append("agent_accounts_missing")
        else:
            row = conn.execute(
                "SELECT name, mode, enabled FROM agent_accounts WHERE name=?",
                (account,)).fetchone()
            if row is None:
                ok = False
                details.append("not_registered")
            else:
                mode = str(row["mode"] or "")
                enabled = int(row["enabled"] or 0)
                if mode != "paper_agent":
                    ok = False
                    details.append(f"mode={mode or '?'}")
                if not enabled:
                    ok = False
                    details.append("disabled")
                if mode == "paper_agent" and enabled:
                    details.append("registry=paper_agent+enabled")
    finally:
        conn.close()

    try:
        conn = _ro_connect(market_db)
    except Exception as exc:  # noqa: BLE001
        return False, "; ".join(details + [f"market_db_unreadable:{type(exc).__name__}"])
    try:
        if not _table_exists(conn, "sim_portfolios"):
            ok = False
            details.append("sim_portfolios_missing")
        else:
            row = conn.execute(
                "SELECT name, is_active FROM sim_portfolios WHERE name=?",
                (account,)).fetchone()
            if row is None:
                ok = False
                details.append("portfolio_missing")
            else:
                details.append(f"is_active={int(row['is_active'] or 0)}")
    finally:
        conn.close()
    return ok, "; ".join(details)


# ------------------------------------------------------------- orchestration --

def run_checks(*, control_db=DEFAULT_CONTROL_DB, market_db=DEFAULT_MARKET_DB,
               minute_db=DEFAULT_MINUTE_DB, log_dir=DEFAULT_LOG_DIR,
               account: str = ACCOUNT, end_date=None, trade_date=None,
               until=None, calendar=None, i4_guard_path=I4_GUARD_PATH,
               today: date | None = None) -> dict:
    """Run every prerequisite. Raises ``ValueError`` on an unparseable date."""
    from scripts import agent_org_shadow_report as shadow
    from scripts.agent_shadow_gate import check_shadow_days

    today = today or date.today()
    cal_notes: list[str] = []
    if calendar is None:
        calendar, cal_notes = _load_calendar()

    end = (date.fromisoformat(str(end_date)) if end_date
           else shadow._most_recent_trading_day(calendar, today))
    trade = date.fromisoformat(str(trade_date)) if trade_date else end
    until_day = date.fromisoformat(str(until)) if until else None

    def check_calendar() -> tuple[bool, str]:
        if getattr(calendar, "is_fallback", False):
            extra = f" ({','.join(cal_notes)})" if cal_notes else ""
            return False, f"calendar_fallback:{extra.strip() or 'weekday_only'}"
        lo, hi = _calendar_range(calendar)
        if lo is None or hi is None:
            return False, "calendar_range_missing"
        if not (lo <= trade <= hi):
            return False, (f"trade_date {trade.isoformat()} outside "
                           f"[{lo.isoformat()}..{hi.isoformat()}]")
        return True, (f"trade_date {trade.isoformat()} in "
                      f"[{lo.isoformat()}..{hi.isoformat()}]")

    def check_until() -> tuple[bool, str]:
        if until_day is None:
            return True, "not requested"
        if until_day < trade:
            return False, (f"until {until_day.isoformat()} before "
                           f"trade_date {trade.isoformat()}")
        lo, hi = _calendar_range(calendar)
        if lo is None or hi is None:
            return False, "calendar_range_missing"
        if not (lo <= until_day <= hi):
            return False, (f"until {until_day.isoformat()} outside "
                           f"[{lo.isoformat()}..{hi.isoformat()}]")
        if not _is_trading_day(calendar, until_day):
            return False, f"until {until_day.isoformat()} is not a trading day"
        return True, f"until {until_day.isoformat()}"

    def check_shadow_report() -> tuple[bool, str]:
        report = shadow.build_report(
            control_db=str(control_db), log_dir=str(log_dir), days=DAYS,
            end_date=end.isoformat(), calendar=calendar, today=today)
        window = report.get("window") or []
        span = f"{window[0]}..{window[-1]}" if window else "empty"
        return (bool(report.get("ok")),
                f"clean_days={report.get('clean_days')}/"
                f"{report.get('required')} window={span} "
                f"notes={','.join(report.get('notes') or []) or '-'}")

    def check_gate() -> tuple[bool, str]:
        conn = _ro_connect(control_db)
        try:
            result = check_shadow_days(
                conn, min_days=DAYS, end_date=end.isoformat(),
                calendar=calendar, account=account)
        finally:
            conn.close()
        days = result.get("days") or []
        bad = [d.get("date") for d in days if not d.get("clean")]
        clean = len(days) - len(bad)
        return bool(result.get("ready")), (
            f"clean={clean}/{len(days)}"
            + (f" bad={','.join(str(x) for x in bad)}" if bad else ""))

    def check_coverage() -> tuple[bool, str]:
        return _check_minute_coverage(minute_db, end)

    def check_window_state() -> tuple[bool, str]:
        # Informational only: the gate is about prerequisites, not about a
        # window that may already be armed (that is what ``--activate``
        # reports as idempotent rc 1).
        try:
            conn = _ro_connect(control_db)
        except Exception:  # noqa: BLE001
            return True, "unknown (control db unreadable)"
        try:
            window = live_window.read_window(conn, account)
            if window is None:
                return True, "none"
            armed, reason = live_window.is_armed(conn, account, trade)
            return True, (f"armed={armed} reason={reason} "
                          f"until={window.get('until')}")
        finally:
            conn.close()

    checks = [
        _check("calendar", check_calendar),
        _check("until", check_until),
        _check("shadow_report", check_shadow_report),
        _check("shadow_gate", check_gate),
        _check("minute_coverage", check_coverage),
        _check("risk_state", lambda: _check_risk_state(control_db, account)),
        _check("account", lambda: _check_account(control_db, market_db, account)),
        _check("i4_guard", lambda: _check_i4_guard(i4_guard_path)),
        _check("window_state", check_window_state),
    ]
    return {
        "checks": checks,
        "ok": all(c["ok"] for c in checks),
        "end_date": end.isoformat(),
        "trade_date": trade.isoformat(),
        "until": until_day.isoformat() if until_day else None,
        "account": account,
    }


# -------------------------------------------------------------------- writes --

def _set_portfolio_active(market_db, account: str, active: int) -> None:
    """One transaction: ``sim_portfolios.is_active`` for exactly one row."""
    conn = sqlite3.connect(str(market_db), timeout=5)
    try:
        with conn:
            cursor = conn.execute(
                "UPDATE sim_portfolios SET is_active=? WHERE name=?",
                (1 if active else 0, account))
            if cursor.rowcount != 1:
                raise RuntimeError(
                    f"sim_portfolios row for {account!r} not found "
                    f"(updated {cursor.rowcount})")
    finally:
        conn.close()


def _read_portfolio_row(market_db, account: str) -> tuple[bool, int | None]:
    """``(row_exists, is_active)`` read-only; raises if the DB is unreadable."""
    conn = _ro_connect(market_db)
    try:
        if not _table_exists(conn, "sim_portfolios"):
            return False, None
        row = conn.execute(
            "SELECT name, is_active FROM sim_portfolios WHERE name=?",
            (account,)).fetchone()
        if row is None:
            return False, None
        return True, int(row["is_active"] or 0)
    finally:
        conn.close()


def _control_window_state(control_db, account: str,
                          trade: date) -> tuple[bool, str, dict | None]:
    """``(armed, reason, window_row)``; raises if the control DB is unreadable."""
    conn = _ro_connect(control_db)
    try:
        window = live_window.read_window(conn, account)
        armed, reason = live_window.is_armed(conn, account, trade)
        return armed, reason, window
    finally:
        conn.close()


def _restore_window(control_db, account: str, previous: dict | None,
                    table_existed: bool) -> None:
    """Undo exactly the window write: delete+reinsert the prior row.

    If the table did not exist before this activation, it is dropped again, so
    a failed activation leaves ``sqlite_master`` and the row counts identical
    (no empty table is residue).
    """
    conn = sqlite3.connect(str(control_db), timeout=5)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            conn.execute(
                "DELETE FROM agent_org_live_window WHERE account=?", (account,))
            if previous is not None:
                conn.execute(
                    'INSERT INTO agent_org_live_window'
                    ' (account, "until", activated_at, activated_by,'
                    "  confirm_token, revoked_at) VALUES(?,?,?,?,?,?)",
                    (previous.get("account"), previous.get("until"),
                     previous.get("activated_at"), previous.get("activated_by"),
                     previous.get("confirm_token"),
                     previous.get("revoked_at")))
            if not table_existed:
                conn.execute("DROP TABLE IF EXISTS agent_org_live_window")
    finally:
        conn.close()


def _write_activation(control_db, market_db, account: str, until_iso: str,
                      confirm_token: str) -> None:
    """Pre-validate, window row first (own txn), then the market flag (own txn).

    The two files cannot share an atomic transaction. The portfolio row is
    checked BEFORE anything is written, and if the market write still fails
    the window write is undone (prior row restored / table dropped), so a
    failed activation never leaves a window that could arm the sidecar.
    """
    exists, _previous_active = _read_portfolio_row(market_db, account)
    if not exists:
        raise RuntimeError(
            f"sim_portfolios row for {account!r} disappeared before activation")

    conn = _ro_connect(control_db)
    try:
        previous = live_window.read_window(conn, account)
        table_existed = _table_exists(conn, "agent_org_live_window")
    finally:
        conn.close()

    conn = sqlite3.connect(str(control_db), timeout=5)
    conn.row_factory = sqlite3.Row
    try:
        live_window.init_schema(conn)
        live_window.arm(conn, account, until_iso,
                        activated_by="agent_org_go_live",
                        confirm_token=confirm_token)
    finally:
        conn.close()

    try:
        _set_portfolio_active(market_db, account, 1)
    except Exception:
        try:
            _restore_window(control_db, account, previous, table_existed)
        except Exception:  # noqa: BLE001 - best-effort compensation
            pass
        raise


# ------------------------------------------------------------------- output ---

def _render_table(checks: list[dict]) -> str:
    width = max([len("CHECK")] + [len(c["name"]) for c in checks])
    lines = [f"{'CHECK'.ljust(width)}  STATUS  DETAIL"]
    for c in checks:
        lines.append(f"{c['name'].ljust(width)}  "
                     f"{'PASS' if c['ok'] else 'FAIL':<6}  {c['detail']}")
    return "\n".join(lines)


def _emit(mode: str, *, checks=None, ok: bool, rc: int, detail: str = "",
          as_json: bool = False) -> None:
    payload = {"mode": mode, "ok": bool(ok), "rc": rc, "detail": detail,
               "checks": checks or []}
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, sort_keys=True))
        return
    if checks:
        print(_render_table(checks))
    if detail:
        print(detail)
    if mode == "check":
        print("RESULT:", "READY" if ok else "NOT READY")


# ---------------------------------------------------------------------- cli ---

def _build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Arm the agent-org live window only after every gate is "
                    "green. Read-only for --check; two transactions for "
                    "--activate; idempotent --deactivate.")
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true", help="readiness table")
    group.add_argument("--activate", action="store_true",
                       help="arm the window (requires --until and --confirm)")
    group.add_argument("--deactivate", action="store_true",
                       help="revoke the window and clear is_active")
    ap.add_argument("--until", help="inclusive last armed day (YYYY-MM-DD)")
    ap.add_argument("--confirm", help="must equal ARM:<account>:<until>")
    ap.add_argument("--end-date", help="shadow window end (default: latest "
                                       "trading day); also the coverage day")
    ap.add_argument("--trade-date", help="date the window must cover")
    ap.add_argument("--account", default=ACCOUNT)
    ap.add_argument("--control-db", default=DEFAULT_CONTROL_DB)
    ap.add_argument("--market-db", default=DEFAULT_MARKET_DB)
    ap.add_argument("--minute-db", default=DEFAULT_MINUTE_DB)
    ap.add_argument("--log-dir", default=str(DEFAULT_LOG_DIR))
    ap.add_argument("--i4-guard", default=str(I4_GUARD_PATH))
    ap.add_argument("--json", action="store_true")
    return ap


def _activate(args, *, calendar=None, today=None) -> int:
    if not args.until:
        print("--activate requires --until YYYY-MM-DD", file=sys.stderr)
        return 2
    until_iso = date.fromisoformat(str(args.until)).isoformat()  # ValueError -> 2
    expected = f"ARM:{args.account}:{until_iso}"
    if args.confirm != expected:
        print(f"confirm token mismatch: expected {expected!r}, "
              f"got {args.confirm!r}; nothing written", file=sys.stderr)
        return 2

    result = run_checks(
        control_db=args.control_db, market_db=args.market_db,
        minute_db=args.minute_db, log_dir=args.log_dir, account=args.account,
        end_date=args.end_date, trade_date=args.trade_date, until=until_iso,
        calendar=calendar, i4_guard_path=args.i4_guard, today=today)
    checks = result["checks"]

    if not result["ok"]:
        _emit("activate", checks=checks, ok=False, rc=2,
              detail="activation refused: checks failed; nothing written",
              as_json=args.json)
        return 2

    trade = date.fromisoformat(result["trade_date"])
    try:
        armed, reason, window = _control_window_state(
            args.control_db, args.account, trade)
    except Exception as exc:  # noqa: BLE001
        _emit("activate", checks=checks, ok=False, rc=2,
              detail=f"control db unreadable: {type(exc).__name__}: {exc}",
              as_json=args.json)
        return 2

    if armed:
        stored_until = str((window or {}).get("until"))
        if stored_until != until_iso:
            # A different expiry is a new decision, not a retry: refuse and
            # require an explicit --deactivate first.
            _emit("activate", checks=checks, ok=False, rc=2,
                  detail=(f"until_mismatch: armed until={stored_until}, "
                          f"requested until={until_iso}; nothing written"),
                  as_json=args.json)
            return 2

        # Same expiry. A kill between the two commits leaves the window armed
        # with is_active=0; re-running --activate repairs that one bit.
        try:
            exists, active = _read_portfolio_row(args.market_db, args.account)
        except Exception as exc:  # noqa: BLE001
            _emit("activate", checks=checks, ok=False, rc=2,
                  detail=f"market db unreadable: {type(exc).__name__}: {exc}",
                  as_json=args.json)
            return 2
        if not exists:
            _emit("activate", checks=checks, ok=False, rc=2,
                  detail="account_row_absent: sim_portfolios row missing; "
                         "nothing written",
                  as_json=args.json)
            return 2
        if active:
            _emit("activate", checks=checks, ok=True, rc=1,
                  detail=f"already_armed until={until_iso} (no write)",
                  as_json=args.json)
            return 1
        try:
            _set_portfolio_active(args.market_db, args.account, 1)
        except Exception as exc:  # noqa: BLE001
            _emit("activate", checks=checks, ok=False, rc=2,
                  detail=f"repair failed: {type(exc).__name__}: {exc}",
                  as_json=args.json)
            return 2
        _emit("activate", checks=checks, ok=True, rc=0,
              detail=(f"repaired account={args.account} until={until_iso} "
                      f"(window already armed; is_active 0 -> 1)"),
              as_json=args.json)
        return 0

    try:
        _write_activation(args.control_db, args.market_db, args.account,
                          until_iso, args.confirm)
    except Exception as exc:  # noqa: BLE001
        _emit("activate", checks=checks, ok=False, rc=2,
              detail=f"write failed: {type(exc).__name__}: {exc}",
              as_json=args.json)
        return 2

    _emit("activate", checks=checks, ok=True, rc=0,
          detail=(f"ACTIVATED account={args.account} until={until_iso} "
                  f"(is_active=1, window written)"),
          as_json=args.json)
    return 0


def _deactivate(args, *, as_json: bool = False) -> int:
    rc = 0
    details: list[str] = []

    if Path(args.control_db).is_file():
        try:
            conn = sqlite3.connect(str(args.control_db), timeout=5)
            conn.row_factory = sqlite3.Row
            try:
                live_window.init_schema(conn)
                revoked = live_window.revoke(conn, args.account)
            finally:
                conn.close()
            details.append(f"window_revoked={revoked}")
        except Exception as exc:  # noqa: BLE001
            rc = 2
            details.append(f"window_error:{type(exc).__name__}: {exc}")
    else:
        details.append("control_db_missing (no window to revoke)")

    if Path(args.market_db).is_file():
        try:
            exists, _active = _read_portfolio_row(args.market_db, args.account)
        except Exception as exc:  # noqa: BLE001
            rc = 2
            details.append(f"market_error:{type(exc).__name__}: {exc}")
            exists = None
        if exists is False:
            # Nothing to clear: the window revocation above is still applied,
            # and there is no row whose flag could arm anything.
            details.append("account_row_absent")
        elif exists:
            try:
                _set_portfolio_active(args.market_db, args.account, 0)
                details.append("is_active=0")
            except Exception as exc:  # noqa: BLE001
                rc = 2
                details.append(f"market_error:{type(exc).__name__}: {exc}")
    else:
        rc = 2
        details.append("market_db_missing")

    detail = ("DEACTIVATED " if rc == 0 else "DEACTIVATE FAILED ") + \
             "; ".join(details)
    _emit("deactivate", ok=rc == 0, rc=rc, detail=detail, as_json=as_json)
    return rc


def main(argv: list[str] | None = None, *, calendar=None,
         today: date | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        if args.deactivate:
            return _deactivate(args, as_json=args.json)
        if args.activate:
            return _activate(args, calendar=calendar, today=today)

        result = run_checks(
            control_db=args.control_db, market_db=args.market_db,
            minute_db=args.minute_db, log_dir=args.log_dir,
            account=args.account, end_date=args.end_date,
            trade_date=args.trade_date, until=args.until,
            calendar=calendar, i4_guard_path=args.i4_guard, today=today)
        rc = 0 if result["ok"] else 1
        _emit("check", checks=result["checks"], ok=result["ok"], rc=rc,
              as_json=args.json)
        return rc
    except ValueError as exc:
        print(f"invalid argument: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
