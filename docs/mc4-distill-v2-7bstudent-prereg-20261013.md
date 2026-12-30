# MC-4 蒸馏 v2 · 子线「更大模型」= **7B-QLoRA 学生** —— 预注册（2026-10-13 · **跑前冻结**）

> 服务：指令①（走、确保最优）+ 指令③（蒸馏/训练必须成功 · 长期做且不断进步）。
> 缘起：round-69c **Q2** 逐字「若 (乙)-c 红 ⇒ 3B QLoRA 本子线**锁 v3**，训练线转「**更大模型 / 更强 teacher**」另一子线」·
> **Q3** 逐字「**容量绑定**：同题面、同尺，**只换更大模型 / 更强 teacher**，3B 残败显著下降」。
> 上游边界：`docs/audit-20261013/falseneg-capacity-axis-20261013.md`（容量轴「iqw/iwencai 半未测」）。
> ⛔ 本件在**跑之前**冻结判据；⛔ 跑后不得改判据（改 = 事后挑口径）。

## 1. ⭐ 唯一自变量 = 学生基座（3B → 7B）· 其余逐字不动

| 面 | 3B 臂（对照 · 已冻结） | **7B 臂（本件）** | 是否变 |
|---|---|---|---|
| corpus | `logs/tmp/_mc4/distill_v2_corpus_mix71`（871 行） | **逐字节同一份** | ⛔ 不变 |
| trainer 逻辑 | `scripts/mc4_qlora_train.py`（`encode`/遮罩/loss/优化器） | **同一函数**（launcher import 复用，⛔ 不改源） | ⛔ 不变 |
| config | `full`（r16/α32/drop0.05/seq1024/lr1e-4/3ep/accum16） | **逐字同一 dict** | ⛔ 不变 |
| seed | `20261011` | `20261011` | ⛔ 不变 |
| 尺 / 题面 | cf5/6/7 · `build_prompt` | **同一把尺、同一函数** | ⛔ 不变 |
| **基座** | `Qwen2.5-3B-Instruct`（NF4） | **`Qwen2.5-7B-Instruct`（NF4）** | ⭐ **只此一项** |

- 装置：`logs/tmp/_mc4/_train7b_student.py`（**猴补** `T.SNAP`→7B snapshot，调 `T.main()` 之外**逐字复用**其循环；
  见该件头注；⛔ 不编辑被跟踪的 `scripts/mc4_qlora_train.py`）。
- 臂目录：`logs/tmp/_mc4/distill_v2_scale71_arm_7b/s<seed>`；产物 `TRAIN_MANIFEST.json`（⭐ `base` 字段 = 真实基座）。

## 2. ⭐ 冻结显存可行性读数（本件跑前的**实测**，⛔ 非估算）

`logs/tmp/_mc4/_train7b_smoke2.py`（train-qlora venv · 单样本 fwd+bwd+step）：

```
after_load  free= 1554MiB / total=8188MiB  alloc=5302  reserved=5462
after_lora  free=    0MiB / total=8188MiB  alloc=7539  reserved=9702   ← device 已满
after_fwd1  free=    0MiB / total=8188MiB  alloc=8041  reserved=9740
3×fwd+bwd  avg 5.30 s/iter
peak_alloc=9142MiB peak_reserved=9764MiB
VERDICT = SPILLS_TO_MANAGED   （reserved 9764 > device 8188 ⇒ 约 1.6GB 落 host/managed）
```

- ⇒ **判：本机 8GB **装不下** 7B-QLoRA 训练（device free 触 0）**，但**能跑**（溢出到 managed 内存，5.30 s/iter）。
- ⇒ ⛔ **不做「降显存」优化**（如把冻结 embed/lm_head 降回 bf16）—— ⚠ 那会引入**第二个自变量**（embed dtype），
  破坏「只换基座」；round-69c Q3 逐字只许换模型。故**接受溢出**。
- ⚠ 预计时长 ≈ 2613 iter × 5.30 s ≈ **3.9 h**（⚠ 溢出态，可能更慢/不稳，**风险为真**）。

## 3. ⭐ 判据（预注册 · 口径逐字承袭冻结件 `_yi_pilot_verdict.py`）

- **d_pp(尺) = (7B臂_ok − 3B臂_ok) / 288 × 100**（每把尺各算；3B 臂 = `distill_v2_scale71_arm/s20261011`）。
- **Δ_cap = mean(d_pp over cf5/6/7)**（n=3 对 · 单 seed ⇒ ⛔ 不出 σ · ⛔ 不判 WIN/statistical）。
- **决策闸（对称 · 逐字照 (乙)/(乙)-b/(乙)-c 的冻结口径）**：
  - **SCALE** ⇔ `Δ_cap ≥ +1.5 pp` **且** 无 veto（任一 `Δ_sub ≤ −1.5`）⇒ 容量**是**该子线的正杠杆 ⇒ 扩 4 seed；
  - **DROP** ⇔ `Δ_cap ≤ −1.5 pp` **或** 任一 `Δ_sub ≤ −1.5` ⇒ 容量**不是**杠杆；
  - 否则 **FLAT**（⛔ 不扩 seed）。
- **单输入判据（round-69c Q3 的「3B 残败显著下降」直接读）**：7B 臂在 **12 真缺口**上解出条数 vs 3B 臂（3B 臂 = 2/36 量级）：
  - **解 ≥3 条** ⇒ 容量对该族**有正效**（⭐ 主正的**冗余证据**）；
  - **解 0 条** ⇒ 容量在**学生侧**亦无正效。
