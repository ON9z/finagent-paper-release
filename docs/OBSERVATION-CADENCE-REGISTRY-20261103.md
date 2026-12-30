# 观察表 cadence 登记表（账本 `16` 的收口件）

> 生成：`2026-11-03 22:34` · `scripts/_obs_cadence_registry_20261103.py`（只读 · 零 API · 零 GPU）。
> ⭐ **cadence / 容差 / 超期判决 / 上次更新四列全部出自 `scripts/freshness_sentinel.py::evaluate()`** —— 即哨兵自己那一次评估，⛔ 不是本表另算一套（否则就是两把尺子）。
> ⚠ 本表**不是闸**：它只在被主动跑时出读数，⛔ 不进 `.githooks`、⛔ 不告警。
> 市场时钟 = `2026-11-03`（来源 `stock_daily`，交易日 400 条）。

| 表名 | cadence | 依据（哨兵里写的 WHY） | 上次更新 | 期望周期 | 容差 | 是否超期 | 复核命令 |
|---|---|---|---|---|---:|---|---|
| observation_ai_report | NON_SENSOR | **无逐业务日的 `date` 列**，只有 `created_time` / `collected_at` 这类时间戳（帖子/研报抓取流，按条落行而不是按业务日一行）⇒ 新鲜度 lag 对它没有判据意义 | （无数据） | **不适用** —— 非业务日传感器（进度/备份/状态快照） | — | 否（该档只报事实、不判 FAIL） | `python -X utf8 scripts/_obs_cadence_registry_20261103.py` |
| observation_auction | DAILY | auction_collect 09:30 | `2026-11-03` | 每交易日（容差见『容差』列，按交易日计） | 0 td | 否 | `python -X utf8 scripts/_obs_cadence_registry_20261103.py` |
| observation_daban_opportunity | DAILY | short_term_sentiment.py:654 ← web_server.py:1942 | `2026-11-03` | 每交易日（容差见『容差』列，按交易日计） | 0 td | 否 | `python -X utf8 scripts/_obs_cadence_registry_20261103.py` |
| observation_deadzone_env_state | NON_SENSOR | **无逐业务日的 `date` 列**，只有 `last_date` / `updated_at`（因子死区的**状态快照**，一行一个 (factor, axis, bucket) 当前态，不是时序）⇒ 不是业务日传感器 | （无数据） | **不适用** —— 非业务日传感器（进度/备份/状态快照） | — | 否（该档只报事实、不判 FAIL） | `python -X utf8 scripts/_obs_cadence_registry_20261103.py` |
| observation_deadzone_state | NON_SENSOR | **无逐业务日的 `date` 列**，只有 `last_date` / `updated_at`（同族状态快照，一行一个 factor 的当前态）⇒ 不是业务日传感器 | （无数据） | **不适用** —— 非业务日传感器（进度/备份/状态快照） | — | 否（该档只报事实、不判 FAIL） | `python -X utf8 scripts/_obs_cadence_registry_20261103.py` |
| observation_factor_pnl | DAILY | factor_pnl 16:05（重活, 依赖当日采集） | `2026-11-02` | 每交易日（容差见『容差』列，按交易日计） | 1 td | 否 | `python -X utf8 scripts/_obs_cadence_registry_20261103.py` |
| observation_overseas_macro | DAILY | record_overseas_macro ← web_server.py:1842 pre_market; ⚠ 实测 0/20 —— 它是 §G 那条**静默故障**（SCHEMA 18 列 vs 活表 16 列 ⇒ INSERT 必抛, 调用点 `except: pass`）；`4c5e128` 已修但**迁移未执行** ⇒ 本行**今天就该 FAIL**，下一次 pre_market 成功后自愈 | `2026-11-03` | 每交易日（容差见『容差』列，按交易日计） | 0 td | 否 | `python -X utf8 scripts/_obs_cadence_registry_20261103.py` |
| observation_plate_boom | EVENT_GATED | zzshare_semantic @18:30 → zzshare_semantic_collector.py:251 INSERT OR IGNORE; 只在真爆点日落行 ⇒ 天然稀疏（实测 1~5 行/日, 间隔 1~5td）, lag 无判据意义 | `2026-10-28` | 事件驱动、天然稀疏 ⇒ 无固定周期、lag 无判据意义 | — | 否（该档只报事实、不判 FAIL） | `python -X utf8 scripts/_obs_cadence_registry_20261103.py` |
| observation_plate_rank | DAILY | zzshare_semantic_collector.py ← zzshare_semantic 18:30 | `2026-11-03` | 每交易日（容差见『容差』列，按交易日计） | 0 td | 否 | `python -X utf8 scripts/_obs_cadence_registry_20261103.py` |
| observation_policy_events | UNVERIFIED | 只实测到 4 行 / max=2026-09-30；**写者与 invoker 本笔均未查**（⇒ 判不了 cadence） | `2026-11-03` | **未定性** —— 只知哨兵没点名，写者没查过 | — | 否（该档只报事实、不判 FAIL） | `python -X utf8 scripts/_obs_cadence_registry_20261103.py` |
| observation_seal_quality | DAILY | short_term_sentiment.py:450 ← web_server.py:1941 | `2026-11-03` | 每交易日（容差见『容差』列，按交易日计） | 0 td | 否 | `python -X utf8 scripts/_obs_cadence_registry_20261103.py` |
| observation_sentiment | DAILY | short_term_sentiment.py:285 ← web_server.py:1940 | `2026-11-03` | 每交易日（容差见『容差』列，按交易日计） | 0 td | 否 | `python -X utf8 scripts/_obs_cadence_registry_20261103.py` |
| observation_ths_hot | DAILY | 同上（zzshare_semantic 18:30） | `2026-11-03` | 每交易日（容差见『容差』列，按交易日计） | 0 td | 否 | `python -X utf8 scripts/_obs_cadence_registry_20261103.py` |
| observation_uplimit_reason | DAILY | 同上（zzshare_semantic 18:30） | `2026-11-03` | 每交易日（容差见『容差』列，按交易日计） | 0 td | 否 | `python -X utf8 scripts/_obs_cadence_registry_20261103.py` |

