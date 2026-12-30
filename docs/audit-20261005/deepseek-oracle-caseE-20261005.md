# DeepSeek 咨询（2026-10-05）：oracle 干净对照用例的**判据形状**

> ⚠ 提问**已抽象化**：⛔ 不含内部路径 / id / 因子名 / 凭据 / 用户数据；
> 只含**闸门链形状 + 用例形状 + 期望值**。

## 我的提问（全文）

> 我在给一条「生成式因子流水线的**前视（look-ahead）闸门链**」写一道**离线 oracle 检查**（只读、不接生产、不改任何运行期行为）。
> 
> ## 被检查的闸门链（顺序固定，先来先拒）
> 1. `schema`（代码非空、含 `def compute`）
> 2. 静态 AST 扫描 A（禁用调用 / 禁用属性）
> 3. 静态 AST 扫描 B（**字面量**负位移 / `bfill` / 逆序）—— ⚠ 已知盲区：由**变量**承载的负位移它看不见
> 4. 沙箱真跑一遍（拿到因子值向量 fv）
> 5. 输出契约校验
> 6. **动态未来函数检查**：把 df 中 `t >= t0` 的行按列加噪后**重跑一次**，要求两次的 fv 在 `t < t0` 的行上**逐位相等**；不等则拒（stage = `future_function`）
> 7. **新颖性闸**：与一组「既有因子」算 `|spearman|`；`>= 0.95` 拒（stage = `novelty_duplicate`），`>= 0.80` 进灰区
> 8. 通过则进回测
> 
> ## 我写的 5 条用例（期望 = 它被拒在【哪一关】，断言是 stage 字符串**逐字相等**）
> | id | 代码形状 | 期望 |
> |---|---|---|
> | A | 字面量 `shift(-1)` | `future_static`（第 3 关） |
> | B | `k = -1; shift(k)`（静态盲区） | `future_function`（第 6 关） |
> | C | `.bfill()` | `future_static`（第 3 关） |
> | D | **全样本** mean/std 标准化（静态盲区） | `future_function`（第 6 关） |
> | E | **干净对照**：`close/close.shift(20) - 1`（纯因果） | **穿过全部未来闸** |
> 
> ## 我的疑点
> 用例 E 的公式，**恰好等于**「既有因子」集合里某个因子的公式（只是参数不同）。
> 我实测它俩的 `|spearman|` **可能**落进 `[0.80, 0.95)`，甚至可能 `>= 0.95`。
> 若 E 在第 7 关（`novelty_duplicate`）被拒 ⇒ ⭐ 我的 oracle 会**因为与「前视」无关的理由而变红**。
> 
> ## 我想到的两种修法
> - **(甲)** E 的期望改成「`got ∉ {未来闸的那些 stage}`」。
>   ⚠ 我自己看出一个洞：若 E 在第 1 关就被拒（例如我的代码模板写坏了），
>   `got = 'schema' ∉ 未来闸集合` ⇒ **空满足、假绿**。
> - **(乙)** E 的期望改成「`got ∈ {CLEARED, novelty_duplicate}`」
>   —— 即「它确实**穿过了第 6 关**」，理由是第 7 关在第 6 关**之后**。
> 
> ## 请裁决
> 1. (甲) 和 (乙) 哪个对？还是有**第三种**形状？
> 2. (乙) 依赖「闸门顺序」，而那是**我对实现的观察**。⚠ 如果哪天有人调换了顺序，
>    (乙) 会不会**静默失效**？该不该额外加一条「顺序自证」的断言？
> 3. 更一般地：**「对照用例必须穿过被测闸门」**这类断言，正确的判据形状是什么？
>    请给我一个**不依赖顺序**的形状（如果存在的话）。
> 4. ⚠ 我是否应该**换掉 E 的公式**（换成一个与既有因子不会撞的纯因果式子），
>    而不是去改期望？这样是不是更稳？请说清**两者失效模式的差别**。

### 结论（`content`）

结论先说：

- **(甲) 不要用。** 它是负断言，天然会空满足；`schema`、模板坏、未来闸没执行，都可能绿。
- **(乙) 比甲对，但只是“当前顺序 + stage=首个拒绝”下的黑盒妥协。** 如果 `future_function` 确实在 `novelty` 之前，那 `novelty_duplicate` 说明它穿过了第 6 关。但它依赖顺序，长期不稳。
- **更好的第三种形状：把第 7 关隔离掉，然后断言 E 真正通过未来闸。** 最理想是断言 trace/event：`future_function` 被评估且 pass。退而求其次：在 novelty fixture 被固定/清空后断言 `stage == "CLEARED"`。如果只能黑盒拿最终 stage，则乙 + 顺序自证作为临时方案。
- **E 的公式最好换掉，或至少让 oracle 控制 novelty 的既有因子集合。** 让“干净对照”去撞 novelty，是测试设计上的混杂变量。

---

## 1. (甲) vs (乙)

**(甲)**  
```python
assert got not in FUTURE_STAGES
```
问题你说得对：如果 `got == "schema"`，它也满足。它只证明“没有被未来闸拒”，不证明“穿过了未来闸”。更一般地说，负断言不能证明被测闸门执行过、且 pass 过。

**(乙)**  
```python
assert got in {"CLEARED", "novelty_duplicate"}
```
在以下契约成立时是对的：

1. `stage` 是“第一个拒绝点”；
2. 闸门顺序确实是 `future_function` 在 `novelty` 之前；
3. `novelty_duplicate` 只在第 7 关发生。

那 `novelty_duplicate` 确实意味着第 1–6 关都过了。  
但它仍然不是理想形状，因为它不是直接断言“第 6 关通过”，而是通过“第 7 关拒绝”反推出“第 6 关通过”。

---

## 2. 乙依赖顺序，会不会静默失效？

会。

如果哪天有人把 `novelty` 提前到 `future_function` 之前，E 可能：

- 先被 novelty 拒；
- `got == "novelty_duplicate"`；
- 你的乙断言仍然通过；
- 但它其实根本没穿过第 6 关。

这就是静默假绿。

