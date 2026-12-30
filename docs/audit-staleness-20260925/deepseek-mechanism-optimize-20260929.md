# DeepSeek 咨询（2026-09-29）：机制优化（臃肿/冗余/失准）· 生产并发决策 · 教训→机制 · 开源交付

> ⚠ 提问已**抽象化**（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。
> ⚠ 用户 2026-09-28/29 逐字：「**把详细内容问 deep seek，再结合你的深度思考，并处理解决**」
>   ＋「**相关优化更新等，问 deep seek**（还有利用开源，网络搜索，开源）」。
> ⚠ 按用户永久新规「**问 DeepSeek 要给全**」：技术事实**全部给**。

## 我的提问（全文）

> ⭐ 直接给最终答案：只给结论与可执行判据，⛔ 不要长篇推理过程（推理会吃掉预算导致你答不出来）。
> 
> 【背景】单人 A 股量化系统（本机 Windows + SQLite），已连续自动化推进多日。
> 它的「机制」= 一整套**自动守卫**：数据新鲜度哨兵 · 提交前钩子（3 道）· 缺陷断言闸门（Stop 钩子，
> 含 4 个子闸）· 持仓/账本状态机 · 各种一次性审计脚本。**没有外部 CI**，单人维护。
> 
> ════ 决策 ①：「生产上那两条命令」能不能跑（⚠ 这是我最需要你裁的）════
> **背景**：有两件已定的生产改动（建一张新表 + 跑一次回补），各是一条命令，都是**写同一个 SQLite 库**。
> **约束**：此刻**有一个长跑回补进程正在写同一个库**（预计还要 ~30 分钟跑完）。
> **本仓已付代价的历史**（逐字，不是推测）：
>   · 一次并发写导致某表**连续 3 个交易日静默缺行**（缺口 ~68% 宇宙），根因是「未捕获的锁异常中止整轮」；
>   · 另一次带 `--days 5` 的回补**撞上另一个回补进程的写事务**，整轮中止，只写到 2230/6881；
>   · 本仓另有一条教训：「**长事务跨网络 I/O 会饿死写者**」——判据是「`commit()` 的位置 = 写锁持有时长」。
> **已知技术事实**：这两个进程都已设 `busy_timeout`（一个 120s、另一个 30s）；
>   回补是**逐 code 小块提交**（不是长事务）；新表建表是一次 DDL（极短）。
> 【问题 1】在该约束下，最优解是：**(A) 等它跑完再跑那两条** / **(B) 现在就插空跑** /
>   **(C) 只跑建表、回补等** / **(D) 别的**？⭐ 给**判据**（一条可复跑的查询/命令），
>   ⚠ 并给「**为假条件**」：什么观察会证明你选的那条是错的。
>   ⚠ 特别请判断：**「已设 busy_timeout」是否足以免掉并发风险**？若是，为什么历史那次仍然丢数据？
> 
> ════ 决策 ②：**机制优化**（⭐ 用户点名的「最重要的」）════
> **用户原话**：「优化目前机制，提高机制运行的**效率、准确度、缩短时间**等（**臃肿冗余适配度等等我有遗漏**）」。
> **实测存量**（我现算的，⛔ 不是印象）：脚本目录 **362** 个 `.py`；测试目录 **224** 个 `.py`
> （其中 **38** 个名字含 guard/gate/sentinel）；账本 **4,923 行**；跨轮锚点 **11,940 行**；
> 脚本目录里有**大量 `_` 前缀的一次性脚本**（`_audit_*` `_check_*` `_probe_*` `_feed_*` `_ask_*` …）。
> **⭐ 我刚踩的一个活标本（请以此为例判我的方法对不对）**：
>   今晚我给「某表同日行数完整性」加了一道新闸（阈值 0.95）。
>   ⚠ 事后才发现：**仓库里早就有一个专门做这件事的脚本**，而它**已经把阈值校准到 ~0.995**，
>   并逐字记着「**0.95 会把 2.7% 的【常态】当正常，而它恰恰是本条要抓的那种缺口**」。
>   ⇒ ⭐ 我加的是**第 3 道同类检查**，阈值**未校准**，而且我连**喂靶样本都选错**了
>   （我用 0.99 当"好样本"，按校准判据它该 FAIL）。
> 【问题 2】⭐ 怎么**系统地**找出机制里的「臃肿 / 冗余 / 失准 / 低效」？
>   请给**可执行的判据或查询**（⛔ 不要给「定期 review 一下」这种不可执行的建议）。
>   ⚠ 特别请给「**同类判据重复**」的**检测法**（我怎么机器地发现「同一件事有三处判据」？）
> 【问题 3】⚠ **删除是危险的**（本仓一条教训：「治长度不能做成删内容；削减默认手段是分层，不是移除」）。
>   ⇒ 请给「**分层/隔离/降级**」的可执行形状，替代直接删。
> 【问题 4】⭐ 请给一个**优先级判据**：在「准确度 / 时间 / 臃肿」三者冲突时，先动哪个？
>   并给「**动完怎么证明它变好了**」（可复跑的数）。
> 
> ════ 决策 ③：**教训 → 机制**（把它落成代码，⛔ 不是只写文档）════
> **背景**：这个系统积累了大量「教训」（行为准则），做法是把每条教训落成一个**可执行守卫**。
>   **已知的一个失效形状**（逐字，实测过）：
>   · 一个「冻结断言闸门」要求「断言某进程卡住前必须先跑 py-spy」，但它有**配额**（每会话 3 次），
>     用完后**全程静默** ⇒ 我当天反复断言「进程冻结」而**一次 py-spy 都没跑**；
>   · 另一个闸门的【出口】能被【它要拦的那句话本身】满足（自满足洞）。
>   · 且：**误拦有痛感、漏放无痛感** ⇒ 只加形状补丁的闸会**系统性只治误拦**，在静默中退化。
> 【问题 5】⭐ 「把一条教训落成机制」的**判据**是什么？（⚠ 什么教训该落成代码，什么只该写文档？）
>   请给**决策规则**，⛔ 别给「重要的就落」。
> 【问题 6】⚠ 怎么让**闸自己不会静默退化**？请给可执行形状（⛔ 不要「定期检查」）。
> 
> ════ 决策 ④：**开源交付**（我要把上面这些更新到一个公开仓库）════
> **背景**：一个公开的「Agent 协作失效模式 + 机制」仓库（已有 24 条准则，每条有中英对偶）。
>   **交付形状**：改一条准则要动 **6 个文件**（准则正文×2语言 / CHANGELOG / 版本常量 / 提交钩子清单 / README 三语版本声明），
>   然后**跑一个同步命令**重写派生块。⚠ 且这个仓库**必须保持厂商中立**。
> 【问题 7】⭐ 一次「release」的**最小完备清单**是什么（⛔ 不许漏文件）？
>   请给**可执行的核对顺序**（我怎么机器地证明「没有漏」）。
>   ⚠ 特别请判断：**「新 release 的说明文本」**该包含哪些字段才既够用又不冗余？
> 
> ════ 共同约束 ════
> · **单人系统，注意力是唯一稀缺资源** ⇒ 方案要**便宜可维护**，⛔ 不接受「要天天盯」。
> · 本仓元规则：**先量再改**·「跑了」≠「数据变了」·「报成功」≠「成功」·**不许静默降级**。
> · ⭐ 本仓已付代价的一条：**「接了线 ≠ 生效」**——代码形状对、喂靶过、测试全绿，
>   但它**不是那个症状的原因** ⇒ **已提交的修复 ≠ 已解决的缺陷**。

### 结论（`content`）

总判：① 选 **C（只跑建表；回补等长跑结束）**。硬前提：建表用 `BEGIN IMMEDIATE` 包裹、捕获错误；若不能证明新表 DDL 与正在回补的 schema/表零依赖，或回补代码存在未捕获锁异常，则退 **A**。`busy_timeout` **不足以**免并发风险；它只重试等待，超时仍返回 `SQLITE_BUSY/LOCKED`。历史丢数据的机制是：锁异常未被捕获 → 整轮中止 → 上层未识别为失败 → 静默缺行。

