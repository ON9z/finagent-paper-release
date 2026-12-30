# 分片报告：fix96-and-small

> 队：session-bdd4595b
> 描述：Fix 96 table read and remaining small items
> 分身文件：`agent-afix96-and-small-d0ac7b5502b2f875.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

已按 team-lead 收窄后的 ④ 重做，并闭合了 pytest 对账。证据档 `C:/Users/<USER>\finagent\docs\evidence-20260919-fix96-small.md` 已同步更新。

## ④ 重答（grep 优先，不凭印象）

先更正数字：计数**既不是 29 也不是 30** —— 13:50 实测 **30**（13:14 别路 agent 建的 `done-marker-only-for-terminal-jobs`），建 1 条后 **31**。

**5 个候选教训，4 个已被覆盖**（逐条附 grep 命中）：

| 候选 | 覆盖它的记忆 |
|---|---|
| `or 0` 把未知伪装成数值 | `finagent-backlog-master` **病根 #2** —— 逐字有它，连 `turnover=0.0` 都在列 |
| 「列 100% NULL ⇒ 条件**恒 False** ⇒ 静默返回空」 | `finagent-audit-history:26-31` 有 **3 个同型实例**；#96 本身也在 D1′ |
| 「子项>父项 / 处理量被静默截断」 | `work-style-coverage-by-count` + `work-style-silent-drop-confident-total` |
| 「对照组自身有缺陷 ⇒ 把对的一方报成错的」 | `finagent-memory-auditor-false-positive` |
| **「状态符号一符两义」** | **grep 全空** ⇒ 未被覆盖 |

**建了 1 条**：`work-style-status-glyph-one-meaning.md` —— `✅ **已授权**` 被 `backlog_status._is_done` 与 `check_pending` **两个消费者同时读成「已完成」**，两个脚本都没 bug，错在一个符号两个语义。判据可执行：状态列符号只表完成度 · 先问「有没有别的程序会 grep 这个符号」· 发现过载后**动生产者文案，不动消费者语义表** · 改完跑所有消费脚本报前后计数 · SessionStart 闸实测退出码。

与最近的 `done-marker-only-for-terminal-jobs` **已判不同并写进条目**：那条是**漏报**（旧完成标记洗白「今天没跑」），这条是**误报**（非完成被读成完成），对象/方向/判据都不同。

**连带**：`ls | wc -l` → 31 · `doc_consistency_check.py --fix` 回填 3 处（:16/:115/:629）→ 复扫**剩余 0** · 「（当时）」风险实测**不存在**（该文件 grep 计数 0，全文唯一「当时」在 line 523 且非被改行），仍做了改前/改后 md5 比对一致 · 复跑 pytest **518 passed**（13:58:21）。

## pytest 对账闭合

**509**（= 早期 498 + mairui-and-liveness 的 11）+ 我 **9** = **518**；`doc_consistency_check` 独立报的用例数也是 518 ⇒ 三方一致（此前我标"无法对账"的那处缺口已补上）。

## 你提醒的「别碰」三处

零改动 —— `src/agent/scheduler.py`、`src/web_server.py` 从未打开；`scripts/check_pending.py` 只**读**过（为确认 `--gate` 退出码仍为 0），未改一个字符。

其余四项与红线不变；⑤ 仍停在 **dry-run、0 行写入**（正文"先 dry-run 不直接写"优先于标题"已授权"，等你拍板）。
