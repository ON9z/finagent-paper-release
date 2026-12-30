"""Wave 2 agents: deterministic macro, event and learning services.

All three are **read-only on the market DB** and **deterministic** -- no LLM,
no network. They publish immutable artifacts on the blackboard (macro/event)
or drive the outcome -> lesson loop on the control DB (learning).

Missing optional sources are never fatal: the agent writes an artifact with an
explicit ``note`` instead of inventing a view.

* ``macro_analyst`` reads the last 21 closes of an index (000300, else the most
  recently updated index) and classifies ``risk_on`` / ``risk_off`` / ``neutral``
  with the spec's thresholds. No index data => ``regime="unknown"``, confidence 0.
* ``event_analyst`` introspects ``sqlite_master`` and reads whichever of
  ``announcements`` / ``apocdata_announcements`` / ``zzshare_semantic`` /
  ``limitup_pool_mairui`` exists. No source => ``events=[]`` plus
  ``note="no_event_source"``.
* ``learning_officer`` turns each shadow ``DecisionProposed`` into a
  counterfactual ``OutcomeAttributed(simulated=true)`` using the decision-date
  close and the next trading day's close, then a **candidate** lesson via
  ``lesson_builder.build_lesson_from_outcome``. It also scores due
  ``Prediction`` events (``PredictionScored``) and reports Brier score plus
  confidence-bucket hit rates in ``predictions``. It never places an order and
  never touches ``sim_*``. It is idempotent per ``(decision_id, exit_date)``,
  per lesson key, and per ``prediction_id``, so a retried turn cannot duplicate
  outcomes, lessons or scores.

The learning officer derives the decision date from the event's UTC ``ts``.
Beijing-session decisions (09:30-15:00 CST) share the UTC date, so this is the
trading date; it is documented rather than guessed from the wall clock.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date as _date
from statistics import pstdev

from src.agent import artifacts, blackboard, lesson_builder
from src.agent.decision_ledger import append_event, utc_now
from src.agent.proposal_builder import HORIZON_MAX, HORIZON_MIN
from src.agent.turn_contract import validate_output

INDEX_CODE = "000300"
MACRO_CLOSES = 21            # 21 closes -> 20 daily returns
RISK_ON_RET20 = 0.03
RISK_ON_VOL20 = 0.015
RISK_OFF_RET20 = -0.03
MAX_EVENTS = 200
MAX_WATCHLIST = 20

# --- event source discovery -------------------------------------------------
# Each entry is (source label, ordered table candidates). Table names in this
# project have drifted before ("announcements" vs "apocdata_announcements"), so
# we introspect rather than assume.
_EVENT_SOURCES = (
    ("announcement", ("apocdata_announcements", "announcements")),
    ("zzshare_semantic", ("zzshare_semantic",)),
)
_LIMITUP_TABLES = ("limitup_pool_mairui", "limitup_pool_daily")

_DATE_COLS = ("ann_date", "trade_date", "date", "publish_date", "ts",
              "update_time", "publish_time")
_SYMBOL_COLS = ("symbol", "code", "dm", "stock_code", "symbol_code", "ts_code")
_TYPE_COLS = ("category", "type", "event_type", "reason")
# ``sentiment_ai`` outranks ``sentiment``: on the production
# ``apocdata_announcements`` table ``sentiment`` is an uninformative
# ``'True'``/``''`` flag while ``sentiment_ai`` holds 利好/利空/中性.
_POLARITY_COLS = ("polarity", "sentiment_ai", "sentiment")
_IMPORTANCE_COLS = ("importance", "score", "impact_score")
_TITLE_COLS = ("title", "summary", "note", "content")

_POSITIVE_VALUES = frozenset({
    "positive", "pos", "bullish", "up", "利好", "正面", "积极", "看多",
})
_NEGATIVE_VALUES = frozenset({
    "negative", "neg", "bearish", "down", "利空", "负面", "消极", "看空",
})
_NEUTRAL_VALUES = frozenset({"neutral", "none", "flat", "中性"})

_POSITIVE_WORDS = ("增持", "回购", "中标", "预增", "利好", "签署", "获批", "分红",
                   "扭亏", "超预期", "股权激励", "订单", "合作")
_NEGATIVE_WORDS = ("减持", "亏损", "预亏", "立案", "处罚", "退市", "风险警示",
                   "冻结", "终止", "下调", "违约", "诉讼", "警示函", "问询函")

_POLARITY_SCORE = {"positive": 1.0, "negative": -1.0, "neutral": 0.0}


# --------------------------------------------------------------- sqlite ----

def _table_exists(conn: sqlite3.Connection, table: str) -> bool:
    try:
        row = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (table,)).fetchone()
    except sqlite3.OperationalError:
        return False
    return row is not None


def _columns(conn: sqlite3.Connection, table: str) -> list[str]:
    try:
        return [str(r[1]) for r in conn.execute(
            'PRAGMA table_info("%s")' % table.replace('"', '""'))]
    except sqlite3.OperationalError:
        return []


def _pick(cols: list[str], candidates: tuple[str, ...]) -> str | None:
    present = set(cols)
    for name in candidates:
        if name in present:
            return name
    return None


def _rows_on_date(conn: sqlite3.Connection, table: str, cols: list[str],
                  date_col: str, trade_date: str, limit: int) -> list[dict]:
    unique = list(dict.fromkeys(cols))
    select = ", ".join('"%s"' % c.replace('"', '""') for c in unique)
    sql = ('SELECT %s FROM "%s" WHERE substr(CAST("%s" AS TEXT),1,10)=? LIMIT ?'
           % (select, table.replace('"', '""'), date_col.replace('"', '""')))
    rows = conn.execute(sql, (trade_date, limit)).fetchall()
    return [dict(zip(unique, row)) for row in rows]


# ---------------------------------------------------------- macro analyst ---

def _index_series(conn: sqlite3.Connection, code: str, trade_date: str,
                  limit: int = MACRO_CLOSES) -> list[tuple[str, float]]:
    try:
        rows = conn.execute(
            "SELECT date, close FROM index_daily"
            " WHERE code=? AND date<=? AND close IS NOT NULL AND close>0"
            " ORDER BY date DESC LIMIT ?", (code, trade_date, limit)).fetchall()
    except sqlite3.OperationalError:
        return []
    return [(str(r[0]), float(r[1])) for r in reversed(rows)]


def _fallback_index(conn: sqlite3.Connection, trade_date: str) -> str | None:
    """The most recently updated index that has at least two closes."""
    try:
        row = conn.execute(
            "SELECT code FROM index_daily"
            " WHERE date<=? AND close IS NOT NULL AND close>0"
            " GROUP BY code HAVING COUNT(*)>=2"
            " ORDER BY MAX(date) DESC, code ASC LIMIT 1", (trade_date,)).fetchone()
    except sqlite3.OperationalError:
        return None
    return str(row[0]) if row else None


def _macro_metrics(series: list[tuple[str, float]]) -> dict:
    closes = [c for _, c in series]
    returns = [closes[i] / closes[i - 1] - 1.0 for i in range(1, len(closes))]
    ret = closes[-1] / closes[0] - 1.0
    vol = pstdev(returns) if len(returns) >= 2 else 0.0
    return {
        "index": None,
        "last_date": series[-1][0],
        "last_close": closes[-1],
        "ret20": ret,
        "vol20": vol,
        "window_days": len(closes) - 1,
        "n_closes": len(closes),
    }


def _regime(ret: float, vol: float) -> tuple[str, float]:
    if ret > RISK_ON_RET20 and vol < RISK_ON_VOL20:
        return "risk_on", 0.7
    if ret < RISK_OFF_RET20:
        return "risk_off", 0.7
    return "neutral", 0.35


# ---------------------------------------------------------- event analyst ---

def _keyword_polarity(text: str) -> str:
    neg = any(w in text for w in _NEGATIVE_WORDS)
    pos = any(w in text for w in _POSITIVE_WORDS)
    if neg and not pos:
        return "negative"
    if pos and not neg:
        return "positive"
    return "neutral"


def _polarity(value, title: str) -> str:
    if isinstance(value, bool):
        return "positive" if value else "negative"
    if isinstance(value, (int, float)):
        if value > 0:
            return "positive"
        if value < 0:
            return "negative"
        return "neutral"
    text = str(value or "").strip().lower()
    if not text:
        # NULL/blank is "no label", not "neutral": production
        # apocdata_announcements leaves sentiment_ai NULL on ~89.5% of rows and
        # the title is the only signal. An explicit 中性 still means neutral.
        return _keyword_polarity(title)
    if text in _POSITIVE_VALUES:
        return "positive"
    if text in _NEGATIVE_VALUES:
        return "negative"
    if text in _NEUTRAL_VALUES:
        return "neutral"
    return _keyword_polarity(title)


def _importance(value) -> float:
    """Normalise an importance reading to ``[0, 1]``.

    Sources disagree on the scale; production ``apocdata_announcements`` uses
    1-5. Treating a 5 as ``5/100`` would make every announcement a rounding
    error next to a limit-up. Each range is monotone and documented:
    ``[0,1]`` as-is, ``(1,5]`` / 5, ``(5,100]`` / 100, above that capped at 1.
    """
    try:
        v = float(value)
    except (TypeError, ValueError):
        return 0.5
    if v != v:                      # NaN
        return 0.5
    if v < 0:
        return 0.0
    if v <= 1.0:
        return v
    if v <= 5.0:
        return v / 5.0
    if v <= 100.0:
        return v / 100.0
    return 1.0


def _generic_events(conn: sqlite3.Connection, table: str, trade_date: str,
                    default_type: str) -> tuple[list[dict], str]:
    """Read one generic event table. Returns ``(events, skip_reason)``.

    A present table with an unrecognised schema is skipped with a reason, not
    reported as "no events": "cannot read" must not look like "nothing happened".
    """
    cols = _columns(conn, table)
    date_col = _pick(cols, _DATE_COLS)
    symbol_col = _pick(cols, _SYMBOL_COLS)
    if not date_col or not symbol_col:
        return [], f"{table}:missing_date_or_symbol"
    type_col = _pick(cols, _TYPE_COLS)
    polarity_col = _pick(cols, _POLARITY_COLS)
    importance_col = _pick(cols, _IMPORTANCE_COLS)
    title_col = _pick(cols, _TITLE_COLS)
    wanted = [symbol_col, date_col, type_col, polarity_col, importance_col, title_col]
    events: list[dict] = []
    for row in _rows_on_date(conn, table, [c for c in wanted if c], date_col,
                             trade_date, MAX_EVENTS):
        symbol = str(row.get(symbol_col) or "").strip()
        if not symbol:
            continue
        title = str(row.get(title_col) or "") if title_col else ""
        polarity = (_polarity(row.get(polarity_col), title)
                    if polarity_col else _keyword_polarity(title))
        if type_col:
            event_type = str(row.get(type_col) or "").strip() or default_type
        else:
            event_type = default_type
        events.append({
            "symbol": symbol,
            "type": event_type,
            "polarity": polarity,
            "importance": _importance(row.get(importance_col) if importance_col else None),
            "source": table,
            "ts": str(row.get(date_col)),
        })
    return events, ""


def _limitup_events(conn: sqlite3.Connection, table: str,
                    trade_date: str) -> tuple[list[dict], str]:
    cols = _columns(conn, table)
    date_col = _pick(cols, ("trade_date", "date"))
    symbol_col = _pick(cols, ("dm", "symbol", "code", "stock_code"))
    if not date_col or not symbol_col:
        return [], f"{table}:missing_date_or_symbol"
    boards_col = _pick(cols, ("lbc", "boards"))
    wanted = [c for c in (symbol_col, date_col, boards_col) if c]
    events: list[dict] = []
    for row in _rows_on_date(conn, table, wanted, date_col, trade_date, MAX_EVENTS):
        symbol = str(row.get(symbol_col) or "").strip()
        if not symbol:
            continue
        try:
            boards = int(row.get(boards_col) or 1) if boards_col else 1
        except (TypeError, ValueError):
            boards = 1
        importance = min(1.0, 0.6 + 0.08 * max(0, min(boards, 4)))
        events.append({
            "symbol": symbol,
            "type": "limit_up",
            "polarity": "positive",
            "importance": importance,
            "source": table,
            "ts": str(row.get(date_col)),
        })
    return events, ""


def _table_max_date(conn: sqlite3.Connection, table: str) -> str | None:
    """The table's own latest date (ISO-10), or None when it has none."""
    cols = _columns(conn, table)
    date_col = _pick(cols, _DATE_COLS)
    if not date_col:
        return None
    try:
        row = conn.execute(f'SELECT MAX({date_col}) FROM "{table}"').fetchone()
    except sqlite3.Error:
        return None
    return str(row[0])[:10] if row and row[0] else None


