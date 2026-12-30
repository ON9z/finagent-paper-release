# 「部分完成 / 🚧」条目 → 活子项拆解（片 1 · 16 条）

> 输入：`docs/audit-staleness-20260925/SUBPART-IN-1.json`（16 条）
> 产出：本文件 + `SUBPART-OUT-1.json`（同内容、机器可读）
> ⚠ 全程只读：未改账本、未改 `src/**`、未改 `tests/**`、未写记忆库、未做任何 git 写。

## 汇总

- **拆出子项总数 = 54**（跨 16 条 id）
- `STILL_OPEN = 36` · `ALREADY_DONE = 17` · `UNDECIDABLE = 1`
- **正文没写「做完判据」的子项 = 13**（`criterion = NO_CRITERION`，逐条在下面标出）
- ⛔ 未出现 `ALL_SUB_ITEMS_DONE`（16 条里**没有**一条是「所有子项都已完成」）

### ⭐ 本轮**推翻账本**的三条新实测（最有价值）

| # | 子项 | 账本原文 | 本轮实测 |
|---|---|---|---|
| 1 | `A8·#128-周all` | 「周 `--all` **从未跑**：`grep -c 全量备份 backup_log.txt` = 0」 | **已跑**：`backup_log.txt:28683` `=== 全量备份 2026-09-25 15:37:39 ===`，含分钟线 10029.9 MB |
| 2 | `A8·#134-不记源大小` | 审计当时「未部署（09-24 16:02 的 manifest 里没有新字段）」 | **已部署**：`backups/20260925_153739/manifest.json` 含 `src_bytes` + `produced_bytes` |
| 3 | `6·2-4周闸门核对日` | F 类订正写「2–4 周闸门**无核对日**（准则 12 缺口）」 | **有**：`scheduled_tasks.json` 两条 durable 任务 `e5efcd43`（10-08）/ `54cf6402`（10-22），后者自带核对命令 |

### 另一条高价值发现（不是推翻，是补全）

`A7·#72` / `72·接线` / `D1·接线` 三条指向同一个动作，而**接线补丁本身已经建好**：
`scripts/_patch_watchdog_72.py` 自陈「默认只写预备件（`scripts/_watchdog_bat_v2.bat.txt`），⛔ 不动 `watchdog.bat`；要落地必须显式 `--apply`，而 `--apply` 自带『watchdog 在跑就拒绝』的闸门」。
⇒ 真实剩余**不是「造工具」**，是**一步 `--apply`（需先停 watchdog）**。这也说明 `D1·①`（状态格口径）里那句「状态格目前是空的」与同一格的 `**未修**` 不能同时为真。

---

## 逐条

### `6` —— 🧭 2026-09-23 夜场产出入口（⚠ 本节是快照，不是索引 —— 见 A39）

（7 个子项）

#### 🚧 `6·①数据接入` — STILL_OPEN

- **sub_desc（逐字）**：**数据接入**：从哪读前向观测、怎么落库 —— 未做
- **criterion**：`NO_CRITERION`
- **evidence**：换通路两测：`grep -rn "forward_shadow" --include=*.py src/ scripts/ tests/` ⇒ 除定义文件 `src/agent/forward_shadow_gate.py` 自身外 0 命中；只读 SQL `SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%shadow%'` ⇒ []（无落点表）。模块自己编号列出该项为未做。
- **symbol**：src/agent/forward_shadow_gate.py:167（未做清单①）· judge / ShadowInput
- **falsifier**：若出现承载前向观测的表（表名含 shadow 且被 gate 消费），或 `forward_shadow_gate` 出现调用方，则本判被推翻。
- **note**：⚠ 原正文另有上下文：该数据侧工作已被 2026-09-24 01:3x 的检查【暂缓】（原文「⏸ 暂缓「前向影子的数据侧」（⚠ 它的输入不存在）」）⇒ 它是「按决定暂停」，不是「没人管」。

#### 🚧 `6·②悲观填充` — STILL_OPEN

- **sub_desc（逐字）**：**悲观填充**（买按不利上界/卖按不利下界）—— 未做
- **criterion**：`NO_CRITERION`
- **evidence**：`src/agent/forward_shadow_gate.py:168` 逐字「② **悲观填充**（买按不利上界 / 卖按不利下界）—— 未做」；该文件 175 行全文只有 3 个纯函数 `calendar_floor_obs`/`min_obs_required`/`judge`，无填充逻辑；模块 docstring `:10` 逐字「⛔ **数据接入 / 填充规则 / 涨停判定都不在这里**」。
- **symbol**：src/agent/forward_shadow_gate.py:168 · 模块 docstring:9-10
- **falsifier**：若 `forward_shadow_gate` 或某上游出现「买取不利上界 / 卖取不利下界」的实现，则本判被推翻。

#### 🚧 `6·③涨停日不计观测` — STILL_OPEN

- **sub_desc（逐字）**：**涨停日按未成交不计观测**（⚠ 实测基础发生率 1.12% / 流动性子集 1.67%）—— 未做
- **criterion**：`NO_CRITERION`
- **evidence**：`src/agent/forward_shadow_gate.py:169` 逐字同上；`grep -n "涨停\|limit_up" src/agent/forward_shadow_gate.py` ⇒ 0 命中。
- **symbol**：src/agent/forward_shadow_gate.py:169
- **falsifier**：若 gate 或其上游出现「涨停日剔除 / 不计观测」分支且可喂靶触发，则本判被推翻。

#### 🚧 `6·④剔除报告审查` — STILL_OPEN

- **sub_desc（逐字）**：**剔除 >15% 报告 / >30% 审查** —— 未做
- **criterion**：`NO_CRITERION`
- **evidence**：`src/agent/forward_shadow_gate.py:170` 逐字；`grep -n "15%\|30%" src/agent/forward_shadow_gate.py` ⇒ 0 命中（两个阈值常量不在）。
- **symbol**：src/agent/forward_shadow_gate.py:170
- **falsifier**：若出现 15% / 30% 两个剔除阈值常量及其分支，则本判被推翻。

#### 🚧 `6·⑤D5挂载点` — STILL_OPEN

- **sub_desc（逐字）**：**D5 的挂载点** —— ⚠ 本模块**没有消费者**：D5 逻辑门禁要挂的正是「前向影子入口」，而那要等本模块②③做完、且**用户点头**（属行为变更）。
- **criterion**：正文自写判据＝等②③做完 + 用户点头（属行为变更）
- **evidence**：`grep -rn "forward_shadow" --include=*.py src/ scripts/ tests/`（换通路：全仓 .py）⇒ 消费者 0；`src/agent/forward_shadow_gate.py:171-174` 逐字「⚠ 本模块**没有消费者**…⇒ ⚠ **本模块当前对线上行为的影响 = 零**（未接线）」。
- **symbol**：src/agent/forward_shadow_gate.py:171-174 · judge()
- **falsifier**：若 `judge()` / `ShadowInput` 出现任何生产调用点（src/ 内非测试代码），则本判被推翻。

#### 🚧 `6·沙箱白名单第二阶段` — STILL_OPEN

