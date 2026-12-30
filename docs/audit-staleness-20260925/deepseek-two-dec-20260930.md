# DeepSeek 咨询（2026-09-30 · 第三十六轮）：**两件待裁**

> ⚠ 提问已**抽象化**（⛔ 不含凭据、⛔ 不含用户数据）。
> ⚠ 用户本轮逐字：「…**决策最优后执行。（我授权）**」⇒ 两件是**人点名授权我判的** ✓
> ⚠ **我喂它的全是实测**（⛔ 非推断）。

## 我的提问（全文）

> ⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。⛔ 不接受「都对」—— 有错就直说哪条错、错在哪。
> 
> 【背景】单人-单机系统，一个 Agent 维护。⭐ 人本轮逐字授权：「**遇到待裁决、设计、决策等问题，
> 你先分析思考…最终结合你的深度思考，决策最优后执行。（我授权）**」⇒ ⭐ **这两件是【人点名授权我判的】** ✓
> ⚠ 而本仓有一条常设状态：**`MODE=MECH_FROZEN`** —— **机制变更须由解冻事件驱动**
> （⭐ 三类解冻：① 人类明确指令 ② 可复现的任务阻塞 ③ 安全/数据一致性/错误落盘事故）✓
> 
> ════ 决策一：「债型病害」要不要立判据 / 立条目 ════
> 
> **病史（全部实测）**：⭐ 默认分支曾经落后 **169** 个提交，活全停在一个**侧枝**上，而枝名叫
> `nightly/20260922-fixes` 却装着 **8 天**的活 ⇒ ⭐ **债在【线性增长】**：169 → 231 → 522 → 699 → **1591 → 1618** ✓
> ⚠ 后来处理：把默认分支快进到当时的 HEAD + 枝名改成**语义名** `develop` ✓
> 
> **⭐ 我判过的判据（已撤销）**：⭐ 第 ④ 条曾是「**债不增长**」—— 判法是「对每个已闭条目的 `close_commit`
> 断言它是 `master` 的祖先」⇒ ⚠ 被外部复核判**二元都坏**：① **不可满足**（`close_commit` 字段全仓 **0 个实例**）
> ② **改挂 `develop` 则恒真** ✓ ⇒ ⭐ **已撤销**，只留 ①②③：① 分支名不含日期 ② `HEAD..master == 0`
> ③ 「`master` 落后」登记为**非验收项** ✓
> 
> **⭐⭐ 本轮我新量到的事实（⭐ 这是关键）**：
> · 本地**只有 2 个分支**：`develop`（HEAD）与 `master` ✓
> · `master` **落后 develop 39 / 领先 0** ⇒ ⭐ 它是 `develop` 的**纯祖先** ✓
> · **事故当时与今天的拓扑【同形】**：事故时 `master` 是 `nightly` 的纯祖先（`nightly..master` = **0**）；
>   今天 `master` 是 `develop` 的纯祖先（`develop..master` = **0**）✓
>   ⇒ ⭐⭐ **差的只是【名字】与【落后的天数】，⛔ 不是拓扑** ✓
> · ⭐ 我试了三种静态不变量的形状，**三种都在事故时【不响】或今天【误报】**：
>   (a) 「没有分支含集成线所无的提交」（`线..b == 0`）⇒ ⭐ 事故时**不响**（`nightly..master` = 0）✓
>   (b) 「分支数 = 2 且 master 是 develop 的祖先」⇒ ⭐ 事故时**也成立**（当时也是 2 个分支）✓
>   (c) 反过来拿 `master` 当基准 ⇒ ⭐ **今天会误报**（`master..develop` = 39，而那是**预期**的）✓
> · ⭐ **另发现**：本仓**已有一条兄弟守卫** `scripts/check_pending.py:448 check_deploy_staleness`
>   —— 它守的是「**跑着的那份代码是不是最新的**」，⭐ 而它的 docstring `:462` 逐字写着
>   「**代码改动一直是靠「崩溃/冻结」顺带部署的**…⇒ **这条顺带路径会被削掉，而没有任何东西补上**」
>   ⇒ ⭐ 即：**同一个家族的病**（「看起来在工作」），而它守的是**后果**，⛔ 不是**成因** ✓
> · ⚠ **我体感**：事故的成因（**活停在侧枝上没人集成**）今天**找不到** —— ⭐ 因为**没有侧枝**，
>   且「一条分支持续用 + 语义名」这个约定下**活按构造就落在集成线上** ✓
> 
> **我的倾向**：⭐ **不立新判据、⛔ 不新建闸** —— 理由：① **它不可静态表达**（上面三种形状都坏）
> ② **放宽/收紧都无据**（事故态与健康态同形）③ 本仓 **`MECH_FROZEN`** ⇒ 新建闸须另一次解冻
> ⇒ ⭐ **处置**：**把它作为「已知无守卫的一族」记下来**，⭐ **并给一条【可复跑的手核命令】**
> （🌰 「逐个本地分支问 `其含集成线所无的提交吗`」）写进条目，⚠ 而不是每条提交都跑一遍 ✓
> 
> **请判**：
> 【Q1】⭐ 我这个倾向对不对？⚠ **若你认为该立，请给一个【在事故时会响、且今天不误报】的形状** ✓
> 【Q2】⚠ **有没有第四种形状是我没想到的**？（⭐ 提示：我怀疑答案在**「名字/角色」**那一层 ——
>   而闸看不见名字；⚠ 若你也这么认为，请直说「**这族病只能靠约定 + 人核，⛔ 不适合做闸**」）✓
> 【Q3】⭐ 那条**兄弟守卫**（部署新鲜度）与这族病的关系，我该怎么写才不会让下一个人误以为「已有人守」？✓
> 
> ════ 决策二：研报正文要不要【归档】════
> 
> **事实（实测）**：
> · 一条判据要求「对 6 个指定来源，产出**正文**或一条写明原因的**拿不到**」✓
> · ⭐ 现有判决：**4 条 `ok`（拿到全文）· 1 条 `blocked`（页面自陈摘要）· 1 条【未核】** ✓
> · ⛔⛔ **而那 4 条 `ok` 的依据，只剩「一次【在线抓取】」** —— ⭐ 实测：
>   · 落盘目录 `docs/gf-quant-articles/` **存在**（2 个文件）⚠ 而它在 `.gitignore:179` ⇒ **被跟踪的正文 = 0** ✓
>   · 抓到的原始 HTML 在 `logs/tmp/_S*.html`（**425 KB**）⚠ 而 `logs/` **也被 ignore** ✓
>   ⇒ ⭐ **库里没有任何一份可复核的正文** ✓
> · ⚠ **同一个源【曾被 403】**（有留底的历史记录），也有过一次「某天可读 ≠ 一直可读」的翻转 ✓
> · ⚠ 而那批内容**是券商研究报告的第三方转载**（署名作者、含分析师姓名与邮箱）✓
> 
> **我的倾向（⭐ 请批判）**：
> · ⭐ **不进 git** —— ⚠ 理由：① **版权**（那是别人的研报全文）② 它会**污染仓的 diff 面**
>   ③ 本仓**已有**给批量数据用的数据目录（`<EXCLUDED_DATA_ROOT>/`）⇒ ⭐ **按已有模式走** ✓
> · ⭐ **进【数据目录】并纳入备份面**：⭐ 让「可复核」变成「**有一份不依赖网络会话的副本**」✓
> · ⚠ 而**判据的入口**（那支分类器）**仍会重新在线抓** —— ⭐ 这没问题：⭐ **它抓的是【现在】，
>   而归档的是【上次看到的那一份】** ⇒ ⭐ 两者都要，⛔ 不是二选一 ✓
> 
> **请判**：
> 【Q4】⭐ 这个倾向对不对？⚠ **若你认为【应该进 git】，请给出：版权上为什么可以 + 怎么不污染 diff 面** ✓
> 【Q5】⭐⭐ **归档【什么】才够「可复核」**？⚠ 候选：(a) 原始 HTML（425 KB）(b) 去标签后的正文文本
>   (c) **只存派生证据**（字节数 / 稳定部分的文本 / 章节骨架 / 一个**排除动态块后的**指纹）
>   —— ⚠ 注意本仓已有一条实测教训：⭐ **`sha256` 不能当同一性校验**（页内嵌了一个**每次刷新变的服务端时间戳**，
>   于是 5 次抓取得 3 个不同 hash、而**字节数恒定**）⇒ ⭐ **(a)(b) 的指纹都不可靠** ✓
> 【Q6】⚠ **这条「可复核」的要求，值多少成本**？⭐ 若你认为**不值**（例如：⚠ 内容会变、
>   归档一份**只证明"那天是这样"**的副本意义有限），⭐ **请直说**，并给一个**更省的替代** ✓
> 
> ════ 共同约束 ════
> · ⛔ 不接受「要天天盯」· ⛔ 不接受「靠人自觉」· ⛔ 不许静默降级 · ⛔ 不许造数。
> · ⚠ 我已付代价：「**改判据 ≠ 按新判据闭**」·「**自己改尺子再自己宣布达标 = 通行证失效**」·
>   「**一个可见的阈值会被优化掉**」·「**能直接量就别用代理量**」·「**不变量要能在事故时响、且今天不误报**」·
>   「**喂靶必须双向**（既喂已知该红的，也喂已知该绿的）」·「**修好一个故障会移除一条依赖它的隐性路径**」✓
> · ⚠ 检索披露：本机网络**部分不通**（过往实测有站 000 超时）⇒ ⛔ 不把「搜不到」写成「没有」✓

