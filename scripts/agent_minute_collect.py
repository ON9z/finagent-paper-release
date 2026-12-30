r"""Bounded full-universe minute-bar sweep, independent of web_server / daemon.

One process runs back-to-back sweep rounds until its session boundary
(``--until``). Each round is bounded by ``--sweep-seconds`` and starts at the
cursor the previous round persisted in ``minute_coverage_daily.last_cursor``,
so a session that never gets a full sweep still rotates through the whole
universe instead of retrying the sorted prefix (``600000`` and the rest of
``6xxxxx`` live at the tail).

Scheduling is external: ``scripts/agent_org_schedule.py`` registers
``FinAgent_Org_MinuteCollect`` with a 5-minute repetition, so Task Scheduler
restarts this process if it dies. While it is alive, ``IgnoreNew`` drops the
repeated launches; the repetition is a crash restart, not a heartbeat.

``--control-db`` is accepted for CLI symmetry with the org sidecar but is not
opened: this collector writes only ``minute_bars`` and
``minute_coverage_daily`` in ``--minute-bars-db`` and prints one JSON line per
round to stdout (the scheduled wrapper appends stdout/stderr to its log).
Nothing here needs ``web_server`` or the trading daemon to be running.

A non-trading day, a launch outside 09:25-11:35 / 12:55-15:05, and a launch
past the last ``--until`` boundary all exit 0 with ``"status": "skipped"`` and
a note: the task must not look broken on a weekend or a holiday.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from dataclasses import dataclass
from datetime import date as _date, datetime, time as _time
from pathlib import Path

# Run-from-anywhere bootstrap (same convention as scripts/agent_org_daily.py).
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.ml.minute_collector import (DEFAULT_RETRIES, DEFAULT_REQUEST_TIMEOUT,
                                     MinuteBarCollector)

DEFAULT_CONTROL_DB = r"<EXCLUDED_DATA_ROOT>\database\agent_events.db"
DEFAULT_MARKET_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DEFAULT_MINUTE_BARS_DB = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"

DEFAULT_SWEEP_SECONDS = 180.0
DEFAULT_UNTIL = "11:35,15:05"
# A zero/negative per-request timeout would mean "no wrapper" at the collector
# level (call_with_timeout treats <=0 as disabled); require a real ceiling.
MIN_REQUEST_TIMEOUT = 5.0
# Pause between rounds. A full round already takes ~30-60s at 0.2s/request;
# this only keeps a round that fails instantly from becoming a hot loop.
DEFAULT_INTERROUND_SECONDS = 5.0

# Collection windows that mirror the two scheduler triggers. The lunch break is
# not collected: there are no new bars and the API answers the same snapshot.
SESSIONS: tuple[tuple[_time, _time], ...] = (
    (_time(9, 25), _time(11, 35)),
    (_time(12, 55), _time(15, 5)),
)


class SweepError(RuntimeError):
    """A configuration/input error: exit non-zero instead of sweeping blind."""


@dataclass(frozen=True)
class SweepConfig:
    """Everything one process invocation needs; no production path is implied."""

    minute_bars_db: str
    market_db: str = DEFAULT_MARKET_DB
    control_db: str = DEFAULT_CONTROL_DB
    sweep_seconds: float = DEFAULT_SWEEP_SECONDS
    until: tuple[_time, ...] = (_time(11, 35), _time(15, 5))
    interround_seconds: float = DEFAULT_INTERROUND_SECONDS
    request_timeout: float = DEFAULT_REQUEST_TIMEOUT
    retries: int = DEFAULT_RETRIES
    # A round is bounded in time and batch size; the RSS cap is the second
    # bound: stop a session whose process grows past it instead of letting the
    # OS kill it while the user is asleep.
    max_rss_mb: float = 600.0


def parse_until(raw: str) -> tuple[_time, ...]:
    """Parse ``HH:MM[,HH:MM...]`` into a sorted tuple of boundary times."""
    boundaries: list[_time] = []
    for part in str(raw).split(","):
        part = part.strip()
        if not part:
            continue
        try:
            hour, minute = part.split(":")
            boundaries.append(_time(int(hour), int(minute)))
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"--until must be HH:MM[,...], got {raw!r}") from exc
    if not boundaries:
        raise ValueError(f"--until must be HH:MM[,...], got {raw!r}")
    return tuple(sorted(set(boundaries)))


def next_boundary(boundaries: tuple[_time, ...], now: datetime) -> _time | None:
    """The first boundary at/after ``now``'s clock time, or ``None``."""
    for boundary in boundaries:
        if boundary >= now.time():
            return boundary
    return None


