# -*- coding: utf-8 -*-
"""把 team-lead 的逐条判决落进本文件（只追加），并给 46 子集分解。"""
from __future__ import annotations

import pathlib

PROG = pathlib.Path(r"C:/Users/<USER>/finagent/docs/anchor/closure-20261102/PROGRESS.md")

block = """
---

## 01:47 · 六条「可收口」全部被逐条判回（team-lead 裁决）

**结论：今晚可收口 = 0 条。** 我 01:44 那张表的 6 条全部改桶；⛔ 我没有翻任何首标记、⛔ 没有动账本。

| id | 我 01:44 的判 | 判回的理由（team-lead） | 新桶 |
|---|---|---|---|
| **106** | 可收口 | 真触发条件 = `exec_positions` 出现 920xxx **持仓**（今天 0 行）；`daily_basic_monthly` 那 12,670 行是**旧条件**、今天早就满足 ⇒ **0 行 = 触发未发生，⛔ 不是条件满足**（准则 20） | 需未来事件 |
| **27** | 可收口 | 本条标题是「教训未沉淀（长跑脚本应写代码签名）」；键集相等是**另一件事**。我 01:30 段自己写过「子项 B（实施签名）= ⛔ 归用户点名」⇒ 结论与自己的记录互斥，以记录为准 | 需用户点名 |
| **A153** | 可收口 | 9/6/3 是在**复述前提**（probe 与 full 差 6 键），不是消除它；残余动作「probe 降级为连通性检查」已记归 team-lead | 需 team-lead |
| **52** | 可收口 | 判据要证的是**代码里没有过期机制**（代码属性），我量的是 `pending_orders 未终结 = 0`（数据）；0 行是 `FAST_TRACK_READ_ONLY=True` 挡出来的 | 判据对象错，重立 |
| **A139** | 可收口 | 我自己报的那 29 件 `kind=None` 盲区，正是同一缺陷的另一半 ⇒ **盲区在，不能宣布覆盖面** | 判据需扩到 `None` |
| **A143** | 可收口（待确认域） | 域已给；按新定义重跑后**不是 0**（见下） | 仍待满足（1 件） |

### A143 按新定义的重跑（只读，正控/负控都跑了）

- 域内文件 **3,338** 个（`docs/audit-*` + `docs/anchor/handoff/*` + 账本 + 论文/草稿类 docs 件）。
- 句子级机械命中 **14** ⇒ 同句不带 margin/σ 的 **10** ⇒ 逐条人读剔除「判据句自身 / 表格列名 / 否定句 / 引文 / 触发条件」后，**剩 1 件**：

> `docs/anchor/handoff/002424.md` 第 1 行：「K-906 聚类单位全扫描：判决有**成立域** —— 域内 **4/4 过门**且严格单调，域外**统计量本身失效**」

⚠ 这一句带「成立域」限定、并写明域外失效，**形状上更像正确写法**；但它同句**没有 margin/σ** ⇒ 按判据字面**算 1 件不达标**。⛔ 我不替你判它算不算「『过』式稳健表述」。
正控：合成句「K-906 过 —— 判决成立」⇒ 判不达标 True；负控：「K-906 过（margin +0.14σ）」⇒ 判达标 True。

### 两个分母都报（准则 29）

| 分母 | 口径 | 可收口 | 仍待满足 | 合计 |
|---|---|---:|---:|---:|
| **46** | 已挂起 **且本线 append 过**，**不含 A131**（A131 在 v1 表生成后才 append） | **0** | **46** | 46 ✓ |
| **56** | 全量已挂起（47 本线 + 9 无 append 格内） | **0** | **56** | 56 ✓ |

⚠ 46 子集里落进过我 6 条名单的只有 **A139 / A143** 两条（其余 4 条 106/27/A153/52 本就是无 append 的格内项）⇒ A139 判回、A143 仍 1 件 ⇒ **46 子集可收口 = 0**。

### 状态

本笔：⛔ 未写库、⛔ 未改代码、⛔ 未 commit、⛔ 未翻首标记、⛔ 未开始收口；等 team-lead 指令。
"""

before = PROG.stat().st_size
raw = block.encode("utf-8")
with open(PROG, "a", encoding="utf-8") as f:
    f.write(block)
after = PROG.stat().st_size
print("DELTA", after - before, "EXPECT", len(raw) + block.count("\n"),
      "EQUAL", after - before == len(raw) + block.count("\n"))
print("ONCE", PROG.read_text(encoding="utf-8").count(block.strip()[:80]))
