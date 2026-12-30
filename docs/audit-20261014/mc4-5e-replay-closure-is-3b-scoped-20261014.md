# MC-4 · ① 复核：§⑤e 的「残败非遗忘 ⇒ replay 关闭」是【3B 线读数】被当成【模型级结论】—— 7B 线**确实遗忘**，replay 未闭（2026-10-14）

> **服务指令①**（复核「否/败/伪」类结论是否漏了维度）。本件对象 = 一条**负判决**：
> `docs/audit-20261013/mc4-residual-census-20261013.md` §⑤e 逐字「判：**残败非遗忘，replay 关闭**」
> 及其决策 1「⛔ **关闭 replay 支路**」（`:496`）。
> ⛔ 只读 + 复算（桌面脚本，⛔ 不用 GPU）· ⛔ 未 launch / 未改冻结件 / 未写生产库 / 未打印凭据 / ⛔ 期货不做。

## §0 一句话

§⑤e 用来判「非遗忘」的三方对账，**三个角色全是 3B 线**（base=`_base_on_cf7.json`=3B-NF4 · arm=`distill_v2_scale71_arm`=**R_bf16** 3B · ctrl=`sweep_v3` 3B，且**只用 cf7**）。
⇒ 它的「base 6/11 < arm 7/11 ⇒ 非遗忘」**对 R_bf16 这份 3B 臂成立**（⚠ 对被判决的 **R_nf4** 3B 臂**不成立**，见 §5）；但**被当成模型级结论**去关掉了 replay 支路。
⇒ ⭐ **7B 线实测满足该关断自己的前提（「遗忘须 base > 微调」）**：`cl_tsign` 里 **base-7B 解、7B 学生不解**的项 = **`cl_0067`、`cl_0069`**。
⇒ replay（**类内/任务特定**回放）**从未被这条判决正确地关闭**。

## §1 复算：三方对账的角色是谁（读**它自己**的载具，准则 19）

§⑤e `:477` 逐字：「**来源**：`logs/tmp/_mc4/_base_on_cf7.json`（**已在盘**，非本轮跑）。底模 = **B_nf4**（NF4 量化，无 adapter）」。
- `_base_on_cf7.py` = **3B** 底模；其 7B 孪生件 `_base7b_on_cf7.py:4` 逐字「只把底模从 Qwen2.5-**3B** 换成 Qwen2.5-**7B**-Instruct（NF4）」
  ⇒ `_base_on_cf7.json` **就是 3B**（[[mc4-base7b-ignored-dimension-20261014]] §1 载具自核已证）。
§⑤e `:482` 表列 = `base(B_nf4) | arm(scale71) | ctrl(sweep_v3)`；`:521` 的复跑命令逐字锁死 `distill_v2_scale71_arm/s20261011_evalcf7.json`（= **R_bf16 3B**）与 `sweep_v3/...`（= **3B** 基线）。
⇒ ⭐ **§⑤e 的三方 = base-3B / arm-3B(R_bf16) / ctrl-3B**，⛔ **无一个 7B**。

## §2 ⭐ 7B 线实测：cl_tsign **确实有遗忘**（`_base4arm_grid_cf7.json` + 24 件学生臂）

```
forget7B（base-7B 对 ∧ 7B 学生 <12） = { cl_0057, cf4_cl_0067, cf4_cl_0069, to_0007, to_0044, to_0050 }
forget7B ∩ cl_tsign(=cl_0061..0071) = { cf4_cl_0067, cf4_cl_0069 }
```

逐项实测（本窗口，纯读 JSON）：

| id | base-3B | **base-7B** | 7B 学生 /12 | 形状 |
|---|---|---|---|---|
| `cf4_cl_0067` | FAIL | **PASS** | 9/12 | ⭐ base-7B 过 ∧ 学生缺 ⇒ **7B 遗忘** |
| `cf4_cl_0069` | PASS | **PASS** | 9/12 | ⭐ 同上 |
| `cf4_cl_0062/0065/0068/0071` | FAIL | FAIL | 9·3·9·9 /12 | 底模也不解 ⇒ 非遗忘（欠学） |

