# 第 0 层输入清单（2026-10-30 实测版 · 只读产出）

> 对应账本行 **`2`**（`docs/backlog-master-20260917.md:2377`，首标记 `开`）的动作：**「先定义第 0 层输入清单」**。
> ⛔ 本件只做**定义 + 盘点**；⛔ 不决定「该扩充哪些」（那是设计决定，归用户）。
> ⛔ 未改 `src/**`、⛔ 未写生产库、⛔ 未改任何账本状态格。

---

## 1. 「第 0 层输入」的定义 —— 取自它自己的组装源（⛔ 不是我编的名单）

`src/agent/factor_generator.py` 的 `_build_prompt()` 组装源只有三样（`:281-322`）：

| 组装件 | 取自 | 行号 |
|---|---|---|
| 数据字典（df 里可引用的原始列） | `fl.raw_columns()` | `:283` → `:304` |
| 已有因子名 | `fl.list_factors()` | `:302` → `:304` |
| 静态铁律文本（4 条 no-look-ahead） | 模块内字面量 | `:305-309` |

⇒ **第 0 层输入 = LLM 写 `compute(df)` 时被允许引用的 `df` 原始列集合**。它的唯一权威是 `raw_columns()`，
  ⛔ 不是任何文档里的名单，⛔ 也不是我口述的。

---

## 2. 实测清单：**53 列 / 10 个族**

命令（可复跑，⚠ 必须用装了 pandas 的解释器）：
```
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 -c """
from src.agent import factor_library as fl
print(len(fl.raw_columns()), len(fl.list_factors()))"""
```
本轮实测输出：`53 48`。

### 结构（4 列）

| 列名 | 含义 | 单位 | 列自带的 caveat |
|---|---|---|---|
| `code` | 股票代码(6位) | - | - |
| `date` | 交易日(YYYY-MM-DD) | - | - |
| `is_st` | 是否ST(涨跌幅限 5%) | - | 仅供排除, 别当 alpha 来源 |
| `delist` | 退市日(前视未来, 仅供回测器剔除, 别引用) | - | - |

### 价格（6 列）

| 列名 | 含义 | 单位 | 列自带的 caveat |
|---|---|---|---|
| `close` | 收盘价 | 元(前复权) | 送转断点(\|日收益\|>30%)已置 NaN |
| `open` | 开盘价 | 元(前复权) | - |
| `high` | 最高价 | 元(前复权) | - |
| `low` | 最低价 | 元(前复权) | - |
| `pre_close` | 昨收价 | 元(前复权) | - |
| `close_nom` | 未复权收盘价 | 元(未复权) | 供与未复权目标价相减, 勿与 qfq close 混用算收益 |

### 量价（4 列）

| 列名 | 含义 | 单位 | 列自带的 caveat |
|---|---|---|---|
| `change_pct` | 涨跌幅 | % | 送转断点已置 NaN |
| `turnover` | 换手率 | % | - |
| `volume` | 成交量 | 股 | 实测为股(Sina口径, amount/volume≈close), 非手; 量比等取比值的因子不受单位影响 |
| `amount` | 成交额 | 元 | - |

### 估值（5 列）

| 列名 | 含义 | 单位 | 列自带的 caveat |
|---|---|---|---|
| `pe_ttm` | 滚动市盈率 | 倍 | 负值=亏损股 |
| `pb` | 市净率 | 倍 | - |
| `pb_bs` | 市净率(baostock 第二源, 与 pb 同 (code,date) 对账 MAPE 2.66%) | 倍 | 2016-01-04 起有值; 与 pb 非同序列, 别混用 |
| `ps_ttm` | 市销率 | 倍 | 仅 2025-08 起有值 |
| `pcf_ncf` | 市现率 | 倍 | 仅 2025-08 起有值 |

### 规模（2 列）

| 列名 | 含义 | 单位 | 列自带的 caveat |
|---|---|---|---|
| `total_mv` | 总市值 | 万元 | - |
| `circ_mv` | 流通市值 | 万元 | - |

### 分类（1 列）

| 列名 | 含义 | 单位 | 列自带的 caveat |
|---|---|---|---|
| `industry` | 申万一级行业 | - | 当前快照(无历史PIT) |

### 机构事件（5 列）

