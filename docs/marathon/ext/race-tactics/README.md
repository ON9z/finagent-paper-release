# A11 · 比赛 / 战术 / 配速（`docs/marathon/ext/race-tactics/`）

⭐ 交付物 4 件：`README.md`（本文件）· `model_race_tactics.py`（算子 + 博弈 + 最优停时）·
`facts_race_tactics.py`（21 条可证伪断言）· `run_race_tactics.py`（入口 + 三层自检）。

## 0. 这一份在做什么

**域**：D11 = 比赛 / 战术 / 配速。落在 `docs/marathon/A2-DOMAINS-AUDIT-20261016.md`
的 **§2 D11 行**（`§1 F6` 的缺口、`§4.3 B5`）。用户在 2026-10-16 判定域清单**有缺陷、要求无遗漏**
⇒ 本包是**补缺**，不是新发明：D10（心理）与 D11（比赛/战术）两个包在 A2 里**整个缺失**。

**与 `SES_type` 的分工（⛔ 本包最硬的一条边界）**：A2 `:335` 逐字写着

> 「（其余 **10** 个取值 = …… + `RACE`（比赛/模拟赛，**⛔ 不是训练课型**，故不标 ★）。）」

⇒ **本包接手这一层**。比赛/战术/配速在本包里有**自己的词表、自己的算子、自己的动力学**；
⛔ 本包**不把** `RACE` 塞回 `SES_type`。两者是**并列**关系，不是包含关系
（见 `model_race_tactics.py` 顶部 :8-11 与 `run_race_tactics.py` 的 `check_vocab`：每次跑都会把那句原文打出来）。

**与 D10 的区别**：两个包站在**同一个 A3** 之上，但对象不同 —— D10 动的是「**人**」，
D11 动的是「**这场比赛怎么安排**」（配速/赛道/集团/补给/热身/流程/预测）。

**依赖方向（单向，⛔ 不成环）**：
`run_race_tactics → facts_race_tactics → model_race_tactics → sim/model.py(A3，只读)`。
⛔ 不写 `docs/marathon/sim/**`；⛔ 不改 A2/A4/A5 或别人的 `ext/` 目录。
`model_race_tactics.py` 自己 bootstrap A3（`_HERE` / `_SIM` + `sys.path.insert` + `import model as M`），
与 `ext/recovery`、`ext/psychology` 逐字同形 —— **本包可以单独跑，不依赖任何安装步骤**。

**范本纪律**：先**读并实跑**范本 `docs/marathon/ext/recovery/README.md` + 它的 3 个 py
（`python -X utf8 docs/marathon/ext/recovery/run_recovery.py` ⇒ **rc=0**），本包与它**同形**：

| 面 | 范本 `ext/recovery` 有什么 | 本包对应 |
|---|---|---|
| 词表闸 | `VOCAB_REQUIRED_GROUPS` 计数 | ✔ `RACE_VOCAB` 91 条 / 8 组 |
| 算子律 | `check_operator_laws` | ✔ 19 条 `LawResult` |
| 事实表 | 16 条，每条容差 + 一手出处 | ✔ 21 条 |
| 条数**下界** | `FACTS_FLOOR = 16` | ✔ `FACTS_FLOOR = 21` |
| 双向负控 | `FactControl` 三条件 | ✔ 逐条字段（能红 / 无关下能绿 / 扰动是真的） |
| 剂量-响应 | 分段线性 `DoseResponse` | ✔ 7 条（⛔ 不是 sigmoid） |

## 1. 名字普查（准则 24：进任何域之前先**列出它的名字**）

> **为什么先列名字**：grep 只在你**猜对了词**时有效，而它的**空结果**会被读成「不存在」。
> ⇒ 下面这张表是**先列的清单**（`model_race_tactics.py:102` 的 `RACE_VOCAB`），不是搜出来的。

**91 个符号 / 8 个组**（`kind`：CTRL=控制量 · OBS=观测量 · STATE=状态量 · DERIV=派生量）：

| 组 | n | 代表符号 |
|---|---:|---|
| 配速策略 | 17 | `PACE_strategy` `PACE_tilt` `PACE_surge_at` `PACE_kick_at` `SPLIT_cv` `DECEL_pct` `WALL_hit` |
| 赛道 | 14 | `COURSE_grades` `COURSE_gain_m` `COURSE_turns` `GRADE_up_cost` `GRADE_dn_save` `GRADE_vcap` |
| 集团跟跑 | 10 | `DRAFT` `DRAFT_pos` `GROUP_size` `DRAFT_formation` `DRAFT_share` `DRAG_red` `AERO_frac` |
| 补给 | 14 | `FUEL_plan` `CHO_target` `STATION_n` `CHO_absorb_max` `GLY_store` `WALL_km` `GI_symptom` |
| 热身赛 | 7 | `n_tuneup` `TUNE_dist` `TUNE_days` `TUNE_load` `TUNE_CTL` `TUNE_ATL` |
| 比赛日流程 | 12 | `RACEDAY_wake_h` `RACEDAY_meal_h` `WARMUP_min` `CAFF_mgkg` `TOILET_plan` `RACE_READINESS` |
| 成绩预测 | 10 | `PRED_model` `PRED_input_dist` `PRED_k` `PRED_VDOT` `PRED_bias` `RACE_T_pb` |
| 接口 | 7 | `COST_gamma` `SEG_v` `SEG_cost` `RACE_budget` `RACE_time` |

**控制量判据（A2 `:144` 逐字）**：
> 「控制量 = 「教练/运动员能在事前下决定」的量。⛔ 控制量与状态量的区别不是「谁重要」，
> 是**谁在决策者的手里**。」

本表 `kind` 分布：**CTRL 47 · OBS 18 · DERIV 25 · STATE 1**（合计 91）。
⭐ 47/91 是控制量 —— 这个比例是**判据的产物**，不是先有比例再去分类。

**代理量**：`proxy_of` 非空的 **8** 条，每条**必须**给 `err_mode`（它往哪个方向骗你）；
`run_race_tactics.py --vocab` 会断言三件事，每条**各有一腿**、各喂过坏样本（见 §7③）：
①「`proxy_of` 非空而 `err_mode` 为空」的条数 **== 0**（实测 0/8）；
② `proxy_of` 指的**那个名字必须真的在本表里**（悬空数 **== 0**）；③ ⛔ 不许**指向自己**（自指数 **== 0**）。

例：`CHO_actual`（实测摄入速率）是 `CHO_target`（计划）的代理，
`err_mode` 逐字是（⚠ 下面这句是**从盘上源码读出来的**，⛔ 不是我照着记忆写的）：
> ⭐ **单向**：计划/自报系统性**高于**实测（EJSS 2025 逐字：实际 31.7±23.5 vs 计划 38.0±27.3 g/hr，
> 缺口 ~16-17%）⇒ 拿自报当实测会高估补给充足度

⚠⚠ **2026-10-16 实测抓到的一处真缺陷（已修）**：`RACEDAY_HR_rest.proxy_of = "RACE_READINESS"`
**悬空** —— 它指向的符号**不在**本表里（8 条代理里**恰好这 1 条**），
而旧 `--vocab` **只查了 `err_mode` 非空** ⇒ 一条**什么都没指到**的代理关系**全绿**过了。
⇒ 两种修法里选了「**把目标补进表内**」而不是「把 `proxy_of` 改指别的名字」：
⭐ 后者会把一个**真的缺口**（本包**没有**把晨脉/主观感觉/睡眠合成为赛前状态判定的**算子**）抹掉（准则 17）；
⚠ 补进来的 `RACE_READINESS` **只是登记**，它的**算子仍未建** —— 见 §8.3。

⚠ **一条**名字**列不出来**的缺口，见 §8：**弯道**（`COURSE_turns` / `COURSE_turn_r`）
只有 OBS 名字、**没有算子** ⇒ 本包**不假装**它被建模了。

## 2. 算子（⛔ 不是形容词，是方程 / 单调性约束）

「负分割更好」「跟跑省力」这类话**算不出数**。⇒ 本包把每条战术写成对
**段速度剖面 `v = (v_1..v_n)`**（或对每日负荷 `w_t`）的**一个算子**：

| 算子 | 公式 | 作用在 | 与其它算子的判别点 |
|---|---|---|---|
| `Ω_T` 配速倾斜 | `v_i → v_i·(1 + tilt·u_i)`，`u_i` 线性于 `[-1,+1]` | 速度 | `tilt=0` ⇒ **逐位恒等**；`tilt≠0` ⇒ 剖面**严格单调** |
| `Ω_D` 集团跟跑 | `v_i → v_i·(1 + g·w_i)`，`w_i` = 位次权重 | 速度 | `w_i` **内部极大**（⛔ 非单调）⇒ 与 `Ω_T` 可判别 |
| `Ω_G` 赛道坡度 | `m_i → m_i·(1 + up·max(s,0) − dn·max(−s,0))` | **代价** | 倒赛道下与 `Ω_T` 可分离（L8/L9） |
| `Ω_F` 补给 | 只改**撞墙点之后**的段 | 糖原预算 | 前面各段**逐位不动**（L10 的"只动一个位置"） |
| `Ω_U` 热身赛 | `w_k → w_k + L`，经 A3 的 `impulse_response` | 每日负荷 | 与"等量摊开"可判别（L11） |

