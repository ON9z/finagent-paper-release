# 机制审计 + 开源准备 —— 证据文件（2026-09-19）

**审计员**：任务 2（机制审计员 + 开源准备员）
**只读时段**：2026-09-19 01:16:13 → 01:33:59（本文件写入时刻 **01:34**）
**约束遵守**：未写库 · 未改生产代码 · 未做任何 git 写操作（无 add/commit/push/remote/worktree/stash）· 未杀进程。
除本文件外未在仓库内创建/修改/删除任何文件。测试用临时文件写在 **`%TEMP%`**（仓库外）。

## 0. 并发编辑声明（必读）

另一会话在本审计进行中修改本仓库。审计对象 mtime 快照（**读时** = 2026-09-19 01:32:37）：

| 文件 | mtime | 字节 |
|---|---|---|
| `scripts/checklist_hook.py` | 2026-09-18 22:47:09 | 4517 |
| `scripts/check_pending.py` | 2026-09-17 15:32:46 | 6158 |
| `scripts/backlog_status.py` | 2026-09-17 23:48:18 | 6426 |
| `scripts/lessons_gate.py` | 2026-09-18 23:28:56 | 10727 |
| `scripts/checklist_gate.py` | 2026-09-18 22:46:38 | 8620 |
| `scripts/fence_check.py` | 2026-09-18 23:05:45 | 2272 |
| `scripts/defect_claim_gate.py` | 2026-09-18 14:03:11 | 10463 |
| `scripts/doc_consistency_check.py` | 2026-09-18 17:56:27 | 6735 |
| `scripts/collect_evidence.py` | 2026-09-18 23:58:03 | 18990 |
| `.githooks/pre-commit` | 2026-09-19 00:21:47 | 7811 |
| `docs/task-board.md` | 2026-09-19 00:44:07 | 91229 |
| `docs/lessons-taxonomy.md` | 2026-09-19 00:50:49 | 39448 |
| `docs/backlog-master-20260917.md` | 2026-09-19 **01:27:47** | 108702 |
| `src/agent/factor_backtester.py` | 2026-09-19 01:07:35 | 90856 |

⚠ **`docs/backlog-master-20260917.md` 在我审计期间（01:27:47）被改过** —— §1.3/§3 里所有涉及该文件的数字，均为 01:27 之后的读值。`HEAD` 读时为 `c5b2918`。

---

# 第一部分 · 机制逐个体检

## 1.1 拓扑与结论总表

「有调用者」= 在**已跟踪文件**里能查到引用（命令见 §1.2）。「对账」= 输出 vs 权威事实源。

| 机制 | 挂载点 | 有调用者 | 可达 | 对账过 | 结论 |
|---|---|---|---|---|---|
| `checklist_hook.py` | `~/.claude/settings.json` UserPromptSubmit | ✅ 是 | ✅ 实测有输出 | ❌ 与 `checklist_gate` **不一致** | **缺陷** §2.1 |
| `checklist_gate.py` | 无自动调用者；由 hook 文案引导手跑 | ✅ 是（被 hook 指向） | ✅ | ❌ 同上 | **缺陷**（同源）§2.1 |
| `check_pending.py` | SessionStart #1 | ✅ | ✅ 实测全 13 项可见 | ✅ 与总账一致 | **通过** |
| `backlog_status.py` | SessionStart #2（`--open`） | ✅ 是（10 文件引用） | ✅ | ❌ **漏 7 个未收口挂起项** | **缺陷（最严重）** §2.2 |
| `lessons_gate.py` | SessionStart #3 | ✅ 是（6 文件引用） | ✅ | ❌ **注入 4 条非规则**；计数 19 vs 26 过期 | **缺陷** §2.3 §2.4 |
| `defect_claim_gate.py` | Stop 钩子 | ✅ | ✅ **四场景实测**（见 §1.3） | ✅ | **通过** |
| `fence_check.py` | **无任何钩子挂载** | ⚠️ 仅文档 + `collect_evidence` 引用 | ✅ | ✅ **喂已知坏文件 → 正确 FAIL** | **通过**（附注：纯手动） |
| `doc_consistency_check.py` | `pre-commit:71-89` | ✅ 是（真接线，非零调用者） | ✅ `--strict` rc=1 | ⚠️ 1/6 模式**永不命中** | **缺陷（当前态）** §2.5 |
| pre-commit「删除 >200 文件」 | `git commit`（`core.hooksPath=.githooks`） | ✅ `100755` 已跟踪 | ✅ | ✅ 算术自洽 | **通过** |
| `collect_evidence.py` | 手动 | ✅ 可编译 | ✅ | ✅ 12 个 evidence 文件在盘 | **通过** |

**计数声明**：被审计机制 **10 个**（口径：本节表格行数）。其中 **缺陷 4 个**（`checklist_hook`↔`checklist_gate` 同源合算 1 个）+ **1 个当前态阻塞**（`doc_consistency_check`）= **5 个坏/空转项**。**通过 5 个**。

## 1.2 「有调用者」的判据（原始输出）

命令：`git grep -l "<name>" -- . ':(exclude)scripts/<name>.py' | grep -v docs/evidence-`

```
fence_check           -> 2  file(s): docs/task-board.md, scripts/collect_evidence.py
checklist_gate        -> 5  file(s): docs/lessons-taxonomy.md, scripts/checklist_hook.py,
                                      scripts/collect_evidence.py, scripts/lessons_gate.py,
                                      tests/test_checklist_extractors.py
checklist_hook        -> 5  file(s): docs/lessons-taxonomy.md, docs/task-board.md,
                                      scripts/checklist_gate.py, scripts/collect_evidence.py,
                                      tests/test_checklist_extractors.py
collect_evidence      -> 0  file(s)
doc_consistency_check -> 2  file(s): .githooks/pre-commit, docs/task-board.md
defect_claim_gate     -> 2  file(s): docs/lessons-taxonomy.md, docs/task-board.md
lessons_gate          -> 6  file(s): ... scripts/doc_consistency_check.py ...
backlog_status        -> 10 file(s): ...
check_pending         -> 4  file(s): ...
```

**`collect_evidence` 0 引用** —— 但这不是缺陷：它的设计就是**人手动跑**（docstring:「用法: python scripts/collect_evidence.py」），且 `docs/evidence-2026091*.md` **12 个文件在盘**证明它真被跑过。**设计文档已查**：`scripts/collect_evidence.py:1-14`（「由脚本生成而不是我粘贴」）。

**`fence_check.py` 无钩子挂载** —— 设计如此还是漏接？查三处：
- 注释：`scripts/fence_check.py:8-11`「用法：`python scripts/fence_check.py` / `--strict`（**可挂钩子**）」⇒ **「可挂」= 至今未挂**，措辞是可能性不是现状。
- 配置：`~/.claude/settings.json` 三个 SessionStart + UserPromptSubmit + Stop **均无 fence_check**；`.githooks/pre-commit` 只调 `doc_consistency_check` 与 `audit_write_paths`。
- 设计文档：`docs/task-board.md` 有引用（作为待办/教训记述）。
⇒ **定性：设计如此（手动工具），不是缺陷**。但「追加文档后必须跑」是**靠自觉**，而这正是 `checklist_hook` 存在理由里被判定为「靠自觉 = 不跑」的同一模式。属**可改进项**，不报缺陷。

