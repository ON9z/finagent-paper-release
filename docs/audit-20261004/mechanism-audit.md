# 机制 / 教训 / 错误 审计报告

- **审计时刻**：2026-10-05 00:13（⚠ `date` 当场读；`git log` HEAD 同时读）
- **HEAD**：`1a15bee4`（2026-10-04 23:55）
- **触发**：用户指令 3 ——「经过 200+ 轮，检查机制、教训、错误等，是否存在拖累、效率、bug 等问题，更新优化：开源机制、反馈」
- **本报告只做审计 + 方案**，⛔ 未改任何代码 / 未写数据库 / 未动 4 个在飞文件
  （`docs/dead-factor-regime-symmetry.md`、`.snapshot.json`、`docs/structural-validation-report.md`、
  `generated_factors/accrual_neut.json`）
- **口径**：全部数字附【产生它的命令】；「实测」= 我当场跑出来的，「推断」= 我标了「未核/推断」。
  ⛔ 无证据的直觉不写。

### ⚠ 修订记录 R1（2026-10-05 00:4x）—— 订正初版 J1/B1 的**机制**

- **触发**：team-lead 报来一条【实测】发现（py-spy 抓到栈 + `EXPLAIN QUERY PLAN`），
  指出慢的根因是 `LEFT JOIN` 对 `stock_daily_qfq` **11,481,947 行**现建 `AUTOMATIC COVERING INDEX`。
- **我当场复算**（准则 02：转述必须复算）：✅ **team-lead 的机制对，我初版写错了。**
  - 初版 §2-1 / §4-B1 写「日期上界换成**字面量** ⇒ 1.0 s / **193×**」⇒ ⛔ **复现不出来**：
    同一 join 的**字面量绑定**形态实测 **191.42 s**（与 192.6 s 同量级）。
  - ⭐ 初版那个 1.0 s 对照，在 **join 查询上不存在**；**不含 join 的单表形态**才 0.0x s
    （`s` 单扫 **0.01 s** / `q` 单扫 **0.00 s**）⇒ ⛔ 那个对照**混进了 join 这个变量**
    （记忆 `work-style-constant-evidence-cannot-decide-the-change` / `...-proxy-...`：代理量当锚点会双向错）。
  - ⇒ §2-1、§4-B1、§5-A1 已按实测改写。**结论方向未变**（仍是本审计最贵的一条 ⇒ 仍要修），
    **修法改变**（⛔ 不是「内联日期」）。

### ⚠ 修订记录 R2（2026-10-05 01:15）—— B1 **已修**；本节「生产 DDL ⇒ 归人」的判词作废

- **触发**：核 `git log` 发现 `aa6677fb`（B1 修复）**早于**本报告最后一次改动（`ff30839f`），
  而报告仍把 A1/B1 记成**未做且归人** ⇒ 正是「已做完的还写着待做」那条腐烂（记忆 `work-style-decided-but-still-flagged-pending`）。
- **当场实测（准则 02：复算，⛔ 不转述 commit message）**：
  · `scripts/_check_qfq_completeness.py` 直跑 → **0.22 s**（rc=0；输出行与旧版**逐字同**：`09-30/09-29 = 0.8624`、`FAIL 2/10`）；
  · `tests/test_qfq_completeness_sql_equivalence.py` → **rc=0**；
  · `tests/test_deploy_freshness_gate.py`（commit 闸里调它的那条）→ **3.16 s / 5 passed**；
  · SessionStart 的 `scripts/check_pending.py` → **2.10 s**。
- **订正三处**：§4-B1 补 ✅ 已修 · §5 首段撤销「必须生产 DDL ⇒ 归人」（改用纯代码 ④） · §2-1 的两个成本数。
- ⚠ **一个归因存疑（未核）**：初版把 SessionStart 记成「≈192 s 卡在 qfq 的 join」，但
  `check_pending.py` **不 import** qfq 检查、自审计 HEAD **未改动**、实测 **2.10 s**
  ⇒ ⛔ 那个 192 s **不是这个文件**；⚠ 我不排除审计时刻另有环境因素（如库争用）⇒ 标**未核**，⛔ 也不当成已证伪。

---

### ⚠ 修订记录 R4（2026-10-05 —— B-1 完成 · A3/B-3 **动手前就已是完成态** · 拦截率分母订正）

- **触发**：用户**点名**了 `:352` 那批「可优化点」（逐字：「其余属于「可优化点变多」范畴 ⇒ **需用户点名才动**」）
  ⇒ 本轮点名 = 解冻事件①（人类明确指令）⇒ 下面四条按序复核。
- ⭐⭐ **最重要的一条：四条里【三条】在我动手之前就已经是完成态** ——
  根因 = 审计的**状态行从未随修复推进更新**（[[work-style-decided-but-still-flagged-pending]] 的镜像半）。
  ⇒ **判据 = 点名之后【先跑它自己写的判据】，再决定动不动手**（准则 01）：

| 条目 | 本轮实测状态 | 证据（可复跑） | 处置 |
|---|---|---|---|
| **A3**（修 B3：喂靶写进生产日志）| ✅ **已修** `dbcc67cb`（10-05 00:28）| `_feed_freeze_gate.py:29-30` 把 `FCG_REC_PATH` 指向 `tempfile.mkdtemp()`；**重跑该脚本 ⇒ `wc -l` 784→784 不变** | ⛔ 不重做 |
| **A4**（修 B5：名单分叉）| ✅ 已判「**无需执行**」（见 R3）| `scripts/_probe_a4_annotation_drift.py` | ⛔ 不重做 |
| **B-1**（修 B4：否定式失明）| ✅ **本轮做完**（本文件所在提交）| 见下方「B-1 交付」 | ✅ 做 |
| **B-3**（B6 的 ASCII 断言接回自动通路）| ✅ **已接线** `23fe4493`（10-05 00:48）| `git show HEAD:.githooks/pre-commit` 的 `for _grt` 名单含 `test_precommit_blocked_branches_are_escapable`；`core.hooksPath=.githooks` 实测生效；喂靶（给 hook 加一行 CJK）⇒ 变红 | ⛔ 不重做 |

- ⚠⚠ **拦截率订正（J2 的正题，改的是**分母**）**：§2-2 写的 **146/777 = 18.8%** 的**分母被污染** ——
  `777` 里含 **235 行喂靶会话记录**（B3 的遗留；⭐ 也就是**同一次审计里另一条**）。
  实测（`scripts/_probe_b1_feed_and_blast.py`，同日）：

```
日志总行 784 · 喂靶会话 235 · 真实会话 549 · 其中决策=block 且 code=block_main 55
⇒ 真实拦截率 = 55 / 549 = 10.0%      （⚠ 原 18.8% 高估 88%）
```
  ⭐ **结论方向不变**（闸确实过拦），但**量级要按 10.0% 用** —— ⛔ 别再把 18.8% 抄进任何下游。

