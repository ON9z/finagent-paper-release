# 取证：mairui 调度落地 + 长跑进程存活哨兵（2026-09-19）

> 任务：① mairui 调度（348 交易日断层的根因）② 长跑进程存活探针。
> 用户已授权（**可逆 + 不涉交易路径**）。本文件是唯一产出。
> **所有计数/结论均附时刻；未执行项见 §④。**
> 全部改动落在**观察层/调度层**：`paper_broker` / `trading_daemon` / `execution_*` **零改动**。

| 项 | 时刻 | 值 |
|---|---|---|
| 本文所有实测时刻 | 2026-09-19 12:50 – 13:15（CST） | — |
| `docs/backlog-master-20260917.md` 挂起块 | 13:15 | **A14 已新增**（= 本任务唯一外部动作） |
| 全量 `pytest tests/ -q` | 13:13 | **509 passed / 0 failed**（基线 498 + 本任务新增 11） |
| `doc_consistency_check.py` | 13:11 | rc=0 ✅ 全部一致（`pytest 用例数=509` 取自实测，未手改任何数字） |

---

## ① mairui 调度落地

### 1.1 事实核对（先查四处：注释 / 配置 / 设计文档 / 记忆库）

| 事实 | 实测（2026-09-19） | 出处 |
|---|---|---|
| **零调度** | `grep -c -i mairui src/agent/scheduler.py` = **0**；`src/web_server.py` = **0**（13:02 实测，**改动前**） | 本节 |
| 唯一驱动 = **随会话死掉的 session cron** | 记忆 `finagent-mairui-source`：「已排 session cron(工作日 17:23 盘后)…**session cron 随会话结束失效**」 | **记忆库已查** `finagent-mairui-source.md`（「自动续跑(2026-09-14)」节） |
| 采集器**默认行为就是续跑** | `python -m src.data.market.limitup_pool_mairui`（无参数）⇒ `start_d="2020-01-01"` + `done` 集合过滤 | `src/data/market/limitup_pool_mairui.py:226-231`（`start_d` 三分支）、`:180`（`_fetched_dates`） |
| **单写者表** | 全仓 `INSERT OR REPLACE INTO limitup_pool_mairui` **只有一处**：`src/data/market/limitup_pool_mairui.py:207`。其余 9 处引用 = 模块 docstring / `scripts/data_source_registry.py:51`（登记）/ 探针 / 启动器 | `grep -rn "limitup_pool_mairui" --include=*.py --include=*.bat --include=*.ps1`（13:12） |
| 配额 **500/天**、429 无 `Retry-After` | 记忆 `finagent-mairui-unused-endpoints`「反爬铁律」节；采集器已实现每批 400 + 1s 节流、429 即停幂等可续 | **记忆库已查**；`limitup_pool_mairui.py:182,186-192` |
| 设计文档方案 A **未实施**，且**反 schtasks** | 方案 A = 挂 scheduler `mairui_ztgc` @18:40；反对表第三行「与重活协调 ❌…（**#136 的根因**）」 | **设计文档已查** `docs/mairui-scheduling-plan.md:44`（表格）、`:29`（「→ 挂 scheduler，且**不**再加一个 schtasks」）、`:88-104`（3.2 具体改动） |

**采集器默认 → 断层自愈**：`_trading_days(start_d, end)` 取 `index_daily` 全区间，再 `[d for d in ... if d not in done]`
⇒ 中间缺口会被补（`:233-235`）。**这是本任务选默认模式而非 `--days N` 的依据**（见 1.4）。

### 1.2 判据：schtasks 还是 scheduler？（结论 = **scheduler**）

