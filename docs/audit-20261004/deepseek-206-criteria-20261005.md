# DeepSeek 咨询（2026-10-05）：`#206` 判据的**空满足**洞 —— 收紧落在哪一层

> ⚠ 提问**不含**账本正文、⛔ 不含凭据、⛔ 不含用户数据；只含**机制形状 + 计数 + 键名**。
> ⭐ 计数与键名**当场跑**（只读连库 / 读文件），⛔ 不转述旧产物。

## 我的提问（全文）

> # 咨询：一条「可复跑判据」的空满足洞 —— 该把收紧落在哪一层？（2026-10-05）
> 
> 我在一个单人维护的 A 股量化系统上自主推进未收口条目。现在卡在一个**判据形状**的决定上，请你裁决。
> 
> ## 0. 背景（全部是一手实测，⛔ 无转述）
> 
> 账本条目 `#206` 说：某因子生成器的**审计记录没有实现设计文档 §4.8 的规格**。它自己给了三条**可复跑判据**：
> 
> - **㈠ 产物面**：`generated_factors/generation_audit.jsonl` 全部记录的**键并集**含 `trial_index` **且**含 `prompt_summary` ⇒ 期望 True
> - **㈡ 状态文件面**：`generated_factors/generation_state.json` **存在**且含「当前轮/候选/尝试总数」三键 ⇒ 期望 True
> - **㈢ 续跑面**：造一次「跑到一半中断」的样本 ⇒ 断言重跑**不会**把已完成的候选再算一遍 ⇒ 期望 True
> 
> **A. 我已经修好了**（提交 `2a8c3e1`），并立了测试 `tests/test_factor_generator_audit_and_resume.py`（427 行）。
> 
> **B. 我今天实测这个测试文件**：`pytest` ⇒ **14 passed / 0.77s**。⚠ 而账本自己的记录逐字写着「本轮只核**存在性**，⛔ 未跑它」⇒ 它是**第一次被执行**。
> 
> **C. 我今天实测两个【真实产物】**（只读，只打键名与长度，⛔ 未打印值）：
> 
> ```
> generation_state.json (2175 B) 顶层键:
>    last_trial_index  type=NoneType  → 键在、值是 None
>    prompt_summary    type=str  len=0 → 键在、值是空串
>    round / total_attempts / candidates / pending / derived_from / schema / updated_at
> 
> generation_audit.jsonl: 11 条记录, 键并集 = 16 个
>    含 trial_index = False · 含 prompt_summary = False
>    （11 条 ts 全落在 2026-09-12 一天；生成器此后 16 天没跑过）
> ```
> 
> **D. 因此实测出的洞**：㈠ 与 ㈡ 的措辞是**「含键」**——
> ⭐ **于是一个【空串】或【None】就能满足 ㈡，一个只有空字符串的键就能满足 ㈠**。
> ⚠ 而 `generation_state.json` 现在的值**恰好就是** `None` / `""` ⇒ ㈡ 今天是**空满足的 True**（假绿）。
> 
> **E. 测试文件里现在的情况**（我读了全部 427 行）：
> - ㈢ **有**喂靶：`test_resume_assertion_is_not_vacuous_feeding_a_no_checkpoint_state` —— 把 checkpoint 拿掉 ⇒ 证明它会看得见「重算」✓
> - ㈠ 与 ㈡ **没有**任何喂靶
> - ⚠ 而在**合成路径**（tmp_path 里现跑）上，㈠ 其实被另一条测试隐性挡着（`assert s, "prompt_summary 为空"`）、㈡ 的值断言是 `== 4002`（非空）⇒ **合成路径上没有洞**
> 
> **F. 昨天那条我自己的 append 逐字写着**：
> > ⑤ 建议（⛔ 本轮未动手，仅记录）：把 ㈠ 与 ㈡ 的「含键」**收紧成「含【非空】键、且值与该记录一致」** —— 否则下一次真跑时，若 `prompt_summary` 被截成空串，原措辞仍会假绿
> 
> **G. 我方的边界（⚠ 这一条约束我的可选动作）**：
> - 站得住的授权面：**「补测试、建新闸」= 可自主执行**；⛔ 不可：关记录 / 写生产库 / 改权限 / 解冻机制
> - `tests/` 的改动**不触发**本仓的写面闸；⚠ 而 `.githooks/pre-commit` 的守卫清单是**另一个机制文件**，⚠ 本测试**不在**那份清单里
> - ⛔ 有一条硬约束：**绝不许**触发真回测 —— 那会给全局 DSR 试验计数器 `T` **+1**，而 `T` **直接决定一个判决** ⇒ 测试里只能用**源码形状 / 合成样本**断言
> 
> ## 1. 我问你的三件事（⚠ 请分别回答）
> 
> **Q1 — 收紧该落在哪一层？** 我看到四种形状，请排序并说明理由（也可否掉全部、给我第五种）：
>  (a) **什么都不做** —— 合成路径已无洞，真实产物的 False 是「还没真跑过」而非「改了没生效」，够用
>  (b) **加一条喂靶测试**：把「空串 / None」的样本喂给 ㈠ ㈡ 的判据 ⇒ 断言它**变红** ⇒ 证明判据非空满足
>  (c) **给真实产物加一条判据**：例如「若 `generation_state.json` 的 `last_trial_index` 为 None，则它必须**自报** `trial_index` 未落地」—— ⚠ 但今天它就会红（因为真没跑过），**这是一个我该接受的红吗？**
>  (d) **改措辞不改代码**：只把账本/文档里 ㈠ ㈡ 的「含键」改成「含**非空**键」，把新口径留在**文字**里
> 
> **Q2 — 「值与该记录一致」那半，怎么在⛔不跑真回测的前提下测？**
>  我想到的是「源码形状锁」（断言调用链：`backtest_generated` 产出 `trial_index` → `_finalize` 抬到顶层 → 生成器抄进 `rec`）。
>  ⚠ 请判断：**形状锁能不能替代值一致性**？若不能，缺的那半是什么、该用什么代替？
> 
> **Q3 — 这是不是【一类】？我该不该做全仓普查？**
>  我的实测记忆库里有一条同族教训：「⛔ **盲区：工具型断言须逐个喂边界输入**」，且本仓已有的病名是「**判据可被空满足 = 可普查的类**」。
>  ⚠ 请判断：**「含键/字段存在」型判据**是不是一个值得**全仓普查**的类？若是 —— 普查的**口径**该怎么写才不至于把「合法的可选键」也判成洞？（⚠ 我吃过「收紧要减掉已知坏值、⛔ 不要白名单已知好形状」的亏）
> 
> ## 2. 补充：我担心的反方向
> 
> ⚠ 我可能是在**过度工程**：这条判据今天**没有任何消费者**——生成器 16 天没跑，`generation_state.json` 是运行期产物且被 gitignore。
> ⭐ 所以请一并回答：**在「改完那个数一个都不变」的情况下，这条收紧值不值得做？** 若答案是否，请给出**它变成值得做的那个条件**（= 什么时候回来做）。

### 结论（`content`）

