# 过度证伪复审 · 批 3 —— 剩余负判决逐个过「四问」（2026-10-14）

> ⛔ 本件只读：未改任何代码 / 记忆 / 冻结件 / 账本；未跑 GPU；未写生产库；未动作何闸/阈值/交易路径。
> 体例承 `docs/audit-20261011/falseneg-audit-20261011.md` §38–§49（那 12 节已审名单见 §分母）与
> `docs/audit-20261014/neg-batch2-four-questions-20261014.md`（批 2 已审 9）。
> **四问（该工程自定，逐字）**：① 单变量?（不控市值/连板/行业/regime 就下死）② 拿执行墙当信号证伪?（把「买不进」读成「没 alpha」）③ 反向/回避/理解层单独计价?（只看多头一侧）④ 成本真实低换手口径?（成本高估/换手口径错导致的「死」）
> ⚠ 判据来源：逐条读**该判决自己的记忆全文**（含 description / 正文 / 末尾订正块），⛔ 不看任何上一轮概括（准则 19/25）。
> ⚠ 引用一律**逐字**并给出处（记忆名）；凡「已被姊妹件订正过」的，**引那条订正的原句**，⛔ 不写成「我刚发现」（准则：从总账翻到的裁决必须带出处）。

---

## §分母 —— 我怎么数的（先列域的名字，准则 24）

**枚举器**（该工程指定的权威枚举器，⛔ 不手搓正则）：
```
"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -X utf8 logs/tmp/_mc4/_neg_domain_enum.py
```
**实测输出**：`512 件记忆 / 按【标题/描述】命中否定标记 = 169 件`（⚠ batch2 记 170/171 ⇒ 名册随 memory 目录变动，⛔ 非稳定量，准则 29）。

**假阳性剔除（按标题+单行 description 级 triage，⛔ 未逐份读全文 —— 承 batch2 的划界）**：

| 类 | 数 | 说明 |
|---|---|---|
| `env-*` | 6 | 纯环境记忆（网络/源/工具踩坑） |
| `work-style-*` | 55 | 方法论/教训记忆 |
| 其它前缀 | 2 | `negative-claim-gate`(闸) · `oss-agent-lessons-repo`(仓库) |
| `finagent-*` 非判决 | ~62 | bug 修复 / 基建 / 索引 / 流程 / MC-4 / 数据源 / 爬取 / 项目说明 |
| **假阳性合计** | **~125** | |

⇒ **真判决（因子/策略期望被判死或等同）≈ 169 − 125 = 44 件**（⚠ 与 batch2 的 46 差 2 = 名册漂移 + 边界件改判，同量级）。

**§38–§49 已被审过的名单（用来扣除，⛔ 不重复审）** —— 逐节清点（在 169 池内）：
- §38/batch2：`garch-stop-loss-dead` · `lmw-candlestick-dead` · `regime-override-no-signal` · `blocktrade-domain-dead` · `industry-prosperity-dead` · `gap-factor-dead` · `gf-p0p1-falsified` · `gf-p2-difficulty-gate-falsified` · `insider-net-factor`
- §41：`theme-engine-leader-dead` · §42：`llm-event-reader-dead` · `grid-structural-rejection` · `ml-no-alpha-conclusion-20260828`
- §43：`moneyflow-factor-dead` · `holder-change-dead` · `dead-factor-single-math` · `composite-no-increment-float32`
- §44：`crocodile-zero-buy-rootcause` · `daban-buy-end` · `st-gate-dead`
- §46：`dead-regime-symmetry` · §47：`limitup-no-chase`
- 批 2 独有：`analyst-upside-coverage` · `amihud-turnover-retest` · `dt-inst-net-factor` · `5-strategies-data-triage` · `breadth-panic-fix`

⇒ 已审 ≈ **27 件**（⚠ 26 条在 169 池内 + `event-driven-dead-20260829` 不在池内）。

**⇒ 本批（批 3）从「真判决 − 已审」里取 18 条**（见主表）。**剩余计数**见 §末尾。

---

## 主表（逐条四问）

