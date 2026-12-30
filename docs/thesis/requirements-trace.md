# 原文 7 项要求 → 论文/系统/实验对照

| 原文要求 | 论文位置 | 系统/证据 | 状态 |
|---|---|---|---|
| (1) 梳理编排架构、任务分解、约束执行；结合 DES/FSM/反馈 | 第 3 章 3.3–3.6 | `src/thesis/fsm.py`（已接线 `orchestrator`）、`orchestrator.py` | 完成（v3 复核） |
| (2) 四角色：信息提取/候选生成/约束校验/反馈调度；层次协作 | 第 3.6、第 4.2 | `src/thesis/orchestrator.py`、`feedback.py` | 完成 |
| (3) 生成—校验—反馈—修正；A 股硬约束形式化 | 第 3.4–3.5、第 4.1 | `constraints_adapter.py`、`hard_gates.py`、`constraints.py` | 完成 |
| (4) 原型：任务分解/调度/约束执行/异常/日志审计 | 第 6.1–6.5 | `data_view.py`、`fsm.py`、`analyze.py`、影子/纸面仿真 | 完成 |
| (5) 对比：多 Agent vs 单 Agent vs 无约束；四项指标 | 第 5.3–5.5 | v3 dev/test/holdout 三表（120/90/40 任务/臂） | 完成（稀疏 pilot；单 Agent 在 test/holdout 与 multi 同为 1.000） |
| (6) 消融：去约束/去反馈/去层次 | 第 5.7 | `no_constraint`/`no_feedback`/`flat`；`stages` 区分调用图 | 完成（`flat` vs `single` 只隔离角色框架；增益主要来自反馈修复） |
| (7) 设计原则与可迁移性 | 第 7 章 | FSM/反馈控制/系统边界 | 完成 |

## 数据与口径

- 数据：`<EXCLUDED_DATA_ROOT>/database/market_data.db`，只读。
- v3 决策时点：前一日 amount 选池；当日 open/pre_close 定价；前一日 volume
  做参与率；当日 volume=0 判停牌（只用“是否为零”，不用量级）；
  不使用当日 close/全天 amount/全天 volume。
- v1 因前视偏差作废；v2 未按预注册窗口（5 天便利样本），只作探索性记录。

## 产物

- 论文：`docs/thesis/FinAgent_thesis.docx` / `.md`
- 结果：`docs/thesis/devv3/`、`testv3/`、`holdoutv3/`；
  影子/纸面：`logs/thesis/sim/{shadow_audit,paper_sim}.json`
- 预注册：`docs/thesis/prereg.md`、`freeze-v3.md`
- 代码：`src/thesis/`、`scripts/run_thesis_experiments.py`、`scripts/thesis/analyze.py`
