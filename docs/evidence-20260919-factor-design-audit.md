# 证据 · 因子子系统「设计/结构层面」审计 + 权重设计与部署路径建议（2026-09-19）

> **范围**：按 `docs/factor-system-0-8-layer-audit-20260916.md` 的 0–8 层框架，审「**设计/结构**」缺陷
> （接口/契约缺失、建了没接线、同一逻辑两处实现），并回答**权重设计**与**部署路径**两问，
> 附**外部学习**（GitHub / 科研 / 反爬）。
> **本文件不含任何源码改动、不含任何生产库写操作。** 所有命令为只读。

---

## §0 方法与诚实边界（**先读，决定哪些数能用**）

### 0.1 标注约定

| 标记 | 含义 |
|---|---|
| **【实测】** | 本次会话跑出的数字，附命令与原始输出 |
| **【代码事实】** | 读源码得到的事实，附 `文件:行号` |
| **【转述】** | 来自记忆库 / 项目文档 / 外部资料，**本次未复算** |
| **【推断】** | 由实测或代码事实推出的结论，**未经独立验证** |

### 0.2 本次会话的只读手段

| 手段 | 说明 |
|---|---|
| `scripts/_probe_turnover_corr_readonly.py` | 新建只读探针 #1（换手率 + 冗余结构）。`market_data.db` 以 `mode=ro` URI 打开；**不调** `bt.backtest()/_finalize()`（会写全局 `factor_trial_count.json`）；只调 `factor_library.compute_factor` 与 `factor_backtester._add_calendar_aligned_forward`（纯函数）。数据窗口 = `stock_daily_qfq` 全史（11,170,344 行 / 5,810 只 / 2016-01-04~2026-09-18）。支持 `--from-cache`（复算用临时 pickle，写在 `%TEMP%`，**不在仓库、不在 DB**）|
| `scripts/_probe_corr_caliber_readonly.py` | 新建只读探针 #2（两套相关口径对照）。**独立实现**（向量化 `groupby(date).rank` + `STEP=5` 抽样），与探针 #1 的冗余数**互为交叉校验**（两实现结果一致：6.02/11、2 对 `|rho|≥0.7`）|
| 生产库只读查询 | `sqlite3.connect("file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro", uri=True)` |
| 源码阅读 | `Read`/`Grep`，零修改 |

**副作用核查**：探针运行前后 `<EXCLUDED_DATA_ROOT>/database/factor_trial_count.json`
mtime 恒为 `2026-09-19 01:02`（值 `{"trial_count": 396}` 未变）⇒ 零副作用 ✓

### 0.3 ⚠ 探针的**诚实边界**（第一版被自己的标定闸拦下过）

第一版探针试图复刻 `_load_qfq` 的全部 11 张表装载链 → **标定 FAIL**：
`smart_analyst` 缺 `analyst_score` 派生列、`dt_inst_net h5` 复算 **4.1920%** vs 文档 **3.8352%**（偏差 9.3%）。
差异来源是我裁剪了装载窗口而文档锚点是全历史 —— **这正是本项目已复发多次的「重实现漂移」**
（`reverify_factors.py` 已因此栽过一次）。⇒ 第二版改为**不重实现任何东西**：
只装载 `stock_daily_qfq` 一张表（SELECT 列与 `_load_qfq:358-361` 逐字一致），因子计算全部走
`factor_library.compute_factor`，覆盖率定义逐字照抄 `_backtest_series:1136,1139`。

**代价（必须说清）**：我测量时 `FACTORS` = **33**，其中只有 **11 个**只需这张表。剩下 22 个需要
事件表 / 财务表 / 研报表 / 行业表，本探针**不覆盖**。
⇒ **本探针全部结论的适用域 = 「量价技术族 + 估值族 + size」，对「机构事件稀疏族 / 基本面族 / 研报族」不外推。**

**⚠ §0.6 的追加影响（`223d823` 之后）**：`FACTORS` 由 33 → **44** 之后，新增的 11 个里有
**5 个只需本探针已装载的 `stock_daily_qfq` 列**（【实测】核 `inputs`：

| 因子 | `inputs` |
|---|---|
| `idio_vol` | `['change_pct']` |
| `idio_skewness` | `['change_pct']` |
| `max_ret_20` | `['change_pct']` |
| `updown_vol_ratio` | `['volume','change_pct']` |
| `amihud_illiq` | `['change_pct','amount']` |

⇒ **本探针的方法对这 5 个同样适用**，但 **我未重跑** ⇒ 本文的**换手率 / 相关矩阵 / 有效独立数
（11 个因子）不含这 5 个**，其中 **含本项目测到的最强信号 `idio_vol`**。
**凡引用这些数处，须视为「对原 11 因子成立」**。剩 6 个（`accrual_proxy`/`asset_growth`/
`equity_growth`/`current_ratio`/`quick_ratio`/`operating_margin`）用财务列，超出本探针域。

### 0.4 探针标定（**通过**，口径为「与文档 §3d 的分族计数对账」）

`docs/decision-coverage-floor-20260919.md §3d` 给出全 33 因子 × 3 h = 99 单元的覆盖率分布计数：

```
>=20% : 84/99     [5%,20%) : 9/99     <5% : 6/99
```

而 `<5%` 的 6 个单元与 `[5%,20%)` 的 9 个单元**逐个可点名**（同文档 §3d 表）：

| 区间 | 因子 × h | 单元数 |
|---|---|---|
| `<5%` | `smart_analyst`(×3) 3.08% · `dt_inst_net`(×3) 3.83% | **6** |
| `[5%,20%)` | `block_inst_net`(×3) 7.88% · `block_premium`(×3) 7.88% · `insider_net`(×3) 9.41% | **9** |
| `>=20%` | 99 − 6 − 9 | **84** ✓ 加总自洽 |

**本探针实测**（11 个因子 × 3 h = 33 单元，全部落在这 11 个因子上）：

```
>=20% 单元 = 33/33  |  <5% 单元 = 0/33
    ret              cov=  99.60%      rel_ret          cov=  99.25%
    turnover_avg     cov=  99.12%      turnover_zscore  cov=  98.48%
    vol_ratio        cov= 100.00%      close_pos        cov=  99.96%
    ret_vol          cov=  98.54%      gap              cov= 100.00%
    pe_ttm           cov=  81.62%      pb               cov=  98.51%
    size             cov=  99.11%
```

⇒ 这 11 个因子**全部属于文档的「>=20%」大簇**，实测 33/33 达标、0 个 <5% —— **与文档 84/99 / 6/99 的分族计数一致**，标定**通过**。

### 0.5 一条独立的方向性校验（**旁证探针的收益计算没写反**）

探针算出的 h=20 日均超额方向与 `DEAD_EVIDENCE` / `effective-factor-wiring.json` 的既有结论逐条一致：
`ret` **−0.93%**（量价技术 21 死）、`gap` **−0.81%**（跳空低吸=落刀）、`pe_ttm` **+0.02%**（估值全死）、
`pb` **+0.17%**（估值全死）、`size` **+1.61%**（小市值 β，【转述】记忆记 `+1.799%`，窗口/口径不同）。

### 0.6 ⚠ 审计期间上游变更（**状态代时长**，必须标注）

本审计**进行中**（2026-09-19 22:45:25），上游 commit **`223d823`**「因子库: 登记 11 个研究轨因子
(库外→FACTORS), 并修一致性守卫被下游击穿的缺陷」**改动了本审计的事实基**：

| 项 | 我测量时（~21:3x–22:2x） | 现在（22:45:25 之后） | 影响 |
|---|---|---|---|
| `factor_library.FACTORS` | **33** | **44**（+11 研究轨因子） | §A/§B/§D 里所有「33 因子」需读作「当时 33 / 现 44」 |
| `factor_backtester.DSR_N_TRIALS` | **33**（`:150`） | **44**（`:167`） | §B.4 的多重检验分母 |
| int 参数网格总组合数 | **869** | **880** | §B.4 |
| **`factor_backtester.py` 行号** | — | **+17 行平移**（中段插入） | **本文所有 `factor_backtester.py:NNN` 均为「现 HEAD `223d823` 版」**；team-lead 已抽验并纠正我 3 处，我已全量重验 |
| ★ **`factor_registry`** | 35 行（dead28/observing5/wired2） | **仍是 35 行** | ↓ 见下 |

**★ 由此产生一条新的、此刻仍在红着的缺陷（本次审计新增 W-7）**：

```bash
$ python -X utf8 scripts/check_summary_consistency.py
factor_library 原子因子 = 44
状态分布(原子) = live0 observing5 dead28  (合计应=44)
登记簿总数 = 35  (应= 44 + 2)

❌ 一致性检查 FAIL:
  - factor_library 有 11 因子未登记进 factor_registry: ['accrual_proxy','amihud_illiq',
    'asset_growth','current_ratio','equity_growth','idio_skewness','idio_vol','max_ret_20',
    'operating_margin','quick_ratio','updown_vol_ratio']
  - 原子状态加总 live0+observing5+dead28=33 != 44
```

**【实测，时刻 2026-09-19 23:3x】** ⇒ **`docs/evidence-20260919-factor-design-audit.md` §E.1 的建议
在 22:45 被采纳了（登记进库 ✅），但登记簿没跟着同步 ⇒ 项目自己的对账脚本此刻是 FAIL。**
这正是记忆 `finagent-factor-registry-sync` 记的那条**「seed() 手动收敛不自动，新增因子进
`factor_library` 后不会自动重跑」的**又一次复发**（**距上次修复 3 天**）。
**⚠ 我的「修法」表述经三次收敛**（①写「单行 seed」→ ②team-lead 说「不成立」→ ③team-lead 再订正自己「说太重了」）。
**定稿：`seed` 是系统文档化的默认处置且 09-16 有先例（那 5 个现已 5/5 补齐证据），但它修不好不变量 3。详见 §0.6.1 / §0.6.2。**

> ⚠ **诚实标注**：`223d823` 提交后**我未逐项复算** §A/§B/§D 里依赖 `FACTORS` 基数的结论
> （如「33 因子库 0 强 OOS」）。**凡引用那些数字处，须视为「对 33 因子版成立」**。

#### 0.6.1 ⚠ W-7 的「修法」：**`seed` 是系统设计的默认处置（有先例）**，但它**修不好不变量 3**

> **三次表述的收敛过程（留痕，防再漂）**：
> ① 我先写「修法单行 = `seed`」→ ② team-lead 指出「不成立」，我**独立复现**后撤回 →
> ③ **team-lead 再订正自己：说「不成立」是过强的措辞**（他漏查了 `dead` 的双重语义与 09-16 先例）。
> **⇒ 正确表述在下面这一版；①②都不准。** 我按 `work-style-flip-needs-verdict-impact` 的口径变更纪律记全过程。

**【实测】`seed()` 的实际效果**（临时代理库 + 只读拷出，**生产库零写**；方法按
`work-style-guard-must-fail-on-known-bad`）：

```
临时代理库: %TEMP%\_sc_probe_seed.db   (从生产库 mode=ro 拷出 factor_registry/factor_interventions)
  拷贝前: [('dead', 28), ('observing', 5), ('wired', 2)]
  seed() 返回: {'live': 0, 'observing': 0, 'wired': 0, 'dead': 11}
  拷贝后: [('dead', 39), ('observing', 5), ('wired', 2)]
  note='铁律默认...' 的 dead 条数 = 11        DEAD_EVIDENCE 条数 = 28
  ★ 不变量3 'dead == DEAD_EVIDENCE' 成立? False
  新增 dead 的因子: ['max_ret_20','idio_vol','idio_skewness','amihud_illiq','updown_vol_ratio',
                    'accrual_proxy','asset_growth','equity_growth','current_ratio','quick_ratio',
                    'operating_margin']
（临时库已删；生产 registry 复核仍为 dead28/observing5/wired2）
```

**⚠ 但「FAIL 只换形式」这个说法（我上一版写的）会误导。正确读法：**

| 不变量 | 现在 | 跑 `seed` 后 | **正确读法** |
|---|---|---|---|
| 4（无 missing）| ❌ 11 未登记 | ✅ **修好**（登记簿回到 **46 = 44 + 2**）| `seed` 的**真实功效** |
| 3（dead == DEAD_EVIDENCE）| ✅ 28 = 28 | ❌ 39 ≠ 28 | **不是「新的缺陷」，是一张准确的「待办清单」** —— 它诚实地指出「**这 11 个还没有证伪证据**」（`check_summary_consistency.py:12` 原文措辞：「全有证据，**无「铁律默认」残留**」）|

**【代码事实】`dead` 是双重语义、且是文档化的设计默认**（`factor_registry.py:15`，逐字）：
> `dead` — 已证伪(生死簿/闸门拦截)；**也是「未证明结构性前」的默认态(铁律)**。

`factor_registry.py:17` 的铁律：
> 凡未显式登记为 live/observing/wired 的因子，**一律视为 dead** —— 任何「稳健」来源默认是 regime 顺风，直到证明结构性。

⇒ **「未测 → dead」不是伪装成「已死」，是系统写明的缺省态度**（安全侧：未证明前不当活因子用）。

**【先例实测，且已收敛】** `.claude/skills/daily-check.md:74` 记着 **09-16 完全相同的场景**
（新增 5 因子进 `factor_library` 但 `factor_registry` 没同步），且该 skill **明文把 `seed` 写成补登记动作**：
> **只告警不自动 seed**：补登记是显式动作（`python -m src.agent.factor_registry seed`），
> 每日检查发现 `missing` 只记录，由人决定补不补。

**【实测】那 5 个（`sector_ret`/`sector_rel_ret`/`block_premium`/`block_inst_net`/`holder_change`）
现在 `DEAD_EVIDENCE` 5/5 全有真证据**：
`sector_ret`「双向×三 horizon 全 FAIL，net 全负/≈0」· `sector_rel_ret`「双探针均证伪」·
`block_premium`/`block_inst_net`「12 回测全 FAIL」· `holder_change`「#268 回测 FAIL，缺 27% 无披露」。
**⇒ 09-16 走的就是 `seed` 路径，3 天后证据补齐 ⇒ 这条路径在项目里已被验证过可行。**

#### 0.6.2 ★ 真结论：这是一个**口径决定**（不是技术决定），三选一，**交用户**

**问题的本质**：这 11 个「**已进 `FACTORS`、尚未回测**」的因子，四态里**没有一个能诚实安放**
（【代码事实】逐态核，`factor_registry.py:15-17` 语义 + `:253-275` 写法）：

| 状态 | 能否给这 11 个 | 依据 |
|---|---|---|
| `live` | ✗ | 语义 = 已接线/产生交易 |
| `observing` | ✗ | 语义 = **已测、有结论**；`seed()` 的 5 条 note **全写着结论**且硬编码 ⇒ 标它 = **把「未测」伪装成「已测待观察」**（这是**真伪装**，与 `dead` 不同）|
| `dead` | ⚠ **可以，但代价明确** | **是文档化的默认态**（`:15`）；但会留下「铁律默认」残留（**= 一张待办清单，不是错误**），且**触碰**用户永久批评②（「只认正向选股为活 ⇒ 一概归死」）与 `negative-claim-gate` |
| `wired` | ✗ | 语义 = 非原子的配置/时机角色 |

**⇒ 三选一（**触碰用户永久批评②，是口径决定不是技术决定**，故交用户裁；我只列代价与先例，不替他选）**：

