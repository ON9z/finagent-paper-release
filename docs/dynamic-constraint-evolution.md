# 因子自我动态约束「超级进化」—— 设计规格 v2

日期 2026-09-11 · 状态：v2 定稿（吸收 15 缺陷 + 7 创新 + 自审遗漏）· 前置：`docs/factor-lifecycle-audit.md`

> v1 → v2 的根本变化：约束层不是因子层的「对称复制」，而是需要**约束特有治理**——继承因子层的纪律（OOS / NWt / PBO / regime 铁律），但叠加四样因子层没有的东西：①增量显著性（不是绝对显著性）②组合空间的多重检验控制 ③因果桶边界 ④三重数据切分。

---

## 0. 一句话核心

**「动态约束」不是让因子自动换参数——那是再造一个 regime 曲线拟合器。它是让「约束本身」成为一等公民，接受与因子同等的纪律、外加约束特有的治理。**

---

## 1. 已拍板决策

| 决策 | 选择 |
|---|---|
| 自动化激进程度 | observe-first + 人审（预注册标准，非看 OOS 好看就批） |
| 范围 | 全 28 因子库 + 未来研究员因子的统一底座（先 dt_inst_net 跑通再推广） |

---

## 2. 核心定理与 v2 推论

> 部署收益 = A × C(E)。让 C 随 E 变 = 把因子重定义为 A' = A×C(E) = 因子条件化。没有免费午餐。

**v2 推论（修正 v1 的统计错误）**：约束的使命是「改进因子」，不是「自己成为一个强策略」。所以——

- **绝对 NWt ≥ 2 是「因子门槛」**（因子 F 本身是不是真策略），由 `factor_backtester` 的既有闸门管，**不在约束审判里重复**。
- **约束门槛是「增量显著性」**：Δ = utility(F×C) − utility(F) 在 Validation 集上显著为正，且不恶化辅助指标。

v1 把这两者混为一谈（Gate 1 写「F×C NWt ≥ 2」），会同时犯两个错：误杀「把弱因子变好、但本身仍不够强的约束」（ma_filter 之于弱因子），放过「强因子上叠 no-op 约束」（F×C 仍 NWt≥2）。**此为核心矛盾，v2 已拆开。**

---

## 3. 现状四断裂（本设计要焊死的洞）

1. 描述层(`regime_invariance`)与干预层(`param_tuner`)从未接通。
2. regime 维度只有 MA200 牛熊，看不见二八分化。
3. 干预翻正从不要求是杠杆（vol_target 与 ma_filter 地位平等）。
4. deadzone 是全球式非条件式。

---

## 4. 五层架构 + 贯穿性治理

| 层 | 内容 | 风险 |
|---|---|---|
| L0 环境测量 | 4 干预轴（因果桶边界） | 低执行风险 |
| L1 描述层 | alpha 环境分解（描述轴可扩展） | 低执行风险、非零研究风险 |
| L2 约束本体 | `Constraint` + `ConstraintAction` + 登记簿 | 低 |
| L3 干预层 | 六关审判 + 组合审判 + 分级授权 | 高→靠闸门+治理 |
| L4 经验层 | 经验=贝叶斯先验 + 生存分析 + 复活 | 低（record-only） |

**贯穿性治理层**（不是单独一层，而是嵌进 L3/L4）：试验注册中心、预注册、多重检验校正、机制标签、版本哈希、生产/研究表分离。见 §8。

---

## 5. L0 环境测量（因果桶边界，修正 v1 的前视缺陷）

**`src/agent/environment_encoder.py`**：`environment(dates) -> DataFrame[date, trend, drawdown, volatility, breadth + 各自 raw]`

四干预轴（故意少、尽量正交）：

| 轴 | 桶 | 桶边界规则（因果，无前视） |
|---|---|---|
| trend | bull/bear | MA200 shift(1)，已因果 |
| drawdown | 高位(>-5%)/调整(-15~-5%)/危机(≤-15%) | **绝对阈值**（经济含义，不随未来变） |
| volatility | 低/中/高波 | **扩展窗口三分位**：t 时刻的分位边界只用 ≤t 数据算（`expanding().quantile()`，暖机≥250d） |
| breadth | 普涨/中性/分化 | **扩展窗口三分位**（同上） |

**铁律（修正 v1 缺陷 #3）**：任何分位桶边界**不得用全样本算**——全样本三分位会把 OOS 段的未来信息漏进桶标签。这是数据本体严格 > 统计严格（[[finagent-data-sources]]）。

