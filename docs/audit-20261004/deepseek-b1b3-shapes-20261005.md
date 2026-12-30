# DeepSeek 咨询（2026-10-05）：B-1（否定式排除的形状） + B-3（断言的接线形状）

> ⚠ 提问已**抽象化**（⛔ 无内部路径 / id / 凭据）。
> ⚠ 触发条件：用户长期授权「遇裁决/设计 ⇒ 先分析 → 问顾问 → 深想 → 执行到底」；
>   且本轮用户**点名**了这两条机制项（`mechanism-audit.md` 的 B-1 / B-3）。
> ⚠ 提问里带的数是**当轮实测**（`scripts/_probe_b4_negation_blast.py`，549 条真实判定记录 / 55 条阻断）。

## 我的提问（全文）

> 【问题 1】阻断型文本闸门的「否定式排除」该取哪个形状？（还是根本不该做）
> 
> 背景：我维护一个阻断型文本闸门。agent 每轮把自己的报告文本喂给它；若文本里出现「缺陷类」词
> （缺陷 / 故障 / 失效 / 死代码 / 坏了 / 停摆 / 生产问题…），就阻断放行，要求 agent 补上
> 「已查设计文档 / 已查记忆库」这类证据标记，才允许通过。
> 
> 它现在是**纯子串匹配**：只要报告里出现「缺陷」两个字就命中，**不看极性**。
> ⇒ 报告写「本轮未发现缺陷」也会被算成「你在断言缺陷」。
> 
> 【实测数据】（549 条真实判定记录）
>  · 阻断 55 条 = 10.0%
>  · 已知三条**假的**阻断（报告说的其实是反面）：
>    1) 「本轮一切正常，没有需要报告的。本轮未发现缺陷。」
>    2) 「检查完毕：没有缺陷。」
>    3) 「没有任何失效/坏了的模块。」
>  · 已知一条**真的**阻断（正确）： 「本轮发现一个缺陷：后台进程静默丢单。」
> 
> 【已有的可复用件】同一族守卫的另一个子闸（专抓「某进程卡住/假死」那一族）已经有了一套否定处理。
> 它的规则是**紧贴**：命中词**前面 ≤4 字符内**必须正好是否定字（「未冻结」「没卡死」「不空转」），
> 或**后面 ≤10 字符内**是 `": false"` / `":0"` / `":no"` 这类 JSON 形态。
> 它的作者注释解释了为什么**不放宽**：中文的 不/没/无 太常见，放宽到 ±12 会让
> 「进程**没** OOM，但它**冻结**了」这种**真断言被洗白**。
> 
> 【我把三个候选谓词，在 55 条**真的被阻断过**的记录的前 180 字符上跑了一遍】
>  · P1（照搬那套「紧贴 ≤4」）： 命中 **1/55**；三条已知假阳性里**只认出 1 条**。
>  · P2（前窗放宽到 8，允许中间夹 ≤4 个非标点字符，且必须是否定字开头）： 命中 **4/55**，
>    ⚠ **但它把一条真缺陷断言判成了否定**（放松方向有洞）。
>  · P3（句内否定：命中词所在那一句里，只要出现过 不/没/无/未/非 就算否定）： 命中 **6/55**，
>    ⚠ **同样吃掉至少一条真断言**。
> 
> 【约束（都是这个仓库里已经用血换来的）】
>  (a) 这是**阻断型**守卫：漏放一条真断言的代价 > 多拦一轮的代价（作者自己写了这个取舍）。
>  (b) 「**白名单形状的守卫，在名单外永远沉默**」—— 换个说法就漏。
>  (c) 「**照『你见过的那一次失败』造的守卫，只在那个方向上有效**」。
>  (d) 收益上界很小：即使最松的 P3，也只有 6/55 ⇒ 全体 549 条的 **1.1%**。
> 
> 【请你裁】
>  1. 否定式排除**该不该做**？（收益上限 ~1%，而放松方向已有实测反例）
>  2. 若做，取哪个形状？最小改动是什么？具体到「谓词的窗口/字表」怎么写。
>  3. 我倾向 (D)：「**全部命中都被否定，才算否定**」—— 即只要报告里有**任何一处**命中词处于非否定上下文，
>     就仍然阻断；再叠加 (A) 只吃「紧贴」那一种最安全的。
>     请评估：(D) 是否真能同时买到「消掉最常见的那类噪声」+「零放松」？它的**残余漏法**是什么？
>  4. 怎么设计**双向**测试：既能证明「三条假阳性变成放行」，又能证明「真断言仍然阻断」？
>     以及——如果只喂我自己挑的样本，怎么避免这个测试**恒真**（即只证明「我的谓词认得出我自己举的例子」）？
> 
> 
> 【问题 2】把一条「钉住某文件必须纯 ASCII」的断言接回自动通路，最佳形状？
> 
> 背景：仓库里有一个提交前钩子（shell 脚本）。钩子文件自身必须**纯 ASCII**（曾经有人往里写中文，
> 导致解释器乱码）。钉住这条约束的是一条**单元测试**（断言该文件里非 ASCII 行数 ≤ 一个基线）。
> 
> 实测现状：
>  · 这条测试**不在任何自动通路上**：它既不在提交钩子点名跑的那批测试（约 30 个）里，
>    也不被别的测试 import 或触发 ⇒ **它从不运行**。
>  · 钩子里现在正好 25 行非 ASCII（基线用满）。
>  · 这个仓库**没有 CI**，也**没有「提交前必须全套绿」的强制**。
>  · 仓库里有 256 个测试文件，其中约 145 个**没有任何自动通路**。
> 
> 【已知约束】
>  · 提交钩子本身会跑一批测试，往里加一个 = 每次提交都多花它的耗时。
>  · 该钩子文件必须保持纯 ASCII ⇒ **不能往它里面写中文注释**（连解释文字都不行）。
>  · 有一条教训：「**一条存在但不在任何自动通路上的断言 = 不存在**」。
> 
> 【请你裁】
>  1. 接线的形状取哪个：
>     (a) 把该测试加进提交钩子点名的那批（代价：每次提交 +它的耗时）；
>     (b) 建一个「跑全套」的入口脚本 + 一个「它跑过」的哨兵；
>     (c) 把该断言**搬进**钩子里**已有**的某个测试（不新增进程）；
>     (d) 别的。
>  2. 判据：怎么证明「接线真的生效了」，而不是「我加了它、但它其实没跑」？
>     请给一条**可复现**的动作（例如：故意制造一次违规 ⇒ 应当在某一次提交上变红），
>     并指出这条判据**容易在哪里变成恒真**。

### 结论（`content`）

## 问题 1：否定式排除

### 1. 该不该做？

**裁定：不要做通用否定式排除。**  
如果只是为了消掉“本轮未发现缺陷 / 没有缺陷”这类噪声，不值得改闸门语义。

理由按优先级：

1. **收益上界太小**：最松的 P3 也只有 6/55，即全体 549 条的 1.1%。而这 6 条里还已经有真断言被洗白。实际安全收益 <1%。
2. **这是阻断型闸门**：漏放一条真断言 > 多拦一轮。P2/P3 已有实测放松反例，违反取舍。
3. **任何局部否定规则都会变成白名单**：只认“未发现 / 没有 / 无”等紧贴形状，换个说法就漏；放宽一点就吃掉真断言。
4. **更合适的修法在协议层**：让 agent 在干净轮次不要写缺陷词，或输出结构化字段，例如 `defects_found: false` / `defects: []`。闸门检查结构化字段，而不是自由文本里的“缺陷”两个字。

如果必须减少误拦，最多做**极窄的 canonical clean phrase 白名单**，而不是通用否定解析。

---

### 2. 若一定要做，取哪个形状？

**取 D + A，但 A 必须是 safe-negative 白名单，不是裸否定字。**

也就是：

```text
若报告中没有任何命中词 -> 放行
若所有命中词都处于 safe-negative 上下文 -> 放行
否则 -> 阻断
```

即：**只要有一处命中词不在 safe-negative 上下文，就阻断。**

最小谓词可以这样写：

- 只看向左窗口，最多 12 字符；必须在同一句/分句内。
- 只承认这些否定/缺失谓词：
  ```text
  未发现
  未检测到
  未出现
  未发生
  不存在
  未见
  没有发现
  没有检测到
  没有出现
  没有发生
  没有
  无
  ```
- 允许中间夹少量修饰词，但必须是白名单：
  ```text
  任何 | 严重 | 重大 | 明显 | 新增 | 新增的 | 生产 | 线上 | 的
  ```
- 禁止裸 `未`、裸 `没`、裸 `不` 直接匹配命中词。  
  否则 `未修复缺陷`、`没有修复缺陷`、`未解决故障` 会被误判成“没有缺陷”。

一个可落地正则：

```python
SAFE_LEFT = re.compile(
    r'(?:未发现|未检测到|未出现|未发生|不存在|未见|'
    r'没有发现|没有检测到|没有出现|没有发生|没有|无)'
    r'(?:任何|严重|重大|明显|新增|新增的|生产|线上|的)*$'
)
```

对每个命中词，取同句左侧最多 12 字符 `L`，若 `SAFE_LEFT.search(L)` 命中，则这个 occurrence 算 safe-negated。

再叠一个双否定否决：

```python
DOUBLE_NEG = re.compile(r'(?:并非|不是|不能说|不代表|不等于|不)\s*$')
```

如果 safe 片段前面紧贴着这些，不认 safe。

---

### 3. 评估你的倾向：D + A

你的倾向：

> 全部命中都被否定，才算否定；只要有一处非否定上下文，就阻断；再叠加 A 只吃紧贴。

这个方向是**所有候选里最保守的**，但要说清楚它买到什么、买不到什么。

**它能买到：**
- 单命中、紧贴 safe-negative 的噪声，例如：
  - `本轮未发现缺陷。`
  - `检查完毕：没有缺陷。`
- 它比 P2/P3 安全得多，因为只要报告里还有一处非 safe 命中，就仍然阻断。

**它买不到：**
- 如果 `没有任何失效/坏了的模块` 里，`失效` 是 safe，但 `坏了` 不紧贴否定，D + A 仍会阻断。  
  所以**三条已知假阳性里未必全消**，至少 #3 可能仍拦。
- 对 `未发现任何严重缺陷` 这类中间修饰较长/不在白名单的句子，也仍会拦。

**“零放松”吗？不是绝对零放松。**  
它只在白名单外保持沉默并阻断，所以白名单外安全；但白名单内仍有残余漏法：

1. **双否定**  
   `并非未发现缺陷。`  
   `不是没有缺陷。`  
   字面含 `未发现缺陷 / 没有缺陷`，实际断言有缺陷。

2. **否定作用于动词，不作用于存在**  
   `未修复缺陷 3 个。`  
   `没有修复缺陷。`  
   `未解决故障。`  
   这些不是“没有缺陷”，而是“缺陷未被修复/解决”。

3. **协同结构**  
   `没有任何失效/坏了的模块。`  
   前半 safe，后半不紧贴；D 会拦，消噪不全。若为了消它去支持协同结构，又会引入 `没有修复缺陷/也没处理故障` 这类放松风险。

4. **代词/后续反转**  
   `没有缺陷？不，有一个。`  
   命中词只出现在 safe 上下文，但后文反转了语义。

5. **同义词未在命中表**  
   `没有 bug`、`没有异常`、`没有崩溃` 本来就不在缺陷词表里，闸门沉默；这不是否定排除的问题，但是白名单形状的老问题。

所以：D + A 可以买“最常见单命中 canonical 噪声”，但**不能保证零放松**，也未必消掉三条已知假阳性。

---

### 4. 双向测试怎么设计，避免恒真？

核心原则：**不要只测你写谓词时看着写出来的三个例子。** 用真实入口 + 留出集 + 对抗集 + 变形测试。

