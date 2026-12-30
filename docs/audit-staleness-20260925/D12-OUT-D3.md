# D12 批 · D3 片 —— 逐条「补完判据 / 改判记录」

## 汇总   分配 14 = 已判 14  ·  A 10 · B 4 · C 0

- **A 类（已补可跑判据）10 条**：`#86` · `#95` · `#125` · `#127` · `#98` · `#102` · `P1#2``(真待办·P1)` · `W2` · `W3` · `#40`
- **B 类（改判）4 条**：`夜场#2`(已裁决) · `夜场#4`(已裁决) · `夜场#5`(记录) · `P1#5`(已裁决)
- **C 类 0 条** —— ⛔ 我没有为凑数硬写 A：每一条 A 的 `crit_check` 都点名了「它在什么输入下为假」，
  且**本轮至少对 8 条给了当场跑出来的、让判据**现在为假**的实测输出（见各条 `probe_out`）。
  剩下 2 条（`#86` / `P1#2` 的 diff 那一半）转述的地方我都标了「未核」。
- ⚠ 本片**一条也没 close**（作业单第 1 节：close 不在授权面内）。

---

## A 类（补判据）：逐条给「命令 + 期望输出」+「它在什么输入下为假」

> 全部按本仓既有体例落成：**回归锁 + 已知坏版本必须先 FAIL + 双向夹逼**（先例：`tests/test_turnover_fabricated_zero.py`）。

### `#86` · 审计 · 交易/执行 —「执行轨分红双重扣税(−36%)」
- **命令 / 期望**：`python -X utf8 -m pytest tests/test_dividend_tax_symmetric_across_books.py -q` → `2 passed`。
  ① 同一 `(symbol, end_date)` 的分红现金口径在两账本必须**同向**且引用**同一个**口径符号：
  `src/simulation/corporate_action.py`（写 `sim_portfolios`/`sim_positions`）与
  `src/simulation/execution_ledger.py::apply_dividends`（写 `exec_account`）不得一处乘税、一处不乘。
  ② fixture 的 `first_buy`/`ex_date` 各落三段（≤30 天 / ≤1 年 / >1 年），断言两侧税后现金差 ≤ 0.01。
- **什么输入下为假**：① **当前 HEAD 下必假** —— `corporate_action.py` 文件头自述「红利税…未建模 — 记税前」，
  而 `execution_ledger._dividend_tax_rate` 实算 20%/10%/0%、`apply_dividends` 逐字 `gross→tax→net`，两处无共享符号 ⇒ 红。
  ② 反向：把 `_dividend_tax_rate` 改成恒 `return 0.0` 也能让 ① 过 ⇒ 故 ② 用三段 fixture 夹住税率函数没被架空。
  ③ 空满足：删测试 ⇒ `pytest` exit 5 ⇒ 按 FAIL 读。
- **我跑过的（只读）**：读文件头 + 两个函数的 docstring + `apply_dividends` 源。
  输出：`fetch_implemented_dividends` docstring 逐字「**本函数只给税前口径**」；`_dividend_tax_rate` docstring 逐字
  「股息红利差别化税率(财税[2015]101号): 持股≤1月 20% / 1月-1年 10% / >1年 0%」。
  ⇒ 同一取数函数的口径，在两条账本上被**一处乘税、一处不乘**。
- ⚠ 残留（如实标）：判据闭的是「两账本同向 + 单一符号」，**⛔ 不闭**「`cash_div` 到底是税前还是税后」——
  那需要一次带出处的只读实测。格里的 `(−36%)` 本轮仍未复跑 tushare。

### `#95` · 审计 · 交易/执行 —「交易路中低 7 项」
- **命令 / 期望**：`python -X utf8 -m pytest tests/test_trading_path_low7.py -q` → `7 passed`（七子项**各一个独立 test**）：
  (a) `trading_daemon.py::_get_stop_loss_pct` 的 docstring「whichever is tighter」与返回值方向一致；
  (b) `goal_ledger.py::validate_buy_intent` 对 `reason` 无 `%` 的输入，必须与 `reason` 含 `+0.0%` 的输入**可区分**；
  (c) `trading_daemon.py::_has_pending_buy` 的 SQL 必须带年龄上限；
  (e) `execution_ledger.py::_lot_size` 与 `constraints.py::get_board_lot_rule` 对同一 symbol 必须同源；
  (f) 平仓取数不得写成 `available_qty or total_qty`（须区分「可用=0」与「无字段」）；
  (g) `trading_daemon.py::_grade_signals` 的控盘调整必须回写 `sig["confidence"]`。
