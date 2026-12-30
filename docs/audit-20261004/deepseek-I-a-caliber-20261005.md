# DeepSeek 咨询（2026-10-05）：**注入摘要「等你」组的人口口径**（`I(a)`）

> ⚠ 提问**不含**账本正文、⛔ 不含凭据、⛔ 不含用户数据；只含**机制形状 + 计数 + id**。
> ⭐ 计数**当场跑**（`logs/tmp/_I_a_calibers.py` / `_I_a_F.py`），⛔ 不转述旧产物。

## 我的提问（全文）

> # 咨询：一个「注入摘要」的人口口径（选 F 还是别的？）+ 那条对称断言的另一半
> 
> ## 背景（一句话）
> 
> 一个**每会话自动注入**的摘要脚本，打印一行：
> 
> ```
> ⭐ 按【它等什么】分组 —— 共 129 条（其中 ⏳ 35）：
>      等你      80 条   ← ⚠ **这一组只有你能动**
> ```
> 
> 用户据此「**一次点头裁一片**」。**实测：这 80 条里有 46 条的状态格首标记是 `✅`（已收口）**
> ⇒ 计数虚高约 2.35 倍。我获逐字授权**修这个脚本**（「允许」）。
> 
> ## 现状机制（逐字源码）
> 
> ```python
> # 域 = 【全部】条目（129）
> for it in items:                      # items = 该块的全部物理表格行
>     _lm  = _lead_mark(it["status"])   # 状态格【首字符】（已剥 空白/*/~/<br>）
>     mark = _lm if _lm in ("⛔","✅","⏳") else "·"
>     if _lm == "⏳": open_n += 1
>     blob = it["text"] + it["status"]  # ⚠ 整条历史正文 + 状态格全文
>     g["等你" if ASK.search(blob) else
>       "等条件" if COND.search(blob) else "说不清"].append(it["id"])
> ```
> 
> - `ASK` = `请你裁|等你裁|待用户裁|归用户|等用户|用户点名|用户点头|须先点名|待裁|请你定|需用户`
> - **状态格是 append 累积的**（关条目时把新说明追加进去）⇒ 一条**已关**的条目，只要它的
>   关闭说明里**提到过**「待裁/用户点头」，就**永久**算「等你」。已见实例：某条的 status
>   里**逐字引用了它自己被替换掉的原文**（「⏳ 待用户（…）」）。
> 
> ⚠ **不要动 `ASK` 正则本身**：仓里另有一个脚本**断言**它的 ASK 副本与这个**逐字相同**（防漂）
> 
> ## 仓库自己已有的四值权威（同目录另一模块）
> 
> ```python
> _LEAD_OPEN      = ("⏳","⛔","🚧")            # 注意：不含 📝
> NOT_TODO_MARKS  = ("🧊","📝")                # 「不是待办」（记录/已裁决），≠「做完了」
> DONE_MARKS      = ("✅","完","已修","已收口","划掉")
> 
> def _state_of(status):                       # 四值
>     if 空:                                   return "unknown"
>     if _lead_mark(status) in _LEAD_OPEN:     return "open"
>     if _lead_mark(status) in NOT_TODO_MARKS: return "not_todo"
>     if _lead_mark(status) in DONE_MARKS:     return "done"
>     if any(m in status for m in OPEN_MARKS): return "open"     # ⚠ 这一行是【全文子串】
>     return "unknown"
> ```
> 
> ## 我测的候选口径（全部当场跑，同一批 129 条）
> 
> | 口径 | 域定义 | 域内 | **等你** | 覆盖缺 | 覆盖多 |
> |---|---|---|---|---|---|
> | **A 现状** | 全部条目 | 129 | **80** | 4 | 0 |
> | B | `首标记 ≠ ✅` | 50 | 34 | 0 | 42 |
> | C | `首标记 ∈ {⏳,🟡,🟠}` | 35 | 24 | 0 | 52 |
> | D | C **且** 状态格**紧跟**「待裁/待你/等你/…」 | 35 | 24 | 0 | 52 |
> | E | `首标记 ≠ ✅` **且** 紧跟词 | 50 | 33 | 0 | 43 |
> | **F** | **`_state_of ∉ {done, not_todo}`** | **42** | **30** | 0 | 46 |
> 
> （「缺」= 在「等你」组里但不在片表的 id 数；「多」= 在片表但不在「等你」组。片表是**另一个**
> 文件里的 76 个 id，按「一次点头裁一片」建，**建于更早**。）
> 
> ## 我当场量到的反例（这是选口径的全部依据）
> 
> 1. **`A3`** 首标记 `⛔`，**正文**逐字「**等用户明确点头再动**」 ⇒ **真的是「等你」**。
>    ⚠ 而口径 **D/E 的「紧跟词」会把它丢掉**（它的「待裁」不在状态格紧邻处）⇒ D/E 是**单向守卫**，漏真项。
> 2. **`A52`** 首标记 `🚧`，状态格中段写「Step 4 …**需你点名**」 ⇒ 真的等你。D/E 同样丢掉。
> 3. **`A8`** 首标记 `🚧`，而另一份「仍归你」的清单里**点名列着它** ⇒ 真的等你。D/E 丢掉。
> 4. **`A54`** 首标记 `📝`，其**自己的说明**逐字写「它**本身不是待办**」 ⇒ **不是待办**。
>    ⚠ 而口径 **B 留着它** ⇒ B 在「放松」方向**收进了非待办**。
> 5. **`A128`** 首标记 `📝`，逐字「**已裁决：两边都不做**」 ⇒ 不是待办。B 留着。
> 6. ⚠ **反向的坑**：**`A28`** / **`A78`** 首标记都是 `📝`（按权威 = 不是待办），
>    而它们**状态格正文里逐字写着「📝 待办（低优先）」/「📝 待办（自查登记）」** ⇒
>    **首标记与正文互相矛盾**。口径 F 会按首标记把它们**排除**；口径 B 会保留。
> 
> ## 两个消费者（改口径会同时动到）
> 
> 1. 打印 `len(g["等你"])`（就是那个 80）。
> 2. 一条**对称覆盖断言**：`片表 ∪ 未分组` == `g["等你"]`，两个方向都要 0 才绿。
>    ⚠ 现在：缺 4 / 多 0（绿的失败方向是「缺」）。**收紧域之后**：缺 0 / **多 46**
>    ⇒ ⚠ 这条断言会**由「缺」翻成「多」**。而它现在印的处方是「**重新聚类那个片表**」，
>    但**另一个常驻规则明确禁止重新聚类**（那条片表是按更早的人口建的）。
> 
> ## 我要问的三件事
> 
> **Q1（主问题）**：这个「等你」组的**人口域**该取哪一个？
> 我倾向 **F**（用仓里已有的四值 `_state_of`，排除 done 与 not_todo）—— 理由是它**同时**避开了
> B 的「收进非待办」和 D/E 的「丢掉真项」。但 F 会把 `A28`/`A78` 排除（**首标记说 not_todo、
> 正文说待办**）。⚠ 请判断：① F 是不是对的？② 若不是，你选哪个，为什么？③ `A28`/`A78`
> 这类**首标记与正文矛盾**的，应当**排除**、**保留**、还是**单列第三类**（⛔ 不许默认藏）？
> 
> **Q2（对称断言的另一半）**：覆盖断言现在两个方向都要 0。收紧域后「多」= 46
> （片表里 46 个 id 已不在「等你」组）。这个「多」应当：
> (a) 仍然判红（= 片表陈旧，逼人去清）、(b) 降为**只报告不判红**、(c) 其他？
> ⚠ 关键约束：**片表不许重新聚类**（常驻规则禁止），所以那条「重新聚类」的处方文字也必须改。
> ⚠ 而**不许**让断言变成「只看缺、不看多」—— 那正是**单向守卫**。
> 
> **Q3（一个更一般的判据）**：我在同一个仓里发现这个「整条历史全文做子串匹配」的毛病
> **至少三处**（① 这个注入脚本的 ASK/COND ② 另一模块 `_is_done` 的最后一行
> `any(m in status for m in OPEN_MARKS)` ③ `_state_of` 的倒数第二行同款）。
> ⚠ 而 ② 那处**仓里明文记着**「不许改成只读首标记 —— 实测改成只看开头会让 **36 项真项**
> 从未收口翻成已收口（含 9 项 U 系列）」⇒ 即**已被量过并否决**。
> ⇒ 请判断：**「同一形状散落多处」时，正确的收敛路径是什么**？
> （是逐个按各自的反例定制？还是抽一个**统一谓词**？⚠ 而 ② 的实测反例说明
> 「首标记」这个统一谓词对它是**错的** ⇒ 统一可能本身就不成立？）
> 
> ## 我已知的约束（⛔ 别建议这些）
> 
> - ⛔ 不动 `ASK` 正则字面（有逐字断言在别处守着）
> - ⛔ 不改「未收口」的判决数（那是另一个量，仓里明文记着它的口径改动**已被否决**）
> - ⛔ 不重新聚类那片表
> - ⛔ 不动账本任何一格、⛔ 不写生产库
> - ⛔ 不许把改动做成「只在看得见的方向有效」的**单向守卫**

### 结论（`content`）

## 先给结论

- **Q1：主口径取 F，但不要做成“纯 F”。**  
  主「等你」= `_state_of(status) ∉ {done, not_todo}` 且 `ASK.search(text+status)`，也就是 F。  
  但凡是 F 排除掉的、又命中 ASK 或正文说“待办/需你”的，不能静默消失；尤其 `A28/A78` 要进**第三类矛盾桶**，可见、可审，不进主「等你」。

- **Q2：不是 (a) 也不是 (b)，选 (c)：把“多”分类。**  
  「多」里若是 `done/not_todo`，只报告不判红；若不是终态/非待办，仍判红。这样既不改“片表不重聚类”的规则，也不把断言变成只看“缺”的单向守卫。

- **Q3：不要抽一个统一谓词；抽一个统一的状态解析层，各消费者用各自投影。**  
  `_is_done` 的实测反例已经证明：全局“只读首标记”是错的。同理全局“全文子串”也是错的。正确路径是：**统一解析 status，分裂决策谓词**。`_is_done` 先冻结，不改未收口判决数。

---

## Q1：等你组人口域

### 我建议的规则

主「等你」用 F：

```python
state = _state_of(it["status"])
blob = it["text"] + it["status"]
is_ask = ASK.search(blob)   # ASK 正则逐字不动

if state in ("done", "not_todo"):
    # 不进主等你
    # 但若 is_ask 或正文有正向“待办/需用户”语义，进审计/矛盾桶
    continue

g["等你" if is_ask else
  "等条件" if COND.search(blob) else "说不清"].append(it["id"])
```

但输出上要多一个桶，例如：

```text
⭐ 等你 30 条（另有 ⚠ 状态矛盾 2 条，已排除终态/非待办 50 条）
```

### 为什么 F 是对的形状

F 同时避开了两个坑：

- 不像 B：会把 `📝` 的非待办也收进来。  
  `A54`“本身不是待办”、`A128`“已裁决：两边都不做”都不该进主等你。
- 不像 D/E：用“状态格紧邻词”做守卫，会漏掉 `A3/A52/A8`。  
  F 保留 `ASK.search(text+status)` 的全文匹配，所以这三个真项不会因为“词不在紧邻处”被丢。

所以从你给的表看，**F 的主域是最合理的：count 30，domain 42，且不制造 B 的非待办污染，也不制造 D/E 的邻接漏项。**

