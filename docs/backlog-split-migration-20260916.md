# 三段切分迁移 — backlog（2026-09-16）

三段切分 `train(50%)/tune(20%)/validate(30%)` 已落地（单一事实源在 `factor_backtester.SPLIT_TRAIN/SPLIT_TUNE`）。
本文件记录迁移后**未收口的诚实标注**，不在对话里留（对话会忘）。

## 三项诚实标注（P1，重验后必须写回）

### 1. tune 段 PBO 选参跳过
- **现状**：最小版本只做「扫参不碰验证段」，没做「在 tune 段选抗过拟合参数」。
- **何时补**：PBO 选参需在 tune 段（50%~70%）算 PBO，从扫参结果里选抗过拟合参数，而非取全局最优。
- **补的条件**：param_tuner 扫参产出 `per_factor[f]["tuned"]` 后，加一步「tune 段 PBO 筛选」。

### 2. 历史 metrics 快照未刷新（0.6 口径）
- **现状**：`factor_registry`/`factor_hypotheses` 里已存的 `test` 指标是 0.6 split（test=后40%）算的旧快照。
- **口径标注**：**28 dead 的 DEAD_EVIDENCE 是 0.6 split 口径**（见 `factor_registry.DEAD_SPLIT_NOTE`）。
- **何时刷新**：P2 定向抽查重跑后，翻号者单独进人审；不自动批量刷新（避免把旧证据悄悄改成新口径）。

### 3. tracker IS/OOS 独立（交叉引用 D7-1）
- **现状**：`factor_pnl_tracker` 的 IS/OOS 是独立的 freeze 切分点（#155），与三段切分**不是一回事**。
- **关系**：观察层漂移检测的 freeze 语义 ≠ 回测的时间切分。别混。
- **D7-1**：freeze 切分点语义随 rebuild 漂移的问题，单独处理（见 `finagent-tracker-oos-tail-qfq` 记忆）。

## 边缘死定向抽查判据（写死，P2 用）

筛「卡阈值因子」的判据（**中性注记口径，非方向保留口径**）：

```
边缘死候选 = 任一满足:
  |test 超额 per horizon| ∈ [0, 0.5%]     # 正负边界, 符号不稳
  |test NW-t|           ∈ [1.5, 2.5]      # 接近显著门槛(|t|>=2)
```

从 DEAD_EVIDENCE 半结构化粗筛出的候选（P2 定向重跑 0.7 split）：
- `pe_ttm`（test -0.34%, t=-2.1）
- `pb`（test -0.31%, t=-2.1）
- `rating_upgrade`（h5 t=1.04）
- `debt_to_asset`（做多低杠杆 +0.1%）
- `sector_rel_ret`（单调负 -0.69%）

**PBO 不用于筛，用于「翻号后否决」**：重跑后若翻号但 PBO>0.8 → 不复活，进人审（翻号是噪声的概率高）。

## 重验结果（09-16 已跑，0 翻号）

`scripts/reverify_split_0.7.py` 重跑 10 因子 h=20（0.7 split, test=后 30%）。**结论：0/10 翻号，0/10 复活。**

### 5 observing（观察层，全 FAIL 无升级）

| 因子 | test超额 | NW t | net超额 | net t | 判决 |
|---|---|---|---|---|---|
| dt_inst_net | +0.846% | 1.83 | +0.695% | 1.5 | FAIL |
| size | +2.288% | **2.41** | +1.815% | 1.92 | FAIL（raw 显著, net 不显著=β）|
| analyst_upside | +0.947% | **2.1** | +0.635% | 1.41 | FAIL（raw 显著, net 不显著=β）|
| insider_net | +0.196% | 0.49 | -0.061% | -0.15 | FAIL（完全死, PBO=1.0）|
| smart_analyst | +0.820% | 1.86 | +0.676% | 1.54 | FAIL |

### 5 边缘死候选（全 dead_hold 无翻号）

| 因子 | 旧 0.6 test | 新 0.7 test | NW t | 判定 |
|---|---|---|---|---|
| pe_ttm | -0.34% t=-2.1 | -0.008% | -0.01 | dead_hold（负→≈0）|
| pb | -0.31% t=-2.1 | -0.036% | -0.07 | dead_hold（负→≈0）|
| rating_upgrade | -0.51% t=-3.06 | +1.031% | 1.03 | dead_hold（翻正但不显著）|
| debt_to_asset | +0.1% | +0.100% | 0.51 | dead_hold（≈0, net 转负）|
| sector_rel_ret | -0.69% | **-1.232%** | **-2.63** | dead_hold（负更强, net t=-2.97）|

### 三个关键洞察

1. **size/analyst_upside 的 raw 显著但 net 不显著**（raw t≥2, net t<2）：超额被成本吃掉，β 非 α。
   印证 [[finagent-size-survivorship-bias]] + [[finagent-analyst-upside-coverage]]。
2. **sector_rel_ret 负 alpha 在 0.7 split 更强**（-1.232% vs -0.69%, net t=-2.97）："做多板块内胜者"
   是稳定反向信号，非切分伪影。
3. **pe_ttm/pb 的负超额从显著负衰减到 ≈0**（-0.34%→-0.008%）："价值=小市值马甲"的负超额主要在
   0.6 切分的更早 test 窗口（40%~70%），最后 30% 窗口价值因子不再跑输（市场风格变化）。

### 对三项诚实标注 #2 的更新

`factor_registry.DEAD_SPLIT_NOTE` 已从"0.7 split 精度未重验"更新为"已重验 09-16, 10 因子全 FAIL
0 翻号, 边缘死维持"。**不自动批量刷新 28 dead 的 DEAD_EVIDENCE 数字**（仍标 0.6 口径），只追加
"0.7 split 定向抽查已跑, 0 翻号"这个注记，避免把旧证据悄悄改成新口径。

## 其他待办（P1/P2）

- **val_start_roll 范围重设**（P1 ✅ 已完成 09-16）：`constraint_robustness.py:97` 已重设为 `0.50~0.80` 围绕 0.7。
- **三段切分 × 因子工厂冲突**（P1 ✅ 决策定案 09-16）：**无结构冲突**。
  - `factor_generator`：本就隔离（单向生成，不喂任何回测统计）。
  - `factor_researcher`：**有泄漏**（`_past_results_text` 把 test 段超额/IC/t 喂回 LLM + `build_prompt` 研究纪律
    按 test 超额引导回避/探索 → 间接 fit validate 段 = 伪 OOS）。已修复：只喂 train 段（前 70%），validate 段
    只给人审/约束审判看。
  - tune 段 PBO 选参：保持 skip（诚实标注 #1）。LLM 提议用 train+tune（前 70%）与 param_tuner 扫参段同属
    「拟合段」，口径一致，不构成冲突。
- **daily-check 触发频率/责任人**（P0④）：7c 手动 skill → cron 每日（FinAgent 非 git，无 pre-commit）。
- **data_source_registry 告警接自动调度**（P0）：`scripts/data_source_registry.py` 已写，待接 cron/daily-check。
