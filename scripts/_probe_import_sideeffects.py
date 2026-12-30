"""Probe for backlog #68: .py files that MODIFY the DB at import time (module level,
no `if __name__ == "__main__"` guard).

Judgement: a write is only "import-time" if its call expression sits at MODULE level
(not inside any FunctionDef/AsyncFunctionDef/ClassDef body). Statements inside
module-level `if`/`try`/`with`/`for` still execute at import, so we descend through
those -- but we STOP descending into def/class/lambda bodies.

Read-only. Prints one line per qualifying file.
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# SQL text that modifies data / schema
SQL_WRITE_RE = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|REPLACE|TRUNCATE)\b", re.I)
# method names that are write-shaped
WRITE_METHODS = {
    "to_sql", "executescript", "commit", "execute", "executemany",
    "vacuum", "drop", "rename",
}
# path-ish args that identify a production DB
PROD_MARKERS = ("FinAgentData", "market_data.db", "minute_bars.db",
                "agent_memory.db", "trading.db")


def module_level_writes(tree: ast.Module):
    """Yield (lineno, kind, detail) for write-shaped calls reachable at import."""
    out = []

    def walk(node):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue  # bodies do not run at import
            if isinstance(child, (ast.If, ast.Try, ast.With, ast.For, ast.While,
                                  ast.AsyncWith, ast.AsyncFor)):
                walk(child)
                # also handle Try handlers/orelse/finalbody
                continue
            if isinstance(child, ast.Expr) and isinstance(child.value, ast.Call):
                c = child.value
                fn = c.func
                name = fn.attr if isinstance(fn, ast.Attribute) else (
                    fn.id if isinstance(fn, ast.Name) else None)
                if name in WRITE_METHODS:
                    sql = ""
                    for a in list(c.args):
                        if isinstance(a, ast.Constant) and isinstance(a.value, str):
                            sql = a.value
                            break
                        # f-string: 取其中的字面量片段拼起来做动词判定
                        # (backlog #69 盲点③: 只认 Constant 会整条漏掉 f"DROP VIEW ...")
                        if isinstance(a, ast.JoinedStr):
                            sql = " ".join(v.value for v in a.values
                                           if isinstance(v, ast.Constant)
                                           and isinstance(v.value, str))
                            if SQL_WRITE_RE.search(sql):
                                break
                            sql = ""
                    kind = name
                    if name == "to_sql":
                        kind = "to_sql"
                    elif sql and SQL_WRITE_RE.search(sql):
                        kind = "sql:" + SQL_WRITE_RE.search(sql).group(1).upper()
                    elif name in ("commit", "vacuum", "drop", "rename"):
                        kind = name
                    else:
                        walk(child)   # a read-ish execute(); keep descending? no
                        continue
                    out.append((child.lineno, kind, sql[:80].replace("\n", " ")))
                walk(child)
            else:
                walk(child)

    walk(tree)
    return out


def has_main_guard(tree: ast.Module) -> bool:
    for n in tree.body:
        if isinstance(n, ast.If):
            src = ast.dump(n.test)
            if "__name__" in src and "__main__" in src:
                return True
    return False


def main() -> int:
    files = sorted(ROOT.glob("*.py")) + sorted(ROOT.glob("scripts/*.py")) \
        + sorted(ROOT.glob("tests/*.py"))
    hits = []
    for p in files:
        try:
            src = p.read_text(encoding="utf-8", errors="replace")
            tree = ast.parse(src)
        except (OSError, SyntaxError):
            continue
        writes = module_level_writes(tree)
        if not writes:
            continue
        rel = p.relative_to(ROOT).as_posix()
        prod = any(m in src for m in PROD_MARKERS)
        hits.append((rel, has_main_guard(tree), prod, writes))

    print(f"scanned {len(files)} files; {len(hits)} do module-level DB writes")
    print(f"{'guarded':<8} {'prod?':<6} file")
    print("-" * 78)
    n_unguarded = 0
    for rel, guarded, prod, writes in hits:
        flag = "guard" if guarded else "NO-GUARD"
        if not guarded:
            n_unguarded += 1
        print(f"{flag:<8} {'yes' if prod else 'no':<6} {rel}")
        for ln, kind, sql in writes:
            print(f"           L{ln}: {kind}  {sql}")
    print("-" * 78)
    print(f"TOTAL {len(hits)}; NO-GUARD = {n_unguarded}; prod-marker = "
          f"{sum(1 for h in hits if h[2])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
