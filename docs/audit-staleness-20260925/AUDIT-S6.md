# AUDIT-S6 —— 未收口「脱节」审计（27 条）

> 账本读数基线 = commit `9db6ebb` · 账本文件 `docs/backlog-master-20260917.md`
> 全部 probe 为**本轮实跑**；库一律 `file:...?mode=ro`（uri=True 只读连接）。
> 判定只采信「我跑出来的」，不采信任何文档/报告的自述。

## 汇总   已审 27 / 分配 27   ·   stale 10 · ok 17 · unverifiable 0

| 类 | 条数 | id |
|---|---|---|
| D1 虚高（做完了格还开着） | 7 | U13 · U17 · 33 · 45 · 3 · 42 · 44（后三条为 D1+D3 混合） |
| D3 判据腐烂（数字/符号被实测推翻） | 6 | U6 · U14 · 3 · 42 · 44 · N6 |
| D2 格闭事实没闭 | **0** | 本片未发现反向样本 |
| D4 依赖反转 | 0 | — |
| D5 时效过期 | 2 | N5 · N6 |
| none（probe 过、未发现脱节） | 16 | — |

### §8 追加类（D6–D13）

| 类 | 条数 | id |
|---|---|---|
| **D6 落后（做法/路线已被绕过或取代，条目没更新）** | **9** | U2 · U6 · U17 · 3 · 33 · 42 · 44 · 45 · N6 |
| **D7 条目间矛盾** | **4** | U6 · U7 · U14 · U17（详见下节，每条都已报**两个出处**） |
| **D8 与设计冲突** | **1** | 33 |
| **D9 逻辑矛盾（判据自败）** | **8** | U6 · U8 · U17 · 33 · 42 · 44 · 45 · N6 |
| **D10 外部世界漂移** | **2** | U16（强）· 3（弱） |
| **D11 与代码现状矛盾（行为版）** | **6** | N5 · 42 · 44 · 45 · N6 · #170（弱） |
| **D12 无判据 ⇒ 永不可闭** | **4** | **U6 · U17 · O3 · N6**（3 强 + U17 弱，详见下节） |
| **D13 对象已消失** | **0** | ⛔ **本片 0 条** —— 见下「D13 专项」 |

⚠ **D6 的判据我按原文严格执行**：它明文含「**而条目没更新**」。⇒ `U4` 虽然路线也被 push2his 取代，但它**已于 09-24 逐字订正口径** ⇒ 我判 **D6 不中**（不为了凑数把它算进去）。同理 `#199` 条目内部已补记 ⇒ 也不记 D6。

⚠ 本片是**杂项回收堆**，D1 高发判断**成立**：**7 条**已被后来的工作顺手做掉（U13 · U17 · 33 · 45 · 3 · 42 · 44）。
⚠ 但**只有 1 条够格 close** —— 除 `U13` 外，其余 6 条都还剩「未部署/未接线/未重跑的另一半」。

## 建议 close 的（逐条）

### `U13` · factor_generator 未登记 TASK_TIERS
- **状态格原文**：`🟡 待办：加断言（那条断言今天会红）—— factor_generator 未登记 TASK_TIERS ⇒ 落 DEFAULT；9 个登记的 task 从没被 route_model 查过`
- **我跑的命令**：`grep -n "factor_generator" src/agent/llm_router.py` · `sed -n '1,30p' tests/test_llm_router_registry.py` · `python -X utf8 -m pytest tests/test_llm_router_registry.py -q`
- **输出**：`llm_router.py:59-64` 逐字「⚠ 2026-09-24 补登（总账 U13 的上界一半）」⇒ `"factor_generator": {"tier":"T2","provider":"deepseek"}` 已在表内。测试存在且是**双向守卫**（上界=每个 `route_model` 字面量必须登记；下界=`TASK_TIERS` 死条目），用 AST 不用 grep。**实跑 = `4 passed in 5.20s`**
- **出处**：`src/agent/llm_router.py:59-64` · `tests/test_llm_router_registry.py:1-30,78-92` · 本轮 pytest 运行
- **已逐条过 K1–K14**：K1 不中（已部署）· K2 不中（无待点名动作）· K4 不中（无定时器）· K5 不中（上下两个半边被同一个双向测试覆盖，非半修）· K6 不中 · K7/K8/K9/K10/K11/K12/K13/K14 均不中 ⇒ **可 close**

## 建议 update_cell 的（格与事实不符，但**不许闭**）

