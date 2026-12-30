# 因子 → 决策接线审计：有效因子没进链，死因子霸占信号

> 2026-09-06。回答「直接证明有效的因子，到底有没有参与到信号输入/决策」。结论先行：
> **没有。** 已证明有效的因子（红利低波/打新/逆回购/恐慌极值反向）一条都没接进「信号→决策」；
> 真正在跑自动交易的两条信号链，用的全是**已证伪**的因子。这是比「没有 alpha」更麻烦的问题——
> 系统现在真正在做的自动交易，是基于已经证明无效的信号在跑。

> ⚠⚠ **2026-10-02 就地订正（⚠ 本文是【2026-09-06 快照】，⛔ 不是当前状态；原文一字未删）**
> —— 本文被 `src/agent/factor_graveyard.py:3` 当**背景**引用，读它的人会以为缺口全在 ⇒ 就地标状态：
>
> · **缺口 5「没有生死簿闸门」⇒ 闸门【已落地并生效】**：`factor_graveyard.block_dead_buys()`，
>   `trading_daemon.py:23` import · `:1298` 调用 · `FACTOR_GRAVEYARD_RECORD_ONLY = False`
>   （2026-10-01 账本 `U3` 口径收窄后生效）· `pytest tests/test_factor_graveyard_blocks_dead_buys.py` **24 passed**。
>   ⚠ **但只闭了一半**：闸门的数据源是**手写 `frozenset DEAD_BUY_SOURCES`（6 个族级名）**，
>   机读生死簿 `reverify_factors.json` **仍无任何运行期消费者**（本文件 `:67` 的**缺口 6 因此仍未闭**）
>   ⇒ 见账本 `#213`（⭐ **类登记，⛔ 未立项**）· `#152`（三处死因子记录不一致、无同步）。
> · **缺口 1 · 2 · 3 ⇒ 2026-10-02 逐条复测【仍成立】**（⚠ 不是转述，是当场 grep）：
>   ① `value_investing` 全仓唯一信号生成点仍是 `orchestrator.py:2795` 那条手工 `confidence=0.35`（行号已从 `:2508` 漂到 `:2795`）；
>   ② `size` 在 `signal_engine`/`hunter_strategy` 命中 **0**，`trading_daemon` 那 3 处全是英文 `position size` 散文（`:49 :167 :1805`）；
>   ③ `panic_extreme` 在 `trading_daemon`/`simulation`/`hunter_strategy` 命中 **0**。
> · **缺口 4（执行轨 vs 纸面轨两本账）= ⚠ 2026-10-08 已核【未闭】**：⭐ 模块**已实现**
>   （`src/agent/unified_reconcile.py`，自述 "Part B"，只读视图）**但 0 调用者** —— 两条通路：
>   ① 全仓 grep（排 `.pyc`/`docs/`/自身）只命中 `.claude/skills`·`logs/tmp`·`.git/index`；
>   ② `scheduler.py` / `web_server.py` / `main.py` 命中 **0**。⚠ 且这条**早已登记**于
>   `docs/capability-map.md:233`（「0 调用者 / 无调度器」，⛔ 非新发现）⇒ ⭐ **实现 ≠ 部署**。
>   ⚠ 附带：本文件 §四那条 **「路线 B」不在账本里**（全账本 grep `unified_reconcile` = 0 行）
>   ⇒ 它只是本文件里的一行，⛔ 不在任何自动通路上。

---

## 一、两条自动交易信号链，用的全是死因子

### 1.1 盘中唯一自动下单路径：`trading_daemon` → `HunterStrategy`

| 层 | 用到的因子 | 生死 |
|---|---|---|
| 活跃池 `build_activity_pool` | amount(成交额) / turnover(换手率) / change_pct(当日涨跌) | ❌ 量价技术因子，21 死 |
| 动量/超跌 `detect_signals` | 5 分钟速度 / **量比 vol_ratio** / RSI | ❌ 量比=流动性幻觉、动量=已证伪 |
| ML 信号 `predictor.generate_signals` | 分钟/日线模型 | ⛔ 已下线返回空（`ml/predictor.py:25-36`） |

关键行：`trading_daemon.py:272`（`self._hunter = HunterStrategy()`）、`:765`（`build_activity_pool`）、
`:887`（ML 信号，模型已下线故恒空）。**`size`/市值/红利/估值因子在整个 daemon 里一次都没被引用。**

### 1.2 盘后 `orchestrator` → `SignalEngine`(4层) + `Strategist`(13策略)

