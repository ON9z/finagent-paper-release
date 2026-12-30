# -*- coding: utf-8 -*-
"""`py-spy dump` 带**真超时上界** — 供 watchdog.bat 的 `:killrestart` 调用(账本 `#199`)。

## 为什么有它

`watchdog.bat` 的 `:killrestart` 在**心跳驱动的循环里**调一个外部进程 `py-spy dump`。
⚠ `--nonblocking` **不是**超时 —— 它只是「不暂停目标进程」(本仓 `#199` 逐字:
「`--nonblocking` 选项存在(但它**不是真正的超时**)」)。⇒ 一旦 dump 在某个目标上**阻塞**,
watchdog 就**卡在循环里** ⇒ 心跳停 ⇒ >180s 后 5 分钟计划任务**再起一个** watchdog
⇒ 正是 `#199` 那条「只准入无回收」的通路被重新激活。**本脚本给那个外呼一个上界。**

⚠ 为什么用一个 **Py 外呼**而不是在 .bat 里包一层:`timeout.exe` 在**无控制台 stdin** 时
实测 **0.06s 秒退 / RC=1**(见 `watchdog_ctl.py` 的 docstring),调用方无法与真睡眠区分;
而 cmd 没有别的可靠「限时等一个子进程」的手段。

## ⚠ 一个实测到的坑(⛔ 别改成 PIPE)

输出**直接写文件**(`stdout=<file>`), ⛔ **不要用 `subprocess.PIPE`**:
PIPE 会让「超时」挂到**孙进程**的生存期上。实测:一个会阻塞的 `.bat` 桩, `timeout=2` 时
`stdout=PIPE` 下 **59.6s** 才抛 `TimeoutExpired`(因为 cmd 被杀后孙进程还持着管道),
而 `stdout=<file>` 下 **2.0s** 就抛。⇒ 上界必须与「谁持有管道」解耦。

## 退出码(⭐ 自己的域, ⛔ 勿与 probe 的 0/1/2/3、ctl 的 0/10/11 混)

    0 = dump 成功
    1 = py-spy 跑了但返回非零(目标没起来 / pid 没了 等)
    2 = py-spy 不存在 ⇒ 调用方**跳过** dump, **重启照常发生**(restart 优先于取证)
    3 = **超时**(整棵子进程树已 kill)⇒ 调用方**必须继续**(⛔ 不因取证失败而中止重启)
    4 = 用法错误(参数不够)

## 参数

    watchdog_pyspy_dump.py <pid> <out_file> [pyspy_path]

`pyspy_path` 省略时依次取: 环境变量 `WATCHDOG_PYSPY` → 硬编码默认。
超时可被环境变量 `WATCHDOG_PYSPY_TIMEOUT` 覆盖(浮点秒)。
⚠ 这两个覆盖口的用途是**喂靶**(拿一个会阻塞的桩证明上界真的会开火), ⛔ 不是配置面。
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

DEFAULT_PYSPY = Path(
    r"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\Scripts\py-spy.exe")
DEFAULT_TIMEOUT = 20.0

EXIT_OK = 0
EXIT_FAIL = 1
EXIT_ABSENT = 2
EXIT_TIMEOUT = 3
EXIT_USAGE = 4


def dump(pid: str, out_path: str, pyspy: Path, timeout: float) -> int:
    """跑 `py-spy dump --pid <pid>`, 输出追加到 out_path。返回本模块的退出码。

    ⚠ 超时时 kill **整棵树**(`taskkill /F /T`): py-spy 本体是 .exe(无孙进程), 但
    **喂靶用的桩可能是 .bat**(cmd.exe → 孙进程)⇒ 只杀直接子进程会留下孤儿。
    """
    if not pyspy.is_file():
        sys.stderr.write("[pyspy-dump] py-spy absent at %s -- skipping dump\n" % pyspy)
        return EXIT_ABSENT
    cmd = [str(pyspy), "dump", "--pid", str(pid)]
    try:
        with open(out_path, "ab") as f:
            proc = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT)
            try:
                rc = proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                # kill 整棵树(⛔ 不只杀直接子进程 —— 见 docstring 的 PIPE 实测同族)
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                try:
                    proc.wait(timeout=5)
                except Exception:                     # noqa: BLE001
                    proc.kill()
                msg = (b"\n[watchdog] py-spy dump TIMED OUT after %gs (pid=%s) -- "
                       b"tree killed; restart continues\n"
                       % (timeout, str(pid).encode("ascii", "replace")))
                f.write(msg)
                f.flush()
                sys.stderr.write("[pyspy-dump] TIMEOUT after %gs (pid=%s) -- tree killed\n"
                                 % (timeout, pid))
                return EXIT_TIMEOUT
    except OSError as e:                               # noqa: BLE001
        sys.stderr.write("[pyspy-dump] cannot run py-spy: %r\n" % (e,))
        return EXIT_FAIL
    return EXIT_OK if rc == 0 else EXIT_FAIL


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) < 2:
        sys.stderr.write("usage: watchdog_pyspy_dump.py <pid> <out_file> [pyspy_path]\n")
        return EXIT_USAGE
    pid, out_path = argv[0], argv[1]
    pyspy = Path(argv[2]) if len(argv) > 2 else Path(
        os.environ.get("WATCHDOG_PYSPY", str(DEFAULT_PYSPY)))
    timeout = float(os.environ.get("WATCHDOG_PYSPY_TIMEOUT", DEFAULT_TIMEOUT))
    return dump(pid, out_path, pyspy, timeout)


if __name__ == "__main__":
    sys.exit(main())