def _pick_fresh_table(conn: sqlite3.Connection, tables, trade_date: str) -> str | None:
    """Prefer the table whose latest date is closest to ``trade_date``.

    A legacy table that stopped updating must not shadow a live one: the first
    existing table used to win, so a stale ``limitup_pool_mairui`` (last
    2026-12-01) would hide ``limitup_pool_daily`` (today) from the event
    analyst. Tables without a usable date, or whose latest date is after the
    trade date, are not preferred.
    """
    try:
        target = _date.fromisoformat(trade_date)
    except ValueError:
        target = None
    best: tuple[str, int] | None = None
    fallback: str | None = None
    for table in tables:
        if not _table_exists(conn, table):
            continue
        if fallback is None:
            fallback = table
        latest = _table_max_date(conn, table)
        if target is None or latest is None:
            continue
        try:
            lag = (target - _date.fromisoformat(latest)).days
        except ValueError:
            continue
        if lag < 0:
            continue
        if best is None or lag < best[1]:
            best = (table, lag)
    return best[0] if best else fallback


def _event_digest(conn: sqlite3.Connection, trade_date: str) -> dict:
    events: list[dict] = []
    used: list[str] = []
    skipped: list[str] = []
    for _label, tables in _EVENT_SOURCES:
        table = _pick_fresh_table(conn, tables, trade_date)
        if table is None:
            continue
        used.append(table)
        found, skip = _generic_events(conn, table, trade_date, table)
        events.extend(found)
        if skip:
            skipped.append(skip)
    limitup_table = _pick_fresh_table(conn, _LIMITUP_TABLES, trade_date)
    if limitup_table is not None:
        used.append(limitup_table)
        found, skip = _limitup_events(conn, limitup_table, trade_date)
        events.extend(found)
        if skip:
            skipped.append(skip)

    if not used:
        note = "no_event_source"
    elif not events:
        note = "no_events_on_date"
        if skipped:
            note += ";skipped:" + ",".join(skipped)
    else:
        note = "sources:" + ",".join(used)
        if skipped:
            note += ";skipped:" + ",".join(skipped)

    # Deterministic order: strongest first; ties broken by stable fields.
    events.sort(key=lambda e: (-e["importance"], e["symbol"], e["type"],
                               e["source"], e["ts"]))
    events = events[:MAX_EVENTS]

    weight = sum(e["importance"] for e in events)
    sentiment = 0.0
    if weight > 0:
        sentiment = sum(e["importance"] * _POLARITY_SCORE[e["polarity"]]
                        for e in events) / weight
    best: dict[str, float] = {}
    for event in events:
        best[event["symbol"]] = max(best.get(event["symbol"], 0.0),
                                    event["importance"])
    watchlist = [s for s, _ in sorted(best.items(), key=lambda kv: (-kv[1], kv[0]))
                 ][:MAX_WATCHLIST]
    return {
        "events": events,
        "sentiment": round(sentiment, 4),
        "watchlist": watchlist,
        "note": note,
    }


