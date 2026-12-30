# 落地审计 · AI agent 方向（land-D，2026-10-05）

> **口径**：只读审计。⛔ 未改任何代码/库/开关/账本，⛔ 未读任何凭据值。
> **HEAD**：`96535e0d`（branch `develop`）· **审计时刻**：2026-10-05 17:19（`date`）。
> **方法**：文档只当「它声明了什么」；落地与否一律去**代码 / 数据 / 运行产物**里量。
> **每条断言 = ① 命令 ② 真实输出**。否定结论**换独立通路复核**。报数给**分母**。
> **解释器**：`C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe`（下简称 `$PY`）。
>
> **⚠ 行号口径**：本仓行号会漂（实测 `AI_SELECT_ENABLED` 决策页写 `:64`，现为 `:65`；
> `DeepThinker()` 09-23 件写 `trading_daemon.py:1528`，现为 `:1697`）⇒ **引用一律以符号名为准，行号只作附注**。

---

## 一、决策页 C1–C4：逐条原文摘要 + 落地状态

主件 = `docs/decision-ai-agent-direction-20261004.md` §一。

| # | 原文摘要（逐字要点） | 落地状态 | 证据（命令 + 输出） |
|---|---|---|---|
| **C1** | 「**不开 `AI_SELECT_ENABLED`，也不改该常量**（⚠ 改常量 = 生产动作）」 | ✅ **落地（= 维持现状，未改）** | `grep -n "AI_SELECT_ENABLED = " src/agent/orchestrator.py` ⇒ `65:AI_SELECT_ENABLED = False`；`grep -rn "AI_SELECT_ENABLED\s*=" src/` ⇒ **仅 1 处赋值**；无 config/env 覆盖（`grep -rn AI_SELECT src/ config/ \| grep -iE "getenv\|os.environ\|yaml"` ⇒ 空）。`git log --oneline -S "AI_SELECT_ENABLED = True" -- src/agent/orchestrator.py` ⇒ **空**（历史上从未置 True） |
| **C2** | 「**⛔ 不补 `llm_calls.account`**（现在不补）」 | ✅ **落地（= 未补消费者，字段仍为死字段）** | 见 §一.1（`account` 读者 = **0**，值域恒 NULL） |
| **C3** | 「**真前置排序**：① score schema + L0 评估 → ② 审计消费者 + `account` 归属 → ③ 才谈 re-enable」 | 🟡 **部分**（②的一小块 10-04 落地；①③ 未动） | ① **未建**：`orchestrator.py` 注释逐字（`:76-81`）「**真正的"给 LLM 赋分"是另一步**（需先定义 LLM 输出的分数 schema），**不在本次**」；`src/` 内无 score-schema 模块。② **部分落地**：10-04 `31f1606b` 落 `src/utils/constants.py:124 LLM_CALL_LOG_ACCOUNT`（单一来源常量），见 §一.2。③ **未动**。 |
| **C4** | 「⚠ 2026-10-04 轮 209 订正……② **真正的闸**：`AI_SELECT_ENABLED = False`……⛔ 不是『与不买数据直接冲突』，而是**设计闸未满前置**」 | ✅ **落地（= 结论经源码复核成立）** | `orchestrator.py:52-53` 逐字「……**那是巧合，不是设计**」；`:59` 逐字「本常量把那条路径**显式关掉**（**而非依赖缺 key**）」；`:62-63` 逐字「要重新启用必须**改代码**，并在改之前先补上 **L0 评估集**与**双账户审计**」；闸本体 `:65 = False`（同 C1）。⚠ 这是**结论/订正**，非代码改动 ⇒ 「落地」= 表述与源码一致，已核。 |

### 一.1 C2 的量化依据（本笔亲跑，`mode=ro` 只读）

