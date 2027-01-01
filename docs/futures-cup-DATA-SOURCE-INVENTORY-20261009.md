> **ARCHIVED** — historical record; links are not maintained and some targets were not shipped.

# ⭐⭐⭐⭐⭐ 数据源总盘点（2026-10-09 00:2x）

> ⚠ 触发者 = 你提醒「还有你之前找到的数据源」
> ⭐ **本文把我找到的【全部数据源】列全** ⇒ ⭐ **并标出哪些还没用** ✓

## 一、⭐⭐⭐⭐⭐ 本地数据库（⚠ 我只用了 2 个 / 10+）

| # | 库 | 大小 | ⭐ 内容 | 状态 |
|---|---|---|---|---|
| **1** | ⭐ `<EXCLUDED_DATA_ROOT>\database\market_data.db` | **15.5 GB** | **115 张表**（期货/股票/基金/债券/因子）| ✅ **主力** |
| **2** | ⭐ `<EXCLUDED_DATA_ROOT>\minute_bars.db` | **10.7 GB** | ⭐ **1 分钟线**（88 symbol · 2016→2026 · 5,674 万行）| ✅ **本轮启用** |
| **3** | ⭐ `database\insider_trades.db` | **170 MB** | ⭐ **内部人交易 148,359 条**（A 股）| ⛔ **未用** |
| **4** | ⭐ `ml_training.db` | **161 MB** | 股票日线 748,289 条（⚠️ 非期货）| ⛔ 未用 |
| **5** | ⭐⭐ **`wigolo\wigolo.db`** | **56 MB** | ⭐⭐ **网页抓取器**：`url_cache` 401 条（**含 markdown**）· `feed_items` · `search_cache` · `domain_routing`（含 **playwright / TLS 指纹**）| ⛔ **未用** |
| **6** | `cache\cache.db` | 45 MB | API 响应缓存 52,596 条 | ⛔ 未用 |
| **7** | `database\convertible_bond.db` | 26 MB | 可转债日线 292,220 条 | ⛔ 未用 |
| **8** | ⭐ `backups\`（13 个库）| **~15 GB** | ⚠️ 历史备份（⚠️ 可回溯旧数据）| ⚠️ 未用 |
| **9** | `gf-quant-articles\` | 0.6 MB | ⭐ **广发金工研报 6 篇**（S1~S6 · html+txt）| ⚠️ 本轮首次读 |

## 二、⭐⭐⭐⭐⭐ Python 接口（⚠ 已装 5 个 / 未装 9 个）

| # | 包 | 版本 | ⭐ 能力 | 状态 |
|---|---|---|---|---|
| **1** | ⭐ **`akshare`** | 1.18.79 | ⭐ **国内期货日线/分钟 · 外盘 · 库存 · 汇率 · 宏观** | ✅ **主力** |
| **2** | ⭐⭐ **`tqsdk`** | **3.10.2** | ⭐⭐ **期货 tick + 1 分钟长历史（2016 起）** | ✅ **本轮启用** |
| **3** | `baostock` | 00.9.30 | 股票/ETF/指数 | ⚠️ 未用 |
| **4** | `tushare` | 1.4.29 | 全市场（⚠️ 需 token）| ⚠️ 未用 |
| **5** | `requests` | 2.34.2 | ⭐ 原始 HTTP（⚠️ 可绕 akshare 封装）| ✅ 已用 |
| **6** | ⛔ `hikey` | ⛔ **未安装** | ⚠️ 你提到 · 环境无 | ⛔ |
| **7** | ⛔ `mairui` / `itick` / `efinance` / `adata` / `pytdx` / `openctp` / `vnpy` / `ctpbee` | ⛔ **未安装** | — | ⛔ |

## 三、⭐⭐⭐⭐⭐ FinAgent 自己的模块（⚠ 大量未用）

| # | 模块 | ⭐ 能力 | 状态 |
|---|---|---|---|
| **1** | ⭐ `src/data/market/futures_minute.py` | 期货分钟抢拉（⚠️ 只 10 品种）| ✅ 本轮参考 |
| **2** | ⭐ `src/data/market/futures_daily.py` | 期货日线（tqsdk）| ⚠️ 未直用 |
| **3** | ⭐⭐ **`src/data/overnight.py`** | ⭐ **A50 / CNH / 纳斯达克**（新浪免费）| ⛔ **未用** |
| **4** | ⭐ `src/data/overseas_macro.py` | ⭐ **美债收益率 / 美国 CPI**（akshare）| ⛔ 未用 |
| **5** | ⭐ `src/data/futures.py` | 股指期货**基差**（IF/IC/IH vs 现货）| ⛔ 未用 |
| **6** | ⭐ `src/data/macro.py` | 宏观 | ⛔ 未用 |
| **7** | ⭐ `src/data/money_flow.py` | 资金流 | ⛔ 未用 |
| **8** | ⭐ `src/data/northbound_fetcher.py` | 北向资金 | ✅ 已用（库表）|
| **9** | ⭐ `src/data/margin_fetcher.py` | 两融 | ✅ 已用 |
| **10** | ⭐ `src/data/policy_position.py` | ⚠️ 政策定位 | ⛔ 未用 |
| **11** | ⭐ `src/data/environment*.py` | ⭐ 市场状态 | ⚠️ 已用（库表）|
| **12** | ⭐ `src/data/universe.py` | 票池 | ⛔ 未用 |
| **13** | ⭐ `src/agent/auction_collector.py` | ⭐ **集合竞价**（tqsdk）| ⛔ 未用 |
| **14** | ⭐ `src/data/pipeline.py` / `prefetch.py` / `backfill_state.py` | 采集管线 | ⛔ 未用 |

## 四、⭐⭐⭐⭐⭐ 已用的 12 张表（market_data.db）

| 表 | 用途 |
|---|---|
| ⭐ `futures_daily` | ⭐ **主力**（88 主连 · 日线）|
| ⭐ `futures_member_ranking` | 会员持仓（1,600 万行）|
| `index_daily` · `stock_daily` · `bond_daily` · `fund_daily` | 跨市场 |
| `northbound_flow` · `margin_trading` | 资金面 |
| `limitup_pool_ths` · `block_trades` · `analyst_rating` | 情绪 |
| `observation_factor_pnl` | ⭐ 因子库 PnL（从中学到 `dt_inst_net`）|

## 五、⛔ 未用但**可能有价值**的 8 个（⚠ 按价值排序）

| 序 | 源 | ⭐ 能补什么 |
|---|---|---|
| **1** | ⭐⭐⭐ **`widget\wigolo.db`** | ⭐ **网页抓取能力**（⚠️ 含 playwright/TLS 指纹）⇒ ⭐ **可抓外盘/新闻/研报** |
| **2** | ⭐⭐⭐ **`src/data/overnight.py`** | ⭐ **A50 / CNH**（⚠️ A50 是 A 股前瞻 ⇒ ⚠️ 与我无关；⚠️ 但**方法可移植**到期货）|
| **3** | ⭐⭐ **`src/agent/auction_collector.py`** | ⭐ **集合竞价**（⚠️ 可测 21:00/09:00 竞价强度）|
| **4** | ⭐⭐ **`observations_auction`**（市场库）| ⚠️ **只覆盖 A 股** ⇒ ⛔ 对期货无用 |
| **5** | ⭐⭐ `insider_trades.db` | ⚠️ A 股内部人 ⇒ ⛔ 对期货无用 |
| **6** | ⭐ `gf-quant-articles` | ⭐ **方法学参考**（⚠️ 广发金工框架）|
| **7** | ⭐ `convertible_bond.db` | ⚠️ 可转债 ⇒ ⛔ 对期货无用 |
| **8** | ⭐ `backups\` | ⚠️ 历史快照（⚠️ 可用于"当时看到什么"的回溯）|

## 六、⭐⭐⭐ 所以【最该补】的两项

| # | 项 | 为什么 |
|---|---|---|
| **1** | ⭐⭐ **`wigolo.db`（网页抓取）** | ⭐ **这是唯一能补"外盘新闻/研报/宏观"的通道** ⇒ ⚠️ 且**它已建好**（含反爬设施）|
| **2** | ⭐ **`auction_collector.py`** | ⭐ **集合竞价**是分钟数据的补充（⚠️ 21:00/09:00 的竞价强度）|

## 七、⚠️ 诚实说明：⛔ 大部分"未用"的源**对期货大赛无用**

| 源 | ⚠️ 为什么无用 |
|---|---|
| `insider_trades` · `stock_daily` · `convertible_bond` · `ml_training` · `observation_auction` | ⛔ **都是 A 股** ⇒ ⛔ **而大赛只做期货** |
| `northbound_flow` · `margin_trading` · `limitup_pool` | ⚠️ 已测 ⇒ ⛔ **对商品无预测力**（t<1.8）|
| `hikey` | ⛔ **未安装** |
⇒ ⭐⭐ **即：⭐ 真正的未开发富矿只有【`wigolo.db` 网页抓取】** ✓
