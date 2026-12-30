# -*- coding: utf-8 -*-
"""Forecast scorecard CLI (record-only; no order path).

    python -X utf8 -m scripts.run_forecast_scorecard --date 2026-12-07
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.forecast.scorecard import build_scorecard  # noqa: E402

DEFAULT_MARKET = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="forecast scorecard")
    parser.add_argument("--date", default=date.today().isoformat())
    parser.add_argument("--market-db", default=DEFAULT_MARKET)
    parser.add_argument("--forecast-dir", default=None)
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)
    fdir = Path(args.forecast_dir) if args.forecast_dir else (
        _ROOT / "logs" / "forecast")
    out = build_scorecard(fdir, args.market_db, as_of=args.date,
                          out_dir=args.out)
    print(json.dumps({"status": out["status"],
                      "horizons": {k: v["status"] for k, v in
                                   out["horizons"].items()},
                      "forecast_files": len(out["forecast_files"])},
                     ensure_ascii=False, sort_keys=True))
    return 0 if out["status"] in ("ok", "warn") else 1


if __name__ == "__main__":
    raise SystemExit(main())