- **什么输入下为假**：① **当前 HEAD 下 6/7 项为假**（见下"我跑过的"）⇒ 非恒真。
  ② 单向防护：`#95-d` 已修 ⇒ 若写成一个聚合断言「改一处就变绿」⇒ 故**强制 7 个独立 test**，
  且每个 test 先喂已知坏版本证明它会红。③ 空满足：`-k` 命中 0 ⇒ exit 5 ⇒ 按 FAIL 读。
- **我跑过的（只读）**：导入真模块调用 + `inspect.getdoc` / `inspect.getsource`。
  `_lot_size('688017')=200` vs `get_board_lot_rule('688017')=(200, 1)`；
  `validate_buy_intent({'symbol':'600519','reason':'放量上涨','confidence':0.9})` → `(True, '通过研究验证')`（追高闸 fail-open）；
  `_get_stop_loss_pct` docstring「1.5× ATR or account floor, whichever is tighter」而函数体 `max(floor, min(0.10, atr*1.5))`（取更松）；
  `_has_pending_buy` 的 SQL 只含 `status='pending' AND direction='BUY'`（无 `created_at`）。
- ⚠ 子项 d（`redeem_repos` 双记）本轮复核**已修**，其 test 应写成防回归而非待修。

### `#125` · 审计 · 交易/执行 —「`_is_done` 子串匹配把『仍留』判成已完成」
- **命令 / 期望**：用 `importlib` 加载真 `scripts/backlog_status.py`，调真 `m._is_done`，喂三条格内逐字样例：
  `'⚠ **虚报已修；自伤写锁**仍留'` → **`False`** · `'✅ 已完成'` → `True` · `'🚧 做到一半待办'` → `False`
  （或落成 `tests/test_lead_mark_default_deny.py` → `3 passed`）。
- **什么输入下为假**：① **当前 HEAD 下第一项给 `True`**（本轮实跑）⇒ 判据现为假，非恒真。
  ② 反向（防「把 `⚠` 一刀切当 open」）：第二项必须仍 `True`、第三项必须仍 `False` ⇒ 放宽方向也夹住。
  ③ 空满足：只断言第一项 `is False` ⇒ 一个恒 `return False` 的 `_is_done` 也能过 ⇒ 故三条必须同测。
- **我跑过的（只读）**：`importlib` 加载真模块直接调函数。
  输出：`'⚠ **虚报已修；自伤写锁**仍留' -> _is_done=True state=done lead='⚠'`；`LEAD_OPEN=('⏳','⛔','🚧')`
  ⇒ `⚠` 不在 `_LEAD_OPEN`，落到 `DONE_MARKS` 的子串「已修」命中。
- ⚠ 本批**不闭**；改 `_LEAD_OPEN`/名单属**改判决数**（会整体移动头条数），需用户点名。

### `#127` · 审计 · 交易/执行 —「『读状态失败 ⇒ 静默返回默认值』这一类只修了 2 处」
- **命令 / 期望**：`python -X utf8 -m pytest tests/test_silent_default_census.py -q` → `1 passed`。
  测试用 AST 普查「`json.load` 之后 8 行内 `except` 直接 `return {}`/`[]`/`None`/`0`/`0.0`」，
  键用 **`(相对路径, 所在函数限定名)`**（⛔ 不用行号 —— 行号会漂），断言：
  ① 普查集合 **==** `VETTED` 的键集（default-deny：新增一处 ⇒ 红）；
  ② `[k for k,v in VETTED.items() if v=='必须抛'] == []`（「该默认可被静默吞掉」的成员全部清零）。
- **什么输入下为假**：① **当前 HEAD 下必假** —— 本轮同口径普查 = **22 处**，`VETTED` 尚未逐条定判 ⇒ ② 非空 ⇒ 红。
  ② **空满足（本判据最脆的一环，已显式锚住）**：普查器路径/正则写坏 ⇒ 集合变空 ⇒ ① 的 `==` 与 `VETTED` 不等 ⇒ 红；
  再加锚 `len(VETTED) > 0`。
  ③ 单向：修好一处但不改 `VETTED` 的判 ⇒ ② 仍未清空 ⇒ 红（防「只做准入、不做回收」）。
  ④ ⚠ **可伪造面（如实记）**：有人把 `VETTED` 该条直接改成「默认值是对的」即可让 ② 变绿而代码未改
  ⇒ 本判据夹得住**代码**，夹不住**判词的诚实**。