**三条约束（写在代码里，⛔ 不是写在文档里）**：
1. `e(d)` 单调不减 · `0 ≤ e ≤ e_max` · `e(d ≤ d_min) == 0` · `e(d ≥ d_sat) == e_max`；
2. **恒等条件**：`tilt == 0` ⇒ 剖面与基线**逐位相等**（不是"差不多"）；
3. **代价只走它自己的通道**：补给只改撞墙点之后的段；跟跑只改被尾流覆盖的位次。

**核心定理（可算的，⛔ 不是口号）**：代价写成每公里代谢代价 `m_i·(c0 + b·v^γ)`、预算 `E` 固定、
求 `min T = Σ d_i/v_i` ⇒ 一阶条件 `−d_i/v_i² + λ·b·γ·m_i·d_i·v_i^(γ−1) = 0`
⇒ `v_i ∝ m_i^(−1/(γ+1))`。**`m` 全相等 ⇒ 所有 `v_i` 相等（匀速）**，
且这条**与 `γ`、`c0`、`d_i` 无关**（L1/L3 断言这件事，L2 把"凸性⇒匀速"单独断言 —— 两件事分开）。

**博弈（A4 F8-3「配速是多体对决」）**：⭐ 多体的真落点**不是**配速剖面（匀速已时间最优，
故"名次回报把人推离匀速"在本模型里**结构上恒真** —— 准则 16：⛔ 别断言一个在你想要的方向上恒真的东西）。
真落点在**角色**：跟在别人后面省力，而这两个角色**不能同时给两个人**。
⇒ 一个 2×2 的领跑/跟跑博弈，**收益 = 负的完赛时间**（由**同一套**能量预算模型算出，⛔ 不是拍的效用）。

**最优停时（A4 L10）**：什么时候 kick 是一条**承诺**（一旦 kick，余下各段都按 kick 速度跑）
⇒ 有限时域最优停时，逆向归纳**精确**求解；断言存在**剩余距离阈值**、且固定规则的承诺**严格被支配**。

**19 条算子律**（`--laws`，逐条列名；实跑 19/19 PASS，见 §7）：

```
L1  剂量-响应单调 / 端点 / 有界          L11 Ω_U != Ω_A（尖峰 vs 全局缩放）；ATL 在赛后衰减
L2  Ω_T 恒等 iff tilt == 0（逐位）        L12 领跑/跟跑博弈**没有**对称纯策略均衡（反协调）
L3  段同质 ⇒ 匀速最优（闭式 == 数值）      L13 这个不对称由**两只承重腿**各扛一只（⛔ 联合断言会掩盖"谁在承重"）
L4  早段惩罚**打破**同质 ⇒ 方向 = 前段更慢   L14 事前合作（共享领跑）**严格**优于均衡，增益在 draft_gain==0 时**恰好**归零
L5  代价指数跨**两篇独立论文**交叉核对      L15 kick 规则是**距离阈值**，且阈值随剩余能量单调
L6  隐含气动占比**两条**都落在发表带内      L16 固定"还剩 N 段就 kick"的**承诺**严格被支配
L7  Ω_D 剖面内部极大；Ω_T 的单调            L17 收缩闭式 == 数值探针（两条独立通路）
L8  坡度不对称住在**代价**侧，幂映射会**翻转**它  L18 收缩两端都夹住（n=0 ⇒ 权重**恰好** 0 且 pred == 总体均值）
L9  坡度净惩罚**分解**：(对称腿) < 1 < (不对称腿)  L19 半马反推 Riegel 与 Daniels VDOT 曲线在**同一**参照点差 <= 0.5 min
L10 Ω_U 前缀恒等（**只有一天**变）
```

## 3. 最小有效剂量（分段线性，⛔ 不是 sigmoid）

形状与范本一致：`e(d) = clip((d − d_min)/(d_sat − d_min), 0, 1) · e_max`，
带 `polarity ∈ {+1, −1}`。**每条**的两端都必须申报**它是文献值还是预测**：

| key | 通道 | 剂量单位 | `d_min` | `d_sat` | `e_max` | 极性 | 阈值出处 | 饱和出处 |
|---|---|---|---|---|---|---|---|---|
| `draft_gain` | COST | 尾流覆盖度 0..1 | 0 | 1 | **0.044** | +1 | PRED | **LIT** |
| `gut_absorb` | ABSORB | g/h | 0 | **90** | 90 | +1 | PRED | **LIT** |
| `fuel_sparing` | ENERGY | g/min | 0 | 3.0 | 1.0 | +1 | PRED | PRED |
| `pace_var_penalty` | TIME | 段间 CV | 0.02 | 0.12 | 0.15 | **−1** | PRED | PRED |
| `tuneup_gain` | PERF | 场次 | 0.5 | 1.5 | 0.015 | +1 | PRED | PRED |
| `caffeine_gain` | PERF | mg/kg | 1.0 | 3.0 | 0.03 | +1 | PRED | PRED |
| `warmup_cost` | ENERGY | min | 5.0 | 30.0 | 0.02 | **−1** | PRED | PRED |

**两条 LIT 锚（一手逐字）**：

- `draft_gain.e_max = 0.044` ← *Sports Biomech* 2024 doi:10.1080/14763141.2021.2006295：
  > "Running second in a group of 5 runners would be the most effective drafting strategy,
  > with a reduction of aerodynamic drag reaching 63.3%, corresponding to an improvement of
  > **4.4%** of the running economy."

  ⚠ 同域的 *J Biomech* 2021 doi:10.1016/j.jbiomech.2021.110457 说
  > "Improvements in running economy are up to **3.5%** for the best formation"

  ⇒ **两篇的经济性增益不同（4.4% vs 3.5%）**。本表取前者为锚、后者进 facts 做**交叉核对**
  （R5/R6/R7/R20），⛔ **不把两者混成一个数**（混了以后"两篇一致"就变成自己造的）。

- `gut_absorb.d_sat = 90 g/h` ← *J Nutr* 2026 doi:10.1016/j.tjnut.2026.101442：
  > "the 2016 sport nutrition guidelines from the American College of Sports Medicine
  > recommend CHO intakes **<=90 g/h** (from multiple-transportable CHOs, e.g.,
  > glucose/fructose mixtures)"
  > ⚠ 同文又说 "the upper limit of CHO intake could **increase from 90 to 120 g/h**
  > (at least for trained participants)"

  ⇒ 上限本身在**移动**。本表用 90 作**旧口径锚**、把 120 写进 facts 做敏感性（R10）。

⭐ **`e_max` 的两条是文献值，其余 5 条是 PRED** —— 这个区分不是靠散文，是靠**字段**
（`sat_prov` ∈ {LIT, PRED}），而 `run_race_tactics.py` 会把 PRED 与 LIT 的条数**打出来**（见 §5）。

## 4. 事实表（21 条，每条：容差 + 一手出处 + **具名坏输入**）

