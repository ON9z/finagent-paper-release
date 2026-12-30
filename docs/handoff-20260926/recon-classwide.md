# RECON-CLASSWIDE —— 类级处方 `#127` / `#129` 独立核验（只读）

- 分片：`recon-classwide`（只读）
- 日期：2026-09-26
- ⛔ 全程未改任何文件、无 git 写、无网络、库连接一律 `mode=ro`（仅 `PRAGMA table_info` 两次，见 §2(d)）
- 仪器：`C:/Users/<USER>\AppData\Local\Temp\recon_cls\scan_127.py` / `scan_129.py` / `scan_129b.py`（AST；**未落仓库**）

---

## §0 一句话

- `#127` **类仍在**，且我找到 **8 个真成员**；账内那份 21 行清单**既不可作基线、也不完整**（它漏掉本类**最强**的现存成员 `watchdog_ctl._load_state`）。
- `#129` **读侧当前为空**：`src/`+`scripts/` 15 个 `SELECT *` 取数位点里，14 处逐处核过是**按列名 / `description`**，1 处消费者未核 ⇒ **没有一处位置解包**。处方的「同族静默形」写成现在时**不准**（现存 0 处）。

---

### #127

- **现状**：**仍在**（8 个真成员，含 1 个 fail-open 打在自述「安全网」上）

**我用的脚本（可复跑）**
```bash
cd /c/Users/<USER>/AppData/Local/Temp/recon_cls
C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 scan_127.py > out127.json
```
判据（AST，非正则）：`try:` 体内含读调用（`json.load/json.loads/open/.execute/.fetchone/.fetchall`），
且某个 `except` 处理器体**只**由 `pass` / `return <常量·字面量·None·True/False>` 构成。
分档：`A-strict-silent`（体里连 log 都没有）· `B-logs-then-default`（log 后仍返默认）· `X-raise/X-other`（不算）。

**仪器间不可相减（⚠ 这是本条最该记住的一句）**

| 仪器 | 命中 |
|---|---|
| I1 = 处方口径（读=json.load/loads/open/execute） | **466** 个 try 块（A 201 · B 68 · X-other 174 · X-raise 15 · 解析失败 8） |
| I2 = 窄到 `json.load/json.loads` | **125**（A 52 · B 15） |
| I3 = 账本 21 行清单 | 我今日复现 **20/21** |

⇒ **三把仪器，三个数**。账内那句「22 处」与我今日的窄口径差 3 倍以上 ⇒ 只能支持账本自己已下的 F 类订正「⛔ 不可作基线、也不可作 delta」。⚠ 我另加一条：它**也不完整**（见下）。

**逐条结果（真成员，按严重度）**

