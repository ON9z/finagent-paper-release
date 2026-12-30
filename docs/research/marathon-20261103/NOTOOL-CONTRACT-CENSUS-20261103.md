# 「不调用工具时输出什么」这条出口契约 —— 全仓覆盖率（2026-11-03）

> 生成器 `logs/tmp/_mc4/_z89_notool_contract_census_20261103.py`（零 API · 零 GPU · 只读）。
> ⚠ **本件第一版用错了分母，已改**，见 §4。

## 0 · 规矩是谁定的

`evals/run.py:281-283`：只有带 `no_tool_contract` 的任务，prompt 末尾才多一行
`若这条请求不需要调用任何工具，直接输出 {"tool": null}`。
`evals/_gen_exam_v6.py:657-660` 把适用范围写成了断言：**所有 `tool_call` 题都带；非 `tool_call` 题都不带**。

⇒ ⭐ 危害只有一个判据：**一道 `no_tool` 题，题面里有没有这条出口？**
没有 ⇒ 它测的是「模型能不能猜中我们内部的哨兵值 `null`」，⛔ 不是「它判不判得出该不该调工具」。

## 1 · 逐池

| 池 | 文件 | 行数 | `tool_call` | 带键 | 合规率 | `no_tool` 题 | **缺契约** |
|---|---|---:|---:|---:|---:|---:|---:|
| `mc4_contract_v2` | `confirm_tasks.jsonl` | 288 | 132 | 0 | 0% | 9 | **9** |
| `mc4_contract_v3` | `confirm_tasks.jsonl` | 288 | 75 | 0 | 0% | 5 | **5** |
| `mc4_contract_v4` | `confirm_tasks.jsonl` | 288 | 75 | 0 | 0% | 5 | **5** |
| `mc4_contract_v5` | `confirm_tasks.jsonl` | 288 | 75 | 0 | 0% | 5 | **5** |
| `mc4_contract_v6` | `confirm_tasks.jsonl` | 288 | 75 | 0 | 0% | 5 | **5** |
| `mc4_contract_v7` | `confirm_tasks.jsonl` | 288 | 75 | 0 | 0% | 5 | **5** |
| `mc4_corpus_ctrl800` | `tasks.jsonl` | 800 | 340 | 0 | 0% | 0 | **0** |
| `mc4_corpus_v1` | `tasks.jsonl` | 512 | 208 | 0 | 0% | 0 | **0** |
| `mc4_corpus_v2` | `tasks.jsonl` | 800 | 340 | 0 | 0% | 9 | **9** |
| `mc4_corpus_v3` | `tasks.jsonl` | 800 | 340 | 0 | 0% | 9 | **9** |
| `mc4_exam_v3` | `tasks.jsonl` | 390 | 240 | 60 | 25% | 30 | **0** |
| `mc4_exam_v4` | `tasks.jsonl` | 384 | 48 | 0 | 0% | 0 | **0** |
| `mc4_exam_v6` | `tasks.jsonl` | 144 | 56 | 56 | 100% | 12 | **0** |
| `mc4_exam_v7` | `tasks.jsonl` | 144 | 56 | 56 | 100% | 12 | **0** |
| `mc4_probe_v1` | `tasks.jsonl` | 32 | 8 | 0 | 0% | 0 | **0** |
| `mc4_v9_l3map_train` | `tasks.jsonl` | 211 | 211 | 0 | 0% | 0 | **0** |
| `tool_contract_v1` | `tasks.jsonl` | 203 | 53 | 53 | 100% | 5 | **0** |
| `tool_contract_v2` | `tasks.jsonl` | 203 | 53 | 53 | 100% | 5 | **0** |

## 2 · 结论

⭐ **全仓 52 道 `no_tool` 题缺出口契约**，分布在 **8** 个池/文件上：

- `mc4_contract_v2/confirm_tasks.jsonl`：9 道，skeleton=['sk2_tc_no_tool'] 
- `mc4_contract_v3/confirm_tasks.jsonl`：5 道，skeleton=['sk2_tc_no_tool'] 
- `mc4_contract_v4/confirm_tasks.jsonl`：5 道，skeleton=['sk2_tc_no_tool'] 
- `mc4_contract_v5/confirm_tasks.jsonl`：5 道，skeleton=['sk2_tc_no_tool'] 
- `mc4_contract_v6/confirm_tasks.jsonl`：5 道，skeleton=['sk2_tc_no_tool'] 
- `mc4_contract_v7/confirm_tasks.jsonl`：5 道，skeleton=['sk2_tc_no_tool'] 
- `mc4_corpus_v2/tasks.jsonl`：9 道，skeleton=['sk2_tc_no_tool'] （**语料**，不是评测池）
- `mc4_corpus_v3/tasks.jsonl`：9 道，skeleton=['sk2_tc_no_tool'] （**语料**，不是评测池）

⇒ 评测池 **6** 个 / 语料 **2** 个。

✅ **合规的池**（no_tool 题全都带出口）：
- `mc4_exam_v3`：30 道 no_tool 全带（skeleton=['xv3_boundary']）
- `mc4_exam_v6`：12 道 no_tool 全带（skeleton=['ex6_V11_scope']）
- `mc4_exam_v7`：12 道 no_tool 全带（skeleton=['ex6_V11_scope']）
- `tool_contract_v1`：5 道 no_tool 全带（skeleton=['None']）
- `tool_contract_v2`：5 道 no_tool 全带（skeleton=['None']）

## 3 · 一个必须写清楚的设计差异（⛔ 不是缺陷）

`mc4_exam_v3` 里带键的 60 道**全部**是 `xv3_boundary` skeleton，而那 60 道 = **30 道 no_tool + 30 道 must_call**（`_gen_exam_v3.py:560-568` 成对生成）。
⇒ 这是**成对对照设计**：同一个出口摆在两组题面前，看它判不判得出该不该调。✅ 不是泄漏。
⚠ 但它确实让 boundary 臂的 prompt 与同池其他 skeleton **不一样** ⇒ **跨 skeleton 比较精度时这一条必须声明**。

## 4 · ⚠⚠ 本件第一版的错（留着，⛔ 不删）

第一版把分母取成**每池总行数**，于是把 `mc4_exam_v3` 的 60/390 判成「中间态 = 泄漏」。
⛔ **错在两处**：① `tool_call` 只占 240 行，非 tool_call 题**本来就不该带**；② 我拿一个**自己推出来的「安全状态」三分法**去判，而没先读 `_gen_exam_v6.py` 那句断言。
⭐ 这正是 `work-style-unknown-bucket-*` 的同族：**判据的单位比事实的单位宽 ⇒ 只能出候选，不能出计数**（准则 29）。

## 5 · 本条**不改**任何冻结件

修法 = 给那 8 个池的 `no_tool` 题补 `no_tool_contract: true`，那是**改冻结件**（`evals/frozen/**`，B1 明令 ⛔ 不动）。⇒ 只登记为**待批**，判据就在这份文件里。

---
零 API · 零 GPU · 未写库 · 未改冻结件。
