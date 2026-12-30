# 情绪域整体覆盖审计（2026-09-20）

**作者**：`sentiment-coverage` 成员（纯只读；未改任何代码、未写任何库）
**视角**：team-lead 指派「情绪/涨停相关**全部**消费者」的整体覆盖审计（与 `limitup-gap-fill` 分工：它负责 100 天缺口本身的定案，本报告负责**消费端**）。
**方法**：`grep` 三位置（定义处/别名处/消费者处）+ 只读 `mode=ro` 查库 + 日志取证。所有数字均为本次实测，命令行可复现。

---

## 0. 先核现状（硬规矩）

三次 grep 结果：

| grep 位置 | 结果 |
|---|---|
| 总账正文 `docs/backlog-master-20260917.md` | 情绪相关**只**有接线类待办（A14 mairui 未生效、P0-3 情绪题材发动机、P1-7 观察表落后）。**无**覆盖审计条目 |
| `git log --oneline --all \| grep -i` | 命中 1 条：`46cb7c9 fix(data): ... mairui 涨停池接线 ...`。无覆盖审计 |
| 执行记录章节 | §25 是今日三片并行 agent 收口，**不含**情绪域审计 |

⚠ **但**我实测发现 `limitup_pool_ths.py` 的 docstring **已被今日 `cf35e50` 写入**了缺口定案（详见 §2）。该 commit 属 `limitup-gap-fill` 的产出，**已提交、工作区干净**。⇒ 本报告**不重复**其根因/台账结论，只做消费端审计。

⇒ **现状判定**：本次审计在「100 天缺口的消费端影响 + 情绪域整体覆盖」这一点上**尚无前序工作**；但「缺口根因/是否可回补」**已由 `cf35e50` 定案**，我不重做。

---

## 1. 缺口事实（实测，含对 team-lead 数字的细化）

以 `stock_daily(close>0)` 为交易日历（2604 天，2016-01-04..2026-09-18）：

| 口径 | 天数 |
|---|---|
| THS 缺失总数（≥2020-01-01） | **219** = 119（源起始边界前，2020-01-02..07-02）+ **100**（2020-07-03 后真缺口） |
| 100 天分年 | 2022: **4** · 2023: **49** · 2024: **47** |
| **两源都缺** | **0** ✔（team-lead 数字复核通过） |
| mairui 自身缺失 | **14** 天，`2025-05-23..2025-06-12` **连续一整块** |

**两种失败模式不同源**（新发现）：
- **THS 缺口 = 间歇性**：44 个连续段，其中 **22 个是孤立单日**，最长段仅 9 天（2023-12-06..12-18、2024-03-15..03-27）。
- **mairui 缺口 = 单次连续停摆**：14 天无间断，且该 14 天 THS 涨停数 41~106（正常热度）⇒ **与热度无关**，是进程/配额中断，与 THS 的机制**不是一回事**。

⇒ **「两源都缺=0」是巧合而非设计**：两者失败时段恰好不相交。如果某天两种情况同时发生，就是**真空洞且无兜底**。这一点**目前没有任何守卫**。

---

## 2. 缺口不是随机的（本次核心量化）

### 2.1 热度分档 —— 单调剂量反应

在 THS 失败时代（2023-07..2024-05，202 个交易日）内，用 **mairui 涨停家数**（覆盖全部 100 天，可作无偏尺子）分热度三档：

| 热度档 | covered | missing | **缺失率** |
|---|---|---|---|
| 低（<33 家） | 49 | 16 | **24.6%** |
| 中（33–48） | 36 | 30 | **45.5%** |
| **高（≥48）** | 21 | 50 | **70.4%** |

⇒ **单调上升，三档剂量反应**。这是限频/阈值型失败的典型形状（页数越多越容易触发 5003），**不是缺失随机**。

全样本天真对照会掩盖它（Welch t=+0.15，差异 +1.4%）；**必须同代内对照**才看得见（+24.8 家）。

⚠ 反例记录：我曾假设「写入日期=前天」（off-by-one），用 `MAX(ths)@写入时刻` 复核后**被证伪**（详见 §4.1）。教训按 [[work-style-instrument-calibration-first]] 记录。

### 2.2 极端尾部被系统性削掉

| 阈值 | THS 保留 | mairui 显示 | **缺失** |
|---|---|---|---|
| >150 家 | 20 天 | 28 天 | **8（29%）** |
| >200 家 | 6 天 | 9 天 | 3（33%） |
| >300 家 | 2 天 | 3 天 | 1（33%） |

