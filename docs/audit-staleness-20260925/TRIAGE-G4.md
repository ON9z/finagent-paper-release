# TRIAGE G4 —— 未收口 29 条

> 分片范围：**SEC26 · SEC27 · SEC28 · SEC29 · SEC30 · SEC31**（2+3+7+11+2+4 = **29**）
> 取数口径：`logs/tmp_handoff/open_by_section.md`（按节列全部未收口）→ 逐条按 ID 去
> `docs/backlog-master-20260917.md` 读**完整状态格与正文**（编号行在 `:2222-2291`；
> 正文在 §五 H/O、§六、§七、§八、§九）。
> ⛔ 本次全程只读：库一律 `?mode=ro`、无 git 写、无代码/账本/记忆改动。
> ⚠ 出处一律是**我本次跑出来的**；`docs/evidence-20260919-*` 与 `falsified-registry` 只作
> 「去哪里找」的线索，**每一条都另跑了当前态复核**（作业单 §0 的过期警告）。

---

## A. 汇总（与 §B 逐行相加一致）

```
T-闭 0 · T-幽 15 · T-设 2 · T-真 11 · T-裁 1 · T-核 0     合计 = 29
```

⚠ `已收口（建议改 ✅）` = T-幽 15 + T-设 2 = **17**；`确认真未做` = **11**；`待你定` = **1**。

---

## B. 建议状态变更表（供队长机械应用）

