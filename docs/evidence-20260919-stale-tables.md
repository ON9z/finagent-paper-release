# 三张停更表证据 —— `limitup_pool_mairui` / `valuation_daily` / `northbound_flow`

> 执行窗口 **2026-09-19 12:08 – 12:20**（北京时间，周六）· 执行人：数据运维工程师（子代理）
> 授权：team-lead「② 三张停更表」· 红线：**只读 `mode=ro`、未写库、未做 git 写、未打印 licence 全文**
> 唯一源码改动：`src/data/market/limitup_pool_mairui.py:182` **注释**一行（见 §1.5）

---

## §0 一句话（三张表三种性质，不可一概而论）

| 表 | 定性 | 一句话 |
|---|---|---|
| `limitup_pool_mairui` | **调度丢了** | 源活着（09-19 12:14 实测 09-17/09-18 数据都在）、采集器好、**零调度** —— session cron 随会话死，全仓从未有过正式调度 |
| `valuation_daily` | **上游调度坏了（连带）** | 唯一写入者 `backup_task.bat:27` 所在的 `FinAgent_Backup` 任务 **09-18 15:30:30 返回 255**（bat GBK 解析崩），整条链没跑 ⇒ 09-18 漏采；**09-18 不会自愈**（腾讯是实时源） |
| `northbound_flow` | **源没了（值）+ 采集坏了（日路径）+ 调度丢了（替代源）** | 2,743 行**全部**写于 **2026-09-02 一天**（一次性回补）；2025/2026 的 394 行**每个字段都是 NULL**。「18 天缺更」是伪命题——**从来就没有日更作业** |

**★ 关键纠正**：team-lead 初判「`northbound_flow` 一直更新到 2026-09-01 ⇒ 采的是替代指标」—— **不成立**。
那些行**没有采集任何指标**，只有日期（§3.2 有 `NOT NULL` 逐列计数）。

---

## §1 `limitup_pool_mairui` —— 调度丢了

### 1.1 实况（实测 @ 2026-09-19 12:08–12:15，`mode=ro`）

```
count=77898   min=2020-01-02   max=2026-09-16
09-16:89 行  09-15:32  09-14:55  09-11:40  09-10:35  09-09:48  09-08:73  09-07:93 …
```

**缺 09-17 / 09-18**，两天都是真交易日：

| 参照表 | 09-17 | 09-18 |
|---|---|---|
| `stock_daily` | 6,890 只 | 6,891 只 |
| `index_daily` | 12 只 | 10 只 |

（今天 2026-09-19 是**周六**，`date(2026,9,18).strftime('%A') = Friday` ⇒ 09-18 是最后一个交易日。）

### 1.2 根因：零调度（不是源、不是采集器）

| 检查 | 结果 | 证据 |
|---|---|---|
| 采集器存在且可用 | ✅ | `src/data/market/limitup_pool_mairui.py` |
| `*.bat` / `*.ps1` 引用 | **0** | `grep -rn "limitup_pool_mairui" --include=*.bat --include=*.ps1 .` → 无 |
| `scheduler.py` 引用 | **0** | `grep -n "mairui" src/agent/scheduler.py` → 无输出 |
| `web_server.py` 引用 | **0** | `grep -n "mairui" src/web_server.py` → 无输出 |
| Windows 计划任务 | **0** | `Get-ScheduledTask` 全量列表无 mairui 相关项 |
| 会话 cron | **0（已死）** | `CronList` → `No scheduled jobs` |
| 唯一引用 | 登记，非调用 | `scripts/data_source_registry.py:51` |
| 表的本写者 | **唯一** | `grep -rn "limitup_pool_mairui" --include=*.py src/ *.py` → 只有采集器自己（兄弟 `limitup_pool.py`/`limitup_pool_ths.py` 写**别的表**） |

**⇒ 与记忆 `finagent-mairui-source:81-82` 的预警完全一致**：
> 「已排 session cron（工作日 17:23 盘后）… **注意 session cron 随会话结束失效**，若需要跨会话 durable 续跑 → 挂 Windows Task Scheduler」

