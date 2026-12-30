# EV-commit —— 「9 改 + 26 未跟踪怎么办」的证据包

> 分片：独立核验（只读） · 时刻：2026-09-25 11:3x–11:5x · HEAD = `06a917e`（2026-09-25 02:11:45 +0800）
> ⛔ 本分片**未** add / commit / stash / checkout / restore / reset / rebase；除本文件外**未写任何仓库文件**。
> ⚠ 所有数字均为**本分片当场实测**（命令附在每节），⛔ 不引用 HANDOFF / 夜跑报告的转述数。

---

## 0. 首要更正：HANDOFF 的「9 改 + 26 未跟踪」**已过期**

| 量 | HANDOFF 口述 | **我实测** |
|---|---|---|
| 已改 (`M`) | 9 | **11** |
| 未跟踪 (`??`) | 26 | **30** |

**实测命令**
```
git status --porcelain=v1 --untracked-files=normal | grep -c '^ M'   # → 11
git status --porcelain=v1 --untracked-files=normal | grep -c '^??'   # → 30
```

⚠⚠ **这个数在我核验的 ~20 分钟内自己动了三次**（10→11 改；28→31→30 未跟踪）：

1. `M`: 10 → **11** —— `.gitignore` 在我核验中途被**别的分片**改（+11 行，加 `docs/handoff-20260925/`）
2. `??`: 28 → **31** —— 三个新文件在我核验中途出现（mtime 均 **2026-09-25 11:39–11:41**）：
   `scripts/_pending_decision_census.py` · `scripts/_secret_position_scan.py` · `scripts/_redact_handoff_secret.py`
3. `??`: 31 → **30** —— 同上 `.gitignore` 生效 ⇒ `docs/handoff-20260925/`（133 文件）从 `??` 列表**整体消失**

⭐ **判据：本工作区此刻是【移动靶】。任何"按这个清单提交"的计划，必须在真正 add 之前重新 `git status` 一次。**
（`docs/handoff-20260925/DIGEST/` 里 S01–S12 共 12 个分片在我核验期间仍在写盘，mtime 11:37–11:39。）

---

## 1. 逐文件清单

### 1.1 已改（`M`，11 个）

| 路径 | 规模 | 一句话它在做什么 | 属于谁（按 mtime） | 测试 |
|---|---|---|---|---|
| `.gitignore` | +11/−0 | 加 `docs/handoff-20260925/`【含凭据 + 会话原文】不入 git | **交接口述**（09-25 11:4x，本次会话） | — |
| `CLAUDE.md` | +13/−0 | 加「⚠️ 交接中」临时路标块（指名先读 `docs/HANDOFF.md`） | **交接口述**（09-25 11:21） | — |
| `backup_data.py` | +56/−5 | `#132`：`cleanup_old(results=)` —— **本次无任何一项产出 `. MB` 就跳过清理**（防「新的是空的、旧的被删」两头空）；`#134`：manifest 增 `src_bytes`/`produced_bytes` 两字段 | **09-25 夜跑**（03:11） | 有（2 个 test 文件引用 `backup_data`）⚠ 但**新守卫本身零测试**，见 §3 |
| `check_fetch_status.py` | +84/−4 | 修「仪表指针卡 0 已 40 天」：标记名原读 `.pipeline_done_{date}`，写者实际写 `_pre`/`_post` 后缀 ⇒ `exists()` 恒 False。改为 pre/post 双桶 + **退役反向分支**（09-09 后若再现标记 ⇒ 报「退役前提不成立」）+ `--date`/`--dir` 喂靶注入口 | **09-24 白天**（15:17） | **0** ⚠ 且全仓**无调用者**（`git grep -ln check_fetch_status` 只命中账本） |
| `docs/backlog-master-20260917.md` | +28/−18 | 账本状态回填（`A22` 等）+ `_digest` 18 处断指针告示 | **09-25 夜跑**（03:24） | — |
| `docs/decision-row-of-survived.md` | +14/−4 | **纯引用行号订正**（4 处；`migrate_357_bridge.py:93→:92`、`factor_generator.py:476-489→:518-528` 等），未改任何主张 | **09-24 白天**（21:54） | — |
| `scripts/freshness_sentinel.py` | +30/−5 | 判据订正：计划任务「已死」的判据由 ❌`State=Ready` 改为 ✅`NextRunTime` 为空（`Ready` 对一次性任务恒真）；另补 `capacity_top3` = 0 行的**第三候选「对象不存在」** | **09-24 白天**（21:31） | 有（9 个 test 文件引用 `freshness_sentinel`） |
| `scripts/gen_memory_index.py` | +9/−2 | 支持**第二个点名层** `MEMORY-INDEX-B.md`（原只扫 `MEMORY.md` ⇒ 把 B 点名的 111 个误算成「未点名」） | **09-24 白天**（20:31） | **0** ⚠ 但它恰是 §4 那道红灯的**处方工具** |
| `src/agent/data_lifecycle.py` | +14/−3 | `#131`：VACUUM/optimize 加 `timeout=30`（改为等锁）+ **把静默 `except: pass` 改成告警**（原 ⇒ VACUUM 从未生效而无人知）| **09-25 夜跑**（02:49） | **0** |
| `src/agent/factor_library.py` | +44/−0 | 新增 `_accrual_bs()`（资产负债表口径应计；docstring 极详尽地标了口径/单位/PIT/跨期可比性四项警告） | **09-24 白天**（16:25） | 有（6 文件引用 `factor_library`）⚠ **新函数零测试**，且见下 |
| `src/agent/llm_router.py` | +7/−0 | 登记 `factor_generator`（原本没登记、靠 `DEFAULT_TIER` 恰好同档 ⇒「值对了但没有任何东西保证它继续对」） | **09-24 白天**（15:31） | ⭐ **与新测试成对**：`tests/test_llm_router_registry.py` 正面依赖本次登记 |

