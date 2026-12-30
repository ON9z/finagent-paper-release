# -*- coding: utf-8 -*-
"""研报 claim → 可溯源假设候选：伪造/冲突/越界数字三条负控。"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.research import hypothesis as hyp
from src.research.ingest import claims as claims_mod


@pytest.fixture()
def env(tmp_path, monkeypatch):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    monkeypatch.setenv("FINAGENT_RESEARCH_INBOX", str(inbox))
    doc = inbox / "report.txt"
    doc.write_text("净利润增长 12.3%\n毛利率 45.6%\n", encoding="utf-8")
    conn = sqlite3.connect(tmp_path / "claims.db")
    claims_mod.init_schema(conn)
    text = "净利润增长 12.3%"
    a = claims_mod.add_claim(
        conn, doc=str(doc), page_text=text, page=1,
        span_start=text.index("12.3"), span_end=text.index("12.3%") + 5,
        entity="某公司", metric="净利润增速", period="2026Q3",
        value=12.3, unit="%", kind="fact", source="text")
    text2 = "毛利率 45.6%"
    b = claims_mod.add_claim(
        conn, doc=str(doc), page_text=text2, page=1,
        span_start=text2.index("45.6"), span_end=text2.index("45.6%") + 5,
        entity="某公司", metric="毛利率", period="2026Q3",
        value=45.6, unit="%", kind="fact", source="text")
    return conn, a, b


def _stage1(ids, *, hypothesis="净利润增长 12.3%，毛利率 45.6%",
            mechanism="20 日动量与披露增速同向", metric="ret", **extra):
    out = {"family": "growth", "hypothesis": hypothesis,
           "mechanism": mechanism,
           "mechanism_signature": {"metric": metric, "op": ">",
                                   "threshold": 0.0, "where": "train"},
           "label_horizon": 5, "evidence_claim_ids": ids}
    out.update(extra)
    return out


def test_build_evidence_and_validate(env):
    conn, a, b = env
    ev = hyp.build_evidence(conn, [a, b])
    assert ev["claim_ids"] == [a, b]
    assert len(ev["claims"]) == 2 and ev["claim_snapshot_hash"]
    out = hyp.validate_hypothesis(_stage1([a, b]), ev)
    assert out["ok"] is True and out["evidence_claim_ids"] == [a, b]
    path = hyp.write_sidecar(Path(conn.execute(
        "PRAGMA database_list").fetchone()[2]).parent / "research",
        _stage1([a, b]), ev, protocol_id="abc")
    assert path.is_file()


def test_forged_claim_id_is_rejected(env):
    conn, a, b = env
    with pytest.raises(ValueError, match="unknown_claim"):
        hyp.build_evidence(conn, [a, "forged"])
    ev = hyp.build_evidence(conn, [a])
    with pytest.raises(ValueError, match="evidence_not_in_input"):
        hyp.validate_hypothesis(_stage1([a, b]), ev)


def test_number_outside_claims_is_rejected(env):
    conn, a, b = env
    ev = hyp.build_evidence(conn, [a, b])
    with pytest.raises(ValueError, match="number_not_in_claims"):
        hyp.validate_hypothesis(_stage1([a, b], hypothesis="增长 99.9%"), ev)


def test_unknown_metric_and_llm_thresholds_are_rejected(env):
    conn, a, b = env
    ev = hyp.build_evidence(conn, [a, b])
    with pytest.raises(ValueError, match="metric_not_in_library"):
        hyp.validate_hypothesis(_stage1([a, b], metric="ghost"), ev)
    with pytest.raises(ValueError, match="llm_thresholds_not_allowed"):
        hyp.validate_hypothesis(_stage1([a, b], thresholds={}), ev)


def test_conflicted_claim_is_rejected(tmp_path, monkeypatch):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    monkeypatch.setenv("FINAGENT_RESEARCH_INBOX", str(inbox))
    doc = inbox / "r.txt"
    doc.write_text("净利润增长 12.3% 净利润增长 13.0%", encoding="utf-8")
    conn = sqlite3.connect(tmp_path / "c.db")
    claims_mod.init_schema(conn)
    text = doc.read_text(encoding="utf-8")
    ids = []
    for value in (12.3, 13.0):
        token = f"{value:.1f}%"
        ids.append(claims_mod.add_claim(
            conn, doc=str(doc), page_text=text, page=1,
            span_start=text.index(token), span_end=text.index(token) + len(token),
            entity="某公司", metric="净利润增速", period="2026Q3",
            value=value, unit="%", kind="fact", source="text"))
    with pytest.raises(ValueError, match="claim_(contradicted|unit_conflict)"):
        hyp.build_evidence(conn, [ids[0]])