- **我跑过的（只读）**：自写 AST+正则普查器扫 `src/**/*.py` + `scripts/*.py`（窗口 = `json.load` 行起 8 行）。
  输出：`files_scanned=523 hits=22`，逐条见 JSON 的 `probe_out`。
- ⚠ **本轮 22 条与账本 `#127` 自列的 22 条【组成不同】**（不同仪器：窗口口径 + 类别判定不同）⇒ **⛔ 不给 `22→N` 的 delta**。

### `#98` · 审计 · 数据层 —「复权口径在 fallback 链/缓存键/原始表里混用」
- **命令 / 期望**：`python -X utf8 -m pytest tests/test_adjust_caliber_at_write_boundary.py -q` → `2 passed`。
  ① 正例：打桩 `SinaClient.get_stock_daily` 返回 `attrs['adjust']='qfq'` 的 df，跑
  `src/data/market/stocks.py::fetch_stock_daily`（临时库）⇒ 写入**照常完成**。
  ② 反例：打桩返回 `attrs['adjust']='none'` 的 df ⇒ 写入侧必须**留下可判定的痕迹**（该次写入带口径标记且被读回），否则拒写。
- **什么输入下为假**：① **当前 HEAD 下必假** —— ①/② 的产出物只有**写者**、没有读者，
  `fetch_stock_daily` 的 upsert 循环**从不读 `attrs`** ⇒ ② 必红。
  ② 空满足：若写成「不许出现 fallback」，删掉分支即过 ⇒ 故 ① 的正例必须保留；
  若写成「写入必须带标记」而一个恒 `raise` 的实现也能过 ⇒ 两向夹住。
  ③ 删测试 ⇒ exit 5 ⇒ 按 FAIL 读。
- **我跑过的（只读）**：`grep attrs['adjust']` / `attrs['source']` 全仓 + 读 fallback 分支与 upsert 循环。
  写者 2 处：`src/data/sources/sina_client.py`（`df.attrs["adjust"]=_cal` / `"unknown"`）、
  `src/data/sources/source_chain.py::_tag_source`（`result.attrs["source"]=name`）；读侧**仅一个测试**。
  fallback 逐字 `sc.get_stock_daily(symbol, start_date, end_date)`（**无 `adjust` 形参**）。
  ⇒ 口径标记在**写回处被丢弃**，主源 qfq 与 fallback 不复权写进同一张表同一批列。
- ⚠ 判据的不确定面：留痕的具体形式（新列 or 拒写）由实现定 ⇒ 本判据在实现时需补一行 fixture。

### `#102` · 审计 · 数据层 —「`_parse_pct` ×100 边界错」
- **命令 / 期望**：`python -X utf8 -m pytest tests/test_parse_pct_own_contract.py -q`。
  断言表**直接取自** `src/data/money_flow.py::MoneyFlowFetcher._parse_pct` **自己 docstring 声明的契约**
  （逐字「Parse Eastmoney percentage value (-350 means -3.50%)」= 入参为整数×100）：
  `'-350'→-3.5` · `'-100'→-1.0` · `'50'→0.5` · `'1'→0.01` · `'-1'→-0.01` · `'0'→0.0` · `''→0.0`。
- **什么输入下为假**：① **当前 HEAD 下必假**（`'1'→1.0`、`'-1'→-1.0`）。
  ② 反向：改成恒 `return v`（不除 100）⇒ `'-350'→-350.0 ≠ -3.5` ⇒ 红（防一刀切）。
  ③ 删函数/删测试 ⇒ exit 5 ⇒ 按 FAIL 读。
  ④ ⚠ **残留**：本判据闭的是「**代码与它自己声明的契约**一致」，⛔ **不闭**「该契约本身是否符合 `f169` 的真实量纲」。