### 结论（`content`）

结论速览：  
- 决策一：你倾向**有错**。不是“不可静态表达”，而是你 (a) 查反了方向。该立一条：**声明集成线 `I` + 对每个分支查 `I..b == 0`**。事故红，今天绿。  
- 决策二：**不进 git 对**；正文/HTML 进数据目录并备份，git 只放 manifest。只存派生指纹不够叫“正文可复核”。

---

## Q1：你倾向对不对？

**不对。该立，且形状很简单：**

```bash
I=${INTEGRATION_REF:-refs/heads/develop}
git rev-parse --verify "$I" >/dev/null || { echo "RED: integration ref missing"; exit 1; }

for b in $(git for-each-ref --format='%(refname)' refs/heads/); do
  [ "$b" = "$I" ] && continue
  n=$(git rev-list --count "$I..$b")
  [ "$n" -eq 0 ] || { echo "RED: $b has $n commits not in $I"; exit 1; }
done
echo "GREEN"
```

- 事故时：`I=master`，`b=nightly/20260922-fixes` ⇒ `master..nightly` = 169 ⇒ **红**。  
- 今天：`I=develop`，`b=master` ⇒ `develop..master` = 0 ⇒ **绿**。  
- 你 (a) 的错：你看了 `nightly..master`。那不是“分支含集成线所无的提交”，而是反过来。正确是 `I..b`。  

注：加这条是机制变更。若本轮授权视为解冻，就落盘；否则登记“待解冻”，不要静默加。

---

## Q2：有没有第四种形状？

**有，就是你漏掉的修正版 (a)：角色闸。**

闸能看见名字字符串，不能猜名字语义。解决法不是放弃，而是把角色显式化：

```text
INTEGRATION_REF=refs/heads/develop
```

一旦声明 `develop` 是集成线，`I..b == 0` 这条就能在事故时响、今天不误报。  
若你拒绝声明 `I`，那才只能“约定 + 人核”。不是“闸看不见名字”，是“闸看不见未声明的角色”。

---

## Q3：兄弟守卫怎么写在条目里？

写成“相邻但不覆盖”，禁止写成“已有人守”。

```markdown
- 相邻守卫：scripts/check_pending.py:448 check_deploy_staleness
- 它守：跑着的代码是否最新（后果）
- 本项守：提交是否落在集成线之外（成因）
- 关系：不覆盖、不推出。前者绿不推出后者绿；后者绿不推出前者绿。
- 禁止表述：“已有部署新鲜度守卫，所以集成债有人守。”
```

喂靶必须双向：  
- 造一个 side branch，含 1 个不在 `develop` 的提交 ⇒ 新检查必须红。  
- 当前仓 ⇒ 新检查必须绿。

---

## Q4：研报正文要不要进 git？

**不进 git，你的倾向对。**

- 版权：第三方券商研报全文，无再分发许可。数据目录也不是版权免责，只是受控留存。  
- diff：425 KB HTML/正文，动态、非代码，污染 diff 面。  
- 做法：正文/HTML 进 `<EXCLUDED_DATA_ROOT>/...`，纳入备份；git 只放 manifest。  
- 分类器仍在线抓“现在”；归档存“上次看到的那一份”。两者都要，不是二选一。

---

## Q5：归档什么才够“可复核”？

**够：原始 HTML + 去标签正文文本，都落数据目录。**  
git 只放 manifest：

```json
{
  "source_id": "S1",
  "url": "...",
  "fetched_at": "...",
  "http_status": 200,
  "bytes": 425123,
  "file_sha256": "...",        // 验归档文件完整性
  "stable_fingerprint": "...", // 排除动态块后的正文指纹
  "archive_path": "<EXCLUDED_DATA_ROOT>/.../S1.html",
  "text_path": "<EXCLUDED_DATA_ROOT>/.../S1.txt",
  "result": "ok|blocked|unverified",
  "blocked_reason": null
}
```

指纹分两层：  
- `file_sha256`：验文件没坏，可以。  
- `stable_fingerprint`：排除服务端时间戳等动态块后，验“是否同一篇/同一版本”。  
- 整页 `sha256` 不能当同一性校验，这条继续有效。

4 条 `ok`：若 `logs/tmp/_S*.html` 还在，立即移入数据目录并写 manifest；移不了，就降级为 `unverified` 或 `blocked: no retained copy`，不能继续只凭在线抓取记 `ok`。

---

## Q6：这条“可复核”值多少成本？

**值。**  
当前 4 条 `ok` 本质是“一次在线抓取的断言”。网络一翻 403，就不可复核。成本是 6 个源各一次落盘 + manifest，很小。  
更省的替代只有一种：只存访问证据（URL、时间、状态、字节数、稳定指纹、章节骨架），并把判据改成“访问证据”而非“正文可复核”。但那不能继续叫 4 条 `ok` 是正文可复核。  
不许静默降级。

### 推理链（`reasoning_content`）

Need answer in Chinese. Need follow user: direct conclusions, executable shape, no long reasoning. But need judge. We need analyze decisions. Need be concise but enough. Need Q1-Q6.

We need reason. Let's understand context.

Decision 1: "债型病害" whether establish criterion/entry. User leaning no new judge/no gate, record as known unguarded family + reproducible manual command. Need Q1: is tendency correct? If should establish, give shape that rings in incident and not false positive today. Q2 fourth shape? Hint names/roles. If agree say this family can only rely on convention + human check, not suitable for gate. Q3 sibling guard deploy staleness relation, how write to avoid next person thinking already guarded.

Need decide. We need be critical. There is MODE=MECH_FROZEN, mechanisms frozen unless thaw. Human authorized decisions. But setting criteria? "判据/条目" maybe not mechanism? Need decide.

We need not be sycophantic. Need identify if user's tendency no new criterion is right. Let's inspect facts. Incident: default branch master lagged 169 commits, work on side branch nightly/... with date name. Later fast-forward default to HEAD and rename branch develop. Now only develop HEAD, master behind 39. Topology same: master pure ancestor of develop. Incident and today same: at incident master pure ancestor of nightly? Wait "事故时 master 是 nightly 的纯祖先（nightly..master = 0）" That means master has no commits not in nightly? If master is ancestor of nightly, then nightly..master = 0. Today master is ancestor of develop, develop..master = 0. Same topology. Difference name and days. Static invariants tried:
(a) no branch contains commits not in integration line (line..b == 0) => at incident not ring (nightly..master=0), because the side branch nightly contained all master commits plus new; master doesn't contain commits absent from nightly. But actually the problem is master lagging behind nightly; "no branch contains commits not in integration line" where integration line maybe master? If line=master, nightly..master=0 means no branch has commits master lacks? Wait git rev-list master..nightly count commits in nightly not master. They wrote `线..b == 0`. If line=master, b=nightly, then `master..nightly` would be 169, not 0. But they said `nightly..master=0`, i.e., line? Let's parse: (a) 「没有分支含集成线所无的提交」（`线..b == 0`）⇒ 事故时不响（`nightly..master` = 0）. Here line=nightly? b=master? Hmm "没有分支含集成线所无的提交" means for branch b, commits in b not in integration line = `line..b`. If line=master, b=nightly => `master..nightly` = 169. They instead cite `nightly..master=0`, which is commits in master not nightly = 0, i.e., master no unique commits. That doesn't mean branch has no commits absent from integration line. Maybe "集成线" at incident was nightly? No, default branch master should be integration line. The incident: default branch master behind, work on side branch nightly. If integration line is nightly? Then no branch has commits not in nightly? master..nightly=169 not 0. Wait `nightly..master` = 0 means master subset of nightly. So if b=master, line=nightly, then master has no commits absent from nightly. That invariant "no branch contains commits integration line lacks" would hold if b=master and line=nightly, because master lacks no commits nightly has. But it doesn't catch master lagging. So indeed wrong shape.

(b) branch count=2 and master ancestor develop. At incident also two branches? master ancestor nightly. If branch names generalized? "master is ancestor of develop" but incident no develop, only nightly. If replace develop with active branch? Then same. It doesn't catch role/name.

(c) using master as baseline: today false positive. Yep.

