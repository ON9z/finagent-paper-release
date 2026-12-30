# 因子系统 0-8 层审计（第 4–8 层）—— evidence-20260919-factor-l24

> **基准线已更换**：本文以 **`docs/factor-system-0-8-layer-audit-20260916.md`**（#351，09-16 调仓日）为准。
> 早前引用的 `docs/factor-architecture-v3-20260918.md`（13 环节）**降为参考**，仅用于交叉引用。
> **审计范围**：第 **4 回测检验 / 5 闸门判决 / 6 状态登记 / 7 进化闭环 / 8 执行**。
> 第 0–3 层由 `factor-audit-l01` 负责，本文**只引用不越界**（凡涉及处已显式标注）。
> **取证时刻**：2026-09-19 01:22 – 01:26（今日为**周六**，最后交易日 09-18）。
> **并发编辑基线**：`src/agent/factor_backtester.py` mtime = **2026-09-19 01:07:35**（90856 B）——窗口内未变。
> 本报告全部行号对该版本有效。
> **红线**：只读连接（`mode=ro` + `busy_timeout=5000`）· 未改生产代码 · 未做 git 写 · 未重跑回测 · 未杀进程。

## ⚠️ 副作用披露（违反「只写一个文件」之处，如实报告）

跑 `scripts/audit_write_paths.py` 复验 §四 时，该脚本**按其设计**重写了 `docs/write-path-audit.snapshot.json`
（`generated_at: 2026-09-19T01:22:57`）。该脚本自身的 DIFF 段显示 **`(无变化)`** ⇒ 快照的 key 集合与上次
**语义完全一致**，仅刷新了时间戳。**无信息损失，但确属我造成的计划外写入，特此披露。**

---

# §A 强制复验：§五「8 项『已修』逐项验证」逐条重做

**方法**：不采信文档结论。凡可复跑的重跑（原始输出照录），不可复跑的读码定位 + 给出行号。
共 8 项。**落在本范围（层 4–8）的 6 项** + 越界 2 项（标注交由 l01）。

| # | 项 | 层 | 本次独立复验方法 | 实测结果 | 判定 |
|---|---|---|---|---|---|
| 1 | **#60 成本模型 ~2× 高估** | 4 | 读常量 + **查消费者** | `:72 BASE_COST=0.001` · `:73 BASE_COST_PRE=0.0015` · `:71 STAMP_DUTY_CUTOFF="2023-08-28"` · `:74 ILLIQ_COST=0.001` · `:75 COST_CAP=0.0075` · `:60 ROUNDTRIP_COST=0.0015`。**且 `BASE_COST_PRE` 确有消费者**：`:1105 base = np.where(df["date"] < STAMP_DUTY_CUTOFF, BASE_COST_PRE, BASE_COST)` | ✅ **仍生效，且已超出文档记载**（09-16 新增印花税时段分档）。⚠️ 但见 **F2**：落盘签名不完整 |
| 2 | **#64 float32 rank 翻转** | 4 | `grep -rn float32 --include=*.py src/` | `src/agent/` 下**仅 `memory.py:145-150`（嵌入向量，有意）**；其余命中全在 `src/ml/`（已下线）。`src/agent/consensus_pool.py:24` 是**注释引用**非代码 | ✅ **仍生效**（与 #351 记载一致，属状态验证非 diff 验证） |
| 3 | **#172 ledger schema非法+崩也落库** | 7 | 读 `factor_researcher.py` 调用点 | `_record_failed` 定义在 `:532`；调用点 **`:592`（schema非法）** 与回测崩溃分支**均在**。函数注释明确「不落库 = 结构失败静默丢」 | ✅ **仍生效** |
| 4 | **#329/#330 信号层 vs 持仓 disjoint** | 8 | 查文档 + 查数据流 | 该条是「文档化判定」（`signal-vs-execution-disjoint.md`），非代码修复 —— 文档存在即成立 | ✅ **仍生效**（性质=文档，非代码） |
| 5 | **#334 追涨闸 8 闸 0 触发** | 8 | 不重跑（`_chase_asof_audit.py` 需回测），读码 + 采信文档 | 该条判据是「0 触发 = 接线前非配置错」 | ⚠️ **未独立抽验**（据称）—— 见 §G |
| 6 | **#342 3 处机械 SELL 直写加 READ_ONLY** | 8 | **逐处读码** | **3/3 处全部命中**：`:2417-2418`（隔夜跳空止损）· `:2547-2548`（T+3 到期）· `:2677-2678`（死资金止损/止盈），均 `if FAST_TRACK_READ_ONLY and … in FAST_TRACK_ACCOUNTS: continue/return`，注释「09-15 补」 | ✅ **仍生效**。⚠️ 但见 **F3**：这 3 处**仍绕过 place_order 闸门** |
| 7 | **#214 shift(h) 消费方泄漏**（越界：层 3，但覆盖层 7 的 param_tuner/constraint_judge） | 3/7 | **重跑** `python -m src.agent.shift_audit` | `**12/12 干预无前视泄漏。**` 逐行 PASS（dd_off/de_risk/ma_filter/vol_target/vol_band/kelly/own_vol_target/own_dd_off/own_ma/ema_filter/state_switch/shrink_kelly） | ✅ **仍生效**（原始输出照录） |
| 8 | **#322 慢因子 PIT side=left** | 3 | 越界（l01 范围） | 未复验 | ➖ **交由 l01** |