**验收读数**：库里 `observation_*` 表 **14** 张 · 本表登记行 **14** 行 ⇒ **相等 ✓**
· 本次读数 `severity=FAIL`（= 「是否超期」记「是」）**0** 张

## ⚠ 「是否超期」这一列必须连同**读数时点**一起读

本表在 **2026-11-03 22:34** 生成，而观察层写者的**计划时刻**并不都在这个时刻之前 ——
⛔ 把「还没到点」读成「停了」，就是本仓反复踩的『未发生 ≠ 失败』。逐个点名：

- **18:30** 才跑的那一批（`src/agent/scheduler.py` 里 `("zzshare_semantic", time(18, 30), …)`）：`observation_plate_rank` / `observation_ths_hot` / `observation_uplimit_reason` / `observation_plate_boom` ⇒ 在 18:30 之前读到的「落后 1 个交易日」是**还没到点**，⛔ 不是停摆。
- `short_term_sentiment` 系的三张（`observation_daban_opportunity` / `observation_seal_quality` / `observation_sentiment`）：写者由 `src/agent/factor_researcher.py`（`sentiment_temperature` / `seal_quality` / `daban_opportunity` 三个导入点）触发，**不是固定时刻的调度作业** ⇒ 此刻**判不了**「超期」还是「未到点」。
- ⇒ ⭐ **要拿这一列当判据，本表必须在 18:30 之后重跑**。复验命令与上面同一条：`python -X utf8 scripts/_obs_cadence_registry_20261103.py`。

⚠ 另：**依据**列是哨兵里写的 WHY **原文照录**。⭐ 逐行比对「WHY 里写着的 max」与「今天实测的 max」，**对不上的会列在下面**（⛔ 不手写这句结论，是算出来的）：

⇒ 本次 **1 条**对不上：`observation_policy_events`（WHY 写 `2026-09-30` → 实测 `2026-11-03`）。

⛔ 本件不改哨兵的注释（那是机制文件），只把它标出来。

**本表**不覆盖**的东西**（照实写）**

- `observation_*` 之外的库表：不在本条范围（本条的对象逐字是「观察表」）。
- 「cadence 登记在**代码里**」这件事的守卫 = `tests/test_observation_tables_are_registered.py`（从 `sqlite_master` 派生、⛔ 不读手写名单）⇒ 新增一张未登记的观察表会**当场红**。
- ⚠ 若某张表的**写者**死了但表里还有旧行，本表与哨兵都只能看「上次更新距今几个交易日」——⛔ 它们判不了「写者是否还活着」（那是 `scripts/longrun_sentinel.py` 的分工）。

