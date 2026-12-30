# DeepSeek 咨询（2026-10-02）：设计文档审计拆成哪些可机械复跑的面、什么顺序

> ⚠ 提问已**抽象化**（⛔ 无内部路径 / id / 凭据）。
> ⚠ 触发条件：用户 2026-10-02 「分类、**依次通过 deepseek 顾问**、决策最优后执行到底」。

## 我的提问（全文）

> 你是一位软件工程 / 技术文档治理方向的资深架构师。请对一个具体问题给出**可执行的排序**，不要泛泛而谈。
> 
> ## 背景（已抽象化，无任何内部路径 / id / 凭据）
> 
> 一个**单人 + AI agent 长期维护**的量化系统仓库，累积了 **187 份顶层设计/规格/证据/裁决/交接类 markdown**
> （另有数千份归档的交接块）。代码与测试会**引用这些文档**，引用形式有三种：
> ① 路径引用（`docs/xxx.md`）；② **章节号引用**（`docs/xxx.md §7 (L2 约束本体)` —— 括号里写"它以为那一节是什么"）；
> ③ 裸行号引用。文档本身是一条**会腐烂的引用面**：一旦重排章节 / 插入一节 / 拆并，`§N` 会**静默指到别处**。
> 
> 现在要回答一个上位问题：「**这些设计文档可能存在问题**」。但「把 187 份通读一遍」对一个 agent 来说
> **不是一个可执行的动作**（不可复跑、不可证伪、成本随轮次增长）。所以只能把它分解成**可机械复跑的面**。
> 
> ## 已实测（本轮）
> 
> - 分母 187 份文档里，**被代码引用 ≥2 次的只有 15 份**；**44 份（23.5%）零代码引用且零文档被引**（"孤岛"）。
> - **章节号引用**：代码里共 **19 条**，逐条核到文档实际标题后 ⇒ **章节缺失 = 0 · 标签不符 = 0 ·
>   标签相符 = 3 · 无标签（无从核） = 15**。
> - **路径引用**：54 个不同路径 ⇒ **缺失 = 1**（那 1 个是某个第三方 skill 期望"你的项目应当提供"的文件，
>   ⛔ 不是本仓文档）。
> - **可证伪断言复测**：挑一份最关键的 09-06 设计文档，它列了 6 个"缺口"。逐条实测 ⇒ **3 条仍成立**，
>   **1 条缺口（"已证伪的因子没有闸门挡它回流"）实际已被后续代码关闭** —— ⚠ 而那份文档**通篇没有任何
>   更新标记**，仍以"未完成态"呈现，且代码把它当**背景**引用。
> 
> ## 约束（很重要，决定哪些处方可用）
> 
> 仓库当前处于一个**"机制冻结"**状态：⛔ **不许新增守卫 / 钩子 / 告警 / 待办条目**（人工点过名）。
> 即：**任何"再建一个检查"的处方都不可用**。可用的是：就地改文档、改已有的那个检查、把它降级成记录。
> 
> ## 请你回答（按可执行性排序，⛔ 不要"应该加强文档管理"这类话）
> 
> 1. 「**19 条里 0 条断**」这个结果，**够不够**支撑"这条通路是干净的"这个结论？⚠ 我担心的一个
>    **选择效应**：只有"写引用的人**顺手**写了括号标签"的那 3 条能被自动核，而**无标签的 15 条恰恰是
>    最可能断的**（写的人自己没在意）—— 这个担忧成立吗？如果成立，**在"不许新增检查"的约束下**，
>    有没有**已有的通路**能覆盖这 15 条？
> 2. 「**可证伪断言被后续工作改变、而文档无标记**」这个病，正确修法是哪个 —— (a) 就地加带日期的标记、
>    (b) 建自动探针（⚠ 冻结禁用）、(c) 只记进某处清单？请给判据：**什么样的"被改变"值得回标，什么样
>    不值得**（否则会变成被迫回标每一份历史文档）。
> 3. ⭐ 我**只查了两个面**（"引用还解析得到吗" + "可证伪断言还成立吗"）。对一个这种规模的文档语料，
>    **还有没有我漏掉的【整类】可机械执行的缺陷面**？请列举并**按"每条能抓到多少真缺陷 / 实施成本"排序**。
>    （例：文档之间互相矛盾 / 文档声明的模块与代码实际存在的模块对不上 / 同一事实在两处不同值 ……
>    请**补全并排序**，只给**能跑一条命令**就得到数的那些。）
> 4. 那 **15 份"权威文档"（被代码引用 ≥2 次）**该按什么顺序审、每份用**一个什么可复跑判据**审一遍？
>    ⛔ 不要"通读一遍"。
> 
> 请直接给排序与判据，长度不限。

### 结论（`content`）

总原则：**冻结下，下面所有“检查”都只能是一次性审计 / 改已有检查的 report 模式 / 写入现有审计记录；不新增 guard、hook、alert、TODO，不接入 CI 失败条件。**

---

## 1. 「19 条里 0 条断」够不够？

**不够，只能证明“§N 当前能解析到第 N 个标题”，不能证明“第 N 个标题就是调用方当初以为的那一节”。**

你担心的选择效应**成立，且是核心问题**：

- 可语义核验的只有 3 条，因为它们把“我以为那节是什么”写进了括号标签。
- 剩下 15 条没有标签，所以不存在可自动比较的“期望标题”。
- 一旦文档重排、插入、拆并，只要第 N 个标题还存在，这 15 条就**永远不会被现有 0 断结果发现**。
- 它们不一定“更坏”，但它们“坏掉也不会被现有通路抓住”。所以 `0 断` 只能支撑：**没有 out-of-range / 没有已编码标签冲突**，不能支撑：**这条通路是干净的**。

### 冻结约束下，覆盖这 15 条的已有通路

可用通路不是“再建检查”，而是：

1. **Git 历史恢复“引用写下当时的标题”**  
   对每条无标签 `docs/x.md §N`，找到引入该代码引用的 commit，从那个 commit 的 `docs/x.md` 提取第 N 个标题，与当前第 N 个标题比较。

