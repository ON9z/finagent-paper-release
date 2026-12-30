# -*- coding: utf-8 -*-
"""Measure a single research pilot's peak RSS before lowering any memory floor.

    python -X utf8 -m scripts.research_pilot --measure \
        --spec logs/research/inputs/observing5_pilot.json \
        --start 2022-01-01 --end 2024-06-28

This does **not** write a ledger/protocol; it only loads the same panel and runs
one `run_spec`, sampling the process RSS in a background thread. The result is
written to `logs/research/memory_probe.json`.
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from datetime import date
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.research import panel  # noqa: E402
from src.research.spec import validate_spec  # noqa: E402
from src.research.strategy_engine import run_spec  # noqa: E402

DEFAULT_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def _required(spec: dict) -> list[str]:
    need = {"close", "open", "amount", "industry", "is_st",
            "pre_close", "volume", "list_date"}
    from src.agent import factor_library as fl
    for term in spec["score"]["terms"]:
        need |= set(fl.FACTORS[term["factor"]]["inputs"])
    return sorted(need)


def measure(spec_path: str, *, start: str, end: str, db: str,
            out: str | None = None) -> dict:
    import psutil
    spec = validate_spec(json.loads(Path(spec_path).read_text(encoding="utf-8")))
    spec = validate_spec({**spec, "start": start, "end": end})
    proc = psutil.Process()
    peak = [proc.memory_info().rss]
    stop = threading.Event()

    def sample():
        while not stop.is_set():
            try:
                peak[0] = max(peak[0], proc.memory_info().rss)
            except Exception:
                pass
            stop.wait(0.1)

    t = threading.Thread(target=sample, daemon=True)
    t.start()
    t0 = time.perf_counter()
    try:
        df = panel.load_panel(date.fromisoformat(start), date.fromisoformat(end),
                              columns=_required(spec),
                              universe=spec["universe"], db_path=db)
        rows = int(len(df))
        result = run_spec(df, spec)
    finally:
        stop.set()
        t.join(timeout=1.0)
    report = {
        "ok": True, "spec": spec_path, "window": [start, end],
        "universe": spec["universe"], "rows": rows,
        "n_days": int(result["meta"]["n_days"]),
        "n_trades": int(len(result["trades"])),
        "peak_rss_mb": round(peak[0] / 1e6, 1),
        "elapsed_s": round(time.perf_counter() - t0, 1),
        "available_mb_before": round(psutil.virtual_memory().available / 1e6, 1),
        "total_mb": round(psutil.virtual_memory().total / 1e6, 1),
    }
    report["headroom_ok"] = (
        report["peak_rss_mb"] <= 0.8 * report["available_mb_before"])
    root = Path(out) if out else _ROOT / "logs" / "research" / "memory_probe.json"
    root.parent.mkdir(parents=True, exist_ok=True)
    root.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8", newline="\n")
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--measure", action="store_true")
    ap.add_argument("--spec", required=True)
    ap.add_argument("--start", default="2022-01-01")
    ap.add_argument("--end", default="2024-06-28")
    ap.add_argument("--db", default=DEFAULT_DB)
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    if not args.measure:
        print("only --measure is implemented", file=sys.stderr)
        return 2
    report = measure(args.spec, start=args.start, end=args.end, db=args.db,
                     out=args.out)
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 0 if report["headroom_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
