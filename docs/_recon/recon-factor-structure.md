# 因子层侦察报告：`只能挖一侧` + 整套层结构现状

> 侦察员只读报告。完成时刻 **2026-09-24**（本会话）。所有数字**现测**，命令随附。
> ⛔ 本报告不改任何代码/数据；唯一写入 = 本文件。DB 一律 `mode=ro`。

---

## ① 判因（先给结论）

### A. 「只能挖一侧」现在的真实形状 = **引擎双侧 / 实作严格单侧 / 判决单侧正向**

三件事必须分开，混起来就会答错：

| 层 | 双侧? | 证据 |
|---|---|---|
| **回测引擎**（`_backtest_series`） | ✅ **真双侧** | `direction ∈ {"high","low"}`，实现对称（`:1191-1194`）。默认 `"high"`，**无任何地方强制** |
| **方向登记**（`FACTOR_DIRECTION`） | ✅ **44/44 全登记** | 现测 `high 28 / low 16`；完整性守卫 `check_direction_complete()` → `[]` |
| **实作**（历史上跑过的回测） | ❌ **0 个因子测过两侧** | **2,590 行 / 11 个 JSON 库 / 36 个因子 → 双边因子 = 0**；`factor_hypotheses` 14 因子 → 双边 = 0 |
| **判决**（`_verdict`） | ❌ **单侧正向** | gate1 要 `excess > 0` 且 gate2 要 `net > 0 且 net_t >= 2`（`:961,:966-968`）⇒ 「避开的尾巴很差」这类**只能判 FAIL**，信息无处计价 |

**⇒ 直接回答 lead 的判据「同一个因子能不能同时挖高分买入和低分买入两侧」：**
**能。** `direction` 是合法参数、值域 `{high, low}`、默认 `high`、**无强制点**、两侧实现对称。
但**从来没有一个因子真的被两侧挖过** —— 不是被禁止，是**没人跑**。

**⚠ 这不是"遗漏"也不是"设计如此"，是第三种：能力已就位、调用面单侧。**
方向的来源是**人工经济先验**（`FACTOR_DIRECTION` 逐条手写），不是**搜索出来的**。
⇒ 「能不能挖另一侧」= **能，但要人去 CLI 传 `--direction low`**；管线**从不自动扫两侧**。

### A-补. 三条**残留的单侧约束**（这是真正的「一侧」还剩下的地方）

1. **判决层单侧正向（最重要）** —— 这正是用户**永久批评②**（「只认正向选股为活 ⇒ 一概归死」）。
   项目**知道**这件事但**没有计价物**：`sector_rel_ret` 的描述逐字写「价值=负向过滤器…**非正alpha源**」
   （`factor_library.py:628`、`factor_registry.py:109`），而 registry 状态是 **`dead`**。
   `docs/evidence-20260920-researched-factors-current.md:111` 逐字：「按用户永久批评②，**反向必须单独计价**」。
   **⇒ 至今没有实现「反向计价」这个对象。**
2. **研究员显式封另一侧** —— `factor_researcher.py:305-307`：同 `(factor, params)` 若方向相反，
   直接判「**疑似翻方向救活失败结果**」拒收；prompt 同款（`:460`）。**这是双向的**（谁先提谁占位），
   但实际效果 = 一个 `(factor, params)` **永久锁死在先提的那一侧**。
   ⚠ **实测该守卫从未触发过：`rejected@res:A4` = 0 行（17 行里 0 行）** ⇒ 目前**不是**约束源，
   但它是**硬编码的单侧锁**。
3. **生成器一次只挖一侧** —— `scripts/run_factor_generation.py:29` `--direction` 默认 `high`，
   **整批一个值**；要两侧必须人跑两遍。

### B. 整套层结构：**研究侧满、决策侧空**

**最关键的一条：`factor_library` 在决策链里 0 消费者。**
`grep -rln "factor_library" --include=*.py src/` → **12 个文件，全部是研究/审计/回测侧**。
`trading_daemon` / `orchestrator` / `signal_generator` / `hunter_strategy` / `execution_pipeline` / `panic_rebalance`
—— **逐个 `grep -c` 全 = 0**。

