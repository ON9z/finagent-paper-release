# 决策页 ⑤A —— 拒绝标签：`@res:schema`(写入侧) vs `@legacy`(迁移侧)

> 建档 **2026-09-19 01:20** · 状态 **待用户裁决** · 来源：独立复核发现 ⑤A（`docs/evidence-20260919-review.md`）
> 本页**不改任何东西**，只把选择摆清楚。**代码与数据当前均未动。**

---

## 0. 一句话

同一个语义（「因 schema 非法 / 回测崩溃被拒」）在**两处**被贴上了**两个不同标签**。
但实测显示**两边分支今天都不产出任何行** ⇒ 这不是一个「会出错」的问题，是一个**「哪种说法更诚实」**的问题。

---

## 1. 事实（全部实测，附时刻）

### 1.1 数据现状 @2026-09-19 01:18:30

```
全库 factor_hypotheses = 17 行
  rejected@gen:backtest          8
  rejected@res:A1                6
  rejected@gen:sandbox_runtime   1
  rejected@gen:output_contract   1
  rejected@gen:future_function   1
  ─────────────────────────────────
  rejected@legacy        = 0      ← 迁移侧目标：空
  rejected@res:schema    = 0      ← 写入侧目标：空
  rejected@res:A4        = 0
  裸 rejected            = 0
```

**⇒ 两个分支都是休眠的。** 无论选哪个方案，**影响的现有行数都是 0**。

### 1.2 有没有下游依赖这个区分？—— **没有**

| 消费者 | 怎么用 status |
|---|---|
| `factor_researcher.py:655` (`report()` 的 `_ALIAS`) | `"rejected": "status LIKE 'rejected%'"` —— **前缀匹配，不区分** |
| `factor_researcher.py:374` (`_past_results_text`) | `st.startswith("rejected")` —— **不区分** |
| `family_wise.py` | 按 `metrics IS NOT NULL` 过滤 —— **根本不读 status** |
| dashboard / web_server / memory_auditor | 零引用 |
| DDL | **无 CHECK 约束** |

**⇒ 没有任何代码会因为这两个标签不统一而行为不同。**

### 1.3 两处的实际写法

**写入侧**（`src/agent/factor_researcher.py`，09-19 改）：
```python
ST_REJECT_SCHEMA = "rejected@res:schema"   # :801  _record_failed: schema 非法 / 回测崩溃
ST_REJECT_A4     = "rejected@res:A4"       # :802  _screening: A4 作弊 / 冗余拦截
```

**迁移侧**（`scripts/migrate_357_bridge.py:179-182`，09-17 已执行）：
```python
n_legacy = conn.execute(
    "UPDATE factor_hypotheses SET status='rejected@legacy' "
    "WHERE status='rejected' AND metrics IS NULL"
).rowcount
```
其上方注释（`:171`）自述：**`_record_failed → schema 非法 / 回测崩溃, metrics 为 NULL → legacy`**

**⇒ 关键点：迁移脚本的注释承认它知道这一行的来源是 `_record_failed`，却仍贴 `@legacy`。**

---

## 2. 争论的实质

复核员的表述：「同一语义、两个标签」= 口径混用。
支持「②统一」的推理：既然迁移侧自己都写明这一支就是 `_record_failed`，那它就是 `@res:schema`，贴 `@legacy` 是**用错了轴**。

**但还有一层**：两个标签其实各自携带**不同的认识论地位**：

| 标签 | 它断言的是什么 | 强度 |
|---|---|---|
| `rejected@res:schema` | 「**我们的代码**因 schema 失败写了这一行」| **知道**（写入方即当事方）|
| `rejected@legacy` | 「这是一条**旧行**，其来源**未被直接记录**，只是**从形状推断**是 schema 类」| **推断** |

`_resolve_rejected_status` 的 `row is None` 分支（`:835`）返回 `@legacy` —— 那一支才是真正的「**无从判定**」，
与「推断为 schema」**不是同一件事**。

**⇒ 所以问题其实是**：`@legacy` 这个标签被**当成两种东西**用了 ——
(a) 「来源不可考」（真·未知） 与 (b) 「迁移期推断为 schema 类」。**(a) 是它名字的含义，(b) 是它实际的用法。**

---

## 3. 三个方案

### 方案 ①：保持两个标签，但**订正 `@legacy` 的定义**（**零代码改动**）

把「`@legacy` = 真正无法追溯」订正为「**`@legacy` = 迁移期推断，来源未被直接记录**」，
并在文档与注释里写清 `@res:schema`(知道) 与 `@legacy`(推断) 的分工。