- **B-1 交付**（本条是「事」不是「账本记录」，故可直接做）：
  1. `scripts/defect_claim_gate.py` 新增 `_claim_negated` / `_claim_words`（顾问裁定形状，见
     `docs/audit-20261004/deepseek-b1b3-shapes-20261005.md`），`main()` 的 `claimed` 改调 `_claim_words`。
  2. `tests/test_defect_gate_negation.py` —— **9 条断言**（设计集 / 留出集 / 对抗集三层 + 端到端 + 变形 + 形状漂移锁）。
  3. **接线**：`test_defect_gate_negation` 进 `.githooks/pre-commit` 的 `for _grt` 名单（**30 → 31**，`wc` 行计：
     `HEAD: 名单行数=30 · WORK: 31`；⚠ 同一件事我用正则数出 30，**两法不一致 ⇒ 以行计为准**）。
     ⭐ **接线 ≠ 生效（准则 09）—— 已直接量过**：拿**钩子自己那份名单**（从 `pre-commit` 文本抽取，⛔ 不手抄）
     跑它**同一条** pytest 命令 + `--junitxml` ⇒ **31 个 classname / 158 个 testcase / 失败 0**，
     且其中 `classname` 以 `test_defect_gate_negation` 结尾者**恰好 9 条**（= 我的 9 条断言）。
     ⚠⚠ **这一步前后我自己的量具错了两次，两次都是【假阴性】**（都靠「先打印分母/命中对象」当场抓住）：
     ① 抽取名单时**没剥行尾续行反斜杠** ⇒ 造出 **30 个「文件不存在」**的假象；
     ② 在 jUnit XML 里按 **`testsuite/@name`** 找 ⇒ 找不到（pytest 把模块名放在 **`testcase/@classname`**）
       ⇒ 打印出「⛔ 不在通路上」的**错结论**。⭐ 判据：**查不到时先换属性/换通路，再下否定结论**
       （[[work-style-field-may-exist-in-another-form]] 第二例）。
  4. **喂靶**（`scripts/_probe_b1_feed_and_blast.py`）：把 **B-1 之前那一版**闸（`git show HEAD:`）塞给新 9 条
     ⇒ **红 7 / 绿 2**（⚠ 其中 5 条是 `AttributeError` 的**结构性**红，真正的**行为性**红是 2 条：
     `test_end_to_end_matches_hook_entry` + `test_metamorphic_prefix_double_negation_blocks`）⇒ 断言**非恒真**。
  5. **爆炸半径（双向）**：真数据 549 条上 —— **放松 3 条**（旧拦→新放行）/ **收紧 0 条**。
     放松的三条**逐条已人读**，全部是**真假阳性**：
     `本轮无新增缺陷。` · `本轮未发现缺陷，一切正常。` · `检查完毕：没有缺陷。`
     ⚠ 口径：全部建在 `head = text[:180]` 窗口上 ⇒ 是**下界**，⛔ 不是全文真值。
  6. ⚠ **一处必须写下来的自纠**：第一版 `_claim_negated` **整句复用**了冻结族的 `_freeze_negated()`，
     而它另一半正是顾问**逐字禁止**的裸否定字（`未|没|不|非`）⇒ 实测 `不是没有缺陷。` 被判成 safe
     （**真断言被洗白**）—— ⭐ **是新测试当场抓到的**，不是我看出来的。

### ⚠ 修订记录 R3（2026-10-05 03:03）—— A4 **判定为「无需执行」**（⛔ 不是「没做」），附实测

- **触发**：接手时把 A4 当成本轮唯一可动的机制件。**动手前先量**（准则 01），量完发现**没有可移动的量**。
- **实测**（探针 `scripts/_probe_a4_annotation_drift.py`；⭐ **复用本仓已有解析器** `tests/test_precommit_guard_list_entries_exist.py::_guard_list_entries`，⛔ 不另写尺子）：

```
常跑名单条目数 : 30
注解行数       : 12      （去重后仍 12；无重复项）
注解里【不在常跑名单】的条目 : [] => 0
注解里【没有测试文件】的条目 : [] => 0
名单里【没有注解】的条目数 : 18
声明行 :295 : echo "  ${_grn} ran just now; the annotated ones below are the usual offenders, NOT the whole set:"
---- 喂靶（把一条注解改成假名）----
missing : ['test_bogus_zzz_nonexistent']
nofile  : ['test_bogus_zzz_nonexistent']
✅ 判据自证通过：喂靶后 missing/nofile 都恰好命中那一条
```

- ⭐ **判据自证（准则 10）**：把一条注解改成不存在的测试名后，两条判据**都恰好命中那一条**（脚本 rc=0 = 真实状态干净 **且** 判据对已知坏样本会红）。
  ⚠ 没有这一步，「0 漂移」与「正则写错 ⇒ 解析成空 ⇒ 也是 0」**打印完全相同** —— 而分母（`注解行数 : 12`）正是为此才一起打出来。

- **为什么这是「无需执行」而不是「待做」**：
  1. ⭐ **A4 要修的那个缺陷（B5 = 名单分叉 / 会腐烂的完整性断言）已经修掉了。**
     `23fe4493`（10-05 00:48，`6 insertions(+), 1 deletion(-)`）把 `:295` 的假断言
     `These twelve read no staged content; …` 换成了 **`${_grn}` 派生** + `the annotated ones below are the usual offenders, NOT the whole set`
     ⇒ **「12」不再出现在任何声明里**（它只剩「注解行的条数」，而那已被显式声明为**子集**）。
  2. **A4 自己那条判据（「消息项数随循环变」）要达成，只能新造一张 `$GATE_DESC` 手写表**
     ⇒ ⚠ 那是把同一种病（手写副本与真源分叉）从 12 行**搬到 30 行**；另一半可选做法（读 30 个 docstring）
     ⇒ ⚠ **推断（未实测）**：消息由 12 行变 30 行 **且**给提交路径再加一个子进程。
  3. ⭐ **判据（本仓既有规矩「修复必须先量出一个会变的数」）**：改完它变成几 —— **仍是 0 / 0**。
- ⭐ **声明面已查（口径不许写成「缺陷」）**：
  · **工件自己的规矩** = `.githooks/pre-commit:295` 那句**逐字**把那 12 行声明为**子集**
    （`the annotated ones below are the usual offenders, NOT the whole set`）⇒ 「12 是 30 的子集」**是设计如此**，⛔ 不是缺陷。
    另：`tests/test_precommit_guard_list_entries_exist.py:1-20` 的 docstring **只**声明它守【形状① `^test_[a-z0-9_]+$`】与【存在性② 有对应文件】两条，
    ⛔ **不含**「注解行必须与名单同步」这一条 ⇒ 那一条**从来不存在**，不是「丢了」。
  · **记忆库已查**：`~/.claude/projects/C--Users-<USER>/memory/` 下按 `pre-commit|precommit|名单分叉|守卫名单|注解|手抄` 检索，
    命中 28 + 5 个文件，⛔ **无一条**是就「12 行注解 vs 30 项名单」的既有裁决 ⇒ 本判定**不是重发现**，也未与既有结论冲突。
  · ⇒ 口径定为：**原审计命名的 B5 已由 `23fe4493` 关闭；A4 无需执行**。⛔ 不写成缺陷。
- ⚠ **本条的边界**：R3 只改本报告的 status 列与本块，**⛔ 未改 `.githooks/pre-commit` 一个字节**。
  依据是本节 `:352` 逐字：
  > 其余属于「可优化点变多」范畴 ⇒ **需用户点名才动**（⛔ 不构成解冻理由）。
  ⭐ 两条理由**指向同一处**（无权动 · 且无物可动）⇒ 不存在需要用户裁的冲突。

---

## §1 机制清单

### 1.1 自动入口（**只有这四条**能让机制自己跑）

| # | 入口 | 触发动作 | 内容 | 证据 |
|---|---|---|---|---|
| E1 | `.githooks/pre-commit` | **每一次 `git commit`** | 8 段守卫链（见 §1.2） | `git config core.hooksPath` → `.githooks` |
| E2 | `~/.claude/settings.json` → `hooks` | **SessionStart / Stop / UserPromptSubmit** | 6 条命令（见下表） | 读 settings.json 的 `hooks` 键 |
| E3 | Windows 计划任务 `schtasks` | 按时刻 | 20 条 `FinAgent_*`（3 条 Disabled） | `Get-ScheduledTask \| ? TaskName -like "FinAgent*"` |
| E4 | `~/.claude/scheduled_tasks.json`（durable cron） | REPL 空闲时 | 5 条一次性提醒 | `python -c "import json;..."` |

