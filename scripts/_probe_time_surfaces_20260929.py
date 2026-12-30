# -*- coding: utf-8 -*-
"""列全「我在哪儿写时刻」的**面**，并各量一遍（⚠ 准则 1：先量再改）。

⭐ 判据（本仓记忆逐字）：**进任何域之前，先列出它的名字** —— ⛔ grep 只在你猜对词时有效。

⚠ 只**报数**，⛔ 不改任何东西。⚠ 区分两类：
  · **机器写的**（脚本落盘）⇒ ⭐ 可以让脚本用自己的时钟（`__NOW__` 那个套路）
  · **我手写的**（Edit/Write 进 md）⇒ ⚠ 没有任何脚本能拦 ⇒ ⚠ 只有「不写钟点」这一条路
"""
from __future__ import annotations

import pathlib
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8") if hasattr(sys.stdout, "reconfigure") else None
ROOT = pathlib.Path(".").resolve()
TIME = re.compile(r"\b([01]?\d|2[0-3]):[0-5]\d\b")
HINT = re.compile(r"[0-2]\d:[0-5]\d|__NOW__")


def count(name: str, files: list[pathlib.Path], limit: int = 0) -> None:
    n_files = 0
    n_hits = 0
    n_now = 0
    for p in files:
        try:
            t = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        h = len(TIME.findall(t))
        if h or "__NOW__" in t:
            n_files += 1
        n_hits += h
        n_now += t.count("__NOW__")
    print("  %-34s 文件 %3d 个 · 钟点 %5d 处 · __NOW__ %d 处" % (name, n_files, n_hits, n_now))


print("=" * 78)
print("⭐ 「我写时刻」的【面】—— 各量一遍（⛔ 只报数）")
print("=" * 78)
A = ROOT / "docs" / "anchor"
count("① 交接块 handoff/*.md（机器落盘）", sorted((A / "handoff").glob("*.md")))
count("② NOW.md（机器落盘）", [A / "NOW.md"] if (A / "NOW.md").is_file() else [])
count("③ 总账（机器写 via _ledger_edit）", [ROOT / "docs" / "backlog-master-20260917.md"])
count("④ 锚点其余（LEGACY/INDEX/slices）",
      [p for p in A.glob("*") if p.is_file()])
count("⑤ 审计/咨询产出 docs/audit-*（我手写）",
      list((ROOT / "docs").glob("audit-*/*.md")) + list((ROOT / "docs").glob("_digest/*.md")))
count("⑥ 记忆库（我手写，仓外）",
      list(pathlib.Path.home().joinpath(".claude/projects/C--Users-<USER>/memory").glob("*.md")))
count("⑦ 锚点 LEGACY（旧内容）", [A / "LEGACY.md"] if (A / "LEGACY.md").is_file() else [])

print()
print("--- 提交信息（最近 60 条）---")
r = subprocess.run(["git", "log", "-60", "--pretty=%B"], capture_output=True)
try:
    t = r.stdout.decode("utf-8", "replace")
except Exception:
    t = ""
print("  ⭐ 含钟点 %d 处 · 含 __NOW__ %d 处" % (len(TIME.findall(t)), t.count("__NOW__")))
for m in TIME.findall(t)[:6]:
    print("      %s" % m)
