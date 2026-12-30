# 证据档 —— #96 读错表 + 4 项小件（修复工程师 / 2026-09-19）

**唯一产出**：本文件。**时刻**：2026-09-19 13:04 → 13:5x（每节各自标注实测时刻）。
**红线遵守**：未改交易路径（`paper_broker`/`trading_daemon`/`execution_*` 零改动）· 无 git 写 ·
无任何密钥输出 · 源码改动一律 `Edit` · **⑤ 未写库**（见 §5）。

**结论一句话**：① 选 **A（读 `stock_daily_qfq`）**；但要落到能跑，还连带修了**同一链上的另外 3 个缺陷**
（ORM Date 崩、`pandas` NaN 语义、预设静默失效）——**其中 ORM Date 那个让 `analyze screen` 五个预设
一个都跑不起来（不是"返回空"，是"直接崩"），交接单的前提需要更正**。

---

## 摘要表

| # | 项 | 结论 | 自证 |
|---|---|---|---|
| ① | `#96` 读错表 + `or 0` | 选 **A**（全市场筛选 ⇒ 读 `stock_daily_qfq`）；**B 被否决**（会把宇宙压到 50 只 = 0.96%，且换日期基准） | 坏样本 `=0` 只 / 好样本 `=536` 只 ✅ |
| ①附 | **新发现 3 个缺陷**（同一条链，不修则 ① 无法生效） | ORM `Date` 崩 / 缺值语义 / 预设静默失效 | 见 §1.4 |
| ② | A7/A8 文案 | 改 `🚧 **已授权未做**`；**未动 `DONE_MARKS`** | 未收口 **145 → 147**、活动挂起项 **6/13 → 8/13** ✅ |
| ③ | 哨兵是否升阻断闸 | **建议不升级**（判据 4 条，见 §3） | 实测 **0 FAIL**；且阻断风险在 `NODATA` |
| ④ | 是否新建 `work-style-*` | **建 1 条** `work-style-status-glyph-one-meaning`（其余 4 个候选 `grep` 后**均已被覆盖**，逐条列明）；计数 **30 → 31** + `--fix` 回填 3 处 | grep 记忆库原文 + `--fix` 自证（§4） |
| ⑤ | `#104` 回补 6.4 万行 | **可回补，但不是全部**：目标 63,942 中可回补候选 63,178，**经量纲+对账只剩 55,590（87.99% of 候选）可写**；**未写库** | dry-run 原文 + 量纲硬闸 rc=1（§5） |
| — | `pytest tests/ -q` | **518 passed / 0 failed**（其中**我的新文件 9 条**） | §6 |

---

## ① `#96` —— `analyze_commands.py` 读了一张故意没有估值的表

### 1.1 先判定位：它是「全市场筛选」还是「精选池分析」？

**四处查证（注释 / 配置 / 设计文档 / 记忆库）**：

| 处 | 证据 | 指向 |
|---|---|---|
| **注释** | `src/cli/analyze_commands.py:140` docstring：`"""Multi-factor stock screening."""` | 全市场 |
| **配置** | `src/cli/app.py:35` `analyze_app = typer.Typer(help="Analysis: technical indicators, regime, screening")` | 全市场 |
| **设计文档** | `docs/backlog-master-20260917.md:338`（D1′）：本项就写作「**筛选器**静默依赖它们（四个估值列）…**五个预设全部返回空**」 | 全市场 |
| **记忆库（已查）** | `finagent-factor-registry-sync` / `finagent-backlog-master` 均按「全市场筛选器」指称本命令；**未找到任何「精选池分析」的指称** | 全市场 |
| **代码自证** | `analyze_commands.py:149` 取宇宙用 `repo.get_all(exclude_st=…)`（**全母表**）；预设含 `small_cap`（20~200 亿）与 `momentum`，**都只在全市场上有意义** | 全市场 |

⇒ **定位 = 全市场筛选**。这不是拍脑袋，四处的指称一致。

### 1.2 判据 → 选 A（否 B、否 C）

**A：读 `stock_daily_qfq`（全量有值）** ← **采用**

1. **量纲已逐股对账（不是"看起来像"）** —— 2026-09-19 13:2x 用 `stocks` 的股数反算：

   ```
   000001: total_shares×close/1e4 = 22,704,924.3   vs  qfq.total_mv  = 22,704,924.294
   000001: float_shares×close/1e4 = 22,704,651.4   vs  qfq.circ_mv  = 22,704,651.45
   000001: volume/float_shares     = 0.004396      vs  qfq.turnover = 0.0044
   300750: float_shares×close/1e4 = 128,648,875.2  vs  qfq.circ_mv  = 128,648,874.37
   ```
   ⇒ `total_mv`/`circ_mv` = **万元**；`turnover` = **分数**（0.0044 = 0.44%）；`amount` = 元。
   ⇒ 与 `src/analysis/screening.py:64/72/87` 三处注释声明的量纲**逐字一致** ⇒ **A 不需要任何缩放**
   （撞 `finagent-unit-scale-hardgate`「改单位前先验」的验已做）。

2. **覆盖面**：`stock_daily_qfq` 2026-09-18 有 **6,879** 行，其中 **5,209** 行有 `total_mv`。
   另 **1,670** 行无值 —— 查前缀全是 **ETF**（`159xxx` 716 / `588xxx` 84 / `560xxx` 82 / `512xxx` 76 …）
   ⇒ **NULL 是正确语义（ETF 本来就没有市值），不是数据缺失**。

**B：JOIN `valuation_daily`（精选池，窄而准）** ← **否决**，三条硬判据：

