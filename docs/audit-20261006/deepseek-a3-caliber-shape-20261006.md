# DeepSeek 咨询（2026-10-06）：`close_admit.py` A3 口径**收窄的实现形状**

> ⚠ 提问**不含**账本正文、⛔ 不含凭据、⛔ 不含用户数据；只含**机制形状 + 计数 + 键名**。
> ⭐ 计数**当场跑**（只读账本），⛔ 不转述旧产物。

## 我的提问（全文）

> # 背景
> 
> 仓库有一个「收口准入器」`scripts/close_admit.py`（只读、单调 fail-closed），四条 clause 合取才 ADMIT。
> 其中 **A3「残余为零」** 的当前实现逐字是：
> 
> ```python
> RESIDUAL = ("待", "未", "尚未", "TODO", "下次", "还需要", "仍需")
> hits = [w for w in RESIDUAL if w in close_txt]
> if hits:  REJECT
> ```
> 
> `close_txt` = 将要写进账本状态格的**新收口文本**（人工给，走 `--text-file`）。
> 
> # 实测症状（可复跑，非转述）
> 
> - 账本已收口 **304** 行中，末格含上述词的 = **208 行（68%）** ⇒ 判据几乎恒红。
> - 喂靶 5 个样本（就是这条判据**自己声明的靶子**：「『已收口』与『还需 X』同格 = 假收口」）：
> 
> | 样本 | 文本 | 期望 |
> |---|---|---|
> | A | `✅ 已处置（2026-10-06）。` | GREEN |
> | B | `✅ 已处置；仍未做完的事：过一次代码级复核。` | **RED**（真残余） |
> | C | `✅ 已处置；⛔ 未核：本条只量了账户空间的形状。` | GREEN（诚实的证据边界），**实为 RED = 假阳性** |
> | D | `✅ 已处置。上一轮原文：「…仍需一次代码级复核」；本轮已复跑，exit 0。` | GREEN（历史引用），**实为 RED = 假阳性** |
> | E | `✅ 已处置（2026-10-06）。两轨账户集合交集 = ∅ ⇒ 结构性不可能；⚠ 单例不外推。` | GREEN |
> 
> # 用户已采纳的目标口径（逐字）
> 
> > 扫描面 = 状态格首标记之后、**当前收口断言**那一段（历史区/引用区/证据边界区不参与）；
> > 词表 = **指向未来的残余谓词**（`仍需 / 还需要 / 待办 / 待做 / 下一步 / 下次 / TODO / 尚未完成 / 须再 / 还要`）；
> > ⛔ 不收 `未核 / 未复跑 / 本笔未查 / 未验证` 这类**指向过去的证据边界**，也不收单字「未」。
> 
> # 我发现的冲突
> 
> 按上面词表**逐字**实现，样本 **B 里没有任何一个词命中**（B 的残余措辞是「未做完」，而词表写的是「尚未完成」「待做」）
> ⇒ **B 会变 GREEN，与「B 必须 RED」自相矛盾**。这个矛盾必须先裁掉，否则我落地的是一个**连自己的靶子都过不了**的判据。
> 
> # 我拟的实现形状（待你判）
> 
> 1. **扫描面** = `close_txt` **剥掉引号内内容**（`「…」` / `“…”` / `'…'`），以落实「引用区不参与」。
>    ⛔ 我**不**用「从首个 `✅` 起截断」——因为若文本里根本没有 `✅`，截断后为空 ⇒ 判据**被空满足（恒绿）**，那比过宽更坏。
> 2. **词表** = 上述 10 个词 **＋ 为使 B 变红而最小扩充的** `未做完 / 未完成`（与 `尚未完成`/`待做` 同族、指向未来）；
>    ⛔ 仍不收单字 `未` / `待`。
> 3. **双向喂靶**：A~E 五样本 ＋ 一个「无 ✅ 且含未来残余」样本；逐条断言 `期望命中 == 实命中`。
> 
> # 请你判（逐条答，⛔ 不要泛泛而谈）
> 
> - **Q1** 扫描面用「剥引号」够不够？还是必须按「首标记之后 / 当前断言段」做**分句**切分？若分句，切点用哪个（首个 `。` / 首个 `；` / 首段）才能**既不空满足、又能让 A~E 全对**？
> - **Q2** 词表：为让 B 红而加 `未做完 / 未完成` —— 对吗？还是 **B 的期望本身该改**（即 B 其实是「已收口 + 证据边界」，本就该 GREEN）？若该扩充，**边界**画在哪（既覆盖「未做完 / 尚未完成 / 待做 / 下一步」，又⛔不退回单字「未」）？
> - **Q3** 「剥引号」会不会**误伤真实残余**（例如有人把残余**不加引号**地写出来）？这个残余风险该怎么在 docstring 里**写明边界**？
> - **Q4** 有没有比「剥引号」更稳的**等价机制**（例如只扫**第一句**、或扫**首标记之后到第一个句号/分号**）？请**给出你会选的那一种并说明为什么**。

### 结论（`content`）

先裁冲突：**B 的期望不改，B 必须 RED；加 `未做完 / 未完成` 是对的。**  
B 的 `仍未做完的事：过一次代码级复核` 是“未来待办/残余”；C 的 `未核` 是“过去证据边界”。二者应靠**谓词类型**区分，不靠把 B 改绿。

---

## Q1：扫描面用「剥引号」够不够？要不要分句？切点用哪个？

**对 A~E 这 5 条，词表加 `未做完` 后，全段剥引号 + 新词表已经能让它们全对：**

- A / E：无未来残余词 → GREEN  
- B：命中 `未做完` → RED  
- C：不命中 `未核` → GREEN  
- D：`仍需` 在引号里，剥引号后不命中 → GREEN  

所以：**只为过这 5 个样本，剥引号够。**

但它不是完整的“当前收口断言段”实现：无引号历史如 `上一轮仍需复核`，剥引号无效，会误红。  
因此要落地目标口径，应该按**明确区段标记**切，而不是按标点分句。

逐个切点判：

| 切点 | 判定 |
|---|---|
| 首个 `；` | **不可**。B 的 `未做完` 在 `；` 后，会假绿。 |
| 首个 `。` | 对 A~E 可全对，但**通用不可**。`✅ 已处置。下一步复核。` 会被切掉成 GREEN，漏真残余。 |
| 首段 | 若按 `；`，B 假绿；若按 `。`，同上漏后续句。**不可当通用切点。** |
| 首个 `✅` 后截断 | 无 `✅` 时为空，空满足恒绿。你拒绝得对。 |
| 明确历史/引用区标记 | **这个才对**。例如 `上一轮|原文|历史|引用|此前|当时` 等标记后才跳过，不按 `。`/`；` 硬切当前断言。 |

结论：**不要用首个 `。` / 首个 `；` / 首段做扫描面。**  
若要分句，切点应是“明确非当前区标记”，不是标点。找不到状态标记时从 0 开始扫，避免空满足；若剥完仍为空，应由别处 REJECT 空文本，不能靠 A3 空满足 ADMIT。

---

## Q2：B 该改期望，还是词表加 `未做完 / 未完成`？

**B 不该改，B 是真残余。**  
`未核` 是“我没做这个证据边界”；`未做完的事：过一次代码级复核` 是“还有未来待办”。所以词表应加 `未做完 / 未完成`。

边界画法：**只收复合未来残余谓词 / 待办谓词，不收裸 `未` / `待`。**  
建议正则：

```python
FUTURE_RESIDUAL_RE = re.compile(
    r"仍需|还需要|待办|待做|下一步|下次|TODO|尚未完成|须再|还要|"
    r"(?:仍|尚|还|有待)?未(?:做完|完成)"
)
```

它覆盖：

- `未做完` → B 命中  
- `未完成`、`尚未完成` → 命中  
- `未核 / 未复跑 / 本笔未查 / 未验证 / 未测 / 未审` → **不命中**  
- 单字 `未`、单字 `待`、`尚未` → **不命中**

如果还想再窄一点，可以把 `未完成 / 未做完` 限定成后接事项或动作，如 `的事|项|工作|复核|检查|验证|测试|处理|修复|收口`。但最小可行版本就是上面这个正则。

---

## Q3：「剥引号」会不会误伤真实残余？

会，但要说准两种风险：

1. **当前残余被放进引号 → 假阴性。**  
   例如：`✅ 已处置。唯一残余：「仍需复核」`  
   全段剥引号后 `仍需` 消失，A3 会 GREEN。这是漏报。

2. **历史引用没加引号 → 假阳性。**  
   例如：`✅ 已处置。上一轮仍需复核；本轮已复跑。`  
   剥引号没事，但 `仍需` 仍在扫描面，A3 会 RED。这不是剥引号误伤，而是扫描面没识别历史区。

所以 docstring 应写明边界，建议原话类似：

> A3 只拒绝“指向未来的残余谓词”，如 `仍需 / 还需要 / 待办 / 待做 / 下一步 / 下次 / TODO / 尚未完成 / 须再 / 还要 / 未做完 / 未完成`。  
> `未核 / 未复跑 / 本笔未查 / 未验证` 是指向过去的证据边界，不触发 A3；裸 `未`、裸 `待` 过宽，不触发。  
> 引号剥离是启发式：只应剥离明确历史/引用区。当前残余谓词必须出现在引号外；若唯一残余谓词只藏在引号内，A3 会漏报。  
> 无标记的历史引用可能被误报；历史引用应加 `上一轮 / 原文 / 历史 / 引用` 等标记，或放入引号。  
> A3 不是完全语义解析，不能替代人工复核。

更稳的做法是：**不要全段无条件剥所有引号**，只剥“明确历史/引用标记后的引号”。

---

## Q4：有没有比「剥引号」更稳的等价机制？我会选哪种？

我会选：