结论先行：**不要把今天的 `None / ""` 当“实现坏了”去追红；要把判据从“存在/含键”收紧成“状态感知的非空 + 类型 + 一致性”。**  
推荐的不是四选一，而是第五种：**测试层喂靶（b） + 账本措辞同步（d） + 真实产物只做状态感知诊断（c 的温和版，不硬红）**。四选一排序我会排：**b > d > c > a**。

---

## Q1 — 收紧该落在哪一层？

### 先纠两个判据形状

1. **㈠ 的“全部记录的键并集含 X”本身是 ∃，不是 ∀。**  
   只要未来有一条新记录带了 `trial_index`，并集就为真，而 11 条旧记录仍可能全不合格。  
   正确形状应是：按 schema/cutover 过滤后，对每条应合规记录做 `all(...)`，而不是对全体做 `union`。旧记录要么迁移/回填，要么显式标记为 legacy 并排除。不能靠并集洗白。

2. **㈡ 的“存在且含三键”如果只要求 `round/candidates/total_attempts` 存在，0 或 `[]` 可能是合法初始态，不一定是洞。**  
   假绿发生在：它被拿来证明“已运行/已落地审计字段”，但实际 `last_trial_index=None`、`prompt_summary=""`，且没有显式状态说“未运行”。  
   所以㈡应收成状态机：`not_started` 时允许 `last_trial_index is None` 且 `prompt_summary == ""`；`running/success` 时必须非空、类型正确、与试验一致。

### 四种形状排序

1. **首选 (b)：加喂靶测试，证明判据非空满足。**  
   对缺键、`None`、`""`、空白串、错类型、错配值分别喂进去，断言判据变红。  
   如果当前判据是“含键”，这些测试会先红，然后逼迫你把 helper/validator 收紧。  
   这是可自主执行、不触发真回测、不改生产数据的正确层。

2. **其次 (d)：同步账本/文档措辞。**  
   把“含键”改成“含非空键，且按生命周期/按记录满足类型与一致性”。  
   但 (d) 单独做没有执行体，只是文字，不能防止未来假绿。它是配套，不是主方案。

3. **再次 (c)：给真实产物加状态感知诊断。**  
   今天 `generation_state.json` 是 gitignored 运行期产物，生成器 16 天没跑。  
   此时 `last_trial_index=None` 应报“未运行/黄”，不应报“规格破坏/红”。  
   只有 `last_trial_index != None` 或声明 success 后 `prompt_summary` 仍为空，才该红。  
   不要把这个真实产物断言塞进 `tests/` 当硬失败，否则测试会依赖本机运行态。

4. **最后 (a)：什么都不做。**  
   合成路径今天没洞，不代表判据形状没洞；只是当前无消费者。  
   可以作为“暂缓完整收紧”的理由，但不能作为“判据没问题”的结论。

### 推荐第五种

**判据层改成：**
- audit：对 cutover 后每条记录：`trial_index` 存在、`int >= 0`；`prompt_summary` 存在、非空字符串；若可做，和该 trial 的 prompt/summarizer 一致。
- state：显式 `status/lifecycle`。未跑就自报未跑；跑过则 `last_trial_index`、`prompt_summary` 非空且一致。
- tests：对每个 required 字段至少一个负例。
- 真实产物：只做诊断，不硬红未跑态。

---

## Q2 — “值与该记录一致”怎么在不跑真回测下测？

**源码形状锁不能替代值一致性。**  
形状锁只能证明“调用链存在”：`backtest_generated` → `_finalize` → `rec`。它不能证明：
- `rec` 里的 `trial_index` 是同一试次的，不是上一个/默认/偏移值；
- `prompt_summary` 没被中间层清空、截断、替换成占位符；
- resume 时没有复用旧 `trial_index`；
- 序列化时没丢值或写错字段。

缺的那半是：**运行时身份绑定与数据流一致性**。

替代方案是：**合成端到端 + sentinel 值测试**，不要跑真回测。

例如：
```python
SENTINEL_TRIAL = 4002
SENTINEL_PROMPT = "PROMPT_SENTINEL"

def fake_backtest_generated(*args, **kwargs):
    return {"trial_index": SENTINEL_TRIAL, "prompt_summary": SENTINEL_PROMPT}

monkeypatch.setattr(mod, "backtest_generated", fake_backtest_generated)
# 在 tmp_path 里跑生成器合成路径
rec = last_audit_record(tmp_path)
assert rec["trial_index"] == SENTINEL_TRIAL
assert rec["prompt_summary"] == SENTINEL_PROMPT
```

再加负例：构造 `_finalize` 返回 `4003`，但 audit 写 `4002`，assert validator 必须红。  
形状锁可以作为额外的廉价 tripwire，但不能当验收。

如果 `prompt_summary` 是摘要而非原文，就断言：
```python
assert rec["prompt_summary"] == summarize(SENTINEL_PROMPT)
```
核心是：**喂入已知哨兵，断言输出端仍能追到同一个哨兵。**

---

## Q3 — 这是不是一类？该不该全仓普查？

是。病名可以写成：

> **存在性/真值性判据可被空值、哨兵值、量词漏洞满足。**

这是可普查的类。但不要一上来全仓修；先做**带口径的普查**，再按决策路径排序。

普查口径建议：

1. **找候选**：`in`、`.keys()`、`hasattr`、`exists`、`存在`、`含键`、`not None`、`.get(...)` 真值断言。
2. **对每个判据问**：
   - 字段是 required 还是 optional？
   - 在哪个生命周期状态断言：未跑、运行中、成功、失败、legacy？
   - 量词是 ∃ 还是 ∀？尤其“键并集/至少一个”很危险。
   - 空值域是什么：`None`、`""`、`[]`、`{}`、`0`、`-1`、NaN、哨兵？
   - 如果空是合法状态，有没有显式状态字段自报？
   - 该值是否来自上游，是否需要与上游记录一致？
3. **收紧规则**：
   - required：`present ∧ type_ok ∧ domain_ok ∧ consistency_ok`。
   - optional：不要求存在；但若存在则类型/域正确。若缺失会改变语义，必须有显式状态区分。
   - 不要白名单“已知好形状”；用负向边界和状态机拒绝空/哨兵/错类型。
   - 不要因为 optional key 缺失就判洞；只有“缺失/空与 required 状态不可区分”才是洞。

例：`last_trial_index` 可为 `None`，但仅当 `status == "not_started"`。`prompt_summary` 可为空，但仅当没有 trial 落地。这样既不误伤合法初始态，也不放过假绿。

---

## 最后：在“改完那个数一个都不变”的情况下，值不值得做？

**完整收紧不值得现在做；最小负例值得做。**  
如果“改完”指：给真实产物追红、全仓普查、补一致性大测试，那今天没有消费者，生成器 16 天没跑，确实收益接近零，容易过度工程。

但如果只是在 `tests/` 里加一组空值/None/缺键负例，并把账本措辞同步成“非空/按状态/按记录”，成本低、不触发真回测、不碰 T，值得做。它不是为了今天改数，是为了未来生成器重启时不再假绿。

