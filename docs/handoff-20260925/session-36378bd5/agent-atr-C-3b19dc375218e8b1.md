# 分片报告：tr-C

> 队：session-36378bd5
> 描述：Triage batch A3
> 分身文件：`agent-atr-C-3b19dc375218e8b1.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

我已完成 6 节的只读普查。以下是完整报告。

---

# A3 分片普查报告（6 节 / 28 条）

## ① 每节枚举数（实测，非转述）

命令：`backlog_status.parse()` 按节名前缀匹配，跑于工作区版本 `docs/backlog-master-20260917.md`

| 节（逐字） | 未收口 / 总数 |
|---|---|
| `🧭 2026-09-23 夜场产出入口（⚠ 本节是快照，不是索引 —— 见 A39）` | **4 / 6** |
| `🔴 守护/调度 专项（第 4 路；D=调度 E=daemon B=假阴性）` | **4 / 8** |
| `审计 · 最高优先` | **4 / 5** |
| `十五、09-18 凌晨新增编号（只增不改）` | **5 / 6** |
| `十七、09-18 凌晨追加（只增不改）` | **5 / 11** |
| `二十四、09-20 追加（只增不改）—— 卖方金工知识档的可执行条目 K1–K7` | **6 / 7** |
| **合计** | **28** |

全局对照：59 节 / 435 条 / **未收口 218**。

---

## ② 逐条分类表

### 二十四、09-20 追加（K1–K7）

| 节 | 条号 | 类别 | 证据 | HEAD? | 残留 | 能不能便宜地修 |
|---|---|---|---|---|---|---|
| 二十四 | **K1** | **(d) 真待办** | 全 149 篇 `docs/*.md` grep `CogAlpha/Level-2/财务附注/滚动优选/众数投票/跟踪误差` ⇒ 只命中源文档 `knowledge-sellside-quant-20260920.md` + 总账自身，**无任何后续产出** | N/A | 「Alpha 因子月报/Level-2/CogAlpha 三类正文」覆盖缺口完整 | ⛔ 不便宜（外部限速人工阅读） |
| 二十四 | **K2** | **(d) 真待办** | `docs/` 无「滞后期 ↔ 我方 `available_since`」对照表；`grep 滞后期` 仅 3 文件（源文档+总账+一份 cadence 表，后者是**表新鲜度**不是因子滞后期）| N/A | 全表未做 | 中等（要逐条比 44 个因子） |
| 二十四 | **K3** | **(d) 真待办（候选）** | 无实现、无检验记录；命中面同上 | N/A | 未检验 | ⛔ 不便宜（须过 PBO/置换闸，其 N 网格本身是多重检验） |
| 二十四 | **K4** | **(b) 有意暂缓** | 状态格逐字「现在**只标注缺口，不盲加**；走 ETF 落地时才加一层成本」 | N/A | 登记项，非待办 | — |
| 二十四 | **K6** | **(b) 有意不做** | 状态格逐字「记为**能力边界**；**无数据源则不立项**」 | N/A | 登记项 | — |
| 二十四 | **K7** | **(b) 有意不做** | 状态格逐字「**只登记，不立项**（非结构化，采集成本高）」 | N/A | 登记项 | — |

### 十五、09-18 凌晨新增编号

| 节 | 条号 | 类别 | 证据 | HEAD? | 残留 | 能不能便宜地修 |
|---|---|---|---|---|---|---|
| 十五 | **#147** | **(d) 真待办（半修）** | **daemon 半已关**：`src/web_server.py:42 _spawn_daemon()`（:54 退避 `_DAEMON_SPAWN_COOLDOWN`）· 守护侧 :1512 重建 · 启动侧 :1806 调用 ⇒ 原「异常只 print ⇒ 永久 None ⇒ 守护 `is not None` 永不介入」已解。**scheduler 半仍开**：:1814 `try:` → `:3036 _scheduler_instance = TradingScheduler()` → `:3045 print(f"  Scheduler: skipped ({e})")`（吞异常只打印），而守护侧 `:1538 if _scheduler_instance is not None:` —— **无重建分支**，与 daemon 修前**逐字同形** | 是（daemon 半在 HEAD，scheduler 半形态也在 HEAD） | scheduler 构造失败 ⇒ 进程活着/dashboard 正常/事件全不触发，且**无自愈** | 中等：照 `_spawn_daemon` 抄一个 `_spawn_scheduler`（唯一创建点+退避+`is None→重建`） |
| 十五 | **#148** | **(d) 真待办（已复核为真，P1 关键路径首项）** | `src/agent/factor_backtester.py:629 _load_industry(c)` 逐字 `SELECT code, industry_sw_l1 FROM stocks` —— **无任何日期列**；消费点 `:1139 → :1143 df["industry"] = df["code"].map(ind)`。因子文档自述同源：`sector_ret` 的 description 里逐字「行业分类=`stocks.industry_sw_l1`(**当前快照, 无历史PIT**)」 | 是 | 行业中性化 + `sector_ret`/`sector_rel_ret` 两因子的 DEAD 证据可信度 | ⛔ 不便宜（全库 0 张行业历史表 ⇒ 要先建数据源） |
| 十五 | **#150** | **(d) 真待办** | `src/web_server.py:1394 _post_market_running = False` / `:1398 _factor_pnl_running = False` **裸布尔**，复位只在各自事件内（`:3034 if event_name == "post_market":` / `:2783`），**无超时**；⚠ 另有**两个无界忙等** `:2705 while _post_market_running: time.sleep(30)`、`:2803 while _post_market_running or _factor_pnl_running: time.sleep(30)` | 是 | 卡 True ⇒ `factor_pnl`/`qfq_daily` 永不执行（观察层停摆） | **便宜**：标志改「布尔+起始时刻」+ `>4h` 强制 False + 告警（`grep _post_market_since` = 0 ⇒ 提案补丁从未落盘） |
| 十五 | **#151** | **(d) 真待办 —— ⚠ 比登记严重** | 实测（我现算）：`FACTORS(44) − MECHANISM_FAMILY(32)` = **12 个缺失**：`holder_change, max_ret_20, idio_vol, idio_skewness, amihud_illiq, updown_vol_ratio, accrual_proxy, asset_growth, equity_growth, current_ratio, quick_ratio, operating_margin`（反向差集为空）。机制真：`src/agent/factor_env_map.py:75` `.get(factor, "")` **静默**，而同一 dict 的**方向**漏登记有 `:73 direction_defaulted` 会外传（**不对称即证据**） | 是 | 「3-5 个不同机制因子重点审」会静默漏掉一整个机制族 | **便宜**：补 12 条 + 照 `direction_defaulted` 加 `mechanism_defaulted` 布尔 |
| 十五 | **#152** | **(d) 真待办** | 实测（我现算）：`docs/factor-resurrection-registry.json`(32 条, `updated 2026-09-12`) − `DEAD_EVIDENCE`(28) = **`[analyst_upside, dt_inst_net, insider_net, size, smart_analyst]`（5 个非 dead 因子被混入）**；反向 = **`[holder_change]`（漏了唯一新增死因子）**。而 `scripts/check_summary_consistency.py:33-41` 的导入清单**只有 `DEAD_EVIDENCE`**，`:111-118` 只对账它 ⇒ **另两处零校验** | 是 | 登记层一致性；`#151` 与它同族 | **便宜**：把另两套纳入同一个对账函数 |

### 十七、09-18 凌晨追加

| 节 | 条号 | 类别 | 证据 | HEAD? | 残留 | 能不能便宜地修 |
|---|---|---|---|---|---|---|
| 十七 | **#154** | **(d) 真待办** | `src/agent/factor_library.py:1277` docstring 逐字「权重 ∈ {-1,0,+1}」+ `:1293-1294 if w not in (-1,1): raise ValueError(...)`。**独立通路复核（无 head 管道）**：扫 517 个 `src/**/*.py`+`scripts/**/*.py`，`risk_parity / inv_vol / ic_weight / inverse_vol / weight_alloc` **全部 0 命中** | 是 | 组合层只能等权（`task-board.md:129` 已订正措辞：「缺口是**无权重分配逻辑**，等权是**后果**」） | ⛔ 不便宜（要设计权重方案并过 PBO/置换闸） |
| 十七 | **#158** | **(d) 真待办 —— ⭐ 最便宜** | `src/agent/briefing.py:480 if body is None:` ⇒ **兜不住空串**。**同文件的修法已存在**：`:525 if body and len(body.strip()) >= 20: return body`（`generate_midday_briefing`，`#167b` 09-18 修）。且 `:521-523` 注释**逐字自认**「morning 的 `is None` 本身也**兜不住空串**（那也是 #158 的洞，另行处理）」 | 是 | **用户可见**：晨报每天推飞书，09-16 得 `"【盘"`、09-17 得空串 ⇒ 正文消失 | **最便宜：1 行**（把 `is None` 改成 `not body or len(body.strip()) < 20`） |
| 十七 | **#159** | **(d) 真待办** | `src/agent/briefing.py:155 ALLOCATION_FORWARD_RISK = (` **硬编码常量** + `:494 return body + ALLOCATION_FORWARD_RISK + _announcements_section()` **无条件拼接**（每一个交易日） | 是 | 每天原样重发同一段（用户 09-18 已点名） | 中等：需一个设计选择（首日/变更时发一次 vs 移出简报只留指针） |
| 十七 | **#160** | **(d) 真待办（需评估）** | 149 篇 `docs/*.md` grep `news_articles/news_sentiments/政策动态/降级为只读` ⇒ **除总账外无任何评估文档**。盘点上：`src/data/news/`（scraper/sentiment/nlp_pipeline/policy_extractor）在；`news_articles` 的**唯一消费者** = `src/agent/memory.py:1529` 一句 `SELECT COUNT(*) ... WHERE publish_time>=?`（周报统计）⇒ 学习层确实不消费 | N/A | (a)(b)(c) 三小项全未做 | ⛔ 不便宜（且**结论倾向「降级」必须先证伪「无价值」**，见 `[[negative-claim-gate]]`） |
| 十七 | **#162** | **(c) 已修（幽灵）** | `scripts/pull_itick_all.py:106 _already_in_index_daily()`（docstring 逐字含「**不能按「纯数字」一刀切** —— 实测 `000680` 在 `index_daily` **无**」）+ 接线 `:341-342` 与 `:358-359`。**判据**：`git show HEAD:scripts/pull_itick_all.py` 命中同样三处，`git diff --stat HEAD` **空** ⇒ 已提交且工作区无差异 | **是（已提交）** | 无（仅总账状态列未回填） | — |

