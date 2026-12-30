#!/usr/bin/env python
"""Database optimization script — indexes + ANALYZE（⛔ **不再做 VACUUM**）。

Run weekly via Windows Task Scheduler or cron:
    python scripts/optimize_db.py            # ⭐ **默认 dry-run**：只报告将要做什么
    python scripts/optimize_db.py --apply    # ⚠ 真的写库（只做 index + analyze）

## ⚠⚠ 默认是 dry-run（2026-09-26 用户裁决 `A-5e` 的 C）

⭐ 因为修好 cwd 依赖之后，本脚本会被**计划任务自动触发**（周日 02:00）——
⚠ 那一刻**没有人在旁边挑模式**。⇒ ⭐ **dry-run 必须是代码默认**，写库要显式 `--apply`。
⇒ ⭐ 这样即便 cwd 修好了，自动那次也只会**打一份报告**，而不会自己跑真写。

## ⛔ 为什么不再做 VACUUM（用户裁决 `A-5e` 的 B）

⭐ VACUUM **已经有一个能工作的 owner** —— `vacuum_db.py`（由 `backup_task.bat:106` 调），
它用**硬编码绝对路径**（不受本文件的 cwd 病影响）+ `busy_timeout=30000` + per-db 隔离，
2026-09-26 15:30 实测回收 309.2 MB / 776.8 MB。
⚠ 而 VACUUM 在这条路径上**无互斥**、**整文件重写 + 要独占锁** ⇒ 对有大活读者的库是最危险的一步。
⇒ ⭐ **重复 owner 才是 `#131` 的真问题** ⇒ 本文件退出 VACUUM，只做 index + analyze。

## ✅ per-db 隔离（账本 `#119`）

⚠ 一个库被锁住 ⇒ **只跳过它**，⛔ 不许中止整轮（原来的形态会让「一个库被锁」变成
「当周所有库都没做」，而 `market_data.db` 常年有活读者）。
"""

import sqlite3
import os
import sys
import time
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils.config_loader import get_data_dir


def _resolve_data_dir():
    """⭐ cwd 无关地解析 `data_dir`（账本 `#119`，2026-10-01）。

    ⚠ 旧行为：直接 `get_data_dir()` ⇒ 而 `get_config()` 的 `config_dir="config"` 是**相对路径**
    ⇒ cwd ≠ 仓库根时 config 加载不到 ⇒ 掉进兜底 ⇒ `get_db_paths()` 返回 **0 个库**。
    ⭐ 而活计划任务 `FinAgent-DB-Optimize` 的 **WorkingDirectory 是空的**（实读）
    ⇒ 它的 cwd = `C:\\Windows\\System32` ⇒ ⭐ **它每周都拿到 0 个库、然后静默退出。**

    ⇒ 本函数**临时切到仓库根**再取（`try/finally` 保证切回），⛔ 不改共享的 `config_loader`
    （⚠ 那会波及一大片脚本）；⚠ 全程**只读**：它不碰任何库、不写任何文件。
    """
    repo_root = Path(__file__).resolve().parent.parent
    old = os.getcwd()
    try:
        os.chdir(repo_root)
        return get_data_dir()
    finally:
        os.chdir(old)


def get_db_paths():
    """Discover all SQLite databases in the data directory.

    ⚠⚠ 2026-09-26（账本 `#119` / `A-5`）：**这个函数的返回值依赖 cwd。**

    ⭐ 实测（**调本函数本身**，⛔ 不是重写它的发现逻辑）：

        cwd = 仓库根          ⇒ get_data_dir() = <EXCLUDED_DATA_ROOT>        ⇒ 7 个库 ✅
        cwd = C:\\Windows\\Temp ⇒ get_data_dir() = ...\\finagent\\data     ⇒ 0 个库 ⚠
        cwd = <EXCLUDED_DATA_ROOT> ⇒ 同上                                  ⇒ 0 个库 ⚠

    ⇒ ⭐ **根因不在本函数的 glob**，在 `get_config()` 的 `config_dir="config"` 是**相对路径**
    （`src/utils/config_loader.py`）：cwd ≠ 仓库根 ⇒ config 找不到 ⇒ `get_data_dir()`
    的每一级都空 ⇒ 掉到兜底 `Path(__file__).parent.parent.parent / "data"`。

    ⚠ 而活计划任务 `\\FinAgent-DB-Optimize` 的 **WorkingDirectory 是空的**
    （⇒ 计划任务的 cwd = `C:\\Windows\\System32`）⇒ ⭐ **它每周都拿到 0 个库。**

    ⛔ **本条【不修】cwd 依赖**（≠ 忘了）：修好它 ⇒ 那个任务会**立刻**看见真的库列表，
    而对 `minute_bars.db`（**10192.96 MB** / 17,829,911 行，两个索引都缺）与
    `market_data.db`（**14793.18 MB**）做 **CREATE INDEX + ANALYZE + VACUUM**
    ⇒ ⚠ 而 VACUUM 在这条路径上**无互斥**（账本 `#131` **未修**，我已读源码复核）
    ⇒ ⭐ **修 cwd = arm 一次 ~25GB 的、无互斥的生产库写入** ⇒ 属 **L2**，等点名。
    """
    data_dir = _resolve_data_dir()
    db_dir = data_dir / "database"
    if not db_dir.exists():
        print(f"  [SKIP] Database directory not found: {db_dir}")
        return []

    # Primary databases (skip WAL/SHM files)
    dbs = []
    for f in sorted(db_dir.glob("*.db")):
        dbs.append(f)

    # Also check root data_dir for standalone DBs
    for f in sorted(data_dir.glob("*.db")):
        if f not in dbs:
            dbs.append(f)

    return dbs