| id | 状态格原文（摘） | 格该改成什么 | 拦它的 K |
|---|---|---|---|
| **U6** | `🟠 待裁…20 道闸门里 10+ 从未触发` | 「**22** 道闸门里 **13** 道从未触发（2026-09-25 复量：代码内 `_log_gate_rejection` gate 字面量去重=22；`gate_rejections` 非零 gate=9）」 | K2 待裁 |
| **U14** | `🟡 待裁…「情感仍是 62.9% 中性」` | 「中性 **65.2%**（75/115，2026-09-25 复量；原 62.9% 的样本已从 37 涨到 115）· 实质结论「多数公告中性」不变」 | K2 待裁 |
| **U17** | `🟡 待裁 —— limit_board_ladder 的消费者（a/b/c）` | 「消费者**已存在 4 处**：`scheduler.py:82`(调度) · `web_server.py:2030-2052`(采集+A16 产出声明) · `freshness_sentinel.py:135`(新鲜度哨兵) · `post_deploy_verify.py:237`(部署验证)。⚠ 格的 a/b/c 具体所指未能从格内确定」 | 「a/b/c 所指未定」+ K2 |
| **3** | `⬜ 未做（.env 无 IWENCAI_API_KEY ⇒ 选股路径不可用；**资讯路径未接线**）` | 「**资讯路径已接线**（`tools/registry.py:131` 注册 `search_iwencai` 且已进 `orchestrator.py:1107/:1125` 的 LLM 工具表）；选股路径代码已实现且已注册（`registry.py:138`），其不可用**机制已从「恰好缺 key 的巧合」升级为显式默认拒绝闸门 `AI_SELECT_ENABLED=False`**（09-23 加）。真残项 = .env 无 `IWENCAI_API_KEY`（⚠ 有命名不一致的 `HITHINK_FINANCE_API_KEY`，`docs/data-source-map.md:181` 已记）+ 闸门未开」 | K1 未部署 + K2 |
| **33** | `开 —— NARROW verdict 无映射进 factor_registry.state` | 「映射**已建**：`factor_registry.py:357-361` `VERDICT_TO_STATE` + `:373 record_verdict`。但**零对象**（`NARROW_OBJECTS_OBSERVED=0`）且 **src/ 内零生产调用方**（唯一消费者 = `tests/test_factor_registry_verdict.py:49-99`；`factor_backtester` 未回写）」 | **K11 零对象** + K5 半修 |
| **42** | `开 —— valuation 回补（stock_daily 的 pe_ttm/pb/total_mv/circ_mv 全 NULL）` | 「判据**指错了表**。`stock_daily` 四列确为 100% NULL（11,608,889/11,608,889），但**估值数据已在库**：`valuation_baostock_hist` **11,270,883 行 / 2016-01-04→2026-09-23**（含 pe_ttm/pb/ps_ttm/pcf_ncf，取值非空）＋ `daily_basic_monthly` **477,306 行 / 2018-01→2026-08**（含 total_mv/circ_mv）。两者均已被消费（`data_version.py:41` / `allocation_engine.py:59` / `dividend_lowvol_selector.py:115`）⇒ 先定「是否要求 stock_daily 也回填」再谈闭」 | **K9 判据腐烂**（判据改对前不算闭） |
| **44** | `开 —— ETF 日线回补后用真 ETF 重跑网格/情绪反转` | 「**前半已完成**：ETF 日线实测覆盖 **2016-01-04→2026-09-24 / 1253 码**（pre-2026 有 475,757 行）⇒ ⛔ `grid_backtester.py:18` 的注释「只有 2026-01-05 起(约 8 个月)」「未回补 ETF(51/15)」**已腐烂、需同改**。**后半未见产物**：未找到「用真 ETF 重跑网格/情绪反转」的产物 ⇒ 只保留这半」 | K1 未做的那半 + K9 |
| **45** | `开 —— PEAD 补 ann_date 后重测` | 「**前提已完成**：`ann_date` 的等价物是 `fundamental_indicators.pub_date` —— 非空 **179,330/211,842**，区间 **2016-04-08→2026-08-31**，逐代码各异（600519：2025-12-31→2026-04-17）⇒ 是真实披露日；且 `factor_backtester.py:529-554` **已优先消费 pub_date**（+1 日作 avail_date，无值才回退法定截止）。**真残项 = PEAD 重测本身**（全仓 PEAD 产物只有仓根 `diag_pead.py`（Sep 3），无重测产物）」 | K1 未做的那半 |
| **N6** | `⏳ backlog（不盲改 597 处）—— or 0 家族全仓 597 处` | 「原 597 **本轮复现不出**（六种口径：全仓出现 496 / 行数 426 / src 319 / src+scripts+tests 399 / `or 0.0` 45 / 含 .venv 496）。⚠ **无法区分「变了」与「原口径不同」** —— 原口径未落盘 ⇒ 只写实测值+口径，不宣称减少。其余半边（pipeline.py 触发过 / 消费者已兜住）本轮未复量」 | K9 判据腐烂 + K8 自声明跟踪 |