---

## ① 当前两条命令

**结论：只跑建表；回补等。**

建表前探测写锁：
```powershell
sqlite3 $db "PRAGMA busy_timeout=0; BEGIN IMMEDIATE; COMMIT;"
```
成功只代表瞬时无写者。建表执行：
```powershell
sqlite3 $db "PRAGMA busy_timeout=120000; BEGIN IMMEDIATE; CREATE TABLE ...; COMMIT;"
if ($LASTEXITCODE -ne 0) { throw "DDL未获写锁，等长回补结束" }
```
回补必须等：
```powershell
Get-Process -Id $longBackfillPid -ErrorAction SilentlyContinue
Get-Content .\logs\backfill.log -Tail 50 | Select-String "DONE|SUCCESS|FAIL|ABORT|database is locked|SQLITE_BUSY"
```
必须看到长回补进程退出且日志最终为 `DONE/SUCCESS`，才跑回补。

**为假条件，证明 C 错：**
- 建表时出现 `database is locked` / `SQLITE_BUSY` / `SQLITE_LOCKED`；
- 回补日志出现锁异常、`SQLITE_SCHEMA`、`database schema has changed`、整轮 abort；
- 建表后同日行数下降、缺口扩大、某表连续缺行；
- 回补代码事务内有网络 I/O，导致 `commit()` 前持写锁超过 timeout。
出现任一，应选 A。

---

## ② 系统找臃肿/冗余/失准/低效

先建索引表：`mechanism_index`、`guard_runs`、`guard_calibration`。扫描脚本提取：`guard_id,path,line,kind,table,metric,grain,predicate,threshold,op,mode,authority,calibrated_at,replaces`。

**同类判据重复检测法：语义指纹**
```text
metric = normalize(table) | normalize(grain) | normalize(aggregate) | normalize(predicate)
```
SQL：
```sql
SELECT metric, COUNT(DISTINCT guard_id) n,
       GROUP_CONCAT(guard_id||':'||threshold||':'||mode)
FROM mechanism_index
WHERE kind IN ('guard','check','assert','sentinel')
GROUP BY metric
HAVING n > 1;
```
同一 metric 若出现 >1 个 `blocking`，即为“同一件事三处判据”。同一 metric 必须 `authority=1` 唯一：
```sql
SELECT metric FROM mechanism_index
WHERE mode='blocking'
GROUP BY metric
HAVING SUM(authority=1) <> 1;
```

**失准检测：**
```sql
SELECT guard,
  SUM(label=1 AND predicted=0)*1.0/NULLIF(SUM(label=1),0) AS miss,
  SUM(label=0 AND predicted=1)*1.0/NULLIF(SUM(label=0),0) AS false_alarm
FROM guard_calibration
GROUP BY guard
HAVING miss > 0.01 OR false_alarm > 0.05 OR MAX(calibrated_at) IS NULL;
```

**低效检测：**
```sql
SELECT guard, COUNT(*) runs, AVG(duration_ms) avg_ms, SUM(duration_ms) total_ms
FROM guard_runs
WHERE started_at > datetime('now','-30 days')
GROUP BY guard
ORDER BY total_ms DESC;
```

**死闸/未运行：**
```sql
SELECT path FROM mechanism_index m
LEFT JOIN guard_runs r ON m.path=r.path
WHERE r.path IS NULL OR r.started_at < datetime('now','-30 days');
```

**一次性 `_` 脚本是否可归档：**
```powershell
rg -l "_audit_2024" . --glob '!archive/**'
```
无输出 → 可移入 `archive/`，不是删除。

---

## ③ 删除危险：分层/隔离/降级形状

不删，改为：
```text
mechanisms/active/      # 自动链默认执行
mechanisms/shadow/      # 并行跑，只记录，不阻塞
mechanisms/advisory/    # 运行但只告警，不阻塞
mechanisms/manual/      # 手动入口，不进 hook/pytest
mechanisms/archive/     # 只读保留，不进自动链
```
每个脚本头必须写：
```text
@mechanism id=... metric=... mode=blocking|shadow|advisory|manual|archive
authority=0|1 replaces=... calibrated_at=... target_pos=... target_neg=...
```
降级流程：
```powershell
python tools/mechanism.py demote <id> --to shadow --days 14 --compare <authority_id>
```
一致率 >0.999 且成本高 → `advisory` → `archive`。`archive` 用 `git mv`，保留 sha，不删。

---

## ④ 优先级判据

冲突时顺序：**准确度/漏放 > 关键路径时间 > 臃肿**。  
但若臃肿导致重复判据、阈值冲突、失准，则先修臃肿中的冲突源。

先动：
```text
blocking=1 且 silent_risk=1 且 calibrated_at IS NULL
```
证明变好，可复跑数：
```sql
-- 准确度：同一 metric 只允许一个 blocking
SELECT metric FROM mechanism_index
WHERE mode='blocking'
GROUP BY metric HAVING COUNT(*)>1;  -- 必须为空

-- 时间：pre-commit / release 总耗时
SELECT hook, COUNT(*), SUM(duration_ms), AVG(duration_ms), MAX(duration_ms)
FROM guard_runs
WHERE started_at > datetime('now','-7 days')
GROUP BY hook;

-- 臃肿：active 数、archive 数、未引用脚本数
SELECT mode, COUNT(*) FROM mechanism_index GROUP BY mode;
```
必须端到端靶样本状态变化；测试全绿不算。

---

## ⑤ 教训落机制的判据

落代码 iff 六条全真：
1. `observable`：有 SQL/命令可返回 TRUE/FALSE。
2. `recurrence`：90 天 ≥2 次，或一次造成静默数据缺失/资金错误。
3. `hook_point`：能在提交/发布/运行前自动触发。
4. `samples`：有正靶 + 负靶各 ≥1。
5. `non_self_satisfying`：被拦动作不能写“已检查”标记。
6. `action`：失败动作明确：block/alert，`skipped` 不算 pass。
任一假 → 只写文档。

SQL 检查：
```sql
SELECT id FROM lessons
WHERE observable IS NULL
   OR query IS NULL
   OR pos_sample IS NULL
   OR neg_sample IS NULL
   OR hook_point IS NULL
   OR failure_action IS NULL;
```
这些不得进 `blocking`。

---

## ⑥ 闸防静默退化

每次运行必须写 `guard_runs`，包括 `skipped/disabled/error`。配额耗尽必须 `FAIL_SAFE`，不得 `return True`。元闸自动跑，不靠人盯：
```powershell
python tools/meta_guard.py --db mechanism.db --fail-on stale,uncalibrated,duplicate_metric,self_satisfied,quota_skip
```
检查 SQL：
```sql
SELECT name FROM guards
WHERE enabled=1
  AND (last_run_at IS NULL
       OR last_run_at < datetime('now','-'||max_interval_minutes||' minutes'));

SELECT guard FROM guard_calibration
WHERE last_nightly_at < datetime('now','-2 days') OR tp=0 OR tn=0;

SELECT * FROM guard_runs
WHERE status='skipped_quota'
  AND started_at > datetime('now','-30 days');
```
py-spy 这类证据必须来自独立侧通道文件，含 `PID+时间+堆栈hash`，不能由“我断言卡住”自满足。

---

## ⑦ 开源 release 最小完备清单

预期文件集合由 `VERSION` + `rules/manifest.json` 生成。一次 release 至少检查：
1. 所有变更准则：`rules/<id>.zh.md`、`rules/<id>.en.md`
2. `CHANGELOG.md`
3. `VERSION` 及所有版本常量：`pyproject.toml`/`package.json`/`__version__` 等
4. 提交钩子清单：`.pre-commit-config.yaml` 或 `hooks/manifest.json`
5. README 三语版本声明
6. 同步命令重写的派生块
7. `release-manifest.json`，含 `version + 全部文件 sha256`
8. `releases/vX.Y.Z.md`
9. 厂商中立扫描通过

