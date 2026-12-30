"""Feishu alert composition and send wiring for the daily org sync.

Every test is offline: a fake notifier is injected, and the ``Notifier`` class
is monkeypatched to a bomb so a test fails loudly if a clean summary ever
builds one (and therefore reads ``.env`` / could hit the network).
"""
from __future__ import annotations

import sqlite3

import pytest

import src.utils.notify as notify_mod
from src.agent import org_alerts

DATE = "2026-12-01"


def _clean(**overrides) -> dict:
    """A summary shaped like ``scripts/agent_org_daily.run`` on a normal day."""
    summary = {
        "ok": True,
        "clean": True,
        "sync": "decision",
        "date": DATE,
        "risk_state": "NORMAL",
        "dead_letters": 0,
        "cost": "normal",
        "steps": {"total": 5, "done": ["a", "b", "c", "d", "e"],
                  "failed": None, "reason": ""},
        "llm": {"called": 0, "abstain": False, "reason": "", "proposals": 0},
    }
    summary.update(overrides)
    return summary


class RecordingNotifier:
    def __init__(self, ok: bool = True):
        self.ok = ok
        self.calls: list[tuple[str, str]] = []

    def send(self, title: str, text: str) -> bool:
        self.calls.append((title, text))
        return self.ok


class ExplodingNotifier:
    """Raises with a credential-shaped message, as a malformed webhook URL does."""

    MESSAGE = ("<urlopen error> https://sctapi.ftqq.com/S3CRET-SENDKEY.send"
               "?token=LEAKED-TOKEN")

    def send(self, title: str, text: str) -> bool:
        raise RuntimeError(self.MESSAGE)


@pytest.fixture
def no_notifier(monkeypatch):
    """Fail the test if anything constructs (or imports a constructible) Notifier."""
    def boom(*args, **kwargs):
        raise AssertionError("Notifier must not be constructed for a quiet summary")

    monkeypatch.setattr(notify_mod, "Notifier", boom)
    return boom


# ------------------------------------------------------------ composition ---

def test_clean_day_is_quiet_and_has_no_reasons():
    plan = org_alerts.compose_alert(_clean())

    assert plan["should_notify"] is False
    assert plan["reasons"] == []
    assert plan["title"] == f"FinAgent[decision] {DATE} clean=true"


def test_clean_false_triggers_and_renders_title_and_body():
    summary = _clean(ok=False, clean=False,
                     steps={"total": 5, "done": ["a", "b"], "failed": "risk_officer",
                            "reason": "risk_veto"},
                     llm={"called": 1, "proposals": 0})
    plan = org_alerts.compose_alert(summary)

    assert plan["should_notify"] is True
    assert plan["reasons"] == ["clean_false"]
    assert plan["title"] == f"FinAgent[decision] {DATE} clean=false"
    assert "ok=False" in plan["text"]
    assert "clean=False" in plan["text"]
    assert "steps_processed=2" in plan["text"]
    assert "steps_total=5" in plan["text"]
    assert "execution_reason=risk_veto" in plan["text"]
    assert "llm_called=1" in plan["text"]
    assert "llm_proposals=0" in plan["text"]


def test_missing_clean_and_bad_types_do_not_trigger():
    # Absence and wrong types are not alarms (and are not read as "normal
    # state" either -- they simply cannot be judged).
    plan = org_alerts.compose_alert(_clean(clean="false", risk_state=123,
                                           dead_letters="2", cost=None))
    assert plan["should_notify"] is False
    assert plan["reasons"] == []

    plan = org_alerts.compose_alert({"sync": "close", "date": DATE})
    assert plan["should_notify"] is False


# ------------------------------------------------------------ risk state -----

@pytest.mark.parametrize("value,expected", [
    ("reduce_only", "risk_state:reduce_only"),
    ("REDUCE_ONLY", "risk_state:reduce_only"),
    ("halt_all", "risk_state:halt_all"),
])
def test_a_non_normal_risk_state_triggers(value, expected):
    plan = org_alerts.compose_alert(_clean(risk_state=value))
    assert plan["should_notify"] is True
    assert plan["reasons"] == [expected]


def test_normal_risk_state_does_not_trigger():
    for value in ("normal", "NORMAL"):
        assert org_alerts.compose_alert(
            _clean(risk_state=value))["reasons"] == []


# ---------------------------------------------------------- dead letters -----

def test_dead_letters_trigger_only_when_positive():
    assert org_alerts.compose_alert(_clean(dead_letters=2))["reasons"] == [
        "dead_letters"]
    assert org_alerts.compose_alert(_clean(dead_letters=0))["reasons"] == []
    assert org_alerts.compose_alert(_clean(dead_letters=True))["reasons"] == []
    missing = _clean()
    del missing["dead_letters"]
    assert org_alerts.compose_alert(missing)["reasons"] == []


# ----------------------------------------------------------------- cost -----

@pytest.mark.parametrize("value", ["hard_stop", "degraded", "HARD_STOP"])
def test_a_non_normal_cost_state_triggers(value):
    plan = org_alerts.compose_alert(_clean(cost=value))
    assert plan["should_notify"] is True
    assert plan["reasons"] == [f"cost:{value.lower()}"]


def test_normal_cost_does_not_trigger():
    assert org_alerts.compose_alert(_clean(cost="normal"))["reasons"] == []


def test_all_reasons_are_collected_in_contract_order():
    plan = org_alerts.compose_alert(_clean(
        clean=False, risk_state="HALT_ALL", dead_letters=3, cost="hard_stop"))
    assert plan["reasons"] == [
        "clean_false", "risk_state:halt_all", "dead_letters", "cost:hard_stop"]


