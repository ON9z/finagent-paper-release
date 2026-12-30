# -*- coding: utf-8 -*-
"""Intraday anomaly watch: rules, sliding-window dedup, no orders.

Design notes
------------
* **Hints, not orders.** Alerts reuse the shape of ``SignalEngine``'s signal
  dicts, but nothing here touches the gateway, the ledger or a portfolio.
* **Sliding quiet window** (Sift's Alerter pattern): the first occurrence of a
  ``(date, symbol, rule)`` opens an alert; every recurrence inside the quiet
  window is *folded* into that alert and refreshes ``last_seen`` (the window
  runs from the latest sighting, not the first). A new alert is opened only
  after a full quiet window with no recurrence. A fixed cooldown from the first
  sighting would re-alert every N minutes on a sustained anomaly.
* **"No data" is not "no anomalies".** A scan with no minute bars returns
  ``status="no_minute_data"``; callers must not read the empty alert list as a
  quiet market.
* The watch is read-only; push notifications are opt-in and aggregated.
"""
from __future__ import annotations

import json
import math
import os
import sqlite3
from datetime import date, datetime, time, timedelta
from pathlib import Path

from src.agent.pretrade import limit_pct
from src.utils.st_filter import is_st_name

DEFAULT_MINUTE_DB = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"
DEFAULT_MARKET_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
QUIET_MINUTES = 30
DAILY_CAP = 50
MOVE_THRESHOLD = 0.05
VOLUME_MULTIPLE = 5.0
INDUSTRY_MOVE = 0.02


def _ro(path: str) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def _stamp(value: datetime) -> str:
    return value.strftime("%Y-%m-%d %H:%M")


def _parse_stamp(text: str) -> datetime:
    return datetime.fromisoformat(str(text)[:16])


def _is_st(name: str) -> bool:
    """ST by the PIT-safe name prefix (the stored ``stocks.is_st`` is dead)."""
    return bool(is_st_name(name))


def _previous_close(market_conn: sqlite3.Connection, day: str) -> dict[str, float]:
    """Pre-close for ``day``: today's row when present, else the prior day."""
    out: dict[str, float] = {}
    try:
        row = market_conn.execute(
            "SELECT MAX(date) FROM stock_daily WHERE date<?", (day,)).fetchone()
        if row and row[0]:
            for code, close in market_conn.execute(
                    "SELECT code, close FROM stock_daily WHERE date=?", (row[0],)):
                if close:
                    out[str(code)] = float(close)
        for code, pre in market_conn.execute(
                "SELECT code, pre_close FROM stock_daily WHERE date=?", (day,)):
            if pre:
                out[str(code)] = float(pre)
    except sqlite3.Error:
        pass
    return out


def _reference(market_conn: sqlite3.Connection, day: str):
    names: dict[str, str] = {}
    industries: dict[str, str] = {}
    try:
        # ⛔ Do not read `stocks.is_st` (a dead, never-filled column). The ST
        # band is decided from the PIT-safe name prefix in `_is_st`.
        for code, name, industry in market_conn.execute(
                "SELECT code, name, industry_sw_l1 FROM stocks"):
            names[str(code)] = str(name or "")
            industries[str(code)] = str(industry or "unknown")
    except sqlite3.Error:
        pass
    return names, industries


def _minute_rows(minute_conn: sqlite3.Connection, start: str, end: str):
    try:
        return minute_conn.execute(
            "SELECT code, timestamp, close, volume, amount FROM minute_bars"
            " WHERE substr(timestamp,1,16)>=? AND substr(timestamp,1,16)<=?"
            " ORDER BY code, timestamp", (start, end)).fetchall()
    except sqlite3.Error:
        return []


def _limit_price(pre: float, symbol: str, is_st: bool, day: str) -> float:
    pct = limit_pct(symbol, is_st, day, None)
    return float(round(pre * (1.0 + pct) + 1e-9, 2))