| 判据 | scheduler 事件 | schtasks | 谁赢 |
|---|---|---|---|
| 跨会话 durable | ✅ `scheduler_state.json` 持久化 `_last_run` | ✅ 与任何进程无关 | 平 |
| **与 web_server 生命周期耦合** | ❌ 耦合：进程死则事件不跑 | ✅ 无关 | **schtasks** |
| 但——**断层是否自愈** | ✅ 采集器默认模式扫全区间 + done 过滤 ⇒ 宕机数天也能补回 | ✅ 同（跑的是同一份采集器） | **平**（关键：耦合论的杀伤力被自愈抵消） |
| 交易日过滤 | ✅ 内置 `_TRADING_DAY_EVENTS`（`scheduler.py:78-80`） | ❌ 需自建 | scheduler |
| 可观测 | ✅ `/api/health` `events_status`（`_mark`） | ⚠️ 仅 `LastTaskResult` + 日志 | **scheduler** |
| **500/天 配额（跨进程共享）** | ✅ 单一调度者 | ❌ 与 scheduler 并存时**无共享计数** | **scheduler** ← **决定性** |

**判定：设计文档反对 schtasks 的「#136 根因」理由不成立**（`capped-sources` 的判断正确，我独立复核）：
> #136 的机制是**两条流水线争同一张表**。而 `limitup_pool_mairui` 是**单写者表** —— 全仓唯一写入点
> `limitup_pool_mairui.py:207`（见 1.1 表）。⇒ **该理由对 mairui 不适用**。

**但我的结论与文档不同的地方**：我要**修正文档的取胜理由**。文档给的取胜理由是「可纳入重活互斥（将来）」——
那是个**尚未存在**的机制，不能作为判据。真正成立的判据是上表最后一行：

> **mairui 的 500/天 是跨进程共享配额，而采集器没有 PID 锁。** 两个机制并存时，一旦发生缺口回补，
> 两者会**并发拉同一批日期** ⇒ 配额**双倍燃烧**（429 后当日不可续，等于把当天的窗口废掉）。
> 这才是本仓真正适用的「互不知情」风险 —— 它指向**只挂一个机制**。

（09-19 已实际发生过并发：记忆 `finagent-mairui-unused-endpoints`「反爬铁律」节记「补 PID 锁（09-19 已实际发生
『他路回补 + 我的探针』并发）」——当时只作为建议，**代码里没有锁**。本次一并补上，见 1.5。）

**可证伪判据（触发即改 schtasks，落地件已备好）**：
`GET /api/health` → `events_status.mairui_ztgc` 连续 **≥2 个交易日** 为 `failed`/`skipped`
⇒ 说明 web_server 生命周期耦合已实际咬人 ⇒ 注册 `mairui_task.bat`（见 §④ 与 `register_mairui_task.ps1` 头部注释）。

### 1.3 方案 A 的一处**更正**：`--days 3` → **默认模式**

文档 3.2 写 `--days 3`，「漏跑一天也能补回来」。**实测该说法只对 1-2 天成立**：
`--days N` ⇒ `start_d = now - N*2 天`（`limitup_pool_mairui.py:229-230`），即**只覆盖 2N 个自然日**。
N=3 ⇒ 6 个自然日 ≈ **4 个交易日**。本仓正在处理的断层是 **348 交易日**（记忆 `finagent-mairui-unused-endpoints`
「调度仍缺(根因未除)」节）—— `--days 3` 补不了。

**稳态两者等价**（都是 1 请求/交易日），故**默认模式严格更优**：
- 无参数 ⇒ `start_d="2020-01-01"` ⇒ 扫全区间 + `done` 过滤 ⇒ **任意长度断层自愈**
- `--limit 400` 保留（单批上限，`_QUOTA_LIMIT` 500 之内）

**当日实测缺口（验收对象）**：`limitup_pool_mairui` 现存 **14 个交易日**未采 =
`2025-05-23 … 2025-06-12`（13:12:21 实测；总区间 `2020-01-02 → 2026-09-18`，1615 天 / 缺口 14 天）。
首跑会把这 14 天补上（14 请求，占配额 2.8%）。

