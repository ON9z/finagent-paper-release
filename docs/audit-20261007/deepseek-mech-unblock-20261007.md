# DeepSeek 顾问：机制解拖累四问（2026-10-07）

> ⚠ 顾问输出 = 输入，⛔ 不是授权（准则 11）。

下面按四问给判决、理由、可执行下一步。先固定两条硬约束：**P1 生产库写权限未解除**；**P2 “都关”不等于批量关，必须单条**。任何设计都不能绕这两条。

---

## 问 1 · 「用户裁决型」条目被 `close_admit` 结构性关不掉

### 判决
**应该开「人裁决」证据类型，但不能把 `--probe` 当成唯一合法证据。**  
对“等一句话”的条目，`A1 必须有可跑 probe` 是范畴错误：它不是工作产物，而是外部裁决。  
同时，**人裁决证据不能是万能通行证**，必须只能用于预声明为 `decision_wait` 的条目，并且必须绑定所有者原始裁决。

### 理由
`close_admit` 的四合取本意是防“过早关”。但把“所有收口”都建模成“可复跑外部证据”，会逼出两种坏结果：
1. 真条目永远关不掉；
2. 人或 AI 为了过关，伪造一个形式 probe，腐蚀守卫可信度。

正确做法是：**证据类型分派**。  
- `work_wait` / `data_wait` / `code_wait`：继续要求可跑 probe。  
- `decision_wait`：要求“所有者裁决 token”，不再要求 probe。  
- 两种证据走同一个 `classify(entry, evidence_bundle)`，不能让 human 类型成为短路后门。

### 人裁决证据的推荐形状
条目录入时必须预先有：

```json
{
  "id": "E-123",
  "kind": "decision_wait",
  "decision_schema": {
    "question": "买 / 不买",
    "options": ["buy", "not_buy"]
  },
  "allowed_evidence": ["human_decision"]
}
```

收口时给裁决 token：

```json
{
  "entry_id": "E-123",
  "chosen": "not_buy",
  "quote": "不买",
  "source": "owner-message:2025-...:sha256:...",
  "owner_sig": "gpg:...",
  "nonce": "guard-generated-nonce"
}
```

守卫新增合取：
- `H0`：条目必须是 `decision_wait`，否则拒绝。
- `H1`：`decision_schema.options` 必须存在、有限、可枚举。
- `H2`：`chosen` 必须精确属于 options。
- `H3`：token 必须绑定 `entry_id`，满足原 `A2` 的 id 绑定精神。
- `H4`：token 必须来自所有者，不能是 AI 概括。单机里至少用 GPG 签名或所有者交互 TTY 输入；不能让 agent 自己写一句“用户选了 B”。
- `H5`：一个 token 只能关一个 id，禁止批量。
- `A3` 继续保留：收口文本不得有“待/未/下一步”等残余谓词。

### 双向喂靶，同一实现
同一个纯函数 `classify_close_admit(entry, evidence)` 必须跑这些用例：

**必须红：**
- `entry.kind = work_wait`，却用 `--decision`。
- `decision_schema` 缺失，或 options 为空。
- `chosen = "B"`，但 options 只有 `["A","C"]`。
- token quote 是 `"用户似乎倾向 A"`。
- 一个 token 试图关 `E1,E2`。
- 收口文本写 `"决定 B，待实施"`。
- token 无 owner 签名，只有 AI 生成的 summary。

**必须绿：**
- `entry.kind = decision_wait`，options `["买","不买"]`，owner quote `"不买"`，chosen `"不买"`，签名有效。
- options `["A","B","C"]`，owner quote `"选 B"`，chosen `"B"`，签名有效。

**能跑判据：**
```bash
python -m pytest tests/test_close_admit_human.py
python -m ledger.close_admit --id E-123 --decision decisions/E-123.json
```
绿例应 `rc=0` 且输出 `ADMIT`；红例应 `rc!=0`，并给具体拒绝码，如 `NOT_DECISION_WAIT`、`OPTION_MISMATCH`、`BATCH_DECISION`、`RESIDUAL_PREDICATE`。

### 我不同意你的地方
我不同意“必须坚持所有条目都有可跑 probe”。  
对等一句话的条目，继续坚持 probe 只会制造假证据。  
我也不同意把 human 类型做成通用 override；它必须被 `decision_wait + schema + owner token + 单条` 锁死。

---

## 问 2 · 阻断型 Stop 钩子误报：触发词住在文件名里

### 判决
**正确修法不是改词表，也不是补真证据，而是做“断言级匹配 + 上下文类型判别”。**  
触发词出现在文件名 / 路径 / 代码引用里，不应等价于“你做了那个断言”。  
但**不要**简单并入“歧义词 ±30 字符内必须出现进程主语”的表，因为那会对 `{"frozen": true}` 这类无进程主语的结构化断言失明。

### 理由
钩子的目标是阻断“某类断言”，不是阻断“某些字符”。  
文件名是引用对象，不是叙述断言。若它只因文件名含 `机制冻结` 就 BLOCK，这是解析层次错误。  
docstring 说“不能靠改写措辞躲”是对的；所以修法不能是让你改说法，而应是让钩子区分：
- 这是引用？路径？代码？字段名？
- 还是叙述断言？

### 推荐修法
实现一个 `hook.classify(text)`，先分词/分 span，再做断言匹配：

1. **引用 span**：反引号、代码块、URL、路径、文件名、命令行参数。
2. **结构化断言 span**：JSON/YAML key-value、SQL 字段、CLI flag、状态字段。
3. **叙述断言 span**：自然语言句子。
4. 触发词只在“叙述断言 span”或“结构化断言 span”里命中才 BLOCK；只在“引用 span”里命中则 PASS。
5. 如果同一文本里既引用文件名，又在别处断言 `机制已冻结`，仍 BLOCK。

### 关于并入“歧义词”表
**不应把它作为唯一修法。**  
可以把它降级为“自然语言歧义处理”，但必须补一个高优先级结构化检测器：

- `{"frozen": true}` → BLOCK。
- `frozen: true` → BLOCK。
- `--frozen=true` → BLOCK。
- `status = frozen` → BLOCK。
- `机制已冻结` → BLOCK。
- 只有 `docs/机制冻结声明.md` → PASS。

也就是说：  
**±30 字符进程主语规则只用于散文；结构化/无主语句式由单独规则兜底。**  
否则假阴性会出现在最危险的配置/状态断言里。

### 第三条路
有：**引用语法白名单 + 未标记文本仍严格匹配。**  
例如要求路径写进反引号或 `ref:`：

```text
见 `docs/机制冻结声明.md`。
```

钩子只剥离 `ref:` 或反引号内的引用 span。  
未标记的散文里出现 `机制已冻结` 仍 BLOCK。  
这样既不弱化守卫，也不拦正当引用。

### 双向喂靶，同一实现

**必须红：**
```text
机制已冻结。
{"frozen": true}
见 docs/机制冻结声明.md；因此机制已冻结。
```

**必须绿：**
```text
见 `docs/机制冻结声明.md`。
path = "机制冻结声明.md"
引用文件：ref:docs/机制冻结声明.md
```

**能跑判据：**
```bash
python -m pytest tests/test_stop_hook_context.py

printf '%s\n' '见 `docs/机制冻结声明.md`' | python -m hooks.stop_hook
# 期望 rc=0，PASS

printf '%s\n' '机制已冻结' | python -m hooks.stop_hook
# 期望 rc=2，BLOCK

printf '%s\n' '{"frozen": true}' | python -m hooks.stop_hook
# 期望 rc=2，BLOCK
```