唯一的 2 个 `wired` 因子（`panic_extreme`、`dividend_lowvol`）**走的是另外的模块**
（`src/analysis/panic_extreme.py`、`src/agent/dividend_lowvol_selector.py`），
**不经过 `factor_library`** ⇒ 这是**平行 keyspace**，不是「因子库接线成功」。

### D. 数字（现测，一次说清）

| 量 | 实测值 | 怎么测的 |
|---|---|---|
| `FACTORS` | **44** | `import fl; len(fl.FACTORS)` |
| `FACTOR_DIRECTION` | **44**（`high 28 / low 16`） | 同上 + 计数器 |
| 缺方向登记的因子 | **0**（`[]`） | `fl.check_direction_complete()` |
| registry 行数 | **46** = `dead 28 + observing 5 + untested 11 + wired 2` | SQL `GROUP BY state` |
| **`live`** | **0** | 同上（`live` 一行都没有） |
| 44 个 FACTORS 的状态 | **28 dead + 5 observing + 11 untested**（= 44） | 集合差 |
| `wired` 2 个 | `dividend_lowvol` / `panic_extreme` —— **都不在 FACTORS 里** | 名字比对 |
| `factor_hypotheses` | **17 行，全 `rejected@*`；approved/survived = 0** | SQL `GROUP BY status` |
| `rejected@res:A4`（作弊闸） | **0** ⇒ `_screening` 从未触发 | SQL count（+ `LIKE '%方向%'` = 0） |
| 生成器产出 | `generated_factors/survived/` = **0 文件**；`rejected/` = 11 文件；audit 11 行，末条 **09-12 22:57** | `ls` + 读 jsonl |

**⇒ 记忆里的矛盾数字定案：44 是对的**（`33` / `28` / `11` 都是旧快照；`11` 是 `untested` 那一档，不是全量）。

---

## ② 逐项 `文件:行号` + 何时用什么命令读的

| # | 位置 | 读到的内容 | 我用的命令/时刻 |
|---|---|---|---|
| 1 | `src/agent/factor_backtester.py:1191-1194` | `if direction == "high": mask = rk >= 1-selection / else: rk <= selection` —— **两侧对称实现** | `Read` offset 1110 limit 130 |
| 2 | `:1116-1120` | 签名 `direction: str` 是**必填位参**（无默认值）；`backtest()` 才给默认 `"high"` | 同上 |
| 3 | `:1400-1407` | `direction: str = "high"`；docstring 逐字「'high' 做多因子高值组(动量), 'low' 做多低值组(反转)」 | `Read` offset 1390 limit 140 |
| 4 | `:1431-1432` | `backtest_generated(direction="high")` —— 生成路径同款双侧 | 同上 |
| 5 | `:1494-1502` | `backtest_composite` 唯一**自动取另一侧**处：`direction="high" if w == 1 else "low"`（仅为对齐权重符号） | 同上 |
| 6 | **`:938-997` `_verdict`** | **gate1 `te_ex > 0 and abs(te_t) >= 2`；gate2 `net > 0 and net_t >= 2`** ⇒ **单侧正向判决** | `Read` offset 938 limit 125 |
| 7 | `src/agent/factor_library.py:1041-1067` | `FACTOR_DIRECTION` 全表，逐条手写 | `grep -n -A 60 FACTOR_DIRECTION` |
| 8 | `:1075-1077` | `check_direction_complete()` 完整性守卫（非恒真：FACTORS 44 ⇒ 有可测人口） | 同上 |
| 9 | `:483` | 「按用户永久批评②**反向必须单独计价**，不能被 `dead` 一并埋掉」 | `Read` offset 455 limit 60 |
| 10 | `:628` | `sector_rel_ret` 描述：「价值=负向过滤器…**非正alpha源**」 | `grep 单边\|负向` |
| 11 | **`src/agent/factor_researcher.py:305-307`** | `if p_["params"]==p and p_["direction"]!=d: return False, "仅方向相反…疑似翻方向救活失败结果"` | `Read` offset 265 limit 60 |
| 12 | `:266-276` | `_screening` docstring 逐字列「**方向翻转救活**：同因子+同参，反方向(high 失败改 low)」为**结构级作弊** | 同上 |
| 13 | `:596-608` | `_screening` 拦截**确实落库**（status = `ST_REJECT_A4`）⇒ 「0 行」= **真没触发过**，不是没记录 | `Read` offset 576 limit 40 |
| 14 | `:460` | prompt 逐字「不要翻方向救活失败结果」 | `Read` offset 450 limit 30 |
| 15 | `:243-263` `_load_past` | 取历史**不带 status 过滤** ⇒ 该守卫**不看原侧是 PASS 还是 FAIL**（单向守卫） | `Read` offset 243 limit 25 |
| 16 | `scripts/run_factor_generation.py:29` | `--direction choices=["high","low"] default="high"` ⇒ **整批一个方向** | `grep -n add_argument` |
| 17 | `src/agent/factor_generator.py:303-309` | `__init__(direction="high")` 存成实例属性，**不是搜索维** | `grep -n direction` |
| 18 | `src/agent/factor_registry.py:15-33` | 五状态语义 + **逐字自陈 `factor_registry.state` 无行为消费者** | `head -30` |
| 19 | `src/agent/factor_graveyard.py:33` | `FACTOR_GRAVEYARD_RECORD_ONLY = False` ⇒ **真挡**（非 record-only） | `grep -n -A 6` |
| 20 | `src/agent/trading_daemon.py:23` | `from src.agent.factor_graveyard import block_dead_buys` ⇒ **已接线且生效** | `grep -rn graveyard src/` |
| 21 | `src/agent/orchestrator.py:813-816` | `panic_extreme` 接在 orchestrator 分析段 | `grep -rn panic_extreme` |
| 22 | `src/agent/execution_pipeline.py:35` | `dividend_lowvol_selector.rebalance_plan` 接在执行轨 | `grep -rn dividend_lowvol` |
| 23 | `docs/effective-factor-wiring.json` | `asof: 2026-09-07`，结论逐字「**截面 alpha 信号源: 无**」；**静态快照不随时间更新**（见 `:18` 自述） | `head -40` |

