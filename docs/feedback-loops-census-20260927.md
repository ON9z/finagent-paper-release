# 反馈闭环普查 —— 「交易的好与坏」现在【能到】哪些层面（2026-09-27）

> 起因：用户问「交易的好与坏、分析反思等等因素应当反馈到**各个层面**，LLM？学习？因子？决策？等等
> （还有什么你深度思考）」。
> ⚠ **本文只写【实测】的东西**（读者 = 用 `grep` 找出来的模块）；⛔ **不写推断**
> —— 今天我因为「把代码里存在的东西当成权威裁决」被用户点破（考古学谬误），本文件是那之后的产物。

## 一、交易结果的【来源表】（只读实测，`mode=ro`）

| 表 | 行数 |
|---|---|
| `sim_orders` | 924 |
| `sim_trades` | 342 |
| `sim_positions` | **0** |
| `pending_orders` | 149 |
| `exec_orders` | 28 |
| `exec_positions` | **0** |
| ✅ **`exec_fills`** | **0 —— 但这是【设计如此】**：`execution_ledger.py:403` `record_fill` docstring 逐字「实盘真实成交记账(Track B **半自动**) … **手动跟单流程：用户按真金指令在券商成交后**，把真实成交价/费用录进来」⇒ ⛔ 不是缺口 |
| ✅ **`exec_nav`** | **0 —— 但这是【预期】**：账本 `:3482` 的 P2 预测「首次写入应在 **2026-09 月末**（`_is_month_end` 路径：`execution_pipeline.py:552`）；届时仍 0 行 ⇒ 真缺陷」⇒ ⛔ **今天（09-27）未到核对日** |
| `exec_repos` | 12 |
| `observation_factor_pnl` | ⭐ **31,229** |

## 二、逐层：**谁读**交易结果（`grep -rl 'FROM <表>'`），以及回流**通不通**

| 层面 | 实测的读者 | 结论 |
|---|---|---|
| **策略权重（学习环）** | `orchestrator.py:1991` `update_strategy_weights(perf)`；`perf` 来自 `compute_tn_signal_accuracy` | ✅ **通** ⚠ **但只吃【有 `context.direction` 的记录】⇒ 成交侧 60 条看不见**（账本 `A111`） |
| **归因** | `src/analysis/attribution.py` · `src/agent/attribution.py`（读 `sim_trades`/`sim_positions`） | ✅ **通** |
| **守护 / 对账** | `hunting_strategy.py` · `red_flag_guard.py` · `knowledge_graph.py` · `unified_reconcile.py` · `memory_auditor.py` | ✅ **通** |
| **因子 PnL** | `src/agent/factor_pnl_tracker.py`（写/读 `observation_factor_pnl`）· `web_server.py`（展示）· `scripts/freshness_sentinel.py`（哨兵） | ✅ **有，且数据量大（31,229 行）** |
| **因子生死簿** | `src/agent/factor_graveyard.py:54` `DEAD_BUY_SOURCES = frozenset({...})`；⚠ 全仓 `grep` **无任何代码往里 `add`** | ⚠ **实测事实：它是手写常量、无自动化回流** —— ⛔ **但这【不是缺陷】**：`:26-30` 逐字「短线 alpha 收口(**总纲 ⑤ 裁定, 09-06**)…**直接显式关闭死因子 BUY**」「**这是「承认短线不该做」的显式收口**」⇒ **它是一次【裁决】的产物，设计如此**。⭐ 它带**逐条死因出处**（`:20-24`）。⚠ 悬着的**设计问题**（⛔ 不是缺陷）：将来若有因子被证伪，**只能靠人手工改这个常量** |
| ⚠ **因子复活登记** | `factor_resurrection_registry.py` 的消费者**只有它自己 + `scripts/combination_search.py`** | ⚠ **没进运行期**（⚠ 只被一个 script 用到） |
| ⚠ **LLM 置信度** | `FactChecker().calibrate_confidence(...)`，调用点**只有** `orchestrator.py:1995` | ⚠ **一处，弱** |
| ✅ **执行质量（滑点 / 成交率）** | `exec_fills` = 0 行 ＝ **设计如此**（`record_fill` 是**半自动人工录入**）· `exec_nav` = 0 行 ＝ **预期内（P2，核对日 2026-09 月末）**；⚠ **纸面盘的撮合 `fill_price` = Sina 快照价，无价差/冲击成本建模**（记忆 `finagent-crocodile-execution-quality`）⇒ ⭐ **滑点恒为 0，纸面盘里根本没有可学的执行质量对象** | ⭐ **不是缺口，是阶段** —— ⛔ 我原写「没有数据 ⇒ 无从学习」是**把设计当缺陷**；⭐ 真正的滑点数据只在 `record_fill` 里算（`slippage_bps`），**它要真金成交**那一步 |

## 三、⚠ 我**未核**的（⛔ 不写成结论）

