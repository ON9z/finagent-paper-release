# -*- coding: utf-8 -*-
"""Single-id-namespace gate for the two evidence files.

Authority: CLAIMS-EVIDENCE.csv is the superset (C01-C111).  EVIDENCE.csv is its
upstream and shares C01-C85.  For every shared id the claim text must be the
*full* sentence, i.e. byte-identical to EVIDENCE.csv's `paper_sentence` after
whitespace normalisation.  A cell that was shortened to ~200 chars and ended in
an ellipsis is the exact failure mode this gate exists to catch.

Run:  python -X utf8 docs/llm-lifecycle-paper-20261029/check_claim_ids.py
Exit: 0 = all green, 1 = at least one shared id differs or is truncated.
"""
import csv
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
EV = os.path.join(HERE, "EVIDENCE.csv")
CL = os.path.join(HERE, "CLAIMS-EVIDENCE.csv")

TRUNC_MARKS = ("…", "...", "⋯")


def norm(s):
    return re.sub(r"\s+", " ", (s or "")).strip()


def is_truncated(s):
    t = (s or "").rstrip()
    return any(t.endswith(m) for m in TRUNC_MARKS)


def load(path, id_col, text_col):
    rows = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            cid = (r.get(id_col) or "").strip()
            if not cid:
                continue
            if cid in rows:
                print("DUPLICATE-ID %s in %s" % (cid, os.path.basename(path)))
                sys.exit(1)
            rows[cid] = r
    return rows


def main():
    ev = load(EV, "claim_id", "paper_sentence")
    cl = load(CL, "claim_id", "claim_text")

    shared = sorted(set(ev) & set(cl), key=lambda c: int(c[1:]))
    same = 0
    diffs = []
    trunc = []
    for cid in shared:
        a = norm(ev[cid].get("paper_sentence"))
        b = norm(cl[cid].get("claim_text"))
        if is_truncated(ev[cid].get("paper_sentence")) or is_truncated(cl[cid].get("claim_text")):
            trunc.append(cid)
        if a == b:
            same += 1
        else:
            k = 0
            while k < min(len(a), len(b)) and a[k] == b[k]:
                k += 1
            diffs.append((cid, len(a), len(b), k))

    print("EVIDENCE ids=%d · CLAIMS ids=%d · overlap = %d · 其中同号不同句 = %d"
          % (len(ev), len(cl), len(shared), len(diffs)))
    print("EVIDENCE=%d · CLAIMS=%d · 共有=%d · 逐字相同=%d · 截断=%d"
          % (len(ev), len(cl), len(shared), same, len(trunc)))

    for cid, la, lb, k in diffs:
        print("DIFF %s: len(EVIDENCE)=%d len(CLAIMS)=%d 首个分歧点=%d" % (cid, la, lb, k))
        print("   EVIDENCE: ...%s" % norm(ev[cid]["paper_sentence"])[max(0, k - 30):k + 60])
        print("   CLAIMS  : ...%s" % norm(cl[cid]["claim_text"])[max(0, k - 30):k + 60])
    for cid in trunc:
        print("TRUNCATED %s: ends with an ellipsis" % cid)

    # Only ids CLAIMS has and EVIDENCE lacks (the C86-C96 additions).
    extra = sorted(set(cl) - set(ev), key=lambda c: int(c[1:]))
    print("CLAIMS-only ids = %d%s" % (len(extra), (": " + extra[0] + ".." + extra[-1]) if extra else ""))

    ok = (not diffs) and (not trunc) and same == len(shared)
    print("RESULT: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