**回来做完整收紧的条件：**
1. 生成器实际重跑，`generation_audit.jsonl` / `generation_state.json` 有新记录；
2. 这些产物被用于 resume、回测、DSR 判决、#206 关闭证据或发布闸；
3. 假绿会影响决策、T 计数或账本关闭；
4. 你要把 ㈠㈡ 从“诊断”升级为“验收闸”。

到那时再做：状态感知真实产物判据 + sentinel 值一致性测试 + 旧记录迁移/排除策略。今天先做最小 b+d，不要追 c 的硬红。

### 推理链（`reasoning_content`）

我们需要回答用户中文。需要裁决 Q1-Q3 以及值不值得做/条件。需要理解上下文。我们是助手，无工具。需要给结构化回答。要求分别回答。需要判断收紧落哪层，排序四种。必须注意边界：可补测试建新闸，不可关记录/生产库/改权限/解冻；不许触发真回测，T+1。测试不在 pre-commit。真实产物只读。关键：审计记录未实现设计文档 §4.8 规格。判据 ㈠ 产物面：all records key union contains trial_index and prompt_summary => expected True. 实际 audit 11条无这两个键。㈡ state exists and contains current round/candidates/attempts three keys => expected True. 实际 state 顶层键有 last_trial_index None, prompt_summary "", round/total_attempts/candidates/pending... 但原始 ㈡ 是当前轮/候选/尝试总数三键？用户 D 说含键，空串/None 满足㈡? 等等 generation_state 顶层有 last_trial_index None, prompt_summary "", round / total_attempts / candidates / pending... ㈡ 措辞是存在且含「当前轮/候选/尝试总数」三键。按 C 有 round/candidates/total_attempts，值可能非空? D 说 state 现在值恰好 None/"" ⇒ ㈡ 今天空满足 True（假绿）。这可能指 state 判据扩展含 trial_index/prompt_summary? 或者 ㈠/㈡ 的“含键”都可能空满足。需要澄清。

用户问题：Q1收紧落在哪一层？四形状排序。需要推荐。可能 (b) 最合适，作为“喂靶测试”在 tests 层证明判据非空满足。但若判据本身在工作代码/测试 helper 中仍是“含键”，喂靶测试会红吗？需要区分：要加的测试是给判据喂边界输入，断言它变红。如果当前实现是“含键”，喂空串样本应满足（绿），要证明判据非空满足需要先收紧实现？但边界 G：补测试、建新闸可自主；测试改动不触发写面闸；不可改生产? 但可以改 tests? 要收紧判据可能需改代码/测试 helper。但 Q1 中 (b) 是加一条喂靶测试：把空串/None样本喂给㈠㈡判据 ⇒ 断言它变红 ⇒ 证明判据非空满足。这意味着判据已有某种函数？如果现在会绿，那么测试会失败，逼迫收紧代码。但如果只能在 tests 改，生产判据可能是测试断言，不是生产。需要理解：账本条目 #206 有三条可复跑判据。修复提交 2a8c3e1，测试文件 427 行。测试文件里对㈠㈡没有喂靶，合成路径有隐性挡着。真实产物 False for㈠ due missing keys;㈡ true? 所以问题是如何收紧判据形状：判据是审计/账本中的验收条件？可能在测试文件中断言真实产物？用户建议把 ㈠ ㈡ 的「含键」收紧成「含非空键、且值与该记录一致」。这可能需要改测试断言。Q1选项 (a) do nothing; (b) add negative/fixture test; (c) real artifact判据: if state last_trial_index None then must self-report trial_index not landed; today red; (d) change wording only. Need rank.

Need decide. Likely recommendation: primary (b) plus maybe (d) documentation? But user asks four shapes, rank and reason. We can rank b > d > c > a? Or b > c > a > d? Need think.

They worry overengineering. No consumers, generator not run, state gitignored. Changing code no numbers change. Is it worth? Maybe not now, but add guard only when generator runs? However boundary allows tests. But user probably wants rigorous decision. Need answer nuanced: Q1: 收紧应落在“判据/验证器的行为层”，而不是真实产物层。最小充分动作是 (b) 的喂靶测试，并且如果现有判据是“含键”实现，必须同时把它改成“含非空键”（在测试/校验器层，若可自主改）。光加喂靶测试但保持宽松判据只能红，不算完成。排序：1) (b)+(d?) 具体：先在 tests/validator 里把谓词定义为 `has_nonempty(rec, "prompt_summary")` 等，再补负例，断言空串/None/缺键/错类型都失败。账本文档同步措辞 (d) 作为附注，不是替代。2) (c) 可做但不应作为本轮主收紧，因为真实产物红是“未运行”的环境态，不是规格破坏；把环境态变成硬红会制造噪音/阻塞，除非它是报告型闸而非 fail。若要做，应做成“若已声明落盘但空值则红；若从未运行则黄/跳过”并显式记录 provenance。3) (a) 不可作为长期，只在当前无消费者时暂缓。4) (d) 单独最差，因为文字收紧不能防止未来代码/测试假绿，除非账本只是规范，必须有执行体。或者排序 b > c > d > a? Need align.

Need Q2: 值一致性 without real backtest. Source shape lock can't replace value consistency. Shape lock proves path exists / wiring, not values correspond. Missing half is semantic/dataflow consistency: the `trial_index` in audit record must equal the one produced by `backtest_generated` for that candidate/trial and finalized; prompt_summary must equal actual prompt for that trial, non-empty when required. Without real backtest, use synthetic fixtures: construct fake `backtest_generated` return object/dict with known trial_index and prompt; run `_finalize`/generator audit writer on synthetic state/record; assert audit line's `trial_index` equals sentinel and prompt_summary equals sentinel. Also property/fixture-based tests for type nonempty and monotonic/unique? Need check T counter: calling `backtest_generated` might be real and increment T; avoid. Use dependency injection/stub/fake or pure functions; if not pure, monkeypatch the function to return sentinel and assert propagation. Or extract serializer/validator and test with synthetic records. "源码形状锁" is weaker: it catches deletion/refactor but not wrong variable, off-by-one, stale value, record vs top-level mismatch. Need replace with "合成值一致性" tests: feed sentinel values through pure pipeline, assert output. If pipeline cannot be invoked without real backtest, first refactor/extract pure adapter? But boundary? Tests only? Could create test double/monkeypatch. If production code not injectable, maybe use AST? But shape lock cannot prove. Need answer.

Q3: Is "含键/字段存在" a class? Yes, "存在性判据可被空/哨兵值满足" is a class. Full repo census maybe yes but scoped. Need define census口径避免合法 optional keys. Need not whitelist good shapes; subtract known bad values? They mention "收紧要减掉已知坏值、⛔ 不要白名单已知好形状". Need interpret. Need propose audit query: scan tests/assertions/docs? For every assertion that uses `in`, `.keys()`, `hasattr`, `is not None?`, `assert "x" in`, `assert key`, regex "contains", "exists". Classify each predicate:
- Observer vs contract? Is key presence part of external schema or optional?
- Requiredness: required at which state? always, after run, after successful run, only when feature enabled.
- Non-vacuity: For required key, what is acceptance domain? Values that satisfy semantics. Need require "present + correct type + domain predicate + provenance/consistency where applicable" for required fields. For optional keys, do not require presence; require if present then type/domain valid, and if absence is used to signal state, that state must be explicit (e.g., status/reason), not indistinguishable from missing/empty. This avoids judging optional keys as holes. But user cautions not whitelist known good shapes. So use negative domain, not enumerate good values: e.g., reject `None`, `""`, empty containers, sentinel, NaN, negative indices where nonsensical, default placeholder. If field legitimately can be empty, then mark "空是合法状态" but require adjacent state discriminator. Don't whitelist specific legitimate values; define minimal semantic constraints and state machine.

