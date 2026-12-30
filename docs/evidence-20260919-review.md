# 独立复核 — 09-19 五项改动（复核员：非作者）

- 复核时刻：**2026-09-19 01:03:53**（本机）
- 复核范围：`git status` 工作区未提交改动中的 `backup_task.bat` / `src/agent/factor_researcher.py` / `tests/test_rejected_status_enum.py` / `docs/backlog-master-20260917.md` / `docs/lessons-taxonomy.md` + 新文件 `docs/backup-task-notes.md`
- 已按要求**忽略** `scripts/golden_test_generated.py`（非本次作者改动）
- 只读连接主库（`mode=ro` + `busy_timeout=5000`）；未改任何生产代码；未做 git 写；未执行 `backup_task.bat`
- 所有 N 条/N 个均附来源命令；**无「乘出来」的数**

---

## ① 宣称 1：`backup_task.bat` 只改了该改的 —— **成立**

### 判据 A：可执行行集合逐行对比（不是看 diff 上下文）

方法：剥掉 `REM` / `::` / 空行，只留**可执行行**，用 `difflib` 做集合级 diff（`n=0`，无上下文掩盖）。

```
HEAD cmd-lines 29
WT   cmd-lines 28
--- HEAD
+++ WORKTREE
@@ -16 +15,0 @@
-"C:\...\Python311\python.exe" -X utf8 "backfill_qfq_daily.py" --days 30 >> "backup_log.txt" 2>&1
```

**结论：29 → 28，净删 1 行，且删的正是他宣称删的那一行。没有任何其他可执行行被改动或删除。**

### 判据 B：新增行是否全是注释（防止「命令被注释掉」伪装成「加了注释」）

```
added lines: 22  removed lines: 7
added NON-comment lines: 0
removed NON-comment lines: 1
  !  "...python.exe" -X utf8 "backfill_qfq_daily.py" --days 30 >> "backup_log.txt" 2>&1
```

新增 22 行**全部是 REM/空行**；删除的 7 行里只有 1 行非注释。**没有命令被悄悄注释掉。**

### 判据 C：守卫逐个点到（点名清单，逐个实测计数）

| 守卫 | 位置（工作区行号） | 实测 |
|---|---|---|
| `cd /d` | 11 | 出现 1 次 |
| `if errorlevel 1` 失败块 | 12–15（echo+exit /b 1） | `errorlevel` 共 4 次 |
| `IS_TRADE` 交易日照守卫 | 29（set 0）/ 30（探测）/ 31（set 1）/ 33（`if "%IS_TRADE%"=="1" (`） | 出现 3 次 |
| **月初**判断 `(Get-Date).Day -eq 1` | 47–50（`collect_macro.py`） | 在 |
| **周五**判断 `DayOfWeek -eq 'Friday'` | 54–58（`backup_data.py --all` + `vacuum_db.py`） | 在 |
| `t3_daily.py` | 51 | 出现 1 次 |
| `>> "backup_log.txt" 2>&1` 重定向 | 全文件 | 出现 12 次 |

**月末（实为月初）与周五两个分支都在，语义未变。**

### 判据 D：行尾符未被动过（`git diff` 的 CRLF warning 是假警报）

```
HEAD crlf count 0 lf-only 43 len 3415
WT   crlf count 0 lf-only 58 len 4374
```

**HEAD 本身也是纯 LF**，工作区保持纯 LF。`git diff --stat` 打的 `LF will be replaced by CRLF` 是 working-copy/autocrlf 提示，**不是他引入的变更**。

> ⚠ 一处**文档记号**瑕疵（不影响结论）：他在注释里写「原来是 `.bat:26` 的 `backfill_qfq_daily.py` 行」，而 `docs/backup-task-notes.md:49` 写「原 `.bat` 第 24 / 26 行」。HEAD 里该行是**第 26 行**（工作区删除点在第 42 行位置）。两处笔记行号不一致，属笔误级。

---

## ② 宣称 2：文件已是纯 ASCII —— **成立**