| # | 符号 | 失败时返回 | 为什么是缺陷（C1∧C2∧C3） |
|---|---|---|---|
| 1 | `scripts/watchdog_ctl.py::_load_state` | `{"restart_times": []}` | ⭐ **最强**。该文件头自述「`budget` 必须是所有其他改动之前就活着的**安全网**」；`budget`/`status` 在算滑窗重启次数，空表 ⇒ 0 次 ⇒ **ALLOW**。⇒ `read(corrupt) == read(missing)`，而默认值正是它要拦的那个动作。**fail-open 打在安全网上** |
| 2 | `src/data/market/limitup_pool_mairui.py::_quota_used` | `0` | ⚠ **它自己的 docstring 是错的**：逐字写「读不到 = 0(**只影响可观测, 不影响采集**)」，而 `:357 if used >= _QUOTA_LIMIT: return` **是分支** ⇒ 读失败 = 继续发请求 = 烧掉当日不可续的配额 |
| 3 | `src/utils/calendar.py::TradingCalendar._load_cache` | `False` | 失败 ⇒ 落到 `load()` 第 3 级 `_generate_fallback()`（按工作日生成、**无节假日排除**）⇒ 用**更松**的日历做交易日决策。与总账 `W52` 的残留洞同源 |
| 4 | `scripts/backfill_daily.py::fetch_sina_daily` · `scripts/backfill_minute.py::fetch_sina_minute` | `[]` | `except json.JSONDecodeError: return []` ⇒ 「解析失败」与「该标的当日无数据」**同值** ⇒ 静默数据洞 |
| 5 | `scripts/checklist_hook.py::main` | `0`(=allow) | hook 闸门 fail-open。⚠ 提示型非阻断 ⇒ 严重度低 |
| 6 | `scripts/_spike_dead_symmetry.py::_load_snapshot` | `{}` | `_diff_weekly` 把**全部**因子当「新出现」⇒ 一次性 spike 脚本，严重度低 |
| 7 | `src/agent/constraint_judge.py::_load_prereg` | `[]` | ⇒ `_find_prereg` 回 None ⇒ `mechanism_preregistered=False`。该文件 `:300` 自己写过同族危害。⚠ 消费者自述「只报告…**供人审**」⇒ 是人审输入非自动分支 ⇒ 归「中」 |
| 8 | `src/agent/dividend_lowvol_selector.py::_load_state` | `None` | docstring 自述「不存在/损坏 → None」为**有意**；但 C2 成立（不存在≡损坏）且「上次篮子」是**换股对比**的输入 ⇒ ⚠ **谁消费 None 我没核** ⇒ 标未核 |

**我判「有意」的分界 + 依据（逐个给）**

判据 = 三条件同时成立才入类：
**(C1)** 读的是**持久化状态**（文件/表）；**(C2)** 「读失败」与「该状态合法地不存在/为空」**返回值不可区分**（`read(corrupt) == read(missing)`）；
**(C3)** 该值是**决策输入**，且在默认值上的决策**不是安全的 no-op**（安全 = 幂等重试 / fail-loud / fail-closed / 仅观测）。

| 符号 | 不满足哪条 | 依据 |
|---|---|---|
| `src/utils/atomic_state.py::read_state` | **C2** | ⭐ **这就是修法形状**：返回 `(payload, status)`，`status ∈ {ok, missing, corrupt}`。⚠ **我的 I1/I2 仪器把它误报成 A 档**（它 `except: return {}, "corrupt"`，仪器只看「返回常量」）⇒ 形状法假阳性的**活样本**，见下 |
| `src/utils/source_quota.py::_read` | C3 | docstring「绝不影响采集」；消费者 `used()`/`remaining()` 实测只被 `scripts/data_source_registry.py:172` **打印** |
| `src/agent/factor_backtester.py::_read_trial_count` | C3 | 判据值已改常量 `DSR_N_TRIALS`（同文件 `:196-230` 长注释记录了这次改动）；消费者只剩 `_increment_trial_count`（只要基数 +1） |
| `src/data/market/limitup_pool_ths.py::_load_holes` | C3 | docstring「只影响跳过优化」；C3 方向仅多试几次 = 安全 no-op |
| `src/agent/briefing.py::_should_send_forward_risk` | C3 | `return True` + 注释逐字「读不到 ⇒ 发（fail-open）」⇒ 失败方向**多发** = fail-loud |
| `scripts/pull_itick_all.py::_fully_pulled` | C3 | `{}` = 无一标的确认到源起点 ⇒ 下一轮**重试** ⇒ 幂等 |
| `scripts/run_accrual_bs.py::_read_counter` | C2 | 返回 **`None`**（不是 0）且签名 `int \| None` ⇒ 失败被**标记**。⚠ 消费者如何处理未核 |
| `scripts/_probe_f3_bc_offline.py::_load` | C2 | 只 `except FileNotFoundError` ⇒ **解析失败会抛** ⭐ 窄捕获的正面样本 |
| 缓存族（`utils/cache.FileCache.get`·`utils/sqlite_cache.SQLiteCache.get`·`etf_scanner._load_scan_cache`·`ant_learner._cache_get/_cache_set`·`sina_learner._cache_get/_cache_set`·`bilibili_learner._load_cache`·`web_server._miaoxiang_cache_get/_set`） | C3 | 「读失败」与「未命中」**按设计同义**（缓存的本义） |
| `scripts/defect_claim_gate.py::_fires_so_far` | C3 | 失败 ⇒ 0 ⇒ **继续拦**（上限 3/会话）⇒ fail-closed。⚠ 代价=配额可被损坏的状态文件重置 |
| `src/agent/account_optimizer.py::AccountOptimizer._fetch_portfolio` | C1 | `urllib` + `json.loads` ⇒ 是 **HTTP 取数**，不是持久化状态 |

