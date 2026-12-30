# CENSUS — `trading_calendar` 空表与「今天是不是交易日」

普查分片 · 只读 · 2026-09-25 · 工作目录 `C:/Users/<USER>\finagent`

---

## §0 一句话判

**`trading_calendar` 空表 = 「设计了但从未接线」，且已在 3 份文档里被记录过（不是新发现）**；
但**它不构成缺陷**，因为**项目实际从不读它** —— 真实判据是另外 6 条互不相同的通路，
其中 ⭐ **最可靠的一条（`src/utils/calendar.py` 的 JSON 缓存）是假日感知的，且今天（2026-09-25 中秋）判对**。

⚠ **名字撞车**：`trading_calendar` 这个词在本仓指**两个完全不同的东西**，
混为一谈会把「表是空的」误读成「日历功能是空的」：

| | A. ORM 表 | B. `src/utils/calendar.py` |
|---|---|---|
| 符号 | `TradingCalendar(Base)` `models.py:791` | `class TradingCalendar:` `calendar.py:19` |
| 载体 | SQLite 表 `trading_calendar` | 内存 dict + JSON 文件 `<EXCLUDED_DATA_ROOT>\trading_calendar.json` |
| 行/条数 | **0 行**（实测 `COUNT(*)=0`，`MIN/MAX(date)=NULL`） | **8797 条**（1990-12-19 → 2026-12-31） |
| 写入者 | **无** | `_fetch_akshare()` / `_load_cache()` |
| 消费者 | **无** | 7 个模块（见 §2/§3） |

⇒ 空表是 **A 空**，**B 是满的且正确**。

---

## §1 写入者：**零个**（附命令与原始输出）

```bash
# W1 — to_sql 写日历
grep -rn "to_sql" --include=*.py . | grep -i "calendar"          # → 空（exit=1）
# W2 — 裸 SQL INSERT（不分大小写，全文件类型）
grep -rni "insert into[[:space:]]*trading_calendar" .             # → 命中数 0
# W3 — ORM 构造 TradingCalendar(...)
grep -rn "TradingCalendar(" --include=*.py .                      # → 5 处，逐条已核：全部是 B 类
# W4 — 任何文件类型里的 trading_calendar 字面量
grep -rn "trading_calendar" --include=*.sql --include=*.md --include=*.bat --include=*.ps1 .
```

W3 的 5 处逐条核对结果（**没有一处是 ORM 写入**）：

| 位置 | 是哪一类 | 说明 |
|---|---|---|
| `models.py:791` | A 定义 | `class TradingCalendar(Base)` — 定义处，非写入 |
| `models.py:804` | A | `__repr__` 内部字符串 |
| `calendar.py:23` | **B** | docstring 里的用法示例 |
| `calendar.py:203` | **B** | `get_calendar()` 单例构造 |
| `scripts/pull_all_futures_minute.py:56` | **B** | `from src.utils.calendar import TradingCalendar`（该文件 `:55` 显式 import B 类）|

⇒ **A 类没有任何构造点、没有 `to_sql`、没有 `INSERT`** ⇒ 表必为空。
**不是「写入者坏了」，是「写入者不存在」**。

**A 的消费者也是零个**（这是「空表无害」的关键）：

```bash
grep -n "TradingCalendar" src/data/storage/repositories.py
# → 32:    TradingCalendar,      ← 就这一行，且只在 import 块里
# occurrence count in repositories.py = 1
grep -rn "query(TradingCalendar\|add(TradingCalendar\|merge(TradingCalendar\|select(TradingCalendar\|TradingCalendar.__table__" --include=*.py .
# → count = 0
```

⇒ `repositories.py:32` 是一个**死 import**：名字进来了，**从未被使用**。

---

## §2 读取者（A 表）：**零个消费者**；B 类读取者见 §3

- A 表：见 §1 末尾 —— `repositories.py:32` 是唯一出现处，且零调用。**没有任何 `SELECT ... FROM trading_calendar`**。
- ⚠ 但有**一条死 SQL 指向 A 表**（**永不执行**，见下）：

`backfill_block_trade_2016.py:48`（`trading_days()` 内）：
```sql
SELECT DISTINCT cal_date FROM trading_calendar WHERE cal_date BETWEEN ? AND ? AND is_open=1
```
该 SQL 引用了 **`cal_date` 和 `is_open` 两列，而 A 表实际列名是 `date` / `is_trading_day`**（实测 `PRAGMA table_info`）⇒ 一旦执行必 `OperationalError: no such column`。

**但它执行不到** —— 入口条件实测为假：

