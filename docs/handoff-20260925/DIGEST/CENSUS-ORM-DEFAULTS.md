# CENSUS-ORM-DEFAULTS —— 28 张 ORM 表的「NOT NULL 且无 SQL 默认」列 × 手写 SQL 写入点 普查

- 分片：`CENSUS-ORM-DEFAULTS`（只读）
- 日期：2026-09-25
- 目标：补 `census-schema-drift` 自报的**最大帧缺口**「28 张 ORM 表的列级比对根本没做」，
  并把「缺一个 `NOT NULL` 列」在 `INSERT OR IGNORE`（静默丢）与裸 `INSERT`（会炸）两个方向上的后果分开判。
- ⛔ 全程未改任何仓库文件、无 git 写、库连接一律 `mode=ro`。

---

## §0 一句话结论

**在 `src/` + 仓库根 `*.py` + `scripts/` 共 54 处「表名命中 28 张 ORM 表」的手写 SQL 写入点里，
P1（`OR IGNORE` 且缺 `NOT NULL` 无默认列 ⇒ 静默丢）＝ 0，P2（裸 `INSERT`/`OR REPLACE` 且缺列 ⇒ 会炸）＝ 0。**

⚠ 但这不是「这一类已清」—— 见 §5 覆盖边界。本轮真正的产出是 **§4 三条结构性发现**，
其中 **N1（同名表跨库撞车）** 会让**任何**单库口径的「列清单 ⊇ NOT NULL 集」判定失真，
而且它**当场把我自己的一处 P2 判成了假阳性**（§3.3）。

---

## §1 枚举口径（先讲清我怎么找的，再讲结论）

### 1.1 ORM 定义处（全量枚举）

- 判据命令（⚠ 为避免 U+007C，拆成三条 grep，**均已原样跑过**）：
  `grep -rn "DeclarativeBase" --include=*.py src/` ·
  `grep -rn "declarative_base" --include=*.py src/` ·
  `grep -rn "__tablename__" --include=*.py src/`
- 命中：`src/data/storage/models.py` **唯一**一处 `class Base(DeclarativeBase)`（`:86`），
  `__tablename__` 恰好 **28** 处。⇒ **ORM 定义处只有这一个文件，28 张表。**
- `models.py:1-7` 文件头 docstring 逐字：
  > `"""` · `SQLAlchemy 2.0 ORM models for the Chinese Financial Market AI Agent system.` ·
  > `All 28 tables covering stocks, funds, bonds, indices, northbound flows,` ·
  > `margin trading, dragon tiger, news, policies, market regimes, strategy signals,` ·
  > `sector performance, simulation/backtest, agent memory, and trading calendar.` · `"""`
- ⚠ **`models.py` 自己没有任何关于「手写 SQL 必须点名全部 NOT NULL 列」的约定。**
  那条约定写在**别处**（见 §4.1），它是**判据**，不是我的发明。

### 1.2 手写写入点（三处来源分开数，⛔ 不合并成一个数）

| 来源 | 含 `INSERT`/`REPLACE INTO` 字样的行 | SQL 可静态求值的 `execute`/`executemany` 写入点 | 表名命中 28 张 ORM 表 |
|---|---|---|---|
| `src/` | 94 行 / 39 文件 | **92** | **20** |
| 仓库根 `*.py` | 61 行 / 40 文件 | — | **20** |
| `scripts/` | 59 行 / 27 文件 | — | **14** |
| 合计 | 266 行 | — | **54** |

- 命令：`python <tmp>/orm_final_census.py`（AST 遍历；⚠ 写在 `%TEMP%`，**不落仓库**）。
- 排除：`tests/` 与 `evals/`（非生产层，其 `INSERT` 打在 fixture 上）；
  `backups/`、`node_modules`、`site-packages`。