def build_breadth(changes: dict[str, float], preclose: dict[str, float],
                  last: dict[str, float], names: dict[str, str],
                  day: str) -> dict:
    """Up/down/flat counts, median move, limit counts and top movers."""
    up = down = flat = limit_up = limit_down = 0
    values: list[float] = []
    rows: list[tuple[str, str, float]] = []
    for code, change in changes.items():
        try:
            value = float(change)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(value):
            continue
        values.append(value)
        rows.append((code, names.get(code, ""), value))
        if value > 0:
            up += 1
        elif value < 0:
            down += 1
        else:
            flat += 1
        pre = preclose.get(code)
        price = last.get(code)
        if pre and price and float(pre) > 0:
            is_st = _is_st(names.get(code, ""))
            pct = limit_pct(code, is_st, day, None)
            ceiling = float(round(float(pre) * (1.0 + pct) + 1e-9, 2))
            floor = float(round(float(pre) * (1.0 - pct) - 1e-9, 2))
            if float(price) >= ceiling - 1e-9:
                limit_up += 1
            elif float(price) <= floor + 1e-9:
                limit_down += 1
    ordered = sorted(rows, key=lambda item: item[2], reverse=True)
    median = None
    if values:
        values.sort()
        mid = len(values) // 2
        median = (values[mid] if len(values) % 2
                  else (values[mid - 1] + values[mid]) / 2.0)
    return {
        "codes": len(values), "up": up, "down": down, "flat": flat,
        "median_change": round(median, 6) if median is not None else None,
        "limit_up": limit_up, "limit_down": limit_down,
        "top_gainers": [{"symbol": c, "name": n, "change": round(v, 6)}
                        for c, n, v in ordered[:5]],
        "top_losers": [{"symbol": c, "name": n, "change": round(v, 6)}
                       for c, n, v in ordered[-5:][::-1]],
    }


def _in_session(moment: datetime) -> bool:
    if moment.weekday() >= 5:
        return False
    clock = moment.time()
    # The 5-minute task starts at :xx:40; allow 15:00-15:05 so the close
    # snapshot is written instead of being skipped at 15:00:40.
    return (time(9, 30) <= clock <= time(11, 30)
            or time(13, 0) <= clock <= time(15, 5))


def _event_scan(market_db: str, now: datetime, *,
                enable: bool) -> tuple[list[dict], dict]:
    """Announcement event probe; alerts only when fresh (<=2 trading days)."""
    day = now.date().isoformat()
    info = {"status": "fail", "max_ann_date": None, "gap_trading_days": None}
    try:
        conn = _ro(market_db)
    except sqlite3.Error:
        return [], info
    try:
        try:
            row = conn.execute(
                "SELECT MAX(ann_date) FROM apocdata_announcements").fetchone()
            max_ann = str(row[0]) if row and row[0] else None
            if not max_ann:
                return [], info
            gap = int(conn.execute(
                "SELECT COUNT(DISTINCT date) FROM stock_daily"
                " WHERE date>? AND date<=?", (max_ann, day)).fetchone()[0])
        except sqlite3.Error:
            return [], info
        info.update({"max_ann_date": max_ann, "gap_trading_days": gap})
        info["status"] = ("ok" if gap <= 2 else ("warn" if gap <= 5 else "fail"))
        if not enable or info["status"] != "ok":
            return [], info
        try:
            from src.agent.wave2_agents import _NEGATIVE_WORDS
        except Exception:  # noqa: BLE001
            _NEGATIVE_WORDS = ()
        since_day = (now.date() - timedelta(days=1)).isoformat()
        since_ts = (now - timedelta(hours=36)).strftime("%Y-%m-%d %H:%M:%S")
        rows = conn.execute(
            "SELECT a.symbol, s.name, a.ann_date, a.publish_time, a.importance,"
            " a.sentiment_ai, a.title, a.url FROM apocdata_announcements a"
            " LEFT JOIN stocks s ON s.code=a.symbol"
            " WHERE (a.publish_time>=? OR a.ann_date>=?)"
            " AND a.symbol IS NOT NULL AND a.symbol<>''",
            (since_ts, since_day)).fetchall()
        alerts = []
        for r in rows:
            title = str(r[6] or "")
            sentiment = str(r[5] or "")
            try:
                importance = int(r[4]) if r[4] is not None else 0
            except (TypeError, ValueError):
                importance = 0
            negative_title = any(w in title for w in _NEGATIVE_WORDS)
            if not (sentiment == "利空" or importance >= 4 or negative_title):
                continue
            symbol = str(r[0])
            alerts.append({
                "symbol": symbol, "name": str(r[1] or ""), "rule": "event",
                "direction": "SELL", "price": None, "change_pct": None,
                "confidence": 0.8 if (sentiment == "利空" or importance >= 4)
                else 0.6,
                "reason": f"announcement:{sentiment or importance}",
                "evidence": {"ann_date": r[2], "publish_time": r[3],
                             "importance": r[4], "sentiment": r[5],
                             "title": title, "url": r[7]},
                "event_id": f"{symbol}|{r[2]}|{title}", "date": day})
        return alerts, info
    finally:
        conn.close()