**但这个「手动」现已产生一个可观测的后果（审计当时实测）**：
```
$ python scripts/fence_check.py        # 我为了 dogfood 我的新文件跑了一次
  evidence-20260919-mechanism-audit.md   42 fences  OK        <- 本文件：配对
  evidence-20260919-p01.md               37 fences  ODD (unclosed open at L472)
$ python scripts/fence_check.py --strict ; echo rc=$?
rc=1
```
⇒ **`docs/evidence-20260919-p01.md` 现在处于坏状态：L472 起整段会被渲染成代码块**（该文件 31,390 字节，写于 00:55）。**`fence_check.py` 正是为治这个而建的（其 docstring 说「09-18 修了 3 次仍未根治」），它能在 0.1 秒内抓到，而它没有任何钩子 ⇒ 没人跑 ⇒ 没人知道。** 这条把「无调用者」从「理论上的改进点」变成「**已有损失**」。
**注意**：该文件不是我的交付物，我未修改它（红线），此处仅报告。
**本文件自身已过校验**：42 个围栏，`fence_check` 判 **OK**（偶数）。

## 1.3 自证：拿已知坏输入喂给守卫（「新写的守卫必须自证」）

**A. `fence_check.py`** —— 在 `%TEMP%\fencetest\docs\bad.md` 造 3 个围栏（奇数）的坏文件：

```
--- bad.md fence lines: ---
3:```python
8:```
10:```
check() -> fences=3 last_unclosed_open_line=10
VERDICT: WOULD FLAG (odd)
```
⇒ **它真会 FAIL，不是空转**。行号 10 也正确。

**B. `defect_claim_gate.py`** —— 四场景（构造 `%TEMP%` 下的 transcript，独立 session_id）：

```
--- D_noquit            : rc=0 verdict=BLOCK  （有「缺陷/停摆/生产问题」断言、无「设计文档已查」）
--- E_quit_noref        : rc=0 verdict=MSG    （有标记但无 `路径:行号` 引用）
--- F_quit_ref_notshown : rc=0 verdict=MSG    （半验证层：引用了 fence_check.py:40 但该行内容未展示）
--- G_clean             : rc=0 verdict=SILENT （无断言 ⇒ 静默）
```
⇒ **两层都真触发**。**小瑕疵**：F 场景命中的是 `?该行无可用片段`（`fence_check.py:40` 是空行/短行）—— 引用**空行或短注释行**会稳定产出「未展示」告警，属**假阳性一类**，会训练人忽略该告警。**建议级**，非缺陷。

**C. pre-commit「删除 >200 文件」阻断** —— **只读复算**（未做任何 git 写）。断言：`_del>20` **AND** `_del*100 > _tot*20`，其中 `_tot = _del + $(git ls-files)`，而 pre-commit 时刻索引**已丢失删除** ⇒ `ls-files = T - _del` ⇒ `_tot = T`：

```
true tracked T = 1091
  _del=218  ls-files=873  _tot=1091  _pct=19%  -> allow
  _del=219  ls-files=872  _tot=1091  _pct=20%  -> BLOCK
  _del=274  ls-files=817  _tot=1091  _pct=25%  -> BLOCK
```
与钩子自述公式 `blocks at max(21, floor(T*0.20)+1)` 一致（1091 → 219）。
`git ls-files -s .githooks/pre-commit` → `100755`，`core.hooksPath` = `.githooks`。
⇒ **通过**。（注：我用 `_del=217/218` 首算时算错了分母，写成 `_tot=_del+T`；修正后如上。**上面是修正值**。）

---

# 第二部分 · 发现的缺陷

## 2.1 【缺陷】`checklist_hook` 与 `checklist_gate` 口径仍不一致 —— 提醒钩子会把人引到死路

`checklist_hook` 的**全部目的**是「检测到编号清单 ⇒ 提醒你跑 `checklist_gate`」。实测两种输入形态下**提醒会触发而闸门抽不出任何项**：

```
INPUT '1. a 2. b 3. c'                      -> hook: "含 3 个编号项"
                                            -> gate: "⚠ 未抽到编号项" (rc=1)
INPUT '(1) 甲项足够长 (2) 乙项足够长 (3) 丙项足够长' -> hook: "含 3 个编号项"
                                            -> gate: "⚠ 未抽到编号项" (rc=1)
