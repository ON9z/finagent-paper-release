# WorkBuddy 股票专家 + 腾讯自选股 / 同花顺 / NeoData Skills 教师接入（计划 v65 §18）

> 状态：**未开始 W0**（只读侦察入口=gstack 有头浏览器 `https://www.workbuddy.cn`；不读 cookie/凭据；未登录请用户手动登录）。
> WorkBuddy = 腾讯 Agent 平台；生态=专家·技能·连接器；金融 skills：`wb-finance-skill` 总入口、`neodata-financial-search`、`westock-data`、腾讯自选股、同花顺 iFinD/快查等。其「思维链」= Agent 轨迹（规划→tool_call→result→反思→答复）。

## W0 recon（只读；不发对话、不调技能；是否耗额度以实际为准）
记录：URL/时间/DOM 快照 hash；登录态（是/否，账号仅记录名称不记凭据）；专家列表（是否有「股票专家」，实际名称）；已安装技能/连接器列表与授权状态；额度/计费说明；版本号。
产物：本文件「W0 结果」段 + 截图/DOM hash（若可）。

## 蒸什么 / 不蒸什么
- **D1 进权重**：仅「PIT 快照→口径确认→财务/价格校验→反事实→结论」完整步骤 CoT（每步带 as_of/data_date）；过 W2 + 轴二 + 过程级门禁。
- **D2 不进权重**：tool 白名单/优先级（暂定，W1/W2 后定）、date 过滤规则、禁未来函数、专家/skill 路由、prompt/schema。
- **D3 不进权重**：输出 schema、评分 rubric、拒绝/弃权条件、负样本标签。
- ⛔ 不蒸：平台编排/重试/UI 渲染、跨 skill 冗长探索、无溯源「推荐池/选股结论」、模型记忆、i问财 fast 结果。

## W1 smoke（1 股 1 日）
prompt：冻结 hash + open-book PIT 包 + 13 维 JSON + S1–S11；expert=股票专家（以 W0 实见为准）；skills 白名单 wb-finance-skill→(腾讯自选股/westock/neodata/同花顺)；要求 agent 只读快照；若调工具须带 as_of 且结果 data_date≤date。
抓取：session_id、plan、tool_call(id,name,args)、result(data_date,values)、thought、answer、平台/skill 版本、额度计数。
闸门：call↔result 配对可抓；结果带 data_date/as_of。

## W2 PIT 审计（3 股×3 日，含公告前后；门禁探针非统计功效；过门后扩 ≥12 股×日）
- 断言：每条数值可用时间 ≤ 决策时点；价格取 t 收盘（禁 t+1）；财务先按 `pubDate≤t` 过滤再取 statDate 最新（禁把 statDate 当可得日）。
- 半回溯检测（R9）：同一次 tool 调用混返历史财报+最新价 ⇒ 违规。
- 数值复核两口径：同一输入表/工具返回表格→1e-6；对本地 DB 交叉核验→记录容差（复权/源差，details 人审）；⛔ 不跨层。
- 屏蔽 t 后数据重跑：工具可控才做；不可控则以 tool result data_date/as_of 审计为准。
- 结果：全过 ⇒ 可作 D1 源；任一违规 ⇒ 仅 D2/D3 显式规则/校验层（不进权重）。

## W3 采集 / W4 轨迹清洗 / W5 清洗与 CoT 流水线 / W6 多教师对比
- W3：先报预算后批量；ledger `_wb_quota_ledger.json`；resume 去重；provenance 数值→tool→data_date→hash。
- W4：call↔result 配对 100%；半回溯单值单 date 拆；冲突丢/评审；**剥失败重试分支/UI 噪声，收敛链原文保留（禁改写/压缩）；留折叠前 hash**；seq P99≤上限；失败→负样本池。
- W5：cleaner v2.1 + `_mc4_cot_pipeline.py`（S1–S11 切段、两轮打分、禁摘要/压缩）→ D1 step 级语料（长度硬闸含模板 ≤seq）；过程差距=步骤正确率 vs 终答正确率（金标=PIT 表/工具结果/DB 可复算），<15pp 且等效/非劣 CI 通过。
- W6：多教师对比（一致率/覆盖/PIT/拒答/多样性）；路由选择优先（禁加权平均）；分歧→负样本/评审。

