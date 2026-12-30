# (乙)-c 前置轨迹键序 · 预注册（2026-10-13 · round-69c 裁后 · ⛔ 评测数出现前）

> ⭐ 本件 = (乙) 家族**第 3 个形状**：(乙)-b 把 `_trace` 放在**最后**（先答案后理由 = 事后合理化），
> (乙)-c 把 `_trace` 放在**第一个键**（先推理后答案 = **真正的 scratchpad 序**）。
> 上游 `mc4-distill-v2-yi-prereg-20261013.md`（(a) 散文）与 `mc4-distill-v2-yi-b-prereg-20261013.md`（(b) 蓝图·后置）
> **逐字节不动**（各自含 .sha256 旁挂哈希）；本件只登记**唯一变量 = 键序**。
> ⚠ 时刻：写作时 **(乙)-c 评测数【尚未出现】** ⇒ 本件在结果前冻结（准则：不做事后挑口径）。

## 1. 触发（外部顾问裁 · 逐字 · round-69c）

round-69c **总判**：**现在锁 v3 不合格** ⇒ 先测 (乙)-c。
**Q1 唯一结论**：(乙)-c 是【**合法未测杠杆**，未被覆盖】——理由：预注册只写「顶层 `_trace`、⛔ 不入 `fields`」，
**⛔ 未规定键序**；round-69 的「后置 trace 结构上不能给答案 token 提供计算条件」**只对 `[tool,args,_trace]` 有效**；
D-COT(overthinking) 未喂本任务靶只能算风险；§25(3B 内加算力) / §30(数据侧同分布) / §19/20(iwencai_news 轴) 均**不覆盖** cl_tsign 的键序。
**Q2**：若 (乙)-c **红** ⇒ 3B QLoRA 本子线**锁 v3**，训练线转「**更大模型 / 更强 teacher**」另一子线。

## 2. 处理（唯一自变量 = `_trace` 的**键序**）

| 臂 | 语料 | `_trace` 位置 | 生成序 |
|----|------|--------------|--------|
| (乙)-b | `distill_v2_corpus_yi_b` | **最后键** `[tool,args,_trace]` | 先答案、后理由 |
| **(乙)-c** | **`distill_v2_corpus_yi_c`** | **第一个键** `[_trace,tool,args]` | **先推理、后答案** |

- **逐字节对照**：(乙)-c = (乙)-b **除 `y_hard` 键序外全部相同**（tasks.jsonl / train_prompts.jsonl 逐字节拷贝；
  `_trace` 的文本内容一字不改）。自证：871 行 · 首键==`_trace` **871/871** · `parse_json_reply` **871/871** ·
  有序 `json.dumps` 与 (乙)-b **0 条相同**（⇒ 键序变化确已落盘）。
- **契约**：仍是**单个 JSON 对象**、`_trace` 仍是顶层键（⛔ 不入 `fields`）· ⛔ 无花括号/换行 · 冻结 scorer 只读必填键 ⇒ 契约安全（(乙)-a/b 已证顶层键被忽略）。
- **同 trainer / 同 config `full` / 同 seed 20261011 / 同 eval 集**；评测 = 冻结 `mc4_probe_eval.py --arms R_bf16` × cf5/6/7 ⇒ `_yi_arm_c/s20261011_evalcf{5,6,7}.json`。
- 生成器：`logs/tmp/_mc4/_mk_yi_c_corpus.py`（**确定性·离线**）。

## 3. 判决闸（复用 · ⛔ 不新造）

逐字复用上游 §3：`Δ_yi = mean_v(cand_ok − base_ok)/288 × 100`；
**DROP ⇔ Δ_yi ≤ −1.5 或任一 Δ_sub ≤ −1.5** · **SCALE ⇔ Δ_yi ≥ +1.5 且无 veto** · 否则 **FLAT**。
⚠ 试点 n=3（单 seed）⇒ ⛔ 不宣布 WIN、⛔ 不算 σ。基准 = `distill_v2_scale71_arm`（(乙)-b 同基准）。

## 4. 红判据（Q1 逐字 · **单输入 · 结果前冻结**）

**机制假说**：把 `_trace` 前置 ⇒ 模型**先写推理再定答案** ⇒ trace 段**真的算门**（`|t|<1 ⇒ 中性`），而非事后合理化。

- **单输入**：`cf4_cl_0065`（gold=中性；题面逐字写着「规则：|t|<1 ⇒「中性」；否则 te_ex>0⇒「看多」,<0⇒「看空」」）。
- **(乙)-c 【红】** ⇔ 生成时**首个答案字段 token 之前**的 `_trace` 段**仍直接吐「结:看多/看空」**，
  **且** trace 里**没有** `|t|` 数值与阈值 1 的比较 token（无形如「门:|t|=0.63<1」的步），
  **或** 最终 `label` 与后置 (乙)-b **同错**（=看多）。
- **(乙)-c 【绿】** ⇔ trace 首步含「门:|t|=<数><1⇒中性」（真算门）**且** 最终 `label` == 中性。
- 诊断量（报告须打，⛔ 非判决）：trace valid 率 · trace 是否含 `|t|` 比较 · 是否有截断。
- ⛔ 阈值不许事后改；`seed=20261011` · `MAX_NEW=256` · 评测 prompt 由 `build_prompt` 生成（⛔ 不含 `_trace`）全冻结。

## 5. 反证 / 未核（⚠ 不许把本件当结论）

- ⚠ **前置 ≠ 有效**：(乙)-b 证**后置**不能当 scratchpad；前置**能不能**当，必须实测（⛔ 不推理断言）。
- ⚠ **D-COT(2602.21786v1) 风险**：CoT 蒸馏致小模型 **overthinking 退化** —— 前置也可能只把答案提前、并加长输出。
- ⚠ **§25/§30/§19-20 不覆盖本轴**（前者=3B 内算力/数据侧/iwencai 轴），但**不排除**同一 3B 容量上限让 (乙)-c 也红。
- ⚠ **若 (乙)-c 红** ⇒ 按 round-69c Q2：本子线锁 v3，训练线转「更大模型/更强 teacher」子线（有独立预注册 + 单输入判据）。
- ⚠ **n=1 seed**：单点 ⇒ 不出 σ。

## 6. 相关

- 上游冻结件：`docs/mc4-distill-v2-yi-prereg-20261013.md`（(a)）· `docs/mc4-distill-v2-yi-b-prereg-20261013.md`（(b) 后置）
- round-69 系列顾问答：`docs/audit-20261013/deepseek-mc4-round69-yib-negative-20261013.md` · `…round69b…` · `…round69c…`
- 生成器：`logs/tmp/_mc4/_mk_yi_c_corpus.py` · 判决器：`logs/tmp/_mc4/_yi_pilot_verdict.py` · 红判据：`logs/tmp/_mc4/_yi_c_gate.py`
- 语料：`logs/tmp/_mc4/distill_v2_corpus_yi_c` · 臂：`logs/tmp/_mc4/_yi_arm_c/`
