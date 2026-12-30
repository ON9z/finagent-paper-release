# -*- coding: utf-8 -*-
"""D24 运行守卫（2026-12-14 23:23 实伤）：venv python 是壳；壳崩（如 0xC0000005）≠ 真进程死。
chain 在子进程返回后必须按命令行核对真进程是否仍在；每个 GPU 阶段前查显存已回落。"""
from __future__ import annotations
import subprocess,time
from _mc4_console import run as _run_hidden, popen as _popen_hidden

def _exclude(line:str)->bool:
    return ('_mc4_nightwatch' in line) or ('_mc4_run_guard' in line)

def cmdline_has(marker: str, retries: int=3) -> bool:
    """是否有 python 进程的命令行含 marker（排除夜班/守卫自身）。wmic 瞬时失败重试 3 次；
    仍失败返回 True（保守：未知时⛔ 不判「死了」，防误起重份——2026-12-14 23:44 实伤）。"""
    for _ in range(retries):
        try:
            out=_run_hidden(['wmic','process','where',"name='python.exe'",'get','processid,commandline'],
                               capture_output=True,text=True,errors='replace',timeout=20).stdout
            return any((marker in ln) and not _exclude(ln) for ln in out.splitlines())
        except Exception:
            time.sleep(1)
    return True

def wait_for_no_process(marker: str, timeout: float=7200, poll: float=15, log=None) -> bool:
    """等 marker 对应的真进程消失；返回是否在超时内消失。"""
    t0=time.time()
    while cmdline_has(marker):
        if time.time()-t0>timeout:
            if log: log(f"WAIT_TIMEOUT {marker}")
            return False
        if log: log(f"WAIT_CHILD {marker} t={int(time.time()-t0)}s")
        time.sleep(poll)
    return True

def gpu_used_mb() -> int:
    try:
        out=_run_hidden(['nvidia-smi','--query-gpu=memory.used','--format=csv,noheader,nounits'],
                           capture_output=True,text=True,timeout=20).stdout
        return int(out.strip().splitlines()[0])
    except Exception:
        return -1

def wait_gpu_free(limit_mb: int=1500, timeout: float=3600, poll: float=15, log=None) -> bool:
    """等显存回落到 limit_mb 以下（上一阶段真进程退出后显存才释放）。"""
    t0=time.time()
    while True:
        u=gpu_used_mb()
        if u<0 or u<=limit_mb: return True
        if time.time()-t0>timeout:
            if log: log(f"GPU_WAIT_TIMEOUT used={u}")
            return False
        if log: log(f"WAIT_GPU used={u}MB t={int(time.time()-t0)}s")
        time.sleep(poll)

def selftest():
    """对抗自测：起一个带 marker 的子进程（类似「壳退后仍在跑的真进程」），
    验证 cmdline_has 能看见它、wait_for_no_process 必须等它真消失（测等待时长 ≥ 设定）。"""
    import sys, time as _t
    flags=getattr(subprocess,'DETACHED_PROCESS',0)|getattr(subprocess,'CREATE_NEW_PROCESS_GROUP',0)
    marker="RG_MARKER_%d"%int(_t.time())
    ch=subprocess.Popen([sys.executable,'-c','import time;time.sleep(6)','%s'%marker],
                        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=flags)
    _t.sleep(1.0)
    seen=cmdline_has(marker)
    t0=_t.time(); gone=wait_for_no_process(marker,timeout=30,poll=1); dt=_t.time()-t0
    try: ch.kill()
    except Exception: pass
    ok = seen and gone and dt>=3.5
    print('RUN_GUARD_SELFTEST','PASS' if ok else 'FAIL',
          {'seen_alive':seen,'gone':gone,'waited_s':round(dt,1)})
    return 0 if ok else 1

if __name__=='__main__':
    raise SystemExit(selftest())
