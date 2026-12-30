# DeepSeek 咨询（2026-09-29 · 第二十四轮）：**一条「死代码」条目该怎么裁**

> ⚠ 提问已**抽象化**（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。
> ⚠ 用户常设授权逐字：「**遇到待裁决、设计等问题……决策最优后执行。（我授权）**」
> ⚠ **我喂它的全是本轮当场 grep 出来的**（⛔ 非推断）。

## 我的提问（全文）

> ⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。
> 
> 【场景】单人-单机长期自动化系统（Python）；一个 Agent 做维护；一个人是唯一裁决者；
> ⭐ **人刚刚给了常设授权**：「遇到待裁决、设计等问题，你先分析 → 顾问 → 深度思考 → **决策后执行**」✓
> 
> ════ 一、这条待裁项是什么 ════
> ⭐ 一条账本条目，**正文只有一句**：「某函数是不可达死代码（**某属性 `X` 从未赋值**）」✓
> ⚠ 它列的【做完判据】是二选一：
>   ⭐ **⑴ 删掉那条不可达分支**（判据 = `grep -c "self\.X"` **归零** 且 那个函数的调用仍在）
>   ⭐ **⑵ 给它赋一个真值并说明语义**（判据 = `self.X` **有赋值点** 且 有一条测试断言那条路径真的会走）
> ⚠ **而它自己写「本笔⛔ 不动（改交易链路 ⇒ 归用户点名）」** ⇒ ⭐ **现在归我了** ✓
> 
> ════ 二、我当场 grep 出来的（⚠ 全部实测，⛔ 非推断）════
> ⭐ **`self.X` 在被怀疑的那个类里【只命中 2 处，而两处都是另一个方法 `self.X_something(...)`】**（⚠ **同名前缀的另一个方法**，⛔ 不是该属性）✓
> ⭐⭐ **而那条路径真正用的是 `obj.X.commit()`** —— ⚠ `obj` 是**传进来的另一个对象**（⛔ 不是 `self`）；
>   ⭐ **调用点也是 `obj.X.commit()`** ✓
> ⭐⭐ **而 `obj.X` 【有赋值】**：那个对象的类里逐字 `self.X: Session = get_session()` ⇒ ⭐ **那条路径【能跑】** ✓
> ⚠ 另：全仓搜那个属性名，**那个类是唯一一个没有赋值点的**（⚠ 而它也不用它）✓
> 
> ════ 三、我的判断（⚠ 请你压力测试）════
> ⭐ **本条判据【指错了对象】** ⇒ ⚠ **「不可达死代码」这个结论【未被它的判据支撑】** ✓
> ⚠ 而 **「真的不可达」这种事【本来就难判】** —— ⭐ 我搜到的公开材料里，
>   能被机器判的**只有语法级**（🌰 return 之后的语句）；⭐ **语义级（「这条路径会不会被走到」）
>   需要全程序分析，且一般不可判定** ⇒ ⚠ **所以我倾向：⛔ 不要声称「它不可达」** ✓
> 
> ════ 问题 ════
> 【Q1】⭐⭐⭐ **这条该【撤回】，还是该【补证据】，还是【改成别的形状】？** ⚠ 请**选一个 + 给判据**（⛔ 不接受「看情况」）。
>   ⚠ 若选「补证据」：⭐ **在一个不可判定的问题上，「证据」长什么样才算够？**
> 【Q2】⭐⭐ **「不可达死代码」这类断言，在本场景（单人、无 CI、只有文件系统）里，
>   该怎么写才【可复跑 + 不会被下一轮推翻】？** ⚠ 请给形状（🌰 是不是该改成
>   「**在 N 条已知入口里，没有一条走到它**」+ 列出那 N 条？）✓
> 【Q3】⚠ **这条的【老账】**：⭐ 它已经挂了很久，而**它卡住的原因**是「判据指错对象 + 改动归用户」
>   ⇒ ⭐ **请给一个不依赖「有人来改代码」的收口形状** ✓
> 【Q4】⚠ **为假条件**：什么观察会证明「撤回它」是错的？
> 
> ════ 共同约束 ════
> · ⛔ 不接受「要天天盯」· ⛔ 不接受「靠人自觉」· ⛔ 不许静默降级。
> · ⚠ 我已付代价：「**一条存在但不在任何自动通路上的断言 = 不存在**」·
>   「**判据的粒度不得粗于事实的粒度**」·「**只给诊断不给判据的条目【结构上永远关不掉】**」·
>   「**存在 ≠ 有意**（代码库是沉积层，⛔ 注释不算设计证据）」。

### 结论（`content`）

**结论：Q1 选【改成别的形状】。**  
= 撤回“不可达死代码”断言；保留为可复跑 `OBS` 观察项。⛔ 不补“不可达”证据，因为那需要全程序/不可判定。

---

## Q1 判据 + 动作

**动作：**
```yaml
原条目:
  status: withdrawn
  reason: 判据指错对象；实际路径用 obj.X，不是 self.X；obj 类有 self.X 赋值；不可达不可判定；不改交易链路
  superseded_by: OBS-xxx
  evidence: evidence/L-xxx.audit.json
```