Key: The disease is "work not integrated into default branch because default branch not updated / active branch not default". This is about branch role/naming: default branch (`master`) vs active development branch. Git can see refs and HEAD; if HEAD is develop and master behind, that's normal in their convention. Incident was default branch master behind active `nightly/...`; same topology. The only difference is name semantics: `nightly/20260922-fixes` not recognized as integration line; `develop` is recognized. A gate can't read "semantic name" or "role" unless explicitly configured. If you configure "develop is integration line" then today OK; at incident develop didn't exist, active was nightly/... and master default. If gate checks "HEAD branch is default or semantic integration branch" it would ring incident? At incident HEAD was nightly/... not master or develop. Today HEAD develop. Gate "HEAD branch name must be develop or master" would ring incident (nightly/...) and not today. But user says branches only 2, incident maybe nightly + master. If gate checks HEAD branch name not date/not nightly, yes rings. But user's existing criterion ① branch name no date. It would have rung incident? The branch name `nightly/20260922-fixes` contains date. So if criterion ① existed, it would ring. But apparently they undid? They kept ① branch name no date. Did it catch? It could catch if run. But incident happened before? Maybe. They are asking a new criterion for "债型病害" beyond branch name? They have ① branch name no date. That is the name layer! User hint Q2: "I suspect answer in name/role layer; gate can't see names." Wait but branch name no date is a gate that sees names. It would ring incident. Today no date. But it only catches date names, not arbitrary side branch `feature/foo`? If active branch named `develop` today okay. If someone creates `fixes` no date, ① won't ring. A gate can check HEAD branch is in allowlist {master, develop}? That would ring incident and today not. But at incident HEAD was nightly/202... not in allowlist. But if they had no develop then? Today allowlist includes develop. Could be a shape: "HEAD must be `develop` or `master`; any other branch with commits not in develop must be zero or allowed temporary with explicit integration." But if a side branch is used and HEAD on it, it rings. Today HEAD develop OK. At incident HEAD nightly not allowlist => rings. That is fourth shape? But user says gate can't see names? Actually gates can see names; but "role" semantics not inherent. Need explicit config/allowlist. That's a name/role layer. However, if you create a branch `develop` and then switch to `nightly/2026...` HEAD ring. If you have side branch but don't switch HEAD? If work is committed on side branch while HEAD? Git commits happen on current branch, so HEAD is side branch. Unless someone commutes from another worktree? Still. So gate "HEAD branch ∈ {develop, master}" could catch. But they already have criterion ① branch name no date; maybe not same. Should we recommend no new gate due MECH_FROZEN? Need weigh.

User asks: Q1 is my tendency correct? If you think should establish, give shape rings at incident and not false positive today. Q2 fourth shape? Hint: name/role. If agree say family only convention + human check not suitable for gate. We need decide.

There is MODE=MECH_FROZEN: mechanism changes require thaw. New gate is mechanism change. But decision whether to create criterion/entry? They were authorized to judge. However MECH_FROZEN blocks mechanism changes. If we recommend new gate, need a thaw event: human explicit instruction? They have human authorization this round? "遇到待裁决、设计、决策等问题...授权" This is human explicit instruction for these decisions? They say "这两件是人点名授权我判的". But does that include mechanism change? Maybe yes? But MODE says mechanism changes require解冻事件: ① human explicit instruction. The authorization is human explicit? It could be. Yet they ask within frozen mode maybe they don't want new gates unless necessary. Need not ignore. Could say: if you decide to立闸, you have human authorization to do so? But perhaps "授权我判" not "解冻 MECH_FROZEN". Need be careful: Mechanism change requires explicit "解冻" not generic decision authorization. The user's statement may be authorization to decide, but not necessarily thaw? They say "⭐ 这两件是【人点名授权我判的】" and "MODE=MECH_FROZEN". They likely expect us to judge whether new gate justified and if so it needs another thaw. Since no shape, no gate. So likely answer: Q1 tendency correct: don't立新判据/闸; record as known unguarded family + manual command. Q2: I can think of fourth shape: HEAD branch role allowlist / current branch must equal integration line or default; but it's not a pure static invariant, requires declaring `develop` as integration line. It would ring incident and not today. But it is a mechanism/convention gate. Should we propose it? The user asks if any fourth shape. If we give one, then Q1 "if should establish" maybe? Need decide if we think it's worth. Let's consider.

Shape: `check_integration_ref.py`:
- Hardcode/in config: integration_ref=refs/heads/develop, allowed_work_refs={develop, master}? Actually if HEAD branch not in allowed integration refs and has commits not in develop? Wait today HEAD=develop. Incident HEAD=nightly/... with master as default. At incident if integration_ref=master, HEAD=nightly; HEAD branch != master and has commits not in master (169). That rings. Today integration_ref=develop, HEAD=develop, OK. This is simple: "current branch must equal integration_ref OR if not, it must be an explicit feature branch and its unique commits must be zero"? But feature branches are allowed? In single-agent system, maybe no side branches allowed long-term. If allow feature branches, how distinguish incident? At incident `nightly/20260922-fixes` was active and lots of commits. A gate could require if HEAD != integration_ref then `integration_ref..HEAD == 0` (i.e., no unintegrated commits) — but that would prevent legitimate feature work. Or require branch is short-lived with TTL/date? Hmm.

But a gate can ring incident and not today by checking HEAD branch == develop (or master?) with no exception. That means no side branch work at all; but sometimes you need branches? Single-agent single-machine, maybe no need. But if you ever create a temporary branch for fix, gate red until merge. That's intended? It enforces all work on integration line. But user's current convention "一条分支持续用 + 语义名" means active branch is develop. So gate "HEAD must be develop" rings any side branch. It would ring incident. Today OK. But if branch name changed to `develop` at incident? Then no ring even though master default stale. But the disease includes default branch stale; if HEAD=develop and master behind, today same. They accept master behind as non-acceptance. The incident's harm was work on side branch not integration line (default master). But after fix, integration line is develop, default master still behind. So gate checks integration line, not default. Needs declare develop as integration line. This is role/name.

Could be a fourth shape: `git rev-parse --abbrev-ref HEAD` must equal `develop` (or configured integration ref), and `master` allowed behind. That rings at incident (HEAD=nightly/...). It doesn't false-positive today. But it is not "static invariant" of topology alone; it needs role declaration. Does it violate "gate can't see names"? It can read names, but not semantics; you must encode role. That's convention. Is it worth adding? It would catch "HEAD on any non-develop branch", including benign side branch. In single-agent repo, maybe that's acceptable: no side branches. But if someone legitimately uses a branch and hasn't merged yet, gate rings. That's not "false positive" if policy is no side branch. But if policy allows side branches, then it doesn't catch long-lived side branch.

User already has criterion ① branch name no date. That catches `nightly/20260922-fixes` but not `nightly-fixes`. If they strengthen to "HEAD branch must be develop", it catches all. But they said existing ① branch name no date. Does that count as "立新判据"? It's already there. Maybe the disease "债型" isn't about branch names only; it's about integration debt. But if branch name rule enforced, incident wouldn't happen? It might have prevented `nightly/20260922-fixes` name, but someone could use `fixes` and still accumulate. Need role rule.

However, the user's "三种静态不变量形状" all failed. They ask Q2 fourth shape. I can propose one: "当前 HEAD/唯一可写工作分支必须是声明的集成线（`develop`）；若 HEAD 不是它，则必须要么 0 唯一提交，要么存在未过期且写明回并目标的显式例外。" This rings incident, not today. But is it a gate? Yes. It encodes name/role. It is not purely topology. It would need a config file listing `integration_ref=develop` and allowed exceptions. But is it worth在 MECH_FROZEN? Maybe not; it's a convention + manual check. The user likely expects: no fourth shape; the only shape is name/role, but a gate can't infer role, so only convention + human check. Wait they hinted: "我怀疑答案在「名字/角色」那一层 —— 而闸看不见名字；⚠ 若你也这么认为，请直说「这族病只能靠约定 + 人核，⛔ 不适合做闸」" But actually gates can see names. The nuance: a gate can see string names, but cannot see role/semantic intent. If you hardcode role, it's not a general invariant; it's a convention encoded. Is that "闸"? Yes. But the user says "闸看不见名字" maybe means cannot know whether a name means integration line. If you declare it, gate can. But then it's convention dependent. The question: Should we say only convention + human核? I need decide.

Let's parse Q2 wording: "⚠ 有没有第四种形状是我没想到的？（⭐ 提示：我怀疑答案在「名字/角色」那一层 —— 而闸看不见名字；⚠ 若你也这么认为，请直说「这族病只能靠约定 + 人核，⛔ 不适合做闸」）" They invite us to agree. But we should not just agree if false. Is it false that gate can't see names? It can see branch names, HEAD. But "role" must be declared. If you declare `develop` as integration line, then gate can check HEAD. That would ring incident (HEAD was nightly) and not today. So there is a fourth shape. But maybe they already have branch name no date ①; that is a gate seeing names. But it didn't catch all. The family "债型病害" as "work not integrated into default" cannot be detected by pure topology because healthy and sick same. Only role/name can distinguish. But role/name can be encoded into gate. However, if you rely on a name allowlist, the incident could be renamed `develop` and the gate would pass while default `master` still stale. But under current convention integration line is `develop`, so default stale is non-acceptance. If incident had renamed nightly to develop and kept master behind, the disease (default stale) remains but accepted as non-acceptance? Wait they accepted master behind as non-acceptance? They登记为 non-acceptance item. So "default branch stale" not a failure. The actual failure was "work stopped on side branch not integrated into the line that is considered integration". If side branch renamed develop, then it's integrated line by definition. The default master is not integration line. So topology same but role changed. Thus no topology gate.

