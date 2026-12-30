"""Real LLM proposals for the Wave 1 portfolio manager, behind a hard cost gate.

This module only *proposes*. It never builds an order, never imports the
OrderGateway, and never invents a default symbol/side/quantity: the proposal
schema carries no quantity, so execution fails closed on the incomplete-plan
gate until a sizing step exists (spec §4.4).

Contract with the daily sync:

* the model call is **preceded** by ``cost_governor.reserve``; a refused
  reservation returns ``budget_exhausted`` without any network call;
* after the call the reservation is settled with the client's reported
  ``last_usage`` when present, otherwise with the estimate (over-count is the
  safe direction for a hard cap);
* every failure -- refused budget, schema-invalid, transport error, dropped
  proposals -- returns an ``abstain`` dict instead of raising, so the sync can
  record the failure and finish.
"""
from __future__ import annotations

import json
import sqlite3
import sys
from datetime import date as _date
from pathlib import Path
from typing import Any, Callable

from src.agent import cost_governor, risk_state

AGENT_ID = "portfolio_manager"
TASK = "agent_pm"
EST_IN = 5000
EST_OUT = 1200
MAX_CANDIDATES = 10

SIDES = ("BUY", "SELL")
HORIZONS = ("T+1", "T+5")

# ``validate_structured`` (the chat_structured gate) only understands this
# JSON-Schema subset; do not add ``maxItems``/``minLength`` here.
PROPOSAL_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "proposals": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "symbol": {"type": "string"},
                    "side": {"type": "string", "enum": list(SIDES)},
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                    "hypothesis": {"type": "string"},
                    "horizon": {"type": "string", "enum": list(HORIZONS)},
                },
                "required": ["symbol", "side", "confidence", "hypothesis",
                             "horizon"],
            },
        }
    },
    "required": ["proposals"],
}

# ``deepseek-flash`` reports json_schema as unsupported, so ``chat_structured``
# falls back to ``json_object`` and the schema is NOT sent on the wire. The
# prompt must therefore carry the output skeleton itself. Enums are derived
# from the same constants as ``PROPOSAL_SCHEMA`` so the two cannot drift.
SCHEMA_SKELETON = (
    '{"proposals":[{"symbol":str,"side":'
    + "|".join(f'"{value}"' for value in SIDES)
    + ',"confidence":0..1,"hypothesis":str,"horizon":'
    + "|".join(f'"{value}"' for value in HORIZONS)
    + "}]}"
)

SYSTEM_PROMPT = (
    "You are the portfolio manager of a paper-trading A-share desk. "
    "Propose at most {max_proposals} trades from the supplied context. "
    "You only propose; you have no order tools and cannot execute or size "
    "orders. Return JSON in exactly this shape:\n"
    + SCHEMA_SKELETON
)


def _system_prompt(max_proposals: int) -> str:
    # A plain ``str.format`` would treat the JSON skeleton's braces as fields.
    return SYSTEM_PROMPT.replace("{max_proposals}", str(int(max_proposals)))


def _abstain(reason: str) -> dict:
    return {"abstain": True, "reason": reason, "proposals": []}


def _columns(conn: sqlite3.Connection | None, table: str) -> set[str]:
    if conn is None:
        return set()
    try:
        return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
    except sqlite3.Error:
        return set()


def _cash(market_conn, account: str) -> float | None:
    cols = _columns(market_conn, "sim_portfolios")
    if not {"name", "cash"} <= cols:
        return None
    try:
        row = market_conn.execute(
            "SELECT cash FROM sim_portfolios WHERE name=?", (account,)).fetchone()
    except sqlite3.Error:
        return None
    return float(row[0]) if row is not None and row[0] is not None else None


