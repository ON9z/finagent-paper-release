# 因子进化周度节奏（三件套「空转」修复）

## 一句话结论

factor_researcher / param_tuner / constraint_judge 三件套「空转」的根因**不是没跑、也不是没接线**，
而是**作用对象不存在**：32 原子因子里 live=0、observing=5、wired=2（非截面信号）、dead=27，且 OOS
仅 ~1 个月。给它们一个正确的每周动作 + 明确的作用对象，比「更频繁地跑」有用得多。

## 空转根因（为什么看着空转）

| 工具 | 空转根因 | 正确动作 |
|---|---|---|
| `factor_researcher` | LLM 只能排列组合 32 个**已死**因子，A4 新颖性闸门会把重复/翻号/翻 horizon 全拦掉 → 没提案可批 | 先扩充 `factor_library` 的输入（新数据域/新维度），再 `--propose`，否则注定空转 |
| `param_tuner` | 在 27 个死因子上调参 = **放大器非发生器**（数学干预翻不了死因子，见 [[finagent-dead-factor-single-math]]） | 只在 `dt_inst_net` + 2 个 wired 配置上跑，出描述性 facet |
| `constraint_judge` | 六关审判需要 OOS 样本，当前 ~1 月不够判 → 永远 T0/OBSERVING | 预注册已知杠杆约束 → 累积 OOS → 满 2 月再 `promote` |

## 周度节奏表

| 动作 | 何时 | 命令 | 怎么做 / 看什么 |
|---|---|---|---|
| **假阴性周度复验**（盲区②） | 周六 09:00 **自动**（`weekend_pipeline` 已接） | `python -m scripts._spike_dead_symmetry` | 看 `docs/dead-factor-regime-symmetry.md` 顶部「周度变化」段，重点盯「⚠️ 假阴性浮现」（死结论被单 regime 推翻） |
| **LLM 提假设** | 周六/日 **手动** | `python -m src.agent.factor_researcher --propose N` → `--report` → 逐条 `--approve/--reject/--dead <id>` | 先扩输入再 propose；报告里 `NARROW` 候选单独走子集宇宙验证（窄通道，见下） |
| **自动调参** | 周六/日 **手动**（重活，前台跑） | `python scripts/run_param_tuner.py --factors dt_inst_net` | 读 `docs/param-tuner-report.md` 的描述性 facet（波动率/回撤分桶），把复现杠杆（如 ma_filter 0.511）转成 constraint 预注册 |
| **六关审判** | 每周 **手动**；OOS≥2 月时 `promote` | `python -m src.agent.constraint_judge list` / `status` | 看试验注册中心 + 状态登记簿 + 审批日志到期；不满 2 月 = 只看不动 |

一键跑完 2/3/4 三件 report-only 动作：`python scripts/run_factor_evolution_weekly.py`
（约 30-60 分钟，重活在 symmetry + param_tuner；`--skip-symmetry` / `--skip-tune` 可跳过）。

## 窄通道（NARROW）候选的处置

`factor_backtester._verdict()` 现支持三值判决：`PASS` / `NARROW` / `FAIL`。`NARROW` = 覆盖 5%~20%
但覆盖子集无偏、容量够、其余闸门全过 —— alpha 仅在覆盖子集内成立，**不可外推全市场**。
处置：**不自动接线**（observe-first），登记为 `observing` 并注明「窄通道」，在子集宇宙内独立验证 +
独立容量账本 + 高换手预算。`dt_inst_net` 覆盖 3.7% < 5% 下界，仍判 `FAIL`（窄通道不复活 regime 顺风因子）。

## 诚实边界（不做的事）

- **因子不成长是结论不是故障**：当前无结构性截面 alpha（见 [[finagent-regime-dependence-verdict]]）。
  三件套的价值 = 持续搜索 + 把 NARROW/regime 候选沉淀成可审判的约束，不是立刻产出 live 因子。
- **暂缓**：环境轴扩风格/拥挤/流动性/制度（分类即封死，单独一轮）；OOS 加速（不做伪样本，等自然累积）。
- **不自动 promote/approve**：所有状态迁移仍是手工 CLI，人审半自动是铁律。