```
$ $PY -X utf8 -c "import sqlite3; c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True); \
  print('llm_calls:', c.execute('SELECT COUNT(*) FROM llm_calls').fetchone()[0]); \
  print('account NULL:', c.execute('SELECT COUNT(*) FROM llm_calls WHERE account IS NULL').fetchone()[0]); \
  print('account values:', c.execute('SELECT account,COUNT(*) FROM llm_calls GROUP BY account').fetchall()); \
  print('task values:', c.execute('SELECT task,COUNT(*) FROM llm_calls GROUP BY task').fetchall()); \
  print('ts range:', c.execute('SELECT MIN(ts),MAX(ts) FROM llm_calls').fetchone()); \
  print('llm_call_log:', c.execute('SELECT account,COUNT(*) FROM llm_call_log GROUP BY account').fetchall())"
llm_calls: 517
account NULL: 517
account values: [(None, 517)]
task values: [(None, 228), ('announcement_parser', 275), ('briefing', 10), ('strategist', 4)]
ts range: ('2026-09-22 22:53:33', '2026-10-02 20:01:33')
llm_call_log: [('portfolio_2', 21)]
```

- **分母**：`llm_calls` 共 **517** 行。`account IS NULL` = **517 / 517 = 100.0%**（**account** 是**结构上必然 NULL**）。
- 写者确认：`src/agent/llm_client.py:346` INSERT 列表含 `account`；值取自 `:323 row["account"] = getattr(client, "account", None)`，而 `self.account` 只在构造器 `:416` 赋。
- **读者 = 0**（独立通路）：`grep -rn "llm_calls" src/ tests/ scripts/ web/ | grep -v .pyc` 全表逐行读——读 `llm_calls` 的查询全在 `scripts/check_pending.py`（读 `ts/response_chars/prompt_chars/usage_json`）与 `scripts/degenerate_llm_response_report.py`，**无一条 SELECT `account`**。`reconcile.py:70` 那句 `WHERE ... account=?` 读的是**另一张表** `llm_call_log`（见 §一.2）。
- ⇒ **`llm_calls.account` 是死字段**（写得出、无人读）——C2 的诊断成立。

### 一.2 C3② 的落地块（10-04 `31f1606b`，本笔复核存在且接线）

```
$ grep -rn "LLM_CALL_LOG_ACCOUNT" src/ tests/ .githooks/ | grep -v .pyc
src/agent/orchestrator.py:16:from src.utils.constants import LLM_CALL_LOG_ACCOUNT
src/agent/orchestrator.py:556:                        LLM_CALL_LOG_ACCOUNT,
src/replay/reconcile.py:23:from src.utils.constants import LLM_CALL_LOG_ACCOUNT
src/replay/reconcile.py:60:                                    account: str = LLM_CALL_LOG_ACCOUNT) -> set:
src/utils/constants.py:124:LLM_CALL_LOG_ACCOUNT = "portfolio_2"
tests/test_llm_call_log_account_single_source.py:78,92,102,103,109,119 (断言处)
```

- ✅ 常量、写端(`orchestrator.py:556`)、读端默认参数(`reconcile.py:60`)**三处都在**。
- ✅ **接进自动通路**（不只是「跑了」）：`.githooks/pre-commit:209` 的 `_grt` 常跑列表含 `test_llm_call_log_account_single_source`。
  ```
  $ $PY -X utf8 -m pytest tests/test_llm_call_log_account_single_source.py -q  ⇒  9 passed in 0.59s
  $ $PY -X utf8 -m pytest tests/test_precommit_guard_list_entries_exist.py -q    ⇒  3 passed in 0.23s
  ```
- ⚠ **限度**（照实）：这是「让两侧共用符号」的**防错**改动，⛔ **不证明「决策可追溯」** —— 读端 `reconcile.py:58` 的 docstring 逐字「表不存在/当日无记录/JSON 解析失败 → 空集 → recall=None（无基准，如实标注不假绿）」。

---

## 二、`d1-knowledge-cutoff` 与 `d5-execution-gate-spec`：存在？接线？生效？

> ⚠ 本仓明文教训「**要求写在文档里 ≠ 要求已实现**」⇒ 一律去代码里量。

### 二.1 D1（知识窗上界 `C_upper` / 时间门禁）