| 选项 | 动作 | 代价（**确切地说是「红灯在哪」**） | 先例 |
|---|---|---|---|
| **① 跑 `seed`** | `python -m src.agent.factor_registry seed` | 不变量 3 红 —— **直到这 11 个测完补上证据**（= 正确的待办）| ✅ **09-16 的 5 个就是这么走的，3 天后 5/5 补齐** |
| **② 等 verdict 再登记** | 先跑 B3 的 11×h verdict | 不变量 4 红 —— 直到测完；**期间登记簿少 11 行** | 无 |
| **③ 加第 5 态 `untested`** | 改 `STATES` + 不变量 2/3 + `seed()` 默认落点 | **撞 `factor_registry.py:17` 的铁律** ⇒ 把「默认 dead」改成「默认 untested」= **安全方向的松动** | 无 |

**⚠ ③ 行的「撞铁律」是本次审计新提的一条**（team-lead 认可）：`factor_registry.py:17` 明写
「凡未显式登记为 live/observing/wired 的因子，**一律视为 dead**」——
**加第 5 态等于放宽这条默认**，所以 ③ 不是纯技术改动，**必须先有用户对「默认姿态」的表态**。

**（B3 正在跑这 11 个的 verdict，**卡在内存**：可用 1.3 GB，`factor-defects` 占 2.2 GB —— 不是卡在「没想到」。）**

---

## §A 结构 / 层面缺陷（按 0–8 层逐层）

### A.0 先看结论：**整条因子链有一个「零箭头」的断层**

**【实测】因子子系统从第 6 层往第 8 层，一条线都没有。** 证据是「谁 import 谁」的枚举：

```bash
$ grep -rn "factor_registry" --include=*.py src/ | grep -v "^src/agent/factor_registry.py"
(exit=1)                       # src/ 下零消费者
$ grep -rn "factor_registry\|FactorRegistry" --include=*.py src/ scripts/ tests/
scripts/check_summary_consistency.py:70        # 人工对账脚本
scripts/reverify_nw_t.py:41 / reverify_split_0.7.py:5 / _spike_dead_symmetry.py:32
tests/test_factor_registry_verdict.py          # 测试
```

| 层 | 模块 | **生产消费者（`src/` 内）** | 判定 |
|---|---|---|---|
| 1–4 | `factor_library` / `factor_backtester` | `factor_researcher` / `param_tuner` / `factor_env_map` / `composite_definer` / `factor_units` / `constraint_judge` | ✅ 有（但全在**研究轨**） |
| 5 | `_verdict()` | 同上 | ✅ |
| **6** | **`factor_registry`（生死登记簿）** | **0** | ❌ **零消费者** |
| 6 | `factor_interventions`（append-only 干预日志） | 0（只写不读，除 report） | ❌ |
| 7 | `factor_hypotheses.status='approved'` | **0** | ❌ |
| 7 | `generated_factors/survived/` | **0** | ❌（目录**实测为空**） |
| 8 | `trading_daemon` / `strategist` / `signal_engine` / `orchestrator` | 见 A.1 | ❌ **因子层零引用** |

### A.1 第 8 层：交易路径**不消费因子子系统**（【实测】+【代码事实】）

**【实测】** 对四个交易/信号模块 grep `factor`：

```bash
$ for f in signal_engine strategist hunter_strategy orchestrator; do grep -n factor src/agent/$f.py; done
(四个文件全部无输出)
$ grep -n "factor" src/agent/trading_daemon.py
23:from src.agent.factor_graveyard import block_dead_buys, FACTOR_GRAVEYARD_RECORD_ONLY
129:  - daily_factor.ret_5d/ret_20d for per-stock momentum
1888: "SELECT ret_5d FROM daily_factor WHERE symbol=? AND trade_date=?"
```

⇒ 交易守护进程唯一与「factor」有关的只有两样：
1. `factor_graveyard.block_dead_buys` —— **另一套**死亡名单（见 A.3.3）；
2. `daily_factor` 表（**技术动量**列，`ret_5d/ret_20d`；唯一写入者是 `src/ml/minute_collector.py:59` 建表）
   —— 与 `factor_library.FACTORS` **毫无关系**。

**⇒ 第 8 层的「因子」不是这个因子子系统。** 这不是「漂移」，是**两个同名不同物的系统**。

### A.2 「建了却没接线」逐个点名（**本项目元模式，本审计新增 6 例，合计 7 例**）

| # | 对象 | `文件:行号` | **实测**证据 | 类别 |
|---|---|---|---|---|
| **W-1** | `VERDICT_TO_STATE`（PASS/NARROW/FAIL → live/observing/dead 映射） | `src/agent/factor_registry.py:333-380` | `record_verdict()` 的调用点**只有** `tests/test_factor_registry_verdict.py`（13 处）与 CLI 分支 `factor_registry.py:424,433`（`__main__` 的 `verdict` 子命令）。**生产者 `factor_researcher.run()` 不调它** | **建了没接线（半自动）** |
| **W-2** | `FRESHNESS`/状态枚举 `rejected@res:*` 统一表 | `src/agent/factor_researcher.py:970-978` | 文件内注释**自认**「本表当前无任何运行时消费者（全项目只有此处定义）」 | 建了没接线（作者已知） |
| **W-3** | 人审队列 `factor_hypotheses.status='approved'` | `factor_researcher.py:1062`（`--approve`） | 【实测】全库 `SELECT status,COUNT(*)` = `rejected@gen:backtest 8 / rejected@gen:future_function 1 / rejected@gen:output_contract 1 / rejected@gen:sandbox_runtime 1 / rejected@res:A1 6` —— **`approved` = 0 行，`pending` = 0 行**；`src/` 内无任何 `status IN ('approved','survived')` 的消费者 | **队列零对象 + 零消费者** |
| **W-4** | `generated_factors/survived/`（第 0 层存活候选人审入口） | `src/agent/factor_generator.py:311,374-377`；入口说明在 `scripts/run_factor_generation.py:56-57` | 【实测】`ls -la generated_factors/survived/` → **目录存在、内容为空**（目录 mtime 09-12）；`grep -rn "survived" ... \| grep -i "glob\|iterdir\|listdir\|open("` → **无读取者** | **零对象 + 零消费者** |
| **W-5** | `docs/factor-environment-map.json` | 产出者 `src/agent/factor_env_map.py` | 【实测】mtime **2026-09-11 15:31**（距今 **8 天**，期间 6 个交易日）；`grep factor_env_map src/ scripts/` → 仅 `shift_audit.py:61,63` 把它列为**枚举项**（泄露审计的消费方清单），**无数据消费者** | 既 N5，本审计**复核确认仍在** |
| **W-7** | **新增因子 → `factor_registry` 的同步**（`FACTORS` 44 vs registry 35）| `factor_registry.seed()`（手动）| 【实测】`check_summary_consistency.py` **此刻 FAIL**（11 未登记 + 加总 33≠44）；触发时刻 = commit `223d823`（**2026-09-19 22:45:25**，即**审计期间**）| **「建了没接线」的变体：有同步器但靠手动** —— 记忆 `finagent-factor-registry-sync` 记的**同一缺陷 3 天内第 2 次复发** |
| **W-6** | `factor_hypotheses.status='promoted_to_layer1'`（"晋级 factor_library" = **第 2 层的入口**）| 定义在 `docs/factor-357-migration-plan.md:37` | 【实测】全仓 `grep promoted_to_layer1` 命中 **4 处，全在 docs/skill**（`factor-357-migration-plan.md:9,37`、`evidence-20260919-p09.md:342`、`.claude/skills/factor-researcher.md:64`）—— **代码里 0 处**（既无写入者也无读者）| **零写入者 + 零读者（该状态不可达）** |

**⇒ W-1 是你问的那个。** 结论：`VERDICT_TO_STATE` 的**设计是对的**（见 §C.2），但它是
**「有 CLI、无自动调用者」** 的桥 —— 判决不会自己流进登记簿，得有人手敲
`python -m src.agent.factor_registry verdict <factor> PASS <who> ...`。

> **⚠ 09-19 追加（N9 复核）**：上表 W-6 与 §C.4 共同给出一个更强的结论 ——
> **本项目的「因子晋升」有三个状态（`live` / `approved` / `promoted_to_layer1`），
> 全部「有端点、无中间」**：`live` 与 `approved` **可达但零读者**，`promoted_to_layer1`
> **连写入者都没有**。详见 §C.4.4。

### A.3 同一逻辑两处实现（**会漂移**）—— 本次找到 **6 组**，`reverify_factors.py` 是其中 1 组

> 六组：（1）**6 个回测引擎**互不共享 ·（2）**3 套成本模型** ·（3）**4 套因子死亡登记** ·
> （4）**5 个状态词汇 / 1 条桥** ·（5）**4 个限频器 3 种写法** ·（6）**17 个脚本直取私有 API**。

> 你已知的那一例（`reverify_factors.py` 自实现 vs 真 `FactorBacktester`）**已在 09-19 修**
> （`reverify_factors.py:120-165` 改为直调 `_backtest_series` + `_finalize`，并自带 6 条漂移史注释，
> 末句「**下一次必然再漂**」）。本审计要指出的是：**它是「症」，不是「病」**。

#### A.3.1 病：**6 个互不共享的回测引擎**（【实测】）

| 引擎 | `src/agent/` | 是否 import `FactorBacktester` |
|---|---|---|
| `factor_backtester.py`（主） | ✅ | — |
| `allocation_backtester.py` | ❌ | 自开 sqlite + 自写成本 (`:84 stamp_rate`, `:91-93`) |
| `multiasset_backtester.py` | ❌ | 自开 sqlite |
| `grid_backtester.py` | ❌ | 自开 sqlite + 自写佣金 (`:56 commission=0.0001`) |
| `execution_rule_backtester.py` | ❌ | 自开 sqlite + 直读 `minute_bars` (`:168`) |
| `sentiment_extreme_backtester.py` | ❌ | 自开 sqlite |

```bash
$ for f in allocation multiasset grid execution_rule sentiment_extreme; do
    grep -c "FactorBacktester" src/agent/${f}_backtester.py; done
0 0 0 0 0
```

⇒ **第 4 层「回测检验」没有共享契约。** 同一族 `*_backtester.py` 各写一份数据装载 + 成本 + 对齐。

#### A.3.2 三套成本模型并存（【代码事实】）

| 位置 | 常量/函数 | 值 |
|---|---|---|
| `factor_backtester.py:71-75` | `STAMP_DUTY_CUTOFF`/`BASE_COST`/`BASE_COST_PRE`/`ILLIQ_COST`/`COST_CAP` | `2023-08-28` / 0.001 / 0.0015 / 0.001 / 0.0075 |
| `allocation_backtester.py:84` | `stamp_rate(d)` | 独立实现（含 `滑点` 项，主引擎无滑点项）|
| `grid_backtester.py:56` | `commission: float = 0.0001` | 单边万1，**无印花税**（注释称 ETF 无印花税）|

**这正好落在本项目反复修过的轴上**（成本 v1 高估 2× → v2 → v3 印花税分档，`#60`/`09-16`）。
**修一处不会传到另外两处** —— 这是「重实现漂移」的**结构性来源**，`reverify_factors.py` 只是它在研究轨的表现。

#### A.3.3 四套「因子死亡登记」互不相通（【实测】+【代码事实】）

| # | 登记处 | 键空间 | 消费者 | 实测状态 |
|---|---|---|---|---|
| 1 | `factor_registry`（`market_data.db` 表） | **因子名**（审计时 33 原子 / 现 **44**，见 §0.6） | **`src/` 内 0** | dead 28 / observing 5 / wired 2 / **live 0**【实测】 |
| 2 | `factor_graveyard.DEAD_BUY_SOURCES` | **信号源名**（`momentum`/`anomaly`/`chart_math`/`ml_minute`/`ml_daily`/`ml_model`） | `trading_daemon.py:23,1157` ✅ **唯一真接线的** | `FACTOR_GRAVEYARD_RECORD_ONLY = False`（`:33` 已生效） |
| 3 | `DEAD_EVIDENCE`（`factor_registry.py:47-102`） | 因子名（28 条） | 只被 `#1` 的 `annotate_dead()` 读 | ✅ |
| 4 | `factor_hypotheses.status LIKE 'rejected%'` | 假设 id | `family_wise.py:56`（报告） | 17 行全 rejected【实测】 |

**键空间不同 ⇒ 无机械映射。** 后果（【推断】）：**新登记进 `factor_library` 的因子，
即使被判 dead 写进 `#1`，也不会被 `#2`（唯一真接线的生死簿）拦住** —— 因为 `#2` 按信号源名匹配，
而新因子根本不在 `#2` 的集合里，且 `#2` 是**硬编码 frozenset**。

#### A.3.4 五个状态词汇，桥只搭了一条（【代码事实】+【实测】）

| 词汇 | 生产者 | 值域 |
|---|---|---|
| `verdict` | `factor_backtester._verdict()` | `PASS` / `NARROW` / `FAIL` |
| `factor_hypotheses.status` | `factor_researcher` | `pending` / `approved` / `rejected@gen:*` / `rejected@res:*` |
| `generation_audit.reject_stage` | `factor_generator` | `backtest` / `future_function` / `output_contract` / `sandbox_runtime` |
| `factor_registry.state` | `factor_registry` | `live` / `observing` / `wired` / `dead` |
| `DEAD_BUY_SOURCES` | `factor_graveyard` | 信号源名 |

**已搭的桥 = `VERDICT_TO_STATE`（词汇 1 → 4）**，而它 `src/` 消费者 = 0（W-1）。
`factor_generator` → `factor_hypotheses` 的桥由 `scripts/migrate_357_bridge.py`（一次性脚本）搭，
**不是常驻路径** —— 数据库里 `rejected@gen:backtest 8 ...` 正是它迁进去的 11 条【实测】。

#### A.3.5 限频器：**4 个数据源客户端 × 3 种写法**（【实测】）

```bash
$ ls src/data/sources/
akshare_client.py  baostock_client.py  itick_client.py  iwencai_client.py  miaoxiang_client.py
mootdx_client.py   sina_client.py      source_chain.py  tencent_client.py  th_finance_client.py
zzshare_client.py
$ grep -rn "class .*Base\|_rate_limit\|_throttle\|_min_interval" src/data/sources/*.py
akshare_client.py:63   self._rate_limit_per_minute = rate_limit_per_minute
akshare_client.py:74   def _rate_limit(self) -> None:        ... time.sleep(self._min_interval - elapsed)
sina_client.py:419     self._rate_limit_per_minute = rate_limit_per_minute
sina_client.py:432     def _rate_limit(self) -> None:        ... target = self._min_interval * random.uniform(0.7, 1.3)
miaoxiang_client.py:102  def _rate_limit(self, min_interval: float = 0.5):    ← 签名不同
itick_client.py:68     def _throttle() -> None:               ← 模块级函数, 第三种形状
```

⇒ **`src/data/sources/` 里没有公共基类**（`grep "class .*Base"` 零命中）。
四种限频逻辑各写一份，**没有单一位置能设置/观测全局请求预算** —— 与 §A.3.1（6 个回测引擎）同型。
**这也是 `work-style-count-claims`（「N 次必须附来源」）在数据侧难以执行的结构原因**：
没有统一计数器，配额只能逐客户端拼。

#### A.3.6 **17 个脚本直接抓私有 API**（【实测】）

```bash
$ grep -rln "\._backtest_series\|\._finalize\|_backtest_series(\|_finalize(" scripts/*.py tests/*.py | wc -l
17
# _combo_dead_factors / _dsr_mafilter / _measure_t_inflation / _rebacktest_neutral /
# _scratch_dtinst_regime / _scratch_multiaxis_dtinst / _scratch_sector_missed /
# _scratch_sector_regime2 / _sector_mom_intervention_probe / _spike_factor_vs_index /
# bite_dt_inst_net_membership / combined_rerun_20260904 / cost_sensitivity / migrate_357_bridge /
# module_factor_grid / module_param_round2 / module_param_sweep / pbo_distribution /
# verify_analyst_upside_fix / test_dsr_trial_count
```