## 建议 split / 立项的

- **`3`（问财）**：实质含两件独立事 ——（i）**资讯路径**（已接线，无需动作）（ii）**选股路径**（代码齐备，卡在 `.env` 无 key + 显式闸门未开）。建议拆成两条，避免「一条开着代表两件不同状态的事」。
- **`42`（valuation）**：含两件 ——（i）`stock_daily` 四列回填（**未做**）（ii）独立估值表回补（**已做**）。原有判据把两者混为一谈，建议拆分并各自立判据。
- **`44`（ETF）**：含两件 ——（i）ETF 日线回补（**已完成**）（ii）用真 ETF 重跑网格/情绪反转（**未做**）。

## ⛔ 反向样本：格写闭而事实没闭的（D2）

**本片 0 条。** 本片 27 条**没有一条**状态格是闭标记 —— 格首标记分别是 `🔴/🟡/🟠/🚧/⬜/开/修/P2/未/⏳`，与「未收口」这个总判定**不矛盾**。
⚠ 按作业单 §2 的 D2 判据我逐条核过（尤其 `开` 与 `未` 这种自然语言开头的格）：**未发现「格闭而产出物不存在/已回退」的条目**。

## §8 · D13 专项（**0 条**）—— 逐个对象实测「还在不在」

> 本片是「孤儿待办回收堆」，D13 是本片最该高发的一类。我**没有靠推理**，逐个对象实测：

| 对象 | 类型 | 实测 |
|---|---|---|
| `docs/data-source-map.md` · `docs/capability-map.md` | 落点文档 | 在 |
| `docs/apocdata-wiring-plan-20260922.md` · `docs/data-source-schedule-audit-20260922.md` | 落点文档 | 在 |
| `docs/factor-environment-map.json` / `.md` | 产物 | 在（mtime 09-11） |
| `scripts/check_pending.py` · `scripts/verify_money_flow_scaling.py` | 脚本 | 在 |
| `collect_etf_premium.py` · `evening_collect.bat` · `concept_board_daily.bat` · `auto_run.bat` · `watchdog.bat` · `watchdog_hidden.vbs` | 仓根脚本 | 在 |
| `src/agent/factor_env_map.py` · `factor_registry.py` · `factor_resurrection_registry.py` · `factor_graveyard.py` · `risk_manager.py` · `memory.py` · `announcement_parser.py` · `llm_router.py` · `grid_backtester.py` · `tools/iwencai_query.py` · `sources/iwencai_client.py` · `data/pipeline.py` · `data/money_flow.py` · `analysis/regime.py` | 源文件 | 在 |
| `config/risk/default.yaml` · `.env` · `diag_pead.py`（仓根） | 文件 | 在 |
| 表：`limit_board_ladder` · `macro_data` · `gate_rejections` · `apocdata_announcements` · `etf_premium_daily` · `factor_registry` · `index_daily` · `sim_trades` · `money_flow_daily` · `stock_daily` · `valuation_baostock_hist` · `daily_basic_monthly` · `fundamental_indicators` · `agent_memories` | 库对象 | **全部为 True** |
| 列/字段：`stock_daily.pe_ttm/pb/total_mv/circ_mv` · `apocdata_announcements.summary/importance/sentiment_ai` · `fundamental_indicators.pub_date` · `valuation_baostock_hist.pe_ttm/pb/ps_ttm/pcf_ncf` | 字段 | 在（值可为 NULL，但**列存在**） |
| 符号：`RiskManager.check_trade` · `decay_importance` · `get_flow_by_codes` · `TASK_TIERS` · `VERDICT_TO_STATE` · `record_verdict` · `FACTOR_GRAVEYARD_RECORD_ONLY` · `_acquire_lock` | 符号 | 在 |
| 计划任务：`\FinAgent_PreMarket` · `\FinAgent_PostMarket` · `\FinAgent_NightLearn` · `\FinAgent_ConceptBoard` · `\FinAgent_Watchdog` | 系统对象 | 在（前三个 Disabled，未消失） |