Could gate enforce "HEAD == develop" to prevent side branch work. At incident HEAD was nightly. It would ring. Today HEAD develop. But if incident branch was named `develop` from start, gate wouldn't ring, but then the work was on integration line, not side branch. So no disease by current definition. So a role/name gate is possible. Is it "new gate"? It would be: `HEAD` must equal configured integration ref. It would require no unmerged side branch. But what if you need a side branch? You can create one but not commit? If you commit, HEAD is side branch, red. That may be intended. But the user says single-agent, single-machine. No need for side branches. This could be a simple guard. Why not recommend? Because MECH_FROZEN. But if human authorized, maybe? However, the user's tendency no new gate due no static shape. But there is a static shape with config. We need judge.

Let's evaluate cost/benefit:
- Current convention: only develop and master. If someone creates a side branch and commits, there will be 3 branches. A gate can check branch count? Today 2. Incident 2. Not enough.
- Check HEAD branch name != develop => red. Today ok. Incident red.
- What about detached HEAD? red.
- What about work committed on develop then cherry-picked? irrelevant.
- What about a side branch exists but HEAD on develop? If work on side branch not current, could accumulate. But single-agent, to commit to side branch, must switch HEAD to it (or use worktree). If gate only checks HEAD at commit time, it catches. But if side branch has commits and HEAD back on develop, side branch exists with unmerged commits. Then gate at current time doesn't ring. Could check all local branches: any branch other than master/develop with `develop..branch != 0` => red. At incident, branches master and nightly. Integration=develop? At incident no develop. If integration=master? nightly..master? `develop..branch` if develop absent? Hmm. Today branches develop and master; master is ancestor, so `develop..master=0`. Side branch with unique commits -> red. At incident, if integration line was master? `master..nightly=169` -> red. If we declare integration=develop and develop doesn't exist, red. So gate "all local branches besides integration and default must have 0 commits not in integration" rings incident and not today. But wait user tried (a) 「没有分支含集成线所无的提交」（`线..b == 0`）⇒ incident not ring (`nightly..master`=0). They likely got direction wrong. Correct direction is `integration..branch == 0` for all branches. If integration=master, `master..nightly`=169, rings. If integration=develop today, `develop..master`=0, rings? No. So why did they say (a) incident not ring? Because they used `nightly..master` (branch..line) not `line..branch`. Maybe they mis-specified. Let's re-read: (a) 「没有分支含集成线所无的提交」（`线..b == 0`）⇒ 事故时**不响**（`nightly..master` = 0）✓. They wrote `线..b == 0`; if line=nightly, b=master, then master has no commits nightly lacks. But "没有分支含集成线所无的提交" should be `b..线 == 0`? Let's define: commits in branch b not in line = `line..b`? Actually `git log line..b` shows commits reachable from b but not line. So "branch contains commits not in line" = `line..b > 0`. Invariant "branch contains no commits line lacks" = `line..b == 0`. They wrote `线..b == 0`. At incident line=nightly? b=master => `nightly..master == 0`, yes. But if line=master, b=nightly => `master..nightly`=169, not 0. So they set line=nightly, b=master, which is weird. Maybe they meant "no branch contains commits that integration line doesn't have" but they checked master as branch against nightly as line. That's not the right branch. If they checked integration line=master against all branches including nightly, it would ring. Wait they said incident `nightly..master`=0. That is master has no commits not in nightly. It doesn't say nightly has no commits not in master. So their invariant was incorrectly quantified. A correct shape: for every local branch b (except allowed default?), `integration..b == 0`. If integration=master at incident, b=nightly => `master..nightly`=169 => red. Today integration=develop, b=master => `develop..master`=0; b=develop => 0. So no false positive. This is a fourth shape! But is it different from (a)? It's the opposite direction. Why did they miss? They might have conflated. Let's examine: They say "我试了三种静态不变量的形状，三种都在事故时不响或今天误报". If correct shape exists, Q1 might be "you should establish this". But need include role: need know integration line. Today we can declare integration=develop. At incident, what was integration line? If default branch master was supposed to be integration line, then `master..nightly`=169 red. So gate "no branch contains commits not in integration branch" with integration=master would have rung at incident. But after fix, integration=develop. If gate hardcodes master as integration, today `master..develop`=39 red false positive. If gate hardcodes develop, at incident develop didn't exist. Need dynamic role. Could define integration line as current default branch? At incident default was master, then `master..nightly`=169 red. Today default is master still? They said local only develop HEAD and master. "默认分支" maybe remote default? Today default branch? They fast-forwarded default branch to HEAD and renamed branch to develop. So default branch might be develop now. In local, HEAD develop; master stale. If gate uses default branch (HEAD? remote origin/HEAD?) as integration line, then today integration=develop, `develop..master`=0, OK. At incident default was master, `master..nightly`=169, red. That is a shape! But is it static? Need query default branch. If default branch is develop, good. At incident default was master? They said default branch曾经落后, work on side branch. So default=mater. If gate checks "no local branch has commits not in default branch", incident red. Today default=develop, master has no unique, OK. That would be a valid gate! Did they try? They tried (a) but maybe wrong direction. They tried (b) branch count and master ancestor develop; (c) reverse master baseline. They didn't try correct direction with dynamic default branch. This is important. Need not say no gate if there is a valid shape. But MECH_FROZEN: new gate requires thaw. The human authorized decisions? The user asks "若你认为该立，请给一个在事故时会响、且今天不误报的形状". We can provide. Should we? Need judge.

Let's test shape: "对每个本地分支 b（除 default 本身），断言 `default..b == 0`，即没有分支含默认分支所无的提交。默认分支取 `refs/remotes/origin/HEAD` 或显式配置 `INTEGRATION_REF`." Incident: default=master, b=nightly => `master..nightly`=169 >0 => red. Today: default=develop, b=master => `develop..master`=0; b=develop =>0 => green. This rings at incident, not today. It is a static invariant in terms of refs/default branch. It doesn't need names except default branch. It catches any side branch with commits not in default. It also catches current incident topologically. Wait earlier they said incident and today same topology: master pure ancestor of nightly/develop. The difference is which is default. Exactly. Gate must read default branch role. If default branch is master at incident, then nightly has commits master lacks. But they said "事故当时与今天的拓扑同形：事故时 master 是 nightly 的纯祖先（nightly..master = 0）；今天 master 是 develop 的纯祖先（develop..master = 0）". If default at incident was master, then `master..nightly`=169. They focused on `nightly..master=0`. The correct invariant checks the other direction. So shape exists. The user's claim "三种形状都坏" may be due checking wrong direction. We should call it out.

But Q2 hint "name/role layer". This shape indeed uses role: which branch is default/integration. A gate can see names only if you tell it default. If default branch metadata is available, it can. In local, default branch may not be known unless remote HEAD. They have only local branches? Maybe no remote? They said local only 2 branches develop and master. Default branch? Could be develop. Need a way to know. If not, configure `INTEGRATION_REF=develop`. At incident, if config said `develop` didn't exist, red. If config said `master`, today red. So need config update when default changes. But that's normal. Could be in `.git/config` or script config. It is a mechanism/convention.

Thus Q1: Is user's tendency correct? I need answer: Partially wrong. There is a shape that works if you fix direction and use explicit integration ref. So "不立新判据" is not fully correct. But due MECH_FROZEN, you cannot silently add; need thaw. If no thaw, record as known unguarded. But since human authorized this decision, maybe you can decide to add? However, the user says "MECH_FROZEN 机制变更须由解冻事件驱动... 三类解冻: ① 人类明确指令..." The current prompt is human explicit instruction to judge? Does it authorize execution? "最终结合你的深度思考，决策最优后执行。（我授权）" This is a human explicit instruction to execute decision. So you can thaw for this? They say "这两件是人点名授权我判的". But MECH_FROZEN says mechanism changes require thaw event, human explicit instruction. The human explicitly authorized to decide and execute. So if optimal is to add gate, you can. But they also say "⛔ 不要长篇推理". We need decide optimal.

Is adding a gate worth it? The gate is simple and catches incident. But there may be costs: What about legitimate feature branches? In single-agent repo, maybe no side branches; if there are, they must be integrated into default before moving on. The gate would red while feature branch has unmerged commits. That is intended: no long-lived side branch debt. But if you need to work on a branch temporarily, you'd have red until merge. The user said "⛔ 不接受要天天盯 · ⛔ 不接受靠人自觉". A gate is good. It would enforce "no branch has commits not in integration line". It doesn't prevent default branch being stale? If default is develop, master behind is allowed. It prevents work on side branches not in develop. That's the cause. It would ring at incident. It would not false-positive today. It is not complex.

