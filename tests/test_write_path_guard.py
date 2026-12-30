"""Self-proof tests for the write-path guard chain (backlog #66 + #69).

WHY THIS FILE EXISTS (user rule `work-style-guard-must-fail-on-known-bad`):
  a guard is only a guard if you can show it FAILS on a known-bad input. Every
  detector asserted here is ALSO asserted-against a reconstructed PRE-FIX version
  that must MISS it -- so the test is provably sensitive to the exact defect, not
  just green because the corpus is easy.

Two layers, both exercised against the REAL artifacts (no re-implementation):
  A. scripts/audit_write_paths.py -- the detectors (DROP/ALTER, to_sql, f-string
     table) and the "cannot compute a diff" exit code.
  B. .githooks/pre-commit -- driven end-to-end inside a throwaway git repo via a
     real `git commit`, because the hook's own control flow is the thing that was
     fail-open. A unit test of the script cannot catch a hook that ignores rc.
"""
from __future__ import annotations

import ast
import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
HOOK = ROOT / ".githooks" / "pre-commit"
AUDIT_SRC = ROOT / "scripts" / "audit_write_paths.py"
SNAP_REL = "docs/write-path-audit.snapshot.json"
# The hook hardcodes this interpreter. Test the REAL hook, not a rewrite -- so if
# the interpreter moves, skip loudly instead of silently testing a stub.
PY = r"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe"

pytestmark = pytest.mark.skipif(
    shutil.which("git") is None or not Path(PY).exists(),
    reason="needs git + the hook's hardcoded interpreter",
)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _load_audit():
    spec = importlib.util.spec_from_file_location("_audit_wp_t", AUDIT_SRC)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _git(repo: Path, *args: str):
    return subprocess.run(["git", *args], cwd=repo, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=120)


def _make_repo(tmp_path: Path) -> Path:
    """Throwaway repo containing COPIES of the real hook + real audit script."""
    repo = tmp_path / "repo"
    (repo / ".githooks").mkdir(parents=True)
    (repo / "scripts").mkdir(parents=True)
    (repo / "src").mkdir(parents=True)
    shutil.copy2(HOOK, repo / ".githooks" / "pre-commit")
    shutil.copy2(AUDIT_SRC, repo / "scripts" / "audit_write_paths.py")
    (repo / "src" / "x.py").write_text(
        'def f(conn):\n    conn.execute("INSERT INTO sim_trades VALUES (1)")\n',
        encoding="utf-8")

    assert _git(repo, "init", "-q", ".").returncode == 0
    _git(repo, "config", "user.email", "t@t")
    _git(repo, "config", "user.name", "t")
    _git(repo, "config", "core.autocrlf", "false")
    _git(repo, "config", "core.hooksPath", ".githooks")
    return repo


