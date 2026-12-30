# 决策页 `_row_of` survived 分支 —— 与 ⑤A 一并裁

> 建档 **2026-09-19 01:25** · 状态 **待用户裁决** · 来源：`factor-audit-l01` 发现 + team-lead 复核
> **本页不改任何东西。** 代码与数据当前均未动。`@legacy` 仍为 **0 行**（见 `decision-5a-reject-tagging.md`）。
>
> ⚠ **2026-09-24 引用订正（⛔ 只改行号，未改任何主张 / 代码 / 数据）** —— 复核时逐条读源码，**3 处行号与真值不符**：
> ① **§0** 原 `migrate_357_bridge.py:93` ⇒ `_row_of()` 的 `def` 在 **`:92`**；⚠ **产生 `rejected@gen:{stage}` 的那条 f-string 在 `:103`**（原引用既没指到它、也没说清指的是哪个）。
> ② **§2 代码块**原 `factor_generator.py:476-489` ⇒ 真值 **`:518-528`**。
> 　⚠⚠ **原范围错得有意义**：`:476-489` 是 `output_contract` / `future_function` 两个**纯拒绝**块，**根本不含 PASS/NARROW 分支** ⇒ 照原引用去读，**读不到本页要证明的那段代码**。
> ③ **§3 表**原 `factor_generator.py:480` ⇒ 真值 **`:518-519`**（`:480` 是 `records.append(rec)`）。
> ④ **§2 内注释**：「★★ 两支**都**调」⇒ 实为 **`:527` 一次调用、两支【汇合】到它**（⚠ 不是两支各调一次）。
> ✅ **复核后确认无误的几条（未动）**：§1 的 `:92-110`（实测 `def` 在 **`:92`**、**函数体结束于 `:110`**，下一处 def 在 `:113`）· §2 的 `:35-36`（`migrate_357_bridge.py`：`# direction 从 rationale 语义推断…**非实测**` 那两行）· §2 的 `:32`（`JSONL` 硬编码）· `_load_jsonl():57-68`（fail-loud 输入形状校验）· `factor-357-migration-plan.md:36`（`survived, # 人审通过、进入观察`）· `factor_researcher.py:659` 逐字相符。
> ⚠⚠ **复核时我自己差点造一个【假缺陷】**：核 `:35-36` 时我**默认它指 `factor_generator.py`** ⇒ 读到的是 `# ── 常量 ──` / `DEFAULT_DB` ⇒ 一度判它错。**换通路（grep 那句话）才知它指的是 `migrate_357_bridge.py:35-36`** ⇒ 它**是对的**。
> ⭐ **这给「引用必须带符号名」补了更强的理由**：裸行号**不只在漂移时骗人** —— 它**让复核本身产生歧义**，连核它的人都会指向错的文件。⇒ **判据：引用写成 `符号名（文件:行）`，其中符号名是必需的、行号只是附注**（本项目 CLAUDE.md 已定此规则）。

---

## 0. 一句话

`scripts/migrate_357_bridge.py` 的 `_row_of()`（`def` 在 **`:92`**；⚠ **产生 `rejected@gen:{stage}` 的 f-string 在 `:103`**）**对存活候选没有分支** ——
一个 `verdict ∈ {PASS, NARROW}` 的候选会被**无条件写成 `rejected@gen:unknown`**（活因子记成死因子）。
今天 0 存活所以未击发，但**触发条件正是「跑出第一个存活因子」= 整件事的目标本身**。

---

## 1. 缺陷本体（已复核）

```python
# scripts/migrate_357_bridge.py:92-110
def _row_of(r: dict) -> tuple:
    stage = r.get("reject_stage", "unknown")     # ← 存活记录没有这个 key ⇒ "unknown"
    ...
        f"rejected@gen:{stage}",                 # ← 无条件写 rejected ⇒ rejected@gen:unknown
        f"[{stage}] {r.get('reject_reason','')}",
        json.dumps(_metrics_of(r), ...),
        r.get("ts", ""),
        ...
```

同函数还把 `direction`(经 `DIRECTION_INFER` 推断/默认 `"high"`)·`selection=0.1`·`horizon_days=5`·`params="{}"` **补空**。
对**被拒**候选，这些是**已声明的推断**（`:35-36` 自述「从 rationale 语义推断…**非实测**」），可接受；
对**存活**候选，它们**会被当成真值**（存活因子要进评估）。

## 2. ★ 为什么它**可达**（不是理论缺陷）

```python
# src/agent/factor_generator.py:518-528   (⚠ 2026-09-24 引用订正：原写 :476-489 —— 那段是纯拒绝块，不含本分支)
if v in ("PASS", "NARROW"):
    rec["status"] = "survived"
    rec["code"] = code
    self._save_survived(rec)          # 落单独文件
else:
    rec["status"] = "rejected"
    rec["reject_stage"] = "backtest"  # ← 只有 rejected 支设 reject_stage
    rec["reject_reason"] = f"verdict={v}"
    self._save_rejected(code)
self._audit(rec)                      # ★ :527 —— **一次调用、两支【汇合】到它** ⇒ 存活记录**也进**生成 audit jsonl
```