- **别名 / 包装器怎么追的**（⛔ 只 grep `INSERT INTO` 会漏 `f"INSERT INTO {table}"`）：
  本普查不 grep 文本，而是 **AST 取字符串常量 + `ast.JoinedStr` 重建**，
  再把 `FormattedValue` 里的 `Name` 回到**模块级常量表**求值 ⇒ `f"INSERT INTO {table}"` 类**能重建前缀**，
  且列清单从同一个重建串里取（所以「表名解析出来而列清单解析不出」是可分辨的两种状态）。
- **连接接收者怎么追的**：从 `.execute(...)` 的 `func.value` 起，
  按 `Name → 同函数内赋值 → sqlite3.connect(<path>)` 回溯，
  再对辅助函数（`_connect()` / `self._conn` / `_transaction()`）**递归进函数体找 `connect(` 或 `return`**（深度上限 4~8）。

### 1.3 未解开的处数（正面回答分片上一轮的「33 处」）

- `src/` 的 92 个写入点里：**静态解析出目标 DB = 51**（50 → `market_data.db`，1 → `minute_bars.db`），
  **静态解析不出 = 41**。
- 其中**表名命中 28 张 ORM 表**的有 **8 处**，我**逐处读码人工定性，8 处全部解开**：

| 写入点 | 人工定性的目标库 | 判据 |
|---|---|---|
| `MemorySystem.remember`（`src/agent/memory.py:354`） | `agent_memory.db` | 本文件自建 `DB_SCHEMA`（`:38`）；`:200` 逐字 `return r"<EXCLUDED_DATA_ROOT>\database\agent_memory.db"` |
| `_persist_signals`（`src/replay/driver.py:333`） | `replay\replay.db` | 形参 `replay_db`；`replay_db.py:27` `DEFAULT_REPLAY_DB = r"<EXCLUDED_DATA_ROOT>\database\replay\replay.db"` |
| `PaperPortfolio` 6 处（`portfolio.py:107,444,449,452,661,844`） | `market_data.db`（实盘）**或** `replay.db`（重放） | `portfolio.py:91` `self._conn = _sql.connect(_db,…)`；`:90` `_db = db_path or r"<EXCLUDED_DATA_ROOT>\database\market_data.db"`（`db_path` 由重放路径传入 `replay.db`） |

- **⇒ 目标库静态解析不出的生产写入点，在「表名命中 28 张 ORM 表」这个范围内 = 0。**
- 其余 33 处解不开的都是**非 ORM 表**（`exec_*` / `observation_*` / `factor_*` / `limitup_*` / `pending_orders` …），
  ⚠ **本轮不在范围内、我没有核过它们的列覆盖** ⇒ 标未核。
- 另有 **4 处**目标库是 `:memory:`（`scripts/post_deploy_verify.py:423,435,436,445`）——
  它们**不是生产库**，见 §4.4。

---

## §2 ORM 侧全量枚举：28 张表 × 必须被点名的列

### 2.1 口径

- 判据 = **活库 `PRAGMA table_info` 的 `notnull==1` 且 `dflt_value IS NULL`**，
  ⛔ 不是只读 ORM 声明（本次发现恰恰是「ORM 声明与活库不一致」，见 §4.3 N2）。
- 排除规则：**`pk==1` 且列类型是 `INTEGER`** 时排除（= rowid 别名，省略由 SQLite 自动分配）；
  **非 INTEGER 的主键不排除**（`stocks.code`、`trading_calendar.date` 仍在清单里）。
- ⭐ **这是实跑过的，不是推断**（双向自证；DDL 从生产库只读取出，⚠ 全程 `:memory:`，不碰生产库）：

  | 表 | 主键列 | 在 `sqlite_sequence` | 省略主键列的单行 INSERT 实测 |
  |---|---|---|---|
  | `daily_briefings` | `id` | **在** | `OK rowcount=1 id=1` |
  | `sim_positions` | `id` | 不在 | `OK rowcount=1 id=1` |
  | `agent_decisions` | `id` | 不在 | `OK rowcount=1 id=1` |
  | `stocks` | `code`（非整数） | 不在 | **`RAISED IntegrityError`** |
  | `trading_calendar` | `date`（非整数） | 不在 | **`RAISED IntegrityError`** |

  ⇒ 两条判据都成立：省略 `INTEGER PRIMARY KEY` **安全**（与 `sqlite_sequence` 无关，`daily_briefings` 在表里也 OK）；
  省略**非整数主键** **会炸**（后两行就是「放松方向上也变红」的那一半）。
