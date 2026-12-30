"""Split the blind round of section 4.6b into two different questions.

One four-value agreement number per class merges two events that are not the
same event:

  * "is there a defect in this record"      -> hit vs everything else
  * "does this class apply to this record"  -> na vs everything else

This script reports, per class, over all 41 labelled records:
  * four-value agreement (the number section 4.6b used to report alone)
  * hit-vs-rest agreement, and the exact two-sided McNemar p on the
    discordant pairs only (H0: the two instruments fire with equal probability)
  * the full confusion matrix, so the reader can see which boundary the
    disagreement sits on
  * how often the labeller uses each value overall

Exit: 0 = counted. 3 = cannot count (missing input, class not present).
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter
from math import comb

BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), "logs", "tmp", "_mc4", "r2_d2_20261029")
SAMPLE = os.path.join(BASE, "BLIND_SAMPLE_20261029.json")
FLAT = os.path.join(BASE, "CODER_OUT_FLAT.jsonl")
CLASSES = ("D1", "D2", "D3", "D4")


def die(msg: str) -> None:
    print("[cannot count] " + msg)
    raise SystemExit(3)


def mcnemar_two_sided(b: int, c: int) -> float:
    """Exact McNemar, two-sided: twice the smaller tail, capped at 1."""
    n = b + c
    if n == 0:
        return float("nan")
    tail = sum(comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def main() -> int:
    for p in (SAMPLE, FLAT):
        if not os.path.exists(p):
            die("missing input: " + p)
    frozen = json.load(open(SAMPLE, encoding="utf-8"))["block_verdicts"]
    coder: dict[str, dict] = {}
    for line in open(FLAT, encoding="utf-8"):
        if not line.strip():
            continue
        r = json.loads(line)
        bid = str(r.get("block_id") or r.get("block") or r.get("file"))
        bid = os.path.splitext(os.path.basename(bid))[0]
        coder[bid] = {c: r[c] for c in CLASSES if c in r}
    ids = [i for i in frozen if i in coder]
    if not ids:
        die("no overlap between frozen verdicts and labeller output")

    print("blocks labelled: %d" % len(ids))
    for cls in CLASSES:
        pairs = [(frozen[i][cls], coder[i][cls]) for i in ids]
        four = sum(1 for a, b in pairs if a == b)
        hit_ok = sum(1 for a, b in pairs if (a == "hit") == (b == "hit"))
        b_only = sum(1 for a, b in pairs if a == "hit" and b != "hit")
        c_only = sum(1 for a, b in pairs if a != "hit" and b == "hit")
        p = mcnemar_two_sided(b_only, c_only)
        print("\n== %s ==" % cls)
        print("  four-value agreement : %d/%d = %.3f" % (four, len(pairs), four / len(pairs)))
        print("  hit-vs-rest agreement: %d/%d = %.3f" % (hit_ok, len(pairs), hit_ok / len(pairs)))
        print("  discordant: predicate-hit-only %d / labeller-hit-only %d" % (b_only, c_only))
        print("  McNemar two-sided    : %s" % ("n/a (no discordant pairs)" if p != p else "%.4g" % p))
        print("  confusion            : %s" % dict(Counter(pairs)))
        print("  labeller values      : %s" % dict(Counter(b for _, b in pairs)))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
