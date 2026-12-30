# DeepSeek 咨询（2026-09-29 · 第三十二轮）：**分支改名/合并 —— 实测 vs 上一轮的保守判据**

> ⚠ 提问已**抽象化**（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。
> ⚠ 用户本轮授权逐字：「…**（我授权）**」，⭐ 并**明确说了解冻**（「解冻我授权先」）✓
> ⚠ **我把我自己的实测喂回去质疑你上一轮的判**（⛔ 不是照收）。

## 我的提问（全文）

> ⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。
> 
> 【场景】多人/多会话**共用同一棵 git 工作树**的仓库（⚠ 这是前提，不是我的推测 ——
> 同一目录下同时有**别人的未提交改动**）· 一个 Agent 维护 · 人已给授权含「**允许改机制**」✓
> 
> ════ 一、你上一轮的两条判定（逐字）════
> · **改名**：「**现在不改**，收益=名字不腐烂，成本=**动共用工作树所有在飞改动**，**成本更大**」✓
> · **合并**：由「当前分支集成者/维护窗口」执行，⛔ 不由任意 Agent 全局 git。
>   判据（六条）：`HEAD..master=0` 仍真 + **`master` 未被任何 worktree 检出** + **共享树 clean** +
>   **无在飞改动** + 测试通过 + 明确维护窗口/授权；执行**只动 ref** ✓ **不满足则不做** ✓
> 
> ════ 二、我随后【实测】的事实（⛔ 非推断；⚠ 请判它们是否推翻你上面某一条）════
> **关于「改名」**：
> · ⭐ **引用面实测**：全仓 grep 那个分支名 ⇒ **28 行命中，全部是【文档/账本/审计件里的历史快照】**
>   （⚠ 记录"当时"的分支名），⛔ **没有一行是活代码/脚本/配置** ✓
> · ⭐ **钩子不看分支名**（读全文确认）✓
> · ⭐ 而 `git branch -m` 的语义 = **只移动 ref 名**（⚠ 改 `.git/refs/heads/…` 的路径），
>   ⛔ **不碰 index、⛔ 不碰工作树** ✓
>   ⇒ ⚠ **所以「动到共用工作树上所有在飞改动」这一条，对【改名】似乎不成立** ——
>   ⚠ **是我理解错了吗？还是你的判据当时是保守的？** 请判。
> 
> **关于「合并」**：
> · ⭐ `HEAD..master = 0` ✅ · ⭐ **`master` 未被任何 worktree 检出** ✅（`git worktree list` 只有主树，
>   而它在另一分支上）✓
> · ⚠ **共享树有 5 个未提交条目，其中 4 个是【别人的在飞】** ⛔ ⇒ 按你第 ③④ 条**不满足** ✓
> · ⭐ 而 `git branch -f master HEAD` 的语义 = **只移动 `refs/heads/master`**，
>   ⛔ **不碰 index、⛔ 不碰工作树** ⇒ ⚠ **所以"共享树不 clean"对它似乎也不构成障碍** ✓
> · ⭐ `master` 当前 sha 已记录（⚠ 可回退）✓
> · ⚠ **而它要声明的语义是**：「这 **1615** 个提交都该进主线」⇒ ⚠ 而我**不能声称它们都干净**：
>   实测全套测试 **2084 passed / 1 failed**（⭐ 那条红是**数据缺口**、会自愈）·
>   ⚠ 且本仓守卫曾**红了半天没人跑**（同晚 3 次）✓
> 
> **关于「K1 / 审计重跑」**（⚠ 与本轮同批）：
> · ⭐ 用户本轮**明确说了「解冻我授权先」** ⇒ ⭐ 按你上一轮的判据（「只有明确说『允许改机制/解冻』才算」）
>   ⇒ **这次算解冻** ✓
> · ⭐ 而那份审计**不是一条可重跑的命令** —— 它是**一次独立复核过程**产出的结构化记录
>   （每条含 probe / probe_out / class / verdict / action / why）✓
> · ⚠ 所以「让审计重跑」= **做一次独立复核**；⭐ 而**我自己做仍有确认偏误**（⚠ 我知道期望结论是"可闭"）✓
> 
> ════ 三、问题 ════
> 【Q1】⭐⭐⭐ **改名**：⚠ 我实测「无活引用 + 只动 ref」⇒ ⭐ **请复核：你上一轮的「成本更大」还成立吗？**
>   ⚠ 若成立，请指出我漏了什么；⭐ **若不成立，请直说「我上一轮保守了」**（⛔ 别和稀泥）✓
> 【Q2】⭐⭐⭐ **合并**：同上 —— ⚠ 「共享树不 clean」对【只动 ref】的路径，是不是**本来就不构成障碍**？
>   ⭐ 而真正的判据应该是什么？（⚠ 我猜是「**那 1615 个提交是否都该进主线**」= 一个**质量声明**）✓
>   ⚠ 请给**可执行的判据**，⛔ 不要「要谨慎」这种话。
> 【Q3】⭐⭐ **若两件都可做**：⭐ **顺序是什么？**（⚠ 先改名还是先合并？⚠ 改名会不会让 ref 名与
>   "master 是过时指针"这件事混在一起？）⇒ ⭐ 并给**回退形状**（⚠ 每一步怎么撤）✓
> 【Q4】⭐⭐⭐⭐ **「审计重跑」这条**：⭐ **请判【谁该做那次复核】** ——
>   ⚠ 三选一：**(a) 我自己做**（⚠ 我有确认偏误）· **(b) 派一个【独立上下文】的分身做**
>   （⭐ 它不知道期望结论，且我会**授权它推翻我**）· **(c) 别的** ✓
>   ⚠ 并给**判据**：⭐ **什么条件下，"我自己重跑"才算合格**？（⚠ 若永远不合格，请直说）✓
> 【Q5】⚠ **为假条件**：什么观察会证明「按你判的做」是错的？
> 
> ════ 共同约束 ════
> · ⛔ 不接受「要天天盯」· ⛔ 不接受「靠人自觉」· ⛔ 不许静默降级 · ⛔ 不许造数。
> · ⚠ 我已付代价：「**改判据 ≠ 按新判据闭**」·「**自己改尺子再自己宣布达标 = 通行证失效**」·
>   「**价值 = 被谁读走并改了什么**」·「**措辞强度 ⛔ 不得超过证据强度**」·
>   「**找到真缺陷 ≠ 修它有收益**」·「**一条存在但不在通路上的断言 = 不存在**」✓
> · ⚠ 检索披露：本机网络**部分不通**（一站 403=通路通，另一站 000=超时）⇒
>   ⛔ **不把「搜不到」写成「没有」** ✓

### 结论（`content`）

直接结论：**Q1 我上一轮保守了**；**Q2 是，dirty 对只动 ref 不构成障碍**；**Q3 先合并，后改名**；**Q4 选 (b) 独立上下文分身**；**Q5 假条件见下**。

---

