# 因子全生命周期审计（获取 → 进化）

日期 2026-09-10 · 范围：从数据获取（顶部）到进化完成（底部）的完整链路，逐层找遗漏缺陷。

---

## 一、生命周期全景（回答「开头结尾不清楚」）

因子系统不是一条直线，是七层漏斗，每层有独立的诚实闸门：

| # | 层 | 位置 | 干什么 | 关键闸门/铁律 |
|---|----|------|--------|--------------|
| 1 | 数据获取 | `factor_backtester._load_qfq` (274-414) | 主表 qfq 合并 8 个源（龙虎榜/大宗/资金流/增减持/基本面/研报/评级变化/未复权价） | `\|ret\|>30%` 送转断点置 NaN；各源盘后披露→`shift(1)` |
| 2 | 因子定义 | `factor_library.FACTORS` (28 原子因子) | 每个因子声明 unit/inputs/available_since | 因果纪律（无前视） |
| 3 | 对齐契约 | `_add_calendar_aligned_forward` (442) | entry_lag=1（T+1 开盘入场）+ fwd_close[t+h] | **前向收益对齐契约**：消费方时间序列运算 `shift(h)` 非 `shift(1)` |
| 4 | 回测检验 | `_backtest_series` (829) | 逐日横截面 rank 选 top/bottom `selection`，等权，超额=top−全市场等权 | 涨跌停护栏 / Amihud 动态成本 / sector·size 中性化报告项 |
| 5 | 闸门判决 | `_verdict` (672) | 11 硬闸 + 3 软告警 | 任一硬闸不过→FAIL |
| 6 | 状态登记 | `factor_registry` + `factor_graveyard` | live/observing/wired/dead 四态，append-only 干预 | 铁律：未证明结构性前默认 dead |
| 7 | 进化闭环 | `factor_researcher` → `factor_pnl_tracker` → `param_tuner` | LLM 假设→回测→人审；OOS 追踪；deadzone 死区控制 | A1-A5 抗作弊；observe-first |

「开头」（获取）和「结尾」（进化）之所以模糊，是因为它们不在单一文件里，而是分散在 7 个模块。上面这张表就是完整链路。

---

## 二、缺陷清单（按严重度分级）

### S 级 — 违反「数据本体严格」（会让回测结论系统性偏斜）

#### S1. 入场可买性用「全日 change_pct」判涨停，是未来函数
- **位置**：`factor_backtester.py:862-863`（`_backtest_series` 入场 buyable）
- **现象**：`entry_lag=1`（所有因子的默认路径）用 `entry_chg`（= 入场日 t+1 的**全日**涨跌幅，收盘才知）判「涨停买不进」。但模块在 `:447` 注释 + `:471` 已经算好了**开盘即知**的 `entry_gap = open/pre_close − 1`，却只在 `entry_lag=0` 分支用。注释自己写着「供入场侧可买性判断（避开全日 change_pct 未来函数）」，默认路径却没用它。
- **双方向偏误**：
  - (a) 乐观：开盘一字涨停、盘中开板、收盘非涨停 → `entry_chg < lim` 判「可买」，但开盘根本买不进。
  - (b) 保守：开盘非涨停、盘中封板、收盘涨停 → 判「不可买」，实际开盘能买。
- **修复**：`entry_lag=1` 分支改为 `buyable = entry_gap.notna() & (entry_gap < lim - 0.3)`。对 h≥10 因子影响是二阶小（1/h 天），但这是「检验设计缺乏实际性」的直接证据，且修复零成本（entry_gap 已算好）。

#### S2. 行业分类 `industry_sw_l1` 是当前快照，无 PIT
- **位置**：`factor_backtester.py:431-434` `_load_industry` 读 `stocks.industry_sw_l1`；`:822` 映射
- **现象**：sector 因子 + sector 中性化 用「**今天**的行业归属」套「**历史**日期」。行业变更股、退市股被按今天的行业分类回填历史。
- **影响**：sector 因子（已证伪）的「死因」可能含假；更严重的是 **sector 中性化（活闸门）本身有偏**——银行偏大盘/医药偏小盘，若历史行业归属错了，Frisch-Waugh-Lovell 的残差也错。
- **修复**：需申万历史行业调整 PIT 表（当前无源）。退市股已被 delist 处理，行业变更股暂时无解 → 至少要在 sector 中性化的缺失审计里标注此盲区。

