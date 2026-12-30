# DOMAIN-ANCHORS · round 2 — 17 域 × 四列（读仓 · 逐包）

> 生成：2026-10-31。作者：`marathon-domains` 车道。
> ⛔ 本件**不改** `A5-llm-instantiation.md`，⛔ **不改** `docs/research/lifecycle-marathon-formalization-20261031.md`（team-lead 的件）。
> 本件只写 `docs/marathon/DOMAIN-ANCHORS-round2-20261031.md` 一个文件。

---

## 0. 读的层级 —— 先说清楚，否则下面每一行都被高估

| 记号 | 含义 | 本件里用在 |
|---|---|---|
| **L1** | 我读了仓里**那一行的原文**（README / facts / model），或**当场跑了**该包并读了它打印的逐字输出 | ②③ 列全部 |
| **L2** | 仓内**存档的摘要全文**（`ext/strength/lit/QUOTES.md` 里 Europe PMC 取回的 `<h4>Results</h4>` 段落），我这一轮通读了其中 6 条 | D3 的 ④ 列 |
| **L3** | 外部检索的 **200 字符摘要片段**（wigolo `search`，本轮实搜 2 次） | D10 的反方 |
| **L4** | **仅凭标题 + DOI**，或**转述自本仓另一文件的转述** | D1/D14 的部分出处 |

⚠ **本件没有一条是「我读过某篇论文全文」**。L1 是「读过仓内那一行」，不是「读过文献」。
⚠ 上一轮我一次没打开 `ext/`，自评「按准则 [24] 连名字都没枚举」。这一轮 **15 个包全部打开并实跑**（见 §0.1）。

### 0.1 逐包清单（哪些读了、读到什么程度）

`docs/marathon/ext/` 下**共 15 个包**。**17 个域 ⇒ 两个域没有专属包**：D2 寄生在 `assessment`，D14 寄生在 `load-monitor`。这不是笔误，是要登记的**结构事实**（见 §5-3）。

| # | 包 | README 读了 | model 读了 | 实跑过 | 对应域 |
|---|---|---|---|---|---|
| 1 | `assessment/` | 骨架 + §7 全文（D2 补全） | 头 docstring + 函数表 | ✅ `--coverage` | **D12 + D2** |
| 2 | `biomechanics/` | 骨架 + §0/§1/§2/§3 | 头 docstring + 函数表 + 关键函数体 | ✅ `--coverage` + 自算 | D4 |
| 3 | `coach/` | 骨架 + §1 一句话结论 | 头 docstring + 函数表 | ✅ 默认跑 | D15 |
| 4 | `durability/` | 骨架 + §0.2/§3/§6 | 头 docstring + `DurabilityParams` 全文 + 函数表 | ✅ `--coverage` + 默认跑 + 自算 | D16 |
| 5 | `environment/` | 骨架 + §0/§3 头条发现/§8 | 头 docstring + 函数表 + 衰减函数体 | ✅ `--coverage` + 自算 | D9 |
| 6 | `gear/` | 骨架 + §7 三条冲突 | 头 docstring + 函数表 + 关键函数体 | ✅ 默认跑（读到 GG1/GG2 逐字） | D5 |
| 7 | `individual/` | 骨架 + §8.2 | 头 docstring + 函数表 | ✅ 默认跑（读到 I1–I5 逐字） | D13 |
| 8 | `load-monitor/` | 骨架 + §1/§1.1/§7.1 | 头 docstring + 函数表 | ✅ `--coverage` + 自算 | **D1 + D14** |
| 9 | `medicine/` | 骨架 | 头 docstring + 函数表 | ❌ | D8 |
| 10 | `nutrition/` | 骨架 | 头 docstring + 函数表 | ❌ | D7 |
| 11 | `periodization/` | 骨架 | 头 docstring + 函数表 | ❌ | D0 |
| 12 | `psychology/` | 骨架 + §6 限制 | 头 docstring + 函数表 | ✅ 默认跑（读到 P1–P5 逐字） | D10 |
| 13 | `race-tactics/` | 骨架 | 头 docstring + 函数表 | ❌ | D11 |
| 14 | `recovery/` | 骨架 | 头 docstring + 函数表 | ❌ | D6 |
| 15 | `strength/` | 骨架 + §1.1 实跑输出 | 头 docstring + 函数表 + 关键函数体 + `lit/QUOTES.md` | ✅ `--coverage` | D3 |

⚠ **没跑的 5 个包**（medicine / nutrition / periodization / race-tactics / recovery）**不是「没读」**——README 与 model 都读了，只是没有跑。它们对应的 D0/D6/D7/D8/D11 也不在本轮优先 10 域内（team-lead 已有锚点）。

---

## 1. 优先 10 域（本轮新锚 · 上一轮一个锚点都没有）

