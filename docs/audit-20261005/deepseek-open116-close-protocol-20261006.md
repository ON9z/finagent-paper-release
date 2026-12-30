# DeepSeek 咨询（未收口 116 条的收口协议）

- 时间：2026-10-06 02:12:06
- 模型：deepseek-flash
- 顾问回复 finish_reason=stop，5068 字符

---

## Q1 — J1 对，但你对「用户要什么」的描述要改一个字

对的部分：用户要计数器**动**，「设计使然」这个解释对他不成立——因为他本轮在同一段话里既说「全部授权」又说「⛔ 仍不解：权限/schema/批量关」，说明他**不接受用数字好看换真实**。

要改的部分：他要的不是「归零」，是「**可解释地下移到下界**」。所以目标函数写成：

```
open 单调下降  →  下界 L，其中 L = 权限/schema + 真等外部 + 真等日期 + 观察 + 说不清被裁决后的残留
且每一步下降都过 Q2 的闸
```

**优先级：都不是先做 L2。先做闸，然后让闸排序。** 理由是可测的：

- L2「便宜」是假象。4 次实伤的**动作全是翻格**，成本不在动作，在**判定**。L2 的真实单条成本 = 读格首 + 读判据全文 + `grep` 归属 + 复跑证据 ≈ 不比 L1 低。
- 按「剩余工作量 / 该条带来的 open 减数」排序（单条减数恒为 1 ⇒ 直接按工作量升序）。工作量的可测代理用 Q2 的 clause 失败点：
  - `A1 通过、A2/A3 失败` = 补绑定，**便宜** → 先做（这批里大多数是「早做完没翻格」）
  - `A1 失败` = 要创造证据，**贵** → 后做（这批里是「我方可动」的真活）
- 关键不在顺序，在于**顺序是闸排的、不是你排的**。你自己排就会复现 2026-09-27 那个「already_done 15 条只有 1 条真可闭」。闸排的可复跑、可被证伪。

---

## Q2 — close 准入器：`close_admit.py --id <ID>`（只读，单调 fail-closed）

```
python -X utf8 scripts/close_admit.py --id B123
exit 0 → ADMIT          exit 1 → REJECT:<clause>       exit 2 → ASK:<clause>
```

四条 clause 取**合取**，全 True 才 ADMIT：

| clause | 输入 | 比什么 | 何时必须 FALSE |
|---|---|---|---|
| **A1 证据存在且可复跑** | 条目正文里形如 `EVIDENCE: \`<cmd>\`` 的串 | 本进程**本次**执行 `<cmd>`，要求 `exit 0` | 无 `EVIDENCE:` 声明 ⇒ `ASK:EVIDENCE_MISSING`；有但 exit≠0 ⇒ `REJECT:EVIDENCE_FAIL` |
| **A2 证据绑定** | A1 的 stdout | stdout 里必须逐字出现 `KEY_NOUN`（见下）或本条目 id | 不出现 ⇒ `REJECT:EVIDENCE_UNBOUND` |
| **A3 残余为零** | 条目正文全文，扫 `待\|未\|TODO\|尚未\|还需要\|下次` | 每处命中要么落在 A2 stdout 的同一行上下文里，要么紧邻带 `resolved_by:<symbol>` 标注，且 `<symbol>` 在 A2 stdout 里出现 | 有未覆盖命中 ⇒ `REJECT:RESIDUE` |
| **A4 归属唯一** | `grep -n '<KEY_NOUN>' docs/backlog-master-20260917.md` | 命中其它条目且该条 `_state_of() == open` ⇒ 冲突 | 冲突 ⇒ `ASK:OWNERSHIP_CONFLICT`（禁自选边，见实伤④） |

定义：`KEY_NOUN` = 条目正文里**第一个反引号包起来的串**。没有反引号 ⇒ `ASK:NO_KEY_NOUN`。

三条不变式（写进脚本 docstring，且要能被 `git diff` 证）：

1. **默认拒绝**：任何异常、超时、解析不到字段 → `REJECT`，不 `ADMIT`。`except` 分支里**不许**有 `ADMIT`。
2. **只读**：进程不写任何文件。翻格永远另走 `_ledger_edit.py`，一条一条。
3. **不接受历史输出**：A1 必须本次执行。⛔ 粘贴的终端回显不算证据。

你原素材里的 `stale + update_cell ≠ 可闭` 在这个形状里自动成立：`action=update_cell` 会走到 A1，而 A1 要求的是**可执行命令**，不是策略字段 ⇒ `ASK:EVIDENCE_MISSING`。

---

## Q3 — 阻塞记录字段清单 + 垃圾桶判别

**字段（九项，缺一不可）：**

```
id            = B123
blocked_by    = person:xxx | date:2026-10-08 | artifact:<path> | permission:<scope> | external:<vendor>
who           = 谁解
due           = YYYY-MM-DD            ⛔ 无到期日 ⇒ 直接判垃圾桶
probe         = `cmd1` && `cmd2`       ⛔ 必须 AND 合取，≥2 条原子
unblock_action= 到期判据成立后要跑的下一条命令（含 _ledger_edit.py 调用）
on_fail       = new_defect | re_ask | escalate   ⛔ 不许写「无」「观察」
owner_ack     = user @ YYYY-MM-DD
noprogress    = 被复查几轮 probe 仍未动（整数，初始 0）
```

