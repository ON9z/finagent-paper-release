# D9 · 环境面（`docs/marathon/ext/environment/`）

> 建目录时刻：**2026-10-16 13:41**（从 `date` 读，⛔ 非手写）。
> 归属：本目录 = D9 的**唯一**写入面。⛔ 本目录**没有**改动 `docs/marathon/sim/**`（属 A3）、
> ⛔ 没有改动 A2 的 `A2-ontology-units.md`、⛔ 没有改动 A4 / A5 或别人的目录。

## 0. 这一份在做什么 —— 以及它修的是什么缺陷

审计 `docs/marathon/A2-DOMAINS-AUDIT-20261016.md` 的 **F4** 逐字记着：
A2 在 **表三·观测** 里只有 **4 条被动观测量**（`T_amb` / `NO2` / `PM25` / `AQI_heat`，
见 `A2-ontology-units.md:269-272`），而 **表二·控制量**里 **0 条**。

但按 A2 **自己**的判据（`A2-ontology-units.md:144`）——「**能不能提前计划**」——
热适应 / 高原适应**恰恰可以提前计划**：

> 一个人可以在出发前 14 天进入热房，这是**教练下的决定**，不是天气给的运气。

⇒ 按 A2 自己的口径，它们**就是控制量**。A2 把它们记成了观测面，是**分类错**，不是覆盖错。
本目录把这件事**落成代码**：**42 条 CTRL** 逐条可被教练/运动员提前下。

### 一句话形状

> 每条环境干预 = **作用在 A3 状态向量上的一个算子**，剂量 `d`（天数 / 温度 / 湿度 /
> 海拔 / 风速 / 浓度 / 时区）通过**分段线性剂量-响应核** `e(d)` 改变参数 `θ`。
> 形如 `x_t = F(x_{t-1}, w_t; θ(e(d)))`。⛔ 本目录**不复制** A3 的方程，**只 import 只读复用**。

**本目录遵守的硬约束**：⛔ 不改 A2/A4/A5 或别人的目录 · ⛔ 不新增守卫/钩子/告警 ·
代码纯 ASCII · ⛔ 无控制字节 · ⛔ 不写生产库 · ⛔ 不提交 git。

### STOP-1 决定：**不触发**

任务书写着「列不出控制量的 ⇒ STOP-1 收线」。**八个组逐组都列得出控制量**（见 §1 表），
故 **STOP-1 不触发**，本目录交付。

---

## 1. 名字普查（准则 24：进任何域之前先**列出它的名字**）

`ENVIRONMENT_VOCAB` = **83** 条，**8** 组。⛔ 这张表是**先列出来的清单**，不是 grep 搜出来的
（grep 只在你猜对了词时有效；搜不到会被读成「不存在」）。

`kind` 四值：`CTRL` 控制量（教练/运动员能**提前下**）· `OBS` 观测量（只能测）·
`STATE` 状态量 · `DERIV` 派生量。
`proxy_of` 非空 ⇒ 它是**代理量**，**必须**给 `err_mode`（说明它往**哪个方向**骗你）。

实测分类：**CTRL 42 · OBS 38 · STATE 0 · DERIV 3**；其中 **37 条是代理量**。
组内计数：heat 22 · altitude 16 · cold 8 · humidity 5 · wind 5 · terrain 8 · air 10 · travel 9。

