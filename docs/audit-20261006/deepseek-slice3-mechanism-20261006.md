# DeepSeek 咨询（2026-10-06 夜 · 第二次）：片覆盖红的**真机制**（id 撞号 ⇒ 后写覆盖）—— 含对上一轮假前提的**订正**

> ⚠ 提问**不含**账本正文、⛔ 不含凭据、⛔ 不含用户数据；只含**机制形状 + 计数 + 符号名**。
> ⚠ 与上一份 `deepseek-a131-probe-and-slice3-20261006.md` 的关系：**本文 §0 订正了那一份的 B 部分前提**；A 面事实不变。

## 我的提问（全文）

> # 咨询（第二次）：片覆盖那条红的**真机制**不是上一轮我喂给你的那个 —— 先订正，再问
> 
> ## 0. 订正：上一轮 `事实 B` 里的**机制是错的**（我当场复算，不是转述）
> 
> 上一轮（落盘于 `docs/audit-20261006/deepseek-a131-probe-and-slice3-20261006.md`）我写：
> 
> > 账本里 id `3` 那一格首标记 `✅` …… 而状态机脚本对该格判 **open**，机制是它的一条**整格扫描**规则（格内任何位置出现 open 词表里的词 ⇒ 不作为「已收口」）。实测该格命中的词：`未接线`、`未接`、`⛔`、`未做`、`开`
> 
> ⛔ **这一句是假的。** 我今天用本仓权威量具（`scripts/backlog_open_composition.load()`，它自己借 `scripts/backlog_status.py` 的 `_state_of`）复算：
> 
> - 去装饰后 id 键 == `3` 的条目，**全账本有 9 条**，分属 **9 个不同小节**；
> - 这 9 条的 `_state_of` 依次 = `unknown, unknown, unknown, done, unknown, unknown, done, unknown, unknown` —— **没有一条是 `open`**；
> - 我上一轮说的那条首标记 `✅`、「接线已完成」的长格，它的 `_state_of` 实测 = **`done`**。
> 
> ⇒ 「状态机判 open」不成立 ⇒ 由它推出来的「两把尺子在同一对象上不一致」**也不成立**。
> ⛔ **请你无视上一轮的 B 部分全部结论**（包括你当时那句「先由权威脚本只读列清单再逐条动」的方向虽然不错，但落点是从错前提推出来的）。
> 
> ## 1. 真机制（今天实测；每一条都能复跑）
> 
> 对账的两边，都在 `scripts/check_pending.py` 的片覆盖块（约 985-1054 行）：
> 
> | 边 | 怎么来的 | 撞号时怎么处理 |
> |---|---|---|
> | `_want`（「等你」组） | `backlog_open_composition.labels()` 产出 | ✅ **加 `@节名` 限定** |
> | `_cov`（片表 ∪ 未分组） | 片表 ids、只去装饰 | ⛔ 不处理 |
> | `_st_any`（查状态用） | `{ 去装饰(id): st }`，**在【全账本 575 条】上建字典** | ⛔⛔ **后写覆盖前写** |
> 
> 实测：
> 
> - `_want` 59 条 · `_cov` 65 条 · **缺 = 0** · **多 = `['214','215','216','217','3','A117']`**。
> - 多的这 6 条里，5 条 + `A117` 的 `_st_any` = `done`（终态 ⇒ 只报告）；**只有 `3` 落进「非终态」⇒ 判红**。
> - `_st_any['3']` 实测 = `unknown`；它取到的是**另一个小节**的一行（小节名 `5 条裁决（team-lead）`，正文 `接受订正、不 amend（见上「#104 订正」）`）—— ⛔ 与「等你」、与片表那条 `3` **毫无关系**。
> - 撞号规模实测：去装饰后 key 数 **481**，而 `labels()` 标签数 **570** ⇒ **89 个 id 被合并**；其中 **44 个 key 撞号**、**28 个 key 的「首条状态」≠「末条状态」**。
> 
> ## 2. ⭐⭐ 我在同一处量到一个**假绿**（这才是我真正担心的）
> 
> 片表里还有 id `A3`。全账本里 key `A3` 撞 **2** 条：
> 
> - 🚧 活动挂起项节那条：`_state_of = open`（正文逐字「等用户明确点头再动」）；
> - 另一节那条：`_state_of = done`。
> 
> `_st_any['A3']` 取到的是**后写**那条 ⇒ = `done`。
> ⇒ ⚠ 若 `A3` 某天落进「多」那一堆，它会被判成**终态 ⇒ 只报告 ⇒ 不判红**，而它**实际上仍是「等你」**。
> ⇒ 同一个缺陷**两个方向都错**：对 `3` 造成**假红**，对 `A3` 会造成**假绿**。
> 
> ## 3. 数据面：片表那条 `3` 该不该留？
> 
> - 片名「批准把已存在但未接线或未启用的功能接入生产」，ids = `A3 A26 3 60`。
> - 片表建于 2026-09-29，人口是**当时的「等你」**。今天「等你」里**没有任何**条目 key 是 `3`。
> - 那条 `3` 的指涉对象（描述列 `问财 iwencai 未接线`）：2026-10-06 人类逐字答「开」，接线落地，首标记已翻 `✅`，`_state_of = done`。
> - 该闸**自己给的处方**逐字：「**多的-非终态** ⇒ 同上（它已不在「等你」，**去片上标它的去向**）」。
> 
> ⇒ 我的判断：`3` 是**陈旧片目**，应从片移出，并把去向记进片表已有的 `refreshed_*` 段（⛔ 不动账本正文）。
> 
> ## 4. 授权现状（⛔ 硬边界，请按它检查你的每条建议）
> 
> - 人类今天逐字：「**B（红 1 条） 片覆盖 —— 二选一取最优执行我授权**」；
>   而我在上一轮报告里**逐字列过**这两个选项：
>   - **B-min** = 「把 `3` 从片上移出（只治这一条）」；
>   - **B-caliber** = 「裁『终态优先』口径（治类，须先列清单）」。
> - 更早的授权台账 `docs/audit-20261005/authorization-ruling-20261005.md` §3 逐字把「动 `docs/anchor/slices.json`」放在**仍归人**那一栏；
>   `docs/anchor/MECH-FROZEN.md` 也把它列在**未授权**里。
> - 本项目自家判据逐字：「『用户说了』也不够 —— 还要【点名了那个动作】」。
> 
> ## 5. 我要你回答的（分节；⛔ 不要复述背景）
> 
> - **B-1** 第 1、2 节这个机制，你复核后同意吗？有没有**第三个**解释能同时解释「`3` 判红」与「`A3` 会假绿」？
> - **B-2** 在只被授权「二选一」的前提下选哪个：B-min / B-caliber / 两个都做 / 都不做只上报？请给**判据**（⛔ 不接受「稳妥起见」这类理由）。
> - **B-3** 若选 B-caliber，实现形状请给**到伪码粒度**的建议：`_st_any` 撞号时应 (a) 单独报一个「撞号⇒判不了」桶、(b) 取「任一条非终态就算非终态」的保守解、(c) 把解析域限定到某一节、还是 (d) 别的？并说明**它会被什么输入骗**（我要它在两个方向上都变红）。
> - **B-4** 若我在**同一次提交**里既做 B-min（数据面）又做 B-caliber（机制面），是否越权？请按第 4 节的边界判，并指出我**漏掉的那条边界**。
> - **B-5** ⚠ 反向问我：有没有可能**这条红本来就该红**，而 `3` **确实仍是「等你」**（= 片表是对的、是我读账本读错了）？若有，给出**检验它最省的一步**。
> 
> ## 6. A 面（三小问；事实见上一轮文件 §事实A，不变）
> 
> 我准备做两件事：① 给闸的 `ALLOW` 加一条 `scripts/probe_a117_wired_path.py::_FakeLLM.chat_structured`，归类 `exempt_offline` 并写明理由；② 在 docstring 里**追加后注**订正计数，**⛔ 不改原句**。
> 原句逐字=「把它加进 `CHAT_METHODS` 后重扫 ⇒ 得 **26 处（+1 = 迁移后的那一处）、0 条新增违规**（2026-10-06 实测）」；今天实测 = **29 处**（`chat` 24 · `chat_with_tools` 2 · `chat_structured` 3；按目录 `src` 23 · `scripts` 3 · `evals` 1 · 仓根 2）。
> 
> - **A-5** 后注该写什么才**不只是**「把 26 改成 29」？（我希望它同时记下**这句为什么会腐烂**：闸的计数器不会自己重跑。）
> - **A-6** 同一文件下方另有一处**同样的陈旧计数**注释（`MIN_SITES` 上方，也写 26）。只订正 docstring 那一处，是否恰好犯了「半个修复比没有修复更误导」？该不该同时订正？
> - **A-7** 该不该给「计数会腐烂」加一道**自动闸**（例如测试断言 docstring 里的数字 == 实测数字）？本仓有两条自家判据互相拉扯：「⛔ 不新增闸」vs「一条不在自动通路上的断言 = 不存在」。请裁。

### 结论（`content`）

## B-1

同意你第 1、2 节的机制复核。按你给的调用链，机制闭合：

- `_want` 用 `@节名` 限定，`_cov` 只用去装饰 id，二者键粒度不对称；撞号 id 会因此掉进「多」。
- `_st_any` 是全局去装饰 id 字典，后写覆盖前写；所以 `3` 可被无关小节的后写 `unknown` 冒充，`A3` 可被后写 `done` 冒充。
- 闸的终态过滤再把 `done` 放行、把 `unknown` 当非终态，于是同一缺陷一边假红、一边假绿。

没有独立「第三解释」。若硬拆，完整机制有三个必要组件：  
1. 撞号合并且比较键不承载节名/指涉；  
2. 状态解析不保留候选，后写覆盖；  
3. 终态判定只认 `done`，且 `unknown` 被算作非终态。  
但这不是替代解释，而是同一根因的必要组件。任何替代解释只要同时产生「3 判红」和「A3 假绿」，仍必须包含撞号合并、无消歧取状态、终态过滤这三件事。

---

## B-2

在「只被授权二选一」下，我的裁是：

**选 B-caliber，但只执行到「先列清单 + 给伪码/口径建议」，不直接落盘改机制。**  
如果你把 B-caliber 解释成「立即改 `_st_any`/`check_pending.py`」，则当前应选 **都不做只上报**，直到人类点名机制文件/动作。

判据：

- **不选 B-min**：B-min 要动 `docs/anchor/slices.json`。旧台账 §3 把它放「仍归人」，`MECH-FROZEN.md` 列未授权。今天的话是「二选一取最优执行我授权」，没有点名「动 `docs/anchor/slices.json`」或「把 `3` 从片上移出」。按本项目判据「用户说了也不够，还要点名动作」，B-min 不能执行。
- **B-caliber 可选在清单阶段**：它的定义自带「须先列清单」。列清单是分析/呈报，不是越过旧授权；且它治根因，能覆盖 `A3` 假绿。
- **两个都做不选**：违反「二选一」的排他性。
- **都不做只上报**：只有在「B-caliber 也必须立即落盘改机制」的解释下才是当前唯一不越权动作。

---

## B-3

若走 B-caliber，我建议选 **(d)：完整键 + 无节名多候选 ⇒ Ambiguous 红**，即把 (a) 和 (c) 合起来。不要选 (b) 的「任一条非终态就算非终态」，也不要「终态优先」。

伪码粒度：

