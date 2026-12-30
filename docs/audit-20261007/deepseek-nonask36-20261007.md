# DeepSeek 咨询（2026-10-07 第二支）：用户新句「需要我的我先全部单独点名」算不算点名 + 105 条推进序

> ⚠ 提问**不含**账本正文全文、⛔ 不含凭据、⛔ 不含用户数据；只含 **id + 一句话引文 + 计数**。
> ⚠ 与同日第一支 `deepseek-slice-nod-scope-20261007.md`（「按片点头」的授权单位）互补 ——
> 本份问**新加那一句**，以及 **47 条非「等你」** 的推进序与 probe 判据形状。

## 我的提问（全文）

> # 第八次咨询：用户新加了一句「需要我的我先全部单独点名」——这句算不算点名？105 条未收口的最优推进序？
> 
> ## 背景（一句话）
> 
> 中长期自主项目（A 股量化，单会话 + 单一人类授权者）。总账 575 项 / **未收口 105**。
> 我上一轮证明：「按片我全部点头」**解锁不了**任何执行动作（条目自己的格内就写着「闭不了 / 归用户裁」）。
> 本轮用户**在原话前面加了一句新的**，我要判它是否改变授权面。
> 
> ## 事实（全部一手 / 逐字 / 已自核）
> 
> ### F1. 用户的 live 原话（2026-10-07，逐字，⚠ 本轮新增的只有开头那一句 + 结尾）
> 
> > 「需要我的我先全部单独点名：请你先分析思考（然后利用任何手段包括但不限于网络、文献、开源社区、
> > 安装插件）详细内容通过deepseek顾问，最终结合你的深度思考，决策最优最推荐后执行到底。
> > （我全部授权并点头），把未收口中（除了观察项目、等日期等等）全部推完并收口，
> > 不要浪费时间停不下来，还有未收口的，请你继续推」
> 
> ⚠ 上一轮的同款原话，开头**没有**「需要我的我先全部单独点名」这句。
> 
> ### F2. 本仓**自己**的授权判据（逐字，来自项目规则文件）
> 
> > 「『用户说了』也不够 —— 还要【点名了那个动作】；
> > `blanket`『全部点头 / 按你推荐』覆盖不了【未逐项列过的动作】」
> 
> ### F3. 未收口 105 的**桶**（权威：`scripts/backlog_open_composition.py`）
> 
> | 桶 | 条数 | 桶是怎么算的（逐字） |
> |---|---|---|
> | 等你 | 58 | `ASK` 正则命中**整格** |
> | 等条件 | 37 | 否则 `COND` 命中整格 |
> | 说不清 | 10 | 都不命中 |
> 
> ⚠⚠ **该脚本自己的 docstring 逐字写着**：
> > 「⚠ 输出是【候选集】，⛔ **不是义务计数**：`blob` = 整格（状态格是 append 累积的），
> > 所以「一格里提到了『待裁』」**不等于**「这一条就是在等人裁」。
> > 判据粒度粗于事实粒度 ⇒ 只能输出候选（准则 29）。」
> 
> ### F4. 我对 47 条**非「等你」**做的成本分类（⚠ 只用格内逐字，不看桶名）
> 
> | 类 | 条数 | 依据（格内逐字正则） |
> |---|---|---|
> | 等日期 | 3 | `到期核查（2027-03-31）` / `466 交易日，≈2028-08` |
> | 观察 | 8 | `观察` / `持续跟踪` / `长期无值` |
> | 自陈不闭 | 9 | `保留，不关闭` / `⛔ 不 close` / `按设计保留` |
> | 引用 stale 审计 | 17 | `audit-staleness-20260925/AUDIT-S*.json#NN` + 「本格与实测不符 … 保留原文与既有指针」 |
> | 以上都不沾 | 28 | — |
> 
> （用户排除的正是前两类 ⇒ 可推进面 ≈ 47 − 11 ≈ **36**，其中 17 条是 stale 对账。）
> 
> ### F5. 唯一的关门器 `scripts/close_admit.py` 的契约（逐字）
> 
> 四条**合取**，全 True 才 ADMIT（退出码 0 = ADMIT / 1 = REJECT / 2 = ASK）：
> 
> - **A0 归属唯一** —— id 只解析到**一个**仍然 open 的行
> - **A1 证据可复跑** —— 必须给 `--probe`，且**本进程本次**跑出 `exit 0`（⛔ 不接受粘贴的终端回显 / 历史输出）
> - **A2 证据绑定** —— probe 的 `stdout+stderr` 里必须出现**本条目 id**
> - **A3 残余为零** —— 拟写入的 close 文本里不得含【指向未来的残余谓词】（`仍需/还需要/待办/待做/下一步/下次/TODO/尚未完成/须再/还要/未做完/未完成`）
> 
> ⚠ 该脚本自己记着**四次一手实伤**，全是「翻格翻出来的」：
> ① 分诊 `already_done` 15 条 → 格首复核后**只有 1 条真可闭**；
> ② 抽 6 条「像已修」→ **0 条能关**；
> ③ `verdict=stale` + `action=update_cell` 被读成「可闭」（字面其实是「**去改这一格**」）；
> ④ 两格对**同一条义务**的归属相反且从未对账。
> 
> ### F6. 我上一轮的实测（已落盘，可在仓库复跑）
> 
> 用「整格自阻断语」扫 58 条「等你」：**56/58 命中**（扣 2 处「引文假阳性」后 **54/58**）。
> 两个原判「可执行」的桶**都塌**（A: 1→0；B: 16→≈0）。
> 
> ### F7. 硬约束（⛔ 不可越，越了就是事故）
> 
> - ⛔ 写生产库 / 改 schema / 改权限 / 动机制冻结面 / 动 `slices.json` ⇒ **归人点名**
> - ⛔ 不批量关（用户逐字：「⛔ 不批量关，一条一条」）；⛔ 无 `--all`
> - ⛔ 翻格只能走 `scripts/_ledger_edit.py`，一条一条
> - ⛔ 一个同侪 agent / 顾问的意见**不构成**授权（只有人类逐字点名才算）
> 
> ## 我的三个问题（请各给**判据**，⛔ 不要只给结论）
> 
> **Q1.** F1 里用户新加的那一句「**需要我的我先全部单独点名**」——
> 按 F2 的判据，它**算不算**对任何动作的「点名」？
> ⚠ 我读它 = 「等他裁的那些**他自己**去点名；你（助手）去把**不需要他的**推完」。
> ⇒ 若你同意，**可推进面就完全等于 F4 的第 3–5 行**（≈36 条）。若你不同意，请说你按什么读法。
> 
> **Q2.** 在 F5 的四条合取下，**F4 里哪一类最先推**？我的偏好是「引用 stale 审计那 17 条」
> （因为本仓有过先例：77 条 stale 里最后只剩 2 条是真待办），
> ⚠ 但我担心它是**假线索** —— 那些格已经写着「保留原文与既有指针」，可能**早就对完账了**。
> ⭐ 请给一条**能当场判「这 17 条里还有几条真待办」的判据**（形状：一个可复跑的命令或一条可判的谓词）。
> 
> **Q3.** F5 的 **A2**（probe 输出必须含条目 id）逼着 probe 得是**我现写的**一段代码，
> 而那段代码的「断言什么」**恰恰就是这一条的判据本身**。
> ⚠ 这像是一种**自证陷阱**：断言写松 ⇒ 恒真；写紧 ⇒ 我又没在做真事。
> ⭐ 请给「一条 probe 写得出、且**不算自证**」的**判据形状**，并给一个**反例**（什么样的 probe 是自证）。
> 
> ## 请你回答的格式
> 
> - 每条给：**判断** + **判据（可复跑 / 可判）** + **你判断的前提若错了会怎么表现**
> - ⛔ 不要复述我的问题，⛔ 不要客套

### 结论（`content`）

### Q1

**判断**：不算点名。  
新句「需要我的我先全部单独点名」是用户对**自己后续动作**的声明：需要他的，他之后逐项点名。它没有点名任何仓库动作。

**判据**：按 F2，点名至少要是：人类逐字说出「动作谓词 + 对象/id」。  
新句里只有元动作「点名」和集合「需要我的」，没有出现「写生产库 / 改 schema / 改权限 / 动机制冻结面 / 动 `slices.json` / 批量关 / 关 `<id>`」中的任何一个。  
所以：需要用户的仍不能动；不需要用户的才进入本轮可推进候选。可推进候选≈F4 第 3–5 行，但「可推进」不等于「可收口」，还要过 `close_admit.py` 四条合取。

