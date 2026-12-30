# D4 · 生物力学 / 步态面（`docs/marathon/ext/biomechanics/`）

> 建目录时刻：**2026-10-16 13:41**（从 `date` 读，⛔ 非手写）。
> 归属：本目录 = D4 的**唯一**写入面。⛔ 本目录**没有**改动 `docs/marathon/sim/**`（属 A3）、
> ⛔ 没有改动 A2 / A4 / A5 / `ext/recovery/**`（别人的域）。
> 模板：`docs/marathon/ext/recovery/`（同形：README + model + facts + run）。

## 0. 这一份在做什么

A2 的**表二·控制量**里，跑步技术相关的干预是**空的**：
`CAD`（步频）与 `GCT`（触地时间）都住在**表三·观测**（代理量），
而 `A2-ontology-units.md:144` 给控制量的判据是「**教练/运动员能在事前下决定的量**」——
按那条判据，步频目标与落地方式是**控制量**，不是观测量。本目录补的是**控制侧**。

每条干预写成作用在 A3 状态上的一个算子：

> `x_t = F(x_{t-1}, w_t; θ)`， 然后 `w_t = g(轨迹, θ)` —— 缺口在 **g** 上，⛔ 不在 F 上。

**只 import、只读复用** A3 的 `sim/model.py`（`M.Params` / `M.damage_series` / `M.synthetic_history`），
⛔ 本目录**不复制** A3 的方程；复用面由算子律 **L11** 逐位钉住（见 §7）。

**硬约束（逐字遵守）**：⛔ 不改 A2/A4/A5 或别人的目录 · ⛔ 不新增守卫/钩子/告警 ·
代码纯 ASCII · ⛔ 无控制字节 · 跑完**实测**贴 rc 与 PASS/FAIL。

**交付 4 件**（逐字对应交付要求，改动记录见 §7 末）：

| 件 | 交付要求 | 落点 |
|---|---|---|
| `README.md` | VOCAB 带 n/组数 + 一手出处 | §1（58 条 / 8 组）· §4（每条一手出处） |
| `model_biomechanics.py` | CTRL/OBS 注册表 + `err_mode` + **算子律逐条会红** | §2 注册表 · §7「算子律层也要逐条会红」 |
| `facts_biomechanics.py` | 每条带 一手出处 · 容差 · **具名坏输入** | §4.1 + §7 负控表 |
| `run_biomechanics.py` | 打印分母 + `--selftest` 喂已知坏样本证明会红 | §7（分母逐处打出，实测 5 个模式全 rc=0） |

---

## 1. 名字普查（准则 24：进任何域之前先**列出它的名字**）

`BIOMECH_VOCAB` = **58** 条 / **8** 组。⛔ 这张表是**先列出来的清单**，⛔ 不是 grep 搜出来的
（grep 只在你猜对了词时有效；搜不到会被读成「不存在」）。

- `kind` 三值：**`CTRL` 控制量 15** · **`OBS` 观测量 29**（其中**全部 29 条是代理量**） · `DERIV` 派生量 14。
- `prov` 四值（一次运行实测）：`LIT=39` · `PROTO=7` · `PRED=6` · `ASSUME=6`。
- 组（8/8，`VOCAB_REQUIRED_GROUPS` 全覆盖）：`spatiotemporal=10` · `impulse=12` · `spring-mass=3` ·
  `proximal=7` · `upper-limb=5` · `joint-load=7` · `retraining=7` · `outcome=7`。
- **`proxy_of` 非空 ⇒ 它是代理量，必须给 `err_mode`**（说明它往哪个方向骗你）。
  实测：`proxies_missing_err_mode() == []`，分母 = **29** 条代理量。

**15 条控制量**（`sym` → 中文名 · 单位 · 出处等级）：

⚠ 下表「备注」里的每一个出处标签（`Petri 2026` / `Figueiredo 2025` / `Chan 2017` / `PeerJ 2020` …）
都在 **§8.1** 有**完整书目（作者/期刊/年卷页/PMID）+ `WebSearch 2026-10-16` 标记**，⛔ 本表不重复。

| sym | 中文 | 单位 | prov | 备注 |
|---|---|---|---|---|
| `CAD_tgt` | 目标步频 | steps/min | PROTO | 文献处方 5–10%（Petri 2026 / Figueiredo 2025） |
| `cad_delta_tgt` | 步频改变幅度 | % | PROTO | 同上；⛔ 不是「阈值」 |
| `SL_tgt` | 目标步长 | m/stride | ASSUME | 与 `CAD_tgt` 在定速下是**同一个自由度**（L3） |
| `FSA_tgt` | 目标着地角 | deg | ASSUME | 符号约定**不通用**（L14） |
| `CPD_tgt` | 目标骨盆下沉 | deg | PROTO | 唯一有**真斜率**的通道（OR/deg） |
| `TL_tgt` | 目标躯干前倾 | deg | ASSUME | ⛔ **符号未定** ⇒ 不作推荐（B12） |
| `AS_tgt` | 目标摆臂幅度 | deg | ASSUME | ⛔ 无一手效应量 ⇒ 只声明、不承重（B16） |
| `SW_tgt` | 目标步宽 | cm | ASSUME | ⛔ 同上（B16） |
| `RETRAIN_proto` | 再训练方案 | - | PROTO | 12 周（PeerJ 2020）= **方案参数**，⛔ 不是饱和点 |
| `T_retrain` | 训练时长 | week | PROTO | 同上 |
| `n_retrain` | 每周次数 | 1/week | PROTO | 同上 |
| `fb_mode` | 反馈方式 | - | LIT | Chan 2017 实时视觉反馈 |
| `fb_fade` | 反馈消退 | - | PROTO | ⛔ 消退**时刻**不是一手 → PRED 侧的保留衰减 |
| `cue_type` | 提示语类型 | - | LIT | PeerJ 2020 |
| `v_ref` | 参考配速 | m/min | ASSUME | 253 m/min ≈ 4.22 m/s |

**观测量的代理性质（本表列 7 组；运行期实测 8 组 —— 多 `retraining`，且运行期 8/8 组都带 ≥1 条代理）**（`err_mode` 逐条写在 `model_biomechanics.VOCAB_BY_SYM` 里，⛔ 不在此抄一遍）：
`spatiotemporal`（CAD/GCT/DF —— 装置阈值 + 与速度共线）· `impulse`（VIP/VALR/VILR/v_z_td）·
`spring-mass`（K_leg/K_vert 大半是 GCT 的**重新表述**，Morin 2007）· `proximal`（CPD/TL/hip_add）·
`joint-load`（PF/ATF 是**模型估计**）· `upper-limb`（AS/SW，无一手效应量）· `outcome`（RE/LEc/RRI/VALR_thr）。

---

## 2. 算子（⛔ 不是形容词，是方程或单调性约束）

三族，全部由 `check_operator_laws` 逐条钉住（15 条，实测 15/15 PASS）：

**Ω_CAD（步频算子）** —— 参考点定速 `v_ref`，唯一自由输入是相对步频改变 `δ`：

