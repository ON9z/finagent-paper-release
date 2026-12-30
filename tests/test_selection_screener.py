"""S1 screener — specification, filters, coverage gate and explainability.

The real panel loader needs a full market database, so these tests replace
``_load_live_panel`` and ``_listing_ages`` with deterministic fixtures. The
filter/score/output logic — the part that can silently produce a wrong ranking
— is exercised for real.
"""
from __future__ import annotations

import json

import pandas as pd
import pytest

from src.selection import screener


AS_OF = "2026-12-04"
DATES = ["2026-12-02", "2026-12-03", AS_OF]


def _panel():
    rows = []

    def add(symbol, closes, *, amounts=1.0e8, pre=10.0, st=False,
            industry="银行", list_date="2020-01-01", delist=None):
        for day, close in zip(DATES, closes):
            rows.append({
                "date": pd.Timestamp(day), "symbol": symbol,
                "open": close, "high": close, "low": close, "close": close,
                "pre_close": pre, "volume": 1_000_000, "amount": amounts,
                "is_st": st, "industry": industry,
                "list_date": list_date, "delist_date": delist,
            })

    add("600000", [10.0, 10.0, 10.0])
    add("000001", [10.0, 10.0, 10.1])
    add("300001", [10.0, 10.0, 11.0])          # 20% board: +10% is not a limit
    add("600002", [10.0, 10.0, 11.0])          # main board: +10% is a limit
    add("000002", [10.0, 10.0, 10.2], st=True)  # ST: excluded by default
    add("600001", [10.0, 10.0, 10.0], list_date="2026-12-01")  # too new
    return pd.DataFrame(rows)


def _spec(**over):
    spec = {
        "screen_version": 1,
        "universe": "main",
        "as_of": AS_OF,
        "filters": {"min_amount": 5.0e7, "max_price": 200.0,
                    "exclude_st": True, "exclude_limit_up": True,
                    "min_list_days": 60},
        "score": {"terms": [{"factor": "ret", "params": {"days": 1},
                             "weight": 1.0, "transform": "z"}],
                  "winsor": [0.0, 1.0]},
        "top_n": 3,
    }
    spec.update(over)
    return spec


@pytest.fixture
def patched(monkeypatch):
    panel = _panel()
    monkeypatch.setattr(screener, "_load_live_panel",
                        lambda *a, **k: (panel, DATES, len(panel)))
    # 600001 is 3 trading days old; everything else is old enough.
    monkeypatch.setattr(screener, "_listing_ages",
                        lambda db, as_of, list_dates: {
                            "2020-01-01": 1000, "2026-12-01": 3})
    return panel


def test_validate_rejects_unknown_keys_and_factors():
    with pytest.raises(screener.ScreenSpecInvalid):
        screener.validate_screen_spec(_spec(bogus=1))
    with pytest.raises(screener.ScreenSpecInvalid):
        screener.validate_screen_spec(_spec(score={
            "terms": [{"factor": "not_a_factor", "params": {},
                       "weight": 1, "transform": "z"}], "winsor": [0.0, 1.0]}))
    with pytest.raises(screener.ScreenSpecInvalid):
        screener.validate_screen_spec(_spec(score={
            "terms": [{"factor": "ret", "params": {"days": 1},
                       "weight": 0, "transform": "z"}], "winsor": [0.0, 1.0]}))
    with pytest.raises(screener.ScreenSpecInvalid):
        screener.validate_screen_spec(_spec(top_n=0))


def test_screen_ranks_and_explains(patched):
    result = screener.run_screen(_spec(), market_db="/nonexistent.db",
                                 out_dir=None, dry_run=True)

    assert result["ok"] is True
    symbols = [row["symbol"] for row in result["rows"]]
    # ST and the too-new listing are gone; the 20% board survives +10% while
    # the main board at +10% is limit-up and excluded.
    assert symbols == ["300001", "000001", "600000"]
    top = result["rows"][0]
    # brief 的顶层形状与逐项解释键（value/z/contribution/source_table）
    assert result["as_of"] == AS_OF and result["spec_hash"]
    assert set(top["terms"][0]) == {
        "factor", "value", "z", "contribution", "source_table"}
    assert top["terms"][0]["source_table"] == "stock_daily_qfq"
    # winsor=[0,1] ⇒ 裁剪不触发 ⇒ 贡献和严格等于分数
    assert sum(term["contribution"] for term in top["terms"]) == pytest.approx(
        top["score"])
    assert top["terms"][0]["factor"] == "ret"
    assert result["meta"]["coverage"] == 1.0
    assert result["meta"]["purpose"] == "live_screen"
    assert result["meta"]["survivorship_bias"] is True
    assert result["meta"]["universe_source"] == "as_of_traded"
    assert result["meta"]["filter_counts"]["limit_up_removed"] >= 1


