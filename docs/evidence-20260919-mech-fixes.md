# 机制修复四项 + 新鲜度哨兵 —— 证据（2026-09-19）

**执行者**：机制修复工程师（子代理） · **落笔时刻**：`2026-09-19 12:48:35`
**授权**：用户已授权这 4 项（**可逆 + 不涉交易路径 + 无需外部决策**）
**一条命令复跑全部自证**：`python scripts/_selfproof_mech_fixes.py`（rc=0 = 五项全过）

## 0. 红线遵守自证

| 红线 | 我的做法 | 证据 |
|---|---|---|
| 不改交易路径 | 未触碰 `paper_broker` / `trading_daemon` / `execution_*` / `scheduler.py` | `git status` 里无这些文件 |
| 不写库 | 哨兵用 `sqlite3.connect(f"file:{db}?mode=ro", uri=True)` | `scripts/audit_write_paths.py --no-save` 里**我的文件 0 命中**（写面 delta 全部来自其他 agent 改的 `sina_client.py`/`web_server.py` 行号漂移） |
| 不做 git 写 | 全程未 `add`/`commit`/`worktree` | 本文件与代码改动均**未提交** |
| 不打印密钥 | 见 §6「我犯的错」第 3 条 | —— |
| 改源码一律 `Edit` | 4 个脚本 + 1 个钩子全部用 `Edit` | —— |
| 全量 pytest | **498 passed / 0 failed**（12:4x） | §5 |

---

## 1. ① `scripts/backlog_status.py:100` —— 只解析「划掉的」挂起项

### ① 根因
正则 `~~?\*?\*?([A-Z]\d+)\*?\*?~~?` 里 **`~~?` 展开 = 「必须有 1 或 2 个 `~`」**
⇒ **只匹配被划掉的行**。而本块的书写约定恰好是
**「完成一项就划掉」**（`docs/backlog-master-20260917.md:21`）⇒
**正则与约定反向**：留下的全是已完成的，在盘面的一个都进不来。

**四处查证**：
- 注释：`backlog_status.py:12-14` 自称「把总账解析成**全部未收口项**清单」，**自己的目标与实现相反** ⇒ 不是「设计如此」。
- 配置：`~/.claude/settings.json` 的 SessionStart 钩子确实跑 `backlog_status.py --open`（第 2 个钩子）。
- 设计文档：`docs/lessons-taxonomy.md:226` **已把它登记为缺陷**（类型 4 的实例表）；`docs/decisions-pending-20260919.md:151`（**D19**）。
- 记忆库：**已查** —— `work-style-silent-drop-confident-total.md` 把本脚本列为**第 4 个实例**（「🔧 脚本 `backlog_status.py:100`」行）。

### ② patch
`~~?` → `~{0,2}`（**0/1/2 个 `~` 都算**），与相邻 `\*?\*?` 口径对称。
**副作用如实写进注释、不自行裁定**（见 §6 待拍板）：
修完后 `A7/A8` 的状态是 `✅ **已授权**`，而 `_is_done` 的 `DONE_MARKS` 含 `✅`
⇒ 它们会被判成**已完成**。「**已授权 ≠ 已完成**」的语义归用户裁。
我**未改 `DONE_MARKS`**（那会动到本文件全部章节的状态判定，属全局口径变更）。

### ③ 自证（坏版本 FAIL + 好版本 PASS，原文输出）
```
① backlog_status.py —— 🚧 活动挂起项块（坏正则 vs 好正则）
  BAD(修前)     ->  4 项 ['A1', 'A4', 'A5', 'A6']
  GOOD(修后)    -> 13 项 ['A1','A4','A5','A2','A3','A6','A7','A8','A9','A10','A11','A12','A13']
  真相（块内数据行）   -> 13 项
  ✅ 坏版本确实漏（4 < 13） ; ✅ 好版本全中（13 == 13）
```
「真相」是**独立重数**（数块内数据行、不经过正则），不是拿修后结果自证。
另有 7 个 pytest 用例（`tests/test_backlog_status_parser.py`）在**重建的修前脚本**下
**全部 FAIL**（见 §3 的坏版本树方法，同批实测 `10 failed`）。