### 🔴 守护/调度 专项

| 节 | 条号 | 类别 | 证据 | HEAD? | 残留 | 能不能便宜地修 |
|---|---|---|---|---|---|---|
| 守护/调度 | **D1**（=#72） | **(d) 真待办，⚠ 但【条目描述已被项目自己的文档证伪】** | **① 原始证据真**（我自测）：`watchdog.log` 中 `2026/08/30` 共 **191 行**，且**全部落在同一分钟**（逐行 `[2026/08/30 … 7:58]`）。**② 归因被证伪**：`docs/fix-plan-guardian.md:10` 逐字「`timeout` 在**生产启动路径下正常睡满 5.03s**（`wscript.exe → cmd.exe → watchdog.bat` 实测）；那 190 行**恰落在一次 OS 关机窗口**（事件 `1074@07:58:30 → 6006@07:58:43 → 109@07:58:48`）…**❌ 我把证据归错因**」+「**机制仍是真的**（无控制台 stdin 时 `timeout /t 2 /nobreak` 实测 0.06s/RC=1），**但当前没在发生**」+「**真正的持久缺陷 = 重启没有预算**」。**③ 零预算真**（我自测）：`grep -nE "set /a\|COUNT\|counter\|budget" watchdog.bat` ⇒ **无输出（rc=1）** | 工具**在** HEAD（`scripts/watchdog_ctl.py` 9,469 B @Sep20 17:07；`tests/test_watchdog_budget.py`）；**接线不在** —— `grep -rn watchdog_ctl --include=*.bat` **0 命中**，`watchdog.bat:52,82,84,87` **四处 `timeout.exe` 原样**；`watchdog.bat` 当前 sha256 = `6fa6dbb1…`，与 `scripts/_patch_watchdog_72.py` 说明头里的「改前」逐字相同 ⇒ 预备件 `scripts/_watchdog_bat_v2.bat.txt`（sha256 `05ba9da1…`，与说明头一致）**未 apply** | 真实剩余 = `docs/fix-plan-72-stage2-checklist.md` 的 **8 项 / 3 文件**（含 `watchdog_probe.py` 退出码 3 —— **前置是一个待用户定的设计决定**），且 §8.2 要求**同一停机窗口一次性完成** | ⛔ 不便宜（改 `web_server.py` 活系统主文件 + 停机窗口 + 待定设计决定） |
| 守护/调度 | **D2**（=#76） | **(c) 已修（幽灵）+ 残留** | **主半已修**：`src/web_server.py:1618 _acquire_instance_lock()`、`:1644 msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)`、`:1778 if not _acquire_instance_lock(): … return`（**HEAD 同形态**）。`docs/fix-plan-guardian.md` §8.3 逐字「**#76 的应用层已被 `msvcrt.locking(LK_NBLCK)` 真锁挡住 ⇒ 不是活缺陷**」。**残留（我逐条复现，全中）**：① `watchdog.bat:48-53` `:down` 分支**只 `start` 不 `kill`**；② `allow_reuse_address` 全 `src/`+`tests/` 仅 **1 命中且在注释里**（`web_server.py:1657`）；③ `server_close` **0 命中**；④ `web_server.py:3073 server = None  # 下次循环重建 server(释放旧 socket, 避免 bind 冲突)` = 假注释（`socketserver.BaseServer` 无 `__del__`） | 是 | socket 层兜底（§4 第 6 条）+ bat `:down` 的 kill | 中等（须与 §8.2 第 2 阶段**同批**，单改会让既有崩溃恢复 rebind 路径失效） |
| 守护/调度 | **D3**（=#77） | **(d) 真待办，⚠ 两半要分开** | **「两条路径不看 `_post_market_running`」这半已被覆盖**：`_post_market_active()`（`web_server.py:1401` def，:1412 起有 **15:00–16:00 硬窗兜底**）被 `:1022`（get_liveness）与 `:1524`（health monitor）两处调用（**HEAD 同**）。**「窗口无上界」这半仍真**：兜底靠 `_post_market_running` 裸布尔（= **#150**），且 `:2705`/`:2803` 两个 `while` **无任何上界** | 是 | 卡 True ⇒ 调度事件停摆；与 #150 **同根** | **便宜**：与 #150 同批修（标志带起始时刻 + 强制复位） |
| 守护/调度 | **E2**（=#82） | **(d) 真待办** | 全文件枚举（`grep -n "_generation\|gen_at_entry"`）：定义 `src/agent/trading_daemon.py:284`；自增 `:338/:346/:384`；循环条件 `:413`；**取点 `:439 gen_at_entry = self._generation`**；**唯一校验 `:564 if gen_at_entry != self._generation:`**。`:564` → 下单路径**无第二个校验点**。census `:111` 独立复核同结论（其旧行号 401/512） | 是 | stale tick 在 :564 之后仍可带旧价下单（08-25 幽灵买单复发窗口） | **便宜**：census 已给修法逐字「每个下单前置点再插 `if gen != self._generation: return`」 |