### 我不同意你的地方
我不同意“补真证据”能修这个误报。  
如果全篇本来没有做那个断言，补证据不是修复，只是绕过。  
我也不同意把该词简单塞进 ±30 进程主语歧义表；那会制造阻断型守卫最怕的假阴性。

---

## 问 3 · 一个「前提已被推翻」的待办，该怎么了结

### 判决
1. **作为 T 的 ③，不该补“历史污染”哨兵。**  
2. **若确实要加哨兵，哨兵应对准真形状：口径混存、缺口径标记、下游不可分。**  
3. **T 必须被显式关成 `closed_refuted`，不能因为 ③ 原问仍在就悄悄挂着。**

### 理由
T 的原始声明是“47 万行是 100 倍错值 / 历史污染”。  
两份独立证据已推翻它。真形状是“两种口径混存、表内无口径标记、下游分不出”，规模约 1,041 万行、91.68% 整百分点序列。

因此：
- ① 不回补：已裁决，合理。因为前提倒了，回补口径未定，且会对 1,041 万行做大规模写。
- ② 重取源 vs 邻格基线：因 ① 不回补，② 对 T 已不适用。若未来要回补，应开新条目。
- ③ 历史污染哨兵：如果继续做，就是为一个已被推翻的旧形状建监控，会制造噪声，甚至把错误模型重新固化。

如果系统确实需要防护“下游分不出口径”，那是新问题，不是 T 的旧 ③。  
新哨兵应监控真形状，例如：
- 口径标记缺失率；
- 同一序列混用多口径但无 marker；
- 下游查询未按 `caliber_id` 过滤；
- 相邻百分比点序列在口径边界处异常跳变。

### T 的了结判据
T 收口记录必须包含：
- `status = closed_refuted`
- 原始声明逐字保存；
- 两份推翻证据的可复跑引用；
- 真形状描述；
- `decision_1 = no_backfill`
- `decision_2 = superseded_by_1`
- `decision_3 = reject_historical_contamination_sentinel`
- 若另立真形状哨兵，创建单独 `T'`，并在 T 的收口文本里写“T' 已创建”，而不是写“待 T' 处理”。

**能跑判据：**
```bash
python -m ledger.close_admit --id T \
  --probe 'python -m evidence.replay T --check refuted' \
  --decision decisions/T_no_backfill.json

jq -e '
  .id=="T" and
  .status=="closed_refuted" and
  .decision_1=="no_backfill" and
  .decision_3=="reject_historical_contamination_sentinel"
' ledger/T.json
```

若另立 T'：
```bash
python -m ledger.open --id T-prime --kind sentinel_wait --schema sentinel_caliber_marker
```

### 我不同意你的地方
我不同意“为了原 ③ 还给历史污染加哨兵”。  
那是给已死的前提建监控。  
也不同意因为 ③ 原问没消失就让 T 悬着；T 应关闭为“原命题被推翻”，真形状另立新条目。

---

## 问 4 · 执行序

先给总序：

1. **(b) 修 Stop 钩子误报**，若采纳。  
   理由：它是阻断型钩子，会挡住你最终报告和收口叙述。先修它，避免后面每一步都被误报打断。  
   完成判据：`python -m pytest tests/test_stop_hook_context.py` 全绿；路径-only PASS，断言/结构化字段 BLOCK。

2. **(a) 改 `close_admit`，加入人裁决证据类型**。  
   理由：问 1 那一类条目和 T 的收口都可能依赖它。  
   完成判据：`python -m pytest tests/test_close_admit_human.py` 全绿；红例拒绝，绿例 `ADMIT`。

3. **(e) 单条关闭“等一句话就能关”的条目**。  
   理由：守卫修好后，这是任务域推进。  
   完成判据：每条单独跑  
   ```bash
   python -m ledger.close_admit --id E --decision decisions/E.json
   ```
   期望 `rc=0`。**不要写循环批量关**，P2 仍在。

4. **(c) 处置 T 的哨兵并关闭 T**。  
   理由：T 的前提已被推翻，应作为 `closed_refuted` 收口；若需真形状哨兵，另立 T'。  
   完成判据：  
   ```bash
   python -m ledger.close_admit --id T --probe 'python -m evidence.replay T --check refuted' --decision decisions/T_no_backfill.json
   ```
   期望 `rc=0`；`jq` 断言 T 的 `decision_3` 为拒绝历史污染哨兵。

5. **(d) 生产库写入条目：不能自我判定为“只等人”，必须上报请求 P1 授权。**  
   你可以自判“技术预检已过”：  
   ```bash
   python scripts/migration_x.py --dry-run --assert-no-targets --assert-rollback
   ```
   期望 `rc=0`，输出 172 个 `(表, as_of)` / 759,976 行 / 3 条 DROP。  
   但你不能自判“已准备好、只等人”并关闭它。因为它缺的不是技术条件，而是所有者用自己的话点名库名 + 本次具体改动。  
   你必须上报：  
   ```text
   D 技术预检通过；目标对象不存在；回滚清单齐；等待所有者点名 <DB> 和 <change>。
   ```
   授权验证应类似：  
   ```bash
   python -m ledger.auth verify --ticket D --db <owner-named-db> --change <owner-named-change> --owner-quote <exact>
   ```
   只有该命令 ADMIT 后，才能执行生产写。执行后做 postcheck，再单条关闭 D。  
   **未授权时，D 的状态是 `blocked_awaiting_owner_named_db_change`，不是 closed。**

### 关于 (d)：我不同意你
你**能**自己判定“技术预检是否通过”。  
你**不能**自己判定“它已准备好、只等人”并把它当成可关闭或可执行状态。  
“只差写生产库”本身就是权限门，不是技术门。它必须上报。

### 关于机制占比 83% / 任务 17% / alpha 0
这大概率是力气花错了，但不要用固定比例拍脑袋。正确原则是：

- **机制是仆人，不是项目本体。**
- 每个机制改动必须绑定一个具体被阻塞的 ledger 条目；没有阻塞对象，默认延期。
- 设 WIP：一次最多一个机制项。
- 每个机制项完成后，至少推进两个任务域/alpha 项，才允许下一个机制项。
- 如果最近 N 笔记录 alpha=0，冻结非 P0 机制。  
  P0 只包括：阻断安全执行、阻断收口、权限误放行、守卫结构性关不掉。
- 问 1/2/3 属于“能解除收口阻塞”的 P0/P1，可以做；但不该继续扩展到更多机制美化。
- 做完 Q1/Q2/Q3 后，应强制转向数据/策略/alpha，否则 83% 机制占比会自我强化。

一句话：**先修会挡住收口的机制缺陷；然后单条收口；再推任务；生产写只等所有者点名。不要批量关，不要自我授权，不要为死问题建哨兵。**

---

## reasoning

我们需要回答中文。 Need address four questions, with 判决/理由/可执行下一步含能跑判据, and explicitly disagree. Need be careful about P1/P2. We are not operating on their system likely. Need conceptual. Need maybe propose designs.

Need parse problem. Single-user AI quant research system todo ledger. Owner authorized mechanism changes if not drag, authorize hooks/gates changes. Wants push all unclosed except observation/date. But hard constraints: P1 cannot write production DB except owner names DB + specific change. P2 cannot batch close entries. Owner says "close all" => must stop, return single item. Need answer Q1-4, explicit disagreements.

