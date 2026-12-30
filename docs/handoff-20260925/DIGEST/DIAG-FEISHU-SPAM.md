# DIAG-FEISHU-SPAM —— 飞书「疯狂推消息」只读诊断

> 分片：`DIAG-FEISHU-SPAM` · 只读 · 未改任何代码/配置 · 未启停进程 · 未真发飞书
> 普查日：2026-09-25（中秋休市，周五）· 工作目录 `C:/Users/<USER>\finagent`
> ⚠ **重要前提**：本题在我诊断期间（13:05-13:07）**已被另一分片修好并提交**
> （`967cb1f` 代码 + `5731a35` 账本 W24/W25）。本报告 = **独立复核 + 增量**，
> ⛔ 不是「新根因」。我的结论与 W24 **一致**，独立性见 §3.3 / §5①。

---

## §0 一句话判

- **根因**：`_check_minute_heartbeat`（`src/web_server.py:1436`）的「交易时段」判据
  **只挡周末、不挡节假日** —— `if now.weekday() >= 5:  # 周末不查`（`:1444`）。
  2026-09-25 是**周五**（`weekday()==4`）⇒ 不返回 ⇒ 按**钟点**判「盘中」⇒ 当日
  `minute_bars` **0 行**（休市，本就该 0）⇒ 判「采集停摆」⇒ `get_notifier().send()`
  推飞书，去重 600s ⇒ **每 10 分钟一条**。
- **现在还在推吗**：**不再推**。修复已上生产（`:1456` 新增「休市日不查」守卫，进程
  13:06:31 重启）。我实测 **13:06:31 → 13:16:19 共 0 条**，而同一窗口内
  `minute_bars` 当日仍 0 行、时钟仍在「盘中」——**同样的输入，上午 11 条，现在 0 条**。
- **最小止血动作**：**无需新增**（已止血）。唯一**新增**建议：`SERVERCHAN_SENDKEY`
  通道在间歇性 400（§3.4），该通道静默失效，**但不影响飞书送达**。

---

## §1 发送者清单（全仓飞书出口）

**唯一网关**：`src/utils/notify.py:50 class Notifier` / `:136 def send()`
（`send()` 一次调用最多打 5 条腿，全部 `except` 吞掉，永不抛）

| 腿 | 符号 | 凭据键（`.env` 实测值长度） | 今日是否活 |
|---|---|---|---|
| 钉钉 webhook | `notify.py:146` | `DINGTALK_WEBHOOK` = **空(0)** | ✗ 未调用 |
| 飞书 webhook | `notify.py:154` | `FEISHU_WEBHOOK` = **空(0)** | ✗ 未调用 |
| **飞书 App API** | `notify.py:161 _send_feishu_api` | `FEISHU_APP_ID`(20)+`APP_SECRET`(32)+`MOBILE`(11) | ✅ **用户收到的就是这条** |
| 企业微信 | `notify.py:165` | `WECOM_WEBHOOK` = **空(0)** | ✗ 未调用 |
| Server酱 | `notify.py:172` | `SERVERCHAN_SENDKEY`(34) | ⚠ 见 §3.4（400） |

**`send()` 的 23 个调用点**（`grep -rn "get_notifier()\.send"` 全库）：
`web_server.py` 18 处 · `trading_daemon.py:3141`（止损/止盈，per-symbol 600s 冷却）·
`orchestrator.py:2491`（每日简报）· `factor_pnl_tracker.py:551` · `structural_validator.py:415`。

**今日唯一周期性的那一个**：
- 发送者：`web_server.py:1503` 标题 `分钟采集停摆告警`（在 `_check_minute_heartbeat` 内）
- 触发者：`_health_monitor`（`web_server.py:1510`）的 `while True: _time.sleep(30)`（`:1514`）
  → `_check_minute_heartbeat()`（`:1577`）
- 触发条件：`weekday()>=5` 否 **且** 钟点在 09:30-11:30 / 13:00-15:00 **且** 不在
  冷启动豁免窗（≤09:40 / 13:00-13:10）**且** `minute_bars` 当日无 `COUNT(*)>5000` 的
  时间戳 **且** 距 `last_alert` ≥ 600s