- **可行性闸（前置 · ⛔ 非事后）**：若训练 **OOM / 崩溃 / 未产出 adapter** ⇒ 判决 = **INFEASIBLE（非 DROP）** ——
  ⛔ 不许把「没跑成」读成「容量无用」（准则 10：**「没跑」≠「通过」**）。

## 4. 下游（⚠ 一步边界，⛔ 不预建下一步）

- **SCALE** ⇒ 本子线**接回主线**：冻 4-seed 扩样预注册（照 `mc4-distill-v2-4seed-*` 形状）。
- **FLAT / DROP / INFEASIBLE** ⇒ **容量-学生轴**收口（由**测量**，⛔ 非由措辞）；子线回落到 round-69c 的**其余形态**（更强 teacher / 硬例挖掘），另立预注册。

## 5. ⚠ 边界 / 未核（⛔ 不许把本件读成「容量轴已证」）

- ⚠ **n=1 seed** ⇒ ⛔ 不出 σ、⛔ 不判 WIN。
- ⚠ **溢出态**：训练跑在 managed 内存上 ⇒ 若**中途崩**，结果 = INFEASIBLE，**不可**当 DROP。
- ⚠ **cfg `full` 未降**（seq1024 等）⇒ 若因溢出**崩在语义之外**，⛔ 不许改 config 重跑后仍声称「同 config」。
- ⚠ **不并 GPU**（须 GPU 空）；本件启动前实测 GPU free **7436/8188 MiB**（91%）。

## 6. 复跑（判据）

```bash
# 前置：GPU 空（实测 free 7436 MiB）
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 logs/tmp/_mc4/_train7b_student.py \
  --corpus logs/tmp/_mc4/distill_v2_corpus_mix71 \
  --out logs/tmp/_mc4/distill_v2_scale71_arm_7b/s20261011 --config full --seed 20261011
# 评测（cf5/6/7，同尺）：猴补 SNAP 的 eval launcher（同 `_base7b_on_cf7.py` 法 + --adapter <7B adapter>）
# 判：读 arms.*.detailed，算 d_pp 三把尺 + 12 缺口解数，对 §3 闸取值。
```


---

## 7. ⭐ 跑前追加（2026-10-13T17:47:57）—— 口径修正：两臂**同量化档 `R_nf4`**（⛔ 非事后挑口径）

**修正**：§3 的 `d_pp` 两臂**都用 `--arms R_nf4`** 评（原 §3/§6 未点名量化档；§6 引的 `_base7b_on_cf7.py` 用的是 `B_nf4`）。

**理由（测量逼出 · ⛔ 非偏好）**：
- 7B 的 **bf16 权重 ≈15 GB > 本机 8 GB** ⇒ 7B 臂**装不下 `R_bf16`**，**只能 `R_nf4`**。
- 既有 3B 臂（`distill_v2_scale71_arm/s20261011`）**官方读数用的 `R_bf16`**（cf5/6/7 = 263/265/272）。
- ⇒ 若拿 **7B-`R_nf4`** 对 **3B-`R_bf16`**，`d_pp` 会**混入第二个自变量（量化档）**，
  不再是 round-69c Q3 逐字要的「**只换更大模型**」。
- ⇒ ⭐ **正解 = 把 3B 臂也以 `R_nf4` 重评**（仓内该臂定义逐字 = 「NF4 底模 + 运行期 Δ = ⭐ NF4 服务候选」）
  ⇒ 两臂**只差基座**。⭐ 且 `R_nf4` = **部署候选形态**，故这同时是**决策相关**的一对（「是否该投放 7B 学生」）。

**冻结**：
- **主判** = `d_pp` 取 **7B-`R_nf4` − 3B-`R_nf4`**（每把尺各算 `/288`）。
- 3B 臂 `R_bf16` 的 263/265/272 列为**非判决**交叉对照（⛔ 不进闸）。
- 3B-`R_nf4` 读数**本件跑前不存在**（需新跑）⇒ ⭐ **本修正无 7B 结果可偷看**
  （adapter 未训 · 无任何 7B 评测 json）⇒ 是**预注册内的口径冻结**，⛔ 不是跑后改判据。

## 8. ⭐ 跑前追加（2026-10-13T17:47:57）—— 稳定性 smoke 实测（40 梯度步 · ⛔ 未落盘）

`logs/tmp/_mc4/_train7b_student.py --max-steps 40`（train-qlora venv · 真实 871 语料 · `full` config）实测：

```
[7bstudent] runtime compute_dtype = torch.bfloat16
trainable params: 40,370,176 || all params: 7,655,986,688 || trainable%: 0.5273
[7bstudent] data=871 epochs=3 total_opt_steps=163 warmup=4
  ep0 opt_step 1/163 loss=0.0018 lr=2.50e-05 t=75s free=0MiB
  ep0 opt_step 2/163 loss=0.0000 lr=5.00e-05 t=146s free=0MiB
[7bstudent] SMOKE stop gstep=40 free=0/8188MiB peak_res=9774MiB avg=4.53s/iter loss=0.0000
```

- ⇒ **40 梯度步无 OOM**（rc=0）· **4.53 s/iter** · `peak_res=9774 > 8188`（≈1.6 GB 溢出到 managed）· device `free=0`。
- ⇒ 判：**稳定溢出态**。预计 2613 步 × 4.53 s ≈ **3.3 h**。
- ⚠ **观察（⛔ 非判据）**：训练 loss 两步即 `0.0000` ⇒ 7B 对该 871 行语料**迅速记忆**；
  若其泛化到 cf5/6/7 反而更差，由 §3 闸（DROP/FLAT）**如实记录**，⛔ 不因此改判据。