**非平稳性（v2 新增）**：2016 年的「高波」与 2024 年的「高波」绝对值差数倍。因此 volatility/breadth 用**扩展分位**而非绝对阈值；约束的 regime scope 一律表达为**滚动分位区间**（如「低波 = 滚动后 1/3」），不写死绝对数字。drawdown 的 -5%/-15% 是唯一保留的绝对阈值，因其是经济定义（危机/调整），且已有 shift(1)。

**生产/研究表分离（v2 新增，修正 #13）**：
- `environment_daily`：生产，forward-only，幂等，只追加今日，禁止回填。
- `environment_research`：研究，可回填历史、可修正，带版本号；回测只读研究表，实盘只读生产表。

---

## 6. L1 描述层（区分干预轴 vs 描述轴，修正 #11）

- **干预轴（≤4）**：trend/drawdown/volatility/breadth，必须正交、样本足、实时可观测。用于 L3 gate。
- **描述轴（可扩展）**：流动性、相关性、行业集中度、北向、利率、汇率……只做归因与假设生成，**永不用于 gate**。

`check_regime_stability` 扩到多轴。每个因子输出 4 干预轴 + N 描述轴的 alpha 分解（复用 `MIN_OBS_PER_REGIME=60` 小样本保护）。

**定位（修正 #10）**：L1 是「低执行风险、非零研究风险」，不是「零风险」。L1 可自由探索，但**从描述到干预的每一条路径必须预注册**；L1 只产出「候选假设」，不直接产出 gate。

---

## 7. L2 约束本体（修正 #5 #7 #8，v2 大幅重构）

```python
@dataclass
class Constraint:
    constraint_id: str          # 唯一标识
    source: str                 # math | non_math | strategy | experience
    mechanism: str              # 必填：降低β? 避流动性危机? 控容量? 避政策风险? 削尾部? (无机制不审判)
    action: Callable            # (signal, env, ctx) -> ConstraintAction (见下)
    track: str                  # "fast"(权重乘子,扫参免费) | "slow"(换仓/止损/容量,需回测)
    param: float | None
    default_status: str         # 登记簿默认, 真正生效状态在 (constraint, factor, scope, regime) 键上
```

**ConstraintAction（修正 #7，[0,1] 太窄）**：不是只返回权重，而是一组可选动作字段（多数为空，不削足适履）：

```
target_weight: float | None   # 仓位缩放 (fast 轨)
direction_flip: bool | None   # 信号方向翻转
hold_days: int | None         # 持有期 (slow 轨)
stop_loss: float | None       # 止损 (slow 轨)
turnover_budget: float | None # 换手预算 (slow 轨)
capacity_cap: float | None    # 容量上限 (slow 轨)
exposure_limit: dict | None   # 行业/市值暴露限制 (slow 轨)
```

**fast/slow 双轨（v2 新增）**：fast（权重乘子）是 param_tuner 现有 12 干预能廉价扫参的原因；slow（换仓/止损/容量）每次改动都要回测(~107s)，不能组合爆炸。审判器对两轨用不同搜索策略：fast 可扫，slow 只做单点假设。

**status 是四元键（修正 #5）**：`status: (constraint_id, factor_id, scope, env_bucket, version) → descriptive|shadow|paper|intervenable|deprecated`。**不是约束的全局属性**——ma_filter 对 dt_inst_net 可 intervenable，对 size 可 descriptive。

**反自参照不变式（v2 新增）**：约束的 `action` **只能是因子「已实现」历史的函数**（自身态用 shift(h)，复用 [[finagent-param-tuner-lookahead-bug]] 的修复），**禁止**读因子前向收益。这是 own_ma/own_dd_off look-ahead 家族的死穴，审判器把它当第一类不变式硬断言。

---

## 8. L3 干预层（六关 + 组合 + 治理，v2 重构核心）

### 8.1 三重数据切分（修正 #4）

```
IS1  : 因子发现与冻结（既有 freeze_signal_date）
IS2/Val : 约束参数拟合 + 约束结构选择（用 IS1 内部做 CPCV 嵌套切分）
OOS  : 最终审判, 只用一次
上线后 : paper/shadow 跟踪, 不再回头改 OOS
```

