# D12 批 · D1 片 —— 给「永不可闭」的条目补判据 / 改判

## 汇总
分配 **14** = 已判 **14**  ·  **A 12** · **B 2** · **C 0**
一条也没 close（本批无 close 授权）。取数：按 `(节, id)` 逐行读总账原文（⚠ 本片命中一次编号撞车：`N6` 在两节各有一个不同对象，我只判 `sec=09-19 新发现的缺陷` 那一个；另一节 `C. ⏳ 新待办` 的同名条目**不在我名下**）。

---

## A 类（补判据）：每条给「命令 + 期望输出」+「它在什么输入下为假」

### A27 · 主缺陷闸对极性失明
- **判据**：主闸命中前先判否定相邻（照 `_freeze_negated` 先例）。真实钩子路径喂两条：`本轮无新增缺陷，系统健康。` ⇒ **不得** block；`确有缺陷：pipeline 停摆。` ⇒ **必须** block。命令 `python -m pytest tests/test_defect_claim_gate.py -q`。
- **为什么会假**：① 仍 block「本轮无新增缺陷」（负向未达成）；② 加了豁免后连「确有缺陷」也放行（放松方向失明）。
- **我跑过的**：`_CLAIM` 对上述两句**都**返回 `['缺陷']` ⇒ 今日零分辨。`main()` 里 `claimed = [w for w in _CLAIM if w in text]` 是裸子串，`_freeze_negated` 只被冻结闸调用。⇒ 判据今日为假，非恒真。

### A41 · 性质断言没有复验日
- **判据**：`python -X utf8 scripts/_scan_nature_claims.py --report` ⇒ `work-style-external-research-source-classes.md` 命中数由**今日 4 → 0**，且该文件仍含那两条断言原文（防删行刷数）。
- **为什么会假**：① 仍有一行无复验标记；② 断言被整段删掉；③ 扫描器坏掉/扫描面变空。
- **我跑过的**：扫描面 **405** 个 `.md`；命中 **119** 行；目标文件 **4** 行。（带反空满足控制。）

### A34 · 孤儿扫描器词表是白名单
- **判据**：`python -X utf8 scripts/check_pending.py` ⇒「孤儿待办文档」段**点名** `docs/ai-agent-structure-audit-20260923.md`。控制项：无待办字样的 evidence 文档**不得**被点名。本判据只改「报什么」，**不改退出码** ⇒ 与该模块自述的「只报告」不冲突。
- **为什么会假**：① 仍不点名（未做）；② 放宽到把 evidence-only 文档也点名（把正常当缺陷 —— 正是该段注释自己警告的）。
- **我跑过的**（本轮新发现）：该文档 `:122` 有「一个待裁的开关」、`:159` 有「需要用户本人点头」，7 词命中 0；**而「去后缀文件名 in 总账」= True** ⇒ 扫描器的 `_f[:-3] in _ledger` 分支直接 `continue` ⇒ **该文档因「被引用」而被判定「有入口」**，根本没进词表判断。⇒ 洞不止词表一个。

### A73 · 挡 BUY 的 6 个族名是裸的
- **判据**：给 6 个族名各写一条 `factor_interventions`（`why` 非空），跑只读 SQL 算 `set(DEAD_BUY_SOURCES) - 已登记` ⇒ 期望 **`[]`**（今日 = **全 6 个都缺**）。
- **为什么会假**：任一族名缺行或 `why` 为空。残余局限已写明：守覆盖不守质量；质量那一半由既有 `register()` 保证（`why` 为空直接 `raise ValueError`）。
- **我跑过的**：`factor_interventions` 共 35 行、空 `why` = 0；`missing` = `['anomaly','chart_math','ml_daily','ml_minute','ml_model','momentum']`。

### A74 · cron 到期后改挂 scheduler
- **判据**：`from src.agent.scheduler import SCHEDULE` ⇒ panda 项**非空**（今日 `[]`）；且 `grep -c panda_credit_daily src/agent/scheduler.py` ≥1（真调用点，防只写名字）。
- **为什么会假**：① 无 panda 项；② 只写名字没接脚本；③ 单看「cron 没了」会误判完成 —— 故判据**刻意不把 cron 消失当证据**（代理量）。
- **我跑过的**：`SCHEDULE` 无 panda；`grep panda src/agent/scheduler.py` = 0；cron `e09d2707` 仍在（`43 20 * * *`，recurring=True），其 prompt 逐字写着「7 天后自动过期 ⇒ 改挂 `src/agent/scheduler.py` 日任务」。
- ⚠ 该行另两半（gift −10 是过期还是被消费、余额数字）**不可取得判据**（平台无算力条款页），且余额随每日 20:43 cron 自动产新记录 ⇒ 那半句建议改判**记录**。