| 列名 | 含义 | 单位 | 列自带的 caveat |
|---|---|---|---|
| `inst_net` | 龙虎榜机构席位净买入额(当日) | 元 | 盘后披露, 用前须 shift(1) |
| `insider_net` | 股东增减持净 signed change_ratio | % | 盘后公告→已映射次日可用(别自己再 shift) |
| `block_wp` | 大宗交易折溢价率×成交额 | %×元 | 盘后披露, 用前须 shift(1) |
| `block_amt` | 大宗交易成交额 | 元 | 盘后披露, 用前须 shift(1) |
| `block_inst_net` | 大宗交易机构专用净买入 | 元 | 盘后披露, 用前须 shift(1) |

### 资金流（3 列）

| 列名 | 含义 | 单位 | 列自带的 caveat |
|---|---|---|---|
| `main_net` | 主力净流入占比(东财口径) | % | - |
| `super_large` | 超大单净流入占比 | % | - |
| `large` | 大单净流入占比 | % | - |

### 基本面（19 列）

| 列名 | 含义 | 单位 | 列自带的 caveat |
|---|---|---|---|
| `roe_avg` | 净资产收益率(平均) | % | - |
| `roe_weighted` | 净资产收益率(加权) | % | - |
| `roa` | 总资产收益率 | % | - |
| `net_margin` | 销售净利率 | % | - |
| `operating_margin` | 营业利润率 | % | - |
| `revenue_growth` | 营收增速 | % | - |
| `profit_growth` | 利润增速 | % | - |
| `equity_growth` | 净资产增速 | % | - |
| `asset_growth` | 总资产增速 | % | - |
| `debt_to_asset` | 资产负债率 | % | - |
| `current_ratio` | 流动比率 | 倍 | - |
| `quick_ratio` | 速动比率 | 倍 | - |
| `eps_diluted` | 稀释每股收益 | 元 | - |
| `bvps` | 每股净资产 | 元 | - |
| `ocfps` | 每股经营现金流 | 元 | - |
| `ths_ebit_lyr` | 营业利润(最近一份**年报**的年内累计值) | 元 | 仅年报(2021Q3~2025Q2 窗口); 已按 pub_date 做 PIT, 别自己再 shift; ⛔ 是年内累计值, 拿两个不同季度相减无意义 |
| `ths_book_lf` | 股东权益合计(最近一份年报, **含少数股东权益**) | 元 | 已做 PIT; ⛔ 非归母净资产, 与 bvps 不同源 |
| `ths_total_debt_lyr` | **总负债**(最近一份年报; 实测 ≡ total_liabilities, ⛔ 非有息负债) | 元 | 已做 PIT; 用它算 EV 会含应付账款等经营性负债 |
| `ths_cash_lyr` | 货币资金(最近一份年报) | 元 | 已做 PIT |

### 研报（4 列）

| 列名 | 含义 | 单位 | 列自带的 caveat |
|---|---|---|---|
| `analyst_score` | 评级共识分(前向填充) | 分 | 已 as-of join, 别自己再 shift |
| `analyst_tp` | 目标价共识(前向填充, 未复权) | 元 | 与 close_nom 同口径 |
| `upgrade` | 调高评级次数(signal_date=盘后次日, 已对齐) | 次 | 已映射 signal_date(盘后→次日), 别自己再 shift |
| `downgrade` | 调低评级次数(signal_date=盘后次日, 已对齐) | 次 | 已映射 signal_date(盘后→次日), 别自己再 shift |

---

## 3. 已有因子：**48 个**（`fl.list_factors()` 实测）

```
ret, rel_ret, sector_ret, sector_rel_ret, turnover_avg, turnover_zscore, vol_ratio, close_pos
ret_vol, gap, pe_ttm, pb, size, ps_ttm, pcf_ncf, dt_inst_net
insider_net, block_premium, block_inst_net, main_net_flow, super_large_flow, roe, roa, net_margin
revenue_growth, profit_growth, debt_to_asset, analyst_rating, analyst_upside, rating_upgrade, moneyflow_surge, smart_analyst
holder_change, max_ret_20, idio_vol, idio_skewness, amihud_illiq, updown_vol_ratio, accrual_proxy, asset_growth
equity_growth, current_ratio, quick_ratio, operating_margin, bm_ttm, sp_ttm, bm_lf, ev_ebit_lyr
```

---