---

## ③ 证据（复现命令逐条）

### 证据 1 —— 双侧能力存在且完整
```python
import sys; sys.path.insert(0,'.')
from src.agent import factor_library as fl
len(fl.FACTORS)                      # -> 44
len(fl.FACTOR_DIRECTION)             # -> 44
fl.check_direction_complete()        # -> []          (非恒真:FACTORS=44 有可测人口)
# direction 分布 -> {'high': 28, 'low': 16}
```

### 证据 2 —— **实作严格单侧（三条独立通路，全部 0）**
```
通路① scripts/_split07_rerun_results.jsonl   : n=10  → 双边因子 0 / 单边 10
通路② scripts/_nw_t_rerun_results.jsonl      : n=99  (33 个 factor×direction) → 双边因子 0 / 单边 33
通路③ scripts/_pbo_distribution.jsonl        : n=12  → 双边因子 0 / 单边 12
通路④(全仓扫)11 个 json/jsonl, 2,590 行, 36 个因子 → **双边因子 = 0**
通路⑤(SQL, 另一介质) factor_hypotheses: 14 个因子 → **双边因子 = 0**（high 9 / low 5）
```
⚠ 通路 ④ 是「逐对象扫」不是抽样；通路 ⑤ 换了介质（DB vs 文件）⇒ 结论不是单通路产物。

### 证据 3 —— 判决层单侧（无「反向计价物」）
- `_verdict` gate1/gate2 要求 `excess>0` / `net>0`；`narrow_note` 也只对**正向**窄通道开。
- 全仓 grep `负向\|negative_filter\|avoid`（不含 `negative_claim`）→ **无任何「负向计价」实现**；
  命中的只有 `attribution.analyze_avoided_losers`（**交易归因**，不是因子计价）。
- `docs/evidence-20260920-researched-factors-current.md:109-112`：4 个方向反因子「反向更强」
  ⇒ 逐字「**反向必须单独计价**，不能被 `dead` 一并埋掉」。
  **⇒ 这是需求已写、实现为空。**

### 证据 4 —— 决策侧 0 消费者
```
grep -rln "factor_library" --include=*.py src/   → 12 文件(全研究侧)
grep -c  "factor_library" <决策链 6 文件>         → 全部 0
```

### 证据 5 —— 生成闭环空转
```
ls generated_factors/survived/  → 0 个文件
ls generated_factors/rejected/  → 11 个 .py
generation_audit.jsonl          → 11 行, verdict ∈ {FAIL, None}, 末条 ts 2026-09-12T22:57
```
⇒ **09-12 之后没再跑过**（12 天）；且 audit 行里**没有 `direction` 字段**（keys 实测无它）
⇒ 生成侧「挖了哪一侧」**连记录都没有**。