```python
TERMINAL = {"done"}          # 按本仓 _state_of 定义
AMB = object()
MISS = object()

rows_by_full = defaultdict(list)
rows_by_did  = defaultdict(list)

for r in all_ledger_rows:    # 575 条，全账本，不预先覆盖
    did = undecorate(r.id)
    sec = normalize_section(r.section)
    st  = _state_of(r)
    rows_by_full[(sec, did)].append((sec, st, r))
    rows_by_did[did].append((sec, st, r))

def resolve(ref):
    did = undecorate(ref.id)
    if ref.section is not None:
        cand = rows_by_full.get((normalize_section(ref.section), did), [])
    else:
        cand = rows_by_did.get(did, [])

    if not cand:
        return MISS
    if len(cand) > 1:
        return (AMB, cand)     # 保留候选，不取后写
    return cand[0][1]          # 唯一状态

def gate(ref):
    st = resolve(ref)

    if st is MISS:
        return RED             # 缺引用也红/人工
    if isinstance(st, tuple) and st[0] is AMB:
        return RED             # 撞号本身红，列出候选节名/状态
    if st in TERMINAL:
        return REPORT_ONLY
    return RED
```

关键点：

- `_st_any` 不能只是 `{去装饰(id): st}`。必须保留 `(节名, 去装饰 id)`，或至少保留候选列表。
- `AMB` **不是状态**，不能进入终态过滤；必须在终态过滤前直接判红/人工。
- `_cov` 与 `_want` 的比较也不能继续一边 `@节名` 一边裸 id。片表 ref 若没有节名，应先 `resolve` 到唯一 `(sec,id)` 或 `AMB`；`AMB` 不能参与集合差。
- 对 `3` 来说，这会从「假红：取到无关 `unknown`」变成「诚实红：撞号无法消歧」。若要让 `3` 不红，必须补节名/锚点，或 B-min 移出。
- 对 `A3` 来说，`open` 候选不再被后写 `done` 吞掉；撞号即红，假绿消失。

会被什么输入骗：

- 若只改 `_st_any`，不改 `_cov - _want` 的比较键：仍可能因集合差把 `3/A3` 误加或漏加。
- 若 `AMB` 只报告不判红：`A3` 仍会假绿。
- 若取「终态优先」：同 id 有 `open` + `done` 时，`A3` 假绿。
- 若取「任一条非终态就算非终态」：同 id 有任意无关 `unknown/open` 时，目标 `done` 的 `3` 仍假红；它把无关条目当保守信号，不是消歧。
- 若片表 ref 无节名，而账本恰好只剩一个同 id 条目：会「唯一解析」到错误条目，仍可能假绿/假红。所以片表 ref 最好带节名/锚点。
- 若节名规范化不稳定，alias/空格/编号变化会导致 `MISS`；`MISS` 若被当终态会假绿，若当红会假红。必须明确 `MISS` 是红/人工。

---

## B-4

同一次提交既做 B-min 又做 B-caliber，**越权**。

判据：

- 授权是「二选一」，不是「二选一后取并集」。同提交两个都做，直接违反授权形式。
- B-min 要动 `docs/anchor/slices.json`，旧台账归人，`MECH-FROZEN` 未授权；今天的话未点名该文件/动作。
- B-caliber 选项内含「须先列清单」。同提交直接改机制，等于跳过这个前置条件。

你漏掉的边界是：**B-caliber 里的「须先列清单」不是建议步骤，而是授权前置。**  
它和「动 `slices.json` 仍归人」一样硬。你在第 4 节列了二选一，但没有把 B-caliber 的前置条件当成硬门槛。

---

## B-5

有这种可能。最可能漏掉的是：你说「今天『等你』里没有任何条目 key 是 `3`」，但 `_want` 侧已经对撞号 id 加 `@节名`，所以裸 key `3` 的检查会漏掉 `3@某节`。

最省一步：不要查裸 key，直接查 `_want` 原始 59 条里所有「去装饰后 id == 3」的标签。

```python
from scripts.backlog_open_composition import labels

for lab in labels():
    if undecorate(lab) == "3":
        print(lab)
```

如果输出里存在 `3@某节`，再看那个节名是否与片表里 `3` 的指涉对象/描述列/锚点匹配；若匹配且状态仍 `open`，那这条红本来就该红，片表是对的。  
如果无输出，则片表 `3` 确实不在今天的「等你」里，它是陈旧片目。

---

## A-5

后注不能只写「26 改成 29」。建议写这段：

```text
后注（YYYY-MM-DD 复扫）：
原句保留为 2026-10-06 的历史快照，不是当前稳定事实。
今日实测 = 29 处（chat 24 / chat_with_tools 2 / chat_structured 3；
按目录 src 23 / scripts 3 / evals 1 / 仓根 2）。
腐烂原因：该数字由人工在一次 CHAT_METHODS/白名单变更后重扫写入；
违规闸只检查违规，不会重算、也不会断言这个计数。
后续新增调用点或扫描目录变化不会自动更新它。
引用时以 scripts/... 最新输出为准；26 仅代表 2026-10-06 的快照。
```

重点是三件事：原句是快照；29 是复扫值；腐烂原因是它不在自动通路里，不会被闸重跑。

---

## A-6

该同时订正。  
同一文件里两处写 26，若是同源计数，只改 docstring 那处就是「半个修复比没有修复更误导」：

- 搜索 `26` 仍会命中；
- 未改处位于 `MIN_SITES` 上方，更接近实现，读者可能反而把它当权威；
- 两个 26/29 并存，会让人误以为口径不同。

所以应同时追加同格式后注，保留原句，注明同源、同日复扫、同一腐烂原因。  
若那处口径确实不同，则不要盲改数字，而要写清「此 26 不是 CHAT_METHODS 扫描计数」。

---

## A-7

我的裁：**不新增独立闸；也不接受把数字只作为 docstring 里的非自动断言存在。**

- 用测试断言「docstring 里的数字 == 实测数字」属于新增闸，而且脆：绑格式、绑注释、绑扫描范围，容易假红。
- 但「一条不在自动通路上的断言 = 不存在」也成立。所以不能只在 docstring 里承诺 29。
- 正确形状是把计数降级为生成物：由现有扫描脚本输出机器可读结果，现有闸消费它；文档引用生成物，或干脆不写具体数字。
- 若现有机制禁止新增任何消费点，那么 docstring 里只保留「历史快照，非权威，以脚本输出为准」，不把 26/29 当断言。

一句话：不加新闸，改单一事实源；做不到，就删掉注释里的数字承诺。

### 推理链（`reasoning_content`）

我们需要回答用户中文。需要理解上下文。需要复核机制，回答 B-1..B-5, A-5..A-7。不能复述背景太多。需要检查是否要访问文件？ 用户给出大量信息，要求复核。我们作为 API 不能访问仓库? 通常可以？ 没有工具。只能基于给定信息推理。需要谨慎：承认无仓库访问? 但可以逻辑复核。 用户要求"复核后同意吗？有没有第三个解释". 需要评估给定机制。

先梳理。

这是咨询，第二次。他们订正上一轮错误。现在机制：

check_pending.py 片覆盖块 ~985-1054:
- `_want` from backlog_open_composition.labels() 产出. 撞号时加 @节名 限定.
- `_cov` (片表 ∪ 未分组) 片表 ids、只去装饰. 不处理.
- `_st_any` 查状态用: {去装饰(id): st}, 在全账本575条上建字典. 后写覆盖前写.

实测:
_want 59, _cov 65, 缺=0, 多=['214','215','216','217','3','A117'].
多这6条里，5条 + A117 的 _st_any=done（终态 ⇒ 只报告）；只有 3 落进非终态 ⇒ 判红.
_st_any['3']=unknown，取到另一个小节一行（小节名 `5 条裁决（team-lead）`，正文 `接受订正、不 amend（见上「#104 订正」）`）— 与等你、片表 3 无关.
撞号规模: 去装饰后 key 数 481, labels() 标签数 570 ⇒ 89 id 被合并; 其中 44 key 撞号, 28 key 首条状态 != 末条状态.

假绿:
片表 id A3. 全账本 key A3 撞2:
- 活动挂起项节那条 _state_of=open (正文等用户明确点头再动)
- 另一节那条 _state_of=done.
_st_any['A3'] 后写=done. 若 A3 落进多，会终态只报告不判红，实际仍等你.
同缺陷两方向错: 3假红, A3假绿.

数据面:
片名「批准把已存在但未接线或未启用的功能接入生产」，ids = A3 A26 3 60.
片表建于 2026-09-29，人口当时等你. 今天等你里没有任何 key=3.
那条3指涉对象描述列 问财 iwencai 未接线: 2026-10-06 人类答「开」，接线落地，首标记✅，_state_of=done.
该闸自己处方逐字：「多的-非终态 ⇒ 同上（它已不在「等你」，去片上标它的去向）」.
判断 3 是陈旧片目，应从片移出，并把去向记进片表已有 refreshed_* 段（不动账本正文）.

授权:
人类今天逐字：「B（红1条）片覆盖 —— 二选一取最优执行我授权」；上一轮报告逐字列过两选项:
B-min=把3从片上移出（只治这一条）
B-caliber=裁『终态优先』口径（治类，须先列清单）
更早 authorization-ruling §3 逐字把「动 docs/anchor/slices.json」放在仍归人栏；MECH-FROZEN 也列未授权.
本项目判据：「用户说了也不够——还要点名了那个动作」.

问题:
B-1 第1,2节机制，复核后同意吗？有没有第三个解释能同时解释 3判红 与 A3假绿?
B-2 只被授权二选一，选哪个：B-min / B-caliber / 两个都做 / 都不做只上报？判据，不接受稳妥.
B-3 若选B-caliber，实现形状伪码粒度：_st_any撞号时应 (a)单独报「撞号⇒判不了」桶、(b)取任一条非终态就算非终态保守解、(c)解析域限定到某一节、还是(d)别的？说明会被什么输入骗（要两个方向都变红）.
B-4 若同一次提交既做B-min数据面又做B-caliber机制面，是否越权？按第4节边界判，并指出漏掉的那条边界.
B-5 反向问：有没有可能这条红本来就该红，而3确实仍是「等你」（=片表对，我读账本错）？若有，给检验最省一步.
A面:
准备做两件事: ①给闸 ALLOW 加 scripts/probe_a117_wired_path.py::_FakeLLM.chat_structured，归类 exempt_offline 并理由；②在 docstring 里追加后注订正计数，不改原句.
原句=「把它加进 CHAT_METHODS 后重扫 ⇒ 得 26 处（+1 = 迁移后的那一处）、0 条新增违规（2026-10-06 实测）」; 今天实测=29处（chat 24 · chat_with_tools 2 · chat_structured 3；目录 src23 scripts3 evals1 仓根2）.
A-5 后注该写什么才不只是「把26改成29」？希望同时记下为什么腐烂：闸计数器不会自己重跑.
A-6 同一文件下方另有一处同样陈旧计数注释（MIN_SITES上方，也写26）。只订正docstring那处，是否恰好犯「半个修复比没有修复更误导」？该不该同时订正？
A-7 该不该给「计数会腐烂」加自动闸（例如测试断言docstring数字==实测数字）？本仓两条自家判据拉扯：「⛔不新增闸」vs「一条不在自动通路上的断言=不存在」。请裁。

需要给出建议。可能涉及授权边界。需要仔细判 B-2, B-4.

