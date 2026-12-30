# MC-4 PIT 口径映射与跨源差异台账（v1.5，2026-12-16）

> 目的：把「同日同股不同源数字」的原因写死，先统一口径/隔离，再谈蒸馏与训练。本文件是 `docs/mc4-distill-training-framework-20261215.md` §2（v1.5）的落地件。
> 现状（实测）：
> - `<EXCLUDED_DATA_ROOT>/database/market_data.db` 有 `stock_daily`（不复权 OHLCV）、`stock_daily_qfq`（前复权 OHLCV+pe_ttm+pb+total_mv）、`stock_daily_qfq_adj`（**仅覆盖 2026-11-09~2026-12-15，27 行/股**，600519 adj_factor=8.6469）、`finance_pit`（statDate/pubDate/payload_json）、`money_flow_daily`、`analyst_rating`、`apocdata_announcements`（覆盖 2026-05-18 起）等。
> - `logs/tmp/_mc4/_wb_w2_items.jsonl` / `_wb_recent_items.jsonl` 与 WorkBuddy 答案给出 westock 历史值用于对照。

## 1. 字段主源与口径（v1.5 起强制执行）
| 字段 | 主源（唯一） | 公式/口径 | 容差/隔离线 | 备注 |
|---|---|---|---|---|
| 收盘价/涨跌（历史） | `stock_daily` raw close + 同表 `change_pct` | raw close；日涨跌用 pre_close 重算并核对 change_pct | 同源 1e-6；跨源 >0.5% 隔离、0.1–0.5% 人审 | ⚠ `stock_daily_qfq` 前复权价不是 as-of 因子（见 §2），未修前**不进入 D1 价格字段** |
| 前复权价 | `stock_daily_qfq` | 仅在有 as-of 复权因子版本时允许 | 同上 | 当前 `stock_daily_qfq_adj` 仅 2026-11-09 起 ⇒ 2024–2026 历史段无法证明 as-of |
| PE_TTM / PB | 需先统一：暂以本地 DB 为“内部口径”，westock 为“外部对照” | PE_TTM=price_TTM/EPS_TTM；PB=price/BVPS；必须标明 TTM/MRQ、归母/合并、股本、币种、摊薄 | **>0.5% 隔离、0.1–0.5% 人审**（旧框架 3–10% 过松，作废） | 跨源不得混算排名；差异进 `cross_source_diff` |
| 总市值/成交额/换手 | `stock_daily_qfq`（与 `stock_daily` 交叉） | 元；手/股换算写清 | 同源 1e-6；跨源 0.5% 隔离 | WorkBuddy 表里有「约 1.95 万亿」等四舍五入，不算精确值 |
| 资金流主力净额 | `money_flow_daily` vs westock fund flow | 字段/单位/定义分别登记（DB 原表单位 vs westock 元） | ⛔ 不直接跨源比较；只做方向/符号核对（0 容差仅同源） | 实测 600519 2024-06-14：westock −218,410,869.81 元 vs DB main_net=−7.0（原表单位） |
| 财务指标（ROE/净利率/营收/净利/现金流） | `finance_pit.payload_json` | 先按 `pubDate<=as_of` 过滤，再取 `statDate` 最新；盘后公告次日可得（ann_time>16:00→next trading day） | 同源 1e-6；叙述按有效数字 | 缺失年报的公司必须标 unknown 或补齐 |
| 分析师评级 | `analyst_rating` | report_date≤as_of 且近 90 日计数 | 同源 | 未来评级禁止 |
| 指数 | `index_daily` | close/change_pct/pe/pb≤as_of | 同源 | 上证 000001 / 创业板 399006 |
| 公告 | `apocdata_announcements` | 覆盖 2026-05-18 起；之前 unknown | 同源 | ⛔ 用记忆补公告 |