| id | 断言（短名） | 级别 | 容差 | 一手出处 | 坏输入 | 其中强红 FAIL |
|---|---|---|---|---:|---:|---:|
| R1 | 段同质 ⇒ 匀速最优（闭式 == 数值） | REPRO | `1e-12` 平坦 / 严格 `>0` 坡道 | PLOS ONE 2026 | 3 | 1 |
| R2 | 早段代价把最优推**向负分割** | REPRO | 三个符号点 + 单调 | Front Physiol 2025 | 2 | 2 |
| R3 | 模型自己的变异惩罚**压过**倾斜增益 | **PRED** | `gross>0` 且 `pen>gross`（双向） | PLOS ONE 2026（只给方向） | 3 | 2 |
| R4 | 坡度不对称住**代价**侧、**翻转**在速度侧 | CONFORM | 四个严格不等式 + `[0.5%,2%]` 双向 | Front Bioeng 2025 | 4 | 4 |
| R5 | 跟跑位次剖面有**内部极大**、且侧向有害 | REPRO | `0 < idx < n−1`；负位次 == `n−2` | Sports Biomech 2024 + J Biomech 2021 | 3 | 3 |
| R6 | 两篇 CFD 隐含的**气动占比不同** | REPRO | 落带 + `imp_a<imp_b` + `e_max` 取 B 不取均值 | 同上两篇 | 6 | 6 |
| R7 | 两篇的省时**只有在反解之后**才可比 | REPRO | `<=0.10` 且 `T_a < T_b`（双向） | 同上两篇 | 4 | 3 |
| R8 | 领跑/跟跑博弈**没有对称纯策略均衡** | REPRO | 集合相等（两向） | A4 F8-3 + Sports Biomech 2024 | 3 | 2 |
| R9 | **事前合作严格优于**博弈自己的均衡 | REPRO | `>0`，且 `draft_gain=0` 时**恰好** 0（两向） | A4 F8-3 | 1 | 1 |
| R10 | 碳水吸收天花板是**移动靶**（两个数分开存） | CONFORM | 两个上限分开存 + 1:1 斜率 | J Nutr 2026 | 3 | 3 |
| R11 | 计划 vs 实测的 CHO 短缺**跨两个项目吻合** | REPRO | 两侧 `>0` 且落在 `[11.5%, 21.5%]`，`|gap|<=0.01` | Eur J Sport Sci 2025 | 3 | 2 |
| R12 | 糖原节省饱和点**钉在** A3 的氧化速率上 | CONFORM | **恰好相等**（两侧都必须成立） | A3 `cho_ox_rate_g_per_min` | 2 | 2 |
| R13 | 热身赛是**一天**的尖峰 ≠ 等量摊开 | REPRO | 恰好 1 天 + 尾部单调 + 同总量 `<=1e-6` + CTL 带 + 峰值 ATL `>=1.02` | A3 `impulse_response` | 2 | 1 |
| R14 | 热身赛剂量-响应是**预测**（⛔ 无文献值） | **PRED** | 两端 + 单调 | A4 L5/L8 | 2 | 2 |
| R15 | 比赛日杠杆走**两条通道**、而正餐时钟**未接线** | **PRED** | 通道不同 + 两端夹住 + 探测器的**阳性对照** | A3 通道划分 | 4 | 1 |
| R16 | EB 收缩**两侧**夹在锚之间 | REPRO | `1e-12`（闭式 vs 数值）+ 两条严格夹逼 + `w∈[0.2,0.5]` | A4 L8 + BMC 2016 | 3 | 2 |
| R17 | Riegel 与 Daniels **只在参照点附近**一致 | **LIMIT** | `<=0.05 min`；两端符号相反；**换参照即失效** | A3 两个模型 | 4 | 4 |
| R18 | 10 分钟偏置是一个**总体项**（当标定锚） | CALIB | **恰好**等于锚 + 两个比值 `>1.15` | BMC Sports Sci Med Rehabil 2016 | 3 | 3 |
| R19 | kick 承诺是**距离阈值**规则、固定计划**输** | REPRO | 单调不减 + `dom>0` + 满能量处阈值 `== n_seg`（两向） | A4 L10 | 5 | 4 |
| R20 | 代价指数 `γ` 从**两篇**反解出来**吻合** | REPRO | `rel <= tol`，且两边落在 `[1,3]` | 同上两篇 | 4 | 3 |
| R21 | 变异惩罚**看不见**倾斜的**符号** | **LIMIT** | 正侧严格 `>0`；负侧与 0 侧**恰好** 0 | PLOS ONE 2026 | 2 | 2 |

**级别分布**：**REPRO 12 · CONFORM 3 · PRED 3 · CALIB 1 · LIMIT 2**（合计 21）。
定义与 `ext/psychology` 逐字一致（见 `facts_race_tactics.py` 顶部 docstring）：
`REPRO` = 本模型输出与**独立**发表的定量关系吻合（无拟合参数）· `CONFORM` = 遵守一条发表参数/阈值/结构
· `CALIB` = 发表值只是**标定锚** · `PRED` = 本模型的可测预测（⛔ 不许伪装成文献值）
· `LIMIT` = 已量化的限制 + `self_retires_when`（一旦有人补上缺失机制，它**会变红**）。

**每条事实的两个方向都被喂过**：坏输入（必须变红）与无关扰动（必须**仍绿**）。
⭐ 逐条实测见 §7 的 CONTROL TABLE（**那个数是从那张表的同一批行里加出来的**，⛔ 不是另写尺子）：
`bad` 合计 **66** 条注入 ⇒ **66** 条变红（无一条 `GREEN (!!)`）；其中 **53** 条是**强红 FAIL**、
**13** 条走构造层 `ERROR`（= 输入违反了 `DoseResponse` 自己的不变量，证明的是**校验器在工作**）。
⚠ 这两类红**强度不同**，必须分开读 ⇒ 故每条事实的 `FAIL` 列**都 >= 1**
（上表最右列最小值为 1）：⛔ **没有任何一条事实只靠 `ERROR` 变红**。
另一方向：`noop` 合计 **22** 条扰动 ⇒ **22** 条保持 PASS，且**每条都动过别的量**（witness 非空）。

## 5. 模型预测 vs 文献值：**在数据结构上分开**，⛔ 不是靠散文标注

三处**机械**区分，缺一条就会被"读起来一样正常"的散文骗过去：

1. **`tier` 字段**（上表）：`PRED` 的 3 条（R3/R14/R15）在输出里**带着 `PRED` 这四个字母**打印，
   ⛔ 不允许在散文里写"这大概算是文献支持的"。`LIMIT` 的 2 条另带 `self_retires_when` 逐字写**改写指令**。
2. **发表值常数集中在 `PUB_*`，⛔ 不许进 `RaceParams`**（`facts_race_tactics.py:80-193` 的注释逐字写着理由）：
   它们是**期望**。若它们进了 `RaceParams`，"喂靶"就会去**扰动期望** ⇒ 得到**假红**
   （输入和期望一起动 = 什么都没测）。喂靶**只许**扰动**模型输入** —— 这正是 `apply_override` 的存在理由。
3. **`DoseResponse` 的两端各自带 `*_prov`**（`thr_prov`/`sat_prov` ∈ {LIT, PRED}）：
   ⛔ 一条剂量-响应**不许**只有一个总的"有文献"标记 —— 因为本包实际情形正是
   **"饱和有文献、阈值没有"**（`draft_gain`、`gut_absorb`）与 **"两端都没有"**（5 条）。

⚠ **本包把 `d_min`/`e_max` 这类"无一手值"的数**留在**预测**口径上（PRED），并在 §8 逐条登记
**哪些检索通道查过、查到什么**。⛔ 不许把"我没查到"写成"没有文献"（准则 08）。

## 6. ⭐ 本包两条实打实的限制（须与「承诺」并读）

1. **R17（LIMIT）：Riegel 与 Daniels 只在参照点附近一致。**
   在 `ref_half_min = 88.0` 处两条曲线差 **+0.0427 min**（<= 0.05 的容差）；
   把参照换到 `70` 或 `120`，或把 `riegel_k` 从 `1.06` 挪到 `1.0`/`1.15`，**立刻分开到分钟级**
   （k=1.0 ⇒ 差 **7.5 min**）。⇒ 本模型**不能**把"两个模型都算过了所以更可靠"当结论：
   ⭐ 它们是**同一条幂律的两把刻度**，一致只发生在**这一个参照点附近**。
   `self_retires_when`：有人给出**外推区**（非参照点）的一手对照数据时，这条 LIMIT 应改成 REPRO 或直接删。

2. **R21（LIMIT）：变异惩罚**看不见倾斜的**符号**。**
   `pace_var_penalty` 走 TIME 通道、只吃一个**标量 CV** ⇒ `+tilt`（前快后慢）与 `−tilt`（前慢后快）
   在 **CV 相同**时得到**完全相同**的惩罚。⇒ 本模型**结构上无法**表达
   "负分割比正分割更安全"这条战术常识 —— ⛔ 不是参数没调好，是**缺少一个通道**。
   `self_retires_when`：给 TIME 通道加一个（哪怕线性的）倾斜-符号项之后，这条断言必须变红。

⭐ 另有一条**幅度发现**（不是缺陷，是量出来的）：**R13** —— 把一场热身赛（`tuneup_load`）
与**等量摊开**到同一周的 CTL 差 **0.004%**、ATL 差 **8.9%**。
⇒ 热身赛的"代价"**几乎全在 ATL**（疲劳），⛔ 不在 CTL（体能）。这条正是"尖峰 ≠ 摊开"能**算出来**的证据，
也是本包对 `Ω_U` 这条算子的**判别性**检验（若哪天两者都变成 0，L11/R13 会变红）。

## 7. 可跑的判据（一条命令 + 期望输出 + **实跑**输出）

### 命令

```bash
python -X utf8 docs/marathon/ext/race-tactics/run_race_tactics.py              # 全量（facts + laws）
python -X utf8 docs/marathon/ext/race-tactics/run_race_tactics.py --selftest   # 双向负控 + 覆盖闸
python -X utf8 docs/marathon/ext/race-tactics/run_race_tactics.py --meta       # 负控的负控
python -X utf8 docs/marathon/ext/race-tactics/run_race_tactics.py --laws       # 只跑算子律
python -X utf8 docs/marathon/ext/race-tactics/run_race_tactics.py --vocab      # 只跑词表闸
```

### 退出码语义（与 A3 的 `sim/run_all.py`、`ext/recovery` 同形）

| rc | 含义 |
|---|---|
| 0 | 每条 fact 都 PASS，且**没有** SKIP/ERROR，且所有算子律成立 |
| 1 | 至少一条 fact FAIL（或其算子律 FAIL），或某条事实**未过双向负控**，或**有旋钮没人读且未声明** |
| 2 | 至少一条是 SKIP/ERROR（⭐「没跑」⛔ **不等于**「通过」），或自检/覆盖契约被违反 |