def _positions(market_conn, account: str) -> list[dict]:
    pcols = _columns(market_conn, "sim_portfolios")
    if not {"id", "name"} <= pcols:
        return []
    try:
        row = market_conn.execute(
            "SELECT id FROM sim_portfolios WHERE name=?", (account,)).fetchone()
        if row is None:
            return []
        pid = int(row[0])
        cols = _columns(market_conn, "sim_positions")
        if not {"portfolio_id", "symbol"} <= cols:
            return []
        qty = "COALESCE(total_qty,0)" if "total_qty" in cols else "0"
        avail = "COALESCE(available_qty,0)" if "available_qty" in cols else qty
        rows = market_conn.execute(
            f"SELECT symbol, {qty} AS total_qty, {avail} AS available_qty"
            f" FROM sim_positions WHERE portfolio_id=? AND {qty} > 0"
            " ORDER BY symbol LIMIT ?", (pid, MAX_CANDIDATES)).fetchall()
    except sqlite3.Error:
        return []
    return [{"symbol": str(r[0]), "qty": int(r[1]), "available": int(r[2])}
            for r in rows]


def _candidates(market_conn,
                universe_filter: Callable[[str], bool] | None = None) -> list[dict]:
    """Most liquid symbols on the latest ``stock_daily`` date (no news feed).

    ``universe_filter`` (optional) drops symbols *before* the top-N cut -- the
    live run uses it to keep only codes with a same-day minute bar, so the
    model is never handed a symbol the pretrade gate would refuse anyway.
    """
    cols = _columns(market_conn, "stock_daily")
    if not {"code", "date"} <= cols:
        return []
    try:
        latest = market_conn.execute("SELECT MAX(date) FROM stock_daily").fetchone()
        if latest is None or not latest[0]:
            return []
        selected = ["code"]
        for optional in ("close", "change_pct"):
            if optional in cols:
                selected.append(optional)
        order = "amount" if "amount" in cols else "code"
        # No SQL LIMIT: a filtered universe may need rows beyond the first N.
        rows = market_conn.execute(
            f"SELECT {','.join(selected)} FROM stock_daily WHERE date=?"
            f" ORDER BY {order} DESC",
            (latest[0],)).fetchall()
    except sqlite3.Error:
        return []
    out = []
    for row in rows:
        symbol = str(row[0])
        if universe_filter is not None and not universe_filter(symbol):
            continue
        item = {"symbol": symbol}
        for name, value in zip(selected[1:], row[1:]):
            if value is not None:
                item[name] = float(value)
        out.append(item)
        if len(out) >= MAX_CANDIDATES:
            break
    return out


# --------------------------------------------------- screener candidates ----
#
# The screener (``src/selection``) writes ``logs/selection/<as_of>.json`` and a
# ``latest.json`` alias. The sidecar's ``--selection-advisory`` reads the newest
# dated file at or before the trade date and hands its top rows to the PM.
# Only ``selection/`` is read; nothing here ever writes to that directory.

SELECTION_DIRNAME = "selection"
_SELECTION_REASON_LIMIT = 5


def _default_selection_root() -> Path:
    """The ``logs`` root that contains ``selection/`` (repo-root, call time).

    Resolved from this module's location rather than the process CWD so a
    sidecar launched from any directory still finds the screener output.
    """
    return Path(__file__).resolve().parents[2] / "logs"


def _selection_reasons(row: dict) -> list[str]:
    """Human-readable explanation strings for one screened row.

    The screener's canonical field is ``terms`` (factor / value / z /
    contribution); an explicit ``reasons`` list wins when present. Only the
    first few contributions are kept so the PM prompt stays bounded.
    """
    reasons: list[str] = []
    raw = row.get("reasons")
    if isinstance(raw, list):
        reasons = [str(item) for item in raw
                   if isinstance(item, (str, int, float))
                   and not isinstance(item, bool) and str(item).strip()]
    if not reasons:
        terms = row.get("terms")
        if isinstance(terms, list):
            for term in terms:
                if not isinstance(term, dict):
                    continue
                factor = term.get("factor")
                if not isinstance(factor, str) or not factor:
                    continue
                contribution = term.get("contribution")
                if isinstance(contribution, (int, float)) \
                        and not isinstance(contribution, bool):
                    reasons.append(f"{factor} {float(contribution):+.4f}")
                else:
                    reasons.append(factor)
                if len(reasons) >= _SELECTION_REASON_LIMIT:
                    break
    return reasons[:_SELECTION_REASON_LIMIT]


