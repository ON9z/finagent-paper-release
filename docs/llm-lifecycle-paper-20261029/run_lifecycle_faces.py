# -*- coding: utf-8 -*-
"""Re-run the per-face lifecycle table (`LIFECYCLE-FACES.md`).

One row per face of `A5-llm-instantiation.md` §2.5.1f. For each face this prints

    FACE <name> | <the conformance script's own printed row> | <artifact> rc=<n> | <key line>

and one SUMMARY line carrying the denominator.

What this runner's own rc means
-------------------------------
`0` = all sixteen faces produced a row (the table is complete).
`2` = at least one face produced no row, or a named judge artifact was not
      found on disk.
⛔ It is NOT a statement about the faces' verdicts. A judge artifact that is red
   prints its own rc in its own field; the runner does not average those away.

Three outcomes per artifact, decided from the artifact's own output:
    OK           rc == 0
    RED          rc != 0 and the output does not say it could not judge
    UNDECIDABLE  the output contains 「判不了」 (the artifact says so itself)
    SKIPPED      the file is not on disk (rc=SKIPPED)
⛔ `SKIPPED` and `UNDECIDABLE` are printed as their own counts and never folded
   into `OK` — a face that could not be judged is not a face that passed.
`key-miss` counts artifacts whose quoted line no longer matches its key string;
   it is a non-zero exit too, so a stale quotation cannot rot silently.

Run:  python -X utf8 docs/llm-lifecycle-paper-20261029/run_lifecycle_faces.py
      python -X utf8 docs/llm-lifecycle-paper-20261029/run_lifecycle_faces.py --face 设计
"""
from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
CONFORMANCE = "scripts/_lifecycle_formalism_conformance_20261026.py"

# face -> judge artifacts named for that face in A5 §2.5.1f (the conformance
# script's `judge_files` column) plus the one artifact the census names for the
# same face.  Empty list = A5 names no judge for this face.
# `key` is the substring of the line this runner quotes as the artifact's key
# output line.  If nothing matches, the runner says so and falls back to the
# last line — a stale key is printed as stale, ⛔ not silently replaced.
ARTIFACTS = {
    "推理/解码": [
        {"path": "scripts/mc4_decode_guard.py", "key": "FAIL"},
        {"path": "scripts/_lifecycle_judge_decode_20261022.py", "key": "判决："},
    ],
    "评测/课程": [{"path": "docs/marathon/four_arm_verdict.py", "key": "判不了"}],
    "持续学习/抗遗忘": [{"path": "docs/marathon/four_arm_verdict.py", "key": "判不了"}],
    "版本管理": [{"path": "docs/marathon/version_face_reading.py", "key": "VERSION_ONE_SIDED"}],
}

TIMEOUT = 900


def run(argv):
    """Run one command from the repo root. Returns (rc, combined output)."""
    try:
        p = subprocess.run([sys.executable, "-X", "utf8"] + argv,
                           cwd=str(ROOT), capture_output=True, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return -1, "TIMEOUT after %ds" % TIMEOUT
    out = (p.stdout + b"\n" + p.stderr).decode("utf-8", errors="replace")
    return p.returncode, out


def last_lines(text, n=1):
    lines = [l.rstrip() for l in text.splitlines() if l.strip()]
    return " / ".join(lines[-n:]) if lines else "(no output)"


def key_line(text, needle):
    """(line, matched). The last line containing `needle`, else an explicit miss.

    ⚠ The miss is reported rather than swallowed: a key string that stops
    matching must be visible, and is counted in the SUMMARY, not silently
    replaced by whatever happens to be last.
    """
    hits = [l.rstrip() for l in text.splitlines() if needle in l]
    if hits:
        return hits[-1].strip(), True
    return "(no line matched %r; last line: %s)" % (needle, last_lines(text)), False


def classify(rc, text):
    """The artifact's own rc is the primary channel.

    `判不了` alone is not enough: `version_face_reading.py` uses that word to
    annotate an individual comparison that is structurally underpowered while
    the artifact itself judged fine (rc=0).  Reading only the word would have
    turned that green run into UNDECIDABLE — measured on 2026-10-30.
    """
    if rc != 0 and "判不了" in text:
        return "UNDECIDABLE"
    return "OK" if rc == 0 else "RED"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--face", default=None,
                    help="print only this face (exact name as in A5 §2.5.1f)")
    args = ap.parse_args()

    rc_j, out_j = run([CONFORMANCE, "--json"])
    rc_t, out_t = run([CONFORMANCE])
    if rc_j != 0 or rc_t != 0:
        print("REFUSING: the conformance script itself did not run (rc=%d/%d)" % (rc_j, rc_t))
        print(last_lines(out_j, 3))
        return 3
    data = json.loads(out_j[out_j.index("{"):])
    faces = data["faces"]

    # the conformance script's own per-face lines, keyed by face name
    own_line = {}
    for line in out_t.splitlines():
        s = line.strip()
        if not s:
            continue
        tok = s.split()
        if len(tok) >= 2 and tok[1] in {f["face"] for f in faces}:
            own_line[tok[1]] = s

    if args.face:
        wanted = [f for f in faces if f["face"] == args.face]
        if not wanted:
            print("NO SUCH FACE: %r (faces: %s)"
                  % (args.face, ", ".join(f["face"] for f in faces)))
            return 2
        faces = wanted

    counts = {"OK": 0, "RED": 0, "UNDECIDABLE": 0, "SKIPPED": 0}
    key_miss = 0
    runs = 0
    rows = 0
    for f in faces:
        name = f["face"]
        rows += 1
        print("FACE %s | %s | judge_files=%s"
              % (name, own_line.get(name, "(no line printed)"),
                 ",".join(f["judge_files"]) or "—"))
        arts = ARTIFACTS.get(name, [])
        if not arts:
            print("     artifact: —  (A5 §2.5.1f names no judge artifact for this face)")
        for art in arts:
            rel = art["path"]
            runs += 1
            if not (ROOT / rel).is_file():
                counts["SKIPPED"] += 1
                print("     artifact: %s  rc=SKIPPED (file not on disk)" % rel)
                continue
            rc, out = run([rel])
            st = classify(rc, out)
            counts[st] += 1
            kl, matched = key_line(out, art["key"])
            if not matched:
                key_miss += 1
            print("     artifact: %s  rc=%d  [%s]  %s" % (rel, rc, st, kl))

    print()
    print("SUMMARY faces %d | rows %d | with-artifact %d | artifact runs %d "
          "| OK %d | RED %d | UNDECIDABLE %d | SKIPPED %d | key-miss %d"
          % (len(faces), rows,
             sum(1 for f in faces if ARTIFACTS.get(f["face"])),
             runs, counts["OK"], counts["RED"], counts["UNDECIDABLE"],
             counts["SKIPPED"], key_miss))
    print("(this rc reports the table's completeness, ⛔ not the faces' verdicts)")
    return 0 if rows == len(faces) and counts["SKIPPED"] == 0 and key_miss == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