1. **会把宇宙压掉 99%**：`valuation_daily` 实测 **50 只/日**（2026-09-19 13:04 查 `group by date`：
   09-17/16/15/14 各 50 行，09-11 51 行）；而本命令的宇宙是 `get_all()` 全母表。
   50 / 5,209 = **0.96%** ⇒ 与「Multi-factor **stock** screening」直接矛盾。
2. **日期基准会错位**：`valuation_daily` 最新只到 **09-17**，`stock_daily_qfq` 到 **09-18**
   （`repo.latest_qfq_date()` 实测）。两个日期基准混在一张 `df` 里 ⇒ 违反「比对值前先确认比的是同一个对象」。
3. **预设无意义**：`small_cap` 的 `max_market_cap=200亿` 与 `min_turnover=2.0` 在 50 只精选池上
   是**先选池再筛选**，等于把「筛选」退化成「在别人的结论里再挑」。

**C：分层（全量走 qfq、精选走 valuation_daily）** ← **否决**
`valuation_daily(50)` 是 `stock_daily_qfq(5,209)` 的**真子集且更旧** ⇒ 叠加只会引入第二个日期基准，
**不增加任何一行**。分层在这里没有对象（`work-style-tier-not-delete` 的「分层」是为「太长」设计的，
不是为「子集」设计的）。

### 1.3 `or 0` 一并处理 → 保留 NULL（判据）

**决定：事实层保留 `NaN`（不伪造）；打分层取中性 0.5。** 两层判据分开：

| 层 | 处理 | 判据 |
|---|---|---|
| **过滤层**（`min_market_cap`/`min_pe`/`max_pe`…） | NULL → `NaN` | `NaN >= x` 恒 False ⇒ **保守剔除**。⚠ `or 0` 会让 `pe_ttm=0` **通过** `min_pe=0`/`max_pe=100` 两道闸。 |
| **打分层**（`rank(pct=True)`） | `fillna(0.5)`（中性） | 打分是**启发式排序**，不是事实陈述。「未知」的诚实表达是「不偏不倚」。⚠ 若留 `NaN` ⇒ `score += NaN` ⇒ 整行 `composite_score` 变 NaN ⇒ `sort_values` 排最后 ⇒ **等价于静默剔除**；而 `momentum` 预设**根本没有 pe/pb 闸**，把「PE 未知」当负分是**引入了不存在的判据**。 |

`or 0` 的实际危害（实测可复现，见 §1.5 ②）：**亏损股 `pe_ttm` 为 NULL ⇒ 被写成 0 ⇒
`rank(ascending=True)` 最低 ⇒ 在价值维度上被当成「最便宜的盈利公司」**。

### 1.4 patch 清单（源码改动，全部 `Edit`）

| 文件 | 改动 |
|---|---|
| `src/data/storage/repositories.py` | 新增 `StockRepo.get_daily_qfq_by_date(d)`（`text()` 只读 SELECT，含单位/缺值语义 docstring）· 新增 `latest_qfq_date(on_or_before)`（回退到最近交易日）· 给 `get_daily_by_date` 加**警示 docstring**（**未删**，遵 `work-style-tier-not-delete`）· import 增 `text` |
| `src/cli/analyze_commands.py` | `analyze_screen` 改读 `stock_daily_qfq` · **8 处 `or 0` 全部去掉** · 打印「输入 N 行 / 有市值 N / 有 PE N」与**所用交易日** · 表格缺值打印 `—` 而非 `nan`/`0` |
| `src/analysis/screening.py` | 新增 `_rank_neutral()`（per `_compute_composite_score` 的 6 个 rank 分项统一 `fillna(0.5)`） |
| `src/data/storage/models.py` | 新增 `_loose_date_parse()` + `LooseDate(TypeDecorator)`；`Stock.list_date`/`delist_date` 改用 `LooseDate`（**见 §1.6「链上第 2 环」**） |

### 1.5 自证原文（`python scripts/_selfproof_fix96.py`，2026-09-19 13:3x）

```
==============================================================================
① 读错表 + `or 0` —— 坏样本必须返回空 / 好样本必须非空
==============================================================================
  坏样本  stock_daily + `or 0`  : 输入  5000 行  total_mv 非空  5000 / ==0  5000  ⇒ screen('value') = 0 只
  好样本  stock_daily_qfq       : 输入  6879 行  total_mv 非空  5209  ⇒ screen('value') = 536 只
  ✅ 坏样本断言 len==0             -> 成立（坏样本确实静默返回空）
  ✅ 好样本断言 len>0 (536)        -> 成立
  ✅ 守卫自证：`len>0` 这条断言喂给坏样本 -> AssertionError（会响）
==============================================================================
② `or 0` 的**具体危害**（人造 3 行，锁死「0 与 NaN 不同」这件事）
==============================================================================
  坏样本 `pe_ttm or 0`  ⇒ 命中 ['CCC', 'AAA', 'BBB']  （BBB 亏损股被当成 PE=0 的『最便宜盈利股』，且 composite 排第 3）
  好样本 保留 NaN        ⇒ 命中 ['CCC', 'AAA']  （BBB 被 min_pe=0 剔除）
  ✅ 坏样本纳入 BBB / 好样本剔除 BBB  -> 成立（`or 0` 的危害可复现）
==============================================================================
③ ORM `Date` 列遇到库里整数 `YYYYMMDD` —— 坏样本必须 TypeError
==============================================================================
  坏样本 `datetime.date.fromisoformat(20260820)` -> TypeError: fromisoformat: argument must be str   ← 这就是 `StockRepo.get_all()` 崩溃的那一句
  好样本 `_loose_date_parse`:
      20260820         -> datetime.date(2026, 8, 20)
      '20260820'       -> datetime.date(2026, 8, 20)
      '2026-08-20'     -> datetime.date(2026, 8, 20)
      datetime.date(2026, 8, 20) -> datetime.date(2026, 8, 20)
      None             -> None
      '垃圾'             -> None
  ✅ 两种形态都解析成 date（认不出的 -> None = 未知，不是伪造）
  ✅ 好样本 `StockRepo.get_all(exclude_st=True)` -> 6775 只（修复前是 TypeError）
==============================================================================
  ✅ PASS  ① 读错表 + or 0
  ✅ PASS  ② or 0 危害
  ✅ PASS  ③ ORM Date
==============================================================================
```