- **我跑过的（只读）**：导入真模块跑边界表。输出：`'-350' -> -3.5 · '-100' -> -1.0 · '50' -> 0.5 ·
  '1' -> 1.0 · '-1' -> -1.0 · '0' -> 0.0 · '' -> 0.0`；函数体 `return round(v / 100, 2) if abs(v) > 1 else round(v, 2)`。
  ⇒ **仅 `|v| == 1`** 与自述契约不符 —— 这正是那个单开关的漏点。

### `P1#2` · 真待办 · P1〔研究/开发〕 —「#352 死磕因子挖掘(第 0 层输入扩充)」
- **命令 / 期望**：`python -X utf8 -m pytest tests/test_input_layer_expansion.py -q` → `1 passed`。
  断言 `sorted(c['name'] for c in src.agent.factor_library.raw_columns())` **⊋ 基线集合**
  （基线写在 fixture 文件里，⛔ 数字不写进判据），且每个新增 `name` 同时出现在
  `src/agent/factor_generator.py::_format_columns` 的输出里（该函数就是喂给 LLM 的数据字典）。
- **什么输入下为假**：① **当前 HEAD 下必假** —— `raw_columns()` = 48 条（实测）；`factor_generator.py` 相对基线
  的 +41 行逐段读全是白名单审计/编码/`task=` 参数 ⇒ 无新输入逻辑 ⇒ 集合相等（不是真超集）⇒ 红。
  ② 反向：从 `raw_columns()` **删掉**一个既有 name ⇒ 不再是基线的真超集 ⇒ 红（防「拿掉名字换数」）。
  ③ 空满足：`raw_columns()` 抛异常/返回空 ⇒ 「⊋ 非空基线」红 ⇒ 不空满足。
- **我跑过的（只读）**：`n_raw_columns=48`，键 = `['dtype','family','meaning','name','unit']`
  ⇒ **输入层是可机械枚举的声明式字典**；`_format_columns()` 逐字 `for c in fl.raw_columns()` 并拼进 `_build_prompt`。
- ⚠ **判据不依赖用户选哪几条字段** —— 只要求「比基线多出至少一条且进了数据字典」⇒ 用户一旦点名单即可判。
- ⚠ 残留：把「名字进了字典」当「数据真能取到」是弱面（加一行 name 而底层列不存在也能过）；
  需第三条断言（新增 name 在取数/落 df 侧有对应列）—— 本轮**未**设计到机械可判，**标未核**。

### `W2` · C. 新待办（W 系列） —「另 7 张 ORM 表的同类」
- **命令 / 期望**：`python -X utf8 -m pytest tests/test_orm_default_columns_census.py -q` → `2 passed`。
  ① 扫 `src/data/storage/models.py` 取「`Mapped[非 Optional]` + `default=` + 无 `server_default=` + 非主键」，
  按 `__tablename__` 归组，断言结果 **==** 登记表（default-deny）。
  ② **锚（防空满足）**：断言 `len(登记表) > 0` 且表数/列数与扫描结果一致（实测 7 表 / 17 列）。
- **什么输入下为假**：① 反向：删掉任一 `default=` ⇒ 扫描结果 ≠ 登记表 ⇒ 红（两向夹住）。
  ② 单向：登记表只增不减会单调累积 ⇒ 断言用 `==` 而非 `⊇`。
  ③ 空满足：扫描器写坏 ⇒ 结果为空 ⇒ ① 不等 ⇒ 红；② 的「登记表非空」把「扫出 0 条也算过」堵死。
  ④ 删测试 ⇒ exit 5 ⇒ 按 FAIL 读。
- **我跑过的（只读）**：自写扫描器按 `__tablename__` 归组，输出 `tables=7 cols=17`（逐表逐列见 JSON）。
  ⇒ 与账本 `W2` 的「另 7 张 ORM 表」**数目一致**。
- ⚠ 残留：本判据夹的是「未点名的列在 **ORM 声明层面**存在」，**⛔ 不夹**「运行时真有手写 INSERT 漏点名」——
  后者是 `docs/handoff-20260925/DIGEST/CENSUS-ORM-DEFAULTS.md` 已执行过的 P1/P2 普查（实测 P1=0 / P2=0），**两者不互相替代**。

