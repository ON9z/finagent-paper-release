#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Recompute: "a present judge cell is a file on disk, not a face under judgement".

Two counts over the same 5 faces of the 16-face table, deliberately kept apart:
  (i)  an executable criterion file exists                 -> conformance checker
  (ii) a criterion file exists AND is on an automatic path -> this caller census

Read-only. Prints; writes nothing.

An "execution site" is a line that can actually start the file:
  * in a .sh file: a non-comment line whose first command token names it;
  * in a .py file: a line containing the name AND a process-spawning token
    (subprocess / Popen / check_output / os.system / run().
Docstrings, usage strings (CMD = "$ python ..."), imports and `log "..."` display
lines are NOT execution sites: matching the name as a string is not a caller.

Bidirectional: the three D2-chain tools must each come back with >=1 execution
site, otherwise the axis is vacuous and the census proves nothing.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CHECKER = REPO / "scripts" / "_lifecycle_formalism_conformance_20261026.py"
D2CHAIN = REPO / "logs" / "tmp" / "_mc4" / "_chain_d2_eval_20261029.py"

EXCLUDE_PARTS = {"__pycache__", "_bak", "data", "backups", "memory-backups",
                 "generated_factors", "node_modules", ".git", "finagent.egg-info",
                 "notebooks", ".venv", "venv"}
SPAWN = re.compile(r"(subprocess|Popen|check_output|os\.system|\brun\()")
SHELL_CMD = re.compile(r"^\s*(?:\(\s*)?(?:python|python3|bash|sh|source|exec|nohup|PY|\$\{?PY)\b")

EXPECT_PRESENT_FACES = {"设计", "推理/解码", "评测/课程", "持续学习/抗遗忘", "版本管理"}
CONTROLS = ["_r2_window_student_20261027.py", "_r2_paired_20261028.py", "mc4_field_regression.py"]


def iter_files():
    """Walk with pruning: excluded directories are never entered (a plain rglob
    still traverses data/ and backups/, which is where the time goes)."""
    for root, dirs, names in os.walk(REPO):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_PARTS]
        for n in names:
            if n.endswith((".py", ".sh")):
                yield Path(root) / n


def is_exec_site(path, line):
    st = line.strip()
    if not st or st.startswith("#"):
        return False
    if path.suffix == ".sh":
        return bool(SHELL_CMD.match(line))
    return bool(SPAWN.search(line))


_CACHE = {}
_FILES = None


def _files():
    """Every .py/.sh under REPO, read ONCE and kept.

    Reading inside `census()` meant the 12-name census re-walked and re-read the
    whole tree 12 times.  Measured 2026-10-30 (cProfile): 118,223 `_io.open` +
    236,476 `nt._getfinalpathname` calls, 37.4 s of the 38.1 s profile inside
    `census()`.  Nothing about the result depended on reading it 12 times.
    """
    global _FILES
    if _FILES is None:
        me = Path(__file__).resolve()
        out = []
        for p in iter_files():
            if p.resolve() == me:
                continue
            try:
                out.append((p, p.read_text(encoding="utf-8", errors="ignore")))
            except OSError:
                continue
        _FILES = out
    return _FILES


def census(name):
    """Return [(relpath, lineno, text)] execution sites for `name`, excluding its own file."""
    if name in _CACHE:
        return _CACHE[name]
    hits = []
    for p, text in _files():
        if p.name == name:
            continue
        if name not in text:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if name in line and is_exec_site(p, line):
                hits.append((p.relative_to(REPO).as_posix(), i, line.strip()[:110]))
    _CACHE[name] = hits
    return hits


def hook_entries():
    """(number of hook entries, the raw settings text)."""
    entries = 0
    texts = []
    for p in [Path(os.path.expanduser("~/.claude/settings.json")),
              Path(os.path.expanduser("~/.claude/settings.local.json"))]:
        if not p.exists():
            continue
        s = p.read_text(encoding="utf-8")
        d = json.loads(s)
        for ev, groups in (d.get("hooks") or {}).items():
            for g in groups:
                entries += len(g.get("hooks") or [])
        texts.append(s)
    return entries, "\n".join(texts)


def task_lines():
    """(number of lines, number of name hits, raw text). None on failure: cannot judge."""
    try:
        cp = subprocess.run(["schtasks", "/query", "/fo", "csv"], capture_output=True, timeout=180)
        txt = cp.stdout.decode("gbk", "replace")  # console codepage is not utf-8 here
    except Exception as e:
        print("  cannot judge: %r" % (e,))
        return None
    lines = txt.splitlines()
    hits = [l for l in lines
            if any(n in l for n in ("mc4_decode_guard", "version_face_reading",
                                    "four_arm_verdict", "a5_llm_instantiation"))]
    return (len(lines), len(hits), txt)


