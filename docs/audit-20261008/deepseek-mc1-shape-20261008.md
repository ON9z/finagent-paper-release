# DeepSeek 顾问 · MC-1 落地形状（2026-10-08）

> 提问脚本 `scripts/_ask_deepseek_mc1_shape_20261008.py`（⛔ 未含任何凭据）。
> 带去的是读完落点源码后的三处冲突：C1 枚举缺「未测」态（与 `_row_bc_class` 的假阳性守卫冲突）；
> C2 `dead` 与 `reversed_significant` 同时成立而枚举是单值；
> C3 `direction_class` 是测量不是设计 ⇒ 不该手写进定义文件。
> 另：`_verdict` 11 闸全单边 ⇒ 判决层不产出方向 ⇒ 疑与 MC-2 有依赖。

## 问

问 DeepSeek（MC-1 落地形状 · 同一件事的后续）。你 10-08 裁过 MC-1：
「登记表加机读枚举 `direction_class`；消费者是回测编排器，读 `reversed_significant` 自动生成带
`parent_id` 的反向预注册候选，组合/风险层只消费已过验证的反向标签。」
我照你说的去读落点源码，读完发现**三处冲突**，⛔ 都不是我想偷懒，是源码里的既有守卫与你的枚举打架。
请你裁形状（⛔ 请各选一个，不要视情况）。

═══ 我读到的落点（全部一手，行号在括号里）═══
· 用户冻结面①逐字 = 「`factor_library.FACTORS[*]` 加 `direction_class` 枚举 + 一个非测试消费者（回测编排器）」。
· `FACTORS[name]`（factor_library.py:818 起）每条是**纯定义**：
  {description, available_since, params, compute, unit, inputs} —— ⛔ 没有任何经验判决字段。
· `FACTOR_DIRECTION`（:1364，48 条 high/low）是**a-priori** 方向登记，⛔ 不是经验判决。
  本仓自己的规矩 `docs/factor-direction-flip-probe-20261008.md` §4 逐字：「⛔ **方向是 a-priori 的** …
  见测试结果再翻 = post-hoc」。
· `factor_registry.py` 已有**六状态**（live/observing/wired/dead/untested/filter）+ `VERDICT_TO_STATE`
  （PASS/NARROW/FAIL → observing/observing/dead, :411）+ `record_verdict()`（:429）。
  ⚠ 但 `record_verdict` 在 `src/` 里**零非测试调用者**（只有自身 CLI + tests/test_factor_registry_verdict.py）。
· `factor_researcher.run()`（:606）= **回测编排器**：propose → 筛 → 回测 → `INSERT INTO factor_hypotheses`。
  ⚠ 它**从不**调 `record_verdict`，也**从不**把方向写进任何登记表。
· `factor_backtester._verdict`（:1116）的 11 道闸**全是单边**：
  闸① 逐字 = `te_ex > 0 and abs(te_t) >= 2`（:1139）。
  ⇒ ⭐ **一个显著为负的因子，今天在判决层【与「无 alpha」不可区分】** —— 它只会被报成普通 FAIL，
     而**方向根本没有被产出**。
· `preregistry._REQUIRED`（:54）= (dimension, construct, factor, windows, direction,
  construct_semantics, construct_impl_check, tier, construct_data_check) —— ⛔ **没有 `parent_id`**；
  且它是 **append-only + 链式哈希**（`docs/v3-preregistry.jsonl` + `.chainhash`）。
· 已有的同型守卫（⛔ 这条最关键）：`factor_researcher._row_bc_class`（:866）把行分成
  **measured / zero_object / math_impossible / legacy_unlabeled**，docstring 逐字：
  「⚠ 这是「零对象 vs 测了没翻」不混淆的**唯一**关口 …… **绝不能**因「没有 zero 标记」就倒推成「已测」
   —— 那正是本模块要防的**假阳性（把未测量报成已测量）**」。

═══ 三处冲突（⛔ 全部有源码出处）═══
C1. **你的枚举没有「未测」这一态。**
    你的 5 值 = {as_registered, reversed_significant, near_zero, narrow_true, dead}。
    ⚠ 一个**从未回测过**的因子（本仓大量存在）该落哪个？落 `near_zero` 吗？
    ⇒ 那正是 `_row_bc_class` 逐字要防的「**把未测量报成已测量**」。
    ⚠ 实测：`factor_registry.seed()` 的规则是「有 DEAD_EVIDENCE 落 dead，无证据的留 **untested**」
    ⇒ **本仓自己的枚举里有 `untested`**，而你的没有。