**注意坏样本那行的「输入 5000 行」**：`get_daily_by_date` 默认 `limit=5000`，而宇宙是 6,879
⇒ 旧路径**还截断了 1,891 行**。新方法**无 limit**。

### 1.6 ⚠ 链上另外 3 个缺陷（**不修则 ① 无法生效**，全部新发现）

#### 第 2 环：`stock_daily.date` 之外的 —— `stocks.list_date`/`delist_date` 两种存储形态 ⇒ **ORM 读全崩**

**前提更正**：交接单说「选股器**静默返回空**」。**实测不是** —— 它**直接崩**：

```
get_all CRASHES: TypeError fromisoformat: argument must be str
<Stock(code='000001', name='平安银行', market='SZ')>
get_by_code(159001) CRASHES: TypeError fromisoformat: argument must be str
```

**根因（已定位到值）**：`stocks.list_date`/`delist_date` 是 ORM `Date` 列，但库里**两种形态并存**：

```
typeof(list_date): [('null',None,1224), ('integer',20260820,523), ('text','2020-07-27',34), ...]
bad list_date (非 ISO 文本): 560 行    bad delist_date: 100 行
samples: ('158003', 20260820, 'integer'), ('159001', 20260820, 'integer'), ...
```

SQLAlchemy 的 SQLite `Date` 结果处理器是 `datetime.date.fromisoformat(value)`
⇒ 遇到 `int` 抛 `TypeError`。**影响面已穷举（不是抽样）**：对**全库所有表所有含 `date` 的列**
做 `typeof(col)='integer'` 扫描 ⇒ **只有 `stocks` 这两列**，别处没有。

**修法**：`LooseDate(TypeDecorator)`，**直接覆写 `result_processor`**。
⚠ 只覆写 `process_result_value` **不够** —— 方言的 `colspecs` 会把 `Date` 映成 `sqlite.DATE`，
`str_to_date` 会**先于**外层跑（实测 traceback：`type_api.py:2162 fixed_impl_processor` →
`processors.str_to_date`）；这一点是我踩了两次才定位到的，已写进注释。
写入侧**未覆写** `process_bind_param` ⇒ **写行为零变化**，DDL 仍生成 `DATE`（**无 schema 漂移**）。

#### 第 3 环：三个预设的**定义性过滤条件静默失效**（`exclude_st` 是空操作）

```
预设           声明但**不生效**的过滤条件（因列不在 df 里）
  momentum         生效 2/6  ·  静默失效: ['exclude_st', 'above_ma20', 'rsi_min']
  value            生效 5/7  ·  静默失效: ['exclude_st']
  oversold_bounce  生效 2/5  ·  静默失效: ['exclude_st', 'rsi_max']
  high_quality     生效 5/8  ·  静默失效: ['exclude_st', 'above_ma60']
  small_cap        生效 3/5  ·  静默失效: ['exclude_st']
```

`screen_stocks` 的 `screening.py:61` 判 `filters.get("exclude_st") and "is_st" in df.columns`，
而 `analyze_commands` 构造的 `df` **没有 `is_st` 列** ⇒ **`exclude_st` 恒为空操作**。
**并且 `stocks.is_st` 本身也从未被填过**：

```
is_st 取值分布: [(None, 901), (0, 6775)]          ← 只有 0/NULL，从来没有 1/2
名字里带 ST/退 的: 541 只                          ← 例 *ST美丽 is_st=0 / ST海王 is_st=0
```

**后果（实测泄漏到结果，不是"可能"）**：

```
value            命中  536 只 · 其中 ST/*ST   0 只
momentum         命中 1202 只 · 其中 ST/*ST   4 只 [('002217','ST合力泰'), ('300010','ST豆神'), ('688270','ST臻镭')]
small_cap        命中 1926 只 · 其中 ST/*ST  34 只
oversold_bounce  命中 3963 只 · 其中 ST/*ST  58 只
high_quality     命中  269 只 · 其中 ST/*ST   0 只
```

⇒ **`small_cap`/`oversold_bounce` 正在把 34/58 只 ST 股当作候选**，而这两个预设都写着
`"exclude_st": True`。`value`/`high_quality` 侥幸干净（PE 闸把 ST 顺手挡掉了）。
**未修**（见 §7 不执行项 #3）。

#### 第 4 环（**独立缺陷，非 #96**）：`_compute_composite_score` 的**注释与代码相反**

`screening.py` 原文注释：`# Value factors (lower is better → invert)`，代码却是
`df["pe_ttm"].rank(pct=True, ascending=True)` —— **没有 invert**。
可观测后果：`value` 预设返回的第 1 名 PE **19.2**（`max_pe` 上限是 20），也就是
**在 ≤20 的闸里专挑"最贵"的**；人造 3 行样本里 PE=40 的 `CCC` 排第 1。
`momentum` 的 `change_pct` 用 `ascending=True` 是**对的**（越高越好）⇒ 缺陷**只**在 `pe_ttm`/`pb`
两个 value 分项。**未修**（见 §7 不执行项 #4，需拍板）。