### 审计 · 最高优先

| 节 | 条号 | 类别 | 证据 | HEAD? | 残留 | 能不能便宜地修 |
|---|---|---|---|---|---|---|
| 审计 | **61**（=A1） | **(c) 已修（幽灵）** | `src/agent/attribution.py:310 if code in rejected:` **先于** `:314 elif code in signaled:`；注释 `:305-309` 逐字「**#61 修(09-18)**…若先判 `code in signaled`，这些单会落进最后的 `else: 无信号`，把「被闸门拦」误报成「没信号」」；`rejected` 的来源 `:175 _gated_symbols()` / `:231` 装配 | **是**（`git show HEAD:` 同命中，`git diff --stat HEAD` 空） | 无 | — |
| 审计 | **62**（=A2） | **(c) 已修（幽灵）** | `backup_data.py:26-28` 逐字「⚠ 2026-09-19 订正（A2）：原来指 `PROJECT_DIR / "agent_memory.db"` —— 那是**陈旧死文件**…而**活库** `<EXCLUDED_DATA_ROOT>\database\agent_memory.db` = 1,536,000 B」；实际条目 `:31 (DATA_DIR / "database" / "agent_memory.db", True, "AI记忆")` | **是**（`git show HEAD:backup_data.py` 同样命中 :26-31） | 无（该文件工作区另有 `#132` 的 `cleanup_old` 加固，**未提交**） | — |
| 审计 | **64**（=A4） | **(d) 真待办** | `rollback_300438.py:38 amount = sum(r[2] for r in trades) if trades else 19832.67` + `:55 c.execute("UPDATE sim_portfolios SET cash=cash+? WHERE name='portfolio_2'", (amount,))` **无条件加现金**。重跑时 `trades` 已被第一次的 `:59 DELETE FROM sim_trades` 删空 ⇒ **走 fallback 常数** ⇒ 凭空 +¥19,832.67，而**没有任何东西被回滚** | 是（`git log` 显示 `3f1a328` 是最后一次触碰，形态未改） | 手工跑第二次即造钱 | **便宜：1 行**（`if not trades: raise SystemExit("已回滚过，拒绝重跑")`） |
| 审计 | **65**（=A5） | **(d) 真待办** | `clean_test_orders.py:11 n = c.execute("DELETE FROM pending_orders WHERE status='pending'").rowcount` —— **无 test/live 判别**，一次调用删**全部** pending 挂单 | 是（`git log` 最后触碰 `3f1a328`） | 手动跑一次即清空 live 挂单 | 中等（需要判别口径；`#126` 已建议改在 `AsyncOrderManager` 内做**有年龄上限**的保留策略并配计数告警） |