- THS 保留样本的 **max = 716**（2024-10-08）；mairui 的 **max = 778**。
- **全样本第 3 热的一天 `2024-02-08`（505 家）在 THS 里完全不存在**；`2024-02-06`（144）、`2024-02-19`（240）同样缺失。

⇒ 任何 **「涨停数超过 N 家时…」的阈值/极值结论**，在 THS 上的**有效上界是保留样本的 max**，且 >150 家这天数缺 29%。**这类结论目前缺失了约三分之一的极端样本。**

### 2.3 跨源水平不一致（对「用 mairui 填缺口」的硬约束）

1396 个共同交易日：

| 口径 | 值 |
|---|---|
| 完全相等 | **459/1396 = 32.9%** |
| 相对差 >10% | **224/1396 = 16.0%** |
| **2020-07..2022-12** | 均值 **−7.1%**、中位 −5.6%（mairui 系统性偏低） |
| 2023-01..2024-12 | 均值 +1.3%、中位 0.0% |
| 2025-01.. | 均值 +0.9%、中位 0.0% |

⇒ **两源不是同一把尺子**。100 天缺口里 **96 天落在 2023-07..2024-04（偏置仅 +1.3%，可接受）**，只有 **4 天在 2022**（那一段偏置 −7.1%）。⇒ 填充前**必须分年标定常数**，否则会把一个 −7% 的水平跳变接进序列。

字段级等价性（我实测，与 `cf35e50` docstring 结论一致）：

| THS 字段 | 在那 100 天上 mairui 等价物 | 填充率 |
|---|---|---|
| `limit_up_time` | `fbt` | **100%** |
| `seal_money` | `zj`（同日中位比 0.973 ⇒ 同单位） | **100%** |
| `continue_day_cnt` | `lbc` | **100%** |
| `limit_up_reason` | **无** | — |
| `is_st` / `is_new` | **无** | — |

⚠ 附带发现：`limitup_pool_mairui.fbt` **存在两种格式** —— 2020..2024 为 `HH:MM:SS`，2025 下半年起为 `HHMMSS`（`{'HH:MM:SS': 80943, 'HHMMSS': 19407}`，2026 年全为 `HHMMSS`）。100 个缺口日**恰好全在 `HH:MM:SS` 区间**，解析时按 `HH:MM:SS` 处理即可；但任何直接 `substr` 的代码会在 2025+ 静默错位。

---

## 3. 消费者枚举（带路径:行号）

### A. 写者（数据层）

| 路径:行 | 表 | 对缺口的暴露 |
|---|---|---|
| `src/data/market/limitup_pool_ths.py:210,361` | `limitup_pool_ths` | 缺口来源；5003 落台账不重试（`cf35e50`） |
| `src/data/market/limitup_pool_mairui.py` | `limitup_pool_mairui` | 唯一可填源；自身有 14 天连续停摆 |
| `src/data/market/limitup_pool.py:95,301` | `limitup_pool_daily` | 东财，**仅 20 天**（2026-08-24..09-18） |
| `backfill_limitup_5min.py:81` | `limitup_seal` | 253 天（2025-08-14..2026-08-28），**0 缺口** ✓ |
| `src/data/pipeline.py:595-608` | 调 THS `collect` | 每日落当日 |
| `src/web_server.py:1935-1945` | `observation_sentiment/seal_quality/daban_opportunity` | **本节核心缺陷，见 §4** |

### B. 分析层

| 路径:行 | 函数 | 数据源 | 受 100 天缺口影响？ |
|---|---|---|---|
| `short_term_sentiment.py:70` | `get_limit_up_pool` | **stock_daily** | **否** |
| `:81` | `get_consecutive_boards` | **stock_daily** | **否** |
| `:102` / `:115` | `get_money_effect` / `get_promotion_rate` | **stock_daily** | **否** |
| `:126` | `get_sentiment_cycle` | **stock_daily** | **否** |
| `:175` | `sentiment_temperature` | stock_daily（经 cycle） | **否** |
| `:292` | `seal_quality` | **limitup_pool_ths** | **是**（显式历史日 → 静默 `{}`） |
| `:437` | `daban_opportunity` | **limitup_pool_ths** | **是**（同上） |
| `src/analysis/limit_up.py` | `limit_pct`/`is_limit_up`/`get_prev_day_limitup_set` | stock_daily | 否 |
| `src/analysis/sentiment.py` | `compute_sentiment_from_db` | 见 §5 待核 | 否 |