INPUT '1. 甲项内容足够长 2. 乙项内容足够长 3. 丙项内容足够长' -> hook 3 / gate 3  ✅一致
INPUT '一、甲的论述内容 二、乙的论述内容 三、丙的论述内容'      -> hook 3 / gate 3  ✅一致
```

**根因（两条，各自独立）**：
1. **gate 完全没有「括号编号」模式**。`checklist_hook.py:41` 有 `_PAT_PAREN = re.compile(r"(?<![\dA-Za-z])[（(]\s*(\d{1,2})\s*[）)]")`（09-18 补），而 `scripts/checklist_gate.py:40-58` 的 `PATTERNS` 四条**没有对应模式**；且 `PATTERNS[0]` 的负后顾 `(?<![\dA-Za-z(（.])` **主动排除** `(`/`（`，所以 `(1)` 永不命中。
2. **gate 有最小长度过滤，hook 没有**。`scripts/checklist_gate.py:82` `if len(desc) < 4: continue` ⇒ `1. a 2. b 3. c` 每项描述 1 字符，全被丢弃；`checklist_hook.count_items()` 无此过滤。

**设计文档已查**：
- `scripts/checklist_gate.py:56-58` 注释「⚠ **有意不支持**：`- ` 项目符号 —— 任何列表都是它 ⇒ 会大量误报」⇒ **只有 `- ` 被声明为有意不支持**，括号编号**不在**该声明内。
- `scripts/checklist_hook.py:33-42` 注释表明括号编号是 09-18 **明确补上**的缺口。
- `docs/lessons-taxonomy.md` 类型 9「机制自伤」条目（同类）。
⇒ **定性：真缺陷**（hook 与 gate 漂移），**不是**「设计如此」。

**影响**：这条提醒是本会话「逐条打钩」动作的唯一自动触发器。它现在会为一个**未被 gate 支持的形态**发提醒，人跑 gate 得到 rc=1「未抽到编号项」⇒ 提醒被当成噪音。**修复方向（提案，未实施）**：把 `_PAT_PAREN` 与中文数字模式同步进 `checklist_gate.PATTERNS`；并让 hook 与 gate **共用同一个提取模块**（现在是两份实现，漂移是结构性的，不是偶然的）。

## 2.2 【缺陷 · 最严重】`backlog_status.py` 只解析「划掉的」挂起项 —— 未收口的全部静默丢弃

**触发点**：`scripts/backlog_status.py:100`
```python
m = re.match(r"^(✅|⏳|⛔|🚧)?\s*~~?\*?\*?([A-Z]\d+)\*?\*?~~?", cells[0])
```
`~~?` 在正则里是 **`~` 后跟可选 `~`** ⇒ **至少要求一个 `~`**。作者意图显然是「可选删除线」= `~{0,2}` / `(?:~~)?`。

**实测（同一正则）**：
```
'~~**A1**~~'  -> MATCH A1        （已完成的、被划掉的）
'**A2**'      -> NO MATCH        （未收口）
'**A7**'      -> NO MATCH
'A7'          -> NO MATCH
'⏳ A7'        -> NO MATCH
'**A13**'     -> NO MATCH
```
把量词改对（`(?:~~)?\*{0,2}([A-Z]\d+)\*{0,2}(?:~~)?`）后 **6/6 全命中** ⇒ **根因就是这一个量词**。

**真实后果**（读 `docs/backlog-master-20260917.md` §🚧 L19-38）：
```
🚧 section items: ['A1', 'A4', 'A5', 'A6']
```
**只有 4 项，且 4 项全是 `~~划掉~~`+✅ 的已完成项**；L29-38 的 **A2/A3/A7/A8/A9/A10/A11/A12/A13 九个仍在盘面上的项，一个都没进解析结果**。
- `A1/A4/A5/A6` 状态含 ✅ ⇒ `_is_done` 判 done ⇒ **🚧 块对 `--open` 贡献 = 0 项**。该段在 SessionStart 注入里**整段消失**。
- 总计数因此偏低：报「**223 项 / 未收口 139 项**」，实际至少还漏 9 个 A 项（其中 A9/A10 按 `check_pending.py` 是 `⏳ 待裁`）。

**对照：同一个块的另一个解析器是对的。** `scripts/check_pending.py:load_block()` 不做 A-ID 正则匹配，**看到了全部 13 项**（实测输出含 A9/A10 标 ⏳）⇒ 两个 SessionStart 钩子对**同一张表**给出不同的未收口集合，且**总账状态机这个更权威的漏得更多**。

**设计文档已查**：
- `docs/backlog-master-20260917.md:22`：「规则：**每轮收尾前扫本块**；完成一项就划掉并注明日期；**新增挂起项立刻写进来**」⇒ **新增项是「未划掉的」**，解析器必须接受未划掉形态。
- `scripts/backlog_status.py:1-16` docstring：「把总账解析成**全部未收口项**清单」，唯一存在理由是「反复遗漏 A2/E1/D1/B1」——**注意：A2 正是被漏掉的九个之一**。
- 该文件「硬规矩」（`:169`）：任何收口结论前先跑本脚本并贴输出。
⇒ **定性：真缺陷，且是本审计发现的最高严重度项**。

**⚠ 修法不能只改正则**：改对后 `A7/A8`（状态 `✅ **已授权**`）会被 `_is_done`（`DONE_MARKS` 含 `"✅"`，`:34/:53`）判为**已完成**。但**「已授权」≠「已完成」**。⇒ 修正则时须同时决定「已授权」的语义。这一条**我没有独立判据判定其为缺陷**（可能是「已授权=不再阻塞」的有意口径），**列为需你/用户裁决项**，不单独立为缺陷。

## 2.3 【缺陷】`lessons_gate` 把 4 条「订正说明」当作 R 规则注入（13 → 17）

`scripts/lessons_gate.py:142` 用 `re.match(r"^(R\d+)\s+(\S.*)$", line)` 从 `docs/task-board.md` 抽 R 规则。实测注入输出：

```
📏 任务看板 R 规则 —— **17 条**（docs/task-board.md；**原来完全未注入**）
  R1 ... R13
  R3   写「能立即做的（<5min）」  实际「无论耗时长短」
  R8   写「『果断』用在行动上」   这条已被删除
  R9   写「『保守』用在结论上」   实际是 R8
  R10  写「理解若有两种读法」     实际是 R9
```

后 4 行**不是规则**，是 `docs/task-board.md:1233-1236` 一个**围栏代码块内的「订正对照表」**（该处行首无 `|`，故逃过表格过滤）。它们被当成规则逐字注入，其中一条字面写着「**这条已被删除**」。

**R 规则真实条数 = 13**（`grep -cE '^R[0-9]+ ' docs/task-board.md` = 17 行 / 去重后 13 个 ID；`scripts/doc_consistency_check.py` 用 `set()` 去重，报 **R 规则条数 = 13**，**正确**）。⇒ 即：**事实源 13，注入侧 17，且多出的 4 条是误导文本**。

**设计文档已查**：`scripts/lessons_gate.py:120-140` 注释说明这一段是 09-18 新加的（「R1-R12 全部未被注入 ⇒ 修法：直接从 task-board 抽 `^R\d+ ` 行」），**目标是「让 R 规则日常可见」**；没有任何注释声明「订正表也应一并注入」。⇒ **真缺陷**（目标被实现方式吃掉，与同一文件 `:136-141` 记录的「为省长度截断 60 字」是同一类错，第 2 例）。

**影响**：SessionStart 注入的 R 规则清单**长度虚增 31%**，且含 4 条读起来像「规则被删了」的句子。R 规则的价值全在「不被噪音淹没」。

## 2.4 【缺陷 · 轻】`lessons_gate` 硬编码「19 条」而实际 26 —— 且一致性检查器**不覆盖这个副本**

```
scripts/lessons_gate.py:171:  "□ 1 批评教训  : 我违反上面 19 条里的哪一条？",
scripts/lessons_gate.py:184:  print("\n⛔ 上面 19 条不是「建议」—— ...")
```
同文件 `:87` 的动态标题用的是 `len(items)`。实测 **`work-style-*.md` = 26 个**：
```
ls ~/.claude/projects/C--Users-<USER>/memory/work-style-*.md | wc -l  ->  26
```
⇒ 注入**同一屏**里同时出现「**26 条行为准则**」（动态、正确）与「我违反上面 **19** 条」（硬编码、过期）。

**为什么一致性检查器没抓到**：`scripts/doc_consistency_check.py:118-126` 的 `CLAIMS` 里，`我违反上面 (\d+) 条...` 这条模式**绑定在 `TAXONOMY`（`docs/lessons-taxonomy.md`）**，不扫 `scripts/*.py`。所以 **taxonomy 的副本被检查（现报 25 vs 26，mismatch）**，而 **`lessons_gate.py` 这份更旧的副本（19）完全不设防**。

**设计文档已查**：`scripts/doc_consistency_check.py:8-13` 自己写明它的诞生理由就是「文档写 19 条 work-style → 实际 23」—— **即：它就是为了这个数而建的，却没有覆盖这个数最活跃的副本**。⇒ **真缺陷**。

**另**：`~/.claude/settings.json` 的 `finagent-backlog-registry` 钩子 `statusMessage` 写死「注入总账全部未收口项 **(119 项)**」，实测 `--open` 为 **139 项**。`statusMessage` 只是 UI 标签，**影响低**，但同属「手写副本必然漂移」这一类（且同样不在检查器范围内）。

## 2.5 【缺陷 · 当前状态】`doc_consistency_check --strict` 现在 rc=1 ⇒ **任何触及 `.md` 或 `.py` 的提交都会被 pre-commit 阻断**

```
$ python scripts/doc_consistency_check.py --strict ; echo rc=$?
rc=1
【声明点】共检查 5 处显式声明
DOC_MISMATCH_FOUND
⚠ 发现 5 处不一致:
  · lessons-taxonomy.md:16   声称 work-style 条数=25  实际 = 26
  · lessons-taxonomy.md:115  声称 work-style 条数=25  实际 = 26
  · lessons-taxonomy.md:582  声称 work-style 条数=25  实际 = 26
  · task-board.md:72         声称 pytest 用例数=440  实际 = 446
  · task-board.md:97         声称 pytest 用例数=440  实际 = 446
【事实源】work-style=26 · R 规则=13 · 错误类型=13 · pytest=446
```

`.githooks/pre-commit:71` 一旦发现 stage 了 `.md` 或 `.py`，`:80` 就调 `--strict`，`:82-89` 非零即 `exit 1`。

**⚠ 诚实的边界**：我**没有**用真实 `git commit` 验证（红线禁 git 写）。上面是**两个已各自验证的事实之组合**：(a) `--strict` 现在返回 1（**实测**）；(b) pre-commit 在该条件下 `exit 1`（**读文件 `:71-89` 得出**）。**未做端到端实测** —— 若要用，请自行在工作区外验证一次。

**为什么会反复发作（结构性）**：`work-style 条数` 的「事实源」在 **`~/.claude/.../memory/`（仓库外）**。**写一条记忆文件（与仓库无关的动作）就能让仓库的守卫变红**，并使**所有** `.md`/`.py` 提交被阻断。今天新增 `work-style-timestamp-each-subtask.md` 就把 25 推成了 26。⇒ 这个守卫的触发条件**不在被守卫的仓库内**，长期必然反复。

**设计文档已查**：`.githooks/pre-commit:53-67` 明确写了设计意图与**已知限制**（「检查器读工作区非索引」），说明它是**有意**做成阻断闸（不是软闸）—— 所以这是**闸门按设计工作**，但**当前处于武装状态**且触发源在仓库外。⇒ **定性：设计如此 + 当前状态需处理**（不是「代码有」bug「」）。

**附带**：`CLAIMS` 6 条模式里 **1 条永不命中**（`全量测试[^\n]{0,12}?(\d+)\s*passed` → 0 hits）。其余 5 条各命中 1-2 次。该死模式被另一条活模式（`全量\s*[`\s]*(\d+)\s*passed`，2 hits）覆盖 ⇒ **不是覆盖缺口**，仅是**冗余死代码**。**建议级**。

---

# 第三部分 · 开源检查（每条 = 命令 + 原始输出）

## 3.1 密钥 / 隐私

**✅ `.env` 未被跟踪**
```
$ git ls-files --error-unmatch .env
error: pathspec '.env' did not match any file(s) known to git
$ git ls-files | grep -iE '(^|/)\.env'
.env.example
```

**✅ 已知活密钥不在仓库任何地方（含历史）**
```
$ git grep -n -F '<<REDACTED-SK len=35>>' -- .
(无输出)
$ git log --all -S'<<REDACTED-SK len=35>>' --oneline
(无输出)
$ git grep -nE '\bsk-[A-Za-z0-9]{16,}' -- .
(无输出)
```

**⚠️ 但该活密钥存在于 `~/.claude/settings.json`（仓库外）**（读该文件所见，`env.ANTHROPIC_AUTH_TOKEN`，值 `sk-<<已脱敏 10 字符>>…`）。**不在仓库，故不阻塞本次开源**；但若日后开源 dotfiles / 分享截图 / 粘贴 settings，**会直接泄漏**。**属需你知情的项**。

**⚠️ 本机绝对路径广泛硬编码 —— 这是首要的「不可移植」问题**

⚠ **本节数字已更正**。首次统计我用了 `git grep -c 'C:/Users/<USER>'`，在 bash 单引号 + BRE 下**转义被吞掉**，返回「0 files」；改用 **`git grep -lF`（固定字符串）** 重测后为 **112**。下表为**更正后的**权威值（命令逐条给出）：

```
$ git grep -lF 'C:/Users/<USER>'     -- . | wc -l   ->  112 files  (其中 9 个在 src/)
$ git grep -lF '<EXCLUDED_DATA_ROOT>'    -- . | wc -l   ->  303 files  (其中 61 个在 src/)
$ git grep -lF '<EXCLUDED_DATA_ROOT>'    -- . | wc -l   ->   30 files  (其中  2 个在 src/)
$ git grep -lF '/c/Users/<USER>'     -- . | wc -l   ->    0 files
$ 四者并集 vs `git ls-files`(1091)                   ->  396 files = 36.3%
```
⇒ **1091 个已跟踪文件里有 396 个（36.3%）含本机绝对路径。**

`src/` 样例（`<EXCLUDED_DATA_ROOT>` 反斜杠形式，61 个）：
```
src/agent/factor_backtester.py:56:      DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
src/agent/cash_manager.py:28:           DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
src/agent/data_version.py:32-33:        DB / INSIDER_DB = r"<EXCLUDED_DATA_ROOT>\..."
src/agent/execution_rule_backtester.py:28-29: MARKET_DATA_DB / MINUTE_BARS_DB
src/agent/allocation_backtester.py:32-33:     DB / CACHE
src/agent/consensus_pool.py:33:         DB = ...
src/agent/dividend_lowvol_selector.py:44,75:  DB / BASKET_STATE
src/agent/factor_backtester.py:435:     insider_db = ...
```
`C:/Users/<USER>` 形式的 `src/` 命中（9 个，如本机 Python 解释器路径）：`src/agent/allocation_backtester.py` · `src/agent/allocation_engine.py` · `src/agent/structural_validator.py` 等。

**设计文档已查（关键）**：**存在**一个可配置数据根的**设计**，且被 60/66 个模块绕过 ——
`src/utils/config_loader.py:255-296` `get_data_dir()` 定义 6 级解析顺序：`system.data_root` → `system.data_dir`(legacy) → `storage.database.market_db` 的父 → `database.path` 的父 → 环境变量 **`FINAGENT_DATA_DIR`** → 项目相对 `./data`。
实测（更正后）：**`src/` 中含本机绝对路径的文件 = 66 个；其中 import 了 `config_loader` 的只有 6 个**（`memory_auditor` / `orchestrator` / `trading_daemon` / `market_breadth` / `trainer` / `web_server`）⇒ **其余 60 个既不用 `get_data_dir()` 也不读 `FINAGENT_DATA_DIR`**。`src/` 里引用 `config_loader` 的文件共 23 个，即**多数引用它的文件本身也仍然硬编码了路径**。
⇒ **定性：真缺口（不是「设计如此」）** —— 设计有、实现绕开。**新克隆者开箱即失败**。

## 3.2 许可证

**❌ 无 LICENSE 文件，但 README 与 pyproject 都声称 MIT**
```
$ git ls-files | grep -iE 'license|copying|notice'
.claude/skills/ui-styling/LICENSE.txt          # 唯一一个，属第三方 skill
$ git ls-files | grep -i '^LICENSE'
(无输出)
```
- `README.md` 末节：`## License` → `MIT`
- `pyproject.toml`：`license = {text = "MIT"}`
- `.gitignore` 里已有 `!LICENSE.txt` 的放行规则（说明曾预期放一个）
⇒ **README 断言 MIT 而仓库无许可证正文**。**这是用户决策项**（见 §4）；我只给建议：若维持 MIT，补一个标准 `LICENSE`（并决定版权行署名）；若不想授权，README 的 License 节必须删掉，否则是**不实陈述**。

## 3.3 第三方内容（**claudekit** 技能被跟踪 —— **不是 gstack**）

`.claude/skills/` **已被 git 跟踪，共 169 个文件**。其中**第三方设计类技能 146 个**：

| 目录 | 跟踪文件数 | frontmatter 声明 |
|---|---|---|
| `ui-ux-pro-max` | **42** | **无 `license:` 字段**，无 LICENSE 文件 |
| `design` | 35 | `license: MIT`, `author: claudekit` v2.1.0 |
| `design-system` | 27 | `license: MIT`, `author: claudekit` |
| `brand` | 18 | **无 `license:` 字段**，`author: claudekit` |
| `ui-styling` | 16 | `license: MIT`, `author: claudekit` + **Apache-2.0 `LICENSE.txt`** |
| `slides` | 6 | **无 `license:` 字段**，`author: claudekit` |
| `banner-design` | 2 | `license: MIT`, `author: claudekit` v1.0.0 |

**问题**：
1. **`ui-ux-pro-max`（42 文件，最大一个）没有任何许可声明与许可正文** —— 再分发它的授权状态不明。
2. **`brand` / `slides` 同样无 `license:`**。
3. 即使声明 MIT，**MIT 要求随附版权声明与许可正文**；146 个文件里**只有 `ui-styling` 附了 LICENSE 正文**（且那份是 Apache-2.0，与 frontmatter 的 `license: MIT` **互相矛盾**）。
⇒ **定性：法律上不该带着走**。**最省事的处置**：这 7 个目录是**设计/视觉**技能，与本项目（A股量化）**毫无功能关系**，**建议整目录从开源仓库中排除**（另外：它们也把根目录撑大了，且 `design/` 里含 Gemini/AI 图像生成的调用脚本，会引入额外的密钥与外部依赖面）。

**🔧 术语更正**：我首版把 `.claude/skills/` 的第三方内容称作「gstack 等」。**实测 `git ls-files | grep -i gstack` 无任何命中** —— **gstack 根本不在本仓库**；它在**另一个独立仓库** `C:/Users/<USER>\.claude\skills\gstack\`（自带 `.git/`、`LICENSE`、`NOTICE.md`、`licenses/`）。本仓库里这 7 个目录是 **claudekit**（marketplace 技能），`design/SKILL.md` frontmatter `metadata.author: claudekit` v2.1.0，脚本内含 `<EMAIL>`。⇒ **不存在「gstack 再分发授权」问题；存在的是 claudekit 再分发授权问题。**
⚠ 但**读者会误以为 gstack 是自带的**：已跟踪的 `.claude/skills/*.md`（23 个自研技能）里引用了 `/gstack`、`/ship`、`/cso` 等 gstack 命令，而 gstack 不在仓库内 ⇒ **文档里指向一个不存在的东西**（属§3.5 文档齐备度问题）。

**✅ 反面确认（通过）**：仓库**没有**把 `.gitignore` 里点名的 `filter-repo-expressions.txt`（注释称其「含敏感串明文，不入 git」）带进来 —— 该文件在 `.gitignore` 内且未被跟踪。
**⚠ 但这个「保护」有个洞**：同一批 filter-repo 映射的**片段**被抄进了 **`docs/task-board.md:605-609`**，而**那个文件是被跟踪的** ⇒ 明文照样进了仓库（见 §3.6.0）。

## 3.4 仓库卫生

### 3.4.1 工作区（**通过，很干净**）

⚠ **本节只覆盖「工作区」**。我首版把本节的结论写成了「仓库卫生（通过，很干净）」并作为总体判断 —— **那是错的**：工作区干净，**历史极不干净**（见 §3.4.2，`.git` = **1.45 GiB**）。本节标题与结论已更正。

```
__pycache__ tracked : 0      .pyc tracked   : 0
.log tracked        : 0      .pytest_cache  : 0
.out tracked        : 0      .parquet       : 0
.db  tracked        : 0      .csv tracked   : 51
.txt tracked        : 3      .json tracked  : 35
```
**最大已跟踪文件（>1MB）只有 1 个**：
```
  1.36 MB  data/models/ml_model_v4.pt
```
**主库在仓库之外**（正确）：
```
$ ls -la /d/FinAgentData/database/market_data.db
-rw-r--r-- 1 <USER> 197609 11636613120 Sep 19 01:30 /d/FinAgentData/database/market_data.db   # 11.63 GB, 仓库外 ✅
```
**`minute_bars.db` 状态（已澄清 —— 我首版说「无法复现 0 字节」，实为两个同名文件）**：
`git ls-files` 中 **`.db` 文件数 = 0**（未被跟踪）；工作区中存在 `./agent_memory.db`(139 KB) 与 `./data/market_data.db`(3.5 MB)，均在 `.gitignore` 内。
**仓库内没有 `minute_bars.db`**（`find . -name '*.db'` 只列出上面两个）。「0 字节」指的是**盘上仓库外**的路径，且那里有**两个**同名文件：
```
<EXCLUDED_DATA_ROOT>\minute_bars.db            = 5,691,326,464 B  (5.7 GB，真数据；.claude/skills/daily-check.md:52 读它)
<EXCLUDED_DATA_ROOT>\database\minute_bars.db   = 0 B              (陈旧空壳 <- 「0 字节」指的是这个)
```
两者均在仓库外，**不影响开源**；但**同一逻辑名对应一个 5.7 GB 真文件与一个 0 B 空壳，是一个值得单独排查的数据完整性隐患**（不在本任务范围，仅记录）。来源：并行 OSS 扫描子智能体；我未复核这两个 6 GB 文件的字节数（仅读了它对路径的引用）。

**✅ 工作区两个「已清干净」的正面证据**：
- `commit 21919ba` 已把 76 个 `.log` + `archive_logs.txt` 从跟踪中移除。
- `.gitignore:120-133` 已把根目录 `_*.py` 类临时脚本列为忽略（**但 27 个此类文件仍处于已跟踪状态**，见下）。

**⚠ `.gitignore` 有两处缺口/矛盾**：
```
*.txt
!requirements.txt
!LICENSE.txt
```
① `.txt` 被全量忽略、只放行这两个名字 —— 而 `requirements.txt` **不存在**（`test -f requirements.txt` → NO），`LICENSE.txt` 也不存在。两者都是「为将来预留的钩子」，目前是**空的承诺**。
② **`.pytest_cache/` 没有被忽略**（实测）：
```
$ git check-ignore -v .pytest_cache
                     (无输出)
$ echo rc=$?
rc=1                 # 1 = NOT ignored
```
它现在**未被跟踪只是运气**（磁盘上 51 KB）；首次 push 前一次 `git add -A` 就会把它带进去。⇒ **应先补 `.gitignore`**。

**⚠ 27 个根目录临时脚本仍被跟踪**：`_probe_daban_*.py` · `_diag_*.py` · `_review_board_height2.py` · `_verify_tmp.py` 等。`.gitignore:120-133` 已对**将来**生效，**对已跟踪文件无效**。属**建议级**（分层归档，非删除）。

### 3.4.2 ★ 历史体量（**首版遗漏的最严重卫生问题**）

我首版只查了**工作区**的已跟踪文件（最大 1.36 MB），**漏查了历史**。实测：

```
$ git count-objects -vH
count: 204          size: 1.38 MiB
in-pack: 1679       packs: 1
size-pack: 1.45 GiB                      # <== .git 打包体量
$ git ls-files -z | xargs -0 stat -c '%s' | awk '{s+=$1} END{printf "%.2f MiB\n", s/1048576}'
13.88 MiB                                # <== 工作区实际内容
```
⇒ **`.git` 1.45 GiB vs 工作区 13.88 MiB ⇒ 99.1% 的 `.git` 是历史里的死重量。**

**最大历史 blob（前 8）**：
```
882,879,175  generated_factors/df.parquet
177,211,714  generated_factors/.tmp_0e05b1b1eab2be3e.parquet
175,589,968  generated_factors/.tmp_be2b99e326b7ff44.parquet
174,444,670  generated_factors/.tmp_2bc4b81119646742.parquet
168,069,791  generated_factors/.tmp_a2e67cde1e094f20.parquet
 78,663,009  generated_factors/.tmp_d625b068b91bab65.parquet
 57,906,786  generated_factors/.tmp_7079f537911a8461.parquet
 36,046,804  generated_factors/.tmp_4efa4f622f470a1b.parquet
```
合计约 **1.78 GB** 的 Parquet 曾在历史中被提交过。

**✅ HEAD 里已无 `.parquet` 本体**：`git ls-files | grep -c '\.parquet'` = **11**，全部是 `*.parquet.runner.py`（小体积的**生成脚本**，非数据本体）。`.gitignore:110` 的 `generated_factors/*.parquet` 已对将来生效。
⇒ **但 blob 仍在历史中** —— **`.gitignore` 不能减小 `.git`**。开源前须 `git filter-repo` 剥离，或直接以干净历史重建仓库。**这是体积层面的首要阻塞项**（首次 push 会推 1.45 GiB）。
**复核情况**：`git count-objects -vH`、tracked-content 求和、最大 blob 列表 **三项均由我在 01:3x 独立复跑**（原始输出如上）。**未复核**：子智能体称 12 个 ≥2 MB blob 中只抽样了最大的（882 MB，验为 Parquet 压缩格式），其余 11 个未打开 —— 我也未打开。

## 3.5 文档齐备度（**不合格**）

`README.md`（2398 字节，mtime 09-06）**未随项目演化更新**，实测与代码不符：

| README 说 | 实测 |
|---|---|
| 「数据层 (**akshare** → SQLite)」「**数据**: akshare」 | 现役数据源至少 8 个：tushare / baostock / itick / tqsdk / zzshare / 同花顺(THS) / mairui / 东财 MCP（见 `src/data/sources/`） |
| 「克隆项目 `cd finagent`」 | 主库在 `<EXCLUDED_DATA_ROOT>\...`（11.63 GB），**仓库里没有数据**，README 一字未提 |
| 「`pip install -e .`」 | ✅ 可行（`pyproject.toml` 存在、`[project.scripts] finagent = "src.main:app"`） |
| 「`cp .env.example .env` 填 `DEEPSEEK_API_KEY`」 | ❌ **远远不够**。实测对比键名：**`.env` 有 23 个键，`.env.example` 只有 9 个，缺 14 个**（`comm -23` 实测）：`DINGTALK_WEBHOOK`·`FEISHU_APP_ID`·`FEISHU_APP_SECRET`·`FEISHU_MOBILE`·`FEISHU_WEBHOOK`·`HITHINK_FINANCE_API_KEY`·`ITICK_BASE_URL`·`ITICK_TOKEN`·`MAIRUI_LICENCE`·`SERVERCHAN_SENDKEY`·`TQ_PASSWORD`·`TQ_USER`·`WECOM_WEBHOOK`·`ZZSHARE_TOKEN`。**每个都被代码读取** ⇒ 照 README 做，这些子系统全部跑不起来。<br>⚠ 我首版写「缺 8 个」—— 那是按我自己的窄正则（`*_(KEY\|TOKEN\|SECRET)` 限定在 `src/`）数的；**正确口径是与 `.env` 逐键比对 = 14 个**，已更正 |
| 「数据库: SQLite」 | ✅，但未说 11.63 GB 与 `FINAGENT_DATA_DIR` |
| `## License` `MIT` | ❌ 无 LICENSE 文件 |
| 阶段表「Phase 1 每日模拟训练 🚧 开发中」 | 严重滞后：已有双账户、实盘跟单轨(`Track B`)、5 路 team、19 个 CLI、web_server:8888 |

**另**：`README.md` 里 `<br>` 出现在「克隆项目」小节等位置，Markdown 渲染无碍但属从别处复制来的残渣。**缺**：**与 `docs/ARCHITECTURE.md`（已确认存在，`git ls-files` 命中）的链接** —— 文档写了但 README 不指路；环境要求（Windows 专属 `.bat`/`.ps1` 与 `D:` 盘）；数据获取步骤（11.63 GB 从哪来）；`CONTRIBUTING` / `docs/` 索引。

## 3.6 不宜公开的内容（**需你确认**）

### 3.6.0 ★ 身份字符串：**GitHub 用户名 + 关联仓库名仍在 HEAD 中**（我首版遗漏）

```
$ git grep -nI -e '<GITHUB_USER>' -e 'factor-falsification' -- .
docs/task-board.md:608:<GITHUB_USER>==><github-user>                # HEAD 已清, 但历史里仍有
docs/task-board.md:609:factor-falsification==><anchor-repo>
```
上下文（`docs/task-board.md:605-609`，实测原文）：
```
<USER>==><user>                      # 34/34 commit 全含; HEAD 133 个文件
<EXCLUDED_DATA_ROOT>==><DATA_ROOT>       # 4686b76 时 301 个文件 → HEAD 324
<EXCLUDED_DATA_ROOT>==><DATA_ROOT>
<GITHUB_USER>==><github-user>                # HEAD 已清, 但历史里仍有
factor-falsification==><anchor-repo>
```

**要点（必须说清楚，因为「已清」的说法不准确）**：
- 这是**为 `git filter-repo` 准备的映射表**，**右侧是脱敏占位符** ⇒ 说明你**已经计划**做这件事，且注释自称「HEAD 已清」。**方向是对的。**
- **但左侧的敏感串本身就在被跟踪的文件里** —— `<GITHUB_USER>` 与 `factor-falsification` 这两个**字面串确实存在于 HEAD**（`docs/task-board.md:608-609`）。**发布现状 = 泄漏用户名与关联仓库名。**
- **讽刺点**：同一个 `docs/task-board.md:436` 自己警告「不要在此写明真实的 GitHub 用户名 —— 本文档会随开源公开」（并行子智能体读到并报告），而 172 行之后的 `:608` 正好写了它。
- **`.gitignore` 拦得住 `filter-repo-expressions.txt`**（注释：「自身含敏感串明文，不入 git」），**但拦不住被抄进 `task-board.md` 的同一批串。** ⇒ 这正是「机制自伤」的又一例：**保护机制的作用对象搞错了**（护了原文件，漏了副本）。

**处置（提案，未实施）**：开源前把 `docs/task-board.md:605-609` 这几行**改写/删除**（或整体从公开仓库排除 `docs/task-board.md`）；**历史**里的 `<GITHUB_USER>` 需 `filter-repo` 一并重写（子智能体：`grep -a -c '<GITHUB_USER>'` 在全部 blob 里 **26 次**，最早出现在 `4686b76`，即**首个提交**）。

### 3.6.1–3.6.4

1. **`CLAUDE.md`（3172 字节，已跟踪）** 含双账户**资金规模**（Hunter 50,000 / Validator 500,000）、账户内部名（`main_paper` / `portfolio_2`）、`http://localhost:8888`、本机 Python 绝对路径。⇒ 资金额是**模拟盘**还是**实盘**？`CLAUDE.md` 未标注。**若是实盘口径，这是必须先处理的项。**
1b. **★ `docs/live-trading-manual.md`（已跟踪，我首版未点名）** —— 按并行子智能体：Track-B **半自动实盘**手册，含**券商条件单映射**、`GC001` 50,000 规模、**真金指令**渠道、`live_track` 账本与实盘持仓指令。另 `src/agent/live_track.py` 亦被跟踪。⇒ **这是「真实资金操作」类文档，与「策略研究」不同性质。请优先裁决。**（我已确认这两个文件**确被跟踪**：`git ls-files | grep -i 'live-trading\|live_track'` 命中两条；**手册内容我未通读**，其危险性描述引自子智能体。）
2. **`docs/` 极多内部战略**：`docs/task-board.md`(91 KB) · `docs/backlog-master-20260917.md`(109 KB, 改于 01:27) · `docs/lessons-taxonomy.md`(39 KB) · 12 个 `docs/evidence-2026*.md`（含 `evidence-20260919-review.md`）· `docs/decisions-pending-20260919.md`。这些**逐字记录了策略细节、失效因子的判决、实盘事件（如 #129「盘满打爆实盘」）、以及 team-lead 与成员的内部往来**。⇒ **这是本次开源最大的内容决策**：它们对「可复现的研究过程」有价值，但同时暴露**全部 alpha 与全部失败**。**必须由用户逐类裁决**，我不给「删/留」结论。
3. **`scripts/` 下 300+ 一次性研究脚本**（`_probe_*` / `_backtest_*` / `_combo_*` / `_dtinstnet_*.csv` 等）。功能上无害，但含**大量具体因子名与结论**；且 `*.csv` 51 个 / `*.json` 35 个 已跟踪 —— 需确认其中无账户或持仓数据。
4. **`data/models/ml_model_v4.pt`（1.36 MB）** 是训练产物。**建议**不入 git（可由代码重生成）—— 属「建议」，非阻塞。

---

# 第四部分 · 阻塞开源的硬问题清单（按严重度）

## A. 必须先修（否则开源出去是坏仓库）

| # | 问题 | 证据锚点 | 为什么是硬阻塞 |
|---|---|---|---|
| **A1** | **可移植性：本机绝对路径硬编码在 396/1091 个已跟踪文件（36.3%），其中 `src/` 66 个** | §3.1；`src/agent/factor_backtester.py:56` 等；设计在 `src/utils/config_loader.py:255-296`，但 66 个硬编码 `src/` 文件里只有 6 个走它 | **新用户克隆后一行都跑不起来**。README 的「快速开始」是假的 |
| **A2** ★首版遗漏 | **git 历史体量：`.git` = 1.45 GiB 而工作区仅 13.88 MiB（99.1% 是历史死重量）**；单个最大 blob **882 MB**（`generated_factors/df.parquet`），Parquet 历史合计 ≈1.78 GB | §3.4.2；`git count-objects -vH`（我已复跑） | **首次 push 会推 1.45 GiB**；`.gitignore` 无效（blob 已在历史里）。须 `filter-repo` 或重建仓库 |
| **A3** ★首版遗漏 | **身份字符串仍在 HEAD**：`docs/task-board.md:608-609` 明文含 **`<GITHUB_USER>`（GitHub 用户名）** 与 **`factor-falsification`（关联仓库名）**；历史里 `<GITHUB_USER>` 出现 **26 次**，最早在**首个提交** `4686b76` | §3.6.0；`git grep -nI -e '<GITHUB_USER>' -e 'factor-falsification'`（我已复跑） | **发布现状 = 泄漏用户名与关联仓库名**。护住了 `filter-repo-expressions.txt` 却漏了抄进 `task-board.md` 的副本 |
| **A4** | **`docs/` 内部战略/实盘记录是否公开** —— 含资金规模、账户名、实盘事故、全部 alpha 与失败；其中 **`docs/live-trading-manual.md` 是真实资金操作手册**（券商条件单映射 / 真金指令渠道 / `live_track` 账本） | §3.6.1/1b/2 | **内容决策，必须用户裁决**；未定之前不能公开。`live-trading-manual.md` 与「策略研究」**不同性质**，建议优先裁决 |
| **A5** | **第三方（claudekit）技能 146 个文件被跟踪，130 个无许可正文**（`ui-ux-pro-max` 42 个**完全无许可声明**、`design`/`design-system`/`brand`/`slides`/`banner-design` 无正文；`ui-styling` frontmatter 写 MIT 却附 **Apache-2.0** 正文） | §3.3 | 再分发**授权不明**的内容；同时也是与本项目无关的内容 |
| **A6** | **无 LICENSE 却声称 MIT**（README + `pyproject.toml`；`.gitignore:119` 还白名单了一个从未创建的 `LICENSE.txt`） | §3.2 | 法律状态不实；且第三方 MIT 内容要求随附许可正文 |

## B. 强烈建议（开源前处理，不阻塞）

| # | 问题 | 锚点 |
|---|---|---|
| **B1** | `.env.example` 缺 **14** 个实际被读的键 ⇒ 照 README 做，多子系统跑不起来 | §3.5 |
| **B2** | `.pytest_cache/` **未被 `.gitignore` 忽略**（实测 `git check-ignore` rc=1）⇒ 首次 push 前一次 `git add -A` 就会带进去 | §3.4.1 |
| **B3** | README 与实现不符（akshare 独占叙述 / 数据目录 / Phase 表 / License 节 / 未链 `docs/ARCHITECTURE.md` / 引用的 `/gstack` 不在仓库内） | §3.5 |
| **B4** | `data/models/ml_model_v4.pt`（1.36 MB 训练产物）建议移出 git | §3.4 |
| **B5** | `scripts/` 300+ 一次性研究脚本 + **27 个根目录 `_*.py` 仍被跟踪**：建议**分层/归档**（`.gitignore` 对已跟踪文件无效），**不是删除** | §3.4.1 / §3.6.3 |

---

# 第五部分 · 我认为「不该开源」或「需先处理」的内容

1. **不该开源（建议排除）**：`.claude/skills/{banner-design,brand,design,design-system,slides,ui-styling,ui-ux-pro-max}` —— **146 个文件**（claudekit 第三方，130 个无许可正文）。理由：① 与本项目功能无关 ② 授权状态不明或缺失 ③ 引入无关的外部依赖面（设计类脚本会调 Gemini/AI 图像接口）。**这是我最确定的一条「不该带」的建议。**
2. **需先处理（不能默认公开）**：**★ `docs/live-trading-manual.md`（真实资金操作手册，优先级最高）**；**★ `docs/task-board.md:608-609` 的 `<GITHUB_USER>`/`factor-falsification` 明文**；`CLAUDE.md` 的资金规模与账户名；`docs/` 的实盘事故与 alpha 结论；`docs/decisions-pending-20260919.md` 与 `docs/evidence-20260919-review.md`（含 team 内部评估与成员自报的安全事件，见 `docs/backlog-master-20260917.md:1142` §20.9）。
3. **必须先修但不能我修**：机制缺陷 §2.2（`backlog_status.py` 正则）与 §2.3（`lessons_gate` 注入 4 条非规则）—— 二者都在**每次会话开头自动运行**，会持续向使用者注入**错误的未收口集合**与**错误的行为准则**。**开源 = 把这些缺陷一并分发。** 按红线我**未改代码**，只出提案（修法已在 §2.2/§2.3 写明）。
4. **必须先做但属 git 写操作（我按红线未做）**：`git filter-repo` 剥离 **1.78 GB Parquet 历史** + 重写 **`<GITHUB_USER>`/`factor-falsification`/`<USER>`/`<EXCLUDED_DATA_ROOT>`**（子智能体：`<USER>` 在历史中 1224 次、`FinAgentData` 925 次）。你自己的 `docs/task-board.md:605-609` 已经写好了映射表与估时（`.git` 1.5 G → ~50 MB）—— **这张表是对的，只需执行 + 补上它漏掉的「HEAD 里那两行」**。

---

# 附：方法学与边界（诚实声明）

- **做了的**：`git` 全部只读（`ls-files`/`grep`/`log -S`/`show`/`rev-parse`/`config --get`/`count-objects`/`check-ignore`/`rev-list ... --batch-check`）；以**通用 Python** 直接调用被测模块的**纯函数**（`bs.parse()` / `fc.check()` / `dcc.CLAIMS` / 正则 `re.match`）以获得可判定的证据；在 `%TEMP%` 造已知坏输入做 FAIL 自证。
- **未做的（红线）**：未改任何生产代码；**未做任何 git 写**（含 `filter-repo`）；未写库；未杀进程；未加 LICENSE；未 push。
- **⚠ 双轨独立性声明（重要）**：本文件有两个来源。
  - **我方（任务 2 本体）**：第一部分（机制）**全部**、第二部分（缺陷）**全部**、第三部分的 §3.1 §3.2 §3.4.1 §3.5 §3.6.1、§3.2/§3.3 的第三方技能表 —— **这些是我自己跑的命令**。
  - **并行 OSS 子智能体**（`a7a1fcde2a9ad0a90`，报告于 **01:4x** 才投递）：**首版交付时（01:34）它未返回**，故首版第三/四部分完全由我独立完成；它返回后，我**逐条复核了它的新发现再并入**：`git count-objects -vH`（复跑 ✅）、tracked-content 求和（复跑 ✅）、最大 blob 列表（复跑 ✅）、`<GITHUB_USER>` 在 HEAD（复跑 `git grep -nI` ✅）、`.pytest_cache` 未忽略（复跑 `git check-ignore` ✅）、`live-trading-manual.md` 被跟踪（复跑 `git ls-files` ✅）、`.env` 23 键 vs example 9 键（复跑 `comm` ✅）。
  - **仅由子智能体报告、我未复核的**：① 12 个 ≥2 MB 历史 blob 中只抽样了最大的（882 MB）—— 其余 11 个未打开；② `minute_bars.db` 两个同名文件的字节数（5.7 GB / 0 B）—— 我只复核了「`minute_bars.db` 未被跟踪」；③ `docs/live-trading-manual.md` 的**内容危险性**描述（我只复核了它被跟踪这个事实）；④ `docs/task-board.md:436` 那句警告的原文；⑤ 历史 blob 中 `<GITHUB_USER>` 出现 26 次、`<USER>` 1224 次、`FinAgentData` 925 次这些**计数**。
- **本审计中我自己犯并已更正的错（留痕，共 2 处）**：
  1. **路径计数错误**：首轮用 `git grep -c 'C:/Users/<USER>'`（bash 单引号 + BRE）得「0 files」，实际是 **112**。原因：反斜杠转义在单引号/BRE 下被吞。改用 `git grep -lF` 后更正。**§3.1 与 §4-A1 已按更正后数字重写**，并保留了更正说明。
  2. **pre-commit 分母算错**：首算把 `_tot` 当 `_del + T`（得 `_del=274` 才拦），与钩子自述的 `max(21, floor(T*0.20)+1)`（→219）不符；查注释 `:33-35` 后确认钩子的 `git ls-files` 在 commit 时刻**已丢失删除**，故 `_tot = T`。**§1.3-C 给的是修正值**。
- **本审计中我犯并已更正的错（第 3-5 处，均因首版只查工作区不查历史/全文而漏）**：
  3. **§3.4 结论方向错误**：首版标题写「仓库卫生（**通过，很干净**）」。工作区确实干净，但 **`.git` 1.45 GiB** ⇒ 总体判断是错的。已拆为 §3.4.1（工作区）+ §3.4.2（历史），并在标题处留更正说明。
  4. **遗漏身份字符串**：首版 §3.6 泛泛说「`docs/` 含内部战略」，**没发现 `<GITHUB_USER>` 明文就在 HEAD**。已补 §3.6.0。
  5. **术语错误**：首版把第三方技能称作「gstack 等」；实测 **gstack 不在本仓库**，是 **claudekit**。已在 §3.3 更正。
  6. **`.env.example` 缺口数**：首版「缺 8 个」（按我自己的窄正则），正确口径是与 `.env` 逐键比对 = **14 个**。已在 §3.5 更正。
- **未验证的**：
  1. **pre-commit 端到端**（§2.5）—— 由「`--strict` rc=1」+「钩子读码」两事实组合，**非实测提交**。
  2. **`sk-` 类密钥的历史全量扫描** —— 我只跑了 `git log --all -S'<具体密钥>'`（按已知字符串精确搜）与 `git grep` 当前树；子智能体补做了「1494 个 <2MB blob 全 dump 后 grep」（结论同为 clean，并有控制实验：`git grep -I -c 'DEEPSEEK_API_KEY' $(git rev-list --all)` → 532 行，证明扫描不是空转），但**我未复核其 dump 过程**；**12 个 ≥2MB 的 Parquet blob 双方都未打开**。
  3. **第三方技能的再分发授权** —— 我读的是 frontmatter 与目录内 LICENSE 文件；**未查上游 marketplace（claudekit）的实际许可页**。
  4. **`docs/` 全部内容** —— 只抽样读，未逐份通读；§3.6 的清单是**基于文件名与抽样**，不是穷举。
  5. **账户/资金账号类标识的穷举扫描** —— 子智能体做了 `account|acct|资金账号|证券账号|股东代码|营业部|broker` + 6 位数字的扫描，命中 1 处为 docstring 样例（`src/simulation/paper_broker.py:38`），并自评置信度 **MEDIUM（模式搜索，非 ID 形状穷举）**；我**未复核**该扫描。