Census口径: 
1. Enumerate assertion sites/contracts with keywords: `in`, `.get`, `keys`, `hasattr`, `exists`, `存在`, `含`, `非空`, `None`, optional.
2. For each, record: subject (schema/artifact), requiredness, lifecycle state, consumer, failure mode, existing negative fixture? 
3. Rule: if presence is asserted, pair with value-level acceptance predicate. If value can be optional, assert "absence allowed iff state X; if present then type/domain". If empty is legal, assert explicit state marker.
4. Convert to tests: for each required field, add one negative fixture per boundary: missing key, None, empty string/list, wrong type, sentinel (0? -1?) depending domain; assert red. For optional: absent => pass only in allowed state; present but invalid => red.
5. Prioritize: fields on decision paths / artifacts used by resume / audit / T / DSR / backtest. Not every dict in repo. But full repo scan maybe "class census" not immediate fix. Use automated grep/AST to find candidates; triage.

Need Q "值值得做吗？改完那个数一个都不变". They ask "在「改完那个数一个都不变」的情况下，这条收紧值不值得做？若答案是否，请给出它变成值得做的那个条件（= 什么时候回来做）。" Need decide. Since no consumers, generator 16 days not run, state gitignored. Strictly now: low/no business value. But tests are cheap and protect future. Is it worth? We need maybe answer: 不值得为了今天真实产物红而做 (c) 或清理；但值得做一条低成本的“未来防假绿”负例测试吗？ If "改完那个数一个都不变" and no consumers, maybe no immediate need. However if autonomous maintenance, tests for future. Need weigh. They ask "这条收紧值不值得做？" Could say：若限定为“本轮为真实产物补判据/追红”，不值得；若限定为“在测试层把现有合成路径的隐性非空断言显式化并加一个负例”，成本极小，值得，因为它是未来生成器重启时才付费的保险。 But if no consumers and no code path currently, even test may rot. But tests don't affect T. Need align with Q1. Maybe final recommendation: 做 (b) 的最小版：只在 tests 中加一个边界负例/或收紧 helper，不动真实产物判据，不追 c 的红。不把真实产物 None/"" 当 bug 关记录。回来做完整收紧的条件：生成器重启/真实产物被消费/纳入回测或 resume 决策/准备关闭 #206/要把 ㈠㈡ 作为发布闸。 Then require values nonempty and consistency.

Need maybe propose concrete shape for Q1:
- Define predicate:
  ```
  def require_nonempty(rec, key, typ=str):
      assert key in rec
      v = rec[key]
      assert v is not None
      assert isinstance(v, typ)
      if typ is str: assert v.strip()
      if typ is int: assert v >= 0
  ```
  For audit key union: all records? If some records are pre-schema legacy? Need specification §4.8 says all? If all records must have trial_index and prompt_summary, then all records nonempty. But actual 11 records old from 2026-09-12; after fix, new records? Need migration? If audit JSONL is append-only historical, "键并集" across all records is weird: if at least one record has key, union contains key. But ㈠ says all records key union contains keys. Actually "全部记录的键并集含 trial_index 且含 prompt_summary" means union over records. If any record has key, true. But actual has false. Yet if future new record has key, union true even old records missing. Is that intended? Need maybe point out: union is itself a weak existential. Should be per-record or per new-schema record. This is important! The ㈠ as written "全部记录的键并集" is not "all records contain"; it's "some record contains". That is an even bigger shape hole. User D focuses empty string for ㈠? Wait ㈠: 产物面: `generation_audit.jsonl` 全部记录的键并集含 trial_index 且含 prompt_summary ⇒ expected True. If key exists with empty string in any record, union true. But actual false. The stronger should be every record (or every record since schema) contains non-empty values. So Q1 should mention this. They ask "含键" can be satisfied by empty string. Also "键并集" can be satisfied by one record. Need include. Good catch. We should flag: before arguing non-empty, fix quantifier. ㈠ should be per-record (or per schema-version) not union. If legacy records lack keys, don't union them into compliance; either filter by schema/version/after cutover or assert migration/backfill, but cannot let one good record mask 10 bad ones. This is likely key answer. Q1 maybe recommend: 收紧第一层是“判据的量化形状”：从 `∃ record? union` to `∀ required record` + nonempty + consistency. Then test.

Need consider ㈡: state file existence and contains current round/candidates/attempts. If file exists with keys but values None? Need per key non-null and domain. If `last_trial_index` None means no run; maybe not a violation if explicit. For "当前轮/候选/尝试总数" if round=0 maybe valid? Need define. `total_attempts=0`, `candidates=[]` maybe legal before run. But D says state has `last_trial_index None`, `prompt_summary ""`; ㈡ today's true maybe because current round/candidates/attempts exist? Need not conflate. If no run, `round=0`, `candidates=0` could be valid. Empty string for prompt_summary might be legal if no prompt? But if it represents latest trial and last_trial_index None, prompt_summary should not be empty? Need state machine. The "空满足" problem is not that empty is always bad, but that the assertion cannot distinguish "no run" from "run produced empty". Need require an explicit status/provenance. If no run, either skip or assert status=`not_started`; if run, then nonempty fields. This is Q1(c) idea. Good.

Need maybe answer Q1 ranking with nuance:
- 1st: **(b)+predicate收紧**：在测试/校验器层把“存在性”改成“语义存在性”：required key present + non-None + type +非空（字符串 strip） + per-record quantifier; add negative fixtures. This is autonomous, no real backtest, no T.
- 2nd: **(d)** as companion: sync ledger/doc wording to actual predicate. Not alone. If ledger is spec, must update to non-empty/per-record/stateful. It prevents next reader from reintroducing old shape. But if code/test not changed, no enforcement.
- 3rd: **(c) with state-aware yellow/red**: For real artifact, add a non-vacuous diagnostic that distinguishes "未运行" from "已运行但空". Today should be yellow/skip, not red, because true state is no run. If you make it red, it's an environment alarm, not a spec violation. But if the ledger's criterion is "artifact must prove audit fields landed", then red today is honest and may be acceptable only if #206 remains open/blocking. But no consumer, so avoid hard red now.
- 4th: **(a)** as fallback only until consumer/run. It leaves known class hole but low current risk.

