"""Tally the three-valued mark in FACES-COVERAGE-MATRIX-20261030.md.

Rules (the matrix's own, not invented here):
  * the denominator is the 15 numbered rows of section 1 (the `部署` row in
    section 3 is a 16th row and must NOT be counted -- counting it gives 11).
  * every row must have exactly 7 cells; an unescaped `|` inside a cell would
    silently shift the columns, so that is a failure, not a nuisance.
  * the three counts are printed on one line and must sum to the row count AND
    to the hard-coded 15.  A total that does not match stops the run (rc=1).
  * the 1-bis table must list exactly the faces whose section-1 cell says 有,
    in the same order -- both directions, so neither a missing nor an extra
    row can slip through.

Run:  python -X utf8 docs/llm-lifecycle-paper-20261029/check_matrix_tally_20261030.py
Exit: 0 = tallies agree; 1 = any mismatch (the message says which).
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MD = os.path.join(HERE, "FACES-COVERAGE-MATRIX-20261030.md")
DENOM = 15
VALUES = ("recomputed", "reprinted", "no")

# Per-face marks, frozen from the 2026-10-30 runs (logs/tmp/p3-rerun-20261030.out).
# They are pinned one by one on purpose: a check that only asserts the TOTAL is
# blind to a compensated flip -- measured, moving one row reprinted->recomputed
# leaves the total at 15 and the total-only check stays green.
EXPECTED = {
    "设计": "recomputed",
    "蒸馏": "reprinted",
    "结构": "reprinted",
    "语料构建": "recomputed",
    "对齐/RLHF": "recomputed",
    "推理/解码": "recomputed",
    "评测/课程": "recomputed",
    "上下文/记忆": "reprinted",
    "量化/压缩": "recomputed",
    "持续学习/抗遗忘": "reprinted",
    "多模态": "recomputed",
    "安全/护栏": "recomputed",
    "服务化/观测": "recomputed",
    "版本管理": "reprinted",
    "硬件/拓扑": "recomputed",
}


def cells(line):
    """Split a table row on unescaped pipes."""
    body = line.strip()
    if body.startswith("|"):
        body = body[1:]
    if body.endswith("|"):
        body = body[:-1]
    return [c.strip() for c in re.split(r"(?<!\\)\|", body)]


def main():
    text = io.open(MD, encoding="utf-8", newline="").read()
    lines = text.splitlines()

    # section 1 rows: numbered 1..N, and ONLY inside the section-1 table.
    # Scoping matters: "first cell is a digit" also matches every other numbered
    # table in this file (measured 2026-10-30: adding a 16-row table in section 7
    # made this count 31).
    s1 = []
    in_s1 = False
    for ln in lines:
        if ln.startswith("### 1-bis"):
            in_s1 = False
        elif ln.startswith("## "):
            in_s1 = ln.startswith("## 1.")
        if not in_s1 or not ln.startswith("|"):
            continue
        c = cells(ln)
        if c and c[0].isdigit():
            s1.append(c)

    problems = []
    if len(s1) != DENOM:
        problems.append("section-1 numbered rows = %d, expected %d" % (len(s1), DENOM))
    for c in s1:
        if len(c) != 7:
            problems.append("row %s has %d cells, expected 7 (unescaped pipe?)"
                            % (c[0], len(c)))

    counted = [c for c in s1 if len(c) == 7]
    marks = []
    for c in counted:
        v = c[4].replace("*", "").split("（")[0].strip()
        marks.append(v)
        if v not in VALUES:
            problems.append("row %s has unknown mark %r" % (c[0], c[4]))

    for c in counted:
        face = c[1]
        v = c[4].replace("*", "").split("（")[0].strip()
        if face not in EXPECTED:
            problems.append("row %s: face %r not in EXPECTED" % (c[0], face))
        elif EXPECTED[face] != v:
            problems.append("row %s (%s): mark %r != pinned %r"
                            % (c[0], face, v, EXPECTED[face]))
    missing = [f for f in EXPECTED if f not in [c[1] for c in counted]]
    if missing:
        problems.append("pinned faces absent from the table: %s" % missing)

    tally = {v: marks.count(v) for v in VALUES}
    total = sum(tally.values())
    line = "[three-valued] recomputed %d . reprinted %d . no %d => total %d / %d" % (
        tally["recomputed"], tally["reprinted"], tally["no"], total, DENOM)

    # section 1-bis: it must be exactly the faces whose gap cell starts with 有
    gap_faces = [c[1] for c in counted if c[6].lstrip("*").startswith("有")]
    bis = []
    in_bis = False
    for ln in lines:
        if ln.startswith("### 1-bis"):
            in_bis = True
            continue
        if in_bis and ln.startswith("## "):
            break
        if in_bis and ln.startswith("| ") and not ln.startswith("|---") and "| 面 |" not in ln:
            c = cells(ln)
            if len(c) >= 2 and c[0] and not c[0].startswith("---"):
                bis.append((c[0], c[1]))

    if [b[0] for b in bis] != gap_faces:
        problems.append("1-bis faces %s != gap faces %s" % ([b[0] for b in bis], gap_faces))
    if len(bis) != 12:
        problems.append("1-bis rows = %d, expected 12" % len(bis))
    empty = [b[0] for b in bis if not b[1].strip()]
    if empty:
        problems.append("1-bis rows with empty sentence: %s" % empty)

    # --- the section-3 skeleton reuses the SAME 12 gap faces.  If it quietly
    # drops one (or invents one), the skeleton's 3.5 sum would still be printed
    # as 12 by hand -- so check the membership, not the printed sum.
    skel = os.path.join(HERE, "SECTION3-SKELETON-20261030.md")
    if not os.path.isfile(skel):
        # a missing file must NOT read as "nothing to check" -- that is the
        # "cannot judge" masquerading as "passed" failure mode.
        problems.append("SECTION3-SKELETON-20261030.md not found next to this script "
                        "=> the 3.5 membership check did not run")
    else:
        sl = io.open(skel, encoding="utf-8", newline="").read().splitlines()
        shapes, claimed = [], 0
        inside = False
        for ln in sl:
            if ln.startswith("### §3.5"):
                inside = True
                continue
            if inside and ln.startswith("## "):
                break
            if not (inside and ln.startswith("|")):
                continue
            c = cells(ln)
            if len(c) == 4 and c[3].isdigit():
                shapes.append((c[0].strip("* "), c[2], int(c[3])))
                claimed += int(c[3])
        named = [f.strip() for _, fs, _ in shapes for f in fs.split("·")]
        if sorted(named) != sorted(gap_faces):
            only_s = sorted(set(named) - set(gap_faces))
            only_m = sorted(set(gap_faces) - set(named))
            problems.append("skeleton 3.5 faces != matrix gap faces "
                            "(only in skeleton: %s / only in matrix: %s)" % (only_s, only_m))
        if len(named) != len(set(named)):
            problems.append("skeleton 3.5 lists a face twice: %s" % named)
        if claimed != len(gap_faces):
            problems.append("skeleton 3.5 per-class counts sum to %d, gap faces %d"
                            % (claimed, len(gap_faces)))
        for name, fs, n in shapes:
            got = len([f for f in fs.split("·") if f.strip()])
            if got != n:
                problems.append("skeleton 3.5 class %s: %d faces listed, count says %d"
                                % (name, got, n))
        print("skeleton shapes=%d  faces_listed=%d  counts_sum=%d"
              % (len(shapes), len(named), claimed))

    # the 16th row must exist and must not be counted
    deployed = [ln for ln in lines if ln.startswith("| 部署 |")]
    if len(deployed) != 1:
        problems.append("expected exactly 1 '部署' row, found %d" % len(deployed))

    print(line)
    print("rows=%d  gap_faces=%d  bis_rows=%d  deployed_row=%d"
          % (len(counted), len(gap_faces), len(bis), len(deployed)))
    if total != DENOM:
        problems.append("total %d != %d" % (total, DENOM))
    if problems:
        for p in problems:
            print("FAIL " + p)
        print("RESULT: TALLY-MISMATCH")
        return 1
    print("RESULT: TALLY-OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
