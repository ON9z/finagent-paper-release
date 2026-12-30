"""启动 V3 代理族诊断(detached + 落日志), 透传 args 给 run_v3_proxy_family.py。

背景: 3 维度 28 代理约 60-90 分钟重活, 机器会休眠, 故用 DETACHED_PROCESS 分离跑
(本脚本退出后诊断继续), 报告由 runner 写 docs/v3-proxy-family-diagnostic.md,
进度 stdout 追加到 v3_proxy_family.log。

用法:
    python launch_v3_proxy_family.py --dims 机构资金持续性,资金流追高,板块内相对强弱 --horizon 20
"""
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

PY = r"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe"
CWD = r"C:/Users/<USER>\finagent"
LOG = r"C:/Users/<USER>\finagent\v3_proxy_family.log"


def main():
    args = [PY, "-X", "utf8", "-m", "scripts.run_v3_proxy_family"] + sys.argv[1:]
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