会话结束 ⇒ cron 消失 ⇒ 09-17 起断档。**这正是记忆预警的那个失效，不是新问题。**

### 1.3 ★ 源活着（实测，09-19 12:14）

直接请求 `https://api.mairuiapi.com/hslt/ztgc/{date}/{lic}`：

| 日期 | 返回 | `zj`(封单资金) 非空 |
|---|---|---|
| 2026-09-17 | 47 行 | **47/47** |
| 2026-09-18 | 78 行 | **78/78** |

字段齐全：`cje dm fbt hs hy lbc lbt lt mc p tj zbc zf zj zsz`。
licence 有效（长度 36，**内容未打印**）。

**⇒ 缺的两天数据在源头躺着，一条命令就能补回来。这是「调度丢了」的干净判据。**

### 1.4 全局开关扫描（先扫，后查代码）

`grep -rn "READ_ONLY|DISABLED|RECORD_ONLY|SKIP|故意|降级|永久" --include=*.py src/` 过滤这三张表 → **0 命中**（无开关屏蔽）。

顺带扫到的**计划任务级**开关（已查，**非遗漏**）：

| 任务 | 状态 | 判断 |
|---|---|---|
| `FinAgent_PostMarket` | **Disabled**（last 09-09） | web_server 进程内 scheduler 取代，属设计 |
| `FinAgent_PreMarket` | **Disabled** | 同上 |
| `FinAgent_NightLearn` | **Disabled** | 同上 |
| `FinAgent_Backup` | Ready | **本次故障主角**（§2） |

### 1.5 顺带修掉的一处文档漂移（唯一源码改动）

`limitup_pool_mairui.py:182` 的行内注释与同文件 docstring **自相矛盾**：

- docstring `:15-17`：「早先"实测 ~280 即 429"…**无日志佐证…已弃用** → 以 500 为准」
- 原来的 `:182`：`time.sleep(1.0)  # 节流, 实测 ~280 次即 429, 放慢到 ~0.9 次/s` ← **仍在传播已被证伪的 ~280**

已改为：`time.sleep(1.0)  # 节流 ~1 次/s(天花板=500 次/天, 见模块 docstring line 15-17)`。
**纯注释、零行为变化**，但避免下一个人按「~280」去设计额度。

### 1.6 修法（可执行）—— 挂 Windows Task Scheduler

**推荐挂外部计划任务**，模板照抄 `FinAgent_Backup`（实测其定义）：

```xml
Trigger : CalendarTrigger  StartBoundary 2026-08-22T15:30:00+08:00  ScheduleByDay/DaysInterval=1
Action  : cmd.exe /c "C:/Users/<USER>\finagent\backup_task.bat"
WorkingDir : C:/Users/<USER>\finagent
Settings   : DisallowStartIfOnBatteries=false, StopIfGoingOnBatteries=false,
             StartWhenAvailable=true, WakeToRun=true, ExecutionTimeLimit=PT2H,
             MultipleInstancesPolicy=IgnoreNew, RestartOnFailure 3×PT15M
```

**新增 `mairui_task.bat`（必须纯 ASCII —— 见 §2.1 的血教训）**：

```bat
@echo off
REM FinAgent mairui limit-up pool (T+1). KEEP PURE ASCII.
cd /d "C:/Users/<USER>\finagent"
"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe" -X utf8 -m src.data.market.limitup_pool_mairui >> "mairui_log.txt" 2>&1
```

**任务时间 17:23**（沿用记忆里的原定时刻；排在 post_market 15:05–17:1x 之后，不与全市场日线争库）。
**命令不带 `--days`** —— 采集器默认行为（`update()` `:151-161`）= 从 2020-01-01 枚举交易日、用 `done` 集合过滤已采、`[:limit]` 截断 ⇒ **自动补任意中间缺口**，比 `--days 3` 更强且同样有界。

**反爬参数（采集器已内置，无需改）**：