### Q1 改名：上一轮“成本更大”不成立
- ⭐ **我上一轮保守了**。对 `git branch -m`，共用树 dirty **不是障碍**；它不动 index、不动工作树。
- 残余真实影响只有一个：**若旧分支被某 worktree 检出，rename 会改那个 worktree 的 `HEAD` symref**。不是改文件，但会让在飞会话的“当前分支名”变。
- 可执行形状：
```bash
OLD=<旧名>; NEW=<新名>
git config --get-regexp "^branch\.$OLD\."   # 查 .git/config，grep 工作树通常漏这里
git worktree list --porcelain | grep -F "branch refs/heads/$OLD"
# 若 OLD 被某 worktree 检出，从那个 worktree 执行：
git -C <持有OLD的worktree> branch -m "$OLD" "$NEW"
# 若未被检出，任意位置执行即可
```
- 先决：无 `rebase/merge/cherry-pick` 进行中；旧名不在远端 CI / 其他 clone / PR 里活引用。  
- 回退：`git -C <同一worktree> branch -m "$NEW" "$OLD"`。

---

### Q2 合并：共享树 dirty 不是障碍，真正判据是质量声明
- ⭐ **对**。`git update-ref refs/heads/master $TARGET $OLD` 只动 ref。`master` 未被任何 worktree 检出时，共享树 dirty **不构成障碍**。
- 真正判据：
```bash
OLD=$(git rev-parse master); TARGET=$(git rev-parse HEAD)
git merge-base --is-ancestor "$OLD" "$TARGET"
test "$(git rev-list --count "$OLD".."$TARGET")" = 1615
! git worktree list --porcelain | grep -qx 'branch refs/heads/master'

# 在干净 detached worktree 验收，不碰共用树
git worktree add --detach /tmp/verify "$TARGET"
(cd /tmp/verify && <ACCEPT_CMD>)
# rc=0 才推进；若 1 failed，必须有 waiver：
# id/command/output/class/owner/expiry/self-heal-evidence，且不在验收通路
git update-ref -m "promote master $OLD->$TARGET" refs/heads/master "$TARGET" "$OLD"

# 断言：master==TARGET；共用树 status hash 前后不变
```
- 回退：`git update-ref refs/heads/master "$OLD" "$TARGET"`。  
- ⚠ 若 waiver 缺失、guard 未在 TARGET 上跑、网络不通导致未跑：**标“未验证”，不推进，不写成通过**。措辞只能是：“TARGET 通过验收；1 条 data-gap 失败由 X waiver 到 Y”，不能写“clean”。

---

### Q3 顺序与回退
- ⭐ **先合并，后改名**。合并改变 `master` 语义；改名只是 ref 名元数据。先改名会让回退/审计同时混入旧名、新名、旧 master。
- 形状：
1. 记录 `OLD_MASTER / TARGET / OLD_BRANCH / NEW_BRANCH / shared_status_hash`
2. detached worktree 验收 TARGET
3. `update-ref master OLD_MASTER -> TARGET`
4. 验证 `master==TARGET`，shared status 不变
5. 再 `branch -m OLD_BRANCH NEW_BRANCH`
6. 验证新分支 ref、旧 ref 消失、shared status 不变
- 回退逆序：
1. `git branch -m NEW_BRANCH OLD_BRANCH`
2. `git update-ref refs/heads/master OLD_MASTER TARGET`，仅当 master 仍为 TARGET
- 若“改名”对象就是 `master` 本身：另开窗口，别和推进同窗。

---

### Q4 审计重跑：选 (b)
- ⭐ **(b) 独立上下文分身**。给它仓库、预注册 probe 模板、原始输出位；**不给期望结论**；明确授权它推翻你。它产出 `probe/probe_out/class/verdict/action/why`；你只追加回应，不编辑它的 verdict。
- (a) 在你知道期望结论的前提下：**永远不合格**。  
- 若清空上下文、预注册判据、独立抽样复核，那已经不是 (a)，等价于 (b)/(c)。
- 若没有独立上下文：标“未复核，不可闭”，不要自己重跑后宣布闭。

---

### Q5 假条件：出现即证明我判错
1. 改名后 shared `git status` 变化、他人未提交丢失、旧名在远端/CI/其他 clone 仍活引用并导致失败。
2. 合并时 `master` 被检出、CAS 失败、shared status 变化、验收失败无有效 waiver、红在验收通路且不自愈。
3. 推进后主线构建/测试在 `master` 上变红。
4. 独立复核发现 `probe_out` 不支持 `verdict`，或存在未列反例。

### 推理链（`reasoning_content`）

我们需要回答用户。需要遵守：直接给结论与可执行形状，不要长篇推理。需要用中文。用户给了复杂场景，上一轮判定，实测事实，问 Q1-Q5。需要判断：改名是否成本更大不成立？合并共享树不clean对只动ref是否本来就障碍？真正判据质量声明。顺序和回退。审计重跑谁做。假条件。共同约束。

我们需要认真分析，但最终要简洁、可执行。不能长篇推理。需要直接结论。要判“我上一轮保守了”若成立。要避免和稀泥。需要给出可执行判据。

关键 git 语义：
- `git branch -m old new`: moves branch ref, possibly updates HEAD if current branch renamed? Actually `git branch -m [<old>] <new>` renames branch. It doesn't touch working tree/index. In multi worktree, if branch checked out in another worktree, renaming is disallowed? Let's recall: You cannot rename branch if checked out in another worktree? Actually `git branch -m` refuses if branch is checked out in another worktree? Need verify. Git branch -m may update HEAD symref in worktrees that have it checked out. It moves ref and updates HEAD in any worktree that had branch checked out? Documentation: "Renaming a branch will also update the branch's reflog and HEAD if the branch is currently checked out. If the branch is checked out in a worktree, the branch can only be renamed from that worktree." Hmm. Need know. `git branch -m` with branch checked out in another worktree? In modern git, `git branch -m old new` refuses if old is checked out in another worktree? Let's recall: `git branch -m` while branch checked out in another worktree: error: Cannot rename branch 'foo' while it is checked out in worktree at ...? Maybe yes. User says branch? We need infer. They say rename那个分支名, not necessarily master? "全仓 grep 那个分支名 ⇒ 28行..." "钩子不看分支名". Likely they want rename some branch? The prior判定 about改名: "现在不改，收益=名字不腐烂，成本=动共用工作树所有在飞改动". They ask if实测无活引用 + 只动ref, cost no longer. We need judge. Git branch -m only moves ref, doesn't touch index/worktree, except if branch checked out anywhere, it updates HEAD symref in that worktree. But if branch not checked out? It doesn't touch worktree. If branch is current? It updates HEAD (symref) in current worktree, but not files. Does that affect others' in-flight changes? If others have uncommitted changes in shared worktree on same branch, renaming branch while it's checked out in shared worktree: HEAD changes from refs/heads/old to refs/heads/new; worktree/index untouched. Their in-flight changes remain associated with same commit? Since HEAD now points to new branch at same commit. Their uncommitted changes remain. Does it disrupt? Not directly. But if their tooling expects branch name, maybe not if no active references. But if they later commit, commits go to renamed branch, same commit. If they run scripts based on branch name? User says no active code/scripts/config, hooks don't look. So cost likely not "动所有在飞改动". So previous conservative? Need answer: 对“改名”那条，成本更大不成立；上一轮保守了，至少把“共用工作树 dirty”错误外推为改名障碍。但仍有残余成本/风险：如果分支被任何 worktree 检出，`git branch -m` 会更新那个 worktree 的 HEAD symref；若有操作依赖旧名/远端跟踪/CI/PR/其他克隆，不在本机实测范围。 Also if branch has upstream config, rename may rename branch config? Actually `git branch -m` renames branch and its reflog; if branch has upstream, branch.<name>.remote/merge config? It may update? Let's recall: git branch -m updates config section? It might rename branch config. But not worktree. Also remote branch remains old unless push. If no active refs local, okay. But if branch name used by others outside repo, not scanned. Need conclusion: 改名可做，需满足：分支不要被除当前 worktree? Hmm.

