# 2026-10-08 盘后链停摆 —— 机制已证到「watchdog 重启环」，根因未证

> 起因：新鲜度哨兵 2026-10-08 报 `rc=3`（【新增】停摆）⇒ 我 2026-10-09 凌晨查它。
> 本件只**报告**，⛔ 不改任何机制（MECH_FROZEN）。
> ⚠ 用户 10-08 已批：「只补源侧可取回的表（不补状态快照类）」⇒ **状态快照类停在 09-30 是预期残留**，
> 见 §5；本件要补的是**机制**那一半。

> ⚠⚠ **2026-10-09 05:0x 自纠（先读这一段，再读 §4）**：
> 我把 §4 写成「本件的主要增量 / **新**的结构性发现」—— ⛔ **错了**。
> ⭐ **总账 `77` 那一格（`docs/backlog-master-20260917.md`，编号行与表行 `D3` **两处都有**）
> 早在 2026-10-09 00:52 就逐字记了同一条**，而且比本件更精确**：
> 它引的是 `scripts/watchdog_probe.py:69-71` 的 `if not ok: return EXIT_HANG` **排在盘后判定之前**，
> 并给了**喂靶实测的退出码表**（rc=2 ／ `--post-market` rc=1 fail-open）。
> ⇒ ⭐ **本件 §4.1 是【复核/复述】，⛔ 不是新发现**；划界见 §4.0。
> ⚠ 根因（我为什么漏读）：我引 `#77` 时只读了**编号行那句一行缺陷串**
> （「盘后窗口无上界，重启路径两条不看 `_post_market_running`」），**没读那一格的格体**
> —— 而格体里 00:52 那一块正是我要写的东西。
> ⇒ 这正是记忆 `work-style-decided-verdict-as-discovery` 的**第二次同型**：**从总账翻裁决必须读格体、带出处**。

---

## 0. 三句结论

1. **10-08 是交易日**（本仓日历 `is_fallback=False` 权威），但当天盘后链的产物在库里**大面积缺失**。
2. **机制（已证，逐环有据）**：`watchdog.log` 记着 **10-08 15:00–15:59 连续 38 次**
   「Web server HUNG (liveness timeout) - killing and restarting」—— watchdog 在盘后窗口内
   约每 90 秒 `taskkill /F` 一次 web_server。post_market **15:05 起跑，每次都在跑完前被杀**
   ⇒ 当日不再补跑（见 §2 的设计原文）⇒ 剩余步骤**永久缺失**。
3. **根因（未证）**：为什么服务器在 15:00–15:59 全程「hung」—— ⛔ **未证**。
   ⚠ 且停摆**起点 15:00 早于 post_market 的 15:05** ⇒ ⭐ 证据上 post_market 更像**受害者**，⛔ 不是肇因。

---

## 1. 一手证据（可复跑）

### 1.1 日历：先问「今天是什么日子」

`logs/tmp/_cal_probe_20261009.py`（`is_fallback = False`）：
`2026-09-30 交易日=True` · `10-01..10-07 全部 False`（国庆）· **`10-08 True`** · **`10-09 True`** ·
`10-10 False`（周六）。⇒ ⭐ 10-08 是节后**第一个交易日**，⛔ 不是假期 ⇒ 那天的缺口**不是**「假期本该没数据」。

### 1.2 ⭐ `watchdog.log` —— **带时刻、跨月持久**（这推翻了先前「盘后停摆没有持久日志」的判断）

- 路径：`watchdog.bat:16` 逐字 `set LOG=C:/Users/<USER>\finagent\watchdog.log`。
- 覆盖 **2026-08-23 → 2026-10-09，共 402 行**。
- **每日重启事件数**：`10-07 = 44` · **`10-08 = 39`**，其余各日 1–5 ⇒ ⭐ 这两天是**异常日**。

| 10-08 当日 | 条数 | 时刻 |
|---|---|---|
| `Server DOWN - restarting...` | 1 | 08:00 |
| `Web server HUNG (liveness timeout) - killing and restarting...` | **38** | **15:00–15:59，约每 1.5 min 一次** |

- ⭐ **全日志（402 行 / 6 周）「post_market active - skipping restart this tick」= 0 次**
  ⇒ 盘后守卫**在整份日志里从未拦下过一次**。
  ⚠ **但 0 不能反推「服务器从没进过盘后」** —— 服务器健康且非盘后时走 `goto wait`，
  **不打任何日志** ⇒ 0 无法区分「守卫没生效」与「没到该生效的场合」（准则 06）。

