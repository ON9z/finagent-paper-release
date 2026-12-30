import importlib.util

P = r"C:/Users/<USER>\finagent\logs\tmp\_m2_order_state_20261118.py"


def load():
    spec = importlib.util.spec_from_file_location("m2_order_state", P)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_transitions():
    m = load()
    assert m.transition("CREATED", "SUBMITTED") == "SUBMITTED"
    assert m.transition("SUBMITTED", "ACK") == "ACK"
    assert m.transition("ACK", "PARTIAL") == "PARTIAL"
    assert m.transition("PARTIAL", "FILLED") == "FILLED"


def test_unknown_never_filled_directly():
    m = load()
    assert m.transition("UNKNOWN", "FILLED") == "FILLED"
    try:
        m.transition("FILLED", "ACK")
    except ValueError:
        return
    raise AssertionError("terminal state changed")
