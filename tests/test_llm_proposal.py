"""Real LLM proposals behind a hard cost gate.

``propose_from_llm`` is the only place the Wave 1 org talks to a model for a
trade idea. These tests pin the contract the daily sync depends on:

* a valid structured response becomes a list of proposals;
* every call is preceded by a ``cost_governor.reserve``; a refusal is an
  abstain *without* a network call, and a successful call is settled (actual
  usage when the client reports it, the estimate otherwise);
* schema-invalid, transport failure and all-invalid payloads become abstain
  dicts, never exceptions (a sync must be able to record the failure);
* invalid proposals are dropped individually.
"""
from __future__ import annotations

import json
import sqlite3

import pytest

from src.agent import cost_governor, decision_ledger as dl, llm_proposal, risk_state

DATE = "2026-12-01"


def _control(tmp_path):
    c = sqlite3.connect(tmp_path / "control.db")
    c.row_factory = sqlite3.Row
    for m in (cost_governor, risk_state):
        m.init_schema(c)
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
    """A chat_structured stand-in: records calls, returns a canned envelope."""

    def __init__(self, envelope=None, raises=None, usage=None):
        self.envelope = envelope
        self.raises = raises
        self.last_usage = usage or {}
        self.calls = []

    def chat_structured(self, prompt, schema, **kwargs):
        self.calls.append({"prompt": prompt, "schema": schema, "kwargs": kwargs})
        if self.raises is not None:
            raise self.raises
        return self.envelope


def _ok(*proposals):
    return {"ok": True, "parsed": {"proposals": list(proposals)}}


VALID_A = {"symbol": "000001", "side": "BUY", "confidence": 0.7,
           "hypothesis": "momentum", "horizon": "T+1"}
VALID_B = {"symbol": "600000", "side": "SELL", "confidence": 0.4,
           "hypothesis": "mean reversion", "horizon": "T+5"}


def _call(control, market, client, **kwargs):
    return llm_proposal.propose_from_llm(
        control, market, trade_date=DATE, account="agent_paper",
        llm_client=client, **kwargs)


def _reservations(control):
    return control.execute(
        "SELECT est_in, est_out, actual_in, actual_out, status"
        " FROM agent_budget_reservations ORDER BY id").fetchall()


# --------------------------------------------------------------- happy path --

def test_valid_proposals_are_returned(tmp_path):
    c, m = _control(tmp_path), _market(tmp_path)
    client = FakeClient(_ok(VALID_A, VALID_B))

    result = _call(c, m, client)

    assert result["abstain"] is False
    assert [p["symbol"] for p in result["proposals"]] == ["000001", "600000"]
    assert len(client.calls) == 1
    assert client.calls[0]["kwargs"]["task"] == "agent_pm"
    # The candidate list and the account state reach the model, not a fixed
    # symbol/side prompt.
    assert "stock_daily" not in client.calls[0]["prompt"]
    assert "000001" in client.calls[0]["prompt"]
    assert "90000" in client.calls[0]["prompt"]


def test_universe_filter_drops_uncovered_candidates(tmp_path):
    """The filter runs before the top-N cut (the live same-day-bar gate)."""
    c, m = _control(tmp_path), _market(tmp_path)
    client = FakeClient(_ok(VALID_A))

    result = _call(c, m, client,
                   universe_filter=lambda symbol: symbol == "000001")

    context = json.loads(client.calls[0]["prompt"].splitlines()[1])
    assert [item["symbol"] for item in context["candidates"]] == ["000001"]
    assert [p["symbol"] for p in result["proposals"]] == ["000001"]


def test_universe_filter_defaults_to_the_whole_cross_section(tmp_path):
    c, m = _control(tmp_path), _market(tmp_path)
    client = FakeClient(_ok(VALID_A, VALID_B))

    _call(c, m, client)

    context = json.loads(client.calls[0]["prompt"].splitlines()[1])
    assert {item["symbol"] for item in context["candidates"]} == {
        "000001", "600000"}


def test_all_uncovered_candidates_abstain(tmp_path):
    """An empty filtered universe leaves ``candidates: []`` -> no proposal."""
    c, m = _control(tmp_path), _market(tmp_path)
    client = FakeClient(_ok())   # a well-behaved model proposes nothing

    result = _call(c, m, client, universe_filter=lambda symbol: False)

    context = json.loads(client.calls[0]["prompt"].splitlines()[1])
    assert context["candidates"] == []
    assert result == {"abstain": True, "reason": "llm_schema_invalid",
                      "proposals": []}