### A86 · id 形状/编号空间无测试
- **判据**：pre-commit 链加「只看**新增行**」的断言（① id 形状 ② 节内不重号）+ 双侧喂靶（`T10-b` 型非法 id 与节内重号 ⇒ 必须红；合法新行 ⇒ 必须绿）。命令 `python -m pytest tests/test_ledger_id_space_guard.py -q`。
- **为什么会假**：① 非法 id/重号被放行；② 把合法 id（`A3` / `#63` / `B2 执行质量` 这类**别的表的叙述列**）也判红 —— 正是条目自记的「531 候选里 103 不匹配」⇒ 必须只看新增行。
- **我跑过的**：全量列 `tests/`（145 个文件）；`test_backlog_status_parser.py` 锁**解析器格式覆盖**、`test_ledger_cell_counts.py` 锁**格数众数**，两处都不涉 id 形状；`grep` 三个关键词 = 0 命中 ⇒ 条目的**实质结论仍成立**。

### A51 · 失败原因走 debug 级
- **判据**：把 `get_valuation_history` 里 `_guard_response` 失败时的 `logger.debug` 升成 **WARNING + 按符号去重**；`python -m pytest tests/test_baostock_query_timeout.py -q` 三层断言：首失败 ⇒ 1 条 WARNING；同 symbol 再失败 ⇒ 0 条新增；换 symbol ⇒ 又 1 条。
- **为什么会假**：① 仍走 `debug`（默认级别下 WARNING 计数 0 = 今日）；② 每次都快报 ⇒ 第二臂红（去重丢失、高频刷屏）。
- **我跑过的**：`_guard_response` 为假时 `logger.debug(...)` 后返回空 DF ⇒ 异常**在函数内被吞**、传不到调用方的 `print(f"… 异常 {e}")`；调用方 `len(df)==0` 分支只 `failed += 1` **不打印任何东西** ⇒「`grep 异常` = 0」是必然。残留③实测仍在。

### A62 · 已成交没有成交价
- **判据**：`select count(*) from sim_orders o where o.status='FILLED' and o.fill_price is null and not exists(select 1 from sim_trades t where t.order_id=o.id and t.price is not null)` ⇒ 期望 **0**；若 >0 ⇒ 那些才是真缺口。
- **为什么会假**：当且仅当存在 FILLED、无 `fill_price`、**且 `sim_trades` 里也没价**的行。分母非空（今日 213）⇒ 非空满足。
- **我跑过的**：总 924 · REJECTED 588 · **FILLED 336** · 全表有 `fill_price` **129** · FILLED 且有 **123** ⇒ 缺口 **213**；而这 **213/213** 都能在 `sim_trades` 找到 `order_id` 对应且 `price` 非空（该表 342 行）⇒ **成交价没丢，只是没回填进 `sim_orders.fill_price`**。
- ⚠ 建议 **split**：sigma_eta 那半边判据不可证伪（无输入能让它变假）⇒ 改判记录；④ 独立结案。

### A20 · 存在性否定名单外永远沉默
- **判据**：把 `_CLAIM_ABSENCE_RE` 补到覆盖 `缺失/缺/未发现`；**双侧**喂靶：坏样本 `该表缺失。` / `本项目缺少缺失值处理。` ⇒ 必须命中；好样本 `不能/不会`（情态）⇒ 必须不命中。命令 `python -m pytest tests/test_defect_claim_gate.py -q`。
- **为什么会假**：① 名单外仍沉默（=今日）；② 补宽到把情态动词吃进来 —— 那是**已量过的坑**（宽版在 4,073 条消息里命中 1,070 处、全是情态误报）。
- **我跑过的**：`该表缺失。`⇒`[]`；`本项目缺少缺失值处理。`⇒`[]`；`本项目不存在该路径。`⇒`['不存在']`。