| 组 | n | 控制量（CTRL） | 观测/代理量（OBS，括号内 = err_mode 的方向） |
|---|---|---|---|
| **heat** 热 | 22 | `HA_protocol` · `HA_days`(day) · `HA_dur_sess`(min) · `HA_T_amb`(degC) · `HA_RH_env`(pct) · `HA_Tc_tgt`(degC) · `HA_freq`(sess/wk) · `HA_lead_d`(day) · `heat_precool` · `heat_precool_t`(min) · `HA_sauna_min`(min) | `T_amb`(裸观测量) · `T_wb`(湿球⇒假定自由蒸发) · `T_g`(黑球⇒日照/遮阴不是同一个测量) · `WBGT`(室内系数用室外⇒**低估**太阳负荷) · `HI`(遮阴+微风定义；高湿下饱和) · `AQI_heat`(**不可反解**回物理温度) · `T_core`(直肠**滞后**；药丸位置随肠转运变) · `T_skin`(**双向**：冷时与核心反向) · `HR_drift`(脱水/燃料耗尽也贡献⇒**分不出热**) · `SR_heat`(体重变化是**总质量**⇒双向) · `Hct`(稀释也降⇒**分不出**血浆扩容与水合) |
| **altitude** 高原/低氧 | 16 | `ALT_alt`(m) · `ALT_train_alt`(m) · `LHTL_model`(LHTL/live-high-train-low) · `ALT_days`(day) · `ALT_h_day`(h/day) · `IHE_cycles` · `IHE_FiO2` · `IHE_dur`(min) · `ALT_descent_lead_d`(day) | `SpO2`(肤色/甲油/灌注偏倚，**跨运动员不对称**) · `EPO`(**72 h 回基线**而红系响应继续⇒EPO 阴性**不等于**响应阴性) · `Hb_mass`(典型误差 2-3 pct⇒真 +2.8 pct 卡在方法分辨率边上) · `RCV`(方法不同⇒**方法变化像生物学**) · `AMS_score`(自报，与旅行疲劳/脱水重叠) · `Vent`(面罩死腔与漏气**抬高**读数；且它是**每个吸入剂量**的乘子) |
| **cold** 冷 | 8 | `COLD_days`(day) · `T_cold_amb`(degC) · `t_cold_sess`(min) · `CLOTH_clo` · `COLD_mode` | `T_wind_chill`(degC；**是通量指数不是温度**⇒⛔ 不可当热剂量用) · `T_skin_finger`(CIVD 让指温**振荡**⇒单次读数可落在周期任何位置) · `V_cold`(自由流≠边界层) |
| **humidity** 湿度 | 5 | `HYD_acclim_RH`(pct) · `post_sauna_min`(min/day) | `RH`(**单独不是驱动量**：20 degC 与 38 degC 同 RH 的蒸发力天差地别) · `VPD`(计算值⇒**继承两个输入的误差并平方**) · `e_vap`(低温时同一绝对误差=大分数误差⇒**在最不需要的冷例里最差**) |
| **wind** 风 | 5 | `WIND_venue_choice` | `v_wind`(赛道测风是**点测**而运动员遇到的是移动场) · `v_wind_rel`(顺逆风**不对称**⇒符号盲平均**低估**代价) · `WIND_dir_rel`(罗盘方位 vs 与跑者的夹角⇒0/90/180 编码把**侧风项整个藏掉**) · `dVO2_wind`(DERIV) |
| **terrain** 地形 | 8 | `TERRAIN_grade` · `HILL_gain_m_wk`(m/wk) · `DOWN_gain_m_wk`(m/wk) · `TERRAIN_surface` · `TREAD_incline` | `grade_measured`(GPS 高度噪声⇒原始 GPS 爬升**系统性虚高**，且**采样率越高越虚高**) · `vert_osc`(cm；与坡度**串扰**) · `GCT`(ms；上坡与下坡**反向**移动，单次均值相消) |
| **air** 空气 | 10 | `AQ_avoid_thresh`(ug/m3；**避让**阈值，⛔ 不是测量) · `AQ_time_window` · `AQ_relocate` · `AQ_mask` | `NO2`(再分析是 0.1-deg **网格**≠跑者所在的**路边**) · `PM25`(**最大队列里性能效应与 0 不可分**⇒拿它顶替 NO2 = 高估) · `PM10`(质量浓度**不是成分**：沙漠尘与柴油烟同分) · `O3`(午后峰且与 NO2 **反相关**⇒一日内两者互换) · `AQI`(复合指数**对任一单污染物非单调**) · `dose_inhaled`(DERIV) |
| **travel** 旅行/时区 | 9 | `TZ_direction` · `TZ_n_zones` · `TZ_arrive_lead_d`(day) · `LIGHT_protocol` · `MEL_timing`(h) | `TZ_offset`(h；**钟点偏移≠昼夜节律偏移**：生物钟可能已部分重同步⇒偏移量**高估**错配) · `DLMO_shift`(h；单晚测量且**依赖阈值**，阈值未标准化) · `Jetlag_score`(与旅行疲劳/脱水/高原重叠⇒**归因不到相位**) · `TST_travel`(h；飞行中体动记录仪**把不动当睡眠**⇒在旅行这个例子里**高估**睡眠) |

**注意 `air` 组的方向**：A2 的 4 条观测里 `NO2` / `PM25` / `AQI_heat` 都在这里，
但本目录补的是 **`AQ_avoid_thresh` / `AQ_time_window` / `AQ_relocate` / `AQ_mask` 四条 CTRL** ——
即**避让**（计划）而不是**测量**。这是审计 F4 的直接落点。

---

## 2. 与 A4 两层的接口

| A4 层 | 本目录的落点 | 落成什么 |
|---|---|---|
| **L3 热力学 / 统计力学 / 相变** | 热适应 = **耗散结构**：身体在热负荷下重建一个新的稳态（血容量↑、核心温度设定点↓、出汗阈值↓），⛔ 不是「多出汗」这种标量叠加。核心体温 `T_core` 是**慢变量**，其滞后 `lag = dTc / core_rise_per_h`。 | `heat_drift_fraction(hours, a_ha)` = A3 的 `cardiac_drift_fraction` **平移时间轴**（`h - lag`）**并压低平台**（`core_plateau_c - dTc`） |
| **L1 控制论 / 最优控制** | 适应协议 = **控制输入** `u_t`（`HA_days` / `HA_T_amb` / `ALT_h_day` …），目标是赛日状态。bang-bang 结构：热暴露是**有阈值的**（`d_min`）且**会饱和的**（`d_sat`），所以最优解是「顶到饱和就走」。 | `EnvDoseResponse.e(d)` 分段线性核 + `ha_effective_days` / `ha_adaptation` / `ha_decay_factor` |