| 域 | ② 归属包 + 它声明的不变量（**逐字引** + `file:line`） | ③ 该包的可计算量（每个都带 `file:line`） | ④ 外部文献锚点（机制 + 量纲 + 出处 + **读的层级**） |
|---|---|---|---|
| **D2 课型**（session type） | `ext/assessment/README.md:617-620`：「交叉训练替代的是**机械负荷**（冲击 / 离心 / 骨-肌腱应力），**⛔ 不是有氧刺激**。⇒ 它**不能**被当作「等价的跑量」写进负荷账本。」 | `dose_response(key)` `model_assess.py:610`；`downhill_dose(grade,dur,int)` `:647`（AU = abs(坡度%)×min×强度分数）；`xtr_dose(t,n_week,i)` `:655`；`treadmill_incline_dose(grade)` `:660`；`cooldown_dose(int_frac_of_lt)` `:665` | 缓和强度决定乳酸清除：Menzies 2010 —— 逐字「Maximum clearance occurred at active recovery close to the lactate threshold」，60–100% LT > 0–40% LT（P<0.05）。量纲：缓和强度 / LT。**L1**（转述自包内逐字引文）。⚠ **反方**：交叉训练迁移几乎为零（Menges 2026，g=0.02，95%CI −0.62–0.66，**p=0.88**） |
| **D3 力量**（strength） | `ext/strength/README.md:4-5`：「本件的落点是：把「力量训练」变成 A3 状态向量上的**可计算控制输入**，并让它的输出对得上已发表的数——对不上就红。」；`model_strength.py:11-13`：「no equation turned a strength session into a change of any state. This module supplies that, and nothing else.」 | `simulate(prog)` `model_strength.py:361`；`acute_response(sess)` `:456`（疲劳/损伤/RBE/PAP）；`re_gain(state)` `:491`（RE 分数，正=更好）；`injury_rates(muscle,tissue)` `:589`（过用 / 急性两通道）；`concurrent(prog)` `:702`；`min_effective_frequency()` `:758`（净增益 > 0 的最小周频） | 力量 → RE 迁移：Støren 2008 MSSE（PMID 18460997）1RM +33.2%、RFD +26.0%、**RE +5.0%**、TTE +21.3%，VO2max 不变。Blagrove 2018 Sports Med（PMID 29249083）RE 改善 **2–8%**。**L2**（读了仓内摘要全文）。⚠ **反方**：一次力量课后 48h 内跑步表现下降（PMID 35976540，DOMS/CK/RPE 皆显著升） |
| **D4 生物力学**（biomechanics / gait） | `ext/biomechanics/README.md:17`：「`x_t = F(x_{t-1}, w_t; θ)`， 然后 `w_t = g(轨迹, θ)` —— 缺口在 **g** 上，⛔ 不在 F 上。」；`model_biomechanics.py:837-841`：「VALR falls with cadence … while the number of steps per km rises: two opposing monotone factors -> a MINIMUM」 | `valr_bw_s(delta)` `model_biomechanics.py:824`（BW/s）；`exposure_per_km(delta)` `:835`（BW/s·步/km）；`optimal_delta()` `:845`（内点极小）；`fs_channels()` `:1016`（膝 / 跟腱两通道）；`fs_verdict_flip_weight_ratio()` `:1040`（判决翻转的权重比） | 步频改变同时改「每步载荷率」与「每公里步数」⇒ **每公里累积暴露非单调**。PeerJ 2020 `doi:10.7717/peerj.9813`：+7.5% 步频 ⇒ 触地垂直速度 0.706→0.652 m/s（P=0.002），VALR 91.59→77.31 BW/s。量纲：BW/s。**L1**（跑了 B1 并读到逐字）。⚠ **反方**：本包自己记「代理 → 伤病结局这条链不只是缺，而是**与干预证据相冲突**（B11/B14/B15/B17）」 |
| **D5 装备**（gear / AFT） | `ext/gear/model_gear.py:10-12`：「a shoe changes the metabolic cost of a given EXTERNAL session, i.e. it scales the load input `w_t`; we let A3 propagate that.」 | `cost_multiplier(shoe)` `model_gear.py:426`（无量纲 c_shoe）；`re_gain(shoe)` `:436`（= 1 − c_shoe）；`time_gain_frac(delta_re)` `:473`（= −δ/(1+δ)）；`control_law(ses,v,race,t,mileage)` `:536`；`loading_signature(shoe)` `:441`（损伤轴，故意与经济性轴分开） | 先进鞋类技术（AFT）平均降跑步成本 ~4%：Hoogkamer 2018 Sports Med `doi:10.1007/s40279-017-0811-2` —— 质量配对 NP vs NS **4.16%**、vs AB 4.01%，且逐字「observed percent changes were INDEPENDENT of running velocity (14-18 km/h)」。**L1**。⚠ **两条反方**：①质量通道量级三个研究差 ~7×（RC-2020 7.40% vs Franz 2012 ~1.0% vs Coifman 2024 1.10/1.60%）；②损伤轴两条发表互相矛盾（Kettner 2026「loading rates generally decreased」vs Alexe 2026 冲击载荷 **+10.7%**） |
| **D9 环境**（environment） | `ext/environment/model_environment.py:12-18`：「Heat acclimation (HA) and altitude camps are planned weeks in advance, so by A2's own definition they ARE control quantities.」 | `ha_curve(dose_days)` `model_environment.py:668`（平台归一化 0–1）；`ha_effective_days(days,sess)` `:659`；`ha_decay_factor(days)` `:725`（乘子）；`ha_days_to_lose_one_induction_day()` `:743`；`wbgt_ehi_risk(wbgt)` `:1128`；`terrain_pace_factor(grade)` `:972` | 热适应的**消退是有斜率的**：Daanen 2017 Sports Med `doi:10.1007/s40279-016-0617-7` —— **2.3 %/day（HR）· 2.6 %/day（Tc）**，线性回归系数，容差 0.05。量纲：%/day。**L1**。⚠ **反方在包内**：**同一篇摘要**的散文规则「1 天 HA 在 2 天 HAD 后丢失」与回归系数**矛盾 11.97×**（要让散文成立需 τ=21.2 d，被 F2 排除）⇒ ⛔ 不许把「1:2 规则」当定论引用 |
| **D10 心理**（psychology） | `ext/psychology/model_psychology.py:16-19`：「三种算子族（每一族只改一个位置，故三族给出**可区分的预测**）： Ω_A (依从稀释) : w_t -> a·w_t … Ω_S (效能上限) : w_t -> min(w_t, cap) … Ω_P (努力耐受限) : w_t -> w_t 或 0」 | `op_adherence(loads,a)` `model_psychology.py:575`；`op_ceiling(loads,cap)` `:589`；`op_truncate(loads,cap_rpe)` `:599`；`skill_gain(skill)` `:629`；`anxiety_series(...)` `:693`；`izof_perf(anx,opt,width)` `:713` | 心理技能只经**努力感知**这一条路：McCormick 2015 Sports Med `doi:10.1007/s40279-015-0319-6` 逐字「Interventions that influenced perception of effort consistently affected endurance performance」；三技能合成 g 见 Brown & Fletcher 2017 `doi:10.1007/s40279-016-0552-7` post-test **0.57 [0.22, 0.92]**。量纲：Hedges g。**L1**。⚠ **反方**：Holgado 2023 Sports Med Open `doi:10.1186/s40798-023-00559-7` 摘要首句「The negative effect of mental fatigue (MF) on physical performance **has recently been questioned**」（**L3**，200 字符片段） |
| **D13 个体差异**（individual） | `ext/individual/model_individual.py:16-18`：「A domain that the source paper stratifies and that the ontology does not is not a nuance -- it is a missing axis. D13 is that axis.」 | `trait_trajectory(loads,kappa)` `model_individual.py:531`；`shrinkage_lambda(n,tau2,sig2)` `:620`；`est_partial(...)` `:630`；`crossover_delta(n,tau2,sig2)` `:665`；`h2_from_tau2(tau2,sig2)` `:686`；`age_marathon_time_min(age)` `:839`；`sex_ox(sex)` `:888` | 个体化 = **先验→后验的收缩**，增益是 `n/(n+τ²)` 的函数而不是常数：Bouchard 1999 HERITAGE `doi:10.1152/jappl.1999.87.3.1003`「a maximal heritability estimate of **47%**」。量纲：h² / τ²。**L1**。⚠ **反方**：Elliott-Sale 2021 `doi:10.1007/s40279-021-01435-8` 逐字「the vast majority of high-quality sport and exercise science data have been derived from **studies with men as participants**」⇒ 总体先验本身是有偏的 |
| **D14 监测**（monitoring） | `ext/load-monitor/README.md:44-46`：「⭐ 10 条代理量：它往哪个方向骗你（`err_mode` 逐条，⛔ 不是形容词）」—— 不变式原文 `README.md:60`：「任一条 `proxy_of` 非空的 `OBS` 若 `err_mode` 为空 ⇒ `VOCAB` 不变式破 ⇒ `rc=2`」 | `hooper_index(items)` `model_loadmon.py:400`（域 4–28）；`hooper_range()` `:411`；`tqr_ready(tqr,thr)` `:415`；`ci_excludes_zero(lo,hi)` `:423`；`monotony(week)` `:298`；`strain(week)` `:315` | 主观监测**不是**客观监测的低档替代：Saw 2016 BJSM 50(5):281-291 报 56 项研究、主观与客观基本不相关（⚠ **L4，转述自本仓 README §7.1，我未读原文**）。量纲：AU / 1–7 / 6–20。⚠ **反方在包内**：同一 README 说 `TQR` **比多数客观量更灵敏** ⇒ 「因为主观所以更差」不成立 |
| **D15 教练**（coach / organisation） | `ext/coach/model_coach.py:23`：「⭐ 而**唯一的控制量是【剂量】**：`n_ws`(工作坊次数) · `t_ws`(小时) · `t_contact`(接触时长)。」（`model_coach.py:15` 同时声明：「关系簇里的名字**不许**被标成 CTRL」） | `op_fidelity(loads,rho)` `model_coach.py:503`（处方负荷原样透传，只改有效负荷）；`camp_states(T_camp)` `:520`；`reporter_climate(intent)` `:545`；`adh_or_at(d_min)` `:385`；`box_hit_rate(target)` `:331` | 监督比 → 有效负荷的**保真通道**：JSCR 2010 `doi:10.1519/JSC.0b013e3181ad3373` 逐字「the increases were 10.22% for LS and 15.9% for HS」「only HS lead to a significant increase (11.8%) in knee extensor torque」「There were **no differences** between groups for the increases in bench press and leg press work volume or training attendance」。量纲：比值 / %。**L1**。⚠ **反方在包内 K4**：单一标量保真若对上 bench（1.5558）就**必然**推出 LS 膝伸 ≈ 7.58%，而源研究报它不显著 ⇒ 一个标量装不下两个结局 |
| **D16 耐久性**（durability） | `ext/durability/model_durability.py:3-6`：「把经典三决定因子（V̇O2max / 阈值 / RE）从**静态常数**改成**在一次持续运动内随时间退化的轨迹**，并给出「衰减率 rho」「拐点 t0」「形状指数 gamma」「个体抵抗系数 kappa」四个参数。」 | `kappa(leg,ctx)` `model_durability.py:497`；`decline_pct(leg,t)` `:505`（%，单调不减，t≤t0 恰为 0）；`det_at(leg,t)` `:513`（带单位绝对值）；`measurable_pct(leg)` `:528`（TE 带）；`icc_band(leg)` `:537`；`identifiable(leg,t)` `:556`；`min_identifiable_minutes(leg)` `:577` | 耐久性 = **决定因子在同一次运动内的退化率**（不是 HR 漂移、不是天尺度损伤）：Maunder 2021 Sports Med `doi:10.1007/s40279-021-01459-0` 定义；Jones 2024 J Physiol `doi:10.1113/JP284205` 逐字「may fall by an average of 10% following 2 h … changes in CP ranging from <1% to ~32%」。量纲：% · min。**L1**。⚠⚠ **最强的反方是它自己的测量学**：见 §3-D16 —— 6 条腿里 3 条 **TE = nan**，另 2 条在 60 min 处**不可识别** |