### 实跑输出（2026-10-16 **15:12–15:22**，逐字节选）

⚠ 这是**改了词表之后重新量的那一遍** —— 15:00–15:4x 那一遍里凡打印 `entries: 90` 的块
（①的 `vocab :` 行、③整块、⓪的 `--vocab` 判据）**都已过期**，本节的数是**现在这次**跑出来的。
⭐ 重量的原因不是"顺手刷新"，是**代码真的变了**（`RACE_VOCAB` 加了一条，见 §1）——
若只改代码不重量，这两块就会变成**读起来完全正常**的假引用。

**⓪ 五条入口逐条实测（同一份最终代码，`rc` 是当场读回来的）**

| 入口 | rc | 判据 |
|---|---:|---|
| `run_race_tactics.py`（默认） | **0** | `21/21 facts PASS (fail=0 skip=0 error=0; floor 21)` + `operator laws rc=0` |
| `--laws` | **0** | `19/19 laws PASS` |
| `--vocab` | **0** | `91 entries / 8 groups (required 8)` + `proxy_of 非空 8 / 缺 err_mode 0 / 悬空 0 / 指向自己 0` |
| `--selftest` | **0** | `RED 66 / 66`、`GREEN (!!) 0`、`coverage rc=0`、`control rc=0` |
| `--meta` | **0** | `21/21` 无关扰动全部保持 PASS，且**每条都动过别的事实** |

⚠⭐ **上面每一条都必须在【写明的解释器】上读**（2026-10-16 实测，见 §7⑧ 第 9 条）：
本仓 `CLAUDE.md` 声明的是 `Python311`，而 PATH 上的 `python` 实测是 **3.14.6** ⇒ 一次"rc=0"若不说解释器，
**它就不是一个可复现的判据**。两条解释器、五个入口、逐条对照（`rc` 都是当场读回来的）：

| 入口 | `python` = **3.14.6**（PATH） | `C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe` = **3.11.9** |
|---|---:|---:|
| 默认（全量） | **rc=0** —— `21/21 facts PASS (fail=0 skip=0 error=0; floor 21)` + `operator laws rc=0` | **rc=0** —— **逐字相同** |
| `--selftest` | **rc=0** —— `RED (as required)` × **66** · `GREEN (!!)` × **0** · `coverage rc=0` · `control rc=0` | **rc=0** —— **逐字相同**（66 / 0） |

⭐⭐ 这张表现在**两条都是 0**，而**修之前**（同一天 15:13 与 15:12 相隔三分钟）
两条的判决是 **3.14 → 0 / 3.11 → 1**（`19/21 PASS`，R1 与 R8 FAIL）
⇒ §7⑧ 第 9 条就是那一次的定点与归因。⚠ **RED 计数修前修后都是 66**
——这就是"放松的是浮点噪声、⛔ 不是断言内容"的**反面证据**（准则 05：放松阈值后**必须仍然可证伪**；
若我把某条断言真放松掉了，`RED` 会**掉下来**）。
⚠ 结论只到这一层：它证的是**这两条**解释器上的**这两条**入口，⛔ 不是"任何解释器都一致"。

**① 默认入口（全量）— `rc=0`**

```
==============================================================================
MARATHON RACE TACTICS (D11) -- fact reproduction [full run]
==============================================================================
params: n_seg=8 D=42.195 budget=50.634 gamma=1.5701 c0=0.2 early_pen=0.25
        grade(a=5.405,b=12.83,vcap=1.05) draft(g=0.044,pos=5,side=0.05)
        cho(tgt=25.9,act=21.7) tuneup(n=1,load=150.0,days_before=21)
        kick(n_seg=10,bins=20,mult=1.06)
vocab : 91 entries / 8 groups (required 8)
facts : 21
------------------------------------------------------------------------------
[PASS ] R1  even_split_is_time_optimal_when_the_segments_are_homogeneous:
          sim=flat spread=0.000e+00 ; hilly gain=+0.506523%
          ... hilly(3.0%): profile=['0.937379', …, '1.063068', …]
              T_unif=42.567304813 T_opt=42.352778085 gain=+0.506523%
          ctl: bad_input_count=3 reddened_count=3 (FAIL 1) | noop_count=1
               noop_green=1 | reddened=True noop_ok=True perturbation_real=True
               witness=R11
  …（R2–R20 同形，逐条打印 sim / published / 容差 / 一手出处 / 三条负控字段）…
------------------------------------------------------------------------------
CONTROL TABLE -- 每条事实的双向负控（⭐ 落成字段，⛔ 不是散文）
  id   bad red FAIL noop green reddened noop_ok pert_real  witness
  R1     3   3    1    1     1     True    True      True  R11
  R2     2   2    2    1     1     True    True      True  R5
  R3     3   3    2    1     1     True    True      True  R5
  R4     4   4    4    1     1     True    True      True  R14
  R5     3   3    3    1     1     True    True      True  R1;R4
  R6     6   6    6    1     1     True    True      True  R19
  R7     4   4    3    1     1     True    True      True  R14
  R8     3   3    2    1     1     True    True      True  R11
  R9     1   1    1    2     2     True    True      True  R4;R5;R8
  R10    3   3    3    1     1     True    True      True  R11;R15
  R11    3   3    2    1     1     True    True      True  R10
  R12    2   2    2    1     1     True    True      True  R5
  R13    2   2    1    1     1     True    True      True  R8;R9
  R14    2   2    2    1     1     True    True      True  R11
  R15    4   4    1    1     1     True    True      True  R16
  R16    3   3    2    1     1     True    True      True  R1;R4
  R17    4   4    4    1     1     True    True      True  R18
  R18    3   3    3    1     1     True    True      True  R7
  R19    5   5    4    1     1     True    True      True  R1;R2;R21;R3;R8;R9
  R20    4   4    3    1     1     True    True      True  R19
  R21    2   2    2    1     1     True    True      True  R8;R9
  ⭐ 三条件全过的事实: 21/21  (⛔ 未全过 = [])
------------------------------------------------------------------------------
21/21 facts PASS   (fail=0 skip=0 error=0; floor 21)
operator laws rc=0
==============================================================================
```

⭐ `witness=` 那一列是**物证**：那条"无关扰动"确实改变了**别的** fact 的 `sim`
（⛔ 不是空喂）—— 排除本条自己（若只有本条的 sim 变了，"无关"这句话就没被证明）。

**② `--laws` — `rc=0`（19/19）**

```
[PASS] L4  early-segment penalty BREAKS evenness; direction = FRONT SLOWER
[PASS] L13 WHICH knob carries the structure: the anti-coordination is carried by
[PASS] L14 ex-ante COOPERATION (shared lead) strictly beats the NE, and the whole gain is
[PASS] L16 a FIXED 'kick when N segments remain' plan is strictly dominated
[PASS] L17 shrinkage closed form == numeric probe (two independent routes)
        closed=0.333333333 ; numeric=0.333333333
[PASS] L18 shrinkage limits both sides (n=0 => weight 0 EXACTLY and pred == pop mean ...)
        w(n=0)=0.000e+00 ; pred(n=0)==pop_mean:True ; w over n={1,2,5,20,1000,100000} =
        ['0.200000','0.333333','0.555556','0.833333','0.996016','0.999960'] ; monotone=True
[PASS] L19 Riegel-from-half and the Daniels VDOT curve agree to within 0.5 min at the SAME
        reference half (so the published '>=10 min' under-prediction CANNOT come from a
        Riegel-vs-Daniels difference)
        ref half = 88.0 min => VDOT = 52.3170 ; Riegel(k=1.06) = 183.4740 min vs
        Daniels(VDOT) = 183.5167 min ; Riegel is FASTER by only +0.0427 min
------------------------------------------------------------------------------
19/19 laws PASS
```

**③ `--vocab` — `rc=0`**

```
entries: 91   groups: 8
kinds : CTRL=47 OBS=18 STATE=1 DERIV=25
  配速策略     n=17  CTRL=10  OBS=4   STATE=0   DERIV=3
  补给       n=14  CTRL=8   OBS=2   STATE=1   DERIV=3
  赛道       n=14  CTRL=4   OBS=6   STATE=0   DERIV=4
  比赛日流程    n=12  CTRL=10  OBS=1   STATE=0   DERIV=1
  成绩预测     n=10  CTRL=3   OBS=2   STATE=0   DERIV=5
  集团跟跑     n=10  CTRL=7   OBS=2   STATE=0   DERIV=1
  接口       n=7   CTRL=0   OBS=0   STATE=0   DERIV=7
  热身赛      n=7   CTRL=5   OBS=1   STATE=0   DERIV=1
required groups: 8 -> ['配速策略','赛道','集团跟跑','补给','热身赛','比赛日流程','成绩预测','接口']
proxy_of 非空的条目: 8 -> 其中缺 err_mode 的: 0 | 悬空的: 0 | 指向自己的: 0
⭐ 控制量判据（A2 :144 逐字）：「教练/运动员能在事前下决定」⇒ CTRL=47 条
⚠ ⚠ D11 的边界（A2 :335 逐字）：`RACE` **不是训练课型** ⇒ 本包接手这一层，
   ⛔ 不把比赛塞回 `SES_type`（见 facts R19/R13 的两条注释）
  vocab rc=0  (0=域名词逐个有组 / 2=缺组或坏 kind 或缺 err_mode 或 proxy_of 悬空)
```

