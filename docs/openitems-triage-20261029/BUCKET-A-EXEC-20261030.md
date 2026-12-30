# 桶 A 执行记录（16 条）—— 一条一节：命令 · 原始输出 · 判决 · 分母

> 执行时间：**2026-10-30 21:2x – 22:1x** · 执行者：`openitems`
> 总复跑器：`python -X utf8 logs/tmp/_cc44_20261030/repro_all.py`（**rc=0**，全文落盘 `logs/tmp/_cc44_20261030/repro_all.out.txt`）
> **rc=0 的分母**：脚本自带的覆盖断言 ⇒ **执行的节数 = 14 / 计划 14 · 跳过的节数 = 0**（脚本无 skip 分支，任一节抛异常则整体 rc≠0；末行 `assert N_RAN == 14` 在缺节时会红）。
> ⚠ 本文件里每一个数都是**该复跑器 22:12 那一次**的输出原文；⛔ 不是转述、⛔ 不是上一轮的结论。
> ⛔ 未写 `src/**` · ⛔ 未写生产库 · ⛔ 未 commit · ⛔ 未新增守卫/钩子/定时任务。
> ⚠ **判决三值（⛔ 「执行完毕」不是「收口」）**：`执行完毕` = 本条要求的核查/产物已做完且可复跑（**账本格可能仍未翻**）；`判不了` = 现在没有可跑的入口/主体；`退回B` = 需要人裁。
> ⭐ **本仓「状态符号一义」**：同一个字在两处含义不同，比两边都错更坏 —— 因为它读起来是对的。⇒ 本文件一律用「执行完毕」，**不用「闭」**。

## ⚠ 先划线：**「执行完毕」≠「收口」**

**账本层面，本轮只翻了一条 —— T7（`✅修`）。其余 15 条的账本状态格一个字没动。**

| id | 执行结果 | 账本首标记 | 仍在 `--open` |
|---|---|---|---|
| A31 | 执行完毕 | `⏳ 待裁` | **是** |
| A52 | **部分**（③④完成，⑤判不了） | `🚧 已裁待执行` | **是** |
| A66 | 执行完毕 | `⏳ 待办` | **是** |
| A53 | 执行完毕 | `🚧 主体已定案；残留` | **是** |
| W41 | 执行完毕（口径） | `⏳ 已点名` | **是** |
| W42 | 执行完毕 | `⏳ 已点名` | **是** |
| W45 | **判不了** | `⏳ 待做` | **是** |
| W62 | 执行完毕 | `⏳ 另一半已裁` | **是** |
| A134 | **判据单位错**（等用户裁，原定性见该节） | `⏳ 待办` | **是** |
| 2 | 执行完毕 | `开` | **是** |
| #170 | 执行完毕 | `P2 · 开` | **是** |
| **T7** | **执行完毕 + 已收口** | **`✅修`** | **否** |
| 56 | 执行完毕 | `开` | **是** |
| 103 | 执行完毕 | `开` | **是** |
| A3 | **判不了** | `🚧 步骤 2 已落地` | **是** |
| A8 | **判不了** | `🚧 口径订正` | **是** |

**计数（分母 16）**：执行完毕 **12** · 部分 **1**（A52）· 判不了 **3**（W45 / A3 / A8）。
**账本收口：1**（T7）。⇒ **12 + 1 + 3 = 16**，而 **收口 1**。
⚠ 上面「执行完毕 12」的名单**不含 A52**：A31 · A66 · A53 · W41 · W42 · W62 · A134 · 2 · #170 · T7 · 56 · 103。

⚠ **账本读数来源**（2026-10-30 22:3x 实测，⛔ 不是回忆）：`python -X utf8 scripts/backlog_status.py --open` ⇒ 汇出 156 行到 `logs/tmp/_cc44_20261030/open_2230.txt`，逐 id grep；`T7` 命中 **0**，其余 **15 条各命中 1**。

---

## A31 —— 记忆文件名 → `MEMORY.md` 对账

**命令**（`repro_all.py` §A31，或等价单跑）：

```bash
python -X utf8 logs/tmp/_cc44_20261030/repro_all.py   # 节「A31」
```

**原始输出**（2026-10-30 22:12:00）：

```
记忆文件数(不含 MEMORY.md) = 662
命中 MEMORY.md 文件名子串 = 212
孤儿 = 450
孤儿样例(前8): ['audit-stale-plus-update-cell-is-not-closable', 'deepseek-flash-reasoning-tokens-eat-max-tokens',
 'env-arxiv-api-and-recall-trust', 'env-cn-sellside-research-routes-dead', 'env-deepseek-feedback-repo',
 'env-google-blocked-cn', 'env-model-download-cn', 'env-wigolo-fetch-broken-workaround']
时点 = 2026-10-30 22:12:00
```