### 🧭 2026-09-23 夜场产出入口

| 节 | 条号 | 类别 | 证据 | HEAD? | 残留 | 能不能便宜地修 |
|---|---|---|---|---|---|---|
| 夜场 | **2**（D5 接线） | **(b) 有意不做（用户 09-24 裁决）** | 决定表逐字「⛔ **物理接线不接**（`sigma_eta` 代入 → 影响下单 = 交易路径）·⚠ **逻辑门禁【待前向影子实现后可接】，当前【无处可接】**」。实测佐证：`grep -rn d5_execution_gate` 除自身模块与测试**零命中** | 是 | 「逻辑门禁无处可挂」——前置是前向影子的**数据侧** | — |
| 夜场 | **4**（P_max） | **(b) 有意设计/已裁** | `src/simulation/d5_execution_gate.py:46 P_MAX_DEFAULT = 0.10`，注释逐字「⚠ **任意切点**（设计文档 §5.9 阈值来源清单已登记）。⛔ **它不是"校准过的值"**」；`:57` 用作 dataclass 默认 | 是 | 无（登记项本身即结论） | — |
| 夜场 | **5**（24 个月样本外测试） | **(b) 有意口径/已裁** | 决定表逐字「⚠⚠ **只否证，不证实** —— 「筛掉明显不行的」✔ / ⛔ **不能回答"是否有效"**…**与 `review_basis` 同根：人的知识没有 cutoff**」 | N/A | 「不能证实」是**口径**，不是待办 | — |
| 夜场 | **6**（前向影子的实现） | **(d) 真待办（部分完成）** | `src/agent/forward_shadow_gate.py`（`:2` 逐字「**纯函数，不接生产路径**」）+ `tests/test_forward_shadow_gate.py`（10 个 `def test` + 1 处 `parametrize`）。**消费者审计**：`grep -rn forward_shadow_gate src/ scripts/ tests/` 除自身与测试 **零命中** | 是 | 决定表逐字「⛔ 未做：**数据接入 · 悲观填充 · 涨停日按未成交不计观测 · 剔除 >15% 报告 / >30% 审查 · D5 的挂载点**」；当前对线上影响 = **0** | ⛔ 不便宜（是一个子系统） |

