# TRIAGE G7 —— 未收口 30 条

> 分片 G7 · 2026-09-25 · 只读 + 只写本文件。⛔ 未改账本/代码/记忆，无 git 写，库一律 `mode=ro`。
> 分配节：SEC42 · SEC44 · SEC45 · SEC46 · SEC49 · SEC55 · SEC56 · SEC59 · SEC60 · SEC61 · SEC62 · SEC63
> ⚠ 所有「现测」均为**本分片亲自跑**的命令；转述他人的一律标「未核」。

## A. 汇总（与 §B 逐项相加一致）

**T-闭 9 · T-幽 4 · T-设 3 · T-真 10 · T-裁 4 · T-核 0  合计 = 30** ✅

| 判类 | 条目 |
|---|---|
| **T-闭 9** | W1 · W2 · W4 · W8 · W11 · W15 · W16 · W21 · W27 |
| **T-幽 4** | #80 · B3 · N6 · C7 |
| **T-设 3** | K4 · K6 · K7 |
| **T-真 10** | #169 · #199 · #170 · K1 · K2 · K3 · N8 · W3 · W7 · C6 |
| **T-裁 4** | C8 · W9 · W10 · W25 |
| **T-核 0** | —— |

⚠ **未核声明**：以下条目的出处是**他人/分片的实测**，我**没有复跑它们全部的命令**，各条已在 §B 逐条标出核实等级：
`#199`（账本正文自述「推断的实伤，需 trace 才能定案」）· `W9`（分片实测；**但我复跑了库查询那一半**，见下）·
`W7/W15/W16/W21`（分片回交，我按左栏只做了代码侧与产物侧核对）。

---

## B. 建议状态变更表（供队长机械应用）

> ⚠ 下表**不含竖线字符**（U+007C）。表中 `<br>` 仅为版式，应用时可忽略。
> ⚠ SEC42（`十八、…（只增不改）`）与 SEC49（`二十四、…（只增不改）`）**是只增不改节** ⇒
> 这两节的 8 条**不许原地改状态格**，只能**就近追加一行**（见 §G-⑥）。