**逐 hunk 复核结论：11 个改动里没有半成品 / 没有会破坏现状的。** 依据：
- 7 个 `.py` 全部 `ast.parse` 通过（实测命令：逐个 `ast.parse(open(f).read())` → 7/7 `OK`）
- `backup_data.py` 引用的 `_src_size_bytes` **是既有函数**（`backup_data.py:64` 定义），非未定义名 ⇒ 无 `NameError`
- `backup_data.py` 的 manifest 改动是**只增不改**（`items` 形态一字未动 ⇒ 不破 `cleanup_old` 读 `… MB` 尾部的既有约定）
- `gen_memory_index.py` 的 B 层改动有 `if _b.exists()` 兜底，且 `MEMORY-INDEX-B.md` **实测存在**（18,825 B，09-24 20:29，`C:/Users/<USER>\.claude\projects\C--Users-<USER>\memory\`）⇒ 与 20:31 的脚本改动**是一对已完成的配套**，不是「改到一半」
- `freshness_sentinel.py` 只改注释与常量注释，`SCHEDULED_ENTRYPOINTS` 4 条**仍在表内**（未删）
- `check_fetch_status.py` 只读（`session_markers` / `markers_after` 都不建不删文件）

### 1.2 未跟踪（`??`，30 个）

分成四类。**规模一栏的 `±` 行数对未跟踪文件无意义**，改列字节数。

#### (a) accrual_bs 研究产物 —— 6 脚本 + 3 结果 + 3 启动器 + 1 自证 + 1 根目录探针

| 路径 | 字节 | 它在做什么 | 属于谁 | 覆盖 |
|---|---|---|---|---|
| `generated_factors/accrual_orth.json` | 52,831 | ⭐ **完整结果**（`"generated_at": "2026-09-24T18:10:32"`，含 `A_orthogonality_full` 全表：每因子 `coverage`/`xs`/`pooled_full`/`n_dates_used=2538`/`n_pairs=10,911,063`） | 09-24 白天 | — |
| `generated_factors/accrual_orth_b2.json` | 5,302 | ⭐ **完整结果**（`generated_at 18:43:11`，`df_shape [11,178,535, 53]`，逐 tag 的 `test_t`/`train_net_t`/`seconds`） | 09-24 白天 | — |
| `generated_factors/accrual_neut.json` | 2,542 | ⭐ **完整结果**（`rows` 含 h=5/10/20 的 `raw_t_nw`/`neut_t`/`dsr`/`ic_ir`/`coverage`） | 09-24 白天 | — |
| `scripts/run_accrual_bs.py` | 6,998 | 主跑器；`:116` `fv = fl._accrual_bs(df)` | 09-24 | — |
| `scripts/run_accrual_orth.py` | 21,303 | 正交性全表跑器（默认 `--out generated_factors/accrual_orth.json`） | 09-24 | — |
| `scripts/run_accrual_orth_b2.py` | 8,259 | 组合边际跑器 | 09-24 | — |
| `scripts/_verify_accrual_bs_gates.py` | 9,430 | ⭐ **判据喂靶自证**：噪声靶(应红)/先知靶(应绿)/PIT 口径靶(应产生不同数字)；全部走**同一条** `backtest_generated` 全闸门链 | 09-24 | — |
| `scripts/_verify_accrual_bs_neutralized.py` | 4,948 | 中性化 t 的独立复核（默认 `--out generated_factors/accrual_neut.json`） | 09-24 | — |
| `scripts/_run_accrual_{neut,orth,orth_b2}_detached.bat` | 505/674/955 | detached 启动器（自述理由：bg guard 会杀长跑、前台 600s 超时） | 09-24 | — |
| `_a_orth_selftest.py` | 1,454 | ⚠ **在仓库根**。是正交性判据的**喂靶自证**（mono 应红 / noise 应绿 / day-shuffle 两口径应分歧，三条 assert） | 09-24 17:40 | — |

**⭐ 结论：这三份 JSON 不是「跑到一半的因子产物」，是【已完成的结果产物】。** 判据（三条，非文件名）：
1. 内容结构完整 —— 有 `generated_at` 时间戳、有全表、有 `seconds` 计时、无截断字段
2. 每份旁边有**配套 log**（`generated_factors/accrual_orth.log` 09-24 18:31、`accrual_orth_b2.log` 19:06、`accrual_neut.log` 19:24 —— 与 JSON 的 mtime 一一对应）
3. 有**独立复核脚本**（`_verify_accrual_bs_neutralized.py`）产出了 `accrual_neut.json`

⚠ **再生成的代价（实测，从 JSON/日志内部读出的 `elapsed_s`/`seconds`）**：
`1,766.5 s` + `690.6 s` + `491.3 s` + `480.8 s` ⇒ **约 1.5–2 CPU 小时**，且需要 DB 与那 6 个脚本同时存活。
⇒ **属「可再生但昂贵」**，不是「可随手删」。

#### (b) 判据/机制类脚本与回归锁（09-24 白天）

| 路径 | 字节 | 它在做什么 | 覆盖 |
|---|---|---|---|
| `scripts/_check_ledger_row.py` | 2,405 | 写账本行**之前**的裸竖线检查（自述「我同一天坏了三次 ⇒ 做成命令」） | — |
| `tests/test_ledger_cell_counts.py` | 4,962 | 账本「行被切碎」回归锁：按**格数众数**判，⛔ 不是「列数自洽」；含 `test_lock_is_not_vacuous` 防恒真；显式白名单 3 行 | **3 passed** |
| `tests/test_llm_router_registry.py` | 5,790 | `TASK_TIERS` 登记面**双向**守卫（AST 非 grep；上界=每个 `route_model` 实参必须登记，下界=不许有死条目） | **4 passed** |
| `tests/test_registry_not_scheduled.py` | 6,068 | `A22` 回归锁：把「零调度引用」钉成断言 + 反向必须仍有人跑 | **4 passed** |
| `scripts/_build_memory_index_b.py` | 7,911 | 建 `MEMORY-INDEX-B.md` companion（自述**零删除**、默认 dry-run、**不碰** `MEMORY.md`） | — |

#### (c) A7 `#72` watchdog 预备件（09-24 16:08–16:31）

