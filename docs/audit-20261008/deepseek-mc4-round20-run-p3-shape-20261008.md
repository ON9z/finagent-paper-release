# DeepSeek 顾问 · 第二十轮（run_p3.py 的落地形状）（2026-10-08）

> 提问脚本 `scripts/_ask_deepseek_mc4_round20_20261008.py`（⛔ 未含任何凭据）。
> 触发：用户 2026-10-08「继续推，然后完成LLM所有相关」。
> ⚠ 本轮喂出去的事实**逐条标了性质**（本轮当场实测 / 转述），⛔ 不混。
> ⚠ 关键：我**擅自改了上一轮顾问原话**的一条判据（G3）⇒ 本轮重点是请它裁方向。

## 问

问 DeepSeek（第二十轮）：按你上一轮的裁决建好了 `evals/run_p3.py`，模型-free 全绿、喂靶全红。
现在请裁它的**落地形状** —— 尤其是我**擅自改了你原话**的那处。⛔ 别和稀泥。

═══ 0. 事实，**逐条标了性质**（⛔ 实测与转述不许混）═══

【本轮当场实测】(命令与输出都在我手上, 可复跑)
G1. 新建 `evals/run_p3.py`（⛔ **未动** `evals/run.py` 一个字节）。三个哈希由它**算出并写回**协议件
    （⛔ 不是手填）：`system_sha256=7bb972cc…` · `template_sha256=46a73c0a…` ·
    `schema_sha256=7b1e0ed4…`；另记 `shot_bank_sha256=3ea3cbfc…` 与 `harness_sha256`（随文件变）。
    `template_sha256` 的输入 = `{builder:"evals/run.py:build_prompt@<git blob sha1>", shot_renderer{src_sha256},
    shot_order_rule, wrapper_bytes}`，全按你 Q1 写的。
G2. `run_p3.py check` = **11 条模型-free 红判据全绿**；另一份一次性喂靶件拿**已知坏样本**喂 13 条
    ⇒ **13/13 当场变红**（含：删 decode.temperature · temperature=0.7 · shot 与 203 分叉 ·
    shot_id 落进 P3 · 分母 61 · 模板数≠6 · 某模板 N≠10 · 臂间 prompt 分叉 · 跨任务答案泄漏 ·
    未冻却有跑批产物 · 未冻却已有冻结戳 · extract 自泄漏）。
G3. ⚠⚠ **我改了你 Q2 的原话判据，请重点裁这一条**。你的原话 (a)：
    「extract：`normalize(expected) in normalize(prompt)` 且不是查找题 ⇒ 红」。
    我拿它**喂靶**（把期望值 `2.5` 原样写进它自己的题面）—— **它不红**。
    根因（我读了 `evals/run.py:44-77` 的 `_norm`）：`_norm()` **只在整串能解析成数时**才归一成
    `#num#2.500000`；作用在**整份 prompt** 上它永远不是数 ⇒ `_norm(prompt)` 里那个 `2.5` 仍是字面的
    `2.5` ⇒ `#num#2.500000` **永不出现** ⇒ 这条判据对**数值型**答案**恒真**（准则06）。
    ⇒ 我改成**按 token 归一**（把 prompt 切成 token 再逐个 `_norm`，`2.5` 独立成 token 时才变 `#num#…`），
      并把**你原话那条的结果同时打印**（⛔ 不静默替换）。现在：token 口径 0/20、原话口径 0/20（后者**不是证据**）。
G4. ⚠ `cmd_run` **直连 ollama 原生 `/api/chat`**，⛔ **不走** `LLMClient`。三条理由（都是实测）：
    ① `LLMClient.chat()` 的 payload 只透传 `temperature` 与 `max_tokens`（`llm_client.py:756-761`）
       ⇒ 你/协议冻的 `num_ctx=8192 · seed=0 · top_p=1 · top_k=1 · num_predict=512` **一个都不生效**；
    ② `chat()` 只返回 `choices[0].message.content` 一个字符串 ⇒ 取不到 `done_reason` 与
       `prompt_eval_count` ⇒ 协议件 `red_conditions` 第 1 条与 `num_ctx_overflow_evidence.detector` **不可执行**；
    ③ `LLMClient` 每次调用 `_record_llm_call()` 往 `llm_calls` 表落一行（`llm_client.py:297`）⇒ 离线评测会给生产库添行。
    ⚠ **代价（如实写进文件头）**：P3 的基线与 `evals/run.py` 的 L2 基线**不同器**，两个数不可直接比。