```bash
for hit in $(rg -n --no-heading -o 'docs/[^ )`]+\.md §[0-9]+' code tests); do
  file=${hit%%:*}
  rest=${hit#*:}
  line=${rest%%:*}
  ref=${rest#*:}
  doc=${ref%% §*}
  sec=${ref##*§}

  c=$(git log --format=%H -S"$ref" -- "$file" | tail -1)
  old=$(git show "$c:$doc" 2>/dev/null | awk -v n="$sec" '/^#{1,6} /{i++} i==n{print; exit}')
  now=$(awk -v n="$sec" '/^#{1,6} /{i++} i==n{print; exit}' "$doc")

  [ "$old" = "$now" ] || echo "DRIFT $file:$line $ref | old=$old | now=$now"
done | tee section_drift.txt | wc -l
```

判定：

- `old == now`：至少从引用引入至今，第 N 个标题没有变过，可以暂时关掉。
- `old != now`：候选静默漂移。只审这些行。
- `old` 为空：该引用引入 commit 找不到或当时第 N 节不存在，直接进人工审。

2. **改已有 path 引用检查为 report-only**  
   既然已有检查会扫 `code -> docs/xxx.md`，就让它对同一批文档输出：`§N` 当前标题 + 引用引入 commit 的标题。只出表，不失败。这不是新增守卫，是把已有检查降级为记录。

3. **用同仓带标签引用当锚点**  
   对同一个 `(doc, §N)`，如果任何带标签引用存在，就用它的括号标签作为期望标题。多个标签冲突直接报冲突。这能覆盖一部分无标签引用。

4. **测试文件里的引用，用测试本身当辅助锚点**  
   如果引用出现在测试文件里，运行该测试只能证明代码路径还活着，不能证明文档语义正确。仅作辅助，不作主判据。

**结论：先跑 Git 历史恢复。跑完后，语义覆盖率从 `3/19` 变为 `19/19`。只有 `old==now` 的可以写“未发现漂移”；否则不能写“通路干净”。**

---

## 2. “可证伪断言被后续工作改变、文档无标记”的正确修法

正确修法是：

- **主修法：`(a)` 就地加带日期的标记。**
- **仅对明确历史归档 / 交接块 / 裁决快照：降级为 `(c)`，写进现有审计或 supersession 记录。**
- **`(b)` 自动探针禁用，冻结期不讨论。**

不能只做 `(c)`。因为 09-06 这种文档被代码当背景引用，清单不会出现在读者路径上；读者读到的仍然是“未完成态”。

### 什么“被改变”值得回标

值得回标，必须同时满足：

1. **文档仍是 live/authoritative**  
   被代码引用 ≥2 次，或被其他 live 文档引用，或含约束/门禁/接口/参数/风险。

2. **断言是可证伪的现在时陈述**  
   例如“缺口 X 存在”“闸门 Y 未实现”“默认值是 Z”“接口 A 接受 B”“模块 C 不存在”。

3. **真值已翻转**  
   后续 commit、测试、配置、指标或裁决把该断言从成立改为不成立，或反过来。

4. **不标记会误导动作**  
   读者会因此重复实现已关闭的闸门、放过已存在的风险、按旧接口写代码、按旧默认值配置。

5. **有替代证据可指**  
   能指向 commit、test、decision id、配置项或新文档。

### 什么不值得回标

- 历史快照、交接块、裁决记录，已经日期化且明确 immutable。  
  正确做法：在新 live 文档或现有 supersession 记录里写“已被 X 取代”，不改旧文主体。
- 纯观点、意图、未来计划，没有可执行判据。
- 同一 PR / 同一变更窗口内自洽，文档从未被外部引用。
- 已由新文档或顶注明确 supersede。
- 只是措辞、格式、重命名，不改变真值。
- 只影响实现细节，不影响决策、门禁、接口、参数、风险。

### 09-06 的具体处理

就地加日期标记，改顶部状态，保留原缺口文本作为历史，指向关闭它的 commit / test。  
不要建探针。不要只写清单。因为它被代码当背景引用，必须让下一个读文档的人第一眼看到状态已变。

---

## 3. 你漏掉的整类可机械执行缺陷面

下面按“预期真缺陷量 / 实施成本”排序。前 5 个先跑，通常能拿到最多数。

### 1. 反向路径：文档 → 代码 / 配置 / 脚本路径存在性

你只查了 `code -> docs/xxx.md`。没查 `docs/xxx.md -> code/path`。

```bash
rg -No --no-heading '`[^`]+\.(py|ts|tsx|sql|yaml|yml|json|toml|sh)`' docs/*.md \
| sed 's/^[^:]*:[0-9]*://' \
| tr -d '`' \
| sort -u \
| while read -r p; do [ -e "$p" ] || echo "MISSING $p"; done \
| wc -l
```

收益：高。成本：低。  
抓：文档声明的脚本、模块、配置、schema 文件已经不存在。

### 2. Markdown 内部链接 / 锚点

```bash
python - <<'PY' | wc -l
import re, pathlib, sys
for f in pathlib.Path('docs').rglob('*.md'):
    text = f.read_text(errors='ignore')
    for m in re.finditer(r'\[[^\]]+\]\(([^)#]+)(#[^)]+)?\)', text):
        target = (f.parent / m.group(1)).resolve()
        if not target.exists():
            print('MISSING', f, m.group(0))
        elif m.group(2):
            print('CHECK_ANCHOR', f, m.group(0))
PY
```

收益：高。成本：低。  
抓：文档间路径断、锚点断、重排后 anchor 失效。

### 3. 章节编号完整性：重复 / 跳号 / 重排证据

```bash
for f in docs/*.md; do
  awk '/^#{1,6} /{print FILENAME"|"$0}' "$f"
done | sort | uniq -d | wc -l
```

再补数字标题跳号：

```bash
rg -n '^#{1,6} +[0-9]+(\.[0-9]+)*' docs/*.md \
| awk -F: '{print $1" "$3}' \
| sort \
| uniq -c
```

收益：高。成本：低。  
抓：`§N` 依赖的编号不稳定、重复标题导致 anchor 歧义。

### 4. 代码 → 文档 `§N` 历史漂移，含无标签 15 条

用第 1 问的 Git 历史命令。  
收益：定向高。成本：低到中。  
抓：`0 断` 抓不到的“§N 还在，但指到别处”。

### 5. 文档 → 文档 `§` / 路径引用

你只查了代码里的 19 条 `§`。文档之间很可能更多。

```bash
rg -No --no-heading 'docs/[^ )`]+\.md( §[0-9]+)?' docs/*.md \
| sed 's/^[^:]*:[0-9]*://' \
| sort -u \
| wc -l
```

收益：高。成本：低。  
抓：设计文档互相引用时的腐烂面。

### 6. 参数 / 默认值 / 阈值 / schema 漂移

```bash
python - <<'PY'
# 从 docs/*.md 的表格和 `key: value` 提取 key/value
# 对每个 key，在 code/config 里找 `key.*value` / `key.*=.*value`
# 输出 key 存在但 value 不一致的行
PY
```

收益：高严重度。成本：中。  
抓：文档说默认阈值 A，代码实际 B；文档说 schema 有列 X，代码没有。

### 7. 反引号里的符号 / 模块 / 类 / 函数存在性

```bash
rg -No --no-heading '`[A-Za-z_][A-Za-z0-9_.]{3,}`' docs/*.md \
| sed 's/.*`\([^`]*\)`.*/\1/' \
| sort -u \
| while read s; do rg -q "\b$s\b" code || echo "MISSING $s"; done \
| wc -l
```

收益：高量。成本：中。  
抓：文档声明的模块、函数、类、配置名在代码里不存在。误报会有，按 authoritative docs 优先审。

### 8. 可证伪状态词 + 后续变更未回标

```bash
for f in docs/*.md; do
  rg -q '未完成|缺口|待定|必须|禁止|默认|阈值' "$f" || continue
  t=$(git log -1 --format=%ct -- "$f")
  c=$(git log --since=@$t --format=%h -- code tests config | head -1)
  [ -n "$c" ] && echo "$f $c"
done | wc -l
```

收益：高价值。成本：中。  
抓：09-06 这类“缺口已被关闭但文档仍以未完成态呈现”。

### 9. 跨文档同一 key 不同 value

```bash
python - <<'PY'
# 提取 `key: value` 和 markdown 表格
# 按 normalized key 分组
# 输出 distinct(value) > 1 的 key
PY
```

收益：高严重度。成本：中。  
抓：同一事实两处不同值，例如端口、路径、优先级、状态、版本、默认参数。

### 10. 重复 / 近重复文档

```bash
python - <<'PY'
# 对 docs/*.md 的标题和小标题做 shingle / simhash
# 输出相似度超过阈值的文档对
PY
```

收益：中。成本：中。  
抓：两个文档在讲同一件事，很可能互相矛盾或有一份已过期。

### 11. 裁决 / ADR / supersession 链未闭合

```bash
rg -n -e 'ADR-[0-9]+|裁决-[0-9]+|supersed|取代|推翻' docs/*.md
```

收益：中。成本：中。  
抓：新裁决取代旧裁决，旧裁决没有标记，代码仍可能引用旧裁决作为背景。

### 12. 裸行号引用越界 / 内容漂移

```bash
rg -No --no-heading '([^ :]+\.md):([0-9]+)' docs code tests \
| while IFS=: read f l; do
    [ "$l" -le "$(wc -l < "$f")" ] || echo "OUT_OF_RANGE $f:$l"
  done \
| wc -l
```

收益：中低。成本：低。  
抓：行号越界。内容漂移需要再叠加 Git blame 历史行内容比较。

### 13. Fenced code block 可编译 / 可解析

```bash
python - <<'PY' | wc -l
# 提取 docs/*.md 里的 ```python fenced block
# 用 py_compile 或 ast.parse 检查
PY
```

收益：中。成本：低。  
抓：文档示例代码已经语法错误，或 import 的模块已不存在。

### 14. 版本 / 日期 / 状态元数据不一致

```bash
rg -n 'version|版本|v[0-9]+\.[0-9]+\.[0-9]+' docs pyproject.toml package.json
```

收益：低。成本：低。  
抓：文档版本与包版本、changelog 日期不一致。

### 15. 索引可达性 / 孤岛

你已测 44 份零引用孤岛。再补一层：顶层文档是否能从 README / index 到达。

```bash
comm -23 \
  <(find docs -maxdepth 1 -name '*.md' -printf '%p\n' | sort) \
  <(rg -o 'docs/[^ )`]+\.md' README.md docs/index.md | sort -u) \
| wc -l
```

收益：低。成本：低。  
抓：没人能从入口找到的顶层文档。

### 16. 外部依赖期望缺失

你已有 1 条缺失路径是第三方 skill 期望“你的项目应当提供”的文件。  
这个不要算 repo 文档缺陷，单独分类为外部契约缺口。命令就是复用路径缺失检查，然后按路径归属分类。

---

## 4. 15 份权威文档的审序与判据

不要按文件名审。按**暴露 × 可证伪 × 误导成本**排序。

### 排序公式

对 15 份中的每份 `d`，先算：

```text
score(d) =
  10 * has_test_ref(d)
+ 7  * has_normative(d)
+ 5  * unlabeled_sec_refs(d)
+ 5  * closed_gap_candidates(d)
+ 3  * code_ref_count(d)
+ 3  * bare_line_refs(d)
+ 2  * outbound_code_paths(d)
+ 2  * inbound_live_doc_refs(d)
+ 2  * code_commit_after_doc(d)
- 1  * is_archived_or_immutable(d)
```

排序：

1. **被测试 / 断言引用的权威文档**  
   这是 executable contract，最优先。
2. **有“缺口 / 未完成 / 待定”且后续代码已变更的文档**  
   09-06 放这一层第一位。
3. **有无标签 `§` 或裸行号引用的文档**  
   引用面最危险。
4. **含规范性关键词的文档**  
   `必须 / 禁止 / 不得 / 默认 / 阈值 / 不变式 / 接口 / schema / 唯一`。
5. **代码引用次数高，且最后一次代码变更晚于文档修改的文档**  
   最可能已经漂移。
6. **仅作为背景引用、无规范性断言的文档**  
   最后审，只查路径 / 链接 / 符号存在性。

### 每份文档的统一可复跑判据

不是通读。对每份文档跑同一个 `claim -> artifact -> current truth` 三分类：

```bash
python audit_one_doc.py "$d" --since=$(git log -1 --format=%ct -- "$d")
```

脚本只做四件事：

1. 提取该文档中所有可证伪行：  
   `必须|禁止|不得|缺口|未完成|待定|默认|阈值|接口|schema|唯一`
2. 从行内提取 backticked artifact：  
   路径、符号、参数、数字、decision id。
3. 对每个 artifact 跑当前真值：  
   - 路径：`test -e`
   - 符号：`rg -q`
   - 参数：`rg -n "$key.*$value" code config`
   - 缺口：`git log --since=doc_mtime -- code tests config`
   - 裁决：查后续 commit / 新文档 / supersede 关键词
4. 输出五个计数：  
   - `UNMARKED_FALSIFIED`
   - `DRIFTED_SECTION`
   - `MISSING_ARTIFACT`
   - `PARAM_MISMATCH`
   - `SUPERSEDED_UNMARKED`

判定：

- `UNMARKED_FALSIFIED > 0`：按第 2 问判据决定是否就地加日期标记。
- `DRIFTED_SECTION > 0`：修引用或修文档，不能只记录。
- `MISSING_ARTIFACT > 0`：文档声明的代码对象不存在，优先审。
- `PARAM_MISMATCH > 0`：量化系统里高优先级，直接修文档或修代码。
- `SUPERSEDED_UNMARKED > 0`：加 supersession，不改历史主体。

这样 15 份不是“通读一遍”，而是每份产出一张可复跑的三分类表。

### 推理链（`reasoning_content`）

我们需要回答中文。问题要求可执行排序，不要泛泛。需要作为资深架构师/技术文档治理。需要针对具体抽象背景。需要回答四问。需要可机械复跑面，不新增守卫/钩子/告警/待办。可用就地改文档、改已有检查、降级记录。需要直接给排序与判据。

我们需要仔细思考。需要 create 可执行排序。不能实际访问仓库。要基于给定实测数据。需要提供可复跑命令/判据模板。应避免内部路径。可用抽象路径 docs/, code refs. 需要回答：

1. 19 条章节引用：0断够不够支撑通路干净？选择效应担忧成立吗？在冻结约束下，已有通路覆盖15条无标签。
2. 可证伪断言被后续工作改变、文档无标记，正确修法 (a)(b)(c)？判据：什么样的被改变值得回标，什么不值得。
3. 只查两个面，还有哪些整类可机械执行缺陷面？列举并按每条能抓真缺陷/实施成本排序。只给能跑一条命令得到数的。需要补全并排序。
4. 15份权威文档按什么顺序审、每份用什么可复跑判据审一遍。不通读。

需要高质量。可能需要设计排序。

需要想清楚。

背景：单人+AI长期维护量化系统仓库，187顶层设计/规格/证据/裁决/交接 markdown，数千归档交接块。代码测试引用文档：路径，章节号带标签，裸行号。文档是引用面会腐烂。机制冻结：不许新增守卫/钩子/告警/待办条目。可用就地改文档、改已有检查、降级记录。

已实测：
- 15 docs code refs >=2; 44 zero code zero doc被引孤岛。
- 章节号引用 code 19: 核到标题后 缺失0 标签不符0 标签相符3 无标签15.
- 路径引用54 distinct: 缺失1 third-party skill expected not repo doc.
- 可证伪断言复测：09-06设计文档列6 gaps; 3 still true, 1 gap closed by later code, doc no update marker, still "未完成态", code references as background.

Q1: Is 0 broken enough to conclude path clean? Selection effect. They worry only 3 with labels can auto-check, 15 no label most likely broken. Does concern hold? Under no new checks, existing pathway cover 15? Need answer. Need determine if selection effect成立? Yes partially. 0 broken among checkable 3 not evidence for 15. Because checkability correlated with conscientiousness, labels. Need not conclude clean. But also maybe since 15 no label, can't automatically核; however can use existing pathways: path references? Since section references are anchored in path. If path resolves, not section. Existing tests? Maybe code references docs and if doc path changed? Section missing? No. Existing "code uses docs as background" maybe no assertion. Need cover 15 without new checks. Existing pathways:
- Reverse path references from code to docs: grep all code/test refs to those docs. For each doc with section refs, list referencing code locations. Then for each no-label §N, derive actual section by counting headings in doc and compare to "what caller does with it" from code context / assertions around ref. But that's manual? Could be one command extract all 15 and surrounding code context. Is that a "已有的通路"? Maybe existing "路径引用检查" can be extended? The constraint says no new guard/hook/alert/todo. 改已有检查 allowed. So we can modify existing path-reference check to also emit a report (not guard?) or downgrade to record. But "不许新增守卫/钩子/告警/待办条目"; existing check can be changed. If there is existing check for path references? They mention 路径引用 54. Likely existing check. We can "改已有的那个检查" to, when path resolves, parse section refs and produce a non-blocking report? But that could be new guard? Need careful. It says any "再建一个检查"不可用. 改已有检查可用. So if existing check already traverses code refs, extend it to dump section refs and headings? But that's adding functionality to check. Allowed? They said 可用的是：就地改文档、改已有的那个检查、把它降级成记录。 So yes, modify existing path check to classify section refs, maybe non-blocking. But Q1 specifically "在'不许新增检查'约束下，有没有已有的通路能覆盖这15条？" There may be existing "code refs to docs" check. Use it. Another existing pathway: "文档被引" count? Maybe no.

Can cover 15 by converting unlabeled section refs into labeled section refs in code comments/tests? That's modifying code? The constraint allows改文档/已有检查/降级记录. Not mention code. But "就地改文档" could add stable anchors? Wait the problem: code has `docs/xxx.md §7 (L2 约束本体)` where parentheses label. For no label, no label. We can't modify code? Maybe can modify docs to include stable heading numbering? If section numbers shift, issue. Could add stable labels to headings? But no new guards. "就地改文档" means update stale docs. For unlabeled, perhaps add labels to code references? That's code change, not docs. But maybe code comments are not guards. However user asks in no new check constraint, existing通路. Could be: when you later touch those 15 call sites for any reason, add the label. But that's not mechanical. Need a concrete runnable command.

Maybe use "code coverage of docs" existing check. If existing check extracts all path refs, it can be modified to extract section refs with no labels and print "unlabeled section refs by doc". Then for each, run `awk` to print actual heading at §N. To compare semantic, need label. But can detect missing/out-of-range automatically: if §N > heading count or no heading. For no-label 15, even without semantic label, you can mechanically check whether §N points to an existing heading. The original "无标签（无从核）" likely means can't verify label because no expected label, but can still check §N exists? Wait they said "逐条核到文档实际标题后 ⇒ 章节缺失 = 0 · 标签不符 = 0 · 标签相符 = 3 · 无标签（无从核） = 15". They "逐条核到文档实际标题" maybe they did check actual heading exists? "无标签（无从核）" means cannot verify semantic match, but can know §N resolves? Hmm "章节缺失=0" among 19? If no label, can still check §N exists. They report 章节缺失=0 likely all 19 have a heading at that number. But "无标签（无从核）" means cannot know if intended section. So 0 broken? There are no missing sections. But "静默指到别处" could happen if section reordered and §N still exists but different content. Without label, you can't know intended. The selection effect: 15 no label most likely broken semantically. But can we mechanically detect? Need compare code's use to current section? That's semantic, not one command. Maybe use existing code tests: if code uses doc section as background, no executable assertion. But if code/test references section in a comment only, no.

Can we infer intended section from git history? Existing通路: `git log -S '§N' -- docs/xxx.md` or `git blame` on line? If code reference existed at a commit, and doc had section at that time. Then compare current heading at §N to historical heading when reference introduced. This is mechanical and uses existing version control. Good! This covers unlabeled 15. Command: for each code occurrence of `docs/xxx.md §N`, find commit that introduced that occurrence (git blame -L on code line), then check out that commit's doc and extract heading at §N; compare to current heading at §N. If heading changed, then reference may have silently drifted. This is a one-command-ish per reference. It uses existing git history, no new guard. Great. Also can use `git log -L` maybe. This is a strong answer. Selection effect: labels present were likely written by careful author; unlabeled are not necessarily more likely broken? Actually if no label, there's no semantic expectation stored, so "broken" is undefined until we recover historical intent. But risk of silent drift is higher because no label. The 0 missing only says §N resolves now. It doesn't say it points to what original author meant. So concern成立 as "0 broken" not enough. Cover via historical heading at introduction/blame, or via doc headings diff since reference introduced. If reference introduced before doc last reorganized, compare. Also if code changed, use code line blame. If doc reorganized, heading changed. This is mechanical. If heading changed and no label, flag. This is not new guard? It's an audit run, can be one-off or modify existing ref check to report. But freeze says no new guards; a report command is not guard/hook/alert/todo? They might consider not. We can say run as local audit, output to a record not a TODO. Or degrade: if existing check already parses refs, add non-blocking "drift report" and do not fail. But "不许新增告警" maybe report is alert? Hmm. We can make it "existing check mode: print count; no fail". But if no new checks, maybe one-off command is okay? They want executable sorting. I'll mention use existing check if exists; otherwise one-off audit command, not committed as hook. Constraint prohibits new guard/hook/alert/TODO, not one-off audit. But "可机械复跑的面" maybe yes.

Need answer Q1 clearly:
- 不够。理由：denominator only 3 semantically checkable; 15 unresolved. 0 missing is weak because section numbers can still resolve to wrong heading. Selection effect likely: labels indicate author had enough context to encode intent; unlabeled refs cannot be falsified. But not necessarily "most likely broken"; it's "most likely unverifiable", with higher prior for silent drift due to no anchor. 
- Existing通路: (i) git blame/history at code reference introduction to recover intended heading; compare current heading; (ii) existing path-reference check can be extended to output for each `§N` the current heading and the heading at the commit that introduced the reference; (iii) use code's surrounding identifier/assertion/test name to infer expected anchor? Maybe less mechanical. (iv) if doc has table of contents or numbered headings, check heading number stability. (v) use doc's own path-reference graph? Hmm.
- Need maybe classify 15 into: if §N's current heading has stable slug? compare historical. If historical heading == current heading, OK; if changed, mark doc or add label at code comment? But cannot new guards. "就地改文档" if reference now points to wrong section? But code reference is in code. To fix, update code comment or doc. But constraint says available "就地改文档、改已有检查、降级记录". Maybe if drift found, update doc to restore heading? Or add label in code? Not allowed? They didn't say cannot modify code comments. But likely allowed? We can propose: for each drifted unlabeled ref, if code context shows it's still relying on current section, add label to that code comment (not a guard) or update doc. But the question asks cover 15. Could "改变已有检查" to require labels? That would be new guard? No. But could be "降级成记录": record them as unlabeled, then fix as touched. But user wants executable. 
- We can propose a runbook: one command outputs 15 rows with doc, §N, current heading, code file:line, commit that introduced code ref, heading at that commit. Manually adjudicate semantic equality. But they asked "可机械复跑". Yes.

Q2: Correct fix for "可证伪断言被后续工作改变、而文档无标记": (a) 就地加带日期标记 likely correct, but not every change. (b) forbidden. (c) only list in some inventory? Maybe as fallback. Need judge criteria: what "changed" worth回标 vs not. Need define "可证伪断言" with lifecycle. We can propose:
- 值得回标 iff all:
  1. 文档当前仍以"未完成/缺口/待验证/禁止/风险存在"的现在时态陈述；
  2. 该断言有明确可执行判据（代码/测试/指标/参数/配置可查）；
  3. 有后续 commit/证据翻转其真值（从成立到不成立或反之）；
  4. 文档仍被代码/测试/其他设计引用为背景/决策依据，或位于权威文档（code refs >=2）；
  5. 回标成本小于误导成本：至少影响一个决策、门禁、优先级、接口或风险。
- 不值得回标:
  - 历史快照/交接块/裁决记录已明确 date/status/immutable；不要改历史，只在新文档 supersedes。
  - 断言本就是观点/意图/未来计划，无可执行判据。
  - 变化发生在同一 PR/同一工作流内且文档从未被外部引用。
  - 已由新文档明确 supersede，旧文档已标记。
  - 仅实现细节变化，不改变断言真值。
- Correct order: (a) primary for live authoritative docs; (c) for immutable historical archive as index/supersession record; (b) no. Maybe hybrid: (a) at top of doc with "Status changed: Gap X closed by commit/date; see Y" + in 09-06 specific, add update marker and adjust "未完成态" to "gap closed". If doc is historical evidence, use (c): add entry in existing changelog/decision log (not new TODO), and do not edit old? But they said 可用就地改文档、改已有检查、降级记录. So (a) and (c) allowed. Need choose. The question asks "正确修法是哪个" singular? We can say primary (a) for live docs; (c) only for historical archive/immutable records; (b) forbidden. Need provide decision tree.

Maybe need distinguish "可证伪断言" vs "状态陈述". For 09-06, it listed gaps; one closed. It is a design doc still referenced as background. Correct: patch doc in place with dated status marker near that gap: "Closed 2026-?? by ...; original gap kept below as historical". Also update summary status if it says "未完成态" to current. Since code references as background, stale "未完成" misleads. If doc is a decision record, add superseding note at top and leave body. If not referenced, maybe record in existing index/changelog. But don't backfill all history.

判据: "值得回标" if:
- Truth value changed after doc's own date.
- The statement is normative/operational (constraint, gap, risk, invariant, test expectation, module existence, parameter value).
- The old state is still presented as current and not already superseded/archived.
- There is an external consumer: code refs >=2, or tests, or active design.
- A reasonable agent/developer reading it would take a wrong action (e.g., implement a gate that already exists, ignore a closed issue, use wrong interface).
- You can cite new evidence: commit hash, test name, metric, decision doc.
Not worth:
- Historical logs, meeting notes,交接块, immutable裁决, dated evidence snapshots. For these, don't edit; add only a supersession pointer in the current live doc/index if needed.
- Cosmetic/naming changes that don't alter truth.
- Unreferenced orphan docs unless you are touching them.
- Plans that were never committed.
- "未完成" vs "已完成" if it's an aspirational backlog not used for decisions? Hmm maybe still if authoritative.

Need maybe define a "回标预算": only docs with code refs >=2 or tests or cited by other live docs; 15 authoritative + maybe 3? That avoids entire 187.

Q3: Missing whole classes of mechanically executable defect surfaces. Need list and sort by "each can catch多少真缺陷 / implementation cost". Need only those runnable with one command. We need propose many classes. Need sort. We need consider 187 docs. They already checked:
- Path reference resolution.
- Section ref label correctness (partially).
- Falsifiable assertion re-test (for key doc).
Need add:
1. Duplicate/stale identifiers: same module/API/table/column/config key mentioned in docs vs code symbols. Docs declare modules that don't exist, or code modules not documented.
2. Document-to-document contradictions: same fact two values. Mechanical: extract tuples (key, value) from standardized patterns? Hard with free markdown, but can use constrained patterns: parameters, thresholds, version numbers, paths, module names, statuses, dates. One command can grep patterns and detect duplicate keys with different values. Need maybe via existing templates. Sort.
3. Orphan docs (already have 44) but not just zero refs; also "stale by last modified vs code refs". Mechanical: docs not touched > N months and code refs >0? Or "top-level docs not in any index/TOC" (reachability from README/index). That's one command. Could catch discoverability defects.
4. Link graph cycles/broken anchors within docs: cross-doc links `[..](..md#anchor)` and heading anchors. Similar to path refs but internal markdown links. One command. High yield? Maybe.
5. Heading number collisions / duplicate section numbers / skipped numbers. Since §N references rely on order. Mechanical. If duplicate `## 7` or skipped, section numbering ambiguous. This is a defect class. High yield for section refs. Command extract headings. 
6. Section number references in docs themselves (not just code) to other docs. They only checked code's 19; docs likely have many `§N` references. Need include. Mechanical check same as code. This is a whole class: doc-to-doc path/section refs. Likely more than code. High yield.
7. Bare line number references. They mention code refs have bare line numbers. These rot. Mechanical: extract `file.md:123` or `docs/...#L123` and check line content at that line? But line numbers don't encode expected content. Can check if line exists; semantic via git blame/historical. High risk. Also docs may have bare line refs. 
8. Code symbols mentioned in docs not present in code (and vice versa for authoritative docs): `grep -o` identifiers vs `rg` code definitions. Mechanical if docs use backticks. High yield. 
9. Stale status markers: docs with "TODO/FIXME/未完成/待定/计划/必须/禁止" but no update in N days; or referenced by code. Mechanical. Can catch stale open claims. Maybe similar Q2 but whole corpus.
10. Duplicate docs covering same topic (near-duplicate). Mechanical via title/heading overlap, simhash, filenames. Can catch conflicting specs. One command with `simhash`? Maybe.
11. Dates / version mismatches: docs declare version X, code package version Y, changelog last date. Mechanical.
12. Tables of parameters/defaults drift: docs specify config defaults, code default constants differ. Mechanical parse markdown tables and code constants. High value in quant systems.
13. Interface/schema drift: docs define data schemas/columns, code/migrations actual columns differ. Mechanical via parse backticked fields and code SQLAlchemy/pydantic. High value but cost variable.
14. Test-doc drift: tests reference doc assertions? Maybe "tests cite doc sections" already. Could check tests that mention docs and are skipped. Mechanical.
15. Dead "authoritative" claims: docs claim "唯一真相源/source of truth" but multiple docs claim same domain. Mechanical keyword extraction. 
16. Contradictory normative keywords: "必须/禁止" in docs vs code allows. Harder.
17. Orphaned references from docs to archived handoff blocks? Mechanical path check.
18. Markdown syntax / anchor validity: broken internal anchors, duplicate heading slugs. Similar.
19. Stale generated docs: docs with generated markers out of sync with source. Mechanical.
20. Unordered/contradictory priorities: same issue appears with different priority. Mechanical extraction.
21. Glossary term drift: term defined differently across docs. Mechanical around "术语/定义".
22. Numbered requirement IDs duplicates/missing: if docs have REQ-001, check continuity, duplicates, references. Mechanical.
23. Cross-doc path references from docs not code. High.
24. Ownership/status metadata missing for live docs. But no new TODO? Mechanical count. Low value.
25. Code references to doc sections with no label: already.
26. External dependencies expectations (third-party skill) missing: already path missing 1 non-repo. Could classify external.
27. "Doc claims code path exists" vs actual code path: path refs in docs to code files. Mechanical. They only checked code->doc path refs? Actually path refs 54 distinct likely code references docs. But docs may reference code paths. Need check both directions. High yield.
28. "Code references docs that are archived/deleted/moved": path check.
29. "Doc references code paths that don't exist": mechanical. High.
30. "Doc section references in docs to sections that don't exist": mechanical. High.
31. "Code references doc section without label": mechanical.
32. "Line number refs out of range": mechanical. Low semantic but catches rot.
33. "Same path referenced by docs and code under different names": maybe.
34. "Conflicting decisions in ADR/裁决 docs": later裁决 supersedes earlier but earlier not marked. Similar Q2. Mechanical if docs have decision IDs and dates; check supersedes chains. High.
35. "Unresolved TODO/decision markers": existing? But freeze forbids new TODO. Mechanical count maybe.
36. "Stale links to archived handoff blocks": path check.
37. "Doc claims test coverage/gate exists" vs code test names. Mechanical.
38. "Doc claims parameter default" vs config. High.

Need sort by "每条能抓到多少真缺陷 / 实施成本". Need provide ranking. We don't have actual counts, but can estimate. We can maybe assign expected yield/cost. Need "只给能跑一条命令就得到数的那些". We can phrase as command skeletons using `rg`, `git`, `awk`, `python -c`. Need not exact command? They ask "只给能跑一条命令就得到数的那些". We should provide one-liner-ish. Could be pseudo commands. Need maybe rank.

Need maybe group into tiers:
Tier 0 already done: path resolution, section refs.
Tier 1 high yield low cost:
- Doc->code path existence (reverse path check). Command: `rg -o '`[^`]+\.(py|ts|sql|yaml|json|md)`' docs | ...` and test file existence. Actually docs reference code paths. High yield.
- Doc->doc path/link/anchor existence (including markdown links). Command: parse markdown links and check targets/anchors. Catches broken references in docs (likely many). High yield.
- Section-number integrity within docs: duplicate/missing/out-of-range headings. Command: `rg '^#{1,6} ' docs/*.md | awk ...`. Catches ambiguous §N anchors. High yield for doc corpus.
- Code/doc symbol existence mismatch for authoritative docs: extract backticked identifiers from 15 docs, check in code. Command: `rg -o '`[A-Za-z_][A-Za-z0-9_.]*`' docs/... | sort -u | while read id; do rg -q "\b$id\b" code || echo; done`. High yield but false positives.
- Parameter/default table drift: parse markdown tables in docs with keys, compare `rg` code constants/config. High value but medium cost.
Tier 2:
- Cross-doc contradictory values: numeric thresholds, versions, dates, statuses. Extract `key: value` / table cells. Command with Python. Medium yield, medium cost.
- Duplicate/near-duplicate docs by title/heading simhash. Catches conflicting specs. Medium.
- Supersession chain: docs with decision IDs/dates/status; check if older unresolved and referenced by newer. Medium.
- Status/TODO stale: docs with "未完成/待定/TODO" and no updates after N days; code refs >0. Medium.
- Line-number references out of range/content drift. Medium-low semantic, low cost.
- Doc references to archived handoff blocks. Low.
- Version mismatch package vs docs. Low.
- Orphan docs reachability from index. Already 44; can check not in index. Low-medium.
- Missing metadata for live docs. Low.
Need sort by "能抓到多少真缺陷 / 实施成本". We can assign score maybe "缺陷面大小 × 可判定性 / 命令复杂度". Need maybe order top 10.

Need be careful: "只给能跑一条命令就得到数的那些". We can include commands but maybe not exact due abstraction. We can define "one command" as an `rg`/`awk` pipeline or `python - <<'PY'`. That's fine. Need maybe mention output is counts, not necessarily fixes.

Q4: 15 authoritative docs审的顺序 and per-doc one runnable criterion. Need determine order. We don't know names except 09-06. Need propose ordering principle based on risk/exposure. The 15 docs code refs >=2. Need sort them. Criteria:
- First: docs referenced by tests/assertions or runtime code, not just comments.
- Then: docs whose section refs are unlabeled or bare line refs.
- Then: docs containing normative constraints/invariants/parameters/gates.
- Then: docs with highest code ref count and recent code changes after doc date.
- Then: docs with stale "缺口/未完成/必须" claims.
- Then: docs with cross-doc conflicts.
- Then: docs with path references to code modules.
- Then: docs with lowest heading stability? 
Need maybe produce a concrete scoring function to rank the 15. Use mechanically computable fields:
  score = 5*is_referenced_by_test + 4*has_normative_keywords + 3*code_ref_count + 3*unlabeled_section_refs + 2*line_refs + 2*last_code_change_after_doc + 2*gap_closed_unmarked + 1*has_parameter_tables + 1*outbound_code_paths + 1*cross_doc_inbound.
Then sort desc. This is a one command? We can compute with `rg`/git. Then for each doc in order, apply a specific check. But question asks "每份用一个什么可复跑判据审一遍" maybe same set? It says 15份权威文档该按什么顺序审、每份用一个什么可复跑判据审一遍. Could mean for each doc, one criterion. But better: order by score; for each, run a "doc-specific falsifiable assertion re-test": extract all normative/falsifiable claims and run probes. But they don't want通读. Need define one reusable判据 per doc type? Maybe "对每份，只跑一个命令：提取该文档中所有可证伪断言（关键词 + 反引号 + 数字/路径/符号/阈值），再对每条跑存在性/相等性检查，输出仍成立/已翻转/无法判定。" That's one generic command per doc. But maybe they want per doc one criterion? "每份用一个什么可复跑判据审一遍" Could be: for each doc, determine its "契约面" and run check. But no names. We can provide a generic per-doc audit command and a ranking formula. Also maybe categorize 15 by doc archetype: 约束/规格/证据/裁决/交接. For each archetype, one判据:
- 约束/规格: section references + code symbol/path existence + parameter defaults.
- 证据: re-run the evidence command/date and compare.
- 裁决: supersession chain: later裁决/commit contradicts, check status marker.
- 交接: stale refs to files/commands, TODOs, line numbers.
But Q4 says "那15份权威文档...该按什么顺序审、每份用一个什么可复跑判据审一遍". Could answer: order by "exposure × falsifiability", then for each run the same 5-check bundle? But "每份用一个" maybe not bundle. Hmm.

Maybe we can propose "审序" as:
1. 09-06 (known already has unmarked closed gap) first because known defect and code-ref background.
2. Any doc referenced by tests/assertions (executable contract).
3. Any doc with unlabeled § or bare line refs.
4. Any doc with normative keywords (必须/禁止/唯一/不得/默认/阈值) and parameter tables.
5. Any doc with code refs ≥5.
6. Any doc with latest code commit after doc last modified and no update marker.
7. Any doc with inbound doc refs from other live docs.
8. Remaining background docs.
But Q4 asks "15份权威文档该按什么顺序审" maybe we can define sort key and then give a table? We don't know actual 15. We can provide formula to compute order. That's executable. Then "每份用一个什么可复跑判据审一遍": For each doc, run:
- `audit_doc.sh docs/xxx.md` that outputs:
  1. all section refs to it and label/historical drift;
  2. all code paths/symbols it claims exist;
  3. all numeric params/defaults vs code;
  4. all "缺口/未完成/必须/禁止" claims and git age since last code change;
  5. all superseding docs/commits.
But that's multiple. Maybe they want one判据 per doc, but no names. We can say the判据 is "对这份文档的每个可证伪断言，用 `git log --since=doc_date -- <claimed_artifact>` + `rg` 验证当前真值；输出 `still-true / falsified / unmarked-change` 三分类。不需要通读，只跑提取器。" That's one command (generic) per doc. Then the order matters. That might satisfy.

Need maybe also address "机制冻结" constraints: no new guards. Our proposals should not add guards. We can say run as one-off audit, output to existing "audit record" doc or existing check's report mode; do not create TODO/hook. If modifying existing check, make it non-failing/report-only. For doc fixes, edit docs in place. For records, use existing changelog/decision log; no new list? Constraint says no new 待办条目. "待办条目" not no new list. But "只记进某处清单" maybe existing list. Use existing audit record. Need mention not add guard/hook/alert/TODO.

Need think deeper about Q1 selection effect. The concern: only 3 with labels can auto-check; 15 unlabeled most likely broken because writer didn't care. Is it成立? There is a selection effect but not exactly "most likely broken"; because unlabeled references are not necessarily wrong; they are unverified. In absence of label, we can't distinguish. But prior: if writer didn't write label, maybe less likely to maintain. However if a doc was reorganized, all unlabeled section refs would silently drift; labeled ones would be caught by check. So unlabeled are more likely to have accumulated uncorrected drift. So yes, concern成立: "0 broken" conditional on checkable labels is not representative. To support "通路干净", need either all 19 have labels or historical anchors checked. 0 missing section only proves no out-of-range, not semantic correctness. 
What existing通路 cover 15? 
- Git blame historical heading. Let's detail command:
```
for ref in $(rg -n --no-heading -o 'docs/[^ )`]+\.md §[0-9]+' code tests | ...); do
  doc=${ref%% §*}; sec=${ref##*§};
  codeline=$(rg -n --no-heading -F "$ref" code tests | head -1 | cut -d: -f1,2);
  commit=$(git blame -L $line,$line --porcelain $file | head -1 | awk '{print $1}');
  old=$({ git show $commit:$doc | awk -v n=$sec '/^#{1,6} /{h++} h==n{print; exit}'; });
  now=$(awk -v n=$sec '/^#{1,6} /{h++} h==n{print; exit}' $doc);
  [ "$old" = "$now" ] || echo "DRIFT $ref old=$old now=$now";
done
```
This uses existing git, no new guard. Also can use `git log -S` if blame not on comment? Blame works. If reference added before doc reorg, old heading at introduction. If code line was modified but reference unchanged, blame may show later edit. Better use `git log -S '§N' -- codefile` to find first commit? Actually `git log -S '§N' -- codefile` shows commits changing count of that string, the earliest (last in log) introduced. Use `git log --format=%H -S'§N' -- codefile | tail -1`. Then `git show $commit:$doc`. Good. Or `git blame -S`? `git blame -L`. 
- Existing path-reference check can be extended to parse section numbers and output current heading; for unlabeled, output historical heading. If the current heading differs from historical, flag. Then either update code comment label or update doc. This is not new check if existing check already scans refs. 
- Also if doc has a table of contents with anchors, check anchor stability? Not semantic.
- If code uses section as background only, maybe no action; if code/test asserts behavior described, run test. Existing test suite is an existing pathway: for each unlabeled ref in tests, the test itself is the semantic anchor. If test passes against current doc? Actually test doesn't read doc. But you can map test name to section. Not mechanical.

Need maybe mention "裸行号引用" existing pathway: git blame historical line content. But Q1 specifically 15 no-label section refs. 
Could also use "文档的章节号引用反向图" from docs, not code. If another doc references same section with label, use that label to infer. For unlabeled code ref, if any labeled ref to same doc §N exists, its label gives expected content. This is mechanical and uses existing doc refs. Command: join unlabeled code refs with labeled refs on (doc, §N); if labels differ, conflict. This may cover some. Nice. Add as existing通路: 利用同仓其他带标签引用作为锚点。 If 3 labeled refs share doc/sec with unlabeled, can infer. But only 3 total, maybe not many. 
- Use doc's own heading title at §N and code context tokens (e.g., identifiers around comment) to check overlap. Command: extract current heading tokens and surrounding code identifiers, compute overlap. If zero overlap, flag. This is mechanical-ish, but semantic. Could cover unlabeled. 
- Use tests: if code reference is in test file, run test. If test passes, maybe section still used? Not necessarily.

Need answer Q1 conclusion: Not enough. Need at least historical heading equality for all 15. If after running historical check, all 15 current headings equal the headings at introduction commit, then you can support "this path has no detected semantic drift for the unlabeled set". But if some headings changed, you need adjudicate. Also if code ref was introduced after last doc reorganization, then no drift since intro; but if doc reorganized before code ref? Hmm.

Q2: Need maybe discuss "更正 vs 回标". The correct is (a) for live docs, (c) for immutable historical, (b) forbidden. But maybe "只记进某处清单" is insufficient because code references doc as background; a list won't help the agent reading doc. So for 09-06, must (a). General rule:
- If doc is in 15 authoritative and has code refs, edit in place at the claim: add `> 2026-... 状态更新: gap X 已由 [commit/test] 关闭；原断言保留如下。` Also update any top summary/status.
- If doc is a historical evidence/裁决/交接 snapshot, do not rewrite history; (c) add superseding note in current live doc or existing decision index. But if code references it as background, even historical needs a top-of-file warning: "本文件是历史快照；其中 gap X 已关闭，见 Y." This is still就地改文档 (top note), not falsifying history.
- If no external refs and not live, don't touch unless already auditing. Use (c) or ignore.
判据 as above.

Need maybe define "值得回标" by "truth value change after doc date and before now; doc is live; external consumers; action consequences". "不值得" if "historical snapshot; no consumer; only wording; within same PR; already superseded". Provide a decision table.

Q3: Need list. Let's structure as ranking table with columns: 面 / 一条命令得到什么数 / 预期真缺陷 / 成本 / 为什么. Need order by yield/cost. Since no actual counts, can say "按我建议的排序". Need maybe include top 12. The prompt says "请列举并补全并排序，只给能跑一条命令就得到数的那些." It might expect comprehensive. We can provide 12-15 classes. Length不限. Desired oververbosity 5, but user asks length不限. We can be thorough but concise.

Need ensure not too abstract. Provide command templates. We can use `rg` (ripgrep). Use placeholders. For "one command" maybe:
1. Doc→code path existence:
```
rg -No --no-heading '`[^`]+\.(py|ts|tsx|sql|yaml|yml|json|toml)`' docs/*.md | cut -d: -f3- | tr -d '`' | sort -u | while read p; do [ -e "$p" ] || echo "MISSING $p"; done
```
But docs may reference paths relative. Need extract. Count missing.
2. Markdown internal links/anchors:
```
python - <<'PY'
...
PY
```
One command.
3. Section numbering integrity:
```
for f in docs/*.md; do awk '/^#{1,6} /{print FILENAME, $0}' "$f"; done | ...
```
Maybe detect duplicate/skipped. 
4. Code→doc section historical drift (including unlabeled):
Already.
5. Doc→doc path/section refs.
6. Backticked code symbols existence:
```
rg -No '`[A-Za-z_][A-Za-z0-9_.]*`' docs/*.md | ... | while read s; do rg -q ... || echo; done
```
7. Parameter/default table drift:
Extract markdown tables with `| key | value |`, compare to `rg 'key.*=.*value' code`. Count mismatches.
8. Cross-doc contradictions for key-value:
Extract `key: value` / table cells; group by normalized key; count distinct values >1. 
9. Duplicate/near-duplicate docs:
Use `simhash` or `comm` on heading titles. One command with python.
10. Supersession chain/decision IDs:
Extract `ADR-`, `D-`, `决定`, `supersedes`, `裁决`; check older decision mentioned by newer? Count.
11. Stale open-status docs:
```
rg -l '未完成|待定|TODO|FIXME|缺口|必须|禁止' docs/*.md | while read f; do if rg -q 'docs/$(basename $f)' code; then ...; fi; done
```
Count docs with open markers and last code change after doc mtime. But need one command. Could use `git log -1 --format=%ct`.
12. Line-number refs out of range:
```
rg -No --no-heading '([^ :]+\.md):([0-9]+)' docs code | while IFS=: read f l; do total=$(wc -l < "$f"); [ "$l" -le "$total" ] || echo; done
```
13. Version/date mismatch:
Extract `version:`, `vX.Y.Z`, package version; compare. 
14. Orphan/unreachable docs from index:
```
rg -L 'docs/[^)]+\.md' README.md docs/index.md ... | ...
```
15. Code/doc symbol coverage for authoritative docs:
Same as 6.
16. External dependency expectation: classify missing path refs not in repo. Low.
17. Test-doc stale: tests referencing docs and skipped/xfail. 
18. Heading anchor slug collisions:
```
rg '^#{1,6} ' docs/*.md | sed slug | sort | uniq -d
```
Maybe combine with internal links.

Need sort by yield/cost. What is highest? Let's think actual repository. 187 design docs. Code references only 15 docs >=2. Docs likely have many internal doc-to-doc refs? Maybe. The most likely true defects:
- Doc-to-doc broken links/anchors: high volume, low cost. Because docs refer to each other. Could catch many.
- Section numbering integrity: high relevance to § refs, low cost.
- Doc→code path existence: docs often claim code paths; likely many stale after refactors. High yield.
- Backticked symbols/modules existence: many false positives but catches stale module names.
- Parameter/default drift: high severity but maybe fewer.
- Cross-doc contradictions: high severity but harder, fewer detected by strict patterns.
- Duplicate/near-duplicate: catches conflicting specs, medium yield.
- Supersession chain: catches unmarked changed decisions, similar Q2, high value for authoritative docs.
- Stale open-status claims: exactly 09-06 defect, likely many. Medium-high.
- Line-number refs: low semantic but easy.
- Version mismatch: low.

Maybe order:
1. 反向路径（文档→代码/脚本/配置路径）存在性 — high yield, trivial.
2. 文档内/文档间 markdown 路径 + 锚点解析 — high yield, low.
3. 章节编号完整性（重复/跳号/重排证据） — high yield for § refs, trivial.
4. 代码→文档 §N 历史漂移（含无标签15） — targeted high, low/medium.
5. 文档→文档 §N 引用核验 — likely more than code, low.
6. 可证伪状态词 + 后续代码/提交变更未回标 — high value, medium; one command can list candidates.
7. 参数/阈值/默认值表 vs 代码常量/config — high severity, medium.
8. 反引号符号/模块/类/函数存在性 — high yield, medium, false positives.
9. 跨文档同一 key 不同 value — high severity, medium/hard.
10. 重复/近重复文档（标题/headings simhash） — medium, medium.
11. 裁决/ADR supersession 链未闭合 — medium, medium.
12. 裸行号引用越界/内容漂移 — low-medium, easy.
13. 版本号/日期/状态元数据不一致 — low, easy.
14. 孤岛/索引可达性 — already partially; low, easy.
15. 外部依赖期望缺失 — low, easy.

Need maybe include "实施成本" as low/med/high. "真缺陷" estimate as count or relative. Since no actual counts, we can say "能抓到的数" is count of rows. Use "预期真缺陷/成本" qualitative.

Need maybe mention "只查两个面" missing also:
- 反向引用面 (doc -> code/config/other docs)
- 结构面 (headings, anchors, links, section numbering)
- 一致性面 (same fact multiple values)
- 存在性面 (claimed artifact exists)
- 状态面 (open/closed, superseded)
- 重复面 (duplicate docs)
- 元数据面 (version/date/owner)
- 范围面 (orphan/unreachable)

Need answer Q4. Let's design robust.

Q4: 15 authoritative docs. Need order and per-doc criterion. We can define a scoring formula:

For each doc d among 15, compute:
- `code_ref_count` (given)
- `test_ref_count`: refs from test files (grep `tests/` or `test_`)
- `normative_count`: occurrences of `必须|禁止|不得|唯一|默认|阈值|约束|不变式|schema|接口|口径`
- `unlabeled_sec_refs`: code refs to d with § and no `(label)`
- `bare_line_refs`: refs to d with `:L?\d+`
- `doc_age_after_code`: max commit date of code refs to d minus d last modified? Actually if code changed after doc and doc not updated.
- `closed_gap_candidates`: doc has `缺口|未完成|待定|计划` and corresponding code/test exists.
- `inbound_live_doc_refs`: other docs with code refs? 
- `outbound_code_paths`: doc mentions code paths.
- `cross_doc_conflict`: same key/value in other docs.

Sort descending by score:
```
score = 8*test_ref_count>0 + 6*normative_count>0 + 5*unlabeled_sec_refs + 4*closed_gap_candidates + 3*code_ref_count + 3*bare_line_refs + 2*outbound_code_paths + 2*inbound_live_doc_refs + 1*doc_age...
```
Then audit order. The known 09-06 should be first because closed_gap_candidates=1 and code refs>=2. But if there are docs referenced by tests, those first. In quant system, tests/executable constraints highest. So order:
1. 有测试/断言引用的权威文档（executable contract）
2. 含规范性关键词（必须/禁止/默认/阈值/不变式）且无标签 §/裸行号 的文档
3. 已知有“缺口关闭但无标记”候选的文档（09-06）
4. 被代码引用次数最多且最后一次代码变更晚于文档修改的文档
5. 含参数/表/接口/schema 的文档
6. 仅作为背景引用、无规范性断言的文档
Within each, by code_ref_count desc.

But Q4 asks "每份用一个什么可复跑判据审一遍". Could say for each doc in that order, run the same one command `audit_one_doc.sh <doc>` that does the "one-doc five-line output":
- `refs`: all code/test/doc refs to this doc, with current section heading vs heading at reference-introduction commit.
- `claims`: all normative/falsifiable lines extracted by regex (`必须|禁止|默认|阈值|缺口|未完成|唯一|接口|schema`).
- `artifacts`: all backticked paths/symbols/params mentioned, existence check in code.
- `change`: git log of claimed artifacts since doc last modified; list commits.
- `supersession`: later docs/commits that mention same keys/IDs.
Then output three counts: `still-true`, `falsified-unmarked`, `unverifiable`. But that's multiple checks. The question says "每份用一个什么可复跑判据审一遍" singular. Maybe define the one判据 as "对每份文档，以它的每个可证伪断言为单位，跑 `claim -> artifact -> git/rg` 三元组，输出已翻转未标记数". That's one generic criterion per claim, applied per doc. The command is same for all docs. Then the order is the ranking. That should satisfy. We can say "不是一份一个不同判据，而是一份一个统一判据；若必须区分，按文档类型选主判据: 约束型 -> 参数/符号存在; 证据型 -> 原命令复跑; 裁决型 -> supersession; 交接型 -> 路径/行号解析." Then table by archetype. But Q4 wording "每份用一个什么可复跑判据审一遍" could allow "统一判据 + 类型变体". Let's provide both: sort order + per-doc统一命令 + if doc type known, the primary check.

Need maybe include actual command for Q4:
```
python audit_doc.py "$d" << outputs:
  for each claim line L in "$d" matching '必须|禁止|缺口|未完成|默认|阈值|接口|schema|唯一':
    extract backticked tokens and paths
    if path: test -e
    if symbol: rg -q "\b$symbol\b" code
    if number: rg -n "$key.*$value" code config
    if claim is existence of gate: rg -n "gate|guard|check" code | grep ...
    if claim has commit range: git log --oneline --since=...
  report: CLOSED_UNMARKED if claim text says open but artifact exists; DRIFT if doc says X and code says Y; UNVERIFIABLE if no artifact.
```
This is a command. It doesn't read entire doc; uses regex. Good.

Need maybe mention "不改历史归档". For 09-06, run then patch.

Need also maybe answer "路径引用缺失1是第三方skill期望" — for Q3, classify external expectations separately: don't treat as repo doc; if third-party expects project provide file, that's a contract gap, but not doc defect. Need maybe mention.

Need maybe mention "裸行号引用" in Q3: check line existence and historical content. Because no label, use git blame historical line content. For code->doc line refs, compare current line content with line at reference introduction. Similar to section. This is a missing face. Add to Q3.

Need maybe mention "文档之间互相矛盾" as a class. Need command: extract normalized key-value from markdown tables and `key: value`:
```
rg -n '^\|?[^|]+ \| [^|]+ \|' docs/*.md | ...
```
Then group by key. Count keys with >1 distinct value. High severity but only works if docs have tables. 
"同一事实在两处不同值" yes.

Need maybe mention "文档声明的模块与代码实际存在的模块对不上": command extract backticked module paths/names in docs, compare to `rg '^(def|class|module|export)'` or filesystem. Count missing. 
"文档声明测试/门禁存在但代码没有" etc.

Need maybe mention "文档的路径引用 vs 代码的路径引用" both directions. They only checked code→doc path. Need check doc→code path. That's a big missing face. Add.

Need maybe mention "章节号引用 in docs themselves" — they checked code only 19. Docs likely have many. Add.

Need maybe mention "重复标题 anchors" because markdown anchors with duplicate headings ambiguous. Add.

Need maybe mention "日期/版本一致性": docs claim version, package. Add.

Need maybe mention "孤岛" already measured 44; further mechanical: which of 44 are actually authoritative by being cited in docs? They said zero code ref and zero doc被引. So done. Maybe not add.

Need maybe mention "top-level docs not reachable from README/index" — different from zero refs; could be reachable by doc被引. If zero doc被引, already. But if cited only by one doc not index, maybe reachable. Low.

Need maybe mention "交接块" not relevant? Thousands archived handoff blocks. Could check archived handoff blocks referenced by live docs/code? Path check. But too many. Maybe not.

Need answer with "排序与判据" direct. We can structure:

- 先给总原则：所有检查只能是 audit/report/就地改，不能新增守卫；输出只进入现有 audit record 或直接改文档。 
- Q1.
- Q2.
- Q3.
- Q4.

Need maybe not overdo. But user asks length不限. We can be thorough.

Let's draft Q1 in detail.

Q1：
结论：不够。只能证明 "当前所有 §N 在文档里有第 N 个标题"；不能证明 "第 N 个标题就是调用方以为的标题"。3/19 有标签只是可语义核验的子集。选择效应成立：写标签的人通常更关心引用稳定性；无标签的 15 条没有把预期内容编码进引用，因此一旦文档重排/插入/拆并，检查永远不会报。它们不是必然坏，但坏掉也不会被现有 0 断结果发现。 
在冻结下，已有通路：
A. 用 git 历史恢复“写引用当时的标题”。对每条无标签 `docs/x.md §N`，找到引入该引用代码行的 commit，从该 commit 的 `docs/x.md` 提取第 N 个标题，与当前第 N 个标题比较。相同 -> 通过；不同 -> 候选漂移。命令：
```
for hit in $(rg -n --no-heading -o 'docs/[^ )`]+\.md §[0-9]+' code tests); do
  file=${hit%%:*}; rest=${hit#*:}; line=${rest%%:*}; ref=${rest#*:};
  doc=${ref%% §*}; sec=${ref##*§};
  c=$(git blame -L "$line,$line" --porcelain "$file" | sed -n '1s/ .*//p');
  old=$(git show "$c:$doc" | awk -v n="$sec" '/^#{1,6} /{i++} i==n{print; exit}');
  now=$(awk -v n="$sec" '/^#{1,6} /{i++} i==n{print; exit}' "$doc");
  [ "$old" = "$now" ] || echo "DRIFT $file:$line $ref | old=$old | now=$now";
done
```
Actually `git blame -L` syntax needs file and line. My loop parsing may be off but okay. Use `git log -S` better:
```
commit=$(git log --format=%H -S"$ref" -- "$file" | tail -1)
```
This finds earliest commit that changed occurrences of ref in file. Then `git show $commit:$doc`. Good. Use that. 
B. 修改已有 path 引用检查：它既然已经扫 code→doc 路径，就让它对同一批文档输出 `§N` 当前标题 + 引入 commit 的标题，不失败，只出表。这不是新增守卫；是改已有检查为报告模式。
C. 利用同仓带标签引用作为锚：对同一 `(doc, §N)`，如果任何带标签引用存在，用其括号标签作为期望；若多个标签冲突，直接报冲突。
D. 若引用出现在测试文件，运行该测试：测试通过只证明当前代码路径，不证明文档语义；仅作辅助，不作为主判据。
结论：可用 A+B+C 覆盖 15 条。审完后若 old≠now 且代码上下文仍依赖旧语义，就地修文档或把标签补到引用处（如果允许改代码注释；不允许则改文档标题/加别名）。若 old=now，只能写“未发现漂移”，不能写“语义正确”。

Need maybe mention "15条无标签恰恰最可能断" — yes selection effect, but caveat: if code reference introduced after last doc reorg, no drift window; still unverified. Use git to determine.

Q2:
Correct fix: (a) for live/authoritative; (c) for immutable historical; (b) forbidden. Maybe if doc is both historical and code background, add top warning (a) + supersession pointer. 
判据:
值得回标 iff:
1. 文档仍是 live/authoritative: code refs >=2 或被其他 live doc 引用，或含约束/门禁/接口/参数/风险。
2. 断言是当前时态且可证伪：有 artifact（路径/符号/测试/阈值/commit/日期）可查。
3. 真值已变：后续 commit/测试/指标把它从成立改为不成立，或反之。
4. 不标记会误导：读者会据此采取错误动作（重复实现已关闭的闸门、放过已存在的风险、按旧接口写代码）。
5. 有替代证据：可指向 commit/test/decision id。
不值得:
- 历史快照/交接块/裁决记录已日期化且明确 immutable；只在新 live doc 加 supersession，不改旧文。
- 纯观点、计划、未来意图，无可执行判据。
- 同一 PR/同一变更内自洽，文档从未被外部引用。
- 已由新文档/顶注明确 supersede。
- 仅措辞/格式/重命名，不改变真值。
- 变化不影响决策/门禁/接口/风险，只是实现细节。
操作:
- 09-06: 就地加日期标记，修改顶部状态，保留原缺口文本作为历史，指向关闭它的 commit/test。不要建探针。
- 对不满足“值得”的：不动作；如果担心以后忘，降级记录到现有 audit/changelog，不建 TODO。

Q3:
Need present ranking. Let's formulate as table.

Maybe use columns: 排序, 面, 一条命令得到的数, 预期收益, 成本. We'll include command snippets. Need ensure not too long. But user wants only one command. We can give command templates. Maybe use code blocks.

Let's write:

排序原则：先做“面大、判定客观、命令短”的。 
1. 文档→代码/配置路径存在性（反向路径）。命令:
```
rg -No --no-heading '`[^`]+\.(py|ts|tsx|sql|yaml|yml|json|toml|sh)`' docs/*.md | sed 's/^[^:]*:[0-9]*://' | tr -d '`' | sort -u | while read -r p; do [ -e "$p" ] || echo "MISSING $p"; done
```
收益高，成本低。 
2. Markdown 内部链接/锚点。命令 python. 收益高，成本低.
3. 章节编号完整性/重复/跳号. 命令:
```
for f in docs/*.md; do awk '/^#{1,6} /{n=$2; gsub(/\./,"",n); print FILENAME,n,$0}' "$f"; done | sort | uniq -d
```
Actually headings may not have numbers. Need check duplicates. Use:
```
rg -n '^#{1,6} +[0-9]+(\.[0-9]+)*' docs/*.md | awk -F: '{print $1" "$3}' | awk '{print $1" "$3}' | sort | uniq -c | awk '$1>1'
```
But if headings use numbers. If not, section refs by ordinal. Need both:
- 重复标题文本 -> anchor collision.
- 缺失/跳号 if numeric headings. 
Command can output duplicates and skipped. 
4. 代码→文档 §N 历史漂移（无标签 15）。已给.
5. 文档→文档路径/§ 引用。Command similar to code.
```
rg -No --no-heading 'docs/[^ )`]+\.md( §[0-9]+)?' docs/*.md | ...
```
6. 可证伪状态词 + 后续变更未回标. Command:
```
rg -n -e '未完成|待定|缺口|必须|禁止|默认|阈值|唯一' docs/*.md | ...
```
Then for each doc, `git log --since=doc_mtime --oneline -- code tests config | head` to see changes. One command can list docs with open markers and later commits touching tokens? Hard. But can do `rg -l '未完成|待定|缺口' docs/*.md | while read f; do if [ $(git log -1 --format=%ct -- "$f") -lt $(git log -1 --format=%ct -- code tests config) ]; then ...; fi; done`. But tokens. 
7. 参数/阈值/默认值 vs 代码. Command parse markdown tables with key/value and compare. 
8. 反引号符号/模块/类/函数存在性. Command.
9. 跨文档同一 key 不同 value. Command.
10. 重复/近重复文档. Command python simhash on headings.
11. 裁决/ADR supersession 链. Command extract IDs and dates.
12. 裸行号引用越界/内容漂移. Command.
13. 版本/日期/状态元数据不一致. Command.
14. 索引可达性/孤岛. Command.
15. 外部依赖期望缺失. Command.

Need sort. Let's rank by expected true defects / cost. I think:
1 doc→code path (very high, low)
2 markdown links/anchors (high, low)
3 section numbering integrity (high, low)
4 code→doc §N historical drift (targeted high, low-med)
5 doc→doc §/path refs (high, low)
6 parameter/default drift (high severity, med)
7 backticked symbol existence (high volume, med)
8 stale open-status claims (high value, med)
9 cross-doc contradictions (high severity, med)
10 duplicate/near-duplicate (med, med)
11 supersession chain (med, med)
12 bare line refs (med-low, low)
13 version/date mismatch (low, low)
14 index reachability (low, low)
15 external expectations (low, low)

Need maybe mention "跨文档互相矛盾" and "同一事实两处不同值" are same class? We can list separate: same key different value; cross-doc normative contradictions. The latter harder. But command for same key different value. 
"文档声明的模块与代码实际存在的模块对不上" included in backticked symbol/path.
"文档声明的测试/门禁存在但代码没有" included in symbol existence.
"同一事实在两处不同值" included.

Need maybe include "章节号引用 in docs themselves" as separate from code. They only checked code. It's a whole class. High.

Need maybe include "路径引用 missing 1 third-party" as external expectation, low.

Q4:
Need provide sort key and per-doc command. Let's write:

审序不是按文件名，按风险分：
- 第一层：被测试/断言引用的权威文档。判据：`rg -l 'docs/...' tests` + `pytest -k`? Actually one command: `rg -n 'docs/<doc>' tests` then run those tests. If test fails or test is skipped/xfail, doc contract in question. 
- 第二层：有未标签 §/裸行号引用的权威文档。判据：历史标题/行内容漂移。 
- 第三层：含规范性关键词（必须/禁止/默认/阈值/不变式/接口/schema）的。判据：提取每个 artifact，检查存在性和值。 
- 第四层：含“缺口/未完成/待定”的。判据：对每个缺口跑 `git log --since=doc_date -- <claimed area>` + `rg`，分类 still-open/closed-unmarked。09-06 在此层第一位。
- 第五层：仅背景引用、无规范性断言的。判据：只查路径/链接/符号存在性；无则降级为历史。
Within each, sort by code_ref_count, then by last code change after doc mtime.

But Q4 asks "那15份权威文档该按什么顺序审、每份用一个什么可复跑判据审一遍". We can give a single command that computes order:
```
for d in $(...15 docs...); do
  score=$(echo ...)
  echo "$score $d"
done | sort -nr
```
Then for each, run `python audit_doc.py "$d"` which outputs `closed_unmarked`, `drifted_refs`, `missing_artifacts`, `param_mismatch`, `superseded_unmarked`. The one判据: "文档声明 X -> 在后续代码/测试/配置/裁决中找 X 的当前真值；若真值不同且文档仍以当前态引用，则计 1 个未回标缺陷。" That's one. 
Maybe provide an example command:
```
python - <<'PY' "$d"
import re,sys,subprocess,pathlib
d=sys.argv[1]
for i,line in enumerate(open(d),1):
    if re.search(r'必须|禁止|缺口|未完成|默认|阈值|接口|schema|唯一', line):
        tokens=re.findall(r'`([^`]+)`', line)
        nums=re.findall(r'\b\d+(?:\.\d+)?\b', line)
        for t in tokens:
            # path/symbol/param check
            ...
        print(d,i,'candidate',line.strip(), 'artifacts', tokens)
PY
```
But that's extraction, not真值. Need maybe say the command outputs candidates; then run the per-claim check. The question asks "用可复跑判据审一遍" not necessarily fully automated. We can define the判据 as "对每个候选断言，在指定 artifact 上跑存在性/相等性；输出三分类". The command can do basic.

Maybe better: For each of 15, use the "same one command" but parameterized by doc. It extracts all lines with falsifiable markers and backticked artifacts, then for each artifact:
- if path: `test -e`
- if symbol: `rg -q`
- if `key=value` or `key: value`: `rg -n "$key" code config | grep "$value"`
- if "缺口/未完成": `git log --oneline --since=$(doc mtime) -- code tests config | wc -l`
Output counts. This is one command (a small script). That's acceptable. Then order by score.

Need maybe mention "每份不靠通读；靠提取器 + git/rg 验证". Good.

Let's maybe include a concrete scoring formula for Q4:
```
score(d)=
  10*has_test_ref(d)
 + 7*has_normative(d)
 + 5*unlabeled_sec_refs(d)
 + 5*closed_gap_candidates(d)
 + 3*code_ref_count(d)
 + 3*bare_line_refs(d)
 + 2*outbound_code_paths(d)
 + 2*inbound_live_doc_refs(d)
 + 2*code_commit_after_doc(d)
 - 1*is_archived_or_immutable(d)
```
Sort desc. 09-06 gets high due closed_gap_candidates. 
Then audit each with:
```
python audit_doc.py "$d" --mode=claims --since=doc_mtime
```
Outputs `UNMARKED_FALSIFIED` etc. That's the one判据.

Need maybe mention if 15 docs are not identified, the score command can select them:
```
for d in $(rg -l -o 'docs/[^ )`]+\.md' code tests | sort | uniq -c | awk '$1>=2{print $2}'); do ...
```
Actually code refs >=2. Then compute score. Good.

Need maybe address "裸行号引用" in Q1/Q3. In Q1, section refs only. But Q3 include line refs.

Need maybe mention "章节缺失=0 标签不符=0 标签相符=3 无标签=15" — For Q1, "0条断" maybe if they mean "断" as section missing or label mismatch. But semantic silent drift not counted. Need say the correct metric is not "断/不断" but "可证伪的引用中，意图锚点与当前锚点一致". For unlabeled, no intent anchor. So 0断 only covers 3. 
Maybe propose new metric: `semantic_section_drift = (labeled_mismatch + unlabeled historical_heading_changed) / all_section_refs`. After running historical, you can compute. This is not new guard, just audit metric.

Need maybe mention "选择效应" if labels are only in 3, those 3 have labels because writer was careful or because section title already obvious. The 15 unlabeled are not necessarily "最可能断", but they are "最可能无法自证". The prior of drift is higher because no check ever caught them. So yes.

Need maybe mention "已有的通路" for Q1: 
- Git history (blame/log) — existing.
- Existing path reference check — modify to report.
- Existing test suite — for refs in tests.
- Existing cross-doc labeled refs — use as anchors.
- Existing docs' table of contents? Hmm.
Let's include.

Need maybe mention "如果 old heading != now heading, then code ref may still be correct if content moved but semantic same; need inspect only those rows. If old=now, you can close those 15 for now." Good.

Q2 more nuanced: "什么样的被改变值得回标，什么不值得" We can define "被改变" vs "断言真值翻转". Need not backfill every historical doc. 
Maybe provide a 2x2 matrix:
- 可证伪 & live & referenced -> 回标 (a).
- 可证伪 & historical & referenced -> top warning (a) + supersession (c).
- 可证伪 & historical & unreferenced -> 不回标; 若审计到，记 existing archive index.
- 不可证伪 -> 不回标.
- 已 superseded -> 不回标.
This is good.

Q3: Need maybe include "排序" not just list. We'll present table with rank. Need maybe avoid too many commands. We can write "命令骨架" in code. The final answer can be long. Desired oververbosity 5, but user asks length不限. We'll be detailed but not insane.

Let's think if any missing whole classes:
- "文档声明的模块与代码实际存在的模块对不上" — covered by backticked symbols/paths.
- "文档之间互相矛盾" — covered by cross-doc same key different value and duplicate/near-duplicate.
- "同一事实在两处不同值" — covered.
- "文档中的代码示例不能运行/语法错误" — mechanical: extract fenced code blocks and run `python -m py_compile`? That's a class. Could catch broken examples. In quant repo, docs may have code snippets. One command: extract ```python blocks and compile. High yield? Maybe. Add to Q3 maybe around 9. 
- "文档中的 SQL/schema 与实际 schema 不一致" — similar to parameter/schema drift. Add as subtype.
- "术语定义漂移" — extract glossary definitions and compare. Medium.
- "Mermaid/diagram references" — not important.
- "文档中的命令行示例引用了不存在的脚本/target" — covered by doc→code path existence.
- "文档中的日期/版本/优先级重复" — covered.
- "文档中的相对路径以不同基准解析" — path check.
- "文档中的表格列数/格式损坏" — low.
- "文档中的 TODO 没有 owner/date" — freeze no new TODO; maybe not.
- "文档 ID 重复/引用不存在" — if docs have IDs like REQ-001/ADR-001. Add to supersession/decision IDs. 
- "代码/测试引用了归档交接块中的路径" — path check.
- "文档的 frontmatter schema invalid" — if frontmatter exists. Low.
- "文档字数/标题重复" — no.

Need maybe include "代码示例可编译/可执行" in Q3 ranking. Let's add:
- Fenced code blocks compile/lint. Command extract ```python and `python -m py_compile`. True defects: broken examples. Cost low. Yield medium. Rank maybe 8. 
- Markdown table parse consistency. Low.

Need maybe mention "只给能跑一条命令就得到数的那些" — For code block compile, one command can extract and compile. Good.

Let's refine Q3 table with maybe 15 rows. Include command skeletons but not full for all? The user asks "只给能跑一条命令就得到数的那些." We can provide command templates. Need maybe not write full Python for all. We can define `python - <<'PY'` for parsing. That is one command. Good.

Let's produce final answer.

Need ensure final answer not too generic. Use concrete "one command" patterns.

Let's draft final:

```
总原则：冻结下，所有新增只能是 audit/report，不落成 hook/guard/alert/TODO。输出四个数：total, missing, mismatch, unverifiable。
```

Q1:
- 结论...
- 命令...
- 覆盖 15 的通路...
- 判定...
Maybe mention "如果 historical heading 变了但代码上下文仍然匹配新标题，就补标签；如果变了且不匹配，修文档/引用。"

Q2:
- 正确修法...
- 回标判据 table.
- 09-06 具体.

Q3:
Table:
1. 反向路径 (doc→code/config) — command.
2. Markdown link/anchor — command.
3. Section numbering integrity — command.
4. Code→doc §N historical drift — command.
5. Doc→doc path/§ refs — command.
6. Parameter/default/schema drift — command.
7. Backticked symbol/module existence — command.
8. Stale falsifiable status — command.
9. Cross-doc same key different value — command.
10. Duplicate/near-duplicate docs — command.
11. Decision/ADR supersession chain — command.
12. Bare line refs — command.
13. Fenced code blocks compile — command.
14. Version/date metadata mismatch — command.
15. Index reachability/orphan — command.
16. External expectation missing — command.
Maybe 16 rows. Sort by expected yield/cost. Need maybe state "前5先跑，通常能拿到最多数".

Commands:
1:
```
rg -No --no-heading '`[^`]+\.(py|ts|tsx|sql|yaml|yml|json|toml|sh)`' docs/*.md | ... 
```
2:
```
python - <<'PY'
import re,pathlib
for f in pathlib.Path('docs').rglob('*.md'):
    for m in re.finditer(r'\[[^\]]+\]\(([^)#]+)(#[^)]+)?\)', f.read_text()):
        t=f.parent/m.group(1)
        if not t.exists(): print('MISSING', f, m.group(0))
        elif m.group(2):
            # slug headings and check
PY
```
3:
```
for f in docs/*.md; do awk '/^#{1,6} /{gsub(/^#+ +/,""); print FILENAME"|"$0}' "$f"; done | sort | uniq -d
```
Also numeric skip:
```
rg -n '^#{1,6} +[0-9]+(\.[0-9]+)*' docs/*.md | awk ...
```
4:
```
for hit in $(rg -n --no-heading -o 'docs/[^ )`]+\.md §[0-9]+' code tests); do ...
```
5:
```
rg -n --no-heading -o 'docs/[^ )`]+\.md( §[0-9]+)?' docs/*.md | ...
```
6:
```
python - <<'PY'
# parse markdown tables in docs, extract key/value, then rg code/config
PY
```
7:
```
rg -No --no-heading '`[A-Za-z_][A-Za-z0-9_.]{3,}`' docs/*.md | ... | while read s; do rg -q "\b$s\b" code || echo "MISSING $s"; done
```
8:
```
for f in docs/*.md; do
  if rg -q '未完成|缺口|待定|必须|禁止|默认|阈值' "$f"; then
    t=$(git log -1 --format=%ct -- "$f")
    c=$(git log --since=@$t --format=%H -- code tests config | head -1)
    [ -n "$c" ] && echo "OPEN_AFTER_CHANGE $f $c"
  fi
done
```
9:
```
python - <<'PY'
# normalize lines from tables and key:value, group by key, print keys with >1 distinct value
PY
```
10:
```
python - <<'PY'
# heading simhash of docs/*.md, print pairs >0.8
PY
```
11:
```
rg -n -e 'ADR-[0-9]+|裁决-[0-9]+|supersed|取代|推翻' docs/*.md | ...
```
12:
```
rg -No --no-heading '([^ :]+\.md):([0-9]+)' docs code tests | while IFS=: read f l; do [ "$l" -le "$(wc -l < "$f")" ] || echo "OOR $f:$l"; done
```
13:
```
python - <<'PY'
# extract ```python fences, py_compile them
PY
```
14:
```
rg -n 'version|版本|v[0-9]+\.[0-9]+\.[0-9]+' docs pyproject.toml package.json | ...
```
15:
```
comm -23 <(find docs -maxdepth 1 -name '*.md' | sort) <(rg -o 'docs/[^ )`]+\.md' README.md docs/index.md | sort -u)
```
16:
```
# from path missing list, exclude third-party skill expected; classify
```

Need maybe not include all full commands to save space. But user asked direct. We'll include key snippets and say "骨架".

Q4:
- 排序公式 and command to rank 15.
- Per-doc audit command:
```
python audit_one_doc.py "$d" --since=$(git log -1 --format=%ct -- "$d")
```
Outputs:
```
UNMARKED_FALSIFIED n
DRIFTED_SECTION n
MISSING_ARTIFACT n
PARAM_MISMATCH n
SUPERSEDED_UNMARKED n
```
- Order:
1. `has_test_ref` / executable contract.
2. `closed_gap_candidates` (09-06).
3. `unlabeled_sec_refs + bare_line_refs`.
4. `normative_count`.
5. `code_ref_count`.
6. `code_commit_after_doc`.
7. rest.
- For each type, primary判据:
  - 约束/规格: `claim -> code symbol/path/param existence`.
  - 证据: rerun original command, compare date.
  - 裁决: later decision/commit supersedes without marker.
  - 交接: path/line/section resolution.
But maybe "每份用一个什么可复跑判据" — we can say "统一用 audit_one_doc; 类型变体如下". Good.

Need maybe mention "不要通读；只审提取出的候选行". Good.

Let's consider if final should include "可执行排序" for all questions. Yes.

Potential issue: The user says "⛔ 不要新增守卫 / 钩子 / 告警 / 待办条目". Our Q3 commands might be considered new checks. But they asked "还有没有漏掉的整类可机械执行的缺陷面？请列举并排序，只给能跑一条命令就得到数的那些." That implies they want audit commands, not committed guards. We can explicitly say: 这些是 one-off/report 命令，输出到现有 audit record；不接入 CI，不产生 TODO，不算新增守卫。 If modifying existing check, do report-only. This respects freeze. 
Need maybe mention "可用的是：就地改文档、改已有的那个检查、把它降级成记录" in final. Yes.

Need maybe address "路径引用缺失1是第三方skill期望" in Q3: external expectation check should classify, not treat as repo doc. The missing 1 is not a doc defect; it's a contract with third-party. Could be fixed by providing file or documenting exception. But freeze? Not new guard. Low priority.

Need maybe mention "章节缺失=0 标签不符=0 标签相符=3 无标签=15" — For Q1, if no label, "章节缺失=0" still checks §N exists. But if doc reorders sections, §N still exists. So 0断 is not enough. Good.

Let's maybe include a "重跑指标" for Q1:
```
semantic_drift = labeled_mismatch + unlabeled_historical_heading_changed
coverage = (labeled + historical_recovered) / 19
```
If after running, coverage=19/19, then you can say path clean. Before, coverage=3/19 semantic, 19/19 syntactic. This is precise.

Need maybe mention "选择效应成立" but not overstate: "成立为可验证性偏差；不直接等于坏引用更多，但坏引用若存在会更难被发现." Good.

Q2: Maybe "正确修法" could be (a) + (c) hybrid. The question asks "正确修法是哪个 —— (a) 就地加带日期的标记、(b) 建自动探针（⚠ 冻结禁用）、(c) 只记进某处清单？" We can say "主修法是 (a)；只有对明确历史归档才降级为 (c)；(b) 禁用。不能只 (c)，因为 09-06 是被代码当背景引用的 live 文档，清单不会出现在读者路径上。" Good.

Need maybe define "值得回标" as not every historical doc. Use "live/authoritative" threshold. 
"值得回标" criteria:
- `is_live = code_refs>=2 or inbound_live_refs>0 or has_normative`
- `is_falsifiable = artifact`
- `truth_changed = git/test/probe`
- `misleading = current tense + no update marker`
- `actionable = affects gate/interface/risk/param`
All true -> (a).
If `is_historical` -> (c) top warning? Actually top warning is (a) editing historical doc. But if truly immutable, don't edit; (c) in current live doc. 
"不值得" if `is_historical and unreferenced`, `not falsifiable`, `already superseded`, `same change window`, `cosmetic`. Good.

Q3: Let's ensure order is defensible. Maybe "doc→code path existence" might have many false positives if docs mention paths relative to project root vs docs. But still high. "Markdown internal links" high. "Section numbering" high. "Code→doc §N historical" targeted but already partially done. "Doc→doc §" high. "Parameter drift" high severity but lower volume. "Symbol existence" high volume but false positives. "Stale open-status" high value. "Cross-doc contradictions" high severity but lower volume. "Duplicate docs" medium. "Supersession" medium. "Bare line refs" low-medium. "Code blocks compile" medium. "Version/date" low. "Index reachability" low. "External" low. Good.

Need maybe mention "每条能抓到多少真缺陷" — We can annotate relative: `高/中/低` and "为什么". Since no actual counts, maybe "预期真缺陷量" qualitative. That's okay.

Need maybe include "一条命令得到数" not "得到列表". The commands output counts. We can say wrap with `wc -l` to get数. E.g., `... | wc -l`. Good.

Let's write final in Chinese. Use headings. Keep direct.

Potential final structure:

```
总原则...
1. Q1...
2. Q2...
3. Q3...
4. Q4...
```

Let's compose carefully.

Need ensure no mention of internal paths/ids? They said abstracted no internal. We can use docs/xxx.md placeholders. That's fine.

Let's write.

Detailed Q1 command:
```
for hit in $(rg -n --no-heading -o 'docs/[^ )`]+\.md §[0-9]+' code tests); do
  file=${hit%%:*}; rest=${hit#*:}; line=${rest%%:*}; ref=${rest#*:};
  doc=${ref%% §*}; sec=${ref##*§};
  c=$(git log --format=%H -S"$ref" -- "$file" | tail -1);
  old=$(git show "$c:$doc" 2>/dev/null | awk -v n="$sec" '/^#{1,6} /{i++} i==n{print; exit}');
  now=$(awk -v n="$sec" '/^#{1,6} /{i++} i==n{print; exit}' "$doc");
  [ "$old" = "$now" ] || echo "DRIFT $ref old=$old now=$now";
done | tee section_drift.txt | wc -l
```
Need note if `git log -S` with ref includes spaces maybe okay. The `ref` includes `docs/x.md §7`; `git log -S"$ref"` searches that exact string. If code line has extra label `(L2...)`, ref extraction only captures `docs/x.md §7`; `git log -S` finds commits where count of that substring changed, may not find if label after. It should find because substring present. Good.
If no commit found, `old` empty. Need handle. Mention.

Q1 conclusion: After running, if drift count 0, then support "no historical semantic drift detected" for 15. If >0, inspect only those. Coverage becomes 19/19.

Q2: Include decision table maybe.

Q3 table: Let's format as markdown table. Commands in table may be long. Maybe use list with rank.

We can write:

```
排序（先跑前 5）：
1. 反向路径...
   命令: ...
   得到数: MISSING 行数。
...
```

This is longer but readable.

Need maybe not include full commands for all 16. But user asked "只给能跑一条命令就得到数的那些". We can give command skeleton. Good.

Let's draft Q3 list:

1. 反向路径（文档→代码/配置/脚本路径）
```
rg -No --no-heading '`[^`]+\.(py|ts|tsx|sql|yaml|yml|json|toml|sh)`' docs/*.md | sed 's/^[^:]*:[0-9]*://' | tr -d '`' | sort -u | while read -r p; do [ -e "$p" ] || echo "$p"; done | wc -l
```
2. Markdown 内部链接/锚点
```
python - <<'PY' | wc -l
...
PY
```
3. 章节编号完整性
```
for f in docs/*.md; do awk '/^#{1,6} /{print FILENAME"|"$0}' "$f"; done | sort | uniq -d | wc -l
```
This only duplicate exact headings, not numbering. Add numeric:
```
rg -n '^#{1,6} +[0-9]+(\.[0-9]+)*' docs/*.md | awk -F: '{print $1" "$3}' | ...
```
Maybe combine. 
4. 代码→文档 §N 历史漂移
Use Q1 command.
5. 文档→文档 §/路径引用
```
rg -No --no-heading 'docs/[^ )`]+\.md( §[0-9]+)?' docs/*.md | ... | wc -l
```
6. 参数/默认值/schema 漂移
```
python - <<'PY'
# 从 docs/*.md 表格提取 key,value；对每个 key 在 code/config 找 `key.*value`，不一致就打印
PY
```
7. 反引号符号/模块存在性
```
rg -No --no-heading '`[A-Za-z_][A-Za-z0-9_.]{3,}`' docs/*.md | sed 's/.*`\([^`]*\)`.*/\1/' | sort -u | while read s; do rg -q "\b$s\b" code || echo "$s"; done | wc -l
```
8. 可证伪状态词 + 后续变更未回标
```
for f in docs/*.md; do rg -q '未完成|缺口|待定|必须|禁止|默认|阈值' "$f" || continue; t=$(git log -1 --format=%ct -- "$f"); c=$(git log --since=@$t --format=%h -- code tests config | head -1); [ -n "$c" ] && echo "$f $c"; done | wc -l
```
9. 跨文档同一 key 不同 value
```
python - <<'PY'
# 提取 `key: value` 和表格；group by normalized key；输出 distinct>1
PY
```
10. 重复/近重复文档
```
python - <<'PY'
# 标题/小标题 shingle simhash；输出相似对
PY
```
11. 裁决/ADR supersession 链
```
rg -n -e 'ADR-[0-9]+|裁决-[0-9]+|supersed|取代|推翻' docs/*.md | ...
```
12. 裸行号引用越界
```
rg -No --no-heading '([^ :]+\.md):([0-9]+)' docs code tests | while IFS=: read f l; do [ "$l" -le "$(wc -l < "$f")" ] || echo "$f:$l"; done | wc -l
```
13. Fenced code blocks 可编译
```
python - <<'PY'
# extract ```python fences, py_compile
PY
```
14. 版本/日期元数据不一致
```
rg -n 'version|版本|v[0-9]+\.[0-9]+\.[0-9]+' docs pyproject.toml package.json | ...
```
15. 索引可达性/孤岛
```
comm -23 <(find docs -maxdepth 1 -name '*.md' -printf '%p\n' | sort) <(rg -o 'docs/[^ )`]+\.md' README.md docs/index.md | sort -u) | wc -l
```
16. 外部依赖期望缺失
```
# 对 path missing 分类：若路径属于第三方 skill 期望，不计 repo 文档缺陷；单独记录契约缺口
```
Need maybe not too many.

Q4:
```
审序公式...
```
Let's write:
```
for d in $(...15 docs...); do
  test_refs=$(rg -c "docs/$(basename $d)" tests | ...)
  ...
  echo "$score $d"
done | sort -nr
```
Then per doc:
```
python audit_one_doc.py "$d" --since=$(git log -1 --format=%ct -- "$d")
```
Outputs counts. 
Maybe describe `audit_one_doc` logic:
- For every line matching `必须|禁止|缺口|未完成|默认|阈值|接口|schema|唯一|不得|已关闭|待定`:
  - extract backticked paths/symbols/params/numbers
  - path existence; symbol rg; param compare; git log since doc mtime
  - classify `still-true`, `falsified-unmarked`, `unverifiable`
- For every ref to doc: section historical drift and bare line drift.
- For every decision id: later decision/commit supersedes.
This is one command/script.

Order:
1. test-ref docs.
2. closed-gap candidates (09-06 first).
3. unlabeled §/bare line refs.
4. normative/param/schema.
5. high code_ref count and code changed after doc.
6. background only.

Need maybe mention "每份的判据不是通读，而是 `claim -> artifact -> current truth` 三分类". Good.

Let's now think if there is any nuance about "机制冻结" and "可用的是：就地改文档、改已有的那个检查、把它降级成记录." Our Q3 proposes running new one-off commands. Are those "新增检查"? We can say "这些命令不落库、不挂 CI、不生成 TODO；若必须复用，就作为已有 path/section 检查的 `--report` 模式，不 fail。冻结禁的是机制，不是一次性审计。" Good. Need mention.

Potential issue: Q1 asks "在'不许新增检查'约束下，有没有已有的通路能覆盖这15条？" We answer git history and existing path check. Is git history an "已有通路"? It's existing VCS. Good. If they require "已有的那个检查" maybe path check. We'll emphasize "改已有 path 引用检查为报告模式". 
Could there be no existing path check? They measured path refs 54, likely yes. If not, use git one-off. Good.

Let's maybe include "不要新增检查" in Q3: "以下命令只作为一次性审计或已有检查的 report 模式；不新增 CI/hook/alert/TODO." Good.

Need maybe mention "裸行号引用" in Q1? No.

Let's now prepare final answer in Chinese. Ensure no "应该加强文档管理" vague. Use direct.

Let's write final with headings. Oververbosity 5. We can be detailed.

Need maybe check if final answer should include "排序" for Q3 and Q4. Yes.

Let's compose.

Potential final text:

```
总原则：冻结下，所有可执行动作只有三类：1) 改文档；2) 改已有检查为 report-only；3) 写入现有 audit/changelog。下面命令若说“检查”，都是 one-off/report，不新增 guard/hook/alert/TODO。
```

Then Q1.

Let's write final now.
