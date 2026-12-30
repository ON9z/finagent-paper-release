# FinAgent 研究公测指南

## 这是什么

FinAgent 是一个**单租户、只读、纸面研究**的 A 股研究工作台：量化投研、策略研究、
因子研究、智能选股、实时监控、多维预测、账户审计与归因。公测只展示研究产物，
**不下单、不写库、不构成投资建议**。

## 公测边界

- 一个安装、一个 SQLite 数据集、**没有用户账号/角色/多租户隔离**。
- 只读网关只代理 `logs/research/panel` 的白名单产物；不代理 `web_server.py`（8888）。
- 不开放自然语言下单、订单接口、调度启停、自由 Text-to-SQL。
- 数据可能延迟、缺失、被前向填充；每张卡片必须看 `as_of`。
- `WEAK_PASS` 不是强策略；`no_eligible` 表示分配器没有合格策略，不是故障。
- 预测是固定符号基线，当前 5 日 BSS 为负；记分卡会如实 fail。

## 入口

操作者在本机启动（本期默认 loopback；不装 Tailscale/Cloudflare）：

```bash
py -3.11 -m scripts.beta_gateway --host 127.0.0.1 --port 8900
```

- 默认只绑 `127.0.0.1:8900`；⛔ 不绑 `0.0.0.0`。
- `8888` 必须被防火墙挡在非 loopback 之外；网关不替代这道边界。
- ⚠ 防火墙不阻止**本机浏览器**访问 `127.0.0.1:8888/api/run_daily`；
  网关页面/API 不链接、不代理 8888。
- 邀请码由操作者生成；只存 SHA256，不写入日志。
- 程序化 API 用 Bearer key；见 `docs/research-api.md`。

## 详情页与 API

- `/`：对话工作台（catalog 只读问答；不执行 SQL、不调 LLM、不生成策略）。
- `/overview`：原总览面板（KPI、选股/预测、digest）。
- `/realtime`：只读盘中轮询产物；`as_of`/`status`/counts/age；
  `no_minute_data` 或文件缺失都**不是**安静市场。
- `/forecast?h=1|5|20`：多维预测；未成熟 horizon 只显示 pending 原因。
- `/experiments`：实验台账（判决/机制族筛选）。
- `/builder`：手动策略草稿工坊（导航隐藏，从对话产物进入）。
- `/settings`：访客自带模型 key（BYOK）；key 只存浏览器，本服务不接触。
- 对话：生成统一入口；`GET /api/v1/route?q=` 决定问答还是生成。
- `/factors`：61 个原子因子 + 63 条注册状态（如实显示 `live=0`）。
- `/strategies`：策略版本、verdict、DSR/PBO、`paper_ready`；
  `observing3_pilot v2` 虽 `validated` 但 `paper_ready:false`
  （`protocol_hash_mismatch`）。
- `/paper`：账户 NAV/现金/持仓数/风险聚合；`paper_pending` 不是业绩。
- `/notebooks`：只写本地说明；`/api/v1` 只读 JSON/CSV，见
  `docs/research-api.md`。
- `/about`：范围、数据源、免责声明。

页面已统一为浅色数据台（侧栏 + KPI + 卡片 + 可滚动表格），
中英切换默认中文；数据描述保留原文。设计与组件见 `docs/ui-guide.md`。
静态站同时生成中文基础页与 `.en.html` 英文页。

## 公网展示（HF Static Space）

静态公网只发**派生快照**：选股 top10、预测、策略摘要、纸面账户汇总。
没有后端、没有登录、没有 API key。构建与发布见
`docs/modelscope-studio.md`（国内优先）或 `docs/hf-space.md`。

动态只读 API/页面走 ModelScope Docker Studio，见
`docs/modelscope-docker.md`；镜像只含脱敏 catalog，secret 用平台 Secrets。
首笔成交未验收前不部署。

## 每天看什么

1. `digest`：check 状态、failed/warned；alert 不等于系统坏了，先读原因。
2. `selection` / `validated3f`：默认选股与三因子并行研究盘；看 coverage、top10、
   `survivorship_bias` 与 `analyst_report_max_date`。
3. `structure`：宽度/情绪/行业题材雷达。
4. `forecast` / `forecast_scores`：horizon、样本量、BSS；负技能是记录，不是推荐。
5. `paper`：纸面账户 NAV/持仓/成交；成交必须能在 `sim_trades` 找到。
6. `strategy`：策略库状态；`WEAK_PASS` 标弱，不自动分钱。
7. `allocator`：`no_eligible` 是合法状态；只有 ≥20 快照且显式 opt-in 才可能分配。
8. `risk_gate`：默认 shadow，只记录不阻断。

## 数据与合规

- 数据来自 Sina、Tencent、Baostock、akshare、Tushare、zzshare、Eastmoney、THS、
  问财/妙想、Mairui、iTick 等；各自有条款和频率限制。
- 仅用于个人研究，**禁止转售、再分发数据库/备份/logs**。
- 不构成投资建议；纸面/模拟结果不代表未来收益；LLM 输出可能出错。
- 单租户：没有用户隔离；不要多人共用同一实例做相互隔离的“账户”。

## 失败时

- 09:50 策略盘 `DEFERRED`/`late_execution`/`skipped_no_live_price`：看
  `logs/research/FinAgent_StrategyPaper.log` 与 `paper_daily/<date>.json`。
- 任务 result 0 不是成交证据；必须看 `sim_trades`/`sim_positions`。
- 网关 503：容器里读不到本地 `panel/<name>.json` 且 8899 上游不可用；
  网关只读，不自动重启上游。本地 panel 优先，不依赖 8899。
- 任何凭据/邀请码都不要贴到页面、日志或 issue。