自己实测（Python 3.11 逐字节扫，不信他的话）：

```
backup_task.bat bytes= 4374 nonascii= 0 []
  ascii-decode OK
```

**4374 字节，>0x7F 的字节 0 个，`bytes.decode('ascii')` 通过。**

补充（非违规，供知悉）：他**新建**的 `docs/backup-task-notes.md` 是 UTF-8，含 2488 个非 ASCII 字节（中文）。该文件是 `.md`，**不经 cmd.exe 解析**，无 codepage 风险；ASCII 红线只对 `.bat` 成立。他已把中文理据搬到此文件而非删除，符合其「MOVED, not deleted」声明。

---

## ③ 宣称 3：两条 INSERT 改用常量 + 参数绑定 —— **成立**

### 判据 A：占位符个数 vs 绑定元组元素个数（AST 实测，不靠肉眼数）

```
 function _record_failed
  @line 553 placeholders= 11 tuple_elts= 11 MATCH= True
 function run
  @line 618 placeholders= 10 tuple_elts= 10 MATCH= True   # 成功落库路径，未改动
  @line 601 placeholders= 11 tuple_elts= 11 MATCH= True   # _screening 拦截路径
```

**两条被改的 INSERT 都是 11 占位符 : 11 元素，无错位。**（第三条 10:10 是成功路径，本次未改，也自洽。）

### 判据 B：真 DDL + 真调用，实测落库值

方法：从**生产库 `sqlite_master` 逐字取出** `factor_hypotheses` 的 DDL（非手抄），建临时库，**真调** `_record_failed`：

```
ST_REJECT_SCHEMA = 'rejected@res:schema'
ST_REJECT_A4     = 'rejected@res:A4'
--- calling _record_failed for REAL ---
 row: [('__probe_schema__', 'size', 'rejected@res:schema', 'probe reason', 'probe', '{}')]
```

列序核对（列清单 = name,factor,params,direction,selection,horizon_days,rationale,**status**,**reject_reason**,**components**,semantic）：
落库结果中 `status='rejected@res:schema'`、`reject_reason='probe reason'`、`semantic='{}'` —— **与列序一致，未串位**。

### 判据 C：`_screening`（`run()` 内）的验证强度 —— **我自行降级声明**

他**没有**行为测试覆盖 `_screening`。我**无法**真跑 `run()`（需 LLM + `FactorBacktester` + 会写生产库），所以做了两件事：
1. **AST 静态核对**（上表 601 行 11:11）—— 真实依据，但**只是静态**；
2. 读码确认该 INSERT 的绑定序列为 `name, factor_col, params, direction, selection, horizon_days, rationale, ST_REJECT_A4, f"【作弊/冗余拦截】{why}", comp_json, semantic`，与列序逐一对应。

**验证强度：静态（AST + 读码），非执行。我没有让 `_screening` 的 INSERT 真正跑过一次。**

### 判据 D：他的测试是否「改绿掩盖缺陷」

`git diff tests/test_rejected_status_enum.py` 显示：`test_writer_and_migration_share_the_vocabulary` **只有 docstring 被改**（「写入侧解析出的值」→「**迁移侧**解析出的值」），**断言循环体一字未动**（仍迭代那 3 个迁移值）。**这是把一句不准确的 docstring 改准确，不是放宽断言。** 判定：**未掩盖**。

---

## ④ 宣称 4：全量测试 444 passed —— **成立**

```
444 passed in 31.27s
444 tests collected in 1.22s        # --collect-only 独立核对
```

含他新增的 8 个测试（`grep -c "^def test" tests/test_rejected_status_enum.py` = 8）。

> ⚠ **「444 passed」不等于「他的每条路径都被验过」**（见 ③C 与 ⑤D）：其中 `_screening` 这条**只有字符串邻近性断言**，通过与否与元组元数/顺序无关。

---

## ★ 新枚举值 `rejected@res:schema` 的穷举结论

**代码侧：安全 —— 无任何消费方静默掉进默认分支。文档侧：不安全 —— 两处闭集枚举已 stale。**