---

## ③ 「看着是待办、其实早有结论」单列

| 条 | 已有结论 | 出处（我读过原文，非转述） |
|---|---|---|
| **#162** | 已修 | `scripts/pull_itick_all.py:106/341/358`（HEAD 命中）；`docs/evidence-20260919-defect-census.md` 表 #24「✅ 已修」 |
| **61** | 已修 | `src/agent/attribution.py:310`（HEAD 命中）；census 表 #10 |
| **62** | 已修 | `backup_data.py:26-31`（HEAD 命中）；总账「建议修复顺序」A2 |
| **D2**（#76） | **不是活缺陷** | `docs/fix-plan-guardian.md` §8.3 逐字「#76 的应用层已被 `msvcrt.locking(LK_NBLCK)` 真锁挡住 ⇒ **不是活缺陷**」 |
| **夜场 4 / 5** | 已裁（用户 09-24 六行决定表） | `docs/backlog-master-20260917.md:76-77` |
| **K4 / K6 / K7** | 已裁「不立项 / 不盲加」 | 状态格逐字（见上表） |
| **D1**（#72） | ⚠ **归因已被项目自己的文档证伪** | `docs/fix-plan-guardian.md:10`「**❌ 我把证据归错因**」；census 表 #72「**归因被证伪**…⇒ 改判**潜在缺陷**」 |
| **#150** | ⚠ 前提已收窄（不是新待办） | 总账 §十九 逐字「⚠ **需补前提**：若**整个进程**被重启，模块级变量会重新初始化为 `False` ⇒ **真正无解的场景是「进程存活但事件线程非正常消亡」**」 |