| 问 | 答 | 证据 |
|---|---|---|
| **声明的机制** | 时间门禁：将来实现门禁时，`C_upper` 取自本页；`C_upper = 2024-09-17`（qwen2.5-3b），且**由【配置】决定、非硬编码常量** | `docs/d1-knowledge-cutoff-20260924.md` §一/§三/§五 |
| **代码里存在吗？** | ⛔ **「时间门禁」本体不存在**；⭐ 但**有一个相关模块** `src/agent/forward_shadow_gate.py`（前向影子三值判决，`c_upper` 为**必填入参**） | 枚举全 `src/**.py` 含 `C_upper\|c_upper` 的：**仅** `src/agent/forward_shadow_gate.py`（`$PY rglob` 实测）。模块 docstring 逐字「**纯函数，不接生产路径**」 |
| **接线了吗？** | ⛔ **没有** | 真实 importer（排除自身测试、排除注释）= **0**。`scripts/prereg_due_sentinel.py:11` 只在**注释**里引它（`grep -nE "^\s*(import\|from) .*forward_shadow"` ⇒ 空） |
| **生效了吗？** | ⛔ **没有**（未接线 ⇒ 对线上行为零影响） | 唯一 importer = `tests/test_forward_shadow_gate.py`（自证测试）。`$PY -m pytest tests/test_forward_shadow_gate.py -q` ⇒ `13 passed`（**模块自带的同址自证，⛔ 不是全仓闸**） |

> ⚠ **诚实边界**：D1 文档**自己**在 §四逐字写「**没有造一个 `C_upper` 常量文件 —— 因为时间门禁【还没实现】**」⇒ **文档声明与实测一致**（不是「文档吹了、代码没做」）。本笔的值：把「未实现」从**文档的一句话**升级为**可复跑的两条通路**（importer=0 + C_upper 枚举=1 文件）。

### 二.2 D5（执行层门禁）

| 问 | 答 | 证据 |
|---|---|---|
| **声明的机制** | `src/simulation/d5_execution_gate.py`：四条判据（参与率上限 / 冲击成本 / 折算后边际夏普 / 拒绝率监控），纯函数、无 I/O、可喂靶 | `docs/d5-execution-gate-spec.md` §二/§九 |
| **代码里存在吗？** | ✅ **存在** | `ls -la src/simulation/d5_execution_gate.py tests/test_d5_execution_gate.py` ⇒ 24,205 B / 20,085 B（Oct 1 20:51） |
| **接线了吗？** | ⛔ **没有**（这是 D5 文档 §九 自己声明的，本笔复核成立） | 真实 importer = **0**（排除自身测试）。`$PY rglob` src/scripts/tests/.githooks 判：`d5_execution_gate -> importers: ['tests\\test_d5_execution_gate.py']`。且 `grep -n "d5_execution_gate" .githooks/pre-commit src/web_server.py src/main.py` ⇒ **(none)** |
| **生效了吗？** | ⛔ **没有**（未接生产 ⇒ 零影响） | `$PY -m pytest tests/test_d5_execution_gate.py -q` ⇒ `42 passed in 0.35s`（同址自证）。D5 文档 §9.1 逐字自陈「**它不在任何自动通路上**……只有人/agent 主动跑才会执行」 |

> ⚠ **「接线 ≠ 生效」**：两个模块**都**有测试、都能「跑绿」，但**跑的只是它自己**。
> 判据 = 它们是否出现在**被消费的输出**里 —— 实测：**都没有**（importer 0、不在 `.githooks`/`web_server`/`main`）。

### 二.3 反面：本域的**正例**（同族对照，证明上面的「0」不是量具坏）

`§一.2` 的 `LLM_CALL_LOG_ACCOUNT` 是**同一域**里**真接线**的样本：importer 非 0、进 `.githooks` `_grt` 列表、9 测试全绿。
⇒ 用**同一个枚举方法**既能得到正例（`LLM_CALL_LOG_ACCOUNT`）也能得到 `D5/D1` 的 0 ⇒ **0 是「没有」，不是「没搜到」**。

---