def ancestry(name, auto_text, seen=None, depth=0, maxd=6):
    """Walk execution sites upward. Returns (paths from name to roots, any_automatic_entry).

    A root (a name nothing executes) is a manual entry or a dead path: either way
    it is not an automatic path. A node counts as automatic only if a hook or a
    scheduled task names it. The D2 chain in the control group is a *live
    process*, not a hook or a task, so it is asserted separately.
    """
    if seen is None:
        seen = set()
    if name in seen or depth > maxd:
        return [], False
    seen = seen | {name}
    hits = census(name)
    auto = name in auto_text
    if not hits:
        return [[name]], auto
    paths = []
    for src, ln, txt in hits:
        caller = Path(src).name
        sub, a = ancestry(caller, auto_text, seen, depth + 1, maxd)
        auto = auto or a
        for p in sub:
            paths.append([name] + p)
    return paths, auto


def main():
    ok = True

    def chk(label, cond, extra=""):
        nonlocal ok
        print(("  OK   " if cond else "  FAIL ") + label + (("  " + extra) if extra else ""))
        if not cond:
            ok = False

    print("== self-test of the classifier (it must be able to say no) ==")
    xpy, xsh = Path("x.py"), Path("x.sh")
    chk("run([PY,'scripts/mc4_decode_guard.py']) -> execution site",
        is_exec_site(xpy, 'rc, _ = run([PY, "scripts/mc4_decode_guard.py"])'))
    chk('CMD = "$ python scripts/mc4_decode_guard.py" -> NOT an execution site',
        not is_exec_site(xpy, 'CMD = "$ python scripts/mc4_decode_guard.py"'))
    chk('# bash logs/tmp/_mc4/_chain_four_arms.sh -> NOT an execution site',
        not is_exec_site(xsh, "#   bash logs/tmp/_mc4/_chain_four_arms.sh --go"))
    chk('log "③ 判决（...four_arm_verdict.py）" -> NOT an execution site',
        not is_exec_site(xsh, 'log "③ 判决（docs/marathon/four_arm_verdict.py）"'))

    print("\n== (i) how many faces parse present, and which files do they name ==")
    cp = subprocess.run([sys.executable, "-X", "utf8", str(CHECKER), "--json"],
                        capture_output=True, text=True, encoding="utf-8")
    doc = json.loads(cp.stdout)
    summ = doc["summary"]
    present = [f for f in doc["faces"] if f.get("judge_state") == "present"]
    print("  checker rc=%d  judge_present=%d  judge_files_named=%d  judge_files_missing=%d"
          % (cp.returncode, summ["judge_present"], summ["judge_files_named"],
             summ["judge_files_missing"]))
    chk("present faces are exactly the five in the paper",
        {f["face"] for f in present} == EXPECT_PRESENT_FACES,
        "got %s" % sorted(f["face"] for f in present))
    files = []
    for f in present:
        print("    %-14s cell=%-30s files=%s"
              % (f["face"], f["judge_cell"][:30], f.get("judge_files")))
        files += f.get("judge_files", [])
    chk("the five faces name four files, all present on disk",
        len(files) == 4 and summ["judge_files_missing"] == 0)
    files = sorted(set(files)) + ["docs/marathon/a5_llm_instantiation.py"]

    entries, settings_text = hook_entries()
    tl = task_lines()
    auto_text = settings_text + "\n" + (tl[2] if tl else "")

    print("\n== (ii) who runs those files, transitively ==")
    for frag in files:
        base = Path(frag).name
        paths, auto = ancestry(base, auto_text)
        print("  %-28s ancestry:" % base)
        for chain in paths:
            print("      " + "  <-  ".join(chain))
        chk("  %s: no hook or scheduled task in its ancestry" % base, not auto,
            "%d path(s)" % len(paths))

    print("\n== hooks and scheduled tasks (they would make a path automatic) ==")
    print("  hook entries=%d  names found in settings=%s"
          % (entries, [n for n in ("mc4_decode_guard", "version_face_reading",
                                   "four_arm_verdict", "a5_llm_instantiation",
                                   "_chain_four_arms") if n in settings_text] or "none"))
    chk("no hook names any of the five",
        not any(n in settings_text for n in ("mc4_decode_guard", "version_face_reading",
                                             "four_arm_verdict", "a5_llm_instantiation")))
    print("  schtasks lines=%s hits=%s" % ((tl[0], tl[1]) if tl else tl))
    chk("scheduled tasks readable and contain no hit", tl is not None and tl[1] == 0)

    print("\n== control group: the axis must be able to come back positive ==")
    d2 = D2CHAIN.read_text(encoding="utf-8", errors="ignore").splitlines()
    for c in CONTROLS:
        site = [i + 1 for i, l in enumerate(d2) if c in l and is_exec_site(D2CHAIN, l)]
        print("  %-34s execution sites in D2 chain=%d %s" % (c, len(site), site))
        chk("  control " + c, len(site) >= 1)

    print("\nRESULT: " + ("CALLER-CENSUS-OK" if ok else "CALLER-CENSUS-FAILED"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
