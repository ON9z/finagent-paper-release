#!/usr/bin/env python
"""Run every command in the paper's reproduction appendix, one rc per command.

Why this exists: C96 used to say only "see Appendix; each of the sixteen
commands was run once and its rc recorded" - a pointer, not a command. A
pointer cannot fail. This runner executes the sixteen commands and prints the
denominator, because "16 of 16 ran and returned 0" and "11 ran, 5 were skipped"
must not be the same line of output.

The list below and the paper's fenced block are compared as SETS, in both
directions: every command in the list must appear verbatim in the appendix, and
every command in the appendix must appear in the list. A subset check in one
direction would be blind to the other - adding a seventeenth command to the
appendix while this list stayed at sixteen would otherwise run sixteen, print
16 of 16 and return 0. (The one-way version of this check existed until
2026-10-30; the relaxed direction was never exercised.)

Interpreter: C96 is a Python 3.14.6 reading. The runner refuses to run under
anything else, and it refuses to run the commands with anything else - a 3.11
venv has produced a different rc on unchanged code before.

Run:  python -X utf8 docs/llm-lifecycle-paper-20261029/run_all_claims.py
Out:  line 1 is `INTERPRETER <version> at <path>` and line 2 is `WHEN <date>`,
       so two logs can be compared without guessing which python or which day;
       every line is flushed, so a killed run still leaves the commands it
       reached.
Exit: 0 = all 16 executed and all rc == 0
      2 = at least one non-zero rc, or at least one command was skipped
      3 = the interpreter is not 3.14, the list and the appendix are not the
          same set, or a command is not of the form `python -X utf8 <script>`
"""

import datetime
import pathlib
import re
import shlex
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve()
ROOT = HERE.parents[2]
PAPER = HERE.parent / "PAPER-DRAFT.md"
TIMEOUT = 900  # seconds per command; the census instrument alone needs ~7 min

CMDS = [
    "python -X utf8 docs/llm-lifecycle-paper-20261029/repro_negcontrols.py",
    "python -X utf8 docs/llm-lifecycle-paper-20261029/repro_decode_table.py",
    "python -X utf8 scripts/_lifecycle_formalism_conformance_20261026.py",
    "python -X utf8 scripts/_ledger_checklist_20261029.py --selftest",
    "python -X utf8 docs/marathon/four_arm_verdict.py --selftest",
    "python -X utf8 docs/marathon/a5_llm_instantiation.py",
    "python -X utf8 docs/llm-lifecycle-paper-20261029/score_blind_20261029.py "
    "logs/tmp/_mc4/r2_d2_20261029/CODER_OUT_FLAT.jsonl",
    "python -X utf8 docs/llm-lifecycle-paper-20261029/decompose_blind_20261029.py",
    "python -X utf8 docs/llm-lifecycle-paper-20261029/check_rollup_precedence_20261029.py",
    "python -X utf8 docs/llm-lifecycle-paper-20261029/verify_d3_quotes_20261029.py",
    "python -X utf8 docs/llm-lifecycle-paper-20261029/verify_d3_quotes_20261029.py --class D1",
    "python -X utf8 docs/llm-lifecycle-paper-20261029/falsify_markdown_hypothesis_20261029.py",
    "python -X utf8 docs/llm-lifecycle-paper-20261029/recompute_c1_3_20261029.py",
    "python -X utf8 docs/llm-lifecycle-paper-20261029/verify_two_ruler_rank_flip_20261029.py",
    "python -X utf8 docs/llm-lifecycle-paper-20261029/recompute_cluster_checks_20261029.py",
    "python -X utf8 docs/llm-lifecycle-paper-20261029/recompute_caller_census_20261030.py",
]
EXPECTED = 16


def bad_prefix(cmds):
    """The first command that is not `python -X utf8 <script> ...`, else None.

    The existence check below takes token 3 as the script path. That is only
    true for this exact prefix; on any other shape it would silently check the
    existence of an argument instead of the script.
    """
    for cmd in cmds:
        argv = shlex.split(cmd)
        if len(argv) < 4 or argv[:3] != ["python", "-X", "utf8"]:
            return cmd
    return None


