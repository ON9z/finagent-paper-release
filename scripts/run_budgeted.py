# -*- coding: utf-8 -*-
"""Run a command under the memory budget; treat deliberate deferrals as success.

Why: the scheduler treats **any** non-zero child rc as a failed job (web_server
`factor_generation` / `factor_researcher_propose` blocks raise on rc != 0), but a
research job that refuses to start because the machine is below its free-memory
floor is a **deliberate DEFER**, not a failure. This wrapper decides that:

| child rc | meaning | this wrapper |
|---|---|---|
| **76** | `MEMFLOOR_ABORT` (mem_guard: available < floor) | print `DEFERRED reason=...`, exit **0** |
| **77** | `MEMGUARD_NO_PSUTIL` (fail-closed) | print `DEFERRED reason=...`, exit **0** |
| **78** | research lock denied (another research job holds it) | print `DEFERRED reason=...`, exit **0** |
| **79** | research free-memory floor (in-guard) | print `DEFERRED reason=...`, exit **0** |
| **80** | research env error (`src/research/guard.py`) | print `DEFERRED reason=...`, exit **0** |
| **75** | `MEMCAP_ABORT` (the job actually blew the cap) | print `MEMCAP ...`, exit **1** |
| other | pass through unchanged |

Usage::

    python -X utf8 -m scripts.run_budgeted --cap-mb 4500 --min-free-mb 5000 -- \
        python -X utf8 -m src.agent.factor_researcher --propose 3

The wrapper itself prepends ``python -X utf8 -m src.utils.mem_guard
--max-rss-mb <cap> --min-free-mb <floor> --`` to the given command, inherits
stdout/stderr, and maps the rc as above. The ``DEFERRED`` line lands in the
scheduler log so a defer is visible without being a failed job.
"""
from __future__ import annotations

import argparse
import subprocess
import sys

DEFER_RCS = frozenset({76, 77, 78, 79, 80})
MEMCAP_RC = 75


def _run(cmd: list[str]) -> int:
    """Run the guarded command; **injectable** for tests (monkeypatch this)."""
    return subprocess.run(cmd).returncode


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="run a command under the memory budget")
    ap.add_argument("--cap-mb", type=float, required=True,
                    help="child-tree RSS cap (MB), forwarded to mem_guard")
    ap.add_argument("--min-free-mb", type=float, default=0.0,
                    help="pre-spawn available-memory floor (MB); 0 disables")
    ap.add_argument("command", nargs=argparse.REMAINDER,
                    help="-- <python -m module args...>")
    args = ap.parse_args(argv)
    command = list(args.command)
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        print("run_budgeted: no command", file=sys.stderr)
        return 2

    guarded = [
        sys.executable, "-X", "utf8", "-m", "src.utils.mem_guard",
        "--max-rss-mb", f"{args.cap_mb:g}",
        "--min-free-mb", f"{args.min_free_mb:g}",
        "--", *command,
    ]
    rc = _run(guarded)
    if rc in DEFER_RCS:
        print(f"DEFERRED reason=rc{rc} cap={args.cap_mb:.0f}MB "
              f"floor={args.min_free_mb:.0f}MB", flush=True)
        return 0
    if rc == MEMCAP_RC:
        print(f"MEMCAP rc=75 cap={args.cap_mb:.0f}MB", file=sys.stderr, flush=True)
        return 1
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