---

## 2. 其余 7 域（D0/D1/D6/D7/D8/D11/D12 —— team-lead 已有 10 条机制，此处只补 ②③，④ 不重做）

| 域 | ② 归属包 + 它声明的不变量（**逐字引** + `file:line`） | ③ 该包的可计算量（带 `file:line`） | ④ 外部文献锚点 |
|---|---|---|---|
| **D0 周期化** | `ext/periodization/model_periodization.py:15-19`：「若只把它当成日历，它给不出任何可证伪的数。故本文件把它写成**负荷形状算子**：`plan_i = Pi_model(时域 D, 总负荷 W, 参数 theta)`」；同文件 `:21-24`：「只要总负荷相同，任何两个**只改形状**的计划，其差别**完全**等于 phi 上的投影差 …⇒ **"块周期 vs 经典线性" 的差别不可能来自日历结构本身**」 | `make_plan(model,days,total)` `:326`；`kernel_weights(days,tau1,tau2)` `:530`；`project(loads,tau1,tau2)` `:551`；`kappa_from(n,focus,g)` `:509`（唯一的非线性）；`taper_timing_sweep(...)` `:664`；`block_vs_traditional(...)` `:776` | 已由 team-lead 的 10 条覆盖（Issurin 2018 / Stöggl & Sperlich 2014）。**未重做**。⚠ 本包给的那条**不是文献**，是**它自己的定理**（线性核 ⇒ 形状差 = phi 上的投影差） |
| **D1 负荷** | `ext/load-monitor/model_loadmon.py:18-22`：「三种**可区分的折算口径**（每一族只换一个位置，故三族给出**可区分的预测**）：Ω_TRIMP / Ω_RPE / Ω_SPIKE」；`:26`：「本文件第二个核心：口径必须**钉死**，且口径本身是控制量」 | `banister_trimp(dur,dhr,sex)` `:260`；`edwards_trimp(zones)` `:269`；`srpe_load(dur,rpe)` `:277`；`acwr_pair(loads)` `:335`；`acwr_pair_calib(...)` `:346`；`acwr_ewma_last(loads)` `:375`；`single_session_spike(s,prior)` `:382`；`monotony(week)` `:298`；`strain(week)` `:315` | 已覆盖（TRIMP / sRPE / CTL-ATL-TSB / ACWR + 反方）。**未重做**。⚠ 本包自述**全部来源为题录级**（`README.md:472-474` 逐字：「本包没有任何一条来源读过全文」） |
| **D6 恢复** | `ext/recovery/model_recovery.py:14-19`：「三种算子族（每一族只改 θ 的一个位置，故三族给出**可区分的预测**）：Ω_T (时间常数) : tau2 -> tau2·phi(d) … Ω_R (恢复通量) : x_t -= R(d) … Ω_G (增益) : w_t -> kappa(d)·w_t … Ω_C (上限)」 | `op_tau_atl(loads,dose)` `:388`；`op_R_atl(...)` `:428`；`op_gain_ctl(...)` `:441`；`op_ceiling_damage(...)` `:461`；`taper_optimal_duration(tau1,tau2)` `:559`；`sleep_channel_effects(t_sleep)` `:622`；`cho_depletion_minutes(store,rate)` `:656` | 已覆盖（减量 / 睡眠 / 水合）。**未重做** |
| **D7 营养** | `ext/nutrition/model_nutrition.py:14-24`：A2 只有 7 行营养量，「Seven quantities cannot express nitrate, beta-alanine, bicarbonate, creatine, iron, vitamin D, magnesium, antioxidants, fat adaptation, protein TIMING, gut training, or energy availability」；`:33`「A QUANTITY WHOSE UNIT IS SELF-CONTRADICTORY」（`CHO_ox_rate` 标 g/h，实际只能是 g/min） | `cho_availability_g(store,t,ox)` `:1128`；`cho_ox_two_readings()` `:1163`；`cho_optimal_intake_g_h()` `:1426`；`gut_train_adapted_intake_g_h(base,weeks)` `:1386`；`prot_per_dose_response(g)` `:1356`；`bicarb_net(d)` `:1252`；`ea_score(intake,ex,ffm)` `:1445` | 已覆盖（碳水 / 蛋白 / 水合 / 胃肠道）。**未重做** |
| **D8 医学** | `ext/medicine/model_medicine.py:20-23`：「An injury is not a scalar that goes up and down; it is an EVENT at an unknown time. A3 gives the accumulated damage `D_t` (a state); the observable is the FIRST CROSSING TIME `T = inf{ t : D_t >= D_event }`」 | `first_crossing(series,thr)` `:651`；`incidence_density()` `:659`；`weibull_hazard(t,k,eta)` `:678`；`hazard_ratio(beta,z1,z0)` `:705`；`rtp_pass(scores,thr,rule)` `:761`；`tertile_risk_ratio(...)` `:886` | 已覆盖（ACWR 反方在场）。**未重做** |
| **D11 战术 / 配速** | `ext/race-tactics/model_race_tactics.py:15-24`：「两族、五个算子（每一族只改一个位置 ⇒ 给出**可区分**的预测）：Ω_T (配速倾斜) … Ω_D (集团跟跑) … Ω_G (赛道坡度) … Ω_F (补给) … Ω_U (热身赛)」 | `tilt_factors(n,tilt)` `:467`；`draft_factors(pattern,n,g)` `:439`；`optimal_speeds_closed(seg,mults)` `:547`；`kick_dp(n,e,v0,mult)` `:921`；`course_net_penalty(...)` `:1388` | 已覆盖（速度储备 / Riegel）。**未重做** |
| **D12 评估** | `ext/assessment/model_assess.py:16`：「**评估协议是【输入】，⛔ 不是又一个观测量名。**」；`:19-22` 列出协议的四样：级时长 / 级增量 / 判据 / 采血部位与时点 | `op_vo2max(protocol,peak,verify)` `:700`；`op_lt(protocol,curve)` `:820`；`op_re(protocol,vo2,v)` `:890`；`op_cs(protocol,trials)` `:989`；`op_fult(vo2,vo2s)` `:1043`；`op_marathon_time(...)` `:1069` | 已覆盖（决定因素分级 / 乳酸动力学）。**未重做** |

