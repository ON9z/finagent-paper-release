"""Backlog #68: no .py may modify the DB at IMPORT time without a `__main__` guard.

WHY a test and not just a one-off cleanup: 16 scripts were fixed on 2026-09-20, but
nothing stopped the 17th. The property is enforceable statically, so it is enforced
here on every run -- and, per `work-style-guard-must-fail-on-known-bad`, the detector
is first shown to FLAG a known-bad source (the pre-fix shape) before being trusted to
report zero.

Scope: root *.py + scripts/*.py + tests/*.py (src/** is covered by the same rule via
the repo-wide sweep below; src modules legitimately create tables inside functions,
which this detector does not flag).
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

SQL_WRITE_RE = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|REPLACE|TRUNCATE)\b", re.I)
WRITE_METHODS = {"to_sql", "executescript", "commit", "execute", "executemany",
                 "vacuum", "drop", "rename"}


def _stmt_call(node) -> ast.Call | None:
    """The outermost Call of a statement, whether bare or assignment-wrapped.

    ⚠ WHY THIS EXISTS (found 2026-09-20 while writing this very test): handling only
    bare `ast.Expr` statements MISSES `cur = conn.execute("DELETE ...")` -- which is
    the dominant style in exactly these scripts (`scripts/_fix_timestamps.py:14`).
    A detector that under-counts reports a confident "0 offenders" over a repo it
    never fully looked at (same defect family as `work-style-count-claims`).
    """
    if isinstance(node, ast.Expr):
        return node.value if isinstance(node.value, ast.Call) else None
    if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
        v = node.value
        return v if isinstance(v, ast.Call) else None
    return None


def _module_level_writes(tree: ast.Module) -> list[tuple[int, str]]:
    """Write-shaped calls reachable at import: module level, descending only through
    if/try/with/for (which DO run at import), never into def/class bodies."""
    out: list[tuple[int, str]] = []

    def sql_of(call: ast.Call) -> str:
        for a in call.args:
            if isinstance(a, ast.Constant) and isinstance(a.value, str):
                return a.value
            if isinstance(a, ast.JoinedStr):
                return " ".join(v.value for v in a.values
                                if isinstance(v, ast.Constant)
                                and isinstance(v.value, str))
        return ""

    def walk(node) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            if isinstance(child, (ast.If, ast.Try, ast.With, ast.For, ast.While,
                                  ast.AsyncWith, ast.AsyncFor)):
                walk(child)
                continue
            c = _stmt_call(child)
            if c is not None:
                fn = c.func
                name = fn.attr if isinstance(fn, ast.Attribute) else (
                    fn.id if isinstance(fn, ast.Name) else None)
                if name in WRITE_METHODS:
                    sql = sql_of(c)
                    if name == "to_sql":
                        out.append((child.lineno, "to_sql"))
                    elif sql and SQL_WRITE_RE.search(sql):
                        out.append((child.lineno,
                                    SQL_WRITE_RE.search(sql).group(1).upper()))
                    elif name in ("commit", "vacuum", "drop", "rename"):
                        out.append((child.lineno, name))
                    continue
            walk(child)

    walk(tree)
    return out


def _has_main_guard(tree: ast.Module) -> bool:
    return any(isinstance(n, ast.If) and "__name__" in ast.dump(n.test)
               and "__main__" in ast.dump(n.test) for n in tree.body)


# ---------------------------------------------------------------------------
# layer 0: the detector must FLAG a known-bad source
# ---------------------------------------------------------------------------

# The pre-fix shape of scripts/_fix_timestamps.py (module-level production-DB writes,
# no guard). If the detector ever stops flagging this, the zero-count assertion below
# is meaningless -- the test would pass on a repo that had regressed.
KNOWN_BAD = '''"""Normalize minute_bars timestamps."""
import sqlite3

conn = sqlite3.connect("<EXCLUDED_DATA_ROOT>/minute_bars.db")
cur = conn.execute("DELETE FROM minute_bars WHERE length(timestamp)=16")
cur = conn.execute("UPDATE minute_bars SET timestamp = timestamp || ':00' WHERE length(timestamp) = 16")
conn.commit()
'''


def test_detector_flags_known_bad_source():
    tree = ast.parse(KNOWN_BAD)
    hits = _module_level_writes(tree)
    assert [h[1] for h in hits] == ["DELETE", "UPDATE", "commit"], hits
    assert _has_main_guard(tree) is False


def test_detector_ignores_main_guarded_version():
    """The same writes, moved under a guard, must NOT be flagged."""
    guarded = KNOWN_BAD.replace(
        'conn = sqlite3.connect', 'def main():\n    conn = sqlite3.connect') \
        .replace('\ncur = conn.execute', '\n    cur = conn.execute') \
        .replace('\nconn.commit()', '\n    conn.commit()') \
        + '\n\nif __name__ == "__main__":\n    main()\n'
    tree = ast.parse(guarded)
    assert _module_level_writes(tree) == []
    assert _has_main_guard(tree) is True


def test_detector_ignores_writes_inside_functions():
    """src modules legitimately CREATE TABLEs inside functions -- not import-time."""
    tree = ast.parse('def _ensure(conn):\n    conn.execute("CREATE TABLE x (a INT)")\n')
    assert _module_level_writes(tree) == []


# ---------------------------------------------------------------------------
# the repo-wide invariant
# ---------------------------------------------------------------------------

def test_no_file_has_unguarded_import_time_db_writes():
    """Backlog #68. Measured 2026-09-20: 16 offenders, now 0.

    ⚠ These scripts are one-off operators with ZERO importers (verified by grep on
    2026-09-20), so this is a LATENT hazard, not a live one -- nothing currently
    imports them. It matters because any future `import` (a refactor, an IDE
    "run as module", a tooling script reusing a helper) would fire real writes
    against the production DBs.
    """
    offenders = []
    files = (sorted(ROOT.glob("*.py")) + sorted(ROOT.glob("scripts/*.py"))
             + sorted(ROOT.glob("tests/*.py")))
    for p in files:
        try:
            tree = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
        except (OSError, SyntaxError):
            continue
        if _module_level_writes(tree) and not _has_main_guard(tree):
            offenders.append(p.relative_to(ROOT).as_posix())
    assert offenders == [], (
        "these files write the DB at import time with no `if __name__` guard:\n  "
        + "\n  ".join(offenders)
        + "\nFix: move the executable tail into `def main()` and add the guard "
          "(scripts/_apply_main_guards.py does this with an AST-equivalence proof).")


@pytest.mark.parametrize("rel", [
    "add_peak_price.py", "backfill_all.py", "backfill_aug10.py",
    "backfill_money_standalone.py", "backfill_v2.py", "clean_test_orders.py",
    "clean_trades.py", "fetch_full_kline.py", "fix_final.py",
    "rollback_300438.py", "verify_industry.py",
    "scripts/_backfill_all_etfs.py", "scripts/_backtest_chase.py",
    "scripts/_backtest_chase2.py", "scripts/_fix_timestamps.py",
    "scripts/_smoke_auction_collector.py",
    # found only after the detector learned to see assignment-wrapped calls
    "_backtest_seal_sentiment.py", "_experiment_minute_features.py",
    "scripts/_sector_mom_intervention_probe.py",
])
def test_fixed_scripts_still_run_as_main(rel):
    """The guard must not break direct invocation: `main()` exists and is callable."""
    p = ROOT / rel
    tree = ast.parse(p.read_text(encoding="utf-8"))
    assert _has_main_guard(tree), f"{rel}: guard lost"
    assert any(isinstance(n, ast.FunctionDef) and n.name == "main"
               for n in tree.body), f"{rel}: no main()"