G5. 你 Q6#8 落成**两栏**：`semantic_correct` 与 `schema_valid` 逐次都记进 jsonl，两栏分开打印。
G6. 两侧冻结位仍是 `false`。⚠ 我把**阻塞理由**从**手写清单**改成了**派生**：
    `_gen_p3_semantic_v1._frozen_state()` 从「协议件三哈希 + shot_ids + `gold_labels.jsonl` 条数」当场算，
    `run_p3.py --write` **调同一个函数**写进协议件 ⇒ 两侧同源、不可能分叉。现状只剩一条真阻塞 =
    **人工金标 0/60**。（改之前 MANIFEST 里手写的三条里有两条**早已不成立**却还挂着。）
G7. dry 冒烟跑通（**临时副本**上把冻结位翻 true）：60 行、每题一个独立 `final_prompt_sha256`、
    冻结戳已落；翻回 false ⇒ `rc=2` 拒绝。⚠ 顺带**抓到一个真 bug 并修了**：`cmd_run` 写冻结戳时
    **没建父目录** ⇒ 真跑首次会 `FileNotFoundError`（而它是**冻结后**才第一次执行的路径 ⇒ 那个 bug
    本来会**恰好**在第一次真跑时炸）。

【转述】(⛔ 本轮未复现)
G8. 用户裁决：金标 = 主标注单人 + ≥30 条子集第二人盲标审计；分歧率分母不剔；> 0.20 按预注册件 `:256` 停。
G9. 协议件冻的解码 = `temp 0 / top_p 1 / top_k 1 / seed 0 / repeats 5 / 逐题多数票 ≥3/5 /
    max_new_tokens 512 / num_ctx 8192`；门 = P3(N=60) 上 `sum(arm_i − base_i) ≥ 6`。

═══ 1. 请你只答这五问，⛔ 别和稀泥：若我某个判断是错的，直接说错在哪、正确形状是什么 ═══

H1. **G4 直连 ollama 那条路对不对？**
    ⚠ 我拿不准的后果是：门⑤ 的臂间比较**与 203 的 L2 基线不同器** ⇒「训练增益」这个量在两个门上**不可比**。
    我自己的判：**不影响** —— 门⑤ 只在自己域内比 arm vs base，与 203 无关。
    请你判：对不对？若你认为「必须同器」，请说明在那三条实测约束下**怎么**同器（要可执行）。
    ⚠ 并请说：`（3）不写生产库` 这条理由站得住吗，还是我在**为了干净而制造不可比**？

H2. **G3 我改了你原话的判据 —— 方向对不对？**（本轮最重要的一问）
    ⚠ 我的顾虑是**改过头**：token 口径会不会**过宽**（题面里**恰好**出现同一个数就被判泄漏，
    而那其实不是泄漏）？请给一个**同时挡住两边错**的形状：
    · 一边：数值型答案的判据**恒绿**（原话那条）；
    · 另一边：把「数值巧合」误判成泄漏 ⇒ 我会去改一条**没必要改**的题（而那个动作本身会污染 P3）。
    ⛔ 若你认为「按 token 归一」仍然错，请直接给我正确的谓词。

H3. **G6「阻塞理由派生」这个形状对吗？**
    还是你要求「阻塞理由必须**由人写死**、⛔ 不许自动变」（理由是：**派生**的阻塞理由可能因为
    某个我没想到的输入而**自己变空**，于是冻结位在没人注意时被判定为「齐了」）？
    ⚠ 我的现状是**双重保险**：派生函数只**报**缺什么，`is_frozen` 仍要**人**显式翻，
    且 harness 见到「函数说齐了而 is_frozen 仍是 false」会**主动报错**。请判这个形状够不够。

H4. **G7 的 dry 冒烟够不够？** ⚠ 我担心它只证「通路不崩」，不证「跑出来的是对的」——
    但真跑要等冻结。你有没有一条**冻结前**能做的、**更强**的检查？（⛔ 不许违反「冻结前不让模型见 P3」。）

H5. 请指出我这轮**没问到的**、会**静默偏掉门⑤**的自由度 —— ⛔ 不要重复你上一轮 Q6 已列过的 20 条，
    只列**因为「改成了直连 ollama」或「改成了 token 口径」而新出现/变形的**那些，每条配一个会变红的判据。


## 答（逐字，⛔ 未改一字）