---

## 3. 逐域实测读数（⭐ 这一节是本轮真正新的东西）

> 全部用**该包自己的 API** 调出来的，⛔ 不是我用另一套公式重算。命令见 §6。

### D16 耐久性 —— ⚠⚠ **本域最强的一条读数是一个「测不出来」**

`DurabilityParams()` 默认参数下，逐腿（`model_durability.py:374` `LEG_KEYS = ("RE","sLT","VO2peak","TT","FULT","CP")`）：

| 腿 | 90 min 衰减 `decline_pct` | 最小可测变化带 `measurable_pct`（TE %） | ICC 带 | 60 min 处可识别？ | 可识别所需最短时长 |
|---|---|---|---|---|---|
| **RE** | **4.20 %** | **(0.70, 1.40)** | (0.52, 0.99) | **True** | (30.0, 15.0) min |
| **sLT** | 3.57 % | (3.50, 35.94) | (0.07, 0.36) | **False** | (234.6, 89.2) min |
| **VO2peak** | 3.10 % | (3.50, 7.29) | (0.07, 0.36) | **False** | (121.1, 93.9) min |
| **TT** | 5.00 % | **nan** | **nan** | None | None |
| **FULT** | −2.80 % | **nan** | **nan** | None | None |
| **CP** | 7.50 % | **nan** | **nan** | None | None |

