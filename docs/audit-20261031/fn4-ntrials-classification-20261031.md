# FN-4 的 `k_ind` 分类表（预注册步骤 0 · 2026-10-31）

> 依据：`docs/audit-20261031/fn4-backtest-ntrials-prereg-20261031.md` §3 步骤 0。
> 判据：`src/agent/factor_library.py:1674-1697`（`A13` 口径）—— **不是重合度阈值，是假设层**：它是不是**同一个经济假设的另一个口径**，由该因子**自己的 description / 公式**判定。
> 边界：⛔ 未看选股重合度 · ⛔ 未看任何回测结果 · ⛔ 未跑回测 · ⛔ 未碰 `DSR_N_TRIALS` · ⛔ 未写 DB · ⛔ 零 GPU。
> 解释器：`C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe`（3.11.9）· `-X utf8`。开表前可用内存 **8.85 GiB**（16:19:16）；本轮只读 JSON/文本，⛔ 未加载任何 parquet。

---

## §0 我读的是什么（⛔ 不是结果面）

| 来源 | 用途 | 是否含结果 |
|---|---|---|
| `generated_factors/generation_audit.jsonl` 的 `rationale` 字段 | 这 13 个名字**自己的 description** | 否（这 13 名只有 `reject_stage=sandbox_runtime` 记录，**没有** `verdict`/`test_t` 字段——它们从未进 backtest） |
| `generated_factors/rejected/<sha>.py` 的 `compute(df)` | 这 13 个名字**自己的公式** | 否 |
| `src/agent/factor_library.py` 的 `FACTORS[...]["description"]` + `compute` 源码 | 已有 **61 条**的对照面 | 否（`description` 里**有**历史回测结论文字，我只引它的**假设陈述**部分，⛔ 未据结论做任何分类） |

---

## §1 判别规约（先写死，再看表）

1. **只有同时满足 (i)+(ii) 才判 `NON_INDEPENDENT`**：
   - (i) 两份 description **自己点名的经济假设相同**（不是我先验认为相近）；
   - (ii) 两份 `compute` 的**核心量**相同 —— 同一输入字段，或代数上可互推。
2. **假设明确不同 ⇒ `INDEPENDENT`**（哪怕用了同一列数据；如「低开反转」vs「隔夜动量持续」）。
3. **(i) 或 (ii) 判不了 ⇒ `UNKNOWN(<为何>)`**，**按独立计数**（保守方向：`T` 更大 ⇒ 门槛更严 ⇒ 更难说「有 alpha」）。
4. ⛔ 不因为「名字像」「字段相同」就减 —— 减 `k_ind` 是**放松**方向。

---

## §2 13 行表