Or rank b > d > c > a. Need maybe include "a only if explicitly time-boxed; not because no洞". Q asks "请排序并说明理由（也可否掉全部、给我第五种）". We can give fifth: "第五种：分层收紧 + 状态机" = Q1: (b) 执行层 + (d) 规范同步 + (c) 状态感知报告, but no raw red. Actually fifth could be "把 ㈠/㈡ 改成按记录/按生命周期断言：audit 新记录 ∀ nonempty/consistent；state 用显式 status 区分未跑/跑过；测试加负例". That's combination. We can present as fifth if they want. Maybe answer: 我否掉单纯四选一；推荐第五种：**执行层按生命周期收紧，测试层喂靶，规范层同步，真实产物只做状态感知诊断**。 Rank among four: b > d > c > a. But if fifth allowed, say fifth is preferred.

Need Q2 detailed. Let's think.

"值与该记录一致" half: For audit record, `trial_index` should match record's corresponding trial; `prompt_summary` should match prompt used for that trial. How to test without real backtest? Use synthetic samples and dependency injection. Shape lock can't replace. Need specify what shape lock proves:
- It proves caller/callee names and dataflow exists at source level, maybe catches missing assignment.
- It does not prove:
  - correct record identity (candidate/trial) mapping;
  - values not transformed/truncated/cleared before serialization;
  - finalization and audit write happen for same trial;
  - resume path doesn't reuse stale `trial_index`;
  - prompt_summary corresponds to actual prompt, not placeholder;
  - ordering/offset if multiple records.
Missing half is "运行时语义等价/数据流一致性". Substitute:
1. **Synthetic end-to-end with fake backtest**: monkeypatch/stub `backtest_generated` (or lower-level brokered function) to return sentinel object with `trial_index=4002`, prompt sentinel "PROMPT_SENTINEL"; run generator pipeline on tmp_path with T-safe fake; assert audit line has sentinel exactly and state top-level matches. This tests value consistency without real T.
2. **Pure writer/validator unit**: If pipeline not injectable, extract pure function `finalize_audit_record(backtest_result, prompt, candidate) -> dict` and test sentinel propagation. But production refactor may be beyond autonomous? Tests only maybe use existing functions with monkeypatch. Need not change production? If code not injectable, can still call `_finalize` with synthetic object? They mention `backtest_generated` -> `_finalize` -> generator copies into `rec`. We can construct object as if returned, call `_finalize`, assert. That doesn't run real backtest. If `_finalize` is internal but importable. Good.
3. **Invariant/property tests**: Unique trial_index per trial; monotonic; `trial_index` matches state `last_trial_index`; audit prompt_summary equals record prompt_summary or hash; if prompt_summary empty then status not success. Use sentinels. 
4. **Negative fixtures**: missing, None, "", wrong type, stale mismatch (audit trial_index != finalize result) must fail validator.

Shape lock can be a supplemental cheap guard, not replacement. If they must not touch production, they can write synthetic tests against current pipeline with monkeypatch; if impossible, shape lock only documents inability.

Need Q3: full repo census. Yes. But maybe "class" is "existence predicates lacking non-vacuity/quantifier/lifecycle". Need define口径:
- Search space: tests assertions, validators, docs/ledger criteria, runtime checks.
- Candidate pattern: `in`, `keys`, `hasattr`, `exists`, `存在`, `含`, `not None`, `.get(...)` truthiness, `assert x`.
- For each candidate, ask 6 questions:
  1. required or optional? (schema)
  2. at which lifecycle state? (pre-run, in-progress, success, failure, legacy)
  3. who is consumer? (decision path vs display)
  4. what are invalid vacuous values? (None, "", [], {}, 0, -1, NaN, sentinel)
  5. is empty a legal state? If yes, what explicit discriminator marks it?
  6. quantifier: ∃ vs ∀ (union vs per-record; any vs all).
- Rule: For required at state S, acceptance = present ∧ type ∧ domain ∧ (if applicable) consistency with source record; for optional, acceptance = absent allowed only if state permits ∧ if present then type/domain. Do not use whitelist of known good values; use negative domain and state machine. E.g., don't assert `prompt_summary in {"foo","bar"}`; assert if status=success then `isinstance(str) and strip()!=""; if status=not_started then absent/"" allowed only with `last_trial_index is None`.
- Prioritize: P0 decision paths/T counter/DSR/audit/resume; P1 external schema; P2 display/logs. 
- Output artifact: table with "判据, 量化, 生命周期, 空值合法性, 现有负例, 收紧动作". Add negative fixtures to class winners.
- Avoid conflating "合法可选键" with holes: optional keys should not be forced present. Only enforce conditional: if present then valid; if absent then state must explain. If empty is legal, require explicit state marker, not just empty.

Need answer final part: worth doing? Need formulate conditional. "在改完那个数一个都不变" = no metrics change. If no consumers and no run, full tightening maybe not worth immediate. But there is a known class hole; if cost is only tests and no T, a small negative fixture is worth? Hmm they ask "这条收紧值不值得做？若答案是否，请给出它变成值得做的那个条件". They may expect "不值得现在做 c; 值得做 b? But if no consumer, maybe not worth any? Let's reason.

They are maintaining ledger #206. The item is about audit record not implementing design §4.8. They fixed code and tests. Real artifacts still old. Test first run passes. They found the criteria can be empty-satisfied. The question: should tighten? If no consumers, generator 16 days not run, state gitignored. Changing tests won't affect numbers. Is it overengineering? There is no immediate false decision induced by current real artifact? Wait ㈡ today is false positive (empty satisfied True). If ledger closure uses ㈡, could close #206 falsely? But ㈠ false (missing keys), so overall #206 not closed. If future generator runs, it may write empty prompt_summary and ㈠ with union could pass? If it writes key with empty string, ㈠ true; ㈡ maybe true; #206 could be closed despite spec not met. So future risk when generator runs. Now no consumer. The cost of adding negative test is low. Since boundary allows tests, I'd say yes, do minimal b now, not c. It prevents future false green at near-zero cost. But user worries overengineering. We can say: 如果“收紧”指改真实产物判据/追红/全仓普查，暂时不值得；如果指在测试层加一个负例并同步账本措辞，值得，因为它是对未来唯一付费时点的保险，成本低且不触发 T。 If they want binary, answer: 值得做最小版；不值得做完整版。 The condition it becomes worth doing full: generator rerun scheduled or artifact consumed by ledger closure/decision; then must do state-aware real artifact and value consistency.

Need maybe mention actual 11 audit records from 2026-09-12: If design §4.8 applies to new records after fix, old records cannot be expected to have keys. ㈠ "all records key union" is wrong; should define cutover. Either backfill old records or assert only records after commit/schema version. Don't force historical records if schema changed. But if design requires all audit records, then migration/backfill needed. Need include.

Need perhaps suggest concrete code/test changes:
- In test file:
  ```
  @pytest.mark.parametrize("bad", [None, "", "   ", []])
  def test_audit_required_fields_reject_vacuous(tmp_path, bad):
      rec = make_record(prompt_summary=bad)
      with pytest.raises(AssertionError, match="prompt_summary"):
          validate_audit_record(rec)
  ```
  and missing key.
  For state:
  ```
  state = {"last_trial_index": None, "prompt_summary": ""}
  # if no run: validate_state(state, lifecycle="not_started") should pass only if status=="not_started"
  # if lifecycle="after_run": must fail
  ```
