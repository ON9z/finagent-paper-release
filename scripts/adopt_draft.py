# -*- coding: utf-8 -*-
"""Adopt a public draft spec into the local pre-registered research chain.

    py -3.11 -m scripts.adopt_draft --spec draft.json --name my_strategy \
        --hypothesis "小市值+低波动" [--author me] [--confirm] [--no-run]

Without ``--confirm`` nothing is written: it only prints the plan. With
``--confirm`` it registers a protocol (hash-bound to the spec), appends the
strategy version, and optionally runs the pre-registered backtest.

This is a **local research** action. It does not touch the public beta, and a
generated draft is still an unproven hypothesis.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.research import protocol, strategy_library  # noqa: E402
from src.research.spec import canonical_hash, validate_spec  # noqa: E402

DRAFT_FOLDS = {"train_days": 750, "test_days": 250,
               "step_days": 250, "min_test_folds": 3}
ITERATION_BUDGET = 5
STOP_WHEN = ("族内试验预算用尽，或同一机制族最近连续 3 个计数 verdict 都不含 "
             "WEAK_PASS/PASS，即停止该族")


def _draft(protocol_draft: dict) -> dict:
    return protocol_draft


def plan(spec: dict, name: str, hypothesis: str,
         author: str = "local") -> dict:
    norm = validate_spec(spec)
    digest = canonical_hash(norm)
    draft = {
        "family": name,
        "hypothesis": hypothesis.strip(),
        "mechanism": "declarative factor terms from a public draft",
        "mechanism_signature": {"metric": "rank_ic_next_day", "op": ">",
                                "value": 0.0},
        "universe": norm["universe"],
        "benchmark": norm["benchmark"],
        "label_horizon": 5,
        "folds": dict(DRAFT_FOLDS),
        "iteration_budget": ITERATION_BUDGET,
        "stop_when": STOP_WHEN,
        "cost_model": {"commission": 0.00025, "stamp_sell": 0.0005,
                       "slippage": 0.002,
                       "source": "default_cost_model"},
        "implemented_by": {"kind": "spec", "hash": digest},
    }
    return {"name": name, "author": author, "spec": norm,
            "spec_hash": digest, "protocol_draft": draft,
            "command": (f"py -3.11 -m scripts.adopt_draft --spec <draft.json> "
                        f"--name {name} --hypothesis <text> --confirm")}


def _existing_same_hash(name: str, digest: str) -> bool:
    try:
        entries = strategy_library.versions(name)
    except strategy_library.LibraryError:
        return False
    return any(e.get("spec_hash") == digest for e in entries)


def adopt(plan_payload: dict, *, confirm: bool = False,
          run_backtest: bool = True, db_path: str | None = None) -> dict:
    if not confirm:
        return {"ok": True, "dry_run": True,
                "name": plan_payload["name"],
                "spec_hash": plan_payload["spec_hash"],
                "protocol_draft": plan_payload["protocol_draft"],
                "note": "未写盘；加 --confirm 才会注册协议与策略"}
    norm = plan_payload["spec"]
    digest = plan_payload["spec_hash"]
    name = plan_payload["name"]
    if _existing_same_hash(name, digest):
        return {"ok": False, "reason": "same_spec_already_registered"}
    proto = protocol.register(plan_payload["protocol_draft"], db_path=db_path)
    entry = strategy_library.create(
        name, norm, protocol_id=proto["protocol_id"],
        data_start=norm["start"], data_end=norm["end"],
        git_sha="local-adopt", author=plan_payload["author"],
        note="adopted from public draft")
    result = {"ok": True, "dry_run": False,
              "protocol_id": proto["protocol_id"],
              "name": name, "version": entry["version"],
              "spec_hash": digest}
    if not run_backtest:
        return result
    with tempfile.NamedTemporaryFile(
            "w", suffix=".json", delete=False, encoding="utf-8") as fh:
        json.dump(norm, fh, ensure_ascii=False)
        spec_path = fh.name
    try:
        proc = subprocess.run(
            [sys.executable, "-X", "utf8", "-m",
             "scripts.run_strategy_backtest",
             "--protocol", proto["protocol_id"], "--spec", spec_path],
            cwd=str(_ROOT), capture_output=True, text=True, timeout=1800)
        result["backtest_rc"] = proc.returncode
        result["backtest_tail"] = (proc.stdout or proc.stderr or "")[-800:]
    finally:
        Path(spec_path).unlink(missing_ok=True)
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="adopt a public draft spec")
    ap.add_argument("--spec", required=True, help="draft spec JSON file")
    ap.add_argument("--name", required=True)
    ap.add_argument("--hypothesis", required=True)
    ap.add_argument("--author", default="local")
    ap.add_argument("--confirm", action="store_true")
    ap.add_argument("--no-run", action="store_true")
    ap.add_argument("--db", default=None)
    args = ap.parse_args(argv)
    try:
        raw = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        payload = plan(raw, args.name, args.hypothesis, args.author)
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": type(exc).__name__,
                          "detail": str(exc)[:200]}, ensure_ascii=False))
        return 2
    result = adopt(payload, confirm=args.confirm,
                   run_backtest=not args.no_run, db_path=args.db)
    print(json.dumps(result, ensure_ascii=False, indent=1))
    if not result.get("ok"):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