- `v = CAD × Lstep`（恒等式 L1）；`SL = 2·Lstep`；`Lstep` 随 `CAD` **严格递减**。
- `DF = GCT × CAD / 120`（恒等式 L2），且每个剂量下 `DF ∈ (0, 0.5)`（否则那不是跑）。
- **冗余约束（L3，A2:260-261 的直接编码）**：`GCT` 是**派生**量，⛔ 不是自由回归元。
  实测 `free_inputs == ('CAD',)`，`(Lstep, GCT)` 对 `(CAD, GCT-自由)` 的归一化 Jacobian
  `[[-1,0],[-1,0]]`，**秩 = 1**。⇒ **`CAD` 与 `GCT` 不许同时进任何回归**。
- 冲量约束（L4）：半正弦力曲线积分 = 体重 × 步周期（实测 max |误差| = 3.808e-10），
  ⇒ `F_act = π/(4·DF)`，**与速度无关**（实测任何速度下 2.1817 BW）。
- 每步载荷率 `VALR(δ)` 严格递减且**有下界**（L5），下界是**派生**的（⛔ 不是自由常数）：
  `floor = π/(4·DF0) / min_rise_s`，实测 62.333 BW/s。
- ⭐ **每公里累积暴露 `E_km = VALR × 步数/km` 不是单调的**，有内点极小（L6，见 §6）。

**Ω_FS（落地算子）** —— 落地方式改变时：

- 膝通道下降、跟腱通道上升**由同一个操作引起**（Kulmala 2013）：实测 `pf_rel = -15.7%`、
  `atf_rel = +23.5%`，交换比 1.50。
- ⇒ **单个标量裁决不存在**：符号在 `w_atf/w_knee = 0.667` 处翻转（L7）。
- 每英里跟腱通道 = 每步通道 × steps/mile，⛔ 无独立旋钮（L8）。

**Ω_RT（再训练算子）** —— 剂量 `d` 只改 `DoseResponse` 的参数：

- **分段线性**（⛔ 不是 sigmoid —— sigmoid **没有真阈值**）：`e(d)=0 (d≤d_min)`、
  线性中段、`e(d)=e_max (d≥d_sat)`；单调、有界、两端点恒等式（L9）。
- 反馈停止后**指数衰减**，且**伤病通道必须读保留后的值**（L10，⛔ 不读方案末值）。

---

## 3. 最小有效剂量（这一节直接对应「缺口在 g 上」）

### 3.1 形状：分段线性，三条来源分开记

| 量 | 值 | 来源等级 | 说明 |
|---|---|---|---|
| `retrain_weeks.d_min` | 0.0 周 | **PRED** | ⛔ 本轮**没有**取到一手最小有效剂量 |
| `retrain_weeks.d_sat` | 12.0 周 | **PROTO** | ⛔ 这是 PeerJ 2020 的**方案时长**，⛔ **不是饱和点** |
| `retrain_cadence.d_sat` | 7.5% | **PROTO** | 文献处方的 5–10% 上界 |
| `retention_tau_wk` | 12.0 周 | **PRED** | ⛔ 一手「反馈消退后效应怎么掉」没取到 |

⭐ 三值口径（`LIT` 一手值 / `PROTO` **方案参数**——⛔ 明示它**不是**阈值或饱和点 / `PRED` 模型自己的）
是本目录对 `ext/recovery` 的**一处加严**：把「研究里出现过的一个数」和「研究声称的阈值」分开，
⛔ 不许把前者写成后者。

### 3.2 ⭐ 本轮**实测到的**剂量-响应矛盾（B14）

模型这条**线性**剂量-响应把 Chan 2017 的 2 周方案只算成目标的 **16.7%**，
而那 2 周方案**实测**产生了大效应（Cohen's d > 0.99）：

```
achieved(2wk)=0.166667 achieved(12wk)=1.000000 d_min=0.0 d_sat=12.0 sat_prov=PROTO
```

（以上为 B14 那行 `sim=` 的**逐字**片段，⛔ 不是另写的概括）

⇒ 线性剂量-响应**与那项 RCT 不相容**。缺口被**量化**在此，⛔ 不是藏起来。

### 3.3 ⭐ 保留衰减与 RCT 的第二次矛盾（B15）

```
retention(52wk)=0.013124 retained_effect(2wk protocol, 52wk)=0.002187 tau=12.0
```

（同上：B15 那行 `sim=` 的逐字片段）

若伤病收益来自力学，52 周时力学只剩 **0.22%**，收益应当同时消失；而 RCT 在第 12 个月
仍测到 **62%** 的伤病下降。⇒ **留下来维持疗效的不是力学**。这是本面**第二条**与一手证据矛盾的地方。

---

## 4. 事实表（**17** 条 —— 条数取自运行期 `len(facts_biomechanics.FACTS)`；每条都齐三样：**定量容差**（逐条见下表「容差」列）· 一手出处（DOI）· **具名坏输入**（`BAD_INPUTS` = 一条 fact 一个键，共 17））

| id | tier | 一句话 | 容差 | 一手出处（DOI） |
|---|---|---|---|---|
| B1 | REPRO | +7.5% 步频下落地竖直速度 **-6.98%**（无拟合参数） | ±1.0 pp | PeerJ 2020 `10.7717/peerj.9813` |
| B2 | REPRO | +7.5% 步频下肢刚度 **+10.57%**（用 **Farley 自己的**指数） | ±2.5 pp | `10.1016/0021-9290(95)00029-1` × PeerJ |
| B3 | LIMIT | 四个一手量要求**四个不同的** DF 指数（极差 0.4006） | 极差>0.10 且两条无参路线差>0.05 | Farley × PeerJ |
| B4 | LIMIT | **同一项研究**自己的速度与位移改变要求**不同指数**（符号在 DF0∈{0.30,0.36,0.42} 下稳定） | 每个 DF0 下 `exc<vz` 且差>0.05 | PeerJ 2020 |
| B5 | PRED | 每公里暴露**非单调**，内点最优 **δ\*=+15.76%** | 0.10≤δ\*≤0.25 且 E(δ\*)<E(0) | 模型自预测 |
| B6 | PRED | 从该基线越过 Davis **66 BW/s** 需 **+25.1%** 步频 ≫ 处方带 5–10% | 0.15≤δ_cross≤0.35 | Davis `10.1136/bjsports-2015-094579` |
| B7 | CONFORM | 落地方式**没有**标量裁决，符号在权重比 **0.667** 处翻转 | `pf<0<atf`，0.1<翻转比<10，两裁决不同号 | Kulmala `10.1249/mss.0b013e31829efcf7` |
| B8 | CONFORM | Almonroeder 两个数隐含每步跟腱冲量 **0.271 BW·s** | 落在 [0.15, 0.45] | `10.1007/s10439-013-0819-1` |
| B9 | CONFORM | 参考配置自洽：Lstep 1.406 m · DF 0.360 · `F_act`=2.182 BW > VIP 1.86 · 单自由输入 · 标 RFS | 五个子句全过 | PeerJ × Bovalino `10.1186/s40798-021-00369-9` × Altman&Davis |
| B10 | LIMIT | 步频算子**没有**通往着地角的通道（差 4.53 deg） | 2.0 < 差 < 6.0 deg | PeerJ 2020（步频干预改变了**着地角**） |
| B11 | LIMIT | 唯一的一手「载荷率→伤病」桥（66 BW/s 阈值）在 RCT 队列里**预测零改变**，62% 无法解释 | 两值都在阈值之上 且 模型**拒绝**给斜率 | Davis × Chan `10.1177/0363546517736277` |
| B12 | LIMIT | 躯干前倾**符号未定** ⇒ 模型输出 0（不作推荐） | sign == 0 | Bramah `10.1177/0363546518793657` × Folland `10.1249/mss.0000000000001245` |
| B13 | PRED | 骨盆下沉减 3° ⇒ 伤病几率 ×**0.171** | 0.05≤OR≤0.25 且对度数单调 | Bramah 2018（**真斜率** OR/deg） |
| B14 | LIMIT | 线性剂量-响应只给 Chan 2 周方案 **16.7%** 的目标 | 0.05≤a(2wk)≤0.25 且 a(12wk)≥0.95 | Chan 2017（d>0.99）× PeerJ 2020 |
| B15 | LIMIT | 52 周保留效应 **0.0022**，而 RCT 的疗效仍在 | 0.001≤保留≤0.05 | Chan 2017（12 个月仍有 62%） |
| B16 | LIMIT | 无一手效应量的控制量**被声明并标记**，⛔ 不静默使用 | 恰为 `{AS_tgt,SW_tgt}` / `{TL_tgt}`，且 `control_effect_size` 返回 `None` | Moore `10.1007/s40279-016-0474-4` |
| B17 | LIMIT | 生物力学→A3 损伤**接线了但零信号**（默认容量下两种步频下损伤恒为 0，而暴露因子差 9.3%） | 默认容量下恒零 + 因子差≥5% + 容量低于最大日一半时显著更低 | A3 `sim/model.py`（只读） |