| 参数 | 值 | 位置 |
|---|---|---|
| 每批上限 | `--limit 400`（默认） | `:144-145` 默认值 400，留 500 余量 |
| 节流 | `time.sleep(1.0)` 每次请求后 | `:182` |
| 429 即停 | `HTTPError` 非 404 → 打印响应头 + 分类，`break` | `:183-192` |
| 404 跳过 | 无数据日 `continue`（不计数、不崩） | `:184-185` |
| 幂等可续 | `_fetched_dates()` 过滤已采 | `:96-106`, `:160-161` |
| 交易日过滤 | `_trading_days()` 读 `index_daily` | `:83-93` |
| 库锁 | `busy_timeout=60000` | `:124` |

**额度核算**：正常日 1 次请求/天（= 0.2% of 500）。补 09-17/09-18 用 2 次。

**为什么不是「挂 scheduler 事件」**（`docs/mairui-scheduling-plan.md` §3.1 的 Plan A）：
① 该方案**至今未实现**（`grep mairui src/web_server.py src/agent/scheduler.py` 均无输出）；
② 它反对 schtasks 的理由是 **#136 双写者互不知情**，但 #136 的载体是 `stock_daily_qfq`（两个写者），而 **`limitup_pool_mairui` 只有一个写者**（§1.2 表最后一行）⇒ **该风险不适用于本表**；
③ scheduler 活在 web_server 进程里，web_server 重启/停机即静默不触发（见 `docs/web-server-restart-rollback.md`），外部计划任务不受此影响。
⇒ **本表用外部计划任务更稳；`mairui-scheduling-plan.md` 的 Plan A 建议作废或标注「已被 09-19 证据推翻」——请 team-lead 拍板。**

### 1.7 判据（验收）

1. 补完立刻：`SELECT MAX(trade_date) FROM limitup_pool_mairui` = `2026-09-18`
2. 09-17 = 47 行、09-18 = 78 行（与 §1.3 实测对齐）
3. 次日（09-21 周一）15:30 后：`Get-ScheduledTaskInfo -TaskName FinAgent_Mairui` 的 `LastTaskResult = 0` 且 `mairui_log.txt` 出现 `[完成]`
4. 周一盘后：`MAX(trade_date)` = `2026-09-21`

---

## §2 `valuation_daily` —— 上游调度坏了（连带）

### 2.1 根因：`FinAgent_Backup` 09-18 返回 255，整条 bat 链没跑

**实测（`Get-ScheduledTaskInfo`）**：

```
FinAgent_Backup | Ready | last=2026/9/18 15:30:30 | result=255 | next=2026/9/19 15:30:30
```

**日志证据（`backup_log.txt`，GBK 解码后逐行）**：

| 事实 | 位置 |
|---|---|
| 全文件 `=== 关键备份 <date> ===` 共 **32 条**，**最后一条 = `2026-09-16 15:30:01`** | `backup_log.txt:27089` |
| **09-17 / 09-18 无任何 `关键备份` 标记** | 全文件扫描 |
| 09-17、09-18 的 15:30 只留下一行 cmd 解析错误 `'failed' 不是内部或外部命令，也不是可运行的程序` | `backup_log.txt:27774`（09-17）、`backup_log.txt:27817`（09-18） |
| 该错误之后直接跳到 18:30 的 `=== 龙虎榜采集 ===`（另一支 bat） | `:27776`（09-17）、`:27819`（09-18） |

**⇒ bat 在解析期就死了，`backup_task.bat` 一行业务代码都没执行**（否则 `backup_data.py` 会打出 `关键备份` 标记）。

**`collect_valuation.py` 在该 bat 的第 27 行** ⇒ **09-17 与 09-18 都没有跑过日更估值**。

**致命前提**（`backup_task.bat:4-9` 自己写明）：
> KEEP THIS FILE PURE ASCII … UTF-8 non-ASCII bytes desync the parser and can swallow the next ASCII char — **observed 2026-09-18** as `'cho' is not recognized` … which **silently broke the whole backup chain** (FinAgent_Backup LastTaskResult=255)

**⇒ 单一写入者 + 无备用触发 = 单点故障。** 全仓核实：

