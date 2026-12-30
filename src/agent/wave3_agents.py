"""Wave 3 agents: deterministic stress test, self-audit and candidate strategy.

All three are **read-only, deterministic and non-activating** -- no LLM, no
network, no order and no parameter/config write. Each writes exactly one
immutable artifact and publishes it on the blackboard:

* ``scenario_stress`` (preopen, key ``stress_report`` / ``StressReport``)
  values the paper account through ``sizer.account_metrics`` -- the single NAV
  implementation (O4-A) -- and re-prices only the **equity market value** under
  the fixed shocks ``[-3%, -5%, -10%]``; cash does not move.
  ``loss_pct = (nav_before - nav_after) / nav_before``. A holding that cannot
  be valued (``unvalued > 0``) is disclosed and ``ok`` goes false.
  ``sizer.account_metrics`` returning ``None`` is split by cause: an
  unreadable ``sim_portfolios`` schema is ``note="unknown_schema"``; a
  readable schema with no computable NAV (no account row, or an unvaluable
  holding) is ``note="unknown_nav"``. In that branch
  ``positions_valued``/``unvalued`` are ``null`` (there is no position list to
  count). A non-positive NAV (``loss_pct`` would divide by zero) is also
  ``note="unknown_nav"``, with the scenario list empty -- all reported, never
  raised.
* ``meta_auditor`` (night, key ``meta_audit`` / ``MetaAuditReport``) audits the
  org's own runtime tables for the trade date: ``org_agenda`` status counts,
  dead-lettered ``agent_messages``, the account risk state and the cost
  governor state. It also reconciles execution: the number of
  ``ExecutionReport`` payloads with ``success: true`` (joined to the day's
  messages) must equal the number of ``OrderFilled`` events for the account;
  both sides are scoped to the audited account (a report with no ``account``
  field defaults to the org account), so another account's rows can neither
  mask nor fabricate a mismatch. A mismatch is an ``orders_unreconciled``
  finding (high). Both counts are 0
  in shadow, so the finding cannot fire there by construction. Each
  non-normal reading becomes a finding; a missing table
  makes that count 0 **and** adds an ``unavailable:<table>`` finding, so
  "cannot read" never looks like "all clear" (and an unreadable execution
  side skips the comparison instead of inventing a mismatch). It is the first
  of the night's two Wave 3 steps (a failing evolver still leaves an audit)
  and never counts
  its own sync's rows at/after its own ``step_no``, so an otherwise clean
  night reports ``ok=true`` instead of flagging the steps that simply have not
  run yet. A retried turn returns the first report (and heals the blackboard
  pointer) instead of re-snapshotting the moved DB, which would trip the
  artifact immutability guard.
* ``strategy_evolver`` (night, key ``strategy_candidate`` /
  ``StrategyCandidate``) reads the learning officer's calibration
  (``LearningReport.payload["predictions"]``, O4-B) and proposes **candidate**
  changes only. ``active`` is always ``false``; nothing here writes a lesson,
  a parameter or a config. With no readable digest the payload says
  ``note="no_calibration"``.

Severity choices not fixed by the O4-C contract: a risk-state finding is
``high`` (a degraded account blocks new exposure) and a cost finding is
``medium`` (budget pressure is reported, not acted on); the contract names the
other three explicitly.

The payloads are snapshots of the DB at turn time. Artifacts are immutable per
``(message_id, type, ordinal)``, so a re-run of the same message must recompute
the same numbers -- true here because every input is derived from the DB state
of that turn and the chair skips a step already recorded ``done``.
"""
from __future__ import annotations

import json
import math
import sqlite3

from src.agent import artifacts, blackboard, cost_governor, risk_state, sizer
from src.agent.decision_ledger import utc_now
from src.agent.turn_contract import validate_output

# Fixed stress shocks applied to the equity market value, cash unchanged.
STRESS_SHOCKS = (-0.03, -0.05, -0.10)