**复用面由律 L4a 逐位钉住**：`Omega_H(h, a)` 与 A3 的 `cardiac_drift_fraction` 在**两条独立支路**上
（有 HA / 无 HA）**逐元素**相等（`_allclose`，非抽样）。

---

## 3. 剂量-响应核 `e(d)`：分段线性（⛔ 不是 sigmoid）

```
        e_max |            _______________
              |           /
              |          /
            0 |_________/
              +---------+--------------> d
                      d_min        d_sat
```

- `d <= d_min` ⇒ **恰好 0**（不是「很小」）
- `d >= d_sat` ⇒ **恰好 e_max**（不是「趋近」）
- 中间**线性**
- `polarity = -1` 的通道（`wbgt_ehi`）表示「剂量越高风险越高」

| 通道 | dose | `d_min` | 出处 | `d_sat` | 出处 | pol |
|---|---|---|---|---|---|---|
| `ha_days` | 热暴露天数 | 0.0 | LIT | 6.0 | **LIT** | +1 |
| `ha_sess_min` | 单次时长 (min) | 30.0 | **LIT** | 90.0 | LIT | +1 |
| `wbgt_ehi` | WBGT (degC) | 27.8 | **LIT** | 35.0 | **PRED** | −1 |
| `alt_days` | 高原天数 | 0.0 | LIT | 28.0 | **LIT** | +1 |
| `cold_days` | 冷暴露天数 | 0.0 | **PRED** | 7.0 | **PRED**⚠ | +1 |

**出处用字段分，⛔ 不用散文分**：`thr_prov` / `sat_prov` 各带 `LIT`(本轮逐字读到) 或 `PRED`(模型自己的预测)。
⚠ `cold_days` 的 `PRED` 后面那个标记 = **取得了反证**（8 天冷空气方案为**零结果**），不是「没查到」—— 见 §8.2。

---

## 4. 算子律（21 条，逐条会红）

`python -X utf8 run_environment.py --laws` → **21/21 PASS**。

| 律 | 钉住什么 |
|---|---|
| `L1` | 剂量-响应单调 / 两端**精确** / 有界 |
| `L2` | `Omega_H` 阈值恒等：`sess_min <= d_min ⇒ A == 0` **精确** |
| `L3` | 平台主张**真的约束**一条**未夹紧**的曲线（`A(d_sat) >= floor` 且 `A < 1`） |
| `L3b` | **L3 自己的自检**：喂 `tau=1.5 d`，L3 必须变红 |
| `L4a` | `Omega_H` == A3 `cardiac_drift_fraction`（**逐元素**，两条支路） |
| `L4b` | `Omega_H` 对剂量单调（drift 逐点非增） |
| `L5` | `Omega_D` 衰减对天数单调（`A` 非增，且**够久会到 0**） |
| `L6` | `Omega_D` 的下界**真的咬住**（夹紧到**恰好 0**；未夹紧时 < 0） |
| `L6b` | **L6 自己的自检**：无衰减配置让 L6 变红 |
| `L7` | `Omega_H != Omega_D`（同天数下轨迹可区分） |
| `L8a` | Minetti 多项式复现**全部 4 个**已发表跑动值 |
| `L8b` | Minetti **非单调**（负坡度处有内部极小） |
| `L9` | 高原高度剖面**非单调**（内部峰值；下降 2800 m 后回落） |
| `L9b` | **L9 自己的自检**：强制单调的剖面让 L9 变红 |
| `L15` | 高原日分数：单调 / 两端精确 0 与 1 / 比值 ≥ `t1/t2` |
| `L15b` | **L15 自己的自检**：线性形式**正落在**地板上（⛔ 不在地板下） |
| `L10` | 风阻**二次**（速度翻倍 ⇒ ΔV'O2 比 == 4） |
| `L11` | NO2 对浓度线性；PM2.5 的 CI **跨过 0**；NO2 的 CI **不跨** |
| `L12` | WBGT 通道：`<= 27.8` 处**恰好 0**，`>= d_sat` 处**恰好 1** |
| `L13` | 风代价分数对地速**严格递增** |
| `L14` | 地形配速因子 == 1（平路）/ > 1（上坡）/ < 1（浅下坡） |

**L3b / L6b / L9b / L15b 是律级别的自检（准则 10）**：每条律自己带一个**已知坏实现**，
证明这条律**真的会红**，而不是「恒真」。

---

## 5. 事实表（19 条，每条带一手出处 · 容差 · **具名坏输入**）

**五档**：`REPRO` 复现已发表值 · `LIMIT` 记录**缺口**（PASS = 缺口被**正确报出**）·
`PRED` 模型自己的**可证伪**预测 · `CONFORM` 与定性声明一致 · `CALIB` 反推校准。