- ⚠ **「决策」层**：账本 `A37`（「决策↔订单可追溯」）的对象是 `agent_decisions`，且 `A37` 在
  `prod_or_trade` 桶里 ⇒ ⛔ **我今晚没量它**。
- ⚠ `observation_factor_pnl` **有没有被任何【自动】通路消费**（我只确认了「展示 + 哨兵」两处读者）。
- ✅ ~~`exec_fills` 为零的归因~~ —— **已核，见 §五**（结论：设计如此，⛔ 非未核）。

## 四、⚠ 账本回查（写完之后做的，**改掉了上面两处**）

⚠ 这一步是**必须的**，而且**它当场纠正了我**：

| 我最初的写法 | 账本里实际有什么 | 订正 |
|---|---|---|
| ⛔ `exec_nav` = 0 行 ⇒ 「没有数据 ⇒ 无从学习」 | `:3482` **C7 · P2 预测**：「`exec_nav` 首次写入应在 **2026-09 月末**（`_is_month_end` 路径）」，核对日 = **2026-09 月末**，不成立 ⇒ 真缺陷 | ⭐ **0 是【预期】**，⛔ 不是缺口 —— 我犯了本文件自己在 §二 警告过的那个形状：**没先问「它是不是被一个默认值/日期挡着」** |
| ⛔ 「因子生死簿**断**」像是新发现 | `:287` 已有立项（`DEAD_BUY_SOURCES` **6 族名**各需至少一条 `factor_interventions` 行 · 做完判据已给）· `:2798` 已有「三处不一致」（`factor_registry.DEAD_EVIDENCE` 28 · `factor_graveyard.DEAD_BUY_SOURCES` 6 **源名** · `factor_resurrection_registry` 6 类 JSON 32 条，语义层级不同） | ⚠ **不重复立项**。⭐ 本文件只补一条**实测事实**：**全仓没有任何代码往 `DEAD_BUY_SOURCES` 里 add**（它是手写 `frozenset`） |
| ⚠ 「`factor_resurrection_registry` 未进运行期」 | `:2798` 引 `audit-staleness-20260925/P3-CENSUS.json` 逐字：「**整模块零 importer**」 | ✅ **早已记录**，⛔ 我不当新发现 |

⇒ ⭐ **教训（写下来）：普查「谁读它」之后，必须再查一次账本** ——
⚠ **否则会把「早已立项、甚至已给做完判据」的东西，写成「我刚发现」**
（同族：[[work-style-decided-verdict-as-discovery]]、[[work-style-decided-but-still-flagged-pending]]）。

## 五、⚠⚠ 第二轮回查（**审计件 + 记忆库**）—— 又抓到我一次，而且这次更重

⚠ **第一次我只查了账本**（`docs/backlog-master-20260917.md`），`exec_fills` **0 命中**
⇒ 我据此写下「⚠ 归因未核」，并在报告里把它说成「**真新项**」。
⭐ **两个都错。**

**真答案就在旁边三处**（⚠ 全部早于本文件）：

| 证据面 | 逐字 |
|---|---|
| **代码自己的 docstring**（第一手） | `src/simulation/execution_ledger.py:403` `record_fill`：「实盘真实成交记账 (**Track B 半自动**) … **手动跟单流程：用户按真金指令在券商成交后**，把真实成交价/费用录进来」 |
| **审计件**（`:343-346`） | `docs/audit-staleness-20260925/P3-CENSUS.md`：「写入路径**存在且完整**：`ExecutionLedger.record_fill`（`execution_ledger.py:403`）→ `INSERT INTO exec_fills`（`:431`）」+「`exec_fills` 的 `record_fill` docstring 自称是**人工流程** ⇒ 空 = **人工从未录入过**，属 **K11「尚未出现」**，⛔ 不是「没有消费者」」+「`exec_positions` 有代码自证：`trading_daemon.py:3023` 逐字『当前 exec_positions 空表, 本查询零成本』⇒ **已知且有意**」 |
| **设计/能力文档** | `docs/capability-map.md:483`：「三表 0 行：成交/持仓/Nav 都靠 `live_track` CLI **手工录入**，尚未录过」 |
| **记忆库** | `finagent-crocodile-execution-quality.md`：撮合 `fill_price` = **Sina 快照价**，**无价差/冲击成本建模** ⇒ ⭐ **纸面盘里滑点恒为 0** |

### ⭐⭐ 这一轮暴露的**新病**（比 §四 那条更深）

§四 的病是「**没回查**」；⚠ 这一轮是「**回查了，但只查了一个面**」：

> ⛔ **我把「账本 0 命中」当成了「项目里没查过」。**

⚠ 本项目的**记录面至少五份**，而账本只是其中之一：
`docs/backlog-master-*.md` · `docs/audit-staleness-*/` · `docs/capability-map.md` ·
`docs/db-inventory.md` · `~/.claude/.../memory/`。
⭐ **同一个对象在不同面里可能各有各的结论，而对「它是不是缺陷」这种问题，
【代码自己的 docstring】是最高证据面，【账本】只是任务面。**

