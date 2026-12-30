# 分片报告：mairui-and-liveness

> 队：session-bdd4595b
> 描述：Wire mairui scheduling and add liveness sentinel
> 分身文件：`agent-amairui-and-liveness-3dce870be8d6b78c.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

Both items are done and self-verified.

## ① mairui 调度落地 — 结论：挂 scheduler（方案 A），但取胜理由要换

**判据（不是拍脑袋）**：设计文档 `docs/mairui-scheduling-plan.md:44` 反对 schtasks 的第三条理由「与重活协调 ❌ = #136 的根因」**不成立** —— `limitup_pool_mairui` 是**单写者表**（全仓唯一写入点 `src/data/market/limitup_pool_mairui.py:207`）。真正成立的判据是文档没写的：**500/天 是跨进程共享配额，而采集器原本没有 PID 锁** ⇒ 两个机制并存时一旦回补缺口就会并发拉同一批日期、**双倍烧配额**（429 后当日不可续）。⇒ 只挂一个机制。

**更正方案 A 一处**：`--days 3` 只覆盖 `2N` 自然日 ≈ 4 个交易日，补不了 348 天那种断层 ⇒ 改**默认模式**（扫 `index_daily` 全区间 + `done` 过滤，任意长度断层自愈），稳态同样 1 请求/交易日。

**反爬现状**：429 处理**已有且分类正确**；**配额计数原本完全不存在**（全文只有 docstring 提到 500）⇒ 新增配额账本 `logs/mairui_quota.json` + 30min 时间锁（刻意不用 `tasklist` 判活）。

## ② 长跑存活哨兵

枚举 **10 个长跑脚本** / `scripts/_*.log` = **24 个**（13:12）/ 全仓日志 114 个；哨兵登记 **8 个 job**。生产实跑命中 **0 个 STALLED —— 这是正确结果**（13:06 实测 `futures_minute.MAX(collected_at)=13:06:08`，PID 1428 在跑），有效性由注入式自证保证。

顺带核销了我自己的一个怀疑：`_sina_mf_progress` 停更 2.06h 看着像死在半路，核 `weekend_pipeline.log` = `STEP 0: backfill OK` ⇒ **它跑完了**。

## 自证（原始输出在文档 §1.6 / §2.5）

- mairui 守卫 **4/4 PASS**：新鲜锁拒跑 / 账本满 500 拒跑 / 无锁放行 / 陈旧锁必须自失效。
- 哨兵：好样本 rc=0；坏样本（复刻 09-17 死在 `6/79`）rc=1 点名 `futures_minute`；坏样本（每日 job 停更 + **旧**完成标记）rc=1 点名 `mairui_ztgc`；**把守卫改回坏版本 ⇒ 同一坏样本被漏报**。

**自证抓到我自己的 2 个真缺陷，都已修**：
1. `done` 短路一刀切 ⇒ 每日 job 被 09-17 的旧 `完成:` 洗白成 DONE = 假阴性，改成只对 `cal` 生效（`scripts/longrun_sentinel.py:232`）。
2. `mairui_task.bat` 首版 REM 里混进 **3 个非 ASCII 字节**（`test段` 的「段」）—— 正是该文件头部警告的 GBK 陷阱，已改纯 ASCII 复测 0 字节。

**门禁**：`pytest tests/ -q` = **509 passed / 0 failed**（基线 498 + 新增 11）；`doc_consistency_check` rc=0（跑的 `--fix`，diff 只有 3 个数字 29→30）；`check_pending --gate` rc=0；`longrun_sentinel --strict` rc=0。

## 需你/用户做的外部动作（我没执行）

1. **重启 `web_server`** —— 否则 `mairui_ztgc` 不生效。⚠ 15:05-16:00 无干净窗口，建议盘前/非交易日。已记入总账 **A14**。
2. **创建计划任务** —— 仅当 `/api/health` 的 `events_status.mairui_ztgc` **连续 ≥2 交易日** failed/skipped 才用（`register_mairui_task.ps1`，勿与 scheduler 同挂）。
3. **补 14 个缺口交易日**（`2025-05-23 → 2025-06-12`，13:12 实测）—— 无需手动，首跑默认模式自动补（14 请求）。

关键文件：`C:/Users/<USER>\finagent\docs\evidence-20260919-mairui-liveness.md`、`C:/Users/<USER>\finagent\scripts\longrun_sentinel.py`、`C:/Users/<USER>\finagent\tests\test_longrun_sentinel.py`、`C:/Users/<USER>\finagent\mairui_task.bat`、`C:/Users/<USER>\finagent\register_mairui_task.ps1`
