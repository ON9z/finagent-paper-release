# -*- coding: utf-8 -*-
"""个股档案：缺 = unknown；未来数据被排除；PIT 基本面按 pubDate 截断。"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from scripts import run_stock_dossier as cli  # noqa: E402
from src.ask import semantic  # noqa: E402
from src.research import dossier  # noqa: E402

AS_OF = "2026-12-04"


@pytest.fixture()
def db(tmp_path):
    path = tmp_path / "m.db"
    c = sqlite3.connect(path)
    c.executescript("""
    CREATE TABLE stocks(code TEXT PRIMARY KEY, name TEXT, market TEXT,
      industry_sw_l1 TEXT, industry_sw_l2 TEXT, industry_sw_l3 TEXT,
      list_date TEXT, is_st INTEGER);
    CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL, change_pct REAL,
      amount REAL, turnover REAL);
    CREATE TABLE valuation_daily(symbol TEXT, date TEXT, pe_ttm REAL, pb REAL,
      mcap_yi REAL, float_mcap_yi REAL, turnover_pct REAL);
    CREATE TABLE finance_pit(table_name TEXT, code TEXT, statDate TEXT,
      pubDate TEXT, payload_json TEXT);
    CREATE TABLE apocdata_announcements(symbol TEXT, ann_date TEXT,
      publish_time TEXT, category TEXT, title TEXT, importance TEXT,
      sentiment TEXT);
    CREATE TABLE holder_number(code TEXT, ann_date TEXT, end_date TEXT,
      holder_num REAL);
    CREATE TABLE margin_trading(date TEXT, margin_balance REAL, margin_buy REAL,
      short_balance REAL, total_balance REAL);
    CREATE TABLE dragon_tiger(date TEXT, code TEXT, reason TEXT,
      net_amount REAL, buy_amount REAL, sell_amount REAL);
    CREATE TABLE block_trades(date TEXT, code TEXT, deal_price REAL,
      premium_ratio REAL, deal_amt REAL);
    CREATE TABLE news_articles(title TEXT, content TEXT, publish_time TEXT);
    INSERT INTO stocks VALUES('600000','浦发银行','SH','银行','股份制银行',
      '股份制银行','1999-11-10',0);
    INSERT INTO stock_daily VALUES('600000','2026-12-04',12.0,0.5,9e8,2.1);
    INSERT INTO valuation_daily VALUES('600000','2026-11-01',5.0,0.5,3e5,2e5,1.0);
    INSERT INTO finance_pit VALUES('indicator','600000.SH','2026-06-30',
      '2026-08-28','{"roe":0.92,"inc_revenue_year_on_year":-4.0,"eps":0.5}');
    INSERT INTO apocdata_announcements VALUES('600000','2026-12-02',
      '2026-12-02','其他','回购进展','高','neutral');
    INSERT INTO apocdata_announcements VALUES('600000','2026-12-05',
      '2026-12-05','其他','未来公告','高','neutral');
    INSERT INTO holder_number VALUES('600000','20260912','20260910',60705);
    INSERT INTO margin_trading VALUES('2026-12-03',1e12,2e10,3e8,1e12);
    INSERT INTO dragon_tiger VALUES('2026-12-01','600000','涨幅偏离',1e7,2e7,1e7);
    INSERT INTO block_trades VALUES('2026-12-02','600000',11.8,0.01,5e6);
    INSERT INTO news_articles VALUES('浦发银行 分红','内容','2026-12-03');
    """)
    c.commit()
    c.close()
    return str(path)


def test_dossier_reports_data_and_explicit_unknowns(db):
    report = dossier.build_dossier("600000", as_of=AS_OF, market_db=db)
    assert report["ok"] is True
    assert report["price"]["data"]["close"] == 12.0
    # 估值 33 天前 ⇒ stale，且明确写进 unknowns
    assert report["valuation"]["stale"] is True
    assert any(u.startswith("valuation_stale:") for u in report["unknowns"])
    # 公告只保留 <= as_of 的一条
    assert report["announcements"]["rows"] == 1
    assert report["announcements"]["data"][0]["title"] == "回购进展"
    # 基本面按 pubDate 截断
    assert report["fundamentals"]["data"]["pubDate"] == "2026-08-28"
    assert report["fundamentals"]["data"]["fields"]["roe"] == 0.92
    # 两融只给全市场口径
    assert report["margin"]["scope"] == "market"
    for token in ("per_symbol_margin_not_available", "dividend_history:no_table"):
        assert token in report["unknowns"]
    assert any("质押" in u for u in report["unknowns"])
    assert report["news"]["fragile"] is True
    assert report["news"]["name_match_count"] == 1


def test_future_pit_is_rejected_even_if_statdate_is_old(db):
    c = sqlite3.connect(db)
    c.execute("INSERT INTO finance_pit VALUES('indicator','600000.SH',"
              "'2026-09-30','2026-12-10','{\"roe\":1.5}')")
    c.commit()
    c.close()
    report = dossier.build_dossier("600000", as_of=AS_OF, market_db=db)
    assert report["fundamentals"]["data"]["pubDate"] == "2026-08-28"


def test_missing_sections_are_unknown_not_zero(db):
    c = sqlite3.connect(db)
    c.execute("INSERT INTO stocks VALUES('000002','测试','SZ','房地产',NULL,"
              "NULL,NULL,0)")
    c.commit()
    c.close()
    report = dossier.build_dossier("000002", as_of=AS_OF, market_db=db)
    assert report["ok"] is True
    assert report["valuation"] == {"ok": False,
                                   "source_table": "valuation_daily",
                                   "unknown": "no_rows"}
    assert report["announcements"]["unknown"] == "no_rows"
    assert "valuation_no_rows" in report["unknowns"]


def test_unknown_symbol_is_refused(db):
    report = dossier.build_dossier("999999", as_of=AS_OF, market_db=db)
    assert report["ok"] is False
    assert report["reason"] == "unknown_symbol"


def test_cli_writes_json_and_md(db, tmp_path, capsys):
    rc = cli.main(["--symbol", "600000", "--as-of", AS_OF, "--db", db,
                   "--logs-root", str(tmp_path / "logs")])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    json_path = Path(out["paths"]["json"])
    assert json_path.is_file()
    md = Path(out["paths"]["md"]).read_text(encoding="utf-8")
    assert "unknowns" in md and "不写 0" in md


def test_ask_routes_a_dossier_question(db):
    assert semantic.parse_question("600000 体检")["intent"] == "dossier"
    part = semantic._dossier("600000", db)
    assert part["ok"] is True
    labels = [f["label"] for f in part["facts"]]
    assert "名称" in labels and "估值" in labels
    assert "per_symbol_margin_not_available" in part["unknowns"]