- **sub_desc（逐字）**：沙箱白名单：第一阶段（审计模式）已接线（`src/agent/sandbox_whitelist_audit.py` → `src/agent/factor_generator.py:_wl_probe`），第二阶段（真拒绝）未做
- **criterion**：模块自己给的门禁（非原文判据）：误杀率 <10% 才切；4 周内样本 <50 则不做第二阶段决策
- **evidence**：`src/agent/sandbox_whitelist_audit.py:9-10` 逐字「⛔ **不是**：执行前的硬验证。⚠ **那是【第二阶段】**，且必须先有本阶段累积的误杀率（⚠ 用户 09-24 定的：<10% 才切；⚠ 且**4 周内样本 <50 则不做第二阶段决策**）」；`:250 audit_nonblocking` 只做审计、非阻断 ⇒ 第一阶段在、真拒绝不在。⚠ 按被查对象【自己声明的规矩】改口径：这一半是【**设计如此**】的延后（它自陈是第二阶段），不是遗漏。
- **symbol**：src/agent/sandbox_whitelist_audit.py:9-10,250 · src/agent/factor_generator.py:_wl_probe
- **falsifier**：若出现审计模式之外的「执行前硬验证/拒绝」接线，或用户把门禁改成现在就切，则本判被推翻。

#### ✅ `6·2-4周闸门核对日` — ALREADY_DONE

- **sub_desc（逐字）**：2–4 周闸门**无核对日**（准则 12 缺口）
- **criterion**：NO_CRITERION（该子项本身就是「缺核对日」，故原文没有判据）
- **evidence**：本轮实measure：`~/.claude/scheduled_tasks.json` 内**两条 durable 任务已在**（只打印非敏感键）—— `id=e5efcd43` `cron="37 9 8 10 *"`（=**2026-10-08 09:37**，prompt 自述「白名单审计 phase-1 —— 第 1 次核对（准则12；落于 2026-09-24 01:5x，核对日 2026-10-08）」）· `id=54cf6402` `cron="43 9 22 10 *"`（=**2026-10-22 09:43**，prompt 逐字含「**核对命令**：`python scripts/wl_audit_metrics.py`」）⇒ **核对日 + 核对方式都在**，与准则 12 的两项要求对齐。
- **symbol**：~/.claude/scheduled_tasks.json:e5efcd43 / 54cf6402 · scripts/wl_audit_metrics.py
- **falsifier**：若这两条任务被删、cron 被改，或到 2026-10-08 / 10-22 未触发（本次我未验 lastFiredAt 与启用态），则本判被推翻。
- **note**：⚠ 这条与账本 F 类订正【不一致】：订正文本写「2–4 周闸门**无核对日**（准则 12 缺口）」，而任务在 09-24 01:5x 就已建。


### `A7` —— 🚧 活动挂起项

（1 个子项）

#### 🚧 `A7·#72` — STILL_OPEN

- **sub_desc（逐字）**：`#72` 是【纯接线缺口】：`scripts/watchdog_ctl.py`（9469 B）与 `tests/test_watchdog_budget.py`（16 passed）都已就绪，而 `watchdog.bat` 对 `watchdog_ctl` 的引用实测 = 0，四处 `timeout.exe`（`:52,82,84,87`）原样还在
- **criterion**：`NO_CRITERION`
- **evidence**：`grep -n "watchdog_ctl\|timeout\.exe" watchdog.bat` ⇒ 4 行 timeout.exe（:52/:82/:84/:87），0 行 watchdog_ctl。⚠ 换通路补量后新增一条事实：接线补丁**本身已建好** —— `scripts/_patch_watchdog_72.py` 自陈「⚠ 本文件**默认只写预备件**（`scripts/_watchdog_bat_v2.bat.txt`），⛔ 不动 `watchdog.bat`。要真正落地必须显式 `--apply`，而 `--apply` 自带『watchdog 在跑就拒绝』的闸门」。
- **symbol**：watchdog.bat:52,82,84,87 · scripts/_patch_watchdog_72.py · scripts/watchdog_ctl.py（9469 B）· tests/test_watchdog_budget.py
- **falsifier**：若 `watchdog.bat` 内出现 `watchdog_ctl` / `call :pace` / `call :prestart`（即 `--apply` 已跑），则本判被推翻。


### `A8` —— 🚧 活动挂起项

（13 个子项）

#### ✅ `A8·#62` — ALREADY_DONE

- **sub_desc（逐字）**：**已修** `#62`（manifest `AI记忆` 0.1MB→1.5MB）
- **criterion**：正文自写判据＝manifest 内该项不再报 0.1MB
- **evidence**：`backup_data.py:31` 有 `(DATA_DIR / "database" / "agent_memory.db", True, "AI记忆")`；最新 `<EXCLUDED_DATA_ROOT>/backups/20260925_153739/manifest.json` 该项 = `"1.6 MB"`（`src_bytes` 1622016）⇒ 不再是 0.1MB 量级。
- **symbol**：backup_data.py:BACKUP_ITEMS:31 · <EXCLUDED_DATA_ROOT>/backups/20260925_153739/manifest.json
- **falsifier**：若后续某个 manifest 里「AI记忆」回到 0.1MB 量级，则本判被推翻。

#### ✅ `A8·#63` — ALREADY_DONE

- **sub_desc（逐字）**：**已修** `#63`（`68d6cef` ∈ HEAD）
- **criterion**：正文自写判据＝`68d6cef` 在 HEAD 祖先里
- **evidence**：`git merge-base --is-ancestor 68d6cef HEAD` ⇒ rc=0（`ANCESTOR=yes`）。
- **symbol**：git:68d6cef
- **falsifier**：若 `git merge-base --is-ancestor 68d6cef HEAD` 返回非 0，则本判被推翻。

#### ✅ `A8·#129` — ALREADY_DONE

- **sub_desc（逐字）**：**已修** `#129`（`backup_data.py:94-106` 空间预检）
- **criterion**：正文自写判据＝需要「源大小 × 1.2 + 500 MB 余量」的可用空间，不够就跳过该件并写明
- **evidence**：`backup_data.py:101-112` 命中逐字注释「⚠ #129（2026-09-19 修，审计发现）：**先查可用空间**」，随后 `_need = _src_size_bytes(path)` / `_free = shutil.disk_usage(backup_dir).free` / `_margin = 500 * 1024 * 1024` ⇒ 判据所述三项齐备。
- **symbol**：backup_data.py:_src_size_bytes / backup()
- **falsifier**：若该预检分支被删，或阈值被改成不生效（如 `_free < 0`），则本判被推翻。

#### ✅ `A8·#130` — ALREADY_DONE

- **sub_desc（逐字）**：**已修** `#130`（`vacuum_db.py:34` busy_timeout=30000）
- **criterion**：正文自写判据＝给 30s 等待，让它真等到空窗
- **evidence**：`vacuum_db.py:34` 逐字 `conn.execute("PRAGMA busy_timeout=30000")` —— ⚠ 路径是**仓根** `./vacuum_db.py`（⛔ 不在 `scripts/`，账本原写「`vacuum_db.py`」未带目录，与实测一致）；其上方注释逐字「⚠ #130（2026-09-19 修）：**没有 busy_timeout** ⇒ …」。
- **symbol**：vacuum_db.py:vacuum
- **falsifier**：若 `PRAGMA busy_timeout` 被删或值改为 0，则本判被推翻。

#### ✅ `A8·#133` — ALREADY_DONE

- **sub_desc（逐字）**：**已修** `#133`（`backup_task.bat` 16 处 python 全带 `-X utf8`）
- **criterion**：正文自写判据＝16 处 python 调用全带 `-X utf8`
- **evidence**：`grep -c -- "-X utf8" backup_task.bat` ⇒ **16**（与正文的 16 逐字吻合）。
- **symbol**：backup_task.bat
- **falsifier**：若 `grep -c -- "-X utf8" backup_task.bat` 不再等于 16，则本判被推翻。

#### 🚧 `A8·#131` — STILL_OPEN

