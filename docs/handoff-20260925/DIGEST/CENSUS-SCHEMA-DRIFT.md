# 普查 · schema 漂移（代码声明的表结构 ≠ 活库实际结构）

补做一份交接清单里**从未产出**的普查（`schema-drift-sweep` 只留 35 字，无报告）。
只读普查：未改任何仓库文件，未做任何 git 写操作；活库一律 `mode=ro`。

日期 2026-09-25。分片 `CENSUS-SCHEMA-DRIFT`。

---

## 0. 仪器校准（先做，后写判据）

**已知活样本**：`src/data/overseas_macro.py` 的 `SCHEMA` 声明 18 列 / 旧活表 16 列
⇒ `CREATE TABLE IF NOT EXISTS` 对已存在表是空操作 ⇒ 后加 2 列从未迁移 ⇒ INSERT 必抛。
（任务说明：这一处**现已修**，是**已闭合**样本，不是待报缺陷。）

我把这条**同时当判据校准与仪器自证**跑：

| 输入 | 我的判据输出 | 期望 |
|---|---|---|
| 人造「修前」16 列表 + `overseas_macro.py` 声明 | `缺={au_futures_close, ag_futures_close}`，且 `INSERT 点名缺失列` 同集 ⇒ **①会炸** | 红 ✔ |
| 活库实测 `observation_overseas_macro` | 18 列，`缺=∅` | 绿 ✔ |

⇒ 仪器在**已知坏样本上确实变红**、在已闭合样本上变绿。这不是恒真断言。

**过程中被我自己杀掉的两个假阳性**（判据因此从「按表名匹配」改成「按表+库解析」）：

1. `src/agent/memory.py` 声明 `agent_memories`，活库有**两张同名表**：
   `agent_memory.db.agent_memories`（12 列，**与声明逐列相同**，656 行）与
   `market_data.db.agent_memories`（14 列、**0 行**、另一种设计，**无任何代码声明**）。
   按表名匹配会误报「缺 context/fingerprint」。按目标库解析 + 逐列比对后 ⇒ **无漂移**。
   已双通路核实：`AgentMemory` 的实例化点全部不传 `db_path`（`orchestrator.py:293` 只传
   `embedding_model_name`），故恒写 `agent_memory.db`。
2. `src/agent/family_wise.py:274` 的 `INSERT INTO factor_hypotheses` 只点名 5 列 ——
   它在 `_self_test()` 内，`c = sqlite3.connect(tempfile.mkstemp())`，写的是**临时库自建的 7 列表**，
   不是生产表。按文件级 DB 常量会误判为「会炸」。

---

## 1. 判据（可机械判定，双向）

以「**声明点**」为单位，两个方向都算：

```
对每个 CREATE TABLE 声明 (表 T, 声明列集 D)：
  解析该点的**目标库**（见 §2 的解析法）→ 得活库列集 L
  ① D \ L ≠ ∅            → 声明了活库没有的列（INSERT 若点名 ⇒ 必抛）
  ② L \ D ≠ ∅            → 活库有代码不知道的列（潜伏：见下）

对每个 INSERT 点 (表 T, 点名列表 C, 目标库) 与活库 (T, 库 D)：
  R = {NOT NULL 且无 DEFAULT 且非主键} 的列
  ③ R \ C ≠ ∅ 且 INSERT 不带 OR IGNORE → **会炸** IntegrityError
  ④ R \ C ≠ ∅ 且 INSERT 带 OR IGNORE  → **静默丢弃**（不抛异常，也不写入）
  ⑤ L \ D 里若存在 NOT NULL 无默认列 → 由 ③/④ 捕获（这就是②的**可判定**形态）
```

**⚠ 判据形状的关键修正（我第一版判错的地方）**：`INSERT OR IGNORE` 会把 NOT NULL 违约
**静默跳过** —— 既不抛异常也不写入。所以「会炸」与「静默」**必须按 INSERT 的冲突子句分开**，
只看「列缺失」会把静默错报成会炸（我第一版正是如此，实测被推翻，见 §3）。

---

## 2. 枚举范围（先讲清怎么枚举的，再给结论）

**枚举命令（逐字，已实跑）**：