**新条目形状：**
```yaml
id: OBS-xxx
type: observation
claim: "类 C 不读写 self.X；路径用 obj.X；obj 类有 self.X 写点"
not_claim: "某函数不可达/死代码"
close_condition: >
  python -m audit.attr_refs --class C --attr X --json
  输出满足：self_reads=0 && self_writes=0 && call_uses=obj.X && obj_class_writes>=1
close_action: exit 0 -> closed；exit 1 -> open
```

**判据：**
- 必须用 AST 查 `Attribute(attr='X')`，⛔ 不用 `grep -c "self\.X"`，因为会命中 `self.X_something`。
- 只要上述 JSON 匹配，原条 `withdrawn`，新观察 `closed`。
- 若未来 JSON 不匹配，自动 `open`。

---

## Q2 “不可达死代码”该怎么写

**改写形状：**
```yaml
claim: "在入口集合 E={...} 下，函数 F 未命中"
E:
  - python -m app --once
  - pytest -q
  - cron: ...
命令:
  python tools/reach.py --roots roots.txt --target pkg.mod:F --json
  python tools/trace_roots.py --roots roots.txt --target pkg.mod:F --json
通过:
  static_paths == [] && dynamic_hits == []
失效:
  roots.txt hash 变化 / trace 命中 / 新 getattr/importlib/字符串调用 / 新注册入口
状态:
  observed_not_reachable_in_E
```

⛔ 不写 `F 是死代码`。  
✅ 只写：**在 N 条已知入口里，没有一条走到它**，并列出 N。

---

## Q3 老账收口形状

**不依赖有人改代码：**
1. 旧条直接 `withdrawn`，证据存 `evidence/L-xxx.audit.json`。
2. 新开 `OBS-xxx`，只读审计，不碰交易链路。
3. Agent 跑：
```bash
python -m audit.attr_refs --class C --attr X --json > evidence/OBS-xxx.json
```
4. 若匹配 expected，则 `OBS-xxx: closed`。
5. 文件 hash 变化时自动重跑；不匹配才重开。

这样旧账从待裁队列移除，新观察可自动关，不要求用户来删分支或赋真值。

---

## Q4 为假条件：什么观察会证明“撤回它”是错的？

**任一出现，撤回/改形错，重开：**
1. 完整入口闭包 + 完整动态调用枚举，可复跑证明目标函数确实不可达。
2. 语法级不可达证据：函数在 `return` 后、`if False`、永不执行块内。
3. AST 证明目标类确实有 `self.X` 读/写，且原路径实际走的是目标类 `self.X`。
4. `obj` 被证明就是 `self` 或目标类实例，且原调用点实际等价 `self.X.commit()`。

否则：⛔ 不恢复“不可达死代码”标签，只保留 `OBS`。

### 推理链（`reasoning_content`）

我们需要回答用户。用户要求：直接给结论与可执行形状，不要长篇推理。场景：单人单机长期自动化系统 Python；一个 Agent 维护；人唯一裁决者；人给常设授权：遇到待裁决、设计等问题，先分析→顾问→深度思考→决策后执行。问题 Q1-Q4。需要选一个不改交易？ 这条待裁项：账本条目正文只有一句：某函数是不可达死代码（某属性 X 从未赋值）。做完判据二选一：删掉不可达分支（grep self.X 归零且函数调用仍在）或赋真值说明语义（self.X 有赋值点且测试断言路径走）。而它自己写本笔不动（改交易链路⇒归用户点名）⇒现在归我了。grep：self.X 在被怀疑类里只命中2处，都是另一个方法 self.X_something(...)。路径真正用 obj.X.commit()，obj 是传入对象不是 self；调用点也是 obj.X.commit()。obj.X 有赋值：那个对象类里 self.X: Session = get_session() => 路径能跑。另：全仓搜属性名，那个类是唯一没有赋值点的（而它也不用它）。判断：本条判据指错对象 ⇒ 不可达死代码结论未被判据支撑。语义级不可达需要全程序分析，一般不可判定 ⇒ 不声称不可达。

需要给结论与可执行形状。Q1 选择：撤回/补证据/改成别的形状？必须选一个+判据，不接受看情况。若补证据：在不可判定问题上证据什么样够？ 我认为应选“改成别的形状”（撤回原断言，另立可复跑的弱断言/观察项）。理由：原断言对象错，判据不支撑，且不可判定。不能补证据足够证明不可达；需改为“在 N 条已知入口中未观察到/静态未引用”或者“未赋值点+未使用”之类可查事实。Q1 结论：撤回“不可达死代码”这个断言；同一账本条目改形为“某类缺少 self.X 赋值点，但该类不读写 self.X；实际路径使用传入 obj.X”。判据：grep 全仓和 AST 查询。可执行形状：ledger 条目状态从 open -> withdrawn? 或者 superseded_by? 需给判据。用户问“这条该撤回，还是该补证据，还是该改成别的形状？” 选一个。可以选“撤回原断言 + 新建可复跑观察项/不关旧？”。但 Q3 要给不依赖改代码的收口形状。撤回原条目可能是收口。但 Q3 老账：它挂很久，卡住原因判据指错对象+改动归用户。给不依赖有人改代码的收口形状。那么撤回/改形为“事实记录”自动关闭？ 要具体。