Question Q2合并: `git branch -f master HEAD` only moves ref. It doesn't touch index/worktree. If master not checked out in any worktree, then dirty shared tree is not obstacle. Correct. But if master checked out, cannot force update? `git branch -f master HEAD` fails if master checked out? Actually `git branch -f <branch> <start>` refuses if branch checked out? It may update ref and not working tree, causing inconsistency; git protects? Let's recall: `git branch -f master HEAD` when master checked out in current worktree? You cannot force update the currently checked out branch? It says fatal: Cannot force update the branch 'master' checked out at ...? If branch is not checked out, okay. So condition master未被任何worktree检出 already covers. Dirty tree not obstacle. True.

But true criterion for merge: quality declaration. Need executable criteria. They mention 1615 commits, tests 2084 passed /1 failed data gap self-healing, guard red half day, can't claim all clean. Need decide if do. They want "那 1615 个提交是否都该进主线" = quality declaration. Need give executable criteria. What is merge semantics? They have `HEAD..master=0` means master is ancestor of HEAD? Wait `HEAD..master=0` means no commits in master not in HEAD. That means master behind HEAD, HEAD contains all master. To fast-forward master to HEAD (or branch -f master HEAD) advances master to current HEAD. The 1615 commits are those between old master and HEAD? Actually if HEAD..master=0, master is ancestor of HEAD, so moving master to HEAD adds 1615 commits from current branch into master. Need declare those 1615 commits should enter mainline. Since worktree dirty by others doesn't matter for ref move, but quality matters. Need executable criteria: 
- Scope: freeze master old sha and target HEAD sha; `git rev-list --count master..HEAD` = 1615.
- Verify target HEAD is exactly the commit being promoted; no uncommitted changes included (ref move doesn't include dirty). Dirty tree irrelevant.
- Quality gate: run tests on target HEAD in a clean temporary worktree (not shared dirty tree) to avoid contaminating others. Use `git worktree add --detach /tmp/verify HEAD` then run tests. Need not use shared tree. Criteria: all required tests green, or explicitly accepted known failure with owner, reason, expiry, self-heal evidence. They have 1 failed data gap self-heal. Need not require all tests pass if failure known and non-blocking? But quality declaration "都该进主线" requires each commit? Can't prove each individually. Use cumulative gate: target HEAD passes acceptance suite, plus no commit with bad message? More executable:
  1. `git rev-list --merges master..HEAD` maybe merge commits? 
  2. `git diff --check master..HEAD` for whitespace? Not quality.
  3. Run test suite on target HEAD in clean detached worktree: `git worktree add --detach /tmp/promote-verify HEAD && (cd /tmp/promote-verify && <test command>)`. Exit code must be 0. If known failure, have waiver record: failure id, command, evidence it's data gap self-healing, expected next green, owner, expiry. Without waiver, no.
  4. Guard history: ensure no red guard unacknowledged? They mention guard red half day. Need executable: check CI/guard status on target HEAD not just local? If CI unavailable, local test. But they said network partial. Need avoid "search not found = none". 
  5. For each commit? Too much. But "1615 commits all should enter mainline" is a batch statement. Executable: target HEAD's tree passes; the commits are linear? `git rev-list --count --merges master..HEAD` maybe if merges. If commits from others? Need owner sign-off? Since multiple people's uncommitted changes not included. But if commits are from multiple authors, integration owner/maintenance window. They said agent maintains, user authorized mechanism changes. But previous判定 says by current branch integrator/maintenance window, not arbitrary Agent global git. Now user says "人已给授权含允许改机制". Does that authorize Agent to do merge? Need not. Q2 asks真正的判据. We can say dirty not obstacle; real gates: (i) master not checked out; (ii) target HEAD frozen; (iii) ref move atomic; (iv) quality declaration signed by authorized integrator/maintenance window; (v) rollback record. If Agent is authorized as integrator, it can do. If not, no. But user likely wants Agent to decide. They said "一个 Agent 维护 · 人已给授权含允许改机制". Maybe Agent can do mechanism changes. But previous said not by arbitrary Agent. Need answer: If授权包含“作为集成者执行 ref-only 推进”，则可以；否则仍需维护窗口。 But maybe "允许改机制" not necessarily "允许合并". Need distinguish.

Need Q3顺序: If both doable. Rename first or merge first? Need think. Suppose rename branch? Which branch? They mention "改名" maybe renaming a branch to avoid腐烂. And merge master to HEAD? The branch? Could be current branch named something stale? They ask "改名会不会让 ref 名与 'master 是过时指针' 这件事混在一起？" Hmm. Need parse. There is branch `master` outdated pointer. There is another branch? "那个分支名" maybe current branch? The rename target maybe master? Wait: "改名" previous判定: "现在不改，收益=名字不腐烂，成本=动共用工作树所有在飞改动". They observed grep branch name 28 rows history docs. Hooks don't look branch name. `git branch -m` only moves ref. They ask Q1改名. Which branch? Could be renaming current branch? Maybe branch name is "master"? But then merge is about master? Let's infer: They have a branch (maybe `main`? or `master`?) and another `master` outdated pointer? They refer to `HEAD..master=0` and `master`未被任何 worktree检出. They want merge current branch into master? Actually `HEAD..master=0` means master is behind HEAD. They might want to update master to HEAD. The "改名" might be renaming some branch (maybe current branch named "wip" or "agent"?). They worry rename ref name与 "master 是过时指针"混在一起. If renaming current branch while master outdated, does it confuse? Maybe if rename `master`? Hmm.

Let's parse Chinese:
【场景】多人/多会话共用同一棵 git 工作树...
一、你上一轮的两条判定:
· **改名**：「**现在不改**，收益=名字不腐烂，成本=**动共用工作树所有在飞改动**，**成本更大**」✓
· **合并**：由「当前分支集成者/维护窗口」执行...
...
二、实测:
关于「改名」:
· 引用面实测: 全仓 grep 那个分支名 ⇒ 28行命中，全部是文档/账本/审计件里的历史快照（记录"当时"的分支名），没有一行活代码/脚本/配置
· 钩子不看分支名
· 而 `git branch -m` 的语义 = 只移动 ref 名（改 .git/refs/heads/… 的路径），不碰 index、不碰工作树
⇒ 所以「动到共用工作树上所有在飞改动」这一条，对【改名】似乎不成立 —— 是我理解错了吗？还是你的判据当时是保守的？请判。

So yes previous cost "动共用工作树所有在飞改动" for rename is wrong if branch not checked out? But if branch is checked out in shared worktree, `git branch -m` updates HEAD symref. It doesn't alter files. But if other sessions have in-flight changes, they are on same branch? If branch is current in shared worktree, rename changes branch name they are on. Their in-flight changes remain. Could it disrupt? If they have Git commands in progress? If a rebase/merge/cherry-pick is in progress, HEAD is detached? Actually during merge, HEAD still branch. Renaming branch during an in-progress operation might be bad? `git branch -m` may refuse if there is a merge? Not sure. If shared worktree has 4 uncommitted changes, no operation. But "所有在飞改动" could mean their work not committed; renaming branch doesn't touch them. So previous conservative. However, if other sessions refer to branch name in their mental model or shell prompt, not active code. But not hard cost. So answer: 你没错；上一轮对改名保守了/判据外推错。仍不能无限做：若该分支被任一 worktree 检出，重命名会改该 worktree 的 HEAD symref；若有人正在用旧名做未提交的 Git 操作（rebase/merge/push/CI）或仓外有引用，需先冻结/确认。但按你实测本地无活引用，这不是“动在飞改动”。

Q2: "共享树不 clean" 对只动 ref 路径本来不构成障碍. Correct. True criterion: target HEAD quality + integration authority + no checked out branch + rollback. Need executable. They mention `HEAD..master=0` and master not checked out. For `git branch -f master HEAD`, if master not checked out, it will succeed regardless dirty. Dirty tree irrelevant. But quality: Are 1615 commits all should enter mainline? Need define. We can propose:
- Freeze: `OLD_MASTER=$(git rev-parse master)`, `TARGET=$(git rev-parse HEAD)`, `git rev-list --count master..HEAD` = 1615.
- Clean verification: create detached worktree at TARGET, not shared dirty: `git worktree add --detach .git/verify-promote-$TARGET $TARGET`; run acceptance command there. This isolates from others.
- Test gate: Acceptance suite exit 0. If known red: must have waiver record with command, failure, class, evidence, owner, expiry; and it must not be in the acceptance path. For data gap self-healing: if failing test is not a gate or accepted by owner with expiry and auto-heal, can proceed. But cannot claim "all clean"; claim exactly: "TARGET passed acceptance suite; 1 known non-blocking data-gap failure waived by X until Y". If no waiver, don't move.
- Guard staleness: verify guard/CI result for TARGET, not for shared tree; if red/unrun, run in detached worktree. If cannot run due network, don't declare pass; either block or get explicit risk acceptance. They said guard red half day没人跑. Need executable: record last run on TARGET; if absent, run. If red, no.
- Authority: only integrator/maintenance window. If Agent is authorized, do; else request one-line authorization.
- Atomic ref update and rollback: Use `git update-ref refs/heads/master $TARGET $OLD_MASTER` (compare-and-swap) rather than `git branch -f`? Actually `git update-ref` with old value ensures no concurrent change. If master not checked out, no worktree. Record reflog. `git branch -f` also updates reflog but no CAS? It uses old? Could race. Use `git update-ref -m "promote: ..." refs/heads/master $TARGET $OLD_MASTER`. This is ref-only and atomic. If master checked out, don't.
- What about `HEAD..master=0`: ensure no new master commits: `git rev-parse master` still OLD before update, `git rev-list --count master..HEAD` = 1615, and `git merge-base --is-ancestor master HEAD`. CAS handles.

Q3顺序: If both doable. Need decide. Rename and merge order. If rename is of current branch (HEAD branch) and merge moves master to HEAD. If rename first, HEAD branch renamed. Then merge master to HEAD still works. If merge first, master points to old HEAD. Then rename current branch. Which is safer? They ask "改名会不会让 ref 名与 'master 是过时指针' 这件事混在一起？" Need give order. I think: 先合并 master，再改名。Reason: merge is quality-gated and uses current HEAD/target; renaming before merge changes the symbolic name of HEAD but not commit. It might confuse audit/records and reflogs: the commit range master..HEAD still same, but branch name in logs changes. Also if rename current branch, later merge references HEAD; okay. But if merge first, master becomes current; then rename old branch? Wait if current branch is not master, after `git branch -f master HEAD`, master points to same commit as HEAD. We do not checkout master. Current branch remains old name. Then rename old branch? That old branch becomes redundant? Hmm. If you merge current branch into master by fast-forwarding master to HEAD, then current branch and master point to same commit. If you then rename current branch to new name, you have master and new branch both at same commit. Is that desired? Maybe yes. If rename first, current branch new name, then master advanced. Same. Which order avoids confusion? If rename first, audit logs show merge from new branch name; docs historical snapshots unaffected. If merge first, audit logs show merge from old branch name, then rename. They ask "改名会不会让 ref 名与 'master 是过时指针' 这件事混在一起？" If you rename before merge, old branch name disappears; then you update master. The stale master issue remains separate. If you rename the branch that is ahead, then master still stale; not mixed. If you rename master? No, master not checked out. Hmm.

Maybe safer: 先做质量验证（在 detached worktree），然后先合并 ref（master -> TARGET），再做改名（如果改名对象不是 master 且不改变 TARGET）。 Or 先改名再合并? Need decide based on rollback. If rename first, rollback rename is simple `git branch -m new old` (if not checked out? if checked out, updates HEAD). If merge first, rollback master with `git update-ref refs/heads/master $OLD_MASTER $TARGET`. If later rename fails, merge already done. If merge fails, rename already done. Which order minimizes risk? Merge has quality gates and external semantic; rename has low risk. Usually do low-risk rename first? But if rename changes branch name used by merge records, maybe not. If audit/accounting records historical snapshots, not active. They want "先改名还是先合并？改名会不会让 ref 名与 'master 是过时指针' 这件事混在一起？" I think answer: 先合并，后改名。因为合并要声明的是 commit 质量，不是分支名；先改名会让审计/回退记录里出现新旧名，容易和 master 推进混成一团。先把 master 推进到已验证 TARGET（ref-only），并记录 OLD_MASTER/TARGET；再把不再被引用的旧分支名改成新名。改名必须在合并后重新确认没有新引用/没有 worktree 检出。 Alternatively, if rename target is current branch, after merge master and current branch both point same commit; renaming current branch means master remains. If you rename first, merge still fine. But audit logs: merge commit message could mention branch? `update-ref -m` message can include both. Hmm.

Need consider if rename branch is `master`? If renaming master, then merge cannot be to master? No. The "改名" branch likely current branch? They said `master` outdated pointer. The rename branch may be current branch? They mention hooks don't look branch name. If they rename current branch while it's checked out in shared tree, `git branch -m` updates HEAD symref. That doesn't touch worktree. If they merge master to HEAD before rename, then master points to same commit. If they rename current branch after, master remains a ref at same commit. If they rename before merge, master still outdated, then merge. Which is better? If rename current branch to new name, and then merge master to HEAD, the branch that was merged is new name. If audit records branch at merge time, new name. If docs historical snapshots say old name, no issue. Maybe order not critical. But they specifically ask "改名会不会让 ref 名与 'master 是过时指针' 这件事混在一起？" To avoid mixing, do merge first, because after merge master is no longer stale; then rename is purely cosmetic. If rename first, while master is still stale, you have new branch name and master still stale; if something audits, it may confuse which branch should be master. So answer: 先合并，后改名。 Or if rename is of master itself? No, master not checked out, but renaming master to something? Then merge? Hmm.

Need Q4: 审计重跑谁做. They ask three options. Need judge. Given confirmation bias, independent context better. But if no independent agent? Need executable. (b) 派独立上下文分身做，授权推翻我。 Criteria for (a) self-rerun qualified: only if self doesn't know expected conclusion? Impossible if same context? Could use blinding: redact expected outcome, use pre-registered pass/fail criteria, raw probes, hash-locked artifacts, independent verifier can audit. But if you already know expected "可闭", confirmation bias remains. They ask "什么条件下，我自己重跑才算合格？若永远不合格，请直说". We can say: 默认不合格。合格条件必须满足全部：
1. 先冻结判据与原始 probe 输出，⛔不得在跑后改 class/verdict/action；
2. 期望结论不在本轮上下文中可见（清空/新建会话，只给原始仓库与提问模板，不给“可闭”假设）；
3. 所有 probe 命令可重放且输出存证；结论必须由 probe_out 机械映射到 verdict，存在反例清单；
4. 有独立检查者对最终记录做抽样重放/签名；若没有第4，仍不合格。
实际上第2+4等于独立上下文。所以推荐 (b)。 If (b) unavailable, (c): 由人/另一个会话按预注册脚本执行，你只提供仓库，不提供期望结论。 If no independent, block: 标记未复核，不能闭。 Not "我自己重跑" unless conditions.

Need Q5: 假条件: What observation would prove "按你判的做" wrong? Need give concrete falsifiers:
- 改名：发现旧分支名仍被活代码/脚本/配置/CI/远端/其他 worktree/其他 clone 使用；或 `git branch -m` 后其他会话的 HEAD 变 detached/ref 丢失；或重命名后有人 push 到旧名/新名失败；或 reflog/audit 不可逆。
- 合并：发现 TARGET 不在 `HEAD`? Or master..HEAD count not 1615? Or master actually checked out? Or update-ref 后 master 指向 TARGET 导致某些测试/构建在 master 上失败；或 1615 提交中包含未授权/未审核的提交；或 known failure 是阻断性不是数据缺口，不自愈；或回退后无法恢复 OLD_MASTER？ But false condition: "按你判的做"= dirty not obstacle, merge allowed if quality. Observation proving wrong: dirty shared tree actually matters because some tooling reads worktree and branch ref together; or `git update-ref` while shared dirty caused other sessions' commits to go to master? Wait if master not checked out, dirty tree on other branch, moving master doesn't affect their commits. Unless they run `git push origin HEAD:master`? Not from ref move. 
- For Q2 criterion: If after ref move, `git status` in shared worktree changed, or others' in-flight changes lost, or commits are attributed to master unexpectedly, then wrong.
- For Q4: If independent verifier finds a counterexample/不一致 in audit record; or the "data gap" failure doesn't self-heal, or guard red remains after promotion; then wrong.

Need also answer共同约束: no silent downgrade, no造数. Need maybe mention evidence strength. Final should be structured by Q1-Q5, concise. Desired oververbosity 5. Need direct conclusions and executable shapes. Could include commands. Must not长篇推理. We can provide bullet list.

Need ensure correct git commands. Let's design exact shapes.

Rename:
- Preconditions:
  - `OLD=<branch>; NEW=<branch>`
  - `git worktree list --porcelain` parse; if OLD checked out in a worktree, decide: if it's the shared tree and people are working, `git branch -m` will update that worktree's HEAD symref. Not touching files. But should freeze shell prompts/CI? To be safe, run from the worktree that has OLD checked out? Actually if branch is checked out in another worktree, `git branch -m` may refuse if not from that worktree. Need command: `git branch -m OLD NEW` may fail if OLD checked out in another worktree. If OLD checked out in current worktree, works. If OLD not checked out, works. Need mention: If `OLD` is checked out, rename must be done from that worktree or with `git worktree`? Let's recall exact: If you try to rename a branch that is checked out in another worktree, Git says: "fatal: cannot rename branch 'old' while it is checked out in worktree at ..." Hmm. Actually to rename a branch checked out in another worktree, you can do `git -C <worktree> branch -m old new`? So condition: execute in the worktree that has OLD checked out, or if not checked out, anywhere. If OLD is current HEAD in shared tree, `git branch -m OLD NEW` from shared tree updates HEAD symref. Does not touch index/worktree. But if other sessions have uncommitted changes, they are now on NEW branch. That is a semantic change; but no files changed. If they have scripts using `git symbolic-ref --short HEAD`, they'll see new. But no active code. 
- Rollback: `git branch -m NEW OLD` from same worktree (if checked out) or anywhere. Record old/new. If checked out, also updates HEAD symref back. If any remote branch? Rename local only. If you pushed new? Not in shape. 
- Commands:
```
OLD=...; NEW=...
git rev-parse --verify refs/heads/$OLD
git worktree list --porcelain | grep -F "branch refs/heads/$OLD"  # know checked out
git branch -m "$OLD" "$NEW"
git rev-parse --verify refs/heads/$NEW
# rollback
git branch -m "$NEW" "$OLD"
```
But if branch checked out in another worktree, need `git -C <path> branch -m OLD NEW`. Could include.

Merge:
- Preconditions:
```
OLD=$(git rev-parse master)
TARGET=$(git rev-parse HEAD)
test "$(git rev-list --count master..HEAD)" = 1615
git merge-base --is-ancestor master HEAD
! git worktree list --porcelain | awk '/^branch refs\/heads\/master$/{found=1} END{exit !found}'
```
Need verify master not checked out. Actually `git worktree list --porcelain` output has `branch refs/heads/master` for each. Use `git for-each-ref --format='%(refname)' refs/heads/master`? That doesn't tell worktree. Use `git worktree list --porcelain | grep -q '^branch refs/heads/master$'`; if found, fail.
- Verification in clean temp worktree:
```
git worktree add --detach /tmp/promote-verify-$TARGET $TARGET
(cd /tmp/promote-verify-$TARGET && <acceptance command>)
```
Need remove after: `git worktree remove /tmp/...`
- Quality waiver if 1 failed:
  - Record: failure ID, command, output, class=data gap, self-heal evidence, owner, expiry. If not in acceptance gate or owner waives, proceed. But "不能声称 clean"; claim exact.
- Ref move:
```
git update-ref -m "promote master to $TARGET (was $OLD); acceptance: ..." refs/heads/master $TARGET $OLD
```
This is CAS; only moves ref. If dirty shared tree, no effect. 
- Rollback:
```
git update-ref -m "rollback master to $OLD" refs/heads/master $OLD $TARGET
```
Need if someone advanced master in meantime, CAS fails; don't blow away. Or `git branch -f master $OLD`? Use update-ref with old TARGET to avoid clobbering. If rollback after new commits on master, need explicit.
- Post-check:
```
git rev-parse master == TARGET
git worktree list ...
git status --porcelain  # unchanged? Actually shared tree status compared before/after hash. Record before and after; must be identical.
```
- Order: If both: 先合并，后改名. Steps:
  1. Freeze OLD_MASTER, TARGET, dirty status hash.
  2. Verify in detached worktree; get acceptance/waiver.
  3. `git update-ref` master -> TARGET with CAS.
  4. Verify master==TARGET; shared tree status unchanged; no worktree has master checked out.
  5. Rename old branch -> new branch (if still desired). If rename target is current branch, execute from its worktree.
  6. Record rollback: reverse rename, then update-ref master OLD_MASTER (if still at TARGET).
Why merge first? Because rename changes name but not commit; after master updated, stale master issue closed, rename is pure metadata. If you rename first, audit/rollback has two variables while master still stale. But if rename target is master? Then order impossible? We assume rename not master. Could state if rename object is master itself, do not rename master in same window; first promote master, then separate rename of stale pointer? Hmm.

Q4 audit rerun:
- Recommendation (b): independent context. Shape:
  - Spawn fresh agent/session. Give: repo path, read-only? Actually audit may need run commands. Give no expected verdict, no prior conclusion. Give probe template and pre-registered classes. Authorize it to return "不可闭" or "推翻". It writes artifact. You (main) don't edit its verdict; only append your response.
  - If (b) impossible, use (c): human or another tool with no context, same protocol. If neither, mark "未复核，不可闭" not (a).
- Criteria for (a) self-rerun qualified: list. But they ask "什么条件下，'我自己重跑'才算合格？（若永远不合格，请直说）". We can say "在同一上下文里，永远不合格。" Because confirmation bias. "若清空上下文并满足预注册+无可期望结论+独立抽样复核，那时已经等价于 (b)/(c)，不是(a)." This is direct. But maybe "我自己重跑" can be合格 if no expected conclusion? If you are the one who knows expected, not. So direct: 在你知道期望结论的前提下，永远不合格。 Good.

Q5 假条件:
- List observations:
  1. Rename: 发现旧名被仓外/远端/CI/其他 worktree/其他 clone 活引用，或 rename 后某会话 HEAD 丢失/操作失败，或需要回退但旧名被占用无法恢复。
  2. Merge: `git worktree list` 显示 master 被检出；`git rev-list --count master..HEAD` ≠ 1615；`update-ref` 后 shared `git status` 或其他会话未提交内容发生变化；TARGET 在 clean worktree 的验收失败且无有效 waiver；那条红不是数据缺口/不自愈/在验收通路；master 推进后主线构建/测试变红；回退 CAS 失败。
  3. Audit: 独立复核发现 probe_out 与 verdict 不一致，或存在反例 class 不是可闭，或"数据缺口"无自愈证据。
- If any happens, my judgment wrong.

Need also maybe mention "改名成本更大" conclusion: "不成立；上一轮保守了/判据错"。 Must not和稀泥. We can say: 对“改名”，我上一轮保守了；把 dirty worktree 错误当成 rename 的障碍。 But maybe there is nuance: `git branch -m` can update HEAD if checked out, so not entirely no effect. But cost is not "动在飞改动". So direct.

For Q2: "共享树不 clean"对只动ref路径不构成障碍。 Yes. But "真正的判据" = 质量声明 + 权限 + 非检出 + CAS。 Need mention if master not checked out. If master checked out, `update-ref` would desync worktree/index; but they have not checked out. If it were checked out, even ref-only is not safe. 
Also if shared tree dirty but master not checked out, moving master doesn't affect dirty. So correct.

Potential issue: `git update-ref refs/heads/master $TARGET $OLD` while shared worktree has dirty changes on another branch. Does it update reflog? Yes. It only moves ref. It doesn't touch index/worktree. Good.

Need maybe include exact "可执行判据" for merge as a checklist:
```
OLD=$(git rev-parse master)
TARGET=$(git rev-parse HEAD)
git merge-base --is-ancestor "$OLD" "$TARGET"
test "$(git rev-list --count "$OLD".."$TARGET")" = 1615
! git worktree list --porcelain | grep -qx 'branch refs/heads/master'
before=$(git status --porcelain=v1 | sha256sum)
git worktree add --detach /tmp/verify "$TARGET"
(cd /tmp/verify && <ACCEPT_CMD>); rc=$?
git worktree remove /tmp/verify
# if rc != 0: require waiver file with fields...
git update-ref -m "promote master $OLD->$TARGET" refs/heads/master "$TARGET" "$OLD"
after=$(git status --porcelain=v1 | sha256sum)
test "$before" = "$after"
```
Need note `git status --porcelain` in shared tree may include untracked; hashing order stable? Git status order stable. But no need exact command maybe.

Need decide if we should say "合并可做" or "满足质量声明才可做". They have 1 failed data gap. Is that acceptable? They ask "若两件都可做：顺序". We can say "合并是否可做不取决于 dirty；取决于质量声明。按你给的事实：测试 2084 passed/1 failed，若该失败有 owner 签署的 waiver 且非验收通路，则可做；否则不可做。不要因为 dirty 不做，也不要因为 dirty 不做而误以为质量已过关。" That's nuanced and executable. They want direct. Maybe: "合并：ref 层面可做；质量层面取决于 waiver。没有 waiver 就不做。" 
They mention guard red半天没人跑. That suggests they cannot claim tests green. They have 1 failed data gap. They also mention "本仓守卫曾红了半天没人跑（同晚 3 次）". This is a process risk. Need incorporate: require guard result tied to TARGET and timestamp, not "之前绿过". If guard unrun on TARGET, run it in detached worktree. If cannot run due network, no promotion unless explicit risk acceptance. They said network partial; maybe guard needs network? If so, don't write "没有失败" from inability. Need: record "未验证" and block/waiver.

Q1 detail: "引用面实测 28行全是历史快照". Does that mean no active references. Good. But if branch name appears in docs/accounting/audit historical snapshots, renaming branch does not rewrite them. That's fine; they should remain historical. If you later grep, old name still appears in history; that's not active. Need maybe mention: 历史快照不应改；改名后新增文档要用新名。 
"钩子不看分支名" means hooks unaffected. 
`git branch -m` doesn't touch index/worktree. But if branch is checked out, it updates HEAD symref in that worktree. That is not in-flight changes. So previous cost invalid. 
Could there be issue with remote tracking? If branch has upstream, `git branch -m` will update branch config? Let's check: `git branch -m old new` when branch has upstream: It moves branch and renames branch config. Does it update remote-tracking? I think it renames `branch.old.remote` to `branch.new.remote` and `branch.old.merge` to `branch.new.merge`? Actually Git 2.30? Let's verify memory: `git branch -m` "With a -m or -M option, <oldbranch> will be renamed to <newbranch>. If <oldbranch> had a corresponding reflog, it is renamed... If <oldbranch> has a remote-tracking branch, it is removed? Wait." Hmm. `git branch -m` does not rename remote-tracking branch. It may update branch config to point to new branch? Let's recall: If branch has upstream `origin/foo`, after rename to bar, `git status` may still say "Your branch is up to date with 'origin/foo'." I think it keeps upstream. It may not update config name? Actually branch config section `[branch "old"]` remains? Let's test mentally: `git branch -m old new` moves ref and reflog. It probably also renames branch config section from old to new to keep upstream. So config changes. But user said no active config references? Wait they grepped branch name in repo, not .git config. If branch name appears in `.git/config` as branch.old.remote, that is active config. They said "没有一行是活代码/脚本/配置" but grep全仓 maybe not .git? Usually grep -R in worktree excludes .git. Branch config is in .git/config. So they might have missed active config. Need mention: 引用面实测未覆盖 `.git/config` 的 `branch.<old>.remote/.merge`、remote-tracking、CI/远端 PR、其他 clone/worktree 的 shell/IDE。`git branch -m` 会处理本地 branch config? Need not. But to be rigorous: check `git config --get-regexp '^branch\.OLD\.'`. If present, rename will move/keep? It may update. Still local. Also upstream remote branch name remains old; if you push, may need `git push -u`. But no active code.
Thus Q1: previous cost "动共用工作树所有在飞改动"不成立. But there may be cost: if old branch checked out, all sessions' HEAD symbolic ref changes; if they use old name in commands/CI, break. Since no active refs in repo, cost low. So "上一轮保守了" but not "零成本". Direct.

Need maybe answer "是我理解错了吗？" No,你理解对；我上一轮保守。 But maybe "成本更大" still holds if branch is checked out and others are mid-operation? `git branch -m` during rebase? If branch checked out and merge/rebase in progress, renaming could confuse. But they said 4 uncommitted entries, not mid-operation. So if no in-progress operation, okay. Need add condition: check no `rebase-merge/rebase-apply/MERGE_HEAD/CHERRY_PICK_HEAD` in shared tree. If in-progress, don't rename. That is an executable condition. Good.

Q2: "共享树不 clean" for ref-only not obstacle. But if master not checked out. If master checked out, then ref-only would desync checked-out branch; Git may refuse. They already verified. True criterion: quality declaration. Need maybe mention "那 1615 提交是否都该进主线" cannot be mechanically proven by tests alone. But executable replacement:
- 冻结范围：`OLD_MASTER..TARGET` exactly 1615 commits, target tree hash.
- 验收：在 detached worktree 运行 acceptance suite. 
- 例外：每条红必须有 waiver: `id, command, output, class, owner, expiry, self-heal evidence`. 无 waiver -> 不推进。
- 权限：授权集成者。 
- 原子+CAS：`git update-ref`.
- 回退：`update-ref` back.
- 不宣称 clean beyond evidence: e.g., "TARGET 通过验收；1 known data-gap waiver by X until Y." This respects措辞强度.

Q3 order: Let's craft:
"先合并，后改名。改名只动 ref 名，不改变 TARGET；合并要锁 OLD_MASTER/TARGET。先改名会让回退记录里同时有旧名/新名/旧 master，混淆审计。"
Steps:
1. 记录 `OLD_MASTER`, `TARGET`, `OLD_BRANCH`, `NEW_BRANCH`, before status hash.
2. 在 detached worktree 验证 TARGET. 
3. 合并：`git update-ref refs/heads/master $TARGET $OLD_MASTER`.
4. 验证：`git rev-parse master=$TARGET`; shared status hash unchanged; master not checked out.
5. 改名：`git branch -m OLD_BRANCH NEW_BRANCH` (from worktree that has it, if checked out; no in-progress op).
6. 验证：`git rev-parse NEW_BRANCH=$TARGET` (if old branch at TARGET); old ref absent; shared status unchanged.
Rollback:
- 改名回退：`git branch -m NEW_BRANCH OLD_BRANCH`.
- 合并回退：`git update-ref refs/heads/master $OLD_MASTER $TARGET` (only if master still $TARGET; if not, stop and restore explicitly).
Order of rollback: reverse order: 先撤改名，再撤 master. But if master update is independent, could rollback master first? Since rename doesn't affect master. But reverse order is safe.
Need note if OLD_BRANCH == current branch, rename changes HEAD symref; rollback same. If OLD_BRANCH is master? Then don't rename master as part of merge? Hmm.

Q4: 
"推荐 (b)。"
Shape: fresh context, no expected verdict, authorize overturn, read raw repo, run probes, output record. Main agent only appends, doesn't edit. 
Criteria for (a): "在你知道期望结论的前提下，永远不合格。" If you clear context and pre-register and independent sample, then it's (b)/(c). So direct.

Q5:
List falsifiers. Maybe 4 bullets. 
- 改名: old name active outside scanned scope (remote/CI/other clone), or in-progress operation breaks, or HEAD symref lost.
- 合并: master checked out, CAS fails, shared status changes, acceptance fails without valid waiver, failure not self-heal/blocking, post-promotion mainline red.
- 审计: independent rerun finds verdict not supported by probe_out, or counterexample.
If any observed, my conclusion wrong.

Need ensure final not too long. Desired oververbosity 5. We can format Q1-Q5. Maybe start with "直接结论：Q1 我上一轮保守了；Q2 是；Q3 先合并后改名；Q4 选 b；Q5 假条件如下。" Then details. That satisfies "直接给结论与可执行形状，不要长篇推理."

Need maybe mention "共同约束" compliance: "无静默降级：不能跑的 guard 标未验证，不写成通过；不造数：所有数字来自命令。" Could include at end. But not necessary.

Let's think about exact git semantics further to avoid errors.

`git branch -m` and worktree: Suppose OLD branch is checked out in another worktree. Can you rename from current worktree? I need know. From git docs: "If <oldbranch> is checked out in a worktree, it can only be renamed from that worktree." Actually `git branch -m` refuses if the branch is checked out in another worktree. So command shape should include: if `git worktree list --porcelain` shows OLD checked out at path P, run `git -C P branch -m OLD NEW`. If OLD is current branch in shared tree, run there. If not checked out, any location. This is important. Also if branch is checked out, `git branch -m` updates HEAD in that worktree. It does not touch index/worktree. So okay.

`git update-ref` with master not checked out. If master not checked out, safe. If master is checked out in a worktree, `git update-ref` would move ref but worktree HEAD would still point to master and now see different commit? Actually if master checked out, HEAD symref refs/heads/master. If you update master ref to TARGET while worktree at old commit, the worktree's index/worktree remain old, but HEAD resolves to TARGET. `git status` would show massive diffs. So unsafe. Thus condition master not checked out is critical. They verified.

`git branch -f master HEAD` if master not checked out: It moves ref and reflog. But `git update-ref` with old value is better for CAS. User asked `git branch -f` semantics. We can say "对，只动 ref；但用 `update-ref` 带旧值，别用裸 `-f` 防并发."

Quality waiver: They mention test 2084 passed / 1 failed (data gap self-heals). Is that enough? We can say "如果该失败不在验收通路且 owner 书面 waiver 到自愈日期，则可推进；否则不可。不要把它写成 clean." But they said "本仓守卫曾红了半天没人跑（同晚 3 次）" indicates guard may not have run. Need require guard run on TARGET. If guard red? They said same night 3 times? Maybe guard red due data gap? Need not.

"审计重跑" Q4: They ask "三选一：(a) 我自己做（我有确认偏误）· (b) 派一个独立上下文的分身做（它不知道期望结论，且我会授权它推翻我）· (c) 别的". We answer b. But "别的" could be "独立上下文分身 + 预注册 + 人类签字". But b is enough. 
Criteria for a: "若永远不合格，请直说." Direct: "同一上下文里，永远不合格。清空上下文后就不是 a 了." Good.

Need maybe mention "K1/审计重跑" is not a command; independent复核 process. So b should be given raw probes and no expected conclusion. It should return structured record with probe/probe_out/class/verdict/action/why. Main agent doesn't edit. If it says不可闭, close only if user accepts? Actually "授权它推翻我" means if it overturns, you accept. Good.

Q5 false conditions: Need maybe phrase "什么观察会证明「按你判的做」是错的？" We can say:
- For Q1: 若 `git branch -m` 后 shared worktree 的 `git status --porcelain` 变化、其他会话未提交改动丢失/冲突、或旧名在 CI/远端/其他 clone 仍被活引用导致操作失败。 Then my "cost不成立" wrong.
- For Q2: 若 `update-ref` 后 shared status 变化、master 被检出、CAS 失败、或目标提交验收失败且 waiver 无效。 Then my "dirty不是障碍/可推进" wrong.
- For Q4: 若独立复核发现 probe_out 不支持 verdict，或存在未列反例。 Then "选 b 可闭" wrong? Actually if independent finds issues, then audit not closeable.
Maybe enough.

Need maybe include "可执行形状" in each.

Let's draft final:

```
结论：
Q1 我上一轮保守了。对改名，dirty worktree 不是成本来源。真正残余：若旧分支被某 worktree 检出，rename 会改该 worktree 的 HEAD symref；需从该 worktree 执行，且无 rebase/merge/cherry-pick 在飞。执行：
OLD=...; NEW=...
git config --get-regexp "^branch\.$OLD\." # 检查本地 branch config
git worktree list --porcelain | grep ...
git -C <持有OLD的worktree或当前> branch -m "$OLD" "$NEW"
撤：git -C ... branch -m "$NEW" "$OLD"
```
But if OLD not checked out, `git branch -m OLD NEW` anywhere. If checked out in multiple? A branch can only be checked out in one worktree. If none, anywhere. 
Need mention "全仓 grep 未覆盖 .git/config、远端、CI、其他 clone；这些是残余检查项." Good.

Q2:
```
Q2 是。dirty 对 ref-only 不构成障碍。真正判据=质量声明+权限+非检出+CAS。
可执行：
OLD=$(git rev-parse master); TARGET=$(git rev-parse HEAD)
git merge-base --is-ancestor $OLD $TARGET
test $(git rev-list --count $OLD..$TARGET) = 1615
! git worktree list --porcelain | grep -qx 'branch refs/heads/master'
git worktree add --detach /tmp/verify $TARGET
(cd /tmp/verify && <ACCEPT_CMD>)
# rc=0 或 1 failed 有 waiver: id/command/output/class/owner/expiry/self-heal
git update-ref -m ... refs/heads/master $TARGET $OLD
# post: master==TARGET; shared status hash unchanged
```
撤：`git update-ref refs/heads/master $OLD $TARGET`.
"若 waiver 缺失，不推进；不能把未跑/网络不通写成通过."

Q3:
```
先合并，后改名。合并改变 master 语义；改名纯元数据。先改名会让回退/审计同时带旧名新名和旧master。
步骤：记录 OLD_MASTER/TARGET/OLD_BRANCH/NEW_BRANCH/status_hash -> 验证 -> update-ref master -> 验证 -> branch -m -> 验证。
回退逆序：先 branch -m NEW OLD，再 update-ref master OLD_MASTER TARGET（仅 master 仍 TARGET）。
```

Q4:
```
选 (b)。独立上下文分身，不给期望结论，授权推翻你。你只提供仓库和预注册 probe 模板，不编辑它的 verdict。
(a) 在你知道期望结论的前提下，永远不合格。若清空上下文、预注册、独立抽样，则已等价于 b/c。
(c) 无独立上下文时：人/另一会话按同一协议做；否则标“未复核，不可闭”。
```

Q5:
```
假条件：
1 改名后 shared status 变化/他人未提交丢失/旧名在远端CI其他clone活引用/有 rebase 等 in-progress 被破坏。
2 合并时 master 被检出、CAS失败、shared status 变化、验收失败无有效 waiver、红在通路且不自愈、推进后主线红。
3 独立复核发现 probe_out 不支持 verdict 或反例。
出现任一，我的判断错。
```

Need maybe mention "改名会不会让 ref 名与 master 过时指针混在一起？" In Q3: "先合并后改名，就是为了不让它们混。改名后 master 已经不再过时；改名只影响旧分支名。" If rename target is master? Hmm. Add: "若‘改名’对象就是 master，则别和推进同窗做；先推进 master，改名另开窗口。" Good.

Need maybe mention "成本更大" exactly: "Q1：不成立；我上一轮保守了。更精确：dirty 不是障碍，但 rename 不是绝对零操作——若 OLD 被检出，会改该 worktree 的 HEAD symref；这是你要告知在飞会话的唯一语义变化，不是改文件。" This is balanced. But user asked "若不成立，请直说「我上一轮保守了」". We can quote. Good.

Need ensure no "长篇推理". The final can be ~1000-1500 Chinese chars. Desired oververbosity 5. Maybe around 1200 words? We need be concise. We can use bullets. Let's final with headings.

Need maybe include commands with placeholders. Avoid too long. But commands are executable shape. Good.

Let's ensure no unsupported claims:
- `git branch -m` updates HEAD symref if branch checked out. Yes.
- If branch checked out in another worktree, must run from that worktree. I think yes. If wrong, command might fail; but we say "从持有 OLD 的 worktree 执行". That's safe.
- `git update-ref` with old value CAS. Yes.
- `git worktree add --detach /tmp/verify $TARGET` then remove. Yes.
- `git worktree list --porcelain | grep -qx 'branch refs/heads/master'` — output line is `branch refs/heads/master`? Let's verify `git worktree list --porcelain` output:
```
worktree /path
HEAD abc
branch refs/heads/main
```
Yes `branch refs/heads/main`. So grep -qx works.
- `git rev-list --count $OLD..$TARGET` = 1615. If old master and target. Yes.
- `git merge-base --is-ancestor $OLD $TARGET`. Yes.

Quality waiver: They have 1 failed data gap. Need say "如果它不是 acceptance gate 或有 owner waiver 到自愈日期". Good.

"守卫曾红了半天没人跑" -> require "guard run tied to TARGET; unrun = 未验证，阻塞或书面风险接受." Add in Q2.

"措辞强度不得超过证据强度" -> "结论只能写：TARGET 通过验收；1 条 data-gap 失败由 X waiver 到 Y。不能写 master clean." Good. Add.

"不造数" -> "所有数字用命令生成." Good.

Maybe final:

```
直接结论：Q1 我上一轮保守了；Q2 是；Q3 先合并后改名；Q4 选 b；Q5 假条件如下。
```
Then details.

Need answer "Q1 若成立，请指出我漏了什么；若不成立，请直说". We say "不成立；我上一轮保守了。你漏了？ No, I missed. 残余检查：.git/config、远端/CI/其他clone；若 OLD 被检出，HEAD symref 会变；in-progress git op 不应 rename." Good.

Q2 "我猜是质量声明" confirm: "对，核心是质量声明，不是 clean." Good.

Q3 "改名会不会让 ref 名与 master 是过时指针混在一起？" Answer: "先合并就不会；先改名会混。若改名对象就是 master，另开窗口." Good.

Q4 "谁该做" Answer: b. "什么条件下我自己重跑才算合格？永远不合格 if knows expected; else equivalent b/c." Good.

Q5 "为假条件" list.

Let's final.