### `W3` · C. 新待办（W 系列） —「文档声明与实际不符」
- **命令 / 期望**：`python -X utf8 -m pytest tests/test_backfill_money_schedule_claim.py -q` → `2 passed`。
  ① 断言 `backfill_money_standalone.py` 文件头**不含**逐字「Run daily at 08:30 via Windows Task Scheduler」，
  且 `.claude/skills/data-pipeline.md` **不含**「Daily 08:30」+「`backfill_task.bat`」这组假声明。
  ② **锚**：断言该 `.py` 仍存在、体积 > 1000 B、且文件头仍有「Standalone backfill」自述。
- **什么输入下为假**：① **当前 HEAD 下必假**（三处命中，见下）。② 反向：删文件也能让 ① 变绿 ⇒ ② 的锚堵住。
  ③ 单向：只改一处而漏另一处 ⇒ ① 仍红（两处都必须改）。
  ④ 删测试 ⇒ exit 5 ⇒ 按 FAIL 读。
- **我跑过的（只读）**：`grep -n "08:30\|Task Scheduler"` 打两处文件。输出：
  `backfill_money_standalone.py:2:Run daily at 08:30 via Windows Task Scheduler or manually.` ·
  `.claude/skills/data-pipeline.md:95: … | Daily 08:30 | backfill_task.bat → backfill_money_standalone.py |` ·
  `:122: … Wait for 08:30 task or run backfill_task.bat manually |`。
- ⚠ 落判据时**不得**把「不存在任何调度入口」写进文件头 —— 是否有**非计划任务**的入口本轮**仍未核**（K3）；
  订正文本只能写「本脚本当前不由 Windows 计划任务触发（实测全任务搜 `backfill_task`/`backfill_money` 零命中）」。
- ⚠ 本判据**只闭「订正文档」这条路**；「补真调度」那条与**已裁决的设计**相反（三个 CLI 计划任务全 Disabled，
  日常调度在进程内 `TradingScheduler`）⇒ ⛔ 不写进判据。

### `#40` · Bug · 其他手查 —「概念采集被打断却记 `LastTaskResult=0`」
- **命令 / 期望**：`python -X utf8 -m pytest tests/test_concept_board_exit_code.py -q` → `2 passed`。
  ① 已知坏样本：把取数打成「请求的概念全部返回 0 行 / 抛 `chameleon` 墙」的桩，跑
  `collect_concept_boards_ths.py::main()`，断言它以**非零**退出码结束（`SystemExit.code not in (0, None)`）。
  ② 反向：全覆盖桩 ⇒ 断言退出码为 **0**。
- **什么输入下为假**：① **当前 HEAD 下必假** —— `main()` 唯一的 `sys.exit(0)` 在锁分支，其余路径 `return None`
  ⇒ 坏样本下退出码仍是 0 ⇒ 红。
  ② 反向（防「恒 exit 1」）：② 的全覆盖桩必须 0。
  ③ 空满足：只断言「抛了 `SystemExit`」而不读 `.code` ⇒ `sys.exit(0)` 也能满足 ⇒ 断言必须读 `code != 0`。
  ④ 单向：只加「失败即非零」而不测「成功即零」⇒ 恒非零的实现也能过 ⇒ ② 是必须的另一半。
- **我跑过的（只读）**：读 `collect_concept_boards_ths.py` 的退出路径与 `main()` 末尾 + `.bat` 动作行。
  输出：`main()` 内 `sys.exit` **仅 1 处**（锁分支，参数 `0`）；末尾逐字打印
  「完成: 概念=… 关系行=… | 失败 {fail} | 总耗时 …」之后**无任何按 `fail` 决定的出口**；
  `concept_board_daily.bat` 动作行逐字为 `python … collect_concept_boards_ths.py --snapshot --limit 20 --max-pages 5 >> concept_board_ths.log 2>&1`
  （无 `exit /b %ERRORLEVEL%` 之类传播）。

---

## B 类（改判）：逐条给「为什么它永远不会有做完这一天」+ 出处

### `夜场#2` · 「D5 接线」→ **已裁决**
该行是 `docs/backlog-master-20260917.md` 里「**✅ 2026-09-24 00:4x 用户裁决（六行决定表 —— ⚠ 落盘，因为它此前只活在对话里）**」
的**决定格**，格内逐字「⛔ **物理接线不接**」—— 这是一条**已作出的决定**，不是待办，所以没有「做完」这一天。
- 出处：该表表头逐字（**用户裁决**，⛔ 非 agent 自定）· `src/simulation/d5_execution_gate.py`（模块外 grep 0 命中，确未接线）。
- ⚠ **激活条件（对象一出现即激活）**：同表第 6 行（`src/agent/forward_shadow_gate.py`）现为「**部分完成**」——
  数据接入 / 悲观填充 / 涨停日不计观测 / D5 挂载点**均未做**。当**挂载点**真的出现时，
  「逻辑门禁可接」才成为一条**新**待办，届时按 A 类立判据。

