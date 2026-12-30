# -*- coding: utf-8 -*-
"""One-off: pack the 117 handoff subagent reports into balanced shards.

Reads docs/handoff-20260925/INDEX.md, writes docs/handoff-20260925/DIGEST/_shards.json.
ASCII-only stdout (GBK console safety).
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "docs" / "handoff-20260925" / "INDEX.md"
OUTDIR = ROOT / "docs" / "handoff-20260925" / "DIGEST"

ROW = re.compile(r"^\|\s*([^|]+?)\s*\|\s*([^|]*?)\s*\|\s*(\d+)\s*\|\s*(.*?)\s*\|\s*\[[^\]]*\]\(([^)]+)\)\s*\|\s*$")

rows = []
for line in INDEX.read_text(encoding="utf-8").splitlines():
    m = ROW.match(line)
    if not m:
        continue
    team, shard, chars, desc, rel = m.groups()
    rows.append({
        "team": team,
        "shard": shard,
        "chars": int(chars),
        "desc": desc,
        "rel": rel,
        "abs": str((INDEX.parent / rel).resolve()),
    })

if len(rows) != 117:
    print("WARN: parsed %d rows, expected 117" % len(rows))

# LPT: biggest first, each goes to the lightest shard.
rows.sort(key=lambda r: -r["chars"])
TARGET = 34000
NSHARD = 12
shards = [{"id": "S%02d" % (i + 1), "files": [], "total_chars": 0} for i in range(NSHARD)]
for r in rows:
    s = min(shards, key=lambda x: x["total_chars"])
    s["files"].append({"rel": r["rel"], "abs": r["abs"], "chars": r["chars"], "desc": r["desc"]})
    s["total_chars"] += r["chars"]

OUTDIR.mkdir(parents=True, exist_ok=True)
payload = {
    "source_index": str(INDEX),
    "n_reports": len(rows),
    "total_chars": sum(r["chars"] for r in rows),
    "shards": shards,
}
(OUTDIR / "_shards.json").write_text(
    json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

print("parsed=%d total_chars=%d" % (len(rows), payload["total_chars"]))
for s in shards:
    print("%s n=%2d chars=%6d" % (s["id"], len(s["files"]), s["total_chars"]))
print("wrote %s" % (OUTDIR / "_shards.json"))
