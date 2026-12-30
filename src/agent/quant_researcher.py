"""Quant research department: read-only, deterministic research view (P1).

The 15-department org spec (§4) names ``quant_researcher`` as the one role with
no handler. This module fills that gap *without* running a backtest, writing a
factor, touching the network or calling an LLM. It produces one artifact,
``ResearchBrief`` (blackboard key ``research_brief``), from data the rest of the
org already has:

* **universe** -- the account's current paper holdings (``sim_positions`` joined
  to ``sim_portfolios``) plus every stock with a row on ``stock_daily``'s latest
  trading day at/before ``trade_date`` whose ``close > 0``. Metrics are computed
  for **every** such symbol (no sample cap: capping by code excluded most of
  the market and could drop the plan symbol). The reported ``universe`` is
  every symbol with a computable ``ret20``, in deterministic code order.
* **per-symbol metrics** -- from **one** market table (``stock_daily`` when it
  has ``code/date/close``, else ``stock_daily_qfq``; never mixed): ``ret20``
  (close / close-20-sessions-ago - 1), ``vol20`` (sample stdev of the 20 daily
  returns) and ``amount20`` (mean of the last 20 ``amount`` values; ``null``
  when the column is absent). Fewer than 21 closes means all three are
  ``null`` -- a short history is a gap, not a zero. Only rows at/before
  ``trade_date`` are read (no look-ahead).
* **snapshot** -- the top ``SNAPSHOT_LIMIT`` symbols by ``ret20`` descending,
  with ``null`` momentum values sorted last (tie-broken by symbol).
* **factor_library** -- a *read-only* state census from ``factor_registry.DB``,
  opened through ``sqlite3.connect("file:...?mode=ro", uri=True)`` and read
  with a plain ``SELECT``. ``factor_registry.states()`` is **not** called: its
  ``_init_db`` opens the production DB read-write and runs DDL. No
  ``register``/``record`` call is ever made. An unreadable registry yields
  ``null`` counts and ``note="registry_unavailable"`` instead of raising.
* **momentum_rank** -- the PM plan's symbol (read from the ``portfolio_plan``
  blackboard key) ranked by its universe ``ret20`` percentile: 0 is the weakest
  stock, 1 the strongest. A missing plan makes the whole block ``null``; a
  target with no computable ``ret20`` gets ``rank_pct: null`` plus
  ``note="target_not_in_universe"`` (never a silent null).
* **research_digest** -- the opt-in advisory context (``--research-advisory``
  on the sidecar). When the request message carries ``research_digest``, the
  brief gets a **size-bounded** view of it (status, verdict counts, a capped
  protocol table, source and a content hash) plus ``research_digest_note``
  when the digest is missing/unusable. When the key is absent the brief is
  unchanged (default off). This is context for the researcher/challenger, not
  a decision input, and it can never raise.

The challenger reads this brief: a BUY whose ``rank_pct <= 0.2`` (the plan is
buying into the weakest momentum quintile) becomes the deterministic objection
``buy_against_momentum``. Risk recomputes the same check when the Critique is
missing, so a dead-lettered challenger cannot hide it.

No market table (or no rows at all) returns ``{"ok": false,
"note": "no_market_data", ...}`` rather than raising: the department degrades
to a noted gap, never a dead letter.

Artifacts are immutable per ``(message_id, type, ordinal)``. A retry of the same
message returns the already-written brief (and heals the blackboard pointer)
instead of recomputing it from a DB that may have moved, which would trip the
immutability guard.
"""
from __future__ import annotations

import hashlib
import json
import math
import pathlib
import sqlite3
import statistics

from src.agent import artifacts, blackboard
from src.agent.decision_ledger import utc_now
from src.agent.turn_contract import validate_output

SNAPSHOT_LIMIT = 20      # brief's top-N momentum table
MOMENTUM_WINDOW = 20     # sessions for ret20 / vol20 / amount20
DIGEST_PROTOCOL_LIMIT = 20  # advisory view: at most this many protocol rows
_DIGEST_TEXT_LIMIT = 120    # advisory view: truncate every free-text field
_FACTOR_STATES = ("live", "observing", "wired", "dead")


def _finite(value) -> float | None:
    """A finite float, or ``None`` for bools / junk / NaN / inf."""
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    """The table's column names; empty when the table cannot be read."""
    try:
        return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
    except sqlite3.Error:
        return set()


def _read_registry_states(path: str | None = None) -> dict:
    """Read the registry read-only: ``file:<path>?mode=ro``, plain ``SELECT``.

    ``factor_registry.states()`` is deliberately avoided: its ``_init_db``
    opens the production database read-write and runs ``CREATE TABLE IF NOT
    EXISTS``. A read-only URI fails loudly on a missing file/table instead of
    silently creating one. Returns ``{factor: {"state": ...}}``.
    """
    if path is None:
        from src.agent import factor_registry
        path = factor_registry.DB
    uri = pathlib.Path(str(path)).as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        rows = conn.execute(
            "SELECT factor, state FROM factor_registry").fetchall()
    finally:
        conn.close()
    return {str(row[0]): {"state": row[1]} for row in rows}