**判决**：**执行完毕**（⚠ 账本未收口）（对账产出物存在，450 条孤儿清单落盘 `logs/tmp/_cc44_20261030/A31_orphans.txt`，逐文件对照表 `A31_recon.csv`）。

**分母**：**662**（= `~/.claude/projects/C--Users-<USER>/memory/*.md` 去掉 `MEMORY.md` 本身）。
⚠ **时点量**：21:29 那次是 660 / 210 / 450 —— 文件数与命中数各 **+2**、孤儿数**不变**，说明这期间新增的 2 个记忆文件**都被索引了**（另一会话所写）。⛔ 两个时刻的数不可相减当变化量用。

---

## A52 —— A38/A26 裁决材料的 ③④⑤

**命令**：

```bash
python -X utf8 logs/tmp/_cc44_20261030/repro_all.py   # 节「A52」
ls -la logs/tmp/_cc44_20261030/A52/
```

**原始输出**：

```
03_methodology-constraint.md | bytes= 2622 | '许可'= True | '版本'= True | url数= 7
04_clqt.md | bytes= 1612 | '许可'= True | '版本'= True | url数= 3
05_step35.md | bytes= 2146 | '许可'= True | '版本'= True | url数= 0
原始 HTML 落盘 = 4 份: ['raw_2510.07920.html', 'raw_2601.13770.html', 'raw_2605.24564.html', 'raw_2606.29771.html']
```

**③ 的元数据（逐字，取自落盘件）**

| # | URL | 版本 | 许可 |
|---|---|---|---|
| P1 | https://arxiv.org/abs/2601.13770 | v1（2026-01-20） | arXiv 非独占分发 1.0 |
| P2 | https://arxiv.org/abs/2605.24564 | v2（2026-05-23） | arXiv 非独占分发 1.0 |
| P3 | https://arxiv.org/abs/2510.07920 | v1（2025-10-09） | CC BY 4.0 |

**④ 的元数据**：https://arxiv.org/abs/2606.29771 · **v3** · `CC BY 4.0`。

**判决**：**③④ 执行完毕；⑤ 判不了**（⚠ 账本 `🚧 已裁待执行`，未收口）。

**为什么 ⑤ 判不了（⛔ 不是「没做」）**：⑤ 引的全部是**本仓内部物** —— `constraint_judge`（六关）/ `family_wise` / `backtest_overfit`。它们**没有 URL、没有版本、没有许可**。原验收句「3 个文件各含 URL+版本+许可，缺一项即未完成」对 ⑤ **结构性恒不可满足**（准则 29：判据粒度不得粗于事实粒度）。已换替代判据并写明（`A52/05_step35.md` §「⑤ 真正该有的验收」）。

**分母**：**3**（③④⑤）。

⚠ **本笔只验证「论文存在、标题对得上、版本与许可可查」**；⛔ 未读全文，⛔ 未复核摘要里那些具体数字（−67.1% / +0.30 / +0.23）。

---

## A66 —— 25 项「什么状态算完」

**命令**：

```bash
python -X utf8 logs/tmp/_cc44_20261030/repro_all.py   # 节「A66」
```

**原始输出**：

```
表内编号行数 = 25 | 首末 = (1, 25) | 连续 = True
判 ✅ = 6 | 判 ⚠ = 19 | 判「应改判」 = 1
```

**判决**：**执行完毕**（⚠ 账本未收口）（25 行，每行一个二值验收，`A66-25-done-criteria-20261030.md`）。

**分母**：**25**（= 表内编号 1–25，**逐行数**，⛔ 不是凭印象凑）。
⚠ **自查抓到自己的错并已订正**：上一稿「计数自查」写「✅ = 5（#1 #4 #5 #22 #23）」，逐行复算是 **6** —— **漏了 #9**（`_row_of` 机制位置已订正）。现为 `✅ 6 + ⚠ 19 = 25`，其中 #19 应改判为「记录」（它同时计入那 19）。

---

## A53 —— 三条残留 ①②③

**命令**：

```bash
python -X utf8 logs/tmp/_cc44_20261030/repro_all.py   # 节「A53」
```

**原始输出**（记忆库 `finagent-apocdata-source.md`，92 行）：

```
  62| ## ⚠ 2026-09-23 补：**「传错参数静默忽略」的【第二次实例】—— 换了一家公司、同一个坑**
  66| > **`eastmoney reportapi` 的 `searchText` / `keyword` / `title` / `search` 四个参数名，全被静默忽略** ——
  67| > 四种写法返回的 hits **完全相同（= 50348）** ⇒ **无法从返回里看出参数没生效**。
  70| ⇒ **凡是对「一家」建的判据，对【所有】HTTP 数据源都成立**。
  73| **⇒ 判据（对所有 HTTP 数据源一律适用）**：
```