### ④ 判据
`🚧 活动挂起项` 块的 `--open` 输出 **= 13 项 / 未收口 6**（`A3/A9/A10/A11/A12/A13`）；
全库 **235 项 / 未收口 145**（修前 **226 / 139**，偏低被证实）。
可执行：`python scripts/backlog_status.py --open`。

---

## 2. ② `scripts/lessons_gate.py` —— 注入 4 条「订正说明」（13 → 17）

### ① 根因
原实现**逐行**扫 `^R\d+\s`、**不看章节** ⇒ 把 `docs/task-board.md:1231-1237`
那个**围栏内**的「写作 vs 实际」**对照表**里的 4 行（`1233/1234/1235/1236`）也当成 R 规则注入了。
其中 `1234` 字面写着「**这条已被删除**」。
⇒ **注入侧 17 条 / 事实源 13 条** —— 我注入给自己一份**比权威源更长、且含已废止条目**的准则。

**四处查证**：
- 注释：`lessons_gate.py:125-129` 写明本段目的是「让 R 规则日常可见」⇒ 混入引用**不是**设计如此。
- 配置：`~/.claude/settings.json` SessionStart 第 3 个钩子（每会话注入）。
- 设计文档：`docs/task-board.md:1240` 自己写下判据「任何『N 条 X』清单，**要么是事实源，要么是带检查器的引用**」；`docs/lessons-taxonomy.md:485`「**两个同类解析器必须共用一套模式**」。
- 记忆库：**已查** —— `work-style-tier-not-delete.md`（削减默认手段是分层不是移除）。

### ② patch（**守 work-style-tier-not-delete：不删正文**）
判别式 = **章节**，不是围栏。事实源 = `## 使用规则` 章节；按章节取 + 同号只留首次。
`task-board` 正文**一个字没删**（对照表有历史价值），只让解析器改口径。
抽成模块级 `_r_rules(lines) -> (rules, fell_back)` 以便**测试直接喂已知坏样本**；
章节改名 ⇒ **响亮报警 + 退回全文件**，绝不静默给 0 条。

> ★ **我第一版修错了，记录下来**：第一版改「跳过围栏内所有行」，
> 实测 **13 条全丢**。原因：**`R1-R13` 本身就在围栏里**（`task-board.md:16` 开围栏，
> `## 使用规则（硬）` 整段是代码块），而对照表**也在围栏里** ⇒ **两个块都带围栏**，
> 围栏根本不是判别式。**第一版若没自证就交付，会把「注入 17 条」换成「注入 0 条」——
> 同样是错的，且更难发现。** 这正是「在一个**恰好取样到的**维度上下全域结论」。

### ③ 自证（原文输出）
```
② lessons_gate.py —— R 规则注入（坏版本 vs 好版本）
  BAD(修前, 全文件无去重) -> 17 条 ['R1'..'R13','R3','R8','R9','R10']
  GOOD(修后, 章节+去重)   -> 13 条 ['R1'..'R13']  fell_back=False
  坏版本注入的「已被删除」行: 1 条 → 好版本 0 条
  ✅ 坏版本确实多注入（17 > 13） ; ✅ 好版本无重复且命中事实源
```
`got == expect`（**注入数 == 全文件首现号数**）已固化为 pytest：
`tests/test_lessons_gate_r_rules.py`（6 用例，含第一版失败形态的哨兵 `test_fence_is_not_the_discriminator`）。
**该文件在重建的修前脚本下 4 条 FAIL**。

### ④ 判据
`python scripts/lessons_gate.py | grep "R 规则"` → **13 条**，且
`python scripts/doc_consistency_check.py` 的事实源「R 规则条数 = 13」**与注入侧相等**。

---

## 3. ③ `checklist_hook` ↔ `checklist_gate` 口径不一致（**两条独立根因**）