**E2 的 6 条命令（这是本仓最常跑的一批）**

| 事件 | 命令 | 实测耗时 |
|---|---|---|
| SessionStart | `scripts/check_pending.py` | **2.10 s（2026-10-05 实测）** · ⚠ 初版记「≈192 s 卡在 qfq join」存疑（该文件不 import qfq 检查、且自 `1a15bee4` 未改动，见订正 R2）|
| SessionStart | `scripts/backlog_status.py --open` | 193 ms |
| SessionStart | `scripts/lessons_gate.py` | 146 ms |
| Stop | `scripts/defect_claim_gate.py` | 见 §2-2 |
| Stop | gstack `timeline-stop-hook` | 第三方，未审 |
| UserPromptSubmit | `scripts/checklist_hook.py` | 86 ms（**每条用户消息都跑**）|

### 1.2 `git commit` 守卫链（E1，8 段）

| 段 | 内容 | 触发条件 | 实测 |
|---|---|---|---|
| 1 | 批量删除闸（>20 个 **且** >20%） | 每次 | ~0 |
| 2 | Gate A 表格矩形（`test_handoff_tables_are_rectangular`） | 暂存 `*.md` | ~1 s |
| 3 | Gate B 控制字节（`test_no_control_bytes_in_tracked_text`） | 暂存文本类 | ~1 s |
| 4 | **常跑守卫 27 项**（`for _grt in ...`，一次 pytest） | **每次（`if true`）** | **219–240 s** |
| 5 | fence_check `--strict` | 暂存 `*.md` | ~0 s |
| 6 | doc_consistency_check `--strict` | 暂存 `md/py` | 3 s |
| 7 | evals 双向夹逼 | 暂存 `evals/` | — |
| 8 | 写面审计 `audit_write_paths.py --no-save` | 暂存扫描类扩展名 | 5 s |
| 9 | 账本守卫 6 项 + 新行 id 形状 | 暂存 `docs/backlog-master-*` | ~2.3 s |

⚠ **第 4 段的 `if true` 是故意的**（`.githooks/pre-commit:161-173`：白名单闸会静默放过表外的一切）。
⇒ 初版记「每一次 commit 实付 ≈ 4 分钟，87% 是**一个测试**（§4-B1）」；⚠ **B1 修复后那个测试 = 3.16 s**
（`test_deploy_freshness_gate`，2026-10-05 实测）⇒ **该 87% 已消失**（⚠ 整套 hook 未重测，见订正 R2）。

### 1.3 常跑守卫 27 项

命令：`sed -n '179,205p' .githooks/pre-commit | grep -oE "test_[a-z_0-9]+" | wc -l` → **27**
（另有 6 项账本守卫 + 3 项单独调用 → hook 共点名 **36** 个测试文件。）

### 1.4 「无自动通路」的机制

| 口径 | 数量 | 命令 |
|---|---|---|
| **standing 守卫族**（`gate\|guard\|sentinel\|watchdog\|selfheal\|liveness\|health`，无 `_` 前缀 = 站立机制）| **16**，其中 **4 个零引用** | 见下方脚本 |
| 守卫族全部（含 `_` 一次性探针）| 37，其中 **16 个零引用** | 同上 |
| 机制命名脚本（再含 `probe\|watch\|audit`）| 120，其中 **67 个零引用** | 同上 |
| `tests/*.py` | **256**，其中 **145 个无任何自动通路** | 见下方脚本 |

**零引用的 4 个 standing 机制**（grep 全仓 —— `.githooks/ scripts/ src/ tests/ *.bat/ps1 settings.json`：
`audit_gate_decisions` · `probe_pre_gate_buy_face` · `probe_watchdog_postmarket` · `spike_overnight_momentum_gate`）

> ⚠ 说明：上表「零引用」是「**无自动通路**」的**下界**（一个脚本仍可被 agent 手打运行）。
> 「被引用」也 ≠ 在自动通路上（可能只被文档/注释提到）。两者都**不是**「可达性证明」。
> 判据脚本（可复跑）：对每个候选名 `grep` 全仓（Python `rglob`，⛔ 不经过 `head`），
> 命中集合为空 ⇒ 记「零引用」。

### 1.5 主要机制的最后修改时间（`stat -c %y`）

| 机制 | mtime | 机制 | mtime |
|---|---|---|---|
| `.githooks/pre-commit` | 2026-10-04 12:18 | `scripts/freshness_sentinel.py` | 2026-10-03 18:59 |
| `scripts/mechanism_self_service.py` | 2026-10-01 17:16 | `scripts/guard_coverage_probe.py` | 2026-10-03 02:30 |
| `scripts/check_pending.py` | 2026-09-30 07:19 | `scripts/backlog_status.py` | 2026-09-30 22:53 |
| `scripts/defect_claim_gate.py` | 2026-09-29 23:49 | `scripts/lessons_gate.py` | 2026-09-19 12:48 |
| `scripts/checklist_hook.py` | 2026-09-19 12:42 | `scripts/audit_write_paths.py` | 2026-09-20 13:48 |
| `scripts/doc_consistency_check.py` | 2026-09-29 13:28 | `scripts/fence_check.py` | 2026-09-18 23:05 |

---

## §2 拖累（**净消耗 > 净收益**）

### 2-1 ⭐ J1 — `stock_daily_qfq` 完整性判据：**≈192 秒 / 次**，而它是 SessionStart + 每次 commit 的必经

- **实测**：`_check_qfq_completeness.check(days=1)` = **192.6 s**（同一进程内计时）
- ⚠ **订正 R1**（见文首）：初版写「日期上界换成**字面量** ⇒ 1.0 s / 193×」——⛔ **那是错的**。
  当场复测：同一 join 的**字面量绑定**形态 = **191.42 s** ⇒ ⭐ **与日期上界无关**。
- ⭐ **真因（team-lead 先测出、我当场复算确认）**：`LEFT JOIN` 内侧
  `SEARCH q USING AUTOMATIC COVERING INDEX (code=?)` —— SQLite 每次执行对 `stock_daily_qfq`
  **11,481,947 行现建**一个 `code` 自动覆盖索引（库上虽有 `idx_qfq_code`，但它对 `code+date` **不覆盖** ⇒ 被弃用）。
- **隔离实测**（同库 · days=1 · 只读 · 分段计时）：
  | 变体 | 耗时 | 计划 |
  |---|---|---|
  | 只扫 `s`（**无 join**） | **0.01 s** | `SEARCH s USING INDEX ix_stock_daily_date (date>?)` |
  | 只扫 `q`（**无 join**） | **0.00 s** | `SEARCH q USING INDEX idx_qfq_date` |
  | **现状 join**（自动覆盖索引） | **192.6 s** | `SEARCH q USING AUTOMATIC COVERING INDEX (code=?)` |
  | join + `INDEXED BY idx_qfq_code`（**已有**的非覆盖索引） | **50.9 s** | `SEARCH q USING INDEX idx_qfq_code (code=?)` |
  ⇒ ⭐ **192 s 全部来自那个 join**；两端各自单扫都是 0.0x s。
- **复现命令**（只读，`mode=ro`）：
  ```
  python -X utf8 -c "import importlib.util,time; s=importlib.util.spec_from_file_location('m','scripts/_check_qfq_completeness.py'); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); t=time.time(); print(m.check(days=1, db='<EXCLUDED_DATA_ROOT>/database/market_data.db'), time.time()-t)"
  ```
