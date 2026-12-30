# 预注册 v3：A 股 LLM 多智能体编排实验（稀疏 pilot）

> 本文件在 v3 运行前冻结；`scripts/thesis/analyze.py` 必须校验其哈希。
> 冻结日期：2026-12-10。
>
> **与 v2 的关系（必须披露）**：v2 实际使用的是 2026-12-03–12-09 与
> 2026-05-25–05-29 的 5 天便利样本，不符合 2026-12-09 冻结的窗口；
> v2 只作探索性记录，不作为论文结论。v3 按下面的窗口重跑。
> holdout 在 v1/v2 已开过两次；v3 的 holdout 只在 dev/test 冻结后开一次。

## 研究问题

1. 在相同 PIT 任务上，分阶段四角色闭环（信息提取 → 候选生成 → 约束校验 →
   反馈修正）是否比单 Agent、无约束 LLM 有更高的最终通过率与更低的
   约束违反率？
2. 去掉约束校验、去掉反馈、把四角色压平成一次调用，分别损失多少？
3. 系统成本（调用/token/延迟）是否可接受？

## 数据与切分（稀疏 pilot）

- 数据：`<EXCLUDED_DATA_ROOT>/database/market_data.db`，只读；A 股日线。
- 股票池：前一交易日成交额 top 10；不使用当日收盘/当日全天量额。
- 候选价：当日 open（09:30 已知），缺失回退 pre_close。
- 决策时间：10:00（连续竞价内）。
- Dev：2024-01-01–2025-06-30，每 30 个交易日取 1 天 × 10 只。
- Test：2025-07-01–2026-06-30，每 30 个交易日取 1 天 × 10 只。
- Holdout：2026-07-01–2026-11-30，每 30 个交易日取 1 天 × 10 只；
  dev/test 出表后只开一次。
- **范围声明**：这是预注册窗口上的**稀疏 pilot**（每 30 个交易日 1 天），
  不是原计划的 5 日步长全量确认性实验；论文必须按 pilot 表述。

## 臂（结构差异，不是只改 prompt 文案）

| arm | stages | validate | feedback | 说明 |
|---|---|---|---|---|
| quant_only | none | yes | no | 规则候选，不作 LLM；系统参照 |
| multi_agent | staged | yes | yes | 提取 LLM + 生成 LLM + 校验闸 + 最多 2 次反馈 |
| single_agent | single | yes | no | 单次 LLM + 自检提示，校验闸；不重试 |
| unconstrained | direct | no | no | 单次直接给单，无校验闸；违规只测量 |
| no_constraint | staged | no | no | 与 multi 同两级调用，去掉校验闸 |
| no_feedback | staged | yes | no | 与 multi 同两级调用 + 校验闸，不重试 |
| flat | flat | yes | no | 四角色压平为一次调用，无层次/无重试 |

- `flat` vs `single_agent` 都只调用一次，差异仅在角色框架（四角色平铺 vs
  单 Agent 自检）；论文必须说明这一对只隔离“角色分解”，不隔离调用图。
- 所有臂用同一个确定性校验器；`validate=no` 的臂仍记录 violation。

## 主要指标

- `completion_rate`：`valid=True`（零违反）/任务数；所有臂同一定义。
- `accepted_rate`：臂自身闸门接受/任务数（无约束臂可高于 completion）。
- `accepted_invalid_rate`：被接受但零违反不成立的任务比例。
- `violation_events_per_task`：violation 实例/任务（不是“违规任务比例”）。
- `iterations_*`：均值/中位/触顶率。
- `calls_per_task`、tokens、latency：系统成本。
- 辅助：有效订单率、弃权率；收益类不作主指标。

## 停止条件

- v3 pilot 总成本上限 ¥50；到 80% 即停并记录未完成，不删臂。
- `multi_agent` 的 invalid_task_rate > 0.30 或任一臂 crash > 5% ⇒ 立即停该
  split 并报告；基线的违反率不触发停止（它们是待比较对象）。
- 预注册哈希不一致 ⇒ `analyze.py` 拒绝出表。
- 实验期间 beta 事故 ⇒ 立即暂停。
- 所有臂必须覆盖同一 task_id 集；缺臂/重复/任务集不一致 ⇒ 拒绝出表。

## 已知未覆盖项（论文必须写）

- ST 状态没有 PIT 历史：`stocks.is_st` 是当前值，不能回填；实验记
  `st_source="unknown"`，ST 规则只由单测覆盖，不计入实验触发。
- 主实验候选均为 BUY、无持仓，T+1 卖出规则不在主实验中触发；
  T+1 由单测与纸面仿真覆盖。
- 停牌用前一交易日 volume=0 判定；当日 open=0 回退 pre_close 的情形
  在本数据窗口中未单独统计。
- 决策时间固定 10:00，非交易时段/集合竞价规则只由单测覆盖。