| ID | 现首标记 | 判类 | 建议新首标记 | 一句话依据 | 出处（sha / 文件:符号名 / 命令） |
|---|---|---|---|---|---|
| #169 | 开 | T-真 | 开 | `_record_trade_memory` 末尾仍是裸 `except Exception: pass`，静默吞异常**原样在**；账本正文点名的「修法方向 = 失败时 logger.warning」未做 | `src/agent/trading_daemon.py` 的 `_record_trade_memory`（定义 `:2394`，吞异常在 `:2442-2443`）；本分片 `sed -n '2440,2446p'` 输出 `except Exception:` + `pass`；对照同源实现 `src/simulation/async_orders.py:489` 已改 `logger.debug(..., e)`（**只改了一处**） |
| #80 | 开 | **T-幽** | ✅ | 三件（心跳 / akshare 日历超时 / `missing_events()`）**全在 HEAD**；账本另一表 `:2316` 已写「✅✅ 已核可关（附两条残余，2026-09-25 02:2x，vf-A）」⇒ SEC42 那一行是**只增不改节里的旧行** | `3f1a328`（in HEAD）；本分片 `grep -n "backlog #80" src/agent/scheduler.py` = 8 命中，含 `:227` 存活探针段、`:795 loop_age_seconds`、`:811 missing_events`、`:969-976` 暴露进 `get_status`。残余（>24h stuck-running）账本 `:3130` 已裁「**不做**」 |
| #199 | 修 | T-真 | 修 | 单实例守卫**仍是心跳新鲜度启发式**（`if %_AGE% LSS 180 exit /b 0`），**没有** PID 归属 ⇒ 「并存后永不退出 ⇒ 只增不减」原样在 | `watchdog.bat:28-31`（本分片 `grep -n "_AGE\|LSS 180" watchdog.bat`）；文件 mtime = 09-21 17:22（**晚于本次调查后就未再动**）。⛔ 本分片**未**对 09-21 那次重启风暴做 trace ⇒ 账本自述「推断的实伤」仍标**未核**。当前实测**只有 1 个 watchdog**（PID 22728，09-21 17:35:55 起，`Get-CimInstance Win32_Process` 过滤 `*watchdog*`）⇒ **并存态当前不在发生** |
| #170 | P | T-真 | P | 漂移**逐字复现**：JSON(32) − DEAD_EVIDENCE(28) = 5 个非 dead 因子；DEAD_EVIDENCE − JSON = `['holder_change']`。**与账本记的完全一致**，无任何收敛 | 本分片 `python -c "from src.agent.factor_registry import DEAD_EVIDENCE; ..."`（项目解释器）实测：`JSON-D = ['analyst_upside','dt_inst_net','insider_net','size','smart_analyst']` · `D-JSON = ['holder_change']`；`docs/factor-resurrection-registry.json` 的 `_note` **仍自称**「32 原子因子全覆盖种子」 |
| B3 | ⛔ | **T-幽** | ✅ | 「`factor_registry` 无『未测』之位」这个**硬约束已被解开**：新增第 5 态 `untested`，11 个研究轨因子**已登记**（`since=2026-09-20`）⇒ 登记本身完成了 | 本分片 `sqlite3 file:...market_data.db?mode=ro` 读 `factor_registry` = **46 行**：`dead 28 / untested 11 / observing 5 / wired 2`；`untested` 的 11 条含 `idio_vol`/`max_ret_20`/`amihud_illiq` 等，note 逐字「未测: 已入库但从未在当前口径下过闸(09-19 登记)」。配套 `scripts/check_summary_consistency.py` 现测 **rc=0**（`44 原子 + 2 wired = 46`） |
| K1 | ⏳ | T-真 | ⏳ | 阅读进度**只推进到 2/6**：S2 ✅ · S4 ✅；S1 只 792 字符（需 JS）· S3 只 2,022 字符（「加载中…」）· S5/S6 撞百度安全验证。**K1 自己的判据（覆盖「Alpha 因子月报 / Level-2 系列 / CogAlpha」三类正文）一条都没达成** | `docs/knowledge-gf-quant-sources.md` §四之零「读序进度（2026-09-23 更新）」表逐行（`:45-50`）+ `:48` 渠道结论；本分片 grep 全 `docs/*.md` **无**「Alpha 因子月报」类正文摘要 |
| K2 | ⏳ | T-真 | ⏳ | 全仓**无**「它们的 PIT vs 我们的 PIT」对照表；`available_since` 只在既有文档里被提及、无逐条核对产物 | 本分片 `grep -rln "available_since" docs/*.md` 命中 9 文件，逐个为既有因子档案/设计文档，**无一**是对照表；⚠ 与 **S5** 是同一件事（账本 `:3050`），**重复登记**，见 §G-③ |
| K3 | ⏳ | T-真 | ⏳ | 「滚动优选 + 众数投票」在全仓**零实现、零检验**（它是**候选**不是结论，账本自己标「候选，先检验」） | 本分片 grep `docs/*.md` + `src/` 无该策略的任何代码或结论；`docs/knowledge-sellside-quant-20260920.md:149` 自陈「**未验证**：K3 的『滚动优选有增量』是**待检验的候选**」 |
| K4 | ⏳ | **T-设** | ✅ | 该条**自己的判据就是「只标注缺口，不盲加」** ⇒ 判据即「不做」，已由账本这一行本身完成 | 账本 `:3069` 逐字：「现在**只标注缺口，不盲加**；走 ETF 落地时才加一层成本」；知识档 `docs/knowledge-sellside-quant-20260920.md:136` 同句 |
| K6 | ⏳ | **T-设** | ✅ | 同上：「记为**能力边界**；**无数据源则不立项**」= 有意不立项 | 账本 `:3071` 逐字；知识档 `:138` 同句；`docs/knowledge-gf-quant-sources.md:71` 亦记为「数据层**硬**缺口」 |
| K7 | ⏳ | **T-设** | ✅ | 同上：「**只登记，不立项**（非结构化，采集成本高）」= 有意不立项 | 账本 `:3072` 逐字；知识档 `:139` 同句 |
| C7 | ⏳ | **T-幽** | ✅ | 三个子目标**逐条已达成**（见右）：A14 已激活并端到端首验 · 单实例锁与守护创建点在 HEAD · mairui 缺口已自愈。且**重启已不再需要人工窗口**（每日 08:00 自动重启机制 + 今日已重启 3 次） | ① A14：账本 `:193` 状态格「✅ 已核（2026-09-21 盘后，端到端首验）… 2026-09-23 08:00 重启后顺带加载」+ `:312`「A14.1 ✅ 端到端首验结论（我实跑）」。② 本分片实测库：`limitup_pool_mairui` 9 月 = `09-01…09-23` **每个交易日连续无缺口**（`SELECT DISTINCT trade_date`）⇒ 14 天缺口已补；`MAX=09-23` 合于 mairui 写 T-1 的设计。③ 本分片 `grep -n "_spawn_daemon\|_acquire_instance_lock" src/web_server.py` = `:42`（唯一创建点 + 冷却）/`:1632`（真锁）。④ 本分片 `Get-CimInstance Win32_Process`：web_server PID 46072 起于 **2026-09-25 13:06:30**；`web_server.stdout.2026-09-25.log` 另有 **02:03:11 / 08:00:22** 两次启动 |
| C8 | ⏳ | **T-裁** | ⏳ | **只有用户能解**：补 09-15/09-16 观察行是**写生产库**，队员被权限分类器正当地拦下（理由：队友消息不是用户授权），**它没绕**。只读预演已完成 | 账本 `:3289` 逐字；⚠ 本分片**未**复核那条只读预演的实际内容（未核） |
| C6 | ⏳ | T-真 | ⏳ | `--all` 的周五门控**确实会跑**，但**今天 15:30 还没到** ⇒ 09-25（周五）这次备份**尚未发生**，`minute_bars` 至今**仍无备份产物** | 本分片实测：`<EXCLUDED_DATA_ROOT>/backup/` 只有 3 个 rollback tsv，**没有任何 minute_bars 产物**；`backup_task.bat:102-105` 的 Friday 门 + `--all`；`Get-ScheduledTaskInfo FinAgent_Backup` = **State Ready · NextRunTime 2026-09-25 15:30:30 · LastTaskResult 0**（**注意：15:30 那次跑的是「每日」分支，`--all` 在 bat 内另判周五**）；磁盘 `Get-PSDrive D` Free = **451,442,814,976 B ≈ 451 GB** ⇒ **空间不是阻塞** |
| N6（SEC56 版） | 🚧 | **T-幽** | ✅ | **根因早已被修**（不是「改 timeout」，是**把那条 19.5s 的全表扫描干掉**）⇒ 整段哨兵**现在真的出现在输出里**，账本行停在 09-24 的旧框架 | ① 账本行 `:3340` 自称「🚧 已点头待执行（2026-09-24 22:4x）」。② 实际修复 = `1ef38bc`「fix(longrun_sentinel): 一条全表扫描吃掉整个 hook 预算 —— 整段哨兵从未被注入过」（**in HEAD**，`git merge-base --is-ancestor` 已验）。③ **本分片亲测端到端**（3 次，与 hook 同命令同 20s 预算）：`~1.50 / 1.54 / 1.56 s`，rc=0，输出 364 行，`grep -c "长跑抢拉"` = **1**（命中 `:313` 的 `🏃 长跑抢拉/回补 存活哨兵` 段，含 9 个 job 逐行判决）⇒ **「接线 ≠ 生效」这一问有了答案：它真的出现在输出里了** |
| N8（SEC56 版） | 开 | T-真 | 开 | 退出码**仍是全局 any-FAIL**，未分组、未加「只判指定 job」口径 | `scripts/longrun_sentinel.py:457`（本分片实读）：`return 1 if (a.strict and res["stalled"]) else 0` —— 对 **`res["stalled"]` 整个集合**取布尔。本分片实跑 `python scripts/longrun_sentinel.py --strict` 现测 **rc=0**（当前无 STALLED）⇒ ⚠ 这**恰好说明**「钉子不在时它绿」，即判据**只能在有钉时证明存在、在无钉时无法否证** ⇒ 与账本所述退化机制一致 |
| W1 | 提 | **T-闭** | ✅ | 提交在 HEAD；**双向自证脚本我亲跑，PASS**（旧语句 0 行 / 新语句 1 行） | `47f82bf`（2026-09-25）；本分片实跑 `python -X utf8 scripts/_verify_news_insert_p1.py` ⇒ `A_OLD rowcount=0 raised=None rows_after=0` · `B_NEW rowcount=1 rows_after=1` · `VERDICT=PASS (both directions hold)`。连锁核查亦已收口（账本 `:4458` 记 `VERIFY-NEWS-CHAIN` 确认 `is_analyzed` 全仓零读取者） |
| W2 | 建 | **T-闭** | ✅ | 普查已补做且**当前干净**（P1=0 / P2=0）；**我另跑了一条独立抽查通路**，同样**未发现任何实例**（26 条原始命中全为假阳性，三类成因见 §G-④） | 产物 `docs/handoff-20260925/DIGEST/CENSUS-ORM-DEFAULTS.md`（386 行，`:166` §3.2「54 处写入点，**P1 = 0，P2 = 0**」）；账本 `:4477`(W15) / `:4488`(W21) 双重登记。**我的独立通路**（一次性只读脚本，跑完即删，方法可原样重放）：活库 `PRAGMA table_info` 取「`notnull=1` 且 `dflt_value IS NULL`」的列 × 正则扫仓根 + `src/` + `scripts/` 的 `INSERT INTO <表>(<列清单>)` ⇒ 判「缺列」。**26 条原始命中全为假阳性**，三类成因见 §G-④ |
| W3 | ⇒ | T-真 | ⇒ | **文件头原句一字未改**，仍自称 08:30 日调 | 本分片实读 `backfill_money_standalone.py:1-4` 逐字：`Run daily at 08:30 via Windows Task Scheduler or manually.`；`.claude/skills/data-pipeline.md` 的「Daily 08:30 → `backfill_task.bat`」**也未改**。⚠ 账本 `:4433` 自己已声明「是否有**非计划任务**的入口我未核」（**未核**保持） |
| W4 | ⛔ | **T-闭** | ✅ | 脚本与活任务**已对齐到 12h**，且注明了「重跑会把 12h 悄悄退回 2h」的理由 | `c11e152`「fix(运维/W4): fix_backup_task.ps1 的 ExecutionTimeLimit 对齐活任务（2h -> 12h）」；本分片实读 `fix_backup_task.ps1:42` = `-ExecutionTimeLimit (New-TimeSpan -Hours 12)`；本分片实跑 `Get-ScheduledTask FinAgent_Backup` ⇒ `PT12H` · `LastTaskResult 0` |
| W7 | 核 | T-真 | 核 | **一半已做、一半未做**：① 注释**已订正**（W11/`74140f0`）；② 「把『判错条目也要能被推翻』做成机制」**未做** —— 该测试的 docstring **自己声明**它对「注释对错」失明 | ② 的出处：本分片实读 `tests/test_tick_path_network_registry.py:27-30` 逐字「**本文件不判真假，只判"有没有新的"**」+「**它的召回率未知**」；该文件现有 4 个 `def test_`，其中 `test_the_check_itself_can_go_red` / `test_registry_has_no_stale_entries` 只覆盖「集合增减」两个方向，**覆盖不了「某条注释写错」** |
| W8 | 核 | **T-闭** | ✅ | 通道 2 + 通道 1 **都按 W16 的 v2 设计落地了**：通道 2 加调用方侧截止、通道 1 提举为每 tick 一次（互补，非二选一） | `6d2ccfd`「fix(交易路径/W8): tick 线程两处无界取数 —— 通道2 加调用方侧截止 + 通道1 提举为每 tick 一次（互补）」（**in HEAD**，`git merge-base --is-ancestor` 已验）。本分片实读两处代码：`trading_daemon.py` 的 `_check_all_stop_loss` 内 `quotes = self._bounded_fetch(lambda: sc.get_stock_quotes(symbols), "stop-loss-quotes")`；`_execute_trading_cycle` 内 `_rel_map = self._bounded_fetch(lambda _s=_syms: decider.get_relative_strength(_s), …)` + `_temp_v = …`，并 `should_sell(..., rel_strength_map=_rel_map, market_temp=_temp_v)`；`intelligent_sell.should_sell` 已加两个形参（`:127-137`），默认 None 时**逐字节回退旧行为**。**本分片实跑** `pytest tests/test_tick_path_network_registry.py -q` = **4 passed**（5.52s） |
| W9 | 核 | **T-裁** | ⏳ | 缺陷**真实存在且我复现了它的指纹**，但它被账本显式归属进 `#160` 的口径范围 ⇒ 「先别修」是**等一个用户裁决**，不是技术阻塞 | 本分片**亲跑库查询**（`file:…market_data.db?mode=ro`）：`news_articles` 共 **2,711** 行；`date(publish_time) <= '2026-09-10'` 中 `is_analyzed=1` **1,739** / `=0` **1**；`>= '2026-09-11'` 中 `is_analyzed=1` **0** / `=0` **971** ⇒ **日期边界严丝合缝**，与分片所述机制一致（⚠ 分片记 972，我现测 **971**，见 §G-⑤）。代码侧本分片实读：`src/data/pipeline.py:1037` `article.is_analyzed = True`（游离对象）vs `:991` 硬编码 `"is_analyzed": False` |
| W10 | 实 | **T-裁** | ⏳ | ⛔ **处置归用户**：复制密钥=扩大暴露面 ⇒ 建议**移出仓库或存进密码管理器**，⛔ 不用文件副本。**账本明确说「我没有动 .env、也没有为它做副本」—— 我同样不动** | 本分片复现：`git check-ignore -v .env` ⇒ `.gitignore:61:.env` + `.env`；`ls -la .env` ⇒ **1,831 B**（仍**未跟踪且被忽略**、仍在仓库根）。⚠ `git clean -Xdn` 的 334 项**我没复跑**（未核，且无必要 —— 判据是 `check-ignore` 已成立） |
| W11 | 另 | **T-闭** | ✅ | 注释已由 `should_sell` 的 `# FP: 体内无网络` 改为 `# 真：未修（总账 W8）`，且 tuple **未动** | `74140f0`「fix(守卫/注释): 订正 should_sell 那条 PINNED 注释 —— 它是真·未修，不是假阳性」；本分片实读 `tests/test_tick_path_network_registry.py:80-83` 的新注释逐字（含「**它必须留在 PINNED 里**（删了才会红）」）；实跑该文件 **4 passed** |
| W15 | 核 | **T-闭** | ✅ | 普查结论 = P1=0 / P2=0（与 W21 同源、双重登记） | `docs/handoff-20260925/DIGEST/CENSUS-ORM-DEFAULTS.md`；账本 `:4477`。⚠ 核实等级：**分片实测，我未复跑其全部命令**；我的独立通路见 W2 行 |
| W16 | 改 | **T-闭** | ✅ | 它升级的那条「决定性理由」（`_bounded_fetch` 的准入额度 `_QUOTE_THREADS_MAX` 是**全局共享**，逐处包会把风控挤出）**已被实现吸收** —— 落地方式正是它给的正解 | `6d2ccfd`（in HEAD）；本分片实读 `trading_daemon.py` 提举处注释逐字「只做后者 ⇒ 退化成逐仓位排队、把全局额度（`_QUOTE_THREADS_MAX=6`）吃光 ⇒ **风控通道的取数被闸门直接拒绝**（风控被非风控路径挤出）」—— 与 W16 的论述一致 |
| W21 | 分 | **T-闭** | ✅ | 普查补做完成且**当前干净**（枚举口径 `models.py` 恰 28 表 × 三来源 54 处写入点；P1=0 / P2=0） | `docs/handoff-20260925/DIGEST/CENSUS-ORM-DEFAULTS.md:166`。⚠ 核实等级：**分片实测，我未复跑** |
| W25 | 实 | **T-裁** | ⏳ | 主体是**判据记录**（已裁决的已知边界，动作「消除周几兜底」**已当场作废**）；**唯一残留是要不要立一项普查**：`#2`（周几兜底）与 `#1`（磁盘日历）**在当前有多少天会分歧** —— 账本自己框为「**改进面不是缺陷面**」且「⛔ 需用户点名」 | 账本 `:4493` 逐字（含「**正确框定**：它是**已裁决的已知边界**；若要改，须走「统一到 B 类」的**改进**（⛔ 需用户点名，不是 bug fix）」）；`docs/evidence-20260919-defect-guardian.md` §4 逐字列着 `#117(b)` 交易日 fallback 过弱为**设计如此** |
| W27 | 我 | **T-闭** | ✅ | ① `W5` 确认「`docs/_digest/` 是有意移出仓库」+ 就近记了新址；② `W7b` **拒绝执行**并给出实测理由（两个不同的量都比得对）⇒ 两条**都已收口**（一条确认、一条不修） | 账本 `:4490` 逐字（含「⛔ **本行不改任何既有正文**，只就近记录正确读法」）；其自报的五个数我**未全部复跑**，但 `tests/test_tick_path_network_registry.py` 现有 4 个 `def test_` **我实测确认**（`pytest -q` 4 passed） |