⚠ 上表每一行的 DOI 在 **§8.1** 都有**完整书目（作者/期刊/年卷页/PMID）+ `WebSearch 2026-10-16` 复核标记**
（**16/16** 书目字段确认；其中 **1 条**引句未重现、**1 条**措辞不同 ⇒ 已按**未核**标出）。

**tier 计数（实测打印）**：`REPRO=2 CONFORM=3 PRED=3 LIMIT=9`，分母 = 17。
**CALIB = 0**，且这是**故意的**：VALR 曲线是通过**单一** PeerJ 锚点标定的，
在锚点本身写一条事实 = **恒真**，所以本包**不写**（写在 `model` 里、标成 CALIBRATION）。

### 4.1 每条事实的三件套（⛔ 都在文件里，不在此抄）

- `BAD_INPUTS`：**每条的具名坏输入**（实测共 **40** 次注入，全部变红），见 `facts_biomechanics.py`。
- `NOOP_INPUTS`：每条一个**无关扰动**（必须**保持绿**）。
- `self_retires_when`：**这条限制在什么观察下退役**（⛔ 「永久性缺陷」不是一个状态）。

---

## 5. 模型预测 vs 文献值：**在数据结构上分开**，⛔ 不是靠散文标注

- `anthropic` 侧一律 **`PUB_*` 常量块**（`PUBLISHED EXPECTATIONS`），**坏输入只许改模型输入**，
  ⛔ **不许**碰 `PUB_*` —— 否则红是**制造**出来的（这条写在文件注释里）。
- `FactResult` 把 `sim` / `published` / `tol` / `source(tier)` / `detail` **分成字段**，
  一条事实**不可能**把模型输出与文献值混在一段散文里。
- 相关一手句一律**逐字**进 `ANCHOR_SRC`（模型侧）与 `source=`（事实侧），⛔ 不是我的概括。

---

## 6. ⭐⭐ 两条头条发现

### 6.1 四个一手量要求**四个互相矛盾的** DF 指数（B3/B4 + L15）

```
farley=+0.305500, peerj_k=+0.189717, peerj_vz=+0.038790, peerj_exc=-0.095099; spread=0.400599; indep_gap=0.115783
```

（同上：B3 那行 `sim=` 的逐字片段）

其中 `farley` 与 `peerj_k` 两条路线**都不依赖任何假定参数**（无需假定 DF），它们仍差 **0.1158**。
更狠的是 **B4**：PeerJ **同一项研究、同一次测量**报出的落地竖直速度与竖直位移，
按弹道关系（位移 = 速度的**平方**）**过度决定**同一个指数，而它们给出的指数**一正一负**，
且这个不一致的**符号**在 DF0 ∈ {0.30, 0.36, 0.42} 下都稳定。

⇒ 「弹簧-质量 + 弹道」这一套描述**不可能同时满足**这四个一手数；
至少有一个测量或一条结构假设是错的，而**只有这几个量时无法判断是哪一个**。
⇒ 这**不是**「数据不足」，是**一手数据之间互相矛盾**（⛔ 两者必须分开记）。

### 6.2 「代理 → 伤病结局」这条链：不只是缺，而是**与干预证据相冲突**（B11/B14/B15/B17）

A2:260 记的缺口是**代理量 → 伤病结局**没有连接。本面把它量成三条**独立**的矛盾：

1. **阈值通道（B11）**：Davis 的 **66 BW/s** 是本面唯一的「载荷率→伤病」一手桥，而它是**阈值**、⛔ 不是斜率。
   PeerJ 队列的**基线 91.59** 与**再训练后 77.31** **都在这条阈值之上**
   ⇒ 模型预测「风险分类**零改变**」，而 Chan 2017 的 RCT 实测 **62%** 下降。
   ⭐ 模型**拒绝**去造一条 (odds per BW/s) 的斜率（`valr_odds_ratio_slope` 抛 `NotImplementedError`）。
2. **剂量-响应通道（B14/B15）**：线性剂量-响应把 2 周方案算成 16.7%（实测 d>0.99）；
   52 周保留效应 0.22%，而 RCT 在 12 个月仍测到疗效。
3. **接线通道（B17）**：把生物力学暴露因子喂给 A3 的损伤模型，**跑得通、有数**，
   但在 A3 默认容量（100 AU）下**每一个训练日都在阈值之下** ⇒ 两种步频下损伤**恒为 0**，
   而暴露因子差 **9.3%**。**接线 ≠ 生效**；这条通道**一旦容量低于最大日（14 AU）就开始传信号**
   （实测：cap=14.0 仍恒 0/PASS，cap=13.5 起 `zero_ref=False`/FAIL），压到**一半**（cap=7）时两条步频的终值相差 **0.4639**。
   ⛔ 上一版这里写「只在容量被压到最大日的一半以下时才开始传信号」是**把「一半」当成了边界**，与实测不符。

⇒ 结论（**措辞强度 = 证据强度**）：**「云梯式代理 → 伤病」这条链，就一手数据而言，不只是缺，
它指向的方向与干预证据相反**；本面因此**不**给任何「降低载荷率就一定降伤病」的建议。

---

## 7. 可跑的判据（交付要求：一条命令 + 期望输出 + 实跑输出）

### 命令

```bash
python -X utf8 docs/marathon/ext/biomechanics/run_biomechanics.py            # 名字普查 + 17 facts + 15 laws
python -X utf8 docs/marathon/ext/biomechanics/run_biomechanics.py --selftest # 每条的具名坏输入（必须变红）—— ⭐ 两层：facts + 算子律
python -X utf8 docs/marathon/ext/biomechanics/run_biomechanics.py --meta     # 无关扰动（必须保持绿）
python -X utf8 docs/marathon/ext/biomechanics/run_biomechanics.py --laws      # 只跑算子律
python -X utf8 docs/marathon/ext/biomechanics/run_biomechanics.py --lawselftest # 只喂算子律的具名坏输入（L1..L15 逐条必须变红）
```

