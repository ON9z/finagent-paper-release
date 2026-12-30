# APPLY G3 —— 把 triage 判决**应用**到账本（SEC19 · SEC21 · SEC22 · SEC23 · SEC24 · SEC25）

> 取数：`logs/tmp_handoff/open_by_section.md`（本片 6 节 29 条）+ 我上一轮 `DIGEST/TRIAGE-G3.md` + 账本 `docs/backlog-master-20260917.md`。
> 作业口径：`logs/tmp_handoff/APPLY_BRIEF.md`（§2 K1–K8 逐条过）。
> 全程只读：库连接一律 `sqlite3.connect("file:...?mode=ro", uri=True)`；无 git 写；未改账本/代码/记忆。产出物只有本文件与同名 `.json`。
> ⚠ **编号口径**：本片的 SEC21–SEC25 行用的是**各节自己的裸数字**（1/2/3/…），SEC19 用 `T4/T7/T9`。⇒ **应用时必须按节定位，⛔ 不许按编号全局 grep**（`work-style-id-space-collision`：`SEC21-ID1` 与 `SEC38-ID#1`、`SEC34-ID85…` 是不同对象）。
> ⚠ **判类 ≠ 决定**：本轮**闭**的门槛是「命中 K1–K8 任一条 ⇒ 留」**且**「§0 第一原则：判它不是缺陷 ≠ 它的活干完了」。

## 汇总

**close 8 · keep 21 · 合计 = 29** ✓

| 判类 | 条数 | close | keep |
|---|---|---|---|
| T-真（真实缺陷/待办，未修完） | 12 | 0 | 12 |
| T-幽（幽灵：活已干完 / 前提已死） | 10 | **8** | 2（`17` · `33`） |
| T-设（设计如此） | 3 | 0 | **3**（`4` · `19` · `32`） |
| T-裁（待用户裁） | 4 | 0 | 4 |
| **合计** | **29** | **8** | **21** |


## 逐条表

> 首标记只用本账本已在用的符号（`✅` `⏳` `🚧` `设` `开` `未` `进`）。`K` 列写我实际套用的规则；`-` = 已逐条过 K1–K8、**没有一条命中**（此时留的理由是「这件活本身没干完」，写在依据里）。

