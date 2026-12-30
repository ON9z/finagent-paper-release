"""Wave 1 handlers: deterministic services + injected LLM for PM/challenger.

Each handler consumes one chair message and returns the id of the single
artifact it wrote. Six roles are deterministic; only ``portfolio_manager`` and
``challenger`` call the injected ``llm_fn``, so tests (and shadow runs) never
need a network. LLM output is a *proposal*; it never becomes an order here.

Delivery order matters: ``handlers()`` lists the roles in agenda order, and
``execution_trader`` reads the PM's plan from the blackboard, so it must be
invoked after ``portfolio_manager`` (as ``org_roles.SYNC_STEPS`` guarantees).
``risk_officer`` and ``compliance_officer`` publish their verdicts to the
blackboard (``risk_verdict`` / ``compliance_verdict``); execution reads **both**
before the plan and requires ``verdict == "approve"`` from each (spec I21, §4.4).
A missing, dangling, malformed or non-approving verdict fails closed with the
matching reason and no order is submitted.
If the plan is missing, dangling, or **incomplete**, execution also fails
closed: it writes a failed ``ExecutionReport`` and places no order. An
incomplete plan is never merged over default symbol/side/quantity values.

P1 adds a fourth deterministic check, ``momentum``: the challenger reads the
quant researcher's ``ResearchBrief`` and objects (``buy_against_momentum``) when
a BUY targets the weakest momentum quintile (``rank_pct <= 0.2``). The check
runs after macro/event/risk_state in the same helper the risk officer uses, so
risk inherits it automatically when the Critique is missing.

O4-A makes the veto real instead of decorative. ``challenger`` adds
deterministic ``checks`` (macro regime, event sentiment, risk state) and a
``deterministic_objections`` list on top of the LLM payload; an LLM's free-text
``objection`` is preserved but never becomes a veto. ``risk_officer`` denies a
BUY on a non-NORMAL risk state, a deterministic challenge, failed data health,
target weight >= ``MAX_SYMBOL_WEIGHT`` or yesterday's return <=
``-DAILY_LOSS_LIMIT``; ``compliance_officer`` denies a missing/malformed plan,
a non-paper account, a malformed symbol, or a SELL with no T+1-available
shares. An unusable data source is recorded as ``skipped:<why>`` (never a
deny), so a thin fixture loses checks but not the ability to approve; the one
exception is an unreadable risk state, which denies a BUY
(``risk_state:unreadable``) because the account's exposure risk is unknown. A
missing or stale-shaped Critique does not switch the challenge off: the risk
officer recomputes the same deterministic objections itself.

Every executable plan goes through ``sizer``: a plan's own ``quantity`` is a
*ceiling*, not an exemption, so the spec §2.1 caps (10% NAV per symbol, 20%
cash floor, ≤3 new positions/day, lots) bind explicit sizes too. The real LLM
proposal carries symbol/side/confidence only; there the caps fill the size.
The price is the plan's ``price``/``limit_price`` or the latest PIT close from
``stock_daily`` / ``minute_bars``; a BUY without a price fails closed. A zero
size (no price, no position, cap reached, unknown schema, ...) fails closed
with ``zero_size:<reason>`` and no order is submitted. A present-but-invalid
quantity is still an incomplete plan (a typo'd size must not fall back to a
sizer-invented quantity).

P2 adds the exchange-rule gate the broker's direct path lacks. Once the price
is resolved (``sizer.resolve_price``) and before sizing, ``pretrade.check``
validates ST, halt/suspension, quote staleness, the price band and limit locks;
a failure writes ``ExecutionReport {success:false, reason:"pretrade:<code>"}``
and never calls ``gateway_adapter.submit_signal``.

P3 makes ``data_steward`` report real health instead of a constant
``{"ok": True}``: ``stock_daily`` must carry a full cross-section on its latest
day that is at least the previous trading day's, and ``stocks`` must be the
full universe. The risk officer's read (``ok is False`` -> deny, otherwise
skip) is unchanged, so only the *truth* behind the gate changed.

The effect id for an artifact is the incoming ``message_id``: retries reuse it,
so a different payload under the same key raises (see ``artifacts``) and the
worker dead-letters the message instead of duplicating the effect.

C7 makes the agent actually sell. ``portfolio_manager`` scans the account's
``sim_positions`` *before* calling the LLM and, when a deterministic exit rule
fires, proposes a full-available SELL instead of an LLM proposal. Only T+1
sellable rows (``total_qty > 0`` and ``available_qty > 0``) are candidates and
a row with a missing/non-positive ``avg_cost`` or price is skipped (we cannot
measure its return). The PnL price is the latest ``stock_daily`` close on/before
the trade date; the stored ``sim_positions.current_price`` is only a fallback,
and the exit reason records which one was used (``price=stock_daily@...`` or
``price=position@...``). The scan is the public ``exit_candidate`` helper so the
sidecar can seed the same exit decision (C7b). Rules, in priority order: stop-loss
(``ret <= -5%``), trailing stop (``current_price/peak_price - 1 <= -8%``),
take-profit (``ret >= +15%``), time stop (``holding_days >= 10``). The
tie-break is the most negative return, then the symbol. The exit decision uses
a stable ``"{trade_date}:exit:{symbol}"`` key, so a retry proposes it once.
The emitted plan is an ordinary ``DecisionProposal`` payload
(``symbol``/``side=SELL``/``quantity``/``confidence``) plus ``exit_rule`` and
``reason``; challenger, risk, compliance and execution read it unchanged.
"""
from __future__ import annotations

import json
from pathlib import Path
import math
import sqlite3
from datetime import date, datetime, timedelta

from src.agent import (artifacts, blackboard, gateway_adapter,
                       position_maintenance, pretrade, proposal_builder,
                       risk_state, sizer)
from src.agent.decision_ledger import utc_now
from src.agent.turn_contract import validate_output
from src.portfolio.risk_gate import evaluate_targets
from scripts.agent_paper_snapshot import write_snapshot

# O4-A authority thresholds. Source: task-o4a-brief.md (this task's ruling),
# 2026-12-01 -- not from the spec, so they live next to their origin.
MAX_SYMBOL_WEIGHT = 0.25   # risk denies a BUY whose **projected** weight is >= this
MAX_INDUSTRY_WEIGHT = 0.30  # risk denies a BUY that pushes an industry >= this
MAX_GROSS_WEIGHT = 0.95     # risk denies a BUY that pushes gross exposure >= this
DAILY_LOSS_LIMIT = 0.03    # risk denies a BUY after a day at/below -3%
_AUTHORIZED_ACCOUNT = "agent_paper"    # compliance: paper account only
_NEGATIVE_EVENT_SENTIMENT = -0.5       # challenger: negative-event veto line
_WEAK_MOMENTUM_LINE = 0.2              # challenger: buy into weakest quintile
_CHECK_NAMES = ("macro", "event", "risk_state", "momentum")


def _load_risk_config() -> dict:
    path = Path(__file__).resolve().parents[2] / "config" / "portfolio_risk.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"mode": "shadow", "enforce_accounts": [], "limits": {}}

# P3 data-health floors. ``stock_daily`` must carry a full cross-section on its
# latest day (a handful of rows is a partial backfill, not a fresh day), and
# ``stocks`` must be the full listed universe -- a truncated reference table
# would silently disable the ST/suspension lookups pretrade depends on.
MIN_DAILY_ROWS = 100
MIN_STOCK_ROWS = 1000

_VERDICT_TYPES = {
    "risk_verdict": "RiskVerdict",
    "compliance_verdict": "ComplianceVerdict",
}

