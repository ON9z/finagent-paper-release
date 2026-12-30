# -*- coding: utf-8 -*-
"""07:30 盘前 preflight —— 检查 08:00 批次的前置条件。**只读，不 kill/不重启。**

存在理由（用户 09-18 评审）:
  原计划靠「07:30 提醒」，但那是**会话级**的 —— 会话结束即失效。
  若今晚收工，08:00 批次无人执行 ⇒ A7+E1 不生效 ⇒ **09-19 14:50 清仓首次失效**。
  ⇒ 落盘为 schtasks（见 scripts/preflight_0730.bat，**纯 ASCII**）。

⚠ 本脚本**只检查不动手**：动的是 08:00 的 `restart_and_verify.py`。
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
PORT = 8888


def _pids() -> list[str]:
    try:
        out = subprocess.run(["netstat", "-ano"], capture_output=True, text=True,
                             errors="replace", timeout=20).stdout
    except Exception:
        return []
    return sorted({ln.split()[-1] for ln in out.splitlines()
                   if f":{PORT}" in ln and "LISTENING" in ln and ln.split()[-1].isdigit()})


def _proc_start(pid: str) -> str | None:
    ps = (f"$p=Get-Process -Id {pid} -ErrorAction SilentlyContinue; "
          f"if($p){{$p.StartTime.ToString('yyyy-MM-dd HH:mm:ss')}}")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                           capture_output=True, text=True, errors="replace", timeout=30)
        return (r.stdout or "").strip() or None
    except Exception:
        return None


def _itick_pids() -> str:
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | "
          "Where-Object {$_.CommandLine -like '*pull_itick_all*'} | "
          "Select-Object -ExpandProperty ProcessId")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                           capture_output=True, text=True, errors="replace", timeout=30)
        return " ".join((r.stdout or "").split()) or "无"
    except Exception as e:
        return f"(查询失败 {e})"


def _watchdog_age() -> float | None:
    try:
        p = ROOT / ".watchdog.lock"
        return _dt.datetime.now().timestamp() - p.stat().st_mtime
    except Exception:
        return None


def main() -> int:
    now = _dt.datetime.now()
    print("=" * 74)
    print(f"07:30 preflight   {now:%Y-%m-%d %H:%M:%S}")
    print("=" * 74)

    pids = _pids()
    print(f"\n[1] 端口 {PORT}: PID {pids or '无'}")
    for p in pids:
        print(f"      PID {p} 启动于 {_proc_start(p)}")
    if not pids:
        print("      ⚠ 无监听 ⇒ 08:00 的 restart_and_verify 会走「等 watchdog 拉起」分支")

    wd = _watchdog_age()
    print(f"\n[2] watchdog 心跳 age = "
          + (f"{wd:.0f}s {'✅' if wd <= 180 else '❌ >180s ⇒ 保活已死, 必先修'}" if wd is not None
             else "❌ 无 .watchdog.lock"))

    print(f"\n[3] itick 抢拉 PID: {_itick_pids()}"
          f"\n      ⇒ 08:05 重启前**先停它**（避免与 scheduler 09:20 争 5次/分配额）")

    swept = ROOT / "_determinism_sweep.log"
    if swept.exists():
        tail = swept.read_text(encoding="utf-8", errors="replace").splitlines()[-3:]
        print("\n[4] 确定性探针尾部:")
        for ln in tail:
            print(f"      {ln.strip()}")

    print("\n" + "-" * 74)
    print("  08:00 请执行:  python scripts/restart_and_verify.py")
    print("  08:05 请执行:  停 itick PID → 重新拉起并**带 --resume**")
    print("  08:30 请执行:  #61 + #84 + #140 + #142")
    print("  14:50 请验证:  E1 —— 确认 _liquidated_today 是**日期字符串**非 True")
    print("  完整清单: docs/backlog-master-20260917.md §十六")
    return 0


if __name__ == "__main__":
    sys.exit(main())