- 4 层信号（`signal_engine.py:50/100/124/164`）= momentum(change_pct+量比) / anomaly(异动) /
  chart_math(形态) / ai_forming(突破形态)——全是形态/异动/量比，已证伪（LMW 形态=异动马甲）。
- **act 阶段盘后自动跳过**（`orchestrator.py:344-346`）→ 这条链产出的 BUY 建议**在自动化路径里永不执行**。
  它只是「休眠路径」，真正上桌的只有 daemon 的 HunterStrategy。

---

## 二、有效因子在一条平行执行轨（绕过决策）

| 活口 | 位置 | 进信号/决策了吗 |
|---|---|---|
| 红利低波 | `dividend_lowvol_selector.py` → `execution_pipeline.py` | ❌ 日历触发（月末/季度），非信号 |
| 打新 | `ipo_reminder.py` → `execution_pipeline.py`(run_premarket) | ❌ 日历触发(盘前) |
| 逆回购/货基 | `cash_manager.py` | ❌ 确定性现金管理 |
| 恐慌极值反向 | `panic_extreme.py` → `orchestrator` | ⚠️ 只进**提醒级**，喂给 LLM 判断，不触发交易 |

`execution_ledger.py:5` 自述：「**不需要因子/策略/投票/LLM**」，是「日历触发」不是「信号触发」。
它是**绕开决策的平行轨**，产出**人工复制的真金指令日报**，与纸面账户是两本账
（`execution_ledger.py:54` `ACCOUNT_NAME="execution_track"`）。

---

## 三、六个缺口（「还有很多」）

1. **「13 策略投票」实际是「4 策略投票」。** `value_investing` / `mean_reversion` / `event_driven` /
   `trend_following` / `risk_control` / `confidence_calibration` 六个槽位有权重、有 regime 调整、有 decay，
   但**没有任何代码生成这些 `strategy_name` 的信号**（`value_investing` 只在 `orchestrator.py:2508`
   手工塞一条 `confidence=0.35`）。而那 4 个真信号源全死。

2. **最该承载 size/估值/红利的「价值投资」「均值回归」槽位是空的。** `size`（唯一双 regime 稳健的 β）
   在 `signal_engine`/`hunter_strategy`/`trading_daemon` 里零引用。这解释了「42 因子全死」却没影响交易——
   **信号链用的根本不是那 42 个被检验过的因子。**

3. **恐慌极值反向（唯一真信号）接在死链的提醒层。** 回测证明恐慌后 20 日 +1.31%（无条件基线 +0.31%，4.2×），
   但只作「提醒级」喂 orchestrator 的 LLM，而 orchestrator 盘后 act 跳过 → **从未触发过一次自动买入**。
   `trading_daemon` 里 grep 不到 `panic_extreme`。

4. **执行轨 vs 纸面轨两本账，互不对账。** 「红利低波 Sharpe 0.62」和执行账本盈亏是两套东西。

5. **已证伪因子没有「生死簿」闸门挡它回流。** 量比/动量/形态/异动仍活跃在 daemon 信号里——
   正是上轮剖析说的「证伪结论没回流成规则」。
   ⚠ **2026-10-02：本条已【半闭】** —— 闸门已落地生效（见文首订正块）；⚠ **未闭的一半 = 数据源仍是手写清单**。

6. **（隐含）研究轨的证伪结论与决策轨零耦合。** 生死簿数据（`reverify_factors.json`）已开源、
   却没有任何运行时代码读它。

---

## 四、四条路线（用户 09-06 拍板，全部要做）

| # | 路线 | 风险 | 依赖 |
|---|---|---|---|
| A | **因子生死簿闸门**：机读黑名单挡死已证伪因子 | 低（纯过滤，不新增信号） | 无 |
| B | **执行轨并进统一对账**：execution_track 与 paper 合成一本账 | 低（只读对账报告） | 无 |
| C | **有效因子接进信号源**：size/估值/红利填 value_investing/mean_reversion 空槽 | **高**（改信号，须先过 10 闸门回测） | 先 A，再回测 |
| D | **记录文档**（本文件） | 无 | 已完成 |

实施顺序：**D（本文件）→ A → B → C**。C 必须遵守「均回测驱动」：先让 size/估值/红利
在 `factor_backtester` 10 闸门下跑通（现已知 size=β、估值=死、红利=防御β），**只有过了闸门
的那部分才允许进信号源**，否则宁缺毋滥。

---

## 一句话总结

**证明有效的，被隔离在一条不触发交易的执行轨里；被证伪的，反而霸占着唯一的自动交易信号链。**
自动交易当前在做的事，等于「用已判死的信号下单」；真正有价值的部分（红利/打新/逆回购/恐慌反向）
反而没有一条路能自动影响决策。