```bash
# ① 建表点：不用 grep，用 AST（grep 会漏拼接串/f-string/模块常量，也会误收 docstring）
python /tmp/census2.py     # ast.walk 收集所有含 "create table" 的字符串表达式，
                            # 静态求值 Constant / JoinedStr / BinOp(+) / % / .format / 模块常量；
                            # 排除 docstring（本项目 scripts/audit_write_paths.py 已有同款 _docstring_mask）
# ② 活库帧
find . -name "*.db"        # 只有 data/market_data.db(陈旧) 与 agent_memory.db
grep -rn "DB *=" src/      # 真库在 <EXCLUDED_DATA_ROOT>\  —— 7 个库
# ③ 逐 INSERT 点解析连接对象（v8）
python /tmp/v8.py
```

**帧与计数**（`948` 个 `.py`；`__pycache__` 已排除）：

| 项 | 数 | 口径 |
|---|---|---|
| `CREATE TABLE` 匹配数 | 278 | AST，一个字符串里多表各计一次 |
| 唯一表名（代码声明） | 89 | 其中含**生产层**声明的表 77 |
| 声明点总数 | 243 | 其中**生产层** 154 |
| f-string 插值表名的**动态**建表点 | 17 | 表名运行期才定，结构上无法比对 |
| DDL 解析失败（需人判） | 18 | 见 §5 |
| 活库表**实例** | 138 | 7 库合计 |
| 活库表**唯一名** | 121 | 138 实例 − 17 处同名跨库（`sim_*`/`pending_orders`/`stock_daily` 等） |
| 有 INSERT 的表 | 74 | 生产层 73；生产层 INSERT 点 142 |
| **活表但任何代码都没声明** | **37** | 含 `sqlite_sequence`/`sqlite_stat1`、`*_bak_*` 备份表、`*_qfq_*_tmp` 临时表，以及 to_sql 建的表 |
| 声明了但 7 库中都没有 | 4 | `_probe_w` `cache` `t` `x`（`cache` 见 §4；其余 3 个是测试自建桩） |

**层的划分**（避免把测试夹具当生产缺陷）：
- **P 生产层** = `src/**` + `scripts/**` + 根目录，且排除 `tests/**`、`scripts/_*`、`*_*` 临时脚本、`post_deploy_verify.py`。
- **V 夹具/verify 层** = `tests/**` + `scripts/_verify_*`/`_probe_*`/`_selfproof_*` + `post_deploy_verify.py`。
  V 层 42 点是**故意最小桩**（如 `CREATE TABLE stock_daily (date TEXT)`），**不是缺陷**，单独列出不作结论。

**⚠ 帧外（我的判据结构上看不见，必须声明为未核）**：
- **ORM 模型 28 张**：`src/data/storage/models.py` 有 28 个 `__tablename__`。DDL 由 SQLAlchemy 生成，
  代码里**没有** `CREATE TABLE` 字符串 ⇒ 判据一完全够不着。这是**第三个 schema 真值源**。
- **`to_sql` 调用点 18 个**：pandas API，无 DDL 文本。
- 全仓 `.sql` 文件 = **0** 个，故 DDL 全在 `.py` 字符串里（这一条让判据一成为可能）。

---

## 3. 执行普查 —— 结论表

### 判据一（声明漂移，生产层）：14 点，**全部是「活库多列」方向**

| 表 | 库 | 声明/活库 | 缺 | 多 | 声明于 |
|---|---|---|---|---|---|
| `stock_daily` | market_data | 8/19 | — | amplitude change_pct circ_mv id limit_down limit_up pb pe_ttm pre_close total_mv turnover | `src/ml/data_pipeline.py:39` |
| `stock_daily` | market_data | 8/19 | — | 同上 | `scripts/backfill_daily.py:92` |
| `apocdata_announcements` | market_data | 10/17 | — | importance parse_model parsed_at parsed_chars sentiment_ai summary truncated | `src/data/market/announcements_apocdata.py:69`（及 `:269`） |
| `factor_hypotheses` | market_data | 7/15 | — | components created_at logic_score params rationale reject_reason selection semantic | `src/agent/family_wise.py:262` |
| `pending_orders` | market_data | 13/15 | — | signal_id strategy_name | `src/simulation/async_orders.py:47` |
| `futures_daily` | market_data | 12/13 | — | src | `scripts/pull_all_futures.py:47`（及 `:190`） |
| `analyst_rating` | market_data | 8/9 | — | rating_change | `scripts/backfill_analyst_rating.py:94`（及 `_akshare.py:80`） |
| `_fund_holdings_progress` | market_data | 3/4 | — | fund_type | `backfill_fund_holdings_2016.py:100` |