---

## ④ 未核清单（照实说）

1. **未连生产库**（按你的红线）⇒ 以下全部**未核**：#148 的「行业表 0 张」、`sector_*` 两因子当前 state、#158 的 `daily_briefings` 正文长度库证、#152 的 `factor_registry` 实库状态计数、#150 的实际卡死发生次数。
2. **D1 的「OS 关机窗口」归因我未独立复核**：我实测到的只是「191 行、全在同一分钟」；`1074/6006/109` 事件序列**是转述 `fix-plan-guardian.md:10`**，我**没读 Windows 事件日志**。
3. **D3 的「三条重启路径」——第三条我未枚举**，故「两条不看」这半只证明了**有两处已改看**，未证明「第三条仍不看」。
4. **#151 的 12 个缺失是按 `fl.list_factors()` 现算**；总账/`task-board.md` 写的「33 vs 32」是**旧口径**，两者不可比（属口径变化，不是我发现数字变大了）。
5. **K1/K2/K3 的「无后续」是按 doc 文本 grep（149 篇）+ 代码 grep 判的**；我**没有读过任何一篇公众号正文**，也没读过 `knowledge-sellside-quant-20260920.md` 全文。
6. **未跑 pytest**（按你的要求）。夜场 6 的「12 测试 / 13 项」我只数到 `def test` = 10 / 9，与 1 处 `parametrize` 可解释，但**未实跑确认**。
7. `docs/_digest/` 不在盘上这条我复核了：`forward_shadow_gate.py:29` 把 `docs/_digest/verify-temporal-gate.md` 引为 FNR 83–95% 的判据出处，而目录已搬走 ⇒ **该引用不可核**（我按你的指示走代码通路，未判「证据不存在」）。

