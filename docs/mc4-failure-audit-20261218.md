# 失败/否定结果复核审计（/goal 启动，2026-12-18）

> 检索范围：`docs/mc4-conclusion-ledger-20261214.md`（C01–C28）、`docs/mc4-defect-register-v2-20261216.md`（D01–D31）、`docs/mc4-face-corrections-20261212.md`、`docs/mc4-face-register-20261210.md`、`docs/mc4-selection-definition-audit-20261212.md`、`docs/mc4-redflag-*`、`docs/mc4-distill-e2e-20261215.md`、`logs/tmp/_mc4/*` 预测/选股产物。以下按类型逐项复核；未过闸/失败均保留记录，不包装为通过。

| 条目 | 结论 | 证据 | 归因分类 | 补救方案 | 部署决定 |
|---|---|---|---|---|---|
| 2.4 预测-方向 | 老师 25.7% 低于随机下界，面不可学/无效 | 脸清单/更正表；`docs/proposal-prediction-face-20261209.md` | 任务/市场不匹配 + 金标噪声 | 弃用该 10日方向面；不重采样硬凑 | 淘汰（旧面） |
| 2.5/预测 v2 波动率档 | 学生 289/600=48.17%、老师 295/600=49.17%，均未过 53.3% 闸；类别塌缩（学生低类 29/200） | `docs/mc4-predict-v2-next-20261210.md`；`_verify_predict_v2_labels_20261210.py` 600/600 复算一致 | 任务/类别先验/评测闸；非数据泄漏 | 不重复该 600 题；若要预测波动改做条件概率/校准与强基线 | 观察池/停止该面 |
| 2.7 选股软判断 50 题 | 六臂无 alpha；DeepSeek -0.714pp、i问财 +0.358pp CI[-1.67,2.47]、学生 v8r -1.4pp、P2F1 -0.789pp；10 日期功效不足 | `_select_teacher*.jsonl`/`_select_v8r.jsonl`；结论台账 C28；`docs/mc4-agent-selection-20261212.md` | 市场信号弱 + 样本/功效不足 + 评估噪声；教师无 headroom | KILL 选股训练；若再议先跑默认停的 headroom kill test | 淘汰（QLoRA 选股） |
| 工具驱动选股 12 日期 | LLM 毛超额 -1.03%/期 vs 随机 -1.09%，差 +0.055%，t=0.04；种子方差大（文献 5.2pp） | `docs/mc4-agent-selection-20261212.md`；外部 arxiv 2605.28359/LLM Beta not Alpha | 任务/市场不匹配 + seed 方差 | 不做无预筛选股；多头选股不作能力出口 | 淘汰/仅方法学记录 |
| 因子普查 | 0/61 过硬闸；mom_ivol 净超额 -0.07% t=-0.16；动量反向 | `_fwd_eval_full.json`；框架/更正 | 信号弱 + 试验空间大 + 成本 | 因子只作规则特征，不作为能力结论；先看规则+XGBoost 强基线 | 观察池（规则层可复用） |
| PIT-memo/schema 契约 | schema 训练单维块 vs 评测完整13维JSON；CoT prose vs strict JSON；full memo 目标 4067–10134 token >seq3072 | 缺陷 D25/D26；`_mc4_preflight_error_buckets`；本地 tokenizer 实测 | 实现/假设错误（契约错配） | ⛔ 不截断硬训；旧线停止；不做格式自证 | 淘汰（旧主线） |
| PIT-memo 人工信度 | 校准30 α=0.5186 CI[0.230,0.776]；验证30 α=0.6235 CI[0.344,0.846]，均<0.70；judge 未上线 | `_human_calib30_ab_kappa.json`、`_human_val30_ab_kappa.json` | 评测/标注口径不可靠（rubric 模糊） | 不再用长 rubric 当主判据；内容预测改客观事件标签/前向结果 | 淘汰（rubric 主指标） |
| i问财 v4 语料 | 58题/665步，但含2条人工不通过（日期标签错）+18 pending + date overlap8；状态板曾写旧数 | D27；`_redflag_data_audit`? 实际 `v4_iw_deep_step_records` + 人工 CSV；`_data_pipeline_status.py` 已改注 | 数据/记录错误 | 隔离2 fail、修 split、人工抽检18；未修不入训 | 待修/隔离 |
| WorkBuddy 10 | 全部 CANDIDATE_FLAGGED；v2c 硬禁导致绕圈；可见 trace 曾抓错 | D23；`_wb_desktop_clean_audit.jsonl`；人工复核 C 5接受/5重采 | 数据/流程缺陷 | 保留 flags；未签字不入训；改下游 tool-excluded | 观察池（未入训） |
| DeepSeek 程序蒸馏 v9 | C14 撤回（写死训练代码）；C25 新四面学生0.38<base0.58；C27 A/B p=.511 | 结论台账 C14/C25/C27；e2e | 数据泄漏/实现错误（D11/D16） | 停止程序臂扩容；不把模板当推理 | 淘汰 |
| 拒答/治理 v8r/F1 | F1 model-only BAA 0.475 vs base 0.667；v8r 0.675≈base；系统层1.0 | C23/C24 | 对齐税/拒答退化 | 拒答双面护栏必须保留；系统规则兜底可作部署 | 观察池（护栏） |
| 旧解剖/迁移/量化 | 多为一 checkpoint/旧模型 E2；不把单次读数外推；层头无仪器 | 缺陷 D15/D10/D11；marathon 转换表 | 证据等级不足/仪器缺失 | 只保留可测表层动作；不推荐层头手术 | 未核/不作为当前依据 |
| 队列空窗 | 08:41→12:59 4h17m 空窗；非OOM，是我只排4个job没留pending | e2e 12:57 事故 | 工程调度错误 | 队列单作业/断点/空窗告警；无授权不跑filler；保留keeper | 已修流程 |
| 2.16 旧数据闸 | 公告15,296/2,038只仅2026-05-18..12-02(199天)，有正文7,997；严格事件去重101公司-日期/71只；正例<150且无法跨年切分 | `_redflag_data_audit.json`；`docs/mc4-redflag-feasibility-20261218.md` | 数据缺失/时间跨度不足 | 路线B：CNINFO历史采集（运行中）；完成后再判数据闸；正例≥150/负例≥750才训练 | 重新设计（采集后评估） |

