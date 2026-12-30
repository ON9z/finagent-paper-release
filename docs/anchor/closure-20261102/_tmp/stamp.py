# -*- coding: utf-8 -*-
"""把文本文件里的 __NOW__ 换成当场 `date` 的输出（⚠ 时刻不手写；date 与写入同一命令）。

用法：python -X utf8 stamp.py <file>
"""
import pathlib
import subprocess
import sys

p = pathlib.Path(sys.argv[1])
now = subprocess.run(["date", "+%Y-%m-%d %H:%M"], capture_output=True, text=True,
                     encoding="utf-8", errors="replace")
t = p.read_text(encoding="utf-8")
assert "__NOW__" in t, "⛔ 文本里没有 __NOW__ 占位符"
if now.returncode != 0:
    raise SystemExit(f"⛔ date rc={now.returncode} ⇒ 不写（读不到就不写）")
stamp = now.stdout.strip()
t = t.replace("__NOW__", stamp)
p.write_text(t, encoding="utf-8")
print(f"STAMPED {stamp} · len={len(t)} · nl={t.count(chr(10))} · pipes={t.count(chr(124))}")