---

## ⑤ 我认为你的前提/方法有错的地方

1. **⚠ 「未收口共约 28 条」里 8 条是重复编号 —— 去重后我这片 ≈20 个缺陷，不是 28。**
   你那句「⚠ 多套编号空间」我复核并**扩展**了：`docs/backlog-dupe-map-20260924.md`（未跟踪文件，**它已建好映射但我猜你没读它**）逐行给出 `D1↔72 · D2↔76 · D3↔77 · E2↔82` 与 `A1↔61 · A2↔62 · A4↔64 · A5↔65`。
   ⇒ 我这 6 节里 **8 条在别节有孪生行**（4 条在「审计·守护/调度」，4 条在「🔴 最高优先」）。

2. **⚠⚠ 「约 28」有一半不是工作量 —— 夜场 2/4/5 是被 parser 误读的【已裁决行】。**
   `OPEN_MARKS` 含 **`⛔`**，而六行决定表的格内 `⛔` 写的是「**禁止做什么**」（如「⛔ 物理接线不接」）⇒ 被判「未收口」。**这三条是裁决，不是待办。**
   反向也真（不是我单看一边）：`_is_done` 规则 3「既不命中 DONE 也不命中 OPEN ⇒ 返回 True」把**无标记格一律兜成已收口** —— `docs/backlog-disposition-20260924.md` 实测：按 `_is_done` 判「100% 收口」的 29 节 / 144 项里，**真收口 = 0 节 / 0 项**。
   ⇒ **两个方向的"未收口数"都不可当工作量用**（一个偏高的方向 + 一个偏低的方向，**净方向未知**——这正是总账 `#125` 自己记的那句）。

3. **⚠ 按 `desc` 去找「未修的地方」会找错对象。** 你已提醒 `git log -S` 不够；我补的是更前置的一层：**`D1` 的 desc 本身是错的**（「`timeout.exe`…循环退化成 ~0.3s/轮」已被 `fix-plan-guardian.md:10` 证伪），**真正缺的是「重启预算」**。同理 `#151` 的「33 vs 32」实测是 **44 vs 32**。
   ⇒ 建议：把 `desc` 一并当成**待核对象**，不是只核状态列。

4. **⚠ 「局部号」之外，还存在【同名不同物】。** 我实测到一例：`审计 · 最高优先` 的 **`#64`** = `rollback_300438.py` 造现金，而 `docs/evidence-20260919-factor-l24.md:28` 的 **`#64`** = 「float32 rank 翻转」（另一套空间）。
   ⇒ 你那条「原样拼写 + 节名」是对的，但**加上节名仍可能撞**（我这次靠 `file:line` 才分开）。

5. **⚠ 一处建议校订 `desc`（不是缺陷分类）：`#147` 现在是【半修】。** 「web_server 内部两处零自愈」中 **daemon 那处已由 `_spawn_daemon` 关掉**（`#74`，HEAD）；**只剩 scheduler 一处**。若照原文去「修两处」会重复劳动。

6. **一条独立发现，建议上账（不属我这 28 条）**：已证伪的归因**已扩散进代码注释** —— `src/web_server.py:36` 逐字「（#72：无退避曾致**单分钟 190 次重启**）」。⚠ 与我上一条同源：**归因过期的传播面比总账更大**。

---

### 附：本报告全部判据均来自 4 类命令（可逐条复跑）
`backlog_status.parse()` 枚举 · `grep -n` 于 `src/ scripts/ tests/`（关键项**去掉 `| head` 换 Python 全树扫描**复核，517 文件）· `git show HEAD:<path>` + `git diff --stat HEAD`（区分已提交 vs 仅工作区）· `sha256sum` / `wc -l` / `stat -c`（对预备件做逐字节对账）。⛔ 未写、未改、未提交任何文件，未连生产库。