**垃圾桶判别（三条机械判据，命中 ≤1 即退回）：**

- **M1 `probe_now == FALSE`**：立刻跑 `probe`，必须返回假。⛔ 现在就是真 ⇒ 它不是阻塞记录，直接走 Q2 关。
- **M2 `blocked_by` 的值逐字出现在 `probe` 字符串里**。即 `date:2026-10-08` ⇒ probe 里必须出现 `2026-10-08` 或直接读交易日历。这条防的就是你说的「不想做伪装成等外部」——**你要是真等它，你必然在探针里写出它的名字**。写不出来 ⇒ 你不知道自己在等什么。
- **M3 `on_fail` 对应的动作非空且可执行**。`escalate` 必须带一个具体动作（`re_ask user`），`new_defect` 必须带 `_ledger_edit.py append` 的命令串。
- **附加冻结**：`noprogress ≥ 2` ⇒ 强制降级，禁止再挂一轮，走 (a) 关 或 (c) 立项。

合取（M1 ∧ M2 ∧ M3）全部成立才允许落成阻塞记录。你举的先例——`MAX(trade_date)=2026-10-08` **且** 10 个 symbol 全在——正好满足 M2（`2026-10-08` 逐字在内）和「AND 合取」两条，可以当模板。

---

## Q4 — 计数器：不改 `_state_of()`，只加一层**只读投影**

**不改。** `_state_of()` 的四值定义是裁决口径，一动就落进你最怕的那个指控里。用户没说「不许加报表」，说的是「不解 schema/权限/批量关」，加一个只读解析器不阻断任何流程 ⇒ 不是闸。

**最小形状：** 新增只读 `scripts/backlog_block_projection.py`，不碰 `backlog_status.py`：

```
输入：账本 + 每条的 blocked_by 字段（Q3 落地的那个字段，是账本内容）
输出：open=116 | 可动=38 | 等外部=N | 等日期=N | 权限schema=N | 观察=N | 未分类=N
```

用户下一轮看到的是 `open 116 → 78（可动 0）`，而不是 `116 → 116`。

**防「改尺子」指控的三条自证（必须同期落盘）：**

1. `git diff scripts/backlog_status.py` 为空；`git diff _state_of` 无 hunk。
2. 投影列是**账本纯函数**——同一账本重跑恒定，且脚本里**不含任何 id 白名单/硬编码**。证据形态：`git log -S'B123' -- scripts/backlog_block_projection.py` 无命中。
3. docstring 逐字写「本脚本不参与任何条目的 open/done 判定」。⛔ 但注释不算设计证据 ⇒ 真正的证据是第 1、2 条的 `git diff` 与重跑。

如果嫌新增文件本身会被读成「加闸」：退化方案是**只加打印行**到 `check_pending.py` 的输出末尾。但我不建议——输出格式一变，下游解析就碎。

---

## Q5 — 「全部授权」不覆盖「权限/schema」，你的取舍对

**决定性理由不是时序，是这句话就在同一轮里。** 用户一边写「全部授权」，一边把「⛔ 仍不解：权限/schema/批量关」列为约束。授权是**面**（对「未收口这件事」），禁令是**点**（对「要授权我动吗」这个问题的回答）。点 > 面。这条不靠推断，靠**他本轮没删掉那句话**。

**副作用取舍：接受 `L > 0`，但把这部分移出 open。** 具体形状：

- 权限/schema 条目**翻成 `not_todo`，不是 `done`**。语义是「已裁决不做」，不是「做完了」。`not_todo` 在四值里已经存在（22 条）。
- 前置动作：先 `grep _state_of scripts/backlog_status.py` 确认 `not_todo` 的**触发串**是什么（读首标记原则），别翻过去还是 open。
- 翻格一条一条走 `_ledger_edit.py update-cell`，每条带上：
  ```
  not_todo | owner_decision: 不解<具体 scope> @ YYYY-MM-DD | 逐字引用用户原话
  ```
- 这条能过你那条硬规矩吗？——**能**：「翻格之后这条还剩下什么？」= 「剩一条人类裁决，已记录，无我方义务」。这是完整回答，不是空。
- 而 `observe` 的 7 条（含已点名排除的 `#136`、`#210`）同理，翻 `not_todo`，`owner_decision: 观察项排除`。

这样 `open` 的下界是**真实的**：真等外部 + 真等日期。不是「说不清」撑着的。

---

## Q6 — 本轮完成声明（可当场验证）

```
本轮完成 ⟺
  (1)  python -X utf8 scripts/close_admit.py --all  的 ADMIT 集合，
       每一条都在 git diff docs/backlog-master-20260917.md 里对应一次翻格，
       且该格的 EVIDENCE 命令在本次 diff 的 commit message 里贴了本次复跑 stdout；
  (2)  python -X utf8 scripts/backlog_block_projection.py 输出
       「未分类 == 0」且「可动 == 0」；
  (3)  剩余 open 的每一条，都带 blocked_by + probe_now=FALSE + on_fail 非空
       （或 noprogress≥2 已被强制降级）。
```

⛔ 声明里**不出现的数是 `open == 0`**。

这三条是布尔合取，跑三条命令就能出 T/F，不依赖任何「我觉得」。
