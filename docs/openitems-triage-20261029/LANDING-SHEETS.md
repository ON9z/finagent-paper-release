# 落地单（LANDING SHEETS）—— 每条未收口项的「改什么 / 怎么验 / 怎么退 / 谁在读 / 只读半」

> 生成：2026-10-29 23:48（`date` 实测，与写文件同一批命令；读数时刻逐条标注，⛔ 不写没量过的钟点）
> 解释器：全部命令用 `python -X utf8`，`python` = 3.14.6（本仓 `CLAUDE.md` 有实伤记录：3.14→rc=0 / 3.11→rc=1）
> 口径：未收口 93 条 = `python -X utf8 scripts/backlog_status.py --open` 的四值口径（`done`/`not_todo` 之外）。
> **本文件只写单子，⛔ 不写生产库、⛔ 不改代码、⛔ 不动账本状态格。** 每条的「谁点头」在 `NEEDS_USER.md`。

---

## §0 五格的定义（⚠ 缺一格就不算写完）

| 格 | 定义 | 本文件里的写法约束 |
|---|---|---|
| ① 改什么 | **文件 + 符号名**（行号只作附注 —— 本仓行号会漂，`CLAUDE.md` 记着实测 +246 行） | ⛔ 不写「改一下那个逻辑」；写不出符号 ⇒ 落「丙：判不了」 |
| ② 怎么验证 | **一条可复制命令 + 期望输出**，且必须**双向**：坏掉时要变红 | 每条给「期望（绿）」和「怎么让它红」两行；⛔ 只给绿的那半 |
| ③ 回滚 | 一条可复制命令，**任意点被打断都留原状**（`准则 03`） | 用下面 R1–R4 模板之一，不临时发明 |
| ④ 影响面 | **谁在读**（消费侧），⛔ 不是「谁引用了它」 —— 写者和读者是两拨人 | 给实测计数/清单；没普查过的写「未普查」 |
| ⑤ 只读半 | 我现在能不能先做只读的那一半；能就**已经做了**，读数贴在这里 | 每条读数带**时刻**与**命令**；转述的标「转述/未核」 |

### 回滚模板（R1–R4，全部满足「打断在任意点 = 原状」）

**R1 代码改动（沙箱形状）** —— 本仓 `MECH-FROZEN` 要求机制改动冻结，所以**改代码一律先成沙箱**：
```bash
# ① 前像（在改之前，同一命令里打时刻，⛔ 不手写时刻）
cd /c/Users/<USER>/finagent && f=src/<path>.py && cp -p "$f" "$f.pre-<ID>-$(date +%Y%m%d%H%M)" && ls -l "$f.pre-<ID>-"*
# ② 改动以「新增符号 + 默认关闭的开关」落盘（⛔ 不原地改已有分支的语义）
# ③ 回滚（幂等，跑几次都一样）
cd /c/Users/<USER>/finagent && cp -p src/<path>.py.pre-<ID>-<时刻> src/<path>.py && python -X utf8 -c "import ast,sys;ast.parse(open(r'src/<path>.py',encoding='utf-8').read());print('parse ok')"
```
为什么这满足准则 03：打断在 ① 之后 ② 之前 ⇒ 文件没动；打断在 ② 中间 ⇒ 要么没写、要么整份写完（编辑器整写），且**开关默认关** ⇒ 即使忘了回滚，行为不变（`准则 14`：**改了文件 ≠ 行为变了**）。

**R2 数据回补 / 改数** —— **前像先落盘 + 单事务**：
```bash
# ① 前像（受影响行原样导出，⛔ 不导出整库）
python -X utf8 -c "import sqlite3,json;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True);rows=[list(r) for r in c.execute('<SELECT 受影响行 SELECT>')];open(r'<EXCLUDED_DATA_ROOT>/rollback/<ID>-$(date +%Y%m%d%H%M).jsonl','w',encoding='utf-8').write('\n'.join(map(json.dumps,rows)));print(len(rows),'rows pre-imaged')"
# ② 变更：单事务，BEGIN IMMEDIATE … COMMIT（脚本内），中途被杀 = 自动回滚
# ③ 回滚：从 jsonl 逐行写回（幂等），再跑一次 ② 的验证命令看它回到旧读数
```

**R3 配置 / 权限 / 计划任务**：先 `git show HEAD:<f> > /tmp/<f>.pre-<ID>`（⛔ 不用 `git checkout --`：它是**从暂存区**恢复，见 `CLAUDE.md` 2026-09-29 实伤），改回 = 覆盖 + 复跑验证命令。

**R4 纯文档**：`cp -p` 备份 → 覆盖回来 → `diff` 为空即还原。

### 读数说明（⚠ 先读这段，否则会把旧数当现状）

- 账本的**状态格**可能过期，本文件所有「账本自称 X」都标了「自称」；我的实测另起一行。
- 所有 `python` 读数都来自 3.14.6，`mode=ro` 只读连库（`file:...?mode=ro`）。
- 2026-10-29 21:36–21:52 有**另一个会话**回补了 `stock_daily_qfq`（W29）。我在 21:5x 与 **23:48** 各读数一次，**两次都在文件里标了时刻**。
- **23:48 那一批是单命令单批次量的**（同一个 `date` 打印 + 同一个 python 进程），所以这一批的数**互相可比**：`pending_orders 68/81` · `daily_briefings <40 = 4/158` · `llm_calls 近500 task NULL = 236/500` · `stocks.is_st = [(NULL,938),(0,7723)]` · `observation_factor_pnl = 31,461 行 / MAX(date)=2026-10-28` · `minute_bars 10-22 = 3,048 codes / 7,528 行` · `timestamp 长度 = [(16, 9,363,464), (19, 11,702,536)]` · `finance_pit = 759,976` · `stock_daily = 12,875,495 行 / pe_ttm·pb·total_mv·circ_mv 非空全 0`。

---

## §0.1 可打钩清单（⛔ 不是给人记的，是给人**照着跑**的）

> ⚠ 这一节的存在理由：**靠记性 = 忘**。凡是「某天要做一次」的事，日期+命令+落盘路径必须**同时**写在一行里。

- [ ] **2026-10-30（周五）15:00 之后** —— 乙-1 `W29` 的**定点复发自检**
  - 为什么是这一天：`src/utils/calendar.py::TradingCalendar.is_trading_day` 实测 **2026-10-30 = True**（10-31/11-01 = False，周末；`is_fallback=False` ⇒ 用的是真日历，⛔ 不是我按周几猜）。
  - 为什么是 15:00 之后：今天的回补发生在 10-29 21:36–21:52，**已过「收盘后第一次写入」这个点** ⇒ 10-29 当天再跑看不见复发。
  - 命令（原样复制）：
    ```bash
    cd /c/Users/<USER>/finagent && python -X utf8 scripts/_check_qfq_completeness.py --days 3 --strict; echo "rc=$?"
    ```
  - 判据：`FAIL 0/3` + `rc=0` = 没复发；`FAIL k/3` + `rc=1` = **复发** ⇒ 把逐日行原样贴进下面的落盘文件，并回 `NEEDS_USER.md` 重新点名。
  - 落盘：`C:/Users/<USER>\finagent\docs\openitems-triage-20261029\QFQ-SELFCHECK-2026-10-30.md`（两行：①原样命令 ②原样 `FAIL k/n` 行 + `rc=`），再在 `TRIAGE.md §0` 追加一行指针。
  - ⚠ 谁能看到：只有**人**能。它**不在任何自动通路上**（`准则：一条不在自动通路上的断言 = 不存在`）；要自动化 = 加计划任务 = 需用户点头。
- [ ] **2026-10-30 盘后** —— 乙-2 `minute_bars` 10-30（新交易日）逐日 code 数是否回到 ~6,000
  ```bash
  python -X utf8 -c "import sqlite3;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/minute_bars.db?mode=ro',uri=True);print(c.execute(\"SELECT substr(timestamp,1,10) d,COUNT(DISTINCT code) FROM minute_bars WHERE substr(timestamp,1,10)>='2026-10-27' GROUP BY 1\").fetchall())"
  ```
  - ⚠ 这是**判「10-22 那一天是孤立事故还是常态」**的唯一办法；10-30 若又只有 ≈3,000 ⇒ 根因不是「那一天」，是**常态化的部分采集**。

---

## §1 八片落地单（一次点头裁一片；片名 = 要点头的那件事）

### 甲-1 · S1 静默失败 / 死闸 / 危险副作用（12 条：A109 A20 A41 A27 A24 A93 A86 A118 T7 77 127 W10）

1. **改什么**（符号级，⛔ 不是行号级）
   - `T7` → `src/agent/risk_manager.py::RiskManager.check_market_breadth`（**格内自称**「宽度恐慌恒触发并锁存，用 `%Y%m%d` 比 `stock_daily.date`（ISO）⇒ 查得 0 行 ⇒ ratio=0 ⇒ days_below=3 ⇒ 熔断锁存」）。⚠ 我实测：**生产零调用者**（`check_market_breadth` 在 `src/` 内无调用点）⇒ 它是**死闸**，修它要先回答「它该不该被接上」（那是 S3 的事，⛔ 不是这条）。
   - `127` → 「读状态失败 ⇒ 静默返回默认值」这一类，**格内自称 22 处**（清单起于 `src/agent/account_optimizer.py:210`、`src/agent/constraint_experience.py:53`、`src/agent/constraint_judge.py:265/326/357`、`src/agent/dividend_lowvol_selector.py:361`、`src/agent/factor_backtester.py:234`、`src/agent/factor_researcher.py:784` …）。改法形状：**加 `MISSING` 第三态**（`准则：判据改三值后下游必须写 is True/is False`），⛔ 不是把默认值换一个。
   - `W10` → `src/` 之外：`.gitignore`（第 61 行 `.env`）+ 任何会跑 `git clean -X` 的脚本/文档。
   - `A93` → `scripts/backlog_status.py::_status_index`（表头点名的状态列 / 回退末格）与 `docs/backlog-master-20260917.md` 里**没有状态格**的 132 条。
   - `A20` → Stop 钩子 `defect_claim_gate`（无 pytest 回归锁，只有喂靶脚本 `_feed_freeze_gate.py`）。
   - `A24` → `selfcheck [6]`（只查同名 tag，不查 Release）。
   - `A109` → 无符号：是**流程**（提交前无「全套绿」强制）。
   - `A41/A118/A114/A86/A27` → 无代码符号：是**我的自查条款**落账本，改动对象是账本正文。
2. **怎么验证**（双向）
   - 绿：每条**自己的判据**（格内已写），例如 `127` 的复算命令是「扫 `src/`+`scripts/` 里 `except.*: return {}|[]|None|0` 的**读侧**点」，跑一遍得**新清单**并与 22 处逐条比对。
   - 红（必须做，否则这条判据恒真）：在该条自己的坐标上放**已知坏样本**（`准则 10`）。已现成的先例：`scripts/_check_qfq_completeness.py --selftest` 三格喂靶，其中一格是「口径被破坏」⇒ 必须红。
3. **回滚**：R1（每项独立前像）。`W10` 属 R3（只改文档/`.gitignore`）。
4. **影响面**（谁在读）
   - `T7`：**零生产读者**（实测：`check_market_breadth` 无调用点）⇒ 改它今天爆炸半径 0，但**修好会让一条沉睡路径开始工作**（`准则 15`：修好一个故障会移除一条依赖这个故障的隐性路径）。
   - `127`：22 处的下游各不相同 —— **必须逐处列读者**，⛔ 不能按「一类」一次性改（`准则 17`：半个修复比没有修复更误导）。
   - `W10`：读 `.env` 的是 `src/agent/llm_client.py` 等（`DEEPSEEK_API_KEY`），删掉 = 全线 LLM 停；⛔ 我不读它的值（只允许打印 `key_len`）。
5. **我现在能不能先做只读的那一半（只读半）**：**做了**（见下表），且**没动任何文件**。

| 条 | 只读读数（时刻/命令） | 结论 |
|---|---|---|
| T7 | 2026-10-29 文内普查；`grep -rn "check_market_breadth" src/ scripts/` ⇒ 定义处 + 测试处，**生产 0 调用** | 死闸；修它前先裁「接不接」 |
| 127 | 格内清单（22 处）**未逐条复核**（⚠ 我读的是清单，⛔ 不是源码） | 未普查，⛔ 不许当结论 |
| W10 | `git check-ignore -v .env` ⇒ `.gitignore:61:.env`（23:48 复核） | 隐患在；`git clean -X` 会删 |
| 115 | 不属本片（片外，「半个修复」）；已在 §3 有自己的五行 | 已登记，未动 |

---

### 甲-2 · S2 存量数据污染 / 不一致（6 条：A132 24 45 #201 #202 W29）

1. **改什么**
   - `W29` → 写者：`scripts/_qfq_gap_rerun.py`（回补器）+ **真正的主写者**（`web_server` 里的 `Scheduler` baostock 追加段 → tushare 兜底）。**根因不是回补器**：baostock 停滞 20 min 后兜底只覆盖**股票**（`stock_daily_qfq_new` 5,103,418 行 / 5,227 只，主表 7,536 只 7,536−5,227 = **2,309 只没被兜底**）。
   - `#202` → 写者：`minute_bars.timestamp` 的**两个写路径**（19 位带秒 / 16 位无秒）；阅读侧：凡按 `substr(timestamp,1,16)` 做键的地方。
   - `#201` → 列 `stocks.is_st`。**我实测无写者**：`src/data/universe.py:272` 的 `INSERT OR IGNORE INTO stocks (code,name,market,list_date)` 里**没有 is_st**，全仓无 `UPDATE stocks SET is_st`。
   - `A132` → `stock_daily`（或 `stock_daily_qfq`）里 `date>='2026-05-01'` 的 **998 行**无 `amount` 分母。
   - `24` → 成本口径 B/C 重跑（`#362`）；符号：`src/agent/factor_backtester.py` 的成本族 + `scripts/reverify_cost.py`。
   - `45` → PEAD 补 `ann_date` 后重测；符号：`scripts/pead_event_study.py`。
2. **怎么验证**（双向）
   - `W29`：`python -X utf8 scripts/_check_qfq_completeness.py --days 3 --strict` ⇒ 期望 `FAIL 0/3`、rc=0。**红的方向已经实测过**：2026-10-29 21:2x 回补前 = `FAIL 9/15`（逐日 0.8632–0.8637）⇒ 这条判据**不是恒绿**。
   - `#202`：`python -X utf8 -c "…GROUP BY LENGTH(timestamp)…"` ⇒ 期望两种长度**只剩一种**；红的方向 = 回补前 (16 → 9,363,464 / 19 → 11,702,536)。
   - `#201`：`SELECT is_st,COUNT(*) FROM stocks GROUP BY 1` ⇒ 期望无 NULL 且 `1` 有值；红的方向 = 现在 `[(0,7723),(NULL,938)]`，`1` **0 行**。
   - `A132`：`SELECT COUNT(*) … amount IS NULL` ⇒ 期望 0；红的方向 = 998。
