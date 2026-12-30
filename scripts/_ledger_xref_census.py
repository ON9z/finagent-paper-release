# -*- coding: utf-8 -*-
"""**跨行引用普查**：账本里哪些行【引了别人、而别人没引回来】。

## 为什么（⚠ 2026-09-29 夜，两例实测）
⭐ 我连着撞到**两次**单向引用：
- `121` 引了 `O2`（=`38`）并写明「**两条应同批裁**」⚠ 而 `O2` 那行**不知道 `121`**
- `60` 引了 `A24` 并写明「**两条不要各判各的**」⚠ 而 `A24` 那行**没引 `60`**
⚠ **共同代价**：⭐ **裁决者顺着【被引的那一侧】读过去时，看不到【引它的那一侧】**

## ⚠⚠ 两条本仓性质的实测（⛔ 不看这两条，本脚本会报「0」而看起来像好消息）
⭐ **① `parse()` 会【剥掉反引号】** —— 实测 `121` 的格子含 `O2` 但**含 `` `O2` `` = False**、
  **反引号总数 = 0** ⇒ ⛔ **按反引号匹配【必须读原始文件】**，⛔ 不能用 `parse()` 的输出 ✓
  （⚠ 同族：本仓记过「同一文件 2580 与 2521 **都对**，差 = **哪个读 API**」✓）
⭐ **② 编号在各节各自编号**（`1`/`2`/`3` 各节都有）⇒ ⛔ **裸数字匹配必然假阳性** ✓
⇒ ⭐ **本脚本读【原始 .md】，只认【反引号包裹的 id】** ✓

⚠ 只读；⛔ 不改账本。
"""
from __future__ import annotations

import collections
import pathlib
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parent.parent
LEDGER = "docs/backlog-master-20260917.md"
ID_IN_TICK = re.compile(r"`(\#?\d{1,3}|[A-Z]{1,2}\d{1,3})`")
ROW_RE = re.compile(r"^\|\s*\*{0,2}([A-Z]{0,2}#?\d{1,3})\*{0,2}\s*\|(.*)$")

txt = (ROOT / LEDGER).read_text(encoding="utf-8")
rows = []
for l in txt.split("\n"):
    mm = ROW_RE.match(l)
    if mm:
        rows.append((mm.group(1).strip(), l))
print("  ⭐ 账本行（原始 .md 里带 id 的表行）= %d" % len(rows))
print("  ⭐ 原始文件里的反引号 id 总数 = %d" % len(ID_IN_TICK.findall(txt)))
print()
by_id = collections.defaultdict(int)
for i, _ in rows:
    by_id[i] += 1
cites = collections.defaultdict(set)
for i, line in rows:
    for t in set(ID_IN_TICK.findall(line)):
        if t != i:
            cites[i].add(t)
print("  ⭐ 有过跨行引用（反引号 id）的行 = %d" % len([k for k, v in cites.items() if v]))
print()
oneway = []
for a, targets in cites.items():
    for b in targets:
        if b not in by_id:
            continue
        if a not in cites.get(b, set()):
            oneway.append((a, b))
print("  ⭐⭐ 单向对（A 引了 B，而 B 没引 A）= %d" % len(oneway))
cnt = collections.Counter(a for a, b in oneway)
for a, n in cnt.most_common(15):
    ex = [b for x, b in oneway if x == a][:6]
    print("     %-8s 引了 %2d 个【没引回来】的： %s" % (a, n, ", ".join(ex)))
print()
print("  ⚠ 诚实边界（照实）：")
print("     · 只认【反引号 id】⇒ ⛔ 漏掉「按名字引用」的那些（🌰 「见上文那条」）")
print("     · ⚠ 单向 ⇏ 一定有病 —— 很多引用是【单向且合理】的（🌰 结论行引证据行）")
print("     · ⭐ 它给的是【候选面】，判「哪几对该互引」仍需人读 ✓")
