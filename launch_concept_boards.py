"""启动同花顺概念板块成分慢速回补(分块 detached + 抗限频), 透传 args 给采集脚本。

背景: 同花顺概念成分硬限频(~4 请求/冷却>60s), 全量 375 概念 × ~1500 页 ≈ 10-13h, 跨多日。
机器会休眠, 故用 DETACHED_PROCESS 启动子进程(本脚本退出后回补继续), 配合 cron 周期性重拉
+ 脚本内核级锁防并发双跑。采集脚本已带:
每 4 请求节流冷却 90s、chameleon 挑战重置计数+重试(单页 3 次)、--resume 跳过已完成概念。

⚠ 2026-10-05（账本 `O2`/`38`）：那个锁原先是 `collect_concept_boards_ths.py` 里的手写 PID
文件锁(`_acquire_lock`/`LOCK_FILE`)，**已整块删除** ⇒ 现在是
`src/utils/resource_lock.py`(`msvcrt` 内核锁，锁名 `concept_board_ths__all`)。
⭐ 本脚本**不参与**那把锁 —— 它只负责 detached 拉起子进程，准入在子进程里判；
⚠ 所以「本脚本退 0」⛔ 不等于「这次采集真的跑了」（拿不到锁时子进程退 **3**）。

用法:
    python launch_concept_boards.py --resume          # 全量续跑
    python launch_concept_boards.py --limit 10 --resume
    python launch_concept_boards.py --only 机器人,AI算力
"""
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

PY = r"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe"
CWD = r"C:/Users/<USER>\finagent"
LOG = r"C:/Users/<USER>\finagent\concept_board_ths.log"


def main():
    args = [PY, "-X", "utf8", "collect_concept_boards_ths.py"] + sys.argv[1:]
    flags = (subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS
             | subprocess.CREATE_NO_WINDOW)
    subprocess.Popen(
        args,
        stdout=open(LOG, "a", encoding="utf-8"),
        stderr=subprocess.STDOUT,
        creationflags=flags,
        cwd=CWD,
    )
    print(f"已启动 detached: {' '.join(args)}", flush=True)


if __name__ == "__main__":
    main()