def test_prompt_carries_the_output_skeleton_and_enums(tmp_path):
    """``json_object`` mode does not send the schema, so the prompt must."""
    c, m = _control(tmp_path), _market(tmp_path)
    client = FakeClient(_ok(VALID_A))

    _call(c, m, client)

    call = client.calls[0]
    system = call["kwargs"]["system"]
    for token in ("proposals", "symbol", "side", "confidence", "hypothesis",
                  "horizon", '"BUY"', '"SELL"', "T+1", "T+5"):
        assert token in system, f"{token!r} missing from the system prompt"
    # The prompt skeleton and the validation schema share one source: every
    # enum value advertised in the prompt is also accepted by the gate.
    assert llm_proposal.HORIZONS == ("T+1", "T+5")
    assert llm_proposal.SIDES == ("BUY", "SELL")


def test_reservation_is_settled_with_the_estimate_without_usage(tmp_path):
    c, m = _control(tmp_path), _market(tmp_path)
    client = FakeClient(_ok(VALID_A))

    _call(c, m, client)

    rows = _reservations(c)
    assert len(rows) == 1
    assert rows[0]["status"] == "settled"
    assert (rows[0]["actual_in"], rows[0]["actual_out"]) == (
        llm_proposal.EST_IN, llm_proposal.EST_OUT)


def test_reservation_is_settled_with_actual_usage_when_reported(tmp_path):
    c, m = _control(tmp_path), _market(tmp_path)
    client = FakeClient(_ok(VALID_A),
                        usage={"prompt_tokens": 1234, "completion_tokens": 56})

    _call(c, m, client)

    rows = _reservations(c)
    assert (rows[0]["actual_in"], rows[0]["actual_out"]) == (1234, 56)


# ------------------------------------------------------------- cost gate ----

def test_exhausted_budget_abstains_without_calling_the_model(tmp_path):
    c, m = _control(tmp_path), _market(tmp_path)
    # A pre-existing reservation already reaches the daily input cap.
    c.execute(
        "INSERT INTO agent_budget_reservations(day,agent_id,est_in,est_out,status,created_at)"
        " VALUES(?,?,?,?, 'reserved', ?)",
        (DATE, "someone_else", cost_governor.DEFAULT_CAP_IN, 0, dl.utc_now()))
    c.commit()
    client = FakeClient(_ok(VALID_A))

    result = _call(c, m, client)

    assert result == {"abstain": True, "reason": "budget_exhausted",
                      "proposals": []}
    assert client.calls == []


# ------------------------------------------------------------ abstain paths --

def test_schema_invalid_abstains(tmp_path):
    c, m = _control(tmp_path), _market(tmp_path)
    client = FakeClient({"ok": False, "parsed": None, "errors": ["bad enum"]})

    result = _call(c, m, client)

    assert result == {"abstain": True, "reason": "llm_schema_invalid",
                      "proposals": []}


def test_transport_failure_abstains_and_keeps_the_estimate(tmp_path):
    c, m = _control(tmp_path), _market(tmp_path)
    client = FakeClient(raises=RuntimeError("API down"))

    result = _call(c, m, client)

    assert result["abstain"] is True and result["reason"] == "llm_unavailable"
    rows = _reservations(c)
    assert rows[0]["status"] == "settled"
    assert (rows[0]["actual_in"], rows[0]["actual_out"]) == (
        llm_proposal.EST_IN, llm_proposal.EST_OUT)


def test_invalid_proposals_are_dropped_individually(tmp_path):
    c, m = _control(tmp_path), _market(tmp_path)
    bad = {"symbol": "300001", "side": "HOLD", "confidence": 0.5,
           "hypothesis": "noop", "horizon": "T+1"}
    client = FakeClient(_ok(bad, VALID_A))

    result = _call(c, m, client)

    assert result["abstain"] is False
    assert [p["symbol"] for p in result["proposals"]] == ["000001"]


