# 缺口 53 · 片 2 分诊（数据/采集/执行链路 10 项）

> 只读分诊，⛔ 未改账本、⛔ 未改源码、⛔ 未写任何库（SQLite 一律 `mode=ro`）。
> 工具：`logs/tmp/_cells.py` / `_brief.py`（解释器 `Python311`）。
> 分类口径来自本片任务书：「若改的是 `src/` 下被生产 import 的行为 ⇒ BLOCKED-AUTH」。
> ⚠ **一条贯穿全片的张力（请领队统一口径）**：`docs/audit-20261005/exec53-authmap.md` §2 写「片 2 = 可**改代码**修缺陷 + 补测试，⛔ 只不可动生产库存量」。
> 本片按任务书口径判：凡落在 `src/` 生产行为上的修法 ⇒ BLOCKED-AUTH（已在各条 `blockers` 里标出）。
> 结论：**7 BLOCKED-AUTH · 2 DECIDE · 1 DONE_RECORD · 0 DOABLE**。

---

## O2 · L2048 · `O. 其他` · 首标记 未 · **BLOCKED-AUTH**

**事**：把写生产库的采集脚本（含 `collect_concept_boards_ths.py`）那把「裸 PID 锁」换成内核锁（`msvcrt.locking`/原子句柄），并让「锁跳过」不再静默退 0。

**判据**：`pytest tests/test_lock_stale_delete_race_is_closed.py -q` ⇒ 今日实测 **5 passed, 1 xfailed**（strict ⇒ 缺陷仍钉着）；做完 = 那条转 pass。

**格内原文**：「⭐ 而 `src/web_server.py:1826-1828` 早已给出一条同时关掉【两个方向】的修法：内核锁 `msvcrt.locking`（**原子** ⇒ 无 TOCTOU；**进程死亡由 OS 自动释放** ⇒ 无陈旧锁）」·「它要的是「把内核锁接进 5 个**写生产库**的脚本」= **改设计 + 触生产边界** ⇒ 按用户指令**只判不动**」·「哪怕将来授权迁移，也【必须同时】处理「跳过要变响」那半（⚠ 本脚本现是 `sys.exit(0)`）」。

**实测**：
- `collect_concept_boards_ths.py` 在**仓根**（18003 B），⛔ 不在 `src/agent/`（账本旧引用已漂）。
- 逐字仍有：`if os.path.exists(LOCK_FILE)` / `_pid_running` 的 `return str(pid) in r.stdout` / `os.remove(LOCK_FILE)` / `open(LOCK_FILE,"x")` / `_release_lock` **无条件 `os.remove`（无属主校验）**。
- `:46 DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"` ⇒ 「写生产库」成立。

**blockers**：改生产路径代码 · 改设计 + 加机制（MECH_FROZEN）· ⚠ authmap 张力。

---

## O4 · L2050 · `O. 其他` · 首标记 未 · **BLOCKED-AUTH**

**事**：决定要不要加那条「按返回码/产物判完成」的守卫（须双向判据），并把「被打断≠成功」接进一个运行期消费者。

**判据**：`grep -rn "LastTaskResult" --include=*.py --include=*.bat .` 的结果里出现**运行期消费者**；该判据必须**双向**（「被打断」为假 **且** 「真跑完」为真）。

**格内原文**：「`cell_claim` 逐字 ——「FinAgent_ConceptBoard 被打断却记 `LastTaskResult=0`（蓝屏打断但 schtasks 报成功 → 若下游有「看返回码判完成」逻辑会误判采全）」⇒ **即：「完成判定」= 那条【按返回码判完成】的守卫**」·「本行剩余半确实住在 `longrun_sentinel.py` = **机制** ⇒ MECH_FROZEN ⇒ 归属不变（**需解冻事件**）」·「⚠ 判据必须【双向】…只断言非 0 会被「表本来就空」**空满足**」。

**实测**：`grep -rn LastTaskResult` ⇒ 13 处，逐条归类后**无一处是运行期守卫**（`backup_task.bat:8`/`mairui_task.bat:8` = 注释 · `collect_concept_boards_ths.py:216,357` = 注释 · `scripts/optimize_db.py:552` = 注释 · `logs/tmp/*` = 一次性 · `tests/*` = 测试）。`scripts/longrun_sentinel.py:145-149` 的 `concept_boards_ths` job 已在（age 型、`tol=50`）。

**blockers**：解冻机制冻结面 · ⚠ 账本内部冲突（`KS-OUT-3.json` 写「不需要用户」vs 10-02 复核写「需解冻事件」）⇒ 本分类取后者。