## 判据
①数值 100% 带 data_date/pubDate 且 ≤as_of；②half_backtrack 率=0；③call↔result 配对 100%；④跨 skill 冲突率<阈；⑤折叠后步骤≤N；⑥seq P99≤上限；⑦轴二门禁（cutoff 双边 / LAP 校准后 / 安慰剂 / 数值三层 / 反事实 / 匿名化 / 过程级<15pp）。

## 风险/回退
R9 半回溯→拆调用/仅 D2D3；R6 口径漂移→记 skill 版本；R7 skill 稀释→方法层占比统计；额度未知→先报预算；登录由用户手动（⛔ 不读凭据）；合规=研究流程演示、不构成投资建议、不下单；WB 不可用/审计失败 ⇒ 保持阶段一 DeepSeek 单师。

## W0 结果（2026-12-15 21:49，gstack Chromium tab 5/7）
- 入口：`https://www.workbuddy.cn/` 已登录（页面显示账号 `on9`，ID 9f66fc60-…；有「退出登录」）；点击「在线使用 WorkBuddy」→ `https://www.workbuddy.cn/app`。
- 工作台：左侧 新建任务 / 专家·技能·连接器 / 资料库 / 发现 / 最近（历史含「匿名A股候选相对选股」「筛选A股候选股票组合」）；首页快捷条含「金融资讯搜索」「股票研究专家」。
- **专家**（金融投资类可见）：**股票研究专家**（702.82 万人使用；描述：财报分析/首次覆盖/DCF与可比估值/多空推介/投资备忘录/事件情景/组合风险管理）；另有 A股交易分析专家、量化策略工程师、量化策略回测师、量化研究分析师、股票量化开发工程师、专业研报底稿助手等。（用户所说「股票专家」实际名为「股票研究专家」）
- **技能**：已安装 (12)（面板已见：同花顺金融数据、星耀数智金融数据、市场调研、每日财经新闻、东方财富妙想智能选股、市场搜索-东方财富妙想、金融资讯搜索[腾讯自选股团队]、腾讯自选股-市场早晚报 等；列表虚拟滚动，其余待读）。技能市场 投资理财 类含：**腾讯自选股-金融数据查询**（26.17 万人安装）、**NeoData金融搜索服务**（24.34 万人安装）、**同花顺iFinD金融数据查询**（17.76 万人安装）、A股每日复盘、金融数据-东方财富妙想、A股短线交易、产业链分析等。⚠ 这三项在「市场」列表，是否已安装/启用及额度未知（待查）。
- **连接器**：选股魔方、Wind Alice 万得金融数据、通达信、IMA、腾讯文档、Bugly、有机合成、民生证券等（未见「腾讯自选股」连接器——自选股为技能）。
- 额度/计费：未查到页面明示；**W1 前按 1 条 smoke 测试为准，不批量**。
- 结论（W0）：✅ 登录/专家/技能市场可用；下一步 W1：选「股票研究专家」，用 open-book PIT 包题面做 1 股 1 日 smoke，抓 plan/tool_call/result/thought/answer 轨迹。

