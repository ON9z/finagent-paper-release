# 当前状态快照（/goal 启动，2026-12-18 13:0x）

## 目标（本轮）
- 按用户 `/goal`：金融领域提高，训练/蒸馏模型的**分析、预测、判断能力**；以内容/结果为主，不再追求 JSON 格式/长 rubric/格式合规等代理分数。
- 红线不变：未来数据/泄漏/污染/幸存者偏差/不可复现/虚假归因/隐藏失败/绕闸/许可违规一律禁止；未过闸不包装成功。

## 环境与在跑任务（实测）
- 仓库：`C:/Users/<USER>/finagent`；git 分支 `develop`，HEAD `bef445b9`（工作树有未提交调研/文档/脚本改动，按实验记录保留）。
- GPU：RTX 4060 Laptop 8GB；`nvidia-smi` 实测约 6% / 1582 MiB（桌面占用，无训练/推理作业）；队列 daemon/keeper 存活但无 pending；旧 `v3_blind135_pit_outputs_cot` 已取消并标 done/cancelled。
- 依赖：Python 3.11.9（train-qlora venv）、torch 2.6.0+cu124、transformers 5.15.1、peft 0.21.2、bitsandbytes 0.50.2、CUDA 可用；D: 剩 255GB；RAM 16GB 中空闲约 3.8GB。
- 后台任务（CPU/网络）：`_mc4_cninfo_ann_hist_collect.py --run 2018-2026` 正在采集；日志 `logs/tmp/_mc4/_cninfo_ann_hist_collect.log`；已写到 2022 年（快照时 raw JSONL 26,254 条），断点 progress 文件持续更新；进程 pythoncore PID 32104 存活。完成后生成 `_cninfo_ann_hist_keyword_summary.json`。

## 当前数据与资产
- 金融长历史：`finance_pit` 75.9万行（5521–5522 只；income 190,009 / balance 195,123 / cash_flow 187,422 / indicator 187,422；statDate 2005-03-31..2026-06-30；pubDate 2005-04-30..2026-08-31）；`stock_daily`/`stock_daily_qfq`、valuation、analyst_rating 941k 等。
- 公告：生产表 `apocdata_announcements` 15,296 条/2,038 只/2026-05-18..2026-12-02（历史不足，路线 B 正在补 CNINFO 历史）。
- 旧 PIT-memo 语料：i问财 58 clean/adapt 665 steps（2 条人工不通过、18 pending、date overlap 8；D27）；WorkBuddy 10 全 CANDIDATE_FLAGGED；DeepSeek v3 CoT/schema 小且契约错配；均不作为当前训练主源。
- Track B（许愿式编程）：`research/vibe_coding/` 已落地 12 个原创任务 + `eval_vibe.py`（selftest PASS）+ DeepSeek 2 题 pilot（修复评测隔离后 2/2 通过）；base Qwen 基线待跑。
- Track C（3D）：仅做过仪器冒烟（Playwright Chromium WebGL 可用、three 0.187.0 可安装），骨架未建（用户确认 A/B，C 暂后置）。

## 阻塞点
1. 2.16 历史公告标签尚在采集，数据闸此前为 false（旧 199 天/101 正例<150）；采集完成后需重算严格正例/负例/多年切分。
2. 人工信度：校准30 α=0.5186、验证30 α=0.6235 <0.70；judge 未上线；不再用人工长 rubric 当主判据。
3. 选股/方向/波动预测旧证据均无可靠 alpha/无 headroom（见失败审计）；当前不重复旧预测面。
4. 8GB GPU：全量 3DCodeFactory/长上下文训练不可行；先做小任务/短目标/单变量训练。
5. `ths_*` 时间字段异常；`stocks.is_st` 无历史；PIT 复权/行业/ST 历史缺口存在，需显式标注。

## 上次结论 / 本轮纪律
- 2.7 选股软判断：KILL（旧六臂无 alpha、因子 0/61、文献 9/10 agent selection alpha 负、40周 MDE 过大）；不训练。
- 旧 PIT-memo/schema/CoT：契约错配（D25/D26）且属格式/rubric 代理，停止训练线。
- 2.16 审计红旗：先补历史公告，再建**客观事件预测/判断**数据集（立案/处罚/风险警示/退市/更正/审计意见等），时间切分、PIT、防泄漏；先强基线（规则+SQL/XGBoost/DeepSeek+工具链/base Qwen），已有 headroom 且错误可学才训练/蒸馏 7B，指标看 PR-AUC/Recall@FPR/校准/证据可核率，不看格式分。
- 新研究方向按可执行评测（许愿式编程）先行；3D 后置。

## 待办（按优先级）
1. 等 CNINFO 采集完成 → 跑事件标签统计/人工抽检 30–50 条 → 出 2.16 数据闸；过闸立即构建 `(stock, as_of)→未来事件` 面板、因果特征、时间切分。
2. 建规则+SQL、XGBoost/Logistic、DeepSeek 工具链/base Qwen 基线；记录成本/延迟/校准；找 headroom。
3. 有 headroom 才做一次单变量蒸馏/QLoRA（目标=分析预测判断；证据/理由/拒绝校准），冻结题/污染审计/MDE/回滚。
4. Track B 跑全 12 题 DeepSeek + base Qwen 基线；不达标不训练。
5. 更新记录/台账（不覆盖人工表与旧冻结）。

## 已修复记录
- `_mc4_data_pipeline_status.py` 中 i问财旧「40/40 PASS;459...」note 已改为实际 58/665+2 fail+18 pending+date overlap 记录，并重生成 `_data_pipeline_status.json`（selftest PASS）。
- 本轮新增状态/失败审计文档；旧缺陷登记册保留不覆盖。
