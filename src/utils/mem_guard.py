"""Run a child process under an RSS ceiling.

The scheduled factor jobs (``factor_generation`` 22:00, ``factor_researcher_propose``
23:15) each load the whole-market frame; on this 8 GB laptop their backtests
have failed with 4.4-4.9 GiB allocations (``logs/factor_*.log``). The scheduler
already runs them as subprocesses, so this wrapper adds the missing bound: while
the child (and its descendants) stays under ``--max-rss-mb`` it behaves exactly
like the command; above it the tree is killed and the wrapper exits **75** with
a ``MEMCAP_ABORT`` marker on stderr.

Usage::

    python -X utf8 -m src.utils.mem_guard --max-rss-mb 1200 -- <command...>

Optional startup floor (R0b)::

    python -X utf8 -m src.utils.mem_guard --max-rss-mb 3000 --min-free-mb 1200 -- <command...>

With ``--min-free-mb N`` (N>0) the wrapper refuses to spawn when
``psutil.virtual_memory().available`` is below N MB -> ``MEMFLOOR_ABORT`` and
exit **76**; if psutil is unavailable it fails closed with ``MEMGUARD_NO_PSUTIL``
and exit **77**. Default 0 = unchanged behaviour.

The child inherits stdout/stderr, so the caller's capture/log redirection keeps
working. Without psutil the child runs unguarded (one warning).
"""
from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
import time

MEMCAP_EXIT = 75
MEMFLOOR_EXIT = 76       # 启动前空闲内存不足（--min-free-mb）
NO_PSUTIL_EXIT = 77      # --min-free-mb>0 但 psutil 不可用（fail-closed）


def _psutil():
    """psutil 的**唯一**导入点 —— 测试可注入（monkeypatch ``mem_guard._psutil``）。"""
    import psutil  # noqa: PLC0415
    return psutil


def _tree_rss_mb(proc) -> float | None:
    try:
        psutil = _psutil()
    except Exception:  # pragma: no cover - psutil is present in this repo
        return None
    try:
        p = psutil.Process(proc.pid)
        rss = p.memory_info().rss
        for child in p.children(recursive=True):
            try:
                rss += child.memory_info().rss
            except psutil.Error:
                continue
        return rss / (1024 * 1024)
    except Exception:
        return None


def _kill_tree(proc) -> None:
    try:
        psutil = _psutil()
        p = psutil.Process(proc.pid)
        for child in p.children(recursive=True):
            try:
                child.kill()
            except psutil.Error:
                pass
        p.kill()
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="RSS-capped subprocess runner")
    parser.add_argument("--max-rss-mb", type=float, default=1200.0,
                        help="kill the child tree above this RSS (MB); 0 disables")
    parser.add_argument("--poll-seconds", type=float, default=1.0)
    parser.add_argument("--min-free-mb", type=float, default=0.0,
                        help="abort before spawn if available memory is below this (MB); "
                             "0 disables")
    parser.add_argument("command", nargs=argparse.REMAINDER,
                        help="-- <command...>")
    args = parser.parse_args(argv)
    command = list(args.command)
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        print("mem_guard: no command", file=sys.stderr)
        return 2

    floor = float(args.min_free_mb or 0.0)
    if floor > 0:
        # fail-closed：判不了空闲内存就**不启动**（⛔ 不把「测不到」当「够用」）。
        try:
            psutil = _psutil()
            avail_mb = psutil.virtual_memory().available / (1024 * 1024)
        except Exception:
            print("MEMGUARD_NO_PSUTIL", file=sys.stderr, flush=True)
            return NO_PSUTIL_EXIT
        if avail_mb < floor:
            print(f"MEMFLOOR_ABORT available={avail_mb:.0f}MB floor={floor:.0f}MB",
                  file=sys.stderr, flush=True)
            return MEMFLOOR_EXIT

    proc = subprocess.Popen(command)

    def _forward(signum, _frame):
        _kill_tree(proc)
        raise SystemExit(143)

    signal.signal(signal.SIGTERM, _forward)
    signal.signal(signal.SIGINT, _forward)

    cap = float(args.max_rss_mb or 0.0)
    poll = max(0.2, float(args.poll_seconds))
    warned = False
    while True:
        rc = proc.poll()
        if rc is not None:
            return rc
        if cap > 0:
            rss = _tree_rss_mb(proc)
            if rss is None and not warned:
                print("mem_guard: psutil unavailable; running without an RSS "
                      "ceiling", file=sys.stderr)
                warned = True
            elif rss is not None and rss > cap:
                print(f"MEMCAP_ABORT rss={rss:.0f}MB cap={cap:.0f}MB "
                      f"pid={proc.pid}", file=sys.stderr, flush=True)
                _kill_tree(proc)
                try:
                    proc.wait(timeout=10)
                except Exception:
                    pass
                return MEMCAP_EXIT
        time.sleep(poll)


if __name__ == "__main__":
    raise SystemExit(main())