### 1.3 库里缺什么（只读探针 `logs/tmp/_postmarket_probe_20261009.py`，`mode=ro`）

| 表 | 最近日期（计数） |
|---|---|
| `daily_briefings` | **2026-10-08=2**（常态 3）· 09-30=3 · 09-29=3 |
| `llm_call_log` | 2026-09-30=1 · 09-29=1 （⛔ **无 10-08**） |
| `attribution_stats` | 2026-09-30=24 · 09-29=23 |
| `weakness_ranking_history` | 2026-09-30=13 |
| `sim_daily_snapshots` | 2026-09-30=2 |
| `t1_settlement` | 2026-09-30=2 |
| `exec_orders` | 2026-09-30=12 |
| `observation_sentiment` | 2026-09-30=1 |
| `observation_factor_pnl` | 2026-09-30=12 |

⇒ 逐表查当日行数：`llm_call_log` / `sim_daily_snapshots` / `t1_settlement` **10-08 = 0**；
其余 6 张表**最新日期一律停在 2026-09-30**（= 节前最后一个交易日）。

另：`zzshare_semantic` 在 `scheduler_state.json` 里 10-08 **18:30:53 `status: "failed"`**，
自述原因逐字：「**as-of 日 2026-10-08 在 stock_daily 无数据(该表最新=2026-09-30)**」
⇒ ⭐ 这是**消费侧**独立佐证：到 18:30 为止，post_market 还没把 10-08 的 stock_daily 写进去。

⚠ `stock_daily` 的 10-08 行（7092）现在是**在**的 —— 那是**事后回补**的结果（用户批的那次），
⛔ **不是** 10-08 当天写进去的（否则 zzshare 不会 18:30 报「最新=09-30」）。

### 1.4 状态文件

`<EXCLUDED_DATA_ROOT>\database\scheduler_state.json`：
`"post_market": {"date": "2026-10-08", "status": "running", "ts": "15:05:03", "error": "", "note": ""}`
且 `_last_run.post_market = "2026-10-08"`。
⇒ ⭐ 起跑**记了**（15:05:03）、**终态从未落**（`status` 至今是 `running`）、且**当日不会补跑**。

---

## 2. 机制链（已证；每一环都指到代码原文）

1. **探针超时**：`scripts/watchdog_probe.py:45 TIMEOUT = 10`（`/api/liveness` 是零 IO 探针，正常 <1 ms）。
2. **探针判 hang**：服务器答不出 ⇒ 主模式返回 `2` ⇒ `watchdog.bat` `:hang`（日志逐字「HUNG (liveness timeout)」）。
3. **` :hang` 先问守卫**：`call :post_market_guard`。
4. **守卫再问同一台服务器**：`:post_market_guard` 跑 `%PROBE% --post-market`；该子模式的判据是
   `watchdog_probe.py:67 return EXIT_OK if (ok and data.get("post_market_active")) else 1`，
   而 `ok=False` 覆盖**一切异常（含 10 s 超时）** ⇒ 服务器答不出 ⇒ 守卫返回 **1（未知）**。
5. **守卫 fail open**：`.bat` 自己的注释逐字：「a probe that cannot reach the server also returns 1 here,
   which **fails OPEN to restart**」⇒ 不跳过。
6. **杀+重启**：`goto killrestart` ⇒ py-spy 转储 ⇒ `taskkill /F /PID` ⇒ `start /min python -m src.web_server`。
7. **handler 被杀**：post_market 的 handler 在**独立线程**上跑（`scheduler.py:873-875` 注释：独立线程派发）；
   进程被 `taskkill /F` ⇒ 线程随进程消失 ⇒ `_run_handler_and_mark` **到不了** 终态那一步
   （`scheduler.py:681-682 status, error, note = judge_outcome(outcome); self._mark(...)`）。
   ⚠ `_run_handler_and_mark` 只有两条出口写终态：**正常返回**（:682）或 **handler 上抛**（:672 `_mark(..., "failed")`）
   ⇒ **进程被杀两条都不走** ⇒ `status` 永久停在 `:864` 写下的 `"running"`。
8. **当日不再补跑**：`_last_run[event_name] = today_str` 在**派发之前**就写了（`scheduler.py:863`，另 `:805` 冷启动同形）。
9. ⇒ **剩余步骤永久缺失**。

⭐⭐ 第 8/9 步**不是我的推断，是本仓设计者逐字写下的权衡**（`scheduler.py:853-862`）：