3. **回滚**：R2（逐条）。⚠ `W29` 的回补已经发生过（21:36–21:52，**不是我做的**），它的回滚**不再零风险**（删 8,526 行）⇒ 若要说「退」，必须先裁。
4. **影响面**（谁在读，实测计数）
   - `stock_daily_qfq`：81 个源文件提到，`src/` 内 15 处 SQL 读。**关键消费者两条**：`src/ml/trainer.py::…`（`DISTINCT code >= 90%` 才用 qfq）、`src/agent/factor_backtester.py:541`（前缀 `("5","1")` 排除）。⇒ 回补**不是**「多几行而已」，它改变了这两条判据的输入。
   - `minute_bars`：78 个源文件，`src/` 内 43 处 SQL 读。⚠ 列名是 `timestamp`（⛔ 无 `trade_date`），按日过滤必须 `substr(timestamp,1,10)`。
   - `stocks.is_st`：读列的点只剩 4 处（`dividend_lowvol_selector.py:117`、`attribution.py:282`、`screening.py:61` 的 df 列、脚本 `_backtest_limitup{,_2}.py`）；**ST 逻辑已迁走**到 `src/utils/st_filter.py`（单一事实源，15 个模块引用）。⇒ 影响面比账本自称的「~12 处」**小**，而「~12」出自 `scripts/gap53_slices_proposal.py:93` 的**建议文字**，⛔ 不是普查。
   - `stock_daily.amount`：`factor_backtester` 的成交额/换手过滤 + `backfill_turnover_from_qfq.py`。
5. **只读半**：`W29`（21:2x 与 21:57 两次）、`#202`、`#201`、`A132`、`42`、`24` 的全部读数已贴在 `DONE.md §2`，本文件 §2 逐条重贴关键行。**没做**：`45` 的重测（要跑研究脚本，属「重跑」）。

---

### 甲-3 · S3 接线（3 条：A3 A26 60）

1. **改什么**
   - `A3` 步骤 3 → `scripts/`/`src/agent/factor_*` 里「重跑基本面因子」的入口；格内自称步骤 2 已落地（`finance_pit` **759,976 行** / `finance_pit_coverage` **172 行**，10-06 用户逐字授权），**步骤 3 接法待裁**。
   - `A26` → `src/agent/orchestrator.py` 的 `AI_SELECT_ENABLED`（默认 **False**，`orchestrator.py:1269-1271`）。
   - `60` → 无代码：`gh` CLI 未认证（`gh auth status` ⇒ not logged in，23:48 实测）。
2. **怎么验证**：`A3` = 重跑后 `SELECT COUNT(*) FROM finance_pit WHERE …` 与基线比较（**先固定基线**，⛔ 不许跑完再挑口径）；`A26` = 打开后跑一天，看 `strategy_signals` 里 `source='ai_select'` 行数从 0 → >0，且**同时**看 `paper_broker.FAST_TRACK_READ_ONLY=True` 仍挡着真实下单（这条是安全前提）。
3. **回滚**：`A3` = R2；`A26` = R3（开关改回 False，一行）；`60` = 无（不写任何东西）。
4. **影响面**：`A26` 打开 = 让**唯一由 LLM 产生信号**的通道进生产 ⇒ 读它的是 `orchestrator` 的决策链 + 两个账户；⚠ 但 `FAST_TRACK_READ_ONLY = True`（`src/simulation/paper_broker.py:27`）⇒ 只产信号不下单。`A3` 读它的是 `factor_backtester`/`factor_researcher` 的 PIT 取数。
5. **只读半**：`A26` 默认值 + 行号已核（读源码）；`A3` 的两张表行数已核；`60` 的 `gh auth status` 已跑。

---

### 甲-4 · S4 研究结论落地（10 条：6 2 A56 A57 A38 A52 A53 A88 A70 W59）

1. **改什么**：**这一片基本没有代码符号** —— 改动对象是 `docs/factor-composite-framework.md` / 预注册文件 / 台账结论，以及「研究方向」本身。唯一带代码的是 `W59`（`docs/factor-composite-framework.md §5.4` 要求的「换手/容量预算」字段，机制已建、字段未消费）。
2. **怎么验证**：每条**自己的判据**（格内写死）。⚠ 这批是 `D12`（无阈值 ⇒ 永不可收口）的重灾区：`A56/A57/A38/A52/A53/A88/A70` 的判据都是「结论被采纳」，**没有可复制命令**。⇒ 这类单子的「怎么验证」只能写成**文档级 diff**（改前/改后逐字对比），⛔ 不许伪装成技术验证。
3. **回滚**：R4。
4. **影响面**：读这些结论的是 `docs/` 的后续研究 + 我的下一轮判据；**不碰生产**。
5. **只读半**：`2`/`6` 的格内事实我读过（`2` = 第 2390 行附近、`6` = 前向影子「部分完成」）；其余**没有可读半**（它们要的是**裁决**，不是测量）。

---

### 甲-5 · S5 运行期失败 / 空响应（7 条，去重后 6 条：U8 1 52 #163 A131 W72）

1. **改什么**
   - `#163` → `src/agent/briefing.py` 里 `_llm.chat(...)` 的 `max_tokens=400`；根因是**推理模型吃 token** ⇒ `finish_reason='length'` + HTTP 200 ⇒ 正文空。
   - `A131` → 16 个 `LLMClient(` 构造点 / 调用点缺 `task=`（`src/agent/briefing.py:298/549/602`、`attribution.py:884` 已有；`orchestrator.py`、`memory.py`、`factor_generator.py` 等缺）。
   - `1` → `observation_factor_pnl` 的写者（**注意：`factor_pnl` 这张表在 `market_data.db` 里不存在**，实际表名 = `observation_factor_pnl`）。
   - `52` → `src/simulation/async_orders.py`（其 docstring 自称「跨日 pending 是设计」）。
   - `U8` → `src/agent/announcement_parser.py`（格内自称其处方**已被实现且被更强判据取代**）。
   - `W72` → ollama 服务（`http://localhost:11434/v1` 配好了，进程 0 个、端口 000）。
2. **怎么验证**
   - `#163`：`SELECT COUNT(*) FROM daily_briefings WHERE LENGTH(COALESCE(market_summary,''))<40` ⇒ 期望恒 0 增长；红 = 现在全表 **4** 行。
   - `A131`：`SELECT SUM(task IS NULL),COUNT(*) FROM (SELECT task FROM llm_calls ORDER BY id DESC LIMIT 500)` ⇒ 期望 NULL 比例单调降到 0；红 = 现在 **236/500 = 47.2%**（账本自称 44%，测于 2026-10-01 的 515 行）。
   - `52`：`SELECT status,COUNT(*) FROM pending_orders GROUP BY 1` ⇒ 期望无 `pending`；红 = 若出现 pending 且 age > 1 日。