# -------------------------------------------------------- learning officer ---

def _simulated_outcomes(conn: sqlite3.Connection, decision_id: str) -> list[dict]:
    try:
        rows = conn.execute(
            "SELECT payload_json FROM agent_events"
            " WHERE event_type='OutcomeAttributed' AND decision_id=?",
            (decision_id,)).fetchall()
    except sqlite3.OperationalError:
        return []
    out: list[dict] = []
    for row in rows:
        try:
            payload = json.loads(row[0])
        except (TypeError, ValueError):
            continue
        if isinstance(payload, dict) and payload.get("simulated") is True:
            out.append(payload)
    return out


def _lesson_exists(conn: sqlite3.Connection, decision_id: str, feature: str,
                   applies_to: str) -> bool:
    try:
        row = conn.execute(
            "SELECT 1 FROM agent_lessons WHERE decision_id=? AND feature=?"
            " AND applies_to=? LIMIT 1", (decision_id, feature, applies_to)).fetchone()
    except sqlite3.OperationalError:
        return False
    return row is not None


def _close_pair(market_conn: sqlite3.Connection, symbol: str,
                decision_date: str) -> tuple[float, str, float] | None:
    """Entry close and next-trading-day close from a single price table.

    ``stock_daily`` is preferred; ``stock_daily_qfq`` is the fallback. Both sides
    of a pair come from the same table so an adjusted and an unadjusted close are
    never mixed in one return.
    """
    for table in ("stock_daily", "stock_daily_qfq"):
        if not _table_exists(market_conn, table):
            continue
        try:
            entry = market_conn.execute(
                'SELECT close FROM "%s" WHERE code=? AND date=? AND close>0'
                % table, (symbol, decision_date)).fetchone()
            if entry is None:
                continue
            nxt = market_conn.execute(
                'SELECT date, close FROM "%s" WHERE code=? AND date>? AND close>0'
                ' ORDER BY date ASC LIMIT 1' % table,
                (symbol, decision_date)).fetchone()
        except sqlite3.OperationalError:
            continue
        if nxt is None:
            continue
        return float(entry[0]), str(nxt[0]), float(nxt[1])
    return None