**根因（【实测】，非推断）**：`backtest()` 有副作用 —— 它调 `_increment_trial_count()`（`:1366`）
写全局 `factor_trial_count.json`。**任何需要「跑一次但不动全局状态」的脚本都必须绕开它、直取私有函数。**
两个项目内文档**明写**了这一点：
- `scripts/_probe_coverage_readonly.py:9`：「**不跑** `bt.backtest()`（会写全局 `factor_trial_count.json`）」
- `reverify_factors.py:141-147`：「**不**调 `bt.backtest()`（它在 `:1349` 会 `_increment_trial_count()`…）」

**而这个副作用是多余的**【代码事实】：
```python
factor_backtester.py:1349  trial_index = _increment_trial_count()   # 写入
factor_backtester.py:1363  "trial_index": trial_index,              # 仅作 meta 字段回传
factor_backtester.py:933   n_trials = DSR_N_TRIALS                  # ← 判决用的是常量 33, 不是计数器
```
```bash
$ cat <EXCLUDED_DATA_ROOT>/database/factor_trial_count.json
{"trial_count": 396}        # mtime 2026-09-19 01:02
$ grep -rn "trial_index\|'trial_count'" --include=*.py src/ scripts/
# 消费者 = factor_researcher.py:722(仅打印) / family_wise.py:81(仅回传) / _postprocess_neutral.py(仅打印)
```

⇒ **`_increment_trial_count()` 是一个「只写不读」的全局副作用**（值无任何判决消费者，
DSR 自 09-17 修 #8 起用固定 `DSR_N_TRIALS`）。它做了三件坏事：
① 让 `bt.backtest()` 不再是纯函数 ⇒ **逼出 17 个脚本抓私有 API** ⇒ 制造漂移面；
② 让**同一因子的两次回测产出不同的 `trial_index`**（非确定性，`golden_test_generated.py:8` 已记录）；
③ 在**生产数据目录**里维护一个无人读的可变状态。
**（这是本次审计里「一个副作用换来的 17 处漂移面」的具体机制。）**

### A.4 逐层问句回答

#### 第 3 层「对齐契约」到底约束了什么？

**【代码事实】** `_add_calendar_aligned_forward:552-579` 的 docstring 明确写了契约：

> `fwd_close/entry_open` 落在「源行 `pos`」上，即 `fwd_close[pos] = close[pos+h]`。
> 所以由此派生的 `fwd_ret`（以及横截面聚合后的 `excess/excess_net`）是**前向 h 日**收益、
> **按建仓日索引**；消费方做时间序列运算时须 `shift(h)`，不是 `shift(1)`。

**它约束了三样**：① 前向收益的时间索引语义（建仓日，h 日窗）；② `entry_lag` 语义（1=次日开盘）；
③ `entry_gap` 的「开盘即知」属性。

**它没有约束（= 缺口）**：

| 缺的约束 | 后果 | 证据 |
|---|---|---|
| **成本扣除的时间点与频率** | 见 §B.2 —— 每日一收全额往返，与篮子更替率无关 | `:1123` |
| **方向约定**（pos−1/pos−h） | 只在 skill 文字里（`factor-researcher.md` 铁律），**代码无守卫**；`pos+1` 会致 IC=−0.758 完美反转 | 【转述】`factor-researcher.md` |
| **中性化的适用面** | 主判决用**原始** fv，中性化只产一条**平行**序列 `excess_neutral`（`:1145-1155`），是诊断项 | 【代码事实】`:1145` |
| **调仓频率 / 持仓数 N** | 全项目**无** `N` 声明（`grep n_holdings\|max_positions\|position_count` 在因子层 = 0 命中） | 【实测】见 §C.3 |

**【推断】** 契约以**散文写在 docstring**里，靠独立模块 `src/agent/shift_audit.py` 枚举消费方来守。
这解释了为什么第 3 层反复出问题：**契约不是可执行的类型**。
对照（外部，见 §D.1）：Alphalens 把同一件事做成**一个对象**
`get_clean_factor_and_forward_returns(factor, prices, quantiles, groupby, ...)`，
下游全部分析消费同一个对象 —— 契约**由构造保证**，而不是由「消费方记得 shift(h)」保证。

#### 第 5→6 层「判决→登记」怎么保证不丢？

**答：不保证。** `_verdict()` 的返回值是**函数局部** `res` dict，谁拿到谁处理：

| 生产者 | 落点 | 是否调 `record_verdict` |
|---|---|---|
| `factor_researcher.run()` | `factor_hypotheses.metrics`（JSON 字符串，含 `verdict`）【实测：14/17 行有 `verdict` 字段】 | ❌ |
| `factor_backtester.__main__ --self-test` | stdout | ❌ |
| `scripts/*`（17 处私有 API 调用） | stdout / 各自的 json | ❌ |
| `factor_registry.record_verdict` | `factor_registry` 表 | 它自己 |
| CLI `factor_registry verdict ...` | 同上 | ✅（**需人敲**）|

**⇒ 「判决→登记」目前靠人转抄。** 唯一自动化的入口是 `record_verdict` 的 CLI，**无人调用它**。
**【实测】旁证**：`factor_interventions` 全表 35 行，`who` 只有两种取值 —— `evidence 28` / `seed 7`，
`state_to` 只有 `dead 28 / observing 5 / wired 2`；**最新一条 2026-09-16 01:25:32**。
**⇒ 05–6 层的「判决→登记」路径，历史上一次都没被走过（0 条 `who='verdict'`）。**

#### 第 7 层进化闭环**有没有消费者**？

有，但**消费者是脚本不是调度**。`param_tuner.py:184-189` 与 `constraint_judge.py:560-562` 确实
消费 `factor_library` 与 `FactorBacktester._backtest_series`（**已修**，见 backlog 的 F5 订正）。
但**闭环的出口（人审队列 / 存活目录 / 登记簿）三个全部零消费者**（W-1/W-3/W-4），
所以闭环是**「从数据学到数据」的环，不是「学到生产」的环**。

---

### A.5 一条**前提被推翻**的既有结论（顺手实测，低严重度）

`docs/factor-system-0-8-layer-audit-20260916.md:84` 写：

> ⚠ **脚本尾部 bug**：`_load_prev()` 调 `git diff HEAD` 取快照基准，**本机非 git 仓库**
> → `AttributeError: 'NoneType'.strip` 崩溃，snapshot-diff 特性失效。

**【实测】该前提至少从 2026-09-15 起就不成立**：

```bash
$ cd C:/Users/<USER>/finagent && git rev-parse --show-toplevel
C:/Users/<USER>/finagent
$ git log --reverse --format="%h %ad %s" --date=short | head -2
4686b76 2026-09-15 基线快照：09-15 无版本控制起点      ← 仓库根提交 = 09-15
35e969c 2026-09-16 audit: write-path audit tooling v3 + pre-commit hook (baseline)
$ git log --oneline -1
42d671f fix(backup): #129 磁盘空间预检 + #130 vacuum 的 busy_timeout（A8，已授权）
$ git diff HEAD --stat | tail -2
 docs/evidence-20260919-factor-defects.md | 16 +++++--
 reverify_factors.py                      | 74 +++++++++++++++++++--------------
$ git rev-list --count HEAD
124
```

| 事实 | 值 |
|---|---|
| 仓库根提交日期 | **2026-09-15**（`4686b76`） |
| 审计文档写该条目的日期 | **2026-09-16** |
| 当前 HEAD | `42d671f`，124 个提交 |
| `git diff HEAD` | **正常工作**（有输出） |
| 本会话环境元数据 | `Is a git repository: false` ← **也是错的** |

**【推断】** ⇒ `_load_prev()` 的 `AttributeError: 'NoneType'.strip` **不是「非 git 仓库」造成的**
（至少在 09-16 当天仓库已存在）。**真根因未定** —— 可能是 `_load_prev()` 里 `git` 子进程的
输出解析在该脚本的调用环境下返回了 `None`（例如 cwd 不同 / `git` 不在 PATH / 输出为空），
**本次未去复现**（越出「因子子系统设计审计」的范围）。

**为什么值得记**：`snapshot-diff` 特性被记为「环境不支持 ⇒ 放弃」，**但环境是支持的** ⇒
**这个特性可能是可修的，且三周来没人再看它**。这是「**拿一个错误的前提当结论，并让结论冻结后续动作**」
的一例（同型：`work-style-selfheal-needs-target` 的「前提不成立」族）。**严重度低**（对账枚举部分不受影响）。

---

## §B 权重设计（用户点名）

### B.1 代码事实：本项目的**因子权重抽象只有符号，没有大小**

| 问题 | 答案 | 位置 |
|---|---|---|
| 因子怎么合成？ | `Σ wᵢ · zscore(fᵢ)`，`zscore` = **当日内横截面** z-score | `factor_library.py:896-933` |
| 权重是什么类型？ | **`list[int]`，值域 `{-1, 0, +1}`**，`w∉{-1,0,1}` 直接 `raise` | `factor_library.py:926-927`；`factor_backtester.py:1399` |
| 是等权吗？ | 是 —— z-score 是单位方差，所以 `Var(wᵢzᵢ)=1`，**名义贡献恒为 1/n** | 【推断】由 `:896-905` 的单位方差性质得出 |
| 有没有 IC 加权 / 风险平价 / 优化权重？ | **全无**。`grep "WEIGHT\|weights" factor_library.py factor_backtester.py` 只命中组合函数本身 | 【实测】|
| 这是疏忽还是设计？ | **设计**。skill 明写铁律：「**权重 ∈ {-1, 0, +1}（等权/差分/排除），禁任意实数权重**」 | 【转述】`.claude/skills/factor-researcher.md` 铁律段 |

⇒ **「权重设计」在因子层是「不存在的对象」**：`{-1,0,1}` 只表达「做多/做空/排除」。
`backtest_composite` 的 docstring 自己也写 `weights ∈ {-1,0,+1}`。

**另有三套**同名不同义的「权重」，都不在因子层：

| # | 系统 | 权重含义 | 值域 | 位置 |
|---|---|---|---|---|
| W2 | `screening._PRESET_WEIGHTS` | **打分权重**（公开给用户看的 CLI 筛股） | 浮点，每预设有和=1 约束 | `src/analysis/screening.py:177-222` |
| W3 | `param_tuner._weight` | **仓位乘数**（风险叠加层，逐日相乘） | `[0, 2]`，**不归一** | `src/agent/param_tuner.py:251-292` |
| W4 | `risk_budget.target_weights` | **资产类别权重**（股/现金） | 浮点 | `src/agent/risk_budget.py:46` |

### B.2 基线实测（**你说「别拿文档里的说法当数」，所以下面全是本次跑出来的**）

#### B.2.1 现行「等权 z-score」的名义贡献：**恒等 1/n（可证明）**

`compute_composite` 对每个分量先做**当日内横截面** z-score（`:896-905`：`(x−当日均值)/当日标准差`），
故每个 `wᵢzᵢ` 的横截面方差 = 1。⇒ 组合方差里每个非零分量的份额 = `wᵢ²/Σwⱼ² = 1/n`。
**名义上完全等权，与因子强弱、覆盖、稳定性全无关。**

⚠ **但这只是名义值。** 由于分量**彼此相关**，「每个贡献 `1/n` 的独立信息」是**高估**的。
**【实测】** 本审计测出：11 个稠密因子的**有效独立因子数 = 6.02 / 11**
（⇒ 名义 `1/n` 高估独立贡献 **1.83×**，第一特征值吃 **31.9%**）—— 见 §B.2.4。

#### B.2.2 有效贡献 ≠ 名义贡献：**篮子换手率**实测（**本次新增数据**）

**【实测】** `scripts/_probe_turnover_corr_readonly.py`，定义照抄 `_backtest_series:1136-1148`
（逐日 `rank(pct, method="first")` + top-10% 掩码），留存率 = `|今日篮子 ∩ 上交易日篮子| / |篮子|`：

```
factor            dir   h       日均超额      留存率      更替率      隐含持有天
ret              high   20   -0.9252%   0.6250   0.3750        2.7
rel_ret          high   20   -1.0599%   0.7286   0.2714        3.7
turnover_avg     high   20   -1.7940%   0.9141   0.0859       11.6
turnover_zscore  low    20   -0.1045%   0.3838   0.6162        1.6
vol_ratio        high   20   -1.1379%   0.8335   0.1665        6.0
close_pos        high   20   -0.0853%   0.5412   0.4588        2.2
ret_vol          high   20   -0.7075%   0.7637   0.2363        4.2
gap              low    20   -0.8070%   0.2420   0.7580        1.3
pe_ttm           low    20   +0.0224%   0.9821   0.0179       55.9
pb               low    20   +0.1693%   0.9803   0.0197       50.8
size             low    20   +1.6095%   0.9712   0.0288       34.8

>>> 更替率分布: min=0.0179  p50=0.2364  max=0.7580     (极差 42×)
```

#### B.2.3 ⚠ 由此暴露的**第 4 层成本模型缺陷**（**本次新发现**）

**【代码事实】** 现行成本（`factor_backtester.py:1123`）：

```python
df["cost"] = (base*cost_scale + ILLIQ_COST*cost_scale*(daily_med/amt)).clip(upper=COST_CAP*cost_scale)
...
row["excess_net"] = (top_ret - cost_top) - bench_ret      # :1135
```

【实测】`top_ret = sel["fwd_ret"].mean()`，`fwd_ret` 是 **h 日前向收益**。
⇒ **每只入选股、每个交易日，收一次「全额往返」，且与篮子更替率无关。**
而实测更替率跨因子相差 **42 倍**（`pe_ttm` 1.79%/日 vs `gap` 75.80%/日）。

**【推断】** 该模型隐含「持有 h 日、期间不换手」，对**慢因子高估成本**、对**快因子低估成本**，
且**没有任何输出报出这个偏差**（`_summ:1181-1230` 的指标列里**没有**换手/篮子更替率）。
⇒ **跨因子比较 `net_t` 时，成本项的量纲不一致**；一个因子的 PASS/FAIL 依赖一个**从未被测量的量**。

**【对照（外部，见 §D.1）】** Alphalens 把 **Turnover Analysis** 列为四大输出之一
（Returns / IC / **Turnover** / Grouped），本项目的因子层没有这一项。

#### B.2.4 冗余结构：**有效独立因子数 = 6.02 / 11**（**本次新增数据**）

**【实测】** 探针 #1 第二段（`--from-cache` 复算）+ 探针 #2
（`scripts/_probe_corr_caliber_readonly.py`，独立实现、`STEP=5` 抽样 521 个截面）
**两个实现给出同一结果** ⇒ 互为交叉校验：

```
探针#1(全 2604 个截面):  有效独立因子数(特征值参与率) = 6.02 / 11
                        第一特征值占比 = 31.9%
                        |rho|>=0.7 近重复对 = 2 / 55
                           close_pos ~ ret_vol   rho=+0.755
                           rel_ret   ~ close_pos rho=+0.747
探针#2(每 5 日抽样 521 截面): 横截面 Spearman 有效独立 = 6.02 / 11   第一特征值占比 31.9%
                              池化 Pearson     有效独立 = 9.36 / 11   第一特征值占比 18.8%
```

**⇒ 这就是「名义贡献 ≠ 有效贡献」的量化答案**：`compute_composite` 的
「每个分量贡献 `1/n`」在**这 11 个因子上高估了独立贡献 1.83×**，
且**第一特征值就吃掉 31.9% 的横截面共同变异**。

**⚠ 诚实边界（不许外推）**：
- 这 11 个因子是**量价技术族 + 估值族 + size**（稠密簇）。**事件稀疏族（`dt_inst_net`/`insider_net`/
  `smart_analyst`/`block_*`）与基本面族 / 研报族未测**，它们的相关结构可能完全不同
  （稀疏事件因子因覆盖低、共同缺失多，相关性估计更不稳）。