def test_low_coverage_is_not_an_empty_success(patched):
    # 60-day momentum cannot be computed on a 3-date fixture -> all NaN.
    spec = _spec(score={"terms": [{"factor": "ret", "params": {"days": 60},
                                   "weight": 1.0, "transform": "z"}],
                        "winsor": [0.0, 1.0]})

    result = screener.run_screen(spec, market_db="/nonexistent.db",
                                 out_dir=None, dry_run=True)

    assert result["ok"] is False
    assert result["reason"] == "low_coverage"
    assert result["rows"] == []


def test_all_st_universe_is_empty_not_success(patched, monkeypatch):
    panel = _panel()
    panel["is_st"] = True
    monkeypatch.setattr(screener, "_load_live_panel",
                        lambda *a, **k: (panel, DATES, len(panel)))

    result = screener.run_screen(_spec(), market_db="/nonexistent.db",
                                 out_dir=None, dry_run=True)

    assert result["ok"] is False
    assert result["reason"] == "empty_universe"


def test_dry_run_writes_nothing(patched, tmp_path):
    out = tmp_path / "out"
    panel_dir = tmp_path / "panel"
    screener.run_screen(_spec(), market_db="/nonexistent.db",
                        out_dir=str(out), panel_dir=str(panel_dir),
                        dry_run=True)
    assert not out.exists() and not panel_dir.exists()


def test_persist_writes_canonical_pointer_and_panel_summary(patched, tmp_path):
    out = tmp_path / "out"
    panel_dir = tmp_path / "panel"
    result = screener.run_screen(_spec(), market_db="/nonexistent.db",
                                 out_dir=str(out), panel_dir=str(panel_dir))
    canonical = json.loads((out / f"{AS_OF}.json").read_text(encoding="utf-8"))
    latest = json.loads((out / "latest.json").read_text(encoding="utf-8"))
    panel = json.loads((panel_dir / "selection.json").read_text(encoding="utf-8"))

    assert canonical["rows"][0]["symbol"] == result["rows"][0]["symbol"]
    assert canonical["as_of"] == AS_OF and canonical["spec_hash"]
    # latest 只是指针，不复制 canonical
    assert latest["as_of"] == AS_OF and latest["path"] == f"{AS_OF}.json"
    assert "rows" not in latest and "meta" not in latest
    # YAGNI：不再写每日 markdown
    assert not (out / f"{AS_OF}.md").exists()
    # 面板摘要保留全部排名行、不带 terms，并带窗口来源
    assert "spec_hash" in panel and len(panel["rows"]) == len(result["rows"])
    assert panel["rows"] and "terms" not in panel["rows"][0]
    assert panel["survivorship_bias"] is True
    assert panel["mode"] == "close" and panel["partial_day"] is False
    assert panel["panel_filename"] == "selection.json"


def test_listing_age_uses_full_calendar(patched):
    result = screener.run_screen(_spec(), market_db="/nonexistent.db",
                                 out_dir=None, dry_run=True)
    assert "600001" not in [row["symbol"] for row in result["rows"]]


def test_universe_is_as_of_traded_not_the_stocks_snapshot(monkeypatch):
    """顾问裁决：universe = as_of 当日有成交的代码，⛔ 不是 stocks 快照。"""
    panel = _panel()
    # 600003 在 as_of 前两日有行、当日停牌（无当日行）；600000 当日 amount=0。
    extra = []
    for d in DATES[:-1]:
        extra.append({
            "date": pd.Timestamp(d), "symbol": "600003", "open": 10.0,
            "high": 10.0, "low": 10.0, "close": 10.0, "pre_close": 10.0,
            "volume": 1_000_000, "amount": 1.0e8, "is_st": False,
            "industry": "银行", "list_date": "2020-01-01", "delist_date": None})
    panel = pd.concat([panel, pd.DataFrame(extra)], ignore_index=True)
    panel.loc[(panel["symbol"] == "600000")
              & (panel["date"] == pd.Timestamp(AS_OF)), "amount"] = 0.0

    monkeypatch.setattr(screener, "_load_live_panel",
                        lambda *a, **k: (panel, DATES, len(panel)))
    monkeypatch.setattr(screener, "_listing_ages",
                        lambda db, as_of, list_dates: {
                            "2020-01-01": 1000, "2026-12-01": 3})

    result = screener.run_screen(_spec(), market_db="/nonexistent.db",
                                 out_dir=None, dry_run=True)

    counts = result["meta"]["filter_counts"]
    # 6 个原有代码当日有行情，其中 600000 成交额为 0 ⇒ 停牌；600003 无当日行。
    assert result["meta"]["universe_n"] == 5
    assert counts["suspended_removed"] == 1
    symbols = [row["symbol"] for row in result["rows"]]
    assert "600000" not in symbols and "600003" not in symbols


