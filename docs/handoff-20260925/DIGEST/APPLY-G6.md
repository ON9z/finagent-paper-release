# APPLY G6 —— 应用判决（SEC36/37/38/39/40/41，30 条）

> 上游：`logs/tmp_handoff/APPLY_BRIEF.md`（v2）· 本分片上一轮 `TRIAGE-G6.md`
> ⛔ 本次只读（库一律 `mode=ro`）+ 只写本目录这两个文件；未改账本/代码/记忆、无 git 写。
> ⚠ 所有「现首标记」与代码事实均在 **2026-09-25 13:42–13:44** 现场复测（不是转述上一轮）。
> ⚠ 更正我上一轮一个**混口径数字**：`#145` 的缺口我上轮写「4,651/4,841/4,835」，其中后两个是对 `stock_daily`（7075/7069）算的，第一个是对 `stock_daily_qfq` 自身基线（6882）算的 —— **单口径应为 4651/4648/4648**。

## 汇总
**close 6 · keep 24 · 合计 = 30** ✔（= 分配数）

| 决定 | 条数 | 编号 |
|---|---|---|
| close | **6** | 107 · 108 · 109 · 111 · #1 · #162 |
| keep | **24** | 110 · 113 · 115 · #145 · 112 · 114 · 116 · 117 · 118 · 119 · 120 · 121 · 122 · 123 · #139 · #147 · #148 · #150 · #151 · #152 · #154 · #158 · #159 · #160 |

⛔ **相对上一轮，3 条从「建议闭」翻成 `keep`**：`#110`（K5+K8）· `#113`（K1+K8）· `#115`（K5+K8+K2）。
翻转理由都不是「我改主意了」，而是**这三条的工件自己声明还有未做/未修的同族项**（逐字引文见下表）。
⚠ 这正是作业单 §0 的判据：「判它不是缺陷」≠「它的活干完了」。

## 逐条表

