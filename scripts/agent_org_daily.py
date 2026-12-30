"""Daily sidecar driver for the Wave 1 agent org (shadow).

Runs one sync point against three databases:

* ``--control-db``     — the append-only event ledger + org runtime tables;
* ``--market-db``      — the paper portfolio (``sim_*`` tables);
* ``--minute-bars-db`` — the intraday bar feed (``minute_bars``).

Production keeps these split: ``market_data.db`` has ``sim_*`` but no
``minute_bars``, and ``minute_bars.db`` has no ``sim_*``.

Flow:
1. create every control-plane schema the org runtime needs;
2. register a PIT ``minute_bars`` watermark from the bar DB's own bar time
   (never from the wall clock), with a stable id per ``(date, bar time)``;
3. for each step of ``org_roles.SYNC_STEPS[sync]``, append one message with a
   stable ``message_id`` and drain the bus with a single worker;
4. print a JSON summary; exit non-zero when a required DB/schema is missing.

Stable keys: a re-run of the same ``(date, sync)`` reuses the same message ids,
the same decision id and the same snapshot id, so it neither duplicates
artifacts nor orders. ``org_chair.run_sync`` skips steps already recorded
``done``.

Wave 2 (``--wave2``, default on) merges the deterministic macro / event /
learning agents: ``macro_analyst`` and ``event_analyst`` run in ``preopen``
before the PM; ``learning_officer`` runs in ``night`` and closes the
outcome -> lesson loop. They read the market/control DBs only; a missing
optional source writes a noted empty artifact instead of failing the sync.

The same flag also mounts ``quant_researcher`` (P1): a read-only research brief
in ``preopen`` and ``decision``, emitted after the PM plan so it can rank the
plan's symbol. ``--no-wave2`` filters that step too (it has no handler there).

``--research-advisory`` (default off) threads the latest research nightly
digest at/before the trade date into ``quant_researcher``: the request message
gets ``research_digest``, and the handler copies a size-bounded view of it
(status, verdict counts, a capped protocol table, source + content hash) into
the ``ResearchBrief`` artifact, which is what the PM/challenger actually read.
It is read-only *context for the advisor*, never a decision input; no step,
artifact type or count changes. A missing/corrupt/future-dated digest becomes
``null`` plus ``research_digest_note``: the advisory can never fail the sync.

Wave 3 rides the same flag (it consumes Wave 2/3 artifacts, so ``--no-wave2``
mounts neither group): ``scenario_stress`` runs last in ``preopen``; in
``night`` the appended ``meta_auditor`` audits the day's org tables and
``strategy_evolver`` proposes ``active:false`` calibration candidates from the
learning digest. All three are read-only and never place an order.

By default the sidecar is **shadow**: ``execution_trader`` is built without an
override, so it passes ``shadow=True`` and the ShadowBroker never fills. Only
``agent_paper`` is supported: the Wave 1 handlers and the gateway routing
hardcode that account, so any other ``--account`` is rejected instead of being
partially honoured.

``--live`` is the explicit, auditable switch that closes the shadow path for
one run: ``execution_trader`` then passes ``shadow=False`` to
``gateway_adapter.submit_signal(..., market_conn=...)`` and the real
``agent_paper`` **paper** broker is reachable (still paper money, never real
trading). That broker loads the account's *provisioned* portfolio from
``--market-db`` (it never creates one) and fills the BUY at the resolved price,
so ``OrderFilled`` becomes 1. It is authorised two ways -- exit 2, not one step
dispatched, otherwise:

* ``--confirm-live <trade_date>`` equals this run's resolved trade date
  (manual, per-run acknowledgement); or
* an operator-armed live window (``live_window.is_armed``) returns ``ok`` for
  this account and trade date. The sidecar is only a **reader** of that window;
  a missing/expired/revoked/malformed/unreadable window is a refusal whose
  reason is the ``is_armed`` vocabulary (``no_window``, ``expired:<until>``,
  ``revoked``, ``malformed``, ``error:<Type>``).

Both paths also require the account's risk state to be ``NORMAL`` (read before
the control schema is initialized) and that the ``(trade_date, sync)`` has not
already completed in shadow (live must replace the scheduled task, never
relabel a finished shadow sync).

While the window is armed, every live run also evaluates the C2 demotion
preconditions **inside the run** (the 21:10 gate is the scheduled counterpart,
but a missed gate must not leave live trading running):

* a ``HaltTriggered`` for this account, or a ``RiskStateChanged`` to
  ``HALT_ALL``, recorded since the window's ``activated_at``;
* the previous trading day's gate result (``agent_org_shadow_report``) is
  unclean.

Either one revokes the window (``live_window.revoke``), clears
``sim_portfolios.is_active`` and refuses the run. Both checks are fail closed:
an unreadable ledger or an unresolvable previous day demotes. They are side
effects **only** for an armed window; a manual ``--confirm-live`` run with no
window has nothing to demote.

A live summary gains ``"live": true, "executed": true``; a day the calendar
skips says ``executed: false``. The ``clean`` verdict is computed exactly as in
shadow. No new event type is written and no extra file is created: the switch
is visible only in the summary (and, with ``--notify``, in the alert). Without
``--live`` the sidecar never reads the window at all -- shadow output is
byte-identical whether a window is armed, expired or absent.

The account's ``enabled`` flag is never written here: enabling paper trading is
a provisioning decision, not the sidecar's. Nor is ``sim_portfolios.is_active``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
from datetime import date as _date, datetime, timedelta, timezone
from pathlib import Path

# Run-from-anywhere bootstrap (same convention as scripts/agent_day_report.py).
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.agent import (agent_lessons, agent_registry, agent_turns, artifacts,
                       blackboard, cost_governor, decision_ledger as dl,
                       kill_switch, live_window, llm_proposal,
                       message_bus as mb, org_alerts, org_chair, org_handlers,
                       org_roles, pit_snapshot, pretrade, proposal_builder,
                       quant_researcher, risk_state, wave2_agents, wave3_agents,
                       worker_pool)

ACCOUNT = "agent_paper"
WORKER_ID = "sidecar"
STEP_DEADLINE_MINUTES = 10

# Local (Beijing) clock windows in which a sync may start. Task Scheduler's
# ``StartWhenAvailable`` can run a missed task hours later; a decision sync
# that starts at 09:00 the next morning would mark *that* morning's agenda
# done and poison the scheduled run. A run outside its own window is refused
# (exit 2, zero steps) for shadow and live alike -- catch-up runs are never
# replayed, they are dropped.
SYNC_WINDOWS = {
    "preopen": (7 * 60, 9 * 60 + 30),
    "midday": (11 * 60, 13 * 60 + 30),
    "decision": (13 * 60 + 30, 15 * 60 + 30),
    "close": (17 * 60, 19 * 60 + 30),
    "night": (19 * 60 + 30, 23 * 60 + 30),
}

DEFAULT_CONTROL_DB = os.environ.get(
    "AGENT_EVENTS_DB", r"<EXCLUDED_DATA_ROOT>\database\agent_events.db")
DEFAULT_MARKET_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DEFAULT_MINUTE_BARS_DB = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"

SYNC_CHOICES = ("preopen", "midday", "decision", "close", "night")

# Production keeps the paper portfolio and the bar feed in separate files.
REQUIRED_MARKET_TABLES = (
    "sim_portfolios", "sim_positions", "sim_trades", "sim_daily_snapshots",
    "sim_orders",
)
REQUIRED_MINUTE_BAR_TABLES = ("minute_bars",)

# Deterministic stand-in for the LLM arm: the sidecar never calls a network.
FAKE_PROPOSAL = {"symbol": "600000", "side": "BUY", "quantity": 100}
FAKE_CRITIQUE = {"objection": None}


def fake_llm(task: str, ctx: dict) -> dict:
    if task == "propose":
        return dict(FAKE_PROPOSAL)
    if task == "critique":
        return dict(FAKE_CRITIQUE)
    return {}


def _rule_proposal(trade_date: str, market_conn: sqlite3.Connection,
                   account: str, *, selection_root: str | None = None,
                   calendar=None) -> tuple[dict | None, str]:
    """The deterministic PM arm's proposal: the top screened symbol not held.

    ``(None, reason)`` means no usable screen; the caller falls back to the
    legacy fixed proposal and records ``rule_proposal_fallback``. The symbol is
    only a *candidate* -- pretrade/risk/compliance still gate the order.
    """
    rows, reason = llm_proposal.load_selection_for(
        trade_date, root=selection_root, calendar=calendar)
    if not rows:
        return None, reason or "selection_missing"
    held = {str(item.get("symbol"))
            for item in llm_proposal._positions(market_conn, account)}
    for row in rows:
        symbol = str(row.get("symbol") or "")
        if not symbol or symbol in held:
            continue
        score = row.get("score")
        reasons = [str(item) for item in (row.get("reasons") or [])]
        basis = f"screener score={score}" if score is not None else "screener"
        if reasons:
            basis += "; " + "; ".join(reasons)[:200]
        proposal = {"symbol": symbol, "side": "BUY", "confidence": 0.6,
                    "hypothesis": "screener top-N", "horizon": "T+5"}
        proposal["basis"] = basis
        return proposal, ""
    return None, "selection_all_held"


def _cached_llm_fn(proposal: dict, abstain_reason: str = ""):
    """Replay the one real proposal into the PM handler; critique stays deterministic."""
    def llm(task: str, ctx: dict) -> dict:
        if task == "propose":
            if proposal:
                return dict(proposal)
            return {"abstain": True, "reason": abstain_reason or "no_proposal"}
        if task == "critique":
            return dict(FAKE_CRITIQUE)
        return {}
    return llm


class SidecarError(RuntimeError):
    """A required DB, table, account or option is unsupported: fail closed."""


class OutsideSyncWindow(SidecarError):
    """The run clock is outside this sync's start window: drop, never replay."""

    note = "outside_sync_window"


class ResumeDecisionConflict(SidecarError):
    """A retry would cite a different decision id than the first attempt.

    The first attempt's step messages are append-only and already carry one
    decision id; silently switching the key on the retry would leave execution
    citing a decision the plan does not match. Fail closed instead (no steps
    dispatched for this attempt).
    """

    note = "resume_decision_conflict"


# The sidecar's clock source. Production reads the wall clock; the CLI cannot
# pin it for live (``--now`` + ``--live`` is refused), and tests replace this
# module-level callable so the suite is deterministic on any calendar day.
_now_clock = dl.utc_now


def _local_now() -> datetime:
    """The current local naive clock from the injectable clock source.

    An unreadable source falls back to the machine clock (the guard must not
    fail open with "no time"); callers that cannot read a clock at all are
    refused separately.
    """
    clock = _as_clock(_now_clock())
    return clock if clock is not None else datetime.now()


def _as_clock(value) -> datetime | None:
    """``datetime``/ISO text -> a *local naive* clock; ``None`` if unreadable.

    An aware value (the ledger's UTC ``utc_now``) is converted to the machine's
    local zone: the windows are local wall-clock windows.
    """
    if isinstance(value, datetime):
        clock = value
    elif isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            clock = datetime.fromisoformat(text)
        except ValueError:
            return None
    else:
        return None
    if clock.tzinfo is not None:
        clock = clock.astimezone().replace(tzinfo=None)
    return clock