关键授权：人类说「B（红1条）片覆盖 —— 二选一取最优执行我授权」。而上一轮报告列了两个选项 B-min/B-caliber。所以授权是二选一。更早授权台账把动 slices.json 放在仍归人；MECH-FROZEN 未授权. 判据：用户说了也不够，还要点名动作. 今天授权是否点名了动作？ 他说 "二选一取最优执行我授权"，而选项逐字列过: B-min = 把3从片上移出（只治这一条）; B-caliber = 裁『终态优先』口径（治类，须先列清单）。这算点名了动作吗？ 可能是的，他引用了选项。但是更早台账把动 slices.json 归人。需要判断哪个优先？ 人类今天逐字授权二选一，且选项包含动 slices.json? B-min 是把3从片上移出，动作是动 docs/anchor/slices.json。MECH-FROZEN 未授权. 授权现状说更早台账把动 slices.json 放仍归人；MECH-FROZEN 列未授权。本项目判据「用户说了也不够——还要点名了那个动作」。今天他说二选一取最优执行我授权，且上一轮逐字列过选项。是否足够点名？ "二选一取最优执行我授权" 没有逐字说 "动 docs/anchor/slices.json" 吗？ 但选项 B-min 逐字是 "把3从片上移出" = 动 slices.json。可能算点名间接？ 用户特意问 B-4 指出漏掉边界。我们需要指出漏掉的边界可能是：B-min 与 B-caliber 不是同一权限域；今天授权只覆盖"片覆盖红1条"的二选一，不覆盖机制面改 check_pending.py 的 _st_any? 或者 "二选一" 不允许两个都做. 同一次提交既做 B-min 又 B-caliber 越权，因为二选一 = 排他，且 B-caliber 需先列清单，不是直接改机制. 另外漏掉的边界：B-min 动 docs/anchor/slices.json 仍归人/未授权，今天的二选一授权没有点名该文件，或者 MECH-FROZEN 优先。需要解析。

用户问 B-2 在只被授权「二选一」前提下选哪个。要判据。我们可以选择 B-min? 但 B-min 动 slices.json 与更早授权冲突。B-caliber 治类须先列清单，可能不直接改，先列清单上报? 选项定义 B-caliber = 裁『终态优先』口径（治类，须先列清单）。在只被授权二选一，如果选 B-caliber，动作是裁口径并须先列清单，可能先列清单，不动机制? 但实现形状 B-3 要求伪码，若选 B-caliber。 B-2 可能要选 B-caliber，因为红根因是机制撞号，而不是数据面陈旧片目? 但授权边界：动 slices.json 归人，B-min 可能越权；B-caliber 涉及 check_pending.py 机制，可能也未授权？ 人类授权的是"片覆盖红1条" 二选一，包括 B-caliber。但 MECH-FROZEN 未授权？ 授权台账把动 slices.json 未授权，MECH-FROZEN 也列未授权。需看 B-caliber 是否动 MECH-FROZEN? 裁口径可能改 check_pending.py，是机制面，可能未在 MECH-FROZEN? 用户说 MECH-FROZEN 把 docs/anchor/slices.json 列在未授权里。MECH-FROZEN 可能指机制冻结文件，不是 check_pending? 需从文本推断。

第4节:
- 人类今天逐字：「B（红 1 条） 片覆盖 —— 二选一取最优执行我授权」；
  而我在上一轮报告里逐字列过这两个选项：
  - B-min = 「把 `3` 从片上移出（只治这一条）」；
  - B-caliber = 「裁『终态优先』口径（治类，须先列清单）」。
- 更早的授权台账 `docs/audit-20261005/authorization-ruling-20261005.md` §3 逐字把「动 `docs/anchor/slices.json`」放在仍归人那一栏；
  `docs/anchor/MECH-FROZEN.md` 也把它列在未授权里。
- 本项目自家判据逐字：「『用户说了』也不够 —— 还要【点名了那个动作】」。

"它" in MECH-FROZEN 也把它列在未授权里：指动 slices.json? 是的。"片覆盖" 涉及 slices.json。今天授权 B-min 包括动 slices.json，但未点名动作? 他说二选一取最优执行我授权，且上一轮列过 B-min 逐字 "把3从片上移出"。这算点名动作了吗？ 点名了那个动作？ "把3从片上移出" 是动作，但未点名文件 docs/anchor/slices.json。项目判据要求点名动作，不是文件? 逐字 "点名了那个动作" 可能指具体动作。这里人类没有亲口说 "把3从片上移出"，只是说 "二选一取最优执行我授权"。引用上一轮选项，可能算授权选项。但更早台账将动 slices.json 归人。若严格，仍越权，因为未逐字说动 slices.json，且 MECH-FROZEN 未授权。所以 B-2 可能应选 "都不做只上报"？ 但问题说 "在只被授权二选一前提下选哪个：B-min/B-caliber/两个都做/都不做只上报？" 如果两个选项都涉及未授权动作，则选都不做只上报，直到人类点名具体动作/文件。判据是授权边界：用户说了不够，要点名动作；二选一授权不覆盖动 slices.json（仍归人）和机制面（未授权）。但 B-caliber 定义是 "裁口径（治类，须先列清单）"，可能第一步只是列清单，列清单是否已授权？ "二选一取最优执行我授权" 若选 B-caliber，动作是 "裁口径"，但须先列清单。列清单可能无需动文件，只是分析。但最终改动 check_pending.py 是否在授权范围？ 人类可能授权执行二选一，即可以改。但 MECH-FROZEN 未授权? 需要判断。

用户可能期待：B-min 是数据面动 slices.json，更早台账明确仍归人，所以即使今天说二选一，也不够，因为没点名 slices.json；B-caliber 是机制面，治类，须先列清单。在只被授权二选一前提下，选 B-caliber 的上游步骤「先列清单」？ 但 B-2 问选哪个，可能选 B-caliber，因为 B-min 越权。然后 B-3 给伪码，但 B-2 若选 B-caliber，实现形状建议，但执行需先列清单获授权。B-4 若同一次提交既做 B-min 又 B-caliber，越权因为违反二选一，且 B-min 动 slices.json 未点名。漏掉边界：授权是二选一，不是并集；且 B-caliber 须先列清单，不能在清单未呈报前直接改机制；还有 B-min 的数据面改动需要动 slices.json，属仍归人/未授权，今天授权未点名文件/动作。可能漏掉的边界是 "二选一" 的时间/阶段边界：B-caliber 的"先列清单"不是执行，而是呈报点；在列清单前不能改机制。同一次提交把两个都做，既破坏二选一，又跳过 B-caliber 的清单前置条件。还有 "不要动账本正文" 边界。B-min 动片表 refreshed_* 段可以，但动 slices.json 仍归人。

B-1 复核机制。我们需要同意吗？ 基于描述，机制是: _want 加 @节名 限定；_cov 只去装饰；_st_any 全局去装饰 id dict 后写覆盖。 这能解释 3 判红：`3` 在 _cov 多（因为片表有 3，而 _want 无 key 3? 实际上 _want 加 @节名，所以片表 ids 只去装饰，导致匹配不上? 对）。查状态 _st_any['3'] 取到另一个小节 unknown，非终态，判红。 A3 假绿：_cov 若多，_st_any['A3'] 取到后写 done，终态，只报告。 同意核心。 第三个解释？ 需要思考是否存在其他机制同时解释 3 判红 与 A3 假绿。 可能有：_want 和 _cov 比较时使用去装饰但不加节名，撞号导致集合差；状态字典后写覆盖；这已经是一个复合机制。 第三个解释：片表/账本 id 命名空间未区分，所有地方都只按去装饰 id 全局匹配，导致同一 key 的多条目合并；3 和 A3 是同一根因的不同表现。 这是同一机制，不是第三。 第三个独立解释：`_state_of` 对 `3` 那条解析到 unknown，而 unknown 被当作非终态；A3 后写 done。 可能还有：`_want` 加 @节名 后，片表 ids 未加，导致 `_want` 集合不含片表 3，故 `_cov` 多；多出的条目再用 `_st_any` 取状态。 这仍是机制。 如果要求 "第三个解释能同时解释"，可以说没有；只有两个必要组件：比较键不同粒度 + 状态字典后写覆盖。任何第三个解释若要同时产生假红和假绿，必须仍然包含 (i) 撞号合并，(ii) 状态解析取错/取末，(iii) 终态判定只报告。若没有撞号，3 不会落多；若没有后写覆盖，A3 不会假绿。 但可以指出一个边界：如果 `_want` 的 @节名 限定只用于比较，而 `_st_any` 用去装饰全局，这造成不对称。第三个解释可能是 `labels()` 的标签本身带 @节名，而 `_cov` 的片表 ids 不含，导致 3 被当作多；但 3 判红还需要 `_st_any` 取 unknown。 A3 假绿需要 A3 在多且取 done。 可称为同一缺陷的两个投影。 所以 B-1: 同意，除非实际代码与描述不符；无第三个独立解释。 但注意 `_st_any` 后写覆盖顺序可能依赖账本遍历顺序，不是语义选择。 需要说 "我无法在无仓访问下复跑，但就你给的调用链，机制闭合；唯一需要钉死的是字典构建顺序和终态定义，因为假绿/假红完全依赖它。" 但用户要求复核。我们可以说同意。

B-2 选择。需要判据。 让我们权衡。

授权：人类说二选一取最优执行我授权。 上一轮列过 B-min/B-caliber。 更早台账把动 slices.json 归人；MECH-FROZEN 列未授权。 项目判据：用户说了不够，还要点名动作。 今天人类是否点名？ "二选一取最优执行我授权" 如果结合上一轮选项，算授权了 "二选一" 但没点名具体哪一个。他要求我选最优执行。 但是 B-min 动作是动 slices.json。 授权台账说动 slices.json 仍归人。 人类今天的话是否覆盖旧台账？ 可能覆盖，但项目判据要求点名动作。 "二选一取最优执行我授权" 没有点名 "动 docs/anchor/slices.json" 或 "把3从片上移出"？ 他引用了上一轮报告，但这不是他亲口逐字？ 他说 "而我在上一轮报告里逐字列过这两个选项" 是用户说的。 他问 "在只被授权「二选一」的前提下选哪个" 可能意味着他认为授权仅限二选一，不包括两个都做。 他可能期望选 B-caliber，因为 B-min 动 slices.json 仍归人? 但 B-caliber 也是二选一之一，且人类授权了二选一。 如果选 B-caliber，行动是裁口径，可能改 check_pending.py。 这也在未授权? MECH-FROZEN 只列 slices.json 未授权，不是 check_pending.py? 但 "MECH-FROZEN" 可能列机制文件，包括 check_pending.py? 用户说 "docs/anchor/MECH-FROZEN.md 也把它列在未授权里" "它" 指动 slices.json。 所以机制面未必未授权。 但 B-caliber 须先列清单。 在只被授权二选一，选 B-caliber 后先列清单，不动手？ 问题 B-2 说选哪个：B-min/B-caliber/两个都做/都不做只上报。 如果选 B-caliber，但须先列清单，可能算执行的第一阶段。 但 B-3 问若选 B-caliber，实现形状伪码粒度建议。 所以可以选 B-caliber，但说明执行前先列清单，清单未获准前只上报。 判据：红是机制缺陷（撞号后写覆盖）而非数据面唯一；B-min 只治 3，A3 假绿仍在；B-caliber 治类。 而且 B-min 动 slices.json 属仍归人/未授权，今天的二选一授权未点名该文件，不能做。 B-caliber 的 "先列清单" 是授权内的分析/呈报，不越过文件改动。 但 B-caliber 最终改机制也需点名? 人类说二选一取最优执行我授权，可能授权了执行。 但 B-caliber 定义 "治类，须先列清单" 所以先列清单是前置，不是越权。 最终改 check_pending.py 呢？ 如果人类已经说二选一授权，且选 B-caliber，是否可以直接改？ 但 B-caliber 要求先列清单，清单可能呈报后人类批准。 所以 B-2 可以回答：选 B-caliber，但只走到「列清单+建议」这一步；不直接改 `_st_any`，因为清单前置且机制变更需要点名。若必须选一个可执行动作，则 "都不做只上报" 是当前唯一不越权的动作。 但问题要求选哪个，判据。 可以说：在“只被授权二选一”的前提下，不是 B-min；也不是两个都做；严格可执行的是 B-caliber 的清单阶段，而不是 B-caliber 的机制改动。若你要求落实为文件改动，则当前应选“都不做只上报”，直到人类点名。 但 B-2 选项没有 "B-caliber 清单阶段"。 我可以答：选 B-caliber（但执行上限=列清单与拟议伪码，不落盘改闸）；不选 B-min 因为动 slices.json 未点名；不选两个都做。 如果授权被视为二选一可执行，则 B-caliber 更优。 但 B-4 同一次提交既做 B-min 又 B-caliber 越权。 好的。