| id | 档 | 内容 | sim | 已发表 | 容差 | 一手出处 |
|---|---|---|---|---|---|---|
| **F1** | CALIB | 热适应平台期血细胞比容下降 | 5.5539 pct | 5.6 ± 5.4 pct | **源自己的 SD**（5.4） | Karlsen 2015 *Scand J Med Sci Sports* 25(S1):240-249 `doi:10.1111/sms.12449` PMID 25943675 —— **全文已核**（9 名车手 / 2 周 / 34±3 degC；「−5.6 ± 5.4 pct」+「no further changes」）；⚠ 测的是**静息血细胞比容**，⛔ 不是血浆容量 |
| **F2** | PRED | 诱导时间常数**上界** | tau=1.25 d ≤ 1.302883 d | 第 5-6 天到平台、此后至第 13 天不再变（Karlsen 2015 全文） | 界本身；**1 pct 分辨率地板是本模型的 PRED** | Karlsen 2015；佐证 Périard/Racinais 共识（7–14 天，**6–10 天**接近完成心血管适应，Racinais 2015 BJSM 49(18):1164-1173）`WebSearch 2026-10-16` |
| **F3** | REPRO | 衰减斜率（HR 与 Tc 分开） | 2.3 / 2.6 pct/day；A(20 d)=0.540000 | 2.3 pct/day(HR)、2.6 pct/day(Tc) | 0.05 pct/day | Daanen 2017 *Sports Med* `doi:10.1007/s40279-016-0617-7`；佐证 Daanen/Racinais/Périard 2018 meta（HA 后 2 周丢约 35 pct 心率适应 ≈ **2.5 pct/天**），引于 Racinais 2020 BJSM 54(16):945 `WebSearch 2026-10-16` |
| **F4** | **LIMIT** | **衰减多少天抵消一天诱导** | **23.9422 天 vs 散文规则的 2 天 = 11.97×** | 「1 天 HA 在 2 天 HAD 后丢失」(同篇摘要) | 比值 ≥ 5× 才算不可调和 | Daanen 2017（**同一摘要**） |
| **F5** | CALIB | 再获得比衰减快多少 | 9.9950× | 8–12× | 落在带的**闭区间**内 | Daanen 2017 |
| **F6** | PRED | 热适应降低心脏漂移（**双向夹**） | 3 h 处降 45.00 pct（4.950 bpm） | **只有方向**（⛔ 无定量锚 —— 2026-10-16 专门检索后仍只有方向） | `0 < 降幅 < 60 pct` **且** `1 < 降 bpm < 15` | Racinais 2022 IOC 共识 *Br J Sports Med* `doi:10.1136/bjsports-2022-105942`（只给方向）；补充检索 Racinais 2015 BJSM 49(18):1164-1173 亦**不给**固定负荷下的漂移降幅 `WebSearch 2026-10-16` |
| **F7** | REPRO | 地形代价多项式 4 个已发表坡度 | 19.4260 / 3.6000 / 1.8000 / 4.0323 | 18.93±1.74 / 3.40±0.24 / 1.73±0.36 / 3.92±0.81 J/kg/m | **各自落在自己的已发表离散度内** | Minetti 2002 *J Appl Physiol* 93:1039-1046 |
| **F8** | **LIMIT** | 多项式在拟合域**外失效** | 7 个外推坡度中 **4 个给 ≤ 0**；最坏 **−112.1000 J/kg/m** | 拟合只定义在约 −0.45..+0.45；它是**回归不是物理定律** | 症状的**有/无**（无夹紧存在） | Minetti 2002 |
| **F9** | **LIMIT** | 3 周 3000 m vs 4 周 2500 m 增益比 | **0.04105 vs 已发表 0.42** | 0.420（2.1 pct / 5 pct VO2max） | 0.5 绝对（**故意宽**，因为是两个阵营）；**结构地板** f(21)/f(28) ≥ 0.75 = 21/28 | Robertson 2010 vs Levine & Stray-Gundersen 1997 |
| **F10** | LIMIT | 模型的 LHTL 成绩主张 vs 盲法零结果 | 增益 9.0669 s；首周分数 0.53601 ∈ [0.35, 0.75] | **盲法对照下检测不到成绩效应** | 增益 > 5 s 视为实质性主张 | Bejder 2018（盲法/对照）vs Levine & Stray-Gundersen 1997 |
| **F11** | REPRO | NO2 水平比与队列括号 | 比 6.23529；队列 1.43/1.56 ∈ (0.34, 2.12) | 休闲约六倍于精英（2.12 vs 0.34 min per ug/m3）；合并斜率 1.43(男)/1.56(女) | 比值 0.5；队列用**严格括号** | Donaldson 2026 *Sports Med Open* `doi:10.1186/s40798-026-01099-6` |
| **F12** | LIMIT | PM2.5 效应与 0 不可分；NO2 可分 | PM2.5 CI [−0.67, 0.4] **含 0** | PM2.5 −0.13 (−0.67..0.40)；NO2 男 1.43 (0.66..2.21) | **严格**：PM2.5 必须跨 0、NO2 必须不跨 | Donaldson 2026 |
| **F13** | REPRO | 吸入剂量随**通气量**而非时间缩放 | 通气比 1.85484 vs 沉积比 1.84444 | 精英 115 L/min 与 83 ug/h；平均 62 L/min 与 45 ug/h | 比值差 0.05 | Zoladz 2021（50 ug/m3 下精英与平均马拉松跑者的通气量与 PM10 沉积剂量） |
| **F14** | REPRO | 风代价：二次形式，一个已发表锚点 | 锚 8.0000 pct @ 21.5 km/h；冲刺 13.709 pct @ 10 m/s | 氧代价随风速**平方**升；21.5 km/h 处 8 pct；100 m 冲刺约 16 pct | 锚点**精确**（1e-9，它定义 k）；冲刺 3 个百分点 | Pugh 1970 *J Physiol* `doi:10.1113/jphysiol.1970.sp009097` |
| **F15** | **LIMIT** | 经典 LHTL 小时剂量落在共识带**外** | **980.0 km·h vs 带 578–687**；要落进带需 **8.257–9.814 h/day < 12** | 共识小时剂量带 578–687 km·h；同批文献的小时阈值 = **≥22 h/day**（真实海拔）/ **12–16 h/day**（模拟） | 「在带外」是**严格不等式**；12 h/day 是「live high」惯用界 | Bonato 2023（综述）vs Levine & Stray-Gundersen 1997；**km·h 度量本身的出处 = Gore/Ashenden** J Appl Physiol 2015 viewpoint（含「≈270 km·h 不足」与「2 周连续 2500 m ≈ 3 周 LHTL 3000 m」）；**Wilber 2007** IJSPP 2(3):223 · **CASEM** 共识 `WebSearch 2026-10-16` |
| **F16** | REPRO | 风寒指数：校准与**域拒绝** | (−10 degC, 30 km/h) 处 −19.5205 degC；两个域守卫都触发 | 加拿大环境部图约 −20 degC；只定义于 `T_amb <= 10 degC` 且 `v >= 4.8 km/h` | 1.0 degC（=图自己的取整步长） | Osczevski & Bluestein 2005 *Bull Am Meteorol Soc* 86:1453-1458 `doi:10.1175/bams-86-10-1453` |
| **F17** | PRED | WBGT：湿度把**同一温度**推过 EHI 阈值 | 湿 31.100（风险 0.4583）、干 25.500（风险 **恰好 0**） | 风险在 WBGT ≥ 27.8 degC 显著上升 | 阈值**两侧都精确**——本事实就是那个**穿越** | Cooper 2016 *J Athl Train* `doi:10.4085/1062-6050-51.8.08` + 标准室外 WBGT 权重 |
| **F18** | PRED | 湿热（桑拿）路径被**时长闸**门控 | gate(25)=**0.0000**、gate(45)=0.2500、gate(90)=**1.0000** | **本轮未取得**文献阈值值 | 两端**精确**；中间**严格** | 运动后桑拿作为热适应路径；**时长地板是本模型的 PRED** |
| **F19** | CONFORM | 旅行/时区控制量**没有**定量剂量-响应 | 5 条旅行 CTRL、**0** 条旅行剂量-响应、`claim=False` | 逐字：「evidence on optimal assessment and management is lacking」；⚠ 但存在**重同步**启发式 ≈ **1 天/时区**（⛔ 不是成绩剂量-响应） | claim 标志与通道是否存在**精确一致** | Janse van Rensburg 2021；对照 Travel Medicine ch.42 与 Borden Institute *Military Preventive Medicine* ch.15（逐字「one day of recovery is required for each time zone crossed」）`WebSearch 2026-10-16` —— ⚠ **口径订正见 §8.2** |