所以：**如果采用乙，应该额外加“顺序自证”。**  
最好做成独立 contract test，而不是塞进 E 里面：

白盒版：
```python
assert gates.index("future_function") < gates.index("novelty")
```

黑盒版：
```python
# 构造一个同时会触发 future_function 和 novelty_duplicate 的样本
assert run(sample).stage == "future_function"
```

如果做不到构造双触发样本，至少也要有一个显式的顺序契约断言或注释。否则乙就是脆的。

---

## 3. “对照用例必须穿过被测闸门”的正确判据形状

正确的判据应该断言**事件**，而不是只看最终 stage：

```python
result = run_pipeline(...)
assert result.trace.gates["future_function"].executed
assert result.trace.gates["future_function"].decision == "pass"
```

如果未来函数检查器可以单独调用，更直接：

```python
assert future_function_check(prepared_input) == PASS
```

也就是说，理想形状是：

> 被测闸门 X 被执行了，并且结果是 pass。

而不是：

> 最终 stage 不在某些拒绝集合里。

**只靠最终 stage 字符串，不存在完全不依赖顺序的“穿过中间某关”断言。**  
因为最终 stage 只给你“第一个拒绝点”。一个 late rejection 之所以能证明前面都 pass，完全依赖你知道顺序。

所以：

- 有 trace / pass flag / 可单独调用闸门：可以写出顺序无关的判据。
- 只有最终 stage：只能写出顺序依赖的判据，乙就是这种。

---

## 4. 是否应该换掉 E 的公式？

**应该。** 或者至少应该让 oracle 控制 novelty 闸的既有因子集合。

E 的定位是“干净对照”，用于验证未来函数闸不会误杀纯因果因子。它不应该同时承担 novelty 测试。让它和既有因子撞，会把两个原因混在一起。

更稳的落地方式是：

```python
with novelty_fixture(existing_factors=[]):  # 或固定成与 E 无关的集合
    result = run_pipeline(E_CODE, df=df, t0=t0)

assert result.stage == "CLEARED"
# 或者更强：
assert result.trace.gates["future_function"].passed
```

如果换公式，最好换成与既有因子明显正交的纯因果式子，例如基于测试专有合成列的 shift，而不是继续用 `close/close.shift(N)-1` 这种很容易撞既有动量的形式。

### 两者失效模式差别

**只改期望为乙：**

- 保留 E 与生产既有因子库的耦合；
- 既有因子库更新、阈值调整、灰区策略变化，都可能让 E 的结果漂移；
- 顺序一旦变化，可能静默假绿；
- 测试意图变模糊：到底在测未来闸，还是在容忍 novelty？

**换公式 + 隔离 novelty：**

- 测试单变量化：E 失败就基本能归因到未来闸或契约；
- 可以断言更强：`CLEARED` 或 trace future pass；
- 需要保证新公式确实纯因果、且与测试 fixture 不相关；
- 如果 fixture 不代表生产，就不测真实 novelty 交互——但那应该另写 novelty 专项测试。

---

## 推荐方案

优先级从高到低：

1. **换 E 公式 + oracle 隔离 novelty + 断言 `CLEARED` 或 trace future pass。**
2. 如果流水线支持 trace：断言 `trace.gates["future_function"].passed`。
3. 如果只能黑盒最终 stage，且不能隔离 novelty：用乙，但必须加独立的顺序自证：
   ```python
   assert got in {"CLEARED", "novelty_duplicate"}
   assert gate_order_contract_future_before_novelty()
   ```
4. 不要用甲。

一句话：**乙是当前顺序下的可用妥协；真正正确的是让 E 只测未来闸，并用 trace/pass flag 断言“future_function 已执行且通过”。如果只能看最终 stage，那就必须把顺序契约显式测出来。**

### 推理链（`reasoning_content`）

我们需要回答用户中文问题。需要理解上下文：生成式因子流水线前视闸门链。他们写离线 oracle 检查，只读不接生产。用例 A-E 期望 stage。问题核心：E 干净对照应穿过全部未来闸，但可能与已有因子相关性高被 novelty_duplicate 拒。他们提出甲：E期望 got ∉ future stages，担心 schema 假绿。乙：E期望 got ∈ {CLEARED, novelty_duplicate}，依赖顺序。问裁决：甲乙哪个对？第三形状？顺序自证？一般“对照用例必须穿过被测闸门”断言正确判据，不依赖顺序形状？是否应换 E 公式？失效模式差别。

需要给出明确的建议。应该从测试 oracle 设计角度分析。流水线固定顺序先来先拒，但只输出一个 stage 字符串？需要知道 CLEARED 可能表示通过全部？ 他们提 got ∈ {CLEARED, novelty_duplicate}，即确实穿过第6关。但 stage 字符串只给最终拒绝 stage，无法直接知道是否穿过第6关，除非顺序保证 novelty 在 future 后。如果顺序变，novelty_duplicate 可能在第6之前，则 E 可能没穿第6。因此乙依赖顺序。

甲：got ∉ 未来闸 stage，若 schema 假绿。补充 got 必须不在前置 stage，且必须通过第6？ 但只凭最终 stage 难以判断穿过。如果只输出 stage，要在不依赖顺序下证明穿过第6，需要测试工具提供每关 trace 或布尔 flags，或者选择不会触及其他闸的输入，或用“中性化解” novelty：换公式 / 把 novelty 比较集替换为不会撞的既有因子 / 对 E 使用测试专属既有因子集合（不包含同公式）。这可能是第三种：让 E 的 novelty 不触发，或把 novelty 闸在 oracle 里 mock/stub 掉？但用户说只读、不接生产、不改运行期行为。离线 oracle 可以调用时提供测试 fixture 的既有因子集合？如果闸接受参数？需要看实现。但一般 oracle 可以为测试构造输入数据，比如既有因子库清空或替换，确保 novelty 不拒。这最稳。

需要详细回答四个问题。