- `close_pos ~ ret_vol`（rho=0.755）与 `rel_ret ~ close_pos`（0.747）**在 `DEAD_EVIDENCE` 里
  都已是死因子** ⇒ 影响面是「组合层如果引用它们会双计」，不是「活因子被污染」。

#### B.2.5 「组合被 size 支配」的**机制级**证据

**【转述】** 记忆 `finagent-composite-no-increment-float32`（09-05 实测）：`compute_composite([size, analyst_upside], [−1,+1])`：

| h | 组合毛/净 | size 单独 | upside 单独 |
|---|---|---|---|
| h20 | +0.817% / +0.492% | **+1.799% / +1.307%** | +0.766% / +0.445% |

`vs_best_single` 增量 = **−0.815% < 0** ⇒ 「被支配」。
根因【转述】：size 与 analyst_upside 正相关（都偏小盘），**等权 z-score 把强信号稀释成 1/3**。

**【代码事实】A4 新颖性闸门的阈值放它进来的**：`factor_researcher.py:46`

```python
NOVELTY_CORR_THRESHOLD = 0.95     # 硬拦阈值
```

而同一个仓库里同一概念的**另一个**阈值是 `0.7`：

```bash
$ grep -n "threshold: float = 0.7" src/agent/factor_backtester.py
1451:    def correlation_pairs(self, threshold: float = 0.7)
$ grep -n "0.7" src/agent/factor_researcher.py
345:        return "(7 因子两两 |r| 均 < 0.7, 无冗余对)"
```

⇒ **同一概念三处三个标准**（0.95 硬拦 / 0.7 咨询 / 0.7 喂 prompt）。

**【实测】闸门统计量本身是跨口径的**（探针 #2，55 对逐一比）：

```
pair                                       pooled     xsec        Δ        ← 现状口径 vs 应然口径
close_pos ~ ret_vol                         0.001    0.754   -0.753
rel_ret   ~ close_pos                       0.043    0.747   -0.704
ret       ~ close_pos                       0.046    0.634   -0.589
pe_ttm    ~ pb                              0.001    0.475   -0.474
vol_ratio ~ ret_vol                        -0.000    0.464   -0.464
ret       ~ rel_ret                         0.299    0.632   -0.332
turnover_avg ~ pb                           0.007    0.362   -0.354
pe_ttm    ~ size                           -0.002   -0.237   +0.235     ← 唯一「池化高估」方向
...
Δ 分布: mean=-0.108  median=-0.026  min=-0.753  max=+0.235
|Δ|>=0.20 的对数 = 15 / 55 (27%)
阈值 |r|>=0.70:  池化口径拦 0 对   |   横截面口径拦 2 对
```

⇒ **两个口径是**两个不同的量**，且池化口径**系统性低估横截面冗余**（mean Δ = −0.108，27% 的对差 ≥0.2）。
**在 0.70 阈值下，池化口径漏掉 2 对（正是 0.755 / 0.747 那两对），横截面口径抓到。**

**⚠ 必须诚实标注的两点**：
1. **在现行阈值 0.95 下，两个口径在本子集上**判决相同**（都拦 0 对）。**
   ⇒ 我**不能**主张「现行闸门此刻正在放行重复对」——**本子集没有证据**（类别：**测了没翻**）。
   能主张的只有：**判据的口径错了**（统计量不测它声称测的东西），**且方向是系统性偏松**。
2. 【转述】本项目自己的 `finagent-fm-regression-11factor` 记了一例：`max_ret_20` 是 `idio_vol` 的
   「纯影子」（简单 IC −0.0862，联合回归共线后 FM 边际 t 翻号）。
   **但这一对我无法用它做证据** —— 因为 `idio_vol`/`max_ret_20` **根本不在 `factor_library.FACTORS` 里**
   （见 §E.1），A4 闸门的 `default_fdf` **看不到它们**。

#### B.2.6 现行 **CLI 筛股权重**与「已证伪因子」的重叠（【实测】）

```bash
$ python -c "cross(_PRESET_WEIGHTS, DEAD_EVIDENCE)"
--- preset value          dead 权重 = 0.65 / 1.00 = 65%     (pe_ttm .40 + pb .25)
--- preset high_quality   dead 权重 = 0.40 / 1.00 = 40%
--- preset small_cap      dead 权重 = 0.30 / 1.00 = 30%
--- preset momentum       dead 权重 = 0.00 / 1.00 =  0%   ← 见下 ⚠
--- preset oversold_bounce dead 权重 = 0.00 / 1.00 =  0%  ← 见下 ⚠
```

⚠ **`momentum`/`oversold_bounce` 的 0% 是「按名匹配」的假象**（【代码事实】）：

| 预设 | `change_pct` 权重 | `turnover` 权重 | 语义上属已证伪族的小计 |
|---|---|---|---|
| `momentum` | 0.45 | 0.15 | **0.60** |
| `oversold_bounce` | 0.15 | 0.20 | **0.35** |

而因子库里这两个概念的名字是 `ret`/`turnover_avg`（**`DEAD_EVIDENCE` 里都记着死**）。
**键名不统一 ⇒ 按名对账查不出来** —— 与 A.3.3 同一病根。
**（上表「小计」是按语义映射得到的【推断】；`change_pct` 与 `ret` 是否同一构念本次未做构念核对，
故不并入 ① 的 65%/40%/30% 那组数。）**

**【代码事实】这些权重没有任何回测出处**：`_PRESET_WEIGHTS` 是手工常量，
`src/analysis/screening.py:168-176` 的注释解释了「为什么这么分」（哪个预设在意哪个因子），
但**没有一处引用任何回测**。对照 `effective-factor-wiring.json` 的结论「**截面 alpha 信号源：无**」——
**筛股器却仍在给 5 个预设的每个因子分发 0.10~0.45 的权重。**

### B.3 权重设计：**应该**怎么改（具体方案 + 判据 + 预期 + 为什么不会重蹈 size 支配）

> ⚠ **前提声明**：本项目自己的证据说「**组合空间已穷尽**」（`finagent-composite-no-increment-float32`：
> 「其余 12 因子全死，没有正交活信号可组合」）。所以**下面不是「用更好的权重把组合救活」** ——
> 那是错的期望。下面三条是在**承认「没有正交活信号」的前提下**能拿到的真实收益。

#### 方案 **B-I**（**最高优先，可立即做，零新权重**）：把「成本」从常量改成**实测换手率**的函数

| 项 | 内容 |
|---|---|
| **做什么** | 在 `_backtest_series:1135-1158` 的逐日循环里，记录 `row["basket_retention"] = len(sel_codes ∩ prev_sel_codes)/len(sel_codes)`；在 `_summ` 增列 `turnover_mean`；净超额改为 `excess_net_turnover = top_ret − turnover·roundtrip − bench_ret`，**与现口径并列输出**（observe-first，先不改判决） |
| **判据** | ① 全 33 因子 × 3h 的 `turnover_mean` 报出（**现在 = 0 个**）；② 新旧净超额差异 **符号** 与 `turnover_mean` 负相关（即快因子变差、慢因子变好）；③ 判决**翻号计数**（本次 11 因子：`pe_ttm/pb/size` 三个慢因子的净超额应上升、`gap/ret/turnover_zscore` 应下降） |
| **预期效果** | 【推断】慢因子（`pe_ttm` 更替率 1.79%）净超额被低估约 `(1/h − 0.0179)·250bp`；h=20 时 ≈ **0.9bp/日 × 20 ≈ 0.18%/持有期**。这足以把 `pe_ttm`（现 +0.022%）这类「贴零」因子的判决推动 |
| **为什么不会重蹈 size 支配** | **它不加权、不选因子、不改组合** —— 只把一个**已被假设为常量**的量（换手）改成**实测量**。size 的权重仍是 1/n，支配结构一字不变 |
| **成本** | 一次面板回归（本次实测探针 ~12 min）；`basket_retention` 需要保留上一日 `sel` 的 code 集合，O(1) 内存 |
| **风险** | 会**改变历史判决数值** ⇒ 必须与现口径并列输出 + 标注口径变更日（同 `f247eb8` 的 `gate` 桶口径变更先例）|

#### 方案 **B-II**（**中等优先，改的是「谁进组合」而不是「权重多大」**）：统一冗余阈值到 **0.7 且改成横截面口径**

| 项 | 内容 |
|---|---|
| **做什么** | ① `NOVELTY_CORR_THRESHOLD` 由 `0.95` 降到与 `correlation_pairs` 一致的 `0.7`（单一定义，两处引用同一常量）；② **更关键**：把 `_series_corr`（`:232-241`，**全panel 混合 Pearson**）换成**逐日横截面 Spearman 的均值**，与 `_backtest_series:1153` 的 `ic` 同口径 |
| **判据** | ① ✅ **已测**（§B.2.5）：两口径 Δ 分布 `mean=−0.108 / min=−0.753`，**27% 的对差 ≥0.20**，0.70 阈值下池化漏 2 对而横截面抓到 2 对 —— **注意方向是「池化系统性低估冗余」，不是我原预测的「池化系统性高估」**（预测被实测推翻，25% 的对是反方向）；② 重跑 `factor_hypotheses` 17 行统计**新增被拦数**（预测 ≥1）；③ ⚠ `max_ret_20 ~ idio_vol` 这对**无法做点验** —— 它们不在 `FACTORS` 里（§E.1）|
| **预期效果** | 【推断】组合层不再把近重复因子当独立信号双计 ⇒ `vs_best_single` 增量不再被「同一信号数两次」虚增。**量化上界**：若把一个 `rho=0.75` 的重复分量换成独立分量，组合的**有效独立因子数**可望从 6.02 提升有限（该对只占 55 对里的 2 对）—— **⇒ 本条的真实收益比我最初估计的小，应降级为「口径正确性修复」而非「组合增益」** |
| **为什么不会重蹈 size 支配** | 它**提高**拦截率、**降低**成分数，方向是「更少更独立」，与「等权稀释」正交。且它不引入任何拟合参数 |
| **⚠ 为什么这是「跨口径」问题而非「调参」** | `_series_corr` 用的是 `pd.concat([a,b]).dropna()` 后的**混合**相关 —— 一个跨 11M 行、横跨 10 年的池化统计量，其变异**主要由时间维（共同行情）贡献**，而交易决策只吃**横截面秩**。**这正是 `work-style-flip-same-caliber` 说的「跨口径只能叫口径变化」** |

#### 方案 **B-III**（**低优先，且必须限定条件**）：允许**实数权重，但只能从 train+tune 段导出，且只允许「风险平价」一种形式**

| 项 | 内容 |
|---|---|
| **做什么** | 把 `compute_composite` 的 `{-1,0,1}` 扩展为 `float`，但**只开放一个生成器**：`wᵢ ∝ 1/σᵢ`（`σᵢ` = 该分量**超额序列**在 **train+tune 段（前 70%）** 的样本标准差），归一化 `Σ|wᵢ|=1`；`validate` 段**只读不拟合**。同时把 `compute_composite` 的分量改为**先对 size+sector 中性化再 z-score**（复用已有 `_neutralize_cross:644`，**当前只在诊断轨用**，`:1145`）|
| **判据** | ① 权重向量在 train/tune 与 validate 两段的**秩相关**（若 <0.5 ⇒ 权重不稳，弃用）；② 与「等权」基线比 `vs_best_single` 增量；③ `neutralize_warning` 触发率（预测下降） |
| **预期效果** | 【推断】**不会产生新 alpha**。真实收益是两条：**(a) 组合的 size 暴露下降**（因为中性化前置），**(b) 极端波动分量的仓位被压**，回撤改善 |
| **为什么不会重蹈 size 支配** | **因为中性化前置是「去掉 size 暴露」而不是「调 size 权重」**；风险平价在分量间分配风险预算，不放大任何一维。且权重**不含任何收益预测信息**（只用波动率），故不会被收益端的过拟合污染 |
| **⚠ 必守约束** | ① **不得**用 IC / t / 收益做权重（那是跨段拟合，本项目的 DSR/多重检验会立刻失效）；② 必须保留**等权作为默认对比臂**，实数权重是**附加臂**；③ 必须加**「权重秩相关」闸门** —— 权重不稳的组合等于新因子，会**扩张 DSR 的分母**（见 §D.2） |

**❌ 我不推荐的方案**：`wᵢ ∝ ICᵢ` / `wᵢ ∝ tᵢ` / 组合权重优化（均值-方差）。
理由：【转述】`finagent-factor-library-oos-audit` 已实测「33 因子全部『形式切分·实质全样本』」，
在全样本上算 IC 再当权重，等于**把已经泄漏过一次的信号再用一次**；且它会引入一个
**未计入 `DSR_N_TRIALS` 的额外搜索面**。

### B.4 ⚠ 一个必须与 B 一起看的**多重检验计数缺口**（【实测】）

**【代码事实】** `factor_backtester.py:933`：`n_trials = DSR_N_TRIALS`（`= 44`，`:167`），
由 `tests/test_dsr_trial_count.py:23` 断言 `== len(FACTORS)`。

**【实测】** 但真实的搜索面是：

```bash
$ python -c "from src.agent import factor_library as fl; ..."
DSR_N_TRIALS 常量的含义 = 因子个数 = 33   ← 审计时; 现为 44 (commit 223d823)
参数网格总组合数(仅 int 参数全扫) = 869   ← 审计时; 现为 880 (44 因子)      # close_pos 116 / ret 60 / rel_ret 60 / sector_* 60 ...
若把 params 扫参计入: 33 → 869 (x26)
```

叠加 h∈{5,10,20} × direction∈{high,low}（【转述】项目自己的审计文档原话：
「horizon(h∈{5,10,20} **全样本扫**)+存活(**全样本判**)让 test 被反复偷看」）⇒
诚实的下界 = `33 × 3 = 99`，含方向 `198`，含 int 参数网格 `869 × 6 = 5,214`。
**当前分母 33 至少低 3×，至多低 158×。**
⚠ **`223d823` 把基数改为 44 / 网格 880** ⇒ 对应下界变为 **132 / 264 / 5,280**（§0.6）；**结论方向不变**。

**【实测】现有校正机制覆盖不到它**：
- `family_wise.py:56` 只读 `factor_hypotheses`（【实测】17 行，`metrics` 非空的 14 行）
  ⇒ 【转述】记忆原话「**28 因子基础库 / param_tuner 的置换 p 尚未入任何注册表**」；
- Bonferroni(k=288) 在**约束干预侧**（`constraint_*`），不覆盖因子库；
- PBO/CPCV 是**单因子**的（【转述】`finagent-tracker-series`：「**PBO 对组合失明**」）。

⇒ **33 因子库自身的 h/direction/param 扫描，落在所有校正之外。** 见 §D.2 的增量判定。

---

## §C 部署路径（用户第一条要求「考虑未来因子的部署」）

### C.1 现状：从「研究通过」到「进实盘账户」**没有路径**（逐段实测）

| 段 | 存在吗 | 实测证据 |
|---|---|---|
| 研究产出判决 | ✅ | `factor_backtester._verdict()` → 11 闸 + NARROW 三值 |
| 判决落库 | ⚠️ 落到**另一套词汇** | 【实测】`factor_hypotheses.metrics` 含 `verdict`（14/17 行），但 `status` 是 `pending/approved/rejected@*` |
| 判决 → 登记簿 | ❌ **需人敲 CLI** | W-1：`record_verdict` 无自动调用者 |
| 登记簿 → 信号 | ❌ **登记簿零消费者** | A.0 |
| 人审队列 | ⚠️ **三个队列，全部零消费者** | ① `factor_hypotheses.status='approved'`（**0 行**）② `generated_factors/survived/`（**目录空**）③ `factor_registry` 的 `needs_human`（**0 行**，因为 `live=0` 且无 PASS） |
| 信号 → 交易 | ❌ **交易路径零因子引用** | A.1（`signal_engine`/`strategist`/`hunter_strategy`/`orchestrator` grep `factor` 全空） |
| 唯一的真接线 | ✅ 但不是这个子系统 | 【转述】`effective-factor-wiring.json`：`dividend_lowvol` + `panic_extreme` → **`execution_track`**（第三个账户，**不是** main_paper/portfolio_2） |