| ID | 节 | 现首标记 | 判类 | 决定 | K | 新首标记 | 一句话依据 | 出处 |
|---|---|---|---|---|---|---|---|---|
| T4 | SEC19 | 未 | T-真 | keep | K6 | 未（保持） | 缺陷实测仍在（`PaperPortfolio` sqlite 分支 `:131 return` ⇒ `_session` 只在 `:133` 赋值 ⇒ daemon `:1996 pf._session.commit()` 必抛）；**且它是 SEC34-ID87 的同一缺陷的另一编号** ⇒ 只关其一 = 假收口 | `src/simulation/portfolio.py:131` vs `:133`；`src/agent/trading_daemon.py:1996`；`grep -rn "_redeploy_cash"` 指向 SEC34-ID87 |
| T7 | SEC19 | 未 | T-真 | keep | K6 | 未（保持） | 代码缺陷成立（`%Y%m%d` 比 ISO 列 ⇒ 3 天全 0 行 ⇒ panic 锁存），但**生产影响面=0**；与 SEC34-ID89 同一缺陷两个编号；⚠ 账本正文「阻断全部交易」与 `evidence-20260919-defect-trading.md:25` 逐字「`#89`｜仍成立(代码)/生产影响面=0」冲突 | `src/agent/risk_manager.py:369` `:376` `:380-386`；`scripts/_test_lastmile.py:35`（唯一调用方） |
| T9 | SEC19 | 未 | T-真 | keep | K6 | 未（保持） | 缺陷成立：daemon 豁免 T+0 ETF 而 sqlite 卖路径无条件卡 `available_qty`，且失败分支无 else；**与 SEC34-ID91 同一缺陷两个编号** | `src/agent/trading_daemon.py:1631` `:1633-1634` vs `src/simulation/portfolio.py:639` |
| 1 | SEC21 | 🚧 | T-真 | keep | K5 | 🚧（保持） | **半个修复**：09-16 只修了 busy_timeout（同 SEC38-ID1「5s→60s」），治本的跨进程锁补丁**文件不存在** ⇒ 09-24 当日仍 **0** 行 | 实库 `observation_factor_pnl` GROUP BY date ⇒ 09-23=8 / 09-22=12，`date='2026-09-24'` ⇒ 0；`ls src/utils/job_lock.py` ⇒ No such file |
| 2 | SEC22 | 开 | T-裁 | keep | K2 · K6 | 开（保持） | 下一步不是写代码而是**选字段**，账本 A54 §E 已逐字挂「用户裁决」；且与 ID12（买不买 PandaData）是同一决策的两面 | 账本 A54 §E 逐字「#352 的 29 条字段取哪几条 ｜ 用户裁决 ｜ ⏳ 待办」；`git diff HEAD -- src/agent/factor_generator.py` ⇒ 空 |
| 3 | SEC22 | 开 | T-幽 | **close** | - | ✅ | **活已干完（不是「前提作废」）**：scheduler 两条目 **都已接线且在写** —— `observation_ths_hot` 09-24 当日 100 行；`limitup_pool_mairui` max `2026-09-23` = **T-1 语义**（A14 的验收口径逐字就是「= 前一交易日」）⇒ 无需动作 | `src/agent/scheduler.py:72` `("zzshare_semantic", time(18,30))` · `:81` `("mairui_ztgc", time(18,40), "mairui涨停池(T+1)")`；实库实查（见覆盖自查的运行记录） |
| 4 | SEC22 | 设 | T-设 | keep | **K1** · K2 | 设（保持） | **设计已定（「有意为之」）但未部署**：自动同步没做，账本自己写「需**排期决定**」⇒ 正是用户点名的「设计类没部署要留下」 | `src/agent/factor_registry.py:250` `:439`；module docstring 逐字「`factor_registry.state` **没有任何行为消费者**」；账本 P0-4 自写「有意为之，但需排期决定」 |
| 5 | SEC22 | 开 | T-裁 | keep | K2 | 开（保持） | A53 已定案「拆名」，**残留一条明写待用户裁**：是否把 `Prob[OOS<0]` 落成显式字段 | 账本 A53 逐字「禁止再用裸词「翻号」」+「…用户裁决」；`src/agent/constraint_judge.py:500-517` |
| 6 | SEC22 | 开 | T-真 | keep | - | 开（保持） | 实测成立且未修：`t3_band.py` **全文无 INSERT**（复测命中数 = 0） ⇒ 研究轨信号日志出口不存在 | `grep -c "INSERT" src/agent/t3_band.py` ⇒ **0** |
| 10 | SEC23 | 开 | T-真 | keep | K2 | 开（保持） | 实测成立：无 launcher、计划任务表无该项、preflight 跑的也不是它；⚠ 且修法=**新建调度入口**，本仓先例 A22 逐字「别新建入口、挂到已有通道」⇒ 动它需用户点名 | `ls *.bat *.ps1` 无 daily-check；`schtasks //query //fo CSV` 无该项；`src/agent/scheduler.py:43-94` 无该项 |
| 11 | SEC23 | 开 | T-幽 | **close** | - | ✅ | **活已干完 + 用户已裁**：已修（挂到已有通道 `check_pending.py`）·用户 09-25「按实质判已解、可关」·并**降级为回归锁**（含防恒真自证）⇒ 我复跑回归锁 **4 passed** | 账本 A22 `:248` 全文；`tests/test_registry_not_scheduled.py`（`4 passed in 0.14s`，本片实跑） |
| 12 | SEC23 | 开 | T-裁 | keep | K2 | 开（保持） | 采购决策属用户；⚠ 「0 模块」**当下值未核**（需登录 API）——我只核到「仓内无消费方」 | 账本 P1-3「panda_data 登录 OK 但 **0 模块**」+ `docs/pandadata-gap-shortlist.md`；`grep -rn "panda_data" src/` 无消费方 |
| 13 | SEC23 | 进 | T-幽 | **close** | - | ✅ | **活已干完**：88/88 品种、**56,632,579 根**全部落库（本片实时复量，与日志末行 56,633,983 差 1404 根=收尾口径，量级一致） | 实库 `futures_minute`：rows=**56632579** · symbols=**88** · max `collected_at`=`2026-09-19T15:50:34`；`scripts/_pull_all_futures_minute.log` 末行 |
| 14 | SEC23 | 开 | T-裁 | keep | K2 · K6 | 开（保持） | 是否立项=用户决策（依赖 ID13 已完成 + 现在**真的**有 5663 万根可立项）；⚠ 本行数字 **699 万已过时** | `grep -rn futures src/agent/factor_backtester.py` ⇒ 0；行数见 ID13 行 |
| 15 | SEC23 | 开 | T-幽 | **close** | - | ✅ | **活已干完**：前提「空表 0 行」已死 —— 现 **2 行**，写方在活调用链上 | 实库 `observation_policy_events` rows=**2** · max `date`=`2026-09-23`；`src/data/policy_position.py:138 INSERT OR IGNORE`；`src/agent/trading_daemon.py:663 get_policy_multiplier` |
| 16 | SEC23 | 开 | T-真 | keep | K5 | 开（保持） | **半个修复**：账本列的 4 个数字**3 个已追上**（实测 daban/seal/sentiment/overseas 全部 09-24），**只剩 `plate_boom` 落后**（实为 **−2d**，账本写 −5d）⇒ 关掉会把「还剩一条」变不可见 | 实库实查：`observation_plate_boom` max **09-22** ｜ daban **09-24** ｜ seal_quality **09-24** ｜ sentiment **09-24** ｜ overseas_macro **4 行** max **09-24** |
| 17 | SEC23 | 开 | T-幽 | **keep** | **K7** | 开（保持） | ⚠ **判据本身可疑，两条路都不足裁决**：账本原判据建在**挑出来的窗口**（「前几日 289~553」），而我的反判据**同样只有 18 个交易日**（全序列 3~553）⇒ 按 K7 **不闭**。⚠ 本条的「窗口」发现按队长口径**不写进变更表**，只在此与「异常」登记 | 实库 `pre_gate_signals` 全序列（09-01 起 18 个交易日）：283·47·205·3·80·133·553·286·289·161·318·67·155·40·5·37·411·329 |
| 18 | SEC23 | 开 | T-真 | keep | - | 开（保持） | 实测成立：标记停在 **09-09**，机制仍活 | `ls -la /d/FinAgentData/`：末两条 `Sep 9 15:06 _2026-09-09_post` · `Sep 9 09:22 _2026-09-09_pre`；机制在 `src/cli/app.py:90` |
| 19 | SEC23 | 开 | T-设 | **keep** | **K4** | 开（保持） | **不是「落后」是「月末节奏」**：写方被 `_is_month_end` 门控（设计如此、且**已部署**）⇒ 唯一该做的是**到期核对**：下一自然触发点 = **9 月最后一个交易日（≈2026-09-30）** ⇒ 关掉=销毁提醒 | `src/agent/execution_pipeline.py:562` `run_allocation_rebalance(asof) if _is_month_end(asof)`；`:90 _is_month_end`；`<EXCLUDED_DATA_ROOT>/database/structural_validation_state.json`（mtime `Sep 7 02:16`，内容 `last_date=2026-09-07`） |
| 24 | SEC24 | 开 | T-真 | keep | - | 开（保持） | 实测成立：落盘件仍 **09-16** 且**缺 `cost_model` 键** ⇒ 按脚本自己的签名逻辑就是「不视为已跑、强制重跑」 | `scripts/_split07_rerun_results.jsonl`（Sep 16 03:28，逐行无 `cost_model`）；`scripts/reverify_split_0.7.py:143-152` + `:228` 逐字 |
| 25 | SEC24 | 开 | T-真 | keep | K3 | 开（保持） | 实测成立：全仓无任何权重方案代码（复测 `weight` 只有 composite 的 ±1 分量号）；⚠ 子命题「#198 那次扫了什么」**未核** ⇒ 一并记 K3 | `grep -n "weight" src/agent/factor_backtester.py` ⇒ 仅 `:1509-1541`；`selection: float = 0.10` 见 `:1451` |
| 26 | SEC24 | 开 | T-幽 | **close** | - | ✅ | **活已干完**：5 个 direction **全部已登记**（本片实跑：`FACTOR_DIRECTION` n=**44**，含全部 5 个） | 项目 python 实跑：`sector_ret/…=high` · `holder_change=low`；表 `src/agent/factor_library.py:1085`，检查器 `:1121` |
| 27 | SEC24 | 开 | T-真 | keep | - | 开（保持） | 实测成立：**无**任何长跑脚本写代码版本签名（只修了「口径签名」那一半，且只在 2 个 reverify 脚本里） | `grep -rn "rev-parse HEAD" src/ scripts/` ⇒ 仅 `scripts/collect_evidence.py:58`；`scripts/pull_all_futures_minute.py` 内 sha/signature 命中 **0** |
| 28 | SEC25 | 开 | T-幽 | **close** | - | ✅ | **活已干完**：主回测器已读 `rating_change` 造 upgrade/downgrade，事件研究回测器也已存在 ⇒「未接线」不成立。⚠ 上游断供是**另一条新发现**，见「异常」、⛔ 不并入本行 | `src/agent/factor_backtester.py:576-582`（`WHERE rating_change IN ('调高','调低')`）；`scripts/backtest_rating_change.py`（Sep 15，6776 B） |
| 29 | SEC25 | 开 | T-真 | keep | - | 开（保持） | 实测成立：`regime.py` 对 `macro_data` **命中 0** ⇒ 1767 行无人消费 | `grep -c "macro_data" src/analysis/regime.py` ⇒ **0** |
| 30 | SEC25 | 开 | T-幽 | **close** | - | ✅ | **活已干完**：`check_multiaxis` 已接（判官 + env_map 两处）；「没接 `factor_backtester`」是**它自己文档化的分层**（基座模块不反向 import） | `src/agent/constraint_judge.py:529` · `src/agent/factor_env_map.py:82`；`src/agent/factor_backtester.py:153-154` 逐字「本模块是基座(不 import param_tuner/constraint_judge, 避免循环导入)」 |
| 31 | SEC25 | 开 | T-幽 | **close** | - | ✅ | **活已干完**：「只覆盖 `dt_inst_net`」已不成立 —— 判官因子无关，`SWEEP_PAIRS` 有 **5** 个异机制因子 | `src/agent/constraint_judge.py:669 SWEEP_PAIRS`（dt_inst_net·size·analyst_upside·sector_rel_ret·revenue_growth）+ `:685 pairs or SWEEP_PAIRS` |
| 32 | SEC25 | 设 | T-设 | keep | **K1** · K8 | 设（保持） | **设计已定（有意不接）但未部署**，且**前置条件未做**：docstring 逐字要求「接线前需回测」⇒ 摸 K1（没部署）+ K8（它自己声明要继续跟踪） | `src/agent/memory.py:946-949` 逐字「当前**零调用者**(死代码)…**接线前需回测**…**勿在无回测下贸然挂进调度**」 |
| 33 | SEC25 | 开 | T-幽 | **keep** | **K2** · K6 | 开（保持） | **桥已建、但活没干完**：映射确实存在（`VERDICT_TO_STATE:357` → 消费点 `:387`），可那半是「判它不是缺陷」；「让它**真的**有对象流过」没做 —— 唯一调用者是 CLI，环自 **09-12** 停（`generation_audit.jsonl` 11 行全 rejected、`factor_hypotheses` 17 行无 survived）⇒ 而「要不要定期跑/挂调度」账本 W28 自己写「是设计变更 ⇒ **需用户点名**」 | `src/agent/factor_registry.py:357` `:375` `:387`；账本 W28（`docs/backlog-master-20260917.md:4496`）逐字 |


