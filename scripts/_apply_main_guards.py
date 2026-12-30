"""Backlog #68: give import-time-DB-writing scripts an `if __name__ == "__main__"` guard.

Transformation (per file):
  keep the module docstring + leading imports at module level;
  move EVERYTHING after the first non-import statement into `def main():`;
  append `if __name__ == "__main__": main()`.

Two safety mechanisms, because this rewrites 16 production-ish scripts at once:

  1. NO REINDENT OF MULTI-LINE STRINGS. Indenting a line inside a triple-quoted
     literal would silently change the string's value. Lines strictly inside a
     multi-line STRING token (by `tokenize`, not regex) are left at column 0.
     Python does not care, and the literal stays byte-identical.

  2. AST EQUIVALENCE PROOF. After rewriting we re-parse and assert that
     `ast.dump(main_body)` is byte-identical to `ast.dump(original_tail)`.
     Any semantic drift -- including a changed string literal -- makes the dump
     differ and the file is REJECTED, not written.

usage:  python scripts/_apply_main_guards.py [--write] [file ...]
        (default = dry run, prints what it would do and the proof result)
"""
from __future__ import annotations

import ast
import io
import sys
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DEFAULT_TARGETS = [
    "add_peak_price.py", "backfill_all.py", "backfill_aug10.py",
    "backfill_money_standalone.py", "backfill_v2.py", "clean_test_orders.py",
    "clean_trades.py", "fetch_full_kline.py", "fix_final.py",
    "rollback_300438.py", "verify_industry.py",
    "scripts/_backfill_all_etfs.py", "scripts/_backtest_chase.py",
    "scripts/_backtest_chase2.py", "scripts/_fix_timestamps.py",
    "scripts/_smoke_auction_collector.py",
    # ⚠ 三个是**加进来才发现**的: 原检测器只看裸 `ast.Expr` 调用, 漏掉
    #   `cur = conn.execute("DELETE ...")` 这种**赋值包裹**的写法
    #   (总账 #68 记「15 个」, 就是按漏算的口径; 修正后真实数是 19)。
    "_backtest_seal_sentiment.py", "_experiment_minute_features.py",
    "scripts/_sector_mom_intervention_probe.py",
]

GUARD = '\n\nif __name__ == "__main__":\n    main()\n'


def _protected_lines(src: str) -> set[int]:
    """1-based line numbers INSIDE a multi-line string literal (indent must not touch)."""
    protect: set[int] = set()
    try:
        for tok in tokenize.generate_tokens(io.StringIO(src).readline):
            if tok.type == tokenize.STRING and tok.end[0] > tok.start[0]:
                protect.update(range(tok.start[0] + 1, tok.end[0] + 1))
    except (tokenize.TokenError, IndentationError):
        pass
    return protect


def _split_index(tree: ast.Module) -> int:
    """Index of the first module-level statement that is NOT docstring/import."""
    for i, node in enumerate(tree.body):
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) \
                and isinstance(node.value.value, str) and i == 0:
            continue                       # module docstring
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            continue                       # imports (incl. __future__)
        return i
    return len(tree.body)                  # nothing executable


def _assemble(src: str) -> tuple[str | None, str]:
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return None, f"SKIP: original does not parse ({e})"
    idx = _split_index(tree)
    if idx >= len(tree.body):
        return None, "SKIP: no module-level executable statements"

    # ⚠ 切点必须按**行**算, 不能按「tail 首个节点的 lineno」算:
    #   `import sys; sys.path.insert(0, '.')` 在 AST 上是**两条**语句却同占一行
    #   (backfill_all.py:2 实踩)。按节点行号切 ⇒ 该行前半(`import sys`)被留在
    #   模块级、后半被搬进 main, 而 AST 比对基准只有后半 ⇒ 两者对不上。
    #   改为「最后一条保留语句的**结束行** + 1」, 再取 lineno >= 该行的全部节点
    #   作为挪动集合。同行的两条语句要么一起留、要么一起走。
    kept = tree.body[:idx]
    first_line = (max((n.end_lineno or n.lineno) for n in kept) + 1) if kept else 1
    moved = [n for n in tree.body if n.lineno >= first_line]
    if not moved:
        return None, "SKIP: nothing to move below the import block"

    lines = src.splitlines(keepends=True)
    protect = _protected_lines(src)
    head = "".join(lines[:first_line - 1]).rstrip("\n")
    body_lines = []
    for n, line in enumerate(lines[first_line - 1:], start=first_line):
        if n in protect or not line.strip():
            body_lines.append(line)
        else:
            body_lines.append("    " + line)
    body = "".join(body_lines).rstrip("\n")
    # A bare indented block inside `def main():` needs the def header BEFORE it.
    new_src = (head + "\n\n\ndef main():\n" + body + "\n" + GUARD)

    # ---- PROOF: the moved body must be AST-identical to the original tail -----
    try:
        new_tree = ast.parse(new_src)
    except SyntaxError as e:
        return None, f"REJECT: rewritten source does not parse ({e})"
    mains = [n for n in new_tree.body
             if isinstance(n, ast.FunctionDef) and n.name == "main"]
    if len(mains) != 1:
        return None, "REJECT: expected exactly one main()"
    guarded = [n for n in new_tree.body
               if isinstance(n, ast.If) and "__main__" in ast.dump(n.test)]
    if len(guarded) != 1:
        return None, "REJECT: __main__ guard missing after rewrite"

    def _dump(nodes):
        return ast.dump(ast.Module(body=list(nodes), type_ignores=[]))

    if _dump(mains[0].body) != _dump(moved):
        return None, "REJECT: AST drift -- moved body differs from original tail"
    return new_src, f"OK: {len(moved)} statements moved, AST identical"


def main() -> int:
    write = "--write" in sys.argv
    files = [a for a in sys.argv[1:] if not a.startswith("--")] or DEFAULT_TARGETS
    ok = skipped = rejected = 0
    for rel in files:
        p = ROOT / rel
        if not p.exists():
            print(f"[MISSING] {rel}")
            continue
        src = p.read_text(encoding="utf-8")
        new_src, status = _assemble(src)
        if new_src is None:
            if status.startswith("REJECT"):
                rejected += 1
                print(f"[{status}]  {rel}")
            else:
                skipped += 1
                print(f"[{status}]  {rel}")
            continue
        ok += 1
        print(f"[{status}]  {rel}")
        if write:
            p.write_text(new_src, encoding="utf-8")
    print(f"\ntotal={len(files)} ok={ok} skipped={skipped} rejected={rejected} "
          f"mode={'WRITE' if write else 'dry-run'}")
    return 1 if rejected else 0


if __name__ == "__main__":
    sys.exit(main())