3. **回滚**：`#163`/`A131` = R1；`1` = R2；`52` = R1。
4. **影响面**：`daily_briefings` 4 个源文件读（仪表盘/推送）；`llm_calls.task` 的读者是**成本归因**（`scripts/degenerate_llm_response_report.py`、`reverify_cost.py`）；`observation_factor_pnl` 10 个源文件提到、`src/` 内 0 条 SQL 直读（**读者可能在 scripts/** ⇒ 未普查）。
5. **只读半**：`#163` 4 行 / `A131` 236/500 + 15 列全名单 / `52` 149 行（cancelled 68、filled 81、**pending 0**）/ `1` `observation_factor_pnl` 31,461 行、`MAX(date)=2026-10-28` / `W72` 格内自称端口 000。**全部已贴**（§2 与 `DONE.md §2`）。

---

### 甲-6 · S6 清理孤儿（3 条：A31 A79 O4）

1. **改什么**
   - `A31` → 记忆索引生成器（仓内 `gen_memory_index.py` 一类，实际文件名见 `A31` 与 `_build_memory_index_b.py`）；动作 = 给孤儿文件**加索引行**或**归档**。
   - `A79` → 决策页 glob：`docs/decision-*.md`（单数）漏掉 `decisions-pending-*.md`。
   - `O4` → 计划任务 `FinAgent_ConceptBoard` 的 `LastTaskResult`（被打断却记 0）。
2. **怎么验证**：`A31` = 重新生成索引后 `孤儿数 == 0`，**且**「索引行数 == 文件数」两侧都数（`准则：计数闸必须断言下界 + 打出分母`）；`A79` = glob 命中数从 N → N+1 且新命中的是那份决策页。
3. **回滚**：`A31` = R4（索引文件是生成物，重跑即还原）；`A79` = R1；`O4` = R3（计划任务配置）。
4. **影响面**：`A31` 读索引的是**每次会话的上下文注入**（`MEMORY.md`）—— ⚠ 索引膨胀 = 每轮 token 成本（与 `#211` 同一根）。
5. **只读半**：`A31` 实测 **626 个记忆文件 / 428 行链接 / 198 孤儿（32%）**，而索引尾部自称 197/604（**过期**）。`O4` 的 `schtasks` 查询在我这会话里返回空（⚠ 未核，⛔ 不当「没有」）。

---

### 甲-7 · S7 待定口径 / 阈值 / 字段（4 条：27 #211 W41 W42）

1. **改什么**
   - `#211` → 会话注入量：`scripts/check_pending.py`（**55,456 字节**）+ 清单（**≈20 KB**）+ 宿主索引（**38,569 + 18,825**）+ 教训闸（**1,716**）≈ **135 KB/会话**。改动点 = 注入内容的**分层/裁剪**，⛔ 不是删守卫。
   - `W41` → 子项 E-1「Step 3.5 口径」（出处 `logs/tmp_handoff/D12-OUT-D5.json`）。
   - `W42` → 子项 E-2「#352 的 29 条字段取哪几条」。
   - `27` → `_fix_366_split_field` 的教训沉淀（长跑脚本写代码签名）。
2. **怎么验证**：`#211` = 注入总字节数**前后各量一次**（`wc -c`），且必须证明**信息没丢**（同一批事实改前后都能查到）—— ⛔ 只证明「变小了」= 半个判据。`W41/W42` 无技术验证（要的是**选择**）。
3. **回滚**：`#211` = R1 + R3（钩子配置）；`W41/W42` = R4。
4. **影响面**：`#211` 的读者 = **我自己（每轮上下文）**；裁错会让我**看不见**某些待办 ⇒ 症状是静默的。
5. **只读半**：`#211` 五个字节数已量（2026-10-29 夜）；`W41/W42` 的格内状态 = 「已点名 2026-10-07 · 卡在 PIT 前提 / 『写在哪』未定」⇒ **不是我能推的**。

---

### 甲-8 · S8 已授权运维 / 数据路（4 条：A8 A43 4 106）

1. **改什么**
   - `A43` → **git 分支状态**。⚠ 账本自称「当前分支 = `nightly/20260922-fixes`，169 个提交停在侧枝」；**2026-10-30 00:00 实测 = `develop`，HEAD `0e7bcde6`，`master` 最后一次是 2026-09-29 `33b6c9d0`，`master..develop` = 1,409，`develop..master` = 0，且 `master` 是 `develop` 的祖先（`is_ancestor_rc=0`）**。
     ⭐ **比「数漂了」更硬的一条：`nightly/20260922-fixes` 这条 ref 已经不存在**（`git for-each-ref | grep -i nightly` 零命中）—— 它在 **2026-09-29 22:34 被改名成 `develop` 并合过**（提交 `8ddbeeed` 逐字记着「改名 nightly/20260922-fixes->develop …分支债1618归零」）⇒ 账本那句话写的是 **09-23** 的状态。**详细取证与可重跑命令见 §2「乙-7」**。
   - `A8` → `#62/#63` + `#128–#134` 的运维序列（格内：先 dry-run（分钟抢拉保持暂停）→ 才重启分钟）。
   - `4` → `factor_registry` seed 自动同步。
   - `106` → 数据路 6 项（`datalen=500` 静默截断 / cache 淘汰算错 / itick `min(t)` / 残 bar 缓存 / 北交所地址错 / akshare 列契约）。
2. **怎么验证**：`A43` = `git rev-list --count master..develop` 归零，**且** `git diff --stat master develop` 与预期一致（⛔ 只看计数：合并方向错也会让计数变小）。`A8` = dry-run 报告的写入行数 == 实跑后增量（`准则 09`：接线 ≠ 生效）。
3. **回滚**：`A43` = ⚠ **我上一版写「不可回滚」是错的**：`master` 是 `develop` 的祖先 ⇒ 前进是**纯 fast-forward**，前置 `git branch pre-ff-master-<日期> master`（只加 ref）即可 `update-ref` 还原。⛔ 但它仍是对外动作 ⇒ 列 `NEEDS_USER`。`A8` = R2 + 运维前置。`4`/`106` = R1。
4. **影响面**：`A43` 的读者 = **所有基于 master 的克隆/部署**；`106` 的读者 = 所有数据采集链。
5. **只读半**：`A43` 的四条 git 读数已贴（23:48 实测）；`A8`/`4`/`106` 只读读过格内原文，**未定位符号**。

---

## §2 条目级落地单（24 条，五格齐全；⚠ 另有 **§2b 追加 4 张**，同格式、同冻结）

### 乙-1 · `W29` `stock_daily_qfq` 静默缺行（**这一条必须写成定点自检**）

1. **改什么**
   - 写者：`web_server` 进程内的 `Scheduler` 追加段（baostock → 停滞 20 min → tushare 兜底）。兜底函数是**只覆盖股票**的那一段（日志逐字：`tushare 兜底完成(99.8% 股票)` / `stock_daily_qfq_new: 5103418 行 / 5227 只`，而主表 **7,536 只**）。
   - ⚠⚠ **2026-10-29 23:52 的实测把「ETF 天天补不上」这个前提否掉了**（先说，免得按错的根因去改）：
     - 10-29 当日（23:57 复测，与 23:52 一致）：`stock_daily` **7,107** 行 —— 其中 `16%` **170 行**、`5xx` **947 行**（`volume>0` 的子集是 7,100 行）；`stock_daily_qfq` **6,930** 行，`5xx` = **947**（与主表**一一对上**）、`16%` = **0**。
     - 6,930 = 7,107 − 170（`16` 整类）− 7。**那 7 行是 `stock_daily` 有、`qfq` 无的全部（排除 `16` 后），且 7 行全部 `volume=0`（停牌）** ⇒ **当日真实缺口 = 0**（脚本头自己写着「停牌股本就没有 qfq 行」是合法缺失）。
     - 兜底函数 `_qfq_tushare_fallback` 的 docstring **自己逐字写着**「秒填 99.8% 股票 qfq（只缺 11 边缘股 + 基金[因子剔]）」⇒ 基金不在兜底范围内是**声明过的设计**，⛔ 不是「漏调 `fund_daily`」这个 bug。
     ⇒ ⭐ 所以本条的修法**不是**「给兜底加基金接口」；**未闭合的是另外三件**：(a) 让数据漏掉的那条路（baostock 停滞判定）没变；(b) 闸只比**行数**不比**内容**（脚本头两条限度自己写着）；(c) `16` 前缀整类**170 只 10-29 全不在 qfq 里**（`16%`：sd 170 / qfq 0）—— 兜底 docstring 只在括注里提了「基金」两个字，⛔ 这不是一份「整类不采集」的声明，`16` 至今**没找到主采集链侧的声明**。
   - 回补器：`scripts/_qfq_gap_rerun.py`（这次回补用的就是它，日志 `logs/tmp/_qfq/gap_rerun_20261029.log`）。
   - ⛔ **要改的不是回补器** —— 回补器只是把漏的补上；**让它漏的那条路没有变**。
2. **怎么验证**（**定点自检 —— 这是本条的核心**）
   - **何时**：**下一个交易日 15:00 之后**（不是今天。今天 10-29 的回补发生在 21:36–21:52，已过「收盘后第一次写入」这个点，所以今天再跑**看不见复发**）。⚠ 「下一个交易日」按本仓交易日历判，别按周几猜（`CLAUDE.md` 记着 09-25 中秋 / 09-26 周六的实伤）。
   - **命令（原样可复制）**：
     ```bash
     cd /c/Users/<USER>/finagent && python -X utf8 scripts/_check_qfq_completeness.py --days 3 --strict; echo "rc=$?"
     ```
   - **期望（绿）—— 下面这段是 2026-10-29 23:48 的逐字输出，⛔ 不是我复述的**：
     ```
     === stock_daily_qfq 行数完整性（⚠ 已排除 16）===
       ✅ 2026-10-29  6930/6930 = 1.0000
       ✅ 2026-10-28  6929/6929 = 1.0000
       ✅ 2026-10-27  6927/6927 = 1.0000

     阈值 = 0.995 · FAIL 0/3
     rc=0
     ```
     ⚠ **分母是 6,930（当日宇宙）**，不是 **947**（947 是「`5xx` 前缀」那个**子集**的数，回补对数时用的是它）—— ⛔ 两个数别混（`准则：复合产物的标量不是它组分的量`）。
   - **红的方向（双向夹逼）**：`FAIL k/3` 且打印 `🔴 缺行的日期: …`、`rc=1`。⚠ 这条判据**已实测会红**：2026-10-29 21:2x（回补前）= `FAIL 9/15`、逐日 0.8632–0.8637 ⇒ **不是恒绿**。
   - **⛔ 不许用 `freshness_sentinel` 判这件事**：它按 `MAX(date)` 判 ⇒ 缺行也 `lag=0`（脚本自己在红行下面逐字打印这句）。要判「行数」，只有 `_check_qfq_completeness.py`。
   - **自证（判据本身没坏）**：`python -X utf8 scripts/_check_qfq_completeness.py --selftest` ⇒ `selftest: 0 项不符`，其中包含一格「口径被破坏（0.973）⇒ 必须判不 ok」。
3. **结果发到哪里（⛔ 不写这一行，这条自检就没人看得见）**
   - 写 `C:/Users/<USER>\finagent\docs\openitems-triage-20261029\QFQ-SELFCHECK-<YYYY-MM-DD>.md`，内容只要两行：
     ① 原样命令；② 原样 `FAIL k/n` 行 + `rc=`。
   - 再在 `TRIAGE.md §0` 追加一行指针（`- <日期> 自检: FAIL k/n (QFO-SELFCHECK 文件)`）。
   - ⚠ **`W29` 的账本状态格不动**（⛔ 我不手改状态格；若自检红 ⇒ 进 `NEEDS_USER` 重新点名，不进「已收口」）。
   - 谁能看到：用户下次读 `docs/openitems-triage-20261029/` 或 `/goal` 时。⚠ 它**不在任何自动通路上**（`准则：一条不在自动通路上的断言 = 不存在`）⇒ 要自动，只能加计划任务 = **L1 改别人依赖的形状 = 需用户点头**。在点头之前，这条只能靠**人按日期看**。
4. **回滚**
   - **改代码那半**（兜底只覆盖股票）→ **R1**（前像 + 开关默认关）。回滚命令：
     ```bash
     cd /c/Users/<USER>/finagent && cp -p <改过的文件>.pre-W29-<时刻> <改过的文件> && python -X utf8 scripts/_check_qfq_completeness.py --days 3
     ```
     （跑完闸仍应 `FAIL 0/3` —— 回滚的是**写者**，⛔ 不是回补进去的数据。）
   - **回补那半**（21:36–21:52 已发生的 8,526 行）→ **R2，但 ⛔ 今天不零风险**：删 8,526 行是不可逆动作，且 `<EXCLUDED_DATA_ROOT>` 不是 git 仓库 ⇒ **要「退」必须先裁**，不在我的单子里。⇒ 这条的「回滚」只覆盖**我将来会改的那一半**。
5. **影响面**（谁在读）
   - `src/ml/trainer.py`（`DISTINCT code >= 90%` 才用 qfq）、`src/agent/factor_backtester.py:541`（前缀 `("5","1")` 排除）、`scripts/freshness_sentinel.py`（**看不见这类缺口**）。
   - 计数：81 个源文件提到 `stock_daily_qfq`，`src/` 内 15 处 SQL 读。
   - ⛔ **不要动 qfq 库本身**（team-lead 明令），也⛔ 不改探针。
6. **只读半（已做，读数带时刻）**
   - 2026-10-29 21:2x（回补前）：`FAIL 9/15`；逐日 0.8632 / 0.8635 / 0.8636 / 0.8637…；缺的前缀 top = 588/560/516/160/515/512/561；`stock_daily` 10-29 = 947 只 vs qfq 0；`MAX(date)=2026-10-29`。
   - 2026-10-29 21:57（回补后）：`FAIL 0/15` 全 ✅；`qfq 总行 = 11,744,660`；5xx 逐日 **947**。
   - 回补者日志逐字：「**949/949 只新增 · 累计 8526 行 · 失败 0 · 源侧无数据 0**」，后置检查 9 个日期 `缺=0 ✅`。
   - ⚠ **这两次读数之间的差不是我造成的**：回补由**另一个会话**在 21:36–21:52 做（`DONE.md §0` 记着），我在 21:57 复跑闸复核。

---

### 乙-2 · `minute_bars` 2026-10-22 缺 2,954 个代码

1. **改什么**：写者 = 分钟抢拉链（`scripts/backfill_minute.py` 一族 + `web_server` 内的分钟采集）；回补器需先确认源侧是否还有这一天。
2. **怎么验证**
   - 绿：修复后逐日 `COUNT(DISTINCT code)` 与邻日同级，且**两套分母都给**：
     ```bash
     python -X utf8 -c "import sqlite3;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/minute_bars.db?mode=ro',uri=True);print(c.execute(\"SELECT substr(timestamp,1,10) d,COUNT(DISTINCT code),COUNT(*) FROM minute_bars WHERE substr(timestamp,1,10) BETWEEN '2026-10-21' AND '2026-10-23' GROUP BY 1\").fetchall())"
     ```
   - 期望：`2026-10-22` 的 code 数 ≈ 3,000 以上（邻日水平）。
   - 红：现在 = **3,048 codes / 7,528 rows**（2026-10-22）。
3. **回滚**：R2（按 `(code, timestamp)` 前像；⚠ 不删别的日）。
4. **影响面**：78 个源文件提到 `minute_bars`；`src/` 内 43 处 SQL 读。⚠ 列名是 `timestamp`（⛔ 无 `trade_date`）。
5. **只读半（已做）**
   - 逐日表（10-15…10-29）已量；10-22 = **3,048 codes**。
   - **两个分母都对，⛔ 不许相减**（口径 = **拿 10-21 与 10-23 当参照日**，不是拿 10-29）：
     **（10-21 ∩ 10-23）里有、10-22 缺的 = 2,954 个代码**；**（10-21 ∪ 10-23）里有、10-22 缺的 = 2,998 个代码**。
     2026-10-29 23:53 实测复现：`|21|=6,009 · |22|=3,048 · |23|=6,003` ⇒ 交集口径 **2,954** / 并集口径 **2,998**（逐位相同）。
   - 形状：**1,659 段 / 27 个前缀 / 300 个半天有** ⇒ **不是「盘中整体中断」**（这一点我上一轮问错过，已订正）。
   - **NEEDS_USER 里的那句话，分母写在句子本体里**：
     > 「我批准回补 `minute_bars` 2026-10-22 缺失的 **2,954 个代码（口径 = 10-21 与 10-23 都有的代码里、10-22 缺的那部分；按两天的并集算是 2,998，两个数都对，⛔ 不能相减）** 的分钟线，并在回补前先告诉我源侧是否还留着这一天。」
   - **源侧答案（我已探，2026-10-29 23:51）**：Sina 5 分钟源 `datalen=1023` ⇒ 返回 **2026-09-22 → 2026-10-29** 共 1,023 根；`600000`/`000001` 两只都是 **2026-10-22 = 48 根** ⇒ **源还留着这一天，可回补**。⚠ 源是 **5 分钟线**（`SCALE="5"`），不是 1 分钟。
   - ⚠ **两个会挡住「直接跑」的环境事实（实测）**：
     - **解释器**：`scripts/backfill_minute.py` 在 `python`（= **3.14.6**）下**导入即崩**（`ModuleNotFoundError: No module named 'yaml'`）；须用 **Python 3.11**（`web_server` 起子进程时也是强制的 3.11：`if "Python311" in sys.executable else …Python311\python.exe`）。⇒ 命令里要写死 3.11 那条路径，⛔ 别用裸 `python`。
     - **时长**：脚本自己的限速 `DELAY_BETWEEN = 2.5` 秒/只 ⇒ 2,954 只 ≈ **2 小时**（⛔ 不是几分钟）。⚠ 这个估算**未做实跑抽样**，只按常量乘出来。

---

### 乙-3 · `#202` `minute_bars.timestamp` 同一列两种格式

1. **改什么**：写入侧归一（`timestamp` 一律 19 位 `YYYY-MM-DD HH:MM:SS`）+ 读取侧统一 `substr(timestamp,1,16)` 做键；符号 = 分钟写入函数（`backfill_minute.*` / `sina_client` 侧）。
2. **怎么验证**
   ```bash
   python -X utf8 -c "import sqlite3;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/minute_bars.db?mode=ro',uri=True);print(c.execute('SELECT LENGTH(timestamp),COUNT(*) FROM minute_bars GROUP BY 1 ORDER BY 1').fetchall())"
   ```
   红（现在）：`[(16, 9363464), (19, 11702536)]`；绿（修后）：只剩一种长度（或旧数据全部迁移完）。**双向**：迁移**不得**改变 `(code, 分钟)` 的去重计数 —— 修复前后各量一次 `COUNT(DISTINCT code||substr(timestamp,1,16))`，必须相等。
3. **回滚**：R2（⚠ 771 万行 → 前像文件可能几 GB ⇒ 先在**库副本**上试，再上生产；生产回滚 = 从副本整表换回，属重操作 ⇒ 需点头）。
4. **影响面**：所有按字符串比较时间的地方；778,222 个 `(code, 分钟)` 两格式并存 ⇒ 该分钟的 bar 被**算两次**或**判缺失**，读的人不会报错。
5. **只读半（已做，2026-10-29 23:57–23:58 实测）**
   - `LENGTH(timestamp)` 分布：**16 位 9,363,464 · 19 位 11,702,536 · 其它 0 · 总 21,066,000**。
   - **778,222 这个数我复算过了**（原表里它是别人给的、我标过「未核」）：同一 `(code, substr(timestamp,1,16))` 在**两种长度下都出现**的组数 = **778,222**。
   - ⭐ **三方自洽**（这才是「两条路各算一次再比」）：`总行 21,066,000 − distinct(code,分钟) 20,287,778 = 778,222` = 上一条的重合组数 ⇒ 每个重合组**恰好**多出一行，**没有第三种重复机制**。
     ⚠ 反面：若不相等，就说明还有别的重复来源（例如同格式内的完全重复），那时这条「迁移只改格式」的前提就不成立。
   - **未做**：迁移的实测（写生产库，要点头）。

---

### 乙-4 · `#201` `stocks.is_st` 是死列（**两个后果必须分开说**）

1. **改什么**
   - 事实：**无写者**。`src/data/universe.py:272` 的 `INSERT OR IGNORE INTO stocks (code,name,market,list_date)` **不含 is_st**；全仓无 `UPDATE stocks SET is_st` ⇒ 这列永远不会有 `1`。
   - 三条可选落地形状（⛔ 由用户裁，不是我选）：
     - ① 给写者补真值（数据源要有 ST 标记；`valuation_baostock_hist.is_st` 是**活列**，可作参照）；
     - ② `DROP COLUMN`（SQLite 3.35+ 支持）+ 把剩余读点改走 `src/utils/st_filter.py`；
     - ③ 保留列 + 在列注释里写「死列，⛔ 不许读」，并给 `screening.py` 那处 `df["is_st"] == 0` 加显式拒绝。
2. **怎么验证**
   ```bash
   python -X utf8 -c "import sqlite3;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True);print(c.execute('SELECT is_st,COUNT(*) FROM stocks GROUP BY 1').fetchall())"
   ```
   红（现在，2026-10-29 22:01 实测）：`[(None, 938), (0, 7723)]`，总行 8,661，`DISTINCT code` 8,661，**`is_st=1` = 0 行**。
   ⚠ 账本自称「0 = 7,709 / NULL = 908」—— **已漂**（差 14 / 30）。
3. **回滚**：① = R2；② = DDL（**不可逆** ⇒ 必须先整表前像）；③ = R1。
4. **影响面（两个后果，⛔ 不许合成一句「全是死闸」）**
   - **后果 A**：凡「排除 ST」的逻辑用这列 ⇒ **什么也没排除**（`is_st=1` 永远 0 行）。但 **ST 逻辑已经迁走**：`src/utils/st_filter.py::is_st_name` 是单一事实源，**实测 15 个模块 import 它**（`factor_backtester`/`factor_generator`/`hunter_strategy`/`knowledge_graph`/`news_event_gate`/`orchestrator`/`trading_daemon`/`limit_up`/`market_breadth`/`replay.asof`/`replay.driver`/`historical_quotes`/`replay.universe`/`async_orders`/`execution_ledger`）。⇒ 后果 A **今天的实际暴露面小**。
     ⚠ 但仓里还有**两份各自实现的 `_is_st_name`**（`src/agent/attribution.py:158`、`src/agent/dividend_lowvol_selector.py:92`）⇒ 「单一事实源」实际是 **1 个 + 2 份拷贝**；拷贝与源的判据是否逐字相同 **我未复核**。
     ⭐⭐ **2026-10-30 00:01 复核完了（team-lead 点名的关键一条）—— 5 份实现，全库 8,030 个名字上只有 1 组分歧**：

     | 实现 | 判据（逐字） | 与 SSoT 的关系 |
     |---|---|---|
     | `src/utils/st_filter.py:68`（**SSoT**） | `name.startswith(ST_PREFIXES)`，`ST_PREFIXES = ("*ST","ST","SST")`（`:45`） | 基准 |
     | `src/agent/attribution.py:162` | `startswith("ST") or startswith("*ST") or startswith("SST")` | **集合相同**（只是不写成 tuple） |
     | `src/agent/dividend_lowvol_selector.py:100` | 同上 + `if not isinstance(name,str): return False` | **集合相同**，多一道类型闸 |
     | `scripts/_dtinstnet_composition_control.py:63` | 同上 | **集合相同** |
     | `src/agent/trading_daemon.py:3242 _get_is_st` | `*ST\|S*ST → 2`；`ST\|SST → 1` | ⭐ **超集：多一个 `S*ST`** |

     - **实测（8,030 个 distinct name，⛔ 不是抽样）**：只有 **6 个**名字分歧，全是 `S*ST…(退)` —— `S*ST托普(退) 000583` / `佳纸 000699` / `精密 600092` / `国瓷 600286` / `金荔 600762` / `龙昌 600772`。四个 `_is_st_name` 判 **False**，`trading_daemon._get_is_st` 判 **True**。
     - **方向 ⚠ 与预期相反**：不是「拷贝落后」，而是**被判为权威的 SSoT 少了一类**（`S*ST` 是真实的 ST 标记：S=未股改 + *ST）。⛔ 但 `S*ST` 本身也不在 `SST` 前缀里，所以四个副本**同时**漏。
     - **今天的实际暴露 = 0**（实测 00:02）：这 6 个 code 在 `stock_daily` 里 **全 0 行**（已退市，无任何行情）⇒ 分歧**今天是不可达的**。⚠ 这是**时点量**：`stocks` 表若哪天补进带数据的 `S*ST` 名字，SSoT 会判「不是 ST」。
     - **最尖的一处**：`src/agent/trading_daemon.py:22` **一边 import 了 SSoT 并注释「ST 判定单一事实源」**，`:3242` 一边自己定义了一套**不同**的前缀集，`:1754` 用的正是自己那套 ⇒ **同一个文件里两条判据**。
     - **边界值差异（另一类，⛔ 与上面那 6 个不是同一件事）**：`None`/`NaN`/`0` 上 `dividend_lowvol` 返 `False`（有 `isinstance` 闸），SSoT/`attribution`/`_dtinstnet` **抛 `AttributeError`**。⚠ `trading_daemon._get_is_st` 的**实际行为不是抛**：它先做 `name = r[0] or ""` 且外层有 `except Exception: return 0` ⇒ 现场是**失败安全**。我表里那格 `AttributeError` 是**直接调函数体**的结果，⛔ 别当成线上行为。
     - ⚠ 复算方式（可重跑）：用 `ast` 逐字取出各自的函数体再 `exec`（⛔ 不是我照抄一份），对 `SELECT DISTINCT name FROM stocks` 全量比对。⚠ 该脚本在 `%TEMP%`，**未入库** —— 要长期留就得先裁「放哪」（⛔ 不许落进它自己扫描的命名空间）。
     - **逐字节相同的答案：不相同**（2026-10-30 00:21 实测，md5 取的是**函数体源码文本**的 utf-8 字节，⛔ 不是整个文件）：

       | 路径::符号 | 函数体 md5 | 文件 md5 |
       |---|---|---|
       | `src/utils/st_filter.py::is_st_name`(:61) | `070de6d7e1170adf6ff0892b7e837c06` | `a67c90f560419e34c0bddd3a3cfa1f5f` |
       | `src/agent/attribution.py::_is_st_name`(:158) | `de2589b66bb55929f24e3eeed46d4ac1` | `595bfadbc35354545f48a7aec4b98414` |
       | `src/agent/dividend_lowvol_selector.py::_is_st_name`(:92) | `e8021ad5f9538363007979474aba0c77` | `f9927c90b4af88013c8f1185fb75ffcb` |
       | `scripts/_dtinstnet_composition_control.py::_is_st_name`(:60) | `565d84c56b84e997b5f81fe027aadc46` | `4e6ef15abd6a10eeca2099c200c55dac` |
       | `src/agent/trading_daemon.py::_get_is_st`(:3242) | `1edf0115e1cf35c4b4aaf8ace5cf8ab2` | `c1cf377d3b628d02e5923caa3a5c6069` |

       ⚠ 三份 `_is_st_name` **md5 全不同 ⇒ 不是逐字节相同**；差异**只在守卫那一行**，判据那一行三份**逐字相同**：
       `attribution` = `if not name:` · `dividend_lowvol` = `if not isinstance(name, str):` · `_dtinstnet` = `if name is None:`，三者的最后一行都是
       `return name.startswith("ST") or name.startswith("*ST") or name.startswith("SST")`。
       ⇒ **同名不同字节，但判据等价**（8,030 个真名字上同值）；⛔ 别把「md5 不同」读成「判据不同」。
   - **后果 B**：凡写 `WHERE is_st = 0` 的地方 ⇒ **NULL 行被 SQL 三值逻辑静默剔掉**（938 行），而这 938 行**与 ST 无关**（它们是「没填过」）⇒ 这不是「少排了 ST」，是「**多排了 938 只正常股**」。
   - 读列的**具体点**（实测）：`src/agent/dividend_lowvol_selector.py:117`（读进 df，但 ST 判定在 `:297/:396` 用名字前缀）、`src/agent/attribution.py:282`（SELECT 出来，`_is_st_name` 决定）、`src/analysis/screening.py:61`（`df["is_st"] == 0`，且外面有 `"is_st" in df.columns` 守卫 ⇒ **列不在时过滤器静默跳过**）、脚本 `_backtest_limitup.py:41` / `_backtest_limitup2.py:25`。
   - ⚠ 账本自称「全仓这样的处 ~12 个」—— 出处是 `scripts/gap53_slices_proposal.py:93` 的**建议文字**，⛔ 我的 `grep -rnE "is_st *(=|IS) *(0|1)"` 全仓只命中 **6 条**（含 2 条脚本 + 1 条注释）⇒ **「~12」未经普查，⛔ 不许当分母**。
5. **只读半**：上表 + 上面 4 个读点 + 154 条 `is_st` 命中的全清单（`src/` 全量打印过，23:48）。**未做**：那 4 处是否**在自动通路上**（要逐个追调用方）。

---

### 乙-5 · `backlog_auth_unlock_probe.py` 的 `FLOOR=100` 与**假归因消息**

1. **改什么**：`scripts/backlog_auth_unlock_probe.py::FLOOR`（`:54`，值 `100`）与 `:81` 的三合一判断：
   `if len(rows) != rep["open"] or len(rows) < FLOOR or sum(dist.values()) != rep["total"]:` ⇒ **三个不同原因共用一句** `⛔⛔ 口径分歧 …` + `return 2`。
   - 改法：**拆成三条各自的消息与各自 rc**（⛔ 不改阈值本身 —— 阈值是口径，要先裁）。
2. **怎么验证**
   ```bash
   cd /c/Users/<USER>/finagent && python -X utf8 scripts/backlog_auth_unlock_probe.py; echo rc=$?
   ```
   - 红（现在）：`rc=2` + 打印「口径分歧」，而**只有 FLOOR 那一条为真**（`len(rows)==rep["open"]`、`sum(dist)==rep["total"]` 都为假才叫分歧）。
   - 绿（改后）：三格各自能**单独**触发；喂靶三向：把 FLOOR 临时抬到 1000 ⇒ 只出「行数低于下界」；把某条 state 改坏 ⇒ 只出「分布和不等」；正常 ⇒ rc=0。
3. **回滚**：R1。
4. **影响面**：读者 = 我（授权解锁判据）+ 账本闸。⚠ 若有人按 rc=2 当作「账本口径坏了」，会去改**账本**而不是改**探针**——这就是这条的真正代价。
5. **只读半（已做，2026-10-29 23:58:27 实测）**
   - `python -X utf8 scripts/backlog_auth_unlock_probe.py` ⇒ **`rc=2`**，逐字：
     ```
     四值分布: {'unknown': 128, 'not_todo': 24, 'open': 93, 'done': 333}  sum= 578  total= 578
     未收口 (_state_of==open) = 93    data['open'] = 93
     ⛔⛔ 口径分歧 —— 本脚本的 open 谓词与 backlog_status 不一致，或账本/解析器坏了。
     ```
   - **把 `:81` 那个 if 的三个子句逐个求值**（这才是「假归因」的证明，⛔ 不是看输出的语气）：
     | 子句 | 实测 | 真假 |
     |---|---|---|
     | `len(rows) != rep["open"]` | 93 != 93 | **假** |
     | `len(rows) < FLOOR` | 93 < 100 | ⭐ **真 ← 唯一的触发者** |
     | `sum(dist.values()) != rep["total"]` | 578 != 578 | **假** |
     ⇒ 打印的「**口径分歧 / 解析器坏了**」**一个字都不对应**真正触发的那条。按这句去查，会去查**账本**，而该改的是**探针**。
   - ⚠ 量这一条时我踩了自己一次：第一次用 `| tail` 取输出，`$?` 拿到的是 `tail` 的 **rc=0** ⇒ **管道把 rc 洗白了**（`准则 07`）。去掉管道重跑才是 `rc=2`。
   - **命令原文（⛔ 这一行报出来的 rc 是假的）**：
     ```bash
     cd /c/Users/<USER>/finagent && python -X utf8 scripts/backlog_auth_unlock_probe.py | tail -12; echo "rc=$?"
     ```
     打印 `rc=0`；**真实 rc = 2**。
     ✅ 同一条命令**去掉管道**：`python -X utf8 scripts/backlog_auth_unlock_probe.py; echo "rc=$?"` ⇒ `rc=2`。
   - ⭐ **同类第二例（2026-10-30 00:2x 我自己又踩了一次，⚠ 这次还差点没发现）**：
     ```bash
     C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 scripts/_scan_qfq_ratio_median.py \
       --from-year 2026 --to-year 2026 --out /tmp/x.csv | tail -5; echo "rc=$?"
     ```
     同样打印 `rc=0` —— 那不是这个脚本的 rc，是 `tail` 的。
     ⭐ 正确写法：`cmd > /tmp/out.txt 2>&1; echo "真实 rc=$?"; tail -3 /tmp/out.txt`。
     ⚠⚠ **这一条比前一条更坏**：我按正确写法重跑，`真实 rc=0` —— **恰好也是 0**。
     ⇒ ⛔ **「假 rc 与真 rc 同值」时，从输出上完全看不出来**。这不是「我这次没被坑」，
     是**这次被坑了也不会知道**（`准则 16`：代理量在**两个方向**上都会骗你）。判据只能是**形状**：
     ⭐ **凡 `echo $?` 与管道同处一行，那个数一律作废**，不管它显得多合理。

**乙-5 的附带义务：其他有固定下界的地方（只列不改）** —— 见 **§4 + §4.1**：逐条判过 12 条，另按文件名列出其余 50 个文件（含 4 个期货，按红线不读）。⚠ ⛔ 我一条都不改。

---

### 乙-6 · `W10` `git clean -X` 会删 `.env`

1. **改什么**：`.gitignore`（第 61 行 `.env`）+ 任何写 `git clean -X` 的脚本/文档/提示词。
2. **怎么验证**：`git check-ignore -v .env` ⇒ `.gitignore:61:.env`（红：没有输出 = 未被忽略）。另一半：`git status --porcelain --ignored | grep -c '^!!'` 必须 >0（否则「被忽略」这个前提不成立）。
3. **回滚**：R3。
4. **影响面**：读 `.env` 的 = `src/agent/llm_client.py`（`DEEPSEEK_API_KEY`）；删了 = 全线 LLM 停。⚠ 我**不读它的值**。
5. **只读半**：23:48 `git check-ignore -v .env` ⇒ `.gitignore:61:.env`。

---

### 乙-7 · `A43` master 落后（**账本描述已过期两代**）

1. **改什么**：无代码符号 —— 是**分支策略**决定（是否把 master 前进到 develop）。⛔ 不是「去合 nightly 侧枝」，那个侧枝**已经不存在了**（见下 5）。
2. **怎么验证**（⛔ 四条命令分开跑、各自看各自的行；team-lead 已独立复现，本节输出与他的逐字一致）
   ```bash
   cd /c/Users/<USER>/finagent && git rev-parse --abbrev-ref HEAD && git rev-parse --short HEAD
   git rev-list --count master..develop && git rev-list --count develop..master
   git log -1 --format="%h %cd" --date=format:'%Y-%m-%d %H:%M' master
   git merge-base --is-ancestor master develop; echo "is_ancestor_rc=$?"
   ```
   **2026-10-30 00:00:05 实测逐字**：
   ```
   develop
   0e7bcde6
   1409
   0
   33b6c9d0 2026-09-29 22:27
   0e7bcde6 2026-10-28 08:46
   is_ancestor_rc=0
   ```
   - 绿（若决定前进）：`master..develop == 0` 且 `develop..master == 0`（两向都归零 —— 单向断言对「合错方向」失明，`准则 05`）。
   - 红（现在）：`master..develop = 1,409`。
   - ⭐ **`is_ancestor_rc=0` 是本条最重要的一条**：master 是 develop 的**严格祖先** ⇒ 前进 master 是**纯 fast-forward**，**不存在冲突清单** ⇒ 我上一版写的「先在临时分支试合并、把冲突清单给我看」**是错的，撤销**。

   **⭐ 可直接贴进表格的一行（2026-10-30 00:20:55 实测）**：

   | 量 | 命令 | 输出 |
   |---|---|---|
   | 当前分支 / HEAD | `git rev-parse --abbrev-ref HEAD; git rev-parse --short HEAD` | `develop` / `0e7bcde6` |
   | master 落后多少提交 | `git rev-list --count master..develop` | `1409` |
   | 反向（develop 落后 master） | `git rev-list --count develop..master` | `0` |
   | master 最后一次提交 | `git log -1 --format="%h %cd" --date=iso master` | `33b6c9d0 2026-09-29 22:27:06 +0800` |
   | **最近一次 fetch** | `ls -l .git/FETCH_HEAD; cat .git/FETCH_HEAD` | **`2026-10-07 23:40`**，内容两条：`branch 'develop' of C:/Users/<USER>/_envpurge`、`branch 'master' of C:/Users/<USER>/_envpurge` |

   ⚠ 关于「最近一次 fetch」这一格，要说清两件事，⛔ 别把它读成「和上游同步过」：
   1. `git remote -v` **零输出**、`git config --get-regexp '^remote\.'` **零输出** ⇒ **本仓没有配置任何 remote**。
   2. 那唯一一次 fetch（10-07 23:40）的来源是**本机路径** `C:/Users/<USER>/_envpurge`，⛔ 不是网络上游 ⇒ **这个时间戳只说明「最后一次本地拉取」，不说明「与远端同步到哪天」**（`准则 16`：proxy 量在两个方向都可能骗人）。
3. **回滚**：⚠ **能回滚，但只在动手那一瞬间**：`git branch pre-ff-master-<日期> master`（⛔ = 只加一个 ref，不动工作树、不动别人）⇒ 出事就 `git update-ref refs/heads/master <旧 sha>`。
   ⚠ 判据：**这条回滚在任意点被打断，留下的都只是多一个 ref 或 ref 没变** ⇒ 满足 `准则 03`。⛔ 但**推进 master 仍是对外动作**（任何基于 master 的克隆/部署会看到 1,409 个新提交）⇒ 进 `NEEDS_USER`。
4. **影响面（谁在读 master）**：`git remote -v` **实测无输出** ⇒ **本仓没有远端**；`git branch -a` 只有 `develop`/`master` 两条 ⇒ 读 master 的只有**本机**的部署/克隆。⚠ 但这条读数的时效性依赖「没人在这台机器外加远端」，我**判不了**。
5. **只读半（已做，2026-10-30 00:00–00:02）—— 账本那句话错在两处**
   - `git branch --format=...` / `git for-each-ref | grep -i nightly` ⇒ **`nightly/*` 一条 ref 都没有**（两次独立通路，`准则 07`）。
   - 它去哪了？`git log --all --grep='nightly/20260922'` 找到 **`8ddbeeed`（2026-09-29 22:34）** 逐字：
     > `A43 两件已执行:合并(update-ref只动ref,干净worktree验收2090passed/1failed带七要素waiver,共用树指纹前后不变)+改名(nightly/20260922-fixes->develop,五条断言全过)=>分支债1618归零;但不闭:审计不许close的依据已被改变,同K1同型需独立复核`
     ⇒ **侧枝在 09-29 就被改名成 `develop` 并合并了**，`A43` 那条「169 个提交停在侧枝」写的是 **09-23 的状态**（09-26 的 `42837ff6` 自己记着它已 `169 → 231 → 522` 线性增长）⇒ **描述过期了三个月里的两代**，⛔ 不是「漂了 8×」这么简单：**被点名的那个对象已经不存在**。
   - ⚠ 而且那条提交**自己写着「但不闭」**（理由：审计不许 close 的依据被改变了，需独立复核）⇒ **这条要不要收口，取决于那个「独立复核」，不取决于合并本身**。⛔ 我没做那个复核。

> ⭐ **请把这句话原样带进交接块**：**账本 `A43` 的状态描述已过期（侧枝名与 169 都已不成立）；待裁的那件事（要不要把 master 前进到 develop）不变。**
> ⭐ 两件事分开记：**状态格过期 ≠ 决策失效**（`准则：状态符号一义` 的同族）。

---

### 乙-8 · `A31` 记忆库孤儿

1. **改什么**：索引生成器（`gen_memory_index.py` / `_build_memory_index_b.py` 一族）+ 198 个孤儿文件的归属决定。
2. **怎么验证**：重新生成后两侧同时数 —— ① 文件数（`rglob("*.md")`）② 索引行数；断言 `孤儿 == 0` **且** `索引行数 == 文件数`（⚠ 单侧断言在「放松」方向失明，`准则 05`）。
3. **回滚**：R4（索引是生成物，重跑即还原）。
4. **影响面**：读者 = 每次会话的 `MEMORY.md` 注入 ⇒ 索引膨胀 = token 成本（与 `#211` 同根）。
5. **只读半**：**626 文件 / 428 链接 / 198 孤儿（32%）**；索引尾自称 197/604（**过期**）。

---

### 乙-9 · `123` 死/重复脚本

1. **改什么**：删除或合并 —— 账本自称「6 个 readiness checker、5 个 money-flow 写入方、7 个 backfill 变体」；⚠ 我读到的审计口径是 **38 / 7 / 12**（不一致 ⇒ 先统一口径再删）。
2. **怎么验证**：删除前必须**先做依赖普查**（`准则：判「可以排除」之前先量「谁在靠它活」`）：
   ```bash
   cd /c/Users/<USER>/finagent && python -X utf8 -c "import pathlib,re,sys;n=sys.argv[1];hits=[str(p) for p in pathlib.Path('.').rglob('*') if p.suffix in ('.py','.ps1','.bat','.md','.json') and n in p.read_text(encoding='utf-8',errors='replace')];print(len(hits));print('\n'.join(hits[:20]))" <脚本名>
   ```
   绿：只命中自己；红：命中调度器/文档/计划任务。
3. **回滚**：删除是**不可逆**的（本仓 `is a git repository: false` 的目录除外；⚠ 工作树未提交内容无版本） ⇒ 删除前必须 `cp -p` 到 `<EXCLUDED_DATA_ROOT>/_trash/<日期>/`。
4. **影响面**：读者可能是 `.bat` / 计划任务 / 文档里的命令示例 —— **grep 脚本内容不够，还要查计划任务**。
5. **只读半**：只读了账本原文；**未普查**。

---

### 乙-10 · `#211` 会话注入量 ≈135 KB

1. **改什么**：`scripts/check_pending.py`（55,456 B）、清单（≈20 KB）、宿主索引（38,569 + 18,825 B）、教训闸（1,716 B）。
2. **怎么验证**：`wc -c` 前后各一次 **且** 抽 5 条事实证明改后仍可达（信息没丢）。
3. **回滚**：R1 + R3（钩子配置）。
4. **影响面**：读者 = 我每轮上下文；裁错 ⇒ 静默看不见待办。
5. **只读半**：五个字节数已量。

---

### 乙-11 · `#199` 多 watchdog 并存

1. **改什么**：`FinAgent_Watchdog` 的启停判据（`_AGE LSS 180` 心跳新鲜度启发式）—— 缺的是**形状**：心跳原地卡死 >180 s 时会**再起一个**，且它自己**永不退出**。
2. **怎么验证**：起 1 个 watchdog → 人为让心跳停 200 s → 期望**不产生第 2 个进程**（`tasklist | grep -c python` 前后不变）；红 = 出现 2 个。
3. **回滚**：R3（计划任务）+ R1。
4. **影响面**：读者 = 定时任务本身 + 告警；⚠ 我实测过「按命令行子串数进程会数到孤儿/旁观者」⇒ 验证命令必须用 `psutil` 的 pid/父子关系，⛔ 不用 `grep` 计数。
5. **只读半**：`_AGE LSS 180` 已在脚本里（读源码确认），多实例是**格内自称**，我未复现。

---

### 乙-12 · `14` 699 万根期货分钟线（**红线，跳过**）

1. **改什么**：**不碰**。用户逐字红线：期货相关一律跳过。
2. **怎么验证**：N/A。
3. **回滚**：N/A。
4. **影响面**：N/A。
5. **只读半**：**没读**（连目录都不进）。本条目只做登记，⛔ 我不给单子。

---

### 乙-13 · `60` `gh` CLI 未认证

1. **改什么**：仓库配置（PAT）—— ⛔ 属凭证，我不动。
2. **怎么验证**：`gh auth status` ⇒ 绿：`Logged in to github.com`；红（现在）：`You are not logged into any GitHub hosts`。
3. **回滚**：R3（`gh auth logout`）。
4. **影响面**：`A24` 的 Release 检查、`A43` 的 PR/合并。
5. **只读半**：23:48 复核，仍未登录。

---

### 乙-14 · `A3` 步骤 3「重跑基本面因子」

1. **改什么**：`finance_pit` 的下游重跑入口（接法**待裁**）；`finance_pit` = 759,976 行 / `finance_pit_coverage` = 172 行（步骤 2 已落地）。
2. **怎么验证**：重跑前后各量 `finance_pit` 的 `MAX(date)` 与覆盖代码数，**并固定基线再跑**（⛔ 不许跑完再挑口径）。
3. **回滚**：R2。
4. **影响面**：`factor_backtester`/`factor_researcher` 的 PIT 取数。
5. **只读半**：两张表行数已核。

---

### 乙-15 · `A132` 998 行无分母

1. **改什么**：三种落地形状未裁（① NULL-not-0 + `MISSING` 第三态 + 缺口登记表；② 保持现状，仅进只读审计；③ 其他）。
2. **怎么验证**：⚠ **998 我这一轮复算不出来** —— 它依赖两个**已不在仓里**的探针（`_a132_state.py` / `_a132_probe.py`，`ls scripts/ | grep -i a132` 实测为空），且它量的不是「`stock_daily.amount IS NULL`」而是「**money_flow 行拿不到 `stock_daily.amount` 做分母**」。
   - 我实测的两个**相邻但不等价**的数（23:49）：`stock_daily` 全表 `amount IS NULL` = **883,907**；其中 `date>='2026-05-01'` = **22,546**。⇒ ⛔ **这两个都不是 998**，别拿它们冒充。
   - 可复用的入口是仓里的纯函数 `src/data/money_flow.py::money_flow_caliber` 与 `scripts/money_flow_caliber_audit.py`（⚠ 后者我没跑：要先确认它是否只读）。
   - 绿 = 998 桶「每条都有登记」或 = 0；**红 = 998 增长**。⚠ 判据要**先重写成一个能跑的探针**，否则这条永远判不了（`D12`）。
3. **回滚**：R2。
4. **影响面**：成交额/换手类因子的分母；**997/998 是停牌日**（本地无源可补）⇒ 「补数」这条路基本不存在，只能选「怎么标」。
5. **只读半**：998 = **996** 条五列全 NULL 的回写 + **2** 条 LEGACY（`301697`/`601123`，均 2026-09-01）；997/998 停牌 —— ⚠ **这三条全是格内原文的转述**（出处：`docs/backlog-master-20260917.md` 的 `A132` 行，它自称三处互校 `998/998/2`），**我没有复算**。

---

### 乙-16 · `42` + `24`（估值列 / 成本口径）

1. **改什么**：`42` = `stock_daily.pe_ttm/pb/total_mv/circ_mv` 四个死列（23:48 实测 **12,875,495 行 / 非空 0**）；真值在 `stock_daily_qfq` / `daily_basic_monthly` / `valuation_baostock_hist`。`24` = 成本口径 B/C（`#362`）。
2. **怎么验证**：`SELECT COUNT(*), COUNT(pe_ttm), COUNT(pb), COUNT(total_mv), COUNT(circ_mv) FROM stock_daily` ⇒ 红（23:48 实测）：`12875495, 0, 0, 0, 0`。
3. **回滚**：R2 / 无（口径）。
4. **影响面**：读 `pe_ttm/pb` 的因子与仪表盘；⚠ 读它们的地方**今天拿到的全是 NULL**，若哪处「看起来有值」⇒ 它读的是别的表。
5. **只读半**：四列 0 非空已核；成本口径 B/C 的格内原文已读。

---

### 乙-17 · `#163` 简报空/极短（+ `max_tokens=400`）

1. **改什么**：`src/agent/briefing.py` 的 `_llm.chat(..., max_tokens=400)` ⇒ 推理模型把预算吃在 `reasoning_tokens` 上，`finish_reason='length'` + HTTP 200 + 正文空。
2. **怎么验证**：
   ```bash
   python -X utf8 -c "import sqlite3;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True);print(c.execute(\"SELECT COUNT(*) FROM daily_briefings WHERE LENGTH(COALESCE(market_summary,''))<40\").fetchone())"
   ```
   红（现在）：`(4,)`，全表 158 行；近 12 条的 `market_summary` 长度在 **132–2,083** 字节之间（132 的那几条就是「极短」）。绿：这个计数**不再增长**（⛔ 不是「变成 0」—— 历史行改不了）。
3. **回滚**：R1。
4. **影响面**：读 `daily_briefings` 的有 4 个源文件（仪表盘/推送）。
5. **只读半**：158 行 / 4 条极短 / 近 12 条长度已量。⚠ 账本自称「33% 失败」是**旧口径**，我未复算。

---

### 乙-18 · `A131` `llm_calls.task` 缺失

1. **改什么**：给缺 `task=` 的调用点补上路由名。`LLMClient(` 在 `src/` 内 **16 处 / 10 个文件**；已有 `task=` 的：`briefing.py:298/549/602`、`attribution.py:884`（另有 `orchestrator.py`、`memory.py`、`factor_generator.py`、`factor_researcher.py` 的部分点）。
2. **怎么验证**：
   ```bash
   python -X utf8 -c "import sqlite3;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True);print(c.execute('SELECT SUM(task IS NULL),COUNT(*) FROM (SELECT task FROM llm_calls ORDER BY id DESC LIMIT 500)').fetchone())"
   ```
   红（现在）：`(236, 500)` = **47.2%**。绿：补完后新调用 `task IS NULL` 比例 → 0（⚠ 历史 7,167/10,108 改不了）。
   ⚠ 账本自称「515 行里 226 行 = 44%（测于 2026-10-01）」—— **数已变**，口径对（都是比例），值不同。
3. **回滚**：R1。
4. **影响面**：`task` 的读者 = 成本归因脚本（`degenerate_llm_response_report.py`、`reverify_cost.py`）与 `check_pending.py` 的 LLM 段。
5. **只读半**：`llm_calls` **15 列**（含 `task`/`account`/`origin`）已全量打印；近 500 行按 task 分布：`<NULL> 236 / announcement_parser 233 / briefing 9 / strategist 5 / attribution 5 / factor_researcher 4 / factor_generator 3 / weekly_summary 2 / learning_officer 2 / reflector 1`。

---

### 乙-19 · `52` 挂单无过期

1. **改什么**：`src/simulation/async_orders.py` —— ⚠ 其 docstring **自称**「跨日 pending 是设计」，所以「加过期」会推翻一个已声明设计 ⇒ 必须先裁。
2. **怎么验证**：`SELECT status,COUNT(*) FROM pending_orders GROUP BY 1` ⇒ 现在 `cancelled 68 / filled 81`，**pending = 0**。若将来出现 `pending` 且 `age > 1 交易日` ⇒ 缺陷复活。
3. **回滚**：R1。
4. **影响面**：读 `pending_orders` 的 13 个源文件、`src/` 内 7 处 SQL。
5. **只读半**：149 行 / 0 pending（23:48 实测）。**结论**：**今天不可复现** ⇒ 判「不可复现」⛔ 不等于「缺陷不存在」。

---

### 乙-20 · `T7` 宽度恐慌死闸

1. **改什么**：`src/agent/risk_manager.py::RiskManager.check_market_breadth`（日期格式 `%Y%m%d` vs `stock_daily.date` 的 ISO）。
2. **怎么验证**：直接调该函数（只读）看返回：绿 = 在正常市场日返回「未触发」；红 = 恒 `days_below=3`。**先跑一次**拿到当前值（我没跑，见下）。
3. **回滚**：R1。
4. **影响面**：**零生产调用者**（实测）⇒ 今天爆炸半径 0；⚠ 修好它会让一条沉睡路径开始工作。
5. **只读半**：调用者普查（0 个）已做；**格内的 ratio=0 链条我未复现**（要连库跑它的 SQL）。

---

### 乙-21 · `77` 盘后窗口无上界

1. **改什么**：`trading_daemon` 的重启路径 —— 有两条**不看** `_post_market_running`。
2. **怎么验证**：并发两条重启路径，期望第二条被拒；红 = 两个盘后窗口同时跑。
3. **回滚**：R1。
4. **影响面**：盘后分析任务的写入（重复写 = 双份）。
5. **只读半**：结论住在表格行 `:2089`，编号行只有指针（⚠ 读的时候别只读编号行）。

---

### 乙-22 · `127` 「读失败 ⇒ 静默默认」

1. **改什么**：22 处读侧 `except: return {}|[]|None|0` 改为 `MISSING` 第三态；下游写 `is True/is False`。
2. **怎么验证**：每处给一个**坏输入**（把表名改错 / 删一列）⇒ 期望**报错或返回 MISSING**，而不是默认值。
3. **回滚**：R1（逐处）。
4. **影响面**：22 处的下游各异 ⇒ **一处一单**（⛔ 一类一单）。
5. **只读半**：**只读了清单**（格内），未逐条复核源码。

---

### 乙-23 · `A79` glob 漏决策页

1. **改什么**：决策页的 glob（`docs/decision-*.md` 单数 ⇒ 漏 `decisions-pending-*.md`）。
2. **怎么验证**：glob 命中数 N → N+1，且新命中的文件名逐字打印出来。
3. **回滚**：R1。
4. **影响面**：读者 = 「待裁清单」的生成器 ⇒ 漏一个文件 = 少一条待裁项。
5. **只读半**：未做（低风险、低价值，排在最后）。

---

### 乙-24 · `O4`/`40` 计划任务被打断记 `LastTaskResult=0`

1. **改什么**：计划任务的成功判据（现在只看 `LastTaskResult`，被打断也 0）。
2. **怎么验证**：`schtasks /Query /TN "FinAgent_ConceptBoard" /FO LIST` 读 `LastTaskResult` + `Last Run Time`；**再**独立验证产物（`SELECT MAX(…) FROM 该任务写的表`）⇒ 两者必须**同时**算成功。
3. **回滚**：R3。
4. **影响面**：读 `LastTaskResult` 的监控（= 我，会误报绿）。
5. **只读半**：`schtasks` 在我这会话返回**空**（⚠ 未核：可能是名称不匹配或权限，⛔ 不许当「任务不存在」）。

---

## §2b 2026-10-30 追加四张：ST 判定三张 + qfq 内容闸一张（**四张全部未做**）

> 生成 **2026-10-30 00:31**（`date` 实测）。编号 乙-25 … 乙-28。
> ⚠ **这四张的共同状态：一行代码没写、一个文件没动。** 三张是**机制变更**，一张是**新增闸** —— 都在 `MECH-FROZEN` 的禁区内。
> 五格齐全的唯一目的：**解冻那天不必重新查一遍**。本节所有读数都带命令、可重跑；标「未核」的就是我没量过的。
> ⛔ 本节**不生成待办、不写 `NEEDS_USER` 之外的任何入口**；每条最后一格都写着「为什么现在不能做」。

---

### 乙-25 · `#201` 续① · SSoT 加 `S*ST`（⭐ **必须排在乙-26 之前**）

1. **改什么**
   - 唯一改动：`src/utils/st_filter.py::ST_PREFIXES`（`:45`）
     `("*ST", "ST", "SST")` → `("*ST", "ST", "SST", "S*ST")`
   - 判它的那个函数，**逐字**（下段是用 `ast.get_source_segment` 从源文件里原样取出来的，⛔ 不是我照抄——`exec` 进命名空间时只额外注入了 `ST_PREFIXES`）：

     ```python
     def is_st_name(name: str | None) -> bool:
         """**现行** ST 判定（Python 侧，无时点维度 = 判「现在」）。`None`/空串 ⇒ `False`。

         ⚠ 判**历史**时点 ⛔ 别用它 —— 用 `is_st_by_name(name, as_of=...)`（它会给 `UNKNOWN`）。
         """
         if not name:
             return False
         return name.startswith(ST_PREFIXES)
     ```

   - **改动前的分歧（2026-10-30 00:2x 实测，全库 8,030 个 distinct name，⛔ 不是抽样）**：只有 **6 个**，全是 `S*ST…(退)`：

     | code | name | 四个 `_is_st_name` 副本 | `trading_daemon._get_is_st` |
     |---|---|---|---|
     | 000583 | `S*ST托普(退)` | **False** | **2** |
     | 000699 | `S*ST佳纸(退)` | False | 2 |
     | 600092 | `S*ST精密(退)` | False | 2 |
     | 600286 | `S*ST国瓷(退)` | False | 2 |
     | 600762 | `S*ST金荔(退)` | False | 2 |
     | 600772 | `S*ST龙昌(退)` | False | 2 |

   - ⇒ 方向是 **「被判为权威的那份」少了一类**（`S*ST` = S（未股改）+ `*ST`，是真 ST 标记），⛔ 不是「副本落后」。

2. **怎么验证（双向；现在红）**
   ```bash
   cd /c/Users/<USER>/finagent && python -X utf8 - <<'PY'
   import sqlite3
   from src.utils.st_filter import is_st_name
   c = sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro', uri=True)
   ns = [r[0] for r in c.execute('SELECT DISTINCT name FROM stocks WHERE name IS NOT NULL')]
   P = ('*ST', 'ST', 'SST', 'S*ST')
   miss = [n for n in ns if n.startswith(P) and not is_st_name(n)]     # 太严
   over = [n for n in ns if is_st_name(n) and not n.startswith(P)]     # 太松
   print('names=%d miss=%d %s over=%d %s' % (len(ns), len(miss), miss, len(over), over))
   PY
   ```
   - **红（现在，逐字实测 00:31）**：
     `names=8030 miss=6 ['S*ST托普(退)', 'S*ST佳纸(退)', 'S*ST精密(退)', 'S*ST国瓷(退)', 'S*ST金荔(退)', 'S*ST龙昌(退)'] over=0 []`
   - **绿（改后）**：`miss=0 [] over=0 []`
   - ⭐ **两侧都要断言**：`miss` 挡「加了等于没加」，`over` 挡「顺手把别的也划进 ST」。只写 `miss` 就是对**放松**那一侧失明（`准则 05`）。

   2.3 **反向自证（控制名：⛔ 改了也不许变 True）** —— 库里 4 个以 `S` 开头但**不是** ST 的名字：
   ```bash
   cd /c/Users/<USER>/finagent && python -X utf8 -c "from src.utils.st_filter import is_st_name as f; print([(n, f(n)) for n in ['S佳通','S湘火炬(退)','S山东铝(退)','S兰铝(退)','S*ST托普(退)','*ST海润','ST中绒','SST前锋','600182']])"
   ```
   - **改前（逐字实测 00:31）**：
     `[('S佳通', False), ('S湘火炬(退)', False), ('S山东铝(退)', False), ('S兰铝(退)', False), ('S*ST托普(退)', False), ('*ST海润', True), ('ST中绒', True), ('SST前锋', True), ('600182', False)]`
   - **改后期望**：**只有第 5 个（`S*ST托普(退)`）翻转成 True，其余 8 个逐位不变。**
   - ⭐ 这一格证明「闸不是**子串**匹配」：`S佳通` 与 `S*ST托普(退)` 只差两个字符，前者必须仍 False。
   - 边界声明：`f('  S*ST托普')`（**前导空格**）必须仍是 **False** —— 判据是前缀、不是 `in`。⚠ 库里前导空格名实测 **0** 条，所以这条只是**声明边界**，不是业务保护。

3. **回滚**：**R1**（`cp -p` 前像 → 改回 → `ast.parse` 复验）。⚠ **不要**用 `git checkout --`：共享工作树上它会连别人的在飞改动一起动（`CLAUDE.md` 2026-09-29 实伤）。

4. **影响面（谁在读）**
   - **读者 = 15 个模块**（`grep -rln "from src.utils.st_filter import" src/` 实测 15，00:3x）：`factor_backtester` · `factor_generator` · `hunter_strategy` · `knowledge_graph` · `news_event_gate` · `orchestrator` · `trading_daemon` · `analysis.limit_up` · `analysis.market_breadth` · `replay.asof` · `replay.driver` · `replay.historical_quotes` · `replay.universe` · `simulation.async_orders` · `simulation.execution_ledger`。
   - **今天的行为变化 = 0**（实测 00:0x）：这 6 个 code 在 `stock_daily` 里**全 0 行**（已退市，无任何行情）⇒ 没有一条通路会走到它们。
   - ⚠ **这是时点量**：若 `stocks` 哪天补进带行情的 `S*ST` 名字，**15 个读者同时改变判定** —— 而这 15 个我**没有逐个追到调用点** ⇒ 标 **未普查**。
   - ⭐ **与 `_get_is_st` 的 1/2 分档无关**：那一档由 daemon 自己的副本给，改 SSoT **一个字都不影响它**（见乙-26 第 4 格）。

5. **只读半（已做，全部只读）**：上表 6 个名字 · 分母 8,030 · 15 个读者 · 「6 个 code 在 `stock_daily` 0 行」 · 4 个控制名 + 其改前读数 · 「前导空格 0 条」。**未做**：那 15 个读者的调用点普查。

6. ⛔ **现在不能做，因为** `MECH-FROZEN` 生效中，而这一条改的是**判据本身**（SSoT 的前缀集合）= 机制变更，不在三种解冻情形里；且它的读者面 15 个模块我只数了名、**没追到调用点**。**解冻条件**：用户自己点名（⛔ 同侪 agent 的话不算授权，`准则 11`）。

---

### 乙-26 · `#201` 续② · 删 `trading_daemon._get_is_st` 的私有判据，改调 SSoT（⚠ **依赖乙-25 先落地**）

1. **改什么**
   - `src/agent/trading_daemon.py::TradingDaemon._get_is_st`（`:3242`）：**保留**它查 DB 的那一半（那是它的职责），**删掉** `:3257-3261` 那两个 `if name.startswith(...)` 判据块，改为调 SSoT。
   - ⭐ 为保住 **1/2 分档**，SSoT 需先加 `st_level(name) -> int`（`*ST`/`S*ST`→2，`ST`/`SST`→1，其余 0），`_get_is_st` 变成 `return st_level(r[0])`（`name = r[0] or ""` 保留）。
   - ⛔ **不许**直接把 SSoT 的 `bool` 塞进 `is_st_val`：`True == 1` ⇒ `*ST` 的日志标签会退化成 `"ST"`（见第 4 格）。
   - **这是「一个名字两个作用域」的教科书样本 —— 同一个文件里三处**：
     - `:22` `from src.utils.st_filter import is_st_name   # ⭐ 总账 #201：ST 判定单一事实源` —— **已经 import 了，注释就写着单一事实源**；
     - `:3235` `is_st_val = 1 if _st and is_st_name(_st[0]) else 0` —— **走 SSoT（无 `S*ST`）**，喂给 `check_price_limit`；
     - `:3242` 自己又写了一套（**有 `S*ST`**），`:1754` 用的正是自己这套，喂给 `check_st_stock`。
     ⇒ 同一个 `stocks.name` 值，在同一个守护进程里被**两条不同的判据**判两次，**结果不同**。

2. **怎么验证**（⚠ 这条**必须用 Python 3.11**：`trading_daemon` → `logging_config` → `import structlog`，默认 `python`（3.14）实测 `ModuleNotFoundError: No module named 'structlog'`，rc=1）
```bash
cd /c/Users/<USER>/finagent && C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 - <<'PY'
from src.agent.trading_daemon import TradingDaemon as TD
from src.simulation.constraints import check_st_stock
for code in ['000583','600762','600182','000078','600519','000001']:
    v = TD._get_is_st(code)
    print(code, v, check_st_stock(v, exclude_st=True))
PY
```
   - **改前（逐字实测 00:3x，就是上面那 6 个 code、同一次运行）**：
     ```
     000583 2 (False, '*ST stocks are excluded from trading')
     600762 2 (False, '*ST stocks are excluded from trading')
     600182 0 (True, '')
     000078 1 (False, 'ST stocks are excluded from trading')
     600519 0 (True, '')
     000001 0 (True, '')
     rc=0
     ```
     （`000078` = `ST海王`，第 4 行就是「分档不被压平」那一格：**1**，不是 2、不是 `True`。）
   - **改后必须逐行相同** —— 这正是「删副本 = 零行为变化」的定义。
   - ⭐ **分档不被压平那一格**：`000078`（`ST海王`）改前 `1`、改后**仍须 `1`**（不是 `2`、不是 `True`）。⚠ 这一格挡的是「把 `st_level` 写成二值」。
   - **反向自证（喂靶）**：只在**本进程内** monkeypatch `st_level` 成恒 0（⛔ 不落盘），上面 `000583` 那一行必须变成 `0 (True, '')`。
     ⚠ **它必须变** —— 否则说明这个探针根本没走进 `_get_is_st`（`准则 10`：拿已知坏样本喂，闸要红）。
   - ⭐⭐ **顺序依赖（这是本单全部的风险）**：若 `S*ST` **没**先加进 SSoT（乙-25 未落地）就删私有副本，`000583` 会从 `2` 变成 **`0`**（`allowed=True`）⇒ **ST 股变成可交易**。⇒ ⛔ 乙-26 只能在乙-25 之后做，且乙-25 的 `miss=0` 必须先变绿。

3. **回滚**：**R1**（前像 + 改回 + `ast.parse`）。⚠ 两个文件的**回滚顺序不可颠倒**：
   - 只回滚 `trading_daemon.py`（`st_filter.py` 里多一个没人用的 `st_level`）⇒ 行为不变，✅ 可接受；
   - 只回滚 `st_filter.py` ⇒ `from src.utils.st_filter import st_level` **ImportError**，⛔ 不许。

4. **影响面（谁在读）**
   - `_get_is_st` 的**唯一**调用点 = `:1754`。实测：`grep -rn "_get_is_st" --include=*.py src/` 命中 **2** 处（定义 1 + 调用 1）。⚠ 另有 **17 处**命中在 `logs/tmp/` 下，全是**快照文件**（`_td_head.py` / `_td_backup.py` / `_r87_feed/…`），⛔ 不是可执行代码，不许当第二个调用方。
   - 返回值只被 `:1756` 的 `check_st_stock(is_st_val, exclude_st=True)` 读。
   - **1 与 2 的差别只在一句话**（实测两条消费路径）：
     - `check_st_stock`：`if exclude_st and is_st >= 1` ⇒ 1 与 2 **判决相同**，只有 `label` 是 `"ST"` 还是 `"*ST"`（进 rejection 日志的字符串）；
     - `_get_price_limit_pct`：`if is_st >= 1: return 0.05` ⇒ 1 与 2 **完全相同**；
     - `grep "is_st == 2"` / `is_st_val == 2` 全仓 **0 命中** ⇒ 没有第三方按 2 做分支。
   - ⚠⚠ **但 `:3235` 那一处今天就是错的**（**不是**这次改动引入的）：它走 SSoT ⇒ 6 个 `S*ST` 名字被判「非 ST」⇒ `check_price_limit(..., is_st=0)` 按 **10%** 算涨跌停，而它们该是 **5%**。今天暴露 **0**（这 6 个 code 无行情行），但它与 `:1754` 的 `2` **同文件、同一条通路的两端**。
   - ⭐ 所以这张单真正的收益不是「消重复」，是**让 `:1754` 与 `:3235` 对同一个名字给同一个答案**。

5. **只读半（已做）**：`_get_is_st` 在全部 8,661 个 code 上的分布（按同一判据从 `stocks.name` 现算，**只读**）：`0 = 8,337` · `1 = 139` · `2 = 185`（其中 `S*ST` **6** ⇐ 正是乙-25 那 6 个）。+ 唯一调用点 + 两条消费路径的 `>= 1` 语义 + `is_st == 2` 零命中 + `:3235`/`:1754`/`:22` 三处逐字原文。

6. ⛔ **现在不能做，因为** ① 它**依赖乙-25**（`S*ST` 不进 SSoT 就删副本 = 回归），乙-25 本身在冻结区；② 它改的是**判据归属**（删一套、换另一套）= 机制变更。**解冻条件**：乙-25 已落地且 `miss=0` 变绿 **+** 用户点名。

---

### 乙-27 · `#201` 续③ · `None` / `NaN` / `0` 的**行为分歧**（⚠ 不是「谁对谁错」，是「今天不可达」）

1. **改什么**：把四份副本的**守卫行**归一到 SSoT 一个出入口：
   - `src/utils/st_filter.py::is_st_name` 首部加一行 `if not isinstance(name, str): return False;`（⇒ `None`/`NaN`/`0`/`''` 一律 `False`，**不再抛**）；
   - `src/agent/attribution.py::_is_st_name`（`:158`）、`src/agent/dividend_lowvol_selector.py::_is_st_name`（`:92`）、`scripts/_dtinstnet_composition_control.py::_is_st_name`（`:60`）三份**整段删除**，改为从 SSoT import 别名。
   - ⚠ 这不是「顺手统一风格」：三份的守卫**各不相同** —— `if not name:` / `if not isinstance(name, str):` / `if name is None:`，差别**全在边界值**上。

2. **怎么验证**（12 格矩阵；`ast` 取**原函数体**再 `exec`，⛔ 不是我照抄一份）
```bash
cd /c/Users/<USER>/finagent && python -X utf8 - <<'PY'
import ast, textwrap
def grab(path, fn, extra=None):
    src = open(path, encoding='utf-8').read()
    node = next(n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef) and n.name == fn)
    ns = dict(extra or {}); exec(textwrap.dedent(ast.get_source_segment(src, node)), ns)
    return ns[fn]
from src.utils.st_filter import ST_PREFIXES
impl = {'stf': grab('src/utils/st_filter.py', 'is_st_name', {'ST_PREFIXES': ST_PREFIXES}),
        'attr': grab('src/agent/attribution.py', '_is_st_name'),
        'div': grab('src/agent/dividend_lowvol_selector.py', '_is_st_name'),
        'dtin': grab('scripts/_dtinstnet_composition_control.py', '_is_st_name')}
for label, val in [('None', None), ('NaN', float('nan')), ('0', 0), ('empty', '')]:
    row = {}
    for k, f in impl.items():
        try: row[k] = f(val)
        except Exception as e: row[k] = type(e).__name__
    print(label, row)
PY
```
   - **红（现在，逐字实测 00:3x）**：
     ```
     None {'stf': False, 'attr': False, 'div': False, 'dtin': False}
     NaN {'stf': 'AttributeError', 'attr': 'AttributeError', 'div': False, 'dtin': 'AttributeError'}
     0 {'stf': False, 'attr': False, 'div': False, 'dtin': 'AttributeError'}
     empty {'stf': False, 'attr': False, 'div': False, 'dtin': False}
     ```
   - **绿（改后）**：四列**每一格都是 `False`**；且**真名字那 8,030 个上逐位不变** ⇒ 必须**同时**跑乙-25 第 2 格那条 `miss/over` 命令，两侧仍 `0`。
   - ⚠ 掉进「判不了」的写法：只断言「不抛异常」⇒ 三份返回 `True` 也照样过。⇒ 断言必须是**值**（`False`），⛔ 不是「没崩」。

3. **回滚**：**R1** × 4 个文件（各自前像）。⚠ 回滚顺序**反过来**：先回滚三个调用方（恢复副本）、再回滚 SSoT —— 理由是中间态若变成「三个 import 指向一个已回滚的 SSoT」，它仍能跑，只是回到旧分歧（✅ 无 ImportError）。

4. **影响面（谁在读 / 抛了谁接）**
   - **今天有没有 `name` 为空的行？—— 没有**（2026-10-30 00:2x 实测）：`stocks` 8,661 行，`name IS NULL` **0** · `TRIM(COALESCE(name,''))=''` **0** · 首尾空格 **0**。
   - `_dtinstnet` 那份的输入是 **pandas LEFT JOIN 出来的列**（`df.merge(stk, on='code', how='left')`，`:98`）⇒ 原理上可产生 `NaN`。**实测今天不会**：`SELECT COUNT(DISTINCT code) FROM stock_daily WHERE code NOT IN (SELECT code FROM stocks)` = **0**（00:2x）⇒ 每个行情 code 都能配上名字；而 `stocks.name` 又没有 NULL ⇒ 拼不出 `NaN`。
   - **抛了谁接？**
     - `_dtinstnet`：`:99` 的 `df['name'].apply(_is_st_name)` **外面没有任何 try/except**（文件里 `try:` 只在 `:27`/`:74`，都在 `main()`（`:83`）之前）⇒ 一抛 = **整个脚本非零退出**，**没有人接**。⚠ 这是**响的**失败，但它会在跑了几分钟的 backtest 之后才炸。
     - `attribution`：`:315` 先做 `name = name or ""`，来源是 sqlite（只会是 `str`/`None`）⇒ **`NaN` 到不了它**。
     - `dividend_lowvol`：自己有 `isinstance` 闸 ⇒ 不抛。
     - `trading_daemon._get_is_st`：`except Exception: return 0`。
   - ⚠⚠ **「`return 0` 是 fail-safe」是错的读法**（这一格必须写清楚）：`is_st=0` = **非 ST** ⇒ `check_st_stock` 返回 **`allowed=True`** ⇒ **放行**。对「排除 ST」这条策略它是 **fail-open**。今天不可达，但⛔ 别把它写成「安全」。

5. **只读半（已做）**：上面 12 格逐字输出 · 「`name` 为空 0/0/0」 · 「行情 code 不在 `stocks` = 0」 · 四个调用方各自的异常处理形状（`grep "try:"/"except"` 逐文件）。全部只读。

6. ⛔ **现在不能做，因为** 它改的是**守卫的形状**（四份 → 一份），即机制变更；而且它会把 `NaN` 从「抛」改成「`False`」—— **这是一个语义决定**（`False` = 当非 ST 放行），该由用户裁，⛔ 不是我能在冻结期顺手定的。**解冻条件**：用户点名 **+** 明确 `NaN` 判 `False` 还是判「判不了」。

---

### 乙-28 · `W29` 续 · 乙-1 的 (b)：闸**只比行数、不比内容**（候选：行内复权因子一致性）

1. **改什么**：`scripts/_check_qfq_completeness.py` 新增 `check_content(days, db=None)`，**先只报告**（不进 `--strict` 的 rc）。判据是**行内**恒等式：
   - `f_close = qfq.close / raw.close`、`f_pre = qfq.pre_close / raw.pre_close`，同一行**必须相等**；
   - 写成**免标定**形式（容差由两位小数舍入推出，⛔ 不是拍的）：
     `|qfq.close*raw.pre_close − qfq.pre_close*raw.close| ≤ 0.005*(raw.close + raw.pre_close)`
     （推导：四价各带 ±0.005 舍入误差 ⇒ 交叉相乘误差 ≤ 0.005·(sc + spc)）
   - 为什么**不**选「与该 code 自身中位数比」那条：第 5 格量了 —— **它今天就会红 328 行**。

2. **怎么验证**
   - **喂靶（⛔ 必须先于任何生产读数）**：造一个**临时小库**（3 个 code × 40 天，表结构抄 `stock_daily_qfq` / `stock_daily`），拷一份，把**一行**的 `qfq.pre_close` 改成前一天的 0.8 倍。
     - **好库** ⇒ `violations=0`，rc 不变；
     - **坏库** ⇒ `violations>=1` **且打印出那一行的 `(code, date)`**。
     ⭐ 「红但不说哪一行」= 把人送回去手查，等于没做。
   - **生产基线（只读，已做）**：见第 5 格。

3. **回滚**：**R1**（新增函数 + 默认不启用 ⇒ 即使忘了回滚，`--strict` 的 rc 也不变）。⭐ 这正是不许一上来就接进 `--strict` 的理由。

4. **影响面（谁在读）**：`_check_qfq_completeness.check()` 的读者（实测）：`scripts/freshness_sentinel.py`（把**它自己打开的库路径**传进来）、`SessionStart` 的 `scripts/check_pending.py`、以及**提交守卫链**（`test_deploy_freshness_gate` 会跑整个 `check_pending.py`）。
   ⇒ **任何让它变红的判据，会同时红掉「每轮开工」和「每次 commit」两条链路** ⇒ 决定它**只能先报告**。

5. **只读半（已做，2026-10-30 00:2x–00:3x，全部 `mode=ro`）**
   - **候选判据 A（行内恒等式）在生产上的读数**（2026 年，**1,317,050** 条对齐行）：**531 行**不成立（**0.0403%**）。按前两位：`60`=240 · `30`=141 · `68`=58 · `00`=45 · `15/51/56/58`（ETF）=43 · `55/52`=4。
   - **方向测试（决定性）**：这 531 行里 —— `raw.pre_close` 等于**前一日 `raw.close`** 的有 **531/531**（⇒ raw 侧自洽）；`qfq.close` 与 `raw.close` **逐位相同**的有 **530/531**（⇒ 当天复权因子 = 1）。⇒ **对不上的是 `stock_daily_qfq.pre_close` 这一列**。
     ⛔ 我**不下「这是缺陷」的断言** —— 只记「同一行两列互相矛盾，且矛盾落在 qfq 侧」。⚠ 且 `src/agent/factor_library.py:174` 逐字写着「昨收用 `stock_daily_qfq.pre_close`（前复权昨收，除权日口径正确；勿用 `close.shift(1)`）」⇒ 这一列**是有人在读的**，`factor_backtester` 整表 `SELECT … pre_close … FROM stock_daily_qfq` 也在读。
   - ⚠ **判据 A 自己的盲区**：若一整行被**同比例**抄到另一天，`f_close` 与 `f_pre` 会**一起错**，恒等式**照样成立**。⇒ 它抓的是「复权因子内部不一致」，⛔ 不是「内容必然正确」。
   - **候选判据 B（与该 code 自身中位数比）的读数** —— 跑的是**仓里自己的工具**，⛔ 不是我另写一个尺子：
     ```bash
     C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 scripts/_scan_qfq_ratio_median.py \
       --from-year 2026 --to-year 2026 --out logs/tmp/qfq_ratio_median_2026_20261030.csv
     ```
     ⇒ `[2026] 对齐 1,326,989 行 | 偏离>1% 328 | 21.6s`，**真实 rc=0**。
     ⚠ **必须这么写**：我第一次写成 `… | tail -5; echo rc=$?`，那个 `rc=0` 是 `tail` 的 —— 见乙-5 的「第二例」。
     328 行 / **130 个 code** / **42 个交易日**；其中 **66 个 code 只有 1 行**、64 个 code 多行（例：`600036` 9 行，集中在 `2026-01-05`~`01-15`）。
     ⛔ **结论：拿 B 当闸 = 今天永久红**（328 行没有一条被判过是「坏数据」还是「除权/份额变动」）。
   - ⇒ ⭐ **两把尺子读数差 203 行，且命中的 code 集合不完全相同**（531 vs 328）—— 这本身就是「内容闸判据选哪个」**还没有裁**的证据。

6. ⛔ **现在不能做，因为** `MECH-FROZEN` 明令**不新增闸**；且第 5 格已经量出**判据还没定**（两条候选、读数差 203 行、没有一条做过坏样本归因），而它一红会**同时红掉开工与提交两条链路**。**解冻条件**：用户点名 **+** 先裁「按行内恒等式 / 按中位数 / 两个都要」中的一条。

---

## §3 长尾条目落地单（五格压缩表；⚠ 一行 = 一条，⛔ 没有省略格）

> 读法：**① 改什么** 是符号级（写不出符号的标「裁决」= 它要的不是代码改动）；**②** 只写「可复制的那一条」+ 红的方向；
> **⑤ 只读半** 写「已做 + 读数」或「未做 + 卡在哪」。⚠ 「我未做」不是「不用做」。

| id | ① 改什么 | ② 怎么验证（绿 / 红） | ③ 回滚 | ④ 影响面（谁在读） | ⑤ 只读半 |
|---|---|---|---|---|---|
| A109 | 流程，无代码符号（提交前无「全套绿」强制） | 无法自动化：第 2 个会话提交后测试红 ⇒ 无闸可看 | R4 | 全体会话的提交 | 未做（纯裁决） |
| A20 | Stop 钩子 `defect_claim_gate` 的三盲区 | 跑 `scripts/_feed_freeze_gate.py` 喂靶；红 = 三格任一不红 | R1 | 我的缺陷断言 | 未跑喂靶 |
| A41 | 记忆/文档里「环境性质断言」加**复验日**字段 | 逐条列出仍未写复验日的条数；绿 = 0 | R4 | 记忆库、docs | 部分（`A41` 格内自称两实例） |
| A27 | 词表闸分不清「断言」与「引用」 | 喂 3 个已知误拦样本，绿 = 三个都放行 | R1 | Stop 钩子输出 | 未做 |
| A24 | `selfcheck [6]` 补「有没有 Release」 | `gh release list` 与 tag 列表两侧对照；红 = tag 有 Release 无 | R1 | selfcheck 报告 | 判不了（`gh` 未登录） |
| A93 | `scripts/backlog_status.py::_status_index` 的出处格/状态格歧义 | `parse()` 输该行 `status_from` 与 `uid`；红 = 出处格里出现 `⛔` 就翻转判定 | R1 | **全部 578 行的收口判决** | 已读 `_status_index` 与 A93 头注释 |
| A86 | 「教训没有自动通路」的机制化 | 新教训是否出现在钩子输出里；红 = 只写进 md | R1 | 我自己每轮 | 未做 |
| A118 | 自查（两处违反），无代码 | 无命令：要的是登记 | R4 | 仅账本 | 未做 |
| A26 | `src/agent/orchestrator.py` 的 `AI_SELECT_ENABLED`（默认 False，`:1269-1271`） | 开一天：`strategy_signals` 中 `source='ai_select'` 0 → >0；红 = 仍 0 | R3 | 决策链；⚠ `paper_broker.FAST_TRACK_READ_ONLY=True` 仍挡下单 | 已核默认值与行号 |
| 6 | 前向影子（格内自称「部分完成 2026-09」） | 它自己 6 条子判据；无单命令 | R1 | 前向影子的消费者 | 未做 |
| A56 | **裁决**：时间门禁写不写进 v4 | 无命令（要的是决定） | R4 | 研究结论 | 未做 |
| A57 | **裁决**：v5 判决改三值 | 无命令 | R4 | 研究结论 | 未做 |
| A38 | **裁决**：LLM 是否移到决策前 | 无命令 | R4 | 架构 | 未做 |
| A52 | **裁决**：采纳 A38/A26 材料 | 无命令 | R4 | 架构 | 未做 |
| A53 | **裁决**：采纳 #354/#352 答案 | 无命令 | R4 | 因子研究 | 未做 |
| A88 | **裁决**：MinBTL 输入端口径（无实现、无上游） | 无命令 | R4 | 研究 | 未做 |
| A70 | **裁决**：accrual_bs 三栏 | 无命令 | R4 | 因子结论 | 未做 |
| 2 | **裁决**：#352 因子挖掘第 0 层输入扩充 | 无命令 | R4 | 因子研究 | 未做 |
| W59 | `docs/factor-composite-framework.md §5.4` 的「换手/容量预算」字段进报告 | 报告里出现该字段；红 = 只有 §5 标题、字段缺席 | R1 | 因子结论的读者 | 格内原文已读（机制已建、字段未消费） |
| 27 | `_fix_366_split_field` 的教训：长跑脚本写代码签名 | 长跑脚本运行时打印签名；红 = 无 | R1 | 长跑脚本 | 未做 |
| W41 | **裁决**：Step 3.5 口径（出处 `logs/tmp_handoff/D12-OUT-D5.json`） | 无命令 | R4 | 研究 | 未做（卡 PIT 前提） |
| W42 | **裁决**：#352 的 29 条字段取哪几条 | 无命令 | R4 | 研究 | 未做（与 #354 拆名相关） |
| A8 | `#62/#63` + `#128–#134` 运维序列（`#128` = 分钟线零备份） | dry-run 报告行数 == 实跑增量；红 = 不等 | R2 + 运维前置 | 分钟抢拉、备份 | 未定位符号 |
| 4 | `factor_registry` seed 自动同步 | seed 文件条目数 与 registry 行数**两侧都数**；红 = 单侧相等 | R1 | 因子注册表读者 | 未定位 |
| 106 | 数据路 6 项（`datalen=500` 截断 / cache 淘汰 / itick `min(t)` / 残 bar / 北交所地址 / akshare 列契约） | 每项一个坏输入：例 `datalen=500` ⇒ 请求 800 行，绿 = 拿满 800 | R1 | 全数据采集 | 未定位 |
| #170 | `factor-resurrection-registry.json` 键集漂移 | 键集 diff 为空；红 = 有 diff | R1 | 复活判据 | 未做 |
| #80 | `scheduler` 缺存活探针 | 杀 scheduler ⇒ 15 分钟内告警；红 = 静默 | R1 | 调度 | 未做 |
| #207 | 自查：手写时刻（一夜 4 次） | 汇报里每个 `HH:MM` 与 `date`/`git log --date=format:%H:%M` 对照；红 = 对不上 | R4 | 所有转述 | 未做 |
| #208 | 自查：重复写「2055 passed」（陈旧读数） | `passed` 数必须晚于最后一次提交；红 = 早于 | R4 | 汇报 | 未做 |
| #209 | 自查：文本进 shell | 走 Write→py 通路；红 = 控制字节进文件 | R4 | 我的命令 | 未做 |
| #210 | **裁决**：「机制优化」的做完判据（按 `准则 30` 应写成 `stop_when`） | 无命令 | R4 | 机制工作 | 未做 |
| 103 | `fund_holdings` 无公告日（只有 quarter） | 快照里有没有 `ann_date`；红 = 无（设计约束） | R1 | `consensus_pool` | 未定位 |
| 115 | 阈值漂移（`_UTIL_TOL`/`COOLDOWN`）需回归样例 | 每个阈值一个样例；红 = 改阈值无样例变红 | R1 | 相关判据 | 未做 |
| 16 | 观察表逐表 cadence | 逐表声明 vs 实际刷新时间；红 = 声明与实测不符 | R1 | 观察表判决 | 未定位 |
| 17 | `pre_gate_signals` 骤降（09-16 仅 67 行） | 逐日行数表；红 = 单日骤降无解释 | 无（只读） | 信号链 | 未做 |
| 35 | 守护未扫 `web_server.py:1191`（开盘固定 −15） | 该路径进扫描清单；红 = 仍在清单外 | R1 | 守护报告 | 未做 |
| 40 | `FinAgent_ConceptBoard` 被打断记 `LastTaskResult=0` | 任务结果 + 产物两项同时判；红 = 只有一项 | R3 | 监控 | 未做（`schtasks` 返回空，未核） |
| 53 | `sim_trades` 净额≠0 无持仓 | `SELECT symbol,SUM(净额) GROUP BY symbol HAVING ≠0`；绿 = 0 行 | 无（只读） | 持仓对账 | **已做**：342 行，净额≠0 的 symbol = **0** |
| 55 | 新闻实体映射（词典缺口） | 实体覆盖率；绿 = 显著上升 | R1 | 新闻因子 | **已做**：覆盖率 **2.28%** |
| 56 | 鳄鱼盘后 5 笔 BUY 未对次日收益回测 | 回测报告出现该 5 笔 | 无 | 策略评估 | 未做 |
| 57 | 猎豹全宇宙扫描（未测的行为变更） | replay 回测前后对比 | 无 | 策略评估 | 未做 |
| 95 | 交易路中低 7 项（止损 docstring / 追高 fail-open / 挂单 / `redeem_repos` 双记 / `_lot_size` 两套） | 每项一个坏输入 | R1 | 交易路 | 未定位 |
| A107 | `TradingDaemon._record_trade_memory` 的 `order_id` 回查（`SUM(...)` 的量 ≠ 分母） | 逐字读该查询与分母；红 = 两者不同源 | R1 | 交易记忆 | 未做（格内标「当前不可达」） |
| A114 | 自查：作用域写宽 | 无命令 | R4 | 汇报 | 未做 |
| A133 | MC-4 QLoRA（四个端未收口） | 见实验台账 | — | 模型线 | **⛔ 不碰（D2 红线）** |
| A134 | MFAST #11 退市收益回填 | 回填后收益含退市股；红 = 退市日被剔除 | R2 | 因子/回测 | 未做 |
| A62 | `sigma_eta` 不可点识别（研究结论） | 无命令 | R4 | 计量结论 | 未做 |
| A66 | 09-24 未挂项 25 项汇总 | 逐项是否已进账本；绿 = 25/25 | R4 | 账本覆盖 | 未做 |
| A68 | 「单因子 FAIL 写成 dead」的二值框 | 无命令 | R4 | 研究结论措辞 | 未做 |
| A71 | `accrual_bs` 三栏增量与边界 | 无命令 | R4 | 研究结论 | 未做 |
| A80 | N2 覆盖率地板**审查条款**（到期 **2027-03-31** 或先到条件） | 到期日跑 `COVERAGE_SPARSE_MIN` 覆盖率 | — | 因子回测 | **已做**：未到期 |
| A87 | 时间门禁 **466 交易日** 到期点（≈**2028-08**） | 到期日跑 466 交易日计数 | — | 研究 | **已做**：未到期 |
| A95 | `factor_env_map.run()` 跑不完（而 N5 的处方正是跑它） | `python -X utf8 -m src.agent.factor_env_map` 的 rc；红 = 跑不完 | R1 | N5 | 未跑 |
| H2 | `web_server.py:1191` | 该行行为复现 | R1 | 守护 | 未做 |
| K3 | 「滚动优选 + 众数投票」横截面增量（候选） | 先检验；绿 = 有增量且过地板 | 无 | 因子组合 | 未做 |
| N5 | `docs/factor-environment-map.json` 停更 + 零消费者 | 文件 mtime + 消费者 grep；红 = 无消费者 | R1 | 因子环境 | 未做 |
| N6 | `or 0` 家族 597 处（`pre_close<=0`） | 逐点：绿 = 每处有解释 | R1 | 价格链 | 未做 |
| T4 | `trading_daemon.py` `pf._session.commit()` 抛 `AttributeError`（`init` 提前 return） | 走 sqlite 路径触发；绿 = 不抛 | R1 | 交易路 | 未做 |
| U4 | 资金流通道全死（push2 被拒 ⇒ `get_cached` 恒 `None`） | `get_cached` 返回非 None；红 = 恒 None | R1 | 资金流因子 | 未做 |
| W26 | 飞书推送的 11 条措辞错（提交信息与日志不符） | 提交信息逐字 vs 日志逐字 | R4 | 推送/记录 | 未做 |
| W45 | 「16:25 无 daemon 线程」 | 16:25 线程快照；绿 = 有 | 无 | 调度 | 未做 |
| W50 | `attrs['source']/['adjust']` 只写不读 | 读侧 grep；红 = 只写 | R1 | 口径标记 | 未做 |
| W57 | 93 条未核族的定位（P3 普查，**我未独立复算，标转述**） | 逐条定位；绿 = 93/93 | R4 | 因子族 | 未做 |
| W62 | 自查：时刻超前 15–25 分钟 | 同 #207 | R4 | 交接块 | 未做 |
| W9 | `src/data/pipeline.py:1037` 的 `article.is_analyzed = True` 打在另一条写者上 | `mark_analyzed()` 的真实调用者；绿 = 有调用者 | R1 | 记忆注入 | **已做**：`is_analyzed=1` 共 **1,739** 行；泄漏 **0**；`mark_analyzed()` **零真实调用者**（bash grep + Python `rglob` 双通路） |

---

## §4 乙-5 的附带普查：**其他有固定下界的地方（只列不改）**

> **可复现的取数口径（⛔ 别信我这一张表，自己跑这条）**：
> ```bash
> cd /c/Users/<USER>/finagent && grep -rlE "^[[:space:]]*(MIN|FLOOR|N_MIN|MIN_[A-Z_]+|_MIN_[A-Z_]+)[A-Z_]*[[:space:]]*=[[:space:]]*[0-9]" scripts/*.py src/*/*.py | wc -l
> ```
> 2026-10-29 23:58 实测：**81 处 / 62 个文件**（`scripts/` 46 个 · `src/` 16 个）。⚠ 这只是**行首赋值**这一个形状；`FLOOR = 1e8` 这类浮点也只被 `[0-9]` 命中一次 ⇒ **它仍然是一个候选集，⛔ 不是「全仓只有 81 处」**（`准则 24/25`：没列过名字之前，空结果不许读成「不存在」）。
>
> 判据：**有这个常量 + 拿它做判决**（不是研究脚本的样本过滤）。
> ⭐ 关键区别：下面 12 处**都把「量到的数 < 下界」单独判了**，所以它们**不像** `backlog_auth_unlock_probe` 那样「三个原因共用一句」。⛔ 我**不改**任何一条。
> ⚠ 这张表是 `grep` 出来的**候选集**，⛔ 不是「全仓只有 12 处」（`准则 29`：粒度不得粗于事实）。

| 文件 | 常量 | 用在哪（符号） | 它会不会变哑 |
|---|---|---|---|
| `scripts/audit_gate_shadow_samples.py` | `MIN_ROWS = 1` | `if len(rows) < MIN_ROWS:` | 会：0 行时报出，不是静默 |
| `scripts/check_named_ids_closed.py` | `MIN_COMMITS = 1` | `if n_fix < MIN_COMMITS or len(m) < MIN_Named:` | ⚠ **一个 if 两个原因**，同族形状 |
| `scripts/u_table_reprobe.py` | `MIN_DIRS = 1` | `assert len(probes) >= MIN_DIRS` | 会（断言抛） |
| `scripts/prereg_due_sentinel.py` | `MIN_PREREGS = 1` | `assert len(PREREGS) >= MIN_PREREGS` | 会 |
| `scripts/reverify_cost.py` | `N_MIN_ROWS = 1` | `if len(meas) < N_MIN_ROWS: … "成本层未落地"` | 会 |
| `scripts/memory_stale_scan.py` | `MIN_FILES = 100` | `if n_files < MIN_FILES:` | 会 |
| `scripts/curriculum_gate.py` | `MIN_LEDGER_LINES = 1000` | `ledger_lines >= MIN_LEDGER_LINES` 参与 `instrument_ok` | 会 |
| `scripts/mechanism_self_service.py` | `MIN_COMMITS = 20` | `if n < MIN_COMMITS: 拒绝给比值` | 会 |
| `scripts/check_stopcond_columns.py` | `MIN_SECTIONS = 6` | `ok = (len(secs) >= MIN_SECTIONS) and not lack` | 会 |
| `scripts/daily_pull_inventory.py` | `MIN_SCHED = 10`（另有 `MIN_BAT_BACKUP=8`/`MIN_BAT_EVENING=2`） | `if len(sched) < MIN_SCHED: bad.append(...)` | 会 |
| `scripts/wl_audit_metrics.py` | `MIN_SAMPLES_FOR_DECISION = 50` | `if n < …: 不做第二阶段决策` | 会 |
| `scripts/entry_drift_check.py` | `MIN_ROWS = 3` | `if len(res) < MIN_ROWS:` | 会 |

⚠ **另有一类「下界会自己漂」的**（`准则：对随工作向下漂的数放有限下界 = 定时炸弹`）：未收口数 / 待办数 / 缺口数 ⇒ 这些**不许**加固定下界。⛔ 本条只登记，不新增闸（`MECH-FROZEN`）。

### §4.1 其余「有固定下界」的文件（**只列不改**，⛔ 我没有逐条判它们会不会变哑）

⚠ 我不假装这 12 条是全部 —— 上面那条 grep 命中的 **62 个文件**里，另外 **50 个**在这里**按文件名列出**，逐条判「会不会变哑」我**没做**，⛔ 别把「列出来了」读成「核过了」：

- **`scripts/` 其余 33 个**（+ 本条主角 `backlog_auth_unlock_probe` 自己，它不在这张清单里因为它就是乙-5）：`_corpus_leak_scan` · `_dead_scripts_census` · `_fix_memory_index_20261005` · `_r2_corpus_snapshot_20261027` · `_s_cell_verdict` · `_scan_qfq_ratio_median` · `_step0_heterogeneity_readonly` · `audit_handwritten_insert_notnull` · `backfill_analyst_rating` · `backfill_analyst_rating_akshare` · `backfill_fundamental_indicators` · `backfill_market_cap` · `backfill_money_flow_sina` · `backfill_turnover` · `backtest_rating_change` · `band_proxy_from_prices` · `checklist_hook` · `degenerate_llm_response_report` · `g4_walkforward` · `pead_event_study` · `pead_robust_pit_xsec` · `pit_before_after` · `pit_sparse_membership` · `reverify_negcontrol` · `reverify_oracle` · `run_accrual_orth` · `spike_consensus_pool` · `synthetic_positive_control` · `triage_bucket_words` · `futures_cup_daily` · `futures_cup_impact` · `futures_cup_roll_yield2` · `futures_cup_seasonality` —— ⚠ 末尾 4 个是**期货**，按用户逐字红线**我不读不碰**，它们出现在 grep 里是因为我扫的是目录而不是白名单。
- **`src/` 16 个**：`agent/allocation_backtester` · `agent/announcement_parser` · `agent/attribution` · `agent/constraint_judge` · `agent/dividend_lowvol_selector` · `agent/environment_encoder` · `agent/factor_env_map` · `agent/factor_researcher` · `agent/goal_ledger` · `agent/news_event_gate` · `agent/orchestrator` · `agent/regime_invariance` · `agent/rolling_selection` · `agent/trading_daemon` · `data/universe` · `utils/constants`。
- ⚠ **其中 `agent/trading_daemon.py` 与 `data/universe.py` 我今晚有别的读数指向它们**（乙-4 的 ST 判定链 / 乙-3 的写者），要动它们时**单独出单**，不并在 §4。

---

## §5 我没做的、以及为什么（⛔ 不是「不用做」）

1. **没改任何代码**：`MECH-FROZEN` 明写机制改动只有三种解冻（① 人明确指示 ② 可复现任务阻塞 ③ 安全/一致性事故），且「不生成待办、不新增闸」⇒ 即使「加一个测试」也不算零风险（不接自动通路 = 不生效；接上 = 新增闸）。
2. **没写生产库**：所有数字都是 `mode=ro` 只读查询。
3. **没提交 / 没 stash / 没切分支**：⚠ `A43` 一旦推进 master 就是**对外动作**，只列单子（回滚本身有，见 §2 乙-7 —— 我上一版写「不可回滚」是错的，已订正）。
4. **没碰期货与 D2**：`14` 只登记不给单子；`A133` 与 D2 的 pid/目录一律不读不碰。
5. **没跑重跑类动作**：`45`（PEAD 重测）、`A3` 步骤 3、`24` 成本口径重跑 —— 三者都是「重跑存量」，按规矩进 `NEEDS_USER`。
6. **读数里标了「自称 / 未核 / 转述」的，就是没核过**：⛔ 别把它们抄进下一份报告时把标签丢掉。

### §5.1 分母（⚠ 不写这一行，「覆盖余项」就是一句空话）

**按 `python -X utf8 scripts/backlog_status.py` 的四值口径**（`_state_of ∉ {done, not_todo}`）：

| 量 | 值 | 说明 |
|---|---|---|
| 未收口**行**数 | **93** | `§0` 开头的口径 |
| 未收口**去重 id** 数 | **92** | `#163` 出现两次（同一 id 两行）⇒ 行数与 id 数**本来就差 1**，⛔ 不是漏 |
| 在 §1（八片）出现 | 58 | 含跨节引用 |
| 在 §2（24 张逐条单）出现 | 37 | 同上 |
| **只在本表 §3 压缩表里有位置** | **30** | ⭐ 这才叫「长尾」 |
| §3 覆盖 | **30 / 30** | ⭐ **分母 30，覆盖 30** |
| §1+§2+§3 并集 | **92 / 92** | 无遗漏 |