⚠ 另：F4 表 3+8+9+17+28=65≠47；按你后文 47−11=36，则第 5 行应是 10，不是 28。先修数，否则「36」会被表内错数污染。

**前提错了会怎么表现**：  
若把它当授权，症状是你会去碰 F7 动作，绕过唯一关门器，或直接写生产库/schema/slices。  
若用户本意是授权你处理「需要他的」，他后续必须补动作名；没有动作名，按 F2 仍不成立。

---

### Q2

**判断**：先推「引用 stale 审计」这 17 条，但只先做**只读复跑分诊**，不是直接关。它是不是假线索，跑一次就知道。

**判据**：  
对每条候选定义：

`真待办(id) = 格内能解析出 audit-staleness-20260925/AUDIT-S*.json#NN ∧ 该审计 entry 有原始 repro/rule/command ∧ 当前工作树重跑该 repro 仍得到原始 expected_fail ∧ A0 唯一 open 行。`

计数就是 `PENDING` 条数。`UNKNOWN_NO_REPRO` 不能算真待办，也不能算已修。

可复跑形状：

```bash
python scripts/backlog_open_composition.py --json > /tmp/open.json
python - <<'PY'
import json, re, subprocess, pathlib
pat = re.compile(r'audit-staleness-20260925/(AUDIT-S\d+\.json)#(\d+)')
for row in json.load(open('/tmp/open.json')):
    m = pat.search(row.get('cell',''))
    if not m:
        continue
    f, n = m.group(1), int(m.group(2))
    audit = json.loads((pathlib.Path('audit-staleness-20260925')/f).read_text())
    entries = audit if isinstance(audit, list) else audit.get('findings') or audit.get('entries') or audit.get('items')
    e = entries[n]
    cmd = e.get('repro') or e.get('probe') or e.get('command')
    expected = e.get('expected_exit', e.get('expected', 1))
    if not cmd:
        print(row['id'], 'UNKNOWN_NO_REPRO', f'{f}#{n}')
        continue
    r = subprocess.run(cmd, shell=True, text=True, capture_output=True, timeout=120)
    print(row['id'], 'PENDING' if r.returncode == expected else 'FIXED', f'{f}#{n}', r.returncode)
PY
```

若字段名不同，只换取 entry 的方式；判据不变：**不信格内「保留原文」，只信当前重跑是否仍命中原始审计失败。**

为什么先推它：这 17 条自带外部 oracle，A1/A2 最容易非自证。自陈不闭 9 条没有 probe，其他类没有现成 oracle，先推会掉进 Q3 的自证陷阱。

**前提错了会怎么表现**：  
若它们早已对完账，输出会大量 `FIXED`，`PENDING≈0`。  
若审计 entry 没有 repro，输出大量 `UNKNOWN_NO_REPRO`，说明它们不是真待办，而是不可判，必须转人裁或补审计，不能关。

---

### Q3

**判断**：A2 本身不自证。自证来自 probe 的**通过条件**。合格 probe 不是「我写一段代码断言它完成」，而是「我写一个适配器，把 id 送进一个独立 oracle，并透传 oracle 的退出码」。

**判据形状**：

```bash
ID=...
out=$(O --id "$ID" 2>&1); rc=$?
printf '%s\n%s\n' "$ID" "$out"
exit "$rc"
```

其中 `O` 必须满足：

1. 在本次 close 之前已存在，或来自版本受控检查器/审计 entry 的原始 repro；
2. 通过/失败由 `O` 的退出码决定，不由 probe 里的 `exit 0` 决定；
3. 可证伪：把被测对象回退到未完成态，`O` 必须变非 0；修好后才 0；
4. `printf ID` 只是满足 A2，不参与通过条件。

对 stale 17 条，`O` 就是审计 JSON 里那条 finding 的原始 repro。

**自证反例**：

```bash
ID=...
printf '%s\n' "$ID"
exit 0
```

这只满足 A2，不证明任何义务完成。  
同类变体：`grep "$ID" ledger.json`、断言格内已写「已收口」、读旧审计 JSON 的 `status=fixed`、新写 `check.py` 里写死 `pass=True`。

**前提错了会怎么表现**：  
若你接受自证 probe，症状是同类条目的 probe 恒过；把修复回退后 probe 仍过。  
若我判据过严而你又没有独立 oracle，症状是 `close_admit` 因 A1 卡住；那就不该关，应先补一个独立检查器或转人裁。

### 推理链（`reasoning_content`）

我们需要回答中文。需要按格式每条给判断+判据+前提错了表现。不能复述问题，不要客套。需要深入分析。我们需要基于给定事实。关键：用户新加「需要我的我先全部单独点名」。Q1 判断是否算点名。按 F2 判据：用户说了不够，还要点名那个动作；blanket覆盖不了未逐项列过动作。新句意思？ "需要我的我先全部单独点名" 语法有点歧义。用户说“需要我的我先全部单独点名”：可能是他要先全部单独点名（需要他批准的那些，他会单独点名）。也可能“需要我的（条目）我先全部单独点名”即他先对需要他的逐项点名？ 但这不是对助手动作的点名。它是元指令：对需要人类的先单独点名，助手推不需要的。按 F2，它不点名任何具体动作（写库/改schema/权限/机制冻结/slices等）。因此不算对任何动作的点名。它最多授权/指示助手把“不需要人类裁”的推完并收口。但 F2 要求点名动作，且未逐项列过动作不能由 blanket覆盖。这句没有列出动作。因此对于可推进面，如果动作本身在既有授权内且不需要人类点名（即不越 F7），则不需要新点名；对 F7 动作仍不授权。判断 Q1：不算点名；只是分流规则/分类授权：需要人的归他点名，不需要人的继续推。同意用户读法。可推进面=非等人类、非等条件？ 用户排除“观察项目、等日期等等”。但 F4有自陈不闭9、stale审计17、以上不沾28。自陈不闭按格内不关闭，若“按设计保留，不关闭”本身是已完成收口？ 未收口总账？ 如果格内写着保留不关闭，它是否已经收口？ 需要区分 close vs 收口。用户要“推完并收口”，不是必须 close。如果条目格内已经是“按设计保留，不关闭”，它可能已收口，不应强关。可推进面可能不等于36，而是可执行收口动作（更新状态/证据/关闭）? Need careful.

Q2: 在 close_admit 四条件下，F4哪类最先推？ Preference stale 17. Need judge whether 17真待办. Need give当场判据: command or predicate. Need use scripts? Could propose run close_admit? Need know repo unknown. But can formulate command that for each stale audit reference checks whether audit file exists, JSON contains id, status/staleness? Need maybe "stale审计" are references to files `audit-staleness-20260925/AUDIT-S*.json#NN`. Need determine if grid says "本格与实测不符 … 保留原文与既有指针". To decide真待办, need check if referenced audit is stale (older than current? and issue still present) or if already对账. A predicate: 对每条，解析格内 `audit-staleness-.../AUDIT-S*.json#NN` 指针；跑同一审计脚本（或读取审计 JSON 的 finding）并重新在**当前工作树**执行其 `probe/command`；若 finding 的谓词当前仍为 false/true? Need decide. Since stale audit likely from 2026-09-25; now 2026-10-07. Need re-run audit. If the audit finding's subject no longer exists / already fixed / cell updated? But cell says保留原文与既有指针, maybe it's historical record. A "真待办" predicate: there exists an open obligation whose completion condition is not satisfied, and referenced audit finding's target still fails current check. More concretely: parse audit JSON finding includes `id`, `path`, `rule`, `evidence`; run rule's probe or grep. But we don't have schema. We can give shape: 
```
python scripts/backlog_open_composition.py --json | jq -r '.[] | select(.cell|test("audit-staleness-20260925/AUDIT-S[0-9]+\\.json#[0-9]+")) | [.id, (.cell|capture("audit-staleness-20260925/(?<f>AUDIT-S[0-9]+\\.json)#(?<n>[0-9]+)").f), ...]'
```
Then for each, load JSON entry #n, get its `probe` (or `repro`/`command`) and run it; count `exit != 0`? Need know. If audit finding says violation, re-run should still show violation if truly open. But if audit file itself is stale and cell says保留原文，maybe no. We can propose a temporary script `scripts/_stale_triage.py` (not production) that reads cells, extracts pointer, opens audit JSON, checks (a) pointer resolves; (b) audit entry has a `probe`/`repro` field; (c) run it in current worktree with timeout; (d) compare current exit/status to audit's recorded status; (e) output `ID, pointer, audit_status, current_status, true_pending = audit_status != current_status?` Hmm.