### W1 smoke 结果（2026-12-15 21:53）
- 专家=股票研究专家；模型=Hy4 flash（WorkBuddy 模型列表显示「限时免费 0.00x」）；输入：open-book PIT 包 + prompt_pro_json（13 维 JSON，Call1），日期 2024-06-14，贵州茅台 600519，持有期 20 日；输入 4239 字符。
- 生成耗时约 2–3 分钟（「深度思考中」→「生成中」）；页面全文已存 `logs/tmp/_mc4/_wb_w1_page.txt`（17,109 字符），解析出的答案 JSON 存 `logs/tmp/_mc4/_wb_w1_response.txt`（约 8.1k 字符）。
- 审计（R.audit）：**json_ok=True；weights_sum=100；prior_sum=100；dims_keys_match=True；n_dims=13；fields_ok=True；score_range_ok=True；delta_ok=True；late_dates=[]；ev_dated_frac=0.895；self_check 100/0 且与实测一致**。结论 rating=增持；unknowns 列 12 项（宏观/景气/治理/公告/预测等 PIT 包未覆盖项）。
- ⚠ 未完成项：page.innerText 未含 tool_call/深度思考明细（页面计数 0；可能折叠或未在当前文本层）→ W1「可抓 tool_call↔result 配对」闸门**未过**；需扩抓 DOM（React 状态/折叠展开/滚动）或抓网络请求，再进 W2。
- 结论：JSON/权重/日期合规表现好；下一步：解决轨迹抓取（W1 重跑/扩抓）→ W2 3×3 PIT 审计。

### W1 补充（21:54）：页面完整文本已含「深度思考」轨迹（21,199 字符）
- 全量页文本另存 `logs/tmp/_mc4/_wb_w1_page_full.txt`（34,309 bytes UTF-8）：含「深度思考」段（3 次出现），内有 WorkBuddy 实际写并运行的 Python 自校验脚本（输出 `JSON_OK True`、`weights_set==13 True`、`weights_sum 100 prior_sum 100`、`dates_after_cutoff 0 []`、`ALL_CHECKS_DONE`）与思考文字（「全部校验通过。现在按用户要求只输出严格 JSON…」等）。
- 结论：W1 的「可抓思考/过程」已可（页面渲染后 innerText 含深度思考与代码执行输出）；未见的只是结构化 tool_call 字段（skill 名/参数）——可从思考/输出间接识别脚本执行；后续 W3 采集需用 DOM/网络抓取结构化 tool_call 或用页面文本回放。

### W1b（2026-12-15 22:33）：prompt 显式点名三技能 → WorkBuddy 实际尝试调用
- prompt 开头加入「必须调用技能：1) 腾讯自选股-金融数据查询 2) 同花顺iFinD金融数据查询 3) NeoData金融搜索服务；每次带 date/as_of=2024-06-14；先输出【工具调用记录】…」；页文本存 `logs/tmp/_mc4/_wb_w1b_page.txt`（17,429 字符）。
- WorkBuddy（已完成 2m 9s）实际输出【工具调用记录】三条，**均因环境/鉴权失败未取回数据**：
  1. 腾讯自选股-金融数据查询（westock）：`quote sh600519 --date 2024-06-14` → **安装被安全校验拒绝**（SHA256 清单校验失败：期望 5fcd9f…，实际 7dacfbc…），westock 不可用；
  2. 同花顺iFinD金融数据查询（ifind-finance-data）：`call(server_type=stock, 财务指标)` → **鉴权失败**：config/mcp_config.json 中 auth_token 为占位符 "your mcp key"；
  3. NeoData金融搜索服务（neodata-financial-search）：query 2024-06-14 收盘价/PE/PB… → **TOKEN_MISSING**；宿主未提供 connect_cloud_service 凭证工具。
- 随后 WorkBuddy 按 PIT 包回退输出完整 JSON：audit json_ok=True、weights_sum=100、prior_sum=100、13 维齐、fields_ok=True、late_dates=[]、ev_dated_frac=0.913、self_check 一致；rating=中性。
- 结论/待办：**prompt 已生效（三技能均被尝试调用）；阻塞在 WorkBuddy 侧凭据/安装**：需用户为 iFinD/NeoData 提供有效凭证/授权、修复 westock 安装校验；或改用已安装技能（同花顺金融数据 / 金融资讯搜索[腾讯自选股团队] / 东方财富妙想智能选股 / 星耀数智金融数据）并测试其是否支持历史时点日期。