### ① 根因（实测定位，不是读代码猜的）
| # | 形态 | hook 修前 | gate 修前 | 根因 |
|---|---|---|---|---|
| 1 | `(1)甲(2)乙(3)丙` / `（1）…` | 3 | **0** | gate 的 `PATTERNS` **完全没有括号模式**（hook 早有 `_PAT_PAREN`） |
| 2 | `1. a 2. b 3. c` | 3 | **0** | gate 有 `len(desc) < 4` **静默丢弃**（hook 没有） |
| 3 | `1. 甲 ① 乙 2. 丙` | **2** | 3 | hook 把 `①` 折算成 `'1'` ⇒ 与 `1.` 撞号被去重；gate 保留原符号 |

**四处查证**：
- 注释：`checklist_gate.py` 原 `len(desc)<4` **无任何注释/出处**（无出处阈值）；而 `①` 保留原符号**在 gate 里有明确注释「有意」**，并被 `tests/test_checklist_extractors.py:76` 锁死 ⇒ 方向明确。
- 配置：`~/.claude/settings.json` UserPromptSubmit 钩子跑 `checklist_hook.py`（`_source: finagent-checklist-hook`）。
- 设计文档：**`docs/lessons-taxonomy.md:485` 明写「两个同类解析器必须共用一套模式 —— 否则口径漂移（本会话实证: `checklist_hook` 与 `checklist_gate` 抽同一条消息数量不同）」** ⇒ **两处都有声明，是缺陷不是设计**。另 `docs/task-board.md:712`（hook 4 例通过）、`:810`（补测 6 格式）。
- 记忆库：**已查** —— `work-style-silent-drop-confident-total`（第 3 条「静默丢弃 + 自信总数」）。

### ② patch
- gate **加括号模式**（`(?<![\dA-Za-z])[（(]\s*(\d{1,2})\s*[）)]`，与 hook `_PAT_PAREN` 同判据），
  并给它的描述划界补 `（n）` 分支（否则 `(1)甲(2)乙` 的描述会吞掉 `(2)乙`）。
- gate `len(desc) < 4` → `if not desc`：**唯一必要的过滤是「有没有内容」**，不是「够不够 4 字」。
  `1. 2. 3.` 仍被拦住（desc 为空），与 hook 的前瞻 `(?=[A-Za-z一-鿿*"'\`])` 同效。
- hook 圈号 **保留原符号**（对齐 gate 的既有设计，**不动提醒逻辑**）。

### ③ 自证
**好版本**（6 例全一致）：
```
③ checklist_hook ↔ checklist_gate —— 口径一致性
  PASS 期望=3 hook=3 gate=3  '(1)甲项目内容(2)乙项目内容(3)丙项目内容'
  PASS 期望=3 hook=3 gate=3  '（1）甲项目内容（2）乙项目内容（3）丙项目内容'
  PASS 期望=3 hook=3 gate=3  '1. a 2. b 3. c'
  PASS 期望=3 hook=3 gate=3  '1. 甲项目内容 ① 乙项目内容 2. 丙项目内容'
  PASS 期望=0 hook=0 gate=0  '函数 a(1) 和 b(2) 和 c(3) 都返回值'
  PASS 期望=0 hook=0 gate=0  '1. 2. 3.'
```
**坏版本**（临时目录里**重建修前脚本** + 跑**真的测试文件**）：
```
  坏版本（重建修前脚本 + 真测试文件）-> 7 failed, 19 passed in 0.11s
  ✅ 坏版本跑同一份测试**必须红**（否则测试没测到东西）
```
7 条 FAIL 明细：`test_extract_positive[括号-半角]`、`[括号-全角]`、`[短描述]`，
`test_hook_gate_same_count[(1)甲…]`、`[（1）甲…]`、`[1. a 2. b 3. c]`、`[1. 甲… ① …2. 丙…]`。
**重建方法**（可复跑）：把 gate 的括号 `re.compile` 段删掉、`if not desc:` 改回 `len(desc) < 4`；
hook 的 `nums += list(_PAT_CIRCLED.findall(t))` 改回 `str(CIRCLED.index(c)+1)`。