---

## 52 · L2347 · `执行 / 稳定性` · 首标记 开 · **BLOCKED-AUTH**

**事**：给跨日 `pending` 挂单加一条「有年龄上限的保留/作废策略」（落在交易路径里）——今天**只有可见性闸，没有任何策略**。

**判据**：代码里出现年龄上限常量 + `AsyncOrderManager` 内的回收/告警分支，并有测试用临时库喂一条 `created_at` 为 2 天前的 `pending` ⇒ 被处置；原可见性闸 `tests/test_pending_orders_have_age_visibility.py` 仍绿。

**格内原文**：「⚠ 我**未改代码**：加作废策略 = **改交易路径行为** ⇒ 归用户裁。⛔ 本条仍 ⏳ 开。」·「`async_orders.py` 的模块 docstring **自己声明**了三项重构（动态限价 / 分批入场 / 信号后验证）⇒ **跨日 pending 是【设计】** ⇒ ⛔「一刀切作废」从一开始就不该是候选」·「本闸**只测得到「有没有」**，⛔ 测不到「该不该作废」（那是口径）」。

**实测**：`pytest tests/test_pending_orders_have_age_visibility.py -q` ⇒ **2 passed**（闸在位且绿 = **空满足**）· `pending_orders` 分组 = `cancelled 68 / filled 81` · 超期 `pending` = **0**。

**blockers**：改交易路径行为 · 策略口径本身也需先裁。

---

## 58 · L2353 · `执行 / 稳定性` · 首标记 开 · **DONE_RECORD**

**事**：把**已生效的裁定**（anomaly BUY 的 `confidence=0.45` = 【借来的安全】型隐性耦合，**非**「有意兜底」、**非**「当前正在造成危害的缺陷」）写进格首并让首标记与裁决对齐。

**判据**：格首出现该裁定逐字 + 首标记按裁决对齐；机制侧派生复跑 `SELECT COUNT(*), COUNT(DISTINCT confidence) FROM pre_gate_signals WHERE strategy_name='anomaly' AND signal_type='BUY'` ⇒ **(667, 1)**。

**格内原文**：「判决 = ⛔ 不是「有意兜底」，⛔ 也不是「当前正在造成危害的缺陷」，而是【**借来的安全**】型隐性耦合」·「⚠ 只 append；⛔ 未动首标记（本行 ⑤ 自裁 `action=update_cell` ≠ 可闭）」· `NOW.md` 逐字「**`58`**(已裁·判决待对齐)」· 审计处方（`OPEN-FOR-YOU-20261001.md:377`）= 「**改格**」。

**实测**：SQL ⇒ **(667, 1)**（与格内派生命令逐字一致）· `grep -n "58" docs/anchor/NOW.md` ⇒ 列在「仍归你」· `OPEN-FOR-YOU-20261001.md:377` 处方 = 改格。

**blockers**：关闭/改格归用户（本仓口径：关记录不解给 agent）。

---

## 126 · L2419 · `审计 · 交易/执行` · 首标记 ⏳ · **BLOCKED-AUTH**

**事**：在 `AsyncOrderManager`（`src/simulation/async_orders.py`）内给 `failed` 终态加「**有年龄上限**的保留策略 + 一个计数告警」（⛔ 不是让 `clean_test_orders` 也删 `failed`）。

**判据**：存在一个能看见 `failed` 计数的消费者（现 `get_pending_stats` 只数 `status='pending'`），并有测试喂一条很老的 `failed` 行（临时库）⇒ 被回收且计数可见。

**格内原文**：「修法**不能**是「让 `clean_test_orders` 也删 `failed`」—— 该脚本本身已因「无 test/live 判别」被记为 `A5` 危险项；应在 `AsyncOrderManager` 内做**有年龄上限**的保留策略并配一个计数告警」·「根因是**我自己的改动**：以前异常后订单**留在 `pending`** ⇒ 会被那个脚本扫走；改成终态 `failed` 后 ⇒ **掉出 WHERE 子句 ⇒ 永久驻留**」·「`failed` **对现有每一个计数器都不可见** ⇒ 没人会看到它在涨」。

**实测**：`pending_orders` 分组 = `cancelled 68 / filled 81`（**无 `failed`**）· `SELECT COUNT(*) … status='failed'` ⇒ **0**（准则 20：被「今天没有一笔进 failed」挡着，尚未开始累积）。

**blockers**：改交易路径代码 · 加机制（MECH_FROZEN）· ⚠ authmap 张力。

---