### 头条发现（本目录的 3 个「真缺口」）

1. **F4** —— Daanen 2017 **同一篇摘要**里的**回归系数**与**散文规则**互相矛盾 **11.97×**。
   要让散文规则成立需要 `tau = 21.2 d`，而 **F2 排除了它**（F4 的坏输入正是 `ha_tau_ind_d=21.2`）。
2. **F9** —— 高原增益比 **0.04105 vs 已发表 0.42**，而**结构地板** f(21)/f(28) ≥ 0.75 = **21/28**
   （剖面单调 ⇒ 比值不可能低于天数比）。两个阵营的量级差**不是**模型误差，是**量纲/口径**问题。
3. **F15** —— Levine 的经典小时剂量 **980 km·h** 落在 Bonato 带的 **578–687 之外**；
   要落进带需要 **8.26–9.81 h/day**，而那**低于**「live high」惯用的 **12 h/day**。

---

## 6. 三层面自检 —— 实测输出（⛔ 未核不写）

### 层 1：好参数 ⇒ 全绿

```
$ python -X utf8 run_environment.py
VOCAB n = 83 symbols in 8 groups | heat=22, altitude=16, cold=8, humidity=5, wind=5, terrain=8, air=10, travel=9 | kinds: CTRL=42 OBS=38 STATE=0 DERIV=3 | proxies=37
denominators: facts=19 (floor 19) laws=21 dose-responses=5 env-params=44 bad-input groups=19 noop-input groups=19 total bad inputs=49 total noop inputs=19

facts: 19/19 PASS (fail=0 skip=0 error=0)
operator laws: 21/21 PASS (fail=0)
operator laws rc = 0
$ echo $?
0
```