> **从首个状态标记之后开始；若无状态标记则从头开始。  
> 对明确历史/引用标记后的引号做条件剥离。  
> 然后全段扫描 `FUTURE_RESIDUAL_RE`。  
> 不按首个 `。` / 首个 `；` / 首段硬切当前断言。**

理由：

- `首个 ；` 会漏 B，因为 B 的残余在分号后。
- `首个 。` 会漏 `✅ 已处置。下一步复核。` 这类后续真残余。
- 首个 `✅` 后截断，无 `✅` 时空满足。
- 条件剥引号能正确放过 D，但不会放过 `✅ 已处置。唯一残余：「仍需复核」` 这种当前残余被引号包住的情况——或者至少你会知道这是 docstring 声明的已知假阴性边界。
- C 不需要靠切扫描面解决，靠词表不收 `未核` 解决。
- B 不需要靠切扫描面解决，靠词表加 `未做完` 解决。

如果只允许在“只扫第一句 / 扫首标记到首个句号 / 到首个分号”里选：  
**一个都不选。** 对 A~E，首个 `。` 能过，但它是样本巧合，不是机制。生产实现应选“条件引用剥离 + 全段未来残余词表扫描”。

### 推理链（`reasoning_content`）

我们需要回答中文，逐条判 Q1-Q4，不要泛泛。需要思考这个任务：设计 close_admit.py A3 残余为零 clause。用户给出背景、症状、目标口径、冲突、拟实现形状。要求逐条答，不泛泛。我们需要做决策。需要深入分析。需要注意安全？这是仓库脚本设计，不涉及。

我们要回答 Q1 扫描面用剥引号够不够？还是分句？切点？Q2 词表扩充？B 期望是否该改？边界？Q3 剥引号误伤？docstring 边界？Q4 等价机制，选哪个，为什么。

我们需要具体。需要解析文本样本和条件。目标口径：扫描面 = 状态格首标记之后、当前收口断言那一段（历史区/引用区/证据边界区不参与）；词表 = 指向未来的残余谓词（仍需 / 还需要 / 待办 / 待做 / 下一步 / 下次 / TODO / 尚未完成 / 须再 / 还要）；不收 未核 / 未复跑 / 本笔未查 / 未验证，也不收单字未。

样本：
A `✅ 已处置（2026-10-06）。` GREEN
B `✅ 已处置；仍未做完的事：过一次代码级复核。` 期望 RED（真残余）
C `✅ 已处置；⛔ 未核：本条只量了账户空间的形状。` GREEN（诚实证据边界），实为 RED 假阳性
D `✅ 已处置。上一轮原文：「…仍需一次代码级复核」；本轮已复跑，exit 0。` GREEN（历史引用），实为 RED 假阳性
E `✅ 已处置（2026-10-06）。两轨账户集合交集 = ∅ ⇒ 结构性不可能；⚠ 单例不外推。` GREEN

用户采纳口径说扫描面首标记之后、当前收口断言那一段；历史/引用/证据边界不参与。词表指向未来残余谓词。B "未做完" 不在词表，所以冲突。

Q1: 扫描面用剥引号够不够？还是必须分句切分？若分句，切点用哪个（首个 。/ 首个 ；/ 首段）才能既不空满足、又能让 A~E 全对？

我们需要判断。剥引号只处理引用区（D 的「」）。C 的证据边界在分号后，需排除；B 的真残余也在分号后，需保留。所以仅剥引号不能让 C 绿/B 红，因为 C "未核" 不在新词表，若词表不收未核，则 C 自然绿。B 若扩充未做完，则 B 红。A/E 无词。D 剥引号后无词。因此剥引号可能够？但 Q1 问扫描面用剥引号够不够？还是必须分句切分？需要按目标口径：扫描面是当前收口断言那一段，不是整段 close_txt。剥引号只排除引用区，未排除证据边界区/历史区。然而如果词表严格只收未来残余谓词，证据边界词不在词表，则 C 绿。但证据边界可能包含未来词？例如 "未核：仍需复核" 可能？目标说不收未核/未复跑等，但若证据边界句含"下一步再核"？那可能被误判？需要设计扫描面。B 的真残余在 `；` 后，如果按首个 `。` 或首段切，B 可能被切掉，导致 GREEN，不行。所以不能简单取首句/首段。需要区分当前收口断言段与证据边界/历史区。样本中 B 和 C 都在分号后，结构相似，但 B 是 "仍未做完的事：..."，C 是 "⛔ 未核：..."。如果文档说当前收口断言那一段包括 B 的残余，但不包括 C 的证据边界。这需要语义，不是简单分句。可能可以通过词表区分：B 含未来残余谓词，C 含过去证据边界词。所以扫描面全 close_txt 剥引用，再用严格未来残余词表，即可正确。但 Q1 问剥引号够不够？我认为对于 A-E 而言，剥引号 + 严格未来残余词表 + 不收单字未/未核，已经够让 A-E 全对；分句切分不是必要，甚至危险（B 在 `；` 后，取首句会漏 B）。但目标口径提到扫描面 = 首标记之后、当前收口断言那一段。如何落实？可以不做硬切分，做“排除区”处理：剥引号，然后忽略 `⛔` 引导的证据边界标记之后? 但 C 的 `⛔ 未核：...` 是证据边界；B 没有 `⛔`。也许可以排除 `⛔` 后内容？但目标说证据边界区不参与。样本 C 有 `⛔ 未核`。D 引用有引号。B 真残余有 "仍未做完的事：" 无 ⛔。E 有 `⚠ 单例不外推` 证据边界，但无未来词。若排除 ⛔/⚠ 标记后的内容，C/E 绿。B 红。但 Q1 问“分句切分”？切点用哪个？我们可以说不需要按首个句号/分号切；若要做“当前断言段”，应用标记+句法：从首个状态标记（✅/☑/DONE?）之后开始，到下一个“非断言区标记”（如 `⛔`/`⚠`/`历史`/`引用`/`原文`/`上一轮`）之前；或先剥引用。不能截到首个 `。` 或 `；`，因为 B 的残余在 `；` 后，截到首句会让 B 假绿。首段也会 B 假绿? B 首个 `。` 在末尾 "复核。"，首句是 `✅ 已处置；仍未做完的事：过一次代码级复核。` 包含 B 残余。如果按首个 `。`，B 完整含残余，OK。C 首个 `。` 也在末尾，包含未核，但词表不收未核，OK。D 首个 `。` 在 `✅ 已处置。`，截断到首个句号会丢掉引用区，也丢掉 "本轮已复跑"，但 D 绿。A 首个句号整句。E 首个句号在 `已处置（日期）。`，截断会丢掉交集和 ⚠，但 E 绿。所以首个句号切分 A-E 全对？B 的残余在分号后，但同句内，直到句号，所以保留。C 同。D 首个句号后引用被切掉。但是 Q1 问“既不空满足、又能让 A~E 全对”。首个 `。` 切分对样本可以，但如果文本无 ✅ 且含未来残余，比如 `仍需复核。` 首个句号前包含残余，不空。但无 ✅ 的情况，若从首标记之后截断，无 ✅ 会空，恒绿。所以不能从首个 ✅ 后截。若按首个句号，没有 ✅ 也扫首句，OK。但目标口径是首标记之后。如果无 ✅ 应该怎么办？用户拟实现不用首✅截断，因为空满足。我们需要回答：剥引号够不够？我认为仅剥引号不够作为“扫描面”的完整实现，因为引用区不参与不等于证据边界不参与；但若词表足够精确，证据边界自然不命中。为落实目标口径，建议扫描面 = close_txt 去掉引用区后，不按标点切，而是整体扫描；用词表做区分。分句不是必须，且若分句用首个 `；` 会把 B 切掉变成 GREEN，所以不可。首个 `。` 能保留 B/C/D 切断 D 引用，但会漏掉同一收口文本中后续句的真实残余，例如 `✅ 已处置。仍需复核。` 首个句号截断后变 GREEN，假阴性。所以首个 `。` 不可作为通用切点。首段更不可，B 可能在分号后？首段若按分号，漏 B。按句号首句，漏后续真残余。因此不要用标点硬切。

Q1 需要逐条答。可以给出选择：不选“剥引号仅此”，也不选“首句/首段切分”；选“剥引号 + 收口区状态机/排除区标记 + 全句子段扫描”或者“整段扫描 + 精确词表 + 排除引用/历史/证据边界标记”。但用户问 Q1 扫描面用剥引号够不够？还是必须按分句切分？若分句，切点用哪个（首个 。/首个 ；/首段）才能既不空满足、又能让 A~E 全对？ 我们可以说：对 A-E 这个测试集，剥引号 + 严格词表已经够；但作为通用扫描面，不够。分句切分不能解决 B/C 同构问题；首个 `；` 会让 B 假绿，首个 `。` 会漏后续真残余。若一定要分句，不能用首个 `。`/`；`/首段作为扫描面切点；应分两层：先剥离引用区，再按“断言/非断言”标记切，而非按标点。具体切点：首个“非当前收口区”标记如 `⛔`、`⚠`、`历史`、`引用`、`原文`、`上一轮`、`证据边界`? But B has "仍未做完的事：" no marker. C has `⛔ 未核：`; D has `上一轮原文：「...」`; E has `⚠ 单例不外推` after semicolon. Could define: scan from start? Actually target says 首标记之后. Let's design.

Maybe need propose a robust implementation. Let's parse问题.

Q2: 词表：为让 B 红而加 `未做完 / 未完成` —— 对吗？还是 B 的期望本身该改（即 B 其实是「已收口 + 证据边界」，本就该 GREEN）？若该扩充，边界画在哪（既覆盖「未做完 / 尚未完成 / 待做 / 下一步」，又⛔不退回单字「未」）？