- **sub_desc（逐字）**：**未修** `#131`（三条路径裸 `VACUUM` 无互斥：`vacuum_db.py:35` · `scripts/optimize_db.py:102,127` · `src/agent/data_lifecycle.py:264-267` 连 busy_timeout 都没有）
- **criterion**：`NO_CRITERION`
- **evidence**：三条 VACUUM 路径本轮实测都在：仓根 `vacuum_db.py:35 conn.execute("VACUUM")`（有 `busy_timeout=30000`、无跨进程锁）· `scripts/optimize_db.py:127 conn.execute("VACUUM")`（有 `busy_timeout=5000`、无锁）· `src/agent/data_lifecycle.py:276 conn.execute("VACUUM")`（`timeout=30`；该处注释**自己逐字写着**「⚠ **残留（如实记，⛔ 未做）**：三条路径之间**仍无互斥**（没有跨进程锁）」）⇒ 无任何跨进程互斥。
- **symbol**：src/agent/data_lifecycle.py:264-283 · scripts/optimize_db.py:126-127 · vacuum_db.py:vacuum
- **falsifier**：若出现跨进程锁（文件锁 / job_lock 类）被三条 VACUUM 路径共用，则本判被推翻。

#### ✅ `A8·#134-不记源大小` — ALREADY_DONE

- **sub_desc（逐字）**：`#134`（manifest 用中文 key、不记源大小）—— ⚠ 「不记源大小」那半【已修且已提交】（`backup_data.py:_src_size_bytes` + `produced_bytes`，commit 85cc67c 经 merge-base 证实是 HEAD 祖先）
- **criterion**：正文自写判据＝manifest 记下源大小 / 产出字节，且在运行中生效
- **evidence**：⚠ 本轮新增实测（**推翻审计当时的「未部署」**）：`<EXCLUDED_DATA_ROOT>/backups/20260925_153739/manifest.json` 现含 `"src_bytes": {...}` 与 `"produced_bytes": {...}`（各 4 项、逐项字节数）⇒ 代码与**部署**都到齐（审计当时引的是 09-24 16:02 的 manifest，其中无新字段）。
- **symbol**：backup_data.py:_src_size_bytes / produced_bytes · <EXCLUDED_DATA_ROOT>/backups/20260925_153739/manifest.json
- **falsifier**：若后续 manifest 又缺 `src_bytes` / `produced_bytes` 字段，则本判被推翻。

#### 🚧 `A8·#134-中文key` — STILL_OPEN

- **sub_desc（逐字）**：`#134` 的另一半：manifest **用中文 key**（⚠ 刻意留给用户裁）
- **criterion**：NO_CRITERION（待用户裁）
- **evidence**：最新 manifest（20260925_153739）键名仍为中文：`"ML模型文件"` / `"AI记忆"` / `"日线+交易记录"` / `"分钟线训练数据(大)"`；而 `backup_data.py:147` 新增的两个键是英文（`"src_bytes"` / `"produced_bytes"`）⇒ 中文/英文混用仍在。
- **symbol**：backup_data.py:BACKUP_ITEMS:31 · <EXCLUDED_DATA_ROOT>/backups/20260925_153739/manifest.json
- **falsifier**：若 manifest 键名改为纯 ASCII，或用户裁定「中文 key 保留」，则本判被推翻。

#### ✅ `A8·#128-周all` — ALREADY_DONE

- **sub_desc（逐字）**：**半** `#128`（手工备份在 10.31GB，但周 `--all` **从未跑**：`grep -c 全量备份 backup_log.txt` = 0）
- **criterion**：正文自写判据＝`grep -c 全量备份 backup_log.txt`（原文为 0）
- **evidence**：⚠ 本轮实测（当轮新事实）：`grep -n "全量备份" backup_log.txt` ⇒ `28683:=== 全量备份 2026-09-25 15:37:39 ===`，该次产出 `分钟线训练数据(大): 10029.9 MB` ⇒ 周 `--all` **已跑过**（今天 15:37），判据值由 0 变 1。
- **symbol**：backup_log.txt:28683 · backup_task.bat:105（`--all` 调用）
- **falsifier**：若该行不是 `--all` 路径产出（而是别的手工调用写出），则本判被推翻。⚠ 未核：我见到日志尾部有「完成」，但**未验**这次运行与调度任务的归属关系。

#### ✅ `A8·#132` — ALREADY_DONE

- **sub_desc（逐字）**：⭐⭐ **`#132` 已加固**：`cleanup_old()` 原来**无条件删旧备份**…✅ 修法 = 把 `results` 传进去，**判据 = 「本次有没有真的备到东西」**：至少一项产出了大小（`… MB`）才允许清理，否则跳过并明说。（五格自证：全 FAILED 删 0 · 全 missing 删 0 · 全 SKIPPED 空间不足 删 0 · 有一项 MB 删 2 · 旧式调用与改前一致删 2）
- **criterion**：正文自写判据＝至少一项产出 `… MB` 才允许清理（五格自证）
- **evidence**：`backup_data.py:191` 逐字 `ok = [k for k, v in results.items() if str(v).endswith(" MB")]`，`:192-195` 无产出则打印并 `return`（不清理）⇒ 判据在代码里。⚠ 当日运行侧的另一条读数：15:33 那次 `分钟线训练数据(大): skipped (large, use --all)` 仍执行了「删除旧备份: 20260914_153002」—— 与「至少一项产出 MB」一致（其余三项都产出 MB）。
- **symbol**：backup_data.py:cleanup_old（:191 判据 / :192-195 跳过）
- **falsifier**：若 `cleanup_old` 的 `endswith(" MB")` 判据被删、或改回只拦 `FAILED`，则本判被推翻。

#### 🚧 `A8·cleanup_old-docstring` — STILL_OPEN

- **sub_desc（逐字）**：另记：`backup_data.py:cleanup_old` 的 docstring 仍写「只要有一项 `FAILED` 就跳过清理」，与它同函数已加宽的代码不一致 ⇒ 该 docstring 也该改
- **criterion**：正文自写判据＝docstring 与代码一致
- **evidence**：`backup_data.py:163 def cleanup_old` 的 docstring `:173` 逐字「✅ **修法**：把 `results` 传进来，**只要有一项 `FAILED` 就跳过清理**并明说。」，而同函数体 `:181-195` 的实际判据已加宽为「至少一项产出 `… MB`」⇒ docstring 与代码仍不一致。
- **symbol**：backup_data.py:cleanup_old（docstring :166-179 vs 函数体 :180-195）
- **falsifier**：若 docstring 被改成与 `:191` 判据一致（或删去该句），则本判被推翻。

#### 🚧 `A8·PT2H上限` — STILL_OPEN

- **sub_desc（逐字）**：⚠ **仍需你裁的**：`backup_task.bat` 的 PT2H 上限（`plan` 记「配置变更，无授权记录，未动」）
- **criterion**：NO_CRITERION（待用户裁）
- **evidence**：`backup_task.bat:21` 逐字 `REM The task limit is PT2H => on 09-21 the task was killed at 17:30 and EVERY LINE`；`:105` 仍是 `"%PYTHON%" -X utf8 "backup_data.py" --all`。⚠ 该上限属**计划任务定义**（schtasks），不在 .bat 内 ⇒ 本轮未动它。
- **symbol**：backup_task.bat:21,105
- **falsifier**：若 schtasks 里该任务的执行时限已从 PT2H 改掉（或用户裁定保留 PT2H），则本判被推翻。

#### ✅ `A8·重排后首个验证窗口` — ALREADY_DONE

- **sub_desc（逐字）**：**今天周五 15:30 是重排后第一个可验证窗口（尚未发生）**
- **criterion**：正文自写判据＝该窗口发生且行为符合预期
- **evidence**：⚠ 当轮新事实：`backup_log.txt` 今日出现两次运行 —— `=== 关键备份 2026-09-25 15:33:02 ===`（含 `分钟线训练数据(大): skipped (large, use --all)`、删除 20260914_153002）与 `=== 全量备份 2026-09-25 15:37:39 ===`（含分钟线 10029.9 MB、删除 20260915_153002）⇒ 窗口已发生。
- **symbol**：backup_log.txt:28675-28690
- **falsifier**：若这两条日志来自手工运行而非重排后的调度任务（重建后的第一个窗口其实没跑），则本判被推翻。⚠ 未核：本次我只量到「跑了且有序」，未验调度归属。