**④ `--selftest` — `rc=0`**（覆盖闸 + 66 条注入 + 双向负控）

```
COVERAGE -- 喂靶面 + 接线面覆盖检查
  facts               : 21  (floor 21)
  facts with bad input: 21/21 -> R1,…,R21
  facts with noop     : 21/21 -> R1,…,R21
  RaceParams knobs    : 43  (其中**容器** 1 个: ['drs_override'] —— 它的覆盖 = 它子键的覆盖)
  knobs fed           : 41/42 (BAD ∪ NOOP；⚠ 只数**旋钮**，⛔ 不含容器)
  knobs VISIBLE at run: 41/42 (喂过它之后**本事实变红** 或 **某条 sim 变了**；⛔ 不是读代码)
  fed but INVISIBLE   : []  (喂了，可运行期什么都没动)
  never fed           : ['raceday_meal_h']
  UNMODELLED_KNOBS    : 1 条 -> ['raceday_meal_h']  (必须与 ['raceday_meal_h'] 逐键相等)
    - raceday_meal_h: model 声明处=1 读取处=0
  SHADOWED keys       : ['riegel_k']  (同时是 M.Params 与 RaceParams 的字段名)
  ⭐ 该表与交集逐键相等（两侧都写：见 facts.apply_override 的说明）
  drs_override targets: all resolve to real DoseResponse fields (7 entries)
  coverage rc=0  (0=满覆盖 / 1=有旋钮没人读且未声明 / 2=有 fact 无喂靶或键名打空或豁免表过期) ; vocab rc=0
...
PER-FACT NEGATIVE CONTROL  (下面每一条注入都必须变红)
  R1: {'course_grade_pct': 0.0} -> status=FAIL  RED (as required)
  R1: {'race_budget': 8.0}      -> status=ERROR RED (as required)
  R1: {'cost_c0': 10.0}         -> status=ERROR RED (as required)
  ...（R2–R21 共 66 条注入，逐条打印 status 与 RED/GREEN）...
  R21: {'cost_early_penalty': -0.25} -> status=FAIL RED (as required)
------------------------------------------------------------------------------
DOUBLE-SIDED CONTROL -- 每条事实的三个条件（能红 / 无关下能绿 / 扰动是真的）
  id   bad red FAIL noop green reddened noop_ok pert_real     ok
  R1     3   3    1    1     1     True    True      True   True
  …（同 ① 的 CONTROL TABLE，末列 ok **全 True**）…
  R21    2   2    2    1     1     True    True      True   True
------------------------------------------------------------------------------
  control rc=0 (expect 0) ; coverage rc=0 (expect 0)
  SELFTEST: OK -- 21 条 fact 全部过**双向**负控（坏输入下变红 · 无关扰动下保持绿 ·
  且那条扰动确实动过别的量）。
```

⭐ **逐条计数**（读上面同一次运行的输出，⛔ 非另写尺子，⛔ 非抽选）：
`RED (as required)` = **66** 条 · `GREEN (!!)` = **0** 条。

**⑤ 三层自检（准则 10 的「负控的负控」）**

| 层 | 做什么 | 命中（实跑） |
|---|---|---|
| 1 `control`（默认跑） | 好参数 ⇒ 全绿 | 21/21 PASS，`fail=0 skip=0 error=0`，rc=0 |
| 2 `--selftest` | 每条喂**具名坏输入** ⇒ **必须变红** | **66/66 RED**，`GREEN (!!)` = 0，rc=0 |
| 3 `--meta` | 每条喂**无关扰动** ⇒ **必须仍绿** | 21/21 GREEN，且**每条扰动都真的动过至少一条别的事实**，rc=0 |

⭐ 只有第 2 层时，一个「永远打印 RED」的坏 harness 也会全绿通过 —— 第 3 层拦的就是它。
⭐ 第 3 层还带**物证**：`perturbation_real` 要求那条「无关」扰动拿**全部**事实跑一遍时
**至少改变一条别的事实**的 `sim`（`witness` 字段）；⚠ 排除本条自己 ——
若只有**本条**的 `sim` 变了，"无关扰动"这句话就没被证明（那是**空喂** ⇒ 「保持绿」是**恒真**的）。

**⑥ 覆盖闸的"负控的负控"（实测：喂已知坏样本，看它会不会红）**

⭐ 一个**只会报绿**的闸等于没有闸。⇒ 逐条喂靶（脚本 `logs/tmp/feed_race_coverage_gate.py`，
**只在内存里**改 `FACTS`/`UNMODELLED_KNOBS`/`CONTAINER_KNOBS`，⛔ **不动盘上任何文件** ——
准则 03：即便打断在任何一点，工作树都还是原状）。实测**四条坏样本全部按设计变红、两条好样本复绿**：

```
FEED-TARGET RESULT
  GOOD      rc=0        # 什么都不改（已知该绿）
  BAD-1     rc=2        # 静默移除一条 fact（FACTS[:-1]）
  BAD-2     rc=1        # 撤掉豁免声明（UNMODELLED_KNOBS = {}）
  BAD-3     rc=2        # 豁免表过期（声明一个**真的被读**的键）
  BAD-4     rc=2        # 容器名打错（CONTAINER_KNOBS = ('drs_overide',)）
  RESTORED  rc=0        # 把内存改回去 ⇒ 复绿（证明 rc≠0 是那一次改动造成的）
  ALL AS DESIGNED
```

四条**逐字**的红消息（各自钉住一条不同的机制；⚠ 它们是**打出来的**，⛔ 不是文档里的描述）：

```
BAD-1  !! fact count 20 < floor 21 （⚠ 条件性静默移除 ⇒ 上面那句 `20/20 PASS` 会照样全绿）
BAD-2  !! 既不可见、也没列进 UNMODELLED_KNOBS: ['raceday_meal_h']
         ⇒ 它们的喂靶是**空动作**（=一个不可证伪的常数）
BAD-3  !! UNMODELLED_KNOBS 已过期：['riegel_k'] 现在**运行期可见**了 ⇒ 该删掉那条声明
         （准则 05：一张只增不减的豁免表 = 一条单向闸）
BAD-4  !! CONTAINER_KNOBS 里的键不是 RaceParams 的字段: ['drs_overide']
         ⇒ 一个打错的容器名会**静默地**把真旋钮排除在覆盖闸之外
```

⚠ 一条**如实记录**：BAD-4 同时触发了**第二条**消息
（`!! 既不可见、也没列进 UNMODELLED_KNOBS: ['drs_override']`）——
因为容器名打错后 `drs_override` 不再被排除，于是它作为一个"没人喂得动的旋钮"被点名。
⇒ rc 仍是 2，判据没被削弱；但**红的原因不止一条**这件事本身要写下来（准则 17：半个修复更误导）。

⭐ 这几条**当初真的发生过**：BAD-1 的形状（"`21/21 PASS` 里的 21 是相对量"）与
BAD-2/BAD-3 的形状（"豁免表自己满足了自己那道闸"）正是 §7⑧ 第 6、7 条抓到的两个真 bug，
⚠ 所以它们⛔ **不是**为了好看补的靶，而是**把修好的那两处各喂了一遍**。

**⑥b 词表闸的"负控的负控"（2026-10-16 新增的那条腿，同样喂过靶）**

⭐ 新加的「`proxy_of` 必须解析到表内真实符号」这一腿**不是白加的**：它建的当天就抓到了 §7⑧ 第 8 条那个真缺陷。
⇒ 按准则 10，**新腿自己也必须喂靶**（脚本 `logs/tmp/feed_race_vocab_gate.py`，同样**只在内存里**改词表）：

```
FEED-TARGET (vocab gate) RESULT
  GOOD            rc=0        # 原样（已知该绿）
  BAD-1 dangling  rc=2        # proxy_of 改指一个不存在的符号（RACE_READINESS_XX）
  BAD-2 self      rc=2        # proxy_of 指向它自己
  BAD-3 no-err    rc=2        # proxy_of 非空但 err_mode 为空（旧腿，确认没被改坏）
  RESTORED        rc=0        # 内存改回去 ⇒ 复绿
  ALL AS DESIGNED
```

```
BAD-1  !! proxy_of 指向表里**不存在**的符号（悬空）：['RACEDAY_HR_rest -> RACE_READINESS_XX']
         ⇒ 这条代理关系读起来完整，实际什么都没指
BAD-2  !! proxy_of 指向它自己：['RACEDAY_HR_rest'] ⇒ 代理关系恒真，什么都没说
```

⚠ BAD-3 是**旧腿的回归对照**（准则 05）：只喂新腿的两条坏样本，无法排除"我把老腿改坏了"。

**⑥c ⭐ 条数下界的第二条腿：本包有【两个登记面】（B10-durability 的坑）**

