# MC-4 蒸馏 v2 · 子线「更大模型」= 7B-QLoRA 学生 —— **判决**（2026-10-13 · 跑后读数）

> 判决件（⛔ 非预注册）：读数为实测，闸取值按**冻结**口径。
> 预注册 = `docs/mc4-distill-v2-7bstudent-prereg-20261013.md`（§3 口径 · §7 两臂同 `R_nf4`）。
> 执行件：训练 `logs/tmp/_mc4/_train7b_student.py` · 评测 `logs/tmp/_mc4/_eval_scale71_arm_nf4.py` · 判决 `logs/tmp/_mc4/_judge_7b_student.py`（落盘 `logs/tmp/_mc4/_judge_7b_student.json`）。

## 0. ⭐ 判决 = **SCALE**（Δ_cap = **+2.546 pp** ≥ +1.5 · 无 veto）

## 1. 主判（两臂同 `R_nf4` · 唯一自变量 = 基座 3B→7B · 冻结 §3）

| 尺 | 7B-`R_nf4` | 3B-`R_nf4` | d_pp = (7B−3B)/288×100 |
|---|---|---|---|
| cf5 | 275 | 264 | **+3.819** |
| cf6 | 274 | 267 | **+2.431** |
| cf7 | 273 | 269 | **+1.389** |
| **Δ_cap = mean** | | | **+2.546** |

## 2. per-type Δ_sub（veto 作用量 · 冻结 §3 · cf5/6/7 合并）

| 类 | 7B (cf5/6/7) | 3B (cf5/6/7) | Δ_sub (mean over cf) |
|---|---|---|---|
| tool_call | 70/69/68 | 58/61/63 | **+11.111** |
| classify | 63/63/63 | 64/64/64 | **−1.408** |
| extract | 71/71/71 | 71/71/71 | +0.000 |
| format | 71/71/71 | 71/71/71 | +0.000 |

- ⚠ veto 只在 **classify** 上逼近阈值：`−1.4085 > −1.5` ⇒ **无 veto**。
- ⚠ **判据敏感性（诚实标注）**：pooled `Δ_sub(classify) = (x−66)/213×100`，`x` = 7B cf7 classify 解出数。
  **x=63 ⇒ −1.408（本件实测 ⇒ SCALE）**；**x=62 ⇒ −1.878 ≤ −1.5 ⇒ 翻成 DROP**。即**一条题翻转即翻判决**。
- ⚠ 作用量 = per-**type** Δ_sub（**⛔ 非 per-cf d_pp**）—— 冻结 §3 逐字（`verdict_scale71.py:69-91`）。

## 3. 非判决交叉（⚠ 混入量化档 · ⛔ 不进闸）：7B-`R_nf4` − 3B-`R_bf16`

cf5 **+4.167** · cf6 **+3.125** · cf7 **+0.347**（3B-bf16 官方 = 263/265/272）。

## 4. 单输入 · 12 真缺口（round-69c Q3 直接读）

7B 臂解出：**cf7 = 3/12**（≥3 ⇒ **正效**）· cf5 = 7/12 · cf6 = 6/12。
cf7 按族：`{sk2_cl_tsign: 1, sk2_tc_news_days: 1, sk2_tc_iwq_stocks: 1}`。

## 5. §7 同量化档对称性（3B 臂 `R_nf4` vs `R_bf16` · 读数取自 `_sym_3b_nf4_vs_bf16.py`）

| 尺 | 3B-bf16 | 3B-nf4 | Δ | per_type 变化 |
|---|---|---|---|---|
| cf5 | 263 | 264 | +1 | 全在 tool_call |
| cf6 | 265 | 267 | +2 | 全在 tool_call |
| cf7 | 272 | 269 | −3 | 全在 tool_call |
| 合计 | **800** | **800** | 0 | classify/extract/format 逐尺**相同** |

⇒ 量化档**不系统性偏臂**（同均值）⇒「7B-nf4 − 3B-nf4」隔离出**唯一自变量 = 基座**。

## 6. 可行性（前置闸 · 非事后）

- **训练**：7B QLoRA 跑完 **rc=0** · adapter 落盘 `adapter_model.safetensors` = **161,533,192 B** · `TRAIN_MANIFEST.json` `base` = `Qwen2.5-7B-Instruct`。
- **评测链**：3b 相位 `rc=0`（日志 20:48:05）· 7b 相位 `rc=0`（日志 21:17:20）· `[eval-chain] DONE`。⛔ 未崩 ⇒ **非 INFEASIBLE**。

## 7. ⚠ 边界（⛔ 不许把本件读成「容量轴已证」）

- **n=1 seed** ⇒ ⛔ 不出 σ、⛔ 不判 WIN（本件只出 SCALE 分支的**触发**）。
- **cf7 d_pp = +1.389 单尺 < +1.5**，靠 Δ_cap 均值过线 ⇒ 效应在 3B 最强的尺上**最薄**。
- 训练 loss 两步即 `0.0000`（7B 对该 871 行语料**迅速记忆**）⇒ 泛化到 cf 尺的净效由本闸**如实记录**，⛔ 不因此改判据。

## 8. 下游（预注册 §4 · 一步边界）

**SCALE ⇒ 本子线接回主线：冻 4-seed 扩样预注册** ⇒ `docs/mc4-distill-v2-7bstudent-4seed-prereg-20261013.md`。

## 9. 复跑（判据）

```bash
python -X utf8 logs/tmp/_mc4/_judge_7b_student.py       # 判决（读两臂 R_nf4 · 出 d_pp/Δ_cap/Δ_sub/veto）
python -X utf8 logs/tmp/_mc4/_selftest_judge_7b.py      # 喂靶自证（5 场景 · 含 per-type veto 双向）
python -X utf8 logs/tmp/_mc4/_sym_3b_nf4_vs_bf16.py     # §7 对称性读数
```
