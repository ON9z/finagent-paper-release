# -*- coding: utf-8 -*-
"""策略库 CLI：命名版本 / 状态 / 差异 / 回滚。

    python -X utf8 scripts/strategy_library.py list
    python -X utf8 scripts/strategy_library.py show --name <name>
    python -X utf8 scripts/strategy_library.py status --name <name> [--version N]
    python -X utf8 scripts/strategy_library.py diff --name <name> --from 1 --to 2
    python -X utf8 scripts/strategy_library.py rollback --name <name> --to 1 \
        --author human --note "v2 回撤"

状态**不落盘**：``status`` 每次从实验台账派生（PASS/WEAK_PASS ⇒ validated）。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.research import strategy_library as lib  # noqa: E402


def _emit(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False, sort_keys=True, default=str))


def _common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--root", default=None,
                        help="research 根目录（默认 FINAGENT_RESEARCH_DIR 或 logs/research）")
    parser.add_argument("--db", default=None, help="台账 SQLite（默认 <root>/ledger.db）")


def _cmd_list(args) -> int:
    entries = lib._read(args.root)
    names: dict[str, dict] = {}
    for entry in entries:
        item = names.setdefault(entry["name"], {"name": entry["name"],
                                                "versions": 0, "latest": None})
        item["versions"] += 1
        item["latest"] = entry["version"]
    out = []
    for name in sorted(names):
        item = names[name]
        try:
            item["state"] = lib.status(name, root=args.root,
                                       db_path=args.db)["state"]
        except lib.LibraryError as exc:
            item["state"] = f"error:{exc}"
        out.append(item)
    _emit({"ok": True, "strategies": out})
    return 0


def _cmd_show(args) -> int:
    entry = (lib.get(args.name, args.version, root=args.root)
             if args.version is not None else lib.latest(args.name, root=args.root))
    if entry is None:
        raise lib.LibraryError(f"策略 {args.name!r} 还没有任何版本")
    st = lib.status(args.name, entry["version"], root=args.root, db_path=args.db)
    _emit({"ok": True, "entry": entry, "status": st})
    return 0


def _cmd_status(args) -> int:
    _emit({"ok": True, "status": lib.status(
        args.name, args.version, root=args.root, db_path=args.db)})
    return 0


def _cmd_diff(args) -> int:
    _emit({"ok": True, "diff": lib.diff(args.name, args.from_version,
                                        args.to_version, root=args.root)})
    return 0


def _cmd_rollback(args) -> int:
    entry = lib.rollback(args.name, args.to_version, author=args.author,
                         note=args.note or "", root=args.root)
    _emit({"ok": True, "entry": entry})
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="策略库（命名版本/状态/差异/回滚）")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("list")
    _common(p)
    p.set_defaults(func=_cmd_list)

    p = sub.add_parser("show")
    _common(p)
    p.add_argument("--name", required=True)
    p.add_argument("--version", type=int, default=None)
    p.set_defaults(func=_cmd_show)

    p = sub.add_parser("status")
    _common(p)
    p.add_argument("--name", required=True)
    p.add_argument("--version", type=int, default=None)
    p.set_defaults(func=_cmd_status)

    p = sub.add_parser("diff")
    _common(p)
    p.add_argument("--name", required=True)
    p.add_argument("--from", dest="from_version", type=int, required=True)
    p.add_argument("--to", dest="to_version", type=int, required=True)
    p.set_defaults(func=_cmd_diff)

    p = sub.add_parser("rollback")
    _common(p)
    p.add_argument("--name", required=True)
    p.add_argument("--to", dest="to_version", type=int, required=True)
    p.add_argument("--author", required=True, choices=list(lib.AUTHORS))
    p.add_argument("--note", default="")
    p.set_defaults(func=_cmd_rollback)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (lib.LibraryError, lib.LibraryTampered) as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