## 复核要点（用户协议六问）
1. **遗漏维度**：旧选股/预测只覆盖表内数值与少数 horizon，未覆盖文本公告、财报质量、风险事件、行业/规模中性化、多期/跨年；新 2.16 补公告事件+finance_pit 长历史，并区分行业/时间/制度阶段。
2. **误判可能**：D11/D16/D17/D25/D26 属实现/泄漏/错配；`mc4_predict_v2` 标签已 600/600 复算一致（不是标签 bug）；`json_parse_ok`/NLL 曾被误读（D21），已纠正，不再当能力。
3. **连锁效应**：数据→特征→训练→评测闭环中，旧线把格式/契约错误传导到全部结论；新线先冻结时间/PIT/标签与强基线，再谈训练。
4. **用尽手段**：预测面已试方向、波动、选股、因子、工具链/多老师；结论是多个面教师/工具无 headroom，不能靠换损失/解码/集成硬救；对 2.16 尚有未试的历史公告+客观事件预测，故继续。
5. **归因汇总**：数据缺失（2.16旧）、任务/市场不匹配（方向/选股）、实现/契约（D11/D16/D25/D26）、评测不可靠（rubric α）、成本/功效（选股）、流程/调度（空窗）、对齐税（拒答）。
6. **部署决定**：旧 PIT-memo/schema/CoT、2.7 选股 QLoRA、程序蒸馏 v9、旧方向/波动面 → 淘汰；拒答护栏/规则层/种子方差方法 → 观察池；2.16 历史风险事件预测 → 重新设计实验（CNINFO采集后）；Track B 许愿式编程 → 观察/先基线；3D → 后置。