Need likely challenge: Shouldn't open "human adjudication" as probe? Need guard close_admit four conjuncts. User裁决条目 wait for sentence not work. A1 requires runnable probe. Need design.

We need think deeply.

Q1: close_admit prevents premature closure. Entries waiting for human decision. Need either human adjudication evidence type or insist runnable probe. In single-user system, human owner is external oracle. If guard has no route, it forces either fake probes or never close. Correct: allow a "human adjudication" evidence type, but not as generic bypass. Shape: evidence must include (1) exact adjudication quote with timestamp/source, (2) entry id and enumerable options and chosen value, (3) owner identity/signature maybe HMAC? Since single human, could require owner-authored file/record in a designated adjudication ledger with immutable hash, or CLI command requiring interactive confirmation and writes to an append-only decision log. But A1 says this process this run exit 0. Could implement `--human-decision <entry-id> --decision-file <path>`? Need not run external criteria except verify that decision exists and resolves. But this is not "谁都能关" because only owner can mint decision token. In single-user, "谁都能" maybe AI can fabricate? Need prevent AI self-authorization. Shape: two-phase: owner creates signed decision token (e.g., `decisions/<entry-id>.json` with fields schema, options, chosen option, quote, timestamp, owner passphrase/HMAC). Close guard has subguard `close_admit_human`: validates token against entry schema; decision token must be pre-registered before close attempt? Or require owner interactive TTY? Since AI can run commands? Need distinguish "human" vs agent. In a single-user system, the AI assistant should not be able to self-issue. Need an out-of-band mechanism: manual file edit by owner? But AI can write files too. Use GPG signature with owner's private key not accessible? That may be overkill. Or owner's literal words in transcript? But AI can quote. Need "逐字授权" for mechanisms, but for closure decisions maybe owner said. Hmm.

Maybe design: `--probe` remains required for work/evidence closures. Add separate `--decision` evidence type with constraints:
- It must name one of finite predeclared alternatives and the chosen one.
- It must have `decided_by: owner`, `decided_at`, `decision_ref` (message ID/URL/hash of owner utterance), and exact quote.
- The entry's body must have `resolution_schema` with allowed options and no future residue. The guard checks schema exists and chosen option in schema.
- For decisions that have downstream actions, closing the decision entry must also create a new actionable follow-up or explicitly mark "accepted no action". But A3 residual zero: can't write "待..." in closure text. But if decision implies work, closing the decision question is okay; work is separate. Need not leave "待".
- To prevent universal pass: human evidence type only valid if entry is tagged `decision_wait` and has `decision_schema`; cannot be used on `work_wait` entries. Also requires decision token minted by owner, not AI. Maybe require a challenge nonce generated by guard printed before, then owner signs/records. But single-person maybe can use `gpg --detach-sign`. If no GPG, use presence of owner in interactive stdin? AI not allowed to run with TTY? But AI could pipe. Need realistic: use append-only decision log in repo with owner's manual edits? AI can edit but policy forbids. Guard can't detect AI vs human unless cryptographic. For threat model "AI accidentally self-closing", policy + audit enough? They ask "不会退化成谁都能关". Need at least structural: not a blanket override; only schema-bound, owner-origin, audit, and cannot be used for action items.

Double靶: same implementation. Need list red/green inputs. Example entry E "买/不买"? Actually "buy / not buy" maybe decision. Red cases:
- Entry id not open unique.
- Entry not tagged decision_wait.
- No decision_schema or options not enumerated.
- Decision text says "所有者还没决定" or "待定" or future residual.
- Chosen option not in schema.
- Decision source absent/ambiguous, e.g., AI summary "用户可能倾向 A".
- Token signed by agent/no owner signature.
- Decision says "A方案" but entry options are A/B/C? Need exact.
- Batch decisions? If one token tries to close multiple ids, red (P2).
- Decision quote includes condition "如果..." not unconditional? red unless chosen conditional? Hmm.
Green:
- Entry E tagged decision_wait, schema `{question:"buy?", options:["buy","not_buy"]}`, owner decision record exact quote "不买", owner signature valid, chosen "not_buy", closure text `decision: not_buy (owner decision ref <hash>)` no future residual. `close_admit --id E --human-decision decisions/E.json` exit 0 ADMIT.
- Same for "A方案" with schema.
Need same implementation: a pure function `classify(entry, evidence)` returning ADMIT/REJECT with reason; both red/green through it. Provide test matrix. Commands? Could propose pytest. Need "能跑的判据". Maybe:
```
python -m ledger.close_admit --id E --decision decisions/E.json; echo $?
```
Expected 0 for green; for red nonzero with codes `E_DECISION_SCHEMA_MISSING`, etc.
But need not actual code. We can specify.

Need explicitly disagree: Maybe I disagree with "必须给 --probe command in same process" as universal. It should not be universal; it should be evidence-type-specific. Keep A1 for `work`/`data`/`code` closures. For `decision_wait`, probe is not falsifiable. Insisting on probe creates fake evidence/guard corruption. Also disagree with owner's "push all unclosed except observation/date" if that means closing decision-wait entries without owner decision? Actually they want push all, but P2 no batch. Need single. If decision already given, can close one by one. But if not given, cannot close. Also disagree with "机制占比过高" maybe not simply wrong; but alpha 0 in last 60 is alarming. Need ratio.

Q2: Stop hook false positive due trigger word in filename. Need correct fix. Hook matches narrative text to block certain assertions. Trigger word appears only in file name (proprietary/path part). It blocks. Docstring says can't evade by rewording. They didn't change wording;補 evidence. Need judge.

We need analyze hook design. It uses wordlist matching text. Trigger is a term that is also proper noun/path. Correct fix: tokenization / context typing: exclude spans that are code/path/file names/quoted identifiers from assertion detection, but only for that trigger? Need not weaken guard? If the trigger word in path is a filename, it is not an assertion about state. But if narrative says "机制冻结文档" maybe the filename itself is "机制冻结声明.md". The hook sees "机制冻结" and blocks. Correct is to parse markdown and skip code spans, URLs, file paths, maybe inline code? But if the filename is not in code formatting? They "不得不引用的文件名". Could be plain text. Need identify path tokens by lexical shape (contains `/`, extension, quotes?) But if filename has spaces? The example "一份「机制冻结」声明文档的名字" maybe term inside Chinese quotes and part of filename? Need robust.

Maybe correct fix: not wordlist on raw text, but assertion-level matcher: block only when trigger word participates in a predicate/claim (e.g., "机制已冻结", "we froze mechanism"), not when it is an object name/reference. Use a two-stage: extract candidate spans minus typed non-assertion spans: code spans/blocks, URLs, file paths, file names, command arguments, field names. Then match assertion patterns with subject/predicate. But false negatives? For blocking hooks, FN dangerous. Need avoid excluding malicious assertion hidden in filename? If someone says "机制冻结.md 已完成" maybe? But filename alone is not assertion. If the narrative asserts "已按机制冻结执行", the trigger in filename plus outside? Need only skip exact path tokens, not entire line. If phrase is outside path, still match. If the only occurrence is path, pass. If field name `{"frozen": true}`: that is not narrative? But hook may need block certain config assertions? Hmm.

Question 2 part 2: Alternative merge word into "ambiguous words" table requiring ±30 chars process subject to hit. But that would be blind to no-process-subject forms like `{"frozen": true}` field names. And false negatives are most dangerous for blocking guard. Should we merge? If merge, how补失明方向. Need judge.