**测试扩表**（原来 3 个用例**恰好都落在两者一致的那一侧** ⇒ 缺陷在测试里不可见）：
`tests/test_checklist_extractors.py` 10 → 26 用例，一致性表**写死 `expected`**
（只断言 `h == g` 会在**两者一起错**时仍绿）。

### ④ 判据
10 例（7 正 3 负）下 `len(hook.count_items(t)) == len(gate.extract(t)) == expected`，
且 `python scripts/checklist_gate.py --text "1. a 2. b 3. c"` → **3 项、不再 rc=1**。

---

## 4. ④ `scripts/fence_check.py` 没有钩子（docstring 自称「可挂钩子」）

### ① 根因
`fence_check.py:11` 写着「`--strict` 有不配对则退出码 1（**可挂钩子**）」，
而 `grep` 全项目 **0 个调用者**（只有它自己）。
**与 pre-commit 里 doc-number 检查器同一失败类**（那个也是挂了 0 次，同时报着 4 处真不一致）。

**四处查证**：
- 注释：`fence_check.py:11` 自称可挂钩子 ⇒ **设计意图就是挂钩子**，未挂 = 缺陷。
- 配置：`.githooks/pre-commit` 原有两段闸（mass-deletion、doc-number drift），**没有**围栏段。
- 设计文档：`docs/task-board.md`（§① 一致性检查器零调用者 + 已接线）确立了「检查器必须有调用者」的判据。
- 记忆库：**已查** —— `work-style-silent-drop-confident-total.md` **第 2 条**：数了 38 个围栏（偶数）就报「围栏 OK」，而 `fence_check` 做的是**配对**，`p01.md:95` 围栏跟正文同一行 ⇒ 整段错位。**偶数 != 配对。**

### ② patch
在 `.githooks/pre-commit` 里 **doc-number 闸之前**加「Markdown 围栏配对闸」（`.md` 变更才跑）。
照既有风格：`git rev-parse --show-toplevel` 不硬编码路径 · 注释写 WHY 与**已知局限**
（读**工作区**不读索引；`docs/*.md` 非递归）· 文件保持 ASCII-only。
**唯一相对上一段闸的加强**：`fence_check.py` 找不到时 **fail-loud 打印 SKIPPED**（不静默）。

### ③ 自证（裸守卫块喂坏样本；原文输出）
```
④ .githooks/pre-commit 围栏守卫 —— 坏样本必须拦
  坏样本（未闭合围栏）  -> rc=1 （拦住 ✓）
  好样本（全部配对）    -> rc=0 （放行 ✓）
  找不到 fence_check.py -> rc=0 fail-loud ✓
  ✅ 坏拦 / 好放 / 缺件响亮
```
坏样本 = `docs/bad.md`「正文里有 ``` 跟正文同一行 + 一个不闭合的 ```」⇒ 拦住并打印
`COMMIT BLOCKED: unpaired markdown code fence`。

> ⚠ **自证过程本身抓到了我补丁的一个真缺陷**：第一次跑守卫**静默 rc=0**，
> 因为 `_fcroot=$(git rev-parse --show-toplevel || echo "$ROOT")` 在沙箱里落成**空串**
> ⇒ `[ -f "/scripts/fence_check.py" ]` 为假 ⇒ **守卫静默跳过**。
> 已补 `else` 分支 fail-loud。**不测的守卫会静默失效，而且是「看起来通过了」。**

**为什么用沙箱而不是真提交**：红线禁止 git 写 ⇒ 无法 `git add` 让 staged-`.md` 门为真。
沙箱里把**唯一一行 git 门**换成 `true`，守卫块**逐字未改**（抽取代码在
`scripts/_selfproof_mech_fixes.py::proof4`，可核）。

### ④ 判据
`.md` 有变更时：坏围栏 ⇒ `COMMIT BLOCKED` + rc=1；全配对 ⇒ 静默 rc=0。
当前仓库实测 `python scripts/fence_check.py` → **✅ 全部配对**（不阻塞任何现存提交）。

---

