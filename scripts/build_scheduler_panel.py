# -*- coding: utf-8 -*-
"""Export the in-process scheduler's read-only timetable for /status."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.agent.scheduler import SCHEDULE  # noqa: E402

OUT = _ROOT / "logs" / "research" / "panel" / "scheduler.json"


def build() -> dict:
    exclude = {"futures_daily", "itick_daily"}
    events = [{"name": name, "time": t.strftime("%H:%M"), "label": label}
              for name, t, label in sorted(SCHEDULE, key=lambda x: x[1])
              if name not in exclude]
    return {"generated_at": datetime.now(timezone.utc).isoformat(
                timespec="seconds"), "events": events}


def main() -> int:
    payload = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n",
                   encoding="utf-8")
    print(json.dumps({"ok": True, "out": str(OUT),
                      "events": len(payload["events"])}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