### 退出码语义（与 A3 `sim/run_all.py` 及 `ext/recovery` 同形）

- `0`：每条 fact `PASS`、无 `SKIP/ERROR`、所有算子律成立、**每条的三个负控条件全过**，
  且**每条算子律都能被自己的具名坏输入弄红**；
- `1`：至少一条 fact `FAIL`（或其算子律 `FAIL`），或某条的**双向负控**没过；
- `2`：至少一条 `SKIP/ERROR`（**「没跑」⛔ 不等于「通过」**）或自检契约被违反
  —— 含「某条算子律没有具名坏输入 / 坏输入指向不存在的名字」两种情况。
- ⭐ `--selftest` 现在**同时**跑两层（facts 层 + 算子律层），rc 取两者较差的那个：
  实测「把 L7 的坏输入删掉」⇒ `--selftest` **rc=2**（⛔ 不是只跑 facts 那半）。

### 实跑输出（2026-10-16 13:55 实跑，逐字；`rc=0`）

五个模式的实测 rc（同一次会话，逐条命令）：`<main>` 0 · `--selftest` 0 · `--meta` 0 ·
`--laws` 0 · `--lawselftest` 0。

```
==============================================================================
VOCABULARY -- D4 biomechanics / gait (the name census)
==============================================================================
  total symbols      : 58
  by kind            : CTRL=15 DERIV=14 OBS=29
  by provenance      : ASSUME=6 LIT=39 PRED=6 PROTO=7
  by group (8/8 required groups): impulse=12 joint-load=7 outcome=7 proximal=7 retraining=7 spatiotemporal=10 spring-mass=3 upper-limb=5
  controls (CTRL)    : 15 -> CAD_tgt,SL_tgt,cad_delta_tgt,FSA_tgt,CPD_tgt,TL_tgt,AS_tgt,SW_tgt,RETRAIN_proto,T_retrain,n_retrain,fb_mode,fb_fade,cue_type,v_ref
  observations (OBS) : 29 (of which proxies: 29)
  proxies missing err_mode: [] (denominator 29 proxies)
  controls with NO first-hand effect size: ['AS_tgt', 'SW_tgt'] of 15
  controls with NO determined sign        : ['TL_tgt'] of 15
  missing required groups (must be [])    : []
  free inputs at the reference point      : ('CAD',)
==============================================================================
MARATHON D4 BIOMECHANICS / GAIT -- fact reproduction [full run]
==============================================================================
params: v_ref=253 m/min cad0=180 gct0=0.240 s DF0=0.3600 df_exp=0.0 p_stiff=1.3890 floor=62.333 BW/s valr0=91.59 au_per_km=1.0
        (A3 read-only: tau1=42.0 tau2=12.0 store=450.0g dmg_k=0.02 cap=100.0)
```

（17 条事实逐条打印 `sim=/published=/tol=` + `source(tier)` + `detail` + `self_retires_when` + `ctl`，
此处只摘两条头条：）

```
[PASS ] B11 the only first-hand loading-rate -> injury bridge (a 66 BW/s threshold) predicts NO reclassification in the cohort where an RCT halved injuries: sim=thr=66.0 BW/s flag(91.59)=True flag(77.31)=True slope_refused=True unaccounted_injury_reduction=0.620000 published=Chan's hazard ratio = 0.38 (a 62% lower injury risk in the retrained group) tol=flag at both values = True (no reclassification) and the slope must be refused
[PASS ] B17 the biomechanics -> A3 damage hand-off is wired, but at A3's default capacity it carries ZERO signal (wiring != effect): sim=factor(0)=1.000000 factor(+7.5%)=0.907394 rel_gap=0.092606 max_au=14.0 cap=100.0 damage_identically_zero=True damage_delta_at_cap7=0.463887 published=no published value (PRED): the channel is a modelling choice, disclosed
```

```
------------------------------------------------------------------------------
15/15 laws PASS   (denominator = 15 laws ; floor 15)
------------------------------------------------------------------------------
CONTROL TABLE -- each fact's double-sided negative control (FIELDS)
  id   bad red FAIL noop green reddened noop_ok pert_real  witness
  B1     2   2    2    1     1     True    True      True  B2,B3
  B2     2   2    2    1     1     True    True      True  B1
  B3     1   1    1    1     1     True    True      True  B5,B6
  B4     1   1    1    1     1     True    True      True  B13,B16
  B5     4   4    3    1     1     True    True      True  B2,B3
  B6     3   3    3    1     1     True    True      True  B13,B16
  B7     2   2    2    1     1     True    True      True  B13,B16
  B8     2   2    2    1     1     True    True      True  B12
  B9     9   9    8    1     1     True    True      True  B17,B5,B6
  B10    2   2    2    1     1     True    True      True  B13,B16
  B11    2   2    2    1     1     True    True      True  B2,B3
  B12    1   1    1    1     1     True    True      True  B13,B16
  B13    2   2    2    1     1     True    True      True  B12
  B14    2   2    2    1     1     True    True      True  B15
  B15    2   2    2    1     1     True    True      True  B14
  B16    1   1    1    1     1     True    True      True  B13
  B17    2   2    2    1     1     True    True      True  B13,B16
  facts passing all three conditions: 17/17  (not passing = [])
  legend: 'reddened=False' in this column = NOT a pass (a criterion that cannot go red has no discriminating power).  This line is a LEGEND, not a verdict; the verdict is the 'facts PASS' line below.
------------------------------------------------------------------------------
17/17 facts PASS   (fail=0 skip=0 error=0)   [denominator = 17 facts ; floor 17]
  by tier: CONFORM=3 LIMIT=9 PRED=3 REPRO=2
operator laws rc=0
==============================================================================
```

```
  control rc=0 (expect 0) ; coverage rc=0 (expect 0)
  SELFTEST: OK -- all 17 facts pass the DOUBLE-SIDED control (each reddens under its named bad input, stays green under an irrelevant perturbation, and that perturbation demonstrably moved another fact).
```

```
  META-SELFTEST: OK -- all 17/17 facts have >= 1 irrelevant perturbation, all stay PASS, and every perturbation really moved at least one OTHER fact => layer 2's red is input-driven, not printed.
```

### ⚠ 红有两种形态，强度**不同**，必须分开读（本轮实测逐条计数）

```
#   status=FAIL  = 喂进去的输入【结构合法】，而【被断言的那条命题】不成立   ⇒ 强证据
#   status=ERROR = 喂进去的输入【违反构造函数自己的不变量】（如无腾空相 / floor≥锚点），
#                  于是在【构造层】抛异常 ⇒ ⛔ 它证明的是【校验器在工作】，⛔ 不是【断言会红】
# 逐条计数（读上面同一次运行的 --selftest 输出，⛔ 非另写尺子）：
#   40 次注入 = FAIL 38 + ERROR 2
#     ERROR 两条（都在【构造层】被模型自己的不变量拦下，⛔ 与断言无关）：
#       B5{valr_floor_bw_s:0.0} -> ValueError('calib_exponent: need 0 < floor(0.0) < ...')
#       B9{gct0_s:0.40}         -> ValueError('kinematics: no flight phase ...')
#   ⇒ 无 FAIL 的 fact：无 —— 逐条计数（B1..B17 的 FAIL 数 ≥1，实测 17/17）：
#       B1 2/2 · B2 2/2 · B3 1/1 · B4 1/1 · B5 3/4 · B6 3/3 · B7 2/2 · B8 2/2 · B9 8/9 ·
#       B10 2/2 · B11 2/2 · B12 1/1 · B13 2/2 · B14 2/2 · B15 2/2 · B16 1/1 · B17 2/2
#     即没有哪条 fact 只靠 ERROR 变红（control_audit 的 reddened 要求 FAIL≥1）
```

