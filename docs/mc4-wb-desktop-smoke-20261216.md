# WorkBuddy 桌面 smoke 结果（2026-12-16 23:2x）

- 入口：WorkBuddy 桌面应用（非浏览器），PID 19124，窗口标题 WorkBuddy；应用内新建任务「买方投研流程审计会话」；专家=股票研究专家；模型=Hy4 flash。
- 题：贵州茅台（600519），as_of=2024-06-14，持有期20，风险偏好中性；PIT ledger_hash=1a1b9b95b2b1d14b（29 EID）。
- 输入：`logs/tmp/_mc4/_wb_desktop_smoke_prompt.txt`（prompt sha256 e241a6272b868636f4f907e2fd828d43a83f04b2a63de76bb73d0e6606523530，7502 字符）
- 输出全文（剪贴板复制按钮）：`logs/tmp/_mc4/_wb_desktop_smoke_clip.txt`（19077 字符）
- 提取 JSON：`logs/tmp/_mc4/_wb_desktop_smoke_response.json`
- raw：`logs/tmp/_mc4/_wb_desktop_raw.jsonl`；审计：`logs/tmp/_mc4/_wb_desktop_audit.jsonl`
- 审计结果：**PASS**，issues=[]；json_ok=True；13 维齐；weights/prior 均=100；S1–S11 齐；tool_call_log 2 条；未知维度 7 个 score=null（证据不足，未编分）。

## 工具/证据审计要点
- 实际调用腾讯自选股-金融数据查询（westock-mcp）`data_kline` 两次：`as_of=2024-06-14`，`result_data_date=2024-06-14`；一次不复权、一次 qfq。
- 工具成交额 9,177,640,000 ≈ 台账 E003 9,177,637,168.06（取整差），换手 0.47%=E004 0.0047 一致。
- 工具 close=1420.66 与台账 raw close=1555.0（E001）冲突；qfq 参数返回同一值（疑似未生效）→ WorkBuddy 将价格字段丢弃、写入 conflicts status=unresolved，未静默选边；这与我们的 PIT/口径审计要求一致。
- 未调用东方财富妙想智能选股/A股其他技能；未发现编造 EID、晚于 as_of 的证据日期、实际绝对化词。
- 优点：13 维、weights/prior=100、null score/unknown 诚实、S1–S11 完整、工具调用记录可复述。
- 限制：本轮只做 1 条 smoke；是单个模型/单题；无人工质量评分；prompt 的 tools 当前填写“腾讯自选股-金融数据查询、东方财富妙想智能选股等”；后续批量需每道题新建干净任务并审计。

## 当前运行状态
- GPU：`v3_cot_pilot_train_rawv1_resume40` 已在 23:19:05 启动，续跑 gstep=320/367 opt_step=40/45；optimizer_restored=False, RNG=True；运行中（GPU 100%，约7735 MiB）；已看到 opt_step 41/45。
- 慢的 `v3_calib30_pit_outputs` 已于 23:18:35 停止（py-spy 证实主线程在 generate；因 GQA SDPA math fallback 极慢）；已给 `_mc4_gen_calib_outputs.py` 加 `use_gqa_in_sdpa=False` 补丁并排队 `v3_calib30_pit_outputs_fast`（timeout 21600，排在 resume/eval 后）。
- 校准队列: `resume40` → `v3_cot_dev_eval_pilot_rerun` → `v3_calib30_pit_outputs_fast`。
- i问财 deep 新账号 20/20 已结束（22:48），今日 deep 用尽；未做新查询。


## 追加（2026-12-16 23:4x）：可见“深度思考”展开
- 通过点击“已完成 4m50s”下“深度思考”、各“继续执行/搜索文件”下“深度思考”，UI 展开显示 5 段可见深度思考；内容包含首段审计计划、工具调用前后的推理、qfq 冲突分析等（例如首段末尾可见“…belabor it. Let me do ToolSearch now.”）。
- 全页复制（Ctrl+A/C）保存：`logs/tmp/_mc4/_wb_desktop_smoke_pagefull.txt`（146117 字符）；仅消息部分：`logs/tmp/_mc4/_wb_desktop_smoke_visible_trace.txt`（146076 字符，sha256 e6e649ab560bff1a）。
- 修正口径：这些是 **UI 可见的深度思考/过程文本**，不是完全不可见的私有思维；可用于 D1-CoT 候选（与最终 JSON 分开存、独立审计、按步骤切分、防泄漏/防作弊），但仍需过滤平台噪声/失败路径与未解决冲突。