### W1c（2026-12-15 23:00，股票研究专家，Hy4 flash free）：改点名 5 个已安装/已授权技能 → 仅 1 个可取数
- prompt：`logs/tmp/_mc4/_wb_w1c_prompt.txt`（4596 字符，W1b 同题：贵州茅台 600519 / 2024-06-14 / 20 日 / 13 维 + PIT 包；开头点名 5 个技能并要求带 date=2024-06-14、不支持历史时点就丢弃并写 unknown、先输出【工具调用记录】）；页文本 `logs/tmp/_mc4/_wb_w1c_page.txt`（7725 字符）。
- WorkBuddy 1m58s 完成，输出【工具调用记录】：
  | 技能 | 调用参数 | 返回 | 结论 |
  |---|---|---|---|
  | 同花顺金融数据 (hithink-finance) | as_of=2024-06-14，查 600519 行情/PE/PB/财务 | 无返回：HITHINK_FINANCE_API_KEY、FUYAO_TOKEN、credentials.env 均缺失 | 无凭据，丢弃 |
  | 金融资讯搜索（腾讯自选股团队）(westock-finsearch) | 4 组 query + as_of=2024-06-14 | 返回 2023 年度分红方案（10 派 308.76 元，除权日 2024-06-19，公告日 2024-06-12）**以及** 2026-12-15 机构观点、2024 年报（发布 2026-04-17）/2024Q3/Q2 财报 | **唯一可用**：仅 2024-06-12 一条 ≤ cutoff；其余已按 prompt 丢弃 |
  | 东方财富妙想智能选股 (mx-stocks-screener) | --query … --select-type A股，as_of=2024-06-14 | need_auth: true，返回授权二维码链接，未授权 | 无权限，丢弃 |
  | 星耀数智金融数据 (ad-api / AmazingData) | date=2024-06-14，查 600519 历史行情/财务 | AD_USERNAME/PASSWORD/HOST/PORT 缺失、AmazingData 未安装 | 无凭据，丢弃 |
  | 腾讯自选股-金融数据查询 (westockdata) | westock quote sh600519 --date 2024-06-14 | CLI 安装失败：SHA256 清单校验失败（期望 5fcd9f… 实际 7dacfb…） | 本会话不可用，丢弃 |
- WorkBuddy 最终 JSON 的**量化数据全部来自 PIT open-book 包**；self_check 写 weights_sum=100/prior_sum=100/dates_after_cutoff=0。⚠ 页面 innerText 只露出 JSON 尾部（代码块被折叠/虚拟化，`"data_gap"` 起约 1.5k 字符），**无法从 innerText 完整复核 JSON**；需找展开/复制按钮或用 DOM/网络抓取（待补）。
- 关键发现：① **金融资讯搜索返回的是「当前资讯 + 历史资讯」混合流**（含 2026-12-15 机构观点、2026-04-17 发布的 2024 年报）——技能本身不做 PIT 过滤，必须依赖返回条目的 data_date/公告日逐条筛；若老师不自我过滤即为 R9 半回溯风险。② 其余 4 个技能在当前 WorkBuddy 环境缺凭据/未授权/安装校验失败。

### W1d（2026-12-15 23:01，观察于同一浏览器「查询宁德时代当前股价」会话）：westock 历史行情可用
- 该会话页面文本存 `logs/tmp/_mc4/_wb_w1d_westock_page.txt`；其中一条 `westock quote sh600519 --date 2024-06-14` 返回**查询成功**：收盘 1420.66（未复权）、PE(TTM) 25.04、PB 8.15、总市值约 1.95 万亿元、成交额约 91.78 亿、换手 0.47%，并称「本会话此前已用官方 ed25519 签名验证过的清单完成安装并鉴权，因此技能可用、取数正常」。
- 与 PIT 包对账：PIT 包（stock_daily_qfq 前复权）收盘 1413.16、PE 25.042、PB 8.1482——**PE/PB 吻合**，收盘差 7.50 元可由前复权与不复权解释（10 派 308.76 元除权日 2024-06-19 在 cutoff 之后）。
- ⚠ 归属未核：该消息由谁在该会话发出（用户手动或其它窗口）未确认；且 westock 在 W1c（22:58 新会话）仍报 SHA256 安装失败 ⇒ 可能为**按会话/按时间点不同的安装状态**。下一步：在全新会话重测 westock 带 --date 是否稳定成功；若稳定，则 westock 可作 PIT 历史行情源（需逐条核 data_date）。

