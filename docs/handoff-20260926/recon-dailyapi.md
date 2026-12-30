# recon-dailyapi — 核验 `#100` `get_daily_by_date(limit=5000) 静默截断市场`

只读取证。**未编辑任何仓内文件 / 未 git add·commit·checkout·stash / 未建 worktree / 未跑整套 pytest / 未跑任何写库脚本。**
DB 读数全部走我自开的 `file:...?mode=ro` 连接（`PRAGMA query_only` 已核 =0），**没跑仓内脚本**（`database.py:40` 把库路径硬编码，我不信任其副作用面）。

取证时刻的源文件指纹（⚠ 多会话共享工作树，读端可能撞上别人的写）：
`src/data/storage/repositories.py` bytes=20938 lines=534 sha8=**68ecbf88** mtime=2026-09-19 15:09:40
`scripts/_selfproof_fix96.py` bytes=7589 lines=179 sha8=**351197ce** mtime=2026-09-19 13:20:41

---

### #100
- **现状：仍在**（默认 `limit=5000` + 无 `ORDER BY` 原样未动；无运行时闸、无测试锁）。
  ⚠ 格的**第二半「用 `date.today()`」实测【已修】**：`src/cli/analyze_commands.py::analyze_screen` 改走
  `repo.latest_qfq_date(date.today())` + 回退日**打印出来**（注释逐字『原写死 `date.today()`』，`:219-221`），
  且取数改 `get_daily_qfq_by_date`（`:222`）。⇒ 与分片/账本 F 类的收窄口径一致。

- **docstring 原文（逐字，`repositories.py::get_daily_by_date` :97-104）**
```
        """⚠ **不要用它做估值/市值类筛选**（#96）。

        `stock_daily` 的 `pe_ttm`/`pb`/`total_mv`/`circ_mv` 四列**全表 100% 为 NULL**
        （2026-09-19 13:04 实测：11,580,600 行，`count(pe_ttm)=count(pb)=count(total_mv)=0`），
        且本方法默认 `limit=5000` 会**截断**掉 6,879 的宇宙。
        全市场有值的日线在 `stock_daily_qfq` ⇒ 用 `get_daily_qfq_by_date()`。
        （保留本方法：`stock_daily` 仍是其他域的合法来源；见 work-style-tier-not-delete。）
        """
```
  实现体（:105-110）：`select(StockDaily).where(StockDaily.date == d).limit(limit)` —— **无 `order_by`**。
  ⭐ **它自己声明的规矩**：①「不要用它做估值/市值类筛选」②「**保留**本方法」（tier-not-delete）；
  ⛔ 它**没有**声明「允许静默截断」——「不要用」是**散文式**劝告，不是机制。

  我复核了它 docstring 里两处可测量断言（一手）：
  `count(pe_ttm)=count(pb)=count(total_mv)=count(circ_mv)=0` 于 `stock_daily`=**0/0/0/0 成立**；
  行数现为 **11,608,890**（docstring 写 11,580,600 @09-19 13:04 ⇒ 自洽，之后长过）。
  ⚠ 「6,879 的宇宙」已**过期**：`stocks` 母表实测 **8,617**。

- **生产消费者：实际 0 个**（全仓**唯一**调用点是**自证脚本**，非生产）
  - 普查通路（不猜词）：Python `os.walk` **字节级**全仓扫，跳过 `logs/ .git/ __pycache__ node_modules .venv .mypy_cache .pytest_cache`；
    **扫 3,676 个文件（不限扩展名 ⇒ 覆盖 `.bat/.cmd/.ps1/.yaml/.json/.toml/.ipynb`）**，命中 22 个，
    其中 **非 docs 的只有 2 个**：定义处 + 下面这 1 个调用点。
  - 调用点：`scripts/_selfproof_fix96.py::_old_df_from_stock_daily`（:37）
    —— 其 docstring 逐字『**坏版本**：`analyze_commands.py` 修复前的两行 —— 读 `stock_daily` + `or 0`』
    ⇒ 它是 **#96 修复的阴性对照/已知坏样本**，用途就是**展示**该缺陷。**只读**（该文件内 `INSERT|UPDATE|DELETE|commit(` 全零命中）。
  - 补搜通路（防「代理量当锚点」）：
    ① `daily_by_date` 变体：仅 2 处（定义 + 同一调用点）；② 动态分派 `getattr(|eval(|f"get_daily|'get_daily` 全仓无命中；
    ③ 调度/批处理：`_selfproof_fix96` 字符串全仓仅命中该 `.py` 自身 + 两个**证据 .txt** + `.git/index` ⇒ **无 .bat/调度器引用**；
    ④ **DB 侧**：108 张表逐表逐 TEXT 列 `LIKE '%get_daily_by_date%'` ⇒ **NONE**（不存在「表里存方法名」的隐性通路）。
  - **复算分片的「仅 1 处」：✅ 成立**（调用点=1）。**与审计的「生产消费者=0」也 ✅ 成立**（调用点=1、生产=0）
    —— 两句不矛盾，差在**修饰语**：一个是「调用点」，一个是「生产」。⚠ 分片把这两句混着写，容易被下一轮读成「有 1 个生产消费者」。
  - 生产筛选链现走 `src/analysis/screening.py::screen_stocks(stock_data: pd.DataFrame, ...)`（**吃 DataFrame**，自己不碰 repo）
    ⇒ `analyze_screen` 取数已完全不经 `get_daily_by_date`。二者被切干净了。

