# 全因子库构念定义快照核对（#317）

> 目的：逐因子核对 `factor_library.py` 33 个因子的「构念实现代码」是否与语义一致，专门找
> #312 那类「notna≠净买入 / 正负号 / 分母窗口 / 单位 / 缺失值描述」的**实现层**错误。
> 只读代码（FACTORS.description + compute 函数 + FACTOR_DIRECTION + `_load_qfq` 数据 join），
> 不重跑回测（同 #310 纪律）。触发：V4.1flash 评审指出「#310 结论连带存疑——同套 factor_library
> 构念实现，可能有同类 notna-vs->0 错」。

## 结论一句话

33 因子中 **0 个再犯 #312 同款 notna-vs->0 错误**（#312 是 #PR-002 会员定义的局部错误，非库级系统病）。
但发现 **1 个新的系统类错误**：分析师/股东户数家族「盘后事件信号日期对齐」比龙虎榜/增减持/基本面
**快了 1 天**（`side="left"` 且因子不 `shift(1)`），影响 5 个因子，**全部已死 → 无假阳性**；
另有 **1 处描述与实现不符**（dt_inst_net「其余为0」实为「其余 NaN」）。

> **二轮修正（V4.1flash，2026-09-15）**：「前视只会虚增信号」**对负向不成立**——前视可能**掩盖**负信号，
> 去掉后负信号可能**更强**。5 因子不能一概「只会更死」，须按方向分类、负向（真 alpha 可能为反转/负）
> 单独评估。其中 `rating_upgrade`（事件计数、逐日变、上调→反转负 alpha 最 plausible）**需 re-verify**。
>
> **三轮修正（实测收口，2026-09-15）**：把二轮「前视幅度≈0」的**断言换成实测**（`scripts/pit_before_after.py`，
> close-to-close h=20 毛 IC/spread，before=side="left" vs after=side="right"）：
> ① 4 慢因子 ΔIC 全部 ≤0.0008（|ΔIC| 远小于统计/经济意义），「≈0」**实测成立**；② `rating_upgrade` raw IC
> 为**正**(+0.0039→+0.0031, 动量/追高方向)**非负**，去前视使正向 IC 降 ~20%（Δ=-0.00077），是「前视虚增正信号」
> 而非「前视掩盖负信号」→ **推翻「上调→反转负 alpha」假设**，无负向候选，不升级 #PR-003，仍死收口（探索性、非预注册）。
> 详见下文「二·三」。

## 一、逐因子核对表（五问）

核对五问：① notna-vs->0（可见性≠方向）② 正负号 ③ 分母窗口/单位 ④ 方向登记 vs 语义
⑤ 稀疏因子缺失值描述 vs 实现（「其余为0」还是「其余 NaN」）。
`✓`=干净，`A`=发现A（前视），`B`=发现B（描述）。

| 因子 | 构念实现 | 核对 |
|---|---|---|
| ret | close/close.shift(N)-1，组内前向因果 | ✓ |
| rel_ret | _ret − 当日全市场等权均值，保留 index | ✓ |
| turnover_avg | turnover rolling mean | ✓ |
| turnover_zscore | 换手 rolling z-score，因果 | ✓（方向=low 做多缩量=逆向先验，非 bug，见注1） |
| vol_ratio | 近N均量/近60均量 | ✓ |
| close_pos | (close−lo)/(hi−lo) | ✓ |
| ret_vol | _ret / (std(change_pct)/100)，%→小数对齐 | ✓ |
| gap | open/pre_close−1（用 pre_close 非 close.shift(1) 避复权断点） | ✓ |
| sector_ret | 行业等权收益广播回个股，无行业=NaN | ✓ |
| sector_rel_ret | 个股收益−同板块等权，天然板块中性 | ✓ |
| pe_ttm / pb / ps_ttm / pcf_ncf | _positive_only 排除负值（亏损≠便宜） | ✓ |
| size | total_mv.where(>0)，万元，rank 下 log 与否等价 | ✓ |
| dt_inst_net | num/den 均 shift(1) 同窗口（#312 已修） | **B**（描述「其余为0」≠实现 NaN） |
| insider_net | 净 signed change_ratio，`_available_date` 映射次日（已统一，不 shift(1)） | ✓（原 side="left"+shift(1) 已统一） |
| block_premium | block_wp/block_amt 均 shift(1)，加权折溢价 | ✓ |
| block_inst_net | block_inst_net/amount 均 shift(1)，同构 dt_inst_net | ✓ |
| main_net_flow / super_large_flow | main_net(已%) rolling mean，盘后即知无 shift | ✓ |
| moneyflow_surge | main_net 因果 z-score | ✓ |
| roe / roa / net_margin / revenue_growth / profit_growth / debt_to_asset | 直取最新财报（as-of join PIT） | ✓ |
| analyst_rating | analyst_score 直取，前向填充 | **A**（盘后→同日，未 shift） |
| analyst_upside | (analyst_tp−close_nom)/close_nom，未复权同坐标系 | **A** |
| rating_upgrade | upgrade rolling sum（列已 `_available_date` 映射，无 shift） | **A** |
| smart_analyst | _dt_inst_net × (3−analyst_score) | **A**（经 analyst_score 继承） |
| holder_change | holder_change 直取，已 `_available_date` 映射前向填充 | **A** |

