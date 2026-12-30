"""因子进化周度复盘 wrapper(空转修复 ③) — 一键跑四步 report-only, 不自动 promote。

背景: factor_researcher / param_tuner / constraint_judge 三件套「空转」的根因是作用对象不存在
(0 live 因子 + OOS ~1 月), 不是没跑。本 wrapper 把「每周该做的动作」串成一条命令, 人周六/日手动
跑一遍, 读四份产物后人审决策(observe-first: 任何 promote/approve 仍是手工 CLI, 本脚本只生成报告)。
见 docs/factor-evolution-cadence.md。

四步(各步独立 try/except, 失败不中断):
  1. 死结论 regime 对称性周度复验(盲区②假阴性) → docs/dead-factor-regime-symmetry.md + 快照 diff
  2. dt_inst_net 自动调参(描述性 facet)         → docs/param-tuner-report.md + docs/plots/*
  3. factor_researcher 报告(pending/NARROW 候选) → stdout(人审入口)
  4. constraint_judge 试验注册 + 状态(OOS/T1)     → stdout

用法: python scripts/run_factor_evolution_weekly.py [--skip-symmetry] [--skip-tune]
日志: factor_evolution_weekly.log
"""
from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
LOG = os.path.join(ROOT, "factor_evolution_weekly.log")


def log(msg: str) -> None:
    line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def _run(cmd: list) -> bool:
    log(f">>> run: {' '.join(cmd)}")
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    tail = (r.stdout or "").strip().splitlines()[-40:]
    if tail:
        log("--- stdout(tail) ---\n" + "\n".join(tail))
    if r.returncode != 0:
        err = (r.stderr or "").strip().splitlines()[-20:]
        log(f"<<< FAIL rc={r.returncode}\n" + ("\n".join(err) if err else ""))
        return False
    log("<<< OK")
    return True


def step_symmetry() -> None:
    log("STEP 1/4: 死结论 regime 对称性周度复验(盲区②假阴性检测)")
    _run([PY, "-m", "scripts._spike_dead_symmetry"])


def step_tune() -> None:
    log("STEP 2/4: dt_inst_net 自动调参(描述性 facet)")
    _run([PY, os.path.join(ROOT, "scripts", "run_param_tuner.py"), "--factors", "dt_inst_net"])


def step_researcher_report() -> None:
    log("STEP 3/4: factor_researcher 报告(pending/NARROW 候选)")
    _run([PY, "-m", "src.agent.factor_researcher", "--report"])


def step_constraint_report() -> None:
    log("STEP 4/4: constraint_judge 试验注册 + 状态")
    _run([PY, "-m", "src.agent.constraint_judge", "list"])
    _run([PY, "-m", "src.agent.constraint_judge", "status"])


def main() -> None:
    log("=== factor evolution weekly start ===")
    if "--skip-symmetry" not in sys.argv:
        step_symmetry()
    if "--skip-tune" not in sys.argv:
        step_tune()
    step_researcher_report()
    step_constraint_report()
    log("=== factor evolution weekly end ===")
    log("以上四步均 report-only, 不自动 promote/approve。人审决策仍走手工 CLI:")
    log("  factor_researcher --approve/--reject/--dead <id>")
    log("  constraint_judge preregister ... / promote ... (OOS≥2月时)")


if __name__ == "__main__":
    main()
