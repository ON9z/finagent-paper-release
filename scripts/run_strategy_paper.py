# -*- coding: utf-8 -*-
"""策略仿真盘 CLI：绑定一个已保存的策略版本，默认 dry-run。

    python -X utf8 -m scripts.run_strategy_paper --name mom --version 1 --dry-run
    python -X utf8 -m scripts.run_strategy_paper --name mom --version 1 --signal-only
    python -X utf8 -m scripts.run_strategy_paper --name mom --version 1 --paper

- 每个版本独立账户 ``strategy_paper_<slug>_v<version>``；
- 默认 dry-run；``--signal-only`` 写信号/run log 但不下单；``--paper`` 纸面提交；
- ``--paper`` 只允许 ``validated`` 版本 + 协议 hash 一致；``--live`` rc2。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.research import strategy_paper as sp  # noqa: E402

DEFAULT_MARKET = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DEFAULT_CONTROL = r"<EXCLUDED_DATA_ROOT>\database\agent_events.db"
DEFAULT_MINUTE = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="strategy paper simulation")
    parser.add_argument("--name", required=True)
    parser.add_argument("--version", type=int, required=True)
    parser.add_argument("--signal-date", default=None)
    parser.add_argument("--execution-date", default=None,
                        help="live session date for paper fills; default=signal")
    parser.add_argument("--as-of", default=date.today().isoformat())
    parser.add_argument("--paper", action="store_true")
    parser.add_argument("--signal-only", action="store_true")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--initial-capital", type=float, default=200_000.0)
    parser.add_argument("--rebind", action="store_true")
    parser.add_argument("--retry-unfilled", action="store_true")
    parser.add_argument("--accept-fill-deviation", action="store_true")
    parser.add_argument("--market-db", default=DEFAULT_MARKET)
    parser.add_argument("--control-db", default=DEFAULT_CONTROL)
    parser.add_argument("--minute-db", default=DEFAULT_MINUTE)
    parser.add_argument("--state-root", default=None)
    parser.add_argument("--root", default=None)
    args = parser.parse_args(argv)
    if args.live:
        print("ERROR: --live 拒绝：本路径只做纸面/仅信号", file=sys.stderr)
        return 2
    if args.paper and args.signal_only:
        print("ERROR: --paper 与 --signal-only 互斥", file=sys.stderr)
        return 2
    if args.rebind:
        account = sp.account_for(args.name, args.version)
        state = sp.load_state(account, args.state_root)
        state["anchor_signal_date"] = None
        state["rebind_at"] = date.today().isoformat()
        sp.save_state(state, account, args.state_root)
    out = sp.run(
        args.name, args.version, signal_date=args.signal_date, as_of=args.as_of,
        paper=args.paper, initial_capital=args.initial_capital,
        market_db=args.market_db, control_db=args.control_db,
        minute_db=args.minute_db, root=args.root,
        state_root=args.state_root,
        accepted_fill_deviation=args.accept_fill_deviation,
        retry_unfilled=args.retry_unfilled,
        execution_date=args.execution_date,
        dry_run=not args.paper and not args.signal_only)
    print(json.dumps(out, ensure_ascii=False, sort_keys=True, default=str))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