## 三、`objective-function-v2.md` §4-bis（A1–A5）：独立复核

> ⛔ **不照抄**。下表每行都是本笔**自己跑的命令**；与 §4-bis 不一致处已标出。

| 判据 | §4-bis 记 | **本笔独立复核** | 命令 + 输出 | 一致？ |
|---|---|---|---|---|
| **A1** 无人工干预运行 | ✅ 日链每日跑（非交易日正确 SKIP）· N 未预注册 | **证据支持「日链每日在跑」**；⚠ **「无人工干预」判不了**（见 §五） | `grep -oE "关键备份 [0-9-]{10}" backup_log.txt \| sort -u` ⇒ **2026-09-19 … 2026-10-05 逐日无缺口**；`grep -n "非交易日" backup_log.txt \| tail` ⇒ `非交易日(2026-10-01)…(2026-10-05), 跳过资金流/估值采集` 逐日 | ✅ 部分（N 判据仍不完整） |
| **A2** 保守成交下 ≥X 笔纸面成交 | ⛔ 结构性不可验收（`FAST_TRACK_READ_ONLY=True`） | **成立** | `grep -n "FAST_TRACK_READ_ONLY" src/simulation/paper_broker.py` ⇒ `27:FAST_TRACK_READ_ONLY = True`；消费者 5 处（`trading_daemon.py:1933,2944,3081,3231` + `paper_broker.py:187`），`grep -rn FAST_TRACK_READ_ONLY src/` 实测 | ✅ |
| **A3** 盈亏可归因到登记收益源 | 🟡 机制存在、未接验收；引消费者 `orchestrator.py:2173,2467` | ⚠ **机制存在**，但 **§4-bis 的两处消费者引用有一处挂错模块**：真正是 `AttributionAnalyzer` 消费者的 = `orchestrator.py:2467` + `web_server.py:210`；而 **`:2173` 引的是另一个模块** `src.agent.attribution`（函数 `analyze_missed_winners` 等），**不是** `AttributionAnalyzer` | `grep -rn "class AttributionAnalyzer" src/` ⇒ `src/analysis/attribution.py:27`；`grep -rn "AttributionAnalyzer" src/` ⇒ 消费者仅 `orchestrator.py:2467` + `web_server.py:210`；`sed -n '2173,2176p' src/agent/orchestrator.py` ⇒ `from src.agent.attribution import (analyze_missed_winners, …)` | ⚠ **部分不一致**（机制对，引用半错） |
| **A4** 故障注入后无需人工救援 | ⛔ harness 不存在（两通路） | **成立**（本笔独立跑两条通路） | 通路① `grep -rl "fault_inject\|故障注入\|chaos" src/ tests/ scripts/` ⇒ **0 命中**；通路② `ls tests/ \| grep -iE "fault\|inject\|degrad\|outage\|resilien\|reject"` ⇒ 全是 `test_*_rejects.py` 校验类 + `test_qfq_write_lock_resilience.py`，**无注入器** | ✅ |
| **A5** 自动轨与离线轨同模型、样本外无劣化 | ⛔ 结构性不可验收（执行轨零因子依赖） | **成立** | `grep -nE "^\s*(import\|from) " src/agent/execution_pipeline.py` ⇒ `execution_ledger`/`ipo_reminder`/`dividend_lowvol_selector`/`panic_rebalance`/`ipo_exit`/`risk_budget`/`allocation_rebalance`/`structural_validator`/`calendar`/`logging`(+`cash_flow_planner`)。**零** factor/signal/alpha/ML | ✅ |

**本笔结论**：§4-bis 的 A1/A2/A4/A5 **与实测一致**；**A3 的消费者引用有半处错**（`:2173` 挂的是 `src.agent.attribution`，⛔ 不是 `AttributionAnalyzer`）。这一处**不影响 A3 的结论**（「机制存在、未接验收」仍成立），但**会把复核者引到错文件**（本仓既有记忆「引用只写行号⇒复核自己会歧义」同族）。

---

## 四、⭐ 我自己的判断：最大的那条**没接上的边**