### `A11` —— 🚧 活动挂起项

（1 个子项）

#### 🚧 `A11·重跑两因子` — STILL_OPEN

- **sub_desc（逐字）**：回补达标后要【重跑 `ps_ttm`/`pcf_ncf` 两个因子】于同口径窗口，之后再谈改 `AVAILABLE_SINCE` 的声明（⚠ 勿跨口径借结论）
- **criterion**：正文自写判据＝同口径窗口重跑两因子，之后才谈改声明
- **evidence**：① 数据侧已具备（本轮只读实测 `valuation_baostock_hist`：`symbol LIKE '6%' AND date<'2025-01-01'` ⇒ **3,753,168 行**，其中 `ps_ttm IS NOT NULL` 亦 **3,753,168** ⇒ 无缺口）② 但「重跑」无痕迹、且声明本身仍是被推翻的旧口径：`src/agent/factor_library.py:30` 逐字 `"valuation_baostock": "2025-08-01", # valuation_baostock_hist(ps_ttm/pcf_ncf 仍只 1 年, value 已证伪)`；`src/agent/factor_registry.py:84-85` 逐字「估值全死(value 已证伪), **源仍仅 1 年(baostock)**」。
- **symbol**：src/agent/factor_library.py:AVAILABLE_SINCE:30 / _ps_ttm / _pcf_ncf · src/agent/factor_registry.py:84-85 · src/agent/factor_backtester.py:463-465
- **falsifier**：若出现同口径下 `ps_ttm`/`pcf_ncf` 的重跑产物（回测/登记簿的新行），或 `AVAILABLE_SINCE` 已改，则本判被推翻。


### `A41` —— 🚧 活动挂起项

（6 个子项）

#### ✅ `A41·①github复验` — ALREADY_DONE

- **sub_desc（逐字）**：**实例①（今晚）**：`work-style-external-research-source-classes.md` 三处写「**`github.com` 本机不可达（8s 超时）**」，而 **2026-09-23 13:0x 实测：可达 0.56s**
- **criterion**：正文自写判据＝三处措辞被复验并订正
- **evidence**：`~/.claude/projects/C--Users-<USER>/memory/work-style-external-research-source-classes.md` 三处均已标翻转：`:27` / `:37`（原值被划掉 + 「⚠⚠ 2026-09-23 翻转 ⇒ 见文末订正」）/ `:77`（「⚠⚠ **末句的 github.com 已作废（2026-09-23）：见文末订正**」），`:81` 起有整段订正（含 200 / 0.56s 与对照项）。
- **symbol**：memory/work-style-external-research-source-classes.md:27,37,77,81-92
- **falsifier**：若三处措辞又回到「不可达」而未带复验日，则本判被推翻。

#### ✅ `A41·②baostock复验` — ALREADY_DONE

- **sub_desc（逐字）**：**实例②（同晚）**：「`baostock` **慢易封**」—— ⚠ **没测就写**（实测 10 行/0.6s）
- **criterion**：正文自写判据＝补一次实测（10 行 / 0.6s）
- **evidence**：旁证（非复跑）：`src/data/sources/baostock_client.py` 已把该源的网络失败当**已知抖动**处理（`:275` 失败分支 + `_record_failure()` 熔断计数，`:70/:142/:148/:212/:232` 用 warning）。⚠ 我**未再发起外部请求**复跑 baostock 探活 ⇒ 这一半是**转述正文**，未独立复算。
- **symbol**：src/data/sources/baostock_client.py:275,_record_failure
- **falsifier**：若再次实测 baostock 的实际延迟/可用性与「10 行 / 0.6s」量级不符，则本判被推翻。

#### ✅ `A41·量具` — ALREADY_DONE

- **sub_desc（逐字）**：①**量具已落地**：`scripts/_scan_nature_claims.py`（扫描「性质词 × 目标词 且无复验标记」的记忆/docs 行）
- **criterion**：正文自写判据＝量具存在且能同时跑出「命中」与「对照」两类数
- **evidence**：`scripts/_scan_nature_claims.py`（5065 B）在；`:56` 有复验标记正则、`:90-91` 打印命中数、`:112-114` 打印**对照**（带复验标记的行）并在对照为 0 时打印「两种读法」的自我告警（⛔ 不是恒真判据）。
- **symbol**：scripts/_scan_nature_claims.py:_VERIFIED / main
- **falsifier**：若该脚本被删，或其对照分支（`:112-114`）被移除（判据变恒真），则本判被推翻。

#### ✅ `A41·不接钩子` — ALREADY_DONE

- **sub_desc（逐字）**：⇒ **决定：只做报告工具，⛔ 不接 Stop 钩子**
- **criterion**：正文自写判据＝不接钩子（设计如此）
- **evidence**：正文逐字给出依据（「先量了精度，结论是【不配当闸】：命中 116 行 / 374 文件…真阳性 ≈ 25%」）⇒ 属**已作出的决定**（没有「做完」那一天）；本轮只读复核未见该脚本被接进 git 钩子链。⚠ 该决定属 🧊（已裁决/设计如此）类，不建议按「未收口」计。
- **symbol**：scripts/_scan_nature_claims.py · （未接钩子）
- **falsifier**：若该脚本出现在 `.claude/settings.json` 的 Stop 钩子或 pre-commit 链里，则本判被推翻。

#### 🚧 `A41·频率措辞判据` — STILL_OPEN

- **sub_desc（逐字）**：⇒ **新增判据（本项产出）**：`不可达/易封/慢/已死` 里凡是**频率**措辞（常常/时不时/容易/经常）⇒ **必须 N 次采样**才可判翻转；单次反例只够判「**本次可达**」
- **criterion**：正文自写判据＝该判据被落到可复用的地方（记忆 / 文档 / 脚本）
- **evidence**：该判据在记忆里**检索不到**：`grep -n "采样" ~/.claude/projects/C--Users-<USER>/memory/work-style-external-research-source-classes.md` ⇒ **0 命中**；而同文件 `:81-92` 的订正段仍以**单次采样**（200 / 0.56s）表述 github 可达性 ⇒ 判据与它自己的实例不一致。
- **symbol**：memory/work-style-external-research-source-classes.md:81-92 · scripts/_scan_nature_claims.py
- **falsifier**：若该「N 采样」判据被写进记忆或脚本（有可 grep 到的落点），则本判被推翻。

#### 🚧 `A41·github措辞订正` — STILL_OPEN

- **sub_desc（逐字）**：（F 类订正要求）github 措辞应为『**可达但慢且间歇**』（6 采样 4/6、延迟 2.80–8.01s、2 次 8s 超时）而非『不可达』
- **criterion**：正文（F 类订正）自写判据＝按 N 采样分布订正措辞
- **evidence**：记忆原文 `:88-92` 仍是**单次**三项（`200 0.56s` / `200 1.50s` / `200 2.07s`）+ 对照，**未出现**「4/6」「2.80–8.01s」这类分布描述（同文件 `grep -n "采样"` = 0）。
- **symbol**：memory/work-style-external-research-source-classes.md:81-92
- **falsifier**：若该文件出现 N 采样分布（如「6 采样 4/6」）的措辞，则本判被推翻。


### `A29` —— 🚧 活动挂起项

（3 个子项）

#### ✅ `A29·同域确认` — ALREADY_DONE