**关键结构性事实**：`short_term_sentiment.py` 文件头 docstring（第 3-5 行）明确写「涨停池 / 连板梯队 / 赚钱效应 / 晋级率 / 情绪周期，**全部用 stock_daily 的 close 日间变化纯计算**」。⇒ **情绪周期的四个分量与 `limitup_pool_ths` 无关**，只有「封板质量/打板机会」两个观察层函数依赖 THS。

### C. 交易/执行路径

| 路径:行 | 用法 | 受缺口影响？ |
|---|---|---|
| `src/agent/trading_daemon.py:114` + `:3131` | `get_sentiment_cycle` → 冰点期 BUY 过滤 | **否**（stock_daily）／但**有 fail-open 缺陷，见 §5** |
| `src/agent/t3_band.py:48` + `:55` | T+3 选股情绪过滤 | **否**（同上）；`:55 except Exception: pass` = 静默 |
| `src/replay/driver.py:75` | `_inject_sentiment_cycle`（防未来函数） | **否** |
| `src/agent/trading_daemon.py:1174` | `get_prev_day_limitup_set` | 否 |
| `src/agent/orchestrator.py:763` | `compute_sentiment_from_db` | 否 |

### D. 研究与观察层

| 路径:行 | 用法 | 受缺口影响？ |
|---|---|---|
| `src/agent/factor_researcher.py:409,421,433` | `sentiment_temperature` / `seal_quality` / `daban_opportunity` 无参调用 | **否（前瞻）/ 是（回溯）** |
| `backfill_sentiment_observation.py:46` | 回补 `observation_sentiment` | **否**（走 stock_daily） |
| `_probe_daban_opportunity.py:8,15,50` | 探针，写 `observation_daban_opportunity` | 是 |
| `scripts/longrun_sentinel.py:85` | `mairui_ztgc` 停更哨兵 | 否（哨兵） |

### E. 回测脚本（结论层）—— **分段纪律不一致**

| 脚本 | 数据源 | 规避污染段？ |
|---|---|---|
| `_backtest_seal_time.py:12` | THS + qfq | **✅ 显式**：「分年 + **规避 2023-07~2024-04 THS 污染段(系统性缺口)**」 |
| `_backtest_seal_sentiment.py:49` | THS | **✅** `seg` 变量按同窗口切分 |
| `_retest_seal_time.py:24` | **THS 全表**（`SELECT ... FROM limitup_pool_ths` 无日期过滤） | ❌ 无 |
| `_check_seal_monotonic.py:10` | THS 全表 | ❌ 无 |
| `_probe_daban_causality/strategy/portfolio.py` | THS | ❌ 无 |
| `probe_seal_time.py:44` / `_spike_board_height.py:41` | **limitup_seal**（0 缺口） | 不需要 ✓ |

⇒ **前序分析者已独立命名了同一个窗口**（「2023-07~2024-04 污染段」），与我 §2.1 的实测窗口**一致**。这构成对我「缺口非随机」结论的**独立佐证**。

⚠ 但 `_retest_seal_time.py` —— 即 `finagent-seal-time-backtest` 里 **t=-15.93 多因素边际**的**定案脚本** —— **没有**分段。见 §6 的量化。

---

## 4. **真正的活跃缺陷不在那 100 天**：观察层静默失真

team-lead 提示「`try/except: pass` 包住的缺数据 = 静默失真」。**实测坐实，且是每日都在发生的。**

### 4.1 缺陷 A：写入日期取自 `MAX(源表)` 而非「今天」

`seal_quality()` / `daban_opportunity()` 的无参路径取 `_latest_limitup_date() = MAX(trade_date) FROM limitup_pool_ths`（`:281-289`）。docstring（`:282`）明说这是**有意设计**：「涨停池自己的边界, 不依赖 stock_daily」。

**但该设计与 18:30 调度器交互后产生静默错日**：

| 写入时刻 | 写入日期 | 当时 `MAX(ths)` | 判定 |
|---|---|---|---|
| 2026-09-13T23:36:55 | 2026-09-11 | 2026-09-11 | OK |
| **2026-09-15T18:31:32** | **2026-09-14** | 2026-09-14 | OK（数据对，但**晚了整整一天**） |
| 2026-09-17T18:33:36 | 2026-09-17 | 2026-09-17 | OK |
| 2026-09-18T18:31:34 | 2026-09-18 | 2026-09-18 | OK |