| 路径 | 字节 | 它在做什么 |
|---|---|---|
| `scripts/_patch_watchdog_72.py` | 15,925 | 从**当前生产** `watchdog.bat` 派生接线版；自述「**默认只写预备件**，⛔ 不动 `watchdog.bat`；要落地必须显式 `--apply`，且 `--apply` 自带『watchdog 在跑就拒绝』闸门」 |
| `scripts/_verify_watchdog_72.py` | 19,954 | 端到端喂靶（A/B/C/D/F 五条断言，**每条都双向夹逼**） |
| `scripts/_watchdog_bat_v2.bat.prep` | 7,625 | 派生结果本身。✅ **实测 `watchdog.bat` 仍为未改状态**（`git status` 空 + mtime 09-21 17:22，4091 B）⇒ **生产未被触碰** |
| `docs/fix-plan-72-stage2-checklist.md` | 8,911 | 该工作的 stage2 清单 |

⚠ **`.prep` 的存在理由（实测）**：`.gitignore:103` 有 `*.txt`，把 `_watchdog_bat_v2.bat.txt` 吃掉了（`cmp` 实测两文件**逐字节相同**）⇒ `.prep` 是**为了能进版本库**而留的副本，不是两份不同的东西。

#### (d) 交接口述（今天，09-25 11:xx）

