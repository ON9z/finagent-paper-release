"""S2: the screener advisory must change the PM's real candidate set.

Two properties are pinned here, and both are designed to bite:

* with ``screened`` rows the prompt's ``candidates`` are the *screened* rows,
  not the liquidity top-N (so "wired" means "the model saw a different list");
* ``allowed_symbols`` is enforced **after** parsing: an out-of-set proposal is
  dropped and an all-outside reply abstains with ``selection_out_of_set``.
  The negative control at the bottom shows the same reply survives when the
  allow-list is omitted -- i.e. the prompt sentence alone does not bite, so
  removing the filter makes the hard test red.

The loader is exercised against real temp files: newest dated file at/before
the trade date wins, invalid/empty/stale files become reasons (never raises).
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date, timedelta

import pytest

from src.agent import cost_governor, llm_proposal, risk_state

DATE = "2026-12-01"
TODAY = date(2026, 12, 1)

# The fixture's liquidity list: the held symbol plus the synthetic S-codes.
LIQUIDITY_ANCHOR = "600000"

SCREENED_ROWS = [
    {"symbol": "600519", "name": "MOUTAI", "score": 1.50, "close": 1700.0,
     "change_pct": 1.1,
     "terms": [{"factor": "ret20", "value": 0.10, "z": 2.0,
                "contribution": 0.90},
               {"factor": "vol20", "value": 0.02, "z": -0.5,
                "contribution": -0.20}]},
    {"symbol": "300750", "name": "CATL", "score": 1.20, "close": 210.0,
     "change_pct": -0.4, "terms": [{"factor": "ret20", "value": 0.06,
                                    "z": 1.2, "contribution": 0.55}]},
]


class _AllDays:
    """Every calendar day is a trading day (freshness is arithmetic here)."""

    def trading_days_between(self, start: date, end: date) -> list[date]:
        span = (end - start).days
        return [start + timedelta(days=offset) for offset in range(span + 1)]


def _control(tmp_path):
    c = sqlite3.connect(tmp_path / "control.db")
    c.row_factory = sqlite3.Row
    for module in (cost_governor, risk_state):
        module.init_schema(c)
    return c


def _market(tmp_path):
    m = sqlite3.connect(tmp_path / "market.db")
    m.row_factory = sqlite3.Row
    m.executescript("""
    CREATE TABLE sim_portfolios(id INTEGER PRIMARY KEY, name TEXT,
      cash REAL, initial_capital REAL);
    CREATE TABLE sim_positions(id INTEGER PRIMARY KEY, portfolio_id INTEGER,
      symbol TEXT, total_qty INTEGER, available_qty INTEGER, market_value REAL);
    CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL,
      change_pct REAL, amount REAL);
    INSERT INTO sim_portfolios VALUES(3, 'agent_paper', 90000.0, 100000.0);
    INSERT INTO sim_positions VALUES(1, 3, '600000', 1000, 800, 0.0);
    INSERT INTO stock_daily VALUES('000001', '2026-11-30', 12.0, -0.4, 9e8);
    INSERT INTO stock_daily VALUES('600000', '2026-11-30', 10.0, 1.2, 5e8);
    """)
    m.commit()
    return m


class FakeClient:
    """Records the prompt and returns a canned structured envelope."""

    def __init__(self, envelope=None):
        self.envelope = envelope
        self.last_usage = {}
        self.calls = []

    def chat_structured(self, prompt, schema, **kwargs):
        self.calls.append({"prompt": prompt, "schema": schema, "kwargs": kwargs})
        return self.envelope


def _ok(*proposals):
    return {"ok": True, "parsed": {"proposals": list(proposals)}}


def _call(control, market, client, **kwargs):
    return llm_proposal.propose_from_llm(
        control, market, trade_date=DATE, account="agent_paper",
        llm_client=client, **kwargs)


def _prompt_context(client):
    """The context JSON is line 1; an advisory sentence may follow it."""
    return json.loads(client.calls[0]["prompt"].splitlines()[1])


def _write_selection(root, day, rows, *, ok=True):
    path = root / "selection" / f"{day}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"ok": ok, "as_of": day, "rows": rows}),
                    encoding="utf-8")
    return path


def _screened(tmp_path):
    """The mapped rows exactly as the sidecar hands them to the PM."""
    _write_selection(tmp_path, DATE, SCREENED_ROWS)
    rows, reason = llm_proposal.load_selection_for(
        DATE, root=str(tmp_path), calendar=_AllDays())
    assert reason is None
    return rows


# --------------------------------------------------------------- loader -----

def test_loader_picks_the_newest_dated_file_at_or_before_the_trade_date(
        tmp_path):
    _write_selection(tmp_path, "2026-11-30", [{"symbol": "600000"}])
    _write_selection(tmp_path, DATE, SCREENED_ROWS)
    _write_selection(tmp_path, "2026-12-02", [{"symbol": "FUTURE"}])
    (tmp_path / "selection" / "latest.json").write_text(
        json.dumps({"ok": True, "rows": [{"symbol": "ALIAS"}]}),
        encoding="utf-8")

    rows, reason = llm_proposal.load_selection_for(
        DATE, root=str(tmp_path), calendar=_AllDays())

    assert reason is None
    assert [row["symbol"] for row in rows] == ["600519", "300750"]
    assert rows[0]["score"] == pytest.approx(1.50)
    assert rows[0]["close"] == pytest.approx(1700.0)
    assert rows[0]["change_pct"] == pytest.approx(1.1)
    assert rows[0]["reasons"] == ["ret20 +0.9000", "vol20 -0.2000"]
    assert rows[1]["reasons"] == ["ret20 +0.5500"]


def test_loader_caps_the_rows_at_ten(tmp_path):
    many = [{"symbol": f"S{i:05d}", "score": float(i)} for i in range(15)]
    _write_selection(tmp_path, DATE, many)

    rows, reason = llm_proposal.load_selection_for(
        DATE, root=str(tmp_path), calendar=_AllDays())

    assert reason is None
    assert len(rows) == llm_proposal.MAX_CANDIDATES == 10
    assert [row["symbol"] for row in rows] == [f"S{i:05d}" for i in range(10)]


def test_loader_missing_directory_and_missing_file(tmp_path):
    assert llm_proposal.load_selection_for(
        DATE, root=str(tmp_path), calendar=_AllDays()) == (
            None, "selection_missing")
    (tmp_path / "selection").mkdir()
    assert llm_proposal.load_selection_for(
        DATE, root=str(tmp_path), calendar=_AllDays()) == (
            None, "selection_missing")


def test_loader_corrupt_and_not_ok_and_empty_become_reasons(tmp_path):
    path = tmp_path / "selection" / f"{DATE}.json"
    path.parent.mkdir()
    path.write_text("{not json", encoding="utf-8")
    assert llm_proposal.load_selection_for(
        DATE, root=str(tmp_path), calendar=_AllDays()) == (
            None, "selection_invalid")

    _write_selection(tmp_path, DATE, [{"symbol": "600519"}], ok=False)
    assert llm_proposal.load_selection_for(
        DATE, root=str(tmp_path), calendar=_AllDays()) == (
            None, "selection_not_ok")

    _write_selection(tmp_path, DATE, [])
    assert llm_proposal.load_selection_for(
        DATE, root=str(tmp_path), calendar=_AllDays()) == (
            None, "selection_empty")

    _write_selection(tmp_path, DATE, [{"symbol": "   "}])
    assert llm_proposal.load_selection_for(
        DATE, root=str(tmp_path), calendar=_AllDays()) == (
            None, "selection_empty")


def test_loader_accepts_one_trading_day_and_rejects_more(tmp_path):
    _write_selection(tmp_path, "2026-11-30", [{"symbol": "600000"}])
    rows, reason = llm_proposal.load_selection_for(
        DATE, root=str(tmp_path), calendar=_AllDays())
    assert reason is None and [r["symbol"] for r in rows] == ["600000"]

    _write_selection(tmp_path, "2026-11-29", [{"symbol": "STALE"}])
    (tmp_path / "selection" / "2026-11-30.json").unlink()
    assert llm_proposal.load_selection_for(
        DATE, root=str(tmp_path), calendar=_AllDays()) == (
            None, "selection_stale")


def test_loader_without_a_usable_calendar_falls_back(tmp_path):
    _write_selection(tmp_path, "2026-11-29", [{"symbol": "600000"}])

    class _Broken:
        def trading_days_between(self, start, end):
            raise RuntimeError("calendar down")

    assert llm_proposal.load_selection_for(
        DATE, root=str(tmp_path), calendar=_Broken()) == (
            None, "selection_calendar_unavailable")


# ----------------------------------------------- context replacement --------

def test_screened_rows_replace_the_liquidity_candidates(tmp_path):
    control, market = _control(tmp_path), _market(tmp_path)
    rows = _screened(tmp_path)
    allowed = {row["symbol"] for row in rows}
    client = FakeClient(_ok({"symbol": "600519", "side": "BUY",
                             "confidence": 0.7, "hypothesis": "momentum",
                             "horizon": "T+1"}))

    result = _call(control, market, client, screened=rows,
                   allowed_symbols=allowed)

    context = _prompt_context(client)
    assert [row["symbol"] for row in context["candidates"]] == [
        "600519", "300750"]
    # The liquidity list is *gone*, not appended: the held anchor is absent.
    assert LIQUIDITY_ANCHOR not in {
        row["symbol"] for row in context["candidates"]}
    assert context["screened_candidates"] == [
        {"symbol": "600519", "score": pytest.approx(1.50),
         "reasons": ["ret20 +0.9000", "vol20 -0.2000"]},
        {"symbol": "300750", "score": pytest.approx(1.20),
         "reasons": ["ret20 +0.5500"]},
    ]
    for item in context["screened_candidates"]:
        assert set(item) == {"symbol", "score", "reasons"}
    assert "候选已由选股引擎筛选；只能从 candidates 中选 symbol" in \
        client.calls[0]["prompt"]
    assert [p["symbol"] for p in result["proposals"]] == ["600519"]


def test_without_screened_the_old_context_and_prompt_are_unchanged(tmp_path):
    control, market = _control(tmp_path), _market(tmp_path)
    client = FakeClient(_ok({"symbol": "600000", "side": "BUY",
                             "confidence": 0.5, "hypothesis": "x",
                             "horizon": "T+1"}))

    result = _call(control, market, client)

    context = _prompt_context(client)
    assert LIQUIDITY_ANCHOR in {row["symbol"] for row in context["candidates"]}
    assert "screened_candidates" not in context
    assert "选股引擎" not in client.calls[0]["prompt"]
    assert result["abstain"] is False


# --------------------------------------------------- hard allow-list --------

def test_out_of_set_proposal_is_dropped_and_abstains(tmp_path):
    control, market = _control(tmp_path), _market(tmp_path)
    rows = _screened(tmp_path)
    client = FakeClient(_ok({"symbol": "000001", "side": "BUY",
                             "confidence": 0.7, "hypothesis": "outsider",
                             "horizon": "T+1"}))

    result = _call(control, market, client, screened=rows,
                   allowed_symbols={row["symbol"] for row in rows})

    assert result == {"abstain": True, "reason": "selection_out_of_set",
                      "proposals": []}


def test_in_set_proposal_survives_and_out_of_set_neighbour_is_dropped(
        tmp_path):
    control, market = _control(tmp_path), _market(tmp_path)
    rows = _screened(tmp_path)
    outside = {"symbol": "000001", "side": "BUY", "confidence": 0.7,
               "hypothesis": "outsider", "horizon": "T+1"}
    inside = {"symbol": "300750", "side": "SELL", "confidence": 0.4,
              "hypothesis": "take profit", "horizon": "T+5"}
    client = FakeClient(_ok(outside, inside))

    result = _call(control, market, client, screened=rows,
                   allowed_symbols={row["symbol"] for row in rows})

    assert result["abstain"] is False
    assert [p["symbol"] for p in result["proposals"]] == ["300750"]


def test_allow_list_without_screened_still_filters(tmp_path):
    """The boundary is the set, not the prompt: it holds for any caller."""
    control, market = _control(tmp_path), _market(tmp_path)
    client = FakeClient(_ok({"symbol": "600000", "side": "BUY",
                             "confidence": 0.5, "hypothesis": "x",
                             "horizon": "T+1"}))

    result = _call(control, market, client, allowed_symbols={"600519"})

    assert result == {"abstain": True, "reason": "selection_out_of_set",
                      "proposals": []}


def test_negative_control_prompt_alone_does_not_drop_the_outsider(tmp_path):
    """Removing the hard filter would make the out-of-set test red.

    Same screened prompt, same outsider reply, but ``allowed_symbols=None`` --
    exactly what "enforce it only in the prompt" would look like. The proposal
    survives, so the hard test above is measuring the filter, not the prompt.
    """
    control, market = _control(tmp_path), _market(tmp_path)
    rows = _screened(tmp_path)
    client = FakeClient(_ok({"symbol": "000001", "side": "BUY",
                             "confidence": 0.7, "hypothesis": "outsider",
                             "horizon": "T+1"}))

    result = _call(control, market, client, screened=rows)

    assert result["abstain"] is False
    assert [p["symbol"] for p in result["proposals"]] == ["000001"]