**判决**：**执行完毕**（⚠ 账本未收口）。

- **①** 独立 `Prob[OOS<0]` —— **不采纳**（PBO 定义已含它），已写死翻案条件；
- **③** 「把教训合并成一条」—— **早就在**记忆库 `finagent-apocdata-source.md:62-76`（2026-09-23 落），**本条不存在待做动作**；
- **②** = #352 字段清单 = **与 W42 同一义务**（两格各记一次）⇒ **只在 W42 做一次**，A53 格里写「见 W42」。

**分母**：**3**（①②③）。

---

## W41 —— Step 3.5 口径

**命令**：

```bash
python -X utf8 -c "import json;d=json.load(open('scripts/_probe_gate_pass_rates.json',encoding='utf-8'));print('n=',d['n']);[print(k,v) for k,v in d['gates'].items()]"
```

**原始输出**：

```
n = 1152
   1_incremental {'pass': 45, 'fail': 1107, 'rate': 0.039062}
   2_aux {'pass': 916, 'fail': 236, 'rate': 0.795139}
   3_keep {'pass': 424, 'fail': 728, 'rate': 0.368056}
   4_pbo {'pass': 1152, 'fail': 0, 'rate': 1.0}
   5_signflip {'pass': 1143, 'fail': 9, 'rate': 0.992188}
   6_mechanism {'pass': 1152, 'fail': 0, 'rate': 1.0}
快照 mtime = 2026-09-20 18:32:49
```

**判决**：**执行完毕（口径部分）**（⚠ 账本 `⏳ 已点名`，未收口），落在 `LANDING-W41-step35-20261030.md`。
⚠ **L3「共同选股」仍未定**（并集 / 交集 / 加权）—— 这是**一个需要人点头的产品口径**，已备好三条可复制短句。

**分母**：**1152**（= 快照里已登记因子的题数）· **6** 关。
⚠ **边界**：这 1152 条量的是**已登记因子**，⛔ 不是「LLM 新产出的表达式」；后者要真跑 `factor_generator`（花 API、写盘）⇒ 本轮**没跑**。所以 L1 的**真判据**（增量关 pass 率须显著高于 3.9%）**今天判不了**。

---

## W42 —— #352 第 0 层输入源（+ 条目 2）

**命令**：

```bash
python -X utf8 logs/tmp/_cc44_20261030/repro_all.py   # 节「W42 / 2」
```

**原始输出**：

```
money_flow_daily ('2016-01-04~2026-10-30', 7380)
analyst_rating ('2016-01-01~2026-09-08', 5624)
fund_holdings ('2016Q1~2026Q3', 6048)
northbound_flow ('2014-11-17~2026-09-01',)
observation_ths_hot ('2026-09-11~2026-10-30', 534)
news_articles ('1718-04-04 00:01:03.000000~2026-10-30 19:59:32.000000',)
holder_number ('19000908~nan', 5272)
limitup_seal ('2025-08-14~2026-08-28', 3638)
northbound_stock rows = 0
factor_registry rows  = 50
```

**判决**：**执行完毕**（⚠ 账本未收口）（表在 `LANDING-W42-352-layer0-20261030.md`，条目 2 与 A53② 都指向它，**只做一次**）。

**分母**：**取 = 按表行 9 / 按原编号 12**，两者都落在 29 以内；逐条写了不取的理由。
⚠ 表内实测到的两个缺口（不是本轮能修的）：`northbound_stock` **0 行**；`holder_number` 的 `MAX(end_date)` 是 `nan`（字符串），日期列混入非日期值。

---

## W45 —— K3「16:25 无 daemon 线程」

**命令**：

```bash
grep -rn "16:25" src scripts docs --include=*.py --include=*.md
netstat -ano | grep ":8888" | grep -i LISTENING
```

**原始输出**：

```
命中行数 = 55 | grep rc = 0
   docs/AMBIGUOUS-BASELINE-20260929.md:32: ... 唯一子项当日已 ✅ 16:25:02 py-spy 定案 ...
   docs/anchor/handoff/000321.md:5: ... 那次「16:25 无 daemon」= 2026-09-24 16:25:02 ...
0.0.0.0:8888 LISTENING 的 PID = ['20036'] | 原探针 PID 46072 在内? False
```

**判决**：**判不了** ⇒ 建议**改判为记录**。