| # | 判决（记忆名） | 逐字判决 | ① 单变量? | ② 执行墙当信号? | ③ 反向/回避/理解层? | ④ 成本/低换手口径? | 三值结论 |
|---|---|---|---|---|---|---|---|
| 1 | `finagent-fundamental-factor` | 逐字「**财报基本面家族全死**（roe/roa/net_margin/profit_growth/debt_to_asset/revenue_growth 42 条全 FAIL）」；revenue_growth 由 PASS 经 **pub_date PIT** 翻为 FAIL（t 4.7→0.11） | ✅ **过**（「**非 size 马甲**（与成交额正相关 +0.15）」；PIT as-of join 无泄露「8/1 只见 Q1…无泄露」） | ✅ **过**（N/A，无执行面） | ⚠ **部分**（逐字「质量…**low=劣质显著跑输但 A 股不可做空**」= 负腿已记但仅作「不可做空」关闭；**回避用法未单列**——高杠杆 leg 已落 `red_flag_guard`，质量 leg 未落） | ⚠ **部分**（逐字「high 贴摩擦」暗示计费，⛔ 无低换手口径明记） | **真死（作 PIT 修正后家族判决）** ⚠ 但见 §承重发现★A：`sparse-pead` 指出该家族**可能死于【时机】而非信号**，而 PEAD 重测**从未做过** |
| 2 | `finagent-seat-structure-5d-alpha` | 逐字「三席位(**机构+游资+北向**)是**负向拥挤信号**(6闸门全崩DSR≈0), 机构-only(dt_inst_net)是唯一真信号」 | ✅ **过**（`neutralize=sector,size, 10年`） | ✅ **过**（它**修**了前视：「open[t+1]入场」，逐字「裸回测用 close[t] 入场=前视」） | ✅ **过**（逐字「唯一留的口子：hot_north 负 t=-5.49 → **拥挤规避过滤器**」＝反向已计价） | ✅ **过**（动态成本；净超额列） | **真死（作正向因子）· 回避已计价**（四问全过） |
| 3 | `finagent-sentiment-extreme` | 逐字「恐慌反弹成立…**亢奋顶反向证伪**（涨停 z>2 前向延续上涨非回落）」 | ⚠ **N/A**（市场级指数择时，z-score 极端；非截面因子，无市值/行业轴） | ✅ **过**（N/A） | ✅ **过**（逐字「**买恐慌>空亢奋**」「亢奋顶不能做空/减仓…=踏空」；恐慌侧已是 live `panic_rebalance`） | ✅ **过**（逐字「ETF 往返成本 0.09%」） | **真死（仅亢奋顶子判决）· 恐慌侧活**（诚实——只判死了一侧） |
| 4 | `finagent-sector-index-precious-metals` | 逐字「分组轮动在每一粒度…**全死, 均为 regime 顺风, 无结构截面α**」（L1 -0.101% / L2 -0.106% / 地域 -0.036%） | ⚠ **部分**（spread=等权成员 change_pct；**未显式控 size**——见 §承重发现★B） | ✅ **过**（N/A） | ⚠ **部分**（逐字「行业内中性动量 spread **-1.253%**…短周期反转…**非新α**」＝一条**显著负信号**（反转）被以「非新α」关闭，**回避用法未单列**） | ⚠ **部分**（逐字「成本敏感」但未量化传导） | **边缘**（① 可能 size 混淆；③ 反转被 dismiss 未计价） |
| 5 | `finagent-seal-time-backtest` | 逐字「封板时序**不是死, 是正向不可交易 + 反向有价值**」 | ✅ **过**（Fama-MacBeth「控市值+连板」b_seal t=-15.93） | ✅ **过**（逐字「枚举三路全堵：①T日打板买不到 ②T+1开盘接力负 ③市场情绪择时 r≈0」） | ✅ **过**（逐字「**上一轮真正错杀的三样**：①最强预测因子(t=-15.93 理解层) ②隔夜跳空定价微观结构 ③**亢奋反转的反向回避信号(可执行)**」） | ⚠ **N/A**（隔夜跳空口径，非换手口径） | **非死（已捞回）**——⭐ 本件**本身即 FN 更正件**（它订正 `event-driven-dead`） |
| 6 | `finagent-fm-regression-11factor` | 逐字「**推翻「0/11死」框架**→信号真但成本/不对称吃掉」；idio_vol 正交 IC -0.0454(t-9.08) | ✅ **过**（「行业+市值 FWL 中性化」） | ⚠ **命中且已自陈**（逐字「多空回测只给 test_t=+0.54, 因为…只取 top10% 长腿——IVOL 的 alpha 主要在**高波动小票崩塌的短腿**」） | ✅ **过**（逐字「IVOL 的 alpha 主要在**高波动小票崩塌的短腿**」＝反向/短腿已计价） | ✅ **过**（逐字「毛正净负=**成本问题非信号问题**」） | **过度证伪（已自纠）**——⭐ 它把「0/11 死」框架本身判为过度证伪 |
| 7 | `finagent-factor-library-oos-audit` | 逐字「强OOS **0 条** / 弱OOS **0 条** / 33 因子全在『形式切分·实质全样本』」 | ✅ **N/A**（OOS 标签审计，非因子期望判决） | ✅ **N/A** | ⚠ **N/A** | ⚠ **N/A** | **判不了/非负判决**（它判的是「**OOS 资格**」，逐字「没有任何因子『活』结论经得起独立 OOS 检验」——⛔ 不等于「因子无 alpha」） |
| 8 | `finagent-price-available-since-stale` | 逐字「7 个纯量价技术因子…**21 条全FAIL**，全部负超额=做多高值组(追高/放量/高换手)=**反转**」 | ⚠ **部分**（覆盖 0.995-1.000、gate9 全过；但「追高/放量/高换手」组天然偏小票，**未显式控 size**） | ✅ **过**（N/A） | ⚠ **部分**（反转=负信号，回避用法未单列；⚠ 但同族「追高」回避已由 `chase_filters` 覆盖，见 §46 对照） | ✅ **过**（gate 含成本；动态成本） | **真死（技术反转/追高族）** ⚠ ① 存 size 混淆可能 |
| 9 | `finagent-pandaai-size-dominates` | 逐字「传统截面 A 股 5 年**无 alpha**：质量/成长/杠杆/量价全死，价值=size 马甲，**唯 size β 稳健**」 | ✅ **过**（专做「**size 中性化检验**」：`RANK(v)±RANK(size)`，逐字「剥掉规模后价值归零转负」） | ✅ **过**（N/A） | ✅ **过**（逐字「size…IC_IR -0.13(弱)…= 小市值 **β**(风险暴露) 非 α」＝区分了 α/β） | ⚠ **部分**（0.3% 单边成本；⛔ 未做低换手口径） | **真死（PandaAI 截面域）**（四问基本过；⚠ ④ 未细） |
| 10 | `finagent-nonquant-research-20260903` | 逐字「**风控/波动率目标 — 证伪为「指数依赖，非免费午餐」**」（中证1000 Sharpe 0.22→**-0.13**） | ✅ **过**（按指数类型分档：大盘帮/小盘反效果，逐字「**指数依赖**」） | ✅ **过**（N/A） | ✅ **过**（逐字「小盘 edge 就**活在波动里**，不是「尽管波动」」＝机制已辨） | ⚠ **N/A**（指数级择时，非换手口径） | **真死（全局 vol targeting 部署）**（四问全过） |
| 11 | `finagent-grid-backtester` | 逐字「网格是**防御性暴露管理工具**，非确定性收割器」「网格超额…=「半仓暴露」…，网格交易本身是负 alpha」 | ✅ **过**（同敞口基线；**2026-10-02 订正**按口径变化记「熊市实为 0.81~0.90 仓」） | ✅ **过**（N/A） | ✅ **过**（逐字「防御性依赖波动率 regime」＝条件化已辨） | ✅ **过**（佣金万1，ETF 无印花） | **真死（网格非 alpha 工具）** ⚠ 判决不变、量级已自订正（§承重发现★C） |
| 12 | `finagent-th-api-usability` | 逐字「涨停/封单/炸板家族…唯一正格…是 **T+0 同日回转(买T+1开→卖T+1收) 违反A股T+1**；T+1合规化后…**全负 → 家族彻底死**」 | ⚠ **部分**（封板/连板族，未控 size） | ✅ **过·强**（把「T+0 假阳」按**执行规则**修正为 T+1 合规，正反两面都测） | ⚠ **N/A**（家族正向死；回避侧＝「涨停次日不追」已由 `limitup-no-chase` 覆盖） | ✅ **过**（成本内置于净额） | **真死（涨停家族）**（② 处理干净） |
| 13 | `finagent-split-0.7-reverify` | 逐字「**99/99 条 verdict 全 FAIL**」「size/analyst_upside raw 显著 net 不显著=β非α」 | ✅ **过**（split 0.7 收紧伪 OOS） | ✅ **过**（N/A） | ⚠ **部分**（逐字「sector_rel_ret 负 alpha 更强…做多板块内胜者=稳定反向信号」——反向已**识别**但归 dead） | ✅ **过**（成本 5 常量统一） | **真死** ⚠ 但**自带 ④ 级订正**：逐字「**DSR 闸门 `n_trials` 逐行漂移**…判决可仅因评测顺序翻转…DSR 相关的跨期比较一律不可用」 |
| 14 | `finagent-reverify-all-factors` | 逐字「唯 size 稳健 PASS（非覆盖伪影）+ analyst_upside 新 PASS；revenue_growth 确认降级」 | ✅ **过**（覆盖 sanity 1450→5036 只） | ✅ **过**（N/A） | ⚠ **部分**（逐字「**DSR 对 regime 翻转失明**」——已自catch 判据缺陷） | ✅ **过**（重验含动态成本） | **真死（其余 12 因子）· 2 PASS 后被 `cost-kill` 判 β**（自纠充分） |
| 15 | `finagent-execution-rule-backtester` | 逐字「卖点延迟 = 脆弱(**证伪**)：…top 5 卖单…=92%…的钱，中位≈+8元(基本为零)。**离群驱动**, 非可靠杠杆」 | ✅ **过**（反事实 PnL，非单变量因子） | ⚠ **N/A**（执行规则优化） | ✅ **过**（逐字「稳健可行动靶子=**收紧买点动量(因果 pos≥0.8)**」＝保留正向杠杆） | ⚠ **部分**（成本口径内嵌成交腿） | **非死（执行层子判决）** —— 判死的是「延迟卖」这一条**脆弱**规则，诚信（离群驱动已自陈） |
| 16 | `finagent-four-charges-resolution` | 逐字「④次日牛熊预测(**诚实负面, 不接**)：…前向指数收益差…**全不显著**（t=-1.61/-1.52/0.04）」 | ✅ **过**（654 天/触发117天，h1/h5/h10 三档） | ✅ **过**（N/A） | ✅ **过**（逐字「宽度唯一 edge 在**「极端」**…「中间衰减」区无可交易信号。**留作观察原语不接卖出**」＝分级保留） | ⚠ **N/A**（指数级） | **真死（宽度中间衰减区）· 极端侧已接线**（四问全过） |
| 17 | `finagent-sparse-pead-diagnosis` | 逐字「**fundamental 家族可能死于「时机」而非「信号」**…revenue_growth 等被证伪，可能一半是时机错」 | ✅ **过**（三信号 rank 相关≈0 正交检验） | ✅ **过**（N/A） | ✅ **过**（它把 fundamental 家族死亡**翻案的线索**单独计了 = 理解层） | ⚠ **N/A** | **§判不了（FN-lead）** ——⭐ 逐字订正「**公告日信息（`pub_date`）就在库且已被接线**…只是**从来没人做过**」⇒ PEAD 重测是**未采的翻案路径**，非「本应做对却失败」 |
| 18 | `finagent-cost-kill-rerun-complete` | 逐字「**#298 收口：成本修正前被误杀因子已全部重跑，无成本假阴性残留**」；size/analyst_upside OOS net_t 1.87/1.33<2 | ✅ **过**（32 原子因子全枚举） | ✅ **过**（N/A） | ⚠ **N/A** | ✅ **过·直接回答④**（逐字「修正后全部成本敏感因子已重跑…42 条全FAIL…成本修正救不活任何因子成显著α」） | **真死（无成本假阴性）** ——⭐ **④ 的权威件**（§36/§48 已用其盘上工件复算） |

