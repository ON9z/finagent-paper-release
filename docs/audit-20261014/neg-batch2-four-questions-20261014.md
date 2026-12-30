# 过度证伪复审 · 批 2 —— 9 个负判决逐个过「四问」（2026-10-14）

> ⛔ 本件只读：未改任何代码 / 记忆 / 冻结件；未跑 GPU；未写生产库。
> 体例承 `docs/audit-20261011/falseneg-audit-20261011.md` §33/§36/§37/§38/§39（§38 已做 9 个，§39 把 garch 跑到底）。
> **四问（该工程自定，逐字）**：① 单变量?（不控市值/连板/行业/regime 就下死）② 拿执行墙当信号证伪?（把「买不进」读成「没 alpha」）③ 反向/回避/理解层单独计价?（只看多头一侧）④ 成本真实低换手口径?（成本高估/换手口径错导致的「死」）
> ⚠ 判据来源：逐条读**该判决自己的记忆全文**（含文件头 / 正文 / 末尾订正），⛔ 不看任何上一轮概括（准则 19/25）。

---

## 主表

| # | 判决 | ① 单变量? | ② 执行墙当信号? | ③ 反向/回避/理解层? | ④ 成本/低换手口径? | 判 | 判据（可复跑） |
|---|---|---|---|---|---|---|---|
| 1 | `finagent-dead-factor-single-math` | ✅ **过**（12 数学 × 23 因子干预矩阵；已按 plateau/keep 分离噪声——逐字「翻正多的kelly/own_dd_off/own_ma全boundary/peak+keep塌缩到5-15%」） | ✅ **过**（无执行面；逐字「读 `_rawseries_*.npz` 缓存**不回测**」） | ⚠ **作用域外**（口径=长头 sharpe，逐字「产出 Δsharpe 矩阵 + verdict/keep 分布」；未测反向/回避） | ⚠ **无成本模型**（gross sharpe） | **真死（元判决·作用域内）** ⚠ 风险在**引用**不在判决：⛔ 不许升格为「死因子空间已闭」 | `grep -n "boundary\|keep\|翻正\|_rawseries" ~/.claude/projects/*/memory/finagent-dead-factor-single-math.md`；脚本 `scripts/_single_math_effects.py` |
| 2 | `finagent-dead-regime-symmetry` | ✅ **过（它正是①的工具）**——逐字「把所有每个 dead 因子按 MA200 牛熊(规范 D1)+ 回撤深度(危机/调整/高位)反向切段, 逐段 NW t」 | ✅ **过**（N/A，无执行面） | ✅ **过**——逐字「一致负组…三桶全显著负 = A 股反转/彩票溢价, 对称且强, **但做多不可用(不能做空)**」= 反向已计价且判不可执行 | ✅ **过**（N/A，t 对称性 gross） | **真死**（四问全过） | `grep -n "MA200\|sign-aware\|Bonferroni\|做多不可用" ~/.claude/projects/*/memory/finagent-dead-regime-symmetry.md`；脚本 `scripts/_spike_dead_symmetry.py` |
| 3 | `finagent-event-driven-dead-20260829` | ⚠ **部分**（三路并列，但逐路未控市值/regime——逐字「均用 stock_daily_qfq 算次日开买收盘, 扣 0.3% 双边摩擦后全负」，无中性化） | ⚠ **命中形态**——逐字「隔夜溢价…只属于**一字板/强封板**, 次日仍涨停开盘, **散户买不进**」；⚠ 但其自声明域正是「**次日可交易** alpha」⇒ 内部自洽 | ⛔ **未过**——只测「次日延续」多头侧；⭐ 其 path-3 姊妹件 `finagent-seal-time-backtest` 逐字**订正**：「上一轮真正错杀的三样…①最强次日收益预测因子(t=-15.93 理解层) ②…隔夜跳空定价… ③**亢奋反转的反向回避信号(可执行)**… 我把「正向选股不可行」误扩成「整条线证伪」」 | ✅ **过**——逐字「扣 0.3% 双边摩擦」 | **候选**（③ 未过 + path-3 已被姊妹件逐字订正为「错杀」；② 需先界定「整条线」是否=「次日可交易」） | `grep -n "错杀\|反向回避\|整条线" ~/.claude/projects/*/memory/finagent-seal-time-backtest.md`；`grep -n "买不进\|次日\|0.3%" ~/.claude/projects/*/memory/finagent-event-driven-dead-20260829.md` |
| 4 | `finagent-analyst-upside-coverage` | ✅ **过**（复权口径错配 bug 修复 + vs 全市场子集漂移 + 行业/规模/ST 全拆——逐字「缺陷2(行业集中): **真凶**」） | ✅ **过**——逐字「零售可执行性重验…缺陷1(一手100股): **不咬**…」 | ⚠ **未做**（只测多头侧；未测反向/回避层） | ⚠ **命中**——逐字「缺陷3(换手): **低18-22%/周期, 成本模型按满换手收费反而保守**」⇒换手仅 18-22% 却按满换手计费=成本被高估；且其 retail 重验自算「**top50净零售+0.65%(t5.15)**」显著正，却被并入「**四信号全死**」 | **边缘**（①② 全过；④ 换手口径自记但未传导到判决；落点应分「不可【集中】交易」vs「不可交易」） | `grep -n "满换手\|18-22%\|top50净零售\|四信号全死\|不可交易" ~/.claude/projects/*/memory/finagent-analyst-upside-coverage.md` |
| 5 | `finagent-amihud-turnover-retest` | ✅ **过**（FWL 正交 size/industry + 崩盘情景实测 + 分年 11 年——逐字「amihud 多仓 log 市值中位 12.3」） | ✅ **过·实测否定**——逐字「**容量墙假设错**(50万账户可交易)」；表：`capacity_med_amount` 四档 1,867.8~1,878.9 万 ≥1,000万 ⇒「**全部过闸**」 | ✅ **过**（idio_vol 的 alpha 明确在不可做空短腿——逐字「alpha 全在**高波小盘崩塌短腿**(不可做空/不可交易)」） | ✅ **过·深度**（降换手/horizon 扫描；h=60 净 +5.47% PASS；并自订 h=40 PASS 是「DSR 门槛 190→44=放松」= 口径变化） | **真死/非过度证伪**——⭐ 此件**本身即自纠件**，逐字「修正为「**窄而真 + 有条件可交易**」…**不是死**」 | `grep -n "不是死\|容量墙\|DSR\|口径变化" ~/.claude/projects/*/memory/finagent-amihud-turnover-retest.md` |
| 6 | `finagent-dt-inst-net-factor` | ✅ **过**——逐字「成员资格 vs 排序，vs **全市场等权**」+「**sub-period**…train+2.06% vs test-0.87%」+分年（关键混杂=benchmark 子集已处理） | ✅ **过**（逐字「动态成本实测 ~0.4%(top decile)」） | ✅ **过**——逐字「**direction=low（做多机构净卖）全 FAIL**」 | ✅ **过**（净扣费；「诚实超额(vs 全市场,净扣费)」） | **真死**（四问全过；且自曝旧 t=8.45 是「**负基准**龙虎榜子集」伪影） | `grep -n "sub-period\|test\|direction=low\|负基准\|转负" ~/.claude/projects/*/memory/finagent-dt-inst-net-factor.md` |
| 7 | `finagent-daban-buy-end` | ⚠ **N/A**（执行性判决，非单变量 alpha 证伪） | ⚠ **命中但作用域自洽·未犯病**——逐字「盘中真实打板被**三堵墙**证死(诚实结论)」；⭐ 但**未**把「买不进」读成「没 alpha」：保留正 gap「封单厚度主项(薄+0.8/中+2.2/厚+4.1)」并落地为 **record-only 观察器** | ✅ **过**（与回避闸配对——逐字「**打板(当日买)→ 次日不追(次日不买)**」） | ⚠ **自记**（逐字「成交假设墙: paper broker 假设「涨停价挂单=成交」会严重高估」） | **真死（executability-scoped）**——落点=「非盘中真实打板，改盘后 record-only」，⛔ 非「打板无 alpha」 | `grep -n "三堵墙\|买不进\|record-only\|封单厚度\|证死" ~/.claude/projects/*/memory/finagent-daban-buy-end.md` |
| 8 | `finagent-5-strategies-data-triage` | ⚠ **N/A**（数据墙，非 alpha） | ⚠ **命中（数据墙版）**——原句「schema墙卡死(**数据不存在**)」= 把【本地表空】升格为【源不存在】；⭐ 本件 **2026-10-14 自订正**：逐字「①②③ 的「数据不存在」措辞过强…同域记忆 `finagent-cb-low-price-bond-floor`(早一天 09-03) 已实测「新浪 `bond_zh_hs_cov_daily`…30只/23238 obs」⇒【低价半】的**源在**」 | ⚠ **N/A** | ⚠ **N/A** | **边缘**（判决按自订正**不动**；原「数据不存在」是【数据墙读作源不存在】的过度断言，已于 10-14 订正。⚠ 本质=数据分诊，非因子期望判决） | `grep -n "数据不存在\|schema墙\|bond_zh_hs_cov_daily\|判决不变" ~/.claude/projects/*/memory/finagent-5-strategies-data-triage.md` |
| 9 | `finagent-breadth-panic-fix` | ⚠ **部分**——逐字「up_ratio<0.15…190 事件…后 20 日 +0.82%/…(基线 0.31/0.41/0.19%)」；多阈值扫描；但未控市值/regime | ✅ **过**（N/A） | ✅ **过**（它**保留**正信号并接线；仅证伪「3日宽度崩塌<-0.25」(610事件≈基线) 并给机制「阴跌可更深, 趋势不反转」） | ⚠ **N/A**（指数前瞻收益，非交易口径） | **真死**（对「3日崩塌」子判决；⚠ 但本件主体=**fix 件**，在候选集中偏假阳性） | `grep -n "up_ratio<0.15\|3日宽度崩塌\|证伪\|BREADTH_PANIC_RATIO" ~/.claude/projects/*/memory/finagent-breadth-panic-fix.md`；脚本 `scripts/_breadth_panic_backtest.py` |