## keep 清单（按 K 规则分组；写清「还差什么才算完」）

> ⚠ 分组可重叠（一条同时命中多条 K）⇒ **各组条数相加 ≠ 21**，去重后 21 条见上表。

**K1 —— 设计已定但未部署（2 条）**：`4` · `32`（`19` 是「设计已部署、待到期核对」，见 K4，**不属 K1**）
- `4`：还差 = **排期决定**（自动同步 seed 要不要排进调度）。**在此之前不许关** —— 用户原话「设计类等没有部署的要留下」。
- `32`：还差 = **先回测遗忘曲线对长期教训 importance 的影响**（docstring 自己写的前置条件），再决定是否挂调度。

**K2 —— 有待用户点名/待裁的动作（7 条）**：`2` · `4` · `5` · `10` · `12` · `14` · `33`
- `2`/`12`：同一决策两面 —— **买不买 PandaData** × **#352 的 29 条候选字段取哪几条**。还差 = 用户点名。
- `5`：还差 = 用户裁「`Prob[OOS<0]` 是否落成显式字段」（A53 其余部分已定案）。
- `10`：还差 = 用户点名「要不要新建调度入口」（本仓先例：挂已有通道）。
- `14`：还差 = 用户裁「5663 万根期货分钟线要不要立项」（建议先做**最小可证伪探针**再立项）。
- `33`：还差 = 用户裁「因子环要不要定期跑/挂调度」（账本 W28 自陈）。