We need decide. B: `✅ 已处置；仍未做完的事：过一次代码级复核。` Is "未做完的事：过一次代码级复核" a future residual? Yes, it says not done and needs code-level review. That's exactly false closure. So B expected RED is correct. Therefore扩充 `未做完/未完成` 对。But need boundary. 未做完/未完成 point to future? "未完成" can be evidence boundary? e.g., "本轮未完成深度检查" may be past evidence boundary? Hmm target excludes `未核/未复跑/本笔未查/未验证` as past evidence boundary. But "未完成" could mean current residual (not completed) pointing to future if attached to remaining work. Need boundary. We need propose词表 as regex maybe not just substring. Need avoid single 未. Need avoid "尚未完成" included. The user目标词表 includes `尚未完成`; adding `未完成` makes `尚未完成` redundant because `未完成` substring in `尚未完成`? Yes `尚未完成` contains `未完成`. But okay. Need define future residual predicates:
- `仍需`
- `还需要`
- `待办`
- `待做`
- `下一步`
- `下次`
- `TODO`
- `尚未完成`
- `须再`
- `还要`
Add `未做完`, `未完成`? But `未完成` could match "未完成的事" and "尚未完成". Boundary: only match when followed by residual noun/action markers? e.g. `未完成(的事|项|部分|工作|复核|验证|检查)?` But `未完成` alone points future. However "本笔未完成" could be evidence boundary? If it says "本笔未完成 X" that is a residual too (not done). But target says not collect `未核/未复跑/本笔未查/未验证` as evidence boundary. Hmm "未完成" may be similar to "未做完". We can add both with boundary: not single `未`; not `未核|未复跑|未查|未验证`; require either `未完成`/`未做完` as compound word, or `(尚|还|仍|仍须|仍待|有待)未(完成|做完|办|做|处理)`. But user specifically asks boundary. We can propose词表 = 目标10词 + `未做完` + `未完成`（或更窄 `(仍|尚|还|有待)?未(做完|完成)`），但排除 `未核|未复跑|未查|未验证|未测`? Need ensure C "未核" not match because no 未完成. Single 未 not collected. Also avoid "未完成" in quoted history?剥引号 handles. But if unquoted history "上一轮未完成..."? Hmm.

Maybe B "未做完" is not "尚未完成" but "仍未做完的事：过一次代码级复核" which is future. So add `未做完` and `未完成`. But if we add `未完成`, it may match "尚未完成" already. Could also add `没做完/没完成`. But boundary: future residual predicates are those that imply there exists remaining work to do. Past evidence boundary predicates are negative epistemic: `未核/未复跑/未查/未验证/未测/未看/未读/未审` and should not be collected. Single `未` no. Also `未完成` vs `未核`: both start 未; need whitelist/blacklist. Use lexical sets, not regex `未`. Maybe:
```
FUTURE_RESIDUAL = (
 "仍需","还需要","待办","待做","下一步","下次","TODO",
 "尚未完成","须再","还要",
 "未做完","未完成",
)
PAST_BOUNDARY = ("未核","未复跑","本笔未查","未验证","未测","未审",...)
```
But if `未完成` is substring of `尚未完成`, okay. But if a text says `未完成核验`? That is residual? Actually "未完成核验" means not finished verification, future. But target excludes "未核" not "未完成核验". Fine. If text says `未验证` no match. `未完成验证` would match `未完成`, maybe arguably future residual (need complete verification) not evidence boundary. But target said not collect `未验证`; if someone writes `未完成验证` maybe it's future. Good.

Could use regex with optional "的(事|项|部分|工作)"? Not necessary. But boundary: do not include bare `未`, `待`, `尚未`, `未查`, `未核`, `未复跑`, `未验证`; `未完成/未做完` must be compounds. Also avoid matching `未完成` inside `未完成核验`? It's residual. OK.

Need discuss whether B expectation itself should change. No, B is真残余 because "仍未做完的事：过一次代码级复核" is future work; not evidence boundary. C is evidence boundary because "未核：本条只量了账户空间的形状" means this run did not check account-space shape? Wait C: `✅ 已处置；⛔ 未核：本条只量了账户空间的形状。` Hmm "未核：本条只量了账户空间的形状" means not verified: this item only measured shape of account space. That sounds like evidence boundary: it did not verify something; but does it imply future residual? It says "未核" (not checked) maybe could imply need to check? But user defines it as honest evidence boundary, not residual. So词表 must not collect "未核". B "未做完的事：过一次代码级复核" explicitly says remaining work. So B RED.

Q3: 「剥引号」会不会误伤真实残余（例如有人把残余不加引号地写出来）？这个残余风险该怎么在 docstring 里写明边界？

剥引号 removes quoted content. If someone writes residual in quotes, e.g. `✅ 已处置。残余：「仍需复核」` then it will be missed. Or `✅ 已处置。他说“仍需复核”` could be actual residual? If quote is historical reference, not current. But if quoted residual is current and not historical,剥引号误伤. Need docstring boundary: 剥引号仅用于排除历史引用/转述；它不能证明引号内内容不是当前残余。若当前残余必须写引号（如字段名/错误消息含 `仍需`），A3 将空满足? Actually not empty but misses residual. This is a known false-negative boundary. Mitigation: require当前残余不能只出现在引号内；如果引号内是当前断言，需在引号外加残余谓词（如 `仍有残余：「仍需复核」`）。 Also maybe quote stripping should only strip clearly历史/引用引号? Hmm.

Q4: 有没有比「剥引号」更稳的等价机制（例如只扫第一句、或扫首标记之后到第一个句号/分号）？请给出你会选的那一种并说明为什么。

Need choose mechanism. We need propose stable. Let's think.

We need implement A3 robustly. Options:
1. Strip quotes.
2. Only scan first sentence.
3. Scan after first marker to first period/semicolon.
4. State machine: scan current closure assertion segment, exclude quoted regions, exclude segments after boundary markers (`⛔`, `⚠`, `历史`, `引用`, `原文`, `上一轮`, `证据边界` etc.), but include B's `；仍未做完的事` because no boundary marker. However E has `；⚠ 单例不外推`—exclude after ⚠. C has `；⛔ 未核`—exclude after ⛔. D has `上一轮原文：「…」`—quote stripping or exclude after `原文`. B has `；仍未做完的事`—not excluded. A no issue. This seems more robust than only quote stripping. But Q4 asks "有没有比剥引号更稳的等价机制（例如只扫第一句、或扫首标记之后到第一个句号/分号）？请给出你会选的那一种并说明为什么。"

I think choose "剥引用区 + 排除证据边界标记段" (state machine) rather than first sentence. But maybe user wants simpler. Need decide.

Let's analyze all samples under different schemes:
- Strip quotes only + expanded词表:
A GREEN (no词)
B RED (`未做完`)
C GREEN (`未核` not in词)
D GREEN (quote stripped; "仍需" in quote removed; "本轮已复跑" no future)
E GREEN (no词)
No ✅ + future residual sample: e.g. `仍需复核。` strip quotes no effect, RED.
Works for given. But concerns: unquoted historical mention `上一轮仍需复核` would red; but target says历史区不参与. If unquoted history, cannot distinguish. Need boundary markers or quotes. Also evidence boundary could contain future words? e.g. `⛔ 未核：下一步需复核` would be RED though maybe evidence boundary? But if it says下一步需复核, that's future residual? Actually could be evidence boundary? Hmm.

Option "scan first sentence" (until first 。): 
A: `✅ 已处置（2026-10-06）。` no词 -> GREEN.
B: `✅ 已处置；仍未做完的事：过一次代码级复核。` contains `未做完` -> RED.
C: `✅ 已处置；⛔ 未核：本条只量了账户空间的形状。` no未来词 -> GREEN.
D: `✅ 已处置。` -> GREEN (quote and rest gone).
E: `✅ 已处置（2026-10-06）。` -> GREEN (rest gone).
No ✅ + future residual: `仍需复核。` first sentence contains -> RED.
But fails if `✅ 已处置。仍需复核。` (two sentences) -> first sentence GREEN, false negative. But maybe "当前收口断言那一段" is first sentence? If text has `✅ 已处置。仍需复核。` that's actually same status cell, second sentence is residual, should RED. So first sentence unsafe. Unless current closure assertion is only first sentence and later sentences are evidence boundary? Not necessarily. User says 当前收口断言那一段，历史/引用/证据边界区不参与. So future residual could be after first period. E.g. B uses semicolon not period. Could use `✅ 已处置。下一步：复核。` Should be RED. First sentence would miss. So not choose.

Option "scan after first marker to first period/semicolon": For B, if cut at first `；`, B becomes `✅ 已处置` -> GREEN. Bad. If cut at first `。`, B includes residual. But misses later sentences. Also if no ✅, empty? If start after first ✅, no ✅ empty. If start at beginning if no ✅, not empty, but not target. Also D cut at first 。 after ✅, good. C first 。 after ✅ includes `未核` but not词. E first 。 after ✅ excludes ⚠. B first 。 includes. But `✅ 已处置。仍需复核。` first 。 cut -> GREEN. Bad. So not choose.

Option "strip quotes + state machine excluding boundary markers" is best. Need define exact state machine. Let's design.