**⇒ D13 = 0 条。** 本片 27 条**没有一条**指向已被删/改名/搬家的对象。
⚠ 唯一「换地方」的不是消失，而是**同一份数据的另一个容器**：`42` 的估值数据在 `valuation_baostock_hist`（不是 `stock_daily` 四列）—— 那是 **D1/D9（判据指错通路）**，⛔ **不是 D13**（D13 要求「曾经存在、已消失」；这里从来就没有写进 `stock_daily` 过）。

## §8 · D12 单独统计（**4 条**：U6 · U17 · O3 · N6）

> 用户点名「遗留过久」的**结构性根因**：条目**没有任何可验证的「做完判据」** ⇒ 谁也没法关它。

| id | 为什么是 D12（格内逐字） | 强度 |
|---|---|---|
| **N6** | 「⏳ backlog（**不盲改 597 处**）」—— 显式声明**不做任何动作**，且与「消费者已各自兜住」并列 ⇒ 判据 = 「什么都不做」 | **强** |
| **U6** | 「🟠 待裁（**只是定性，不必动**）」—— 逐字「不必动」⇒ 无动作可验 | **强** |
| **O3** | 「非缺陷…但**建议清理或加注释**」—— 二选一、且连对象都是「非缺陷」⇒ 无单一可验判据 | 中 |
| **U17** | 总账格里**只有「（a/b/c）」这个悬空引用**、无正文判据（正文在 `docs/decisions-pending-20260922.md:52`）⇒ **单看总账无法关**；且选项 (b)「明确标为原料层」**不做任何事也能满足** | 弱 |

⚠ 与 K 的关系：这 4 条**同时**是 K1/K2（有活没做/待裁），所以 D12 不是「该关」的理由 —— 它解释的是**为什么它们会躺在未收口里最久**。⇒ 建议**先补判据**（把「做完长什么样」写进格），而不是先关。

## §8 · D7 逐条：同一对象被 ≥2 条断言成不相容状态（**必须两条都报**）

| # | 对象 | 断言 A | 断言 B | 性质 |
|---|---|---|---|---|
| 1 | **U17** | `docs/decision-sheet-20260924.md:141` 逐字「⚠ 三选项内容**在原文里没写** ⇒ 待我补」 | `docs/decisions-pending-20260922.md:52` **写了** a/b/c 三项 | **A 被 B 直接否证** |
| 2 | **U17** | 同上 `:52` 验证列 = **✅** | `docs/decision-sheet-20260924.md:177` 逐字「⚠ **未定案**」+ 总账 `:1561` 「🟡 待裁」 | 已结 vs 未结 |
| 3 | **U6** | `docs/decisions-pending-20260922.md:50` 验证列 = **✅**（推荐「改口径即可」）+ `decision-sheet-20260924.md:143`「我推荐：**U6 直接关**」 | 总账 `:1564` 「🟠 **待裁**（只是定性，不必动）」 | 已结 vs 未结 |
| 4 | **U7** | `docs/decision-sheet-20260924.md:138` 逐字「⚠ 需要**先量**…⇒ **未核**」 | 总账 `:1565` 直接断言「**结构性为空**」 | 未核 vs 已断 |
| 5 | **U14** | `docs/decisions-pending-20260922.md:51` 验证列 = **✅** | `decision-sheet-20260924.md:175`「⚠ **未定案**」+ 总账 `:1566`「🟡 待裁」 | 已结 vs 未结 |

⚠ **一个成形的机制**：`docs/decisions-pending-20260922.md` 把 U5/U6/U14/U17 **全判 ✅**，而**两天后**的 `docs/decision-sheet-20260924.md` 说其中三条「**未定案/原文没写**」 ⇒ **两份决策文档各说各话，谁也没去读对方**。这正是用户说的「矛盾冲突 / 逻辑矛盾」。
⚠ 另记一条**不是 D7** 但同族：`#4` 与 `#29` 是**同一对象（macro_data）的重复登记**，两者断言**相容**（都说未消费）⇒ 按 D7 的判据（要求「不相容」）**不命中**，只建议合并非新增。

## §8 · D8（1 条）· D9（8 条）· D11（6 条）

