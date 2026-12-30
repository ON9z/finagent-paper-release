# MC-4 蒸馏 v2 · 子线「更大模型」= 7B-QLoRA 学生 —— **4-seed 扩样预注册冻结件**（2026-10-13 · **跑前冻结**）

**状态：FROZEN —— 开跑前冻结。** 本件只冻结「4-seed 放大臂的**形状** + **判决口径** + **停手条件**」，
⛔ 不含任何 7B-seed-`12/13/14` 的训练/评测结果，⛔ 不是执行许可。
⭐ 触发：`docs/audit-20261013/mc4-7bstudent-verdict-20261013.md` = **SCALE** ⇒ 单 seed 预注册 §4「SCALE ⇒ 接回主线：冻 4-seed 扩样预注册」。

## 0. 为什么单独一个文件（沿用 v2 / scale71 冻结件**同一条既有惯例**，⛔ 不新造机制）

本仓**已有**预注册机制 `docs/v3-preregistry.jsonl`，但**它按【因子】定形**（必填 `factor`/`windows`/`direction`/`construct`）
⇒ 本对象 = **训练/数据方法**，硬塞要在 `windows` 编假值（= 说谎）⇒ 沿用**同一条既有惯例**：
「冻结件正文」+「**旁挂 `.sha256`**」，由**同一个官方入口** `scripts/mc4_distill_v2_precheck.py` 读哈希
（⛔ 本件⛔ 不把哈希写进正文 —— 自指结构上不可能）。

⚠ **本件 ≠ 生成型预注册**（照 `mc4-distill-v2-yi-b/-c-prereg-20261013.md` 的既有惯例）：本件**不生成任何蒸馏单元**
（复用 `mix71`），故 `mc4_distill_v2_precheck.py` 的**生成硬门 G1–G5 结构性 N/A**（该入口对 yi-b/yi-c 亦 rc=2，
＝同一类）。本件的冻结凭证 = **旁挂 `.sha256`**（`sha256sum -c` 可复核）＋ §3 判决口径 / §4 停手条件 / §6 尺哈希三节。

## 1. ⭐ 唯一自变量 = 学生基座（3B → 7B）· **4 seed** · 其余逐字不动

| 面 | 3B 臂（对照 · 已冻结） | **7B 臂（本件）** | 是否变 |
|---|---|---|---|
| corpus | `logs/tmp/_mc4/distill_v2_corpus_mix71`（871 行） | **逐字节同一份** | ⛔ 不变 |
| trainer 逻辑 | `scripts/mc4_qlora_train.py`（`encode`/遮罩/loss/优化器） | **同一函数**（launcher import 复用，⛔ 不改源） | ⛔ 不变 |
| config | `full`（r16/α32/drop0.05/seq1024/lr1e-4/3ep/accum16） | **逐字同一 dict** | ⛔ 不变 |
| **seed 集合** | `{20261011,12,13,14}` | **同一个 4 seed 集合** | ⛔ 不变 |
| 尺 / 题面 | cf5/6/7 · `build_prompt` | **同一把尺、同一函数** | ⛔ 不变 |
| **基座** | `Qwen2.5-3B-Instruct`（NF4） | **`Qwen2.5-7B-Instruct`（NF4）** | ⭐ **只此一项** |

- 7B 装置：`logs/tmp/_mc4/_train7b_student.py`（**猴补** `T.SNAP`→7B snapshot，逐字复用其循环；⛔ 不编辑被跟踪的 `scripts/mc4_qlora_train.py`）。
- 臂目录：3B = `logs/tmp/_mc4/distill_v2_scale71_arm/s<seed>` · 7B = `logs/tmp/_mc4/distill_v2_scale71_arm_7b/s<seed>`（产物 `TRAIN_MANIFEST.json`，`base` 字段 = 真实基座）。

## 2. 冻结的流程（6 条）