### M 级 — 「检验设计缺乏实际性 / 没有考虑市场」（用户点名的两类）

#### M1. regime 是「事后分面」不是「事前约束」
- **位置**：`factor_backtester.py:733-736` regime_warning 软告警；`param_tuner._weight` 的 ma_filter 等
- **现象**：回测用**同一套选股逻辑**跑牛熊，事后报告「牛 +0.21% 熊 −0.78%」但判决不改。实际部署不会在熊市继续满仓做多一个牛熊不对称的因子。
- **影响**：这是「没有考虑市场」的核心。`sector_ret` 牛市 alpha 是 size β 马甲、熊市净亏，若把「熊市空仓/减仓」作为**事前**约束，很多「regime 顺风」的假阳性会在进场前就被排除。
- **修复方向**：= #197（regime 条件化做深）——见第三部分。

#### M2. 选股比例 `selection=0.10` 固定
- **位置**：`factor_backtester.py:829` 参数；`factor_researcher.py:104` `_SEL_MAP`
- **现象**：只测过 top/bottom 10%。遗漏清单项：top 5% / top 20% / 市值权 / 逆波动率权 未扫。
- **影响**：单边负向过滤器（如 sector_rel_ret 做多胜者 −1.5%）的「排除宽度」取决于 selection，10% 之外的分位可能更干净。
- **修复**：= #198 扫。

#### M3. 权重方案只有等权
- **位置**：`factor_backtester.py:896-897` `top_ret = sel["fwd_ret"].mean()`
- **现象**：选中股等权，无市值权/逆波动率/IC 加权。等权对微盘股过度暴露（配合 size β 马甲放大假 alpha）。
- **修复**：= #198 扫（至少扫市值权，因为等权天然偏小盘，是 size β 马甲的温床）。

#### M4. 市场宽度维度在回测层缺席
- **位置**：`_backtest_series` 无宽度项；regime 分面只有 MA200 + 回撤深度
- **现象**：09-10 二八分化（指数涨但 4200 只跌）这种「指数失真」状态，回测的 regime 分面看不到。`market_state_daily` 宽度已修（见 [[finagent-index-vs-breadth-blindspot]]），但因子回测的 regime 维度没接宽度。
- **修复**：= #197（把宽度加进 dt_inst_net 的 regime 分面）。

### C 级 — 动态约束缺失（用户核心论点「因子在动态约束下成长进化」）

#### C1. 约束全部是静态常量
- **位置**：`factor_backtester.py` 顶部：`COVERAGE_MIN=0.20`、`CAPACITY_MIN_AMOUNT=1e7`、`BASE_COST/ILLIQ_COST/COST_CAP`、`ROUNDTRIP_COST`、`PERM_T_THRESHOLD`、`N_PERM`
- **现象**：这些是「一刀切」常量，不随 regime / 资金规模 / 时间演化。用户要的「动态约束」= 约束本身应该是有状态的、随环境更新的，而不是写死的。
- **设计提案**：见第三部分。

#### C2. 容量阈值静态一刀切
- **位置**：`factor_backtester.py:731` gate 11「中位成交额 ≥ 1000 万」
- **现象**：5 万账户（猎豹）和 500 万账户（鳄鱼）对同一只 1000 万成交额股票的可部署性完全不同，但闸门不分账户。且「中位」掩盖了组合内尾部微盘股的冲击。
- **修复**：容量闸门应按「账户资金规模 / 单票目标仓位」动态换算成「可买股数 ≤ 日均成交量的 x%」，而非固定金额。

### L 级 — 生命周期两端（进化端 + 获取端残留）

#### L1. 进化端缺「动态约束」反馈
- **位置**：`factor_pnl_tracker.deadzone` 只跟踪 IS/OOS 漂移
- **现象**：deadzone 判断「活体是否死亡」只看 OOS 超额漂移，不看「当前 regime + 容量下这个因子是否还能成长」。4 观察因子全 OBSERVING，从未触发 BROKEN——是「没漂移」还是「触发条件太钝」，当前分不清。
- **修复**：deadzone 加 regime 维度（当前 regime 下因子的 conditional 表现）。