**D8 与设计冲突 —— `33`**（最重的一条）
> 条目要「把 NARROW 映射/接线进 `factor_registry.state`」，而 `src/agent/factor_registry.py:346-350` **自己逐字声明**：
> 「NARROW → observing 自动。窄而真是**观察层**(record-only, **未接线**), **既不埋掉也不接线**」
> ⇒ 条目的方向与**模块自己的 docstring 已裁决的设计相反**（准则 19：**先读它自己声明的规矩，再下断言**）。

**D9 逻辑矛盾（判据自败）—— `U6 · U8 · U17 · 33 · 42 · 44 · 45 · N6`**
- **D9-① 可被空满足（零对象也通过）**：`33`（`NARROW_OBJECTS_OBSERVED=0`，映射「工作」得毫无内容）· `U17`（选项 (b)「明确标为原料层」= 不做任何事也满足）
- **D9-④ 「零命中」当「不存在」而没换通路**：`42`（只走 `stock_daily` 一条通路判「valuation 未回补」，实际数据在另两张表）· `44`（只读**代码注释**判「未回补 ETF」，没去库里数）· `45`（只按字段名 `ann_date` 找，**没换词**找等价列 `pub_date`）· `U6`（「从未触发」只走 `gate_rejections` 一条通路）· `N6`（597 的原口径未落盘）· `U8`（弱：「2/37」是一次性 stdout，**无落盘、不可再造**）

**D11 与代码现状矛盾（行为版）—— `N5 · 42 · 44 · 45 · N6`（+`#170` 弱）**
- `N5`：`factor_env_map.py:7/:17` 自称「**32 因子**」，而 `:121/:412` 迭代 `list(fl.FACTORS)`、`:486` 打印 `len(fl.FACTORS)` —— 现在 **44** ⇒ 行为 44、文档 32
- `44`：`grid_backtester.py:18` 断言 ETF 日线「只有 2026-01-05 起」「未回补 ETF」—— 实际 2016-01-04 起
- `45`：`diag_pead.py:9-13` 断言 `fundamental_indicators`「无 ann_date」—— 实际有 `pub_date` 且已被消费
- `42`：条目断言 `stock_daily` 该有估值 —— 该表的写入路径从不写这四列
- `N6`：条目断言「全仓 597 处」—— 现测 496/319
- `#170`（弱）：JSON 的 `_note` 自称「32 原子因子**全覆盖**种子」，实际覆盖 32/44 —— 是**工件自称**而非代码行为，故降级

## §8 · D10 外部查证记录（本轮**实际做了**，不再是「无需外部」）

> 上一版我判「本片无需外部」—— **那个判断被 §8 推翻了一半**。数据源类条目必须查，我改了做法并实际做了：

| 查什么 | 怎么查（可复核） | 结论 | 来源类别 |
|---|---|---|---|
| `U16`/N12 的「IOPV+折价率**唯一来源**」 | `python -X utf8 -c` 读**本机已安装**的 akshare 包：`inspect.getsource(ak.fund_etf_spot_em)` + 全包 host 正则计数 + `pip index versions akshare` | 接口**仍在**且仍产出 `IOPV实时估值`/`基金折价率`；**但 URL 已改为 `push2delay.eastmoney.com`**，且全包 **唯一**用该 host 的函数就是它（push2=28 / push2his=32 / **push2delay=1**）。本机 akshare **1.18.79** vs 上游 **1.18.97** ⇒ **落后 18 个补丁版** ⇒ 条目第 1 层的「实时 IOPV」语义**在世界里已漂** | **开源库本体（本地安装版本源码）+ 包索引** |
| `3` 问财资讯路径 | 读 `src/data/sources/iwencai_client.py:1-16` 的自述（借鉴对象 = go-stock） | 逐字「资讯搜索(gateway search, **无需 API key**)」/「AI 选股(query2data openapi, 需 API key)」⇒ 条目没算上这条**免 key 通路** | **开源仓库的代码自述 + 借鉴项目 go-stock** |
| `42` 估值链路 | `import baostock` 探 `query_history_k_data_plus` / `query_stock_basic` | 均在（baostock 00.9.30）⇒ **无**外部断供证据 | 开源库本体 |
| `44` ETF 链路 | `import akshare` 探 host 分布 | `fund_etf_hist_sina` 一类仍可走（`hq.sinajs` 9 处、`push2his` 32 处）⇒ **无**外部断供证据 | 开源库本体 |