### 层 2：每条具名坏输入 ⇒ 必须变红

```
$ python -X utf8 run_environment.py --selftest
layer-1 rc = 0 (0 is required)
coverage gate
  facts                 : 19 (floor 19)
  fact ids              : 19 (must equal the registry count)
  EnvParams knobs       : 44 all touched by a bad input = True
  bad-input groups      : 19
  noop-input groups     : 19
  no problems
  [RED     ] F1 <- {'ha_hct_max_pct': 12.0} gave FAIL
  [RED     ] F10 <- {'alt_amp_s': 0.1} gave FAIL
  ... (49 条全部 RED) ...
  [RED     ] F5 <- {'ha_reacq_band_lo': 20.0, 'ha_reacq_band_hi': 25.0} gave FAIL
  [RED     ] F9 <- {'alt_profile_override': 'monotone'} gave FAIL
  19/19 facts pass the double-sided control
layer-2 problem count = 0, coverage rc = 0, control failures = 0
SELFTEST OK: every fact can go red, and the good suite stays green.
$ echo $?
0
```

### 层 3：无关扰动 ⇒ 必须**仍然绿**

```
$ python -X utf8 run_environment.py --meta
  [OK ] F1 <- {'ha_tc_setpoint_drop_c': 0.6}: stayed PASS; witness: changes F6.sim
  [OK ] F10 <- {'no2_slope_elite': 0.4}: stayed PASS; witness: changes F11.sim
  ... (19 条) ...
  [OK ] F9 <- {'minetti_intercept': 3.4}: stayed PASS; witness: changes F7.sim
META OK: every noop perturbation left its own fact green AND was shown to be real elsewhere.
$ echo $?
0
```

**第三个从句是关键**：光是「仍然绿」会被一个**什么都不动**的扰动**空洞地**满足
（准则 06：这个判据在什么输入下为假？答不出 ⇒ 可能恒真）。
故 `perturbation_real` 是一个**字段**：该扰动必须改变**别的**事实的 `sim`。

### 计数闸的**下界**（`FACTS_FLOOR = 19`）

`n/N` 里的 `N` 是**相对量**（`len(F.FACTS)`）⇒ 若某条事实被**静默**移出注册表，
会打成 `18/18 PASS` 而**仍然全绿**（本仓准则：一个数出来的闸必须同时断言**下界**）。
故 `check_coverage()` 断言 `len(F.FACTS) >= FACTS_FLOOR` 且 `len(F.FACT_ID) == len(F.FACTS)`，
违反即 **rc=2**（*没跑* 不是 *通过*）。

**范围边界（⛔ 别当大缺陷）**：构造失败会**抛** ⇒ 走 rc=2 ⇒ 本下界只覆盖
「**条件性静默移除**」这一种。喂靶实测（两层都喂过）：

```
$ # 已知好：不改注册表
facts : 19 (floor 19)   ...   no problems        -> rc = 0
$ # 已知坏：F.FACTS = F.FACTS[:-1]
facts : 18 (floor 19)
  - fact count 18 < floor 19 -> facts are being silently removed from the registry
  - FACT_ID has 19 entries but FACTS has 18 -> ...       -> rc = 2
$ # 坏样本走 --selftest 时不被降级
SELFTEST FAIL: coverage gate reported rc=2 ...           -> rc = 2 (⛔ 不是 1)
```

### 双向控制 = **字段，不是散文**

`bad_input_count` / `reddened_count` / `fail_count` / `noop_count` / `noop_green_count` /
`perturbation_real` / `witness`。一条事实过闸需三件同时成立：
① 能变红（≥1 红 **且** ≥1 强 FAIL —— ⛔ **构造器层 ERROR 不算「断言跑过了」**）
② 无关扰动下仍绿 ③ 该扰动**是真的**（改了别的事实的 `sim`）。

### 自证：闸真的会红（准则 10，实测）

**不是「看起来会红」，是喂了已知坏样本看它红：**

```
coverage 闸 → 第一次跑就红了（真抓到一个）:
  PROBLEMS (1):
    - EnvParams.ha_reacq_band_lo: no bad input touches this knob -> it is an unfalsifiable constant
  ⇒ 那条通道只有一个方向有样本；补上 {'ha_reacq_band_lo': 20.0, 'ha_reacq_band_hi': 25.0} 后转绿。

layer-3 闸 → 两个从句各喂一个已知坏 noop:
  (a) 拿 F1 的坏输入当 noop  ⇒ [BAD] F1 <- {...}: status=FAIL (green=False) ⇒ rc=1   ← green 从句会红
  (c) 拿未使用的旋钮 base.tau1 ⇒ [BAD] F1 <- {'base.tau1': 99.0}: status=PASS (green=True) real=False
                                ⇒ rc=1                                                ← real 从句会红
  恢复原状 ⇒ rc=0
```

---

## 7. 最小有效剂量（A2 的 4 条观测 ⇒ 42 条 CTRL 里可执行的几条）

`d_min` = **恰好 0** 的通道（在阈值以下**一点也没有**）：