def in_session(clock_time: _time) -> bool:
    """True when ``clock_time`` falls inside one of the collection windows."""
    return any(start <= clock_time <= end for start, end in SESSIONS)


def _load_calendar():
    """Production calendar when its cache exists, else the weekday fallback.

    Mirrors ``scripts/agent_org_shadow_report.py::_load_calendar``: when the
    cache file is absent there is nothing useful to wait for, so the fallback
    (Mon-Fri, no holiday exclusion) is used without constructing a calendar
    that would attempt an akshare request.
    """
    try:
        from src.utils.calendar import CALENDAR_CACHE_FILE, TradingCalendar
        cache = Path(CALENDAR_CACHE_FILE)
    except Exception:  # noqa: BLE001 — calendar module unavailable
        cache = None
    if cache is None or not cache.is_file():
        return _WeekdayCalendar()
    try:
        calendar = TradingCalendar()
        calendar.load()
    except Exception:  # noqa: BLE001 — import/load/network failure
        return _WeekdayCalendar()
    return calendar


class _WeekdayCalendar:
    """Last-resort calendar: Mon-Fri only, no holiday exclusion."""

    is_fallback = True

    def is_trading_day(self, d: _date) -> bool:
        return d.weekday() < 5


def _round_line(round_no: int, stats: dict) -> dict:
    return {
        "event": "sweep",
        "round": round_no,
        "date": stats["date"],
        "run_ts": stats["run_ts"],
        "expected_codes": stats["expected_codes"],
        "returned_codes": stats["returned_codes"],
        "batches_ok": stats["batches_ok"],
        "batches_failed": stats["batches_failed"],
        "last_cursor": stats["last_cursor"],
        "attempted_batches": stats["attempted_batches"],
        "timed_out": stats["timed_out"],
        "retried": stats["retried"],
        "deadline_hit": stats["deadline_hit"],
    }