| ID | 现首标记 | 判类 | 建议新首标记 | 一句话依据 | 出处（sha / 文件:符号名 / 命令） |
|---|---|---|---|---|---|
| 34 | 开 | T-真 | 开 | `_load_prev()` **仍只读 `git show HEAD:<snap>`**；机制成立但**不是 git 锁死锁**（09-19 已改写为「HEAD 自指基线」），根因未改，靠 `.githooks/pre-commit` 的「快照须单独提交 + `--no-verify`」协议绕过 | `scripts/audit_write_paths.py:496-514`（docstring 逐字「绝不回退工作区文件」）· `.githooks/pre-commit:204-216` |
| 35 | 开 | T-真 | 开 | 复量：`elif d.get("last_scan") is None and d.get("status") == "trading": score -= 15` —— **仍无任何时长维度**（无 `status_since`；同日修好的 `#78` 只补了 `frozen` 一条） | `src/web_server.py:1240-1241`（+`:1246-1253` 是 #78 的另一条） |
| 37 | 开 | T-真 | 开 | 注释逐字仍在（「鳄鱼多日持仓(时间止损最长15天)」），代码无 15 天常量。**缓解已做**（两个 skill 都标注了「该数字来自注释、非强制常量」），但**注释本身未改**。⚠ 与 `#95(a)`「止损 docstring 反」**是同一件事** | `src/analysis/chase_filters.py:35-36` · `.claude/skills/chase-filter.md:47` · `.claude/skills/holding-check.md:95` · `backlog-master:2336` |
| 38 | 开 | T-真 | 开 | 复量：锁文件内容 = `str(os.getpid())`（**裸 PID**），`_pid_running` 走 `tasklist` + **子串** `str(pid) in stdout` ⇒ PID 复用会静默跳过当日采集 | `collect_concept_boards_ths.py:167-171,176-192`（`LOCK_FILE` 在 `:57`） |
| 40 | 开 | T-真 | 开 | 复量：`if not _acquire_lock(): sys.exit(0)` **原样** ⇒ 锁跳过 = `LastTaskResult=0` = 成功假象 | `collect_concept_boards_ths.py:214-215` |
| 41 | 开 | T-幽 | ✅ | 实测 `money_flow_daily` = **2016-01-04 → 2026-09-24 / 11,356,139 行**，**逐年连续**（2016=703,688 · 2018=854,543 · 2021=1,073,214 · 2023=1,242,471）。⚠ **源是新浪 lscjfb，不是 tushare pro** | SQL（本文 §B 复算）· `backfill_money_flow_sina.py` docstring 逐字「新浪资金流全历史回补 — lscjfb 端点 (16年历史, 未被封)」 |
| 42 | 开 | T-设 | ✅ | `stock_daily` 四列 100% NULL **是有意**：消费侧改读 `stock_daily_qfq`（同盘 2016-01-04 起 11,449,165 行）。docstring 逐字「⚠ **不要用它做估值/市值类筛选**（#96）… `stock_daily` 的 pe_ttm/pb/total_mv/circ_mv 四列**全表 100% 为 NULL**」 | `src/data/storage/repositories.py:97-107` · `src/agent/factor_backtester.py:461` |
| 43 | 开 | T-幽 | ✅ | `AVAILABLE_SINCE["dragontiger"] = "2016-01-04"`；`dragon_tiger_seat` 机构席位逐年 2016→2026 全有（11,260/7,135/…/24,158）；`factor_library` docstring 记「【09-02 10年重验】…10 年比 2 年(t=4.7)更强」 | `src/agent/factor_library.py:790,782-788` · SQL |
| 44 | 开 | T-真 | 开 | **前半部分完成**：`stock_daily` 里 ETF 型代码 **134/1671** 有 2020 前历史、**1537 只 recent-only**（如 512880 仅 178 行、2026-01-05 起）；**后半未做**：`GridBacktester` 全仓**零调用者** | SQL · `backfill_etf_daily_2016.py` docstring（「解锁 网格/情绪反向 用真实 ETF 跑」）· `grep -rn "GridBacktester" --include=*.py` |
| 45 | 开 | T-真 | 开 | **前置已满足**：`fundamental_indicators.pub_date` 已回补（**179,330/211,842 = 84.7%**，2016-04-08→2026-08-31）+ 已接 PIT（`:550` 用 `pub_date`，缺则回退 `_report_avail`）。⚠ 但**PEAD/SUE 因子本身不存在**（全仓无 SUE 实现）⇒「重测」无对象；家族侧已重测并落证伪簿 | SQL · `scripts/backfill_fundamental_pubdate.py` docstring · `src/agent/factor_backtester.py:530,550` · `docs/falsified-registry.md:48` |
| 46 | 开 | T-幽 | ✅ | **就是那个脚本的建脚本理由** —— docstring 首行逐字「全因子重验 — **qfq 覆盖缺口修复后**, 把所有受影响的因子按最严验证标准重跑」；产物 `reverify_factors.json` = **42 行** | `reverify_factors.py:1-6,35,52` · `reverify_factors.json`（mtime 09-12 17:45） |
| 47 | 开 | T-幽 | ✅ | 同一产物即「**14 因子 × h5/10/20**」重验（42 行，含 `size` verdict=FAIL 与三条失败闸门串）；size 单独复验另见证伪簿 A7（幸存者修正后净超额 +0.70%→**−0.205%**、NW t 7.20→1.82） | `reverify_factors.json` · `docs/falsified-registry.md:53` · `~/.claude/.../finagent-size-survivorship-bias.md` |
| 48 | 开 | T-幽 | ✅ | 已修：`_urlopen(req, timeout=15)`（`:634/:754`）+ `_install_requests_timeout()` 导入即 patch `HTTPAdapter.send` 注入 `(8.0, 30.0)`（`:84-103`）+ `timeout` 计数与 `_sina_kline_record("timeout")` | `src/data/sources/sina_client.py:67-103,634,651,754` |
| 49 | 开 | T-幽 | ✅ | 已修：`days_old = (_d.today() - _d.fromisoformat(str(latest))).days`，就地注释逐字「旧代码按 `[:4][4:6][6:8]` 切片会 `int('8-')` 抛错」 | `src/web_server.py:1233-1234` |
| 50 | 开 | T-幽 | ✅ | 阈值**已定 12 分钟**（不是 6 也不是 8）：`if gap_min > 12`；docstring 逐字「阈值设 12 分钟(>2 个完整周期)才判停摆, 避免旧 6 分钟阈值在健康采集下频繁『擦肩误报』(2026-08-26 已证实)」 | `src/web_server.py:1414-1434` |
| 51 | 开 | T-幽 | ✅ | 实测：`powercfg -a` ⇒ **「待机(S0 低电量待机) 系统固件不支持」**（Modern Standby 本机不可用）· `powercfg -q SCHEME_CURRENT SUB_SLEEP` ⇒ `STANDBYIDLE`/`HIBERNATEIDLE` 交直流**均 `0x0`（从不）** · 电源方案里**无 `LIDACTION` 项** | 上述两条命令的原文输出 |
| 52 | 开 | T-真 | 开 | 复量：`SELECT * FROM pending_orders WHERE status='pending' ORDER BY created_at` —— **无任何年龄/过期条件**；`MAX_ORDER_RETRIES=3` + 终态 `failed` 只覆盖**异常**路径，**不覆盖「挂单活得比 TTL 长」**。⚠ 与 `#95(c)`「挂单永久阻塞」**是同一件事**；`#126` 是兄弟（`failed` 无回收） | `src/simulation/async_orders.py:232-234,34-35,55,448-475` · `backlog-master:2336,2338` |
| 53 | 开 | T-幽 | ✅ | **两次独立实测均未复现**：净额≠0 的 symbol = **0**；`sim_positions`=0 · `sim_trades`=342。⚠ 性质是「**不成立**」而非「做完了」—— 见 §G① | SQL（本次 + 09-19 census §3 行 36 同结论） |
| 54 | 开 | T-幽 | ✅ | 实测 `minute_bars.db.market_state_daily` = **21 行 / 2026-07-28→2026-09-24**（09-17 记的「仅 9 行」早过期）；日更已挂在盘后管线（就地注释「每日盘后自愈 … 09-10 实锤: 该表自 08-10 停更」） | SQL · `src/data/pipeline.py:660-668` |
| 55 | 开 | T-幽 | ✅ | **原陈述不准确**：实体映射**存在且已接线** —— `_map_event_to_stocks`（概念→申万行业→按成交额取活跃股）+ daemon 懒加载 `NewsEventGate`；词典 `CONCEPT_TO_SW_INDUSTRY` 实测 **18 个概念** | `src/agent/news_event_gate.py:220-249` · `src/agent/trading_daemon.py:959-960` · `src/data/news/policy_extractor.py:97` |
| 56 | 开 | T-真 | 开 | **买侧结果从来没有人量**：`attribution.py` 只有 `analyze_missed_winners`/`analyze_avoided_losers`，而 `_bought_symbols` 的**唯一用途是把已买股从这两个分析里排除掉**（`:229`/`:388`）⇒ 无 bought-side T+1 收益产物 | `src/agent/attribution.py:153,197,229,375,388` + `git log --all --grep=次日收益`（0 命中） |
| 57 | 开 | T-幽 | ✅ | replay 框架**已建、已排程、在跑**：`FinAgent_Replay` = **就绪**（下次 2026-09-25 19:15）；`replay_log.txt` 有 09-23/09-24 两日「鳄鱼+猎豹 逐帧重放 + 三层对账 + `RESULT OK`」 | `schtasks -query -fo CSV` · `replay_log.txt` · `replay_daily.py:1-16` |
| 58 | 开 | T-设 | ✅ | 就地注释逐字「且 anomaly 是 **confidence 写死 0.45 的兜底策略, 本就不该排在高确信信号之前** —— 封顶后最高 1.6 分。」+「⚠ 必须封顶(min 20%)」。⚠ 「330 笔」这个**计数我未核**（见 §E） | `src/agent/trading_daemon.py:1151-1155` |
| 59 | 开 | T-幽 | ✅ | bun **已装**：`which bun` → `/c/Users/<USER>/.bun/bin/bun`，`bun --version` = **1.4.2**；并**实跑证明 bun 分支会执行**（喂非法 type ⇒ 由脚本内的 `bun -e` 打出 `invalid type "bogus"...`，且 `learnings.jsonl` 的 md5 **未变**）；该日志已有 1 条真实条目（2026-09-19T16:06） | 上述命令 + `md5sum ~/.gstack/projects/finagent/learnings.jsonl` 前后相同 |
| 60 | 开 | T-裁 | ⏳ | `gh` **已装**（`/c/Program Files/GitHub CLI/gh`）但 `gh auth status` ⇒「You are not logged into any GitHub hosts」；⚠ 只有**你本人**能做完（交互式登录） | `gh auth status` |
| 61 | 开 | T-幽 | ✅ | 已修 09-18：`if code in rejected:` **先于** `elif code in signaled:`，就地注释逐字「#61 修(09-18): **先判闸门**…实测 8 天 gate=0/execution=0/signal=4928(100%)」；`d33c18e` **是 HEAD 祖先**（`git merge-base --is-ancestor d33c18e HEAD` = YES）。⚠ 与 §九 `A1` **是同一件事** | `src/agent/attribution.py:310-315` · `git show d33c18e` |
| 62 | 开 | T-幽 | ✅ | 已修 09-19：`backup_data.py:31` 与 `vacuum_db.py:17` **都指活库**；就地注释记 139,264 B vs 1,536,000 B；活库现测 **1,622,016 B**（09-24）、死文件 139,264 B（09-04）仍在盘但**无人引用**；回归锁在 `tests/test_backup_wal.py:104,119`。⚠ 与 §九 `A2` **是同一件事** | `backup_data.py:26-31` · `vacuum_db.py:17` · `ls -la` |
| 64 | 开 | T-真 | 开 | 复量：`amount = sum(...) if trades else 19832.67`（L38）**仍在**；`UPDATE sim_portfolios SET cash = cash + ?`（L51）**无条件**执行 ⇒ 重跑即再造现金；`LIKE '2026-08-14T15:05%'` 仍在。**新增的只是** `FINAGENT_SCHEDULED=1` 拒跑（L6-7） | `rollback_300438.py:38,41-59` |
| 65 | 开 | T-真 | 开 | 复量：`DELETE FROM pending_orders WHERE status='pending'`（L10）**原样**，无 test/live 判别、无预览、无幂等；新增的同样只是 `FINAGENT_SCHEDULED` 拒跑。实测 `pending_orders` 现 `pending` = **0 行**（cancelled 68 / filled 81）⇒ 今天无害。⚠ 与 §九 `A5` **是同一件事**，`#126` 是它的兄弟 | `clean_test_orders.py:10` · SQL · `backlog-master:2338` |