需要可执行形状。可以定义账本条目类型和判据。比如：
- 原条目 ID 标记 `withdrawn`，reason=判据对象错；附 `evidence_ref` 到本次 grep/AST 输出；不再追踪。
- 另开 `observation` 条目（非待裁/非行动），标题：“类 C 无 self.X 赋值点；本类路径不访问 self.X；跨对象访问 obj.X 有赋值”。判据：`python -m tools.audit_attr_usage --class C --attr X` 输出 JSON: `{class_def_assign:0, class_def_read:0, other_obj_assign:1, callsite:...}`。若该 JSON 再复跑一致，则状态 `closed/observed`；若发现 class C 访问 self.X，则重开为待裁。这样不依赖改代码。
- 原条目的“不可达”断言不能保留，因为不可判定且对象错。

Q2：这类断言在本场景怎么写才可复跑+不会被下一轮推翻？ 给形状：不要写“不可达死代码”，写“在 N 条已枚举入口下，静态调用图/运行时 trace 未命中该函数”。 形状：
  ```
  claim: FUNC F 在入口集合 E={e1..eN} 的静态调用闭包中不可达
  scope: E 枚举 + commit hash + Python version + 分析器版本
  evidence:
    - 静态：从 E 做 AST 调用图，F 不在闭包内；命令 `python -m audit.reachable --roots roots.txt --target pkg.mod:F --output json`
    - 动态：跑入口 smoke，coverage/trace 未命中 F；命令...
  falsifier: 新增入口或动态调用（getattr/importlib/字符串）会推翻；因此状态不是“死代码”，而是“在 E 下未观察到可达”
  expiry: 当 E 变化/新入口/动态调度变化时自动重开
  ```
  判据：JSON 输出 `reachable=false`, roots hash, target location。可复跑命令。避免被下一轮推翻：限定范围、包含 falsifier、证据与结论同粒度、用“未观察到”而非“不存在”。若无法枚举全部入口，只能写“未发现引用”或“无静态引用点”而非不可达。可接受：`grep -R "F("`? 但动态调用难。需要文件系统无 CI，单人。可以用本地脚本输出 JSON 存盘，哈希。无需 CI，但 agent 可跑。

Q3：不依赖有人改代码的收口形状。原条目老账。可执行：对原条目做“撤回/改形”。步骤：
1. 写一个 `ledger resolve` 命令？ 或手工形状。状态机：`open -> withdrawn` 允许因为“判据对象错”关闭，不需要代码改动。判据：附上 `grep/AST` 证据文件 + 原条目的两个判据均未成立？ 但要小心：原条目判据之一 grep self.X 归零？ 实际 self.X 命中 2 处是 self.X_something，grep -c "self\.X" 会命中 2? 因为 self.X_something 包含 self.X。如果严格 `grep -c "self\.X"` 会命中 2，不归零。但判据是删掉分支后归零？ 不是。另一个赋真值要求 self.X 有赋值点且测试断言路径走。被怀疑类没有赋值点。所以原条目的两个判据都不可达成？ 实际路径用 obj.X 有赋值。因此原判据错对象。撤回不需要改代码。
2. 新建“事实观察”条目，状态可为 `closed`，判据是复跑审计输出与记录一致。如果未来代码变化，脚本会检测到并自动重开。例如：
   ```
   id: OBS-... 
   title: C 类不读写 self.X；路径用 obj.X，且 obj 类有赋值
   close_condition: `python tools/audit_attr.py --class C --attr X --json` 输出 class_def_read=0, class_def_write=0, call_path_uses=obj.X, other_def_write>=1
   close_action: 运行上述命令，保存 JSON 到 ledger/evidence/OBS-....json；若 exit 0 则 closed。若未来 exit 1，自动 open。
   ```
   “不依赖有人来改代码”的收口：旧条撤回，新观察用只读脚本自动判 closed；不要求删代码或赋值。因为原行动需要改交易链路，归用户；但撤回是账务动作，Agent 可执行？ 人已授权决策后执行，但改动交易链路归用户。撤回/改形不改代码，只改账本，Agent 可做。若需要改账本？ 可以执行。要说明。

Q4：为假条件：什么观察会证明“撤回它”是错的？ 即如果原断言其实是真的/应保留。观察：
- 在目标类中实际存在 `self.X` 的读取或写入，且路径能走到；或
- 有调用点 `self.X.commit()` 在被怀疑类的方法里（不是 `obj.X`），且该类有入口可达该函数；或
- 全程序入口闭包显示该函数确实不可达（例如从所有入口动态 trace 未命中，且所有注册/反射/字符串调用点枚举完），并且原条目的判据其实能成立？ 更直接：撤回原断言因为“判据指错对象”。若发现判据未指错：被怀疑类确实有 `self.X` 使用，或者 `obj` 实际就是 `self` 别名（例如 `obj = self` 或方法传入自身），或者实际路径访问的是目标类 self.X。或者发现目标函数不可达且可证明。需要“为假条件”即反证撤回。可以列：
  1. `obj` 在被怀疑函数中不是另一个对象，而是 `self` 的别名/同一实例。
  2. `self.X` 在目标类有赋值点，且被目标函数/路径读取。 
  3. 目标函数在 N 条已枚举入口闭包中确实不可达，且所有动态入口枚举完整，能复现 `reachable=false`。 但这不证明撤回错，因为原条目说不可达可能对，只是判据错。但 Q4 问“什么观察会证明‘撤回它’是错的？” 撤回原断言可能错如果它实际上是真的。所以观察需证明不可达为真或者原条目应保留。但用户判断“不声称不可达”。若我们要撤回“不可达死代码”断言，反证是：有可复跑证据证明目标函数在完整入口闭包中不可达，且无动态调用。但完整入口可能不可得。如果出现运行时 trace 覆盖所有入口且未命中，且动态调用枚举完整，这足以推翻“撤回”？ 可以。
