# -*- coding: utf-8 -*-
"""把合并表的复算结果追加进 PROGRESS（只追加）。"""
from __future__ import annotations

import pathlib

PROG = pathlib.Path(r"C:/Users/<USER>/finagent/docs/anchor/closure-20261102/PROGRESS.md")

block = """
---

## 01:48 · 合并表复核（我复算了，不是转述）

team-lead 落盘：`logs/tmp/_bucket_two_rulers_20261102.md`（生成器 `logs/tmp/_gen_two_rulers_20261102.py`）。我用**同一组正则**独立复算（只读）：**C 76/77 · L2 67/77 · L1 66/77 · 两尺不一致 9 条**（A109, A118, 27, 45, 52, 106, A153, W59, W29）—— 与落盘件逐项字符串核对**全部相符** ✓

### ⚠ 一处要改：负控的「已收口」分母含 120 条重叠

| 组 | 他文件里 | 复算后（互斥分组） |
|---|---:|---:|
| 已收口 | 55 / **533** = 10.3% | **50 / 413 = 12.1%** |
| 第三态 | 8 / 132 = 6.1% | 8 / 132 = 6.1% ✓ |
| 未收口 | 76 / 77 = 98.7% | 76 / 77 = 98.7% ✓ |

根因：`[it for it in items if it["done"]]` = **533**，而净已收口只有 **413** —— 差的那 **120** 条是**第三态里旧规则标成 done 的**（`done` 与第三态两组重叠）。这 120 条里 C 尺判齐 **5** 条 ⇒ 50 + 5 = 55，正好解释他那个数。
⇒ **结论不变**（10~12% vs 98.7%，C 尺不恒真）；改的只是分母与该组的纯度（准则：两组不是互斥时，比例不能直接比）。
"""

before = PROG.stat().st_size
raw = block.encode("utf-8")
with open(PROG, "a", encoding="utf-8") as f:
    f.write(block)
after = PROG.stat().st_size
print("DELTA", after - before, "EXPECT", len(raw) + block.count("\n"),
      "EQUAL", after - before == len(raw) + block.count("\n"))