Need answer "能当场判「这 17 条里还有几条真待办」的判据（形状：一个可复跑的命令或一条可判的谓词）." We can give predicate: 对每条 stale 审计引用，谓词 `P = 指针可解析 ∧ 审计条目含可复跑探针 ∧ 该探针在当前 HEAD/工作树重跑后仍产生与“待办”一致的失败/差异 ∧ 该失败不是历史记录（当前格未已有 close 文本/未已对账）`. Need maybe count via command. Need shape not actual script? Could provide a shell snippet pseudo. But they asked "可复跑命令或可判谓词". We can write mostly bash/python snippet. Need be accurate enough.

Maybe use `close_admit.py --probe` as the ultimate judge. For each candidate, if you can write a probe that exits 0 and stdout contains id, then it's closable under A0-A3. But Q2 asks among 17 stale "真待办". Could run `close_admit.py --id <id> --probe "<cmd>"` for each; if exits 0 ADMIT, then真待办? Actually close_admit ADMIT means evidence supports closure, not that there is pending work. If ADMIT, it's already done and can close. If REJECT/ASK, maybe still pending. Hmm.

Need distinguish "真待办" vs "可闭". The stale audit references likely are items open because audit found staleness. If re-running audit still flags stale, then真待办 (needs update); if not, then already fixed and can close. A probe for closure could assert "no stale finding remains". If re-run audit and no violation, probe exits 0 and includes id, ADMIT. That's "可闭". If re-run and violation remains, probe exits nonzero, not closable; 真待办. So count真待办 = number where current audit probe still fails. This can be当场判. Need command: for each pointer, run audit's own repro command. Need get audit's repro command from JSON. We can propose:
```
python - <<'PY'
import json, re, subprocess, pathlib, sys
cells = subprocess.check_output(["python","scripts/backlog_open_composition.py","--json"], text=True)
items = json.loads(cells)
pat = re.compile(r'audit-staleness-20260925/(AUDIT-S\d+\.json)#(\d+)')
for it in items:
    m = pat.search(it["cell"])
    if not m: continue
    f, n = m.group(1), int(m.group(2))
    audit = json.load(open(pathlib.Path("audit-staleness-20260925")/f))
    entry = audit[n] if isinstance(audit,list) else audit["findings"][n]  # adjust
    cmd = entry.get("repro") or entry.get("probe") or entry.get("command")
    if not cmd:
        print(it["id"], f"#{n}", "SKIP_NO_REPRO")
        continue
    r = subprocess.run(cmd, shell=True, text=True, capture_output=True, timeout=60)
    pending = (r.returncode != 0)  # or compare to entry["expected_fail"]
    print(it["id"], f"#{n}", "PENDING" if pending else "FIXED", r.returncode)
PY
```
But schema unknown. Could phrase as predicate and shape command "把 entry 的复跑命令填进 X". Maybe enough.

Need also mention risk: if audit JSON has no repro, then cannot当场判; must treat as SKIP and not count. If stale audit is just historical, cells already say保留原文，then re-running may exit 0 = fixed, so not pending; count likely low. But Q2 asks first推? Under F5 four conditions, which class first? We need decide. Maybe not stale 17 first. Let's reason.

Classes:
1 等日期 3: excluded by user maybe.
2 观察 8: excluded.
3 自陈不闭 9: `保留，不关闭` / `⛔ 不 close` / `按设计保留`. These are likely already in final state? But if backlog_open composition still counts them open, maybe the issue is ledger semantics: they are intentionally not closed but still open. To "收口" maybe need mark as "won't close" or move out of open? But that would require changing state/schema? Maybe not allowed? If they are explicitly "不关闭", then they are not actionable under close_admit. Pushing them may require human decision to accept non-close, or change ledger. F7 says写生产库归人点名. But `_ledger_edit.py`一条一条 maybe allowed? Hmm. User says "全部推完并收口", but not批量关. If self-declared not close, you can't close. Could推 = record decision? But they are already self-declared. Maybe these are not "真未收口" but false positives. Need maybe first推 "自陈不闭 9" to reconcile: either they already收口 (state should be closed/wontfix) or they require human. But F7 says动机制冻结面归人。 If the ledger has open status but text says保留不关闭, inconsistency. A probe can verify that the cell contains a final non-close predicate and no future residual? A3 forbids future residual. But close_admit only for close, not for "won't fix". Maybe close_admit can't close them. So not first if goal is close.

Stale审计17: likely highest leverage because stale audits can be re-run, objective, and if fixed can close; if not, identify real pending. But worry假线索: cells already have "保留原文与既有指针", maybe already reconciled. The right first step is not push them to close but "triage run": for each, re-run audit's own probe; partition into fixed (then close) and still pending (then work). That is a valid first class because it produces high information and can shrink 17 to few. However if audit repro missing, they become "说不清" not actionable. So first推 stale 17 as triage, not close. Need give判据.

Q3: A2 self证 trap. Need give "probe writeable and not self-证"判据形状 and反例. Need think. A2 requires probe stdout+stderr contains entry id. The probe is code I write, and it asserts the condition. Self证 means probe asserts exactly what it's supposed to prove, without independent oracle. For example, probe `echo "$ID"; exit 0` is self证恒真. Or `grep "$ID" cell`? Need not self-证. Need independent evidence: probe should invoke an existing, pre-existing, versioned checker or external artifact whose output is not controlled by the probe's assertion; the probe only wires ID into command/parses output. The condition being closed should be evaluated by a system that pre-exists and is not authored in the probe. Or if new probe, it must compare two independent sources: production state vs expected? Hmm.

A2 forces probe output to contain id. To avoid self证: probe must:
1. 运行一个**在本条义务之外定义、版本受控、可被其他人复跑**的检查器（existing script/test/audit rule/数据源查询），而不是 `echo id; exit 0`。
2. 该检查器的通过条件不是本次新写；如果必须新写，断言必须引用**外部事实源**：文件内容、命令退出码、API 响应、测试套件、审计 JSON 中的原始 finding。探针只允许做三件事：把 id 作为输入传给检查器、把检查器原始输出透传/过滤、将 id 附在输出中（不改变 pass/fail）。
3. 对同一 id，在**反事实**下会失败：如果把被测对象恢复到“未完成”状态（或删除修复），probe 会非 0 或输出不含通过标记。即 probe 有可证伪性。 
4. 独立复现：另一个人/进程只用仓库和命令能得同一结论；不依赖助手在探针里临时写死的 `pass = True`。

Maybe shape:
```
ID=<id>
# 探针只做：调用既有检查器，要求其输出中含 ID；不把 ID 写死为通过
python scripts/existing_checker.py --id "$ID" --json 2>&1 | tee /tmp/probe.out
rc=${PIPESTATUS[0]}
grep -q "$ID" /tmp/probe.out || exit 2
exit $rc
```
But existing_checker must be pre-existing. If not, use external oracle. Another shape: for stale audit, use the audit JSON's recorded `repro` command; probe wraps it:
```
cd repo && id=...; cmd=$(jq -r '...repro...' audit.json); out=$(bash -c "$cmd" 2>&1); rc=$?; printf '%s\n%s\n' "$id" "$out"; exit $rc
```
Here pass/fail is `rc` from audit's command, not from our echo. The id is only appended. That's not self证. If command has no repro, cannot make non-self证 probe; must not close.

反例:
- `python -c 'import sys; print(sys.argv[1]); sys.exit(0)' <id>`: 恒真.
- `grep -q "<id>" ledger.json`: 只证明该 id 存在，不证明义务完成.
- `python -c 'assert True; print("<id>")'`: 自证.
- For stale: `echo "$ID"; echo "stale audit fixed"`; exit 0: 自证.
- Probe that asserts "cell contains '保留原文与既有指针'" because that's the thing to decide? Maybe if trying to close, asserting cell has保留 doesn't prove no pending. That's self证? It's tautological.