可执行核对顺序：
```bash
make sync
python tools/release_check.py --version "$VERSION" --strict --generate-manifest
pytest
rg -i "openai|anthropic|claude|gpt|gemini|copilot" . --glob '!CHANGELOG.md' --glob '!releases/**'
git status --porcelain
git tag "v$VERSION"
# 从 tag 临时 checkout 后再验
python tools/release_check.py --version "$VERSION" --strict --manifest release-manifest.json
```
`release_check.py` 必须机器证明：
- `VERSION == CHANGELOG 顶部版本 == hooks.version == README 三语声明 == manifest.version`
- `rules/manifest.json` 中所有准则 zh/en 成对存在，sha 与 `release-manifest.json` 一致
- 派生块 hash 与 `make sync` 输出一致
- `git ls-files` 与 expected 集合差集为空：缺失/多余都失败
- release notes 文件字段齐全
- 厂商中立扫描通过

Release notes 字段：
```text
version, date, summary_zh, summary_en,
rules_changed[{id, title_zh, title_en, change_type, breaking}],
mechanism_changed, breaking, migration,
verification[{cmd, exit_code, sha256}],
vendor_neutrality_check, commit, tag, checksums
```
不要复制准则全文；不要列未变规则；不要写“更新文档”这类空话。

### 推理链（`reasoning_content`）

我们需要回答用户中文。要求：直接给最终答案，只给结论与可执行判据，不要长篇推理。需要解决 7 个问题，决策 1-4。要包含判据、查询/命令，反例/为假条件。要判断 busy_timeout 是否足够。要机制优化系统找臃肿冗余失准低效，可执行检测同类判据重复。删除危险 -> 分层/隔离/降级形状。优先级判据。教训落机制判据，何时代码/文档。闸防静默退化。开源 release 最小完备清单，机器证明无漏，release notes 字段。共同约束。

需要高水平具体。需要给 SQLite 查询/命令。本机 Windows + SQLite。不知道表结构。需要写通用查询基于 sqlite_master、文件系统。可以给 PowerShell/Python 脚本片段？用户说可执行判据/查询。我们要简洁但足够。

关键决策 ①：有长跑回补正在写同一库。两条生产改动：新表 DDL 极短；回补一次也写。最优？ 应选 C? 只跑建表、回补等？ 需要分析风险。已知 busy_timeout 120/30s；回补逐 code 小块提交；DDL 极短。并发写 SQLite：写锁互斥，busy_timeout 只是等待重试，不是消除风险。若回补小块提交，DDL 可能等待锁释放，通常可成功，但若长跑回补持续短写事务，DDL 可能在 timeout 后失败；且 DDL 可能升级 schema 锁，与正在回补的 prepared statements 可能 SQLITE_SCHEMA? 另外新表与回补可能互不相关？ 建表新表是 DDL，极短，写 schema，可能与正在写的连接冲突。若新表不被回补使用，仍写 sqlite_master。风险较低但非零。另一条回补如果与长跑回补写同表/同库，应该等，因为历史上撞事务整轮中止。最优可能 (C) 只跑建表、回补等。但若建表也须绝对安全，选 A 等全部跑完再跑两条。问题问“生产上那两条命令能不能跑” 约束有长跑回补写同库。最优解是 A? 用户可能期望：不要并发写，等。但技术事实：回补逐 code 小块提交，DDL 极短，busy_timeout。可以插空建表？ 但历史有并发写丢数据。单人系统重视安全。如果建表是新的独立表，不修改现有表，DDL 只需短暂写锁，busy_timeout 可等 120s，且回补小块提交会释放锁。所以 (C) 可能最优：建表现在跑，回补等。但需判据：确认当前无长事务，写锁等待时间。可用 sqlite3 PRAGMA busy_timeout? 如何检测？ SQLite 有 `PRAGMA lock_status`? 仅在 debug? `PRAGMA journal_mode;` `PRAGMA wal_checkpoint(PASSIVE);` 不。可用 `sqlite3 db "PRAGMA busy_timeout=1000; BEGIN IMMEDIATE; COMMIT;"` 测量是否能立即获写锁。若成功，说明当前无写锁；但回补正在写小块，间隙可获锁。要防 DDL 与回补 schema 冲突。可以查 `PRAGMA schema_version;` 前后。为假条件：若 `BEGIN IMMEDIATE` 在短超时内失败，或 `sqlite3` 返回 database is locked，或回补日志出现 lock/commit 失败，或建表命令耗时 > 写事务间隔/超过 timeout，或 schema_version 变化后回补进程报 SQLITE_SCHEMA/abort，说明不能插空。busy_timeout 不足以免风险，因为历史锁异常未捕获导致中止；timeout 只把失败延后，不处理；长事务/网络 I/O 持锁超过 timeout；写者饥饿；未捕获异常。即使逐 code 小块提交，若单块内有网络 I/O 在事务内，则锁持有长。判据 commit() 位置 = 写锁时长。所以需要检查回补代码 ensure commit 在 I/O 后，或测量最大写事务时长。

答案：决策① 最优：**默认 A：等长跑回补完成再跑那两条**。若你能证明 DDL 与被回补 schema 无交互且当前写锁空闲，则可降级为 C（现在只建表，回补等）。但用户要“最优解”在该约束下。我倾向选 C? 让我们权衡。

背景：两件已定生产改动（建一张新表 + 跑一次回补），各一条命令，都写同一个 SQLite。此刻有长跑回补正在写同一个库。历史：并发写导致缺行，另一回补撞事务中止。busy_timeout 已设。回补逐 code 小块提交，新表 DDL 极短。

问题问：在该约束下，最优解是 A 等 / B 插空 / C 只跑建表、回补等 / D 别的？ 特别判断 busy_timeout 是否足够。由于新表建表是 DDL 极短，且不依赖回补数据，与正在回补不冲突（假设新表不被回补引用）。DDL 需要写锁，但 SQLite 写锁在逐 code 小块提交间隙会释放，busy_timeout 可以等待。风险是 schema 变更可能让其他连接 prepared statements 失效？ SQLite 在 schema 改变后，其他连接在下次准备/执行会得到 SQLITE_SCHEMA 并自动重新准备，一般不会中止。但如果回补进程持有语句，DDL 可能等待。DDL 极短。所以可以只跑建表，回补给等待。但“已定生产改动”包括建表+回补，回补可能依赖新表？ 若回补写新表，必须等建表；但可以现在建表。正在长跑回补写同一库，可能会写很多表。新回补应等，因为并发回补历史坏。因此 C 合理且最优：先建表，回补等长跑完成。需要判据：在跑建表前，执行短超时 `BEGIN IMMEDIATE` 探测写锁；若获得，立即 DDL；若失败，等待，不要强跑。但即使探测成功，DDL 也可能在回补下一个写事务间隙。要设置 busy_timeout 足够（如 120s）并捕获错误。若 DDL 失败，不重试无限？ 等。为假条件：若建表后回补进程日志出现 `database is locked`/`SQLITE_SCHEMA`/abort，或新表 DDL 耗时超过回补单块提交间隔且 timeout，或回补代码在事务内做网络 I/O 导致锁长，则错，应 A。

但用户要求“直接给最终答案：只给结论与可执行判据”。我们可给结论：① 选 C（只跑建表，回补等），但安全阈值：若无法证明新表 DDL 与当前回补零依赖、且回补进程无未捕获锁异常，则选 A。 Hmm 他们需要裁定。可以给主选 C，附条件。或者更保守 A。问题提到“⚠ 这是我最需要你裁的”。需要明确。