### 1.7 修完的实际输出（2026-09-19 13:31，五个预设全部可跑）

```
Stock Screener — value
（2026-09-19 非交易日或无数据 ⇒ 用最近交易日 2026-09-18）
输入 6879 行（2026-09-18）· 有市值 5209 · 有 PE 3635 · 缺值按 NaN 处理（不伪造成 0）
         Screener Results (value)  @2026-09-18
┌───┬────────┬──────────┬───────┬───────┬──────┬───────┐
│ # │ Code   │ Name     │ Close │  Chg% │   PE │ Score │
│ 1 │ 300014 │ 亿纬锂能 │ 51.56 │ 6.90% │ 19.2 │  0.81 │
│ 2 │ 301500 │ 飞南资源 │ 26.84 │ 2.64% │ 19.4 │  0.79 │
…
```

**「有 PE 3635 / 有市值 5209」= 69.8%** —— 这是**源的真实上限**，不是新缺陷
（`stock_daily_qfq` 的 `pe_ttm` 长年 ~56-78% 覆盖：2023 年 982,997/1,258,502、2026 年 686,184/1,218,078）。

---

## ② P1 · A7/A8「已授权 ≠ 已完成」

**patch**（`docs/backlog-master-20260917.md` 两行，**只改状态单元格**）：

| 行 | 改前 | 改后 |
|---|---|---|
| A7（:32） | `\| post_market 后 \| ✅ **已授权** \|` | `\| post_market 后 \| 🚧 **已授权未做** \|` |
| A8（:33） | `\| post_market 后 \| ✅ **已授权** \|` | `\| post_market 后 \| 🚧 **已授权未做** \|` |

顺带把两行**描述里**的 `✅ **已授权**` 降级为 `**已授权**`（去掉 `✅`）—— 理由：`✅` 是本档的
**完成**glyph（`DONE_MARKS` 首位），拿它标「授权」正是导致本项的 glyph 过载；
`✅ **测试已写并跑红**` 里的 `✅` **保留**（那句陈述的是「测试已写」这个真事实）。
**未动 `DONE_MARKS`**（语义裁决不归我）。

**前后计数（实测，`scripts/backlog_status.py`）**：

| 时刻 | 总计 | 未收口 | 【🚧 活动挂起项】 |
|---|---|---|---|
| 13:10:40（改前） | 235 项 | **145 项** | **6/13** |
| 13:11:00（改后） | 235 项 | **147 项** | **8/13** |

A7/A8 现在渲染为 `❗ A7 [🚧 已授权未做]` / `❗ A8 [🚧 已授权未做]`（改前是 `  ` 无惊叹号）。

**连带（`scripts/check_pending.py` 是 SessionStart 注入，必须报）**：该脚本自己的
`mark = "✅" if "✅" in it["status"]` 也读最后一格 ⇒ A7/A8 从 `✅` 变为 **`⏳`**（现在正确显示为待做）。
**退出码不变**：`check_pending.py --gate` 实测 **EXIT=0**（`gate()` 只对 `status` 含 `⏳` 的项查 PID，
`🚧` 不含 `⏳` ⇒ 不进闸）。

---

## ③ P3 · `freshness_sentinel` 是否升级成**阻断闸** → **建议不升级**

### 实测（2026-09-19 13:12，`python scripts/freshness_sentinel.py`）

```
🩺 数据新鲜度哨兵（只读）—— 市场时钟 = 2026-09-18（取自 stock_daily；已采集 400 个交易日）
  ✅ stock_daily / stock_daily_qfq / money_flow_daily / index_daily / block_trades /
     dragon_tiger / observation_auction / futures_daily            lag=0td
  ✅ observation_factor_pnl   max=2026-09-17  lag=1td               （容差 1）
  ✅ valuation_daily          max=2026-09-17  lag=1td               （容差 2）
  ℹ️  valuation_baostock_hist  max=2026-09-08  lag=8td  (无每日生产者 · 设计如此)
  ℹ️  valuation_baostock_daily max=2026-09-15  lag=3td  (无每日生产者 · 设计如此)
  ✅ itick_daily              max=2026-09-19  lag=-1日
✅ 全部**有生产者**的表都在容差内
EXIT=0
```

### ⚠ 先更正交接单的一个前提

交接单写「若升级成阻断，**它会每天阻断** ⇒ 先分清哪些滞后是设计」。**读码后不成立**：
哨兵**已经做了分层** —— `NO_PRODUCER`（`freshness_sentinel.py:66-71`）里那两张表走 **`INFO`**，
**不进 `fails`**（`:134 if sev == "FAIL"`）。所以「每天阻断」这个风险在现码上不存在。
（这是 `finagent-memory-auditor-false-positive` 的同型：**前提说错 ≠ 事实**。以代码为准。）

### 建议：**不升级**，四条判据

1. **收益 = 0**：当前 **0 张表 FAIL** ⇒ 升级不增加**任何**信号，只增加阻断面。
2. **真正的阻断风险在 `NODATA`，不在 `FAIL`**：`main()` 里 `if res["nodata"]: return 2`
   —— 「**读不到**」（DB 被锁、表被删、`observation_auction` 空）会 rc=2。
   把「读失败」变成 SessionStart 阻断 = 把「我读不到」升级成「**不许开工**」，
   而读失败**不等于数据坏**。这是升级要付的**实际**代价。