Need also answer Q1 with premise wrong表现. If my reading wrong: If user's new sentence means "需要我的（动作）我先全部单独点名" i.e., he is about to individually name them later, then no immediate authorization. If he intended "我授权你替需要我的先全部单独点名"? But "需要我的" likely items needing his decision. If wrong: if it is a blanket authorization to execute all including F7 actions? Then my restricting would block. How would it show? The sentence doesn't contain any action verb/object; if it were a点名, F2 would require at least one of F7动作被逐字出现. It doesn't. If later he says "生产库/写库可动" then surface changes. If my read wrong, you'd see user complaining "我说了需要我的我先全部单独点名，等于我授权你处理需要我的" or he expects you to ask him list. But by F2, blanket still no. Also if "全部单独点名" means he wants you to list items needing him for him to point? Actually "需要我的我先全部单独点名" = "For those that need me, I will first name each one individually." So he says he will point them later. Thus current live instruction: "你先把不需要我的推完并收口". So Q1: no点名; it's a commitment by user to later点名. It does not authorize F7. For non-F7, existing authorization? The sentence "把未收口中...全部推完并收口" is blanket; but F2 says blanket can't cover未逐项列过动作. However if action is already within standing authorization (e.g., run probes, edit cells via _ledger_edit?) Need be precise. The project rules likely require user point for actions? F2 says user说了也不够，还要点名了那个动作；blanket 全部点头覆盖不了未逐项列过的动作. So even "把未收口全部推完" doesn't authorize unlisted actions. But maybe there is standing authorization for normal non-F7 actions? The background says "单一人类授权者" and F7 only lists hard constraints requiring human point. So for non-F7, maybe standing process authorizes. The question: does new sentence change授权面? It doesn't点名 any F7. It may clarify scope of "可推进" = exclude需要他的. So effective可推进面 = items whose closure does not require F7 actions and can pass close_admit without human. But Q1 says if agree,可推进面完全等于 F4 第3–5行 (≈36). Need check: F4第3行自陈不闭9, 第4 stale17, 第5 other28. Sum 54? Wait 9+17+28=54. But F4 says non等你 47, classes: 等日期3, 观察8, 自陈不闭9, stale17, 以上都不沾28. Sum 3+8+9+17+28=65? Wait F4 says "我对47条非「等你」做的成本分类". But table rows sum 3+8+9+17+28=65. Inconsistency. Let's recalc: Total 105, 等你58, 非等你47. But table has 65. Maybe "47条非等你" includes? Actually F4 table: 等日期3, 观察8, 自陈不闭9, 引用 stale 17, 以上都不沾28. Sum 65. But text says 47条非「等你」. Hmm there is a discrepancy. Maybe 58+47=105, but table sum 65. Could be because stale审计17 and以上都不沾28 overlap? "以上都不沾" maybe among 47 excluding first three? Let's parse: F4: "我对 47 条非「等你」做的成本分类（⚠ 只用格内逐字，不看桶名）" Table rows:
- 等日期 3
- 观察 8
- 自陈不闭 9
- 引用 stale 审计 17
- 以上都不沾 28
Total 65, not 47. Maybe "以上都不沾" means among 47? Then 3+8+9+17+28=65 impossible. Could be typo: 非等你 maybe 65? But F3 says 等你58, 等条件37, 说不清10. Non等你 = 47 (37+10). Yet cost classification across all 105? 等日期3+观察8+自陈不闭9+stale17+其他28=65; plus 等你58 = 123, not 105. Hmm. There is inconsistency. User says user excludes前两类 ⇒ 可推进面 ≈ 47 − 11 ≈ 36, where 17 stale. Wait 47 − 11 = 36. That implies non等你有47, exclude 等日期3+观察8=11, remaining 36. Then among remaining 36, 17 stale and other 19. But table says 自陈不闭9 + stale17 + other28 =54. Maybe "以上都不沾 28" includes 自陈不闭9? No, table row "以上都不沾" after last row likely "doesn't touch above categories" among 47? Let's compute if non等你47: 等日期3+观察8+自陈不闭9+stale17+other10=47. Then user text "以上都不沾 28" wrong. If total105: 等你58+等条件37+说不清10 =105. F4 cost分类 maybe over 65? Hmm.

Need handle discrepancy. We cannot ignore? User asks Q2 among F4 classes. F4 says可推进面≈47−11≈36,其中17 stale. If table sum inconsistent, we need maybe note? But format says don't repeat question, no客套. We can mention "F4 行数相加=65≠47，下面以你最后一句的 36=47−11 为准；若表是全局分类，则先补一次去重/交集，否则任何‘最先推’都会被桶口径污染。" This is important. Need maybe include in Q2 or preliminary? They asked each Q. We can mention in Q2 judge. But maybe avoid derailing. Yet fact inconsistency is crucial. We need maybe state: "先修 F4 的口径：3+8+9+17+28=65，不是47。以下判据只依赖 stale 指针本身，不依赖桶计数；若按 65 口径，则 stale 17 可能与其他类重叠，需先做 `id` 去重。" Good.

Need answer Q2: Which class first push under F5 four conjuncts? My preference stale 17. Is it best? Let's analyze deeply.

Under close_admit, to close any item:
- A0 unique open row
- A1 must provide --probe and this process exit 0
- A2 probe output contains id
- A3 close text no future residual.

Thus any class can only be closed if you can construct a probe that exits 0 and contains id. For stale audit 17, if the audit finding is already fixed, you can write probe that re-runs original audit and exits 0 with id appended. If still pending, probe exits nonzero, so not closable. Thus stale 17 is ideal for **triage**: run original audit's own repro command; partition into fixed vs pending. If fixed, immediately候选 close. If pending, you know真待办 and can work. This is better than "自陈不闭9" because those likely cannot pass A3? Wait A3 forbids future residual in close text. If close text is "保留，不关闭" contains "不关闭" not in banned list? Banned: 仍需/还需要/待办/待做/下一步/下次/TODO/尚未完成/须再/还要/未做完/未完成. "保留，不关闭" does not contain those. But close_admit closes? If item says保留不关闭, closing it might contradict. Maybe can close as "按设计保留，不关闭" but then why was open? If close_admit ADMIT with probe proving "按设计保留"? That's self证. Also if it's intentionally open, closing is wrong. So not first.
"以上都不沾 28" maybe heterogeneous, need triage by actionability. Stale 17 is more structured and has existing pointers. So first stale 17 as triage. But if they are假线索, the triage will show quickly. The judge to count真待办: re-run referenced audit's own probe/rule on current tree. Need not rely on cell text "保留原文". Predicate: `P(id) = ∃ pointer to audit file#entry ∧ entry 有可复跑命令/规则 ∧ 当前重跑结果仍与审计记录一致地失败/命中 ∧ 当前格没有更晚的已通过证据`. Count P. If count 0, stale class is假线索. If >0, those are真待办. If pointer missing/unresolvable/no repro, not真待办; route to "说不清/需人裁" or update cell? But not close by default.

Could provide command shape:
```
# 只读 triage，不写库。对每条带 stale 指针的 open 行：
python scripts/backlog_open_composition.py --json \
| python -c '...' \
| while IFS=$'\t' read -r id file n; do
    audit=audit-staleness-20260925/$file
    # 取 entry n 的原始 repro/rule/expected
    jq -e ".findings[$n].repro // .[$n].repro" "$audit" >/dev/null || { echo -e "$id\tNO_REPRO"; continue; }
    cmd=$(jq -r ".findings[$n].repro // .[$n].repro" "$audit")
    out=$(eval "$cmd" 2>&1); rc=$?
    # 若原始审计记录是“失败/命中”，当前仍失败/命中 => PENDING；当前通过 => FIXED
    if [ "$rc" -ne 0 ]; then echo -e "$id\tPENDING"; else echo -e "$id\tFIXED"; fi
  done
```
But we need include id in output? For triage not close. For close_admit, probe must output id. For Q2 judge, maybe use close_admit itself? Actually if fixed, you can then run:
```
python scripts/close_admit.py --id "$id" --probe "out=\$(eval \"$cmd\" 2>&1); rc=\$?; printf '%s\n%s\n' '$id' \"\$out\"; exit \$rc"
```
If rc=0, ADMIT. If rc!=0, REJECT. That is both triage and close. For PENDING, rc!=0 => REJECT; for FIXED, rc=0 => ADMIT. Count PENDING by rc!=0. That's a可复跑命令. Need mention if audit entry's expected is "stale" then rc semantics may be inverted. We need define: use audit's own pass/fail orientation. If audit entry has `expected_exit` or `status`, compare. If not, cannot判. 
Could say "判据不是格内是否写『保留』，而是把指向的审计 entry 的原始 repro 在当前工作树重跑；`exit != 0`（或命中原 rule）的条数就是真待办数。若 entry 没有 repro，计数器必须输出 `UNKNOWN`，不能算 0 也不能算 1。"