---

## ④ 未核清单（明确标出，不当结论用）

1. **用户原话「因子之前只能挖一侧」的出处我没找到。** 全仓 `grep 只能挖/只挖/一侧` 在 `docs/`+`code`
   均**未命中**该表述（命中的 `单边` 多是成本/统计用语）。⇒ 我**不能确认**用户指的是上面哪一层。
   我把三种可能形状（引擎/实作/判决）都测了，**结论不依赖猜中他的原意**。
2. **`factor_pnl_tracker` 的运行时状态未核** —— 只读到 `web_server.py:2715-2748` 有 `rebuild/deadzone` 子进程入口，
   **没有**验证它今天真的在跑、表里今天有没有新行。（要核：`SELECT max(date) FROM factor_pnl*`。）
3. **`_verdict` 的「负向」是否在别处被补偿** —— 我只扫了 `src/agent/*.py`；
   `scripts/` 下的 `v3_*` / `_seal_cost_adjusted.py` 等「只做多负」脚本我**只读了 docstring 与 head**，
   未逐个确认它们是不是一套**事实上的反向计价**。
4. **`generated_factors/rejected/` 11 个 .py 的失败原因**未逐个读（只读了 audit 汇总）。
5. **`param_tuner` 实际被谁以什么 direction 调用**未全量枚举（只确认了签名支持 `directions: dict`）。
6. **09-24 对 `factor_generator.py` 的未提交改动**（`git status` 显示 ` M`）**未审** ——
   它与本问题是否相关我没读 diff。
7. **`factor_flip.py` / `factor-flip-abc-rules.md`** 的「翻转」是**重测口径**概念
   （同口径旧值→新值跨阈值），**与「多空一侧」无关** —— 我确认了它属于另一议题，**未深读全文**。

---

## ⑤ 我认为 lead 判断可能有问题的地方

1. **⚠ lead 的前提「因子之前只能挖一侧」在代码里找不到依据 —— 更准确的说法是「能挖但从未挖过」。**
   `direction` 是**必填位参**、值域双侧、**无强制点**。所以若任务书是「核实这个限制是否已解除」，
   答案是**它看起来从来不是硬限制**（至少 09-15 基线快照起就不是）。
   ⇒ **建议 lead 回问用户**他记的是哪一层，否则我会对着一个不存在的前提写建议。

2. **⚠ lead 说「IC 是双侧对称的，所以回测可能已经在双侧评估」—— 这句在本项目里要改写。**
   IC 确实由 `_spearman(g["f"], g["fwd_ret"])` 算出、**符号对称**（`:1201`），
   但 **`ic` 只进 `_summ` 的 `ic_ir` 报告项，不进 `_verdict` 任一闸门**。
   ⇒ 「IC 双侧」**不能**推出「回测已在双侧评估」—— 判决用的是**单侧组合超额**。
   这个 ⚠ 提醒的方向是对的，但结论要反过来。

3. **⚠ 「接线 ≠ 生效」这条 lead 提醒**：我量到的**恰是另一半** ——
   `panic_extreme` / `dividend_lowvol` **真生效**（进了 orchestrator / execution_pipeline），
   而**研究侧 44 因子一个都没接线**。所以本项目的问题**不是**「接了线没生效」，
   而是「**研究产能全部堆在无消费者的层**」。⚠ 这两者要分开报，否则会误导成「把线接好就行」。

4. **⚠ 关于「0 存活」**：lead 转述的「LLM 生成至今 0 存活」**成立**（`survived/` 0 文件），
   但更硬的一条是 **它已经 12 天没跑了**（末条 09-12 22:57）。
   ⇒ 「0 存活」可能部分是**没运行**的结果，不是**跑不通**的结果。⚠ 这两个结论动作完全不同。

---

## 附：层 → 文件 → 职责（现状图）

