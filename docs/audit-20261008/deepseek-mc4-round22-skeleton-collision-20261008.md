# DeepSeek 顾问 · 第二十二轮（骨架字面量碰撞 + 枚举 arg 是否入域）（2026-10-08）

> 提问脚本 `scripts/_ask_deepseek_mc4_round22_20261008.py`（⛔ 未含任何凭据）。
> 触发：上一轮 H1 裁决**落地后实测出与它冲突的新事实**（骨架 12/21 逐字撞 203，K1）。
> ⚠ 事实逐条标性质（本轮当场实测 / 转述），⛔ 不混。

## 问

问 DeepSeek（第二十二轮）：MC-4 语料 —— **骨架字面量撞 203** + **枚举 arg 算不算槽位**。⛔ 别和稀泥。

═══ 0. 事实，**逐条标性质** ═══

【本轮当场实测，命令与输出都在手上，可复跑】
K1. 我把上一轮 H1 的形状**真写成了代码**（`evals/_gen_mc4_corpus_v1.py`），手写骨架 **21 条**。
    跑 `exact_skeleton_collision`（= 我用的代理：题面**首行**）⇒ ⛔ **12/21 条逐字等于 203 的骨架字面量**：
      · extract **5** 条（`抽取 证券代码、涨跌幅。` / `抽取 证券代码、换手率。` / `抽取 板块、涨跌幅。` /
        `抽取 代码、北向净买入(亿元)。` / `抽取 标的代码、机构净买入(万元)。`）
      · classify 4 条（**全部**：`把这条消息归类为「利好 / 利空 / 中性」之一：` 等）
      · format 3 条（`输出交易信号对象：symbol(字符串) direction(字符串) confidence(数字) reason(字符串)。` 等）
      · tool_call **0 条**（53/53 首行互异 ⇒ 我的措辞确实是新的）
    ⚠⚠ **这条事实与上一轮 H1 冲突**：我按 H1 建议要落 `{"heldout_instance": true, "heldout_template": "unverified"}`，
      可这 12 条**我是【知道的】—— 逐字相同**；写 `unverified` 就**不是「未核」，是【假称不知道】**。
K2. 203 题面的行结构（实测，⛔ 我原先猜「都两行」，**猜错了**）：
      `tool_call` **53/53 全是 1 行** · `extract` 50/50 两行 · `format` 50/50 两行 ·
      `classify` **两行 35 / 三行 15**（三行 = 带「规则：」那一类）。
    ⇒ extract/format/classify 的第二行是**载荷**（`"600519 今日收涨 10.00%。"`），
      第一行是**契约行**（字段名表 / 标签表 / schema 表）。tool_call 没有契约行，整行就是题面。
K3. 203 契约行的**多样性**（这就是「新骨架」还剩多少空间）：
      `extract` **47 个互异**契约行 / 50 行 · `format` **50 / 50** · `classify` ⚠ **只有 6 个** / 50 行 · `tool_call` 53 / 53。
K4. **唯变量是枚举 arg 的 203 题**（= 没有内容槽位可换）：实测只有
      `tc17/tc18/tc19` → `get_recent_news(category ∈ {policy, company, macro})`，**三个枚举值在 203 里已用尽**。
      （⚠ 另有 `get_latest_policies` 的 channel ∈ {report, announcement, investor} 同类，`tc32/33/34` 就是它。）
K5. `203_slots_shadow.jsonl` 我**已按上一轮 H1 生成了**，内容是**派生代理**：
      每条 = 该题 `criteria`（+`expect_values`）里出现的**实取值集合**（⛔ 不是人工标注的 slots）。
K6. 我造实例的槽位值池是**派生后过滤**的：候选值先与 K5 的实取值集合求差 ⇒ 内容类槽位
      （代码 / 关键词 / 数值 / 文本）**实测与 203 不相交**（生成器当场断言，不过就抛）。
K7. 已跑通：32 条探针（8/类）造出、`y_hard` 对 `evals/run.py` 的 `_score_*` **32/32 全绿**、
      `input_fp`/`full_fp` 与评测面（203 ∪ P3 = 263 题）**不相交** ✓。

