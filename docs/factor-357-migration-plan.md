# #357 迁移方案：factor_generator(jsonl) → factor_hypotheses 桥接

> 承接「44→33」核查。#357 = 修 disjoint 登记簿：factor_generator 的 11 条候选落在
> `generated_factors/generation_audit.jsonl`，factor_researcher 的 6 条假设落在 `factor_hypotheses`
> 表，两者**无桥接**——generator 的候选从未进表，researcher 的 A1-A5 闸门从未作用于 generator 候选。

## 1. 两个闸门系统（核心缺陷 #3，V4.1flash 与用户都漏了）

用户提议的统一枚举 `{rejected@A1..A5, survived, promoted_to_layer1, pending}` 用的是
**researcher 的 A1-A5 闸门**，但 jsonl 的 `reject_stage` 用的是 **generator 的 4 闸门**——两套词汇
不匹配，不能直接套。

| 层 | 生产者 | 落点 | 闸门词汇 |
|---|---|---|---|
| 0 挖掘 | `factor_generator` | `generation_audit.jsonl`(11) | `reject_stage` ∈ {`backtest`, `future_function`, `output_contract`, `sandbox_runtime`} |
| 1 研究员化 | `factor_researcher` | `factor_hypotheses`(6) | `status` ∈ {`pending`, `rejected`, `approved`}（A1-A5 闸门**坍缩**成 `rejected`） |

实测 jsonl 的 4 个 `reject_stage` 值（`generation_audit.jsonl` 全文）：
- `backtest`（7 条）— verdict=FAIL，failed_gates 里有 A1 的同款闸门（test超额/net_t/DSR/置换）。
- `future_function`（1 条）— 未来函数：analyst_net_upgrade_momentum。
- `output_contract`（1 条）— NaN 占比 100% 无覆盖：insider_net_persistence。
- `sandbox_runtime`（1 条）— 沙箱超时：profit_revenue_gap。

**结论**：generator 的 `backtest`/`output_contract` 本质对应 researcher 的 **A1**（多闸门判决/数据契约），
`future_function` 对应 **A4**（作弊拦截），但 `sandbox_runtime` **在 researcher 无对应闸门**。
所以「rejected@A1..A5」不能无损映射 generator 的 4 闸门。

## 2. 统一枚举（完整词汇表，source:stage 形式，已落地）

**关键**：generator 的 `reject_stage`（4 闸）与 researcher 的 A1-A5 是**两套来源词汇**，必须带来源
前缀，否则 `backtest` 会与 researcher 的 A1（也是"回测失败"）混淆。最终落地枚举：

```
status ∈ {
  pending,                                # 待人审（两表原生）
  survived,                               # 人审通过、进入观察（等价 researcher approved）
  promoted_to_layer1,                     # 晋级 factor_library
  rejected@gen:backtest,                  # generator: 多闸门 verdict=FAIL
  rejected@gen:future_function,           # generator: 未来函数
  rejected@gen:output_contract,           # generator: NaN/无覆盖
  rejected@gen:sandbox_runtime,           # generator: 沙箱超时（researcher 无此闸门）
  rejected@res:A1,                        # researcher: 多闸门判决 FAIL（metrics.verdict.failed_gates）
  rejected@res:A4,                        # researcher: 作弊/冗余拦截 _screening
  rejected@res:schema,                    # researcher: schema 非法 / 回测崩溃 (_record_failed; 09-19 新增)
  rejected@legacy,                        # ⭐ 迁移期【推断】为 schema 类、来源未被直接记录
                                          #   （⚠ 2026-09-30 订正：原写「真正无法追溯」= 它【名字】的含义，
                                          #    而这是它【实际】的用法 ⇒ 按账本 A9 方案① 订正 ✓）
                                          #   ⭐ 「真·无从判定」是另一支：_resolve_rejected_status 的 row is None ✓
}
```

- **A1-A5 不逐一展开**：A2(预注册)/A3(展示)/A5(纪律 prompt) 是「流程步骤」非「拒绝阶段」，不进
  status 枚举。产生 `rejected` 的是 **A1(多闸门判决) · A4(作弊拦截) · `_record_failed`(schema/崩溃)**。
  > ⚠ **09-19 订正**：原写「只有 A1 与 A4 会产生 `rejected`」**已为假** —— `_record_failed` 是第三条路径，
  > 它此前**写裸 `rejected`** 故被漏计（`_screening` 与它都绕过了 `set_status` 的闸门）。
  > ✅ **已裁决（2026-09-30，账本 `A9`，用户授权裁）：取【方案①】—— 保持两个标签，
  > 订正 `@legacy` 的定义** ✓ ⚠ 原文（上方那段「未裁决」）保留在下方，⛔ 不删 ✓
  > ⭐ **裁决内容**：⭐ **两个标签各携带不同的【认识论地位】，这正是它们该分开的理由**：
  > · `rejected@res:schema` = 「**我们的代码**因 schema 失败写了这一行」⇒ ⭐ **知道**（写入方即当事方）
  > · `rejected@legacy` = 「旧行，来源**未被直接记录**，只是**从形状推断**是 schema 类」⇒ ⭐ **推断**
  > ⇒ ⛔ **方案②（统一成 `@res:schema`）被否**：⭐ 它会把**推断冒充成知道** ✓
  > ⭐ **方案③（改名 `@res:schema_inferred`）不取**：⚠ 那要动**数据**（改行）而当前**两边都是 0 行** ⇒
  > 收益为零、风险非零 ✓ ⚠ **可后置** ✓
  > ⚠ **代价（如实记）**：`status` 单列**不能直接 `GROUP BY` 聚合出「所有 schema 失败」** ——
  > 要聚合得用 `status IN ('rejected@res:schema','rejected@legacy')` 或 `LIKE 'rejected%'` ✓
  > 证据：`docs/evidence-20260919-review.md` 发现 ⑤A · 决策页 `docs/decision-5a-reject-tagging.md` ✓
  > ⛔ **原（未裁决）文**：新值 `rejected@res:schema`(写入侧) 与 `@legacy`(迁移侧) **语义重叠、标签不同** ——
  > 迁移标的是「历史来源不可考」，新写入标的是「本次 schema 失败」。是否有意分流，待定。