Maybe answer: Don't merge into ambiguous-word table as described, because it weakens detection for assertion forms lacking explicit subject. Instead keep word as strong trigger, but implement exclusion/typing for non-assertion contexts, with a positive counterpart: field-name syntax `{"frozen": true}`, YAML `frozen: true`, status flags are themselves assertion tokens and must still trigger, even without process subject. The hook should use structured parsing: if trigger occurs in JSON/YAML key or boolean assignment, treat as assertion; if in path/code/quote/reference, ignore. So corrected ambiguous table should be only for ambiguous natural-language terms; structured field forms bypass ambiguity and match directly. That covers blindness. Need same red/green tests: 
- Red: narrative "机制已冻结" -> BLOCK.
- Red: `{"frozen": true}` in a config snippet? Wait if that's just a field name maybe the hook wants block? They say false negative dangerous. If hook policy wants block assertions of frozen state, then JSON field `frozen:true` is an assertion. Must block. 
- Red: path `docs/机制冻结声明.md` combined with "我们决定机制冻结" -> BLOCK due latter.
- Green: "见 `docs/机制冻结声明.md`；机制未冻结，仍可更改。" Does "机制未冻结" maybe trigger? It's negation maybe should pass? Hook blocks class of assertion maybe "机制冻结" not "未冻结"? Need not.
- Green: only occurrence is path `docs/机制冻结声明.md` and no predicate about current mechanism state -> PASS.
- Green: code span `path = "机制冻结.md"` -> PASS.
Need same implementation: one function `hook(text) -> BLOCK/PASS` used by tests.

Third path: neither weaken nor block legitimate references. Could add a "citation/decree" mode: hook sees a quoted/reference token; if blocked, require evidence? Hmm. The hook is blocking narrative. Correct third path: allow explicit reference syntax with mandatory marker, e.g., `ref:docs/机制冻结声明.md` or backticks; hook strips `ref:` spans. But if someone writes assertion outside, still block. This doesn't weaken because unmarked plain assertions still block. But if legitimate引用 not marked, can use automatic path detection. Also can require "引用谓词" e.g., "文件名是..." not assertion. But better: separate "proper noun/path registry": if trigger is in file/path corpus, exact path tokens are whitelisted. If a new path contains trigger, it's ignored only when syntactically a path, not when narrative uses. This is third path.

Need mention their docstring "不能靠改写措辞躲": correct, fix is not rewording; it's type discrimination. They補真证据 maybe good but unnecessary for false positive; however not harmful? If hook requires evidence for assertion, but there was no assertion;补证据 doesn't fix false positive. Need explicitly disagree maybe: "你补真证据" is not the right remedy if there is no blocked assertion; it may mask the hook bug. The correct fix is parser/context. But since they already did evidence, no need undo, but file issue remains for future. Also "同义句对照" is good.

Q3: Todo T original claim: 47万 rows are 100x wrong (historical contamination). Overturned by two independent evidence: table mixes two口径, no口径标记, downstream can't distinguish. Scale 1,041万 rows (91.68%) entire percentage point sequence. Three subquestions:
① 回补? decided no.
② 重取源 vs 邻格基线近似?
③ 哨兵是否补历史污染维度?
Core: if problem no longer exists, should ③ "补哨兵" be done? Need think.

T's original problem "historical contamination 100x wrong" is false. True problem is "mixed caliber, no caliber marker, downstream cannot distinguish." Sentinel for historical contamination would monitor a non-problem, creating noise. Should sentinel target true shape: detect mixed-caliber/no marker / downstream ambiguity. But maybe the true shape is not "sentinel" in same sense; it's schema/metadata/data quality gate. If no caliber marker in table, a sentinel can monitor "口径标记缺失率", "序列相邻点突变对应口径边界", "下游查询缺少口径过滤", "双口径混算告警". Need decide if do ③. Since problem itself not historical contamination, do not add historical-contamination sentinel. If any sentinel needed, it should be for true failure mode. But maybe ① no backfill, ② maybe choose? The pending T subquestions ② remains? If no backfill, maybe ② becomes moot? Actually if no backfill, choice of re-fetch source vs neighbor baseline approximation no longer needed. Should close as "not applicable, because no backfill." ③: if downstream can't distinguish, adding marker/sentinel may be worth doing, but it's a new task derived from corrected problem. The original todo T should be closed as "claim refuted; no backfill; no historical contamination sentinel; spawn new task T' for caliber marker/downstream guard if not already covered." Need not keep T open. Completion判据: there is a closure record containing original claim, two evidence refs, corrected statement, decision no backfill, explicit disposition for subquestions ②/③ (② N/A because no backfill; ③ rejected for old shape, new task if needed), and no future residual in T. But A3 says closure text no future residual. If we create new task T', that's a future residual? Hmm, closure text of T can say "T' created: id X" but "待" maybe residual. A3 forbids "待…" in closure text. Could closure say "decision: no backfill; ② superseded; ③ transferred to T' (open)。" That is residual? It points to open. But if T is about original problem, it's resolved. The new task is separate. To satisfy A3, closure text should not contain "待/未/下一步"; but can reference "created ticket T'". Is "open" a future residual? Maybe not if closure doesn't claim all work done; but A3 says拟写入收口文本里不得含指向未来的残余谓词. It might forbid "T' created". Need maybe close T with `resolution: refuted; no backfill; no historical contamination sentinel required. Caliber-mixing handled by new ticket T' (not part of T).` But "handled by T'" points future. Hmm.

Need think about A3. If T's scope includes ③, and we decide not to do historical sentinel, that's a final disposition. If we decide a new sentinel for true shape is needed, then T cannot be closed until that sentinel decision is made/done. But question asks "既然问题本身已不存在，第③问还该做吗？若该做，哨兵对准..." Could answer: ③ as originally phrased "补历史污染维度" should not be done; close it as REJECTED. But a new sentinel for true shape is a different item, not T. If they want to avoid leaving T open, close T with ③ rejected for old shape. Then optionally create T' (single item, not batch) if true shape needs monitoring. That satisfies. If "true shape" monitoring is necessary to prevent downstream ambiguity, then T's ③ should be transformed. But question asks "若该做，哨兵该对准..." Maybe yes, if adding any sentinel, target true shape. But is it required? Need judge.

We should decide: 1. Do not add "historical contamination" sentinel. The old shape is refuted. 2. If you add a sentinel, target true shape: mixed口径/no marker/downstream distinguishability. 3. Completion判据: T closure must contain evidence links, corrected statement, explicit decisions for ①②③, and for ③ either "rejected because premise refuted" or "new ticket T' with schema". T is closed only when no subquestion remains assigned to T. A separate T' can be open. But P2 no batch. Single close.

Need maybe mention ②: Since ① no backfill, ② is moot. If no backfill, choosing re-fetch vs neighbor approximation is unnecessary. Close ② as "not applicable; no write path." But if future backfill? Then new decision.

Need "true shape" sentinel: What fields? It should detect:
- `caliber_marker_missing` on rows/series where mixed calibers expected.
- `downstream_query_without_caliber_filter` using lineage/query log.
- `mixed_caliber_join` or `series_break` if adjacent value jumps ~? 
- `coverage`: 1,041万 rows / 91.68% sequences lack marker.
Need not historical contamination dimension. The old sentinel would be false monitor. It would create alert fatigue and implicitly endorse wrong model.

Need "了结"判据: A closure record with:
- `status=closed_refuted`
- `original_claim` exact; `evidence_refs` two independent (hash/paths/commands)
- `corrected_claim` exact
- `decision_1=no_backfill` with reason
- `decision_2=superseded_by_1` (or re-fetch not selected)
- `decision_3=reject_historical_sentinel`; if new sentinel, `new_ticket_id=T'` and T' has owner/schema; T closure doesn't claim T' done.
- `close_admit --id T --probe <replay evidence>`? But decision type? For T, evidence is replay of two evidence artifacts. Need command:
```
python -m ledger.close_admit --id T --probe 'python -m evidence.replay T --show corrected_claim'
```
But if human decision no backfill, maybe `--decision` for ①? Hmm. T includes decisions by owner? ①已裁决 no backfill. So close guard can use human decision token for ① and probe for evidence refs? Need maybe combine evidence types? close_admit currently all conjuncts. Could support `evidence_bundle` containing probe and human decision. Need not.

