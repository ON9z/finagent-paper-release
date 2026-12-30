# -*- coding: utf-8 -*-
"""生成一只 A 股的尽调档案（可溯源 + 明确的 unknown）。

    python -X utf8 scripts/run_stock_dossier.py --symbol 600000 --as-of 2026-12-04

只读行情库；写 ``logs/dossier/<as_of>/<symbol>.json|md``。
缺表/缺行一律写 unknown，⛔ 不写 0，也不编造。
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

from src.research import dossier  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="个股尽调档案")
    parser.add_argument("--symbol", required=True)
    parser.add_argument("--as-of", default=date.today().isoformat())
    parser.add_argument("--db", default=None)
    parser.add_argument("--logs-root", default=None)
    args = parser.parse_args(argv)

    report = dossier.build_dossier(args.symbol, as_of=args.as_of,
                                   market_db=args.db)
    paths = dossier.write_dossier(report, logs_root=args.logs_root)
    summary = {
        "ok": report.get("ok"),
        "reason": report.get("reason"),
        "symbol": report.get("symbol"),
        "as_of": report.get("as_of"),
        "unknowns": report.get("unknowns"),
        "paths": paths,
    }
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return 0 if report.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