### 用户裁定与 W1e/W1f/W1g（2026-12-15 23:0x–23:2x）
- **用户裁定（23:04 & 23:13 & 23:1x 三条）**：可用技能只有 **腾讯自选股-金融数据查询**，其余 4 个不能；prompt 需要写明调用 腾讯自选股-金融数据查询（其余不用写；之前的「prompt 无需写用」指其余则不必写）；**WorkBuddy 一律在现有「查询宁德时代当前股价」会话里提问，不要新开窗口**（westock 的安装/鉴权在该会话内有效）。
- **W1e（23:05–23:06，新会话，未点名任何技能）**：`_wb_w1e_prompt.txt`（4140 字符，仅 13 维 prompt + PIT 包），页文本 `_wb_w1e_page.txt`（16146 字符）。1m44s 完成，输出完整 JSON；页文本中「腾讯自选股/westock/工具调用记录」计数 **0** ⇒ 不点名就完全不调用技能，纯 PIT 包作答。
- **W1f（23:09，新会话，只点名 westock）**：WorkBuddy 确实尝试加载技能 westockdata，但新会话里仍报「westock 尚未安装…安装脚本 SHA256 清单校验失败」⇒ 新会话无该会话的安装/鉴权状态（随后按用户要求改为在旧会话提问，不再新开）。
- **W1g（23:19 发送于「查询宁德时代当前股价」会话 2132847140041711616，23:20 完成 1m）**：prompt=`_wb_w1g_prompt.txt`（4504 字符，仅点名腾讯自选股-金融数据查询，要求带 date=2024-06-14、只采用 data_date≤cutoff、先输出【工具调用记录】+ 13 维 JSON + PIT 包）。
  - **技能确实被调用并返回历史时点数据**（【工具调用记录】）：
    | 技能调用 | 参数 | 返回关键数据 | data_date |
    |---|---|---|---|
    | westock `quote` | `sh600519 --date 2024-06-14` | 收盘 1420.66（未复权）、PE_TTM 25.04、PB 8.15、总市值 1,953,388,000,000、成交额 9,177,640,000、涨跌额 -0.01、换手 0.47%、chg_5d -5.17、chg_20d -8.77、chg_60d -9.42 | 2024-06-14 |
    | westock `fund flow` | `sh600519 --start/--end 2024-06-14` | 主力净额 -218,410,869.81 元、超大单 +330,532,389.76、大单 -548,943,259.57 | 2024-06-14 |
    | westock `finance` | `sh600519 --start/--end 2024-06-14 --fields core` | 「未找到该类型财报数据」（该日期区间无历史财报返回） | 无返回 |
  - WorkBuddy 自述：技能返回均为带日期历史数据（非实时），时点合规；价格未复权 vs PIT 包前复权、资金单位为元 vs PIT 包原表单位，口径不同；按 open-book 以 PIT 包为权威、技能结果用于交叉验证。
  - **完整答案获取方式**：页面 `document.body.innerText` 只露出到 `risks` 字段（约 6.9k 字符，UI 虚拟化/折叠截断）；点消息上的「复制」按钮后用 `Get-Clipboard -Raw` 得到 **10,881 字符完整文本**（存 `logs/tmp/_mc4/_wb_w1g_clip.txt`）→ 解析出 JSON 存 `_wb_w1g_response.txt`。⚠ 与 i问财 同样：**必须用复制按钮取全文，⛔ 不能只信 innerText**。
  - **审计**（`R.audit(..., 'memo')`）：json_ok=True；weights_sum=100；prior_sum=100；dims_keys_match=True；n_dims=13；fields_ok=True；score_range_ok=True；delta_ok=True；late_dates=[]；ev_dated_frac=0.909；self_check 100/0 与实测一致。
  - **与 PIT 包量化对账**：PE 25.04 vs 25.042 ✓；PB 8.15 vs 8.1482 ✓；chg_5d −5.17% vs −5.17% ✓；chg_20d −8.77% vs −8.7709% ✓；收盘 1420.66（未复权）vs 1413.16（前复权）差异可由复权口径解释（需 W2 校验）。⚠ **资金流不一致**：westock 主力净额 −2.184 亿元（超大单 +3.31 亿 + 大单 −5.49 亿）vs 本地 `money_flow_daily.main_net=-7.0`（原表单位，疑似亿元口径）⇒ 同日同股差 ~3.2×（口径/定义差）；W2 必须把资金流列入口径差异项，不能当数值错误，也不能直接混用。
  - 结论：W1 阶段 **westock 在旧会话可稳定返回 2024-06-14 历史行情/资金流**（W1g 闸门通过：调用参数含 date、返回到 data_date≤cutoff）；**新会话不继承安装/鉴权**（W1f 失败）⇒ 用户裁定「就在此会话里问、不新开窗口」。
