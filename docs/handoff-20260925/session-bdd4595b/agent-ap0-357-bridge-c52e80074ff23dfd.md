# 分片报告：p0-357-bridge

> 队：session-bdd4595b
> 描述：P0-9 migrate_357 bridge blind UPDATE
> 分身文件：`agent-ap0-357-bridge-c52e80074ff23dfd.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

P0-9 复核完成，已回报 team-lead。

## 核心结论

**P0-9 已闭合，且已在生产库生效** —— 但任务书给的三个前提需要订正。

**盲 UPDATE 确实存在过**，可从 git 取回：`git show 19de3fe:scripts/migrate_357_bridge.py` → `:148` 单条 `UPDATE ... SET status='rejected@res:A1' WHERE status='rejected'`，无 metrics 条件；而 `:145` 注释称「metrics 非空可追溯」⇒ 自相矛盾坐实。当前工作区该语句已不存在，`scripts/migrate_357_bridge.py:174-196` 是三分映射。

**6 条 A1 数字未变**（`@00:51:27`），且我用四条独立线索交叉验证了「确属 A1 真身」，而不只靠「metrics 非空」这一个判据：`metrics.verdict.failed_gates` 6/6 全是 A1 闸名、含「作弊」者 0、created_at 全 08-29（早于 jsonl 09-12）。

**冲突澄清**：不是矛盾，是**漏回填**。修法在 `ad64f9a`（09-17 20:35:29）已提交、工作区干净；总账 `:407`「开·已降级」写于执行之前，`:826`/`:99` 才是真实状态。另找到硬证据证明脚本**已跑过生产并到不动点**：11 条 jsonl 的 `code_sha256` 全部在库、`rejected@gen:*` 11 行齐备、`status='rejected'` 归零。

**新发现（P0-9 之外）**：真正「再次上膛」的机制不是迁移脚本，而是写入侧 —— `factor_researcher.py:550` 和 `:598` 仍硬编码裸 `'rejected'`，`_resolve_rejected_status` 只被 CLI `--reject` 路径调用。当前 0 条裸值是「恰好没人再跑 `run()`」，不是机制保证。

## 两处自我纠错（都写进报告了）

1. 第一轮内存重放时我把对照行 id=5 强行重置为裸 `rejected`，多报了一条「`@gen:backtest` 被误标 A1」——那是我的重放错误，脚本的 `WHERE status='rejected'` 根本不匹配它。修正后 5/5。
2. 我**没有**端到端执行 `--report rejected`：它先调 `_init_db()`，那是写连接。报告里标为「静态等价 + 谓词实测」，不是运行实测。

## 红线遵守

全程 `mode=ro` + `query_only=1`；未写任何库（含 scratch）；未改生产代码（patch 仅 diff 草案）；git 只读；未执行 migration 脚本。唯一写入的文件是 `C:/Users/<USER>\finagent\docs\evidence-20260919-p09.md`。

**待你拍板**：(a) 回填总账 `:407`；(b) 写入侧裸 `rejected` 是否立新项（我倾向立）；(c) §6.3 patch 排期。任何 DB 写我都没动手。