Q4: Execution order. Need sort (a) Q1 guard change if open human decision, (b) Q2 hook false positive fix if adopted, (c) Q3 sentinel disposition, (d) already 100% ready entry waiting production write, (e) other one-sentence close entries.

Need consider dependencies and constraints. P1 no production write. P2 no batch close. Need order. What first? Mechanism changes? If close guard broken, cannot close (e) until fixed. Q2 hook may block narrative about (d)/(e)? It is blocking Stop hook, may block agent from finalizing messages. If it false positives on filename, might hinder. Q3 sentinel affects closing T. (d) ready but needs owner production authorization. Since (d) cannot proceed without owner naming DB and change. We can prepare and report, but cannot write. Should not be first execution? Need order by unblocking and risk.

We need answer: (d) cannot self-adjudicate "ready, only waiting on permission" as final? You can self-assess technical readiness? But the statement "只差写生产库" includes permission gate, which is owner-owned. You can report "technical dry-run passed; awaiting owner authorization". But you cannot decide it is "ready to execute" in the sense of authorized. The guard/policy should require owner to name DB+change. So it's an escalation item, not closable. Need sort: First (a) fix close_admit to allow human decisions? But if we change mechanism while (d) waiting, maybe okay. However owner authorized mechanism changes. But "mechanism占比过高" suggests not spend too much. Need maybe order: 
1. (b) if hook false positives block all final reports, fix first because it's a stop-hook that can block communication; but only if simple and low risk. 
2. (a) close_admit human evidence type, because (e) depends on it to close one by one. 
3. (e) close one-sentence entries one at a time using new guard. This is task domain, actual progress. But wait (e) says "其余等一句话就能关" — if owner already gave sentence? The problem says "它们恰恰是在等所有者已经给出的那一句话" maybe yes. So after guard, close them one by one, P2 no batch. Need check each has exact decision token. 
4. (c) Q3 sentinel disposition: close T or create T'. It may depend on (a) if closure needs human decision/probe. 
5. (d) remains blocked pending owner P1 authorization. But if owner needs to authorize, ask/report now? Execution order maybe put (d) as "out-of-band escalation immediately" not after all? Need because it's ready and high value. But cannot do. We can mark as waiting. In sequence, include (d) as "上报/请求授权" maybe first? But actual write last after owner names DB. Need sort actual work: If (d) is ready and waiting, the next action is ask owner to authorize, but they asked to push all. However P1 cannot be bypassed. So put (d) as "blocked; do not include in autonomous sequence; report to owner". If owner gives authorization, then (d) after maybe (b) because production write could be affected by hook? Not really. But production write should be done after mechanism fixes? If (d) is data/script and no dependency on Q1/Q2. But if Stop hook false positives on filenames, final report might be blocked. So fix (b) first if it blocks communication. Then request (d) authorization. Then do (d) when authorized. But maybe owner wants "全部推完并收口" except observation/date; (d) is not closeable because needs production write. Should not try close. Need mention P2: do not batch close (e); close one by one.

Need "完成判据" for each:
(a) Guard change: tests red/green matrix pass. Command:
```
python -m pytest tests/test_close_admit_human.py
python -m ledger.close_admit --id DECISION-1 --decision decisions/DECISION-1.json
```
Expected: green rc=0 ADMIT; red rc!=0 and audit log. Also `close_admit` still rejects `--decision` on non-decision_wait.
(b) Hook fix: tests:
```
python -m pytest tests/test_stop_hook_context.py
python -m hooks.stop_hook --selftest
```
Expected: path-only PASS; assertion BLOCK; JSON field `{"frozen":true}` BLOCK if policy. Maybe `echo '引用 docs/机制冻结声明.md' | python hook.py` exit 0; `echo '机制已冻结' | python hook.py` exit 2 block.
(c) Sentinel disposition: closure record for T + optional new ticket. Command:
```
python -m ledger.close_admit --id T --evidence evidence/T_refuted.json --decision decisions/T_no_backfill.json
```
Expected rc=0; closure text contains no future residual; if new sentinel, `T'` open with schema. Or if not adding sentinel, `decision_3=reject_historical_sentinel`. Need "能跑": maybe `jq` check:
```
jq -e '.status=="closed_refuted" and .decision_1=="no_backfill" and .decision_3=="reject_historical_contamination_sentinel"' ledger/T.json
```
(d) completion判据: not "ready" by self; owner authorization. Command preflight:
```
python scripts/dry_run.py --rc0-check
```
Expected rc=0 and no target exists. But completion (actual) requires owner-authored authorization record naming DB and change. Command:
```
python -m ledger.auth check --ticket D --db prod_quant --change "apply migration X"
```
Expected ADMIT only if owner quote/token. Then execute `python scripts/apply.py --execute --db <owner-named-db>` with dry-run? After write: verify row counts? But P1: cannot write until owner names. Completion判据: 1) preflight remains rc=0; 2) owner authorization token valid; 3) apply executes; 4) postcheck row counts 759,976 etc and rollback list; 5) closure single item. But if not authorized, completion is "escalated with evidence", not closed. Need maybe "I cannot self-judge ready" because readiness includes authorization? We can judge technical readiness, not authorization-gated readiness. The guard should separate `technical_ready` from `authorized_to_write`. You can self-set technical_ready after dry-run; you must not set executable. The decision "it is ready and only waits on owner" is a report, not a closure. But can you decide? You can assert technical facts: dry-run rc=0, no target objects, rollback exists. You cannot assert P1 exception. So yes self-assess technical readiness, no self-authorize. The one who adjudicates "only waits on owner" maybe owner? Actually waiting status is objective. But "only差写生产库" is not closable; it's blocked. You must report. Need explicit: cannot close (d); can and should report with evidence and request specific authorization. That's itself a required action. P1 says exception requires owner using own words name DB + change. You cannot paraphrase or infer. So ask owner to say exact DB and change.

(e) completion判据: For each decision-wait entry E, close one at a time with human decision token. Command:
```
for e in ...; do python -m ledger.close_admit --id "$e" --decision "decisions/$e.json" || exit 1; done
```
But P2 no batch. So don't loop? The command loops but closes one by one. Is that "batch close"? P2 says cannot batch close; owner said "都关" must stop,退回单条. A loop that closes multiple may be considered batch. Better do single command per entry:
```
python -m ledger.close_admit --id E --decision decisions/E.json
```
Then review, then next. Completion: each E has rc=0, audit log, no unclosed decision_wait except those without owner decision. Need not use batch script.

