# -*- coding: utf-8 -*-
"""Replay a v2 backtest's trades through the tradability audit.

    python -X utf8 -m scripts.run_tradability_audit --spec spec.json \
        --start 2024-01-01 --end 2024-06-30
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

from src.research import panel  # noqa: E402
from src.research.spec import validate_spec  # noqa: E402
from src.research.strategy_engine import run_spec  # noqa: E402
from src.research.tradability_audit import audit_trades  # noqa: E402
from scripts.compare_weight_arms import required_columns  # noqa: E402

DEFAULT_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    ap.add_argument("--db", default=DEFAULT_DB)
    ap.add_argument("--out-root", default=None)
    args = ap.parse_args(argv)
    spec = validate_spec(json.loads(Path(args.spec).read_text(encoding="utf-8")))
    spec = validate_spec({**spec, "start": args.start, "end": args.end})
    df = panel.load_panel(date.fromisoformat(args.start),
                          date.fromisoformat(args.end),
                          columns=required_columns(spec),
                          universe=spec["universe"], db_path=args.db)
    result = run_spec(df, spec)
    trades = (result["trades"].to_dict("records")
              if not result["trades"].empty else [])
    import sqlite3
    conn = sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        out = audit_trades(conn, trades,
                           max_participation=float(
                               spec["execution"].get("max_participation", 0.05)),
                           start=args.start, end=args.end)
    finally:
        conn.close()
    out.update({"as_of": args.end, "spec_hash": spec.get("spec_hash"),
                "blocked": result["meta"].get("blocked")})
    root = Path(args.out_root) if args.out_root else _ROOT / "logs"
    d = root / "audit" / "tradability"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{args.end}.json").write_text(
        json.dumps(out, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")
    panel_dir = root / "research" / "panel"
    panel_dir.mkdir(parents=True, exist_ok=True)
    (panel_dir / "tradability.json").write_text(
        json.dumps({k: out.get(k) for k in
                    ("as_of", "status", "n_trades", "n_flagged",
                     "phantom_notional_share", "flags", "unknowns")},
                   ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")
    print(json.dumps({k: out.get(k) for k in
                      ("as_of", "status", "n_trades", "n_flagged",
                       "phantom_notional_share", "flags")},
                     ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