| 路径 | 字节 | 它在做什么 |
|---|---|---|
| `docs/HANDOFF.md` | 9,506 | 本次交接唯一入口 |
| `docs/night-run-20260925-report.md` | 24,350 | 夜跑台账（02:5x–03:24） |
| `docs/session-findings-20260924.md` | 27,861 | 09-24 会话发现 |
| `docs/backlog-disposition-20260924.md` | 7,068 | 账本处置 |
| `docs/backlog-dupe-map-20260924.md` | 10,586 | 账本重复图 |
| `scripts/_handoff_shards.py` | 1,937 | 把 117 份报告打包成分片（写 `DIGEST/_shards.json`） |
| `scripts/_pending_decision_census.py` | 1,874 | 挂起决策普查（复用 `backlog_status._is_done`） |
| `scripts/_secret_position_scan.py` | 2,270 | ⭐ 凭据**位置**扫描器（自述「NEVER prints any part of a secret value」） |
| `scripts/_redact_handoff_secret.py` | 1,506 | ⭐ 就地脱敏器（幂等、不打印值） |

---

## 2. 必须留下 vs 可安全删

### 2.1 必须留下（不可再生的**唯一副本**）

| 路径 | 为什么不可再生 |
|---|---|
| `docs/handoff-20260925/`（133 文件 / 1.6 MB） | ⭐ HANDOFF :1 自述：`bdd4595b` 撞 1M 上限时这是**唯一救回的副本**（117 份 / 424,605 字）。⚠ **现已进 `.gitignore` ⇒ 只存在于本机磁盘，无第二份**（见 §5 R6） |
| `docs/night-run-20260925-report.md` | 09-25 夜跑的唯一台账，含未落库的实测数 |
| `docs/session-findings-20260924.md` / `docs/backlog-disposition-20260924.md` / `docs/backlog-dupe-map-20260924.md` | 09-24 的处置依据（账本处置无法从代码反推） |
| `docs/HANDOFF.md` + `docs/fix-plan-72-stage2-checklist.md` | 交接入口 / stage2 清单 |

### 2.2 可再生但**昂贵**（⛔ 不建议删，建议入库或另存）

- `generated_factors/accrual_orth.json` · `accrual_orth_b2.json` · `accrual_neut.json`
  —— 合计 **60,675 B**（约 59 KB，体积上极便宜），重跑 **~1.5–2 CPU 小时**。
  ⚠ 判据：**体积便宜 + 重跑昂贵 ⇒ 入库的性价比是正的**。且仓库已有先例（`generated_factors/` 下已跟踪 **4** 个 `.json`，实测 `git ls-files generated_factors/ | grep -c '\.json$'` = 4）。

### 2.3 可安全删 / 可入 ignore（真正的中间产物）

| 路径 | 为什么可删 |
|---|---|
| `generated_factors/accrual_*.log` | ✅ **已被忽略**（实测 `git check-ignore -v generated_factors/accrual_orth.log` → `.gitignore:76:*.log`）；且是运行过程日志（JSON 才是结果） |
| `scripts/_watchdog_bat_v2.bat.txt` | ✅ 已被 `.gitignore:103`（`*.txt`）忽略；且与 `.prep` **逐字节相同** ⇒ 删 `.txt` 零损失 |
| `generated_factors/.tmp_*.parquet.runner.py` | 已跟踪的历史临时件（27 个），与本题无关，⛔ 不属本次处置范围 |

⚠ **明确不建议删的「看着像临时件」**：
`_a_orth_selftest.py`（在仓库根，名字像临时件）—— 它是**判据的自证**（mono 应红 / noise 应绿 / 日-shuffle 两口径应分歧三断言）。按 `work-style-guard-must-fail-on-known-bad`，删它等于删掉「这条判据不是恒绿」的**唯一证据**。
⭐ 建议：**移进 `scripts/` 后再提交**（放仓库根不符合本仓命名惯例），⛔ 但**别删**。

---

## 3. 测试现状（全部为**本分片当场实测**）

**收集数**
```
C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 -m pytest tests/ -q --collect-only
→ tail: tests/test_write_path_guard.py::test_hook_allows_unchanged_surface
        1265 tests collected in 1.69s
```

**全量运行**（`pytest tests/ -q`，163.27s）
```
首： ........................................................................ [  5%]
尾： .........................................                                [100%]
      1263 passed, 1 skipped, 1 xfailed in 163.27s (0:02:43)
```
⇒ **1263 passed / 1 skipped / 1 xfailed = 1265 collected**，`rc=0`。
✅ 与夜跑报告 §104 的口述（`1263 passed` = 1265 collected）**一致**（此数我独立复算过，非转述）。

**3 个新测试文件单独跑** → `11 passed in 4.51s`
| 文件 | collected |
|---|---|
| `tests/test_llm_router_registry.py` | 4 |
| `tests/test_registry_not_scheduled.py` | 4 |
| `tests/test_ledger_cell_counts.py` | 3 |