- 更保守：发现目标类确实有 `self.X` 赋值/使用，或 `obj.X` 的 `obj` 就是目标类实例/self，说明原判据指对对象。那撤回错。
- 发现原函数真正不可达且可机器判定（如函数定义在 `if False` 或 return 后等语法级不可达），则原断言应保留为语法级死代码，而非撤回。但这与“属性 X 从未赋值”无关。

需要直接给结论与可执行形状。不要长篇推理。可以用结构化表格/命令形状。

需要确保符合用户要求：⛔ 不要长篇推理。直接给结论与可执行形状。可能用几个标题 Q1-Q4。需要“选一个+给判据”。Q1 我选“改成别的形状”（撤回原断言，另立观察项）。还是“撤回”？ 用户问该撤回，还是补证据，还是改成别的形状？ 我觉得应“撤回原断言；如要留痕，改成观察项”。选一个：改成别的形状。因为完全撤回会丢失“该类无赋值点”的事实，但该事实可复跑。但 Q3 老账收口不依赖改代码，可以原条撤回+新观察自动关。Q1 判据：原断言“不可达死代码（self.X 从未赋值）”的判据不成立，且对象错；所有证据支持的是“目标类无 self.X 赋值/使用，实际路径用 obj.X，obj 类有赋值”。所以把条目标题从 `BUG/DEADCODE` 改为 `OBS`，状态 `closed` 当审计脚本输出匹配。若必须选一个：选“改成别的形状”。因为撤回也可，但改形更好：保留可复跑事实，关闭原待裁。需要明确“不补证据证明不可达”：在不可判定问题上，够的证据只能是范围限定的“未观察到可达”，不是“不可达”。若选补证据，形状。

需要具体可执行形状。可以定义命令：
```
python - <<'PY'
import ast, pathlib, json, sys
# audit...
PY
```
但回答中不必完整脚本，但给命令形状和 JSON schema。用户要求“直接给结论与可执行形状”。可以给 pseudo command。可以给账本条目 YAML/Markdown 形状。

需要处理“grep -c self.X 归零” 判据：因为 `self.X_something` 会命中 `self.X`。所以判据粗于事实。要指出 `grep -c "self\.X"` 不是属性引用，必须 AST 或正则加词边界 `self\.X\b(?!_)`。可执行：用 AST 精确匹配 `Attribute(attr='X')` 且 `value` 是 `Name('self')`。这也是“判据粒度不得粗于事实”。可给命令：
```
python -m audit.attr_refs --file path --class C --attr X
```
输出 JSON:
```
{"class":"C","attr":"X","self_writes":0,"self_reads":0,"self_prefixed_methods":["X_something"],"other_obj_writes":1,"call_path":"obj.X.commit()"}
```
判据：`self_reads=0 && self_writes=0`。但这不是不可达。

Q2 形状：
```
claim: "F 在入口集合 E 的静态调用闭包中不可达"
not_claim: "F 是死代码"
scope_hash: commit + roots.txt hash + analyzer version
evidence:
  static: reachable.py --roots roots.txt --target pkg.mod:F --json
  dynamic: trace_smoke --roots roots.txt --target pkg.mod:F --json
pass: reachable=false && dynamic_hits=0
falsifier: E 新增、动态调用、反射、插件注册、字符串 import、测试入口未列、eval/exec
status: observed_not_reachable_in_E
expiry: roots.txt hash 变化 -> 自动重开
```
这满足可复跑+不会被下一轮推翻？ 限定范围所以下一轮只能补充入口推翻，但那是 falsifier，不是意外。用“在 N 条已知入口里没有一条走到它”+列出 N。 对，用户猜测这个。我们确认。

Q3 收口形状：
- 原条目：`status: withdrawn/superseded`，`close_reason: 判据对象错；不可达不可判定；不改交易链路`。需要判据：附证据文件 `evidence/ledger-<id>.json` 且审计输出满足：目标类 `self.X` 读写=0；调用点用 `obj.X`；`obj` 类 `self.X` 写=1。然后 Agent 可执行（只改账本）。
- 新观察条目：`type: observation`，`close_action: 运行 audit --json`，`close_condition: JSON 与 expected 字段一致`。它不依赖有人改代码；只要脚本可运行，Agent 自动 close。若未来不一致，自动 open。这解决了老账。需要写“旧条不再挂；从待裁队列移除”。

Q4 为假条件：
- 撤回错如果发现以下任一：
  1. `obj` 是目标类实例/self 别名，或调用点实际 `self.X.commit()`。
  2. 目标类存在 `self.X` 赋值/读取，且被目标函数路径使用。
  3. 目标函数在完整入口闭包中可复跑不可达，且动态入口枚举完整，支持原“不可达”断言。
  4. 语法级不可达（如 `if False` 分支）且原条目应保留为死代码。
  或者更精确：如果审计脚本在目标类找到 `self.X` 写或读，或者从入口闭包到目标函数有路径，或者 `obj` 类无赋值，那么原判断（撤回/改形）为错。用户问“什么观察会证明‘撤回它’是错的？” 撤回它指撤回原条目的“不可达死代码”断言。若观察到原断言真，撤回错。所以列反证。

