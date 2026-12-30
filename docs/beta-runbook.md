# FinAgent 公测 runbook（功能冻结后）

> 自本期起**不再新增页面/功能**；只做数据质量、运维与安全修复。

## 界面结构（2026-12-09 起）

- 侧栏分组：工作台（对话/会话/总览/智能体）→ 研究（因子/策略/实验/回测）
  → 交易（纸面/选股/实时/预测）→ 系统（研究/状态/关于）。
- `/agents`：多智能体团队只读视图（角色/权限/同步点/最新决策链/产物/
  教训/订单投影）；shadow/paper，公网不触发 Agent，`REJECTED` 不是成交。
- `/method`：选股/预测的计算口径与已知限制（对话问“选股怎么选/预测怎么算”）；
- 对话输入 `/` 打开命令面板：因子状态、策略指标、回测、今日选股、
  预测技能、新因子/新策略假设、设置、状态；纯前端，无写操作。

## 每日检查（5 分钟）

1. 打开 `/status`，看四项：
   - 选股·盘前 / 盘中：`as_of_data` 是否为上一交易日；盘中 `as_of_quote` 是否 13:00；
   - 选股·收盘：`as_of` 是否为最近交易日；
   - 纸面账户：`paper_status=filled` 且持仓数与 `/paper` 一致；
   - 智能体同步：`done=total`；未跑完看 `/agents` 的同步点与缺失步骤；
   - 数据健康 / 预测记分卡：`alert` 与 `偏旧` 是否可解释（预测 h5 为负是记录，不是故障）。
2. `/realtime`：`age` 是否在轮询间隔内；`status=ok` 且 `folded` 增长属正常。
3. `/selection`：盘前/盘中/收盘三 tab 的 `as_of` 不要混用。

## 选股 DEFERRED

- 现象：`/status` 显示 `DEFERRED`，或日志 `MEMFLOOR_ABORT available<1500MB`。
- 处理：先看当时可用内存与是否有大任务在跑；**不要**下调内存地板、
  不要新增重试循环。等下一个窗口或空闲时段重跑：
  ```bash
  py -3.11 -m scripts.run_selection_window --mode premarket
  py -3.11 -m scripts.run_selection_window --mode intraday
  ```
- 旧名单会保留；页面显示原因，不显示假 0。

## 数据/产物重建

```bash
py -3.11 -m scripts.run_paper_audit --date YYYY-MM-DD
py -3.11 -m scripts.build_research_catalog      # 含 stock_names / factor_usage
py -3.11 -m scripts.beta_snapshot
py -3.11 -m scripts.build_backtest_gallery      # 回测展示（较慢）
py -3.11 -m scripts.build_static_site --out dist/hf_space
py -3.11 -m scripts.build_static_site --out dist/ms_studio
py -3.11 -m scripts.build_docker_bundle
```

## 草稿落地（本机）

公网 `/builder` 或对话产物下载 JSON 后：

```bash
py -3.11 -m scripts.adopt_draft --spec draft.json --name my_strategy \
    --hypothesis "一句话假设" --confirm
```

- 默认 dry-run；`--confirm` 才注册协议/策略并跑预注册回测。
- 会消耗该机制族的试验预算（DSR 的 `n_trials` 如实累计）。

## 实时任务与内存地板

- `FinAgent_Realtime_Watch_5m` 每 5 分钟运行，`--session-only` 只在
  09:30–11:30 / 13:00–15:05 执行（15:00–15:05 为收盘补扫窗口，
  任务实际在 `:40` 启动，否则 15:00 那次会被跳过）；任务设置为
  `IgnoreNew`，不会叠跑。收盘后页面显示最后扫描快照，不自动刷新。
- 旧的 `FinAgent_Realtime_Watch` 已禁用；保留 5 分钟任务即可。
- 预测任务链：`FinAgent_Forecast_Daily`（21:25，h5 面板）→
  `FinAgent_Fcst_H1H20`（21:30，h1/h20）→ `FinAgent_Fcst_Score`（21:35，
  scorecard）；后两者需按 `scripts/research_schedule.py` 注册。
- 收盘选股写 canonical `selection.json`；盘前/盘中只写
  `selection_premarket.json` / `selection_intraday.json`，不再覆盖收盘名单。
- 内存地板按任务分级，避免训练作业常驻时挤爆 16 GB：
  盘前/盘中/预测 `1000/400`；收盘选股 `700/450`；Digest `500/300`；
  Basket `600/300`。若仍被 DEFERRED，先查内存，⛔ 不再压低。

## 全站 QA 清单（发布前/改动后）

19 条路由：`/`、`/overview`、`/agents`、`/workflow`、`/factors`、`/factors/<name>`、
`/strategies`、`/strategies/<name>/compare`、`/paper`、`/paper/<account>`、
`/selection`、`/realtime`、`/forecast`、`/backtests`、`/backtests/<id>`、
`/experiments`、`/status`、`/settings`、`/about`。

- 390/768/1440 三档 `body.scrollWidth == innerWidth`；
- 标题、副标题、`as_of`、免责声明；
- 空态/DEFERRED 不显示 0；
- 中英切换保留路径；
- 会话菜单浮层不裁剪；删除确认在最上层。

## 安全

- 不把任何 key 写进仓库/镜像/`ms_deploy.json`；
- `/api/v1/builder/llm` 的 key 只在服务端 env；访客 BYOK 只存浏览器；
- 打包后若 `FINAGENT_LLM_API_KEY` 出现在 bundle 中，构建脚本会拒绝产物。

## 线上平台

- 直接访问 `*.ms.show` 返回 403 `10010101007` 是平台访问闸，不是应用错误；
  以 Studio iframe 内页面为准。
- 构建日志空白 >10 分钟：记 build id，停构建、重建空间或换低峰，
  ⛔ 不写成代码问题。

## Beta 退出条件（全部满足才结束公测）

1. 连续 5 个交易日 `/status` 无未解释的 DEFERRED；
2. 纸面审计每日 `filled`，`/paper` 持仓/成交与 DB 一致；
3. 无凭据/路径/逐笔泄漏告警；
4. 线上 11 条核心路由与 `X-FinAgent-Key` 持续可用；
5. 回测展示与策略库数据一致（名称/版本/区间）。
