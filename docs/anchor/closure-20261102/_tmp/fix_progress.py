# -*- coding: utf-8 -*-
"""Remove the mangled progress block and re-append from a file (no shell quoting)."""
import io, os, subprocess

BASE = r"C:/Users/<USER>\finagent\docs\anchor\closure-20261102"
now = subprocess.run(["date", "+%Y-%m-%d %H:%M:%S"], capture_output=True, text=True).stdout.strip()
p = os.path.join(BASE, "PROGRESS.md")
text = io.open(p, encoding="utf-8", newline="").read()
marker = "\n### 进度（追加，写入时刻"
idx = text.find(marker)
if idx != -1:
    text = text[:idx].rstrip("\r\n") + "\n"
block = io.open(os.path.join(BASE, "_tmp", "progress_block.txt"), encoding="utf-8").read()
block = block.replace("{NOW}", now)
io.open(p, "w", encoding="utf-8", newline="").write(text + "\n" + block)
print("rewrote PROGRESS.md at", now, "| size", len(text + block))
print(block)