- **它拖了谁**（两条通路，都实测）：
  1. SessionStart → `check_pending.py` → `freshness_sentinel.evaluate()` → 本判据
     （`faulthandler` 抓到栈停在这里；team-lead 的 py-spy 抓到同一栈）
  2. **每次 commit** → 守卫 #14 `test_deploy_freshness_gate` → 跑**整个 `check_pending.py`** → 同上
     ⚠ `tests/test_deploy_freshness_gate.py:44-45` 的 `_rc()` **无 `timeout=`**
     ⇒ 该扫描若真卡住，**整套 pytest 会永久挂起而 pytest 不报错**（3 个测试函数 / 4 次 spawn：`:51 :54 :60 :66`）。
- **净收益**：它确实**抓到过真缺口**（实测输出：`09-30 / 09-29 = 0.8624` ⇒ FAIL 2/10）——
  ⭐ 所以**不能删**，只能修（§5-A1）。
- **净消耗**：每次 SessionStart + 每次 commit ≈ 192 s。

### 2-2 ⭐ J2 — `defect_claim_gate`（Stop 钩子）：~~**拦截率 18.8%**~~ ⇒ ⚠ **订正为 10.0%（55/549）**，且判定**对否定式失明**（后者 ✅ 已修，见 R4）

- **实测**（`logs/defect_claim_gate_decisions.jsonl`，09-28 → 10-04）：
  ```
  python -X utf8 -c "import json;r=[json.loads(l) for l in open('logs/defect_claim_gate_decisions.jsonl',encoding='utf-8') if l.strip()];print(len(r))"
  ```
  → **777 条**：`block 146` / `pass 631`（**拦截率 18.8%**）
  → ⚠⚠ **订正（R4）**：这 777 里含 **235 行喂靶会话**（分母被污染）⇒ 真实 **549 条 · block 55** ⇒ **10.0%**
- **喂靶**（走真钩子路径，`FCG_REC_PATH` 指向 /tmp ⇒ 未污染生产日志）：
  | 输入 | 结果 |
  |---|---|
  | `本轮一切正常，没有需要报告的。本轮未发现缺陷。` | ⛔ **block**（假阳性）|
  | `检查完毕：没有缺陷。` | ⛔ **block**（假阳性）|
  | `没有任何失效/坏了的模块。` | ⛔ **block**（假阳性）|
  | `本轮发现一个缺陷：daemon 静默丢单。` | block（正确）|
  | `本轮无事，一切正常。` | pass（正确）|
  机制：`_CLAIM` 是**纯子串**匹配（`defect_claim_gate.py:59`），
  「没**有缺陷**」「**未发现缺陷**」里的子串「缺陷」照样命中
  ⇒ 闸的**理由文本**还写成「报告里出现了**「缺陷」这类断言**」—— 而报告说的是**反面**。
- **代价**：每一次假阳性 = 一次 Stop 被拦（agent 得补「设计文档已查 / 记忆库已查」+ `路径:行号` 才放行）。

### 2-3 ⭐ J3 — 机制自我服务（量大、且**已由本仓自己的量具测出**）

- **实测**（`python -X utf8 scripts/mechanism_self_service.py`，窗口 10-04 11:09 → 23:24，60 笔）：
  `MECH 39 (0.65)` · `TASK 4 (0.07)` · `UNJUDGED 17 (0.28)`
  ⇒ 工具自报「**UNJUDGED > 0.10 ⇒ 本次比例无效**」，但**下界结论不变**：
  **TASK 4 vs MECH 39**（`:210 ③ 二值判据 ⇒ ⛔ 不成立`）
- **实物证据**（`ls scripts/ | wc -l` = **786**；`git ls-files scripts/ | wc -l` = **575** 跟踪）：
  | 前缀 | 跟踪数 | 性质 |
  |---|---|---|
  | `_ask_deepseek_*` | **134** | 一次性外部咨询脚本（每题一份）|
  | `_probe_*` | 43 | 一次性探针 |
  | `_verify_*` | 21 | 一次性复核 |
  ⇒ **≈200 份一次性脚本已入库**，每次咨询/探针都新开一份文件，⛔ 无回收。
  ⚠ 这与 `MECH_FROZEN`（`docs/anchor/MECH-FROZEN.md`：「机制优化**不再**是一个默认任务源」）**方向相反**。

> **其他拖累（量到但排在 Top3 之后）**
> - SessionStart 的 `check_pending.py` 自述输出 **≈36 KB**，而 SessionStart 钩子只注入 **前 2 KB**
>   （该脚本自己在 `:847` 写明「折叠线以下的段每一轮都不会进上下文」）⇒ 末尾的「长跑哨兵 / 数据源到期」**每轮都看不见**。
> - `logs/` **1.4 GB / 93 项**（gitignored，但占盘）。
> - durable cron 5 条里 **2 条到期日 = 2026-09-23（已过期 12 天）仍在文件里**。

---

## §3 效率（结构性）

### 3-1 没有「全套绿」的强制 ⇒ 145 / 256 个测试**从不自动跑**

- **实测**：`tests/*.py`（去 `__init__.py`）= **256**；hook 点名 **36**；被同侪测试 import/subprocess 触发的 **≈31**；
  **其余 145 个没有任何自动通路**（判据脚本：对每个 stem `grep` 全仓 `.githooks/scripts/src/tests` + settings.json）。
- **无 CI**：`.github/` **不存在**（`ls .github/`）；无 `pytest.ini` / `tox.ini` / `setup.cfg`。
- **本仓早已知道**（`.githooks/pre-commit:457-458` 逐字：「this repo has NO "full suite must be green before commit" enforcement」）。
- ⇒ ⭐ **一条存在但不跑的断言 = 不存在**（记忆 `work-style-a-rule-not-on-a-path-is-not-a-rule`）——
  在**约 195 个测试文件**上**同时**成立。

### 3-2 同一个提交路径**重复跑一遍 SessionStart 全套诊断**

`test_deploy_freshness_gate.py:44` 的 `_rc()` = `subprocess.run(["...python","scripts/check_pending.py", *args])`
⇒ 每次 commit 都**完整**跑一遍 SessionStart 诊断（含 1.5 s 的 git 扫描、netstat、powershell、
`freshness_sentinel`、`longrun_sentinel`、`prereg_due_sentinel`、`post_deploy_verify`…）。
⚠ 且该 `subprocess.run` **无 `timeout=`**（`:44-45`，实测）⇒ 任一子步骤挂住即**整套挂住**。

> ⚠ **订正（2026-10-05，复算后）**：本条的**机制对、量级错**，照实改：
> · 该文件一共 **4 次**调用（不是「重复跑一遍全套」）：3 次带 `--require-fresh`，1 次不带。
> · 实测（同一次跑，逐个计时）：`--require-fresh --force-start-epoch 0` **0.20 s** ·
>   `--require-fresh --force-start-epoch <未来>` **0.12 s** · `--require-fresh --force-start-epoch not-an-int` **0.05 s** ·
>   **`--force-start-epoch 0`（不带 `--require-fresh`）1.69 s**。
> ⇒ ⭐ **只有第 4 次跑满全套诊断**（1.69 s / 20675 字节输出）；带 `--require-fresh` 的三次都在**判定为 STALE 时短路**返回（604–981 字节）。
> ⇒ 一次 commit 的真实成本 = **2.06 s**（其中 82% 是那唯一一次全跑），⛔ **不是「全套跑两遍」**。
> · ⚠ 所以 §5 档 B 的 B-2「去掉这个重复」**收益比初稿说的小得多**（顶多省 1.5 s），
>   而它要动的是「不带开关时默认行为」那条**用户裁决过的**语义 ⇒ ⭐ **判定：⛔ 不改**（一条有代价的测量，换掉一个没收益的改动）。
> · ✅ 真隐患仍在且**已修**：`subprocess.run` **无 `timeout=`** ⇒ 见下方 **B7**。

### 3-3 两份「守卫名单」已经分叉（文件自己的教训被它自己违反）