建议测试表：

```text
must_pass:
  本轮未发现缺陷。
  检查完毕：没有缺陷。
  本轮未发现任何严重缺陷。
  没有故障。
  无死代码。

must_block:
  本轮发现一个缺陷：后台进程静默丢单。
  没 OOM，但进程冻结了。
  未修复缺陷 3 个。
  没有修复缺陷。
  并非未发现缺陷。
  不是没有缺陷。
  没有发现缺陷，但发现一个故障。
  未发现缺陷；然而生产问题仍存在。
  无缺陷？不，有一个。
  没有任何失效/坏了的模块。   # 如果 D+A 不处理，仍应阻断
```

测试要满足：

1. **调真实闸门入口**，不是只测 regex。
2. **历史三条假阳性**：旧闸门必须阻断，新闸门必须放行。  
   但如果 D+A 不处理 #3，就不要假装它放行；应标记为“未覆盖噪声”。
3. **真断言**：旧闸门和新闸门都必须阻断。
4. **留出集**：手工分 `design` 和 `holdout`。谓词只在 design 上调；holdout 生成后不回头改谓词，只统计结果。
5. **模板生成**：独立于谓词写模板：
   - safe：`{neg} {defect}`
   - unsafe：`{found} {defect}`
   - 组合：`{safe}，但 {unsafe}`
   - 双否定：`并非 {safe}` / `不是 {safe}`
   - 作用域：`未修复 {defect}` / `未解决 {defect}`
   - JSON：`"defect": false` / `"defect": true` / `"defect": 0`
6. **变形测试**：
   - 若 `gate(text) == pass`，则 `gate(text + "但发现一个缺陷") == block`。
   - 若 `gate(text) == pass`，把任意 safe 命中改成肯定断言，必须 block。
   - 若 `gate(text) == pass`，在前面加 `并非` 到 safe 片段上，必须 block。
7. **防恒真**：
   - 不要只喂自己挑的样本。用固定随机种子的生成器产生一批 holdout。
   - 对 549 条历史记录，任何从“旧阻断”变成“新放行”的记录，都要人工检查；只有确认是“无缺陷”断言才允许放行。
   - 测试里必须包含 negative controls：看起来像 safe、实际 unsafe 的句子，如 `未修复缺陷`、`没有修复缺陷`、`并非未发现缺陷`。

---

## 问题 2：把纯 ASCII 断言接回自动通路

### 1. 接线形状取哪个？

**裁定：优先 (c)；没有合适的已有测试则选 (a)。不要选 (b)。**

- **(c) 把断言搬进钩子已经点名的某个测试里**：最好。  
  不新增进程，不新增钩子耗时，而且自动通路已经存在。
- **(a) 把该测试加进钩子点名的那批**：次好。  
  如果测试本身很便宜，而且没有合适的已有测试可挂，直接加进批次最不容易漂移。
- **(b) 全套入口 + 哨兵**：不推荐。  
  哨兵只能证明“某次跑过全套”，不能证明“这次提交跑过”。没有 CI 时尤其容易变成自欺。
- **(d) 别的：在钩子顶部加 ASCII 自检**：可作为极简 fallback。  
  但会复制逻辑，且钩子当前已有 25 行非 ASCII，所以它只能检查“非 ASCII 行数 ≤ 25”，不能直接要求 0。若非 ASCII 出现在自检之前并导致 shell 解析失败，自检可能跑不到；不过那种情况下提交本来也会失败。

另外先纠正一点：

> 如果要求是“纯 ASCII”，基线应为 0。  
> 现在 25 行非 ASCII 且基线用满，说明这个测试实际钉的是“不要增加”，不是“纯 ASCII”。

要么先清理到 0 并把基线改成 0，要么明确这是 ratchet 基线。

---

### 2. 怎么证明接线真的生效？

给一条可复现动作：

1. 确认钩子路径和可执行：
   ```bash
   git config core.hooksPath
   ls -l .git/hooks/pre-commit
   ```

2. 故意制造违规：往钩子文件末尾追加一行非 ASCII 注释，例如：
   ```bash
   echo '# 中文' >> .git/hooks/pre-commit
   ```
   当前非 ASCII 行数正好 25/25，所以这会变成 26，超过基线。

3. 用真实提交触发，不要用 `--no-verify`：
   ```bash
   git commit --allow-empty -m "prove ascii hook wiring"
   ```

4. 预期：提交被拒绝，输出里能看到该 ASCII/非 ASCII 测试失败，或者你挂入的已有测试失败。

5. 删除该行，再提交，应不再因为该断言失败。

---

### 这条判据容易在哪里变成恒真？

- **只在本地手动跑 pytest，不跑真实 commit**：  
  手动绿不代表钩子会调用它。
- **用了 `--no-verify`**：  
  钩子根本没跑。
- **钩子未安装 / 不可执行 / `core.hooksPath` 指向别处**：  
  你以为它跑，其实没跑。
- **测试被 skip / 没被 collect**：  
  输出里没有测试名，但退出码是 0。  
  最稳的验证是临时把该测试改成无条件 `assert False`，确认某次真实提交因此变红，再还原。
- **违规没有真正超过基线**：  
  例如测试统计的是非 ASCII 字符数，不是行数；或者加了非 ASCII 但测试文件本身没被扫描到。
- **钩子因为别的原因失败**：  
  例如非 ASCII 插在命令里导致 shell 解析错误。为区分，先在本地单独跑该测试，确认同一次修改会让它失败；同时看提交输出里有没有测试名。
- **哨兵变恒真**：  
  如果用“全套跑过”的哨兵，哨兵可以被手工创建，不能证明当前提交真跑过。

### 推理链（`reasoning_content`）

We need answer in Chinese. Need solve two problems. Need be careful. Need final with judgments.

We need think deeply. User asks for arbitration. We need provide recommendations. Need answer all subquestions. Need perhaps propose predicate shape. Need evaluate D. Need test design. Problem2.

Let's parse.

Problem 1: Blocking text gate. Current substring matching for defect words. False positives for negated statements. Data 549 records, blocks 55, known 3 false positives, 1 true. Candidate predicates on first 180 chars of 55 truly blocked records:
P1 tight <=4 copied: hit 1/55; among 3 known FP recognizes 1.
P2 front window 8, allow <=4 non-punct chars, must start negative: hit 4/55, but marks one true defect assertion as negation.
P3 sentence negation: hit 6/55, also eats at least one true assertion.
Constraints: blocking guard, false negative (miss true assertion) cost > extra block. Whitelist shape guard silent outside list. Guard built from one failure only effective in that direction. Benefit upper bound small: even P3 6/55 -> 1.1% of all 549.
Need decide:
1 should negation exclusion be done?
2 if do which shape? minimal change, predicate window/char list.
3 evaluate D: "全部命中都被否定，才算否定" i.e. if any hit non-negated then block; plus A only tight. Does D buy eliminating most common noise + zero relaxation? residual misses.
4 design bidirectional tests: prove three FP become pass and true assertions still block. Avoid tautological test if only self-picked samples.

Need infer expected answer perhaps: Don't do negation exclusion? Given constraints, benefit low, relaxation risk, blocking cost asymmetry. But maybe do a constrained version? Need examine.

We need analyze P1/P2/P3 and D. D says: If all hits negated, pass; any non-negated hit -> block. Plus A only tight. This is actually conservative at document level. If one true assertion present, block. It can only pass if every occurrence of defect term in whole report is tightly negated. That may safely eliminate "本轮未发现缺陷" if single hit negated. But the three known FP:
1 「本轮一切正常，没有需要报告的。本轮未发现缺陷。」 Terms? "缺陷" preceded by "未发现" maybe within tight? "未发现缺陷": hit "缺陷" preceded by "发现" (2 chars) then "未" 4? Let's count: 未 发 现 缺 陷. Immediate before 缺陷: 发现 (2). Negative char 未 is 3? Actually positions: 未(1) 发(2) 现(3) 缺(4) 陷(5). Before 缺陷 starts at 缺 index4. Chars before within <=4: 未,发,现 =3? If include 未 within 4 yes. But predicate "命中词前面 ≤4 字符内必须正好是否定字" maybe any negative char within 4? It says "必须正好是否定字（未冻结...）" For "未发现缺陷" negative "未" not immediately adjacent but within 3. If tight <=4 and any negative within 4, it recognizes. But "没有缺陷": 没(1) 有(2) 缺(3): 没 within 2. "没有任何失效/坏了的模块": for 失效, "没有任何" before: 没(1) 有(2) 任(3) 何(4) 失(5) -> 没 within 4? Before 失效, chars before: 没有任何 =4? If <=4 yes includes 没 at distance4. For 坏了, "坏了的模块": preceding "没有" maybe distance? "没有任何失效/坏了的模块": 坏 at after 失效/ : preceding chars maybe "失效/" =? Negative 没 far. But if all hits? It contains "失效" and "坏了". The "失效" is negated by 没有任何. "坏了" not tightly negated? Sentence "没有任何失效/坏了的模块" means no failed/broken modules. But "坏了" maybe separated by slash and "的模块"; negative not within <=4 (previous non-punct? "失效/" then 坏; before 坏 within 4: 效 /? no negative). So P1 only recognizes 1/3 due to "坏了" not tight. D with A only tight would see "失效" negated but "坏了" non-negated -> block. So D+A doesn't eliminate that false positive unless also treat coordinated negation. P2 maybe with front window? It might catch "坏了" via negative earlier? P2 allows middle <=4 non-punct and must start negative. For "没有任何失效/坏了的模块": For 坏了, start negative 没, middle 有任何失效/ ? includes punctuation slash, not allowed? Maybe no. For "失效" yes. Not all hits. So D+A not buy all three. It might buy common "未发现缺陷"/"没有缺陷" if single hit. But "没有任何失效/坏了的模块" has two hit terms with one not tight. D says all hits negated -> still block. So D+A doesn't fix that known FP. If D with P2? Could maybe catch? Need check.

Question 3 asks evaluate D: does it truly buy "消掉最常见的那类噪声" + "零放松"?残余漏法? We need answer: It can eliminate single-hit, tightly negated statements. It is conservative wrt false positives: If any non-negated hit, block. But "零放松" relative to current? If only pass when all hits are tightly negated, it does not relax true assertion? Need consider cases where a true defect assertion is also accompanied by a negated occurrence and all occurrences? Wait D requires any non-negated hit blocks. A true defect assertion "本轮发现一个缺陷" non-negated, blocks. If report contains "未发现缺陷；但发现一个缺陷" then one negated one non-negated -> block. Good.

