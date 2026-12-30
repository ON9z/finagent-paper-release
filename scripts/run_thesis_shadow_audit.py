# -*- coding: utf-8 -*-
"""Audit existing shadow agent orders (read-only)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.thesis import shadow_audit  # noqa: E402

DEFAULT_DB = r"<EXCLUDED_DATA_ROOT>\database\agent_events.db"


def main() -> int:
    result = shadow_audit.audit(DEFAULT_DB)
    out = _ROOT / "logs" / "thesis" / "sim" / "shadow_audit.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n",
                   encoding="utf-8")
    print(json.dumps(result["checks"], ensure_ascii=False))
    print(json.dumps(result["orders"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