def run(config: SweepConfig, *, client=None, calendar=None,
        now_fn=datetime.now, monotonic=time.monotonic, sleep=time.sleep,
        max_rounds: int = 10000, out=None) -> dict:
    """Run bounded sweep rounds until the session boundary; never hangs.

    Returns a summary dict whose ``status`` is one of ``completed`` (the
    boundary was reached), ``skipped`` (not a trading day / outside the
    windows / past the last boundary) or ``error``.
    """
    out = out or sys.stdout
    calendar = calendar or _load_calendar()

    started = now_fn()
    if not calendar.is_trading_day(started.date()):
        return {"status": "skipped", "reason": "non_trading_day",
                "date": started.strftime("%Y-%m-%d"), "rounds": 0,
                "note": "not a trading day; nothing to sweep"}

    boundary = next_boundary(config.until, started)
    if boundary is None:
        return {"status": "skipped", "reason": "past_until",
                "date": started.strftime("%Y-%m-%d"), "rounds": 0,
                "note": "now is past every --until boundary"}
    if not in_session(started.time()) or started.time() >= boundary:
        return {"status": "skipped", "reason": "outside_session",
                "date": started.strftime("%Y-%m-%d"), "rounds": 0,
                "until": boundary.strftime("%H:%M"),
                "note": "outside the 09:25-11:35 / 12:55-15:05 windows"}

    # Constructed only after the calendar/session gates: a skipped launch must
    # not create or open the minute-bars DB (its _init_db would mkdir a file).
    collector = MinuteBarCollector(config.minute_bars_db,
                                   market_db_path=config.market_db)
    try:
        codes = collector.load_universe_codes()
    except Exception as exc:  # noqa: BLE001 — report, fail closed
        return {"status": "error", "reason": "universe_unavailable",
                "error": f"{type(exc).__name__}: {exc}"}
    if not codes:
        return {"status": "error", "reason": "empty_universe",
                "error": f"no tradable codes in {config.market_db}"}

    if client is None:
        from src.data.sources.sina_client import SinaClient
        client = SinaClient(cache_enabled=False, rate_limit_per_minute=300)

    summary = {
        "status": "completed",
        "date": started.strftime("%Y-%m-%d"),
        "until": boundary.strftime("%H:%M"),
        "expected_codes": len(codes),
        "rounds": 0,
        "batches_ok": 0,
        "batches_failed": 0,
        "returned_codes_last": 0,
        "last_cursor": None,
        "round_deadline_hits": 0,
    }
    day = started.strftime("%Y-%m-%d")
    try:
        import psutil
        _proc = psutil.Process()
        _rss = lambda: _proc.memory_info().rss / (1024 * 1024)
    except Exception:  # psutil absent: the time/batch bounds still apply
        _rss = None

    for round_no in range(1, max_rounds + 1):
        if _rss is not None and config.max_rss_mb > 0:
            rss = _rss()
            if rss > config.max_rss_mb:
                print(json.dumps({"event": "aborted_rss", "round": round_no,
                                  "rss_mb": round(rss, 1),
                                  "cap_mb": config.max_rss_mb}),
                      file=out, flush=True)
                summary["status"] = "aborted"
                summary["reason"] = "rss_cap"
                summary["peak_rss_mb"] = round(rss, 1)
                break
        current = now_fn()
        if current.date() != started.date():
            summary["reason"] = "date_rolled_over"
            break
        if current.time() >= boundary:
            break
        if not in_session(current.time()):
            summary["reason"] = "session_closed"
            break

        try:
            cursor = collector.get_last_cursor(day)
        except Exception as first_exc:  # noqa: BLE001 — a lock is usually transient
            print(json.dumps({"event": "cursor_error", "round": round_no,
                              "error": f"{type(first_exc).__name__}: "
                                       f"{first_exc}"}),
                  file=out, flush=True)
            sleep(config.interround_seconds)
            try:
                cursor = collector.get_last_cursor(day)
            except Exception as exc:  # noqa: BLE001 — one retry failed: fail closed
                # A bars DB that cannot be read at all is not a transient lock:
                # exiting 0 with rounds=0 would look like a healthy no-op run.
                print(json.dumps({"event": "cursor_unreadable",
                                  "round": round_no,
                                  "error": f"{type(exc).__name__}: {exc}"}),
                      file=out, flush=True)
                summary["status"] = "error"
                summary["reason"] = "cursor_unreadable"
                summary["last_error"] = f"cursor: {type(exc).__name__}: {exc}"
                break
        # The per-round ceiling is min(--sweep-seconds, collect_batches' own
        # DEFAULT_ROUND_DEADLINE_SECONDS) unless --sweep-seconds is larger.
        deadline = monotonic() + config.sweep_seconds
        try:
            stats = collector.collect_batches(
                codes, client=client, now=current,
                timeout=config.request_timeout, retries=config.retries,
                start_batch=cursor, deadline=deadline, clock=monotonic)
        except Exception as exc:  # noqa: BLE001 — one bad round must not kill the session
            print(json.dumps({"event": "round_error", "round": round_no,
                              "error": f"{type(exc).__name__}: {exc}",
                              "traceback": traceback.format_exc()}),
                  file=out, flush=True)
            summary["rounds"] = round_no
            summary["last_error"] = f"{type(exc).__name__}: {exc}"
            sleep(config.interround_seconds)
            continue
        if stats is None:
            summary["status"] = "error"
            summary["reason"] = "universe_unavailable"
            break

        summary["rounds"] = round_no
        summary["batches_ok"] += stats["batches_ok"]
        summary["batches_failed"] += stats["batches_failed"]
        summary["returned_codes_last"] = stats["returned_codes"]
        summary["last_cursor"] = stats["last_cursor"]
        if stats["deadline_hit"]:
            summary["round_deadline_hits"] += 1
        print(json.dumps(_round_line(round_no, stats)), file=out, flush=True)

        if stats["attempted_batches"] == 0:
            # Nothing could even be attempted (a past deadline): stop rather
            # than spin without progress.
            summary["reason"] = "no_progress"
            break
        if now_fn().time() >= boundary:
            break
        if config.interround_seconds > 0:
            sleep(config.interround_seconds)

    return summary


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Bounded full-universe minute-bar sweep (no web_server "
                    "required). Exits 0 with status=skipped outside trading "
                    "hours.")
    parser.add_argument("--control-db", default=DEFAULT_CONTROL_DB,
                        help=f"accepted for sidecar symmetry, not opened "
                             f"(default: {DEFAULT_CONTROL_DB})")
    parser.add_argument("--market-db", default=DEFAULT_MARKET_DB,
                        help=f"universe source (default: {DEFAULT_MARKET_DB})")
    parser.add_argument("--minute-bars-db", default=DEFAULT_MINUTE_BARS_DB,
                        help=f"bars + coverage ledger (default: "
                             f"{DEFAULT_MINUTE_BARS_DB})")
    parser.add_argument("--sweep-seconds", type=float,
                        default=DEFAULT_SWEEP_SECONDS,
                        help=f"per-round wall-clock budget (default: "
                             f"{DEFAULT_SWEEP_SECONDS:g})")
    parser.add_argument("--until", default=DEFAULT_UNTIL,
                        help="session boundary HH:MM[,HH:MM]; the sweep uses "
                             "the first one at/after launch (default: "
                             f"{DEFAULT_UNTIL})")
    parser.add_argument("--interround-seconds", type=float,
                        default=DEFAULT_INTERROUND_SECONDS,
                        help=f"pause between rounds (default: "
                             f"{DEFAULT_INTERROUND_SECONDS:g})")
    parser.add_argument("--request-timeout", type=float,
                        default=DEFAULT_REQUEST_TIMEOUT,
                        help=f"per-request timeout (default: "
                             f"{DEFAULT_REQUEST_TIMEOUT:g}s)")
    parser.add_argument("--retries", type=int, default=DEFAULT_RETRIES,
                        help=f"retries per failed batch (default: "
                             f"{DEFAULT_RETRIES})")
    parser.add_argument("--max-rss-mb", type=float, default=600.0,
                        help="stop the session when the process RSS exceeds "
                             "this (MB); 0 disables (default: 600)")
    return parser