- **可达性论证（截断条件，实测）**
  零生产消费者 ⇒ **今日生产危害 = 0**（不是「已修」，是「无受害点」）。但条件**不是珍稀形状**：
  `SELECT date, COUNT(*) FROM stock_daily GROUP BY date` ⇒ **>5000 行的交易日 = 1,002 / 2,608 天（38.4%）**；
  最近 5 日：09-24 **7,069** / 09-23 7,075 / 09-22 7,078 / 09-21 7,072 / 09-18 6,894。
  ⇒ 无 `limit` 参数调用时，`min(5000, n)`：09-24 **返回 5,000 / 丢 2,069（29.3%）**，09-18 丢 1,894。
  ⚠ 旧账本的「6,882 只/日、少 ~1,880」**已过期**（当时口径不同；我按**自己实测**写 7,069/2,069）。
  「非确定」的机制：**无 `ORDER BY`** ⇒ 丢的是**哪** 2,069 只由 SQLite 计划决定（同一库同一日通常稳定，**跨版本/加索引/换计划即变**）
  ⇒ 危险形状 = **同一次筛选在不同时刻给出不同宇宙**，且**两个结果都「看起来正常」**。

- **判 `later` 还是【未定义】？⇒ 两者都不是，应是【live `do_it`】**
  - 分片 `later` 的前提是「能力已具备、只是时机未到」。但它的 `first_step`（「先确认还有没有生产消费者」）是**查明**步骤，
    我**已执行完**：答案=**0**。⇒ 这条前置**已解除**，不再是「时机未到」。
  - 也**不是【未定义】**：判断该条所需的全部事实现已在手（消费者数、行数分布、docstring 自述规矩），**可以判**。
  - ⭐ **我推翻分片的核心推论**：分片由「零消费者 ⇒ 补运行时闸/测试锁**可能是空满足**」**不能推出**「所以该等」。
    它把「**没有生产调用点会受害**」偷换成「**写不出非空转的闸**」。**后者为假**：
    本仓自己的成语就在 `tests/test_limitup_ths_pagination_guard.py`（同型「半采静默落库」守卫，且其 docstring 明写
    『⚠ 今天尚未触发…这不是「没有缺陷」，是「还没触发」』）—— 库级不变式**不需要**生产调用点就能被锁。
  ⇒ 该条是**能力已具备 + 时机已到 + 风险仍是 logic** 的 **live 缺陷**，只差**一条能变红的判据**（见下）。

- **建议判据（含「未修时会不会也通过」）**
  判据必须**能把「返回集」与「上限」区分开**，⛔ 不能只测非空或确定性：
  > `requires_db` 测试：取一个 `stock_daily` 行数 **> 5000** 的日期 `D`，**不显式传 `limit`** 调
  > `get_daily_by_date(D)`，断言**完整性**（返回集 == 该日真实行集/行数），或断言**截断必须发声**
  > （返回 `len == limit` 时 warn/raise）。并配本仓成语 `test_guard_is_not_vacuous`
  > （测试内部把断言删掉重跑，必须看到「静默返回 5000 行」复现）。
  - **未修版本上会不会也通过？⇒ 会 RED（不会通过）**。我已用**实测行数**算过（纯算术，未连库写）：
    `2026-09-24: true_rows=7069  returned=5000  dropped=2069  assert returned==true_rows -> FAIL (RED)`；
    09-18 → 6,894/5,000 **RED**；09-15 → 6,882/5,000 **RED**。
  - ⚠ **点名两条会「假绿」的判据**（即未修时也通过 ⇒ 空满足）：
    (i)「调两次比对结果集是否一致」—— SQLite 同库计划稳定 ⇒ 尽管**存在**非确定性，它**仍绿**；
    (ii)「断言 `len(rows) > 0` 或 `limit` 参数存在」—— 5,000>0 ⇒ **恒真**。
    ⭐ 这两条正是「单向守卫」：挡住「空返回」，对「**被截断**」这一半**失明**。
  - 建议同时收 `ORDER BY`（确定性，且让「丢哪几只」可复现 ⇒ 可诊断），⚠ 但**注意**：加 `ORDER BY` **不等于**修了截断，
    它只是把「非确定」换成「确定地丢同样那 2,069 行」——两者**都要**。