**未核（⛔ 不列入判断）**：`ant_learner.*` · `constraint_experience._load` · `factor_env_map._load_json` · `data/pipeline.py::_mark_never` · `ml/trainer.load_model_meta` · `web_server.APIHandler._handle_request` · `scripts/{run_accrual_orth,watchdog_probe,audit_write_paths,migrate_357_bridge,panda_credit_daily,reverify_nw_t,verify_e1_1450,_daily_check_20260825}` · `agent/tools/registry.py` · `agent/memory.py` · `data/sources/miaoxiang_client.py` · `agent/factor_researcher.py` · `agent/factor_resurrection_registry.py` · `utils/notify.py`(×3) · `data/news/sentiment.py` · `data/sources/iwencai_client.py` · `agent/orchestrator.py` · `agent/trade_learner.py`(×2) · `web_server.py` 其余 · `bilibili_learner._load_cache` · `ml/predictor._load_models`（B 档，`logger.warning` 后降级）。⇒ 窄口径 125 处里，**我逐处读到消费者并给出依据的，就是上面两张表里的全部条目**；
**不在表内的一律未核**（⛔ 本报告不对它们下任何判断）。⚠ 我不在此处写「未核 N 处」—— 本仓规矩是「写命令别写数字」，数字会腐烂。

**(c) 「只修了 2 处（`#7`）」是哪两处、为什么它们算**

原话出处 = `src/utils/atomic_state.py` 文件头逐字：**「同一个类在仓里还有第二处」** ——
它指的是**同一段语义逻辑的第二份实现**，不是「全仓只有 2 处属于本类」。

1. `src/agent/scheduler.py::TradingScheduler._load_state`（docstring 逐字「backlog #7(2026-09-25): 读/写逻辑搬进 `src/utils/atomic_state.py`」）
2. `src/agent/structural_validator.py::_load_state`（同源，该文件 `:343` 抄了 scheduler 修复前的**逐字形状**）

两处现都委派给 `atomic_state.read_state`，拿到 `(payload, status)`。**与其余位点的差别**：
(a) 状态驱动**不可逆动作** —— scheduler 的 `_state_corrupt` 挡的是「冷启动把今天所有已过点事件当错过全量补跑（**含 post_market 下单链路**）」；
(b) 失败与「首次运行」**逐字同值**（`except: return {}`）；
(c) 消费者的安全默认**不存在**（补跑不是 no-op）。
`atomic_state.py` 自己把机制写明了：「只修一处、留另一处 = 把**看得见的噪声**换成**看不见的污染**（准则 17）」。
⚠ **为什么"只修 2 处"没治好类**：抽成共享实现后，**新出现的第三处仍不会自动走它** ⇒ 类没有守卫，只有两个调用点被改。

**(d) 建议判据**

- 判据（判**类**，可机械执行）：**`read(corrupt) == read(missing)` ⇒ 红。**
  测试名建议 `tests/test_state_read_corrupt_vs_missing.py`：一份**显式 registry**（读点 callable + 造 corrupt 的方式），
  逐条断言「corrupt 的返回 **≠** missing 的返回」**或**「corrupt 会抛」。
