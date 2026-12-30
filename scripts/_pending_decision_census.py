# -*- coding: utf-8 -*-
"""One-off: census of still-open items whose status mentions a user-decision word family.

Reuses the project's OWN judge (`_is_done` / `_lead_mark`) from scripts/backlog_status.py,
plus the JSON it already emits. Reads logs/tmp_handoff/backlog.json (produced by
`python -X utf8 scripts/backlog_status.py --json`).

ASCII-only stdout for GBK console safety.
"""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "scripts" / "backlog_status.py"
DATA = ROOT / "logs" / "tmp_handoff" / "backlog.json"

spec = importlib.util.spec_from_file_location("backlog_status_impl", SRC)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

_is_done = mod._is_done
_lead_mark = mod._lead_mark

FAMILY = ["待裁", "需用户", "点名", "用户授权", "用户裁决", "未授权", "等你", "等用户", "用户点头"]

data = json.loads(DATA.read_text(encoding="utf-8"))

rows = []
for sec in data["sections"]:
    for it in sec["items"]:
        st = it.get("status", "") or ""
        try:
            done = _is_done(st)
        except Exception:
            done = False
        if done:
            continue
        hits = [w for w in FAMILY if w in st]
        if hits:
            rows.append({
                "section": sec["title"],
                "id": it["id"],
                "desc": (it.get("desc") or "")[:60],
                "lead": _lead_mark(st),
                "hits": hits,
                "status_head": st[:160].replace("\n", " "),
                "status_len": len(st),
            })

print("TOTAL_ROWS=%d" % len(rows))
for r in rows:
    print("---")
    print("ID=%s | LEAD=%s | HITS=%s | SLEN=%d" % (r["id"], r["lead"], ",".join(r["hits"]), r["status_len"]))
    print("DESC=%s" % r["desc"])
    print("ST=%s" % r["status_head"])