- 循环跑 **27** 项（`:179-205`），而**失败消息**只逐条描述 **12** 项（`:289-302`），
  与 `logs/gate_audit.json` 的 `gates`（12）对齐。
- ⚠ 而同一文件 `:511-517` 逐字写着：「when a rule is expressed as a token list in two places,
  each copy can be missing a different token」—— **它自己就是那个「两处名单」的实例**。
- 命令：`sed -n '289,302p' .githooks/pre-commit | grep -cE "test_"` → **12**。

### 3-4 手工口径 vs 自动口径的系统性分叉

- `mechanism_self_service.py` 自述「词表认不出任务面措辞 ⇒ 本器给的是**下界**」
  （同文档记：本器 0.67 / 手工 0.83 / 临时 grep 0.72 —— **三个口径三个数**）。
- ⇒ 现状是**两把尺子并存**，且**都**被当判据用（`:210③` 用工具口径，CLAUDE.md 用手工口径）。

---

## §4 bug（机制**自身**的缺陷）

> 编号 B1–B6 = **我确信的 6 条**。每条给：文件:符号 · 复现 · 预期 vs 实际 · 影响。

### B1 ⭐⭐ `_check_qfq_completeness.check()` 的 **LEFT JOIN 现建自动覆盖索引** ⇒ 192.6 s（⚠ 机制已订正 R1）

- **文件**：`scripts/_check_qfq_completeness.py:61-69`（`check()` 内的 join + `WHERE`）
- ⚠ **订正 R1**：初版把根因写成「标量子查询**废掉可用索引**」——⛔ **错**。
  `EXPLAIN QUERY PLAN` 实测：**两种形态的外层都**是
  `SEARCH s USING INDEX ix_stock_daily_date (date>?)`（⭐ **索引照用**，与日期上界无关）。
- **实测根因**：`SEARCH q USING AUTOMATIC COVERING INDEX (code=?) LEFT-JOIN` —— SQLite 为
  `stock_daily_qfq`（**11,481,947 行**）**每次执行现建**一个 `code` 自动覆盖索引。
  库上**已有** `idx_qfq_code`，但它对 `code+date` **不覆盖** ⇒ 被弃用。
  ⭐ 字面量绑定形态 = **191.42 s**（同量级）⇒ **与日期上界无关**。
- **预期**：判据 < 2 s · **实际**：192.6 s
- **影响**：**每次 SessionStart + 每次 commit**（§2-1）。**这是本次审计最贵的一条。**
- ✅ **已修（2026-10-05，`aa6677fb`）** —— ⛔ **不是**三条候选里的任何一条，是 **④ `MATERIALIZED` CTE 窗口预筛**
  （`scripts/_check_qfq_completeness.py:77-86`：`qwin AS MATERIALIZED (… 与 `s` 同一下界 …)` ⇒ 自动覆盖索引
  **只建在那个小窗口上**）。⭐ **纯代码，⛔ 不经生产库 DDL** ⇒ **不归人**（详见订正 R2 与「A1 详述」）。
  **实测**：`check(days=1)` **192.6 s → 0.22 s**；输出行**逐字不变**；回归锁 `tests/test_qfq_completeness_sql_equivalence.py` rc=0。
  ⚠ **保留原 `LEFT JOIN`**（⛔ 不拆两条单表计数）= 判据抓什么一个字没变，正是为避开候选 ② 的语义风险。

### B2 `anchor_handoff` 的「≤4 KB」守卫量的是 **LF 字节**，写盘却是 **CRLF** ⇒ 守卫被绕过

- **文件**：`scripts/anchor_handoff.py:187`（`text=src.read_text()` 通用换行→LF）、
  `:164-166`（`len(text.encode())` 比 4096）、`:237`（`dst.write_text(text)`）、`:236`（INDEX `bytes` 字段）
- **复现**：
  ```
  python -X utf8 -c "import pathlib;p=pathlib.Path('docs/anchor/handoff/000477.md');r=p.read_bytes();print(len(r), len(p.read_text(encoding='utf-8').encode('utf-8')), r.count(b'\r\n'))"
  ```
  → 盘上 **4117** / 内存 **4092** / CRLF **25**（⚠ 这三个数 2026-10-05 复算过，**逐字相符**）。
  **实测 477 个真块里 32 块盘上超 4096 字节**（超出 **3–35** 字节，占 **6.7%**）。
  ⚠ **订正（2026-10-05）**：本行初稿写的是「478 块里 33 块」。查清来源后，两个数各错在哪：
  · **478** 是 `docs/anchor/handoff/` 里的**文件个数** —— 但其中 `000008.md`（38353 字节 / 345 行，
    首行「归档：NOW.md 的 20 个历史追加块」）**不在 `INDEX.jsonl` 里**，也**不是一个「块」**
    ⇒ 它是一个**文件名空间被污染**的独立缺陷（归档件挤进了块目录），另计。
  · **33** = 32 个真超限块 **+ 那一个 34 KB 的归档件**。
  ✅ 真块数 = **477**（= `INDEX.jsonl` 行数，实测），超限 **32**。
  ⚠ 判据（可复跑）：读 `INDEX.jsonl` 数 `bytes > 4096` 的行；再列出「在盘上但不在索引」的文件名。
- **预期**：块 ≤ 4096 字节（「O(1) 的判据就是这一条」）· **实际**：Windows 下盘上多 = 行数 个字节
- **影响**：① 上限守卫对 >4096 的块**静默放行**；② `INDEX.jsonl` 的 `bytes` 字段**不等于**盘上大小 ⇒
  任何拿它对 `stat().st_size` 的对账**必然对不上**（正是记忆 `work-style-count-claims` 记的「字节数两口径」）。

### B3 `_feed_freeze_gate.py` 把喂靶记录写进**生产**判定日志 ⇒ 日志 37% 是测试 —— ✅ **已修（A3，`dbcc67cb`，见 R4）**

- **文件**：`scripts/_feed_freeze_gate.py:34-56,166`（**未设** `FCG_REC_PATH`）
- **复现**：
  ```
  python -X utf8 -c "import json,collections;r=[json.loads(l) for l in open('logs/defect_claim_gate_decisions.jsonl',encoding='utf-8') if l.strip()];f=('M1','M2','F3','F4b','F6');print(len(r), sum(1 for x in r if x['session'] in f), sum(1 for x in r if str(x['session']).startswith('PYTEST')))"
  ```
  → **777** 条中：fixture 会话 **235** + `PYTEST-*` **51** = **286（37%）**
- **预期**：喂靶/单测记录进临时文件（同类测试 `test_defect_gate_records_allowed_samples.py` **已**用 temp 路径）
  · **实际**：`_feed_freeze_gate.py` 直写生产日志
- **影响**：任何基于该日志的审计（拦截率、`would_have_blocked` 漏放抽样）**分母被污染**。

### B4 `defect_claim_gate` 判定对**否定式**失明，且理由文本说反 —— ✅ **已修（B-1，见 R4）**

- **文件**：`scripts/defect_claim_gate.py:59`（`_CLAIM` 纯子串）、`:673`（`claimed=[w for w in _CLAIM if w in text]`）
- **复现**：§2-2 的喂靶表（⛔ 未污染生产日志）。
- **预期**：`没有缺陷` 不该被读成「缺陷断言」 · **实际**：block，且消息称「报告里出现了「缺陷」这类断言」
- **影响**：Stop 钩子的**系统性误拦**（一次=一轮返工）。
  ⚠ 边界（照实）：若设计本意是「**否定式断言也要证据**」，那 block 可能是有意的 ——
  ⛔ 但**理由文本把它说成「出现了缺陷断言」**这件事**无论如何是错的**。

### B5 pre-commit 失败消息只描述 12 项，实际跑 27 项（名单分叉）