| 干预 | 阈值 | 饱和 | 出处 |
|---|---|---|---|
| 热适应（天数） | 第 0 天起 | **6 天** | Karlsen 2015（LIT） |
| 热适应（单次时长） | **30 min** | 90 min | 30 是本模型 PRED；90 是 Gibson（LIT） |
| 冷暴露（天数） | 第 0 天起 | 7 天 | **两个都是 PRED** |
| 湿热桑拿（单次） | **25 min 处恰好 0** | 90 min | 地板是 PRED |
| WBGT（风险侧） | **27.8 degC 处恰好 0** | 35 degC | Cooper 2016（LIT） |

---

## 8. 未核 / 未取得 / 退役（⛔ 不许把「判不了」写成结论）

### 8.0 出处是怎么取得的（⛔ 别把「工具没通」写成「文献没有」）

两条通路，**都实测过**：

1. **Crossref / OpenAlex / PubMed E-utilities 直连**（HTTP JSON API，`api.crossref.org` 等）——
   **可用**。所有 DOI 是用这条通路**逐条解析过**的，不是猜的。
2. **内置 `WebSearch`** —— **可用**（`wigolo` 的**网络层**当时不通，与本包的出处**无关**；
   ⛔ 不因为它失败就把条目写成「未核」）。

⇒ §8.1 里每一条都标了**是哪条通路取的**、以及**跑的 query**。⛔ 一条都**没有编**。

### 8.1 已取得（原先标「未取得」，本轮补上）

| 项 | 现在的一手出处（`WebSearch 2026-10-16`） |
|---|---|
| **WBGT 阈值** | **Cooper 2016 逐字确认**：「The risk of EHI increased substantially when the WBGT was **82.0 degF (27.8 degC)** or greater」· 且风险在 preseason **前 14 天**最高 ⇒ `wbgt_ehi.d_min = 27.8` **坐实为 LIT** |
| **热适应天数/单次时长/环境** | 共识 **7–14 天**（约 75–80 pct 的适应在**前 4–7 天**到）；**6–10 天**接近完成心血管适应（Racinais 2015 BJSM 49(18):1164-1173）；单次 **60–90 min**；环境 **32–40 degC**，具体协议 40 degC/20 pct RH、40 degC/40 pct RH、35 degC/60 pct RH ⇒ 与 `ha_days.d_sat=6`、`ha_sess_min.d_sat=90` 一致 |
| **Karlsen 2015** | **全文确认**：9 名训练有素自行车手、2 周（34±3 degC、18±5 pct RH）、第 1/6/13 天测；「resting hematocrit decreased (**−5.6 ± 5.4 pct**)」且「**no further changes** during the remaining period」⇒ F1/F2 的输入坐实 |
| **F3 的衰减率** | 佐证：Daanen/Racinais/Périard 2018 meta 分析（约 **35 pct** 心率适应、30 pct 出汗率、36 pct 核心温度在 HA 后 2 周内丢失 ≈ **2.5 pct/天**），引于 Racinais 2020 BJSM 54(16):945 ⇒ 与 2.3/2.6 pct/天 同量级 |
| **桑拿 30 min 地板** | **Stanley 2015 Eur J Appl Physiol**：主流方案 = **运动后即刻 30 min 桑拿 87 degC / 11 pct RH**，血浆容量峰值扩张（**+17.8 pct**）**仅 4 次暴露**后出现 ⇒ `ha_sess_min.d_min = 30` **由 PRED 升级为 LIT**（⚠ 作用域：它锚的是**运动后桑拿路径**的下界；把它当**通用**热暴露地板是**本模型的推广**，已在 `thr_src` 里逐字写明） |
| **高原小时数** | **Wilber 2007**（IJSPP 2(3):223）：真实海拔 **2000–2500 m ≥4 周 ≥22 h/day**；模拟海拔 **12–16 h/day** 但需 **2500–3000 m** · **CASEM 共识**：**≥14–16 h/day @ 2500 或 3000 m ≥4 周** · **Gore/Ashenden**（J Appl Physiol 2015 viewpoint「Time for a new metric for hypoxic dose?」）：**km·h 这个度量本身的出处**，含「3 h/day × 5 day/wk × 4 周 @ 4500–5000 m（≈**270 km·h**）**不足以**提高血红蛋白量」与「**2 周连续 2500 m ≈ 3 周 LHTL 3000 m**（小时数匹配时）」⇒ F15 的量纲与 F9 的「2 周 vs 4 周」对照**都有出处** |
| **旅行** | 定量**重同步**启发式**确实存在**且被广泛引用：**每跨一个时区约需 1 天恢复**（Travel Medicine ch.42；Borden Institute *Military Preventive Medicine* ch.15，逐字「one day of recovery is required for each time zone crossed」），且**向东比向西慢**（内源周期 >24 h）。⇒ 见 8.2 的**口径订正** |

### 8.2 口径订正（我自己上一版写宽了）

