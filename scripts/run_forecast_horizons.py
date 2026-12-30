# -*- coding: utf-8 -*-
"""Record 1/5/20-day forecasts side by side (record-only).

Files: ``logs/forecast/<date>.json`` (5d, legacy) and ``<date>.h1.json`` /
``<date>.h20.json``. The scorecard groups by ``meta.horizon`` and never pools
different horizons.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

DEFAULT_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=__import__("datetime").date.today().isoformat())
    ap.add_argument("--top", type=int, default=None)
    ap.add_argument("--db", default=DEFAULT_DB)
    ap.add_argument("--horizons", default="1,5,20")
    ap.add_argument("--no-split", action="store_true",
                    help="run all horizons in one process (old behaviour)")
    args = ap.parse_args(argv)
    horizons = [int(x) for x in args.horizons.split(",") if x.strip()]
    # One process per horizon: the predictor retains large frames between
    # calls, so h1+h5+h20 in one process exceeds the production memory cap.
    if len(horizons) > 1 and not args.no_split \
            and not os.environ.get("FINAGENT_FH_CHILD"):
        rc = 0
        for h in horizons:
            env = {**os.environ, "FINAGENT_FH_CHILD": "1"}
            cmd = [sys.executable, "-X", "utf8", str(Path(__file__)),
                   "--date", args.date, "--horizons", str(h),
                   "--db", args.db]
            if args.top is not None:
                cmd += ["--top", str(args.top)]
            rc = max(rc, subprocess.run(cmd, env=env).returncode)
        return rc
    from src.forecast.predict import predict_universe
    out = _ROOT / "logs" / "forecast"
    out.mkdir(parents=True, exist_ok=True)
    found = []
    for h in horizons:
        r = predict_universe(args.date, horizon=h, top_n=args.top,
                             market_db=args.db, dry_run=True)
        if not r.get("ok"):
            print(json.dumps({"horizon": h, "status": "no_data",
                              "reason": r.get("reason")}, ensure_ascii=False))
            continue
        name = (f"{args.date}.json" if h == 5 else f"{args.date}.h{h}.json")
        (out / name).write_text(
            json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8", newline="\n")
        found.append(name)
    print(json.dumps({"date": args.date, "files": found}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