- **09-15 的 THS 数据在 22:38:57 才落库**（我实测 `collected_at`），**晚于** 18:30 作业 ⇒ 09-15 那次运行读到的 `MAX` 还是 09-14，于是**重写了 09-14 的行**（幂等 REPLACE，返回 `True`，日志打 `ok`）。
- 等 22:38 数据到位时，**当天已无第二次运行** ⇒ **09-15 的封板质量/打板机会观察永久缺失**，而调度器状态是 `ok`。

⇒ **判「设计 vs 缺陷」**：日期来源是**有意设计且有 docstring**；缺陷在于**没有任何守卫检查 `d == today`**，导致「滞后一日 ⇒ 静默丢一天」。（我曾假设是写错日期，被 §4.1 的表证伪 —— 行内容始终正确，错的是**哪一天被写**。）

### 4.2 缺陷 B：三个 `record_*` 全部静默吞异常，调度器记 `ok`

`web_server.stdout.2026-09-16.log` 逐字：

```
2026-09-16 18:32:28 [warning  ] record_sentiment_observation: database is locked
2026-09-16 18:32:34 [warning  ] record_seal_quality_observation: database is locked
2026-09-16 18:32:40 [warning  ] record_daban_opportunity_observation: database is locked
  [Scheduler] 情绪温度落库: skip, 封板质量落库: skip, 打板机会落库: skip
```

- 三个函数各自 `except Exception as e: logger.warning(...); return False`（`:252-254`、`:395-397`、`:581-583`）⇒ **内部吞掉，从不上抛** ⇒ `web_server.py:1946` 的外层 `except` **永不触发** ⇒ **notifier 永不发送**，`scheduler_state.json` 里 `zzshare_semantic.status = "ok"`。
- **「告警写在写者内部」在这里退化为「连 warning 都只进 stdout 日志」**（按 [[work-style-alarm-inside-writer]]）。
- 同一小时里 `factor_pnl` 因同样的 `database is locked` **上抛了**（`web_server.py:2413 raise RuntimeError`）⇒ 调度器记 `failed`。**同一现象两套失败策略**：一个有告警，一个完全静默。

**锁竞争根因**（同一 log，18:30-18:32）：`factor_pnl` + `qfq baostock 追加` + `tushare 兜底` + `zzshare 观察层` **四件重活同时抢一个 11.6 GB SQLite**。

### 4.3 观察层现状（实测，含跨日名单）

| 交易日 | sentiment | seal_quality | daban | uplimit_reason |
|---|---|---|---|---|
| 09-11 | ✓ | ✓ | ✓ | ✓ |
| 09-14 | ✓ | ✓ | ✓ | ✓ |
| **09-15** | ✓ | **✗** | **✗** | ✓ |
| **09-16** | **✗** | **✗** | **✗** | ✓ |

- `observation_sentiment`：24 行（08-17..09-18），缺 **09-16**。
- `observation_seal_quality`：**仅 4 天**（09-11/14/17/18），缺 **09-15、09-16**。
- `observation_daban_opportunity`：219 行 / **4 天**，缺同上。
- `observation_uplimit_reason`：09-16 **有 89 行且 `collected_at=2026-09-16T18:30:32`** ⇒ **证明 18:30 作业当天确实跑了**，是后面三个落库步骤静默失败。

**两张表自建成起就只有 4 天数据** ⇒ 观察层「喂研究员」的语义**目前基本空转**。

### 4.4 与 100 天缺口的关系

`seal_quality`/`daban_opportunity` 的**前瞻（无参）路径永远不会命中那 100 天**（缺口都在过去，`MAX` 永远在最新日）。它们只会在**显式传历史日**时（回溯/replay）静默返回 `{}`（`:308-309`、`:450-451`）。

⇒ **100 天缺口伤的是「历史回测/题材文本研究」；观察层的静默错日伤的是「每日前瞻运行」——后者是每日都在发生的、更该先修的。**

---

## 5. 交易路径的 fail-open（同族，值得单列）

`src/agent/trading_daemon.py`：

```python
100: _SENTIMENT_CYCLE_CACHE = {"date": None, "cycle": None}
119:     except Exception:
120:         return None                      # ← 无 log、无 notify
3131: cycle_info = _get_sentiment_cycle_cached()
3132: cycle = cycle_info.get("情绪周期", "启动期") if cycle_info else "启动期"
```

