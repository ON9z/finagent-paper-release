"""Recompute every number C73 asserts, from the two run artefacts only.

C73 (paper section 4.3) makes one claim with seven numbers on the teacher side
and five on the base side.  The command previously attached to the row
(`recompute_c1_3_20261029.py`) printed a subset of them, which made a correct
claim look like a mismatch.  This script is the row's own command: it prints
each asserted quantity with the definition used, so the claim can be checked
without reading any script.

Definitions (all fixed here, none adjustable at run time):
  tool(x)      the tool name after `实得 '` in a failure message, "" if absent
  raw_tool(x)  the `tool` field of the teacher record's emitted-call JSON
  third(x)     ok_votes[2], the sample whose text is also stored as `why`/`raw`
  only_base    base ok and teacher not ok        only_teacher  teacher ok and base not ok

Exit 0 = all twelve numbers printed.  Exit 3 = an input is missing or the two
artefacts do not cover the same item set (a paired comparison would be void).
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.path.join(ROOT, "logs", "tmp", "_mc4", "_ruler_runs",
                    "s20261020_base_v3_arm-B_nf4.json")
TEA = os.path.join(ROOT, "logs", "tmp", "_mc4", "hard_ruler_v3",
                   "deepseek-flash_teacher_r1.json")
MAGNET = "query_iwencai_stocks"
OTHER = "get_industry_distribution"


def die(msg: str) -> None:
    print("[cannot measure] " + msg)
    raise SystemExit(3)


def tool(why: str) -> str:
    for marker in ("实得 '", '实得 "'):
        if marker in why:
            q = marker[-1]
            return why.split(marker, 1)[1].split(q, 1)[0]
    return ""


def raw_tool(rec):
    try:
        raw = rec["raw"]
        obj = json.loads(raw) if isinstance(raw, str) else raw
        return obj.get("tool") if isinstance(obj, dict) else None
    except (ValueError, TypeError):
        return None


def main() -> int:
    for p in (BASE, TEA):
        if not os.path.exists(p):
            die("missing input: " + p)

    tea = json.load(open(TEA, encoding="utf-8"))["recs"]
    base = json.load(open(BASE, encoding="utf-8"))["detailed"]["B_nf4"]
    if {r["id"] for r in tea} != {r["id"] for r in base}:
        die("the two artefacts cover different item sets")
    T = {r["id"]: r for r in tea}
    B = {r["id"]: r for r in base}
    n = len(T)

    # --- teacher side -------------------------------------------------------
    third_fail = [i for i in T if T[i]["ok_votes"][2] is False]
    print("teacher third-vote failures                      = %d" % len(third_fail))
    print("  ... of which why names %-24s = %d"
          % (MAGNET, sum(1 for i in third_fail if tool(str(T[i]["why"])) == MAGNET)))

    emitted = [i for i in T if raw_tool(T[i]) == MAGNET]
    print("teacher emitted call is %-24s          = %d of %d"
          % (MAGNET, len(emitted), n))
    print("  ... of which ok True / ok False                = %d / %d"
          % (sum(1 for i in emitted if T[i]["ok"]),
             sum(1 for i in emitted if not T[i]["ok"])))

    # --- paired 2x2 ---------------------------------------------------------
    only_base = [i for i in T if B[i]["ok"] and not T[i]["ok"]]
    only_teach = [i for i in T if T[i]["ok"] and not B[i]["ok"]]
    print("items only the base gets right                   = %d" % len(only_base))
    print("  ... teacher side emitted %-20s  = %d"
          % (MAGNET, sum(1 for i in only_base if raw_tool(T[i]) == MAGNET)))
    print("items only the teacher gets right                = %d" % len(only_teach))
    print("  ... base side failed on %-20s   = %d"
          % (MAGNET, sum(1 for i in only_teach if tool(str(B[i]["why"])) == MAGNET)))
    print("  ... base side failed on %-20s   = %d"
          % (OTHER, sum(1 for i in only_teach if tool(str(B[i]["why"])) == OTHER)))
    print("net difference (only_base - only_teacher)        = %d"
          % (len(only_base) - len(only_teach)))

    # --- base side, standalone ---------------------------------------------
    print("base failures whose why names %-17s = %d"
          % (MAGNET, sum(1 for i in B if not B[i]["ok"]
                         and tool(str(B[i]["why"])) == MAGNET)))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