**为什么判不了**：
1. 原文那条探针是 **`py-spy dump --pid 46072`**。**PID 46072 已经不在了**（8888 现在由 **20036** 监听）⇒ **探针主体消失，原命令不可原地复跑**；换 PID 得到的是**另一条样本**，不是对原断言的复核。
2. 「2026-09-24 16:25 那一刻无 daemon 线程」是一个**一次性瞬时采样**；即使今天再 dump 一次显示「在」，也不能判定那一刻；显示「不在」也不能。
3. ⚠ **我自己上一轮写的「grep 16:25 = 0 命中」是错的**：本轮同范围实测 **55 命中**。那次的 0 是**作用域选窄了**（把「时刻字面」当成「唯一对象」）。**本笔订正，⛔ 不沿用旧结论。**

**分母**：**55** 处命中 / **1** 条探针。
**附带的一条今日实测量**（⛔ 不是对 K3 的复核）：`market breadth checked` 由 trading daemon 的 `_tick` 发出，今日 **09:30:13** 有一行（见 T7 节）⇒ **daemon 当天在跑**。这条只能说「今天在」，⛔ 不能说「09-24 16:25 那天也在」。

### W45 补充：按**现行主体**重跑同一探针（2026-10-30 22:3x，记为【事件】）

**命令**：

```bash
wmic process where "ProcessId=20036" get CommandLine,CreationDate   # 先确认主体
py-spy dump --pid 20036                                              # 再跑同一探针
```

**原始输出（节选，全文 `logs/tmp/_cc44_20261030/W45_pyspy_20036.txt`）**：

```
Process 20036: "...python.exe"  -m src.web_server
Python v3.11.9
CreationDate = 20261030080043.166816+480          ← 2026-10-30 08:00:43 启动

Thread 12792 (idle): "MainThread"        _select ← serve_forever ← run_server (src\web_server.py:3957)
Thread 21184 (idle): "Thread-1 (_health_monitor)"   _health_monitor (src\web_server.py:1897)
Thread 25548 (idle): "Thread-3 (_run)"         _run (src\agent\scheduler.py:785)
Thread 24208 (idle): "tqdm_monitor"            wait (threading.py:331)
Thread 9656  (idle): "Thread-27243 (_run)"     _run (src\agent\trading_daemon.py:466)   ← ⭐ trading daemon
Thread 18776 (idle): "sched-factor_generation" on_schedule_event (src\web_server.py:2812)
Thread 480 / 15220 (idle): "Thread-27581/27582 (_readerthread)"   subprocess reader
```

**这条采样能说什么 / 不能说什么**：

- ✅ **能说**：2026-10-30 22:3x 这一刻，**trading daemon 线程在**（`Thread-27243` @ `trading_daemon.py:466`），且 8 个线程**全在 idle**（`select` / `wait` / `join`），**没有线程在自旋** —— 与 2026-09-26 03:58 那次同形。
- ⛔ **不能说**：不能说 2026-09-24 16:25 那一刻在或不在。那是**另一时刻的另一个进程实例**。
- ⛔ **不能说**：「已修」。本条没有任何东西被修过 —— 变的是**进程换了一代**（46072 → 20036），不是代码。

⚠ 与历史对照的形状：09-26 那次是 `Thread-2 (_run)` @ `trading_daemon.py:435`，今天是 `Thread-27243 (_run)` @ `:466` —— **线程序号与行号都变了**，这正说明「帧位置」不是稳定标识，⛔ 别拿行号当同一性证据。

---

## W62 —— 三类时刻：18 个面

**命令**：

```bash
python -X utf8 logs/tmp/_cc44_20261030/repro_all.py   # 节「W62」
```

**原始输出**：

```
表格物理行(含表头) = 19 | 数据行 = 18
表头 = | # | 面 | 主要类别 | 规则（一句话） | 现状 |
```

**判决**：**执行完毕**（⚠ 账本未收口）（`LANDING-W62-time-surfaces-20261030.md`，18 行，每行一个类别一条规则）。

**分母**：**18**（= 数据行，物理行 19 减表头 1）。
⚠ **作用域**：只对**来源文档点过名的面**成立 —— ⛔ 不是「全仓所有面都归好了类」。

---

## A134 —— 退市收益回填：判据（⛔ 不是改造）

**命令**（只读）：

```bash
python -X utf8 logs/tmp/_cc44_20261030/repro_all.py   # 节「A134」
# 或直接：
# sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro', uri=True)
SELECT COUNT(*) AS delisted,
       SUM(CASE WHEN d.last_d IS NULL THEN 1 ELSE 0 END) AS no_bars,
       SUM(CASE WHEN d.last_d <  s.delist_date THEN 1 ELSE 0 END) AS last_before_delist,
       SUM(CASE WHEN d.last_d >= s.delist_date THEN 1 ELSE 0 END) AS last_on_or_after
FROM stocks s
LEFT JOIN (SELECT code, MAX(date) last_d FROM stock_daily GROUP BY code) d ON d.code = s.code
WHERE s.delist_date IS NOT NULL AND s.delist_date <> ''
```

