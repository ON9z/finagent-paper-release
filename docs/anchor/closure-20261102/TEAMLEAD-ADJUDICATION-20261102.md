# TEAM-LEAD 裁决：`PREMISE-RECHECK-20261102.md`（2026-11-02 02:2x）

对象 = `closure` 交付的 77 条前提复核（同目录 `PREMISE-RECHECK-20261102.md`，168 行 / 35,297 B）。
本笔**只裁决、只复算**；⛔ 不改它的文件、⛔ 不动账本首标记。

---

## 1 · 先复算它的名单（准则 02：转述必须复算）

我**没有**读它的 §2 就下结论，而是从**表体本身**（第 20–101 行，按 `|` 切第 5 格）重新数了一遍：

```
awk -F'|' 'NF>=7 && $2 !~ /^---/ {... print $5}' | sort | uniq
```

| 判决 | 我的现算 | 它 §2 的声明 |
|---|---|---|
| 仍成立 | **64** | 64 |
| 已不成立 | **7** | 7 |
| 判不了 | **6** | 6 |
| 合计 | **77** | 77 == 77 ✓ |

**逐条名字也一致**（`diff` 无差异）。⇒ 「77 条身份与分类计数」这条自证断言**成立**，⛔ 不是转述。

---

## 2 · 逐条复算那 7 条「已不成立」

| 条 | 它的判据（现跑） | 我的复算 | 结论 |
|---|---|---|---|
| `1` | `observation_factor_pnl` 六日各 12 行 | 六日各 **12** 行 · 全表 31,483 · MAX(date) 2026-10-30 | ✅ 一致 |
| `52` | `pending_orders` 在 `market_data.db` · 149 行 | cancelled **68** + filled **81** = **149** | ✅ 一致 |
| `A131` | `llm_calls` production task NULL = 0 | production **887** / NULL **0** · unknown 9,298/NULL 7,113 | ✅ 一致 |
| `A133` | `_ruler_runs/s20261019_n1rule3_arm-R_nf4.json` 已跑 | 49,326 B · mtime **10-21 23:43** | ✅ 一致 |
| `A135` | `ls <EXCLUDED_DATA_ROOT>/backup/minute_bars.*` ⇒ 唯一副本 10-01、距今 32 天 | **见 §3：这条判错了** | ❌ **错** |
| `W10` | `.env` 在 git 历史与索引里都 0 命中 | `rev-list --all --objects` = **0** · `ls-files` = **0** | ✅ 一致 |
| `W29` | `_check_qfq_completeness.py --days 20` ⇒ rc=0 | 20/20 逐日 **1.0000** · FAIL **0/20** · **rc=0** | ✅ 一致 |

⚠ `A131` 的「已不成立」是**被修好的**，⛔ 不是「当初量错了」：原 59 行是真的，是我 2026-11-02 01:59:29 按用户逐字点名补齐之后才变成 0。这条区别必须留在纸面上，否则后人会把它读成「原判据写错了」。

---

## 3 · ⛔ A135 判错：它漏了一个目录

**它做的**：`ls -la <EXCLUDED_DATA_ROOT>/backup/minute_bars.*` ⇒ 只有 `minute_bars.20261001_173501.pre_analyze.db`，且那是 `scripts/_backup_minute_bars_once_20261001.py` 的**一次性**落点。

**它漏的**：`<EXCLUDED_DATA_ROOT>/backup**s**/`（复数）—— 每日轮转目录。

```
<EXCLUDED_DATA_ROOT>/backups/20261030_160809/minute_bars.db   13,858,402,304 B   mtime 2026-10-30 16:16
manifest.json → items["分钟线训练数据(大)"] = "13216.4 MB" · item_ids["…"] = "minute_bars"
```

**第二条通路**（⛔ 不靠列目录，改问「它自己怎么记账」）：`backup_data.py` 的日志 `backup_log.txt`。

| `=== 全量备份` | 分钟线一项 |
|---|---|
| 2026-09-25 15:37:39（周五） | 10029.9 MB |
| 2026-10-02 15:33:32（周五） | 10598.7 MB |
| 2026-10-09 16:04:42（周五） | 10758.2 MB |
| 2026-10-16 16:02:15（周五） | 13213.3 MB |
| 2026-10-23 16:05:49（周五） | 13179.8 MB |
| 2026-10-30 16:08:09（周五） | 13216.4 MB |

`date -d` 逐个核过：**六个全是周五**；其余日批次该行一律 `skipped (large, use --all)`。

**⇒ A135 ② 的原句**「两个周五之间 `minute_bars.db` **最多 6 天**只存在于活盘（备份间隔 7 天，⛔ 不是每日）」
**被日志实证 6 次 ⇒ 仍成立**，⛔ 不是已不成立。今日 2026-11-02 = 周一，距上次全量 **3 天**。