def appendix_commands():
    """The command lines of the paper's fenced python block.

    Returns (list_of_commands, number_of_candidate_blocks). The paper must have
    exactly one fenced block whose every non-blank line starts with "python ".
    """
    text = PAPER.read_text(encoding="utf-8")
    blocks = re.findall(r"^```[^\n]*\n(.*?)^```", text, re.S | re.M)
    picked = []
    for b in blocks:
        lines = [l.strip() for l in b.splitlines() if l.strip()]
        if len(lines) > 1 and all(l.startswith("python ") for l in lines):
            picked.append(lines)
    if len(picked) != 1:
        return None, len(picked)
    return picked[0], 1


def main():
    if sys.version_info[:2] != (3, 14):
        print("REFUSING: this runner must use 3.14 (C96 is a 3.14 reading); "
              "got %s at %s" % (sys.version.split()[0], sys.executable))
        return 3

    if len(CMDS) != EXPECTED:
        print("REFUSING: this list has %d commands, expected %d"
              % (len(CMDS), EXPECTED))
        return 3
    bad = bad_prefix(CMDS)
    if bad:
        print("REFUSING: not a `python -X utf8 <script> ...` command: " + bad)
        return 3

    appendix, nblocks = appendix_commands()
    if appendix is None:
        print("REFUSING: expected exactly 1 fenced block of python commands in "
              "PAPER-DRAFT.md, found %d" % nblocks)
        return 3
    if len(appendix) != EXPECTED:
        print("REFUSING: the appendix block has %d commands, expected %d"
              % (len(appendix), EXPECTED))
        return 3
    only_in_list = [c for c in CMDS if c not in appendix]
    only_in_paper = [c for c in appendix if c not in CMDS]
    if only_in_list or only_in_paper:
        print("REFUSING: the list and the appendix are not the same set of commands")
        for c in only_in_list:
            print("   in this list, not in the appendix: " + c)
        for c in only_in_paper:
            print("   in the appendix, not in this list: " + c)
        return 3

    # Name the interpreter in the output, not only in the guard: a log that
    # says "rc=0" without saying which python cannot be compared with a log
    # produced by a different one (3.14 -> rc=0 / 3.11 -> rc=1 has happened).
    print("INTERPRETER %s at %s" % (sys.version.split()[0], sys.executable), flush=True)
    # The date belongs in the output: row C96 asserts a dated reading, and a
    # log that does not print the date cannot be the evidence for one.
    print("WHEN %s" % datetime.datetime.now().isoformat(timespec="seconds"), flush=True)

    results = []
    for i, cmd in enumerate(CMDS, 1):
        # argv is ["python", "-X", "utf8", <script>, ...] - the script is index 3.
        if not (ROOT / cmd.split()[3]).exists():
            print("[%2d/%d] rc=SKIPPED(file missing) %s" % (i, len(CMDS), cmd), flush=True)
            results.append((i, cmd, "SKIPPED"))
            continue
        # Run with *this* interpreter rather than whatever "python" resolves to:
        # the version check above already proved this one is 3.14, and a PATH
        # shim is exactly how a 3.11 rc gets recorded under a 3.14 label.
        argv = shlex.split(cmd)
        argv[0] = sys.executable
        try:
            cp = subprocess.run(argv, cwd=str(ROOT),
                                capture_output=True, text=True,
                                encoding="utf-8", errors="replace",
                                timeout=TIMEOUT)
            rc = cp.returncode
            tail = (cp.stdout.strip().splitlines() or [""])[-1][:80]
        except subprocess.TimeoutExpired:
            rc, tail = "TIMEOUT", ""
        print("[%2d/%d] rc=%-3s %s" % (i, len(CMDS), rc, cmd), flush=True)
        if tail:
            print("        last line: %s" % tail, flush=True)
        results.append((i, cmd, rc))

    ran = [r for r in results if r[2] != "SKIPPED"]
    skipped = [r for r in results if r[2] == "SKIPPED"]
    bad = [r for r in ran if r[2] != 0]

    print("")
    print("SUMMARY executed %d of %d | skipped %d | non-zero %d"
          % (len(ran), EXPECTED, len(skipped), len(bad)))
    if skipped:
        print("  SKIPPED (not a pass): " + ", ".join("#%d" % r[0] for r in skipped))
    if bad:
        print("  NON-ZERO: " + ", ".join("#%d rc=%s" % (r[0], r[2]) for r in bad))
    return 0 if not bad and not skipped and len(ran) == EXPECTED else 2


if __name__ == "__main__":
    sys.exit(main())