**K3 —— 未核（1 条）**：`25`（子命题「#198 那次扫了什么」未核；主判类不依赖它）

**K4 —— 有到期日/定时器（1 条）**：`19`
- 还差 = **在 9 月最后一个交易日（≈2026-09-30）核对 `structural_validation_state.json` 的 `last_date` 是否推进**。⚠ 关掉=销毁提醒。

**K5 —— 半个修复（2 条）**：`1` · `16`
- `1`：还差 = **跨进程锁落盘**（`src/utils/job_lock.py` 不存在）+ 当日行数回到 ≥12。09-16 那次只治了标。
- `16`：还差 = **只剩 `plate_boom` 一条**（max 09-22）追到最近交易日；账本行应**改写为单一对象**，别再挂 4 个数字。

**K6 —— 依赖另一个未闭项 / 同缺陷多编号（6 条）**：`T4` · `T7` · `T9` · `2` · `14` · `33`
- `T4`↔SEC34-ID87、`T7`↔SEC34-ID89、`T9`↔SEC34-ID91：**同一缺陷各有 2 个编号** ⇒ 只关其一 = 假收口（账本 A77 记过同病：`E1`/`T5`/`#73` 三 ID 关了两个，计数只掉一点点）。**要关必须成对关**。
- `2`/`14`/`33`：各自依赖一条**未闭的决策**（`2`→`12` 采购 · `14`→`13` 已完成但立项未裁 · `33`→W28 的「要不要挂调度」）。