⇒ ⭐ **判据（机械）**：要写「**未核 / 新发现 / 缺口**」之前，**至少查三个面**：
① **代码自己声明的规矩**（docstring / 文件头 / 表列注释）—— 见 [[work-style-read-artifact-own-rules]]
② **审计件与能力/清单文档**（`docs/audit-*` · `capability-map` · `db-inventory`）
③ **记忆库**（`ls memory/ | grep -i <域词>`，名字本身就是索引）—— 见 [[work-style-list-domain-files-before-grep]]
⚠ **账本 0 命中只是一个面的证据，⛔ 不够撑起「未核」，更不够撑起「新发现」。**
⚠ 与我 09-19 的实伤同型（宣布「ETF 只有 baostock 一条路」而记忆里明载四条）——
⛔ **这不是新病，是同一个病换了一个面复发。**

## 六、⚠ 第三轮：**我剩下的那个「⛔ 断」也降级了**（同一道闸逼出来的）

⚠ 我原写：「⛔ **断** —— 交易结果进不去因子生死簿」。
⭐ **读了那个文件自己的 docstring 之后，口径必须改**（`factor_graveyard.py:26-31` 逐字）：

> 「短线 alpha 收口（**总纲 ⑤ 裁定, 09-06**）：42 因子已证「短线规则交易扣费后 <=0」，
>  生死簿不再 observe、**直接显式关闭死因子 BUY**」
> 「**短线 alpha 已死，这是「承认短线不该做」的显式收口。**」

⇒ ⭐ **手写常量是【一次裁决】的产物 ⇒ 「设计如此」，⛔ 不是缺陷。**
⭐ 而且它**并非没有溯源** —— `:20-24` **逐条**写着六个源名各自的死因出处。

**订正后的口径**：

| | |
|---|---|
| ✅ **实测事实** | `DEAD_BUY_SOURCES` 是**手写 `frozenset`**；全仓**无任何代码往里 `add`** |
| ✅ **它的性质** | **总纲 ⑤（09-06 裁决）的显式收口产物** ⇒ **设计如此** |
| ⛔ **不是** | 不是缺陷、不是「没接线」、不是「断了」 |
| ⚠ **悬着的设计问题** | 将来若有**新因子**被证伪 ⇒ **只能靠人手工改这个常量**（⚠ 这是要**提问**的，⛔ 不是要报缺陷的） |
| ⚠ **账本 `:287` 记的缺口是另一件事** | 引 `factor_registry.py:4/30` 逐字「`DEAD_BUY_SOURCES`（**只有挡不挡，无「为什么/谁/何时」**）」⇒ 缺的是**结构化溯源**，⚠ **已立项且已给做完判据**（6 族名各需 ≥1 条 `factor_interventions` 行） |

⇒ ⭐⭐ **本文件三轮自纠，抓到的是同一个病的三个面**：
① 没回查 ⇒ 把已立项的当新发现；② 只查一个面 ⇒ 把设计当缺陷；
③ 没读工件自己的 docstring ⇒ **把【裁决产物】当缺陷**。
⚠ **三次都指向同一句话：我读到的，被我当成了「它就是这样」。**
（同族：[[work-style-read-artifact-own-rules]] · [[work-style-list-domain-files-before-grep]]）

---

## 七、⛔ 结论：本文件**不报缺陷**（重新表述）

⚠ 三轮自纠之后，**原先三处「⛔」全部不成立**。**诚实版结论**：

| 层 | 诚实措辞 |
|---|---|
| 策略权重 / 归因 / 守护对账 / 因子 PnL | ✅ **通**（实测有读者、有下游） |
| 因子生死簿 | ⚠ **手工收口的裁决产物，设计如此**；⭐ **要问的设计问题**：新死因子**靠人手改常量** —— ⚠ **「要不要自动化」是待裁问题，⛔ 不是缺陷** |
| 因子复活登记 | ✅ **零 importer 是【审计已记的事实】**（`P3-CENSUS.json`）⇒ 有据可依，⛔ 不是我的发现 |
| LLM 置信度 | ⚠ **只有 1 个调用点**（`orchestrator.py:1995`）—— ⚠ **这是计数事实，⛔ 我没查它「应该有几个」** ⇒ 不报缺陷 |
| 执行质量 | ✅ **设计如此**（半自动人工录入 + 纸面盘无滑点建模）⇒ ⛔ 不是缺口 |

⭐ **本轮真正可交付的，只有这一条**（且它是**问题不是缺陷**）：
> **反馈回流的【粒度】与闸的【粒度】不匹配** —— `perf["momentum"]` 是**聚合策略级**，
> 而生死簿是**来源级**（6 个源名）；中间**没有**「来源级 PnL → 来源级闸」的边。
> ⚠ **这条我标【未核】**：我没验证「本仓是否需要、是否已设计」。