让我们先梳理闸门链顺序：
1 schema
2 AST A
3 AST B (literal negative shift/bfill/reverse)
4 sandbox run
5 output contract
6 dynamic future check: perturb rows t>=t0 and rerun, require fv equal for t<t0; otherwise reject stage=future_function
7 novelty: compare with existing factors |spearman|; >=0.95 reject novelty_duplicate, >=0.80 gray
8 pass backtest

用例 A 期望 future_static 第3关。B 静态盲区，动态 future_function 第6。C bfill future_static。D 全样本 mean/std 静态盲区，动态 future_function。E clean causal close/close.shift(20)-1 穿过全部未来闸。但可能 novelty_duplicate。

关键：oracle 断言 stage 字符串逐字相等。若 E 被 novelty 拒，则 got=novelty_duplicate。他们想知道期望如何写。

可能的答案：
1. (乙) 在“当前顺序且只暴露最终 stage”的观察接口下，比 (甲) 更精确，但不够好。因为 (乙) 允许 novelty_duplicate，意味着 E 到了第7关，确实穿过了第6关，前提是顺序固定。若顺序可变，它静默失效：如果 novelty 被提前到 future 前，novelty_duplicate 不再证明穿过了 future。甚至如果 schema 等前置失败也不会在集合中，所以比甲少了空满足。但仍有顺序依赖。第三种形状：不要让 E 撞 novelty。例如 oracle 用专门隔离环境：mock/清空既有因子集合，或选一个已知不会与任何既有因子高相关的公式，或把第7关的阈值/集合在测试 fixture 中可控。若只能黑盒观察最终 stage，无法不依赖顺序地断言“穿过了第6关”；需要测试钩子返回 trace/passed_stages 或至少返回 stages 列表。正确判据：断言 E 的执行轨迹包含“通过 future_function 检查”这一事件，或断言 future_function 的检查函数被调用且返回 pass/未拒绝；而不是仅靠最终 stage 的补集/集合。若接口只给最终 stage，则需构造 E 使 novelty 不会成为首要拒绝原因，从而最终 CLEARED 或至少 stage 不会是 future；但“不会 future”还是不能证明穿过？如果顺序固定，CLEARED 能证明全部通过；如果 novelty 可控，E 应该 CLEARED。最不依赖顺序的是 trace/event flags。

2. 乙依赖顺序。如果顺序调换，静默失效，因为 novelty_duplicate 可能发生在 future 前。应加顺序自证断言吗？可以加，但更一般应避免依赖。顺序自证断言例如：用 A/B/C/D 的拒因来确认 future_static 早于 future_function？但顺序自证会与实现耦合，若顺序变它会红，这可能是想要的，因为 oracle 预期变了。但加顺序自证并不能让 E 的“穿过第6”断言不依赖顺序；它只是把静默失效变成显式失败。更好的做法是暴露 trace 或分阶段单独调用。若非要加，至少加“novelty 在 future 之后”的契约测试（比如构造一个同时会触发 future_function 和 novelty_duplicate 的样例，断言最终 stage 是 future_function），但这很复杂且可能掩盖。顺序自证可作为一种 contract test，不是替代。

3. 一般判据：对照用例必须穿过被测闸门。不依赖顺序的形状：需要 richer observability。断言“在检查点 X 的轨迹中，X 被评估且返回通过/未拒绝” or “rejected_stage is later than X” if order is part of contract。若只能黑盒最终 stage，不存在完全不依赖顺序的“穿过”推断，因为最终 stage 只告诉你第一个失败；一个 late-stage 失败只在其之前所有 stage 通过，而这依赖顺序。因此正确判据是：
   - 得到阶段轨迹：`trace.passed('future_function') == true` 或 `trace.stages = ['schema:pass', ... 'future_function:pass', ...]`
   - 或让被测闸门函数单独可调用：直接调用 future_function 检查器，断言 E 通过它。这最不依赖整链顺序。
   - 或构造 E 不触发其他任何拒绝（包括 novelty），断言最终 CLEARED。CLEARED 通常表示所有闸通过，不依赖中间顺序？ 其实 CLEARED 表示最终通过全部，仍依赖链定义但至少如果顺序变，它仍然通过全部才 CLEARED。但若 novelty 撞，则不行。所以要么隔离 novelty，要么换公式。
   - 若只能 stage 字符串且链顺序是契约，那么乙形状：`got in {CLEARED, novelty_duplicate}` 加上前置 stage 排除？ 不如 `got not in {schema, future_static, future_function}` 且 `got != output_contract`? 但还有 sandbox? 但乙具体。

需要讨论“顺序自证”断言。可以加：例如
```
order_contract = [
  ('schema', lambda...),
  ...
]
```
但用户只读 oracle，可能可以调用流水线。可以写一条 meta test：构造一个同时会在 future_function 和 novelty_duplicate 被拒的输入，期望 got == 'future_function'，以证明 future 在 novelty 前。但构造难且可能依赖 novelty 数据。或者用现有用例：E 如果 got=novelty_duplicate，说明 novelty 在 future 后（假设 E 通过 future）。但这循环。更简单：如果希望 E 穿过 future，就把 novelty 闸在测试中中性化。

4. 是否应换掉 E 公式？ 应该。因为对照用例的目的是验证“未来闸不误杀干净因果因子”，而不是验证 novelty。E 与既有因子撞会让 novelty 成为混杂变量，导致 oracle 红/灰不确定。换成与既有因子不会撞的纯因果式子更稳。但换公式也可能引入新风险：如果新公式本身有隐藏非因果？ 需要确保纯因果，比如 `close.shift(1)/close.shift(21)-1`? 要看既有因子集合。或者用随机/合成列，如对某个 ticker 使用 `close.shift(1) - close.shift(2)`? 其实所有基于过去 window 的都是因果。要选与既有因子 spearman 低。最好在测试 fixture 中控制既有因子集合，而不是靠公式。两者失效模式：
   - 改期望为乙：E 仍与生产/既有因子库耦合；如果 novelty 阈值/库更新，E 可能从 CLEARED 变 novelty_duplicate，oracle 仍绿（如果允许），但灰区警告可能忽略；如果顺序变，静默失效；如果 novelty 提前，可能 E 被 novelty 拒但没穿 future，乙却绿。它测试的是“最终未在前视闸拒绝”，不是“穿过前视闸”。
   - 换公式：消除 novelty 混杂，E 应 CLEARED，能较直接证明通过未来闸和 novelty；但需保证新公式确实纯因果且不与既有因子撞；若既有因子库更新后新公式也可能撞，仍可能脆。更稳是同时控制 novelty fixture（测试专用既有因子集合）并选低相关公式。
   如果只能改 oracle 期望不能改 fixture，换公式比放宽期望更稳，因为它把断言恢复为严格 `CLEARED`（或至少 `not future` 但仍需穿过）。但公式撞库是数据依赖，可能随库变化。最稳：隔离第7关：在离线 oracle 环境中用固定/空的既有因子集合，或 mock novelty。这样 E 的通过只验证前视闸。然后另外单独测 novelty 闸。