需要确保“⛔ 不许静默降级”。我们在改形时明确：不是降级成“未观察到”然后忘掉；而是 scope、falsifier、expiry 明确。若不能证明不可达，就不能保留不可达标签。

需要“直接给结论与可执行形状”。可以开头给总结论。然后 Q1-Q4 简短。

可能需要提供“账本条目 YAML”形状。例如：

```
# 原条目
id: L-xxx
status: withdrawn
superseded_by: OBS-xxx
close_reason: 判据对象错；目标类无 self.X 读写；实际路径 obj.X；obj.X 有赋值。不可达不可判定，不保留“死代码”断言。
evidence: ledger/evidence/L-xxx.json
closed_at: 运行 audit 得 exit 0

# 新观察
id: OBS-xxx
type: observation
title: 类 C 不使用 self.X；路径用 obj.X，且 obj 类有赋值
close_condition: `python tools/audit_attr_refs.py --class C --attr X --path ... --json` 输出满足 self_reads=0 && self_writes=0 && call_uses=obj.X && other_writes>=1
close_action: 运行上述命令；exit 0 -> status=closed；exit 1 -> status=open
not_a_claim: 本项不声称任何函数不可达
expiry: 文件 hash 变化时重跑
```

但“close_condition” 是运行时脚本输出，agent 可执行。这符合“不依赖有人来改代码”。但若脚本需要维护？ 可以写为一次性 audit 命令。

可以给“判据必须用 AST，不用 grep”：
```
grep -c "self\.X" 会命中 self.X_something，不可用。
```
具体命令：
```
python -m audit.attr_refs --class <C> --attr X --json
```
期望：
```
{"self_reads":0,"self_writes":0,"self_prefix_calls":["X_something"],"obj_attr_call":"obj.X.commit()","obj_attr_writes":1}
```
不过 `obj.X.commit()` 不是赋值，`obj` 类有 `self.X: Session = get_session()`。审计脚本应检查 `obj` 类型。可设 expected。

需要“可复跑 + 不会被下一轮推翻”。注意“不会被下一轮推翻”只能通过限定 claim。例如写“在当前 commit + 入口集合 E 下未观察到可达”。如果下一轮新增入口，那不是推翻，而是 scope 变化，自动重开。要说明“状态机：E hash 变化 -> 重新验证，不把旧结论当永恒”。

Q1：若选“改成别的形状”，判据：
- 原断言关闭条件：`audit` 输出证明“原判据指错对象”：目标类 `self.X` 读写 0；`self.X_something` 不算；实际调用 `obj.X.commit()`；`obj` 类写点 >=1。
- 改形后新条目关闭条件：上述 JSON 与 expected 一致，且原条目状态 `withdrawn`。 
- 不补证据证明不可达，因为要全程序且不可判定；若一定要写可达性，只写 scope 限定。

Q2：给形状，可包括 N 条入口列表。例如：
```
claim: "在 E = {pytest tests/test_a.py, python -m app --once, cron_entry:...} 下，F 未命中"
evidence:
  roots.txt 列出 E
  python tools/reach.py --roots roots.txt --target pkg:F --json
  python -m trace --count --file trace.out ... 
pass: reachable_paths=[] && dynamic_hits=0
falsifier: roots 变化 / trace 命中 / 发现 getattr/importlib/字符串调用 / 新插件注册
```
“不可达死代码”这类断言应写成：
```
在 N 条已知入口里，没有一条走到它。N=...
```
并列出 N。不要写“死代码”。如果无法列 N，写“未发现引用点”并附命令；但这不是不可达。

Q3：老账收口形状：
- 立即执行：原条目 `withdrawn`，原因“判据对象错 + 不可判定 + 改动归用户”。证据：本次 grep/AST 输出。 
- 不要求改代码。 
- 新观察自动关闭。 
- 如果以后有人改代码，不影响账本；文件 hash 变化触发重跑。
需要“不依赖有人来改代码”的收口形状。 可以给一个命令：
```
python tools/ledger_resolve.py --id L-xxx --withdraw --evidence evidence/L-xxx.json
python tools/ledger_observe.py --id OBS-xxx --check "python tools/audit_attr_refs.py ... --json" --expected expected/OBS-xxx.json
```
Agent 可执行。或者手工更新 YAML。但“可执行形状”最好给命令。

Q4：为假条件：
- 若 `audit_attr_refs` 在目标类发现 `self.X` 读/写 -> 撤回错。
- 若 `obj` 实际是 `self` 或目标类实例 -> 撤回错。
- 若入口闭包到目标函数有路径，且该路径使用 `self.X` -> 原断言可能对/应改判。
- 若发现语法级不可达（如 `return` 后）且函数在不可达块内 -> 原“不可达死代码”可保留，撤回错。
- 若完整动态 trace 所有入口且目标函数命中 -> 不可达假。
Wait Q4 asks "什么观察会证明“撤回它”是错的？" If we withdraw original, wrong if original is true. So observations proving original true. But we argued impossible generally. But can list: 完整入口闭包 + 动态 trace 未命中 + 所有动态调用枚举完整 + 目标函数无任何引用。 这是证明撤回错（应保留不可达）。 但“完整”很难。 可以写“只有在以下任一发生：...”。 如果只是发现目标类有 self.X 赋值/使用，那不证明不可达，但证明原判据对象对。撤回原因（判据指错对象）错。 所以是反证撤回理由。 用户问“为假条件”可能指 falsifier for the withdrawal decision. 可以给观察列表。

