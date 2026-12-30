# -*- coding: utf-8 -*-
"""Negative controls for the lifecycle conformance checker.

Claim under test: the checker in scripts/_lifecycle_formalism_conformance_20261026.py
really does go red on known-bad input, in three distinct ways, with three distinct codes:

    rc=1  a named criterion file does not exist on disk
    rc=2  the table no longer parses into 16 rows
    rc=3  a cell cannot be classified (unparsed) -- "cannot judge", never "pass"
    rc=0  the real, unmodified A5 table

Each fixture is a byte-copy of the real A5 with exactly one mutation. A5 itself is never
written. Fixtures go to a temp dir so they cannot be picked up by any repo-wide scan.

    python -X utf8 docs/llm-lifecycle-paper-20261029/repro_negcontrols.py
"""
import json
import pathlib
import subprocess
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parents[2]
A5 = REPO / "docs/marathon/A5-llm-instantiation.md"
CHECKER = REPO / "scripts/_lifecycle_formalism_conformance_20261026.py"


def build(tmp: pathlib.Path) -> dict:
    lines = A5.read_text(encoding="utf-8").splitlines()
    i0 = next(i for i, l in enumerate(lines) if l.startswith("### 2.5.1f"))
    i1 = next(i for i in range(i0 + 1, len(lines)) if lines[i].startswith("### 2.5.2"))
    row = next(i for i in range(i0, i1) if lines[i].startswith("| **蒸馏**"))
    out = {}

    def mutate(name, fn):
        L = lines[:]
        cells = L[row].strip().strip("|").split("|")
        fn(cells)
        L[row] = "|" + "|".join(cells) + "|"
        p = tmp / name
        p.write_text("\n".join(L), encoding="utf-8")
        out[name] = p

    mutate("unparsed.md", lambda c: c.__setitem__(5, " 略"))
    mutate("missing_file.md", lambda c: c.__setitem__(5, " ✅ `scripts/THIS_FILE_DOES_NOT_EXIST_9999.py`"))

    L = [l for i, l in enumerate(lines) if i != row]
    p = tmp / "fifteen_rows.md"
    p.write_text("\n".join(L), encoding="utf-8")
    out["fifteen_rows.md"] = p
    return out


def run(a5: pathlib.Path) -> tuple[int, dict | None]:
    """Return (rc, json doc). The doc is None when the checker rejects the table
    before emitting JSON (rc=2), so the caller must not assume it parses."""
    r = subprocess.run([sys.executable, "-X", "utf8", str(CHECKER), "--a5", str(a5), "--json"],
                       capture_output=True, text=True, encoding="utf-8")
    try:
        return r.returncode, json.loads(r.stdout)
    except json.JSONDecodeError:
        return r.returncode, None


def state_of(doc: dict | None, face: str = "蒸馏") -> str | None:
    if not doc:
        return None
    for f in doc["faces"]:
        if f["face"] == face:
            return f["judge_state"]
    return None


def main() -> int:
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="a5fixtures_"))
    fx = build(tmp)
    # (expected rc, expected judge_state of the mutated 蒸馏 row or None)
    # The state assertion is what makes this a control on the CLASSIFIER: rc=3
    # alone cannot distinguish `unparsed` from any future re-mapping of the
    # same code. 2026-10-29: the checker's fallback changed from "partial" to
    # "unparsed"; before this line was added, the fixture would have kept
    # passing rc=3 while testing a different state.
    expect = {"unparsed.md": (3, "unparsed"),
              "missing_file.md": (1, "present"),
              "fifteen_rows.md": (2, None)}
    bad = 0
    for name, (want, want_state) in expect.items():
        got, doc = run(fx[name])
        st = state_of(doc)
        ok = got == want and (want_state is None or st == want_state)
        bad += 0 if ok else 1
        print("%s %-20s expect rc=%d state=%-9s got rc=%d state=%s"
              % ("PASS" if ok else "FAIL", name, want, want_state, got, st))
    got, doc = run(A5)
    n_unp = sum(1 for f in doc["faces"] if f["judge_state"] == "unparsed") if doc else -1
    n_pre = sum(1 for f in doc["faces"] if f["judge_state"] == "present") if doc else -1
    ok = got == 0 and n_unp == 0 and n_pre > 0
    bad += 0 if ok else 1
    print("%s %-20s expect rc=0 state=present>0, unparsed=0 got rc=%d present=%d unparsed=%d"
          % ("PASS" if ok else "FAIL", "A5 (unmodified)", got, n_pre, n_unp))
    print()
    print("fixtures in %s" % tmp)
    print("RESULT: %s" % ("NEGATIVE-CONTROLS-OK" if bad == 0 else "FAILED %d" % bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