需要 B-3 伪码建议。 若选 B-caliber，实现形状。 选项 (a)(b)(c)(d). 需要选一个并说明被骗输入。

核心问题：`_st_any` 撞号时怎么办。 需要在两个方向都变红：假红（3）和假绿（A3）。 需要 "终态优先" 口径？ 用户提到 B-caliber = 裁『终态优先』口径。 但注意：如果取 "任一条非终态就算非终态" 保守解 (b)，则 A3 因有一条 open ⇒ 非终态 ⇒ 判红（好），但 3 呢？ 全账本 key 3 有 9 条，状态 unknown, unknown, unknown, done, unknown, unknown, done, unknown, unknown。 没有 open，但 unknown 是否非终态？ 若 unknown 算非终态，则 3 仍会判红（假红）。 但 `_st_any['3']` 取到另一个 unknown，不是片表那条 done。 实际上片表那条 3 是 done。 如果撞号时保守取任一条非终态，仍然会判红，因为很多 unknown。 所以 (b) 不能消除 3 假红，反而可能扩大。 除非 unknown 不算非终态？ 用户说 "只有3落进非终态 ⇒ 判红" `_st_any['3']=unknown`，所以 unknown 被当非终态。 因此 (b) 会让 3 继续假红。 所以 (b) 不好。

选项 (a) 单独报「撞号⇒判不了」桶。 这样 3 和 A3 撞号都会进入 "判不了" 桶。 但要求 "两个方向上都变红"：判不了应该算红/需人工，不能只报告？ 若桶本身红，则 3 和 A3 都变红（A3 从假绿变红/判不了）。 但 3 本来假红，如果判不了也红，仍红，不能区分假红。 但至少不会假绿。 用户可能希望 3 应该不是红，因为片表陈旧；但机制层不能知道哪个 id 指代哪一节。 撞号⇒判不了 会继续红 3，因为片表 3 撞号。 除非同时 B-min 移出 3。 如果只做 B-caliber，3 仍会红。 但 B-caliber 治类，要求先列清单，可能接受撞号红，人工核对。 选项 (c) 解析域限定到某一节：如果能把 `_cov` 片表 id 与 `_want` 的 @节名 对齐，或 `_st_any` 按节名解析，则可解决。 需要伪码。

关键：`_want` 产出带 @节名 限定，撞号加 @节名。 `_cov` 片表 ids 只去装饰。 `_st_any` 全局去装饰。 理想机制：所有比较和状态解析都使用同一个命名空间键：`(去装饰(id), 节名)` 或 `(id, section)`；片表 ids 若没有节名，需要绑定到片表节点的节名/上下文？ 片表条目可能有描述列，但没有节名。 片表建于当时「等你」，其 ids 应指向账本条目。 如果 id 撞号，必须用节名消歧。 片表 ids 可以去账本中匹配所有同 id 条目，若撞号则无法唯一。 这时应报撞号⇒判不了，而不是后写覆盖。 对于 B-caliber，可能是 "终态优先" 口径：撞号时，如果任一条是 open/非终态则非终态？ 但用户提到 B-caliber = 裁『终态优先』口径。 需要理解 "终态优先"：当同一去装饰 id 有多条，若其中一条终态一条非终态，取终态优先？ 这会导致 A3 假绿，正是他们担心的。 所以 "终态优先" 是错的？ 用户称 B-caliber = 「裁『终态优先』口径（治类，须先列清单）」 可能指裁决定：终态优先是否合理。 但根据 A3，终态优先会造成假绿。 所以不应选终态优先。 应该选 (a) 撞号⇒判不了，或 (c) 节名限定，或 (d) 更严格：键必须包含节名，片表 ids 不带节名时，先解析到唯一节；若撞号则红并列出候选，不取任何状态。 这对应 (a)+(c) 结合：先按去装饰 id 找所有条目；若唯一，解析；若撞号，进入 "ambiguous" 桶，判红/需人裁决，并打印候选节名+状态。 这不会假绿，也不会让 3 假红？ 3 会撞号⇒判不了红，仍红。 但至少是"判不了"而不是"unknown 非终态"。 如果同时 B-min 移出 3，则红消。 但 B-caliber 单独不能让 3 变绿。 用户要求 "它会被什么输入骗（我要它在两个方向上都变红）" 可能指防止假绿和假红? 两个方向都变红 = 如果实际 open 不要判 done（A3），如果实际 done 不要因撞号 unknown 判 open（3? 但 3 实际 done，应该不红）。 他们希望 "两个方向都变红" 意味着：任何可能被错误判终态或非终态的撞号，都应进入红/人工桶，而不是自动绿/自动红? 其实 "两个方向都变红" 可能是：既不能把 open 的 A3 判绿，也不能把 done 的 3 因撞号判红？ 不，假红也是红，但它是错误红。 他们想要机制在两个方向上都不被欺骗：如果撞号，无论后写是 done 还是 open，都不能自动得出终态/非终态。 应报 "撞号⇒判不了" 且该桶应进入需要人工的红/黄，而不是只报告。 这样 A3 变红（不再是假绿），3 也仍红但原因变为撞号。 这符合 "两个方向都变红"：取后写 done 会假绿；取后写 open 会假红；撞号时统一红/判不了。 对，用户 B-3 说 "并说明它会被什么输入骗（我要它在两个方向上都变红）" 可能指机制应设计成：任何撞号都不能自动信任状态；如果撞号，无论后写是 done 还是 open，都变红。 因此选 (a) 单独报「撞号⇒判不了」桶，并且这个桶算红（或至少阻断自动通过）。 但需要说明会被什么输入骗：如果只在 `_cov` 多时才查 `_st_any`，而不在 `_want` 也查，则 `_want` 中撞号可能漏；如果桶只报告不判红，则假绿；如果按节名限定但节名本身撞号或缺失，则漏；如果片表 ids 不含节名，无法唯一解析；如果同一节内同 id 多行，仍撞号。 需要设计：所有状态查询都通过 `resolve_id(id, section_hint)`；若多候选，返回 Ambiguous，不返回状态；Ambiguous 进入红色桶。 伪码粒度。

选项 (c) 解析域限定到某一节：对于 `_want` 已有 @节名，可精确。 对于 `_cov` 片表 ids 没有节名，需要从片表条目的上下文或描述/ref 中获取节名。 如果无法获取，则撞号⇒判不了。 因此 (d) 最合适：键 = `(去装饰(id), 节名)`；片表侧能带节名就带，不能则查全账本：0 候选=缺，1 候选=解析，>1 候选=ambiguous 红。 状态字典按完整键构建，不做后写覆盖。 如果必须对无节名的片表 id 做全账本查找，撞号时不取任何状态，报红列出候选。 这结合 (a) 和 (c)。 另外终态判定：只有唯一解析到的条目 state 为 done 才可能终态；ambiguous 永不被当终态。 这样 A3 撞号 ⇒ ambiguous ⇒ 红，不再假绿。 3 撞号 ⇒ ambiguous ⇒ 红，仍假红，但原因显式；若片表 3 应移出，B-min 解决。 如果片表能提供节名且匹配到 done 的 3，则 3 可正确 done 不红。 但片表 ids 只有 `3` 不带节名，所以无法唯一。 所以 B-caliber 单独不能让 3 绿。 但用户 B-3 要求 "若选 B-caliber，实现形状"。 我们可以建议：`_st_any` 改为 `_st_by_key`，键为 `(section, dedorated_id)`，绝不以去装饰 id 全局建字典。 片表 ids 解析时，如果表项没有节名，必须显式标 `section=None`，然后走全账本 lookup；多候选 => `AMBIGUOUS`，进入 `红/人工` 桶，不参与终态过滤。 伪码：

```
def key_of(row):
    return (canon_section(row.section), undecorate(row.id))

state_by_key = {}
for row in ledger_rows:
    k = key_of(row)
    if k in state_by_key and state_by_key[k] != row.state:
        state_by_key[k] = AMBIGUOUS  # same section same id conflict
    else:
        state_by_key[k] = row.state

def resolve(ref, want_scope):
    # ref: from _want (has section) or _cov (maybe no section)
    id_ = undecorate(ref.id)
    if ref.section is not None:
        st = state_by_key.get((ref.section, id_))
        return st if st is not None else MISSING
    cand = [r for r in ledger_rows if undecorate(r.id) == id_]
    if len(cand) == 0: return MISSING
    if len(cand) > 1: return Ambiguous(cand)  # candidate sections/states
    return cand[0].state
```

然后片覆盖：
```
missing = [x for x in _want if resolve(x) is MISSING]
extra = [x for x in _cov if resolve(x) is MISSING? or not in want?]
```
Actually current `_cov` comparison. Need pseudocode for `_st_any` specifically. For each extra id, resolve. If Ambiguous => red bucket `ambiguous_extra`. If state terminal (done) => report only. If nonterminal => red. But ambiguous should be red regardless. For `_want` also if ambiguous and nonterminal? Should red. Need ensure not假绿: Ambiguous not terminal. Not假红? It will red for 3 too. But that's honest because片表无节名无法消歧. If we want 3 not red, need B-min remove or add节名 to片表. But B-caliber can make red actionable: "ambiguous 3, candidates ...; 片表条目需补节名或移出". This is not false red; it's true ambiguity. The original red "unknown nonterminal" is false attribution. Good.

Could also propose "任一条非终态就算非终态" (b) combined? But as noted, it doesn't solve 3 and can still假绿? Let's analyze (b): If multiple candidates, state = open if any candidate nonterminal else done. For A3: candidates open and done => nonterminal => red. Good. For 3: candidates include unknown (treated nonterminal) => red. If unknown treated terminal? Then if any done? There are unknown. If unknown not terminal, red. So 3 still red. Also if actual target done but another unrelated unknown exists, false red. So (b) is conservative but noisy; it avoids假绿 but not假红. It can be fooled by any unrelated nonterminal same id. So not good. (a) is better: ambiguous red, no automatic state. But still red for 3. If they require 3 not red, need节名 or B-min.

可选 (c) 解析域限定到某一节: If `_want` has @section, but `_cov` doesn't. For 片表, maybe slice definition can include section? If yes, best. Then no ambiguity. For A3, if片表 A3 can be scoped to "活动挂起项节", then state open => red. For 3, if片表 3 scoped to its actual section, state done => not red. This is ideal. So implementation: require every slice id reference carry `@section`; migrate片表 to add节名 or resolve once. But that's data+mechanism. B-caliber alone could enforce `@节名` for all. If片表 missing节名, fail red. Then B-min would add节名 or remove 3. Hmm.