- **未修版上会不会红**：**会**。自证喂靶（我不会跑，只读取证，给出可复跑的形态）：今天 `watchdog_ctl._load_state` 喂 corrupt 文件与喂不存在的路径，**都**回 `{"restart_times": []}` ⇒ 红；改成带 status / 抛 ⇒ 绿。
- **假阳性风险（三条，都要处理）**：
  ① **缓存族**天然 `read(corrupt)==read(missing)`（都是 miss）⇒ 只能靠 registry 的**范围**排除 —— ⚠ 这是**判断题不是形状题**，所以 registry 每条**必须写理由**（否则就是 `work-style-guard-shape-default-deny` 说的名单形状）。
  ② **副作用**：有的读者在损坏时会 quarantine/建文件 ⇒ 测试**必须在 `tmp_path`** 上跑，⛔ 不许碰真状态文件。
  ③ **空满足**：若 callable 在参数上就抛，两条都抛「同一种错」⇒ 必须**双向断言**：「missing 那条**没有**抛」。
- ⚠ **准则 13（准入≠清理）**：registry 是准入式，进表条目**不会被自动重判** ⇒ 必须同时写「谁负责清、按什么条件清」。

---

### #129

- **现状**：**读侧类当前为空**（不是「未普查」）；**写侧唯一现存位点缺一道列序检查**（今天绿，属预防）

**我用的脚本（可复跑）**
```bash
cd /c/Users/<USER>/AppData/Local/Temp/recon_cls
C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 scan_129b.py > out129b.json
```
⚠ **v1（`scan_129.py`）有假阳性，我已订正**：它统计**所有**含 `SELECT *` 的字符串常量 ⇒ 把
**docstring / 报告文本 / VIEW DDL** 也算进来（`freshness_sentinel.py:366` 是说明文字 ·
`migrate_futures_daily_add_src.py:3` 是模块 docstring · `_backtest_chase*.py` 是 CTE 文本）——
这正是本仓「grep 命中可能是注释」那条教训。**v2 只认「作为 DB 调用实参的字符串」。**

**逐条结果**（v2，`src/`+`scripts/`）

| 类别 | 处数 |
|---|---|
| `SELECT *` 取数（作为 execute/read_sql_query 实参） | **15** |
| DDL（CTAS / VIEW） | 2 |
| `INSERT ... SELECT *` | **1** |

取数 15 处的**消费方式**（逐处读码）：

| 符号 | 消费方式 | 判 |
|---|---|---|
| `src/simulation/async_orders.py::AsyncOrderManager.process_pending` | `conn.row_factory=sqlite3.Row` + `order["id"]`… | ✅ 已修（`#129` 本处） |
| `src/simulation/execution_ledger.py` 6 处（`_ensure_account`×2 · `_pos` · `redeem_repos` · `reconcile`×2 · `report`） | `row["col"]` / `p["col"]` | ✅ 按列名（`_conn()` 在 `:225` 设 `row_factory`） |
| `src/simulation/portfolio.py` 3 处（`get_position`/`get_all_positions`/`get_active_positions`） | `dict(row)` / `SimpleNamespace(**dict(row))` | ✅ 按列名（`portfolio.py:92` 设 `row_factory`） |
| `src/data/market/announcements_apocdata.py::digest` | `cur.description` + `dict(zip(cols,r))` | ✅ 显式按名 |
| `src/ml/data_pipeline.py::MLDataPipeline.load_training_data` · `src/ml/minute_collector.py::MinuteBarCollector.get_minute_data` | `pd.read_sql_query` → DataFrame | ✅ 按列名（且模块内无 `iloc[:,`/`.values[:,` 位置取列） |
| `src/web_server.py::run_server`（`pd.read_sql_query` → `pipe.online_learning_update(new_data)`） | — | ⚠ **消费者未核** |

⇒ ⚠ **我的按函数 `row_factory` 仪器在 `execution_ledger`/`portfolio` 上给出 `False`，是假阴性**：
`row_factory` 设在**另一个函数**（`_conn()` / `__init__`）里。⇒ 判据必须看**消费方式**，不看「函数内有没有那行字」。