⚠ **这份「仍成立」自带到期日 2026-11-06**（下一个周五）：若那次全量备份没跑，② 才转假。
核对方式（现算，⛔ 不写死值）= `grep -c "=== 全量备份" backup_log.txt` + `ls -la <EXCLUDED_DATA_ROOT>/backups/<最新批次>/minute_bars.db`。
⛔ 本笔**不**为此新增守卫 / 调度 / 告警（2026-09-29 纪律）。

### 3.1 再往下一层：它**为什么会按时出现**（第三条通路 = 调度任务本身）

`FinAgent_Backup`（State=Ready）→ `backup_task.bat`，第 102–105 行逐字：

```
REM Weekly full backup on Friday (includes minute_bars + VACUUM)
powershell -NoProfile -Command "if((Get-Date).DayOfWeek -eq 'Friday'){exit 0}else{exit 1}"
if %errorlevel%==0 (
    … backup_data.py --all >> "backup_log.txt" 2>&1
    … vacuum_db.py       >> "backup_log.txt" 2>&1
)
```

⇒ 周五全量是**写死在批处理里的分支**，⛔ 不是「谁记得手动跑」。

⚠ 但它有**已知的失效形态**，且这条形态就写在同一个文件顶部：2026-09-21 实测该任务跑 **4h11m** 被 `PT2H` 到点杀掉，
注释逐字「**EVERY LINE BELOW THIS POINT NEVER RAN**（…weekly `--all`）」。
⭐ 现读：`ExecutionTimeLimit=**PT12H**` · `StartWhenAvailable=True` · `LastTaskResult=**0**`（2026-11-01 15:30:30）
⇒ 那条失效路径**已被抬高**，⛔ 不是还在。

⇒ 结论加强为：**② 是「设计保证 + 6/6 日志实证」，它的失效方式是「任务被杀 / 没触发」，⛔ 不是「设计上本来就没有」**。

---

## 3.2 ⚠ 量具自伤：`schtasks //query` 的「空结果」不是「没有任务」

我第一次查计划任务得到 **0 行**，差点写成「没有别的调度」。
真相：`schtasks //query` 在本 MSYS 下报「无效的参数/选项」、**rc=0**、错误串走 **GBK stderr** ⇒ 管道里看起来**完全是空的**。
换 `powershell -NoProfile -Command "Get-ScheduledTask"` ⇒ **40+ 个任务**（含 `FinAgent_Backup` / `FinAgent_0830_fixverify` / `FinAgent_Weekend` …）。

⚠ 这条**同时削弱了本报告里约 22 行的证据面**：那些行的判据都是「`.githooks` 与 `scheduler.py` 内 X 0 命中 ⇒ 无自动通路」。
`.githooks/pre-commit` 与 `scheduler.py` **都不是**「自动通路」的全部 —— 至少还有：
① `~/.claude/settings.json` 的 SessionStart / Stop / UserPromptSubmit 钩子（`check_pending` · `backlog_status` · `lessons_gate` · `defect_claim_gate` · `checklist_hook`）；
② **40+ 个 Windows 计划任务**。
⭐ 我**逐个看了**①的作用面：它们守的是**会话/断言/记忆**，⛔ 不守这些账本条（如 A141/A142/A143/A146/A157…）⇒ **那 22 条的结论我判为不变**，
但**它们的证据面是子集，⛔ 不是全称**。唯一被这条量具**直接**影响的条目是 `A118`（「本脚本**没有每日 08:30 的调度**」）：
`FinAgent_0830_fixverify` 确实存在，但它的动作是 `scripts/fix_batch_0830.py --verify`，**不是** `backfill_money_standalone.py`
⇒ `A118` 仍成立，而这次是**查了那个 08:30 的任务本身**才断的，⛔ 不是靠「grep 不到」。

**已落**：账本 `A135` 格 append 一条订正（`_ledger_edit.py append --row '| **A135**'`，首标记未改，⛔ 未动他人字）。
计数复核：622 / 413 / 77 / 132 **未变**；`pytest -k "ledger or backlog"` = **95 passed / 1 skipped**。

---

## 4 · 一处小错（不影响判决，但会影响别人引用）

它 §2 末尾写：「**已不成立**的 7 条里，有 3 条是『格内的数已经过期』（`A135` 6→32 天、`A131` 59→0 行、**`A95`** 4,202.5→8,081.4 MB）」。
但 `A95` 在**它自己的表体**和**它自己的 §2 名单**里都是 **判不了**（因为「R1 训练与收尾链在跑」量不到）。
⇒ 那句把 6 条里的 `A95` 数进了 7 条。号码过期是真的（8,081.4 MB 我信它的读数，未复算），**分类是错的**。

---

## 5 · 本笔的边界（⛔ 别读成「77 条都复核过了」）

- ✅ 复算：77 条的**分类计数与名单**、7 条「已不成立」的**行内判据**。
- ⛔ 未复核：其余 64 条「仍成立」与 6 条「判不了」的**正文**（我只看了表尾若干行）。
- ⛔ 未复核：它 §3 的三条负控、§4 的六条附带发现。
- ⛔ 未改：它文件的任何一个字节（订正请求已发回 `closure` 本人）。
