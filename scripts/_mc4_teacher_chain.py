# -*- coding: utf-8 -*-
"""老师基线串行链：等 fast 收尾 ⇒ 证据贴题（fast）⇒ deep（multi-hop+calc）。

浏览器是共享资源 ⇒ 三档必须串行。每档日志单独落盘（_teacher_*.log）。
"""
from __future__ import annotations

import pathlib
import subprocess
import time

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
TMP = ROOT / "logs/tmp/_mc4"
PY = r"C:/Users/<USER>/AppData/Local/Python/pythoncore-3.14-64/python.exe"
LOG = TMP / "_teacher_chain.log"


def log(m: str) -> None:
    with LOG.open("a", encoding="utf-8") as f:
        f.write(m + "\n")


def wait_summary(name: str, timeout: int = 3600) -> None:
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            if "SUMMARY" in (TMP / name).read_text(encoding="utf-8", errors="replace"):
                return
        except Exception:
            pass
        time.sleep(15)
    log(f"WARN {name} 未见 SUMMARY（超时继续）")


def run(args: list[str], out: str) -> None:
    log(f"RUN {' '.join(args[1:])} {time.strftime('%H:%M')}")
    with (TMP / out).open("w", encoding="utf-8", errors="replace") as f:
        subprocess.run([PY, "-u", "-X", "utf8"] + args, cwd=str(ROOT),
                       stdout=f, stderr=subprocess.STDOUT)


def main() -> int:
    wait_summary("_teacher_fast.log")
    run(["scripts/_mc4_openbook_teacher.py", "10", "fast", "90", "evidence"],
        "_teacher_ev.log")
    wait_summary("_teacher_ev.log")
    run(["scripts/_mc4_openbook_teacher.py", "10", "deep", "130"],
        "_teacher_deep.log")
    log(f"TEACHER_CHAIN_DONE {time.strftime('%H:%M')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