## 5. ⑤ `valuation_baostock_hist` 只读新鲜度哨兵（A12）

### ① 根因
表 `max=2026-09-08`（**距今 8 个交易日**），scheduler **无对应事件**、`web_server` **0 命中**
⇒ 停更**无人知**。缺的不是修复，是**传感器**。

**四处查证（这一处改变了「缺陷」的定性）**：
- 注释：`scripts/backfill_valuation_hist_recent.py:4` 明写
  「**无每日追加器(value 因子已证伪, 活估值走 valuation_daily / valuation_baostock_daily)**」
  ⇒ **「无每日追加器」是设计如此，停更本身不是缺陷**。
- 配置：`src/agent/scheduler.py:33-70` 的 `SCHEDULE` 里确无该表事件（**我未新增事件**——那会改调度语义）。
- 设计文档：`docs/backlog-master-20260917.md` 的 **A12** 行。
- 记忆库：**已查** —— `finagent-data-source-expiry.md` / `finagent-backlog-master.md` 的「一次性回补 + 无每日接线」元模式。

⇒ **定性改为「设计如此（无追加器）」，但「缺传感器」是真缺口。**

### ② patch（**只做检测 + 报告，不做写库接线**）
新增 `scripts/freshness_sentinel.py`（**只读** `mode=ro`）：
- **滞后按「交易日」不按「日历日」**。交易日序列取 `stock_daily` 的 `DISTINCT date`
  （已有索引 `ix_stock_daily_date`，实测 **0.000s**）—— **它本身就是我们已采集到的交易日历**，
  不联网、不建新表。日历日口径下每个周一都会误报（周一 vs 周五 = 3 天）。
- 规则分两类：**有生产者**（落后超容差 ⇒ `FAIL`）vs **无每日生产者**（只报 `INFO` + 标注「设计如此」）。
  把后者判 FAIL 会让哨兵第一天就变噪声源，然后所有人学会忽略它 —— **比没有哨兵更坏**。
- **读不到 ⇒ `NODATA` + rc=2**，绝不报「正常」（同 `check_pending.py` 的 fail-loud 铁律）。

**放哪（理由）**：接线到 **`scripts/check_pending.py`**（SessionStart 体检闸，**每次会话开头必跑**）。
理由：① 哨兵若没人跑就是**同一类死代码**（正是 ④ 的病）；② 接 `web_server` 的盘后事件要改
**在跑的服务宿主进程**，而 A12 的停更**不影响交易**（设计如此）⇒ 风险/收益不划算；
③ **不改退出码**——要不要升级成阻断闸归用户裁（「无生产者」那类做成阻断 = 把设计当缺陷）。
失败不静默：哨兵跑挂了会打印「**⚠️⚠️ 没跑成 —— 这是「没有传感器」，不是「数据正常」**」。

### ③ 自证
**真实库**（`python scripts/freshness_sentinel.py`，12:4x）：
```
🩺 市场时钟 = 2026-09-18（取自 stock_daily；已采集 400 个交易日）
  ✅ stock_daily / stock_daily_qfq / money_flow_daily / index_daily / block_trades
     / dragon_tiger / observation_auction / futures_daily        lag=0td
  ✅ observation_factor_pnl   max=2026-09-17  lag=1td
  ✅ valuation_daily          max=2026-09-17  lag=1td
  ℹ️  valuation_baostock_hist max=2026-09-08  lag=8td  (无每日生产者 · 设计如此)
  ℹ️  valuation_baostock_daily max=2026-09-15 lag=3td  (无每日生产者 · 设计如此)
  ✅ itick_daily              max=2026-09-19  lag=-1日（含节假日）
```
**坏样本**（合成库，`money_flow_daily` 落后 5 交易日）vs **好样本**：
```
⑤ freshness_sentinel.py —— 坏样本必须 FAIL
  坏样本 money_flow_daily: lag=5td severity=FAIL fails=['money_flow_daily'] rc=1
  好样本: fails=[] rc=0
  ✅ 坏 FAIL+rc1 / 好 PASS+rc0
```
另有 7 个 pytest 用例（`tests/test_freshness_sentinel.py`），含
`test_weekend_gap_is_not_stale`（**跨周末不得误报**，专门挡日历日口径的假阳性）
与 `test_no_producer_table_never_fails`（**设计如此的表不得判 FAIL**）。