⚠ **一处对不上，如实标「未核」**：夜跑报告 §32 说夜跑前 1258 ⇒ **+7**（=1265）。但 3 个新文件单独就贡献 **11** 个用例。**1258 + 11 = 1269 ≠ 1265** ⇒ 差 4。可能原因（**均为推断，未核**）：基线不是 1258，或期间有旧用例被合并/删除。⛔ 我不断言原因，只报「这两个数无法相互印证」。

**新守卫的测试覆盖缺口（实测 grep，均为空）**
| 新守卫 | 测试引用数 | 判据命令 |
|---|---|---|
| `backup_data.cleanup_old()` 的新「无产出则跳过」分支 | **0** | `grep -rn "cleanup_old" tests/` → 空 |
| `data_lifecycle` 的 VACUUM 告警新分支 | **0** | `grep -rn "db_optimize" tests/` → 空 |
| `factor_library._accrual_bs()` | **0** | 见下 |
| `check_fetch_status.py` 整支 | **0** | `grep -rl check_fetch_status tests/` → 0 |

⚠ **`_accrual_bs` 是「定义了但零登记」**（实测）：
- `src/agent/factor_library.py:566` 是 `def`；**唯一调用者**是 `scripts/run_accrual_bs.py:116`，走**私有名导入** `fl._accrual_bs(df)`
- 因子注册表 `factor_library.py:1022` 只有 `accrual_proxy`（**另一个函数**）；`"accrual_bs":` 作为注册键**不存在**（实测 `'"accrual_bs":' in s` → `False`）
⇒ ⭐ **它没进生产因子库的登记面**，只服务研究脚本。这不是错（研究在途），但**提交时必须知道**：这个 `+44` 在生产路径上**目前是死代码**（`work-style-wired-but-never-seen` 的形态）。若要它进生产，还差「注册 + 方向表 + 单位表」三处接线。

---

## 4. 三道 pre-commit 守卫（实测：**我把它们逐道 dry-run 跑过**）

**钩子位置**：`core.hooksPath = .githooks` ⇒ `.githooks/pre-commit`（20,442 B）。
⛔ 我**没有**试跑任何 `git commit`；下面是对**钩子内部调用的同一批命令**做只读复跑。

| # | 检查什么 | 判据 / 处方 | **当前状态（实测）** |
|---|---|---|---|
| **1** | **写面审计**：`scripts/audit_write_paths.py --no-save` 的 DIFF vs `docs/write-path-audit.snapshot.json` | `rc==0 且 diff 空` → ALLOW；`diff 非空` → BLOCK（**处方**：`--no-diff` 刷快照 → `git add docs/write-path-audit.snapshot.json` → 单独 `--no-verify` 提交）；`rc==3` → BLOCK（**无基线 = 闸门惰性**，处方给了三步建基线）；`rc∉{0,3}` → BLOCK 且**明说「是扫描器崩了，不是你的改动」** | ✅ **rc=0，ADD/REMOVE = 0** ⇒ 写面**未变**，这道会过。命令：`python -X utf8 scripts/audit_write_paths.py --no-save` |
| **2** | **Markdown 围栏配对**：`scripts/fence_check.py --strict`（仅当 staged 含 `*.md`） | 不配对 → BLOCK（**处方**：`python scripts/fence_check.py --strict`，然后增/删**一个**围栏）。⚠ 自述判据是**配对**不是**计数** | ✅ **rc=0** |
| **3** | **文档数字漂移**：`scripts/doc_consistency_check.py --strict`（当 staged 含 `.md` 或 `.py`） | 数字与事实源不一致 → BLOCK（**处方**：改文档后再提交） | 🔴 **rc=1 —— 见下** |

### 4.1 🔴 红灯：门 3 现在就是红的 ⇒ **任何 `.md` / `.py` 提交都会被拦**

实测输出（`--strict`，rc=1）：
```
⚠ 记忆索引**过期**: MEMORY.md 声明「另有 182 个 / 共 394 个」，实际「未点名 182 / 共 395」
  ⇒ 修法：`python scripts/gen_memory_index.py`（该脚本重算并回写那一行）
```
非 strict 跑（`--strict` 去掉）里，**唯一的失败项就是这一条**；其余「声明点共 3 处」是 `✅ 全部一致`。