def _decisions(conn: sqlite3.Connection) -> list[dict]:
    try:
        rows = conn.execute(
            "SELECT decision_id, ts, payload_json FROM agent_events"
            " WHERE event_type='DecisionProposed' AND decision_id IS NOT NULL"
            "   AND decision_id<>'' ORDER BY event_id").fetchall()
    except sqlite3.OperationalError:
        return []
    seen: set[str] = set()
    out: list[dict] = []
    for row in rows:
        decision_id = str(row[0])
        if decision_id in seen:
            continue
        try:
            payload = json.loads(row[2])
        except (TypeError, ValueError):
            continue
        if not isinstance(payload, dict):
            continue
        seen.add(decision_id)
        out.append({"decision_id": decision_id, "ts": str(row[1]),
                    "payload": payload})
    return out


def _count_simulated_outcomes(conn: sqlite3.Connection) -> int:
    try:
        rows = conn.execute(
            "SELECT payload_json FROM agent_events"
            " WHERE event_type='OutcomeAttributed'").fetchall()
    except sqlite3.OperationalError:
        return 0
    total = 0
    for row in rows:
        try:
            payload = json.loads(row[0])
        except (TypeError, ValueError):
            continue
        if isinstance(payload, dict) and payload.get("simulated") is True:
            total += 1
    return total


