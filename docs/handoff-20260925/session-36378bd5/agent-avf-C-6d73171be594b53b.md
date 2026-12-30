# 分片报告：vf-C

> 队：session-36378bd5
> 描述：Verify ghost batch C
> 分身文件：`agent-avf-C-6d73171be594b53b.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

收到两个子代理的报告后，我复核了它们的关键新证据 —— 其中一条**推翻了我先前报告里的一处结论**。下面是合并后的最终版。

---

# 分片 C 复核 · 最终版（10 条，只读）

**基线** `git rev-parse --short HEAD` = `06a917e`（2026-09-25 02:11:45）。相关路径 `git status --porcelain` 全空 ⇒ 凡标 ✅ 的都是**已提交**。
⚠ 总账**复核期间被实时编辑**（mtime `01:54 → 02:25:54`，§20/§23 两格在此期间被改）；行号是读到那一刻的。

| 条(哪节+号) | 判定 | HEAD? | 残留? |
|---|---|---|---|
| **A7**（`🚧`:154） | **不可关** | 部分 ✅ | ✅ 有 |
| **A8**（`🚧`:155） | **不可关** | 部分 ✅ | ✅ **3 项未修** |
| **A16**（`🚧`:187） | **不可关**（主症状已修**且已在线上被观察到**） | ✅ | ✅ 有：(a)(b)(c) |
| **A29**（`🚧`:222） | **核心可关**（账本未同步） | ✅ | ⚠ 账本残留 |
| **A38**（`🚧`:218） | **不可关** ⭐ 裁决在邻居格 | — | ✅ 有 |
| **P1 `11`**（:2187） | ⚠ **口径题**（见下） | ✅ | ⚠ 字面仍真 |
| **P1 `13`**（:2189） | **可关**（主连抢拉已完成，DB 独立吻合） | ⚠ 日志 untracked | ⚠ 期权/具体合约需另挂 |
| **P1 `15`**（:2191） | **「空表」前提可关；「已办完」证据不足** | — | ✅ 有 |
| **P1 `20`**（:2196） | **可关** | — | ✅ tracked 遗留 |
| **P2 `23`**（:2204） | **可关（已不成立）** | ✅ | 无 |

## ⛔ 订正：A16 残留 (d) 我错了

我先前写「(d) 未重启、无线上行为实测 —— 作者自报、我未反驳」。**那是转述，不是实测** —— 我犯了自己报告里点名的那条准则 02。三条只读通路实测后 **(d) 不成立**：

```
$ grep -n "Event finished without ok" web_server.stdout.2026-09-24.log
16:2026-09-24 09:20:22 [warning] Event finished without ok  error='跑了但 0 产出 — itick_daily
   落库行数(handler 正常返回, 一行都没写)' ev=itick_daily status=empty
   （前文 :12-15：[失败] forex 增量: HTTP 401 / [失败] indices: HTTP 401 / 0 条）
