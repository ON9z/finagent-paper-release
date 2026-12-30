# -*- coding: utf-8 -*-
import os

import pytest

from src.agent import llm_client


def test_thesis_calls_logging_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("FINAGENT_THESIS_LLM_CALLS_DB", raising=False)
    assert llm_client.calls_db_for("thesis") is None
    assert llm_client.calls_db_for("other")


def test_thesis_calls_cannot_point_at_market_db(monkeypatch):
    monkeypatch.setenv("FINAGENT_THESIS_LLM_CALLS_DB",
                       r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
    with pytest.raises(RuntimeError):
        llm_client.calls_db_for("thesis")


def test_thesis_calls_can_use_separate_audit_db(monkeypatch, tmp_path):
    path = str(tmp_path / "thesis_calls.db")
    monkeypatch.setenv("FINAGENT_THESIS_LLM_CALLS_DB", path)
    assert llm_client.calls_db_for("thesis") == path