## §A.1 我额外发现：§四 引用的两个背书脚本，一个已修、一个没查它声称的东西

| 脚本 | §四 的用法 | 本次复跑结果 |
|---|---|---|
| `scripts/check_summary_consistency.py` | 「对账 PASS」作为**层 2/6 的核心证据** | ✅ 复跑 PASS：`33 原子 + 2 wired = 35`；`live0/observing5/dead28`；三组加总自洽。**但**它**只查维度/状态/子分类的加总**，**不查 `factor_registry ⇄ factor_interventions` 的留痕完整性**（grep 该脚本无 `interventions` 字样）⇒ §四 用它给「层 6 ledger」背书是**证据与结论不匹配** |
| `scripts/audit_write_paths.py` | 「18/18 经闸」 | ✅ 复跑 18/18 经闸。**且文档记载的「`_load_prev()` git 崩溃 bug」已不存在** —— DIFF 段正常输出 `(无变化)` 并成功写快照，`_load_prev` 现读 `docs/write-path-audit.snapshot.json`（`:46`）。⇒ **该 bug 是 09-16 之后修的，文档状态列未回填** |

---

# §B 第 4–8 层逐条状态（以 #351 的 §二/§四 为对照）

| 层 | #351 记载 | 本次实测 | 依据 |
|---|---|---|---|
| **4 回测检验** | ⚠️ 等权偏小盘(M3)+selection=0.10 固定(M2)，#198 部分扫 | **⚠️ 仍开** | `factor_backtester` 无市值权/逆波动率权；`factor-lifecycle-audit.md:58-61`(M3) 仍为待办 |
| **4** | ✅ 成本模型高估已修 | **✅ 仍生效**（并已扩展） | 见 §A #1；新增 `STAMP_DUTY_CUTOFF` 时段分档 |
| **4** | ⚠️ float32 rank 翻转 | **✅ 已修** | 见 §A #2 |
| **5 闸门判决** | ✅ 覆盖闸门 20% → NARROW 三值(#220) | **代码在，但 ✗ 三值中两值不可达** | `:939-944`/`:981` 实现完整；但 `NARROW` 要求「除覆盖外全过」，而实测 **net_t 与 capacity 两闸 100% 失败**（§C-F5）〔**scope 注**(09-19 由 factor-defects 补)：此 100% 是**本文件总体**(`reverify_factors.json`, 42 行 = 14 因子×h5/10/20)的读数，**已在原总体复现 42/42·42/42·42/42** ✓。换总体数字会变：109 行 jsonl 总体(10 split + 99 NW-t)实测 DSR 108/109、net_t 105/109、**容量闸门 0/109** ⇒「NARROW 不可达」结论两边都成立，但**机制随总体不同**，勿跨总体套用本行数字〕⇒ **NARROW 与 PASS 同样不可达**。`NARROW` 在 42 条 OOS + 17 条 DB 记录中出现 **0 次** ⇒ **#220 是「已实现但零触发」** |
| **5** | ⚠️ PBO 翻号否决仍 backlog | **⚠️ 仍开，且比记载更弱** | backlog 主账 `:156` 实测：仅 `reverify_split_0.7.py:57 PBO_VETO=0.8`，**只在 `_label()` 里拼一个展示字符串**（`:80-81`），**不写登记簿、不改 verdict、从未触发**；`constraint_judge._gate4_pbo` 是恒 pass 软闸 |
| **6 状态登记** | ✅ live=0 是诚实 | **✅ 成立** | `check_summary_consistency.py` 复跑：35 = 33+2，live0 |
| **6** | ⚠️ 干预日志 ledger append-only 全程留痕需复核 | **✅ 实测完整（1:1）**，但**无任何standing 检查守着** | 实测 `factor_registry=35` / `factor_interventions=35`，**双向零孤儿**（`registry − interventions = []`，反向亦空）；`who` 分布 = `evidence:28 + seed:7`。⚠️ 见 **F4**（潜在失守路径） |
| **7 进化闭环** | ✅ 假阴性周度复验（symmetry 接 weekend，#221） | **✅ 实测为真**（**此处我先前判断错误，已更正**，见 §F） | `weekend_pipeline.py:169-178`（`step_factor_symmetry` → `scripts._spike_dead_symmetry`）· Windows 计划任务 `FinAgent_Weekend`（`register_weekend_task.ps1`：**Weekly Saturday 09:00, WakeToRun=True**，`_weekend_task_result.txt` 回读 `state=Ready`）· 日志实测运行日 = **08-29 / 09-05 / 09-12**（周一 09-19 09:00 为下次） |
| **7** | ✅ LLM 切分感知泄漏修复 | **✅ 仍生效** | `factor_researcher.py:384-386`：只喂拟合段（前 70%）统计，validate 段显式不给 LLM |
| **7** | ⚠️ tune 段 PBO 选参 skip | **❓ 诚实边界** | 与 #351 判定一致，非 bug |
| **8 执行** | ⚠️ 信号层 vs 持仓 disjoint | **✅ 文档化成立**；**但根因比我先前所述更强** | 见 §D |
| **8** | ⚠️ 追涨闸 8 闸 0 触发 | **✅ 判据成立**（未独立抽验） | §A #5 |
| **8** | ✅ #342 3 处机械 SELL 直写 | **✅ 仍生效** | §A #6 |
| **8** | ⚠️ #344 研究轨信号日志出口 | **⚠️ 仍开** | backlog 主账 `:157` 与 `:447` 均记 `开`；且其完成后**会新建 INSERT 写路径**，须重跑 `audit_write_paths.py` |

**收敛**：#351 的 §二/§四 在我范围内共 14 条 —— **✅ 维持 6 · ⚠️ 仍开 4 · ❓ 诚实边界 2 · ✗ 名义已修但零触发 1（#220）· ➖ 越界 1**。
**未发现「已修」里存在假阳性**（这正是 09-19 总账 P0 的病：4 项里 3 项过期状态——本范围内的 6 条 ✅ 经复验**全部为真**）。

---

# §C 新发现

## F1 —— 「声明与实际不符」同类挖掘（承 brief 的追加重点）

brief 点名 `_REJECT_SOURCES`。**实测：该条已由另一成员于 09-19 01:04 自我订正**（`factor_researcher.py:813-820` 已写明「原注释『写入侧与迁移侧共用』**不实**，在此订正」+ 证据指向 `docs/evidence-20260919-review.md` 发现 ⑤C）。
⇒ 我不重复报它，而是**顺着这条线找到了 4 个同类新实例**：

| # | 声明处 | 声明 | 实际 | 后果 |
|---|---|---|---|---|
| **F1a** | **`param_tuner.py:10`** | 「干预库(**9 个**, 两个正交维度)」并列出 9 个名字（dd_off/de_risk/ma_filter/vol_target/vol_band + kelly/own_vol_target/own_dd_off/own_ma） | **`len(pt.INTERVENTIONS) = 12`**（实测）。缺列 **`ema_filter` / `state_switch` / `shrink_kelly`** | ⚠️ **落在多重检验分母上**。实际代码用 `constraint_judge._N_INTERVENTIONS = 12`（**正确**），`k_total = 24 × 12 = 288` 无误；但**任何按 docstring 复算的人会得 24×9=216**，Bonferroni 阈值差 33%。与 `_REJECT_SOURCES` 同病：口径散落多处，只有一处是真源 |
| **F1b** | **`factor_backtester.py:1320`** | `res["cost_model"] = {"base": BASE_COST, "illiq": …, "cap": …}` | **漏报 `BASE_COST_PRE` 与 `STAMP_DUTY_CUTOFF`** —— 而 `:1105` 的实际计算**按日期在两者间切换** | ⚠️ `cost_model` 被 `scripts/reverify_nw_t.py:94-96` 当作**口径签名**用来判「同口径可跳过 / 异口径强制重跑」。签名缺了定义 2016-2023（≈70% 样本）成本的那两个常量 ⇒ **两次成本口径不同的运行会被误判为同口径** |
| **F1c** | `constraint_judge.py:68` `_N_INTERVENTIONS = 12` / `:67 _PARAM_SEARCH_N = 24` | 二者相乘 = 全局 Bonferroni 分母 | **实测值与实际一致（12 ✓ / 9 粗扫 ✓）**，**但无任何测试守着** | ⚠️ **潜在**。对照：`DSR_N_TRIALS` 漂移修好后**配了回归测试**（`tests/test_dsr_trial_count.py:23`）；而 sibling 常量 `_N_INTERVENTIONS`/`_PARAM_SEARCH_N` 在 `tests/` 下**零引用**（grep 无命中）⇒ **同一类 bug 只修了一半** |
| **F1d** | `scripts/reverify_split_0.7.py:57` `PBO_VETO = 0.8` | 名为「PBO 否决」 | 只在 `_label()`（`:78-85`）里拼展示字符串，**不写登记簿/不改 verdict/从未触发** | 与 backlog `:156` 记载一致 ⇒ 属**已知**，我仅确认其为真 |

## F2 —— 判决恒为 FAIL：两闸门 **42/42 全失败** ⇒ 三个 verdict 值中两个不可达（层 5）

**方法**：读 `reverify_factors.json`（42 条 = 14 因子 × h5/10/20，`_verdict` 全字段产物），对 `failed` 列表计数。

| 闸门 | 失败 | 占比 |
|---|---|---|
| `test动态成本后净超额显著为正(net_t>=2)` | 42 | **100%** |
| `DSR>=0.95(去膨胀,T=165)` | 42 | **100%** |
| `容量闸门(选中股中位日成交额>=1000万)` | 42 | **100%** |
| `test超额>0且\|t\|>=2` | 37 | 88% |
| 其余 4 闸 | 20–27 | 48–64% |

**sole-fail = 0 条** ⇒ 改任何**单个**闸门都不翻转任何判决。
`verdict = "PASS" if not failed else ("NARROW" if narrow_note else "FAIL")`（`:981`）⇒ 既然两个闸门恒失败，
**`PASS` 与 `NARROW` 都不可达，三值判决实际恒为 `FAIL`**。层面 #220 的 NARROW 因此是「已实现但零触发」。

**诚实边界**：`net_t>=2` 与 `capacity` 单独看**都可能是真约束**（微盘确实买不进）。本发现只主张
「两者同时 100% 失败使判决丧失判别力」，**不主张应放宽**。容量闸门动态化早在
`docs/factor-lifecycle-audit.md:104`(C2) 已列为待办 ⇒ 那部分**属已知未修，不是我新发现**；
我新增的是**它与 net_t 叠加后判决退化**这一后果。

## F3 —— 层 8 的闸门覆盖只覆盖**一半写通道**（承 brief 的「 bypass 写入路径」）

**方法**：解析 `audit_write_paths.py` ① 写面穷举（74 处）并按目标表分类。

```
① 写面穷举 = 74 处
其中【直写交易表】(sim_orders / sim_trades / sim_positions / sim_portfolios) = 33 处
  16  src/agent/trading_daemon.py
  12  src/simulation/portfolio.py
   3  src/simulation/corporate_action.py
   2  src/replay/driver.py
```

而 `audit_write_paths.py` 的「**18/18 经闸**」只枚举 **`place_order` 调用点**，闸门
（结构判定：`def place_order@140 < 闸@167 < execute_buy@208`）**在 `place_order` 内部**。

⇒ **`place_order` 之外的 33 处直写交易表者，按构造就在闸门外。** 分类后：
- `portfolio.py:431-452`(execute_buy) / `:654-661`(execute_sell) —— **在闸门内**（由 `place_order` 调用）✓
- `corporate_action.py`（分红/送转）与 `replay/driver.py`（日重置）—— 非订单流，合理 ✓
- **`trading_daemon.py` 的 16 处 = 3 个机械卖出函数**（`_check_overnight_gap` / `_check_t3_exit` / `_check_stop_loss_portfolio_sqlite`）—— **唯一「既产生订单、又绕过 place_order」的通道**。

它们的守门是 #342 后加的 `FAST_TRACK_READ_ONLY`（§A #6 已验 3/3 在），**但那是另加的手工守卫，不是闸门**：
生死簿（`DEAD_BUY_SOURCES`）、分级、`gate_rejections` 落库**都只在 `place_order` 内** ⇒
**这 3 条路径的卖出不进 `gate_rejections`，在闸门审计里不可见。**
（`factor_graveyard` 只挡 BUY、SELL 永远放行 ⇒ 业务语义无碍；缺口在**可观测性**。）

## F4 —— 层 6 的 1:1 留痕**当前成立但无守卫**，且存在静默失守路径

- **当前实测**：`factor_registry=35` ⇄ `factor_interventions=35`，**双向零孤儿** ⇒ #351 的 ✅ **成立**。
- **无守卫**：`tests/` 下 grep `factor_registry|factor_interventions` **零命中**；`check_summary_consistency.py` 也不查这层 ⇒ 无任何 standing 检查。
- **静默失守路径**：`register()`（`:152`）**有**枚举闸门（`if state not in STATES: raise`）与「干预必须给出 why」铁律；
  但 **`seed()` 的 28 条 dead 行走裸 `INSERT OR IGNORE`（`:270-280`），绕过 `register()`** —— 不加 `factor_interventions` 行
  （注释自述「避免 28 条噪音」⇒ **设计如此**，不报缺陷）。当前 1:1 由 `annotate_dead()` **后补** `who='evidence'` 达成。
  ⇒ **若新增一个进 `FACTORS` 但不在 `DEAD_EVIDENCE` 的因子，`seed()` 会写出「无干预记录」的 dead 行，
  1:1 静默失守且无人报警。** 这是**潜在**缺陷（当前零实例），判据=加因子后重跑我的对账查询。

## F5 —— 存量判决一律「无口径签名」，且**全部早于 09-16 成本模型改动**（层 4/5）

| 产物 | mtime / 时刻 | 签名字段 | 问题 |
|---|---|---|---|
| `reverify_factors.json`（42 行） | **09-12 17:45** | **`cost_model` / `split` / `net_of_friction` / `code_sha256` 全为 `None`**（实测 keys 并集只有 13 个字段） | `reverify_nw_t.py:94-96` 自订规则：「口径字段不全 ⇒ 视为异口径, 强制重跑」⇒ **这 42 条按自家规则已不可与现行口径比较** |
| `factor_hypotheses.metrics`（17 行） | — | **`test` 恒为空 dict `{}`** ⇒ `excess_std/skew/kurt/n_eff` 全缺 | DSR 闸门**无法重算**（且带有旧漂移值 `T=173..180`） |
| `constraint_trials.json`（5 条） | **09-11** | 评审时的 gate4 语义未记录 | 见 F6 |

**叠加**：09-16 的成本模型改动（`BASE_COST_PRE` 时段分档）**把 2016-2023 的成本上调**（注释自述「旧 BASE=0.001 统一套全期, 对 2016-2023(~70%样本)**低估 ~5bp**」）⇒ 成本升 ⇒ 净超额降 ⇒ **重跑只会更差，不会救活任何因子**。这为既有结论「42 条 OOS 全 FAIL 成本修正救不活」**再加一层**：09-16 之后仍未重跑。

## F6 —— `constraint_judge` 关 4 由硬闸改恒过但存量未重算 ⇒ 出现**唯一失败闸门**行（层 5/7）

`constraint_judge.py:377-397 _gate4_pbo` **三个 return 分支全部 `pass: True`**（`:388/:390/:392`），
docstring 自述「(#218 审计)…**不 fail 任何候选(always pass)**」⇒ **设计如此，不报缺陷**。

但存量 `constraint_trials.json`（5 条，全 `attempted_at=2026-09-11`）里：
```
failed_gate 分布 = {"1_incremental":1, "1_incremental,4_pbo":3, "4_pbo":1}
```
其中 **`ma_filter × sector_rel_ret, h=20, param=115` 的 `failed_gate` 恰为 `"4_pbo"` —— 唯一失败闸门**。
`judge()` `:505-507`：`failed=[g for g in gates if not g["pass"]] → status="T1" if not failed else "T0"`。
⇒ **现行代码下该 trial 的 `failed=[]`，`status` 应为 `T1`（存量记 `T0`）。**

**分类（依 `.claude/skills/factor-flip-rules.md` 铁律二）**：这是**口径变化/方法变化**（同数据同窗口，**闸门语义**由硬闸改恒过），
**不是「同一口径翻转」**。该 skill 明示「当前无同口径两测点 → 真翻转零对象」——**本次亦未发现任何同口径翻转（0 条）**。

## F7 —— 层 9 观察层死区**结构性不可达**（回答 `factor-lifecycle-audit.md` L1 悬案）

`factor-lifecycle-audit.md:96-98` 自问：「4 观察因子全 OBSERVING，从未触发 BROKEN——是「没漂移」还是「触发条件太钝」，当前分不清。」
**答案：两者都不是 —— 样本从未达到下限。**

实测（逐行复现 `_oos_stats` 的筛选 `date > freeze AND net IS NOT NULL AND w_final > 0`，`freeze=2026-08-07`）：

| 因子（配置内 4 条有 expected 的） | freeze 后行数 | net 已实现 | 其中 `w_final>0`（=`n_raw`） |
|---|---|---|---|
| `dt_inst_net:ma_filter:h20` | 29 | 9 | **1** |
| `dt_inst_net:ma_filter_kelly:h20` | 29 | 9 | **1** |
| `dt_inst_net:ma_filter:h60` | 29 | **0** | 0 |
| `size:h20` | 29 | 9 | 9 |

`:329-330` `n_raw < 2 → return (None,None,0,n_raw)`；`:354` `n_bets < min_bets` ⇒ `_transition` **直接返回
`OBSERVING` 且把 `consec_out` 清零**。DB 实测 `observation_deadzone_state` 4 行：`OBSERVING` / `oos_sr=NULL` / **`n_bets=0`** / `consec_out=0` —— 完全吻合。

**算术**：`n_bets ≈ n_raw/h`，`min_bets=20`，`h=20` ⇒ 需 **≈400 交易日**前向净实现样本 ≈ **1.6 年**
⇒ 前向观察 09-08 起算，**最早约 2028-04** 才可能有第一个非 OBSERVING 状态。且 `DRIFTING`（中间态）因 `consec_out` 每日清零**同样不可达** ⇒ 只有「无限期 OBSERVING」与「2028 后突变」两态，**无任何渐进预警**。

**设计边界**：`min_bets=20` 是**有意**的（`:295` 注释「30 日行=1.5 下注的坑」）⇒ **不报「阈值写错」**；报的是**「后果未被标注」**。

## F8 —— 两份死亡台账**交集为空**（层 6）

```
factor_graveyard.DEAD_BUY_SOURCES (6) = {anomaly, chart_math, ml_daily, ml_minute, ml_model, momentum}
factor_registry state='dead' (28)      = {analyst_rating, block_inst_net, …, vol_ratio}
INTERSECTION = []        ← 空集
```
二者键空间不同（信号源名 vs 因子名），**不是「未交叉校验」而是完全不相交**。
运行时消费者枚举（`src/` 全库）：
- `factor_registry` 表的读取方 = 模块自身 + `check_summary_consistency.py` + `reverify_*.py` ⇒ **`src/` 下零生产消费者**
- `reverify_factors.json`（42 条判决）= **零运行时消费者**，唯一出现是 `factor_registry.py:42` 的**注释** ⇒ `docs/factor-to-decision-gap.md` §5 的断言**至今成立**
- `factor_resurrection_registry`：32 因子，**`revived` 全 `false`**，27/32 节奏 `never`

---

# §D 因子 → 决策的鸿沟：断在哪一环（读码定位）

**结论：断点不在层 4–7 之间，而在「层 7 之后、层 8 之前」——上行全部产物没有任何代码路径能到达 `place_order`。**

**证据 1（下单方 import 全景）**：`src/agent/trading_daemon.py` 的 `src.agent` import **只有两行**：
```
:22  from src.agent.hunter_strategy  import HunterStrategy, DEFENSIVE_PARAMS, AGGRESSIVE_PARAMS
:23  from src.agent.factor_graveyard import block_dead_buys, FACTOR_GRAVEYARD_RECORD_ONLY
```
零引用：`factor_backtester` / `factor_library` / `factor_registry` / `factor_pnl_tracker` / `param_tuner` / `constraint_judge`。

**证据 2（唯一的桥是纯过滤器）**：`:1157 signals, _dead_buys = block_dead_buys(signals, portfolio_name)`
—— 语义是「删掉 6 个硬编码源名的 BUY」。**只能减，不能加**：不产生信号、不加权、不改选股比例。
⇒ **层 4–8 的一切产出（判决 / PnL / 死区 / 权重 / 干预）对持仓的影响恒为「无」。**

**证据 3（横切同样悬空）**：`constraint_judge` 的消费者只有 `constraint_robustness.py` / `factor_env_map.py` / scripts（全研究侧）。
下单路径用的 `src/simulation/constraints.py`（T+1/涨跌停/熔断）与 `src/agent/constraint.py`（干预权重）是**同名不同物的两个模块**，后者不在下单路径上。

**⇒ 准确表述**：`docs/factor-to-decision-gap.md` 的六缺口**全部仍成立**。本次新增量是：问题不是「某条链写错了」，
而是**「链与链之间没有接口」** —— 因子栈是**离线研究内循环**，交易栈读 `hunter_strategy` 的形态/量价信号，
两者共用的唯一符号是那 6 个源名字符串。

---

# §E 提案：按「能否在下次调仓前生效」排序

## E.0 先把截止期算清（brief 要求核实）

**推导链**（原始依据已核，结论标注强度）：
1. `pandaai_mining/SUBMISSION.md:4` 「调仓周期 **10 日**（已定，**提交后锁定不可改**）」· `:38` 「提交后**仅每月 1-3 日可改**」（**据称**：来自本地文档，未登录平台核实）
2. 09-16（周三）为调仓日（brief 提供）⇒ 日历实测 09-16 确为交易日（`stock_daily_qfq` 日历，事后交易日 09-17/09-18）
3. **+10 交易日 = 2026-09-30（周三）** ← 下一次调仓日
4. 下一个**可改池窗口 = 2026-10-01 ~ 10-03**（`SUBMISSION.md:73` 09-07 定稿亦确认「10-01~10-03 可改窗口」）

### ⇒ 关键结论（诚实版）

> **09-30 那次调仓无法被任何现在开始的工作改变** —— 池内容自 09-01~09-03 窗口后即锁定。
> 现在做的任何因子工作，**最早只能影响 10-01~10-03 改池之后的那次调仓**（若 10 日周期自 09-16 连续推，且 10-01~10-08 为国庆假期 ⇒ 约 **2026-10-15**，此日期**待核实**）。
> **因此真实截止期 = 2026-10-01**（距 09-19 有 **12 天**）。

**排序轴**：① 能否 12 天内落地 ② 落地后**是否改变「哪些因子在池里」**（唯一能改变平台侧结果的杠杆）。

## E.1 排序后的提案

| 序 | 提案 | 层 | 12 天内可落地? | 改变调仓结果? | 文件:行号 | 判据 |
|---|---|---|---|---|---|---|
| **E1** | **把竞赛池 4 个估值口径建进 `FACTORS`** | 2（l01 范围，但**后果在 5/6**） | ✅ 数据现成（`fundamental_indicators` 5211 代码/112278 行/30 指标） | ★ **是唯一直接作用于「池里放哪些因子」的动** | `src/agent/factor_library.py` FACTORS | 改动后 `len(FACTORS)==37`，且 **`tests/test_dsr_trial_count.py:23` 必挂**（断言 `DSR_N_TRIALS==len(FACTORS)`）——**不挂=没生效**，须同步 `factor_backtester.py:150` |
| **E2** | **补判决的可判别性**：`_verdict` 输出每闸门的**归一卷尺**（如 `net_t-2`、`cov-0.20`、`cap/1e7`）并落盘 | 5 | ✅ 纯加字段，无重跑 | ✗ 不直接改，但**是「下次改池依据什么」的唯一答案** | `src/agent/factor_backtester.py:873`（`_verdict` 返回 dict）+ `:1164`（`_summ`） | 改后任取 42 行能排出**连续**优劣序；现在只能得 42 个相同 `FAIL` |
| **E3** | **补齐/修正口径签名**：`res["cost_model"]` 加 `base_pre` 与 `cutoff` | 4 | ✅ 一行 | ✗ | `src/agent/factor_backtester.py:1320` | 改后 `cost_model` 能区分「分档」与「未分档」两口径 ⇒ `reverify_nw_t.py:94-96` 的「异口径强制重跑」判据才成立 |
| **E4** | **修 `param_tuner` docstring「9 个」→「12 个」** | 7 | ✅ 一行 | ✗ | `src/agent/param_tuner.py:10`（+ 补列 `ema_filter`/`state_switch`/`shrink_kelly`） | 改后 `grep "9 个"` 与 `len(INTERVENTIONS)` 一致；**并为 `_N_INTERVENTIONS` 加回归测试**（照抄 `tests/test_dsr_trial_count.py` 模式） |
| **E5** | **给层 6 的 1:1 留痕加守卫** | 6 | ✅ 小 | ✗ | `scripts/check_summary_consistency.py`（加 registry⇄interventions 对账）+ `tests/` | 改后**故意**插一个不在 `DEAD_EVIDENCE` 的因子进 `FACTORS`，检查应**报错**而非静默通过 |
| **E6** | 容量闸门动态化（`CAPACITY_MIN_AMOUNT` → 按账户资金换算） | 4 | ⚠️ 中（需设计+重跑验证） | ✗ **不改判决**（F2：sole-fail=0） | `factor_backtester.py:109` / `:932` | 目标不是翻判决而是**恢复判别力**：改后容量闸门失败率应从 **42/42 (100%)** 降下来 |

**E1 的事实依据**（这是「改哪一处最有杠杆」的答案）：

```
len(FACTORS) = 33
  size                     in FACTORS: True      ← 池内 5 因子中唯一在库内的
  v_bm_ttm                 in FACTORS: False
  sp_ratio_ttm             in FACTORS: False
  ev_to_ebitda_lyr         in FACTORS: False
  book_to_market_ratio_lf  in FACTORS: False
compute_factor(df,'book_to_market_ratio_ttm',{})
  → KeyError: 未知因子 'book_to_market_ratio_ttm', 可用: [...33 个...]
```
⇒ **内部验证体系（11 闸门 / DSR / family_wise / 42 条 OOS）对竞赛池 4/5 的因子零覆盖；系统在类型层面无法表达竞赛池。**
这解释了「42 因子全死」与「池维持不动」为何能并存 —— **被检验的 33 个与提交的 5 个，只共享 1 个元素。**

---

# §F 更正与副作用披露

## F-correction —— 我先前的一处**判断错误**（已更正）

我上一版报告（本文件的旧内容）写过：「`docs/factor_evolution_weekly.log` 不存在 ⇒ 周度 wrapper 从未跑过；
该 wrapper 在 `src/` 下零引用 ⇒ 无调度」，并据此把层 7 的「假阴性周度复验」判为「仍在/漏掉」。

**这是错的。** 事实：
- `scripts/run_factor_evolution_weekly.py` **确实**是一个未使用的 wrapper（其 log 确实不存在）——这部分观察没错；
- **但 #221「假阴性周度复验」走的是另一条载体**：`weekend_pipeline.py`（仓库根目录）的 `step_factor_symmetry`（`:169-178`），
  经 Windows 计划任务 `FinAgent_Weekend`（Saturday 09:00, WakeToRun）驱动，**实测已运行 08-29 / 09-05 / 09-12**。
- 我先前把「A wrapper 没跑」错误外推成「该机制没跑」。==> **两个不同的载体被我混为一谈**，教训与
  `work-style-term-before-claim` 同源：**同一语义在不同载体上有多个实现时，grep 一个名字不足以判死。**

期间我还一度误读 `scripts/_spike_dead_symmetry.py` 的 `_diff_weekly` 为「函数体被截断」——那是我用
`sed -n '94,115p;148,220p'` 双区间拼接造成的**假象**；连续重读 `98-155` 后确认函数体完整正确。
**两处都已在上文改正。**

## F-side-effect —— 计划外写入（见文首「副作用披露」）

跑 `scripts/audit_write_paths.py` 时它按设计重写了 `docs/write-path-audit.snapshot.json`。
该脚本 DIFF 段输出 `(无变化)` ⇒ 语义等同，仅时间戳刷新。**已披露，未自行回滚**（回滚会破坏该脚本的快照基准语义）。

---

# §G 我没能判定的（证据不足）

1. **#334（追涨闸 8 闸 0 触发）未独立抽验**：其判据需跑 `scripts/_chase_asof_audit.py`（含回测），受红线所限未跑。
   且 #351 §五 自述该脚本 docstring 写「51/84」而实测为「58/84」⇒ **该脚本自身的数字已有一处不可信**，
   故即使跑也需先核其口径。**判为「据称」。**
2. **F1a 的 Bonferroni 影响是「文档级」而非「代码级」**：代码用 12（正确）。我**无法判定**是否曾有以「9」为分母
   产出的历史结论（若曾用 216 算过阈值，历史判定需重算）。未找到此类记录，但也无法排除。
3. **F2 中两闸门「差一点 vs 差一个量级」无法判定**：`capacity_med_amount` 与 `net_t` 的**原始值不在任何落盘产物里**
   （这本身即 F5）。⇒ **不能说「该放宽」，只能说「恒失败使判决退化」**。
4. **F3 的 3 条机械卖出是否真需过闸**：我判定其业务语义无碍（SELL 不需 edge），但**无法判定**设计者是否
   有意让其不进 `gate_rejections`（无注释说明）⇒ 按「不报设计为缺陷」原则，我只报**可观测性缺口**，不报「应加闸」。
5. **E.0 的平台规则**：`SUBMISSION.md` 的「仅每月 1-3 日可改」「10 日锁定」**未登录平台核实**（我未做任何网络操作）。
   若该规则有变，E.1 的排序轴（尤其「09-30 不可改」）需重算。
6. **F1c 的 `_PARAM_SEARCH_N=24` 是否为「9 粗扫 + 15 加密」的准确刻画**：我核到 `_sweep_net(n=9)` 与
   `:413 xs = np.linspace(lo,hi,n_fine)` 存在，但**未核 n_fine 是否为 15**。
7. **越界项 #322（层 3）未复验**，按 brief 交由 `factor-audit-l01`。

---

# §H 一句话收口

**层 4–8 里 #351 的 6 条「已修」经复验全部为真（未见假阳性）；真正的病是三条叠加：**
**① 层 5 判决因两闸门 100% 失败而恒为 FAIL —— 三值判决实际只有一值，`PASS`/`NARROW` 皆不可达；**〔scope 注(09-19 factor-defects)：100% 系**本文件总体**(42 行 `reverify_factors.json`)读数，已复现；换总体数字会变(109 行 jsonl：容量闸门 0/109)。结论两边成立，机制随总体不同，详见上方第 5 闸门行的 scope 注〕
**② 判决落盘却把闸门输入丢了（`test` 恒空 dict），且全部存量产物无口径签名、全部早于 09-16 成本改动 ⇒ 不可复核、不可比较；**
**③ 层 8 的「18/18 经闸」只覆盖 `place_order` 一条写通道，另有 33 处直写交易表，其中 3 条机械卖出既产生订单又在闸门外。**
**截止期：09-30 那次调仓已不可改（池锁定至 10-01~10-03）⇒ 真实截止期 10-01，余 12 天。**
**12 天内唯一能改变「池里放哪些因子」的动作是 E1（把竞赛池 4 个估值口径建进 `FACTORS`）——**
**因为内部验证体系至今对这 4 个因子零覆盖。**