| 写入者 | 是否自动化 | 证据 |
|---|---|---|
| `collect_valuation.py` | 仅 `backup_task.bat:27` | `grep -rn "collect_valuation"` → 唯一 bat 引用 |
| `collect_valuation_baostock.py` | 写**另一张表** `valuation_baostock_daily` | `collect_valuation_baostock.py:29-34` |
| 内部 scheduler | **无 valuation 事件** | `src/agent/scheduler.py:34-65` SCHEDULE 全表；`:100` 的「15:30 money-flow/valuation jobs」**注释指的就是外部 bat** |
| `backfill_valuation_history.py` | 手工 | `--dates` 参数 |

### 2.2 09-17 那 50 行是谁写的？（已定性：**非本 bat**）

- `valuation_daily` 有 09-17（50 行，`price/pe_ttm/pb` 全非空）。
- 但 09-17 的 50 个 symbol **恰好 == 09-17 `stock_daily` 成交额 Top50，重合 50/50**。
- 而 bat 在 09-17 15:30 已返回 255、无输出 ⇒ **不是 bat 写的**。
- 该 symbol 集合只有在 **当日 `stock_daily` 写完之后** 才能算出来（post_market 09-17 实测可到 17:14+，见 `finagent-restart-window-unbounded`）⇒ **某次盘后/人工的、无日志留痕的运行**。

**⇒ 09-17 的数据是真的、口径也对，但它来自计划外运行，不可复现。这本身是 §2.3 缺陷的旁证。**

### 2.3 ★ 连带发现（真缺陷）：15:50 的选股宇宙是「半天线」，不是一个可复现的池

`collect_valuation.py:47-59 get_target_symbols()` 用 `stock_daily` 的 `MAX(date)` + `amount>1e7` 排 Top50。
脚本在 **15:50** 跑（`backup_log.txt:27122` `=== 估值数据采集 15:50:28 ===`），而 **post_market 全市场日线当时还在写**。

实测「当日写入的 50 个 symbol 在**完整日**成交额排名中的位次」：

| 日期 | 命中真实 Top50 | 位次分布 |
|---|---|---|
| 2026-09-16 | 16/50 | 7, 13, 15, 19 … 191, 199（中位 **78**，跨度 7–199） |
| 09-04~09-15 | 10–21/50 | 同形状 |
| **2026-09-17** | **50/50** | 恰好 1–50 ← 因为那次是盘后**完整**日线 |

**⇒ 正常交易日的「精选池」实际是完整 Top50 里的一段 7–199 位的模糊子集**，取决于 15:50 那一刻 `stock_daily` 写了多少。
**不改变「50 只/日是设计」（team-lead 已确认），但「选哪 50 只」当前不可复现。** 建议（未改，见 §5）：把选池基准挪到前一日已定稿日线，或把本步移到 post_market 之后。

### 2.4 09-18 **不会自愈**（这是与非交易日的关键区别）

- `collect_valuation.py:66` 有交易日守卫 `get_calendar().is_trading_day(date.today())`；
- `:71` 落库日期用 `date.today()`，**不接受外部 target date**；
- 今天 09-19 是**周六** ⇒ 跑它只会打印「非交易日，跳过」；
- **腾讯 `qt.gtimg.cn` 是实时行情**（`finagent-data-sources:23`）⇒ **09-18 的 PE/PB/市值/换手在源头上已经不存在**，无法从中补拉。

**⇒ 09-18 是一个永久空洞，必须显式回补，不会随调度修好而自动长回来。**

### 2.5 修法（可执行）

**(a) 已落盘的修复（不是我做的，我只核实）**：`backup_task.bat` **mtime = 2026-09-19 00:59**，已重写为纯 ASCII。
六个 bat 全量体检：`backup_task.bat / evening_collect.bat / backfill_task.bat / concept_board_daily.bat / weekend_task.bat / replay_task.bat` → **non-ascii = 0**，全部 CLEAN。

**(b) 补 09-18 缺口（需批准：会写库）**：