**K7 —— 判定依据是「不成立/未复现」而判据本身可疑（1 条）**：`17`
- 还差 = **一个能裁决的口径**：要么拉到更长的全历史（>18 交易日），要么接受「方差本就 3~553、无骤降」。**两条路都不足之前不许闭。**

**K8 —— 工件自己声明要继续跟踪（1 条）**：`32`（已计入 K1 组）

**无 K（−）—— 活本身没干完，留是天然的（5 条）**：`6` · `18` · `24` · `27` · `29`（上表 `K` 列为 `-` 的 keep 行）。
这 5 条**不命中任何 K 规则**，留的理由是「实测缺陷仍在、一行代码都没改」——它们**不是「必须留下」，而是「本来就留」**，⛔ 别读成异常、⛔ 也别因为「没 K」就把它们当成可闭。


## 覆盖自查（分配 SEC 逐节条数 → 已读 → 已判，三数必须相等）

| SEC | 节标题 | 分配 | 已读 | 已判 | 逐条 ID | close | keep |
|---|---|---|---|---|---|---|---|
| SEC19 | 交易/执行路径 专项 | 3 | 3 | 3 | T4 · T7 · T9 | 0 | 3 |
| SEC21 | 真待办 · P0（污染结论） | 1 | 1 | 1 | 1 | 0 | 1 |
| SEC22 | 真待办 · P1〔研究/开发〕 | 5 | 5 | 5 | 2 · 3 · 4 · 5 · 6 | 1 | 4 |
| SEC23 | 真待办 · P1（可观测性/静默累积） | 10 | 10 | 10 | 10 · 11 · 12 · 13 · 14 · 15 · 16 · 17 · 18 · 19 | 3 | 7 |
| SEC24 | 真待办 · P2（研究/接线） | 4 | 4 | 4 | 24 · 25 · 26 · 27 | 1 | 3 |
| SEC25 | 未接线项（记忆库挖出） | 6 | 6 | 6 | 28 · 29 · 30 · 31 · 32 · 33 | 3 | 3 |
| **合计** | | **29** | **29** | **29** | 三数相等 ✓ | **8** | **21** |

