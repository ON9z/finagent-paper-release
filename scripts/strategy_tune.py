# -*- coding: utf-8 -*-
"""策略调参作业：预算化网格，每个 trial 入实验台账，**从不自动应用**。

    python -X utf8 scripts/strategy_tune.py --name demo --version 1 \
        --protocol <12hex> --grid '{"portfolio.top_k":[5,10],"risk.stop_loss_pct":[null,0.05]}' \
        --max-trials 8

- 只允许白名单路径：``portfolio.*``、``risk.*``、``score.terms.<i>.params.<key>``；
- 网格变体数 > ``--max-trials`` ⇒ rc 2（⛔ 不静默截断）；
- 每个变体先 ``validate_spec``；每个 trial 用 ``family_trial_count + 1`` 作为
  DSR 的 ``n_trials`` 并写 ``research_experiments``（INVALID 不烧 trial）；
- 输出排序是**描述性**的：不改策略库、不改篮子、不改默认版本。
"""
from __future__ import annotations

import argparse
import copy
import itertools
import json
import re
import sqlite3
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.research import holdout, ledger, panel, protocol  # noqa: E402
from src.research import strategy_library as lib  # noqa: E402
from src.research import walk_forward  # noqa: E402
from src.research.spec import canonical_hash, validate_spec  # noqa: E402
from scripts.run_strategy_backtest import required_columns  # noqa: E402

MAX_TRIALS_CAP = 64
PORTFOLIO_KEYS = ("top_k", "rebalance_days", "max_weight", "industry_cap",
                  "weighting")
RISK_KEYS = ("stop_loss_pct", "trailing_pct", "time_stop_days", "cash_floor")


class GridError(ValueError):
    """网格非法（未知路径 / 非列表 / 超预算）。"""


def allowed_path(path: str) -> bool:
    if path in {f"portfolio.{k}" for k in PORTFOLIO_KEYS}:
        return True
    if path in {f"risk.{k}" for k in RISK_KEYS}:
        return True
    parts = path.split(".")
    if (len(parts) == 4 and parts[0] == "score" and parts[1] == "terms"
            and parts[2].isdigit() and parts[3] in
            ("factor", "weight", "transform")):
        return True
    return (len(parts) == 5 and parts[0] == "score" and parts[1] == "terms"
            and parts[2].isdigit() and parts[3] == "params" and parts[4])


def _set_path(spec: dict, path: str, value) -> None:
    parts = path.split(".")
    node = spec
    for part in parts[:-1]:
        node = node[int(part)] if isinstance(node, list) else node[part]
    last = parts[-1]
    if isinstance(node, list):
        node[int(last)] = value
    else:
        node[last] = value


def expand_grid(grid: dict) -> list[dict]:
    """``{path: [values]}`` → 变体列表；未知路径/空列表 ⇒ :class:`GridError`。"""
    if not isinstance(grid, dict) or not grid:
        raise GridError("grid 须为非空 JSON object")
    keys = []
    for path, values in grid.items():
        if not allowed_path(path):
            raise GridError(f"grid 路径不在白名单: {path!r}")
        if not isinstance(values, list) or not values:
            raise GridError(f"grid[{path!r}] 须为非空 list")
        keys.append((path, values))
    out = []
    for combo in itertools.product(*(v for _, v in keys)):
        out.append({k: v for (k, _), v in zip(keys, combo)})
    return out


def build_variants(spec: dict, variants: list[dict]) -> list[tuple[dict, dict]]:
    """每个变体 deepcopy → 设值 → validate_spec；非法 ⇒ :class:`GridError`。"""
    out = []
    for params in variants:
        if not isinstance(params, dict) or not params:
            raise GridError(f"变体须为非空 dict，得到 {params!r}")
        candidate = copy.deepcopy(spec)
        for path, value in params.items():
            if not allowed_path(path):
                raise GridError(f"变体路径不在白名单: {path!r}")
            match = re.match(r"^score\.terms\.(\d+)\.", path)
            if match and int(match.group(1)) >= len(candidate["score"]["terms"]):
                raise GridError(f"{path} 的 term 下标越界")
            try:
                _set_path(candidate, path, value)
            except (IndexError, KeyError, TypeError) as exc:
                raise GridError(f"路径 {path!r} 无法写入: {exc}") from exc
        try:
            normalized = validate_spec(candidate)
        except Exception as exc:  # noqa: BLE001 - SpecInvalid 等
            raise GridError(
                f"变体 {params} 的 spec 非法: {type(exc).__name__}: {exc}") from exc
        out.append((params, normalized))
    hashes = [canonical_hash(v) for _, v in out]
    if len(set(hashes)) != len(hashes):
        raise GridError("网格内存在规范化后相同的 spec（重复条件不会烧 trial/落行）")
    return out


def _research_db(root: str | None) -> Path:
    base = Path(root) if root is not None else protocol.research_dir()
    return base / "ledger.db"


def _rank_key(trial: dict) -> tuple:
    m = trial.get("metrics") or {}
    sharpe = m.get("ls_sharpe_net")
    dd = m.get("max_drawdown_net")
    turnover = m.get("turnover_daily")
    return (-(sharpe if isinstance(sharpe, (int, float)) else -1e9),
            (dd if isinstance(dd, (int, float)) else 0.0),
            (turnover if isinstance(turnover, (int, float)) else 0.0),
            trial["spec_hash"])