# ⛔⛔ 2026-09-26（`A-5e` 前置①「修坏定义」）：本表删掉了 **3 条【永远建不出来】的定义**。
#
# ⚠ **判据不是「跑一遍看报不报错」，而是拿【真库的真 schema】校每一列** ——
#    ⭐ 实测方式：`PRAGMA table_info(<表>)` 取本表真列，再与定义的列比（⛔ 全只读）。
# ⚠ 三条的共同根因：**定义写的是【变量名 / 别的表的列名】，不是这张表的列**。
#
#   ① `("idx_minute_bars_code_date", "code, date")`  [表 minute_bars，17,829,911 行]
#      ⛔ 真列 = `code, timestamp, open, high, low, close, volume, amount` —— **无 `date`**。
#      ⭐ 而它的**意图**（按 code 取一段时间窗）**不需要新索引**：真库已有
#        `sqlite_autoindex_minute_bars_1`（UNIQUE 约束的自动索引，列 = code, timestamp），
#        ⭐ `EXPLAIN QUERY PLAN` 实测：`WHERE code=? AND timestamp BETWEEN ? AND ?`
#          ⇒ `SEARCH minute_bars USING INDEX sqlite_autoindex_minute_bars_1 (code=? AND timestamp>? AND timestamp<?)`
#        ⇒ ⭐ **查询早就在用它了**（⚠ 这正是「缺的是【名字】，不是【索引】」）。
#      ⚠ 副作用：本表有 `sqlite_autoindex_*` ⇒ 它**不会**被「已存在的索引名」那条判据看见。
#
#   ② `("idx_trades_symbol_date", "symbol, trade_date")`  [表 sim_trades，**342 行**]
#   ③ `("idx_orders_symbol_date", "symbol, trade_date")`  [表 sim_orders，**924 行**]
#      ⛔ 两张表都**没有 `trade_date` 列**：真库是 `executed_at` / `placed_at`。
#      ⭐ **根因可追**：`src/simulation/portfolio.py:423` 逐字
#        「#140 修(09-18): `executed_at` 的**日期部分**钉为 `trade_date`」
#        ⇒ ⭐ **`trade_date` 在那里是个【函数参数】，⛔ 不是任何表的列** ——
#          定义的作者把**变量名当了列名**。
#      ⭐ 而且就算改成真列也**不该建**：**342 / 924 行**的表，索引零收益（还要维护成本）。
#        ⚠ 这两个索引名**全仓只在本文件出现过**（已 grep 核实）⇒ 删掉无下游影响。
#        ⚠ 且 `sim_trades` 的**真实**查询形状是按 `portfolio_id` + `executed_at LIKE ...`
#          （`memory_auditor.py:117/279`、`compare_scan_change.py:55/84`、`portfolio.py:841`），
#          ⛔ 不是 `(symbol, trade_date)`。
#
# ⭐ 保留 `idx_trades_direction`（它是本表**唯一真缺**的）—— 但 ⚠ 342 行 ⇒ **建了也没收益**；
#    ⚠ 它仍在表里，所以 `--apply` 会去建它（见 `classify_index` 的 `missing` 分支）。
INDEXES = {
    "stock_daily": [
        ("idx_stock_daily_code_date", "code, date"),
    ],
    "minute_bars": [
        ("idx_minute_bars_code_time", "code, timestamp"),
        # ⛔ 已删 ("idx_minute_bars_code_date", "code, date") —— 理由见上方 ①
    ],
    "index_daily": [
        ("idx_index_daily_code_date", "code, date"),
    ],
    "sim_trades": [
        # ⛔ 已删 ("idx_trades_symbol_date", "symbol, trade_date") —— 理由见上方 ②
        ("idx_trades_direction", "direction"),
    ],
    "sim_daily_snapshots": [
        ("idx_snapshot_portfolio_date", "portfolio_id, date"),
    ],
    "daily_factor": [
        ("idx_daily_factor_trade_date", "trade_date"),
        ("idx_daily_factor_code", "symbol"),
    ],
    "stocks": [
        ("idx_stocks_code", "code"),
    ],
    "agent_memories": [
        ("idx_memories_date_category", "date, category"),
    ],
    "sim_orders": [
        # ⛔ 已删 ("idx_orders_symbol_date", "symbol, trade_date") —— 理由见上方 ③
    ],
    "sim_positions": [
        ("idx_positions_symbol", "symbol"),
    ],
    "fund_daily": [
        ("idx_fund_daily_code_date", "code, date"),
    ],
    "northbound_flow": [
        ("idx_northbound_flow_date", "date"),
    ],
    "strategy_signals": [
        ("idx_signals_date_strategy", "date, strategy_name"),
    ],
    "agent_decisions": [
        ("idx_decisions_date_session", "date, session_id"),
    ],
}


def table_facts(cur, table: str) -> tuple[list, dict]:
    """⭐ **只读**取一张表的两个事实：真列、以及【本表】已有哪些索引（名 → 列）。

    ⚠ 为什么要单独抽出来：本仓此前有**两处**各自判「索引在不在」——
    `plan_database`（按名比）与 `optimize_database`（靠 `CREATE INDEX` 抛不抛错）。
    ⭐ 两处判据不一致，正是「dry-run 报缺 ↔ apply 建不上」那处**报表与结果不一致**的成因。
    ⇒ ⭐ 现在**一个谓词、两处消费**（本仓规矩：写下的判据要枚举它该用在几处）。

    ⚠ **必须按表取索引**（`tbl_name=?`）：我第一版把全库的索引混在一起比，
    ⚠ 结果 `index_daily` 的一条定义**匹配到了 `stock_daily` 的索引**（假「已覆盖」）。
    ⭐ 索引的可用性**只在它自己那张表内**成立。
    """
    cols = [r[1] for r in cur.execute('PRAGMA table_info("%s")' % table)]
    idx: dict[str, list] = {}
    # 🚨 **必须先 materialize 再用**（`list(...)`）—— 2026-09-26 实伤：
    #   ⚠ 我第一版写的是 `for (n,) in cur.execute("SELECT ...")`，**却在循环体里又调
    #   `cur.execute('PRAGMA index_info(...)')`** ⇒ ⭐ **同一个 cursor 上的内层 execute
    #   会让外层迭代器失效** ⇒ 外层**静默少读**（⚠ 不报错、不抛异常，只是**提前/跳过**）
    #   ⇒ ⭐ 后果：本函数会**漏掉一部分已有的索引**，于是把「已有」误判成「缺」。
    #   ⚠ 实测形态：`idx_daily_factor_trade_date` 明明存在，却被报成「缺」。
    #   ⭐ 教训同族：**静默失败与正常不可区分** ⇒ 任何「边迭代边执行」的地方都要先落地成 list。
    names = [r[0] for r in cur.execute(
        "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name=?", (table,))]
    for n in names:
        try:
            # ⭐ `sqlite_autoindex_*`（UNIQUE/PK 的自动索引）也在 `sqlite_master` 里 ⇒ 会被收进来。
            #   ⚠ 它们**是能被查询规划器使用的真索引**（已用 EXPLAIN QUERY PLAN 实测过一条）。
            idx[n] = [r[2] for r in cur.execute('PRAGMA index_info("%s")' % n)]
        except sqlite3.Error:
            idx[n] = []
    return cols, idx