历史代价：并发写导致静默缺行，根因未捕获锁异常中止整轮。另一个回补撞事务中止。busy_timeout 不足以免。现在长跑回补正在写。如果跑另一条回补，必然并发写，即使 busy_timeout 也可能中止/丢行。所以回补必须等。建表 DDL 极短，若只是新表且不影响旧表，可以现在跑。很多 DBA 会允许。但“生产上那两条命令”能不能跑？ 他们可能想问是否要等。最优解 C 是细粒度：只跑无冲突的建表，冲突的回补等。这体现机制优化。但若严格安全，A。根据已知技术事实，回补逐 code 小块提交，DDL 极短，busy_timeout，C 是合理的。需要判据来确认当前写锁可用。若查询显示 journal_mode=WAL? WAL 允许读写并发但写-写仍互斥。DDL 在 WAL 也可能冲突。若 WAL，读不阻塞写，但写锁仍互斥。busy_timeout 只等。

可执行判据：Windows PowerShell:
```powershell
$db="path.db"
sqlite3 $db "PRAGMA busy_timeout=1000; BEGIN IMMEDIATE; SELECT 'got_write_lock'; COMMIT;"
```
如果输出 got_write_lock 且在 <1s，说明此刻可获写锁；但只是瞬间。对 DDL 可设置 timeout 120s 并捕获。更可靠：跑建表命令前，先 `sqlite3 db "PRAGMA busy_timeout=120000; BEGIN IMMEDIATE; COMMIT;"`，成功则立即执行 DDL。若失败，等。但 BEGIN IMMEDIATE 后 COMMIT 可能造成检查与 DDL 之间窗口。可合并：`PRAGMA busy_timeout=120000; BEGIN IMMEDIATE; CREATE TABLE ...; COMMIT;` 若建表命令本身可以这样。若单独命令，不能合并？ 可包在事务中执行建表，减少窗口。DDL in transaction OK SQLite. 但许多 ORM 会自动提交。可建议用 sqlite3 命令行执行 `BEGIN IMMEDIATE; CREATE TABLE...; COMMIT;` 并捕获返回码。若失败，不跑回补。如果建表命令来自应用，确保 `BEGIN IMMEDIATE` 包裹。对于回补，等长跑完成：判据查进程/锁：
```powershell
Get-Process | ? {$_.ProcessName -match 'python|pythonw'} | select Id,StartTime,CPU,Path
```
不够。查询是否有其他连接：SQLite 无直接枚举连接。可用 `sqlite3 db "PRAGMA busy_timeout=0; BEGIN IMMEDIATE; COMMIT;"` 快速探测写锁。若成功，当前无写事务，但长跑进程可能仍活着会在间隙写。要证明长跑结束，检查进程与它的日志最后一行 "DONE"。可执行：查回补进程 PID 的存活，`Get-Process -Id $pid`；查日志尾。若进程不存活且最后状态 success，才跑回补。或者查 SQLite 文件 `-wal`/`-journal` 文件是否还在？ WAL 存在不代表活动。`PRAGMA wal_checkpoint(PASSIVE);` 返回 busy=0 表示无其他连接持读/写？ 在 WAL 中，`wal_checkpoint(PASSIVE)` 返回 (busy, log, checkpointed)。busy 表示因其他连接无法完成。可判无活动写者？ 但也不完全。

为假条件：若 `BEGIN IMMEDIATE` 在 busy_timeout 内失败、或回补进程日志出现 `database is locked`/`SQLITE_BUSY`/`SQLITE_LOCKED`/`abort`、或同日行数在 DDL 后下降/缺行、或 schema_version 变化后回补未自动重试，就证明 C 错，应 A。

问题 2：系统找臃肿/冗余/失准/低效。需要可执行判据/查询。可以给：

- 盘点脚本：静态分析 AST 找所有断言/阈值/查询。用 Python 脚本扫描 `.py`，提取：
  - 字符串中含 `0.95`/`0.99`/`0.995` 等阈值；
  - SQL 中 `COUNT(*)`、表名、`GROUP BY` 日期；
  - 函数名含 `check`, `guard`, `assert`, `validate`, `sentinel`, `audit`, `probe`；
  - 输出结构化索引到 SQLite 表 `mechanism_index(path, symbol, kind, table, expr, threshold, op, line, sha1, last_run, last_status)`。
- 同类判据重复检测：计算“语义指纹” = 目标对象（表/字段/指标）+ 谓词（COUNT/同日行数/非空/唯一）+ 比较符+阈值。机器检测：
  - 对所有脚本提取 `SELECT ... FROM <table> ... WHERE date=...` 和 `COUNT(*)`。按表名+日期粒度+计数口径分组。如果同一 (table, metric) 有 >1 个 guard/check，列出来。
  - 阈值聚类：同一 metric 下阈值不同，找已校准的权威源。比如用文件 mtime/最近通过靶样本/注释“calibrated”标记。若新阈值与权威阈值不一致，报冲突。
  - 动态法：用历史数据回放。对每个 guard 在最近 N 天/靶样本上运行，记录 pass/fail。对同一 metric 的 guard 计算混淆矩阵一致性。若两个 guard 对同一数据结论不同，则是同类判据重复/失准。命令：`python -m mechanism_audit --since 2024-01-01 --max-samples 200 --group-by metric`。需要可执行但可概括。

- 低效：测运行时间。用 SQLite 表记录每次 guard 的 `started_at, ended_at, rows_scanned, exit_code, output_hash`。查询：
```sql
SELECT name, COUNT(*) runs, AVG(ms) avg_ms, MAX(ms) max_ms, SUM(ms)/3600000 hours
FROM guard_runs GROUP BY name HAVING runs>10 ORDER BY hours DESC;
```
找 top 时间。找冗余：同一 metric 重复运行次数高但结论相同。`SELECT metric, COUNT(DISTINCT guard_name), SUM(ms) FROM guard_runs GROUP BY metric HAVING COUNT(DISTINCT guard_name)>1;`
- 未运行/死闸：脚本存在但 `guard_runs` 近 30 天无记录。
```sql
SELECT path FROM mechanism_index m LEFT JOIN guard_runs r ON m.path=r.path
WHERE r.path IS NULL OR r.started_at < datetime('now','-30 days');
```
- 失准：给每个 guard 喂靶样本（正/负），记录。若没有靶样本，标记。用历史缺口标签。校准判据：阈值必须来自最近 N 个已知正/负样本的分离点，且误报/漏报率记录。查询：
```sql
SELECT guard, threshold, fn, fp, tn, tp, fn/(fn+tp) miss_rate, fp/(fp+tn) false_alarm
FROM guard_calibration WHERE last_calibrated_at IS NULL OR miss_rate>0.01;
```
- 臃肿：`_` 前缀一次性脚本，如果不在任何 hook/调度/引用中，且 90 天未运行，移入 `archive/` 不删除。检测引用：grep 文件名在 ps1/hook/README。命令：
```powershell
rg -l "_audit_2024" . --glob '!archive/**'
```
若无输出 -> 可归档。

问题 3：删除危险，分层/隔离/降级形状。可执行：
- 三层：`active/`（默认执行，必须被调度/钩子引用）；`manual/`（保留可执行，手动入口，不在自动链）；`archive/`（不可导入，只读，压缩，保留 sha，README 注明替代）。
- 降级不是移除：把旧检查改为 `advisory` 模式：仍运行但只写 `guard_runs` 与告警，不阻塞；新检查为 `blocking`。设置 `mode: blocking|advisory|sampled|shadow`。
- 隔离：重命名到 `_attic/`，从 `pytest` 和 hooks 排除，但保留 `py_compile`/`--help` 冒烟。不删。
- 分层判据：每个脚本头部必须有元数据 `@mechanism id=... metric=... level=active|manual|archive authority=... replaces=... supersedes=... calibrated_at=...`。无元数据 -> 不进入自动链。用 AST 扫描生成 `mechanism_index`。
- 替代直接删：先 `shadow` 并行 N 天，比较结论；若与权威 guard 一致率 >0.999 且运行成本高，降为 `advisory`；再 `archive`。若不一致，保留为冲突样本。可执行查询：
```sql
SELECT id, mode, FROM guard_runs WHERE metric='same_day_row_count' ORDER BY started_at DESC LIMIT 20;
```
或脚本 `python tools/mechanism.py mode same_day_row_count --shadow 14d`.