Need also mention前提错了表现: If stale 17 are假线索 because already对账, then re-run will return exit 0 / no hit for most, count ≈0; close_admit will ADMIT many (if close text no residual). If my preference wrong and they are真历史保留, then re-run will still hit but the correct action is not close, maybe update cell to remove stale pointer? But user wants收口; if audit finding is obsolete but cell says保留原文, closing as fixed might erase history. Need maybe A3 close text could be "审计指针已复跑通过，保留指针" no future residual. Is that okay? If original audit finding is no longer true, close with "复跑通过" maybe. If original finding still true, cannot close; need fix code then rerun. So first stale class can produce both.

Need Q1 more: Does new sentence "需要我的我先全部单独点名" count as点名? We can define点名 per F2: must be a human utterance that contains (a) 具体动作动词 (e.g., 写生产库/改 schema/改权限/动机制冻结面/动 slices.json/ close id X) and (b) 具体对象/id/范围，且 (c) 无 blanket 作为唯一依据. New sentence has no action verb/object/id; it only says who will点名. So no. It does set a boundary: 需要用户的尚未点名，所以不能动；不需要用户的 (i.e., can be closed by close_admit without F7) can be推. But F2 still requires未逐项列过的动作? For non-F7 actions, maybe if they are part of standard close procedure, existing standing process authorizes. The new sentence "把未收口中...全部推完并收口" is still blanket for action "推完并收口", but if the action is just running probes and calling close_admit, is that an unlisted action? F2 says blanket covers不了未逐项列过的动作. So even non-F7 close? Wait F5 close_admit is the唯一关门器. Is closing an entry an action that requires点名? F7 says不批量关，一条一条; not "close requires human point". But F2 says user said blanket can't cover未逐项列过动作. Does that mean to close any specific id, user must have named it? The背景: "中长期自主项目（A股量化，单会话+单一人类授权者）" and "总账575/未收口105". User says "我全部授权并点头，把未收口...全部推完并收口". The project rules say blanket doesn't cover未逐项列过的动作. But maybe "一条一条" means you can close one by one under standing授权 if it passes close_admit? The problem likely about whether user's new phrase gives authorization for actions needing him. They ask Q1 "算不算点名？" So likely no. They then say if同意, 可推进面 completely equals F4 第3-5行. That implies non-F7 items can be advanced without further点名. So Q1: new sentence not点名, but it clarifies that需要用户的由用户点名; hence items not requiring user can proceed under existing process. Need not overcomplicate.

Need maybe mention "单独点名" is future user action, not current. It may even be a **条件触发**：when you hit an item needing him, you surface it and he will point. So current authorization面 unchanged except exclusion. It doesn't authorize you to "替用户点名" or "把需要他的也推". 
Premise wrong: If user meant "我把需要我的先全部单独点名" = he is currently listing them? But the sentence itself doesn't list. If he meant "我授权你点名需要我的" = you should ask him each, that's not authorization to execute. If you treat it as点名, you'd exceed by touching F7 actions; symptoms: close_admit REJECT/ASK? Actually F7 actions may bypass script. If you edit production库, schema, permissions, slices, it's事故. If my read wrong and he intended blanket授权 including需要他的, then you'd leave items pending; symptom: user later says "我那句就是点名，继续". But F2 still requires action named; if he later adds "写生产库/改schema可动" then surface expands.

Need Q3 deeper. Let's craft robust answer.

Q3: A2 self证 trap. Need judge shape: "probe 必须是**外部检查器的适配器**，不是判据的作者/裁判." Define:
- 选择/存在一个独立 oracle O：已经存在于仓库/外部系统，有版本、有历史、不是本条开锁时现写；O 对 id 有唯一输入输出。
- Probe 代码只做：`id -> O(id) -> 透传 O 的 exit/原始 stdout/stderr，附加 id 字符串`。不得把 `exit 0` 写死，不得只检查自己刚写下的文本/变量。
- 证伪性测试：把 O 的被测对象恢复为未完成（或 mock 失败），probe 必须非 0；把 O 的被测对象修好，probe 才 0。即 probe 的通过/失败由 O 的状态决定，而不是 probe 作者决定。
- 双重独立：如果 O 本身是本轮新写的，那 O 的断言必须引用**外部事实源**（文件、数据库、API、测试套件、审计 JSON 的原始记录），并且 probe 的输出要包含 O 的原始证据，不只是 "OK"。
- A2 只是要求输出含 id，不要求 probe 自己产生 id 作为通过条件。把 id 作为参数/标签可以，不能作为通过条件。

Maybe "判据形状":
```
ID="$1"
# O 是既有的、可单条运行的检查器；本 probe 不实现 O
out=$(python scripts/audit_or_test_or_checker.py --id "$ID" 2>&1); rc=$?
printf '%s\n' "$ID"
printf '%s\n' "$out"
exit "$rc"
```
If existing checker doesn't exist, for stale:
```
ID=...
audit=...
n=...
cmd=$(jq -r '...repro...' "$audit")
out=$(bash -c "$cmd" 2>&1); rc=$?
printf '%s\n%s\n' "$ID" "$out"
exit "$rc"
```
Here O is the audit entry's repro. The probe doesn't assert; it delegates. If `rc=0` then the stale finding no longer reproduces. But wait if audit's repro is "detect stale" then exit 0 might mean stale exists? Need orientation. Need use `expected` field:
```
expected=$(jq -r '...expected_exit...')
[ "$rc" = "$expected" ] && exit 0 || exit 1
```
But then probe asserts comparison; okay if expected from audit file. Still not self证.

反例:
1. `printf '%s\n' "$ID"; exit 0` — 恒真，只满足 A2.
2. `python -c 'assert "保留原文与既有指针" in cell; print(id)'` — 断言的是待证命题本身/格内文本，不是外部结果.
3. `grep -q "$ID" ledger.json` — 只证明 id 在账本里，不证明义务完成.
4. `echo "$ID"; echo "已收口"; exit 0` — 自陈.
5. 新写一个 `check.py` 里面 `if True: print(id); sys.exit(0)` — 自证.
6. 对 stale：`jq '.findings[n].status=="fixed"' audit.json` if audit.json's status is the thing being audited? Actually if audit.json is original record, reading its status doesn't re-run; it's stale. That's not current evidence. It's not self证 but stale证. Need distinguish.

Need also mention A3: close text no future residual. If probe passes, close text should be residual-free: e.g., "已复跑 audit-staleness-.../AUDIT-S*.json#NN，当前无命中；关闭。" Avoid "仍需". Q3 only.

Need answer format: For each Q: 判断 + 判据 + 前提错了表现. We can structure:
### Q1
判断: 不算。...
判据: 点名谓词...
前提错了表现: ...
### Q2
判断: 先推 stale 17，但不是直接关；先做只读 triage。...
判据: command/predicate...
前提错了表现: ...
### Q3
判断: A2 不是自证陷阱；只要 probe 是外部 oracle 的适配器。...
判据: shape + counterexample...
前提错了表现: ...

Need maybe mention F4 inconsistency. Could include in Q2 as caveat: "先注意 F4 表相加为65，不是47；以下不依赖桶名，只依赖 stale 指针，所以可跑。若你按桶的36，需先 id 去重。" This is useful. The user likely expects us to notice. But they said don't repeat question. We can mention as part of Q2 judgment.

Let's craft Q2 command more concrete. Need maybe write a compact script. Since repo scripts names known: `scripts/backlog_open_composition.py`, `scripts/close_admit.py`, `scripts/_ledger_edit.py`. Audit path `audit-staleness-20260925/AUDIT-S*.json#NN`. Need maybe use Python for robust. We can provide a Python one-off (read-only) that outputs counts. But schema unknown. We can make it generic: it extracts pointer, loads JSON, finds entry by index, looks for keys `repro`, `probe`, `command`, `cmd`. Then runs it. But actual schema may differ. The judge shape is acceptable. Need not exact runnable? They asked "形状：一个可复跑的命令或一条可判的谓词". We can say "形状如下；把 `ENTRY_GET` 换成你审计 JSON 的实际取 entry 方式". But maybe they want exact. We can provide command with `jq` placeholders. Since we don't know audit JSON schema, can't exact. We can define predicate more than command.