注1：`turnover_zscore` direction=low（做多缩量）是登记的逆向先验；描述「>1=放量/<0=缩量」未明说方向，
登记 low 与「量能异动」中性语义可并存。非错误，但若未来重跑建议确认「做多缩量」是刻意假设而非登记手误。

## 二、发现 A：盘后事件信号日期快 1 天（5 因子，1 天前视）

`_load_qfq` 里对「盘后披露」事件有三套不一致的可用日口径：

| 家族 | 实现 | factor[t] 用到的信息 | 是否前视 |
|---|---|---|---|
| 龙虎榜/增减持/大宗 | 列=事件日，因子 `shift(1)` | ≤ t−1 事件 | ✓ 无 |
| 基本面 | `avail_date = pub_date + 1天` | ≤ t−1 报告 | ✓ 无 |
| **研报评级/变化 + 股东户数** | 列 `side="left"`（首个≥report_date=同日），因子**不 shift** | ≤ t 事件（含 t 盘后） | ✗ **快 1 天** |

**机制**：`np.searchsorted(..., side="left")` 把 report_date=t（盘后发布）映射到 signal_date=t，
`_asof_join_analyst`（signal_date ≤ date）使 `analyst_score[t]`/`analyst_tp[t]`/`upgrade[t]`/
`holder_change[t]` 都**含 t 当晚才披露的事件**，而 `entry_lag=1` 的约定是「t 收盘算因子」——t 盘后
事件在 t 收盘时不可得。龙虎榜家族用 shift(1)、基本面用 pub_date+1 天，都让盘后事件在 t+1 才可用，
分析师/户数家族比它们**系统性快 1 天**。

**受影响因子**：analyst_rating、analyst_upside、rating_upgrade、holder_change、smart_analyst（继承 analyst_score）。

### 二·二、方向分类与前视方向（二轮修正）

「前视只会虚增信号」是**不成立的过度结论**。前视对测量 alpha 的影响**符号未知**：
- 对「动量/延续」型信号，前视让你提前 1 天进场，多吃到反应 → **虚增**；
- 对「反转/负向」型信号，前视把「事件后首日 pop」也纳进前向窗口，pop 与反转相抵 → **掩盖**负信号；
  去掉前视（晚 1 天进场）反而只吃到反转 → 负信号**更强**。

影响幅度 ∝ 因子值逐日变化量。5 因子按方向 + 敏感度分类：

| 因子 | 方向 | 做多假设 | 值逐日变化（前视敏感度） | 前视方向影响 | 评估 |
|---|---|---|---|---|---|
| rating_upgrade | high | 做多被上调 | **快**（0/1 事件计数） | 符号未知；上调→反转（负 alpha）plausible | **需 re-verify** |
| analyst_rating | low | 做多看多股 | 极慢（前向填充共识） | 可忽略 | 只会更死≈成立 |
| analyst_upside | high | 做多目标价空间 | 极慢（前向填充） | 可忽略 | 只会更死≈成立 |
| holder_change | low | 做多筹码集中 | 极慢（季频） | 可忽略 | 只会更死≈成立 |
| smart_analyst | high | 做多机构买×看多 | 慢（继承 slow 分量） | 可忽略 | 只会更死≈成立 |

结论：4 个慢因子（前向填充/季频）前视幅度≈0 → 「只会更死」对它们**实测成立**（见二·三）；
`rating_upgrade` 的前视影响**实测为「虚增正向信号 ~20%」而非「掩盖负信号」**，不升级候选。

### 二·三、实测结果（三轮，`scripts/pit_before_after.py`，2026-09-15）

口径：close-to-close h=20 毛收益；IC=每日横截面 Spearman(factor_t, fwd_ret_t) 均值+t 值；
spread=每日 top-decile − bottom-decile 前向收益均值（毛，未扣成本——成本对 before/after 相同，故净差≈毛差）；
before=`side="left"`(旧前视) vs after=`side="right"`(修复后)。n_diff=因子值变化的 (code,date) 行数。

