# -*- coding: utf-8 -*-
"""就地修 PROGRESS.md 的四处表述缺陷（team-lead 2026-11-02 01:52 指令）。

先备份，再改，改完逐项断言；⛔ 不动账本。
⚠ 本轮修正上一版脚本的两处：① 嵌套行真数是 20（不是 19 —— 19 只数了带冒号的变体，
   漏了 A38 那行「可复制短句（原文出处于本格上方）」）；② 只改 v2 表内的行，
   不碰 01:46 订正块里那句引用。
"""
from __future__ import annotations

import pathlib
import shutil

DIR = pathlib.Path(r"C:/Users/<USER>/finagent/docs/anchor/closure-20261102")
P = DIR / "PROGRESS.md"
BAK = DIR / "_tmp" / "PROGRESS.bak-0152.md"
if not BAK.exists():
    shutil.copyfile(P, BAK)
before_bytes = P.stat().st_size
src = P.read_text(encoding="utf-8")
L = src.split("\n")

assert L[193].startswith("- 本表覆盖：本线三段式 67 条"), L[193][:60]
assert "格内自带 0 条" in L[193]
n_label = sum(1 for l in L if "| 格内自带（三段齐） |" in l)
hdr = [i for i, l in enumerate(L) if l.startswith("| # | id | 桶 |")]
assert n_label == 10 and len(hdr) == 3 and L[hdr[2]].startswith("| # | id | 桶 | 三标签 |")

# v2 表范围
v2s = hdr[2] + 2
v2e = v2s
while v2e < len(L) and L[v2e].startswith("|"):
    v2e += 1
n_nest = sum(1 for l in L[v2s:v2e] if "可复制短句「可复制短句" in l)
assert n_nest == 20, n_nest
print("v2 表行", v2s + 1, "-", v2e, "· 表内嵌套行", n_nest)

# 1) 行 194
L[193] = L[193].replace("格内自带 0 条", "格内自带 10 条")

# 2) v1 那 10 行
for i, l in enumerate(L):
    if "| 格内自带（三段齐） |" in l:
        L[i] = l.replace("| 格内自带（三段齐） |",
                         "| 格内自带（语义三句齐 · ⛔ 无字面标签） |")

# 3) v2 表头
L[hdr[2]] = L[hdr[2]].replace("| 三标签 |", "| 语义三句（关键词） |")

# 4) v2 表内的重复嵌套
fixed = 0
for i in range(v2s, v2e):
    l = L[i]
    if "可复制短句「可复制短句" not in l:
        continue
    new = l.replace("可复制短句「可复制短句", "可复制短句", 1)
    cell = new.rsplit(" |", 1)[0]
    if cell.count("「") < cell.count("」"):
        k = new.rfind("」")
        new = new[:k] + new[k + 1:]
    L[i] = new
    fixed += 1

# 5) 01:46 块里那个 19 也是错的（只数了带冒号的变体）⇒ 改成 20
for i, l in enumerate(L):
    if "依据列有 **19** 行写成" in l:
        L[i] = l.replace("依据列有 **19** 行写成",
                         "依据列有 **20** 行写成（⚠ 原写 19 只数了带冒号的变体，漏了 A38 那行）")

P.write_text("\n".join(L), encoding="utf-8")

AL = P.read_text(encoding="utf-8").split("\n")
print("FIXED_NEST", fixed)
print("剩余重复（表内）", sum(1 for l in AL[v2s:v2e] if "可复制短句「可复制短句" in l))
print("行194 =", AL[193])
print("v1 10 行新标 =", sum(1 for l in AL if "格内自带（语义三句齐 · ⛔ 无字面标签）" in l))
print("v2 表头 =", AL[hdr[2]][:64])
print("01:46 那句 =", [l for l in AL if "依据列有" in l][0][:90])

for hi in hdr:
    j = hi + 2
    rows = []
    while j < len(AL) and AL[j].startswith("|"):
        rows.append(AL[j])
        j += 1
    widths = {r.count("|") for r in rows}
    print(f"表@{hi+1}: 行数={len(rows)} 分栏一致={len(widths)==1} widths={widths}")
print("BYTES", before_bytes, "->", P.stat().st_size, "· BAK", BAK.stat().st_size)
