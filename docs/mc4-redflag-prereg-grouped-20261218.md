# 2.16 风险事件预测：Grouped 预注册（2026-12-18 13:4x）

> 本文件在 LLM/训练 confirmatory 运行**之前**写死；此前普通 74,547 行面板的指标因 D32 实体泄漏仅作 exploratory，不作证据。本预注册只使用 `_redflag_panel_grouped.jsonl`（company-grouped + 日期块不重叠）。

## 1. 任务
- 输入：as_of 可见的 `finance_pit` 最近可披露财报字段 + 过去365天历史重大风险公告统计；不输入未来公告/未来财报/当前快照。
- 输出：二值「未来180天内是否出现重大风险事件：是/否」+ 0–100置信度 + 2–4句依据（CoT 变体逐步骤：信息核对→风险信号→反证/不确定性→最终判断）。
- 重大风险事件定义（严格）：立案调查（investigation）、行政处罚/监管措施（penalty）、风险警示/退市（risk_warning/delisting 合并口径按 major 类别）、审计意见异常（audit_opinion）。`correction`（更正/业绩修正）**不计入 major**，仅作历史严格事件计数特征 `prior_any_365d`；宽词问询/资金占用等不作正例。
- 标签口径：
  - **主标签 `label_first_180d`** = (未来180天内出现 major 事件) 且 (`prior_major_365d == 0`) —— 新风险 episode（主预注册）。
  - 次标签 `label_major_180d` = 未来180天内任意 major 事件（保留报告）。
  - 事件 episode 去重：同公司同类别 365 天内的多条公告视为同一 episode；见标签审计修正版（TODO 审计后写 hash 与本文件 amendment，不偷偷改口径）。

## 2. 数据切分（D32 修复）
- 日期块：train as_of ≤2022；calib 2023；test 2024–2025（各 as_of 未来180天窗口只从 as_of 后算）。
- 公司组：`bucket=sha1(symbol)[:8]%3`；只保留 `bucket == 日期块对应组(0/1/2)` 的行。
- 结果（2026-12-18 13:47 重建（标签规则审计修正后），manifest `_redflag_panel_grouped_manifest.json`，overlap_errors=[]）：
  - train: n=14,381, stocks=1,721, pos_first=672, pos_any=1,065
  - calib: n=3,528, stocks=1,774, pos_first=214, pos_any=316
  - test: n=7,020, stocks=1,772, pos_first=279 (3.97%), pos_any=462 (6.58%)
  - stock/date overlap 全 0；日 block 不重叠。
- 新 split 只用 `_redflag_panel_grouped.jsonl`；旧全部评估不得与 new test 混报。

## 3. 指标与统计
- 主指标：grouped test **PR-AUC**（主标签 first）；次：ROC-AUC、Recall@FPR5%、Recall@FPR1%、ECE10/Brier、正例召回/精确率。
- 平衡采样说明：LLM 小样（300条=150正+150负）是病例-对照集，PR-AUC 不按真实患病率解释；同时报 ROC-AUC/Recall@FPR，全量 test 用规则/ML 指标。
- 统计：cluster bootstrap 95%CI（按 symbol 分组；date 簇）；配对模型比较用相同 test 样本；多重检验 BH-FDR（主假设 family 明确：仅主指标 confirmatory；其余 exploratory）。先报 MDE/功效（n=7020 rows 但独立股票1772/日期4；按日期簇 n=4 有效日期极少，**必须同时报按股票簇 bootstrap并注明日期簇 n=4 的功效局限**）。
- **功效警告**：test 仅 4 个 as_of 日期（但 1772 只股票）；公司簇 bootstrap主导；不宣称跨年份泛化，只能称 holdout company+date-block 结果。

## 4. 对照（同一 grouped test；同信息/同解码）
- 全量 ML/规则（在 train 拟合、calib 选/校准、test 一次读）：majority/random、规则+SQL、Logistic、XGBoost（feature ablation：fin_only / prior_only / full；类别权重）。
  - 已跑基线（仅作 baseline characterization，非 LLM confirmatory）：first 标签 XGB ROC .7084 / PR .1155，logistic .6869/.0770，fin_only XGB .6033/.0621，prior_only XGB .6041/.0610；any 标签 XGB ROC .7224/PR .1825，logistic .7124/.1745，fin_only XGB .6793/.1361，prior_only XGB .6617/.1449。**后续不再用 test 反复调参。**
- LLM：DeepSeek `deepseek-v4-flash`（direct prompt；后续 cot prompt）、base Qwen2.5-7B-Instruct（同 prompt/解码）。
- 训练臂（单变量顺序，只有 S1 过闸后）：
  1. 标签 SFT（label SFT）：Qwen2.5-7B 4bit NF4 QLoRA，目标=二值+简短依据；
  2. 思维链蒸馏（CoT distillation，用户追加要求）：DeepSeek 生成显式可审计四步推理（信息核对→风险信号→反证/不确定性→最终判断），经时间/证据可核过滤后做 QLoRA；与 direct 标签 SFT 同数据预算对照；
  3. hybrid（结构化模型分数/SHAP/证据上下文→LLM），与裸 LLM 分开报。
- 训练/测试不重叠：train/calib/test 公司+日期块零重叠；prompt/解码/预算同；教师轨迹经证据可核/时间无泄漏审核。

## 5. 成功闸（confirmatory）
- **LLM 裸模型**：相对 base Qwen 在 grouped test 的 PR-AUC/ROC/严格准确率提升达到预注册 MDE（按配对 bootstrap CI 下界>0；FDR 校正）；若同时比较 DeepSeek 老师，需同信息对比，不把 hybrid 算进裸模型。
- **CoT 蒸馏臂 vs 标签 SFT**：同数据预算下，严格正确/证据可核/校准不劣或更优；只提升格式/长度不算成功。
- **系统/hybrid**：必须显著优于规则/XGBoost 最强基线才可称系统层成功；未过如实报告。
- 证据可核率≥95%；无未来数据/实体泄漏；拒答双关；否则失败/未决。

## 6. Stop_when
- 标签人工审计/负例核验显示不可接受噪声；grouped split 失败/正例不足；强基线无 headroom；LLM 无提升或只赢 hybrid；证据可核率<95%；泄漏；预算/用户叫停。


## Amendment 2026-12-18 23:35 顾问审计后
- 按顾问 50 条审计（`docs/mc4-redflag-label-audit-20261218.md`）收紧规则：排除进展/继续实施/第N次提示/无保留类/常规更正；delisting 仅保留实际退市整理期/终止上市；correction 仅特定会计/业绩修正；事件按 episode 首次去重（gap: penalty90d，其余365d）。
- 重建 labels/panel/grouped 后计数与基线已更新为上方数字（旧 pre-advisor 数字作废）。
- 旧 v1/v2 adapter 基于旧标签，仅 exploratory，不作最终结果；新训练为 label SFT v3（corrected labels + 是/否 contract）。