| 改动 | 内容 |
|---|---|
| 代码 | **无** |
| 数据 | **无** |
| 文档 | 改 `_resolve_rejected_status` docstring + `migrate_357_bridge.py:171` 注释 + `factor-357-migration-plan.md` 的枚举块 |
| 影响行数 | 0 |

**优点**：零风险；保留了「知道 vs 推断」这一真实差异；`@legacy` 名副其实（确实是「非直接记录」下的产物）。
**缺点**：`status` 单列不能直接 `GROUP BY` 聚合出「所有 schema 失败」；要聚合得用 `status IN ('rejected@res:schema','rejected@legacy')` 或干脆 `LIKE 'rejected%'`。

### 方案 ②：**统一为 `@res:schema`**，`@legacy` 只留给真·未知

```diff
--- scripts/migrate_357_bridge.py
@@ 三分映射 @@
-                "UPDATE factor_hypotheses SET status='rejected@legacy' "
+                "UPDATE factor_hypotheses SET status='rejected@res:schema' "
                 "WHERE status='rejected' AND metrics IS NULL"
```
```diff
--- src/agent/factor_researcher.py  (_resolve_rejected_status)
@@
     if row is None:
         return "rejected@legacy"          # 真·无从判定 —— 保留
     reason_raw, metrics_raw = (row[0] or ""), row[1]
     if "作弊" in reason_raw:
         return "rejected@res:A4"
     if metrics_raw is None:
-        return "rejected@legacy"
+        return "rejected@res:schema"
     return "rejected@res:A1"
```
```diff
--- tests/test_rejected_status_enum.py  (2 处断言锁的是 @legacy)
-    (("【schema非法】horizon<3", None),  "rejected@legacy"),
+    (("【schema非法】horizon<3", None),  "rejected@res:schema"),
```

| 改动 | 内容 |
|---|---|
| 代码 | `migrate_357_bridge.py` 1 行 + `factor_researcher.py` 2 处 + 测试 2 处断言 |
| 数据 | **0 行**（`@legacy` 现为空，未来也不会再产生）|
| 风险 | 改的是**已执行过的**迁移工具；改测试断言须先问「测试错还是生产错」—— 此处是**口径变更**，非缺陷 |
| 影响行数 | 0 |

**优点**：一个语义一个标签；`status` 列可直接聚合；`@legacy` 语义纯净。
**缺点**：丢了「知道 vs 推断」的区分 —— 而这区分**有其价值**（迁移推断可能错，新写入不会错）。

### 方案 ③（**折中，可后置**）：**保留区分，但把 `@legacy` 改名为 `@res:schema_inferred`**

让两个标签**都能表达 stage**，同时用后缀保留认识论差异。

| 改动 | 内容 |
|---|---|
| 代码 | 同 ②的量，但目标值是 `rejected@res:schema_inferred` |
| 数据 | 0 行 |
| 代价 | **新增一个枚举值** ⇒ 要同步 3 处口径（这就是 09-19 刚踩过的坑：`@res:schema` 加进来时，两份文档 stale 了）|

**⇒ 我不推荐 ③**：它用一个**新枚举值**换一个**已有的区分**，而新增值的同步成本是实测过的高。

---

## 4. 推荐

**推荐 方案 ①（零代码改动，只订正文档与注释）。理由三条：**

1. **两个标签并非「同一语义」** —— 它们的断言强度不同（**知道** vs **推断**），这是真实差异，不是口径混用。
   复核员的表述成立的部分是：**迁移侧的注释把「推断」说成了「知道」**，这个**表述**该改，而不是标签该改。
2. **零操作影响** —— 两边分支均休眠（各 0 行），且**无任何下游区分二者**。为 0 行数据动一个已执行过的迁移工具，收益与风险不成比例。
3. **符合项目自己的第一病根教训** —— 「**伪造值代缺失值**」。若把推断结果贴上「确知」的标签，正是这一类。

**何时应该改口选 ②**：如果将来**真的需要按 stage 聚合**（例如统计「schema 类失败占拒绝总数多少」并跨期比较），
那时 `status IN (…)` 的写法会成为负担 ⇒ 再统一不迟，且届时 `@legacy` 若仍为 0 行，改动成本与今天一样。

---

## 5. 需要你回的（一句话即可）

- **①**（推荐）：只订正文档，代码不动
- **②**：统一为 `@res:schema`，我按上面的 diff 改 3 个文件 + 跑测试
- **③**：改名 `@res:schema_inferred`（我不推荐，说明见上）

> ⚠ 无论选哪个，**本页不产生任何对 DB 的写入**。选 ②/③ 时我也会先确认 `@legacy` 仍为 0 行再动。