def _mean(values: list[float]) -> float:
    return sum(values) / len(values)


def _short_text(value) -> str | None:
    """A bounded string field, or ``None`` when the value is not text."""
    if not isinstance(value, str):
        return None
    return value[:_DIGEST_TEXT_LIMIT]


def _digest_view(raw: dict, source: str) -> dict:
    """A size-bounded advisory view of the nightly research digest.

    The whole digest is never copied into the brief: a result row can carry
    audit payloads. Only the status, verdict counts and a capped protocol
    table survive, so the artifact stays small and stable.
    """
    results = raw.get("results")
    results = results if isinstance(results, list) else []
    verdicts: dict[str, int] = {}
    protocols = []
    for item in results:
        if not isinstance(item, dict):
            continue
        verdict = item.get("verdict")
        if isinstance(verdict, str) and verdict:
            verdicts[verdict] = verdicts.get(verdict, 0) + 1
        if len(protocols) < DIGEST_PROTOCOL_LIMIT:
            protocols.append({
                "protocol_id": _short_text(item.get("protocol_id")),
                "family": _short_text(item.get("family")),
                "status": _short_text(item.get("status")),
                "verdict": _short_text(verdict),
            })
    skipped = raw.get("skipped")
    errors = raw.get("errors")
    as_of = raw.get("as_of") or raw.get("date")
    status = raw.get("status")
    return {
        "as_of": as_of if isinstance(as_of, str) else None,
        "source": source,
        "status": status if isinstance(status, str) else None,
        "verdict_counts": dict(sorted(verdicts.items())),
        "protocols": protocols,
        "protocol_count": len(results),
        "skipped": len(skipped) if isinstance(skipped, list) else 0,
        "errors": len(errors) if isinstance(errors, list) else 0,
    }


def _advisory_context(msg) -> dict:
    """Artifact payload keys for the opt-in research advisory; never raises.

    ``{}`` means the request carried no ``research_digest`` key (default off),
    so the brief keeps its pre-advisory payload byte for byte. A present but
    unusable value becomes ``research_digest: null`` plus a note. A usable
    digest is reduced to a bounded view carrying its source, ``as_of`` and a
    SHA-256 of the digest content -- the hash pins the context written for a
    ``message_id`` so a retry cannot silently swap it.
    """
    payload = msg.get("payload")
    if not isinstance(payload, dict):
        try:
            payload = json.loads(msg.get("payload_json") or "{}")
        except (TypeError, ValueError):
            return {}
    if not isinstance(payload, dict) or "research_digest" not in payload:
        return {}
    raw = payload.get("research_digest")
    if not isinstance(raw, dict):
        note = payload.get("research_digest_note")
        return {"research_digest": None,
                "research_digest_note": (note if isinstance(note, str) and note
                                         else "digest_invalid")}
    source = payload.get("research_digest_source")
    source = source if isinstance(source, str) and source else "research_digest"
    try:
        canonical = json.dumps(raw, sort_keys=True, ensure_ascii=False,
                               separators=(",", ":"))
        digest_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        view = _digest_view(raw, source)
    except Exception:  # noqa: BLE001 - advisory context is optional
        return {"research_digest": None,
                "research_digest_note": "digest_invalid"}
    view["hash"] = digest_hash
    return {"research_digest": view}