def classify_index(want: list, table_cols: list, table_indexes: dict,
                   idx_name: str) -> tuple[str, str, list]:
    """⭐ **唯一的判据**：这条 `INDEXES` 定义，在当前库里处于哪种状态。

    ⚠⚠ **返回四种，⛔ 不是「有 / 没有」两种** —— 这是本条修复的**全部要点**：

    | 状态 | 含义 | `--apply` 该做什么 |
    |---|---|---|
    | `invalid` | ⛔ 定义引用的列**本表不存在** ⇒ **永远建不出来** | ⛔ **跳过**，⭐ 但要让整轮**非零退出**（见下）|
    | `present` | ✅ 已有**同名**索引 | ⛔ 什么都不做 |
    | `covered` | ⚠ 本表已有**等价**索引（列完全相同）或**前缀覆盖**（本表某索引的列以它开头）| ⛔ 什么都不做（⚠ 建了是**重复**）|
    | `covered_constraint` | ⚠⚠ 覆盖它的那个索引是 **`sqlite_autoindex_*`**（UNIQUE/PK 约束**自动生成**的） | ⛔ 什么都不做，⭐ **但要标出它【可撤销】**（见下）|
    | `optional` | ⚠ 真缺、建得出来，但它在 `OPTIONAL_INDEX_NAMES` 里（**当前证据不足**）| ⛔ **不建**（⭐ 意图仍声明着，见该常量的说明）|
    | `missing` | 🔴 真缺，且**建得出来** | ⭐ **只有它会被建** |

    ## ⭐⭐ `covered_constraint` 为什么必须与 `covered` 分开（2026-09-26 补）

    ⚠ 这是 **DeepSeek 咨询第 (5) 条**指出、而**我原实现漏掉**的一个**假阳性**：
    它逐字说「**UNIQUE 约束的隐藏索引会随约束变更而消失，覆盖会假阳性**」。

    ⭐ 具体到本仓：`minute_bars`（**17,829,911 行**）的「已被覆盖」**完全依赖**
    `sqlite_autoindex_minute_bars_1` —— 而那个索引**是 UNIQUE 约束的副产物**，
    ⛔ 不是谁显式建的。⇒ ⭐ **约束一旦被撤（迁移、重建表、改 schema），它就消失**，
    而 `covered` 这个结论会**静默变成假的**，⚠ 且没有任何东西会提醒。

    ⇒ ⭐ 所以本函数**把两者分开报**：`covered`（有显式索引撑着）/ `covered_constraint`（靠约束撑着）。
    ⚠ 后者在报告里**必须写出那句话**，好让人知道「这条覆盖是可以没的」。

    Returns:
        `(status, covering_name, missing_cols)` —— `covering_name` 只在两种 `covered*` 时非空
        （⭐ 报告里要写出**是谁覆盖的**，好让人能复核，⛔ 不是只报一个「已覆盖」）。

    ## ⚠ **本判据的限度（照实）**

    `covered*` 是按**列集**（相等 / 前缀）判的。⚠ 它**不分析**：
    · 排序方向（`DESC`）· `WHERE` 部分索引 · 表达式索引 · `INCLUDE` 列 ·
    · `COLLATE` / 操作符类（opclass）· 列序对范围查询的取舍 · 索引是否 `UNIQUE`。
    ⇒ ⭐ 最终仲裁者是 **SQLite 查询规划器**（`EXPLAIN QUERY PLAN`），⛔ 不是本函数。
    本函数只负责「别去建一条**显然多余**或**根本建不出**的索引」，
    ⛔ **不负责**「证明某索引一定被用上」。
    """
    miss = [c for c in want if c not in table_cols]
    if miss:
        return "invalid", "", miss
    if idx_name in table_indexes:
        return "present", idx_name, []
    # ⭐ 覆盖者分两遍找：**先「显式索引」**（结论稳），**后「约束自动索引」**（结论脆）。
    #   ⚠ 顺序重要：若两者都在，报「显式撑着」才是**不脆弱**的那个答案。
    #   ⚠ 用 `sorted` 让结果**确定**（同列多条时不随插入顺序变）。
    def _cover_from(only_auto: bool) -> str | None:
        for _name, _cols in sorted(table_indexes.items()):
            if _name.startswith("sqlite_autoindex_") != only_auto:
                continue
            if _cols == want or want == _cols[:len(want)]:
                return _name
        return None

    _hit = _cover_from(only_auto=False)          # ① 显式索引
    if _hit:
        return "covered", _hit, []
    _hit = _cover_from(only_auto=True)           # ② 约束自动索引（⚠ 可随约束一起消失）
    if _hit:
        return "covered_constraint", _hit, []
    # ⭐ `optional`：声明了、但**当前证据不足**（⚠ 与 `missing` 的区别 = **该不该建**）
    if idx_name in OPTIONAL_INDEX_NAMES:
        return "optional", "", []
    return "missing", "", []