Need discuss ratio: Mechanism 83%, task 17%, alpha 0 in last 60. Is this wrong? Need answer. In early-stage infrastructure, mechanism can dominate temporarily if it unblocks tasks, but if alpha 0 and mechanisms self-amplify, yes, likely wrong. However "alpha 0" could be because research tasks not logged or because system not ready. Need ratio principle. Need propose: mechanism work should be a servant; ratio should be capped by dependency and value. E.g., for every mechanism change, require a named blocked task/entry it unblocks and a target max effort (time/tokens) or stop-loss. If no alpha in N records, freeze mechanism except defects that block closing/reporting. Use gate: 
- P0: hook/permission/guard defects that block safe execution or closeout.
- P1: mechanism changes with a specific unblocked item and acceptance tests.
- P2: nice-to-have infrastructure.
Need target ratio maybe not fixed 50/50. For single quant research, if alpha 0, at least 50% effort on alpha hypotheses/data/tasks? But if mechanisms are broken, fix only P0. The owner authorized mechanism changes if not drag. But measured 83% mechanism means mechanism is drag. So set budget: e.g., next 20 records: max 1–2 mechanism items (only those that unblock ≥3 pending or prevent dangerous write), ≥50% task/alpha; stop mechanism if no alpha in 60. But "correct比例原则" not a fixed percentage; it's "mechanism marginal utility < task marginal utility, switch to tasks" with explicit cap and unblocking criterion. Use WIP limit: one mechanism item at a time, each must link to blocked ledger id(s); after that, do two task/alpha items before next mechanism. Also track "closed tasks per mechanism change" and "alpha experiments per week". For alpha 0, next actions should be research tasks, not more mechanism. But Q1/Q2/Q3 are mechanism. They are authorized because unblock closeout. Need keep minimal.

Need explicitly state disagreements:
- Q1: disagree with universal A1 requiring runnable probe for decision-wait entries. Need separate evidence types.
- Q2: disagree with merging trigger into ambiguous table with ±30 subject requirement as sole fix; it creates dangerous FN for structured no-subject assertions. Also disagree that補证据 is fix for false positive; it's not, though it's good evidence.
- Q3: disagree with doing ③ as originally phrased. Don't add historical contamination sentinel. If any sentinel, target true shape. Also disagree with leaving T open due ③; close T with rejected old sentinel and spawn separate if needed.
- Q4: disagree that (d) can be self-closed/self-authorized; can self-assess technical readiness but must report and await owner-named DB+change. Disagree with treating "都关" as permission to batch close; P2 remains. Also maybe disagree with "机制改动可随意" if it increases mechanism ratio; only do those that unblock.

Need maybe include P1/P2 throughout.

Let's structure answer:

Start with "先给总判决/约束". Then four sections. Each with 判决/理由/下一步/判据/不同意.

Need ensure every question has these. Desired oververbosity 5, but problem complex. Need enough detail. Maybe ~4000-6000 Chinese chars. We can be concise but complete.

Let's draft.

Q1 details.

Maybe introduce proposed data schema for human decision:
```
entry:
  id: E-123
  state: decision_wait
  decision_schema:
    question: "是否买入？"
    options: ["buy","not_buy"]
  allowed_evidence: ["human_decision"]
decision_token:
  entry_id: E-123
  chosen: "not_buy"
  quote: "不买"
  source: "owner msg 2025-... hash ..."
  owner_sig: "gpg:..."
  nonce: "..."
```
Close guard:
- If `entry.kind == decision_wait`: require A0, A2? A2 maybe token contains id; A3; plus H1-H5.
- H1 schema exists and finite.
- H2 token is owner-origin and not agent-generated. In single-user, use GPG or append-only owner file; if no crypto, require interactive TTY confirmation? Need recommend at least "decision token file is outside agent-writable dirs? But agent can write repo. Maybe use OS keychain. For practical, use GPG signature. If not, owner must type the exact decision in terminal; guard checks `isatty` and owner passphrase. But AI may run in terminal? It can't type if no owner. 
- H3 chosen in options.
- H4 quote/source exact; no modal "可能/建议".
- H5 no other open entries in same decision token (P2).
- H6 closure text no residual.
If not decision_wait, `--human-decision` invalid.

"Double靶" red/green same implementation. Provide table:
红:
1. E not decision_wait, token says close -> reject `NOT_DECISION_WAIT`.
2. schema missing/options not finite -> reject.
3. chosen not in options.
4. token source is AI paraphrase: quote "用户似乎选A" -> reject.
5. token closes E1,E2 -> reject batch.
6. closure text "待实施A" -> reject A3.
7. trigger? no.
绿:
1. E decision_wait, schema buy/not_buy, owner quote "不买", chosen not_buy, signature valid, closure "decision=not_buy; ref=..." -> ADMIT.
2. E decision_wait options A/B/C, owner quote "选B", chosen B -> ADMIT.
Same function `classify(entry, evidence_bundle)`. Command:
```
python -m pytest tests/test_close_admit.py -k decision
python -m ledger.close_admit --id E --decision decisions/E.json
```
Expected red rc nonzero, green 0.

Need mention A2: probe stdout+stderr must contain id. For human decision, token must contain id; same binding. A3 still.

Q2 details.

Need perhaps say "触发词住在文件名里" correct fix:
1. Not modify word list. Add lexical typing/AST for narrative. The hook should match assertions, not substrings. Steps:
   - Parse text into spans: code spans/blocks, URLs, quoted paths, file names, command args, JSON/YAML keys/values? Wait JSON field should be assertion. Need not skip JSON. Distinguish: file/path spans are references; JSON/YAML config keys are assertions if hook policy covers config. 
   - Normalize but tag spans.
   - Match trigger only in "narrative assertion span". If trigger only in `path` span, pass.
   - If trigger appears outside path, block even if same token also in path.
   - For proper nouns, maintain path/identifier whitelist? Better not whitelist by term, but by span type.
2. Ambiguous word table: Should not merge? Let's formulate: Do not make ±30 process subject the only gate. You can add ambiguity for natural-language occurrences, but structured forms bypass: if trigger appears as JSON key `"frozen"` with boolean value, YAML `frozen: true`, enum/status field, header row, SQL column, CLI flag `--frozen`, that is a claim/config assertion and must still BLOCK. Also if trigger appears in an imperative/predicate form "冻结机制"/"机制已冻结" without process subject? Hmm process subject? They said require ±30 chars内出现进程主语 to judge hit. For no-process-subject `{"frozen": true}`, subject is field, not process. So add structured detector as a separate high-priority rule before ambiguity: `structured_assertion_matcher`. Then ambiguous rule only for prose.
3. Third path: citation/reference syntax. E.g., require paths in backticks or `ref:`. Hook strips only syntactically marked references; unmarked narrative remains. This neither weakens nor blocks正当引用. But if legitimate filename not marked, auto path detection can handle. Also "evidence mode": if hook blocks, require either proof or convert to citation. But better parser.

Red/green tests same implementation:
- `echo '见 `docs/机制冻结声明.md`，未做机制冻结断言。' | hook` -> PASS (if no assertion). Wait phrase "未做机制冻结断言" contains trigger and maybe not assertion? It contains "机制冻结" as object of "断言" not state. Could pass.
- `echo '机制已冻结。' | hook` -> BLOCK.
- `echo '{"frozen": true}' | hook` -> BLOCK (if policy covers config).
- `echo '{"frozen": false}'`? If hook only blocks true? Hmm if field name itself dangerous? They said "无进程主语的写法（例如 {"frozen": true} 这种字段名形态）失明" and FN dangerous. So block true.
- `echo 'file docs/机制冻结声明.md' | hook` -> PASS.
- `echo 'docs/机制冻结声明.md 表示机制已冻结' | hook` -> BLOCK due second clause.
Command:
```
python -m hooks.stop_hook --selftest
```
Expected cases.