| ID | 现首标记 | 判类 | 决定 | 命中的 K 规则 | 新首标记 | 一句话依据 | 出处 |
|---|---|---|---|---|---|---|---|
| 107 | 开 | T-闭 | **close** | - | ✅ | 三处手写口径签名全部改调唯一事实源 `cost_caliber_signature()`（已含 `BASE_COST_PRE`/`STAMP_DUTY_CUTOFF`），写读两侧同表且对称（8 项 = 7 项映射 + `SPLIT_TUNE` 特判） | `src/agent/param_tuner.py:143-150` · `scripts/reverify_nw_t.py:108-122`,`:136-165` · `scripts/reverify_split_0.7.py:113-120` · commit `f1ea685`（实测全库无第二份手写清单） |
| 108 | 开 | T-闭 | **close** | - | ✅ | `bh_adjust` 全库唯一实现，已去 `break` 改 step-up 扫全表取最大 rank；3 个消费者全部 import 同一实现、无本地副本 | `src/agent/backtest_overfit.py:108-140`（逐字「⚠ #108（09-20 修）…不 break」）· `src/agent/family_wise.py:125,130` · `scripts/_manager_report_v2.py:31,182` · commit `bd17d2f` |
| 109 | 开 | T-闭 | **close** | - | ✅ | gate5 异常路径已翻 fail-closed（`pass:False, skipped:True`）；另两处 gate4 `pass:True` 是 #218 审计裁定的**软闸设计**（always pass + warning），非同一缺陷 | `src/agent/constraint_judge.py:549-556`（逐字「09-17 修 #109(信任级)」）· `:497-516` `_gate4_pbo` docstring 引 #218 · 量纲半 `tests/test_threshold_drift_guard.py:test_gate2_exposes_tolerance_and_units`（`tol_unit==cmp_unit=="sharpe"`） |
| 110 | 开 | T-闭 | **keep** | **K5 · K8** | 开 | 同族第二处**代码自述未修**：`_keep_bootstrap_ci` 已改块 bootstrap 并标定块长 80，但 `_block_bootstrap_delta`（gate1 + `constraint_robustness` 6 处消费者）**仍 `block = max(1, int(h))`** ⇒ 半个修复 | `src/agent/constraint_judge.py:227`（逐字「⚠ 仍存边界(**未修, 本函数范围外**)：`_block_bootstrap_delta` **同样**用块长=h, 属同一族问题。」）· `:145` 实测仍 `max(1, int(h))` · 消费 `src/agent/constraint_robustness.py:101,109,116,122,129,207` |
| 111 | 开 | T-闭 | **close** | - | ✅ | 重跑 judge 不再前移 `attempted_at`（钉死首次），末次另存 `last_attempted_at` 且**全库无第二消费者**（不参与判定）；promote 仍以 `preregistered_at > attempted_at` 拒绝 | `src/agent/constraint_judge.py:298-308`（逐字「09-17 修 #111(信任级)」）· `:835-837` promote 硬查 · `grep -rn last_attempted_at`：1 处写入 0 处读取 |
| 112 | 开 | T-真 | **keep** | K6 | 开 | 行业分类仍读**当前快照**（无行业日期列）⇒ 与 #148 同根，须一并修 | `src/agent/factor_backtester.py:630-632` `_load_industry`（13:43 实测仍是该 SQL） |
| 113 | 开 | T-闭 | **keep** | **K1 · K8** | 开 | 注释与机器可读字段已补，但**第三段仍未部署**：代码自述 `[50%,70%)` tune 段「**无任何消费者**」且「tune 段 PBO 选参属**诚实标注的未做项**」 | `src/agent/factor_backtester.py:1377-1381`（逐字「[50%,70%) 这一段"tune"目前**无任何消费者**」）· `:161-162` `SPLIT_TRAIN/SPLIT_TUNE` · 注释半已改 `src/agent/constraint_judge.py:612` |
| 114 | 开 | T-真 | **keep** | - | 开 | 组合分支仍在相关级多样性闸门**之前** `return True, ""`（只做「相同分量集合」结构查重，不跑 `\|r\|≥阈值` 冗余判据）；批内 `past` 不去重 | `src/agent/factor_researcher.py:281-291`（组合分支末尾 `return True, ""`）· `:579` `past = _load_past(c)` 在循环外 · `:585` 唯一 `past_series.append`（非循环内） |
| 115 | 开 | T-闭 | **keep** | **K5 · K8 · K2** | 开 | 域内 3 条阈值已改派生 + 加「绑定是活的」回归样例，但**测试文件自述域外同类项未动且「登记在 #115 名下」**：`trading_daemon.RESTART_COOLDOWN`（交易路径**禁改**⇒需裁决）· `factor_pnl_tracker` 死区双阈值 · `sina_client`/`baostock_client`/`money_flow` 各自 `*_COOLDOWN` | `tests/test_threshold_drift_guard.py:1-25`（docstring 逐字「⚠ 域外项…它们的共同形态…**登记在 #115 名下**」）· 域内实现 `src/agent/constraint_judge.py:97` · commit `bd17d2f` |
| 116 | 开 | T-真 | **keep** | **K3** | 开 | 5 子项**打包行**，我只抽核 3 项（`_validate_content` 静默丢弃 / 归因无 beta 分解 实测未做）⇒ **另 2 项未核，判不了** | `src/agent/memory.py:330-332` · `grep -c beta src/agent/attribution.py` → **0**（13:43 复测）· ⚠ T+N 永久 WARN / 双计 dimension / `trade_learner` 单位 3 项**未核** |
| 117 | 开 | T-真 | **keep** | - | 开 | 仅 (a) 成立：4 处 `subprocess.run` 无一传 `timeout=`；**(b)(c) 已被裁「设计如此」⇒ 只许动 (a)** | `weekend_pipeline.py:67/95/104/124`（`grep -c timeout=` = **0**，13:42）· 裁据 `docs/evidence-20260919-defect-guardian.md §4` 逐字列 `#117(b)`/`#117(c)` |
| 118 | 开 | T-真 | **keep** | - | 开 | 删源校验仍只数**条数**，成立即删**全部** `json_files`（含 `skipped_expired`/`errors`） | `migrate_cache.py:59-72`（13:42 逐行复核，无「实际导入成功集合」判据） |
| 119 | 开 | T-真 | **keep** | - | 开 | 半个成立：`optimize_db.py` 主循环 `optimize_database(db)` 无 per-db `except` ⇒ 单库锁失败中止全轮 | `scripts/optimize_db.py`（全文件 `grep -c except` = **1**，在 `:117` 内层；13:42） |
| 120 | 开 | T-真 | **keep** | - | 开 | `.bat` 全文 3 行、无任何日期/交易日判断，且名「backfill_task」未点明只跑资金流 | `backfill_task.bat` 全文（13:42 `cat`；仓库根，非 `scripts/`） |
| 121 | 开 | T-真 | **keep** | - | 开 | 等待的是**硬编码 PID 字面量**（Windows 会复用 PID） | `launch_backfills.py:19` `WAIT_PIDS = [27416, 2516]` · `:33,:36`（13:42 复核未变） |
| 122 | 开 | T-真 | **keep** | - | 开 | 只读检查器仍对**生产库**取写锁 | `check_fetch_status.py:107` `c.execute("BEGIN IMMEDIATE")`（13:42；⚠ 该文件在**仓库根**不在 `scripts/`） |
| 123 | 开 | T-真 | **keep** | - | 开 | 死/重复脚本规模未减 | 派生命令 `ls *backfill*.py scripts/*backfill*.py 2>/dev/null \| grep -v __pycache__ \| wc -l`（当前 = 64）⛔ 别写死数字 |
| #1 | ⏳ | T-闭 | **close** | - | ✅ | 重活路径已用 60s 长 busy_timeout；同模块另两条「循环内 commit」的写路径经复核**不是同类**（连接只跨「整表 SELECT + 纯 Python 统计 + 小 INSERT」，无 7.5GB 级 I/O 持锁）⇒ 修法范围完整 | `src/agent/factor_pnl_tracker.py:230` `_BUSY_TIMEOUT_MS_HEAVY=60000` · `:235` 消费 · `:298` `c = _conn(heavy=True)`（逐字「修 #1: 26min 反复拿写锁, 需要长 busy_timeout」）· 反证复核 `:556-601` `deadzone()` / `:676-719` env_deadzone（块内无大 I/O） |
| #139 | 开 | T-真 | **keep** | **K5** | 开 | 防重演半**已达成**（手动脚本 + `FINAGENT_SCHEDULED` 守卫）；「标注不可归因」半在代码里**无任何机器可读标记** | `clean_trades.py:1` docstring「⚠ 禁止接入调度(.bat/计划任务), 手动运行」· `:5-6` 环境守卫 · `grep -rn "2026-08-10" src/ scripts/ --include=*.py` → **0 命中**（13:43 复测） |
| #145 | 开 | T-幽 | **keep** | **K5 · K3** | 开 | 账本残留缺口（09-15/09-16）确已回基线，但**同表同类新缺口更大且跨 3 日未自愈**：`stock_daily_qfq` 09-22..09-24 行数 2231/2234/2234 vs 自身末好基线 09-21=6882（缺 **4651/4648/4648**），`total_mv` 有值仅 1491 vs 基线 ~5207；**成因未核**（只量了行数/集合差，未查写者与日志） | 实测 SQL（`mode=ro`，13:42）`SELECT date,COUNT(*),SUM(total_mv IS NOT NULL) FROM stock_daily_qfq WHERE date>='2026-09-08' GROUP BY date` · 对照 `stock_daily` 09-21..09-24 = 7072/7078/7075/7069（正常） |
| #147 | 开 | T-真 | **keep** | **K5** | 开 | **半个修复**：daemon 半已修（唯一创建点 + 退避）；scheduler 半一行未动（仍单次创建 + `except: print`），`_health_monitor` 对 scheduler 只判 `is not None`、无重建分支 | 已修 `src/web_server.py:42-77` `_spawn_daemon()` · commit `9920292`（提交信息逐字「守护实例生命周期」）· 未修 `:3050-3062` · `:1553` |
| #148 | 开 | T-真 | **keep** | **K6** | 开 | 与 #112 第一半同根同处：行业分类无 PIT ⇒ look-ahead | `src/agent/factor_backtester.py:630-632`（13:43 复测）⚠ 编号搜索会串味：`c87e16f` 的 `#148` 指「单次因子回测 >280s」，是**另一个编号空间** |
| #150 | 开 | T-真 | **keep** | - | 开 | 仍裸布尔 + **无界忙等**，无超时强清；09-19 那份补丁（`_post_market_since`）仍未落盘 | `src/web_server.py:2719` `while _post_market_running:`（无上界）· `:2817` `while _post_market_running or _factor_pnl_running:` · `grep -n _post_market_since` → **0 命中**（13:43） |
| #151 | 开 | T-真 | **keep** | **K7 · K5** | 开 | 账本判据本身**已腐烂**：账本记「33 vs 32，缺 1（`holder_change`）」，13:44 复量 = `FACTORS 44 / MECH 32 / 缺 12`（`holder_change` + 11 个 09-18 后新增因子，反向差集为空）；⇒ **要改的是判据（改写成派生命令），不是 close** | 复跑（项目解释器）：`from src.agent import factor_env_map as fem, factor_library as fl; mf=set(fem.MECHANISM_FAMILY); F=set(fl.FACTORS); print(len(F), len(mf), sorted(F-mf))` → `44 32 ['accrual_proxy','amihud_illiq','asset_growth','current_ratio','equity_growth','holder_change','idio_skewness','idio_vol','max_ret_20','operating_margin','quick_ratio','updown_vol_ratio']`；静默点 `src/agent/factor_env_map.py:75` `.get(factor, "")`（对照 `:76` `direction_defaulted` 会外传） |
| #152 | 开 | T-真 | **keep** | - | 开 | 三处计数与键集**与 09-18 记录逐位相同** ⇒ 09-18 之后零动作：`DEAD_EVIDENCE=28` · resurrection JSON `n=32`/`updated=2026-09-12` · `JSON−DEAD=[analyst_upside,dt_inst_net,insider_net,size,smart_analyst]` · `DEAD−JSON=[holder_change]` | 实测见 Triage-G6 §附 · `scripts/check_summary_consistency.py:111-118` 只对账 `DEAD_EVIDENCE`（`:30-39` 无另两者） |
| #154 | 开 | T-真 | **keep** | - | 开 | 组合权重仍被硬限为 `{-1,0,1}`，`raise ValueError` 在 | `src/agent/factor_library.py:1294`（13:43 复核；`compute_composite` 现同在 `:1275`，账本写的 `:925` 已漂） |
| #158 | 开 | T-真 | **keep** | - | 开 | 晨报仍只在 `body is None` 兜底（**兜不住空串**）；且代码注释**自认未修** | `src/agent/briefing.py:480` `if body is None:` · `:494` · `:521-525` 逐字「`#158` 的 1 行修法**修不到这里**」「morning 的 `is None` 本身也**兜不住空串**（那也是 #158 的洞，**另行处理**）」 |
| #159 | 开 | T-真 | **keep** | - | 开 | 前向风险段仍是硬编码常量并**无条件**拼进每天晨报 | `src/agent/briefing.py:155` `ALLOCATION_FORWARD_RISK = (` · `:494` 无条件拼接（无首日/变更判断） |
| #160 | 开 | T-真 | **keep** | - | 开 | 新闻链路价值评估**未做**（13:44 `ls docs/` 无对应产出）；且「现有链路」比账本写的多一条**活消费者** | `ls docs/ \| grep -iE "news\|消息"` → 空 · 记忆 `finagent-news-position-fork`：`news_mult = macro_mult × policy_mult → 只作用 BUY 的仓位幅`（`trading_daemon.py:1236-1255`，record-only）⇒ 盘点口径必须含它 |
| #162 | 开 | T-闭 | **close** | - | ✅ | `_already_in_index_daily()` 按「**该库表里是否已存在**」动态判断（非纯数字一刀切），且在**两个**建 `pairs` 的决策点都被消费；另一入口只是拉起同一脚本 ⇒ 无旁路 | `scripts/pull_itick_all.py:106-120`（docstring 逐字「#162 … 不能按『纯数字』一刀切」）· 消费点 `:341-342`、`:358` · 旁路复核 `scripts/itick_restart_0805.py:65-68` |