- Real artifact diagnostic:
  ```
  if audit records:
      assert all(validate_record(r) for r in records if r.get("schema") >= ...)
  if state.last_trial_index is None:
      assert state.status in {"not_started"} and state.prompt_summary == ""  # explicit
  else:
      assert state.prompt_summary.strip()
  ```
  But don't make it red today as spec violation if no run; maybe report yellow.

Need answer Q2 "值与该记录一致" maybe "该记录" means audit record's `trial_index` and `prompt_summary` values consistent with actual generation record. Need define "该记录" as corresponding state entry? The audit record itself is the record. The consistency likely between audit jsonl and state file? They mention "值与该记录一致" from F: "含非空键、且值与该记录一致". Could mean key value agrees with record (e.g., no truncation). Maybe "值与记录一致" means `prompt_summary` in state matches audit? Need parse. They ask Q2: "「值与该记录一致」那半，怎么在⛔不跑真回测的前提下测？ 我想到的是「源码形状锁」（断言调用链：`backtest_generated` 产出 `trial_index` → `_finalize` 抬到顶层 → 生成器抄进 `rec`）。 ⚠ 请判断：形状锁能不能替代值一致性？若不能，缺的那半是什么、该用什么代替？"

So consistency likely between `backtest_generated` output and audit record. Need answer.

Need maybe mention source shape lock can be bypassed by variable shadowing, stale state, duplicate `trial_index`, off-by-one, serialization default. It doesn't execute. Use sentinel. Need say if pipeline not testable, extract pure function or use monkeypatch; if neither, shape lock is a "weaker tripwire", not substitute. If production code must not change, you can still monkeypatch `backtest_generated` in test to avoid T. If it's imported directly, use `monkeypatch.setattr(module, "backtest_generated", fake)`. That doesn't touch production and doesn't run real backtest. Then invoke generator. Need ensure no global T increment: fake must not call real. Also maybe patch lower-level `_finalize`? No, to test dataflow. If calling generator triggers other real side effects, use tmp_path and disable.

Need maybe discuss T: 真回测会给全局 DSR 试验计数器 T +1，测试里只能用源码形状/合成样本。 Monkeypatching is synthetic. Need mention no real backtest. If generator calls real `backtest_generated` unpatched, don't run. Use sentinel fake.

Need Q3: Should do full repo census? We can say yes as class, but maybe not immediate full fix. Do a targeted census now: search for "键并集/含键/存在" in ledger/tests/validators. Full repo if time because class is known. But "值得全仓普查" maybe yes if you have automatable pattern and triage. Need caution: not every key existence is a bug; optional keys legit. Use口径 as above. The user says "我吃过「收紧要减掉已知坏值、⛔ 不要白名单已知好形状」的亏". We should explicitly honor: Don't define good values by whitelist. Define bad/vacuous set and required state. For fields where empty legal, don't call it bad; instead require explicit discriminator. But "不要白名单已知好形状" means don't say only these values are valid. We can say use negative边界 and invariant, not whitelist. For optional keys, don't require presence; conditional.

Need maybe propose a "普查口径" wording:
> 对每个“存在/含键”判据，问：在状态 S 下，字段 F 是 required/optional？若 required：断言 `F in obj and not is_vacuous(obj[F]) and type/domain_ok`；若 optional：断言 `F not in obj or type/domain_ok`，且若 `F` 缺失/为空会改变语义，则必须有 `status/reason` 区分。量化从 union/any 改为按 schema/生命周期过滤后的 all。对每个 required 字段至少一个负例：缺键、None、空串、空集合、错类型、哨兵值（若域内可能）。

"收紧要减掉已知坏值" maybe they mean use blacklist? "减掉已知坏值" = remove known bad values? Hmm. Maybe they want not whitelist. We can phrase: 用“拒绝空/哨兵/类型不符”的负向域，而不是枚举合法好值。对确实合法的空态，不把空当坏，而要求状态字段自报。 That avoids both.

Need maybe mention "审计记录键并集" issue: The union over all records is existential, not universal. The correct predicate if all records must implement §4.8:
```
required = [r for r in records if r.get("schema",0) >= CUTOVER]
assert all("trial_index" in r and nonempty_int(r["trial_index"]) for r in required)
assert all("prompt_summary" in r and nonempty_str(r["prompt_summary"]) for r in required)
```
If old records lack schema, either exclude pre-cutover or require migration. Don't use union. This is important to Q1.

Need maybe answer Q1 "排序" explicitly:
- Preferred fifth: 分层收紧：
  1) 判据形状层：改 `含键` → `按状态/按记录非空+类型+一致性`，改 `键并集` → `过滤后 all`。
  2) 测试层：加喂靶负例 (b)，对缺失/None/空串/错类型/错配都断言红。
  3) 规范层：同步账本/文档措辞 (d)，防止旧口径复辟。
  4) 真实产物层：只加状态感知诊断 (c)，今天显示为“未运行/黄”，不要硬红；等运行后再转红。
- If forced to rank four: b > d > c > a. Maybe include "c before d?": c may introduce false red; d alone no enforcement. I'd rank b > d > c > a. But maybe d should be last because text-only creates false confidence. Hmm. Let's think: If you do b but not d, ledger still says "含键", but tests enforce nonempty. That's okay but doc mismatch. d is cheap and prevents future; but alone is weak. c is risky now but more enforcement. Ranking: b (executable non-vacuity) > d (sync spec) > c (state-aware real artifact; only yellow now) > a (do nothing). Or b > c > d > a. Which is better? Q1 asks "收紧该落在哪一层？" Maybe answer "落在判据实现/测试层，不落在真实产物层". So b highest. d is supporting. c is not the primary because real artifact red is not bug. a last. I can state "四选一排序：b > d > c > a；但推荐第五种 b+d+(状态感知c)".

Need Q2 answer maybe "形状锁不能替代值一致性". Need elaborate missing half:
- 值一致性 = 同一试验在下游所有表示中的身份/内容一致。 Shape lock only proves "有赋值语句"，不证明 "赋的是同一试次的值"。
- Missing: identity binding, lifecycle, serialization fidelity, negative cases.
- Substitute: sentinel synthetic E2E + pure adapter + property/invariant. Example:
  ```
  SENTINEL = 4002
  monkeypatch.setattr(mod, "backtest_generated", lambda *a, **k: {"trial_index": SENTINEL, "prompt_summary": "P_SENT"})
  run_generator(tmp_path, ...)
  rec = last_audit_line(tmp_path)
  assert rec["trial_index"] == SENTINEL
  assert rec["prompt_summary"] == "P_SENT"
  ```
  plus mismatch fixture: if `_finalize` returns 4003 but rec trial_index 4002, validator must fail. To test validator, feed synthetic mismatched pair.
- If cannot inject, use AST shape lock as supplement, but mark gap: cannot claim value consistency. Maybe "source shape lock" can be used as a pre-test to fail if call chain deleted; not sufficient for acceptance.