## 2. 已验证的跨源差异（实测，2026-12-16）
| 股票/日期 | 字段 | 本地 DB（口径） | westock（口径） | 差异 | 处置 |
|---|---|---|---|---|---|
| 600519 2024-04-26 | close | `stock_daily` 1709.43（raw）；`stock_daily_qfq` 1553.50（前复权） | 1575.09（westock 前复权？） | westock 与两者均不同；raw/qfq 因子≈0.9088；westock/raw≈0.9215 | ❗ 先隔离价格字段；查 westock 复权基准日/因子；不得直接用于 D1 |
| 600519 2024-06-14 | close | raw 1555.00；qfq 1413.16 | 1420.66 | 同上（不同复权基准） | 同上 |
| 600519 2024-04-26 | PE_TTM / PB | 28.7336 / 9.9569（qfq 表） | 27.53 / 8.96 | −4.2% / −10.0% | >0.5% ⇒ 隔离；finance_pit 该日最新仅 2023Q3（pub 2023-10-21），**缺 2023 年报** |
| 600519 2026-08-14 | PE_TTM / PB | 20.2816 / 6.1928 | 20.60 / 6.68 | +1.6% / +7.9% | >0.5% ⇒ 隔离；DB 财务为 2026Q1（pub 4-25） |
| 000858 2026-08-28 | PE/PB | 22.029 / 2.1686 | 21.22 / 2.34 | −3.7% / +7.9% | 隔离；finance_pit 2026-08-28 最新 Q1（pub 4-30） |
| 601899 2026-08-21 | PE/PB | 14.9743 / 4.6826 | 13.65 / 4.84 | −8.8% / +3.4% | 隔离 |
| 601899 2026-08-24 | PE/PB | 13.5753 / 4.5475 | 13.58 / 4.81 | +0.0% / **+5.8%** | PE 内；PB 仍差 >0.5% ⇒ 隔离 |
| 600519 2024-04-26 / 2026-08-14 / 2026-12-14 | 收盘价（westock vs qfq） | 1553.50 / 1341.99 / 1539.80 | 1575.09 / 1341.99 / 1539.80 | 2026 年 9/9 全一致；2024 年不一致 | 2026 段 raw=qfq=westock；2024 段不可用 qfq 当精确值 |
| 2024/2026 各题 chg_5d | 5日涨跌 | 本地 qfq 计算 9/9 与 westock 在 0.1pp 内 | — | 一致 | 可核（但基于复权价需同基准） |

**finance_pit 覆盖缺口（实测）**：
- 600519：`finance_pit` indicator 只见 2023-09-30→2024-03-31 起，**缺 2023-12-31 年报**（导致 2024-04-26 的 PIT 包财务为 2023Q3 而非最新年报）。
- 000858：同样见 2023-09-30→2024-03-31 起，**缺 2023-12-31 年报**。
- 601899：有 2023-12-31（pub 2024-03-23）等，较完整。
- 处置：D1 语料生成时对 `finance_pit` 缺失报告期显式标 `data_gap: missing_annual_report`；补采/补库前不得用「最新年报」口径去指责 westock；W3 采集先跑 coverage 审计。

## 3. 硬规则（写入 freeze v1.2）
1. `data_date<=题日` 只是必要条件；同时校验 `pubDate<=as_of`（盘后 >16:00 次日可得）与 `ann_time/available_at`。
2. 复权价：没有 as-of 复权因子证明 ⇒ 价格字段 quarantine（R22）；保留 raw close + 复权因子版本；`stock_daily_qfq_adj` 覆盖率仅 27 行 ⇒ 先不可用。
3. PE/PB：跨源差 >0.5% ⇒ 字段隔离；0.1–0.5% 人审；`pit_calibre_map` 不统一前，⛔ 进入 D1 训练/排名（R23）。
4. 资金流/单位/币种/股本单位不统一 ⇒ ⛔ 跨源比较；同源才可 1e-6。
5. 每个 WorkBuddy/DeepSeek/i问财 条目产出一条 `provenance`：field→source→published_at→available_at→artifact_sha；缺则 unknown。