- ⚠ **订正我自己的一处错**：本报告初稿写的是「`sqlite_sequence` 里有 17 张表，28 张 ORM 表一张都不在里面」
  —— **假**：`daily_briefings` 就在 `sqlite_sequence` 里（它用了 `AUTOINCREMENT`）。
  该句既不成立、也**本来就不必要**（理由见上表）。⇒ 结论未变，**论据已换**。

### 2.2 清单（表名 · NOT NULL 且无 SQL 默认的列）

```
stocks              : code, name, market
stock_daily         : code, date
funds               : code, name, fund_type
fund_daily          : code, date
bonds               : code, name, bond_type
bond_daily          : code, date
market_indices      : code, name
index_daily         : code, date
northbound_flow     : date
northbound_stock    : date, code
margin_trading      : date
dragon_tiger        : date, code
news_articles       : source, title, is_analyzed      <<< is_analyzed = W1 那一列
news_sentiments     : article_id
policy_events       : title, impact_score
market_regimes      : start_date, regime
strategy_signals    : date, symbol, strategy_name, signal_type, is_executed
sector_performances : date, sector_code
sim_portfolios      : name, initial_capital, cash, commission_rate, min_commission, stamp_tax_rate, is_active
sim_positions       : portfolio_id, symbol, total_qty, available_qty, avg_cost,
                      unrealized_pnl, realized_pnl, total_dividend, holding_days
sim_orders          : portfolio_id, symbol, direction, order_type, quantity, status
sim_trades          : order_id, portfolio_id, symbol, direction, quantity, price, amount,
                      commission, stamp_tax, transfer_fee, total_cost
sim_daily_snapshots : portfolio_id, date, total_value, cash, positions_value,
                      daily_pnl, cumulative_pnl, num_trades_today
backtest_runs       : run_name, strategy_name, start_date, end_date, initial_capital
agent_memories      : category, title, importance, access_count     <<< 见 §4.3 N1，口径要改
daily_briefings     : date
agent_decisions     : step
trading_calendar    : date, is_trading_day
```

### 2.3 根因类：**全是** Python 侧 `default=` 而无 `server_default=`

- **`server_default` 全仓 `src/` 命中 = 1 处，而且是注释不是代码**：
  `src/simulation/portfolio.py:104` 逐字
  > `# 是 NOT NULL 且无 server_default(只有 ORM 的 Python 端 default),`
- ⇒ ORM 声明里的 `default=`（如 `mapped_column(Integer, default=0)`）**不生成 SQL `DEFAULT` 子句**，
  所以活库 DDL 里这些列**一个 `dflt_value` 都没有**（已用 `PRAGMA` 逐列验证）。
- **8 张表**含此类列（= ORM 写了 `default=` 且列非 `Optional`）：
  `news_articles`(url,is_analyzed) · `policy_events`(impact_score) · `strategy_signals`(is_executed) ·
  `sim_portfolios`(4 列) · `sim_positions`(4 列) · `sim_orders`(status) ·
  `sim_daily_snapshots`(3 列) · `agent_memories`(importance,access_count)

  ⚠ **这个「8 张」与账本 `docs/backlog-master-20260917.md` §B 逐字写的「28 张 ORM 表里 **8 张**含此类列」、
  以及 `W2` 的「另 **7** 张」（= 8 减掉 W1 的 `news_articles`）完全一致。**
  ⇒ ⛔ **这不是新发现，是我用另一条通路（活库 PRAGMA + AST）对既有结论的独立复现。** 附出处：`docs/backlog-master-20260917.md` §B 与 §C 的 `W2` 行。