> 「⚠ 这里**故意**在执行前就标记 `_last_run` —— 不要「修」成执行后再标记。
>  两种失败模式必须权衡：**先标记(现状): handler 中途崩 → 当日不再补跑, 剩余步骤永久缺失**。
>  …所以真正的缺陷不是「标记早了」, 是**「崩了没人知道」**。修法是把结果记下来并可观测
>  (running→ok/failed), 让 `/api/health` 能报警, 而不是盲目自动补跑…」

⇒ ⭐ 结论：**10-08 的形态正是这一段描述的、已知且刻意权衡过的失败模式**。
⇒ ⭐ 而它点名的那条修法（`running→ok/failed` + `/api/health` 报警）**半数在位**：终态字段有、
   `/api/health` 有 —— ⚠ 但见 §4.2，**跨日的 running 不可见**。

---

## 3. ⛔ 必须先划掉的两个读法（否则会把机制挂到错的条目上）

- ⛔ **不是 `#150` 的「裸布尔卡 True」**。`factor_pnl` 当日 **16:46:50 记了 `ok`**（`scheduler_state.json`）；
  而 `factor_pnl` 的 handler 要 `while _post_market_running:` 等盘后
  （`web_server.py:1748` 注释逐字点名那条等待）⇒ 它能 ok ⇒ 那时 `_post_market_running` **已是 False**。
  ⭐ 而重启后的**新进程**里该标志初值就是 `False`（模块级裸布尔，`web_server.py:1724 _post_market_running = False`）⇒ 完全一致。
  ⇒ 「标志卡死」这个假设**被这条观测否掉**（准则 05：单向断言对放松方向失明）。
- ⛔ **不是** `web_server.py` 那条无上界的 `while _post_market_running or _factor_pnl_running:` 等待
  —— 同上，标志在重启后即 False，那条等待不会触发。
- ⚠ 另一条**易误读**的：状态字段停在 `running` **不等于**「它还在跑」。`running` 是
  `_mark` 的一个**合法值**，它同时表示「正在跑」与「上次跑时被杀了没人改」（准则 16：一个量在两个方向上都会骗人）。

---

## 4. ⚠ 两条结构性发现 —— ⚠ 其中 4.1 **与总账已记的一致**（⛔ 非新，见 §4.0）

### 4.0 本件 §4 与总账 `77` 格的重叠 / 增量（照实划界）

| 本件写的 | 总账 `77` 格（`…00:52` 那一块）里有没有 | 关系 |
|---|---|---|
| §4.1「两条盘后保护都要 `/api/liveness` 应答 ⇒ 同向失效」 | **有，且更精确**（它引 `watchdog_probe.py:69-71` 的 `if not ok: return EXIT_HANG` 排在盘后判定之前，并附**喂靶退出码表**） | ⛔ **本件是复述** |
| §0.2 / §1.2 的机制链（15:00–15:59 连杀 38 次） | **有**（它记 10-07=44 / 10-08=39，其中 in-window **各 38**，并给了 GBK 量具陷阱） | ⛔ **本件是复述** |
| §5 的回补边界（源侧 vs 状态快照） | **有**（它逐表列了 **24 张**，比本件的 9 张全） | ⛔ **本件是子集** |
| **§1.3 的 9 张表逐表行数 + `zzshare_semantic` 的 18:30 失败自述** | ⛔ 无（它只给 24 张「皆 0 行」+ `MAX(date)=['2026-09-30']`） | ✅ **本件增量（但只是更细的一层）** |
| **§4.2「跨日的 `running` 不报 = 设计」** | ⛔ 无 | ✅ **本件增量** |
| **§3 划掉的两个错读法**（`#150` 裸布尔 / 无上界 `while`） | ⛔ 无 | ✅ **本件增量** |
| **§1.4 状态文件那一行** | ⛔ 无 | ✅ **本件增量** |

⇒ ⭐ 净结论：**本件的机制结论没有一条超出总账**；增量是**更细的证据层 + 两条「别读错」的排除**。
⇒ ⚠ 而「新」这个字**必须撤掉** —— 见文首自纠。

---

### 4.1 ⚠ 那道守卫**要求服务器「答得出话」才能生效**（⛔ **复述总账，非新发现**）

> ⚠⚠ **出处**：`docs/backlog-master-20260917.md` 的 `#77` 格（编号行与表行 `D3` **两处都有**），
> **2026-10-09 00:52** 那一块，逐字含「退出码 13 与 `--post-market` 的「跳过」**都以
> `/api/liveness` 能应答为前提**（`watchdog_probe.py:69-71` 的 `if not ok: return EXIT_HANG`
> 排在盘后判定**之前**）」⇒ ⛔ **同一个结论**。下面是我自己复算的一遍，⛔ 不构成新发现。

