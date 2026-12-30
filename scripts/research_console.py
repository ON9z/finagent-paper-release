# -*- coding: utf-8 -*-
"""Stdlib-only, read-only research console.

    py -3.11 -m scripts.research_console
    py -3.11 -m scripts.research_console --json

Reads panel catalogs only. Does not connect to the market DB, compute factors,
start a notebook kernel, or write anything.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def _read(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def collect(panel: Path) -> dict:
    out = {}
    for key, filename in {
        "beta": "beta.json",
        "factors": "factor_catalog.json",
        "strategies": "strategy_catalog.json",
        "experiments": "experiment_catalog.json",
        "paper": "paper_catalog.json",
    }.items():
        out[key] = _read(panel / filename)
    return out


def render(data: dict) -> str:
    lines = ["FinAgent research console (read-only, paper only).",
             "Not investment advice. Every number needs its as_of."]
    factors = data.get("factors") or {}
    lines.append(f"factors: status={factors.get('status')} "
                 f"count={factors.get('count')} live={factors.get('live_count')}")
    strategies = data.get("strategies") or {}
    lines.append(f"strategies: status={strategies.get('status')} "
                 f"count={strategies.get('count')}")
    for group in strategies.get("strategies") or []:
        for version in group.get("versions") or []:
            lines.append(
                f"  {version.get('name')} v{version.get('version')} "
                f"{version.get('state')} {version.get('verdict')} "
                f"paper_ready={version.get('paper_ready')}")
    paper = data.get("paper") or {}
    lines.append(f"paper: status={paper.get('status')} "
                 f"paper_status={paper.get('paper_status')} "
                 f"count={paper.get('count')}")
    for name, account in sorted((paper.get("accounts") or {}).items()):
        lines.append(f"  {name}: as_of={account.get('as_of')} "
                     f"nav={account.get('nav')} cash={account.get('cash')}")
    experiments = data.get("experiments") or {}
    lines.append(f"experiments: status={experiments.get('status')} "
                 f"count={experiments.get('count')}")
    for row in (experiments.get("experiments") or [])[:5]:
        lines.append(f"  {row.get('experiment_id')} {row.get('verdict')} "
                     f"{row.get('mechanism_family')} {row.get('created_at')}")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="read-only research console")
    ap.add_argument("--panel", default=str(
        Path(__file__).resolve().parents[1] / "logs" / "research" / "panel"))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    data = collect(Path(args.panel))
    if args.json:
        print(json.dumps(data, ensure_ascii=False, sort_keys=True, default=str))
    else:
        print(render(data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
