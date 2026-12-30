# -*- coding: utf-8 -*-
"""CLI entry point for the PIT-aware screener.

    python -X utf8 -m scripts.run_screener --date 2026-12-04 --top 20
    python -X utf8 -m scripts.run_screener --spec screen.json --dry-run
"""
from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from src.selection.screener import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
