# -*- coding: utf-8 -*-
"""CLI for record-only forecasts and their calibration scores.

    python -X utf8 -m scripts.run_forecast --date 2026-11-28 --top 20
    python -X utf8 -m scripts.run_forecast --score --date 2026-11-28
"""
from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from src.forecast.predict import main as predict_main  # noqa: E402
from src.forecast.score import main as score_main  # noqa: E402


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--score" in args:
        args.remove("--score")
        return score_main(args)
    return predict_main(args)


if __name__ == "__main__":
    raise SystemExit(main())