#### L2. 多日动量窗口跨越送转断点仍污染
- **位置**：`factor_backtester.py:287-288` 注释自认
- **现象**：`|ret|>30%` 断点只堵「单日 close 收益」；ret_5d/20d 等多日动量窗口若跨越断点仍会污染。当前活因子不读 close 收益所以没爆，但 `sector_ret`/`sector_rel_ret` 读 close 收益会受影响（其证伪结论可能含此噪声）。
- **修复**：断点行应在「连续 close 分段」上切断多日动量，而非仅置单日 NaN。

---

## 三、「动态约束」设计提案（用户核心诉求，先设计不实现）

> 「因子要在动态约束下才能不断成长进化」——当前系统的约束（覆盖率/容量/成本/选股比例）全是静态常量，等价于「在固定环境里挑赢家」，而非「让因子在变化的环境里持续证明自己」。

三层动态约束（从易到难）：

### 第 1 层：约束随 regime 动态（M1/M4 落地）
- 把 `selection`、`COVERAGE_MIN`、regime 分面都接上 `market_state_daily` 的**宽度**维度（指数失真时降权）。
- 回测判决里，regime 从「软告警」升级为「条件化判决」：因子必须**在每个 regime 桶里都净正**才 PASS，否则降级为「regime 条件因子」（只在特定 regime 部署）。

### 第 2 层：约束随资金规模动态（C2 落地）
- 容量闸门从「固定 1000 万」改为「账户资金 → 单票目标仓位 → 可买股数 ≤ 日均成交量的 x%」。
- 成本模型从「全市场统一 Amihud 分层」改为「按账户下单规模的冲击成本」。

### 第 3 层：进化端闭环（L1 落地）
- deadzone 加 conditional 维度：因子在「当前 regime」下的 OOS 表现，而不是全样本 OOS。
- 因子从 observing → wired → live 的每次迁移，都要重新过「当前 regime + 当前资金」的约束，而非复用冻结时的静态快照。

---

## 四、本轮执行清单

| 顺序 | 任务 | 内容 | 状态 |
|------|------|------|------|
| 1 | #197 | dt_inst_net regime 条件化做深（接宽度/波动率/活跃度等维度，找有效 regime 门） | ✅ 完成 |
| 2 | #198 | 板块因子遗漏清单重审（lookback 扫描/选股比例/权重/宽度正交） | ✅ 完成 |
| 3 | S1 | 入场可买性 entry_chg→entry_gap 修复 | ✅ 完成（smoke-test：sector_rel_ret[high] days10 −1.525%→−1.366% NWt −7.89→−6.85，方向不变） |
| 4 | C1/C2 | 动态约束设计落地（需用户拍板范围） | 待定 |

### #197 结果（`scripts/_scratch_dtinst_regime.py`）
dt_inst_net 裸 net(h=20) 是 **fading 不是 sign-flip**：6 个市场维度全部净正（危机 +1.53% / 熊市 +1.23%），强度随
「低波（ir 0.517 vs 高波 0.224）+ 浅回撤（高位 0.525 vs 危机 0.265）+ 牛市」变强。ma_filter（市场>MA115）复现
sharpe 0.511，本质 = 避开危机回撤（保留率 危机 14% / 高位 98%）+ 牛熊趋势闸（牛 86% / 熊 12%），但**弱捕获波动率**
（低波 71% / 高波 43%）。波动率是描述性最强分面，但 vol_target/vol_band 干预已证非真杠杆（描述性 fading ≠ 可干预杠杆）。

### #198 结果（`scripts/_scratch_sector_missed.py`）
死亡结论在遗漏维度全面坐实：lookback 5/10/20/60/120 × selection 5%/10%/20% × 市值权/逆波动率 全部无正向 alpha。
唯一亮点：sector_rel_ret [high] 负向过滤器**全 lookback 强负**（NWt −8.4~−3.5），短 lookback（5-10 天）+ 窄 selection（5%）
最强（−2.10% NWt −8.30）。逆波动率权重把 high/low 两边都翻正，但 NWt 全 <2（低波动 β 马甲，与选哪边无关）。

---
关联记忆：[[finagent-sector-regime-conditioning]] [[finagent-param-tuner-lookahead-bug]] [[finagent-regime-dependence-verdict]] [[finagent-index-vs-breadth-blindspot]]