需要具体回答“1. 甲乙哪个对？还是有第三种形状？”
可能结论：
- (乙) 比 (甲) 对，但仍不是正确形状；它只在“顺序固定 + stage 是首个失败 + novelty 确实在 future 后”的契约下成立。
- 第三种形状：`E` 的断言应为 `got == CLEARED`，同时让 E 在测试 fixture 下不可能触发 novelty（清空/替换既有因子集合或选无冲突公式）。如果接口支持，直接断言 `future_function` 检查的 trace/pass flag。如果接口只暴露最终 stage，则 `got in {CLEARED, novelty_duplicate}` + 顺序自证 + 排除前置 stage 是次优妥协；但更好的断言是 `got == CLEARED` with novelty isolated。
- 若不能隔离 novelty，且只能 stage，则乙可接受但必须加注释/契约：`novelty_duplicate` 被视为到达第7关的证据；加顺序自证。

需要小心：用户问“对照用例必须穿过被测闸门”的正确判据形状，不依赖顺序。我们可以说：严格意义上，如果被测闸门是第6关，对照用例需要满足：
```
run(chain, E) 的执行轨迹中，future_function 检查被执行且未被触发拒绝
```
不是 `final_stage ∈ S`。形状：
```
assert trace.passed("future_function")
# 或
assert "future_function" in trace.passed_stages
assert trace.final_stage == "CLEARED" or trace.rejected_stage != "future_function"
```
不依赖顺序：即使 novelty 在前在后，只要 future 检查器单独执行并 pass。最佳是直接单测：
```
assert future_function_check(E_code, df, t0) == PASS
```
如果未来检查需要沙箱运行因子，可以调用 pipeline 的 `run_until("future_function")` 或 `evaluate_stages`。如果只能黑盒整链，无法不依赖顺序地证明“穿过某个中间关”；最终 stage 的信息量不足。因此需要测试钩子或控制其他闸门。

关于“顺序自证”：
- 如果接口只给最终 stage，而乙依赖顺序，建议加顺序契约断言。但这不是万能：顺序自证本身也需构造输入同时触发两关。可以写 meta test：
   - `assert order == expected_order` 如果流水线暴露闸门列表；否则用一组样例同时触发相邻闸门，断言先者胜。
   - 例如构造一个既会 `future_function` 又 `novelty_duplicate` 的因子（比如 B 因子并设置既有因子与它在 t<t0 上完全相关？）期望 `future_function`。但这复杂。
   - 更重要的是，如果顺序改变，乙应显式失败而不是静默绿。可加 `assert order_contract_ok` 在 E 断言之前；若 order_contract_ok 失败，跳过/失败整个 oracle。但若 order 改变，E 的 got=novelty_duplicate 仍可能绿，但 order_contract_ok 会红。所以能防止静默失效。
   - 但顺序自证可能也依赖实现细节，增加脆性。最佳还是 trace。

关于换 E 公式：
- 应该换或隔离 novelty。理由：E 的目的是“干净对照”，应该只测未来函数闸。与既有因子撞会引入非正交失败原因。测试用例应单变量。换公式更稳，但需验证它 `|spearman| < 0.80` 对所有既有因子（或至少 <0.95），且静态/动态/契约都通过。最好把阈值余量留大，比如 <0.5。
- 失效模式差别：
  - 改期望 (乙)：保留公式撞库风险；oracle 对生产因子库敏感；可能掩盖未来闸回归？ 如果未来闸错误地影响 pass? 实际上如果未来闸拒绝 E，got=future_function，乙会红，所以能检测未来闸误杀。但若 novelty 提前或 E 在 novelty 后被拒，乙可能绿即使没穿 future。若 schema 坏，got=schema 不在集合，红。但若 output_contract 坏，got=output_contract 不在集合，红。甲更差因为 schema 空满足。乙允许 novelty_duplicate 意味着 E 可能没有真正验证 novelty 闸，但这不是目的。
  - 换公式：消除 novelty 混杂，可断言 CLEARED；但如果新公式仍与某些既有因子高相关（数据漂移/库更新），会红，需要维护。比乙更严格，但也更脆依赖数据。可通过 fixture 固定既有因子库解决。
- 最终建议：不要只改期望；改测试夹具/选择公式，使 E 成为真正的干净对照，并断言 `CLEARED`（或 trace passed future）。如果必须保留原公式，用乙作为临时措施，但加顺序自证，并标注不是强断言。

需要讨论“灰区” `>=0.80` 进灰区：如果 E 落灰区但未拒，stage 可能是 CLEARED? 或灰区不算拒，所以 got=CLEARED? 用户说 novelty >=0.95 拒，>=0.80 进灰区。通过则进回测。所以若相关性在 [0.80,0.95)，它会被灰区但仍通过，got=CLEARED。若 >=0.95 拒 got=novelty_duplicate。乙允许 novelty_duplicate 和 CLEARED。如果灰区改变为拒绝或 stage=gray? 需注意。用户问题中 E 可能落 [0.80,0.95) 甚至 >=0.95。乙只允许 CLEARED/novelty_duplicate，灰区若 got 是 `novelty_gray` 或 CLEARED? 若灰区有 stage 字符串，乙可能不覆盖。但描述说 >=0.80 进灰区，通过则进回测。可能 got=CLEARED 或 `novelty_gray`? 需要提及：如果灰区有单独 stage，乙集合可能漏。更好用 trace。