⛔ **一处我「故意不查」并说明理由**：**没有**真的去调东财 ETF 端点做连通性测试 —— 总账 N12 已记录「东财在拒这个 IP，不是偶发」，再打**会延长封禁**。⇒ 该半句标 **未核**，⛔ 不当结论。
⚠ **工具限制如实记**：本轮 wigolo 搜索的引擎池 `degraded: true / pool_collapsed`，仅 bing 健康，且中文长尾查询（`push2delay akshare`）返回**完全无关**的结果（出现了 Britannica 的 seppuku 条目）⇒ 我**没有**用搜索结果当证据，改用「读本机库源码」这条**更硬的通路**。

## 本片**明确未核**的（⛔ 不许当结论读，已同步进 JSON）

1. `U4` 的「**盘中**会话内 `get_flow_by_codes` 是否活」—— 未跑（脚本会写 `_out.txt`，越出只读边界）
2. `N6` 的「`pipeline.py` 触发过 `pre_close<=0` 760/205/328 行」—— 未复量
3. `U16` 的「东财端点是否仍拒本机 IP」+「`push2delay` 返回的值是否真的延迟」—— **故意不测**（避免延长封禁）
4. `42/44/45` 的「重跑产物」—— 我在仓内**未找到**，但「未找到」≠「不存在」（未做全盘 mtime 扫描）
5. `32` 的 `decay_importance` 消费面 —— 我走的是**文本通路**（grep）；`getattr` 动态派发不在覆盖面内（本仓未用该模式，但这是判据的诚实边界）
6. `O4` 的「无返回码守卫」—— 同上，文本通路结论

## 覆盖自查   分配条数 = 27 = 已读 = 27 = 已判 = 27  ✓

- 已读：`AUDIT-IN-S6.json` 全 27 条 + 账本 9 个节的原始格（`📌 2026-09-22 深夜` L1538 · `📄 孤儿待办回收` L1605 · `未接线项` L1935/L2220 · `21.2` L2920 · `21.3` L2930 · `数据/回补` L1975/L2248 · `环境` L2276 · `O. 其他` L1964 · `09-19 新发现的缺陷` L396）
- 已判：27 条全部落 `AUDIT-S6.json`（`verdict` / `class` / `k_rules` / `action` / `why` / `evidence` 六字段齐）

### 本轮实际跑过的手段（可复核）
- 只读 SQL（`market_data.db` / `agent_memory.db`，均 `mode=ro`）：`money_flow_daily` · `etf_premium_daily` · `macro_data` · `stock_daily`(+按日/按前缀) · `valuation_baostock_hist` · `daily_basic_monthly` · `fundamental_indicators` · `apocdata_announcements` · `gate_rejections` · `agent_memories`
- 只读文件/代码：`grep`/`sed`/`python -c ast` 于 `src/**`、`scripts/**`、`tests/**`、仓根 `*.py/*.bat`
- 系统层只读：`schtasks /query` · `wmic process` · `gh auth status`
- 实跑：`python -X utf8 -m pytest tests/test_llm_router_registry.py -q` = 4 passed

### ⚠ 明确未核的项 —— 见上面「## 本片**明确未核**的」一节（6 条，含 2 条「文本通路的诚实边界」）

### 仪器陷阱命中记录（作业单 §6）
- **§6.3 编号空间**：本片 `closed:3`（尾部留底表，属 `SEC22`）与我的 `3`（`📄 孤儿待办回收` 节）**同号不同节** —— 我按原样拼写精确匹配，未归一化，未误判为已闭。
- **§6.4 半句截断**：`42`/`44`/`45` 三条正是「格说的那一半对、另外半句已变」的形态 —— 三条都读到底才判出「半完成」。
- **§6.2 `desc` 字段**：本片直接用派单 JSON 的 `desc`/`status`，未踩 `text` 坑。

### ⚠ §8 复议时我**推翻了自己上一版的一个判断**
第一版我写「**本片无需外部**，因为无一条判据依赖外部源」。§8 追加后我接受了同一句的反面：`U16` 的**第 1 层结论**（「IOPV/折价率的**唯一**来源」）本身就是一条**关于世界**的断言 ⇒ 它必须查。
实测也确实查出了漂移（`push2delay` + 落后 18 版）。**⇒ 教训：把「无需外部」当成默认值，正是「这个检查在什么输入下会不成立」答不出来的那种判据（准则 06）。**

---

# §8 第二遍（应队长 14:1x 要求）

## 0. ⚠ 先纠一个**队长的前提**（我没有照办，理由在下面）

队长说：「6 片 154 条里 D3 命中 33 条，而 **D6–D13 全部 0 条**」+「我判断你写结论时**还没拿到作业单 §8**」。