```python
# backfill_block_trade_2016.py:41-43
days = [d for d in cal._trading_dates if SINCE <= d <= date.today()]
if len(days) > 2000:   # 日历完整(约 2500 日)
    return days        # ← 走这里，fallback 下面的 SQL 永不执行
```
```
实测 len(days 2016-01-04..2026-09-25) = 2608  ⇒  2608 > 2000 = True  ⇒  fallback SQL executes? False
```
⇒ **这是「隐患被一个默认值挡着」的教科书样本**：坏 SQL 存在，**当前**不被触发，
而它**每次看起来都在工作**（因为上面那条 `return` 总是先返回）。
⚠ 这与记忆 lesson [20]（隐患被默认值挡着）同形 —— **别把它当「已生效的缺陷」报**。

⚠ **但「挡着它的那个默认值」的方向要算准**（我第一版算反了，此处已订正为实测）：
`SINCE` 是**固定**的 `2016-01-04`，窗口随 `today` 前移**单调增长**，**不会**反向跌破 2000。
实测闸门**在 2024-03-27 越过 2000**：
```
len at 2026-09-25 = 2608      len at 2027-09-25 = 2672      (cache 上限 2026-12-31 => 封顶 2672)
len exceeds 2000 as of trading date: 2024-03-27
```
⇒ 该 fallback 只在 **`today < 2024-03-27` 的运行**里可达（那时会抛 `OperationalError`，
且 `backfill_block_trade_2016.py:79 days = trading_days()` **无 try/except** ⇒ 会直接崩）。
**2024-03-27 之后永远不可达** —— 隐患是**向后关门**的，不是「将来会到期」。
⚠ 该脚本**是否**在 2024-03-27 之前被跑过 ⇒ 见 §6 未核 7。

---

## §3 ⭐ 核心产出：「今天是不是交易日」判据全清单

**共 6 条独立通路**，按「覆盖节假日与否」排列。

| # | 判据（符号名 · 文件:行） | 依据来源 | **覆盖节假日？** | 失败/空值分支 |
|---|---|---|---|---|
| **1** | `TradingCalendar.is_trading_day` · `src/utils/calendar.py:132` | JSON 缓存 → akshare → **weekday** | ✅ **是**（缓存实测含 242 个 2026 交易日，15 个节假日探针**全部缺席**）| ✅ 空/异常 → `_generate_fallback()` **只认周几** `calendar.py:118-130` |
| **2** | `TradingScheduler._is_trading_day` · `src/agent/scheduler.py:755` | `SinaClient.get_trade_calendar()` | ✅ 是（日历正常时） | ⚠ 超时/异常/退避 → **`return d.weekday() < 5`**（`:771`、`:791`）**休市日误判** |
| **3** | `_is_trading_day_cached` · `src/agent/trading_daemon.py:248` | 同上 | ✅ 是（日历正常时） | ⚠ `_cached_calendar` 为空 → **`return d.weekday() < 5`**（`:271`）**休市日误判** |
| **4** | `_check_trading_day` · `src/web_server.py:359` | 同上 | ✅ 是（日历正常时） | ⚠ `except` / 空 → **`today.weekday() < 5`**（`:392`），**自标 `"source": "周末推算(非精确)"`** |
| **5** | `is_trading_day` · `weekend_pipeline.py:51` | 同上 | ✅ 是（日历正常时） | ⚠ → **`date.today().weekday() < 5`**（`:59`）|
| **6** | **纯周几 / 纯钟点**（无日历，**结构性假日失明**） | — | ❌ **否** | 无分支，直接返回 |

**#6 的逐条清单（这些**没有**日历兜底，是结构性失明的）：**

| 符号名 · 文件:行 | 判据 | 后果 |
|---|---|---|
| `_post_market_active` · `web_server.py:1401` | `now.weekday() >= 5` | ⚠ **docstring 自称「硬窗口(仅交易日)」但代码只查周几** ⇒ 节假日 15:00-16:00 会误判为「盘后正常」 |
| `_check_minute_heartbeat` · `web_server.py:1437` | `now.weekday() >= 5` + 钟点窗 | 节假日不静默（会照常告警检查）→ **可能误报停摆** |
| `_is_trading_time` · `src/agent/orchestrator.py:21` | 仅 `9:30-11:30 / 13:00-14:57` | **完全不看日期** ⇒ 节假日 10:00 返回 True（上游 `scheduler` 的 #2 是唯一日期闸）|
| `TradingDaemon._is_trading_time` · `async_orders.py:555` | 仅钟点窗 | 同上；上游闸是 `trading_daemon.py:454`（= #3）|
| `HunterStrategy.is_trading_window` · `src/agent/hunter_strategy.py:411` | 仅配置的钟点窗 | 同上 |
| `WebServer` 内联 `today.weekday() < 5` · `web_server.py:392/1409/1444` | 纯周几 | 见上 |