- **sub_desc（逐字）**：（本行不关的另一半之一）「与 A11 同域（同一个脚本、同一段 SQL）⇒ ⚠ 补沪市【跑之前】值得先确认它没在静默漏别的行」
- **criterion**：正文自写判据＝确认那些 `get_universe` 没在静默漏行（射程）
- **evidence**：① 射程已量（本轮实测）：4 个 `get_universe()` 副本 —— `backfill_valuation_universe.py:65` · `backfill_stock_daily_2016.py:51` · `backfill_etf_daily_2016.py:48` · `backfill_minute_tushare.py:117` —— 谓词**逐字同一形状** `(COALESCE(list_date,'')='' OR list_date <= ?) AND (COALESCE(delist_date,'')='' OR delist_date >= ?)`；② 对象已消失：本轮只读实测 `stocks` 表整数格式行 = **0**（`list_date` 长度 10 = 6459 / NULL = 2158；`delist_date` 长度 10 = 439）；③ 「补沪市【跑之前】」这个窗口已过去（补沪市已完成）。
- **symbol**：backfill_valuation_universe.py:get_universe · backfill_stock_daily_2016.py:get_universe · backfill_etf_daily_2016.py:get_universe · backfill_minute_tushare.py:get_universe
- **falsifier**：若 `stocks` 表重新出现长度 8（整数）日期行，则本判被推翻。

#### 🚧 `A29·多收加固` — STILL_OPEN

- **sub_desc（逐字）**：（本行不关的另一半之二）**「`get_universe()` 里 `INTEGER <= TEXT` 恒真 ⇒ 多收」的加固** —— ⚠ 这两件我**没做**
- **criterion**：`NO_CRITERION`
- **evidence**：四个 `get_universe()` 的谓词本轮实测**未动**（仍是 `list_date <= ?` / `delist_date >= ?` 裸比较）。两条限定都取自被查对象自己的声明：(a) `src/data/universe.py:216-220` 注释逐字「⚠ `today_str`（YYYYMMDD）**另有用途，不许改格式**…⇒ 只给**写库**这两处另起 ISO 变量」⇒ **修在写者侧是本仓已声明的路线**；(b) 对象数当前 = 0（见上一条）⇒ 属**潜伏**而非现行故障（准则 20 形状：被「整数行 0」这个默认值挡着）。
- **symbol**：backfill_valuation_universe.py:get_universe · backfill_stock_daily_2016.py:get_universe · backfill_etf_daily_2016.py:get_universe · backfill_minute_tushare.py:get_universe · src/data/universe.py:206-220
- **falsifier**：若四个 `get_universe()` 出现显式类型归一（如按 ISO 比较 / CAST），或写者侧再出现整数行，则本判被推翻。

#### ❓ `A29·存量去向` — UNDECIDABLE

- **sub_desc（逐字）**：⚠ **未核**：「迁移了」还是「变成 NULL 了」我**判不了**（`list_date` 有 2158 个 NULL）
- **criterion**：`NO_CRITERION`
- **evidence**：本轮只读实测得到与原文一致的现状（`list_date` NULL = **2158**、长度 10 = 6459；长度 8 = 0），但**「迁移」与「转 NULL」在当前数据上不可区分**：两者留下的观测量相同（没有长度 8 的行）⇒ 我**没有**能分开它们的通路（迁移前的库快照不存在）。
- **symbol**：src/data/universe.py:196-220（today_iso）· 库表 stocks
- **falsifier**：若找到 09-23 迁移前的库快照/备份（含整数行），或发现把 `list_date` 写成 NULL 的分支，则可判定其一、本判被推翻。


### `A51` —— 🚧 活动挂起项

（1 个子项）

#### 🚧 `A51·失败原因升warning` — STILL_OPEN

- **sub_desc（逐字）**：**③ 剩下的真问题（轻得多）**：失败原因走 **debug 级** ⇒ **默认日志级别下运维看不到**；⚠ 建议**升到 warning**（只对「首次」或「按符号去重」），否则「失败了但看不到原因」这条可观测性缺口仍在。
- **criterion**：正文自写判据＝升到 warning（只对首次 / 按符号去重）
- **evidence**：`src/data/sources/baostock_client.py:275` 仍逐字 `logger.debug("baostock 查询失败或错位 %s: %s %s", code, …)`（紧随其后 `_record_failure()` 熔断计数）；同文件其它失败点是 `logger.warning`（`:70/:142/:148/:212/:232`）⇒ 不是模块级口径，是**这一处**未升。
- **symbol**：src/data/sources/baostock_client.py:275（对照 :70/:142/:148/:212/:232）
- **falsifier**：若 `:275` 改成 `logger.warning`（或加了首次/去重后仍可见的通道），则本判被推翻。


### `A52` —— 🚧 活动挂起项

（6 个子项）

#### 🚧 `A52·Step0` — STILL_OPEN

- **sub_desc（逐字）**：**Step 0 影子通道**：LLM **同时**产出 ①股票名单 ②**因子表达式**，两者都落**新表**；判据 = 新表有行 **且** `recommendations_json` **逐字节不变**。
- **criterion**：正文自写判据＝新表有行 且 recommendations_json 逐字节不变
- **evidence**：只读 SQL `SELECT name FROM sqlite_master WHERE type='table' AND (name LIKE '%shadow%' OR name LIKE '%expr%')` ⇒ []（**无新表**）⇒ 判据第一半（新表有行）不成立。
- **symbol**：（待建的新表）· src/agent/orchestrator.py:_stage_ai_select
- **falsifier**：若出现承载 LLM 原始产出（名单 + 表达式）的新表且被写入，则本判被推翻。

#### 🚧 `A52·Step1` — STILL_OPEN

- **sub_desc（逐字）**：**Step 1**：接 `fact_checker` 进 LLM 路径（现只在 `:1594`/`:1967` 旁白层）；判据 = **喂编造代码 `999999` 必须红**。
- **criterion**：正文自写判据＝喂编造代码 999999 必须红
- **evidence**：`grep -n "fact_checker\|FactChecker" src/agent/orchestrator.py` ⇒ 三处：`:1621`（`cross_validate_signal`，紧邻注释逐字「Cross-validation: advisory only, **does NOT block execution**」）· `:1994`（`calibrate_confidence`，注释逐字「校准值当前闭环里没有下游消费者」）· `:2471`（briefing 层 `fc.check(briefing…)`）⇒ **均不在 ai_select 路径上**，且第一处自陈**不阻断执行**。
- **symbol**：src/agent/orchestrator.py:1621 / :1994 / :2471（对照 :1116 _stage_ai_select）
- **falsifier**：若 `_stage_ai_select` 的产出被 `fact_checker` 校验、且喂编造代码会拦，则本判被推翻。

#### 🚧 `A52·Step2` — STILL_OPEN

- **sub_desc（逐字）**：**Step 2**：**干掉 0.5 常量**；判据 = **不同 prompt 必须产出不同的分数向量**（否则仍 FAIL）。⚠ **这是「共同选股」成立的前提**。
- **criterion**：正文自写判据＝不同 prompt 必须产出不同的分数向量
- **evidence**：`src/agent/orchestrator.py:AI_SELECT_FALLBACK_SCORE = 0.5`（模块级常量）；`_stage_ai_select` 对 `candidates[:6]` **逐只用同一常量**赋 `confidence` 与 `combined_score` ⇒ 分数向量与 prompt 无关 ⇒ 判据仍 FAIL。⚠ 已知已做「最小改正」（具名 + `score_source` 标源 + info 日志），F 类订正亦记明「Step 2 自己的判据『不同 prompt ⇒ 不同分数向量』未过」。
- **symbol**：src/agent/orchestrator.py:AI_SELECT_FALLBACK_SCORE / AI_SELECT_FALLBACK_TAG / _stage_ai_select
- **falsifier**：若候选间分数随 prompt 变化（不再是同一常量），则本判被推翻。