---

## C. T-真 的「做完判据」清单（每条一行命令 + 期望）

> ① #169 —— `_record_trade_memory` 吞异常改成 fail-loud
```bash
sed -n '/def _record_trade_memory/,/def _persist_signal/p' src/agent/trading_daemon.py | tail -4
```
**期望**：末两行不再是 `except Exception:` + `pass`，而是 `except Exception:` + `logger.warning(...)`（或 `logger.debug(..., e)`，与 `src/simulation/async_orders.py:521` 同款）。

> ② #199 —— 单实例守卫换成 PID 归属
```bash
grep -n "PID\|_AGE\|LSS 180" watchdog.bat
```
**期望**：出现「锁内记所有者 PID + 该 PID 仍存活 ⇒ 退出，否则接管」的实现；`_AGE LSS 180` 那条启发式**被替换或降为兜底**。⚠ **前置**：必须先喂靶「模拟一个卡死的在位者」（账本自述「错法比现状更糟：改坏 = 夜里没人监督」）。

> ③ #170 —— 让 JSON 与 DEAD_EVIDENCE 对齐（或把 JSON 降级为纯种子）
```bash
C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -c "import sys,json;sys.path.insert(0,'.');from src.agent.factor_registry import DEAD_EVIDENCE as D;J=set(json.load(open('docs/factor-resurrection-registry.json',encoding='utf-8'))['factors']);print(sorted(J-set(D)),sorted(set(D)-J))"
```
**期望**：输出 `[] []`（两向都空）。⚠ 若定为「JSON 只是种子、不追 DEAD_EVIDENCE」，则**必须同时改 `_note`**（它现在自称「32 原子因子全覆盖」，是**主动误导**）。