3. **升级前应先补一个口径盲区**（比升级更要紧）：市场时钟取自 `stock_daily` 自身
   （`CLOCK_TABLE/CLOCK_COL = "stock_daily","date"`），而 `stock_daily` 同时又是一条 RULES
   ⇒ **`stock_daily` 永远不可能 FAIL**（自己 vs 自己，lag 恒 0）；
   更糟的是**全局 post_market 停摆时，所有表的 lag 都跟着时钟一起动 ⇒ 没有任何表会 FAIL**。
   ⇒ **在「最该响」的那个场景里，这个哨兵是哑的。** 先修这个，再谈升级。
4. **升级的正确前置条件**（建议写进裁决页）：
   ① 时钟改为**独立来源**（如 `trading_calendar.is_trading_day` 的最近交易日）·
   ② 有**自动修复动作**可挂（否则阻断只教会所有人忽略它）· ③ 连续 N 个交易日 FAIL 才升级。
   三条都满足前，**保持只报告**。

**未擅自升级**（`check_pending.py:151-169` 的接线一字未动）。

---

## ④ P4 · 是否新建 `work-style-*` 记忆 → **建 1 条**（其余候选已被覆盖）

**问题（team-lead 13:5x 收窄后）**：我这 5 项里的教训，**有没有哪条是现有 30 条没覆盖的**？
**判据：先 `grep` 记忆库**（`grep -rl "<关键词>" ~/.claude/projects/*/memory/`），有覆盖 ⇒ 明说「已被 X 覆盖」。

### 先更正数字：计数**不是 29，也不是 30**

```
brief: 29  →  我 13:50 实测: 30（13:14 别路 agent 新建 done-marker-only-for-terminal-jobs）
            →  我 14:0x 建 1 条后: 31
```

### 逐条 `grep` 结果（**5 个候选，4 个已被覆盖**）

| 我的候选教训 | grep 命中 | 判定 |
|---|---|---|
| ① `or 0` 把「未知」伪装成数值（`pe_ttm=0` 会**通过** `min_pe=0`） | `finagent-backlog-master` **病根 #2**：「伪造值代替缺失值：`short_balance=0.0` / **`turnover=0.0`** / `pre_close=0.0` … → `is None` 守卫全失效。**应写 NULL**」 | **已被覆盖**（连 `turnover=0.0` 都在列） |
| ①′ 「依赖的列 100% NULL ⇒ 条件**恒 False** ⇒ 静默返回空」 | `finagent-audit-history:26-31` 有 **3 个同型实例**（`predict_daily 恒 None → 日线否决从未触发` / `is_limit_up 恒 False` / `breadth 恒 False`）；且 `finagent-silent-bug-sweep-20260828:90` 已记「**别停在『恒 False』表层归因**，要找到真正卡住那一个闸」 | **已被覆盖**（且 #96 本身也在 `finagent-backlog-master` 的 D1′） |
| ⑤ 「子项 > 父项 / 处理量被静默截断」（我的 dry-run 报 `1 / 61,969`、`64,650/63,942 = 104%`） | `work-style-coverage-by-count`：「宣称已覆盖前必须**数输入总量 vs 我处理量**」；`work-style-silent-drop-confident-total` 判据：「**比率异常先拆分子分母**」 | **已被覆盖** |
| ⑤ 「对照组自身有缺陷 ⇒ 会把对的一方报成错的」（`float_shares` 是当前快照，它的 PIT 缺陷全落在 `drift` 桶） | `finagent-memory-auditor-false-positive`：「**审计器/核对器自己量错 ≠ 被核对象错**」 | **已被覆盖** |
| ② 「**状态符号一符两义** ⇒ 任何按符号判定的消费者都会把『已授权』读成『已完成』」 | `grep -rl "glyph\|DONE_MARKS\|已授权"` → **全空**；`finagent-backlog-master` 三条病根（状态代时长 / 伪造值代缺失值 / 口径混用不标注）**均不含**；`work-style-done-marker-only-for-terminal-jobs` 是**日志完成标记的短路**（漏报），**对象/方向/判据都不同** | **未被覆盖 ⇒ 建** |

### 建的那一条

`~/.claude/projects/C--Users-<USER>/memory/work-style-status-glyph-one-meaning.md`
（`description` 以 `[状态符号一义]` 开头，依既有风格）。

**核心判据**（可执行，非感想）：状态列里的符号**只**表示该条的完成度；修饰性标记放描述列 ·
建状态机时先问「有没有别的程序会 grep 这个符号」· 发现过载后**动生产者（文案），不动消费者的语义表** ·
改完必须跑**所有**消费该符号的脚本并报前后计数 · 状态语义变更属行为变更，
SessionStart 闸要**实测退出码**。

**与 `done-marker-only-for-terminal-jobs` 的关系（已判不同，写进记忆里）**：
那条 = **漏报**（旧完成标记把「今天没跑」洗白）；本条 = **误报**（非完成被读成完成）。
共同根是「**符号被机器当判据读**」，但对象（日志标记 vs 文档状态单元格）、方向、判据都不同。
⇒ 与这份证据档的关系也在这：**人看 `✅ 已授权` 不会误解，机器会**。

### 连带（已执行并自证）

```
$ ls work-style-*.md | wc -l                → 31
$ python scripts/doc_consistency_check.py   → DOC_MISMATCH_FOUND（3 处：:16 / :115 / :629 声称 30）
$ python scripts/doc_consistency_check.py --fix
  [fix] lessons-taxonomy.md: 回填 3 处
  [自证] 回填 3 处后复扫 → 剩余不一致 **0** ✅
```

