# -*- coding: utf-8 -*-
"""Windows 无弹窗 subprocess helper（2026-12-15 用户：cmd 弹窗疯狂打断打字）。
根因：父进程是 detached/无控制台时，子 console 程序（browse / powershell / nvidia-smi / python job）
默认会新分配可见控制台窗口。统一加 CREATE_NO_WINDOW + stdin=DEVNULL 即可无窗口。
"""
from __future__ import annotations
import subprocess
CREATE_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0x08000000)

def run(cmd, **kw):
    kw.setdefault('creationflags', CREATE_NO_WINDOW)
    kw.setdefault('stdin', subprocess.DEVNULL)
    return subprocess.run(cmd, **kw)

def popen(cmd, **kw):
    kw.setdefault('creationflags', CREATE_NO_WINDOW)
    kw.setdefault('stdin', subprocess.DEVNULL)
    return subprocess.Popen(cmd, **kw)
