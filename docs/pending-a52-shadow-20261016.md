# A52 影子清单 —— 「补 `IWENCAI_API_KEY` 之后会发生什么」

> **为什么要这份东西**：`docs/PENDING_TRADING.md`「补一条（DeepSeek ②）」逐字要求 ——
> 「凡是**让一个静默失败开始工作**的改动 ⇒ **归必须上报**；动手前必须先产出**影子清单**
> （原本不会发生、修复后会发生 的调用清单：次数 / 参数 / 账户 / 触发条件）⇒ ⭐ **未见影子清单，不准真开**」。
> ⇒ 本件就是那份清单。⛔ **本件不补 key、不改代码、不改任何开关、不写生产库。**

- **as-of**：`2026-10-16T22:12:51`（本机 `date`，同一命令内读出）
- **"修复"指**：在 `.env` 里补一个 `IWENCAI_API_KEY`（付费采购 ⇒ 归用户）
- **本件与 `A52` 的关系**：`A52` 的其余步骤（Step 1 事实核查闸、Step 3 双账户审计、L0 评估集）**均已落地**；
  卡着的两件 = **① 采购 key（归用户）· ② 本清单（前置件）**。

---

## §0 现在的实际值（⚠ 时点量）

| 量 | 实测 | 可复跑判据 |
|---|---|---|
| `AI_SELECT_ENABLED` | `True` | `grep -n "^AI_SELECT_ENABLED" src/agent/orchestrator.py` ⇒ `88:AI_SELECT_ENABLED = True` |
| `IWENCAI_API_KEY` 在 `.env` | **不存在** | `orchestrator.py:81` 那行（逐字抄自源文件）|
| ⇒ 净效果 | **零变化** | `src/data/sources/iwencai_client.py:105-106` 无 key ⇒ `logger.warning` + 返回空 ⇒ `_stage_ai_select` ⇒ `[]` ⇒ `signals + []` |

⚠⚠ **两把开关是独立的**：`AI_SELECT_ENABLED = True` 只是**第一把**（已成）。
⇒ ⭐ 判「它到底动没动」⛔ **别读那个常量** —— 读第二把（key 在不在）。

---

## §1 触发条件（**AND** —— 五条同时为真才发生一次调用）

代码锚：`src/agent/orchestrator.py:1412-1416`（逐字）

| # | 条件 | 代码锚 | 当前 |
|---|---|---|---|
| ① | `AI_SELECT_ENABLED` | `:88` | ✅ `True` |
| ② | `regime in ("STRONG_BULL", "STRONG_BEAR")` | `:1412` | 视当天 regime |
| ③ | `self._tools_enabled()`（= `agent.tools.enabled`，默认 `True`） | `:1113-1118` | ✅ 默认真 |
| ④ | `str(target_date) not in self._ai_select_blocked_dates` | `:1415`（**进程内** set） | 进程内状态 |
| ⑤ | `not self._ai_select_blocked_today(target_date)` | `:1416`（**落 DB** `gate_rejections` ⇒ 跨重启） | 跨重启闸 |

---

## §2 调用清单（清单要求的四列）

| 列 | 值 | 出处 |
|---|---|---|
| **触发条件** | 见 §1 五条 AND | `:1412-1416` |
| **次数** | ⭐ 每个 `(进程, target_date)` **`_stage_ai_select` ≤ 1 次** ⇒ **LLM 调用 1 次**；被事实核查拒过之后，**当天不再问第二次**（④⑤） | `:1410-1411` 逐字「当天已阻断过 ⇒ 本次不再调用」 |
| | 该次 LLM 调用内部：`_run_tool_loop(..., max_rounds=3, max_tool_calls=4)` ⇒ **至多 4 个 tool call** | `:1219-1220` |
| | 提示词明写「`query_iwencai_stocks` … **最多调用 2 次**」 | `:1215` |
| **参数** | system = `_SYSTEM_PROMPT_TOOLS`；prompt = `f"当前市场状态: {regime}。\n请用工具 query_iwencai_stocks 找出适合当前市场的候选股票(如「当前强势板块龙头」「低估值高股息股」), 最多调用 2 次。…"` | `:1212-1218` |
| | 工具集 = `{query_iwencai_stocks, search_iwencai, get_industry_stocks, get_stock_industry}` | `:1208-1211` |
| | `iwencai` 侧 `limit` 默认 `10` | `src/agent/tools/iwencai_query.py:41` |
| **账户** | ⚠ **`portfolio_2`（硬编码常量）** | `src/utils/constants.py:124` `LLM_CALL_LOG_ACCOUNT = "portfolio_2"` |
| **触发入口** | `run()` 的 stage 4 | `:513` `results["decide"] = self._stage_decide(...)` |
| | 会驱动它的调用者 | `src/cli/app.py:205` · `src/cli/agent_commands.py:105` · `src/web_server.py:3158` · `src/replay/crocodile.py:30` |
| **外部网络调用** | 同花顺 query2data openapi，`Authorization: Bearer <key>` | `iwencai_client.py:113` |