**原始输出**：

```
delisted, no_bars, last_before_delist, last_on_or_after = (439, 123, 316, 0)
判据 last_on_or_after == delisted ? False
```

**判决**：**执行完毕（判据已交）**；**改造退回 B（等用户裁）**。

⭐ **它属于哪一类（这一条必须写明，⛔ 不许混）**：**「判据红，但已定性」** —— ⛔ **不是「判据过期」**，也 ⛔ **不是「已修」**。
  ⚠ **（按 `A134-RECHECK-20261030.md` 改判；该件自记成文 22:2x–22:3x）**：更准的类别是 **「判据单位错」** —— 见本节下方 (b) 与 `DECISIONS-PENDING-20261030.md` 第 4 项。本行保留原文，作为**当时这么定性的现场**。
- 判据红：`last_on_or_after` = **0 / 439**；
- 已定性：这不是「量具坏了」，也不是「还没到时候」，是**退市那一下的收益确实不在序列里**；
- 所以它的账本状态格**不该翻**，要等用户裁（第 4 项，见 `DECISIONS-PENDING-20261030.md`）。
⚠ 账本首标记 `⏳ 待办`，仍在 `--open`。

**分母**：**439** 只退市股；其中 **123** 只**无行情**（改造后必须显式记 `no_data`，⛔ 不许静默丢）、**316** 只最后一根 bar 早于退市日、**0** 只不早于。
⭐ **判据 = `last_on_or_after` 必须等于 439** ⇒ **今天是 0，所以判据是红的**（这正是它还没修的证据，⛔ 不是我的量具坏了）。

⚠ **「判据没满足」vs「判据过期」—— 逐条排除了后者**（本条已被要求单独确认）：

| 问 | 答 | 依据 |
|---|---|---|
| 439 是某时点的快照吗？ | **是当期数，但不是写死的常量** | 判据是**比例式** `last_on_or_after == delisted`，两边都从 `stocks.delist_date` 现算；退市股增减时判据自动跟着变 |
| 那是「还没到该满足的时候」吗？ | **不是** | 439 只的 `delist_date` 全部 **≤ 2026-09-10**，即退市事件**都已发生** |
| 分母里混了永远无法满足的行吗？ | **是，123 只** | 它们**在 `stock_daily` 里一根 bar 都没有** ⇒ 无论怎么改 `_delist_map` 都满足不了 `last_on_or_after` |

⇒ **结论**：判据**确实没被满足**（0 / 439），⛔ 不是过期。但**「全绿」的前置是那 123 只的退市前最后成交要先补上** —— 这一点必须写进账本，否则下一个人会以为「改完代码就绿了」。
⭐ 分母再拆一层（2026-10-30 实测）：**439 = 123 无行情 + 316 有 bar 且全早于退市日 + 0 满足**。

⚠⚠ **复核按 `A134-RECHECK-20261030.md`（该件自记成文 22:2x–22:3x；本节数字我已独立复算）—— ⛔ 上方读数与表格一字不改，只改定性**：
- **(a) 算术没错，分母错了** —— 439 里含 **106 只非 A股**（ETF/LOF **100** + 其它 **6**）；`factor_backtester.py:11` 逐字「只算当时可交易的 A 股(剔 ETF/基金)」⇒ 判据分母 ≠ 服务域。
- **(b) 原定性「判据红 = 活没干完」已作废** —— 改见 `DECISIONS-PENDING-20261030.md` 第 4 项：这是**判据单位错**（真值见下），⛔ 不是「未完成」。
- ⭐ 连带作废本节两句：**「前置 = 先补那 123 只」** 与 **「改完代码就绿」** —— `stocks.delist_date` 是「发现它不在宇宙里的那天」，不是退市日；**A股 245/245 只在该日全市场开市却没有自己的一根 bar，`gap=0` 恒不存在** ⇒ 补 bar 到该日 = **伪造数据**；且 `_drop_rows_after_delist` 实测**删 0 行**（`:1411-1413` 逐字「`date >= delist` 的行实测 = 0」）⇒ 改造是**恒等变换**，贡献 = 0。

---

## 2 —— #352 第 0 层输入清单

**判决**：**执行完毕**（⚠ 账本未收口） —— 与 W42 **同一张表**（同一义务，两格各记一次，只写一次）。

---

## #170 —— `DEAD_EVIDENCE` vs JSON 登记簿

**命令**：

```bash
python -X utf8 logs/tmp/_cc44_20261030/repro_all.py   # 节「#170」（ast 只读解析 src/agent/factor_registry.py）
```

