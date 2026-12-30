"""启动 THS 涨停池历史回补(detached + 落日志), 透传 args 给采集器。

背景: THS limit_up_pool 支持 ~6 年历史(2020年中起)+涨停原因(题材催化), 领先题材识别
缺口1+3 的历史底座。回补 ~1450 交易日 × ~1.2s ≈ 30 分钟, 用 DETACHED_PROCESS 启动子进程
(本脚本退出后回补继续), 采集器自带 PID 锁 + resumable(跳过已落库日期)防双跑/断点续传。
日志落 <EXCLUDED_DATA_ROOT>\\limitup_ths_backfill.log, 用 tail 轮询。

用法:
    python launch_limitup_ths_backfill.py --backfill 2020-09-01 2026-09-11
"""
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

PY = r"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe"
CWD = r"C:/Users/<USER>\finagent"
LOG = r"<EXCLUDED_DATA_ROOT>\limitup_ths_backfill.log"


def main():
    args = [PY, "-X", "utf8", "-m", "src.data.market.limitup_pool_ths"] + sys.argv[1:]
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
    print(f"日志: {LOG}", flush=True)


if __name__ == "__main__":
    main()