**`缺` 一列都没有** ⇒ 判据一在生产层 **0 处「会炸」**。
`多` 的这些列**全部可空或有 SQL 默认**（逐列 PRAGMA 核过），故 INSERT 不点名它们**不会**违约。

> ⚠ 这不是「设计如此」，是**已迁移**：`futures_daily.src` 正是
> `scripts/migrate_futures_daily_add_src.py` 显式 `ALTER TABLE ADD COLUMN` 的产物。
> 即：**老库靠手写迁移补列，代码里的 DDL 声明没跟上** ⇒ 声明与活库**长期不一致**，
> 只是每次都被「列可空」这个默认值挡住了（正是「隐患被默认值挡着」那一族）。

### 判据二（必填列未点名）：**1 处真缺陷**

| 表 | 库 | 缺的必填列 | 位置 | 结论 |
|---|---|---|---|---|
| `news_articles` | market_data | `is_analyzed` | `backfill_money_standalone.py:59` | **②静默丢弃** |

**实测复现（在内存里用活库 `sqlite_master` 的真实 DDL 重建，未写生产库）**：

```
活库 DDL:  is_analyzed INTEGER NOT NULL      ← 无 DEFAULT（PRAGMA dflt_value = None）
带 OR IGNORE : 行数 0 -> 0，cursor.rowcount=0，**不抛异常**
去掉 OR IGNORE : IntegrityError: NOT NULL constraint failed: news_articles.is_analyzed
⇒ 双向夹逼：唯一根因就是该列（补上 is_analyzed 后写入成功）
```

**危害比崩溃更大**：`stored += 1` 写在 `conn.execute(...)` 之后、且没有异常 ⇒
**计数器照样自增**。原代码随后打印
`f"  News: {len(articles)} scraped, {stored} stored ✅"`
⇒ **报告「N stored ✅」而实际入 0 行**。这是「日志不是结果」的教科书样本：
要判它有没有写进去，只能 `COUNT(*)` 库表，不能读它自己打印的成功数。

**根因（可推广的类）**：`is_analyzed` 在 ORM 里是
`Mapped[int] = mapped_column(Integer, default=0)` —— SQLAlchemy 的 `default=` 是
**Python 侧默认**，不是 SQL `DEFAULT` 子句；ORM 建表时**不带** SQL 默认。
⇒ **凡是 ORM 写 `default=` 而无 `server_default=` 的 NOT NULL 列，
任何手写 SQL 的写者都必须显式点名它**。全仓 28 张 ORM 表里，
有此类列的 8 张：`agent_memories`(access_count,importance) · `news_articles`(is_analyzed) ·
`policy_events`(impact_score) · `sim_daily_snapshots`(cumulative_pnl,daily_pnl,num_trades_today) ·
`sim_portfolios`(commission_rate,is_active,min_commission,stamp_tax_rate) ·
`sim_positions`(holding_days,realized_pnl,total_dividend,unrealized_pnl) ·
`strategy_signals`(is_executed)。**目前只有 1 张真的被生产裸 INSERT 漏点名**（上表）。

### 潜伏（非缺陷，但要记一笔）

`market_data.db.agent_memories`：14 列、**0 行**、**无任何代码声明**、
必填列含 `title`（NOT NULL 无默认）。它**不是** `AgentMemory` 的表
（`AgentMemory` 恒写 `agent_memory.db`，且无调用点传 `db_path`）。
⇒ 今天无害，但**任何人若把 `AgentMemory(db_path=market_data.db)` 指过去，写入立刻全灭**。

---

## 4. 「零漂移」的复核（不含 `head`/`tail` 的第二通路）

结论不是零漂移，但**每一项「无」都换过通路**：