@pytest.mark.parametrize("bad", [
    {"symbol": "", "side": "BUY", "confidence": 0.5,
     "hypothesis": "x", "horizon": "T+1"},
    {"symbol": "000001", "side": "BUY", "confidence": 1.5,
     "hypothesis": "x", "horizon": "T+1"},
    {"symbol": "000001", "side": "BUY", "confidence": True,
     "hypothesis": "x", "horizon": "T+1"},
    {"symbol": "000001", "side": "BUY", "confidence": 0.5,
     "hypothesis": "x", "horizon": ""},
    {"symbol": "000001", "side": "BUY", "confidence": 0.5,
     "hypothesis": "x", "horizon": "T+2"},
])
def test_all_invalid_proposals_abstain(tmp_path, bad):
    c, m = _control(tmp_path), _market(tmp_path)
    client = FakeClient(_ok(bad))

    result = _call(c, m, client)

    assert result == {"abstain": True, "reason": "llm_schema_invalid",
                      "proposals": []}


def test_malformed_parsed_payload_abstains(tmp_path):
    c, m = _control(tmp_path), _market(tmp_path)
    client = FakeClient({"ok": True, "parsed": {"proposals": "not-a-list"}})

    result = _call(c, m, client)

    assert result == {"abstain": True, "reason": "llm_schema_invalid",
                      "proposals": []}


def test_missing_context_tables_do_not_raise(tmp_path):
    """A sync must never crash because the market DB lacks stock_daily."""
    c = _control(tmp_path)
    m = sqlite3.connect(tmp_path / "bare.db")  # no sim_* / stock_daily
    m.row_factory = sqlite3.Row
    client = FakeClient(_ok(VALID_A))

    result = _call(c, m, client)

    # No candidates is not fatal; the model can still answer.
    assert result["abstain"] is False
    assert client.calls


# ── selection advisory: the screened set must actually bite ─────────────────

SCREENED = [{"symbol": "000001", "close": 12.0, "change_pct": -0.4,
             "score": 1.25, "reasons": ["ret +0.5120"]},
            {"symbol": "300001", "close": 20.0, "change_pct": 1.0,
             "score": 0.90, "reasons": ["vol -0.25"]}]


def _context_of(client) -> dict:
    prompt = client.calls[0]["prompt"]
    body = prompt.split("Market context (JSON):\n", 1)[1]
    body = body.split("\n候选", 1)[0]
    return json.loads(body)


def test_screened_replaces_liquidity_candidates(tmp_path):
    c, m = _control(tmp_path), _market(tmp_path)
    client = FakeClient(_ok(VALID_A))

    result = _call(c, m, client, screened=SCREENED,
                   allowed_symbols={"000001", "300001"})

    assert result["abstain"] is False
    ctx = _context_of(client)
    assert [row["symbol"] for row in ctx["candidates"]] == ["000001", "300001"]
    assert [row["symbol"] for row in ctx["screened_candidates"]] == \
        ["000001", "300001"]
    # The liquidity list would also contain 600000 (second by amount); it must
    # not survive in the prompt at all.
    assert "600000" not in json.dumps(ctx["candidates"])


def test_screened_off_keeps_the_liquidity_context(tmp_path):
    c, m = _control(tmp_path), _market(tmp_path)
    client = FakeClient(_ok(VALID_A))

    _call(c, m, client)

    ctx = _context_of(client)
    assert "screened_candidates" not in ctx
    assert [row["symbol"] for row in ctx["candidates"]] == ["000001", "600000"]


def test_out_of_set_proposals_are_dropped(tmp_path):
    c, m = _control(tmp_path), _market(tmp_path)
    client = FakeClient(_ok(VALID_A, VALID_B))

    result = _call(c, m, client, screened=SCREENED,
                   allowed_symbols={"000001"})

    assert result["abstain"] is False
    assert [p["symbol"] for p in result["proposals"]] == ["000001"]


def test_all_out_of_set_abstains_with_selection_reason(tmp_path):
    c, m = _control(tmp_path), _market(tmp_path)
    client = FakeClient(_ok(VALID_B))

    result = _call(c, m, client, screened=SCREENED,
                   allowed_symbols={"000001"})

    assert result == {"abstain": True,
                      "reason": "selection_out_of_set", "proposals": []}


def test_allowed_symbols_none_keeps_both_proposals(tmp_path):
    c, m = _control(tmp_path), _market(tmp_path)
    client = FakeClient(_ok(VALID_A, VALID_B))

    result = _call(c, m, client, screened=SCREENED, allowed_symbols=None)

    assert [p["symbol"] for p in result["proposals"]] == ["000001", "600000"]