def optimize_database(db_path: Path, analyze_only: bool = False) -> dict:
    """Run full optimization on a single database. Returns stats dict.

    ⭐ `analyze_only=True`（2026-10-01，账本 `#119` 的「接通但降级」）：**⛔ 一个 DDL 都不执行**，
    只做 `ANALYZE` + `PRAGMA optimize`。

    ⚠⚠ 为什么需要这一档（⚠ 2026-10-01 外部顾问的裁定，我采纳并复核过）：
    `CREATE INDEX` 是 **DDL** —— 它**不能在 `busy_timeout` 之后重试到成功**，
    且它**要写磁盘**（本仓有「盘满打爆」的事故类目）。
    ⭐ 而 `ANALYZE` 只写 `sqlite_stat1`（元数据）⇒ **它是这一档里唯一低风险又有收益的动作**：
    它刷新优化器的统计，而**大表缺索引时查询计划正是最需要统计的那一侧**。
    ⇒ ⭐ 所以「让这个停了很久的任务**先真的做点有用的事**」与「别第一次就动 ~25 GB 的 DDL」
    两个目标，同时由这一档满足 ✓
    ⚠ 而**缺哪些索引不会因此消失** —— 本档仍**报出**那份计划（⛔ 不静默）。
    """
    stats = {"path": str(db_path), "size_before": 0, "size_after": 0, "indexes_created": 0}
    stats["analyze_only"] = bool(analyze_only)
    stats["size_before"] = db_path.stat().st_size if db_path.exists() else 0

    conn = sqlite3.connect(str(db_path))
    try:
        # ── 1. WAL mode ──
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA cache_size=-200000")  # ~200MB
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA foreign_keys=ON")

        if analyze_only:
            # ⭐ 只读地报出「本档**故意不建**的那些索引」⇒ 既降级、又不丢信息 ✓
            _plan = plan_database(db_path)
            stats["skipped_by_analyze_only"] = list(_plan.get("missing_indexes") or [])
            stats["missing_indexes_planned"] = len(stats["skipped_by_analyze_only"])
            stats["indexes_attempted"] = 0
            stats["indexes_created"] = 0
            stats["skipped_invalid"] = []
            stats["skipped_covered"] = []
            conn.execute("ANALYZE")
            conn.execute("PRAGMA optimize")
            conn.commit()
            stats["size_after"] = db_path.stat().st_size if db_path.exists() else 0
            return stats

        # ── 2. Create indexes ──
        # ⭐ 2026-09-26（`A-5e` 前置①）：**先判状态，再动手** —— 与 dry-run 共用同一个
        #   `classify_index`（⭐ 一个谓词、两处消费 ⇒ 报表与结果不可能再不一致）。
        #   ⚠ 旧写法对**每一条**定义都执行 `CREATE INDEX IF NOT EXISTS` 并把计数器 +1
        #     ⇒ ⭐ **它报的「checked/created: N」是个假数**：`IF NOT EXISTS` 什么都没做时也 +1。
        #   ⭐ 现在：① `invalid`（列不存在）**跳过**，⛔ 不再每周打一条 WARN；
        #           ② `covered` / `present` 跳过（⛔ 建了是重复索引，纯写成本）；
        #           ③ 只对 `missing` 动手，且事后**回读 `sqlite_master` 核实**真正建成几条。
        cur = conn.cursor()
        # Discover existing tables
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
        tables = [r[0] for r in cur.fetchall()]

        stats["skipped_invalid"] = []
        stats["skipped_covered"] = []
        stats["indexes_attempted"] = 0
        attempted = []
        for table in tables:
            idx_defs = INDEXES.get(table, [])
            if not idx_defs:
                continue
            tcols, tidx = table_facts(cur, table)
            for idx_name, columns in idx_defs:
                want = [c.strip() for c in columns.split(",")]
                status, cover, miss = classify_index(want, tcols, tidx, idx_name)
                if status == "invalid":
                    # ⛔ 定义引用的列本表没有 ⇒ 它**永远建不出来** ⇒ 跳过，且**出声**
                    #   （⚠ 出声是因为它是【定义坏了】，⛔ 不是「这个库少了一个索引」）
                    #   ⭐ 并且它会让整轮**非零退出**（`EXIT_INVALID_DEFS`，见 `main`）。
                    stats["skipped_invalid"].append("%s ON %s（本表缺列 %s）" % (idx_name, table, miss))
                    continue
                if status in ("covered", "covered_constraint"):
                    stats["skipped_covered"].append(
                        "%s（已由本表 %s 覆盖%s）"
                        % (idx_name, cover,
                           "；⚠⚠ 但它是 UNIQUE/PK 约束【自动生成】的索引 ⇒ 约束一撤它就消失"
                           if status == "covered_constraint" else ""))
                    continue
                if status == "optional":
                    stats.setdefault("skipped_optional", []).append(
                        "%s ON %s（声明了但当前证据不足 ⇒ ⛔ 不建）" % (idx_name, table))
                    continue
                if status == "present":
                    continue
                try:
                    cur.execute(f"CREATE INDEX IF NOT EXISTS {idx_name} ON {table} ({columns})")
                    attempted.append((table, idx_name))
                except sqlite3.OperationalError as e:
                    print(f"  [WARN] Index {idx_name} on {table}: {e}")

        # ⭐ 事后**回读**核实：只有**真的出现在 `sqlite_master` 里**的才算 created
        #   （⛔ 不是数「我调用了几次」，那正是旧写法报假数的成因）
        stats["indexes_attempted"] = len(attempted)
        if attempted:
            have_now = {r[0] for r in cur.execute(
                "SELECT name FROM sqlite_master WHERE type='index'")}
            stats["indexes_created"] = sum(1 for _t, n in attempted if n in have_now)
        else:
            stats["indexes_created"] = 0

        # ── 3. ANALYZE ──
        conn.execute("ANALYZE")

        # ── 4. PRAGMA optimize ──
        conn.execute("PRAGMA optimize")

        # ⛔⛔ ── 5. VACUUM —— **2026-09-26 删掉（用户裁决 `A-5e` 的 B）** ──
        #   ⭐ 理由（三条，都是一手实测）：
        #   ① **VACUUM 已经有一个【能工作的】owner** —— `vacuum_db.py`，由 `backup_task.bat:106`
        #      调用。它用**硬编码绝对路径**（⛔ 不依赖 cwd ⇒ 它不会被本文件的 cwd 病影响）、
        #      `busy_timeout=30000`、**per-db 隔离**；2026-09-26 15:30 那次实测回收
        #      `9720.8 MB (309.2 MB, 3%)` 与 `14100.8 MB (776.8 MB, 5%)` —— ⭐ **它是活着的那条**。
        #   ② **重复 owner 才是 `#131` 的真问题**，⛔ 不是「少了一个 owner」。
        #   ③ ⚠ 而 VACUUM 在这条路径上**没有互斥**（账本 `#131`），且它**整文件重写 + 要独占锁**
        #      ⇒ 对一个有活读者的 14.79 GB 库是**最危险的那一步**，而它**本来就有主**。
        #   ⇒ ⭐ **本文件以后只做 index + analyze**，把「回收空间」这件事留给唯一 owner。
        #   ⚠ 顺带：这也让本文件在修 cwd 之前就**先安全下来** —— 因为它的写面变小了。

        conn.commit()
    finally:
        conn.close()

    stats["size_after"] = db_path.stat().st_size if db_path.exists() else 0
    return stats