### §2.1 产出的信号形状（补 key 后进池的东西）

`:1257-1270` 逐字：至多 **6 只**（`candidates[:6]`），每只

```
symbol=<6位代码>  direction="BUY"  strategy_name="ai_select"  source="llm_tool"
confidence = 0.5   combined_score = 0.5   score_source = "fallback_no_llm_score"
```

⚠ `strategy_name="ai_select"` **不在** `factor_graveyard.DEAD_BUY_SOURCES`（那份表 = `{momentum, anomaly, chart_math, ml_minute, ml_daily, ml_model}`）
⇒ ⭐ **生死簿闸「不挡」ai_select 的 BUY**（本节为逐字比对，非推断）。

---

## §3 下游与写入面

- `ai_sigs` → `signals`（`:1420`）→ `strategist.recommend(signals=...)`（`:1445`）⇒ ⭐ **进交易决策路径**
  （源文件 `:50-51` 逐字：「LLM 的输出本来在交易决策路径上」）。
- ⚠ 但 `src/simulation/paper_broker.py:27 FAST_TRACK_READ_ONLY = True`（`:28 FAST_TRACK_ACCOUNTS = {"main_paper", "portfolio_2"}`）
  ⇒ **这两个账户只产信号、不下单**（⚠ `replay_*` 账户不在闸内，回测照常成交）。
- **写入面**：① `result["ai_select_count"]`（内存）· ② 被拒时 `gate_rejections` 写一行（`_mark_ai_select_blocked :1518`）· ③ LLM 调用落 `llm_call_log`（`account="portfolio_2"`）。

---

## §4 ⚠ 补 key 之后【仍然】不会发生什么（最容易误判的一条）

源文件 `:84-87` 逐字：候选股的 `confidence`/`combined_score` 仍是**兜底常量 `0.5`**（tag `fallback_no_llm_score`）
⇒ ⭐ **一旦补 key，LLM 的候选会带着同一个 0.5 进池** —— 那是「**形状**，不是信号」（源码自己的话）。

⇒ ⭐ **补 key ≠「LLM 参与选股」生效**：Step 2（LLM 分数 schema）未落之前，它只是让**至多 6 只彼此不可区分**的候选进了池。
（且 `:98-99` 逐字：那两个来源**在数据里完全同形** ⇒ 任何分数探针会**恒绿**。）

---

## §5 ⚠ 采购前该问的第一件事（**未核**）

`.env` 里**已经有一把同花顺的 key**：`HITHINK_FINANCE_API_KEY`（用在 `src/data/sources/th_finance_client.py:62`，
服务竞价快照 / 涨停池）。而问财选股客户端读的是**另一个变量名** `IWENCAI_API_KEY`
（`src/data/sources/iwencai_client.py:47` 逐字 `os.getenv("IWENCAI_API_KEY")`）。

⇒ ⭐ **这两把是不是同一个凭据 / 现有这把能不能调 query2data 那个端点** ——
⛔ **我未核实**（核实要读值或真调，两样我都不做）⇒ **买之前先确认这一件**，可能省掉一次采购。

---

## §6 ⛔ 本件未做

⛔ 未补 key · ⛔ 未改任何代码/开关/config · ⛔ 未写生产库 · ⛔ 未改 `docs/PENDING_TRADING.md`（只在别处立本件）·
⛔ 未改任何账本状态格。

---

## §7 ⭐ 2026-10-16 追加：**产源从问财换成妙想**（用户逐字采纳）

> 用户 2026-10-16 逐字：「**采纳：不用采购 `IWENCAI_API_KEY`；把 `miaoxiang_client` 接进 `_stage_ai_select`（替代问财选股那条死路）。**」
> ⭐ 本节的影子对象**不是新调用点** —— §1–§4 的**调用点、闸、账户、形状全部不变**；变的只有**产源**。
> ⛔ 本节仍是清单，**不补 key、不加开关**。

### §7.1 改动形状（最小爆炸半径）

| 项 | 值 |
|---|---|
| 改哪 | `src/agent/tools/iwencai_query.py::query_iwencai_stocks` **一个函数体** |
| 改法 | 问财取空 ⇒ **回落** `MiaoxiangClient().screener(问句)` ⇒ 归一成**同一形状** `{code,name,price,change_pct,extra}` |
| ⛔ 不改 | `_stage_ai_select` 的结构 · 工具名 `query_iwencai_stocks`（`:1244` 的 harvest 循环逐字不变）· 事实核查闸 · §1 五条 AND · `candidates[:6]` · `AI_SELECT_FALLBACK_SCORE` |
| ⭐ 为什么是「回落」不是「替换」 | 问财那条路**留着**：将来若真有 key，它仍是**主**源 ⇒ ⛔ 不删能力（[[work-style-removal-needs-dependents-census]]） |