Need mention docstring "不能靠改写措辞躲": Agree. Fix is not rewording; it's context typing. But if hook wants to prevent evasion, it must not accept "I mention filename" as evasion. It should only ignore when syntactically reference. If someone embeds assertion in filename? e.g., filename `机制已冻结.md` and narrative says "见 机制已冻结.md" — is that assertion? No, just filename. If they want to evade by naming a file with assertion and saying "见 机制已冻结.md" maybe hook passes; but is that a real assertion? Maybe not. If policy cares about any statement of frozen state, a filename containing it isn't a statement. If they say "the file 机制已冻结.md is the policy" maybe maybe. But correct.

Q3 details.

Need maybe define new sentinel if needed:
- `caliber_presence`: every row/series has `caliber_id` or `source_caliber`.
- `mixed_caliber_detection`: rows in same series with >1 caliber and no marker.
- `downstream_guard`: queries on table must filter `caliber_id IS NOT NULL` or `caliber_id = ?`.
- `series_break`: percentage point sequences with adjacent jumps at caliber boundaries.
Do not monitor "historical contamination 100x".

Completion判据 for T:
```
python -m ledger.close_admit --id T --probe 'python -m evidence.replay T --check refuted' --decision decisions/T.json
```
But close_admit A1 demands probe rc0. Evidence replay command should return 0 and stdout contains T. Human decision token for no backfill. Closure text:
"原声明 47万行100倍错值被两份证据推翻；真形状：口径混存、无口径标记、下游不可分；①不回补（理由...）；②不适用（因①）；③不补历史污染哨兵；若需口径哨兵另立 T'。"
This contains "另立" future? A3 maybe "若需" is future residual. To satisfy A3, if no new sentinel created, closure can say "③=reject_historical_sentinel". If new T' created, T's closure references T' but maybe not "待". Need perhaps close T only after deciding T'? If T' is open, T's closure has "T' 已创建" not a residual predicate? It points to other open item but T's own subquestions all dispositioned. A3 specifically "拟写入的收口文本里不得含指向未来的残余谓词（「待…」「未…」「下一步…」）". "T' 已创建" is past tense, no future residual. Good. So closure text: "③=转移到 T'（已创建）" not "待 T' 处理". That may pass.

If no new T', closure: "③=reject: old shape refuted; no historical contamination sentinel." Good.

Need "了结"判据:
- T open count zero; closure record with `original_claim`, `corrected_claim`, `evidence_refs` two, `decision_1`, `decision_2`, `decision_3`.
- No child subquestion assigned to T remains.
- If T' exists, T' has schema/owner and T closure does not claim T' done.
- `close_admit` rc=0 for T.
- A specific assertion: `jq -e '.id=="T" and .status=="closed_refuted" and .decision_1=="no_backfill" and (.decision_3=="reject_historical_contamination_sentinel" or .new_ticket=="T'")' ledger/T.json`
Need maybe.

Q4 execution order.

Need propose exact order considering constraints.

Maybe order:
0. Freeze P1/P2: Do not write prod, do not batch close. State.
1. (b) Stop hook false positive fix first if it blocks final reports. Because it's a communication blocker and mechanism change authorized. Completion: selftest red/green.
2. (a) close_admit human decision evidence type. Because (e) and Q3 closure depend on it. Completion: tests.
3. (e) close decision-wait entries one by one. But only those with owner decision token. If some lack token, do not close; group report. Completion: per-entry `close_admit --id E --decision ...` rc=0; no batch; after each, ledger check.
4. (c) T sentinel disposition and close T. If new sentinel needed, create T' single item; then close T. Completion: T closed rc=0, T' open if any.
5. (d) production write. But since blocked on P1, the next action is not execute; it's report/request authorization. If owner authorizes by naming DB+change, then execute. Completion: preflight rc=0; owner auth token; apply; postcheck; close D.
Should (d) be before (e)? If (d) is ready and high value, but cannot do without owner. Could request authorization immediately after (b) maybe. But actual execution order: (d) is blocked, so it sits in wait queue. In sequence, include "并行：立即上报 (d) 请求授权" because owner may respond while doing a/e/c. But if strictly sort, put (d) as last executable. Need mention "上报 (d) 不是写生产库，可以且应该现在做". So execution order could be:
- (0) 上报 (d) 的技术 readiness + 请求 owner 点名 DB+change. Do not close D.
- (b), (a), (e), (c), then if授权 (d). But if owner replies, (d) maybe before e/c? It's independent. But production write should maybe happen after guard/hook fixes? If hook blocks report, fix b first. If close guard not needed for write. But maybe (d) is high value; after (b), ask owner. If owner authorizes immediately, maybe do (d) before (a)(e)(c)? But P1 needs owner. The question asks "把下面这些一起排序". We can give order with "blocked items after dependencies and authorization". Maybe:
1. (b) if adopted — unblocks honest reporting.
2. (a) — unblocks (e) and (c) closure.
3. (e) — one by one, task progress.
4. (c) — close T / spawn T'.
5. (d) — only after owner names DB+change; if authorization arrives earlier, it can jump after (b) because independent, but never before (b) if hook would block final report. 
But if (d) is "100% ready" and owner wants push, maybe should request authorization first. The actual write can be after (b). Need maybe say "排序：先做能解除阻塞的机制修复；同时/最早上报(d)；然后单条收口(e)(c)；最后/授权后写(d)。" Hmm.

Need include completion判据 for each.

(a) Command:
```
python -m pytest tests/test_close_admit_human.py
python -m ledger.close_admit --id DEC-1 --decision decisions/DEC-1.json
```
Expected: red tests fail as expected? Better: test suite all pass. Green rc=0. Red rc!=0.

(b) Command:
```
python -m pytest tests/test_stop_hook_context.py
printf '%s\n' '见 `docs/机制冻结声明.md`' | python -m hooks.stop_hook
```
Expected rc=0 PASS.
```
printf '%s\n' '机制已冻结' | python -m hooks.stop_hook
```
Expected rc=2 BLOCK.
```
printf '%s\n' '{"frozen": true}' | python -m hooks.stop_hook
```
Expected rc=2 BLOCK.

(c) Command:
```
python -m ledger.close_admit --id T --probe 'python -m evidence.replay T --check refuted' --decision decisions/T.json
jq -e '.status=="closed_refuted" and .decision_3=="reject_historical_contamination_sentinel"' ledger/T.json
```
If T' created:
```
python -m ledger.open --id T-prime --schema sentinel_caliber_marker
```
But P2 no batch; opening one okay.

(d) Command preflight:
```
python scripts/migration_x.py --dry-run --assert-no-targets --assert-rollback
# expected rc=0, 172 pairs, 759976 rows, 3 DROP
```
Owner auth:
```
python -m ledger.auth verify --ticket D --db <owner-named-db> --change <owner-named-change> --owner-quote <exact>
```
Expected only with owner token. Execute:
```
python scripts/migration_x.py --execute --db <owner-named-db>
```
Postcheck:
```
python scripts/migration_x.py --verify --expect-rows 759976
```
Close D single.
But if not authorized, completion判据 is "report sent with preflight evidence; status blocked_awaiting_owner_named_db_change". Do not close.

(e) Command:
```
python -m ledger.close_admit --id E --decision decisions/E.json
```
Expected rc=0. Repeat per E. Completion: `ledger query --state open --kind decision_wait --missing-decision` returns only items without owner decision. But no batch close.