- 合计：`base-3B = 6/11` · **`base-7B = 7/11`**（多出的那条正是 `cl_0067`）。
- ⭐ §⑤e `:490` 逐字「同 4 题（`0062/0065/0067/0071`）在 **base 与 arm 与 ctrl 三方同败**」—— 对 **base-3B 为真**（实测 `cl_0067` base-3B=FAIL），对 **base-7B 为假**（PASS）。⇒ 该句是**3B 陈述**，不是模型级事实。
- ⭐ **喂靶自证时又抓出一条（见 §5/§7）**：**被判决的那把 3B 臂（R_nf4）在 cl_tsign 上也有遗忘** —— `forget3B ∩ cl_tsign = {cf4_cl_0061, cf4_cl_0064, cf4_cl_0070}`（3 项）。
  ⇒ §⑤e 的「非遗忘」**连 3B 内部都只是 R_bf16 那一份的读数**（R_bf16 的 `base_ok ∧ arm_fail`=NONE；R_nf4 的=3 项）。

## §3 ⇒ 关断的作用域错在哪

§⑤e `:496` 逐字：「⛔ **关闭 replay 支路**（第 58 轮 Q5「若遗忘 ⇒ 类内回放」的前提**不成立**）：底模不解 ⇒ 非遗忘 ⇒ 回放治不了。」
- 它关断的**理由** = 「前提（遗忘）不成立」。⭐ 而**该前提在 7B 线上成立**（§2）⇒ 对 7B 线，这条关断的**理由为假**。
- 与 §⑤d-② **不矛盾**：§⑤d 只说明 **B 臂的通用回放 null**（Dolly，防通用能力遗忘）**不直接证伪「类内回放」**（两者假设不同）。
  ⇒ 于是 replay 的两条关断腿——(i) §⑤e「非遗忘」、(ii) §⑤d B-臂 null——**对 7B 类内回放都不成立**。
⇒ ⭐ **类内/任务特定回放（7B 线）从未被有效关闭**（与 [[work-style-declaration-scope-is-its-author]]／[[work-style-constant-evidence-cannot-decide-the-change]] 同族：**一个不随对象变化的读数，判不了该对象**）。

## §4 外部佐证（文献，⛔ 非本仓推断）

arXiv **2308.08747**《An Empirical Study of Catastrophic Forgetting in LLMs During Continual Fine-tuning》摘要逐字：
> 「**as the model scale increases, the severity of forgetting intensifies in such a model sale range [1b–7b] which may result from the much significant initial performance in the larger LLM**」
- ⇒ ⭐ **7B 比 3B 忘得多**是本仓现象，且**文献同向**（机制 = 更大模型初性能更高 ⇒ 有更多可丢）。
- 同摘要：「**general instruction tuning can help alleviate the forgetting phenomenon**」⇒ **混/回放**是**被文献支持**的缓解手段。
- ⚠ 文献佐证的是**方向**，⛔ 不是本仓的量级；本仓 replay 是否有效**仍须预注册实测**（准则 08）。

## §5 一条【次生】身份混淆（同源，准则 02 复算）

§⑤e 的 3B arm 用的文件 = `distill_v2_scale71_arm/`（= **R_bf16**）；而**主判决**所用的 3B arm = `distill_v2_scale71_arm_nf4_3b/`（= **R_nf4**）—— 两者 **Σ 差 26 格**（3209 vs 3183，[[mc4-base7b-ignored-dimension-20261014]] §8 的「臂身份陷阱」逐字）。
⇒ ⭐ §⑤e 判失常用的臂（R_bf16）**不是**§84「3B-nf4 92.1%」所判的那把（R_nf4）⇒ 这份负判决**还叠了一层臂身份错配**。
- ⭐ **后果（本窗口喂靶时抓出，非推断）**：换成**被判决的那把** R_nf4 后，`forget3B ∩ cl_tsign = {cl_0061, cl_0064, cl_0070}`（**3 项非空**）
  ⇒ ★★ **§⑤e 的「非遗忘」在【它自己那条 3B 线】上，只有 R_bf16 一份成立**；被判决的 R_nf4 线**也有 cl_tsign 遗忘**。
  ⇒ 即：这条关断**在三个对象上都站不住**（R_nf4-3B · 7B · 以及被当成模型级结论本身）。