def plan_database(db_path: Path) -> dict:
    """⭐ **只读**计划：说清「`--apply` 会对这个库做什么」，⛔ **一个字节都不写**。

    ## 为什么必须【完全不复用】`optimize_database`

    ⚠ 用户 2026-09-26 的最终执行顺序是「**D：最后修 cwd，仍 dry-run**」⇒ ⭐ 而修完 cwd 之后，
    **周日 02:00 的自动触发不会有人在旁边按 dry-run** ⇒ ⭐ **dry-run 必须是【代码默认】**。
    ⇒ ⚠ 所以它**绝不能**复用 `optimize_database`：那个函数**第一句就是
    `PRAGMA journal_mode=WAL`** —— ⚠ **改 journal mode 会写库文件头**，
    后面还有 `CREATE INDEX` / `ANALYZE` / `PRAGMA optimize`，**全是写**。

    ⇒ ⭐ 本函数**只做只读的事**：① 用 **`mode=ro`** 打开；
    ② 读 `sqlite_master` / `PRAGMA table_info` 拿到**本表的真列与本表的索引**；
    ③ 用 `classify_index` 把每条 `INDEXES` 定义判成**四态之一**。
    ⛔ **不设任何 PRAGMA、⛔ 不建索引、⛔ 不 ANALYZE、⛔ 不 VACUUM、⛔ 不 commit。**

    ⚠ 若 `mode=ro` 打不开（库不存在 / 权限）⇒ ⭐ **如实返回 `error`**，⛔ 不静默当成「不用做」。

    ## ⭐⭐ 2026-09-26 订正：**四态**（`A-5e` 前置①）—— 原来是「两态」

    ⚠ 原实现逐字是「`if idx_name not in have`（**只比名字**）⇒ 算 missing」
    ⇒ ⭐ 于是**一条永远建不出来的坏定义，会被【永远】报成「缺」**
    ⇒ 那正是账本 `A108` 点名的 **「dry-run 报『缺』而 `--apply` 建不上 = 报表与结果不一致」**。

    ⭐ 现在拆成四个桶，⭐ 且 `--apply` 只对 `missing_indexes` 动手：

    | 键 | 含义 |
    |---|---|
    | `missing_indexes` | 🔴 **真缺且建得出来** ⇒ ⭐ **只有这些会被建** |
    | `invalid_indexes` | ⛔ 定义引用了**本表不存在的列** ⇒ **永远建不出来**（⚠ 是**定义**坏了，⛔ 不是这个库少东西）⭐ 且会让整轮**非零退出** |
    | `covered_indexes` | ⚠ 本表已有**等价**索引（列相同 / 前缀覆盖）⇒ 建了是**重复**（⭐ 靠约束自动索引撑着的会**另加说明**：那是可撤销的）|
    | `optional_indexes` | ⚠ 声明了、但**当前证据不足** ⇒ ⛔ 不建（⭐ 意图仍声明着，⛔ 没删）|
    | `defs_present` | ✅ 已有**同名**索引的定义条数 |
    | `present_indexes` | 库里已有的索引**总数**（⚠ 含 `sqlite_autoindex_*`，⛔ 不全是 `INDEXES` 的）|
    """
    out = {"path": str(db_path), "exists": db_path.exists(), "size_bytes": 0,
           "tables": 0, "missing_indexes": [], "invalid_indexes": [],
           "covered_indexes": [], "optional_indexes": [],
           "present_indexes": 0, "defs_present": 0, "error": None}
    if not out["exists"]:
        out["error"] = "文件不存在"
        return out
    out["size_bytes"] = db_path.stat().st_size
    try:
        conn = sqlite3.connect("file:%s?mode=ro" % str(db_path).replace("\\", "/"), uri=True)
    except sqlite3.Error as e:
        out["error"] = "打开失败(只读): %s" % e
        return out
    try:
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
        tables = [r[0] for r in cur.fetchall()]
        out["tables"] = len(tables)
        cur.execute("SELECT name FROM sqlite_master WHERE type='index'")
        out["present_indexes"] = len({r[0] for r in cur.fetchall()})
        for t in tables:
            idx_defs = INDEXES.get(t, [])
            if not idx_defs:
                continue
            tcols, tidx = table_facts(cur, t)
            for idx_name, columns in idx_defs:
                want = [c.strip() for c in columns.split(",")]
                status, cover, miss = classify_index(want, tcols, tidx, idx_name)
                if status == "missing":
                    out["missing_indexes"].append("%s ON %s (%s)" % (idx_name, t, columns))
                elif status == "optional":
                    out["optional_indexes"].append("%s ON %s (%s)" % (idx_name, t, columns))
                elif status == "invalid":
                    out["invalid_indexes"].append(
                        "%s ON %s (%s) —— 本表无列 %s" % (idx_name, t, columns, miss))
                elif status == "covered":
                    out["covered_indexes"].append("%s（已由本表 %s 覆盖）" % (idx_name, cover))
                elif status == "covered_constraint":
                    out["covered_indexes"].append(
                        "%s（已由本表 %s 覆盖 —— ⚠⚠ 那是 UNIQUE/PK 约束【自动生成】的索引，"
                        "约束一撤它就消失 ⇒ 这条「已覆盖」是可撤销的）" % (idx_name, cover))
                else:
                    out["defs_present"] += 1
    except sqlite3.Error as e:
        out["error"] = "读取失败(只读): %s" % e
    finally:
        conn.close()          # ⚠ 只读连接 ⇒ close 不产生写入
    return out