### 全部消费方逐一穷举（`grep` 全项目，且先 `ls` 确认对象存在）

| # | 消费方 | 位置 | 匹配方式 | 新值行为 |
|---|---|---|---|---|
| 1 | `_past_results_text` | `factor_researcher.py:379` | `st.startswith("rejected")` | ✅ 命中 |
| 2 | `report()` | `factor_researcher.py:658` | `status LIKE 'rejected%'` | ✅ 命中 |
| 3 | `_ALIAS`（CLI 别名→SQL） | `factor_researcher.py:657` | 静态白名单串 | ✅ `rejected` 别名覆盖 |
| 4 | `_resolve_rejected_status` | `factor_researcher.py:811` | 仅由 `set_status` 在**裸 `rejected`** 时调用 | ✅ 新写入**根本不经过**它 |
| 5 | `migrate_357_bridge.py` 三分 UPDATE | `:176-177` / `:180-181` / `:184-185` | **`WHERE status='rejected'` 精确匹配** | ✅ **不会被误改** |
| 6 | `migrate_357_bridge.py:192` 残留计数 | `:192` | 同上精确匹配 | ✅ 恒为 0，语义不变 |
| 7 | `family_wise._load_records` | `family_wise.py:54-56` | **`WHERE metrics IS NOT NULL`，从不按 status 过滤** | ✅ 无影响 |
| 8 | `family_wise` 渲染 | `family_wise.py` | `status` 仅存入 recs dict，**未被任何渲染分支读取**（grep 全文件仅 55/79/264 三处） | ✅ 无影响 |
| 9 | `factor_registry.py` | `:31` | 只有 `DB = MARKET_DB` 常量，**无 status 查询** | ✅ 无影响 |
| 10 | `memory_auditor.py` | — | `grep rejected\|factor_hypotheses` → **无输出**（文件已 `ls` 确认存在，17196 B） | ✅ 无影响 |
| 11 | `web_server.py` | — | `grep rejected\|factor_hypotheses` → **无输出** | ✅ 无影响 |
| 12 | CHECK 约束 / 闭集 DDL | — | 生产 DDL（`sqlite_master` 逐字）**无 CHECK** | ✅ 插入不可能被拒 |
| 13 | 前端 JS/HTML/TS 枚举映射 | — | `grep rejected@\|'rejected'\|"rejected"` → 仅命中 `scripts/_param_tuner.json`（参数调优缓存，与 `factor_hypotheses` 无关） | ✅ 无影响 |

**⇒ 直接回答：这个新枚举值在代码侧是安全的，不会在任何地方静默掉进默认分支。**

### 但文档侧两处「闭集枚举」已 stale（`grep -rn "res:schema" --include=*.md` → **无输出**）

1. **`.claude/skills/factor-researcher.md:66`** 枚举 `rejected@gen:backtest / @res:A1 / @res:A4 / @legacy` —— **缺 `@res:schema`**；
   同文件 `:67` 断言「**只有 A1(多闸门判决) 与 A4(作弊拦截) 会产生 `rejected`**」—— **此断言现已为假**（出现了第三个来源）。
2. **`docs/factor-357-migration-plan.md:36-46`** 是**规范级枚举清单**（6 个值），**缺 `@res:schema`**；`:49` 重复了同一句现已为假的断言。

**他本次编辑的两个 doc（`docs/backlog-master-20260917.md`、`docs/lessons-taxonomy.md`）都未把新值写入任何枚举清单。**（他改的 `backlog-master:29` 只是引用 `_record_failed` 行号。）

> 这正是记忆里 `finagent-skill-doc-drift` 的同型问题：**新引入的枚举值只改了写入侧，未回写引用该枚举的文档**。不产生运行时故障，但下一个读 skill 文档的人/agent 会再犯一次同样的「精确匹配」错。

---

## ⑤ 我新发现的问题

### A. 同一语义在两条路径上被打上**两个不同的来源标签**（中，设计不一致）