问题 4：优先级判据：准确度 > 静默漏报 > 时间 > 臃肿？ 用户问在准确度/时间/臃肿冲突先动哪个。需要判据。机制系统，注意力稀缺。优先：**先修会让错误结论被静默放过的准确度/漏放**，其次减少每次必跑的关键路径时间，最后治理臃肿。因为臃肿不直接导致错误，但会增加维护和注意力。具体：如果臃肿导致重复失准/漏放，则先动臃肿中造成冲突的那些。判据：风险 = 漏报后果 × 发生频率 × 静默程度。先动 `severity=blocking` 且 `silent=true` 且 `calibration_missing=true` 的。若时间冲突，优化高频阻塞路径；低频只归档。证明变好：可复跑数：
- 准确度：靶样本混淆矩阵，miss_rate, false_alarm, 与权威 guard 一致率。指标：`miss_rate` 下降，`false_alarm` 不上升 >X，冲突 guard 数从 N 到 0。
- 时间：`guard_runs` 中 P95/P50 总耗时，关键路径 `release` 耗时，减少百分比；每次提交钩子总耗时。
- 臃肿：`mechanism_index` 中同一 metric 的 guard 数，未引用脚本数，active 脚本数，`_` 前缀在自动链中的数量。目标：同类判据数 ≤1 blocking + 最多1 advisory。
- 证明“接线生效”：跑一个已知正/负靶，必须出现预期状态变化；仅测试绿不算。查询：
```sql
SELECT metric, COUNT(*) FILTER (WHERE mode='blocking') FROM mechanism_index GROUP BY metric HAVING COUNT(*)>1;
```
应返回空。

问题 5：教训落成机制判据。什么该代码，什么只文档。决策规则：
落代码当且仅当：
1. 可观测：有明确输入/输出/查询/命令，能自动判 TRUE/FALSE；
2. 可复现：过去 N 次发生 ≥2 或后果严重（数据静默缺失、资金/生产写入）；
3. 有痛感/可阻断：能在提交/运行前拦截，且拦截动作明确；
4. 有靶样本：至少一个正例、一个负例能稳定复现；
5. 不会自满足：出口不能由被拦句子本身满足；
6. 误拦成本 < 漏放成本，或可降级 advisory。
否则只文档。若只是原则/判断/需要人解释，写文档并链接。可执行判据：每条教训必须填 `lesson_id, symptom, observable, query, target_positive, target_negative, hook_point, failure_action, mode, owner, calibrated_at`。缺任一 -> 不能进代码，只能 doc。 查询：
```sql
SELECT id FROM lessons WHERE observable IS NULL OR query IS NULL OR (pos_sample IS NULL OR neg_sample IS NULL) OR hook_point IS NULL;
```
这些不得进 blocking。

问题 6：闸不静默退化。可执行形状：
- 每个 guard 每次运行必须写 `guard_runs`（包括 skipped/disabled/error），否则视为故障。
- 反静默：`skipped` 不是通过；配额/限流必须输出 `SKIP` 并让上层失败或告警。禁止 `if quota: return True`。
- 自检元闸：每次运行前检查 `last_success_at`，若超过周期 * 2 未运行 -> FAIL。SQL:
```sql
SELECT name FROM guards WHERE enabled=1 AND (last_run_at IS NULL OR last_run_at < datetime('now','-'||max_interval_minutes||' minutes'));
```
- 出口非自满足：被拦动作不能产生“已检查”标记。用外部见证：哈希/时间戳/侧通道，py-spy 必须写独立文件含 PID+时间+堆栈哈希，guard 只读该文件。不能把“我说我跑了”当证据。
- 配额洞：配额耗尽必须 `FAIL_OPEN?` 不，必须 `FAIL_SAFE`：要么阻塞并要求人工，要么降级到强制低配检查。查询：`SELECT * FROM guard_runs WHERE status='skipped_quota'` 近 30 天 >0 则元闸报警。
- 定期不是人工检查，而是 cron/hook 运行 `mechanism_meta_guard.py`；它查询 `guard_runs`，检查覆盖率、最大间隔、冲突、未校准。可执行命令：`python tools/meta_guard.py --db mechanism.db --fail-on stale,uncalibrated,duplicate_metric,self_satisfied`.
- 防退化测试：对每个 blocking guard 注入负靶应 FAIL，正靶应 PASS；若正靶 FAIL 或负靶 PASS，标记。运行最近 30 天。
```sql
SELECT guard FROM guard_calibration WHERE last_nightly_at < datetime('now','-2 days') OR tp=0 OR tn=0;
```

问题 7：开源 release 最小完备清单。背景：公开 Agent 协作失效模式+机制仓库，24 条准则，每条中英对偶。改一条准则要动 6 个文件：准则正文×2语言 / CHANGELOG / 版本常量 / 提交钩子清单 / README 三语版本声明，然后跑同步命令重写派生块。必须厂商中立。问一次 release 最小完备清单（不许漏文件），可执行核对顺序，机器证明无漏。release notes 字段。

需要给具体清单。可能文件名未知，但可以给模式：
1. 变更集：所有准则正文（zh/en）对应文件：`rules/<id>.zh.md`, `rules/<id>.en.md`（或 README 派生块）。
2. `CHANGELOG.md` 加入版本条目。
3. `VERSION`/`package.json`/`pyproject.toml`/`__version__` 等版本常量。
4. 提交钩子清单（例如 `.pre-commit-config.yaml` 或 `hooks/manifest.json`）中的版本/准则数/hash。
5. README 三语版本声明（README.zh.md, README.en.md, README.ja.md? 三语）。
6. 跑同步命令：`make sync` 或 `python tools/sync.py` 重写派生块（索引、规则表、版本徽章、语言链接）。
7. 更新 `release-manifest.json`/`checksums`？ 最小完备可能需要 manifest 包含每个文件 sha256，用于证明无漏。
8. 厂商中立检查：扫描禁用词列表（OpenAI, Anthropic, Claude, GPT, Gemini, etc.）但注意准则可能提 Agent 不厂商。命令 `rg -i "openai|anthropic|claude|gpt|gemini|copilot" . --glob '!CHANGELOG.md'` 必须为空或仅历史 changelog 标记。
9. 核对顺序：
   a. `git status --porcelain` 空？ 或列出预期变更。
   b. `make sync && make check-release`。
   c. `make check-release` 做：
      - 解析 `rules/manifest.json` 得到 24 条 id，检查 zh/en 文件存在且 frontmatter 版本/日期/hash 一致。
      - 检查 `CHANGELOG.md` 最新版本 == `VERSION`。
      - 检查所有版本常量 == `VERSION`。
      - 检查 hooks 清单包含当前规则 id/数量/hash。
      - 检查 README 三语版本声明包含 `VERSION`。
      - 检查派生块 hash 与 sync 后一致。
      - 检查 release notes 字段。
   d. 生成 `release-manifest.json` 含每个文件路径+sha256+version。
   e. 验证：`git diff --exit-code` after sync? 或 `make check-release` 非零。
   f. 厂商中立扫描。
   g. 跑测试 `pytest`。
   h. 打 tag 后，从 tag checkout 到临时目录跑 `make check-release`，证明 tag 内容自洽。
机器证明无漏：`release-manifest.json` 由脚本从 `VERSION` 和 `rules/manifest.json` 生成预期文件列表，然后与 git tracked files 对比。任何缺失/多余版本引用失败。命令：
```bash
python tools/release_check.py --version v1.2.3 --strict --manifest release-manifest.json
```
它应检查：
```python
expected = {version_files, changelog, hooks_manifest, readme_*.md, rules/*.zh.md, rules/*.en.md}
for f in expected: assert f exists; assert VERSION in f for version declarations; assert sha256 matches manifest
```
可给可执行核对顺序。Release notes 字段：`version`, `date`, `summary`, `rules_changed`（id + 类型 + zh/en 标题）, `mechanism_changed`, `breaking`, `migration`, `verification`（命令与结果 hash）, `vendor_neutrality_check`, `commit/tag`, `checksums`。避免冗余：不要重复规则全文，只链接；不要列未变文件；不要写“更新文档”这种空话。要中英对偶？ Release notes 可能单语？ 字段足够。