⚠ ⑥ 的 BAD-1 只动 `FACTS`（**函数表**）。本包的同一批事实**还登记在 `FACT_ID`（名字表）**上，
运行期由 `facts_race_tactics.py` 的 `_safe_run` 消费（`fn = FACT_ID[fid]`）
⇒ 一条**只读 `FACTS`** 的计数腿，在**只把一条摘出 `FACT_ID`** 时**照样全绿**。
⭐ 这是「同一个事实的**两个陈述面**」形状：**修一个面 ≠ 修另一个面**
（[[work-style-requirement-in-doc-is-not-implemented]] 的孪生：⛔ 别把"我加了闸"当成"两个面都被闸住"）。
⇒ 现为**三条腿**（① `len(FACTS)` ≥ floor ② `len(FACT_ID)` ≥ floor ③ 两面的 **id 集合**相等），
每条喂靶（脚本 `logs/tmp/feed_race_floor2.py`，同样**只在内存里**改、⛔ 不动盘上文件）：

```
FEED-TARGET (two registration faces) RESULT
  GOOD               rc=0     facts 21 / FACT_ID 21
  BAD-A facts        rc=2     facts 20 / FACT_ID 21
  BAD-B name-face    rc=2     facts 21 / FACT_ID 20    # ⭐ 旧版在这里是全绿的
  BAD-C same-count   rc=2     facts 21 / FACT_ID 21    # 计数相等、集合不同
  BAD-D both-faces   rc=2     facts 20 / FACT_ID 20    # ⭐ 隔离样本：集合腿哑，只剩两条计数腿
  RESTORED           rc=0
  ALL AS DESIGNED
```

红行**逐字**（BAD-B，即旧版漏掉的那一格）：

```
  !! FACT_ID count 20 < floor 21 ⇒ 名字面被静默摘条（⚠ 与上面那条是**两个不同的登记面**，只查一个面时另一个全绿）
  !! 两个登记面**不一致**：只在 FACTS=['R1'] · 只在 FACT_ID=[] ⇒ 同一个事实的两个名字面对不上（⚠ 计数可以相等而集合不同 ⇒ 只比条数查不出来）
```

⚠ **为什么要 BAD-C 与 BAD-D 两个样本**（准则 10 要喂到**能分辨腿**）：
**BAD-C**（两面都是 21、只把一条**改名**）证明**第③条腿不是第①②条的回声** —— 计数全过而它**单独**变红；
**BAD-D**（两面**同摘**一条）反过来做**隔离**：集合一致 ⇒ 第③条腿**哑**，只有第①②条腿能红
（实测输出里确实**没有**"两个登记面不一致"那行）。⇒ 两条样本**各自**把一条腿钉死，
⛔ 不是"喂一次只要红了就算数"（[[work-style-fed-target-must-isolate-the-assertion]]）。

⚠⚠ 这一轮喂靶**顺带抓到本包第三个真缺陷**：登记面坏掉之后，**接线面判据崩栈**
（`KeyError: 'R1'`，rc=1）—— 红行**在崩之前已经打出来**（⇒ ⛔ 不是静默），但 rc 语义错、
且后半段判据**根本没跑**。修法与形状见 §7⑧ 第 **10** 条。

**⑦ ASCII / 控制字节检查（实跑 `logs/tmp/ascii_check.py`，`rc=0`）**

```
model_race_tactics.py  bytes= 92511 ctrl_bytes=0 non_ascii_identifiers=0 non_ascii_kwargs=0 ast_ok=True
facts_race_tactics.py  bytes=110926 ctrl_bytes=0 non_ascii_identifiers=0 non_ascii_kwargs=0 ast_ok=True
run_race_tactics.py    bytes= 29182 ctrl_bytes=0 non_ascii_identifiers=0 non_ascii_kwargs=0 ast_ok=True
VOCAB syms ASCII: True | dose keys ASCII: True | RaceParams fields ASCII: True
ASCII-CHECK: OK
```

⚠ 这个检查**自己也喂过靶**（否则一个恒绿的检查等于没检查）：三个已知坏样本全部变红 ——
① 非 ASCII 标识符 `配置` ⇒ `non_ascii_identifiers=1`；② 非 ASCII 关键字实参 `f(条件=2)`
⇒ `non_ascii_kwargs=1`；③ 一个 `0x00` 控制字节 ⇒ `ctrl_bytes=1`；
④ 语法坏 ⇒ `ast_ok=False`（⛔ 不许把 parse 不了当成"后面几项都过"）。

**⑧ ⭐ 自检抓到的真 bug**（留在文件注释里，⛔ 不抹掉；详见 §6 与 `facts_race_tactics.py` 的行内注释）

1. **R17 的坏输入曾是静默空动作**：`riegel_k` **同时**是 `M.Params` 与 `RaceParams` 的字段名
   （交集实测 = 恰好 `['riegel_k']`），而旧版 `apply_override` 先查 `M.Params` ⇒ 覆盖写到了
   `base.riegel_k`，而 R17 读的是 `rp.riegel_k`。**症状对常规检查完全隐形**：
   键名是真的 · 覆盖是合法的 · 跑完还是 PASS。⇒ 现在**两侧都写** + 写死一张 `SHADOWED_KEYS`
   表 + 一条**逐键相等**的断言（对整个交集，⛔ 不是对记忆里的一个名字）。
2. **R2 / R14 的 no-op 是空喂**（`perturbation_real=False`）：两条都写 `{warmup_min: 25.0}`，
   而 `warmup_min` 默认 **15.0** 且**没有任何事实的 sim 为它变化** ⇒「保持绿」是**恒真**的。
   ⇒ 换成两条**看得见**的扰动（R2 用 `draft_positions`，witness=R5；R14 用 `cho_actual_g_per_h`，witness=R11）。
3. **R9 有一条"坏输入"其实绿**：`{draft_side_penalty: 0.0}` 下合作收益仍为正 ⇒ 它**不是**坏输入。
   ⭐ 正解**不是删掉**，而是**搬去 `NOOP_INPUTS`** —— 它对 R9 是无关扰动（保持绿），
   却**真的**动了 R8 的均衡集 ⇒ 它还顺便当了 R9 的 `witness`。
4. **R11 的符号约定曾把判据写成反向**：`1 − actual/target` 出 **+0.162162**，而断言要 `< 0`。
   ⭐ 这是**准则 32** 的形状：我的探针与 fact 用**两种算法**算同一个量，而账上记的"实测 −0.162162"
   来自探针的口径。⇒ 现在统一成 `(planned − actual)/planned`，带宽 `[0.115, 0.215]` 取自
   论文那一句**自己的**中心（~16.5%）±5pp，⛔ 不是绕着本包的实测量定的。
5. **R13 曾是我自己的 off-by-one**：等总量那条臂在**含 `day`** 的 7 天窗上叠 `op_tuneup`，
   又在 `day` 多叠一次 ⇒ 8×21.43 = 171.4 vs 150，`sum-diff=2.14e+01`。
   ⭐ 是 `tot_eq <= 1e-6` 这条腿抓住的 —— 这正是"这条腿**不是**恒真"的证明。
   修好后实测：CTL 比 **0.999962**、ATL 比 **1.089146**、`sum-diff = 0.00e+00`
   （⚠ 改动前的散文里还留着**旧的坏臂数字** 0.99532 / 1.06189，已一并订正）。
6. **覆盖闸的静态通道曾是自满足的**（最严重的一条）：旧版扫 `facts_race_tactics.py` 找
   `raceday_meal_h` 的"读取处"，而**豁免表自己那一行**被算成了 reader（`readers=1`）
   ⇒ 豁免声明**自己满足了自己那道闸**，它**永不触发**。⇒ 改成**运行期**判据
   （喂靶 ⇒ 本事实变红 **或** 某条 sim 变了），静态扫描只留作**第二通路**且**只扫 model 文件**
   （准则 07：否定结论必须换通路复核；准则 06：问"这个检查在什么输入下会为假"）。
7. **同名集合被两处各算一次**（准则 32）：`check_coverage` 里**另写了一遍** `drs_override`
   的展开逻辑，而它与 `F._override_keys` 不一致（一处把**容器名**当旋钮、一处只展开成子键）
   ⇒ **GOOD 也报 rc=1**。⇒ 现在**只留一个产出者**（`F._override_keys`），容器另列成**数据**
   `CONTAINER_KNOBS` 并逐键核对它是不是真字段。