def _count_lessons(conn: sqlite3.Connection) -> int:
    try:
        return int(conn.execute("SELECT COUNT(*) FROM agent_lessons").fetchone()[0])
    except sqlite3.OperationalError:
        return 0


# Fixed confidence buckets for the calibration report: left-closed, right-open,
# with the last upper edge a hair above 1.0 so ``confidence == 1.0`` is counted.
_PREDICTION_BUCKETS = (0.0, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0001)


def _prediction_events(conn: sqlite3.Connection) -> list[tuple[str, str, dict]]:
    """Distinct ``Prediction`` events as ``(decision_id, prediction_id, payload)``.

    ``prediction_id = f"{decision_id}:h{horizon_days}"`` is the ledger-wide
    idempotency key. A prediction without a decision id can never be scored, so
    it is not part of the population the report talks about.
    """
    try:
        rows = conn.execute(
            "SELECT decision_id, payload_json FROM agent_events"
            " WHERE event_type='Prediction' AND decision_id IS NOT NULL"
            "   AND decision_id<>'' ORDER BY event_id").fetchall()
    except sqlite3.OperationalError:
        return []
    out: list[tuple[str, str, dict]] = []
    seen: set[str] = set()
    for row in rows:
        try:
            payload = json.loads(row[1])
        except (TypeError, ValueError):
            continue
        if not isinstance(payload, dict):
            continue
        decision_id = str(row[0])
        prediction_id = f"{decision_id}:h{payload.get('horizon_days')}"
        if prediction_id in seen:
            continue
        seen.add(prediction_id)
        out.append((decision_id, prediction_id, payload))
    return out


def _scored_predictions(conn: sqlite3.Connection) -> dict[str, dict]:
    """First ``PredictionScored`` payload per prediction_id (crash-retry safe)."""
    try:
        rows = conn.execute(
            "SELECT payload_json FROM agent_events"
            " WHERE event_type='PredictionScored' ORDER BY event_id").fetchall()
    except sqlite3.OperationalError:
        return {}
    out: dict[str, dict] = {}
    for row in rows:
        try:
            payload = json.loads(row[0])
        except (TypeError, ValueError):
            continue
        if isinstance(payload, dict) and payload.get("prediction_id"):
            out.setdefault(str(payload["prediction_id"]), payload)
    return out


def _prediction_fields(payload: dict) -> tuple[str, str, str, int] | None:
    """Validated ``(symbol, entry_date, direction, horizon)`` or ``None``."""
    symbol = payload.get("symbol")
    entry_date = payload.get("entry_date")
    direction = payload.get("direction")
    horizon = payload.get("horizon_days")
    if (not isinstance(symbol, str) or not symbol.strip()
            or not isinstance(entry_date, str) or not entry_date
            or direction not in ("up", "down")
            or isinstance(horizon, bool) or not isinstance(horizon, int)
            or not HORIZON_MIN <= horizon <= HORIZON_MAX):
        return None
    return symbol.strip(), entry_date, direction, horizon