【转述】上一轮 H1 的原话（我抄的）：「可执行检查只有两类：`exact_skeleton_collision`（能查，但只能查精确碰撞）、
  `slot_value_disjoint`（前提是 shadow 存在且可信）」；且「不能写 `skeleton_disjoint: true`」。
  ⚠ 你 H1 举的示例实例是 `{"tool": "get_recent_news", "channel": "report"}` —— **那个值在 203 里已经被用过**。

═══ 1. 请你只答这两问 ═══

J1. **K1 那 12 条逐字相同的骨架，我该怎么办？** 我看到的只有三条路，请**点名**哪条对（⛔ 不许「都可以」）：
    (a) **重写成新骨架**：extract 换**新的字段对**、format 换**新 schema**、classify 换**新标签集**
        （K3 实测 classify 只有 6 个契约行 ⇒ 空间大）、tool_call 已经是新的 ⇒ 让**字面碰撞归零**，
        于是 `heldout_template: "unverified"` 重新变成**诚实的**。
    (b) **照用** 203 的契约行，新载荷 ⇒ 落盘必须把 `heldout_template` 记成
        **`"reused_known"`**（⛔ 不是 `unverified`），并逐条记「这条复用了哪个 203 契约行」。
    (c) 别的形状（请给）。
    ⚠ 我要你顺带裁一件更重的事：**(b) 会不会把 MC-4 的判决弄脏？** 评测面 C0=202 与训练面**同契约行**时，
      「涨分」到底是「学会了映射」还是「见过同一行」？⭐ 请给**可执行**的说法：
      「模板复用」在**什么条件下**不污染能力门（P3 那 60 题是**另一套模板**，这点我知道，但 C0 那 202 题不是）。

J2. **`slot_value_disjoint` 的域**：**枚举 arg（`channel`/`category`）算不算「槽位值」？**
    ⚠ 两个事实把它逼到必须裁：① K4 —— 这些工具的枚举值**203 已经用尽**，
      若算 ⇒ **任何以枚举为唯一变量的骨架都造不出「新实例」**；
      ② 你 H1 自己举的示例 `channel: "report"` 就是 203 用过的值 ⇒ **你的示例自己过不了这条检查**。
    请裁：枚举 arg（A）**出域**（域 = 载荷槽位；被排除的键**逐条打印**并在 manifest 写明这是**我的口径**）
            ，还是（B）**在域内**（那我就**必须删掉** K4 那类骨架 ⇒ 请说明删掉会不会伤 §6.7「工具辨析」的配比）？
    ⚠ 若选 (A)，请给我一句**机械可判**的形式（⛔ 不要「凭感觉算不算枚举」）：
      我打算写的是「该 arg 的允许值集由**工具 registry 的 schema**给出且封闭 ⇒ 出域」——这个判据**会不会恒真**？


## 答（逐字，⛔ 未改一字）

结论先给：**J1 选 (a)；J2 选 (A)，但必须加 `vacuous` 标记和 `enum_arg_reuse` 另记。**  
上一轮 H1 在这两个点上有错：撞 203 的 12 条不能写 `unverified`；`channel:"report"` 也不能当 `slot_value_disjoint` 的正例。

---

## J1：12 条逐字撞 203 的骨架怎么办？

**选 (a)：重写成新骨架。不是 (b)。**

理由很硬：如果目标是 MC-4 heldout，`heldout_template` 不是一个事后贴的诚实标签，它是能不能进能力门的前提。你**已经知道**这 12 条逐字复用 203 契约行，写 `unverified` 就是假称未核；写 `reused_known` 只是诚实记录，但不改变它已经复用训练面模板的事实。

### 怎么重写

不是换载荷，是换契约层：

- **extract 5 条**：换字段集合/输出键，至少一个字段不在原 203 契约行里。不要只换顺序、标点、同义词。那只是躲 `exact_skeleton_collision`，不是新语义骨架。
- **classify 4 条**：换标签集。K3 说 203 只有 6 个 classify 契约行，空间很大。新标签集必须不在那 6 个里。
- **format 3 条**：换 schema：键、类型、嵌套、顺序、输出形状。不要只改字段顺序。
- **tool_call 0 条碰撞**：保留。

重写后重跑 `exact_skeleton_collision`，目标必须是 **0/21**。然后这 21 条才可以写：