#: ⭐ 2026-09-26：**声明了、但当前【不建】**的索引。
#: ⚠⚠ 它与「删掉」**不是一回事** —— 意图**仍然留在 `INDEXES` 里**，只是暂时不建。
#:
#: ## 判据（来自 DeepSeek 咨询第 (2)(3)(4) 条，⭐ 我逐条判过后采纳）
#:
#: · **(2) 改还是删，由「意图是否仍成立」决定** —— ⛔ 「列不存在」不是删的唯一理由。
#:   ⭐ 这 4 条**意图都仍成立**（都是「按某维度查」的常见形状）⇒ ⛔ **不许删**。
#: · **(3) 「别为『一致』建死索引」**（原话）⇒ 在**还没有收益证据**之前不建。
#: · **(4) 「硬编码声明期望态 + schema 回读现实态」** ⇒ ⭐ 声明**保留在表里**，
#:   ⛔ 不静默消失（否则下一个人根本不知道曾经想过它）。
#:
#: ## ⚠ 为什么**不按行数**判（DeepSeek 第 (3) 条逐字：「**不由行数决定**」）
#:
#: 行数只是**弱代理**。真判据是**查询模式 / 约束 / 未来增长 / 维护成本**。
#: ⭐ 实测（2026-09-26）：这 4 张表当前 **0–342 行**，且**全仓 grep 找不到按这些列查的语句**
#:   ⇒ ⭐ **证据不足** ⇒ 标 `optional`。
#: ⚠ 而「今天没人按它查」**不等于**「明天没人查」—— ⭐ 这正是**不删**的理由。
#:
#: ## ⭐ 何时该把它移出本表（即「变成 `missing`、该建了」）
#:
#: ① 出现**按这些列查的实际语句**（`WHERE`/`ORDER BY` 用到它们）；或
#: ② 这些表**显著增长**到索引开始有意义的规模。
#: ⭐ 那时把它从这里删掉即可 ⇒ `classify_index` 会判它 `missing`，`--apply` 就会建它。
OPTIONAL_INDEX_NAMES = {
    "idx_signals_date_strategy",     # strategy_signals   35 行
    "idx_positions_symbol",          # sim_positions       0 行
    "idx_trades_direction",          # sim_trades        342 行
    "idx_decisions_date_session",    # agent_decisions     0 行
}

EXIT_OK = 0
#: ⭐ 发现阶段没拿到任何库 —— ⚠ **【不是】**「跑完了，没事」。
#: ⚠ 单独一个码，好让计划任务的历史里**区分**它和「真的崩了」。
EXIT_NO_DATABASES = 2
#: ⚠ 有库失败、但有库照做了 —— ⭐ **部分完成**必须与「全成」/「全败」可区分（本仓：部分状态要可见）。
EXIT_PARTIAL = 3
#: ⛔ **`INDEXES` 里有【变不出索引】的定义**（引用了本表不存在的列）。
#: ⭐ 2026-09-26 新增（DeepSeek 咨询第 (1) 条，⚠ 我采纳）——它逐字说
#:   「若定义表本身会腐化，四态只是把错误分类，`invalid` 应**硬失败到人**，
#:     ⛔ 而非成为正常状态」。
#: ⭐ 理由（我的判断 + 它的一致）：**坏定义是【代码缺陷】，⛔ 不是数据状态**
#:   ⇒ 它**每周都会重现**、且**永远不会自愈** ⇒ 若只打一行 WARN，
#:     ⛔ 它就成了一个**看起来正常工作**的稳定状态（⚠ 本仓最坏的一种）。
#: ⚠ **与 `EXIT_PARTIAL` 的优先级**：两者同时成立时**报本码**（4）——
#:   因为库失败可能是**偶发**（被锁住，下周就好），而坏定义是**确定性**的。
#:   ⚠ 两个原因都会**照常打印**，⛔ 信息不丢。
EXIT_INVALID_DEFS = 4