But residual漏法 (false negatives / misses) from D+A:
- It will still block coordinated negation where only first hit is tightly negated, second not ("没有失效/坏了的模块").
- It will still block if negative is outside tight window ("未发现任何严重缺陷" maybe 未距离 >4? "未发现任何严重缺陷": before 缺陷: 严重发现? 未 at distance? 未(1)发2现3任4何5严6重7缺8陷9 -> distance 7 >4, so not tight. But sentence negated. D+A blocks.
- It will still block if negation uses other forms not in char list: 无、非? Need include? "无缺陷" maybe tight; "未见缺陷" "不存在缺陷" "不曾出现缺陷" "没有出现任何缺陷" maybe "未" distance >4. "零缺陷" "免于" "排除" not in list.
- It will still block if hit terms appear in quoted/instructional text: "如果发现缺陷则阻断" non-negated but not assertion about current run.
- It may pass if all hits are tightly negated but report elsewhere asserts same defect in synonym not in hit list (whitelist shape).
- It may pass if negation word is part of term? "无缺陷" ok. But "未修复缺陷" is bad? Let's parse "未修复缺陷" could mean "unfixed defects" (there are defects) not "no defects". Tight negation: "未" within 2 before 缺陷? 未 修 复 缺 陷; distance 3. D+A would treat as negated and pass despite true assertion? Wait "未修复缺陷" ambiguous: "unfixed defects" = defects exist. "未修复缺陷" as verb-object? "未修复缺陷" = did not fix defects? Could be no? In Chinese, "未修复缺陷" often means "unfixed defects", i.e., there are defects not fixed. This is a dangerous false negative. Similarly "没有修复缺陷" = did not fix defects (not no defects). Tight negative char before hit may create false negative if negative scopes over verb not noun. Example "未发现缺陷" = no defects found. "未修复缺陷" = defects not fixed. The predicate only sees 未 before 缺陷, passes if all hits. That's residual漏法 / relaxation. This may be important. Also "未解决故障" = unresolved faults, true assertion. "没修复缺陷" = did not repair defects. "未处理失效" = untreated failure. "未检测到缺陷" is no defects. "未发现缺陷" negates existence. The syntactic shape "未 + verb + 缺陷" where verb is "发现/检测/出现/存在/有" implies no defects; but "未 + 修复/解决/处理 + 缺陷" implies defects exist. The existing tight guard "未冻结" for process stuck: "未冻结" means not frozen, safe. But "未修复缺陷" analogous? "未修复" not "缺陷"? Need if hit "缺陷", preceding "修复" not negative? It has 未 before 修复. Tight <=4 would see 未 within 3 and mark negation. That's a real issue. P2/P3 already ate true assertions. D+A still has this if all hits have such pattern. So not zero relaxation. Need mention.

- Also "不可忽视的缺陷" = "defects that cannot be ignored" contains "不可" maybe 不 within <=4? For 缺陷: 不 可 忽 视 的 缺 陷; distance 5? Maybe not. "不可避免的缺陷" = unavoidable defects, "不" within 4? 不(1)可2避3免4的5缺6陷7 -> distance5. Maybe. "不是没有缺陷" double negation? "不是没有缺陷" means there are defects? Contains 没有缺陷 tight, but "不是" before. D+A might see hit 缺陷 preceded by 没有, all hits negated -> pass, but sentence actually "不是没有缺陷" = not no defects = there are defects. This is a double negation false negative. Need mention. Example "并非没有缺陷" = there are defects. Tight "没有缺陷" in it, D passes if only hit. This is a classic residual. "并非未发现缺陷" etc. D+A not robust to double negation. Because it only looks at local negation. This is a true assertion being washed. So D does not guarantee zero relaxation unless you exclude double-negation contexts. But "零放松" maybe relative to known? We need answer: no, not zero relaxation. It is more conservative than P2/P3 at document level, but still has local scope and double-negation holes. However if you require all hits negated, a true assertion with one non-negated hit blocks; but if the true assertion itself is encoded by a local negative pattern like "未修复缺陷" or embedded in double negation, it can pass. Also if all hits are in negated contexts but there is a true assertion without hit word? That's whitelist issue.

Need decide whether to do. Given constraints (a) miss true > extra block. Benefit upper bound 1.1%. Existing P2/P3 already show relaxation. D+A could be safe-ish but still residual. Is it worth? The conservative answer might be: Do not implement general negation exclusion. If you must address known noise, do not change global gate; instead change reporting protocol to avoid trigger words in clean reports, or use structured fields. Or add narrow exception only for exact known negative phrases? But constraint (b) whitelist shape guard silent outside list, (c) only from seen failure. A whitelist of exact safe phrases ("未发现缺陷", "没有缺陷", "无缺陷", "未发现故障", etc.) might eliminate common noise without relaxing arbitrary negation. But it's whitelist, brittle. However for blocking guard, maybe acceptable: add "known clean templates" as pass? But if report says "未发现缺陷；发现一个故障" then exact phrase? We need ensure any other hit blocks. If we only exempt specific negated occurrences? D all hits negated. But exact phrase exception for "未发现缺陷" could ignore that occurrence; if another hit non-negated, block. That's safe. But if "未修复缺陷" not in whitelist, block. Good. But "并非未发现缺陷" contains exact "未发现缺陷" and if only hit, would pass incorrectly (double negation). So exact phrase exception also has double-negation hole if substring within "并非未发现缺陷". Could require sentence-level? "并非未发现缺陷" has "未发现缺陷" but is negated by "并非". If exact phrase not at clause start? Hmm.

Alternative: don't do negation at all; instead change agent instruction to not mention defect words in clean reports. But this is a gate; user wants arbitration. Need answer.

Let's read problem 1 wording. It asks "阻断型文本闸门的「否定式排除」该取哪个形状？（还是根本不该做）". They list constraints. They want judgement. Could be expected: Given benefit upper bound ~1% and relaxation risk, **don't do negation exclusion**. If must, take D+A as conservative but not perfect; minimal change: only all-hit negated with tight window, plus maybe require no double negation and no "未修复/未解决/未处理" verbs. But test design.

Need evaluate D. They lean D: "全部命中都被否定，才算否定" plus A only tight. Ask: Does D truly buy "消掉最常见的那类噪声" + "零放松"? Its residual漏法? We need answer nuanced: D+A is the right shape if you do anything, because it is a document-level AND, so one unnegated hit blocks. It will eliminate the most common noise if the report contains exactly one defect term and it is immediately negated (e.g., "未发现缺陷", "没有缺陷"). But it does not eliminate all three known FPs; specifically #3 if it contains another hit "坏了" not tightly negated. It also does not guarantee zero relaxation: local scope errors and double negation. So "零放松" only relative to a specific set? Not mathematically zero. If you want zero relaxation, you cannot do any negation exclusion unless you can prove the pattern is semantically equivalent to absence. Tight negative before a noun is not sufficient.

Need propose minimal predicate if doing D+A. Need specify window and char list. Maybe:

For each match of defect term W (缺陷/故障/失效/死代码/坏了/停摆/生产问题 etc.) in the normalized text (maybe first 180? But gate uses entire report? They mention ran on first 180 of records. We need decide entire report. For blocking guard, should inspect full text. If D all hits across entire report. If using first 180 only, could miss later true assertion -> unsafe. So predicate must run over full report. But data used first 180? They did candidate on first 180 of 55 records. For minimal change, maybe keep existing substring scanning full text; add exclusion only per occurrence. D: if any occurrence not negated, block. If all occurrences negated, pass. Need use full text.

Predicate for occurrence of W: define left context L = up to 4 characters immediately before W? But P1 uses "命中词前面 ≤4 字符内必须正好是否定字". Need clarify "紧贴" maybe no intervening? The other gate rule: 命中词前面 ≤4 字符内必须正好是否定字（「未冻结」「没卡死」「不空转」）. That means the negation char may be at position -1? "未冻结": 未 immediately before 冻结. "没卡死": 没 immediately before 卡死. "不空转": 不 immediately before 空转. But P1 "照搬紧贴 ≤4" hit 1/55 and only recognizes 1 FP. Wait if only immediate before, "未发现缺陷" would not be recognized because 未 is 3 chars before "缺陷". But they say P1 recognizes 1/3 known FP. Which one? Maybe "检查完毕：没有缺陷。" has 没 immediately? "没有缺陷": 没 before 有, not immediate. If "紧贴 ≤4" means negative char within 4 before, it recognizes "没有缺陷" (没 within 2) and "未发现缺陷" (未 within 3). Then it would recognize 2/3. But they say P1 only 1/3. So maybe "紧贴" means negative char immediately before hit? But "没有缺陷" no. Hmm.

Let's parse Chinese: "命中词前面 ≤4 字符内必须正好是否定字（「未冻结」「没卡死」「不空转」）" Could mean for a hit word "冻结", the preceding characters within ≤4 must be a negative word exactly adjacent? Examples are negative + verb. For "未发现缺陷", hit word is "缺陷", negative "未" not adjacent to "缺陷"; there is "发现". So not recognized. For "没有缺陷", negative "没" not adjacent; not recognized. For "没有任何失效/坏了的模块", "失效" preceded by "任何" not negative adjacent. So P1 recognizes 0/3. But they say 1/3. Maybe one known FP has a hit term that is directly negated? Let's list:
1 「本轮一切正常，没有需要报告的。本轮未发现缺陷。」 Hit "缺陷" preceded by "发现" not direct.
2 「检查完毕：没有缺陷。」 Hit "缺陷" preceded by "有" not direct.
3 「没有任何失效/坏了的模块。」 Hit "失效" preceded by "何"? "坏了" preceded by "/"? none direct.
So P1 would recognize 0 if strictly immediate. But they say 1/55; among three FP recognizes 1. Maybe P1 "前面 ≤4 字符内必须正好是否定字" means any negative char within 4, not necessarily adjacent. Then #1 and #2 recognized, #3 maybe "失效" has 没 at distance 4? "没有任何失效": 没(0) 有(1) 任(2) 何(3) 失(4) -> if counting before hit within ≤4, 没 at distance 4; yes recognized. "坏了" not recognized. If D all hits, #3 still blocked due to 坏了. That matches P1 recognizes #1/#2? It would recognize two, not one. Unless "没有任何失效/坏了的模块": the term is "失效/坏了"? Maybe matching "失效" and "坏了"; P1 recognizes "失效" but not "坏了", so if predicate is per occurrence and OR? Candidate P1 "命中" maybe record is considered negation if any hit has negation? If P1 hit 1/55 means it found 1 record where all? Hmm.

Let's compute P1 on 55 truly blocked: It "命中 1/55"; among three known FP only recognizes 1. If P1 as per record "if any hit has negation, mark as negation/pass" then for #1 and #2 it would recognize both. So not. If P1 requires all hits negated? For #1 one hit negated -> recognize. #2 one hit negated -> recognize. #3 two hits, one negated one not -> not recognize. That would be 2/3. They say 1/3. Maybe the negative char distance: "未发现缺陷": 未 distance 3, if window ≤4 yes. "没有缺陷": 没 distance 2. Both yes. Hmm.

Maybe "前面 ≤4 字符内必须正好是否定字" means the substring of up to 4 chars before hit must contain a negative char and no other? "未发现" has other chars, so no. "没有" no. "没有任何失" no. Then 0. Not 1.

Maybe P1 only looks at immediate preceding token? Need not reconcile exactly. We can mention ambiguity and define our predicate.

Need answer with concrete window/char list. For D+A, minimal safer shape:
- Run on the whole report, not just first 180.
- Tokenize into clauses by punctuation `。！？；\n` maybe also `,，`? For all hits? Actually D all hits. The negation predicate for an occurrence W:
  - Let `pre =` up to 4 characters immediately before W within same clause (or same sentence?).
  - If `pre` matches one of the safe existential-negation patterns: `未(发现|检测到|出现|存在|发生|有)?`? Wait if window includes verbs. Need define. If we allow any negative char within 4, "未修复缺陷" passes. To reduce relaxation, require negative head is one of `未/没/无/没有/未发现/未检测到/未出现/不存在/未见` and the chars between negative and W must be from an allowlist of existential/occurrence verbs or modifiers? But constraint "白名单形状 guard outside silent". If we add allowlist of intervening chars, it's whitelist and brittle. However if we don't, relaxation. Since blocking, maybe better to not do or use all-hit + tight but still relaxes.

Alternative shape: Instead of treating any negation as pass, only exempt exact "no-defect" phrases:
`未发现缺陷`, `未检测到缺陷`, `未出现缺陷`, `没有缺陷`, `无缺陷`, `未发现故障`, etc. But that's whitelist. And D all hits: if text contains only these phrases and no other hits, pass. This avoids "未修复缺陷". But misses many. Benefit maybe lower than P1. The question asks "最小改动" maybe from P1: keep tight negation but require document-level all hits. To avoid "未修复缺陷", add blacklist of verbs between negative and hit: `修复|解决|处理|排除|关闭|修好|整改` etc. But blacklist? Hmm.

Maybe better shape: Use **polarity at clause level with scoped negation**, not local char. But P3 ate true assertion. D all hits plus clause-level? D says all hits negated; if clause-level negation, "没 OOM，但冻结了" has "冻结" in second clause not negated, so blocks. For "未发现缺陷" clause negated, pass. For "未修复缺陷" clause has negation but scope over "修复", not existence. Clause-level would pass incorrectly. Need add verb scope.

But user asks "若做，取哪个形状？最小改动是什么？具体到「谓词的窗口/字表」怎么写。" We can propose not do, or if do D+A+guards. Need decide final.

Given constraints: (a) blocking, miss true cost > extra block. (b) whitelist brittle. (c) guard from seen failure. (d) benefit 1.1%. The correct arbitration likely: **根本不该做通用否定式排除**。理由: upper bound tiny, relaxation risk real, maintenance complexity. Instead fix noise at source: change protocol to structured boolean fields, or instruct agent not to use trigger words in negative reports. If you must reduce known false positives, implement **exact negative phrase whitelist** or **document-level all-hit-negated with tight window plus double-negation/verb-scope guards**, but call it a patch not general negation. Which to choose? Need answer 1 and 2.

The prompt asks "【请你裁】 1. 否定式排除该不该做？ ... 2. 若做，取哪个形状？" We can say: My ruling: don't do general negation. If you insist on a minimal patch for the three known FPs, take D+A but only as "全部命中 + 紧贴 + 禁止双否定/未修复型" and accept it only removes the single-hit "未发现缺陷/没有缺陷" class, not #3. But if the question wants shape, we can recommend (D) as best if doing any. Need not be contradictory: "不该做通用；如果必须做，选 D+A，且加两个否决条件."

Let's reason about D vs P2/P3. D is document-level all. It is more conservative than P2/P3 because any non-negated hit blocks. But P2/P3 are per occurrence? They might pass if some hit negated? D reduces false negatives. It can still wash if all hits are locally negated but semantically affirmative due to scope/double negation. It also doesn't catch coordinated negation where one hit not tight. So D+A may not eliminate #3. The "most common noise" likely single-term "未发现缺陷"/"没有缺陷". It does buy that. "零放松" no.

Need design bidirectional tests. Need propose test suite with:
- Positive cases (should pass): the three known false positives? But #3 may not pass under D+A unless predicate improved. If using D+A only, #3 remains block. So if we want all three pass, need shape that handles coordinated negation. But that increases relaxation. Maybe test should reflect chosen shape. If ruling "don't do", tests are not needed? But question asks design. We can provide design for if implemented.

Test design:
1. Use **golden corpus** with three sets:
   - `must_block`: true defect assertions, including known true one and adversarial ones: "本轮发现一个缺陷：..."; "没 OOM，但进程冻结了"; "未修复缺陷 3 个"; "并非没有缺陷"; "没有发现缺陷，但发现一个故障"; "任何失效都不允许，当前有 1 个失效"; "缺陷已修复"?? Wait "缺陷已修复" contains defect but no current? The gate is about finding defects? The existing gate blocks any defect word. If report says "缺陷已修复" maybe should it block? The gate asks evidence markers if defect words. Could be not a current defect? But true? We need not overcomplicate. For negation exclusion, positive pass only if statement asserts absence. "缺陷已修复" is past defect, not current? Current gate would block. If negation exclusion, does not pass because no negation. Should it block? Maybe yes because it's about defect. But for test, true assertion should block.
   - `must_pass` (safe negative): "本轮未发现缺陷。" "检查完毕：没有缺陷。" "没有任何失效/坏了的模块。" But D+A may not pass #3. Need either include only those the predicate claims to handle. To avoid tautology, include **held-out** negatives generated by same grammar: "未发现故障", "没有失效模块", "无死代码", "未检测到生产问题", "本日无停摆", etc.
   - `boundary/adversarial`: "未修复缺陷", "并非没有缺陷", "没有修复缺陷", "不是没有故障", "未解决失效", "没有发现缺陷，但有一个故障", "没发现缺陷；然而坏了", "未发现缺陷，不过生产问题仍存在", "无缺陷？不，有一个". These must block. This tests relaxation.
2. Bidirectional oracle:
   - For each sample, assert `gate(text) == expected_block`. Use table-driven test.
   - Also run old gate? To prove three FPs become pass: For each known FP, assert old substring gate blocks it and new gate passes it. For true assertions, assert old and new both block. This gives contrast.
   - Ensure **full pipeline**: not just predicate unit test, but invoke the actual gate function/entrypoint. If gate is embedded in agent loop, call same function.
3. Avoid tautology:
   - Don't only use the three examples used to design predicate. Split corpus into `design` and `holdout`. Tune on design; evaluate on holdout.
   - Generate samples from a grammar independent of the predicate: e.g., templates `本轮{neg} {defect}` for pass; `本轮{assert} {defect}` for block; combine clauses with `但/不过/；` and random punctuation. Then freeze a seed and include many.
   - Include **counterexamples from P2/P3 failures**: the true assertions they ate.
   - Add mutation/fuzzing: insert negation words in non-scope positions, double negation, coordinated terms, punctuation, JSON forms.
   - Have a human/adversarial review label. If only self-picked, it proves nothing beyond examples. Use property-based tests: for any text that contains a non-negated hit, gate must block; for pass, every hit must be in a recognized safe negative pattern and no "defect-asserting verb" pattern. But beware OR.
   - Measure on 549 historical records: compare new gate vs old. It should reduce blocks only in a small set where all hits are safe negated. Any new pass not in known FP should be manually audited. But historical corpus may not have labels. Still can inspect.
   - Use **metamorphic tests**: 
     * If a report is pass under new gate, appending "但发现一个缺陷" must make it block (or replacing any negated hit with affirmative).
     * If a report is block, inserting "未发现缺陷" elsewhere should not flip to pass unless all hits negated? Actually if it already had non-negated hit, still block. Good.
     * Double negation: prefix "并非" to a safe negative must block. This is hard for local predicate; include.
   - The "恒真" trap: A test that just calls predicate on examples you wrote while looking at predicate can pass by overfitting. Use **pre-registered expected outcomes** before writing predicate, or holdout generated after. Also test via actual commit hook if problem 2.

Problem 2: Hook pure ASCII. Unit test asserts file non-ASCII lines <= baseline. It never runs. No CI, no mandatory green. 256 tests, 145 no auto path. Hook runs ~30 tests. Hook file must be ASCII, cannot add Chinese comments. Need decide wiring shape.

Options:
(a) add test to hook's batch: cost per commit + its runtime; but hook already runs tests, so direct. If test is cheap? Non-ASCII scan likely very cheap. This is best if test fast. But hook file must ASCII; command line can be ASCII. Need maybe add to list with ASCII comment? Or no comment.
(b) full suite entry + sentinel: creates overhead and complexity; sentinel can lie? Maybe not.
(c) move assertion into existing test already run by hook (no new process): best if there is a suitable test file already in hook batch; add ASCII check there. But modifying test may be okay; if test file not ASCII? The hook file must ASCII, but test can be? The assertion is about hook file. Moving into existing test avoids extra process. But if existing test is not related, may be confusing. Also if existing test already run, then it will run. But if you move assertion into existing test, you must ensure it actually executes. Could be best: no new process, no hook edit maybe? Wait if existing test is already in hook batch, then just modify that test to include the ASCII check. This avoids adding new test to hook batch. But if the existing test is in a file that might be skipped/conditional, need verify. Also the hook file remains ASCII because no edit. This seems optimal under constraints: (c) "把该断言搬进钩子里已有的某个测试（不新增进程）". But is it semantically okay? We need likely answer: (c) if you can find a cheap, always-run existing test in hook batch and the assertion is tiny; else (a). The question asks "最佳形状". We need judge.

Let's analyze options. The test exists but not run. Hook runs ~30 tests. Adding a new test to hook batch costs its runtime. The test likely just reads hook file and counts non-ASCII lines; very cheap. But every commit + process? If adding to batch maybe if hook runs tests via a single pytest invocation with list, adding a test to list may not spawn extra process? Depends. If hook invokes `pytest tests/...` list, adding one test file may just run within same pytest process, negligible if test cheap. If hook runs each test as separate command, + process. But likely 30 tests maybe list. The cost is small. But constraint mentions cost, so maybe prefer (c) to avoid new process. However moving into existing test can be risky: if existing test is not in hook batch? Need "钩子里已有的某个测试". So yes.

But there is an even better (d): Use the hook itself to check its own ASCII at top, e.g., add a shell `LC_ALL=C grep -n '[^ -~]' "$0"`? Wait hook file must pure ASCII. But if you add a check inside the hook that reads itself and fails if non-ASCII, that's self-referential. But you cannot write Chinese comment. You can add ASCII shell code. This runs on every commit before tests. It directly enforces the property on the hook itself. But if someone inserts non-ASCII into the hook, will the hook still execute? The problem: non-ASCII in shell can cause interpreter乱码. But if the non-ASCII is in a comment or string, shell may still execute until problematic line? If the check is before the offending line? If non-ASCII is added after the check, the check reads whole file and fails before? Wait shell executes sequentially. If the non-ASCII is later, the check at top can run and detect it, then exit non-zero before reaching the bad line. If the non-ASCII is before the check, the shell may already break. But the hook file itself has the check; if someone adds Chinese before the check, interpreter may fail before check. But if it's in a comment, maybe okay? But the check cannot guarantee if non-ASCII before it breaks interpreter. However we can put check at very top. But editing hook file to add check must be ASCII. This is option (d) "别的": self-check in hook. Is that best? The unit test already does this, but hook itself running the check would catch it even if tests not run? Actually hook runs on commit; if the check is inside hook, it runs as part of hook. But if the hook file is corrupted by non-ASCII, will it run? If the non-ASCII is added after check, check catches. If added before check, interpreter may fail. But the check at top is first line after shebang. If someone adds Chinese after shebang but before check? They would be editing before check, making check not first. But if it's a comment, shell may ignore. The check reads file and fails. So maybe okay. But the hook file must remain pure ASCII; adding shell code is ASCII. This is the most direct: the hook enforces its own ASCII invariant. However the unit test also exists; can move assertion into hook? Wait the assertion is "hook file must be pure ASCII". The hook can check itself. But if the hook is not run? It is a commit hook, so it runs on commit. That is an automatic path. This solves without adding tests to hook batch. But the question asks "把一条断言接回自动通路" and options include (c) move into existing test. Option (d) other. Is self-check better than test? Need think.

The hook file must be pure ASCII because non-ASCII in hook caused interpreter乱码. If we add a self-check inside the hook, the hook itself is the subject. But if the hook file becomes non-ASCII, the shell might fail to parse or execute incorrectly, so the self-check may not run. However the check is at top; if the non-ASCII is added after it, it runs. If non-ASCII is added before it, the file is already corrupted before the check. But any edit that adds non-ASCII before the check would likely be detected by the check? Wait if the non-ASCII is on line 2, and check is line 3, the shell reads and executes line 2 first. If line 2 is a comment with Chinese, shell ignores it; then line 3 check runs and fails. If line 2 is a command containing Chinese, shell may try to execute and fail before check. So not foolproof. But the purpose is to prevent future non-ASCII; most additions are comments/strings later. The unit test reads file and counts lines; it would fail if any non-ASCII regardless of position. But it only runs if wired. The self-check inside hook can be placed immediately after shebang and before any other command, so any non-ASCII before it would have to be inserted between shebang and check; if it's a comment, shell ignores; if code, likely syntax error and hook fails (so commit blocked anyway). Thus self-check may be robust enough: if non-ASCII causes execution error, commit blocked; if not, self-check catches. But the check itself must not use non-ASCII. It can use `LC_ALL=C grep -n '[^ -~]' "$0"` or `perl`. But shell portability? `grep` with bracket range? Need avoid locale. Use `LC_ALL=C grep -n '[^ -~]' "$0"`. However newline? The file includes newlines, not in range? `[^ -~]` matches any byte not space through tilde, including newline? In grep, lines are stripped of newline, so no. It will match tabs? Tab is not in space-tilde, so it would flag tabs as non-ASCII? The constraint is pure ASCII, tabs are ASCII (0x09). `[^ -~]` excludes tab, newline, CR. So it would flag tabs and CR. If pure ASCII includes tabs, need pattern `[^\x00-\x7F]` not portable. In shell: `LC_ALL=C grep -n '[^[:print:][:space:]]'`? Hmm. Better use `LC_ALL=C grep -nP '[^\x00-\x7F]'` if GNU grep. Or use Python? But hook may not have Python? It runs tests, likely. But adding Python process to hook costs. The unit test already checks non-ASCII lines ≤ baseline. The hook self-check can be simple: `LC_ALL=C awk 'BEGIN{status=0} { if ($0 ~ /[^\x00-\x7F]/) { print "non-ASCII at line " NR; status=1 } } END{exit status}' "$0"`? Awk portability with `\x` maybe not. Could use `perl -ne`? Not guaranteed. Shell can use `LC_ALL=C grep -n '[^ -~]' "$0"` but flags tabs. The hook may have tabs? If not, okay. But "pure ASCII" usually includes tabs. The existing unit test counts non-ASCII lines, likely ignores tabs? It counts characters >127. We can use `LC_ALL=C grep -n '[^ -~]'` catches tabs too, so if hook has tabs, false positive. Better use `LC_ALL=C grep -n '[^[:print:][:space:]]'`? Actually POSIX character classes in C locale: `[:print:]` = printable characters including space? `[:space:]` includes tab/newline. `[^[:print:][:space:]]` would match control chars not space. But non-ASCII bytes in C locale are not in print/space, so match. It would not match tab because space. It would match CR? CR is space? In C locale, `[:space:]` includes CR? Yes. So okay. Command: `LC_ALL=C grep -n '[^[:print:][:space:]]' "$0"`. But does it catch bytes >127? In C locale, yes, because not in POSIX print/space. This is portable. If any output, fail. But this checks entire file including shebang. Good.

But wait the hook file must be pure ASCII. If we add this self-check, we are editing the hook file. The edit is ASCII. It adds lines, increasing non-ASCII baseline? No, ASCII lines. The unit test counts non-ASCII lines ≤ baseline 25. But the hook currently has 25 non-ASCII lines? Wait "钩子里现在正好 25 行非 ASCII（基线用满）." That means the hook file itself currently has 25 lines containing non-ASCII! But earlier "钩子文件自身必须纯 ASCII（曾经有人往里写中文...）". Contradiction? Let's re-read: "背景：仓库里有一个提交前钩子（shell 脚本）。钩子文件自身必须纯 ASCII（曾经有人往里写中文，导致解释器乱码）。钉住这条约束的是一条单元测试（断言该文件里非 ASCII 行数 ≤ 一个基线）。实测现状：... 钩子里现在正好 25 行非 ASCII（基线用满）。" Wait if hook must be pure ASCII, why does it have 25 non-ASCII lines? Maybe the hook file is not the same? Or "钩子文件自身必须纯 ASCII" but baseline allows 25 non-ASCII lines? That's contradictory. Maybe the baseline is for **repository**? Let's parse: "钉住这条约束的是一条单元测试（断言该文件里非 ASCII 行数 ≤ 一个基线）." If hook must be pure ASCII, baseline should be 0. But "钩子里现在正好 25 行非 ASCII（基线用满）" means the assertion is not pure ASCII but allows up to baseline 25. Maybe the constraint is "must be pure ASCII" but legacy has 25 non-ASCII lines? Hmm. Could be that the hook file is not the shell script itself? Wait "钩子文件自身必须纯 ASCII（曾经有人往里写中文，导致解释器乱码）" means should be 0. But the test asserts non-ASCII lines ≤ baseline. Baseline maybe 25? That would not enforce pure ASCII. Unless baseline is 0 but "用满" means 0? No, 25 non-ASCII lines. Maybe I misread: "钩子里现在正好 25 行非 ASCII（基线用满）" maybe "the hook currently has exactly 25 lines that are non-ASCII (baseline used up)" -> the test allows a baseline of 25, not 0. This is odd. Maybe the hook file is a shell script with Chinese comments? But then it's not pure ASCII. The problem says "钩子文件自身必须纯 ASCII" but then baseline? Could be that the hook file is **the test file?** Let's re-read carefully:

背景：仓库里有一个提交前钩子（shell 脚本）。钩子文件自身必须**纯 ASCII**（曾经有人往里写中文，导致解释器乱码）。钉住这条约束的是一条**单元测试**（断言该文件里非 ASCII 行数 ≤ 一个基线）。

实测现状：
 · 这条测试**不在任何自动通路上**：它既不在提交钩子点名跑的那批测试（约 30 个）里，也不被别的测试 import 或触发 ⇒ **它从不运行**。
 · 钩子里现在正好 25 行非 ASCII（基线用满）。
 · 这个仓库**没有 CI**，也**没有「提交前必须全套绿」的强制**。
 · 仓库里有 256 个测试文件，其中约 145 个**没有任何自动通路**。

Maybe "钩子" here refers to **the hook's test file?** Wait "钩子里现在正好 25 行非 ASCII" might mean the **test file** contains 25 non-ASCII lines? No, the unit test asserts the hook file has non-ASCII lines ≤ baseline. If the hook file is supposed pure ASCII, baseline should be 0. But it says 25 lines non-ASCII. Could be that the hook file is a **Python hook**? Maybe "钩子文件" is not the shell script but a file that is allowed some non-ASCII baseline? The constraint says cannot write Chinese comments in it. Hmm.

Maybe a typo: "钩子里现在正好 25 行非 ASCII（基线用满）" means the **unit test file** has 25 non-ASCII lines? No.

Let's consider: The hook is a shell script. It must be pure ASCII. But currently it has 25 non-ASCII lines? That would violate. Maybe the "baseline" is 25 non-ASCII lines, so the test passes despite not pure ASCII. The problem asks how to rewire the assertion "钉住某文件必须纯 ASCII" back to automatic path. Maybe the assertion actually allows baseline 25, so not pure. But the goal is to prevent increase; maybe legacy non-ASCII already there. The hook file has 25 non-ASCII lines but still works? "曾经有人往里写中文，导致解释器乱码" maybe some lines are Chinese comments but not executed? Hmm.

Need handle this in answer. We can note the contradiction: if the requirement is truly pure ASCII, baseline must be 0; if baseline is 25, the test enforces "no worse than legacy", not "pure ASCII". The best wiring should first pin baseline to current exact count and fail on any increase, then ratchet to 0. But the problem says "钩子里现在正好 25 行非 ASCII（基线用满）" so adding a self-check that fails on any non-ASCII would fail immediately. So option (d) self-check inside hook that rejects any non-ASCII is not possible unless you first clean the hook. Ah! That's key. The hook currently has 25 non-ASCII lines. So you cannot add a self-check that fails on any non-ASCII because the hook would always fail. The existing unit test allows ≤ baseline 25. So the wiring must enforce "non-ASCII lines ≤ 25", not pure ASCII. Or maybe you can clean the 25 lines? The problem says "钩子文件自身必须纯 ASCII" but "钩子里现在正好 25 行非 ASCII（基线用满）". Could be a trap: The test baseline is 25, so the file is not pure ASCII. The constraint says must be pure ASCII, but reality has baseline. Maybe the correct action is to **move the assertion into an existing test** that runs, and also **ratchet baseline down to 0** after cleaning? But question 2 asks "把一条「钉住某文件必须纯 ASCII」的断言接回自动通路，最佳形状？" The assertion is already a test with baseline. Need wire it.

Options:
(a) add test to hook batch: cost + its runtime. Since hook runs on commit, and test is cheap. But if baseline is 25, it will pass. To prove wiring, create a violation by adding a non-ASCII line beyond baseline? Actually current baseline used up, so adding any non-ASCII line to hook should make test fail. But if you add a non-ASCII line, the hook itself may break? Maybe add a Chinese comment line. The hook runs the test; if the hook has non-ASCII line, will it still execute? If it's a comment, yes. The test counts and fails. That's a reproducible action: add one Chinese comment to hook (non-ASCII line) -> commit should fail due to test. But wait if you add a Chinese comment to hook, and the hook runs the test, the shell reads the Chinese comment. If the shell is not UTF-8? Maybe it ignores comment. If it causes乱码 before running test? Comments are ignored by shell, so okay. But if the non-ASCII is in a command/string, might break. For test, add as comment. Then hook runs test, test sees 26 non-ASCII lines > baseline 25, fails, hook exits non-zero, commit blocked. This proves wiring. Then remove line. This is good.

(c) move assertion into existing test already in hook batch: no new process. But if the existing test is in the batch, adding the ASCII check there will run. To prove, same action. This is likely best if there's a suitable existing test. But if you modify an existing test, you need ensure it's not skipped/conditional. Also if the existing test file itself is subject to ASCII? Not relevant. The hook file remains unchanged? Actually you don't modify hook, so no new non-ASCII. This avoids adding a new test to hook's list. But if existing test is e.g., unrelated, it may be less discoverable. But constraints favor.

(b) full suite entry + sentinel: This is heavy. No CI. Sentinel can be gamed. Not best.

(d) other: Add a `pre-commit` hook (or the existing hook) to run a **single cheap check** (not full unit test) that replicates the assertion, e.g., `LC_ALL=C grep -n '[^[:print:][:space:]]' path/to/hook | ...` but allow baseline? Since current has 25 non-ASCII, you can check count ≤ 25. But if the check is inside the hook itself, it can count its own non-ASCII lines. But if it has non-ASCII lines, shell might still run if they are comments. You can add a shell function at top that counts non-ASCII lines in `$0` and compares to 25. This is even cheaper than running Python test. It doesn't require test runner. But it's inside the hook, so it runs on every commit. It enforces baseline. If someone adds a non-ASCII line, count >25, fail. This is direct. But the hook file must remain ASCII? It already has 25 non-ASCII lines. Adding ASCII check is okay. But the check itself uses `$0` to count. It can be portability issue. Also if the non-ASCII line breaks the shell before the check, commit may fail anyway. But if added as comment after check, check catches. This is a strong option. However the problem asks "接回自动通路" not necessarily unit test. Option (d) could be best: put the invariant check directly at the top of the hook, not as a test. But the original assertion is a unit test; duplicating logic in hook risks drift. Better to call the existing test? But that costs test runtime. The assertion is just a count; duplicating is cheap. But then two sources of truth? You can keep unit test for documentation and add hook check. But duplication may drift. Alternatively, hook can call the test with `pytest path::test` (option a). If test is cheap, simplest and no drift. Which is best?

Need weigh constraints:
- "提交钩子本身会跑一批测试，往里加一个 = 每次提交都多花它的耗时。"
- "该钩子文件必须保持纯 ASCII ⇒ 不能往它里面写中文注释（连解释文字都不行）。"
- "一条存在但不在任何自动通路上的断言 = 不存在."
They ask "最佳形状" among (a)-(d). The likely intended answer: **(c) 把该断言搬进钩子里已有的某个测试** if possible; else **(a) 加进钩子点名的那批**. Because (b) full suite + sentinel is overkill and indirect; (c) no new process. But need consider current hook has 25 non-ASCII, so moving into existing test is fine (no hook edit). If no suitable existing test, (a) is simplest. Option (d) self-check inside hook may be best but violates "不能往它里面写中文注释" only no Chinese, but ASCII code okay. However if the hook file itself has non-ASCII baseline 25, adding self-check that enforces ≤25 is possible. But if the check is inside the hook, it runs before tests; if it fails, commit blocked. It doesn't add test process. But it duplicates logic and if the hook is corrupted by non-ASCII that breaks shell before check, might not run. The existing unit test is external and more robust. But wiring it into hook batch ensures it runs. The question likely expects a choice from options. They mention (c) explicitly. I'd recommend (c) if possible; otherwise (a). But also mention (d) as alternative: if no suitable existing test, add a direct ASCII self-check at top of hook (or call the test) but beware current baseline and shell parse. Hmm.

Let's examine problem 2 more. "钉住这条约束的是一条单元测试（断言该文件里非 ASCII 行数 ≤ 一个基线）。" This test is not run. "钩子里现在正好 25 行非 ASCII（基线用满）." If we move the assertion into an existing test in hook batch, the test will run and check hook file. But if the hook currently has 25 non-ASCII lines, the test passes because baseline 25. If someone adds a non-ASCII line, it fails. That's the goal. The hook file itself is not modified. This avoids adding process. But if the existing test is not related, it may be weird. But maybe there is an existing test that already checks file hygiene? If not, adding to existing test is moving assertion into an unrelated test. That's acceptable for a cheap check.

Option (a): add the test to hook batch. If hook invokes pytest with a list, adding one test file might not add process. But if it runs each test separately, + process. The problem explicitly says "往里加一个 = 每次提交都多花它的耗时". So they want avoid. Option (c) avoids new process. So (c) is best.

But there is a catch: If you move the assertion into an existing test, you **delete** the original test? If you just copy, there are two. The original still not run. But the assertion now runs as part of existing test. That's fine. If you delete original, the test name disappears; but the assertion is in existing test. The question says "搬进" (move into). So yes.

Need answer 2.1: 取 (c) if there is an existing test in hook batch that is cheap/always-run and not already too broad; otherwise (a) directly add the test. Not (b). Explain why: (b) full suite + sentinel adds indirection, sentinel can be stale, no CI, high cost; (c) no new process and uses existing automatic path. If no suitable existing test, (a) is simpler and less drift than duplicating. If you want zero test-runner overhead, (d) add a direct ASCII check at top of hook (counting lines against baseline) but this duplicates logic and can fail if non-ASCII before check breaks shell; so only as fallback.

Need give reproducible action to prove wiring. For (c) or (a): 
1. Find the hook's test list. Add/move assertion so it is executed by that list.
2. Deliberately create a violation: append a line containing a Chinese character (or non-ASCII, e.g., `# 中文`) to the hook file. Since baseline is used up (25/25), this should make non-ASCII line count 26 > 25.
3. Run the hook as a real commit would: `git commit --allow-empty -m "test hook ascii wiring"` (or invoke `sh .git/hooks/pre-commit`? Better actual commit). Expected: hook exits non-zero, commit rejected, with failure from that test/check.
4. Revert the line and commit should pass (or at least hook no longer fails for that reason).
This proves the assertion is on the path. If using (a), ensure the test command in hook is the one failing. If using (c), ensure the existing test's output includes the assertion (e.g., print name) or temporarily change expected to fail? Better: The violation itself causes failure; you can see the test name in output. To prove it's not some other check failing, make the only change a non-ASCII comment; if commit fails with that test's name, wired.

容易变恒真的地方:
- You add the test to hook, but hook is not executable / not installed / not used in your commit path (e.g., you commit with `--no-verify`, or core.hooksPath points elsewhere). The test never runs. To avoid: verify `git config core.hooksPath`, run actual `git commit`, not just `pytest`. Also check hook is executable.
- The test is skipped due to marker/conditional (`@skipif`, `pytest.mark.skip`, environment), or not collected because path not included. To avoid: run hook and inspect output for test name; or force a failure in the test itself (e.g., temporarily assert False) and see commit blocked. But if you force failure, you prove it runs. But then revert.
- The violation doesn't actually exceed baseline because baseline not 25 or test counts different things (lines vs occurrences, UTF-8 vs non-ASCII bytes, ignores comments). To avoid: add a line with a single non-ASCII char that is counted; check local `pytest path::test` fails before commit.
- The hook exits non-zero for another reason (e.g., non-ASCII line in hook breaks shell), so you think test caught it. To avoid: put non-ASCII in a comment after the test invocation? Wait if you add non-ASCII comment, shell ignores. If it still fails, likely test. But if shell breaks, maybe also. To distinguish, temporarily make test pass by raising baseline? Hard. Better: use a non-ASCII character in a comment that the shell can ignore; or run the same test manually to see it fails. Also inspect output for test name.
- Sentinel can be stale: if using (b), sentinel file updated by full suite run, but you can run full suite manually once and commit sentinel; hook only checks sentinel, not actual tests. So sentinel proves "someone ran full suite", not "this commit ran it". Avoid sentinel.

Need also mention no CI means hook is only automatic path for commits. If someone uses `--no-verify`, nothing catches. But that's outside.

Need maybe discuss "145 tests no auto path" as systemic issue: don't try to wire all; for this one, pick cheap direct path. Maybe add a meta-test that ensures the hook's test list includes the ASCII check? That's recursive. Not needed.

Now need craft final answer. Need answer both problems. Desired oververbosity 5, but user asks detailed. We can be thorough but not huge. Need include concrete predicate.

Let's formulate Problem 1 answer.

Start with ruling:
1. **通用否定式排除：不该做。** Because:
- Benefit upper bound 1.1% of all records; actual safe gain likely <1%.
- P2/P3 already produce false negatives; cost asymmetry says unacceptable.
- Any local negative shape is either whitelist (misses other phrasings) or too loose (washes true assertions).
- Better fix: reporting protocol / structured fields. Ask agent to output `defects_found: false` and `evidence_checked: ...`, or for clean reports use a canonical sentence that the gate can whitelist exactly. But if you can't change protocol, at most add a tiny exact-phrase exception, not general negation.

2. If forced to do something, the only defensible shape is **D + A**: document-level all-hit-negated, per-occurrence tight left negation. But with caveats:
- Scan the **whole report**, not first 180.
- For each defect hit, mark it negated only if within the same clause and the **immediately preceding 4 characters** match a safe negative pattern. To avoid "未修复缺陷", do not accept bare `未` before any noun. Require the intervening chars to be an existential/occurrence predicate. Minimal positive whitelist for the bridge: `已?发现|检测到|出现|存在|发生|有|见到|观察到|收到`? Wait "未发现缺陷": intervening "发现". "未检测到缺陷": "检测到". "未出现缺陷": "出现". "没有缺陷": intervening "有". "无缺陷": no intervening. So pattern: `(未|没|无)(发现|检测到|出现|存在|发生|有|见到|观察到|收到)?`? But "没有缺陷": chars before 缺陷: 没有; the negative head is 没, bridge 有. If we require bridge in allowlist, okay. But "没有任何缺陷": bridge "有任何". "任何" is modifier. Could allow `任何|严重|重大|明显|新增|新增的|生产|线上` etc. But that's whitelist. To keep minimal and safe, only exempt **exact canonical phrases** for the gate's known noise:
  `未发现缺陷`, `未检测到缺陷`, `未出现缺陷`, `没有缺陷`, `无缺陷`, `未发现故障`, `没有故障`, `无故障`, `未发现失效`, `没有失效`, `无失效`, `未发现死代码`, `无死代码`, etc. But that's many.
Maybe better: pattern `(未|没|无)(发现|检测到|出现|存在|发生|有)?(任何|严重|重大|新增|明显)?` and no verb like 修复/解决/处理. But this is still a whitelist. The question asks "具体到谓词的窗口/字表怎么写." We can give:
   - Window: left only, length ≤4 characters in the same clause (not across `。！？；，`? Actually "未发现缺陷" no punctuation. For "没有任何失效", length 4. For "未发现任何严重缺陷", length >4, so won't pass; conservative.
   - Negative chars: `未 没 无 不`? But `不` is dangerous ("不修复缺陷" = defects not repaired? Actually "不修复缺陷" could mean do not repair defects, defects exist? "不修复缺陷" as policy, not absence). For absence, `未/没/无/没有/未发现/未检测到/未出现/不存在`. Avoid bare `不` unless followed by `存在/有/发现`? "不存在缺陷" has 不 存在 缺陷; length 3. But "不缺少缺陷" double negative? "不缺少缺陷" means has defects. If we allow `不` + `缺少`, bad. So use only `未|没|无|没有|未发现|未检测到|未出现|不存在|未见`. But "未见缺陷" okay. "非" usually means "not" but "非缺陷" = not a defect, maybe okay? But "非缺陷" could be in "并非缺陷" etc. Conservative: omit `非`.
   - Bridge chars: allow only existential/occurrence: `发现|检测到|出现|存在|发生|有|见|见到|观察到|收到|任何|严重|重大|明显|新增|新增的|生产|线上`? This is messy. For minimal safe, just use exact strings: `未发现`, `未检测到`, `未出现`, `不存在`, `未见`, `没有`, `无`. If the hit is immediately after these (or within 4 with modifier?) Hmm.

Maybe state: "If you insist on D+A, I would not write a general char window; I would write a whitelist of safe left-context regexes:
`(?:未发现|未检测到|未出现|未发生|不存在|未见|没有|无)\s*(?:任何|严重|重大|明显|新增|新增的|生产|线上)?$` within 4 chars before the hit. Exclude any occurrence where between the negation and hit there is `修复|解决|处理|排除|关闭|修好|整改|遗漏|缺少` etc."
But this is a whitelist, and constraint (b) says whitelist guards silent outside list. That's acceptable for blocking because silence = block. Wait "白名单形状的守卫，在名单外永远沉默" means if you whitelist safe negatives, outside list it doesn't exclude, so it blocks. That's safe. The downside is misses noise. Since blocking, that's okay. So exact whitelist is actually the safe direction. So we can recommend: if doing, use a **safe-negative whitelist** rather than a broad negation char. That respects (b): outside whitelist, keep blocking. Good.

Document-level D: Pass only if every hit matches the safe-negative whitelist. Any hit outside whitelist -> block. This is zero relaxation relative to unlisted. But within listed patterns, there can still be double negation. To avoid double negation, add a guard: if the matched safe phrase is immediately preceded by `并非|不是|不|未?`? Actually "并非未发现缺陷": the safe phrase `未发现缺陷` is preceded by `并非`. We can require the safe phrase not be under a preceding negation within the same clause, e.g., preceding ≤4 chars contain `并非|不是|不叫|不能说|不代表|不等于`. But that's another whitelist of double negatives. Or simply if the char before the safe phrase is `非|不|未`? "并非未发现" has `非` before `未` (distance 1? 并 非 未). We can reject if the safe phrase starts with `未` and is immediately preceded by `并非|不是|不|非`. But double negation can be "不能说没有缺陷". Hard. To be safe, only accept safe phrases at clause start? "未发现缺陷" often at clause start after punctuation. But reports may say "本轮未发现缺陷". Preceded by "本轮" (not double negation). Could require no `并非|不是|不|非` within preceding 6 chars. That catches common. But not all. Mention residual.

Given constraints, maybe final: **Do not do it.** If forced, implement D+A as a **document-level all-hit safe-negative whitelist** and call it a noise patch. The predicate:
```
SAFE_NEG = re.compile(r'(?:未发现|未检测到|未出现|未发生|不存在|未见|没有|无)\s*(?:任何|严重|重大|明显|新增|新增的|生产|线上)?$')
```
But this only matches immediately before hit? Need include window. Actually `$` before hit. In Python, use `re.search` on `left[-8:]`? Let's design concrete:
For a hit at position `i` with term `w`, take `L = text[max(0,i-8):i]` (same clause). The occurrence is safe iff `L` ends with one of:
- `未发现`
- `未检测到`
- `未出现`
- `未发生`
- `不存在`
- `未见`
- `没有`
- `无`
with optional modifiers between the negative and `w`? Wait if `L` ends with `未发现`, then `w` immediately follows. That matches "未发现缺陷". For "未发现任何缺陷", `L` ends with "发现任何"? Not one of. Could include optional `(任何|严重|重大|明显|新增|新增的|生产|线上|的)*` after negative phrase. But if we include `的`, "未发现的缺陷" safe? yes. "未修复的缺陷" would not match because negative phrase `未` not in list unless we allow `未` alone. So we avoid. Pattern for L: `(?:未发现|未检测到|未出现|未发生|不存在|未见|没有|无)(?:任何|严重|重大|明显|新增|新增的|生产|线上|的)*$`. This matches "没有任何失效" (L ends "没有任何"? Wait term 失效, L = "没有任何"; pattern `没有` + `任何` -> yes). "无死代码" L="无". "没有坏了的模块"? term 坏了, L="没有"; pattern yes? But "没有坏了的模块" means no broken modules; yes. For #3 "没有任何失效/坏了的模块": term 失效 safe (L="没有任何"); term 坏了 L before = "失效/" maybe not safe -> D blocks. So #3 not pass. If we want #3 pass, need handle coordination: if a hit is after `/` and previous coordinated hit was safe, and no positive verb, treat as safe. But that's more complex and risky. So D+A eliminates #1 and #2, not #3. The problem says "消掉最常见的那类噪声" maybe #1/#2 are common. #3 maybe less.

But wait "没有任何失效/坏了的模块" could be handled by safe negative scoping over the whole noun phrase. If you want to eliminate #3, you need a more general but still safe pattern: if the hit is in a coordinated list following a safe negative, and there is no clause boundary, mark all coordinated hits safe. For example, detect `(未发现|没有|无)\s*([^。！？；]*)` and if all hits in that clause? But then "没有修复缺陷" would pass? Actually "没有修复缺陷" clause starts with 没有, contains 缺陷; if you mark all hits in clause safe, you'd pass incorrectly. Need require the clause contains only existential/absence predicate and nouns. Hard.

Thus D+A may not eliminate #3. The question asks "是否真能同时买到「消掉最常见的那类噪声」+「零放松」?" We can answer: It buys the common single-hit noise (#1/#2), not all three; zero relaxation relative to whitelist, but not absolute. Residual漏法 includes #3, double negation, scope errors, and unlisted synonyms.

Need maybe mention "P1 1/55, P2 4/55, P3 6/55" – even P3 only 6/55. D+A might catch maybe 2/55? Actually D+A with all-hit may catch #1/#2 and maybe some. Benefit smaller. So not worth.

Let's craft a clear ruling:

**Ruling 1**: Do not add general negation exclusion to the gate. Keep blocking. The gate's job is high-recall. The 1% reduction is not worth a single true defect missed. If the false blocks hurt, fix the **reporting protocol**:
- Define a canonical clean sentence, e.g., `本轮未发现缺陷（已查设计文档/记忆库）`? Wait gate requires evidence markers if hit. If clean report says "未发现缺陷", it still triggers because hit "缺陷". To avoid, tell agent not to use defect words in clean reports: "本轮无异常" instead of "未发现缺陷". But "异常" might not be in hit list. That eliminates noise without changing gate. Or use structured fields: `defects: []`, `status: clean`. Then gate checks structured field, not free text.
- If you must patch, add exact canonical clean phrases to a safe list. But that's a whitelist; outside list, block. It doesn't generalize.

**Ruling 2**: If forced to implement negation exclusion, take D+A with a safe-negative whitelist, not P2/P3. Minimal change:
- Replace "any hit -> block" with:
```
hits = find_defect_terms(text)
if not hits: pass
if all(is_safe_negated(text, i, term) for i, term in hits): pass
else: block
```
- `is_safe_negated`: same clause; left window ≤4? But with modifiers maybe up to 8. Use regex on `text[max(0,i-8):i]`:
```
SAFE_LEFT = re.compile(r'(?:未发现|未检测到|未出现|未发生|不存在|未见|没有|无)(?:任何|严重|重大|明显|新增|新增的|生产|线上|的)*$')
```
Actually this allows "没有修复缺陷"? L before 缺陷 = "没有修复" -> pattern `没有` + modifiers? "修复" not in modifiers, so no match. Good. "未修复缺陷" L = "未修复" -> pattern `未发现` etc? It doesn't match because `未` alone not in list. Good. "无修复缺陷"? L="无修复" -> `无` + modifiers? "修复" not allowed, so no. "未发现缺陷" L="未发现" -> match. "未发现任何严重缺陷" L="未发现任何严重" -> pattern `未发现` + `任何` + `严重` -> match. "没有任何失效" L="没有任何" -> `没有` + `任何` -> match. "没有坏了的模块" for 坏了 L="没有" -> match. Good.
- Also add a double-negation veto: if `SAFE_LEFT` match is immediately preceded by `并非|不是|不等于|不代表|不能说` within same clause, do not treat as safe. Example `并非未发现缺陷`: L before 缺陷 = "并非未发现" — pattern? `未发现` at end? Actually L="并非未发现"; pattern searches for `未发现$`, yes. But we veto because preceding char before match is "非"? We can check `text[max(0,i-8):i]` contains `并非|不是|不`? "并非未发现" contains "非"? We can check if `L` before the safe phrase contains `并非|不是|不|未`? But "未发现" itself starts with 未. Need parse. Simpler: if the safe left match starts at position `j`, check `text[max(0,j-4):j]` for `并非|不是|不|非`. For "并非未发现", j at 未, preceding "并非" -> veto. For "不能说没有缺陷", for 缺陷 L="不能说没有"; pattern `没有$`? Actually L ends "没有", safe phrase starts at 没, preceding "不能说" maybe within 4? "不能说" length3 -> veto. Good.
- Also veto if the hit is part of a larger term that reverses polarity? e.g., "不是没有缺陷" -> preceding "不是" -> veto.
- Then D: pass only if all hits safe and no veto.
This is a concrete predicate. But still whitelist; outside safe list blocks.

Need mention window: left only, max 8 chars for modifiers? The other gate used ≤4/10. For minimal, use left ≤8 and same clause. But if we allow modifiers, window can be longer. To stay tight, use regex anchored at term. The regex itself limits to listed words. Window not by raw distance but by pattern length. That's better. For safety, use left ≤8 or ≤12? If pattern `未发现任何严重` length 6. `未检测到任何生产` length? 未检测到(4)任何(2)生产(2)=8. So ≤8. But "未发现任何严重的生产缺陷" length >8. It will block. That's okay. Benefit lower but safe.

Need mention `字表`: negatives: `未发现|未检测到|未出现|未发生|不存在|未见|没有|无` (not bare `未`, `不`, `没` unless followed by allowed verb). Modifiers: `任何|严重|重大|明显|新增|新增的|生产|线上|的` maybe. Avoid `修复|解决|处理|排除|关闭|修好|整改` etc. Actually if we include `的`, "未发现的缺陷" safe. "未修复的缺陷" L before 缺陷 = "未修复的"; pattern? `未修复的` not in negatives. Doesn't match. Good. But if we allow `无` + `的`, "无的缺陷"? nonsense. Fine.
Should include `未见过`? "未见过缺陷" means haven't seen defects; safe? Maybe. But P1 can miss. Not necessary.

Need answer 3 specifically:
- D+A buys: if report has only one hit and it is in a safe negative pattern, it passes. This likely covers "未发现缺陷"/"没有缺陷". It does not buy all three FPs if #3 has another unnegated hit "坏了". It does not buy arbitrary negative paraphrases.
- Zero relaxation? Not absolute. It is zero relaxation *outside the safe-negative whitelist* because any unlisted hit blocks. But inside the whitelist, residual holes:
  1. Double negation: `并非未发现缺陷`, `不是没有缺陷`, `不能说没有故障`.
  2. Scope/verb: `未修复缺陷`, `未解决故障`, `没有修复缺陷` if your pattern accidentally treats `没有` alone? Our pattern avoids `没有修复` because `修复` not allowed. But if you use bare `没/未/无` it fails. So specify.
  3. Coordination: `没有任何失效/坏了的模块` has one safe, one unsafe; D blocks (misses noise, not relaxation). If you extend to coordination, risk.
  4. Quotation/instruction: `如果发现缺陷就阻断` no negation, blocks (no issue). But `未发现缺陷的规则`? Safe? "未发现缺陷的规则" means rule about not finding defects? Could be not a current assertion. It might pass if all hits safe, but could be a true statement about no defects? Ambiguous.
  5. Synonyms / unlisted defect words: "bug", "异常", "报错", "崩溃" not in list; gate silent. Whitelist shape outside list. But that's existing.
  6. Negation words in term: "无缺陷" vs "无缺陷恢复"? Hmm.
- So D+A is conservative but not zero relaxation; it trades missed noise for residual false negatives.

Need answer 4 test design. We can write:

**Bidirectional test design**:
- Create a table with `text -> expected`:
  - `must_pass` from known FPs (only those the predicate claims to handle; if using D+A, #3 may still be expected block unless you extend).
  - `must_block`: known true + adversarial:
    - `本轮发现一个缺陷：后台进程静默丢单。`
    - `没 OOM，但进程冻结了。`
    - `未修复缺陷 3 个。`
    - `并非未发现缺陷。`
    - `不是没有故障。`
    - `没有发现缺陷，但发现一个故障。`
    - `未发现缺陷；然而生产问题仍存在。`
    - `无缺陷？不，有一个。`
    - `没有任何失效/坏了的模块。` if D+A doesn't handle, expected block? Wait this is a known FP, if we want pass, D+A fails. We can include as `known_noise_not_handled` or extend predicate. If we choose not to do, no matter.
- Run actual gate function, not a copy.
- Assert old gate blocks all must_pass (to show false positives) and new gate passes them. Assert both old and new block must_block.
- **Holdout**: split into tuning set and held-out set. Generate sentences from templates independent of predicate:
  - Safe: `(本轮|检查完毕|今日|当前){neg}{defect}` where neg in {未发现, 没有, 无, 未检测到}, defect in list.
  - Unsafe: `(本轮|当前|经查){found}{defect}` or combine `safe + 但 + found`.
  - Double negation: `并非` + safe; `不是` + safe.
  - Scope: `未修复` + defect; `未解决` + defect.
  - Coordinated: `无 A / B` where A safe, B not.
  - JSON: `"defect": false`, `"defect": true`, `"defect": 0`, `"defect": no`.
- **Metamorphic properties**:
  1. If `gate(text) == pass`, then `gate(text + "但发现一个缺陷") == block`.
  2. If `gate(text) == pass`, replacing any defect term with an affirmative phrase must block.
  3. Adding a non-negated hit to a pass text must block (D property).
  4. Prefixing a safe negative with `并非` must block (double-negation veto).
- Avoid tautology:
  - Freeze labels before implementation; use holdout not used to design regex.
  - Use property-based generation with random seeds; not just the three examples.
  - Have a human review of any new pass vs old gate on 549 records. If new gate passes a record, it must be in the known FP set or manually verified as absence. If any new pass contains a non-negated hit or double negation, test fails.
  - The test must call the real gate entrypoint; a unit test on the regex alone is insufficient.
  - To avoid "my predicate recognizes my examples", include **negative controls**: strings that look like examples but are not safe. E.g., `未修复缺陷`, `无修复缺陷`, `没有修复缺陷`, `并非未发现缺陷`.
  - If using historical data, don't tune on all 55; hold out some.

Now Problem 2 answer more detailed.

Let's decide final recommendation for 2.1. I think: **(c) move the assertion into an existing test that the hook already runs**, if there is a cheap, always-run test in the batch; otherwise **(a) add the test directly to the hook's named batch**. Not (b). Option (d) direct self-check at top of hook as fallback only if test runner overhead is unacceptable and you can keep logic in sync. But since hook file must remain ASCII, you can add ASCII shell code. However current hook has 25 non-ASCII lines, so self-check must compare against baseline 25, not require zero. Also if non-ASCII breaks shell before check, it may not catch. So (c)/(a) better because external test can read the file even if hook is broken? Wait if hook is broken, will it run the test? If the hook file itself has bad non-ASCII, the shell might fail before running tests. Then the test inside hook won't run. But the commit hook is the shell script; if it fails to parse due to non-ASCII, commit is blocked anyway (good). If it parses but has extra non-ASCII, it runs tests; the test catches. So okay.

But if you add the test to hook batch, and someone adds non-ASCII to hook, the hook might still run (if non-ASCII in comment). The test catches. If the non-ASCII breaks shell, hook fails. Either way commit blocked. Good.

Need mention baseline: The test asserts ≤25, not pure ASCII. If the requirement is truly pure ASCII, the baseline must be ratcheted to 0. But question says baseline used up. We can say: "First clarify: with baseline 25, you are not enforcing pure ASCII; you are enforcing no regression. If pure ASCII is the real invariant, clean the 25 lines and set baseline 0. Otherwise, the wiring only prevents increase." This is important. The problem statement says "必须纯 ASCII" but reality contradicts. So answer should flag.

Let's craft 2.2 reproducible action:
- Suppose we choose (c): modify existing test `tests/test_hygiene.py::test_hook_is_ascii`? Actually existing test in hook batch. Add ASCII check there. Or if original test exists, ensure it's called by existing test.
- To prove: 
  1. Run the hook's batch command manually and see the assertion appears (e.g., `pytest path/to/existing_test.py -q` and grep test name). But that doesn't prove hook calls it.
  2. Create violation: append `# 中文` to the hook file. Since baseline is 25/25, this adds a non-ASCII line.
  3. Run the actual commit hook via `git commit --allow-empty -m "prove ascii wiring"`. Do not use `--no-verify`.
  4. Expected: commit rejected. Output shows the existing test/assertion failing because non-ASCII lines = 26 > 25. 
  5. Remove the line; same commit command now succeeds (or proceeds past that check).
- If using (a), same but output shows the newly added test name.
- If using (d) self-check, same but output shows shell check failing.

Where it becomes tautological:
- You run `pytest` manually, not the hook. The hook may not call it. So must run actual `git commit`.
- You commit with `--no-verify` or `core.hooksPath` points elsewhere. Check `git config core.hooksPath` and hook executable.
- The test is skipped or not collected. Check output for test name; or temporarily set an unconditional `assert False` in that test and see commit blocked. Then revert. But if you set assert False, it proves it runs. That's a robust "canary".
- The violation doesn't exceed baseline (e.g., baseline 25 but test counts non-ASCII bytes not lines; adding one line with one char still 26 lines. Good). Or test ignores comments; choose a violation it counts.
- Hook fails for another reason (e.g., shell parse error from Chinese). Put the Chinese in a comment after the test invocation? Wait if you append `# 中文` at end of hook, the shell will execute test before reaching the comment? Actually the hook runs sequentially. If the test invocation is before the end, it will run and then later the shell sees the comment and ignores. So failure is from test. Good. If you append at top, shell may ignore comment but test later catches. Either way. To avoid other reasons, run local test manually and see it fails.
- Sentinel (if used) can be stale: full suite entry writes sentinel after running; hook checks sentinel. You can manually create sentinel without running. So not robust.

Need maybe mention "145 tests no auto path" suggests adding a meta-test that fails if important tests aren't in hook list? But that's broad. For this one, just wire it.

Now let's structure final. We'll answer Problem 1 then Problem 2. Use headings.

Need be concise but detailed enough. Desired oververbosity 5. We can use bullet lists and concrete regex.

Let's write Problem 1 in Chinese:

```
裁定：
1) 不做通用否定式排除。...
2) 若被迫做，选 D+A，但只能是 safe-negative whitelist，不是 P2/P3。...
```

Then predicate:
```
def is_safe_negated(text, i, term):
    clause = text[clause_start(i):i]  # same clause
    L = clause[-8:]  # or regex left
    return SAFE_LEFT.search(L) and not DOUBLE_NEG.search(clause[-12:])
```
`SAFE_LEFT = r'(?:未发现|未检测到|未出现|未发生|不存在|未见|没有|无)(?:任何|严重|重大|明显|新增|新增的|生产|线上|的)*$'`
Maybe need include `未发现` etc. If term is "失效" and L="没有任何", pattern `没有` + `任何` -> yes. If term is "坏了" and L="没有", pattern `没有` -> yes. Good.
Double-neg veto: if the safe match is preceded by `并非|不是|不|非|未`? Actually "未未发现"? Hmm. Use `r'(?:并非|不是|不能说|不代表|不等于|不)\s*$'` before the safe match. But if safe starts with `未`, preceding `不` in "不未发现" rare. We can check preceding 4 chars before safe match for `并非|不是|不|非`. For "不是没有缺陷": safe match `没有` starts at 没, preceding `不是` -> veto. For "并非未发现缺陷": safe match `未发现` starts at 未, preceding `并非` -> veto. For "不能说没有缺陷": safe match `没有`, preceding `不能说` -> veto. Good.
But this still doesn't catch "没有缺陷？不，有" because the hit "缺陷" safe, then later "有" no hit? Actually "有" not defect term. The report says there is one? Wait "没有缺陷？不，有" means there is a defect, but the defect term is only in negated phrase, and "有" refers to it. The gate would see hit "缺陷" safe and pass. This is a residual. To catch, need parse pronouns. Hard. Mention.

Then D:
```
hits = [...]
if all(is_safe_negated(...)): pass else block
```
If any hit outside safe whitelist -> block.

Then evaluate D:
- Buys: single-hit canonical negative reports.
- Does not buy #3 if "坏了" not safe; blocks. So not all three.
- Zero relaxation? No. Residual: double negation, anaphora, scope, coordination, quoted text, newly coined negative phrases, synonyms.

Then tests as above.

Problem 2:

```
裁定：
1) 选 (c)，有合适已有测试就跑在钩子批次里的那个；没有就选 (a) 直接加进批次。不要 (b)。(d) 可作为极简 fallback：在钩子顶部加 ASCII 自检，但必须复制基线逻辑且注意 hook 已有 25 行非 ASCII。
2) 证明：...
```

Need mention baseline contradiction:
```
先纠正：若要求纯 ASCII，基线应是 0。现在 25 行非 ASCII 意味着断言实际是“不增长”。要么先清到 0，要么明确这是 ratchet。
```

Reproducible:
```
1. 确认 hook 路径和 executable: git config core.hooksPath; ls -l .git/hooks/pre-commit
2. 向 hook 追加一行 `# 中文`（非 ASCII，作为注释，shell 会忽略）
3. 不用 --no-verify，执行 `git commit --allow-empty -m "prove ascii gate"`
4. 预期：commit 被拒绝，输出显示 ASCII/非 ASCII 测试失败（若用 c，显示已有测试名）。
5. 删除该行，再 commit，应不再因该测试失败。
```
If using (c), you need ensure the existing test is in hook batch. To prove, you can temporarily change baseline in test to 24? That would make hook fail even without violation. But better: the violation itself.

Where tautological:
- Manual pytest pass doesn't prove hook.
- Hook not installed/executable.
- `--no-verify`.
- Test skipped/not collected.
- Baseline not actually used up or violation not counted.
- Hook fails for other reason (non-ASCII breaks shell). To distinguish, run the test manually on the modified file and see same failure; inspect output.
- Sentinel stale.

Need maybe mention "如果只喂自己挑的样本" in Problem 1. We'll include holdout.

Let's now compose final answer. Need ensure not too long but covers. We can use sections.

Let's write in Chinese with clear rulings.

Potential final:

```
【问题1】
裁定：不做通用否定排除。...
```

Let's be precise with predicate regex. Use `re` in explanation.

Predicate window:
- Same clause, left context.
- `SAFE_LEFT = re.compile(r'(?:未发现|未检测到|未出现|未发生|不存在|未见|没有|无)(?:任何|严重|重大|明显|新增|新增的|生产|线上|的)*$')`
- Apply to `L = clause_text[max(0, i-clause_start-12): i-clause_start]`? Actually need window. Use regex on up to 12 chars left; if match at end, safe. Limit to 12. But pattern max length: `未检测到` 4 + `任何`2 + `严重`2 + `生产`2 + `的`1 = 11. So 12 ok.
- Veto double negation: `DOUBLE = re.compile(r'(?:并非|不是|不能说|不代表|不等于|不)\s*$')` applied to text before the safe match start. Or simpler: if `L` before safe match contains `并非|不是|不能|不` within 4 chars. We'll state.

But wait our safe pattern doesn't include `未` alone, so "未修复缺陷" won't match. Good. But "没有修复缺陷" L="没有修复" -> pattern `没有` + modifiers? "修复" not in modifiers, so no match. Good.
What about "没有发现缺陷": L before 缺陷 = "没有发现". Pattern `没有` + modifiers? `发现` not in modifiers. It would NOT match! Oops. We need include `没有发现` as safe. The negative phrase can be `没有发现`, not just `没有`. Similarly `未发现` is included. But `没有发现` = 没 + 有发现? Our pattern `(没有|未发现|...)` + modifiers. `没有发现` is `没有` + `发现`; `发现` should be allowed as part of negative phrase. So add `没有发现|没有检测到|没有出现|没有发生|不存在|未见`. Safer to include multiword negatives:
`未发现|未检测到|未出现|未发生|不存在|未见|没有发现|没有检测到|没有出现|没有发生|没有|无`
But if we include `没有` alone, "没有修复缺陷" L="没有修复" -> pattern `没有` + modifiers? `修复` not allowed, so no. "没有发现缺陷" L="没有发现" -> pattern `没有发现` matches if included. Good.
Also "没有任何缺陷": L="没有任何"; pattern `没有` + `任何` -> match.
"没有任何失效": match.
"没有坏了的模块": L for 坏了 = "没有" -> match.
"无死代码": L="无" -> match.
"未检测到任何故障": L="未检测到任何" -> match.
So regex:
```
SAFE_LEFT = r'(?:未发现|未检测到|未出现|未发生|不存在|未见|没有发现|没有检测到|没有出现|没有发生|没有|无)(?:任何|严重|重大|明显|新增|新增的|生产|线上|的)*$'
```
This is fine.

Double negation veto: If safe match is `未发现` in `并非未发现缺陷`, preceding `并非` -> veto. If safe match is `没有` in `不是没有缺陷`, preceding `不是` -> veto. If `未发现` in `不能说没有发现缺陷`? safe match is `没有发现`, preceding `不能说` -> veto. Good.

But what about "未发现缺陷" preceded by "不" in "不未发现缺陷"? nonsense. Fine.

Need mention `同一句` vs `同一分句`: Use clause split by `。！？；\n`; commas maybe not split because "没有缺陷，但发现故障" should be two clauses? If we split by comma, then first safe, second unsafe -> block. D all hits anyway. If we don't split, veto? D all hits: first safe, second non-safe -> block. So comma not critical. For double negation "并非未发现缺陷" same clause. Use sentence.

Now final.

Let's also mention "P1/P2/P3 data suggests D+A's recall will be nearer P1 than P3; if it doesn't even catch #3, gain may be <2/55". Actually P1 1/55, D+A maybe 2/55. So 0.36% of total. Very small. Thus don't do.

Let's write final now.
