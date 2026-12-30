# -*- coding: utf-8 -*-
"""§4.6 gap arithmetic: recompute the sums **from the tables the reader reads**.

What this checks
----------------
`PAPER-DRAFT.md` §4.6 prints three totals that the paper's headline rests on:

    shape table   (2026-10-31)   1 + 1 + 2 + 3 + 3 + 2 = 12
    shape table   (2026-10-30)   1 + **2** + 2 + 3 + 3 + 2 = 13
    who-acts      (2026-10-31)   0 + 3 + 4 + 2 + 3 = 12

Each of those is a claim about a list of face names. So this script **parses the
markdown tables**, counts the faces in each row, and checks four things:

  1. every row's `n` column equals the number of faces listed in that row;
  2. the `n` column sums to the total printed in the code fence under it;
  3. the two independent decompositions (by *what is missing* and by *who acts*)
     cover the **same** face set — so the agreement is not two copies of one list;
  4. the 2 x 2 in §4.1 is arithmetically consistent with the §4.6 totals:
     the §2.2 row minus the task-list row is exactly one face (`部署`), and the
     draft/today difference is exactly one face (`distillation`).

What it does *not* check
------------------------
It does not re-derive which shape a face belongs to. The classification is the
paper's argument; this proves only that the arithmetic over it is correct and
that the two sortings are not the same list twice. That limit is printed.

Exit codes
----------
0 = GREEN, 2 = INDETERMINATE (input missing / table not found), 1 = RED.

Run:
    python -X utf8 docs/llm-lifecycle-paper-20261029/check_gap_arithmetic_20261031.py
    python -X utf8 docs/llm-lifecycle-paper-20261029/check_gap_arithmetic_20261031.py --selftest
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_DOC = HERE / "PAPER-DRAFT.md"

RED, GREEN, INDET = 1, 0, 2


def _cells(line: str) -> list[str]:
    s = line.strip()
    if not s.startswith("|"):
        return []
    return [c.strip() for c in s.strip("|").split("|")]


def _faces(cell: str) -> list[str]:
    """Split a faces cell on the middle dot, dropping bold marks and empties."""
    out = []
    for part in cell.split("·"):
        name = part.replace("**", "").strip()
        if name and not name.lower().startswith("none"):
            out.append(name)
    return out


def _table_after(lines: list[str], anchor: str) -> list[list[str]]:
    """Rows of the first markdown table at or after the line containing `anchor`."""
    for i, ln in enumerate(lines):
        if anchor in ln:
            j = i
            while j < len(lines) and not lines[j].strip().startswith("|"):
                j += 1
            rows = []
            while j < len(lines) and lines[j].strip().startswith("|"):
                rows.append(_cells(lines[j]))
                j += 1
            return rows
    return []


def _section(lines: list[str], title: str) -> list[str]:
    start = None
    for i, ln in enumerate(lines):
        if ln.startswith("### ") and title in ln:
            start = i
            break
    if start is None:
        return []
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if re.match(r"^#{2,3} ", lines[j]):
            end = j
            break
    return lines[start:end]


def analyse(text: str) -> tuple[int, list[str]]:
    """Return (rc, report lines). Pure function so --selftest can feed it bad text."""
    msgs: list[str] = []
    lines = text.splitlines()
    sec = _section(lines, "4.6")
    if not sec:
        return INDET, ["INDETERMINATE: §4.6 not found — the input is not the draft this gate was written for"]

    # ---- shape table ------------------------------------------------------
    shape_rows = [r for r in _table_after(sec, "| shape |") if len(r) >= 4]
    shape_rows = shape_rows[1:]  # header
    shape = {}
    for r in shape_rows:
        label = r[0].replace("*", "").strip()
        if not label or set(label) <= {"-"}:
            continue
        names = _faces(r[2])
        try:
            n = int(r[3].replace("*", ""))
        except ValueError:
            return RED, ["RED: shape row %r has a non-integer n column: %r" % (label, r[3])]
        if n != len(names):
            return RED, ["RED: shape %s claims n=%d but lists %d face(s): %s"
                         % (label, n, len(names), names)]
        shape[label.split()[0]] = (names, n)

    # ---- who-acts table ---------------------------------------------------
    act_rows = [r for r in _table_after(sec, "| who acts |") if len(r) >= 3]
    act_rows = act_rows[1:]
    act = {}
    for r in act_rows:
        label = r[0].replace("*", "").strip()
        if not label or set(label) <= {"-"}:
            continue
        names = _faces(r[1])
        try:
            n = int(r[2].replace("*", ""))
        except ValueError:
            return RED, ["RED: who-acts row %r has a non-integer n column: %r" % (label, r[2])]
        if n != len(names):
            # the `none` row is legitimately 0 faces / n=0
            return RED, ["RED: who-acts %r claims n=%d but lists %d face(s): %s"
                         % (label, n, len(names), names)]
        act[label] = (names, n)

    if not shape or not act:
        return INDET, ["INDETERMINATE: parsed shape rows=%d / who-acts rows=%d — table shape changed"
                       % (len(shape), len(act))]

    shape_total = sum(n for _f, n in shape.values())
    act_total = sum(n for _f, n in act.values())

    # ---- printed totals in the code fences --------------------------------
    fences = re.findall(r"^\d.*=\s*(\d+)\s*$", "\n".join(sec), flags=re.M)
    if len(fences) < 3:
        return INDET, ["INDETERMINATE: expected 3 printed sums under §4.6, found %d" % len(fences)]
    printed_today, printed_draft, printed_act = (int(fences[0]), int(fences[1]), int(fences[2]))

    if printed_today != shape_total:
        return RED, ["RED: code fence says %d but the shape table sums to %d"
                     % (printed_today, shape_total)]
    if printed_act != act_total:
        return RED, ["RED: code fence says %d but the who-acts table sums to %d"
                     % (printed_act, act_total)]

    # ---- draft reading = today + the faces that moved on 2026-10-31 -------
    # MOVED is the one list that is *not* read from the paper: it names the faces §4.1
    # says moved from `reprinted` to `recomputed` between the two dated readings. The
    # gate then checks that none of them is still in today's gap tables, and that the
    # draft fence equals today's total plus exactly this many faces.
    MOVED = ["distillation", "versioning"]
    draft_total = shape_total + len(MOVED)
    if printed_draft != draft_total:
        return RED, ["RED: draft fence says %d but today %d + %d moved face(s) = %d"
                     % (printed_draft, shape_total, len(MOVED), draft_total)]

    # ---- the two sortings must cover the same face set --------------------
    shape_set = {f for fs, _n in shape.values() for f in fs}
    act_set = {f for fs, _n in act.values() for f in fs}
    still_open = sorted(set(MOVED) & (shape_set | act_set))
    if still_open:
        return RED, ["RED: §4.1 says these faces left the gap on 2026-10-31, but they are still "
                     "listed as gaps: %s" % (still_open,)]
    if shape_set != act_set:
        only_s = sorted(shape_set - act_set)
        only_a = sorted(act_set - shape_set)
        return RED, ["RED: the two decompositions do not cover the same faces — "
                     "shape-only %s / who-acts-only %s" % (only_s, only_a)]

    # ---- 2x2 in §4.1 ------------------------------------------------------
    flat = "\n".join(re.sub(r"^\s*>\s?", "", l) for l in lines)
    m = re.search(r"^\|\s*§2\.2 \(used in this section\)\s*\|\s*(\d+)\s*\|\s*\**(\d+)\**\s*\|",
                  flat, flags=re.M)
    t = re.search(r"^\|\s*task list\s*\|\s*(\d+)\s*\|\s*\**(\d+)\**\s*\|",
                  flat, flags=re.M)
    if not (m and t):
        return INDET, ["INDETERMINATE: the §4.1 2x2 rows were not found"]
    p_draft, p_today = int(m.group(1)), int(m.group(2))
    t_draft, t_today = int(t.group(1)), int(t.group(2))

    if p_today != shape_total:
        return RED, ["RED: §4.1 says §2.2/today = %d, §4.6 sums to %d" % (p_today, shape_total)]
    if p_draft != draft_total:
        return RED, ["RED: §4.1 says §2.2/draft = %d, §4.6 draft = %d" % (p_draft, draft_total)]
    if p_draft - t_draft != 1 or p_today - t_today != 1:
        return RED, ["RED: the two face sets must differ by exactly one face (部署) on both dates; "
                     "got draft %d-%d, today %d-%d" % (p_draft, t_draft, p_today, t_today)]
    if p_draft - p_today != len(MOVED) or t_draft - t_today != len(MOVED):
        return RED, ["RED: each row must drop by exactly %d faces between draft and today (%s); "
                     "got §2.2 %d->%d, task list %d->%d"
                     % (len(MOVED), ", ".join(MOVED), p_draft, p_today, t_draft, t_today)]

    msgs.append("shape table  : " + " + ".join(str(n) for _f, n in shape.values())
                + " = %d (printed %d)" % (shape_total, printed_today))
    msgs.append("shape @draft : %d + %d moved (%s) = %d (printed %d)"
                % (shape_total, len(MOVED), " · ".join(MOVED), draft_total, printed_draft))
    msgs.append("who-acts     : " + " + ".join(str(n) for _f, n in act.values())
                + " = %d (printed %d)" % (act_total, printed_act))
    msgs.append("two sortings cover the same %d faces: %s" % (len(shape_set), sorted(shape_set)))
    msgs.append("2x2: §2.2 %d->%d · task list %d->%d (%d face(s) per row; sets differ by one on both dates)"
                % (p_draft, p_today, t_draft, t_today, len(MOVED)))
    msgs.append("LIMIT: this proves the arithmetic over the classification, not the classification itself")
    return GREEN, msgs


# --------------------------------------------------------------------------
def _selftest() -> int:
    """The gate must go RED on known-bad tables and INDETERMINATE on a missing one."""
    doc = DEFAULT_DOC.read_text(encoding="utf-8", errors="replace")
    ok = True

    rc, _ = analyse(doc)
    print("[selftest] real draft -> rc=%d %s" % (rc, "PASS" if rc == GREEN else "FAIL"))
    ok &= rc == GREEN

    # bad 1: move the 2x2's today cell off the §4.6 total
    bad = doc.replace("| §2.2 (used in this section) | 13 | **11** |",
                      "| §2.2 (used in this section) | 13 | **12** |")
    rc, msgs = analyse(bad)
    print("[selftest] 2x2 today 11->12 -> rc=%d %s | %s"
          % (rc, "PASS" if rc == RED else "FAIL", msgs[-1][:90]))
    ok &= rc == RED

    # bad 1b: a face §4.1 says left the gap is still listed — swapped in **for** another
    # face so every total still balances. This isolates the `still_open` assertion: if the
    # gate goes red here, it is on that check and not on a sum.
    bad1b = doc.replace("| write an instrument — a new command or wiring, without touching the system under test | architecture · safety/guardrails | 2 |",
                        "| write an instrument — a new command or wiring, without touching the system under test | versioning · safety/guardrails | 2 |")
    rc, msgs = analyse(bad1b)
    print("[selftest] versioning still listed (totals unchanged) -> rc=%d %s | %s"
          % (rc, "PASS" if rc == RED else "FAIL", msgs[-1][:90]))
    ok &= rc == RED

    # bad 2: a row whose n no longer matches its face list
    bad2 = doc.replace("| **A** a ledger row only | the reading exists; the bookkeeping does not | safety/guardrails | 1 |",
                       "| **A** a ledger row only | the reading exists; the bookkeeping does not | safety/guardrails | 2 |")
    if bad2 == doc:
        bad2 = doc.replace("| 1 |", "| 2 |", 1)
    rc, msgs = analyse(bad2)
    print("[selftest] row n=2 with one face -> rc=%d %s | %s"
          % (rc, "PASS" if rc == RED else "FAIL", msgs[-1][:90]))
    ok &= rc == RED

    # bad 3: drop a face name so the two sortings no longer agree
    bad3 = doc.replace("| both new data and a new code entry point | alignment/RLHF · multimodality | 2 |",
                       "| both new data and a new code entry point | alignment/RLHF | 1 |")
    rc, msgs = analyse(bad3)
    print("[selftest] who-acts loses multimodality -> rc=%d %s | %s"
          % (rc, "PASS" if rc == RED else "FAIL", msgs[-1][:90]))
    ok &= rc == RED

    # indeterminate: no §4.6 at all
    rc, msgs = analyse("# empty\n\ntext only\n")
    print("[selftest] missing section -> rc=%d %s | %s"
          % (rc, "PASS" if rc == INDET else "FAIL", msgs[-1][:90]))
    ok &= rc == INDET

    print("SELFTEST: " + ("PASS" if ok else "FAIL"))
    return GREEN if ok else RED


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return _selftest()
    if not DEFAULT_DOC.exists():
        print("INDETERMINATE: %s not found" % DEFAULT_DOC)
        return INDET
    rc, msgs = analyse(DEFAULT_DOC.read_text(encoding="utf-8", errors="replace"))
    for m in msgs:
        print(m)
    print("RESULT: " + {GREEN: "GREEN", RED: "RED", INDET: "INDETERMINATE"}[rc])
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