⚠ **「（当时）」历史行**：实测 `docs/lessons-taxonomy.md` 里 `grep -c "（当时）"` = **0**
（全文唯一一处「当时」是 line 523 的 git 隔离条目，**不是**被改的 3 行）
⇒ 该风险在本文件上**不存在**，我仍做了改前/改后 md5 比对（一致）。

⚠ 改完复跑 `pytest tests/ -q` → **518 passed**（13:58:21）⇒ `--fix` **没有**打坏任何测试
（`test_lessons_gate_r_rules` / `test_checklist_extractors` 未硬编码条数）。

---

## ⑤ `#104` 回补历史 6.4 万行 —— **可回补，但只有 87.99% 验得过；本次未写库**

### 5.1 源在哪：**同源同日的已记录值**，不是「用当前流通股本反推」

| 路线 | 覆盖 | 判据 |
|---|---|---|
| **A. `stock_daily_qfq.turnover` 同 (code,date)** | **63,178 / 63,942 = 98.81%** | 同系统、同日、**已记录**；无 look-ahead ⇒ **采用** |
| B. `stock_daily.volume / stocks.float_shares` | **56,187 / 64,043 = 87.7%** | 分母是**全部 zeros**（含 NULL），与 A 的 63,942 **不同分母** ⇒ 换算成同分母是 56,187/63,942 = 87.9%，**仍低于 A**。且 `float_shares` 是**当前快照** ⇒ 拿它算 13 天前的换手率是**隐性未来函数** ⇒ **否决** |
| C. 腾讯估值接口字段索引 38 = 换手率 | **当日快照，无历史** | 记忆 `finagent-data-sources:23` 已记 ⇒ **历史拿不到**，**排除** |

（B 的缺陷不是猜的：§5.4 的对照组里 `301575` 的比值在 **12 个日期上恒为 2.98~2.99**
—— 这正是「用今天的股本去除历史成交量」会产生的**恒定倍数**。）

### 5.2 只回补「确实是 0 且应有值」的行 —— 判定树（全表，实测 2026-09-19 13:56:09，耗时 5.3s）

```
turnover = 0（全表）                              64,043
  ├─ volume > 0（伪造：成交了却零换手）            63,942  ← 本次目标
  │    ├─ qfq 同日有**非零**真值                     63,178  (98.81%)  ⇒ **回补**
  │    └─ 不可回补                                      764
  │         ├─ 源**也是 0**（0→0 是**空操作**）          751
  │         └─ 源缺行 / NULL                              13
  └─ volume = 0（停牌；0 是**算术正确**的）            101  ⇒ **不动**
turnover IS NULL（本来就未知）                      597,608  ⇒ **不动**
```

⚠ **`q.turnover IS NOT NULL` 不够，必须 `> 0`**：源里还有 **751** 行 `turnover = 0.0`
（例 `000018 2019-11-25`）⇒ 用 `IS NOT NULL` 会得 **63,929**，把 751 行 0→0 的**空操作**
算成「可回补」，成绩虚高 1.2%，且「回补后 `turnover=0` 剩余」的自检会对不上。
判据：**「源有值」必须是「源有非零值」**。

**两条独立方法交叉验证一致**（`WHERE turnover=0` 全表扫 vs 逐行点查）：
13:14 的 SQL JOIN 口径得 **64,043 / 63,942 / 63,929(=IS NOT NULL) / 13 / 101 / 597,608**，
13:46 的点查口径得**同一组数**；13:56 收紧到 `> 0` 后得 **63,178 / 764(=751+13)**。✅

### 5.3 ★ 写库前的**量纲硬闸**：63,178 里只有 55,590 行对账通过

**为什么要**：`stock_daily_qfq.turnover` **量纲不纯**。全表最大值抽查发现
`600460 2024-08-01 turnover=7.56` 而 `volume/float_shares = 0.0756` —— **正好差 100 倍**
（该行按「百分数」存）；全表 `turnover > 1`（按分数即 >100%）有 **1,667** 行，几乎全是 ETF。
撞 `finagent-unit-scale-hardgate`：**搬数值前必须验量纲，且要验在「将被写入的那批行」上**。

**闸门输出（2026-09-19 13:56:17，rc=1）**：

```
量纲硬闸 —— 回补集合逐行对账 `volume / stocks.float_shares`
  回补集合 63,178 行
  frac        :  55,590  (87.99%)
  unit(10^k)  :       1  (0.00%)
  drift       :     350  (0.55%)
  unknown     :   7,237  (11.45%)
  ❌ **量纲混淆**样例 (code, date, qfq值, volume/float_shares, 比值):
      ('002927', '2026-09-09', 0.0033, 0.0349, 0.095)
  ⚠ `drift` 样例（**不是量纲问题**，是当前 float_shares 与当日不同）:
      ('301491','2026-08-03', 0.0375, 0.028,  1.34)
      ('301575','2026-08-03', 0.0346, 0.0116, 2.98)
      ('301575','2026-08-04', 0.0292, 0.0098, 2.99)
      ('301630','2026-08-03', 0.0567, 0.0727, 0.78)
  ⚠ drift 涉及 173 个 code，其中 41 个在 ≥3 个日期上**比值恒定**（⇒ 股本变动，非随机噪声）
  ⚠ 7,237 行**无 float_shares 可比**（多为 ETF） ⇒ 这批**只是没验**，不是验过了
  ❌ 1 行疑似量纲混淆 ⇒ **默认禁止写库**
```