**⇒ 批 2 结果：9 个里 4 个真死（#2/#5/#6/#7）· 2 个候选（#3 event-driven）· 3 个边缘（#1/#4/#8）· 1 个真死子判决但主体是 fix 件（#9）** —— ⛔ 不是「全死」，也 ⛔ 不是「复审无产出」。

---

## 承重发现（带出处，⛔ 不写成「我刚发现」）

### ★ `finagent-event-driven-dead-20260829` —— ③ 未过，且其 path-3 已被**姊妹件逐字订正为「错杀」**
- 本件（2026-08-29）逐字宣布：「事件驱动「次日延续」三条路…**全无次日可交易 alpha**…剩余唯一杠杆=LLM 研究员化」。
- ⭐ 其 path-3（封板时间）的姊妹件 `finagent-seal-time-backtest`（2026-09-13，**「用户方法论批评后修正」**）逐字：
  > 「上一轮真正错杀的三样有价值的东西: ①最强次日收益预测因子(t=-15.93 **理解层**) ②"信息在隔夜跳空定价"的**微观结构事实** ③亢奋反转的**反向回避信号(可执行)**。我把"正向选股不可行"误扩成"整条线证伪"。」
  > 「元教训: FinAgent 认知框架只认"正向/可交易/选股/全市场"为活, 反向/回避/理解层/窄而真全被归"死" → 系统性过度证伪。」