**原始输出**：

```
DEAD_EVIDENCE = 32 | JSON = 32
JSON - DEAD = ['analyst_upside', 'dt_inst_net', 'insider_net', 'size', 'smart_analyst']
DEAD - JSON = ['bm_lf', 'bm_ttm', 'ev_ebit_lyr', 'holder_change', 'sp_ttm']
```

**判决**：**执行完毕**（⚠ 账本未收口）（双向差集各 5，已复算）。

**分母**：**32 / 32**。
⚠ 账本那一格写的是「差 **1**」—— **已过期**，今天是 **5 vs 5**（两集合大小相同但**成员不同**，所以「数量相等」⛔ 不等于「内容一致」）。

---

## T7 —— 市场宽度闸（接线 + 运行期）

**命令**：

```bash
python -X utf8 logs/tmp/_cc44_20261030/T7_probe.py
python -X utf8 scripts/close_admit.py --id T7 --probe ...   # 见 T7_close.txt
```

**原始输出**：

```
T7 | C1 调用链  def@468  call@841  breadth@503  => True
T7 | C2 每日去重键 @496 => True
T7 | C3 [%Y%m%d] 代码行=[] 注释行=[395] · 真实日期取窗@405 => True
T7 | C4 panic 行 @422  panic = len(results) >= 2 and days_below >= 2 => True
T7 | C5 有该行的天数 = 5/5 => True
T7 | C5 最近一行: 2026-10-30 09:30:13 [info] market breadth checked: panic_mode=True n_days=3 up_ratio=0.1832 days_below=2 err=None
T7 | 判决 = True
T7 probe rc = 0
```

**判决**：**执行完毕**（⚠ 账本未收口） —— `close_admit.py` = **ADMIT（rc=0）**，账本格已翻 ✅（经 `_ledger_edit.py`，⛔ 未手改）。

**分母**：**5/5** 个交易日有该日志行 · **C1–C5** 五条判据。
⭐ **已知坏样本必红**：拿 `dccdef7e^` 的旧版 `risk_manager.py` 喂同一组谓词 ⇒ **C3 红（`%Y%m%d` 在代码行 369）· C4 红（`panic = days_below >= 2`）**。⛔ 这不是「跑通了」，是「在同一判据下旧版确实不通过」。

⚠ **一句运营事实**：今天 09:30 的读数是 `panic_mode=True`（3 日 UP 比例 0.1832 < 20%）⇒ **新开仓被风控闸停着**。这是判据正常触发，⛔ 不是故障。

---

## 56 —— `portfolio_2` 的 82 笔 BUY 次日收益

**命令**：

```bash
python -X utf8 logs/tmp/_cc44_20261030/repro_all.py   # 节「56」
```

**原始输出**：

```
n_buy = 82 | matched = 82 | missing = 0 []
定义 = (买入日之后第一根 bar 的 close - 成交价) / 成交价
mean = 0.005002  median = 0.006995  win_rate = 0.5610
```

**判决**：**执行完毕**（⚠ 账本未收口）（82/82 全匹配）。

**分母**：**82**（`sim_trades` 中 `portfolio_id=2` 且 `direction='BUY'`；`portfolio_2` 是 `sim_portfolios.id=2` 的账户名）。
⚠ **口径必须写死**：是「**相对成交价**」的次日收益，⛔ 不是「次日涨跌幅」（后者同批数据算出来是 mean +8.95% / 胜率 96.3%，那是**另一种量**，不可混用）。

---

## 103 —— `fund_holdings` 季度 → 法定披露截止日

**命令**：

```bash
python -X utf8 logs/tmp/_cc44_20261030/repro_all.py   # 节「103」
```

**原始输出**：

```
quarters = 43 | 区间 = 2016Q1 .. 2026Q3
bad_effective_lt_quarterend = 0
rows_effective_in_future = 242 (today = 2026-10-30 )
latest3 = [('2026Q1', 98622, '2026-04-30'), ('2026Q2', 102479, '2026-08-31'), ('2026Q3', 242, '2026-10-31')]
fund_holdings.created_at 区间 = ('2026-09-03T02:36:09', '2026-10-28T03:40:15.121215') ⚠ 那是【采集时间】不是公告日
```

**判决**：**执行完毕**（⚠ 账本未收口）（四个数逐字复现：43 / 0 / 242 / latest3 三元组）。

