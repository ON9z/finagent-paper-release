# MC-4 蒸馏 v2 —— **放大臂（N_total=71）预注册冻结件**（2026-10-12）

**状态：FROZEN —— 开跑前冻结。** 本件只冻结「放大臂的形状 + 判决口径 + 停手条件」，
⛔ 不含任何放大臂的生成结果，⛔ 不是执行许可。

## 0. 为什么单独一个文件（沿用 v2 冻结件的同类理由，⛔ 不新造机制）

本仓**已有**预注册机制 `docs/v3-preregistry.jsonl`，但**它按【因子】定形**（必填
`factor`/`windows`/`direction`/`construct`，`windows` 强转整数）⇒ 本对象 = **训练/数据方法**，
硬塞进去要在 `windows` 编假值（= 说谎）⇒ 沿用 v2 冻结件的**同一条既有惯例**：
「冻结件正文」+「**旁挂 `.sha256`**」，并由**同一个官方入口** `scripts/mc4_distill_v2_precheck.py`
读哈希（⛔ 本件⛔ 不把哈希写进正文 —— 自指结构上不可能）。

## 1. 冻结的流程（7 条）

1. **保留**已过硬门的 pilot 30 条（`logs/tmp/_mc4/distill_v2_pilot/pilot_train_fit.jsonl`）——
   ⛔ 不重生成、⛔ 不替换、⛔ 不改写该文件（放大臂产物落**别的目录/别的 stem**）。
2. **只生成增量 41 条**，配额由第 32 轮 §Q3 的 `largest_remainder(71, w)` 减去 `largest_remainder(30, w)`：
   增量 = `{tool_call:11, classify:13, extract:9, format:8}` = **41**；总 = `{18,23,16,14}` = **71**。
   ⚠ 该函数的**自证**：在 N=30 上必须**逐字**复现冻结点 `{7,10,7,6}`，否则**禁用**（已断言，见运行日志）。
3. **增量自身**也要过门（⛔ 别让已过门的旧 30 条把它盖住）：纯算术 ≤ `floor(41*0.25)` = **10** ·
   distinct rule_id ≥ **4**。
4. 候选语料 = `evals/frozen/mc4_corpus_v3`（800）+ pilot 30 + 新增 41 = **871**。
   **拼接顺序冻结**：`v3 原序` → `pilot（盘上文件序）` → `新增（类型序 tool_call/classify/extract/format）`。
5. **对照 = `sweep_v3`**（训在 v3 800 上、同 4 seed）—— ⛔ 不换对照、⛔ 不重跑对照。
6. 底模（`Qwen2.5-3B-Instruct` 快照 `aa8e72537993ba99e69dfaafa59ed015b17504d1`）· 训练配置
   `scripts/mc4_qlora_train.py --config full` · 4 seed `20261011/12/13/14` · 评测脚本
   `scripts/mc4_probe_eval.py --arms R_bf16` —— **全部与 pilot 逐项一致**（唯一自变量 = 新增的 41 条）。
7. ⛔ 不改 `evals/run.py`（字节冻结）· 不改任何 frozen 尺子 · 不改 registry · 不写生产库。

## 2. 冻结的硬门

| # | 硬门 | 判据来源 |
|---|------|----------|
| G1 | `canonical_score == 1` | 每条生成件 |
| G2 | 每条负例 `score == 0`（format 走值谓词） | 每条生成件 |
| G2b | 允许变体必 1 · 禁止变体必 0 | 每条生成件（准则 05 双向夹逼） |
| G3 | `criteria_selfcheck_pass_rate == 100%` | 全件聚合 |
| G4 | `skeleton_union_intersect(mine, local_test) == 0` | (skeleton, 签名) |
| G5 | `format` 额外**值校验** pass | ⚠ 因 `_score_format` **不校值** |
| G6 | 增量自身：纯算术 ≤ 10 · distinct ≥ 4 | ⛔ 与总件门分开算 |
| G7 | **评测集不相交**：生成件与 cf5/6/7 及 203 的 `input` 签名交集 = 0 | ⛔ 实测，不假设为 0 |
| G8 | **跨轮漂移**：合并后前 30 条与 pilot 盘上那份逐字段相等（id/prompt/canonical） | 准则 32 |

⚠ `_score_*` 口径（冻结，⛔ 不许中途放宽）：**canonical 必 1 · 负例必 0 · 允许变体必 1 ·
禁止变体必 0**；且必须**拿已知坏样本喂一遍**证明它会红（⛔「没跑」≠「通过」）。
⚠ 附加门（纯算术上限）的**喂靶条数必须 = cap+1**（N=71 ⇒ 喂 18 条），否则这道门在放大臂上**永远绿**。

## 3. 冻结的停手条件

⭐ `stop_when`（顾问第 54 轮 Q5 给出的形状，逐字落地）：

```text
# 开跑前预登记，N=71 放大臂
Δ_71 = mean_{s ∈ {20261011..14}, r ∈ {cf5,cf6,cf7}} (M_cand(s,r) - M_ctrl(s,r)) * 100   # n=12
σ_71 = sd(Δ_{s,r}, ddof=1)                                                               # 放大臂自身 12 对
veto = any(Δ_sub <= -1.5pp)   # 子类 = 4 个任务类，在 cf5/6/7 合并 × 4 seed 合并后各自算

if Δ_71 <= max(2*σ_71, 1.5) or veto:
    STOP：不再生成第 72 条及以后 · 不再训练新放大臂 · 不再按新 Δ 重算 N_total
          结论 = 未达 WIN，停止放大
```

