# 分片报告：gh-1

> 队：session-36378bd5
> 描述：Ghost census: A-block part 1
> 分身文件：`agent-agh-1-9df76589772dafbb.jsonl`
> 来源：该 transcript 的最后一条 assistant 文本（未改动一字）

---

报告已通过 SendMessage 送达，同时全文如下。

## ① 枚举总数 + 实判数

我自跑 `scripts/backlog_status.py` → `parse()`，节标题逐字 `🚧 活动挂起项`：
- 该节全部条目 **83**，未收口 **58**（与你说的 ~58 一致 ✅）
- 按 A 编号数值取最小的 29 条 → 实判 **29/29，无缺口**

⚠ **你的前提错一处**：**`A1` 在节内但 `done=True`（已收口）**。最小未收口编号是 **A3**。

分片 = `A3 A7 A8 A9 A10 A11 A13 A16 A18 A19 A20 A21 A24 A26 A27 A28 A29 A31 A34 A35 A36 A37 A38 A39 A40 A41 A42 A43 A44`

读时刻：`git rev-parse --short HEAD` = **`848d92f`**（分支 `nightly/20260922-fixes`）

## ② 分类表

| id | 类 | 证据 | 一句话 |
|---|---|---|---|
| **A3** | (b) | `docs/decisions-pending-20260919.md:36`「A3 `#103` 接线（**始终未授权**）」；`grep -rl finance_pit --include=*.py` = 0 | 表未建，等用户点头，**不是幽灵** |
| **A7** | (c)+(d) | #75=`ad64f9a` · #74=`9920292` · #76=`55561b6` 全是 HEAD 祖先；**#72 未接线**：`scripts/watchdog_ctl.py` 存在（`beca847` 09-20）但 `grep -rln watchdog_ctl --include=*.bat` = **0** | `#74/#75/#76` 已修；只剩 #72 纯接线缺口——**状态格这次是准的** |
| **A8** | (c) 部分，格过期 | `backup_data.py:92` 逐字「⚠ #129（**2026-09-19 修**，审计发现）」· `42d671f` 修 #130 · `fe47db3` 修 #128。**#132 未修**：`cleanup_old()` `backup_data.py:143-150` 无 FAILED 守卫，`:161/:167` 无条件调用 | 格写「🚧 已授权未做」，实际 ≥3/6 已办 |
| **A9** | (b) | `docs/decision-5a-reject-tagging.md`（177 行，「待用户裁决」） | 决策页齐备，真等用户 |
| **A10** | (b) | `docs/decision-row-of-survived.md`（140 行）+ 09-24 引用订正块 | 同上；推荐 (B) 响亮失败 |
| **A11** | (c) 部分+(d) | 它等的执行**已完成**：`logs/valuation_sse_backfill.log` 末条「完成: **386610 行**/失败 938/跳过 5925（共 8079 只）**[EXIT] code=0 2026/09/24 12:34**」。**本体未动**：`src/agent/factor_library.py:30` `"valuation_baostock": "2025-08-01"` 仍写「仍只 1 年, value 已证伪」 | 回补跑完了，**AVAILABLE_SINCE 的错前提没改** |
| **A13** | (b)/(d) | 订正**已落进活格**（`backlog:184`）；`tests/test_dsr_trial_count.py` 在；`v_bm_ttm` 等 4 个确实不在 `factor_library.py` | 副作用顾虑已作废，只剩「补不补」；page 确实待建 |
| **A16** | **(c) 已修（幽灵）** | 格首词 `🚧 部分完成 13:3x`，**格尾自写**「✅✅ 21:0x 主症状【已修】」。`judge_outcome` `src/agent/scheduler.py:185` · `("empty", "...跑了但 0 产出...")` `:222-223` · `empty_today` `:959` · `unwired` `:753`；`tests/test_a16_zero_output_not_ok.py`（35KB/20+ 测试） | 主症状已修，首标记没改 |
| **A18** | (b) | `decision-sheet` D6（推荐 (c)→(a)）；`FinAgent_0800_restart_daily` 09-24 08:00 Result 0（`docs/plan-20260924-sleep-round.md:154`） | 第二窗口加不加，真等用户 |
| **A19** | **(c) 已修（最干净幽灵）** | `D:/opensource-agent-lessons` → `git tag -l` = v1.0.0…**v1.3.5**；HEAD `b2aa424`「guidelines **1.3.5**」；`d0cdda3` 就是 v1.3.1 那条提交 | 格写「未推、未打 tag」，**格内自己都写着「本条可关」** |
| **A20** | (b) | `decision-sheet` D3「按换形状改」；`MAX_FIRES_PER_SESSION = 3` `scripts/defect_claim_gate.py:478` 仍是计次数 | 待用户；治根=换判据形状 |
| **A21** | (d) | `docs/external-research-20260923.md:322-325` 逐字「这六条条件，逐条对本项目是否满足 —— ⚠ **我【没有核】**」 | 真待办，理由已写明 |
| **A24** | (b) | `decision-sheet` D3「A24 选**不加**」；`/d/opensource-agent-lessons/install/core.py:1111` 仍只查 tag | 待用户确认 |
| **A26** | (b) | `AI_SELECT_ENABLED = False` `src/agent/orchestrator.py:64`；sheet D2 大段分析 | 交易路径，须用户点名 |
| **A27** | (c) 部分+(d) 本体 | `_freeze_mention` `scripts/defect_claim_gate.py:411`（用 `:459`，测试 `:173`）；格内自写「已修（只修了一处…）⇒ A27 本体保持待办」 | **自述准确**，不是幽灵 |
| **A28** | (d) | `run_backfill_10yr.bat` 在（24 行/5 步，LOG 指 `backfill_10yr.log`）；**该 log 不存在** | 确认从未跑过 |
| **A29** | (c) 部分 | 写者已修：`today_iso` `src/data/universe.py:222`，用于 `:273/:287`；回归锁 `tests/test_universe_date_affinity.py` | 格准确；⚠ **引的证据路径已死** |
| **A31** | (b)/(d) | 权威源 `gen_memory_index.py --check` → 「393 个 / 点名 211 / **未点名 182**」；sheet D4「维持不塞回」 | 仍真（181→182，在长） |
| **A34** | (d) | 白名单正则**仍在** `scripts/check_pending.py:658`；⚠ 格内引的 `:645` **已漂到 :658（+13）** | 真待办 |
| **A35** | (b) | sheet D5「逐条读后再挂」；K8/K9/K11 仍只在 `docs/knowledge-gf-quant-sources.md:114/115/117` | 待用户 |
| **A36** | (b) | sheet D5「**只挂 #11**」 | 待用户 |
| **A37** | (d) | `docs/ai-agent-structure-review-20260923.md:130-139` 逐条列缺项；`evals/` 在但无常规量测流程 | 真待办 |
| **A38** | **(b) 已被 A52 覆盖** | sheet D2 把 A26·A38·A60 归一组；**A52 格内逐字**「✅✅ 2026-09-23 21:0x **用户裁决**：改判为『LLM 出因子表达式』+ 保留共同选股」 | **裁决已发生，落在 A52 格内** |
| **A39** | (b) | sheet D3「选 **(i) 比对器**」；`doc_consistency_check.py` 在但不是这个 | 待用户 |
| **A40** | (b) | sheet D9「(a) 给裁决加注」 | 待用户 |
| **A41** | **(b) 有意暂缓** | `scripts/_scan_nature_claims.py` 是报告工具；格内明写「只做报告工具，⛔ **不接 Stop 钩子**」+ 量过的精度（TP≈25%，对照 11 行非空） | 真·有意不做，有量化理由 |
| **A42** | (b) | sheet D4「先只做 ①②，**③ 待名单**」（1+2+17=20≠19，名单不存在） | 待用户 |
| **A43** | (b) | sheet D8；`master..HEAD` = **180**（格写 169 ⇒ 已漂）；`HEAD..master` = **0** | 待用户定分支约定 |
| **A44** | (d) | `grep -rln "next_id\|铸造"` → 只命中 `docs/backlog*`，`src/`+`scripts/` **0 处** | 真待办；引的 `_digest/e2aba827.md` 已移出仓 |