> ④ K1 —— 覆盖三类正文
```bash
ls docs/ | grep -iE "gf-quant|sellside" ; grep -c "Alpha 因子月报" docs/knowledge-gf-quant-sources.md
```
**期望**：出现逐篇正文摘要（每篇含「它做了什么 / 可执行含义 / 口径差异」三件，见该文 §四定义）。⚠ 现实卡点：`baijiahao` 已被安全验证拦、`10jqka`/`sohu` 需 JS ⇒ **换通路（`$B` 跟随 + 滚动）是前置**。

> ⑤ K2 —— 出 PIT 对照表
```bash
grep -rl "T-1 与 T-2 的差分\|滞后期规则" docs/*.md
```
**期望**：命中一份**对照表**（左列 = 它们的「T 月末只用 T-1/T-2」规则，右列 = 我们对应慢因子的 `available_since`，凡我们不比它保守的都写理由）。⚠ 与 **S5** 是同一件事，**合并做一条**。

> ⑥ K3 —— 出 verdict
```bash
ls docs/ | grep -iE "rolling|众数|vote"
```
**期望**：一份**过 PBO/置换闸**的检验结论（该策略的 N 网格 3~19 本身是多重检验 ⇒ 必须过闸，⛔ 不能只看 IC）。

> ⑦ N8（SEC56 版）—— 退出码逐 job 化
```bash
sed -n '450,460p' scripts/longrun_sentinel.py
```
**期望**：`main()` 不再对 `res["stalled"]` **整个集合**取布尔；改成「按 job 分组退出码」或「`--strict --job <name>` 只判指定 job」。**完成验收（双向）**：一个 job 长期停摆时，**再新增一个**停摆必须让**另一个**信号位变化 —— 否则仍是「钉死为 1」。