- 消息模板（代码渲染，非实测截获）：
  ```
  标题: 分钟采集停摆告警
  正文: {today} {HH:MM} 盘中 {gap_desc}, 最近全宇宙快照 {last_ts} — 检查 web_server/daemon 是否存活
  → 2026-09-25 09:40 盘中 今日无全宇宙快照, 最近全宇宙快照 None — 检查 web_server/daemon 是否存活
  ```
  ⚠ 正文里**没有任何纸面交易字样** ⇒ 见 §6 第 3 条。

**多通路检索记录**（⛔ 用于支撑「只有这一个出口」）：
① `grep -rn "feishu|FEISHU|Feishu"`（`.py/.bat/.ps1/.json/.md/.yaml`）
② `grep -rn "open.feishu.cn|qyapi.weixin|sctapi.ftqq|oapi.dingtalk"`（**全类型含二进制名**）
③ `grep -rn "requests.post|urlopen|webhook"`（`src/` + `scripts/`，逐条看目标 URL）
④ `grep -rn "\.send("`（排除 smtplib/socket）
⑤ 别名扫描 `def send_message|def push|def alert|push_message` ⇒ **零命中**
⑥ `*.bat/*.ps1/*.vbs` 里 feishu/FEISHU ⇒ **零命中**
⇒ 六条通路都只指回 `src/utils/notify.py`。

---

## §2 因果链（逐跳，每跳给符号名）

1. **调度器判对了**：`scheduler.py:694` `self._mark(event_name, today_str, "skipped", "非交易日")`
   ⇒ 实测 `<EXCLUDED_DATA_ROOT>\database\scheduler_state.json`：
   `pre_market`(09:25:04) / `auction_collect`(09:30:04) / `mid_day`(11:35:07) 全部
   `status=skipped, error=非交易日`。**系统知道今天是休市**。
2. **告警器用不上那个判据**：`web_server.py:1444` `if now.weekday() >= 5: return` ——
   只测周几。`2026-09-25` 是周五 ⇒ `weekday()==4` ⇒ **不返回**。
3. 钟点判据 `web_server.py:1447-1450`：`09:30<=t<=11:30 or 13:00<=t<=15:00` ⇒ 09:40 在窗内。
4. 冷启动豁免 `web_server.py:1451-1452`：`t <= 09:40` 直接 return ⇒ **首条只能在 09:40:00
   之后** ⇒ 实测首条 **09:40:30**（告警日志）/ **09:40:34**（推送日志）。**逐秒吻合**。
5. 查询 `<EXCLUDED_DATA_ROOT>\minute_bars.db`（`web_server.py:1466-1471`）：
   `SELECT MAX(timestamp) ... HAVING n > 5000`，当日 **0 行** ⇒ `last_ts = None`。
6. `_minute_heartbeat_stale`（`web_server.py:1424-1425`）：
   `if last_ts is None: return True, "今日无全宇宙快照"` ⇒ **stale=True**。
7. 去重（`web_server.py:1479`）：`(now - last_alert) < 600 → return` ⇒ **10 分钟一条**。
   ⚠ 存的是 `%Y-%m-%d %H:%M`（截断到分）⇒ 真实间隔略小于 600s（实测 ~589s），与观测吻合。
8. `_health_logger.warning(...)`（`web_server.py:1485`）→ 紧接着
   `get_notifier().send("分钟采集停摆告警", ...)`（`web_server.py:1488`）。
9. `Notifier.send()` → 飞书 App API（`notify.py:161`，成功**静默**）→ Server酱
   （`notify.py:172`，400）⇒ 用户收到飞书，日志留下 ServerChan 的 400。

**为什么停**：`minute_bars` 当日恒为 0（休市 ⇒ 采集不该发生 ⇒ 永远不满足「有快照」）
⇒ 这是**结构性的**，不是抖动 ⇒ 只要「钟点判据 + 无节假日闸」同时成立，就会**整天每 10 分钟一条**。