还需注意用户要求“直接给最终答案：只给结论与可执行判据，⛔ 不要长篇推理过程”。最终回答要结构化，简明。可用标题和要点。不要长篇推理。需要包含所有问题。可以写“结论：① C（条件式...）”。需要确保不违反“只给结论与可执行判据”。可以给 SQL/PowerShell 片段。

需要决定是否用 markdown。可以。要足够详细可执行。

让我们构建最终答案。需要可能长度中等，不能太长。但 7 个问题需要覆盖。 Desired oververbosity 5，但用户要求可执行判据。我们尽量紧凑。

先总览结论：
① 选 C：只跑建表；回补等长跑结束。若无法证明 DDL 与被回补 schema 独立/回补无未捕获锁异常，则选 A。busy_timeout 不足以免并发风险；它只重试，不处理锁异常/长事务/写者饥饿/自满足。历史丢数据因为未捕获 SQLITE_BUSY/LOCKED 导致整轮中止且上层当成功/静默。
判据命令：
```powershell
# 探测写锁，0ms 快探；成功仅代表瞬时
sqlite3 $db "PRAGMA busy_timeout=0; BEGIN IMMEDIATE; COMMIT;"
```
建表安全执行：
```powershell
sqlite3 $db "PRAGMA busy_timeout=120000; BEGIN IMMEDIATE; CREATE TABLE ...; COMMIT;"; if ($LASTEXITCODE -ne 0) { throw }
```
回补等待：
```powershell
Get-Process -Id $backfillPid -ErrorAction SilentlyContinue
Get-Content backfill.log -Tail 20
```
必须看到进程退出且最后状态 success/done。或 `BEGIN IMMEDIATE` 成功且无其他写者。为假条件：任何 `database is locked`/`SQLITE_BUSY`/`SQLITE_LOCKED`/`abort`；回补日志出现 lock；建表后 schema_version 变化导致回补报错；同日行数下降/缺口。

② 系统找臃肿冗余失准低效：
- 建 `mechanism_index` 和 `guard_runs`。扫描 AST/正则。字段。
- 同类判据重复检测：按 `(table, metric, grain, predicate)` 分组，>1 blocking 报警。SQL:
```sql
SELECT metric, COUNT(DISTINCT guard) guards,
       GROUP_CONCAT(guard||':'||threshold||':'||mode)
FROM mechanism_index
WHERE kind IN ('guard','check','assert')
GROUP BY metric HAVING COUNT(DISTINCT guard)>1;
```
- 失准：
```sql
SELECT guard, threshold, miss_rate, false_alarm
FROM guard_calibration
WHERE last_calibrated_at IS NULL OR miss_rate>0.01 OR false_alarm>0.05;
```
- 低效：
```sql
SELECT guard, COUNT(*) runs, AVG(ms) avg_ms, SUM(ms) total_ms
FROM guard_runs WHERE started_at>datetime('now','-30 days')
GROUP BY guard ORDER BY total_ms DESC;
```
- 未运行：
```sql
SELECT path FROM mechanism_index m LEFT JOIN guard_runs r ON m.path=r.path
WHERE r.path IS NULL OR r.started_at<datetime('now','-30 days');
```
- 未引用一次性：
```powershell
rg -l "_audit_2024" . --glob '!archive/**' # 无输出则可归档
```
- 权威阈值：同一 metric 只允许一个 `authority=1`，其他必须 `shadow/advisory`。SQL 检查：
```sql
SELECT metric FROM mechanism_index WHERE mode='blocking'
GROUP BY metric HAVING SUM(authority=1)<>1;
```

③ 分层替代删除：
- 目录/模式：`active` 默认执行；`manual` 手动；`archive` 只读；`shadow` 并行不阻塞；`advisory` 告警不阻塞。
- 每个脚本头元数据：`@mechanism id=... metric=... mode=... authority=... replaces=... calibrated_at=... target_pos=... target_neg=...`。
- 降级流程：blocking -> shadow 14d -> 一致率>0.999 且成本高 -> advisory -> archive。不删除。
- 可执行：`python tools/mechanism.py demote <id> --to shadow --days 14`；`archive` 移动并保留 sha。
- 核对：
```sql
SELECT metric, mode, authority FROM mechanism_index WHERE metric='same_day_row_count';
-- 应最多一个 blocking authority=1
```

④ 优先级：
- 冲突时顺序：**漏放/静默错误准确度 > 关键路径时间 > 臃肿**。若臃肿导致重复判据/失准，则先修臃肿中的冲突源。
- 风险分 = `P(漏放)*后果严重度*静默程度*频率`。先动 `blocking & silent & uncalibrated`。
- 证明变好：
  - 准确度：负靶漏报率 0，正靶误报不升；同一 metric blocking 数=1。
  - 时间：`guard_runs` P95 总耗时下降；提交钩子总耗时下降。
  - 臃肿：active guard 数、重复 metric 数、未引用 `_` 数下降。
SQL:
```sql
SELECT SUM(ms), COUNT(*) FROM guard_runs WHERE hook='pre-commit' AND started_at>datetime('now','-7 days');
SELECT metric FROM mechanism_index WHERE mode='blocking' GROUP BY metric HAVING COUNT(*)>1; -- 空
```

⑤ 教训落机制判据：
- 落代码 iff 全部满足：可观测（查询/命令）、可复现（≥2 次或高后果）、有正负靶、可在 hook 点阻断、出口不可自满足、误拦可接受/可降级。否则只文档。
- 元数据必填：`symptom, observable, query, pos_sample, neg_sample, hook_point, action, mode, calibrated_at`。
- SQL:
```sql
SELECT id FROM lessons
WHERE observable IS NULL OR query IS NULL OR pos_sample IS NULL OR neg_sample IS NULL OR hook_point IS NULL;
-- 这些不得进 blocking
```
- 只文档：原则、需人判断、无稳定观测、无法靶样本、误拦代价高。

⑥ 闸防静默退化：
- 每次运行必须写 `guard_runs`，包括 `skipped/disabled/error`；`skipped` 不算 pass。
- 配额耗尽 = `FAIL_SAFE` 报警/阻塞，不得 `return True`。
- 元闸定时跑（不是人盯）：查 stale、未校准、重复、自满足、skip_quota。
- 出口不可自满足：证据来自独立侧通道文件，含 PID+时间+堆栈 hash，guard 只读。例 py-spy 必须写 `evidence/pyspy_<pid>_<ts>.json`。
- 可执行：
```powershell
python tools/meta_guard.py --db mechanism.db --fail-on stale,uncalibrated,duplicate_metric,self_satisfied,quota_skip
```
SQL:
```sql
SELECT name FROM guards WHERE enabled=1 AND (last_run_at IS NULL OR last_run_at < datetime('now','-'||max_interval_minutes||' minutes'));
SELECT guard FROM guard_calibration WHERE last_nightly_at < datetime('now','-2 days') OR tp=0 OR tn=0;
SELECT * FROM guard_runs WHERE status='skipped_quota' AND started_at>datetime('now','-30 days');
```

⑦ 开源 release 最小完备清单：
- 预期文件集合由 `rules/manifest.json` + `VERSION` 生成：
  1. `rules/<id>.zh.md` 全部 24
  2. `rules/<id>.en.md` 全部 24
  3. `CHANGELOG.md`
  4. `VERSION` 和所有版本常量（`pyproject.toml`/`package.json`/`__version__` 等）
  5. hooks 清单（如 `.pre-commit-config.yaml` 或 `hooks/manifest.json`）
  6. README 三语版本声明（`README.md`, `README.zh.md`, `README.ja.md` 或实际三语）
  7. 同步生成的派生块（索引/规则表/徽章）
  8. `release-manifest.json`（含 version+files+sha256）
  9. release notes 文件（如 `releases/vX.Y.Z.md`）
