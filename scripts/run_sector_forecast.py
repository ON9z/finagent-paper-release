# -*- coding: utf-8 -*-
"""Aggregate one forecast JSON into sector-level expectations (record-only)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.forecast.sector import build_sector_forecast  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--forecast-dir", default=str(_ROOT / "logs" / "forecast"))
    ap.add_argument("--out-root", default=str(_ROOT / "logs"))
    args = ap.parse_args(argv)
    path = Path(args.forecast_dir) / f"{args.date}.json"
    if not path.is_file():
        print(json.dumps({"as_of": args.date, "status": "no_data",
                          "reason": "forecast_missing"}, ensure_ascii=False))
        return 0
    payload = json.loads(path.read_text(encoding="utf-8"))
    report = build_sector_forecast(payload.get("rows") or [],
                                   as_of=args.date)
    out = Path(args.out_root) / "forecast" / "sector"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{args.date}.json").write_text(
        json.dumps(report, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")
    panel = Path(args.out_root) / "research" / "panel"
    panel.mkdir(parents=True, exist_ok=True)
    (panel / "sector_forecast.json").write_text(
        json.dumps(report, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")
    print(json.dumps({"as_of": args.date, "status": report["status"],
                      "n_sectors": len(report["sectors"])},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