⭐ 三个后果，请队长注意：
1. **这是全局阻塞**，不是某个分片的错：门 3 的触发条件是「staged 含 `.md` 或 `.py`」，而本题要提交的 11 改里 **10 个**都是这两类。
2. **它的成因在仓库外**：事实源是 `C:/Users/<USER>\.claude\projects\C--Users-<USER>\memory\` 下的文件数（394→**395**）。我核验期间有分片**新写了一篇记忆** ⇒ 这个红灯是**被别人此刻的活动点亮的**。
3. **处方工具恰好就是本次未提交的改动之一**：`scripts/gen_memory_index.py`（+9/−2，支持 B 索引层）。⇒ 跑它能同时清红 + 验证那 9 行改动。
   ⚠ 我**没有跑**它 —— 它写的是**仓库外**的用户记忆目录，属有副作用的动作，留给队长/用户点头。

**其余两道被 hook 覆盖但不在本题范围的闸**（照录，供参考）：
- **大额删除闸**：`_del > 20 且 _del*100 > _tot*20`（AND）→ BLOCK。⚠ 自述来历 = 09-18 `GIT_INDEX_FILE` 事故（真删 1,083 文件）
- **快照须单独提交**：`docs/write-path-audit.snapshot.json` 与任何 `.py` **同一批 staged** → BLOCK
- **`evals/` 自检（两向夹逼）**：`known_good` 必须 rc=0，`known_bad` 必须 rc≠0（仅当 staged 含 `^evals/`）
- 扩展名闸：扫描器读集**必须**是钩子闸的**超集**（`.py|.json|ya?ml|toml|ini|conf`）

---

## 5. ⭐ 建议的提交切分（4 组，`git commit --only <paths>`）

> 铁律：只 stage 自己的路径。⛔ **绝不 `git add .`** —— `docs/handoff-20260925/DIGEST/` 里 12 个分片仍在写盘；`git add -A` 会**卷走在飞的工作**。
> ⛔ **前置**：先清门 3 红灯（§4.1），否则第 1/2/3/5 组全部被拦。

### 前置步骤（必须先做，且需要用户/队长点头）
```
python -X utf8 scripts/gen_memory_index.py        # 清门 3 红灯（写仓库外的记忆目录）
python -X utf8 -m pytest tests/ -q                # 确认仍 1265 collected
```

### 第 1 组 —— 09-25 夜跑：守卫 + 台账（4 路径）
```
backup_data.py
src/agent/data_lifecycle.py
docs/night-run-20260925-report.md
docs/backlog-master-20260917.md
```
理由：三个改动都是 02:4x–03:2x 那一夜的产物（mtime 02:49 / 03:11 / 03:24），报告是它们的台账 ⇒ 同一个逻辑单位。
建议信息：`fix(备份/生命周期): #132 空备份守卫 + #134 manifest 记产出字节 + #131 VACUUM 不再静默`

### 第 2 组 —— accrual_bs 研究程序（13 路径）
```
src/agent/factor_library.py
scripts/run_accrual_bs.py
scripts/run_accrual_orth.py
scripts/run_accrual_orth_b2.py
scripts/_verify_accrual_bs_gates.py
scripts/_verify_accrual_bs_neutralized.py
scripts/_run_accrual_neut_detached.bat
scripts/_run_accrual_orth_detached.bat
scripts/_run_accrual_orth_b2_detached.bat
_a_orth_selftest.py
generated_factors/accrual_orth.json
generated_factors/accrual_orth_b2.json
generated_factors/accrual_neut.json
```
理由：定义 + 4 个跑器 + 喂靶自证 + 3 份结果 = 一个研究程序。⚠ **`_a_orth_selftest.py` 建议先 `git mv` 到 `scripts/`** 再进这一组。
建议信息：`feat(因子): accrual_bs 资产负债表口径应计 + 正交性/组合边际产物（含判据喂靶自证）`
⚠ **必须提交 `generated_factors/*.json`**：60 KB 体积、~1.5–2 CPU 小时重跑、「唯一副本」属性（§2.2）。

### 第 3 组 —— 判据订正 + 回归锁（10 路径）
```
src/agent/llm_router.py
tests/test_llm_router_registry.py
scripts/freshness_sentinel.py
check_fetch_status.py
scripts/gen_memory_index.py
scripts/_build_memory_index_b.py
tests/test_registry_not_scheduled.py
tests/test_ledger_cell_counts.py
scripts/_check_ledger_row.py
docs/decision-row-of-survived.md
```
理由：全部是「判据/引用被订正 + 把它钉成回归锁」这一类，且都是 **09-24 白天**（15:17–21:54）。
⭐ **`src/agent/llm_router.py` 与 `tests/test_llm_router_registry.py` 必须在同一提交**（删掉登记则测试必红 —— 这正是它设计的双向守卫）。
⚠ `scripts/gen_memory_index.py` 若已在「前置步骤」被跑来清红灯，它进这一组**自洽**（B 索引层 = 记忆索引这件事）。
建议信息：`fix(判据): 计划任务死活用 NextRunTime 判 + llm_router 登记面双向守卫 + 账本切碎回归锁`

