# MC-4 蒸馏 —— **(乙) 过程轨迹试点预注册冻结件**（2026-10-13）

**状态：FROZEN —— 开跑前冻结。** 本件写于 **(乙) 语料生成进行中、任何 (乙) 评测数出现之前**。
本件只冻结「(乙) 的形状 + 判决口径 + 停手条件」，⛔ 不含任何 (乙) 评测结果，⛔ 不是执行许可。

## 0. 为什么单独一个文件（沿用 scale71 冻结件的同类理由，⛔ 不新造机制）

本仓**已有**预注册机制 `docs/v3-preregistry.jsonl`，但它**按【因子】定形**（必填
`factor`/`windows`/`direction`/`construct`）⇒ 本对象 = **训练/数据方法**，硬塞进去要在
`windows` 编假值（= 说谎）⇒ 沿用**同一条既有惯例**：「冻结件正文」+「**旁挂 `.sha256`**」，
并由官方入口按 `read_bytes()` 读哈希（⛔ 不把哈希写进正文 —— 自指结构上不可能）。

## 1. 冻结的【唯一自变量】

- **基准** = `logs/tmp/_mc4/distill_v2_scale71_arm/`（r16/α32 · 语料 `distill_v2_corpus_mix71` ·
  `--config full` · 4 seed `20261011..14`）—— ⛔ 不换基准、⛔ 不重跑基准。
- **候选 (乙)** = `logs/tmp/_mc4/_yi_arm/s20261011/`（**同 trainer / 同 config / 同 seed**）。
- ⭐ **唯一自变量** = 语料 `y_hard` 的值多一个**顶层 `_trace` 字段**（短 · ⛔ 无花括号 ·
  ⛔ 单行）：`tasks.jsonl` / `train_prompts.jsonl` **逐字节复制** ⇒ 差异**只在 y_hard**。
  ⚠ **字段名 = `_trace`**（⛔ 不是 `reason`）—— 见 §7 订正：`reason` 与 `v2p_0029` 的 gold 作答字段撞名。
- **机制依据**（本轮已实测）：`evals/run.py` 的四类 scorer 只读各自必填键，**顶层多余键被忽略**；
  `SYSTEM`（`:187`）逐字合规。自证件：`docs/audit-20261013/mc4-yi-trace-contract-feasibility-20261013.md`
  （8/8 契约探针：A1 冻结 / A2–D 加顶层 reason / E 理由进 `extract.fields` 应红 / F/G 裸文本带不带花括号）。
- ⛔ 训练器 `scripts/mc4_qlora_train.py` **一字未改**（`encode()` 只做 `json.dumps(row["answer"])`
  ⇒ 它把 `reason` 当普通字段一并写进 assistant 目标）。

## 2. 冻结的判决尺 + 口径

- **唯一判决尺 = cf5/6/7**（各 288 题）—— 与 scale71 冻结件 §5 **逐字相同的三把尺**，同样排除 203。
- **配对差公式**（与 `logs/tmp/_mc4/verdict_scale71.py:45` **同一公式，复用**）：
  `d_pp = (ok_cand − ok_base) / 288 × 100`。
- **子类** Δ_sub = 4 任务类（cf5/6/7 **合并**后）各自 `(ok_cand − ok_base) / n × 100`。

## 3. 冻结的停手条件（试点 = 单 seed ⇒ 是【扩/停】闸，⛔ 不是 WIN 判决）

⭐ `stop_when`（开跑前预登记，(乙) 试点 = seed `s20261011` × cf5/6/7 = **n=3 对**）：

```text
# 开跑前预登记，(乙) 试点
Δ_yi      = mean_{r ∈ {cf5,cf6,cf7}} ( M_yi(s20261011, r) − M_base(s20261011, r) ) * 100   # n=3
Δ_sub(T)  = 4 个任务类各自（cf5/6/7 合并）的 ( ok_yi − ok_base ) / n * 100

if Δ_yi <= -1.5  or  any(Δ_sub(T) <= -1.5):
    DROP：(乙) 在 s11 无正信号（且落 veto 带）⇒ ⛔ 不扩到 4 seed，线收
elif Δ_yi >= +1.5  and  not any(Δ_sub(T) <= -1.5):
    SCALE：扩到 s20261012/13/14 凑齐 n=12 ⇒ 再按 scale71 §3 **冻结口径**判决
else:
    FLAT：Δ_yi ∈ (−1.5, +1.5) ⇒ ⛔ 不扩（单 seed n=3 无法区分；扩到 4 seed 也判不出 WIN）
```

