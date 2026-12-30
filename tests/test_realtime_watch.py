"""S3 realtime watch — rules, sliding quiet window, no-data honesty.

Synthetic minute bars make the rules deterministic; the dedup tests pin the
difference between a fixed cooldown and the sliding quiet window (the former
re-alerts on a sustained anomaly).
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta

from src.realtime import watch


def _market(path):
    c = sqlite3.connect(str(path))
    c.executescript("""
    CREATE TABLE stock_daily(code TEXT, date TEXT, close REAL, pre_close REAL,
      amount REAL);
    CREATE TABLE stocks(code TEXT PRIMARY KEY, name TEXT, industry_sw_l1 TEXT,
      is_st INTEGER);
    """)
    # Prior close (2026-12-03) = 10 for every symbol.
    for code in ("600000", "600001", "300001", "600003"):
        c.execute("INSERT INTO stock_daily VALUES(?, '2026-12-03', 10, 10, 1e8)",
                  (code,))
    c.executemany("INSERT INTO stocks VALUES(?, ?, '银行', 0)", [
        ("600000", "PFYH"), ("600001", "OTHER"), ("300001", "CYB"),
        ("600003", "SEAL")])
    c.commit()
    c.close()


def _minute(path):
    c = sqlite3.connect(str(path))
    c.execute("CREATE TABLE minute_bars(code TEXT, timestamp TEXT, close REAL,"
              " volume REAL, amount REAL, PRIMARY KEY(code, timestamp))")
    bars = []
    # 600000: flat 10.0, then a sharp step to 10.8 in the last five minutes;
    # volume spikes with it.
    for minute in range(30, 41):
        price = 10.0 if minute <= 35 else 10.8
        vol = 1_000 if minute < 35 else 20_000
        bars.append(("600000", f"2026-12-04 09:{minute}", price, vol, price * vol))
    # 600001: flat.
    for minute in range(30, 41):
        bars.append(("600001", f"2026-12-04 09:{minute}", 10.0, 1_000, 10_000))
    # 300001: 20% board, +10% is not a limit; drifts to 11.0.
    for i, minute in enumerate(range(30, 41)):
        bars.append(("300001", f"2026-12-04 09:{minute}", 10.0 + 0.1 * i,
                     1_000, 10_000))
    # 600003: main board, touches 11.0 (sealed) then breaks to 10.5.
    for i, minute in enumerate(range(30, 41)):
        price = 11.0 if minute <= 35 else 10.5
        bars.append(("600003", f"2026-12-04 09:{minute}", price, 1_000, 10_000))
    c.executemany("INSERT INTO minute_bars VALUES(?, ?, ?, ?, ?)", bars)
    c.commit()
    c.close()


def _dbs(tmp_path):
    market, minute = tmp_path / "market.db", tmp_path / "minute.db"
    _market(market)
    _minute(minute)
    return str(market), str(minute)


def _scan(tmp_path, at="2026-12-04T09:40"):
    market, minute = _dbs(tmp_path)
    return watch.scan_once(datetime.fromisoformat(at), minute_db=minute,
                           market_db=market, lookback_minutes=40)


def test_rules_are_detected(tmp_path):
    result = _scan(tmp_path)
    assert result["meta"]["status"] == "ok"
    rules = {(a["symbol"], a["rule"]) for a in result["alerts"]}
    assert ("600000", "move_5m") in rules
    assert ("600000", "volume_spike") in rules
    assert ("600003", "limit_open") in rules
    # 300001 (+10% on a 20% board) must NOT be treated as limit-up.
    assert not any(a["symbol"] == "300001" and a["rule"].startswith("limit")
                   for a in result["alerts"])


def test_no_minute_bars_is_not_no_anomalies(tmp_path):
    market = tmp_path / "market.db"
    minute = tmp_path / "empty.db"
    _market(market)
    sqlite3.connect(str(minute)).execute(
        "CREATE TABLE minute_bars(code TEXT, timestamp TEXT, close REAL,"
        " volume REAL, amount REAL)").connection.commit()
    result = watch.scan_once(datetime.fromisoformat("2026-12-04T09:40"),
                             minute_db=str(minute), market_db=str(market))
    assert result["meta"]["status"] == "no_minute_data"
    assert result["alerts"] == []


def _alert(at: datetime, rule="move_5m"):
    return {"date": at.date().isoformat(), "symbol": "600000", "rule": rule,
            "ts": at.isoformat(timespec="seconds")}


def test_sliding_quiet_window_folds_a_sustained_anomaly():
    t0 = datetime.fromisoformat("2026-12-04T09:30")
    state = {}
    emitted = 0
    for minutes in (0, 10, 20, 29, 50):
        result = watch.apply_dedup([_alert(t0 + timedelta(minutes=minutes))],
                                   state, now=t0 + timedelta(minutes=minutes))
        state = result["state"]
        emitted += len(result["emit"])
    # 29 -> 50 is 21 minutes after the last sighting: still folded.
    assert emitted == 1
    # 31 minutes of quiet: a new alert opens.
    result = watch.apply_dedup([_alert(t0 + timedelta(minutes=81))], state,
                               now=t0 + timedelta(minutes=81))
    assert len(result["emit"]) == 1


def test_daily_cap_suppresses_new_opens():
    t0 = datetime.fromisoformat("2026-12-04T09:30")
    alerts = [{"date": "2026-12-04", "symbol": f"S{i}", "rule": "move_5m",
               "ts": t0.isoformat(timespec="seconds")} for i in range(3)]
    result = watch.apply_dedup(alerts, {}, now=t0, daily_cap=2)
    assert len(result["emit"]) == 2
    assert result["suppressed"] == 1


def test_event_rule_is_fresh_gated_and_dedups_by_event_id(tmp_path):
    market = tmp_path / "market.db"
    _market(market)
    c = sqlite3.connect(str(market))
    c.execute("CREATE TABLE apocdata_announcements(symbol TEXT, ann_date TEXT,"
              " publish_time TEXT, importance INTEGER, sentiment_ai TEXT,"
              " title TEXT, url TEXT)")
    # 足够的交易日，让 11-01 的公告变成 >5 个交易日陈旧
    import pandas as pd
    for d in pd.bdate_range("2026-11-02", "2026-12-04"):
        c.execute("INSERT INTO stock_daily VALUES('600000', ?, 10, 10, 1e8)",
                  (d.strftime("%Y-%m-%d"),))
    c.execute("INSERT INTO apocdata_announcements VALUES"
              "('600000','2026-12-04','2026-12-04 09:00:00',5,'利空',"
              "'立案调查','http://x')")
    c.commit()
    c.close()
    empty_minute = tmp_path / "minute.db"
    c = sqlite3.connect(str(empty_minute))
    c.execute("CREATE TABLE minute_bars(code TEXT, timestamp TEXT, close REAL,"
              " volume REAL, amount REAL, PRIMARY KEY(code, timestamp))")
    c.commit()
    c.close()
    now = datetime(2026, 12, 5, 9, 40)
    scanned = watch.scan_once(now, minute_db=str(empty_minute),
                              market_db=str(market), enable_events=True)
    assert scanned["meta"]["status"] == "no_minute_data"
    assert scanned["meta"]["event"]["status"] == "ok"
    events = [a for a in scanned["alerts"] if a["rule"] == "event"]
    assert len(events) == 1 and events[0]["symbol"] == "600000"
    # 陈旧 ⇒ 不告警（meta 可见 fail）
    c = sqlite3.connect(str(market))
    c.execute("UPDATE apocdata_announcements SET ann_date='2026-11-01',"
              " publish_time='2026-11-01 09:00:00'")
    c.commit()
    c.close()
    stale = watch.scan_once(now, minute_db=str(empty_minute),
                            market_db=str(market), enable_events=True)
    assert stale["meta"]["event"]["status"] == "fail"
    assert not [a for a in stale["alerts"] if a["rule"] == "event"]
    # 同 event_id 折叠；同票两条不同公告不折叠
    base = {"date": "2026-12-05", "symbol": "600000", "rule": "event",
            "event_id": "600000|2026-12-04|A"}
    other = dict(base, event_id="600000|2026-12-04|B")
    out = watch.apply_dedup([base, dict(base), other], {}, now=now)
    assert len(out["emit"]) == 2
    assert out["folded"] == 1


def test_build_breadth_counts_and_movers():
    breadth = watch.build_breadth(
        {"600000": 0.05, "000001": -0.02, "600001": 0.0},
        {"600000": 10.0, "000001": 10.0, "600001": 10.0},
        {"600000": 10.5, "000001": 9.8, "600001": 10.0},
        {"600000": "浦发银行", "000001": "平安银行", "600001": "X"},
        "2026-12-08")
    assert breadth["codes"] == 3
    assert (breadth["up"], breadth["down"], breadth["flat"]) == (1, 1, 1)
    assert breadth["median_change"] == 0.0
    assert breadth["top_gainers"][0]["symbol"] == "600000"
    assert breadth["top_losers"][0]["symbol"] == "000001"


def test_session_only_skips_weekend():
    assert watch.main(["--session-only", "--now", "2026-12-06T12:00:00",
                       "--dry-run"]) == 0


def test_in_session_has_close_grace():
    assert watch._in_session(datetime(2026, 12, 9, 15, 0, 40))
    assert watch._in_session(datetime(2026, 12, 9, 15, 5, 0))
    assert not watch._in_session(datetime(2026, 12, 9, 15, 5, 40))
    assert not watch._in_session(datetime(2026, 12, 9, 15, 6))
    assert not watch._in_session(datetime(2026, 12, 9, 11, 31))
    assert not watch._in_session(datetime(2026, 12, 12, 10, 0))