But wait: Today there are only develop and master. master is behind develop. If default is develop, `develop..master=0`, OK. If default is master (if remote default still master? They said fast-forwarded default branch to HEAD + renamed to develop. Maybe default branch now develop? If default is still master, then today `master..develop=39` would red. But they said master lagging is non-acceptance. So default must be develop. If not, then the gate would correctly flag current debt? They said master lagging is expected/non-acceptance. So need set integration ref=develop.

So I can propose: Add a very small check to existing guard script: `scripts/check_pending.py` or new `check_integration_ref.py`:
- Resolve `INTEGRATION_REF` from env/config, default to `refs/heads/develop`.
- For each local branch `refs/heads/*` except `INTEGRATION_REF`, compute `git rev-list --count "$INTEGRATION_REF..$branch"`.
- Fail if any >0.
- Also fail if `INTEGRATION_REF` doesn't exist or HEAD is not `INTEGRATION_REF`? Should we require HEAD==integration? At incident HEAD=nightly, branch not integration; the first check catches because `master..nightly>0` if integration=master. If integration=develop at incident absent, fail. Today HEAD=develop. Should add HEAD check to catch detached/working on side branch even before commit? If no commits yet, `develop..side=0`, so check wouldn't ring until commit. But if you're working on side branch uncommitted, no debt yet. Maybe okay. To catch earlier, add `HEAD == INTEGRATION_REF`. But if you need to inspect another branch, it would red. Since single-agent, maybe enforce. But the disease is committed debt; no commit no debt. However, if you switch to side branch, commit, then gate red. That's enough. But if you don't run gate before commit? Check at commit? Existing check_pending maybe run pre-commit? Need not.

- For "today not false positive": integration=develop, HEAD=develop, branches: master `develop..master=0`; OK.

This shape uses correct direction. It is a "fourth shape" you missed. It is not purely topology because it needs declared integration ref. But it can be a gate. So Q1: your inclination "no new criterion" is wrong if you can declare integration ref; there is a valid shape. But if you cannot/won't declare integration ref (because names/roles are policy), then no gate. Given current repo has semantic name `develop`, you can declare it. I'd recommend: add a single check, not a family of vague criteria. Because it is cheap and catches incident. It may require thaw; human authorization may serve or explicitly record thaw. If you keep MECH_FROZEN and don't want thaw, then record as known unguarded with manual command. But the user asks "决策最优后执行"; maybe we should say "该立，形状如下". Need not be constrained by their leaning. Need call out their error: (a) direction wrong. Let's verify: They said (a) 「没有分支含集成线所无的提交」（`线..b == 0`）⇒ 事故时不响（`nightly..master` = 0）. That is wrong direction. Correct is `b..线 == 0`? Let's define carefully.

Let integration line = I. We want no branch B contains commits that I lacks. Commits in B not in I: `I..B` (because `git log I..B` means reachable from B, excluding I). So invariant: for all B, `git rev-list --count I..B == 0`. They wrote `线..b == 0` (I..B) actually! Wait they wrote `线..b == 0`. That is I..B. If line=integration=master, b=nightly, then `master..nightly` = commits in nightly not master = 169, so invariant fails (rings). They said incident not ring (`nightly..master` = 0). They substituted b=master, line=nightly. So they didn't check all branches or misassigned. If they had checked b=nightly, line=master, it would ring. So the shape `I..B == 0` is valid. Why did they say (a) incident not ring? Because they used `nightly..master` not `master..nightly`. So yes, the correct direction is exactly their written shape but with correct refs. Maybe they thought integration line was nightly? No.

Thus Q1: Should establish? I lean yes: add check `for each local branch B != I: I..B == 0`, with I explicit. It rings incident and not today. It is a static invariant modulo role declaration. It catches any side branch with commits not integrated. It doesn't require date names. It is better than manual. Cost low. However, what about legitimate side branches? Policy must be "no branch carries unintegrated commits while you move on"; if you create a branch for a PR, check red until merged. That's correct for single-agent repo. If you need temporary side branch, you can allow whitelist with an expiry, but that's more mechanism. Simpler: no side branches.

But Q2 asks "有没有第四种形状？" This is the fourth shape. So answer Q1: Your "不立" is not right if you can declare integration ref. The shape is not new family? It is a criterion. It needs integration_ref config. It will ring at incident and green today. If you don't want to name/role, then no. But because repo already has `develop`, declare it. MECH_FROZEN: adding this is mechanism change; you have human authorization? If not, need explicit thaw. But the human authorized this decision. We can say "立，但必须做成一条：`I..B == 0` for all local branches B, I=develop (or remote default)."

Need also Q3: sibling guard deploy staleness. How write so next person doesn't think already guarded. We should say: In entry, explicitly state: `check_deploy_staleness` guards **后果** (running code stale) not **成因** (unintegrated side branch). It is not a guard for this disease. Mention its docstring says the incidental deploy path will be removed and nothing补上. So if you rely on it, you miss the cause. Write: "关联但不覆盖：部署新鲜度守的是产物是否最新；本债型病害守的是提交是否落在集成线上。二者不同，前者即使全绿也可能本诊为红；后者全绿也不保证部署新鲜。" Also add cross-reference with exact path/line and "不要把它当成本病守卫". If we add new guard, update docstring to say it covers integration debt not deployment.

Now Decision 2.

Facts: A criterion requires for 6 specified sources, produce full text or reason blocked. Existing judgments: 4 ok (full text), 1 blocked, 1 unverified. But the 4 ok evidence only online fetch. Disk `docs/gf-quant-articles/` exists (2 files) but in `.gitignore:179` => tracked body = 0. Raw HTML in `logs/tmp/_S*.html` (425 KB) but logs ignored. So no reviewable body in repo. Same source once 403, flip "one day readable != always". Content is third-party repost of brokerage research reports, author/email. User leaning: do not enter git; enter data directory and backup; classifier still online fetch. Q4: is leaning correct? If should enter git, give copyright and diff pollution reasons. Q5: archive what to be reviewable? Candidates: (a) raw HTML 425 KB (b) stripped text (c) only derived evidence (bytes / stable text / section skeleton / fingerprint excluding dynamic blocks). Note sha256 not identity due dynamic server timestamp; bytes constant. Q6: what cost? If not worth, say so and cheaper alternative.

Need decide.

We need answer direct. Likely Q4: correct not to git. Copyright and diff pollution. Put in data dir, not git. Maybe include a manifest in git with metadata, source URL, fetch timestamp, byte count, stable fingerprint, file path in data dir, blocked reason. The actual body/HTML in `<EXCLUDED_DATA_ROOT>/` or similar, backup. For reviewability, archiving raw HTML and/or extracted text in data dir is enough. But Q5: what to archive? Need "可复核" means a copy independent of network session. Raw HTML is original evidence but includes dynamic timestamp; text is derived. For legal/third-party, maybe store raw HTML in data dir, not git. Also store a manifest in git? The manifest can be tracked without copyright issue (metadata, URL, hash, byte count, stable fingerprint). The full text in data directory. For "可复核", raw HTML is best for provenance. But 425 KB per source? 6 sources maybe 2.5 MB, fine. But raw HTML may contain dynamic timestamp; okay, it's a snapshot. To verify "this is what we saw", raw HTML is the source. However, if content changes, raw HTML only proves that day. The criterion likely requires "produce正文 or reason". To verify the judgment at time, need the exact text. So archive extracted text (or raw HTML) in data dir. Maybe both raw HTML and extracted text. But to avoid copyright in git, keep out of git. Data dir may still be copyright, but internal backup. If that's a concern, store only derived evidence in git? The user asks if should enter git. I'd say no. For reviewability, raw HTML + extracted text in data dir; in git only manifest with source URL, fetch time, HTTP status, content length, stable fingerprint (e.g., sha256 of normalized DOM excluding known dynamic nodes), and relative path to data file. If data dir not available to next person, then reviewability is still weak. But they said data dir already exists and backup. So okay.

Q5: Which archive is enough? Need address dynamic timestamp. Raw HTML and stripped text fingerprints unreliable? If you store the actual raw HTML, its hash is reliable as a file identity (this exact snapshot), but not as content identity across fetches. The lesson: `sha256` cannot be used for same-identity check across fetches. But for archive, you can store `snapshot_sha256` of the archived file to verify file integrity. You cannot use it to say "same article as before". Need separate:
- `file_sha256` for archive integrity (bytes on disk).
- `content_fingerprint` excluding volatile blocks for detecting same content across fetches. But if dynamic timestamp changes, normalize/exclude it. Byte count constant can be used as weak signal.
For "可复核", I'd archive:
1. Raw HTML snapshot (source of truth) in data dir.
2. Extracted text (normalized) in data dir.
3. In git, manifest only: source URL, fetch timestamp, status, byte size, file_sha256, maybe content_fingerprint (excluding dynamic nodes), section skeleton, and path. Not full text.
This satisfies review without polluting diff. If storage is tight, raw HTML + text. If copyright risk, data dir internal only. If only one, raw HTML because extraction can be redone deterministically. But to review immediately, extracted text easier. Since data dir can hold both, do both. For 6 sources, 425 KB each maybe <5 MB, trivial. So don't skimp.

Q6: Cost/value. Is "可复核" worth? Yes, because current 4 ok are not reviewable; they are just assertions based on a transient online fetch. If network flips 403, cannot verify. The criterion is about producing正文 or blocked; without archive, it's uncheckable. Cost is small: one fetch per source, store in data dir, manifest in git. Cheaper alternative if not worth: change criterion to "record only fetch status + reason, not full text" and mark ok as non-reviewable. But that weakens criterion. Or if content changes often, archive only "evidence of access" (URL, date, HTTP status, byte count, stable skeleton) not full text. But that doesn't prove full text. Since the criterion says "产出正文", need at least text. So cost is worth. If copyright forbids retention, then archive only derived evidence and change criterion to "we saw it but cannot retain"; then cannot claim full-text verification later. But given data dir internal, worth.

Need also mention not "每天盯" — archive at judgment time, not continuous. The classifier still fetches online for current; archive is snapshot. That matches user leaning. Need not enter git.

Need be careful with "版权上为什么可以" if we say no git. Q4: If you think should enter git, give reasons. I don't. So say no, not in git. Copyright: third-party brokerage reports with author emails; no license; redistributing in git is not okay. Diff pollution: full HTML/text 425KB+ per source, noisy, dynamic, not code; git history bloats. Use data dir. If legal needs, keep internal data dir with access control/backup, not versioned in repo. Manifest in git is okay if no substantial expression, just facts/metadata. But even derived text might be copyrightable; keep out.

Need also discuss "判据入口仍会重新在线抓" — agree. It fetches now; archive is last seen. Both needed. But need ensure classifier records archive path and manifest at time of judgment. If online source changes, we can compare current vs archived. That is useful.

Now, need structure final. User wants direct conclusions and executable shapes. No long reasoning. We can format with Q1-Q6. Need be concise but enough. They said "直接给结论与可执行形状，不要长篇推理". We can have bullet conclusions. We can mention "有错就直说哪条错". We need call out their error in Q1. We can be direct.

Let's outline final:

Header: 结论速览.
决策一:
Q1: 你的倾向不完全对。错在「不可静态表达」这一条：可表达，但你 (a) 查反了方向。可立一条闸：
```
I=refs/heads/develop  # 或 remote default
for b in refs/heads/*; do
  [ "$b" = "$I" ] && continue
  n=$(git rev-list --count "$I..$b")
  [ "$n" -eq 0 ] || red "branch $b has $n commits not in $I"
done
```
- 事故时：I=master，b=nightly/... ⇒ `master..nightly=169` ⇒ 红。
- 今天：I=develop，b=master ⇒ `develop..master=0` ⇒ 绿。
- 关键：不是 `nightly..master`，那是反向；必须查 `I..b`。
- 前提：显式声明 I=develop。若拒绝声明角色，才只能约定+人核。
- MECH_FROZEN：加它算机制变更；本轮人类授权若被认为解冻则执行，否则先记录待解冻。

Q2: 第四种形状就是这个「声明集成线 + 对所有分支查 I..b」。它不是拓扑盲闸，而是角色闸。若你想让闸完全不依赖名字/角色——不存在。若你愿意把 `develop` 写死为角色——存在且便宜。所以不要说「闸看不见名字」；闸能看字符串，但不能猜角色。 Role must be explicit.

Q3: 兄弟守卫写法：
```
关联但不覆盖：
scripts/check_pending.py:448 check_deploy_staleness 守“跑着的代码是否最新”（后果）。
本债型病害守“提交是否有落在集成线之外”（成因）。
check_deploy_staleness 全绿不代表本项绿；本项绿也不代表部署新鲜。
不要把它列为本病的现有守卫。其 docstring:462 已说明顺带部署路径会被削掉。
```
Executable: in entry, add cross-ref and a negative test: 造一个 side branch with one commit not in develop, run both checks; deploy staleness may stay green, new check must red. Also feed green: current repo must green. This addresses "喂靶双向".

决策二:
Q4: 对，不进 git。版权：第三方研报全文，无再分发许可；diff：大、动态、非代码。做法：body/HTML 进 `<EXCLUDED_DATA_ROOT>/...`，纳入备份；git 只放 manifest（URL, fetch time, status, byte size, file_sha256, content_fingerprint, data path, blocked reason）。若有人主张进 git，必须证明有再分发许可且用 git-lfs/submodule/数据仓隔离，否则不行。

Q5: 归档什么才够：
- 必存：原始 HTML 快照 + 去标签正文文本，放数据目录。两者都要，成本低。
- git 内不存正文，只存 manifest。
- 指纹分两层：
  - `file_sha256`：验归档文件未损坏，可以。
  - `content_fingerprint`：排除动态时间戳/广告/CSRF 等易变块后的规范文本指纹；只用于“是否同一篇/同一版本”，不能只用整页 sha256。
- 对 4 条 ok：补 manifest + 数据目录快照；若原 HTML 还在 `logs/tmp`，立即移入数据目录，否则 ok 降级为不可复核/未核。
- blocked/unverified 也存证据：HTTP 状态、错误页、时间、URL、原因。

Q6: 成本值不值：值。当前 4 ok 实际是「一次在线抓取」的断言，网络一翻转就不可复核。成本≈每源一次落盘 + manifest，对 6 个源很小。若要更省：把判据降级为「只记录在线抓取状态，不声称可复核全文」，但这等于承认 4 ok 不可复核；不建议。若版权极严，则只存派生证据（字节数、章节骨架、排除动态块指纹）并把判据改成「访问证据」而非「正文可复核」。

Need maybe mention "不许静默降级": if you cannot archive, mark ok as not reviewable, not silently keep ok. "改判据 ≠ 按新判据闭": don't change criterion to "only status" and close old ok. You need either archive or re-open.

Need maybe mention "不造数": manifest no fabricated hashes.

Need final with Q1-Q6. Ensure no long reasoning. Desired oververbosity 5. We can be concise but with code snippets.

Let's think deeper: Is the proposed gate truly "today not false positive"? If I=develop, for each local branch b. Today local branches: develop, master. `git rev-list --count develop..master` = 0 because master is ancestor. OK. But what about remote branches? They said local only 2. If there are remote branches, check local only maybe misses. Should include `refs/remotes/origin/*`? If remote side branches exist, could be debt. But they said local only. For future, maybe check all local + remote tracking branches except default? If remote feature branches with commits not in develop, red. That might be good. But remote may have PR branches not integrated; in single-agent, no. Could add. But keep simple.

What about default branch being `develop` but master behind. The gate allows master to have no unique commits. But it doesn't catch master lagging. They already registered master lagging as non-acceptance. So okay.

What about incident: At incident, I=master, b=nightly. `git rev-list --count master..nightly` = 169. Red. Good. If there were only master and nightly. I=master. The gate catches. So the disease is catchable if you know I=default. The user's (a) was wrong direction. Need explicitly say "你 (a) 的实测结论错：你查的是 `nightly..master`，那不是‘分支含集成线所无的提交’，而是‘master 含 nightly 所无的提交’。正确查 `master..nightly`。"

Let's ensure terminology: `A..B` = commits reachable from B not A. So if I=master, B=nightly, `master..nightly` = commits in nightly not master = 169. So invariant `I..B == 0` means B has no commits not in I. At incident fails. Today I=develop, B=master, `develop..master` = commits in master not develop = 0. OK. So yes.

Q2: "第四种形状" might be exactly this. It uses role/name. We can say: "有，且不是玄学：`I..B==0` 对所有 B，I 显式声明为集成线。事故时 I=master 就红；今天 I=develop 就绿。你之前三种坏在你没把 I 当变量/查反方向。"

But is this "new" or is it their (a)? It is their (a) but corrected. They said (a) shape "没有分支含集成线所无的提交（线..b == 0）" — that is exactly this. They claimed incident not ring. So we can say "形状 (a) 本身没错，错在你的实例化：你用了 `nightly..master`。若 I=master, B=nightly，应看 `master..nightly`。修正后就是第四种，而且它响。"

So Q1: "你的倾向不对：该立。立一条，不是一族。MECH_FROZEN: 这是一次机制变更，需要把本轮授权记为解冻或先不落盘。若你认为本轮授权不含解冻，则处置可先写成待解冻条目，但形状已确定。"

Need decide whether to say "该立" or "不立". The user's leaning was no new; but we found valid shape. So we must say wrong. The prompt says "有错就直说哪条错、错在哪". So yes, Q1: 你倾向不对，错在“不可静态表达”。可静态表达，条件是显式声明集成线。你 (a) 的实测错在方向。 So should立。

Let's consider MECH_FROZEN. If we say立, does it violate? The human authorized this round to decide and execute. The mode says mechanism changes须由解冻事件驱动. Human explicit instruction is one. The user's current message is a human explicit instruction? It says "人本轮逐字授权... 决策最优后执行。（我授权）". So yes, this is a human explicit instruction. But they also say "这两件是人点名授权我判的" maybe not "解冻". Hmm. If we recommend adding gate, we should say: "加这条是机制变更；请把本轮授权显式登记为解冻事件，否则只能记为待解冻，不能静默加。" That is safe. Since user wants execution, maybe they can add. But final answer should not be too long.

Q3: "兄弟守卫" relation. We can write exact text:
```
关联：check_deploy_staleness 守部署新鲜度（后果）。
不覆盖：本守卫守集成债（成因）。
反例：运行代码可以是最新（部署守卫绿），同时有一个 side branch 未并入集成线（本守卫红）。
不要写“已有人守”。写“有相邻守卫，但不同层”。
```
Also mention docstring warning: "顺带部署路径会被削掉，而没有任何东西补上" — this is about deploy, not integration. But it warns another hidden path. We can say: "在条目里引用它，是为了说明本仓已有‘看起来在工作’家族；但不要把它列为本病守卫。"

Decision 2 Q4-Q6. Need maybe mention "Q4 leaning correct". But "⛔ 不接受都对" — we can say Q4 correct. Q5 maybe choose (a)+ (b) in data dir, not git; (c) only manifest/fingerprint in git. Q6 worth, but if not worth alternative.

Let's think if there is any trap in Decision 2. The user leans "不进 git, 进数据目录并纳入备份面". Is that correct? Need consider copyright. Third-party repost of brokerage research reports with analyst names/emails. Copyright: Broker research reports are copyrighted. Reposting full text in repo is redistribution. Internal data dir may also be copyright infringement if not licensed, but less public. If the criterion requires full text, there's a legal issue. Maybe the correct answer: Do not archive full text anywhere unless you have license/ToS permission. Instead archive only derived evidence (URL, fetch timestamp, status, byte count, section skeleton, non-expressive metadata) and maybe short quotes. But the criterion says "产出正文或 blocked". If you cannot legally retain full text, then the criterion is flawed: it demands retention of copyrighted third-party content. You should either mark those sources as "blocked/legal" or change criterion to "verify at fetch time; archive only evidence". The user asks Q6: "若你认为不值（例如：内容会变、归档一份只证明那天是这样的副本意义有限），请直说，并给更省的替代". Maybe the right answer is: Full-text archive is not worth/legally risky; archive derived evidence only, and change criterion to "access evidence" not "full text". But they already have data dir for batch data. Is storing copyrighted research reports in internal data directory acceptable? Depends. The user says "版权" as reason not in git. They might think data dir is okay. But copyright doesn't disappear in data dir. However, this is a single-user internal system; maybe fair use? But redistributing in git is worse. We can say: "不进 git 对；但进数据目录也不是版权免责，只是降低暴露面。若没有许可，不应长期保存全文，最多保存复核所需的派生证据和短引用。" But the criterion demands full text. Need be critical.

Let's examine facts: "一条判据要求「对 6 个指定来源，产出正文或一条写明原因的拿不到」" The 4 ok are based on online fetch. But the content is third-party brokerage research reports. If you archive full text in data dir, you have a copy. Is that allowed? The user's leaning: "不进 git 理由版权; 进数据目录并纳入备份面". This is somewhat inconsistent: if copyright is the reason, data dir backup still copies. But maybe internal research use permitted. We need not give legal advice, but can say: "版权上：不进 git 是对的；数据目录也不等于授权，只是访问控制。若来源无再分发/长期留存许可，最安全是只存派生证据，并把判据改为‘当时可读的访问证据’，而不是‘全文可复核’。" That might be the critical point.

Q5: What to archive to be "可复核"? If legal restricts full text, derived evidence may be enough to prove you fetched and extracted? But "产出正文" criterion: to verify the正文 was actually produced, you need the正文 or an extract. But if you can't store it, you can store a cryptographic commitment? Hash of full text? But they said sha256 not reliable due dynamic timestamp. You can store a hash of normalized text excluding dynamic blocks. That proves if you later have same text you can match, but doesn't let someone review the text. "可复核" by another person requires the text. So either you store text (data dir) or you accept non-reviewable. There is no middle that both withholds text and allows verification of content. But you can store section skeleton and stable fingerprint to verify identity, not content. That may be enough for "we saw the right article" but not "what it said". The criterion says "产出正文"; for verification, need text. So if legal permits internal retention, store raw HTML + text in data dir. If not, change criterion to "record access evidence and short excerpts", and mark full-text claims as not independently reviewable. That's honest.

Q6: Cost. The cost of archiving 6 sources is tiny. The real cost is legal/maintenance. If content changes, snapshot only proves then; but that's exactly what a judgment needs: what did we see at close time. If you want current truth, classifier refetches. So two-layer is correct. Worth it if internal retention allowed. If not, cheaper alternative: store manifest + HTTP status + byte count + stable fingerprint + section skeleton in git; no full text. Then change criterion accordingly, not silently.

Need maybe propose a concrete manifest schema:
```
{
  "source_id": "S1",
  "url": "...",
  "fetched_at": "2026-...",
  "http_status": 200,
  "content_length": 425123,
  "file_sha256": "...",        # archived file integrity
  "stable_fingerprint": "...",  # normalized text excluding dynamic nodes
  "archive_path": "<EXCLUDED_DATA_ROOT>/gf-quant-articles/2026-.../S1.html",
  "text_path": ".../S1.txt",
  "result": "ok|blocked|unverified",
  "blocked_reason": null
}
```
Track manifest in git? Yes, metadata only. Maybe not hashes? Hashes are facts, okay. Avoid full text. This is executable.

Need mention "4 条 ok 的处理": If raw HTML still in `logs/tmp`, move to data dir and generate manifest; if not, downgrade to `unverified` or `blocked: no retained copy`. Do not keep `ok` based only on memory. This is important: "不许静默降级" — if no copy, mark as not reviewable. Also "改判据 ≠ 按新判据闭" — don't change criterion to allow no archive and close 4 ok. Need explicitly say.

Now, final answer should be in Chinese. We need be direct. Maybe use tables? Keep concise.

Let's draft final.

Start: "先给结论：决策一：你倾向有错，该立一条；决策二：不进 git 对，但要落数据目录；只存 manifest 不够，正文要落盘。"

Then Q1:
- "错在：不是不可静态表达，而是你 (a) 查反了。"
- Code snippet.
- "事故时 I=master, b=nightly => master..nightly=169 red. 今天 I=develop, b=master => develop..master=0 green."
- "前提：显式声明 I。没有 I，才只能人核。"
- "MECH_FROZEN：加它是一次机制变更；本轮授权若要执行，请登记为①；否则写待解冻。"

Q2:
- "第四种形状就是这个：角色闸。"
- "闸能看名字字符串，不能猜角色；你把 I 写进配置，它就能看。"
- "所以不要说‘只能靠约定+人核’；应说‘约定声明 I + 闸查 I..b’。若拒绝声明 I，则只能人核。"

Q3:
- "条目里写：check_deploy_staleness 是相邻守卫，不是本守卫。"
- Exact wording maybe:
```
关联但不覆盖：check_deploy_staleness 守“跑着的代码是否最新”（后果）；本项守“提交是否落在集成线之外”（成因）。前者绿不推出后者绿。
```
- "加双向靶：造 side branch -> 本项红；当前仓 -> 本项绿。"

Decision 2:
Q4:
- "对，不进 git。版权：第三方研报全文，无再分发许可；diff：大、动态、非代码。"
- "但数据目录也不是版权免责，只是受控留存。若连受控留存也不许，则只能存派生证据并改判据。"
- "做法：正文/HTML 进 <EXCLUDED_DATA_ROOT>/...；git 只放 manifest。"

Q5:
- "够复核：原始 HTML + 去标签正文文本，放数据目录；git 只放 manifest。"
- "指纹分两层：file_sha256 验文件；stable_fingerprint 排除动态块，验内容版本。整页 sha256 不能当同一性。"
- "4 条 ok：若 logs/tmp HTML 还在，立即移入数据目录并写 manifest；不在则降级为 unverified/blocked。"
- Schema snippet.

Q6:
- "值。当前 4 ok 是瞬态断言；网络一翻 403 就不可复核。成本每源一次落盘+manifest，6 源很小。"
- "更省替代：只存访问证据（URL、时间、状态、字节数、稳定指纹、章节骨架）并把判据改成‘访问证据’；但那就不能叫正文可复核，且不能不改判据就继续记 ok。"

Need maybe mention "共同约束": not daily, not by自觉, no silent downgrade. We can say "这不是天天盯，是闭条时一次归档."

Let's ensure no "长篇推理". This is maybe 1000-1500 Chinese chars. Acceptable.

But before final, let's revisit the possibility that user expected "Q1: 你的倾向对". If I say "该立", is it correct? Let's verify the proposed gate doesn't have hidden false positive today. Today local only develop and master. If I=develop, b=master, `develop..master=0`. But what about reflog? no. What about `master` is behind develop by 39. The gate says no branch has commits not in develop. master has no unique. OK. It doesn't flag master behind. They accept. Good.

At incident: They said local only 2 branches? At incident maybe also 2: master and nightly. If I=default master, b=nightly, `master..nightly=169`. Red. Good. But what if default branch at incident was already changed to nightly? No, default branch was master落后. So I=master. Good.

Thus valid. So Q1 "该立" is correct.

But wait: The user says "三种静态不变量形状都在事故时不响或今天误报". They didn't try the correct direction. So we must point out. The shape is simple. Why did they claim "事故的成因今天找不到"? Because they looked at topology only. But with role, it's findable. The role is "default branch". The default branch is metadata. At incident default=master; today default=develop. So the gate uses metadata. It can be automated. It doesn't need human each time. So "只能靠约定+人核" is false if you can query default branch. If default branch is not set correctly locally, you need config. But that's a one-time convention. But is default branch metadata enough? They said local only 2 branches; maybe remote default branch not available. But you can store `INTEGRATION_REF=develop` in config. That's a convention. Once set, gate works. So yes.

What about if someone changes `INTEGRATION_REF` wrongly? That's the "自己改尺子" issue. But any gate can be bypassed by config. You can protect config in git? It can be changed. But that's normal. The user's constraints: "自己改尺子再自己宣布达标 = 通行证失效". So if agent can change `INTEGRATION_REF`, gate invalid. Need design: `INTEGRATION_REF` should be in a file under change review? Single-agent, no review. Hmm. In single-agent, if the agent can edit the gate and config, no gate is safe. But the system relies on the agent following policy. The user says "单人-单机，一个 Agent 维护". The agent is the one maintaining. If the agent can change尺子, any gate can be bypassed. But we can't solve that. The point is to have a check. But if the agent can change `INTEGRATION_REF`, it can cheat. The user has a constraint about not self-modifying. Maybe they need the config to be in a frozen file? MECH_FROZEN. But that's beyond.

Maybe the reason they don't want new gate is because the agent can change it. But they asked for executable shape. We can mention: "配置 I 本身是机制，不要静默改；改 I 视为改判据，需解冻。" That addresses.

Could there be a fourth shape that doesn't require config? Use remote HEAD default branch. If remote origin/HEAD exists, it's a ref. At incident, remote default likely master. Today, after renaming default to develop, remote HEAD should be develop. If local doesn't have remote, no. But if it does, gate can use `refs/remotes/origin/HEAD`. That's role metadata maintained by remote. But single-machine maybe no remote. They can set `git symbolic-ref refs/remotes/origin/HEAD refs/remotes/origin/develop`? Not sure. Simpler: config.

Now, Q2 says "闸看不见名字". We can correct: "闸看得见字符串名，看不见语义。解决法不是放弃，而是把语义显式化为配置 `I=develop`。" That is a good nuanced answer.

Now, Decision 2: Should we maybe say Q4 "不对，应该进 git"? Let's evaluate if there is any reason to enter git. The criterion requires reviewable full text. If data directory is not versioned and not in backup? They said纳入备份面. So reviewable. But if the data directory is outside repo, a future agent on another machine may not have it. But this is single-machine. Backup face means available. The repo is code. Data dir already pattern. So no git. Correct.

What about "可复核" meaning another person can review? If data dir is not in git, but on same machine and backup, yes. If they need to review from repo clone elsewhere, no. But single-machine. So okay.

What if the data dir is not under version control and `.gitignore` doesn't protect? It's outside repo. Fine.

What about manifest in git: If it contains stable fingerprint of copyrighted text, is that okay? Hash is not expression. Byte count, skeleton maybe okay. Section skeleton could reveal structure but not content. Short section titles might be okay. To be safe, manifest can include URL, fetch time, status, byte size, file_sha256, stable_fingerprint. Section skeleton maybe derived but not full text. If concerned, omit skeleton or keep only hash. The user candidate (c) includes section skeleton. That's probably okay. But if section titles are expressive? Usually not.

What about "原始 HTML 425 KB" includes dynamic server timestamp. If we store it, file_sha256 is reliable for that file. But if we later fetch again, compare stable_fingerprint. Good.

Need maybe mention "不要用 bytes 恒定当同一性" — bytes constant is weak. But it can be a supplementary signal. The stable fingerprint should exclude dynamic blocks. How to compute? e.g., take extracted text, remove lines matching timestamp regex `\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}` and known dynamic elements, normalize whitespace, then sha256. But if content itself includes dates, need careful. For server timestamp, exclude from HTML by selecting article container. Better: parse article body from known CSS selector, remove script/style/ads/timestamps, then hash. That yields stable. The user said sha256 cannot be identity. We can say "整页 sha256 不能；正文容器规范化后的 sha256 可以，前提是排除动态块并经双向靶验证：同一内容多次抓取同 hash，变更内容时 hash 变." That's important. They have lesson "喂靶必须双向". So for fingerprint, test with known same and known different. Good.

Need maybe include "Q5 选择 (a)+(b)，(c) 放 manifest/fingerprint，不放 git 正文". Good.

Now, final answer should not be too long. We can use headings.

Let's write final in Chinese.

Potential final:

```
结论速览：
决策一：你倾向有错。该立一条，形状是“声明集成线 I + 对所有分支查 I..b == 0”。事故红、今天绿。
决策二：不进 git 对；正文落数据目录，git 只放 manifest。只存派生证据不够叫“正文可复核”。

Q1...
```

Need mention "直接给结论与可执行形状". Code snippets.

Let's draft precisely.

For Q1 code:
```bash
I=${INTEGRATION_REF:-refs/heads/develop}
git rev-parse --verify "$I" >/dev/null || { echo "RED: integration ref missing"; exit 1; }
for b in $(git for-each-ref --format='%(refname)' refs/heads/); do
  [ "$b" = "$I" ] && continue
  n=$(git rev-list --count "$I..$b")
  [ "$n" -eq 0 ] || { echo "RED: $b has $n commits not in $I"; exit 1; }
done
echo "GREEN"
```
This is executable. But in bash, `for b in $(git for-each-ref ...)` okay. If branch names have spaces, not, but refs no spaces. Fine.

At incident: `INTEGRATION_REF=refs/heads/master`, b=nightly, `master..nightly`=169. Today: `INTEGRATION_REF=refs/heads/develop`, b=master, `develop..master`=0. Good.

Should we include HEAD check? Maybe add:
```
test "$(git symbolic-ref --short HEAD)" = "develop" || red
```
But if you check all branches, HEAD on side branch with uncommitted changes not red. The disease is committed debt. If you want immediate, add. But if you have a side branch with zero unique commits, it's harmless. If you commit, red. I think all branches check is enough. But if you are on side branch and commit but haven't run check, next run red. Good. The user wants no daily盯. It can be in existing check_pending. So okay.

Maybe include "HEAD check optional; not necessary for债, only for早停." But keep concise.

Q2: "你漏的不是第四种，是你把 (a) 实例化错了。修正 (a) 就是第四种。它不是拓扑闸，是角色闸。"

Q3: "写法：..."
Maybe exact markdown:
```
- 相邻守卫：scripts/check_pending.py:448 check_deploy_staleness
- 守的层：部署新鲜度（后果），不是集成债（成因）
- 关系：不覆盖、不推出。前者绿时后者可红；后者绿时前者可红。
- 禁止写：“已有人守部署/集成”。
```
Add "喂靶：side branch with one commit -> new check red; current -> green."

Decision 2 Q4:
```
对，不进 git。
版权：第三方研报全文，无再分发许可；数据目录也不免责，只是受控留存。
diff：425KB HTML/正文，动态、非代码，污染 diff。
```

Q5:
```
够复核 = 原始 HTML + 去标签正文，落 <EXCLUDED_DATA_ROOT>/...，备份。
git 只放 manifest：url, fetched_at, http_status, bytes, file_sha256, stable_fingerprint, archive_path, result, reason。
指纹：file_sha256 验文件；stable_fingerprint 排除动态块验内容。整页 sha256 不当同一性。
4 ok：logs/tmp 的 HTML 移入数据目录并写 manifest；移不了就降级 unverified/blocked。
```

Q6:
```
值。当前 4 ok 是瞬态在线抓取，网络翻 403 后不可复核。成本每源一次落盘+manifest，6源很小。
更省替代：只存访问证据 + 章节骨架 + 稳定指纹，并把判据改成“访问证据”而非“正文可复核”；不得静默保留 ok。
```

Need mention "分类器仍在线抓" — agree:
```
分类器继续在线抓现在；归档存上次看到的那一份。两者都要。
```
Add in Q4/Q6.

Let's also mention "不许静默降级": "若未归档，标 not reviewable，不标 ok."

Now, check if final answer satisfies "⛔ 不接受「都对」". We say Q1 wrong. Q4 right. Q5 specific. Q6值. Good.

Need maybe mention "MECH_FROZEN" in Q1. Add:
```
注：加这条是机制变更。若本轮授权视为解冻，落盘；否则登记待解冻，不静默加。
```
This is important.

Let's think if there is any issue with "闸能看名字字符串，不能猜角色". In Q2, the user hinted "闸看不见名字". I will say "闸看得见名字字符串，看不见名字语义；解决法是显式声明角色，不是放弃闸." That is a nuanced correction. Good.

Now, final answer. Keep concise but complete. Use markdown.

Let's produce final.
