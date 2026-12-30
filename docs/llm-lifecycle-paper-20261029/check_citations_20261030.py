"""Citation-direction check for the paper lane (2026-10-30).

Two directions, both counted over the same ledger denominator:

  forward   every bracketed [C##] tag in PAPER-DRAFT.md resolves to a ledger row
            (dangling = 0)
  reverse   every ledger row is cited in PAPER-DRAFT.md
            (uncited > 0 is legitimate; this script measures it, it does not judge it)

Why a script: the numbers in PAPER-DRAFT.md section 7 and in
CITATION-CLOSURE-20261030.md must be re-derivable by a third party from one
command. Hand-written grep pipelines were used for the first round and their
calibre could not be stated.

Usage
  python -X utf8 check_citations_20261030.py
  python -X utf8 check_citations_20261030.py --selftest

Exit codes
  0  measurement completed and dangling == 0
  1  measurement completed and dangling > 0
  2  input missing / unparseable (a refusal, not a pass)

Selftest (--selftest) feeds known-bad bodies in BOTH directions. A check that
only proves "0 dangling on the real file" has no reverse teeth: a file with no
tags at all also reports 0 dangling. The selftest therefore requires that an
invented tag is reported as dangling AND that an empty body reports every row
as uncited.
"""

import argparse
import csv
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LEDGER = os.path.join(HERE, "CLAIMS-EVIDENCE.csv")
PAPER = os.path.join(HERE, "PAPER-DRAFT.md")

# Documents whose subject IS the citation audit. They enumerate claim ids
# deliberately, so counting their ids as "citations" would let the audit close
# itself. Same reason Appendix B in PAPER-DRAFT.md writes ids without brackets.
AUDIT_DOCS = {"CITATION-CLOSURE-20261030.md", "FACES-COVERAGE-MATRIX-20261030.md"}

TAG = re.compile(r"\[(C\d{2,3})\]")
BARE = re.compile(r"\bC\d{2,3}\b")


def load_ledger(path):
    with io.open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    ids = [r["claim_id"] for r in rows]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    return rows, ids, dup


def measure(body, ids):
    tags = set(TAG.findall(body))
    known = set(ids)
    dangling = sorted(tags - known)
    cited = tags & known
    uncited = [i for i in ids if i not in tags]
    return {
        "tags_distinct": len(tags),
        "dangling": dangling,
        "cited": len(cited),
        "uncited": uncited,
    }


def sibling_scan(uncited, skip_abs):
    """Which uncited ids carry a bracketed tag in another .md of this directory.

    The paper under test is never a sibling. It is excluded by NAME as well as
    by path: running with --paper pointing at a snapshot elsewhere would
    otherwise count the live PAPER-DRAFT.md's tags as sibling citations and
    inflate this number (measured: 37 instead of 33 on the pre-closure run).
    """
    hit, miss = [], []
    for name in sorted(os.listdir(HERE)):
        if not name.endswith(".md") or name in AUDIT_DOCS or name == "PAPER-DRAFT.md":
            continue
        p = os.path.join(HERE, name)
        if os.path.abspath(p) == skip_abs:
            continue
        with io.open(p, encoding="utf-8", newline="") as f:
            text = f.read()
        hit.extend(set(TAG.findall(text)) & set(uncited))
    hit = sorted(set(hit))
    miss = [i for i in uncited if i not in hit]
    return hit, miss


def selftest():
    # both id shapes: 2-digit C01-C99 and 3-digit C100-C111, exactly as the ledger has them
    ids = ["C%02d" % n for n in range(1, 100)] + ["C%03d" % n for n in range(100, 112)]
    checks = []

    # (1) real body with no tags: every row uncited. Guards against a check that
    # reports "clean" because it never looked.
    m = measure("no tags here at all", ids)
    checks.append(("empty body => uncited == all 111, dangling == 0",
                   m["uncited"] == ids and m["dangling"] == []))

    # (2) one real tag: uncited drops by exactly one.
    m = measure("see [C05]", ids)
    checks.append(("one real tag (2-digit C001 shape not used; C05 is) => uncited == 110",
                   len(m["uncited"]) == 110 and m["cited"] == 1))

    # (3) known-bad: a tag that resolves to nothing must be dangling.
    m = measure("see [C999]", ids)
    checks.append(("invented tag => dangling == ['C999']",
                   m["dangling"] == ["C999"] and len(m["uncited"]) == 111))

    # (4) the reverse direction must also fail loudly on a fresh row: add an id
    # to the ledger with no tag and it must appear as uncited.
    m = measure("see [C05]", ids + ["C999"])
    checks.append(("new ledger row with no tag => uncited contains C999",
                   "C999" in m["uncited"]))

    ok = True
    for label, good in checks:
        print(("PASS  " if good else "FAIL  ") + label)
        ok = ok and good
    print("SELFTEST %s (%d cases)" % ("PASS" if ok else "FAIL", len(checks)))
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--paper", default=PAPER)
    ap.add_argument("--ledger", default=LEDGER)
    args = ap.parse_args()

    if args.selftest:
        return selftest()

    for p in (args.paper, args.ledger):
        if not os.path.exists(p):
            print("REFUSING: missing %s" % p)
            return 2

    rows, ids, dup = load_ledger(args.ledger)
    if dup:
        print("REFUSING: duplicate claim_id in ledger: %s" % dup)
        return 2
    with io.open(args.paper, encoding="utf-8", newline="") as f:
        body = f.read()

    m = measure(body, ids)
    print("LEDGER  rows=%d  ids=%d  duplicates=%d" % (len(rows), len(ids), len(dup)))
    print("PAPER   tags_distinct=%d  dangling=%d  cited=%d  uncited=%d (denominator %d)"
          % (m["tags_distinct"], len(m["dangling"]), m["cited"],
             len(m["uncited"]), len(ids)))
    if m["dangling"]:
        print("  DANGLING: " + " ".join(m["dangling"]))
    print("UNCITED " + " ".join(m["uncited"]))

    hit, miss = sibling_scan(m["uncited"], os.path.abspath(args.paper))
    print("SIBLING cited_in_siblings=%d  nowhere=%d (denominator %d, excluding PAPER-DRAFT.md and %s)"
          % (len(hit), len(miss), len(m["uncited"]), ",".join(sorted(AUDIT_DOCS))))
    print("  NOWHERE: " + " ".join(miss))
    return 0 if not m["dangling"] else 1


if __name__ == "__main__":
    sys.exit(main())