需要给出可操作建议：
- 推荐形状：
  1. 隔离 novelty：在 oracle 运行 E 时，把“既有因子集合”替换为测试专用 fixture（空集合或与 E 不相关的集合），或 mock 掉 novelty 闸返回 CLEARED。然后断言 `got == "CLEARED"`。这直接证明穿过所有闸（包括第6）且不受既有因子库影响。
  2. 如果流水线支持 trace/stage result list，断言 `trace.future_function.passed is True` 且 `trace.final == CLEARED`。即使 novelty 拒，也可断言 future pass。
  3. 如果只能黑盒最终 stage 且不能隔离，则用乙 + 顺序契约：
     ```
     assert got in {"CLEARED", "novelty_duplicate"}
     assert got not in {"schema", "future_static", "future_function", ...}
     ```
     但这不是强“穿过 future”，只是“未在 future 被拒且如果 novelty 拒则按当前顺序在第7关”。加：
     ```
     assert order_contract_future_before_novelty()
     ```
     或 meta test 证明顺序。
  但不推荐长期。

- 对 (甲) 评价：`got ∉ future_stages` 是负断言，太弱，空满足。它只能证明“没有被未来闸拒”，不能证明“穿过了未来闸”。且如果 stage 拼写变、schema 失败、前置失败都可能假绿。绝对不要单独用。

- 对 (乙) 评价：正断言包含 CLEARED 或 novelty_duplicate，能排除 schema/前置和 future 失败。但它仍不能证明 future pass，只证明“若 got=novelty_duplicate 且顺序固定，则 future pass”。如果顺序改变，静默失效。若 stage 字符串语义变（灰区 stage）也可能脆。可接受为兼容黑盒的妥协，但加顺序自证。

- 一般判据不依赖顺序：需要观测到事件，不是最终结果。最终结果只给 first-failure，无法从失败阶段推断通过了哪些中间阶段，除非知道顺序。因此不存在仅凭 final stage 的不依赖顺序形状。正确形状是 `trace.passed("future_function")` 或直接调用该检查器。

- 顺序自证：要不要额外加？ 如果使用乙，要加。但最好作为单独的 contract test，而不是混在 E 中。否则顺序改变时 E 可能静默绿。可以写：
  ```
  def test_gate_order_future_before_novelty():
      # 构造一个同时触发 future_function 和 novelty_duplicate 的样本
      assert run(sample).stage == "future_function"
  ```
  或者如果实现暴露 gate 列表：
  ```
  assert pipeline.gate_order.index("future_function") < pipeline.gate_order.index("novelty")
  ```
  但后者是白盒。若顺序改变，契约测试红，提示乙断言已不成立。
  注意：顺序自证不能替代“穿过 future”的断言，只是让依赖显式。

- 是否换 E 公式：应该。E 是干净对照，必须与 novelty 正交。换公式 + 固定 fixture。两者失效模式：
  - 只改期望：生产因子库变化可能让 E 从 CLEARED 变 novelty_duplicate 或灰区；oracle 仍可能绿（乙），导致未来闸回归可能被掩盖？ 未来闸实际会拒 E 则乙红，所以未来闸回归仍能抓。但若未来闸被错误地 short-circuit? 若 novelty 提前，则乙绿。数据依赖脆。
  - 换公式：如果选得不好，仍可能撞库，但可通过测试时固定既有因子库使确定性。更严格更明确。若既有因子库更新，固定 fixture 不随生产变，保证 oracle 稳定；但可能漏测“与真实生产库的 novelty 交互”，那应另测。

需要给出代码示例？ 可以给伪代码：
```
E_EXPECTED = "CLEARED"

def test_clean_control_passes_future_gate():
    result = run_pipeline(code=E, df=..., t0=..., existing_factors=FIXTURE_EXISTING)  # 空/无冲突
    assert result.stage == "CLEARED"
```
如果不支持 existing_factors 参数，则需要依赖注入/monkeypatch：
```
with patch_novelty(existing_factors=[]):
    result = run_pipeline(...)
```
只读、离线，可以 mock。

如果必须用生产既有因子集合，则：
```
result = run_pipeline(...)
assert result.stage in {"CLEARED", "novelty_duplicate"}
assert contract.future_before_novelty()
```
但更推荐：
```
assert result.stage != "future_function"
assert result.stage not in {"schema", "future_static", "output_contract"}  # 如果...
```
不，乙已够。

需要讨论 stage 字符串逐字相等：如果允许 novelty_duplicate，断言不是逐字相等。用户原本期望逐字相等。乙是集合，不是逐字。如果测试要求逐字，可能不行。可以分成两个断言：`assert got in ...`。但如果他们想要严格 stage，则 `CLEARED` 更好。

需要想想是否有可能 E 被 novelty_duplicate 但实际穿过了 future 吗？根据顺序，是。但如果未来闸检查的动态扰动导致 E 在 t<t0 上相等，没问题。novelty 在第7，所以如果 got=novelty_duplicate，则 1-6 都通过。所以乙逻辑正确，前提是 stage 表示 first rejection，且 novelty 第7。如果顺序调换，则不行。如果 stage 字符串是最终 stage 而不是 first rejection？描述“先来先拒”，所以是 first rejection。

顺序自证应如何写？ 可以建议：
```
def assert_future_before_novelty_contract():
    # 用 B 或 D 触发 future_function，同时确保如果 novelty 被提前会 novelty_duplicate
    # 需要构造既有因子与 B 的 t<t0 输出完全一致，使得 novelty 会拒。
    sample = ...
    assert run(sample).stage == "future_function"
```
但构造同时触发 novelty 可能难，因为 B 的 fv 可能包含未来函数，在 t<t0 上可能干净？ B 是 `k=-1; shift(k)` 在 t<t0 上可能依赖未来？ 对于 t<t0，shift(-1) 使用 t+1，若 t+1<t0? 对于 t=t0-1 使用 t0，被扰动？ 动态检查会不等。其全样本 fv 可能是什么？ novelty 比较用全样本 fv？ 可能与既有因子相关。可以手动构造代码返回与既有因子完全相同的值但含未来函数：例如 `df['close'].shift(-1) * 0 + existing_factor`? 静态 AST A 可能禁属性？ 或者修改现有因子数据。太复杂。白盒 gate order 更简单。

