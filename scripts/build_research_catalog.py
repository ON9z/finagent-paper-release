# -*- coding: utf-8 -*-
"""Build the read-only research catalogs under panel/.

    py -3.11 -m scripts.build_research_catalog

Reads the market DB in SQLite read-only mode; never writes business tables.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.research import public_catalog  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="build read-only research catalogs")
    ap.add_argument("--panel", default=str(_ROOT / "logs" / "research" / "panel"))
    ap.add_argument("--library-root", default=None)
    ap.add_argument("--ledger-db", default=None)
    ap.add_argument("--market-db", default=None)
    args = ap.parse_args(argv)
    try:
        summary = public_catalog.build_all(
            panel=Path(args.panel),
            library_root=args.library_root,
            ledger_db=args.ledger_db,
            market_db=args.market_db,
        )
    except Exception as exc:  # noqa: BLE001 - CLI reports one stable line
        print(json.dumps({"ok": False, "error": type(exc).__name__},
                         ensure_ascii=False))
        return 2
    print(json.dumps({"ok": True, "panel": str(Path(args.panel)),
                      "catalogs": summary}, ensure_ascii=False,
                     sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