| # | name | 判决 | 参考因子 | 它自己的 description 引文（逐字） |
|---|---|---|---|---|
| 1 | `analyst_target_revision_20` | **NON_INDEPENDENT** | `rating_upgrade` | 「分析师目标价过去20日的上调速度捕捉盈利预测上修惯性」 |
| 2 | `cash_roe` | **NON_INDEPENDENT** | `accrual_proxy` | 「用每股经营现金流 / 每股净资产 构造「现金口径 ROE」」 |
| 3 | `earnings_acceleration` | **NON_INDEPENDENT** | `fundamental_acceleration`（同批 #4） | 「盈利增速的环比变化（加速度）捕捉盈利趋势拐点」 |
| 4 | `fundamental_acceleration` | **INDEPENDENT** | — | 「本期同比增速相对上一季度同比增速的提升,意味着景气拐点刚被确认」 |
| 5 | `high_52w_proximity` | **NON_INDEPENDENT** | `close_pos` | 「经典「52周高点锚定」效应——投资者以过去一年最高价为参照点」 |
| 6 | `institutional_block_accumulation` | **NON_INDEPENDENT** | `block_inst_net` | 「机构专用席位通过大宗交易持续净买入，且相对流通市值强度越高」 |
| 7 | `intraday_info_ratio_20` | **UNKNOWN(与 `ret_vol` 同函数形状、不同收益序列)** | — | 「过去20日日内收益（收盘/开盘）的均值波动比衡量盘中买盘主导程度」 |
| 8 | `net_cash_to_market_cap` | **UNKNOWN(与 #9 同分子、分母 mv vs book；又 = 1 − EV/mv)** | — | 「净现金占市值比例刻画"现金减去全部负债"后的安全垫」 |
| 9 | `net_debt_to_equity` | **NON_INDEPENDENT** | `debt_to_asset` | 「净负债率（总负债减货币资金除以股东权益）衡量财务弹性」 |
| 10 | `operating_leverage_surprise` | **INDEPENDENT** | — | 「利润增速减去营收增速刻画经营杠杆与成本改善的"超预期"部分」 |
| 11 | `overnight_momentum` | **INDEPENDENT** | — | 「隔夜收益主要反映信息冲击和机构调仓，具有更强的持续性」 |
| 12 | `super_large_persistence` | **NON_INDEPENDENT** | `super_large_flow` | 「超大单持续净流入而大单净流出，表明机构资金在吸筹、游资在撤退」 |
| 13 | `vol_price_corr` | **NON_INDEPENDENT** | `updown_vol_ratio` | 「20 日「量价相关性」刻画上涨是否伴随放量」 |

**计数**：`NON_INDEPENDENT` **8** · `INDEPENDENT` **3** · `UNKNOWN` **2**。

---

## §3 逐行依据（⭐ 每行的 (i)/(ii) 各一条）

### #1 `analyst_target_revision_20` → `rating_upgrade`
- (i) `rating_upgrade` 自己的 description 逐字：「近N日研报评级调高次数(**分析师修正漂移**, 稀疏机构事件, 妙想家族1)」。
- (ii) 两者都是**分析师上修事件**的强度：本条 `tp / tp.shift(20) − 1`，参考条 `upgrade.rolling(days).sum()`。
- ⚠ 不选 `analyst_upside` 作参考：那个是目标价的**水平**（`(tp − close)/close`），本条是**变化率** ⇒ 假设不同层。

### #2 `cash_roe` → `accrual_proxy`（**代数恒等，最强的一条**）
- (ii) `accrual_proxy` 的定义逐字：「(eps_diluted − ocfps) / |bvps|」；本条 `ocfps / bvps`（代码里 `bvps>0` ⇒ `|bvps| = bvps`，分母同号）。
  ⇒ 在 `bvps>0` 上恒有 **`cash_roe + accrual_proxy = eps_diluted / bvps`**（= 每股 ROE），而库内 `roe` 的定义逐字是「`return df["roe_avg"]`」（同一 ROE 的厂商口径）。
  ⇒ 本条 = 「**ROE**」−「**应计**」的差 —— 两个已有量的组合，⛔ 不是新假设。
- ⚠ 它的 rationale 自称「对 accrual_proxy 构成一个正交的「质量维度」」—— 按上式，它是 accrual_proxy 的**同一分母下的补量**，不是正交。

### #3 `earnings_acceleration` → `fundamental_acceleration`（同批 #4）
- (i) 两条都自称「增速的二阶导 / 加速度」。
- (ii) 公式：`(pg − pg.shift(60)) + 0.5·(rg − rg.shift(60))` vs `shift(63)` 后等权平均 —— **同两个字段、同一种差分**，只差回看 60 vs 63 与归一化（rank vs z）。
- ⚠ 二者取哪个当参考是任意的，`k_ind` 不受影响。

### #4 `fundamental_acceleration` = `INDEPENDENT`
- 假设是「增速的**变化**」；库内 `revenue_growth`/`profit_growth` 是**水平** ⇒ 不同假设（与 #10 也不同：#10 是两增速之**差**，本条是**差分**）。

### #5 `high_52w_proximity` → `close_pos`
- (i) `close_pos` 逐字：「收盘价在N日高低区间的相对位置(0~1): 1=创N日新高(强势)」—— **与「52周高点锚定」是同一个位置假设**。
- (ii) 两者都只用价格、都把现价对「过去高点」归一。
- ⚠⚠ **本条 rationale 的这一句是事实错误**：它写「与现有的 … close_pos(**当日盘中位置**) 在时间维度和经济含义上都不同」。⭐ 实测 `_close_pos` 源码是 `(close − rolling_low)/(rolling_high − rolling_low)`（**N 日区间**，不是「当日盘中」）⇒ 作者比错了对象，因而误判为独立。

### #6 `institutional_block_accumulation` → `block_inst_net`
- (i) `block_inst_net` 逐字：「近N日机构专用净买入额(滞后1日)/近N日成交额」。
- (ii) **分子完全相同**（`block_inst_net` 列，先 shift(1) 再 20 日滚动求和）；只有分母不同（近N日成交额 vs 流通市值）。

### #7 `intraday_info_ratio_20` = `UNKNOWN`
- (i) `ret_vol` 逐字：「N日风险调整收益: N日收益/N日波动率」—— 同为「信号/噪声」，**假设层很可能相同**。
- (ii) **但核心序列不同**：本条用 **日内收益**（`close/open − 1`），`ret_vol` 用 `change_pct`（含隔夜）。⇒ 「同一假设的另一口径」与「另一条假设」**判不了**。
- ⚠ 按 §1-3 计作独立（保守）。

### #8 `net_cash_to_market_cap` = `UNKNOWN`
- 与同批 #9 **分子相同**（`debt − cash`，符号相反），分母一个是**市值**、一个是**账面权益**；
- 又与 `ev_ebit_lyr` 代数相连：`(cash − debt)/mv = 1 − EV/mv`（`ev_ebit_lyr` 用 `EV/EBIT`，分母不同）。
- ⇒ 三条式子都碰同一个分子/同一个 EV，但**没有一个满足 (i)+(ii) 全同** ⇒ 判不了，计作独立（保守）。

### #9 `net_debt_to_equity` → `debt_to_asset`
- (i) `debt_to_asset` 逐字：「资产负债率%(最新已知财报)。**高=高杠杆(风险), 低=财务稳健**」—— 同一「杠杆/财务弹性」假设。
- (ii) `(debt − cash)/book` vs `总负债/总资产` —— **同一分子的两种归一**（A13 里 `bm_lf` vs `bm_ttm` 同构）。

### #10 `operating_leverage_surprise` = `INDEPENDENT`
- 假设是「**利润率在扩张**」（`pg − rg`）；库内 `operating_margin`/`net_margin` 是**水平**，`revenue_growth`/`profit_growth` 是单边增速 ⇒ 无同假设条目。
- ⚠ 与 #3/#4 的加速度不同：#3/#4 是**对时间差分**（二阶导），本条是**两个增速相减**。

### #11 `overnight_momentum` = `INDEPENDENT`（⭐ 本表最富争议的一行）
- **输入字段与 `gap` 完全相同**（`open/pre_close − 1`），但假设**相反**：`gap` 逐字「direction='low' 做多低开(负 gap 最大) = **低开高走/低吸**假设」；本条「隔夜收益…具有更强的**持续性**」。
- ⇒ 按 §1-2 判 `INDEPENDENT`。⚠ 若评审认为「同一序列换个窗口/符号不算新假设」，本行应改 `NON_INDEPENDENT(gap)`，`k_ind` 减 1。

### #12 `super_large_persistence` → `super_large_flow`
- (i) `super_large_flow` 逐字：「近N日**超大单净流入**占比(%)均值」。
- (ii) 本条 `mean_20(super_large − large)` —— 同字段族，多减一个 `large`。

### #13 `vol_price_corr` → `updown_vol_ratio`
- (i) `updown_vol_ratio` 逐字：「涨日量/跌日量(20日)…**>1 = 涨日放量(资金承接)**」—— 与「上涨是否伴随放量」是同一假设。
- (ii) 统计量不同（相关系数 vs 涨跌日量比），但都是「价量同向性」的度量 ⇒ 属「另一个口径」。
- ⚠ 本条 rationale 只把自己与 `turnover_avg/zscore`、`main_net_flow` 对比，**没有提到同库的 `updown_vol_ratio`**。

---

## §4 `k_ind`

```
k_ind = INDEPENDENT(3) + UNKNOWN(2，按独立计) = 5
```

| 口径 | 值 |
|---|---|
| `k_ind` | **5** |
| 对应 `T = 56 + k_ind` | **61** |
| 若 #8 改判 `NON_INDEPENDENT(net_debt_to_equity)` | `k_ind = 4` ⇒ `T = 60` |
| 若 #11 改判 `NON_INDEPENDENT(gap)` | `k_ind = 4` ⇒ `T = 60` |
| 若两者都改 | `k_ind = 3` ⇒ `T = 59` |

⚠ **三个值都写在上面，⛔ 不藏**。⚠ 但**按预注册规则，本表给出 `k_ind = 5`**，且**事后不许**为凑判决去改它（预注册 §3 步骤 2 逐字）。

---

## §5 一句话算我错

**若任何一个 `NON_INDEPENDENT` 的「参考因子」与本条其实取的是不同的核心量（例如 `close_pos` 的区间位置被证明与「52 周高点位置」在横截面上给出不同的经济含义），那一条就该改回 `INDEPENDENT`，`k_ind` 随之 +1。**

按类的具体推翻条件：

| 类 | 什么证据会推翻 |
|---|---|
| #2 代数恒等 | 若能证明 `eps_diluted/bvps ≠ 每股 ROE`（例如 `bvps` 与 `eps_diluted` 不同期、或 `bvps` 用了合并口径而 `eps` 用归母）⇒ 恒等不成立 ⇒ 改独立。⚠ 本轮**未核两字段的同期性**（只看公式）。 |
| #3 同批同构 | 若 60 天与 63 天回看落在**不同的财报期**（跨季边界），两条可能取到不同的上期值 ⇒ 但仍是同一假设的两个口径 ⇒ **不改判**，只影响相关强度。 |
| #5 `close_pos` | 若 `close_pos` 的 `days` 参数实为「当日」（而非 N 日）⇒ 本条 rationale 的说法反而对 ⇒ 改独立。⚠ 已读源码：`rolling(days, min_periods=1)`，`days` 是参数 ⇒ 说法错。 |
| #6 / #12 | 若「分母」本身就是假设的一部分（成交额=关注度 vs 市值=规模），可争辩为不同假设 ⇒ 那两条各 +1。 |
| #13 | 若「量价相关系数」与「涨跌日量比」被证明捕捉不同现象（相关可正可负，量比恒为正）⇒ 可争辩独立。 |
| #7 / #8（`UNKNOWN`） | 任何**指向同一性**的证据都会**降低** `k_ind`；⚠ 本轮按保守方向计作独立，所以这两个 `UNKNOWN` 是**偏严**侧。 |

⚠ **反向风险（我要自己写下）**：`UNKNOWN` 计作独立 ⇒ 本表的 `k_ind = 5` 是**偏大**的（偏严）；若 #7/#8 实际同源，真实 `k_ind` 是 3。⭐ **偏严的方向安全**（抬高门槛），但「5」这个数**不是**「有 5 条独立新假设」的正面证据 —— 它只是本次预注册用的族增量。

---

## §6 命令与 rc

```bash
# 13 名的 rationale + compute 源码（只读 JSON/文本）
"C:/.../Python311/python.exe" -X utf8 -c "…generation_audit.jsonl + rejected/<sha>.py…"   # rc=0

# 已有 61 条的 description/公式（import 后 inspect；⛔ 未跑任何回测）
"C:/.../Python311/python.exe" -X utf8 -c "…from src.agent.factor_library import FACTORS…" # rc=0 → n_factors 61 / n_non_ind 5

# 内存读数（开表前）
powershell -NoProfile -Command "…FreePhysicalMemory…"                                       # 8.85 GiB / 15.69 GiB @16:19:16
```

⚠ 已有非独立登记表 `NON_INDEPENDENT_FACTORS` 现有 **5** 条（`bm_ttm`·`sp_ttm`·`bm_lf`·`fpit_sq_rev_yoy`·`fpit_sq_np_yoy`），对应 `T=56 = 61 − 5` —— 与本表的 `k_ind` **另算**，⛔ 不混。
