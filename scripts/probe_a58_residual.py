# -*- coding: utf-8 -*-
"""probe_a58_residual.py —— `A58` 唯一活口的复跑判据（只读）。

为什么存在：`A58` 格内逐字写着它唯一的活口 ——
    「残留=本行与六行决定表的不相容断言需统一（以 #1 为准）」
2026-10-02 轮复核当场核为【已统一】。本探针把那次核实做成**可复跑的两条断言**，
免得下一轮又只能靠读叙述决定关不关。

两条断言（合取）：
  ① 六行决定表 #1（账本 `:81`）逐字含「选 B」**且**含「qwen2.5-3b」
  ② `A58` 本格 09-25 F 类追记逐字含「D1 前置已裁 B」（=「以 #1 为准」这个动作已照做）

两条都真 ⇒ `exit 0`；任一不真 ⇒ `exit 1`（⛔ 默认拒绝：没有「部分通过」这个出口）。
⚠ 只读：不写任何文件。⚠ 行号只作附注，取行按 id 走 `backlog_status._cells`。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import backlog_status as B  # noqa: E402

LEDGER = Path(__file__).resolve().parent.parent / "docs" / "backlog-master-20260917.md"
lines = LEDGER.read_text(encoding="utf-8", errors="replace").splitlines()

six_row = lines[80]  # 行 81 = 六行决定表 #1（行号只作附注）
cell = ""
for ln in lines:
    cells = B._cells(ln.rstrip())
    if cells and B._clean(cells[0]) == "A58":
        cell = ln
        break

a = ("选 B" in six_row) and ("qwen2.5-3b" in six_row)
b = "D1 前置已裁 B" in cell

print("A58 probe: [1] 六行决定表 #1(行81) 逐字含 选B 且含 qwen2.5-3b =", a)
print("A58 probe: [2] A58 本格 F 类追记 逐字含 D1 前置已裁 B        =", b)
print("A58 probe: 格长 =", len(cell))
print("A58 probe result =", "RESIDUAL-CLEARED(exit 0)" if (a and b) else "STILL-OPEN(exit 1)")
sys.exit(0 if (a and b) else 1)
