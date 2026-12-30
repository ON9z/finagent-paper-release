# 普查：「失败路径上返回成功值」这一类（2026-09-25）

> 起因：`N12` 第 2 层（`collect_etf_premium.py` 失败返回 `0`，与「合法空」同值）
> 与 `W49`（`collect_concept_boards_ths.py::main` 在 `fail > 0` 时仍退 0）**是同一个类**
> ⇒ 按本仓「**修一类要全文复查**」做普查。

## 判据面（明写）

- **代码面**：仓库根 + `scripts/` 的顶层 `*.py`（**530 个**；未递归进 `src/`、`tests/`）
- **手法**：AST 找 `return 0` / `return False` / `sys.exit(0)` 出现在 `except` 块或含 `fail|err` 的 `if` 分支里
- **调度面**：仓库根 `*.bat`（15 个）里有没有看 `errorlevel`

## 结果一：代码 25 处

⚠ **25 不是 25 个缺陷** —— 必须按「**它自己声明了没有**」+「**打了没有**」分栏：

| 类 | 数 | 判据 | 条目 |
|---|---|---|---|
| **A 声明有意 fail-open** | **7** | 上下文含「不阻断 / fail-open / 宁可 / 不拦 / 没有传感器」 | `check_pending.py:140/195/205/497/570`（5 处**每处都 print**）· `defect_claim_gate.py:531`（「拿不到输入 ⇒ 不拦」）· `pull_itick_all.py:128`（「查不到 ⇒ fail-open（宁可多拉, 不可漏）」） |
| **B 有打印、无声明** | **10** | 段内有 `print` / `stderr` | 含 `collect_etf_premium.py:52`（`N12` 第 2 层）· `collect_macro.py:53` · `replay_daily.py:156/176` · `backfill_history.py:126` · `backfill_qfq_daily.py:78` · `restart_and_verify.py:71` · `_verify_guard_fails_on_old_code.py:149/232` · `test_blocktrade.py:26` |
| **C 静默候选** | **8** | 无声明、无打印 | `backfill_fund_holdings_2016.py:56` · `backfill_th_financials.py:88` · `collect_concept_boards_ths.py:173` · `backfill_money_flow_sina.py:56` · `checklist_hook.py:81` · `data_integrity_sentinel.py:83` · `defect_claim_gate.py:492` · `pull_itick_all.py:177` |

⛔ **本表不是缺陷判决。** 判缺陷还要两条：**读它自己声明的意图**（含行内注释）+ **读调用方**。

### ⚠ 已发现的一处假阳性（用来标定本表的不可信度）

`checklist_hook.py:81` 的行内注释逐字是「**读不到 JSON ⇒ 静默**」—— **它自己声明了**。
⚠ 而我的分类正则只写了「不静默」，**没收「静默」** ⇒ 它被错误地归进 C。
⇒ 这正是 `work-style-guard-shape-default-deny`（**守卫的词表要默认拒绝**）那一族：
**枚举词表时漏一个词，就会静默错一类。**

### ✅ 已确认的一处真缺陷（`N12` 第 2 层）

`collect_etf_premium.py:52` —— `except` 里 `print("  [FAIL] …")` **然后 `return 0`**；
调用方 `:108` 用 `if n > 0:` 判成功 ⇒ **失败与「非交易日合法空」（`:46` 也返回 0）不可区分**。
⚠ 且单独修它**没有可观测效果**（见「结果二」）。

## 结果二：调度面 —— 15 个 `.bat`，**只有 4 个看 `errorlevel`**

看：`auto_run.bat` · `backup_task.bat` · `mairui_task.bat` · `watchdog.bat`
⛔ 不看（11 个）：`archive_logs.bat` · `backfill_task.bat` · `concept_board_daily.bat` ·
**`evening_collect.bat`** · `finagent.bat` · `fund_holdings_collect.bat` · `ic_eval_weekly.bat` ·
`replay_task.bat` · `run_backfill_10yr.bat` · `web_server.bat` · `weekend_task.bat`

⇒ ⭐ **修「失败返回 0」而不修 `.bat`，等于没修** —— 退出码没人看，`LastTaskResult` 只反映最后一条命令。
⇒ **`N12` 的第 2 层与第 3 层必须同修**（这一条是量出来的，不在账本原修法清单里）。

## 可复跑

```bash
python -X utf8 -c "见本文件判据面描述；或复用 logs/tmp_handoff 下的同名脚本"
```

⚠ 本文件里的**每个数都来自上面那条方法的一次运行**；⛔ 它们是**快照**，不是当前值 ⇒ 引用前重跑。