- ⇒ 这是**③（反向/回避/理解层单独计价）未过的实例证据**，且**同一判决的作者已在姊妹件里认账**。⛔ 但这**不**自动推翻整件 —— path-1/2（涨停日线派生 / 龙虎榜席位）**未见**同形订正（⚠ 未核：未逐条追这两路的后续件）。
- ⚠ **判据强度=证据强度**：我**未重跑**任何回测；上判仅据**两份记忆的逐字互文**（准则 02：转述的已标）。

### ★ `finagent-analyst-upside-coverage` —— ④ 的换手口径自记但未传导
- 逐字：「缺陷3(换手): 低18-22%/周期, 成本模型**按满换手收费**反而保守(不额外侵蚀)」。
- ⚠ **换手仅 18-22%** 却按满换手计费 ⇒ 成本被高估（④ 的确切形状）；而同一件 retail 重验自算「top50净零售 **+0.65%(t5.15)**」= 显著正。
- ⇒ 判决「**四信号全死, 活信号清单归零**」把「**分散-零售-净正**」与「**集中-净负**」并成一句；正确落点应分列「不可【集中】交易」（成立）vs「不可交易」（**存疑**）。
- ⚠ **未核**：我未复算那个 0.65%（不同日快照 / 不同 universe 可能不复现）⇒ 只标「④ 在本件中被自记却未进入判决」。

---

## 剩余计数（覆盖靠数不靠回忆）

候选池 = `python -X utf8 logs/tmp/_mc4/_neg_domain_enum.py` ⇒ **512 件记忆 / 标题命中否定标记 171 件**（⚠ 这是**候选集不是计数**，判据粗于事实）。

**假阳性剔除（按标题/描述级 triage，⛔ 未逐份读全文）**：

| 类 | 数 | 说明 |
|---|---|---|
| `env-*` | 6 | 纯环境记忆（网络/源/工具踩坑），非判决 |
| `work-style-*` | 55 | 方法论/教训记忆，非判决 |
| 其它前缀 | 2 | `negative-claim-gate`(闸) · `oss-agent-lessons-repo`(仓库) |
| `finagent-*` 非判决 | 62 | bug 修复 / 基建 / 索引 / 流程 / MC-4 / 数据源 / 爬取 / 项目说明（含 `st-gate-dead`=**代码**闸死、`postmarket-daemon-restart-fix` 等） |
| **假阳性合计** | **125** | |

⇒ **真判决（因子/策略期望被判死或等同）= 171 − 125 = 46 件**。
其中：**§38 已审 9** · **本批（批 2）9** ⇒ **剩余未审 = 46 − 18 = 28 件**。

⚠ **诚实边界（准则 08/29）**：
- 125 / 46 这个划界基于**标题+单行 description**，⛔ 不是逐份读全文；边界件（如 `cb-low-price-bond-floor` / `convertible-bond-assessment` / `grid-backtester` / `th-api-usability` / `real-trading-gap`）改判会移动这个数（±5 量级）。
- 171 本身是**标题命中**，desc/正文命中会更多 ⇒ 本计数是**下界**。
- 28 件未审里，`finagent-moneyflow-factor-dead` / `finagent-holder-change-dead` / `finagent-fundamental-factor` / `finagent-seal-time-backtest` / `finagent-theme-engine-leader-dead` 等**已自带订正或互文**，宜优先。

**复跑判据（域枚举，⛔ 一行）**：
```
"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" -X utf8 logs/tmp/_mc4/_neg_domain_enum.py
```
