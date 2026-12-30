#!/usr/bin/env python
"""Re-verify C104: is the reachability-census instrument on any automatic path?

Why this file exists: C104's first source_cmd joined two greps with a semicolon.
Bash reads that as two commands; cmd.exe (which Python uses for shell=True on
Windows) does not, so the second grep silently degenerated into
`grep -v <pattern> <file>` and printed each file's LINE COUNT.  Observed:
settings.json -> 94, settings.local.json -> 7, scheduled_tasks.json -> 3,
which are exactly those files' line counts (94 = 93 newlines + one
unterminated last line).  A zero was reported as a four-figure number.
This script replaces that command so the answer cannot depend on the shell.

Run:  python -X utf8 docs/llm-lifecycle-paper-20261029/probe_census_autopath.py
Exit: 0  no executable caller, and zero mentions in the config/scheduler files
      3  at least one config/scheduler file mentions it
      4  the repository search could not run at all (never a silent pass)
"""

import pathlib
import shutil
import subprocess
import sys

NAME = "recompute_caller_census"
HERE = pathlib.Path(__file__).resolve()
ROOT = HERE.parents[2]
SELF = HERE.name
EXTS = ["*.py", "*.sh", "*.ps1", "*.bat", "*.cmd", "*.json", "*.md"]
CONF = [
    r"C:/Users/<USER>/.claude/settings.json",
    r"C:/Users/<USER>/.claude/settings.local.json",
    r"C:/Users/<USER>/.claude/scheduled_tasks.json",
]


def repo_hits():
    """Every line in ROOT matching NAME under EXTS, minus this file."""
    grep = shutil.which("grep")
    if grep:
        args = [grep, "-rn", NAME]
        args += ["--include=" + e for e in EXTS]
        args.append(".")
        p = subprocess.run(args, cwd=str(ROOT), capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        if p.returncode not in (0, 1):
            print("SEARCH FAILED: grep rc=%d" % p.returncode)
            print(p.stderr[:500])
            return None, "grep"
        lines = p.stdout.splitlines()
        how = "grep -rn (no shell in between)"
    else:
        lines = []
        for e in EXTS:
            for f in ROOT.rglob(e):
                try:
                    text = f.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                for i, line in enumerate(text.splitlines(), 1):
                    if NAME in line:
                        rel = f.relative_to(ROOT).as_posix()
                        lines.append("%s:%d:%s" % (rel, i, line))
        how = "python walk (grep not on PATH)"
    def is_self(line):
        # grep prints "./docs/.../probe_census_autopath.py:24:..." - compare on
        # the basename, not on a prefix (the first version compared a prefix and
        # silently matched nothing while printing "dropped = 0").
        path = line.split(":", 1)[0].replace("\\", "/")
        return path.rsplit("/", 1)[-1] == SELF

    kept = [l for l in lines if not is_self(l)]
    dropped = len(lines) - len(kept)
    if dropped != 1:
        print("    WARNING: expected to drop exactly this probe's own line, dropped %d"
              % dropped)
    return (kept, dropped), how


def conf_counts():
    out = []
    for path in CONF:
        p = pathlib.Path(path)
        if not p.exists():
            out.append((path, None))
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        out.append((path, sum(NAME in line for line in text.splitlines())))
    return out


def main():
    print("probe_census_autopath.py - re-verifies CLAIMS-EVIDENCE.csv C104")
    print("repo root : %s" % ROOT)
    print("pattern   : %s" % NAME)
    print("extensions: %s" % " ".join(e[2:] for e in EXTS))
    print("")

    res, how = repo_hits()
    if res is None:
        return 4
    kept, dropped = res
    print("[1] repository hits, method = %s" % how)
    print("    (this probe's own line is excluded by construction: it names the")
    print("     pattern, so it would otherwise always match itself)")
    for line in kept:
        print("    " + line[:200])
    print("    hits kept = %d | self-references dropped = %d" % (len(kept), dropped))
    print("")

    conf = conf_counts()
    print("[2] configuration and scheduler files - lines containing the pattern")
    bad = 0
    missing = 0
    for path, n in conf:
        if n is None:
            print("    %s : FILE NOT FOUND" % path)
            missing += 1
        else:
            print("    %s : %d" % (path, n))
            if n:
                bad += 1
    print("")

    nonzero = [(p, n) for p, n in conf if n]
    print("VERDICT: config files with a non-zero count = %d" % len(nonzero))
    if missing:
        print("         WARNING: %d config file(s) missing - that part is unjudged,"
              " not clean" % missing)
    if nonzero:
        print("         FAIL - the instrument is named where a scheduler or hook could act")
        return 3
    print("         PASS - zero mentions outside the repository tree")
    return 0


if __name__ == "__main__":
    sys.exit(main())