def _selection_row(row) -> dict | None:
    """Map one screener row to the PM candidate shape, or ``None`` if unusable."""
    if not isinstance(row, dict):
        return None
    symbol = row.get("symbol")
    if not isinstance(symbol, str) or not symbol.strip():
        return None
    item: dict = {"symbol": symbol.strip()}
    for key in ("close", "change_pct", "score"):
        value = row.get(key)
        item[key] = (float(value)
                     if isinstance(value, (int, float))
                     and not isinstance(value, bool) else None)
    item["reasons"] = _selection_reasons(row)
    return item


def _trading_day_lag(file_day: _date, trade_day: _date, calendar) -> int | None:
    """Trading days strictly after ``file_day`` up to ``trade_day``.

    ``None`` means freshness cannot be judged (no usable calendar), which the
    caller reports as a fallback instead of silently accepting the file.
    """
    if file_day >= trade_day:
        return 0
    if calendar is None:
        try:
            from src.utils.calendar import TradingCalendar
            calendar = TradingCalendar()
            calendar.load()
        except Exception:  # noqa: BLE001 - advisory cannot fail the sync
            return None
    try:
        if hasattr(calendar, "trading_days_between"):
            days = calendar.trading_days_between(file_day, trade_day)
            return sum(1 for day in days if day > file_day)
        count = calendar.trading_days_count(file_day, trade_day)
        return max(0, int(count) - 1)
    except Exception:  # noqa: BLE001 - an unreadable calendar is a fallback
        return None


def load_selection_for(trade_date: str, *, root: str | None = None,
                       max_stale_days: int = 1,
                       calendar=None
                       ) -> tuple[list[dict] | None, str | None]:
    """The newest screener rows at/before ``trade_date``, or a fallback reason.

    Reads ``<root>/selection/<YYYY-MM-DD>.json`` (``root`` defaults to the
    repo's ``logs`` directory; ``latest.json`` is skipped by the date-stem
    parse). The newest dated file at or before the trade date wins; it is
    rejected when more than ``max_stale_days`` trading days old. Every failure
    is a ``(None, reason)`` pair -- never an exception -- because the sidecar
    must degrade to its liquidity candidates instead of failing the sync.

    Reasons: ``selection_missing`` (no directory / no file at/before the
    date), ``selection_invalid`` (unparsable or wrong shape),
    ``selection_not_ok`` (the screener reported ``ok=false``),
    ``selection_empty`` (no usable row), ``selection_stale``,
    ``selection_calendar_unavailable``, ``selection_unreadable`` (I/O),
    ``selection_invalid_date`` (the trade date itself is unreadable).

    The returned rows are capped at ``MAX_CANDIDATES`` and shaped
    ``{symbol, close, change_pct, score, reasons}``.
    """
    try:
        day = _date.fromisoformat(str(trade_date))
    except (TypeError, ValueError):
        return None, "selection_invalid_date"
    base = Path(root) if root is not None else _default_selection_root()
    selection_dir = base / SELECTION_DIRNAME
    if not selection_dir.is_dir():
        return None, "selection_missing"
    dated: list[tuple[_date, Path]] = []
    try:
        for path in selection_dir.glob("*.json"):
            try:
                file_day = _date.fromisoformat(path.stem)
            except ValueError:
                continue  # ``latest.json`` and any non-dated sidecar
            if file_day <= day:
                dated.append((file_day, path))
    except OSError:
        return None, "selection_unreadable"
    if not dated:
        return None, "selection_missing"
    file_day, path = max(dated, key=lambda pair: pair[0])
    lag = _trading_day_lag(file_day, day, calendar)
    if lag is None:
        return None, "selection_calendar_unavailable"
    if lag > max(0, int(max_stale_days)):
        return None, "selection_stale"
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        return None, "selection_unreadable"
    try:
        payload = json.loads(raw)
    except ValueError:
        return None, "selection_invalid"
    if not isinstance(payload, dict):
        return None, "selection_invalid"
    if payload.get("ok") is False:
        return None, "selection_not_ok"
    rows = payload.get("rows")
    if not isinstance(rows, list):
        return None, "selection_invalid"
    mapped: list[dict] = []
    for row in rows:
        item = _selection_row(row)
        if item is not None:
            mapped.append(item)
        if len(mapped) >= MAX_CANDIDATES:
            break
    if not mapped:
        return None, "selection_empty"
    return mapped, None