### §7.2 影子清单（§2 的四列，只列**因本次改动**而变化的那些）

| 列 | 原（问财） | 现（妙想） |
|---|---|---|
| **触发条件** | §1 五条 AND（不变） | ⭐ **完全不变** —— 闸在工具的上游 |
| **次数** | LLM 侧 `max_tool_calls=4`，提示词「最多 2 次」 | ⭐ **不变** ⇒ **外部 MCP 调用 ≤ 2 次/日/进程**（+1 次 `initialize`）· ⚠ 每次前置 `_rate_limit(0.5s)` |
| **参数** | `query_iwencai_stocks(query=…, limit=10)` → 问财 HTTP | ⭐ `mx_stocks_screener` MCP `tools/call{arguments:{query: <同一句问句>}}` ⇒ ⚠ **`limit` 参数在妙想侧不被消费**（它只收 `query` 一个参数）—— 这是**形状差异**，见 §7.3 |
| **账户** | `portfolio_2`（`src/utils/constants.py:124`） | ⭐ **不变** |
| **新增外部依赖** | — | ⭐⭐ **`~/.claude.json` 的 `mcpServers.mx-ds-mcp`（URL + `em_api_key`）** + 东方财富 MCP 端点 |

### §7.3 ⚠ 本改动引入的**新耦合**（最该看的一条）

1. **交易决策路径现在依赖一个【仓外的宿主配置文件】`~/.claude.json`。** ⚠ 它不是本仓的资产、不进 git、不受本仓版本控制 ⇒ ⭐ **它变了，交易行为跟着变，而本仓没有任何一处会告警**（与仓库纪律 A/B 里「对外部性质的断言要有复验日」同族）。
   - ⭐ 若不想吃这条耦合 ⇒ 把 key 挪进 `.env`（`EM_API_KEY`）并让 `MiaoxiangClient` 从环境读 —— **另裁**（可复制句在 §7.5）。
2. **`limit` 不再被强制。** 问财侧 `limit=10` 是**请求参数**；妙想侧只有 `query` ⇒ 返回条数由**远端**决定。⚠ 但下游 `candidates[:6]` 的截断**仍在**（`orchestrator.py:1258`）⇒ **上限没有被破坏**，只是不再要求远端 ≤10。
3. ⚠ **「静默失败」在此处换了性质**：原来它**被一把缺失的 key 挡着**（[[work-style-guard-satisfied-by-default-value]] 的形状）；现在**没有 key 这件事不再是闸** ⇒ ⭐ 这正是要立本清单的原因。

### §7.4 仍然**不会**发生什么（照抄 §4 的结论）

- ⭐ 候选的 `confidence`/`combined_score` **仍是兜底常量**（`AI_SELECT_FALLBACK_SCORE`，tag `fallback_no_llm_score`）⇒ **仍是「形状」，不是信号**。
- ⭐ `FAST_TRACK_READ_ONLY=True` + `FAST_TRACK_ACCOUNTS={"main_paper","portfolio_2"}` ⇒ 这两个账户**仍只产信号、不下单**（`replay_*` 除外）。
- ⭐ 事实核查闸（`:1226-1240`）**仍在** ⇒ 妙想若给出编造代码，**整批仍被拒**（判据未动）。

### §7.5 ⛔ 本节未做 / 可复制句

⛔ 未补 key · ⛔ 未改 `.env` · ⛔ 未改任何开关 · ⛔ 未写生产库 · ⛔ 未改 `docs/PENDING_TRADING.md`。

> **把妙想 key 挪进 `.env`（`EM_API_KEY`），切断交易路径对 `~/.claude.json` 的依赖。**


### §7.6 ⭐ 本改动**会**发生什么（正向面 —— §7.4 的补集，影子清单的重点）

| 项 | 原（问财，无 key） | 现（妙想回落） |
|---|---|---|
| `_stage_ai_select` 返回值 | ⭐ **恒 `[]`**（key 缺失 ⇒ 工具提前 return ⇒ LLM 拿不到候选） | ⭐ **可返回 ≤6 只**（实测 e2e 得 8 只 ⇒ 下游截断 6） |
| `signals` | ⛔ 不增 | ⭐ **增**（`result["ai_select_count"] > 0`） |
| 那两个账户的下单 | 无 | ⭐ **仍无**（`FAST_TRACK_READ_ONLY=True`，实测 `paper_broker.py:27`） |

⚠ 可达性逐条**实测**（as-of 2026-10-16 22:5x，⛔ 非推断）：
`AI_SELECT_ENABLED=True`（`src/agent/orchestrator.py:88`）· `_tools_enabled()` 默认 `True`（`:1116`
逐字 `get("enabled", True)`）· 五条 AND 的余下两条 = `regime ∈ {STRONG_BULL, STRONG_BEAR}`
（`:1414`）+ 当日未被事实核查阻断 ⇒ ⭐ **是否真触发由当日 regime 决定，⛔ 不由本次改动决定**。