> ⑧ W3 —— 文档声明订正
```bash
grep -n "Run daily at" backfill_money_standalone.py ; grep -n "08:30" .claude/skills/data-pipeline.md
```
**期望**：两处都不再声称「每日 08:30 由 Task Scheduler 调」；若保留，则必须**同时补上真调度**（账本记全任务搜 `backfill_task`/`backfill_money` **零命中**）。⚠ 账本自标「是否有**非计划任务**入口未核」—— 订正前先把这个**换通路复核**掉。

> ⑨ W7 —— 把「判错条目可被推翻」做成机制
```bash
grep -n "不判真假\|召回率未知" tests/test_tick_path_network_registry.py
```
**期望**：该 docstring 的「**本文件不判真假**」边界**被收窄**（例：给 PINNED 每条加一个 `# 判定依据` 字段并对它做自证测试），或**显式写明由谁负责复核注释**。⛔ 不是删 PINNED。

> ⑩ C6 —— 今天的 `--all` 备份
```bash
ls -la /d/FinAgentData/backup/ | grep -i minute ; grep -n "all" backup_log.txt | tail -3
```
**期望（在 2026-09-25 15:30 之后跑）**：出现 `minute_bars` 的备份产物，且 `backup_log.txt` 有当次 `--all` 段。**失败信号**：只看到每日分支、无 minute 产物 ⇒ 周五门控没生效（注意门在 `backup_task.bat:102-105`，**不在计划任务触发器里**）。