### A66 · 25 项清单没有终态定义
- **判据**：解析 `docs/session-findings-20260924.md` 的编号行 ⇒ 末格含 `⏳/未落盘` 的行数 **4 → 0**，**且**编号行总数仍 = **43**（防删行/合并刷分子）。终态枚举：✅已处置 / 已挂总账+id / ⛔不修+写明理由。
- **为什么会假**：① 仍有 `⏳/未落盘`（分子 4）；② 那 4 行被删掉（分子 0 但**分母 <43**）。
- **我跑过的**：编号行 43；4 行未终态 = `16`（`sim_trades` 自 09-14 零成交 ⇒ 使 §C-P1 空满足）· `24`（证伪地形图**未落盘**）· `25`（B 类 27 条清单）· `b`（待分片点名）。

### N6 · `or 0` 把缺失写成伪造值
- **判据**：先量 Stage-1 那 7 个字段的**实际缺失面**（源实拉一个交易日），分支写死：① ≥1 字段出现 ⇒ 改成显式缺失处理（照 `resolve_turnover` 形状）并加 `tests/test_price_fields_fabricated_zero.py` **双侧**（喂缺失 ⇒ 落 `NULL`；喂真值 12.5 ⇒ 落 `12.5`，防矫枉成 NULL）；② 全 0 次 ⇒ 把「源头总是给值」改成**带日期的实测断言 + 复验命令**，本行改判记录。
- **为什么会假**：① 喂缺失仍落 `0.0`；② 真值被落成 `NULL`（第二臂专抓）。② 支须先跑计数，否则测一个从没缺过的字段 = 空满足。
- **我跑过的**：该段今日仍是 **7 个 `or 0`**（只有 `turnover` 走了 `resolve_turnover()`），且注释**逐字**声明「只改 turnover（上面 open/high/low/… 源头总是给值，不扩大面）」⇒ 那是一条**未实测的断言**。

### N8 · 退出码是全局 any-FAIL
- **判据**：加逐 job 机器信号（`--only <job>` 或按 job 分组退出码），**双侧**：`--strict --only money_flow_sina` rc 只反映该 job（钉子在场 1 / 拔掉 0，与整体 rc 解耦）；整体 `--strict` 仍为 1。命令 `python -m pytest tests/test_longrun_sentinel.py -q`。
- **为什么会假**：① `--only` 不存在（=今日）；② 逐 job 下新增停摆仍不改机器位；③ 把整体 rc 一并改成永远 0（放松方向失明）。
- **我跑过的**：`return 1 if (a.strict and res["stalled"]) else 0` 对**整个集合**取布尔；argparse 只有 `market-db/minute-db/root/now/strict/json`。⚠ 上游实测今日 `--strict` rc=**0**、`money_flow_sina` 已 OK ⇒ 条目的「RC 恒为 1」**今天不成立**（前提消失，缺陷结构仍在）⇒ 判据**不能依赖钉子在场**。

---

## B 类（改判）：为什么它永远不会有「做完」这一天

### A85 → 记录
它是「2026-09-25 02:2x 那一轮定期自查」的**时点记录**：(a)(b)(c)(d) 是当轮 6 处违反（(a) 已在报告中改标），(e) 是那一刻的健康快照（alive / `frozen=false` / 心跳 37s）。它记录「那轮我犯了什么」，**自身没有动作对象** ⇒ 下一轮自查产出新的一行，本行不存在「做完」。
⚠ 但 **(b)(c)(d) 三条未标 ✅**（补口径 / 换通路复核 / 换锚点）⇒ 若用户要追，应**独立立项**，不让这一行承担。
出处：总账 `§🚧 活动挂起项` A85（状态列 =「⏳ 本人已记（当轮落盘）—— 四条均为【复发】」）。

### A72 → 记录
同族。它是 **2026-09-24 20:2x 定期自查**的时点记录：(a)(b)(c)(d) 四处**已在同轮修正落盘**（(c) 还把 §10.5 的判据改成「它是不是**唯一**失败门」并声明原版作废），另加一条测量修正（16:25 / 20:23 的 py-spy 对照）。唯一真开放的子项是 **K3（16:25 无 daemon 线程、原因未核）** ⇒ 应**独立立项**。
出处：总账 `§🚧 活动挂起项` A72（状态列 =「⏳ 待办（2026-09-24 自查登记）」）· `src/agent/factor_backtester.py` 的 `DSR_N_TRIALS` 上方注释。

---