## ③ 「看着是待办、其实早有结论」

1. **A19 —— 最干净的一条。** v1.3.1 早已推（现到 **v1.3.5**）。**机制**：卡住不是忘了勾，而是**它引的 commit `d0cdda3` 根本不在 finagent 仓里** —— 那是 `D:/opensource-agent-lessons` 这个**独立 git 仓**的提交。在 finagent 里跑 `git log -S` 永远查无此提交 ⇒ **「引用跨仓库对象、却用本仓通路复核」造成的假钉**。
2. **A16 —— 格首词与格尾互相矛盾。** 首词 `🚧 部分完成 13:3x`，同格尾部 `✅✅ 21:0x 主症状已修`。
3. **A8 —— ≥3/6 已修，格写「已授权未做」。** `backup_data.py:92` 注释**自己写着「#129（2026-09-19 修）」**，而格还停在 09-19 之前。
4. **A29 —— 修完了，但引的证据路径死了。** 我一度判「证据文件缺失」，**错了**：`docs/_digest/` 整个目录已被刻意移出仓。按格内路径去核的人都会得「证据不存在」。
5. **A38 —— 裁决落在邻居格里。** 只读 A38 那一行永远看不到已裁决。
6. **A7 —— 格是准的，危险在读者一侧。** 「#74/#75/#76 早已做完」写在**格内正文**而非首标记 ⇒ 扫表的人看到 `🚧` 就会去重做。