**实测：这条前提不成立，但它是可解释的 —— 不是我做早了，也不是我做晚了，是【快照比我的编辑早 2 分钟】。**

| 项 | 值 |
|---|---|
| tracked 快照 `docs/audit-staleness-20260925/AUDIT-S6.json` | **32,264 B · mtime 14:07** ⇒ 这一份**没有** §8 分类 |
| 我的工作副本 `logs/tmp_handoff/AUDIT-S6.json` | **43,310 B · mtime 14:09** ⇒ 这一份**有** D6–D13 |
| §8 追加时间 | 14:02:49（队长说的） ⇒ 我**收到了**，并在 14:09 就做完了 |

⇒ 队长量到的「D6–D13 全 0」是**快照时点（14:07）的读数**，我的 §8 编辑落在 **14:09**。
⚠ 这不是我片独有的：见下「跨片复核」。

## 1. ⭐ 跨片复核（队长授权我复核判据本身 ⇒ 这条最该看）

我**顺手量了全部 6 片的 tracked 快照 vs 工作副本**（只读，⛔ 未改任何别人的文件）：

| 片 | tracked 快照 (`docs/audit-staleness-20260925/`, 全为 14:07) | 工作副本 `logs/tmp_handoff/` |
|---|---|---|
| S2 | n=19 · **D6–D13 = 0** | n=19 · **0** · mtime 14:07:27 |
| S4 | n=23 · **D6–D13 = 0** | n=23 · **49** · mtime **14:11:02** |
| S5 | n=29 · **D6–D13 = 0** | n=29 · **0** · mtime 14:06:35 |
| **S6（我）** | n=27 · **D6–D13 = 0** | n=27 · **34** · mtime **14:09:54** |
| S7 | n=36 · **D6–D13 = 0** | n=36 · **50** · mtime **14:10:29** |
| S8 | n=20 · **D6–D13 = 0** | n=20 · **0** · mtime 14:07:23 |

**⇒ 结论（可直接用）**：`D6–D13 = 0` 是一个**快照时点伪影**，不是 6 片的真实产出。
- **S4 / S6 / S7 三片的 §8 结果已经躺在 `logs/tmp_handoff/` 里**（合计 **133 次** D6–D13 命中），**只是从没被拷进 tracked 目录** ⇒ 队长的合账机读的是**旧的**那三份。
- **S1 / S2 / S3 / S5 / S8** 的工作副本 mtime 均 **≤ 14:09** 且 D6–D13 = 0 ⇒ 这 5 片**可能真的还没做**（⛔ 我判不了是「没做」还是「做了但不适用」—— 那要读它们的 probe，⛔ 我不越权替它们下判断）。

⚠ **这正是本项目记过的那类病，只是方向反了**：上一版是「**看着已交付、实则不在库里**」（`logs/tmp_handoff/` 被 gitignore）；这一版是「**在库里的是旧快照、新产出没回写**」。
⭐ **⇒ 给队长的判据**：**别用一次快照当合账输入** —— 要么按 mtime 逐片重取，要么把 §8 结果**先落 tracked 再合**。⛔ 否则「D6–D13 = 0」这个结论会**看起来像实测**（准则 16：代理量当锚点会双向错）。

## 2. ⛔⛔ 编号空间撞车 —— 队长让我标注的 `N6` **不是我的那条**（我没照办）

队长原话：「`N6`（你说复现不出「全仓 597 处」）⚠ **那条本轮已被我按 G7 建议 close 过** ⇒ 你这发现是对**已闭条目**的 D3，请明确标注这一点。」

**实测：账本里有【两个不同对象】共用 id `N6`**（同一份文件内）：

| # | 位置 | 节 | 内容 | 状态 |
|---|---|---|---|---|
| ① | `docs/backlog-master-20260917.md:406` | `09-19 新发现的缺陷` | **`or 0` 家族全仓 597 处**（pre_close<=0 760/205/328） | `⏳ backlog（不盲改 597 处）` —— **我的条目** |
| ② | `docs/backlog-master-20260917.md:3340` | `二十八、09-20 傍晚` § `C. ⏳ 新待办` | **`longrun_sentinel` 的输出从未到达过人**（SessionStart hook timeout=20s） | **已闭**（`closed:N6` ×2） |

**判据（不是猜）**：留底表两条 `closed:N6` 的 **section 列**分别是 **`SEC56`** 与 **`C. ⏳ 新待办`** —— 两条**都指 ②**（longrun_sentinel）。
而 `grep -n "closed:N6" ... | grep -i "or 0\|09-19"` = **零命中** ⇒ **①（我的条目）从无闭记录，仍开着**。