---

## §3 运行期证据

### 3.1 双日志时间相关（**关键**：证明两条日志是同一次 `send()`）
两条日志互不相同、来源不同 logger，但逐条配对、固定相差 ~4s：

| # | `web_server.log`（`finagent.health`） | `web_server.stdout.2026-09-25.log`（`notify._post`） | Δ |
|---|---|---|---|
| 1 | 09:40:30,420 | 09:40:34 | 3.6s |
| 2 | 09:50:22,302 | 09:50:23 | 0.7s |
| 3 | 10:00:11,963 | 10:00:13 | 1.0s |
| …… | …… | …… | …… |
| 11 | 11:20:22,963 | 11:20:24 | 1.0s |

`send()` 内部的腿序是：飞书 webhook(空)→**飞书 App API(网络往返)**→Server酱(400)。
⇒ 那 ~1-4s 正是「取 token + 发消息」的耗时，**400 必然排在同一 `send()` 的飞书之后**。
⇒ **「推送失败」的行数 = 触发 `_post` 的 `send()` 次数**（此结论仅在本日成立，见 §3.4 ⚠）。

### 3.2 消息样本与时刻
```
2026-09-25 09:40:30,420 [WARNING] finagent.health: Minute collection stalled: 今日无全宇宙快照 (last=None)
2026-09-25 09:50:22,302 [WARNING] finagent.health: Minute collection stalled: 今日无全宇宙快照 (last=None)
2026-09-25 11:20:22,963 [WARNING] finagent.health: Minute collection stalled: 今日无全宇宙快照 (last=None)
```
`web_server.log:3876-3886` 共 **11** 条，**09:40:30 → 11:20:22**。
窗口 = 上午盘 09:30-11:30，减冷启动至 09:40 ⇒ 09:40/09:50/…/11:20 = **恰好 11 条** ✓

### 3.3 跨日差分（**本分片新增**，W24 未给）
| 日期 | 类型 | `Minute collection stalled` | `推送失败` | 窗口 |
|---|---|---|---|---|
| 08-25 | 交易日 | 5 | 0 | 13:38→14:55 |
| 08-26 | 交易日 | 13 | 0 | 09:41→14:56 |
| 09-01 | 交易日 | 11 | 0 | 09:40→11:20 |
| 09-03 | 交易日 | 23 | 0 | 09:40→14:50 |
| 09-04 | 交易日 | 23 | 0 | 09:40→14:56 |
| 09-07 | 交易日 | 11 | 0 | 09:40→11:20 |
| 09-21 | 交易日 | 2 | 0 | 10:12→15:05 |
| 09-22 | 交易日 | **0** | 0 | — |
| 09-23 | 交易日 | **0** | 0 | — |
| 09-24 | 交易日 | **0** | 1（19:46） | — |
| **09-25** | **休市** | **11** | **11** | **09:40→11:20** |

判读（⛔ 不过度外推）：
- 09-25 是本表中**唯一**「`last=None` 占满且窗口恰为 09:40→11:20 满 11 条」的休市日。
- ⚠ **09-01 / 09-07 也是「11 条 + 全 `last=None`」，但它们经 `trading_calendar.json`
  实测是【交易日】** ⇒ 那两天是**真停摆**（告警**判对了**）⇒ **不能**拿「11 条」当休市指纹，
  必须连 `trading_day` 一起看。这正是 W24 之外我加的一层对照。
- 09-03/09-04 的 23 条含 `last=None` 只占 7/3 条 ⇒ 不同形态（真停摆 + 恢复后再次停摆）。

### 3.4 ⚠ ServerChan 通道间歇 400（**本分片新增**，与飞书无关）
- `.env` 实测（**只报长度，未打印任何值**）：`FEISHU_WEBHOOK=空(0)` ·
  `DINGTALK_WEBHOOK=空(0)` · `WECOM_WEBHOOK=空(0)` · `SERVERCHAN_SENDKEY` len=**34** ·
  `FEISHU_APP_ID` len=20 · `FEISHU_APP_SECRET` len=32 · `FEISHU_MOBILE` len=11。