⇒ 三条结论，⛔ 都不是「模型不准」：
1. **6 条腿里 3 条（TT/FULT/CP）的 TE 是 `nan`** —— 包内注明「`nan` ⇒ 本轮未取得」（`:529`）。⛔ 不许把他们的衰减率当可测的量引用。
2. **sLT 与 VO2peak 的变化量 ICC 只有 0.07–0.36**，而 RE 是 0.52–0.99 ⇒ 「耐久性」这个构念在**不同决定因子上有不同的可测性**，⛔ 不是同一个测量学对象。
3. **60 min 处只有 RE 可识别**；要认出 sLT 的衰减，最短时长在 **89–235 min** 之间（取决于取带的下沿还是上沿）。

⚠ 这是 team-lead 点名要的「D16 构念效度的争论」的**实测形态**：争论不在「durability 是不是真现象」，而在**「你打算用哪条腿、测多久」**——换腿换时长，可识别性就翻。

### D2 课型 —— 四个取值的剂量全是**端点事件**，中间形状未核

| key | 通道 | `d_min` | `d_sat` | `e_max` | 出处等级 |
|---|---|---|---|---|---|
| `dhr_ecc` | 离心损伤（EIMD 代理） | 30 | 600 | 0.15 | **PRED / 未核** |
| `xtr_transfer` | 跑步成绩迁移 | 0.0 | 300（占位） | 0.34 = Menges 2026 CI 上界 | LIT，但**效应本身 p=0.88** |
| `tminc_cost` | RE 的坡度代价 | 0.0 | 20.0 | 1.0 | LIT（Osgnach 2025 的 10% / 20% 两锚点） |
| `wucd_clear` | 血乳酸清除 | 0.40 | 0.60 | 1.0 | LIT（Menzies 2010） |

实测：`xtr_dose(30,3,0.6)=54.0` · `downhill_dose(2,20,0.8)=32.0`（即 Lima 2018 的 (−15%,30,0.70) ⇒ AU=315.0 ⇒ e=0.0750，落在 (30,600) 内）· `treadmill_incline_dose(5)=5.0` · `cooldown_dose(0.7)=0.70`。
⇒ ⭐ **`xtr_transfer` 的 `e_max=0.34` 是一条 p=0.88 的效应的 CI 上界**。把它写成有阈值的剂量-响应曲线，就是本域最容易犯的错（包内 §7.1 逐字警告）。