---

## D. T-裁 清单（要用户决定什么 + 我的建议）

| # | ID | 要用户决定什么 | 我的建议 |
|---|---|---|---|
| **D1** | **C8** | 是否**授权**补 09-15/09-16 的观察行（写生产库）。队员被权限分类器正当地拦下且**没绕**。 | **建议：授权，但只批「这一次、这两天的行」**，并要求先贴出只读预演的实际输出与回滚路径（`--rollback` tsv）。理由：这是**唯一一条被权限边界正确挡住**的项，边界本身是对的（队友消息不是用户授权）⇒ 用户点名即可放行。 |
| **D2** | **W9** | `is_analyzed` 这个列**自 09-11 起是死的**（我实测：≤09-10 全 1、≥09-11 全 0）。修不修**取决于 `#160`（新闻链路价值评估）的口径** —— 若新闻链路将被判死，修它就是给一条要拆的路做体检。 | **建议：先定 `#160` 口径，再决定**。若 `#160` 定为「保留新闻链路」⇒ 修（把 `:1037` 的游离对象赋值改成写进 `:988-992` 那份落库 dict）；若定为「弃用」⇒ **不修**，只在 `#160` 里记一句「该列已死，别再依赖它」。⛔ **现在别动**（这正是账本自己的判断，我同意）。 |
| **D3** | **W10** | `.env`（1,831 B / 25 个键）**未被跟踪且被忽略** ⇒ 任何人跑一次 `git clean -X` 就没了。处置方式要用户选：移出仓库 / 存密码管理器 / 什么都不做。 | **建议：移出仓库**（如 `<EXCLUDED_DATA_ROOT>\secrets\.env` 并把路径写进 `.env` 加载逻辑），或存进密码管理器。⛔ **不建议做文件副本**（复制密钥 = 扩大暴露面，账本原话）。⚠ 顺带：既然 `.env` 曾进过 transcript，**轮换 key 那条仍挂着**（CLAUDE.md 已在催）。 |
| **D4** | **W25** | 是否**单独立项**做个普查：`#2`（调度器的「周几」兜底）与 `#1`（`src/utils/calendar.py` 磁盘 JSON 缓存）**在当前有多少天会分歧**。账本框为「改进面不是缺陷面」。 | **建议：先立项「只读分歧普查」这一步（半天内可完），再决定要不要统一到 B 类**。理由：分歧本身是**静默压掉真停摆告警**的必要条件（两者不一致时告警被压），量出来才知道风险有多大；⛔ 但**不要顺手把告警改读 `#1`** —— 账本已论证那会让告警与「采集该不该发生」**脱键**。 |

**补记（不属 T-裁，但请队长知悉）**：
- **C7**（判 T-幽）与 **C6**（判 T-真）都坐在 §G「待用户」表里。**C7 的实质已完成**（A14 ✅ / 单实例锁+守护在 HEAD / mairui 9 月连续 / 今日已重启 3 次）⇒ 我建议**从待用户表移出**。
  **C6 不需要用户决定**：周五 `--all` 是自动的，**今日 15:30:30** 就会跑（我实测 `NextRunTime`）—— 需要的只是**跑完之后核对一次**（§C-⑩）。