---

## §3 逐写点覆盖判定

### 3.1 判定规则（按冲突子句**分开**判）

- 缺列 **且** 该语句带 `OR IGNORE` ⇒ **P1 静默丢**
- 缺列 **且** 该语句是裸 `INSERT` 或 `OR REPLACE` ⇒ **P2 会炸**
- ⚠ 上轮教训：只查「缺哪些列」会在更危险的那个方向上失明。

### 3.2 结果：54 处写入点，**P1 = 0，P2 = 0**

| 来源 | 写入点 | `OR IGNORE` | `OR REPLACE` | 裸 `INSERT` | P1 | P2 |
|---|---|---|---|---|---|---|
| `src/` | 20 | 3 | 2 | 15 | 0 | 0 |
| 仓库根 `*.py` | 20 | 12 | 4 | 4 | 0 | 0 |
| `scripts/` | 14 | 4 | 0 | 10 | 0 | 0 |
| **合计** | **54** | **19** | **6** | **29** | **0** | **0** |

`OR IGNORE` 那 19 处全部点名了该表的 NOT NULL 无默认列（逐处核过），例如：
`src/data/universe.py:271`（stocks：code,name,market 齐）· `:135`（stock_daily：code,date 齐）·
`src/data/margin_fetcher.py:107`（margin_trading：date 齐）·
`backfill_money_standalone.py:67`（news_articles：**已含 `is_analyzed`** —— 即 `47f82bf` 修好的那一处，我复核确认已带）。

### 3.3 ⚠ 一处**假阳性**要当场撤回（我的第一版判成 P2）

- 第一版普查报 **P2**：`src/agent/memory.py:354` 的 `INSERT INTO agent_memories` **缺 `title`**。
- **撤回原因**：那是拿 **`market_data.db`** 的表结构去比对一条其实写 **`agent_memory.db`** 的语句 ⇒ **口径错**。
  该表在 `market_data.db` 有 `title NOT NULL`，在 `agent_memory.db` **根本没有 `title` 列**，
  而且 `agent_memory.db` 的 `category` / `content` / `date` 三个真 NOT NULL 列**该语句全点名了** ⇒ **不是缺陷**。
- ⚠ 更值得记的是：**这条假阳性只可能由 §4.3 N1 那个「同名表跨库撞车」产生**，
  而它**不会自己报错** —— 它长得和一条真 P2 一模一样。

### 3.4 另一处**假阳性**（脚本自己会自适应，不是缺陷）

- 扫描器报 `scripts/repair_stock_daily_fabricated.py:56` 为 `P1-SILENT(OR IGNORE)`，缺列 `['code','date']`。
- 读码：列清单是 **`cols = [r[1] for r in conn.execute("PRAGMA table_info(stock_daily)")]`** 现算的，
  再 `','.join(cols)` 拼进语句 ⇒ **它点名了该表的全部列**，随 `ALTER` 自适应。
- ⇒ **撤回**。⚠ 这是「扫描器把动态列清单记成缺列」的**单向失明**，
  ⛔ 不能把「我没解析出来」写成「它缺列」。

---

## §4 四条结构性发现（N1 最值钱；N5 与既有账本重复，已降级）

### N1 ⭐ 同名表跨库撞车：`agent_memories` 活在**两个库、两份 DDL、两个同名 Python 类**里

- `<EXCLUDED_DATA_ROOT>` 下共 **34** 个 `.db` 文件（含备份）。表名命中 28 张 ORM 表名的**非备份**库有 **5** 个：

| 库文件 | 命中的 ORM 表名 |
|---|---|
| `database\market_data.db` | 全部 28 张（ORM 的规范库） |
| `database\agent_memory.db` | `agent_memories`（**656 行**） |
| `database\replay\replay.db` | `sim_portfolios`,`sim_positions`,`sim_orders`,`sim_trades`,`sim_daily_snapshots`,`strategy_signals` |
| `database\convertible_bond.db` | `bond_daily`（292,220 行） |
| `ml_training.db` | `stock_daily`（748,289 行） |

