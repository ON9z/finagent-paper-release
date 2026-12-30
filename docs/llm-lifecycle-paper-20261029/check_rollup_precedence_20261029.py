"""Does the labeller's rollup rule explain the low agreement of §4.6b? No.

Two rules map a file's paragraph verdicts to one file-level value:

  frozen rollup (BLIND_SAMPLE_20261029.json, fixed before the run)
      any hit -> hit ; else any unjudged -> unjudged ; else any clear -> clear ; else na
  labeller's rule (blind41/CODING-TASK.md, lines 14-18, handed to the labeller)
      any hit -> hit ; else any clear -> clear ; else any unjudged -> unjudged ; else na

They differ only on a file/class cell that holds both a `clear` and an
`unjudged` paragraph. This script counts how many of the 41x4 frozen values
change when the labeller's precedence is used instead.

Self-check: the frozen rule must reproduce block_verdicts on 41x4 = 164
values with zero mismatches, otherwise the reconstruction is wrong and the
script refuses to report (exit 3). A rule that reproduced the file exactly
while agreeing with nothing else would be a tautology, so the script also
prints how many cells the alternative rule changes -- if that is 0 the test
has no discriminating power on this sample and says so.

Exit: 0 = counted. 3 = cannot count (reconstruction mismatch or missing input).
"""
from __future__ import annotations

import json
import os
import sys

BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), "logs", "tmp", "_mc4", "r2_d2_20261029")
SAMPLE = os.path.join(BASE, "BLIND_SAMPLE_20261029.json")
SMOKE = os.path.join(BASE, "smoke124.json")
CLASSES = ("D1", "D2", "D3", "D4")
FROZEN = ("hit", "unjudged", "clear")
CODER = ("hit", "clear", "unjudged")


def die(msg: str) -> None:
    print("[cannot count] " + msg)
    raise SystemExit(3)


def rollup(counts: dict, order: tuple) -> str:
    for v in order:
        if counts.get(v, 0) > 0:
            return v
    return "na"


def main() -> int:
    for p in (SAMPLE, SMOKE):
        if not os.path.exists(p):
            die("missing input: " + p)
    sample = json.load(open(SAMPLE, encoding="utf-8"))
    smoke = json.load(open(SMOKE, encoding="utf-8"))
    per_file = smoke["per_file"]
    frozen = sample["block_verdicts"]
    ids = [str(x) for x in sample["blocks"]]

    by_stem = {}
    for k in per_file:
        by_stem[os.path.splitext(os.path.basename(k))[0]] = k

    n_match = n_cells = 0
    mismatches = []
    changed = []
    for bid in ids:
        if bid not in by_stem:
            die("block id with no record in smoke124: " + bid)
        if bid not in frozen:
            die("block id with no frozen verdict: " + bid)
        for cls in CLASSES:
            counts = per_file[by_stem[bid]][cls]
            n_cells += 1
            got = rollup(counts, FROZEN)
            want = frozen[bid][cls]
            if got == want:
                n_match += 1
            else:
                mismatches.append((bid, cls, want, got, counts))
            alt = rollup(counts, CODER)
            if alt != want:
                changed.append((bid, cls, want, alt, counts))

    print("reconstruction: %d/%d frozen values reproduced (41 blocks x 4 classes)"
          % (n_match, n_cells))
    if mismatches:
        for row in mismatches:
            print("  MISMATCH", row)
        die("the frozen rollup does not reproduce block_verdicts; nothing below is usable")

    print("cells changed by the labeller's precedence: %d of %d" % (len(changed), n_cells))
    for bid, cls, want, alt, counts in changed:
        print("  %s/%s  frozen=%s  labeller-rule=%s  paragraphs=%s"
              % (bid, cls, want, alt, counts))
    if not changed:
        print("[note] the two rules agree everywhere on this sample: the "
              "precedence question has no discriminating power here")
    print("=> precedence cannot account for the near-zero agreement of section 4.6b"
          if len(changed) <= 4 else
          "=> precedence moves enough cells to matter; re-examine the agreement table")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
