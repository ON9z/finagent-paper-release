#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Create a small synthetic FinAgent database so the dashboard can be opened without real data.

Usage:
    python scripts/demo_coldstart.py [--data-dir ./demo_data] [--serve]

It sets FINAGENT_DATA_DIR before importing the app, creates the 28-table schema
via init_db(), inserts a few synthetic stock_daily rows, and prints how to start
the dashboard. With --serve it starts `python -m src.web_server` in the same process.
No real market data, model weights or API keys are used.
"""
from __future__ import annotations
import argparse, datetime, os, subprocess, sys
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data-dir", default=os.environ.get("FINAGENT_DATA_DIR", "demo_data"))
    ap.add_argument("--serve", action="store_true", help="start the dashboard after seeding")
    a = ap.parse_args()
    root = Path(a.data_dir).expanduser().resolve()
    os.environ["FINAGENT_DATA_DIR"] = str(root)
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from src.data.storage.database import init_db, get_session, get_db_stats
    from src.data.storage.models import StockDaily

    init_db()
    with get_session() as s:
        if s.query(StockDaily).count() == 0:
            day = datetime.date(2026, 1, 5)
            for code, base in (("000001", 11.5), ("600000", 9.8)):
                for i in range(5):
                    price = base + i * 0.1
                    s.add(StockDaily(code=code, date=day + datetime.timedelta(days=i),
                                     open=price, high=price + 0.2, low=price - 0.2,
                                     close=price + 0.05, pre_close=price, volume=100000 + i * 1000,
                                     amount=(100000 + i * 1000) * price, change_pct=0.5))
            s.commit()
    st = get_db_stats()
    print(f"demo database: {st['database_path']} ({st['table_count']} tables, synthetic rows in stock_daily)")
    print("start the dashboard: python -m src.web_server  (default http://127.0.0.1:8888)")
    if a.serve:
        return subprocess.call([sys.executable, "-m", "src.web_server"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
