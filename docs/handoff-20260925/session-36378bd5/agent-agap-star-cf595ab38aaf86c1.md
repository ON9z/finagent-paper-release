# 分片报告：gap-star

> 队：session-36378bd5
> 描述：Census the SELECT-star unpack class
> 分身文件：`agent-agap-star-cf595ab38aaf86c1.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

普查完成。以下全部为**只读**操作（未写/改任何文件，未连生产库；活库列数一律标注来源）。

---

# SELECT-* 位置解包类缺陷普查

## ① 枚举量与两条通路

**通路 A（AST + 污点追踪）**：`src/`+`scripts/` 下 **517** 个 `.py`，全部解析成功，**18** 个 `SELECT *` 调用点，**0** 违规。
⚠ 解析陷阱：8 个 `__init__.py` 带 `U+FEFF` BOM，`encoding="utf-8"` 下 `ast.parse` 报 `SyntaxError`。**必须用 `utf-8-sig`**，否则任何 AST 工具会静默漏掉这 8 个文件。

**通路 B（裸 grep，不限形状）**：`grep -rniE "select[[:space:]]+\*"` 在 `src/`+`scripts/` 得 **26** 命中 → 逐条落成 **18** 个真实代码点（差 8 条全是注释/print）。全仓 `*.py` 得 **30** 命中 → **17 个读点 + 5 个写/DDL 点**。

⚠ 两条通路最初**不一致**：通路 A 漏了 4 条真代码（`web_server.py:2417`、`minute_collector.py:351`、`data_pipeline.py:201`、`_backtest_chase.py:39`），因为它只认 `execute()` 子树里的字符串。修法=SQL 变量解析 + 收 `read_sql_query`。**换通路复核在这里救回了 4 个点**。

**取值方式对照量**（三个独立 AST 计数，均按行号+作用域解析）：位置解包 **81**、整型下标 **298**、列名下标 **229**。三者中含 `SELECT *` 的：**0 / 0 / 0**。

## ② 完整分类清单

### ① 高风险（表有加列史 + 位置解包）：**0 处**
全仓无一处 `SELECT *` 结果被位置消费。唯一 1 处（`async_orders.process_pending`）**已于 2026-09-25 修好**。我独立复算了它的前提：`pending_orders` 的 `CREATE TABLE`（`async_orders.py:49-62`）是 **13** 列，迁移加 `signal_id`/`strategy_name` → **15**，正是旧代码 15 个变量名的来源；再加 `retry_count` → **16** ⇒ `ValueError`。**lead 的算术正确**。

### ② 中（无位置解包，但列集变化会穿过一个数据边界）

| 位置 | 代码 | 风险 |
|---|---|---|
| `scripts/backup_factor_pnl_table.py:47` | `c.execute(f"INSERT INTO nb.{TABLE} SELECT * FROM main.{TABLE}")` | ⭐ 写侧。目标 schema 是**手写 7 列 DDL 字面量**（同文件 :28-38），源是 `SELECT *` |
| `src/ml/minute_collector.py:351` | `"SELECT * FROM minute_bars WHERE code=? AND timestamp>=?"`（`pd.read_sql_query`） | `SELECT *` → **DataFrame 离开行访问层**，进入 ML 特征矩阵 |
| `src/web_server.py:2417` | `"SELECT * FROM minute_bars WHERE timestamp LIKE ?"` → `pipe.online_learning_update(new_data)` | 同上；调度器每日在线学习路径 |
| `src/ml/data_pipeline.py:201` | `f"SELECT * FROM stock_daily WHERE code IN ({placeholders})"` | ⚠ **死代码**：`load_training_data` 零调用者（三条通路核实：全仓 grep、`.load_training_data` 属性调用、该类唯一使用者 `scripts/train_all.py:77` 只调 `pipe.fetch_all_stocks()`） |

### ③ 低 / 已安全（按列名取值）：**13 处读点 + 3 处 DDL**

| 位置 | 消费方式 | 证据 |
|---|---|---|
| `execution_ledger.py:231,238,243,478,741,753,772` | `sqlite3.Row` | `_conn()` 在 `:225` 设 `conn.row_factory = sqlite3.Row`；逐点核过 `acct["cash"]`、`o["cash_delta"]`、`r["rate"]`、`p["symbol"]` |
| `portfolio.py:268,275,283` | `dict(row)` / `SimpleNamespace(**dict(row))` | `:92` `self._conn.row_factory = _sql.Row`，与 `:91` 的 connect 同在 `if use_sqlite3:` 内 |
| `async_orders.py:219` | `order["id"]` … | `:217` 设 `row_factory`；`:226-227` 注释记录本类实伤 |
| `announcements_apocdata.py:386` | `cur.description` → `dict(zip(cols,r))` | ⭐ **全仓最稳的一式**（对任意列集自适应）。`:384-385` 注释写明理由=解析层是后加列 |
| `tests/test_t1_corporate_action_txn.py:53` | `row_factory` + `dict(row)` | `:52` |
| `check_chg2.py:9` | `for r in ...: print(r)` | 仅打印，无索引 |
| `_backtest_chase.py:63`(SQL 在 `:39`)、`_backtest_chase2.py:63`(SQL 在 `:36,:80`) | `CREATE VIEW … SELECT *`，下游按列名 `f1/f3/f5` 取 | 视图元数自适应；消费侧是显式聚合列表 |
| `migrate_futures_daily_add_src.py:102`、`backfill_daily_pnl.py:33` | `CREATE TABLE … AS SELECT *` | CTAS 元数自适应 ⇒ ADD COLUMN 不会致错 |

## ③ 每处的风险证据（ALTER 史 / 列数）

**表加列史**（`grep -rniE "alter[[:space:]]+table"` + `ADD COLUMN` 第二通路 = 42/27 条）：

| 表 | ALTER 史 | 列数 |
|---|---|---|
| `pending_orders` | **3 次** `async_orders.py:66,70,75` | **16**（13 CREATE + 3 ALTER，代码 DDL 计） |
| `sim_positions` | **1 次** `add_peak_price.py:12`（`peak_price`） | **13**（ORM `models.py:559-576` 列 12 + `peak_price`）⚠ ORM **没登记** `peak_price` = 模型/表漂移 |
| `apocdata_announcements` | **程序化循环** `announcement_parser.py:80` `ALTER TABLE … ADD COLUMN %s %s` | **12 + N**（解析字段数可变）⇒ **未核** |
| `exec_account/exec_positions/exec_orders/exec_repos` | 无 | 6 / 6 / 12 / 9（代码 DDL） |
| `minute_bars` | 无 | 8（**4 份重复 DDL**：`minute_collector.py:41`、`backfill_minute.py:178`、`_backfill_all_etfs.py:42`、`_backfill_etfs.py:42`，内容一致） |
| `stock_daily` | 无（代码内） | **未核** — 仓库里的 `stock_daily` DDL（`data_pipeline.py:40`、`backfill_daily.py:93`，均 9 列）是 **`ml_training.db`** 的，**不是生产 `market_data.db`** |
| `corporate_actions` | 2 次 `corporate_action.py:210,212` | 13 |
| `futures_daily` | 1 次 `migrate_futures_daily_add_src.py:114` | 未核 |
| `stock_daily_qfq` | 1 次 `backfill_market_cap.py:126`，`VALUATION_COLS` | 未核 |

⭐ **`VALUATION_COLS = ["total_mv","circ_mv","pe_ttm","pb"]`（`backfill_market_cap.py:79`）正好 4 个** ⇒ 独立印证你说的「毁过 4 个估值列」。同源证据在 `backfill_qfq_tushare.py:217`：「临时表无这 4 列, `SELECT *` 或 upsert 会置 NULL 毁数据」，其修复（:220-224）正是**两侧都写显式 11 列**。

## ④ 可机械化的判据

**判据**：`SELECT *` 的结果（元数开放）**必须**只被按名消费。否则 FAIL。
`row_factory=sqlite3.Row`（模块级证据）或 `cur.description`/`dict(row)`/`dict(zip(cols,row))` → 按名；元组解包、`row[int]` → FAIL；**判不出 → FAIL（默认拒绝）**。

**它会不会恒真？——我用已知坏样本喂过（准则 10）**：

| 样本 | 结果 |
|---|---|
| 15 个变量名 ← `SELECT * FROM pending_orders`（**真实历史缺陷**） | RED ✅ |
| `for a,b,c,d in rows`（rows←`SELECT *`） | RED ✅ |
| `a,b = conn.execute("SELECT * …").fetchone()` | RED ✅ |
| `conn.execute("SELECT * …").fetchone()[3]` | RED ✅ |
| `for a,b in conn.execute("SELECT * …")` | RED ✅ |
| `rows[0]` → `a,b = pair`（传播） | RED ✅ |
| `S="SELECT * …"` 变量传参 | RED ✅ |
| `row_factory` + `r["id"]` | green ✅ |
| `description` + `dict(zip())` | green ✅ |
| `[dict(r) for r in rows]` | green ✅ |

**8/8 坏样本变红、4/4 好样本保持绿**，且入口条件 `assert files`（0 文件 = RED）。
⚠ **第一版判据 100% 恒真**——对全部 7 个坏样本一律报绿。两个 bug：`Assign.target` 用错（Tuple 目标被跳过）、`v is n` 漏掉 `.fetchone()` 包装层（`execute` 的父节点是 **Attribute** 不是 Call）。**没喂坏样本我根本发现不了**。

**失明面（诚实列举）**：
1. ⛔ **完全不看写侧** — `backup_factor_pnl_table.py:47` 对它隐形。
2. ⛔ **对「非 `SELECT *` 但位置耦合」整类失明**：那 81 个解包 + **298 个整型下标**点，判据一个都看不见。它们对 ADD COLUMN 免疫（SELECT 列表是显式的），但对 **SELECT 列表被编辑**会响：解包→响亮 `ValueError`，`row[3]`→**静默错配**。**298 个静默点目前无任何守卫**。
3. 只认 `SELECT *` 字面量（含同作用域变量）。漏：限定星 `SELECT t.*`（当前全仓 **0 处**，缺口存在但未命中）、运行时拼装、非 `.py` 文件（`src/scripts` 下 `.sql` **0 个**）。
4. **假阳性**：`fetchall()[0]` 被当列下标（实为行下标）。

**写侧判据（我实测校正了机制）**：`INSERT…SELECT *` **本身不会**静默置 NULL：

| 形态 | 实测（sqlite 3.50.4，内存库） |
|---|---|
| `INSERT INTO dst SELECT * FROM src`（7 vs 8 列） | **响亮** `OperationalError: table dst has 7 columns but 8 values were supplied` |
| `INSERT OR REPLACE INTO t3 (a,b) SELECT * FROM tmp3`（t3 有第三列 c） | **无报错，c 静默变 NULL** ⚠ |
| `INSERT INTO dst2 (a,b) SELECT * FROM src2`（dst2 有 c） | **无报错，c 静默 NULL** ⚠ |

⇒ **静默形的前提是「目标列清单比表窄」，不是 `SELECT *` 本身。**

## ⑤ 未核清单

1. **所有列数都是代码 DDL 计数，未对活库跑 `PRAGMA table_info`**（遵守不连库）。已被代码外 ALTER 改过的表会偏。
2. `stock_daily`（生产 `market_data.db`）**DDL 不在本仓库** ⇒ 列数未核；无代码内 ALTER 史，但仓外可能改过。
3. `apocdata_announcements` 实际列数取决于 `announcement_parser._ensure_columns` 跑过几轮 ⇒ 未核。
4. `futures_daily`、`stock_daily_qfq`、`exec_*` 的活库列数未核。
5. `minute_bars` 4 份重复 DDL 是否在活库里真的一致——未核。
6. 未跑 pytest、未执行任何仓库脚本（遵守）。

## ⑥ 我认为你的前提/方法有问题的地方

1. ⭐ **「SELECT * + 位置解包」这一类现在是空的**。按你的字面口径答，答案是「0 处，附证明」——这最容易变成**假的全清**。你的账本写「其余表未普查」，真正的缺口不是「还有哪些 `SELECT *` 没查」，而是**风险已经换了介质**：修 `row_factory` 把风险从 `SELECT *`（元数开放）推到了「显式列清单 + 位置取值」上——那 298 个 `row[3]` 是**静默**的，比原来的 `ValueError` **更坏**。
2. ⚠ **你转述的静默机制不准**（我实测过，见 ④ 表）：不是 `INSERT OR REPLACE … SELECT *` 把缺列置 NULL，而是**目标侧写了更窄的显式列清单**才静默。这直接改变机械判据要盯的对象——**必须查目标列清单，不是查 `SELECT *`**。
3. ⚠ **你的普查范围偏窄**：你限定 `src/`+`scripts/`，但仓根 `*.py` 同样有 `SELECT *`（`check_chg2.py:9`、`backfill_daily_pnl.py:33`、`backfill_qfq_tushare.py:217` 旁证）也有 ALTER（`add_peak_price.py:12` 正是 `sim_positions` 的加列史来源）。报「全仓已普查」会不成立。
4. ⚠ **`execution_ledger.py` 的 7 处看起来最危险（7/18 集中在一文件），实际最安全**——因为它 `:225` 一行 `row_factory` 把整模块都护住了。**按文件计数会把注意力全引到错的地方**：真正的护城河是「连接级的 `row_factory`」，不是「文件里有没有 `SELECT *`」。
5. ⚠ 你说「行号会漂 ⇒ 给符号名」——同意，且本次**行号确实两套**：AST 报的是 Call 节点行（`async_orders.py:218`），grep 报的是字符串行（`:219`）。我上面全部用 grep 的磁盘真值行号，符号名为准。

**关键路径**：`C:/Users/<USER>\finagent\src\simulation\async_orders.py`（本类实伤+已修）、`C:/Users/<USER>\finagent\scripts\backup_factor_pnl_table.py`（写侧活跃实例）、`C:/Users/<USER>\finagent\src\simulation\execution_ledger.py`（`:225` 连接级护城河）、`C:/Users/<USER>\finagent\src\data\market\announcements_apocdata.py`（`:384-388` 最稳一式）、`C:/Users/<USER>\finagent\backfill_qfq_tushare.py`（`:217` 4 列毁数据的原始证据）。