```powershell
python -X utf8 backfill_valuation_history.py --dates 2026-09-18          # 先看
python -X utf8 backfill_valuation_history.py --dates 2026-09-18 --dry-run
```

该脚本正是为此设计（docstring `:1-6`）：`baostock get_valuation_history` → `INSERT OR IGNORE`，
填 `price/pe_ttm/pb`，`mcap_yi/float_mcap_yi/turnover_pct/limit_up/limit_down` **留 NULL**（baostock 无此四列，docstring 已注明是第二来源）。
其 `get_target_symbols()`（`:23-35`）用 `stock_daily` MAX(date) = **09-18** ⇒ 宇宙 = 09-18 的 Top50，与当日应有的口径一致。

**(c) 加冗余触发（建议，需拍板）**：`valuation_daily` 目前**只有一个触发点**，而该触发点 09-17/09-18 连挂两天无人知。
最小改动 = 在内部 scheduler 加一条 `valuation_daily` 事件（**或**在 `FinAgent_Backup` 的 `LastTaskResult != 0` 上加告警）。
`collect_valuation.py:112-120` 已有「成功 < 80% 推飞书」的**内部**告警，但 **bat 没跑起来时它根本没机会执行** —— 这是告警也漏掉的原因。

### 2.6 判据

1. `SELECT COUNT(*) FROM valuation_daily WHERE date='2026-09-18'` = **50**（±1，与 09-17 同量级）
2. 这 50 只的 `pe_ttm/pb` 非空；`mcap_yi` 应为 NULL（第二来源，符合预期，**不是缺陷**）
3. **09-21（周一）15:30 后** `Get-ScheduledTaskInfo -TaskName FinAgent_Backup` 的 `LastTaskResult = 0`
   且 `backup_log.txt` 出现 `=== 关键备份 2026-09-21 ===` ← **这才是 ASCII 修复在「交易日 + IS_TRADE 块」上的真正验证**
   （09-19 周六那次会跑，但 `IS_TRADE=0`、估值自跳过 ⇒ **只能算半个彩排，不能作为修复验收**）

---

## §3 `northbound_flow` —— 源没了（值）＋采集坏了（日路径）＋调度丢了（替代源）

### 3.1 ★ 第一决定性证据：全表是**一次性**写入

```
SELECT substr(created_at,1,10), COUNT(*), MIN(date), MAX(date) FROM northbound_flow GROUP BY 1;
→ ('2026-09-02', 2743, '2014-11-17', '2026-09-01')
SELECT COUNT(DISTINCT substr(created_at,1,10)) FROM northbound_flow;   → 1
```

**⇒ 2,743 行全部由 2026-09-02 那**一次**运行写入**（`backfill_northbound.py` 的一次执行）。
**⇒ 日更路径从未成功写过一行。** 「18 天缺更」的框架不成立：**根本不存在日更作业**。

### 3.2 ★ 第二决定性证据：2025/2026 的行**没有任何内容**

`northbound_flow` 逐列非空计数（分组=年）：

| 年 | 行数 | `net_flow_rmb` 非空 | `buy_amount` | `cumulative` |
|---|---|---|---|---|
| 2014–2023 | 各 229–235 | **全部满** | 满 | 满 |
| 2024 | 233 | **148** | 148 | 148 |
| **2025** | **237** | **0** | **0** | **0** |
| **2026** | **157** | **0** | **0** | **0** |

`2024 的 148` = 2024-01-01 → **2024-08-16** 的交易日数 ⇒ 与「2024-08-19 停止披露」**精确吻合**。

末 15 行实测：`('2026-09-01', None, None, None, None, None, None, None)` —— 日期之后**七列全 None**。

**⇒ team-lead 的「一直更新到 2026-09-01 ⇒ 采的是替代指标」假设被证伪**：没有成交总额、没有前十大活跃股、没有两融 —— **只有 date**。
（替代数据在代码里确实存在，但走的是**另外的模块**，见 §3.5，且未接线。）

### 3.3 ★ 第三决定性证据：源**确实永久消失**（09-19 12:12 实测，官方渠道）