- **文件**：`.githooks/pre-commit:179-205`（27）vs `:289-302`（12）
- **复现**：§3-3 的两条命令。
- **影响**：当第 13–27 项中某一项变红，消息里**没有它的描述**（文件名仍由 XML 打出来）⇒ 读者按 12 项清单排查会漏。

### B6 钉住「hook 自身 ASCII-only」的那条断言**不在任何自动通路上** —— ✅ **已修（B-3，`23fe4493`，见 R4）**

- **文件**：`tests/test_precommit_blocked_branches_are_escapable.py:147`（`test_hook_does_not_gain_cjk_lines`，`CJK_BASELINE=25`）
- **复现**：该文件**不**在 hook 的 36 项内，也不被任何自动路径触发（§1.4 判据脚本）。
- **实测现状**：`pre-commit` 现有 **25 行 CJK**（= 基线，已用满）；该测试手动跑 `14 passed`。
- **影响**：hook 声明 `ASCII-only`，而**守住这条声明的唯一断言**只在「有人手跑全套」时才跑
  ⇒ 正好是 `MECH_FROZEN` / 记忆反复记的那一类（`.githooks/pre-commit:218` 也承认「not among the 12 guards」）。

### B7 ⭐（**2026-10-05 新增 · 已修**）自动通路上的 `subprocess` 调用**没有 `timeout=`** ⇒ 子进程挂住 = 整套 pytest **永久挂起且不报错**

- **文件（本笔修的 5 处，全部在 `.githooks/pre-commit` 的常跑名单上）**：
  `tests/test_deploy_freshness_gate.py::_rc`（4 次调用）· `tests/test_digest_citations_resolve.py:64`（`git ls-files`）·
  `tests/test_ops_docs_do_not_name_phantom_tasks.py:68`（**`powershell Get-ScheduledTask`**）·
  `tests/test_integration_debt.py::_git`（`git rev-parse/for-each-ref/rev-list`）·
  `tests/test_no_wrongly_closed_items.py`（两处跑 `scripts/audit_actions_queue.py`）。
- **复现**：对任一处在命令里制造阻塞（或子进程卡在网络/锁上）⇒ `subprocess.run` **无超时 ⇒ 永久阻塞**；
  ⚠ 而它**看起来像「正在跑」**（本仓最怕的形状）⇒ 一次 commit 会**无声地**卡死。
- **实测**：本仓 `tests/` 下 `subprocess.*` 调用共 **52** 处，其中**带 `timeout=` 的是 22**、**不带的是 30**。
  ⚠ 本笔把**自动通路上的 5 处**补齐（`git ls-files` 0.02 s · `audit_actions_queue.py` 0.25 s ·
  powershell 0.73 s · `check_pending.py` 最慢 1.69 s）⇒ 取 `timeout=120`（**~70× 余量**，与本仓既有口径一致：
  `test_prereg_due_sentinel_is_wired:93` / `test_ledger_tools_are_wired:66` / `test_mairui_pool_collectors:433` 都是 120）。
- **⛔ 明确没做的部分**（照实，防「半个修复」被读成「全修了」）：**剩下 30 处不带 `timeout=` 的没有动**，
  它们**都不在** pre-commit 常跑名单上（`test_git_commit_scoped*` / `test_lock_*` / `test_single_instance_lock` 等
  自建临时仓或自己管 `Popen` 生命周期）⇒ 卡住时**是可见的**（跑的人当场知道），而不是「每次 commit 无声卡死」。
  ⭐ 判据命令见文末附录 §附-**T**（含下界断言：名单解析不出 ≥25 项就报错，⛔ 防这条判据恒真）。
- **喂靶（准则 10）**：把 `TIMEOUT_S` 临时改成 `0.5` ⇒ 实测 **2 failed / 3 passed**（⛔ 非全红 ⇒ 非语法级破坏）：
  红的正是那条**真跑满全套**的 `test_plain_mode_still_reports_only`（1.69 s > 0.5 s），报出「**挂住**」；
  三条快调用（0.05–0.20 s）**照常绿** ⇒ ⭐ 这条守卫**有分辨力**，不是恒红。还原后 `sha256` 与改动前
  **逐字节相同**（`f9863f7f…`），复跑 **5 passed**。
- **影响**：把「**无声挂死**」换成「**响亮失败并报出是哪条命令、卡了多久**」。

> **未列入 B 的其他疑似（未核，明确标出）**
> - 27 项守卫里有 **6 项**（按关键词代理）看不出下界/非空断言：
>   `test_deploy_freshness_gate` · `test_bridge_rejects_survived_candidates` · `test_ledger_edit_insert_row_uses_table_width` ·
>   `test_scheduler_selfheal_is_wired` · `test_backfill_failed_source_is_visible` · `test_should_sell_bounded_fetch_wrapper_is_intact`
>   ⚠ 这是**关键词代理**，⛔ 不等于「真的没有下界」——**须逐个人读确认，我没有逐个读**。
> - `logs/gate_audit.json` 里因子闸 `4_pbo` 与 `6_mechanism` 在 `_probe_gate_pass_rates.json`
>   样本 **1152/1152 全过**（rate=1.0）⇒ **恒真嫌疑**，⚠ 未核（可能是设计如此）。

---

## §5 更新优化方案

> ⚠ 全部**未执行**（本任务只出方案）。⚠ 改机制前先对 `MECH_FROZEN` 判「是不是解冻事件」：
> ⭐ **B1 已修（`aa6677fb`，见 §4-B1）—— 用纯代码（`MATERIALIZED` CTE）拿下，⛔ 不需要那条生产 DDL**
> ⇒ ⚠ **订正本节初版**：「首选修法是持久覆盖索引 ⇒ 归人点名」**已不成立**，**B1 不构成待人的阻塞**（订正 R2）。
> 其余属于「可优化点变多」范畴 ⇒ 需用户点名才动（⛔ 不构成解冻理由）。
> ✅ **2026-10-05：用户已点名** ⇒ 解冻事件① 成立（逐字：「其余属于「可优化点变多」范畴 ⇒ **需用户点名才动**」
>   被用户以「**点名先**」直接触发）⇒ 复核结果见 **R4**（四条里三条【动手前就已修】，B-1 本轮做完）。

### 档 A — 低风险、可立即做（**可逆性好、判据当场可量**）

| # | 动作 | 影响文件 | 可逆性 | 判据（改完拿什么证明变好了） |
|---|---|---|---|---|
| A1 | ✅ **已做（2026-10-05，`aa6677fb`）** **修 B1**：用 **④ `MATERIALIZED` CTE 窗口预筛**（见「A1 详述」）—— **纯代码，⛔ 不涉生产 DDL** ⇒ **不再归人** | `scripts/_check_qfq_completeness.py:77-86` | `git revert aa6677fb` | 已达：`check(days=1)` **0.22 s**（< 3 s）且**输出行不变**（仍 `09-30/09-29 = 0.8624 FAIL`）；`tests/test_deploy_freshness_gate.py` **3.16 s / 5 passed** |
| A2 | ✅ **已做（2026-10-05，`93ca4509`）** **修 B2**：`_check_block` 改为对**即将写盘**的字节计时（落地为 `_disk_bytes()`，守卫与写入**同一个函数**产出），并让 INDEX 的 `bytes` = 盘上大小 | `scripts/anchor_handoff.py`（`_check_block` / `append` / `_disk_bytes`） | 小函数，可回滚（`git revert 93ca4509`） | 已落地为常跑测试 `tests/test_anchor_handoff_byte_caliber.py`（5 条，其中条 5 = `block.stat().st_size == index.bytes` 的现实锁；⚠ 重算后**现有 32 块**超标 ⇒ 新写的不再超标）|
| ~~A3~~ ✅**已修 `dbcc67cb`** | ~~**修 B3**~~：`_feed_freeze_gate.py` 开头 `os.environ["FCG_REC_PATH"]=_tmp` | `scripts/_feed_freeze_gate.py:34` | 一行 | 重跑该脚本后 `wc -l logs/defect_claim_gate_decisions.jsonl` **不变** |
| A4 | ⛔ **判定：无需执行（R3 附实测：注解 12 ⊂ 名单 30，漂移 0/0；且 `:352` 要求点名）** —— ⛔ 未改钩子。原方案 = **修 B5**：失败消息的描述**从名单派生**（遍历 `$GATE_DESC` 关联数组），⛔ 不再手抄 12 行 | `.githooks/pre-commit:289-302` | 纯文本段 | 加一项假守卫到循环、把消息改成派生 ⇒ 消息项数随循环变（**喂靶**）|
| A5 | ✅ **已做（2026-10-05）** **修 B7**：给**自动通路上** 5 处 `subprocess` 调用补 `timeout=120`（与本仓既有口径一致） | 5 个 `tests/*.py` | 纯加关键字参数，可回滚 | 附-T 的普查 ⇒ **自动通路上 WITHOUT timeout = 0**；喂靶：`TIMEOUT_S=0.5` ⇒ **2 failed / 3 passed**（有分辨力，⛔ 非全红）|