def main(argv: list[str] | None = None, *, client=None, calendar=None,
         now_fn=datetime.now, monotonic=time.monotonic, sleep=time.sleep,
         max_rounds: int = 10000) -> int:
    args = _build_parser().parse_args(argv)
    try:
        until = parse_until(args.until)
    except ValueError as exc:
        print(json.dumps({"status": "error", "reason": "bad_until",
                          "error": str(exc)}))
        return 2
    if args.sweep_seconds <= 0:
        print(json.dumps({"status": "error", "reason": "bad_sweep_seconds"}))
        return 2
    if args.request_timeout < MIN_REQUEST_TIMEOUT:
        print(json.dumps({
            "status": "error", "reason": "bad_request_timeout",
            "error": f"--request-timeout must be >= {MIN_REQUEST_TIMEOUT:g}s "
                     f"(got {args.request_timeout:g}); 0 disables the per-request "
                     f"ceiling"}))
        return 2
    config = SweepConfig(
        minute_bars_db=args.minute_bars_db,
        market_db=args.market_db,
        control_db=args.control_db,
        sweep_seconds=args.sweep_seconds,
        until=until,
        interround_seconds=args.interround_seconds,
        request_timeout=args.request_timeout,
        retries=args.retries, max_rss_mb=args.max_rss_mb,
    )
    try:
        summary = run(config, client=client, calendar=calendar,
                      now_fn=now_fn, monotonic=monotonic, sleep=sleep,
                      max_rounds=max_rounds)
    except Exception as exc:  # noqa: BLE001 — last-resort JSON error, non-zero
        print(json.dumps({"status": "error", "reason": "unhandled",
                          "error": f"{type(exc).__name__}: {exc}",
                          "traceback": traceback.format_exc()}))
        return 2
    print(json.dumps({"event": "summary", **summary}))
    return 2 if summary.get("status") == "error" else 0


if __name__ == "__main__":
    raise SystemExit(main())