## ④ 关键命令

```
python -X utf8 -c "...backlog_status.parse()"     # 83 总 / 58 未收口 / 取最小 29
git rev-parse --short HEAD                        # 848d92f
git merge-base --is-ancestor <c> HEAD             # 4 条 A7 提交逐条
cd /d/opensource-agent-lessons && git tag -l      # v1.0.0..v1.3.5 ⇒ A19
grep -rln "watchdog_ctl" --include=*.bat .        # 0 命中 ⇒ #72 未接线（②find watchdog*.bat → 仅根目录一个）
grep -rln "next_id|铸造" .                        # 仅 docs/backlog* ⇒ A44
grep -c "DSR_N_TRIALS=44 已同步" docs/backlog-master-20260917.md  # 1 ⇒ A13 订正已落盘
python -X utf8 scripts/gen_memory_index.py --check # 393/211/未点名 182 ⇒ A31（权威源）
ls -la docs/_digest/                               # 不存在；~/.claude/.../digest-20260923/ ⇒ 18 文件
git rev-list --count master..HEAD / HEAD..master   # 180 / 0 ⇒ A43
tail -5 logs/valuation_sse_backfill.log            # 386610 行 / EXIT 0 09-24 12:34 ⇒ A11
```

**方法自我纠正**：我起初用「文件名是否为 MEMORY.md 子串」数 A31 孤儿，得 395/77/318；权威脚本给 393/211/182。**我的尺子是错的**（子串匹配 ≠ 索引点名）—— 已改用 `gen_memory_index.py --check`，报告只写 182。

## ⑤ 未核清单

- **A8 的 #131/#133/#134**：只实证 #129/#130 已修、#132 **未修**、#134 部分（manifest 已 `encoding="utf-8"`，key 仍是中文 `desc`）。**#131/#133 未逐条核**。
- **A11 的验收**：确认回补跑完，**但没查有无人事后做过验收**。
- **A37**：`docs/ai-agent-structure-review-20260923.md:137` 提「缺 `llm_call_log` 账户字面量（`orchestrator.py:501`）」—— 该行未核。
- **A41 的「复验日」覆盖面**、**A42 的 19 条名单**：未读。
- **A13/A24/A35/A36/A39/A40/A42/A43/A18/A20/A26 的 (b) 判定**依据 `docs/decision-sheet-20260924.md`（你自陈「本页只读产出，不改任何东西」）⇒ 是**推荐**不是裁决；我按「有意暂缓、等用户」归 (b)，**若你把 (b) 定义为「用户已说不做」，这些应改判 (d)**。

## ⑥ 我认为你的前提/方法有错的地方

1. **`A1` 不是未收口项**（`done=True`），分片应从 **A3** 起。
2. **`docs/_digest/` 已经不存在了** —— 2026-09-23/24 被刻意搬出仓库到 `C:/Users/<USER>\.claude\projects\C--Users-<USER>\digest-20260923\`（18 个文件，因含会话原文照录；`backlog:29` 的「目录变动」块逐字记载）。**后果**：账本里**每一条** `docs/_digest/xxx.md` 引用现在都是死路径（至少 A29/A44/A52/A53/A60/A61）。这会**系统性伪造出「证据缺失」的假象**，值得单独挂一条。
3. **(b) 的介质不止 `docs/`。** 你要求「(b) 必须去翻 docs/，⛔ 代码注释里没有这个信息」—— **本仓不成立**：`backup_data.py:92`、`src/agent/orchestrator.py:64`（kill-switch 理由与前置）、`src/agent/scheduler.py:507`（「改前是两处各自 `_mark(ok)`」）都是**代码注释里的有意决策**；且 `decision-sheet` 自己把「读代码里的『修前/改前/原实现』注释」列为**幽灵的第二条发现通路**。只翻 docs/ 会漏掉这一类。
4. **⚠ 工作树是活的。** `git status --short` = **20+ 个已改未提交文件**（含 `src/agent/scheduler.py`、`src/agent/factor_library.py`、`scripts/backlog_status.py`），且本会话还有 `fix-a16`/`fix-ledger-cells`/`a29-listdate` 等 agent 在跑。⇒ **我给的每个「已修」都是某一时刻的快照，不证明此刻仍成立。**

**相关路径**：`C:/Users/<USER>\finagent\docs\backlog-master-20260917.md` · `C:/Users/<USER>\finagent\docs\decision-sheet-20260924.md` · `C:/Users/<USER>\finagent\scripts\gen_memory_index.py` · `C:/Users/<USER>\.claude\projects\C--Users-<USER>\digest-20260923\` · `D:\opensource-agent-lessons`
