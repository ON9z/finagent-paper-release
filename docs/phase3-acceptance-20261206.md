# 第三期验收：智能选股 / 实时分析 / 多维预测 / 问财问答（2026-12-06）

范围：第三期四块能力的模块级与真实库验收。**未注册任何计划任务**（按裁决逐项等用户点头），
未下单、未写交易库、未改 `web_server.py`。

## 交付与提交

| 块 | commit | 说明 |
|---|---|---|
| S1 选股 | `05589a9f` + `5ee13fdf` | PIT 过滤、覆盖率闸、逐项贡献；`ScreenSpecInvalid/ScreenDataError`；qfq 前收不作 0.01 取整 |
| S2 候选注入 | `f8fceb79` | 开启时 PM 候选被 screened top-10 **替换**；集合外提案硬拒；记录 enabled / in_set 计数 |
| S3 实时监测 | `ffe4f358` | 5 条规则；滑动安静窗；`no_minute_data` ≠ 无异动；默认不推送 |
| S4 面板 | 随 S1/F1 写入 | `logs/research/panel/{selection,realtime,forecast,forecast_scores}.json` |
| F1/F2 预测 | `5e8c7328` | 四目标、t+1 开盘起算、按 horizon 评分、split-conformal、BSS |
| A1/A2 问答 | `1ae4a394` | 版本化指标层、规则路由、本地事实/排名/新闻、问财→妙想→本地选股、注入拒绝、8897 只读 |

## 真实库读数

- **选股**（2026-12-04，main，120 日窗口）：面板 382,693 行；覆盖率 1.0；top 20 输出；
  预估 `meta.survivorship_bias=true`（行业/ST 为当前快照）。
- **实时**（2026-12-04 14:30 回放）：322,424 根分钟线（3 s）；首次扫描 emit 50、suppressed 21
  （当日上限 50）。⚠ 首个扫描会顶到上限，推送默认关闭；阈值需在实盘观察一周后调。
- **预测**（as_of 2026-11-19，h=5，n=50）：`rank` 方向命中 0.18、Brier 0.584、
  **BSS −6.93**、分位覆盖 0.82（名义 0.80）、vol MAE 0.0268。固定符号基线在这个样本上
  **确实没有技能**——这是如实结果，不是缺陷；不许拿它当 alpha。
- **问答**：真实 8897 端口起服务；`600000 最近涨幅` ⇒ 200 / 4 条事实 / `local_metrics`；
  `drop table stocks` ⇒ 400。

## 测试

`tests/test_selection_screener.py`、`test_selection_advisory.py`、`test_realtime_watch.py`、
`test_forecast.py`、`test_ask.py`、`test_llm_proposal.py`、`test_org_daily_sidecar.py`
⇒ **143 passed**。组织侧默认路径逐字不变（S2 关闭时无 `selection_*` 键）。

## 已知限制 / 待办

1. 实时首个扫描会顶到 50 条上限；推送默认关闭，阈值与合并策略待观察后调。
2. 预测是固定符号的确定性基线，BSS 为负；不接交易，仅记录。
3. 问答当前**规则路由**（无 LLM）；远端问财/妙想依赖密钥，缺失时回落本地规则并在 `engine` 标注。
4. 行业/ST 无 PIT；选股输出不得当历史标签。
5. 四个计划任务（选股 18:30、预测 18:40、盘中监测、问答服务）**尚未注册**，等逐项批准。