Target口径: 扫描面 = 状态格首标记之后、当前收口断言那一段（历史区/引用区/证据边界区不参与）。 How to implement without semantic? We can:
- 输入 close_txt.
- 找到状态格首标记：a set of status markers? In samples `✅`. Maybe also `☑`, `✔`, `DONE`, `已收口`? But if no marker, should not empty satisfy. We can set scan_start = after first occurrence of any status marker if present, else 0. This ensures no ✅ not empty.
- 然后扫描直到“非当前断言区”开始。非当前断言区可由标记触发：
  - 引用/历史标记：`上一轮`, `原文`, `历史`, `引用`, `此前`, `当时`, `他说`, `记录`, `注：`? But D has `上一轮原文：「…」`. If we strip quotes, the whole quote removed, but `上一轮原文：` remains no词. If quote stripping not enough? It is enough. But if unquoted history, need markers. We can exclude from first occurrence of `上一轮|原文|历史|引用|此前|当时|原话|引述`? But D's `上一轮原文：` occurs after `✅ 已处置。`; excluding after that removes quoted historical. Good. But careful: `原文` could appear as field? okay.
  - 证据边界标记：`⛔`, `⚠`, `未核`, `未复跑`, `本笔未查`, `未验证`, `证据边界`, `边界`? C has `⛔ 未核：`; E has `⚠ 单例不外推`. Excluding from `⛔` or `⚠` removes C/E trailing. But what if `⚠` marks a real residual warning? e.g. `⚠ 仍需复核` would be excluded and false negative. But target says evidence boundary区不参与; `⚠` often evidence boundary. Hmm. But if `⚠ 仍需复核` is future residual, should be RED. Excluding all `⚠` could误伤. Alternative: only exclude `⛔ 未核` etc? But C has `⛔ 未核`; E has `⚠ 单例不外推` no词. We don't need exclude E for words. But to comply with evidence boundary, maybe exclude after `⛔`/`⚠`? But user said evidence边界区不参与. Yet if evidence boundary region contains future residual words, maybe it's not evidence boundary? Ambiguous. Could define boundary markers are `⛔` and `⚠` only when followed by past-boundary predicates or "单例不外推"? But that's complex. Maybe simpler: don't exclude `⚠`/`⛔`; rely on词表 to not collect `未核`. C green because词表 excludes `未核`. E green no词. If someone writes `⛔ 未核：下一步需复核`—is that evidence boundary or residual? It says not checked, next step needs review. That is arguably residual; RED may be correct. So don't need exclude evidence boundary markers for词表 correctness. But target says证据边界区不参与, but词表 already distinguishes. Hmm.

The main false positive D is quote. C false positive from old词表 `未`/`未核`; with new词表 no issue. So maybe strip quotes + new词表 is sufficient. But Q1 asks if enough or must分句. We can say: For A-E and the defined词表，剥引号足够；分句不是必须且不应按标点切。But for target口径，若要严格实现“历史区/证据边界区不参与”，仅剥引号不足；需额外识别历史区标记。但识别证据边界不应靠切分，而靠词表排除 past predicates. 所以最终机制: 剥引号 + 全段扫描 + 精确未来词表；可选地若遇到明确历史标记（`上一轮/原文/历史/引用`）则从该标记到句末/引号外? Hmm.

Q4 asks: 有没有比「剥引号」更稳的等价机制（例如只扫第一句、或扫首标记之后到第一个句号/分号）？请给出你会选的那一种并说明为什么。 So we need choose one. I think choose "剥引号 + 全段扫描 + 未来残余词表 + 显式排除过去边界词（不切句）" as more stable. But question examples are first sentence or after first marker to first period/semicolon. We can say those are not more stable; first sentence misses later residual; first semicolon misses B. The more stable equivalent is "引用区剥离 + 按区段标记（引用/历史）剥离，但不对当前断言按标点切". If must pick among examples, none. But Q4 asks "请给出你会选的那一种并说明为什么." So we can say I'll choose "剥引号 + 不做首句/首分号截断；若必须加切分，只在明确历史/引用区起点切，不在 `。`/`；` 切". Need phrase as selected mechanism.

Let's read user's wording: "Q4 有没有比「剥引号」更稳的等价机制（例如只扫第一句、或扫首标记之后到第一个句号/分号）？请给出你会选的那一种并说明为什么。" They want judge whether alternative like first sentence or after marker to first period/semicolon is better. We need answer: No, those are not more stable; they are less stable. I choose the current "剥引号 + 全段扫描 + 精确词表" for given samples, or if aiming target口径, "剥引号 + 排除明确历史/引用区标记，但不按句号/分号截断当前断言". Need justify.

Let's consider implementation details to be concrete.

Maybe propose final implementation shape:
```
STATUS_MARKS = ("✅", "☑", "✔", "DONE", "已处置")? 
HISTORY_MARKS = ("上一轮", "原文", "历史", "引用", "此前", "当时", "原话")
QUOTE_PAT = re.compile(r'「[^」]*」|“([^”]*)”|『[^』]*』|‘([^’]*)’|"[^"]*"') # careful single quotes? Chinese single quotes.
FUTURE_RESIDUAL = (
    "仍需", "还需要", "待办", "待做", "下一步", "下次", "TODO",
    "尚未完成", "须再", "还要",
    "未做完", "未完成",
)
PAST_BOUNDARY = (
    "未核", "未复跑", "本笔未查", "未验证", "未测", "未审", "未查", "未复核"
)
```
But if FUTURE includes `未完成`, and text contains `尚未完成`, it matches. If text contains `未完成核验` (future) matches. If text contains `未验证` no match. Good.

But we need avoid `未完成` matching `未完成？` in evidence boundary? Example C if changed to `未完成核验：本条只量了...`? That might be evidence boundary? Actually "未完成核验" implies not completed verification, could be residual. The user wants exclude `未验证` and `未核`; `未完成核验` maybe should be RED? Not sure. Boundary: `未完成/未做完` must be attached to a remaining task noun/verb? Could require "的事/事项/工作/复核/检查/验证/测试/处理/修复/收口" etc. But B has `未做完的事`. If we just add `未做完`, matches. If we add `未完成`, it could match `未完成核验` which is maybe future. But maybe to be safe, use regex:
```
(?:仍|尚|还|有待)?未(?:做完|完成)(?:的)?(?:事|事项|项|工作|部分|复核|检查|验证|测试|处理|修复|收口|过一遍)?
```
But if text is `仍未完成` alone, should RED. If `未完成：过一次代码级复核` should RED. Simpler: add compounds `未做完`, `未完成` but explicitly not single `未`; exclude past boundary words by blacklist? If text has `未完成核验`, it matches `未完成` and RED. Is that desired? Probably yes, because "未完成核验" points future. If text has `未完成性说明`? unlikely. Boundary can be "只匹配 `未完成/未做完` 这个双字以上词；不匹配 `未核/未复跑/未查/未验证/未测` 这类过去证据边界；不匹配裸 `未/待/尚未`." That's enough.

But note `尚未完成` is in target词表. If we add `未完成`, then `尚未完成` redundant. But maybe keep both for readability. Also `待办` includes `待` but not single. `待做` etc. `下一步` future.

Potential issue: `未完成` contains `未` but not single. Good.

Q1: "扫描面用「剥引号」够不够？还是必须按「首标记之后 / 当前断言段」做分句切分？若分句，切点用哪个（首个 。/ 首个 ；/ 首段）才能既不空满足、又能让 A~E 全对？" We can answer:
- 对 A~E：剥引号 + 新词表足够让五样本全对；不需要分句。C 不是靠扫描面切掉，而是靠词表不收 `未核`；B 不靠切分，而是靠扩充 `未做完`。
- 但“剥引号”只解决了引用区，不等于实现完整目标口径。若未来出现无引号的 `上一轮仍需...`，剥引号挡不住。因此若要做完整扫描面，必须识别历史/引用区标记，而不是按标点分句。
- 分句切点结论：
  - 首个 `；`：绝对不行，B 的 `未做完` 在分号后，会 GREEN。
  - 首个 `。`：对 B/C/D 样本可过，但通用不行，会漏 `✅ 已处置。仍需复核。` 这类后续真残余。
  - 首段：取决于“段”定义；若按分号，B 错；若按句号，会漏后续句。因此不能作为通用切点。
  - 从首个 `✅` 后截断：无 ✅ 空满足，恒绿；你已正确拒绝。
- 若必须分句，我会选“先剥引用，再按明确区段标记切，不按标点切”：扫描起点 = 首个状态标记之后，若找不到则从头；扫描终点 = 第一个明确非当前区标记（`上一轮|原文|历史|引用|此前|当时`，以及可能的 `⛔`/`⚠` 仅在它们引导过去边界时），而不是 `。`/`；`。证据边界主要靠词表排除 past predicates，不靠标点切。
But Q1 asks "若分句，切点用哪个 ... 才能既不空满足、又能让 A~E 全对？" We can say：如果只允许在 `首个 。` / `首个 ；` / `首段` 三者中选，没有一个可作一般解；对 A~E 唯一能过的是“首个 `。`”吗？ Let's verify 首段: If 首段 = 从开头到第一个标点？ If first segment by semicolon? A: `✅ 已处置（2026-10-06）。` no词; B: `✅ 已处置` if semicolon cut -> no `未做完` -> GREEN wrong. If首段 by period: B: entire until period -> RED; C: entire until period -> no未来词 -> GREEN; D: `✅ 已处置。` -> GREEN; E: `✅ 已处置（2026-10-06）。` -> GREEN. So "首个 。" passes samples. "首个 ；" fails B. "首段" if by period passes; if by semicolon fails. But user likely means 首段 (first segment until first delimiter) maybe first sentence? They ask "切点用哪个（首个 。/ 首个 ；/ 首段）". We can say 对 A~E，首个 `。` 能过，但它不是正确机制，因为会漏后续真残余。首个 `；` 直接让 B 假绿，不可。首段若定义为首个 `。` 前，则同样问题；若首个 `；` 前，则 B 假绿。 So not choose.

