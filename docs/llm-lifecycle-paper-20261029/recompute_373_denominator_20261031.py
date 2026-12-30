# -*- coding: utf-8 -*-
"""Reproduce the §3.7 denominator block (2026-10-31).

Claim under test (PAPER-DRAFT §3.7): the version-management judge globs
`_arms_7b/*/s*/TRAIN_MANIFEST.json` (19 manifests); the tree holds 128, of which
126 are seq=1024; running the judge's own two algorithms over the 109 it never
reaches gives 108 consistent / 1 mismatching / 0 missing, the mismatch being
sweep_v2/s20261011; dropped_oversize over all 128 sums to 2, both under
arms_FAKE fixtures.

Read-only. Zero GPU. Uses the producer's own `T._sha`, not a re-implementation.
"""
from __future__ import annotations

import datetime
import json
import pathlib
import sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
ROOT = REPO / "logs" / "tmp" / "_mc4"
sys.path.insert(0, str(REPO / "scripts"))
import mc4_qlora_train as T  # noqa: E402  (the producer's own hashing function)


def main() -> int:
    globbed = sorted(ROOT.glob("_arms_7b/*/s*/TRAIN_MANIFEST.json"))
    allm = sorted(ROOT.glob("**/TRAIN_MANIFEST.json"))
    reached = set(globbed)
    unreached = [m for m in allm if m not in reached]

    seq1024 = 0
    for m in allm:
        d = json.loads(m.read_text(encoding="utf-8"))
        if (d.get("config") or {}).get("seq") == 1024:
            seq1024 += 1

    ok = bad = miss = 0
    bad_names: list[str] = []
    for m in unreached:
        d = json.loads(m.read_text(encoding="utf-8"))
        root = REPO / d["corpus"]
        if not root.exists():
            miss += 1
            continue
        diffs = []
        for name, want in d["corpus_sha256"].items():
            p = root / name
            if not p.exists():
                diffs.append(f"{name}:missing")
            elif T._sha(p.read_text(encoding="utf-8")) != want:
                diffs.append(f"{name}:sha")
        if diffs:
            bad += 1
            bad_names.append(str(m.relative_to(ROOT)))
        else:
            ok += 1

    dropped = 0
    fake = 0
    for m in allm:
        d = json.loads(m.read_text(encoding="utf-8"))
        n = len(d.get("dropped_oversize") or [])
        dropped += n
        if n and "arms_FAKE" in str(m):
            fake += n

    newest = max(allm, key=lambda p: p.stat().st_mtime)
    newest_seq = (json.loads(newest.read_text(encoding="utf-8")).get("config") or {}).get("seq")

    print(f"globbed={len(globbed)} all={len(allm)} seq1024={seq1024} unreached={len(unreached)}")
    print(
        "newest=%s mtime=%s seq=%s"
        % (
            newest.relative_to(ROOT),
            datetime.datetime.fromtimestamp(newest.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            newest_seq,
        )
    )
    print(f"unreached: ok={ok} bad={bad} missing_dir={miss}")
    print(f"mismatch={bad_names}")
    print(f"dropped_oversize_total={dropped} under_arms_FAKE={fake}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