### 1.4 patch 清单（全部用 `Edit` 工具；**不涉交易路径**）

| 文件:行 | 改动 |
|---|---|
| `src/agent/scheduler.py:72` | `SCHEDULE` 新增 `("mairui_ztgc", time(18, 40), "mairui涨停池(T+1)")`（含设计理由注释） |
| `src/agent/scheduler.py:80` | `_TRADING_DAY_EVENTS` 增补 `"mairui_ztgc"` |
| `src/agent/scheduler.py:105` | `EVENT_BUDGET_MIN["mairui_ztgc"] = 60`（**不加会被 `tests/test_stuck_events.py:126-129` 判红** —— 该测试正是「新事件必须登记预算」的闸） |
| `src/web_server.py:1832-1866` | 新增 `elif event_name == "mairui_ztgc":` handler：`subprocess`（`timeout=1500`）+ **默认模式** + 落日志 `logs/mairui_ztgc.log` + **不 raise**（观察层） |
| `src/data/market/limitup_pool_mairui.py:52-115` | 反爬可观测：配额账本 + 时间锁（见 1.5） |
| `src/data/market/limitup_pool_mairui.py:249,300-321` | `_quota_bump(1)` 接入请求循环；`main()` 加锁 / 配额闸 / `finally` 释放 |

**注入点选择的实测依据**（不是拍脑袋）：`scheduler._tick` **每个事件独立线程派发**（`scheduler.py:436-440`
`threading.Thread(target=_dispatch, daemon=True)`），故 handler 阻塞不会推迟 `evening`(20:00)。
`mairui_ztgc` 排在 `zzshare_semantic`(18:30) 之后的 18:40：不与 `post_market`(15:05~，实测可达 19:22，
见记忆 `finagent-restart-window-unbounded`) 争写高峰。

### 1.5 反爬 / 配额可观测（任务要求「确认现状」）

**改造前现状（我通读 `limitup_pool_mairui.py` 全文确认）**：

| 项 | 现状 |
|---|---|
| 429 处理 | ✅ **已实现且分类正确**：`HTTPError` 分支读 `Retry-After`，无该头 ⇒ 打印「配额耗尽/封禁, 延后到次日配额重置, 勿短时间强拉」（`:186-192`） |
| 批上限 + 节流 | ✅ 默认 `--limit 400` + `time.sleep(1.0)`（`:182`） |
| 幂等续跑 | ✅ `INSERT OR REPLACE` + `done` 集合过滤 |
| **配额计数** | ❌ **不存在** —— `grep -n -iE "quota\|配额\|500"` 全文只有 **docstring 3 行 + 注释 1 行**，**无任何运行时计数**。即「用到 429 才知道今天满了」 |
| **并发锁** | ❌ **不存在** —— 全文无锁；记忆记的 09-19 并发事件无防护 |

**新增（均为**加法**，且**任何异常一律放行** —— 可观测性不得成为新的故障点）**：

- `_quota_bump()` / `_quota_used()`：每请求 +1，落 `logs/mairui_quota.json`（保留 14 天）。
  ⚠ **诚实标注**：它只记**本采集器**用量；`scripts/_probe_mairui_*.py` 等探针不走这里
  ⇒ 它是**下限不是总量**，源码注释里明写了这条（`:44-46`），免得将来有人把 `requests<500` 读成「还有额度」。
- 起始/结束打印 `配额账本今日已用 N/500`；**`used >= 500` 直接不发起请求**（反正必 429，白烧一次额度）。
- `_acquire_lock()`：时间锁（`logs/.mairui_ztgc.lock`，**新鲜阈值 30min**）。
  **刻意不用 `tasklist` 判活** —— 记忆 `env-tasklist-unreliable` 记了 tasklist 三次误报「无进程」其实在跑。
  陈旧锁（>30min）自动失效 ⇒ **不会永久卡死采集**（有自证，见 1.6 D）。