**【实测】连「已接线」的那条轨也没有持仓**：

```bash
$ python - <<read-only market_data.db>>
sim_positions      by portfolio_id: []                 # main_paper / portfolio_2 均 0 行
exec_positions     by account_id:  []                  # execution_track 也 0 行
exec_fills         COUNT(*)= 0
exec_nav           COUNT(*)= 0
exec_account       (1,'execution_track',500000.0, 246.59, 500000.0,'2026-09-05')
exec_orders  最新: (90,1,'2026-09-18','REPO','GC001',500000.0,1.8,0.0,-500000.0,500000.0,'FILLED','3天 年化1.8% 到期2026-09-21')
exec_events       = [(1,'2026-09-09','IPO','301699'), (1,'2026-09-10','IPO','301689'),
                     (1,'2026-09-16','IPO','688837'), (1,'2026-09-17','IPO','601091')]
sim_portfolios    = [(1,'main_paper',50000.0,46651.96,...), (2,'portfolio_2',500000.0,509954.59,...)]
```

⇒ `execution_track` 的 ¥500,000 **全额在 GC001 逆回购里**（`cash=¥246.59` 是回购占用后的余额，
**不是**资金消失 —— 我核对过 `exec_orders id=90/89`），持仓仅 4 笔打新事件、**零股票持仓**。

### C.2 `VERDICT_TO_STATE` 的 `PASS → observing + 挂人工，升 live 必须 approve` —— **设计够不够？**

**设计本身：够，而且是本次审计里我见到的**最正确的一处**。** 理由（【代码事实】`factor_registry.py:318-380`）：
- 三值 → 四值**语义一一对应**，无信息丢失（`FAIL→dead` 安全方向自动、`NARROW→observing`、`PASS→observing` 挂人工）；
- `approve=True` 对 `FAIL/NARROW` **无效**（`:359` `approve_ignored`）—— 堵死了「用 approve 绕过 NARROW」；
- `record_verdict` 走 `register()` 的审计路径 ⇒ `factor_interventions` append-only 留痕。

**不够的是三样（按重要性）：**

| 缺什么 | 为什么是硬伤 | 具体补法 |
|---|---|---|
| **① 没有自动调用者（W-1）** | 桥存在但没人走 ⇒ **等价于不存在**。当前 `factor_interventions` 35 行里 **0 条 `who='verdict'`**，是「从未被走过」的实测证据 | producer 侧接线：`factor_researcher.run()` 在落 `metrics` 后**同一事务内**调 `record_verdict(factor, metrics["verdict"], who="researcher", why=...)`。**不改判决逻辑，只加一次写入** |
| **② 「待人工队列」没有读者** | 你问的就是这个。答案：**是，它现在是又一个「建了没接线」**。`needs_human=True` 只出现在 `report()` 的字符串（`:437`）和 `record_verdict` 的返回值里；**没有表、没有告警、没有每日检查项**。且 `live=0` + `PASS=0` ⇒ **队列对象数 = 0**（类别：**零对象**，不是「零触发」）| 三选一：**(a)** 复用现有 `factor_interventions`（`who='verdict' AND why LIKE '%待人工%' AND factor 仍在 observing` 即队列）并接进 `/daily-check` 第 7 项；**(b)** 单开 `factor_review_queue` 表；**(c)** 最低成本 —— 在 `weekend_pipeline.py` 加一步「打印 + 告警」。**判据**：队列非空时必须有人在**下一个交易日之前**看到 |
| **③ 「升 live」之后没有下游** | 即使 approve 成 `live`，**没有任何东西消费 `live`**（A.0）⇒ 升 live 只是改一个字符串 | 在补 ①②之前，**建议把「升 live」的定义改成「进入一个明确的、有消费者的状态」**；否则应把 `LIVE` 从状态枚举里显式标注为「当前无消费者」（`factor_registry.py:22` 已注「当前 A 股截面 alpha 无，预留」，但 CLI/报告里没有把这层警告带出来）|

### C.3 双账户（猎豹 5 万 / 鳄鱼 50 万）在部署上是**同一套**还是**两套**？该不该分？

**现状：同一套，而且是「两套都不是」**（【实测】）：
- 因子子系统**完全不知道账户存在** —— `grep main_paper\|portfolio_2` 在
  `factor_backtester/factor_library/factor_registry/factor_pnl_tracker/factor_researcher/composite_definer`
  **六个文件里零命中**（唯一一处是 `factor_pnl_tracker.py:6` 的注释「与 portfolio_2/main_paper 完全隔离」）；
- 两个账户的持仓表 **`sim_positions` 实测 0 行**（两个 portfolio_id 都没有行）。

**该不该分？—— 分，但分在「容量/名义金额」这一个轴上，不在「权重/因子选择」轴上。** 三条理由：

| 理由 | 证据 |
|---|---|
| **容量闸门是单账户标定的，却全局套用** | 【代码事实】`factor_backtester.py:109`：`CAPACITY_MIN_AMOUNT = 1.0e7`，注释自陈依据 = 「**¥50 万仓位 = 该股日成交额 5%**」。⇒ 它标定的是**鳄鱼**。猎豹（5 万）的对应下限应小 **10×**。**当前猎豹与鳄鱼吃同一个硬闸** |
| **研究口径（top-decile ≈ 400–500 名等权）在两个账户都不可行** | 【实测】`grep n_holdings\|max_positions\|position_count` 在因子层 = **0 命中**（全项目无 `N` 声明）。以全宇宙 ~5,000 只计，top-10% ≈ **500 只**。猎豹 5 万 ⇒ **¥100/只**，A 股最小 100 股 ⇒ 只有 ¥1 以下的股票装得下（不存在）；鳄鱼 50 万 ⇒ ¥1,000/只，仅 ¥10 以上股票可行。**研究假设的持仓广度，两个账户都拿不到** |
| **风险预算层已经分开了，因子层不必重复分** | 【代码事实】`risk_budget.target_weights`（股/现金）、`cash_flow_planner`、`execution_ledger` 都是按账户/轨独立记账的。**因子层再分一次 = 同一逻辑两处实现（A.3 的病）** |

**⇒ 建议**：
1. **不要**在 `factor_library`/`compute_composite` 里加账户维度（那是把 C 层的差异下沉到 B 层，制造漂移面）；
2. **要**把两个**已在判决里被硬编码的单账户假设**参数化：
   - `CAPACITY_MIN_AMOUNT`（`:109`）→ 按「目标账户单笔名义金额」推导（猎豹 ≈ 1e6，鳄鱼 ≈ 1e7），
     **并把账户名与目标单笔金额写进 `_verdict` 的 meta**，使 `failed_gates` 能区分「因子没容量」与「猎豹没容量」；
   - 【**建议但未验证**】在 `_backtest_series` 加一个 `max_names` 参数（研究口径 `selection=0.10` 的
     **截面 N**），使「top-10%」与「前 N 名」两种口径可并列跑 —— 后者才对应真实组合容量。
     **判据**：同一因子在 `selection=0.10` 与 `N=50` 下的净超额差；若差异大，说明现有判决测的是
     一个**无法部署的**组合。
3. **判据/预期**：改完应能回答「这个因子在**猎豹 5 万**上能不能做」——**当前回答不了**，
   因为 `_verdict` 里没有任何账户参数。

---

### C.4 N9 独立复核：**team-lead 的两条读数有误，修正后的结论更强**

> team-lead 报 N9：「① `factor_registry` 没有 `approve` ⇒ **`live` 状态不可达**；
> ② `VERDICT_PASS_APPROVED_STATE = LIVE`（`:339`）**定义了却全仓无人引用**；
> ③ 全仓无人读 `state == 'live'`」。
> 我用自己的命令逐条复核。**②错、①的结论错、③对**。修正后的问题比原判**更严重**。

### C.4.1 逐条复核

| # | team-lead 说 | 我复核 | 判定 |
|---|---|---|---|
| ① | 公开函数只有 `register/state/states/interventions/seed/annotate_dead/record_verdict/report`，**没有 `approve`** | ✅ 事实正确（`grep "^def "` 逐行核对） | ✅ |
| ①′ | **⇒ `live` 状态不可达** | ❌ **`approve` 是 `record_verdict` 的形参**，不是独立函数：`factor_registry.py:350` `approve: bool = False`；`:363-364` `if verdict == VERDICT_PASS and approve: state = VERDICT_PASS_APPROVED_STATE`；CLI `:425-433` 暴露 `--approve`；**测试已实测通过**：`tests/test_factor_registry_verdict.py:92` `assert r["state"] == fr.LIVE` | ❌ **结论错误 —— `live` 可达** |
| ② | `VERDICT_PASS_APPROVED_STATE = LIVE`（`:339`）**定义了却全仓无人引用** | ❌ **`factor_registry.py:364` `state = VERDICT_PASS_APPROVED_STATE` 就是它的消费者**（同模块内）；`tests/test_factor_registry_verdict.py:59` 也引用 | ❌ **错误 —— 有消费者** |
| ③ | 全仓**没有任何地方读 `state == 'live'`** | ✅ 复核成立。`grep "== *['\"]live['\"]\|== fr.LIVE\|== LIVE"` 只命中 `tests/test_factor_registry_verdict.py:84,92,144`。两个「看起来像」的都不是：`scripts/reverify_nw_t.py:43` 是**本地同名常量** `LIVE = ["size","analyst_upside","dt_inst_net","insider_net","smart_analyst"]`（shadow 了 registry 的 `LIVE`，与本问题无关）；`scripts/check_summary_consistency.py:34,99` 只把 `st[LIVE]` 当**状态加总项**（算术对账），不是「读到 live 就做事」 | ✅ **正确** |

### C.4.2 修正后的结论：**不是「升不上去」，是「升上去什么也不发生」**（比原判更坏）

```bash
$ sed -n '152,185p' src/agent/factor_registry.py      # register() 的全部副作用
  c.execute("INSERT INTO factor_registry ... ON CONFLICT ... UPDATE ...")   # 表 1 一行
  c.execute("INSERT INTO factor_interventions (...)")                       # 表 2 一行
  logger.info("因子登记簿 %s: %s -> %s (who=%s) %s", ...)                    # 日志一行
```

**【实测】`register()` 的全部副作用 = 两行表 + 一行日志。**
⇒ 把某因子升成 `live`，**系统里改变的东西就是那两行**，**没有任何组件会因此改变行为**。

**为什么「可达但无消费者」比「不可达」更坏**：它让系统**看起来**支持因子晋升
（有 CLI、有枚举、有测试、有审计留痕），**于是没人会去找那条丢失的线**。
「不可达」至少会立刻暴露为报错。这是「**表象代功能**」——
同型于 `work-style-zero-four-kinds`「伪造值代缺失值」。

### C.4.3 往深一层：**「approve 之后预期发生什么」的设计意图 —— 找到了，而且写得很具体**

**【代码事实/文档事实】** 不是「没写」，是「写了但排进了 P3（可选）」：

**出处 1** `docs/factor-generation-loop-design.md:184-186`：
> - **人审**：survive 候选落 `factor_hypotheses`（status=proposed），`--approve/--reject/--dead` 人工裁决。
>   **不自动 promote**，不自动接线。**approve 候选进观察层 tracking（`factor_pnl_tracker`），
>   OOS 满 2 月再走六关审判。**

**出处 2** 同文件 `:194` 的 P3 阶段表 —— **交付物名字就叫「观察层接线」**：

| 阶段 | 内容 | 交付 |
|---|---|---|
| **P3（可选）** | 幸存因子**自动注册观察层 tracking** + 与 researcher 组合条件化打通 | **观察层接线** |

**出处 3** `docs/factor-357-migration-plan.md:36-37`：
> `survived,               # 人审通过、进入观察（等价 researcher approved）`
> `promoted_to_layer1,     # 晋级 factor_library`

**⇒ 设计意图完整链条**：`approve` → **进观察层 tracking（`factor_pnl_tracker`）** → **OOS 满 2 月** →
**六关审判** → `promoted_to_layer1`（晋级 `factor_library`，即回到第 2 层的入口）。

### C.4.4 【实测】这条链上**三个晋升状态，全部「有端点、无中间」**

| # | 晋升状态 | 可达？ | 有读者？ | 实测证据 |
|---|---|---|---|---|
| 1 | `factor_registry.state = 'live'` | ✅ 可达（CLI `--approve`，测试已过） | ❌ **零读者** | `grep == 'live'` 只命中 tests |
| 2 | `factor_hypotheses.status = 'approved'` | ✅ 可达（`--approve`，`:1062`） | ❌ **零读者** | 【实测】库里 `approved` = **0 行**；`src/` 无 `status IN ('approved','survived')` 消费者 |
| 3 | `factor_hypotheses.status = 'promoted_to_layer1'` | ❌ **零写入者**（不可达） | ❌ 零读者 | 【实测】全仓 `grep promoted_to_layer1` 命中 **4 处，全在 docs/skill**（`factor-357-migration-plan.md:9,37`、`evidence-20260919-p09.md:342`、`.claude/skills/factor-researcher.md:64`）——**代码里 0 处** |

**⇒ 链条断在「approve → 观察层 tracking」这一步（设计文档自己排为 P3「可选」）。**
**两端的端点都已存在**：
- 起点：`factor_researcher --approve <id>` → `status='approved'`（有实现）
- 终点：`docs/observation-tracker-config.json`（**手工编辑，全仓无写入者**，【实测】`grep` 无 `open(...observation-tracker...)`）+ `factor_pnl_tracker.py`（已在跑，`observation_factor_pnl` 实测 **31,185 行 / 12 条序列 / 2016-01-04~2026-09-17**）

**⇒ 缺的是中间约 30 行**：读 `factor_hypotheses WHERE status='approved'` → 生成观察层配置项 →
（或直接让 `factor_pnl_tracker` 把 approved 行并进配置）。**这是本次审计里「投入产出比最高」的一处补线**，
因为**终点（观察层账本 + deadzone）已经在生产里跑着**，只差一个 feed。

**⚠ 与 team-lead 指示一致：本次不实现它。** 但 note 一点：这里的「不实现」**不是**因为「没有消费者」——
恰恰相反，**消费者（`factor_pnl_tracker`）是现成的，且账本有 10.7 年（2,603 交易日）**。
之所以仍不动手：① 审计任务不改码（红线）；② **它需要一个先决决策**：
`factor_pnl_tracker` 的配置是**冻结快照**（`asof: 2026-09-08`、`freeze_signal_date: 2026-08-07`），
**动态 append 会破坏「冻结」语义**（= 观察层的预注册性质）。⇒ **补这条线要先回答「冻结 vs 动态」**，
不能直接 append。

### C.4.5 C 问三子问（review 后定稿）

| 子问 | 答 |
|---|---|
| **现状路径** | `verdict`（`_verdict()`）→ `factor_hypotheses.metrics`（JSON，**14/17 行有 verdict**）→ 人看 `--report` → 人敲 `--approve`（→ `status='approved'`）**或** 人敲 `factor_registry verdict ... --approve`（→ `state='live'`）。**到此为止。** |
| **自动化断点** | **2 个，且是串联的**：① **判决→登记**：`record_verdict` 无自动调用者（W-1）；② **登记→部署**：`approve` 之后设计意图是「进观察层 tracking」（C.4.3），**该步未实现**（P3 可选）。⇒ 即使补了 ①，因子也只到 `state='live'` 这个**零读者**状态（C.4.2）。 |
| **够不够** | **不够，且缺的不是「approve 这个动作」**（它已存在且可达）。缺的是三样，按顺序：① **approve → 观察层 tracking 的 feed**（设计已写、终点已跑，缺中间 30 行；**先决决策=冻结 vs 动态**）；② **`live` 状态的消费者**（否则「升 live」= 改两行表）；③ **人审队列的读者**（`needs_human` 无表无告警，当前对象数 0）。 |