### ⭐ 三层自检 + 每条的**双向**负控（准则 10 的「负控的负控」）

- 第 1 层 `control`：好参数 ⇒ 全绿（证它**能**绿）—— 实测 rc=0；
- 第 2 层 `--selftest`：每条喂**具名坏输入** ⇒ 必须变红 —— 实测 **40/40** 全部 RED；
  ⭐ **同一层现在也管算子律**（L1..L15 逐条喂自己那个具名坏输入，见下一节）——
  两层的 rc 取较差的那个，⛔ 不是「facts 绿就算过」；
- 第 3 层 `--meta`：每条喂**无关扰动** ⇒ 必须**仍绿**，**且**那条扰动必须**真的动过**（见下）——
  实测 17/17 保持 PASS。
- **双向负控落成字段**（⛔ 不是散文）：`bad_input_count` / `reddened_count` / `fail_count` /
  `noop_count` / `noop_green_count` / `reddened` / `noop_ok` / `perturbation_real` / `witness`，
  `FactControl.ok = reddened and noop_ok and perturbation_real`。实测 **17/17 三条件全过**。
- ⭐ 本面对模板的**一处加严**：`perturbation_real` 的 witness **排除该事实自己**
  （`k != fid`）—— 否则一条只动过本事实自己打印数字的扰动会被算成「真的」。
  实测 17 条 witness 全部落在**别的事实**上。

### `check_coverage()`：计数闸（准则 10 / 13 / 23 同族）

实测输出（分母全部打出来；以下为**节选**，⛔ 省掉了那一行 28 个旋钮名清单与 rc 说明行）：

```
  facts               : 17  (floor 17)
  facts with bad input: 17/17
  BiomechParams knobs : 28
  knobs exercised     : 28/28
  fed keys: all 40 bad-input keys resolve to real fields
  coverage rc=0
```

- ⭐ **计数下界**（`run_biomechanics.py:50-51`）：`FACTS_FLOOR = 17` · `LAWS_FLOOR = 15`，
  ⭐ **两个值 = 当前实测条数**（⛔ 不是「目标数」，⛔ 不是「最低可接受数」）。
  为什么必须有：这两条小结的**分母就是计数本身**（`17/17`、`15/15`）⇒ 某条 fact / law 被
  **条件性静默移除**时会打成 `16/16 facts PASS` / `14/14 laws PASS` —— **读起来全绿**，
  而那正是「闸塌了而它自己不知道」。四条**打印路径**全部带 floor + 红路：
  `run_laws` 小结（`:106-110`）· `run_suite` 小结（`:177-181`、分母行 `:207`）·
  `check_coverage`（`:237-242`）· `check_law_coverage`（`:404-409`，**先断言再打印计数**）。
  ⚠ 边界（**收窄**这道闸的主张）：fact/law 的**构造失败会抛** ⇒ 走 `rc=2`（没跑）⇒
  它**只**覆盖「条件性静默移除」，⛔ 不覆盖「构造直接炸」那条路。
- ⭐ 下界**双向喂靶实测**（准则 10 两半都喂；探针在内存里换 `F.FACTS` / `R.check_operator_laws`，
  ⛔ 不落盘、⛔ 不改包）：

```
0) GOOD  未动            -> rc=0 | 17/17 facts PASS   [denominator = 17 facts ; floor 17]   （无 !! 行）
1) BAD   去掉一条 fact   -> rc=2 | 16/16 facts PASS   [denominator = 16 facts ; floor 17]
                                 + !! fact count 16 < floor 17 -- ... NOT a pass
1b) BAD  同上 --selftest -> rc=2 |（同一行 !! + coverage 里 'facts : 16  (floor 17)'）
2) BAD   去掉一条 law    -> rc=2 | 14/14 laws PASS   (denominator = 14 laws ; floor 15)
                                 + !! law count 14 < floor 15 -- ... NOT a pass
3) GOOD  还原            -> rc=0
```

  ⭐ 第 1 / 2 行是这道闸要买的东西：`16/16` 与 `14/14` **本身读起来是全绿**，
  全靠那行 `!!` 把它变成红 —— 少了下界，这两条路**没有任何症状**。
  ⛔ 未加 floor 的计数**故意留着**并说明理由：VOCAB 的 `58` / `CTRL 15` / `OBS 29` 不是任何
  断言的证据（那三条判据是**绝对**的：`missing required groups` 必须是 `[]`，
  `proxies missing err_mode` 必须是 `[]`）⇒ 它们**没有**「塌成 N/N 仍绿」这条病（准则 23：判据该用在几处）。

⚠ 并**报**了另一个方向的偏：`ASSUME=6` 条一手值**未取到**（`SL_tgt`/`FSA_tgt`/`TL_tgt`/
`AS_tgt`/`SW_tgt`/`v_ref`）⇒ 它们是**声明**，⛔ 不是**依据**。

### ⭐ 算子律层也要**逐条会红**（准则 10 用到算子律那一层）

⚠ 上一版这里只有「15/15 laws PASS」—— 而**全绿恰恰是问题**：一条**任何输入都弄不红**的算子律
与「它跑了并返回 True」不可区分（准则 10：「没跑」⛔ 不等于「通过」）。现在每条律都带**一个具名坏输入**，
两种形状：`{"params": {...}}`（模型输入，如把 `impulse_leak` 调到 0.80 破坏冲量守恒）或
`{"patch": (attr, mutator)}`（**改模型自己的代码路径**：`setattr(module, attr, mutator(current))`，
跑完 `finally` 还原）—— 后者是必要的，因为有些律的错法**没有任何参数能表达**（如「把步长恒等式
换成 `stride_m = 1.5*Lstep`」）。

实测输出（2026-10-16 本次 `--selftest` 的逐字片段；⚠ `witness` 两行略去 —— 每条约 220 字符，
**节选**此处只列判定列）：

```
LAW COVERAGE -- is the fed-target surface of the law layer complete?
  operator laws        : 15  (floor 15)
  laws with bad input  : 15/15
  fed keys: all 17 law bad inputs resolve (params fields or module names)
  law coverage rc=0  (0=full / 2=law without a bad input or a dangling feed)

PER-LAW NEGATIVE CONTROL  (each law must go RED under its own bad input)
  law  bad red err isolated reddened  others also moved
  legend: 'reddened=False' in this column = NOT a pass (a law that no input can redden has no discriminating power).  This line is a LEGEND, not a verdict; the verdict is the 'LAW SELFTEST:' line at the end.
  L1     1   1   0        1     True  -
  L2     1   1   0        0     True  L4
  L3     2   2   0        1     True  L13,L4
  L4     1   1   0        1     True  -
  L5     1   1   0        0     True  L6
  L6     1   1   0        1     True  -
  L7     1   1   0        1     True  -
  L8     1   1   0        1     True  -
  L9     1   1   0        1     True  -
  L10    2   2   0        2     True  -
  L11    1   1   0        1     True  -
  L12    1   1   0        1     True  -
  L13    1   1   0        1     True  -
  L14    1   1   0        1     True  -
  L15    1   1   0        1     True  -
  control: the same run of 15 laws on good params = all True   [denominator = 15 laws]
  LAW SELFTEST: OK -- all 15/15 laws go RED under their own named bad input; 13/15 are reddened by an input that moves that law and no other.
```