---

## E. T-核 清单

**本批 0 条 T-核。** 但有 **3 处子项我明确标「未核」**，请队长**不要**把它们读成结论：

1. **#199 的「实测 3 个 watchdog ⇒ 17:24–17:33 连续 7 次 DOWN」** —— 账本自述「**我没有 trace，不当定案**」。我**没有**去补那条 trace。**卡点**：需要 09-21 的进程/端口历史（`netstat` 或事件日志），当前已不可回溯。
2. **W9 的「`article` 是从未 `session.add()` 的游离对象」** —— 我复跑的是**库侧指纹**（日期边界，已确认），**没有**复跑「`add_all(sentiment_batch)` / `add(policy)` 里不含 `article`」那一半的 AST/读码论证。**卡点**：无（纯读码即可），只是时间。
3. **W3 的「是否有非计划任务的入口」** —— 账本自标未核。我**只**复核了「文件头原句未改」，**没有**换通路枚举全部入口。**卡点**：无（`Get-ScheduledTask` + 全仓 grep 即可），只是时间。

---

## F. 覆盖自查：分配 SEC 逐节条数 → 已读 → 已判（三数必须相等）

| SEC | 节标题 | 分配条数 | 已读 | 已判 | IDs（逐条，⛔ 无静默跳过） |
|---|---|---|---|---|---|
| SEC42 | 十八、09-18 下午追加（**只增不改**） | 2 | 2 | 2 | #169 ✓ · #80 ✓ |
| SEC44 | 21.2 用户批准立项（09-19 11:4x「都要」） | 1 | 1 | 1 | #199 ✓ |
| SEC45 | 21.3 连带查清：fund_holdings 域 | 1 | 1 | 1 | #170 ✓ |
| SEC46 | 一、做了什么 | 1 | 1 | 1 | B3 ✓ |
| SEC49 | 二十四、09-20 追加（**只增不改**）K1–K7 | 6 | 6 | 6 | K1 ✓ · K2 ✓ · K3 ✓ · K4 ✓ · K6 ✓ · K7 ✓ |
| SEC55 | G. ⏳ 待用户（累计） | 3 | 3 | 3 | C7 ✓ · C8 ✓ · C6 ✓ |
| SEC56 | C. ⏳ 新待办 | 2 | 2 | 2 | N6 ✓ · N8 ✓ |
| SEC59 | C. 新待办（W 系列） | 4 | 4 | 4 | W1 ✓ · W2 ✓ · W3 ✓ · W4 ✓ |
| SEC60 | E. 分片回交后追加（同日 12:0x） | 3 | 3 | 3 | W7 ✓ · W8 ✓ · W9 ✓ |
| SEC61 | F. 分片第二轮回交后的追加（同日 12:2x） | 2 | 2 | 2 | W10 ✓ · W11 ✓ |
| SEC62 | G. 两条分片结论（同日 12:2x） | 2 | 2 | 2 | W15 ✓ · W16 ✓ |
| SEC63 | H. 分片第三轮（同日 12:2x） | 3 | 3 | 3 | W21 ✓ · W25 ✓ · W27 ✓ |
| **合计** | | **30** | **30** | **30** | ✅ **三数相等** |

**取数口径声明**：IDS 全部取自 `logs/tmp_handoff/open_by_section.md`（按节提取，我现算得 **30** 条，与分配数一致）；
状态格与正文全部取自 `docs/backlog-master-20260917.md`（⚠ 该文件 **745,094 B / 4,494 行 / 行极长**，某些行 >1,000 字符）。

---

## G. 我认为队长/账本错的地方（附实测）

> ① **`W` 系列的行首格式会让「按编号的自动动作」静默漏掉它们（实伤级）**
> `:4431` 起的 W 行写成 `| **\`W15\`** |`（**反引号包在粗体里面**），而其它系列写成 `| **#169** |` / `| **B3** |`。
> **实测**：我用 `^\|\s*\*\*W\d+\*\*` 提 W15/W16/W21 时 **0 命中**；换成容忍反引号才命中。
> ⇒ 这正是本仓 `work-style-id-space-collision` 的同族**新介质**：**不是编号撞车，是「行首格式不统一」**。
> **判据**：任何「按编号 grep 账本」的自动化都要**把反引号形态列进模式**，否则它对整个 W 系列**全盲**且**看起来在正常工作**。