## 4. ⚠ 一处实测到的不一致（**只记录**，⛔ 未改 `src/**`）

`src/agent/factor_generator.py:304` 的提示词字面量逐字：

```python
f"# 已有 28 个因子(避免换写法重复, 新颖性闸门也会拦 |r|>=0.95 的马甲): {existing}

"
```

同一句后面紧跟的 `{existing}` 由 `fl.list_factors()` 渲染 ⇒ 实际列出 **48** 个名字，
而句子说的是 **28**。实测：`len(fl.list_factors()) == 48`。
⚠ 名单本身是 `", ".join(...)` 拼进去的 ⇒ 「名单里有 48 个名字」是**构造性的**（准则 06：恒真项，⛔ 不当证据）；
  有区分度的事实只有一条：**提示词里写死的那个数（28）≠ 同一句里列出的名字数（48）**。

⇒ ⚠ **提示词对模型说的数，与它自己列出的名单不一致**（因子库从 28 长到了 48，字面量没跟）。
⚠ **影响面未测** —— ⛔ 不能断言它会让模型多提重复假设（那是一个可测但本轮没测的假设，见 §6）。

---

## 5. DB 里有数据、但**不作为第 0 层原始列**暴露的源（候选对照）

`market_data.db` 现有 **115 张表**；`raw_columns()` 只暴露上面 53 列。下表是**有行数**且列名不在这 53 列里的主要源：

| 表 | 是什么 | 行数（`select count(*)`，2026-10-30 22:5x 只读实测） |
|---|---|---|
| `news_articles` | 新闻正文 | 5251 |
| `news_sentiments` | 新闻情绪打分 | 5251 |
| `northbound_flow` | 北向资金流 | 2743 |
| `stock_board_concept` | 概念板块成分 | 31744 |
| `dragon_tiger` | 龙虎榜明细(个股级) | 182229 |
| `limitup_pool_ths` | 涨停池(同花顺) | 89339 |
| `limitup_pool_daily` | 涨停池(日) | 2505 |
| `margin_trading` | 两融 | 2626 |
| `macro_data` | 宏观 | 1781 |
| `holder_number` | 股东户数 | 559767 |
| `corporate_actions` | 公司行动(分红送转) | 0 |
| `index_daily` | 指数日线 | 54076 |
| `fund_holdings` | 基金持仓 | 2174715 |
| `analyst_rating` | 研报评级明细 | 941623 |
| `block_trades` | 大宗交易明细 | 583196 |
| `money_flow_daily` | 资金流明细 | 11493971 |
| `finance_pit` | PIT 财务表 | 759976 |
| `observation_ths_hot` | 同花顺热榜 | 3014 |
| `stock_daily` | 日线(原始表) | 12882609 |

⚠⚠ **口径（⛔ 别把它读大）**：这是**列名级**对照 ⇒ 只证明「**没有以原始列的形式暴露给 LLM**」，
⛔ **不证明「完全没被消费」** —— 其中一部分**很可能**已以聚合/派生形式进入 53 列
（⚠ **这只是假设，本轮未逐条核到源码行**：列名相似不等于同源，例 `inst_net` ↔ `dragon_tiger`、`block_*` ↔ `block_trades`、`main_net` ↔ `money_flow_daily` —— 三对都**未核**）。
⇒ **「未作为原始列暴露」是一个已测事实**；**「因此值得扩充」是一个设计判断**，⛔ 本件不做。

---

## 6. 未核项（⛔ 不许当结论引用）

1. **`factor_generator` 是否在跑** —— 本件只读了定义侧；本条（账本 `2`）的完成判据是「第 0 层输入被扩充」，
   它的下游观测件（假设队列）陈旧的读数是 `c-class` 的时点量，⚠ **本轮未重测**。
2. **28 vs 48 的实际影响** —— 未做对照实验（同一批 prompt，28 与 48 各跑一次看重复率），
   ⇒ ⛔ 不许写成「会导致模型重复提假设」。
3. **§5 的「未消费」方向** —— 只查了列名，未查 `factor_library.py` 的派生逻辑（1782 行）里是否间接用到这些表；
   ⚠ 因此 §5 只写「未作为原始列暴露」，⛔ 不写「未使用」。
4. **扩充所需的数据许可/采购** —— `P0-2` 逐字「依赖 Panda…」（账本 `:1967` 截断）⇒ 未核，归用户。