Maybe formulate as:
```
P(id) :=
  let ptr = cell(id).match("audit-staleness-20260925/(AUDIT-S\\d+\\.json)#(\\d+)")
  in ptr ≠ ∅
  ∧ audit = load(ptr.file)
  ∧ entry = entry_at(audit, ptr.n)
  ∧ entry.repro 可解析
  ∧ run(entry.repro, cwd=repo, HEAD=current) 的原始结果 == entry.expected_fail
```
Count = # { id in open105 : cell(id) 含 stale 指针 ∧ P(id) }.
If `entry.repro` missing, P(id)=UNKNOWN, not true. 
Then command:
```
python scripts/backlog_open_composition.py --json |
python - <<'PY'
import json,re,subprocess,pathlib,sys
pat=re.compile(r'audit-staleness-20260925/(AUDIT-S\d+\.json)#(\d+)')
for row in json.load(sys.stdin):
    m=pat.search(row.get("cell",""))
    if not m: continue
    f,n=m.group(1),int(m.group(2))
    audit=json.loads((pathlib.Path("audit-staleness-20260925")/f).read_text())
    entries = audit if isinstance(audit,list) else audit.get("findings") or audit.get("entries") or audit.get("items")
    e = entries[n]
    cmd = e.get("repro") or e.get("probe") or e.get("command")
    expected = e.get("expected_exit", e.get("expected", 1))  # 原始审计为“命中”时通常非0
    if not cmd:
        print(row["id"], "UNKNOWN_NO_REPRO", f"#{n}"); continue
    r=subprocess.run(cmd, shell=True, text=True, capture_output=True, timeout=120)
    pending = (r.returncode == expected)  # 或按 entry 的 pass/fail 定义
    print(row["id"], "PENDING" if pending else "FIXED", r.returncode)
PY
```
But if expected=1 for failure, pending if rc==1. If fixed, rc=0. Good. If audit finding expects success (rc=0 means violation?) Need define. We can state "以 entry 自带 expected 为准；没有 expected 就别判."

Then for closure, once FIXED:
```
python scripts/close_admit.py --id "$id" --probe "bash -lc 'ID=$id; out=$(bash -lc \"$cmd\" 2>&1); rc=$?; printf \"%s\\n%s\\n\" \"$ID\" \"$out\"; exit $rc'"
```
But if `rc=0` fixed, close_admit ADMIT. If pending, rc=1, REJECT. That is exactly judge. Need maybe mention `--probe` must be a command string that close_admit runs; it will run in this process. Use correct quoting. We can leave shape.

Need Q2 "哪一类最先推？" Answer: stale 17 first, but as **只读对账/triage**，不是直接点名关闭。 If triage yields fixed, then close one by one with close_admit. If pending, then treat as真待办. Why not other classes? 自陈不闭9: they are already terminal by design; pushing them means human/schema decision (F7) or false positives, no close_admit path. 以上都不沾28: heterogeneous, no built-in oracle; need first build判据, slower. 等日期/观察 excluded by user. So stale 17 is highest info per time. But caveat F4 count.

Need maybe mention "先推" under close_admit four conjuncts: A0/A1/A2/A3. For stale 17, A1/A2 naturally satisfied by audit's own repro plus id append. For other 28, A1/A2 require new oracle, risk self证. For 自陈不闭, A3 may pass but A1 cannot prove "按设计保留" without human. So stale first.

Need Q1 "可推进面完全等于 F4 第3–5行（≈36）" We can say agree with semantic, but actually not "完全等于" because F4 table/count inconsistent and because "可推进" ≠ "可关闭". Need maybe: 可推进面 = {id ∈ open105 | 不需要人类点名 ∧ 存在非自证 probe 使 close_admit 可 ADMIT 或可产生明确 REJECT/ASK}. It is not simply rows 3-5; rows 3-5 are candidate set. Need maybe state: 我同意你的读法，但要把“可推进面”降级为候选面；真正面由 close_admit 一条条筛。 Because F2 says blanked doesn't cover unlisted actions; but for items not requiring human, you can run probes. Hmm.

Let's refine Q1:
- 判断：新句不算对任何 F7 动作的点名；它是对**人类保留项**的分流声明，不是对助手动作的授权。
- 判据：点名必须满足：用户逐字出现具体动作谓词+对象/id。新句只出现「点名」这个元动作，且对象是「需要我的」，不是仓库动作。按 F2，blanket 不能覆盖未列动作。因此对写生产库/改 schema/改权限/动机制冻结面/动 slices.json/批量关，仍为未点名。
- 影响：可推进面 = 排除“需要用户裁”的项，也就是 F4 中非等日期/观察且不触发 F7 的候选；但不是自动等于36，需 close_admit 逐条 ADMIT/REJECT/ASK。新句没有扩大授权，只是确认需要人的由用户后续点名。
- 前提错表现：若用户其实是在把“需要我的”全部授权给你处理，那么症状是你继续对 F7 项只报不推，用户会说“我那句就是让你处理需要我的”。但按 F2，即使这样，仍缺动作名；若用户后续补“写生产库/改schema可动”等，授权面才变。

Need maybe avoid "用户后续" in前提错? okay.

Q3 more detail: Need maybe define "自证" formal:
A probe is self-证 if its pass condition `C(probe_output, id)` is logically equivalent to `true` given the code of probe alone, independent of repository/world state. Or if it asserts the same proposition as the close criterion without consulting an independent oracle. 
Non-self-证 if there exists a state transformation `T` (e.g., revert fix) such that probe exit changes, while probe code and id unchanged. That's a good criterion: **可反事实**.
So shape:
```
ID=...
O = existing_oracle(id)  # not authored now; or audit entry's repro
rc_O, out_O = run(O)
print(ID); print(out_O)
exit(rc_O)
```
Then if revert the fix, rc_O != 0; if fix present, rc_O == 0. The probe's own code doesn't contain the condition except delegation and id label.
反例:
```
ID=...
print(ID)
exit(0)
```
No state dependence.
```
ID=...
assert cell_contains_expected_close_text
print(ID)
```
State dependence on cell text but not on the world; if you edit cell to say done, passes. That's self-证 via bookkeeping.
```
ID=...
if audit_json says fixed: exit 0
```
Uses stale record, not current world; stale证.

Need maybe mention A2: To satisfy id, probe can append `printf '%s\n' "$ID"` before/after oracle. That doesn't make it self证 because pass/fail is oracle's rc. Good.

Need maybe mention if no independent oracle exists, you cannot close; must leave open or ask user. That is important.

Potential issue: The user asks "第八次咨询" maybe expects answer to three questions. We should not be too verbose but enough. Desired oververbosity 5. But the problem is complex; answer maybe around 2000-3000 Chinese characters. Need include all.

Let's consider if any hidden trap: F2 says "用户说了也不够——还要点名了那个动作；blanket『全部点头/按你推荐』覆盖不了【未逐项列过的动作】". Q1 new sentence "需要我的我先全部单独点名" might be interpreted as user says he will point out all that need him. But could it be a **delegation to assistant** to "单独点名" those needing him? Actually Chinese: "需要我的我先全部单独点名：请你先分析..." The subject of "点名" could be "我" (user) = I first name each one that needs me. Or "需要我的" as object? "需要我的，我先全部单独点名" = For those that need me, I first name each. So yes. It is not assistant action. It doesn't authorize anything. It might also mean "需要我（批准）的，我先全部单独点名" i.e., before you execute, I will individually approve. So same.

Could there be a reading that "需要我的我先全部单独点名" = "我（用户）先把需要我的全部单独点名" meaning he has already named all items needing him? But no list. So not.

Q2: "在 F5 的四条合取下，F4 里哪一类最先推？我的偏好是「引用 stale 审计那 17 条」... 请给一条能当场判「这 17 条里还有几条真待办」的判据". We can directly answer: stale 17 first. Judge: run the audit's own repro for each pointer; count `exit == expected_fail` (or rule still hits). Provide command shape. Need mention if audit entry has no repro, count unknown. Maybe "真待办" predicate: 
```
真待办(id) := 当前工作树重跑该审计 entry 的原始 repro/rule，仍产生原始审计记录的失败/违规；且该结果不来自格内文本，也不来自审计 JSON 的旧 status。
```
Then command. Good.

