"""Check the labeller's quotations against the source blocks.

Default target (class D3): every record the predicate calls D3 `na` and the
labeller calls `clear` — 32 of the 41. `--class D1` uses the D1 counterpart
(predicate `na`, labeller `hit`) — 24 of the 41. For each target, take the
labeller's `quote` from CODER_OUT_EVIDENCE.json and search for it in
blind41/blocks/<id>.md under three progressively weaker comparisons:

  byte-identical   the quote appears exactly as written
  markup-only      matches after removing `**` and collapsing whitespace
  not found        neither of the above

Prints counts only, never block text: the point is whether the citation
exists, not what the record says.

Exit: 0 = checked. 3 = cannot check (missing input or no target records).
"""
from __future__ import annotations

import json
import os
import re
import sys
from collections import Counter

BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), "logs", "tmp", "_mc4", "r2_d2_20261029")
SAMPLE = os.path.join(BASE, "BLIND_SAMPLE_20261029.json")
FLAT = os.path.join(BASE, "CODER_OUT_FLAT.jsonl")
EVID = os.path.join(BASE, "CODER_OUT_EVIDENCE.json")
BLOCKS = os.path.join(BASE, "blind41", "blocks")


def die(msg: str) -> None:
    print("[cannot check] " + msg)
    raise SystemExit(3)


def squash(t: str) -> str:
    """Remove markup and every whitespace character, so only glyphs remain."""
    return re.sub(r"\s+", "", t.replace("**", ""))


def main() -> int:
    for p in (SAMPLE, FLAT, EVID):
        if not os.path.exists(p):
            die("missing input: " + p)
    frozen = json.load(open(SAMPLE, encoding="utf-8"))["block_verdicts"]
    evid = json.load(open(EVID, encoding="utf-8"))
    coder = {}
    for line in open(FLAT, encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            bid = os.path.splitext(os.path.basename(
                str(r.get("block_id") or r.get("block") or r.get("file"))))[0]
            coder[bid] = {c: r[c] for c in ("D1", "D2", "D3", "D4") if c in r}

    cls, want = ("D1", "hit") if "--class" in sys.argv and \
        sys.argv[sys.argv.index("--class") + 1] == "D1" else ("D3", "clear")
    targets = [i for i in frozen
               if frozen[i].get(cls) == "na" and coder.get(i, {}).get(cls) == want]
    if not targets:
        die("no na->%s %s records found; nothing to verify" % (want, cls))

    tally = Counter()
    problems = []
    for bid in sorted(targets):
        node = evid.get(bid, {}).get(cls, {})
        quote = node.get("quote")
        if isinstance(quote, list):
            quote = " ".join(str(q) for q in quote)
        path = os.path.join(BLOCKS, bid + ".md")
        if not quote:
            tally["no quote supplied"] += 1
            problems.append((bid, "no quote"))
            continue
        if not os.path.exists(path):
            tally["block file missing"] += 1
            problems.append((bid, "no block file"))
            continue
        text = open(path, encoding="utf-8", errors="replace").read()
        if quote in text:
            tally["byte-identical"] += 1
        elif squash(quote) in squash(text):
            tally["markup/whitespace only"] += 1
        else:
            tally["NOT FOUND"] += 1
            problems.append((bid, "not found"))

    print("target records (predicate %s na, labeller %s %s): %d"
          % (cls, cls, want, len(targets)))
    for k in ("byte-identical", "markup/whitespace only", "NOT FOUND",
              "no quote supplied", "block file missing"):
        if tally.get(k):
            print("  %-24s %d" % (k, tally[k]))
    if problems:
        print("  problem records: %s" % problems)
        print("=> not all quotations verify; the paper may not say they do")
        return 3
    print("=> every quotation exists in its source block (0 not found)")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
