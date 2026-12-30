# -*- coding: utf-8 -*-
"""**窄口径**重量：只数【行首的时刻戳】（⚠ 那才是「这句写于 X」的形状）。

⚠ 为什么要窄（第一轮量错了面）：全量数出「总账 826 处钟点 / 审计 4,363 处」——
  而其中绝大多数是**内容里的时刻**（「08:00 重启」「16:33 到期」「17.2s」）⇒
  ⛔ 它们**不是「我写这句的时刻」** ⇒ ⚠ 拿那个数当判据 = 单位对不上。

⭐ 本仓 `work-style-timestamp-each-subtask` 实伤的形状逐字是
  「账本写 **03:1x** / **04:1x**、锚点写 **04:0x**，真值都是别的」⇒ ⭐ **行首**才是那个形状。
"""
from __future__ import annotations

import pathlib
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8") if hasattr(sys.stdout, "reconfigure") else None
ROOT = pathlib.Path(".").resolve()
LEAD = re.compile(r"^.{0,30}?\b([01]?\d|2[0-3]):([0-5]\d|x{1,2}|X{1,2})\b")


def scan(name: str, files: list[pathlib.Path]) -> None:
    nf = nh = nplc = 0
    ex = []
    for p in files:
        try:
            t = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        got = 0
        for ln in t.splitlines():
            m = LEAD.match(ln)
            if m:
                got += 1
                if not m.group(2).isdigit():
                    nplc += 1
                if len(ex) < 2:
                    ex.append(ln.strip()[:58])
        nh += got
        nf += 1 if got else 0
    print("  %-32s 文件 %3d · 行首时刻 %4d 处（⚠ 其中占位符 x 形 %d）" % (name, nf, nh, nplc))
    for e in ex:
        print("        🌰 %s" % e)


A = ROOT / "docs" / "anchor"
print("=" * 78)
print("⭐ 【窄口径】行首时刻戳（= 「这句写于 X」的形状）")
print("=" * 78)
scan("① 交接块 handoff/*.md", sorted((A / "handoff").glob("*.md")))
scan("② 总账（via _ledger_edit）", [ROOT / "docs" / "backlog-master-20260917.md"])
scan("③ 审计/咨询产出（手写）",
     list((ROOT / "docs").glob("audit-*/*.md")) + list((ROOT / "docs").glob("_digest/*.md")))
scan("④ 记忆库（手写，仓外）",
     list(pathlib.Path.home().joinpath(".claude/projects/C--Users-<USER>/memory").glob("*.md")))

print()
r = subprocess.run(["git", "log", "-60", "--pretty=%B"], capture_output=True)
t = r.stdout.decode("utf-8", "replace")
hits = [ln for ln in t.splitlines() if LEAD.match(ln)]
print("  %-32s 行首时刻 %d 处" % ("⑤ 提交信息（最近 60 条）", len(hits)))
for ln in hits[:3]:
    print("        🌰 %s" % ln.strip()[:58])