Need maybe include "前提错了会怎么表现": If stale 17 already对完账, the triage command will show `FIXED`/`rc=0` for most; if it shows `UNKNOWN_NO_REPRO`, then它们不是真待办而是不可判，必须转人/补审计。 If my preference wrong (another class should first), then stale triage will produce high UNKNOWN or all FIXED with no closable due A0/A3, wasting time; symptom: close_admit ADMIT=0 and REJECT/ASK dominated by A0/A3, not A1. Actually if all fixed, close_admit should ADMIT. If all unknown no repro, no progress.

Need maybe mention "A0 unique open row" for stale 17: first run A0 for each; if duplicate id open rows, close_admit ASK/REJECT. So triage should also include A0: parse open rows, ensure id unique. If duplicate, cannot close; first对账. Good.

Q3: Maybe connect to Q2: The stale triage probe can avoid self-证 by using audit's recorded repro. If no recorded repro, any probe you write now is likely self-证 unless it invokes an independent oracle (e.g., test suite). So don't close no-repro stale pointers; leave as ASK/待补. This is a concrete application. Good.

Need maybe mention "A3" in Q2/Q3? For close text, if stale fixed, close text should be e.g. `audit-staleness-20260925/AUDIT-S*.json#NN 复跑通过，关闭`. It contains no future residual. If still pending, don't close; if need update cell, `_ledger_edit.py` one by one. But Q3 not ask.

Let's also handle F4 count inconsistency. Where to put? Maybe at start of Q2: "先纠一个口径：F4 表相加 65≠47；若按 105，58+65=123。下面判据只认格内 stale 指针和审计 entry，不认桶名，所以不受影响；若要报『36 条』，先做 id 去重。" This is valuable. But maybe user doesn't want corrections? They asked each Q. We can include as a note under Q2. It doesn't violate format. It is not repeating question. It is a判据 caveat. Should we mention? Yes, because it's a factual inconsistency in their facts. The user likely expects us to catch it. But maybe they intentionally inserted? The table sum 65 vs 47 maybe a test. We should catch. It could be that F4 "以上都不沾 28" includes 自陈不闭? Wait no. Let's calculate: F3 buckets: 等你58 + 等条件37 + 说不清10 =105. F4 says non等你 47. But table sum 65. Maybe the table is over **105?** 3+8+9+17+28=65, plus 58=123. Not. Could be "以上都不沾 28" is not a row count but "among 47, after excluding first four? 47-3-8-9-17=10, not 28." So definitely inconsistent. We should state: "F4 表行相加=65，与你写的47/36不一致；在跑 Q2 前先按 id 去重，或修正分类。否则'最先推'会被桶口径污染。" This is a useful判据. But the user's F4 says "我对 47 条非「等你」做的成本分类" maybe "47条非等你" excludes 等条件? Wait total 105. 等你58. 非等你47. But F4 table 65. Maybe "等条件37" includes 等日期3+观察8+自陈不闭9+stale17+其他? 3+8+9+17+28=65 >37. So no.

Maybe there is a typo: "以上都不沾 28" maybe should be 10. If non等你47, 3+8+9+17+10=47. Then user text later "可推进面≈47−11≈36，其中17 stale" matches: exclude等日期3+观察8 = 11, remaining 36 = 自陈不闭9 + stale17 + other10. So table last row should be 10, not 28. The user wrote 28 maybe a trap. We should catch and use correct rest 10. But we cannot assume. We can say "若按你最后一句 36=47-11，则第5行应为10不是28；3+8+9+17+10=47。下面不依赖这个错数，但报数时必须先修正。" Good.

Need maybe answer Q2 "F4 里哪一类最先推?" If we correct: remaining after exclude = 自陈不闭9, stale17, 其他10 (not 28). Sum 36. Which first? stale17. Good.

Let's maybe include this correction succinctly: "注：F4 表相加 3+8+9+17+28=65≠47；按你后面 47−11=36，第五行应是10。下面判据按 stale 指针本身跑，不受 28/10 错数影响；但如果你要报『36条』，先修表。" This is important.

Need maybe answer Q1 "可推进面完全等于 F4 第3-5行（≈36）" We can say "同意语义，但候选面不是执行面；执行面由 close_admit 逐条筛。且 F4 第5行数应修正。" This ties.

Let's draft final.

Structure:

```
### Q1
判断：不算。
判据：点名谓词 = 人类逐字出现动作谓词+对象/id。新句只出现元动作「点名」和集合「需要我的」，没有 F7 任一动作，也没有具体 id。F2 blanket 仍不覆盖。它的唯一效果：把「需要用户裁」的从本轮自动推进中排除；需要用户裁的要等他逐项点名。
可推进面：语义上=不需要用户裁且能被 close_admit 处理的候选；不是自动等于36，先过 close_admit。
前提错表现：若你把它当点名，会去动 F7；症状是 close_admit 不适用/被规则挡，或事故（写库/schema/slices）。若用户本意是授权处理需要他的，后续会补动作名；没有动作名仍不能动。
```

Q2:
```
判断：先推 stale 17，但只先做只读复跑分诊，不直接关。它不是假线索 unless复跑显示 FIXED/UNKNOWN；先跑就能知道。
判据：P(id)=格内指针可解析∧审计 entry 有原始 repro/rule∧当前重跑仍命中原始 expected_fail∧A0 唯一∧无更晚通过证据。真待办数 = count P。
命令形状：...
注 F4 表错数...
为什么不是其他：自陈不闭无 probe；其他28/10无 oracle；stale有现成 repro，A1/A2 最省且可证伪。
前提错表现：若早已对账，则输出大量 FIXED，P=0；若审计无 repro，则大量 UNKNOWN，不能算真待办，需转人/补审计。
```

Need command shape in Q2. Let's write it cleanly:

```
# 只读分诊，不写账本
python scripts/backlog_open_composition.py --json > /tmp/open.json
python - <<'PY'
import json, re, subprocess, pathlib
pat = re.compile(r'audit-staleness-20260925/(AUDIT-S\d+\.json)#(\d+)')
rows = json.load(open('/tmp/open.json'))
for row in rows:
    m = pat.search(row.get('cell',''))
    if not m: continue
    f, n = m.group(1), int(m.group(2))
    audit = json.loads((pathlib.Path('audit-staleness-20260925')/f).read_text())
    entries = audit if isinstance(audit, list) else audit.get('findings') or audit.get('entries') or audit.get('items')
    e = entries[n]
    cmd = e.get('repro') or e.get('probe') or e.get('command')
    expected = e.get('expected_exit', e.get('expected', 1))
    if not cmd:
        print(row['id'], 'UNKNOWN_NO_REPRO', f'{f}#{n}')
        continue
    r = subprocess.run(cmd, shell=True, text=True, capture_output=True, timeout=120)
    print(row['id'], 'PENDING' if r.returncode == expected else 'FIXED', f'{f}#{n}', r.returncode)
PY
```
Then:
```
真待办数 = grep -c ' PENDING ' /tmp/... 
```
But we didn't redirect output. Could say pipe to `tee /tmp/stale_triage.tsv`. 
Maybe:
```
... | tee /tmp/stale_triage.tsv
grep -c $'\tPENDING\t' /tmp/stale_triage.tsv
```
But our print uses spaces. Use tabs. Fine.

Need ensure command doesn't write production. It reads only. Good. If schema differs, adjust `entries`. We can note "若实际 JSON schema 不是 findings/entries/items，把取值换成实际字段；这不是判据变化。"

Q3:
```
判断：A2 本身不自证；自证来自 probe 的通过条件。合格 probe = 外部 oracle 的适配器。
判据形状：
ID=...
out=$(O --id "$ID" 2>&1); rc=$?
printf '%s\n%s\n' "$ID" "$out"
exit "$rc"
其中 O 必须：本条之前已存在/版本受控/独立于本次 close 文本；或对 stale 是审计 entry 自带 repro。
可证伪：把被测对象回退到未完成，rc 必须变非0；修复后 rc=0。
反例：echo id; exit 0；grep id ledger；断言格内文本/自己刚写的 close 文本；读审计 JSON 旧 status 当结论；新写 check.py 里 pass=True。
前提错表现：若 O 不存在而仍 close，ADMIT 会变成 A2 通过但 A1 实质自证；症状是同类条目 probe 恒 0，回退修复后 probe 仍 0。
```