### 但纯 F 不够：A28/A78 必须单列

`A28/A78` 是：

- 首标记 `📝`，按权威 `_state_of` 是 `not_todo`；
- 正文却写“📝 待办（低优先）/（自查登记）”。

这不是普通 `not_todo`，这是**首标记与正文矛盾**。

我的判断：

| 处理 | 是否合适 |
|---|---|
| 排除进主等你 | 合适，因为首标记权威说不是待办 |
| 保留进主等你 | 不合适，会重新引入 B 的“收进非待办” |
| 静默排除 | 不合适，等于默认藏 |
| **单列第三类，可见待审** | **最合适** |

也就是：

```text
主「等你」：30
⚠ 矛盾/待判：A28, A78
```

如果它们真的需要用户点头，应该去修状态格首标记或正文，让 `_state_of` 不再矛盾；而不是让主计数替它们兜底。

### 对 `_is_done` 那 36 项反例的提醒

Q3 里你提到：仓里明文记着“不许把 `_is_done` 改成只读首标记，否则 36 项真项会从未收口翻成已收口”。

这说明：**首标记 `✅` 不是跨所有消费者的真理。**

所以在 Q1 里，F 可以作为「等你」组的主域过滤器，但不能把它宣称为“全仓状态真理”。尤其如果某些被 F 排除的 `done` 项在 `_is_done` 下仍是未收口，它们至少应进入审计输出：

```text
⚠ 被 F 排除但 _is_done 仍说未收口：N 条
```

不一定要进主「等你」，但绝不能静默消失。

---

## Q2：对称断言的另一半

现在断言大致是：

```text
片表 ∪ 未分组 == g["等你"]
```

收紧后：

```text
缺 = 0
多 = 46
```

如果继续要求“多 = 0”，就会逼人去重聚类片表；但常驻规则禁止重聚类。  
如果改成“只看缺，不看多”，那就是单向守卫。  
所以正确做法是 **c：把多分类，仍然双向检查。**

### 建议新断言

设：

```python
W = set(g["等你"])                 # 新 F 主等你
S = set(片表)
U = set(未分组)
T = {id | _state_of(status) in ("done", "not_todo")}
Q = set(g["⚠ 矛盾/待判"])
```

断言改成：

```python
missing = W - (S | U)
extra   = (S | U) - W

extra_terminal = extra & T
extra_quarantine = extra & Q
extra_bad = extra - T - Q

assert not missing          # 缺仍判红
assert not extra_bad        # 多但不是终态/非待办，也判红
# extra_terminal：报告，不判红
# extra_quarantine：单独告警/人工确认，不混入覆盖红
```

也就是说：

- `多且已终态/非待办`：这是片表按更早人口建的正常历史残留。  
  因为不许重聚类，所以**只报告，不判红**。
- `多但仍然不是终态/非待办`：这才是问题，判红。
- `多且矛盾`：进矛盾桶，单独告警。

### 处方文字必须改

不能再印：

```text
重新聚类那个片表
```

改成：

```text
缺：把缺的等待项增量挂到未分组/片表；禁止重聚类片表。
多-终态：片表中 N 项已收口/非待办，因片表按早期人口建且禁止重聚类，仅报告。
多-非终态：片表中有 N 项既不在等你组也非终态；检查状态解析或人工归类，仍禁止重聚类。
多-矛盾：片表中有 N 项落入状态矛盾桶，需人工确认。
```

这样断言仍然是双向的：  
**缺了要红，多了也要看；只是“多了但可解释为终态”不红。**

---

## Q3：同一形状散落多处，正确的收敛路径

不要抽一个统一谓词。  
要抽一个**统一状态解析器**，然后让每个消费者用不同投影。

原因是这三个消费者的“问题”不同：

| 消费者 | 问的问题 | 正确投影 |
|---|---|---|
| 注入脚本 ASK/COND | 现在是否等用户点头？ | 先排除 `done/not_todo`，再在当前可行动上下文里跑 ASK；矛盾项单列 |
| `_is_done` | 是否已收口？ | 需要“最新状态事件/重开事件”，不能只读首标记，也不能全文任意子串 |
| `_state_of` | 当前四值是什么？ | 需要结构化当前状态；全文 `OPEN_MARKS` 回退应废弃或严格限定 |

### 为什么不能统一成“首标记”

因为 `_is_done` 的实测反例已经证明：

```text
只读首标记 => 36 项真项从未收口翻成已收口，含 9 项 U 系列
```

这说明首标记可能是陈旧的，后面 append 进来的文字可能才是当前状态。  
所以“首标记”不能作为全局统一谓词。

### 为什么也不能统一成“全文子串”

注入脚本的 46 个 `✅` 项就是反例：

```text
已收口条目，关闭说明里提到过“待裁/用户点头”
=> 全文子串匹配永久把它算成“等你”
```

所以“全文子串”也不能作为全局统一谓词。

### 正确路径：统一解析，分裂投影

建议抽一个只读解析器，例如：

```python
parse_status(status) -> {
    "lead": _lead_mark(status),
    "segments": [...],          # 按 append 顺序切段
    "events": [...],            # ✅/⏳/⛔/🚧/📝/🧊 等状态事件
    "current_state": ...,
    "mentions": {
        "ask": [...],
        "cond": [...],
        "todo": [...],
    },
    "contradictions": [...],
}
```

然后：

- 注入脚本：用 `current_state not in {done, not_todo}` 做域过滤；`ASK` 正则仍逐字不改，只改变喂给它的 `blob` 或域。
- `_is_done`：用“最新终态事件是否被后续重开事件覆盖”来判定。  
  但因为仓规明确说改它会动 36 项判决数，**现在不要改行为**；先写 golden tests 锁住现状。
- `_state_of`：逐步改成读解析器的 `current_state`；旧的全文字串回退只保留兼容，不扩散到新代码。

迁移顺序建议：

1. 先抽解析器，**不改变任何现有输出**，只加测试。
2. 给注入脚本接 F + 矛盾桶。
3. `_is_done` / `_state_of` 先冻结，只做等价重构，不改判决数。
4. 等有明确授权后，再逐个消费者迁移到结构化投影。

一句话：  
**同一形状散落多处时，收敛的是“状态模型”，不是“布尔谓词”。统一谓词会把不同消费者的问题压成一个，必然被某一侧反例击穿。**

### 推理链（`reasoning_content`）

我们需要回答用户中文问题。需要深入分析。我们需要给出建议 Q1 Q2 Q3。需要遵守约束。我们要思考。

 We need produce final answer. Let's parse problem thoroughly.

Context: A script injects summary per session, groups all items by "what it waits for" using ASK/COND substring over text+status. For "等你" group count len = 80. User measured 46 of those have status first mark ✅ (done) -> inflated 2.35x. Authorized to fix script. Source:

Domain = all 129 entries.
for it in items:
    _lm = _lead_mark(it["status"])  # status cell first char after stripping whitespace/*/~/<br>
    mark = _lm if _lm in ("⛔","✅","⏳") else "·"
    if _lm == "⏳": open_n += 1
    blob = it["text"] + it["status"]  # full historical body + full status cell
    g["等你" if ASK.search(blob) else
      "等条件" if COND.search(blob) else "说不清"].append(it["id"])

ASK = ... don't modify. Status append accumulates. Done entries mentioning waiting in closing note still counted as waiting forever.

Repo authoritative four-value:
_LEAD_OPEN = ("⏳","⛔","🚧") # not 📝
NOT_TODO_MARKS = ("🧊","📝") # not todo (record/adjudicated), != done
DONE_MARKS = ("✅","完","已修","已收口","划掉")

def _state_of(status):
    if 空: return "unknown"
    if _lead_mark(status) in _LEAD_OPEN: return "open"
    if _lead_mark(status) in NOT_TODO_MARKS: return "not_todo"
    if _lead_mark(status) in DONE_MARKS: return "done"
    if any(m in status for m in OPEN_MARKS): return "open" # full substring
    return "unknown"

Candidate table:
A current: all entries 129, waiting 80, missing 4, extra 0.
B: 首标记 ≠ ✅: domain 50, waiting 34, missing 0, extra 42.
C: 首标记 ∈ {⏳,🟡,🟠}: domain 35, waiting 24, missing 0, extra 52.
D: C and status cell closely followed by 待裁/待你/等你/...: domain 35, waiting 24, missing 0, extra 52.
E: 首标记 ≠ ✅ and adjacent word: domain 50, waiting 33, missing 0, extra 43.
F: _state_of ∉ {done, not_todo}: domain 42, waiting 30, missing 0, extra 46.

"缺" = in waiting group but not in slice list id; "多" = in slice list but not in waiting group. Slice list is another file 76 ids, built earlier for "one nod cut slice". Current: missing 4 / extra 0 (green failure direction missing). After tightening domain: missing 0 / extra 46. Assertion flips from missing to extra. It prints prescription "re-cluster slice list", but another resident rule forbids re-clustering (slice built on earlier population).

Counterexamples:
1 A3 first mark ⛔, body literally "等用户明确点头再动" => really waiting. D/E adjacent would drop it (its 待裁 not adjacent in status cell) -> D/E one-way guard, miss true.
2 A52 first mark 🚧, status middle "Step 4 …需你点名" => really waiting. D/E drop.
3 A8 first mark 🚧, another "still yours" list names it => really waiting. D/E drop.
4 A54 first mark 📝, own note literally "它本身不是待办" => not todo. B keeps -> B in relaxation direction includes non-todo.
5 A128 first mark 📝, "已裁决：两边都不做" => not todo. B keeps.
6 Reverse trap: A28/A78 first mark 📝 (authority not todo), but status cell text literally "📝 待办（低优先）"/"📝 待办（自查登记）" => first mark and body contradict. F excludes by first mark; B keeps.

Questions:
Q1 population domain for waiting group: F? Need judge ① is F correct? ② if not, choose. ③ contradictory A28/A78: exclude, keep, or separate third class (must not hide by default).
Q2 symmetric assertion other half: after tightening, extra=46. Should (a) remain red (slice stale, force cleanup), (b) downgrade to report only not red, (c) other? Constraint: slice not re-cluster, prescription text must change. Cannot make assertion only missing not extra (one-way guard).
Q3 general criterion: same shape full-history substring matching at least three places: injection ASK/COND, another module _is_done last line any(m in status for m in OPEN_MARKS), _state_of second-to-last same. For ② repo explicitly records "don't change to only first mark — measured changing to only read beginning would flip 36 true items from unclosed to closed (incl 9 U series)" => i.e. measured and rejected. So what is correct convergence path? Custom per counterexamples? Or unified predicate? ② shows first mark unified predicate wrong for it => maybe unification itself invalid?

Need answer robustly. Need reconcile.

We need propose domain. Let's analyze semantics.

The group "等你" should mean items that are actionable by user (requires user decision/nod) and not done/not-todo. It is used to prompt user "only you can move" and "one nod cut slice". Need avoid done entries and non-todo entries while not missing true waiting items. Candidate F uses _state_of != done/not_todo (domain 42) then ASK over full blob. It excludes done and not_todo. But A28/A78 are first mark 📝 not_todo, body says 待办. F excludes. Are they true waiting? They have first mark 📝 "not todo" per authority, but text says 待办 low priority / self-check registration. They may be todo, maybe not waiting? Need decide.