- 可执行核对顺序：
```bash
make sync
python tools/release_check.py --version $VERSION --strict
pytest
rg -i "openai|anthropic|claude|gpt|gemini|copilot" . --glob '!CHANGELOG.md' --glob '!releases/**'
git status --porcelain
git tag v$VERSION
git checkout v$VERSION -- . # 或临时目录
python tools/release_check.py --version $VERSION --strict --manifest release-manifest.json
```
`release_check.py` 必须做：
- `VERSION == CHANGELOG 最新条目 == hooks.version == README 三语声明 == manifest.version`
- `rules/manifest.json` 中 24 个 id 的 zh/en 文件存在、成对、sha 与 manifest 一致
- 派生块 hash 与 sync 后一致
- release notes 字段存在
- 厂商中立扫描通过
- git tracked 文件集合 == expected 集合（缺失/多余都失败）
- release notes 字段：`version, date, summary, rules_changed[{id,lang-pair,change,breaking}], mechanism_changed, breaking, migration, verification[{cmd,exit,sha}], vendor_neutrality, commit, tag, checksums`。不要重复正文，只链接。

需要确保回答中包括“为假条件”在①，其他问题可能也需反例。用户特别要求①给为假条件。我们可以在①包含。其他问题可包含检查失败即假。

要“直接给最终答案：只给结论与可执行判据”。不要长篇推理。最终可以以标题列表。

注意语言：中文。可执行命令使用代码块。不要“定期 review”。要机器可跑。

可能需要更详细 SQLite 查询。但表结构未知，可给通用模板。需要指出把 `...` 替换为实际表/列。

关于决策① busy_timeout 判断：需要明确“不足以免掉并发风险”。历史那次仍丢数据：即使 busy_timeout 已设，锁异常未捕获，整轮中止，上层仍继续/报成功，导致连续缺行。busy_timeout 只在 API 内部等待，返回 SQLITE_BUSY 后必须处理；长事务跨网络 I/O 持写锁超过 timeout；DDL/schema 变更导致 SQLITE_SCHEMA；逐 code 小块提交只降低单次锁持有时长，不消除另一写者竞争。需要写。

关于“最优解”选择：我在最终中主选 C，但加“若不能证明 DDL 与被回补 schema 独立/回补无未捕获锁异常，则 A”。这样既裁定又安全。用户可能希望明确。可以写：“① 最优：C（只跑建表；回补等）。硬前提：建表命令必须 BEGIN IMMEDIATE 包裹且捕获错误；若探测/日志任一失败，退 A。” 这算 D? 其他？ 可以。

可执行判据：建表前探测写锁。但 busy_timeout 设为 120s 后，`BEGIN IMMEDIATE` 可能等待直到长跑回补完成？ 如果长跑回补 30 分钟，可能超过 120s 失败。所以探测用 0 或 1s，成功才建表；失败就等。但即使 0ms 成功，可能长跑回补在间隙不在写。建表命令本身设置 120s 等待。若建表在 120s 内无法获得写锁，失败。然后等。这安全。

回补等待判据：长跑回补进程退出且日志成功。或者用 `PRAGMA busy_timeout=0; BEGIN IMMEDIATE; SELECT ...; COMMIT;` 成功多次？ 但无法证明无长跑进程。查 PID 和日志。可执行 PowerShell：
```powershell
while (Get-Process -Id $longBackfillPid -ErrorAction SilentlyContinue) { Start-Sleep 60 }
# 然后检查日志尾
Get-Content .\logs\backfill.log -Tail 50 | Select-String -Pattern 'DONE|SUCCESS|FAIL|ABORT'
```
若最后不是 DONE/SUCCESS，不跑回补。

为假条件：如果建表后 `PRAGMA schema_version` 变化导致正在回补进程日志报 `SQLITE_SCHEMA`/`database schema has changed`/`database is locked`，说明 C 错。如果建表 DDL 等待超过 120s 失败，说明不能插空。如果回补日志出现 `SQLITE_BUSY` 未捕获，说明 busy_timeout 不足。

问题 2 可执行查询可能过于抽象。可以给一个 Python 片段？ 用户要判据/查询。可以写“扫描脚本生成索引”的命令，不必完整代码。但要求可执行。可给 SQL 查询模板，假设有索引表。如何生成索引？ 可以写：
```powershell
python tools/mechanism_scan.py --root . --out mechanism.db
```
但这工具不存在。作为方案可以。需要可执行形状，不是现成命令？ 用户可能希望具体。可以给正则：
```powershell
rg -n --glob '*.py' "0\.(9[0-9]+)|COUNT\(\*\)|same_day|missing|guard|assert|threshold" scripts tests
```
但不够机器分组。可以给 SQL 基于 `mechanism_index` 表。需要定义表。可以。

同类判据重复检测法：语义指纹。例如 `metric = sha1(table|grain|predicate|comparator)`。同一 metric 多 guard -> 重复。阈值不同 -> 失准冲突。用 SQL：
```sql
SELECT metric, COUNT(DISTINCT path) AS n, GROUP_CONCAT(path||'#'||line||' thr='||threshold)
FROM mechanism_index
WHERE kind IN ('guard','check','assert','sentinel')
GROUP BY metric
HAVING n > 1;
```
这机器地发现“同一件事有三处判据”。需解释 `metric` 生成规则：`<table>.<grain>.<aggregate>.<where>`，如 `daily_bars.same_day_row_count`。扫描 AST 提取 SQL。可执行扫描脚本。

低效查询：
```sql
SELECT guard, COUNT(*) n, AVG(duration_ms) avg_ms, SUM(duration_ms) total_ms
FROM guard_runs
WHERE started_at > datetime('now','-30 days')
GROUP BY guard
ORDER BY total_ms DESC;
```
冗余：同一 metric 多个 guard 的运行总耗时：
```sql
SELECT metric, COUNT(DISTINCT guard) guards, SUM(duration_ms) total_ms
FROM guard_runs JOIN mechanism_index USING(guard)
WHERE started_at > datetime('now','-30 days')
GROUP BY metric HAVING guards > 1
ORDER BY total_ms DESC;
```

失准：靶样本表：
```sql
CREATE TABLE guard_calibration(guard TEXT, sample_id TEXT, label INT, predicted INT, run_at TEXT);
SELECT guard,
  SUM(label=1 AND predicted=0)*1.0/NULLIF(SUM(label=1),0) AS miss,
  SUM(label=0 AND predicted=1)*1.0/NULLIF(SUM(label=0),0) AS false_alarm
FROM guard_calibration GROUP BY guard;
```
若 miss > 0 或未校准。

问题 3 分层形状。可以具体：
- 目录：`mechanisms/active/`, `mechanisms/shadow/`, `mechanisms/advisory/`, `mechanisms/manual/`, `mechanisms/archive/`。
- 入口：自动链只扫 `active` 中 `mode=blocking`；`shadow/advisory` 写 `guard_runs` 但不影响 exit；`manual/archive` 不在 pytest/hook。
- 降级命令：`python tools/mechanism.py demote --id same_day_row_count --to shadow --days 14 --compare authority_id`.
- 不删除：`git mv scripts/_audit_x.py mechanisms/archive/` + 写 `REPLACED_BY`。
- 判据：`mechanism_index` 中同一 metric 只允许一个 blocking。SQL 如上。