Need maybe mention "probe 输出含 id" by `printf`. Good.

Let's think if there is any need to mention "A2逼着 probe 得是我现写代码" — Actually A2 doesn't force probe to be newly written code; can be existing command. The probe string can be a wrapper. So answer: "A2 不逼你现写判据；只逼你把 id 带进 stdout/stderr。判据应由既有 oracle 给。" Good.

Potential nuance: close_admit A1 requires `--probe` and this process runs it. The probe can be a shell command that invokes existing script. It doesn't have to be code file. So Q3 answer should emphasize that.

Need maybe mention "顾问意见不构成授权" not directly.

Let's ensure no "客套". Avoid "你好". Start directly with Q1.

Need maybe not use too many bullet subpoints? The requested format says each条给判断+判据+前提错表现. We'll use headings.

Let's write in Chinese.

Potential issue: "需要我的我先全部单独点名" could be read as "那些需要我的，我先全部单独点名" — user will point. So Q1判断不算点名. Good.

Let's maybe include "点名" predicate formal:
```
点名(u,a) ⇔ u 逐字包含 a 的动作谓词 ∧ u 逐字包含 a 的对象/id/唯一范围 ∧ 该动作不是仅由 blanket 推出。
```
New sentence: u contains "点名" but a not given. So false.

Q1 "可推进面完全等于 F4 第3–5行（≈36）" We say "语义上同意；执行上不等号：第3–5行只是候选。原因：F4 表自相矛盾；且 close_admit 会淘汰很多候选。" This might be important. But user asks "若你同意，可推进面就完全等于..." Maybe we should answer directly: "我同意读法，但不同意『完全等于』；它等于排除需要用户后的候选面，真正可推进面要由 close_admit 逐条筛。" Is that too contradicting? They said if you同意, 可推进面就完全等于 F4 第3–5行. But F4 includes自陈不闭9 which may not be推进able? Hmm. Let's assess: If item self-declares "保留，不关闭", is it推进able? Maybe you can "推完并收口" by leaving it open? No,未收口. You might need human to change rule. So not可推进. Thus "可推进面" not完全等于. But the user's own statement says "若你同意，可推进面就完全等于 F4 的第3–5行（≈36条）". They might expect us to agree. But as an AI, should not blindly. Need be precise.

Maybe define "可推进面" as "不需要用户点名就能继续处理（可能只是复跑/对账/产生REJECT/ASK）的候选面". Then yes, F4 3-5. But "可收口面" is subset. The user asks "可推进面". They want judge if new句 changes授权面. I can say: "同意：本轮可推进候选 = 非等日期/观察/需要用户，即 F4 3-5。但可收口面 < 候选面，因为 close_admit 四条合取会继续筛。不要把『可推进』读成『可关』。" This satisfies.

Need maybe include "F4 第5行数应修正为10 not 28". We can mention: "按 47−11=36，则第3-5行应为9+17+10=36，不是9+17+28=54。表中28与47/36不自洽。" This is a strong catch. Let's include in Q2 maybe.

Let's decide where to put F4 correction. In Q1 after可推进面? "另外 F4 表 3+8+9+17+28=65≠47；按你后面 47−11=36，最后一行应为10。若按表，候选面是54，不是36。跑之前先修数。" This is a factual note. It may be seen as not asked but useful. We'll include under Q1 or Q2. Maybe under Q2 because counting. But Q1 asks可推进面. So under Q1: "若按你最后一句 36，则第5行应是10；表中28导致候选面54。先修数。"

Need not overdo.

Let's think about Q2 "最先推" maybe if F4 table inconsistent, which class first? Stale 17 first regardless. But if last row 28 vs 10, still stale first.

Potential command issue: `backlog_open_composition.py --json` might not have `--json` flag. We don't know. The script likely prints candidates. Could use its actual output. But user said权威脚本 `scripts/backlog_open_composition.py`. It may not support `--json`. To be safe, phrase "若脚本不支持 --json，用它的标准输出/导入其函数；这里给形状". But they asked可复跑. Hmm. Could avoid exact flag by saying "用该脚本的 JSON 输出（没有就加只读导出，不改生产库）". But adding script may be action. Maybe not.

Maybe better to provide predicate rather than exact command. But they requested "形状：一个可复跑的命令或一条可判的谓词". So predicate is acceptable. We can give both predicate and command shape. The command uses `backlog_open_composition.py --json` as assumption. If not, adjust. That's okay.

Need maybe mention "不要用桶名判断真待办；桶名和格内文本都可能粗于事实。" Good.

Let's formulate Q2 predicate in words:
```
真待办(id) ⇔ 
  1. id 在 open105 中且 A0 唯一；
  2. 该格能解析出 audit-staleness-20260925/AUDIT-S*.json#NN；
  3. 该审计 entry 有原始 repro/rule/command 和 expected_fail；
  4. 在当前 HEAD/工作树重跑该 repro，仍得到 expected_fail；
  5. 该重跑输出不含“已通过”替代证据，且不是从格内文本/旧审计 status 读出的。
```
Count = # id satisfying. If 3 missing, UNKNOWN not false. Good.

Maybe mention "这 17 条里还有几条真待办" = count PENDING. If count 0, stale class not first? But it already first for triage. If count high, work them. If many UNKNOWN, first action is补审计 repro, not close. Good.

Need Q3 "反例" maybe one or two. They asked "给一个反例（什么样的 probe 是自证）". We can give multiple? They said一个. We'll give primary: `printf '%s\n' "$ID"; exit 0` as pure self证. Also mention variant: `assert cell contains '已收口'`. Good.

Need maybe include "前提错了会怎么表现" for Q3: If I'm wrong and self证 is acceptable? Then close_admit A1 can be satisfied by echo; but symptoms: all probes pass regardless; re-run after reverting fix still passes; audit trail meaningless. If my criterion too strict and no existing oracle, then you'd be unable to close even truly done items; symptom: ADMIT=0 due A1, but manual inspection shows done. Then need create an oracle in a separate reviewed commit before closing? But that may require user? Hmm.

Let's write final in Chinese, concise but complete.

Potential final length maybe 2500 Chinese chars. That's okay.

Let's draft:

```
### Q1
判断：不算点名。
判据：按 F2，点名=人类逐字给出动作谓词+对象/id。新句只有元动作“点名”和集合“需要我的”，没有“写生产库/改schema/改权限/动机制冻结面/动slices.json/批量关/关<id>”任一动作。它只是分流：需要你的等你逐项点名，不需要你的才可推。
可推进面：同意语义上=非等日期/观察/不需要用户的候选；但“可推进”≠“可收口”，还要 close_admit 逐条筛。另 F4 表 3+8+9+17+28=65≠47；按 47−11=36，最后一行应是10。
前提错表现：若把它当授权，会去动 F7，症状是绕过 close_admit/规则或事故；若用户本意是授权需要他的，他会补动作名；没有动作名仍不成立。
```

Q2:
```
判断：先推 stale17，但先做只读复跑分诊，不直接关。
判据：P(id)=...
命令形状...
为什么：有现成审计指针可作为外部 oracle；其他类无。
前提错表现：若早已对账，输出大量 FIXED，PENDING≈0；若无 repro，输出 UNKNOWN，需转人/补审计。
```

Q3:
```
判断：A2 不自证；probe 写成 oracle 适配器即可。
判据形状...
反例...
前提错表现...
```

Need ensure "判断+判据+前提错了表现" for each. Yes.

Let's make command shape not too long. Use code block.

Need maybe mention "close_admit --probe" in Q3 shape? Yes:
```
ID=...
out=$(python scripts/existing_or_audit_repro.py --id "$ID" 2>&1); rc=$?
printf '%s\n%s\n' "$ID" "$out"
exit "$rc"
```
For stale:
```
cmd=$(jq -r '...repro...' audit.json)
out=$(bash -c "$cmd" 2>&1); rc=$?
printf '%s\n%s\n' "$ID" "$out"
exit "$rc"
```
This is concise.

Need maybe mention "不得把 id 用作通过条件；id 只是标签". Good.

Let's also mention "A2 只要求 stdout+stderr 出现 id，`printf` 满足它不改变 rc." Good.

Potential issue: In Q2 command, if audit entry's expected is failure=1, then `PENDING` if rc==expected. If fixed, rc might be 0. But what if command exits 0 when violation exists? Then expected=0. We define by entry. Good.

Let's write final now.