- ⇒ `send()` 里 `_post` 的**唯一**可能调用者是 Server酱（`notify.py:172`）
  ⇒ **每一条「推送失败: HTTP Error 400」是 Server酱失败，不是飞书失败**。
- ⚠ **诊断陷阱**：`_post`（`notify.py:181-190`）**只记异常、不记 URL** ⇒ 该行读起来
  像「飞书推送失败」。⚠ 连 `967cb1f` 的提交信息也把这 11 条当作「推了 11 条飞书」的
  证据 —— **计数方向是对的**（同一 `send()`），但**那条行本身是 ServerChan 的腿**。
- ⚠ **间歇性（未核）**：09-24 09:25 晨报 `send()` 报「成功」且**当日此时无 400**，
  同日 19:46 才 400 ⇒ **不是永久性配置错误**（否则晨报也该 400）⇒ 疑似配额/限流/内容，
  **我没有实证** ⇒ 标未核。⇒ 因此 §3.1 那条「行数=次数」的等价**只对 09-25 成立**，
  不可外推（准则 [16]：代理量两个方向都可能骗人）。
- 影响面：Server酱→微信 通道**静默失效**；飞书 App API 不受影响。

---

## §4 候选修法

### ① ⛔ 已落地（不是我做的，2026-09-25 13:05 队友所改）
`src/web_server.py:1454-1461`，在周末判据**之后**插入：
```python
try:
    _sched = _scheduler_instance
    if _sched is not None and not _sched._is_trading_day(now.date()):
        return
except Exception as _e_cal:
    _health_logger.debug("Minute heartbeat: trading-day check unavailable: %s", _e_cal)
```
- **会不会改变正常交易日的现有行为**：**不会**。交易日 `_is_trading_day` 返回 `True`
  ⇒ `not _sched._is_trading_day(...)` 为假 ⇒ **完全不进新分支**，后续逻辑逐字不变。
  我实测今日 `/api/trading_day` = `{"is_trading_day": false, "source": "Sina交易日历",
  "next_trading_day": "2026-09-28"}` ⇒ 走的是**日历**而非周几兜底。
- **判据（我独立复核）**：进程 `46072`（13:06:31 启动，**晚于 13:05 的改动**）持有
  `:8888`，`/api/health` 回 `health.last_check = "13:15:01"` ⇒ 监控线程**活着在跑**；
  同一时段 `minute_bars` 当日 **0 行**、时钟 13:15 在「盘中」—— **告警 0 条**。
  对照上午同条件 **11 条** ⇒ **接线≠生效已排除**（准则 [09]）。

### ② 备选（⛔ **不建议**，W25 已论证为「反向优化陷阱」）
换用 `src/utils/calendar.py:132 TradingCalendar`（磁盘 JSON `<EXCLUDED_DATA_ROOT>\trading_calendar.json`，
实测 8797 条 / 1990-12-19→2026-12-31 / **不走网络**）——表面更健壮。
⛔ **错的**：调度器按 `TradingScheduler._is_trading_day` 判「采集该不该发生」；两者不一致时
告警会被压掉 ⇒ **真停摆被静默**。⭐ 我独立确认了 W25 的前提：**今天日历取到了**
（`/api/trading_day` 的 `source` 是 `Sina交易日历`，非 `周末推算(非精确)`），
且本仓其余 5 个使用点也一致。⇒ 告警必须键在与采集**同一个**判据上。

### ③ 「该不该在非交易日整个跳过」
**该**，且 **⛔ 不需要自造工具** —— 本仓已有两个：`scheduler.py:755
TradingScheduler._is_trading_day`（W25 的 #2，带 20s 硬超时 + 600s 退避 + 只缓存成功答案）
与 `calendar.py:132 TradingCalendar`（#1，磁盘缓存）。已复用 #2，理由见 ②。

