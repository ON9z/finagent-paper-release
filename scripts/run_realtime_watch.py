# -*- coding: utf-8 -*-
"""CLI entry point for the intraday anomaly watch.

    python -X utf8 -m scripts.run_realtime_watch --once
    python -X utf8 -m scripts.run_realtime_watch --loop --interval 300
    python -X utf8 -m scripts.run_realtime_watch --dry-run --now 2026-12-04T14:30
"""
from __future__ import annotations

import sys

from src.realtime.watch import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