- ⭐ **witness 印两行、两种状态**（`--lawselftest` 只印，⛔ 不参与判决）：
  `witness GOOD (the model's own numbers): ...` 与
  `witness BAD-INPUT state (must differ from GOOD): ...`。
  ⭐ 为什么加这一层（2026-10-16 复核实伤）：**单独一条 witness 是坏输入下的数**，读起来却像模型自己的
  输出 —— L8 的 witness 写 `implied ... 2.1682 BW*s (plausible band 0.15-0.45: False)`，
  而**模型自己的数是 `0.2710` / `True`**。两行并排印 ⇒ 这个误读不再可能（同类：准则 16 代理量、
  准则 25 一段 ≠ 全部）。
- ⭐ **L8 / L10 / L15 三条 witness 都是「有闸」**：witness 只是**失败那一句的 `detail` 附带打印**
  （`LawControl.witness` 取自 `next(r.detail for r in res if not r.ok and _law_id(r.law) == law)[:220]`，
  `model_biomechanics.py:1773-1775`），**闸另有其行**：

| law | 闸（`model_biomechanics.py`） | 判据原文 |
|---|---|---|
| L8 | `:1477` | `ratio_ok and band` —— 子句 `:1472` `ratio_ok = _close(imp_mile / imp_step, ANCHORS["almo_steps_per_mile"], 1e-6)`、`:1474` `band = 0.15 <= implied <= 0.45` |
| L10 | `:1513` | `mono_r and uses and r52 > 0.0` —— 子句 `:1505` `mono_r`（`r_pts` 在 `(0,4,12,26,52)` 上**严格递减**）、`:1509` `uses = eff2 < eff0 - 1e-9` |
| L15 | `:1582` | `spread > 0.10 and indep_gap > 0.05 and None not in routes.values()` |

- 三条的 **GOOD / BAD-INPUT 对照**（GOOD = `--laws` 在好参数下的实测）：

| law | GOOD（模型自己的数） | BAD-INPUT（坏输入下的数） |
|---|---|---|
| L8 | `implied = 0.2710 BW*s (plausible band 0.15-0.45: True)` | `2.1682 (band False)` |
| L10 | `retention [1.0, 0.7165, 0.3679, 0.1146, 0.0131]`，`different=True` | `[1.0, 1.0, 1.0, 1.0, 1.0]`，`different=False` |
| L15 | `spread=0.4006 (>0.10)`；两条 DF0-无关路线差 `0.1158 (>0.05)` | `spread=0.0000`；差 `0.0000` |

- ⭐ **`others also moved` 这一列是【证据强度】的披露**：一条「把什么东西都弄红」的坏输入，
  对它自称要证的那条律是**弱证据**（准则 7 的同族：喂靶先红的不一定是你要证的那条）。
  实测附带伤害：`L2→L4`、`L3→L13,L4`、`L5→L6`；**13/15 条只动它自己**。
- ⭐ 新守卫**先喂已知坏样本证明它会红**（准则 10 的第二半），三种坏形状各喂一次，
  **且已知该绿的也喂一次**（⛔ 只喂坏的那一半 ⇒ 自检可能全绿却杀光真样本）：

```
A strip L7 bad input      -> rc = 2   | !! laws with NO named bad input: ['L7']
B dangling patch name     -> rc = 2   | !! patches aimed at names that do not exist: ['L7:_no_such_name_']
C unresolvable param key  -> rc = 2   | !! params keys that resolve to NOTHING: ['L7:...']
D restored (known good)   -> rc = 0   | LAW SELFTEST: OK -- all 15/15 ...
```

⚠ 上面这四行是**探针**（`--lawselftest` 在**内存里**换掉 `LAW_BAD_INPUTS` 再跑，⛔ 不落盘、⛔ 不改包），
每行是把该次的**结论行**压成一行（⛔ 非逐字全文；`C` 的异常文字过长已用 `...` 截断）。

- ⭐ 同一次探针还**折**了一层：把 L7 的坏输入删掉后跑 `--selftest` ⇒ **rc=2**（两层都要红才绿）。

**这一轮顺带修掉的两处**（都是「一半修复」形态，准则 17）：

1. `retrain_achieved` 的**两个真值源**：`p.retrain_dmin_wk` / `p.retrain_dsat_wk` 被**声明**了，
   而函数读的是**模块级 `DOSE_RESPONSES` 字典** ⇒ 这两个旋钮是**静默空转**（L9 对它们**失明**
   —— 这正是「坏输入弄不红它」的一个真实来源）。已改成 `DOSE_RESPONSES` 用 `p` 的两个值
   `dataclasses.replace` 出来（默认值不变，L9 现在被 `{retrain_dsat_wk: 24.0}` 弄红）。
2. `control_audit` / `selftest` 的**喂靶解析**：坏输入里写错键名原会**抛异常穿透**
   （`--selftest` 直接 traceback，整张表看不见）⇒ 现在落成 `status=ERROR` **+ 打印
   `FED KEY DID NOT RESOLVE ... -- NOT a red`**，且 `reddened` 要求 `FAIL≥1` ⇒ 键名打错
   **永远不可能**冒充那次「红」。实测：`B7` 喂 `{'no_such_field': 1.0}` ⇒ rc=2（⛔ 不是 ERROR 当红）。

### ⭐ 「这条判据会不会恒真？」——已扫三类

1. **恒真类**：在锚点本身上断言 `VALR(7.5%) == 77.31`（标定 ⇒ 恒真）⇒ **刻意不写**；
   B1/B2 用**比值**（标定项**约掉**）⇒ 在 `df_exp=0` 时速度比 = `(1+δ)^-1`，**零参数**。
2. **单向类**：B7 原先只改了「能翻转」的一半 ⇒ 已改成**两半都喂**（`fs_atf_weight:0.0`
   与 `fs_knee_weight:0.0`，各自把裁决塌成单通道）；B17 原先的 `dmg_capacity:40` **喂不动**
   （最大日只有 14 AU）⇒ 已改成 `dmg_capacity: 8.0`（**喂得动**）。
3. **空喂类**：`perturbation_real` 现在要求**别的事实**的 `sim` 变化（见上）。

---

## 8. ⛔ 未核 / 未取得 / 退役（⛔ 不许把「判不了」写成结论）

- **未取得一手值的 6 条 `ASSUME`**：`v_ref`(配速) · `SL_tgt` · `FSA_tgt` · `TL_tgt` · `AS_tgt` · `SW_tgt`。
  ⇒ 它们**在场但不承重**：`AS_tgt`/`SW_tgt`/`TL_tgt` 由 B16/B12 显式标记为**非承重**。