Need Q3 "是不是一类？该不该全仓普查？" Answer: Yes, it's a class: "存在性/真值性断言可被空值/哨兵/量词漏洞满足". Do census. But not "全仓迷信"; scope by decision paths. Provide口径. Need maybe mention "合法可选键" handling:
- For optional, don't assert presence. Assert conditional validity. If absence is a legitimate state, require explicit state marker. If both absence and empty mean "unknown/not run/success", then it's hole. If absence is allowed by schema, no hole.
- Use state machine, not whitelist. Example: `last_trial_index` can be None only if `status == "not_started"` and `round == 0`; if `status == "success"`, must be int >=0. `prompt_summary` can be empty only if `last_trial_index is None`; if last_trial_index not None, nonempty. This doesn't judge optional keys as holes.

Need maybe mention "全仓普查" can be automated:
- grep patterns:
  - `" in .*keys|keys\(\).*assert|hasattr|exists|存在|含键|not None|\.get\(`
  - tests with `assert .* in`
  - validators with `required = [...]`
- classify table.
- Add fixtures.

Need maybe answer final "值不值得做" with condition:
- If "改完那个数一个都不变" strictly means no consumer and no run, then full tightening (c/全仓普查/追真产物红) is not worth now. Minimal b+d? Is that "改完数一个都不变" too. I need decide binary. The user likely asks "在改完那个数一个都不变的情况下，这条收紧值不值得做？" They worry overengineering. Maybe answer: "不值得为它做 c/全仓/追红；值得做 b 的最小负例，如果成本低于约半小时。若你必须二选一，我建议做 b，不做 c。理由：这不是改数，是改未来判据；无消费者时当下收益为零，但未来生成器一跑，假绿会直接污染 #206 的关闭证据。负例测试成本极低且不触发 T。"
- Condition to return for full: 
  1) generator rerun scheduled or actually runs; 
  2) `generation_state.json` / audit becomes consumer of ledger closure or resume/DSR decisions; 
  3) #206 要关闭 or 要作为 release gate; 
  4) a false green would change decision/T/DSR. 
  At that point do state-aware real artifact + value consistency + maybe migration/backfill.
- Could also say if no one will run generator for 16 more days and #206 can stay open, defer. But since you're autonomous and tests cheap, do minimal.

Need maybe mention actual C: `generation_state.json` has `last_trial_index None`, `prompt_summary ""`; if no run, that's honest. Do not interpret as bug. The bug is the判据 can't tell honest no-run from bad empty. So fix is explicit status. The real artifact today should be "未运行" not "假绿" if判据 state-aware. But current ㈡ is "存在且含三键" maybe true regardless; if no run and keys exist, is that false green? If ㈡ only requires state file schema, not run, then not false. But D says ㈡ today空满足 True. Need maybe say: 若 ㈡ 的本意只是“状态文件 schema 存在”，今天 True 没问题；假绿发生在它被拿来证明“审计字段已实现/已落地”时。 Need clarify. The ledger #206 is audit record not implementing §4.8. ㈡ state file maybe current round/candidates/attempts. It doesn't require last_trial_index/prompt_summary. D says ㈡ empty satisfied by None/""? But ㈡ doesn't include those keys. Maybe ㈡ includes "当前轮/候选/尝试总数" where values could be? Maybe `round` None? C says `round / total_attempts / candidates / pending / derived_from / schema / updated_at`; values not printed. D says state 现在的值恰好就是 None / "" ⇒ ㈡今天是空满足 True. Maybe those are `last_trial_index` and `prompt_summary`, not ㈡'s three keys. There is possible confusion. We should avoid asserting ㈡ false green unless it uses these. Maybe phrase: "对㈠，空串/None/并集都是洞；对㈡，如果被判据覆盖到 `last_trial_index`/`prompt_summary`，则空满足；如果㈡只要求 round/candidates/total_attempts 且它们可为0，那是合法初始态，不该当洞。" This nuance is important. But user expects answer. Let's include.

Need maybe propose "第五种" explicitly:
> 第五种（推荐）：把判据改成状态机断言：
> - audit: `∀ r in records_after_schema_cutover: r.trial_index is int >=0 and r.prompt_summary is nonempty str and r.trial_index matches state.last_trial_index?` Wait per record prompt_summary may be arbitrary; match with source.
> - state: `phase == not_started ⇒ last_trial_index is None ∧ prompt_summary == ""`; `phase == running/success ⇒ last_trial_index is int ∧ prompt_summary nonempty`; `round/candidates/total_attempts` type/domain.
> - tests: negative fixtures for each transition.
> - real artifact: diagnostics only.

Need maybe mention "键并集" should be "过滤后的 every record". Example:
```
records = [json.loads(l) for l in audit]
new = [r for r in records if r.get("schema") == "v2"]  # not whitelist good shapes? This is schema cutover, not good shape.
assert new
assert all(required_nonempty(r) for r in new)
```
But using schema version to filter might be whitelist? It's lifecycle/cutover, okay. If no schema version, use timestamp after commit? That's brittle. Better: every record must either be legacy with explicit `legacy=True` and excluded by documented migration, or comply. Don't use union. Need maybe say "旧记录不能靠并集洗白；要么回填，要么显式排除并记录".

Need maybe address pre-commit: tests not in guard list. Since tests not in list, adding tests won't trigger write面闸. But if you want new闸, maybe add to pre-commit? Boundary says `.githooks/pre-commit` 是另一个机制文件，本测试不在清单。 Can we modify pre-commit? They say authorization: 补测试、建新闸 = 可自主执行; ⛔ 不可改权限/解冻. Is pre-commit a mechanism file? They said "⚠ 而 `.githooks/pre-commit` 的守卫清单是另一个机制文件，⚠ 本测试不在那份清单里". They may not be allowed to modify? "站得住的授权面：补测试、建新闸 = 可自主执行" Maybe can build new gate, but pre-commit is another mechanism file. Need be cautious: recommend not touch pre-commit unless authorized; tests alone can be run by CI/manual. If building new gate, separate hook or test marker? But not central. We can mention: 不要为了这个动 pre-commit；把负例放 tests。若以后要成为写面闸，再单独授权。

Need maybe answer "Q1 排序" with table. Let's design final response.

Potential final structure:

- 开头: 先给结论：不要动真实产物硬红；收紧落在“判据/验证器 + 测试”层；推荐第五种。
- Q1:
  - 关键先修：㈠ 的“键并集”是 ∃，应改 ∀；㈡ 要状态机。
  - 四种排序：b > d > c > a；推荐 b+d+状态感知c。
  - Justification:
    - b: executable non-vacuity, no T, autonomous.
    - d: sync text, supporting only.
    - c: real artifact red today is environment/no-run, not spec violation; make yellow/skip unless consumer.
    - a: only temporary.
  - Concrete predicate shape.
- Q2:
  - 形状锁不能替代值一致性。
  - Missing half: identity binding, runtime propagation, serialization fidelity, negative mismatch.
  - Use sentinel synthetic E2E / monkeypatch fake backtest / pure validator; property tests. Shape lock as tripwire.