**关键现实（v2 新增）**：因子 OOS 当前只有 ~1 个月前向数据，**不足以支撑约束的 intervenable 审判**。因此现阶段约束最高只能升到 `shadow`（纸面跟踪），intervenable 要等前向数据积累（~1-3 月）才可审判。这不是缺陷，是正确姿态的强制。

### 8.2 六关审判（修正 #1 #2，v1 的四关升级为六关）

`judge(factor, direction, constraint, env) -> {status, evidence, failed_gate}`，在 **IS2/Val** 上判：

1. **增量显著正**：Δ = utility(F×C) − utility(F) 的 bootstrap 分布显著为正（CI 不含 0）。utility = sharpe 为主、maxDD 为 tiebreak。**不查绝对 NWt≥2**（那是因子门槛，§2）。
2. **辅助指标不恶化**：净收益、换手、成本、容量相对无条件 F 不恶化（各自 tol 内）。
3. **keep 不病态（用 CI 非点估计）**：keep 的置信区间落在 [0.30, 1.0] 内，且排除 no-op（keep≈1.0 全时段）。
4. **PBO 不显著**：约束参数非追峰（`backtest_overfit.pbo_single`）。
5. **跨环境不 sign-flip**：条件策略在 4 干预轴上不 sign_flip（`regime_invariance`）。
6. **机制标签非空 + 反自参照成立**：无机制不审判；action 只用因子已实现历史（§7 不变式）。

### 8.3 组合层审判（修正 #6，马甲最大藏身处）

单约束过六关 ≠ 组合有效。叠加后可能长期空仓、换手飙升、容量崩溃，或产生新的 regime 拟合器。组合层：

- **组合整体过六关**（OOS 效用、换手、成本、容量、回撤一并审）。
- **同时生效约束数 ≤ 2**（硬上限，防叠加塌缩）。
- **冲突检测**：两约束在同一环境给出相反动作 → 拒绝。
- **风险预算**：组合按风险贡献分配权重，不是简单相乘。
- 组合过审才允许上线，组合的 status 同样挂四元键。

### 8.4 试验治理（修正 #2，多重检验校正）

28 因子 × 12 干预 × 4 轴 × 多桶 × 多参数 = 数百~数千次审判，每次看 OOS，人肉挑「好看的」= 人肉多重比较。治理：

1. **试验注册中心** `constraint_trials`（不只记成功，也记失败）：记录每次 judge 的尝试次数、参数、结构、桶边界、方向、IS/Val/OOS 起止、版本哈希。
2. **多重检验分阶段落地**（不过度工程化）：
   - **即刻**：预注册 + 试验计数 + 每因子 Bonferroni（按该因子已尝试的约束数 k 校正，复用 deadzone k_exit=2.5 的思路）。
   - **后阶段**：Deflated Sharpe / White Reality Check / BH-FDR（需先有试验分布；重叠窗口 NWt 违独立假设，BH 需谨慎）。
3. **PBO 只治单参数尖峰，治不了「结构/轴/桶/方向联合选择」的过拟合** → 联合选择的校正靠「试验计数 + 预注册」，不靠 PBO。
4. **人审只看「是否满足预注册标准」**，不能因为 OOS 好看就批。

### 8.5 分级授权（v2 新增，取代二元 descriptive/intervenable）

| 级 | 状态 | 门槛 | 限额 | 回滚条件 |
|---|---|---|---|---|
| T0 | descriptive | 无 | 只报告 | — |
| T1 | shadow | 六关过（Val） | 纸面跟踪，不影响仓位 | 连续 N 次盘后判死 |
| T2 | paper | 六关过 + OOS 一次过 | 纸面账本小权重 | 掉出死区 |
| T3 | small capital | paper 稳定 + 人审 | 极小资金 | 人工熔断 |
| T4 | full | 合规报备 + 全部前置过 | 全量 | 合规上限 |

比「永远 descriptive」或「突然全量」都安全。

### 8.6 人审防偏差（修正 #14）

预注册接受标准 · 双人复核 · 反对意见记录 · 半盲审（先看机制+预注册，后看 OOS）· 到期自动降级（sunset clause）· 审批日志不可篡改。

---

## 9. L4 经验层（经验 = 贝叶斯先验，修正 #8，v2 核心重构）

**经验约束无 fn，但它是「元约束」——谁审判经验？** v1 没答，v2 答：**经验不是硬闸门，是贝叶斯先验。**