B-4 同一次提交既做 B-min 又 B-caliber 是否越权？ 根据二选一授权，是越权。因为授权是二选一，不是两个都做。 另外 B-min 动 slices.json 在旧台账仍归人，今天的话未点名该文件/动作。 漏掉的边界：B-caliber 的 "须先列清单" 是前置条件，不能在清单未出前直接改机制；如果你在同一提交中做，等于跳过清单。 还有 "不要动账本正文" 边界：B-min 的去向记入 refreshed_* 段，可能可以，但动 slices.json 仍归人。 漏掉的那条边界可能是 "B-caliber 须先列清单" 或 "二选一是排他授权，不是并集授权"。 用户问 "并指出我漏掉的那条边界" 可能特指第4节边界里漏掉的一条。 第4节列了：人类授权二选一；上一轮选项；旧台账动 slices.json 归人；MECH-FROZEN 未授权；判据用户说了不够要点名动作。 漏掉的边界可能是：B-caliber 的 "须先列清单" 本身就是授权边界的一部分，你列了选项但没把它当硬门槛。 或者 "B-min 和 B-caliber 是互斥选项，不是两个可叠加的修复面" 是二选一的直接含义。 同一次提交两个都做，首先违反“二选一”；其次 B-min 动 slices.json 未点名；再次 B-caliber 未先列清单。 漏掉的可能是 "B-caliber 须先列清单" 这一句。 我会这样答。

B-5 反向：有没有可能这条红本来就该红，而 3 确实仍是「等你」？ 需要检验最省一步。 需要思考：用户说今天「等你」里没有任何条目 key 是 3。 但可能因为 `labels()` 的 key 加了 @节名？ 他们查 "没有任何条目 key 是 3" 可能是在 labels() 输出中？ 如果 `labels()` 加 @节名，可能 key 形如 `3@节名`？ 用户说 "今天「等你」里没有任何条目 key 是 `3`" 可能指去装饰后 key？ 需要检查。 若片表那条 3 指涉对象问财 iwencai 未接线，2026-10-06 人类答「开」，接线落地，首标记 ✅，_state_of=done。 这看起来确实 done。 但反向可能性：可能存在另一条 key=3 在「等你」但 `labels()` 因为撞号加了 @节名，所以 key 不是裸 `3`。 用户说没有任何条目 key 是 3 可能只查裸 key，忽略了带 @节名。 这是关键！ B-5 问 "有没有可能这条红本来就该红，而 3 确实仍是「等你」=片表对的，是我读账本读错了"。 若有，检验最省一步。 最省一步：直接查 `backlog_open_composition.labels()` 的原始输出中所有去装饰后 id == 3 的标签，看是否有 `3@某节` 且该节在活动挂起/等你；或者直接查账本中所有去装饰 id=3 的条目，逐条打印节名、首标记、正文、`_state_of`，确认片表指涉的那条（问财 iwencai 未接线）是否真的是 done；同时确认是否存在另一条 `3@节名` 仍在 `_want`。 因为 `_want` 加 @节名 限定，裸 `3` 可能不在，但 `3@某节` 可能在。 所以 "今天等你里没有任何条目 key 是 3" 这个检查可能因加了 @节名 而漏掉。 最省一步：运行 `python - <<` 调 `labels()`，打印所有 `label` 中包含去装饰 id=3 的原始标签及状态；或直接 `grep` 账本 `id 3` 全条目。 若发现 `3@活动挂起项节` 或类似，则红该红。 另外片表指涉对象可能不是问财那条，而是另一条同 id=3 的等你条目。 片表描述列写“问财 iwencai 未接线”，所以指涉明确，但若 id 撞号，描述可能对，id 错？ 需要检验：查片表条目 3 的完整字段，包括描述、来源链接/节名锚点，确认它指向哪一节。 最省一步：`backlog_open_composition.labels()` 原始输出过滤 `undecorate(label).startswith('3')` 或 `id == '3'`，并列出节名/状态；同时查 slices.json 中 id=3 的 ref 字段是否有节名。 可能一步命令。 我们可建议：不要只查裸 key，查带 `@节名` 的 `_want` 原始集合中是否有任何条目其去装饰 id 为 `3`；并单独拉出片表 3 的锚点（描述/节名/链接）与账本中所有 id=3 条目的节名做交集。 若交集为空，则片表 3 是陈旧；若交集命中且状态 open，则红本来该红。 最省一步是：在构建 `_want` 后，打印 `[(l, state, undecorate_id(l)) for l in labels if undecorate_id(l)=='3']`。 这比全账本简单。 还要注意 `labels()` 标签可能已经是 `3@节名`。 所以检查 `undecorate_id` 而不是裸 key。 对，用户说 "今天「等你」里没有任何条目 key 是 3" 可能正是漏掉 @节名。 所以 B-5 回答：有，且概率不低；你的检查口径可能被 `labels()` 的 @节名 改了。 最省一步：直接看 `_want` 原始 59 条里有没有去装饰 id=3 的标签（`3@...`），而不是看裸 key。 如果有，再看它的节名是否匹配片表 3 的指涉。 若匹配且 open，则片表对。 如果 `_want` 原始 59 条没有去装饰 id=3，则片表 3 确实不在等你。 这一步最省。

A 面回答。

A-5 后注该写什么才不只是把26改成29？ 希望记下为什么腐烂：闸计数器不会自己重跑。 原句 = "把它加进 CHAT_METHODS 后重扫 ⇒ 得 26 处（+1 = 迁移后的那一处）、0 条新增违规（2026-10-06 实测）"; 今天实测=29处。 准备：docstring 追加后注订正计数，不改原句。 后注应写：
- 原句保留为 2026-10-06 当时实测快照，不是永久事实。
- 订正：2026-? 今天实测为 29 处，分布：chat 24, chat_with_tools 2, chat_structured 3；按目录 src 23, scripts 3, evals 1, 仓根 2。
- 腐烂原因：该计数是人工在加白名单/迁移后一次性重扫写入，闸的自动检查不重跑这个计数，也不把 docstring 数字与实测绑定；后续新增调用点或 CHAT_METHODS 目录变化不会触发更新，所以数字会随代码漂移。
- 操作含义：26 应只作历史证据；当下以实测为准；若要 CI 防漂移，需另设测试/生成；否则每次改 CHAT_METHODS 或扫描范围后必须手动重跑并追加日期快照。
- 不要写 "26 已过时" 但保留原句？ 后注格式：`2026-10-06 原句保留。2026-XX-XX 复扫订正：29 处（...）。腐烂原因：闸只扫违规，不自动重算/断言此计数；原计数是手工快照。结论：引用时以最新实测为准，若需稳定则需自动断言。` 这样不只是改数字。

A-6 同一文件下方另有一处同样陈旧计数注释（MIN_SITES 上方，也写26）。只订正 docstring 那一处，是否恰好犯「半个修复比没有修复更误导」？该不该同时订正？ 应该同时订正。 理由：同一文件内两个相同数字指向同一事实。只改一处会导致读者看到两个冲突的 26/29，且可能以为未改处是权威或范围不同。若范围确实不同，必须分别标注；若同源，应一起改并说明。 半个修复更误导，因为搜索 26 仍命中，且未改处继续传播旧值。 要同时订正，但不能合并？ 各自追加后注，保留原句，注明同源。 如果 MIN_SITES 上方那处是不同口径（例如最小站点数不是 CHAT_METHODS 扫描计数），则不应改数字，而应标注口径不同；但用户说同样陈旧计数注释也写26，似乎是同源。 所以该同时订正。 注意授权：用户准备做 docstring 追加后注，可能也允许同文件下方？ 这是文档注释，不改行为，应该可以。 但需遵守 "不改原句"。 同时订正可避免半个修复。

A-7 该不该给「计数会腐烂」加自动闸（例如测试断言 docstring 里的数字 == 实测数字）？ 本仓两条判据拉扯：「⛔ 不新增闸」vs「一条不在自动通路上的断言 = 不存在」。请裁。
需要裁决。 这涉及不新增闸。 需要权衡。 自动闸若只是测试断言 docstring 数字 == 实测数字，可能脆弱、耦合文档、扫描器需运行、CI 成本。 但判据说不在自动通路上的断言不存在。 裁：不该新增一个"断言 docstring 数字"的闸，而是把权威计数从 docstring 移出，改为生成物/单一来源，并由现有闸消费。 即不新增新闸，而是让已有自动通路引用实测结果。 如果必须二选一：不应加 docstring 数字断言；应加"生成/校验注释"？ 但 "不新增闸" 禁止新闸。 可以改为：在现有测试/脚本中，将计数作为机器可读数据（如 JSON/常量）由现有闸检查；文档引用时自动生成或由现有闸同步。 这样不新增独立闸，只把不在自动通路上的数字变成自动通路的一部分。 但如果本仓禁止新增闸，任何新测试也算新闸？ 那就把计数从文档中删除，不再承诺数字，改为命令 `python scripts/...` 输出，由现有闸的日志记录。 判据：数字要么是生成物，要么不存在；不要人工维护。 加 docstring 断言是治标，且会被扫描范围/白名单变动骗。 所以裁决：不加断言 docstring 数字的闸；同时不能只留一个不在自动通路上的断言。 做法：把 26/29 这类计数从 docstring 降级为“历史快照”，明确非权威；权威值由现有扫描脚本输出，若要在 CI 防漂移，用现有闸发布机器可读结果并让文档引用，不新增闸。 如果组织坚持“不在自动通路上的断言=不存在”，那就删掉数字，只留“以脚本输出为准”。 这样不违反不新增闸。 但用户问 "该不该给计数会腐烂加自动闸" 可能期待：该，但不要用测试断言 docstring 数字，而是把 docstring 数字变成生成物。 但本仓有 "⛔ 不新增闸" 硬边界。 所以裁：不加新闸；改机制为单一事实源。 若无法改机制，则不要写数字。

需要整体结构：分节 B-1..B-5, A-5..A-7。 不要复述背景。 要直接回答。 注意用中文。 可以适当表格。

需要确保 B-1 对机制复核同意，并说没有第三解释。 也许要指出一个细微点：用户说 `_want` 撞号加 @节名，`_cov` 不处理，`_st_any` 后写覆盖。 这能解释。 但 "第三个解释能同时解释 3 判红与 A3 假绿"：可以说没有独立第三，除非把 "终态判定把 unknown 当非终态" 单独列为第三。 实际上有第三个组件：unknown 被归入非终态。 如果 unknown 被排除在红之外，3 不会判红。 所以完整机制是三件事：1) 键粒度不对称导致 3 落多；2) `_st_any` 后写覆盖导致 3 取 unknown、A3 取 done；3) 终态过滤只看 done，unknown 算非终态。 用户列的两条机制中已隐含第3。 可以指出：若要找"第三个解释"，最可能是 `_state_of` 对未识别行返回 unknown，且闸把 unknown 当非终态；这不是替代解释，而是必要组件。 同意。

B-2 选择：我认为选 B-caliber 的清单阶段；如果 B-caliber 必须直接落盘改机制，则都不做只上报。 但问题要求选哪个，我应明确。 可以说：在“只被授权二选一”下，选 B-caliber，但执行上限到“列清单 + 伪码建议”，不落盘改机制。 判据：
- B-min 要动 `docs/anchor/slices.json`，旧台账将其归人，MECH-FROZEN 未授权；今天的话只说二选一，未点名该文件/动作。按“说了不够，要点名动作”，不能做。
- B-caliber 的定义自带“须先列清单”，所以选它不等于立即改机制；列清单是授权内可交付。它治根因，能同时覆盖 A3 假绿。
- 两个都做：违反二选一。
- 都不做只上报：如果要求立即落盘文件改动，这是唯一不越权；但若 B-caliber 只走到列清单，选它更优。
这个回答可能有点绕，但可接受。 可以写 "所以我的裁：B-caliber，清单阶段；机制改动待点名。若你把 B-caliber 解释为已授权直接改 check_pending.py，则改为都不做只上报。"