C2. **`dead` 与 `reversed_significant` 会同时成立，而枚举是单值。**
    实测 `DEAD_EVIDENCE["bm_ttm"]` 逐字：「竞赛池: FAIL×3, 逐 horizon **净 t 全为负**(h5 −2.219 …)
    ⇒ **反向**」⇒ 它**既是 dead（value 已证伪）又是反向**。
    ⇒ 单值枚举存不下「两个都真」。该取哪个？还是它本来就该是**集合/位图**？
C3. **形状：手写字面量 vs 派生。**
    你的架构说「登记表加机读枚举」+ 用户冻结面说落在 `FACTORS[*]`。
    ⚠ 但 `direction_class` 是**测量结果**，⛔ 不是设计决定（对比 `FACTOR_DIRECTION` 是 a-priori = 设计决定，
       手写正当）。本仓自己的两条教训：①「**人手维护的数必然腐烂**⇒写命令别写数字」
       ②「一个「刚做完」的测量是**时点量**不是**状态量**……把时点量写成状态 ⇒ 它一分钟内就变假」。
    ⇒ 手写 48 条的 `direction_class` 字面量 = 把**会变的测量**固化进**定义文件**。

═══ 请你裁（各选一个）═══
Q1. 枚举要不要加 `untested`（或别的名字）当第 6 值？(a) 加；(b) 不加，用别的办法表达未测（请点名）；(c) 别的。
Q2. `dead` 与 `reversed_significant` 同时成立时：(a) 单值 + 明写优先级（请点名谁优先）；
    (b) 改成集合/位图（请点名形状）；(c) 别的（请点名）。
Q3. 形状：(a) `FACTORS[*]` 手写字面量（照用户冻结面字面）；(b) `FACTORS[*]` 带字段但**由生产者填**，
    ⛔ 不手写；(c) 派生访问器（仿 `factor_direction(name)`）从权威源读；(d) 别的（请点名）。
    ⚠ 若选 (a) 或 (b)，请点名**权威源**是谁 —— 是 `factor_hypotheses` 表（实测）、
    `factor_registry.DEAD_EVIDENCE`（散文）、还是别处？
Q4. 消费者落点：(a) `factor_researcher.run()` 内，读到 `reversed_significant` 就 append 一条反向候选到
    `preregistry`（⚠ 需给 `_REQUIRED` 加 `parent_id`，而它是**链式哈希 append-only**）；
    (b) 别的落点（请点名）。⚠ 以及：给链式哈希表加字段，安不安全（哈希是对整个 entry 算的）？
Q5. 依赖关系：`_verdict` 闸① 逐字是单边 `te_ex > 0` ⇒ **方向没有被产出**。
    而 MC-2 逐字要改的正是「判决闸由单边改为**双侧 BH + 按符号宣布方向**」。
    ⇒ **(a) MC-1 依赖 MC-2 先落地**（否则 `reversed_significant` 没有权威来源，只能从 `res["test"]["excess_t"]`
      的符号自行推导 = 又一个自编尺子）；(b) 不依赖，可各自独立落地（请点名 MC-1 从哪取符号）；
    (c) 别的（请点名）。请你明确表态。


## 答（逐字，⛔ 未改一字）

我裁如下，**不视情况**：

| 问题 | 裁决 |
|---|---|
| Q1 | **(b)**：不把 `untested` 加进 `direction_class`；未测用 `factor_registry.registry_state="untested"` 表达。 |
| Q2 | **(c) 别的：拆轴**。`dead` 不进 `direction_class`；`dead` 留在 `factor_registry` 六状态。 |
| Q3 | **(c) 派生访问器**。权威源 = MC-2 扩展后的 `factor_registry.record_verdict()` 机读记录；不是 `DEAD_EVIDENCE` 散文。 |
| Q4 | **(a)**：落点在 `factor_researcher.run()`；但先 `record_verdict`，再 append `preregistry`。`parent_id` 条件必填，链式哈希才安全。 |
| Q5 | **(a)**：MC-1 依赖 MC-2 先落地。 |

---

### Q1：不加 `untested` 进 `direction_class`

未测不是方向类。把它塞进 `direction_class` 会和 `factor_registry.registry_state="untested"` 形成双源，迟早腐烂。

