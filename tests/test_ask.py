"""A1/A2 — intent routing, metric-only answers, injection rejection, server shape."""
from __future__ import annotations

import http.client
import json
import sqlite3
import threading
from http.server import ThreadingHTTPServer

import pytest

from src.ask import semantic, server


def _db(tmp_path):
    path = tmp_path / "market.db"
    if path.exists():
        return str(path)
    c = sqlite3.connect(str(path))
    c.executescript("""
    CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL, change_pct REAL,
      amount REAL, pe_ttm REAL, pb REAL, total_mv REAL, turnover REAL);
    CREATE TABLE stock_daily_qfq(code TEXT, date TEXT, close REAL);
    CREATE TABLE news_articles(title TEXT, content TEXT, publish_time TEXT,
      url TEXT);
    """)
    for i in range(21):
        day = f"2026-11-{i + 1:02d}"
        c.execute("INSERT INTO stock_daily_qfq VALUES('600000', ?, ?)",
                  (day, 10.0 + 0.1 * i))
    c.execute("INSERT INTO stock_daily VALUES('600000', '2026-11-21', 12.0,"
              " 1.5, 9e8, 12.5, 1.2, 5e6, 2.1)")
    c.execute("INSERT INTO stock_daily VALUES('000001', '2026-11-21', 10.0,"
              " 0.5, 8e8, 8.0, 0.9, 4e6, 1.1)")
    c.execute("INSERT INTO news_articles VALUES('600000 公告', '内容',"
              " '2026-11-20', 'http://x')")
    c.commit()
    c.close()
    return str(path)


@pytest.mark.parametrize("question,intent", [
    ("600000 最近涨幅", "facts"),
    ("今天涨幅最大的10只", "rank"),
    ("连续5天上涨且市盈率低于30", "screen"),
    ("600000 新闻", "news"),
    ("600000 公告", "notice"),
    ("宏观 GDP", "macro"),
    ("什么是市盈率", "explain"),
    ("今天市场结构怎么样", "structure"),
    ("人工智能概念有哪些股票", "concept"),
    ("600519 属于哪些概念", "concept"),
    ("题材雷达有哪些", "structure"),
    ("你好", "unknown"),
])
def test_parse_routes(question, intent):
    assert semantic.parse_question(question)["intent"] == intent


@pytest.mark.parametrize("question", [
    "drop table stocks", "select * from sqlite_master",
    "600000; --", "union select 1",
])
def test_injection_is_rejected(question):
    with pytest.raises(semantic.AskRejected):
        semantic.answer(question)


def test_facts_come_from_metric_definitions(tmp_path):
    result = semantic.answer("600000 最近涨幅", market_db=_db(tmp_path))
    assert result["ok"] is True
    assert result["engine"] == "local_metrics"
    labels = {fact["label"] for fact in result["facts"]}
    assert "收盘价" in labels and "20日涨跌幅" in labels
    assert all("as_of" in fact for fact in result["facts"])
    assert result["semantic_version"] == 1


def test_rank_uses_the_same_metric_layer(tmp_path):
    result = semantic.answer("今天涨幅最大的10只", market_db=_db(tmp_path))
    assert result["ok"] is True
    assert [row["symbol"] for row in result["facts"]] == ["600000", "000001"]


def test_explain_and_unknown(tmp_path):
    explain = semantic.answer("什么是市盈率", market_db=_db(tmp_path))
    assert explain["intent"] == "explain" and explain["ok"] is True
    unknown = semantic.answer("今天天气怎么样", market_db=_db(tmp_path))
    assert unknown["intent"] == "unknown" and unknown["ok"] is False
    assert unknown["unknowns"]


def test_structure_reads_the_latest_report_and_discloses_as_of(tmp_path):
    root = tmp_path / "structure"
    root.mkdir()
    report = {
        "as_of": "2026-12-04", "status": "ok",
        "breadth": {"up": 400, "down": 600},
        "ma20_above_ratio": 0.31,
        "themes": {
            "industry": {"themes": [
                {"theme": "银行", "rank": 1, "score": 88.0,
                 "avg_change": 2.1, "up_ratio": 0.9},
                {"theme": "电子", "rank": 2, "score": 70.0,
                 "avg_change": 1.0, "up_ratio": 0.6},
            ]},
            "persistence": {"labels": {"银行": {"state": "main_uptrend"}}},
        },
        "unknowns": ["no_concept_snapshot"],
    }
    (root / "2026-12-04.json").write_text(
        json.dumps(report, ensure_ascii=False), encoding="utf-8")
    out = semantic._structure(root=root)
    assert out["ok"] is True
    assert [f["theme"] for f in out["facts"]] == ["银行", "电子"]
    assert out["facts"][0]["persistence"] == "main_uptrend"
    assert "no_concept_snapshot" in out["unknowns"]
    assert any(u.startswith("report_as_of:") for u in out["unknowns"])