直接调 `ak.stock_hsgt_hist_em(symbol="北向资金")`（正确 symbol，绕开 §3.4 的 bug）：

```
shape (2756, 13)     最大日期 = 2026-09-18   ← 源是活的，一直在出日期行
当日成交净买额  非空: 2014:30 2015:231 … 2023:232 2024:148 2025:0 2026:0
买入成交额      非空: 同上  2024:148 2025:0 2026:0
卖出成交额      非空: 同上  2024:148 2025:0 2026:0
历史累计净买额  非空: 同上  2024:148 2025:0 2026:0
```

**⇒ 记忆 `finagent-data-sources:43-45`「北向资金每日净流入/净流出：2024年8月19日起沪深港通停止披露，数据源已永久消失」—— 09-19 实测再次坐实。**
**⇒ 且记忆建议的「替代：北向成交总额」经实测，本端点（`RPT_MUTUAL_DEAL_HISTORY`）2025/2026 也**不返回**成交额** ⇒ 记忆的这一条**需要补注**（成交总额要另找端点，见 §3.5）。

### 3.4 ★ 独立真缺陷：日更路径的 symbol 拼错了 —— 恒 `KeyError`

`src/data/sources/akshare_client.py:595`：

```python
raw = self._call_with_retry(ak.stock_hsgt_hist_em, symbol="北上")   # ← '北上' 不是合法 key
```

akshare **1.18.79** 的源码（`site-packages/akshare/stock_feature/stock_hsgt_em.py:1078-1094`）：

```python
def stock_hsgt_hist_em(symbol: str = "北向资金"):
    symbol_map = {"北向资金":"5", "沪股通":"1", "深股通":"3",
                  "南向资金":"6", "港股通沪":"2", "港股通深":"4"}
    ... f'(MUTUAL_TYPE="00{symbol_map[symbol]}")'   # KeyError: '北上'
```

实测：`ak.stock_hsgt_hist_em(symbol='北上')` → **`KeyError: '北上'`**。

该异常被 `akshare_client.py:598-600` 的 **bare `except Exception`** 吞掉 → 返回空 DataFrame →
`src/data/market/northbound.py:62-64` 判空 → `return 0`。

**⇒ 日路径 100% 静默失败、不报错、不告警**（与 §3.1 的 `created_at` 单值完全互证）。
**对比**：`backfill_northbound.py:60` 用的是**正确的** `"北向资金"` ⇒ 一次性回补能成，日路径不能成。

**⇒ 三件事里最容易被误读为「源没了」的那件，其实是**拼写**。**

### 3.5 替代源：代码里**有**，但**没接线**

| 模块 | 内容 | 接线状态 |
|---|---|---|
| `src/data/northbound_deal.py:1-15` | `RPT_MUTUAL_DEAL_HISTORY` 的 **`DEAL_AMT` 成交总额 + `LEAD_STOCKS` 前十大活跃股**；docstring 明写「`FUND_INFLOW` 已停止披露, 恒为 None」 | **仅 `final_verify.py` / `test_nb_deal.py` 引用；无调度、无人调** |
| `src/data/northbound_fetcher.py:1-12` | Sina 兜底日更 fetcher（daemon-injectable） | **无引用**（只被 `backfill_v2.py:95` 的注释提到） |
| `src/analysis/northbound_analyzer.py` | 消费方 | `:46-50` 已 `dropna(subset=["net_flow_rmb"])` ⇒ **NULL 安全** |
| `src/analysis/sentiment.py:149-150` | `f.net_flow_rmb or 0.0` | **NULL 安全**（None→0） |

**⇒ 无消费方因这 394 行 NULL 崩溃**（这点重要：**不是**事故，是惰性数据）。
**⇒ 真正的缺口是「替代源写好了但没人调用」**，即调度缺失。

### 3.6 顺带：`northbound.py:91-97` 的注释**不准确**

该注释断言母表五列（`net_flow/buy_amount/sell_amount/cumulative`）来自 `stock_hsgt_hist_em`，
**只有** `quota_balance/sh_net/sz_net` 三列恒 None。实测（§3.2+§3.3）：**2024-08 之后五列同样全 None**。
建议改注释（**未改**，见 §5）。

