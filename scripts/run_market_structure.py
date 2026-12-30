# -*- coding: utf-8 -*-
"""生成每日市场结构报告（宽度/情绪/行业题材雷达）。

    python -X utf8 scripts/run_market_structure.py --date 2026-12-04

只读行情库；写 ``logs/structure/<as_of>.json|md`` 与面板 latest 视图。
非交易日/请求日数据不全 ⇒ 退到最近完整交易日并在 ``unknowns`` 里写明。
报告只做监控/研究，不构成买卖信号，不改订单。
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

from src.analysis import market_structure  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="每日市场结构报告")
    parser.add_argument("--date", default=date.today().isoformat())
    parser.add_argument("--db", default=None, help="行情库（默认配置路径）")
    parser.add_argument("--logs-root", default=None)
    parser.add_argument("--top", type=int, default=10)
    args = parser.parse_args(argv)

    report = market_structure.build_structure(
        args.date, market_db=args.db, top_n=args.top)
    paths = market_structure.write_structure(
        report, logs_root=args.logs_root, top_n=args.top)
    summary = {
        "ok": report.get("ok"),
        "status": report.get("status"),
        "as_of": report.get("as_of"),
        "top": ((report.get("themes") or {}).get("industry") or {}).get("top"),
        "unknowns": report.get("unknowns"),
        "paths": paths,
    }
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