---

## C. T-真 的「做完判据」清单（每条一行命令 + 期望）

| ID | 判据（命令 → 期望） |
|---|---|
| 34 | `grep -n 'HEAD:{' scripts/audit_write_paths.py` → **0 命中**（`_load_prev` 改优先 staged `git show :<path>`），且 `git log --oneline -- docs/write-path-audit.snapshot.json` 出现**不带 `--no-verify`** 的刷新提交。⚠ 同时把 ALONE 守卫从「仅同批含 `.py`」放宽（准则 17：只改一处 = 半修） |
| 35 | `grep -c 'status_since' src/web_server.py` → **≥1**，且守护块判据含时长（如 `> 300s`）；观测：**09:30–09:35 的 `/api/health` 不再出现「守护未扫描」** |
| 37 | `grep -nE '15 ?天' src/analysis/chase_filters.py` → **0 命中**（改注释或删之，并把「真规则 = 持>10日且盈亏<3%」写进去） |
| 38 | 锁文件内容含**非 PID 的身份字段**（如「PID + 进程启动时间」）或改用 `msvcrt.locking`；判据：`grep -c 'msvcrt.locking' collect_concept_boards_ths.py` → ≥1 |
| 40 | 锁跳过分支改 `sys.exit(非0)`；观测：`schtasks -query -tn FinAgent_ConceptBoard -v -fo LIST` 在**被锁跳过那天** `LastTaskResult` ≠ `0x0` |
| 44 | ① `python -c "…SELECT COUNT(*) … MIN(date)<'2020-01-01' …"` 的 ETF 组 → 从 **134** 升到 ~1750；② `grep -rn 'GridBacktester' --include=*.py .` → 出现**真实调用者** + 一份落盘报告（含「真 ETF vs index_daily 代理」对照） |
| 45 | `grep -n 'def _sue' src/agent/factor_library.py` → ≥1，且跑一次因子回测产出**含 `sue` 的 verdict 行**（落进 `factor_registry` 或 `falsified-registry`） |
| 52 | `process_pending` 的 SELECT 含年龄条件（如 `AND created_at > datetime('now','-N day')`）；新测断言**一条超龄 pending 单被判 `cancelled`/`failed` 并写入原因**，且双向夹逼（未超龄的不许被误杀） |
| 56 | 出现 bought-side T+1 产物（如 `attribution.analyze_bought_outcomes(day)` 或一张落盘报告），对 `portfolio_id=2` 的 **82 笔 BUY** 给出 T+1 收益与胜率 |
| 64 | ① `grep -n '19832.67' rollback_300438.py` → **0 命中**；② L51 的 UPDATE 位于「持仓不存在即 raise」**之后**；③ 加 `--dry-run` 并在真库上跑一次 ⇒ **现金不变** |
| 65 | 加 test/live 判别 + `--dry-run` 预览；实测在当前 0 行 pending 下 `--dry-run` 打印「计划删除 0 行」**且 md5(库) 不变** |