- 写入路径：schema 非法 / 回测崩溃 → **`rejected@res:schema`**（`ST_REJECT_SCHEMA`）
- 迁移路径：同因（`reject_reason` 含 `【schema非法】`）→ **`rejected@legacy`**

证据：`tests/test_rejected_status_enum.py:19-20` 把他**自己的**预期钉死为 `@legacy`：
```
(("【schema非法】horizon<3", None),                     "rejected@legacy"),
(("【回测崩溃】ValueError: x", None),                    "rejected@legacy"),
```
而 `_REJECT_SOURCES:806` 的注释也声明「metrics 为空且非作弊 **= schema 非法 / 回测崩溃**」→ `@legacy`。

**后果**：迁移前写的行说 `@legacy`，迁移后写的行说 `@res:schema`，**同一病根两个来源名**，下游按来源 group-by 会数出两类。

**可行的替代**（供决策，我不动手）：`migrate_357_bridge.py` **已经**在用 `reject_reason LIKE '%作弊%'` 识别 A4 —— 它同样有能力用 `LIKE '%schema%'` 识别 schema 类，把该分支从 `@legacy` 拆出到 `@res:schema`，两路径即统一。他选择了「只在注释里声明差异是有意的」，而非统一口径。

### B. 回归守卫 `test_no_bare_rejected_sql_literal_left` **是窄的**（中，实测）

正则：`VALUES\s*\([^)]*'rejected'`。我拿它**回打 HEAD 的 buggy 版本**与一个**假想的换行字面量**：

```
HEAD (buggy)   -> hits: ["VALUES (?,?,?,?,?,?,?,'rejected'", "VALUES (?,?,?,?,?,?,?,'rejected'"]
WORKTREE(fixed) -> hits: NONE
hypothetical next-line literal -> hits: NONE
```

**结论（两面都写）**：
- ✅ 它能抓住**历史那个确切形状**（同一行内 `VALUES(...'rejected'`）——2 处命中，守卫有意义；
- ❌ 它**抓不住**把 `'rejected'` 放在**下一行绑定元组**里的写法（实测 `NONE`）。而「裸值写回 SQL」的自然复发形态恰恰可能是元组形态。**守卫覆盖的是形状，不是类别。**

### C. `_REJECT_SOURCES` 其实是**死代码**，且其注释不实（低，但会误导后续维护）

`grep -rn "_REJECT_SOURCES" --include=*.py` 全项目**只有两处**：定义行 `factor_researcher.py:804`，和注释行 `:796`。**没有任何运行时消费方。**
`scripts/migrate_357_bridge.py` 的 import 只有 `json / sqlite3 / sys / pathlib` —— **它从不 import `_REJECT_SOURCES`**。

因此 `factor_researcher.py:803` 的注释「写入侧与迁移侧**共用**这一张表」**不成立** —— 两侧只是被一个「grep 迁移脚本文本」的测试**松耦合**住。该注释在 HEAD 就存在（非他引入），但他的新注释块 `:791-800` 建立在这个错误前提上继续论证「有意差异」，会强化误解。

### D. `_screening` 路径**无行为测试**，其测试是字符串邻近性断言（中）

`test_screening_path_binds_a4_constant` 的断言是：
```python
i = src.index("【作弊/冗余拦截】")
assert "ST_REJECT_A4" in src[i - 400:i]
```
它只要求常量字符串出现在理由串**之前 400 字符内**。**它无法发现**元组元数不符、顺序错位、或常量被放到别的槽位。**该路径的唯一元数证据是我做的 AST 静态核对（11:11），非执行。**

### E. 附带的范围扩张（低，已文档化，非缺陷）

`_past_results_text` 由 `elif m:` 改为 `if m:`。这**不只是**修枚举匹配，它还改变了「被否决行是否同时回喂 train 统计」的行为。他文档化了理由（17 行全部两者兼有），并有测试钉住。**属有意扩张，但已超出「修枚举」的最小范围**，提请知悉。

---

## ⑥ 我认为验证强度不足 / 未能验证的地方（明说）

