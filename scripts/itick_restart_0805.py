# -*- coding: utf-8 -*-
"""08:05 itick 抢拉重启 —— 停旧进程 + 带 `--resume` 重启（#135 需 `--resume` 才生效）。

存在理由（用户 09-18 评审）:
  「先停 PID 25956 再带 --resume 重启」原本写成「**你**需手动」——「你」不明确 = **没人执行**。
  且 scheduler 的 `itick_daily`(09:20) 会再起一个 ⇒ **两个进程争同一 5次/分 配额**。
  ⇒ 把这一步机器化, 落 schtasks（`FinAgent_0805_itick`）。

前提:
  - `pull_itick_all.py` 已修 #137（`_COMBINED` 与目录求交）⇒ 不会再有 9 个无效代码空耗配额
  - `--resume` 会按 `MIN(trade_date)` 续跑, 已到源起点的标的自动跳过（#135）

用法: python scripts/itick_restart_0805.py
"""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
PY = r"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe"
SCRIPT = "scripts/pull_itick_all.py"


def _itick_pids() -> list[str]:
    """用 CIM 取命令行匹配的 PID（**不用 tasklist** —— 见记忆 env-tasklist-unreliable）。"""
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | "
          "Where-Object {$_.CommandLine -like '*pull_itick_all*'} | "
          "Select-Object -ExpandProperty ProcessId")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                           capture_output=True, text=True, errors="replace", timeout=30)
        return [x for x in (r.stdout or "").split() if x.isdigit()]
    except Exception:
        return []


def main() -> int:
    print("=" * 74)
    print(f"itick 抢拉重启   {time.strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 74)

    old = _itick_pids()
    print(f"\n[1] 现有 itick 进程: {old or '无'}")
    for p in old:
        r = subprocess.run(["taskkill", "/F", "/PID", p],
                           capture_output=True, text=True, errors="replace")
        print(f"    taskkill {p}: rc={r.returncode} {(r.stdout or r.stderr).strip()[:60]}")
        time.sleep(1)

    # 确认已停
    left = _itick_pids()
    if left:
        print(f"\n❌ 仍有进程未停: {left} ⇒ **不启动新的**（避免双进程争配额）")
        return 2
    print("\n[2] 旧进程已停 ✓")

    # 带 --resume 重启（--product both = 跨品种混排, 见 pull_itick_all 的 _COMBINED 注释）
    print(f"\n[3] 启动: {PY} -X utf8 {SCRIPT} --product both --resume")
    proc = subprocess.Popen(
        [PY, "-X", "utf8", SCRIPT, "--product", "both", "--resume"],
        cwd=str(ROOT),
        stdout=open(ROOT / "scripts" / "_pull_itick_resume.log", "a", encoding="utf-8"),
        stderr=subprocess.STDOUT,
        creationflags=getattr(subprocess, "DETACHED_PROCESS", 0)
        | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
    )
    time.sleep(8)
    new = _itick_pids()
    print(f"[4] 新 PID: {new or '❌ 未起来'}  (Popen pid={proc.pid})")
    print(f"\n    ⚠ 注意 scheduler 会在 **09:20** 跑 `itick_daily`（轻量增量, 仅 2 次调用）")
    print(f"       若担心争配额, 可临时禁用该事件；否则影响很小（2 次 vs 抢拉的持续调用）")
    print(f"\n📌 日志: scripts/_pull_itick_resume.log")
    return 0 if new else 1


if __name__ == "__main__":
    sys.exit(main())