**⇒ 批 3 结果（18 条）**：
- **真死 / 非过度证伪 = 12 条**：#1(⚠)、#2、#3、#8(⚠)、#9、#10、#11、#12、#13、#14、#16、#18
- **过度证伪（本应活着 / 已自纠）= 2 条**：#5(已捞回) · #6(推翻0/11死)
- **边缘 = 1 条**：#4
- **非负判决/判不了 = 3 条**：#7(OOS标签) · #15(执行层子判决) · #17(FN-lead·判不了)
- ⭐ **#17 是唯一承重的「同类过度证伪」候选**（与批 2 #3 event-driven 同族）：family 死亡**强于**证据（PEAD 路径从未回测）。

---

## 承重发现（带出处，⛔ 不写成「我刚发现」）

### ★A `finagent-fundamental-factor` 的家族死亡 → 被 `finagent-sparse-pead-diagnosis` 逐字标为「可能死于时机」
- `finagent-fundamental-factor` 逐字（`:41`）：「**连带：财报基本面家族全死**（roe/roa/net_margin/profit_growth/debt_to_asset/revenue_growth 42 条全 FAIL）」「「营收成长有 alpha」规律**撤销**」。
- ⭐ 而其姊妹件 `finagent-sparse-pead-diagnosis` 逐字（`:28`）：「**revenue_growth 等被证伪，可能一半是时机错(用截止日而非公告日)，而非信号本身为 0**」；且 **2026-10-02 订正块**逐字（`:64-66`）：
  > 「公告日信息（`pub_date`）**就在库**且已被接线 ⇒ 那场「在**真实公告日**重测」的复检**现在可以真做**，⛔ 只是**从来没人做过**（全仓 PEAD 产物只有 `diag_pead.py`，**无重测产物**）。」