`watchdog.bat` 里盘后保护有**两条**：
- **快路**：`:52 if "%errorlevel%"=="13" goto post_market_skip` —— 要 `watchdog_probe.py` 判出
  `ok and post_market_active`（**必须服务器答得出**）。
- **慢路**：`:post_market_guard` → `--post-market` —— 同样要**服务器答得出**，否则返回 1 ⇒ fail open。

⇒ ⭐⭐ **两条路都需要 `/api/liveness` 应答。当服务器正是因 hung 而重启时，它答不出 ⇒ 两条都失效。**
⇒ 守卫的失效方向与它要防的事**同向**（准则 18：单向守卫 —— 挡得住「服务器活着但盘后」那一半，
  对「服务器死了/hung」那一半失明）。
⚠ `.bat` 的作者**知道** fail-open 这件事（注释逐字），且**刻意选了它**（理由：宁可重启也不要静默不重启）。
⇒ 所以这是**设计张力**，⛔ 不是「忘了看」。
⚠ ⛔ **本件第一版在此处写「⭐ 与 `#77` 的措辞…**不是同一句**」—— 那句【不成立】**：
  我拿的是编号行的**一行缺陷串**去比，而 `#77` 的**格体里就写着这句**（同义、且更精确）⇒ 撤回。

### 4.2 10-08 的 `running` 在 10-09「不报警」—— ⛔ **这是设计，不是缺陷**（⚠ 我第一版读错过，此格为订正）

⚠⚠ **订正记录**：我第一版写的是「跨日的 `running` 不可见」并把它当缺陷 —— ⛔ **错了**。
真相是 `scheduler.py:1072-1073` 逐字：

```python
if started < self._started_at:
    continue               # 上个进程留下的陈旧 running ⇒ 不报，防永久误报
```

而 `:1070-1071` 的注释**自己**写了理由与边界：
「⭐ 若本进程**真的**活着跑了一个事件 > 24h，那正是要报的；
 ⚠ 而『上个进程的 `running` 永远不会被报』这件事**在语义上是对的**（它已经不是现场）✓」

⇒ ⭐ 10-08 那条（`started` = 10-08 15:05:03）**早于**当前进程的 `self._started_at`
（`scheduler.py:513`，本进程实测启动于 **2026-10-09 03:09:00**）⇒ 被**刻意尘封**。
⇒ 而 `events_status` / `failed_today` / `empty_today` 一律按 `v["date"] == today` 取
（`scheduler.py:1111-1114`）⇒ 10-08 本来就不进「today」的域。
⇒ ⭐ **所以 10-09 的 `/api/health` 里 `stuck_today / failed_today / …` 全 `[]` 是【正确行为】**。

⭐⭐ 由此得到一条**正面**结论（本件第二处增量）：**能报出 10-08 停摆的信号，不是调度器的状态字段，
而是【读数据表】的新鲜度哨兵**（它 2026-10-08 报 `rc=3` /【新增】停摆）。
⇒ 这正是 `scheduler.py:859-861`「修法…不是盲目自动补跑…是**把结果记下来并可观测**」那条的**实际兜底形态**：
   状态字段负责「本进程」，**跨进程/跨日的停摆由数据侧哨兵兜底**。⭐ 这条链**走通了**。
⚠ 剩下的洞是**另一件事**：`scheduler_state.json` 里那条 `status:"running"` **不会被清理**，
  而它**看起来**仍像一个现场（准则 16：一个字段在两个方向上都会骗人）。
⚠ 证据强度：§4.2 的**判定**由读码（`:513` / `:1072-1073` / `:1111-1114`）+ 本进程实测启动时刻共同支撑；
  ⛔ 我**未**构造一个「本进程自己留下 >budget 的 running」用例去实测会报（见 §6）。

---

## 5. 「已批准动作」的边界（⛔ 别把预期残留读成新故障）

用户 10-08 批准：**「批准回填 2026-10-08 盘后缺口：只补源侧可取回的表（不补状态快照类）」**。

⚠⚠ **2026-10-09 补一行（⚠ ⛔ 不改下面任何一字）**：下面这句里的「源侧（`stock_daily` 等）**已回补**」
**⛔ 不覆盖 `money_flow_daily`** —— 实测它 10-08 = **5,184**（vs 09-30 = 7,068）**不是「已回补」而是【口径段缺】**：
缺的 94.3% 落在 **ETF/LOF 段**（10-08 = **0** 行），且全表 `medium`/`small` 非零行 = **0**。
⚠ 谁写它的 ETF 段 **仍未核**（`ask-sheet-20261009.md` §13 / `a97-caliber-recon-20261009.md` §7）。
⇒ 读本节请按「**逐表量**」，⛔ 别把「源侧已回补」当成整库结论。