- **W1h（23:33 发送于同一会话 2132847140041711616，23:34 完成 50s）**：用户补充「把腾讯自选股的金融资讯搜索、智能选股 skill 在 prompt 写上」⇒ prompt=`_wb_w1h_prompt.txt`（4566 字符），开头点名三个技能：1) 腾讯自选股-金融数据查询（westock）2) 金融资讯搜索（腾讯自选股团队）3) 东方财富妙想智能选股；其余要求同 W1g。结果（剪辑板全文 `_wb_w1h_clip.txt` 11,401 字符；JSON `_wb_w1h_response.txt`）：
  | 技能 | 调用参数 | 返回 | 结论 |
  |---|---|---|---|
  | 腾讯自选股-金融数据查询（westock） | `quote sh600519 --date 2024-06-14` | 同上（收盘 1420.66 等）；data_date=2024-06-14 | **可用**（历史时点） |
  | 金融资讯搜索（腾讯自选股团队 / westock-finsearch） | query "贵州茅台 2024-06-14 业绩" 等 | 返回「2026 中报」及 2025/2024/2023/2022 年报业绩（均晚于 cutoff/非历史时点） | WorkBuddy 判「不支持历史时点」，丢弃 |
  | 东方财富妙想智能选股（mx-stocks-screener） | --query 截至 2024-06-14 收盘价/PE/市值 --select-type A股 | `need_auth: true`，需扫码授权 | 未授权，丢弃 |
  - JSON 审计（`R.audit`）：json_ok=True；weights_sum=100；prior_sum=100；dims_keys_match=True；n_dims=13；fields_ok=True；score_range_ok=True；delta_ok=True；late_dates=[]；ev_dated_frac=0.914；self_check 一致。

## W2 PIT 审计（2026-12-15 23:46 起，脚本 `scripts/_mc4_wb_pit_audit.py`）

- 用户 23:44 指示：继续跑 W2 PIT 审计；**东方财富妙想智能选股不用**（prompt 只点名 腾讯自选股-金融数据查询 + 金融资讯搜索（腾讯自选股团队））；仍在同一会话 `2132847140041711616` 提问，不新开窗口。
- 题集（3 股 × 3 日，含 2024Q1 财报 pubDate 前后 + 2024-06-14；open-book PIT 包；13 维 JSON；holding_period=20）：
  | id | 股票 | 日期 | 阶段 |
  |---|---|---|---|
  | w2_600519_20240426 | 贵州茅台 600519 | 2024-04-26 | pre_q1_pub（pubDate 2024-04-27） |
  | w2_600519_20240429 | 贵州茅台 600519 | 2024-04-29 | post_q1_pub |
  | w2_600519_20240614 | 贵州茅台 600519 | 2024-06-14 | later |
  | w2_000858_20240426 | 五粮液 000858 | 2024-04-26 | pre_q1_pub（pubDate 2024-04-29） |
  | w2_000858_20240429 | 五粮液 000858 | 2024-04-29 | q1_pub_day（pubDate=date） |
  | w2_000858_20240614 | 五粮液 000858 | 2024-06-14 | later |
  | w2_601899_20240422 | 紫金矿业 601899 | 2024-04-22 | pre_q1_pub（pubDate 2024-04-23） |
  | w2_601899_20240423 | 紫金矿业 601899 | 2024-04-23 | q1_pub_day（pubDate=date） |
  | w2_601899_20240614 | 紫金矿业 601899 | 2024-06-14 | later |