def scan_once(now: datetime, *, minute_db: str = DEFAULT_MINUTE_DB,
              market_db: str = DEFAULT_MARKET_DB,
              lookback_minutes: int = 40,
              move_window_minutes: int = 5,
              enable_events: bool = False) -> dict:
    """One read-only sweep; returns ``{"alerts": [...], "meta": {...}}``."""
    day = now.date().isoformat()
    start = _stamp(now - timedelta(minutes=lookback_minutes))
    end = _stamp(now)
    minute_conn = _ro(minute_db)
    try:
        rows = _minute_rows(minute_conn, start, end)
    finally:
        minute_conn.close()
    meta = {"status": "ok", "as_of": now.isoformat(timespec="seconds"),
            "window": [start, end], "bars": len(rows), "codes": 0,
            "rules": {}, "limited_pit": [
                "industry = stocks.industry_sw_l1 当前快照",
                "is_st = stocks.is_st 或当前名称含 ST"]}
    event_alerts, event_meta = _event_scan(market_db, now,
                                           enable=enable_events)
    meta["event"] = event_meta
    if not rows:
        meta["status"] = "no_minute_data"
        for alert in event_alerts:
            alert["date"] = day
            alert["ts"] = meta["as_of"]
            meta["rules"][alert["rule"]] = meta["rules"].get(alert["rule"], 0) + 1
        return {"alerts": event_alerts, "meta": meta}

    market_conn = _ro(market_db)
    try:
        preclose = _previous_close(market_conn, day)
        names, industries = _reference(market_conn, day)
    finally:
        market_conn.close()

    by_code: dict[str, list[tuple[datetime, float, float, float]]] = {}
    for code, ts, close, volume, amount in rows:
        if close is None or float(close) <= 0:
            continue
        by_code.setdefault(str(code), []).append(
            (_parse_stamp(ts), float(close), float(volume or 0.0),
             float(amount or 0.0)))
    meta["codes"] = len(by_code)

    alerts: list[dict] = []
    move_cut = now - timedelta(minutes=move_window_minutes)
    changes: dict[str, float] = {}
    for code, bars in by_code.items():
        bars.sort(key=lambda item: item[0])
        pre = preclose.get(code)
        if not pre:
            continue
        last = bars[-1]
        change = last[1] / pre - 1.0
        changes[code] = change
        recent = [bar for bar in bars if bar[0] >= move_cut] or bars[-1:]
        if (len(recent) >= 2
                and (recent[-1][0] - recent[0][0]) >= timedelta(minutes=4)
                and recent[0][1] > 0):
            move = recent[-1][1] / recent[0][1] - 1.0
            if abs(move) >= MOVE_THRESHOLD:
                alerts.append({
                    "symbol": code, "name": names.get(code, ""),
                    "rule": "move_5m", "direction": "BUY" if move > 0 else "SELL",
                    "price": last[1], "change_pct": round(move, 6),
                    "confidence": min(1.0, abs(move) / MOVE_THRESHOLD * 0.6),
                    "reason": f"{move_window_minutes}分钟{'涨' if move > 0 else '跌'}"
                              f"{move:+.1%}",
                    "evidence": {"window": [ _stamp(recent[0][0]), _stamp(recent[-1][0]) ],
                                 "first": recent[0][1], "last": recent[-1][1]}})
        # Volume spike vs the earlier part of the same window (needs history).
        older = [bar for bar in bars if bar[0] < move_cut]
        recent_vol = sum(bar[2] for bar in recent)
        if older and recent_vol > 0:
            per_min = [bar[2] for bar in older]
            median = sorted(per_min)[len(per_min) // 2]
            if median > 0 and recent_vol > VOLUME_MULTIPLE * median * len(recent):
                alerts.append({
                    "symbol": code, "name": names.get(code, ""),
                    "rule": "volume_spike", "direction": "BUY",
                    "price": last[1], "change_pct": round(change, 6),
                    "confidence": 0.5,
                    "reason": f"近{move_window_minutes}分钟量能 {recent_vol / (median * len(recent)):.1f}×",
                    "evidence": {"recent_volume": recent_vol, "baseline": median}})
        is_st = _is_st(names.get(code, ""))
        limit = _limit_price(pre, code, is_st, day)
        if bars and max(bar[1] for bar in bars) >= limit - 1e-9:
            if last[1] >= limit - 1e-9:
                alerts.append({
                    "symbol": code, "name": names.get(code, ""),
                    "rule": "limit_seal", "direction": "BUY",
                    "price": last[1], "change_pct": round(change, 6),
                    "confidence": 0.8, "reason": f"涨停封板 {limit:.2f}",
                    "evidence": {"limit": limit, "last": last[1]}})
            else:
                alerts.append({
                    "symbol": code, "name": names.get(code, ""),
                    "rule": "limit_open", "direction": "SELL",
                    "price": last[1], "change_pct": round(change, 6),
                    "confidence": 0.7, "reason": f"涨停打开（曾触 {limit:.2f}）",
                    "evidence": {"limit": limit, "last": last[1]}})

    # Industry move (one alert per industry, symbol is the industry name).
    by_ind: dict[str, list[float]] = {}
    for code, change in changes.items():
        by_ind.setdefault(industries.get(code, "unknown"), []).append(change)
    for industry, values in by_ind.items():
        if industry == "unknown" or len(values) < 3:
            continue
        mean = sum(values) / len(values)
        if abs(mean) >= INDUSTRY_MOVE:
            alerts.append({
                "symbol": f"industry:{industry}", "name": industry,
                "rule": "industry_move",
                "direction": "BUY" if mean > 0 else "SELL",
                "price": None, "change_pct": round(mean, 6), "confidence": 0.5,
                "reason": f"行业均值{mean:+.1%}（{len(values)} 只）",
                "evidence": {"n": len(values), "mean": mean}})

    for alert in alerts:
        alert["date"] = day
        alert["ts"] = meta["as_of"]
        meta["rules"][alert["rule"]] = meta["rules"].get(alert["rule"], 0) + 1
    # 事件排在前：价格规则的 50 条/日上限不能把事件挤掉。
    alerts = event_alerts + alerts
    for alert in event_alerts:
        alert["date"] = day
        alert["ts"] = meta["as_of"]
        meta["rules"][alert["rule"]] = meta["rules"].get(alert["rule"], 0) + 1
    last = {code: bars[-1][1] for code, bars in by_code.items() if bars}
    meta["breadth"] = build_breadth(changes, preclose, last, names, day)
    return {"alerts": alerts, "meta": meta}


def _key(alert: dict) -> str:
    key = f"{alert['date']}|{alert['symbol']}|{alert['rule']}"
    if alert.get("event_id"):
        key += f"|{alert['event_id']}"
    return key


def apply_dedup(alerts: list[dict], state: dict, *, now: datetime,
                quiet_minutes: int = QUIET_MINUTES,
                daily_cap: int = DAILY_CAP) -> dict:
    """Sliding quiet window: fold recurrences, open only after a quiet gap."""
    state = dict(state or {})
    emit: list[dict] = []
    folded = 0
    suppressed = 0
    day = now.date().isoformat()
    emitted_today = sum(1 for value in state.values()
                        if value.get("date") == day and value.get("emitted"))
    for alert in alerts:
        key = _key(alert)
        current = state.get(key)
        if current:
            last = datetime.fromisoformat(current["last_seen"])
            if now - last <= timedelta(minutes=quiet_minutes):
                current["last_seen"] = now.isoformat(timespec="seconds")
                current["count"] = int(current.get("count", 1)) + 1
                current["folded"] = int(current.get("folded", 0)) + 1
                folded += 1
                continue
        # New open (first sighting or after the quiet window).
        if emitted_today >= daily_cap:
            suppressed += 1
            state[key] = {"date": day, "first_seen": now.isoformat(timespec="seconds"),
                          "last_seen": now.isoformat(timespec="seconds"),
                          "count": int((current or {}).get("count", 0)) + 1,
                          "emitted": False}
            continue
        state[key] = {"date": day, "first_seen": now.isoformat(timespec="seconds"),
                      "last_seen": now.isoformat(timespec="seconds"),
                      "count": int((current or {}).get("count", 0)) + 1,
                      "emitted": True}
        emit.append(alert)
        emitted_today += 1
    # Keep the state bounded: two days is enough for a daily watcher.
    cutoff = (now - timedelta(days=2)).date().isoformat()
    state = {k: v for k, v in state.items() if v.get("date", day) >= cutoff}
    return {"emit": emit, "folded": folded, "suppressed": suppressed,
            "state": state}


def _atomic_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n",
                   encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def _append_jsonl(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def main(argv: list[str] | None = None) -> int:
    import argparse
    import time
    parser = argparse.ArgumentParser(description="intraday anomaly watch")
    parser.add_argument("--once", action="store_true", default=True)
    parser.add_argument("--loop", action="store_true")
    parser.add_argument("--interval", type=int, default=300)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--notify", action="store_true")
    parser.add_argument("--now", default=None, help="ISO time (dry-run/tests)")
    parser.add_argument("--minute-db", default=DEFAULT_MINUTE_DB)
    parser.add_argument("--market-db", default=DEFAULT_MARKET_DB)
    parser.add_argument("--enable-events", action="store_true",
                        help="公告事件规则（默认关；仅在公告新鲜时触发）")
    parser.add_argument("--session-only", action="store_true",
                        help="仅交易时段运行；其它时间直接跳过")
    args = parser.parse_args(argv)
    now_arg = datetime.fromisoformat(args.now) if args.now else datetime.now()
    if args.session_only and not _in_session(now_arg):
        print(json.dumps({"skipped": "outside_session",
                          "now": now_arg.isoformat(timespec="seconds")},
                         ensure_ascii=False))
        return 0
    root = Path(__file__).resolve().parents[2] / "logs" / "realtime"
    panel = Path(__file__).resolve().parents[2] / "logs" / "research" / "panel" / "realtime.json"

    def tick() -> dict:
        now = datetime.fromisoformat(args.now) if args.now else datetime.now()
        scanned = scan_once(now, minute_db=args.minute_db,
                            market_db=args.market_db,
                            enable_events=args.enable_events)
        state_path = root / "state.json"
        state = {}
        if state_path.exists() and not args.dry_run:
            try:
                state = json.loads(state_path.read_text(encoding="utf-8"))
            except ValueError:
                state = {}
        deduped = apply_dedup(scanned["alerts"], state, now=now)
        result = {"meta": scanned["meta"], "emit": deduped["emit"],
                  "folded": deduped["folded"],
                  "suppressed": deduped["suppressed"]}
        if args.dry_run:
            return result
        _atomic_json(state_path, deduped["state"])
        _append_jsonl(root / "alerts.jsonl", deduped["emit"])
        _atomic_json(panel, {
            "as_of": scanned["meta"]["as_of"],
            "status": scanned["meta"]["status"],
            "counts": {"emitted": len(deduped["emit"]),
                       "folded": deduped["folded"],
                       "suppressed": deduped["suppressed"]},
            "breadth": scanned["meta"].get("breadth"),
            "window": scanned["meta"].get("window"),
            "codes": scanned["meta"].get("codes"),
            "recent": deduped["emit"][-20:]})
        push = args.notify or os.environ.get("REALTIME_PUSH") == "1"
        if push and deduped["emit"]:
            from src.utils.notify import get_notifier
            top = deduped["emit"][:3]
            text = "\n".join(
                f"{a['symbol']} {a['rule']} {a.get('change_pct', 0):+.1%}"
                for a in top)
            get_notifier().send(
                f"盘中异动 {len(deduped['emit'])} 条", text)
        return result

    if args.loop:
        while True:
            result = tick()
            print(json.dumps({"status": result["meta"]["status"],
                              "emitted": len(result["emit"]),
                              "folded": result["folded"]}, ensure_ascii=False))
            time.sleep(max(30, args.interval))
    result = tick()
    print(json.dumps({"status": result["meta"]["status"],
                      "bars": result["meta"]["bars"],
                      "emitted": len(result["emit"]),
                      "folded": result["folded"],
                      "suppressed": result["suppressed"]},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