### 第 4 组 —— A7 `#72` watchdog 预备件（4 路径）
```
scripts/_patch_watchdog_72.py
scripts/_verify_watchdog_72.py
scripts/_watchdog_bat_v2.bat.prep
docs/fix-plan-72-stage2-checklist.md
```
理由：同一件 work 的派生器 + 喂靶 + 产物 + 清单；**四件都自述「预备件」**，且实测生产 `watchdog.bat` 未被动过 ⇒ 零风险的自洽单位。
建议信息：`chore(a7/72): watchdog.bat 接线预备件（sha256 派生 + 端到端喂靶，⛔ 未 apply）`

### ⏳ 第 5 组（建议**延后**，见 §5.1）
```
CLAUDE.md  docs/HANDOFF.md  .gitignore
docs/session-findings-20260924.md  docs/backlog-disposition-20260924.md  docs/backlog-dupe-map-20260924.md
scripts/_handoff_shards.py  scripts/_pending_decision_census.py
scripts/_secret_position_scan.py  scripts/_redact_handoff_secret.py
```
### 5.1 为什么第 5 组要延后
1. **它是移动靶**：`.gitignore` 与那 3 个 `_*.py` 是**我核验期间**才出现的（11:39–11:41），DIGEST 下 12 个分片仍在写 ⇒ 现在 add 会卷走在飞工作。
2. **`CLAUDE.md` 那块是临时路标**：它**自己写着**「⚠ 接手完成后请删掉本块 —— 它是临时路标，不是常驻规矩」⇒ 按 `work-style-read-artifact-own-rules`，**提交前先决定**：要么连着后续删除一起进，要么等删掉后再提交。
3. `docs/handoff-20260925/` **已被 `.gitignore` 排除** ⇒ 它**不在任何一组里**（这是设计，见 §6 R6）。

---

## 6. 风险清单（凭据 / 私有路径）

> ⛔ 本节**一个值都没有打印**。所有判断都基于「位置 + 长度 + 是否被跟踪」三样。同族规则：`work-style-dump-object-leaks-credentials`。

### R1 🔴 **已发生的凭据泄漏（已止血，但仍须轮换）** —— ⚠ 全节最高优先级
- **位置**：`docs/handoff-20260925/_no-team/agent-a7a1fcde2a9ad0a90.md:25`
- **形态**：一行**被引用的 `grep` 输出**，把 `.env:8` 的 `KEY=VALUE` **原样抄下**
- **我的独立判据**（⛔ 未打印值）：键名长度 **16**、首二字母 **`DE`** ⇒ 即 `DEEPSEEK_API_KEY`；值长度 **35**、首字符为字母数字、非占位符形态 ⇒ **`LOOKS-LIKE-A-REAL-SECRET`**
- **被跟踪？** 否（该文件从未入 git）—— ⚠ **但「未跟踪」不等于「未泄漏」**：该值已进 `bdd4595b` 的 transcript 与 `<EXCLUDED_DATA_ROOT>\session-archive\bdd4595b-20260925\`（此句转述自 `.gitignore` 新增注释，**我未核该存档目录** ⇒ 标「未核」）
- **现状（我独立复核过，非转述）**：
  - ✅ 已就地脱敏 —— `_redact_handoff_secret.py` 已跑；我**独立重扫**该行：`REAL-SECRET-STILL-PRESENT: False`
  - ✅ 已入 ignore —— `docs/handoff-20260925/` 从 `??` 列表消失
- ⭐ **结论：脱敏只是止血，不是回收。已落到 transcript / 存档副本的值无法撤回 ⇒ `/api` 密钥仍须轮换。** 这一步**只能由用户执行**。

### R2 ✅ `.env` 本身安全
实测：`git ls-files --error-unmatch .env` → 「did not match any file(s) known to git」（**未跟踪**）；`git check-ignore -v .env` → `.gitignore:50:.env`（**已忽略**）。

### R3 ✅ **本次 11 个改动里没有任何字面凭据**
- 宽扫（键名匹配 `KEY|TOKEN|SECRET|PASS|CRED|COOKIE|SESSION` 且值长 ≥16、非占位符）**覆盖全部改动文件 + 全部未跟踪文件** ⇒ 命中 **恰好 1 处**，即 R1 那处（现已脱敏）。复扫后 **HITS = 0**。
- `src/agent/llm_router.py` 命中「key/token/secret」关键词的 6 行（`:11`/`:33`/`:74`/`:78`/`:107`/`:109`）**全部是 `os.getenv("…")` 读取**（脱敏后形态可见），**无字面值**；且**均不在本次 diff 内**（`git diff -U0` 实测只有 `@@ -58,0 +59,7 @@` 一处）。⇒ **既有代码，非本次新增暴露**。
- `scripts/_patch_watchdog_72.py` / `_verify_watchdog_72.py` 里的 32+ 字符长串 = **sha256 哈希**（两文件文件头都自述「改前/改后 sha256 …」）⇒ **非凭据**。
- `CLAUDE.md:23` 命中的是**模型名 + env 变量名**（脱敏后形态 = `- **LLM**: <…> (…) via \`<…>\` in \`.env\``），非值。