def _window_text(sync: str) -> str:
    start, end = SYNC_WINDOWS[sync]
    return f"{start // 60:02d}:{start % 60:02d}-{end // 60:02d}:{end % 60:02d}"


def _sync_window_ok(sync: str, now=None) -> bool:
    """True when ``now`` is inside ``sync``'s local start window.

    ``now`` is injectable (tests pin it); ``None`` means the current local
    clock from ``_now_clock``. An unknown sync or an unreadable clock is False
    (fail closed). Bounds are inclusive **to the second**: 09:30:00 is inside
    preopen and 09:30:01 is outside.
    """
    window = SYNC_WINDOWS.get(sync)
    if window is None:
        return False
    clock = _as_clock(now) if now is not None else _local_now()
    if clock is None:
        return False
    second = clock.hour * 3600 + clock.minute * 60 + clock.second
    start, end = window
    return start * 60 <= second <= end * 60


# --------------------------------------------------------------- schema ----

# C7 fix round 1: the decision id a (trade_date, sync) cited on its first
# attempt. Step messages are append-only, so a retry must reuse this key; a
# recomputed key that differs is a conflict (never a silent switch).
_SYNC_DECISIONS_SCHEMA = """
CREATE TABLE IF NOT EXISTS org_sync_decisions (
    trade_date  TEXT NOT NULL,
    sync        TEXT NOT NULL,
    decision_id TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    PRIMARY KEY (trade_date, sync)
);
"""


def _init_schemas(conn: sqlite3.Connection) -> None:
    for module in (dl, pit_snapshot, agent_registry, risk_state, mb, artifacts,
                   blackboard, org_chair, agent_turns, cost_governor,
                   agent_lessons, org_alerts):
        module.init_schema(conn)
    conn.executescript(_SYNC_DECISIONS_SCHEMA)
    conn.commit()


def _stored_sync_decision(conn: sqlite3.Connection, trade_date: str,
                          sync: str) -> str | None:
    """The decision id this ``(trade_date, sync)`` cited on its first attempt."""
    try:
        row = conn.execute(
            "SELECT decision_id FROM org_sync_decisions"
            " WHERE trade_date=? AND sync=?", (trade_date, sync)).fetchone()
    except sqlite3.Error:
        return None
    return str(row[0]) if row is not None else None


def _record_sync_decision(conn: sqlite3.Connection, trade_date: str,
                          sync: str, decision_id: str) -> str:
    """Persist the key once; return the value actually stored.

    ``INSERT OR IGNORE`` makes two concurrent first attempts converge on the
    winner; the caller compares the returned value with its own computed key
    and treats a difference as a conflict.
    """
    conn.execute(
        "INSERT OR IGNORE INTO org_sync_decisions"
        "(trade_date, sync, decision_id, created_at) VALUES(?,?,?,?)",
        (trade_date, sync, decision_id, dl.utc_now()))
    conn.commit()
    stored = _stored_sync_decision(conn, trade_date, sync)
    # The row was just inserted or already existed; a None here means the
    # table vanished under us, which cannot be allowed to pass as success.
    return stored if stored is not None else decision_id


# ------------------------------------------------------------------ DBs ----

def _open_table_db(path: str, label: str,
                   required: tuple[str, ...]) -> sqlite3.Connection:
    if not os.path.isfile(path):
        raise SidecarError(f"{label} not found: {path}")
    try:
        conn = sqlite3.connect(path, timeout=5)
    except sqlite3.Error as exc:
        raise SidecarError(f"cannot open {label} {path}: {exc}") from exc
    conn.row_factory = sqlite3.Row
    have = {row[0] for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}
    missing = [t for t in required if t not in have]
    if missing:
        conn.close()
        raise SidecarError(f"{label} {path} missing tables: {missing}")
    return conn


def _open_market_db(path: str) -> sqlite3.Connection:
    return _open_table_db(path, "market DB", REQUIRED_MARKET_TABLES)


def _open_minute_bars_db(path: str) -> sqlite3.Connection:
    return _open_table_db(path, "minute-bars DB", REQUIRED_MINUTE_BAR_TABLES)


def _open_control_db(path: str) -> sqlite3.Connection:
    parent = os.path.dirname(os.path.abspath(path))
    if not os.path.isdir(parent):
        raise SidecarError(f"control DB directory not found: {parent}")
    try:
        return dl.connect(path)
    except sqlite3.Error as exc:
        raise SidecarError(f"cannot open control DB {path}: {exc}") from exc


def _require_account(market_conn: sqlite3.Connection, account: str) -> int:
    row = market_conn.execute(
        "SELECT id FROM sim_portfolios WHERE name=?", (account,)).fetchone()
    if row is None:
        raise SidecarError(f"account {account!r} is not in sim_portfolios")
    return int(row["id"])


def _ensure_registry(conn: sqlite3.Connection, account: str) -> None:
    """Seed only an EMPTY registry, then require the account.

    ``agent_registry.seed_defaults`` upserts every account with ``enabled=0``;
    calling it on a provisioned registry would *disable* ``agent_paper``.
    The sidecar must never flip an account flag.
    """
    count = conn.execute("SELECT COUNT(*) FROM agent_accounts").fetchone()[0]
    if count == 0:
        agent_registry.seed_defaults(conn)
    try:
        agent_registry.get_account(conn, account)
    except agent_registry.UnknownAccount as exc:
        raise SidecarError(str(exc)) from exc


def _bar_snapshot_id(trade_date: str, bar_ts: str) -> str:
    digest = hashlib.sha256(bar_ts.encode("utf-8")).hexdigest()[:12]
    return f"snap-mb-{trade_date}-{digest}"


def _register_bar_snapshot(conn: sqlite3.Connection,
                           bar_conn: sqlite3.Connection,
                           trade_date: str, now: str) -> str | None:
    """Register the ``minute_bars`` PIT watermark from the bar's own time.

    ``minute_bars`` stores the collector's local wall clock (naive); attach the
    local offset before the ledger normalizes to UTC. No bar => no snapshot (the
    gateway then rejects the order fail-closed). The id is stable per
    ``(date, bar time)``, so a re-run that dispatches nothing does not append a
    second watermark.
    """
    row = bar_conn.execute("SELECT MAX(timestamp) FROM minute_bars").fetchone()
    raw = row[0] if row else None
    if not raw:
        return None
    bar_dt = datetime.fromisoformat(str(raw))
    if bar_dt.tzinfo is None:
        bar_dt = bar_dt.astimezone()
    bar_ts = bar_dt.isoformat(timespec="seconds")
    snapshot_id = _bar_snapshot_id(trade_date, bar_ts)
    existing = conn.execute(
        "SELECT 1 FROM data_snapshots WHERE snapshot_id=?", (snapshot_id,)
    ).fetchone()
    if existing is not None:
        return snapshot_id
    # ``register_snapshot`` directly (not ``register_data_snapshot``): the
    # wrapper mints a uuid, and the caller needs the stable id. ``event_time``
    # is still the bar's own time, never ``now``.
    return pit_snapshot.register_snapshot(
        conn, "minute_bars", bar_ts, now, f"minute_bars:{trade_date}",
        snapshot_id=snapshot_id)


# -------------------------------------------------------------- messages ----

def _message_id(trade_date: str, sync: str, step_no: int, agent: str) -> str:
    return f"{trade_date}:{sync}:{step_no}:{agent}"


def _ensure_message(conn: sqlite3.Connection, *, message_id: str, trade_date: str,
                    sync: str, step: dict, now: str,
                    decision_id: str | None = None,
                    extra_payload: dict | None = None) -> None:
    """Append the step message once; a re-run reuses the stored row.

    Every step of a sync that has an execution step carries the same
    ``decision_id`` in its payload, so Risk/Compliance verdicts are bound to the
    decision that execution will cite (not just to the trade date).
    ``extra_payload`` (only the opt-in research advisory) is merged after the
    decision key; with it omitted the payload is byte-identical to before.
    """
    existing = conn.execute(
        "SELECT 1 FROM agent_messages WHERE message_id=?", (message_id,)).fetchone()
    if existing is not None:
        return
    deadline = datetime.fromisoformat(now) + timedelta(minutes=STEP_DEADLINE_MINUTES)
    payload = {"decision_id": decision_id} if decision_id else {}
    if extra_payload:
        payload = {**payload, **extra_payload}
    mb.append_message(conn, {
        "message_id": message_id,
        "trade_date": trade_date,
        "from_agent": "org_chair",
        "to_agent": step["agent"],
        "kind": "request",
        "correlation_id": f"{trade_date}:{sync}:{step['agent']}",
        "deadline_ts": deadline.isoformat(timespec="seconds"),
        "as_of": now,
        "source_event_ids": [],
        "payload": payload,
    })


def _sync_steps(sync: str, wave2: bool) -> list[dict]:
    """The canonical step list, minus the Wave 2/3 agents when ``wave2`` is off.

    ``--no-wave2`` must restore Wave 1 behavior, not dispatch messages that have
    no handler. Wave 3 consumes Wave 2/3 artifacts (the learning digest, the
    org agenda), so it is removed with Wave 2 -- a dispatched step with no
    mounted handler would dead-letter and fail the sync. Removing a step also
    drops it from every remaining ``depends_on`` (a filtered PM then has no
    missing dependency and still runs after the data steward by list order).
    The canonical ``SYNC_STEPS`` table is never mutated.
    """
    steps = [dict(step) for step in org_roles.SYNC_STEPS[sync]]
    if wave2:
        return steps
    off = set(org_roles.WAVE2_ROLES) | set(org_roles.WAVE3_ROLES)
    kept = [step for step in steps if step["agent"] not in off]
    kept_agents = {step["agent"] for step in kept}
    for step in kept:
        step["depends_on"] = [d for d in step["depends_on"] if d in kept_agents]
    return kept