---

## D. T-裁 清单（要你决定什么 + 我的建议）

| ID | 要你决定什么 | 我的建议 |
|---|---|---|
| **60** | `gh` CLI 本机已装但**未认证**。要不要花一次交互式登录（`gh auth login`，只能你本人做）？ | **建议暂不做** —— 本仓的推送路径不依赖 `gh`（`git push` 已可用、远端 tag 已在），当前**找不到 `gh` 的消费者**。若你以后要用它开 PR / 读 issue，再登录；在那之前这一条应标 `⏳ 待你点头`，⛔ 不是我该去认证的（提权/对外动作）。 |

---

## E. T-核 清单（缺什么 + 卡点）—— ⛔ 不许写成结论

**本分片 T-核 = 0**。但有 **2 处「局部未核」**，如实标在下面，**它们不改变判类、只缩小该条的断言面**：

| 位置 | 我核了什么 | 我**没**核什么（卡点） |
|---|---|---|
| **#58** | 「写死 0.45 是否**设计如此**」→ ✅ 是（docstring 逐字） | 「**330 笔** BUY 异常」这个**计数**：`sim_orders` 里 `reason LIKE '%异常%' AND direction='BUY'` = **0 行**、`reason` 132/172 为 NULL ⇒ **当前库复不出来**。卡点 = 该计数出自哪个口径/哪张表（可能是月初快照）。⛔ 不因此说「330 是假的」 |
| **#57** | replay 框架**在跑**（任务就绪 + 日志两日） | 对账**基线是否可信**（见 §G②）——我只看到 `real=0` / `recall=0.0` 的读数，**没有**读 `replay_daily.py` 的 `real` 定义 ⇒ **未核** |

