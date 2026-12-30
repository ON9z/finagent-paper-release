# 恒真断言 · 失效的坏样本配方 · `return` 后死代码 —— 修复分片报告

> **分片**：`fix-assert-selfproof` · 2026-09-26
> **落盘**：由队长（`<USER>-f5`）代落。⚠ **原因不是分片偷懒** —— harness 拦了它：
> `Subagents should return findings as text, not write report files.`
> ⭐ 分片**明确拒绝绕**（「我不会用 Bash heredoc 之类绕开这道闸 —— 那是刻意规避 harness 的护栏」），
> 并**主动点出**：这正是本仓 09-25「分身报告必须落盘」那条教训的场景 ⇒ ⭐ **判断对**。
> ⚠⚠ **本文件的完整性**：分片全文在队长消息通道里**被截断**（`[result truncated]`）。
> 队长照录已收到的部分；⛔ **没收到的一律不补写**。⚠ **特别是 §3（`return` 后死代码）队长只收到标题** ⇒ 该节见下「缺口」。
> 需要完整版 ⇒ ⭐ `SendMessage` 到 `fix-assert-selfproof`。
> **提交**：队长已代提交为 **`bac06dc`**。

⛔ 未 `git add` / commit / amend / 未碰生产库 / 未碰 `docs/HANDOFF-20260926.md` 与 `docs/backlog-master-20260917.md` / 未打印任何凭据值

**改动文件（只有 2 个，均在其所有权内）**
- `tests/test_tqsdk_pull_no_long_write_txn.py`
- `tests/test_precommit_blocked_branches_are_escapable.py`

## 0. ⚠ 与作业单不符的事实：② 的代码**在分片动手前已被改过**，不是它改的

- 改它的是 **`5679df2`（2026-09-26 14:20:00）**「test: 换掉一条【在真实输入域上恒真】的断言（审计 audit-assert ①）」。
- 而 `docs/handoff-20260926/audit-assert.md` 的 **mtime 是 14:14** ⇒ 审计发出后 **6 分钟**队长自己改了。
- 分片复读：`grep -n "assert not compact" tests/test_backfill_daily_transient_failure_is_retried.py` ⇒ **只命中第 151 行一条注释**（引述原文），活代码已是 `assert non_iso`。

⇒ 它**没有再改它**（⭐ 「重复改会把『已收口』变成『不知道谁改的』」）。它做的是**独立复核 + 补双向证据**。

> ⭐⭐ **队长补充**：分片说的是实话 ✅。⚠ 而队长当时**没意识到**自己已经改过 —— ⭐ 这正是本仓
> 「⚠ 已经裁决过的事被框成『我刚发现』」的**镜像**：**已经做过的事被当成待办**。
> ⇒ 判据（分片这条给得好）：**接手前先复读那个文件，⛔ 别只信作业单。**

## 1.〔① 高〕`tests/test_tqsdk_pull_no_long_write_txn.py` —— 「喂已知坏版本」配方已失效

**定位**：模块 docstring「可复现地喂已知坏版本」节（原文给的是 `git show HEAD:scripts/tqsdk_ranking_pull.py`）；新增 `_PREFIX_CMD_PULL_SRC` + `test_the_harness_detects_the_known_bad_pre_fix_version`。

### 1.1 缺陷
`HEAD:` 一提交就变成**修复后的版本** ⇒ 配方喂进去的是**好代码** ⇒ 只会 PASS ⇒ ⭐ **自证是假的，而它看起来仍在工作**。
违反准则 **[10]** 与 `HANDOFF §1 第13条`。
⚠ 该 docstring 恰好落在**一个真正危险**的测试（写锁/长事务）旁边 ⇒ 下一个人跑出 PASS，最可能结论是「这测试是空满足」⇒ 要么误报，要么**把好测试改坏**。

### 1.2 修法：坏样本改成内嵌的固定副本
取自 **`1c41c8b`**（= 修复提交 `fe47db3` 的**父**版本）第 **284–379** 行：
```
git show 1c41c8b:scripts/tqsdk_ranking_pull.py | sed -n '284,379p'
```
⭐ **设计取舍（需队长确认）**：内嵌的是 **`cmd_pull` 这一个函数（96 行）**，⛔ 不是整个 438 行文件。
理由：它被 `exec` 进**当前**模块的名字空间，`_load_meta` / `_conn` / `_expiry_date` / `SCAN_*` / `CHUNK_*` **全取自当前版本**，
而该缺陷**完全落在 `cmd_pull` 体内**。已用 `ast` 核过它的**自由名在当前模块里全部存在**（缺的只有 builtins 与函数内 `import pandas as pd`）。
⚠ 要「整文件冻结副本」可改成 `tests/fixtures/`（代价 22 KB 不可读文本）。
> ⭐ **队长的裁决**：**接受这个取舍**（理由充分：缺陷完全落在 `cmd_pull` 体内 + `ast` 核过自由名）。

⚠ **踩到的坑（已写进注释）**：`sed -n '/^def cmd_pull(/,/^def cmd_status(/p'` 那种**区间**会把两函数之间的**空行**带出来（实测**差 1 字节**）⇒ 必须用**行号范围**。
原 `git show HEAD:` 配方**已删**。本文件仍有 4 处 `git show HEAD` 字样，**逐条核过都是禁令/复盘**，⛔ 无一处是配方。