#### 🚧 `A52·Step3` — STILL_OPEN

- **sub_desc（逐字）**：**Step 3**：B 线因子表达式走**既有审判台**（`constraint_judge` 六关 + `family_wise` + `backtest_overfit` + IC/PBO）—— **不新造评判机制**。
- **criterion**：正文自写判据＝因子表达式（B 线产物）真的进了既有审判台
- **evidence**：前提不存在：Step 0 要求 LLM 产出**因子表达式**，而本项目**已有**的生成管线产的是 Python 代码（`src/agent/factor_generator.py:1` 逐字「因子生成闭环(立项B): LLM 写因子代码 → 沙箱执行 → 未来函数检测 → backtest_generated → 人审」）；本轮同 Step 0 测法查表 ⇒ []（表达式无落点）⇒ 无对象可审。
- **symbol**：src/agent/constraint_judge.py:_gate4_pbo / _gate5_signflip · src/agent/factor_generator.py:1
- **falsifier**：若 LLM 产出的因子表达式被写入某表并提交到 `constraint_judge`，则本判被推翻。

#### 🚧 `A52·Step3.5` — STILL_OPEN

- **sub_desc（逐字）**：**Step 3.5 合并口径**：LLM 名单×因子分数怎么合？⚠ **默认应是「LLM 名单作为【一个信号】进既有池」，不是旁路加权** —— 因为既有池有闸门、旁路没有。**此处需定口径**（属 A38 本体）。
- **criterion**：NO_CRITERION（正文自写「此处需定口径」= 尚无判据）
- **evidence**：正文逐字把口径定为「需定」并归入 A38 本体；本轮在账本/决策页未检索到该口径的裁决记录。⚠ 它依赖 Step 0 / Step 2 的产物，而两者均未做。
- **symbol**：（口径待定）· src/agent/orchestrator.py:_stage_ai_select
- **falsifier**：若出现「LLM 名单作为一个信号进既有池」的口径裁决记录（用户点名），则本判被推翻。

#### 🚧 `A52·Step4` — STILL_OPEN

- **sub_desc（逐字）**：**Step 4** 🔴：开开关 = **交易路径** ⇒ **仍需你点头**，我不自行开。
- **criterion**：正文自写判据＝用户点名后才开
- **evidence**：`src/agent/orchestrator.py:AI_SELECT_ENABLED = False`，同段注释逐字「⚠ 与 `paper_broker.FAST_TRACK_READ_ONLY` 同模式：**故意不放 config**。要重新启用必须**改代码**」⇒ 未开，且本轮未见点名记录。
- **symbol**：src/agent/orchestrator.py:AI_SELECT_ENABLED
- **falsifier**：若用户点名授权打开（并有裁决记录），则本判被推翻。


### `A53` —— 🚧 活动挂起项

（4 个子项）

#### 🚧 `A53·①后半` — STILL_OPEN

- **sub_desc（逐字）**：①**只答了一半**（**不引入新触发词** ✅ 由拆名推出：时序维已被 PBO 吸收、干预轴维走 `_gate5_signflip`；⛔ **而「是否把 `Prob[OOS<0]` 落成显式量」拆名答不了 ⇒ 仍未定**)
- **criterion**：NO_CRITERION（原文自陈「仍未定」）
- **evidence**：① 无以此命名的量：`grep -rniE "p_?oos|oos_?neg|prob.*oos|oos.*prob" --include=*.py src/` ⇒ **0 命中**；② ⚠ 但其**补量已存在且被展示**：`src/agent/backtest_overfit.py:pbo_single` 返回 `oos_pos_frac`（`:61` docstring 逐字列出），消费方以「OOS正占比」打印（`scripts/_manager_report.py:124` / `scripts/pbo_distribution.py:101`）⇒ 「Prob[OOS<0] = 1 − oos_pos_frac」在现有产物里可直接读出。⚠ 因此缺的是**裁决记录**，不是量。
- **symbol**：src/agent/backtest_overfit.py:pbo_single（oos_pos_frac）· scripts/_manager_report.py:124 · scripts/pbo_distribution.py:101
- **falsifier**：若裁定「落成显式量」或「不落」并有记录（用户/A53），则本判被推翻 —— 现两种记录都没有。

#### 🚧 `A53·②#352字段` — STILL_OPEN

- **sub_desc（逐字）**：②#352 的 29 条字段哪些进下一步挖掘
- **criterion**：NO_CRITERION（待裁）
- **evidence**：正文只记该 29 条清单的来源（方正金工 9 / 蒙玺投资 12 / QuantsPlaybook / qlib Alpha158DL / Alpha101），**未记取舍结果**；本轮在账本与决策页未检索到该取舍的裁决记录。⚠ 其报告路径 `docs/_digest/learn-quant-factor.md` 已是**死路径**（`docs/_digest` 已搬出 repo）。
- **symbol**：（待裁）· 原报告已搬出 repo（docs/_digest 不存在）
- **falsifier**：若出现「哪几条字段进下一步」的裁决记录，则本判被推翻。

#### ✅ `A53·③记忆合并` — ALREADY_DONE

- **sub_desc（逐字）**：③记忆合并（⑥）〔⑥ 逐字：**`eastmoney reportapi` 的 `searchText`/`keyword`/`title`/`search` 四个参数名【全被静默忽略】**（四种写法 hits 完全相同 = 50348）⇒…**应合并进同一条记忆**（我未做，context 受限）〕
- **criterion**：正文自写判据＝合并进 `finagent-apocdata-source` 那一条（而非另开）
- **evidence**：`~/.claude/projects/C--Users-<USER>/memory/finagent-apocdata-source.md:62` 起有专节「## ⚠ 2026-09-23 补：**「传错参数静默忽略」的【第二次实例】—— 换了一家公司、同一个坑**」，`:66` 逐字含四个参数名与 hits = 50348，`:69` 逐字说明「为什么这条要合并进来而不是另开一条」⇒ 合并已做。
- **symbol**：memory/finagent-apocdata-source.md:62-76
- **falsifier**：若该节被删，或该内容被改回独立一条记忆，则本判被推翻。

#### 🚧 `A53·状态格外溢块` — STILL_OPEN

- **sub_desc（逐字）**：⚠⚠ **本行的状态格里塞着【不属于 A53 的一整块】**（「挂起任务会静默消失」例①②③ —— 与 #354/#352 无关）⇒ 疑为 `A50` 的内容（**`A50` 无独立行**，见 `A54` ③）⇒ ⛔ **本次不擅搬**
- **criterion**：`NO_CRITERION`
- **evidence**：本轮只读复核：`docs/backlog-master-20260917.md:244`（A53 行）状态格内确实含该块（例① 沪市回补启动器 `ceba237c` 未触发 · 例② 存量 662 行迁移无排程 · 例③ `%TEMP%` 探针键清理）。⚠ 归属仍**未定**：F 类订正只把它记为「疑为 A50 ⇒ 见 A54③ 的待办」；本轮**未**找到编号/标题锚点把它绑到 A50 或任何一行。
- **symbol**：docs/backlog-master-20260917.md:244（A53 状态格）· 同文件 A54 行
- **falsifier**：若找到把该块绑定到某条 id 的锚点（或它被独立立项），则本判被推翻。


### `A86` —— 🚧 活动挂起项

（1 个子项）

#### 🚧 `A86·新增行id断言` — STILL_OPEN