**答：`决策/洞察产出` → `执行/下单` 这条边 —— 而它在【两个互相独立的地方】同时断裂。**

### 边之一：LLM（agent）→ 下单 —— 断

- **唯一做盘中下单的进程不含 LLM**：
  ```
  $ grep -ci "llm" src/agent/trading_daemon.py          ⇒ 0
  $ grep -c "place_order" src/agent/trading_daemon.py   ⇒ 11
  ```
  （**分母**：`trading_daemon.py` 里 `place_order` **11** 处、`llm` **0** 次 —— 「含 LLM 的链路不下单；下单的链路不含 LLM」。）
- **LLM 的「死写法」仍在**：`DeepThinker()` 在 `trading_daemon.py:1697` **不传 `llm_client`** ⇒ `deep_thinker.py:224` 的 `if self._llm and …` **恒 False**，`self._llm.chat(...)` 是**死代码**（09-23 件写 `:1528`，已漂到 `:1697`）。另一例：`news/sentiment.py:170 analyze_sentiment_llm` **零调用者**（`grep -rn analyze_sentiment_llm src/` ⇒ 仅定义处）。
- **唯一「LLM 产出 BUY 候选」的入口被显式关闭**：`orchestrator.py:65 AI_SELECT_ENABLED = False`；且**即便打开**，见下条。

### 边之二：研究轨 `act` → 下单 —— 断（自动路径上）

```
$ sed -n '434,435p' src/agent/orchestrator.py
        if not _is_trading_time() and "act" in stages:
            stages.remove("act")
```
- 自动路径 = `web_server.py:2796 agent.run_daily_cycle(target_date=today)`（**盘后**，未传 `stages` ⇒ 用全 7 段默认）⇒ `act` **被移除** ⇒ `_stage_act`（内含 `broker.place_order` 于 `orchestrator.py:1639,1887,1990`）**自动路径上永不执行**。
- ⇒ **即便 C1 的闸被打开、`ai_select` 候选进了推荐列表**，那批推荐在**自动路径上没有 `act` 可落单**。§9.7 实测的「STRONG_BEAR 下 4 条进推荐」也只到**推荐**为止。

### 边之三（同一条边的另一侧）：alpha/研究产出 → 执行轨 —— 断

- `execution_pipeline.py` 的 import 面（§三 A5）**零** factor/signal/alpha ⇒ **研究轨的任何产出都无法改变执行轨的行为**；两账户名不相交（`execution_track` vs `main_paper`/`portfolio_2`）。此为 `objective-function-v2.md` §6② 点名的「真缺口」。

> **为什么判「边之一/之二」（LLM→下单）最大**：题问是「**AI agent** 与 FinAgent 之间」的断边。
> 一个「agent」的最小定义是**能改变下一次动作**（09-23 审计 §三 逐字：「Agent 的标志是……能回答『我为什么做了这件事』，并且能据此改变下一次」）。
> 实测：LLM 的产物**没有一条**能到达**任何**下单入口（`trading_daemon` 0 LLM + `ai_select` 关 + 自动路径无 `act`）。
> ⇒ ⭐ 这才是「**它不是一个 AI agent**」的**结构性**成因；而边之三（alpha→执行轨）是**同一结论在另一条轨上的镜像**。
> ⚠ **反过来不成立**（避免过度声称）：执行轨/研究轨**各自**都在真实运转（`exec_orders` 43 笔等，见 §4-bis §6②自纠块）—— 断的是**它们之间**、**以及 LLM 与下单之间**，⛔ 不是「系统停了」。

---

## 五、未核 / 查不到（⛔ 不写成「不存在」）