def _read_research_digest(trade_date: str) -> tuple[dict | None, str, str]:
    """``(latest research digest, note, source)``; never raises.

    Source order: the newest ``<research_dir>/digest/<YYYY-MM-DD>.json`` whose
    date is at or before ``trade_date`` (a future-dated file would be
    look-ahead), then ``<research_dir>/panel/digest.json`` -- and the panel
    fallback is date-gated too: its own ``as_of``/``date`` must be at or
    before ``trade_date``. Both are written by
    ``scripts/run_research_nightly.py``; ``research_dir`` resolves
    ``FINAGENT_RESEARCH_DIR`` at call time, like the rest of the wing.

    ``source`` is the path relative to the research root (for the artifact's
    provenance), or ``""`` when nothing usable was found.

    The digest is advisory context, not an input to any decision, so every
    failure is a note instead of an exception: ``digest_unavailable`` (the
    research wing cannot be imported / an unusable trade date),
    ``digest_unreadable`` (I/O), ``digest_invalid`` (not a JSON object, or a
    panel digest with no usable date), ``digest_missing`` (nothing at/before
    the trade date) or ``digest_after_trade_date`` (the panel fallback is
    dated after the run -- reading it would be look-ahead).
    """
    try:
        # Lazy: the advisory is optional, so a broken research import must not
        # break the sidecar's module import or a default-off run.
        from src.research.protocol import research_dir
        root = Path(research_dir())
        cutoff = _date.fromisoformat(str(trade_date))
    except Exception:  # noqa: BLE001 - advisory is best-effort context
        return None, "digest_unavailable", ""
    try:
        dated = []
        for candidate in (root / "digest").glob("*.json"):
            try:
                day = _date.fromisoformat(candidate.stem)
            except ValueError:
                continue  # "<pid>-<experiment>.audit.json" sidecars
            if day <= cutoff:
                dated.append((day, candidate.name, candidate))
        panel_fallback = not dated
        if dated:
            path = max(dated)[2]
            source = f"digest/{path.name}"
        else:
            path = root / "panel" / "digest.json"
            source = "panel/digest.json"
            if not path.is_file():
                return None, "digest_missing", ""
        raw = path.read_text(encoding="utf-8")
    except OSError:
        return None, "digest_unreadable", ""
    try:
        digest = json.loads(raw)
    except ValueError:
        return None, "digest_invalid", source
    if not isinstance(digest, dict):
        return None, "digest_invalid", source
    if panel_fallback:
        # The panel file has no date in its name; gate on its own stamp so a
        # future-dated panel digest cannot leak into an earlier trade date.
        try:
            digest_day = _date.fromisoformat(
                str(digest.get("as_of") or digest.get("date")))
        except ValueError:
            return None, "digest_invalid", source
        if digest_day > cutoff:
            return None, "digest_after_trade_date", source
    return digest, "ok", source


def _decision_key(trade_date: str, sync: str, steps: list[dict]) -> str | None:
    """The stable decision id for this sync, or ``None`` without an execution step."""
    if not any(s["agent"] == "execution_trader" for s in steps):
        return None
    return f"{trade_date}:{sync}:execution_trader"


def _message_decision_keys(conn: sqlite3.Connection, trade_date: str,
                           sync: str) -> set[str | None] | None:
    """Decision ids cited by this sync's existing step messages.

    ``None`` means the sync has no messages yet (a fresh run). One message with
    no readable ``decision_id`` contributes ``None`` to the set, so a partially
    written or legacy message cannot silently supply a key.
    """
    prefix = f"{trade_date}:{sync}:"
    try:
        rows = conn.execute(
            "SELECT payload_json FROM agent_messages"
            " WHERE trade_date=? AND substr(message_id, 1, ?)=?",
            (trade_date, len(prefix), prefix)).fetchall()
    except sqlite3.Error:
        return None
    if not rows:
        return None
    keys: set[str | None] = set()
    for row in rows:
        try:
            payload = json.loads(row[0] or "{}")
        except (TypeError, ValueError):
            payload = {}
        cited = payload.get("decision_id") if isinstance(payload, dict) else None
        keys.add(cited if isinstance(cited, str) and cited else None)
    return keys


def _desired_decision_key(market_conn: sqlite3.Connection | None, account: str,
                          trade_date: str, sync: str,
                          steps: list[dict]) -> tuple[str | None, dict | None]:
    """``(decision id this attempt would cite, exit candidate or None)``.

    The sync-derived key applies only to a sync that has an execution step; a
    deterministic exit candidate replaces it with the stable exit key (C7b).
    """
    key = _decision_key(trade_date, sync, steps)
    if key is None:
        return None, None
    candidate = (org_handlers.exit_candidate(market_conn, account, trade_date)
                 if market_conn is not None else None)
    if candidate is not None:
        return f"{trade_date}:exit:{candidate['symbol']}", candidate
    return key, None


def _seed_decision(conn: sqlite3.Connection, *, trade_date: str, sync: str,
                   step_key: str | None, snapshot_id: str | None,
                   proposal: dict, confidence_source: str = "rule",
                   account: str = ACCOUNT,
                   candidate: dict | None = None) -> str | None:
    """Write the DecisionProposed for ``step_key`` (the id every step cites).

    ``step_key`` is resolved before seeding (``_desired_decision_key`` plus the
    persisted ``org_sync_decisions`` row), so a retry seeds exactly the key its
    append-only messages already carry. A deterministic exit candidate wins
    over the LLM/rule proposal: the decision is a full-available SELL.
    ``None`` means this sync has no execution step (nothing to cite) or an
    abstain (no decision is written; the key still binds the messages, so
    execution reaches the plan gate instead of a spurious veto).
    """
    if step_key is None:
        return None
    if candidate is not None:
        proposal_builder.propose(
            conn, account=account, stage="exit",
            symbol=str(candidate["symbol"]), intent="SELL",
            hypothesis=str(candidate["hypothesis"]),
            confidence=float(candidate["confidence"]),
            confidence_source="rule", snapshot_id=snapshot_id or "",
            actor="agent_org_daily", decision_key=step_key,
            trade_date=trade_date,
        )
        return step_key
    symbol = proposal.get("symbol") if isinstance(proposal, dict) else None
    side = proposal.get("side") if isinstance(proposal, dict) else None
    if not symbol or side not in ("BUY", "SELL"):
        # Abstain (or an unusable proposal): there is no decision to cite.
        return None
    confidence = proposal.get("confidence")
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
        confidence = 0.6
    proposal_builder.propose(
        conn, account=account, stage=sync,
        symbol=str(symbol), intent=str(side),
        hypothesis=str(proposal.get("hypothesis") or "sidecar shadow proposal"),
        confidence=float(confidence),
        confidence_source=confidence_source, snapshot_id=snapshot_id or "",
        actor="agent_org_daily", decision_key=step_key, trade_date=trade_date,
    )
    return step_key


def _sync_complete(conn: sqlite3.Connection, trade_date: str, sync: str,
                   steps: list[dict]) -> bool:
    """True when every agent in ``steps`` is already ``done`` for this sync.

    Keyed by agent (not by a row count) so a ``--no-wave2`` run is not fooled by
    Wave 2 rows left behind by an earlier run.
    """
    agents = [step["agent"] for step in steps]
    try:
        rows = conn.execute(
            "SELECT agent, status FROM org_agenda WHERE trade_date=? AND sync=?",
            (trade_date, sync)).fetchall()
    except sqlite3.OperationalError:
        # A fresh control DB has no org_agenda: nothing has completed yet.
        return False
    stored = {row["agent"]: row["status"] for row in rows}
    return all(stored.get(agent) == "done" for agent in agents)


def _existing_decision_key(conn: sqlite3.Connection, trade_date: str, sync: str,
                          steps: list[dict]) -> str | None:
    """The decision id this completed ``(trade_date, sync)`` actually cited.

    The append-only step messages are the authority: every message of the sync
    carries the id its first attempt used. A same-date exit decision written by
    a *different* sync (e.g. preopen) is never adopted here. The persisted
    ``org_sync_decisions`` row and (for pre-fix DBs) the sync key are fallbacks.
    """
    if _decision_key(trade_date, sync, steps) is None:
        return None
    prefix = f"{trade_date}:{sync}:"
    try:
        rows = conn.execute(
            "SELECT payload_json FROM agent_messages"
            " WHERE trade_date=? AND substr(message_id, 1, ?)=?"
            " ORDER BY message_id",
            (trade_date, len(prefix), prefix)).fetchall()
    except sqlite3.Error:
        rows = []
    for row in rows:
        try:
            payload = json.loads(row[0] or "{}")
        except (TypeError, ValueError):
            continue
        cited = payload.get("decision_id") if isinstance(payload, dict) else None
        if isinstance(cited, str) and cited:
            return cited
    stored = _stored_sync_decision(conn, trade_date, sync)
    if stored is not None:
        return stored
    key = _decision_key(trade_date, sync, steps)
    row = conn.execute(
        "SELECT 1 FROM agent_events WHERE decision_id=?"
        " AND event_type='DecisionProposed' LIMIT 1", (key,)).fetchone()
    return key if row is not None else None


def _with_turns(conn: sqlite3.Connection, trade_date: str,
                handlers: dict) -> dict:
    """Wrap each handler in a turn row so observability is wired, not just schema."""
    wrapped = {}

    def make(agent: str, fn):
        def run(msg):
            turn_id = msg["message_id"]
            agent_turns.start_turn(conn, turn_id, agent, turn_id, trade_date)
            try:
                out = fn(msg)
            except Exception as exc:
                agent_turns.finish_turn(conn, turn_id, "failed", 0, 0, 0, repr(exc))
                raise
            agent_turns.finish_turn(conn, turn_id, "done", 0, 0, 0)
            return out
        return run

    for agent, fn in handlers.items():
        wrapped[agent] = make(agent, fn)
    return wrapped


def _make_dispatch(*, conn: sqlite3.Connection, handlers: dict, trade_date: str,
                   sync: str, processed: list, dispatched: list,
                   decision_id: str | None = None,
                   research_advisory_payload: dict | None = None):
    def dispatch(step: dict) -> None:
        step_no = int(step["step_no"])
        agent = str(step["agent"])
        mid = _message_id(trade_date, sync, step_no, agent)
        dispatched.append({"step_no": step_no, "agent": agent})
        _ensure_message(
            conn, message_id=mid, trade_date=trade_date, sync=sync,
            step=step, now=dl.utc_now(), decision_id=decision_id,
            # R8: only the researcher's request carries the advisory context.
            extra_payload=(research_advisory_payload
                           if agent == "quant_researcher" else None))
        while True:
            # Only claim roles this run can serve: a leftover Wave 2 message
            # must stay pending for a later wave2 run, not be dead-lettered
            # by a --no-wave2 drain that has no handler for it.
            result = worker_pool.run_once(conn, handlers, worker_id=WORKER_ID,
                                          agents=set(handlers))
            if result is None:
                break
            processed.append(result)
        row = conn.execute(
            "SELECT status FROM agent_message_state WHERE message_id=?",
            (mid,)).fetchone()
        state = row[0] if row else None
        if state != "done":
            # Dead-lettered (two failed attempts) or never claimable. Fail the
            # step so org_chair records the real cause and (for critical roles)
            # degrades the account -- never report a false success.
            raise RuntimeError(f"step {mid} did not complete (state={state!r})")
    return dispatch


# --------------------------------------------------------------- summary ----

def _artifacts_by_type(conn: sqlite3.Connection, trade_date: str,
                       sync: str) -> dict[str, int]:
    prefix = f"{trade_date}:{sync}:"
    rows = conn.execute(
        "SELECT type, COUNT(*) AS n FROM agent_artifacts"
        " WHERE substr(effect_id, 1, ?)=? GROUP BY type ORDER BY type",
        (len(prefix), prefix)).fetchall()
    return {row["type"]: int(row["n"]) for row in rows}