def explain_empty_discovery() -> str:
    """诊断「一个库都没发现」—— 把**根因**写进日志，⛔ 不只写现象。

    ⚠ 为什么需要它：活计划任务 `\\FinAgent-DB-Optimize` 每周日 02:00 跑，
    **cwd 不是仓库根** ⇒ 0 个库 ⇒ ⚠ 而 `main()` 原来 `return` ⇒ **退出码 0**
    ⇒ ⭐ **任务历史上是「成功」**（实测 `LastTaskResult = 0`，`LastRunTime = 09/20 02:00`）
    ⇒ ⭐ **一个每周报成功、实际什么都没做的任务**（本仓：静默失败与正常不可区分 = 最坏的一种）。

    ⚠ 本条**只让失败出声**，⛔ **不改 cwd 依赖、⛔ 不碰任何库**（理由见 `get_db_paths` 的 docstring）。
    """
    import os
    data_dir = get_data_dir()
    db_dir = data_dir / "database"
    lines = [
        "",
        "  " + "!" * 56,
        "  ⛔ 一个数据库都没发现 —— **这不是「没事」，是这个任务【没能看见】数据目录**。",
        "  " + "!" * 56,
        f"    cwd            : {os.getcwd()}",
        f"    get_data_dir() : {data_dir}",
        f"    data_dir/database 存在吗 : {db_dir.exists()}",
        "",
        "  ⚠ 已知成因（实测）：`get_config()` 的 config_dir 是【相对路径】",
        "     ⇒ cwd ≠ 仓库根时 config 加载不到 ⇒ get_data_dir() 掉到兜底",
        "     ⇒ 那个兜底目录里没有 database/ ⇒ 本函数返回 []。",
        "     ⚠ 活计划任务 FinAgent-DB-Optimize 的 WorkingDirectory 是【空的】",
        "     ⇒ 它的 cwd = C:\\Windows\\System32 ⇒ 每周都会走到这里。",
        "",
        "  ⭐ 修 cwd 依赖【尚未做，是有意的】：修好后本任务会立刻看见库列表 ——",
        "     ⚠ 但**它现在默认是 dry-run**（用户 2026-09-26 裁决 A-5e 的 C）：",
        "     自动触发那一次只会**打一份报告**，⛔ 不会写库。",
        "     ⭐ 而它也已经**不再做 VACUUM**（裁决 A-5e 的 B）—— VACUUM 已有唯一 owner",
        "     vacuum_db.py（硬编码路径 + 30s timeout + per-db 隔离，实测能工作）",
        "     ⇒ 本文件只做 index + analyze ⇒ 真写要人工显式 --apply。",
    ]
    return "\n".join(lines)


