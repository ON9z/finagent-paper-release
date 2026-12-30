# 账本收口 · B 片（2026-11-01）

口径：`python -X utf8 scripts/backlog_status.py`（python = 3.14.6）。
编辑前 **622 项 / 已收口 409 / 未收口 81 / 第三态 132** → 编辑后 **622 / 410 / 80 / 132**。

⚠ **410 不是「多做完了 1 件」**：`_is_done` 把 `🧊`(not_todo) 也算进 done。本笔把 `#352` 从 `开` 改成 `🧊 并入指针`，它进了 done 桶，但**不是 ✅**（并入 ≠ 已做完）。

## B 组 4 条

| ID | 结论 | 证据（可复跑） |
|---|---|---|
| **A86** | 早已 ✅，**本笔未动** | 取该行末格问 `backlog_status` ⇒ `lead='✅' state=done`（line 287） |
| **W42** | 早已 ✅，**本笔未动** | 同上 ⇒ `lead='✅' state=done`（line 4789） |
| **A153** | **不可闭**，保留 `⏳` | `ast` 读 `scripts/mc4_qlora_train.py` 的 `CONFIGS` ⇒ probe/full 各 **9 键 / 6 不同**（r·alpha·dropout·seq·lr·epochs），probe 降级**未实现**；格内逐字「代码修复归 team-lead（已认领）」 |
| **#352** | **改成并入指针（⛔ 不是 ✅）** | `scripts/_ledger_edit.py update-cell --row "<该行前缀>" --apply --allow-status-flip` ⇒ **rc=0**；现 `lead='🧊'`，格首逐字「本对象已并入 `W42`，裁决见 `W42`」，原格全文一字未删 |

## C 组：93 条 open 里机器可判的，**0 条**同时满足「判据明确 + 证据现成 + 无『不闭』声明」

筛法（可复跑）：`parse()` 取 `_state_of=='open'` ⇒ **93 条**（81 按状态列 + 12 条无状态格行按旧判据仍 open）；剔除格内含「不闭 / 归用户 / 待裁 / 等用户 / 不许 close / 不收口 / MECH_FROZEN / 冻结」的 ⇒ 剩 **11 条**；11 条逐条读完，可闭 **0**。
5 条最近的候选与卡点（**引格内原文**）：

| 候选 | 我核了什么 | 卡点（逐字） |
|---|---|---|
| **A153** | CONFIGS 9 键 / 6 差异 | 「代码修复归 team-lead（已认领）」 |
| **A154** | `grep -rn "68\.9"` ⇒ **72** 命中，均不在本条域 | 「剩下的那一半不是措辞问题」（判据不稳定） |
| **#60** | `gh auth status` ⇒ **rc=1**，「not logged into any GitHub hosts」 | 需人工登录，⛔ 不是我做的动作 |
| **W9** | 处方 = DROP 一列 = **改 schema** | 「按红线归用户逐字点名」 |
| **27** | 修法 = 改 `src/agent/scheduler.py` | 「⛔ 不编辑正在运行的脚本」＋「归用户点名」 |

⚠ **结构性发现（不是判决）**：93 条 open 里 **12 条**（A140·A141·A146·A148·A149·A158·A159·A161·A137·A114·127·106）的剩余义务逐字是「**未上任何自动通路**」。在现行「⛔ 不新增守卫 / 钩子 / 告警 / 自动动作」纪律下，这批**结构上关不掉**。

## 待裁（一个字都别动，请裁）

1. 并入行要不要一律出 open 分母？现在 `#352` 靠改首标记为 🧊 才出；`A53`（另一条并入指针）仍是 🚧、仍在 open 里 ⇒ 同类两种处理。
   裁句：`请裁：已并入其它条目的行一律改 🧊 并出 open 分母；A53 照此办。`
2. D1 并报批要不要解冻「自动通路」？不解冻它们永远不会闭。
   裁句：`请裁：D1 并报批的 8 条允许落一条只读并报脚本（⛔ 不入钩子），解冻范围仅此。`
3. `🧊` 会被统计进「已收口」桶（409→410）。接受还是另立「已并入」桶？
   裁句：`请裁：接受 🧊 计入 done（410 含 1 条并入指针），不另立桶。`

## 我没动哪些、为什么

- **A86 / W42**：已是 ✅（今天 17:29 复核），重写 = 覆盖别人的收口证据。
- **A153 / A154**：剩余是**代码 / 主会话**的活，⛔ 不是记账能收的。
- **其余 88 条 open**：格内自己写着「不闭 / 归用户 / 待裁 / MECH_FROZEN / 需写生产库 / 编辑运行中脚本」，按约束 5–7 一律不动。
- 未提交 git；未碰 `evals/frozen/`、未碰生产库、未碰期货、未发 API、未加任何守卫/钩子。

## 6 道账本闸（改完当场跑 · Python **3.11** `…\Programs\Python\Python311\python.exe`）

| # | 闸 | rc | 末行原文 |
|---|---|---|---|
| G1 | `tests/test_ledger_cell_counts.py` | **0** | `8 passed in 0.37s` |
| G2 | `tests/test_no_wrongly_closed_items.py` | **0** | `7 passed in 3.75s` |
| G3 | `tests/test_closed_rows_have_evidence.py` | **0** | `6 passed in 1.17s` |
| G4 | `tests/test_ledger_status_marks_are_ambiguous.py` | **0** | `4 passed in 0.86s` |
| G5 | `tests/test_backlog_no_duplicate_ids_within_section.py` | **0** | `2 passed in 0.50s` |
| G6 | `tests/test_backlog_uid_is_unique.py` | **0** | `4 passed in 0.73s` |

合计 **31 passed / 6 闸全绿**（逐条单独跑，rc 各自取自完整跑完，未经管道）。