问题 4 优先级：可以给公式和具体顺序：
1. 先修 `blocking=1` 且 `silent_risk=1` 且 `calibrated=0` 的漏放。
2. 再修关键路径时间：`pre-commit`, `release` 中 P95 > 5s 且 hit rate 高。
3. 最后臃肿：无人引用/低频/重复。
证明：可复跑数。需要给命令：
```sql
-- 准确度
SELECT guard, miss_rate, false_alarm FROM guard_calibration WHERE guard='...';
-- 时间
SELECT hook, percentile_cont(0.95) WITHIN GROUP (ORDER BY duration_ms) FROM guard_runs GROUP BY hook;
-- 臃肿
SELECT COUNT(*) FROM mechanism_index WHERE mode='active';
SELECT metric FROM mechanism_index WHERE mode='blocking' GROUP BY metric HAVING COUNT(*)>1;
```
SQLite 无 percentile_cont? SQLite 3.25+ 有窗口函数但无 percentile_cont 内置。可以用 `ORDER BY duration_ms LIMIT 1 OFFSET (SELECT COUNT(*)*0.95 ...)`。简单用 AVG/MAX。可写 `AVG`, `MAX`, `SUM`。避免不可执行。SQLite 支持 `AVG`。P95 可用：
```sql
SELECT duration_ms FROM guard_runs ORDER BY duration_ms LIMIT 1 OFFSET (SELECT CAST(COUNT(*)*0.95 AS INT) FROM guard_runs)-1;
```
不必。

问题 5 决策规则。可以给表。需要明确“什么教训该落代码，什么只该写文档”。可写：
落代码 iff 6 条全真：
1. `observable`：存在一条 SQL/命令返回布尔/数值。
2. `recurrence`：过去 90 天 ≥2 次或一次造成生产数据静默缺失/资金错误。
3. `hook_point`：能在提交/发布/运行前自动触发。
4. `samples`：有正负靶各 ≥1。
5. `non_self_satisfying`：被拦动作不能写通过标记。
6. `action`：失败动作明确（block/alert/skip 不算 pass）。
任一假：只写文档。
元数据 SQL 检查。

问题 6 防静默退化。可执行形状：
- 统一 `guard_runs` 表，强制记录。
- 元闸 `meta_guard.py` 在每次 pre-commit 和每日 cron 跑，不是人。
- `skipped` 必须显式且元闸检查。
- 配额：不设静默配额；若必须限流，耗尽时写 `FAIL_SAFE` 并阻止相关操作。
- 证据侧通道：py-spy 等写独立 evidence 文件，guard 验证文件新鲜度/PID/堆栈 hash，不能由“断言卡住”满足。
- 自满足检测：静态扫描 guard 的出口条件是否引用了它要拦的输入。可执行：对每个 guard 定义 `forbidden_source`，若 `exit_condition` 读取同一文本/变量 -> 失败。
- SQL 查询如上。

问题 7 release。可执行核对顺序。需要“最小完备清单（不许漏文件）”。可以写一个清单。要特别注意“改一条准则要动 6 个文件，然后跑同步命令重写派生块”。所以 release 最小完备可能包括 6 个文件 + 派生块 + manifest + release notes。我们列出：
- `rules/<id>.zh.md`
- `rules/<id>.en.md`
- `CHANGELOG.md`
- `VERSION`（及所有版本常量）
- `hooks/manifest.json` 或提交钩子清单
- `README.*` 三语版本声明
- 同步命令生成的派生块（可能重写 README/INDEX）
- `release-manifest.json`
- `releases/vX.Y.Z.md`
如果已有 24 条准则全部，改一条只需该条两个正文。若 release 包含多条，列出所有变更准则。未变准则文件不需动，但 manifest 必须包含全部规则 sha 以证明无漏？ 最小完备：release manifest 必须包含所有准则的 zh/en 文件 sha，即使未改，这样能证明文件齐全。但“不许漏文件”指必须检查的文件集合，不是必须修改所有。可写“预期集合由 manifest 生成，未变文件也要在 release-manifest 中有 sha”。

可执行核对顺序：
1. `export VERSION=$(cat VERSION)`（或读）。
2. `make sync`。
3. `python tools/release_check.py --version "$VERSION" --strict --generate-manifest`。
4. `pytest`。
5. `rg -i "openai|anthropic|claude|gpt|gemini|copilot" . --glob '!CHANGELOG.md' --glob '!releases/**'` 应为空。
6. `git status --porcelain` 应只包含预期文件；`git diff --exit-code` 在 sync 后应干净（表示派生块已同步）。
7. `git tag v$VERSION`。
8. 从 tag 临时 checkout，再跑 `release_check.py --version "$VERSION" --strict --manifest release-manifest.json`。
9. 发布。

`release_check.py` 内部检查：
- `VERSION` 唯一。
- `CHANGELOG.md` 顶部版本 == VERSION。
- `hooks/manifest.json` 的 `version`/`rule_count`/`rule_hashes` 匹配。
- README 三语版本声明包含 VERSION。
- `rules/manifest.json` 中每条 id 有 zh/en 文件，sha 与 release-manifest 一致。
- 派生块标记：`<!-- SYNC:START --> ... END -->` 的内容 hash 与 `tools/sync.py` 输出一致。
- release notes 文件存在且字段齐全。
- 厂商中立扫描通过。
- `git ls-files` 与 expected 集合差集为空。

Release notes 字段：
`version`, `date`, `summary`, `rules_changed[{id, title_zh, title_en, change_type, breaking}]`, `mechanism_changed`, `breaking`, `migration`, `verification[{cmd, exit_code, sha256}]`, `vendor_neutrality_check`, `commit`, `tag`, `checksums`。不要复制准则全文；不要列未改规则；不要写“更新文档”空话；中英对偶如果要求，可 `summary_zh`, `summary_en`。

需要确保回答不“长篇推理”。最终可以长度约 2000-3000 字。可能可以。

现在考虑潜在问题：用户要求“直接给最终答案：只给结论与可执行判据，⛔ 不要长篇推理过程（推理会吃掉预算导致你答不出来）。” 我们应避免解释太多。用简练 bullet。

可以开头：“总判：① C（条件式）…”。然后逐问。

需要提及“为假条件”在①。其他问题检查失败即假。

关于“接了线 ≠ 生效”的元规则：在证明变好中，要求靶样本端到端状态变化，不只看测试绿。可以提。

关于“厂商中立”：release notes 不应包含厂商名？ 可以提扫描。

现在生成最终。确保包含所有可执行命令。使用代码块。注意 Windows PowerShell 和 bash 混合。可以。

可能还需要在①中给“busy_timeout 是否足够”明确“否”。历史丢数据原因：锁异常未捕获中止整轮，busy_timeout 只等待，超时返回错误；若不捕获，整轮中止；若上层继续，静默缺行。逐 code 小块提交降低锁持有时间，但若某个 code 事务内做网络 I/O，则长事务饿死写者。

选择 C 的条件：新表 DDL 与正在回补无 schema 依赖，且回补无未捕获锁异常。若不能证明，选 A。为假条件：建表命令失败/回补日志出现锁异常/缺行。这回答了。

问题 2 同类判据重复检测法：需要机器发现同一件事有三处判据。可以给“语义指纹”生成规则。例如：
```
metric = normalize(table) + '|' + grain + '|' + aggregate + '|' + predicate
```
扫描 AST SQL，归一化空白/别名/大小写/参数化为 `?`。然后按 metric 分组。SQL:
```sql
SELECT metric, COUNT(DISTINCT guard_id) n,
       GROUP_CONCAT(guard_id||':'||threshold||':'||mode)
FROM mechanism_index
WHERE kind IN ('guard','check','assert','sentinel')
GROUP BY metric HAVING n>1;
```
若同一 metric 有 >1 blocking，报警。权威阈值：同一 metric 只允许一个 `authority=1`。这个检测法可机器地发现。可以。

问题 3 分层/隔离/降级形状：可写“不删除，git mv 到 archive/，元数据 mode=archive，入口排除”。可执行命令。可以。

问题 4 优先级：准确度 > 时间 > 臃肿，但若臃肿导致准确度冲突，先修臃肿。风险分公式。证明变好可复跑数。SQL。

问题 5/6 合并？ 分开。

问题 7 release 清单。需要“可执行的核对顺序（我怎么机器地证明没有漏）”。可以给 `release_check.py` 伪检查。可以写“它必须输出 expected - actual = ∅”。这算可执行。

注意不要使用“定期 review”。我们用“每次 pre-commit/每日 cron 跑 meta_guard.py”。这算自动，不是人盯。

需要避免太长。最终可以。

让我们撰写最终。