def _order_decision_prefixes(trade_date: str, sync: str) -> list[str]:
    """Decision-id prefixes whose orders belong to this run's sync.

    C7b: an exit-seeded decision-sync order cites ``"{date}:exit:{symbol}"``,
    not ``"{date}:{sync}:..."``. Both start with the trade date, but only a
    sync that actually has an execution step can produce an exit order, so
    other syncs keep the narrow prefix (an order is never attributed to the
    close/night row just because it happened that day).
    """
    prefixes = [f"{trade_date}:{sync}:"]
    if any(step["agent"] == "execution_trader"
           for step in org_roles.SYNC_STEPS.get(sync, ())):
        prefixes.append(f"{trade_date}:exit:")
    return prefixes


def _live_kill_switch_reasons(conn: sqlite3.Connection,
                              market_conn: sqlite3.Connection,
                              account: str, now: str | None) -> list[str]:
    """Kill-switch reasons for a live start; any exception is a refusal.

    Checks the account's drawdown / daily loss in ``market_conn`` and each
    required feed's own watermark in the control ledger. Fail closed: an
    unreadable market DB or ledger becomes an ``error:<Type>`` reason instead
    of letting a live run proceed.
    """
    try:
        return kill_switch.check_kill_switch(
            conn, account=account, market_conn=market_conn, now=now,
            required_sources={"minute_bars": 900, "daemon_signal": 900})
    except Exception as exc:  # noqa: BLE001 - fail closed on any exception
        return [f"error:{type(exc).__name__}"]


def _kill_switch_refusal(*, conn: sqlite3.Connection,
                         market_conn: sqlite3.Connection, account: str,
                         trade_date: str, reasons: list[str],
                         now_iso: str | None) -> str:
    """Refuse a live start; demote only when an armed window authorises it."""
    detail = "; ".join(reasons)
    try:
        armed, _reason = live_window.is_armed(conn, account, trade_date)
    except Exception:  # noqa: BLE001 - unknown window: fail closed
        armed = True
    if armed:
        return _demote_and_refuse(
            conn=conn, market_conn=market_conn, account=account,
            reason="kill_switch", detail=detail, now_iso=now_iso)
    return (f"live refused: kill_switch:{detail} "
            "(no steps dispatched; no armed window to demote)")


def _is_exit_decision_key(trade_date: str, decision_id) -> bool:
    """True when ``decision_id`` is this date's exit key (candidate seeded)."""
    return (isinstance(decision_id, str)
            and decision_id.startswith(f"{trade_date}:exit:"))


def _sync_exit_plan(conn: sqlite3.Connection, trade_date: str,
                    sync: str) -> bool:
    """True when this sync's PM produced an exit plan (``exit_rule`` present).

    Reading the plan (not only the decision key) covers the upgrade path where
    a pre-fix partial run already sealed its messages under the sync key: the
    retried PM can still propose an exit under that adopted key, and an order
    it fails to place must not certify the day clean.
    """
    prefix = f"{trade_date}:{sync}:"
    try:
        row = conn.execute(
            "SELECT payload_json FROM agent_artifacts"
            " WHERE type='DecisionProposal' AND substr(effect_id, 1, ?)=?"
            " ORDER BY rowid DESC LIMIT 1",
            (len(prefix), prefix)).fetchone()
    except sqlite3.Error:
        return False
    if row is None:
        return False
    try:
        payload = json.loads(row[0] or "{}")
    except (TypeError, ValueError):
        return False
    rule = payload.get("exit_rule") if isinstance(payload, dict) else None
    return isinstance(rule, str) and bool(rule)


def _execution_report_reason(conn: sqlite3.Connection, trade_date: str,
                             sync: str) -> str:
    """``reason`` of this sync's ``ExecutionReport``; a gap label when absent."""
    prefix = f"{trade_date}:{sync}:"
    try:
        row = conn.execute(
            "SELECT payload_json FROM agent_artifacts"
            " WHERE type='ExecutionReport' AND substr(effect_id, 1, ?)=?"
            " ORDER BY rowid DESC LIMIT 1",
            (len(prefix), prefix)).fetchone()
    except sqlite3.Error:
        return "no_execution_report"
    if row is None:
        return "no_execution_report"
    try:
        payload = json.loads(row[0] or "{}")
    except (TypeError, ValueError):
        return "unreadable_execution_report"
    reason = payload.get("reason") if isinstance(payload, dict) else None
    return str(reason) if isinstance(reason, str) and reason else "no_reason"


def _orders(conn: sqlite3.Connection, trade_date: str, sync: str) -> dict:
    prefixes = _order_decision_prefixes(trade_date, sync)
    clause = " OR ".join("substr(decision_id, 1, ?)=?" for _ in prefixes)
    params = [value for prefix in prefixes for value in (len(prefix), prefix)]
    rows = conn.execute(
        "SELECT event_type, payload_json FROM agent_events"
        " WHERE event_type IN ('OrderSubmitted','OrderFilled','OrderRejected')"
        f"   AND ({clause}) ORDER BY event_id",
        params).fetchall()
    submitted = filled = 0
    rejected: dict[str, int] = {}
    for row in rows:
        if row["event_type"] == "OrderSubmitted":
            submitted += 1
        elif row["event_type"] == "OrderFilled":
            filled += 1
        else:
            reason = str(json.loads(row["payload_json"]).get("reason", ""))
            rejected[reason] = rejected.get(reason, 0) + 1
    return {"submitted": submitted, "filled": filled,
            "rejected_by_reason": rejected}


def _dead_letter_count(conn: sqlite3.Connection, trade_date: str) -> int:
    """Dead-lettered messages for this trade date; 0 when the tables are absent.

    Bookkeeping for the alert must never fail a sync, so a missing table reads
    as "nothing known to be dead" (0) rather than raising.
    """
    try:
        row = conn.execute(
            "SELECT COUNT(*) FROM agent_messages m"
            " JOIN agent_message_state s ON s.message_id=m.message_id"
            " WHERE m.trade_date=? AND s.status='failed'", (trade_date,)
        ).fetchone()
    except sqlite3.Error:
        return 0
    return int(row[0] or 0) if row else 0


def _live_refusal(trade_date: str, confirm_live: str | None) -> str | None:
    """Why a live run must be refused, or ``None`` when the confirmation holds.

    ``--confirm-live`` must be the run's *resolved* trade date, not merely a
    date: acknowledging yesterday's date while running today's sync is exactly
    the mistake the flag exists to make impossible.
    """
    if confirm_live is None:
        return (f"--live requires --confirm-live {trade_date}; refusing to run "
                "(no steps dispatched)")
    if confirm_live != trade_date:
        return (f"--live --confirm-live {confirm_live!r} does not match the run "
                f"trade date {trade_date!r}; refusing to run "
                "(no steps dispatched)")
    return None


# ------------------------------------------------- live window (C3) --------
#
# The sidecar is a *reader* of the operator-armed window; it never arms one.
# ``live_window.is_armed`` already fail-closes every failure into a reason, so
# this section only turns that reason into a refusal and evaluates the two
# demotion preconditions (which are side effects, hence only for live + armed).

def _peek_live_window(control_db: str, account: str,
                      trade_date: str) -> tuple[bool, str]:
    """``live_window.is_armed`` without creating the control DB.

    A live refusal must not bootstrap production state, so a missing file is
    ``no_window`` (nothing can be armed in a DB that does not exist). Opened
    ``mode=ro`` like the read-only scorecard.
    """
    path = Path(control_db)
    if not path.is_file():
        return False, "no_window"
    try:
        conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    except sqlite3.Error as exc:
        return False, f"error:{type(exc).__name__}"
    try:
        conn.row_factory = sqlite3.Row
        return live_window.is_armed(conn, account, trade_date)
    except Exception as exc:  # noqa: BLE001 - fail closed by contract
        return False, f"error:{type(exc).__name__}"
    finally:
        conn.close()


def _live_window_refusal(reason: str, trade_date: str) -> str:
    """The operator-facing refusal for an unusable armed window."""
    return (f"live refused: {reason} (no --confirm-live and no armed live "
            f"window covering {trade_date}); refusing to run "
            "(no steps dispatched)")


def _parse_utc(value) -> datetime | None:
    """An ISO timestamp on the UTC timeline, or ``None`` when unreadable.

    A naive stamp cannot be placed on the ledger's UTC timeline, so it is
    treated as unreadable (callers fail closed). Comparing raw text would let
    a mixed-offset ``ts`` invert the "since activation" test.
    """
    try:
        stamp = datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None
    if stamp.tzinfo is None:
        return None
    return stamp.astimezone(timezone.utc)


def _halt_since_activation(conn: sqlite3.Connection, account: str,
                           activated_at) -> tuple[bool, str | None]:
    """Has this account halted at/after the window's ``activated_at``?

    Counts a ``HaltTriggered`` for ``account`` or a ``RiskStateChanged`` whose
    state is ``HALT_ALL``. ``is_armed`` alone cannot see this: a human NORMAL
    legitimately clears the *startup* halt check (``clearable_halt``), yet the
    window must still be demoted for the halt that happened inside it.

    Fail closed: an unreadable ledger, a malformed payload, a naive/absent
    activation time, or any query error returns ``True``.
    """
    try:
        rows = conn.execute(
            "SELECT ts, event_type, payload_json FROM agent_events"
            " WHERE event_type IN ('HaltTriggered','RiskStateChanged')"
            " ORDER BY event_id").fetchall()
    except sqlite3.Error as exc:
        return True, f"halt_check_error:{type(exc).__name__}"
    since = _parse_utc(activated_at)
    for row in rows:
        event_type = row["event_type"]
        try:
            payload = json.loads(row["payload_json"])
        except (TypeError, ValueError):
            return True, "halt_check_error:payload"
        if not isinstance(payload, dict):
            return True, "halt_check_error:payload"
        if event_type == "HaltTriggered":
            if str(payload.get("scope")) != account:
                continue
        else:  # RiskStateChanged
            if str(payload.get("state")).upper() != "HALT_ALL":
                continue
            if str(payload.get("account")) != account:
                continue
        stamp = _parse_utc(row["ts"])
        if stamp is None:
            # A halt whose time cannot be placed cannot be shown to be older
            # than the window: treat it as inside (fail closed).
            return True, "halt_check_error:ts"
        if since is None or stamp >= since:
            return True, None
    return False, None


def _previous_trading_day(calendar, trade_date: str) -> _date | None:
    """The trading day strictly before ``trade_date`` (bounded scan)."""
    try:
        day = _date.fromisoformat(str(trade_date))
    except ValueError:
        return None
    probe = day - timedelta(days=1)
    for _ in range(getattr(_shadow_report(), "_MIN_SCAN_DAYS", 366)):
        try:
            if calendar.is_trading_day(probe):
                return probe
        except Exception:  # noqa: BLE001 - an unusable calendar: fail closed
            return None
        probe -= timedelta(days=1)
    return None


def _shadow_report():
    """Lazy import of the read-only scorecard (keeps shadow startup unchanged)."""
    from scripts import agent_org_shadow_report
    return agent_org_shadow_report