def _prediction_valuation(
    market_conn: sqlite3.Connection, symbol: str, entry_date: str, horizon: int,
) -> tuple[str, float | None, str | None, float | None]:
    """Classify one prediction as ``scored`` / ``pending`` / ``unscorable``.

    Table preference mirrors ``_close_pair``: ``stock_daily`` first,
    ``stock_daily_qfq`` fallback, and both closes of a pair come from the same
    table so adjusted and unadjusted prices are never mixed.

    * ``("scored", entry_close, exit_date, exit_close)`` when the entry close and
      the ``horizon``-th subsequent close both exist in one table.
    * ``("unscorable", None, None, None)`` when no table has the entry close but
      at least one table has a close *after* ``entry_date`` for the symbol. The
      price region is loaded yet the entry date is missing (a non-trading
      suspension day, a gap, or a bad date), so waiting can never fix it.
    * ``("pending", None, None, None)`` otherwise: nothing at/after the entry
      date yet, or the entry close exists but the horizon has not elapsed.
    """
    entry_seen = False
    data_after_entry = False
    for table in ("stock_daily", "stock_daily_qfq"):
        if not _table_exists(market_conn, table):
            continue
        try:
            entry = market_conn.execute(
                'SELECT close FROM "%s" WHERE code=? AND date=? AND close>0'
                % table, (symbol, entry_date)).fetchone()
            later = market_conn.execute(
                'SELECT 1 FROM "%s" WHERE code=? AND date>? AND close>0 LIMIT 1'
                % table, (symbol, entry_date)).fetchone()
            nth = market_conn.execute(
                'SELECT date, close FROM "%s" WHERE code=? AND date>? AND close>0'
                ' ORDER BY date ASC LIMIT 1 OFFSET ?' % table,
                (symbol, entry_date, horizon - 1)).fetchone()
        except sqlite3.OperationalError:
            continue
        if later is not None:
            data_after_entry = True
        if entry is None:
            continue
        entry_seen = True
        if nth is not None:
            return ("scored", float(entry[0]), str(nth[0]), float(nth[1]))
    if not entry_seen and data_after_entry:
        return ("unscorable", None, None, None)
    return ("pending", None, None, None)


def _score_predictions(conn: sqlite3.Connection,
                       market_conn: sqlite3.Connection) -> None:
    """Append one ``PredictionScored`` per due prediction; leave the rest alone.

    Deterministic and idempotent: a prediction already covered by a
    ``PredictionScored`` payload is skipped, so a crashed-and-retried turn
    cannot score it twice. ``hit`` is strict (``realized == 0`` is a miss).
    Unscorable predictions (missing entry close) and not-yet-due ones write no
    event; they are separated only in the calibration report.
    """
    scored = _scored_predictions(conn)
    for decision_id, prediction_id, payload in _prediction_events(conn):
        if prediction_id in scored:
            continue
        fields = _prediction_fields(payload)
        if fields is None:
            continue
        symbol, entry_date, direction, horizon = fields
        valuation = _prediction_valuation(
            market_conn, symbol, entry_date, horizon)
        if valuation[0] != "scored":
            continue
        _, entry_close, exit_date, exit_close = valuation
        realized = (exit_close - entry_close) / entry_close
        if direction == "up":
            hit = realized > 0
        else:
            hit = realized < 0
        event_payload = {
            "prediction_id": prediction_id,
            "decision_id": decision_id,
            "symbol": symbol,
            "horizon_days": horizon,
            "direction": direction,
            "entry_date": entry_date,
            "exit_date": exit_date,
            "realized_return": realized,
            "hit": hit,
            "confidence": payload.get("confidence"),
            "simulated": True,
        }
        append_event(conn, "PredictionScored", event_payload,
                     decision_id=decision_id, actor="learning_officer")
        scored[prediction_id] = event_payload


def _confidence_usable(value: object) -> bool:
    """A confidence the calibration can bucket: a number in [0, 1]."""
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and 0.0 <= float(value) <= 1.0)