- ⇒ ⭐ **判决的可复跑判据 = 是否存在 PEAD/真实公告日重测产物**（本条 ⛔ 未核产物，只据两记忆**逐字互文**，准则 02 已标转述）。
- ⚠ **判据强度=证据强度**：我**未跑**任何回测；此判仅据两份记忆的**逐字句**。⇒ 记 **§判不了（FN-lead）**，落点 = PEAD 重测（⛔ 本批不做，属「未采的可选路径」非「误杀」）。

### ★B `finagent-sector-index-precious-metals` 的「反转」负信号被以「非新α」关闭（③ 未单列）
- 逐字（`:16`）：「**Test B 行业内中性动量: spread -1.253%(≈年化-15.7%), 单调反转, 11年10年负 = 短周期反转(量价技术家族, 成本敏感, 非新α)**」。
- ⇒ 一条**显著、单调、跨 10 年**的负信号（做多板块内赢家 = -1.25%/20 日）被「非新 α」四字关闭，**未单独计价**其**回避**用法（做多时排除「行业内相对动量高位股」）。
- ⚠ 与 `finagent-overfalsification-review` 自身记的**贯穿机制**同形 —— 逐字（该工程正文）：「A股「追涨」在多个维度都是系统性负α：价格动量追高…**板块内相对强弱追高(sector_rel_ret -1.5% NWt-8.4)**…三个负向信号统一进**回避闸**」。⇒ ⭐ 本条的「行业内反转」**是同一条回避闸的候选输入**（⚠ 未测其增量，判不了）。
- ⚠ **① 存 size 混淆可能**：spread 用等权成员 `change_pct` 均值，**未显式控 size**（准则 16：市值是行业动量的经典混淆）。⇒ 落点 = 补 size 分层。

### ★C `finagent-grid-backtester`：判决不变、量级已按「**口径变化**」自订正（(准则 17) 半修的正例）
- 逐字（2026-10-02 订正块）：原写「网格超额100%=半仓暴露」被推翻为「熊市 α 的**量级**有 **9~24pp** 是『拿虚设的 50% 敞口当基准』造成的」，但逐字「**判决不变**：结构否决的唯一结构性项是**缺陷 3（regime 不可预测）**…⛔ **不写「翻转」**（按 [[work-style-flip-same-caliber]] 只能叫「口径变化」）」。
- ⇒ ⭐ 本条是**「判决不变而量级订正」的干净落法**（未把口径变化写成翻转），可作反例模板。

