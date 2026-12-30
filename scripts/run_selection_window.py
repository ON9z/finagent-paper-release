# -*- coding: utf-8 -*-
"""Run one selection window: premarket (previous close) or intraday.

    py -3.11 -m scripts.run_selection_window --mode premarket
    py -3.11 -m scripts.run_selection_window --mode intraday

Outputs are kept separate from the evening close run:

    logs/selection/premarket-YYYY-MM-DD.json
    logs/selection/intraday-YYYY-MM-DD.json
    panel/selection_windows.json      (latest entry per mode)
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.selection import DEFAULT_SPEC, screener  # noqa: E402
from src.selection.intraday import (  # noqa: E402
    build_intraday_panel, DEFAULT_MARKET_DB, DEFAULT_MINUTE_DB)
from src.utils.calendar import get_calendar  # noqa: E402

PANEL = _ROOT / "logs" / "research" / "panel"
OUT = _ROOT / "logs" / "selection"


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, indent=1, sort_keys=True)
    path.write_text(text + "\n", encoding="utf-8")


def _update_index(mode: str, payload: dict) -> None:
    path = PANEL / "selection_windows.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    data.setdefault("windows", {})[mode] = payload
    data["generated_at"] = payload.get("generated_at")
    _write_json(path, data)


def _base_spec(as_of: str) -> dict:
    spec = json.loads(json.dumps(DEFAULT_SPEC))
    spec["as_of"] = as_of
    return spec


def run_premarket(day: date) -> dict:
    db = DEFAULT_MARKET_DB
    spec = _base_spec("")
    prev = screener._last_daily_date(db, day.isoformat()) \
        if hasattr(screener, "_last_daily_date") else None
    if prev is None:
        import sqlite3
        conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        try:
            prev = conn.execute(
                "SELECT MAX(date) FROM stock_daily_qfq WHERE date<?",
                (day.isoformat(),)).fetchone()[0]
        finally:
            conn.close()
        prev = str(prev)[:10] if prev else None
    if not prev:
        return {"ok": False, "mode": "premarket", "reason": "no_previous_close"}
    spec = _base_spec(prev)
    result = screener.run_screen(
        spec, out_dir=str(OUT / "premarket"), panel_dir=str(PANEL),
        panel_filename="selection_premarket.json")
    payload = {
        "mode": "premarket", "as_of_data": prev, "as_of_quote": None,
        "partial_day": False, "generated_at": result.get("meta", {}).get(
            "generated_at"),
        "ok": result.get("ok"), "reason": result.get("reason"),
        "rows": result.get("rows") or [], "meta": result.get("meta") or {},
    }
    _write_json(OUT / f"premarket-{day.isoformat()}.json", payload)
    _update_index("premarket", payload)
    return payload


def run_intraday(day: date) -> dict:
    spec = _base_spec(day.isoformat())
    panel, meta = build_intraday_panel(
        day.isoformat(), spec["score"]["terms"],
        universe=spec["universe"], market_db=DEFAULT_MARKET_DB,
        minute_db=DEFAULT_MINUTE_DB)
    if panel is None:
        payload = {"mode": "intraday", "as_of_data": None,
                   "as_of_quote": None, "partial_day": True,
                   "generated_at": None, "ok": False,
                   "reason": meta.get("reason"), "rows": [], "meta": meta}
        _update_index("intraday", payload)
        return payload
    result = screener.run_screen(
        spec, out_dir=str(OUT / "intraday"), panel_dir=str(PANEL),
        panel_filename="selection_intraday.json",
        panel_override=panel, panel_dates=meta.get("dates"))
    payload = {
        "mode": "intraday", "as_of_data": meta.get("as_of_data"),
        "as_of_quote": meta.get("as_of_quote"), "partial_day": True,
        "generated_at": result.get("meta", {}).get("generated_at"),
        "ok": result.get("ok"), "reason": result.get("reason"),
        "rows": result.get("rows") or [], "meta": result.get("meta") or {},
    }
    _write_json(OUT / f"intraday-{day.isoformat()}.json", payload)
    _update_index("intraday", payload)
    return payload


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="selection window runner")
    ap.add_argument("--mode", choices=("premarket", "intraday"), required=True)
    ap.add_argument("--date", default=None,
                    help="trading date (default: today)")
    args = ap.parse_args(argv)
    day = date.fromisoformat(args.date) if args.date else date.today()
    if not get_calendar().is_trading_day(day):
        print(json.dumps({"ok": True, "skipped": "not_trading_day",
                          "date": day.isoformat()}, ensure_ascii=False))
        return 0
    try:
        payload = (run_premarket(day) if args.mode == "premarket"
                   else run_intraday(day))
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "mode": args.mode,
                          "error": type(exc).__name__,
                          "detail": str(exc)[:160]}, ensure_ascii=False))
        return 2
    print(json.dumps({"ok": bool(payload.get("ok")), "mode": args.mode,
                      "reason": payload.get("reason"),
                      "as_of": payload.get("as_of_data"),
                      "rows": len(payload.get("rows") or [])},
                     ensure_ascii=False))
    return 0 if payload.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