## C 类（判不了）
无（0 条）。凡 A 类都写了「什么输入下为假」，凡 B 类都写了「为什么永远没有做完那天」。

---

## ⚠ 我复核过的判据：上游写过的坏判据（逐条给证据）

| # | 出处 | 坏在哪（类别） | 证据 |
|---|---|---|---|
| 1 | **A20 ③**「`MAX_FIRES_PER_SESSION=3` 用尽后**本会话余下全程静默**」 | **计数错** | 计数键 = `session+":"+子闸名`（`freeze`/`uniq`/`absence`）**加**裸 `session` ⇒ **4 键 × 3 = 上限 12**。见 `defect_claim_gate.py:_fires_so_far` 与 `MAX_FIRES_PER_SESSION` 上方注释（文件头自述「上限 12 次（不是 3 次）」）。⇒ A23 对、A20 该句错 |
| 2 | **A34 的判据行**把 `_mark` 正则写成 `未执行·未做·待建·…`（**`\|` 被抄成 `·`**） | **照抄会得到一条恒不触发的正则** | `scripts/check_pending.py` 的 `_mark` 里是 `未执行\|未做\|…`（`\|`）；另：该行引的行号 `:645` **现已漂到 `:658`** ⇒ 引用应按符号名 |
| 3 | **A34 的实测半句**（该文档「既不进总账入口、也不被点名」） | **半过期 + 我新发现第二个洞** | 该文档 `:122`/`:159` 仍在；但**它现在因「文件名被总账引用」而被扫描器 `continue` 跳过**（`_f[:-3] in _ledger` = **True**）⇒ 「不被点名」的**原因变了** |
| 4 | **A86 的引据**「`ls tests/` + `grep` 为空」 | **单向否定**（一条通路就下「没有」） | 换通路复核（全量列 145 个测试文件 + 读两份 ledger 测试的 docstring）后**结论仍成立**，但**引据方法不成立** ⇒ 应写成「按 `tests/` 全量列名 + 逐个读 docstring 断言其覆盖面」 |
| 5 | **A62 的「207 笔没有成交价」** | **口径混用** | 207 = `336(FILLED) − 129(全表有 fill_price)`；正确口径应为 `336 − 123(FILLED 且有 fill_price)` = **213**。同一张表上「有 fill_price」与「FILLED 且有 fill_price」是两个集合（129 vs 123） |
| 6 | **A74 的引文时刻**「日志 `07:25:33` 是 gift 60 / nextExpire 10.0」 | **时刻错（字段对）** | `logs/panda_credit_daily.log` 首行 = `"now": "2026-09-24T**02:25:33**"`，`gift 60.0 / nextExpireAmount 10.0 / nextExpireAt 2026-09-24 23:59:59` —— 数值逐字相符、**时刻差 5 小时** |
| 7 | **A41 自己产出的判据**（频率措辞必须 N 采样）被**它自己那次翻转**违例 | **判据自败（单采样下结论）** | 条目原文自记：「第一次单测 200/1.12s ⇒ 看起来『已翻转』——但那是错的读法」。⚠ 这一条**是上游指出的，我本轮未复跑网络** ⇒ 标**转述·未核** |
| 8 | **A85 的「近 40 行 = 19 次」** | **滑动窗口数写成了硬值** | ⚠ **我本轮未复量 `watchdog.log`** ⇒ 标**转述·未核**，不作判决输入 |

---

## 覆盖自查
分配 **14** = 已读 **14** = 已判 **14**（三数相等）。
已读 = 逐行读总账原文（按 `(节, id)` 定位，⛔ 未按 id 全局匹配）+ 只读探测（`scripts/**` 源码、`src/**` 源码、`docs/*.md`、`tests/` 目录列举、`config/panda_hypothesis_queue.jsonl`、`logs/panda_credit_daily.log`、`~/.claude/scheduled_tasks.json`、`market_data.db` 的 `sim_orders`/`sim_trades`/`factor_interventions`）。
⛔ 未写记忆库、未改总账、未改 `src/**`、未跑 git 写、未打印任何凭据值；所有 DB 连接均 `uri=True` + `mode=ro`。
⚠ 一处编号撞车已按节区分：`N6` 在本片只判 `sec=09-19 新发现的缺陷`（= `or 0` 家族）；另一节 `C. ⏳ 新待办` 的同名 `N6`（`longrun_sentinel` 输出从未到达过人）**不在我名下**。