- **两个 `AgentMemory` 类，两个 `agent_memories` 表：**

  | 侧 | 定义处 | 目标库 | DDL 来源 | 行数 | 消费者 |
  |---|---|---|---|---|---|
  | ORM 模型 | `models.py:709 class AgentMemory(Base)` | `market_data.db` | 运行期 `create_all` | **0** | `MemoryRepository`（`repositories.py:479-510`） |
  | 普通类 | `memory.py:177 class AgentMemory` | `agent_memory.db` | 本文件自建 `DB_SCHEMA`（`memory.py:38`） | **656** | `bilibili_learner.py:163`、`frequency_engine.py:350`（都 `from src.agent.memory import AgentMemory`） |

- ⭐ **`MemoryRepository` 零消费者**（换了 4 条通路复核，⛔ 不含 `head`）：
  `grep -rn "MemoryRepository" --include=*.py .` = **0**（含 `tests/`）·
  `grep -rln "MemoryRepo" --include=*.py .` 只回 `repositories.py` 自己 ·
  `grep -rn "from src.data.storage.repositories import …"` 的 20 处导入里**没有** `MemoryRepository` ·
  `src/data/storage/__init__.py` 只有 1 行（空）。
  ⇒ 与 `MarketRegime` 同形（`models.py:459` 的 docstring 自己写着「⚠ 死 ORM 模型(仅 schema, 无写入路径, 表恒空)」），
  **但 `AgentMemory` 没有这句 docstring** ⇒ 它**看起来是活的**。
- ⚠ **危害是「静默空」**：任何对 `market_data.db` 查 `agent_memories` 的读，返回 0 行且不报错，
  而真正的记忆在另一个文件里、且**列结构不同**（`agent_memory.db` 无 `title`，多 `fingerprint`）。
- ⚠ **口径修正（对账本 §B / W2 的「8 张」）**：`agent_memories` 作为 class-A 成员**只在 `market_data.db` 成立**；
  那条路径是死的 ⇒ 它的「潜伏」**永远不会兑现**。
  ⛔ 我不改账本的数，只登记这个口径差。

### N2 ⚠ ORM 声明与活库**反向**不一致：`news_articles.url`

- `models.py:390`：`url: Mapped[str] = mapped_column(String(1024), default="", …)`
  —— `Mapped[str]`（**非 Optional**）⇒ ORM 认为 **NOT NULL**。
- 活库 `market_data.db` 的 DDL 逐字：`url VARCHAR(1024),`（**notnull=0，可空**）。
- 方向：**ORM 比活库严**。⇒ 现在不产生静默丢（活库更松），
  但 **28 张表的 DDL 是运行期生成** ⇒ **任何按当前 ORM 新建的库会得到 `url NOT NULL`**，
  而生产库是可空的 ⇒ 两边**从此分叉**（新库上「漏点名 url」会静默丢，生产库上只写进 NULL）。
- 另有语义后果：活库可空 + `default=""` 只是 Python 侧 ⇒ **手写 SQL 漏点名 url 会写 `NULL` 而不是 `""`**。
  ⚠ **是否有读者假定 url 是 str（会像 `LooseDate` 那样读崩）我未核** ⇒ 标未核。

### N3 ⚠ 另外 3 个库的同名表：DDL 与 ORM **完全不同**（不只是漂移）

- `convertible_bond.db` 逐字：
  `CREATE TABLE bond_daily(code TEXT, date TEXT, open REAL, high REAL, low REAL, close REAL, volume REAL)`
  —— 7 列、**零 NOT NULL**；而 ORM `BondDaily`（`models.py:226`）是 9 列含 `ytm`/`change_pct`。
  ⇒ ⛔ **ORM 的 `BondDaily` 不描述这张表**；按 ORM 列集写的手写 SQL 打到这里会「no such column」。