---

## F. 覆盖自查：分配 SEC 逐节条数 → 已读 → 已判（三数必须相等）

| 节 | 分配条数 | 已读 | 已判 | ID（逐条列出） |
|---|---|---|---|---|
| SEC26 Bug·健康监控 | 2 | 2 | 2 | 34 · 35 |
| SEC27 Bug·其他手查 | 3 | 3 | 3 | 37 · 38 · 40 |
| SEC28 数据/回补 | 7 | 7 | 7 | 41 · 42 · 43 · 44 · 45 · 46 · 47 |
| SEC29 执行/稳定性 | 11 | 11 | 11 | 48 · 49 · 50 · 51 · 52 · 53 · 54 · 55 · 56 · 57 · 58 |
| SEC30 环境 | 2 | 2 | 2 | 59 · 60 |
| SEC31 审计·最高优先 | 4 | 4 | 4 | 61 · 62 · 64 · 65 |
| **合计** | **29** | **29** | **29** | ✅ 三数相等；**无静默跳过**（跳过的：无） |

> 相加校验：2+3+7+11+2+4 = **29** = 分配单给的 29 ✔

---

## G. 我认为队长/账本错的地方（附实测）

### ① 六类里**缺一格**：「不成立 / 未复现」被挤进 T-幽

作业单 §1 的六类里没有「**前提不成立**」这一格，而本次至少有 **3 条**是这个性质：
**#53**（净额≠0 实测 0 只）· **#51**（Modern Standby 固件不支持）· **#55**（映射机制早在、原陈述不准）。
把它们塞进 T-幽（「活早已干完」）**会让下一次的人以为「做过」，而真相是「本来就不该做」** ——
与 `finagent-` 系列的「设计如此 vs 缺陷」是两个不同的收口理由。
⇒ **建议**：加第 7 类 `T-否（不成立/未复现）`，或至少在状态格里显式写「**不成立**」三个字。

### ② `执行/稳定性` 与 `审计` 两节**确有同批缺陷的不同编号**（作业单要我点名）

**已点名的 6 组同一条缺陷、两个编号**（⛔ 关一处会让计数只掉一点点，看不出还剩几个 ——
正是 `docs/backlog-dupe-map-20260924.md:21` 记的那个陷阱）：

| 缺陷 | 编号 A | 编号 B | 本次实测 |
|---|---|---|---|
| 归因把「被闸门拦」误报成「无信号」 | **#61**（SEC31） | §九 **A1** | 已修（`attribution.py:310`，d33c18e ∈ HEAD） |
| 备份备错误陈旧的 agent_memory.db | **#62**（SEC31） | §九 **A2** | 已修（两脚本均指活库） |
| rollback_300438.py 凭空造现金 | **#64**（SEC31） | §九 **A4** | **未修** |
| clean_test_orders.py 删全部 live 挂单 | **#65**（SEC31） | §九 **A5** | **未修**（+ 兄弟 `#126`） |
| 止损注释「15 天」代码无此常量 | **#37**（SEC27） | **#95(a)**「止损 docstring 反」 | **未修** |
| 挂单永久 pending | **#52**（SEC29） | **#95(c)**「挂单永久阻塞」 | **未修** |