def _window_covers_day(window: dict, day_iso: str) -> bool:
    """True when ``day_iso`` is inside ``[activated_at date, until]``.

    Only a day the window actually covered may treat its fills as expected.
    An unreadable activation/until date is ``False`` (a fill is not excused).
    """
    try:
        until = _date.fromisoformat(str(window.get("until")))
        day = _date.fromisoformat(str(day_iso))
    except (TypeError, ValueError):
        return False
    if day > until:
        return False
    activated = _parse_utc(window.get("activated_at"))
    return activated is not None and activated.date() <= day


def _previous_day_clean(*, control_db: str, log_dir, calendar,
                        trade_date: str, window: dict) -> tuple[bool, str | None]:
    """``(clean, prev_iso)`` for the trading day before ``trade_date``.

    Reuses the read-only scorecard (``build_report(days=1, end_date=prev)``)
    and reads ``days[0]``. Fills are expected only when the window covers that
    previous day, mirroring the 21:10 gate's armed ``--allow-live-fills``.

    Fail closed: no resolvable previous day, an empty report, or any error is
    ``(False, prev_or_None)``.
    """
    prev = _previous_trading_day(calendar, trade_date)
    if prev is None:
        return False, None
    prev_iso = prev.isoformat()
    try:
        report = _shadow_report().build_report(
            control_db=control_db, log_dir=log_dir, days=1,
            end_date=prev_iso, calendar=calendar,
            allow_live_fills=_window_covers_day(window, prev_iso))
    except Exception:  # noqa: BLE001 - fail closed
        return False, prev_iso
    days = report.get("days") or []
    if not days:
        return False, prev_iso
    return bool(days[0].get("clean")), prev_iso


def _demote_and_refuse(*, conn: sqlite3.Connection,
                       market_conn: sqlite3.Connection, account: str,
                       reason: str, detail: str,
                       now_iso: str | None) -> str:
    """Revoke the armed window, clear ``is_active``, return the refusal text.

    Never raises: the caller is already on the refuse path, and a half-done
    demotion must still be reported as a refusal (the revoked row alone makes
    ``is_armed`` false for every later run). Errors are appended so a reviewer
    can see which half failed.
    """
    errors: list[str] = []
    try:
        live_window.revoke(conn, account, now=now_iso)
    except Exception as exc:  # noqa: BLE001 - report, never raise
        errors.append(f"window_revoke_error:{type(exc).__name__}")
    try:
        market_conn.execute(
            "UPDATE sim_portfolios SET is_active=0 WHERE name=?", (account,))
        market_conn.commit()
    except sqlite3.Error as exc:
        errors.append(f"is_active_error:{type(exc).__name__}")
    suffix = f"; {'; '.join(errors)}" if errors else ""
    return (f"live refused: {reason}: {detail}. Demotion attempted "
            f"(revoke window + sim_portfolios.is_active=0){suffix} "
            "(no steps dispatched)")


_DEMOTION_HALT = "halt"
_DEMOTION_PREV = "prev"


def _demotion_refusal(*, conn: sqlite3.Connection,
                      market_conn: sqlite3.Connection, account: str,
                      control_db: str, trade_date: str, calendar,
                      log_dir, now_iso: str | None,
                      phase: str) -> str | None:
    """One demotion precondition for an armed window (``None`` if it holds).

    ``phase="halt"`` is evaluated **before** ``_require_normal_risk_state`` so
    a halt that is still in force demotes (revoke + refuse) instead of being
    pre-empted by the generic non-NORMAL message. ``phase="prev"`` runs after
    the startup checks. Only an armed window is judged: a manual
    ``--confirm-live`` run with no window has nothing to demote. Everything
    else is fail closed -- an unreadable ledger/window or an unresolvable
    previous day revokes and refuses.
    """
    armed, _reason = live_window.is_armed(conn, account, trade_date)
    if not armed:
        return None
    try:
        window = live_window.read_window(conn, account) or {}
    except Exception as exc:  # noqa: BLE001 - an armed-but-unreadable row
        return _demote_and_refuse(
            conn=conn, market_conn=market_conn, account=account,
            reason="demotion:halt",
            detail=(f"the armed window row became unreadable "
                    f"({type(exc).__name__}); a live run cannot verify the "
                    "demotion preconditions"),
            now_iso=now_iso)

    if phase == _DEMOTION_HALT:
        activated_at = window.get("activated_at")
        halted, halt_note = _halt_since_activation(conn, account, activated_at)
        if halted:
            note = f" ({halt_note})" if halt_note else ""
            return _demote_and_refuse(
                conn=conn, market_conn=market_conn, account=account,
                reason="demotion:halt",
                detail=("a HaltTriggered/HALT_ALL was recorded for "
                        f"{account!r} since the window was activated at "
                        f"{activated_at!r}{note}"),
                now_iso=now_iso)
        return None

    clean, prev_iso = _previous_day_clean(
        control_db=control_db, log_dir=log_dir, calendar=calendar,
        trade_date=trade_date, window=window)
    if not clean:
        return _demote_and_refuse(
            conn=conn, market_conn=market_conn, account=account,
            reason="demotion:prev_unclean",
            detail=(f"the previous trading day ({prev_iso or 'unresolved'}) "
                    "is unclean"),
            now_iso=now_iso)
    return None


def _window_closed_refusal(reason: str, trade_date: str) -> str:
    """The armed window stopped being ok between the peek and the dispatch."""
    return (f"live refused: window_closed:{reason} (the armed window that "
            f"authorised this run is no longer ok for {trade_date}); refusing "
            "to run (no steps dispatched)")


def _live_portfolio_loader(market_conn: sqlite3.Connection, market_db: str):
    """Load the provisioned ``agent_paper`` paper portfolio for a live order.

    ``PaperPortfolio(use_sqlite3=True, ...)`` *creates* the account row when it
    is missing; provisioning must stay an operator decision, so a missing row
    raises here and the gateway records a visible ``broker_factory_exception``
    instead of silently creating an account from the execution path.

    The returned ``PaperPortfolio`` opens its own sqlite connection (one per
    broker construction, i.e. one per live order) and the gateway has no close
    hook; the sidecar is a one-order-per-run CLI, so that connection lives until
    process exit. The existence check reuses the sidecar's already-open
    ``market_conn`` and creates no second connection.
    """
    def load(account: str):
        row = market_conn.execute(
            "SELECT 1 FROM sim_portfolios WHERE name=?", (account,)).fetchone()
        if row is None:
            raise LookupError(f"portfolio not provisioned: {account!r}")
        # Lazy import: shadow runs must not import the simulation stack.
        from src.simulation.portfolio import PaperPortfolio
        return PaperPortfolio(use_sqlite3=True, db_path=market_db, name=account)
    return load


def _table_exists(conn: sqlite3.Connection, name: str) -> bool:
    try:
        row = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (name,)).fetchone()
    except sqlite3.Error as exc:
        raise SidecarError(
            f"live refused: cannot read the control DB schema ({exc})") from exc
    return row is not None


def _risk_state_table_exists(conn: sqlite3.Connection) -> bool:
    return _table_exists(conn, "agent_risk_state")


def _require_normal_risk_state(conn: sqlite3.Connection, account: str) -> None:
    """Live runs start only from ``NORMAL`` with no un-cleared halt.

    Both checks are read *before* the control-plane schema is initialized, so
    a refusal creates no table and no row.

    * risk state: a fresh control DB (no ``agent_risk_state``) has the runtime
      default ``NORMAL``; a stored non-enum value (``ValueError``) or an
      unreadable row is not ``NORMAL``, so it fails closed;
    * halts: an account with a ``HaltTriggered`` newer than the last
      ``RiskStateChanged`` carrying ``approver='human'`` / ``state=NORMAL`` is
      refused even when the stored state already reads ``NORMAL``. A fresh DB
      (no ``agent_events`` and no ``agent_risk_state``) has no halt history;
      once either table exists, an unreadable halt history fails closed.
    """
    if not _risk_state_table_exists(conn) and not _table_exists(conn, "agent_events"):
        return  # fresh control DB: NORMAL, no halt history
    if _risk_state_table_exists(conn):
        try:
            state = risk_state.get_state(conn, account)
        except ValueError as exc:
            raise SidecarError(
                f"live refused: risk state for {account!r} is unreadable ({exc})"
            ) from exc
        except sqlite3.Error as exc:
            raise SidecarError(
                f"live refused: risk state for {account!r} is unreadable ({exc})"
            ) from exc
        if state != risk_state.RiskState.NORMAL:
            raise SidecarError(
                f"live refused: risk state for {account!r} is {state.value}; "
                "only NORMAL may start a live sync")
    if kill_switch.clearable_halt(conn, scope=account):
        raise SidecarError(
            f"live refused: a halt for {account!r} has not been cleared by a "
            "human NORMAL risk state; clear the halt before a live sync")


def _risk_state_value(conn: sqlite3.Connection, account: str) -> str:
    """The account risk state (upper-case enum value); ``unknown`` if unreadable.

    ``ValueError`` is ``RiskState("BOGUS")`` on a stored row that is not a valid
    enum: without it, a bogus row escapes summary assembly and every re-run of
    the sync dies before it can report anything.
    """
    try:
        return risk_state.get_state(conn, account).value
    except (sqlite3.Error, ValueError):
        return "unknown"


def _cost_state_value(conn: sqlite3.Connection, trade_date: str) -> str:
    """The day's cost-governor state; ``unknown`` if unreadable."""
    try:
        return cost_governor.state(conn, trade_date)
    except sqlite3.Error:
        return "unknown"


def _alert_for(summary: dict, already_sent=()) -> dict:
    """Send the summary alert, reporting (never raising) a composition failure.

    Only the exception type is reported: ``str(exc)`` can carry a webhook URL
    (and with it a token/SendKey), and this dict is printed to stdout.
    """
    try:
        return org_alerts.send(summary, already_sent=already_sent)
    except Exception as exc:  # last-resort guard: an alert never fails a sync
        return {"sent": False, "reasons": [], "title": "",
                "error": f"AlertFailed:{type(exc).__name__}"}


def _notify_fatal(sync: str, trade_date: str, exc: BaseException) -> None:
    """Best-effort fatal alert; the exception *type* only (no message/URL)."""
    try:
        from src.utils.notify import Notifier
        Notifier().send(f"FinAgent[{sync}] {trade_date} fatal",
                        f"error={type(exc).__name__}")
    except Exception:
        pass


# -------------------------------------------------------------- calendar ----

_CALENDAR = None


def _trading_calendar():
    """The process-wide ``TradingCalendar`` (loaded once; cache first).

    ``is_fallback`` is the caller's signal that the calendar cannot judge a
    holiday: in that case the run proceeds and says so in the summary.
    """
    global _CALENDAR
    if _CALENDAR is None:
        from src.utils.calendar import TradingCalendar
        calendar = TradingCalendar()
        calendar.load()
        _CALENDAR = calendar
    return _CALENDAR