**四类的性质（互不混淆）**：`frac` = 量纲对得上（可写）· `unit(10^k)` = 分数/百分数混淆（**禁写**）·
`drift` = 比值非 1 亦非 10 的幂（**当前 `float_shares` 与当日不同** ⇒ 这正是路线 B 的 PIT 缺陷，
同时也是 §5.4 错位行所在桶）· `unknown` = 无 `float_shares` 可比（**只是没验**）。
⇒ **真正的写库集合 = `frac` = 55,590 行（87.99%）**，而不是 63,178。

### 5.4 ★★ `drift` 里藏着一个**跨代码错位**（新缺陷，有复现）

对 `2026-09-09` 逐股打印 `stock_daily.volume` vs `stock_daily_qfq.volume`：

```
  code    sd.volume      qfq.volume      qfq.turnover   sd.volume/fs
  002909  148,845,933.0  148,845,933.0   0.3913         0.3913     ← 自洽
  002910   27,577,327.0  148,845,933.0   0.3913         0.1612     ← qfq 的 volume/turnover **等于上一只 002909 的**
  002911    4,898,812.0   27,577,327.0   0.1612         0.0039     ← 等于 002910 的
  002912    1,966,847.0    4,898,812.0   0.0039         0.0121     ← 等于 002911 的
  002913   22,366,651.0    1,966,847.0   0.0121         0.0732     ← 等于 002912 的
```

⇒ **`stock_daily_qfq` 在 2026-09-09 的 `002910` 起整块 (volume, turnover) 相对 code **错位一行**。**
这比「伪造的 0」更坏：0 至少是「未知」（写侧已改成 NULL），错位是**把别人的数值写成本股的**。

**⇒ 对回补的直接后果**：这类行**必须排除**。（闸门的 ±5% 对账正好把它们筛掉了 —— 落在 `drift`/`unit` 里。）

### 5.5 dry-run 里抓到的**我自己的两个错**（一并记录，说明 dry-run 的价值）

1. **子项大于父项**：第一版 `FILL_SQL` 漏了 `s.turnover = 0`（`_z` 同时装 0 与 NULL 两类行）
   ⇒ dry-run 报 `回补 64,650（**104.33% of 目标**）`。荒谬数立刻暴露谓词错，已修。
2. **静默少算**：外层 `for` 与内层点查**共用同一个 `sqlite3` 游标** ⇒ 外层迭代被重置，
   只跑出 1 行 ⇒ dry-run 报 `回补 1（0.00% of 目标）`（**不报错，只是悄悄少算**）。
   改成内外两个游标后正确。已把两条写进脚本注释。

### 5.6 方案 / 判据 / 回滚（**本次未执行写库**）

- **脚本**：`scripts/backfill_turnover_from_qfq.py`，`--dry-run` 是**默认**，
  写库需显式 `--apply`。
- **判据（写库前必须全部成立）**：
  ① `--unit-check` 无 `10^k` 量纲混淆（当前 **1 行** ⇒ 默认 rc=1 **拒绝写库**；
     确认为噪声后才可用 `--apply --drop-unit-exceptions`，**剔除是具名的**）；
  ② 只写 `ok`（`frac`）集合（当前 **55,590** 行 = 候选的 87.99%），**绝不覆盖已有真实值**
     （UPDATE 语句带 `AND turnover = 0`）；
  ③ `--since` 与 `--apply` **互斥**（拒绝半量写库）；④ 先快照后写。
- **回滚**：`--apply` 先把 `(code,date,旧值)` 落到
  `<EXCLUDED_DATA_ROOT>/backup/rollback_turnover_<ts>.tsv`，**再**在同一事务内 UPDATE；
  `--rollback <tsv>` 逐行恢复。**顺序不可颠倒**（先快照后写）。
- **影响面（必须先知道再决定）**：本表 `turnover` 是
  `hunter_strategy.build_activity_pool`（`src/agent/hunter_strategy.py:282-291`，`turnover > 1%`）
  的输入。回补后活跃池会从 **~94 只**向设计规模（注释写 6000+）恢复 ⇒ **这是行为变更**，
  不只是数据整洁。dry-run 实测：新值 >1% 的有 **48,333** 行。
- **⛔ 本次状态**：**未写库**（0 行写入）。理由：交接单**正文**明写「**先 dry-run 报告，不直接写**」，
  与标题的「写库 —— 已授权」冲突 ⇒ 取**更保守**的那条（不可逆动作，按「确认后再做」）。
  ⇒ **见 §8 待拍板 #1**。

---

## ⑥ 测试

```
$ pytest tests/ -q                                        → 518 passed in 64.73s   (13:5x)
$ pytest tests/ -q --ignore=tests/test_screen_data_source.py → 509 passed in 32.90s
$ pytest tests/ -q                                        → 518 passed in 42.21s   (13:58:21, taxonomy --fix 之后)
```

- **0 failed**。**对账闭合**：基线 **509**（= 交接单早期的 498 + `mairui-and-liveness` 的 11）
  \+ 本项新增 **9** = **518**。`doc_consistency_check.py` 独立报的 pytest 用例数也是 **518**，三方一致。
  （时刻必须带：计数随别的 agent 干活持续移动 —— 13:5x 之前我看到的基线还是 498。）
- **本项新增 9** 条（`tests/test_screen_data_source.py`，单独跑 `9 passed`）。
- 新测试的**自证**：`test_bad_path_all_zero_market_cap_returns_empty`（坏）与
  `test_good_path_with_real_market_cap_is_not_empty`（好）成对；
  `test_native_date_fromisoformat_is_the_known_bad_behavior` 直接对已知坏行为下断言。
