# 分片报告：factor-system

> 队：session-bdd4595b
> 描述：Assess factor system readiness
> 分身文件：`agent-afactor-system-19cf4525b0757213.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

补发尾部（从「墙 1」开始）：

---

## 必答

### 🧱「现在开始挖因子」会撞到的前三堵墙

**墙 1 —— 新因子的 verdict 只在日志里，库表全无（最致命）** ✅已核
`logs/researched_factors_20260920.log:4-29` 实测：**11 个新因子全部 FAIL，存活 0/11**（`:29` 原文「存活 0/11(PASS/NARROW)」）。但 `logs/` 之外**零记录**：`factor_hypotheses` 17 行、`MAX(created_at)=2026-09-12`（无新行）；`generated_factors/survived/` **空目录**；`generation_audit.jsonl` 11 行停在 09-12。
判据 —— `scripts/run_researched_factors.py` 头 docstring 自述「产出**只打印 verdict, 不落库不接线**」。
⇒ **现在读登记簿会以为有 11 个待测候选**，实际它们已测完全死。属记忆 `work-style-log-is-not-result` + `work-style-status-vs-body-desync` 的实例。
补充（⚠推断，基于已验证时间戳）：`idio_vol` 被 backlog §二十二称为「本项目**实测最强信号**（中性化 IC −0.0966 t=−9.95）」，但过 11 闸后 `test_t=0.636`、`net=−0.0029` → FAIL。IC 口径与闸门口径**不同源**，两者对不上这件事本身值得单独查。

**墙 2 —— `untested` 状态本身已经过期（承墙 1）** ✅已核
`factor_registry.py:299-301` 给这 11 个因子写的 note 原文是「**未测: 已入库但从未在当前口径下过闸**」。时间戳可拆：registry `MAX(updated_at)=2026-09-20T00:16:19`（seed 写入），日志 `2026-09-20 01:22` ⇒ **先登记为「未测」，1 小时后测完全 FAIL，但没有任何代码路径把 verdict 写回**。
判据 —— `record_verdict()`（`factor_registry.py:373`）**零生产调用方**（仅 CLI `:458` + `tests/test_factor_registry_verdict.py`）。

**墙 3 —— 闸门链上游有未修的口径错，会让新结论不可比** ✅已核
(a) `factor_backtester.py:606-609` 行业分类**无 PIT**（仍 `SELECT code, industry_sw_l1 FROM stocks` 当前快照，全库 0 张 industry 历史表）⇒ `sector_ret`/`sector_rel_ret` 的 DEAD 证据与中性化诊断建在真 look-ahead 上（`docs/factor-architecture-map.md:77-85` 判定其「优先级**高于** D1/D2/D3」）。
(b) `COVERAGE_SPARSE_MIN=0.05`（`:137`）**待裁未裁** ⇒ `NARROW`（窄而真）永远零对象，`VERDICT_TO_STATE` 映射是**空桥**。
(c) `scripts/backtest_factor_families.py:137` **HEAD 仍崩**（`fam['verdict']` 是 dict 被当标量格式化 → `TypeError`）⇒ 家族/组合轨结果 `json.dump` 写不出去，只留 `generated_factors/factor_families_run.log` 末尾一段 traceback（最后提交 `4686b76` 09-15 基线，未再动）。

### 「看起来准备好了、实际没接线」（`work-style-wired-but-never-seen`）✅已核

| 处 | 证据 |
|---|---|
| `factor_registry.record_verdict()` `factor_registry.py:373` | 有映射表 `VERDICT_TO_STATE:357-363`、有 CLI `:449-463`、有完整测试 — **零生产调用方** |
| `scripts/migrate_357_bridge.py` | 桥头注释写「使表成为唯一登记簿」— **零调用方**（仅注释 + `tests/test_rejected_status_enum.py:46` 读它源码文本）；`run_factor_generation.py:6` 仍声明「**不自动接线**」 |
| `factor_registry.states()/state()` | **无行为读者** — 唯一读是对账脚本 `check_summary_consistency.py:78`；唯一生产写者是 `factor_pnl_tracker.py:186`。模块自述 `:26-32` 已承认此点，实测复核成立 |
| `COVERAGE_SPARSE_MIN` | 代码自带告警路径（`:1011-1017`）写着「促人审重评」，**从未被重评**；决策页 `docs/decision-coverage-floor-20260919.md` 09-19 建好、状态「**待用户裁决**」 |

❌**未找到**：任何在运行时读 `factor_registry.state` 并据此改变行为的代码路径。

### 你认为开跑前必须补的 1 件事

**给 verdict 接一条落库路径**（最小改动，零件全现成）：让 `scripts/run_researched_factors.py` / `scripts/run_factor_generation.py` 在拿到 verdict 后调 `factor_registry.record_verdict()`。
判据（可机械核）：跑完后 `SELECT state,COUNT(*) FROM factor_registry GROUP BY state` 里 **`untested` 由 11 → 0**，且 `SELECT MAX(created_at) FROM factor_hypotheses` **> 跑批时刻**。做不到这条，「挖因子」每一步产出都只活在日志与被 ignore 的目录里（记忆 `work-style-finish-then-read-user` 同类错位）。

---

**先补 3 件事再跑** —— 判据：① 11 个已测因子的 FAIL verdict 落进库表（现只在 `logs/researched_factors_20260920.log`，`survived/` 空、表无新行）；② `record_verdict` 接线使登记簿 `untested` 归零（否则新候选同样只活在日志，重复同一失效模式）；③ 行业 PIT（#148，`factor_backtester.py:606-609`）修或明确标注 `sector_*` 结论不可比 —— 不修则任何涉行业分类的新结论都无法与既有 DEAD 证据同口径比较。**不做①就去挖，等于在一个「产出不落库」的管道里重复 11/11 FAIL 的已知结局。**