**A1 详述（⭐ **已采用 ④** · ①②③ 均未执行 · ⚠ ① 我未验）**

| 候选 | 做法 | 性质 | 实测 / 风险 |
|---|---|---|---|
| ① | 在 `stock_daily_qfq(code, date)` 建**持久覆盖索引** | **生产 DDL** ⇒ **归人点名** | ⚠ 我**未验**（建索引 = 写生产库，越界）；这是 team-lead 提的形状，机制上说得通（覆盖 ⇒ 免现建、免回表） |
| ② | 拆成两条**走现有索引的单表计数**：`tot` 取自 `stock_daily`、`hit` 取自 `stock_daily_qfq`，**不再 join** | 纯代码 | 实测各 **0.01 s / 0.00 s**；⚠ 需先验「`q.code` 无重复 / `q.code ⊆ s.code`」且 `16%` 排除口径两边一致（⛔ 否则语义漂移） |
| ③ | `LEFT JOIN stock_daily_qfq q INDEXED BY idx_qfq_code`（用**已有**的非覆盖索引） | 纯代码，最小改动 | 实测 **192.6 → 50.9 s**（仅 4×，⭐ **不够**，但因**非覆盖**需回表 11.5 M 次） |
| **④ ⭐ 已采用** | `WITH qwin AS MATERIALIZED (SELECT … FROM stock_daily_qfq WHERE date ≥ 同一下界)` 再 `LEFT JOIN qwin` | **纯代码**（需 SQLite ≥ 3.35；本机 3.45.1） | **实测 192.6 → 0.22 s**（`aa6677fb`）；⛔ 不动 DDL ⇒ **不归人**；保留原 `LEFT JOIN` ⇒ 判据不变 |

### 档 B — 需要更大改动（涉判定语义 / 测试架构）

| # | 动作 | 影响文件 | 判据 |
|---|---|---|---|
| ~~B-1~~ ✅**本轮已修** | ~~**修 B4**：给 `_CLAIM` 命中加**否定式排除**（复用 `_freeze_negated()` 形状，⛔ 别另造一份）~~ ⚠ **这一句里的处方已被顾问推翻**（它另一半是裸否定字）⇒ 实做见 R4 · `docs/audit-20261004/deepseek-b1b3-shapes-20261005.md` | `scripts/defect_claim_gate.py:59,673` | 喂靶三条否定句 **pass**、正例 **block**；`--selftest` 双向可红 |
| B-2 | ✅ **`timeout=` 那半已做（2026-10-05，`7fd963cc`，见 A5/B7）**；⛔ **「去掉 §3-2 的重复」那半【判定不改】**：复算显示一次 commit 的真实成本只有 **2.06 s**（⛔ 不是「全套跑两遍」，见 §3-2 的订正），顶多省 1.5 s，而要动的却是「**不带开关时的默认行为**」那条**用户已裁决过**的语义 ⇒ ⭐ 不值得 | ~~`tests/test_deploy_freshness_gate.py:44-45`~~、`scripts/check_pending.py` | 已做部分：喂靶 `TIMEOUT_S=0.5` ⇒ **2 failed / 3 passed**（有分辨力）；不改部分：⛔ 无判据（**判定不做**）|
| ~~B-3~~ ✅**已修 `23fe4493`** | ~~**接回一条自动通路**给 B6 的 ASCII 断言 + 让「全套」有入口（⛔ 不是新建闸，是**接线**：加进 hook 的 36 项或建一个 `run_all_tests` 脚本 + 一个「它跑过」的哨兵）| `tests/`、`.githooks/pre-commit` | 故意加一行 CJK 到 hook ⇒ 某次 commit 变红 |
| B-4 | ~~**合并两个口径**（§3-4）：把手工口径**固化进** `mechanism_self_service.py`（扩词表**只加**任务面落点措辞，并**同时**打印扩表前后的数）~~ ⛔ **本条已作废（2026-10-05）—— 它与一条【用户批准过的】规矩直接冲突** | ~~`scripts/mechanism_self_service.py:70-81`~~ | ⛔ **不执行**：见下方「B-4 作废理由」 |

#### ⛔ B-4 作废理由（2026-10-05，逐字引原文，⛔ 不引我自己的概括）

`CLAUDE.md`（**用户 2026-09-29 点名四问后定的运行纪律 · 本仓自动加载**）：

> `:77` 「⛔ **⛔ 不许为了让它好看去扩词表** —— ⭐ 判不出就 **列出来给人读**（那才是诚实）✓」
> `:118` 「· `UNJUDGED` 仍 >10% 或与人工复核差 >2 倍 ⇒ **修量具是错的** ⇒ 该量具**退役**，不用于决策」

⭐ 而 B-4 的动作**逐字就是**「扩词表」（「扩词表**只加**任务面落点措辞」）⇒ **与 `:77` 直接冲突**，
⚠ 且 B-4 的判据（「`UNJUDGED ≤ 0.10`」）正是 `:118` 明写**不许拿来做决策**的那个量。

⚠ **为什么这条值得单独写下来**（而不是悄悄删掉 B-4）：
⭐ 本仓记过反过来的形状 ——「**一个错的『不做』理由比错的『做』理由活得久**（没人会去执行它、也就没人撞上它）」
⇒ ⛔ **反过来同样成立**：一个**与用户规矩冲突的「做」理由**，只有**真去执行它的人**才会撞上；
  而 B-4 的措辞很有说服力（「合并两个口径」听起来是好事）⇒ 下一轮很可能照做，并在**用户已经裁过的领域里**动手。
⇒ ⭐ 正解已经存在于 `:76-77`：**判不出就列出来给人读**（工具打「本次比例无效」+ 逐条列标题原文），
  ⛔ 不是把词表调宽让数好看。

### 档 C — 建议**删除 / 回收**（按「删守卫四判据」逐条判）

> 四判据 = **不可达 / 不可表示 / 被替代覆盖 / 回归证伪**（满足其一才可删）。
> 逐条判了才动；答不出就**保留**。