def _prediction_status(conn: sqlite3.Connection,
                       market_conn: sqlite3.Connection) -> dict:
    """Calibration view over the ``Prediction`` ledger (single implementation).

    Derived only from append-only events, so a retried turn recomputes the same
    report. Every distinct prediction with a decision id lands in exactly one of
    three counts, so ``events == scored + pending + unscorable``:

    * ``scored`` -- it has a ``PredictionScored`` payload whose ``confidence`` is
      a number in [0, 1] (the only values that can enter a bucket).
    * ``unscorable`` -- it can never be scored: its payload is malformed
      (symbol / entry_date / direction / horizon), its ``entry_date`` is falsy,
      its scored payload carries a non-numeric or out-of-range confidence, or it
      has no entry close while a price table does have closes *after*
      ``entry_date`` for that symbol (the data region is loaded and the entry
      date is missing, so waiting can never fix it).
    * ``pending`` -- everything else: no data at or after ``entry_date`` yet, or
      the entry close exists but the h-th subsequent close has not arrived.

    ``brier`` and the per-bucket ``hit_rate`` are ``None`` with no observation;
    only scored rows with a boolean ``hit`` feed the Brier score. Because only
    [0, 1] confidences count as scored, ``sum(bucket n) == scored``.
    """
    predictions = _prediction_events(conn)
    scored = _scored_predictions(conn)
    scored_rows: list[dict] = []
    unscorable = 0
    pending = 0
    for _, prediction_id, payload in predictions:
        row = scored.get(prediction_id)
        if row is not None:
            if _confidence_usable(row.get("confidence")):
                scored_rows.append(row)
            else:
                unscorable += 1
            continue
        fields = _prediction_fields(payload)
        if fields is None:
            unscorable += 1
            continue
        symbol, entry_date, _, horizon = fields
        valuation = _prediction_valuation(
            market_conn, symbol, entry_date, horizon)
        if valuation[0] == "unscorable":
            unscorable += 1
        else:
            pending += 1

    errors: list[float] = []
    for row in scored_rows:
        hit = row.get("hit")
        if isinstance(hit, bool):
            errors.append((float(row["confidence"]) - (1.0 if hit else 0.0)) ** 2)

    buckets: list[dict] = []
    for lo, hi in zip(_PREDICTION_BUCKETS, _PREDICTION_BUCKETS[1:]):
        members = [row for row in scored_rows
                   if lo <= float(row["confidence"]) < hi]
        hits = sum(1 for row in members if row.get("hit") is True)
        buckets.append({
            "lo": lo, "hi": hi, "n": len(members), "hits": hits,
            "hit_rate": (hits / len(members)) if members else None,
        })
    return {
        "events": len(predictions),
        "scored": len(scored_rows),
        "pending": pending,
        "unscorable": unscorable,
        "brier": (sum(errors) / len(errors)) if errors else None,
        "buckets": buckets,
    }


def _learning_report_id(conn: sqlite3.Connection, message_id: str) -> str | None:
    """The LearningReport artifact already written for this turn, if any.

    The report carries DB totals, so a retry after the ledger moved would hash
    differently and hit the artifact immutability guard. Outcomes and lessons
    are separately idempotent; the report is emitted once per message.
    """
    try:
        row = conn.execute(
            "SELECT artifact_id FROM agent_artifacts"
            " WHERE effect_id=? AND type='LearningReport' AND ordinal=0",
            (message_id,)).fetchone()
    except sqlite3.OperationalError:
        return None
    return str(row[0]) if row else None


# -------------------------------------------------------------- handlers ----