- `cycle_info is None`（任何异常：`database is locked`、表空…）⇒ 默认 **`"启动期"`** = **四态中最宽松的一档**，其下方的 `冰点期` BUY 硬过滤（`:3136-3153`）**被静默关闭**。
- ⇒ **缺数据 ⇒ 放行**，而不是「缺数据 ⇒ 保守」。这是 fail-open，方向与风控相反。
- 同族：`t3_band.py:55` `except Exception: pass` ⇒ T+3 选股的情绪过滤静默 no-op，返回候选而非跳过。

⚠ **该路径不被 100 天缺口触发**（`get_sentiment_cycle` 纯 stock_daily）；但 **09-16 的那种锁竞争同样可达**（`_load_daily_chg` 用默认 5s `timeout`，无 `busy_timeout` 抬升）。⇒ 是**可达的真实风险**，不是理论问题。

---

## 6. 是否已影响既有结论（team-lead ③）

### 6.1 结论：**封板时序类结论未被缺口抬高，反而是保守的**（实测）

我用只读复现了 `finagent-seal-time-backtest` 的日度横截面 IC 序列（`limitup_pool_ths` + `stock_daily_qfq`，`seal_min>=570`，81,628 行 / 1,370 天）：

| 样本 | n（天数） | 平均日 IC | t |
|---|---|---|---|
| 全样本 | **1370** | **−0.1001** | **−20.22** |
| **剔除 THS 缺失日** | **1370** | **−0.1001** | **−20.22** |

⇒ **两者完全相同**。原因是**结构性**的：缺失日在面板里**根本不存在**（IC 是对「已有截面」求均值），所以「剔除缺失日」是恒等操作。**缺口不可能通过这种方式偏置一个日度横截面统计量。**

**唯一残余风险是成分**：缺口更偏好删热日，而热日的 IC 更强 ——

| 热度档（按当日池大小） | 天数 | 平均 IC | t |
|---|---|---|---|
| 冷（池均 33） | 456 | **−0.0625** | −6.22 |
| 中（池均 54） | 456 | −0.1095 | −13.47 |
| **热（池均 90）** | 458 | **−0.1282** | −18.35 |

⇒ 缺口删掉的正是 **IC 最强**的那一档 ⇒ 保留样本的 |IC| **低于**真实总体均值 ⇒ **t=−20.22 是保守估计，缺口不可能「造出」这个信号**。

**⇒ 判据**：`_backtest_seal_time.py` 显式规避污染段、`_retest_seal_time.py` 未规避，但**两者都不可能因缺口而虚高**。`finagent-limitup-chase-series` / `finagent-seal-time-backtest` 的**核心主张（封板时序横截面强、正向不可交易、反向可回避）不受缺口威胁**。

### 6.2 但**水平/阈值/极值类**主张是**受影响的**（同一条线的另一半）

按 [[negative-claim-gate]] 的死结论对称要求，必须同时说明反面：
- §2.2：>150 家的日子缺 **8/28**，**全样本第 3 热的一天（2024-02-08，505 家）完全不存在**。
- §2.1：失败时代内热日缺失率 **70.4%** vs 冷日 **24.6%**。
⇒ 任何形如「涨停数 ≥ N ⇒ …」「情绪温度 = X 时…」「赚钱效应/晋级率的**绝对水平**」的结论，在那 100 天上是**用有偏样本算的**，且**上尾无支撑**。`observation_sentiment.temperature`（0-100 绝对水平）在 2023-07..2024-04 即属此类。

### 6.3 未受影响（已核）

- **交易路径**（猎豹/鳄鱼、T+3、replay）全部走 `stock_daily` ⇒ 不接触该缺口。
- `limitup_seal`（封板时间/炸板，253 天）**0 缺口**。
- `observation_uplimit_reason` / `plate_boom` 走 zzshare，与本缺口无关。
  - ⚠ 校准记录：`observation_plate_boom` 相对日历「缺 1168 天」，但实测**每行日只有 1–6 行**（329 天 1 行、149 天 2 行…）⇒ **事件驱动表，稀疏是设计而非缺口**。按 [[work-style-instrument-calibration-first]] 记录，避免误报。

---

## 7. ⇒ 下一步（待办 / 守卫 / 参数）

**P0 — 观察层静默失真（每日在发生，优先于那 100 天）**