- `ml_training.db` 逐字：9 列 `(code,date,open,high,low,close,volume,amount)` + `PRIMARY KEY (code,date)`；ORM `StockDaily` 是 19 列。
- `replay\replay.db` 的 6 张表是 `create_replay_db`（`src/replay/replay_db.py`）
  **在创建时从 `market_data.db` 拷的精确 schema**（文件头逐字：「从 `market_data.db` 拷贝**精确 schema**」），
  ⇒ 它是**一份快照**。⚠ 实测它**已经落后**：`market_data.db.sim_daily_snapshots` 有 `source TEXT`，
  **`replay.db` 的同名表没有这一列**。
  - 后果：任何点名 `source` 的 INSERT 在 `replay.db` 上会「no such column」而**只在重放路径炸**。
  - ⚠ 现状：**没有任何写入点点名 `source`**（我已扫过全部 54 处）⇒ **潜伏**，不是缺陷。

### N4 ⚠ 位置式 `INSERT`（写侧的 `SELECT *` 位置耦合）

- `scripts/backfill_daily.py:158` 逐字
  `"""INSERT OR IGNORE INTO stock_daily VALUES (?,?,?,?,?,?,?,?)"""`
  —— **一个列名都不点**。目标库是 `ml_training.db`（`:22` `DB_PATH = get_data_dir() / "ml_training.db"`），
  其 8 列顺序恰好是 `(code,date,open,high,low,close,volume,amount)` ⇒ **今天是对的**。
- ⚠ 但绑定关系只靠**列顺序**：若哪天把 `DB_PATH` 指向 `market_data.db`（19 列），
  8 个位置值会落到 `(id,code,date,open,high,low,close,pre_close)` ⇒ 在 `OR IGNORE` 下**静默写坏 8 列**，不报错。
- ⇒ 与本仓已记的「`SELECT *` 位置解包」是**同一族的写侧孪生**。**潜伏**，不报缺陷。

### N5 ⚠ `post_deploy_verify.py` 的 fixture DDL 与生产不同 —— ⛔ 但**账本已记过**，降级为口径提示

- 实测 `scripts/post_deploy_verify.py:391` 逐字
  `"sim_orders": "CREATE TABLE sim_orders (symbol TEXT, created_at TEXT, action TEXT)"`
  —— 3 列玩具表；生产 `sim_orders` 是 16 列，且**没有** `created_at` / `action` 这两个列名。
- ⇒ 这个验证通道**结构上无法**检验 NOT NULL 类；而 `scripts/_verify_news_insert_p1.py` 的 docstring 自己写着
  「Real DDL is read from the production DB read-only so the fixture cannot drift from reality
  (**project rule**: fixture tests must use the real table definition)」⇒ 两处**口径不同**。
- ⛔ **但这不是新发现**：`docs/backlog-master-20260917.md:4175` 已逐字记过
  「`post_deploy_verify.py` 的 **fixture DDL 字符串**被记成「写了 `sim_orders`」」为**假阳性**。
  ⇒ 我只登记「它与 `_verify_news_insert_p1.py` 的真 DDL 口径不一致」这一层，⛔ 不报成缺陷。

---

## §5 四条硬要求核查 + 覆盖边界

### ① 文件自身声明的规矩（逐字抄）