⛔ **`#145` / `#147` / `#162` 落在「只增不改」节（SEC39/40/41）** ⇒ 按队长裁定：**不改那些节的既有行**，只提议「在 W 节追加点名」⇒ json 里这三条标 `"only_append": true`。

## keep 清单（按 K 规则分组）

**K5（半个修复 —— 同一类只做了一处）**: `#110` · `#115` · `#139` · `#145` · `#147` · `#151`
**K8（工件自己声明要继续跟踪）**: `#110` · `#113` · `#115`
**K1（设计已定而未部署/未实现）**: `#113`
**K3（未核 —— 判不了）**: `#116` · `#145`
**K7（判据本身有问题，不是结论）**: `#151`
**K2（有待裁的动作还没点名）**: `#115`
**K6（依赖另一个未闭项）**: `112` · `#148`
**K 规则 = `-`（就是真缺陷、未修，没有额外规则）**: `114` · `117` · `118` · `119` · `120` · `121` · `122` · `123` · `#150` · `#152` · `#154` · `#158` · `#159` · `#160`

**「还差什么才算完」（只列有 K 规则的）**
- `#110` — `_block_bootstrap_delta` 的块长按**序列自相关尺度**标定（或显式裁定「h 即可」并写进 docstring）。它现在是 gate1 与 `constraint_robustness` 全部敏感性扫描的底层。
- `#113` — 实现 tune 段消费者（PBO 选参），**或**把「三段降两段」写成正式裁定；⚠ 若裁为设计如此，仍属 §0 的「设计已定而未部署」，不得闭。
- `#115` — 域外各项逐条给「同样加工」或「显式裁定不改」；其中 `trading_daemon.RESTART_COOLDOWN` 属**交易路径**，须用户/队长裁决（K2）。
- `#139` — 机器可读的 `UNATTRIBUTABLE_DATES` 常量 + 一个消费方据此在日频分析上告警。
- `#145` — 给 **09-22..09-24 新缺口另立账**（我上一轮就建议「先立账再谈关闭」）并查明写者；此项完成后 `#145` 自身可闭。
- `#147` — 照 daemon 半的对称做法给 scheduler 加唯一创建点 + `_health_monitor` 重建分支。
- `#151` — **改判据**为派生命令（上面那条 `print(...)`），别在账本里再写死数字；并给 `factor_env_map.py:75` 的 `.get` 加 `mechanism_family_defaulted` 布尔。
- `#116` — **先拆成 5 个独立编号**，再逐项判据。
- `112` / `#148` — 同一件事：行业历史表 + PIT 读法，同批做。
- `#115` 与 `#151` 的判据都要「**写命令别写数字**」（本项目自己的规矩：人手维护的数必然腐烂）。