# Calibration rules (O4-C contract). A bucket needs at least MIN_SAMPLES
# observations before it may propose anything; the same floor gates the
# Brier rule, which reads the whole scored population.
MIN_SAMPLES = 20
OVERCONFIDENT_MARGIN = 0.10   # hit_rate < lo - margin  => cap confidence
UNDERCONFIDENT_MARGIN = 0.10  # hit_rate > hi + margin  => raise the floor
HIGH_BRIER = 0.25             # brier above this (n_scored >= 20) => shrink
BRIER_SHRINK_FROM = 1.0
BRIER_SHRINK_TO = 0.8

MAX_FAILED_LIST = 10          # failed ``sync:agent`` entries carried in detail


def _finite(value) -> float | None:
    """A finite float, or ``None`` for bools / junk / NaN / inf."""
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _shock_name(shock: float) -> str:
    """``-0.03`` -> ``equity_-3pct`` (the contract's scenario naming)."""
    return f"equity_{int(round(shock * 100))}pct"


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    """The table's column names; empty when the table cannot be read."""
    try:
        return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
    except sqlite3.Error:
        return set()


def _account_schema_readable(market_conn) -> bool:
    """True when ``sim_portfolios`` has exactly the columns NAV reads.

    Mirrors ``sizer._portfolio`` (``{id, name, cash}``): a missing ``cash``
    makes NAV unreadable for a *schema* reason, so it is ``unknown_schema`` and
    not ``unknown_nav``.
    """
    if market_conn is None:
        return False
    return {"id", "name", "cash"} <= _columns(market_conn, "sim_portfolios")


def _table_missing(conn: sqlite3.Connection, table: str) -> bool:
    try:
        row = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (table,)).fetchone()
    except sqlite3.Error:
        return True
    return row is None


def _audit_report_id(conn: sqlite3.Connection, message_id: str) -> str | None:
    """The ``MetaAuditReport`` artifact already written for this turn, if any.

    The payload is a DB snapshot. A retry after the agenda moved would hash
    differently and hit the immutability guard, so -- like ``LearningReport``
    -- the report is emitted once per message; the retry returns the existing
    artifact and only heals the blackboard pointer.
    """
    try:
        row = conn.execute(
            "SELECT artifact_id FROM agent_artifacts"
            " WHERE effect_id=? AND type='MetaAuditReport' AND ordinal=0",
            (message_id,)).fetchone()
    except sqlite3.OperationalError:
        return None
    return str(row[0]) if row else None


def _finding(code: str, severity: str, detail: str) -> dict:
    # Key order is the contract's (code, severity, detail); dicts are stored
    # with sort_keys=True, so this is documentation rather than wire order.
    return {"code": code, "severity": severity, "detail": detail}