**逐条已读的来源**（完整状态格，非 60 字开头）：`open_by_section.md` 本片 6 节全部行 + 账本 §十 编号总表 `:2145-2229`、§三/父表 `:1891-1919`、SEC19 T 表 `:2056-2070`。
**K1–K8 已逐条过**：29 行 × 8 规则 = 232 次判定；命中记录见上表 `K` 列（K1×2 · K2×**7** · K3×1 · K4×1 · K5×2 · K6×**6** · K7×1 · K8×1；多条多命中，故相加 ≠ 21）。⛔ 不是「我没看到」，是**逐条过完**。

**本轮为「应用」复跑的命令（活体，⛔ 不是转述上一轮）**：
1. `pytest tests/test_registry_not_scheduled.py -q` ⇒ `4 passed in 0.14s`
2. 实库（`mode=ro`）逐表 `COUNT(*)` + `MAX(date)` ⇒ 见上表各行的实测值（`limitup_pool_mairui` 100567/09-23 · `observation_ths_hot` 1002/09-24 · `observation_policy_events` **2**/09-23 · `observation_plate_boom` 975/09-22 · `daban` 484/09-24 · `seal_quality` 8/09-24 · `sentiment` 28/09-24 · `overseas_macro` **4**/09-24 · `analyst_rating` 941623/**2026-09-08**）
3. `minute_bars.db` ⇒ `futures_minute` 56,632,579 行 / 88 symbols / max `2026-09-19T15:50:34`
4. 项目 python 实跑 `fl.FACTOR_DIRECTION` ⇒ n=44（含 5 个）；`fr.VERDICT_TO_STATE` ⇒ 存在
5. `grep -c` 三连：`INSERT src/agent/t3_band.py` ⇒ **0** · `macro_data src/analysis/regime.py` ⇒ **0** · `"weight" src/agent/factor_backtester.py` ⇒ 仅分量号
6. `cat <EXCLUDED_DATA_ROOT>/database/structural_validation_state.json` ⇒ 三条目 `last_date=2026-09-07`，mtime `Sep 7 02:16`
7. 账本新提交复读：`git log` 显示 13:32–13:36 有 5 笔 W 提交（W28/W31/W32/W33/W34）落地 ⇒ 我**重读过**与本案相关的 W28 行（`:4496`），它**改的是框架、不改我任何一条判决**（见「异常」②）。


## 异常（3 条，含 1 条我拒绝写进变更表的）

1. ⚠ **`analyst_rating` 已 17 天无新报告**（`MAX(report_date)=2026-09-08`，941,623 行）—— 按队长口径**不写进变更表**，单列在此。影响面：`ID 28` 那条「已接线」的事件因子**可能一直在空转**（准则 09「接线 ≠ 生效」）。⚠ 我**未核**该源是否为周期批跑 ⇒ **标未核**，⛔ 不作「停更」结论。核查命令（一行）：`python -c "import sqlite3;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True);print(c.execute('SELECT MAX(report_date),COUNT(*) FROM analyst_rating WHERE report_date>=date(\'now\',\'-7 day\')').fetchone())"` + 查采集脚本调度。
2. ⚠ **账本 13:32–13:36 的 5 笔 W 提交改变了「因子环」的框架，与我的 `ID 33` 相邻但不冲突**：W28（`:4496`）实测结论是「`record_verdict` **零生产调用方**，但那是**设计如此**（研究轨 record-only / observe-first）」⇒ 它**支持**我 keep `ID 33`（桥建了、对象为零），而不是推翻。⚠ 但它同时指出「**挂调度是设计变更 ⇒ 需用户点名**」⇒ **这条待裁动作属于 W28 的账**，我**不替它建条**（本片不擅自建条目）。
3. ⚠ **我上一轮报告里已标过的两处账本数字腐烂，本轮仍未改（不属我的变更表，只登记）**：① `ID 14` 的「699 万根」实测 **5663 万**（09-19 已抢完）；② `ID 16` 的 4 个数字 3 个已追上、剩下那 1 个也没到账本写的 **−5d**（实为 −2d）。这两处**必须与对应行的决定了同步改**，否则「跟不上」与「已追上」会在账本里并存。