## K9–K14 附加套用（⚠ 仅供队长合成时用 —— 这一版**不在**我读的作业单里）

⚠ **来源**：账本 `W35` 行（`docs/backlog-master-20260917.md`，本轮由队长追加）逐字写：
「**我再补 K9–K14（本轮我自己想出来的，落在此供下一轮直接用）**…⚠ 且**正在跑的 7 个 apply 分片读的是 K1–K8 那一版作业单** ⇒ K9–K14 我会**在合成它们的产出时自己套用** ✓」。
⇒ 我读到的 `APPLY_BRIEF.md` 只有 K1–K8（已逐条过）。为省队长一遍工，我把 K9–K14 也对我这 30 条扫了一遍，**结论写在 json 的 `k_rules_ext` 字段**（⛔ 与 `k_rules` 分开，防被机械应用器误读）。

| K | 命中 | 依据（都是我实测的） |
|---|---|---|
| **K9 判据/文档本身已腐烂** | `#151` · `#119` · `#154` · `#158` · `#159` · `#150` | `#151` 是队长自己举的例（33vs32 → 实测 44/32 缺 12）· `#119` 账本措辞与注册簿订正**不同步**（`docs/evidence-20260919-defect-guardian.md:42` 已写「optimize_db 成立 / vacuum_db 不成立」，总账那行没同步）· **本条 5 处行号漂移**（账本 → 实测）：`#154` `:925`→`:1294`（`compute_composite` 现 `:1275`）· `#158` `:434-445`→`:480` · `#159` `:119`→`:155` · `#150` `:1317`→`:1394`/`:2719` |
| **K10 已判「不成立」但没留底** | `#119` | 「`vacuum_db` 半不成立」这个结论**只在分片报告里**，总账没落 ⇒ 下轮会重查一遍。⛔ 留底要求：结论 + 依据 + 日期 |
| **K11 零对象类（对象一出现就激活）** | `#151` · `#113` | `#151` 的 `M−F = []`（反向差集为空）是一条**零对象断言**，且**已激活过 11 次**（09-18 后新增因子一个都没进 `MECHANISM_FAMILY`）· `#113` 的 `[50%,70%)` 段代码自述「**无任何消费者**」—— 谁一给它接消费者，该条性状就变 |
| **K12 「被默认值挡着」的隐患（准则 20）** | `#150` | 无界忙等至今没出事，是因为**正常路径的 `finally` 会把标志复位** —— 一旦 `finally` 被跳过就永久卡死。⚠ 这正是「它存在，只是每一次都被同一个默认路径挡住」的形状。⚠ 同族候选 `#122`（对生产库取写锁至今没炸的**原因我未核**） |
| **K13 已闭但守卫是单向的** | **我的 6 条 close 里未发现** | 我按准则 18 逐条问了「X 是它见过的那一次，还是它定义的那一类」：`#162` 的 `_already_in_index_daily` 方向**已核为保守向**（判不出就多拉，且非 indices / 非纯数字一律 `return False`）· `#107` 的签名守卫**写读对称**（同一张 `COST_CALIBER_FIELDS`，8 项 = 7 映射 + `SPLIT_TUNE` 特判，无一边多一边少）· `#108`/`#109`/`#111`/`#1` 是**统计/时序修正**不是守卫，不适用 |
| **K14 带有效期/复审条款的裁决** | **本片 0 条** | 定向扫描：`python -c` 逐行扫 `docs/backlog-master-20260917.md` 含 `核对日/有效期/到期/deadline/截止/定时/cron/提醒` 且命中我这 30 个 ID 的行 → 20 条命中**全是无关行**（坐标 `105:114`、`P1-1`、日期数字等），**无一条把本片 ID 绑到期日** |

