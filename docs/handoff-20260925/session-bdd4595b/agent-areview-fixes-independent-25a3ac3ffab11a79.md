# 分片报告：review-fixes-independent

> 队：session-bdd4595b
> 描述：Independent review of my fixes
> 分身文件：`agent-areview-fixes-independent-25a3ac3ffab11a79.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

独立复核完成，报告已发给 team-lead。

## 判定摘要

| 宣称 | 判定 | 关键证据 |
|---|---|---|
| 1. `.bat` 只改该改的 | **成立** | 剥 REM 后可执行行 29→28，净删 1 行且正是 qfq 行；新增 22 行全是注释；月初/周五/IS_TRADE/`cd /d`/errorlevel/`t3_daily`/12 处重定向全在 |
| 2. 纯 ASCII | **成立** | 4374 字节，>0x7F 者 0 个，`decode('ascii')` 通过 |
| 3. 两条 INSERT 常量绑定 | **成立** | AST 实测 11:11 与 11:11；真 DDL + 真调 `_record_failed` 落库 `rejected@res:schema`，列序未串 |
| 4. 444 passed | **成立** | `444 passed in 31.27s`，collect-only 亦 444 |

## ★ 新枚举值的穷举结论

**代码侧安全** —— 13 个消费方全部无静默默认分支。最关键的一条：`migrate_357_bridge.py:176-185` 的三分 UPDATE 用的是**精确** `WHERE status='rejected'`，新值**不会被误改**；DDL **无 CHECK** 约束。

**文档侧已 stale** —— `grep -rn "res:schema" --include=*.md` 无输出。`.claude/skills/factor-researcher.md:66-67` 和 `docs/factor-357-migration-plan.md:36-49` 的闭集枚举都缺这个新值，而且两份文档里「只有 A1 与 A4 会产生 rejected」这句**现在已经为假**。他只改了写入侧，没回写引用该枚举的文档。

## 四个新发现

- **同一语义两个标签**：写入侧 `@res:schema` vs 迁移侧 `@legacy`（他自己在测试里钉死了 `@legacy`）。迁移脚本本来就有能力用 `LIKE '%schema%'` 统一。
- **回归守卫是窄的**：正则回打 HEAD buggy 版命中 2 处（有效），但打「换行元组字面量」返回 NONE —— 守卫的是形状不是类别。
- **`_REJECT_SOURCES` 是死代码**：全项目只有定义和注释，`migrate_357_bridge.py` 根本不 import 它，所以「写入侧与迁移侧共用这一张表」的注释不实。
- **`_screening` 无行为测试**：其测试只是「常量字符串出现在理由串前 400 字符内」的邻近断言，元组元数错位照样通过。

## 验证强度不足（明说）

`_screening` 的 INSERT **从未真正执行过** —— 我只做到 AST 静态核对；`run()` 端到端未跑（需 LLM + 回测器 + 写生产库，只读红线内不跑）。另外「`--days` 默认 750 故不损失覆盖」这个推理，前提为真但把**深度当成了频率**——scheduler 那条受 20min 停滞 kill + 4h 超时 + post_market 无上界闸门约束，删行本身的理由（双写抢 WAL 锁）独立成立，措辞不成立。

证据文件：`C:/Users/<USER>\finagent\docs\evidence-20260919-review.md`。未改动任何生产代码。