需要小心：原条目的判据之一是“给它赋一个真值并说明语义” （self.X 有赋值点且测试断言路径走）。实际 `obj.X` 有赋值，但 `self.X` 在被怀疑类没有。若未来给目标类 `self.X` 赋值，并且测试断言路径走，那么原条目判据 ⑵ 可能达成。但原条目说的是“某属性 X 从未赋值”，如果目标类不是实际使用类，那么给它赋值没意义。反证撤回错：如果目标类确实需要 `self.X` 但未赋值，实际路径使用 `self.X`，则原断言对。若 `obj` 是传入对象且其类有赋值，原断言错。

需要“直接给结论”。可以开头：
```
结论：选【改成别的形状】= 撤回“不可达死代码”断言；保留为可复跑观察项。判据：AST 审计输出显示目标类 self.X 读写=0，调用点 obj.X.commit()，obj 类 self.X 写=1；原条 withdraw；新条 OBS close。⛔ 不补“不可达”证据。
```
然后 Q2 等。

需要控制长度，但可以适当详细。用户要求不要长篇推理，但需可执行形状。可能 1000-1500 字？ Desired oververbosity 5. 可以。

需要确保中文。使用 emoji 可呼应。避免长篇推理。可以分节。

可能还需要处理“常设授权”和“改动归用户”的边界：Agent 可改账本、可运行审计、可关闭观察；不可改交易链路。撤回原条目不需要改代码。若需要改代码，留用户点名。所以 Q3 收口形状就是这个。

可以定义“原条目的关闭动作”：
```
动作：把原条目标记 `withdrawn`，不删除历史；新增 `OBS`。不修改任何 Python 业务代码。
判据：`ledger/evidence/L-xxx.json` 存在，且 `audit_attr_refs` 命令 exit 0/expected match。
```
但“原条目标记 withdrawn” 本身是账本修改。Agent 已授权决策后执行。符合。

可复跑命令形状：
```
python tools/audit_attr_refs.py --module pkg.mod --class C --attr X --json > evidence/L-xxx.json
```
期望：
```
{
  "class_self_X_reads": 0,
  "class_self_X_writes": 0,
  "self_X_prefix_methods": ["self.X_something"],
  "callsite": "obj.X.commit()",
  "obj_class_self_X_writes": 1
}
```
判据：`class_self_X_reads==0 && class_self_X_writes==0 && obj_class_self_X_writes>0`。这不证明不可达，只证明原判据对象错。

对于 Q2 的可复跑形状：
```
claim: "在入口集合 E 下未命中 F"
E = roots.txt:
  - python -m app --once
  - pytest -q
  - cron entry: ...
命令:
  python tools/reach.py --roots roots.txt --target pkg.mod:F --json
  python tools/trace_roots.py --roots roots.txt --target pkg.mod:F --json
通过:
  static_paths==[] && dynamic_hits==0
存储:
  evidence/reach_<commit>_<roots_sha>.json
失效:
  roots_sha 变化 / 文件变化 / 新动态调用点 / trace 命中 -> 自动重开
```
“不会被下一轮推翻”因为结论限定在 E+commit；若 E 变，条目自动重算，不是被推翻。

Q3 可执行：
```
ledger:
  L-xxx.status: withdrawn
  L-xxx.reason: 判据对象错；不可达不可判定；不碰交易链路
  L-xxx.evidence: evidence/L-xxx.json
  L-xxx.superseded_by: OBS-xxx
OBS-xxx:
  type: observation
  close_condition: 运行 audit_attr_refs 且 JSON 匹配 expected/OBS-xxx.json
  close_action: exit 0 -> closed；exit 1 -> open
  not_claim: 不声称不可达
```
这样老账关闭，不需要有人改代码。

Q4 为假条件：
```
任一发生 => 撤回/改形错，重开：
1. AST 在目标类发现 self.X 读或写。
2. obj 是 self 或目标类实例，或调用点变成 self.X.commit()。
3. 目标函数在 roots 闭包中有路径，且路径访问 self.X。
4. 完整动态入口 trace 命中目标函数，且路径需要 self.X。
5. 语法级不可达证据（如 return 后/if False）支持原“死代码”断言。
```
注意 4 是证明不可达假，不是撤回错？ Wait if dynamic trace hits target function, then original "unreachable" false, so withdrawing is correct, not wrong. So Q4 should be observations that prove withdrawal wrong = original true. So don't include dynamic hit. Include dynamic miss? If complete dynamic trace miss and static complete no path, original true; withdrawing wrong. Let's correct.