DLD / INSERT 两处：`_backtest_chase2.py:63`（VIEW，外层消费者按名取 `COUNT(*)/AVG(f1)` ⇒ 无位置耦合）·
`migrate_futures_daily_add_src.py:102`（CTAS 备份，列由源派生 ⇒ 安全）· `backup_factor_pnl_table.py:47`（见下）。
另：`migrate_futures_daily_add_src.py::main` 的 `n0, fp0 = c.execute(FINGERPRINT).fetchone()` 是**具名聚合**
（`SELECT COUNT(*), SUM(...)`，2 列）⇒ 加列不改变元数 ⇒ **不是本类**。

**(b) `SELECT *` 不一定是缺陷**：上表 14 处按列名 ⇒ 加列只是多一个键，**不崩**。
真正的类成员判据 = 「`SELECT *` **且** 结果按**位置**消费（元组解包 / `row[<int>]`）」。

**(c) 同族的静默形**：⚠ **现存 0 处。**
⚠ 这是**否定结论**，走了**两条通路**（准则 7）：
① 通路一（窄）：AST 正则 `INSERT\s+(OR \w+ )?INTO \S+ SELECT \*` —— 会漏 `INSERT INTO t (cols) SELECT *` 这种带列清单的写法；
② 通路二（宽）：**任何**含 `INSERT` **且**含 `SELECT *` 的 DB 调用实参 —— 两条都回 **1 处**，且是同一个
`scripts/backup_factor_pnl_table.py:47`（**裸 `INSERT`，不是 `OR REPLACE`**）⇒ 「0 处同族静默形」成立。
唯一存活的 `INSERT ... SELECT *` 是
`scripts/backup_factor_pnl_table.py::backup` 的**裸 `INSERT INTO nb.T SELECT * FROM main.T`**（非 `OR REPLACE`）。
记忆里那次「静默置 NULL 毁 4 估值列」发生在 `scripts/backfill_qfq_tushare.py`，**该文件现已不存在**。
⇒ 处方把它写成**现在时**不准（是历史事件，不是现存位点）。
⚠ **但它今天也不完全安全**：源/目标列序由「活表实际顺序」对「脚本里**手写的** `DDL` 字符串」决定，
两侧相等时**计数相同 ⇒ 静默串列**。我只读实测今日**恰好相等**：
`observation_factor_pnl` 活库列序 = `factor,date,net,weights,w_final,weighted,cum_nav`，与脚本 DDL **逐字同序**。
而该脚本事后的验收（DDL / `index_list` / 行数 / `quick_check`）**没有比对列序** ⇒ 这是一条**单向守卫**（准则 18）。

**(d) 「已实测（2026-09-25）」的对象 + 可达性**
- 对象 = 表 **`pending_orders`**；ALTER = **`retry_count`** 迁移（`src/simulation/async_orders.py::_init_table`，
  commit `fbfe5a1`，2026-09-25 02:07:58）。
- ⭐ **我独立只读复核（`mode=ro` `PRAGMA table_info(pending_orders)`）：15 列，`retry_count` 不在其中。**
  ⇒ `AUDIT-S4` 的推翻（「ALTER 未落地 ⇒ 16 列前提不成立」）**我在自己的通路上复现了**。
- ⚠ **处方没写的一条**：全仓**没有任何测试或日志**复现那次 `ValueError`
  （`grep -rn "too many values" tests/` = 0 命中；唯一痕迹是 `async_orders.py:227` 的**注释**）
  ⇒ 那次「实伤」的证据等级是**注释级**，不是测试级/日志级。

**(e) 建议判据**
- 判据（直接测**类**，不测形状）：**加哨兵列 ⇒ 读侧仍跑通**。
  `tests/test_select_star_survives_add_column.py`：对每张在范围内的表 —— 用**真的** `_init_table()`/DDL 建表 →
  **种 ≥1 行** → `ALTER TABLE ADD COLUMN __canary__` → 调读者 → 断言 (a) 不抛 (b) **读到的行数 ≥1** (c) 原字段按名可取。