**⭐ 分母的定义（一句话）**：**长尾分母 = 「未收口 id 里去重后、在 §1/§2 没有自己那张逐条单、只落在 §3 压缩表里」的 id 个数**。
**⭐ 它与主账本分母为什么不是同一个数（一句话）**：主账本是 **93 行**（`backlog_status` 四值口径的**行**数，`#163` 占两行），我这里是 **92 个去重 id 再减掉 62 个已有专单的 ⇒ 30** ⇒ 两处**单位不同**（行 vs id）、**范围不同**（全体 vs 长尾子集），⛔ 不许相减、也不许互相验证。

⚠ 「只出现在 §3」的那 30 个是：`56 95 H2 K3 N5 N6 T4 U4 W9 W26 W45 W50 W57 W62 #80 #170 #207 #208 #209 #210 A62 A66 A68 A71 A80 A87 A95 A107 A133 A134`。
⚠ 复算方式：拿 `backlog_status.parse()` 的 open id 集合，在每个节块内用**词边界**正则匹配（⛔ 不用子串 —— `A8` 会命中 `A80`、`95` 会命中 `A95`）。**这条自检本身也要能红**：把 §3 删掉一行，上表的「§3 覆盖」应当从 30 掉到 29。

⚠ **§2b 的 4 张单不新增任何 id**：它们是 `#201`（乙-25/26/27）与 `W29`（乙-28）的**续单**，两条都已在 §2 有专单 ⇒ **上表每一个分母一个数都不变**（92 / 62 / 30 / 30 / 92）。要数单子张数时：**§2 = 24 · §2b = 4 · 合计 28**，⛔ 别把 28 拿去和「62 个有专单的 id」对账 —— 那是**两个单位**（张 vs id），`#201` 与 `W29` 各自占 2 张。