| # | 项 | 挡住了什么 |
|---|---|---|
| 1 | **A1 的「无人工干预」** | 日志能证「**日链进程每日在跑**」，⛔ **证不了「其间没有人动过手」** —— 本仓无「人工操作」审计轨。⇒ 我只能给**运行证据**，不能给**无人值守证据**。（§4-bis 的 N 也没预注册。） |
| 2 | **D1 §9.3 的问财免 key 选股可行性**（`hexin-v` + 免费 cookie 能否过闸） | 决策页 §9.3 逐字自陈：沙箱**拒绝执行下载来的 `pywencai` bundle**（`[Code from External]`，需用户点名该源）⇒ 我**同样做不了**（要跑外部混淆 JS 或持一枚**用户自己的** cookie）。⇒ **通路形状已定死、可行性未证**，与决策页同状态。 |
| 3 | **决策页 §9.6「实例②」描述的旧句是否仍在** | §9.6（`c0a672e9`，10-04 04:24）称 `evals/README.md:20` 逐字「未接线」；本笔实测 **`:20` 现为「已接线」**，且 `git log -1 d9c003aa` = **10-04 11:54** `docs(evals): 同步一行真值 —— --live 已接线`。⇒ **该旧句已于 §9.6 写下后 7.5 小时被修掉**。⚠ 我**判不了** §9.6 写时是否属实（读的是历史版本状态，非本笔可测），⇒ 只报「**现状与 §9.6 描述不符**」，⛔ 不判 §9.6 对错。 |
| 4 | **§4-bis A3 引用 `:2173` 的本意** | 我实测 `:2173` 导入的是 `src.agent.attribution`（另一模块）。⚠ **我读不到作者意图**（是否本想指该模块、只是把类名挂错）⇒ 只报**模块名不匹配**这一事实，⛔ 不判「作者写错了」。 |
| 5 | **`evals/tasks.jsonl` 的条数口径** | 文件 **40 行**（`wc -l evals/tasks.jsonl`）；而 09-23 权威现状表（§9.6 引）写「**32 条**」，`evals/README.md` 亦写「32 条」。⚠ 差 **8** ⇒ **本笔未判**「是新增了 8 条任务、还是行数口径与任务口径不同（如一行多 task / 注释行）」——**挡住它的是：我没读 `run.py` 的任务解析函数**。⇒ 标**未核**，⛔ 不写成「文档数错」。 |
| 6 | **`llm_calls.task IS NULL 228` 是否等于「漏传」** | 本笔只量到 NULL 计数（228/517）；**根因未核** —— 本仓 `tests/test_llm_chat_call_sites_pass_task.py:9` 自陈「根因**不是老代码**」⇒ 需读该测试才能判，本笔未做。 |

---

## 附：本笔一手命令清单（可复跑）

```bash
PY="C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe"

# C1 / C4：闸本体 + 无 config 覆盖 + 历史从未置 True
grep -n "AI_SELECT_ENABLED = " src/agent/orchestrator.py
grep -rn "AI_SELECT" src/ config/ | grep -iE "getenv|os.environ|yaml"
git log --oneline -S "AI_SELECT_ENABLED = True" -- src/agent/orchestrator.py

# C2：account 死字段（写得出、无人读）
$PY -X utf8 -c "import sqlite3; c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True); \
 print(c.execute('SELECT COUNT(*),SUM(account IS NULL) FROM llm_calls').fetchone())"

# C3②：单一来源常量已接线（进 .githooks _grt）
grep -rn "LLM_CALL_LOG_ACCOUNT" src/ tests/ .githooks/ | grep -v .pyc
$PY -X utf8 -m pytest tests/test_llm_call_log_account_single_source.py -q

# D1 / D5：存在 + 未接线（枚举 importer）
$PY -X utf8 -c "import pathlib; [print(p) for m in ['d5_execution_gate','forward_shadow_gate'] for p in pathlib.Path('.').rglob(m+'.py')]"
grep -rn "d5_execution_gate\|forward_shadow_gate" .githooks/ src/web_server.py src/main.py

# §四：LLM→下单 断边
grep -ci "llm" src/agent/trading_daemon.py ; grep -c "place_order" src/agent/trading_daemon.py
sed -n '434,435p' src/agent/orchestrator.py
grep -nE "^\s*(import|from) " src/agent/execution_pipeline.py

# §三 A1：日链每日在跑
grep -oE "关键备份 [0-9-]{10}" backup_log.txt | sort -u
```