- **同族口子（f）—— 修一类要全文复查**
  `src/data/storage/repositories.py` AST 普查（`FunctionDef` 带 limit 类形参 **或** 体内含 `.limit(`）：**共 10 个**，
  其中**体内含 `.limit(` 却无 `.order_by(` 的，恰好 1 个**：

  | 符号名 | 行 | 默认值 | 有 ORDER BY |
  |---|---|---|---|
  | `StockRepo.get_daily_by_date` | :96 | **`limit=5000`** | ❌ **无** ← 唯一口子 |
  | `get_latest_daily` | :87 | `.limit(1)` | ✅ |
  | `get_top_stocks` | :295 | `limit=10` | ✅ |
  | `get_recent`(:333) | :333 | `days=7, limit=100` | ✅ |
  | `search` | :363 | `limit=50` | ✅ |
  | `get_by_department` | :395 | `limit=50` | ✅ |
  | `get_recent`(:479) | :479 | `limit=50` | ✅ |
  | `get_by_category` | :487 | `limit=20` | ✅ |
  | `get_important` | :496 | `threshold=0.6, limit=100` | ✅ |
  | `get_latest_flow` | :287 | `.limit(1)` | ✅ |

  扩到**全 `src/`**（不限 `repositories.py`）同型普查：**仍是这 1 个**（`total: 1`）。
  ⚠ 附带（**非**同族，但同「截断」主题，供参考）：**替代品** `get_daily_qfq_by_date` **无 `limit`** ⇒ 不受影响；
  但它走 `text()` 裸 SQL，其列序即下游 dict 键序（源码 `:112-113` 已自带警示，勿重排）。

- **未核项**
  1. **本工作树之外**的消费方（另一 checkout / 运维手敲 REPL / 本机其他目录）**无法枚举** ⇒ 「生产消费者=0」的作用域**仅限本仓**。
  2. 未跑整套 pytest（按规矩）；因此「无测试锁」结论来自**符号级字节普查**（3,676 文件、零命中），
     ⛔ 我**没有**逐测试文件通读确认「有没有测试换个名字（如直接 `text()` 查 `stock_daily`）在侧面锁这件事」。
     已看到的反例：`tests/test_screen_data_source.py::test_stock_daily_valuation_columns_are_vestigial` 确实在锁
     「为什么不能读 `stock_daily`」，但它走**裸 `text()` SQL**（:120-123），**不经过** `get_daily_by_date` ⇒ **不算消费者、也不锁截断**。
  3. DB 侧扫描只查 `LIKE '%get_daily_by_date%'`；若存在**拼接**构造的方法名（如 `"get_daily"+"_by_date"` 存库），本通路查不到（文件级已查 `f"get_daily`/`'get_daily` ⇒ 无）。
  4. 未核 `.pyc`（`__pycache__/repositories.cpython-311.pyc` 也命中）与源是否同步 —— 与本条判据无关。
  5. `latest_qfq_date` / `get_daily_qfq_by_date` 的正确性**不在本次核验范围**（只确认生产链已切到它们）。

---

## 我推翻的处方或描述
1. ⭐ **推翻分片「判 `later`」的推论，不推翻其事实**：其事实（默认 5000、`.limit(limit)`、无 `ORDER BY`、docstring 自述、仅 1 处 grep）我逐条复核**全部成立**；
   但「零消费者 ⇒ 补闸可能是空满足 ⇒ 所以 later」是**非推理**——库级非空转判据存在，且我已证明它在未修源上**会红**（5000≠7069）。⇒ 该条应是 **live `do_it`**，不是 `later`，也不是【未定义】。
2. **推翻旧账本的数字口径**：`docs/backlog-master-20260917.md` 的「实际 6,882 只/日，少 ~1,880 只」**已过期**；
   我实测 09-24 为 **7,069 / 丢 2,069**，「>5000 的交易日占 38.4%」是本轮**新增**的可达性量。
   docstring 自己的「6,879 的宇宙」同样过期（`stocks` 母表 **8,617**）。
3. **修正一处易被误读的措辞**：分片写「本片 grep 仅 `scripts/_selfproof_fix96.py` 一处」——
   该处**不是**生产消费者，而是**阴性对照/已知坏样本**（其自身 docstring 逐字『**坏版本**』）。
   ⇒ 「1 处」与「生产 0 个」**都对**，但必须带修饰语（调用点 / 生产），否则下一轮会读成「有 1 个生产消费者」。
4. **补一条分片没提的风险方向**：残留的危险形状是「**不确定性地丢**」——没有 `ORDER BY` ⇒ 同一日不同时刻可给出**不同宇宙**且**两边都像正常**；
   ⇒ 只加 `ORDER BY` 只是「确定地丢」，**不构成修复**。