- **无 `.sql` 文件**：`find . -name "*.sql" | wc -l` = 0（无管道截断，`wc` 直读全量）。
- **活库只有 2 个 `*.db`**：`find . -name "*.db"` 输出全部 2 行，无过滤；真库在 `<EXCLUDED_DATA_ROOT>\`
  经 `grep -rn "DB *=" src/` 独立发现，7 个库逐个只读打开成功。
- **`news_articles` 只有一个 INSERT 点**：通路 A（全文跨行正则，无 `head`）与
  通路 B（Python AST 遍历所有字符串常量）**两条独立通路同为 1**，互相印证。
- **`cache` 声明却不在任何活库**：`src/utils/sqlite_cache.py` 走 `{key}.db` **每键一库**，
  活表名由键决定 ⇒ **by design，非漂移**（读该文件自身声明确认）。

---

## 5. 按严重度排序的清单

| 级别 | 项 | 位置 | 状态 |
|---|---|---|---|
| **P1 静默 · 现在就在丢数据** | `news_articles.is_analyzed` 未点名 + `OR IGNORE` ⇒ 入 0 行且**自报成功** | `backfill_money_standalone.py:59` | 需修（补 `is_analyzed`，或去掉 `OR IGNORE` 改 fail-loud） |
| P2 长期不一致（被默认值挡着） | 8 表 14 处声明与活库列集不一致（全是活库多列，列可空 ⇒ 不炸） | 见 §3 判据一表 | 建议把迁移后的列补回声明；否则下一次「谁缺列」仍要靠人判 |
| P3 潜伏 | `market_data.agent_memories` 孤儿表（14 列 / 0 行 / `title` 必填 / 无声明） | — | 记一笔；改 `AgentMemory(db_path=...)` 前必读 |
| — 已闭合 | `observation_overseas_macro` 18 列，`缺=∅` | `src/data/overseas_macro.py` | 已验证闭合，**不列为缺陷** |

---

## 6. 未核项（明确标出，不得当成「通过」）

1. **33 处 INSERT 的接收者不可静态解析**（穷区）—— 判据二对这些点是**盲的**：
   `src/simulation/portfolio.py`（`self._conn`，sim_orders/sim_trades/sim_positions/sim_daily_snapshots/t1_settlement，
   共 9 点）· `src/agent/factor_researcher.py`（3 点）· `src/agent/factor_registry.py`（4 点）·
   `src/agent/zzshare_semantic_collector.py`（5 点）· `src/agent/attribution.py`（2 点）·
   `src/data/overseas_macro.py:262`（`_conn()`）· `src/data/policy_position.py:137` ·
   `src/replay/driver.py:333` · `src/analysis/market_breadth.py:215` · `src/utils/sqlite_cache.py:67` 等。
   **已抽点核实**：`portfolio.py` 的 6 张表所点名列**覆盖**其全部必填列（无缺）；
   `factor_researcher.py` 三个 `factor_hypotheses` INSERT **逐点**都点名 `params`/`selection`
   （按并集判断会掩盖单点遗漏，故按点核）；`overseas_macro.py` 18 列全覆盖。
   **其余未逐点核**。
2. **18 处 DDL 解析失败**：多为拼接片段/非 DDL 用法
   （`backfill_qfq_2018.py:80,88`、`environment_encoder.py:198,206`、`factor_pnl_tracker.py:243,449,633`、
   `migrate_futures_daily_add_src.py:102` 等），部分可正则回退，未逐个判定。
3. **17 处动态建表点**（f-string 插值表名）结构上无法比对。
4. **ORM 28 张表未做列级比对**（帧外）：只做了「有必填列的表」清点，未逐列比 ORM ↔ 活库。
   ⚠ 这是本次普查**最大的帧缺口** —— 补它需要另写 ORM 侧提取器。
5. **`to_sql` 18 个调用点未查**（表结构由 DataFrame 决定，无 DDL）。
6. **37 张活表无任何声明**：未逐张追溯生产写者（已知其中 `news_articles` 等由 to_sql/ORM 建）。

---

## 7. 复现

脚本在 `%TEMP%`（未入库）：`census2.py`（建表点枚举）· `v8.py`（逐 INSERT 解析）·
`nn.py`（必填列）· `am.py`（同名表跨库核实）。
判据二的核心一行（可直接跑）：

```bash
python -c "import sqlite3;s=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True);print([r[1:5] for r in s.execute('PRAGMA table_info(news_articles)')])"
```