```
这**正是 A16 立案的同一形状**，现在报 `empty` 而非 `ok`。第二通路 `<EXCLUDED_DATA_ROOT>/database/scheduler_state.json`：`_status.itick_daily = {'date':'2026-09-24','status':'empty',…}`，`STATUS COUNTS: {'ok':11,'failed':1,'empty':1}`，且我用 `src.utils.atomic_state.checksum_of` 复算 `_checksum` → **MATCH=True, `_v`=2**（是调度器自己写的）。第三通路证明这是**新**行为：`git show b42cce4^:src/agent/scheduler.py | grep -c empty` = **0**，旧 `_mark` 状态字面量只有 `failed/ok/running/skipped`。
⇒ **A16 判定不变（不可关）**，理由只剩 **(a)(b)(c)**。

## 三处「我 vs 分片」的判决分歧（两边都摆出来，不替你定）

- **P1 §11**：我判「可关（换通道）」，分片判 **不可关**。分片给了一条我没查的硬事实：`backup_task.bat:95` 跑的正是 `check_pending.py --llm-only`，而 `check_pending.py:586` → `:589 return 0`，**早于 `:839 check_source_expiry()`** ⇒ **唯一"被调度"的那次调用根本走不到注册表**；`.bat`/schtasks/cron 全无。⚠ 但 `A22` 行自己写着「**仍未做**：挂进 `post_market`…—— 但**已无必要**，会话体检这条通道够用」。⇒ **纯口径题**，我先前用「可关（换了通道）」并已标注「字面仍真」，但要按字面判就是不可关。
- **P1 §13**：事实两边一致（`scripts/_pull_all_futures_minute.log` 末行 `[88/88] … 56633983 根` + `完成: 56633983 根, 耗时 167.6min`；`scripts/_pull_all_futures.log` `完成: 成功 88 / 失败 0`；DB 独立吻合 `futures_minute` COUNT=56,632,579 / 88 symbol）。分歧只在**范围**：格下有「**未做但可做**：具体合约（5516 个）与**期权**；**本阶段只抢主连**」+ tqsdk **09-29 到期（距今 4 天）**。我读「本阶段只抢主连」= 明确排除 ⇒ 可关。建议**关 §13，把期权/具体合约另挂新项**（有时间压力，别埋在格内）。
- **P1 §15**：只读 SQL `SELECT COUNT(*) FROM observation_policy_events` → **`(2,)`**，两行均 `date='2026-09-23'` ⇒ 「空表」**已被证伪**。但分片补了两条我认可的点：写者**只触发过一次**（09-24/09-25 无新行）、`evidence-20260920-freshness-cadence-classification.md:18` 有「**归类需裁决**」残留、`db-inventory.md:98`/`data-source-map.md:342`/`capability-map.md:271` **仍印 0 行**。⇒ 我把措辞从「可关」降级为**「前提可关，'已办完'证据不足」**。

## ⭐ 元发现：普查的「已办完/已不成立」在仓里**没有出处**

```
$ python … logs/tmp_before.json（409 行机器可读快照）
{'id':'11',…,'status':'开','done':False} · {'id':'13',…,'status':'进行中','done':False}
{'id':'15',…,'done':False} · {'id':'20',…,'done':False} · {'id':'23',…,'done':False}
$ grep -c "<各项关键词>" docs/backlog-disposition-20260924.md docs/backlog-dupe-map-20260924.md
data_source_registry 0/0 · observation_policy_events 0/0 · backfill_star_volume 0/0 · B/C 维度 0/0 · tqsdk 0/0
```
措辞从严：**我没找到任何断言这 5 项已完成的工件** —— 能找到的唯一机器可读记录是 `done: False`。若那批分片的结论只活在对话里，那本身就是本项目那条「产出放在会话里 = 看着已交付实则不在库里」的实例。

## 仍然成立的部分（我在首份报告里的，未变）

- **A7 不可关**：`grep -c watchdog_ctl watchdog.bat` = **0**、`git show HEAD:watchdog.bat | grep -c` = **0**；`timeout.exe` 在 `:52/82/84/87`。⚠ `watchdog.bat` 在**仓库根**，`scripts/watchdog.bat` **不存在**（按 `scripts/` 找会得到空 ⇒ 看起来像"不成立"）。`#74/#75/#76` 已办（`ad64f9a` 是 HEAD 祖先；`_spawn_daemon`/`_acquire_instance_lock` 在 `web_server.py:42/1618`）。`#72` 未接线；阻塞 = 需你点名「停 watchdog PID 22728 → 改 `watchdog.bat` → 起」（该 PID 实测在跑）。
- **A8 不可关**：`#131`（`vacuum_db.py:35` / `scripts/optimize_db.py:102,127` / `src/agent/data_lifecycle.py:264-267`，三条 VACUUM 无互斥）、`#132`（`backup_data.py:143-150` **无条件 `rmtree`**，且**无测试覆盖**）、`#134`（`:127` manifest 以中文 desc 为 key、不记源大小）**三项我逐条读代码确认未修**；`#62`/`#63`/`#129`/`#130`/`#133` 已修（manifest `AI记忆` 0.1MB→1.5MB；16/16 有 `-X utf8`）；`#128` 手工备份在（`20260922_001604/minute_bars.db` = 10,308,653,056 B），但 `backup_log.txt` **28508 行里 `全量备份` 仍 0 次**，**今天周五 09-25 15:30** 是重排后第一个窗口。
- **A29 核心可关、账本落后**：写者 `src/data/universe.py:222 today_iso`（`:273`/`:287`）在 HEAD，回归锁在 HEAD；两条只读通路实测**0 个整数行、0 个非 ISO 值**（`typeof` 全 `text`/`null`；`GLOB` 8 位数 = 0；长度只有 `None`/`10`）⇒ **存量 662/664 行已清**；但格内仍写「未迁移」，且**我找不到任何执行记录**（无 commit/脚本/日志）。
- **A38 裁决在邻居格**：**`docs/backlog-master-20260917.md:235` 的 `| **A52** |` 那行、第 4 列（状态格）** 逐字写着 `✅✅ 2026-09-23 21:0x 用户裁决：改判为「LLM 出因子表达式」，但【保留（LLM＋因子）共同选股】`；而 **A38 自己那格（`:218`）首词仍是 `⏳ 待裁`**。那份订正当时**只改了 A52 一条**（`docs/decision-sheet-20260924.md:12-22` §0 逐字「**最小改动原则**：只改状态格的首词」）⇒ A38/A26 未被改 = **半个修复（准则 17）**。执行确实未做：`orchestrator.py:64 AI_SELECT_ENABLED=False`；`0.5` 已换成具名常量 `AI_SELECT_FALLBACK_SCORE`（`:82`）+ 标源（`:83`），但 `:78-79` 逐字「**真正的"给 LLM 赋分"是另一步**…**不在本次**」⇒ Step 2 本体未做，Step 4 需你单独点名。

**未做**：未跑 pytest、未开任何读写连接（只 `mode=ro` + `busy_timeout`）、未写/改任何文件。另：我派出的 2 个只读子代理**都先失败了一次 handback**，我按你的清单自救跑完了全部 10 条；上文凡引用子代理的地方，我都已**自己复算过**（A16 三条通路、§20 集合算术+量纲、§23 AST 5 条 return、§11 的 `--llm-only` 短路）—— 唯一一处我**没**自己跑的是分片对 `logs/tmp_before.json` 的解析，我复跑后逐字一致。
