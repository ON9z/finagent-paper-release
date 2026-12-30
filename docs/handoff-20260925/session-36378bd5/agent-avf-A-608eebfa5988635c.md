# 分片报告：vf-A

> 队：session-36378bd5
> 描述：Verify ghost batch A
> 分身文件：`agent-avf-A-608eebfa5988635c.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

报告已全文发回 team-lead。核心结论：

**可关 6 条** — `78`（`86ee1b2`，含专门的守卫测试 `test_health_daemon_frozen_guard.py`）、`80`（`3f1a328`，附两条残余）、`81`（`3f1a328`+`fbfe5a1`）、`83`（`fbfe5a1`）、`96`（`eb7a4d2`，闭合依据是 team-lead 裁决「不是缺陷」）、`97`（代码+回补）、`104`（`f1ea685`）。

**不可关 3 条**（即 lead 前提的反例）：

- **`85`（半修）** — `d33c18e` 只把 `_record_trade_memory` 与 `take_snapshot` 两行**交换了位置**（diff 逐字可验），`trades_today += proc_result["filled"]` 仍在 `take_snapshot` **之后**（`trading_daemon.py:1837` → `:1839`），且 for 体仍只由循环外 `except`（`:1851`）兜 ⇒ 条目点名的第二个后果只被**间接**消除（触发因 #84 被移除），结构上未修。无次序回归测试；全仓无提交点名 `#85`。
- **`98`（半修）** — 口径标记 `df.attrs["adjust"]`（`sina_client.py:1539/:1550`）**只有 2 处赋值、0 处读取**（我重算 N11 的断言，成立）；且「原始表」那第三处**无任何落库标记**（`models.py`、`pipeline.py` 全文均无 `adjust`，两条通路互证）⇒ 经 qfq 兜底写进 `stock_daily` 的历史行事后无法分类。
- **`105`** — 原始缺陷（`docs/backlog-master-20260917.md:2077` 逐字「单位哨兵只查 600519 + 5 只 canary，且单 `target_date` ⇒ 历史污染不可见」）**原样还在**：`pipeline.py:726 _CANARY_CODES` 仍 5 只、`:728 _check_zzshare_crosscheck(target_date)` 仍单日。`f1ea685` 把 `--full-history` 加在**另一个脚本**，其 `FULL_HISTORY_INV` 5 条全是零/负值类不变式，按构造**抓不到 ×100 量纲膨胀**（`volume>0` 且 amount 同步 ×100 ⇒ `high≥low`、`amount≠0` 全成立）——而 #229 正是 ×100。

另外三点方法纠正已一并报上：`git log -S/-G` 只能证明「提交点名了该号」，**不能**证明「提交修的是同一件事」（`85` 是靠读 `git show` 的 hunk 才看出来的）；`#124`~`#127` 在 `:2460` 有**第二套定义**（编号撞车是真的、跨节）；「合计：123 项」与实测 129 行不符。

合规：只用 `git status/log/show/merge-base`+`grep/awk/sed/Read`；未跑 pytest、未连生产库、未改仓库文件（已在 `/tmp` 写了两个临时文本，仓库外，已声明）。