Q4: 什么观察会证明“撤回它”是错的？ 撤回它 = 撤回“不可达死代码”。如果观察到原断言为真，则撤回错。观察：
- 目标类确实有 `self.X` 使用/未赋值，且路径使用它。
- 或者完整入口闭包 + 完整动态调用枚举显示目标函数不可达。
- 或者语法级不可达（如 `return` 后）证明函数不可达。
但原断言还包括“某属性 X 从未赋值”。所以反证：
  1. 目标类存在 `self.X` 读取，且无赋值，路径会走到。
  2. `obj` 实际是目标类/self，调用点实际 `self.X.commit()`，且 `self.X` 无赋值。
  3. 有可复跑证据：从所有入口闭包不可达（静态+动态完整）且无动态调用。
  4. 语法级不可达。
如果只是发现目标类有 `self.X` 赋值，那么原“从未赋值”假，撤回对。所以不要。

但用户问“为假条件：什么观察会证明「撤回它」是错的？” 可以答：
```
若出现：目标类路径实际读 self.X 且无赋值；或 obj 被证明就是目标类实例；或完整入口闭包证明目标函数不可达。任一 => 撤回/改形错，重开。
```
需要“完整入口闭包证明不可达”实际上很难，但可以写。

可以提“不声称不可达”不是静默降级：状态写 `withdrawn`，新条 `observation`，不是 `verified_deadcode`。若无法证明，不保留标签。

需要可能给“判据粒度不得粗于事实的粒度”：用 AST 精确属性，不用 grep `self.X` 因为会命中 `self.X_something`。 在 Q1/Q2 中强调。

需要“存在≠有意”：不因该类没赋值点就认定有意，不因代码存在就认定设计。所以新观察不推断意图。

可以加“执行顺序”：
1. 运行 `audit_attr_refs` 存证。
2. 原条 `withdrawn`。
3. 新增 `OBS` 并运行检查，若匹配则 `closed`。
4. 若 Q4 任一出现，自动 `open`。

这直接可执行。

需要确保没有“看情况”。Q1 明确选“改成别的形状”。 Q2 给形状。 Q3 给收口。 Q4 给反证。

可能还需要回答“补证据：在不可判定问题上，证据长什么样才算够？” 我们选改形，但可以一句：若硬要补，够的证据只能是“范围限定未观察到”：入口集合 E 列出 + 静态闭包 + 动态 trace + falsifier；不是证明不可达。 这回答子问题。

可以以表格结束。但用户要求不要长篇推理。可以简洁。

Potential final:

```
结论：Q1 选【改成别的形状】= 撤回原“不可达死代码”断言，降为可复跑观察项。⛔ 不补“不可达”证据。
判据：
- AST 审计输出：目标类 self.X read=0/write=0；self.X_something 不计；调用点 obj.X.commit()；obj 类 self.X write>=1。
- 原条目 status=withdrawn，reason=判据对象错+不可达不可判定+不碰交易链路。
- 新条目 status=closed 当上述 JSON 与 expected 一致；否则 open。
```
Then Q2:
```
写成：
claim: "在 E={...} 下，F 未命中"
不写 "F 是死代码"
命令...
通过...
失效...
```
Q3:
```
旧条 withdraw，新 OBS，自动 close。不依赖改代码。
```
Q4:
```
反证...
```

Need mention `grep -c "self\.X"` 不能用因命中 `self.X_something`，改用 AST 查询。 可以在 Q1 判据中。

Let's craft final with headings. Ensure direct.

Need maybe include YAML shape. Example:

```
id: L-xxx
status: withdrawn
reason: 判据指错对象；实际是 obj.X，obj 类有赋值；不可达不可判定；不改交易链路
evidence: evidence/L-xxx.audit.json
superseded_by: OBS-xxx
```
```
id: OBS-xxx
type: observation
claim: "类 C 不读写 self.X；路径用 obj.X；obj 类有 self.X 写点"
close_condition: run ... --json; self_reads=0 && self_writes=0 && obj_write>=1
close_action: exit0 -> closed; exit1 -> open
not_claim: "F 不可达"
```
Maybe good.

Q2 shape:
```
claim: "在入口集合 E 下，F 无静态/动态命中"
E 列表:
 - python -m app --once
 - pytest -q
 - cron:...
```
Commands:
```
python tools/reach.py --roots roots.txt --target pkg.mod:F --json > evidence/reach.json
python tools/trace_roots.py --roots roots.txt --target pkg.mod:F --json > evidence/trace.json
```
Pass:
```
reach.json.static_paths == [] && trace.json.hits == []
```
Falsifier:
```
roots.txt hash 变化 / 新动态调用 / getattr/importlib 字符串 / trace 命中
```
Status: `observed_not_reachable_in_E`，不叫 dead。

Q3:
```
旧条不需改代码即可关闭：withdraw + supersede。新 OBS 只读审计，Agent 自动关闭。若文件 hash 变，自动重跑。
```
Q4:
```
任一发生 -> 撤回错，重开：
- 目标类方法实际 self.X.commit() 且 self.X 无赋值；
- obj 证明是 self/目标类实例；
- 完整入口闭包+动态枚举证明目标函数不可达。
```
Wait if complete closure proves target unreachable, original true, withdrawal wrong. Yes.