如果实现不暴露 order，则可用现有 A/B/C/D 用例的期望间接证明？ 例如 B 期望 future_function 证明它通过了 schema/AST/contract？ 不。

用户问“该不该额外加一条「顺序自证」的断言？” 答案：如果采用乙，应该加，但它不是万能；最好只作为临时兼容层。顺序自证本身可以是：
- 白盒：`assert gates.index("future_function") < gates.index("novelty")`
- 黑盒：构造同时触发两关的输入，断言先者 stage。但若构造不出，至少把契约写死在夹具中，若顺序变则人工审查。 还有可以运行 E 并观察 `novelty_duplicate` 时，无法证明 future 通过，所以需要自证。

需要讨论“更一般：对照用例必须穿过被测闸门这类断言正确判据形状是什么？不依赖顺序形状（如果存在）。” 可以说：
- 判据形状：`assert executed(gate_X) and passed(gate_X)`，其中 executed/passed 是 gate 内部事件，不是链的最终输出。
- 如果 gate_X 是纯函数，直接单测：`assert gate_X(input) is PASS`。
- 如果 gate_X 需要前序阶段产物，则使用 pipeline 的 trace：`assert trace.gates["future_function"].decision == "pass"`。
- 不依赖顺序的形状存在，但要求可观测性；仅靠 `stage` 不存在。数学上，最终 stage 只给第一个拒绝点，无法区分“未执行”和“执行且通过”。补集断言只给“未拒绝”，不是“通过”。

可以给出形式化：
```
final_stage = min { i | reject_i } or CLEARED
```
若只知道 final_stage，则对于 X 在 i 的 pass：
- 如果 final_stage == CLEARED，则所有 pass（不依赖顺序？ 其实需要 CLEARED 定义所有 pass，还是依赖链）。
- 如果 final_stage 是 j>i，且顺序固定，则 i pass。
- 如果 final_stage 是 j<i 或 CLEARED? 则 i 未执行或 pass? 无法知道。
不依赖顺序，需要 trace 或单独调用。

关于换 E 公式 vs 改期望：
- 如果 E 与既有因子撞，说明 E 不是“干净对照”。换公式能恢复测试意图。建议换成一个明显正交的因果因子，例如：
  - 如果既有因子多是动量/反转，可以用不同窗口/不同变换，比如 `close.shift(5).rolling(13).mean() / close.shift(34).rolling(21).mean() - 1`? 但可能仍相关。更稳是使用合成列：`df['synthetic_causal'] = ...`? 因子代码能否引用自定义列？ 可以生成 df 包含随机列 `x`，E 用 `x.shift(1) - x.shift(2)`，既有因子不涉及 `x`，spearman 低。但输出契约可能要求用 close？ 看情况。也可用 `close.shift(1).rank(pct=True)`? 与既有因子可能低。
  - 但最稳是控制 novelty fixture，而不是数学上找正交公式。因为任何公式都可能与某个既有因子撞。测试中应隔离 novelty 闸。
- 两者失效模式：
  - 改期望：测试仍依赖生产因子库；如果库/阈值变化，结果可能波动；乙允许 novelty_duplicate 使断言不再检查 novelty，但也不保证 future pass 在顺序变化时。它把“与既有因子重复”合法化，可能掩盖 E 公式不再干净。
  - 换公式：测试意图更清晰，但若公式仍撞库则同样失败；需要维护公式选择。若同时固定 fixture，则稳定。
  - 最佳：换公式 + 在 oracle 中固定/清空既有因子集合，断言 `CLEARED`。这样 E 只测未来闸；另加专门 novelty 测试。

需要可能提到“不要用 `got ∉ {future_static, future_function}`”因为空满足。乙至少要求 `got ∈ {CLEARED, novelty_duplicate}`，但若 `novelty_duplicate` 可能因顺序提前，则不是穿过。可以补充“如果 stage 还有灰区 stage，比如 `novelty_gray`，乙应包含它或最好 trace”。

需要确保回答中文、结构清晰。用户要求“请裁决” 1-4。我们可以先给结论摘要，然后逐条。

可以这样组织：

**结论**
- (乙) 比 (甲) 对，但只是当前顺序下的妥协；不是理想形状。
- 最佳：隔离 novelty 闸 + 断言 E 的 trace 中 `future_function` 为 pass，或直接单测该闸；若最终 stage 可用且 novelty 被隔离，则断言 `CLEARED`。
- 若不能隔离且只能最终 stage：乙 + 顺序自证。不要用甲。
- 换 E 公式通常更稳，且最好同时固定 novelty fixture。只改期望不如换公式+隔离。

**1. 甲乙裁决**
- 甲错：负断言，空满足，schema 假绿，且只证明“未被未来闸拒”，不证明“穿过未来闸”。
- 乙较好：正断言，排除前置失败；在当前顺序下 `novelty_duplicate` 意味着 1-6 pass。但依赖顺序和 stage 语义。
- 第三形状：`assert trace.passed("future_function")` 或 `assert direct_check_future_function(E) == PASS`；退而求其次 `CLEARED` with novelty isolated.

**2. 顺序自证**
- 是，若用乙，应该加。否则顺序调换时可能静默绿：novelty 提前，E 被 novelty 拒，乙绿但没穿 future。
- 顺序自证形式：白盒 gate 顺序断言；黑盒构造同时触发两关的样本，断言先 future。若不能构造，至少作为契约测试/注释。不能替代 trace。
- 注意顺序自证本身会随实现变化红，这是期望的（显式失败）。

**3. 一般判据**
- 需要事件级可观测性。正确形状：
  ```
  result = run_pipeline(...)
  assert result.gates["future_function"].executed
  assert result.gates["future_function"].decision == "pass"
  ```
  或直接：
  ```
  assert future_function_check(prepared_input) == PASS
  ```