**其余「反推式」判据（用数据反推，天然假日感知，但语义是「上一个有数据的日」不是「日历日」）：**

| 符号名 · 文件:行 | 来源 |
|---|---|
| `memory_auditor._prev_trading_day` · `src/agent/memory_auditor.py:84` | `SELECT date FROM stock_daily ... HAVING COUNT(*)>1000` |
| `replay.universe.prev_trading_day` · `src/replay/universe.py:30` | `SELECT MAX(date) FROM stock_daily WHERE close>0` |
| `limitup_pool_mairui._trading_days` · `src/data/market/limitup_pool_mairui.py:205` | `SELECT DISTINCT date FROM index_daily`（docstring 明写「避免对节假日做无效请求」）|
| `asof.py:63` · `src/replay/asof.py` | docstring 明写「用 `date - 1day` 而非交易日历：查询 `date <= daily_through` **自然跳过周末/节假日**」|

### ⭐ 答案：「只认周几、不认节假日」的组件

**结构性失明（无兜底，必然失明）**：#6 全部 6 处 —— 且 `web_server._post_market_active` 的 **docstring 与实现不一致**（自称「仅交易日」，实为仅周几）。

**条件性失明（日历拉取失败时退化成只认周几）**：**#2 / #3 / #4 / #5 四处**。
其后果链最完整的一条是 **#3 → `async_orders` 撮合**：
```
trading_daemon.py:454  _is_trading_day_cached(today)   # 日历失败 → weekday<5 → 休市日 True
   ↓ (未 return，继续)
async_orders.py:213    _is_trading_time()              # 只查钟点 → True
   ↓
process_pending_auto() 实际撮合成交                      # ⚠ 休市日成交
```
⚠ **免责**：该链末端受 `src/simulation/paper_broker.py:27 FAST_TRACK_READ_ONLY = True` 约束（两账户只产信号不下单），
故**当前**不会真的产生休市日成交。**这条链是「若日历失败 + 若解除只读则成立」，非已发生事实。**

---

## §4 权威源在哪、为什么其它地方没用它

**✅ 项目已有正确的交易日来源，符号名：**

> **`src/utils/calendar.py` · `TradingCalendar`（B 类）· JSON 缓存 `<EXCLUDED_DATA_ROOT>\trading_calendar.json`**

**为什么它是权威的（实测，非转述）：**
```
2026 n_trading_days= 242   first 2026-01-05   last 2026-12-31
2026 Saturdays present: 0   Sundays present: 0
元旦 2026-01-01/02 缺席=True   春节 02-16..20 缺席=True   清明 04-06 缺席=True
五一 05-01/04/05 缺席=True      端午 06-19 缺席=True      中秋 09-25 缺席=True
国庆 10-01/02/05/06/07 缺席=True
```
⇒ **假日感知成立，且今天判对**：
```
get_calendar().is_trading_day(date(2026,9,25))  = False   ✅（中秋休市）
get_calendar().most_recent_trading_day()        = 2026-09-24  ✅
```

**它已被接线的消费者（7 处，全部判对）：** `src/agent/orchestrator.py:154` · `src/data/pipeline.py:171` ·
`src/cli/app.py:75` · `src/cli/data_commands.py:33` · `src/agent/cash_flow_planner.py:112` ·
`src/agent/execution_pipeline.py:92` · `src/agent/panic_rebalance.py:98`

**⭐ 已有一次「用对了它」的成功先例（可作为范例）：**
`scripts/pull_all_futures_minute.py:42 _default_end()` —— docstring 明写「走真实交易日历(本地缓存优先)」，
backlog `docs/backlog-master-20260917.md:2494` 记录**已验**：「国庆 10-01/10-06=False、春节 02-17=False、节后 10-08=True」。

**⚠ 为什么调度/执行闸（#2~#5）没用它 —— 我的判断与不确定处：**
- 代码里给出的理由是 **backlog #80**：`scheduler.py:758` docstring 写「`SinaClient.get_trade_calendar()` 最终调
  `ak.tool_trade_date_hist_sina()`，akshare 内部 requests 不暴露 timeout ⇒ 网络挂起时本函数永不返回」。