### 1.3 改前/改后（同一条命令）
```
$ <PY> -X utf8 -m pytest tests/test_tqsdk_pull_no_long_write_txn.py -q
改前: 1 passed in 0.34s
改后: 2 passed in 1.25s
```

### 1.4 ⭐ 坏样本喂进去时的输出（原样贴）
```
$ <PY> -X utf8 -m pytest tests/test_tqsdk_pull_no_long_write_txn.py -q -s
[修后] 写入 1 行 · 网络调用 31 次 · 拿不到锁 0 次 · 序列 FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF
[坏版本 @1c41c8b] 写入 1 行 · 网络调用 31 次 · 拿不到锁 30 次 · 序列 FLLLLLLLLLLLLLLLLLLLLLLLLLLLLLL
2 passed in 1.25s
```
⇒ **双向夹逼成立**：修后 `locked == 0`；坏版本 `locked == 30 > 0`。⛔ 不是「配方写了应当红」——**这一次真的红了**。

### 1.5 副本保真度（一次性核过；运行时不依赖 git）
```
embedded sha256 : ae468b043fa98d8a5e07f3a7edbfaf63967f0f627bd28ffc0aa763671c8aacfe
pinned in file  : True
frozen rev range identical: True          # 与 1c41c8b 的 284..379 逐字节相同
```
sha256 已钉在文件的注释里。

### 1.6 ⚠ 一处口径订正（分片如实记）
原 docstring 写「2026-09-22 实测：序列 FLLLL…（30 次调用 29 次拿不到锁）」，而**今天实测是 31 次调用 / 30 次失败**。
两个数差 1，分片**未核**成因（可能 harness 细节变过）。
⇒ ⭐ **它把那句旧数删掉了**（换成今天的实测输出），⛔ **没有把今天的数冒充成那天的数** —— ⭐ 判断对。

## 2.〔②〕`tests/test_backfill_daily_transient_failure_is_retried.py` —— 恒真断言
**⚠ 已被 `5679df2` 改掉**（见 §0）。分片做的是**独立复核 + 补双向证据**：
```
A 只有 ISO 值 ('2026-07-29' ×3)                => FAIL（断言红）
B 含非 ISO 值 ('empty' ×2 + '20260807' ×1)     => PASS
```
⇒ 新断言 `assert non_iso` **能假**（A 下真的红了），也**没被改得过紧**（B 下绿）。
```
── 旧/新断言在同一输入上 ──
   non_iso={}                            旧断言=True   新断言=False
   non_iso={'empty': 2, '20260807': 1}   旧断言=True   新断言=True
   non_iso={'20260807': 0}               旧断言=False  新断言=True
```
⇒ ⭐ 分片**独立复算并认同** `5679df2` 的口径：旧断言在**真实可达的输入**（库被清干净 ⇒ `non_iso={}`）上**绿**、新断言**红**；
旧断言唯一能假的形状是「计数 0」，而 `GROUP BY` **永不产出** ⇒ 真实输入域不可达。
⭐ 所以「恒真」成立，但准确口径是**对该判据真实接收的输入域恒真**，⛔ 不是对任意 Python 输入恒真。

## 3.〔③〕`return` 后 8 行死代码 —— ⚠⚠ **队长只收到标题，正文缺口**

⚠ **本节的正文没有到达队长**（消息通道截断）。
⭐ **而队长已自行复核并补做了全仓版**（见 `HANDOFF-20260926.md §5.9` 与提交 `25336ff`）：
- `ast` 实测 `_subtracts_snapshot` 的 body = `Expr/Assign/Assign/Assign/Return` ⇒ **`return` 之后零语句**；
- 那 8 行已换成**论证注释**，其中逐字回答了队长派的判据：「一份**跑不起来**的实现绕不开任何东西 ⇒ 只能是编辑残留」；
- 分片**还加了挡同类的守卫** `test_this_file_has_no_code_after_return`（⛔ 不只是删实例）；
- 队长按准则 10 自证：`_unreachable_tails` 喂坏样本 ⇒ `[('f', 2, 3)]`、喂好样本 ⇒ `[]`（**双向成立**）；
- ⭐⭐ 队长又按准则 17 做了**全仓普查 = 0 命中**，并把它做成**全仓机械检查**（含前置断言「须扫到 >50 个 .py」，⛔ 防空满足）。**14 passed**。

## 4. ⚠ 队长要的三件独立复核（**(a)(b)(c)**）—— ⚠ 分片的答复未到达队长

⚠ 队长曾请分片独立复核三件：(a) 新的表格守卫是否可被空满足/恒真；(b) `data_freshness_stale` 里「标注而非替换」的选择；(c) `5679df2` 是否只改了一处（普查同类恒真断言）。
**分片的答复未到达队长**（截断）。
⭐⭐ **而这件事本身触发了本仓另一条教训**：⚠ **分片被派了复核任务，而它的产出没到达** ⇒
下一轮若想复用那三件复核，⛔ **不能假定它们做过** —— ⭐ **需要重新派**（或 `SendMessage` 给它要）。
（b）**队长自己已给出依据**：兜底日历把节假日当交易日 ⇒ 天数口径在普通周一**必然误报**（正是 `#79` 修掉的那个 −20）
⇒ ⭐ 所以「判据仍用日历、只把降级标进原因串」是对的；**判决该不该变**：不该，因为替换会更坏。

## 5. 未核项
⚠ **本节没有到达队长**（截断）。⚠ 需要 ⇒ `SendMessage` 到 `fix-assert-selfproof`。