- 如果只有 final stage，则不存在完全不依赖顺序的“穿过”断言。最终 stage 只给 first rejection；补集/包含只是利用顺序推断。
- 顺序无关的替代：让被测闸门可独立调用/注入 trace。

**4. 是否换 E 公式**
- 应该。E 是干净对照，必须与 novelty 正交。让它撞库是测试设计混杂。
- 最稳：换公式 + oracle 固定/清空既有因子集合 + 断言 CLEARED（或 trace future pass）。另测 novelty。
- 失效模式差别：
  - 只改期望乙：保留对生产因子库/阈值/顺序的依赖；oracle 可能因数据变化变灰/红，或因顺序变化假绿；测试目标模糊。
  - 换公式：消除混杂，断言更强更清晰；但若新公式仍撞库或未来闸有回归会红；需选低相关并固定 fixture。公式与库更新仍可能脆，故 fixture 隔离更好。
- 如果两者只能选一：换公式优先；若不能换公式，用乙+顺序自证作为妥协，但标记为弱断言。

需要提供具体代码片段？ 可以简短。

潜在细节：E 期望“穿过全部未来闸”可能包括第7？ 他们说“穿过全部未来闸”，第7 novelty 不是未来闸。所以 E 不需要穿过 novelty，只需要穿过第6。乙允许 novelty_duplicate，因为第7不是未来闸。但“干净对照”可能希望穿过全部未来闸，不关心 novelty。但用户表里 E 期望“穿过全部未来闸”。所以断言不应要求 CLEARED，除非隔离 novelty。如果测试目标只是未来闸，那么允许 novelty_duplicate 是合理的。但问题在于 oracle 因与未来无关理由红。所以可以建议将 E 分为两个测试：
- `test_clean_control_passes_future_gates`: 在隔离 novelty 下断言 CLEARED 或 trace future pass。
- `test_clean_control_novelty_behavior`: 可选，记录与生产既有因子的相关性，独立处理灰/拒，不影响未来闸测试。
这样测试正交。

需要讨论“灰区”：如果 E 落 [0.80,0.95)，stage 可能 CLEARED 但带 gray flag；如果 oracle 只比较 stage 字符串，可能无法感知灰区。若第7关进灰区不拒，got=CLEARED，乙通过。但若灰区有单独 stage，乙可能不包含。建议用 trace/flags。

需要小心“逐位相等”动态未来检查：E 纯因果，应通过。但全样本 mean/std 标准化 D 会被动态检查拒，因为 t<t0 的标准化使用未来数据？ 是的。

可以提及“stage 字符串逐字相等”断言在乙中不再是逐字相等，而是集合。若他们坚持逐字，则 `CLEARED` with fixture 是最佳。

需要可能回答“顺序自证该不该额外加一条‘顺序自证’的断言？” 可以分情况：
- 如果你采用乙，必须加，否则静默失效风险不可接受。
- 如果你采用 trace/隔离 novelty，则不需要为了乙加，但仍可以保留一个全局闸门顺序契约测试，因为整个 oracle 的 stage 期望（A/C 等）也依赖顺序。比如 A 期望 future_static 假设它先于 future_function，若顺序变，A 可能 future_function。所有 stage 期望都依赖顺序。所以顺序自证对整个 oracle 都有价值。但注意它会耦合实现；作为契约测试合适。

用户问题中 A/C 期望 future_static 第3关，如果顺序调换，也会变。因此顺序自证一般应存在。可以建议：加一个独立的 `test_gate_order_contract`，不混在 E 中。这样若实现顺序改变，所有依赖顺序的 oracle 明确失败，而不是静默或困惑。

需要探讨“顺序自证”如何不依赖具体样本：如果流水线暴露 stages，直接断言索引。若不暴露，用“双触发样本”。但构造双触发可能麻烦。可以提出白盒优先。

需要最终给出一个推荐方案，比如：

```
# 推荐
result = run_pipeline(E_code, df=fixture_df, existing_factors=[])
assert result.stage == "CLEARED"
# 或更强：assert result.trace.passed("future_function")
```

如果无法注入 existing_factors：
```
result = run_pipeline(E_code, ...)
assert result.trace is not None
assert result.trace.gates["future_function"].passed
# 若只有 stage：
assert result.stage in {"CLEARED", "novelty_duplicate"}
assert gate_order["future_function"] < gate_order["novelty"]  # 顺序自证
```

然后“换公式”：
```
# E 用合成列，几乎不会撞
def compute(df):
    return df["x"].shift(1) / df["x"].shift(5) - 1
```
但需确保 schema 允许。

需要提及“既有因子集合”可能可以参数化。如果流水线不接受，用 monkeypatch。离线 oracle 只读，可以 mock。

需要最终回答不要太长但足够。期望 oververbosity 5。但用户问题复杂，需要详细。可以 1500-2500 中文字。我们需要 deliver。