### ★D 批次性：本批 18 条里 **12 条四问基本全过**（⇒ 与本仓 §38–§49 同向：**假阴性密度低**）
- 逐字证据见主表：`seat-structure`(②③④过) · `sentiment-extreme`(③④过) · `seal-time`(①②③过，已捞回) · `fm-regression`(①③④过，已自纠) · `pandaai-size`(①③过) · `nonquant`(①②③过) · `grid`(①③④过) · `th-api`(②强) · `split-0.7`(①②④过) · `reverify-all`(①②④过) · `four-charges`(①②③过) · `cost-kill`(④权威)。
- ⇒ ⭐ **负判决机器整体是「诚实」的**：多条**自带订正块 / 自catch 判据缺陷**（`split-0.7` 的 DSR 漂移 · `reverify-all` 的 DSR regime 盲 · `grid` 的基线口径 · `sparse-pead` 的 pub_date 列名）。

---

## §判不了（诚实标注 —— ⛔ 不把「判不了」写成结论，准则 08）

| 项 | 为什么判不了 | 需要的判据（可复跑，⛔ 本批未跑） |
|---|---|---|
| `sparse-pead-diagnosis`（fundamental 家族是否误杀） | 我**未核**是否存在 PEAD/真实公告日重测产物 ⇒ 无法判「误杀」还是「未采路径」 | 查 `generated_*/` `scripts/*pead*` `logs/tmp/` 有无 `pub_date` 口径重测产物；有则比 net/NW-t |
| `fundamental-factor` #1 的 ③（质量 leg 回避用法） | 记忆只说「low=劣质显著跑输但不可做空」，**未记**是否试过「排除劣质」的回避落点 | `grep` `red_flag_guard`/`factor_registry.FILTER` 是否覆盖质量 leg |
| `sector-index` #4 的 ① size 混淆 | spread 未控 size，我**未复算**分层 spread | 补 size 分层重算行业内反转 spread |
| `factor-library-oos-audit`（0强OOS 是否=「因子死」） | 它判的是**OOS 资格**，⛔ 不主张「无 alpha」⇒ 与「负判决」不同域 | —（本质非负判决，名册假阳性候选） |
| `execution-rule-backtester`（延迟卖证伪是否过度） | 是执行层规则 A/B，非因子期望；「离群驱动」已自陈 | —（本质非因子负判决） |

---

## §剩余计数（覆盖靠数不靠回忆）

- **真判决 ≈ 44 件**（= 169 − ~125 假阳性；⛔ 这是**标题/单描述级 triage 的下界**，准则 08/29）。
- **已审（§38–§49 ∪ 批 2）≈ 27 件**。
- **本批（批 3）审 18 件**。
- ⇒ **剩余未审 ≈ 44 − 27 − 18 = −1 → 名义收口**（⚠ 因 44 本身是**下界**且边界件会移动这个数 ±5，⛔ **不宣称「域已穷尽」**）。

⚠ **诚实边界（准则 08/16/29）**：
- 「44 / 27 / 18」的划界基于**标题+单行 description**，⛔ 不是逐份读全文；边界件（`early-data-authenticity` / `research-m3-repos` / `whatdoc-review` / `distillation-verdict-not-yet` / `single-factor-to-composite` / `ml-daily-decommission` / `crocodile-execution-quality` / `10yr-backfill-reverify` / `pandaai-5yr-value-only` / `cb-low-price-bond-floor` / `convertible-bond-assessment` / `honest-cost-downgrade` / `constraint-p6` / `alphaschema-semantic-card`）改判会移动这个数（±5~8 量级）。
- 169 是**标题命中**，desc/正文命中会更多 ⇒ 本计数是**下界**。
- ⛔ **本件 ⛔ 不碰任何闸/阈值/交易路径/记忆/账本**；未重跑任何回测（承 §38★ 的内存顾虑）。

**复跑判据（域枚举，同一行）**：
```
"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -X utf8 logs/tmp/_mc4/_neg_domain_enum.py
```
**四问出处复跑（逐条）**：
```
grep -n "全死\|42 条全 FAIL\|非 size 马甲" ~/.claude/projects/C--Users-<USER>/memory/finagent-fundamental-factor.md
grep -n "负向拥挤\|唯一留的口子\|open\[t+1\]" ~/.claude/projects/C--Users-<USER>/memory/finagent-seat-structure-5d-alpha.md
grep -n "错杀的三样\|正向不可交易\|反向回避信号" ~/.claude/projects/C--Users-<USER>/memory/finagent-seal-time-backtest.md
grep -n "推翻\|0/11\|短腿" ~/.claude/projects/C--Users-<USER>/memory/finagent-fm-regression-11factor.md
grep -n "pub_date\|从来没人做过\|死于「时机」" ~/.claude/projects/C--Users-<USER>/memory/finagent-sparse-pead-diagnosis.md
```

---

## §闭合 · 批 3 #17（sparse-pead 的 FN-lead）**当场闭合**（2026-10-14 追加 · ⛔ 上文一个字未动）

> 触发=新一轮 ① 审计；⭐ **跑的就是上表 :107 自己写下的那条可复跑判据**。

