# 分片报告：mech-fixes

> 队：session-bdd4595b
> 描述：Fix the four mechanism defects
> 分身文件：`agent-amech-fixes-fa4c3ed92ceb7ba4.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

四项机制修复 + 附带哨兵已完成，全部自证通过。

## 交付
`C:/Users/<USER>\finagent\docs\evidence-20260919-mech-fixes.md`（逐项 ①根因 ②patch ③自证原始输出 ④判据）
一条命令复跑全部自证：`python scripts/_selfproof_mech_fixes.py`（rc=0）

## 改动文件
`scripts/backlog_status.py` · `scripts/lessons_gate.py` · `scripts/checklist_gate.py` · `scripts/checklist_hook.py` · `scripts/check_pending.py` · `.githooks/pre-commit` · 新增 `scripts/freshness_sentinel.py`、`scripts/_selfproof_mech_fixes.py` · 测试 `tests/test_backlog_status_parser.py`、`tests/test_checklist_extractors.py`、`tests/test_lessons_gate_r_rules.py`、`tests/test_freshness_sentinel.py`

## 每项自证结果（坏版本是否真 FAIL）
| 项 | 坏版本 | 好版本 |
|---|---|---|
| ① | **4 项（漏 9）** | 13 项 = 独立重数的真相 |
| ② | **17 条（含 1 条「已被删除」）** | 13 条 = 事实源 |
| ③ | **7 failed / 19 passed**（重建修前脚本跑真测试文件） | 26 passed |
| ④ | **rc=1 COMMIT BLOCKED** | rc=0 静默 |
| ⑤ | **FAIL + rc=1** | rc=0 |

## 两个由自证当场抓出的、我自己犯的错
- ② 第一版改「跳过围栏内所有行」⇒ **13 条全丢**。原因：`R1-R13` 本身就在围栏里，对照表也在围栏里 —— **围栏不是判别式，章节才是**。若不自证就是「17 条」换成「0 条」。
- ④ 第一版守卫在沙箱里**静默 rc=0**（`_fcroot` 落成空串 ⇒ `[ -f ... ]` 为假 ⇒ 跳过）。已补 fail-loud 分支。

## 数字
**pytest 498 passed / 0 failed**（基线 460；我新增 36 例；498−36=462≠460，差额 2 例来自本会话其他 agent 的并行改动，我无法只凭自己的记录分离，如实标注）。
`audit_write_paths.py --no-save` 里我的文件 **0 命中**（哨兵确为 `mode=ro` 只读）。

## 需拍板
- **P1** ① 修完后 `A7/A8`（`✅已授权`）会被判「已完成」——建议改状态文案而非动 `DONE_MARKS`
- **P2** `doc_consistency_check.py` **当前 rc=1**，且是残余假阳性：`task-board.md:72/:97` 的 `全量 461 passed` 是**历史记录**。我**没跑 `--fix`**（改 461→498 是篡改历史）
- **P3** ⑤ 是否升级成阻断闸
- **P4** 是否新建 `work-style-*` 记忆（会连带改计数 29→30）

三项明确未做：⑤ 写库接线、① 的 `DONE_MARKS` 语义、任何 git 写（红线）。
