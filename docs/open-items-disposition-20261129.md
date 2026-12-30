# 24 条未收口 · 处置表（2026-11-29）

> **只读处置建议，⛔ 不改账本、⛔ 不批量关、⛔ 不把未过闸包装成通过。**
> 依据：`scripts/ledger_truth.py`（630 = 383 closed + 55 not_todo + 36 unknown + 24 open + 132 third_state）。
> **9 条 MC-4 已划给另一窗口**；本文只处理 15 条产品/工程侧。

## 一、处置口径

| 处置 | 含义 |
|---|---|
| **DO** | 可自推：有明确判据与证据路径，直接做 |
| **DECIDE** | 需用户一句话裁决（口径/授权） |
| **DEFER** | 有明确到期日或外部前提；保留提醒，不现在动 |
| **BLOCKED** | 被另一个未完成项阻塞；记录依赖 |
| **HANDOFF** | 归属另一窗口（MC-4） |
| **RETIRE** | 前提已消失/已修完；附证据后可关 |

## 二、产品/工程侧（15 条）

| ID | 对象 | 处置 | 证据/判据 | 下一步 |
|---|---|---|---|---|
| A135 | A8/#128 残留三条（备份/密钥 ACL + minute_bars 还原演练） | **DO（演练完成）** | `minute_bars.db` 一致性快照 **13,856,505,856 B / 41.6 s**；`integrity_check=ok`（15 表）；演练副本已删除（用户 2026-11-29 授权），活库 `<EXCLUDED_DATA_ROOT>\minute_bars.db` 完好 | `.env` ACL/加密仍待定 |
| A80 | N2 覆盖率地板审查条款 | **DEFER** | 账本 `A80`；到期 2027-03 | 到期日复核，保留提醒 |
| A137 | A 股线否定结论逐项复核 | **DO**（分批） | 账本 `A137`；`docs/mc4-negative-result-audit-20261028.md §二.3 第2条` | 先做否定结论清单（按族/年份），再逐条复核；不与 MC-4 判决混算 |
| A95 | `factor_env_map.run()` 生产者跑不完 | **DO（部分完成）** | 账本 `A95`；`param_tuner._bt_for(h)` 复用已落地（44 次全表载入 → 1 次），`tests/test_param_tuner_reuses_backtester.py` 3 passed | 端到端 5 min / 5 GB 未实测（内存风险）；⛔ 不闭 |
| A87 | 时间门禁 466 交易日到期点 | **DEFER** | 账本 `A87`；原登记处 `A57` | 到期复核，保留提醒 |
| 24 | 成本口径 B/C 未重跑(#362) | **BLOCKED** | 账本 `24`；依赖 `#362` | 等 `#362`；在此之前成本层结论标「不可用」 |
| 45 | PEAD 补 ann_date 后重测 | **DO** | 账本 `45` | 补 `ann_date` → 重跑 → 过既有闸门才更新结论 |
| 106 | 数据路中低 6 项 | **DO**（拆 6） | 账本 `106`：datalen=500 静默截断 / cache 淘汰算错 / itick min(t) / 残bar 缓存 / 北交所地址 / akshare 列契约 | 每项一条小测试；优先「静默截断」与「cache 淘汰」 |
| A179 | 分钟模型「考虑 n 维因素」重新设计 | **DEFER** | 账本 `A179`；属新设计立案 | 不在本期；需要独立 spec + 判据 |
| W59 | 成本/容量附条件 | **DEFER** | 账本 `W59`；①②③ 前提当前不可用 | 前提恢复后重评 |
| W26 | W24 三条补正 + 措辞错误 | **DO/RETIRE** | 账本 `W26` | 逐条核对是否已修；已修则附证据 retire，未修则补正 |
| W41 | A54 子项 E-1：Step 3.5 口径 | **DO（已获点名，卡 PIT 前提）** | 账本 `W41`：用户 2026-10-07「准」；原文 `D12-OUT-D5.md:128` 只确认该子项活着，具体口径在 A54 大格 | 先回 A54 原文取 Step 3.5 口径 + 确认 PIT 前提；未实施，⛔ 不猜 |
| W57 | P3 普查：212 条已建未使用，48 条属已证伪族 | **DO** | 账本 `W57`（转述，未独立复算） | 先复算 48 条清单，再给 retire 候选；不批量关 |
| W62 | 凭感觉写时刻（超前 15–25 分钟） | **DO/RETIRE** | 账本 `W62` | 核对现行写法是否已改；已改则 retire，未改则修 |
| W72 | llm-distill 四条预测核对日 | **DEFER/HANDOFF** | 账本 `W72`；ollama 未运行 | ollama 可用后复核；与 MC-4 线协调 |

## 三、MC-4 侧（9 条，HANDOFF）

`A133 · A140 · A144 · A145 · A149 · A157 · A159 · A160 · A161`

- **归属**：另一窗口（用户 2026-11-29 明确「模型侧（MC-4）交给另一个窗口」）。
- **本表不做任何判定**，也不把这些条目的读数写进产品线结论。
- 交接文档：`docs/superpowers/specs/2026-11-29-finagent-complete-agent-design.md` §12.1。

## 四、第三态/unknown（132 + 36，单独处理）

- `scripts/ledger_truth.py --non-closed-only --csv logs/tmp/ledger_triage_20261129.csv` → **192 条**。
- 第三态 132 条按用户 2026-10-31 裁决（账本 `A93`）**单列**，既不计 done 也不计 open。
- 36 条四值 unknown 与 132 条第三态**不是同一个量**，⛔ 勿相减。
- 处置方式：逐条读格 → `investigating` → 结论（closed / open / risk_accepted / retire）；**禁止 unknown 直接关**。

## 五、本轮不做

- 不改任何账本格（`_ledger_edit.py` 未运行）。
- 不批量关闭第三态/unknown。
- 不启动 `web_server`（会部署在飞改动；需干净窗口）。
- 不碰 MC-4 训练/评测（另一窗口在跑 `_q_decomp2` / `_q_trunc`）。

## 六、数据面回补（2026-11-29）

- **缺口实测**：`stock_daily` 11-16..11-27 每天约 1,290 行（正常约 7,100）；`stock_daily_qfq` 停在 11-13。
- **`stock_daily`**：用现有 Baostock 客户端，按 11-13 全宇宙（7,118 只）回补 11-16..11-27；UPSERT 只更新 OHLCV，保留估值列。
  - 驱动：`logs/tmp/_backfill_stock_daily_gap_20261129.py`
  - 日志：`logs/tmp/backfill_stock_daily_gap_20261129.log`
  - 实测速率：0.23 s/只，ETA ~23 min，errs=0（1,100/7,118 时）。
- **`stock_daily_qfq`**：等 `stock_daily` 完成后跑 scheduler 自己的 Tushare 兜底：
  - `python -X utf8 backfill_qfq_tushare.py --fresh --days 20`
  - `python -X utf8 backfill_qfq_tushare.py --commit`
  - `--commit` 用 `INSERT OR IGNORE`，已存在的 11-13 及以前保持不动。
- **验证**：每天 `count(*)` 回到约 7,100；复跑 `tests/test_daily_by_date_does_not_silently_truncate.py::test_the_hazard_is_live_not_imaginary`。

### 六.1 补齐结果（2026-11-30 00:xx）

| 域 | 结果 | 说明 |
|---|---|---|
| `stock_daily` | ✅ 11-16..11-27 每天 ~7,030 行 | Baostock 全宇宙 7,118 只，69,353 行，errs=0 |
| `stock_daily_qfq` | ✅ 11-16..11-27 ~5,217 行/天 | Tushare `--fresh --days 20` + `--commit`（+52,173 行）；Baostock 正在补 ETF/基金余量 |
| `index_daily` | ✅ 10 个指数/天，到 11-27 | Tushare `pro.index_daily`，100 行 |
| `margin_trading` | ✅ 11-06..11-26（15 个完整日） | Tushare margin（SSE+SZSE，单位=元）；11-27 只有 SSE，SZSE 未发布 |
| `money_flow_daily` | ⏳ 后台跑 Sina 全量 | `backfill_money_flow_sina.py --clear-progress` |
| `limitup_pool_*` | ⏳ 后台跑 mairui 三池 | 依赖 `index_daily`，已就绪 |
| `minute_bars` | ✅ **可补，运行中** | 接口 = `scripts/backfill_minute.py`（Sina `CN_MarketData.getKLineData`，`scale=5`，`datalen=1023`≈35 天，写 live `minute_bars`，`INSERT OR IGNORE`，`_backfill_progress` 续跑，≈24 req/min）；已启动全宇宙 11-16..11-27，ETA ~5h；其他源见 `src/utils/negative_claim_gate.py` 的 `minute_bars` 注册表（Baostock 5min / Tushare `stk_mins` / akshare 东财） |
| `northbound_flow` | ⛔ 设计停更 | 2024-08-19 起停止披露（用户 2026-09-22 指令，历史保留） |
| `itick_daily` | ⛔ 源到期 | token 401，无法补 |
| `etf_premium_daily` | ⚠ 已知 N12 | 三层静默失败，独立缺陷；不在本轮回补范围 |
| `futures_daily` | ⚠ 另一条线 | 期货 M2 由另一窗口维护；`futures_daily` 是通用日线表，⛔ 不混入 A 股结论 |