- **sub_desc（逐字）**：**③ 正确的机制形状（已设计，⛔ 本轮未实现 —— 属新钩子/新判据 ⇒ 需裁）**：⭐ **只看【新增行】**——在 `pre-commit`（本项目已有 `git_commit_scoped.py` 钩子链）里，对该 diff **新增的、形如账本条目的行**断言「首格匹配 id 正则」⇒ ⚠ **精确、对存量行零假阳性** ✓；⚠ 且要**双向**：既拦「id 形状非法」（`T10-b` 型），也拦**重号**（⚠ 需与「节内 id 集合」比，⛔ 不能只看形状）。
- **criterion**：正文自写判据＝新增行首格匹配 id 正则（双向：形状 + 重号；且对存量行零假阳性）
- **evidence**：① `scripts/git_commit_scoped.py` 在，但 `grep -n "id 正则\|_ID_RE\|重号\|duplicate" scripts/git_commit_scoped.py` ⇒ **0 命中**；② 测试侧本轮普查两个与账本相关的文件 —— `tests/test_backlog_status_parser.py`（其 `_ids()` + `test_suspended_block_keeps_unstruck_rows` 断言的是「🚧 块收/挡某形态」）与 `tests/test_ledger_cell_counts.py`（函数为 `test_ledger_has_no_new_split_rows` / `test_no_truncated_rows` / `test_no_spilled_rows` / 三条白名单新鲜性）⇒ **无「新增行 id 形状 / 重号」断言**。
- **symbol**：scripts/git_commit_scoped.py · tests/test_ledger_cell_counts.py · tests/test_backlog_status_parser.py
- **falsifier**：若 `scripts/git_commit_scoped.py` 或某测试出现「新增行首格 id 正则 / 节内重号」断言，则本判被推翻。


### `U4` —— 📌 2026-09-22 深夜 · 之前未处理的，全部挂这里（用户第 4 条：「记得挂待办」）

（1 个子项）

#### 🚧 `U4·批量接口接线` — STILL_OPEN

- **sub_desc（逐字）**：⭐ **真缺口 = 批量 `ulist.np/get`（`get_flow_by_codes`）已实现但未接 daemon**（判据脚本 `scripts/verify_money_flow_scaling.py`，08-27 建、**全仓零引用** ⇒ 那个决策从未落盘）
- **criterion**：正文自写判据＝该脚本输出行（「缩放一致 ⇒ 可接入」/「不一致 ⇒ 先 ÷100」）作为决策依据，并把决策落盘
- **evidence**：换通路复核（全仓 `*.py`，⛔ 不限 src/）：`grep -rn "get_flow_by_codes" --include=*.py .` ⇒ 仅两处 —— 定义 `src/data/money_flow.py:190` 与**判据脚本自身** `scripts/verify_money_flow_scaling.py:43`；daemon 侧取数点是 `get_flow` / `get_cached` / `request_prefetch`（`src/agent/trading_daemon.py:_apply_money_flow_filter` 等多处）⇒ **未接**。
- **symbol**：src/data/money_flow.py:get_flow_by_codes:190 · scripts/verify_money_flow_scaling.py:43 · src/agent/trading_daemon.py:_apply_money_flow_filter
- **falsifier**：若 daemon 出现 `get_flow_by_codes` 调用点，或出现「要不要接」的裁决记录，则本判被推翻。


### `D1` —— 🔴 守护/调度 专项（第 4 路；D=调度 E=daemon B=假阴性）

（4 个子项）

#### 🚧 `D1·接线` — STILL_OPEN

- **sub_desc（逐字）**：**watchdog 重启风暴**：`watchdog.bat` 用 `timeout.exe` 做节拍，而它在**无控制台输入句柄时立即失败** → 循环退化成 ~0.3s/轮，反复 `start /min` 拉起服务
- **criterion**：`NO_CRITERION`
- **evidence**：与 `A7·#72` 同一对象、同一测法：`grep -n "watchdog_ctl\|timeout\.exe" watchdog.bat` ⇒ 4 行 timeout.exe、0 行 watchdog_ctl；且接线预备件 `scripts/_patch_watchdog_72.py` 自陈默认**不覆盖** `watchdog.bat`（要 `--apply`）。
- **symbol**：watchdog.bat:52,82,84,87 · scripts/_patch_watchdog_72.py · scripts/watchdog_ctl.py
- **falsifier**：若 `watchdog.bat` 应用了该补丁（出现 `call :pace` / `call :prestart` / `set CTL=`），则本判被推翻。

#### 🚧 `D1·①状态格口径` — STILL_OPEN

- **sub_desc（逐字）**：① 状态格**目前是空的** ⇒ 补成与 #72 一致的口径（🚧 工具已建、接线未做）
- **criterion**：正文（F 类订正）自写判据＝格内写「🚧 工具已建、接线未做」（与 #72 一致）
- **evidence**：`docs/backlog-master-20260917.md:2038`（D1 行）末格现文以 `**未修**` 开头，其后两条方括号标记 ⇒ **既不是空、也不是「🚧 工具已建、接线未做」**。⚠ 顺带一条格内**自相矛盾**（本轮读数）：F 类订正那句「① 状态格**目前是空的**」与同一格前面的 `**未修**` 并存，两句不能同时为真。
- **symbol**：docs/backlog-master-20260917.md:2038（D1 行末格）· 同文件 :2308（#72 行格 =「🚧 工具已建、接线未做」）
- **falsifier**：若该格被改成以「🚧 工具已建、接线未做」为首标记，则本判被推翻。

#### 🚧 `D1·②删过期证据半句` — STILL_OPEN

- **sub_desc（逐字）**：② 证据半句已过期：「单分钟 190 行」是一次性爆发且 `docs/evidence-20260919-defect-guardian.md` 已重归因为 **OS 关机窗口**，本片实测节拍 = 60s（无风暴）⇒ 删掉「告警疲劳已成立」这个当前时态结论
- **criterion**：正文（F 类订正）自写判据＝该当前时态结论被删 / 被订正
- **evidence**：`docs/backlog-master-20260917.md:2038` 的 D1 行**中间格**仍逐字保留 `→ 告警疲劳已成立`（当前时态）；`.bat` 侧节拍仍是 `timeout.exe /t 60`（`watchdog.bat:87`，`:wait` 段）⇒ 订正文字已追加、原句未动。
- **symbol**：docs/backlog-master-20260917.md:2038（中间格）· docs/evidence-20260919-defect-guardian.md:17 · watchdog.bat:87
- **falsifier**：若「告警疲劳已成立」被删或被改写成非当前时态，则本判被推翻。

#### 🚧 `D1·③与#72合并` — STILL_OPEN

- **sub_desc（逐字）**：③ 与 #72 合并（同对象两行、断言不相容 ⇒ D7）
- **criterion**：`NO_CRITERION`
- **evidence**：两行**都还在**且断言仍不相容：`docs/backlog-master-20260917.md:2038`（D1，节「🔴 守护/调度 专项」）末格以 `**未修**` 开头，`:2308`（#72，节「审计 · 守护/调度」）以 `🚧 **工具已建、接线未做**` 开头 ⇒ 同一对象两种状态。
- **symbol**：docs/backlog-master-20260917.md:2038 · :2308
- **falsifier**：若两行被合并为一行，或两格口径被改成同一句，则本判被推翻。


### `1` —— 真待办 · P0（污染结论 — 判据：会让「系统存下来的结论/证据」失真）

（2 个子项）

#### 🚧 `1·补丁3跨进程锁` — STILL_OPEN