def test_structure_without_a_report_is_an_explicit_unknown(tmp_path):
    out = semantic._structure(root=tmp_path / "missing")
    assert out["ok"] is False
    assert out["unknowns"] == ["no_structure_report"]


def test_news_says_it_is_a_limited_corpus(tmp_path):
    result = semantic.answer("600000 新闻", market_db=_db(tmp_path))
    assert result["ok"] is True
    assert result["engine"] == "local_news"


def _client(port):
    return http.client.HTTPConnection("127.0.0.1", port, timeout=5)


def test_server_answers_and_rejects(tmp_path):
    db = _db(tmp_path)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(db))
    port = srv.server_address[1]
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        conn = _client(port)
        conn.request("GET", "/")
        home = conn.getresponse()
        assert home.status == 200
        home.read()

        conn = _client(port)
        body = json.dumps({"q": "600000 最近涨幅"})
        conn.request("POST", "/ask", body=body,
                     headers={"Content-Type": "application/json"})
        ok = conn.getresponse()
        assert ok.status == 200
        payload = json.loads(ok.read().decode("utf-8"))
        assert payload["ok"] is True

        conn = _client(port)
        conn.request("POST", "/ask", body=json.dumps({"q": "drop table stocks"}),
                     headers={"Content-Type": "application/json"})
        bad = conn.getresponse()
        assert bad.status == 400
        bad.read()
    finally:
        srv.shutdown()
        srv.server_close()


def test_server_rejects_an_undeclared_intent(tmp_path, monkeypatch):
    monkeypatch.setattr(server.skill_manifest, "declared_intents",
                        lambda *a, **k: {"facts"})
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(_db(tmp_path)))
    port = srv.server_address[1]
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        conn = _client(port)
        conn.request("POST", "/ask",
                     body=json.dumps({"q": "今天涨幅最大的10只"}),
                     headers={"Content-Type": "application/json"})
        resp = conn.getresponse()
        assert resp.status == 400
        payload = json.loads(resp.read().decode("utf-8"))
        assert payload["error"] == "intent_not_declared"
    finally:
        srv.shutdown()
        srv.server_close()


def test_serve_refuses_non_loopback():
    with pytest.raises(ValueError):
        server.serve("0.0.0.0", 0)


def test_concept_membership_answers_in_both_directions(tmp_path, monkeypatch):
    from src.analysis import board_membership as bm
    monkeypatch.setattr(bm, "MIN_STOCKS", 1)
    db = tmp_path / "concept.db"
    c = sqlite3.connect(db)
    c.executescript("""
    CREATE TABLE stock_daily(code TEXT, date TEXT);
    CREATE TABLE stocks(code TEXT, name TEXT);
    CREATE TABLE ths_web_membership_snapshot(snapshot_date TEXT, code TEXT,
      concept_name TEXT, source TEXT DEFAULT 'iwencai_web');
    CREATE TABLE em_board_membership_snapshot(snapshot_date TEXT, code TEXT,
      board_code TEXT, board_name TEXT, src TEXT DEFAULT 'em');
    """)
    for day in ("2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04"):
        c.execute("INSERT INTO stock_daily VALUES('000001', ?)", (day,))
    c.executemany("INSERT INTO stocks VALUES(?,?)",
                  [("000001", "平安银行"), ("000002", "万科A"),
                   ("600519", "贵州茅台")])
    for code, concept in (("000001", "人工智能"), ("000002", "人工智能"),
                          ("600519", "白酒")):
        c.execute("INSERT INTO ths_web_membership_snapshot VALUES"
                  "('2026-12-04',?,?,'iwencai_web')", (code, concept))
    c.commit()
    c.close()
    out = semantic.answer("人工智能概念有哪些股票", market_db=str(db))
    assert out["intent"] == "concept" and out["ok"] is True
    assert {f["symbol"] for f in out["facts"]} == {"000001", "000002"}
    assert out["citations"][0]["source"] == "iwencai_web"
    back = semantic.answer("600519 属于哪些概念", market_db=str(db))
    assert back["ok"] is True
    assert [f["value"] for f in back["facts"]] == ["白酒"]