## §6 结论的作用域（⛔ 只定界，不翻任何判决）

| 项 | 结论 |
|---|---|
| §⑤e「cl_tsign 非遗忘」**对 3B 线（R_bf16）** | ✅ **成立**（base-3B 6/11 < arm-3B 7/11，实测复现）⇒ ⛔ 本件**不推翻** |
| 同句对 **R_nf4**（被判决的 3B 臂） | ⭐ **不成立**：`forget3B ∩ cl_tsign = {cl_0061,cl_0064,cl_0070}`（喂靶实测） |
| §⑤e「⇒ replay 关闭」**作为模型级结论** | ⭐ **订正**：其证据（三方全 3B · 仅 cf7 · **R_bf16**）**够不到 7B 线、⛔ 也够不到被判决的 R_nf4 3B** |
| **7B 线** cl_tsign 的遗忘 | ⭐ **存在**（`cl_0067`/`cl_0069`）⇒ 关断之**前提在 7B 成立** |
| replay 支路（**类内/任务特定**·7B） | ⭐ **开 · 从未被有效关闭 · 文献支持方向** |
| 通用回放（Dolly·B 臂） | ⛔ **仍闭**（§⑤d 判决书：不可区分）—— 本件 ⛔ 不动它 |

⚠ **本件不改**任何冻结判决（§84 3B 92.1% · §108 7B 4-seed WIN · round-64/68/69c/74）。**只**把「类内回放（7B）」从「已关」移回**候选**。

## §7 判据（可复跑）

```
# ① 7B 遗忘集 ∩ cl_tsign：
python -X utf8 -c "import json;g=json.load(open('logs/tmp/_mc4/_base4arm_grid_cf7.json',encoding='utf-8'));t=[json.loads(l)['id'] for l in open('logs/tmp/_mc4/confirm_v7_eval_dir/tasks.jsonl',encoding='utf-8') if json.loads(l).get('skeleton_id')=='sk2_cl_tsign'];print(sorted(set(g['forget7B'])&set(t)))"
# 期望 ['cf4_cl_0067', 'cf4_cl_0069']
# ② 三方角色（读 §⑤e 自己的复跑命令，⛔ 非转述）：
grep -nE "BASE =|ARM =|CTRL =" logs/tmp/_mc4/_audit_12gaps_gold_and_5e.py
# 期望 BASE=_base_on_cf7.json · ARM=distill_v2_scale71_arm · CTRL=sweep_v3
```
**喂靶自证（准则 10）**：把 `forget7B` 换成 `forget3B`（= **R_nf4** 3B）⇒ ① 得 **`['cf4_cl_0061','cf4_cl_0064','cf4_cl_0070']`**（⛔ **非 `[]`**）⇒ **读数会变** ⇒ 判据**非恒真** ✓；
⭐ **且这次喂靶自己抓出 §0/§2/§5 的证据**：R_nf4 的 3B **也**有 cl_tsign 遗忘（3 项）⇒ §⑤e 的「非遗忘」只对 **R_bf16** 那份成立。
**独立通路（准则 07）**：`_audit_12gaps_gold_and_5e.py` 的 `base_ok ∧ arm_fail`（**R_bf16** 3B）输出逐字 `NONE` —— 与本件不矛盾：**同一条 3B 线，换臂身份就从 NONE 变 3 项**（[[work-style-identifier-name-is-not-its-scope]]）。

## §8 边界（准则 08）

- ⚠ **未核**：本仓**未跑** 7B 类内回放 ⇒ 本件只主张「**关它的理由无效**」，⛔ **不主张「回放一定有效」**。
- ⚠ `base-7B` 读数 = 贪心单跑（无采样方差）；`学生/12` = 4seed×3cf（cf5/6/7）。
- ⚠ 文献为**单篇**（引擎池 degraded，healthy 2/7 ⇒ ⛔ 不当「唯一文献」）。