Actually need answer "既不空满足、又能让 A~E 全对" maybe they want choose切点. We can say：若只喂 A~E，首个 `。` 可以全对且不空满足（因为没有 ✅ 时从头扫）。但它与目标口径冲突? Let's examine target: 扫描面 = 首标记之后、当前收口断言那一段. If scan from首标记之后 to 首个 `。`, for B: `已处置；仍未做完的事：过一次代码级复核。` contains B. For C: `已处置；⛔ 未核：本条只量了账户空间的形状。` contains C but词表不收未核. For D: `已处置。` stops before历史引用. For E: `已处置（2026-10-06）。` stops before证据. So yes. But if current closure assertion extends beyond first period, issue. The target says "当前收口断言那一段" perhaps could be first sentence? Not necessarily. They explicitly say "历史区/引用区/证据边界区不参与". In E, after first period is `两轨账户集合交集 = ∅ ⇒ 结构性不可能；⚠ 单例不外推。` This is evidence/support, not current closure assertion? Maybe current closure assertion is `已处置` plus evidence? Actually E: `✅ 已处置（2026-10-06）。两轨账户集合交集 = ∅ ⇒ 结构性不可能；⚠ 单例不外推。` The first sentence is closure, second is evidence. So first period works for E. D: first sentence closure, then historical quote. C: `✅ 已处置；⛔ 未核：本条只量了账户空间的形状。` There is no period before `未核`, so first period includes evidence boundary. But词表 excludes. B: `✅ 已处置；仍未做完的事：过一次代码级复核。` first period includes residual. So first period as cut is plausible: it includes same sentence residuals, excludes later evidence/history. But if a real residual is in second sentence, e.g. `✅ 已处置。下一步复核。` Then first period cut would miss. Would that be a "current收口断言" or a separate sentence? It should be in same status cell; maybe should be RED. The user's B uses semicolon to keep residual in same sentence. But people could write period. So first period not robust.

Could we define "当前收口断言段" as until first "证据边界/历史/引用" marker, not period. For `✅ 已处置。下一步复核。` no boundary marker, scan all, RED. For E, boundary marker `⚠` maybe exclude after; but `两轨...` no future词 anyway. For D, `上一轮原文` marker excludes. For C, `⛔ 未核` marker excludes. For B, no boundary marker, includes. This is better. But what about `✅ 已处置。下一步复核。` no marker, RED. Good. So Q1 answer: 不做标点分句；用区段标记。 If forced to choose among标点, 首个 `。` is only one that passes samples but unsafe; I wouldn't use it.

Now Q2: Need be decisive. B expected RED correct; add `未做完/未完成`. Boundary:
- 只收“未来残余谓词”复合词：`未做完`、`未完成`，以及 `尚未完成`（已被 `未完成` 覆盖但保留）。
- 不收裸 `未`、`待`、`尚未`、`未核`、`未复跑`、`本笔未查`、`未验证`、`未测`、`未审`。
- 若担心 `未完成` 过宽，可进一步限定为 `(仍|尚|还|有待)?未(做完|完成)`，并排除紧跟 `核|复跑|查|验证|测|审` 的 `未核...`? Wait `未完成核验` starts with 未完成, then 核验. Our regex would match `未完成`. If we want exclude "未完成核验" as evidence boundary? Hmm target says不收 `未核` but `未完成核验` is not `未核`; it's "not completed verification" -> future residual. So okay.
- Maybe boundary画在“是否蕴含待办动作”：`未完成/未做完` 后若有事项/动作（`的事|项|工作|复核|检查|验证|测试|处理|修复|收口`）或单独出现于残余陈述，则 RED；`未核/未复跑/未查/未验证` 即便含 `未` 也不收。 但不要退回单字。
- We can propose regex:
```
FUTURE_RESIDUAL_RE = re.compile(
    r"仍需|还需要|待办|待做|下一步|下次|TODO|尚未完成|须再|还要|"
    r"(?:仍|尚|还|有待)?未(?:做完|完成)"
)
```
This will match `未做完`, `未完成`, `尚未完成`. It will not match `未核`. Good. It will match `未完成核验` as `未完成`, which maybe okay. To be narrower:
```
(?:仍|尚|还|有待)?未(?:做完|完成)(?:的)?(?:事|事项|项|工作|部分|复核|检查|验证|测试|处理|修复|收口)?
```
But if text `仍未完成` alone, with optional suffix, regex matches `未完成` because suffix optional. So same. If `未完成核验` matches `未完成` because suffix optional. If we want not match evidence boundary `未完成核验`? But that's future. Hmm.

Maybe include `没做完/没完成`? User didn't ask but future. Could mention optional, but keep minimal.

Q3: 剥引号误伤真实残余. Need docstring boundary. Example: `✅ 已处置。备注：「仍需复核」` will be missed. Also `✅ 已处置。下一步：「复核」`? The word `下一步` outside quote, so still RED. But if only residual predicate inside quote, missed. If someone writes `✅ 已处置。他说：“仍需复核”`—if historical, correct; if current, false negative. Docstring should say:
- 剥引号是引用区排除启发式，不是语义判定。
- 只保证：引号内文本不被当作当前收口断言；不保证：引号内一定不是残余。
- 因此当前残余必须写在引号外，或至少引号外出现未来残余谓词；若把唯一的残余谓词放进引号，A3 会 GREEN，这是已知假阴性边界。
- 若引号用于字段名/错误消息且其中含 `TODO` 等，也可能漏报；审阅者应把当前残余提升到引号外。
- 同时，剥引号不能处理无引号的历史引用；需要历史标记（`上一轮/原文/历史/引用`）或人工不要写无标记历史。
- Maybe include "A3 只读、fail-closed 在残余判定上不是绝对安全，是启发式；宁可漏报也不能用单字未导致恒红"? Wait fail-closed means should reject if uncertain? But user wants not too broad. We need note tradeoff.

Q4: choose mechanism. Need give exact selected.

Let's consider if there is a better mechanism than quote stripping. Maybe "只扫第一句" is worse; "扫首标记之后到第一个句号/分号" worse. What is more stable? A hybrid:
1. Normalize text.
2. 找到状态格首标记（`✅`/`☑`/`✔`/`DONE`/`已处置`?）之后。 If none, scan from start (avoid empty).
3. 剥离引用区：`「...」`、`“...”`、`‘...’`、`『...』`、`"..."`。 注意不要剥掉整段？ 
4. 可选：从明确历史/引用标记（`上一轮|原文|历史|引用|此前|当时|原话`）开始截断，但只截到该标记后的引用？ Actually if we strip quotes, D's quote gone. If unquoted history `上一轮仍需复核`, stripping doesn't help. So to handle target历史区, we need truncate at `上一轮` etc. But if truncate at `上一轮`, then `上一轮原文：「…」；本轮已复跑，exit 0。` becomes `✅ 已处置。` plus maybe `；本轮已复跑，exit 0。`? Wait if we truncate from `上一轮` to end, we lose `本轮已复跑` which has no residual anyway. Good. But if after history there is current residual: `上一轮...；本轮仍未做完复核` truncating from `上一轮` to end would miss current residual. But if current residual after history, it's in same status cell. Target says history区不参与, but current assertion after history should participate. Hard to parse. Better: remove only历史引用片段, not rest of text. For D, we can remove from `上一轮原文：` through end of quoted content, then continue scanning rest. Since quote stripped, `上一轮原文：` remains but no词. If unquoted history, need marker to end of sentence? Hmm.

Maybe use "区段" parser:
- Split by quotes: keep non-quoted segments, discard quoted segments.
- Additionally discard non-quoted segments that are explicitly marked as history/evidence boundary? e.g. after `⛔` or `⚠` to sentence end? But C's `⛔ 未核：...` discarded; E's `⚠ 单例不外推` discarded. B's `；仍未做完的事：...` not discarded.
- For history markers like `上一轮原文：` before quote, the quote is discarded; marker segment `上一轮原文：` has no词. If unquoted `上一轮仍需复核`, the segment contains `仍需`; to discard, detect `上一轮` and drop from there to next sentence delimiter? But if current residual follows same sentence after semicolon, maybe not. Could drop only until next `；`/`。`? Hmm.

Maybe simpler for implementation: We don't need perfect; user asks judge. We can recommend:
- Use `re.sub(QUOTE_PAT, "", close_txt)` to remove quotes.
- Use `FUTURE_RESIDUAL_RE` on the result.
- Do not split by first sentence or first semicolon.
- Additionally, to handle explicit history/evidence boundary markers, remove segments starting with `⛔`/`⚠`? But careful. Maybe not necessary because词表 already excludes `未核`. For D, quote removal handles. For history unquoted, docstring notes limitation.

But Q4 asks "有没有比剥引号更稳的等价机制". Maybe answer: If you want more stable than剥引号, don't just剥引号; use "剥引号 + 去除非当前区段标记段" not "只扫第一句". I'll choose that. But need specify how to implement while passing A-E. Let's propose exact algorithm:

```
def scan_span(close_txt):
    # 起点：首个状态标记之后；若没有，从头。避免空满足。
    m = STATUS_RE.search(close_txt)
    s = m.end() if m else 0

    txt = close_txt[s:]

    # 去掉引用区：中/英文引号配对内容
    txt = QUOTE_RE.sub("", txt)

    # 去掉明确证据边界/历史区段：从行内标记开始到下一个句号/分号/换行？
    # Not needed for C if词表 excludes 未核; but to implement target:
    # 删除 ⛔/⚠ 引导的边界小段（到下一个 ；或 。或换行）
    # 删除 上一轮/原文/历史/引用 引导的历史小段（到下一个 ；或 。）
```
But if we delete from `⛔` to next `；`/`。`, C's `⛔ 未核：...` deleted. E's `⚠ 单例不外推` deleted. B no marker. D `上一轮原文：` deleted to next `；` maybe deletes quote and `；`? Let's test D: `✅ 已处置。上一轮原文：「…仍需一次代码级复核」；本轮已复跑，exit 0。`
After start after ✅: ` 已处置。上一轮原文：「…」；本轮已复跑，exit 0。`
Quote removal: ` 已处置。上一轮原文：；本轮已复跑，exit 0。`
If delete from `上一轮` to next `；`, removes `上一轮原文：` leaving ` 已处置。；本轮已复跑...`; no词. Good.
If unquoted `上一轮仍需复核；本轮已复跑` delete from `上一轮` to next `；`, removes `上一轮仍需复核；`? If include delimiter, then current `本轮已复跑` kept. Good. If current residual after `本轮`? `本轮仍未做完` would be kept and RED. Good.
For C: ` 已处置；⛔ 未核：本条只量了账户空间的形状。` Delete from `⛔` to next `。`, removes `⛔ 未核...。` leaving ` 已处置；`. No词. Good.
For E: ` 已处置（2026-10-06）。两轨...；⚠ 单例不外推。` Delete from `⚠` to next `。`, removes `⚠ 单例不外推。`; no词.
For B: ` 已处置；仍未做完的事：过一次代码级复核。` No boundary marker, contains `未做完`, RED.
For no ✅ + future: start at 0, no quote, no boundary, RED.
This hybrid works for samples. But is deleting `⛔` to next delimiter safe? If `⛔ 下一步需复核` is a real residual, we'd delete and false negative. But maybe `⛔` is evidence boundary marker? The target says evidence边界区不参与; if it's under `⛔`, maybe considered boundary. But "下一步需复核" under ⛔ could be a residual. Hmm. We can define boundary markers only when immediately followed by past-boundary predicates (`未核|未复跑|本笔未查|未验证|证据边界|边界`) not all `⛔`. For C, `⛔ 未核` matches. E, `⚠ 单例不外推` no future词, so we don't need delete. But target says evidence边界区不参与, but if no future词, fine. If `⚠ 仍需复核`—is that evidence boundary? It's a warning about residual, should RED. So don't blanket delete `⚠`. Better not delete `⚠`. For C,词表 excludes `未核`, so no need delete. For D, quote removal enough. For unquoted history, maybe detect `上一轮|原文|历史|引用` and remove until delimiter, but that could also remove current residual if same substring? Example `本轮仍需复核` contains `仍需` but not history marker. Good. `上一轮仍需复核；本轮已复跑` removing history segment good. But `上一轮原文` marker. 
Maybe the selected mechanism: "剥引号 + 全段扫描 + 精确词表；额外只对明确历史标记做局部剔除，不按句号/分号切当前断言." But Q4 asks choose one. We can say I choose this over first sentence/after marker to period/semicolon. It is more stable because it only removes known non-current regions and doesn't discard the current assertion's later clauses.

But maybe we should not overcomplicate. The final answer should be clear and decisive.

Let's examine Q1 wording carefully: "扫描面用「剥引号」够不够？还是必须按「首标记之后 / 当前断言段」做分句切分？若分句，切点用哪个（首个 。 / 首个 ； / 首段）才能既不空满足、又能让 A~E 全对？"

They might expect: 剥引号不够，因为 C 的 `未核` 在扫描面内，如果词表不收未核则 C 绿；但 D 剥引号可以；B 需要词表。 如果词表更新，剥引号够让 A-E 全对。 但目标口径说扫描面 = 首标记之后、当前收口断言那一段。 剥引号只排除了引用区，没有排除证据边界区。 但证据边界区 C 的 `未核` 被词表排除。 So scan面不是必须分句。 分句切点：首个 `；` 会切掉 B，错；首个 `。` 对样本对，但会切掉 D 的历史引用（good）和 E 的证据（maybe good），也会切掉 B? B no period before end. C no. 但会切掉后续句的真残余。 首段也不。 所以结论：不要按标点分句；剥引号 + 新词表足够过靶；若要做完整口径，用“区段标记”而不是标点。

Q2: B expected RED? Yes. Add `未做完/未完成`. Boundary:
- 未来残余词必须是“谓词/待办短语”，不是裸否定词。
- 具体正则：
```
RESIDUAL_RE = re.compile(
 r"仍需|还需要|待办|待做|下一步|下次|TODO|尚未完成|须再|还要|"
 r"(?:仍|尚|还|有待)?未(?:做完|完成)"
)
```
This matches B `未做完`. It also matches `尚未完成` via `未完成`. It does not match `未核`/`未复跑`/`未查`/`未验证`/单字未/待.
- If want tighter: `未(?:做完|完成)(?:的)?(?:事|项|工作|复核|检查|验证|测试|处理|修复|收口)` plus standalone `未(?:做完|完成)`. But standalone still matches `未完成核验`. Hmm.
- Could include `没做完|没完成` optionally; but not necessary.
- Do not change B expectation. C is evidence boundary because `未核` is epistemic past, B is residual because `未做完的事：过一次代码级复核` explicitly states remaining action.

Q3: 剥引号误伤真实残余. Yes. If someone writes `✅ 已处置。唯一残余：「仍需复核」` then剥引号后没有 `仍需`，GREEN false negative. Or `✅ 已处置。下一步：「复核」` has `下一步` outside, still RED. But if only inside quote, miss. Docstring should state:
- `strip_quotes` 的目标是排除历史引用/转述，不是证明引号内无残余。
- 当前残余谓词必须出现在引号外；若必须引用当前残余，需在引号外加 `残余：` 或保留未来谓词在外，如 `残余：「复核」`? Wait `残余` not in词表. Better `仍未做完：「复核」` outside `未做完`. Or `下一步：「复核」`.
- 已知假阴性：引号内唯一未来残余、无引号历史引用、字段名/代码字面量含 TODO 等可能被漏/误? 字段名含 TODO inside quote removed; outside quote would RED maybe false positive. Hmm.
- 由于 A3 是 fail-closed? Actually if uncertain should reject, but this design might miss. Docstring should say "A3 对引号内残余不 fail-closed，是启发式；不得把唯一残余放进引号；否则人工审查需补。" But "fail-closed" means if hits then REJECT, but if no hits ADMIT. Missing is fail-open. So docstring should be honest: "剥引号引入假阴性，不是完全 fail-closed." But user says close_admit.py 只读、单调 fail-closed. A3 as implemented is a check; if it misses, admit. To preserve fail-closed, maybe should not strip quotes? But then D false positive. Tradeoff. Need mention: 若严格要求 fail-closed，剥引号本身是 fail-open 的；应只对“明确历史引用区”剥，而不是所有引号。 E.g. 只在 `上一轮原文：` 后剥引号，或只在引号前有 `原文/引用/历史/他说` 等标记时剥。 That would reduce误伤. This is important. Q3 asks will it误伤? Yes. Docstring boundary. We can recommend not blanket strip all quotes; only strip quotes in explicitly historical/引用 segments. But user's拟实现 says 剥掉引号内内容. We can judge: blanket stripping is too broad; better to strip only when quote is attached to history markers. But Q4 maybe choose this.

Let's think: D: `上一轮原文：「…仍需一次代码级复核」；本轮已复跑，exit 0。` If we only strip quotes after `原文` or after history markers, D green. If someone writes current residual in quotes without history marker, we don't strip, so RED. That is safer. For C: `⛔ 未核：...` no quote. 词表 handles. B: no quote. So better mechanism: "不在全段无条件剥引号；只在明确历史/引用标记后的引号区剥/排除." This addresses Q3/Q4. The user's拟实现 says 剥引号内内容 to落实引用区不参与. But we can say：⛔ 不要全段剥引号；应“按引用区标记剥”，否则误伤真实残余。 This is a key point.

Let's design exact:
- Define `HISTORY_QUOTE_MARKERS = ("上一轮原文", "原文", "历史", "引用", "他说", "原话", "此前", "当时")`? If quote immediately preceded by these, remove.
- Or generic: remove quoted spans only if the preceding non-space text before quote contains `原文|引用|历史|上一轮|此前|当时|他说|原话|记录` within same segment. D has `上一轮原文：` before quote. Then strip. If `✅ 已处置。唯一残余：「仍需复核」` no history marker -> do not strip -> `仍需` hit -> RED. Good. If `✅ 已处置。他说：“仍需复核”` with `他说` marker -> strip. If it's current residual reported by someone? Ambiguous. But `他说` usually引用.
- What about C evidence boundary? No quote;词表 excludes `未核`.
- E `⚠ 单例不外推` no future; no issue.
- So selected mechanism: 条件剥引号 + 精确未来残余词表 + 不按句号/分号截断当前断言. This is more stable than blanket stripping. 
Need answer Q1: 扫描面用「剥引号」够不够？ If we change to conditional quote stripping, for A-E yes. But target口径 "历史区/引用区/证据边界区不参与" — evidence boundary via词表, not scanning. 
Q4: choose conditional stripping.

Let's formulate final answer structure:
- 先给结论摘要 maybe table.
- Q1 detailed.
- Q2 detailed.
- Q3 detailed.
- Q4 detailed.
Need be concise but thorough. Desired oververbosity 5. But user asks逐条答，不泛泛. We can include code snippets.

Let's plan final.

Start:
"先裁冲突：B 的期望不该改。B 是「已收口 + 当前仍未做完的待办」，不是证据边界；C 是「未核」过去证据边界。二者区别在谓词类型，不在扫描面。A3 应实现为：定位当前断言区（默认整格，避开明确历史/引用标记），条件剥离引用，套未来残余正则。不要按句号/分号硬切。"

Then Q1:
- 仅“剥引号”对 A-E 在词表修好后可全对：A/E 无词；B 靠 `未做完`；C 靠不收 `未核`；D 靠引号剥离。
- 但它不是完整扫描面实现：不能处理无引号历史；全段无条件剥引号会误伤。若目标是“当前断言段”，必须用区段标记而非标点分句。
- 分句切点评估：
  - 首个 `；`：错。B 的 `未做完` 在 `；` 后，会 GREEN。
  - 首个 `。`：喂 A-E 可过，但只是样本巧合；`✅ 已处置。下一步复核。` 会被切掉成 GREEN。不能作为通用切点。
  - 首段（若按 `；`）同错；若按 `。` 同上不安全。
  - 从首个 `✅` 起截断：无 ✅ 空满足，拒绝（对）。
- 若必须切，切点应是明确非当前区起点：`上一轮|原文|历史|引用|此前|当时` 等；证据边界不靠切分，靠词表排除 `未核/未复跑/本笔未查/未验证`。找不到状态标记时从 0 开始，不空满足。
Maybe mention "⛔/⚠ 不建议一律截断，因为 `⚠ 下一步需复核` 可能是真残余；只在它们后接过去边界谓词时排除."