### 3.7 修法（**先定性，不擅动**）

**定性已明确 ⇒ 不建议「修好日路径让它继续写」**：修好 symbol 后，日路径只会每天再插入一行**七列全 NULL 的占位行** —— 让表「看起来更新」而内容更空，**比现在更糟**。

建议按优先级：

1. **停写占位行**（推荐，需拍板）：日路径取到全 None 时 `return 0` 且**不建行**（改 `northbound.py:98-123`），
   或直接从 pipeline `:641-644` 摘掉该调用。理由：`northbound.py:95` 的注释自己都写「新日期本就不该有值」——**那就别插行**。
2. **接线替代源**（推荐）：把 `northbound_deal.fetch_northbound_deal` 纳入日更（成交总额 + 活跃股），
   落新表（如 `northbound_deal_daily`），**不要**混进 `northbound_flow`（后者语义=净买额，已死）。
3. **标记表的终局**：`northbound_flow` 2024-08-16 之后永久无值 ⇒ 记「**设计如此/已死，勿再补拉**」，
   与记忆 `finagent-data-sources:44` 一致；`capability-map` / `data-source-map` 里的「18 天缺更」措辞应改为「表已于 2024-08 失效，2025+ 均为占位行」。
4. **修 symbol**：仅在第 1 条落地后才有意义（否则等于把占位行生产合法化）。

### 3.8 判据

1. `SELECT COUNT(*) FROM northbound_flow WHERE substr(date,1,4) IN ('2025','2026') AND net_flow_rmb IS NOT NULL` = **0**
   —— **若有人声称修好了，这个数必须仍为 0**（源上就没有）
2. 决策落地后：`SELECT MAX(date) FROM northbound_flow` **不再增长**（停写占位行）——增长即未修
3. 替代源若接线：新表按日增长，且 `DEAL_AMT` 非空率 ≈100%

---

## §4 三件套定性汇总（源没了 / 调度丢了 / 采集坏了）

| 表 | **源没了** | **调度丢了** | **采集坏了** | 一句话 |
|---|---|---|---|---|
| `limitup_pool_mairui` | ✗ 源活着（09-19 实测 47/78 行，`zj` 100%） | ✅ **主因**（0 调度：无 bat / 无 scheduler / 无计划任务 / cron 已死） | ✗ 采集器可用且参数正确 | **挂计划任务即可，数据一条命令补回** |
| `valuation_daily` | ✗（腾讯实时源当天有效，**但 09-18 的值已永久蒸发**） | ✅ **上游 bat 解析崩 → 15:30 链 09-17/09-18 全灭（255）** | ✗ | **补 09-18 + 加冗余触发 + 选池时序修正** |
| `northbound_flow` | ✅ **值是永久消失的**（2024-08-19 政策，09-19 官方端点实测坐实） | ✅ 替代源未接线；且**日更作业从来不存在** | ✅ **`symbol="北上"` 恒 KeyError，日路径从未成功过** | **三件同时发生**；表已死，**不要再补拉净买额** |

---

## §5 需要外部动作 / 需要拍板

### 需**外部动作**（我未执行 —— 红线：新增计划任务属外部动作）
| # | 动作 | 影响面 |
|---|---|---|
| E1 | 新建 `mairui_task.bat` + 计划任务 `FinAgent_Mairui`（17:23，模板见 §1.6） | 新增任务，需用户点头 |
| E2 | 跑 `backfill_valuation_history.py --dates 2026-09-18` | **写库**（§2.5b） |
| E3 | 跑 `python -m src.data.market.limitup_pool_mairui` 补 09-17/09-18 | **写库**（2 次请求） |

