# 分片报告：ls-audit

> 队：session-36378bd5
> 描述：Audit lessons for staleness and mechanization
> 分身文件：`agent-als-audit-503251aba2d597ea.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

报告已通过 SendMessage 全文送达 team-lead（msg_id `e4916f21`）。留一份要点与路径备查。

## 交付确认

**① 三类载体现算数字**

| 载体 | 数 | 证据 |
|---|---|---|
| `docs/lessons-taxonomy.md` | 13 类（0–12）；类型 1 = 73 条 work-style | `C:/Users/<USER>\finagent\docs\lessons-taxonomy.md:39,115,121,145,173,192,310,331,357,461,584,606,619` |
| `~/.claude/CLAUDE.md` 注入块 | 21 条编号 + `[teams]`，**v1.3.3** | `C:/Users/<USER>\.claude\CLAUDE.md` |
| `guidelines/*.md` | 23 中 + 23 英 = 46；仓库 **v1.3.5** | `D:\opensource-agent-lessons\guidelines\`、`install/core.py:47` |
| `work-style-*.md` | 73（全记忆 394，未点名 182） | 权威脚本 `scripts/gen_memory_index.py --check` |
| 会自动跑的闸门 | SessionStart 3 · Stop 1 · UserPromptSubmit 1 · pre-commit 1 · Win 计划任务 20 · claude cron 10 | `C:/Users/<USER>\.claude\settings.json:26-101` |
| 测试 | 115 文件 / 1262 用例 —— **无任何自动运行方** | 两库皆无 workflow；20 个计划任务无一跑 pytest |

**② 核心结论**：23 条准则里 **已落 5–6 条**（03/05/12/14/19）、**部分 5 条**、**答不出 10 条**、**载体缺失 2 条（22/23 从未进过注入块）**。

**头号发现**：`install/core.py status` 明报 `⚠ 与 guidelines 不一致，跑 sync`，但该命令恒 `return 0`（`install/core.py:660`）且无自动调用方；`selfcheck` 报「[OK] 全部通过」——它只比仓库内的 `.git/hooks`，**不比已装注入块**。即承载教训的机制自己没被机制覆盖。

**③ 待落机制清单**（P1–P6，每条含「什么输入下变红」）已全文发出，最高优先 P1 = 给 `selfcheck` 加 [8] 段比对已装块 vs `render_block()`，并把 `install/core.py status` 接进 SessionStart 或 cron `45d70a59`。P7 列出**不建议造机制**的 5 条（01/15/16/17/20，语义判断，硬造即恒真闸）。

关键文件：`C:/Users/<USER>\finagent\.githooks\pre-commit`、`C:/Users/<USER>\finagent\scripts\check_pending.py`、`C:/Users/<USER>\finagent\scripts\defect_claim_gate.py`、`C:/Users/<USER>\finagent\scripts\lessons_gate.py`、`D:\opensource-agent-lessons\install\core.py`。

两条自我披露：**「已落」= 接线层面已落，生效层面我没有实跑验证（未核）**；`settings.json:6` 的 `env` 段含明文凭据，本次只报键名 `ANTHROPIC_AUTH_TOKEN`，未打印值、未写入任何文件。