- **`min_rise_s`（载荷率下界的时间）没有任何一手值** ⇒ 它是 `PRED`，而**最优点的位置**完全骑在它上面：
  `floor = π/(4·DF0)/min_rise_s`（DF0 由 `gct0_s`/`cad0` 派生），实测 `π/(4·0.36) = 2.181662`，
  于是「floor 低于标定锚点 77.31 BW/s」这一条模型自洽约束 ⇔ `min_rise_s > 0.028219 s`。
  **在模型自身容许的区间内扫一遍**（⛔ 不是手算，是逐点跑 `optimal_delta`）：

  | `min_rise_s` | floor (BW/s) | δ\* |
  |---|---|---|
  | 0.02822（可容许下界） | 77.3091 | +2.4295% |
  | 0.02830 | 77.0905 | +4.1771% |
  | 0.03000 | 72.7221 | +8.3688% |
  | 0.03500（默认） | 62.3332 | +15.7585% |
  | 0.04500 | 48.4814 | +28.6280% |
  | 0.06000 | 36.3610 | +45.8480% |
  | 0.10000 | 21.8166 | +84.2850% |
  | 0.20000 | 10.9083 | +155.6112% |
  | 0.40000 | 5.4542 | +254.1230% |
  | 0.52012 | 4.1946 | +300% = **搜索上界**（`optimal_delta(hi=3.0)`） |
  | ≥ 0.52013 | ≤ 4.1946 | **NO-OPT**（内点最优消失，`ok=False`） |

  ⇒ δ\* 从 **+2.4%** 一直跑到 **≥+300%**，再往上**连「存在内点最优」都不成立**。
  ⭐ **诚实的分工**：**「内点最优存在」只在 floor ≳ 4.19 BW/s 时稳**，**「它在哪」根本没被本轮数据定住** ——
  ⛔ 上一版这里写「+2.9% → +26.9%」是**手算**的，与实测不符，已按本表订正。
- **着地角的分类切点（±8° ⇒ RFS/MFS/FFS）是 `PRED`**，⛔ 没有一手来源；2D 视频本身也分不开 MFS/FFS。
- **B10 的耦合项**：模型**没有**步频→着地角的通道，而一手研究里**有**（4.53 deg）
  ⇒ `Ω_CAD` 与 `Ω_FS` 的**可分离性**是本模型的一处**理想化**，其大小**已被量出来**（4.53 deg）。
- **检索通道状态（⚠ 一手 vs 二手，分开记）**：本轮的一手出处全部以 **DOI** 形式写进
  `ANCHORS/ANCHOR_SRC` 与每条事实的 `source=` 字段（PeerJ 2020 / Farley 1996 / Kulmala 2013 /
  Almonroeder 2013 / Davis 2015-16 / Bramah 2018 / Folland 2017 / Chan 2017 / Bovalino 2021 /
  Altman & Davis 2012 / Moore 2016 / Petri 2026 / Figueiredo 2025 / jsr 2025 / Adams 2018 / Morin 2007）。
  ⚠ **未核**：这些 DOI 的**全文**我没有逐篇打开核对页码/表号；**逐字引句**已进 `ANCHOR_SRC`，
  ⛔ 但「引句所在的那一页我亲眼看过」这句**不能断言**。
- ⚠⚠ **通道更正（2026-10-16）**：`wigolo` 的**整个网络层当前不通**（实测 `fetch` 超时、
  搜索池坍缩 `healthy 1/5`）⇒ 上面这批出处的**书目字段**已改用**内置 `WebSearch`** 逐条复核，
  见下 §8.1。⛔ **没有**因为 wigolo 挂了就把任何一条写成「未核」或省略出处。
- ⭐ **两条我自己的 query 措辞是错的，而工件是对的**（记下来，免得下次误伤）：
  我问 Folland 2017 与 Moore 2016 时按「injury」提问，搜索引擎回了「premise mismatch」——
  实测**是我问错**：Folland 2017 讲的是**运动经济性/成绩**（我引的正是它那句话），
  Moore 2016 讲的是**运动经济性的可改因素**（我引的正是 `RE`）。
  ⇒ ⚠ **搜索引擎的「前提不符」提示是对【我的问题】说的，⛔ 不是对【工件】说的**：
  在下「引用错配」这类断言之前，必须先读**引用处自己写了什么**。

### 8.1 一手出处的**逐条外部复核**（内置 `WebSearch`，2026-10-16）

⚠ 通道：`wigolo` 网络层不通 ⇒ 本轮用**内置 `WebSearch`**（美区）。下表**书目字段**
（作者 / 期刊 / 年卷页 / PMID）逐条来自 WebSearch 的返回；**⛔ 我没有打开任何一篇全文**
（付费墙 / 未下载），所以**表号与页码**仍属**未核**。逐条标 `WebSearch 2026-10-16`。