⭐ **规律**：SEC31 的 4 条**恰好就是** §九 的 `A1/A2/A4/A5` —— **同一批缺陷分别在「A 空间」与
「裸数字空间」各记一份**（`docs/evidence-20260919-defect-census.md:525` 记过这两套编号空间并存）。
⚠ **且只有一侧被回写**：`A1`/`A2` 的正文已写「✅ 已修」，而 SEC31 的裸数字行**至今是「开」**
⇒ 这是 `work-style-status-vs-body-desync` 的**跨编号空间**形态（同一件事、两份记录、只同步一份）。
⇒ **建议**：把 `#61/#62/#64/#65` 四行改成**指向 A 行的别名**（写「同 §九 A1」），⛔ 不要各维护一份状态。

### ③ 「#46 与 #47 是同一次重验」——脚本自己的 docstring 就写着

`reverify_factors.py` 首行逐字「全因子重验 — **qfq 覆盖缺口修复后**, 把所有受影响的因子按最严验证
标准重跑」（= **#46**），而它跑的正是 **14 因子 × h5/10/20**（= **#47**）。
⇒ 两行的「修后须重验」**共用同一份产物** `reverify_factors.json`（42 行）。
⚠ 我按作业单要求**逐条判**了，但**这两条在账本里应注明「同一产物」**，否则下一个 triage 会再算两次。

### ④ `FinAgent_Replay` 的**对账基线看起来退化**（新发现，⚠ 未核机制）

`replay_log.txt` 09-24 那一日的猎豹对账逐字：

```
buy  = {'replayed': 8,  'real': 0,  'overlap': 0, 'recall': None, 'extra': [8 只]}
sell = {'replayed': 0,  'real': 134,'overlap': 0, 'recall': 0.0,  'missed': [~134 只]}
order= {'match': 0, 'total': 6, 'rate': None, 'note': '真实盘当日零成交, 无基准可比'}
```

09-23 那日同形（sell `real` 226 / `recall` 0.0）。⚠ **`real=0`（买侧）与 `real=134`（卖侧）在同一天
同时出现，而 `note` 说「真实盘当日零成交」** ⇒ 至少有一侧的 `real` **不是「真实成交」**。
⚠ **我不下结论**（未读 `replay_daily.py` 里 `real` 的定义）—— 但**这是一个每天 19:15 都在产出的
「看起来在工作」的读数**，符合「单向守卫每一秒都看起来在工作」的形状。
⇒ **建议**：派一个只读分片，**只回答一句**：「`replay_daily.py` 的 `real` 在买侧与卖侧各是什么？」

### ⑤ `stock_daily_qfq` 的**近期估值覆盖在掉**（顺手量到，不是我这 29 条里的任何一条）

实测 `stock_daily_qfq` 四个估值列的 NULL 数（按年）：2023/2024/2025 的 `total_mv`/`circ_mv`
**NULL = 0**；而 **2026 年 1,231,697 行里 `total_mv` NULL = 269,140（21.9%）、`pe_ttm` NULL = 538,802（43.7%）、`pb` NULL = 276,496（22.4%）**。
⚠ 这**可能**只是「最近交易日未回补完」的正常形状（最新日 2026-09-24），也**可能**是日更缺口 ——
**我未核**（没按日拆过）。⛔ 不写进任何条目，只在此登记，供需要的人接手。

### ⑥ 一个**工具层面的坑**（写给下一个 triage 分片）

`git log --grep` 在本仓**对裸数字编号基本无效**：本仓的 git 历史**起于 2026-09-15 的基线快照**
（`4686b76 基线快照：09-15 无版本控制起点`）⇒ 09-15 之前的所有修复**在 git 里查不到**。
本次 29 条里 **#54 / #48 / #56 的修复都早于基线**，靠 `git log -S` 只能拿到那一条基线提交。
⇒ **通路 A（`git log --grep <编号>`）对这批编号近乎全空，⛔ 不能读成「没做」** ——
必须改走「**读代码现值 / SQL 现值**」这条通路（本次 §B 里 17 条 ✅ 全部是这么定的）。