def main() -> int:
    print("=" * 60)
    print("  FinAgent Database Optimization")
    print("=" * 60)

    import argparse
    ap = argparse.ArgumentParser(
        description="数据库优化（⚠ 默认 **dry-run**：只报告将要做什么，⛔ 一个字节都不写）")
    ap.add_argument("--apply", action="store_true",
                    help="⭐ **真的写库**（CREATE INDEX + ANALYZE）。⛔ 不加就是 dry-run。")
    ap.add_argument("--analyze-only", action="store_true",
                    help="⭐⭐ **降级档**：真写库但**⛔ 一个 DDL 都不执行**（只 ANALYZE + PRAGMA optimize）。"
                         "⚠ 它**要配 `--apply`**（单独给 = 只是 dry-run 的一个标注）。用途：让本任务"
                         "**先真的做点有用的事**，而第一次不碰 ~25 GB 的 CREATE INDEX。")
    args = ap.parse_args()
    dry = not args.apply
    analyze_only = bool(args.analyze_only)

    dbs = get_db_paths()
    if not dbs:
        print(explain_empty_discovery())
        # ⚠ 2026-09-26（`A-5`）：原来是裸 `return` ⇒ **退出码 0 = 任务历史里的「成功」**
        #   ⇒ ⭐ 一个每周报成功、实际什么都没做的任务。
        #   ⚠ 现在返回一个**单独的非零码** ⇒ 失败在计划任务历史里**可见**。
        return EXIT_NO_DATABASES

    print(f"\n  Found {len(dbs)} database(s):\n")
    for db in dbs:
        print(f"    • {db.name}  ({db.stat().st_size / (1024*1024):.1f} MB)")

    if dry:
        print()
        print("  " + "─" * 56)
        print("  ⚠⚠ **DRY-RUN（默认）—— 本次【未写任何库】。**")
        print("  ⭐ 会写库的模式要显式加 `--apply`。⛔ 这是有意的：修 cwd 之后本脚本会被")
        print("     计划任务【自动】触发，那一刻没有人在旁边挑模式。")
        print("  " + "─" * 56)
        print("\n  # 将要做什么（只读计划）：\n")
    else:
        if analyze_only:
            print(f"\n  ⭐ **--apply --analyze-only：真写库，但只做 ANALYZE + PRAGMA optimize**"
                  f"（⛔ 一个 DDL 都不执行 ⇒ ⛔ 不建索引）\n"
                  f"     ⚠ 理由：CREATE INDEX 是 DDL、要写磁盘、且不能在 busy_timeout 后重试；"
                  f"ANALYZE 只写 sqlite_stat1 ⇒ 本档是「先真的做点有用的事」与"
                  f"「第一次别碰 ~25 GB 的 DDL」两条的同时解 ✓\n")
        else:
            print(f"\n  ⚠ **--apply：真的要写库了**（只做 index + analyze，⛔ 不做 VACUUM）\n")

    total_before = 0
    total_after = 0
    total_indexes = 0
    missing = 0
    invalid_n = 0          # ⛔ 坏定义的条数（⚠ 与「缺」分开计 —— 这两个数意义不同）
    failed = []

    for db in dbs:
        # ⭐ per-db 隔离（账本 `#119`）：**一个库被锁住，⛔ 不许中止整轮**。
        #   ⚠ 原来这里是一句裸调用，而 `market_data.db` 常年有活读者 ⇒
        #      「一个库被锁 ⇒ 后面所有库当周完全没做」是可复现的形态。
        try:
            print(f"  [{db.name}]")
            t0 = time.time()
            if dry:
                plan = plan_database(db)
                total_before += plan["size_bytes"]
                total_after += plan["size_bytes"]
                missing += len(plan["missing_indexes"])
                if plan["error"]:
                    failed.append((db.name, plan["error"]))
                    print(f"    ⚠ 只读计划失败：{plan['error']}")
                else:
                    invalid_n += len(plan["invalid_indexes"])
                    print(f"    表 {plan['tables']} 个 · 库里索引 {plan['present_indexes']} 个"
                          f" · `INDEXES` 里已同名 {plan['defs_present']} 条")
                    if plan["missing_indexes"]:
                        print(f"    ⭐ 缺 {len(plan['missing_indexes'])} 个索引"
                              f"（⛔ 只有这些是 `--apply` 会建的）：")
                        for m in plan["missing_indexes"]:
                            print(f"        - {m}")
                    elif not plan["invalid_indexes"]:
                        print("    ✅ `INDEXES` 里定义的索引都已存在（或已被等价索引覆盖）")
                    if plan["covered_indexes"]:
                        print(f"    ⚠ {len(plan['covered_indexes'])} 条定义【本表已有等价索引】"
                              f" ⇒ ⛔ 不该建（建了是重复索引，纯写成本）：")
                        for m in plan["covered_indexes"]:
                            print(f"        ~ {m}")
                    if plan["optional_indexes"]:
                        print(f"    ⚠ {len(plan['optional_indexes'])} 条定义【声明了、但当前证据不足】"
                              f" ⇒ ⛔ **不建**（⭐ 意图仍留在 `INDEXES` 里，⛔ 没被删掉）：")
                        for m in plan["optional_indexes"]:
                            print(f"        · {m}")
                    if plan["invalid_indexes"]:
                        print(f"    ⛔⛔ {len(plan['invalid_indexes'])} 条定义【本身是坏的】"
                              f"（引用了本表不存在的列）⇒ **永远建不出来** ⇒ ⚠ 这是【定义】的问题，"
                              f"⛔ 不是这个库少了索引：")
                        for m in plan["invalid_indexes"]:
                            print(f"        !! {m}")
            else:
                stats = optimize_database(db, analyze_only=analyze_only)
                elapsed = time.time() - t0
                size_delta = stats["size_before"] - stats["size_after"]
                total_before += stats["size_before"]
                total_after += stats["size_after"]
                total_indexes += stats["indexes_created"]
                print(f"    Size: {stats['size_before']/(1024*1024):.1f} MB → "
                      f"{stats['size_after']/(1024*1024):.1f} MB "
                      f"({'-' if size_delta >= 0 else '+'}{abs(size_delta)/(1024*1024):.1f} MB)")
                print(f"    Indexes: 试图建 {stats.get('indexes_attempted', 0)} 个 · "
                      f"⭐ **真的建成 {stats['indexes_created']} 个**（事后回读 sqlite_master 核实的）")
                if stats.get("analyze_only"):
                    # ⭐ 降级档：把「本档故意没建的」报出来 ⇒ 降级 ⛔ 不等于丢信息 ✓
                    print(f"    ⭐ ANALYZE-ONLY 档：⛔ 未执行任何 DDL ⇒ 本轮【故意不建】"
                          f"{stats.get('missing_indexes_planned', 0)} 个索引")
                    for m in (stats.get("skipped_by_analyze_only") or [])[:10]:
                        print(f"        · {m}")
                    if stats.get("missing_indexes_planned", 0) > 10:
                        print(f"        …（共 {stats['missing_indexes_planned']} 条，此处只列 10 条）")
                if stats.get("skipped_covered"):
                    print(f"    ⚠ 跳过 {len(stats['skipped_covered'])} 条【本表已有等价索引】"
                          f" ⇒ ⛔ 建了是重复索引")
                if stats.get("skipped_invalid"):
                    for s in stats["skipped_invalid"]:
                        print(f"    ⛔ 跳过【坏定义】{s}")
                print(f"    Time: {elapsed:.1f}s")
            print()
        except Exception as e:
            # ⚠ 捕获**宽**异常：这一条的失败⛔ 不该拖垮后面那些库。
            failed.append((db.name, "%s: %s" % (type(e).__name__, e)))
            print(f"    ⛔ 本库失败（⛔ 不影响其它库）：{type(e).__name__}: {e}\n")

    # ── Summary ──
    total_delta = total_before - total_after
    print("  " + "-" * 56)
    if dry:
        print(f"  DRY-RUN 合计：{len(dbs)} 个库 · ⭐ 缺 {missing} 个索引 ·"
              f" ⛔ 坏定义 {invalid_n} 条 · ⛔ **未写任何库**")
    else:
        print(f"  TOTAL: {total_before/(1024*1024):.1f} MB → {total_after/(1024*1024):.1f} MB "
              f"({'-' if total_delta >= 0 else '+'}{abs(total_delta)/(1024*1024):.1f} MB)")
        print(f"  Indexes **真的建成**: {total_indexes} 条（事后回读 sqlite_master 核实的）")
    if failed:
        print(f"  ⚠ 有 {len(failed)} 个库失败（其余已照做）：")
        for n, why in failed:
            print(f"      - {n}: {why}")
    if dry and invalid_n:
        print()
        print("  " + "!" * 56)
        print(f"  ⛔⛔ **`INDEXES` 里有 {invalid_n} 条【变不出索引】的定义** —— 这是【代码缺陷】，")
        print("      ⛔ 不是「某个库少了一个索引」。⚠ 它每周都会重现、**永远不会自愈**。")
        print("      ⭐ 处置：把那些定义**改成真列**（若其意图仍成立）或**删掉**（若意图已不成立），")
        print("         ⛔ 别让它留在这里当一行 WARN。")
        print(f"      ⭐ 本轮的**退出码 = {EXIT_INVALID_DEFS}**（⛔ 不是 0）—— 就是为了让它无法被忽略。")
        print("  " + "!" * 56)
    print("=" * 60)
    print("  Optimization complete." if not dry else "  DRY-RUN complete（⛔ 未写任何库）。")
    # ⭐ 退出码优先级：坏定义(4) > 库失败(3) > 全成(0)。
    #   ⚠ 上游的 EXIT_NO_DATABASES(2) 在更早处就返回了，⛔ 不会走到这里。
    if invalid_n:
        return EXIT_INVALID_DEFS
    return EXIT_PARTIAL if failed else EXIT_OK


if __name__ == "__main__":
    # ⚠ 2026-09-26（`A-5`）：原来是裸 `main()` ⇒ **脚本总是退出 0**
    #   ⇒ ⭐ 「一个库都没发现」与「优化成功」在计划任务历史里长得**一模一样**。
    sys.exit(main())