8. **一条 `proxy_of` 悬空、而词表闸对它全绿**（2026-10-16，**建新腿的同一次**抓到）：
   实测 8 条代理里**恰好 1 条**指向表外 —— `RACEDAY_HR_rest.proxy_of = "RACE_READINESS"`，
   而 `RACE_READINESS` **不在** `RACE_VOCAB` 里。旧 `check_vocab` **只断言了
   「`proxy_of` 非空 ⇒ `err_mode` 非空」** ⇒ 一条**什么都没指到**的代理关系**照样绿灯通过**。
   ⭐ 这是准则 06 的形状（问"这条判据在什么输入下会为假"）：旧腿的假样本**只有一个方向**
   （删掉 `err_mode`），而**指向一个不存在的名字**在它的域**之外**。
   ⇒ 修法选了「**把目标补进表里**」而不是「把 `proxy_of` 改指别的名字」：
   ⚠ 后者能立刻让闸变绿，却会**把一个真的缺口抹掉**（本包**没有**把晨脉/主观感觉/睡眠
   合成赛前状态判定的**算子**）—— 准则 17 的"半个修复"，而且这次是**抹掉证据**那一半。
   补进来的 `RACE_READINESS` **只是登记**（`kind=DERIV`，⛔ 无算子），缺口移进 §8.3 明写。