1. **`record_*` 加「日期=今天」守卫**：`web_server.py:1940-1942` 三个调用改为显式传 `str(today)`；`seal_quality`/`daban_opportunity` 内部保留 `_latest_limitup_date()` 作**回退**，但当 `d != today` 时**必须 log 到 error + notify**，不能只 `warning`。
2. **`skip` 必须可见**：把三处 `logger.warning(...) + return False` 改为与 `factor_pnl` 一致的**上抛**（或至少检查返回值并 `notify`）。判据：一次注入式故障演练后，`scheduler_state.json` **不能**再出现 `status="ok"`。⚠ 按 [[work-style-guard-must-fail-on-known-bad]]，新守卫要拿 09-16 这个已知坏版本喂一遍证明会 FAIL。
3. **消除 18:30 锁竞争**：把观察层（`zzshare_semantic` 内的三个落库）与 `factor_pnl`/`qfq baostock`/`tushare 兜底` **串行化或错峰**。参数：`scheduler.py` 的 `SCHEDULE` 中相邻重活间隔 ≥ 各任务 p99 时长（09-16 实测冲突窗口 18:30:22–18:32:40）。
4. **补回 09-15 / 09-16 的观察行**：`record_seal_quality_observation('2026-09-15')` 等**已支持传日期、幂等**，两条命令即可补全（THS 数据 09-15 在 22:38、09-16 在 17:30 均已在库）⇒ **不需要重采**。

**P1 — 100 天缺口（消费端动作，与 `cf35e50` 互补）**

5. **填充范围限定 96 天**：用 mairui `fbt`/`lbc`/`zj`（填充率 100%）填 **2023-07..2024-04 的 96 天**（该段跨源偏置仅 +1.3%）；**2022 的 4 天**（`2022-04-01`、`2022-11-30`、`2022-12-02`、`2022-12-05`）因该年代 mairui 系统性低 **−7.1%**，**要么分年标定常数、要么标 NaN**。
6. **不可填字段必须显式 NaN**：`limit_up_reason` / `is_st` / `is_new` 在 100 天上**无任何等价物**（mairui `hy` 在那 100 天填充率 **0%**）。⇒ 题材文本类研究与 ST/新股过滤研究必须**显式排除或标 NaN**，**禁止插值**（那会造出假题材）。
7. **声明有效上界**：以 THS 为源的「涨停数」类结论，须写明**有效上界 = 716（保留样本 max）**；>150 家的日子缺 8/28。
8. **给 `fbt` 的格式双态加守卫**：`limitup_pool_mairui.fbt` 有 `HH:MM:SS`（≤2024）与 `HHMMSS`（2025+）两种格式。任何消费它的新代码必须两种都解析；建议加一个「格式已变」的 schema 指纹守卫（对齐 [[finagent-data-version-tracking]]）。

**P2 — 交易路径 fail-open**

9. `trading_daemon.py:3132` 的默认值 `"启动期"` 改为 **fail-loud**：`cycle_info is None` 时记 error + notify，并**保守**处理（按 `冰点期` 或明确 `unknown` 分支），不要静默放宽到最宽松一档。同理 `t3_band.py:55` 的 `except Exception: pass` 补日志。

**P3 — 未覆盖（诚实标注）**

10. 「两源都缺=0」目前是**巧合而非设计**，无守卫。⇒ 建议加一条哨兵：`calendar − (ths ∪ mairui)` 非空即告警；`scripts/longrun_sentinel.py` 已有 `mairui_ztgc` 项，可并列加一条**并集覆盖**检查。
11. **未核**：`src/analysis/sentiment.py:compute_sentiment_from_db` 的内部数据源我**未逐行读完**（`orchestrator.py:763` 消费它）。本报告对它的「不受影响」判定基于其命名与调用点，**未抽验**，按 [[work-style-subagent-citation-format]] 显式标注。
12. **未核**：那 100 天是否 THS 端**永久**无数据 —— 我采信 `cf35e50` 的 3/3 复现探针，**未独立复跑**（该源有配额，不重复烧）。

---

## 8. 复现方式（全部只读）

本报告所有数字来自 `sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro', uri=True)` + 三条 grep；日志取证自 `web_server.stdout.2026-09-16.log:844-877`；调度状态读 `<EXCLUDED_DATA_ROOT>\database\scheduler_state.json`。**未写任何库、未改任何代码、未碰交易路径、未打印凭证。**

**相关**：[[finagent-limitup-chase-series]] · [[finagent-seal-time-backtest]] · [[work-style-alarm-inside-writer]] · [[work-style-selfheal-needs-target]] · [[work-style-instrument-calibration-first]] · [[work-style-guard-must-fail-on-known-bad]] · [[finagent-limitup-pool-collector]]