1. **3B 臂 4 seed 已训**（`distill_v2_scale71_arm/s20261011..14`）⇒ ⛔ **不重训**；只补 **`R_nf4` 评测**（seed `12/13/14`；seed `11` 已在 `distill_v2_scale71_arm_nf4_3b/`）。
2. **7B 臂 seed `20261011` 已训** ⇒ ⛔ 不重训；补训 seed **`20261012/13/14`**（`_train7b_student.py` · 同 `full` · ⛔ 不改源）。
3. **评测**：两臂**都** `--arms R_nf4` · cf5/6/7 · 每 seed 3 把尺 ⇒ 共 4 seed × 3 尺 × 2 臂 = **24 个 eval json**。
   ⚠ 评测器需 **`--seed` 参数化**（现硬编码 `s20261011`）⇒ ⭐ **只加 `--seed`**（⛔ 不改 `out_name` 的量化档/口径逻辑）。
4. **尺**：cf5/6/7 **冻结哈希**（§6）。
5. 7B 训练**溢出态**（见 §7）⇒ 逐 seed 跑，⛔ 不并 GPU（须 GPU 空）。
6. ⛔ 不改 `evals/run.py`（字节冻结）· ⛔ 不改任何 frozen 尺子 · ⛔ 不改 registry · ⛔ 不写生产库。

## 3. ⭐ 冻结判决口径（照 scale71 §3/§6 形状 · 唯一判决量 `Δ_7b`）

```text
# 开跑前预登记，4-seed 放大臂（n=12）
Δ_7b = mean_{s ∈ {20261011..14}, r ∈ {cf5,cf6,cf7}} (7B_nf4_ok(s,r) - 3B_nf4_ok(s,r)) / 288 * 100   # n=12 对
σ_7b = sd(Δ_{s,r}, ddof=1)                                                                          # 放大臂自身 12 对
Δ_sub(T) = mean over 12 对 of (7B_ok_T - 3B_ok_T) / n_T * 100   # per-type，4 seed × cf5/6/7 合并后各自算
veto = any(Δ_sub <= -1.5pp)

if Δ_7b > max(2*σ_7b, 1.5) and not veto:  WIN（容量对学生侧 = 正杠杆 ⟹ 可作部署候选）
else:                                     STOP（未达 WIN；⛔ 不递归放大）
```

- **两臂同量化档 `R_nf4`**（逐字承袭单 seed 预注册 §7 · 7B bf16≈15GB 装不下 ⇒ 3B 亦 `R_nf4`，两臂只差基座）。
- ⚠ **作用量 = per-type `Δ_sub`**（**⛔ 非 per-cf d_pp**）—— 与冻结件 `verdict_scale71.py:69-91` 逐字一致；判据器 `_selftest_judge_7b.py` 已 5 场景双向自证。
- ⛔ **三值**（⛔ 无「微胜」）：只 `WIN` / `STOP` 两态（照 scale71）。
- **可行性闸（前置 · ⛔ 非事后）**：需 **12/12 对**；缺任一（训练 OOM/崩/未产 adapter 或 eval 未落盘）⇒ 判决 = **INFEASIBLE**
  （⛔ 不许把「没跑成」读成「容量无用」，准则 10；⛔ **不缩配** —— 缺 seed **补跑**，⛔ 不拿 3-seed 冒充 4-seed）。

## 4. 冻结的停手条件

- `Δ_7b ≤ max(2σ_7b, 1.5)` 或 `veto` ⇒ **STOP**：不再补训新 seed · 不再递归放大 · 不按新 Δ 重算 N。
- 生成侧：**N/A**（本件 ⛔ 不生成新语料，复用 `mix71`）。
- ⛔ 「还是正数」「比 seed-11 高」**不是**继续的理由。

## 5. 冻结的底模 / 老师预算

- 基底：7B = `Qwen2.5-7B-Instruct` 快照 `a09a35458c702b33eeacc393d103063234e8bc28` · 3B = `Qwen2.5-3B-Instruct` 快照 `aa8e72537993ba99e69dfaafa59ed015b17504d1`。
- 老师预算：**N/A**（复用 `mix71` 语料 ⇒ ⛔ 不新调老师）。