---

## §D 外部学习（**GitHub / 中文卖方金工 / 科研 / 反爬**）

> **可达性实测**：GitHub raw **可达**（`raw.githubusercontent.com` 三次 fetch 两次成功，单次 ~34 s）；
> `github.com` 页面 **可达但超时率高**。搜索侧引擎池**降级**（`engine_pool.healthy=1/5`，
> 只有 `bing` 可用；`duckduckgo`/`wikipedia`/`marginalia`/`mojeek` 全部 `breaker_open`）。
> **学术搜索不可用**（"Goyal Jegadeesh composites of anomalies" 返回的是 Columbia 教授主页 /
> 剑桥词典 / 大豆育种论文 —— 品牌名碰撞 + 引擎池塌陷）。⇒ §D.2 的科研部分**以我的既有知识为主，
> 标注为【转述/外部知识】，本次未取得可引原文**。

### D.0 源可达性总地图（**★ = 已验证可拿到正文**）

| 源 | 状态 | 备注 |
|---|---|---|
| ★ `raw.githubusercontent.com` | **200 ✓ 可达**（实测 3 次 fetch 2 次成功，单次 ~34 s） | GitHub 文件内容；⚠ `github.com` 本体**间歇可达**（见下行与文末订正） |
| ★ `reportapi.eastmoney.com/report/list` + `data.eastmoney.com/report/zw_strategy.jshtml?encodeUrl=` | **200 ✓ 可达，含完整摘要正文** | **东财唯一可免费拿正文的通道**（见 D.1.5.1） |
| ★ `hibor.com.cn/microns_18.html`（慧博 金融工程类目） | **200 ✓ 可达，服务端渲染** | **列表/标题可抓**（本次抓 768 条标题）；正文付费墙 |
| `data.eastmoney.com/report/` | 200 ✓ 但 **JS 壳**，且**无「金融工程」类目** | |
| `so.eastmoney.com/yanbao/s` · `hibor.com.cn/newweb/HuiSou/s` | 200 ✓ 但 **13 KB JS 壳，无结果** | 需浏览器才能渲染 |
| `search-api-web.eastmoney.com/search/jsonp` | 可用，但**索引只覆盖个股/行业研报** | 查「金融工程 多因子」只回三一重工/中联重科 |
| `gf.com.cn` | 200 ✓ 但 **1.7 KB JS 壳** | |
| `gitee.com` · `pypi.org` · `xueqiu.com` · `joinquant.com` · `zhuanlan.zhihu.com` | 200 ✓（team-lead 实测；**本次未使用**） | 未走通不代表不可走 |
| `github.com` | ⚠ **间歇可达** —— **两次独立测量给出不同成功率**：<br>· 2026-09-23（审计，6 采样）**4/6 成**，延迟 **2.80–8.01 s**<br>· **2026-09-28（我，6 采样）2/6 成**，成功时 **0.998 / 1.047 s**，失败**全为 8.00 s 超时**<br>⇒ ⭐ **「可达但慢且间歇」**（⛔ 写死任何比率都不对：**连成功率本身都在漂**） | ⚠ **本条原与 `wikipedia`/`ssrn` 并列写作「不可达」—— 那对后两者是对的，对本行是错的** ⇒ 已拆开 |
| `wikipedia` · `ssrn` | **不可达**（2026-09-28 复核：各 2 采样**全部 8 s 超时**） | ⚠ 与 `github.com` **不是一回事**（那个是间歇可达）⇒ 原先并列是错的 |
| ⏰ **复验日：2026-12-28**（或首次需要走 GitHub 时） | 复验方式：`for i in 1..6; do curl -s -m 8 -o /dev/null -w "%{http_code} %{time_total}" https://github.com; done` | ⭐ **判据 = 若 6/6 全成 ⇒ 可改判「稳定可达」；若 6/6 全败 ⇒ 改判「不可达」；中间 ⇒ 仍是间歇** |
| `swsresearch.com` 508 · `10jqka.com.cn` 403 | 不可达 | |
| `rsshub.app` | **000 不可达** | |
| **广发/华泰/招商/中信 的金工报告** | ❌ **付费墙**（慧博类目测过 9 页 / 720 条标题，命中 0；类别=**测了没翻**，未穷举） | **按红线不绕**，记「不可达」 |

> **搜索基建现状（影响本节全部发现类工作）**：`engine_pool.healthy = 1/5`，
> 只有 `bing` 可用；`duckduckgo`/`wikipedia`/`marginalia`/`mojeek` 全部 `breaker_open`。
> 中文关键词经 bing 返回**严重噪声**（实测：查「广发金工 因子 研报」返回**职教云/兵团事业编/大豆育种**）。
> **⇒ 本次所有「发现」类工作都改走「结构化 API / 服务端渲染的类目页」，不依赖搜索引擎。**

### D.1 GitHub 结构精华（**实测抓取到的**，非转述）

#### D.1.1 qlib（Microsoft）—— **[实测]** `raw.githubusercontent.com/microsoft/qlib/main/qlib/contrib/data/handler.py`

抓到的原文要点：

```python
_DEFAULT_LEARN_PROCESSORS = [{"class":"DropnaLabel"}, {"class":"CSZScoreNorm","kwargs":{"fields_group":"label"}}]
_DEFAULT_INFER_PROCESSORS = [{"class":"ProcessInf"}, {"class":"ZScoreNorm"}, {"class":"Fillna"}]

class Alpha158(DataHandlerLP):
    def __init__(self, ..., infer_processors=[], learn_processors=_DEFAULT_LEARN_PROCESSORS,
                 fit_start_time=None, fit_end_time=None, process_type=PTYPE_A, ...)
    def get_feature_config(self):
        conf = {"kbar":{}, "price":{"windows":[0], "feature":["OPEN","HIGH","LOW","VWAP"]}, "rolling":{}}
        return Alpha158DL.get_feature_config(conf)
    def get_label_config(self):
        return ["Ref($close, -2)/Ref($close, -1) - 1"], ["LABEL0"]
```

| 它的做法 | 本项目缺什么 |
|---|---|
| **① 因子是「声明式配置」而非代码**：`{kbar, price, rolling}` + `windows/feature` → 因子集由**数据**决定 | 本项目 `FACTORS[name]["compute"]` 是**手写 Python 函数**。⇒ 枚举/组合/批量变异必须逐个手写。**这正是 `factor_generator` 的输入瓶颈（第 0 层）的工程根因** |
| **② 处理器管线分 `learn` / `infer` 两套**（`PTYPE_A`），`fit_start_time/fit_end_time` **显式传给处理器** | 本项目**靠自觉**：skill 写「**只喂 train 段**」（`_past_results_text` 只取前 70%），是**约定**不是**构造**。qlib 把「归一化统计量只能在训练窗上拟合」变成**API 签名的一部分** |
| **③ label 是显式声明** `Ref($close,-2)/Ref($close,-1)-1`（T+1 开盘买 T+2 收盘卖） | 本项目的 label = `_add_calendar_aligned_forward(df, h, entry_lag)`，**h 由调用方传**，且「pos−1/pos−h」的方向约定只在文档里 ⇒ **无法从产物反查 label 定义** |

#### D.1.2 Alphalens（Quantopian）—— **[实测]** `raw.githubusercontent.com/quantopian/alphalens/master/README.rst`

原文：

> The main function of Alphalens is to surface the most relevant statistics and plots about an alpha factor, including:
> **Returns Analysis · Information Coefficient Analysis · Turnover Analysis · Grouped Analysis**
> ```python
> factor_data = alphalens.utils.get_clean_factor_and_forward_returns(
>     my_factor, pricing, quantiles=5, groupby=ticker_sector, groupby_labels=sector_names)
> alphalens.tears.create_full_tear_sheet(factor_data)
> ```

| 它的做法 | 本项目缺什么 | 严重度 |
|---|---|---|
| **一个「因子数据契约对象」**：`(factor, forward_returns（多周期）, quantiles, groupby)` 一次性清洗好，**下游全部消费同一对象** | 本项目的第 3 层是**一个函数**，且「契约」是 docstring 散文（A.4） | **高**（第 3 层反复出问题的根因）|
| **Turnover Analysis 是一等输出** | **本项目因子层没有换手指标**（【实测】`_summ` 指标列零换手）；§B.2.3 已量化由此产生的成本口径不一致（更替率极差 **42×**）| **高** |
| **Grouped Analysis（按行业分组）内建** | 本项目有 `neutralize='sector,size'`（诊断轨，`:1145`）与 `_missing_mechanism_ok` 的行业偏差审计（gate9），但**没有「按组分别看 IC/收益」的输出** | 中 |
| **quantiles=5 分位组合**，默认不用 top-decile | 本项目硬编码 `selection=0.10`（`CompositeSpec.selection: float = 0.10`，`composite_definer.py:52`），**无分位曲线** | 中 |

#### D.1.3 WorldQuant 101 Alphas —— **[实测]** `raw.githubusercontent.com/yli188/WorldQuant_alpha101_code/master/101Alpha_code_1.py`

抓到的原文是一套**纯算子代数**：`ts_sum / sma / stddev / correlation / covariance / ts_rank /
rolling_rank / product / ts_min / ts_max / delta / delay / rank / scale / ts_argmax / ts_argmin /
decay_linear` —— 即 **factor = expression over operators**。

| 它的做法 | 本项目 |
|---|---|
| 101 个 alpha = 101 行表达式 ⇒ 枚举/变异成本 ~0 | **33 个因子 = 33 个手写函数**（审计时；现 **44**，§0.6）⇒ 第 0 层「挖掘」只能靠 LLM 写代码 + 沙箱（`factor_generator`），**首跑 11 条全 reject**【转述】 |
| 算子语义统一（`rank` = 横截面秩，`delta/delay` = 时序） ⇒ **前视由算子定义保证** | 本项目横截面/时序语义**分散在 33 个函数体里** —— 【转述】项目自己的 PIT 审计（`#317`）实证了三轮「方向/时点错」的修正 |
| **【转述】本项目已识别此缺口**：记忆 `finagent-akquant-assessment` 结论「**全冗余；唯一边际 = Alpha#101 表达式 DSL**」 | ⇒ 本审计**支持**该结论，并补一条理由：**它是第 0 层「输入扩充」（#352，本项目自认的 1 号根因）唯一能规模化的工程路径** |

#### D.1.4 RD-Agent（Microsoft）—— **[实测失败]** `raw.githubusercontent.com/microsoft/RD-Agent/main/README.md` **两次 fetch 均 `Request timed out`**
**⇒ 关于 RD-Agent 的结构，本次**未取得原文**，不写具体主张。**
（可确认的只有一件事：qlib 官方 README 【实测】把 RD-Agent 定位为
「LLM-Based Autonomous Evolving Agents for **Industrial Data-Driven R&D**」，
论文 `arXiv:2505.15155`「R&D-Agent-Quant: A Multi-Agent Framework for Data-Centric Factors and
Model Joint Optimization」—— **这行是抓到的原文。**）

### D.1.5 ⭐ 中文卖方金工（**team-lead 补的漏项，本节为并列主项**）

> **背景**：team-lead 的原始 brief 只写了 GitHub / 科研 / 反爬，**漏了中文卖方金工**。
> 用户点名问「有没有去学习**广发金工**等等机构」。本节补齐，并给出**实测可达性 + 抓到的真实内容**。

#### D.1.5.1 源可达性（**全部本次 curl 实测**，非推测）

> **测量时刻**：`2026-09-19 22:5x ~ 23:1x`（本机 local）。每条**先在目标 URL 上打一发**，
> 不靠推测；下面每行的「字节数 / 条数」都是**实测读数**。

| 源 | 列表/标题 | 正文 | 证据（实测读数） |
|---|---|---|---|
| **慧博 `hibor.com.cn/microns_18.html`（金融工程类目）** | ✅ **服务端渲染，可抓** | ❌ **JS + PC 客户端门槛**（「10秒免费下载安装慧博PC客户端」）⇒ **付费墙，不绕** | 列表 **78,029 B / 80 条**；详情页 **14,331 B**，正文 **0 字** |
| **东财研报 `reportapi.eastmoney.com/report/list`** | ✅ 200 JSON（含 `hits`/`data`/`encodeUrl`） | — | `hits=7279`（策略报告，2026-01-01~09-19） |
| **东财详情 `data.eastmoney.com/report/zw_strategy.jshtml?encodeUrl=<urlencoded>`** | — | ✅ **服务端渲染，含完整摘要正文** | **43,500 B**，已抓到 1 篇全文（见 D.1.5.2） |
| 东财研报中心 `data.eastmoney.com/report/` | ✅ 200 | ❌ **JS 壳** | 分类**只有** 个股/行业/策略/宏观/晨会/新股 —— **无「金融工程」类目** |
| `so.eastmoney.com/yanbao/s`（站内搜） | ❌ **JS 壳** | — | **13,592 B**，且**三个不同关键词返回同一字节数** ⇒ 结果不由服务端注入 |
| `search-api-web.eastmoney.com/search/jsonp`（`type=["researchReport"]`） | ⚠️ 可用但**索引只覆盖个股/行业研报** | — | 查「金融工程 多因子」→ `hitsTotal=2`，只回**三一重工/中联重科** |
| `hibor.com.cn/newweb/HuiSou/s`（慧搜） | ❌ JS 壳 | — | **13,213 B**，无结果行；与 team-lead 实测一致 |
| `gf.com.cn`（广发官网） | ❌ JS 壳 | — | 首页 **1,765 B**；`/article` 22,451 B 是公司介绍页 |
| **广发/华泰/招商/中信/天风/申万 的 金工报告** | ❌ 见下 | ❌ | 见下方标注 |

**⚠ 「0 条」的四类标注 + 精确的测量空间（`work-style-zero-four-kinds`）**

| 项 | 值 |
|---|---|
| **测的是什么** | `hibor.com.cn/microns_18_{2..10}.html`（**9 页**）的全部 `<a href="/data/*.html">` **标题** |
| **条数** | **720** |
| **匹配关键词** | `广发` `华泰` `招商` `天风` `申万` `中信` |
| **命中** | **0** |
| **类别** | **「测了没翻」** —— 源可达、类目非空、逐页扫过、**一次都没出现**。**不是**「零对象」（这些券商的金工报告在慧博**存在但属付费/机构版**）、**不是**「零触发」、**不是**「数学不可能」 |
| ⚠ **边界（不许外推）** | 只扫 **9 页 / 720 条**，**未穷举**；且**不含第 1 页**（`microns_18.html` 本身）。⇒ **只能说「这 9 页 720 条里 0 条」，不能推广为「慧博全站 0 条」或「全行业 0 条」**（`work-style-coverage-by-count`） |
| **方向的旁证** | 另一次扫描（13 页 / 768 条，含第 1 页）的券商分布里，**出现的是国信/财通/东吴/太平洋/南京/华福…**，与「头部六家不在免费类目」方向一致；但**该次只打印了 top-12**，**故它本身不构成「0 条」的证据** —— 我把两次的测量空间分开写，不合并。 |

**⇒ 结论**：① **「找」中文卖方金工报告，可达的免费入口是慧博的金融工程类目列表**（服务端渲染）；
② **正文在慧博是付费墙，不绕**；③ **东财是唯一能免费拿到完整摘要正文的通道，但它没有金融工程类目**
（金工报告主要走慧博/Wind/Choice）；④ **广发/华泰等头部券商在测过的 9 页 / 720 条里 0 条**（类别=**测了没翻**；付费/机构版，见上表边界）。