def run(*, name: str, version: int, protocol_id: str,
        grid: dict | None = None, variants: list[dict] | None = None,
        max_trials: int, root: str | None = None, db: str | None = None,
        market_db: str | None = None, dry_run: bool = False,
        stop_on_pass: bool = False) -> dict:
    if not 1 <= int(max_trials) <= MAX_TRIALS_CAP:
        raise GridError(f"max_trials 须在 1..{MAX_TRIALS_CAP}")
    if (grid is None) == (variants is None):
        raise GridError("--grid 与 --variants 必须二选一")
    entry = lib.get(name, int(version), root=root)
    spec = lib.load_spec(name, int(version), root=root)
    variants = expand_grid(grid) if grid is not None else variants
    if len(variants) > int(max_trials):
        raise GridError(
            f"网格有 {len(variants)} 个变体，超过 --max-trials={max_trials}"
            "（⛔ 不静默截断；调大预算或缩小网格）")
    built = build_variants(spec, variants)
    if dry_run:
        return {"ok": True, "dry_run": True, "n_trials": len(built),
                "variants": [v for _, v in built]}

    proto = protocol.load(protocol_id)
    family = str(proto.get("family") or protocol_id)
    db_path = Path(db) if db else _research_db(root)
    if market_db and db_path.resolve() == Path(market_db).resolve():
        raise GridError("--db 指向市场库：台账禁止写入市场库")
    conn = sqlite3.connect(db_path)
    trials: list[dict] = []
    stopped_on = None
    try:
        ledger.init_schema(conn)
        prior = ledger.family_trial_count(conn, family)
        budget = proto.get("iteration_budget")
        if budget is not None:
            budget = int(budget)
            if prior >= budget:
                raise GridError(f"family {family} trial 预算已用尽：{prior}/{budget}")
            if prior + len(built) > budget:
                raise GridError(
                    f"本轮 {len(built)} 个变体会超过 family 预算："
                    f"{prior}+{len(built)}>{budget}")
        for params, variant in built:
            prior = ledger.family_trial_count(conn, family)
            n_trials = prior + 1
            df = panel.load_panel(
                variant["start"], variant["end"],
                columns=required_columns(variant, proto),
                universe=variant["universe"], db_path=market_db,
                assert_end=lambda d: holdout.require_allowed(
                    conn, d, protocol_id=protocol_id))
            result = walk_forward.evaluate(
                df, variant, proto, family_trial_count=n_trials)
            if result["verdict"] == "INVALID":
                result["metrics"]["n_trials"] = prior
            row = {
                "protocol_id": protocol_id,
                "spec_hash": canonical_hash(variant),
                "git_sha": entry["git_sha"],
                "data_start": variant["start"],
                "data_end": variant["end"],
                "mechanism_family": family,
                "metrics_json": result["metrics"],
                "gate_margins_json": result["gate_margins"],
                "verdict": result["verdict"],
                "duration_s": 0.0,
            }
            experiment_id = ledger.record(
                conn, row, jsonl_path=db_path.parent / "experiments.jsonl")
            trials.append({
                "params": params,
                "spec_hash": row["spec_hash"],
                "verdict": result["verdict"],
                "experiment_id": experiment_id,
                "metrics": result["metrics"],
            })
            if stop_on_pass and result["verdict"] in ("PASS", "WEAK_PASS"):
                stopped_on = {
                    "params": params, "verdict": result["verdict"],
                    "experiment_id": experiment_id,
                    "spec_hash": row["spec_hash"],
                }
                break
    finally:
        conn.close()

    ranking = sorted(trials, key=_rank_key)
    return {
        "ok": True,
        "name": name,
        "version": int(version),
        "protocol_id": protocol_id,
        "family": family,
        "n_trials": len(trials),
        "n_remaining": max(0, len(built) - len(trials)),
        "stopped_on": stopped_on,
        "trials": trials,
        "ranking": [{"rank": i + 1, "params": t["params"],
                     "verdict": t["verdict"],
                     "ls_sharpe_net": (t["metrics"] or {}).get("ls_sharpe_net"),
                     "max_drawdown_net": (t["metrics"] or {}).get("max_drawdown_net"),
                     "spec_hash": t["spec_hash"]}
                    for i, t in enumerate(ranking)],
        "applied": False,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="策略调参（预算化；从不自动应用）")
    parser.add_argument("--name", required=True)
    parser.add_argument("--version", type=int, required=True)
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--grid", default=None, help="JSON object / @file")
    parser.add_argument("--variants", default=None,
                        help="完整变体列表 JSON / @file（与 --grid 二选一）")
    parser.add_argument("--stop-on-pass", action="store_true")
    parser.add_argument("--max-trials", type=int, default=16)
    parser.add_argument("--root", default=None)
    parser.add_argument("--db", default=None)
    parser.add_argument("--market-db", default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)

    if (args.grid is None) == (args.variants is None):
        print("ERROR: --grid 与 --variants 必须二选一", file=sys.stderr)
        return 2
    raw = args.grid if args.grid is not None else args.variants
    if raw.startswith("@"):
        raw = Path(raw[1:]).read_text(encoding="utf-8")
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(f"ERROR: 网格不是合法 JSON: {exc}", file=sys.stderr)
        return 2
    if args.variants is not None and not isinstance(payload, list):
        print("ERROR: --variants 须为 JSON list", file=sys.stderr)
        return 2
    try:
        out = run(name=args.name, version=args.version,
                  protocol_id=args.protocol,
                  grid=payload if args.grid is not None else None,
                  variants=payload if args.variants is not None else None,
                  max_trials=args.max_trials, root=args.root, db=args.db,
                  market_db=args.market_db, dry_run=args.dry_run,
                  stop_on_pass=args.stop_on_pass)
    except (GridError, lib.LibraryError, lib.LibraryTampered) as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    text = json.dumps(out, ensure_ascii=False, sort_keys=True, default=str)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8", newline="\n")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