- **sub_desc（逐字）**：③（治本补丁从未落地）09-19 处方里的补丁 3 = **跨进程锁** ⇒ `src/utils/job_lock.py` **不存在**（`ls` 实测）。 ⭐ **下一步不是归档，是「把补丁 3 提上台面」**（跨进程锁 `job_lock.py`：本表停更的根因是 `rebuild` 超时 + 多写者竞争，⛔ 加超时不治根）
- **criterion**：NO_CRITERION（正文只写「提上台面」，未写做完判据）
- **evidence**：`ls src/utils/job_lock.py` ⇒ No such file or directory；换通路复核 `grep -rn "job_lock" --include=*.py src/ scripts/` ⇒ **0 命中** ⇒ 补丁 3 未实现。触发链仍在：`src/web_server.py:2729` 以子进程 `[py, "-m", "src.agent.factor_pnl_tracker", "rebuild"]` 调该重建（该调用自带超时，而超时正是不治根的那一半）。
- **symbol**：src/utils/job_lock.py（不存在）· src/web_server.py:2729 · src/agent/factor_pnl_tracker.py:17
- **falsifier**：若出现跨进程锁模块并被 `rebuild` 路径使用，则本判被推翻。

#### ✅ `1·④cadence归属` — ALREADY_DONE

- **sub_desc（逐字）**：⚠ 真正待核的只有一件：**`observation_factor_pnl` 被归到哪个 cadence**（⚠ 我**没核** ⇒ 标未核）
- **criterion**：正文自写判据＝核出它被归到哪个 cadence
- **evidence**：本轮实测（读该哨兵自己的表）：`scripts/freshness_sentinel.py:97` 逐字 `("observation_factor_pnl", "date", 1, "factor_pnl 16:05（重活, 依赖当日采集）")` 位于 **RULES** 内，而 `:390` 逐字 `CADENCE.update({t: CADENCE_DAILY for t, _c, _t_, _w in RULES})` ⇒ 它被归为 **`CADENCE_DAILY`**（⛔ 不是 `CADENCE_EVENT_GATED`）。
- **symbol**：scripts/freshness_sentinel.py:97 · :390（CADENCE_DAILY）· :286-298（分型理由与告警）
- **falsifier**：若 `:97` 那行被移出 RULES（或移入 EVENT_GATED / NO_PRODUCER / UNVERIFIED 名单），则本判被推翻。


### `72` —— 审计 · 守护/调度

（1 个子项）

#### 🚧 `72·接线` — STILL_OPEN

- **sub_desc（逐字）**：🚧 **工具已建、接线未做（2026-09-24 23:0x 订正）** …⇒ ⭐ **真实剩余 = 把 `watchdog_ctl` 接进 `watchdog.bat`**（⚠ 交易路径之外的守护脚本，但**改的是看护行为**）
- **criterion**：`NO_CRITERION`
- **evidence**：同 A7·#72 的实测：`watchdog.bat`（4091 B / 88 行）内 `watchdog_ctl` 0 命中、4 处 `timeout.exe`（:52/:82/:84/:87）仍在；接线补丁 `scripts/_patch_watchdog_72.py` 自陈「⚠ 本文件**默认只写预备件**…⛔ 不动 `watchdog.bat`」。
- **symbol**：watchdog.bat:52,82,84,87 · scripts/_patch_watchdog_72.py · scripts/watchdog_ctl.py（9469 B）
- **falsifier**：若 `watchdog.bat` 出现 `watchdog_ctl` 引用（`--apply` 已跑），则本判被推翻。


### `129` —— 审计 · 交易/执行

（1 个子项）

#### 🚧 `129·全仓普查` — STILL_OPEN

- **sub_desc（逐字）**：⚠ **其余表未查** —— 全仓仍有多处 `SELECT *`，需按表名 grep 一次（`INSERT ... SELECT *` / 位置解包）
- **criterion**：正文自写判据＝按表名 grep 一次，覆盖「INSERT … SELECT *」与「位置解包」两面
- **evidence**：本轮只读普查 `grep -rn "SELECT \*" --include=*.py src/` ⇒ **18 行**：多数已按名取值（`src/simulation/async_orders.py:217` 有显式注释 + `execution_ledger.py:225` / `portfolio.py:92` 设 `row_factory=sqlite3.Row`；`data_pipeline.py:201` / `minute_collector.py:351` / `web_server.py:2431` 走 `pd.read_sql_query` 取列名）。但 ① **没有落盘的普查清单**（账本/文档里找不到该次普查的产物）；② 精确式 `INSERT … SELECT` 全仓命中 **1** 处，且**不在 129 正文列举的两处实例里**：`scripts/backup_factor_pnl_table.py:47` `c.execute(f"INSERT INTO nb.{TABLE} SELECT * FROM main.{TABLE}")`（该脚本 docstring 自陈 DDL「与 market_data.db 实测一致」⇒ 属**列集耦合**，列集一漂即失败）。
- **symbol**：scripts/backup_factor_pnl_table.py:47 · src/simulation/async_orders.py:216-232 · src/ml/data_pipeline.py:201 · src/ml/minute_collector.py:351 · src/data/market/announcements_apocdata.py:386
- **falsifier**：若出现该普查的落盘清单（逐处判定位置解包 / INSERT-SELECT），或 `backup_factor_pnl_table.py:47` 改成显式列名，则本判被推翻。


### `98` —— 审计 · 数据层

（2 个子项）

#### 🚧 `98·口径混用本身` — STILL_OPEN

- **sub_desc（逐字）**：未做的一半 = **口径混用本身** + 污染是否真发生未证
- **criterion**：正文（F 类订正）自写判据＝口径混用本身被处理
- **evidence**：可观测那一半已在（`src/data/sources/sina_client.py:1539/:1550` 写 `df.attrs["adjust"]`（含 `"unknown"`）；`src/data/sources/source_chain.py:71` 写 `attrs["source"]`；`tests/test_adjust_caliber_observable.py` 在，且其测试名含 `test_chain_really_mixes_calibers`）⇒ **混用在测试里被显式承认**；消费侧本轮实测只有写点，**没有**把不同口径统一 / 拒绝 / 分派的逻辑。
- **symbol**：src/data/sources/sina_client.py:1539,1550 · src/data/sources/source_chain.py:71 · tests/test_adjust_caliber_observable.py:test_chain_really_mixes_calibers
- **falsifier**：若出现按 `attrs["adjust"]` 分派 / 拒绝 / 归一的口径治理逻辑，则本判被推翻。

#### 🚧 `98·污染是否真发生` — STILL_OPEN

- **sub_desc（逐字）**：未做的一半 = 口径混用本身 + **污染是否真发生未证**
- **criterion**：`NO_CRITERION`
- **evidence**：本轮只读未见任何「污染是否真发生」的量化产物（无按口径分组的对照 / 差异统计）；`tests/test_adjust_caliber_observable.py` 的作用是**保住可观测量**（attrs 透传，含 `test_old_cache_roundtrip_loses_attrs` 这类反例），⛔ 不是判污染 ⇒ 该半既无判据也无测量。
- **symbol**：src/data/market/stocks.py（主源 adjust='qfq'）· tests/test_adjust_caliber_observable.py
- **falsifier**：若出现「同一标的在两口径下的数值差异」实测，或结论「污染未发生」的取证，则本判被推翻。


---

## 自限（本轮**没做**的）

- 未跑任何测试（`pytest`），未发起任何外部网络请求 ⇒ `A41·②` 那一半是**转述正文**，已在 evidence 里标明。
- 未读 `docs/audit-staleness-20260925/AUDIT-S*.json` 的逐条正文（只读了账本「状态格订正留底」里与这 16 条相关的行）⇒ 若某条已被某分片判过，本轮结论可能与它重复，属**合并对象**而非新增。
- `129·全仓普查` 的 18 处 `SELECT *` 是**本轮自测**的读数，**不是**该普查的正式产物（账本/文档里找不到落盘清单）。