- 「此因子 2024 危机死过」= 先验（危机桶下 intervenable 的后验概率下调），**不是永久黑名单**。新证据（re-validation）可克服先验——统一了 #8 与创新 #1。
- **复活审判**：新样本 + 机制变化 + 预注册，可申请解除降权。
- **遗忘半衰期**：死亡记忆随时间衰减（市场结构会变，永久黑名单扼杀复活 alpha）。
- **死亡证结构化**：死亡环境桶、样本量、死因、可复活条件。
- **生存分析**：Kaplan-Meier/Cox 估死亡风险，环境桶作协变量；条件降权非永久拉黑。

**deadzone 条件化（修正 #9）**：加滞回 + 最小持续时间 + 环境状态平滑。条件 OOS 在稀疏桶 SE 大，逐日判死/复活会抖动 → 换手成本上升。样本不足桶维持 OBSERVING 不硬判（保留 `min_bets`）。

---

## 10. 数据模型（修正 #12 #13，版本哈希 + 研究表分离）

```sql
-- 生产环境向量(forward-only, 幂等, 禁回填)
CREATE TABLE environment_daily (
  date TEXT PRIMARY KEY,
  trend TEXT, trend_raw REAL,
  drawdown TEXT, drawdown_raw REAL,
  volatility TEXT, volatility_raw REAL,
  breadth TEXT, breadth_raw REAL
);

-- 研究环境表(可回填/可修正/带版本, 回测只读此表)
CREATE TABLE environment_research (
  date TEXT, version TEXT,
  trend TEXT, drawdown TEXT, volatility TEXT, breadth TEXT,
  PRIMARY KEY (date, version)
);

-- 试验注册中心(只增, 记成功也记失败)
CREATE TABLE constraint_trials (
  trial_id INTEGER PRIMARY KEY,
  constraint_id TEXT, factor_id TEXT, direction TEXT, scope TEXT,
  attempted_at TEXT, status TEXT, failed_gate TEXT,
  n_trials_this_factor INTEGER,       -- 该因子已尝试约束数(多重检验校正用)
  is_start TEXT, val_start TEXT, oos_start TEXT,   -- 三重切分起止
  n_obs INTEGER, cost_model TEXT, turnover_delta REAL, capacity_est REAL,
  ci_low REAL, ci_high REAL,          -- 增量效用 CI
  multiple_testing_correction TEXT,   -- 用了什么校正
  factor_ver TEXT, constraint_ver TEXT, env_ver TEXT, data_ver TEXT, code_hash TEXT,
  evidence TEXT                        -- JSON 全量
);
```

`docs/constraint-registry.json`（登记簿，默认状态）+ `docs/constraint-proposals.json`（人审队列）为文件态单一事实源。

---

## 11. 模块清单

| 文件 | 动作 |
|---|---|
| `src/agent/environment_encoder.py` | 新增（L0，因果桶边界） |
| `src/agent/constraint.py` | 新增（L2 Constraint/ConstraintAction/登记簿/四元键） |
| `src/agent/constraint_judge.py` | 新增（L3 六关 + 组合 + 分级授权 + 试验注册） |
| `src/agent/regime_invariance.py` | 扩展（L1 多轴分解 + 描述轴可扩展） |
| `src/agent/factor_pnl_tracker.py` | 扩展（L4 deadzone 条件化 + 滞回） |
| `src/agent/factor_researcher.py` | 扩展（L4 联合提案「因子+约束画像+机制标签」） |
| `src/agent/param_tuner.py` | 扩展（12 干预登记入约束库，全标 T0 descriptive，标 track=fast） |
| `src/agent/factor_backtester.py` | 扩展（静态常量登记入约束库，标 T0 + track=slow） |
| `src/main.py` / `web_server.py` | 扩展（环境编码器挂盘后 + 约束人审 CLI） |

---

## 12. 实施阶段

| 阶段 | 内容 | 验证 | 风险 |
|---|---|---|---|
| **P0** | L0 环境编码器（因果扩展分位桶）+ 生产/研究双表 + 落库 | 4 轴时序，核对 09-10 二八分化=「分化」、2024-02=「危机」；**无前视测试：打乱未来数据桶标签不变** | 低 |
| **P1** | L1 多轴描述（dt_inst_net 先） | 复现 #197 波动率/回撤分面；描述轴(北向/流动性)可加 | 低执行 |
| **P2** | L2 约束本体 + 登记簿（12 干预+静态常量全标 T0） | registry 齐全；四元键 + mechanism 非空 + 反自参照断言 | 低 |
| **P3** | L3 六关 judge + 试验注册 + 人审 CLI + 分级授权 | `judge(ma_filter)`→T1 shadow（Val 增量显著），`judge(vol_target)`→T0（死增量/马甲）；试验计数 Bonferroni 生效 | 中 |
| **P4** | L4 deadzone 条件化 + 经验=先验 + 复活/遗忘 | deadzone 在「当前 regime 不适合」提前降级，死亡证结构化 | 中 |
| **P5** | 推广 28 因子 + researcher 联合提案 + 组合审判 | 全因子环境分解；组合 ≤2 硬上限生效 | 中 |