### `夜场#4` · 「`P_max`」→ **已裁决**
同为六行决定表的一格，内容是对 `P_max` 的**设计裁决**（硬编码常量 · 参与率比 10% 低 400 倍 ⇒ 不触发 ·
⛔ 不得暴露给 LLM 段）—— 它是一组**设计约束**，不是活。
- 出处：六行决定表（同上）· `src/simulation/d5_execution_gate.py` 符号 `P_MAX_DEFAULT` / `check_capacity`。
- 前两半本轮逐字复核吻合（`P_MAX_DEFAULT = 0.10`；模块 docstring 逐字「本项目参与率比它低约 400 倍」）。
- ⚠ 第三半「不得暴露给 LLM 段」**未核**，它是**约束的执法**、不是本行的「做完」⇒ 应由**新条目**承载。
  **⛔ 把本行改判为已裁决 ≠ 该约束已被核。**

### `夜场#5` · 「24 个月样本外测试」→ **记录**
这是**方法论局限的登记**（只否证、不证实；去掉的是**模型**的污染、没去掉**人**的）——
它描述的是**一类结论的强度上限**，不是可执行的活，所以永远没有「做完」。它反而应**长期保留**：
它是解读任何「有效」结论时的护栏。
- 出处：六行决定表 · `src/agent/forward_shadow_gate.py` 符号 `ShadowInput.calendar_floor_months`
  （值 `24`，注释逐字「⚠ 兜底下界（⚠ **不是统计判据**）」）/ `calendar_floor_obs` / `judge` /
  `min_obs_required`（自带「⚠ 诚实标为**近似**」）。
- ⚠ 与 `review_basis` 同根这一点本轮**未复核**。

### `P1#5` · 「#354 PBO 翻号否决」→ **已裁决**
该行的「本体」09-24 已定案（**拆名**：时序维并入 PBO / 干预轴维走 `_gate5_signflip` / 禁裸词「翻号」），
格却仍写「开」⇒ 虚高。作为一条**具名待办**它已**没有剩余动作**，所以没有「做完」这一天。
- 出处：账本 `A53` 状态列逐字「主体已定案（拆名）；残留 ①后半·②③」·
  `src/agent/constraint_judge.py` 符号 `_gate5_signflip` · `src/agent/backtest_overfit.py` 符号 `pbo_single`。
- ⚠ **残留 ①后半（是否把 `Prob[OOS<0]` 落成显式量）②#352 的 29 条字段取舍 ③记忆合并 不属于本行**
  —— 它们的归属地是账本 `A53`。拆名时须把它们**留在 `A53`**，⛔ 不要随本行一起消失。

---

## C 类（判不了）
**0 条。** 见上方汇总处的说明 —— 本片没有一条是「既给不出可跑判据、也不是记录/裁决」的。

---

## ⚠ 我复核过的判据：哪些上游写过的判据其实是【可空满足 / 恒真 / 单向 / 判过头】

1. **`#102` 的 `unverifiable`（「永不可闭」）—— 判过头。**
   `MoneyFlowFetcher._parse_pct` 的**自有 docstring** 已声明入参契约（逐字「-350 means -3.50%」），
   而代码在 `|v| == 1` 处与**自述契约**矛盾（本轮实跑 `'1'→1.0`）。
   ⇒ 「代码与自述契约一致」是**可机械判**的 ⇒ 该条不应停在 C，可降为 A。
   ⚠ 但审计对「`f169` 真实量纲未定」的判断**是对的** —— 我只是把判据的**作用域**收窄到「契约一致性」。

2. **`#40` 的 `D9①`（可被空满足）—— 方向对、深度不足。**
   它把本条读成「危害句是条件句 + 当前零消费者 ⇒ 判据在零对象下也通过」。
   而本轮实测**更强**：不是「没有消费者所以判不了」，而是**生产者自己就把失败报成成功**
   （`collect_concept_boards_ths.py::main` 在 `fail > 0` 时仍退 0）⇒ **与消费者无关、今天就可判**。