def _establish_baseline(repo: Path) -> None:
    """Commit code, then the snapshot ALONE (the documented baseline-refresh path)."""
    r = _git(repo, "add", "-A")
    assert r.returncode == 0, r.stderr
    r = _git(repo, "commit", "-qm", "baseline", "--no-verify")
    assert r.returncode == 0, r.stderr
    r = subprocess.run([PY, "-X", "utf8", "scripts/audit_write_paths.py", "--no-diff"],
                       cwd=repo, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    r = _git(repo, "add", SNAP_REL)
    assert r.returncode == 0, r.stderr
    r = _git(repo, "commit", "-qm", "snapshot alone", "--no-verify")
    assert r.returncode == 0, r.stderr


def _append_write(repo: Path, sql: str) -> None:
    p = repo / "src" / "x.py"
    p.write_text(p.read_text(encoding="utf-8")
                 + f'\n\ndef g(conn):\n    conn.execute("{sql}")\n', encoding="utf-8")
    _git(repo, "add", "src/x.py")


def _commit(repo: Path, msg="t"):
    return _git(repo, "commit", "-m", msg)


# ---------------------------------------------------------------------------
# A. detectors in scripts/audit_write_paths.py  (#69)
# ---------------------------------------------------------------------------

# The EXACT pre-fix pattern, transcribed from git history. If the new pattern ever
# stops being a strict superset, this test still tells us what was missed.
OLD_WRITE_RE_SRC = (r"(INSERT(?:\s+OR\s+REPLACE)?\s+INTO|UPDATE|DELETE\s+FROM"
                    r"|CREATE\s+TABLE)\s+[`\"\[]?(\w+)")

KNOWN_BAD = [
    'conn.execute("DROP TABLE IF EXISTS sim_trades")',
    'conn.execute("DROP VIEW IF EXISTS sim_positions")',
    'conn.execute("ALTER TABLE sim_positions ADD COLUMN peak_price REAL")',
    # ⚠ 4th class, found 2026-09-20 while regenerating the baseline -- NOT in the
    #   ledger's list of three. The OLD pattern had no room between `CREATE TABLE`
    #   and the table name, so `CREATE TABLE IF NOT EXISTS t1_settlement (...)` had
    #   its "table name" captured as the literal word **IF**, which is not a target
    #   table => the statement was skipped. That is the production spelling of every
    #   CREATE TABLE in this repo, so 11 statements on the order/exec surface
    #   (exec_*, pending_orders, t1_settlement, gate_rejections, pre_gate_signals,
    #   corporate_actions) were outside the audit entirely.
    'conn.execute("CREATE TABLE IF NOT EXISTS t1_settlement (x INT)")',
    'conn.execute("create table if not exists exec_account (x INT)")',
]


def test_pre_fix_regex_missed_all_three_known_bad():
    """Layer 0 of the self-proof: the OLD pattern really did miss these.

    Without this, a green suite proves nothing about the fix.
    """
    import re
    old = re.compile(OLD_WRITE_RE_SRC, re.I)
    audit = _load_audit()
    for line in KNOWN_BAD:
        assert not [m for m in old.finditer(line) if m.group(2) in audit.ALL_TABLES], \
            f"old regex unexpectedly caught: {line}"
        assert [m for m in audit.WRITE_RE.finditer(line)
                if m.group(2) in audit.ALL_TABLES], f"new regex MISSED: {line}"


def test_drop_is_reported_and_keeps_old_key_shape():
    """DROP/ALTER add keys; they must not rename existing ones."""
    import re
    audit = _load_audit()
    m = re.search(audit.WRITE_RE, 'x = "INSERT OR REPLACE INTO sim_trades VALUES (1)"')
    assert m.group(1).upper().replace(" ", "_") == "INSERT_OR_REPLACE_INTO"
    m = re.search(audit.WRITE_RE, 'conn.execute("DROP VIEW IF EXISTS sim_orders")')
    assert m.group(1).upper().replace(" ", "_") == "DROP_VIEW"
    assert m.group(2) == "sim_orders"


def test_step8_catches_to_sql_and_interpolated_table(tmp_path, monkeypatch):
    """#69 blind spots 2 and 3 need AST; the line regex misses both by construction."""
    audit = _load_audit()
    monkeypatch.setattr(audit, "ROOT", tmp_path)
    f = tmp_path / "m.py"
    f.write_text(
        'import pandas as pd\n'
        'def a(df, conn):\n'
        '    df.to_sql("sim_trades", conn)\n'
        'def b(df, conn):\n'
        '    df.to_sql(TBL, conn)\n'
        'def c(conn, tbl):\n'
        '    conn.execute(f"UPDATE {tbl} SET x=1")\n'
        'def d(conn):\n'
        '    conn.execute(f"DROP VIEW IF EXISTS {TBL}")\n',
        encoding="utf-8")
    keys = [h["key"] for h in audit.step8_dynamic_writes([f])]
    assert any(k.startswith("TO_SQL@sim_trades@") for k in keys), keys
    assert any("非字面" in k for k in keys), keys
    assert any(k.startswith("DYNTABLE@UPDATE@") for k in keys), keys
    assert any(k.startswith("DYNTABLE@DROP_VIEW@") for k in keys), keys


def test_step8_ignores_literal_sql():
    """No false positives: a plain parameterised execute must stay quiet."""
    audit = _load_audit()
    import tempfile
    p = Path(tempfile.mkdtemp()) / "m.py"
    p.write_text('def a(conn):\n    conn.execute("INSERT INTO sim_trades VALUES (?)", (1,))\n',
                 encoding="utf-8")
    # _rel() needs ROOT; do the rel-agnostic assertion instead of monkeypatching
    import unittest.mock as _m
    with _m.patch.object(audit, "ROOT", p.parent):
        assert audit.step8_dynamic_writes([p]) == []


def test_print_diff_surfaces_unregistered_dimension(capsys):
    """Anti-inert regression: a NEW dimension key must reach the hook's grep.

    The hook's only signal is `grep -E '^  [+-] '`. Pre-fix, _print_diff iterated a
    HARDCODED dimension list -- so adding a step without registering it made the new
    guard silently inert (it ran, and its output was thrown away).
    """
    audit = _load_audit()
    prev = {"call_sites": [], "write_surface": []}
    cur = {"call_sites": [], "write_surface": [], "brand_new_dim": ["X@f.py:1"]}
    changed = audit._print_diff(prev, cur)
    out = capsys.readouterr().out
    assert changed is True
    assert "+ X@f.py:1" in out, out


def test_meta_keys_do_not_manufacture_a_diff(capsys):
    """generated_at changes every run; it must never look like a surface change."""
    audit = _load_audit()
    prev = {"generated_at": "2026-01-01T00:00:00", "call_sites": ["a"]}
    cur = {"generated_at": "2026-09-20T12:00:00", "call_sites": ["a"]}
    assert audit._print_diff(prev, cur) is False


# ---------------------------------------------------------------------------
# B. the hook itself, end to end  (#66)
# ---------------------------------------------------------------------------

def test_hook_blocks_on_changed_surface(tmp_path):
    """Control: the happy-path block still works (guards against a hook that never blocks)."""
    repo = _make_repo(tmp_path)
    _establish_baseline(repo)
    _append_write(repo, "DELETE FROM sim_orders WHERE x=1")
    r = _commit(repo)
    assert r.returncode != 0, "hook let a changed write surface through"
    assert "write-path audit surface changed" in (r.stdout + r.stderr)


def test_hook_blocks_when_baseline_is_missing(tmp_path):
    """#66 hole 1: `git rm --cached <snapshot>` used to disable the gate forever.

    Pre-fix the audit printed a warning and exited 0 while emitting no `  + ` line,
    so the hook's grep found nothing and the commit sailed through.
    """
    repo = _make_repo(tmp_path)
    _establish_baseline(repo)
    assert _git(repo, "rm", "--cached", SNAP_REL).returncode == 0
    assert _git(repo, "commit", "-qm", "drop snapshot", "--no-verify").returncode == 0
    # direct evidence of the contract the hook relies on
    r = subprocess.run([PY, "-X", "utf8", "scripts/audit_write_paths.py", "--no-save"],
                       cwd=repo, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=300)
    assert r.returncode == 3, f"expected exit 3 (no baseline), got {r.returncode}\n{r.stdout}"
    assert not [ln for ln in r.stdout.splitlines() if ln.startswith("  + ")]

    _append_write(repo, "DELETE FROM sim_orders WHERE y=1")
    r = _commit(repo)
    assert r.returncode != 0, "hook allowed a commit with an inert (no-baseline) guard"
    assert "NO BASELINE" in (r.stdout + r.stderr)


def _break_scanner(repo: Path) -> None:
    p = repo / "scripts" / "audit_write_paths.py"
    s = p.read_text(encoding="utf-8").replace(
        "def main() -> int:\n    ap = argparse.ArgumentParser()",
        "def main() -> int:\n    raise RuntimeError('boom')\n    ap = argparse.ArgumentParser()", 1)
    assert "RuntimeError('boom')" in s
    p.write_text(s, encoding="utf-8")
    _git(repo, "add", "scripts/audit_write_paths.py")


def test_hook_blocks_when_scanner_crashes(tmp_path):
    """#66 hole 2: rc != 0 used to print 'not blocking' and exit 0."""
    repo = _make_repo(tmp_path)
    _establish_baseline(repo)
    _break_scanner(repo)
    _append_write(repo, "DELETE FROM sim_orders WHERE z=1")
    r = _commit(repo)
    assert r.returncode != 0, "hook allowed a commit while the scanner was broken"


def test_crash_message_says_the_scanner_failed_not_the_committer(tmp_path):
    """Lead requirement 1 (2026-09-20): fail-loud now blocks EVERYONE in a shared
    repo, so the message must not read as 'your change is bad'.

    Without this, N agents each re-investigate their own diff for a defect that is
    in the scanner. That turns a correct guard into a noise source and is how a
    fail-loud guard gets disabled again.
    """
    repo = _make_repo(tmp_path)
    _establish_baseline(repo)
    _break_scanner(repo)
    _append_write(repo, "DELETE FROM sim_orders WHERE z=1")
    r = _commit(repo)
    out = r.stdout + r.stderr
    assert r.returncode != 0
    assert "AUDIT SCANNER ITSELF FAILED" in out, out
    assert "NOT a problem with your change" in out, out
    # and it must hand the reader a first diagnostic step + the escape hatch
    assert "python scripts/audit_write_paths.py" in out, out
    assert "--no-verify" in out, out
    assert "CRASHED" not in out, "old ambiguous wording still present"


def test_crash_is_persisted_to_a_shared_log(tmp_path):
    """Lead requirement 2: persist the traceback, so the 2nd..Nth person to hit it
    does not have to re-run the scanner to find out why."""
    repo = _make_repo(tmp_path)
    _establish_baseline(repo)
    _break_scanner(repo)
    _append_write(repo, "DELETE FROM sim_orders WHERE z=1")
    r = _commit(repo)
    assert r.returncode != 0
    log = repo / "logs" / "audit_write_paths_crash.log"
    assert log.exists(), "crash was not persisted"
    text = log.read_text(encoding="utf-8", errors="replace")
    assert "RuntimeError: boom" in text, text
    assert "WHEN :" in text and "rc=" in text, text
    # the blocking message must point at the log so the reader finds it
    assert "audit_write_paths_crash.log" in (r.stdout + r.stderr)


def test_diff_view_is_not_silently_capped(tmp_path):
    """The reviewer must never be unable to see a specific ADD.

    The cap used to be `head -60`, and this batch alone produces 80+ ADD/REMOVE
    lines -- the lead's own probe added one line and could not find it in the
    output. A gate that hides entries looks enforced while hiding exactly what it
    exists to show.
    """
    repo = _make_repo(tmp_path)
    _establish_baseline(repo)
    # add MORE new surfaces than the old 60-line cap, so a regression is visible
    N = 80
    p = repo / "src" / "x.py"
    p.write_text(p.read_text(encoding="utf-8") + "\n\n" + "\n".join(
        f'def w{i}(conn):\n    conn.execute("DELETE FROM sim_orders WHERE i={i}")\n'
        for i in range(N)), encoding="utf-8")
    _git(repo, "add", "src/x.py")
    r = _commit(repo)
    out = r.stdout + r.stderr
    assert r.returncode != 0
    n_shown = sum(1 for ln in out.splitlines() if ln.startswith("  + "))
    assert n_shown > 60, f"diff view still capped near 60 ({n_shown} shown)"
    assert n_shown >= N, f"{N} changes but only {n_shown} shown"
    assert f"({N} ADD/REMOVE)" in out, out          # total is always reported
    assert "full list: python scripts/audit_write_paths.py --no-save" in out, out


def test_hook_gate_covers_a_yaml_only_commit(tmp_path):
    """#66 hole 3: the gate was `\\.(py|json)$` while step7 also reads yaml/toml/ini."""
    repo = _make_repo(tmp_path)
    _establish_baseline(repo)
    (repo / "cfg.yaml").write_text("order_entry: place_order\n", encoding="utf-8")
    assert _git(repo, "add", "cfg.yaml").returncode == 0
    r = _commit(repo)
    assert r.returncode != 0, "a yaml-only commit bypassed the whole audit"
    assert "write-path audit surface changed" in (r.stdout + r.stderr)


def test_hook_allows_unchanged_surface(tmp_path):
    """No false positives: an untouched surface must commit cleanly."""
    repo = _make_repo(tmp_path)
    _establish_baseline(repo)
    (repo / "README.md").write_text("hi\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    r = _commit(repo, "docs only")
    assert r.returncode == 0, r.stdout + r.stderr