### R4 ⚪ 绝对私有路径 —— 属**既有惯例**，非新增暴露
17 个改动文件含 `C:/Users/<USER>\…` 或 `<EXCLUDED_DATA_ROOT>`。
判据：`git grep -l 'FinAgentData' -- '*.py' | wc -l` = **350** ⇒ 该路径已被 **350 个已跟踪 .py** 引用 ⇒ 本次新增的引用**不构成新的暴露面**。同理用户名路径。
⚠ 但**记录下来**：`.bat` 里 8 处硬编码（`_watchdog_bat_v2.bat.prep`）、`_verify_watchdog_72.py` 6 处 —— 若将来要开源/共享本仓，**这是一次全仓级别的清理**，不是本次提交能解决的。

### R5 ⚪ `*.txt` 忽略规则的副作用（已实测，非隐患）
`.gitignore:103` 的 `*.txt` 把 `scripts/_watchdog_bat_v2.bat.txt` 吃掉了 ⇒ 作者另存了 `.prep`。⚠ **这解释了「为什么有两个同名不同后缀的文件」**，避免后来者误删其一。两文件 `cmp` 实测**逐字节相同**。

### R6 🔴 **gitignore ≠ 备份：117 份抢救报告现在没有第二份**
`docs/handoff-20260925/` 已被忽略（为挡 R1 的凭据，✅ 判断正确）。但**副作用**：
- 该目录 133 文件 / 1.6 MB，HANDOFF 自述是 `bdd4595b` 撞上限时**唯一救回的副本**
- ⇒ 它现在**只存在于本机磁盘**。磁盘故障 = 117 份报告永久消失
- ⭐ **建议**：脱敏**已完成且我独立复验过** ⇒ 现在可以安全地把它备份到仓库之外的第二处（例如 `<EXCLUDED_DATA_ROOT>\session-archive\` 已有一份，或用户指定的备份目录）。⛔ **不要再把它加回 git**（R1 的价值判断正确：会话原文 + 内部计数不该进版本库）。

### R7 ⚠ 未核项（如实标注，⛔ 不写成结论）
- `.gitignore` 新增注释里说存档副本在 `<EXCLUDED_DATA_ROOT>\session-archive\bdd4595b-20260925\` —— **我未核对**该目录是否存在/是否含同一凭据。
- 夜跑报告「+7 用例」（§3）与 3 个新文件贡献 11 个用例**无法相互印证**，原因**未核**。
- `capacity_top3` = 0 行的「第三候选=对象不存在」结论，**我未独立复算**（只核了 `freshness_sentinel.py` 的注释改动本身）。

---

## 7. 一页速览（给队长的最小决策集）

1. ⛔ **现在还不能提交**：门 3（文档数字）实测 rc=1 —— `MEMORY.md` 说 394、实际 395。处方 = `python -X utf8 scripts/gen_memory_index.py`（**写仓库外的记忆目录，需点头**）。其余两道门实测**绿**（围栏 rc=0；写面 diff=0）。
2. **HANDOFF 的「9+26」已过期**，实测 **11 改 + 30 未跟踪**，且**核验期间自己动了 3 次** ⇒ add 之前必须重新 `git status`。
3. **测试：1265 collected / 1263 passed / 1 skipped / 1 xfailed**（163.27s），3 个新文件贡献 11 passed。
4. **建议 4 组提交**（夜跑守卫 / accrual 研究 / 判据订正 / watchdog 预备件），第 5 组（交接口述）**延后**。
5. **真正的不可再生**= 6 份 docs + 117 份报告；**昂贵可再生**= 3 份 accrual JSON（~1.5–2 CPU 小时，60 KB ⇒ 建议入库）。
6. 🔴 **凭据已在 `_no-team/agent-a7a1fcde2a9ad0a90.md:25` 泄漏并被抄进 transcript**：脱敏 + gitignore **已做且我独立复验**（HITS=0），但**密钥仍须轮换** —— 只有用户能做。
7. ⚠ 两处覆盖缺口：`backup_data.cleanup_old` 新守卫 **0 测试**、`_accrual_bs` **零注册**（生产路径上是死代码）。