⚠ **子类否决阈值的一处显式偏离（写在开跑前，⛔ 非事后）**：顾问第 54 轮把 veto 写成
`any(Δ_sub < 0)`。⚠ 但 4 个任务类各自带噪，**纯看符号**的 `any(<0)` 在零效应下也近乎恒真
⇒ 那会是一条**恒开的闸**（≡ 永远 STOP，与「永远绿」同罪，准则 06）。⇒ 本件改用**同一条冻结量级**
`1.5pp`（域换到子类），即 `Δ_sub <= -1.5pp` 才算否决。这是**开跑前**写下的，⛔ 不是看到数之后再挑的口径。

生成侧停手（同一冻结）：
- 增量配额**没凑满** ⇒ 停（⛔ 不缩配 —— 缩配 = 改设计）
- 增量**自身**未过 G6 ⇒ 停 · 生成件**撞评测集**（G7）⇒ 停 · 跨轮漂移（G8）⇒ 停
- ⛔ **不递归放大**：「比 pilot 高」「还是正数」**不是**继续的理由（round-54 Q5 逐字）

## 4. 冻结的老师预算口径

- 增量 **41 条**；老师上限仍是 **300+ 次调用**（⛔ 是整条 v2 线的**上界，不是目标**）。
- pilot 已花 4 次调用产 30 条；增量预计 4–8 次。

## 5. 冻结的判决口径（顾问第 54 轮 Q1）

- **唯一判决尺 = cf5/6/7**（各 288 题）。**冻结 203 只作非判决附表**，⛔ 不进 Δ / σ / WIN / stop_when。
- 理由（逐字出处）：pilot 的配对读数就跑在 cf5/6/7（**同尺才可比**）· `000707`「203 尺**不完整**
  （金标答案不在题面）」· `000706`「判决口径…**全走 cf4**」· `000721` 在 **cf 尺**上用 `δ_min=1.5pp macro` ·
  两把尺 **id 空间零重叠**（`tc*` 203 vs `cf4_*` 288/把）⇒ 用 203 判决 = 换尺换题换基线，`+0.6366` 不再可比。
- **开跑前实测的尺子哈希**（sha256，供复核）：

| 对象 | sha256 |
|---|---|
| cf5 `logs/tmp/_mc4/confirm_v5_eval_dir/tasks.jsonl` | `fabeb3bbb8e8264d1516517be4cb9ed36e78f864349f4bad986ae4905be7ae6c` |
| cf6 `logs/tmp/_mc4/confirm_v6_eval_dir/tasks.jsonl` | `d652b7734fc57e7d7a8009ab1747b34970262736f0b38b768e3319e48386de77` |
| cf7 `logs/tmp/_mc4/confirm_v7_eval_dir/tasks.jsonl` | `b926b92d3525746d677ef94a29229ded560054c371e1c5e7d3e6890f2313b9e2` |
| v3 语料 `evals/frozen/mc4_corpus_v3/tasks.jsonl` | `4dfa0e240a05f602e71c44e2924a8201308ca526622b6bb59600792bb390f43b` |
| 203（**仅附表**）`evals/frozen/tool_contract_v1/tasks.jsonl` | `73a1a0bbf602ed4339fa5bd5c9b28f7d9c6eae5b72ddace870d4115550c93271` |

## 6. 冻结的统计口径（顾问第 54 轮 Q4 统计侧）

- **唯一判决量** `Δ_71` = 4 seed × cf5/6/7 = **n=12** 对配对差的均值。
- **σ_71 必须用放大臂自身** 12 对的 sd（ddof=1）—— ⛔ 不许拿 pilot 的 `sd=1.078` 当判决 σ。
- per-seed 三均 **只诊断，不判 WIN**；cf5/6/7 **不单独判赢**，只并入 grand Δ。
- 子类（4 个任务类）的 Δ **照报**（供 veto 判定），但 ⛔ 子类不单独判赢。

## 7. 反证 / 未核（⚠ 不许把本件当结论）

- 本件**零执行**：⛔ 无放大臂生成件、⛔ 无 871 语料、⛔ 未动 `evals/frozen/`。
- **未核**：`+0.6366pp` 是**弱正**（pilot n=12、sd 1.078 ⇒ t≈2.05、p≈0.06）⇒ Q4 的线性外推**隐含
  「效应为真」**；放大臂若**不兑现**，正确的读法是 **Q4 的外推被证伪**，⛔ 不是「再调一下参数」。
- 反证信号：`Δ_71 <= max(2σ_71, 1.5)` 或 veto ⇒ **本形状证伪** ⇒ 按 §3 停手，
  ⛔ 不许把否决框成「剂量还不够」。

## 相关

- 上游冻结件：`docs/mc4-distill-v2-frozen-20261010.md`（§1 流程 / §2 硬门 G1–G5）
- 放大规则：`docs/audit-20261010/deepseek-mc4-round32-distill-v2-gen-20261010.md` §Q3（分配）· §Q4（`N_total`）
- 放大臂落地形状：`docs/audit-20261012/deepseek-mc4-round54-scaleup-20261012.md`
- pilot 实测：`docs/audit-20261012/mc4-distill-v2-pilot-result-20261012.md` §4b-2（4-seed `+0.6366pp`）
- 执行件：`scripts/mc4_distill_v2_pilot.py --scale-to 71` · 官方入口 `scripts/mc4_distill_v2_precheck.py`