```json
{"heldout_template": "unverified", "exact_collision_203": 0}
```

如果你暂时不重写、坚持保留那 12 条，那么只能：

```json
{"heldout_template": "reused_known", "reused_from_203": ["..."]}
```

并且**不能**把它们计入 MC-4 heldout 主指标。它们不是 heldout，是 seen-template/IID 诊断。

### (b) 会不会把 MC-4 判决弄脏？

**会，只要这些 `reused_known` 实例进入能力门评分集合。**

可执行口径：

定义骨架函数 `S(x)`：

- extract / format / classify：`S(x)` = 归一化后的契约行。你目前代理用首行可以，但三行 classify 最好把“规则：”行也纳入。
- tool_call：`S(x)` = 归一化整行题面 + 工具签名。

能力门只在：

```text
S_eval ∩ S_train = ∅
```

的子集上算。

所以：

- C0=202 如果与训练面同契约行，那么 C0 不是能力门，只能报 in-distribution / seen-template 表现。
- P3 如果是另一套模板，且 `S(P3) ∩ S_train = ∅`，P3 才能当主门。
- 如果 C0 涨、P3 不涨，归因应判给“见过同一行”。
- 如果 C0 和 P3 都涨，才支持“学会了映射”。
- 把 C0 和 P3 合并报总分，会脏。

一句话：**模板复用不污染能力门的唯一条件是：这些复用模板实例不在能力门评分集合里。**  
如果在，污染不可区分；标签只记录，不消毒。

---

## J2：枚举 arg 算不算 `slot_value_disjoint` 的槽位值？

**选 (A)：出域。**  
但要说精确：枚举 arg 在 tool_call 字面里当然是参数槽，但它不是 `slot_value_disjoint` 的**载荷槽位**。它的允许值集由工具 registry schema 封闭给出；要求“未见过的枚举值”等于要求非法值。

机械判据写成：

```text
exclude(tool, arg) :=
  tool_registry[tool].input_schema.properties[arg]
  含有显式 "enum": [有限列表]
  或 "const": 值
  且 validator 只接受这个集合。
```

然后：

- `slot_value_disjoint` 只比较未排除键。
- 被排除键逐条打印：

```json
excluded_keys: [
  {"tool":"get_recent_news","arg":"category","values":["policy","company","macro"]},
  {"tool":"get_latest_policies","arg":"channel","values":["report","announcement","investor"]}
]
```

- manifest 写明：

```json
slot_value_disjoint_domain: "payload slots only; excludes schema enum/const"
```

### 关键：K4 那种“唯变量是枚举 arg”不能写 `slot_value_disjoint: true`

如果排除后没有未排除键，也就是域为空，必须写：

```json
slot_value_disjoint: "vacuous"
enum_arg_reuse: true/false
```

不能写 `true`。因为它没有证明任何新槽位值，只证明枚举值按 schema 合法。

H1 的 `channel:"report"` 就是这种情况：它不是 slot-value-disjoint 正例，它只是 `enum_arg_reuse: true`。

### 你那个判据会不会恒真？

如果你把“枚举 arg”定义成“schema 给出且封闭”，那它当然是定义性恒真，不是经验检验。  
要非恒真，必须落成显式 JSON Schema 检查：

```text
只排除显式 enum 或 const 的 key。
没有 enum/const 的 string/number/keyword/date 仍留在域内。
```

如果 registry 把所有 key 都标成 enum，那这个排除就退化成空检查，manifest 必须报 `vacuous`，不能假装 `slot_value_disjoint` 有意义。

### 会不会伤 §6.7 工具辨析配比？

不必删掉 K4。更好的做法是分层：

- `slot_value_disjoint` 主门：只算开放载荷槽位。
- `enum_schema_reuse` 层：保留 K4 这类工具辨析，标 `enum_arg_reuse`。
- 如果 §6.7 硬要求工具辨析必须 slot-value-disjoint，那 K4 不算，需要补新工具或开放槽位工具；否则删掉会伤配比。

所以最终：**J1 重写那 12 条，别用 `reused_known` 混进 heldout；J2 枚举 arg 对 `slot_value_disjoint` 出域，但必须打印 excluded keys，空域写 `vacuous`，并另记 `enum_arg_reuse`。**