Let's parse "NOT_TODO_MARKS = ("🧊","📝") # 「不是待办」（记录/已裁决），≠「做完了」". So authority says first char 📝 means not todo. But A28/A78 status body literally "📝 待办（低优先）"/"📝 待办（自查登记）". This is contradictory: mark says not todo, text says todo. The problem says "首标记与正文互相矛盾". They ask should exclude, retain, or separate third class (⛔ 不许默认藏). Since F excludes by first mark; B keeps. Need choose. If we use authoritative _state_of, first mark is primary. But contradictory records indicate data inconsistency. For a user-facing "only you can move" group, default hiding contradictory could be dangerous. They explicitly say "⛔ 不许默认藏" for third class? Actually they say "还是单列第三类（⛔ 不许默认藏）" meaning if single third class, must not default hide. Could be "矛盾/需人工归类" separate and visible. Should not exclude silently. For Q1 maybe F is mostly right but needs an exception for contradictions? Let's investigate.

Q1: Candidate F: domain _state_of not in {done, not_todo}. It excludes A54/A128 non-todo (good) and done (good). It includes open by first mark (⏳,⛔,🚧) and unknown/done? Actually _state_of returns open if lead in _LEAD_OPEN; not_todo if lead in NOT_TODO_MARKS; done if lead in DONE_MARKS; then if any OPEN_MARKS in full status -> open; else unknown. F domain = not done/not_todo, so includes open and unknown. Then within domain, ASK on text+status. For A3 ⛔ open, ASK in text -> included. A52 🚧 open, ASK in status middle -> included. A8 🚧 open, ASK maybe in text/other list? Wait A8 first mark 🚧, another "仍归你" list names it. Need script only sees its text+status. Does A8's blob contain ASK? The counterexample says "而另一份「仍归你」的清单里点名列着它 ⇒ 真的等你。D/E 丢掉。" But current A includes it? For F to include A8, its blob must contain ASK. If ASK not in its own text/status but in another list, F would also drop. Wait table F missing 0? "缺=在等你组里但不在片表 id" not about counterexamples. The counterexample says D/E loses A8 because adjacent word? Actually D/E uses status cell紧跟词; A8 maybe first mark 🚧 and another list names it. If its own status has no adjacent "点名"? Need not.

F uses ASK over full blob, same as A, so it would include A8 if ASK in blob. The issue with D/E is they restrict ASK locality, not full blob. F preserves full blob ASK, so A3/A52/A8 included as long as ASK in blob. Good.

But F's domain excludes not_todo. A28/A78 first mark 📝 but body has "待办" not necessarily ASK? If status body says "📝 待办（低优先）" not "待裁/等你" maybe ASK? They are in current waiting group? They must be? The problem says F will exclude A28/A78 by first mark; B will retain. If they are in current "等你" group, their blob contains ASK? "待办" not in ASK list. ASK includes "待裁|请你定|需用户..." not "待办". Maybe their status contains "待用户" etc? The text says "它们状态格正文里逐字写着「📝 待办（低优先）」/「📝 待办（自查登记）」". That alone doesn't match ASK. But maybe other text contains ASK. The problem says F excludes them, B retains. B domain excludes ✅ only; if first mark 📝, B includes them in domain. But then they still must match ASK to be in g["等你"]. So they likely match ASK elsewhere. Or maybe B's waiting count 34 includes them. The question focuses on domain: F excludes due to not_todo, B retains. So they are candidates to be in "waiting" by ASK. Need decide if they should be counted. They are "待办" (todo) but marked not_todo. If they are todo low priority / self-check, are they "等你"? Not necessarily. "待办" may not require user; could be waiting for implementer. But if ASK matches, maybe "待用户裁"? Let's not assume.

Need understand four-value authority: _state_of treats 📝 as not_todo, i.e., not a todo at all. So for population of actionable "等你", exclude. But A28/A78 have status text "待办" contradictory. If _state_of uses lead mark first, it returns not_todo, so F excludes. But if we want not hide, we can create "state=contradictory" or at least report separately. But if they truly need user, excluding is bad. The problem says "⛔ 不许默认藏" maybe means if contradictory, don't just exclude. So answer: F is right direction but not sufficient; use F as primary domain plus explicit quarantine for contradictions (首标记 not_todo/done but正文含待办/ASK? specifically first mark says not_todo but text says待办/需用户). Do not silently drop. For A28/A78, don't keep them in main "等你" if their authoritative state is not_todo? Or maybe keep in a third class "矛盾，需人工归类" visible. Need decide.

Q1 asks: ① F是不是对的？② 若不是，你选哪个，为什么？③ A28/A78 类应当排除、保留、还是单列第三类（⛔ 不许默认藏）？

Could answer: F is closest and should be adopted as the base predicate, but not blindly as final. The right rule is two-stage:
- Primary actionability = `_state_of(status) ∈ {"open","unknown"}`? Actually F excludes done/not_todo, includes unknown. But unknown may be not actionable. Maybe should be domain `state == "open"`? Candidate C uses open marks only 35, but F domain 42 includes unknown (7). Why? _state_of returns unknown if empty or no recognized. For "waiting" group, if ASK matches, unknown could be real? Need not exclude unknown by default? Example A3 open, A52 open. If unknown but text says "等用户" maybe should include? But "unknown" status may be stale. The table F domain 42, waiting 30. C domain 35, waiting 24. D/E drop true open with ASK not adjacent. F seems to preserve open+unknown and exclude done/not_todo. That's likely good. But unknown might include missing status but ASK in text; maybe should include? Since "等你" is about user action, if text says wait user, status unknown maybe still actionable? But if status unknown, not done/not_todo. So F's domain = not terminal. That seems safe.

But F uses `_state_of` which has a flaw: last line full substring OPEN_MARKS can classify a status as open even if first mark 📝/✅ and text mentions open? Wait order: checks lead in _LEAD_OPEN, NOT_TODO, DONE, then any OPEN_MARKS in full status -> open. So if first mark ✅ done, but status text mentions "待办" or open mark, it returns open, not done. Wait important! In _state_of, order: if lead in DONE_MARKS return done. So ✅ first mark returns done before full substring. If first mark 📝 not_todo returns not_todo before full substring. If first mark 🧊 not_todo returns not_todo. If first mark unknown and status text contains OPEN_MARKS -> open. If first mark ✅ done but text has open, returns done. So F excludes done. Good.

But if first mark unknown, full substring open can classify as open, perhaps due to historical mention. That's same full-history bug. But F is using _state_of as authoritative, which itself has full substring on last line. For items with no recognized first mark, it may falsely open due to historical text. However F domain is not done/not_todo; unknown would be included anyway. Wait _state_of returns open for unknown + OPEN_MARKS, or unknown otherwise. F excludes only done/not_todo. So any unknown is included regardless of last line. Thus the last line of _state_of doesn't affect F domain except it returns open vs unknown, both included. So not relevant for F's domain. Good.

But for Q3, _state_of last line full substring can misclassify unknown as open; but F includes unknown anyway. Maybe for other consumers it matters.

Need answer Q2. The assertion: `片表 ∪ 未分组 == g["等你"]`? Wait "片表 ∪ 未分组 == g["等你"]" maybe symmetric coverage assertion. Current: missing 4 / extra 0. After tightening: missing 0 / extra 46. They ask what to do with extra? Options:
(a) still red (slice stale, force cleanup)
(b) downgrade to report only not red
(c) other.
Constraint: slice cannot be re-clustered, so prescription text must change. Cannot make assertion only check missing, not extra (one-way guard).