| 对象 | 满足的判据 | 建议 | 备注 |
|---|---|---|---|
| `.githooks/pre-commit` 的 **12 项手抄描述** | **被替代覆盖**（循环里的 **30** 项就是真源，⚠ 初稿写 27，现已由 `_grn` 派生） | 删手抄、改派生（= A4）| ⛔ 不是删消息本身 |
| `scripts/` 里 `_` 前缀一次性脚本（`_ask_deepseek_*` 134 + `_probe_*` 43 + `_verify_*` 21） | ⚠ **答不出**「被替代覆盖」——每个记录了一次具体咨询/探针 | ⛔ **先不删**；先做一次**普查 + 归档**（移到 `scripts/archive/` 或加 README 索引），⭐ 回收目标 = 786→ 明显下降**且不影响任何自动通路** | 判据脚本：删后 `pytest` 全绿 + 上述 §1.4 零引用数下降 |
| `logs/` 1.4 GB | **不可达**（gitignored、且无消费者读历史）| 归档/清理到保留 N 天 | ⚠ 先确认无脚本读旧日志 |

### 优先执行 Top 3（我的建议）

1. ✅ **A1（修 B1）已于 2026-10-05 做完（`aa6677fb`）** —— **192.6 s → 0.22 s**（实测），
   ⭐ 用纯代码 **④ `MATERIALIZED` CTE 窗口**，⛔ **不需要生产 DDL ⇒ 不归人**（订正本节初版）。
2. ~~**A3 + A2（修 B3 / B2）**~~ —— ⭐ **A2 已于 2026-10-05 做完（`93ca4509`）**；
   ⚠ **A3（修 B3）未做，且不宜照 A3 的字面做**：顾问判「清那 286 行历史喂靶记录 = 动**生产**判定日志
   ⇒ 归人」；更根本的修法是**要求喂靶行带证据槽**（另计）。见 `docs/audit-20261004/deepseek-b2b4-shapes-20261005.md`。
3. **B-1 + A4（修 B4 / B5）** —— 治掉 Stop 钩子的系统性误拦 + 名单分叉。
   ⚠ **B5 的一半已于 2026-10-05 做掉**（`23fe4493`：那个会腐烂的「These twelve」改由 `${_grn}` **派生**，
   并声明下面是**子集**，⛔ 未重写 12 行注解 = 未做 A4 的完整形态）；⚠ **B4 未做**（需 80 行回放集，形状已问过顾问、尚未落地）。
4. ✅ **A5（B7，新立）** —— **2026-10-05 做完（`7fd963cc`）**：自动通路上 5 处 `subprocess` 调用补 `timeout=120`。
   ⚠ 本条**不在初稿的 Top-3 里**（审计初稿没抓到它）⇒ 它是我在**动手量 §3-2 时**才撞见的那个形状（先量再改，准则 01）。
5. ⛔ **B-4 作废**（与 `CLAUDE.md:77` 的「不许扩词表」直接冲突）· ⛔ **B-2 的「去重复」半判定不改**（收益 1.5 s，代价是动已裁决的语义）——
   两条都见上方各自的作废/判定块。⭐ 这两条**不再需要执行**，⛔ 下一轮别再照初稿做。

---

## 附：本次审计用到的判据命令（可复跑）

```bash
# 常跑守卫项数（⚠ 2026-10-05 订正：本行原写 27 ⇒ 现为 30；⛔ 别按行号数，
#   行号会漂 —— 用本仓自己的解析器 tests/test_precommit_guard_list_entries_exist.py::_guard_list_entries）
python -X utf8 -c "import importlib.util as u,pathlib;s=u.spec_from_file_location('m','tests/test_precommit_guard_list_entries_exist.py');m=u.module_from_spec(s);s.loader.exec_module(m);print(len(m._guard_list_entries(pathlib.Path('.githooks/pre-commit').read_text(encoding='utf-8'))))"   # 30（⚠ 本行已原样跑过）
sed -n '289,302p' .githooks/pre-commit | grep -cE "test_"                              # 12（⚠ 消息里手写的注解条数，⛔ 已显式声明为「子集」）
# 计时间
python -X utf8 -c "import importlib.util,time;s=importlib.util.spec_from_file_location('m','scripts/_check_qfq_completeness.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m);t=time.time();print(m.check(days=1,db='<EXCLUDED_DATA_ROOT>/database/market_data.db'),time.time()-t)"   # 192.6s
# qfq 隔离：只读 mode=ro，分段计时（脚本在 logs/tmp/，见 R1）
python -X utf8 -u logs/tmp/_probe_qfq_plan2.py      # 191.42s（字面量绑定形态）· EXPLAIN 两种形态
python -X utf8 -u logs/tmp/_probe_qfq_isolate.py    # s 单扫 0.01s / q 单扫 0.00s / INDEXED BY idx_qfq_code 50.9s
# handoff 字节口径
python -X utf8 -c "import pathlib;p=pathlib.Path('docs/anchor/handoff/000477.md');r=p.read_bytes();print(len(r),len(p.read_text(encoding='utf-8').encode()),r.count(b'\r\n'))"  # 4117 4092 25
# 判定日志污染
python -X utf8 -c "import json;r=[json.loads(l) for l in open('logs/defect_claim_gate_decisions.jsonl',encoding='utf-8') if l.strip()];f=('M1','M2','F3','F4b','F6');print(len(r),sum(1 for x in r if x['session'] in f),sum(1 for x in r if str(x['session']).startswith('PYTEST')))"  # 777 235 51
# 死计划任务
powershell -NoProfile -NonInteractive -Command 'Get-ScheduledTask | ? {$_.TaskName -like "FinAgent*"} | % {$i=$_|Get-ScheduledTaskInfo; if($_.State -ne "Disabled" -and -not $i.NextRunTime){"$_"}}'  # 5 条
# 机制自我服务率
python -X utf8 scripts/mechanism_self_service.py | head -6
```

### 附-T：B7 的判据（自动通路上的 `subprocess` 调用有没有 `timeout=`）

> ⚠ 为什么不用 `grep`：本仓大量调用是**多行**的，`timeout=` 常写在续行 ⇒ 按行 grep 会把「已有 timeout」
> 误报成「没有」（实测我第一版 `grep -v "timeout="` 的清单里，`test_defect_claim_gate.py:41/80/92`
> 其实**都有** `timeout=`，只是写在第 43/82/94 行）⇒ ⭐ 必须用 AST。
> ⭐ 下界断言在那儿（`>= 25`）：名单解析塌了这条判据会**响亮失败**，⛔ 不是恒真地全绿。

```bash
python -X utf8 - <<'EOF'
import ast, pathlib, re
R = pathlib.Path('.').resolve()
H = (R / '.githooks/pre-commit').read_text(encoding='utf-8')
m = re.search(r'for _grt in(.*?); do', H, re.S)
listed = set(re.findall(r'test_[a-z_0-9]+', m.group(1))) if m else set()
assert len(listed) >= 25, 'guard list collapsed: %d' % len(listed)   # 下界：防这条判据恒真
bad, tot = [], 0
for p in sorted((R / 'tests').glob('*.py')):
    if p.stem not in listed:
        continue
    try:
        tree = ast.parse(p.read_text(encoding='utf-8'))
    except SyntaxError:
        continue
    for n in ast.walk(tree):
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and isinstance(n.func.value, ast.Name) and n.func.value.id == 'subprocess'
                and n.func.attr in {'run', 'Popen', 'check_output', 'call', 'check_call'}):
            tot += 1
            if not any(k.arg == 'timeout' for k in n.keywords):
                bad.append('%s:%d' % (p.name, n.lineno))
print('guards on the auto path: %d files | subprocess calls: %d | WITHOUT timeout: %d' % (len(listed), tot, len(bad)))
for s in bad:
    print('  -', s)
EOF
# 2026-10-05 实测（本笔修完之后）：30 files | 9 calls | WITHOUT timeout: 0
# ⚠ 全仓（不只是自动通路）同口径 = 52 calls，其中带 timeout 22 / 不带 30 —— ⛔ 那 30 处本笔【故意】没动，理由见 B7。
```