- Q3:
  - Yes class. Full repo census yes, but triage/ prioritize.
  - 口径: required/optional, lifecycle, quantifier, vacuous domain, state discriminator, consistency. Negative fixtures. Don't whitelist good shapes; for optional don't require presence.
  - Example table maybe.
- 值不值得:
  - Full version not worth now; minimal b+d worth if cheap. If binary: do b, not c/full census. Condition to return: generator rerun/consumed/#206 closure/release gate/false green affects decision/T.
- Maybe final "我建议的下一步" list.

Need ensure answer doesn't trigger actual backtest. Mention monkeypatch fake. No tool use.

Need maybe include "T" specifically: "所有测试用 fake/合成样本；若无法阻止真 `backtest_generated`，就不跑该测试，不要把它标成 integration。"

Need maybe mention "14 passed / 0.77s" first run: Since test first executed, it passed but real artifacts not matching ㈠. How can test pass if ㈠ expected true? Maybe test only checks synthetic? Or real artifact test maybe skipped? Actually B says test file 14 passed. C real audit lacks keys. D says ㈠ expected True but actual False. If test file included ㈠ check real artifact, it would fail. But it passed. So test file likely doesn't assert real artifacts? Or it uses synthetic tmp_path. User says ㈠/㈡ no喂靶; synthetic path hidden. Real artifacts not tested. So the test file passing is not evidence real products satisfy. This is important: first run passes because it only tests synthetic path. Need mention: 14 passed doesn't close #206; it proves code in synthetic path. Real artifacts remain old/no run. Don't let first-run green mislead. The real artifact ㈠ false means either old records missing or generator not run. Since generator 16 days not run, expected. So c today red would be "artifact stale/no run", not "fix didn't work". Good.

Need maybe mention "generation_state.json is gitignored" so tests in repo should not depend on it. Real artifact diagnostics should be separate from unit tests; don't add test that fails due to ignored runtime file. Good point. In Q1 c: don't put real artifact assertion into `tests/` as hard fail; use separate diagnostic script/ledger check. Because state gitignored and environment-specific. Unit tests should use tmp_path. If you do, it will red for no run. So c is not unit test layer; it's production observability/ledger check. Good.

Need maybe mention "audit JSONL 11 records all on 2026-09-12" old schema. If design §4.8 new, old records cannot be retroactively required unless migration. So ㈠ with all records union is malformed: it either red today due old records or if one new record writes keys, union turns true while old remain noncompliant. Correct: per-record for records after cutover, or backfill/migrate. This is strong.

Need maybe answer "空满足洞" with "空满足是判据形状问题，不是数据问题". The fix should be in predicate. Good.

Let's craft final in Chinese, concise but detailed. Desired oververbosity 5, but user expects thorough. We can use headings.

Need ensure "分别回答 Q1 Q2 Q3" explicitly.

Let's draft.

Potential final:

```
结论先行：不要把今天真实产物 None/"" 当 bug 追红；要把判据从“存在”改成“状态感知的非空+类型+一致性”。推荐第五种：b+d+c(黄).
```

Q1:
- 先纠正 ㈠: 键并集 = ∃，应 ∀. 旧记录要么迁移要么按 schema cutover 过滤。否则一个未来好记录就能洗白 11 条旧记录。
- ㈡: 如果只含 round/candidates/total_attempts，0/[] 可能是合法初始态；假绿是当用 None/"" 代替状态。需显式 status/lifecycle.
- 排序:
  1. b (must) — negative fixtures; e.g., missing, None, "", "   ", wrong type. This proves non-vacuity. If current判据仍宽松，测试会红，然后收紧 helper/assertion.
  2. d (support) — update ledger/doc to non-empty/per-record/state-aware.
  3. c (state-aware real artifact) — not hard red today; yellow/skip if last_trial_index None. If no run, report no-run. If run and empty, red.
  4. a — only temporary.
- If forced four: b > d > c > a.
- Fifth recommended: b + d + state-aware c; no hard red.
- Maybe code predicate snippet.

Q2:
- 形状锁不能替代。
- Missing: runtime identity/content binding.
- Use sentinel fake E2E:
  ```
  fake_backtest returns {"trial_index": 4002, "prompt_summary": "PROMPT_SENT"}
  monkeypatch...
  run generator tmp_path
  assert audit rec["trial_index"] == 4002
  assert audit rec["prompt_summary"] == "PROMPT_SENT"
  ```
- Negative mismatch fixture.
- Shape lock only supplementary tripwire.

Q3:
- Yes class: "存在性/真值性判据可被空值、哨兵、量词漏洞满足".
- Do census, but prioritize decision paths.口径:
  - required vs optional
  - lifecycle state
  - quantifier ∃/∀
  - vacuous set (None, "", [], {}, sentinel, wrong type)
  - if empty legal, explicit status
  - consistency where value derived.
- Avoid whitelist good shapes; use negative domain and state machine. Optional keys not holes unless absence/empty indistinguishable from required state.
- Example: `last_trial_index` None only if status not_started; prompt_summary empty same. If running/success, nonempty.

Final worth:
- Full tightening not worth now. Minimal b+d worth if cheap. If binary: do minimal b; defer c/full census.
- Condition to return: generator actually runs / artifact consumed / #206 closure / release gate / false green can affect DSR/T/decision. Then do state-aware real artifact and value consistency.

Need maybe mention "改完那个数一个都不变" phrase. 
```
在“一个数都不变”下，完整收紧的当下收益≈0；它的价值是保险。保险值不值取决于未来触发概率×后果。生成器 16 天没跑但会再跑，后果是 #206 假关闭/错误 resume，成本低则买。若成本高，回来条件...
```
Maybe answer yes/no: "若最小 b 成本低，值得；若你问 c/全仓，否。" Good.

Need maybe include "不要动 pre-commit". Not necessary but can mention: "测试放 tests/，不要改 pre-commit；真实产物诊断另放 ledger check."

Need ensure no "真回测" suggestion. We propose monkeypatch, synthetic. Good.

Need maybe mention "T" in Q2: "fake_backtest 不得调用真实 backtest_generated；若模块直接调用，monkeypatch 到模块名，断言 fake 被调用。"

Need maybe mention "audit prompt_summary" may be truncated? If design allows truncation, nonempty but truncated still consistent? The issue is "被截成空串". So require nonempty and maybe compare hash/full? If summary is intentionally truncated, consistency should be with truncation spec. Use `prompt_summary == summarize(prompt)` not full prompt. If summary is allowed empty only in no-prompt state. Good.

Need maybe mention "值与该记录一致" could be tested by injecting prompt sentinel and asserting summary derived from it. If prompt_summary is a summary, not exact, test with known summarizer: `assert rec["prompt_summary"] == summarize(prompt_sent)`. If no summarizer, at least nonempty and trial_index match. This is important. Add.

Need maybe mention "schema version" as not whitelist good shapes. If filtering old records by cutover, record schema/version is lifecycle, not good shape. Good.

Let's write final with headings and bullets. Need be direct, not too long but thorough. Desired oververbosity 5; maybe ~2000-3000 Chinese chars. We can go a bit longer due complexity. Ensure Q1/Q2/Q3 clearly answered.

Let's produce final.