Need be careful: "目标类方法实际 self.X.commit() 且 self.X 无赋值" - original says function is unreachable dead code because X never assigned. If it actually uses self.X and no assignment, function may crash if reached, not dead. But original assertion could be right about X never assigned (in target class) but not about unreachable. If path uses self.X, function may be reachable. Hmm. The original assertion "不可达死代码（某属性 X 从未赋值）" is conjunction? 它正文一句：某函数是不可达死代码（某属性 X 从未赋值）。 If target class actually reads self.X and no assignment, then "X never assigned" true for target class, but "unreachable" unknown. If path uses self.X and is reachable, then not dead. So if path uses self.X and unreachable? Hard. For Q4, "撤回它错" if original is true. Need observations prove original true: target function unreachable AND property X never assigned in target class. The property part already true for target class (no assignment) but irrelevant. To prove original true, need unreachable. So Q4 should focus on unreachable proof. But also if判据指错对象, original's reason "X never assigned" may be true but irrelevant. If target function actually unreachable, original title true though reason wrong. Then withdrawing "不可达" would be wrong. So Q4: complete proof of unreachability. Also if `obj` is self alias and target class no assignment, then path would use unassigned X, but if reachable it's a bug, not dead code. The original "unreachable" still false if reachable. Hmm.

Maybe Q4 answer:
- 完整入口闭包 + 动态枚举全部入口 + 无反射/字符串调用，复跑输出 `F` 不可达。这会证明“撤回不可达断言”错，应保留为可证明的不可达。
- 语法级不可达（F 在 return 后/if False）也会证明。
- 如果只是 `obj` 是 self 别名，证明原判据对象对，但不一定证明不可达；应改回待裁而不是撤回。
But user asks Q4 "为假条件：什么观察会证明「撤回它」是错的？" I can phrase: "撤回原条目为错需原断言为真。观察：..." and "若只发现 obj=self，只推翻‘对象错’这一撤回理由，不自动恢复‘不可达’标签，重开为待查。" This nuance is good.

Need maybe mention "不可达不可判定" but语法级可判。 If target function in `if False` or after `return` within same block, then syntax-level unreachable. But original says property X never assigned, not syntax. Could still be true.

Let's consider if there is a hidden expectation from用户? They seem to want decision under ambiguity. They already says "我倾向：⛔ 不要声称「它不可达」". So likely answer should endorse: 撤回/改形。 Need give executable shapes. Q4 maybe they want falsifier to avoid confirmation bias: what would prove withdrawal wrong. We can say: 如果 AST 精确查询发现目标类有 `self.X` 读/写，或 `obj` 是目标类实例/self 别名，或完整入口 trace 命中目标函数并需要该属性，则撤回错/需重开。 Hmm.

Let's parse their Q4 exactly: "⚠ **为假条件**：什么观察会证明「撤回它」是错的？" They use "为假条件" maybe means falsification condition for the withdrawal. So if we choose withdraw/change, what observation would prove that decision false. Yes. So we need state: 撤回错 if original claim true. Observations:
1. 目标函数在所有入口闭包中不可达，且属性 X 在目标类无赋值（原断言真）。
2. 语法级不可达证据（函数位于不可达块）。
3. 发现目标类实际需要 self.X 且路径不可达? Hmm.
But "不可达" is hard. But falsifier can include "如果出现一个入口 E0 走到目标函数，且路径执行 self.X" then original "unreachable" false, so withdrawal correct, not wrong. So not that.
Maybe if `obj` actually is `self` and `self.X` 从未赋值，且路径可达，那么原条目说“X 从未赋值”对但“不可达”错。 So withdrawal of "不可达" correct, but maybe original should be changed to bug "X 未赋值". Not "撤回错".
If `obj` actually is `self` and path不可达, then original true. Hmm.

Given constraints, perhaps Q4 answer can be simple:
```
只有以下任一出现，才证明“撤回不可达断言”错：
- 可复跑的全程序分析：入口集合 E 完整，静态闭包无 F，动态 trace 无 F，且反射/动态调用点已枚举完。
- 或语法级不可达：F 在 return 后、if False、永不执行的 except 等。
否则没有资格恢复“不可达死代码”标签。
```
This is safe.

Need mention "存在 ≠ 有意": In new observation, don't claim design; just state facts.

Potential final length: maybe 1200 Chinese chars. That's okay.

Need ensure no "看情况". We choose.

Let's draft final:

```
结论：Q1 选【改成别的形状】。不是补证据，不是保留待裁。动作=撤回原“不可达死代码”断言，另立 OBS。
判据：AST 审计 JSON ...; 原条 withdraw; 新条 close when JSON match.
```
Then Q2.

Let's formulate commands as shapes not necessarily actual script names:
```
python -m audit.attr_refs --module pkg.mod --class C --attr X --json
```
Expected:
```
{"self_reads":0,"self_writes":0,"self_prefix_methods":["X_something"],"call_uses":"obj.X.commit()","obj_class_writes":1}
```
Note "self_prefix_methods" not counted.

For Q2:
```
claim: "在 E 下未命中 F"
E 必须列：roots.txt。
命令...
判据...
失效...
```
Maybe include "not_claim: deadcode".

Q3:
```
旧条：status=withdrawn；reason=...；evidence=...
新条：OBS；close_condition=...；close_action=...
```
Agent can run. No code changes.

Q4:
```
反证：...
```

Need maybe mention "grep -c self.X 归零" invalid because `self.X_something` 命中。 So use `self\.X\b(?!_)` or AST. Good.

Let's final.