B-3 若选 B-caliber，伪码。 需要详细到伪码粒度。 建议 (d) 结合 a/c：完整键 + 无节名时多候选 Ambiguous 红。 要说明会被什么输入骗：
- 若只对 `_cov` 多出的 id 做消歧，`_want` 侧撞号不设红，可能漏。
- 若 Ambiguous 只报告不参与终态过滤，会假绿。
- 若按“任一条非终态”保守解，会被任意同 id 的陌生未收口条目骗成假红（3 正是）。
- 若按“终态优先”，会被 A3 骗成假绿。
- 若节名规范化不稳定（空格/编号/alias），精确键会 miss，导致假红/假绿。
- 若同节同 id 多行且状态不同，完整键仍撞，需要再报 Ambiguous。
- 若 `_st_any` 构建时静默覆盖，任何后续查询都无法知道撞号，所以必须在构建时保留候选列表或标记。
伪码：

```
TERMINAL = {"done"}  # 按本仓定义
AMB = object()
MISSING = object()

def did(row): return undecorate(row.id)
def sec(row): return normalize_section(row.section)

# 构建：不覆盖，存列表
rows_by_key = defaultdict(list)
rows_by_did = defaultdict(list)
for row in ledger_all:
    rows_by_key[(sec(row), did(row))].append(row)
    rows_by_did[did(row)].append(row)

def resolve(ref):
    # ref 来自 _want 时必带节名；来自片表时可能只有 id
    if ref.section is not None:
        cand = rows_by_key.get((normalize_section(ref.section), undecorate(ref.id)), [])
    else:
        cand = rows_by_did.get(undecorate(ref.id), [])
    if len(cand) == 0: return MISSING
    states = {row.state for row in cand}
    if len(cand) > 1:
        return Ambiguous(candidates=[(sec(r), did(r), r.state, r.first_mark, r.text_snip) for r in cand])
    return cand[0].state

def is_terminal(st):
    return st in TERMINAL  # Ambiguous/MISSING/unknown 均非 terminal
```

片覆盖：
```
extra = _cov - _want
red = []
report = []
for ref in extra:
    st = resolve(ref)
    if isinstance(st, Ambiguous):
        red.append(("ambiguous", ref, st.candidates))
    elif st is MISSING:
        red.append(("missing", ref))
    elif not is_terminal(st):
        red.append(("nonterminal", ref, st))
    else:
        report.append(("terminal", ref, st))
```

但注意 `_want` 比较也应使用相同的键。 `_want` 已有 `@节名`，`_cov` 若没节名，则 `_cov - _want` 会多出。 要在比较前把 `_cov` 也解析到 `(id, section)` 或至少把片表 id 绑定节名。 若片表条目无节名，不能直接与 `_want` 的 `(id, section)` 做集合差；应先 resolve 片表 ref。 所以伪码可以：
```
want_keys = {make_key(ref) for ref in _want}  # 带节名
for ref in _cov:
    resolved = resolve(ref)
    if resolved is AMBIGUOUS/MISSING:
        red...
        continue
    key = (resolved.section, resolved.id)
    if key in want_keys:
        continue
    # extra, then terminal filter
```
但这改变比较逻辑。 用户问 `_st_any` 撞号时应如何。 我们可以聚焦 `_st_any`。

"它会被什么输入骗" 要具体：
- 输入：同 id 一条 open 一条 done。终态优先 -> 假绿；任一条非终态 -> 红，但若 open 是无关条目，仍假红。
- 输入：同 id 多条 unknown + 目标 done。取后写 unknown -> 假红（3）。Ambiguous -> 红（仍不是绿，但标注撞号，人工可判）。
- 输入：片表 ref 无节名且账本 id 唯一，但片表实际想指另一节已不存在 -> 唯一匹配到错误条目，仍可能假绿/红。需要片表带节名或锚点。
- 输入：节名规范化错误，导致完整键 miss，误报 missing。

B-4 回答：越权。 判：
- 二选一是排他，不是同时。
- B-min 动 slices.json 仍归人/未授权；今天的话未点名文件/动作。
- B-caliber 有前置“先列清单”，同提交直接做跳过。
- 漏掉的边界：B-caliber 的清单阶段本身是硬门槛；或者授权只到“二选一取最优执行”，没有授权“把两个修复面合并提交”。 我会明确指出漏掉的是“B-caliber 须先列清单”不是装饰，而是授权门。 如果问 "漏掉的那条边界" 单数，我答：漏掉 `B-caliber` 选项里那句「须先列清单」——它不是建议步骤，是授权前置；同提交直接改机制等于跳过它。

B-5 最省一步：查 `_want` 原始标签中是否有去装饰 id=3 的条目（`3@节名`），而不是裸 key。 命令伪码：
```
python - <<'PY'
from scripts.backlog_open_composition import labels
for lab in labels():
    if undecorate(lab) == "3":  # 或 lab.split("@",1)[0] 去装饰
        print(lab)
PY
```
Then compare片表 3 的锚点/节名/描述。 若命中活动挂起项节且 open，则红该红。 另外查 slices.json 中 id 3 的条目是否带节名/ref。 最省一步：直接打印 `_want` 59 条中所有 `id==3` 的原始标签；因为 `_want` 已加 @节名，裸 key 检查会漏。 这很关键。

A-5 后注文本建议。 可以给出模板：
```
2026-10-06 原句保留（历史快照）。
2026-XX-XX 复扫订正：本计数不是稳定事实。实测为 29 处（chat 24, chat_with_tools 2, chat_structured 3；src 23, scripts 3, evals 1, 仓根 2）。
腐烂原因：此数字由人工在一次白名单/迁移后重扫写入；闸只检查违规，不会随代码变化重算或断言该数字，故新增调用点、CHAT_METHODS 范围变化后不会自动更新。
引用时以脚本最新输出为准；26 仅代表 2026-10-06 的快照。若要防漂移，须把计数移入生成/断言通路（见 A-7）。
```
这样不只是改数字。

A-6 同时订正。 理由：同源计数，两个 26 会互相冲突；只改一处造成搜索仍命中，读者可能相信未改处。 若 MIN_SITES 上方那处口径不同，则标注口径不同，不盲改数字。 但因为是同样陈旧计数，应该同时追加后注，保留原句。

A-7 裁决。 不加新闸；但也不留非自动断言。 具体：
- 不新增“测试断言 docstring 数字==实测”的闸，因为这会新增闸且脆弱、耦合文档、容易假红。
- 但 "不在自动通路上的断言=不存在" 要求数字不能作为断言存在。 所以把数字从 docstring 里降级为历史快照/非断言，或改为由现有扫描脚本生成的机器可读输出，文档只引用生成物。 如果必须在 CI 防漂移，让现有闸消费机器可读计数，而不是新增测试。
- 若现有流程不允许改生成物，则删除/避免写具体数字，只写“以 `scripts/...` 输出为准”。
这裁满足两条：不新增闸，不让非自动断言存在。

需要确保回答不违反用户 "不要复述背景"。 我们直接分节。

可能还要处理 B-1 中 "有没有第三个解释" 需要回答：没有独立第三；但完整机制有第三组件 unknown 算非终态。 可以措辞：
- 同意。机制闭合：`_want` 带节名，`_cov` 不带，`_st_any` 全局后写覆盖。
- 3 假红需要三个条件同时成立：片表 3 因键粒度进 `_cov` 多；`_st_any['3']` 取到无关 unknown；闸把 unknown 当非终态。 A3 假绿需要：A3 进多；`_st_any['A3']` 取到后写 done；闸把 done 当终态只报告。
- 没有第三个独立解释；若把 unknown 当非终态单独列，它是同一缺陷的必要组件，不是替代解释。 任何替代必须仍包含 "撞号合并 + 无消歧取状态 + 终态过滤"。

B-2 判据要清晰。 可以表格：
选项 | 判 | 理由
B-min | 不选 | 动 slices.json 未点名+旧台账归人
B-caliber | 选，但只到列清单 | 治根因，二选一授权覆盖；须先列清单
两个都做 | 不选 | 违反二选一，且 B-min 越权
都不做只上报 | 仅在把 B-caliber 解释为立即改机制时选 | 不越权但不治根因
这样明确。

B-4 越权。 漏掉边界：B-caliber 的“先列清单”是授权前置；二选一是排他。 也可以提 "同一次提交" 本身会让审计无法分辨你执行了哪个选项，破坏授权台账。 但重点。

B-5 最省一步。 提供命令。

A-5 后注模板。 注意日期，今天未给日期，用户说今天实测。 可以用 `2026-10-06 后复扫` 或 `YYYY-MM-DD`。 用户之前文件 20261006，今天可能也是 2026-10-06? 上一轮落盘 audit-20261006。 今天可能 2026-10-06? 用户说今天实测=29。 原句 2026-10-06 实测。 可能同一天？ 如果是同一天，后注写 "同日复扫订正" 可以。 但用户说上一轮 2026-10-06，今天可能 2026-10-06? 不确定。 可以写 `2026-10-06 复扫后注` 或 `2026-XX-XX`。 用户要求后注，我可给模板含占位。

A-6 同时订正。 注意 "半个修复比没有修复更误导" 这句话。 是的。 因为未改处仍写 26，搜索 26 仍命中；读者可能认为 docstring 是特例，MIN_SITES 是权威。 应同时改，或至少交叉引用。 如果范围不同，分别标注。

A-7 裁决。 需要明确。 可以写：
"裁：不新增独立闸。把计数从注释断言降级为生成物。若现有闸能消费生成物，则让现有闸消费；若不能，则注释不写具体数字。测试断言 docstring 数字 == 实测数字属于新增闸，且是脆的自动通路，不采纳。"
这样满足两条。

还需要注意用户要求 "⛔ 不要复述背景" 所以不要长篇背景。 直接回答。

需要潜在问题：B-2 选 B-caliber 但 B-3 实现形状，可能用户期望 B-caliber 是 "裁终态优先口径"。 我建议的伪码是 "撞号⇒判不了" 而不是 "终态优先"。 需要解释为何不采用终态优先：终态优先正是 A3 假绿来源。 如果 B-caliber 字面是裁 "终态优先" 口径，那么应该裁掉终态优先，改为 "撞号不可自动终态化；必须消歧，否则红/人工"。 对，这算 B-caliber 的裁决。

B-3 选项 (a) vs (d). 我建议 (d) 并结合 (a)/(c)。 要说 "不是 (b)，不是 (c) 单独，也不是 (a) 单独报告不红"。 关键：
- `_st_any` 不应用去装饰 id 全局字典。
- 键必须 `(规范化节名, 去装饰 id)`。
- 片表 ref 若无节名，先走候选集；多候选返回 `AMBIGUOUS`。
- `AMBIGUOUS` 不是状态，必须落入红桶，且不参与终态过滤。
- 这样两个方向：后写 done 不再能吞掉 open 候选；后写 unknown 不再能冒充目标 done 的状态。 撞号本质是信息不足，不能自动判绿/红? 但它会红。 用户要 "两个方向都变红"：如果撞号，无论后写是什么，都红。 对。

"它会被什么输入骗"：
- 若 `_want` 和 `_cov` 比较仍用裸 id，即使 `_st_any` 修好，3 仍会因集合差被当多；需要同步修比较键。
- 若 `AMBIGUOUS` 只报告不红，A3 假绿。
- 若只把解析域限定到片表描述的文本匹配节名，文本匹配会漏/错。
- 若节名规范化不稳定，同一节多个 alias，会 miss 成 MISSING；MISSING 若被当终态则假绿，若当红则假红。 需明确 MISSING 红/人工。
- 若同节同 id 多行且状态不同，完整键也撞，仍需 AMBIGUOUS。

B-1 第三个解释：没有。 但可提 "若 `_state_of` 对 `3` 的那条实际是 open，而非 done，那么片表对，B-5 检查。" 这连接 B-5。