⇒ 存活记录**确实会进** `generation_audit.jsonl`（桥的**唯一**输入，硬编码于 `:32`），且**不带 `reject_stage`**。
⇒ **只要产出第一个 PASS/NARROW，桥必然误标。**

**当前状态**：`generation_audit.jsonl` **11 行全部带 `reject_stage`**（backtest 8 / future_function 1 / output_contract 1 / sandbox_runtime 1）⇒ 尚未击发。

## 3. ★★ 真正的障碍：`survived` 是同名异义（这是决定性的）

| 出处 | `survived` 指的是 |
|---|---|
| `factor_generator.py:518-519` | **回测** `verdict ∈ {PASS, NARROW}` —— **机器判的** |
| `factor-357-migration-plan.md:36` | `survived, # **人审通过**、进入观察` |
| `factor_researcher.py:659` | `"approved": "status IN ('approved','survived')"` ⇒ 表里 `survived` **= approved = 人审通过** |

⇒ **两个 `survived` 不是一回事。** 桥若把「回测 PASS」写成表里的 `survived`，
= **冒充「已过人审」**，是**更严重的伪造**（把「机器看过」说成「人审过」）。
⇒ **「写 `survived`」和「写 `rejected@gen:unknown`」两条路都是错的。**

## 4. 三个方案

### 方案 B：**响亮失败 / 跳过**（★ 推荐）

与**同文件既有惯例一致** —— `_load_jsonl():57-68` 就是为同一类问题建的：
> 「若上游哪天换了形状而适配器没跟上，必须**响亮失败**而不是静默写出畸形数据」

```diff
--- scripts/migrate_357_bridge.py
@@ def _row_of(r: dict) -> tuple:
 def _row_of(r: dict) -> tuple:
+    # 09-19: 存活候选**不该走这座桥**。桥的职责是「把被拒候选迁进表」;
+    # 而 (a) 表的 `survived` 语义 = **人审通过**, 与 generator 的
+    # `status="survived"`(回测 PASS/NARROW, 机器判)**同名异义** ⇒ 写进去 = 冒充人审过;
+    # (b) 写 rejected@gen:unknown 则把活因子记成死因子。
+    # 两条都错 ⇒ 按本文件 :57-68 的既有惯例, 响亮失败而不是静默写畸形数据。
+    if "reject_stage" not in r:
+        raise SystemExit(
+            f"[输入] ⚠ 候选 {r.get('name')!r} 无 reject_stage (status={r.get('status')!r}) —— "
+            f"这是**存活**候选, 桥的拒绝语义不适用于它。请为存活候选建专用摄取路径, "
+            f"不要用本桥。详见 docs/decision-row-of-survived.md")
     stage = r.get("reject_stage", "unknown")
```

| | |
|---|---|
| 优点 | **零伪造**；与同文件惯例一致；迫使存活候选走正确路径；改动 ~6 行、**今天 0 影响** |
| 缺点 | 存活因子暂不进表（但今天本就没有专门路径，**不损失任何东西**）|
| 判据 | 造一条 `{"name":"x","status":"survived"}` 无 `reject_stage` 的记录 ⇒ 桥**必须报错退出**，且表**不新增行** |

### 方案 A：加 `survived` 分支（status 写 `survived`）

| | |
|---|---|
| 问题 | **撞 §3 的同名异义** ⇒ 回测 PASS 冒充「人审通过」。**除非同时改表里 `survived` 的定义**，而那会波及 `factor_researcher.py:659` 的 `approved` 别名 |
| 判定 | ❌ 不推荐（需要先解决同名异义，属更大重构）|

### 方案 C：加 `survived` 分支 + 推断字段写哨兵

| | |
|---|---|
| 问题 | 表列全是 `NOT NULL`，哨兵值（如 `direction="unknown"`）需检查**所有消费者**是否认；且仍要解决同名异义 |
| 判定 | ❌ 不推荐（复杂度换不来收益）|

## 5. 推荐

**方案 B。** 三条理由：

1. **与同文件既有惯例一致** —— `_load_jsonl():57-68` 的 fail-loud 就是为「上游形状变了适配器没跟上」建的，这是**同一类问题**。
2. **零伪造** —— 撞项目第一病根「伪造值代缺失值」；而 A/C 都会引入新的语义伪造。
3. **存活因子本就不该走拒绝桥** —— 桥名 `migrate_357_bridge`，职责是把 jsonl 的**被拒候选**迁进表。
   一个 PASS/NARROW 的因子需要的是**评估**，不是「记录为被拒」。

**代价与它为什么可接受**：存活因子**暂不进表**。但今天 **0 存活** ⇒ 零损失；
且这条 fail-loud 会**在第一次出现存活因子时立刻点名要「专用摄取路径」** ——
这正是「**别把『可用而没用』伪装成『不适用』**」的正面做法。

## 6. 需要你回的（可与 ⑤A 一起给）

- **B**（推荐）：按上方 diff 改 `migrate_357_bridge.py`，我补一条测试 + 跑全量
- **A** / **C**：不推荐，若你要走需先解决 §3 的同名异义
- **都不做**：只在文档里记录，代码不动

> ⚠ 三个方案**都不产生 DB 写入**。执行前我会先确认 `generation_audit.jsonl` 仍 0 存活、`@legacy` 仍 0 行。