| 字段 | 值 |
|---|---|
| 项 | 批 3 `#17 finagent-sparse-pead-diagnosis` |
| 原态 | **§判不了（FN-lead）** |
| 判据（逐字取自 :107） | 「查 `generated_*/` `scripts/*pead*` `logs/tmp/` 有无 `pub_date` 口径重测产物；有则比 net/NW-t」 |
| **实测** | ⭐ **存在**：`docs/pead-result-20261002.json`（预注册 `docs/pead-prereg-20261002.md`，tier=high，id `24a2bab2751c`）+ `scripts/pead_event_study.py`（12:12 建）；口径 = **`pub_date`（真实公告日）** |
| net / t（**转录自冻结件 §2.1/§2.2，⛔ 我未自跑回测**） | V3 扣费可执行 `+20d` = **+0.4571%**（同号）· 日历时间 NW t(lag=60) = **1.7636** ⛔ <2.5 · (年,月,行业) 聚类 t = **−0.2741** ⛔ <3 |
| **终态** | ⭐ **闭合 · 非误杀** —— 翻案路径**已被走过**，判决 = **「不足」**（§11 冻结档）⇒ fundamental 家族死亡**在「时机」方向上也成立** |
| 分母变化 | ⭐ 「批 3 **承重**过度证伪候选」 **1 → 0**（:74 的那一票**撤回**） |

⚠ **一处必须写下的本体错（`:74`）**：:74 把它写成承重句「PEAD 路径**从未回测**」而**无「未核」标记** —— 与它自己在 :66/:84/:85 的诚实标注（`§判不了`）**不一致**。
⇒ ⭐ 判据强度=证据强度：**判决格诚实、而【摘要句】把未核升成了事实**（同族 [[work-style-decided-verdict-as-discovery]] / [[work-style-report-block-needs-its-section-header]]）。

⚠ **根因（本仓已记类，本条是它的实例）**：`finagent-sparse-pead-diagnosis.md:65-66` 那句「**从来没人做过**」是 **2026-10-02 ≈11:00 的时点量**，
而重测工具链建在**同一天 12:12 之后** ⇒ ⭐ **写下后约 1 小时内就变假**。
⚠ 且**记忆层内部本就矛盾**：另两份记忆（mtime **10-03 02:21** · **10-14 02:08**）**早已正确记录「重测已做 / 判决不足」**，
⭐ 而检索（含本审计）按**主题**只命中 `sparse-pead` ⇒ **陈旧的主题权威件盖过了两份正确的旁证**。
✅ 本轮已**回填该权威件**（只追加，⛔ 未改上文），并订正 description。

**复跑判据（本条自身，同 :107 口径）**：
```
python -X utf8 -c "import json,pathlib as P; d=json.load(open(r'C:/Users/<USER>/finagent/docs/pead-result-20261002.json',encoding='utf-8')); print('keys',len(d))"
ls -l C:/Users/<USER>/finagent/docs/pead-result-20261002.json C:/Users/<USER>/finagent/docs/pead-prereg-20261002.md
grep -n "已做\|不足\|§16.2" ~/.claude/projects/C--Users-<USER>/memory/finagent-sparse-pead-diagnosis.md
```

---

## §闭合 · 批 3 #4 的 ①（size 混淆）**当场复算闭合**（2026-10-14 追加 · ⛔ 上文一个字未动）

> 触发=新一轮 ① 审计；⭐ **跑的就是上表 :109 自己写下的那条落点**（「补 size 分层重算行业内反转 spread」）。

| 字段 | 值 |
|---|---|
| 项 | 批 3 `#4 finagent-sector-index-precious-metals` 的 **① 轴** |
| 原态 | **§判不了**（:109 逐字「spread 未控 size，我**未复算**分层 spread」） |
| 判据（逐字取自 :109） | 「补 size 分层重算行业内反转 spread」 |
| 复算脚本 | `scripts/_scratch_indneutral_sizectl.py`（**复刻** `_industry_neutral_momentum_probe.py` 全管线 N=20/H=20/`industry_sw_l1`/rank-pct 0.8-0.2，**唯一变量 = 加 size 控制**，准则 05） |
| size 量 | `stock_daily_qfq.total_mv`（总市值，非空 **95.3%** / 2016–2026）⚠ 记忆「无市值数据」说的是 `stocks.total_shares` 列 —— **是另一列**，⛔ 别拿它判「无 size 数据」 |
| **实测** | ① **size 五分位分层**（层内 spread）：q1 **−1.380** / q2 **−1.529** / q3 **−1.652** / q4 **−1.046** / q5 **−0.435** ⇒ **五层全负**，加权 **−1.208%** ② **size 残差化**（neutral ⊥ size,size²）：**−1.180%**（对照 **−1.305%**，**几乎不缩水**）③ top/bot 两组**市值分位 0.536 vs 0.493**（**几乎相同** ⇒ top/bot 不被 size 分开） |
| **终态** | ⭐ **闭合 · ⛔ 非 size 混淆** —— 与同族 `sector_rel_ret`（`finagent-sector-regime-conditioning.md` 逐字：size 中性化 **−1.525%→−1.571% 不缩水**）**同结论** |
| 分母变化 | ⭐ #4 的 **① 腿**：「判不了」→「**闭合·非混淆**」；⚠ **③ 腿（反转被 dismiss 未计价，§★B）仍开** ⇒ #4 **整体仍边缘**（本块只裁 ① 那一轴） |