# C7 deterministic exit rules (task-c7-brief.md, 2026-12-01). Negative
# thresholds are comparisons on returns/drawdowns, so "at or below" fires.
EXIT_STOP_LOSS = -0.05          # ret <= -5%
EXIT_TRAILING_DRAWDOWN = -0.08  # current/peak - 1 <= -8%
EXIT_TAKE_PROFIT = 0.15         # ret >= +15%
EXIT_MAX_HOLDING_DAYS = 10      # holding_days >= 10
# Priority order (lower wins), then most negative return, then symbol.
_EXIT_PRIORITY = {
    "stop_loss": 0,
    "trailing_stop": 1,
    "take_profit": 2,
    "time_stop": 3,
}
_EXIT_CONFIDENCE = {
    "stop_loss": 0.9,
    "trailing_stop": 0.85,
    "take_profit": 0.8,
    "time_stop": 0.7,
}
_EXIT_COLUMNS = frozenset(
    {"portfolio_id", "symbol", "total_qty", "available_qty", "avg_cost",
     "current_price"})


def _finite(value) -> float | None:
    """A finite float or ``None`` (same contract as ``sizer._number``)."""
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _as_date(value) -> date | None:
    """``date`` / ``datetime`` / ``'YYYY-MM-DD[...]'`` -> ``date``; else None."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        text = value.strip()[:10]
        if not text:
            return None
        try:
            return datetime.strptime(text, "%Y-%m-%d").date()
        except ValueError:
            return None
    return None


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    try:
        return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
    except sqlite3.Error:
        return set()


def _is_tradable_symbol(symbol: str) -> bool:
    """Six ASCII digits: the A-share code shape compliance may authorise."""
    return len(symbol) == 6 and all("0" <= ch <= "9" for ch in symbol)


def _target_weight(metrics: dict, symbol: str) -> float | None:
    """Weight of ``symbol``; 0.0 when not held, ``None`` when unmeasurable."""
    for position in metrics.get("positions", []):
        if position.get("symbol") == symbol:
            return _finite(position.get("weight"))
    return 0.0


def _target_available(metrics: dict, symbol: str) -> int:
    """``available_qty`` for ``symbol``; 0 when the account does not hold it."""
    for position in metrics.get("positions", []):
        if position.get("symbol") == symbol:
            return int(position.get("available_qty") or 0)
    return 0


def _industry_map(market_conn: sqlite3.Connection | None) -> dict[str, str] | None:
    """``{code: industry_sw_l1}``; ``None`` when the mapping is unreadable.

    Blank/NULL industries are omitted: an unknown sector is not a bucket, and
    treating every NULL as one industry would attribute unrelated names to a
    fake sector (the basket caps use the same exemption).
    """
    if market_conn is None:
        return None
    if not {"code", "industry_sw_l1"} <= _columns(market_conn, "stocks"):
        return None
    try:
        rows = market_conn.execute(
            "SELECT code, industry_sw_l1 FROM stocks").fetchall()
    except sqlite3.Error:
        return None
    return {str(code): str(industry).strip() for code, industry in rows
            if industry is not None and str(industry).strip()}


def _plan_target(payload) -> tuple[str, str, int | None] | None:
    """Return ``(symbol, side, quantity)``; ``quantity`` is ``None`` if absent.

    ``None`` (the whole tuple) means the plan is unusable and the caller must
    fail closed instead of merging the missing fields over a default order
    (which would let a plan without a ``side`` become a BUY, and a typo'd
    symbol become 600000).

    ``quantity is None`` means the field is *absent* -- the LLM proposal shape
    -- and the sizer fills it. A present-but-invalid quantity (0, negative,
    bool, string) returns ``None``: a typo'd size must not silently fall back
    to a sizer-invented one.
    """
    if not isinstance(payload, dict):
        return None
    symbol = payload.get("symbol")
    side = payload.get("side")
    if not isinstance(symbol, str) or not symbol.strip():
        return None
    if side not in ("BUY", "SELL"):
        return None
    if "quantity" not in payload:
        return symbol.strip(), side, None
    quantity = payload["quantity"]
    if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
        return None
    return symbol.strip(), side, quantity


def _exit_rule(ret: float, current_price: float, peak_price: float | None,
               holding_days: float | None) -> str | None:
    """The highest-priority exit rule that fires for one holding, or ``None``.

    ``ret`` and ``current_price`` come from a row whose ``avg_cost`` and
    ``current_price`` are both positive; ``peak_price``/``holding_days`` are
    ``None`` when the column is absent, which disables only their own rule.
    """
    if ret <= EXIT_STOP_LOSS:
        return "stop_loss"
    if (peak_price is not None and peak_price > 0
            and current_price / peak_price - 1.0 <= EXIT_TRAILING_DRAWDOWN):
        return "trailing_stop"
    if ret >= EXIT_TAKE_PROFIT:
        return "take_profit"
    if holding_days is not None and holding_days >= EXIT_MAX_HOLDING_DAYS:
        return "time_stop"
    return None


def _exit_reason(rule: str, symbol: str, ret: float, current_price: float,
                 peak_price: float | None, holding_days: float | None,
                 price_source: str) -> str:
    """Human-readable evidence for the proposed exit (``exit:<rule>:...``).

    ``price_source`` records which price the rule was measured on
    (``stock_daily`` PIT close vs the stored ``position`` price), so a later
    audit can tell a fresh close from a stale stored value.
    """
    if rule == "trailing_stop":
        detail = f"drawdown={current_price / peak_price - 1.0:.2%}"
    elif rule == "take_profit":
        detail = f"ret={ret:.2%}"
    elif rule == "time_stop":
        detail = f"holding_days={int(holding_days)}"
    else:
        detail = f"ret={ret:.2%}"
    return (f"exit:{rule}:{symbol}:{detail}"
            f":price={price_source}@{current_price:.4f}")


def _latest_close(market_conn: sqlite3.Connection, symbol: str,
                  trade_date) -> float | None:
    """Latest positive ``stock_daily.close`` on/before ``trade_date``.

    Point-in-time by the stored date string; a missing table/column or an
    unreadable row is ``None`` (the caller falls back to the stored position
    price), never an exception. A NULL/non-positive close is as unusable as a
    missing row.
    """
    if not {"code", "date", "close"} <= _columns(market_conn, "stock_daily"):
        return None
    try:
        row = market_conn.execute(
            "SELECT close FROM stock_daily WHERE code=? AND close IS NOT NULL"
            " AND close > 0 AND substr(date, 1, 10) <= substr(?, 1, 10)"
            " ORDER BY date DESC LIMIT 1",
            (symbol, str(trade_date or ""))).fetchone()
    except sqlite3.Error:
        return None
    return _finite(row[0]) if row is not None else None


def exit_candidate(market_conn: sqlite3.Connection | None, account: str,
                   trade_date) -> dict | None:
    """The highest-priority deterministic exit for ``account``, or ``None``.

    One implementation shared by the PM handler (which turns it into a
    ``DecisionProposal``) and the sidecar (which seeds the decision every step
    message cites), so the rule/priority/tie-break cannot drift between them.

    Candidate rows are T+1-sellable holdings (``total_qty > 0`` and
    ``available_qty > 0``). The PnL price is the latest ``stock_daily`` close
    on/before ``trade_date``; only when no usable row exists does it fall back
    to the stored ``sim_positions.current_price``. A missing/non-positive
    ``avg_cost`` or price is skipped (the return cannot be measured). Missing
    ``peak_price``/``holding_days`` disable only their own rule.
    """
    if market_conn is None:
        return None
    if not _EXIT_COLUMNS <= _columns(market_conn, "sim_positions"):
        return None
    if not {"id", "name"} <= _columns(market_conn, "sim_portfolios"):
        return None
    try:
        portfolio = market_conn.execute(
            "SELECT id FROM sim_portfolios WHERE name=? ORDER BY id LIMIT 1",
            (account,)).fetchone()
    except sqlite3.Error:
        return None
    if portfolio is None:
        return None
    columns = _columns(market_conn, "sim_positions")
    optional = [name for name in ("holding_days", "peak_price")
                if name in columns]
    select = ("symbol, total_qty, available_qty, avg_cost, current_price"
              + "".join(f", {name}" for name in optional))
    try:
        rows = market_conn.execute(
            f"SELECT {select} FROM sim_positions WHERE portfolio_id=?"
            " AND total_qty > 0 AND available_qty > 0",
            (portfolio[0],)).fetchall()
    except sqlite3.Error:
        return None

    best = None
    for row in rows:
        symbol = str(row[0] or "").strip()
        total_qty = _finite(row[1])
        available = _finite(row[2])
        avg_cost = _finite(row[3])
        stored_price = _finite(row[4])
        if not symbol:
            continue
        if total_qty is None or total_qty <= 0:
            continue
        if available is None or available <= 0:
            continue
        if avg_cost is None or avg_cost <= 0:
            continue
        # PIT daily close first; the stored position price is only the
        # fallback, so a stale ``current_price`` cannot trigger or hide an
        # exit when the market DB has a newer close.
        price = _latest_close(market_conn, symbol, trade_date)
        if price is not None:
            price_source = "stock_daily"
        elif stored_price is not None and stored_price > 0:
            price, price_source = stored_price, "position"
        else:
            continue
        values = dict(zip(optional, row[5:]))
        holding_days = _finite(values.get("holding_days"))
        peak_price = _finite(values.get("peak_price"))
        ret = price / avg_cost - 1.0
        rule = _exit_rule(ret, price, peak_price, holding_days)
        if rule is None:
            continue
        # Priority, then the most negative return, then the symbol: a stable
        # total order, so two runs pick the same holding.
        key = (_EXIT_PRIORITY[rule], ret, symbol)
        if best is None or key < best["key"]:
            best = {
                "key": key, "symbol": symbol, "rule": rule, "ret": ret,
                "available": available, "holding_days": holding_days,
                "peak_price": peak_price, "price": price,
                "price_source": price_source,
            }
    if best is None:
        return None
    hypothesis = _exit_reason(best["rule"], best["symbol"], best["ret"],
                              best["price"], best["peak_price"],
                              best["holding_days"], best["price_source"])
    return {
        "symbol": best["symbol"],
        "available_qty": int(best["available"]),
        "ret": best["ret"],
        "rule": best["rule"],
        "confidence": _EXIT_CONFIDENCE[best["rule"]],
        "hypothesis": hypothesis,
        "price": best["price"],
        "price_source": best["price_source"],
    }


class Wave1Handlers:
    def __init__(self, conn: sqlite3.Connection, market_conn: sqlite3.Connection,
                 *, llm_fn=None, snapshot_id: str = "", account: str = "agent_paper",
                 calendar=None, shadow: bool = True, portfolio_loader=None,
                 bars_conn: sqlite3.Connection | None = None,
                 now=None, now_fn=None, risk_config: dict | None = None,
                 risk_returns=None):
        self.conn = conn
        self.market_conn = market_conn
        # The intraday bar feed (``minute_bars``); the live pretrade gate uses
        # it as today's quote when ``stock_daily`` has no bar for the date yet.
        self.bars_conn = bars_conn
        # The per-symbol quote-age clock. It is a **callable**, invoked at each
        # execution (never a value captured when the run started), defaulting
        # to the wall clock so the age rule cannot switch off. ``now`` remains
        # a fixed-value convenience for tests.
        if now_fn is not None:
            self.now_fn = now_fn
        elif now is not None:
            self.now_fn = lambda: now
        else:
            self.now_fn = utc_now
        self.llm_fn = llm_fn or (lambda task, ctx: {})
        self.snapshot_id = snapshot_id
        # Shadow is the default and only the sidecar's explicit ``--live``
        # (already confirmed + NORMAL-gated there) closes it for one run.
        self.shadow = shadow
        # Only the live path builds a broker portfolio; shadow keeps ``None``
        # so its gateway call is byte-identical.
        self.portfolio_loader = portfolio_loader
        # The account whose portfolio/risk state the authorities read. The
        # sidecar routes only ``agent_paper``; an injected name lets compliance
        # prove it can say no (`account_not_authorized`).
        self.account = account
        # Shared portfolio risk gate. ``risk_config=None`` loads the on-disk
        # shadow config; tests may inject explicit limits/mode/returns.
        self.risk_config = (dict(risk_config) if risk_config is not None
                            else _load_risk_config())
        self.risk_returns = risk_returns
        # Injectable so tests never build (or wait on) the real calendar; the
        # data-health freshness check is the only consumer. ``None`` means
        # "resolve lazily", not "injected absence" -- see ``_calendar``.
        self._calendar_override = calendar
        self._calendar_resolved = calendar is not None
        self._calendar_obj = calendar

    def _calendar(self):
        """The trading calendar, or ``None`` when it cannot be built.

        ``src.utils.calendar.TradingCalendar`` may wait up to ~5s for an
        akshare fallback when its cache is missing; a health report must not
        raise because of that, so any construction failure degrades to
        ``skipped:no_calendar`` (a recorded gap, never a deny).
        """
        if not self._calendar_resolved:
            self._calendar_resolved = True
            try:
                from src.utils.calendar import get_calendar
                self._calendar_obj = get_calendar()
            except Exception:
                self._calendar_obj = None
        return self._calendar_obj

    def _previous_trading_day(self, trade_date) -> date | None:
        """The trading day strictly before ``trade_date``; ``None`` if unknown.

        ``prev_trading_day`` returns its argument unchanged when that day is a
        trading day, so the caller passes ``trade_date - 1`` to get the day the
        quote is expected to come from (a same-day quote is not a lag).
        """
        calendar = self._calendar()
        step_back = getattr(calendar, "prev_trading_day", None)
        if not callable(step_back):
            return None
        day = _as_date(trade_date)
        if day is None:
            return None
        try:
            previous = step_back(day - timedelta(days=1))
        except Exception:
            return None
        return previous if isinstance(previous, date) else None

    def _emit(self, msg, agent_id, artifact_type, payload, key=""):
        out = validate_output({
            "agent_id": agent_id, "trade_date": msg["trade_date"],
            "turn_id": msg["message_id"],
            "artifacts": [{
                "type": artifact_type, "payload": payload,
                "evidence_refs": [self.snapshot_id] if self.snapshot_id else [],
                "as_of": msg["as_of"], "source_event_ids": [msg["message_id"]],
            }],
            "messages": [], "abstain": False, "reason": "",
        })
        aid = artifacts.append_artifact(
            self.conn, msg["message_id"], agent_id, out.artifacts[0])
        if key:
            blackboard.put(self.conn, msg["trade_date"], key, aid)
        return aid

    def data_steward(self, msg):
        """Real data health: freshness, cross-section size, reference table.

        Payload ``{"ok", "trade_date", "checks": [{"name","ok","detail"}]}``;
        any failed check makes ``ok`` false, which ``risk_officer`` already
        turns into a ``data_health`` deny for a BUY. A calendar that cannot be
        built is recorded as ``skipped:no_calendar`` -- a gap, never a deny.
        """
        trade_date = msg["trade_date"]
        if self.market_conn is None:
            checks = [self._check("market", False, "market:missing")]
        else:
            checks = self._data_health_checks(trade_date)
        ok = bool(checks) and all(check["ok"] for check in checks)
        return self._emit(msg, "data_steward", "DataHealthReport",
                          {"ok": ok, "trade_date": trade_date, "checks": checks},
                          "data_health")

    def _data_health_checks(self, trade_date) -> list[dict]:
        conn = self.market_conn
        checks: list[dict] = []

        daily_columns = _columns(conn, "stock_daily")
        if "date" not in daily_columns:
            checks.append(self._check("stock_daily", False, "stock_daily:missing"))
        else:
            latest = self._latest_daily_date(conn, trade_date)
            if latest is None:
                checks.append(self._check("stock_daily", False,
                                          "stock_daily:sparse:0"))
            else:
                previous = self._previous_trading_day(trade_date)
                latest_day = _as_date(latest)
                if latest_day is None:
                    # An unparseable MAX(date) cannot be judged fresh; failing
                    # closed beats passing a corrupt watermark.
                    checks.append(self._check(
                        "stock_daily", False, f"stock_daily:unreadable:{latest}"))
                elif previous is None:
                    checks.append(self._check("calendar", True,
                                              "skipped:no_calendar"))
                elif latest_day < previous:
                    checks.append(self._check(
                        "stock_daily", False, f"stock_daily:lag:{latest}"))
                else:
                    checks.append(self._check("stock_daily", True,
                                              f"latest={latest}"))
                rows = self._count_rows(conn, "stock_daily",
                                        "substr(date, 1, 10)=?", (latest,))
                if rows < MIN_DAILY_ROWS:
                    checks.append(self._check(
                        "stock_daily_rows", False, f"stock_daily:sparse:{rows}"))
                else:
                    checks.append(self._check("stock_daily_rows", True,
                                              f"rows={rows}"))

        stock_columns = _columns(conn, "stocks")
        if "code" not in stock_columns:
            checks.append(self._check("stocks", False, "stocks:missing"))
        else:
            stocks = self._count_rows(conn, "stocks")
            if stocks < MIN_STOCK_ROWS:
                checks.append(self._check("stocks", False,
                                          f"stocks:sparse:{stocks}"))
            else:
                checks.append(self._check("stocks", True, f"rows={stocks}"))
        return checks

    @staticmethod
    def _latest_daily_date(conn: sqlite3.Connection, trade_date):
        """``MAX(date)`` on/before ``trade_date``; ``None`` when unreadable."""
        try:
            row = conn.execute(
                "SELECT MAX(substr(date, 1, 10)) FROM stock_daily"
                " WHERE substr(date, 1, 10) <= substr(?, 1, 10)",
                (str(trade_date or ""),)).fetchone()
        except sqlite3.Error:
            return None
        return row[0] if row is not None and row[0] else None

    @staticmethod
    def _count_rows(conn: sqlite3.Connection, table: str,
                    where: str = "", params=()) -> int:
        try:
            sql = f"SELECT COUNT(*) FROM {table}"
            if where:
                sql += f" WHERE {where}"
            row = conn.execute(sql, params).fetchone()
        except sqlite3.Error:
            return 0
        return int(row[0]) if row is not None else 0

    def portfolio_manager(self, msg):
        """Deterministic exit first; otherwise the LLM proposal (or abstain).

        The exit scan reads the account's holdings and proposes a SELL when a
        rule fires. Only when no exit fires is ``llm_fn`` called, so a rule can
        never be overridden by the LLM. An exit also writes its own stable
        ``DecisionProposed`` (``{trade_date}:exit:{symbol}``) through
        ``proposal_builder``; a retry reuses that decision instead of appending
        a second one.
        """
        proposal = self._exit_proposal(msg["trade_date"])
        if proposal is None:
            proposal = self.llm_fn("propose", {"symbol": "600000", "side": "BUY"}) or {}
        if not isinstance(proposal, dict) or not proposal or proposal.get("abstain"):
            # An abstain carries no symbol: execution then fails closed on the
            # incomplete-plan gate instead of an invented default order.
            reason = proposal.get("reason") if isinstance(proposal, dict) else ""
            proposal = {"abstain": True, "reason": str(reason or "no_proposal")}
        return self._emit(msg, "portfolio_manager", "DecisionProposal", proposal, "portfolio_plan")

    def _exit_proposal(self, trade_date) -> dict | None:
        """The SELL plan for the shared ``exit_candidate``, or ``None``.

        The scan lives in the module-level ``exit_candidate`` so the sidecar
        seeds exactly the decision the PM proposes. A missing
        portfolio/schema/price is ``None`` (no exit), never an exception.
        """
        candidate = exit_candidate(self.market_conn, self.account, trade_date)
        if candidate is None:
            return None
        symbol = candidate["symbol"]
        reason = candidate["hypothesis"]
        confidence = candidate["confidence"]
        proposal = {
            "symbol": symbol,
            "side": "SELL",
            "quantity": candidate["available_qty"],
            "confidence": confidence,
            "hypothesis": reason,
            "exit_rule": candidate["rule"],
            "reason": reason,
        }
        # The stable key makes a retry reuse the decision instead of appending
        # a second one (I4). ``snapshot_id`` is this run's PIT snapshot so the
        # exit decision cites the same data the execution gate checks.
        proposal_builder.propose(
            self.conn, account=self.account, stage="exit",
            symbol=symbol, intent="SELL",
            hypothesis=reason, confidence=confidence,
            confidence_source="rule", snapshot_id=self.snapshot_id,
            actor="portfolio_manager",
            decision_key=f"{trade_date}:exit:{symbol}",
            trade_date=trade_date)
        return proposal

    def challenger(self, msg):
        """LLM critique plus deterministic checks; only the latter can veto.

        The LLM payload (any keys, including ``marker``) is preserved. Each
        check is ``{"name", "objection", "detail"}``; ``detail`` carries
        ``skipped:<why>`` when the data source cannot decide. Only objection
        codes reach ``deterministic_objections``, and the top-level
        ``objection`` is filled from the first code only when the LLM did not
        provide one -- free text never becomes a veto.
        """
        trade_date = msg["trade_date"]
        critique = self.llm_fn("critique", {"objection": None})
        payload = dict(critique) if isinstance(critique, dict) else {}

        plan = self._artifact_payload(trade_date, "portfolio_plan", "DecisionProposal")
        target = None
        if isinstance(plan, dict) and not plan.get("abstain"):
            target = _plan_target(plan)
        side = target[1] if target else None

        checks, objections = self._deterministic_checks(trade_date, side)
        payload["checks"] = checks
        payload["deterministic_objections"] = objections
        if not payload.get("objection") and objections:
            payload["objection"] = objections[0]
        return self._emit(msg, "challenger", "Critique", payload, "critique")

    def _deterministic_checks(self, trade_date: str, side: str | None):
        """``(checks, objection_codes)`` from the macro/event/risk/momentum views.

        One helper used by both the challenger and the risk officer's
        challenger-failure fallback, so a dead-lettered challenger cannot hide
        an objection. Order is macro, event, risk_state, momentum.
        """
        objections: list[str] = []
        if side is None:
            return ([{"name": name, "objection": None, "detail": "skipped:no_plan"}
                     for name in _CHECK_NAMES], objections)
        checks = [self._macro_check(trade_date, side, objections),
                  self._event_check(trade_date, side, objections),
                  self._risk_state_check(side, objections),
                  self._momentum_check(trade_date, side, objections)]
        return checks, objections

    def _read_risk_state(self):
        """``(state, gap)``; ``gap`` is a skip token when the state is unreadable.

        ``ValueError`` is an invalid stored enum value (the row is unreadable);
        ``sqlite3.Error`` is a missing table. Neither counts as ``NORMAL``.
        """
        try:
            return risk_state.get_state(self.conn, self.account), ""
        except ValueError:
            return None, "skipped:unreadable"
        except sqlite3.Error:
            return None, "skipped:no_risk_state"

    def _macro_check(self, trade_date: str, side: str, objections: list[str]) -> dict:
        regime = self._artifact_payload(trade_date, "regime", "RegimeState")
        value = regime.get("regime") if isinstance(regime, dict) else None
        if not isinstance(value, str) or value == "unknown":
            return {"name": "macro", "objection": None,
                    "detail": "skipped:no_regime"}
        objection = None
        if value == "risk_off" and side == "BUY":
            objection = "buy_against_risk_off"
            objections.append(objection)
        return {"name": "macro", "objection": objection,
                "detail": f"regime={value}; side={side}"}

    def _event_check(self, trade_date: str, side: str, objections: list[str]) -> dict:
        digest = self._artifact_payload(trade_date, "event_digest", "EventDigest")
        sentiment = _finite(digest.get("sentiment")) if isinstance(digest, dict) else None
        if sentiment is None:
            return {"name": "event", "objection": None,
                    "detail": "skipped:no_event_digest"}
        objection = None
        if sentiment <= _NEGATIVE_EVENT_SENTIMENT and side == "BUY":
            objection = "buy_into_negative_events"
            objections.append(objection)
        return {"name": "event", "objection": objection,
                "detail": f"sentiment={sentiment:g}; side={side}"}

    def _risk_state_check(self, side: str, objections: list[str]) -> dict:
        state, gap = self._read_risk_state()
        if state is None:
            detail = "unreadable" if gap == "skipped:unreadable" else gap
            objection = None
            if detail == "unreadable" and side == "BUY":
                objection = "buy_under_risk_restriction"
                objections.append(objection)
            return {"name": "risk_state", "objection": objection,
                    "detail": detail}
        objection = None
        if state != risk_state.RiskState.NORMAL and side == "BUY":
            objection = "buy_under_risk_restriction"
            objections.append(objection)
        return {"name": "risk_state", "objection": objection,
                "detail": f"state={state.value}; side={side}"}

    def _momentum_check(self, trade_date: str, side: str, objections: list[str]) -> dict:
        """Object to a BUY whose target sits in the weakest momentum quintile.

        Reads the quant researcher's ``ResearchBrief``. A missing brief, a null
        ``momentum_rank`` or a null ``rank_pct`` (short history) is a skipped
        check -- never an objection: an unmeasured momentum is not evidence
        against the plan.
        """
        brief = self._artifact_payload(trade_date, "research_brief", "ResearchBrief")
        rank = brief.get("momentum_rank") if isinstance(brief, dict) else None
        rank_pct = _finite(rank.get("rank_pct")) if isinstance(rank, dict) else None
        if rank_pct is None:
            return {"name": "momentum", "objection": None,
                    "detail": "skipped:no_momentum"}
        objection = None
        if side == "BUY" and rank_pct <= _WEAK_MOMENTUM_LINE:
            objection = "buy_against_momentum"
            objections.append(objection)
        return {"name": "momentum", "objection": objection,
                "detail": f"rank_pct={rank_pct:g}; side={side}"}

    @staticmethod
    def _message_decision_id(msg) -> str:
        """The shared decision id: the message payload wins over correlation_id.

        ``message_bus.claim_next`` hands handlers the raw row, so the payload is
        still ``payload_json``; direct unit messages may carry the dict instead.
        """
        payload = msg.get("payload")
        if not isinstance(payload, dict):
            try:
                payload = json.loads(msg.get("payload_json") or "{}")
            except (TypeError, ValueError):
                payload = {}
        decision_id = payload.get("decision_id") if isinstance(payload, dict) else None
        return str(decision_id or msg.get("correlation_id") or "")

    def _artifact_payload(self, trade_date: str, key: str, expected_type: str):
        """Read a typed artifact from the blackboard; ``None`` if unusable."""
        artifact_id = blackboard.get(self.conn, trade_date, key)
        if not artifact_id:
            return None
        row = self.conn.execute(
            "SELECT type, payload_json FROM agent_artifacts WHERE artifact_id=?",
            (artifact_id,)).fetchone()
        if row is None or row["type"] != expected_type:
            return None
        try:
            payload = json.loads(row["payload_json"])
        except (TypeError, ValueError):
            return None
        return payload if isinstance(payload, dict) else None

    def _verdict_payload(self, trade_date: str, key: str):
        return self._artifact_payload(trade_date, key, _VERDICT_TYPES[key])

    @staticmethod
    def _check(name: str, ok: bool, detail: str) -> dict:
        """One authority check: ``ok=False`` is a deny, ``skipped:`` is a gap."""
        return {"name": name, "ok": ok, "detail": detail}

    def _verdict(self, msg, agent_id: str, artifact_type: str, key: str, *,
                 verdict: str = "approve", reason: str = "", checks=None):
        """Build a verdict bound to this decision, then publish it.

        ``verdict`` is ``"approve"`` or ``"deny"``; a deny carries the machine
        code in ``reason``. ``checks`` records every gate (``ok``/detail, with
        ``skipped:<why>`` for an unusable data source) so a deny is auditable.
        """
        payload = {"verdict": verdict,
                   "decision_id": self._message_decision_id(msg)}
        if self.snapshot_id:
            payload["snapshot_id"] = self.snapshot_id
        plan = self._artifact_payload(msg["trade_date"], "portfolio_plan",
                                      "DecisionProposal")
        if plan and isinstance(plan.get("symbol"), str) and plan.get("symbol"):
            payload["symbol"] = plan["symbol"]
        if reason:
            payload["reason"] = reason
        if checks is not None:
            payload["checks"] = checks
        return self._emit(msg, agent_id, artifact_type, payload, key)

    def _deny(self, msg, agent_id: str, artifact_type: str, key: str,
              reason: str, checks: list[dict]):
        return self._verdict(msg, agent_id, artifact_type, key,
                             verdict="deny", reason=reason, checks=checks)

    def _plan_head(self, plan):
        """``(symbol, "")`` for a readable directional plan, else ``("", code)``.

        ``code`` is ``missing_plan`` (no usable symbol) or ``side_invalid``
        (side not BUY/SELL). An abstain plan never reaches this helper.
        """
        symbol = plan.get("symbol")
        if not isinstance(symbol, str) or not symbol.strip():
            return "", "missing_plan"
        side = plan.get("side")
        if side not in ("BUY", "SELL"):
            return "", "side_invalid"
        return symbol.strip(), ""

    def risk_officer(self, msg):
        """Risk veto: deterministic facts only, never LLM free text."""
        trade_date = msg["trade_date"]
        artifact_type, key = "RiskVerdict", "risk_verdict"
        plan = self._artifact_payload(trade_date, "portfolio_plan",
                                      "DecisionProposal")
        if plan is None:
            return self._deny(msg, "risk_officer", artifact_type, key,
                              "missing_plan",
                              [self._check("plan", False, "missing_plan")])
        if plan.get("abstain"):
            # Nothing will be ordered; execution already fails closed on the
            # incomplete plan, so risk does not block the abstain itself.
            return self._verdict(msg, "risk_officer", artifact_type, key,
                                 checks=[self._check("plan", True, "plan:abstain")])
        symbol, code = self._plan_head(plan)
        if code:
            return self._deny(msg, "risk_officer", artifact_type, key, code,
                              [self._check("plan", False, code)])
        checks = [self._check("plan", True, f"side={plan.get('side')}; symbol={symbol}")]
        if plan.get("side") == "SELL":
            # Reducing exposure is not what the risk gates protect against, but
            # an unreadable risk state is still recorded (never a deny here).
            state, gap = self._read_risk_state()
            if state is None:
                checks.append(self._check("risk_state", True, gap))
            return self._verdict(msg, "risk_officer", artifact_type, key,
                                 checks=checks)

        state, gap = self._read_risk_state()
        if state is None and gap == "skipped:unreadable":
            # Fail closed for a risk-increasing action: an invalid stored enum
            # means we do not know the account's risk state.
            checks.append(self._check("risk_state", False, "unreadable"))
            return self._deny(msg, "risk_officer", artifact_type, key,
                              "risk_state:unreadable", checks)
        if state is None:
            checks.append(self._check("risk_state", True, gap))
        elif state != risk_state.RiskState.NORMAL:
            checks.append(self._check("risk_state", False, f"state={state.value}"))
            # The brief pins the lowercase code (``risk_state:reduce_only``).
            return self._deny(msg, "risk_officer", artifact_type, key,
                              f"risk_state:{state.value.lower()}", checks)
        else:
            checks.append(self._check("risk_state", True, f"state={state.value}"))

        critique = self._artifact_payload(trade_date, "critique", "Critique")
        objections = None
        if isinstance(critique, dict):
            raw = critique.get("deterministic_objections")
            if isinstance(raw, list):
                objections = [o for o in raw if isinstance(o, str) and o]
        if objections is None:
            # A dead-lettered or stale-shaped challenger must not hide a
            # deterministic objection: recompute from the same views it reads.
            _, objections = self._deterministic_checks(trade_date, "BUY")
            source = "recomputed"
        else:
            source = "critique"
        if objections:
            checks.append(self._check("challenger", False,
                                      f"{source}; objections={objections}"))
            return self._deny(msg, "risk_officer", artifact_type, key,
                              f"challenger:{objections[0]}", checks)
        checks.append(self._check("challenger", True,
                                  f"{source}; no_deterministic_objections"))

        health = self._artifact_payload(trade_date, "data_health", "DataHealthReport")
        status = health.get("ok") if isinstance(health, dict) else None
        if status is False:
            checks.append(self._check("data_health", False, "ok=False"))
            return self._deny(msg, "risk_officer", artifact_type, key,
                              "data_health", checks)
        if status is True:
            checks.append(self._check("data_health", True, "ok=true"))
        else:
            # Missing or non-boolean ``ok`` is an unusable report, not an
            # approval: record the honest gap.
            checks.append(self._check("data_health", True, "skipped:no_data_health"))

        metrics = sizer.account_metrics(self.conn, self.market_conn, self.account)
        weight = _target_weight(metrics, symbol) if metrics is not None else None
        projected = weight
        projected_detail = (f"weight={weight:.4f}" if weight is not None
                            else self._metrics_gap())
        if (weight is not None and str(plan.get("side", "BUY")).upper() == "BUY"):
            nav = _finite(metrics.get("nav"))
            price = sizer.resolve_price(
                self.market_conn, symbol, trade_date,
                plan.get("price"), plan.get("limit_price"))
            if nav is not None and nav > 0 and price is not None:
                quantity, _size_reason = sizer.size_order_with_reason(
                    None, self.market_conn, account=self.account, symbol=symbol,
                    side="BUY", price=price, trade_date=trade_date,
                    requested_qty=plan.get("quantity"))
                if quantity > 0:
                    projected = (weight * nav + quantity * price) / nav
                    projected_detail = (f"current={weight:.4f}; "
                                        f"projected={projected:.4f}")
        if projected is None:
            checks.append(self._check("concentration", True, projected_detail))
        elif projected >= MAX_SYMBOL_WEIGHT:
            checks.append(self._check("concentration", False,
                                      projected_detail))
            return self._deny(msg, "risk_officer", artifact_type, key,
                              f"concentration:{projected * 100:.1f}%", checks)
        else:
            checks.append(self._check("concentration", True, projected_detail))

        if (metrics is None
                or str(plan.get("side", "BUY")).upper() != "BUY"):
            checks.append(self._check("gross_exposure", True,
                                      "skipped:not_a_buy" if metrics is not None
                                      else self._metrics_gap()))
        else:
            nav = _finite(metrics.get("nav"))
            gross = 0.0
            unpriced = False
            for position in metrics.get("positions", []):
                value = _finite(position.get("market_value"))
                if value is None:
                    unpriced = True
                    break
                gross += value
            price = sizer.resolve_price(
                self.market_conn, symbol, trade_date,
                plan.get("price"), plan.get("limit_price"))
            quantity = 0
            if price is not None:
                quantity, _size_reason = sizer.size_order_with_reason(
                    None, self.market_conn, account=self.account, symbol=symbol,
                    side="BUY", price=price, trade_date=trade_date,
                    requested_qty=plan.get("quantity"))
            if unpriced or nav is None or nav <= 0 or price is None:
                checks.append(self._check("gross_exposure", True,
                                          "skipped:unpriced_holding"))
            else:
                projected_gross = (gross + max(0, quantity) * price) / nav
                detail = f"projected_gross={projected_gross:.4f}"
                if projected_gross >= MAX_GROSS_WEIGHT:
                    checks.append(self._check("gross_exposure", False, detail))
                    return self._deny(msg, "risk_officer", artifact_type, key,
                                      f"gross_exposure:"
                                      f"{projected_gross * 100:.1f}%", checks)
                checks.append(self._check("gross_exposure", True, detail))

        if metrics is None:
            # Same unmeasurable-NAV contract as the concentration check.
            checks.append(self._check("industry_concentration", True,
                                      self._metrics_gap()))
        else:
            ok, detail, reason = self._industry_gate(metrics, symbol, plan,
                                                     trade_date)
            checks.append(self._check("industry_concentration", ok, detail))
            if not ok:
                return self._deny(msg, "risk_officer", artifact_type, key,
                                  reason, checks)

        ok, detail, reason = self._risk_gate(metrics, plan, symbol, trade_date)
        checks.append(self._check("risk_gate", ok, detail))
        if not ok:
            return self._deny(msg, "risk_officer", artifact_type, key,
                              reason, checks)

        if self._has_unpriced_holdings():
            # The snapshot writer values a NULL market_value as 0, so the
            # recorded daily_return can understate the loss. Do not read it.
            checks.append(self._check("daily_loss", True,
                                      "skipped:unpriced_snapshot"))
        else:
            daily_return = self._latest_daily_return(metrics, trade_date)
            if daily_return is None:
                checks.append(self._check("daily_loss", True, "skipped:no_history"))
            elif daily_return <= -DAILY_LOSS_LIMIT:
                checks.append(self._check("daily_loss", False,
                                          f"daily_return={daily_return:.4f}"))
                return self._deny(msg, "risk_officer", artifact_type, key,
                                  f"daily_loss:{daily_return * 100:.1f}%", checks)
            else:
                checks.append(self._check("daily_loss", True,
                                          f"daily_return={daily_return:.4f}"))

        return self._verdict(msg, "risk_officer", artifact_type, key, checks=checks)

    def _metrics_gap(self) -> str:
        """Label a ``None`` from ``account_metrics``: schema gap vs no NAV.

        Used by both metric-based checks (risk concentration, compliance T+1).
        ``account_metrics`` returns ``None`` when the portfolio schema is
        unreadable *or* when a holding cannot be valued (``_nav``'s fail-closed
        rule). Only the first is an unknown schema; everything else is
        ``skipped:no_nav``. A missing account row also lands in ``no_nav``:
        the brief defines no separate token, and it is not a schema failure.
        """
        if self.market_conn is None:
            return "skipped:unknown_schema"
        if not {"id", "name", "cash"} <= _columns(self.market_conn, "sim_portfolios"):
            return "skipped:unknown_schema"
        return "skipped:no_nav"

    def _industry_gate(self, metrics: dict, symbol: str,
                       plan: dict, trade_date) -> tuple[bool, str, str]:
        """Projected post-trade industry weight for a BUY.

        Returns ``(ok, detail, reason)``; ``reason`` is empty unless denied.
        The addition is the value of the order the sizer would actually place
        (same function, same inputs), never a separate estimate. The target's
        industry must be known to be capped; an unmapped target or a missing
        ``stocks.industry_sw_l1`` is recorded as an explicit skip.
        """
        industries = _industry_map(self.market_conn)
        if industries is None:
            return True, "skipped:unknown_industry_schema", ""
        industry = industries.get(symbol)
        if not industry:
            return True, "skipped:industry_unknown_for_target", ""
        nav = _finite(metrics.get("nav"))
        if nav is None or nav <= 0:
            return True, "skipped:no_nav", ""
        current = 0.0
        for position in metrics.get("positions", []):
            if industries.get(position.get("symbol")) != industry:
                continue
            value = _finite(position.get("market_value"))
            if value is None:
                return True, "skipped:unpriced_holding", ""
            current += value
        price = sizer.resolve_price(self.market_conn, symbol, trade_date,
                                    plan.get("price"), plan.get("limit_price"))
        if price is None:
            return True, "skipped:no_price", ""
        quantity, size_reason = sizer.size_order_with_reason(
            None, self.market_conn, account=self.account, symbol=symbol,
            side="BUY", price=price, trade_date=trade_date,
            requested_qty=plan.get("quantity"))
        if quantity <= 0:
            # Nothing would be ordered, so risk records the gap, not a deny.
            return True, f"skipped:size={size_reason or 'zero'}", ""
        projected = (current + quantity * price) / nav
        detail = f"industry={industry}; projected_weight={projected:.4f}"
        if projected >= MAX_INDUSTRY_WEIGHT:
            return False, detail, (f"industry_concentration:"
                                   f"{industry}:{projected * 100:.1f}%")
        return True, detail, ""

    def _risk_gate(self, metrics: dict, plan: dict, symbol: str,
                   trade_date) -> tuple[bool, str, str]:
        """Shared ``evaluate_targets`` on projected post-trade weights.

        Shadow records; enforce denies. Unknown VaR is fail-closed only in
        enforce mode, and enforce only applies to ``enforce_accounts``.
        """
        if metrics is None:
            return True, "skipped:no_metrics", ""
        nav = _finite(metrics.get("nav"))
        if nav is None or nav <= 0:
            return True, "skipped:no_nav", ""
        positions = metrics.get("positions") or []
        current = {}
        prices = {}
        targets = {}
        for p in positions:
            sym = str(p.get("symbol") or "")
            if not sym:
                continue
            qty = p.get("qty")
            try:
                current[sym] = {"qty": float(qty or 0.0)}
            except (TypeError, ValueError):
                current[sym] = {"qty": 0.0}
            px = _finite(p.get("price"))
            if px is not None and px > 0:
                prices[sym] = float(px)
            w = _finite(p.get("weight"))
            if w is not None and w > 0:
                targets[sym] = float(w)
        price = sizer.resolve_price(self.market_conn, symbol, trade_date,
                                    plan.get("price"), plan.get("limit_price"))
        quantity = 0
        if price is not None and str(plan.get("side", "BUY")).upper() == "BUY":
            quantity, _reason = sizer.size_order_with_reason(
                None, self.market_conn, account=self.account, symbol=symbol,
                side="BUY", price=price, trade_date=trade_date,
                requested_qty=plan.get("quantity"))
            prices[symbol] = float(price)
            if quantity > 0:
                base = targets.get(symbol, 0.0) * nav
                targets[symbol] = (base + quantity * float(price)) / nav
        industries = _industry_map(self.market_conn) or {}
        enforce = set(self.risk_config.get("enforce_accounts") or [])
        mode = "enforce" if self.account in enforce else "shadow"
        gate = evaluate_targets(
            current, targets, prices, industries, nav=float(nav),
            cash=_finite(metrics.get("cash")), returns=self.risk_returns,
            limits=self.risk_config.get("limits"), mode=mode)
        reasons = [r for r in gate.get("reasons") or []
                   if r.get("code") != "var_unknown"]
        detail = ("mode=%s;ok=%s;reasons=%s" %
                  (mode, gate.get("ok"), [r.get("code") for r in reasons]))
        if mode == "enforce" and not gate.get("ok"):
            code = (reasons[0]["code"] if reasons else "var_unknown")
            return False, detail, f"risk_gate:{code}"
        return True, detail, ""

    def _has_unpriced_holdings(self) -> bool:
        """True when a held position's *current* row has a NULL market value.

        The settlement path values a NULL ``market_value`` as 0 when it writes
        ``sim_daily_snapshots``, so a snapshot-derived ``daily_return`` can
        understate a loss. These are the position rows as they are *now*, not
        the rows the snapshot was written from; that is the only view this
        process can read. Fail safe: if the position rows cannot be read at
        all, treat the snapshot as unpriced rather than trusting its number.
        """
        if self.market_conn is None:
            return True
        if not {"id", "name"} <= _columns(self.market_conn, "sim_portfolios"):
            return True
        if not {"portfolio_id", "total_qty", "market_value"} <= _columns(
                self.market_conn, "sim_positions"):
            return True
        try:
            row = self.market_conn.execute(
                "SELECT 1 FROM sim_positions p"
                " JOIN sim_portfolios f ON f.id = p.portfolio_id"
                " WHERE f.name=? AND p.total_qty > 0"
                "   AND p.market_value IS NULL LIMIT 1",
                (self.account,)).fetchone()
        except sqlite3.Error:
            return True
        return row is not None

    def _latest_daily_return(self, metrics, trade_date) -> float | None:
        """The latest ``daily_return`` before ``trade_date``, or ``None``.

        The newest row is read even when its ``daily_return`` is NULL: a
        missing value on the latest day is ``skipped:no_history`` and must not
        fall back to an older (possibly winning) day. ``None`` also covers no
        row and an unreadable table/columns; reading any of these as 0.0 would
        let a real loss day pass unnoticed.
        """
        if metrics is None or self.market_conn is None:
            return None
        columns = _columns(self.market_conn, "sim_daily_snapshots")
        if not {"portfolio_id", "date", "daily_return"} <= columns:
            return None
        try:
            row = self.market_conn.execute(
                "SELECT daily_return FROM sim_daily_snapshots"
                " WHERE portfolio_id=? AND date < ?"
                " ORDER BY date DESC LIMIT 1",
                (metrics["portfolio_id"], str(trade_date))).fetchone()
        except sqlite3.Error:
            return None
        return _finite(row[0]) if row is not None else None

    def compliance_officer(self, msg):
        """Compliance veto: plan shape, account, symbol, T+1 availability."""
        trade_date = msg["trade_date"]
        artifact_type, key = "ComplianceVerdict", "compliance_verdict"
        plan = self._artifact_payload(trade_date, "portfolio_plan",
                                      "DecisionProposal")
        if plan is None:
            return self._deny(msg, "compliance_officer", artifact_type, key,
                              "missing_plan",
                              [self._check("plan", False, "missing_plan")])
        if plan.get("abstain"):
            return self._verdict(msg, "compliance_officer", artifact_type, key,
                                 checks=[self._check("plan", True, "plan:abstain")])
        symbol, code = self._plan_head(plan)
        if code:
            return self._deny(msg, "compliance_officer", artifact_type, key, code,
                              [self._check("plan", False, code)])
        checks = [self._check("plan", True, f"side={plan.get('side')}; symbol={symbol}")]

        if self.account != _AUTHORIZED_ACCOUNT:
            checks.append(self._check("account", False, f"account={self.account}"))
            return self._deny(msg, "compliance_officer", artifact_type, key,
                              "account_not_authorized", checks)
        checks.append(self._check("account", True, f"account={self.account}"))

        if not _is_tradable_symbol(symbol):
            checks.append(self._check("symbol", False, f"symbol={symbol}"))
            return self._deny(msg, "compliance_officer", artifact_type, key,
                              "symbol_invalid", checks)
        checks.append(self._check("symbol", True, f"symbol={symbol}"))

        if plan.get("side") == "SELL":
            metrics = sizer.account_metrics(self.conn, self.market_conn, self.account)
            if metrics is None:
                checks.append(self._check("t1_available", True,
                                          self._metrics_gap()))
            else:
                available = _target_available(metrics, symbol)
                if available <= 0:
                    checks.append(self._check("t1_available", False,
                                              f"available_qty={available}"))
                    return self._deny(msg, "compliance_officer", artifact_type, key,
                                      "t1_unavailable", checks)
                checks.append(self._check("t1_available", True,
                                          f"available_qty={available}"))
        else:
            checks.append(self._check("t1_available", True, "skipped:not_sell"))

        return self._verdict(msg, "compliance_officer", artifact_type, key,
                             checks=checks)

    def execution_trader(self, msg):
        # I21 / spec §4.4: both vetoes are read **before** the plan. Risk and
        # compliance are parallel authorities, so approve/approve for **this**
        # decision is required; a missing, dangling, wrong-type, wrong-decision
        # or non-approving verdict places no order.
        decision_id = self._message_decision_id(msg)
        # Every report carries the account it was executed for (success and
        # failure alike): ``meta_auditor`` reconciles reports against
        # ``OrderFilled`` on this key, so an unscoped report would be invisible
        # (or wrongly attributed) when more than one account is audited.
        risk = self._verdict_payload(msg["trade_date"], "risk_verdict")
        if risk is None:
            return self._emit(msg, "execution_trader", "ExecutionReport",
                              {"success": False, "reason": "missing_risk_verdict",
                               "account": self.account})
        if risk.get("verdict") != "approve" or risk.get("decision_id") != decision_id:
            return self._emit(msg, "execution_trader", "ExecutionReport",
                              {"success": False, "reason": "risk_veto",
                               "account": self.account})
        compliance = self._verdict_payload(msg["trade_date"], "compliance_verdict")
        if compliance is None:
            return self._emit(msg, "execution_trader", "ExecutionReport",
                              {"success": False, "reason": "missing_compliance_verdict",
                               "account": self.account})
        if (compliance.get("verdict") != "approve"
                or compliance.get("decision_id") != decision_id):
            return self._emit(msg, "execution_trader", "ExecutionReport",
                              {"success": False, "reason": "compliance_veto",
                               "account": self.account})

        # Fail closed: an unintended order is worse than no order. Without a
        # readable PM plan there is nothing to execute, so the gateway is not
        # called at all. A dangling blackboard id is the same failure (the plan
        # content is unavailable), not a reason to fall back to a default order.
        plan_id = blackboard.get(self.conn, msg["trade_date"], "portfolio_plan")
        row = None
        if plan_id:
            row = self.conn.execute(
                "SELECT payload_json FROM agent_artifacts WHERE artifact_id=?", (plan_id,)
            ).fetchone()
        if row is None:
            return self._emit(msg, "execution_trader", "ExecutionReport",
                              {"success": False, "reason": "missing_portfolio_plan",
                               "account": self.account})
        payload = json.loads(row["payload_json"])
        target = _plan_target(payload)
        if target is None:
            # A partial plan must not be merged over defaults: "side" missing
            # would become BUY and a typo'd symbol would become 600000, i.e.
            # an unintended order produced by an incomplete plan.
            return self._emit(msg, "execution_trader", "ExecutionReport",
                              {"success": False, "reason": "incomplete_portfolio_plan",
                               "account": self.account})
        symbol, side, requested = target
        # ``requested`` is a ceiling, not an exemption: an explicit quantity
        # still goes through the §2.1 caps, and a BUY needs a price either way.
        price = sizer.resolve_price(
            self.market_conn, symbol, msg["trade_date"],
            payload.get("price"), payload.get("limit_price"))
        if not self.shadow:
            # Live fills at *today's* price, not the T-1 close the band is
            # computed from. No bar price -> keep the resolved price and let
            # the live gate below deny ``no_today_quote``; never fall back to
            # a non-today price for a live order.
            live = pretrade.live_price(
                self.bars_conn, symbol, msg["trade_date"],
                now_fn=self.now_fn)
            if live is not None:
                price = live
        # P2: the org knows the price here, so the exchange rules the pending-
        # order path enforces can be applied before anything is sized. A
        # failure places no order and never touches the gateway.
        # ``today=trade_date``: the ST verdict is a function of the inputs, not
        # of the wall clock (the stored name is treated as current for the
        # trade date -- a bounded lookahead for replays, never a silent pass).
        # Pass a real ``date``: ``st_filter`` compares dates, so a raw string
        # would raise TypeError inside the point-in-time lookup. If the trade
        # date cannot be parsed, hand the raw value over -- ``check`` turns it
        # into ``st_unknown`` (fail closed) instead of crashing execution.
        decision_day = _as_date(msg["trade_date"])
        trade_ok, trade_code, trade_detail = pretrade.check(
            self.market_conn, symbol, side, price, msg["trade_date"],
            today=decision_day if decision_day is not None
            else msg["trade_date"],
            # Live must not fill on yesterday's daily bar (a same-day minute
            # bar may stand in); shadow only records.
            require_today_quote=not self.shadow,
            bars_conn=self.bars_conn, now_fn=self.now_fn)
        if not trade_ok:
            return self._emit(msg, "execution_trader", "ExecutionReport",
                              {"success": False,
                               "reason": f"pretrade:{trade_code}",
                               "detail": trade_detail,
                               "account": self.account})
        quantity, why = sizer.size_order_with_reason(
            self.conn, self.market_conn, account="agent_paper",
            symbol=symbol, side=side, price=price,
            confidence=payload.get("confidence"),
            trade_date=msg["trade_date"], requested_qty=requested)
        if quantity <= 0:
            # An unintended order is worse than no order.
            return self._emit(msg, "execution_trader", "ExecutionReport",
                              {"success": False,
                               "reason": f"zero_size:{why}",
                               "account": self.account})
        metrics = sizer.account_metrics(
            self.conn, self.market_conn, "agent_paper")
        gate_ok, _gate_detail, gate_reason = self._risk_gate(
            metrics, {**payload, "side": side, "symbol": symbol,
                      "quantity": quantity, "price": price},
            symbol, msg["trade_date"])
        if not gate_ok:
            return self._emit(msg, "execution_trader", "ExecutionReport",
                              {"success": False, "reason": gate_reason,
                               "account": self.account})
        # P2: the intent carries the exact price the pretrade band check
        # approved and is a LIMIT order, so the broker cannot fill at a
        # different number. Unconditional (independent of shadow): the
        # ShadowBroker never fills, so it simply records the bound price.
        intent_kwargs = {"decision_id": decision_id, "account": "agent_paper",
                         "symbol": symbol, "side": side, "quantity": quantity,
                         "snapshot_id": self.snapshot_id,
                         "order_type": "LIMIT", "limit_price": price}
        result = gateway_adapter.submit_signal(
            self.conn,
            intent_kwargs=intent_kwargs,
            shadow=self.shadow,
            portfolio_loader=self.portfolio_loader or (lambda account: None),
            market_conn=self.market_conn,
            # Live only: a stale feed must reject before the gateway. Shadow
            # keeps the old behavior so tests/records can still exercise the
            # path without a live minute feed.
            required_sources=({"minute_bars": 900, "daemon_signal": 900}
                              if not self.shadow else None),
            # Same per-evaluation clock as the pretrade gate: the gateway's
            # PIT snapshot freshness and expiry read it, so an injected test
            # clock stays coherent through the whole order path.
            now_fn=self.now_fn,
        )
        return self._emit(msg, "execution_trader", "ExecutionReport",
                          {"success": result.success, "reason": result.reason,
                           "account": self.account})

    def settlement_officer(self, msg):
        # Settle the agent account first: ``write_snapshot`` values NAV from
        # ``SUM(market_value)``, which is still the fill price until the
        # positions are marked to market.  Maintenance is idempotent and fails
        # closed (``{"error": ...}``), so an unusable market schema can never
        # partially write positions or block the snapshot -- but a failed
        # maintenance makes the reconciliation ``ok=false`` (the NAV was taken
        # from stale market values) and the reason is surfaced.
        maintenance = position_maintenance.maintain(
            self.market_conn, msg["trade_date"], account=self.account)
        nav = write_snapshot(self.market_conn, msg["trade_date"],
                             account=self.account)
        flags = [k for k in ("holding_days_unavailable", "available_unavailable")
                 if k in maintenance]
        payload = {"nav": nav["total_value"], "ok": True,
                   "maintenance": maintenance,
                   "maintenance_ok": "error" not in maintenance and not flags,
                   "maintenance_flags": flags}
        if "error" in maintenance:
            payload["ok"] = False
            payload["maintenance_error"] = maintenance["error"]
        return self._emit(msg, "settlement_officer", "Reconciliation", payload)

    def ops_governor(self, msg):
        return self._emit(msg, "ops_governor", "DailyReport",
                          {"ok": True, "trade_date": msg["trade_date"]})

    def handlers(self):
        return {
            "data_steward": self.data_steward,
            "portfolio_manager": self.portfolio_manager,
            "challenger": self.challenger,
            "risk_officer": self.risk_officer,
            "compliance_officer": self.compliance_officer,
            "execution_trader": self.execution_trader,
            "settlement_officer": self.settlement_officer,
            "ops_governor": self.ops_governor,
        }