def _risk(conn: sqlite3.Connection, account: str) -> str:
    try:
        return risk_state.get_state(conn, account).value
    except (sqlite3.Error, ValueError):
        return "UNKNOWN"


def _build_context(conn, market_conn, trade_date: str, account: str,
                   max_proposals: int,
                   universe_filter: Callable[[str], bool] | None = None,
                   screened: list[dict] | None = None) -> dict:
    """The PM's market context.

    ``screened`` (the ``--selection-advisory`` rows) **replaces** the liquidity
    candidate list -- never appends to it: two candidate sets in one prompt
    would let the model mix them. ``None`` (or empty) keeps the exact
    pre-advisory dict, key order included.
    """
    if not screened:
        return {
            "trade_date": trade_date,
            "account": account,
            "risk_state": _risk(conn, account),
            "cash": _cash(market_conn, account),
            "positions": _positions(market_conn, account),
            "candidates": _candidates(market_conn, universe_filter),
            "max_proposals": int(max_proposals),
        }
    rows = list(screened)[:MAX_CANDIDATES]
    return {
        "trade_date": trade_date,
        "account": account,
        "risk_state": _risk(conn, account),
        "cash": _cash(market_conn, account),
        "positions": _positions(market_conn, account),
        "candidates": rows,
        # The explanation the flat candidate rows drop; this is the "why".
        "screened_candidates": [
            {"symbol": row["symbol"], "score": row.get("score"),
             "reasons": list(row.get("reasons") or [])}
            for row in rows
        ],
        "max_proposals": int(max_proposals),
    }


def _valid_proposal(raw) -> dict | None:
    """Return a normalised proposal or ``None`` if it breaks the contract."""
    if not isinstance(raw, dict):
        return None
    symbol = raw.get("symbol")
    side = raw.get("side")
    confidence = raw.get("confidence")
    horizon = raw.get("horizon")
    if not isinstance(symbol, str) or not symbol.strip():
        return None
    if side not in SIDES:
        return None
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
        return None
    if not 0 <= float(confidence) <= 1:
        return None
    if not isinstance(horizon, str) or horizon.strip() not in HORIZONS:
        return None
    hypothesis = raw.get("hypothesis")
    return {
        "symbol": symbol.strip(),
        "side": side,
        "confidence": float(confidence),
        "hypothesis": hypothesis if isinstance(hypothesis, str) else "",
        "horizon": horizon.strip(),
    }


def _actual_usage(client) -> tuple[int, int] | None:
    usage = getattr(client, "last_usage", None)
    if not isinstance(usage, dict):
        return None
    pair = (usage.get("prompt_tokens", usage.get("input_tokens")),
            usage.get("completion_tokens", usage.get("output_tokens")))
    if any(isinstance(v, bool) or not isinstance(v, int) or v < 0 for v in pair):
        return None
    return pair


def _settle(conn, reservation_id: int, actual: tuple[int, int] | None) -> None:
    actual_in, actual_out = actual or (EST_IN, EST_OUT)
    try:
        cost_governor.settle(conn, reservation_id, actual_in, actual_out)
    except Exception as exc:  # never raise into the sync; the estimate remains
        print(f"[llm_proposal] settle failed for reservation {reservation_id}: "
              f"{type(exc).__name__}: {exc}", file=sys.stderr)


def _default_client(account: str):
    from src.agent.llm_client import LLMClient
    return LLMClient(task=TASK, account=account)