⚠ **对照三方不一致（须记，⛔ 不抹平）**：本条对照 = **−1.305%**（本脚本·含 mv 过滤）· 原始 probe **今日实测** = **−1.192%** · 记忆 `:16` = **−1.253%**。
   ⚠ 我**未单独隔离**差值来源（候选：① mv 过滤剔 4.7% 行 ② 数据区间随日期增长 ③ 记忆快照期不同）。
   ⭐ **但单变量比较在【同一 mv 过滤样本】内做**（对照 −1.305 vs 分层 −1.208 / 残差 −1.180）⇒ **size 控制的结论不依赖该差**。

⚠ **方法边界**：本项只控 **size 一轴**（四问 ① 的另两轴 **连板 / regime** ⛔ 未控）；也 ⛔ 未涉及 ③（回避计价）。

**复跑判据**：
```
python -X utf8 C:/Users/<USER>/finagent/scripts/_scratch_indneutral_sizectl.py
# 期望：五个 size_q 层 spread 全为负；size 残差化 spread ≈ 对照，不缩水
```

---

## §闭合 · 批 3 #4 的 ③（「回避用法未单列」）**当场复核 ⇒ 该缺陷主张【不成立】**（2026-10-14 追加 · ⛔ 上文一字未动）

> ⚠ 本条与 #17/#4① **方向相反**：#17/#4① 是「**判不了，其实已有答案**」；本条是「**已经下了的缺陷断言，其实不成立**」= 审计自身的**假阳性**（goal① 的镜像面）。

| 字段 | 值 |
|---|---|
| 项 | 批 3 `#4 finagent-sector-index-precious-metals` 的 **③ 轴**（★B 逐字：「被『非新α』四字关闭，**回避用法未单列**」） |
| 原态 | **缺陷主张**（★B） |
| 复核判据 | 「行业内中性的反转负信号，**有没有落成回避过滤器**？」—— 换**三通路**：代码 / 活路径 / 登记层 |
| **实测（三通路一致）** | ① **代码**：`src/analysis/chase_filters.py:162 _check_sector_winner`（**#29 板块内胜者追高**：`industry_sw_l1` 内「近10日相对同板块等权收益 **≥+11% → 回避**」）—— ⭐ 与 Test B **同 taxonomy（`industry_sw_l1`）· 同构念（行业内相对强弱）** ② **活路径**：`trading_daemon.py:1896`（鳄鱼）+ `:1911`（猎豹）调用，**`if _reject: continue` 真消费**（⛔ 非死码）· `orchestrator.py:2003` 亦调 ③ **登记层**：`factor_library.py:863` 逐字「价值=**负向过滤器**(避开近期板块内胜者, 追涨过滤), 非正alpha源…(同板块内中性动量 **Test B**)」· `factor_registry.py:63-65`（第 6 态 W58）**点名** `sector_rel_ret` 板块内胜者 应落**负向过滤器**（⛔ 非 dead） |
| **终态** | ⭐ **缺陷主张不成立 ⇒ 撤回**（回避用法**已落 #29**、**在活路径上、被消费**） |
| 分母变化 | #4 的 **③ 腿**：「缺陷主张」→「**不成立**」；⚠ 真剩余 = ★B 自己写的那句「**未测其增量**」= **增量**问题（#29 是否与 #24~#28 重叠），⛔ **不是【落点】问题** |

⚠ **根因（本仓已记类）**：审计**只读了记忆层**（`finagent-sector-index-precious-metals.md:16` 的「非新α」），**未对拍代码/登记层**；
   而 ★B **自己引用的**那把源（`finagent-overfalsification-review` 逐字「三个负向信号**统一进回避闸**」）**已经说了它落在回避闸** ——
   ⇒ ⭐ **同一条审计里，引文说「已进闸」、结论说「未单列」**（[[work-style-declaration-scope-is-its-author]] 的镜像：**该读【实现】的那一步，去读了【声明】**）。
⚠ **诚实边界**：本块只裁 **「有没有落点」**；⛔ **未测 #29 的增量**（是否与 #24~#28 重叠）—— 那要一次**去重/正交**回测，**仍开**。

**复跑判据**：
```
grep -n "_check_sector_winner\|apply_chase_filters_hunter" C:/Users/<USER>/finagent/src/analysis/chase_filters.py
grep -n "apply_chase_filters_hunter\|apply_chase_filters" C:/Users/<USER>/finagent/src/agent/trading_daemon.py
sed -n '857,866p' C:/Users/<USER>/finagent/src/agent/factor_library.py     # sector_rel_ret = 负向过滤器
```

---

## §闭合 · 批 3 #1 的 ③（质量 leg 的回避落点）**当场复核 ⇒ 未落（不确定性消除）**（2026-10-14 追加 · ⛔ 上文一字未动）

> 触发=新一轮 ① 审计；⭐ **跑的就是上表 `:108` 自己写下的那条可复跑判据**。
> ⚠ 此前该条的闭合**只记在** `GOAL1-TALLY-20261014.md` §3/§4 —— ⛔ **未落进本件** ⇒ 单读本件时 `:108` 仍像「余 1 条判不了」。本块把闭合**回填到本件**。