#### D.1.5.2 抓到的**一篇真实卖方因子研报全文**（【实测】，东财公开摘要）

**开源证券**（诸海滨, 杨懿宁）《北交所牛股基因解码：**小市值第一性原理×五因子模型**，构建可复制选股体系》
2026-09-13，`data.eastmoney.com/report/zw_strategy.jshtml?encodeUrl=Ua%2FQhexmVnAisiuM9gmRKiIFW1GGTnnhUyccD3vjEFA%3D`：

> 通过对 2022-2026 年全周期及分年度牛股的系统归因，我们提炼出北交所牛股**五大核心驱动因子，
> 按解释力排序依次为小市值风格、稀缺性、行业主线 Beta、成长性、低估值**。
> 1）**小市值是牛股第一驱动力**，全周期涨幅 Top10 牛股上市首日市值 20 亿以下占比达 80%，
> 低基数带来的高弹性效应显著…

#### D.1.5.3 卖方金工「在做什么」——**768 条真实标题的结构化统计**（【实测】）

> **样本与时刻**：`2026-09-19 23:0x`，源 = `hibor.com.cn/microns_18.html` 及 `_2`~`_13`
> （**前 13 页**，**非全站穷举**）。下表**分母 = 768 条已抓到标题的研报**。
> ⚠ **不外推为「慧博全站」或「全行业」的分布**。

**券商分布**（768 条）：国信证券 80 · 财通 58 · 东吴 50 · 太平洋 43 · 南京 40 · 华福 28 ·
江海 27 · 华西 25 · 开源 23 · 国元 20 · 华龙 20 · 华鑫 20
—— 该次**只打印 top-12**，故**不构成「头部六家 = 0 条」的独立证据**；「0 条」的证据是另一次 **9 页 / 720 条 / 关键词匹配 = 0** 的扫描（**测了没翻**，非零对象）—— 两次测量空间见 D.1.5.1 的边界表。

**内容类型分布**（可多标签，分母 768）：行业/板块轮动 4% · ETF/基金评价 3% · 风格/红利/主题 3% ·
多因子/选股组合周报 2% · 仓位/择时模型 2% · 因子表现/单因子专题 1% · 衍生品/基差 1% · 打新 0%
（**打新的 0 是「零对象」**：类目里根本没有打新报告，不是我漏看）。

⚠ **一个必须说清的口径警告（我自查抓到的）**：本次会话对同一类目跑过**两次不同的抓取**，
**分母不同，不可混用**：

| 次 | 页范围 | 过滤 | 条数 | 用途 |
|---|---|---|---|---|
| 第 1 次 | `microns_18.html` + `_2`~`_10`（**9 页**） | 无（全量 `<a href="/data/*.html">`） | **720** | 找「头部六家」 |
| 第 2 次 | `microns_18.html` + `_2`~`_13`（**13 页**） | 标题含 `证券`/`金融工程`/`多因子` | **768** | 券商分布 / 类型分布 |

**⇒ 下表与「0 条」结论用的是第 2 次（768）；D.1.5.1 里那句 768 也是它。**
**两次的结果都指向「头部六家 0 条」，方向一致**；但 **768 与 720 不是同一总体**，
**上表百分比只在 768 这个过滤后样本内成立，且只做「量级参考」**（`work-style-flip-same-caliber`：
跨口径不可套用）。

**含「因子」的标题 24/768（3%）**，抽 18 条（**这些就是卖方金工的「因子产品线」样本**）：

```
国信证券-多因子选股周报：动量因子表现出色，沪深300增强组合年内超额12.19%-260919
国信证券-多因子选股周报：SUR因子表现出色，中证1000增强组合年内超额21.48%-260912
国信证券-多因子选股周报：估值因子表现出色，中证1000增强组合年内超额20.51%-260829
山西证券-金工因子周报：Barra风格因子市场追踪-260914 / 0907 / 0831   ← 每周三期
源达信息-金融工程研究：规模因子十年回测，小市值溢价的检验与策略构建-260827   ← 直接对上本项目 size
源达信息-金融工程研究：ROE的引擎，资产周转率变动因子十年回测-260917
开源证券-市场微观结构研究系列（35）：高频资金流分布因子的构建方法-260904   ← 对上本项目 dt_inst_net 家族
开源证券-金融工程定期：开源交易行为因子绩效月报（2026年8月）-260828
开源证券-开源量化评论（129）：AI赋能投研体系，因子挖掘篇-260913   ← 对上本项目第 0 层
西南证券-因子选股系列：科技成长景气轮动与量化择时模型-260910
西南证券-机器学习因子选股月报（2026年9月）-260831
财通证券-金融工程市场周报：科创板块领涨，Beta、动量因子表现突出-260919
华宝证券-市场环境因子跟踪周报：缩量震荡，资金观望情绪浓厚-260902
```

**⇒ 卖方金工的产品形态（从标题结构读出）**：**以「定期周报/月报的因子绩效追踪」为主**
（国信多因子周报 / 山西 Barra 因子周报 / 开源交易行为因子月报 / 华宝市场环境因子周报），
**深度单因子专题是少数**，**且必配「指增组合的年内超额」作为交付物**
（国信：沪深300 增强 +12.19% / 中证1000 增强 +21.48%）。

#### D.1.5.4 本项目**缺什么**（逐条，与上面实测对照）

| # | 卖方有 | 本项目状态 | 判定 |
|---|---|---|---|
| S-1 | **定期「因子绩效追踪」周报/月报**（国信/山西/开源/华宝） | **有！** `factor_pnl_tracker.py` + `observation_factor_pnl`（【实测】**31,185 行 / 2,603 个交易日 / 12 条序列 / 2016-01-04~2026-09-17 = 10.7 年**）——**本项目独立造出了卖方的这件东西** | ⚠️ **不是缺表，是缺「给人看的交付物」**。⚠ **`observation_factor_pnl` 有代码消费者**：【实测】`web_server.py:2535` 注释「deadzone 只读 `observation_factor_pnl`」+ `:2539` 起子进程跑 `factor_pnl_tracker deadzone`（**死区带判定 + 破位飞书告警**）。**缺的是卖方那种「周报形态的输出」**，不是缺消费者。⚠ **这与 N5（`docs/factor-environment-map.json` **真零消费者**）是两件事，不可合并** |
| S-2 | **基准相对（指数增强）交付物** —— 「沪深300增强组合年内超额 12.19%」 | ❌ **本项目无「指增组合」概念**。`_backtest_series:1151` 的 `bench_ret = g["fwd_ret"].mean()` = **当日覆盖子集等权均值**，不是指数 | **缺，且是真缺口**。⚠ **必须同时写两句，避免误读**：① **内部口径自洽** —— 【转述】记忆 `finagent-factor-vs-index-benchmark` 明载 `bench_ret` 是子集均值、「**非 β 马甲**」，即本项目内部的超额**不是小盘 β 的马甲**；② **但与卖方不可比** —— 卖方全部用**指数**做基准，故本项目数字与「指增超额 12.19%」**不同口径，不可并列**。⇒ **不是「本项目超额是假的」，是「两把尺子不同」** |
| S-3 | **多因子选股周报里公开因子名 + 组合超额**（动量/SUR/估值…） | ❌ 本项目的 `_verdict` 是**判决**（PASS/FAIL），不是**组合绩效披露**；且 `factor_registry` 零消费者 | 缺 |
| S-4 | **Barra 风格因子体系作为常规追踪维度**（山西证券每周） | ❌ 本项目 `neutralize='sector,size'` 只有**两个**维度，且只在诊断轨（`:1162`）；无 Barra 风格暴露分解 | 缺（**与 §D.2 的「风格暴露」结论同向**）|
| S-5 | **单因子十年回测专题**（源达：规模因子/资产周转率因子） | ⚠️ 本项目**做过同款**（`reverify_factors.py` 42 次回测、FM 回归 11 因子、8 年面板） | **不缺方法，缺「把结论变成可交付物」** |
| S-6 | **高频资金流分布因子**（开源 微观结构系列 35） | ⚠️ 本项目有 `dt_inst_net`/`main_net_flow`/`super_large_flow`（**均已判死**） | 见 D.1.5.5 |
| S-7 | **AI 赋能因子挖掘**（开源 量化评论 129） | ⚠️ 本项目有 `factor_generator`（LLM 写码 + 沙箱 + 全闸门）—— **这块本项目不比卖方弱**（甚至更严：11 硬闸 + DSR + PBO） | **不缺** |

#### D.1.5.5 哪些**已被本项目证伪**，以及**为什么**（这是最有价值的一节）

| 卖方主张（**实测抓到的标题/正文**） | 本项目实测结果 | **为什么卖方会得出不同结论** |
|---|---|---|
| **小市值是牛股第一驱动力**（开源证券，2026-09-13，正文原文） | 【实测】本项目 `size(low)` h20 = **+1.61%**（唯一双 regime 稳健因子）—— **方向一致**。但【转述】NW-t 重验后 h10/h20 `net_t` **3.31/7.20 → 1.19/1.82 翻号 FAIL**，判「**size 是 β 非 α**」 | **卖方没有做「重叠窗口自相关校正」**。日频重叠 h 日窗口的裸 t 夸大 2.8~3.9×（本项目 09-07 实测量化）。**卖方的回测通常是月频不重叠或直接看组合超额，不需要 NW-t** —— 但本项目是**日频重叠**，必须校正 |
| **低估值**（开源五因子里排最后，仍列为驱动之一） | 【实测】`pe_ttm` h20 **+0.02%**、`pb` **+0.17%**；train/test 反转；判「价值=小市值马甲」 | 卖方的「低估值」在**北交所子集**内成立（**覆盖 3% 级子集**）—— 这正是本项目 `NARROW` 通道要处理的「窄而真」。**本项目当前用 5% 覆盖率地板把它切掉了**（见 `docs/decision-coverage-floor-20260919.md`）。**⇒ 这是两套口径的分歧，不是谁错** |
| **估值因子表现出色**（国信证券 2026-08-29 多因子选股周报标题） | 同上 —— 本项目估值族**全死** | **时间窗不同**：卖方标题是**当周**表现（`-260829`），本项目是全样本 2016-2026。**周度表现 ≠ 长期 alpha**。这恰好是本项目 `regime_warning`（`_verdict` 软告警）在管的事 |
| **Barra 风格因子追踪**（山西证券每周三期） | 本项目 `neutralize_warning` 的机制**正是**「alpha 是否只来自风格暴露」（`:970-974`） | **方法同源，粒度更粗**（2 维 vs Barra 10 维）。⇒ **S-4 是把 2 维扩到 Barra 维度，是增量不是重造** |
| **高频资金流分布因子**（开源 微观结构 35） | `dt_inst_net` 覆盖 **3.83%**、`main_net_flow`/`super_large_flow` **已死**（资金流=追高马甲） | 卖方用**分钟级**资金流构造**分布**（不只是净额），本项目用的是**日频净额**。⇒ **本项目测的是「净额水平」这一族，卖方测的是「分布形状」** —— 这是**未被本项目覆盖的子族**（`E.1` 族：研究产出因子进不了库的同一问题）|

**⇒ D.1.5 的一句话结论**：
**卖方的「因子产品线」本项目几乎都有对应件**（因子绩效追踪 = `factor_pnl_tracker`；单因子十年回测 = `reverify_factors.py`；AI 因子挖掘 = `factor_generator`），
**真正缺的是三样可交付物**：**① 指数基准（S-2）② Barra 风格暴露分解（S-4）③ 把已有结论变成「周报/组合超额」形态的交付物**（S-1/S-3；⚠ = **交付形态**缺，**不是「表没消费者」** —— `observation_factor_pnl` 有代码消费者，见 S-1 行）。

### D.2 科研：相对**现有的** BH FDR + Bonferroni(k=288) + PBO/CPCV，是**增量**还是**冗余**？

**先列现有的（【转述】+【代码事实】复核）**：

| 现有机制 | 位置 | 覆盖面 |
|---|---|---|
| 置换检验 p（N_PERM=1000, seed 固定）| `factor_backtester.py:1243` `_permutation_pvalue` | **单假设**（逐因子）|
| DSR 去膨胀（B&LP）| `:226 _deflated_sharpe`，`n_trials=DSR_N_TRIALS`（审计时 33 / **现 44**，§0.6）| 单假设，**分母只数因子**（§B.4 实测）|
| PBO（CPCV 单策略变体）| `src/agent/backtest_overfit.py` `pbo_single` | 单假设；【转述】「**对组合失明**」|
| BH FDR 三档（家族/全局/Bonferroni）| `src/agent/family_wise.py` | **只覆盖 `factor_hypotheses` 表**（【实测】17 行 / 14 行有 metrics）|
| Bonferroni k=288 | 约束干预侧（`constraint_*`）| **约束干预**，不覆盖因子库 |
| 11 硬闸 + NARROW 三值 | `_verdict` | 逐假设判决 |

**⇒ 增量判定（逐条，标「增量」/「冗余」）**：

| 外部结论 | 出处 | 对本项目的判定 |
|---|---|---|
| **多重检验必须按「试了几次」校正，阈值≈3.0（Harvey-Liu-Zhu）** | 【转述/外部知识】HLZ「…and the Cross-Section of Expected Returns」(RFS 2016) 与此前的 `t>3.0` 主张 | **冗余**（DSR + Bonferroni + BH 已在做同一件事）**但有一个真缺口**：**分母**。见 §B.4 实测：`DSR_N_TRIALS` = 33（审计时；现 44）而真实搜索面 ≥99（h 扫）/~5,214（含 params）。**⇒ 增量 = 「把 h 与 direction 的扫描计入分母」，不是「再加一个多重检验方法」** |
| **「组合很少打败最强单信号」（Goyal-Jegadeesh, "Composites of Anomalies"）** | 【转述/外部知识】 | **冗余**：本项目**已经有**正确的闸门 —— `vs_best_single`（`factor_backtester.py:1426-1443`，gate 6）。**本项目的问题是独立发现了一遍**（见 `finagent-composite-no-increment-float32`），**不需要再引入理论** |
| **「高度相关的多个信号应视作一个」（Novy-Marx, "Testing strategies based on multiple signals"）** | 【转述/外部知识】 | **增量（真缺口）**：本项目的 A4 新颖性阈值 **0.95**（§B.2.5），远松于该结论所要求的聚合。**这一条直接对应 §B.3 方案 B-II** |
| **Fama-French 因子结构 / 市值-价值-盈利-投资四维** | 【转述/外部知识】 | **冗余**：本项目已实测 value=小市值马甲、size 是 β 非 α（`finagent-reverify-all-factors`）—— 结论方向一致 |
| **momentum crashes（Barroso-Santa-Clara / Daniel-Moskowitz）** | 【转述/外部知识】 | **冗余**：等价于本项目的 `regime_warning` + `deadzone`（`factor_pnl_tracker.py:288-380` 的 floor/SE/滞回），已在做 |
| **风险平价 / 组合约束优化** | 【转述/外部知识】 | **增量（可试）**：对应 §B.3 方案 B-III，**但收益主要在回撤不在 alpha** |
| **IVOL 之谜 / MAX 效应 / Amihud 非流动性** | 【转述/外部知识】 | **增量（对第 0/2 层）**：本项目 FM 回归已实测 `idio_vol` 是**本项目测得的最强信号**（中性化 IC −0.0966, t=−9.95；正交后 −0.0454, t=−9.08）—— **但这三个因子至今不在 `factor_library.FACTORS` 里**（【实测】见 §E.1）。⇒ **增量不在「再学一遍理论」，在「把它接进库」** |