所以形状是：

```text
direction_class ∈ {as_registered, reversed_significant, near_zero}
registry_state  ∈ {live, observing, wired, dead, untested, filter}
```

一个从未回测的因子：

```text
registry_state = "untested"
direction_class = null / absent
```

⛔ 绝不能落 `near_zero`。这正是 `_row_bc_class` 要防的“把未测量报成已测量”。

另外，按你们已有 `VERDICT_TO_STATE`，`NARROW → observing`。所以 `narrow_true` 如果表示 NARROW 判决，也应归 `factor_registry` 的 verdict/state，不塞进 `direction_class`。最终 `direction_class` 只留三个真正方向测量值。

---

### Q2：`dead` 与 `reversed_significant` 不放在同一枚举

选 **(c) 拆轴**。

`dead` 是生命周期/判决状态，`reversed_significant` 是方向测量。它们本来就不是同一轴。

所以 `bm_ttm` 应表示成：

```text
direction_class = "reversed_significant"
registry_state  = "dead"
```

读法：

- 消费者要生成反向候选：只看 `direction_class == "reversed_significant"`。
- `registry_state == "dead"` 只说明**原因子**已证伪，不否决反向候选。
- 组合/风险层只消费反向候选**自己过验证后**的反向标签，不直接消费父因子的 `reversed_significant`。

不选单值优先级，因为优先级会永久丢信息。也不选位图，因为位图是在保留错误的轴混合；这里应该直接拆轴。

---

### Q3：不手写 `FACTORS[*]`，用派生访问器

选 **(c)**。

`FACTORS[*]` 保持纯定义：`description / available_since / params / compute / unit / inputs`。不要往 48 条里手写 `direction_class` 字面量。`direction_class` 是测量结果，不是设计决定。

新增派生访问器，例如：

```python
factor_library.direction_class(name) -> "as_registered" | "reversed_significant" | "near_zero" | None
```

权威源：

```text
MC-2 扩展后的 factor_registry.record_verdict() 机读记录
```

不是：

- `factor_registry.DEAD_EVIDENCE` 散文；
- `factor_hypotheses` 原始表本身。

`factor_hypotheses` 是证据/审计层，可以用来回填 registry，但消费者不直接读它。`DEAD_EVIDENCE` 只能做一次性迁移种子；一旦写入 registry，运行时只读 registry。

所以用户冻结面的“`FACTORS[*]` 加 `direction_class`”我裁为：**在 `factor_library` 暴露派生访问器**，不是把会变的测量固化进定义文件。

---

### Q4：消费者落点选 `factor_researcher.run()`，但顺序要先写 registry

选 **(a)**。

顺序必须是：

```text
_verdict 产出双侧判决 + 符号
        ↓
factor_registry.record_verdict(..., direction_class=...)
        ↓
读 direction_class
        ↓
若 == "reversed_significant"
        ↓
append 反向候选到 preregistry，带 parent_id
```

`preregistry` 加 `parent_id` 的安全性：

**安全，但必须条件必填。**

- `parent_id` 只对 `kind == "reverse_candidate"` 的新 entry 必填。
- 旧 entry 不补字段、不重写、不改变 canonical JSON。
- `_REQUIRED` 拆成：base required + reverse_candidate 条件 required。
- 哈希是对整个 entry 算的，所以新 entry 的哈希天然包含 `parent_id`；旧 entry 序列化不变，旧链仍验签通过。

⛔ 如果直接把 `parent_id` 加进全局 `_REQUIRED`，旧 entry 会因缺字段验签失败，链断。

风险层边界也要写死：MC-1 只生成反向预注册候选，不把父因子的 `reversed_significant` 直接当反向标签。反向标签必须等反向候选自己过验证。

---

### Q5：MC-1 必须依赖 MC-2 先落地

选 **(a)**。

当前 `_verdict` 闸①逐字是：

```python
te_ex > 0 and abs(te_t) >= 2
```

这是单边。显著为负的因子今天只会被报成普通 FAIL，**方向没有被产出**。

MC-1 如果要读 `reversed_significant`，就必须先有 MC-2 的双侧 BH + 按符号宣布方向。否则只能从 `res["test"]["excess_t"]` 自行取符号，那就是又一个自编尺子。

所以明确表态：

```text
MC-2 先落地。
MC-1 后落地。
MC-1 只消费 MC-2 产出的权威 direction_class。
```