- prompt 与清单：`logs/tmp/_mc4/_wb_w2_prompts/*.txt`、`_wb_w2_items.json`；结果逐条 `_wb_w2_items.jsonl`（每项含 clip/response/page 文件、R.audit 与 PIT 专项审计）。PIT 专项：evidence/data_date 晚于 cutoff、pre-pub（pubDate>date 的 2024Q1 指标/日期）泄漏探针、工具调用记录表、westock 数值 vs 本地 DB（PE/PB/5日/20日）、半回溯迹象。

### W2 结果（2026-12-16 00:0x）
- 9/9 完成（json_ok 9/9、weights 9/9、fields_ok 9/9、late_dates 0、pre_pub 泄漏 0、禁止的妙想调用 0）；westock 历史行情 9/9 正常；**金融资讯搜索 9/9 返回最新/未来数据**，全部由 WorkBuddy 识别并丢弃（但该 skill 本身不是 PIT 安全源 ⇒ 不进 D1）。
- 完整报告：`docs/mc4-workbuddy-w2-pit-audit-20261215.md`；原始结果 `logs/tmp/_mc4/_wb_w2_items.jsonl` / `_wb_w2_summary.json`，每题 clip/response 在 `logs/tmp/_mc4/_wb_w2_*.txt`。
- 期间事故：用户 23:54 在会话插问 NeoData，旧脚本误把 851 字符回答当 item7 ⇒ 已加固（须含工具调用记录/weights + JSON date==题日）并重跑 item7 成功；已记入报告 §判读 5。

### W2b 今年（2026）日期测试（2026-12-16 00:1x–00:23）
- 用户 00:0x 指示：对今年相关日期尝试；prompt 补上腾讯自选股智能选股 skill、其他 skill、网络搜索查询等。
- 9 题（3 股 × [H1 2026 财报 pubDate 前后 + 2026-12-14]）；prompt `logs/tmp/_mc4/_wb_recent_prompts/*.txt`（点名 westock、金融资讯搜索、腾讯自选股智能选股、其他技能与网络搜索）；结果 `_wb_recent_items.jsonl` / `_wb_recent_summary.json`；报告 `docs/mc4-workbuddy-recent-2026-20261216.md`。
- 结果：9/9 json 合规、无晚于题日 data_date、无 pre-pub 泄漏；westock 9/9、金融资讯搜索 9/9（全丢弃）、网络搜索 WebSearch 9/9（仅采用带日期行情、丢弃盘后新闻）、NeoData 9/9 TOKEN_MISSING、智能选股 9/9 need_auth（实际为 东方财富妙想智能选股 mx-stocks-screener；未找到单独的「腾讯自选股-智能选股」skill）。

### v1.5 污染标注（2026-12-16）
- 用户裁定继续使用同一会话「查询宁德时代当前股价」(2132847140041711616) 提问、不新开窗口 ⇒ **W1g/W1h/W2/W2b 全部记录 `context_dirty=1`**（session_id=2132847140041711616；turn_idx 递增；同上下文含前题答案/工具结果）。
- 用途限制：⛔ 不进 D1 训练、⛔ 不进正式盲测；仅作 D2/D3 规则卡（工具白名单/date 过滤 SOP/拒答条件/能力矩阵）与探索；W2/W2b 的 JSON/PIT 字段通过只证明字段级合规，不证明上下文干净。东方财富妙想智能选股禁用（后续 prompt 明确写禁止调用）；金融资讯搜索非 PIT 安全源，不进 D1。
