# MC-4 止损/转向决议（2026-12-18）

## 结论（一页）
1. **停止旧 PIT-memo / schema / CoT 低价值主线**：不再继续 `v3_blind135_pit_outputs_cot`（契约错配：CoT prose adapter × strict-JSON prompt；无能力价值）；2026-12-18 03:19 已安全取消，保留 partial/log，GPU 已释放（实测 0% / 743 MiB；队列状态标记 cancelled，daemon 不再重试）。
2. **2.7 选股软判断：KILL（不训练 QLoRA）**。旧 50 题六臂全无 alpha（CI 含 0）；12 日期工具选股 LLM−随机 t=0.04；因子 0/61 过硬闸；文献（2605.28359 等）显示 9/10 agent factor-adjusted selection alpha 为负、换 seed 回测差 5.2pp、历史回测易有 cutoff/对齐泄漏；顾问判定本地 7B 无护城河，教师无稳定 alpha 时蒸馏无监督信号。
3. **2.16 财报/公告审计红旗：转为主方向，但当前本地数据闸未过，不训练**。
   - 本地 `apocdata_announcements` 15,296 条，2,038 只股票，仅覆盖 **2026-05-18..2026-12-02（199 天；且 5 月 3 条、6 月 11 条、7 月 21 条，主体集中在 8–11 月）**；有正文仅 7,997/15,296。
   - 标题粗筛严格事件（立案/处罚/风险警示/退市/更正/审计意见）去重后 **101 个公司-日期、71 只股票**（目标≥150，硬停线<100；未达目标且无法跨年度 train/calib/test）。
   - `finance_pit` 有三表/指标长历史（balance 195,123；cash_flow 187,422；income 190,009；indicator 187,422；5521–5522 只；pubDate 2005-04-30..2026-08-31），可作特征/系统输入，但**不能冒充历史事件标签**；`ths_*` 表有 report_date/period_end 异常（示例 000001 2025Q2 report_date=2026-08-14、period_end=2025-06-29），只作辅助。
4. **GPU 空转是合法状态**：无已授权 pending 作业时不跑 filler；不建 OS 计划任务；不继续生成论文/低价值输出。

## 为什么改（用户批评 + 查资料 + 问顾问）
- 用户批评：长期大量失败、无成功、改的都是低价值/被 skill+MCP 替代处。
- 根因：旧目标属于格式/引用/rubric（2.8/2.3/2.18 已被金融清单更正为仪器/rubric）；schema 单维块 vs 完整 13 维 JSON、CoT prose vs strict JSON、full memo 4–10k token > seq3072；教师推理未真正入训；人工 α 0.519/0.624<0.70；无强基线/无 headroom 就训练。
- 外部资料+顾问（2026-12-18）：选股 LLM agent 多数无 selection alpha；LLM 更适合作决策支持；审计风险中单 LLM 常不如 XGBoost，多源+不确定性/冲突融合更有效；应以规则+XGBoost+工具链+证据链为主，训练必须有 headroom 且只训可学的证据抽取/冲突/拒答。

## 下一步（需用户选择/授权）
- 路线 A（系统优先，不训练）：用 `finance_pit` + `apocdata_announcements`（2026 当前段）做规则/证据链红旗监测系统；30–50 条人工抽检后再评估。
- 路线 B（补数据后才谈 2.16 监督/训练）：获用户授权后，合法补历史公告/事件标签（例如 CNINFO/交易所公开历史；至少跨多年、正例≥150/负例≥750），再跑规则/XGBoost/工具链强基线；有 headroom 且错误可学才做一次单变量 QLoRA（目标限证据抽取/冲突/拒答）。
- 不做：旧 PIT-memo/schema/CoT 训练；2.7 选股 QLoRA；无标签/无基线硬训；无授权数据。

## 本轮已落盘产物
- `scripts/_mc4_redflag_data_audit.py`（只读审计，selftest PASS）
- `logs/tmp/_mc4/_redflag_data_audit.json`
- `docs/mc4-redflag-feasibility-20261218.md`
- `docs/mc4-redflag-minimal-experiment-20261218.md`
- 队列取消备份：`logs/tmp/_mc4/_gpu_queue_state.json.bak_20261218_stop`