# ------------------------------------------------------------- rendering ----

def test_missing_fields_render_as_dash_with_every_required_key():
    plan = org_alerts.compose_alert({"sync": None, "date": None, "clean": False})
    text = plan["text"]
    for key in ("ok=", "clean=", "risk=", "cost=", "dead_letters=",
                "steps_processed=", "steps_total=", "execution_reason=",
                "llm_called=", "llm_proposals="):
        assert key in text
    assert "ok=-" in text
    assert "risk=-" in text
    assert "cost=-" in text
    assert "dead_letters=-" in text
    assert "steps_processed=-" in text
    assert "execution_reason=-" in text
    assert plan["text"].count("\n") == 3  # four lines, like the documented shape


# ------------------------------------------------------------------ send ----

def test_send_on_a_clean_day_never_constructs_a_notifier(no_notifier):
    result = org_alerts.send(_clean())

    assert result == {"sent": False, "reasons": [],
                      "title": f"FinAgent[decision] {DATE} clean=true",
                      "error": ""}


def test_send_uses_the_injected_notifier_and_returns_its_result():
    rec = RecordingNotifier(ok=True)
    result = org_alerts.send(_clean(clean=False), notifier=rec)

    assert result["sent"] is True and result["ok"] is True
    assert result["reasons"] == ["clean_false"]
    assert result["error"] == ""
    assert len(rec.calls) == 1
    title, text = rec.calls[0]
    assert title == f"FinAgent[decision] {DATE} clean=false"
    assert "clean=False" in text


def test_send_reports_a_notifier_failure_without_raising_or_leaking():
    result = org_alerts.send(_clean(cost="hard_stop"),
                             notifier=ExplodingNotifier())

    assert result["sent"] is True
    assert result["ok"] is False
    assert result["reasons"] == ["cost:hard_stop"]
    # The type is reported; the exception text (which can embed a webhook URL,
    # token or SendKey) never reaches the summary.
    assert result["error"] == "SendFailed:RuntimeError"
    for leaked in ("S3CRET-SENDKEY", "LEAKED-TOKEN", "sctapi.ftqq.com", "token="):
        assert leaked not in result["error"]


def test_send_reports_a_construction_failure_without_leaking(monkeypatch):
    class Boom:
        def __init__(self):
            raise RuntimeError(
                "https://open.feishu.cn/open-apis/bot?token=LEAKED-TOKEN")

    monkeypatch.setattr(notify_mod, "Notifier", Boom)
    result = org_alerts.send(_clean(clean=False))

    assert result["sent"] is False
    assert result["reasons"] == ["clean_false"]
    assert result["error"] == "NotifierInitFailed:RuntimeError"
    for leaked in ("LEAKED-TOKEN", "open.feishu.cn", "token="):
        assert leaked not in result["error"]


def test_send_reports_a_false_return_as_not_ok():
    result = org_alerts.send(_clean(dead_letters=1),
                             notifier=RecordingNotifier(ok=False))
    assert result["sent"] is True and result["ok"] is False
    assert result["error"] == ""


# ----------------------------------------------------------------- dedup ----

def _sent_db():
    conn = sqlite3.connect(":memory:")
    org_alerts.init_schema(conn)
    return conn


def test_a_reason_already_sent_today_is_skipped_and_next_day_sends_again():
    conn = _sent_db()
    try:
        rec = RecordingNotifier()
        summary = _clean(clean=False)

        first = org_alerts.send(summary, notifier=rec)
        assert first["sent"] is True and first["reasons"] == ["clean_false"]
        assert org_alerts.mark_sent(conn, DATE, first["reasons"]) == [
            "clean_false"]

        same_day = org_alerts.send(
            summary, notifier=rec,
            already_sent=org_alerts.sent_reasons(conn, DATE))
        assert same_day == {"sent": False, "reasons": [],
                            "title": f"FinAgent[decision] {DATE} clean=false",
                            "error": ""}
        assert len(rec.calls) == 1

        next_day = org_alerts.send(
            _clean(clean=False, date="2026-12-02"), notifier=rec,
            already_sent=org_alerts.sent_reasons(conn, "2026-12-02"))
        assert next_day["sent"] is True
        assert len(rec.calls) == 2
    finally:
        conn.close()


def test_only_new_reasons_are_attempted_when_some_were_already_alerted():
    conn = _sent_db()
    try:
        rec = RecordingNotifier()
        org_alerts.mark_sent(conn, DATE, ["dead_letters"])

        result = org_alerts.send(
            _clean(risk_state="reduce_only", dead_letters=2), notifier=rec,
            already_sent=org_alerts.sent_reasons(conn, DATE))

        assert result["sent"] is True
        assert result["reasons"] == ["risk_state:reduce_only"]
        assert len(rec.calls) == 1
    finally:
        conn.close()


def test_mark_sent_is_idempotent_and_per_date():
    conn = _sent_db()
    try:
        assert org_alerts.mark_sent(conn, DATE, ["clean_false"]) == [
            "clean_false"]
        assert org_alerts.mark_sent(conn, DATE, ["clean_false"]) == []
        assert org_alerts.sent_reasons(conn, DATE) == {"clean_false"}
        assert org_alerts.sent_reasons(conn, "2026-12-02") == set()
    finally:
        conn.close()


def test_alert_sent_bookkeeping_fails_soft_without_the_table():
    conn = sqlite3.connect(":memory:")
    try:
        assert org_alerts.sent_reasons(conn, DATE) == set()
        assert org_alerts.mark_sent(conn, DATE, ["clean_false"]) == []
    finally:
        conn.close()