- `src/data/storage/models.py:1-7`：见 §1.1。**该文件没有关于手写 SQL 的约定。**
- ⭐ 约定在**别处**，我抄它自己的话：
  - `src/simulation/portfolio.py:104-105`（同一条 INSERT 的上方注释）逐字：
    > `# commission_rate/min_commission/stamp_tax_rate/is_active 在 DDL 中`
    > `# 是 NOT NULL 且无 server_default(只有 ORM 的 Python 端 default),`
    > `# 裸 SQL INSERT 必须显式给值, 否则新账户(如 replay 隔离账户)创建时`
    > `# 会撞 NOT NULL constraint。取值与 fee_calculator 默认一致。`
  - `src/simulation/portfolio.py:832-839`（`take_snapshot` 内）逐字：
    > `# #84 修(09-18): 原列清单漏了 cumulative_pnl 与 num_trades_today —— 二者在`
    > `# sim_daily_snapshots 里是 **NOT NULL 且无 DEFAULT**(已读 DDL 确认；实跑同 DDL 复现`
    > `# IntegrityError: NOT NULL constraint failed: ...num_trades_today) ⇒ 本 INSERT 必抛。`
  - ⇒ **这两处就是本仓成文的判据**：手写 SQL 必须点名「NOT NULL 且无 SQL 默认」的列。
    §3 就是拿这条判据逐处判的。★ 且我在**动手前**读到了它（§1.1 先读 docstring，§3.2 才下判定）。
- `src/replay/replay_db.py:1-14` 文件头逐字含「铁律：读历史数据只读真实库，写交易状态只写隔离库。」
  ⇒ N3 的 replay 隔离是**设计如此**，⛔ 不报成缺陷。

### ② 设计文档

派单原命令**已原样跑过**（输出即下面各条）；⚠ 此处只是**不把 U+007C 写进本文件**：

- `docs/backlog-master-20260917.md:4410-4415` 已逐字引 SQLite 官方文档并把机制写成一句话：
  > 「**少点名一个 `NOT NULL` 列」这一个事实，在两个方向上后果完全不同**」
  > 「The ON CONFLICT clause is allowed on **UNIQUE, NOT NULL**, CHECK and FOREIGN KEY constraints.」
  > 「**No error is returned** for uniqueness, **NOT NULL**, and UNIQUE constraint errors…」
- `:4421` 已把**根因类**写成规则：
  > 「凡是 ORM 写 `default=` 而无 `server_default=` 的 `NOT NULL` 列，任何手写 SQL 的写者都必须显式点名它。」
- `:4431` `W1` 已修（`47f82bf`）；`:4432` `W2` 已把「另 7 张表的同类」登记为**潜伏**并建议**只读巡检**；
  `:4456` `W9` 记 `is_analyzed` 在 `src/data/pipeline.py:1037` 那条写者上已坏。
- `docs/backlog-dupe-map-20260924.md:63` 与 `:2325` 记 `#84`/`T2`（快照漏两个 NOT NULL 列）已修。
- ⇒ ⛔ **「缺一个 NOT NULL 列在 OR IGNORE 下静默丢」这条机制，账本已完整记录 ⇒ 我改口径为「复现 + 补全枚举」，不报新发现。**

### ③ 记忆库

派单原命令**已原样跑过**，命中并逐条读：

- `work-style-silent-drop-confident-total.md` —— **不是**本类缺陷，是**仪器病**：
  「选一个维度做穷举 → 静默丢弃不匹配的 → 报一个自信的全部/总数」。
  ⇒ ⭐ 我把它当**对本普查的警告**用：§1.2 把三处来源**分开数**、§3.4 与 §3.3 **主动撤两条假阳性**、
  §5 明写覆盖边界，都是这条记忆的直接应用。
- `work-style-select-star-positional-coupling.md` —— **N4 的正面先例**（位置耦合族，读侧已有记忆，写侧本轮补）。
- `work-style-id-space-collision.md` —— 「编号空间撞车 ⇒ 按编号的自动动作静默串味」。
  ⇒ ⭐ **N1 是它在「表名空间」上的同构体**：表名跨库撞车 ⇒ 按表名做的列级比对会静默串味。
- `work-style-guard-shape-default-deny.md` / `work-style-one-sided-assertion-blind-to-loosening.md`
  ⇒ 用在 §3.1：**按冲突子句分开判** + 撤假阳性。
- ⚠ 判据：这三条**都不含**「28 张表 × 手写写点」的逐列清单 ⇒ 本轮是**补枚举**，不是重报结论。

