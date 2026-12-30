# -*- coding: utf-8 -*-
"""概念 PIT 快照覆盖率报告（只读）。

    python -X utf8 scripts/concept_snapshot_coverage.py --as-of 2026-12-06

回答「全量逐日抓取启动后，多少概念已经能支撑近 3 个交易日」。
基线 2026-09-12 不算真实快照（seed），统计时排除。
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

from src.analysis.concept_coverage import coverage  # noqa: E402

DEFAULT_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="concept PIT snapshot coverage")
    parser.add_argument("--as-of", default=date.today().isoformat())
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--out", default=None)
    parser.add_argument("--top", type=int, default=10)
    args = parser.parse_args(argv)
    conn = sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)
    try:
        report = coverage(conn, as_of=args.as_of)
    finally:
        conn.close()
    rows = sorted(report["concepts"].items(),
                  key=lambda kv: (kv[1]["snapshots"], kv[1]["max_calendar_streak"]),
                  reverse=True)
    summary = dict(report["summary"])
    summary["top_by_snapshots"] = [
        {"concept": name, **item} for name, item in rows[:args.top]]
    summary["baseline_only_examples"] = [
        name for name, item in rows if item["baseline_only"]][:args.top]
    text = json.dumps(summary, ensure_ascii=False, sort_keys=True)
    if args.out:
        Path(args.out).write_text(
            json.dumps(report, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8", newline="\n")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
