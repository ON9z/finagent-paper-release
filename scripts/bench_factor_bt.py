# -*- coding: utf-8 -*-
"""R0b 验收工具：动量 20 日因子的列裁剪 bench（峰值 RSS + 判决不变性）。

用法::

    # 两个变体各起一个独立进程（内存互不污染），比对 verdict/test 字段
    python -X utf8 scripts/bench_factor_bt.py --compare

    # 单跑一个变体（供 mem_guard 包一层验证闸会红）
    python -X utf8 scripts/bench_factor_bt.py --variant pruned
    python -X utf8 -m src.utils.mem_guard --max-rss-mb 500 -- \
        <py> -X utf8 scripts/bench_factor_bt.py --variant pruned

⚠ 题面里的因子名 ``mom_20`` 在 factor_library 里**不存在**；等价物是
  ``ret`` + ``params={"days": 20}``（N 日动量）。bench 的标签保留 ``mom_20`` 以便对账。
⚠ ``End`` = DB 的自然末端（实测 = 2026-12-04），窗口起点用
  ``backtest(..., available_since="2018-01-01")`` 下推。
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

FACTOR = "ret"
PARAMS = {"days": 20}
LABEL = "mom_20 (ret days=20)"
SINCE = "2018-01-01"
HORIZON = 5


def _run_variant(variant: str) -> dict:
    import psutil  # noqa: PLC0415

    from src.agent.factor_backtester import FactorBacktester
    from src.research.inputs import required_columns_for_factor

    needed = required_columns_for_factor(FACTOR)
    columns = None if variant == "full" else needed
    holder = {"peak": psutil.Process().memory_info().rss}
    stop = threading.Event()

    def _sample() -> None:
        p = psutil.Process()
        while not stop.is_set():
            try:
                holder["peak"] = max(holder["peak"], p.memory_info().rss)
            except Exception:
                pass
            stop.wait(0.2)

    th = threading.Thread(target=_sample, daemon=True)
    th.start()
    t0 = time.time()
    try:
        bt = FactorBacktester(columns=columns)
        res = bt.backtest(FACTOR, PARAMS, direction="high", selection=0.10,
                          horizon=HORIZON, available_since=SINCE)
    finally:
        stop.set()
        th.join(timeout=5)
    peak_mb = holder["peak"] / (1024 * 1024)

    verdict = (res or {}).get("verdict") or {}
    test = (res or {}).get("test") or {}
    out = {
        "variant": variant,
        "label": LABEL,
        "columns": None if columns is None else sorted(columns),
        "peak_rss_mb": round(peak_mb, 1),
        "elapsed_s": round(time.time() - t0, 1),
        "error": (res or {}).get("error"),
        "verdict": verdict,
        "excess_t": test.get("excess_t"),
        "ic_mean": test.get("ic_mean"),
        "n_dates": test.get("n_dates"),
        "excess_per_horizon": test.get("excess_per_horizon"),
    }
    print(f"BENCH variant={variant} columns={out['columns']} peak_rss_mb={out['peak_rss_mb']} "
          f"elapsed_s={out['elapsed_s']} verdict={verdict.get('verdict')} "
          f"excess_t={out['excess_t']} ic_mean={out['ic_mean']} n_dates={out['n_dates']}",
          flush=True)
    print("BENCH_JSON " + json.dumps(out, ensure_ascii=False), flush=True)
    return out


def _spawn(variant: str) -> dict:
    proc = subprocess.run(
        [sys.executable, "-X", "utf8", os.path.abspath(__file__), "--variant", variant],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    sys.stdout.write(proc.stdout)
    sys.stderr.write(proc.stderr)
    if proc.returncode != 0:
        raise SystemExit(proc.returncode)
    for line in reversed(proc.stdout.splitlines()):
        if line.startswith("BENCH_JSON "):
            return json.loads(line[len("BENCH_JSON "):])
    raise SystemExit(f"bench: 子进程 {variant} 没打印 BENCH_JSON")


def _compare() -> int:
    full = _spawn("full")
    pruned = _spawn("pruned")
    fields = [("verdict", full["verdict"], pruned["verdict"]),
              ("test.excess_t", full["excess_t"], pruned["excess_t"]),
              ("test.ic_mean", full["ic_mean"], pruned["ic_mean"]),
              ("test.n_dates", full["n_dates"], pruned["n_dates"])]
    print("\n=== invariance: columns=None vs required_columns_for_factor('ret') ===")
    ok = True
    for name, a, b in fields:
        same = a == b
        ok = ok and same
        print(f"  {name:18s} same={same}  full={a!r}  pruned={b!r}")
    print(f"  peak_rss_mb        full={full['peak_rss_mb']}  pruned={pruned['peak_rss_mb']}")
    print(f"INVARIANCE {'PASS' if ok else 'FAIL'}")
    print(f"PEAK_UNDER_3000 pruned={pruned['peak_rss_mb'] < 3000}")
    if not ok:
        return 1
    if not (pruned["peak_rss_mb"] < 3000):
        return 3
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="column-pruned factor backtest bench")
    ap.add_argument("--variant", choices=["full", "pruned"])
    ap.add_argument("--compare", action="store_true",
                    help="run full then pruned in separate processes and compare")
    ap.add_argument("--invariance", action="store_true",
                    help="alias of --compare: assert columns=None vs required() "
                         "verdict/test fields are identical")
    args = ap.parse_args()
    if args.compare or args.invariance:
        return _compare()
    if not args.variant:
        ap.error("需要 --variant {full,pruned} 或 --compare/--invariance")
    _run_variant(args.variant)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
