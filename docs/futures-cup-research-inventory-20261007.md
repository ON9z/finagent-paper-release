> **ARCHIVED** — historical record; links are not maintained and some targets were not shipped.

# ⭐⭐⭐ 数据源与知识盘点（2026-10-07 夜）—— ⚠ 回应「有的和没有的、没考虑到的」

> ⚠ 触发者 = 用户「**学习期货相关内容，多个方面入手，目前有的和没有的，没考虑到的**」
> ⭐ 本文是**逐项实测**的结果，⛔ 不是清单罗列 ✓

## 一、⛔⛔ 我最重要的一个盲点：**我一直在"闭门造车"**

⚠ 我这一晚做了 20+ 轮实验，但**从没去查过这个领域已有的成果**。
⭐ 而一查就发现**两件大事**（见 §二、§三）✓
⇒ ⚠ **教训**：⛔ 我把自己**在数据上试**当成了"研究"，而**没读文献、没查现成工具** ✓

## 二、⭐⭐⭐ 文献给了一个**明确的因子框架**，而我只测了 2/3

⭐ 查到直接对口的学术成果：**[A Practical Look at Commodity Risk Factors in China](https://acfr.aut.ac.nz/__data/assets/pdf_file/0010/265375/A-Practical-Look-at-Commodity-Risk-Factors-in-China.pdf)**
⇒ 它（及 Daskalaki 等）指出：**中国商品期货的三大风险因子 = `hedging pressure` · `basis` · `momentum`** ✓

| 因子 | 我测过吗 | 结果 |
|---|---|---|
| **basis** | ✅ 测过 | ⛔ +3.70%，t=+0.36（不显著） |
| **momentum** | ✅ 测过 | ⛔ 两口径都无效（12-1 年化 0.99%；2021/2026 两次巨崩） |
| ⭐ **hedging pressure** | ⛔ **从没测过** | ⚠ **未知** |

⭐ **`hedging pressure` 的定义**（⚠ 文献逐字）：**空头套保盘数量 − 多头套保盘数量**
⇒ ⭐ **那正是【会员持仓排名】能给我的东西** ✓
⚠ 而我一直**只把持仓量当"总 OI"用**（`oi_chg` 族），**从没分解成多空双方** ✓

**数据可用性实测**：
- ⛔ `futures_dce_position_rank` ⇒ **BadZipFile**（⚠ 四个日期全失败，接口坏）
- ✅ `futures_gfex_position_rank` ⇒ **dict 4 键**，含 `long_open_interest` / `short_open_interest` / 会员名 ✓
⇒ ⭐ **部分可用**（⚠ 少一个交易所，但能测）✓

## 三、⭐⭐⭐ 「没有新闻数据」是**我的错**：`futures_news_shmet` 一直可用

⚠ 我在 `futures-cup-llm-design` / `-result` / `-final` 里**反复写**「⛔ 无新闻数据源、
⭐ LLM 的真正优势区（读文本）用不上」✓
⭐ **实测**：`ak.futures_news_shmet()` ⇒ ✅ **100 行 × 2 列**（`发布时间` · `内容`），
**实时**（⚠ 抓到 `2026-10-07 18:42` 的快讯）✓

**抓到内容的实证**（⚠ 逐字，都是**直接指向具体商品**的）：
- 「**Antofagasta 旗下智利 Centinela 铜矿劳资谈判破裂，工人定于周三发起罢工**」⇒ **铜**
- 「**伊朗重申霍尔木兹海峡将保持关闭**」⇒ **原油/航运**
- 「纳斯达克 100 指数期货跌幅扩大至 0.5%」⇒ **股指**
- 「崔东树：2026 年 1-8 月中国新能源乘用车世界份额 62%」⇒ **新能源金属**

⇒ ⭐ **所以那个"LLM 读文本"的实验，条件其实早就具备了** ✓
⚠ **但有一条硬限制**：⭐ **它是【实时快照】—— 只有最近 100 条，⛔ 没有历史**
⇒ ⛔ **无法回测** ⇒ ⚠ **只能用"前瞻记录"的方式验证**（⚠ 今天起记，逐日积累）✓

## 四、⭐ `akshare` 可用面总检（⚠ 逐项真调用，48/68 成功）

### ✅ 可用且**我还没用**的（⭐ 按价值排）

| 函数 | 形状 | 用途 |
|---|---|---|
| ⭐⭐ **`futures_news_shmet`** | (100, 2) | **新闻文本** ⇒ LLM 的输入 |
| ⭐ **`futures_gfex_position_rank`** | dict 4 键 | **hedging pressure**（⚠ 部分） |
| ⭐ `futures_settle` / `_shfe` / `_czce` / `_ine` / `_gfex` | 46~300 行 | **结算价** ⇒ ⭐ **真实换月/复权锚** |
| ⭐ `futures_rule` | (122, 10) | 合约规则（⚠ 保证金/涨跌停/限仓） |
| `futures_contract_info_*`（五所） | 48~836 行 | 合约元数据 |
| `futures_index_ccidx` | (968, 24) | 商品指数 |
| `futures_hog_core` / `_cost` / `_supply` | 367 / 367 / 90 | **生猪基本面**（⚠ 单品种专用） |
| `futures_foreign_hist` | (2537, 8) | **外盘**（⚠ 与内盘联动） |
| `futures_global_spot_em` | (620, 14) | 全球现货 |
| `futures_delivery_czce` / `_match_czce` | 7 / 27 | **交割** |
| `futures_comex_inventory` | (1238, 4) | COMEX 库存 |

### ⛔ 实测**坏**的（⚠ 别再假设它可用）

| 函数 | 错误 |
|---|---|
| `futures_inventory_99` | JSONDecodeError |
| `futures_dce_position_rank` | **BadZipFile**（⚠ 四个日期全失败） |
| `futures_contract_detail_em` | AttributeError（内部解析失败） |
| `futures_hold_pos_sina` | 返回 **0 行**（⚠ 非报错，但空） |

### ⚠ tqsdk 可用面（⚠ 已验）
`get_tick_serial` / `get_tick_data_series`（**tick 级**）· `query_edb_data`（**217 个宏观指标**）·
`query_symbol_info` · `get_risk_management_data` ✓

## 五、⭐ 「没考虑到的」—— 由本轮研究新浮出的（⚠ 按重要性）

1. ⭐⭐⭐ **`hedging pressure` 因子从没测过** —— 而它是**文献三因子之一**，且数据部分可用 ✓
2. ⭐⭐⭐ **新闻文本可用** —— ⚠ 且它是 **LLM 唯一真正的优势区**（⚠ 前 6 轮我把它当"没有"）
3. ⭐⭐ **结算价**（`futures_settle_*`）⇒ ⭐ 可以**真实解决"换月/复权"**（⚠ 我一直用启发式剔伪跳空）
4. ⭐⭐ **`futures_rule`** ⇒ ⭐ **真实保证金率/涨跌停/限仓**（⚠ 我用的是"|日收益|≥9%"这种粗代理）
5. ⭐ **外盘联动**（`futures_foreign_hist`）⇒ ⚠ 内盘开盘前的**外盘走势**是**已知信息** ✓
6. ⭐ **交割数据**（`futures_delivery_*`）⇒ 交割压力
7. ⚠ **单品种基本面**（生猪三件套）⇒ 只有生猪有，⛔ 不是通用

## 六、⛔ 我这一轮的**自我批评**（⚠ 两处，都不轻）

1. ⛔ **闭门造车**：20+ 轮实验**没有一轮**是"先读文献/查工具"
   ⇒ ⭐ 结果就是**重复劳动**（⚠ 我测的 basis/momentum 文献里早有结论，⚠ 而我没测第三个因子）
2. ⛔ **把"我没查"当成"不存在"**：⭐ **这是本晚第二次犯**
   （⚠ 第一次是"只有日线"⇒ 实际有现货价/tick/EDB；⚠ 第二次是"没有新闻"⇒ 实际有 SHMET 快讯）

## 七、⭐ 下一步（⚠ 按价值，且继续守纪律）

| # | 动作 | 为什么 |
|---|---|---|
| **1** | ⭐⭐ **测 `hedging pressure` 因子**（⚠ 用 GFEX 排名，能测多少测多少） | ⭐ 文献三因子里**唯一没测的** |
| **2** | ⭐⭐ **把新闻接进 LLM**（⚠ 实时读，逐日记录，⛔ 不假装能回测） | ⭐ LLM 的**真正优势区** |
| **3** | ⭐ **用结算价解决换月/复权**（⚠ 替掉启发式） | ⚠ 让所有族的口径**干净** |
| **4** | ⚠ 用 `futures_rule` 拿**真实涨跌停**（⚠ 替掉 |日收益|≥9% 的粗代理） | 小但干净 |

⚠ **纪律重申**：⭐ 每一项**判据先写死**，⛔ 不许看结果改参数 ✓