总判先给死结论：  
**H1：你的判对，但要写死“门⑤内部同器即可，跨门不可比”。**  
**H2：方向对。token 口径不是过宽，是正确谓词；数值巧合在非查找题里就是可复制捷径，应判红。**  
**H3：形状对，但不够；缺反向硬检查和完整金标审计前置。**  
**H4：dry 不够；加 mock Ollama 全链空跑。**  
**H5：见最后，只列因直连 / token 新出现或变形的自由度。**

---

## H1. G4 直连 ollama：对，不是洁癖

直连 ollama 这条路 **对**。不是因为你喜欢干净，而是因为走 `LLMClient.chat()` 时协议本身不可执行：

1. `temperature/max_tokens` 之外不透传 → 冻结的 `num_ctx/seed/top_p/top_k/num_predict` 不生效。  
2. 只返回 `content` → `done_reason`、`prompt_eval_count` 拿不到，协议件第 1 条红条件和 `num_ctx_overflow_evidence.detector` 变成空话。  
3. 调一次写一次 `llm_calls` → 离线评测污染生产库。

所以第（3）条 **站得住**。即使没有第（3）条，第（1）（2）条也足够。

关键边界：

- **门⑤内部**：`arm_i` 和 `base_i` 都走 `run_p3.py` 同一个 native client、同一组 frozen options、同一 model digest、同一 repeat/order/majority 规则 → `sum(arm_i − base_i) ≥ 6` 有效。  
- **跨门比较**：P3 的 base/arm 增益和 203 的 L2 增益 **不可直接比**，因为不同器。你写进文件头是对的。  
- 如果未来非要同器：不改 `run.py` 的前提下，抽一个 `instrument_ollama_native.py`，让 P3 和 203 L2 都通过它重跑，并记录 raw response、options、model digest。旧 203 L2 数不能当同器，只能叫 `203-L2-native-replay`。否则就不要跨门。

所以：**门⑤不受 203 影响；跨门训练增益不能比。直连是必要的，不是为干净制造不可比。**

---

## H2. G3 token 归一：方向对，但先把两个数分开

你的方向 **对**。原话判据错，因为它把 `_norm` 作用在整份 prompt 上；数值 expected 永远规范化成 `#num#...`，而 prompt 整串永远不是数，所以对数值型答案 **恒绿**。这是系统性 false negative，必须改。

但先纠正一个可能混淆：

- 如果你说的 `token 口径 0/20` 是 **喂靶 20 条**：那说明 token 口径还有 bug。把 `2.5` 原样写进题面，token 口径必须 **20/20 红**。  
- 如果你说的是 **真实 P3 题的泄漏计数**：0/20 才正常。

**正确谓词**应该是边界感知的 token 序列包含，不是整串 `_norm`，也不是简单 substring：

```python
def literal_leak(expected, prompt, task_type):
    if task_type == "lookup":
        return False
    exp = tuple(norm_token(t) for t in lex(expected))
    pr  = tuple(norm_token(t) for t in lex(prompt))
    return contains_contiguous_subsequence(pr, exp)
```

要求：

- `lex()` 是冻结版本的 tokenizer，数字字面量单独成 token，但 `12.5` 不能拆出 `2.5`。  
- `norm_token()` = 对单 token 调 `_norm`。  
- 多 token expected 用连续 token 序列匹配，不用 substring。  
- `2.50` vs `2.5` 应红；`12.5` vs `2.5` 不应红；`2.5%` 是否红要预注册：要么 tokenizer 拆成 `2.5` `%` 判红，要么 expected 必须带单位。  
- 原话口径只打印为 diagnostic，**绝不能作为 gate**。

关于你担心的“过宽”：  
**在非查找题里，expected 作为独立 token 出现在 prompt 里，就是可复制捷径。** 模型不需要知道作者本意是不是“巧合”，它可以直接抄。若你说这不是泄漏，那这题本质上已经不是非查找题了。  
所以不要按上下文给数值巧合开豁免。冻结前如果确认要保留，只能：

1. 改题并记录 re-freeze；或  
2. 标成 `lookup` / `allow_answer_in_prompt`；或  
3. 移除该题。

冻结后判红就是停。**放宽谓词比改题更污染。**

---

## H3. G6 阻塞理由派生：形状对，但不够

派生比手写好，因为手写清单会 stale。你的双重保险方向正确：派生函数只报缺什么，`is_frozen` 仍由人翻，harness 在“派生说齐了但 `is_frozen=false`”时报错。

但还缺三条：