def propose_from_llm(conn: sqlite3.Connection, market_conn: sqlite3.Connection,
                     *, trade_date: str, account: str, llm_client=None,
                     day: str | None = None,
                     max_proposals: int = 5,
                     universe_filter: Callable[[str], bool] | None = None,
                     screened: list[dict] | None = None,
                     allowed_symbols: set[str] | None = None) -> dict:
    """Ask the model for up to ``max_proposals`` trades, or abstain.

    Never raises: an abstain dict is the failure channel the caller writes into
    a ``DecisionProposal`` artifact. ``universe_filter`` restricts the candidate
    list before the top-N cut (the live run keeps only intraday-covered codes);
    an empty filtered list simply leaves ``candidates: []`` -- a model reply
    with no proposals then abstains through the existing path.

    ``screened`` replaces the liquidity candidates in the prompt (see
    ``_build_context``). ``allowed_symbols`` is the **hard** counterpart: every
    proposal whose symbol is outside the set is dropped, and a reply with no
    surviving proposal abstains with ``selection_out_of_set``. The prompt also
    asks the model to stay inside the set, but that sentence is persuasion --
    this filter is what actually enforces it.
    """
    day = day or trade_date
    max_proposals = max(1, int(max_proposals))
    try:
        context = _build_context(conn, market_conn, trade_date, account,
                                 max_proposals, universe_filter, screened)
    except Exception as exc:
        print(f"[llm_proposal] context build failed: {type(exc).__name__}: {exc}",
              file=sys.stderr)
        return _abstain("context_error")

    try:
        reservation = cost_governor.reserve(
            conn, day, AGENT_ID, est_in=EST_IN, est_out=EST_OUT)
    except Exception as exc:
        print(f"[llm_proposal] budget gate failed: {type(exc).__name__}: {exc}",
              file=sys.stderr)
        return _abstain("budget_unavailable")
    if reservation is None:
        return _abstain("budget_exhausted")

    prompt = ("Market context (JSON):\n"
              + json.dumps(context, ensure_ascii=False, sort_keys=True))
    if screened:
        # Sent as well as enforced below: the model should know why the list is
        # short, but the post-parse filter is the actual boundary.
        prompt += "\n候选已由选股引擎筛选；只能从 candidates 中选 symbol。"
    try:
        client = llm_client if llm_client is not None else _default_client(account)
        envelope = client.chat_structured(
            prompt,
            PROPOSAL_SCHEMA,
            schema_name="agent_pm_proposals",
            system=_system_prompt(max_proposals),
            task=TASK,
            max_tokens=EST_OUT,
            # One attempt: a schema-invalid reply abstains instead of paying for
            # a second call, and ``last_usage`` then is exactly this call's usage.
            retry=0,
        )
    except Exception as exc:
        print(f"[llm_proposal] model call failed: {type(exc).__name__}: {exc}",
              file=sys.stderr)
        _settle(conn, reservation, None)
        return _abstain("llm_unavailable")

    _settle(conn, reservation, _actual_usage(client))

    if not isinstance(envelope, dict) or not envelope.get("ok"):
        return _abstain("llm_schema_invalid")
    parsed = envelope.get("parsed")
    raw_proposals = parsed.get("proposals") if isinstance(parsed, dict) else None
    if not isinstance(raw_proposals, list):
        return _abstain("llm_schema_invalid")

    proposals = []
    out_of_set = 0
    for raw in raw_proposals:
        proposal = _valid_proposal(raw)
        if proposal is not None:
            if allowed_symbols is not None \
                    and proposal["symbol"] not in allowed_symbols:
                out_of_set += 1
                continue
            proposals.append(proposal)
        if len(proposals) >= max_proposals:
            break
    if not proposals:
        # A valid reply that only names symbols outside the screened set is a
        # selection refusal, not a schema failure -- the distinction is what
        # makes "the screen really bit" observable in the sync summary.
        return _abstain("selection_out_of_set" if out_of_set
                        else "llm_schema_invalid")
    return {"abstain": False, "reason": "", "proposals": proposals}