### D3 力量 —— `rc=0` ⛔ 不等于「模型对」

- 实跑 `--coverage`：`facts_registered 10 (floor 10)` · `bad_input_count 34` · `reddened_count 34/34` · `noop_identical 10/10` · `legs_reddened 40/40` · `legs_scale_immune 8` · `rc=0`。
- ⚠ **其中 S10 是一条反向事实**，README §1.1 逐字：「this fact asserts that the model **DOES NOT match**, and it goes red if the mismatch is tuned away … It is a guard against silent calibration, not a success claim.」
- 标定残差逐字：`k_adapt=0.100600 eps_re=22.7602 risk_exp=1.40 k_int_ae=0.418708`；`Storen 2008 1RM gain: sim +0.3320 published +0.332 residual +0.0000` ⇒ ⭐ **RE 的 +5.0% 是解出来的（CALIB），⛔ 不是复现出来的**。

### D4 生物力学 —— 每公里暴露有内点极小

- `valr_bw_s(0)=91.590 BW/s` → `valr_bw_s(0.075)=77.310 BW/s`（−15.6%），下界 `floor=62.333`。
- `optimal_delta()` ⇒ **δ* = 0.1576（+15.8% 步频）**；`E_km(0)=65162.8` → `E_km(δ*)=57552.1`（**−11.7%**）。
- `fs_channels` ⇒ `pf_rel=−0.1569`、`atf_rel=+0.2353`；`fs_verdict_flip_weight_ratio()=0.667` ⇒ ⭐ **落地方式的裁决在 w_atf/w_knee = 0.667 处翻号**：不存在「前掌好 / 后跟好」的单一标量答案。
- 覆盖：`OBS 29 条、全部 29 条是代理量`；`controls with NO first-hand effect size: ['AS_tgt','SW_tgt']`；`controls with NO determined sign: ['TL_tgt']`。

### D5 装备 —— 4.16% 是**被标定**的那一条，不是被验证的那一条

- `re_gain(super)=0.04160`（= GG1 的 `sim 4.160%`，与 Hoogkamer 2018 的 4.16% 差 **0.000 pp**）。
- `time_gain_frac(0.0416)=−0.0399` ⇒ `race_time_with_shoe(180.0, 0.0416)=172.81 min`（**省 7.19 min**）。
- ⚠ 但 GG1 的 provenance 逐字是 **CALIB**：「`g_plate_max` 就是由这一条定标的 ⇒ 本事实【没有】独立的证伪力，它只声明「模型与该文献相容」」。
- `t_switch_wk()=2.302` ⇒ 赛前 **~2.3 周**进入「专项块 ⇒ 可用竞速鞋」的切换点。

### D9 环境 —— 消退斜率 vs 散文规则，**包内自己打架 11.97×**

- `ha_curve(0)=0.0000` · `ha_curve(7)=0.9963` · `ha_curve(14)=1.0000`（诱导在 ~7 天到平台 99.6%）。
- `ha_decay_factor(7d)=0.8390` · `(14d)=0.6780` ⇒ **两周丢掉约 32% 的适应**。
- `ha_days_to_lose_one_induction_day()=23.942` 天 vs Daanen 散文规则的 **2 天** ⇒ **11.97×**。
- `wbgt_ehi_risk(28)=0.028` · `(32)=0.583` ⇒ 阈值附近**陡**（4 °C 内从 ~3% 到 ~58%）。
- `terrain_pace_factor(+2%)=1.1134`（+11.3% 配速代价）· `no2_penalty_min(40 µg/m³)=84.8 min`。

### D10 心理 —— 三技能**次可加**，且这是押注不是发现

- `skill_gain('imagery', 6 次)=0.30786`，落在 Brown & Fletcher 的 d=0.431 的 CI **[0.298, 0.563]** 内。
- `composite=0.34000` vs `sum=0.86214` ⇒ 模型押 **comp == max(parts)**（严格小于 sum）。
- ⚠ 依据是 McCormick 2015 逐字「**unclear** whether learning multiple psychological skills is more beneficial than learning one」⇒ 模型把「unclear」翻译成「次可加」是一次**选择**，可证伪（改成 `sum` 即红）。
- 限制（README §6 逐字）：5 个「处方型」可调量里 **4 个只有剂量轴、没有类型轴**；`GOAL_type` 在 `perf_index` 里**惰性**。

### D13 个体差异 —— h² 是**量出来的**，不是读回来的

- `h2_hat = 0.4552`（2048 个体 × 4 观测，`tau2_hat=0.8413`、`sigma2_hat=1.0069`）vs Bouchard 1999 的 **47%**，gap **0.0148**。
- 性别轴：由「耗尽臂」反推糖原储备 **男 428.4 g / 女 312.4 g**，比值 **0.7292**（单一常数需要 1.0000）；再由该储备预测补给需求 **男 91.80 / 女 107.80 g/h**，vs 发表 93±26 / 108±22（gap 1.20 / 0.20）。
- ⭐ 一条读数的**方向**：共用 450 g 会给女性臂预测 **39.00 g/h**（off by **69.00**）⇒ 缺的那条轴值 **~27% 的储备差**。

### D14 监测 —— 主观量有定义域，客观量有代理性