Need ratio principle. Include in Q4 after order.

Need also mention P1/P2 in answer. P1: (d) no write until owner names DB+change. P2: (e) close one at a time; owner "都关" triggers stop and revert to single. We must explicitly say.

Potential issue: The user asks "问 DeepSeek" maybe wants answer as if to DeepSeek. We are AI assistant. We can just answer.

Need maybe include "判决" labels.

Let's craft final with sections.

Need be careful with "A2 probe stdout+stderr contains id". For human decision, H2 token contains id. That's binding.

Need maybe propose "human decision evidence type" shape with no universal pass. In single-user, cryptographic owner signature maybe overkill but necessary to prevent AI self-issue. If no crypto, at least interactive TTY. But AI may not have TTY. The owner can run close command manually. If owner wants AI to push, owner can pre-create decision tokens. Since single-user, owner can sign. Good.

Need "双向喂靶" table maybe in Q1. Let's formulate compact table with inputs and expected.

Q1 red/green:
- Red: `entry.kind=work_wait`, `--decision` -> REJECT `DECISION_NOT_ALLOWED`.
- Red: `decision_schema.options` missing -> REJECT.
- Red: chosen "B" not in ["A","C"] -> REJECT.
- Red: source quote "用户大概选 A" -> REJECT `NOT_OWNER_ADJUDICATION`.
- Red: token closes E1,E2 -> REJECT `BATCH`.
- Red: closure text "待执行 B" -> REJECT `RESIDUAL`.
- Green: `entry.kind=decision_wait`, options ["买","不买"], owner quote "不买", chosen "不买", token id E, signature valid -> ADMIT.
- Green: options ["A","B","C"], owner quote "选B", chosen "B" -> ADMIT.
Same function `classify`.

Need mention A0/A1/A2/A3: For human type, A1 replaced by H1 (valid owner token) but still "本进程本次" verify token; A2 satisfied by token id; A3 unchanged. Keep probe for non-decision entries.

Q2 red/green:
- Red: "机制已冻结" -> BLOCK.
- Red: `{"frozen": true}` -> BLOCK.
- Red: "见 docs/机制冻结声明.md；因此机制已冻结" -> BLOCK (second clause).
- Green: "见 `docs/机制冻结声明.md`" only -> PASS.
- Green: `path="机制冻结声明.md"` only -> PASS.
- Green: "我没有做机制冻结断言" maybe PASS? But contains trigger. Hook might block due "机制冻结" in "断言"? If policy blocks assertions, this is denial, not assertion. Should pass? Maybe not necessary.
Same implementation `hook.classify(text_spans)`. Ambiguous table: only for prose; structured detector runs first. If merge, add `structured_assertion_matcher` with regexes for JSON/YAML/SQL/CLI flags; those bypass ±30 subject. Also add "subjectless predicate" detector for Chinese "已冻结/冻结了/处于冻结" even without process noun? Hmm. The ±30 process subject requirement would miss "已冻结" subjectless. So supplement with predicate patterns. Then no FN.

Third path: citation spans. Use backticks/`ref:`. Hook strips only citation spans. This is not weak because unmarked prose still blocked; structured forms still blocked.

Q3: Could include table:
① 不回补: final.
② 选择重取 vs 邻格: N/A because ①.
③ 历史污染哨兵: no. If sentinel, true shape. 
Completion: T closed_refuted, not left open. If true sentinel needed, new T'. 
Need maybe mention "哨兵对准真形状" examples.

Q4: Order and ratio.

Let's compose final in Chinese.

Need maybe explicitly "我不同意你的地方" in each:
Q1: 不同意坚持 universal probe; 不同意 human decision as generic bypass.
Q2: 不同意并入歧义词表作为唯一修法; 不同意補证据能修误报.
Q3: 不同意补历史污染哨兵; 不同意因③让T悬着.
Q4: 不同意(d)可自我判定为“只等人”并关闭; 可技术自评，不可授权自裁. 不同意“都关”可批量.

Need maybe mention "机制占比过高": likely yes, but nuanced. "83% mechanism / 17% task / 0 alpha" is a smell, not a proof. If the 83% closed no tasks and no alpha, it's misallocated. Correct proportion principle: mechanism as enabler, capped by unblocked items and risk. Use WIP limit: at most one mechanism item at a time, must cite ≥1 blocked ledger item or safety incident; after it, do ≥2 task/alpha items; if alpha 0 in last 60, freeze non-P0 mechanism. P0 = permission/close/hook defects that block safe operation. P1 = unblocks ≥3 items. P2 = defer. Target not fixed 50/50; but if alpha 0, shift until alpha experiments resume. Maybe propose "next 10 records: ≤2 mechanism only Q1/Q2/Q3, ≥5 task/alpha, ≥1 alpha hypothesis touched." But be careful: Q1-Q3 are mechanism. They asked to sort them. We can say these three are justified only because they unblock closeout; after that, stop.

Need final answer maybe ~5000 Chinese chars. Desired oververbosity 5. We can be moderately detailed.

Let's write.

Potential issue: "A3 residual zero: closure text不得含指向未来残余谓词". In Q3 if we close T and create T', closure text "T' created" may be okay but has open item. A3 only forbids future residual predicates in closure text. But if closure text says "T'已建" not "待T'"; okay. But if T's scope included ③ and we say "③ moved to T'", is that a future residual? It points to T' but T' is separate. Hmm. To be safe, if we close T, we must fully decide ③ for T: either reject or accept and complete? But if we create T' for true sentinel, then T's ③ is "rejected as originally phrased; true-shape monitoring transferred to T'." Is that residual? It might be considered. But if T's original ③ "哨兵是否补历史污染维度" answer is "否". Then T is complete. The true sentinel is a new issue, not T's ③. So close T with ③=否. Then optionally open T'. That avoids residual. Good. We can state: T's ③ answer: 不补历史污染哨兵。若系统需要口径哨兵，另立新条目 T'，它不是 T 的残余。 Then T closure text can say "③=否（旧形状已被推翻）" no future. Good.

Need Q3 1: "既然问题本身已不存在，第③问还该做吗？" Answer: 作为 T 的 ③，不该做。因为它的前提是历史污染。 Do not add sentinel for refuted shape. If downstream cannot distinguish is true, that may warrant a different guard, but not T's historical contamination sentinel. Q3 2: If doing any sentinel, target true shape. Q3 3: completion.

Need maybe mention "① 不回补" and "②" because core. ② if ① no backfill, ② becomes moot. If later decide backfill, re-open new item; don't leave T open. Good.

Need Q4 (d) "我能不能自己判定它算不算已准备好、只等人？" Answer: You can self-verify technical readiness, not authorization readiness. You cannot mark it "ready to execute" under P1. You must report as blocked awaiting owner-named DB+change. The fact "only missing production write" is not a todo closure; it's a permission gate. So it is itself an escalation item. You can create a report with dry-run evidence. Do not try to close D. If owner names DB and change, then execute and close. Need emphasize.

Need maybe mention "P2: owner says 都关 ⇒ stop, return single item" in Q1/Q4. In Q1, human decision type must reject batch tokens. In Q4, close one by one.

Let's now draft final.

Need ensure "每问都要给 判决/理由/可执行的下一步（含能跑的判据）". We'll label.

Let's write final in Chinese with headings.

Potential need to include "能跑的判据" as commands. We can use placeholders. Good.

Let's produce.