### ④ 引用格式

本文件全部引用都给 **符号名（文件:行号）**，例如
`MemorySystem.remember`（`src/agent/memory.py:354`）而不是裸 `:354`。

### ⑤ 覆盖边界（⛔ 防止把「P1=0」读成「这一类已清」）

1. 本轮只判**表名精确命中 28 张 ORM 表**的写入点。**「非 ORM 表」的 33 处解不开的写入点我没核** —
   本仓活库有 **108** 张表，其中 28 张有 ORM 声明，**80 张没有**（与 `census-schema-drift` 报的「37 张活表无任何代码声明」口径不同，⚠ 我没核它那个数）。
2. `f-string` 动态表名：本轮能重建前缀，但**表名与列名都来自变量的写入点**仍会整条漏掉（本轮 0 处落到 ORM 表，但那是**在 28 张表这个范围内**）。
3. **`UPDATE` 不在本轮范围**（判据只覆盖 INSERT/REPLACE）。`UPDATE` 缺列不会触发 NOT NULL，但会静默不改值 ⇒ 是**另一类**。
4. `tests/` 与 `evals/` 未扫（非生产层）。
5. N2 的「url 有无读者假定 str」、N3 的「replay.db 快照落后是否有别的后果」**我未核** ⇒ 标未核。
6. `agent_memories` 的 `market_data.db` 侧我只证了「0 行 + 零消费者（4 通路）」，
   ⛔ **没证**「永远不会有写者」—— 那是一句否定结论，需更强的闸。

---

### ⑥ 对账本 `W2`「只读巡检」建议的可用件

- `W2` 逐字建议：「加一道**只读巡检**：『每个手写 INSERT 点名的列 ⊇ 该表 `NOT NULL` 且无默认的列』。
  ⚠ 形状须与 `A86` 一致：**只看新增行**，否则一上线就红一片」。
- 本报告可直接给那道闸提供**清单侧**：§2.2 的「表 → 必须被点名的列」是**从活库现算**的
  （不是手写字面量 ⇒ 不会腐烂），§1.2 的三来源分开数给出**写点侧**的枚举入口。
- ⚠ 但**闸的判据本身**要注意两条（都是本轮实测踩到的）：
  ① **必须按冲突子句分开判**（`OR IGNORE` 与裸 `INSERT` 后果相反）；
  ② ⛔ **不能把「列清单解析不出」当「缺列」** —— §3.4 那处动态列清单就是反例，
     而 §3.3 那处「同名表跨库」会产出与真 P2 一模一样的假阳性 ⇒ 闸必须**先定目标库**。

---

## §6 附：复现命令

```bash
# ORM 定义处唯一性 + 28 张表（三条分开跑，避开 U+007C）
grep -rn "DeclarativeBase" --include=*.py src/
grep -rn "__tablename__" --include=*.py src/

# 活库 NOT NULL 且无 SQL 默认（只读）
python -c "import sqlite3;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True);print([(r[1],r[3],r[4]) for r in c.execute(\"PRAGMA table_info('news_articles')\")])"

# server_default 全仓命中（应只有 1 条注释）
grep -rn "server_default" --include=*.py src/

# 同名表跨库命中
python <tmp>/orm_final_census.py    # AST 普查；脚本写在 %TEMP%，未落仓库

# MemoryRepository 零消费者（4 通路，不含 head）
grep -rn "MemoryRepository" --include=*.py . | wc -l
```

⚠ **本文件的表格单元内不含 U+007C（竖线）**；需要「或」语义的 grep 模式已拆成多条命令。
理由见 `docs/backlog-master-20260917.md` 的 `W3` 行（该字符会切碎状态格）。
⛔ 我自己第一版在正文里写了该字符的转义序列，已改掉 —— 记下来是因为 `W3` 同一行说过
「为**解释**这个坑又把那个字符本身写了出来」而**连拦两次**。