### 1.6 自证原始输出（`scripts/_verify_mairui_guard_0919.py`，13:10 实跑）

拿**已知坏样本**喂给新守卫，亲眼看见它响（记忆 `work-style-guard-must-fail-on-known-bad`）。
⚠ 全程 **不碰生产库、不发 HTTP**：`update()` 被替换成记录器。

```
阈值: _LOCK_STALE_SEC=1800s  _QUOTA_LIMIT=500

--- [A 坏样本·新鲜锁(并发)] update 调用 0 次; 输出=拒跑
      | [锁] 已有另一路 mairui 采集在跑(锁 <30min) → 本次跳过。并发会双倍烧 500/天 配额, 且 429 后当日不可续。
      | [结果] {'skipped': 'locked'}
      锁文件跑完还在吗: True          ← 正确: 拒跑方**不得**删别人的锁
    期望 update=0 且拒跑 → PASS

--- [B 坏样本·账本已满 500] update 调用 0 次; 输出=拒跑
      | [开始] mairui 涨停池采集 默认增量续跑 | 配额账本今日已用 500/500(仅本采集器计数, 不含探针)
      | [配额] 今日账本已到上限 500 → 不发起请求, 等次日重置(幂等可续)
      | [结果] {'skipped': 'quota_exhausted', 'used': 500}
    期望 update=0 且拒跑 → PASS

--- [C 好样本·无锁 + 账本 0] update 调用 1 次; 输出=放行
    期望 update=1 且放行 → PASS

--- [D 误导样本·陈旧锁(31min > 30min)] update 调用 1 次; 输出=放行
      | [锁] 陈旧锁(31.0min) → 视为失效, 继续
    期望 update=1 且放行(陈旧锁必须自失效, 否则锁会永久卡死采集) → PASS

总判定 = 全部 PASS (rc=0)
```

**未自证的部分（诚实标注）**：采集器的**端到端 429 路径本轮未重跑** —— 真跑会写
`market_data.db` 并烧 500/天 配额。该路径的代码未被我改动（我只在其**外围**加了节流计数与闸），
历史实证见记忆 `finagent-mairui-source`「429 分类定案(2026-09-15)」。

### 1.7 落地件（**已写盘，未注册**）

| 文件 | 说明 |
|---|---|
| `mairui_task.bat` | 纯 ASCII（**0 个非 ASCII 字节**，13:14 实测）+ `-u`（unbuffered ⇒ 日志 mtime 可信）+ 失败写 `logs/mairui_ztgc.log` |
| `register_mairui_task.ps1` | 纯 ASCII（**0 个非 ASCII 字节**）；`-Daily 18:40` + `-StartWhenAvailable` + `-ExecutionTimeLimit 30min` + `-MultipleInstances IgnoreNew`；`-Remove` 支持卸载；**头部明写「勿与 scheduler 同挂」**。PowerShell AST `ParseFile` **0 error**（13:14 实测） |

> ⚠ **自证时抓到我自己的一处缺陷**：`mairui_task.bat` 首版在 REM 里带了 3 个非 ASCII 字节
> （`test段` 的「段」，offset 949-951）—— **正是该文件头部警告的 GBK 解析陷阱**。
> 已改为 `test window`，复测 **0 非 ASCII 字节**。记录于此：`backup_task.bat` 的教训是
> **checksum 式自查**（`od`/字节扫描）才能兜住，肉眼看 REM 是看不出来的。

---

## ② 长跑进程存活哨兵

### 2.1 枚举：长跑抢拉/回补 job（脚本 + 日志）

**枚举口径**：`ls scripts/pull_*.py pull_*.py backfill_idle.py backfill_money_flow_sina.py collect_concept_boards_ths.py backfill_fund_holdings_2016.py scripts/backfill_minute.py scripts/backfill_market_cap.py src/data/market/limitup_pool_mairui.py`（13:13 实测，10 个脚本）。
**日志基数**：`ls scripts/_*.log` = **24 个**（13:12 实测）；`ls scripts/_*.err*` = **9 个**。
**库里另有 20 个 `*.log`**（全仓 `glob` 扫描 = **114 个文件**，13:04 实测）。