1. **反向硬检查**：`is_frozen=true` 且 `_frozen_state().ready=false` → 必须立即 abort。只查一边不够。  
2. **`--write` 绝不许写 `is_frozen`**。冻结只能单独 human command/PR，带 actor、timestamp、reason、`preconditions_sha256`。  
3. **派生条件必须覆盖完整 G8**：60 条有效金标、唯一 task_id、非空、主标注人；≥30 条第二人盲审；分歧率分母不剔；>0.20 按 `:256` 停。  
   只查 `gold_labels.jsonl` 条数会在 60 行占位/未审计时“自空”。

另外防自指：`preconditions_sha256` 不能反馈进三哈希或自身。做到这些，够。

---

## H4. G7 dry 冒烟：不够

dry 只证“通路不崩”，不证“跑出来是对的”。

冻结前可做、且不让真模型见 P3 的更强检查：**mock Ollama HTTP server + 全 60 题全臂全 repeats 空跑**。

具体：

- 真实 `run_p3.py`，假模型；P3 prompt 只进本地 runner，不发给真模型。  
- 每个请求断言：`stream:false`、`options` 精确冻结、model digest 冻结。  
- 校验 `messages` / prompt hash 与协议逐题一致。  
- 注入已知响应：3/5 对 → `semantic_correct=true`；2/5 对 → false；坏 JSON → `schema_valid=false`；`done_reason=length` → 红；`prompt_eval_count>=num_ctx` → 红。  
- `is_frozen=false` → `rc=2` 且 mock server 0 请求。  
- 临时副本翻 true → 完整跑完，两次输出 hash 一致。  
- sentinel 生产库：0 行写入。  
- 模拟冻结戳父目录不存在、只读、中断，验证原子写。

这比 dry 强一个数量级，且没有违反“冻结前不让模型见 P3”。

---

## H5. 因“直连 ollama”或“token 口径”新出现 / 变形的自由度

每条配红判据。

### 直连 ollama 新增

1. **options 放错层**  
   红判据：请求 JSON 中 frozen keys 不在 `options` 下，或缺失/多出 → 红。

2. **`stream` 默认 true**  
   红判据：`stream != false`，或响应不是单个 final JSON / `done=true` → 红。

3. **model tag / digest 漂移**  
   红判据：`/api/show` digest 前后不等，或响应 `model` 不等于请求 → 红。

4. **`/api/chat` 服务端套 chat template，`final_prompt_sha256` 可能不是模型实际看到的串**  
   红判据：必须记录并校验实际发送的 `messages_sha256`；若声称 `final_prompt_sha256` 是 server-seen 但拿不到 rendered prompt → 红。更稳用 raw/generate 或 pin template。

5. **`done_reason` / `prompt_eval_count` 缺失或阈值写错**  
   红判据：缺失，`done_reason != "stop"`，或 `prompt_eval_count >= num_ctx`（或 `prompt_eval_count + eval_count >= num_ctx`）→ 红。

6. **retry 未记录，改变 repeats**  
   红判据：每 task/arm/repeat HTTP attempt != 1 且未预注册 → 红。

7. **base/arm 并发/顺序改变 server 状态**  
   红判据：实际顺序 hash != 预注册顺序，或未记录 → 红。

8. **失败 repeat 被丢，majority 分母缩水**  
   红判据：每 task/arm 有效 response != 5 → 红。

9. **直接路径仍间接写库**  
   红判据：sentinel 生产库行数变化 → 红。

10. **`message.thinking` / `tool_calls` / extra roles 未处理**  
    红判据：`message.thinking` 非空，或 messages schema 多字段 → 红。

### token 口径新增

11. **tokenizer 身份未冻**  
    红判据：`tokenizer_sha256` 不在协议，或运行时 tokenizer 不同 → 红。

12. **数字边界错：`12.5` 拆出 `2.5`，或 `2.50` 不匹配**  
    红判据：边界测试失败 → 红。

13. **多 token expected 用了 substring 而非连续序列**  
    红判据：`cat` 在 `concatenate` 被判红，或 `New York` 跨 token 匹配错 → 红。

14. **lookup / allow 豁免后门**  
    红判据：任何 task_id 在豁免表但无预注册 hash/理由 → 红；冻结后新增豁免 → 红。

15. **原话口径被当 gate**  
    红判据：token 红而原话绿但 run 继续 → 红。

16. **数值等价只做字面，漏 `5/2`、`2.5e0`、百分号/单位**  
    红判据：预注册等价表外的等值表达出现在非查找 prompt 且未判红 → 红；或明确写进限制并接受 false negative，但不能静默。
