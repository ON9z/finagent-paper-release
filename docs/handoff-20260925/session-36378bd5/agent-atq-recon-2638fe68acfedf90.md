# 分片报告：tq-recon

> 队：session-36378bd5
> 描述：tqsdk catch-up feasibility recon
> 分身文件：`agent-atq-recon-2638fe68acfedf90.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

Report re-sent to team-lead via SendMessage. Full text below (same content).

# tqsdk 补抢侦察 — 最终报告

只读侦察；**我没有发过任何 tqsdk 调用**（未获授权），因此 ③ 是模型不是实测，已在不确定性里标注。

## ① 现状表：主连 / 具体合约 / 期权

**判据（形状 + 写者代码双向锚定）**
1. 写者 `scripts/pull_all_futures_minute.py:120-124` 对 `query_quotes(ins_class="FUTURE")` 的每个 instrument 只取 `^([A-Za-z]+)` 前缀，拼成 `KQ.m@{ex}.{prod}`；`src/data/market/futures_minute.py:127` 用**品种码**落库 ⇒ 库内 `symbol` 是裸品种码。
2. 形状判据：主连 = `^[A-Za-z]+$`（无数字、无 `@`、无 `-`/`_`）；具体合约 = 含数字；期权 = 含 C/P + 行权价（是「含数字」的子集）。
3. 独立佐证：`docs/evidence-20260920-tqsdk-ranking-pull.md:42`「`futures_daily`/`futures_minute` 的 `symbol` 是**品种代码（主连）**——`AP/CF/IC/FG`」。

命令（`file:<EXCLUDED_DATA_ROOT>/minute_bars.db?mode=ro`）与真实输出：
- `COUNT(DISTINCT symbol)` = **88**
- `WHERE symbol GLOB '[A-Za-z]*' AND symbol NOT GLOB '*[0-9]*'` = **88**（主连）
- `WHERE symbol GLOB '*[0-9]*'` = **0**（具体合约）
- `WHERE symbol LIKE '%@%'` = **0**；含 `-` / `_` = **0**

| 类别 | symbol | 行数 |
|---|---|---|
| **主连** | **88** | **56,632,579** |
| **具体合约** | **0** | **0** |
| **期权** | **0** | **0** |

- `ts` 2016-01-04 21:00 → **2026-09-18 15:14**；`collected_at` 2026-09-19T13:03 → 15:50 ⇒ **主连线已跑完 88/88，缺口只剩具体合约与期权**。
- 否掉「藏在别处」：`sqlite_master` **无 VIEW 无 TRIGGER**；`minute_bars.db` 另三表（minute_bars 17,829,911 / \_5m 0 / \_hist 1,522,896）全是 **A股**；`market_data.db` 只有 futures_daily / futures_member_ranking / futures_ranking_pull_progress / futures_daily_bak_20260921 ⇒ **全库无期权表、无具体合约表**。

## ② 脚本与参数（`文件:行号`）

入口 `scripts/pull_all_futures_minute.py`（280 行）；日志 `scripts/_pull_all_futures_minute.log`；日线孪生 `scripts/pull_all_futures.py`（→ `futures_daily` @ market_data.db）。

- CLI **只有两个开关**：`:205 --only`、`:206 --list`。
- ⚠ **`--list` 不是只读**：`:216` 以**读写**方式开库，`:218` `PRAGMA journal_mode=WAL`（持久化改库），`:220` 构造 `TqApi`（联网 + 耗 trial 配额）⇒ **我没有跑它**，全部结论来自读码 + 只读 SQL。
- ⚠ 更正既有文档：`docs/evidence-20260919-futures-cup.md:222` 写「（`--force`/`--only`/`--start`/`--end`）」——那三个是**日线脚本**的（`pull_all_futures.py:176-178`），分钟脚本没有。
- **枚举逻辑 = 「支持哪几种」的答案**：`discover()` `:109-131`，`re.match(r"^([A-Za-z]+)", prod)` 把 `SHFE.rb2601`、`SHFE.cu2601C70000` **全归并到同一把 `<EMAIL>` 钥匙**。⇒ **不是没开开关，是枚举函数结构上只产出主连；拉具体合约/期权必须改代码**。`_SKIP_EXCHANGES={"KQD"}` `:65`（期权不会被跳，会被静默归并）。
- 第二个坑：`:246-247` 块区间取自 `first_year(dc,sym)`，而 `:134-140` 查不到该 symbol 时**回落 2016** ⇒ 具体合约会被切 **11 块/合约**（其中 10 块全空）。

## ③ 代价估算 ★

**速率来源（实测、全量跑，不是短样本外推）**：日志最后一段 `[13:02:59] 计划 88 个品种` → `[15:50:36] 完成: 56633983 根, 耗时 167.6min`。88 品种、**772 个 year-block**（由库内每品种 `MIN/MAX(substr(ts,1,4))` **实算**）、56,633,983 行、10,056 s。

| 量 | 实测值 |
|---|---|
| **每次 (品种·年) 调用** | **13.03 s/block** |
| 聚合吞吐 | **5,632 rows/s**（含 1s/block 限流 + commit） |
| rows/block | 中位 71,836（p10 48,529 / p90 107,170） |
| s/block | 中位 12.0（p10 3.8 / p90 21.8 / **min 2.4**） |
| 线性拟合 | `s/block ≈ 10.24 + rows/block / 26,065` |

**具体合约 5,516 个**（上市年 + 交割年 = **2 块/合约** = 11,032 块）：

| 档 | 假设 | **时间** |
|---|---|---|
| 地板 | 2.4 s/块 | **7.4 h** |
| **中枢** | 60k 行/合约 → 3.31 亿行 | **11.2 h** |
| 悲观 | 12.0 s/块（中位） | **36.8 h** |
| ⚠ 照搬旧写法 | 11 块/合约 = 60,676 块 | **60–100 h** |

⇒ **要多久：~7–37 h，中枢 ~12 h（离线跑一夜够）。**
⇒ **要多少盘：11,032 次 API 调用 + 3.31 亿行。经验锚 138 B/行**（10,030 MiB ÷ 7,590 万行，含索引）⇒ **~44 GB**（区间 15–62 GB）。D: 余 **421 GB / 752 GB** ⇒ 空间不是约束。

**期权 222,706 个**（`docs/evidence-20260919-capped-sources.md:219` 实测）：按 **2.4 s 地板、1 块/合约** = 534,494 s = **148 h ≈ 6.2 天**；2 块 = 12.4 天 ⇒ **4 天窗口内全量期权数学上不可能**。

**不确定性（三条）**
1. ⚠ **具体合约的 1 分钟线速率从未被实测**。上面是「主连实测块成本 × 合约块数」的**模型**。`capped-sources:199,202` 量过的是 **86400s（日线）**与 `query_symbol_ranking`，**都不是分钟线成本** ⇒ ledger 那句「具体合约（5516 个）」**没有任何一条分钟线量级做底**。
2. 合约块的行数靠「合约存活期 × bar/日」推（主连实测 341 bar/日 for rb、245 交易日/年），未实测。
3. 剩余 **4 天**（注册表 + `src/data/market/futures_daily.py:16` = **2026-09-29**；`futures_minute.py:3` 写 ≈09-28。今天 09-25）。ledger 的「11 天内」是 09-17 写的。

## ④ 配额与断点续传

| 项 | 位置 | 内容 |
|---|---|---|
| 限流 | `pull_all_futures_minute.py:263` | 块间 `sleep(1)`；`:251-260` 2 次重试 + 3s 退避 |
| 全局配额 | — | **无**。无计数器 / 无单次上限 / 无符号数上限 |
| 断点续传 | `:151-165` | `HAVING MAX(substr(ts,1,10)) < END` —— **品种级，非块级**；`:143-148`、`:225-229` 跳过已完成 |
| 幂等 | `:195` | `INSERT OR REPLACE` ⇒ 重拉无害 |
| 缺口 | — | **无合约清单/进度表** ⇒ 5,516 长跑被杀后无 per-contract 游标 |

**该抄的现成好模式**（`scripts/tqsdk_ranking_pull.py`）：`:86-96` `futures_ranking_pull_progress` 表（per-合约 cursor）；`:368` `sleep(min(2**consec,60))` 指数退避；`:370` `consec>8` 停本组合；`:159-161` **`query_symbol_info` 必须每 1000 个一批**——一次传 5,450 个合约时 API 会告警「合约信息字段总长度大于 50000，可能触发网络传输限制」，实测是**侥幸**返回。

**另两处必须知道**：① 目标 `minute_bars.db` 与 **A股分钟采集共用同一文件**，写锁是文件级的（`backfill_minute_tushare.py:17-20` 明写）⇒ 12–37 h 的写者对 A股采集是真实竞争。② 到期 09-29 ⇒ **4 天**。

## ⑤ 消费方（两条通路）—— 维持「零消费者」，并加了库内对象普查

**通路 1（字面表名 + 库内对象）**：`sqlite_master` **无 VIEW、无 TRIGGER**。全仓 `grep -rIl futures_minute`（排除 docs/logs/.bak/`__pycache__`）**只命中 7 处**，逐个定性：`pull_all_futures_minute.py`（写者）、`src/data/market/futures_minute.py`（**写者**：`grep -n "SELECT\|INSERT"` 只有 `:41 CREATE TABLE` + `:127 INSERT OR REPLACE`，**该文件从不读这张表**）、`longrun_sentinel.py:97-101`（**仅存活探针**：`MAX(collected_at)`，tol 12h）、`data_source_registry.py:36`（元数据）、`_scan_series_dup.py:23`（docstring）、`_verify_longrun_sentinel_0919.py` + `tests/test_longrun_sentinel.py`（测试夹具）。

**通路 2（别名 / 动态拼名 / JOIN）**：无 `JOIN futures_minute`；无 `f"futures_*"`、无 `getattr(...futures)` 之类动态表名；`src/data/market/` 期货模块**只有两个**，都不 SELECT 分钟表。仓库里大量读 `minute_bars` 的地方（`src/agent/attribution.py:76,82`、`src/agent/environment_encoder.py:107`、`src/agent/execution_rule_backtester.py:29`、`scripts/train_minute_v2.py:170-186`）是 **A股同库不同表**。

⇒ 上一轮「零因子消费者」**被两条独立通路确认**（不是被推翻）。唯一读者是存活哨兵。

## ⑥ 该不该补抢 / 怎么补最省 ★

**一句话建议：先花 1 次调用验一道闸；验过了也只补「具体合约」并放弃全量期权——且若图的是 carry，就补日线而不是分钟线。**

- **闸（先做这个，再谈 12 h）**：唯一记录的「已到期具体合约**分钟**线」观测是**负的** —— `docs/tqsdk-minute-line-feasibility-20260916.md` 执行要点 1：「不是具体合约 `CFFEX.IF2509`——**具体合约已交割返回 0 根**」。反向证据：`SHFE.cu1603`（2016-03 交割，早已到期）**日线 47 行 ✅**（`capped-sources:199`）。**我的判读**：IF2509 那次很可能用了**早于该合约存在的日期窗**（同一文档上一个探针正是 `2016-01-04→2016-01-15`），那样无论到期与否都返回 0 ⇒ **「0 根」可能是测试窗口的伪影，不是墙**。**未核**。一次调用定案：`get_kline_data_series("SHFE.cu1603", 60, 2016-01-04, 2016-06-30)`——非 0 ⇒ 整条路通；为 0 ⇒ 分钟线整件事作废，只剩日线。
- **少花 50 倍的替代**：5,516 这条数里**唯一被点名的消费方理由**是期限结构/展期收益(carry)（`capped-sources:200`），而 carry 是**日频**信号。日线 1 次调用/合约、文档实测 **3–8 h**（`:202`）、磁盘 ≈ 190 MB ⇒ **同一因子 1/50 的成本**。
- **若坚持分钟线**：砍标的别砍刻度 —— 最活跃 ~20 品种 × 各自 vintage（用 `query_symbol_info` 拿权威到期月，照 `tqsdk_ranking_pull.py:154-193` 的 `_load_meta` 写法）≈ 1,200 合约 ⇒ **~2.5–8 h**；块区间必须按合约真实上市/交割月算（别走 `first_year()` 的 2016 回落）。
- **期权**：≥6.2 天 > 4 天，数学上完不成；要做只做少数流动品种近月平值（~1–2k 张）。
- **反例（支持补分钟线的那一面）**：若目标是**日内**结构（日内期限结构、换月当日的分钟级持仓迁移、跨期套利），日线**无法替代**，且 09-29 之后不可补；而分钟线还能**免费降采样出日线**，是严格超集。所以分钟线在**信息量**上不被日线击败，只在**时间预算**上被击败。
- **补一个可能没料到的利好**：5,516 是**时点清单且含已到期合约**（`tqsdk_ranking_pull.py:223` docstring「全部 FUTURE 合约（含已到期）」；实测 `futures_member_ranking` 有 **2,038 个**已到期具体合约、`progress.cursor_date` 跨 **2021-04-14 → 2027-08-27**）⇒ 抢下来是**约 5 年合约 vintage**、真能重建期限结构，**不是只有 1 年**。

**相关文件（绝对路径）**：`C:/Users/<USER>\finagent\scripts\pull_all_futures_minute.py`、`C:/Users/<USER>\finagent\scripts\pull_all_futures.py`、`C:/Users/<USER>\finagent\scripts\tqsdk_ranking_pull.py`、`C:/Users/<USER>\finagent\scripts\_pull_all_futures_minute.log`、`C:/Users/<USER>\finagent\src\data\market\futures_minute.py`、`C:/Users/<USER>\finagent\scripts\longrun_sentinel.py`、`C:/Users/<USER>\finagent\docs\tqsdk-minute-line-feasibility-20260916.md`、`C:/Users/<USER>\finagent\docs\evidence-20260919-capped-sources.md`、`C:/Users/<USER>\finagent\docs\backlog-master-20260917.md:2688`、`<EXCLUDED_DATA_ROOT>\minute_bars.db`。

**我可能错的地方**：③ 全是模型不是实测（未获授权发 tqsdk 调用）；② 的 `--list` 判定基于读码（`:216`/`:218`），未运行验证；⑤ 是两条通路 + 库内对象普查的合取，若存在「表名从配置变量传入」的路径（我 grep 过动态拼名，未命中）则会漏。