Q2:
- B 必须 RED，不改期望。
- 加 `未做完 / 未完成`，最小且正确。
- 边界画在“复合未来谓词/待办谓词”，不画在“未”字上。给出正例词表/正则:
```
FUTURE_RESIDUAL_RE = re.compile(
    r"仍需|还需要|待办|待做|下一步|下次|TODO|尚未完成|须再|还要|"
    r"(?:仍|尚|还|有待)?未(?:做完|完成)"
)
```
This matches B, `尚未完成`; not `未核`, `未复跑`, `本笔未查`, `未验证`, single `未`, single `待`.
- If want tighter: `未(?:做完|完成)(?:的)?(?:事|项|工作|部分|复核|检查|验证|测试|处理|修复|收口)` but keep standalone `仍未完成`? Actually regex above enough. We can mention optional.
- 不收 `未完成`? Wait `未完成` is future; include. But if worried `未完成核验`? It is future. If worried `未完成性`? rare. Could use `(?:仍|尚|还|有待)?未(?:做完|完成)(?!性)`? Not necessary.
- 明确黑名单/不收: `未核`, `未复跑`, `本笔未查`, `未验证`, `未测`, `未审`, `未读`, `未看`; bare `未`, `待`, `尚未`. These are either past evidence boundary or too broad.

Q3:
- 会误伤。示例：`✅ 已处置。唯一残余：「仍需复核」` 全段剥引号后 `仍需` 消失 -> GREEN，假阴性。`✅ 已处置。下一步：「复核」` 仍有 `下一步` 在外，RED，所以不是所有引号都误伤，但只把残余谓词放引号内就误伤。
- 更糟：无引号历史 `上一轮仍需复核` 全段扫描会 RED 假阳性；这不是剥引号误伤，而是扫描面没实现。
- Docstring 写法建议：
  - “A3 的引号剥离只用于排除明确的历史/引用区，不证明引号内不是残余。”
  - “当前残余必须把未来残余谓词写在引号外；唯一残余谓词若只在引号内，A3 会漏报。”
  - “本判据不收集单字 `未`；`未核/未复跑/本笔未查/未验证` 视为过去证据边界，不触发 A3。”
  - “无标记的历史引用可能被误报；写账本时历史引用应加 `上一轮原文/引用` 等标记或放入引号。”
  - “剥引号是启发式，A3 对引号内残余不是 fail-closed；需要人工审查补洞。” 
- 建议改成条件剥引号：只剥“历史/引用标记后的引号”，避免全段误伤。

Q4:
- 比全段剥引号更稳的机制：条件引用剥离 + 全段当前断言扫描 + 未来残余正则，不按句号/分号硬切。
- 具体算法:
  1. `start = after first status mark if present else 0` (避免无✅空满足).
  2. 从 `start` 后，按“引用区/历史区”剔除：
     - 若引号前同一小段有 `原文|引用|历史|上一轮|此前|当时|原话|他说`，删除该引号内容；否则保留。
     - 或者仅删除从 `上一轮原文：` 到该引用结束。
  3. 不对 `。`/`；` 截断当前断言。
  4. 用 `FUTURE_RESIDUAL_RE` 扫结果。
- Why choose this over 只扫第一句/首标记到首句号/分号:
  - B 在 `；` 后，首分号会漏；`✅ 已处置。下一步复核。` 首句号会漏；无 ✅ 时首标记截断会空满足。
  - 条件剥引号能排除 D，但不排除未标记的当前残余；词表排除 C；全段扫描保留 B 和后续真残余。
- If forced among examples: I would not choose "只扫第一句" or "到首个 。/；"; if must choose a simple one, "首个 。" only for given samples but rejected for production. 
- Maybe mention E: `⚠ 单例不外推` no future词; no need cut. If you cut at `⚠`, you risk missing `⚠ 下一步需复核`. So don't cut at ⚠ by default.

Need also address "首标记之后" vs no ✅. We can say:
- 起点：若有状态标记（`✅`/`☑`/`✔`/`DONE`/`已处置`?）则从其之后开始；若没有，则从 0 开始。这样不会空满足。 
But if no ✅ and text has historical quote at start? Conditional stripping handles. If no ✅ and no residual, GREEN. Fine.
- "当前收口断言那一段" maybe not by sentence but by exclusion markers. We can define "当前断言区 = [start, first explicit history/reference marker) ∪ later parts not inside quotes". But if history marker occurs in middle, we should skip just that marker's quote, not rest. E.g. D: after history quote, there is `本轮已复跑`; skipping rest is okay (no future). But if `本轮仍需复核` after history, should RED. If we truncate at first history marker, we'd miss. So better skip only the history clause up to next delimiter. Hmm. Need be precise.

Let's design a robust scan algorithm for Q4:
- Tokenize into segments by delimiters `；` and `。` maybe. For each segment, determine if it's current assertion or non-current:
  - Non-current if inside quote, or starts with/contains history marker? Actually D segment after `✅ 已处置。` is `上一轮原文：「…仍需…」` then `；本轮已复跑，exit 0。` So segment `上一轮原文：「…仍需…」` non-current; segment `本轮已复跑` current but no residual.
  - C segment `⛔ 未核：...` evidence boundary;词表 excludes.
  - B segment `仍未做完的事：...` current;词表 hits.
- So we can scan segment by segment, but not cut whole text. For each segment:
  - If segment is inside quote, skip (or remove quotes).
  - If segment contains history marker (`上一轮|原文|历史|引用|此前|当时|原话|他说`) and no current residual? skip? But if segment says `上一轮仍需复核；本轮仍未做完` split by semicolon; first history skip, second current hit.
  - If segment is evidence boundary but contains future词? E.g. `未核：下一步需复核`—should this be skipped or RED? The target says证据边界区不参与; if it says下一步需复核, that's future residual in evidence boundary? Ambiguous. Could treat as RED because future词. But if it's just evidence boundary, no future词. So词表 enough.
- Thus no need complex.

Maybe answer Q1: "剥引号够不够？对 A-E，够；对目标口径，不够。必须做区段切分，但不是按 `。`/`；`，而是按引用/历史区标记切。若你只想最小落地，先做剥引号 + 新词表，并接受无标记历史误报；但 docstring 要写。"

Q4: "我会选：条件剥引号 + 全段扫描，不选只扫第一句/首个句号/首个分号。若一定要有切分，切点用明确历史/引用区起点，且只跳过该区到下一个分号/句号，之后继续扫描，不终止。"

Let's also mention code shape:
```
def _scan_text(close_txt):
    t = close_txt
    m = STATUS_RE.search(t)
    if m: t = t[m.end():]
    # remove quoted spans only when in history/reference context
    t = HIST_QUOTE_RE.sub(lambda m: "" if HIST_MARK.search(m.group('prefix')) else m.group(0), t)
    # optional: remove explicit history clauses
    t = re.sub(r'(上一轮|原文|历史|引用|此前|当时|原话|他说)[^；。]*[；。]?', '', t)
    return t
```
But careful: `上一轮原文：「…仍需…」；` removing via regex `[^；。]*[；。]?` would remove `上一轮原文：「…仍需…」；` and not `本轮...`. Good. But if `上一轮仍需复核；本轮仍未做完` removes first, keeps second. Good.
- For evidence boundary: maybe `re.sub(r'(⛔|⚠)\s*(未核|未复跑|本笔未查|未验证|证据边界)[^；。]*[；。]?', '', t)` to remove only known boundary clauses. But词表 already excludes. Could include for scan面 compliance.
- Then `FUTURE_RESIDUAL_RE.search(t)`.

Need be careful with quote regex including Chinese quotes. The user's拟实现 uses `「…」` / `“…”` / `'…'`. We can mention don't strip single quotes blindly because they may be apostrophes? In Chinese text, single quotes are paired. But code can use `「」『』“”‘’`. Also English `"..."`. But if we conditional strip, less issue.

Let's think about sample C under词表. C contains `未核`. If FUTURE_RESIDUAL_RE includes `未完成` but not `未核`, no match. Good.
Sample D: contains `仍需` inside quote. If blanket strip, no match. If conditional strip, history marker before quote, strip. Good.
Sample B: `仍未做完` matches `(?:仍|尚|还|有待)?未(?:做完|完成)`? Let's check regex `(?:仍|尚|还|有待)?未(?:做完|完成)`: B has `仍未做完`: `仍` + `未做完` -> match. Good. `未做完` alone matches. `尚未完成` matches `尚` + `未完成`. `未完成` matches. `未核` no because after 未 is 核 not 做完/完成. `未复跑` no. `未验证` no. Single `未` no. Good.
What about target词表 includes `尚未完成`; our regex covers. It also includes `待办` etc. Good.
Potential false positive: `未完成` in `未完成性`? Rare. If concerned, add negative lookahead `(?!性)`? Not needed.

Q3 docstring boundary: We can propose exact wording:
```
A3 只拒绝“指向未来的残余谓词”。`未核/未复跑/本笔未查/未验证` 是过去证据边界，不拒绝；裸 `未`、`待` 过宽，不拒绝。
引用区处理是启发式：只剥离明确历史/引用标记（上一轮/原文/历史/引用等）后的引号内容；不是所有引号。当前残余若被放进引号且引号外无残余谓词，A3 会漏报。因此写账本时，当前残余必须把 `仍需/下一步/未做完` 等谓词放在引号外。
无标记的历史引用可能被误报；历史引用应加标记或引号。A3 不是完全语义解析，不能替代人工复核。
```
But user拟实现是全段剥引号; we can say if你坚持全段剥引号，docstring须写“引号内唯一残余会漏报”。 