⚠ **队长的结构建议 ①（`🧊 已裁决（设计如此；未部署部分另立）`）正好落在我的 `#113`**：它现在是 keep(K1+K8)。若队长采 `🧊`，落地形状应是「`#113` 标 🧊（三段切分的设计裁定）+ **新开一个 ID** 装『tune 段消费者 / PBO 选参』」—— ⛔ 但**新 ID 不开出来就不许关**，否则就是「关掉 = 销毁提醒」。
⚠ 同理，我的 `#115`（域外项）、`#145`（09-22 新缺口）、`#151`（11 个未登记因子）也各自需要**新家**才能谈「本体收口」。

## 覆盖自查（三数必须相等）

| SEC | 节标题 | 分配条数 | 已读 | 已判 |
|---|---|---|---|---|
| SEC36 | 审计 · 因子研究 / 学习 | 10 | 10 | 10 |
| SEC37 | 根脚本 · 其余 | 7 | 7 | 7 |
| SEC38 | 十一、P0 判决级修复执行记录 | 1 | 1 | 1 |
| SEC39 | 十四、09-17 深夜新增编号（只增不改） | 2 | 2 | 2 |
| SEC40 | 十五、09-18 凌晨新增编号（只增不改） | 5 | 5 | 5 |
| SEC41 | 十七、09-18 凌晨追加（只增不改） | 5 | 5 | 5 |
| **合计** | | **30** | **30** | **30** ✔ |

