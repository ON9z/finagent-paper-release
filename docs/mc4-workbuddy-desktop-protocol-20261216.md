# WorkBuddy 桌面应用采集协议（2026-12-16）

> 非浏览器。只使用已打开的桌面 `WorkBuddy-app.exe`；应用内新建任务，不新开应用窗口。

## 1. 入口与任务隔离
- 进程：`WorkBuddy-app.exe`（5.13.1，PID 19124；窗口标题 WorkBuddy）。
- 新建任务：在应用内点击「新建任务」；每题一个干净任务；记录 task 标题/时间/截图 hash；
- 专家：**必须选择「股票研究专家」**（用户点名）；
- 模型：界面显示 Hy4 flash；不切模型/不改配置；
- 旧同会话 W1g/W2/W2b 历史文件保留但 `context_dirty=1`，⛔ 不进 D1/正式盲测；
- 不读 cookie/凭据/内部 DB；不修改 WorkBuddy 配置/技能。

## 2. 技能与工具
- 使用当前工作台已加载/已授权的 MCP/skills；**东方财富妙想智能选股现已允许**（用户 2026-12-16 更新；旧禁令作废）；
- 可用示例：腾讯自选股-金融数据查询（westock）、东方财富妙想智能选股等；以实际界面为准；
- 工具只读；每次调用带 as_of/date；只采用 `result_data_date/available_at <= as_of`；最新/未来/无日期/半回溯结果丢弃并写 unknown；工具失败/无授权写 unknown，不编造；
- ⛔ 浏览器 WorkBuddy、live 无日期 WebSearch、未授权工具、金融资讯搜索实时结果当 PIT 证据。

## 3. 可见深度思考与复制
- UI 展开：「已完成 XmXs」下「深度思考」；各「继续执行」/「搜索文件」下的「深度思考」；
- 这是 **UI 可见过程文本**，不是不可见的私有内部思维；与最终 JSON 分开保存为 `visible_trace`；
- 复制方式：
  - 回答底部工具栏「复制」按钮（取最终回答/JSON，经验：会包含可见过程文字）；
  - 展开后全页选择复制（Ctrl+A/C）可获完整 expanded depth thinking（本次 146,117 字符全页；5 段深度思考）；
  - 第一/第三/最后一个深度思考已与用户 Desktop doc 逐字符核对一致（见 `logs/tmp/_mc4_user_doc_*.txt`）。
- UI 自动化：UIAutomation 只暴露 Window；使用截图/剪贴板/Win32 键鼠；DPI 需 `SetProcessDPIAware()`；无法直接读 DOM 时，不假装抓到内部 tool_call，使用 JSON `tool_call_log` + 日期/数值交叉审计。

## 4. 产物/审计
- raw：`logs/tmp/_mc4/_wb_desktop_raw.jsonl`（4 条：smoke 1 + 2026-12-17 批量 3）；可见轨迹：smoke `_wb_desktop_smoke_visible_trace.txt` + 每条 `_wb_desktop_batch/<id>_visible_trace.txt`；
- 批量采集：`scripts/_mc4_wb_desktop_collect.py`（每题新建任务、股票研究专家选择/绿色图标复核、等待停止按钮消失、最终 JSON 与展开的 visible_trace 分存、幂等 append raw；`--selftest` PASS）；
- 审计：`scripts/_mc4_wb_desktop_audit.py`（独立复算，不信 self_check；支持 `tool_call_log.args`/嵌套对象值裸引号的最小 JSON 修复并标 `json_repaired`）；
- 硬闸：未来日期/EID 编造/伪工具/weights≠100/缺 S9/空答/context_dirty/未解决冲突当事实/绝对词 → quarantine；2026-12-17 冲突裁决后 3 条 CANDIDATE_FLAGGED（待人工/QC）+ 1 条 QUARANTINE_D1（000001 资金流定义未解）；见 `docs/mc4-wb-desktop-comparison-20261217.md`；
- prompt v2（`wb_v2_20261217`）：严格 JSON/args 简单字符串、confidence 0–1、工具参数名/日期、口径单位/冲突枚举/evidence_id 规则；enhanced ledger 加已验证 PE/PB EID 与 money_flow 百分比/finance 单季度 basis，旧台账 `enhanced=False` hash 兼容；
- D1 只收审计通过 S1–S11/证据/计算/反例/工具校验步骤；D2/D3 工具规则不进权重；平台噪声/失败重试/UI 文本不入 target。


## 2026-12-17 23:5x 补充（v2d/visible trace/10条候选）
- Prompt v2d：允许调用 `data_fund_flow` 仅作溯源；`MainNetFlow`/CNY 字段只能 `discarded`，不用于评分/结论/不写阻塞 conflicts；资金流只按台账 `money_flow.main_net` EID（% of turnover）；其他工具正常交叉核验。
- visible trace 抓取：必须点开「已完成」→「深度思考」（必要时展开子段）后复制；v2c 66,830 字、v2d 38,148/5段为真实展开；`wait_done` 不能只看按钮像素（工具调用间曾假完成），必须页面文本含「已完成」+完整 JSON 且无进行中标记。
- 当前 WorkBuddy raw/clean 10 条全部 `CANDIDATE_FLAGGED`（20 条裁决全 resolved-like），待人工复核；i问财 deep 下一批 18 条于 12-17 采完。