class Wave2Handlers:
    """Deterministic Wave 2 handlers: macro, event, learning."""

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

    def macro_analyst(self, msg):
        trade_date = msg.get("trade_date") or self.trade_date
        series = _index_series(self.market_conn, INDEX_CODE, trade_date)
        code = INDEX_CODE
        if len(series) < 2:
            code = _fallback_index(self.market_conn, trade_date) or INDEX_CODE
            series = (_index_series(self.market_conn, code, trade_date)
                      if code != INDEX_CODE else series)

        if len(series) < 2:
            evidence = {"index": None, "ret20": None, "vol20": None,
                        "n_closes": len(series)}
            regime, confidence = "unknown", 0.0
            indicators: dict = {}
            summary = "no_index_data"
        elif len(series) < MACRO_CLOSES:
            # A 2-3 close window has a ~0 vol and would fire risk_on on a single
            # up day. The 20-day rule needs its 20 returns; below that the view
            # is unknown, and the short window is disclosed instead of implied.
            metrics = _macro_metrics(series)
            regime, confidence = "unknown", 0.0
            indicators = {"index": code, "last_date": metrics["last_date"],
                          "last_close": metrics["last_close"],
                          "window_days": metrics["window_days"],
                          "n_closes": metrics["n_closes"],
                          "insufficient_window": True}
            evidence = {"index": code, "ret20": None, "vol20": None,
                        "last_date": metrics["last_date"],
                        "window_days": metrics["window_days"],
                        "n_closes": metrics["n_closes"]}
            summary = (f"{code} {metrics['last_date']}: insufficient_window "
                       f"n_closes={metrics['n_closes']}/{MACRO_CLOSES} => unknown")
        else:
            indicators = _macro_metrics(series)
            indicators["index"] = code
            regime, confidence = _regime(indicators["ret20"], indicators["vol20"])
            evidence = {"index": code, "ret20": indicators["ret20"],
                        "vol20": indicators["vol20"],
                        "last_date": indicators["last_date"],
                        "window_days": indicators["window_days"],
                        "n_closes": indicators["n_closes"]}
            summary = (f"{code} {indicators['last_date']}: "
                       f"ret20={indicators['ret20']:+.2%}, "
                       f"vol20={indicators['vol20']:.2%} => {regime}")

        self._emit(msg, "macro_analyst", "RegimeState", {
            "regime": regime, "confidence": confidence, "evidence": evidence,
        }, "regime")
        return self._emit(msg, "macro_analyst", "MacroBrief", {
            "summary": summary, "indicators": indicators,
        }, "macro_brief")

    def event_analyst(self, msg):
        trade_date = msg.get("trade_date") or self.trade_date
        digest = _event_digest(self.market_conn, trade_date)
        return self._emit(msg, "event_analyst", "EventDigest", digest, "event_digest")

    def learning_officer(self, msg):
        # A retried turn after the report landed must not re-emit it: the
        # payload contains DB totals, which may have moved since. Heal the
        # blackboard pointer if the crash happened between artifact and put.
        existing_id = _learning_report_id(self.conn, msg["message_id"])
        if existing_id:
            blackboard.put(self.conn, msg["trade_date"], "learning_digest",
                           existing_id)
            return existing_id
        trade_date = msg.get("trade_date") or self.trade_date
        decisions = _decisions(self.conn)
        eligible: list[str] = []
        for decision in decisions:
            payload = decision["payload"]
            account = payload.get("account")
            # Fail closed: a decision with no account is not assumed to belong
            # to this account. Only an explicit matching account is learned.
            if not account or str(account) != self.account:
                continue
            symbol = payload.get("symbol")
            side = payload.get("intent")
            if not isinstance(symbol, str) or not symbol.strip():
                continue
            if side not in ("BUY", "SELL"):
                continue
            eligible.append(decision["decision_id"])
            # The trade the decision was made for wins over the event's
            # wall-clock date, so a replay run on a later day still values the
            # decision against the intended trading date.
            decision_date = str(payload.get("trade_date") or decision["ts"][:10])
            pair = _close_pair(self.market_conn, symbol.strip(), decision_date)
            if pair is None:
                continue
            entry_price, exit_date, exit_price = pair
            if side == "BUY":
                ret = (exit_price - entry_price) / entry_price
            else:
                ret = (entry_price - exit_price) / entry_price
            feature = str(payload.get("confidence_source") or "signal_confidence")

            existing = next((o for o in _simulated_outcomes(self.conn, decision["decision_id"])
                             if str(o.get("exit_date")) == exit_date), None)
            if existing is None:
                outcome = {
                    "decision_id": decision["decision_id"],
                    "symbol": symbol.strip(),
                    "side": side,
                    "entry_price": entry_price,
                    "exit_price": exit_price,
                    "entry_date": decision_date,
                    "exit_date": exit_date,
                    "return_pct": ret,
                    "feature": feature,
                    "simulated": True,
                }
                append_event(self.conn, "OutcomeAttributed", outcome,
                             decision_id=decision["decision_id"],
                             actor="learning_officer")
            else:
                outcome = existing

            if not _lesson_exists(self.conn, decision["decision_id"], feature,
                                  "entry_confidence"):
                lesson_builder.build_lesson_from_outcome(
                    self.conn, outcome, feature=feature,
                    applies_to="entry_confidence", ttl_days=20)

        # Score every prediction whose horizon has elapsed, then report the
        # calibration over the whole ledger. Both are derived from the events,
        # so a retried turn recomputes the same report and the immutable
        # artifact stays stable.
        _score_predictions(self.conn, self.market_conn)

        # Coverage is DB-derived (not "what this invocation did"), so a retried
        # turn recomputes the same report and the immutable artifact is stable.
        covered = sum(1 for did in eligible if _simulated_outcomes(self.conn, did))
        if not eligible:
            note = "no_decisions"
        elif covered == 0:
            note = "no_outcomes"
        elif covered < len(eligible):
            note = "partial_outcomes"
        else:
            note = "ok"
        report = {
            "trade_date": trade_date,
            "decisions_seen": len(decisions),
            "eligible_decisions": len(eligible),
            "covered_decisions": covered,
            "outcomes_total": _count_simulated_outcomes(self.conn),
            "lessons_total": _count_lessons(self.conn),
            "predictions": _prediction_status(self.conn, self.market_conn),
            "note": note,
        }
        return self._emit(msg, "learning_officer", "LearningReport", report,
                          "learning_digest")

    def handlers(self):
        return {
            "macro_analyst": self.macro_analyst,
            "event_analyst": self.event_analyst,
            "learning_officer": self.learning_officer,
        }