**P0 是纯测量层，但已带上「因果桶边界 + 无前视测试」两个硬约束**——底座先无暇，上面每一层才有资格谈干预。

---

## 13. 验证计划（含无前视 / 反自参照 / 多重检验 / 可复现）

- **P0 正确性**：已知历史事件点桶标签与人工复盘一致。
- **无前视测试**：随机打乱未来数据 → 桶标签不变（§5 铁律的自动化验证）。
- **反自参照测试**：给约束喂「因子自身前向收益」，审判器必须第一类不变式拒绝。
- **反例锚**：`judge(vol_target)` 必须 T0（死增量/马甲）、`judge(ma_filter)` 必须 ≥T1（增量显著）——用已知结论当单元测试锚。
- **多重检验**：试验计数 + 每因子 Bonferroni 在 registry 可见、可审计。
- **可复现**：每次审判落版本哈希（因子/约束/环境/数据/代码），任何结论可重建。
- **record-only**：所有新表只写自己，不碰 execution_track/portfolio_2/main_paper，不触发 place_order。
- **合规**：一切动态约束只作用观察层与纸面账本；T3/T4 上线前写死最大杠杆、最大换手、单日仓位变化上限、T+1/涨跌停/停牌处理、容量冲击、人工熔断、合规报备（[[finagent-compliance]] 最高优先级）。

---

## 14. 失败模式与风险（尺度翻转 + v2 新增元风险）

1. **最大风险不是过拟合，是样本不够 → 永远 T0/T1 → 动态约束退化成永远观望**。克制：干预轴只 4 个、只二分/三分位、分级授权（T0/T1 也算有效产出，不追求一步 T4）。
2. **工具跑步机元风险（v2 新增，[[finagent-real-trading-gap]]）**：9 层基建过剩但缺稳健信号的教训。治理层（试验注册/多重检验/分级授权）有自身成本，**必须极简落地**——先「预注册 + 试验计数 + Bonferroni」三件套，Deflated Sharpe/层次贝叶斯/因果森林全部后置，绝不让治理吞噬掉「先让 dt_inst_net 上有一个可 shadow 的约束」这个主目标。
3. **deadzone 条件化抖动**：稀疏桶 SE 大 → 逐日判死抖动 → 换手成本。已加滞回 + 最小持续时间 + 样本不足不硬判（§9）。
4. **keep 点估计陷阱（v2 新增）**：keep 用 CI 非点估计，避免「危机恰好 2 个月数据 → keep=0.30 恰好」这类点估计噪声被当成结构。

---

## 15. 已决 / 未决

- 已决：observe-first+人审；全 28 因子统一底座；L0-L4 五层 + 贯穿治理；六关（增量显著性为核心）；三重切分；因果桶边界；四元键 status；分级授权 T0-T4；经验=贝叶斯先验；生产/研究表分离；P6 天敌层深挖定案（§16：不做 7 天敌，只做 secular 水平位移检测）。
- 未决（实施时定，不阻塞）：breadth 具体指标（站上 MA20 比例 vs 涨跌家数比）；登记簿 JSON vs DB 双轨；utility 函数 sharpe/maxDD 的确切加权。

---

## 16. P6 天敌层（09-11 深挖定案：不做 7 天敌，只做 1 个极小增量）

> 用户提出「生物进化隐喻 → 7 天敌 + 气候场景库 + 谱系树」。深挖结论：隐喻的「变异/分裂/谱系」半程在量化里是死的（放大器非发生器，[[finagent-module-factor-grid]]），「捕食/灭绝/复活」半程是活的——而那一半六关已覆盖 5/7，剩余唯一活口的正确写法是「secular 水平位移检测」，不是「断裂点猎杀」。

### 16.1 精确映射：7 天敌 → 六关（点验过 src，非印象）