哨兵表登记的 **8 个 job**（每个都有脚本 + 产物 + 日志三要素，无「凭印象」项）：

| # | job | kind | 脚本 | 日志 | **产物(marker)** |
|---|---|---|---|---|---|
| 1 | `mairui_ztgc` | td | `src/data/market/limitup_pool_mairui.py` | `logs/mairui_ztgc.log`（**本次新建**） | `limitup_pool_mairui.trade_date` |
| 2 | `futures_daily` | td | `scripts/pull_all_futures.py` | `scripts/_pull_all_futures.log` | `futures_daily.trade_date` |
| 3 | `futures_minute` | cal | `scripts/pull_all_futures_minute.py` | `scripts/_pull_all_futures_minute.log` | `futures_minute.collected_at` |
| 4 | `money_flow_sina` | cal | `backfill_money_flow_sina.py` | `backfill_money_flow_sina.log` / `weekend_pipeline.log` | `_sina_mf_progress.updated_at` |
| 5 | `concept_boards_ths` | cal | `collect_concept_boards_ths.py` | `concept_board_ths.log` | `_concept_board_progress.updated_at` |
| 6 | `fund_holdings` | cal | `backfill_fund_holdings_2016.py` | `fh_hybrid_10yr.log` | `_fund_holdings_progress.updated_at` |
| 7 | `market_cap` | cal | `scripts/backfill_market_cap.py` | 无（handler 内 subprocess） | `_market_cap_progress.updated_at` |
| 8 | `minute_bars_sina` | dormant | `scripts/backfill_minute.py` | 无 | `_backfill_progress.updated_at` |

**三个实测实例（任务的出发点）—— 全部复核过原始证据**：

| 实例 | 原始证据 | 时刻 |
|---|---|---|
| ① itick token 401 后**空转** | 记忆 `env-tasklist-unreliable` 09-19 实例：日志停滞 49min，而 DB `itick_daily.MAX(collected_at)` 2 秒前刚写 | 09-19 00:50 |
| ② tqsdk 分钟线死在 `6/79` | **`scripts/_min_run2.out.log` 末行 = `[15:28:15] [6/79] sc sc 1104053 根`**，mtime **2026-09-17 15:28:15**，无 traceback、无收尾行；查证时刻 09-19 13:04 ⇒ **冻结 45.61h**。同一轮也出现在 `scripts/_pull_all_futures_minute.log`（多轮 append，09-19 13:02 另起一轮） | 09-17 15:28 |
| ③ 其它长跑日志 | `scripts/_*.log` = 24 个，其中 `_min_run*.out.log`(2) / `_itick_run*.out.log`(2) / `_pull_all_futures*.log`(2) 等均为「重定向 + 无收尾行」形态 | 09-19 13:12 |

> ⚠ **顺手核销一个我自己的怀疑**：`_sina_mf_progress` 停更 2.06h + 日志停在 09:00 ⇒ 一度像是「死在半路」。
> 核 `weekend_pipeline.log`：`[2026-09-19 11:03:50] STEP 0: backfill OK` + 已进入 `STEP 1/3: full model retrain`
> （PID 2828 存活）⇒ **它跑完了，不是死了**。这正是哨兵必须区分「完成」与「停摆」的实证（见 2.3 D 档）。

### 2.2 判活口径：**产物优先，日志 mtime 只报告**

**主信号 = DB 的 `MAX(marker)` 是否推进**，理由三条（全部有实测依据，写进脚本 docstring）：