| 因子（受影响序列） | n_diff | pct_diff | IC before | IC after | ΔIC | spread Δ |
|---|---|---|---|---|---|---|
| analyst_score → analyst_rating(low) + smart_analyst 的 bull 分量 | 233,223 | 2.52% | −0.00166 (t−1.32) | −0.00136 (t−1.08) | +0.00030 | — |
| analyst_tp → analyst_upside(high) | 232,105 | 7.64% | −0.01993 (t−5.71) | −0.02032 (t−5.82) | −0.00039 | −0.00037 |
| upgrade(rolling5) → rating_upgrade(high) | 15,441 | 0.14% | **+0.00387 (t+7.25)** | **+0.00310 (t+5.80)** | **−0.00077** | — |
| holder_change(low) | 303,503 | 2.98% | −0.01848 (t−19.11) | −0.01773 (t−18.37) | +0.00075 | +0.00027 |

（spread 仅连续因子可算 10 分位；analyst_score 离散 1-5、upgrade 离散 0-5 只能报 IC。）

**两个结论**：
1. **4 慢因子「≈0」实测成立**：ΔIC 绝对值全部 ≤0.0008，远小于经济/统计意义。前向填充/季频因子值慢变，
   1 天提前几乎不改变横截面排序。smart_analyst 前视只经 analyst_score 传播（dt_inst_net 为 ratio mode 不变），
   故其前视幅度 = analyst_score 行（ΔIC +0.00030）。
2. **rating_upgrade「反转负 alpha」假设被实测推翻**：raw IC 为**正**（动量/追高方向，非反转负向）。
   去前视使正向 IC 从 +0.00387 降至 +0.00310（Δ=−0.00077，~20% 虚增）——这是「前视虚增正信号」，不是
   「前视掩盖负信号」。故**无负向候选**，不升级 #PR-003，仍死收口。标注：此 re-verify 是**修复后想到=探索性、
   非预注册**，只报结果不产生 OOS 绑定（V4.1 分层 low 层）。

> 口径边界（诚实）：以上是 close-to-close 毛 IC/spread，**不等于** backtester 的净超额（后者扣基准/动态成本/
> 开盘入场/train-test）。但「前视只改信号日期、成本/基准对 before/after 相同」，故 **ΔIC/Δspread 是诚实的前视幅度度量**；
> 绝对 IC 值不与 #310 判决直接可比。特别地：holder_change 的 raw IC t=−19 强，是「raw 信号强但中性化/成本后死」的
> β/行业马甲（呼应 [[finagent-holder-change-dead]]），不因 raw IC 强就复活。

## 三、发现 B：dt_inst_net 描述「其余为0」≠ 实现「其余 NaN」

`FACTORS["dt_inst_net"]["description"]` 写「仅龙虎榜股有非零值, **其余为0**(无机构席位信号)」，
但 `_load_qfq` 是 `df.merge(inst, how="left")`（代码注释「稀疏(仅龙虎榜股有值, 其余 NaN)」），
且 #312 实测 notna 覆盖 3.87% ≈ 净买 1.70% + 净卖 2.17%（零净额≈∅）——证明非龙虎榜股是 **NaN 非 0**。

危害：描述「其余为0」诱导消费方用 `!= 0` / `notna()` 判「活跃」，正是 #312 `notna()≠净买入`
的可见性陷阱话术。改「其余为 NaN」后，语义才逼着用 `>0`/`<0` 区分方向。

## 四、修复（已落码）