| 包内标签 | 复核后的完整出处 | 我引的那个数，本轮是否在返回文本里重现 | 标记 |
|---|---|---|---|
| PeerJ 2020 | Wang J, Luo Z, Dai B, Fu W. *PeerJ* 2020;8:e9813. PMID 32904121 | ✅ 全部重现：VIP 1.86±0.30 BW；VALR 91.59±18.91→77.31±15.12；RFS 着地角 18.27±5.59→13.74；下肢刚度 34.34→38.61 kN/m (P=0.048)；质心竖直速度 0.706→0.652；振幅 0.077→0.069；处方 +7.5%（实得 +5.7%）；n=24 | `WebSearch 2026-10-16` |
| Farley & Gonzalez 1996 | Farley CT, González O. *J Biomech* 1996;29(2):181–186. doi:10.1016/0021-9290(95)00029-1. PMID 8849811 | ✅ 重现：7.0→16.3 kN/m（2.3 倍）；步频 −26%…+36%；2.5 m/s | `WebSearch 2026-10-16` |
| Davis 2015/2016 | Davis IS, Bowser BJ, Mullineaux DR. *Br J Sports Med* 2016;50(14):887–892（Epub 2015-12-07）. PMID 26644428 | ✅ 重现：VALR >66.0 BW/s ⇒ OR 2.72 (95% CI 1.0–7.4)；249 名女性跑者 | `WebSearch 2026-10-16` |
| Chan 2017 | Chan ZYS, Zhang JH, Au IPH, An WW, Shum GLK, Ng GYF, Cheung RTH. *Am J Sports Med* **2018**;46(2):388–395（Epub 2017-10-24）. PMID 29065279 | ✅ 重现：320 名新手跑者；2 周方案；Cohen's d > 0.99；伤 16% vs 38%；HR 0.38 (95% CI 0.25–0.59)；降 62% | ⚠ **年号**：卷年 = **2018**，`2017` 是 Epub 年；标签保持 `Chan 2017`（随 Epub），精确年见本列 · `WebSearch 2026-10-16` |
| Kulmala 2013 | Kulmala J-P, Avela J, Pasanen K, Parkkari J. *Med Sci Sports Exerc* 2013;45(12):2306–2313. doi:10.1249/MSS.0b013e31829efcf7 | ✅ 重现双向：膝 ↓（髌股接触力 4.3 vs 5.1 BW, P=0.029；胫甲面力矩小）+ 踝/Achilles ↑（腱力 6.3 vs 5.1 BW, P=0.002） | `WebSearch 2026-10-16` |
| Almonroeder 2013 | Almonroeder T, Willson JD, Kernozek TW. *Ann Biomed Eng* 2013;41(8):1758–1766. PMID 23640524 | ✅ 重现：每步 Achilles 腱冲量 **+11%**（p=0.05）；每英里 **+47.7 BW**；19 名女性裸足跑者（11 RFS/8 NRFS） | `WebSearch 2026-10-16` |
| Bovalino 2021 | Bovalino SP, Kingsley MIC. *Sports Med Open* 2021;7(1):82. PMID 34757569 | ✅ 重现：后跟着地占比 79%→随距离升到 86%；纳入 12 篇 | `WebSearch 2026-10-16` |
| Altman & Davis 2012 | Altman AR, Davis IS. *Gait Posture* 2012;35(2):298–300. PMID 22075193 | ⚠ **实质重现、措辞不同**：我引 `FSA = 'the angle of the foot with respect to the ground in the sagittal plane'`，返回文本作 `the footstrike angle was calculated as the angle of the foot **relative to** the ground in the sagittal plane` ⇒ **逐字**仍属**未核** | `WebSearch 2026-10-16`（措辞不同） |
| Bramah 2018 | Bramah C, Preece SJ, Gill N, Herrington L. *Am J Sports Med* 2018;46(12):3023–3031. PMID 30193080 | ✅ 重现：CPD 是最强预测因子；每 +1° ⇒ 受伤 OR **+80%**；72 伤 vs 36 对照 | `WebSearch 2026-10-16` |
| Folland 2017 | Folland JP, Allen SJ, Black MI, Handsaker JC, Forrester SE. *Med Sci Sports Exerc* 2017;49(7):1412–1423. PMID 28263283 | ✅ 重现：**成绩**模型 ≈31% 方差 = 「最小骨盆水平速度 + 胫骨触地角 + duty factor + 躯干前倾」四项（⛔ 无符号） | `WebSearch 2026-10-16` |
| Moore 2016 | Moore IS. *Sports Med* 2016;46(6):793–807. doi:10.1007/s40279-016-0474-4 | ⚠ 只核到**书目 + 主题**（运动经济性的可改因素）；我引的「arm swing / inconsistent」那句**未在返回文本里逐字重现** ⇒ 仍属**未核** | `WebSearch 2026-10-16`（引句未重现） |
| Morin 2007 | Morin J-B, Samozino P, Zameziati K, Belli A. *J Biomech* 2007;40(15):3341–3348. PMID 17602692 | ✅ 重现：**触地时间解释 k_leg 方差的 90–96%**，步频只是**间接**因素；10 名受试 3.33 m/s | `WebSearch 2026-10-16` |
| Petri 2026 | Petri AC, Martins TB, De Souza J, Migliorini F, Maffulli N, et al. *Sports Med Open* 2026;12(1):69. doi:10.1186/s40798-026-01051-8 | ✅ 重现：伞形综述列的首选策略含 **「增加步频 5–10%」**；纳入 8 篇综述 | `WebSearch 2026-10-16` |
| Figueiredo 2025 | Figueiredo I, Reis e Silva M, Sousa JE. *Cureus* 2025;17(8):e90322. PMID 40964543 | ✅ 重现：**「步频中度增加（通常 5–10%）」**；纳入 18 篇 | `WebSearch 2026-10-16` |
| jsr 2025 | Kim Y, Richardson JL, Bressel E. *J Sport Rehabil* 2025;34(8):797–804. doi:10.1123/jsr.2024-0261 | ✅ 重现：−10% 与 −5% 步频下亚极量 VO2 **显著升高**；**+10% 无显著变化**；18 名跑者 | `WebSearch 2026-10-16` |
| Adams 2018 | Adams D, Pozzi F, Willy RW, Carrol A, Zeni J. *Int J Sports Phys Ther* 2018;13(4):633–642. doi:10.26603/ijspt20180633. PMID 30140556 | ✅ 重现：抬高步频与压低竖直振幅**都**降 VALR/VILR/峰值 vGRF；**只有抬高步频**降低制动冲量 | `WebSearch 2026-10-16` |

**复核的净结果**：**16/16** 条的书目字段（作者/期刊/年卷页/PMID）在 WebSearch 返回中确认；
**15/16** 条我引的**数值或短语**在返回文本里重现（其中 Altman & Davis 2012 是**实质等同、措辞不同**，
见上表）；**1/16**（Moore 2016 的 arm-swing 那句）**未重现** ⇒ 按**未核**处理，⛔ 不当已核。
**1 处订正**：`Chan 2017` 的卷年是 **2018**（`2017` = Epub 年）。
⚠ 自查边界：上面的「重现」读的是**搜索引擎返回的摘要/片段**（准则：工具综合会自造具体条款）
—— 它比「我凭记忆写的」强，但**仍不等于原文**；要升格为已核，必须打开原文。
- **退役条件写在每条事实的 `self_retires_when` 里**（实测 17/17 非空）——
  ⛔ 「这条限制永远存在」不是一个状态，每一条都写了**什么观察会让它退役**。

---

## 9. 文件清单与单向依赖

```
docs/marathon/ext/biomechanics/
├── README.md                # 本文件
├── model_biomechanics.py    # CTRL/OBS 注册表 + err_mode + 算子族 + 参数 + 15 条算子律
│                            #   + LAW_BAD_INPUTS / law_control_audit（算子律层负控）
├── facts_biomechanics.py    # 17 条事实 + 具名坏输入 + 无关扰动 + 双向负控
└── run_biomechanics.py      # 入口：名字普查 / facts / laws / --selftest / --meta / --lawselftest
```

**单向依赖（⛔ 无反向边）**：

```
run_biomechanics.py  ->  facts_biomechanics.py  ->  model_biomechanics.py  ->  sim/model.py (A3, 只读)
```

- A3 **只读**：`import model as M` 经 `sys.path` 插入 `../../sim`，⛔ 从不写 `sim/**`；
  复用面由 **L11** 钉住（δ=0 时与 A3 的 `damage_series` 在原始 km 序列上**逐位相同**）。
- 代码**纯 ASCII**，⛔ 无控制字节：中文名**只**在 README（按 `sym` 索引），
  ⛔ 不进 `.py`（硬约束「代码纯 ASCII」）。
- 实测（逐字节扫描，非 ASCII 字节数与 <0x09 或 0x0E..0x1F 的控制字节数分开数；
  ⚠ 每次改文件**重扫**，字节数会变 —— 下面这组是 2026-10-16 14:33 末次实测）：
  `model_biomechanics.py` 90845 B：非 ASCII 0 · 控制字节 0；
  `facts_biomechanics.py` 59007 B：非 ASCII 0 · 控制字节 0；
  `run_biomechanics.py` 24730 B：非 ASCII 0 · 控制字节 0；
  `README.md`：**非 ASCII 有**（本来就是中文正文）· 控制字节 0；⚠ 它**自己的字节数故意不写在这里** ——
  写进去就会改变它，写下的数**当场过期**（⛔ 别把「刚量到的」写成一个会自我失效的字面量）。
  要量就现场量：`python -X utf8 -c "import pathlib;print(len(pathlib.Path('README.md').read_bytes()))"`。
  ⇒ 硬约束「代码纯 ASCII」按 3 个 `.py` 成立；⛔ 上一版这里写「**4 个**文件 ascii: OK」是**把 README 也算进去**了，与实测不符。