3. **`W2` 的 `D6`（「或加一道只读巡检」这条路已被执行 ⇒ P1=0 / P2=0）—— 把「一次性报告」当「闸」。**
   `docs/handoff-20260925/DIGEST/CENSUS-ORM-DEFAULTS.md` 是**普查报告**，不是**会红的闸**；
   用「已执行」得出本条半闭，会让剩余动作（**把它落成 default-deny 的锁**）消失。

4. **账本 `#127` 自列的 22 条清单 —— 形状法产物，含类别不符项。**
   `src/agent/factor_researcher.py` 那处是**坏行计数并上报**（不是静默默认值）、
   `src/utils/atomic_state.py::read_state` 是**三态返回 `(payload,'corrupt')`**（不是默认值）。
   ⇒ 它**不能当「按类别修」的基线**。且与本轮普查器的 22 条**组成不同**（仪器差）
   ⇒ **任何 `22→N` 的 delta 都不可用**（准则 16）。

5. **`#98` 的 `D1`「一半产出物已在」—— 粒度需收窄。**
   `attrs['source']` / `attrs['adjust']` 只有**写者**（`src/data/sources/source_chain.py::_tag_source`、
   `src/data/sources/sina_client.py`），读侧仅一个测试；`src/data/market/stocks.py::fetch_stock_daily`
   的 upsert 循环**从不读 `attrs`** ⇒ 该产出物**到不了写回处**。
   ⇒ 「已在」**不等于**「在起作用」。

6. **`#86` 的 `unverifiable` —— 对「−36% 量级」正确，但把整条判成不可判过头了。**
   两账本对**同一个取数函数**的口径**一处乘税、一处不乘**是可读事实 ⇒ 该条可给 A 类判据。
   ⚠ 我**不**主张 `−36%` 成立 —— 那个数字仍需一次带出处的只读实测，格应先把 `(−36%)` 去掉。

7. **`夜场#2` / `#4` / `#5` 的 `ok` + `keep` —— 把「决定格」继续按「未收口待办」计数。**
   三行都在「**用户裁决（六行决定表）**」里，`keep` 会让三条**决定**永久占据未收口数。

---

## 覆盖自查  分配 14 = 已读 14 = 已判 14

逐 id 对照（`(节, id)` 定位，⛔ 未按 id 全局匹配 —— 本片有两个 `#2`、两个 `#5`）：

| # | 节 | 结果 |
|---|---|---|
| 86 | 审计 · 交易/执行 | A |
| 95 | 审计 · 交易/执行 | A |
| 125 | 审计 · 交易/执行 | A |
| 127 | 审计 · 交易/执行 | A |
| 2 | 🧭 2026-09-23 夜场产出入口（快照节） | B · 已裁决 |
| 4 | 🧭 2026-09-23 夜场产出入口（快照节） | B · 已裁决 |
| 5 | 🧭 2026-09-23 夜场产出入口（快照节） | B · 记录 |
| 98 | 审计 · 数据层 | A |
| 102 | 审计 · 数据层 | A |
| 2 | 真待办 · P1〔研究/开发 — 原 P0 下移〕 | A |
| 5 | 真待办 · P1〔研究/开发 — 原 P0 下移〕 | B · 已裁决 |
| W2 | C. 新待办（W 系列） | A |
| W3 | C. 新待办（W 系列） | A |
| 40 | Bug · 其他手查 | A |

## 异常 / 仪器说明
- ⚠ **`python`（裸命令）解析到的解释器没有 `sqlalchemy`**（`ModuleNotFoundError`）⇒ 本片全程改用绝对路径
  `C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe`。**下一片若见「模块不存在」，先查是不是这个。**
- ⚠ **本片没有跑过任何库查询**（14 条的判据全落在代码/文本层）⇒ 无 `mode=ro` 记录。这是我这一片的**覆盖边界**，
  如实标注，⛔ 不当成「库侧也没问题」。
- ⚠ **审计给 `#86` 的 `probe` 引用了行号，其中 `execution_ledger.py` 的 `:651-652` 与 `:109` 本轮复核仍在**；
  但我按作业单要求，判据与引用一律用**符号名**，⛔ 不写行号。