def _calendar_range(calendar) -> tuple[_date, _date] | None:
    """The calendar's loaded date range, from its own trading dates.

    ``TradingCalendar.is_trading_day`` is a dict lookup: a date outside the
    loaded range is *not known to be a non-trading day*, it is simply absent.
    Reading the range explicitly keeps a 2027 date from silently no-opping.
    """
    dates = getattr(calendar, "_trading_dates", None)
    if not dates:
        return None
    try:
        return min(dates), max(dates)
    except (TypeError, ValueError):
        return None


def _calendar_note(*, trade_date: str, force: bool, calendar) -> str:
    """``not_a_trading_day`` when the run must be skipped, else a note.

    A fallback calendar (weekdays only, no holiday exclusion) cannot judge a
    holiday, so the run proceeds and records ``calendar_fallback`` instead of
    silently treating a holiday as a trading day. A date outside the calendar's
    loaded range is *unknown*, not a holiday: proceed with
    ``calendar_out_of_range`` rather than no-op as if it were a weekend.
    """
    if calendar.is_fallback:
        return "calendar_fallback"
    if force:
        return ""
    try:
        day = _date.fromisoformat(trade_date)
    except ValueError:
        return ""  # not a date this guard can judge; the sync itself will report
    loaded = _calendar_range(calendar)
    if loaded is None or not (loaded[0] <= day <= loaded[1]):
        return "calendar_out_of_range"
    return "" if calendar.is_trading_day(day) else "not_a_trading_day"


# ------------------------------------------------------------------ run ----