⇒ 源侧（`stock_daily` 等）**已回补**；**状态快照类**（`sim_daily_snapshots` / `t1_settlement` /
`attribution_stats` / `weakness_ranking_history` / `observation_*` / `exec_orders`）
**按批准不动** ⇒ 那 6 张表停 09-30 是**预期残留**，⛔ 不是 10-09 的新故障。
⚠ 新鲜度哨兵 `rc=3`（【新增】停摆）读的正是这些 ⇒ **它现在红是「预期中的红」**。

---

## 6. 未证 / 未核（诚实上限）

- ⛔ **hung 的根因未证**：为何 15:00–15:59 全程 `/api/liveness`（零 IO、正常 <1 ms）答不出？
  ⚠ 未测。⚠ 且**停摆起点 15:00 早于 post_market 的 15:05** ⇒ 证据上 post_market 不是肇因。
- ⛔ **未分离**：`logs/watchdog_stacks.log`（99 KB / 84 段 py-spy 转储）里有**两段**出现
  `sched-post_market` 线程停在 `on_schedule_event`（`:246`、`:1608` 附近），⚠ **但该文件不含时刻**
  （`watchdog.bat:107` 注释自认「the time anchor is `watchdog.log`'s own timestamp, correlated by append order」）
  ⇒ 只能当**线索**，⛔ 不能锚到 10-08。
- ⛔ 10-08 **无持久 stdout 日志**：`watchdog.bat:70/:117 start /min "" "%PYTHON%" -m src.web_server`
  **无重定向** ⇒ 进程内调度器的 `[Scheduler]` 打印没落盘。
- ⛔ §4.2 的**判定**有读码 + 实测启动时刻支撑，但「本进程自己留下 >budget 的 `running` 会被报」
  这一半**未构造用例实测**（只按 `:1074` 的 `age >= timedelta(minutes=budget)` 读出来的）。
- ⛔ 新鲜度哨兵的**判据本身**（为什么是 `rc=3`、它读哪几张表）本件**未复算** —— 只引用了它的结论。
- ⛔ `#150` 的「`>4h` 超时强制 False + 告警」是否已落地 ⇒ 本件未逐条核（本轮不是它的场次）。

---

## 7. 与既有条目 / 预注册的关系

- ⚠ **`#77`（`docs/backlog-master-20260917.md`，⛔ 按**行前缀/别名**定位，不写行号）**：
  编号行「盘后窗口无上界，重启路径两条不看 `_post_market_running`」对应表行别名 **`D3`**。
  ⭐ **它的格体（2026-10-09 00:52 块）已含本件 §4.1 的全部实质** ⇒ ⛔ 本件**未**新增机制结论（§4.0）。
  ⚠ 另：编号行自己记着「本编号行的行号指针**整体作废**（同一表行一天内四个来源给四个行号）⇒
  指针一律按**行前缀/别名/符号名**」⇒ ⭐ 本件一律**不写行号**（照它的规矩）。
- `#150`（裸布尔 + 无超时清除）：见 §3，⛔ **本条不属**它。
- 预注册的 **10-09 15:00–15:59 核对**（cron `b4d0dd39`，16:04 触发）**量的正是这件事** ——
  10-09 也是交易日（§1.1）⇒ 那天 15:00–15:59 的 `watchdog.log` 是**复发与否的实测点**。
  ⚠ **判据以总账 `77` 格 ⑤ 为准**（**互相排斥**的二选一）：`A≥1 且 B=0` ⇒ 闸生效；
  `A=0 且 B≈38` ⇒ 闸**接不上**，根因转移到服务端（为何 liveness 10 s 不答），⛔ **不许**照 `000596` 回退 `.bat`。
  ⚠ **量具**：`watchdog.log` 是 **GBK**；⛔ 别按 UTF-8 读（会 401/401 全不匹配）。

---

## 8. 复跑命令

```bash
# ① 日历（必须先问「今天是什么日子」）
C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 logs/tmp/_cal_probe_20261009.py

# ② watchdog 重启历史（带时刻）
grep -aoE "^\[20[0-9]{2}/[0-9]{2}/[0-9]{2}" watchdog.log | sort | uniq -c | tail -20
grep -ac "skipping restart" watchdog.log        # 期望 0

# ③ 库里 10-08 的缺口（只读）
C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 logs/tmp/_postmarket_probe_20261009.py
```
