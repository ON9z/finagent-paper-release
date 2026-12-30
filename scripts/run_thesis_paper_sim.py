# -*- coding: utf-8 -*-
"""Run paper simulation from accepted multi_agent records (read-only market)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.thesis import paper_sim  # noqa: E402

DEFAULT_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def main() -> int:
    src = _ROOT / "logs" / "thesis" / "holdoutv3-multi_agent.json"
    data = json.loads(src.read_text(encoding="utf-8"))
    accepted = [r for r in data.get("records") or [] if r.get("ok")]
    result = paper_sim.simulate(DEFAULT_DB, accepted[:50])
    out = _ROOT / "logs" / "thesis" / "sim" / "paper_sim.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n",
                   encoding="utf-8")
    print(json.dumps({k: result[k] for k in
                      ("tasks", "filled", "rejected", "fill_rate",
                       "t1_violations", "net_pnl_sum", "fees_sum")},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