**⇒ 一句话**：外部科研对本项目的**增量**集中在**三个具体的工程缺口**
（多重检验**分母** / 冗余**阈值与口径** / **强信号进不了库**），
**不在**「再引入一套新的检验方法」——后者与现有 DSR+BH+PBO 高度冗余。

### D.3 反爬 / 数据获取（**要求：遵守 robots 与合理使用边界，不用于绕过付费墙或大规模抓取**）

**【实测】本项目已被封的痕迹**（本会话内可核到的）：`sina 456/429`、`baostock 超时`、
`东财 WAF`（【转述】记忆 `finagent-concept-board-chameleon`「Edge headless 破封但限频」、
`finagent-sina-kline-antiban` 有测试 `tests/test_sina_kline_antiban.py`）。

**可实施手段（全部在「合理使用」边界内：只取公开、免登录、有 robots 许可的行情接口；
限频到不造成对方负担；不绕付费墙；不做大规模抓取）：**

| # | 手段 | 本项目现状 | 判据 |
|---|---|---|---|
| **R-1** | **礼仪性限频 + 令牌桶**（每源独立 QPS 上限，退避指数 + 抖动） | 【实测】抖动**有**（`sina_client.py:443` `U(0.7,1.3)`，均值不变 —— 这是对的写法）；但**无统一限频器**：4 个客户端 × 3 种形状（§A.3.5）。⇒ 把 `_rate_limit/_throttle` 抽成一个 `TokenBucket`（每源一个实例，`QPS` 与 `burst` 显式声明），并把**每次请求的 (源, 时刻, 结果码)** 落一行审计表 | ① 每源的**429/456 连续次数**可数（当前不可）；② 任一源的 `QPS` 有**声明值**可核；③ 单列「今天总共打了多少次请求」—— **当前答不出**（没有统一计数器）|
| **R-2** | **会话轮换 / IP 维度控制** | 【转述】记忆 `finagent-ipv6-urllib-slow-root-fix`：Sina 15-20s 的根因是 **IPv6 不可达**，改 IPv4 优先后 **→0.19s** | ✅ **已修**。**注意**：这修的是**延迟**，不是封禁；别把两者混为一谈 |
| **R-3** | **备用源 + 字段降级** | 【代码事实】**存在**：`src/data/sources/source_chain.py` 的 `first_success()`（`:35`「按序尝试源链，返回第一个非空结果」）+ `record()/get_stats()` 成功失败计数。**⚠ 但它是个半成品**：① `record/get_stats` 的 `_source_stats` 是**进程内 dict**（`:18`），**不落库、不落盘** ⇒ 进程重启即清零；② `grep source_chain src/ scripts/ tests/` 的**生产调用点只有 2 处**，都在 `sina_client.py`（`:967`,`:1428`）；③ `get_stats()` **无生产消费者**（只有 `tests/test_sina_kline_antiban.py:493` 一条断言）| **真正的判据**：每源**失败率**与**回退次数**落一张表（如 `source_health(source,date,success,fail,last_ok,last_fail)`）。**当前答不出「本周 sina 429 了几次」** —— 统计存在但瞬态。**【转述】**另注：项目已发现「tushare 对 ETF 返回 0 条」这类**静默 0 结果**（backlog #177）—— **0 条必须与「无数据」区分**（`work-style-zero-four-kinds`）|
| **R-4** | **降低请求量：批量端点 > 逐股端点** | 【转述】`finagent-mairui-source`：mairui `lup`/`auction` 「1 股 1 次 = 全历史但净增量只 ov」；配额 500/天 | 配额账本已落地（【转述】backlog A14）。**建议**：把「配额」与「**增量价值**」一起记账（每次调用花掉多少配额、换回多少**新**行）|
| **R-5** | **错峰 + 与对方维护窗口错开** | 【转述】`finagent-open-freeze-root-fix`：同步无超时**阻塞心跳** ⇒ 已修后台线程 | ✅ |
| **R-6** | **不要用「破封」作为常态化手段** | 【转述】`finagent-concept-board-chameleon`：Edge headless 破封但**限频**，375/375 完成 | ⚠️ **本审计立场**：headless 浏览器绕过前端风控属于**灰区**；建议**只用于一次性回补**（历史补齐），**不做常态化抓取**，并把「一次回补」与「日常增量」在代码上分成两条路径（后者走官方/公开接口 + 限频）|
| **R-7** | **凭证卫生** | — | 按你的要求：**只报位置与形状，不打印值**。见 §F |

---

## §E 我**建议**但**没能验证**的东西（明确标注）

| # | 建议 | 为什么没验 | 怎么验 |
|---|---|---|---|
| ~~**E.1**~~ | ~~把 `idio_vol` / `amihud_illiq` / `max_ret_20` / `updown_vol_ratio` / `accrual_proxy` 等 10 个「研究产出因子」登记进 `factor_library.FACTORS`~~ | ✅ **已落地（审计期间被采纳）**：commit **`223d823`（2026-09-19 22:45:25）** ⇒ 【实测】`FACTORS count = 44`，11 个名字逐个 `in FACTORS` = **True**（含 `idio_skewness`，共 11 个），`DSR_N_TRIALS` 同步为 **44**，`tests/test_dsr_trial_count.py` 的不变量 `DSR_N_TRIALS == len(FACTORS)` **仍成立** | ⚠ **但它制造了一条新 FAIL（W-7）**：**`factor_registry` 仍是 35 行** ⇒ 【实测】`check_summary_consistency.py` 报 **FAIL**（11 因子未登记 + 原子加总 33≠44）。**处置见 §0.6.1/§0.6.2**：`seed` 是文档化默认处置（09-16 先例已收敛）但会留「铁律默认」待办；**三选一是口径决定，交用户**。**本文不改码，仅报** |
| **E.2** | **B-III 的「中性化前置」会降低 `neutralize_warning` 触发率** | 未跑组合回测 | 跑 `backtest_composite` 两组：现口径 vs 分量先 `_neutralize_cross`；比 `neutralized_test_excess` / `neutralize_warning` |
| **E.3** | **把 `_increment_trial_count()` 改为 opt-in（默认不写）** | 未改码（红线）；且需先确认无历史消费者（本次枚举的 3 处消费者全是「打印」）| 改后跑 `pytest -q` + `golden_test_generated.py`，确认 `trial_index` 字段仍在（可为 `None`）|
| ~~**E.4**~~ | ~~`_series_corr` 换横截面口径会新增拦截~~ | ✅ **已验（本次）** | 见 §B.2.5：口径差 `mean Δ=−0.108`、15/55 对差 ≥0.20；**但 0.95 阈值下两口径判决相同（0 翻号）⇒ 「新增拦截」在 0.95 下不成立，只在 0.70 下成立（+2 对）** |
| **E.5** | **`CAPACITY_MIN_AMOUNT` 参数化到账户后，`size` 类因子的判决会变** | 未跑 | 用 1e6 / 1e7 两档各跑一次 `_verdict`，比 `failed_gates` |
| **E.6** | **`max_names`（截面 N）参数化后「top-10%」与「前 50 名」净超额差异显著** | 未跑 | 加参数后跑 `selection=0.10` vs `N=50` 对照 |

---

## §F 我没做的部分与原因

| 项 | 状态 | 原因 |
|---|---|---|
| **33 因子的完整相关矩阵** | ❌ **只测了 11 个**（量价技术族 + 估值族 + size）| 探针诚实边界（§0.3）：另外 22 个需要事件/财务/研报/行业表，复刻装载链会引入**重实现漂移**（第一版已被标定闸拦下）。**不外推到稀疏事件族** |
| **`compute_composite` 的真实组合贡献分解** | ⚠️ **部分**：名义贡献 1/n 是**可证明的代码事实**（§B.2.1）；有效贡献需跑面板组合回测，未跑 | 时间/内存；改为用**更便宜且更有信息量**的换手率 + 冗余结构代替 |
| **RD-Agent 的结构** | ❌ **未取得** | `raw.githubusercontent.com/microsoft/RD-Agent/main/README.md` 两次 `Request timed out`；**不编造** |
| **科研文献原文** | ❌ **未取得** | 引擎池**降级**（`healthy=1/5`）+ 品牌名碰撞，学术检索返回无关结果（§D 开头已记录原始返回）。§D.2 的科研部分标为**【转述/外部知识】** |
| **广发金工 / 华泰金工 的具体报告** | ❌ **未取得，且判定为付费墙** | 【实测】慧博金融工程类目 **9 页 / 720 条标题里广发/华泰/招商/中信/天风/申万 = 0 条**（类别=**测了没翻**，非零对象；未穷举，不外推）；慧博详情页正文是 JS + PC 客户端门槛（「10秒免费下载安装慧博PC客户端」）。**按红线不绕付费墙**，记「不可达」。**⇒ 代之以：慧博金融工程类目的 768 条真实标题（已抓）+ 东财公开摘要的 1 篇全文**（§D.1.5）|
| **卖方单因子研报的正文（深度专题）** | ⚠️ **只取到 1 篇** | 东财只给**策略报告**的公开摘要；慧博正文付费墙。**开源证券/源达信息的「十年回测」类专题只有标题**（已列入 §D.1.5.3）|
| **`/browse` 浏览器路径（team-lead 已授权）** | ❌ **本次未使用** | 先用 curl 打通了东财 `reportapi` + 慧博类目列表两条**服务端渲染**路径，已取到可引用材料；浏览器只对**JS 渲染页**（慧博慧搜、东财站内搜、`gf.com.cn`）才有必要，**这三条已判定为「列表可用但正文付费墙/无类目」，不是必须** |
| **外部凭证扫描** | ⛔ **未做**，也不应做 | 按你的红线：**只报位置与形状，不打印任何值的任何字符**。本次审计**未打开** `.env`、**未读** `credential-rotation-20260919.md` 的内容、**未 grep** 任何 token/key 字面量。若需凭证位置清单，应由**专门的一路**按「只报位置+长度」的 brief 执行 |
| **`market_data.db` 的任何写操作** | ⛔ **零** | 全程 `mode=ro` URI。**副作用核查**：`factor_trial_count.json` mtime 仍为 `2026-09-19 01:02`（探针运行前后未变）|
| **源码修改** | ⛔ **零** | 只新增了一个只读探针脚本 `scripts/_probe_turnover_corr_readonly.py` |
| **git 写操作** | ⛔ **零** | 未执行任何 `git` 命令 |
| **交易路径** | ⛔ **未碰** | 只读查询了 `sim_positions`/`exec_*` 表的行数 |
| **#344 研究轨信号日志出口** | ❌ 未评估 | 属第 8 层，但 backlog 列为「已解锁待做」；本次聚焦因子层设计，未展开 |

---

## §G 一页纸结论

1. **最大的结构缺陷不是「某处写错了」，而是「第 6/7 层的三个出口全部零消费者」**——
   判决→登记（W-1）、人审队列（W-3/W-4）、登记簿（A.0）。
   **因子子系统的产出目前无法到达任何账户**：`sim_positions`/`exec_positions`/`exec_fills` 全 0 行
   （【实测】），唯一的因子接线（红利低波/恐慌时机）跑在第三个账户 `execution_track` 上，
   而它的 ¥50 万**全额在 GC001 逆回购里**。
2. **「权重设计」在本项目的因子层不存在** —— 唯一抽象是 `{-1,0,1}`（设计如此，非疏忽），
   名义贡献恒为 `1/n`；而 CLI 筛股器用的是**另一套手工权重**，其中 `value` 预设 **65% 权重**
   压在 `DEAD_EVIDENCE` 已证伪的因子上（【实测】）。
3. **最该先做的三件事**（按「成本/收益」排序，全部不引入新拟合参数）：
   ① **实测换手率并据此修成本口径**（§B.3 B-I，暴露了成本项与更替率**无关**、极差 42×）；
   ② **判决→登记自动接线**（§C.2 ①，一行调用 + 队列加一个读者）—— 最便宜、修的是「产出无法到达任何账户」这个最大断层；
   ③ **`_series_corr` 换横截面口径**（§B.3 B-II）—— ⚠ **实测把它从「能捞回组合增益」降级为「口径正确性修复」**
   （有效独立因子数 6.02/11 ⇒ 真实冗余面比名义大 1.83×，但 0.95 阈值下两口径**判决相同**，本轮 0 翻号）。
4. **多重检验的真缺口是「分母」不是「方法」**：`DSR_N_TRIALS` = 33（审计时；**现 44**，见 §0.6），
   而 h×direction 扫描的诚实下界是 **99**（现 132），含 int 参数网格是 **5,214**（现 5,280）（【实测】）；
   而 BH/Bonferroni/PBO **没有一个覆盖因子库自身的这次扫描**（§B.4）。
5. **外部学习的增量集中在「把已有结论接进系统」，不在「再学一遍」**：
   `idio_vol` 是本项目测到的**最强信号**（正交 IC t=−9.08），**却不在 `factor_library` 里**（E.1）。
6. **⚠ 审计期间的上游变更（§0.6/§0.6.1，新增 W-7）**：commit `223d823`（**2026-09-19 22:45:25**）
   采纳了本文 §E.1（`FACTORS` 33 → **44**），但 **`factor_registry` 未同步（仍 35 行）** ⇒
   【实测】`check_summary_consistency.py` **此刻 FAIL**。
   **处置（三次收敛后定稿）**：`seed` 是 `dead` 双重语义下的**文档化默认**（`factor_registry.py:15`）
   且 **09-16 有先例**（那 5 个现已 **5/5 补齐证据**）—— 但它**修不好不变量 3**（【实测】dead 28→39，
   证据仍 28），留下的红是**一张准确的「待办清单」**（「这 11 个还没有证伪证据」），**不是新缺陷**。
   ⇒ **真结论：这 11 个「已入库、未评测」因子在四态里没有诚实位置；三选一（①跑 seed ②等 verdict
   ③加第 5 态）都触碰用户永久批评②，是**口径决定不是技术决定**，交用户裁**（③ 还会撞
   `factor_registry.py:17` 的铁律「未登记一律视为 dead」= 安全方向松动）。
7. **中文卖方金工（D.1.5）—— 本项目几乎都有对应件，缺的是三样「可交付物」**：
   【实测】慧博金融工程类目 768 条真实标题（前 13 页，非全站）显示，卖方产品形态 = **定期「因子绩效追踪」周报** +
   **指增组合年内超额**（国信：沪深300增强 +12.19% / 中证1000增强 +21.48%）+（少数）单因子十年回测专题。
   本项目的对应件：因子绩效追踪 = **`factor_pnl_tracker`（已在跑，31,185 行 / 2,603 交易日 / 10.7 年）**、
   单因子十年回测 = `reverify_factors.py`、AI 因子挖掘 = `factor_generator`（**不比卖方弱**）。
   **⇒ 真缺三样**：① **指数基准**（本项目 `bench_ret` 是**覆盖子集等权均值**，不是指数 —— 卖方全用指数）
   ② **Barra 风格暴露分解**（本项目只有 `sector,size` 两维且只在诊断轨）
   ③ **把已有结论变成「周报/组合超额」形态的交付物**（⚠ 该表**有**消费者，缺的是交付形态）。
   **并抓到一篇真实卖方因子研报全文**（开源证券《北交所牛股基因解码：小市值第一性原理×五因子模型》，
   2026-09-13）：其 **「小市值是第一驱动力」「低估值排最后」** 与本项目实测
   （`size(low)` h20 **+1.61%** 唯一双 regime 稳健；`pe_ttm` **+0.02%** / `pb` **+0.17%** 估值全死）
   **方向一致**；差异的**原因是口径**：卖方不做日频重叠窗口的 NW-t 校正（本项目实测裸 t 夸大 2.8~3.9×），
   且卖方的「当周因子表现」≠ 本项目「全样本 alpha」。