- ⚠ **但这条理由对 B 类不成立**：B 的 `load()` (`calendar.py:34-52`) **先读本地 JSON，命中即 return，零网络**。
  `_AKSHARE_FETCH_TIMEOUT = 5.0` (`calendar.py:16`) 也已加了线程超时。
- ⇒ **我的观察（标「推断」，非实测）**：#2~#5 各自重新实现了 Sina 拉取 + weekday 兜底，
  而**更可靠的 B 类就在同一个包里的隔壁文件**，且已有一个成功用例（`_default_end`）。
  为什么没有统一 —— **代码里没有写下来**，我无法从工件断定是「历史遗留」还是「有意的隔离」。
  ⛔ 不报为缺陷（见 §5 ①）。

---

## §5 四处核查

### ① 文件自身声明的规矩（逐字读）
- **A 表 ORM 定义** `models.py:791-804`：**只有列名 + 英文 `comment`**（`"Calendar date"` / `"Whether it is a trading day"` /
  `"Note (e.g., holiday name)"`）。**没有任何** docstring、注释或 `comment` 写「有意/暂不/被 X 取代」。
  ⇒ 该表**没有自我声明**。它的状态只能由**外部文档**裁定（见 ②）。
- **B 类** `calendar.py:1-5` docstring：「Generates and manages the trading calendar. Uses akshare to fetch the
  official calendar, **with a local cache for offline use**.」+ `:51` `# 3. Fallback: 工作日生成（无节假日排除）`
  + `:119` `"""Generate a fallback calendar (weekdays only, no holiday exclusion)."""`
  ⇒ ⚠ **weekday 兜底是 B 类自己写明并承认的行为**，不是疏漏。
- **#2 `scheduler._is_trading_day`** docstring `:756-770`：明确写「⚠ 超时杀不掉底层线程…必须退避：
  **退避期内直接走「周一到周五」兜底(本函数原有行为)**」+「只缓存**成功**的日历答案 ——
  退避期的「周一到周五」兜底在节假日是错的, **缓存它会让错值粘一整天**」。
  ⇒ ⚠ **写者自己知道这个兜底在节假日是错的，并做了防粘滞处理** ⇒ 是**已知的、有意识接受的**取舍。
- **#5** `weekend_pipeline.py:52` docstring 逐字：「交易日判断: 优先 Sina 交易日历, 失败回退 weekday<5 (周六日=非交易日).」

### ② 设计文档
```bash
grep -rn "trading_calendar" docs/*.md   # → 7 处
```
- `docs/capability-map.md:271` **B3-9**：`trading_calendar` **「各 0 行」**，裁定 **「建表未填」** ✅ 已记录
- `docs/db-inventory.md:101`：`| trading_calendar | 0 | 8 | date | date |`；`:1372`：`### trading_calendar  (0 行)` ✅ 已记录
- `docs/evidence-20260920-freshness-cadence-classification.md:101` **§F 真空表（10 张，COUNT=0）** 含 `trading_calendar` ✅ 已记录
- `docs/data-source-map.md:342` **「空表（0 行，值得确认是否该有）」** 含 `trading_calendar` ✅ 已记录
- `docs/data-source-map.md:360`：baostock `query_trade_dates` 交易日历 → 「已有本地缓存 → **低边际**」（未接线的理由）
- **`docs/evidence-20260919-defect-guardian.md:59`** ⭐：**`#117(b) 交易日 fallback 过弱`** 被列在
  **「4. 确认为『设计如此』的条目（附 docstring 原文）」** 之下 ⇒ **周几兜底已被正式裁定为「设计如此」，禁止当新缺陷上报。**
- `docs/backlog-master-20260917.md:2459`：#117 另列于「无超时/无上限的长跑或等待」

### ③ 记忆库
```bash
grep -rln "交易日历\|trading_calendar\|节假日\|休市" ~/.claude/projects/C--Users-<USER>/memory/
# → 命中 11 个文件
```
- `memory/finagent-project.md:126`：**「calendar.py — TradingCalendar: akshare交易日历+工作日回退」** ✅ 已记录（B 类已入档）
- `memory/work-style-alarm-inside-writer.md:25`：(b)「表级新鲜度哨兵（读库判 `MAX(date)` 落后于**交易日历**），它不依赖写者存活」
- `memory/finagent-task-scheduler-20260823.md:32`：backup_task.bat 的交易日守卫理由（baostock 周末/节假日服务器关机）
- 其余命中：`finagent-analyst-rating-factor.md` · `finagent-audit-history.md` · `finagent-baostock.md` ·
  `finagent-data-source-expiry.md` · `finagent-data-sources.md` · `finagent-factor-decision-gap-closure.md` ·
  `finagent-llm-researcher-phase1.md` · `finagent-tushare-value-analysis.md`