### 需 **team-lead 拍板**
| # | 议题 | 我的建议 |
|---|---|---|
| D1 | `docs/mairui-scheduling-plan.md` 的 Plan A（挂 scheduler 事件）与本次「挂外部计划任务」冲突 | **采纳外部计划任务**；Plan A 未实现且其反 schtasks 理由（#136 双写者）不适用于单写者的本表（§1.6） |
| D2 | `northbound_flow` 是否停写占位行 | **停**（§3.7-1）。修 symbol 只会生产更多空行 |
| D3 | `northbound_deal`（成交总额+活跃股）是否接线为日更 | **接**，落**新表**，勿混入已死的 `northbound_flow` |
| D4 | `valuation_daily` 是否加第二触发点 / 给 `FinAgent_Backup` 的 `LastTaskResult != 0` 加告警 | **加告警**（最小改动）。连挂两天无人知的根因是「bat 没跑 ⇒ 内部飞书告警也没机会执行」 |
| D5 | 估值选池的时序缺陷（§2.3：写入的是完整 Top50 的 7–199 位模糊子集）是否修 | 修：选池基准改用**前一已定稿交易日**，或本步移到 post_market 之后 |

### 我**已改**的源码（唯一一处）
- `src/data/market/limitup_pool_mairui.py:182` —— **注释**一行（§1.5）。零行为变化。

---

## §6 已查清单（报缺陷前四处）

- **记忆库已查**：`finagent-mairui-source`（含 session cron 失效预警 `:81-82`、500/天 `:64`）
  · `finagent-data-sources:43-45`（北向永久消失）· `finagent-coverage-sentinel` · `finagent-restart-window-unbounded`（post_market 无上界 ⇒ §2.3 时序缺陷的成因）
- **设计文档已查**：`docs/data-source-map.md:50,142,332`（已记「表停 09-16 / 调度缺失」）· `docs/mairui-scheduling-plan.md`（09-17 的 Plan A，本次推翻其结论）· `docs/capability-map.md:253,309`（C2-7 记 mairui MAX=09-17 ↔ 我实测 09-16，**以我 12:15 现测为准**）· `docs/db-inventory.md:25,716` · `docs/backup-task-notes.md`（bat 中文注释外迁）· `docs/evidence-20260919-p01.md:463`（已独立发现 `FinAgent_Backup` 255 与 `关键备份` 止于 09-16，**与我的结论互证**）
- **配置已查**：`Get-ScheduledTask` 全量 · `Export-ScheduledTask` 的 Trigger/Action XML · 六个 bat 的 ASCII 体检
- **全局开关已扫**：三张表相关 `READ_ONLY|DISABLED|RECORD_ONLY|SKIP|故意|降级|永久` → 0 命中；另报 3 个 Disabled 的 FinAgent 计划任务（属设计）
- **官方渠道已查**（判「源死」前）：mairui 端点**直接实测**（09-19 12:14）· 东财 `RPT_MUTUAL_DEAL_HISTORY` **直接实测**（09-19 12:12）· akshare **1.18.79 源码** `symbol_map` 定义处

## §7 计数声明（附来源 + 时刻 + 口径）

| 声明 | 来源 | 时刻 |
|---|---|---|
| `limitup_pool_mairui` = **77,898 行**，`2020-01-02 → 2026-09-16` | `market_data.db` **`mode=ro`**，`SELECT COUNT(*),MIN,MAX` | 2026-09-19 12:08 |
| `valuation_daily` = 1,219 行 / `08-14 → 09-17` / 50–51 只/日 | 同上 | 2026-09-19 12:10 |
| `northbound_flow` = **2,743 行**，`created_at` **单值 2026-09-02** | 同上 | 2026-09-19 12:12 |
| mairui 09-17 = **47 行**、09-18 = **78 行**，`zj` 非空 47/47、78/78 | **live HTTP**（licence 未打印） | 2026-09-19 12:14 |
| 东财北向 = **2,756 行**，max **2026-09-18**，2025/2026 净买额非空 **0** | **live akshare** | 2026-09-19 12:12 |
| `backup_log.txt` = **27,859 行**，`关键备份` **32 条**，末条 **09-16 15:30:01** | GBK 解码逐行 | 2026-09-19 12:0x |
| `FinAgent_Backup` last **09-18 15:30:30 result=255** | `Get-ScheduledTaskInfo` | 2026-09-19 12:07 |