需要确保不冒犯。 语气专业。

可能用户期望对 B-2 判 "B-min" 因为人类已授权二选一，而 B-min 是直接治红，B-caliber 须先列清单。 但授权边界说动 slices.json 仍归人。 今天人类说 "B（红1条）片覆盖 —— 二选一取最优执行我授权" 可能就是点名了二选一，包括 B-min。 若严格 "用户说了不够，要点名动作" 但人类没有逐字说 "动 slices.json"；他引用了选项。 项目判据可能要求人类明确说 "我授权你动 docs/anchor/slices.json" 才算。 所以 B-min 越权。 B-caliber 虽然机制面，但 "裁口径" 可能也需改机制，未授权？ 但选项 B-caliber 是二选一之一，人类授权了二选一，所以选 B-caliber 应该是授权的。 但 B-caliber 须先列清单，所以先列清单不越权。 之后改机制可能还需人类批准？ 人类说 "取最优执行我授权" 可能已经授权执行。 但 B-caliber 定义有 "须先列清单"，所以清单后可能还要批准。 可答：选 B-caliber，但落地动作只到列清单；若清单后不被点名，不改 `_st_any`。 这样安全。

B-4 同一次提交既做 B-min 又 B-caliber 越权。 漏掉边界：B-caliber 的 "先列清单" 前置；二选一是排他；B-min 动 slices.json 未点名。 可以指出 "你列了授权二选一，但漏了 B-caliber 选项内的前置条件也是授权边界"。 对。

B-5 最省一步命令。 需要知道函数名 `backlog_open_composition.labels()`。 去装饰函数可能 `undecorate`? 用户提到去装饰。 可以伪码。 也可直接 `grep -n '| 3 |' docs/...` 但账本路径未知。 最省一步用代码调 labels。

A-5 后注该写什么。 可以给文本模板。 需要包含 "闸计数器不会自己重跑" 但用户说希望记下为什么腐烂。 原句保留。 后注：
```
后注（2026-XX-XX）：原句是 2026-10-06 的快照，不是当前值。复扫得 29 处（chat 24 / chat_with_tools 2 / chat_structured 3；src 23 / scripts 3 / evals 1 / 仓根 2）。腐烂原因：该数字由人工在一次 CHAT_METHODS/白名单变更后重扫写入；违规闸不会重算或断言此计数，所以新增调用点、扫描目录变化不会触发更新。引用请以 scripts/... 最新输出为准。
```
这好。

A-6 同时订正。 可以写：
"该。只要两处是同一计数，只改一处就是半个修复。搜索 '26' 仍命中，读者会以为未改处是另一种口径/更权威。同时追加同格式后注；若口径确实不同，写清不同，不要只改数字。"

A-7 裁决：
"不新增闸。也不留非自动断言。把计数变成现有扫描脚本的机器可读输出，文档引用生成物；或删数字。用新测试断言 docstring 数字==实测，属于新闸且会绑文档格式，不裁。"
可以补充：如果非要防漂移，在现有闸的同一自动通路里加一个 `--check-counts` 已有脚本? 但 "不新增闸" 可能禁止。 所以建议用现有闸消费生成物。

需要最终回答格式：分节标题。 不要复述背景。 保持简洁但足够。

让我们再深入思考潜在陷阱。

B-1 "第三个解释能同时解释「3 判红」与「A3 会假绿」?" 我们的回答：没有第三独立解释。 但也许有：`_want` 的 `labels()` 产出 59 条，`_cov` 65，多 6。 多出的 6 条中 3 和 A117? A117 的 _st_any=done. 为什么 3 落多？ 因为片表 ids 有 3，而 `_want` 加 @节名 后集合不含裸 3。 但如果 `_want` 加 @节名，那么 `_cov` 其他片表 ids 也可能落多，如 A3? A3 在片表，但用户说片表 ids = A3 A26 3 60，A3 今天仍在等你。 为什么 A3 不在多列表？ 因为 `_cov` 65, `_want` 59, 多 = 6 不含 A3。 这意味着 `_want` 可能包含 A3 裸? 但 `_want` 加 @节名，怎么匹配？ 也许 `_want` 标签是 `A3@活动挂起项`，而 `_cov` 是 `A3`，应该不匹配，A3 也会多。 但多列表没有 A3。 为什么？ 可能 `_cov` 计算时片表 ∪ 未分组，片表 ids 去装饰，但 `_want` 加 @节名 只对撞号的 id？ 用户表格说 `_want` 撞号时加 @节名 限定。 可能只有撞号 id 加 @节名。 A3 撞号 2 条，所以 `_want` 中 A3 也加 @节名？ 那么 `_cov` 的 A3 裸 key 应该不匹配，会多。 但多列表没有 A3。 也许 A3 不在片表当前 ids？ 用户说片表里还有 id A3，但片名 ids = A3 A26 3 60。 那么多列表应包含 A3。 但没有。 为什么？ 可能 `_cov` 也使用某种节名限定？ 用户表格说 `_cov` 片表 ids、只去装饰，不处理。 矛盾？ 还是 `_want` 在撞号时加 @节名，但比较时可能去掉 @节名？ 用户说 `_want` 撞号时加 @节名 限定，所以 `_cov` 不处理导致多。 但 A3 不在多，可能因为 `_want` 中也有裸 A3？ 也许 `_want` 的 labels() 对 A3 没有加 @节名，因为撞号只对数字？ 不太对。

Let's re-read: "对账的两边，都在 scripts/check_pending.py 的片覆盖块（约 985-1054 行）： | 边 | 怎么来的 | 撞号时怎么处理 | | `_want`（「等你」组） | `backlog_open_composition.labels()` 产出 | ✅ 加 `@节名` 限定 | | `_cov`（片表 ∪ 未分组） | 片表 ids、只去装饰 | ⛔ 不处理 | | `_st_any`（查状态用） | `{ 去装饰(id): st }`，**在【全账本 575 条】上建字典** | ⛔⛔ **后写覆盖前写** | 实测： - `_want` 59 条 · `_cov` 65 条 · **缺 = 0** · **多 = `['214','215','216','217','3','A117']`**。 - 多的这 6 条里，5 条 + `A117` 的 `_st_any` = `done`（终态 ⇒ 只报告）；**只有 `3` 落进「非终态」⇒ 判红**。"

If `_want` always adds @节名 for all labels? Then all `_cov` bare ids would be "多" unless `_want` also contains bare? But 缺=0, 多 only 6. So maybe `_want` is actually a set of ids? Or `labels()` returns labels with @节名 only when撞号, otherwise bare. Yes "撞号时加 @节名 限定" means only colliding ids get @节名. A3 collides, so should get @节名. Then `_cov` A3 bare would not match and be多. But A3 not in 多. Why? Maybe because A3 is in `_cov` but also in `_want` as bare? Wait if A3 collides, `_want` has two entries: `A3@活动挂起项` (open) and `A3@另一节` (done?) But `_want` is "等你" group, so only open ones. Maybe A3 appears once in `_want` because only one of the A3 candidates is open. So `labels()` might output `A3@活动挂起项` for the open one. Then `_cov` has bare `A3`, so `_cov - _want` should include A3. Unless `_cov` also includes `A3@活动挂起项`? The table says `_cov` 片表 ids、只去装饰. Maybe片表 ids themselves already include `@节名`? 用户说片表 id A3? 片表里还有 id `A3`. Maybe片表 id is `A3@活动挂起项`? 他说 "片表里还有 id `A3`。全账本里 key `A3` 撞 2 条". 可能片表 id 是裸 A3. 那么多列表没有 A3 很奇怪。

Maybe `_cov` = 片表 ∪ 未分组, and A3 is in 未分组? 未分组 might be `_want` minus? 不。

Maybe `_want` 撞号加 @节名 仅用于状态查询，而不是集合比较？ 表格说 `_want` 撞号时加 @节名 限定。 可能 `_want` 集合元素本来就有 @节名，但 `_cov` 也会在撞号时加到 @节名？ 表格说 `_cov` 不处理。 但多列表没有 A3 可能因为 `_want` 和 `_cov` 比较前都去掉了 @节名？ 这用户给的事实可能不完整。 但 B-1 要求复核机制。 我们只能基于给定。 如果 A3 不在多，则假绿场景是 "若 A3 某天落进多" (用户说若)。 现在 A3 不在多，所以假绿是潜在。 为什么 3 在多而 A3 不在？ 可能因为 A3 在 `_want` 中也有裸 key? 可能 `labels()` 对 A3 没有加 @节名，因为撞号合并后 labels 标签数 570? 用户说去装饰后 key 数 481，labels() 标签数 570 ⇒ 89 id 被合并。 标签数 > key 数，说明 labels() 已经对撞号加了 @节名 以区分，所以 A3 的两个条目可能都输出为 `A3@活动挂起项` 和 `A3@另一节`。 其中 open 的那个在 `_want`，done 的那个不在。 `_want` 中 A3 是 `A3@活动挂起项`。 `_cov` 片表 A3 裸。 比较 `_cov - _want` 应包含 A3。 但多列表没有。 可能 `_cov` 也解析片表 id 到标签？ 表格说只去装饰，不处理。 也许多列表是 `_cov - _want` 后经过状态过滤，A3 的 `_st_any` = done，所以不在多？ 不，多列表是原始差集，然后过滤终态只报告。 用户说 "多 = ['214','215','216','217','3','A117']" 然后 "多的这6条里... 只有3落进非终态⇒判红". 所以多列表是原始差集。 A3 不在。 为什么？ 可能片表当前 ids 不含 A3？ 但第3节说片名 ids = A3 A26 3 60。 除非片表里 A3 已经被移出？ 用户说 "片表里还有 id A3" 第2节。 矛盾。

Maybe `_want` 加 @节名 限定 只在撞号时，而 A3 撞号但 `_want` 中 open 的那条标签是 `A3@活动挂起项`， `_cov` 片表 id 是 `A3@活动挂起项` 而不是裸。 第2节说 "片表里还有 id `A3`" 可能简化。 若片表 id 带节名，则不会多。 那么假绿场景 "若 A3 某天落进多" 是因为片表 id 可能被去装饰成裸？ 不确定。

但这不影响回答。 我们可以说基于你给的表和实测，机制成立。 但如果 A3 目前不在多，则假绿是潜在路径，不是现行红。 仍然同意。

B-1 第三个解释：可能 `_want` 对撞号加节名，`_cov` 不处理，但比较时 `_cov` 多出的 id 如果恰好也在 `_want` 的某个 @节名 中，不一定多。 A3 不在多说明片表 A3 可能已带节名或已匹配。 假绿需要落多。 这不是第三解释。

B-2 判据 "二选一取最优执行" 可能人类已经授权选择，但旧台账把动 slices.json 归人。 项目判据 "用户说了也不够——还要点名了那个动作"。 今天人类说 "二选一取最优执行我授权" 没有点名具体动作，但引用了上一轮选项。 这算不算？ 用户自己问 "在只被授权二选一的前提下选哪个" 暗示他认为授权范围是二选一，不是具体动作。 所以我们应该在二选一内选。 但 B-min 动 slices.json 可能越权，因为二选一授权没有覆盖旧边界? 但二选一包括 B-min，人类已说授权二选一。 如果旧台账将 slices.json 归人，今天人类能否覆盖？ 可以，只要点名动作。 他说 "二选一取最优执行我授权" 不是点名 slices.json。 所以不能覆盖旧台账。 因此 B-min 仍越权。 B-caliber 涉及机制面，旧台账未将其归人? 可能未授权? MECH-FROZEN 可能把机制文件冻结。 但 B-caliber 是二选一之一，人类授权了。 但 B-caliber 须先列清单，所以先列清单安全。 最终机制改动可能需点名。 所以 B-2 选 B-caliber 清单阶段。