Let's think if there are any subtle traps:
- 甲: `got ∉ future闸集合` 如果 E 到 novelty_duplicate，则通过；如果 E 到 schema，也通过 -> 假绿。正确。但乙 `got ∈ {CLEARED, novelty_duplicate}` 如果 E 到灰区 stage 如 `novelty_gray`，则红。若灰区不是拒但 stage 字符串可能仍是 CLEARED? 未知。
- 如果 E 在 output_contract 被拒，乙红。好。
- 如果 E 在 sandbox 运行时抛异常，stage 可能 `sandbox`，乙红。
- 如果第6关通过但第7关 novelty_duplicate，乙绿。如果第7关被提前到第3关之前，E 可能 novelty_duplicate 但未通过 schema? 如果 novelty 需要 fv，不可能在沙箱前。但顺序可能变。乙静默失效。加顺序自证。
- 不依赖顺序的形状：`stage == CLEARED` 不依赖顺序？ 如果 E 撞 novelty，则不行。但若隔离 novelty，CLEARED 表示所有闸通过，不依赖中间顺序。它仍然依赖“所有闸”的定义，但不依赖顺序。如果顺序变，只要都通过，CLEARED。所以 `CLEARED` 是顺序无关的“穿过所有闸”断言，但要求 E 不触发 novelty。这正是换公式/隔离 fixture 的原因。
- 对于“穿过被测闸门”而非全部，`CLEARED` 更强，可能受其他闸影响。如果只想穿过 future，而 novelty 可能拒，则 `CLEARED` 不行。所以正确是 trace。
- 如果接口只给最终 stage，则 `CLEARED` 是唯一顺序无关的“通过了所有”证据？ 其实 `CLEARED` 定义就是通过所有，不依赖顺序。但如果 novelty 拒，则拿不到。若隔离 novelty，则可用。对于中间闸，`CLEARED` 太强。若只想 future，trace 最好。
- 乙包含 `novelty_duplicate` 是顺序依赖的“late rejection”证据。如果顺序变，late rejection 不再 late。
- 顺序自证：如果顺序变，乙可能静默绿。加顺序自证会让它红。但顺序自证也可能使 oracle 在顺序变时红，这是好事还是坏事？ 如果顺序变但语义仍满足（future before novelty 仍不变？ 自证通过）。如果 future 和 novelty 顺序调换，E 的乙断言失效，自证红。好。
- 更一般：所有期望 stage 的用例都依赖顺序，所以加一个全局顺序契约测试是合理的。但不要在每个用例里重复。

Need answer "还是有第三种形状？" Yes, third shape: separate fixture/isolate novelty + trace. Maybe also "把 E 拆成两个断言：`assert future_gate_passed(E)` 和 `assert novelty_outcome(E) in {...}`". This is orthogonal.

Let's craft response.

Potential final structure:

```
裁决先说：
- 甲：不要用。
- 乙：当前黑盒+固定顺序下的可用妥协，但不是理想。
- 推荐第三形状：隔离第7关，断言 trace/future gate pass；若只能 final stage，则断言 CLEARED。若必须看生产 novelty，另测。
```

Then sections:

1. 甲乙
```
甲只证明“没有被未来闸拒”，不证明“穿过”。schema 假绿是必然，而且若未来闸未执行也绿。
乙在“stage=首个拒绝 + future_function 在 novelty 前”的契约下等价于穿过第6。但它依赖顺序，且 stage 字符串语义。比甲好。
```

2. 顺序自证
```
若用乙，必须加。否则顺序调换时 novelty_duplicate 提前，乙仍绿。顺序自证写为独立 contract test。白盒：assert order.index("future_function") < order.index("novelty")；黑盒：构造同时触发 future_function 和 novelty_duplicate 的样本，断言 got=="future_function"。它不能替代 trace，只是让依赖显式。
```

3. 一般判据
```
正确形状：断言事件，而不是最终 stage：
assert result.trace.gates["future_function"].executed
assert result.trace.gates["future_function"].passed
或 if gate is callable: assert check_future_function(prepared) == PASS
只有 final stage 时，不存在不依赖顺序的“穿过中间闸”断言。数学原因：final stage 只给 first rejection；中间 pass 的信息被顺序编码。
```

4. 换 E 公式
```
应该换或隔离 novelty。E 是干净对照，应单变量。最好：测试 fixture 固定/清空既有因子集合，断言 CLEARED；并选一个低相关纯因果公式，比如基于测试专有合成列 x 的 shift，而不是 close/close.shift。
```
Then contrast failure modes:
- 只改期望乙：公式仍与生产库耦合，结果随库/阈值变化；顺序变可能假绿；未来闸回归能抓，但 novelty 语义被模糊。
- 换公式+隔离：测试稳定，断言强 `CLEARED`/trace pass；但需维护公式确实因果且不与 fixture 撞；若 fixture 不代表生产，不测真实 novelty（另测）。
Recommendation: 换公式+隔离 novelty，E 断言 `CLEARED` 或 trace pass；若不能隔离，则乙+顺序自证作为临时。

Need maybe mention "灰区": If gray has separate stage, include or better trace. But not necessary.

Let's write in Chinese with code snippets. Ensure not too verbose but clear.

Potential final answer:

```
# 推荐落地

def test_clean_control_passes_future_gate():
    with novelty_fixture(existing_factors=[]):   # 或 monkeypatch 第7关
        res = run_pipeline(E_CODE, df=df, t0=t0)
    assert res.stage == "CLEARED"
    # 或者更强/更细:
    assert res.trace.gate("future_function").passed

# 如果拿不到 trace / fixture，只能黑盒:
res = run_pipeline(E_CODE, ...)
assert res.stage in {"CLEARED", "novelty_duplicate"}
assert gate_order_contract_future_before_novelty()
```
But note `CLEARED` after novelty fixture empty ensures no novelty. If empty existing factors, novelty may pass. Good.

Need maybe say "不要把 E 的期望设成 got ∉ future闸集合". Good.

Let's consider if there is any issue with `CLEARED` if novelty empty but gray? With empty, |spearman| undefined, likely pass. Good.

Need mention "如果 E 落在 [0.80,0.95) 灰区但 stage=CLEARED，乙通过，但灰区警告被忽略；若灰区有 stage，乙不包含。所以 stage-only 接口脆弱。" Could add.

Need final answer not too long. Desired oververbosity 5. We can produce around 2000-2500 Chinese chars. Let's draft.

We should include "顺序自证" recommendation as independent test. Maybe code:

```
def test_gate_order_contract():
    assert gates.index("future_function") < gates.index("novelty")
```

If no gates list:
```
sample = make_sample_that_would_be_both_future_function_and_novelty_duplicate()
assert run(sample).stage == "future_function"
```

But constructing sample hard. Mention if不可构造，白盒顺序断言或契约注释。

Need answer "该不该额外加一条「顺序自证」的断言？" Yes if using乙. But also global.

Need answer "更一般地：对照用例必须穿过被测闸门这类断言，正确的判据形状是什么？请给我一个不依赖顺序的形状（如果存在的话）。" Answer: exists if observability; `trace.passed(gate)`; if only final stage, no. Need state clearly.

Let's produce final.