9. **两条腿的容差是「浮点最后一位」，而它表现为「这个包坏了」**（2026-10-16，**跨解释器**跑出来的）：
   同一份代码，`python`(**3.14.6**) 默认 **rc=0**，而 `Python311\python.exe`(**3.11.9**) 默认 **rc=1**，
   红的**恰好**是 **R1 与 R8**（CONTROL TABLE 从 `21/21` 塌到 `19/21`）。
   ⭐ 定点而不是归纳：写 `logs/tmp/isolate_r1_r8.py` 把两条事实**每一腿**的实际值打到 17 位，
   实测差**只**落在两腿上——
   R1 的 `agree`（**闭式解 vs 数值优化器**两条独立通路的差）：`0.000e+00`(3.14) vs
   `6.5192580223083496e-09`(3.11)，撞**旧阈值 `1e-9`**；
   R8 的 `t_lf[0] == race_distance_km`（**算出来的**距离/速度 vs **字面量**）：
   `42.195`(3.14) vs `42.195000000000007`(3.11, **差 1 ulp** = 7.105e-15），撞**浮点精确相等**。
   ⇒ **归因 = (b) 判据过敏感**，触发者是**解释器**，⛔ 不是那次 no-op。修法两处各改一行：
   R1 的 `agree <= 1e-9` ⇒ `<= 1e-7`（仍是实测差 **15 倍**余量，而比本条要断言的**最小结构差**
   —— 坡道 `v=1.063068` vs `0.937379` 之差 `1.26e-1`、平面对照 `v_unif=0.991253738` vs `1.0`
   之差 `8.7e-3` —— 小 **5 个数量级**）；R8 的 `==` ⇒ `abs(...) <= 1e-9` 分钟
   （**1.4e5 倍**余量；1e-9 min = 6e-8 秒）。⚠ **断言的内容一字未改**，放松的只是浮点噪声。
   ⚠⚠ **同族的下游症状**：`noop_ok=False` 在 3.11 上**不是** no-op 的问题 ——
   那条事实在**基线**跑里就红，它自然**不可能**在 no-op 下保持绿
   ⇒ CONTROL TABLE 的三条件**不是独立的**（基线失败会**静默**翻转 `noop_ok`）。
   判据：看到 `noop_ok=False` 时**先读基线那一行**，⛔ 别直接怀疑 no-op 输入。
10. **登记面坏掉 ⇒ 接线面判据崩栈，而「没跑」被 RC 记成「有 FAIL」**（2026-10-16，给 ⑥c **喂靶时**抓到的）：
   摘掉 `FACT_ID` 里的一条后，`check_coverage` 在**打印完红行之后**走到
   `F.wiring_audit()` ⇒ `_safe_run` 里 `fn = FACT_ID[fid]` ⇒ **`KeyError: 'R1'`**，进程带栈退出。
   ⚠ 它不是静默（红行确实打出来了），但两处**语义**错：(i) rc=**1** 的语义是"有 FAIL"，
   而真实情况是"这条闸**没跑成**"（`rc=2` 才是"没跑"，⛔「没跑」≠「通过」）；
   (ii) 它把**后半段判据**（旋钮覆盖 / 豁免表 / 容器名）**整段跳过**——而"跳过"在输出里
   长得像"跑完了"（[[work-style-exit-code-needs-a-complete-run]]：rc 必须取自**完整跑完**的那一次）。
   ⇒ 加一条 `faces_broken` 标志 + **明确的提前收口**：三个登记面腿任一触发 ⇒
   打印"登记面已坏 ⇒ **接线面覆盖检查不跑**（它的输入 = `FACT_ID`，此时不可信）；本次按「没跑」= rc=2 收"，
   然后 `return 2`。⚠ 这**不是**把检查放松：坏样本 BAD-B/BAD-D 前后都返 **2**
   （⛔ 没从 2 变成 0），变的只是**红的原因被说清楚**、以及 rc 语义回到"没跑"。
   判据（可复跑）：`logs/tmp/feed_race_floor2.py` 六个样本 ⇒ `GOOD 0 / BAD-A 2 / BAD-B 2 / BAD-C 2 / BAD-D 2 / RESTORED 0`。

## 8. ⛔ 未核 / 未取得 / 退役（⛔ 不许把「判不了」写成结论）

### 8.1 检索通道状态（⚠ 一手 vs 二手，分开记）

两条通路（与 `ext/psychology` 同一条纪律）：**通路 A** = EuropePMC REST `/search`
（`resultType=core`，返回**摘要原文**）；**通路 B** = EuropePMC `/<PMCID>/fullTextXML`（正文，含表格）。
⚠ 两条通路**共用同一条检索 API**时它们**不是**独立通路 ⇒ 凡只走过 A 的条目**逐个标 `[A-only]`**。
本包已标注 `[A-only]`：**Front Physiol 2025** · **J Biomech 2021** · **Sports Biomech 2024** ·
**Medicina 2026** · **Sports Med Int Open 2024**（共 5 条）。

#### 8.1b ⭐ 本轮**新增的第三条通路**：内置 `WebSearch`（⚠ 只用来**命中题录**，数字一律回 A 逐字核）

⚠ **通道状态实测（2026-10-16 ~15:2x–15:4x）**：`wigolo` 的**网络层**在彼时不通
（`fetch mode:"cache"` 对本包**新** URL 一律 `cache_miss`；`pubmed.ncbi.nlm.nih.gov` 直取回 **403**），
而**内置 `WebSearch` 可用** ⇒ 走法固定为两步：
**① `WebSearch` 命中题录 → ② 把 DOI/PMID 喂回通路 A（EuropePMC REST `resultType=core`）取回摘要原文**。
⛔ 本包**不**把 WebSearch 返回的那段**合成摘要**当出处 —— 它是**二手**，且实测**会自造具体数字**。
⚠⭐ **实测抓到的「合成摘要自造数字」**（下面是 WebSearch 摘要里出现、而**原文摘要里查无此数**的项）
—— 逐条登记在建，⛔ 一条都不进 §4 的事实表：

| WebSearch 合成摘要里的说法 | 原文（通路 A 逐字）里有没有 | 处置 |
|---|---|---|
| Boston 研究「even-pacers 撞墙率仅 **0.2%**」 | ⛔ 无。原文只给 `variable-pacing` 的 **85.4%** | ⛔ 不引用 |
| 「early pace >5% faster ⇒ 撞墙 **26.6%**」 | ⛔ 无 | ⛔ 不引用 |
| 「even vs strong positive 快 **59.5 min**，Cohen's **d=1.65**」 | ⛔ 无。原文给的是 **217 vs 276 min**（人群均值差） | ⛔ 不引用（**用**原文那一对） |
| 负分段「最优 = 后半程快 **1–3%**」 | ⛔ 无。P3 是**叙述性 mini review**，摘要**不给**这个数 | ⛔ 不引用 |
| Blanchfield 2014「TTE 提升 **17.9%（114 s）**」 | ⚠ 原文是 **637±210 → 750±295 s** ⇒ 差 **113 s = +17.7%** | ⛔ 不引用那对，**用**原文 |
| Valencia 马拉松 **146,000+** 跑者 / 快 **27–34 min** | ⛔ 该文**未被本包取回**（未走通路 A） | ⛔ 不引用（**未核**） |

#### 8.1c ⭐ 配速策略（**前后半程分割 / 负分段**）的一手出处

⚠ 本包只**登记**这三条，⛔ 不把它们当模型输出；每条都**回通路 A 逐字读过**：

| 标签 | 题录（逐字） | 与本包的关系 |
|---|---|---|
| **P1** | **Sha J, Yi Q, Jiang X, Wang Z, Cao H, Jiang S.** "Pacing strategies in marathons: A systematic review." *Heliyon* **2024**;10(17):e36760. PMID **39281580** / PMC**11400961** / doi:10.1016/j.heliyon.2024.e36760 | **配速分类的分布**。原文逐字：`A total of 39 studies were included`（**29 观测 + 10 实验/RCT**，NOS 中位 **8**，range 5–9；半马 n=7 / 全马 n=21 / 超马 n=11）；`5 studies (~13%) reported even pacing, 3 (~8%) parabolic, 7 (~18%) negative, 30 (~77%) positive`。⇒ ⭐ 本包**不**声称「负分段更优」这句普遍结论来自它：它给的是**分布**，且把 `Gender, age, performance, pack, and physiological and psychological factors` 列为**影响因素** |
| **P2** | **Dong Q, Li Z.** "Pacing strategy patterns and performance outcomes in marathon running: A large-scale analysis of split time data." *PLoS One* **2026**;21(7):e0352808. PMID **42467613** / PMC**13379030** / doi:10.1371/journal.pone.0352808 | ⭐ **R1 的那一对数字就出自这里**（原文逐字）：`78,912 finishers of the Boston Marathon (2015-2017)`；四类 `even-pacing (47.9%), mild positive-splitting (31.9%), strong positive-splitting (12.2%), variable-pacing (8.0%)`；`Even-pacing was consistently associated with the fastest finish times ... with mean finish times markedly lower than those observed for strong positive-splitting (217 vs. 276 minutes)`；`(<3:00 finish time) demonstrated significantly higher rates of even-pacing (82.0%) compared to casual participants (19.6%)`。⚠⚠ 原文用的是 **associated with**（**观测关联**）⇒ ⛔ 本包**不**把它读成因果（§4 的 `sat_src` 就是钉这一步的） |
| **P3** | **Grivas GV, Safari K, Hemmatinafar M.** "Developing negative split pacing in endurance athletes: practical guidelines and training models." *Front Physiol* **2026**;17:1741125. PMID **41602121** / PMC**12832444** / doi:10.3389/fphys.2026.1741125 | **负分段的机制面**（**mini review**，⚠ 非原始数据）。原文逐字：定义 = `finishing the second half of a race faster than the first`；`a trainable skill integrating physiological, cognitive, and behavioral regulation`；机制 `lactate threshold (LT), VO2 kinetics, running economy (RE), central fatigue resistance, and pacing awareness`；手段 `progression runs, split-pace long runs, and interval ladders` + `a 6-week exemplar mesocycle`；心理侧 `attentional focus, restraint, and adaptive decision-making`（= 本包 D10 的邻居域）；⚠ 并**自己声明了边界**：`may be constrained in short/middle-distance events, heat, altitude, or tactical racing` ⇒ ⭐ 这条边界**正好**是本包 R14/R15 把「战术比赛」单独处理的那一层 |

⚠ 出处是怎么取的（**可复跑**）：`WebSearch` 命中 → 回
`https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=EXT_ID:<PMID>&resultType=core&format=json`
或 `query=DOI:%22<DOI>%22` ⇒ 上面三行题录与所有引号内文字**均取自该 JSON 的
`title` / `authorString` / `journalInfo` / `abstractText` 字段**，⛔ 不经二次转述。

### 8.2 未取得一手值的量（逐条登记）

| 量 | 状态 | 说明 |
|---|---|---|
| `tuneup_gain` 的**两端** | ⛔ 未取得 | 本轮外部检索**没有找到**「热身赛剂量-响应」的一手研究 ⇒ `d_min=0.5`/`d_sat=1.5`/`e_max=0.015` **全部是 PRED**，⛔ 不可当文献值引用 |
| `caffeine_gain` 的**效应量** | ⛔ 未取得 | 方向有共识，但本包**未**为咖啡因单独取一手 meta ⇒ 两端 PRED |
| `warmup_cost` 的**幅度** | ⛔ 未取得 | 方向（热身消耗糖原）合理，两端 PRED |
| **坡度代价的幅度** | ⛔ 未取得 | *Front Bioeng Biotechnol* 2025 doi:10.3389/fbioe.2025.1690023 只给**方向**（上坡靠推进、下坡靠离心收缩）；`grade_coef_a/b` 的幅度是 PRED |
| `pace_var_penalty` 的**阈值与饱和** | ⛔ 未取得 | *PLOS ONE* 2026 是**观测关联**（N=78,912），⛔ 不给剂量-响应曲线；把关联读成因果正是本表 `sat_src` 要标出来的那一步 |
| `vdot_from_half` 的**二分括号** | ⚠ 已量到、未诊断 | A3 的二分括号是 `[20, 90]`：半马 ≈ 200 min 时返回值**恰等于**下界 `20.0`（**撞界**）。⇒ 本包**不**在那种参照下用它（R17 的参照是 88 min）。⚠ 这是 A3 的性质，本包只**登记**，⛔ 不改 A3 |

### 8.3 未建模的缺口（**声明式**，⛔ 不假装）

| 缺口 | 形状 | 它在输出里**看得见**的方式 |
|---|---|---|
| **弯道**（`COURSE_turns` / `COURSE_turn_r`） | 只有 **OBS 名字**，⛔ **没有算子** | 词表里 `kind=OBS` 且 `赛道` 组的 `DERIV` 里**没有**任何弯道派生量（`GRADE_*` 只做坡度）；R4 只断言坡度。⇒ 🚧 **本包明确不覆盖弯道力学** |
| `raceday_meal_h`（赛前正餐时刻） | 旋钮**存在但无人读** | `UNMODELLED_KNOBS` 表 + 覆盖闸逐键打印：运行期把它取 {1,3,5} 跑全部 21 条事实，**零条 sim 变化**；静态在 `model_race_tactics.py` 声明处 1、读取处 **0**。⇒ 「早餐时刻影响成绩」在本模型里**未被建模** |
| **LSTM 预测模型** | 只登记、⛔ 未实现 | R18 的 sim 里打印 `N_PREDICT_MODELS_IMPLEMENTED = 2`（Riegel / Daniels），而 *Sports Med Int Open* 2024 报的第三个（LSTM 90.4%）落点是**空的** ⇒ "只有 2/3"这件事**在输出里看得见**（准则 09） |
| **人群性能模型** | ⛔ 未建模 | R1 的 detail 逐字写着：PLOS ONE 的 217 vs 276 min 是**人群差异**，本模型只支持**序**、⛔ 不支持那个幅度 |
| **赛前状态判定**（`RACE_READINESS`） | **名字与代理关系是真的，算子⛔是缺的** | 2026-10-16 修 `proxy_of` 悬空时**被迫**显形：`RACEDAY_HR_rest` 声称它是 `RACE_READINESS` 的代理，而本包**没有**任何算子把晨脉/主观感觉/睡眠**合成**为一个状态判定（`RACE_READINESS` 的 `kind=DERIV` 是**登记**，⛔ 不是实现）。⇒ 「今天状态好不好、要不要改配速」在本模型里**未被建模**；⚠ 补法**只能是**加算子，⛔ 不是从词表里删名字 |

### 8.4 Riegel 的 ≥10 分钟偏置（⚠ 口径）

*BMC Sports Sci Med Rehabil* 2016 (N=2303)：Riegel 对半马以内**标定良好**，而
"dramatically underestimated marathon time, giving times **at least 10 min too fast for half of runners**"。
⭐ 本包把它当 **CALIB 锚**（R18）⛔ 不是当模型输出 —— 且 R19（daniels/riegel 交叉）实测两条曲线
在**同一**参照点只差 **0.0427 min** ⇒ **那个 >=10 min 的偏置不可能来自 Riegel-vs-Daniels 差异**
（这是 L19 断言的事）。⇒ "用哪个模型"不是这 10 分钟的来源；**总体项**才是。

## 9. 文件清单

| 文件 | 行数 / 字节（实测 `wc -l` 与 §7 的 ASCII 块） | 内容 |
|---|---:|---|
| `README.md` | 725 行 / 59352 B | 交付说明（§0–§9） |
| `model_race_tactics.py` | 1567 行 / 92511 B | 词表 91（`RACE_VOCAB`）· 7 条 `DOSE_RESPONSES` · 五算子 · 博弈 · 最优停时 · 19 条算子律 |
| `facts_race_tactics.py` | 1648 行 / 110926 B | 21 条事实（`FACTS`）· `BAD_INPUTS` / `NOOP_INPUTS` · `FACTS_FLOOR` · `SHADOWED_KEYS` / `CONTAINER_KNOBS` · `UNMODELLED_KNOBS` · `wiring_audit` |
| `run_race_tactics.py` | 512 行 / 29182 B | 入口 + 三层自检 + 三条覆盖闸（逐事实喂靶 / 接线 / 词表），**每条闸都打印分母**；⚠ 覆盖闸还有**第二个登记面**（`FACT_ID`）的两条腿 + 登记面坏时的提前收口 |

⚠ **本包与范本的一处刻意差异**：范本 `ext/recovery` 的 `facts_*` 里**没有**中文以外的非 ASCII 标识符，
本包同样（实测 `non_ascii_identifiers=0`）；中文**只**出现在**字符串字面量与注释**里 ——
⭐ 这是**必须**的（与范本同形：证据标准、出处原文、改写指令都得逐字可读），
⛔ 不是宽松处理。判据 = §7 的 ASCII 块（三文件 + 词表符号 + 剂量键 + `RaceParams` 字段名）。

⚠ `docs/marathon/ext/recovery/`（A8）、`docs/marathon/ext/psychology/`（D10）与本包（D11）
**三包同形**：同一套状态语义（PASS/FAIL/SKIP/ERROR）、同一套退出码、同一套三级自检。