1. **块缓冲会让日志 mtime 撒谎**：`env-tasklist-unreliable` 09-19 实测 —— itick PID 12768 命令行**无 `-u`**，
   日志停 49min，而库 2 秒前刚写。⇒ 单独看 mtime 会**误判「卡住」**。
2. **多轮 append 会让 mtime 指向另一轮**：`_pull_all_futures_minute.log` 一个文件里既有 09-17 死在 6/79 那轮、
   也有 09-19 正在跑那轮 ⇒ 只看 mtime 得出**完全相反**的结论。
3. 同条记忆的铁律：「**想判活，最可靠的是查该任务的落盘产物**」。

**日志只用于两件事**（都不判活）：① 提供**完成证据**（`完成:` 收尾行）；② 报告里给人看的旁证。

**跨轮 append 的第二个坑**：完成标记只在**最后 3 条非空行**里找（`DONE_TAIL = 3`）。
翻遍全文会把**上一轮**的 `完成:` 当成这一轮的。

### 2.3 严重度四档（这决定它是传感器还是噪声源）

| 档 | 条件 | 退出码 |
|---|---|---|
| `DONE` | `cal` job 且日志尾部命中完成标记 | 不计入 FAIL |
| `OK` | marker 在容差内 | — |
| `STALLED` | marker 超容差 **且该 job 声明了完成标记**却没打出来 ⇒ 「这轮没跑完」 | **rc=1（--strict）** |
| `STALE?` | marker 超容差 **且未声明完成标记** ⇒ 只报事实，**不判缺陷** | 不计入 FAIL |
| `DORMANT` | 一次性批量，无持续生产者（**设计如此**） | 不计入 FAIL |
| `NODATA` | 库/表/列读不到 ⇒ **fail-loud** | **rc=2** |

**两条防误报的设计，各有一个真实标本（都不是假想）**：

- **`DORMANT`**：`_backfill_progress` 7184 行里 **6858 行** `last_date=2026-09-07`，`updated_at` 全落在
  `09-07 21:09 → 09-08 03:18`（13:06 实测）⇒ 是**跑完的一次性批量**，不是「死了的抢拉」。
  判它 FAIL 就是 `freshness_sentinel` docstring ② 警告的「把设计当缺陷」。
- **`DONE` 只对 `cal` 生效（`td` 绝不短路）** —— **这是我在自证时抓到并修掉的一个真缺陷**：
  首版写成 `elif done:`，结果 `futures_daily` 被一个 **09-17 的旧** `完成:` 洗白成 DONE。
  `td`（每日生产者）用旧完成标记短路 = **假阴性**，而「每日 job 悄悄不跑了」**恰恰**是本哨兵存在的理由
  （348 天断层就是这么来的）。改法：`elif done and j["kind"] == "cal":`（`scripts/longrun_sentinel.py:232`）。

**容忍度取值（按实测，不凭印象）**：`td` 均为 **1 交易日**（T+1 定稿）；`futures_minute` **12h**
（实测 ~5min/品种，12h 是 100× 余量，远小于 45.6h 那次冻结）；其余 `cal` 均 **26h**（每日 1 次 + 余量）。

### 2.4 patch 清单

| 文件 | 改动 |
|---|---|
| `scripts/longrun_sentinel.py`（新建，**357 行**） | 只读哨兵：8 job × 3 种 kind（`JOBS` 在 `:83`，`evaluate` 在 `:196`）；两个库都 `mode=ro`；`--strict/--json/--now/--root` |
| `tests/test_longrun_sentinel.py`（新建，**192 行 / 11 用例**） | 含 **3 个已知坏/误导样本**（见 2.5） |
| `scripts/check_pending.py:174-213` | 接进 SessionStart 闸，**只报告、不改退出码**（照 `mech-fixes` 的 freshness_sentinel 做法） |