## 127 · L2420 · `审计 · 交易/执行` · 首标记 ⏳ · **BLOCKED-AUTH**

**事**：按【数据流】口径（返回值是否**真的进了** `if`/门禁）把「读状态失败 ⇒ 静默默认值」这一类普查完，并修掉其中**真实的 fail-open** 点。

**判据**：`python -X utf8 logs/tmp/_127_failopen_census.py` 打出分母（扫过 N 个 `.py` / 484 / 248）且每个候选点都标了「消费表达式是否门禁」；每个修掉的点都有一条能喂出「读不到」而变红的测试。

**格内原文**：「**「读状态失败 ⇒ 静默返回默认值」这一类只修了 2 处**（`#7`）」·「⛔ 别用「调用**行**里含比较符」当判据（f-string 会骗人）；✅ 要顺着那个返回值找它的**消费表达式**」·（`limitup_pool_mairui._quota_used`）「准确说法是**这个配额闸【fail-open】**（⛔ 不是「不影响采集」，而是「**影响采集，且方向是放行**」）」。

**实测**：22 条候选里多数在 `src/`（`account_optimizer` · `constraint_experience` · `constraint_judge` · `dividend_lowvol_selector` · `factor_backtester` · `limitup_pool_mairui` · `source_quota` · `sqlite_cache`），`scripts/` 只 3 条 · `logs/tmp/_127_failopen_census.py` 存在（4149 B，gitignore 目录）。

**blockers**：多数成员在 `src/` ⇒ 改生产行为 · 新增闸/机制（MECH_FROZEN）· ⚠ 子步骤「按数据流重跑普查」本身只读、可 DOABLE。

---

## 106 · L2438 · `审计 · 数据层` · 首标记 开 · **BLOCKED-AUTH**

**事**：修完「`9→sh/sz`」北交所前缀那一类的**剩余 3 处**（`execution_pipeline._ts_code` · `zzshare_client._to_ts_code` · `sina_prefix`），并按 `backfill_minute` 的写法给 `KNOWN_GAPS` 里那 3 条「依赖会变的量」的豁免补**触发条件**。

**判据（两条，任一变化 ⇒ 那两条豁免立刻过期）**：① `SELECT COUNT(*) FROM stock_daily WHERE code LIKE '4%' OR code LIKE '8%' OR code LIKE '92%'` **应恒为 0**（今日 = 0）；② `grep -c "NOT LIKE '8%'" src/data/pipeline.py` **应为 1**（今日 = 1）。

**格内原文**：「⭐ `src/agent/execution_pipeline.py::_ts_code` ⚠【仍未修】· ⭐ `src/data/sources/zzshare_client.py::_to_ts_code` ⚠【仍未修】」·「**`#106` 收口的前置是【把那 3 条豁免的触发条件补上并让它们重新可判】**…⚠ 而那是一次**改被守卫守着的表**的动作（表已被 `test_known_gaps_still_exist` 守着）⇒ **一次决定**」·「⛔ **本行不得 close**（K5：同类只修一处，还剩别的）」。

**实测**：① = **0** · ② = **1**（排除行仍在 `pipeline.py:405-407`）· `KNOWN_GAPS` 表在 `tests/test_exchange_prefix_census.py:41` 起 · `pytest` 三条合跑 = **21 passed**。

**blockers**：改生产数据路代码 · 改被守卫守着的表（一次决定）· ⚠ 4/8/92 码今天在 `stock_daily` 不可达（0 行）⇒ 部分修复无法就地验证。

---

## 112 · L2449 · `审计 · 因子研究 / 学习（中低）` · 首标记 开 · **DECIDE**

**事**：**决定**「建不建带生效日的行业/ST 历史表」——那是**唯一**的真修法；决定之前，换列（`name LIKE`→`is_st`）或加 flag **都不解 PIT**。

**判据**：用户回「建」/「不建」。若「建」⇒ 库里有 `industry_history`（或 `stocks` 增 `industry_sw_l1_effective_date`）且 `grep -n "name LIKE '%ST%'" src/agent/factor_backtester.py` = **0 命中**；若「不建」⇒ 把「当前快照 + 机器可读标注」口径写进输出契约。

**格内原文**：「⭐ **真修法只有一条：建带生效日的行业/ST 历史**（处方也这么说：「建 `industry_history(...)` 或加 `industry_sw_l1_effective_date`」）⇒ ⚠ **那是【数据依赖的设计决定】，⛔ 我不自行做**」·「⛔ 本条 ⏳ 开（**两半都仍在**）」· `NOW.md` 逐字「⭐**`#112`**(ST名史·口径①已标价·**建表待裁**)」。