## 6. 冻结的尺哈希（**开跑前实测** · sha256）

| 对象 | sha256 |
|---|---|
| cf5 `logs/tmp/_mc4/confirm_v5_eval_dir/tasks.jsonl` | `fabeb3bbb8e8264d1516517be4cb9ed36e78f864349f4bad986ae4905be7ae6c` |
| cf6 `logs/tmp/_mc4/confirm_v6_eval_dir/tasks.jsonl` | `d652b7734fc57e7d7a8009ab1747b34970262736f0b38b768e3319e48386de77` |
| cf7 `logs/tmp/_mc4/confirm_v7_eval_dir/tasks.jsonl` | `b926b92d3525746d677ef94a29229ded560054c371e1c5e7d3e6890f2313b9e2` |
| corpus `logs/tmp/_mc4/distill_v2_corpus_mix71/tasks.jsonl` | `7dce89ff4777b4b92bad84f7b000b935beadc763e30d4afc176665efdbc2001d` |

⚠ 三把尺哈希与单 seed 预注册 §5 逐字**相同**（⛔ 尺未动）。GPU 开跑前实测 free **6991/8188 MiB**。

## 7. ⚠ 反证 / 未核（⛔ 不许把本件当结论）

- 本件**零执行**：⛔ 无 7B seed `12/13/14` 产物、⛔ 未改 `evals/frozen/`。
- **溢出态**（逐字承袭单 seed §2/§5）：7B 训练跑在 managed 内存上（`peak_res≈9774 > 8188`）⇒ 若**中途崩**，
  该 seed = 未产出 ⇒ 判决 = **INFEASIBLE**（⛔ 不可当 STOP/DROP；补跑该 seed 后重取 12/12）。
- 反证信号：`Δ_7b ≤ max(2σ_7b, 1.5)` 或 `veto` ⇒ **本形状证伪** ⇒ 按 §4 停手，⛔ 不许把否决框成「剂量还不够」。
- ⚠ 单 seed 的 SCALE 建立在 **cf7 d_pp = +1.389（单尺 < 1.5）** 之上 ⇒ 4-seed 正是检验该薄边是否被 seed 噪声撑住。

## 8. 复跑（判据）

```bash
# 前置：GPU 空（开跑前实测 free 6991 MiB）· ⛔ 不并 GPU
PY7B="C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"
PY="C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe"

# ① 补训 7B seed 12/13/14（每个 ≈3.3h · 溢出态）
for s in 20261012 20261013 20261014; do
  $PY7B -X utf8 logs/tmp/_mc4/_train7b_student.py \
    --corpus logs/tmp/_mc4/distill_v2_corpus_mix71 \
    --out logs/tmp/_mc4/distill_v2_scale71_arm_7b/s$s --config full --seed $s
done

# ② 评测：两臂 × 4 seed × cf5/6/7，均 --arms R_nf4（评测器需 --seed 参数化）
for s in 20261011 20261012 20261013 20261014; do
  $PY7B -X utf8 logs/tmp/_mc4/_eval_scale71_arm_nf4.py --which 7b --seed $s
  $PY7B -X utf8 logs/tmp/_mc4/_eval_scale71_arm_nf4.py --which 3b --seed $s
done

# ③ 判决：4-seed 放大件（照 verdict_scale71.py 形状，读两臂 R_nf4 的 12 对）
$PY -X utf8 logs/tmp/_mc4/_judge_7b_4seed.py
```

## 相关

- 上游单 seed 预注册：`docs/mc4-distill-v2-7bstudent-prereg-20261013.md`
- 触发判决件：`docs/audit-20261013/mc4-7bstudent-verdict-20261013.md`
- 形状模板：`docs/mc4-distill-v2-scale71-prereg-20261012.md`（4-seed × cf5/6/7 · `stop_when` 形状）
- 执行件：`logs/tmp/_mc4/_train7b_student.py` · `logs/tmp/_mc4/_eval_scale71_arm_nf4.py`
