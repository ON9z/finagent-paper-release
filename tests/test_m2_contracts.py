import importlib.util


P = r"C:/Users/<USER>\finagent\logs\tmp\_m2_contracts_20261118.py"


def load():
    spec = importlib.util.spec_from_file_location("m2_contracts", P)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_signal_card_and_order_intent():
    m = load()
    s = m.signal_card("20261119", "JM", "long", 1364.0, 1343.5, 1405.0, "S1")
    assert s["schema"] == "SignalCard.v1"
    assert m.validate_signal_card(s) is True
    o = m.order_intent("20261119", "JM", "long", 1, "market", None, 1343.5, s["signal_id"], "PD-1", "RB-1")
    assert o["schema"] == "OrderIntent.v1"
    assert m.validate_order_intent(o) is True


def test_bad_side_rejected():
    m = load()
    try:
        m.signal_card("20261119", "JM", "buy", 1.0, 0.5, 2.0, "x")
    except ValueError:
        return
    raise AssertionError("bad side accepted")


def test_risk_and_portfolio_target():
    m = load()
    rb = m.risk_budget("20261119", 120000, 5000, 2, {"JM": 1})
    assert rb["schema"] == "RiskBudget.v1"
    pt = m.portfolio_target("20261119", [{"product": "JM", "lots": 1, "side": "long"}], 81840, 81840, 1228, rb["budget_id"])
    assert pt["schema"] == "PortfolioTarget.v1"
    assert pt["budget_id"] == rb["budget_id"]