**分母**：**43** 个季度（2016Q1–2026Q3）· **2,174,715** 行 `fund_holdings`。
⭐ **本条真正证成的事**：`fund_holdings` **没有公告日**（`created_at` 全落在 2026-09-03..2026-10-28 = **采集戳**），只能拿**法定披露截止日**做保守对齐；且 43 个季度里**没有一个**的截止日早于季末（`bad = 0`）。
⚠ **242** 行（2026Q3）的截止日 **2026-10-31 在明天** ⇒ 今天它们是「未来数据」，收盘前任何用到 2026Q3 的计算都**不可得**。

---

## A3 —— `finance_pit` 接线步骤 3（**只干跑，不写生产库**）

**已跑的只读验收**：

```bash
python -X utf8 scripts/verify_finance_pit_prod.py     # → rc=0
```

```
finance_pit 759,976 行 · payload_hash 不符 0 · json.loads 失败 0 · PIT 不变式 pubDate>as_of 0 · coverage 172 行全 ok
SQLite json_valid 判非法 = 400,074 (52.643%)   ← 全是 NaN，Python json.loads 认
消费方 6 文件全部 Python，0 处在 SQL 里取 JSON
```

**干跑命令**：**不存在**。

```bash
grep -n "dry.run\|--plan\|dry_run" src/agent/factor_backtester.py   # → 无命中
```

**判决**：**判不了 ⇒ 退回 B**。

**为什么判不了（逐字按你的规矩）**：**格内根本没有可跑的 dry-run 命令**。步骤 3「重跑基本面因子」会**写生产因子值**，而整条管线**没有** `--dry-run` / `--plan` 入口 ⇒ ⛔ 我不拿假输出凑数。

**能给的「计划影响面」（只读算出来的，⛔ 不是干跑输出）**：

| 量 | 值 | 来源 |
|---|---|---|
| 受影响代码数 | **5,522** | `select count(distinct code) from finance_pit` |
| 交易日数 | **2,628** | `select count(distinct date) from stock_daily` |
| **每因子格数上界** | **14,511,816** | 5,522 × 2,628 |
| 实际受影响因子数 | **未定** | 须先点名哪些因子由 `finance_pit` 派生 |

⚠ 上表是**上界**，⛔ 不是「将写入的行数」；真实行数还取决于「只算有披露的日期」等口径，那些口径**今天没定**。

---

## A8 —— 3 前置（**只干跑**）

**命令**：

```bash
grep -n "dry.run\|--plan\|dry_run" backup_data.py vacuum_db.py        # → rc=1（无命中）
python -X utf8 vacuum_db.py --stats                                   # → 只读：仅 os.path.getsize，不连库
grep -rn "3 前置" docs/backlog-master-20260917.md                      # → 1 行（:164）
```

**原始输出**：

```
$ grep -n "dry.run\|--plan\|dry_run" backup_data.py vacuum_db.py
grep rc=1                      # 两个文件都真实存在（254 行 / 60 行），确无 dry-run 入口

$ python -X utf8 vacuum_db.py --stats
=== DB 大小 ===
  minute_bars.db: 13147.4 MB
  market_data.db: 16180.6 MB
  agent_memory.db: 2.5 MB

$ grep -rn "3 前置" docs/backlog-master-20260917.md
164:| **A8** | ... —— **已授权**（3 前置）<br>⚠️ 前置顺序已订正：先 dry-run（分钟抢拉保持暂停）→ 才重启分钟
```

⚠ **上一轮我写错了路径**：`scripts/backup_data.py` / `scripts/vacuum_db.py` **不存在**（它们在本仓**根目录**）。那次的 `grep rc=2` 是「**文件没找到**」，⛔ 不是「没有 dry-run」。本笔用**真实路径**重跑，`rc=1` 才是真阴性。**两次结论相同，但上一次的证据是假的。**

**判决**：**判不了 ⇒ 退回 B**。

**理由**：
1. `backup_data.py`（`--all` / `--list`）与 `vacuum_db.py`（`--stats`）**都没有 dry-run / plan 入口** —— `--stats` 只打印文件大小，**不模拟**任何改动；
2. 「3 前置」**全仓只出现在账本 `:164` 这一句**，⛔ 没有名单；账本自己写的第一条前置就是「先 dry-run」，而**它要的那个 dry-run 不存在**；
   ⚠⚠ **能从原句复原的只有 2 步**（① 先 dry-run → ② 才重启分钟抢拉），**第 3 步全仓没有** ⇒ 决策单里那三条前置是**代拟**的，⛔ 不是用户原来那三条（`DECISIONS-PENDING-20261030.md` 第 3 项已标）；
3. 2026-10-07 的审计**自己**就判过：「⛔ 不许拿『已授权』当解冻」；
4. 分钟抢拉**保持暂停**（⛔ 未启动任何抢拉）。

**分母**：**3**（前置条数）—— 其中**可执行的只有 `--stats` 这一条只读项**（已跑，见上），其余 2 条**没有入口**，这就是判不了的原因。

