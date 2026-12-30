"""AST census of every order-submission call site.

The OrderGateway contract is only as strong as its weakest bypass. This scanner
fails when a new ``place_order`` / ``place_batch_orders`` / ``place_limit_order``
call appears outside the recorded baseline.

Usage:
  python -X utf8 scripts/agent_order_bypass_census.py --write-baseline
  python -X utf8 scripts/agent_order_bypass_census.py --check
"""
from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path

TARGETS = {"place_order", "place_batch_orders", "place_limit_order"}
SKIP_DIRS = {"__pycache__", ".git", ".venv", "venv", "build", "dist"}


def _iter_py(root: Path):
    for path in sorted(root.rglob("*.py")):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        yield path


def scan(root: Path) -> list[dict]:
    out: list[dict] = []
    for path in _iter_py(root):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        # Normalize to a repo-relative id so the baseline is stable whether the
        # caller passes "src" or an absolute path.
        try:
            rel = path.resolve().relative_to(Path.cwd().resolve()).as_posix()
        except ValueError:
            rel = path.as_posix()
        # Count occurrences per (function, call) so the id survives line shifts.
        # Adding a new call increments the counter and therefore changes the id.
        seen: dict[tuple[str, str], int] = {}
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            if not isinstance(func, ast.Attribute) or func.attr not in TARGETS:
                continue
            func_name = "<module>"
            for parent in ast.walk(tree):
                if isinstance(parent, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if parent.lineno <= node.lineno <= (parent.end_lineno or parent.lineno):
                        func_name = parent.name
                        break
            key = (func_name, func.attr)
            seen[key] = seen.get(key, 0) + 1
            gateway_files = (
                "src/agent/order_gateway.py",
                "src/agent/agent_paper_broker.py",
            )
            out.append({
                "id": f"{rel}:{func_name}:{func.attr}:{seen[key]}",
                "file": rel, "line": node.lineno,
                "function": func_name, "call": func.attr,
                "role": "gateway" if rel.endswith(gateway_files) else "legacy",
            })
    return out


def load_baseline(path: Path) -> set[str]:
    if not path.exists():
        return set()
    data = json.loads(path.read_text(encoding="utf-8"))
    return {item["id"] for item in data.get("sites", [])}


def write_baseline(sites: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"sites": sites}, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="src")
    ap.add_argument("--baseline", default="docs/agent-order-bypass-baseline.json")
    ap.add_argument("--write-baseline", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.root)
    baseline_path = Path(args.baseline)
    sites = scan(root)
    if args.write_baseline:
        write_baseline(sites, baseline_path)
        print(f"wrote {len(sites)} sites to {baseline_path}")
        return 0
    baseline = load_baseline(baseline_path)
    new = [s for s in sites if s["id"] not in baseline]
    for s in new:
        print(f"NEW ORDER SITE: {s['id']} in {s['function']}()")
    print(f"sites={len(sites)} baseline={len(baseline)} new={len(new)}")
    return 1 if new else 0


if __name__ == "__main__":
    sys.exit(main())