We need think. The assertion is symmetric coverage: slice list built earlier (76 ids) and ungrouped? It compares to g["等你"]. If domain shrinks, many slice ids no longer in g["等你"] because they are done/not_todo. The slice list is for "one nod cut slice"; it may include already done items? If they are done, maybe they shouldn't be in current "等你" but may still need historical slice? But if slice is "one nod cut slice", likely only actionable items. If 46 are done, slice is stale. But rule forbids re-clustering slice. So what to do? We cannot re-cluster. But assertion red with extra=46 would block? They need prescription change. If cannot re-cluster, maybe the assertion should not compare full equality. Instead it should assert no missing (coverage) and treat extra as a separate inventory/drift report, not failure? But constraint "不许让断言变成只看缺、不看多——那正是单向守卫." So cannot simply ignore extra. Need preserve both directions but change semantics: The symmetric assertion should compare against the appropriate population, not the new tightened "等你". Because slice list was built on earlier population (all entries? or waiting group old A). If we tighten the population, the slice list's extra relative to new "等你" are expected leftovers. But they are not necessarily invalid; they may be terminal (done/not_todo) and already closed. The assertion shouldn't force them into new "等你". Instead need a "partition drift" assertion: every id in slice must be either in new waiting group or in an explicit terminal/excluded set (done/not_todo) with a reason. And every new waiting id must be in slice or ungrouped. Extra that are terminal are not a red failure; extra that are neither terminal nor in waiting are red. This is still two-sided: missing from slice for waiting items = red; extra in slice not waiting and not terminal = red. Terminal extras are report-only (or perhaps "archived/done") because they are expected after tightening. But the problem says extra=46 are slice ids already not in "等你" group. Are all 46 terminal? Likely 46 = 80 old - 30 new? Wait old waiting 80, new F waiting 30. Extra = slice list 76 minus new waiting? Let's calculate. Current A: g=80, missing 4 (in waiting not slice), extra 0 (in slice not waiting). That means slice list 76 ⊆ waiting 80? Wait extra = in slice but not in waiting = 0. Missing = in waiting but not in slice = 4. So slice size 76, waiting 80, intersection 76, waiting has 4 extra. After F: g=30. Missing=0? Table F missing 0 means all 30 new waiting are in slice. Extra=46 means slice has 46 not in new waiting. So intersection 30. Slice size 76. 46 slice ids are excluded by F (done/not_todo/other). Are they terminal? Since F excludes done/not_todo. So yes, all 46 are _state_of ∈ {done, not_todo} (or maybe? F domain = _state_of ∉ {done, not_todo}; extra are slice ids not in g; if they also don't match ASK maybe? Wait g = domain ∩ ASK. Slice ids not in g could be either excluded by domain or in domain but not ASK. Extra=46. Table F says extra 46. Since F domain 42, waiting 30. Slice size 76. New g 30. Slice not in g 46. Some slice ids may be in F domain but not ASK, not necessarily terminal. Wait F domain 42, waiting 30, so 12 in F domain but fail ASK. Slice size 76. To have extra 46, intersection slice∩Fg = 30. So slice has 46 not in Fg. They could include 12 F domain no ASK + 34 excluded? Let's calculate. Current waiting 80, slice 76, intersection 76. New g 30, all in slice. Slice has 46 old waiting items no longer in new g. New g excludes old waiting items for two reasons: (1) F domain excludes (done/not_todo) (2) F domain includes but ASK? Wait inside old waiting all matched ASK. Tightening domain only removes items not in F domain. It doesn't re-evaluate ASK. So any old waiting item removed from new g must have _state_of ∈ {done, not_todo}. Thus all 46 extra are terminal/excluded by F. Yes because old waiting = 80, new waiting=30, difference 50. But slice 76 includes? New waiting all in slice. Slice extra = slice \ new g. Since old slice ⊆ old waiting, any old slice item not in new g is old waiting removed by domain. So terminal. Good. Thus extra 46 are done/not_todo. So they are closed/non-todo. They should not be forced into "等你". But slice list has them. The assertion should recognize they are now outside the action population. Since slice not re-clustered, they remain as historical/stale. Should it be red? If red, you'd be forced to clean/re-cluster, prohibited. If not red, you might ignore that slice list contains obsolete entries. But since they are terminal, ignoring isn't a one-way guard? Need still check that every extra is terminal. If an extra is not terminal, red. That's two-sided and safe.

So Q2 answer likely: not (a) raw red, not (b) only report. Use (c): split "多" into "多但已终态/非待办（可解释）" vs "多且仍非终态/未知". Assertion remains symmetric over actionable population: missing must be 0; extra that are not in terminal/excluded set must be 0; terminal extras are reported as "片表历史残留/已收口，不在本次裁片". Also update prescription: not "重新聚类片表" but "片表中 N 个已终态；若需清理，只做显式归档/标注，不改聚类". But constraint says don't re-cluster slice. So maybe don't clean? The assertion can remain green if all extras terminal. If some extra terminal, it's not failure because slice built earlier and intentionally not re-clustered. But we need ensure "多" not hidden. It is reported. Does that violate "不许只看缺不看多"? No, it still checks extra; just classifies them. If extra terminal is allowed, it's not "only missing"; it's "extra non-terminal red, terminal report". But the phrase "不许让断言变成「只看缺、不看多」" might mean cannot simply drop extra. We can keep extra check with partition.

Could also make assertion compare `片表 ∪ 未分组` to `g["等你"] ∪ 终态片表`? Hmm. Let's define:
- `slice` = 76 ids.
- `waiting_new` = F ∩ ASK.
- `inactive` = {id | _state_of(status) ∈ {"done","not_todo"}}.
Assertion:
1. `waiting_new ⊆ (slice ∪ ungrouped)` (no missing coverage).
2. `slice \ waiting_new ⊆ inactive` (any slice id no longer waiting must be explicitly inactive/terminal).
3. `slice ∩ waiting_new` obviously.
This is symmetric: if a waiting item missing -> red; if slice item extra and not terminal -> red. Terminal extras reported, not red. That seems ideal.

But what if slice extra includes F domain no ASK? Wait above all extras from old waiting removed by domain, so terminal. If future changes, could include F domain no ASK. Then condition 2 red because not inactive. Good.

Update prescription: For missing: "加入未分组/片表（不重聚类? Wait if missing, current prescription was re-cluster. But constraint says no re-cluster. How to resolve missing? Current missing 4 but green? Wait current assertion two directions 0? They said now: 缺4/多0 (绿的失败方向是「缺」). Wait "现在：缺 4 / 多 0（绿的失败方向是「缺」）." Maybe assertion prints but not red? It says "对称覆盖断言 ... 两个方向都要 0 才绿。⚠ 现在：缺 4 / 多 0（绿的失败方向是「缺」）。收紧域之后：缺 0 / 多 46 ⇒ 这条断言会由「缺」翻成「多」。而它现在印的处方是「重新聚类那个片表」" Hmm if both directions require 0, current missing 4 should be red. But they say "绿的失败方向是「缺」" maybe meaning failure direction currently? Actually "两个方向都要 0 才绿。⚠ 现在：缺 4 / 多 0（绿的失败方向是「缺」）。" Could mean current assertion is green? Contradiction. Maybe "缺" is the direction that makes it fail; current missing 4 so not green? They say "绿的失败方向是「缺」" maybe "the failure direction that keeps it green"? Let's parse: "覆盖断言现在两个方向都要 0。收紧域后「多」=46 ... 而它现在印的处方是「重新聚类那个片表」". So current missing 4 / extra 0, so if both directions 0, it's red due to missing. They might tolerate? Maybe "绿的失败方向是「缺」" means in current setup, only missing can fail? Not clear. But we don't need exact.

Need Q3. General convergence path for same full-history substring matching bug in at least three places. Need judge: same shape scattered. Is correct path to customize per counterexample or abstract unified predicate? ② measured changing to only first mark would flip 36 true items => first-mark unified predicate wrong for it. So unification may not hold. Need propose layered approach.

We need analyze the three:
1. Injection script ASK/COND over full blob. Problem: done entries mention waiting in append status -> false positives. Fix: restrict domain by state (`_state_of` not done/not_todo) while keeping ASK regex literal and full blob? This is a domain filter, not changing ASK. That avoids appending history for closed items. But if an open item's historical text mentions waiting? It might still false positive if status append contains old mention? But if state open, then maybe actionable. However status cell append could include historical notes "previously waited for user" then resolved but still open for other condition? Could false positive. But at least done/not_todo excluded. Could also use structured fields/current status rather than full history, but no schema. They only authorized fix script. Candidate F does that.

2. `_is_done` last line `any(m in status for m in OPEN_MARKS)` full substring. Repo says don't change to only first mark because 36 true items would flip from unclosed to closed. That means there are items whose first mark is done/✅? Wait _is_done? Let's infer. `_is_done` probably determines if item is done? Last line: `any(m in status for m in OPEN_MARKS)` maybe if status contains open mark anywhere, not done. If change to only first mark, items whose first mark is ✅ but status text contains open mark? Hmm "改成只看开头会让 36 项真项从未收口翻成已收口（含 9 项 U 系列）" Means currently _is_done returns False (not done) because full status contains OPEN_MARKS; if只看开头, those with first mark ✅? Wait if first mark ✅, _is_done would return True. So those 36 have first mark ✅ but status contains open marks, and they are truly unclosed. That implies first mark ✅ can be stale/contradictory; full status open mark indicates still open. So cannot simply trust first mark. This is opposite to injection problem where first mark ✅ should exclude done. Wait conflict: In injection, 46 with first mark ✅ are done and false positives. In _is_done, 36 with first mark maybe ✅ but true unclosed due to full text open. So same shape but different direction. Thus no single predicate "only first mark" works. Need context-specific: For "等你" actionability, maybe first mark ✅ should be done? But if some ✅ have open marks in status, maybe they are not done? The 46 measured in 80 have first mark ✅. Are they all truly done? User says "实测：这 80 条里有 46 条的状态格首标记是 ✅（已收口）⇒ 计数虚高约 2.35 倍." They assert these are done. But maybe some of the 46 are like _is_done true items? The repo says changing _is_done to only first mark would wrongly mark 36 true unclosed as done, including 9 U. If those 36 have first mark ✅, then first mark ✅ is not reliable. Could some of the 46 in waiting group be among those 36? If so, excluding all first mark ✅ would drop true waiting items, violating missing 0? But table F says missing 0 relative to slice. It doesn't compare to ground truth. The counterexamples don't mention ✅ true. But Q3 explicitly warns. Need consider.

Maybe the 46 in waiting group with first mark ✅ are truly done? They are done entries whose status append mentions waiting. But the _is_done case says there are 36 true unclosed with first mark probably not ✅? Wait let's parse _is_done. If _is_done uses full status to see OPEN_MARKS. Suppose first mark is ✅, and status contains "⏳" somewhere. _is_done returns False (not done) because any OPEN_MARKS in status. If changed to only read first mark, it would return True (done), flipping 36 true items from unclosed to closed. So those 36 have first mark ✅? Yes because only then changing to first mark would mark them done. Unless first mark is something else done marker like "完"? If first mark in DONE_MARKS. So there exist 36 items with first mark done but status contains open marks, considered truly unclosed. Therefore first mark alone is not authoritative for done. But F uses `_state_of`, which checks first mark DONE_MARKS before full OPEN_MARKS. So `_state_of` would classify those 36 as done, not open. Wait order: if _lead_mark in DONE_MARKS -> done before any OPEN_MARKS substring. So F excludes them. But repo says _is_done cannot be changed to only first mark because those 36 are truly unclosed. Therefore `_state_of`'s treatment of DONE_MARKS before OPEN_MARKS might be wrong for those 36! But maybe `_state_of` is "四值权威" in same directory another module. Conflict? Let's reread: `_state_of`:
if _lead_mark(status) in _LEAD_OPEN: return "open"
if _lead_mark(status) in NOT_TODO_MARKS: return "not_todo"
if _lead_mark(status) in DONE_MARKS: return "done"
if any(m in status for m in OPEN_MARKS): return "open"
return "unknown"

So if first mark ✅, returns done regardless of OPEN_MARKS in status. But Q3 says another module `_is_done` last line `any(m in status for m in OPEN_MARKS)`; changing it to only first mark would flip 36 true items. That suggests `_is_done` likely doesn't have the same order? Maybe `_is_done` is:
def _is_done(status):
    if _lead_mark(status) in DONE_MARKS: return True
    if any(m in status for m in OPEN_MARKS): return False
    ...
So it also checks DONE first? Hmm if it checks DONE first, changing to only first mark? Let's infer. The last line is `any(m in status for m in OPEN_MARKS)`. If _is_done currently uses that line to override done? Or to determine open? Need know. The problem says "另一模块 `_is_done` 的最后一行 `any(m in status for m in OPEN_MARKS)` ③ `_state_of` 的倒数第二行同款". They identify full substring bug in _is_done. They also say "② 那处仓里明文记着「不许改成只读首标记 —— 实测改成只看开头会让 36 项真项从未收口翻成已收口（含 9 项 U 系列）」⇒ 即已被量过并否决." So for _is_done, the possible fix of only reading first mark was rejected. That means _is_done currently relies on full substring to keep those 36 unclosed. But if `_state_of` has DONE before OPEN, it would classify them done. Maybe `_state_of` is not used for those? Or maybe _is_done checks not done if any OPEN_MARKS before checking DONE? But problem says _state_of is "仓库自己已有的四值权威". Hmm.

Let's parse "另一模块 `_is_done` 的最后一行 `any(m in status for m in OPEN_MARKS)`". Maybe `_is_done` function:
def _is_done(status):
    if not status: return False
    if _lead_mark(status) in DONE_MARKS: return True
    if any(m in status for m in OPEN_MARKS): return False
    ...
Actually last line could be:
return _lead_mark(status) not in _LEAD_OPEN and not any(...)
No.

Let's not need exact. The point: Same substring matching can cause false positives in one context (done item mentions waiting) and false negatives? Actually _is_done full substring open marks prevents true done? Wait it keeps unclosed if any open mark appears anywhere, including historical. That could be too conservative (false unclosed). But changing to first mark would be too aggressive because 36 true unclosed have first mark done? This means first mark can be stale done but text open mark indicates true open. So neither first mark nor full substring alone is right. Need a better parser/structured status with recency/order, not simple predicate.

Q3 asks: "同一形状散落多处时，正确的收敛路径是什么？（是逐个按各自的反例定制？还是抽一个统一谓词？⚠ 而 ② 的实测反例说明「首标记」这个统一谓词对它是错的 ⇒ 统一可能本身就不成立？）"

We need answer: The correct path is not to unify at the level of "首标记 vs 全文子串". The shared shape is "把 append-only 历史当当前状态做子串匹配". The fix is to introduce a shared status parsing/normalization layer that exposes:
- current lead mark / current state
- appended history separated into events
- recency/validity, explicit override semantics
Then each consumer chooses a projection appropriate to its question. Unify the data model/parser, not the decision predicate. Because different consumers ask different questions: "is it actionable by user now?" vs "is it done?" vs "is it open?" They need different fields: `current_action_owner`, `terminal_state`, `open_flags`, `last_event`. A single predicate cannot serve all.

We can propose a "status cell parser" that returns structured record: first token, state, segments, mentions. Then:
- Injection ASK/COND should run on current actionable text, maybe `current_segment` or `text + open_status_only`, not full historical status. But ASK regex literal unchanged. Domain filter `_state_of` not done/not_todo.
- `_is_done` should use explicit terminal event and later reopen events? If append-only, the last relevant event wins. It cannot be just first mark, and not any substring anywhere. Need parse "✅ 已收口" as terminal event only if it is the latest state-changing event, not if a later "⏳/🚧/待办" appears. The 36 true items have first mark done but later open mentions? Hmm if append-only, later explanation might say "⏳ 待用户..."? If first mark ✅ but later text says open, then current state is open. So order/recency matters. So fix: track latest state mark/event, not first and not any.
- `_state_of` similarly should not fall back to any OPEN_MARKS in entire status; it should look at latest state marker or explicit state line.

Thus convergence path: one shared parser, multiple projections. Add tests from counterexamples. Do not change ASK. Do not change _is_done adjudication count without explicit authorization? Wait constraint says "不改「未收口」的判决数（那是另一个量，仓里明文记着它的口径改动已被否决）". So for Q3, we should not suggest changing _is_done? The question asks general path. We must respect: "不改未收口判决数". So we can say for now don't touch `_is_done` behavior; document it as known context-specific exception. But if doing long-term, introduce parser. However constraint says don't change 未收口判决数. So for Q3, we can propose: don't try to unify behavior now; extract a non-mutating parser and use it for the injection script only. For `_is_done`, leave behavior unchanged (or only refactor without changing outputs, with golden tests). Because its counterexample is measured and rejected. The convergence path is not "one predicate"; it's "one status model with multiple frozen projections". But changing `_is_done` would change counts, prohibited. So only new consumer uses new projection; old consumers keep current behavior unless separately authorized with tests. This respects constraints.

Need answer all. Let's structure final:

- Start with recommendation summary:
  - Q1: Adopt F as the base domain, but with an explicit "contradiction/quarantine" overlay. Main `等你` = `_state_of(status) ∈ {"open","unknown"}`? Wait F specifically `_state_of ∉ {done, not_todo}`. That includes unknown and open. Then ASK over blob. For contradictions (lead says not_todo/done but current text says待办/需用户), do not silently exclude; put in third bucket `矛盾/待判` and display count + ids. Whether include in "等你" depends on policy: safer to include in a separate visible bucket, not in main count, so main count not inflated by not_todo; but user can see them. If the bucket matches ASK, label "首标记非待办但正文称待办/需用户，需人工确认". This avoids default hiding.
  - A28/A78: Because first mark 📝 per authority = not_todo, do not keep in main "等你" (would reintroduce B's non-todo). But do not exclude silently. Single out as third class, visible, not hidden. If they actually require user, manual reclassify status first mark or status text; then they enter F.
  - Why not B? B keeps not_todo A54/A128 and A28/A78; fails relaxation.
  - Why not D/E? Adjacent guard drops A3/A52/A8.
  - Why F? It uses existing four-value authority, excludes done and not_todo, keeps open/unknown, and preserves ASK full-blob so A3/A52/A8 not dropped. But ensure the domain filter is applied before ASK, not altering ASK. The count becomes 30 (or 30 + quarantined?).

- Q2:
  - Do (c): change assertion to "symmetric with explained exceptions". Not raw (a) because it would demand re-cluster forbidden. Not (b) because that becomes one-way.
  - Define sets:
    - `W = g["等你"]` (new F)
    - `S = 片表`
    - `U = 未分组`
    - `T = {id | _state_of(status) ∈ {"done","not_todo"}}` (terminal/non-todo)
  - Assertions:
    1. `W ⊆ S ∪ U` (no missing; missing red)
    2. `(S \ W) ⊆ T` (every slice item no longer waiting must be terminal/non-todo; if not, red)
    3. `W ∩ T == ∅` (waiting cannot be terminal; red if violated)
    4. Report `S \ W` count split by reason: `done`, `not_todo`, `other` (red if other).
  - So raw extra=46 is not failure if all 46 are in T; it's "片表历史残留/已终态". Still reported. If any extra not T, red.
  - Update prescription text: remove "重新聚类片表". Replace:
    - missing: "有等待项不在片表/未分组；只做增量挂接/登记，不重聚类片表" (but constraint says not re-cluster; adding to ungrouped maybe allowed? They said don't re-cluster slice. Missing 0 after F, so moot.)
    - extra terminal: "片表中 N 项已终态/非待办，因不重聚类而保留；仅报告，不要求清理。若要清理，需另立显式归档规则。"
    - extra non-terminal: "片表中有 N 项既不在等你组也非终态；检查状态解析或人工归档，禁止重聚类。"
  - This satisfies not only missing; extra is checked in classified way.

- Q3:
  - Shared shape is not the predicate; it's the anti-pattern: full append-only status treated as current text by substring.
  - Correct convergence path: extract a shared status parser/model, not a shared boolean. It should parse status cell into:
    - lead mark
    - segments / events
    - latest state-changing event
    - open/terminal/not_todo flags
    - mentions (ASK/COND) with provenance (正文 vs 状态当前段 vs 历史段)
  - Consumers use different projections:
    - Injection "等你": domain = not terminal/not_todo; ASK on current actionable text or full text but with historical status excluded? Wait ASK regex literal can't change, but we can pass different blob. The problem's F still uses full blob text+status. To fix append false positives, domain filter enough for done/not_todo. But for open items with historical waiting mention resolved, still false. Could use parser to pass `text + current_status_segment` or `text + status`? But ASK literal unchanged. Need be careful: The user only asked Q1 domain. For Q3, long-term: use parser to distinguish "current status" vs "history". For injection, maybe `blob = it["text"] + current_status` where current_status is parsed latest segment. But if ASK in history not current, don't count. However counterexamples A3/A52/A8: A3 ASK in body, not status; A52 ASK in status middle? "状态格中段写 Step 4 …需你点名" — is that current or history? If status is append-only, middle may be old. But it's truly waiting. If we only use latest segment, might drop A52 if the "需你点名" is not latest. So cannot simply latest. Need structured parser with active mentions. This is complex. Maybe domain filter + full blob is chosen to avoid missing true. The general answer: unify parser, but per consumer choose projection and validate against golden counterexamples. Don't impose first-mark predicate globally.
    - `_is_done`: use latest terminal/reopen event, not any substring; but changing it is forbidden now because measured count. So leave as-is or only refactor with byte-identical output. The 36 true items prove first-mark-only is wrong; so any unified predicate must allow context-specific override. But "latest event" might be correct, yet would change count? The constraint says don't change 未收口判决数. So maybe not now.
  - Therefore answer to "统一可能本身就不成立?" : A single boolean predicate unified across consumers is not supported by evidence. But a unified parsing layer is possible and desirable. The convergence path is "one parser, many projections, golden tests per projection". Do not collapse to "首标记" or "全文子串". For now, fix only injection consumer; leave `_is_done` and `_state_of` behavior as frozen, add tests/documentation.

Need also mention ASK regex not touched. For Q1, if using F, need implement:
```
state = _state_of(it["status"])
if state in ("done","not_todo"): continue
...
g["等你" if ASK.search(blob) else ...]
```
But if we want quarantine contradictions:
```
if state == "not_todo" and (ASK.search(blob) or TODO_WORD.search(it["status"])):
    g["矛盾(非待办但正文称待办/需用户)"].append(id)
    continue
if state == "done" and ASK.search(blob):
    # maybe already excluded done; no need, but report done-with-ASK as historical?
```
Should we report done with ASK? The 46 done status first mark ✅ false positives. We can just exclude them. But maybe for transparency, count "已收口但历史提到等你" separately? The user wants fix injection script. Could add a debug count but not in main. The main "等你" should not include them. But do we need third class for done? They are not contradictory? They are done, but status mentions waiting historically. Exclude silently? The problem only says A28/A78 contradictory not_todo vs正文待办. For done with ✅, first mark and state agree done; historical mention is expected append-only. Exclude from main, maybe no separate class. But if a done item's current closing note says "待用户" maybe it might be reopened? Hmm if status first mark ✅ but text says "待用户" could be contradictory too. The repo _is_done case suggests some first mark done but text open are truly unclosed. Wait if first mark ✅ and status contains open marks, _state_of returns done. But _is_done says those 36 are truly unclosed. This is a huge conflict. If F excludes all _state_of done, it may drop 36 true unclosed if they match ASK. But the user's table F missing 0 relative to slice, not ground truth. The problem Q3 explicitly warns that first mark ✅ is not always authoritative. Could Q1 answer need account for that? Let's re-examine.

The user says "实测：这 80 条里有 46 条的状态格首标记是 ✅（已收口）⇒ 计数虚高约 2.35 倍." They assume first mark ✅ = 已收口. But Q3 says in _is_done, changing to only first mark would flip 36 true items from unclosed to closed. That implies there are 36 items where first mark is likely ✅ but truly unclosed. Are any in the 80? If yes, excluding them would be wrong. But maybe those 36 are not in "等你" group? They might have first mark ✅ and status contains OPEN_MARKS like ⏳. If their blob contains ASK, they'd be in the 80. Then F would exclude them as done, causing missing true. But table F says missing 0 relative to slice. Slice was built earlier maybe includes them? Wait missing=0 means all F waiting are in slice. It doesn't say all true waiting are in F. If F drops 36 true, they are not in F waiting, so missing relative to slice? Slice might contain them. Extra? Actually if slice contains them and F excludes them, they become extra. But table F extra=46. Those 46 could include 36 true unclosed! The user assumes they are done, but Q3 warns some first-mark ✅ are true unclosed. This is crucial.

Let's parse Q3: "而 ② 那处仓里明文记着「不许改成只读首标记 —— 实测改成只看开头会让 36 项真项从未收口翻成已收口（含 9 项 U 系列）」⇒ 即已被量过并否决。" This is about `_is_done` in another module. It says if you change `_is_done` to only read first mark, 36 true items would be considered done. That means first mark for those 36 is a done mark, but full status has OPEN_MARKS. They are true unclosed. So indeed first mark ✅ (or other DONE_MARKS) is not reliable for done status. Therefore candidate F using `_state_of` may exclude those 36 if `_state_of` treats first mark done as done. But wait `_state_of` order checks DONE before OPEN substring. So yes. The "四值权威" may be flawed for those 36. But the problem says "仓库自己已有的四值权威" and candidate F uses it. They ask Q3 about same shape and ② counterexample. Maybe they expect us to notice that F might be invalid because `_state_of` itself has the same full-substring bug but in reverse? Let's analyze deeply.

We need answer Q1 in light of Q3. Maybe F is not correct because it trusts `_state_of`, which treats first mark as authoritative for done, but repo has evidence that first mark done can be stale and true unclosed. However in the injection script context, the 46 first marks ✅ in waiting group: are they truly done? The user measured "已收口" by first mark. But Q3 says first mark ✅ may not mean done. If the 36 true unclosed are among the 46, F would drop them. The table F missing 0 vs slice doesn't prove. The counterexamples don't mention ✅ true. But Q3 explicitly asks about unification and mentions ②. So likely the correct answer must be nuanced: F is closer than B/D/E, but it is not automatically correct because `_state_of`'s `done` is not the same as `_is_done`; the repo already knows first-mark done can be wrong. Need use a judgment that respects actual semantics: For "等你", an item should be excluded if it is **actually done/not-todo**, not merely first mark done. `_state_of` may misclassify. Need maybe use a new predicate `_actionable_state` that combines `_state_of` with `_is_done`? But constraint says don't change 未收口判决数. But we can use `_is_done` as consumer? Let's think.

What is "四值权威" `_state_of`? It returns "done" if lead mark in DONE_MARKS. But `_is_done` in another module has full substring open marks to override? Wait if `_state_of` is called authoritative, maybe it is newer than `_is_done`? But Q3 says `_is_done` full substring line and changing to first mark rejected. Maybe `_state_of` is not used for same population? Or the 36 true items are not in the four-value consumer? The problem says "同目录另一模块" four-value authority. It might be a different module with its own logic. It may have known limitations. The user asks Q3 to decide convergence. So we can say: F is the right *shape*—domain filter by terminal state—but do not blindly use `_state_of` as final if it shares the full-history bug or if its `done` conflicts with the repo's measured `_is_done` behavior. At minimum, define the exclusion set as "explicitly terminal by the same predicate used for closure decisions" or "state in {done, not_todo} with no open/reopen evidence". For the injection script, because it is user-facing action, use conservative exclusion: exclude only items that are *not actionable* by a robust rule. But the user asks to choose among A-F. F uses `_state_of`. We need judge.

Let's revisit table. F domain = `_state_of ∉ {done, not_todo}`. Domain 42. Waiting 30. Extra 46. If the 46 extras include 36 true unclosed due to first-mark done but full open, then F would be disastrous: it excludes true waiting. But the user says "实测：这 80 条里有 46 条的状态格首标记是 ✅（已收口）⇒ 计数虚高约 2.35 倍." They seem to believe those 46 are done. The Q3 warning may be a trick: "同一形状散落多处" and ② counterexample shows first-mark-only is wrong there. So if we answer "use F (first mark via _state_of) globally", we'd be contradicting ②. But Q1 only asks for injection "等你" population, not global. In injection, the problem is done items mentioning waiting. But could first mark ✅ hide true waiting? Let's see: If an item has first mark ✅ but status contains open marks and is truly unclosed, should it be in "等你"? It might be unclosed but not necessarily waiting for user; it might be waiting for condition. But if it matches ASK, maybe yes. F would exclude. So F may drop true waiting if first mark done is stale. The counterexamples A3/A52/A8 are open first marks. No counterexample for ✅ true waiting. But Q3 explicitly says such exist in repo. Should we recommend a safer F variant: exclude only if `_state_of == "done"` AND no current open/reopen evidence? But `_state_of` already ignores open evidence after done. We can augment:
```
state = _state_of(status)
if state in ("done","not_todo"):
    if _has_live_open_or_todo(status):  # e.g., _is_done says not done? or latest segment says open
        quarantine/contradiction
    else:
        exclude
```
But we don't have parser. Or use `_is_done`? If `_is_done` returns False (not done) for those 36, then don't exclude. But `_is_done` may have false positives due to full substring historical open marks. Yet repo says its behavior is authoritative for closure decisions and cannot change. For "等你", if `_is_done` says not done, then not done. But if it says done, maybe done. Could define domain = `not _is_done(status) and _state_of != not_todo`? But `_is_done` might be the other module's closure predicate. Constraint "不改未收口判决数" but using it is okay. However `_is_done` may not be available? Same repo. This could avoid excluding true unclosed. But it might reintroduce some done items that _is_done wrongly says not done due to full substring open marks. But for "等你", false positives less dangerous? The original problem is false positives. Hmm.

Let's not overcomplicate? The user asks Q1 candidate F. They likely expect: F is correct because it uses existing four-value authority, excludes done and not_todo, and avoids B/D/E. But then Q3 asks about same shape and ② counterexample. The answer might be: F is not globally authoritative; it is correct for this consumer only if you treat `_state_of` as the domain authority. But Q3 shows a unified predicate doesn't work. For A28/A78, single out as contradiction. For Q3, don't unify with _is_done. The ② counterexample means you cannot use first-mark as a unified predicate across all consumers. But for injection, using `_state_of` domain is okay because it's the same module's four-value authority? Wait `_state_of` itself uses first mark for done, which ② says is wrong for _is_done. So maybe not okay.

Let's read the problem text carefully. It says:
"仓库自己已有的四值权威（同目录另一模块）
...
def _state_of(status): ..."
Then candidate F uses `_state_of ∉ {done, not_todo}`.
Then Q3:
"我在同一个仓里发现这个「整条历史全文做子串匹配」的毛病至少三处（① 这个注入脚本的 ASK/COND ② 另一模块 `_is_done` 的最后一行 `any(m in status for m in OPEN_MARKS)` ③ `_state_of` 的倒数第二行同款）。⚠ 而 ② 那处仓里明文记着「不许改成只读首标记 —— 实测改成只看开头会让 36 项真项从未收口翻成已收口（含 9 项 U 系列）」⇒ 即已被量过并否决。⇒ 请判断：「同一形状散落多处」时，正确的收敛路径是什么？（是逐个按各自的反例定制？还是抽一个统一谓词？⚠ 而 ② 的实测反例说明「首标记」这个统一谓词对它是错的 ⇒ 统一可能本身就不成立？）"

They mention `_state_of`'s second-to-last line `any(m in status for m in OPEN_MARKS)`. That is after checking first mark open/not_todo/done. So it only affects unknown first mark. They ask general convergence. The ② counterexample shows "首标记" unified predicate wrong for _is_done. So if we propose F (which uses `_state_of`, which uses first mark for done), maybe for injection it's okay because the counterexample is for _is_done, not injection? But the shape is same: first mark vs full history. In injection, we want first mark to exclude done. In _is_done, first mark to declare done is wrong. Opposite directions. This supports "context-specific".

Thus answer Q1: F is the best of the listed candidates for this consumer, but with an important caveat: F is not a universal "state authority"; it is a domain filter for the "等你" injection. Use it because:
- It uses the repo's four-value authority, excludes both done and not_todo (unlike B/C/E).
- It does not introduce the D/E locality guard (so A3/A52/A8 survive via ASK on full blob).
- It reduces waiting count from 80 to 30.
But add a visible side bucket for contradictions where `_state_of` says not_todo/done but body has current-looking待办/需用户/ASK. For A28/A78, do not keep in main "等你"; put in "矛盾/待判" visible. If they are truly waiting, fix their first mark or status text, then they enter F.

Need address ② counterexample: If some of the 46 are actually true unclosed despite first mark ✅, F would wrongly exclude. To guard, the side bucket should include any item excluded by F that has live open/reopen evidence (not just historical). But how to detect? Use `_is_done`? The repo's _is_done says not done if any OPEN_MARKS in status. That would flag many done items with historical mentions as unclosed. But for exclusions, we can report them as "被 F 排除但 _is_done 说未收口" or "首标记 done 但状态含 open mark". This is not main "等你" but visible. Then user can inspect. This is a compromise: main count not inflated, but no silent hiding of possible true waiting. Since the user's key concern is "不许默认藏", we can propose third bucket for any F-excluded item that also matches ASK or has open/todo contradiction. That might include the 46? Wait the 46 are first mark ✅ and status mentions waiting. They may also have open marks? The original 80 have ASK in blob. F excludes them if _state_of done. If status contains OPEN_MARKS, _state_of returns done because first mark ✅, so F excludes. We would quarantine them if `_is_done` says not done? But if all 46 have ASK, and we quarantine all, main count 30, quarantine 46. That might be too many but transparent. The user already measured 46 are ✅ done. They may not want them in main. But a quarantine count of 46 "已收口但历史提到等你" is just report, not action. That's okay. For A28/A78, they are not_todo but body待办; quarantine them. So third class = "被排除但需人工确认" with subreasons: done-with-ASK, not_todo-with-待办, done-but-open-evidence, etc. This avoids default hiding.

But Q1 ③ specifically asks A28/A78: exclude, keep, or single third class. I'd say single third class. For main waiting, exclude. For safety, display separately. If user wants a strict count, maybe include in neither main nor done; show `⚠ 矛盾 2` and ids. If the bucket is not empty, maybe the script should not claim "只有你能动" without showing them? But main count remains 30. The header could say "等你 30（另有 2 条状态矛盾需你确认）". That's not hiding.

Now Q2: If we add quarantine, assertion sets maybe include quarantined. Need define extra classification. If slice extra 46, some may be in quarantine. The assertion should check every slice extra is in `T_explained = terminal ∪ not_todo ∪ quarantine?` Wait quarantine are excluded from main but not necessarily terminal. If they are not_todo/done but contradictory, they are explained but need human. For coverage assertion, extra in slice not in main should be either terminal/not_todo or quarantine. If quarantine, maybe report but not red? Or red? Since they are unresolved contradictions, maybe should be red? But the assertion is about slice coverage, not state. If slice contains a contradictory item not in main, it's because F excluded it. If we don't want silent hiding, maybe it should be yellow/report. But Q2 options only red/report. We can say:
- `extra_terminal` (done/not_todo without live contradiction): report-only.
- `extra_quarantine` (contradiction/live open evidence): red or at least warning requiring human classification. This keeps two-sided safety. If 46 are all terminal, green/report. If any are quarantine, red. That aligns with "不许默认藏".
But the user says extra=46 after tightening; likely all terminal. So assertion can be green with report. But if we include done-with-ASK as quarantine, then 46 might be warning. Hmm.

Maybe simpler: The assertion's "多" should be judged against the same **actionable domain**. If `W` excludes terminal, then `S \ W` should be partitioned. The assertion should assert `S \ W ⊆ ExcludedByW`, where `ExcludedByW` includes `_state_of in {done, not_todo}` plus any explicit quarantine. If quarantine is allowed, extra is explained. But if quarantine is not red, is it hidden? It's reported. The assertion itself doesn't need to red for contradictions; another health check can red. But user wants symmetric. I'd say:
- If `S \ W` contains only `_state_of in {done, not_todo}`: not a coverage failure; report as "片表历史残留". Green if all such.
- If `S \ W` contains anything else: red.
- Additionally, `W ∩ T` must be empty; red if not.
- Additionally, any `W` missing from `S ∪ U`: red.
This is symmetric with classified extra. It does not ignore extra.

Update prescription:
```
缺: 等待项未在片表/未分组 -> 增量登记，禁止重聚类。
多而终态: 片表含 N 个已收口/非待办；因片表按早期人口建且禁止重聚类，仅报告。
多而非终态: 片表含 N 个既不在等你组也非终态 -> 状态解析/人工归档问题，禁止重聚类。
```

Q3 answer more detailed. We need mention "same shape" and "correct convergence path". I propose:
1. Do not unify predicates. The shared thing is a missing status model. Create a parser that yields structured `Status` and event list. This is a refactor that can be output-neutral for existing consumers.
2. Each consumer selects a projection:
   - `injection.waiting`: `state not terminal/not_todo` + ASK on `text + current_status` or `text + status`? Need decide. To keep ASK literal, we can pass a blob. But to fix append history, maybe pass `it["text"] + _current_status_text(it["status"])` where `_current_status_text` excludes historical segments that are after a terminal? Wait A52 needs middle. Hmm.
Maybe better: The injection's false positives are done items. Domain filter solves the measured 46. For remaining false positives within open/unknown, maybe not measured. We can defer. The parser can provide `mentions` with provenance; then policy: "ASK in body is current; ASK in status counts only if the status is not terminal and the mention is not after a later terminal/reopen? Actually append-only: if status is open, all appended text might be current context. If done, exclude. So domain filter is enough. For not_todo contradictions, quarantine. So no need to change blob for ASK. But long-term, use parser to detect contradictions.
   - `_is_done`: must not be changed to first-mark-only; use event order/latest state. But since changing it changes counts and is forbidden, freeze current behavior; if refactoring, keep golden outputs identical.
   - `_state_of`: same; don't silently change its fallback. Add tests for unknowns.
3. The convergence path is "extract shared parser, not shared boolean; then migrate consumers one by one with golden tests and explicit counterexamples." A unified predicate is invalid because questions differ: "is actionable by user" vs "is closed" vs "is todo". The ② counterexample proves any global "首标记" is wrong. Also ① proves any global "全文子串" is wrong. So the correct abstraction is status-as-event-log.

Need maybe answer "是逐个按各自的反例定制？还是抽统一谓词？" Answer: neither extreme. It's "shared substrate + per-consumer projections". Custom per consumer alone leaves same bug; unified predicate collapses semantics. So extract parser/model, then define named projections with tests.

Need also mention constraints: Don't touch ASK regex. We can keep ASK literal and only change the blob/domain. If using parser to select current text, ensure ASK regex literal unchanged. For now, implement F domain filter without altering ASK. For Q3, do not change _is_done counts.

Let's consider if F is actually the answer to Q1. The table says F waiting 30, missing 0, extra 46. If we adopt F, the main count becomes 30. But the user's original problem: 80 includes 46 ✅. F excludes them. It also excludes A54/A128 not_todo. It includes A3/A52/A8. It excludes A28/A78. So 80 - 46 - 2 (A54/A128?) - 2 (A28/A78?) = 30? Let's calculate: 80 - 46 = 34; exclude A54/A128 = 32; exclude A28/A78 = 30. Yes F waiting 30. That matches. So the 30 are open/unknown matching ASK. The 46 are ✅. A54/A128 are 📝 not_todo. A28/A78 are 📝 not_todo but contradictory. So F's 30 excludes all not_todo including contradictions. If we quarantine A28/A78, main remains 30, plus 2 contradictions. That seems right.

But wait if A28/A78 are not_todo per first mark, why are they in old 80? They must match ASK. If they are "待办（低优先）" maybe they don't require user? But if ASK matched, maybe "待用户"? The problem says "F 会按首标记把它们排除；B 会保留." They ask whether to exclude/retain/third. If they are "待办（低优先）", they might be todos but not waiting for user. The ASK match might come from elsewhere? Actually "待办" not in ASK. So their status must contain ASK somewhere. Could be "📝 待办（低优先）" plus maybe "待用户"? Not sure. In any case, first mark says not_todo, so main should not include. Third class.

Let's think about Q2 assertion details. The assertion is `片表 ∪ 未分组 == g["等你"]`. Wait if `片表` is 76 and `未分组` maybe some ids not in slice? Current missing 4: g waiting 80, slice 76, ungrouped? If slice ∪ ungrouped == waiting, then missing = waiting \ (slice ∪ ungrouped). Extra = (slice ∪ ungrouped) \ waiting. Current extra 0, missing 4. So ungrouped must contain 4? Or slice 76, waiting 80, missing 4 means union size 76? Actually if slice ∪ ungrouped = waiting ∪ extra. Extra=0 means union ⊆ waiting. Missing=4 means waiting has 4 not in union. So union size 76. Slice size 76, so ungrouped ⊆ slice? Hmm. After F, waiting 30, slice 76, missing 0, extra 46. That means union (slice ∪ ungrouped) has 46 not in waiting. Since missing 0, waiting ⊆ union. So union = waiting + 46. The extra are slice ids not in waiting. Good.

If we classify extra terminal, assertion can be:
- `waiting ⊆ slice ∪ ungrouped`
- `(slice ∪ ungrouped) \ waiting ⊆ terminal`
But if ungrouped contains non-terminal extras? Same.

Maybe the assertion's purpose is to ensure every "等你" item is in the slice or ungrouped, and every slice/ungrouped item is in "等你". If we tighten domain, the slice contains historical items. Since slice cannot be re-clustered, the equality should be against the *old population* or *closed set*. We can redefine:
`片表 ∪ 未分组 == g["等你"] ∪ 已终态片表`
where `已终态片表 = (片表 ∪ 未分组) ∩ Terminal`. But that's tautological? We need assert no extra non-terminal. So as above.

Need mention "处方文字": Current "重新聚类那个片表" must be replaced. Because if extra terminal, telling to re-cluster violates rule. Replace with:
- If missing: "把缺的 id 加入未分组（或增量挂接），不要重聚类片表。"
- If extra terminal: "这些是早期片表中的已收口/非待办项；保留为历史，不重聚类；仅报告。"
- If extra non-terminal: "这些是既不在等你组也非终态的片表项；先检查状态解析或人工归类，仍禁止重聚类。"

This answers Q2.

Now Q3 more. We need decide how to phrase "统一可能本身就不成立". I'd say:
- A single boolean `is_*` predicate is not viable. But a unified **status parser** is viable.
- The same anti-pattern is "append-only status treated as unstructured text for substring search". The correct layer is to parse the status cell into an ordered event log:
  - `lead`: first mark
  - `events`: list of `(mark, text, offset)` for marks like ✅/⏳/⛔/🚧/📝/🧊
  - `current_state`: derived from latest state-changing event or explicit state line, with exceptions for contradictions.
  - `mentions`: ASK/COND matches with whether they occur in body vs current status vs historical status.
- Then consumers ask:
  - injection waiting: `current_state ∉ {done, not_todo}` and ASK in current actionable context (body + status, but exclude historical mentions after terminal? At minimum exclude terminal states).
  - closure `_is_done`: `current_state == done` or latest event terminal, not any substring. But because repo has measured 36 items and forbids changing counts, do not switch now; keep old projection frozen.
  - `_state_of`: use parser's `current_state`; but its full-substring fallback should be deprecated with tests.
- Migration path:
  1. Extract parser with no behavior change; add tests for A3/A52/A8/A54/A128/A28/A78 and the 36 U-series counterexample.
  2. Add new projection for injection only; change domain to F + quarantine.
  3. Leave `_is_done` and `_state_of` outputs unchanged until separate authorization. If refactoring, golden tests must prove byte-identical outputs.
  4. Once all consumers migrated, remove ad-hoc substring matching.
This respects constraints.

Need also mention "不要动 ASK 正则本身". In implementation, keep ASK literal; only change what you feed it and domain. If using parser, ASK still used verbatim on selected blob.

Let's consider edge cases in Q1. Should domain be `_state_of ∉ {done, not_todo}` or `_state_of in {open, unknown}`? Equivalent? _state_of returns only four values. `∉ {done, not_todo}` = {open, unknown}. So yes. But if we add quarantine, maybe:
```
state = _state_of(status)
excluded = state in ("done","not_todo")
if excluded:
    if ASK.search(blob) or TODO.search(status): quarantine.append
    continue
g[...]...
```
But if state == done and ASK matches, that's the 46. Do we want all 46 in quarantine? The user already knows they are done. Quarantine could be noisy. Maybe only quarantine contradictions where first mark says not_todo but正文 says待办/需用户, not all done historical. The problem asks A28/A78 specifically. For done with historical ASK, it's expected append-only; no need third class? But to avoid default hiding, maybe report count "已排除：done 46, not_todo 4". That's transparency. We can say:
- Main `等你`: F.
- Separate report buckets:
  - `已收口但历史提到等你`: count 46 (excluded, no action)
  - `非待办但正文称待办/需用户`: A28/A78 (excluded from main but visible as `⚠ 矛盾 2`)
This is better than lumping all 46 as quarantine.

What about A54/A128? They are not_todo and body says not todo, so exclude normally. They may also match ASK? If they do, they might be in "已收口/非待办但提到等你" report. Not main.

So Q1 ③: A28/A78 should be **third class** visible, not main waiting, not silently excluded. Why not retain? Because first mark 📝 is the authority for not_todo; keeping them would violate the same reason B is wrong (includes non-todo). Why not exclude silently? Because text says待办 and ASK, so could be a data error; default hiding would risk missing user action. So third class.

Now, is F "correct"? I'd say: F is correct as the main predicate, with the third-class overlay. Without overlay, F is incomplete because it silently drops contradictory A28/A78. So answer: ① F is the right base, but not the whole fix. ② Choose F + quarantine, not pure F. ③ Third class.

Need maybe mention "state = _state_of(it["status"])" uses full status; ensure `_state_of` itself has full substring fallback. But for F, the fallback only affects open vs unknown, both included. So no issue. For not_todo/done, it uses first mark. If first mark done but text open, F excludes. To guard, add quarantine for `state == done` and `_is_done` says not done? But we don't want to change 未收口. We can mention: If your repo's `_is_done` says "not done" for any of the 46, do not put them in main (because their first mark is done) but put them in `⚠ 状态矛盾/待判` and do not claim they are done. However, if `_is_done` is known to have false positives due to historical open marks, it may over-quarantine. But better visible. The problem's Q3 warns about this. Should we include this in Q1? Yes, as a caveat.

Let's try to derive the 46. They are old waiting items with first mark ✅. The original script counted them because ASK in blob. If they have first mark ✅ but status contains open marks, `_state_of` returns done. `_is_done` might return False. If we want to be safe, we can cross-check:
- Main `等你`: F waiting 30.
- Exclusion report:
  - `done_excluded`: state==done and ASK match. Count 46.
  - Among them, if `_is_done` says not done or status has live open evidence, mark `⚠ done但未收口证据` (maybe some of the 36). Do not silently call them done.
  - `not_todo_excluded`: state==not_todo and ASK match. Count 4 (A54,A128,A28,A78). Among them, A28/A78 contradictory -> `⚠`.
This is transparent.

But the user's question: "我倾向 F ... 但 F 会把 A28/A78 排除... 请判断 ① F 是不是对的？② 若不是，你选哪个，为什么？③ A28/A78 这类... 应当排除、保留、还是单列第三类（⛔ 不许默认藏）？" So answer: F is the right main domain, but pure F is not sufficient; choose F + third class. For A28/A78, third class.

Now Q2: The extra=46. If we add third class, extra might include those. The assertion should not red for terminal extras. But if third class contradictions are among extras, maybe they should be red? Let's propose:
- `W` main waiting.
- `S` slice, `U` ungrouped.
- `Q` quarantine (contradictions / excluded but需人工).
- `T` terminal/non-todo (done/not_todo without contradiction).
- Assertion:
  1. `W ⊆ S ∪ U` (missing red).
  2. `(S ∪ U) \ W ⊆ T ∪ Q` (extra must be explained; if any other -> red).
  3. `W ∩ (T ∪ Q) == ∅` (waiting cannot be terminal/quarantine).
  4. Report `Q` separately; if `Q` non-empty, it's a warning/red? Since it needs human, maybe red? The problem says third class not hidden. It could be yellow warning, not coverage failure. But to be safe, make it a separate health check red/warn. The coverage assertion itself can be green if extras are T/Q? Hmm.
Maybe better: Coverage assertion remains two-sided over the **actionable population**:
- Missing red.
- Extra non-explained red.
- Extra terminal report-only.
- Extra quarantine warning (not coverage red, but separate red/warn because needs human). This avoids forcing re-cluster. It still checks extra.

Need answer "这个「多」应当 (a) 仍然判红... (b) 降为只报告不判红 (c) 其他？" I'd say (c): split. The raw "多" is not a single thing. "多而终态/非待办" -> report-only (not red). "多而非终态/矛盾" -> red. This is the only way to satisfy both no re-cluster and no one-way guard. If all 46 are terminal, the assertion is green with a report. If any extra is not terminal, red.

Update prescription text: as above.

Now Q3: We can tie to Q2: The same "split by state" principle. The general path is "don't unify predicates; unify status parsing and keep per-consumer projections." We can outline.

Let's also mention "ASK 正则本身不动" in Q1 implementation. Use `ASK.search(blob)` unchanged. The domain filter is outside.

Potential final answer structure:

```
结论
Q1: 选 F+Q（F 为主体，另设矛盾桶）。主“等你”= state_of(status) not in {done, not_todo} and ASK.search(text+status)。A28/A78 不留在主，不静默丢，进 Q。
Q2: (c) 分类多。断言保持双向：缺必须 0；多必须全部可解释为终态/非待办或矛盾桶；非终态多判红。终态多只报告。处方改为不重聚类。
Q3: 不抽单一谓词。抽统一状态解析器，消费者各自投影。_is_done 保持现状/冻结，迁移需 golden tests。
```

Then detailed reasoning.

Let's write in Chinese. Desired oververbosity 5: moderate detailed. But this is a complex question; final can be fairly long. We need not be too terse. We'll include code sketches.

Let's formulate Q1 code sketch:

```python
state = _state_of(it["status"])
blob = it["text"] + it["status"]  # ASK regex unchanged
is_ask = ASK.search(blob)

if state in ("done", "not_todo"):
    if is_ask:
        if state == "not_todo" and TODOISH.search(it["status"]):
            g["⚠ 矛盾/待判"].append(it["id"])
        else:
            g["已排除"].append(it["id"])  # or just counters
    continue

g["等你" if is_ask else ...].append(it["id"])
```

But we need not add new regex maybe TODOISH? The problem says don't touch ASK, but can add? Better not add new regex? We can use existing `DONE_MARKS`/`NOT_TODO_MARKS`? To detect A28/A78, check if `_lead_mark(status) == "📝"` and `"待办" in status`. But "待办" is not in ASK. We can define a small local `TODO_WORD = ("待办",)`? Is that allowed? They only forbade changing ASK regex. Adding a separate detector is okay? Maybe. We can say "不新增/改动 ASK；矛盾桶可以先用人工规则，例如首标记 ∈ NOT_TODO_MARKS 且状态正文含「待办」/「需用户」". But "需用户" is in ASK. For A28/A78, "待办". So use `TODOISH = re.compile(r"待办")`? But adding regex may drift? It's separate. Could just `if "待办" in it["status"]`. Fine.

But if we put all state not_todo and ASK into矛盾桶, A54/A128 might also? They don't have "待办"? A54 says "它本身不是待办" contains "待办" but with "不是待办" negation. If we naively search "待办", we'd flag A54. Need be careful. The problem says A54 has "它本身不是待办" so "待办" substring but negated. A128 "已裁决：两边都不做". We need not design exact detector, just principle: detect positive todo/action evidence, not mere substring "待办". For A28/A78, "📝 待办（低优先）" is positive. A54 "不是待办" should not. We can say use a small parser/manual list? But user asked for advice, not implementation. We can say "单列第三类，判定为：首标记 ∈ NOT_TODO_MARKS 且正文有正向待办/需用户语义（不是仅仅出现「待办」二字，需排除「不是待办」这种否定）". Good.

What about A28/A78: They have first mark 📝 and status text "📝 待办（低优先）". The first mark itself is 📝, then text says待办. That's contradictory. We can detect: `_lead_mark == "📝"` and `re.search(r"(?<!不是)待办", status)`? Chinese lookbehind? Not necessary. Just mention.

Now Q2 code sketch:

```python
W = set(g["等你"])
S = slice_ids
U = ungrouped_ids
T = {it["id"] for it in items if _state_of(it["status"]) in ("done","not_todo")}
Q = set(g["⚠ 矛盾/待判"])

missing = W - (S | U)
extra = (S | U) - W
extra_terminal = extra & T
extra_quarantine = extra & Q
extra_unknown = extra - T - Q

assert not missing
assert not extra_unknown
# extra_terminal is report-only
# extra_quarantine is warning/red? separate
```

But note W excludes Q, so Q not in W. If Q items are in slice, they are extra_quarantine. If Q items not in slice, they are missing? W doesn't include them, so no. They are separate.

The assertion `片表 ∪ 未分组 == g["等你"]` originally. New:
```
W ⊆ S ∪ U
(S ∪ U) \ W ⊆ T ∪ Q   # all extra explained
W ∩ (T ∪ Q) == ∅
```
If extra_unknown non-empty -> red. If extra_terminal -> report. If extra_quarantine -> report/warn. This is symmetric.

Prescription text:
- 缺: "把缺的 W 加入未分组/片表挂接；禁止重聚类。"
- 多-终态: "片表中 N 项已终态/非待办，因不重聚类保留；仅报告。"
- 多-矛盾: "片表中 N 项在矛盾桶，需人工确认状态；不重聚类。"
- 多-未知: "红：片表含 N 项既不在等你且非终态/非矛盾；检查状态解析或人工归类。"

Now Q3: We'll write in paragraphs.

Let's also mention "② 的实测反例说明「首标记」统一谓词对它是错的" — so any global predicate like `_lead_mark` is out. But the injection's fix uses `_state_of` which uses first mark. Is that inconsistent? We'll clarify: It is a **domain filter for this consumer**, not a global closure predicate. The same first mark may be weak for done in `_is_done`, but for "等你" we use it with quarantine. Actually if first mark done can be stale, we should not rely solely. Hmm. Let's phrase: "F 的主体可以，但不要把 `_state_of` 当成跨模块的真理。它是这个消费者的域过滤器；凡是它把 ASK 项排除的，都要进排除审计，尤其 done 项如果 `_is_done` 说未收口，必须进矛盾桶，不能静默丢。" This addresses the conflict. So main waiting remains F, but exclusions are audited. If some of the 46 are true unclosed, they appear in audit, not main. But if they are true waiting, should they be in main? The audit would show them; user can decide. But the script's main count might still miss them. To avoid missing, maybe if `_is_done` says not done, we should include in main? But that would inflate with false positives. The problem's priority is "不许默认藏". So audit is acceptable. If the audit is non-empty, the script can print "另有 N 条被排除但状态矛盾，需先看". That prevents silent missing.

But Q1 asks "人口域该取哪一个?" If we say F + audit, main domain is F. Good.

Let's consider if there is a better candidate than F: maybe `G = _state_of ∉ {done, not_todo} 且 (ASK.search(blob) 或 矛盾)`? That would include contradictions in main, increasing count to 32. But user wants main "等你" to be actionable. Contradictions are not confirmed actionable. Separate bucket better.

What about unknown state? F includes unknown. If unknown and ASK, counted. Is that safe? Unknown could be missing status. If ASK in text, maybe true waiting. Keeping unknown avoids missing. Good.

Now Q3: We can mention "不要试图用一个 `_is_actionable` 替换 ASK/COND 和 _is_done。因为 `_is_done` 的问题是关闭判定，需要 event order；注入的问题是行动归属，需要 ASK 在当前上下文。二者输入同为 status，但决策函数不同。"

Let's write final answer in Chinese with headings.

Possible final:

```
Q1 结论：F 作为主域是对的，但必须加“矛盾/审计桶”。主等你 = _state_of(status) not in {done, not_todo} and ASK.search(text+status)。A28/A78 不进主等你，单列 ⚠ 矛盾；不是保留到主，也不是静默排除。
理由...
```

Then "为什么不是 B/C/D/E..." brief.

Q2:
```
(c) 分类多。不能 raw red，也不能只报告。断言改成双向带解释：
missing = W - (S ∪ U)
extra = (S ∪ U) - W
extra_terminal = extra ∩ T
extra_bad = extra \ (T ∪ Q)
assert missing == 0
assert extra_bad == 0
report extra_terminal, extra_quarantine
```
If all 46 in T, green with report. If any extra_bad, red. Update prescription.

Q3:
```
正确路径：不抽统一谓词，抽统一状态解析器；各消费者保留自己的投影。迁移步骤...
```

Let's ensure no forbidden suggestions: "不改未收口判决数" — in Q3, we say leave _is_done unchanged. "不重新聚类片表" — we say no re-cluster. "不动 ASK 正则" — we say keep ASK. "不写生产库" — not relevant.

Let's maybe include a table for Q1? Not necessary.

Let's refine Q1 details:

- A3/A52/A8: F includes because domain open and ASK on full blob. D/E would drop. So F wins.
- A54/A128: F excludes because not_todo. B would keep. So F wins.
- A28/A78: F excludes, but they are contradictory. Put in third class. This is the only thing F missing.
- If pure F: "silent exclusion" of A28/A78. So not pure F; "F + Q".

Implementation note:
```
state = _state_of(it["status"])
if state in ("done","not_todo"):
    if ASK.search(blob):
        g["已排除/矛盾"].append(...)
    continue
...
```
But for done with ASK, if we put all 46 in "已排除/矛盾", it might be noisy. We can separate:
- `done_excluded`: state done and ASK -> report count, no action.
- `not_todo_contradiction`: state not_todo and positive todo evidence -> `⚠`.
This is clear.

Q2 with quarantine: If extra includes `not_todo_contradiction`, the assertion might not red if Q allowed. But maybe Q should be red? Since it's unresolved. I'd say "Q 可以单独判红/黄，不混入覆盖断言的红；但绝不能默认藏." The coverage assertion can be green if all extra terminal; Q is a separate health warning. If user wants strict, make Q red. But the question asks about the "多" from slice. If extra=46 and all are done, coverage green with report. If some Q, separate warning. Good.

Let's write final in a coherent way.

Potential final text:

```
先给结论：
Q1：主口径取 F，但实现为 F + 矛盾桶。A28/A78 单列第三类，不进主“等你”，也不静默丢。
Q2：不是 a/b，是 c：对“多”做分类双向断言。终态/非待办的多只报告；非终态的多仍判红。
Q3：不抽单一谓词；抽统一 status parser，各消费者用不同投影。_is_done 先冻结，不改判决数。
```

Then details.

Let's consider if "F + 矛盾桶" changes the count? Main count 30, plus `⚠ 2` (A28/A78) and maybe `已排除 50`. The header could print:
```
⭐ 等你 30（另有 ⚠ 状态矛盾 2，已排除终态/非待办 50）
```
This avoids hidden.

Now Q2: If we use F+Q, the assertion `片表 ∪ 未分组 == g["等你"]` should maybe compare to `W` only. Extra 46 includes those excluded. If Q items are in slice, extra includes them. If Q is separate, then extra_quarantine = extra ∩ Q. Should extra_quarantine be red? Since Q needs human, yes maybe red or yellow. The user says "不许默认藏". Red is safe. But if Q items are not in slice, they are not extra; they are just warnings. The coverage assertion doesn't need to red for them. But maybe a separate assertion checks Q empty. We can say: Q non-empty is its own red/warn, not part of coverage. That's fine.

Now Q3: Let's maybe include a small list of projections:

| consumer | question | projection |
| injection | 现在是否等用户点头 | `state ∉ {done,not_todo}` + ASK on current actionable text; exclude terminal history; Q for contradictions |
| _is_done | 是否已收口 | latest terminal event vs later reopen; not first mark, not any substring. But keep current behavior frozen due to constraint. |
| _state_of | 当前四值 | parser's current state; fallback full substring deprecated. |

This is good.

Let's ensure we don't suggest changing `_is_done` now. We can say "长期应改，但现在不动，因为仓规说改了会变 36 项判决数；先写测试锁住现状."

Now final answer. We'll write in Chinese. Use moderate detail. Let's craft.

Need be careful with "覆盖缺/多" terms. Define W, S, U. Use `T = done/not_todo`. `Q = contradiction`.

Let's write final.