逐条：SEC36 = 107,108,109,110,111,112,113,114,115,116 · SEC37 = 117,118,119,120,121,122,123 ·
SEC38 = #1 · SEC39 = #139,#145 · SEC40 = #147,#148,#150,#151,#152 · SEC41 = #154,#158,#159,#160,#162。
⛔ 无静默跳过；**已逐条过 K1–K8**（不是「我没看到」）。
⚠ `#116` 的「已判」= 判为 **K3 未核**（只抽核 3/5 子项），如实标出。

## 异常 / 要交给队长判断的三件

1. **⚠ 我上一轮的一个数字是混口径**：`#145` 的「4,651/4,841/4,835」后两个是对 `stock_daily` 算的，与第一个（对 qfq 自身基线）不同源。单口径真值 = **4651/4648/4648**。⇒ 已在本文件顶部更正（[02] 转述必须复算）。
2. **⚠ `#145` 的同表新缺口仍未核成因**（09-22 起 qfq 少 ~4,650 行/日、跨 3 日未自愈、`total_mv` 有值仅 1491）。我只量了行数与集合差，**没查写者与日志** ⇒ 这是**未核**，不是结论。它与 `#145` 同表同类，建议**先立账**。
3. **⚠ 三条 close 的 `T-闭` 判类不变，但决定从「建议闭」翻成 keep**（`#110`/`#113`/`#115`）。翻转判据一律是**工件自己的逐字自述**（引文已在表中），不是我的新判断 —— 若队长认为「域外项另立账即可、本体可闭」，请明示，我按裁定改 json（但那样 `#115` 的域外项必须有新家，否则就是 §3 说的「关掉 = 销毁提醒」）。
