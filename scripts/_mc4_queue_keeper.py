# -*- coding: utf-8 -*-
"""GPU 队列守护的轻量外置 keeper：防队列 daemon 因内存回收/崩溃后 GPU 空转。

规则（每 60s）：
- 读 `_gpu_queue_heartbeat.json` 的 mtime 与 nvidia-smi 显存。
- 若 heartbeat 超过 180s 未更新，且 GPU 当前空闲 (<1500 MiB)，则用 detached 方式重启 `scripts/_mc4_gpu_queue.py`。
- GPU 忙时不启动第二个 daemon（避免双作业挤爆内存/显存）。
- 不杀任何进程、不修改队列内容。
日志: logs/tmp/_mc4/_queue_keeper.log
"""
from __future__ import annotations
import ctypes, json, pathlib, subprocess, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
TMP = ROOT / "logs/tmp/_mc4"
HB = TMP / "_gpu_queue_heartbeat.json"
KLOG = TMP / "_queue_keeper.log"
KPID = TMP / "_queue_keeper.json"
PYEXE = r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"


def _gpu_used():
    try:
        cp = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                            capture_output=True, text=True, timeout=10, creationflags=0x08000000)
        return int(cp.stdout.strip().splitlines()[0])
    except Exception:
        return -1


def _log(msg):
    with KLOG.open("a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%H:%M:%S')} {msg}\n")


def _start_daemon():
    flags = 0x00000008 | 0x00000200 | 0x08000000  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW
    p = subprocess.Popen(
        [PYEXE, "-u", "-X", "utf8", "scripts/_mc4_gpu_queue.py"],
        cwd=str(ROOT), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=flags, close_fds=True,
    )
    _log(f"RESTART_QUEUE_DAEMON pid={p.pid}")


def main():
    TMP.mkdir(parents=True, exist_ok=True)
    once = "--once" in sys.argv
    KPID.write_text(json.dumps({"pid": __import__("os").getpid(), "ts": time.time()}), encoding="utf-8")
    _log(f"KEEPER_START pid={__import__('os').getpid()} once={once}")
    idle_since = None
    while True:
        try:
            now = time.time()
            KPID.write_text(json.dumps({"pid": __import__("os").getpid(), "ts": now}), encoding="utf-8")
            age = now - HB.stat().st_mtime if HB.exists() else 999999
            gpu = _gpu_used()
            if 0 <= gpu < 1500:
                if idle_since is None:
                    idle_since = now
            else:
                idle_since = None
            # 关键：GPU 空闲必须持续 ≥120s 才重启——原 daemon 在 job 结束后会 sleep 30s 再写新心跳，
            # 只按「瞬间空闲+旧心跳」会误判并起第二个 daemon（同一时刻双作业 → 挤爆内存）。
            if age > 180 and idle_since is not None and (now - idle_since) >= 120:
                _log(f"HEARTBEAT_STALE age={int(age)}s idle={int(now-idle_since)}s gpu={gpu}MB -> restart daemon")
                _start_daemon()
                idle_since = None
                if once:
                    return
                time.sleep(120)
            else:
                if once:
                    return
                time.sleep(60)
        except Exception as e:
            _log(f"KEEPER_ERR {type(e).__name__}: {e}")
            if once:
                return
            time.sleep(60)


if __name__ == "__main__":
    main()