- 用户提议的 `rejected@A1..A5` 因此降级为 `rejected@res:A1` + `rejected@res:A4`。
- 历史 3 条 researcher 原始 rejected **可追溯到 `res:A1`**（实测 metrics.verdict.failed_gates 列的是
  A1 闸名 test超额/test扣费/train-test同号/子区间符号/置换p），非 `backtest` 也非 `legacy`。

## 3. 字段映射（jsonl → factor_hypotheses）

`factor_hypotheses` 现列：`[id, name, factor, params, direction, selection, horizon_days,
rationale, status, reject_reason, metrics, created_at, components, logic_score, semantic]`。

| jsonl 字段 | 表字段 | 映射规则 |
|---|---|---|
| `name` | `name` + `factor` | jsonl 无独立 factor 字段，`name` 即因子名 → 同时填 `factor`（去重后唯一） |
| — | `params` | jsonl 无 → 填 `{}`（补空） |
| — | `direction` | jsonl 无 → 填 `high`（默认，标注待补） |
| — | `selection` / `horizon_days` / `components` | jsonl 无 → NULL |
| `rationale` | `rationale` | 直迁 |
| `reject_stage` + `reject_reason` | `reject_reason` | 拼 `[{stage}] {reason}`（如 `[backtest] verdict=FAIL`） |
| `status`(jsonl 恒 rejected) | `status` | 映射 `rejected` → `rejected@{stage}`（见 §2） |
| `verdict`/`test_excess`/`test_t`/`coverage`/`failed_gates`/`novelty_*` | `metrics` | 打包 JSON |
| `ts` | `created_at` | 直迁 |
| — | `logic_score` / `semantic` | NULL（generator 未算） |

**注意 V4.1flash #6 已被纠正**：`factor_hypotheses` **已有** `status` 列，**无需 ALTER 加列**。
（审查者未实测 schema 就断言「需 ALTER 加 status 列」，用户已确认该纠正成立。）

## 4. 迁移步骤

1. **去重**：jsonl 11 条含 2 条 `accrual_quality`（`be2b99e3...` vs `4efa4f62...`，不同 rationale）
   → 迁移前按 `name` 去重，得 **10 唯一名**。
2. **迁移 10 条** jsonl → `factor_hypotheses`（按 §3 字段映射，status=`rejected@{stage}`）。
3. **表内 6 条保持**：`pending` 保持 `pending`；`rejected` 标 `rejected@unknown`（历史无法追溯阶段，
   除非 metrics 里有 failed_gates 可反推 A1）。
4. **重叠检查**：10 唯一 jsonl name vs 表内 6 行 name，取交集。若同名 → 合并（保留表内主记录，
   jsonl 记录作为 metrics 补充），否则双写。
5. **验证**：迁移后 `SELECT status, COUNT(*) FROM factor_hypotheses GROUP BY status` 应满足
   `总数 = 10 + 6 − 重叠数`，且无 `rejected`（裸）残留——全部 `rejected@{stage}` 或 `rejected@unknown`。

## 5. 完成后

- `factor_generator` 候选从此**直写 factor_hypotheses**（不再写 jsonl 旁路），或 jsonl 只作日志、
  `factor_hypotheses` 作唯一登记簿（单一事实源）。
- A4 闸门从此**也作用于 generator 候选**（此前 0 触发，因 generator 候选根本不进表）。
- 补 `factor_hypotheses` 的 `stage` 来源追踪：researcher 侧 `rejected` 落库时带上具体闸门名，
  而非坍缩成裸 `rejected`（否则未来又产生 `rejected@unknown`）。

## 6. 未决（留待实现时确认）

- 表内 6 行的 name 与 jsonl 10 唯一名的**实际重叠数**需实测（决定 `重叠` 变量）。
- `sandbox_runtime` 是否值得在 researcher 侧新增对应闸门（超时拦截），还是保留为 generator 独有。