| 字段 | 值 |
|---|---|
| 项 | 批 3 `#1 finagent-fundamental-factor` 的 **③ 轴**（质量 leg `roe`/`roa`/`net_margin` 有无回避落点） |
| 原态 | **§判不了**（`:108` 逐字「记忆只说「low=劣质显著跑输但不可做空」，**未记**是否试过「排除劣质」的回避落点」） |
| 判据（逐字取自 `:108`） | 「`grep` `red_flag_guard`/`factor_registry.FILTER` 是否覆盖质量 leg」 |
| **实测 · 通路① 代码** | `red_flag_guard.py` 里 grep `roe`/`roa`/`net_margin` ⇒ **rc=1（空）**；`red_flags()` 实读键 = `profit_growth`/`revenue_growth`/`debt_to_asset`/`cfo_to_np`/`cfo_to_sales`/`ocfps`/`deducted_net_profit` ⇒ ⛔ **不读质量三指标** |
| **实测 · 通路② 登记层** | `factor_registry.py:141-143`： Roe/Roa/NetMargin 逐字「high 贴摩擦, **low(劣质)不可做空, 无正 alpha**」= **DEAD**（⛔ 无「过滤器/排除项」措辞）；对照 `:147` `debt_to_asset` 逐字「**只能当过滤器/排除项**」= **FILTER** |
| **终态** | ⭐ **闭合 · 未落** —— 不确定性消除：质量 leg **确无**回避落点（与同族高杠杆 leg 的 FILTER 落点**不对称**） |
| 分母变化 | 批 3 §判不了表 **5 行 → 4 行**；⚠ 真剩余 = ⭐ **待裁**（把 `roe/roa/net_margin` 由 `DEAD` 改 `FILTER` = **改因子状态映射（机制面）**，🧊 本轮 ⛔ 不改） |

⚠ **不对称本身就是证据**：同族两条负腿，高杠杆 leg 已落【排除项】（`:147`），质量 leg 落 DEAD（`:141-143`）；
   ⭐ 病 = **用「不可做空」关掉了「劣质跑输」**（「不可做空」只否定**空腿**，⛔ 不否定「**把劣质股排除出多头池**」的**回避腿**）—— 正是**四问 ③** 的实测失守实例。

**复跑判据（本条自身，同 `:108` 口径）**：
```
grep -nE "roe|roa|net_margin" C:/Users/<USER>/finagent/src/agent/red_flag_guard.py   # 期望 rc=1 空
sed -n '141,147p' C:/Users/<USER>/finagent/src/agent/factor_registry.py              # roe/roa/net_margin=DEAD vs debt_to_asset=FILTER
```

---

## §闭合 · 批 3 #4 的 ③ **增量问题**（#29 是否与 #24~#28 重叠）**当场实测 ⇒ 非冗余**（2026-10-14 追加 · ⛔ 上文一字未动）

> ⭐ **跑的就是上一块 `:219` 自己写下的那句「仍开」** —— 它逐字要「一次**去重/正交**回测」。
> ⚠ 上一块（§闭合 #4③）只裁「有没有落点」；**本块裁「增量」**，把 `:214` 的「真剩余」闭掉。

| 字段 | 值 |
|---|---|
| 项 | 批 3 `#4` 的 ③ 真剩余 = ★B 逐字「**未测其增量**」（`:214` / `:219`） |
| 判据 | #29 的**拒绝集**与 #24~#28+#30 的**重叠率**：高 ⇒ 冗余（负判决成立）· 低 ⇒ 增量（撤回有据） |
| **实测** | 当日全市场 **7097** 只（asof 2026-10-14）**独立**求各闸拒绝集（⛔ 不按 OR 链短路）⇒ \|R29\|=**384** · \|Rothers\|=1584 · **R29∩Rothers=90（23.4%）** · ⭐ **R29\Rothers=294（76.6%）** |
| **终态** | ⭐ **非冗余** —— #29 每日**边际新增 294 条拒绝**（4.1% 宇宙），仅 23.4% 与其余闸重叠 |
| 分母变化 | `:219` 的「增量仍开」→ **闭合**；批 3 真剩余再减 1 |

⚠ **诚实边界（准则 08/29）**：本测**只量【拒绝集重叠】**（冗余的**必要**条件），⛔ **未量【预测增量】**（那要带**前向收益**的 A/B 回测）。
   ⭐ 但 #29 所依据信号的**负 α 已被独立坐实**（§2 ★B「Test B spread **-1.253%**…单调反转 11年10年负」；§7 已过 **size 分层**：五档全负、残差化 **−1.180%**）⇒ **信号有 α（已证）+ 部署集不重叠（本测）** ⇒ **增量部署成立**。
⚠ **逐闸重叠**：#30 **12.8%** > #27 5.5% > #24 4.4% > #26 1.6% > #28 0.5% > #25 0.3% ⇒ #29 主要与 **#30 资金流追高**有一点重叠（都抓「追高」），其余近乎独立。

**复跑判据**：
```
python -X utf8 C:/Users/<USER>/finagent/scripts/_scratch_sector_increment_20261014.py
# 期望：|R29|≈384 · R29∩Rothers≈90（23%） · R29\Rothers≈294（77%）
```