- `hooper_index([2,3,2,1])=8.0`，域 `(4, 28)`；`tqr_ready(13)=True` / `tqr_ready(12)=False`（阈值 13）。
- `ci_excludes_zero(0.1,0.9)=True` · `(-0.3,0.5)=False` ⇒ 一个「效应有没有」的**可直接算**的判据。
- 覆盖读数：`VOCAB 59 条 / 6 组`，`CTRL=15 OBS=18`，**代理量 10 条、err_mode 已披露 10/10**；`LoadParams knobs 29/29 全被坏输入动过`。
- ⚠ 10 条代理量里 **5 条是「双向」**（HR_rest / RPE_session / wellness_sleep / TQR / HRV_lnRMSSD）⇒ 它们**不能**被单向校正。

### D15 教练 —— 保真通道的**前半是恒等式，承重的是后半**

- `phi(5)=0.93793`、`phi(25)=0.62759` ⇒ 比值 **1.49451** vs 发表 15.9/10.22 = **1.55577**（相对差 **3.94%**，容差 ±10%）。
- `TSB(14d)` 在 uplift ∈ [1.05, 2.0] 上逐点 **< 0**（−1.2252 … −24.5035）⇒ 「2 周营不足以恢复」是**符号**断言，不依赖 uplift 的具体取值。
- ⚠ K3 的自证逐字：「命中率 = 当场算 … 在 72 个格子里数落在 ±10% 内的格子 ⇒ **10/72 = 13.9%** ⇒ 「能对上」不是罕见的」⇒ 本条**只能是 PRED**。

---

## 4. 反方登记（集中 · ⛔ 不许只挑支持方）

| 域 | 正方 | 反方 | 本件的处置 |
|---|---|---|---|
| D2 | 交叉训练可换有氧刺激 | **Menges 2026：g=0.02，CI −0.62–0.66，p=0.88** | 保留，且把 `e_max` 设成 **CI 上界 0.34**，`d_min=0` |
| D4 | 步频↑ ⇒ 载荷率↓ ⇒ 更安全 | 本包 B11/B14/B15/B17：**代理→伤病结局这条链与干预证据相冲突** | 只报「每公里暴露有内点极小」，⛔ 不报「所以改步频能防伤」 |
| D5 | AFT 平均 −4% 成本 | ①质量通道 3 研究差 **~7×**；②损伤轴两条发表**互相矛盾**（载荷率↓ vs 冲击 +10.7%） | 三条并列存放，⛔ **不平均掉**；模型**选择** ~1% 那一族并标注「这是选择，不是证明」 |
| D9 | HA 有 2.3 %/day 的消退斜率 | **同一篇摘要**的散文规则与回归系数差 **11.97×** | ⛔ 不许引用「1 天 HA = 2 天 HAD」当定论 |
| D10 | 心理技能有效（g≈0.34–0.57） | Holgado 2023：「mental fatigue 对体能的影响**最近受到质疑**」；且模型对 4/5 个处方量**无类型轴** | 只引用**经努力感知**这一条通道，⛔ 不主张「心理技能普遍有效」 |
| D13 | 个体化 = 收缩 | Elliott-Sale 2021：高质量数据**绝大多数来自男性样本** ⇒ 总体先验本身有偏 | 保留，且把「性别轴」当**缺失轴**而不是细节 |
| D15 | 监督比提高有效负荷 | K4：单一标量保真**装不下** bench 与膝伸两个结局 | 只主张「保真改有效负荷」，⛔ 不主张「多请教练就有效」 |
| D16 | 决定因子会随时间退化 | **自身测量学**：3/6 腿 TE=nan；sLT/VO2peak 的 ICC 0.07–0.36；60 min 处只有 RE 可识别 | ⛔ 不把 `decline_pct` 当「可测的衰减」引用，除非同时给腿与时长 |

---

## 5. 我错了什么 / 仍缺什么

### 5.1 我这一轮自己犯的三个错（⛔ 不藏）

1. **命名假设错**：我按 `run_<包名>.py` 拼脚本名，`load-monitor` 与 `assessment` 两个包**跑失败**（真名是 `run_loadmon.py` / `run_assess.py`）。⇒ 「按目录名推脚本名」不是读完包名，仍然是一次猜测。
2. **量具口径错**：第一次算 D16 时我把 `measurable_pct` 与 `min_identifiable_minutes` 当标量塞进 `%.2f`，两次 `TypeError`。**改对之后才拿到本件最重的一条读数**（3 条腿 TE=nan、2 条腿 60 min 不可识别）。⭐ 若我停在「报错就跳过 D16」，这条读数就永远不出现。
3. **差点写成「D16 的关键量是 4.20% 的衰减」**：实际包把**测量学**（TE/ICC/可识别性）设成一等对象，`decline_pct` 只是四个参数里的一个。⇒ 只引 `decline_pct` = 拿一个**自己的包说它测不出来**的数去当结论。

### 5.2 我**没有**做的事（逐条）

- ⛔ **没有读任何一篇文献全文**。L1 全部是「读过仓内那一行」或「跑过该包并读它的逐字输出」。
- ⛔ **没有重做** D0/D1/D6/D7/D8/D11/D12 的外部锚点（team-lead 已有 10 条机制）。只补了 ②③ 两列。
- ⛔ **没有改** `A5-llm-instantiation.md`、⛔ **没有改** `docs/research/lifecycle-marathon-formalization-20261031.md`。
- ⛔ **没有核实** 本件里任何一条 DOI 指向的那篇论文是否真的说了那句话 —— 只核实了「仓里那一行是这么写的」。

### 5.3 仍缺什么（⚠ 下一轮要吃的）