⚠ **阈值不许事后改**：`±1.5pp` **直接复用** scale71 冻结件 §3 的 veto 量级与 WIN 地板，⛔ 不新造。
⚠ **试点本身⛔ 不能宣布 WIN**：WIN 的冻结口径要求 **n=12 / 4 seed**；本试点 **n=3**。
⚠ **单 seed 无 σ**：⛔ 不把 cf5/6/7 三把尺当独立样本算 σ（那不是 seed 噪声）⇒ 本试点只用**固定 ±1.5 带**。
⚠ **(乙) 评测数一旦出现，本件即冻结** ⇒ ⛔ 不许再改本 §3（准则：不做事后挑口径）。

## 4. 冻结的老师预算口径

- 增量 = **871 条理由**（整条语料逐条补写）；老师上限仍是 **300+ 次调用**（整条线**上界，⛔ 非目标**）。

## 5. 反证 / 未核（⚠ 不许把本件当结论）

- **腿① 已证伪**（本轮实测）：(乙) 与冻结裸 JSON 契约**不冲突**（顶层 `_trace` 过 4 类 scorer）——
  见自证件。⚠ 这是**形状可行**，⛔ 不是**有效**。
- **腿② 仍【未核】**：round-64 否决 (乙) 的腿②「提示面脚手架败法相同」是对**提示面**的结论；
  (乙) 改的是**训练目标**（理由 **⛔ 不进评测 prompt** —— 评测题面由 `build_prompt` 从评测语料生成，
  那里没有 `reason`）⇒ **干预类不同** ⇒ 该腿**不覆盖**本设计。⚠ **不因此断言 (乙) 有效** ——
  只是它**没被这条腿排除** ⇒ 必须实测。
- **截断风险【未核】**：评测 `max_new_tokens=256`；(乙) 训练目标是「`_trace` + 原字段」⇒ 若**推理时
  模型也吐 `_trace`**，可能挤占预算 ⇒ 现象 = `extract`/`format` 掉点。⚠ 这正是试点要量的（scorer 忽略
  顶层多余键 ⇒ 吐 `_trace` 本身**不罚分**，⛔ 只有截断才罚）。

## 7. 订正（2026-10-13 **同轮** · ⛔ 评测数出现前 · 逐字记录，⛔ 不掩盖）

⭐ **轨迹字段名 `reason` → `_trace`**（唯一自变量不变，只换键名）：
- **起因**（本轮实测）：语料 census 871 条作答字段含 **`reason`×1**（`v2p_0029`，gold=「持仓集中度过高」）。
- **原缺陷**：生成器写 `y["reason"] = trace` ⇒ 对 `v2p_0029` **覆盖 gold** ⇒ 训练目标被污染（教错答案）。
- **修法**：① 生成器改 `TRACE="_trace"` 并加 `assert TRACE not in y`（⛔ 不覆盖任何作答字段）；
  ② 已落地的语料 `_yi_corpus_fix.py` **从 gold 起重建**（⛔ 不重调老师）· 逐字段复核 = **PASS**
  （`v2p_0029` gold `reason` 复原；871/871 恰好新增 `_trace`；`tasks`/`train_prompts` 逐字节相同）。
- ⚠ **为何不是 `reason`**：契约探针只证「有**一个额外顶层键**被 4 类 scorer 忽略」⇒ 键名无关；
  但键名若**撞作答字段**就**不是额外键**了 ⇒ 必须选**无冲突名**（census 背书：`_trace` 不撞任何作答字段）。

## 6. 相关

- 契约自证：`docs/audit-20261013/mc4-yi-trace-contract-feasibility-20261013.md`（8/8 探针 + `_yi_trace_contract_probe.py`）
- 上游冻结件：`docs/mc4-distill-v2-scale71-prereg-20261012.md`（§3 停手条件 / §5 判决尺 / §6 统计口径）
- 更上游：`docs/mc4-distill-v2-frozen-20261010.md`（§1 流程 / §2 硬门 G1–G5）
- 生成器：`scripts/_mc4_yi_trace_gen.py` · 评测件：`scripts/mc4_probe_eval.py --arms R_bf16`
- 判决件（本试点）：`logs/tmp/_mc4/_yi_pilot_verdict.py`
