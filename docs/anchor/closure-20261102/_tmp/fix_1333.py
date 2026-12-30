# -*- coding: utf-8 -*-
"""订正 01:33:23 那段：两处反引号内容被 bash 当命令替换吃掉了（准则 28）。"""
from __future__ import annotations

import pathlib
import subprocess

p = pathlib.Path(r"C:/Users/<USER>/finagent/docs/anchor/closure-20261102/PROGRESS.md")
S = subprocess.run(["date", "+%Y-%m-%d %H:%M:%S"], capture_output=True, text=True).stdout.strip()

t = (
    f"### 订正 · 01:33:23 段的两处残缺（{S}）\n\n"
    "⚠ 成因：我把那段文本经 `python -c \"...\"` 写进文件，文本里的**反引号**被 bash 当成命令替换执行掉了 —— "
    "准则 28（中间层会给某些字符赋予含义 ⇒ 改道）。⛔ 不是账本被改，是**我自己的记录文件**里两个字丢了。\n\n"
    "| 位置 | 残缺后 | 应为 |\n|---|---|---|\n"
    "| 质量旗那句 | 「A38 是唯一  的行」 | 「A38 是唯一 **缺（前提）** 的行」 |\n"
    "| A131 补记那句 | 「判据 =  里 origin='production'」 | 「判据 = **llm_call_log** 里 origin='production'」 |\n\n"
    "⇒ 本段之后改用**先写 .py 文件、再运行**的方式（文本不进 shell），不再用 `python -c` 携带中文与反引号。\n\n"
)
with open(p, "a", encoding="utf-8", newline="") as f:
    f.write(t)
print("WROTE", len(t.encode()))
print("STAMP", S)
