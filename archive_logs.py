# -*- coding: utf-8 -*-
"""每日日志归档清理: 删除 >3 天的 web_server.stdout.YYYY-MM-DD.log。

日志按日命名由 src/web_server.py `_redirect_stdout_to_file` 保证(每进程启动写当日文件)。
本脚本只负责「保留 3 天」: 删除 3 天前的 dated 归档。由计划任务 FinAgent_LogArchive
每日 23:50 触发(见 archive_logs.bat)。
"""
import re
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
KEEP_DAYS = 3
_PAT = re.compile(r"^web_server\.stdout\.(\d{4}-\d{2}-\d{2})\.log$")


def main():
    cutoff = datetime.now().date() - timedelta(days=KEEP_DAYS)
    removed = []
    for f in sorted(ROOT.iterdir()):
        m = _PAT.match(f.name)
        if not m:
            continue
        try:
            d = datetime.strptime(m.group(1), "%Y-%m-%d").date()
        except ValueError:
            continue
        if d < cutoff:
            try:
                f.unlink()
                removed.append(f.name)
            except OSError as e:
                print(f"[SKIP] {f.name}: {e}")
    print(f"[archive_logs] cutoff={cutoff} (keep {KEEP_DAYS}d), removed={len(removed)}")
    for n in removed:
        print("  -", n)


if __name__ == "__main__":
    main()