Need maybe mention "空满足" issue: From首个✅截断 if no ✅ empty. We agree reject. In our algorithm, if no status mark, start=0, so no空满足. If status mark present but text after empty, then scan empty; if close_txt is just `✅` no residual, GREEN. Is that空满足? It's empty but no assertion. Should A3 reject empty? Maybe close_txt should be non-empty. But not in scope. Could mention if `close_txt.strip()==""` should be REJECT/异常, not ADMIT, to avoid空满足. But Q1 specifically about no ✅. We can add: 若剥/截后扫描面为空，A3 不应自动 GREEN；应至少要求 `close_txt` 非空，或退化为扫原文。 This is important. User said they don't use首✅截断 because if no ✅, empty => 恒绿. Our answer: if no ✅, scan from 0; if after any stripping empty, do not ADMIT based on A3? Actually if close_txt empty, maybe overall close_admit should reject because no收口文本. A3 residual zero is vacuously true but other clauses? Not specified. We can note: A3 不应把空扫描面当作“残余为零”；空文本应由别处 REJECT 或显式 REJECT.

Let's include.

Now, we need ensure final answer addresses all Qs directly and not too verbose. But desired oververbosity 5. We can use bullet lists. Maybe final around 1500-2500 Chinese chars. Need be clear.

Let's draft final.

Potential final:

```
结论先说：B 必须 RED，不能改期望；加 `未做完/未完成` 是正确的。A3 应改成“条件引用剥离 + 未来残余正则 + 不按标点切当前断言”。全段无条件剥引号能过 A-E，但有假阴性，不建议作为最终实现。
```

Then Q1:
```
Q1 剥引号够不够？
- 对喂靶 A-E，在词表加 `未做完` 后，剥引号就够让五条全对：A/E 无词，B 命中未做完，C 因不收未核而绿，D 因引用被剥而绿。
- 但它不是完整扫描面。若文本无引号历史，如 `上一轮仍需复核`，剥引号无效，会误红。
- 分句切点：
  - 首个 `；`：不可，B 在分号后，会假绿。
  - 首个 `。`：A-E 可全对，但通用不可；`✅ 已处置。下一步复核。` 会漏报。 
  - 首段：同样取决于标点；按 `；` 错，按 `。` 仍然漏后续句。
  - 首个 ✅ 后截断：无 ✅ 空满足，拒绝正确。
- 所以要切也只按区段标记切：有状态标记则从其之后；没有则从 0。非当前区用 `上一轮|原文|历史|引用|此前|当时` 等标记跳过；`未核/未复跑/本笔未查/未验证` 由词表排除，不靠标点切。
```

Q2:
```
Q2 B 期望不改，B 是真残余。加 `未做完/未完成` 对。
边界：只收复合未来谓词/待办谓词，不收裸未/待。建议正则：
...
```
Include regex.

Q3:
```
Q3 会误伤。示例...
docstring 写...
```

Q4:
```
Q4 我选：条件剥引号 + 全段扫描 + 未来残余正则；不做首句/首分号/首标记到首句号截断。理由...
```
Maybe mention "若必须最简单，先落地全段剥引号 + 新词表，但 docstring 注明假阴性；下一步改条件剥引号." But Q4 asks choose. We choose conditional.

Need also answer "剥引号会不会误伤真实残余（例如有人把残余不加引号地写出来）？" Wait user's example: "有人把残余不加引号地写出来" Actually if residual not in quotes, 剥引号不会误伤; it will be caught. The risk is if residual is in quotes. The question says "例如有人把残余不加引号地写出来" Hmm they ask "会不会误伤真实残余（例如有人把残余不加引号地写出来）？" Let's parse: "剥引号" removes quoted content. If someone writes residual not in quotes, it remains, so not误伤. Maybe they mean "有人把残余不加引号地写出来" as a case where剥引号 doesn't help? Actually误伤 means remove true residual. If residual not in quotes, no removal, so no误伤; but if residual is in quotes, removal. The example "不加引号" would not be误伤 by剥引号, but could be missed by other切分? Let's re-read Q3: "「剥引号」会不会误伤真实残余（例如有人把残余不加引号地写出来）？这个残余风险该怎么在 docstring 里写明边界？" Maybe they ask: if someone writes residual without quotes, will it be missed? No, it will be scanned. The risk is if someone writes residual inside quotes. But they say "不加引号" maybe meaning historical reference not quoted? Then剥引号 doesn't remove it, so it will cause false positive, not误伤. Need clarify both:
- 加引号的真实残余会被剥掉 -> 假阴性（漏报）。
- 不加引号的历史引用会保留 -> 假阳性（误报）。
The docstring should distinguish. 
Let's answer: "剥引号不会误伤不加引号的残余；不加引号的残余反而一定会进入扫描面，可能被命中。真正漏报是‘当前残余被放进引号’。真正误报是‘历史引用没加引号’。两者都要在 docstring 写边界。"

Good catch. We'll include.

Q4 maybe mention "只扫第一句" would miss `✅ 已处置。下一步复核。`; "首标记之后到第一个句号/分号" same; "到首个分号"直接漏 B. So not choose.

Let's also mention code for conditional quote strip:
```
if re.search(r'(上一轮|原文|历史|引用|此前|当时|原话|他说)[^。；]*[：:]?\s*$', prefix):
    remove quote
```
Maybe not full code, just concept.

Need ensure final not too long but detailed. We'll write in Chinese.

Let's consider if there is any nuance about "当前收口断言那一段" and "首标记之后". Maybe the status cell begins with `✅ 已处置`. If there is no ✅, should we scan whole? Yes. 
"首标记" could be `✅` or other status glyph. If multiple ✅? First. 
Maybe "当前收口断言" is after `✅` and before first `。`? But we rejected. 
Maybe mention "A3 从首个状态标记之后开始，不是从首个 ✅ 之后直到文末；若没有状态标记，不截断。若截断后为空，应 REJECT 空文本，而不是 ADMIT." Good.

Let's also think about "单调 fail-closed". If we expand词表 to include `未完成`, is it monotonic? Adding词表 makes more rejects, monotonic. But conditional quote stripping makes some texts more green than blanket? Actually blanket strip removes more, so conditional strip keeps more residual words, so it is more fail-closed (more reject) than blanket. Good. So recommend conditional strip to preserve fail-closed. 
But if we add `未完成`, may match `未完成` in evidence boundary? If evidence boundary says `未完成核验` maybe reject. Could be over-reject. But user wants B red. 
Maybe `未完成` could appear in `尚未完成` target. Good.

Let's maybe include a table for Q1 cut points:
```
切点 | 结果
首个 ； | B 假绿
首个 。 | A-E 过，但漏后续真残余
首段 | 同上/依标点
首个 ✅ 后截断 | 无 ✅ 空满足
明确历史/引用区标记 | 对 A-E 正确且不空满足
```
This is punchy.

Let's draft final now.

Need be careful with terms: "假阳性" means RED when should GREEN; "假阴性" means GREEN when should RED. Use correctly.
- C 实为 RED = 假阳性 (old implementation).
- D 实为 RED = 假阳性.
- B if not expanded = GREEN = 假阴性.
Q3: 剥引号可能造成假阴性 (miss real residual in quotes). 无引号历史可能造成假阳性 (history residual not quoted).

Let's include sample C: `未核` is excluded by词表; no need scan面切掉. If we blanket exclude `⛔` segments, we might create false negatives for `⛔ 下一步需复核`. So don't blanket.

Let's write final with sections Q1-Q4. Ensure direct.

Potential final:

```
先裁冲突：B 不改。B 的 “未做完的事：过一次代码级复核” 是未来待办；C 的 “未核” 是过去证据边界。二者靠词表区分。
```

Then code:
```
FUTURE_RESIDUAL_RE = re.compile(
    r"仍需|还需要|待办|待做|下一步|下次|TODO|尚未完成|须再|还要|"
    r"(?:仍|尚|还|有待)?未(?:做完|完成)"
)
```
Note: This matches `尚未完成` via `未完成`; keep explicit for readability.
Maybe `TODO` case-sensitive? Use `re.I`? But `todo` maybe. Use `re.IGNORECASE`? But Chinese. Could mention `TODO` with `re.I` if desired. But target says `TODO`. 
`未完成` matches `尚未完成`; but if regex has both `尚未完成` before `未完成`, still matches. Fine.

Q1 answer maybe:
```
首个 `。` 对 A-E 全对，但不是正确切点。若你只是要过喂靶，可以；若作为机制，不要。
```
This directly answers "若分句，切点用哪个才能...？" We can say：这三个里，只有“首个 `。`”能让 A-E 全对，但我不推荐；正确做法不是这三个。

Let's ensure "首段" maybe ambiguous. Say "若首段指到首个 `；`，B 错；若指到首个 `。`，样本过但通用漏报." Good.

Q4 selected mechanism:
```
我选：从首状态标记后开始（无则从头）；对明确历史/引用标记后的引号做条件剥离；然后全段扫 FUTURE_RESIDUAL_RE；不因 `。`/`；`/`⚠`/`⛔` 一律截断。
```
Why: preserves B (semicolon), catches later real residuals, avoids D (history quote), avoids C via词表, avoids empty satisfy. 
Add: "若你坚持全段剥引号，也能过 A-E，但我不选，因为 Q3 的假阴性。"

Let's include docstring wording maybe in Q3:
```
Known boundary:
- 本 clause 拒绝未来残余谓词，不拒绝过去证据边界。
- 引号剥离只用于明确历史/引用区；当前残余谓词必须出现在引号外。
- 无标记历史引用可能被误报；引号内唯一当前残余可能漏报。
- 空文本/空扫描面不得 ADMIT。
```
This covers.

Let's now write final. Ensure no markdown overly complex but readable. Use Chinese.

Double-check if we need mention "单例不外推" E: `⚠ 单例不外推` doesn't contain future词, so no issue. If we cut at ⚠, could miss `⚠ 下一步需复核`. So our mechanism doesn't cut at ⚠. Good.

Let's final.