- **未修版会不会红**：**会**。喂靶 = `process_pending` 的修复前形态（`SELECT *` + 15 个位置变量，加列后 16 列）⇒
  `ValueError: too many values to unpack`。
- **假阳性风险**：① 读者若走只读连接，`ALTER` 失败的是**闸自己**不是被测对象 ⇒ 一律在 `tmp_path` 建库；
  ② 表上有触发器/视图依赖时 `ALTER` 可能被拒；③ ⛔ **绝不在真库加哨兵列**（那是污染）。
- ⚠ **空满足**：表为空时行映射代码根本不执行 ⇒ 白绿 ⇒ **必须种行 + 断言行数**。
- 写侧：对每处 `INSERT ... SELECT *` 断言「**目标列序 == 源列序**」。⚠ **这条今天绿**
  （我实测 `backup_factor_pnl_table.py` 的源/目标列序相等）⇒ 它是**预防闸不是缺陷闸**，
  拿它去「证明当前有缺陷」会得到假阳性。

---

## 我推翻的处方或描述

1. **「#127 这一类只修了 2 处」被扩大了解释。** 原话（`src/utils/atomic_state.py` 文件头）是「**同一个类在仓里还有第二处**」，
   修饰的是**同一段语义逻辑的第二份实现**，⛔ 不等于「全仓只有 2 处属于本类」。⚠ 见约束词先问「它修饰哪个对象」。
2. **账本那份清单实际是 21 行，不是 22；且行号已腐烂。** 我今日复现 20/21，**1 条不可复现**：
   `factor_researcher.py:784` 现指向 `lines.append(f"「全局多重检验总账」…")` —— 该文件 mtime **2026-09-26 11:41**（晚于账本引用），
   原 `except Exception: pass` 现落在 `:777-778`。⇒ 清单**不可作基线**（账本已订正），且 ⚠ **不完整**：
   它漏掉了本类**最强**的现存成员 `scripts/watchdog_ctl.py::_load_state`（该处 json.load 与 except 距离 4 行，完全落在账本自己的形状规则内）。
3. **`#129` 的「同族静默形 `INSERT OR REPLACE ... SELECT *`」写成现在时不准。** 现存 **0 处**；唯一实例所在的
   `scripts/backfill_qfq_tushare.py` **已不存在**（属 09-01 历史事件）。
4. **`#129` 的「该类未普查 / 全仓仍有多处 `SELECT *`」在**读侧**已不成立。** 15 个取数位点里 14 处逐处核过是按列名
   （1 处消费者未核）⇒ 读侧本类**当前为空**，不是「未查」。（写侧仍有那条缺列序检查的预防缺口。）
5. **我的两条仪器假阳性/假阴性，已订正并记下**（写在这里以免下一轮重犯）：
   ① `scan_129.py` v1 把 **docstring / 报告文本**里的 `SELECT *` 计成位点 ⇒ 必须只认「作为 DB 调用实参的字符串」；
   ② 按「函数内是否出现 `row_factory` 字样」判消费方式 ⇒ 在 `execution_ledger`/`portfolio` 上**假阴性**（设在别的函数里）。

## 未核项（明列，⛔ 不写成结论）

- `#127` 窄口径 125 处里，**凡不在此报告两张表内的一律未核**（不作为结论、也不作为 delta）；其中 8 个 `__init__.py` 因 **U+FEFF(BOM)** `ast.parse` 失败 —— 实测**全为 5 字节空模块** ⇒ 该解析失败**不构成覆盖洞**（已量，非推断）。
- `watchdog_ctl._load_state` 的调用方只在 `watchdog.bat`（未读 .bat）；`budget` 的实际触发条件未实测。
- `dividend_lowvol_selector` 的 `None` 消费者、`run_accrual_bs` 的 `None` 消费者、`web_server` 第 15 个取数位点的消费者 `online_learning_update` —— 均**未核**。