### ④ 本分片**新增**的一条（低severity，同类未修）
`src/web_server.py:1404 _post_market_active` 的 docstring 逐字写「兜底 15:00-16:00 硬窗口
（**仅交易日**）」，而实现 `:1409` **同样只挡周末**。后果：休市日 15:00-16:00 会被当作
「盘后流水线活跃」，使 `_health_monitor` 的 `stopped_stale` 分支不重启已停的 daemon。
**不推送任何消息** ⇒ 与本次投诉无关，且当日 `post_market` 本就 skipped。
**判据**：`grep -rn "weekday()" src/` 共 21 处，其中「用周几替代交易日」的共 4 类
（`:1409` 本条 · `:1444` 已修 · `:392` 自声明不精确见 §5① · `trading_daemon.py:267` 退避兜底，
其主路径 `:449` 今日实测正确 ⇒ `status=non_trading_day`）。

---

## §5 四处核查

### ① 被疑对象**自己声明的规矩**（逐字）
- `_check_minute_heartbeat` docstring（`web_server.py:1438`）逐字：
  「**盘中守护: 交易时段内若全宇宙分钟采集停摆(>12 分钟无快照), 告警。**」
  ⇒ 它声明的适用域是「**交易时段**」，实现只排除了周末 ⇒ 今日行为
  **违反它自己声明的规矩** ⇒ **是真缺陷，⛔ 不是「设计如此」**。
- `docs/backlog-master-20260917.md:4238`（**既有裁决**）把 `_check_minute_heartbeat`
  判为「**有界（判为不是此类）** …仅交易时段 + 10 分钟去重」，
  `:4067` 另有「⇒ **降级，不是 N10 类**」。⇒ 项目**早已裁定**：**10 分钟去重是有意的**。
  ⚠ 因此今日缺陷**只**在「交易时段」这个**谓词实现不全**，**⛔ 不在去重** ⇒ 别动去重
  （`967cb1f` 也没动，正确）。
- `_check_trading_day`（`web_server.py:391-395`）返回 `"source": "周末推算(非精确)"`
  ⇒ **自己声明了不精确** ⇒ 按「**设计如此**」记，⛔ 别当缺陷改（它只在 Sina 日历失败时兜底，
  且是 API 响应、不推送）。
- `_post_market_active`（`:1404`）：docstring 声明「仅交易日」但实现只挡周末（见 §4④）。

### ② 设计文档
`grep -rn "飞书|feishu|feishu|通知|notify" docs/*.md` 命中 20+ 条，关键三条：
- `docs/ARCHITECTURE.md:173`：`notify`(飞书/钉钉/企微/Server酱) —— 只列模块，无行为契约。
- `docs/backlog-master-20260917.md:4238` / `:4067`：见上，**已判有界/已降级**。
- `docs/_recon/recon-feishu-chain.md`（= 记忆 `finagent-feishu-briefing-rootcauses.md`）：
  **8 条根因全是「简报内容质量」**（均涨口径 / STRONG_BULL / 7071 分母 / ✅BUY 自夸 …），
  ⛔ **与本次「刷屏」不是同一主题** ⇒ **无需合并**，但提醒：命名撞车，别把两者混为一谈。
⚠ **未找到任何文档声明「节假日照推」** ⇒ 本次无「设计如此」依据。

### ③ 记忆库
`grep -rln "飞书|feishu|FEISHU" ~/.claude/projects/C--Users-<USER>/memory/` ⇒ 命中 6 个
非索引文件：`finagent-feishu-briefing-rootcauses.md`（内容质量 8 条，见上）·
`finagent-feishu-morning-briefing-wiring.md` · `finagent-morning-briefing-fix.md` ·
`finagent-evening-report-fix.md` · `finagent-minute-collector-fix.md` ·
`finagent-machine-sleep-root-cause.md`。**无一条**涉及「节假日误报停摆」⇒ **不构成重复**。
⚠ `MEMORY.md` 自述 **394 个记忆中 182 个未入索引** ⇒ 上表为 grep 六条通路的结果，非「全量已读」。

### ④ 引用
全部给**符号名（文件:行）**，行号仅作附注。⚠ 本文件行号是 **13:16 的快照**，且该文件
13:05 刚被改过（修前 `send` 在 `:1488`，修后 `:1503`）⇒ **引用请以符号名为准**。