def run(*, sync: str, trade_date: str, control_db: str, market_db: str,
        minute_bars_db: str, account: str = ACCOUNT, llm: bool = False,
        llm_client=None, wave2: bool = True, notify: bool = False,
        force: bool = False, live: bool = False,
        confirm_live: str | None = None, calendar=None,
        now=None, log_dir=None, research_advisory: bool = False,
        selection_advisory: bool = False,
        selection_root: str | None = None) -> dict:
    """Run one sync point. Raises ``SidecarError`` when a required input is absent.

    ``llm`` (default off) makes the PM arm call ``llm_proposal.propose_from_llm``
    once per sync behind the cost gate; the same proposal is replayed into the
    handler so a single run never pays for two identical calls. ``llm_client``
    is an injection point for tests; production builds the real client.

    ``wave2`` (default on) merges the deterministic macro/event/learning
    handlers and the Wave 3 stress/audit/evolver handlers into the Wave 1 set.
    A missing optional market source yields an empty, noted artifact rather
    than failing the sync.

    ``notify`` (default off) sends one Feishu alert after the summary is
    assembled, and only when the summary needs a human (see
    ``org_alerts.compose_alert``). Off still reports an explicit
    ``summary["alert"]`` so "not asked to notify" is distinguishable from
    "notified and quiet". A reason already alerted for this trade date is not
    sent again (``agent_alerts_sent``); an attempted send -- delivered or not
    -- is recorded so a broken channel cannot loop every sync.

    ``force`` bypasses the holiday guard. On a non-trading day the run does
    nothing and reports ``note="not_a_trading_day"``; with a fallback
    (weekday-only) calendar it proceeds and reports
    ``note="calendar_fallback"``.

    ``live`` (default off) switches ``execution_trader`` from the ShadowBroker
    to the real ``agent_paper`` paper broker. It is refused before any step
    unless ``confirm_live`` equals ``trade_date`` **or** the operator-armed
    live window is ``ok`` for this account and date, and the account's risk
    state is ``NORMAL``; a sync already completed in shadow is refused too (a
    live re-run would inherit a shadow summary and claim nothing live
    happened). While the window is armed, the C2 demotion preconditions are
    evaluated in-run (a halt/HALT_ALL since ``activated_at``, or an unclean
    previous trading day): either revokes the window, clears
    ``sim_portfolios.is_active`` and refuses. The summary then carries
    ``live: true, executed: true`` while ``ok`` / ``clean`` keep their shadow
    meanings; a day the calendar skips reports ``live: true, executed: false``.

    ``log_dir`` is where the scheduled sidecar writes its per-sync JSON lines;
    the demotion precondition reads the previous day's verdict from there
    (default: ``agent_org_shadow_report.DEFAULT_LOG_DIR``). It is never read
    on a shadow run.

    ``research_advisory`` (default off) adds ``research_digest`` to the
    ``quant_researcher`` request payload, read from the latest research
    digest at/before ``trade_date`` (``digest/<date>.json``, else the
    date-gated ``panel/digest.json``); the handler copies a size-bounded view
    of it into the ``ResearchBrief`` artifact. It is read-only context for the
    advisor, never a decision input; a missing/corrupt/future-dated digest
    yields ``null`` plus ``research_digest_note`` and never fails the sync.
    Off leaves the payload, artifacts and message counts unchanged.

    ``selection_advisory`` (default off) replaces the PM's liquidity candidate
    list with the screener's rows for ``trade_date`` (newest
    ``<selection_root>/selection/<date>.json`` at or before it, at most one
    trading day stale) and passes the same symbols as a **hard** allow-list:
    an out-of-set proposal is dropped before it can seed a decision. A
    missing/stale/corrupt/invalid file falls back to the old candidate list and
    records ``selection_fallback`` in the summary -- never fails the sync. Off
    calls nothing and adds no key, so shadow output is byte-identical.

    ``now`` pins the clock ``_sync_window_ok`` reads for internal callers
    (tests / replay diagnostics); ``None`` means the current local clock from
    ``_now_clock``. The CLI refuses ``--now`` together with ``--live``: the
    live same-day guard and the quote age must read the wall clock. A sync
    outside its start window raises ``OutsideSyncWindow`` -- exit 2, zero
    steps, no table created -- for shadow and live alike: a catch-up run is
    dropped, never replayed onto the next day's agenda.
    """
    if sync not in SYNC_CHOICES:
        raise SidecarError(f"unknown sync {sync!r}; expected one of {SYNC_CHOICES}")
    # Keep the scheduling clock: the body below re-binds ``now`` to the
    # ledger's append clock.
    schedule_clock = _as_clock(now) if now is not None else _local_now()
    if not _sync_window_ok(sync, schedule_clock):
        raise OutsideSyncWindow(
            f"sync {sync!r} is outside its run window {_window_text(sync)} "
            f"(local) at "
            f"{schedule_clock.isoformat() if schedule_clock else now!r}; "
            "refusing to run (note: outside_sync_window)")
    # True only when the armed window (not a manual acknowledgement) is what
    # authorised this run; only then does a later window close abort it.
    window_authorised = live and confirm_live is None
    if live:
        if confirm_live is not None:
            refusal = _live_refusal(trade_date, confirm_live)
            if refusal is not None:
                raise SidecarError(refusal)
        else:
            # No manual acknowledgement: the operator-armed window is the
            # authorisation. The sidecar only reads it (never creates the DB).
            armed, window_reason = _peek_live_window(
                control_db, account, trade_date)
            if not armed:
                raise SidecarError(
                    _live_window_refusal(window_reason, trade_date))
        # A live sync is a same-day operation: filling today's broker at
        # yesterday's trade date would price/cap the order against the wrong
        # day. In production this is the wall clock (``_now_clock``); the
        # CLI cannot pin it for live.
        try:
            trade_day = _date.fromisoformat(str(trade_date))
        except ValueError:
            trade_day = None
        if trade_day is None or schedule_clock is None or \
                trade_day != schedule_clock.date():
            raise SidecarError(
                "live refused: live_trade_date_not_today "
                f"(trade_date={trade_date!r}, "
                f"now={schedule_clock.isoformat() if schedule_clock else now!r}); "
                "live must run on its own trade date")
    if account != ACCOUNT:
        # The Wave 1 handlers and the gateway route are hardcoded to
        # ``agent_paper``; accepting another name would only look supported.
        raise SidecarError(
            f"account {account!r} is not supported; only {ACCOUNT!r} is routed")
    cal = calendar if calendar is not None else _trading_calendar()
    calendar_note = _calendar_note(
        trade_date=trade_date, force=force, calendar=cal)
    if live:
        # Live must know the exchange calendar: a fallback (weekdays only) or a
        # date outside the loaded range cannot rule out a holiday, and a live
        # order on a closed market is wrong. Shadow keeps the old note-and-run.
        range_note = _calendar_note(trade_date=trade_date, force=False,
                                    calendar=cal)
        if getattr(cal, "is_fallback", False) or \
                range_note == "calendar_out_of_range":
            raise SidecarError(
                "live refused: calendar_out_of_range "
                f"(trade_date={trade_date!r}, "
                f"fallback={bool(getattr(cal, 'is_fallback', False))}); "
                "--force does not override this in live")
    if calendar_note == "not_a_trading_day":
        skipped = {
            "ok": True,
            # No steps ran, so the day is not a verified clean day. An explicit
            # value keeps a consumer from reading a missing key as success.
            "clean": False,
            "note": "not_a_trading_day",
            "sync": sync,
            "date": trade_date,
            "account": account,
            "wave2": wave2,
            "llm": {"called": 0, "abstain": False, "reason": "", "proposals": 0},
            "steps": {"total": 0, "dispatched": [], "done": [], "failed": None,
                      "reason": ""},
            "messages_processed": 0,
            "worker_runs": 0,
            "alert": {"sent": False, "reasons": [], "title": "", "error": ""},
        }
        if live:
            # ``live`` says the switch was on; ``executed`` says it changed
            # anything. Nothing ran, so the pair must not read as a live day.
            skipped["live"] = True
            skipped["executed"] = False
        return skipped
    steps = _sync_steps(sync, wave2)

    # S2: the screener advisory is read-only context for the PM. The reader
    # never raises; a bad/missing/stale file degrades to the liquidity list and
    # is reported. Nothing is added to the summary unless the flag is on.
    selection_state: dict = {}
    rule_fallback: str | None = None
    selection_rows = None
    selection_allowed: set[str] | None = None
    if selection_advisory:
        selection_rows, selection_fallback = llm_proposal.load_selection_for(
            trade_date, root=selection_root, calendar=cal)
        if selection_rows:
            selection_allowed = {row["symbol"] for row in selection_rows}
            selection_state["selection_candidates"] = [
                row["symbol"] for row in selection_rows]
        else:
            selection_state["selection_fallback"] = (
                selection_fallback or "selection_missing")

    market_conn = bar_conn = conn = None
    try:
        market_conn = _open_market_db(market_db)
        bar_conn = _open_minute_bars_db(minute_bars_db)
        _require_account(market_conn, account)
        conn = _open_control_db(control_db)
        complete = None
        if live:
            # Every live refusal runs before _init_schemas: a degraded account
            # or an already-completed sync must not create any control-plane
            # table. A missing agent_risk_state/organ_agenda table is a fresh
            # DB (NORMAL / not complete), handled inside the helpers.
            demotion_dbs = dict(
                conn=conn, market_conn=market_conn, account=account,
                control_db=control_db, trade_date=trade_date, calendar=cal,
                log_dir=(log_dir if log_dir is not None
                         else getattr(_shadow_report(), "DEFAULT_LOG_DIR", None)),
                now_iso=dl.utc_now())
            # C3: the halt precondition runs FIRST, while the halt is still in
            # force. `_require_normal_risk_state` below would pre-empt it with
            # a generic non-NORMAL refusal and leave the armed window live.
            halt_demotion = _demotion_refusal(
                **demotion_dbs, phase=_DEMOTION_HALT)
            if halt_demotion is not None:
                raise SidecarError(halt_demotion)
            _require_normal_risk_state(conn, account)
            complete = _sync_complete(conn, trade_date, sync, steps)
            if complete:
                # A completed sync was run in shadow: its agenda says done, so
                # a live re-run would dispatch nothing and inherit a shadow
                # summary that reads like a live day. Refuse instead.
                raise SidecarError(
                    "sync already completed (shadow); live must run in place "
                    "of the scheduled task, or use another trade date")
            # C3: the previous day's gate result, evaluated inside the run so a
            # missed 21:10 gate cannot leave live trading running. Side effects
            # only for an armed window; a manual --confirm-live run has none.
            prev_demotion = _demotion_refusal(
                **demotion_dbs, phase=_DEMOTION_PREV)
            if prev_demotion is not None:
                raise SidecarError(prev_demotion)
            if window_authorised:
                # TOCTOU: the window that authorised this run was read twice
                # (CLI peek, run peek) on separate connections. Re-read it on
                # the demotion connection just before dispatch; a window that
                # closed in between must not get a live order.
                still_armed, closed_reason = live_window.is_armed(
                    conn, account, trade_date)
                if not still_armed:
                    raise SidecarError(
                        _window_closed_refusal(closed_reason, trade_date))
            # Review: a live start must not trade through a drawdown / daily
            # loss breach or a stale feed. Runs after the window/halt demotion
            # checks and before _init_schemas/dispatch: fail closed on every
            # exception; an armed window is demoted, a manual confirm is only
            # refused.
            reasons = _live_kill_switch_reasons(
                conn, market_conn, account, _now_clock())
            if reasons:
                raise SidecarError(_kill_switch_refusal(
                    conn=conn, market_conn=market_conn, account=account,
                    trade_date=trade_date, reasons=reasons,
                    now_iso=dl.utc_now()))
        _init_schemas(conn)
        _ensure_registry(conn, account)

        has_pm = any(s["agent"] == "portfolio_manager" for s in steps)
        if complete is None:
            complete = _sync_complete(conn, trade_date, sync, steps)

        now = dl.utc_now()
        # ``_now_clock`` is the per-evaluation clock the quote-age and gateway
        # freshness rules call (production: wall clock; tests replace it). It
        # is never a value captured at run start.
        quote_clock_fn = _now_clock
        snapshot_id = _register_bar_snapshot(conn, bar_conn, trade_date, now)
        # A finished sync has no step left to dispatch, so a re-run must not
        # spend a reservation or a real call whose proposal would be discarded.
        measured_llm = bool(llm and has_pm and not complete)
        llm_status = {"called": 0, "abstain": False, "reason": "", "proposals": 0}

        # C7 fix round 1: the decision id is resolved from (and persisted for)
        # the first attempt. A retry must cite the same key its append-only
        # messages already carry; a recomputed key that differs (typically a
        # stop-loss appearing after a mid-sync crash) aborts fail-closed rather
        # than mixing ids across attempts.
        desired_key, candidate = _desired_decision_key(
            market_conn, account, trade_date, sync, steps)
        if complete:
            decision_key = _existing_decision_key(conn, trade_date, sync, steps)
            llm_fn = fake_llm
        else:
            seed_needed = True
            stored_key = _stored_sync_decision(conn, trade_date, sync)
            if stored_key is not None:
                if desired_key != stored_key:
                    raise ResumeDecisionConflict(
                        f"resume_decision_conflict: {trade_date} {sync} first "
                        f"cited {stored_key!r}, this attempt computed "
                        f"{desired_key!r}; refusing to mix decision ids across "
                        "attempts (no steps dispatched)")
                decision_key = stored_key
            else:
                # Upgrade path (pre-fix partial run): messages exist but no
                # ``org_sync_decisions`` row. Adopt the key they all cite --
                # the plan already belongs to it -- instead of recording the
                # freshly recomputed key (which may now be an exit key). A
                # sync without an execution step cites no decision id at all,
                # so it keeps the old path (``desired_key is None``).
                cited = (_message_decision_keys(conn, trade_date, sync)
                         if desired_key is not None else None)
                if cited is not None:
                    if len(cited) != 1 or None in cited:
                        raise ResumeDecisionConflict(
                            f"resume_decision_conflict: {trade_date} {sync} "
                            f"existing messages cite {sorted(map(str, cited))!r}"
                            "; upgrade_path_no_key (cannot adopt one key; "
                            "no steps dispatched)")
                    adopted = next(iter(cited))
                    recorded = _record_sync_decision(
                        conn, trade_date, sync, adopted)
                    if recorded != adopted:
                        raise ResumeDecisionConflict(
                            f"resume_decision_conflict: {trade_date} {sync} "
                            f"upgrade_path_no_key: stored {recorded!r} while "
                            f"messages cite {adopted!r} (no steps dispatched)")
                    decision_key = recorded
                    # The existing decision under that key stays authoritative;
                    # do not seed a second (possibly different) decision.
                    seed_needed = False
                else:
                    decision_key = desired_key
                    if decision_key is not None:
                        recorded = _record_sync_decision(
                            conn, trade_date, sync, decision_key)
                        if recorded != decision_key:
                            raise ResumeDecisionConflict(
                                f"resume_decision_conflict: {trade_date} "
                                f"{sync} recorded {recorded!r} while this "
                                f"attempt computed {decision_key!r} "
                                "(no steps dispatched)")
                        decision_key = recorded
            if measured_llm:
                # Live can only trade a symbol with a same-day minute bar; the
                # pretrade gate would deny it otherwise. Shadow proposes from
                # the daily cross-section unchanged.
                universe_filter = None
                if live:
                    # Stocks only (0/3/6/8): funds and bonds keep their band
                    # for shadow checks, but are never offered to the live arm.
                    universe_filter = (
                        lambda symbol: pretrade.is_stock_board_symbol(symbol)
                        and pretrade.live_price(
                            bar_conn, symbol, trade_date,
                            now_fn=quote_clock_fn) is not None)
                # One paid call per sync: the proposal is replayed into the handler.
                outcome = llm_proposal.propose_from_llm(
                    conn, market_conn, trade_date=trade_date, account=account,
                    llm_client=llm_client, day=trade_date,
                    universe_filter=universe_filter,
                    screened=selection_rows,
                    allowed_symbols=selection_allowed)
                proposals = outcome.get("proposals") or []
                if selection_advisory:
                    # Observable answer to "was the screen actually used?":
                    # enabled=1 with in_set=0 is a visible, auditable outcome,
                    # not a silent success.
                    selection_state["selection_advisory_enabled"] = 1
                    selection_state["proposals_in_screened_set"] = sum(
                        1 for item in proposals
                        if selection_allowed
                        and str(item.get("symbol")) in selection_allowed)
                proposal = proposals[0] if proposals else {}
                llm_fn = _cached_llm_fn(proposal, str(outcome.get("reason") or ""))
                no_call = {"budget_exhausted", "budget_unavailable", "context_error"}
                llm_status = {
                    "called": 0 if outcome.get("reason") in no_call else 1,
                    "abstain": bool(outcome.get("abstain")),
                    "reason": str(outcome.get("reason") or ""),
                    "proposals": len(proposals),
                }
                confidence_source = "llm"
            elif llm:
                proposal = {}
                llm_fn = _cached_llm_fn({})
                confidence_source = "llm"
            else:
                # Deterministic PM arm: the top screened symbol not already
                # held. A missing/stale screen is a visible fallback, not a
                # silent reversion to the fixed fixture.
                rule_proposal, rule_reason = _rule_proposal(
                    trade_date, market_conn, account,
                    selection_root=selection_root, calendar=cal)
                if rule_proposal:
                    proposal = rule_proposal
                    llm_fn = _cached_llm_fn(proposal)
                else:
                    proposal = fake_llm("propose", {})
                    llm_fn = fake_llm
                    rule_fallback = rule_reason
                confidence_source = "rule"
            if seed_needed:
                _seed_decision(
                    conn, trade_date=trade_date, sync=sync,
                    step_key=decision_key, snapshot_id=snapshot_id,
                    proposal=proposal, confidence_source=confidence_source,
                    account=account, candidate=candidate)

        merged = org_handlers.Wave1Handlers(
            conn, market_conn, llm_fn=llm_fn,
            snapshot_id=snapshot_id or "",
            # Default shadow=True is unchanged; --live is the only way to
            # close it, and only after the confirmation + NORMAL checks above.
            shadow=not live,
            # Shadow keeps the None loader (byte-identical gateway call); live
            # gets a real paper portfolio built against this run's market DB.
            portfolio_loader=(_live_portfolio_loader(market_conn, market_db)
                              if live else None),
            # Intraday quote for the live pretrade gate: today's stock_daily
            # row only lands at post-market, so 14:45 needs the bar feed.
            bars_conn=bar_conn,
            # Per-symbol quote age, evaluated at each execution: a bar for
            # *this* symbol beyond ``SOURCE_MAX_AGE_SECONDS['minute_bars']``
            # is refused even when the market-wide watermark is fresh.
            now_fn=quote_clock_fn,
        ).handlers()
        if wave2:
            # Additive only: Wave 2/3 never replace an earlier handler key.
            merged = {**merged, **wave2_agents.Wave2Handlers(
                conn, market_conn, trade_date=trade_date, account=account,
            ).handlers()}
            merged = {**merged, **wave3_agents.Wave3Handlers(
                conn, market_conn, trade_date=trade_date, account=account,
            ).handlers()}
            # P1: read-only research view (preopen + decision, after the PM).
            merged = {**merged, **quant_researcher.QuantHandlers(
                conn, market_conn, trade_date=trade_date, account=account,
            ).handlers()}
        handlers = _with_turns(conn, trade_date, merged)

        # R8: opt-in research advisory context. Read at most once per run and
        # only when this run can still dispatch; the reader never raises, so a
        # missing/corrupt digest annotates the message instead of failing.
        advisory_payload = None
        if research_advisory and not complete:
            digest, digest_note, digest_source = _read_research_digest(trade_date)
            advisory_payload = {"research_digest": digest,
                                "research_digest_source": digest_source}
            if digest is None:
                advisory_payload["research_digest_note"] = digest_note

        processed: list[dict] = []
        dispatched: list[dict] = []
        # C7b: an exit candidate replaces the sync-derived key with the exit
        # key for **every** step message, so the risk/compliance verdicts and
        # execution all cite the decision the gateway will cross-check. On an
        # abstain (no seeded decision) the stable execution key is still used,
        # so execution reaches the plan gate instead of a spurious veto.
        dispatch_decision_id = (
            decision_key or _decision_key(trade_date, sync, steps))
        result = org_chair.run_sync(
            conn, trade_date, sync,
            _make_dispatch(conn=conn, handlers=handlers, trade_date=trade_date,
                           sync=sync, processed=processed, dispatched=dispatched,
                           decision_id=dispatch_decision_id,
                           research_advisory_payload=advisory_payload),
            steps=steps)

        ok = bool(result.get("ok"))
        # A clean day requires the LLM arm to have been exercised when it was
        # requested: an abstain-only run is a false-green clean day.
        llm_ok = (not measured_llm) or (
            llm_status["called"] >= 1 and llm_status["proposals"] >= 1)
        clean = bool(ok and llm_ok)
        note = calendar_note
        # C7 fix round 1: an exit-seeded decision that never produced an order
        # (pretrade refusal, missing quote, dead-lettered execution) must not
        # certify the day clean. The ExecutionReport carries why. Round 2 also
        # reads the plan: on the upgrade path the cited key is the adopted
        # sync key, but the retried PM's plan still carries ``exit_rule``.
        if decision_key is not None and (
                _is_exit_decision_key(trade_date, decision_key)
                or _sync_exit_plan(conn, trade_date, sync)):
            submitted = conn.execute(
                "SELECT 1 FROM agent_events WHERE event_type='OrderSubmitted'"
                " AND decision_id=? LIMIT 1", (decision_key,)).fetchone()
            if submitted is None:
                exit_note = ("exit_not_executed:"
                             + _execution_report_reason(conn, trade_date, sync))
                note = f"{note};{exit_note}" if note else exit_note
                clean = False
        summary = {
            "ok": ok,
            "clean": clean,
            "sync": sync,
            "date": trade_date,
            "account": account,
            "llm": llm_status,
            "wave2": wave2,
            "control_db": control_db,
            "market_db": market_db,
            "minute_bars_db": minute_bars_db,
            "decision_id": decision_key,
            "snapshot_id": snapshot_id,
            "steps": {
                "total": len(steps),
                "dispatched": dispatched,
                "done": result.get("done", []),
                "failed": result.get("failed"),
                "reason": result.get("reason", ""),
            },
            "messages_processed": len({r["message_id"] for r in processed}),
            "worker_runs": len(processed),
            "artifacts_by_type": _artifacts_by_type(conn, trade_date, sync),
            "risk_state": _risk_state_value(conn, account),
            "dead_letters": _dead_letter_count(conn, trade_date),
            "cost": _cost_state_value(conn, trade_date),
            "orders": _orders(conn, trade_date, sync),
            "turns": agent_turns.summary(conn, trade_date),
            "note": note,
        }
        if rule_fallback:
            # Always visible when the screener could not supply a proposal;
            # the legacy fixture still ran, but nobody can mistake it for a
            # real screen.
            summary["rule_proposal_fallback"] = rule_fallback
        if selection_advisory:
            # Additive and opt-in only: applied runs name the screened
            # symbols; a fallback names its reason. Off leaves no key at all.
            summary.update(selection_state)
        if live:
            # Additive markers only: no event type, no file. They are set
            # before the alert is composed so a --notify alert can carry them.
            summary["live"] = True
            summary["executed"] = True
        # The alert is composed from the finished summary; it can never change
        # ``ok``/``clean`` or raise into the sync. A reason already alerted for
        # this date is skipped; an attempted send is recorded whether or not it
        # was delivered, so a broken channel cannot loop on every sync.
        if notify:
            summary["alert"] = _alert_for(
                summary, already_sent=org_alerts.sent_reasons(conn, trade_date))
            if live:
                summary["alert"]["live"] = True
            if summary["alert"].get("sent"):
                org_alerts.mark_sent(conn, trade_date,
                                     summary["alert"].get("reasons") or [])
        else:
            summary["alert"] = {"sent": False, "reasons": [], "title": "",
                                "error": ""}
        return summary
    finally:
        for opened in (conn, bar_conn, market_conn):
            if opened is not None:
                opened.close()