class QuantHandlers:
    """Deterministic research handlers; only ``quant_researcher`` for now."""

    def __init__(self, conn: sqlite3.Connection, market_conn: sqlite3.Connection,
                 *, trade_date: str, account: str = "agent_paper", states_fn=None,
                 registry_path: str | None = None):
        self.conn = conn
        self.market_conn = market_conn
        self.trade_date = trade_date
        self.account = account
        # Injectable so tests never read the production registry. ``states_fn``
        # fully replaces the reader; ``registry_path`` only redirects the
        # default read-only URI (used by the read-only/mtime tests).
        self._states_fn = states_fn
        self._registry_path = registry_path

    # ------------------------------------------------------------- plumbing --

    def _emit(self, msg, agent_id: str, artifact_type: str, payload: dict,
              key: str = ""):
        as_of = msg.get("as_of") or utc_now()
        out = validate_output({
            "agent_id": agent_id, "trade_date": msg["trade_date"],
            "turn_id": msg["message_id"],
            "artifacts": [{
                "type": artifact_type, "payload": payload,
                "evidence_refs": [], "as_of": as_of,
                "source_event_ids": [msg["message_id"]],
            }],
            "messages": [], "abstain": False, "reason": "",
        })
        aid = artifacts.append_artifact(
            self.conn, msg["message_id"], agent_id, out.artifacts[0])
        if key:
            blackboard.put(self.conn, msg["trade_date"], key, aid)
        return aid

    def _existing_brief_id(self, message_id: str) -> str | None:
        """The ``ResearchBrief`` already written for this turn, if any."""
        try:
            row = self.conn.execute(
                "SELECT artifact_id FROM agent_artifacts"
                " WHERE effect_id=? AND type='ResearchBrief' AND ordinal=0",
                (message_id,)).fetchone()
        except sqlite3.OperationalError:
            return None
        return str(row[0]) if row else None

    def _artifact_payload(self, trade_date: str, key: str, expected_type: str):
        """Read a typed artifact from the blackboard; ``None`` if unusable."""
        artifact_id = blackboard.get(self.conn, trade_date, key)
        if not artifact_id:
            return None
        try:
            row = self.conn.execute(
                "SELECT type, payload_json FROM agent_artifacts WHERE artifact_id=?",
                (artifact_id,)).fetchone()
        except sqlite3.OperationalError:
            return None
        if row is None or row["type"] != expected_type:
            return None
        try:
            payload = json.loads(row["payload_json"])
        except (TypeError, ValueError):
            return None
        return payload if isinstance(payload, dict) else None

    # ----------------------------------------------------------- market view --

    def _market_tables(self) -> list[tuple[str, set[str]]]:
        """Candidate tables in preference order (schema-checked, not mixed).

        ``stock_daily`` is preferred over ``stock_daily_qfq``; both are only
        candidates when they carry ``code/date/close``. Exactly one is used for
        the whole brief -- a raw close next to a qfq close would fabricate
        returns.
        """
        if self.market_conn is None:
            return []
        candidates = []
        for table in ("stock_daily", "stock_daily_qfq"):
            columns = _columns(self.market_conn, table)
            if {"code", "date", "close"} <= columns:
                candidates.append((table, columns))
        return candidates

    def _latest_day(self, table: str) -> str | None:
        try:
            row = self.market_conn.execute(
                f"SELECT MAX(date) FROM {table} WHERE date <= ?",
                (self.trade_date,)).fetchone()
        except sqlite3.Error:
            return None
        return str(row[0]) if row is not None and row[0] is not None else None

    def _held_symbols(self) -> list[str]:
        """Current positive paper holdings for ``self.account`` (empty on gap)."""
        if self.market_conn is None:
            return []
        if not {"id", "name"} <= _columns(self.market_conn, "sim_portfolios"):
            return []
        if not {"portfolio_id", "symbol", "total_qty"} <= _columns(
                self.market_conn, "sim_positions"):
            return []
        try:
            rows = self.market_conn.execute(
                "SELECT DISTINCT p.symbol FROM sim_positions p"
                " JOIN sim_portfolios f ON f.id = p.portfolio_id"
                " WHERE f.name=? AND p.total_qty > 0", (self.account,)
            ).fetchall()
        except sqlite3.Error:
            return []
        return [str(row[0]) for row in rows if isinstance(row[0], str) and row[0]]

    def _market_symbols(self, table: str, latest_day: str) -> list[str]:
        try:
            rows = self.market_conn.execute(
                f"SELECT DISTINCT code FROM {table}"
                " WHERE date=? AND close > 0", (latest_day,)).fetchall()
        except sqlite3.Error:
            return []
        return [str(row[0]) for row in rows if isinstance(row[0], str) and row[0]]

    def _metrics(self, table: str, columns: set[str], symbol: str) -> dict:
        """One symbol's ``{symbol, close, ret20, vol20, amount20}`` block."""
        has_amount = "amount" in columns
        select = "date, close" + (", amount" if has_amount else "")
        try:
            rows = self.market_conn.execute(
                f"SELECT {select} FROM {table}"
                " WHERE code=? AND date<=? AND close IS NOT NULL"
                " ORDER BY date DESC LIMIT ?",
                (symbol, self.trade_date, MOMENTUM_WINDOW + 1)).fetchall()
        except sqlite3.Error:
            rows = []
        rows = list(reversed(rows))
        closes = [_finite(row[1]) for row in rows]
        closes = [value for value in closes if value is not None]

        block = {"symbol": symbol,
                 "close": closes[-1] if closes else None,
                 "ret20": None, "vol20": None, "amount20": None}
        if len(closes) < MOMENTUM_WINDOW + 1:
            return block

        window = closes[-(MOMENTUM_WINDOW + 1):]
        lag = window[0]
        if lag and lag > 0:
            block["ret20"] = window[-1] / lag - 1
        returns = [window[i] / window[i - 1] - 1
                   for i in range(1, len(window)) if window[i - 1]]
        if len(returns) == MOMENTUM_WINDOW:
            block["vol20"] = statistics.stdev(returns)

        if has_amount:
            amounts = [_finite(row[2]) for row in rows[-MOMENTUM_WINDOW:]]
            if len(amounts) == MOMENTUM_WINDOW and all(
                    value is not None for value in amounts):
                block["amount20"] = _mean(amounts)
        return block

    def _plan_symbol(self) -> str | None:
        """The PM plan's symbol, or ``None`` when there is no usable plan."""
        plan = self._artifact_payload(self.trade_date, "portfolio_plan",
                                      "DecisionProposal")
        if not isinstance(plan, dict) or plan.get("abstain"):
            return None
        symbol = plan.get("symbol")
        if not isinstance(symbol, str) or not symbol.strip():
            return None
        return symbol.strip()

    # ------------------------------------------------------------- factors --

    def _factor_library(self) -> dict:
        """Count the registry's states; never raise and never write."""
        try:
            states = (self._states_fn() if self._states_fn is not None
                      else _read_registry_states(self._registry_path))
        except Exception:                                   # noqa: BLE001
            return {"live": None, "observing": None, "wired": None, "dead": None,
                    "note": "registry_unavailable"}
        if not isinstance(states, dict):
            return {"live": None, "observing": None, "wired": None, "dead": None,
                    "note": "registry_unavailable"}
        counts = {state: 0 for state in _FACTOR_STATES}
        for entry in states.values():
            state = entry.get("state") if isinstance(entry, dict) else None
            if state in counts:
                counts[state] += 1
        counts["note"] = "ok"
        return counts

    # ------------------------------------------------------------- handler --

    def quant_researcher(self, msg):
        """Emit the deterministic ``ResearchBrief`` for this turn."""
        existing = self._existing_brief_id(msg["message_id"])
        if existing:
            blackboard.put(self.conn, msg["trade_date"], "research_brief", existing)
            return existing

        # R8: advisory context from the request payload. Empty when the
        # advisory is off, so the brief payload is then byte-identical.
        context = _advisory_context(msg)

        market = None
        latest_day = None
        for table, columns in self._market_tables():
            day = self._latest_day(table)
            if day is not None:
                market, latest_day = (table, columns), day
                break
        if market is None:
            # No readable market table, or no row at/before the trade date.
            return self._emit(msg, "quant_researcher", "ResearchBrief", {
                "ok": False, "note": "no_market_data", "universe": 0,
                "snapshot": [], "factor_library": self._factor_library(),
                "momentum_rank": None,
                **context,
            }, "research_brief")

        table, columns = market
        # No sample cap: every held or listed symbol is measured. The delivered
        # universe is then every symbol with a computable ret20 -- a cap by
        # code (e.g. the first 300) would exclude most of the market and the
        # plan symbol itself.
        symbols = sorted(set(self._held_symbols())
                         | set(self._market_symbols(table, latest_day)))
        rows = [self._metrics(table, columns, symbol) for symbol in symbols]
        universe = sum(1 for row in rows if row["ret20"] is not None)

        ranked = sorted(
            rows, key=lambda row: (row["ret20"] is None,
                                   -(row["ret20"] or 0.0), row["symbol"]))
        snapshot = [dict(row) for row in ranked[:SNAPSHOT_LIMIT]]

        return self._emit(msg, "quant_researcher", "ResearchBrief", {
            "ok": True,
            "note": "ok" if universe else "no_data",
            "universe": universe,
            "snapshot": snapshot,
            "factor_library": self._factor_library(),
            "momentum_rank": self._momentum_rank(rows),
            **context,
        }, "research_brief")

    def _momentum_rank(self, rows: list[dict]) -> dict | None:
        """``{symbol, rank_pct, ret20, note}`` for the plan symbol, or ``None``.

        ``rank_pct`` is ``(# universe ret20 strictly below it) / (n - 1)`` over
        the non-null universe values: the weakest stock reads 0, the strongest
        1. A single-value universe has no spread to rank against, so it reads 1.
        A target with no computable ``ret20`` is called out explicitly with
        ``note="target_not_in_universe"`` rather than a silent null.
        """
        symbol = self._plan_symbol()
        if symbol is None:
            return None
        ret20 = next((row["ret20"] for row in rows if row["symbol"] == symbol),
                     None)
        if ret20 is None:
            return {"symbol": symbol, "rank_pct": None, "ret20": None,
                    "note": "target_not_in_universe"}
        values = [row["ret20"] for row in rows if row["ret20"] is not None]
        if len(values) > 1:
            rank_pct = sum(1 for value in values if value < ret20) / (
                len(values) - 1)
        else:
            rank_pct = 1.0
        return {"symbol": symbol, "rank_pct": rank_pct, "ret20": ret20,
                "note": "ok"}

    def handlers(self):
        return {"quant_researcher": self.quant_researcher}