| 天敌 | 六关/现有机制对应 | 判定 |
|---|---|---|
| 数据窥探猎手（全局 FDR q>0.10） | gate4 PBO + gate1 全局 Bonferroni k=288 + `backtest_overfit.bh_adjust` | 全覆盖 |
| 成本猎手（2x/3x 成本+延迟1天+容量） | gate2 辅助指标不恶化 + 动态成本模型 | 全覆盖 |
| 杠杆中性猎手（波动缩放） | gate3 keep CI + P3.5 杠杆中性层（vol_target→T0） | 全覆盖 |
| 机制空壳猎手（预注册+因果图） | gate6 机制标签非空（因果图后置） | 全覆盖 |
| 自参照猎手（新样本独立复现） | gate6 反自参照 + 三重切分 IS/OOS | 全覆盖 |
| 制度断裂猎手（断裂点前后审判） | gate5 只做横截面跨桶 sign-flip，无纵向 | 半覆盖 → 重构（§16.2） |
| 相关崩溃猎手（危机相关性趋同） | 组合审判 §8.3 风险预算（无相关结构） | 层级错位 → 后置（§16.2） |

### 16.2 缺口深挖（spike 实证）

- **制度断裂猎手**：对 4 活因子跑 Chow 断裂检验（5 预注册事件点，NW t 处理 h=20 重叠自相关）+ 滚动 250d 均值 alpha 轨迹。dt_inst_net 在 5 点全「显著」（t −2.4~−5.0），但根因不是「事件杀死 alpha」，而是「2016-17 高 alpha（+8~10%/20d 期）一次性重定价到 2018 后 +0.5~2%，之后在该低位 regime 震荡（2024 转负、2025-26 回正）」。→ **逐事件点测试是假阳性机器**（会在 2024 误杀一个 2025-26 已回正的因子）。真形态 = **长期窗（2y）水平位移检测**，区分「永久重定价（不可逆）」vs「regime 震荡（可逆）」——补 gate5（横截面）和 deadzone（当前 vs 经济 floor）都没显式回答的「临时弱 vs 永久死」。
- **相关崩溃猎手**：属组合/配置层，非单因子约束层；当前活因子 2-3 个 + 组合 ≤2，2×2 相关矩阵边际价值≈0；RiskManager（板块集中 40% + 回撤 15%）+ 多资产风险平价已部分覆盖。→ 后置，因子池 >10 再重估。
- **自审修正**：初版把 dt_inst_net 定性为「单调衰减」，轨迹数据证伪 → 正确是「一次性重定价 + regime 震荡」叠加（size/smart_analyst/analyst_upside 均为纯 regime 震荡器，无重定价）。此修正不推翻、反而强化「需要一个 regime-稳健的 secular 检测器」这一结论。

### 16.3 不做清单（明确否决，防未来重提）

1. 谱系树 / 分裂分化 —— 变异 = 放大器非发生器（[[finagent-module-factor-grid]]），再造死因子。
2. 合成气候场景库 —— 不可证伪（造没发生过的场景 → 虚假幸存信心，违反「机制可证伪」）。
3. 主动周期扫描 —— observe-first + 月度 re-validation + 复活审判已覆盖（[[finagent-constraint-experience-p4]]）。
4. 相关崩溃矩阵 —— 当前 2-3 因子无意义，因子池 >10 再重估。
5. 天敌强度预算 —— 治理的治理，工具跑步机（[[finagent-real-trading-gap]]）。

### 16.4 唯一增量（record-only，已落地）

`factor_env_map.secular()`（`python -m src.agent.factor_env_map secular`）：逐因子滚动长期窗（500d）均值 alpha 轨迹 + 衰减因子（当前/峰值），分档「稳定 / 部分衰减 / 重定价候选」，落 `docs/factor-secular-trajectory.md`。只读 npz 缓存、只写描述层报告，不 gate、不碰任何账本。峰值 α 落在 2016-17 的因子其衰减可能含早期数据质量/幸存者偏差成分（[[finagent-dragon-tiger-seat-gap-fix]] / [[finagent-survivorship-bse-backfill]]），此表只做「临时弱 vs 永久死」的候选分层，不判死。

---

关联：[[finagent-factor-lifecycle-audit]] [[finagent-dtinstnet-regime-deepening]] [[finagent-regime-dependence-verdict]] [[finagent-index-vs-breadth-blindspot]] [[finagent-param-tuner-lookahead-bug]] [[finagent-deadzone-live-control]] [[finagent-real-trading-gap]]