1. **发现 A — PIT 口径统一（`_available_date` 单一事实源，禁止各家族自实现）**：
   - 新增 `factor_backtester._available_date(event_dates, trading_dates)` = 首个**严格大于**事件日的
     交易日（盘后→次日可用，PIT 铁律），并在 `_load_qfq` 顶部定义一次全局 `trading_dates` 供复用。
   - 三处 searchsorted 全部换成 `_available_date`：analyst_rating / rating_change / holder_change。
   - **insider 一并统一**：原「`side="left"` + 因子 `shift(1)`」→「`_available_date` + 因子不 shift」。
     对交易日事件两者等价，但**顺带修掉一个隐藏 bug**：非交易日（周末/节假日）公告在旧口径下被
     `side="left"` 映射到下一交易日再 `shift(1)` → **双滞后 1 天**；新口径只滞后到「下一交易日」= 正确。
   - `_insider_net` 去掉 `shift(1)`；FACTORS/raw_columns 的 insider_net 描述同步（公告日→次日可用,
     别自己再 shift）。
   - **比率类因子（dt_inst_net/block_*）保持 `shift(1)` 不改，但用显式 `mode="ratio"` 声明（P2）**：
     `_available_date(event_dates, trading_dates, mode)` 现显式分两 mode——`mode="event"`(盘后→次日, 默认)
     与 `mode="ratio"`(返回事件日原值, PIT 由 factor 侧 shift(1) 同时承担「盘后→次日」+「分子/分母同窗口
     对齐」#312)。所有盘后事件因子在加载层显式声明 mode，禁止绕过。
   - **两个独立脚本残留 `side="left"` 一并修**：`scripts/backtest_rating_change.py`、
     `scripts/bite_analyst_upside_subset_drift.py` → `side="right"`（盘后→次日）。
   - **P3 核实 shift(1) 因子事件日（`scripts/check_shift1_event_days.py`）**：龙虎榜 2598 事件日、
     大宗 2599 事件日 **0 个非交易日**（事件日恒为交易日 → shift(1) 不双滞后）；增减持 3115 事件日中
     **550 个非交易日（17.66%，周末 515 + 节假日 35）** → 印证 insider 旧「side=left+shift(1)」对
     17.66% 公告双滞后，新口径已修。这是 mode="ratio" 成立的前提（事件日恒为交易日）。
   - **P5 PIT lint（`scripts/pit_lint.py`）**：repo-wide 禁 `searchsorted` 里 `side="left"`（ERROR），
     对非 `_available_date`、非 as-of join 的自实现 `side="right"` 日期映射发 WARN（强制统一 helper）。
     改因子加载代码后跑一遍。
2. **发现 B**：`FACTORS["dt_inst_net"]["description"]`「其余为0」→「其余为 NaN」。

### 四·二、第五问：稀疏因子缺失值描述 vs 实现（0 再犯）——范围 = 9 个稀疏盘后事件因子

第五问（「其余为0」还是「其余 NaN」）**只适用于稀疏事件因子**——「其余为0」话术只在「无事件=0 vs
无事件=NaN」的稀疏语义里出现。故全量复核范围是 **9 个稀疏盘后事件因子**：dt_inst_net / insider_net /
block_premium / block_inst_net / analyst_rating / analyst_upside / rating_upgrade / holder_change /
smart_analyst。**非稀疏的 24 因子不在此范围**（P4 明确）：它们要么全覆盖要么自然 NaN（亏损→pe_ttm NaN、
无行业→sector NaN、送转断点→close NaN），不存在「其余为0/NaN」稀疏话术；已 grep 确认这 24 因子描述
无一再犯「其余为0」陷阱。

逐条核对（9 稀疏因子）：
- `dt_inst_net` 已修（唯一再犯，发现 B）。
- `rating_upgrade` 的 `upgrade`/`downgrade`：`_load_qfq` 显式 `fillna(0)`（事件**计数**，无事件=0 是真 0
  非缺失）→ 描述「无调高事件=0(非缺失)」**正确**。
- `insider_net` / `block_premium` / `block_inst_net` / `analyst_*` / `holder_change`：描述均用
  「稀疏/有值/NaN」，与实现一致。
- `block_inst_net` 描述「74%值为0(机构双边抵消)」是**分布事实**（机构买=卖净额=0），非「无事件=0」话术，正确。

## 五、对 #310 结论的影响

**无一条 #310 判决被推翻**：5 个受影响因子本就 FAIL。三轮实测确认「去前视只会更死」对 4 个慢因子
**成立**（ΔIC ≤0.0008）、对 `rating_upgrade` 也**成立**（去前视使正向 IC 降 ~20%，非掩盖负信号——
二轮假设的「反转负 alpha」被实测推翻）。故 5 因子「死」结论全部维持，无 #PR-003 升级。

本快照核对的价值：①坐实 #312 是局部错误（notna-vs->0 未蔓延到库）；②新抓出「盘后事件信号日期」这一
**系统类**前视，补齐 #312 只抓「实现层 notna」、没抓「数据层信号日期对齐」的盲区；③二轮把
「前视只会虚增」纠正为「符号未知，按方向/敏感度分类」、三轮把「符号未知」实测成「虚增正向 ~20%」；
④把三套 PIT 口径抽象成 `_available_date(mode=event|ratio)` 单一函数，禁止各家族自实现；⑤顺带修 insider
非交易日双滞后（17.66% 公告受影响）；⑥加 PIT lint + shift(1) 事件日核实，把「前视」从一次性修变成可复检的守卫。
未来任何因子若 re-verify 或重新预注册，分析师/户数/增减持家族都要用**修复后**的信号日期口径（否则继承旧前视）。

---

*相关记忆：[[finagent-factor-library-oos-audit]]（#310 33 因子信任级别）、[[finagent-dtinstnet-overlay-reframe]]
（#312 构念测量错误）、[[finagent-preregistry-layered-validation]]（V4.1 数据层核对 + 0.6% 下限）。*
