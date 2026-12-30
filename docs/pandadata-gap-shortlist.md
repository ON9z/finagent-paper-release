# PandaData 缺口短清单（panda_data 0.0.12 → FinAgent）

日期 2026-09-16 · 账号等级 T0 入门（每日 5G + 每分钟 300 次）· 前置待实测=模块购买权限

> 契约来源：`~/.pandadata_skill`（quantskills/skill-pandadata-api，218 方法 / 9 域，doc-only 免凭证可查）。
> 本清单只列「FinAgent 现有源覆盖不到的真空」，按对现有信号的边际贡献排序。

## P0 — 期货（替代 tqsdk 09-29 到期 + 喂期现基差信号）

| 方法 | 填什么 |
|---|---|
| `get_future_daily` / `get_future_min` / `get_future_detail` / `get_future_dominant` | 期货日线/分钟/基本信息/主力合约 —— **直接替代 tqsdk（09-29 到期）** |
| `get_future_basis` | 期现基差 → 喂 [[finagent-futures-basis-signal]]（深贴水→未来20日涨；IM 翻号=雪球对冲） |

## P1 — 期货 DeepView 席位（现有源真空）

| 方法 | 填什么 |
|---|---|
| `get_broker_netmarg` / `get_broker_grade` / `get_future_netposi_rank` | 席位净持仓保证金 / 席位评级 / 商品净持仓多空榜 |
| `get_future_term_structure` / `get_future_warehouse_receipt` / `get_future_inventory` | 期限结构 / 仓单 / 库存 |
| `get_future_net_flow` / `get_broker_flow_daily` | 净资金流 / 席位每日大资金流动 |

## P2 — 宏观（堵宏观贵金属盲区）

- `get_macro_*`（50+ 指标：具体缩写→指标名映射待 `search_api_docs.py --method get_macro_<x>` 逐条查，不凭记忆猜）→ [[finagent-macro-gold-blindspot]]

## P3 — 因子库（喂 #352 死磕挖掘）

- `get_factor` / `get_adj_factor` —— PandaAI 自家因子库

## P4 — 公司行为（补 #267/#268 数据墙）

- `get_repurchase`（回购）/ `get_stock_pledge` + `get_stock_pledge_stat`（质押）/ `get_stock_shareholder_change`（增减持）/ `get_restricted_list`（限售解禁）/ `get_fina_forecast`（业绩预告）

## P5 — 期权 / 港美股（新域，需先有用例）

- 期权：`get_option_daily` / `get_option_implied_volatility` / `get_option_risk_indicators`
- 港美股：`get_hk_daily` / `get_us_daily` / `get_hk_detail` / `get_us_detail`

## 已覆盖（不接）

A股日线/复权/分钟/指数/概念/行业/龙虎榜/融资融券/沪深股通/大宗/股东户数/分红/财务三表 —— tushare/akshare/baostock/东财/同花顺已覆盖，低边际。

## 下一步

1. 用户自行 `pip install panda_data && init_token(...)`（密码不经过我）。
2. 测 P0 的 `get_future_daily` + `get_future_basis` 是否在 T0 权限内返回数据（验证模块访问）。
3. 按 P0→P5 顺序接线，期货优先（09-29 tqsdk 到期有硬期限）。