| 项 | 订正 |
|---|---|
| **F19「旅行没有定量的剂量-响应」** | ⚠ **上一版这句话写宽了**。缺的是**成绩**剂量-响应；**存在**一条被广泛引用的**昼夜节律重同步**启发式（≈**1 天/时区**，东西不对称）。它是一条**相位移动速率**，⛔ 不是对比赛成绩的剂量-响应，也**没有拟合到本模型预测的任何结果** ⇒ 仍**不加** TRAVEL 通道。已把这段话**逐字写进 F19 的 `detail`**，免得这个事实被读成「关于旅行一无所知」。F19 的**断言本身没变**（仍 PASS） |
| **`cold_days.d_sat = 7`** | ⚠ **取得的是反证，不是支持**。8 天 × 2 h/day **冷空气 8 degC** 方案对军人外周反应（皮温、血流、手部操作）**无显著改善**（*Am J Physiol Regul Integr Comp Physiol* 2025 `doi:10.1152/ajpregu.00076.2025`）；综述称**没有单一标准时长**，经典 habituaion 表跨 **11–31 天**，热**感觉**在 1–3 次内习惯化而代谢/交感反应需约 **5–10 天**，且短期重复暴露**不能可靠改善 CIVD**。⇒ 7 d 落在旧 habituaion 区块的散布内，但作为「外周适应完成日」**被反证**。**保留为声明的 PRED，并把反证源逐字写进 `sat_src`**（⛔ 不是删掉反证让它好看） |

### 8.3 仍未取得 / 仍需警惕

| 项 | 状态 |
|---|---|
| Minetti 2002 的**系数** | ⚠ **只从摘要读到**，⛔ 未读全文。系数是二手转录 ⇒ 4 个已发表点的复现**降低但不能消除**这个风险 |
| F6 的定量漂移锚 | ⚠ **仍未取得，且这是查证后才敢说的**：2026-10-16 专门检索「heat acclimation cardiac drift percentage」，共识只给**方向**（心率「decreases with acclimation」）与 6–10 天接近完成心血管适应，⛔ **不给固定负荷下的漂移降幅**。⇒ 45 pct / 4.95 bpm **保持 PRED**，靠双向区间夹住 |
| 1 pct 分辨率地板（F2） | ⚠ **本模型的 PRED**，⛔ 不是文献值 |
| WBGT 通道的**饱和点** 35 degC（`wbgt_ehi.d_sat`） | ⚠ **本模型的 PRED**（Cooper 只给阈值 27.8，不给饱和） |
| `alt_h_day_assumed = 14.0` | ⚠ **本模型假定**，用来说明 F15 的 980 km·h 怎么算出来；坏输入 `alt_h_day_assumed=8.0` 让 F15 变红 |
| F16 的 `wc_calibration_offset_c` | 默认 0.0 ⇒ 「模型复现官方图」而**不是**「模型**是**官方图」。**校准旋钮不是断言**；坏输入 `=5.0` 让 F16 变红 |
| F4 的散文规则 | ⚠ 它是 Daanen 2017 摘要里的**一句话**，⛔ 不是本目录的断言。本目录断言的是**两者不一致**这件事本身 |

### 每条事实自带退役条件（`self_retires_when`）

例如 F2「一个源报告了第 6→13 天可量化的变化且超过 1 pct」· F4「该源的回归系数与散文规则
被其中之一的修订所调和」· F9「两个阵营在同一项研究里以匹配的海拔被比较」·
F19「一个源把某个旅行量**拟合到**成绩或重同步结果上，从而可以加一条 TRAVEL 通道」。

---

## 9. 文件清单

| 文件 | 内容 |
|---|---|
| `README.md` | 本文件：名字普查 / 接口 / 剂量核 / 算子律 / 事实表 / 实测输出 / 未核 |
| `model_environment.py` | `ENVIRONMENT_VOCAB`(83) · `EnvDoseResponse`(5) · `EnvParams`(44) · 算子（热/高原/冷/湿/风/地形/空气/旅行）· `check_operator_laws()`(21) |
| `facts_environment.py` | `FACTS`(19) · `BAD_INPUTS`(49 条) · `NOOP_INPUTS`(19 条) · `apply_override`（未知字段 **raise**，⛔ 不静默忽略）· `control_audit` |
| `run_environment.py` | `run_laws` / `run_suite` / `check_coverage` / `selftest` / `meta_selftest` / `main`；rc 0/1/2 |

**rc 语义**：`0` 全 PASS 且无 SKIP/ERROR 且律全成立且双向控制全过 ·
`1` ≥1 FAIL 或律 FAIL 或控制失败 · `2` ≥1 SKIP/ERROR 或自检契约被违反（⚠「没跑」**不是**「通过」）。

**运行**：

```bash
python -X utf8 run_environment.py              # 全跑（打印分母）
python -X utf8 run_environment.py --laws       # 21 条算子律
python -X utf8 run_environment.py --coverage   # 形状闸
python -X utf8 run_environment.py --selftest   # 层 2
python -X utf8 run_environment.py --meta       # 层 3
```

**只读复用**：`import model as M` 指向 `docs/marathon/sim/model.py`（A3）。⛔ 本目录不复制 A3 方程。