def test_later_delisting_is_kept(patched, monkeypatch):
    """as_of 之后才退市的股票必须留在 universe 里（顾问裁决）。"""
    panel = _panel()
    panel.loc[panel["symbol"] == "600000", "delist_date"] = "2026-12-31"
    monkeypatch.setattr(screener, "_load_live_panel",
                        lambda *a, **k: (panel, DATES, len(panel)))

    result = screener.run_screen(_spec(), market_db="/nonexistent.db",
                                 out_dir=None, dry_run=True)
    assert "600000" in [row["symbol"] for row in result["rows"]]


def test_winsor_does_not_flatten_the_ranking(monkeypatch):
    """With a 6k universe the top 1% is ~60 names; winsorizing the composite
    before ranking makes the top-20 a tie. Ranking must use the raw score."""
    dates = ["2026-12-03", "2026-12-04"]
    rows = []
    for i in range(2000):
        for day, close in zip(dates, (10.0, 10.0 + i * 0.001)):
            rows.append({
                "date": pd.Timestamp(day), "symbol": f"S{i:05d}",
                "open": close, "high": close, "low": close, "close": close,
                "pre_close": 10.0, "volume": 1e6, "amount": 1e8,
                "is_st": False, "industry": "银行",
                "list_date": "2020-01-01", "delist_date": None,
            })
    panel = pd.DataFrame(rows)
    monkeypatch.setattr(screener, "_load_live_panel",
                        lambda *a, **k: (panel, dates, len(panel)))
    monkeypatch.setattr(screener, "_listing_ages",
                        lambda db, as_of, ld: {"2020-01-01": 1000})
    spec = _spec(top_n=20)
    spec["score"]["winsor"] = [0.01, 0.99]
    # Keep every name eligible so the top 20 really are the clipped 99th pct.
    spec["filters"]["exclude_limit_up"] = False
    spec["filters"]["max_price"] = 1000.0

    result = screener.run_screen(spec, market_db="/nonexistent.db",
                                 out_dir=None, dry_run=True)

    scores = [row["score"] for row in result["rows"]]
    winsorized = [row["score_winsorized"] for row in result["rows"]]
    assert len(set(scores)) == 20, "raw ranking must not be a tie"
    assert len(set(winsorized)) == 1, "the display winsor is expected to clip"


def test_registry_gate_is_fail_closed(tmp_path):
    import sqlite3
    p = tmp_path / "m.db"
    c = sqlite3.connect(p)
    c.executescript("""
    CREATE TABLE factor_registry(factor TEXT, state TEXT);
    INSERT INTO factor_registry VALUES('ret','dead');
    INSERT INTO factor_registry VALUES('idio_vol','observing');
    """)
    c.commit()
    c.close()
    assert screener.registry_states(str(p), ["ret", "idio_vol", "missing"]) == {
        "ret": "dead", "idio_vol": "observing", "missing": "missing"}
    # 表不存在 ⇒ missing，不是 ok
    assert screener.registry_states(str(tmp_path / "nope.db"), ["ret"]) == {
        "ret": "missing"}


def test_short_selection_fails_closed(patched):
    result = screener.run_screen(_spec(top_n=10), market_db="/nonexistent.db",
                                 out_dir=None, dry_run=True)
    assert result["ok"] is False
    assert result["reason"] == "insufficient_eligible"
    assert result["rows"] == []
    assert result["meta"]["eligible_n"] == 3


def test_term_coverage_is_visible(patched):
    result = screener.run_screen(_spec(), market_db="/nonexistent.db",
                                 out_dir=None, dry_run=True)
    assert result["meta"]["term_coverage"]["ret"] == 1.0


def test_window_summary_does_not_touch_selection_json(patched, tmp_path):
    out = tmp_path / "out"
    panel_dir = tmp_path / "panel"
    screener.run_screen(_spec(), market_db="/nonexistent.db",
                        out_dir=str(out), panel_dir=str(panel_dir),
                        panel_filename="selection_intraday.json")
    assert (panel_dir / "selection_intraday.json").is_file()
    assert not (panel_dir / "selection.json").exists()
    data = json.loads((panel_dir / "selection_intraday.json")
                      .read_text(encoding="utf-8"))
    assert data["mode"] == "intraday" and data["partial_day"] is True