1. **`_screening` 的 INSERT 从未真正执行过**（他和我都没有）。我只做到 AST 静态核对 + 读码。**无测试覆盖。**
2. **`run()` 端到端未跑**。需 LLM + `FactorBacktester` + 会写生产库，我在只读红线内**不跑**。故「跑一次 `run()` 后落库正确」**未被任何一方验证**。
3. **`--days` 推理：事实前提成立，但推理混了口径。**
   - 前提**已核实为真**：`backfill_qfq_daily.py:188` `p.add_argument("--days", type=int, default=750)`，`:201` 用 `args.days`；scheduler `src/web_server.py:1557` 跑**同一脚本**且**不传 `--days`** ⇒ 用 750。故「默认 750」无误。
   - **但 `--days 30` 与默认 750 不是同一回事**：750 ⊇ 30 只说明**深度/覆盖范围**是超集，不说明**频率/时效**等价。被删的那行是 `.bat` 里**每日 15:30、独立、更便宜**的一条执行路径；而 scheduler 那条：
     - 受 **20min 停滞检测 kill + 4h 超时**约束（`web_server.py:1540-1548`，注释自述 09-14 实测只写 115/6864 即卡死被 kill）；
     - 需先过 `while _post_market_running or _factor_pnl_running: time.sleep(30)` 闸门（`web_server.py:2438`），而 post_market 时长**无上界**（见记忆 `finagent-restart-window-unbounded`）。
   - **⇒ 判定**：删行本身有**独立且充分**的理由（双写者抢 WAL 锁，`web_server.py:2435-2436` 独立记载同一危害）；但「因默认 750 故不损失覆盖」这句推理**把深度当成了频率**，是**条件成立**而非等价。准确表述应为「覆盖深度不减，但失去了一个更便宜、更抗卡死的日频兜底路径」。

---

## 附：本次复核用到的原始命令（可复现）

```bash
# ① 可执行行集合 diff（剥 REM/空行）
python -c "用 difflib.unified_diff 对比 git show HEAD:backup_task.bat 与工作区文件的可执行行"
# ② ASCII 逐字节
python -c "open('backup_task.bat','rb').read() → 统计 >0x7F 字节数"
# ③ 占位符 vs 元组元数
python -c "ast.parse(factor_researcher.py) → walk execute() → sql.count('?') vs len(tup.elts)"
# ④ 真 DDL + 真调用
python -c "生产库 sqlite_master 取 DDL → 临时库 → fr._record_failed(c, {...}, 'probe reason') → SELECT"
# ⑤ 消费方穷举
grep -rn "_REJECT_SOURCES\|_resolve_rejected_status\|ST_REJECT" --include=*.py .
grep -rn "rejected\|factor_hypotheses" --include=*.py src/agent/memory_auditor.py src/web_server.py
grep -rn "@gen:\|@legacy\|@res:" --include=*.py .
grep -rn "rejected@\|'rejected'\|\"rejected\"" --include=*.js --include=*.html --include=*.json --include=*.ts .
grep -rn "res:schema" --include=*.md .
# ⑥ 迁移谓词
grep -n "UPDATE\|WHERE" scripts/migrate_357_bridge.py
# ⑦ 回归守卫回打
python -c "把该正则分别打到 HEAD 源码 / 工作区源码 / 假想元组形态"
# ⑧ 全量测试
python -m pytest tests/ -q          # 444 passed in 31.27s
python -m pytest tests/ -q --collect-only | tail -3   # 444 tests collected
# ⑨ 实库 status 分布（只读）
python -c "sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True)"
```

实库 status 分布（**2026-09-19 01:03:53**，只读）：
```
bare rejected count = 0
total rows = 17
LIKE 'rejected%' = 17
res:schema rows = 0     ← 新值尚未在库中出现（无人跑过 run()/_record_failed）
```
前次分布（同刻取）：`rejected@gen:backtest` 8 / `rejected@res:A1` 6 / `@gen:sandbox_runtime` 1 / `@gen:output_contract` 1 / `@gen:future_function` 1 = 17。