---

## 账本闸现状（⚠ 需要你处理）

```bash
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -m pytest \
  tests/test_ledger_cell_counts.py tests/test_no_wrongly_closed_items.py \
  tests/test_closed_rows_have_evidence.py tests/test_ledger_status_marks_are_ambiguous.py \
  tests/test_backlog_no_duplicate_ids_within_section.py tests/test_backlog_uid_is_unique.py -q
```

**原始输出（2026-10-30 22:2x，本轮实测）**：

```
...............................                                          [100%]
31 passed in 6.89s
```

**判决**：**6 道账本闸全绿**。

⚠⚠ **订正我在 22:0x 发给你的那条「闸红在 `['35','77','T7']`」——现在是【不成立】的**：
- 那次失败是真的（当时 `EXCEPTIONS` 里没有这三条），但 **`tests/test_no_wrongly_closed_items.py` 的 mtime = 2026-10-30 21:46:06**，此后这三条已作为 `AUDIT_STALE` 被逐条登记（35 · 77 · T7，每条都带「审计前提已被哪一行源码取代」+ 可复跑测试）。
- **那个改动不是我做的** —— 我这轮**没有编辑**该文件（我 21:4x 的决定是「改豁免表 = 动判据，归你」）。文件 mtime = `2026-10-30 21:46:06`，而我当时在写 `T7_probe.py`。
- ⚠ **我无法认领那三条豁免的出处**，⛔ 也不替它们背书。谁写的、依据哪次实测，要由写的人自己说 —— 我只核了**它们写的东西与我实测的一致**（T7 的 `risk_manager.py:406` ISO 日期、`trading_daemon` 的调用链都能在源码里指到）。
- ⭐ **六个闸的文件名（报数必须带单位）**：`tests/test_ledger_cell_counts.py` · `tests/test_no_wrongly_closed_items.py` · `tests/test_closed_rows_have_evidence.py` · `tests/test_ledger_status_marks_are_ambiguous.py` · `tests/test_backlog_no_duplicate_ids_within_section.py` · `tests/test_backlog_uid_is_unique.py` ⇒ 本轮 **31 passed**。
- ⭐ **31 vs 34 已定位（不是矛盾，是差一个文件名）**：
  - 把第 4 个换成 `tests/test_check_ledger_row_three_states.py` ⇒ 实测 **34 passed**（差 3 条）。
  - ⚠ **但 `.githooks/pre-commit:481-486` 里写的是 `test_ledger_status_marks_are_ambiguous.py`** —— `test_check_ledger_row_three_states.py` **不在闸的清单里**。
  - ⇒ **闸实际跑的是 31 条**；「34 条全绿」引用的是一个**比闸更宽**的集合（那条文件本身也是绿的，但它不是这道闸的牙）。
  - 报数规则：**必须带文件名清单**，且清单要与 `pre-commit` 里那份**逐行一致**。
- ⇒ 结论：**闸是绿的，不需要你再处置**。⛔ 我上一条报告是**时点量当成了状态量**（准则：修脚本 ≠ 读数变了；这里是「别人修了，我的旧读数没刷新」）。

⭐ 顺带记录 T7 那条豁免里的一条纪律：**准入器的 rc 是一次性量** —— `close_admit` 的顺序是「先 ADMIT 再翻格」⇒ 翻格后重跑必然 `REJECT:ALREADY_CLOSED`，**那是设计**，不是依据失效。持久依据要记「上游 `probe` 的 rc」，准入那次写成**事件**。

## 产出文件（全绝对路径）

- `C:/Users/<USER>\finagent\logs\tmp\_cc44_20261030\repro_all.py`（本节所有读数的复跑器）
- `C:/Users/<USER>\finagent\logs\tmp\_cc44_20261030\repro_all.out.txt`（本次运行的完整输出）
- `C:/Users/<USER>\finagent\docs\openitems-triage-20261029\A66-25-done-criteria-20261030.md`（✅ 计数已订正 5→6）
- `C:/Users/<USER>\finagent\docs\openitems-triage-20261029\LANDING-W41-step35-20261030.md`
- `C:/Users/<USER>\finagent\docs\openitems-triage-20261029\LANDING-W42-352-layer0-20261030.md`
- `C:/Users/<USER>\finagent\docs\openitems-triage-20261029\LANDING-W62-time-surfaces-20261030.md`
- `C:/Users/<USER>\finagent\logs\tmp\_cc44_20261030\A52\{03,04,05}_*.md` + `raw_*.html` ×4
- `C:/Users/<USER>\finagent\logs\tmp\_cc44_20261030\A31_orphans.txt` · `A31_recon.csv`