**「不改退出码」的理由**（写在接线处注释里）：哨兵报的 `STALE?`/`DORMANT` 里有「**设计如此**」的类别，
做成阻断闸 = 把设计当缺陷；且「进程死了」≠「该自动拉起」——**自动重启是行为变更，归用户裁**。
`check_pending.py` 的退出码语义（0/1/2）**未改动**（13:08 实跑 EXIT=0）。

### 2.5 自证原始输出（`scripts/_verify_longrun_sentinel_0919.py`，13:09 实跑）

```
① 好样本（产物全部新鲜）        → 退出码 = 0  期望 0  PASS
② 坏样本 = 复刻 09-17 tqsdk 死在 6/79（marker 09-16 00:00, 日志无收尾行）
   !!ST 1 个**确定的**中途停摆: futures_minute
   --- 退出码 = 1  (期望 1)  PASS
②b 坏样本 = mairui 停更 6 交易日, 但日志里有**上一轮**的 `[完成]`
   [!!ST] mairui_ztgc   limitup_pool_mairui.trade_date
           marker=2026-09-10   停更=6td   容差=1td  日志mtime=-0.16h
           ↳ 完成标记命中: logs/mairui_ztgc.log          ← 有旧完成标记
   !!ST 1 个**确定的**中途停摆: mairui_ztgc
   --- 退出码 = 1  (期望 1)  PASS

③ 守卫自证 —— 把 `elif done and j["kind"] == "cal":` 改回 `elif done:`
  修复前版本对同一个坏样本的判定: severity=DONE (done=True)
  修复前版本 stalled 列表 = []
  → 坏版本**漏报**了停摆: PASS（证明回归闸载重）

总判定 = 全部 PASS (rc=0)
```

**③ 是本自证的核心**：它证明 `tests/test_longrun_sentinel.py::test_td_job_stale_despite_old_completion`
不是装饰 —— 把守卫改回坏版本，**同一个坏样本会被漏报**。即「坏版本会响 + 好版本不响」两条同时成立
（记忆 `work-style-guard-must-fail-on-known-bad` 的收工判据）。

另有 3 条非「坏样本」但同样载重的断言：
`test_log_mtime_stale_but_product_fresh`（日志 mtime 5h 旧 + 产物新鲜 ⇒ 必须 OK，挡块缓冲假阳性）、
`test_finished_cal_job_is_done_not_stalled`（已收尾 job 永久停更 ⇒ 不得 STALLED）、
`test_missing_table_is_nodata`（缺表 ≠ 表空 ⇒ NODATA，不静默当 OK）。

### 2.6 生产实跑（13:08，真实两库）

```
✅ mairui_ztgc         limitup_pool_mairui        停更=0td      OK
✅ futures_daily       futures_daily              停更=0td      OK
✅ futures_minute      futures_minute             停更=0.0h     OK
🏁 money_flow_sina     _sina_mf_progress          停更=2.1h     DONE
🏁 concept_boards_ths  _concept_board_progress    停更=156.8h   DONE
🏁 fund_holdings       _fund_holdings_progress    停更=87.6h    DONE
✅ market_cap          _market_cap_progress       停更=1.39h    OK
💤 minute_bars_sina    _backfill_progress         停更=273.9h   DORMANT
**!!ST 0 个确定的中途停摆 / ?? 0 个无标记可判 / NODA 0 个读不到 / EXIT=0**
```

**命中 0 个 STALLED —— 这是正确结果，不是哨兵没生效**：13:06 实测 `futures_minute.MAX(collected_at)`
= `2026-09-19T13:06:08`（PID 1428 正在跑），三个 DONE 也都核过收尾行。哨兵的有效性由 2.5 的注入式自证保证。

---

## ③ 判据 / 口径声明（供复核）

- **只读**：哨兵两个库都 `file:...?mode=ro`（`uri=True`）；本任务**未对任何生产库执行写语句**
  （唯一「写」是 `logs/mairui_quota.json` / `logs/.mairui_ztgc.lock`，且只在自证脚本的**临时目录**里产生）。