**实测**：`name LIKE '%ST%'` ⇒ `factor_backtester.py:720` **命中 1**（判据「应 0」⇒ 未修）· `def _load_industry` ⇒ `:733`（行号已漂，用符号名）· 含 industry/sector 的表 = `['sector_performances']`（业绩表）· `PRAGMA table_info(stocks)` 无任何生效日列。

**blockers**：建表 = 写生产库（须用户点名）· 数据依赖的设计决定。

---

## #148 · L2824 · `十五、09-18 凌晨新增编号（只增不改）` · 首标记 开 · **DECIDE**

**事**：与 `#112` **是同一对象的另一份编号**（同一处、同一决定）。`#148` 只把影响面写宽（`DEFAULT_NEUTRALIZE="sector,size"` ⇒ 喂**每一个因子**的中性化），已落地的是**可见性 note + 回归锁**；待裁的仍是「建不建带生效日的历史表」。

**判据**：同 `#112`；`#148` 特有 = `pytest tests/test_industry_snapshot_caveat_in_output.py -q` ⇒ **6 passed**（note 仍在输出里）。⚠ **改一次要【同时销两条】**。

**格内原文**：「`#148` 是**同根同处**的富条目（它自己也逐字写「与 `#112` 第一半同根同处」）⇒ 改一次要**同时销两条**」·「⭐ **本行仍【不闭】**（行业分类那一半仍无 PIT；⚠ 真修法仍缺**带生效日的历史表**）」·「⭐ **这一列喂的是【每一个因子】的中性化**，⛔ 不止 `sector_ret`/`sector_rel_ret`」。

**实测**：回归锁在位（5108 B）· 三条合跑 `pytest` = **21 passed**（含本文件 6 条）· `name LIKE '%ST%'` 仍在 `:720` ⇒ 与 `#112` 同一未修状态。

**blockers**：与 `#112` 同一决定（建表 = 写生产库 + 设计决定）· 必须同时销两条。

---

## #163 · L2846 · `十七、09-18 凌晨追加（只增不改）` · 首标记 开 · **BLOCKED-AUTH**

**事**：全仓复查 **15+** 个 `max_tokens` 过小的 LLM 调用点（**逐个**定值，⛔ 不盲目抬到 2000），把「空返回」按各调用点的用途修掉。

**判据**：`grep -rnE "max_tokens\s*=\s*[0-9]{1,3}\b" --include=*.py src/ scripts/` 的**每个真实代码位点**要么被抬到该点的实测安全值、要么带一句「为什么这么小」。

**格内原文**：「⚠ **仅修了一处** —— 全仓另有 **15+ 个调用点 `max_tokens` 在 200~600**」·「⛔ **我不改任何一个 `max_tokens`**（⚠ 处方禁止盲目抬）」·「⭐ **先修【`task` 传播】才谈得上按 task 聚合** —— ⚠ 即 `#163` 的步骤①有一个前置件」（⚠ 该前置件**已于 2026-10-01 落地**：见 `tests/test_llm_chat_call_sites_pass_task.py` docstring）。

**实测**：`max_tokens` 小值命中 **18 条**（≥3 条是注释）· `src/` 的 `.chat(` 25 处、带 `task=` 4 处；`memory.py:1533`（`consolidate_weekly`）逐字**无 `task=`** · A131 守卫在位（21792 B），三条合跑 = **21 passed** · `llm_calls` 在**生产库** `market_data.db`：**517 行 / 228 行 `task IS NULL` = 44%**。

**blockers**：改生产 LLM 调用路径（`src/agent/{briefing,orchestrator,memory,reflector,strategist,...}.py`）· 抬 `max_tokens` = 增 token 花费 · `memory.py` 写生产库 `agent_memory.db`。

---

## 附：本片的两条口径提示（写给领队）

1. **authmap 张力**：`exec53-authmap.md` §2 给片 2 的动作面是「改**代码**修缺陷 + 补测试」。若按它，`O2/126/127/106/#163` 里的纯代码修法会被判 DOABLE；本片按任务书口径（`src/` 生产行为 ⇒ BLOCKED-AUTH）判。**两套口径只差一条线，请领队择一并对全片 7 条同时生效**（⛔ 别逐条混用 —— 那正是「同类只改一处」的形状）。
2. **`#163` 有一个别名行**：账本里 `#163` 出现**两次**（`L2846` 与 `L2880`，格首自述「同题重复，见 §7h(2)，按设计保留；本轮不合并」）。处置时 ⛔ 别只销一条。