> ② **同编号多套含义 —— 我这一批就撞到 3 组（⛔ 归一化会串味）**
> - **`N6`/`N8`**：SEC56 的 N6/N8 在 `:3340`/`:3342`（`longrun_sentinel 输出从未到达人` / `freshness_sentinel --strict 退出码`）；
>   而 `:406`/`:408` 另有 **N6 = `or 0` 家族 597 处** 与 **N8 = `minute_bars.db` 三表污染普查** —— **四者互不相干**。
> - **`C6`/`C7`/`C8`**：SEC55 的在 `:3287`/`:3288`/`:3289`；而 `:3412` 另有 `C6 = 我按总账状态列派活`、`:3417` 另有 `C7 = 两条带日期的可证伪预测`、
>   `:3483` 另有 `C7.1 = L0 评估集首版已建`、`:3507` 另有 `C8 = goal_ledger 真机制` ⇒ **`C7` 一个编号有三种含义**。
> - **`B3`**：SEC46 的在 `:2974`（`factor_registry 登记`）；`:2027` 另有 `B3 = pre-commit 钩子死锁 + 两个 fail-open 洞`。
> ⇒ **判据**：队长的机械应用必须**按「节 + 原样拼写 + 行号」三元组定位**，⛔ 不能只按编号。

> ③ **K2 与 S5 是同一件事的两条登记（重复待办）**
> `:3067`（K2「用它的滞后期规则当外部对照，逐条核对我们的慢因子 `available_since`」）与
> `:3050`（S5「卖方 PIT 写法的对照复核 … 与本项目 `available_since`/`shift(h)` 契约逐条对照」）
> **判据文字几乎逐字相同** ⇒ 建议**合并**（否则下一轮会派两次活，或做完一条另一条仍挂）。

> ④ **W2 的「干净」结论：我的独立通路也支持，但统计口径必须说清（否则下一个人会误判）**
> 我跑的通路（活库 `PRAGMA table_info` 取「`notnull=1` 且 `dflt_value IS NULL`」的列 × 正则扫 `INSERT INTO`；⛔ 一次性只读脚本，跑完已删）原始命中 **26 条**，逐条读完**全是假阳性**，三类成因：
> **(a) `id`** —— SQLite 对 `INTEGER PRIMARY KEY` 报 `notnull=1`，但它**自动填充**，不需点名（占了绝大多数命中）；
> **(b) 跨库同名表** —— `agent_memories` 的写点 `src/agent/memory.py:355` 其实打在 **`<EXCLUDED_DATA_ROOT>\database\agent_memory.db`**（`_get_default_db_path()` 返回它，本分片实读），DDL 完全不同 ⇒ **正是普查的 N1**；我这一条通路**当场复现了普查自己撤回的那类假阳性**；
> **(c) 多行字符串拼接** —— 列清单被拆成 `"INSERT INTO t(a,b,"` + `"c) VALUES"` 两段，正则只吃到前半 ⇒ `sim_portfolios`（`portfolio.py:108-110`）与 `dragon_tiger`（`dragon_tiger.py:275-278`）**实际列全，被误报**。
> ⇒ **判据（写给下一次）**：做这类普查**必须** ①排除 PK ②按**接收者**解析 DB 而不是按表名 ③列清单要**先拼字符串再看**。三条缺一，结论的方向就是反的。

> ⑤ **W9 的「972 行」与我现测的「971 行」差 1 —— 我只记数、不改数**
> 账本 `:4456` 写「`≥2026-09-11` 的新行**全为 0（972 行）**」；我现测 `>= '2026-09-11'` 且 `is_analyzed=0` 的是 **971** 行。
> ⚠ **我无法区分**这是「表后来变了」还是「口径/时点不同（例如它含 `2026-09-10` 之后的某行边界差异）」⇒ **标未核**，
> ⛔ 不写「账本写错了」。**判据**：凡报数，带上**产生它的那条 SQL**（本仓 `work-style-authority-source-bypassed` 已立此规）。

> ⑥ **SEC42 / SEC49 是「只增不改」节 ⇒ 我给的「建议新首标记」只能就近追加，不能原地改**
> SEC42 的 `#80` 行（`:2788`，写「开」）与**同一份账本** `:2316` 的「✅✅ **已核可关**」**同时存在**。
> ⇒ 机械应用时**若按编号全局替换**，会要么漏掉、要么覆盖掉 `:2316` 那条更权威的判决。
> **建议动作**：在 `:2788` 行**紧后**追加一行（形如 `| #80（订正 2026-09-25） | 见 :2316 ✅✅ 已核可关；本条为 09-18 旧行，勿再当未收口 |`）。

> ⑦ **一处直接推翻账本措辞（旁证，非本批条目）**：`:4456` 的 W9 行说「**没有任何东西会把新行标成已分析**」。我实测支持「**自 09-11 起**」这个范围，但**不**支持绝对化的「没有任何东西」——
> `src/data/pipeline.py:1037` 那行**确实在跑**（它只是打在游离对象上），所以准确表述是「**这条赋值是活的、但到不了库**」。
> ⇒ 与账本自己 `:4458-4461` 的补正方向一致（它已把「一行都没写进去」收窄到只对 `backfill_money_standalone.py` 成立）。

---

*（本文件由 triage 分片 G7 生成；⛔ 未改动任何其它文件。）*
