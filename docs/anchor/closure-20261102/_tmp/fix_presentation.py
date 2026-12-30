# -*- coding: utf-8 -*-
"""按 team-lead 对账结果，订正本文件四处表述缺陷。只追加，⛔ 不改旧行、⛔ 不动账本。"""
from __future__ import annotations

import pathlib

PROG = pathlib.Path(r"C:/Users/<USER>/finagent/docs/anchor/closure-20261102/PROGRESS.md")
t = PROG.read_text(encoding="utf-8")
L = t.splitlines()

# ---- 复算，⛔ 不转述 ----
rows = []
j = 197 + 2  # 表头在 197
while j <= len(L) and L[j - 1].startswith("|"):
    rows.append(L[j - 1])
    j += 1
cells = [r.strip("|").split("|")[2].strip() for r in rows]
n_b = cells.count("(b) 已挂起")
n_c = cells.count("(c) 上报用户")
n_self = cells.count("格内自带（三段齐）")
assert (n_b, n_c, n_self, len(rows)) == (46, 21, 10, 77), (n_b, n_c, n_self, len(rows))
nested = sum(1 for l in L if "可复制短句「可复制短句：" in l)

block = f"""
---

## 01:46 · 表述层订正（按 team-lead 对账；数据层与桶分布不动）

对账结论：**57/20 与 66/11 不矛盾**，是**两个对象、两把尺** —— 我 `gen_table_v2.py:96` 量的是**状态格**、用**语义关键词**；team-lead 先前量的是**整行**、用**字面三词**。以下四处是**表述**缺陷，桶分布（已挂起 57 · 上报 20 · UNBUCKETED 0 = 77）不变。

| # | 缺陷 | 复算/实测 | 正确写法 |
|---|---|---|---|
| a | 行 194 写「三段式 67 条 ＋ 格内自带 **0** 条 = 77」 | 表头在行 197 的 v1 表共 **77** 行 = **(b) {n_b} + (c) {n_c} + 格内自带 {n_self}** ⇒ 67 + 0 = 67 ≠ 77 | **67 + {n_self} = 77**；且同一张表行 200/202/218/229/231/232/240/243/256/267 明明就是那 10 行 ⇒「0 条」与表自相矛盾 |
| b | 「三标签」列写「齐」、依据写「前提/谁能解/判据 三句齐」 | 这里的「齐」是**语义关键词**判的（前提←依赖/卡点/要等 · 谁能解←待裁/归用户/主会话 · 判据←判据/可复跑）；**字面**口径只有 66/67（带/不带冒号） | 列名读作「**语义三句（关键词）**」，⛔ 不许读成「字面三标签齐」 |
| c | 依据列有 **{nested}** 行写成「可复制短句「可复制短句：「…」 | 生成器把外层模板与原文串**又套了一层** | 渲染缺陷，只影响可读性；⛔ 不改判据、不改桶 |
| d | v1 那 10 行标「格内自带（三段齐）」 | 字面口径下这 10 行的「谁能解」= **0** 次 | 改称「**语义三句齐 · ⛔ 无字面标签**」（10 行 = A109 / A20 / A118 / 27 / 45 / 52 / 106 / A131 / A153 / W59） |

### 关于 A131 为什么在那 10 行里

v1 表生成于 **01:29:43**，我的 A131 append 落于 **01:31** —— 是**时间差**，不是分类错。⇒ 这 10 行里的 A131 只反映生成时刻。

### 两把尺的负控（team-lead 的读数 · ⚠ 转述，我未复算）

同一把 C 尺：已收口 533 条 ⇒ 只有 55 条齐（10.3%）· 第三态 132 条 ⇒ 8 条（6.1%）· 未收口 77 条 ⇒ 76 条（98.7%）。⇒ 尺子**不恒真**。⚠ 这三个数是他给的，本笔**未复算**（准则 02），要引请引他的明细件。

### A20 的 `前提 = ` vs `前提：`（唯一差集成员）

team-lead 自报：A20 那格用的是等号不是冒号，所以它是「带冒号 66 / 不带 67」的唯一差集成员，而这条格式约定从没被写下来。
⇒ 本笔**不裁**：⛔ 我不往 A20 追加、不改它已落的字；先把它记为一条**已知的 1 行口径差**。要不要统一由用户/team-lead 定。

### 合并表

同意落：请 team-lead 落一份**并列两把尺**的合并表（建议 `logs/tmp/_bucket_two_rulers_20261102.md`），本线引用、⛔ 不复制进本文件（避免第二份真相源）。
"""

before = PROG.stat().st_size
raw = block.encode("utf-8")
with open(PROG, "a", encoding="utf-8") as f:
    f.write(block)
after = PROG.stat().st_size
print("DELTA", after - before, "EXPECT", len(raw) + block.count("\n"),
      "EQUAL", after - before == len(raw) + block.count("\n"))
print("RECHECK", n_b, n_c, n_self, len(rows), "NESTED", nested)
print("ONCE", PROG.read_text(encoding="utf-8").count(block.strip()[:120]))