**⇒ 我的处置（⛔ 没有照办）**：按准则 11（这是要写进账本的断言，不是格式问题）+ 准则 02（转述必须复算），我**拒绝**给 ① 贴「已闭条目」的标注 —— 那会是一条**假标注**，并会顺着合账流进账本。改为**登记这个撞车**（已写入 `AUDIT-S6.json` 的 `N6.why`）。
⚠ 旁证：账本 `:4493` 的 `W31⑤` 也把「`N6` 的『`or 0` 597 处』」当**同一条**在谈，并记「复算不到（分片量 **420**）」⇒ **连队长自己也被这个撞车串过味**。
⭐ **⇒ 给队长的判据**（与本项目既有记忆 `work-style-id-space-collision` 同族）：**按编号做自动动作（close / 贴标注 / 改状态）之前，先确认「这个编号在命名空间里唯一吗」**；`N6` 在这份账本里**不唯一**。⛔ 这与「归一化编号」是同一类错的**两个方向**。

## 3. 队长点名的三条，我逐条复核了判据本身

| 队长点名 | 我的复核结论 | 依据 |
|---|---|---|
| 「特别复核你已报的 **`44`**（D6 候选）」 | **D6 命中，维持** —— §8 判据逐字是「做法/路线已被**绕过或取代**（**而条目没更新**）」。`44` 的「ETF 日线回补」这半**已被后来的回补工作做完**（实测 2016-01-04→2026-09-24 / 1253 码 / pre-2026 475,757 行），而条目与 `grid_backtester.py:18` 的注释**都还写着「只有 2026-01-05 起」「未回补 ETF」** ⇒ 两条都满足 | 本轮只读 SQL（ETF 按前缀分层计数）· `src/agent/grid_backtester.py:18` 逐字 |
| 「特别复核你已报的 **`45`**（D6 候选）」 | **D6 命中，维持** —— 「补 ann_date」这半**已被后来的工作做完**（`fundamental_indicators.pub_date` 非空 179,330/211,842、2016-04-08→2026-08-31、且 `factor_backtester.py:529-554` **已接线消费**），而条目与 `diag_pead.py:9-13` **都还写着「无 ann_date(公告日)」** ⇒ 两条都没更新 | 本轮只读 SQL（pub_date 非空率 + 范围 + 逐代码各异）· `diag_pead.py:9-13` 逐字 |
| 「**`N6`**（597 复现不出）⇒ 对**已闭条目**的 D3」 | **⛔ 不适用 —— 指错了对象**（见上 §2）。①（我的 `or 0` 条目）**从未被闭**，故「对已闭条目的 D3」这个定性**不成立**。D3 本身**维持**（597 复现不出，六口径全不命中） | 留底表两条 `closed:N6` 的 section 列 + 反向 grep 零命中 |

## 4. 本遍**未改任何已有结论**，只动了 `class` / `why`

- `class` 变化：**仅 `N6.why` 增写段**（`class` 数组本身**未增删**，仍是 `D3·D5·D6·D9·D11·D12`）。
- 变化前/后：`verdict` stale 10 · ok 17；`action` close 1 · update_cell 9 · keep 17 —— **均未变**。
- ⛔ **我没有为凑分类硬填**：D2/D4 我**仍然报 0**，理由已在正文写明（`N6` 的关闭是**决定**不是「声称已修」⇒ 不构成 §2 的 D2「格说闭了事实没闭」；我宁可漏一类，也不做假标注）。
- ⚠ 一处**我判不了、如实写 `unverifiable` 而非 `ok`**：上面跨片复核里 `S1/S2/S3/S5/S8` 为何 D6–D13 = 0 —— **我判不了**（可能是「没做」，也可能是「做了但不适用」），⛔ 我**不替它们下判断**，只报它们工作副本的 mtime 与计数。

## 5. 覆盖自查（第二遍）

- 复核条数：队长点名 **3 条**（`44` / `45` / `N6`）**逐条复核完毕**；另**主动扩量**了 6 片的跨片对照（只读）。
- 只读边界：✅ 未跑任何写操作；⛔ 未改 `docs/audit-staleness-20260925/`（别人的产物）、未改账本、未改 `src/**`。
- 本遍只动了我自己的两个文件（`logs/tmp_handoff/AUDIT-S6.json` 的 `class`/`why`、本 `.md` 追加本节）。

