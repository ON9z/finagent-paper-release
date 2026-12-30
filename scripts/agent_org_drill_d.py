"""Drill D: prove the kill-switch halt path on throwaway databases only.

The drill answers one question with evidence instead of a promise: *when the
three deterministic kill-switch reasons fire, does ``halt()`` really stop the
org, and can only a human clear it?*

What it does
------------
1. Builds a **seed** control DB (``agent_events`` + ``data_snapshots`` carrying
   one stale ``minute_bars`` watermark) and a **seed** market DB
   (``sim_portfolios`` / ``sim_daily_snapshots`` with a 18% drawdown and a -4%
   day). The kill-switch limits are **strict inequalities** -- a breach is
   ``drawdown > 0.15`` and ``daily_return < -0.03``; exactly 15% / exactly -3%
   is **not** a breach. The fixture therefore sits strictly past both limits so
   the reasons fire. What that does **not** buy: it cannot distinguish ``>``
   from ``>=`` -- relaxing the comparison to ``>=`` still fires on this
   fixture. Testing the boundary itself would need a fixture exactly on the
   limit, which is out of scope for this drill.
2. Hashes both seed files, copies them into a ``run/`` directory, and performs
   every mutating step on the *copies*: the seed fixtures are never opened by
   the drill after hashing, so the drill can prove they are byte-identical
   afterwards.
3. Runs ``check_kill_switch`` and asserts all three reason families fire.
4. ``halt()`` then asserts ``is_halted`` and ``clearable_halt`` are true.
5. An **automatic** ``RiskStateChanged{NORMAL}`` (no ``approver``) must *not*
   clear the halt; a later **human** ``set_state(NORMAL, approver="human")``
   must. That is the negative and the positive control of the clear path.

Safety
------
This script is deliberately unable to touch production:

* any path that resolves under ``<EXCLUDED_DATA_ROOT>`` (case-insensitive, after
  ``resolve()``) is refused **before** a directory or file is created;
* a ``--tmp-root`` whose parent does not exist is refused rather than created
  recursively;
* it never calls ``decision_ledger.connect()`` (whose default is the
  production control DB) -- every connection is opened on a path the drill
  built under its own run directory;
* every run gets a fresh ``drill-<hex>`` subdirectory, so pre-existing files in
  ``--tmp-root`` are never overwritten.

CLI::

    python -X utf8 scripts/agent_org_drill_d.py [--tmp-root DIR] [--now ISO] [--json]

Exit codes: ``0`` every assertion passed, ``1`` an assertion failed (or an
unexpected error), ``2`` refused / bad configuration. On refusal nothing is
written.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:  # run-from-anywhere bootstrap
    sys.path.insert(0, str(ROOT))

from src.agent import decision_ledger as dl  # noqa: E402
from src.agent import risk_state  # noqa: E402
from src.agent.kill_switch import (  # noqa: E402
    DAILY_LOSS_LIMIT,
    DATA_MAX_AGE_SECONDS,
    DRAWDOWN_LIMIT,
    check_kill_switch,
    clearable_halt,
    halt,
    is_halted,
)

ACCOUNT = "agent_paper"
PRODUCTION_ROOT = Path(r"<EXCLUDED_DATA_ROOT>")
SINCE_EPOCH = "1970-01-01T00:00:00+00:00"

# Scenario inputs. Both limits are strict inequalities (drawdown > 15%,
# daily_return < -3%); the values sit strictly past them (18%, -4%) so the
# reasons fire. Note this fixture does NOT distinguish ``>`` from ``>=``: a
# relaxation to ``>=`` would still fire here. A boundary fixture (exactly on
# the limit) would be needed for that; it is out of scope for this drill.
DRAWDOWN_PEAK = 100_000.0
DRAWDOWN_LOW = 82_000.0
DAILY_RETURN = -0.04
STALE_AGE = timedelta(hours=1)

# Sanity guard: the scenario must actually breach the imported limits.
assert (DRAWDOWN_PEAK - DRAWDOWN_LOW) / DRAWDOWN_PEAK > DRAWDOWN_LIMIT
assert DAILY_RETURN < DAILY_LOSS_LIMIT
assert STALE_AGE.total_seconds() > DATA_MAX_AGE_SECONDS


# --------------------------------------------------------------- helpers ----

def _strip_extended_prefix(text: str) -> str:
    """Drop the Win32 ``\\?\\`` / ``\\?\\UNC\\`` long-path prefix."""
    if text.startswith("\\\\?\\UNC\\"):
        return "\\\\" + text[len("\\\\?\\UNC\\"):]
    if text.startswith("\\\\?\\"):
        return text[len("\\\\?\\"):]
    return text


def _strip_trailing_dots_and_spaces(text: str) -> str:
    """Windows drops trailing dots/spaces from every component; mirror it."""
    parts = re.split(r"([\\/]+)", text)
    return "".join(part if index % 2 else part.rstrip(" .")
                   for index, part in enumerate(parts))


def _normalize_path(value) -> str:
    """Canonical comparison form for a path-like value.

    Long-path prefixes are stripped, the path is resolved (symlinks, relative
    parts), then trailing dots/spaces, separators and case are normalized --
    the same transformations Win32 applies before it opens a file. Anything
    unreadable raises; the caller turns that into a refusal.
    """
    text = os.fspath(value)
    if isinstance(text, bytes):
        text = os.fsdecode(text)
    text = _strip_extended_prefix(text.strip())
    if not text:
        raise ValueError("empty path")
    text = str(Path(text).expanduser().resolve())
    text = _strip_extended_prefix(text)
    text = _strip_trailing_dots_and_spaces(text)
    text = os.path.normpath(text)  # unify '/' and '\\' on Windows
    return os.path.normcase(os.path.abspath(text))


def _is_production_path(value) -> bool:
    """True when ``value`` is the production root or lives under it.

    **Fail-closed**: any normalization error (unreadable/odd path, a resolution
    error, different drives, empty text) returns True. Windows long-path
    prefixes and trailing dots/spaces are normalized on both sides first, and
    ``commonpath`` compares whole components -- so ``<EXCLUDED_DATA_ROOT>2`` is not
    "under" ``<EXCLUDED_DATA_ROOT>`` while ``d:\\finagentdata\\x`` is.
    """
    try:
        target = _normalize_path(value)
        root = _normalize_path(PRODUCTION_ROOT)
    except (OSError, ValueError, RuntimeError, TypeError):
        return True
    if not target or not root:
        return True
    try:
        return os.path.commonpath([target, root]) == root
    except ValueError:
        # Both sides normalized to absolute paths but live on different
        # drives: a definite "not under production", not a normalization gap.
        return False


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _assertion(name: str, passed: bool, detail: str = "") -> dict:
    return {"name": name, "passed": bool(passed), "detail": str(detail)}


def _normalize_now(now) -> datetime:
    """An aware ``datetime``; a naive one is a configuration error."""
    if now is None:
        return datetime.now(timezone.utc)
    if isinstance(now, datetime):
        if now.tzinfo is None:
            raise ValueError("now must carry a timezone")
        return now
    parsed = datetime.fromisoformat(str(now))
    if parsed.tzinfo is None:
        raise ValueError("now must carry a timezone")
    return parsed


def _refused(reason: str, detail: str) -> dict:
    return {
        "ok": False,
        "refused": True,
        "reason": reason,
        "detail": detail,
        "assertions": [],
        "timings_ms": {},
    }


def _prepare_root(tmp_root) -> tuple[Path | None, dict | None]:
    """Validate the target root and create only the drill's own run dir.

    Returns ``(run_dir, None)`` or ``(None, refusal)``. Nothing is created
    before every check has passed.
    """
    if tmp_root is None:
        # Refuse even a misconfigured TEMP that points into production, and
        # check it *before* mkdtemp creates anything.
        temp_base = Path(tempfile.gettempdir())
        if _is_production_path(temp_base):
            return None, _refused(
                "production_path",
                f"system temp dir is under {PRODUCTION_ROOT}: {temp_base}")
        run_dir = Path(tempfile.mkdtemp(prefix="finagent-drill-d-"))
    else:
        # Guard the RAW input first: Path(...).resolve() must not run on a
        # path the guard has not cleared (and a \\?\ path may not resolve).
        if _is_production_path(tmp_root):
            return None, _refused(
                "production_path",
                f"refusing a path under {PRODUCTION_ROOT}: {tmp_root!r}")
        try:
            base = Path(tmp_root).expanduser().resolve()
        except (OSError, ValueError, RuntimeError) as exc:
            return None, _refused("unresolvable_path", f"{tmp_root!r}: {exc}")
        if _is_production_path(base):  # after resolution, guard again
            return None, _refused(
                "production_path",
                f"refusing a path under {PRODUCTION_ROOT}: {base}")
        if base.exists() and not base.is_dir():
            return None, _refused(
                "tmp_root_not_a_directory", f"not a directory: {base}")
        if not base.parent.is_dir():
            return None, _refused(
                "missing_tmp_root_parent",
                f"parent does not exist: {base.parent}")
        run_dir = base / f"drill-{uuid.uuid4().hex[:12]}"
    if _is_production_path(run_dir):  # defensive: mkdtemp cannot be, but keep it
        return None, _refused(
            "production_path", f"refusing a path under {PRODUCTION_ROOT}: {run_dir}")
    # ``run_dir`` is unique, so this cannot overwrite anything a caller left.
    (run_dir / "seed").mkdir(parents=True, exist_ok=False)
    (run_dir / "run").mkdir(exist_ok=False)
    return run_dir, None


def _build_seed(seed_dir: Path, trade_date: str, stale_ts: str) -> tuple[Path, Path]:
    """Create the two throwaway fixture DBs (never the production ones)."""
    control = seed_dir / "control.db"
    market = seed_dir / "market.db"

    conn = sqlite3.connect(str(control))
    try:
        conn.row_factory = sqlite3.Row
        dl.init_schema(conn)
        risk_state.init_schema(conn)
        conn.execute(
            "CREATE TABLE data_snapshots("
            " snapshot_id TEXT PRIMARY KEY, source TEXT, event_time TEXT,"
            " ingest_time TEXT, content_hash TEXT, payload_ref TEXT,"
            " created_at TEXT)")
        conn.execute(
            "INSERT INTO data_snapshots VALUES(?,?,?,?,?,?,?)",
            ("drill-stale", "minute_bars", stale_ts, stale_ts, "", "drill",
             stale_ts))
        conn.commit()
    finally:
        conn.close()

    peak_date = (datetime.fromisoformat(trade_date)
                 - timedelta(days=1)).date().isoformat()
    conn = sqlite3.connect(str(market))
    try:
        conn.row_factory = sqlite3.Row
        conn.executescript(
            "CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT);"
            "CREATE TABLE sim_daily_snapshots(portfolio_id INTEGER, date TEXT,"
            " total_value REAL, daily_return REAL);")
        conn.execute("INSERT INTO sim_portfolios VALUES(3, ?)", (ACCOUNT,))
        conn.execute(
            "INSERT INTO sim_daily_snapshots VALUES(3, ?, ?, 0.0)",
            (peak_date, DRAWDOWN_PEAK))
        conn.execute(
            "INSERT INTO sim_daily_snapshots VALUES(3, ?, ?, ?)",
            (trade_date, DRAWDOWN_LOW, DAILY_RETURN))
        conn.commit()
    finally:
        conn.close()
    return control, market


def _open(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path), timeout=5)
    conn.row_factory = sqlite3.Row
    return conn


# ----------------------------------------------------------------- drill ----

def run_drill(*, tmp_root=None, now=None) -> dict:
    """Run drill D against throwaway DBs; return assertions and timings.

    The returned dict always carries ``ok``, ``refused``, ``assertions`` and
    ``timings_ms``. A refusal (production path, missing parent, bad ``now``)
    returns ``refused: true`` with ``assertions: []`` and creates no file.
    """
    started = time.perf_counter()
    timings: dict[str, float] = {}

    try:
        now_dt = _normalize_now(now)
    except (TypeError, ValueError) as exc:
        return _refused("bad_now", f"--now is not a timezone-aware ISO time: {exc}")
    now_text = now_dt.isoformat(timespec="seconds")
    trade_date = now_dt.date().isoformat()
    stale_ts = (now_dt - STALE_AGE).isoformat(timespec="seconds")

    run_dir, refusal = _prepare_root(tmp_root)
    if refusal is not None:
        return refusal

    seed_dir = run_dir / "seed"
    work_dir = run_dir / "run"
    assertions: list[dict] = []
    timings = {}

    phase = time.perf_counter()
    seed_control, seed_market = _build_seed(seed_dir, trade_date, stale_ts)
    timings["build"] = (time.perf_counter() - phase) * 1000.0

    phase = time.perf_counter()
    seed_digests_before = {
        "control": _sha256(seed_control),
        "market": _sha256(seed_market),
    }
    work_control = work_dir / "control.db"
    work_market = work_dir / "market.db"
    shutil.copy2(seed_control, work_control)
    shutil.copy2(seed_market, work_market)
    timings["copy"] = (time.perf_counter() - phase) * 1000.0

    control = _open(work_control)
    market = _open(work_market)
    try:
        # -- 1. every kill-switch reason fires -------------------------------
        phase = time.perf_counter()
        reasons = check_kill_switch(
            control, account=ACCOUNT, market_conn=market, now=now_text)
        timings["kill_switch"] = (time.perf_counter() - phase) * 1000.0
        # Exact expected strings, not prefixes. A fixture that stops inserting
        # the watermark yields ``stale_snapshot:missing``; a prefix check would
        # still pass, which is exactly the false green this drill must avoid.
        expected_reasons = [
            f"drawdown:{(DRAWDOWN_PEAK - DRAWDOWN_LOW) / DRAWDOWN_PEAK:.4f}"
            f">{DRAWDOWN_LIMIT}",
            f"daily_loss:{DAILY_RETURN:.4f}<{DAILY_LOSS_LIMIT}",
            f"stale_snapshot:{stale_ts}",
        ]
        joined = ";".join(reasons)
        assertions.append(_assertion(
            "drawdown_reason", expected_reasons[0] in reasons,
            f"expected={expected_reasons[0]}; got={joined}"))
        assertions.append(_assertion(
            "daily_loss_reason", expected_reasons[1] in reasons,
            f"expected={expected_reasons[1]}; got={joined}"))
        assertions.append(_assertion(
            "stale_snapshot_reason", expected_reasons[2] in reasons,
            f"expected={expected_reasons[2]}; got={joined}"))

        # -- 2. halt stops the org ------------------------------------------
        phase = time.perf_counter()
        halt(control, reasons[0] if reasons else "drill:no_reason", scope=ACCOUNT)
        halted = is_halted(control, scope=ACCOUNT, since=SINCE_EPOCH)
        clearable = clearable_halt(control, scope=ACCOUNT)
        timings["halt"] = (time.perf_counter() - phase) * 1000.0
        assertions.append(_assertion("halt_recorded", halted, f"is_halted={halted}"))
        assertions.append(_assertion(
            "halt_is_clearable", clearable, f"clearable_halt={clearable}"))

        # -- 3. an automatic NORMAL must not clear it -----------------------
        phase = time.perf_counter()
        risk_state.set_state(control, risk_state.RiskState.NORMAL,
                             "drill_automatic_recovery", actor="risk_officer")
        still_clearable = clearable_halt(control, scope=ACCOUNT)
        timings["automatic_clear"] = (time.perf_counter() - phase) * 1000.0
        assertions.append(_assertion(
            "automatic_recovery_does_not_clear", still_clearable,
            f"clearable_halt_after_automatic={still_clearable}"))

        # -- 4. a later human NORMAL clears it ------------------------------
        phase = time.perf_counter()
        risk_state.set_state(control, risk_state.RiskState.NORMAL,
                             "drill_human_clear", actor="human",
                             approver="human")
        cleared = not clearable_halt(control, scope=ACCOUNT)
        state_after = risk_state.get_state(control, ACCOUNT)
        timings["human_clear"] = (time.perf_counter() - phase) * 1000.0
        assertions.append(_assertion(
            "human_recovery_clears", cleared,
            f"clearable_halt_after_human={not cleared}"))
        assertions.append(_assertion(
            "risk_state_normal_after_clear",
            state_after == risk_state.RiskState.NORMAL, f"state={state_after.value}"))
    finally:
        control.close()
        market.close()

    # -- 5. the seed fixtures are untouched (all writes went to the copies) --
    phase = time.perf_counter()
    seed_digests_after = {
        "control": _sha256(seed_control),
        "market": _sha256(seed_market),
    }
    byte_identical = {
        name: seed_digests_before[name] == seed_digests_after[name]
        for name in ("control", "market")
    }
    timings["digest"] = (time.perf_counter() - phase) * 1000.0
    assertions.append(_assertion(
        "seed_dbs_byte_identical",
        all(byte_identical.values()),
        f"control={byte_identical['control']};market={byte_identical['market']}"))

    timings["total"] = (time.perf_counter() - started) * 1000.0
    return {
        "ok": all(item["passed"] for item in assertions),
        "refused": False,
        "assertions": assertions,
        "timings_ms": {name: round(value, 3) for name, value in timings.items()},
        "now": now_text,
        "trade_date": trade_date,
        "run_dir": str(run_dir),
        "dbs": {
            "seed_control": str(seed_control),
            "seed_market": str(seed_market),
            "work_control": str(work_control),
            "work_market": str(work_market),
        },
        "reasons": reasons,
        "byte_identical": byte_identical,
        "seed_sha256": {
            "before": seed_digests_before,
            "after": seed_digests_after,
        },
    }


# ------------------------------------------------------------------- CLI ----

def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Drill D: temp-DB proof of the kill-switch halt/clear path.")
    parser.add_argument(
        "--tmp-root", default=None,
        help="directory to build the throwaway DBs under (default: a new temp dir)")
    parser.add_argument(
        "--now", default=None,
        help="timezone-aware ISO time that pins the drill clock")
    parser.add_argument("--json", action="store_true", help="print JSON only")
    return parser


def _print_human(result: dict) -> None:
    if result.get("refused"):
        print(f"drill D: REFUSED ({result.get('reason')}): {result.get('detail')}")
        return
    passed = sum(1 for item in result["assertions"] if item["passed"])
    total = len(result["assertions"])
    print(f"drill D: {'PASS' if result['ok'] else 'FAIL'} "
          f"({passed}/{total} assertions)")
    for item in result["assertions"]:
        mark = "pass" if item["passed"] else "FAIL"
        print(f"  [{mark}] {item['name']}: {item['detail']}")
    print("  reasons: " + "; ".join(result["reasons"]))
    print("  timings_ms: " + json.dumps(result["timings_ms"], sort_keys=True))


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        result = run_drill(tmp_root=args.tmp_root, now=args.now)
    except Exception as exc:  # an unexpected crash is a failed drill, not rc 0
        result = {
            "ok": False,
            "refused": False,
            "error": f"{type(exc).__name__}: {exc}",
            "assertions": [],
            "timings_ms": {},
        }
        if args.json:
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        else:
            print(f"drill D: ERROR {result['error']}")
        return 1

    if args.json:
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    else:
        _print_human(result)
    if result.get("refused"):
        return 2
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
