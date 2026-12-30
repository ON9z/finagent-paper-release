"""启动 fund_holdings 混合型全量回补(分块 detached + 抗封禁), 透传 args 给 backfill 脚本。

背景: 混合型 9573 只 × 10 年 ≈ 9.6 万次调用 ≈ 62h, 是跨多日的活。机器会休眠, 故用
DETACHED_PROCESS 启动子进程(本脚本退出后回补继续), 配合 cron 周期性重拉 + 脚本内 PID 锁
(backfill_fund_holdings_2016.py 的 _acquire_lock)防并发双跑。回补脚本已带: 抖动 1.2~2.5s
(<0.6 req/s, 东财 WAF 阈值 1 req/s)、指数退避重试、封禁信号自动暂停退出。

用法:
    python launch_fh_hybrid.py --limit 400 --resume --types 混合型 --no-wait
"""
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

PY = r"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe"
CWD = r"C:/Users/<USER>\finagent"
LOG = r"C:/Users/<USER>\finagent\fh_hybrid_10yr.log"


def main():
    args = [PY, "-X", "utf8", "backfill_fund_holdings_2016.py"] + sys.argv[1:]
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
