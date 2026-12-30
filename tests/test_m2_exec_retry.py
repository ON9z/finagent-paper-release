import datetime as real_dt
import importlib.util
import json
import os
import types

P = r"C:/Users/<USER>\finagent\logs\tmp\_fcup_M2_s1_live_exec_20261112.py"


def load():
    spec = importlib.util.spec_from_file_location("live_exec_retry_test", P)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_position_unknown_does_not_retry(monkeypatch, tmp_path):
    m = load()
    calls = []
    RealDateTime = real_dt.datetime

    class FakeDT:
        @classmethod
        def now(cls, tz=None):
            return RealDateTime(2026, 11, 19, 9, 0, 0, tzinfo=tz)

    monkeypatch.setattr(m.dt, "datetime", FakeDT)

    class R:
        returncode = 0
        stdout = "{}"
        stderr = ""

    def fake_run(*a, **k):
        calls.append(1)
        return R()

    monkeypatch.setattr(m.subprocess, "run", fake_run)
    monkeypatch.setattr(m, "order_terminal_status", lambda *a, **k: {"status": "rejected"})
    monkeypatch.setattr(m, "position_lots", lambda *a, **k: -1)
    monkeypatch.setattr(m, "SHADOW", str(tmp_path))
    monkeypatch.setattr(m.time, "sleep", lambda *a, **k: None)
    plan = {"product": "I", "lots": 1, "quote_symbol": "I2701.DCE"}
    result = {}
    m.execute_order_and_verify(["dummy"], plan, result, "20261119")
    assert len(calls) == 1, calls
    assert result.get("position_unknown_after_order") is True
    assert result.get("filled_verified") is False