| 层 | 文件 | 职责 | 接线状态（实测） |
|---|---|---|---|
| **L0 积木** | `factor_library.py` | 44 原子因子 + `FACTOR_DIRECTION` + 单位表 | ✅ 完整（44/44 有方向） |
| **L1 审判台** | `factor_backtester.py` | `_backtest_series`→`_finalize`→`_verdict`：11 闸（DSR/PBO 软/置换/覆盖/缺失/契约/容量/中性化/regime/NARROW/成本） | ✅ 存在；**判决单侧正向** |
| **L2 生成** | `factor_generator.py` | LLM 写码→沙箱→未来函数→新颖性→`backtest_generated` | ⚠ **12 天未跑**，survived=0，audit 无 direction 字段 |
| **L3 研究员** | `factor_researcher.py` | LLM 提假设→A1-A5 反作弊→落 `factor_hypotheses` | ⚠ 17 行**全 rejected**；作弊闸 0 触发 |
| **L4 登记簿** | `factor_registry.py` + `factor_registry` 表 | 五状态单一事实源 | ⚠ **0 live**；自陈**无行为消费者** |
| **L5 观测** | `factor_pnl_tracker.py`（16:05） | record-only 追踪 5 观察因子 | ⚠ **未接线**（未核是否在跑） |
| **L6 组合** | `composite_definer.py` / `combination_search.py` | 组合定义 + `drop_one_marginal` | ✅ 研究侧自洽；⚠ 无决策消费者 |
| **L7 环境分解** | `factor_env_map.py` / `regime_invariance.py` | 干预轴 / regime 分面（诊断） | ✅ 诊断；⚠ 无决策消费者 |
| **L8 约束审判** | `constraint_judge.py` | 6 闸 + PBO 软闸 + `gate5_signflip` | ✅ 研究侧 |
| **L9 生死簿** | `factor_graveyard.py` | 挡已证伪 BUY 源 | ✅ **真生效**（`RECORD_ONLY=False`，接 `trading_daemon:23`） |
| **决策链** | `trading_daemon` / `orchestrator` / `signal_generator` | 选股 → 决策 | ⛔ **0 引 `factor_library`** |

**⇒ 断点只有一处，但它决定了整层的性质：L0–L8 产出 → L9/决策链之间没有桥。**
唯一的两条真实通路是**旁路**：`panic_extreme`（时机）与 `dividend_lowvol`（配置），
**都不在 `factor_library` 里**。

---

## 附：给「要不要改」的建议（每条附现象 + 证据 + 强度）

| 强度 | 建议 | 现象（证据） |
|---|---|---|
| **强** | **补「反向/回避」计价物** —— 给 `_verdict` 加第三种判决（或独立出口），把「只差方向和号」的因子记为**回避候选**而不是 `dead` | 需求已写死（`factor_library.py:483`、`evidence-20260920:111`「反向必须单独计价」）；实现为空（全仓 grep `负向\|avoid` 无实现）；`sector_rel_ret` 真信号被记为 `dead`（描述里自己写着「非正alpha源」） |
| **强** | **先决定「两侧要不要搜」再动代码** —— 若搜，必须同时抬 `DSR_N_TRIALS`（`factor_backtester.py:981`）把 T 翻倍计入 | 现测 **0/36 因子测过两侧**；`_increment_trial_count()` 每条假设计一次 ⇒ 搜两侧 = 搜索空间×2 = 假阳性率上升 |
| **中** | **`_verdict` 单侧闸门补第二判据**（`excess<0 且 |t|>=2` → 「负向显著」而非无声 FAIL） | `:961,:966-968` 现为单向；这正是 `work-style-one-sided-assertion-blind-to-loosening` 的形状 |
| **中** | **`_screening` 的方向锁要么删、要么按 status 分叉** —— 现在 `_load_past` 不过滤 status（`:243-263`）⇒ 原侧 PASS 时也锁死镜像 | 该守卫**从未触发**（`rejected@res:A4`=0）⇒ 删它无实测损失；留着则是无收益的单侧锁 |
| **弱** | 生成器 `--direction` 加成可多次/**两侧**，并把 `direction` 写进 `generation_audit.jsonl` | audit 11 行的 keys 实测**无 direction** ⇒ 生成侧「挖了哪侧」无记录 |
| **⚠ 不建议** | ⛔ **不要**「把研究侧因子接进决策链」 | `effective-factor-wiring.json` 结论逐字「截面 alpha 信号源: **无**」；`live`=0。接线 = 接 β/死因子自欺（该项目已有此教训） |