- **不打印密钥**：全文与所有新增代码**不读、不打印** `MAIRUI_LICENCE`（采集器 `_load_lic()` 原样未动；
  本文件与脚本**无任何** licence 片段，含前缀/后缀/掩码）。
- **不做 git 写**：本任务**未执行**任何 git 写操作。
- **无未抽验断言**：本文所有「实测」均为本次会话亲自跑出的原始输出；引用他人结论处均标出
  「记忆库已查」/「设计文档已查」+ 路径。
- **比率/分母**：§1.1「9 处引用」的分母 = `grep -rn "limitup_pool_mairui" --include=*.py|*.bat|*.ps1`（13:12），
  且已按「写入点 1 处 vs 非写入引用 9 处」拆分（**比对一个值前先确认比的是同一个对象**）。
- ⚠ **`docs/evidence-20260919-mech-fixes.md:16,267` 的 `498 passed` 是 12:4x 的历史记录**，
  本轮实测为 **509**（+11 = 本任务新增用例）。**我没有改它** —— 那是当时的事实，改它等于篡改历史
  （同 `work-style-tier-not-delete`）。`doc_consistency_check.py` 不把它当活声明点（13:11 实跑 rc=0）。
- **`lessons-taxonomy.md` 的 3 处数字是跑 `--fix` 改的，不是手改**：本任务新增 1 条 `work-style-*`
  记忆 ⇒ 事实源 `work-style-*.md` 计数 29→30 ⇒ 该文件 3 处**活声明**（`:16` / `:115` / `:629`）失配。
  跑 `doc_consistency_check.py --fix`，**diff 实测只有 3 个数字 29→30，无其他字节变化**（13:19），
  复扫 rc=0。三处均经人工确认是**活声明**而非历史行（历史行带「(当时)」措辞，检查器不认）。

---

## ④ 不执行的项（外部动作，等你 / 用户）

| # | 动作 | 为什么不由我做 | 具体命令 / 判据 |
|---|---|---|---|
| **E1** | **重启 `web_server`** | 会**杀掉**正在跑的 `post_market`/长跑子进程；且 15:05-16:00 **无干净窗口**（记忆 `finagent-restart-window-unbounded`） | 建议**盘前或非交易日**重启。重启后 `mairui_ztgc` 才会被 `SCHEDULE` 加载。已记入总账 **A14** |
| **E2** | **创建计划任务**（仅当 E3 触发） | **创建计划任务 = 外部动作**，你明确要求「出方案+脚本，不执行」 | `powershell -ExecutionPolicy Bypass -File register_mairui_task.ps1`；卸载加 `-Remove` |
| **E3** | （判据，非动作）决定要不要切 schtasks | 需要 ≥2 个交易日的 `/api/health` 观测数据才能判 | `events_status.mairui_ztgc` 连续 ≥2 交易日 `failed`/`skipped` ⇒ 启用 E2（**勿与 scheduler 同挂**） |
| **E4** | **补 14 个缺口交易日**（`2025-05-23 → 2025-06-12`） | 需**写库** + 烧 14 次配额；red line 要求我「只读」 | 无需手动：`mairui_ztgc` 首跑（默认模式）自动补。若想立刻做：<br>`C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe -X utf8 -m src.data.market.limitup_pool_mairui` |
| **E5** | 把 `futures_minute` 抢拉补完（88 品种，当前 ~24 有数据） | 属他人/既有长跑任务，非本任务范围 | 现在有哨兵盯着：中途死了会在 SessionStart 报 `STALLED` |

**本任务**未做**的事（明列）**：未重启任何服务 · 未注册任何计划任务 · 未写任何生产库 ·
未跑 git 写 · 未跑采集器（避免烧配额/写库）· 未改 `paper_broker`/`trading_daemon`/`execution_*` ·
未对 `scheduler` 的退出码语义或 `check_pending` 的 0/1/2 语义做任何改动。