# ------------------------------------------------------------------ CLI ----

def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run one Wave 1 org sync point in shadow and print a JSON summary.")
    parser.add_argument("--sync", required=True, choices=SYNC_CHOICES)
    parser.add_argument("--date", dest="trade_date", default=None,
                        help="trade date YYYY-MM-DD (default: today)")
    parser.add_argument("--control-db", default=None,
                        help=f"default: {DEFAULT_CONTROL_DB} (production)")
    parser.add_argument("--market-db", default=None,
                        help=f"sim_* tables; default: {DEFAULT_MARKET_DB} (production)")
    parser.add_argument("--minute-bars-db", default=None,
                        help=f"minute_bars table; default: {DEFAULT_MINUTE_BARS_DB} "
                             "(production)")
    parser.add_argument("--account", default=ACCOUNT,
                        help=f"only {ACCOUNT!r} is supported")
    parser.add_argument("--llm", action="store_true",
                        help="use the real LLM PM arm (cost-gated); default is "
                             "the deterministic fake proposal")
    parser.add_argument("--wave2", action=argparse.BooleanOptionalAction,
                        default=True,
                        help="merge the deterministic macro/event/learning "
                             "agents (default: on; --no-wave2 restores Wave 1)")
    parser.add_argument("--research-advisory", dest="research_advisory",
                        action="store_true", default=False,
                        help="add the latest research digest to the "
                             "quant_researcher request payload (default: off; "
                             "read-only advisor context, a missing/corrupt "
                             "digest becomes null + note)")
    parser.add_argument("--selection-advisory", dest="selection_advisory",
                        action="store_true", default=False,
                        help="replace the PM's liquidity candidates with the "
                             "latest screened rows and refuse out-of-set "
                             "proposals (default: off; missing/stale output "
                             "falls back with selection_fallback)")
    parser.add_argument("--notify", action="store_true",
                        help="send one Feishu alert after the sync when the "
                             "summary needs a human (default: off)")
    parser.add_argument("--force", action="store_true",
                        help="run even when the cached calendar says the date "
                             "is not a trading day (default: off)")
    parser.add_argument("--live", action="store_true",
                        help="route execution to the real agent_paper paper broker "
                             "(shadow=False) instead of the ShadowBroker; requires "
                             "--confirm-live <trade_date> or an armed live window "
                             "(default: off)")
    parser.add_argument("--confirm-live", dest="confirm_live", default=None,
                        metavar="YYYY-MM-DD",
                        help="acknowledgement date for --live; must equal this "
                             "run's resolved trade date, else the run is refused. "
                             "Without it, --live needs an armed live window")
    parser.add_argument("--log-dir", default=None,
                        help="sidecar log dir; the live demotion precondition "
                             "reads the previous day's verdict here "
                             "(default: logs/agent_org)")
    parser.add_argument("--now", default=None, metavar="ISO8601",
                        help="pin the clock the sync-window guard reads for "
                             "shadow/diagnostic runs; refused together with "
                             "--live (the live guards use the wall clock). "
                             "A run outside its window is refused, never replayed")
    return parser


def _resolve_dbs(args) -> tuple[str, str, str, list[str]]:
    """Resolve defaults late (module constants stay monkeypatchable) and record
    which flags were left at their production default."""
    control = args.control_db or DEFAULT_CONTROL_DB
    market = args.market_db or DEFAULT_MARKET_DB
    bars = args.minute_bars_db or DEFAULT_MINUTE_BARS_DB
    defaults = [name for name, raw in (
        ("control", args.control_db), ("market", args.market_db),
        ("minute_bars", args.minute_bars_db)) if raw is None]
    return control, market, bars, defaults


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.live and args.now is not None:
        # The live guards (same-day rule, quote age) must read the wall clock.
        # An injectable clock on the CLI would let an operator replay a live
        # run with a stale market as if it were current.
        msg = ("--live refuses --now (now_not_allowed_live): live guards must "
               "read the wall clock; --now is for shadow/diagnostic runs only")
        print(msg, file=sys.stderr)
        print(json.dumps({"ok": False, "error": msg,
                          "note": "now_not_allowed_live"}, ensure_ascii=False))
        return 2
    trade_date = args.trade_date or _date.today().isoformat()
    control_db, market_db, minute_bars_db, defaults = _resolve_dbs(args)

    if args.live:
        # Refuse before opening anything: a live run without authorisation
        # must not even create a control schema, let alone dispatch a step.
        if args.confirm_live is None:
            # No manual acknowledgement: read the operator-armed window
            # (read-only, never created). ``is_armed`` is the authorisation.
            armed, window_reason = _peek_live_window(
                control_db, args.account, trade_date)
            if not armed:
                msg = _live_window_refusal(window_reason, trade_date)
                print(msg, file=sys.stderr)
                print(json.dumps({"ok": False, "error": msg,
                                  "live_window": window_reason},
                                 ensure_ascii=False))
                return 2
        else:
            refusal = _live_refusal(trade_date, args.confirm_live)
            if refusal is not None:
                print(refusal, file=sys.stderr)
                print(json.dumps({"ok": False, "error": refusal},
                                 ensure_ascii=False))
                return 2
    elif args.confirm_live is not None:
        # --confirm-live is only meaningful as the --live acknowledgement; an
        # accidental leftover flag is a warning, never a refused (or changed)
        # shadow run.
        print("WARNING: --confirm-live is ignored without --live.", file=sys.stderr)

    if defaults:
        print(
            "WARNING: using default production DB(s) for "
            + ", ".join(defaults)
            + f" (control={control_db}, market={market_db}, "
              f"minute_bars={minute_bars_db}); pass the matching --*-db flag "
              "to target a sandbox.",
            file=sys.stderr,
        )
    # Never create a missing *default* control DB: that would silently bootstrap
    # production control-plane state. An explicit --control-db may create one.
    if args.control_db is None and not os.path.exists(control_db):
        print(json.dumps({
            "ok": False,
            "error": (f"refusing to create the default control DB {control_db}; "
                      "pass --control-db to create one explicitly"),
        }, ensure_ascii=False))
        return 2

    try:
        summary = run(sync=args.sync, trade_date=trade_date,
                      control_db=control_db, market_db=market_db,
                      minute_bars_db=minute_bars_db, account=args.account,
                      llm=args.llm, wave2=args.wave2, notify=args.notify,
                      force=args.force, live=args.live,
                      confirm_live=args.confirm_live, now=args.now,
                      log_dir=args.log_dir,
                      research_advisory=args.research_advisory,
                      selection_advisory=args.selection_advisory)
    except (SidecarError, sqlite3.Error, ValueError) as exc:
        if args.live or isinstance(exc, (OutsideSyncWindow,
                                         ResumeDecisionConflict)):
            # A live refusal, a dropped catch-up run, and a decision-id
            # conflict (which must never pass as a clean day) are visible to
            # the operator on stderr, not only as a JSON line in a log file.
            print(str(exc), file=sys.stderr)
        if args.notify:
            # Best-effort: the run is already failing, so this must not raise.
            _notify_fatal(args.sync, trade_date, exc)
        payload = {"ok": False, "error": str(exc)}
        if isinstance(exc, (OutsideSyncWindow, ResumeDecisionConflict)):
            payload["note"] = exc.note
        print(json.dumps(payload, ensure_ascii=False))
        return 2
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True, default=str))
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