1. **结构性缺一条**：**17 个域只有 15 个包** —— **D2 没有专属包**（寄生在 `assessment/README.md §7`），**D14 没有专属包**（寄生在 `load-monitor` 的 OBS 组）。⇒ 「每个域都有自己的包」这句话**是假的**，⛔ 不许在别处这么写。
2. **D16 与 D3 的桥没人搭**：`ext/strength` 有 `re_durability_k`（力量买到的 RE 耐久性），`ext/durability` 有耐久性本体，两者**没有共同的量**（README `:131` 自述）。
3. **5 个包没跑**（medicine / nutrition / periodization / race-tactics / recovery）⇒ 它们的 `rc` 我不知道，⛔ 不能写「全仓 15 包全绿」。
4. **LLM 侧那一层仍然空着** —— 本件是 ②③④，**没有 ⑤**。team-lead 要求我**自己开第三轮**把 ②③ 扩到「该不变量在 LLM 侧可能的对应量」。下一轮开始。
5. **外部文献后端仍然退化**：本轮 2 次搜索，一次全废（只有 arXiv，返回天体物理与期权定价），一次拿到 3 条相关（Semantic Scholar 全程 429 / openalex 时好时坏 / dblp+openreview breaker open）。⇒ 任何依赖「再搜几篇」的缺口，这一轮**补不上**。

---

## 6. 复算命令（全部原样跑过）

```bash
# ---- 包清单（准则 24：先列名字）
ls -1 docs/marathon/ext/

# ---- 逐包骨架（不是 grep 猜词）
for d in docs/marathon/ext/*/; do grep -nE "^#{1,3} " "$d/README.md" | head -40; done

# ---- D16 逐腿读数（本件最重的一条）
python -X utf8 -c "
import sys; sys.path.insert(0,'docs/marathon/ext/durability')
import model_durability as D
p=D.DurabilityParams()
for k in D.LEG_KEYS:
    print(k,'rho@90=%.2f'%D.decline_pct(k,90.0,D.CTX_REF,p),'TE=',D.measurable_pct(k,p),
          'ICC=',D.icc_band(k,p),'ident60=',D.identifiable(k,60.0,D.CTX_REF,p),
          'minIdent=',D.min_identifiable_minutes(k,p))"

# ---- D4 步频通道
python -X utf8 -c "
import sys; sys.path.insert(0,'docs/marathon/ext/biomechanics')
import model_biomechanics as B
p=B.BiomechParams()
print(B.valr_bw_s(0.0,p), B.valr_bw_s(0.075,p), p.floor())
d,ok=B.optimal_delta(p); print(d, ok, B.exposure_per_km(0.0,p), B.exposure_per_km(d,p))
c=B.fs_channels(p); print(c.pf_rel, c.atf_rel, B.fs_verdict_flip_weight_ratio(p))"

# ---- D5 装备
python -X utf8 -c "
import sys; sys.path.insert(0,'docs/marathon/ext/gear')
import model_gear as G
p=G.GearParams(); sh=G.Shoe('super',m_shoe=0.220,stack_h=0.040,lbs=45.0,er=0.0)
print(G.re_gain(sh,p), G.time_gain_frac(0.0416), G.race_time_with_shoe(180.0,0.0416))"

# ---- D9 环境
python -X utf8 -c "
import sys; sys.path.insert(0,'docs/marathon/ext/environment')
import model_environment as E
rp=E.EnvParams()
print(E.ha_curve(0,rp),E.ha_curve(7,rp),E.ha_curve(14,rp))
print(E.ha_decay_factor(7.0,rp),E.ha_decay_factor(14.0,rp))
print(E.ha_days_to_lose_one_induction_day(rp))
print(E.wbgt_ehi_risk(28.0,rp),E.wbgt_ehi_risk(32.0,rp))"

# ---- D14 监测 + D1 负荷
python -X utf8 -c "
import sys; sys.path.insert(0,'docs/marathon/ext/load-monitor')
import model_loadmon as L
print(L.hooper_index([2,3,2,1]), L.hooper_range(), L.tqr_ready(13.0), L.tqr_ready(12.0))
print(L.ci_excludes_zero(0.1,0.9), L.ci_excludes_zero(-0.3,0.5))
print(L.single_session_spike(180.0,60.0))"

# ---- D2 课型剂量
python -X utf8 -c "
import sys; sys.path.insert(0,'docs/marathon/ext/assessment')
import model_assess as A
p=A.AssessmentParams()
for k in ['dhr_ecc','xtr_transfer','tminc_cost','wucd_clear']:
    d=A.dose_response(k,p); print(k,d.d_min,d.d_sat,d.e_max)"

# ---- 各包自检（⭐ rc 只取自完整跑完的那一次）
python -X utf8 docs/marathon/ext/strength/run_strength.py --coverage
python -X utf8 docs/marathon/ext/durability/run_durability.py
python -X utf8 docs/marathon/ext/load-monitor/run_loadmon.py --coverage
python -X utf8 docs/marathon/ext/assessment/run_assess.py --coverage
python -X utf8 docs/marathon/ext/environment/run_environment.py --coverage
```

---

## 7. 一句话给 team-lead

**②③ 两列现在可以进了**；**④ 列是「有出处」不是「读过」**；**D16 的锚点必须带腿和时长**，否则就是拿一个包自己说测不出来的数当结论。**下一轮我去做 ⑤（LLM 侧对应量）。**