B-4 漏掉的边界：可能 "人类授权的是『二选一取最优执行』，而不是『二选一后可以同时提交两个选项』；同一次提交里两个都做，在审计上无法证明你是在执行哪一个，等于绕过二选一的排他性。" 这是边界。 还有 "B-caliber 须先列清单" 是漏掉的。 我会两者都提，并指出用户漏掉的那条是后者。

A 面。 需要确保 A-5 后注不只是改数字。 可以写模板。

A-6 "半个修复比没有修复更误导" 是的。 同时订正。 如果只改 docstring，下方 MIN_SITES 仍 26，搜索 26 会命中，且位于更接近实现处，可能被当权威。 所以该同时订正。

A-7 裁决：不加新闸，改单一事实源。 若必须自动防漂移，让现有闸的扫描脚本输出计数到文件，文档引用。 测试断言 docstring 数字==实测数字是新增闸且脆弱。 但如果本仓判据 "一条不在自动通路上的断言=不存在"，那么 docstring 里的数字不应作为断言存在。 后注应明确它是历史快照，不是承诺。 这样两者不冲突。

需要最后是否加 "若你要我直接给命令/伪码，我可以下一步。" 不需要。

让我们考虑是否需要指出 "B-3 伪码中的 `AMBIGUOUS` 桶要算红，不能算只报告" 因为用户要求两个方向都变红。 对。

B-3 被什么输入骗：
- 取后写：同 id 后写 done 骗成假绿（A3）；后写 unknown 骗成假红（3）。
- 终态优先：任何同 id 有 done 就绿，即使有 open。
- 任一条非终态：任何同 id 有无关未知/挂起就红，即使目标 done（3）。
- 节名限定但片表无节名：无法选择，若默认取某节则可能错。
- 只对 `_cov` 多出的条目消歧：如果撞号导致集合差本身算错，可能漏掉或误加。
- 节名规范化不稳：漏匹配。
- 同节同 id 多行：完整键仍撞，需再判。

B-3 伪码可以更具体：
```
TERMINAL = {"done"}
def state_for_ref(ref):
    id_ = undecorate(ref.id)
    if ref.section:
        cand = ledger_by_sec_id.get((norm(ref.section), id_), [])
    else:
        cand = ledger_by_id.get(id_, [])
    if not cand:
        return Missing(id_)
    if len(cand) > 1:
        return Ambiguous(id_, [(norm(r.section), r.state, r.first_mark, r.line) for r in cand])
    return State(cand[0].state)

def red_if_extra(ref):
    st = state_for_ref(ref)
    if st is Ambiguous or st is Missing:
        return RED
    if st.state in TERMINAL:
        return REPORT_ONLY
    return RED
```
Note: `Missing` should be red? 如果片表引用了不存在 id，应该红/人工。 对。

但用户问 `_st_any` 撞号时。 可以给：
```
# 不再：
# _st_any = {}
# for r in all: _st_any[undecorate(r.id)] = _state_of(r)   # 后写覆盖
# 改为：
_st_by_full = defaultdict(list)
_st_by_did = defaultdict(list)
for r in all:
    _st_by_full[(norm(r.section), undecorate(r.id))].append(_state_of(r))
    _st_by_did[undecorate(r.id)].append((norm(r.section), _state_of(r)))

def resolve(ref):
    if ref.section is not None:
        xs = _st_by_full[(norm(ref.section), undecorate(ref.id))]
        if len(xs)==1: return xs[0]
        if len(xs)>1: return AMBIG
        return MISSING
    xs = _st_by_did[undecorate(ref.id)]
    if len(xs)==1: return xs[0]
    if len(xs)>1: return AMBIG
    return MISSING
```
Then in片覆盖:
```
st = resolve(ref)
if st is AMBIG or st is MISSING:
    red.append(...)
elif st in TERMINAL:
    report.append(...)
else:
    red.append(...)
```
But note `unknown` if not terminal -> red. If target done but ref no section and multiple candidates -> AMBIG -> red. That solves false green but not false red for 3. To avoid false red for 3, need B-min or add section to片表 ref. But B-caliber only can say "AMBIG is red, so 3 red is now honest ambiguity not wrong state." If they want 3 not red, need B-min. Good.

B-3 "会被什么输入骗" 可以写：
- 如果只改 `_st_any` 不改 `_cov - _want` 的比较键，A3/3 仍可能因为集合差被错误加入/漏掉。
- 如果 `AMBIG` 只进报告不进红，A3 假绿。
- 如果 `AMBIG` 当终态，假绿。
- 如果 `AMBIG` 当非终态，假红但可接受? 用户要两个方向都变红，所以 AMBIG 红。
- 如果片表 ref 无节名且账本恰好只剩一个同 id 条目，但那个条目不是片表指涉对象，会错误地解析成唯一状态。 这需要片表 ref 带锚点/节名。 这是重要骗法：唯一候选不等于正确候选。 片表 id 3 若其他同 id 条目都消失，只剩问财 done，则解析正确? 若只剩错误条目，仍错。 所以片表必须带节名或锚点。

B-5 反向：如果片表 3 指涉问财 done，但账本中另有一节 open 的 `3@...` 在 `_want`，片表可能因 id 撞号误指向 open。 但片表描述列明确问财。 最省一步检查 `_want` 中原始标签 `id==3`。 若没有，则片表 3 不在等你。 若有，看节名/描述是否匹配。 对。

A-7 自动闸。 可以写：
"裁：不加新闸；也不接受只在 docstring 里写数字。把计数作为生成物，由现有扫描脚本输出；文档引用生成物或省略数字。若现有脚本无输出，就后注写‘历史快照，非断言’。"
这直接。

需要最终回答长度。 Desired oververbosity 5. 用户要求很多，回答会较长。 可以分节，简洁。

让我们开始构建最终回答。 确保用中文。 不要复述背景。 用标题 B-1 等。

需要可能提到 "我无法访问仓库复跑"？ 用户要求复核。 我们不应假装能复跑。 但可以基于提供数据复核。 可以开头 "按你给的数据和调用链复核". 但不要太多背景。

最终：

B-1：
同意。 机制闭合。 3 假红需要：_want 带节名 vs _cov 裸 id 使 3 落多；_st_any 后写取到无关 unknown；unknown 被判非终态。 A3 假绿需要：若落多，_st_any 取到后写 done；done 走只报告。 没有独立第三解释；外层是同一根因：全局去装饰键不承载节名/指涉，后写覆盖把撞号变成任意选择。 唯一要钉死的是 `_state_of` 的终态集和字典遍历顺序；若它们不同，结论会变。

B-2：
选 B-caliber 的清单阶段，不直接改机制；若 B-caliber 被你解释为立即落盘机制改动，则选都不做只上报。 判据：
- B-min 要动 slices.json，旧台账归人，MECH-FROZEN 未授权；今天的话只说二选一，未点名文件/动作，按判据不能做。
- B-caliber 选项内含“须先列清单”，列清单是授权内且治根因。
- 两个都做违反二选一。
- 都不做只上报在需要立即落盘时是唯一不越权。

B-3：
建议 (d) = 完整键+无节名多候选 Ambiguous 红，结合 a/c。 不选 b，终态优先或任一条非终态都会骗。 伪码。 说明骗法。

B-4：
越权。 违反二选一；B-min 未点名；B-caliber 跳过先列清单。 漏掉的边界：B-caliber 的“须先列清单”是授权前置，不是建议。

B-5：
有。 你的“今天等你里没有 key=3”可能在裸 key 口径下漏了 `3@节名`。 最省一步：打印 `labels()` 原始 59 条中所有去装饰 id=3 的标签，和片表 3 的锚点/节名做交集。 伪码。

A-5：
后注模板。

A-6：
该同时订正。 只改 docstring 是半个修复，更误导；同源必须一起后注。 若口径不同，写清。

A-7：
不加新闸；把计数降级为生成物/非断言。 测试断言 docstring 数字==实测是新增闸且脆，不裁。 若必须自动防漂移，让现有扫描脚本输出机器可读计数，现有闸消费；否则删具体数字。

需要确保 B-3 伪码清晰。 我可以合并精简。

B-3 伪码：

```
TERMINAL = {"done"}   # 按本仓 _state_of 定义
AMB = object(); MISS = object()

rows_by_full = defaultdict(list)
rows_by_did = defaultdict(list)
for r in all_ledger:          # 575 条，不过滤
    did = undecorate(r.id)
    sec = norm(r.section)
    st = _state_of(r)
    rows_by_full[(sec, did)].append((sec, st, r))
    rows_by_did[did].append((sec, st, r))

def resolve(ref):
    did = undecorate(ref.id)
    cand = rows_by_full.get((norm(ref.section), did), []) if ref.section else rows_by_did.get(did, [])
    if not cand: return MISS
    if len(cand) > 1: return (AMB, cand)
    return cand[0][1]

def gate(ref):
    st = resolve(ref)
    if st is MISS or isinstance(st, tuple) and st[0] is AMB:
        return RED   # 缺/撞都红，且列出候选
    if st in TERMINAL:
        return REPORT_ONLY
    return RED
```

But in actual `_st_any` current only maps id to st. 建议 `_st_any` 改为 `_resolve`. 对。

说明：`AMB` 不算终态；必须在终态过滤前处理。 片表 ref 若没有节名，不能直接与 `_want` 的 `(sec,id)` 做差；应先 resolve 到唯一 `(sec,id)` 或 `AMB`。 否则修了状态字典仍会错。

"它会被什么输入骗" 列表。

B-5 最省一步命令：
```
from scripts.backlog_open_composition import labels
for lab in labels():
    if undecorate(lab) == '3':
        print(lab)
```
如果 `labels()` 已返回 `3@节名`，这能看到。 再查片表 3 的描述锚点是否指向该节。 如果无输出，片表 3 不在等你。

A-5 后注模板：

```
后注（YYYY-MM-DD 复扫）：原句是 2026-10-06 的历史快照，不是当前计数。今日实测 29 处（chat 24 / chat_with_tools 2 / chat_structured 3；src 23 / scripts 3 / evals 1 / 仓根 2）。腐烂原因：该数字由人工在 CHAT_METHODS/白名单变更后重扫写入；违规闸不会重算、也不会断言该数字，后续新增调用点不会自动更新。引用时以脚本最新输出为准。
```

A-6 同时订正。

A-7 裁决。

最后，确保不冒犯。 可以。

Let's also consider if B-2 should select "都不做只上报" due to B-caliber mechanism change also unauthorised. 我的回答已经条件化。 用户要求选哪个，我最终说 "选 B-caliber，但只到列清单；不落盘改机制。若你把 B-caliber 等同于立即改机制，则选都不做只上报。" 这算明确。 判据充分。

B-4 说同一次提交既做 B-min 又 B-caliber 越权。 对。

Potential issue: B-3 用户问 "若选 B-caliber，实现形状请给到伪码粒度建议：`_st_any` 撞号时应 (a)... (b)... (c)... 还是 (d) 别的？" 我选 (d) 结合 a/c。 要明确不选 (b)。 对。

Potential issue: B-1 第三个解释 "没有第三，但完整机制有第三组件 unknown 算非终态" 可能会被理解为第三解释。 我措辞：不是独立第三解释，是同一机制的必要第三组件。 好。

Potential issue: A-7 "不新增闸" 与 "一条不在自动通路上的断言=不存在" 拉扯。 我的裁决：不加新闸；把断言变成生成物或删除。 这满足两者。 对。

Let's write final in Chinese with sections. 保持清晰。

Need maybe mention "我同意第1、2节机制" explicitly. Good.

Let's produce final.