---

## §6 未核清单（⛔ 不把「我没找到」写成「没有」）

1. **运行时到底哪条 `_post` 腿在 400**：我只能证明 `.env` 三个 webhook **值长度为 0**。
   ⚠ `load_dotenv` **不覆盖**已存在的 OS 环境变量 ⇒ 若运行进程从环境继承了非空值则不同。
   **我没有直读进程 env** ⇒ 未核。
2. **ServerChan 400 的机制**（配额？限流？内容长度？）—— 只见现象，**未核**。
3. **⭐「纸面交易信息」——今日实测【不存在】任何纸面交易推送**：
   - `sim_orders`：`MAX(placed_at) = 2026-09-14T09:31:05`，**今日 0 行**
   - `sim_trades`：今日 **0 行** · `sim_positions`：**0 行**（全表）
   - `pending_orders`/`exec_orders` 未逐日核（今日无对应调度事件）
   - 今日 `pre_market`/`auction_collect`/`mid_day` 全部 `skipped(非交易日)`
   - 今日 stdout 全 36+ 行里，**唯一的告警文本是停摆告警**，正文无「纸面」字样
   ⇒ **今日飞书内容只有那 11 条停摆告警**。用户所说「纸面交易信息」**要么**来自**更早的
   交易日**（晨报/晚报/执行轨真金指令含持仓与盈亏，属**预期**行为），**要么**是对告警的概括。
   **两种读法我都未能证实** ⇒ 标未核；⛔ 我不写成结论。
4. **下午场是否还会推**：我只观察到 13:06:31→13:16:19 的 **0 条**（≈10 分钟）。
   按修复逻辑应**整天为 0**，但 15:00 之前我无法给更长窗口 ⇒ 部分未核。
5. **`web_server.log` 今日 11:20 后无任何行**：`mtime = 11:20`，文件未轮转（无 `.1`）。
   我只解释了「11:20 后上午窗关闭 ⇒ 应停」，13:06 重启后**确实**重新开始写（实测 13:15 有
   新 stdout 行）⇒ 中间无写入属正常，**但未逐条证明**。

---

## §7 我认为你（lead）判断错的地方

1. ⚠ **「飞书疯狂推消息给我，纸面交易信息」里的「纸面交易信息」与证据不符**（§6 第 3 条：
   今日 `sim_orders`/`sim_trades`/`sim_positions` 全 0，调度事件全 skipped）。
   若把「纸面交易信息」当成**今日**刷屏的组成部分去排查，会追错方向 —— 正确的两分法是
   「**今日 = 纯停摆误报**（无纸面内容）」vs「**往日 = 简报含持仓**（预期）」。
   我没有见到你的原始判断，只能就转述说；这句**建议改写**。
2. ⚠ **不要再把它当待办**：根因在 **13:05-13:07 已被另一分片修好并提交**
   （`967cb1f` + `5731a35` 账本 W24/W25，且 W24 自带三向自证与生产验证）。
   本报告是**独立复核**，⛔ 请勿记成「新根因」或「又发现一次」。
   ⚠ 我的独立性与 W24 的差别**仅**在：跨日差分表（§3.3 新增 09-01/09-07 两个
   **交易日**对照 ⇒ 证明「11 条」本身**不是**休市指纹）· 双日志 4 秒配对（§3.1）·
   `_post` 只可能是 ServerChan（§3.4）· `_post_market_active` 同类未修（§4④）。
3. ⚠ **W24 的证据链有一处措辞需订正**（不是结论错）：把 11 条
   「推送失败: HTTP Error 400」直接描述为「推了 11 条飞书」的证据 —— **计数对**
   （同一 `send()`），但那 11 条**本身**是 **ServerChan** 那条腿在 400（§3.4）；
   飞书那条腿在同一 `send()` 里是**静默成功**的。建议以后引用时写
   「心跳告警 11 条（`finagent.health`）」+「ServerChan 腿失败 11 条」两条，别混。