### ④ 判据
`python scripts/freshness_sentinel.py --strict` → 真实库 rc=0（当前无「有生产者且落后」的表）；
合成坏样本 rc=1。`python scripts/check_pending.py` 输出里出现「🩺 数据新鲜度哨兵」段且 rc 不变。

---

## 6. 全量测试 · 我犯的错 · 需你拍板

### 全量 pytest
```
$ python -X utf8 -m pytest tests/ -q
498 passed in 25.53s
```
基线上报 460 passed。我在 4 个测试文件里**新增 36 例**（`test_backlog_status_parser` 17→24、
`test_lessons_gate_r_rules` 0→6、`test_checklist_extractors` 10→26、`test_freshness_sentinel` 0→7）。
**498 - 36 = 462 ≠ 460** ⇒ 差额 2 例来自**本会话其他 agent 的并行改动**（`git status` 显示
`src/web_server.py`/`src/data/sources/sina_client.py`/`scripts/*` 等 26 个文件被他人改动），
**不是我改的**。这一点我无法只凭自己的记录分离，如实标注。

### 我犯的错（3 条，都记在这里）
1. **第一版 ② 修法把 17 条修成 0 条**（用「围栏」这个**恰好采样到的**特征当判别式）。
   靠自证抓到。已写进 `lessons_gate.py` 注释与 §2。
2. **第一版 ④ 补丁静默失效**（`_fcroot` 空串 ⇒ 守卫跳过）。靠沙箱自证抓到。已补 fail-loud。
3. **我在注释里写了两个没量过的时刻**（`09-19 09:5x` / `10:0x`）——正是本项目的「计数/时刻必附来源」规矩。
   已改正为实测时刻 `09-19 12:4x`。**教训：写「实测 HH:MM」时就地取一次时间，别顺手编。**

### 需你拍板（4 项）
| # | 事项 | 我的建议 |
|---|---|---|
| **P1** | **「已授权 ≠ 已完成」**：① 修完后 `A7/A8`（状态 `✅ **已授权**`）会被 `_is_done` 判成**已完成**，从 `--open` 消失 | 建议**不动 `DONE_MARKS`**（动它是全局口径变更），改为**把 A7/A8 的状态写成 `🚧 已授权未做`**。**请你裁** |
| **P2** | `doc_consistency_check.py` 有**残余假阳性**：`docs/task-board.md:72` 与 `:97` 的 **`全量 461 passed`** 是**历史记录**（当时的真实值），而检查器把它当**活声明**判红 ⇒ 该检查器**当前 rc=1**，会挡住 `.md` 提交 | **我没有跑 `--fix`**——把 461 改成 498 会**篡改历史**（与 `finagent-memory-auditor-false-positive`「审计器说错 ≠ 文档错」同型）。建议二选一：**(a)** 给历史行加「(当时)」措辞，使其不再是声明点；**(b)** 让 `CLAIMS` 只认**最新**声明点。**请你裁** |
| **P3** | ⑤ 是否把哨兵**升级成阻断闸**（现在只报告，不改退出码） | 建议**先只报告**跑一两周；确认无误报再升级 |
| **P4** | 是否新增 `work-style-*` 记忆（「判别式必须来自全域，不能是恰好采样到的特征」） | 新增会改 `work-style` 计数 29→30 ⇒ 连带 `lessons-taxonomy` 3 处声明 + 重跑 `--fix`。**我未擅自新建**（多 agent 并行改文档时避免计数churn）。**建议由你决定** |

### 未做（明确声明）
- **⑤ 的写库接线**（补每日追加器）：**未做**，等用户确认（A12 原文即如此）。
- **① 的 `DONE_MARKS` 语义**：**未做**（P1）。
- **未提交任何 git 写**（红线）。
