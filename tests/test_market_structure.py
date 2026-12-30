# -*- coding: utf-8 -*-
"""市场结构 / 题材雷达：公式封顶、入选边界、PIT 概念快照、持续性标签。

负控方向：
- 单项 +10% 不得把 40 分撑破（封顶 5%）；5×+4.9% 必须排在 1×+10% 之后；
- 3 个有效行情 / 10 个成员只有 7 个有行情 ⇒ 不入选（quotes/coverage 两条）；
- 未来日期的概念快照不得被 as_of 之前使用；过龄快照 ⇒ unknown；
- 不足 3 天 ⇒ insufficient_history（⛔ 不点亮徽标）。
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.analysis import market_structure as ms  # noqa: E402

DAYS = ["2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04"]


def _db(tmp_path) -> tuple[sqlite3.Connection, Path]:
    path = tmp_path / "m.db"
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript("""
    CREATE TABLE stocks(code TEXT PRIMARY KEY, name TEXT, industry_sw_l1 TEXT);
    CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL, pre_close REAL,
      change_pct REAL);
    CREATE TABLE concept_member_snapshot(snapshot_date TEXT, code TEXT,
      concept_name TEXT);
    """)
    return conn, path


@pytest.fixture()
def conn(tmp_path, monkeypatch):
    conn, _ = _db(tmp_path)
    monkeypatch.setattr(ms, "MIN_ROWS_PER_DAY", 3)  # 合成库不需要 1000 行
    return conn


def _stock(conn, code, industry, name=None):
    conn.execute("INSERT OR REPLACE INTO stocks VALUES(?,?,?)",
                 (code, name or f"股票{code}", industry))


def _day(conn, day, changes: dict[str, float]):
    for code, chg in changes.items():
        conn.execute("INSERT INTO stock_daily VALUES(?,?,?,?,?)",
                     (code, day, 10.0 * (1 + chg / 100), 10.0, chg))


def _five(conn, industry, chg, start=0, names=None):
    codes = []
    for i in range(5):
        code = f"{start + i + 1:06d}"
        _stock(conn, code, industry)
        codes.append(code)
    return codes


# ── 公式与入选边界 ─────────────────────────────────────────────────────────

def test_score_caps_and_eligibility(conn):
    # A: 5×+10%（涨停）⇒ 满分；B: 5×+4.9% ⇒ 59.2，排在 A 之后
    a = _five(conn, "A", 10.0, start=0)
    b = _five(conn, "B", 4.9, start=10)
    # C: 3 个有效行情 ⇒ quotes<5
    c = _five(conn, "C", 10.0, start=20)[:3]
    # D: 10 个成员只有 7 个有行情 ⇒ coverage 70%
    d = []
    for i in range(10):
        code = f"{31 + i:06d}"
        _stock(conn, code, "D")
        d.append(code)
    # E: 全跌 ⇒ avg<=0
    e = _five(conn, "E", -1.0, start=50)
    _day(conn, DAYS[0], {**{x: 10.0 for x in a}, **{x: 4.9 for x in b},
                         **{x: 10.0 for x in c},
                         **{x: 3.0 for x in d[:7]},
                         **{x: -1.0 for x in e}})
    conn.commit()

    out = ms.theme_scores(conn, ms.industry_members(conn), DAYS[0], top_n=10)
    rows = {r["theme"]: r for r in out["themes"]}
    assert rows["A"]["score"] == pytest.approx(100.0)
    assert rows["A"]["avg_change"] == pytest.approx(10.0)  # 原始值照实记
    assert rows["B"]["score"] == pytest.approx(59.2)
    assert rows["A"]["rank"] == 1 and rows["B"]["rank"] == 2
    assert rows["C"]["eligible"] is False and "quotes<5" in rows["C"]["ineligible_reasons"]
    assert rows["D"]["eligible"] is False and "coverage<80%" in rows["D"]["ineligible_reasons"]
    assert rows["E"]["eligible"] is False and "avg<=0" in rows["E"]["ineligible_reasons"]
    assert out["top"][:2] == ["A", "B"]


def test_one_member_plus_ten_percent_cannot_beat_five_at_49(conn):
    """封顶 5%：1 只 +10% 的均值被截到 5%，不得压过 5×+4.9% 的宽度。"""
    one = ["000001"]
    _stock(conn, "000001", "ONE")
    five = _five(conn, "FIVE", 4.9, start=100)
    _day(conn, DAYS[0], {"000001": 10.0, **{x: 4.9 for x in five}})
    conn.commit()
    rows = {r["theme"]: r for r in
            ms.theme_scores(conn, ms.industry_members(conn), DAYS[0])["themes"]}
    assert rows["ONE"]["eligible"] is False          # 只有 1 个行情
    assert rows["FIVE"]["score"] > 40.0


def test_half_up_is_the_inclusive_boundary(conn):
    codes = _five(conn, "HALF", 0.0, start=200)
    changes = {codes[0]: 5.0, codes[1]: 5.0, codes[2]: 5.0,
               codes[3]: -1.0, codes[4]: -1.0}
    _day(conn, DAYS[0], changes)
    conn.commit()
    row = next(r for r in ms.theme_scores(
        conn, ms.industry_members(conn), DAYS[0])["themes"]
               if r["theme"] == "HALF")
    assert row["up_ratio"] == pytest.approx(0.6)
    assert row["eligible"] is True


def test_unknown_industry_is_not_a_bucket(conn):
    _stock(conn, "000001", None)
    _stock(conn, "000002", "  ")
    _stock(conn, "000003", "银行")
    groups = ms.industry_members(conn)
    assert set(groups) == {"银行"}


def test_limit_up_uses_the_st_prefix(conn):
    _stock(conn, "000001", "X", name="ST某某")
    _stock(conn, "000002", "X", name="某某股份")
    _day(conn, DAYS[0], {"000001": 5.0, "000002": 5.0})
    conn.commit()
    quotes = ms._quotes(conn, DAYS[0])
    assert quotes["000001"]["limit_up"] is True    # 主板 ST：5% 板
    assert quotes["000002"]["limit_up"] is False   # 主板普通：10% 板


# ── 概念/题材：没有 EM 归属表时必须明确 unknown ───────────────────────────

def test_concept_block_is_unknown_without_em_membership(conn, tmp_path,
                                                        monkeypatch):
    a = _five(conn, "A", 10.0, start=0)
    _day(conn, DAYS[-1], {x: 10.0 for x in a})
    conn.commit()
    conn.close()
    monkeypatch.setattr("src.analysis.market_breadth.compute_daily_breadth",
                        lambda day: {"up": 1})
    monkeypatch.setattr("src.analysis.regime.compute_market_breadth",
                        lambda asof=None: 0.5)
    monkeypatch.setattr("src.analysis.short_term_sentiment.get_sentiment_cycle",
                        lambda day: {"cycle": "x"})
    monkeypatch.setattr("src.analysis.short_term_sentiment.sentiment_temperature",
                        lambda day: {"temperature": 50})
    report = ms.build_structure(DAYS[-1], market_db=str(tmp_path / "m.db"))
    assert report["themes"]["concept"]["mode"] == "unknown"
    assert report["themes"]["concept"]["reason"] == "no_em_board_table"
    assert "no_em_board_table" in report["unknowns"]


def test_concept_block_uses_em_membership(conn, tmp_path, monkeypatch):
    from src.analysis import board_membership as bm
    conn.executescript("""
    CREATE TABLE em_board_membership_snapshot(snapshot_date TEXT, code TEXT,
      board_code TEXT, board_name TEXT, src TEXT DEFAULT 'em');
    """)
    codes = _five(conn, "银行", 10.0, start=300)
    for i, code in enumerate(codes):
        conn.execute("INSERT INTO em_board_membership_snapshot VALUES(?,?,?,?,?)",
                     (DAYS[-1], code, f"BK{i}", "题材X", "em"))
        conn.execute("INSERT INTO em_board_membership_snapshot VALUES(?,?,?,?,?)",
                     (DAYS[-1], code, f"BKR{i}", "本地板块", "em"))
    _day(conn, DAYS[-1], {x: 10.0 for x in codes})
    conn.commit()
    conn.close()
    monkeypatch.setattr(bm, "MIN_STOCKS", 3)
    monkeypatch.setattr("src.analysis.market_breadth.compute_daily_breadth",
                        lambda day: {"up": 1})
    monkeypatch.setattr("src.analysis.regime.compute_market_breadth",
                        lambda asof=None: 0.5)
    monkeypatch.setattr("src.analysis.short_term_sentiment.get_sentiment_cycle",
                        lambda day: {"cycle": "x"})
    monkeypatch.setattr("src.analysis.short_term_sentiment.sentiment_temperature",
                        lambda day: {"temperature": 50})
    report = ms.build_structure(DAYS[-1], market_db=str(tmp_path / "m.db"))
    block = report["themes"]["concept"]
    assert block["mode"] == "em_boards"
    assert block["source"] == "em_slist"
    assert block["boards"] == 1                 # 本地板块被过滤
    assert block["scores"]["top"] == ["题材X"]


def test_concept_block_prefers_the_ths_web_snapshot(conn, tmp_path, monkeypatch):
    from src.analysis import board_membership as bm
    conn.executescript("""
    CREATE TABLE ths_web_membership_snapshot(snapshot_date TEXT, code TEXT,
      concept_name TEXT, source TEXT DEFAULT 'iwencai_web');
    """)
    codes = _five(conn, "银行", 10.0, start=400)
    for code in codes:
        conn.execute("INSERT INTO ths_web_membership_snapshot VALUES(?,?,?,?)",
                     (DAYS[-1], code, "THS题材", "iwencai_web"))
    _day(conn, DAYS[-1], {x: 10.0 for x in codes})
    conn.commit()
    conn.close()
    monkeypatch.setattr(bm, "MIN_STOCKS", 3)
    monkeypatch.setattr("src.analysis.market_breadth.compute_daily_breadth",
                        lambda day: {"up": 1})
    monkeypatch.setattr("src.analysis.regime.compute_market_breadth",
                        lambda asof=None: 0.5)
    monkeypatch.setattr("src.analysis.short_term_sentiment.get_sentiment_cycle",
                        lambda day: {"cycle": "x"})
    monkeypatch.setattr("src.analysis.short_term_sentiment.sentiment_temperature",
                        lambda day: {"temperature": 50})
    report = ms.build_structure(DAYS[-1], market_db=str(tmp_path / "m.db"))
    block = report["themes"]["concept"]
    assert block["mode"] == "ths_web"
    assert block["source"] == "iwencai_web"
    assert block["scores"]["top"] == ["THS题材"]


def test_concept_persistence_lights_after_three_full_days(conn, tmp_path,
                                                          monkeypatch):
    from src.analysis import board_membership as bm
    conn.executescript("""
    CREATE TABLE em_board_membership_snapshot(snapshot_date TEXT, code TEXT,
      board_code TEXT, board_name TEXT, src TEXT DEFAULT 'em');
    """)
    strong = _five(conn, "其他", 10.0, start=500)
    weak = _five(conn, "其他", -1.0, start=600)
    for day in DAYS[1:]:
        for code in strong:
            conn.execute("INSERT INTO em_board_membership_snapshot VALUES(?,?,?,?,?)",
                         (day, code, "BK1", "强势题材", "em"))
        for code in weak:
            conn.execute("INSERT INTO em_board_membership_snapshot VALUES(?,?,?,?,?)",
                         (day, code, "BK2", "弱势题材", "em"))
        _day(conn, day, {**{c: 10.0 for c in strong},
                         **{c: -1.0 for c in weak}})
    conn.commit()
    monkeypatch.setattr(bm, "MIN_STOCKS", 3)
    monkeypatch.setattr(ms, "MIN_ROWS_PER_DAY", 3)
    out = ms.concept_persistence(conn, "em_slist", DAYS[-1], top_n=10)
    assert out["state"] == "ok"
    assert out["labels"]["强势题材"]["state"] == "main_uptrend"
    assert out["labels"]["强势题材"]["top_days"] == 3
    assert "弱势题材" not in out["labels"]      # 每日 avg<=0，永不入选

    # 只有 2 天 ⇒ insufficient_history
    short = ms.concept_persistence(conn, "em_slist", DAYS[2], top_n=10)
    assert short["state"] == "insufficient_history"
    conn.close()


# ── 持续性（只给行业）──────────────────────────────────────────────────────

def test_insufficient_history_does_not_badge(conn):
    a = _five(conn, "A", 10.0, start=0)
    _day(conn, DAYS[0], {x: 10.0 for x in a})
    _day(conn, DAYS[1], {x: 10.0 for x in a})
    conn.commit()
    out = ms.persistence(conn, ms.industry_members(conn), DAYS[1])
    assert out["state"] == "insufficient_history"
    assert "main_uptrend" not in out


def test_main_uptrend_needs_two_of_three_days(conn):
    a = _five(conn, "A", 10.0, start=0)
    b = _five(conn, "B", 1.0, start=10)
    # 三天里 A 都是满分（≥75）且第一
    for day in DAYS[1:]:
        _day(conn, day, {**{x: 10.0 for x in a}, **{x: 1.0 for x in b}})
    conn.commit()
    out = ms.persistence(conn, ms.industry_members(conn), DAYS[-1], top_n=10)
    assert out["state"] == "ok"
    assert out["labels"]["A"]["top_days"] == 3
    assert "A" in out["main_uptrend"]
    assert "B" not in out["main_uptrend"]


# ── 报告与落盘 ─────────────────────────────────────────────────────────────

def test_build_structure_records_unknowns(conn, tmp_path, monkeypatch):
    a = _five(conn, "A", 10.0, start=0)
    _day(conn, DAYS[-1], {x: 10.0 for x in a})
    conn.commit()
    conn.close()

    monkeypatch.setattr("src.analysis.market_breadth.compute_daily_breadth",
                        lambda day: None)
    monkeypatch.setattr("src.analysis.regime.compute_market_breadth",
                        lambda asof=None: None)
    def _boom(_day):
        raise RuntimeError("no sentiment")
    monkeypatch.setattr("src.analysis.short_term_sentiment.get_sentiment_cycle",
                        _boom)
    report = ms.build_structure(DAYS[-1], market_db=str(tmp_path / "m.db"))
    assert report["status"] == "alert"
    assert "breadth_none" in report["unknowns"]
    assert any("sentiment_unavailable" in u for u in report["unknowns"])


def test_no_eligible_theme_is_a_valid_state_not_a_broken_report(conn, tmp_path,
                                                                monkeypatch):
    """普跌日：广度算得出、但没有行业入选 ⇒ ok + note，⛔ 不是 alert。"""
    codes = _five(conn, "DOWN", -2.0, start=0)
    _day(conn, DAYS[-1], {x: -2.0 for x in codes})
    conn.commit()
    conn.close()
    monkeypatch.setattr("src.analysis.market_breadth.compute_daily_breadth",
                        lambda day: {"up": 10, "down": 6000})
    monkeypatch.setattr("src.analysis.regime.compute_market_breadth",
                        lambda asof=None: 0.1)
    monkeypatch.setattr("src.analysis.short_term_sentiment.get_sentiment_cycle",
                        lambda day: {"cycle": "退潮期"})
    monkeypatch.setattr("src.analysis.short_term_sentiment.sentiment_temperature",
                        lambda day: {"temperature": 10})
    report = ms.build_structure(DAYS[-1], market_db=str(tmp_path / "m.db"))
    assert report["status"] == "ok"
    assert report["note"] == "no_eligible_theme"
    assert report["themes"]["industry"]["eligible"] == 0


def test_write_structure_outputs_files_and_panel(conn, tmp_path):
    a = _five(conn, "A", 10.0, start=0)
    _day(conn, DAYS[-1], {x: 10.0 for x in a})
    conn.commit()
    conn.close()
    report = ms.build_structure(DAYS[-1], market_db=str(tmp_path / "m.db"))
    paths = ms.write_structure(report, logs_root=tmp_path / "logs")
    assert Path(paths["json"]).is_file() and Path(paths["md"]).is_file()
    panel = json.loads(Path(paths["panel"]).read_text(encoding="utf-8"))
    assert panel["as_of"] == DAYS[-1]
    assert panel["top_industries"][0]["theme"] == "A"
    md = Path(paths["md"]).read_text(encoding="utf-8")
    assert "不构成买卖信号" in md