class Wave3Handlers:
    """Deterministic Wave 3 handlers: stress, self-audit, candidate strategy."""

    def __init__(self, conn: sqlite3.Connection, market_conn: sqlite3.Connection,
                 *, trade_date: str, account: str = "agent_paper"):
        self.conn = conn
        self.market_conn = market_conn
        self.trade_date = trade_date
        self.account = account

    def _emit(self, msg, agent_id: str, artifact_type: str, payload: dict, key: str = ""):
        as_of = msg.get("as_of") or utc_now()
        out = validate_output({
            "agent_id": agent_id, "trade_date": msg["trade_date"],
            "turn_id": msg["message_id"],
            "artifacts": [{
                "type": artifact_type, "payload": payload,
                "evidence_refs": [],
                "as_of": as_of, "source_event_ids": [msg["message_id"]],
            }],
            "messages": [], "abstain": False, "reason": "",
        })
        aid = artifacts.append_artifact(
            self.conn, msg["message_id"], agent_id, out.artifacts[0])
        if key:
            blackboard.put(self.conn, msg["trade_date"], key, aid)
        return aid

    # ------------------------------------------------------ scenario stress --

    def scenario_stress(self, msg):
        """Re-price the equity book under fixed shocks; cash stays put.

        ``sizer.account_metrics`` is the one NAV formula (O4-A): cash + valued
        holdings. The shock moves only the holdings' market value, so a
        -10% equity shock on 100k cash + 50k equity loses 5k of 150k.
        """
        metrics = sizer.account_metrics(self.conn, self.market_conn, self.account)
        if metrics is None:
            # ``account_metrics`` returns None for two very different reasons:
            # an unreadable schema, or a readable account whose NAV cannot be
            # computed (no row, or a holding with no price). Only the first is
            # ``unknown_schema``; everything else is ``unknown_nav``. Without
            # positions there is nothing to value, so both fields are null.
            note = ("unknown_nav" if _account_schema_readable(self.market_conn)
                    else "unknown_schema")
            return self._emit(msg, "scenario_stress", "StressReport",
                              {"ok": False, "note": note, "scenarios": [],
                               "positions_valued": None, "unvalued": None},
                              "stress_report")

        positions = metrics.get("positions") or []
        unvalued = int(metrics.get("unvalued") or 0)
        positions_valued = sum(
            1 for position in positions if position.get("market_value") is not None)
        nav_before = _finite(metrics.get("nav"))
        if nav_before is None or nav_before <= 0:
            # loss_pct divides by NAV; without a positive NAV there is no
            # meaningful percentage and no scenario to report.
            return self._emit(msg, "scenario_stress", "StressReport",
                              {"ok": False, "note": "unknown_nav", "scenarios": []},
                              "stress_report")

        equity = sum(
            _finite(position.get("market_value")) or 0.0 for position in positions)

        scenarios: list[dict] = []
        for shock in STRESS_SHOCKS:
            nav_after = nav_before + equity * shock
            scenarios.append({
                "name": _shock_name(shock),
                "shock": shock,
                "nav_before": nav_before,
                "nav_after": nav_after,
                "loss_pct": (nav_before - nav_after) / nav_before,
            })

        # Deterministic tie-break: on equal loss (e.g. zero equity) the larger
        # shock wins, so ``worst`` is stable across runs.
        worst = scenarios[0]
        for scenario in scenarios[1:]:
            if scenario["loss_pct"] >= worst["loss_pct"]:
                worst = scenario

        note = f"unvalued_positions:{unvalued}" if unvalued else ""
        return self._emit(msg, "scenario_stress", "StressReport", {
            "ok": not unvalued,
            "positions_valued": positions_valued,
            "unvalued": unvalued,
            "scenarios": scenarios,
            "worst": {"name": worst["name"], "loss_pct": worst["loss_pct"]},
            "note": note,
        }, "stress_report")

    # ------------------------------------------------------- meta audit ------

    def meta_auditor(self, msg):
        """Audit the day's org runtime; every reading is fail-visible.

        Retry-safe: an existing ``MetaAuditReport`` for this message is
        returned, never recomputed. Its own sync's rows at or after its own
        ``step_no`` are ignored for the pending/failed counts -- its own row
        and the evolver that follows are work the night has not reached yet,
        not findings, so an all-clear night reports ``ok=true``.
        """
        existing = _audit_report_id(self.conn, msg["message_id"])
        if existing:
            blackboard.put(self.conn, msg["trade_date"], "meta_audit", existing)
            return existing

        trade_date = msg["trade_date"]
        findings: list[dict] = []
        own_steps: dict[str, int] = {}
        try:
            for row in self.conn.execute(
                    "SELECT sync, step_no FROM org_agenda"
                    " WHERE trade_date=? AND agent='meta_auditor'", (trade_date,)):
                own_steps[str(row[0])] = int(row[1])
        except sqlite3.OperationalError:
            own_steps = {}

        done = failed = pending = 0
        failures: list[str] = []
        try:
            rows = self.conn.execute(
                "SELECT sync, step_no, agent, status FROM org_agenda"
                " WHERE trade_date=? ORDER BY sync, step_no", (trade_date,)
            ).fetchall()
        except sqlite3.OperationalError:
            findings.append(_finding("unavailable:org_agenda", "medium",
                                     "org_agenda"))
        else:
            for row in rows:
                sync, step_no, agent, status = (
                    str(row[0]), int(row[1]), str(row[2]), str(row[3]))
                own_step = own_steps.get(sync)
                # A mid-run audit's own not-yet-run steps are not findings.
                trailing = own_step is not None and step_no >= own_step
                if status == "done":
                    done += 1
                elif status == "failed":
                    if trailing:
                        continue
                    failed += 1
                    failures.append(f"{sync}:{agent}")
                elif status == "pending":
                    if trailing:
                        continue
                    pending += 1
            if failed:
                findings.append(_finding(
                    "agenda_failed", "high", ",".join(failures[:MAX_FAILED_LIST])))
            if pending:
                findings.append(_finding("agenda_pending", "medium",
                                         f"pending={pending}"))

        messages_readable = True
        try:
            row = self.conn.execute(
                "SELECT COUNT(*) FROM agent_messages m"
                " JOIN agent_message_state s ON s.message_id=m.message_id"
                " WHERE m.trade_date=? AND s.status='failed'", (trade_date,)
            ).fetchone()
        except sqlite3.OperationalError:
            dead_letters = 0
            messages_readable = False
            missing = next((table for table in ("agent_messages",
                                                "agent_message_state")
                            if _table_missing(self.conn, table)), "agent_messages")
            findings.append(_finding(f"unavailable:{missing}", "medium", missing))
        else:
            dead_letters = int(row[0] or 0) if row else 0
            if dead_letters:
                findings.append(_finding("dead_letters", "high",
                                         f"failed_messages={dead_letters}"))

        # Execution reconciliation: a success ``ExecutionReport`` claims an
        # order executed, so the ledger must carry the matching ``OrderFilled``
        # for this trade date. The org's reports are minted on the org's own
        # messages (``effect_id == message_id``). **Both** sides are scoped to
        # the audited account: a report that names another account (or one
        # whose payload predates the ``account`` field, which defaults to the
        # org account) cannot be paired with this account's fills, so auditing
        # one account can neither mask nor fabricate a mismatch. Both sides are
        # 0 in shadow (the ShadowBroker never fills), so this finding is
        # structurally impossible there.
        success_reports = 0
        if messages_readable:
            try:
                row = self.conn.execute(
                    "SELECT COUNT(*) FROM agent_artifacts a"
                    " JOIN agent_messages m ON m.message_id=a.effect_id"
                    " WHERE m.trade_date=? AND a.type='ExecutionReport'"
                    " AND json_extract(a.payload_json,'$.success')=1"
                    " AND COALESCE(json_extract(a.payload_json,'$.account'), ?)=?",
                    (trade_date, self.account, self.account)).fetchone()
            except sqlite3.OperationalError:
                messages_readable = False
                findings.append(_finding("unavailable:agent_artifacts", "medium",
                                         "agent_artifacts"))
            else:
                success_reports = int(row[0] or 0) if row else 0

        events_readable = True
        try:
            row = self.conn.execute(
                "SELECT COUNT(*) FROM agent_events WHERE event_type='OrderFilled'"
                " AND ts LIKE ? AND json_extract(payload_json,'$.account')=?",
                (f"{trade_date}%", self.account)).fetchone()
        except sqlite3.OperationalError:
            order_fills = 0
            events_readable = False
            findings.append(_finding("unavailable:agent_events", "medium",
                                     "agent_events"))
        else:
            order_fills = int(row[0] or 0) if row else 0

        # Only compare when both sides are readable: an unreadable side is
        # already an ``unavailable`` finding, and comparing 0 against a real
        # count would report a fake mismatch.
        if (messages_readable and events_readable
                and success_reports != order_fills):
            findings.append(_finding(
                "orders_unreconciled", "high",
                f"success_reports={success_reports};fills={order_fills}"))

        try:
            state = risk_state.get_state(self.conn, self.account)
        except sqlite3.OperationalError:
            risk_value = "unavailable"
            findings.append(_finding("unavailable:agent_risk_state", "medium",
                                     "agent_risk_state"))
        else:
            risk_value = state.value.lower()
            if state != risk_state.RiskState.NORMAL:
                findings.append(_finding(f"risk_state:{risk_value}", "high",
                                         f"risk_state={risk_value}"))

        try:
            cost = cost_governor.state(self.conn, trade_date)
        except sqlite3.OperationalError:
            cost_value = "unavailable"
            findings.append(_finding("unavailable:agent_budget_reservations",
                                     "medium", "agent_budget_reservations"))
        else:
            cost_value = str(cost)
            if cost_value != "normal":
                findings.append(_finding(f"cost:{cost_value}", "medium",
                                         f"cost={cost_value}"))

        return self._emit(msg, "meta_auditor", "MetaAuditReport", {
            "ok": not findings,
            "findings": findings,
            "counts": {
                "agenda_done": done,
                "agenda_failed": failed,
                "agenda_pending": pending,
                "dead_letters": dead_letters,
                "execution_reports_ok": success_reports,
                "order_fills": order_fills,
                "risk_state": risk_value,
                "cost": cost_value,
            },
        }, "meta_audit")

    # --------------------------------------------------- strategy evolver ----

    def _calibration(self, trade_date: str) -> dict | None:
        """The learning officer's ``predictions`` block, or ``None``."""
        artifact_id = blackboard.get(self.conn, trade_date, "learning_digest")
        if not artifact_id:
            return None
        try:
            row = self.conn.execute(
                "SELECT type, payload_json FROM agent_artifacts WHERE artifact_id=?",
                (artifact_id,)).fetchone()
        except sqlite3.OperationalError:
            return None
        if row is None or row[0] != "LearningReport":
            return None
        try:
            payload = json.loads(row[1])
        except (TypeError, ValueError):
            return None
        if not isinstance(payload, dict):
            return None
        predictions = payload.get("predictions")
        return predictions if isinstance(predictions, dict) else None

    def strategy_evolver(self, msg):
        """Propose candidate calibration changes; never activate or write one."""
        predictions = self._calibration(msg["trade_date"])
        if predictions is None:
            return self._emit(msg, "strategy_evolver", "StrategyCandidate",
                              {"active": False, "changes": [],
                               "note": "no_calibration", "evidence": {}},
                              "strategy_candidate")

        changes: list[dict] = []
        buckets = predictions.get("buckets")
        for bucket in buckets if isinstance(buckets, list) else []:
            if not isinstance(bucket, dict):
                continue
            lo = _finite(bucket.get("lo"))
            hi = _finite(bucket.get("hi"))
            n = _finite(bucket.get("n"))
            hit_rate = _finite(bucket.get("hit_rate"))
            if lo is None or hi is None or n is None or hit_rate is None:
                continue
            if n < MIN_SAMPLES:
                # Below the sample floor a bucket is noise, not evidence.
                continue
            if hit_rate < lo - OVERCONFIDENT_MARGIN:
                changes.append({
                    "param": "confidence_cap", "from": hi, "to": lo,
                    "code": "overconfident_bucket", "n": int(n),
                    "hit_rate": hit_rate,
                })
            elif hit_rate > hi + UNDERCONFIDENT_MARGIN:
                changes.append({
                    "param": "confidence_floor", "from": lo, "to": hi,
                    "code": "underconfident_bucket", "n": int(n),
                    "hit_rate": hit_rate,
                })

        scored = _finite(predictions.get("scored"))
        brier = _finite(predictions.get("brier"))
        if (scored is not None and scored >= MIN_SAMPLES
                and brier is not None and brier > HIGH_BRIER):
            changes.append({
                "param": "confidence_shrink",
                "from": BRIER_SHRINK_FROM, "to": BRIER_SHRINK_TO,
                "code": "high_brier", "brier": brier,
            })

        return self._emit(msg, "strategy_evolver", "StrategyCandidate", {
            "active": False,
            "changes": changes,
            "evidence": {
                "n_scored": predictions.get("scored"),
                "brier": predictions.get("brier"),
                "buckets": predictions.get("buckets"),
            },
            "note": "" if changes else "no_change",
        }, "strategy_candidate")

    def handlers(self):
        return {
            "scenario_stress": self.scenario_stress,
            "meta_auditor": self.meta_auditor,
            "strategy_evolver": self.strategy_evolver,
        }