- 依赖真库的用例全部 `skipif`（缺库不假红不假绿）。
- ⚠ **未碰** `src/agent/scheduler.py` / `src/web_server.py` / `scripts/check_pending.py`
  里 `mairui-and-liveness` 刚改过的部分（我只**读**过 `check_pending.py` 以确认退出码，零改动）。

---

## ⑦ 不执行项（明列 + 理由）

| # | 不执行的事 | 理由 |
|---|---|---|
| 1 | **不改 `DONE_MARKS`** | 交接单明确「那是语义裁决，不是你的活」；且它会影响**全部**章节的状态判定。 |
| 2 | **不升级 `freshness_sentinel` 为阻断闸** | §3 四条判据；且真风险在 `NODATA`(rc=2)，升级前应先修「时钟取自被检表」的盲区。 |
| 3 | **不修 `exclude_st` / `stocks.is_st` 未填** | 修法要么回填 541 只的 `is_st`（**数据源任务**，需选源 + 拍板），要么给 `df` 加 `is_st` 列（`get_all(exclude_st=True)` 用的是 `is_st == 0`，会**静默丢掉 901 行 is_st IS NULL** ⇒ 撞静默丢弃）。**需拍板。** |
| 4 | **不改 `pe_ttm`/`pb` 的 rank 方向** | 会改变排序语义（第 1 名从"最贵"变成"最便宜"），属**独立缺陷**、非 #96 授权范围。patch 已备好，一行：`rank(pct=True, ascending=False)`。**需拍板。** |
| 5 | **不改任何现有记忆的正文** | 只**新建**了 1 条（§4）；`work-style-silent-drop-confident-total` 等既有条目**一字未动**（交叉引用写在新建条目里，不改别人的文件）。 |
| 6 | **不写库**（⑤） | 交接单正文要求「先 dry-run 报告，不直接写」。 |
| 7 | **不动任何交易路径** | 红线。`paper_broker`/`trading_daemon`/`execution_*` 零改动。 |
| 8 | **未删 `get_daily_by_date` / `RESIDUAL_SQL`** | 遵 `work-style-tier-not-delete`：**削减的默认手段是分层不是移除** ⇒ 保留 + 加警示 docstring / 反例注释。 |
| 9 | **未处理 597,608 行 `turnover IS NULL`** | 它们是**本来就未知**（不同采集时代），不是伪造值 ⇒ 不在 #104「伪造的 0」范围内。 |

---

## ⑧ 待拍板

| # | 事项 | 我的建议 |
|---|---|---|
| **1** | ⑤ **是否写库**（55,590 行，= 候选 63,178 的 `frac` 桶） | 先跑一次 `--unit-check` 复核那 1 行 `unit` 例外，再 `--apply --drop-unit-exceptions`；**影响面是活跃池行为变更**（48,333 行新值 >1%），建议在**非盘中**做。 |
| **2** | `pe_ttm`/`pb` 的 rank 方向（§1.6 第 4 环） | 修（与代码自己的注释一致）；但会改变现有输出排序 ⇒ 需你点头。 |
| **3** | `exclude_st` / `stocks.is_st` 未填（§1.6 第 3 环） | 34/58 只 ST 混进 `small_cap`/`oversold_bounce` 结果。建议单独立项（要选 `is_st` 的来源）。 |
| **4** | `stock_daily_qfq` 的**跨代码错位**（§5.4）+ 量纲不纯（§1.6 第 4 环 100× 行） | 建议单独立项：这是**别的表**的数据完整性缺陷，影响面可能远超本次回补（任何读 qfq.turnover 的下游）。 |
| **5** | ~~是否要一条「判别式要双向成立」的记忆~~ | **已结**：`grep` 后判定**已被 `work-style-silent-drop-confident-total` 逐字覆盖** ⇒ 不建。改建的是另一条**未被覆盖**的（§4）· 若你判它冗余，删掉并跑 `--fix` 即回 30。 |

---

## 附：本次新增/修改的文件清单

**源码（4 个，全部 `Edit`）**
- `src/data/storage/repositories.py`（+`get_daily_qfq_by_date` / +`latest_qfq_date` / 警示 docstring / +`text` import）
- `src/cli/analyze_commands.py`（`analyze_screen` 换源 + 去 8 处 `or 0` + 打印口径 + 缺值渲染）
- `src/analysis/screening.py`（+`_rank_neutral`，6 处 rank 分项中性化）
- `src/data/storage/models.py`（+`_loose_date_parse` / +`LooseDate` / `Stock.list_date`·`delist_date` 换型）

**脚本（2 个，新增）**
- `scripts/_selfproof_fix96.py`（自证，可复跑）
- `scripts/backfill_turnover_from_qfq.py`（默认 dry-run；含 `--unit-check` 量纲硬闸与 `--rollback`）

**测试（1 个，新增 9 条）**
- `tests/test_screen_data_source.py`

**文档（3 个）**
- `docs/backlog-master-20260917.md`（A7/A8 状态文案）
- `docs/lessons-taxonomy.md`（**`--fix` 自动回填** 3 处 30 → 31，非手改）
- `docs/evidence-20260919-fix96-small.md`（本文件）

**记忆（1 个新建，仓库外）**
- `C:/Users/<USER>\.claude\projects\C--Users-<USER>\memory\work-style-status-glyph-one-meaning.md`
  + `MEMORY.md` 索引一行。既有记忆的正文**一字未动**。
