# -*- coding: utf-8 -*-
"""Lightweight preflight before the 09:50 strategy-paper run.

    py -3.11 -m scripts.paper_preflight

Writes only logs/research/paper_fill_baseline.json. It does not touch the market
DB or the scheduler. Run it at ~09:45; do not run pytest/pandas at that time.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import sqlite3
from datetime import date, datetime
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
MARKET_DB = Path(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
MINUTE_DB = Path(r"<EXCLUDED_DATA_ROOT>\minute_bars.db")


def free_mb() -> float:
    try:
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]
        status = MEMORYSTATUSEX()
        status.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return round(status.ullAvailPhys / (1024 * 1024), 1)
    except Exception:  # noqa: BLE001
        pass
    return -1.0


def _count(db: Path, sql: str, args=()) -> int | None:
    try:
        conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        try:
            row = conn.execute(sql, args).fetchone()
            return int(row[0]) if row else 0
        finally:
            conn.close()
    except sqlite3.Error:
        return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="paper preflight")
    ap.add_argument("--market-db", default=str(MARKET_DB))
    ap.add_argument("--minute-db", default=str(MINUTE_DB))
    ap.add_argument("--logs-root", default=str(_ROOT / "logs"))
    ap.add_argument("--portfolio", type=int, default=5)
    args = ap.parse_args(argv)
    market = Path(args.market_db)
    out = {
        "recorded_at": datetime.now().isoformat(timespec="seconds"),
        "date": date.today().isoformat(),
        "free_mb": free_mb(),
        "sim_trades": _count(
            market, "SELECT COUNT(*) FROM sim_trades WHERE portfolio_id=?",
            (args.portfolio,)),
        "sim_positions": _count(
            market, "SELECT COUNT(*) FROM sim_positions"
                    " WHERE portfolio_id=? AND total_qty>0",
            (args.portfolio,)),
        "minute_bar_max": None,
    }
    try:
        conn = sqlite3.connect(f"file:{args.minute_db}?mode=ro", uri=True)
        try:
            row = conn.execute("SELECT MAX(timestamp) FROM minute_bars").fetchone()
            out["minute_bar_max"] = row[0] if row else None
        finally:
            conn.close()
    except sqlite3.Error:
        pass
    path = Path(args.logs_root) / "research" / "paper_fill_baseline.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8", newline="\n")
    print(json.dumps(out, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