- ⚠ **本索引外还有 182 个记忆未列入 `MEMORY.md`** ⇒ 上面是 `grep -rln` 全目录结果（非索引结果），已按记忆
  `work-style-list-memory-names-before-trusting-grep` 的判据走。

### ④ 引用
全文引用一律给 **符号名 + `文件:行号`**；行号为 2026-09-25 快照（依 CLAUDE.md「引用代码一律 cite 符号名，行号只作附注」）。

---

## §6 未核清单（⛔ 不许当结论用）

1. **#2~#5 为什么没改用 B 类** —— 代码与文档均无记载。我的「历史遗留 vs 有意隔离」是**推断**，未核。
2. **`SinaClient.get_trade_calendar()` 的 24h FileCache 在本次会话是否命中** —— 未实测；
   故「日历正常时 #2~#5 判对」是**基于代码路径的推断**，非今天的实测值。
3. **今天（09-25）调度器/daemon 实际走的是哪条分支** —— 未核（只读分片未查运行日志/状态文件）。
   ⚠ 若要下结论，应查 `logs/` 的 scheduler 日志里有无 `Trading calendar unavailable -> weekday fallback`。
4. **A 表在**其它**库里是否有同名非空表**（我只查了 `market_data.db`）—— 未全库扫描。
5. **`web_server._post_market_active` docstring 与实现不一致** 是否已被别处记录 —— 未核（未 grep 该符号的历史）。
6. **`orchestrator._is_trading_time` 的调用方是否总有上游日期闸** —— 我只核到 `scheduler`，
   `cli`/手动 `run-daily` 路径的上游闸未核。
7. **`backfill_block_trade_2016.py` 是否在 2024-03-27 之前被执行过** —— 未核（未查该脚本的历史运行日志）。
   ⇒ 这决定 §2 那条坏 SQL 是「从未爆过」还是「爆过但没人记」。若未爆，则无事；若爆过，应并入历史缺陷账。

---

## §7 我认为你（队长）判断错的地方

1. ⚠ **「`trading_calendar` 空表」与「交易日功能」不是同一件事 —— 命名撞车会误导普查结论。**
   你给我的三条背景全是关于 **A（表）**，但项目实际用的是 **B（`calendar.py`）**，
   而 B **不是空的、是假日感知的、今天判对**。若照 A 空表直接往下推，会得出「项目没有交易日历」的反向结论。
   ⇒ 建议后续所有分片引用时**显式区分 A/B**（同族教训：`work-style-id-space-collision`）。

2. ⚠ **「中秋休市 ⇒ 会误报/误采集」的因果链比预期弱。** 实测：B 类**判对**（`is_trading_day(09-25)=False`），
   #2/#3 在**日历正常**时也判对。**真正会误判的是「日历拉取失败 → weekday 兜底」这条条件路径**（§3 末尾），
   以及 **#6 的 6 处纯周几组件**。⇒ 「休市日误报」成立的是**特定组件 + 特定条件**，不是全体。

3. ⚠ **weekday 兜底应当报为「已知设计取舍」，不是新缺陷。** `docs/evidence-20260919-defect-guardian.md:59`
   已把 **#117(b)** 正式列在**「确认为『设计如此』」**之下，且 `scheduler.py:767` 的注释显示作者
   已意识到「节假日是错的」并主动防了缓存粘滞。⇒ 按四处核查 ① 的规矩（凡写「有意」⇒ 设计如此，⛔ 不报缺陷），
   这一条**不应进缺陷清单**；若要动它，正确的姿势是「统一到 B 类」的**改进**，而非「修复缺陷」。

4. ⚠ **`backfill_block_trade_2016.py:48` 的坏 SQL（`cal_date`/`is_open` 列不存在）是真的坏了，
   但它是死代码**（入口 `len(days)>2000` 实测恒真 ⇒ 永不执行）。
   ⇒ 请不要把它报成「线上会崩」；它是「隐患被默认值挡着」（lesson [20]）。
   ⚠ **并且它的方向是「向后关门」，不是「将来到期」**（我第一版此处判反，已订正）：
   窗口随 `today` **单调增长**，2024-03-27 越过 2000 后**永不回落**
   ⇒ 只有 `today < 2024-03-27` 的历史运行可达。
   ⇒ 建议登记项应是「**清理死 SQL**」，**不是**「设一个 2028 年的到期提醒」——
   我差点把一个已经永久关闭的口子，写成一个将来会爆的炸弹（正是 lesson [05] 单向断言的反面样本）。
