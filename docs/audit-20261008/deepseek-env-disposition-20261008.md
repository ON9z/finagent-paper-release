# DeepSeek 咨询（2026-10-08）：`.env` / 凭据处置的实现形状（`W10` 五步流程 · 第 4 步）

> ⚠ 提问已**抽象化**（⛔ 无凭据值 · ⛔ 无绝对路径 / 真实标识符）。
> ⚠ 触发：本仓明规「凡我自己定的**实现形状**，动手前先问顾问」+ 用户点名「`.env` / 凭据处置
>   全部按流程：我的思考 → 外网/文献/OSS → 二次思考 → **顾问** → 最终思考」。
> ⚠ 喂给它的事实**逐条自核过**（见脚本 docstring 的「先量后问」）。
> ⚠ 边界：本笔只**咨询**。处置权仍在用户（账本 `K2` 一直开着）。

## 我的提问（全文）

> 你是资深 SRE / 应用安全 + 数据工程顾问。请给**实现形状**的裁决与理由，允许直接说「不该做 / 只做一半 / 你的选项空间漏了 X」。
> 
> ## 环境（Windows 单机量化系统；一个每日流水线 + 一个命令行交互；多人多会话**共用同一棵工作树**）
> 
> ### 这个项目的硬纪律（请把答案落在这个框架里）
> 
> 1.「**一条存在但不在任何自动通路上的断言 = 不存在**」（该仓库唯一的自动通路是一个 FATAL 的 pre-commit 钩子）。
> 2.「守卫必须拿**已知坏样本**喂一遍，证明它**会红**」；并区分「它跑了」与「它真的出现在被消费的输出里」。
> 3.「**半个修复比没有修复更误导**」。
> 4.「**修好一个长期故障，会移除一条依赖这个故障的隐性路径**」。
> 5.「**代理量当锚点会双向错**」——用 X 判「Y 发生了没有」之前，须问 X 在 Y 的**两个方向**上是否都对。
> 6.「**存在 ≠ 有意**：代码库是沉积层，不是考古现场」——要主张「X 是设计」，必须有设计文档/提交信息/设计者。
> 7. 有**机制冻结**纪律：新增闸/钩子/告警需要触发条件。
> 8.「**优化类任务没有完成、只有停止**」——别给优化写 done 条件，写 stop 条件。
> 
> ### 已实测的事实（都亲手量过，⛔ 非推测）
> 
> **A. 泄漏面据说已封（本轮刚做）**：一份凭据文件曾是 git 历史的一部分。刚做过一次历史重写，把相关 blob
> 清掉：现在那两个对象 `git cat-file -t` 返回「Not a valid object name」；历史里该文件名出现 **0** 次；
> `git remote -v` **为空**、无任何远程跟踪分支 ⇒ **从未推送过**。⇒ 我据此认为「**泄漏**」这条威胁**已封**。
> 
> **B. 剩下的威胁是「被删除」，且它很便宜**：该文件**被 gitignore 忽略、且未被跟踪**。
> 一条命令 `git clean -Xf`（删除「被忽略且未跟踪」的文件）会**连带删除它**。
> ⚠ 我从 git **官方文档**核过：`git clean` **不触发任何 git hook**（对照完整 29 个 hook 清单，无一以
> `git clean` 为触发命令）⇒ 「**写个钩子禁止 clean 碰它**」这条路**结构上不存在**。
> 
> **C. 有一份冗余副本，但它是**逐字节相同**的**：同目录下另有一 `.env.local`，与主文件**逐字节相同**
> （同 1733 字节、同 sha256 前缀；键集合与非空键集合都相同）。
> ⇒ 每一条秘密有**两份完全一样的副本**，而对**同一条 clean 命令两份一起死** ⇒ 这一份副本带来的
> **韧性命收益 = 0**，只增加了「两份都要轮换」的运维面。
> 
> **D. 有一支守卫测试，但不在自动通路上**：它声明**两种合法态**——
> ① 若主文件**被跟踪** ⇒ 断言（a）**没有**任何读者只读该裸文件（必须有 `.env.local` 兜底）、
> （b）文件内**没有真值**（只允许空值/键名）；② 若主文件**被忽略**（今天的状态）⇒ **只断言文件存在**。
> ⇒ 它今天**绿**，只因为文件处在**第二种**态（一个近乎空断言）。⚠ 它**不在**那唯一自动通路的点名清单里
> （第 1 条纪律：不在自动通路上 = 不存在）。
> 
> **E. 一个「统一入口」是回滚的根因**：一个配置加载器**只读主文件一个**，且**文件不存在时静默跳过**；
> **≥12 个生产模块** import 它。⇒ 2026-09-26 那次「改成 tracked 空壳 + 真值只放 `.env.local`」的尝试，
> **正因为没迁移这个入口而回滚**（被本仓记为「半修复」，与第 3 条纪律同形）。
> 另有约 3 个读者做了**双读**（先主文件、后 `.env.local` override）；若干**生产**模块**硬编码绝对路径**、
> 按「第一个非空值」在 3 个候选文件里取。
> 
> **F. 9 处陈旧断言**：代码与文档里有 **9 处**把**已被回滚**的「tracked 空壳」设计当成**现状**在断言
> （含上面那个统一入口模块自己的 docstring，也含那支守卫自己的开场白）。⚠ 其中 1 处**早先的独立审计**
> 已把它列入「未核」⇒ 这半是**已知**的。
> 
> **G. 没有任何凭据预检**：全仓**没有**「启动时校验必需键非空」的预检；缺键时最多一条 warning，其余
> **静默降级**。
> 
> **H. 丢失后果**：约 **15** 条不同的秘密，**全部可从服务商控制台重新取得**（小时级），**非灾难**。
> 
> **I. 生效前提**：任何**改变「怎么读该文件」**的动作，都要**重启**那个长跑 web 服务进程才生效；
> 而该重启**另有一条无关的挂起项**挡着。
> 
> **J. 一条既有的、有实伤出处的规则**：仓库里记着「**⛔ 不要用文件副本**（复制秘密 = 扩大暴露面）」。
> 
> ## 请逐条回答（给理由；允许说「不该做 / 只做一半 / 选项空间漏了 X」）
> 
> **Q1（选项空间）**：我以为**完整**的选项是 —— A 移出仓库树（迁移全部读者）· B tracked 空壳 + 双读
> （把被回滚那套这次做全）· C 钩子禁 clean（我认为**结构上不可能**）· D 检测 + 可活（启动预检硬失败 +
> 仓库外冗余副本）· E 就地不动。
> **我漏了哪个形状吗？** 特别地：有没有一种**便宜**的办法，能拿到 A 的「**根除**」性质
> （文件根本不在被删集合里）、⛔ 又**不需要**迁移那 ~60 个读者？
> 
> **Q2（D 是否只是半个修复）**：按第 3 条纪律 —— D 是**自成一体的完整设计**，还是**半个修复**？
> 特别地：(a) 一个**硬失败**的启动预检会不会把「静默降级」换成「**整台服务拒绝启动**」这个**新的单点**？
> 正确的**失败语义**是什么（硬失败 / 降级但响亮 / 只写字段给人看）？(b) 「仓库外冗余副本」与第 J 条
> 「⛔ 不要用文件副本」**正面冲突** —— 怎么调和「**能扛删除**」与「**不扩大副本面**」？
> 
> **Q3（那份 0 收益的副本）**：`.env.local` 与主文件逐字节相同、对人零韧性收益。
> **正确处置**是什么：删掉它？把它**改造成**「仓库外的那一份」？还是保留（因为那支守卫的两种态里，
> 有一种**要求**存在这么一个兜底文件）？
> 
> **Q4（A/B vs D 的取舍）**：既然（i）泄漏面已封、（ii）丢失只是「重取 15 条 key、小时级」、
> （iii）A/B 都要迁移 ~60 个读者并要求重启 —— **A/B 的迁移是不是过度工程**（第 8 条纪律）？
> **你会选哪一个**？并给出一个**可证伪**的条件：**在什么输入/什么观察下，你的选择会被证明是错的**？
> 
> **Q5（判据）**：无论你选哪个，**「做完」长什么样**？给**可复跑**的判据，且每条都能拿一个**已知坏样本**
> 喂进去**必须变红**（第 2 条纪律）。⚠ 特别注意第 1 条：判据若只落在「一次性的检查命令」上而**不接进**
> 那唯一自动通路，它就等于不存在 —— 请**显式**说清楚每条判据**住在哪条通路上**。
> 
> **Q6（复核我的事实）**：上面 A–J 里，**哪一条最可能是我自测错了**的？以及：**哪一条正在做最多的
> 「未挣得的功」**（即：如果它错了，我的整个倾向就会翻）？

### 结论（`content`）

下面按你的 Q1–Q6 逐条裁决。先给总判决：**你漏了 F：tracked 间接层（symlink/junction/pointer）把真实文件放到仓库外，但仓库内旧路径仍在。**这是唯一接近你说的“便宜拿到 A 的根除性质、又不迁移 60 个读者”的形状。  
但**你描述的 D 是半个修复**；要做就做 **D′：启动预检 + 正确失败语义 + 无明文副本/或加密的仓库外副本**。A/B 在当前事实下偏过度工程。

---

## Q1：你漏了哪个形状？

**漏了 F：仓库内路径是 tracked 间接层，真实文件在仓库外。**

形状：

- 真实凭据文件移到仓库外，例如 `C:\secrets\app.env`，ACL 收紧。
- 仓库内旧路径 `.env` 不再是真实文件，而是一个 **被 git track 的 symlink** 指向 `C:\secrets\app.env`。
- 读者仍然 `open(".env")`，OS 自动 follow 到外部真实文件。
- `git clean -Xf` 不会删 tracked 的 `.env`，也删不到外部 target。
- 没有迁移 ~60 个读者。

这拿到的是 **A 的“文件根本不在 clean 删除集合里”**，但不是完整 A 的迁移成本。

但必须先证明它在你这台 Windows/Git 上成立：

- Windows symlink 需要权限/Developer Mode；
- Git 要 `core.symlinks=true`；
- 如果 Git 把 symlink 当普通文本文件 checkout，读者会读到一行路径字符串，直接坏；
- 多会话共用工作树时，symlink 是一个共享路径，ACL 要允许那个长跑服务进程读外部 target。

已知坏样本测试：临时仓库里放 tracked symlink 指向仓库外 fake secret，跑 `git clean -Xf`，断言 target 仍在且读者能读到值；再跑 `git reset --hard` / `git checkout`，断言 symlink 没被降级/覆盖。若失败，F 就是半修复，不能上。

另外两个便宜形状，但都不是根除：

- **把该文件从 `.gitignore` 拿掉**：`git clean -Xf` 不删未忽略文件，但 `git clean -f` / `git clean -fdx` 仍删，且 status 污染。只做一半。
- **tracked 空壳 + 本地真值 + `skip-worktree`/`assume-unchanged`**：`git clean` 可能不删，但 `reset --hard`、`checkout`、`stash`、`git add -f` 都会擦掉或泄漏；多会话共享 index 更危险。不该做。

C「钩子禁 clean」你判断对：`git clean` 不触发 hook，结构上不存在。

---

## Q2：D 是否只是半个修复？

**你描述的 D 是半个。**  
D 可以是完整设计，但必须是 **D′**，不是“启动预检硬失败 + 仓库外明文冗余副本”。

(a) 硬失败会不会变成新单点？

会。如果“所有键缺失都硬失败”，一个可选 key 缺失就能让整台服务拒绝启动，把原来的静默降级换成启动期单点。

正确失败语义：

- **required key**：fail closed。Web 服务 readiness=false，不接流量；CLI 在产生副作用前非零退出。
- **optional key**：降级但响亮。health 字段、结构化 warning、指标，明确 key 名，不打印值。
- **不要 import 时一刀切硬失败**：否则 `--help` 也炸。应在 service start / command entry 显式 `preflight()`。
- **按有效配置判断**，不是按“文件存在”判断。文件存在但 key 为空，也要红；文件缺失但 env/secret manager 提供了有效值，则不应误杀。
- **日志只给 key 名、来源路径、修复动作**，不给值。

(b) 仓库外冗余副本 vs 第 J 条“不要用文件副本”

正面冲突成立。调和方式：

- 如果 H 为真——15 条都可从控制台小时级重取——**不要本地明文副本**。Provider 控制台就是 backup。
- 如果必须本地扛删除，就不要再放一个 `.env` 副本。用单个加密/受控存储：DPAPI、Windows Credential Manager、secret manager、age/GPG 加密 blob，ACL 限制。它仍然是 copy，但不再是“明文文件副本到处放”。
- 任何本地副本都必须进轮换手册；否则半年后它就是 stale secret，制造新的半修复。

所以 D′ = 预检 + 正确失败语义 + 恢复 runbook；不是“硬失败 + 明文副本”。

---

## Q3：那份 0 收益的 `.env.local` 怎么处置？

**删掉。**  
不要因为它可能满足未来某种守卫态而保留。

理由：

- 它和主文件同目录、同删除域、逐字节相同 => 对 `git clean -Xf` 的韧性收益为 0。
- 它让“两条 secret 都要轮换”的运维面翻倍。
- 它正面冲突第 J 条“不要用文件副本”。
- 今天守卫处在“主文件被 ignored”态，只断言主文件存在；并不要求 `.env.local` 必须存在。那个 fallback 要求属于**已被回滚的 tracked 空壳态**，是沉积层，不是当前设计。
- 如果将来真做 B，再创建 fallback，并同时迁移统一入口和读者。今天保留它，只是让代码库继续假装 B 还活着。

如果 D′ 确实需要仓库外备份，把单份加密副本移出仓库，而不是把 `.env.local` 留在仓库里。

---

## Q4：A/B vs D，选哪个？

**A/B 的迁移在当前事实下是过度工程。**  
尤其 B：它是把已回滚的“半修复”再做一遍；如果统一入口和 ~60 个读者没迁移，它会再次变成半修复。

我会选：**D′ 为主。若 F 在你这台 Windows/Git 上被已知坏样本证明可用，则 F 可以作为便宜的删除预防层，与 D′ 并存；但不要因此启动 A/B 大迁移。**

可证伪条件：出现以下任一观察，我的选择被证明错：

1. H 假：15 条里任一条不能小时级重取，或重取会 invalidate 客户端、需要协调停机、超过 RTO。那 D′ 不够，必须 F/A + 加密备份。
2. `git clean -Xf` 不是偶发手滑，而是每日流水线/其他会话自动化的一部分。那 D′ 只检测不预防，会反复炸；F 或 A 更合适。
3. 长跑 web 服务才是关键消费者，而 I 的重启挂起项长期不清。那 D′ 在 web 上不生效，只保护 CLI；这等于半修复。
4. A 的“泄漏已封”其实没封住：reflog、unreachable objects、本地 clone、备份、编辑器 swap 里仍有旧 blob。那优先级翻回轮换/泄漏，不是删除。

---

## Q5：做完长什么样？判据必须可复跑、喂坏样本会红、且接进唯一自动通路

下面按 **D′** 给判据。每条都必须被 FATAL pre-commit 钩子点名执行；只放一个独立脚本不算存在。运行时 preflight 是产品行为，它的 wiring 由 pre-commit 断言。

1. **required key 缺失/为空必须红**
   - 守卫：`preflight_required()` 检查有效配置。
   - 坏样本：临时文件缺 `DB_PASSWORD`，或 `DB_PASSWORD=""`；若 preflight 仍返回成功/readiness 仍真，守卫红。
   - 通路：runtime startup + CLI entry；pre-commit 跑 fixture 断言非零/readiness false。

2. **文件缺失不能静默跳过**
   - 守卫：loader 在 credential source 缺失时抛 `CredentialPreflightError`。
   - 坏样本：删临时 `.env`，loader 返回 `{}` 且模块继续启动；若测试仍绿，守卫红。
   - 通路：pre-commit。

3. **optional key 降级但响亮**
   - 守卫：缺失 optional key 返回 degraded 状态 + health/warning。
   - 坏样本：缺 `SENTRY_DSN`，但 health 无 degraded、日志无 key 名；守卫红。
   - 通路：pre-commit 测 health/warning；runtime health。

4. **所有生产读者覆盖**
   - 守卫：静态扫描直接读 `.env` / `.env.local` / 硬编码绝对路径的读者，白名单外即失败。
   - 坏样本：新增 `evil.py` 直接 `open(".env")`；pre-commit 必须红。
   - 通路：FATAL pre-commit。

5. **仓库内无重复明文凭据文件**
   - 守卫：扫描 tracked + untracked + ignored 文件，发现与主凭据同 hash 的副本或 `.env.local` 即失败。
   - 坏样本：`cp .env .env.local`；pre-commit 必须红。
   - 通路：FATAL pre-commit。

6. **staged diff 里不能出现真值**
   - 守卫：用当前凭据值集合扫 staged diff。
   - 坏样本：`git add` 一行包含某个实际 secret value；pre-commit 必须红。
   - 通路：FATAL pre-commit。

7. **清理删除演练**
   - 守卫：临时仓库放假凭据，跑 `git clean -Xf`，再跑 preflight。
   - 坏样本：如果 clean 后 preflight 仍绿，说明检测没接上；守卫红。
   - 通路：FATAL pre-commit（若太慢，至少必须被 pre-commit 调用；否则按第 1 条不存在）。

8. **恢复清单完整**
   - 守卫：每个 required key 在 `secrets.required.yaml` 有 owner、provider、rotation 路径。
   - 坏样本：loader 新增 required key，但 yaml 无条目；pre-commit 红。
   - 通路：FATAL pre-commit。

9. **web 启动 wiring 断言**
   - 守卫：静态/集成测试断言 web serve 前调用 `preflight_required()`。
   - 坏样本：删掉启动调用；pre-commit 红。
   - 通路：pre-commit 断言 wiring；实际生效仍受 I 的“重启挂起项”约束。重启没做，web 侧只算未完成。

注意：不要用“文件存在”当代理。文件存在但 key 空，和文件缺失但 env 提供有效值，两个方向都要测。否则就是第 5 条纪律说的代理量双向错。

---

## Q6：复核 A–J

**最可能自测错的是 C。**  
你写的是“同 sha256 前缀”，不是完整 sha256。前缀相同不能证明逐字节相同。必须给完整 hash，或直接 `fc /b` / `cmp`。如果只凭前缀，`.env.local` 的“零韧性收益”判决不稳。

第二个高风险自测漏洞是 A：历史重写后，你查了 `git cat-file -t`、`git log --all`、`git remote -v`，但没提：

- `git reflog expire --expire=now --all`
- `git gc --prune=now`
- `git fsck --unreachable`
- `.git/lost-found`、本地 clone、编辑器 swap、备份

如果这些没查，`git log --all` 看不到 reflog，旧对象也可能还在。A 可能没完全封死。

**正在做最多“未挣得的功”的是 H。**  
H 是整个决策的承重墙：因为“15 条都可小时级重取、非灾难”，所以 A/B 大迁移显得过度，D′ 才够。  
如果 H 错了——哪怕只有一条 key 不能重取，或轮换会 invalidate 客户端、需要协调停机、超过 RTO——整个倾向就翻：应从 D′ 转向 F/A + 加密备份 + 轮换演练。  
所以 H 不能只是一句感觉；要变成表：每条 secret 的 provider、控制台路径、owner、重取步骤、是否可独立轮换、RTO。否则 D′ 是建在未验证的运营假设上。

### 推理链（`reasoning_content`）

We need answer in Chinese, as SRE/security/data consultant, adjudicate implementation shape. Need follow disciplines. Need answer Q1-Q6. Need be specific, allow "不该做/只做一半/漏了 X". Need reason. Need not overdo? Desired oververbosity 5. But complex. We need provide robust answer.

We need parse problem. Need likely identify missing option: moving file outside repo but leaving readers via symlink/junction? Or use git clean exclusions? Wait Q1 asks: cheap way to get A's eradication (file not in deletion set) without migrating ~60 readers. Need think.

Environment: Windows single machine, shared working tree multi-session. Credential file is gitignored/untracked in repo dir. `git clean -Xf` deletes ignored untracked. Want avoid deletion. Options listed:
A move out of repo tree (migrate all readers)
B tracked empty shell + dual read (redo rollback fully)
C hook ban clean (impossible: clean doesn't trigger hooks)
D detect + survivable (startup precheck hard fail + out-of-repo redundant copy)
E do nothing.

Missing shapes? Need possibly:
- Use file system features outside repo but accessible at same path: symlink/junction/hardlink? If file is outside repo but path in repo is symlink/junction to outside. `git clean -Xf` deletes symlink? Git clean deletes ignored untracked files including symlink? Need know. If path is a symlink, clean might remove symlink, not target. But readers opening repo path follow symlink if exists; after clean symlink gone. Not good. Unless symlink/junction itself tracked? A tracked symlink? Windows support? If tracked symlink/junction to outside, clean doesn't remove tracked file. But secrets not in git. Can have tracked pointer/symlink? On Windows git symlinks can be tricky, junction not tracked as symlink? Also file path must be tracked? If tracked symlink contains link to outside secret. `git clean -Xf` won't delete tracked entries. Readers use same path. This gets A's eradication? The secret target outside repo, repo path is tracked symlink/junction. But does git track junction? Git for Windows treats reparse points? Danger. If a tracked symlink to outside file, the secret file is outside deletion set. No migration if readers path unchanged. But it adds tracked symlink containing absolute path; cross-platform. Also if file absent? Need Windows. Multi-user shared worktree. Could use NTFS junction? Git won't track junction as symlink? Directory junction? For file, symlink requires developer mode/admin. Also `git clean -Xf` not delete target. But if target outside, secret not in clean set. Is this "cheap A" without migrating readers? Yes: make the in-tree path an indirection, track the indirection (or maybe .gitignore negate? Wait if path is tracked symlink, file not ignored? The target outside is not in repo tree. The path name is tracked, so clean doesn't delete. Readers unchanged. This is missing option F: "tracked indirection / symlink/junction to out-of-tree real secret" (or "mount point"). Need check if security: symlink path in git contains no secret. But Windows support and Git might not track symlinks by default. Alternative: track a directory placeholder? Hmm.

Another missing shape: `.git/info/exclude` or global gitignore to make file not ignored so `git clean -Xf` doesn't delete? Important! `git clean -Xf` deletes ignored files. If file is not ignored (e.g., remove from .gitignore? But then untracked file appears; `git clean -f` (without -x/-X) would not delete ignored but would delete untracked. Let's recall git clean options:
- `git clean -f` removes untracked files not ignored.
- `git clean -x` removes ignored and untracked? Actually -x removes ignored files too.
- `git clean -X` removes only ignored files.
The threat is `git clean -Xf`: deletes ignored and untracked? Let's recall: -X Remove only files ignored by Git. This may be useful to rebuild everything from scratch, but keep manually created files. So `git clean -Xf` deletes files that are ignored. The credential is gitignored and untracked, so deleted.
If you *unignore* the file (e.g., remove pattern, or add negation `!credentialfile`), then `git clean -Xf` will not delete it because it's not ignored; it is untracked. But then `git clean -f` would delete it. Threat specifically clean -Xf? User says one command `git clean -Xf` will delete it. If goal only avoid -Xf, making it not ignored prevents that. But then it appears in status as untracked, may be accidentally added. Also `git clean -f` or `git clean -fdx` deletes. Not eradication: it remains in deletion set for other clean modes. But maybe cheap partial. Also could add to `.git/info/exclude`? No that ignores. To not delete by -Xf, ensure not ignored. But ignored? If file is untracked and not ignored, `git clean -Xf` won't remove; `git clean -f` will. The threat is maybe "clean -Xf" used to clean ignored build artifacts. But a careless `git clean -fdx` still kills. Not A's eradication. But missing option? It is a partial/half fix.

Another missing shape: use `.gitignore` exception? No, ignored classification. If file is *tracked*, clean doesn't delete. But secret in git. Could track encrypted file? Hmm. Tracked file not deleted by clean. Need secret not in git. Options include track an empty shell (B). But cheap way without migrating readers: use Git's skip-worktree / assume-unchanged? Wait if file is tracked (empty/placeholder) and local changes not staged? Let's think.

The real secret file could be tracked as file with local modifications? If file is tracked, `git clean` won't delete. But if it contains real secrets and is tracked, leak. But maybe you can track a placeholder and then use `.git/info/exclude`? No. To have in-tree path not deleted and not leak, use tracked file whose committed content is empty, but local working tree content can be secret via skip-worktree? Wait Git status would show modified. You could mark `--skip-worktree` so Git ignores local changes. But the file content with secrets is in working tree, not in git index/commit. `git clean -Xf` won't delete because path is tracked. No migration needed: readers still read same path. This seems a cheap way to get "not in deletion set" without moving readers or dual-read. But is it safe? Let's inspect.

If a file is tracked in Git, then `git clean` does not delete it (it deletes untracked files only). You can have tracked file committed as empty (or placeholder). Locally, modify it to contain secrets, then set `git update-index --skip-worktree -- path` (or assume-unchanged) so Git pretends it's unchanged and won't show local modifications. The working tree file contains real secrets. It is not in .git object? The committed blob is empty. The local secret content is not in Git unless accidentally added/committed. `git clean -Xf` won't remove it because tracked. Readers unchanged. This is essentially B (tracked empty shell) but without dual-read? Wait B is tracked empty shell + dual read: main tracked file is empty, real values in `.env.local`. But here main tracked file locally contains real values, skip-worktree hides. Is that allowed? It means a tracked path with local secret modifications. Risk: `git stash`, `git checkout`, `git reset --hard`, `git pull` may overwrite/delete local modifications? With skip-worktree, operations can still? `git checkout` may error or overwrite? `git reset --hard` likely resets tracked files, wiping local secret. `git clean` safe but other git commands dangerous. Also if someone commits with `git add -f`? More risk. But Q wants cheap A-like eradication from clean deletion set. This is another shape: "tracked marker + local secret via skip-worktree/assume-unchanged", or "tracked file with secret in working tree only." But is it structurally sound? Does it violate leak? If committed blob empty, leak surface maybe no secret in history. But local file is tracked; any `git add -u`? With skip-worktree, Git may ignore modifications; but `git add -f` or disabling skip will stage secret. Also multi-user shared worktree: one person's local index skip-worktree? Git index is shared? In same working tree, `.git/index` is shared among sessions, but all users share same worktree. If multiple users, skip-worktree flags in shared index may be okay? But local secret file is one file. However, operations by one user can reset. This is dangerous. But maybe cheap.

Another missing shape: use Git's "assume-unchanged" on a tracked file containing real secrets? Not committed? Hmm.

Another missing shape: **use `.git/info/exclude`?** No.

Another missing shape: **Use `git clean -X` protection via `.gitignore` negation + `.gitattributes`?** No.

Another missing shape: **Store secrets in Windows Credential Manager / DPAPI / environment variables, and have a small shim that writes the file on demand or provides it at path.** But readers expect file; could use a virtual file? Not cheap.

Another missing shape: **Move the file outside repo but create a directory junction inside repo pointing to outside directory, and track the junction?** On Windows, if the file is in an ignored subdirectory? Wait if file path inside repo is under an ignored directory. `git clean -Xf` deletes ignored directories and files. If the directory is a junction/reparse point to outside, does `git clean` traverse/delete target? Need know. Git for Windows may treat junctions as directories and delete? Dangerous. `git clean -Xf` might delete junction itself or contents? Need not rely.

Could **move the entire containing directory outside repo and create a directory symlink/junction at the old path**, with symlink/junction tracked? Readers use same path. If junction is tracked? Git can track symlink for directories? No, Git tracks symlink as file with mode 120000. On Windows, symlinks to directories? It may check out as symlink if core.symlinks true and privileges. Junction not represented. Could track a symlink file named `.env` pointing to `C:\secrets\.env`. Then readers open `.env`, OS follows symlink. `git clean -Xf` does not delete tracked symlink. Secret target outside repo. This is exactly cheap A. Need mention caveats: Windows symlink requires privilege/developer mode; Git core.symlinks; some tools may read link not target? Most open follows. If symlink is broken, readers fail. If `git checkout` can replace symlink? But tracked. If someone runs `git clean -ffdx`, tracked symlink remains. The secret target outside is deleted only by commands targeting outside. This gives eradication from clean. No migration. But is it "A" if file not in repo tree? Yes, real file outside; in-tree path is a symlink. Need maybe "tracked symlink/junction indirection" is missing.

Another missing shape: **Use filesystem ACL/permissions to make file not deletable by clean?** If file is read-only? `git clean -f` may delete read-only files? `git clean` may require -f twice for ignored? Actually if file is read-only, `git clean -f` might fail? Let's recall: git clean -f won't delete if .gitignore? Hmm. `git clean -f` removes untracked files. If file is read-only, on Windows Git may remove? `unlink` can remove read-only? Maybe not. `git clean -f` asks? There's -f twice for nested git repos. Not robust. Could set ACL deny delete for user? But same user needs? On Windows, if user cannot delete file, clean fails, but user also cannot manage? Not good. Also shared multi-session. Not an implementation shape? Maybe "make the file not ignored" is more relevant.

Another missing shape: **Use a directory with tracked `.gitignore`?** No.

Another missing shape: **Set `clean.requireForce`?** No, `-Xf` forces.

Another missing shape: **Alias/wrapper around git clean** to refuse `-X`? But multi-session and users can call git directly; not automatic. Also discipline: guard not on auto path? There is no hook for clean. Could set `git config alias.clean '!...'` but doesn't affect `git clean`. Could set `core.excludesFile`? No.

Another missing shape: **Use `.gitignore` to ignore a *different* placeholder, and place real file in a non-ignored path?** If real file is not ignored, `git clean -Xf` won't delete it. But `git clean -f` will. Also status pollution. Could add it to `.git/info/exclude`? That makes ignored. Hmm.

Wait: The command is `git clean -Xf` (deletes ignored). If the file is **not ignored**, then `git clean -Xf` does not delete it. This is cheap and no reader migration. But is it "根除"? No, because `git clean -f` or `git clean -fdx` deletes it. The threat stated specifically `git clean -Xf` maybe because that's the command used. But "被删除" threat from clean in general. If we only avoid `-Xf`, we haven't eradicated from deletion set. But Q1 asks "有没有一种便宜的办法，能拿到 A 的根除性质（文件根本不在被删集合里）、又不需要迁移 ~60 读者？" A's property: file not in deletion set. A moves out of repo. Missing shape: **tracked symlink/junction to out-of-tree** achieves file target outside repo and path in repo is tracked (not deleted). Another: **tracked file with local secret via skip-worktree** keeps path tracked, so not in clean deletion set; file physically in repo tree but not in Git objects? It is in working tree. Is it in "被删集合"? `git clean` won't delete tracked. But other git commands. A's "file根本不在被删集合" yes for clean. But not out of repo. It may be overwritten by checkout/reset. Need mention.

Another missing shape: **Move to outside and use NTFS hard link inside repo**. Hard link: same file content, two directory entries. If one is outside repo and one inside repo. `git clean -Xf` on inside path (ignored/untracked) deletes that directory entry, but outside hard link remains. Readers at inside path? The inside link is deleted, so readers break unless recreated. But if inside path is tracked? You cannot hardlink to tracked? If inside path is tracked file, clean doesn't delete. But hardlink to outside secret means content appears in tracked file? Wait if tracked file has hardlink to outside secret, the file content is secret. The tracked file's content could be committed? If committed empty, hardlink to outside secret means working tree content secret, but index/commit empty. It's same as skip-worktree? Hardlink to outside: outside and inside are same file. If inside is tracked, clean doesn't delete. But `git checkout` might replace inside link with empty file, breaking hardlink. Also if `git add`, leak. Hardlink to outside plus tracked empty? Not trivial.

Could use **NTFS alternate data streams**? Not relevant.

Could use **environment variables** and a shim that populates file at process start, but need readers.

Could use **git's `export-ignore`?** No.

Could use **`git clean -Xf` respects `.gitignore` negations?** If file is ignored by a directory pattern but negated with `!path`, then it's not ignored. Already mentioned.

Could use **`.git/info/exclude` vs `.gitignore`?** No.

Could use **`git clean -X` only deletes ignored; if file has no ignore but is untracked, it is not deleted.** This might be "cheapest". But not A's root because other clean variants. The user's threat explicitly "一条命令 git clean -Xf". If that's the only threat, unignore is enough. But discipline says "半个修复比没有修复更误导"; likely should not.

Need answer Q1: identify missing shape(s) and recommend. The question asks "特别地：有没有一种便宜的办法，能拿到 A 的根除性质（文件根本不在被删集合里）、又不需要迁移那 ~60 个读者？" I think answer: Yes, **tracked indirection**: keep the public path in repo as a tracked symlink/junction/pointer to an out-of-repo file. This is not in clean deletion set because path is tracked; secret target is outside repo tree; readers keep same path. But caveats: Windows/Git symlink support, tool behavior, no secret in Git, need ensure target outside and not followed by clean? `git clean` doesn't follow tracked symlink to delete target. Also if readers resolve symlink, fine. If tools do `os.path.realpath`? Fine. If tools do `open` follows. If some tools check file existence? Symlink to file exists. If some tools write? They write target. Need ensure not checked into git as content. On Windows, symlinks may require privileges and Git config `core.symlinks=true`; junctions for files? NTFS file symlink. If core.symlinks=false, git checks out symlink as small text file containing target path, breaking readers. So must verify. Also multi-user shared worktree: symlink is one link; target outside. Need ACL. This is a real missing option. Another missing option: **tracked placeholder + local secret with skip-worktree**; but it's worse and may violate "no file copies"? It keeps secret in repo tree. But maybe cheaper. Need mention as missing but not recommend due to half fix: reset/checkout/add leak. The symlink is better.

Another missing shape: **Move file outside repo and create a small tracked loader module?** That's A+B? No, migration.

Another missing shape: **Use `git update-index --skip-worktree` on an ignored file? Can't mark ignored untracked skip-worktree; must be tracked.** So tracked empty shell + local modifications.

Another missing shape: **Use Windows Credential Manager + a wrapper that materializes `.env` at boot**? That's D-ish but no out-of-repo copy? It removes secret from disk? Actually stores in credential manager, writes file on startup. But file still in repo tree and can be cleaned. Unless materialization happens after clean and before readers. The readers load at import time; long-running process. If file deleted while service runs, in-memory values remain. For CLI, need each run materialize. Could be a pre-command hook? But no automatic path. Not cheap.

Another missing shape: **Use EFS/DPAPI encrypted file**. If encrypted file is ignored and deleted, can't decrypt. Need backup. Not root.

Another missing shape: **Put real file in a non-ignored location inside repo but make it untracked and add `.gitignore` for everything else?** Not root.

Another missing shape: **Use `git clean -Xf` exclusion via a nested Git repository?** Wait, if a directory is a separate Git repo (has .git), `git clean -f` won't clean untracked files in nested repo unless `-ff`. If the credential file is inside a nested repository directory, the outer `git clean -Xf` might not remove? Let's think. Git clean by default does not remove directories with .git? It may skip nested Git repositories. If you place a nested repo (or just `.git` file/dir) around the secret, outer clean may not delete it. But file is in repo tree. Could be cheap: make the containing directory look like a submodule/nested repo so outer `git clean -Xf` skips? But if directory itself is ignored, `git clean -Xf` might remove entire ignored directory? Does it skip nested git? `git clean -f` does not recurse into nested git repos unless `-ff`. For `-X`? It may remove ignored directory if not nested? If the directory has `.git`, maybe protects. But adding fake `.git` would make it a nested repo; could prevent clean. But multi-session and status? Might show untracked nested repo. Not robust. Also if `-ff` or `-ffdx`, deleted. Not A's root. But interesting missing shape? Maybe not.

Another missing shape: **Use `git clean` safeguard via `clean.requireForce`?** No.

Another missing shape: **Use a separate working tree?** The project uses shared worktree. Could put credentials in `$HOME` and set environment variable `DOTENV_CONFIG_PATH`? That is A with migration? If loader supports env var? It doesn't. Could set environment variable with same file path? No.

Another missing shape: **Move the file to the parent directory of repo but create a symlink at same path** (same as tracked symlink). Need track symlink? If symlink untracked and ignored, clean deletes symlink. If not ignored, clean -Xf won't delete. But then status. Better track it.

Another missing shape: **Move the entire repo root?** If secrets are outside repo but readers use absolute paths? Some hardcoded absolute paths. A migration? Hmm.

Need Q2: Is D complete or half? D = startup precheck hard fail + out-of-repo redundant copy. Need evaluate.

D components:
- Detect missing keys at startup, hard fail.
- Out-of-repo redundant copy to survive deletion.
Potentially complete if designed well? But issues:
(a) Hard fail startup precheck may replace silent degradation with new single point: service won't start if any secret missing. Correct failure semantics? Need think.

Given H: 15 secrets all retrievable from provider, non-disaster. G: no precheck; missing key warning/silent degrade. In production, some keys may be optional or have graceful degradation. A single hard-fail precheck for all secrets can turn a transient missing optional key into total outage. Need differentiate required vs optional; fail fast for required only; for optional, loud degraded with health endpoint and metric. But the discipline says "降级但响亮" vs hard fail. Need define per-key requiredness. For CLI, hard fail maybe okay if operation needs key. For long-running web service, if missing key needed for core function, fail startup (or readiness fail) is better than silent degradation? But it creates single point if one key missing due to rotation. Need maybe "readiness probe fails, process starts, exposes health, does not serve traffic" to avoid crash loop? But if all replicas same config, still outage. The correct semantics: fail fast at process start for **required** keys; fail closed for operations requiring optional? Also never log secret values, only key names. Provide redacted health. "降级但响亮" for non-critical features with explicit `degraded` status and alert. For CLI, preflight before command that needs the key, not at import time for all commands.

(b) Out-of-repo redundant copy conflicts with J "不要用文件副本". Need reconcile. J says copies expand exposure. But a backup is a copy. Need distinguish:
- The J rule likely says don't use file copies **as a configuration mechanism** or duplicate secrets around to work around loaders. It expands exposure.
- For deletion resilience, a backup is still a copy. Any copy expands exposure surface. The only way to not conflict is to make the backup not a plaintext duplicate: e.g., encrypted/offline/access-controlled secret manager, OS credential store, or password manager. Then it's not a file copy in the same cleartext sense. Or use provider as source of truth; deletion is not disaster (H), so you don't need a local redundant copy. Instead, detection + recovery procedure. If you insist on local redundancy, store in a secrets manager / DPAPI-protected file outside repo, not another `.env`. That still is a copy but not plaintext flat file; exposure surface controlled. Or use **no redundant copy**, because H says all reobtainable in hours. The correct answer may be: D should drop out-of-repo redundant copy; it's not worth J conflict. Instead: hard/loud precheck + documented rehydration from provider + maybe an encrypted offline backup if RTO demands. "能扛删除" vs "不扩大副本面" is a tradeoff; if deletion is non-catastrophic, don't buy resilience by violating J. The cheapest "copy" is provider console, not local file. If must, a single encrypted, access-controlled backup in a secret manager, not a file copy. Also the current `.env.local` duplicate has 0 resilience because same deletion domain; don't count it.

Is D half fix? D alone without fixing unified loader? D doesn't change how read. It detects missing file at startup. But if loader silently skips and modules import, precheck must run before modules and check same file(s) the loader reads. If precheck only checks main file but modules dual-read/hardcoded, it may be incomplete. Need include all readers? The current entry `config loader` only reads main file; ≥12 modules import it. Precheck in that loader may catch missing main. But other readers hardcoded absolute paths/dual-read may not go through it. So D must be integrated into the unified entry and/or a startup preflight that validates the same source of truth. If it only checks main file, not enough. Also D doesn't remove secret from deletion set; it detects and can recover. If file deleted while long-running service running, service continues with in-memory secrets. CLI next run fails. That's okay if H. But if file deleted and no copy, precheck red. Is D "self-contained complete design"? It can be complete if you accept "deletion is recoverable, not fatal" and fail semantics correct. But if it includes out-of-repo copy, it's half because copy conflicts and maybe not integrated. Need answer: D can be made complete but the version you described is likely half: hard fail + flat copy is both too blunt and violates J; missing optional vs required, missing recovery drill, missing all-reader coverage, missing auto-path guard. Correct D: preflight at the single loader, per-key requiredness, fail closed/loud, health/CLI exit code, no plaintext copy; recovery runbook. It does not need dual-read. But if no copy, deletion causes outage until re-fetch; acceptable per H.

Q3: `.env.local` byte-identical. Correct disposition:
- Do not keep just because guard's tracked-state requires a fallback. Today state is ignored state; guard only asserts existence. It's a zero-resilience duplicate. It increases rotation surface and violates J. Delete it, unless you immediately convert it into the out-of-repo backup? But if converted, it ceases to be byte-identical local copy? Need think.
- If you choose B (tracked empty shell + dual-read), then `.env.local` is the real secret file. But B was rolled back due to loader not migrated. If you don't do B, `.env.local` is redundant and dangerous. Delete it and update guard to not require it for ignored state? Wait guard's two legal states: If main file tracked, assert no reader only reads bare file and no real values. If main ignored, only assert file exists. The fallback existence requirement is only in tracked state. Today ignored state, guard doesn't require `.env.local`. So deleting it doesn't break today's guard. If future tracked state, you'd need a fallback file, but that's B design. Since B not chosen, delete. If choose D or symlink, delete. If choose A, delete. If choose B, don't delete; but B is rolled back and requires migration. Also if you convert to out-of-repo backup, don't keep a second identical file in repo; move it out and encrypt/protect, or delete. "改造成仓库外的那一份" could be valid if you need D backup: move `.env.local` outside repo, rename, restrict ACL, and update any dual-read? Wait if it's byte-identical and you move it outside, it's not used by readers unless D backup. But then it's just a backup copy. But J conflict. If H says non-disaster, better delete. If you do need backup, make it encrypted/DPAPI and not in repo. But don't leave in repo. Also remember rotation: if two copies, rotate both or one becomes stale. Delete reduces ops.

Q4: A/B vs D tradeoff. Since leak sealed, loss non-disaster, A/B need migrating ~60 readers and restart blocked. Is A/B overengineering? By discipline 8: optimization tasks no done, stop condition. Security: A (move out of repo tree) gives root eradication of deletion by clean and no secret in repo tree. But migration ~60 readers is expensive, risk half fix. B (tracked empty + dual-read) redoes rolled-back half fix; requires migrating unified loader and maybe all readers; high risk. D is detect+recover; cheaper, matches H (non-disaster). But D does not prevent deletion; it makes it loud and recoverable. Is that enough? Likely yes, choose D (corrected D) or maybe missing F symlink if cheap and safe? Need decide.

Question asks "你会选哪一个？并给出可证伪条件..." We can say: Choose **D' (corrected D) as primary**, plus maybe cheap F if Windows symlink support is already proven? Need be decisive. Since A/B migration overkill given H and restart blocked. D is not overengineering if scoped. But Q1 missing F offers cheap A root. Should we choose F instead? Let's weigh.

- Threat: deletion by `git clean -Xf`. Secret is in repo tree ignored. D detects after deletion but doesn't prevent. H says loss non-disaster. So D is adequate.
- F (tracked symlink to outside) prevents clean deletion and no reader migration. But it introduces OS/Git symlink complexity on Windows, may be brittle, and potentially half fix if symlink not preserved by checkout or tools. It also moves secret outside repo (good). If it works, it's better than D. But is it cheap? Need test. If Windows dev mode enabled and Git core.symlinks true, yes. But if not, it's a trap. Could use **NTFS directory junction** if Windows: a junction at old path pointing to outside directory. But Git cannot track junction? Wait if the junction is untracked and ignored? clean -Xf may delete it. If you put a tracked file inside? Hmm.
- Another cheap root: **track the symlink** but on Windows Git may check out as text file. Need verify with known bad sample. If not verified, don't rely. SRE discipline: guards must be tested. Could pilot. But primary recommendation? Maybe D' plus, if you want root prevention, evaluate F as a separate change with proof. The user asks "有没有便宜办法拿 A 根除..." We should say yes, F, but I wouldn't choose it as primary unless Windows symlink mechanics verified. The correct decision may be: choose D' for now; F is a candidate stop condition. However, if F is available, it dominates D in deletion resistance without migration. But D handles other missing-file causes (file accidentally deleted, console rehydration). F doesn't handle file deleted by other means (outside deletion, disk loss). D + backup handles. F plus D maybe best? But adding F may be more mechanism; mechanism freeze requires trigger. Trigger: actual clean deletion incident? Not yet? The threat is cheap and known. But discipline 7: new gate/hook/alert needs trigger. D adds startup precheck—trigger: no credential precheck, silent degradation, actual rollback/half fix. F adds symlink—trigger: clean deletion risk. Could be justified.

Need answer Q4 with falsifiable condition: "My choice D is wrong if: (1) `git clean -Xf` is actually part of a frequent automated pipeline and would delete file before every run, so D causes repeated outage and re-fetch; (2) 15 secrets are not all re-obtainable within RTO; (3) missing key at startup causes unacceptable total outage and hard fail can't be scoped to required keys; (4) a cheap F symlink is proven on this Windows setup and passes known-bad clean test without breaking 60 readers. If any observed, switch to F/A." Also if secret leak remains? Already sealed. If file is needed by a process that starts before manual recovery and no restart allowed? Hmm.

Q5: Judge criteria. Need give "what done looks like" for chosen option. Since I choose D' (corrected D). Need make each criterion have known-bad sample and red. Need specify automatic path: the only automatic通路 is FATAL pre-commit hook. But startup precheck is runtime, not pre-commit. Discipline 1: "一条存在但不在任何自动通路上的断言 = 不存在" and only automatic path is FATAL pre-commit hook. Q5 warns: if criterion only on one-off command and not connected to unique automatic path, equals nonexistent. So we need put checks into pre-commit hook, or maybe startup precheck is an automatic path at runtime? Wait hard discipline says "该仓库唯一的自动通路是一个 FATAL 的 pre-commit 钩子". They want all assertions in that hook. But startup precheck is part of application startup, not the repo automatic path? Is it considered automatic? The project has "每日流水线 + 命令行交互"; maybe there are runtime paths, but discipline 1 says unique automatic path is pre-commit. So for code/config assertions, must be in pre-commit. However, runtime precheck is not pre-commit; but it is in production start, maybe automatic for service? But they explicitly say "唯一自动通路" is pre-commit hook. Need respect: any guard/test that must exist should be invoked by pre-commit. But startup precheck cannot be in pre-commit; it's runtime behavior. We can have both: pre-commit static checks ensure precheck exists and is wired; runtime precheck is application behavior. But if precheck doesn't run in pre-commit, is it "exists"? It runs at startup, which is an automatic path? The hard discipline might mean within repo CI, only pre-commit. But they ask Q5 "判据住在哪条通路上". So we must explicitly state: 
- Runtime precheck lives in application startup path (web service and CLI command entry), and its existence/wiring is asserted by FATAL pre-commit hook.
- Out-of-repo? If no backup, recovery runbook maybe not auto. But if we include guard tests, they must be in pre-commit.

Need design criteria for D':
1. Startup preflight must red on missing required key. Known bad sample: temporarily rename/mask credential file or use fake env with missing key; start service/CLI; must exit nonzero / fail readiness, log key names not values. But this is runtime test, not pre-commit. To make it automated, add a test in pre-commit that runs the preflight module against a temp fixture with missing key and asserts nonzero. The pre-commit hook must call that test. Known bad sample: fixture missing `SOME_REQUIRED_KEY` => test fails if not red. Wait "guard must be fed known bad sample and prove it will red." We need define guard that detects if preflight fails. For pre-commit, the guard is a test that checks preflight behavior. It must be red if preflight doesn't fail. A known bad sample for the guard? Hmm.

Maybe phrase: For each criterion, give "坏样本" that makes the criterion itself red if the property is violated. For example:
- Criterion: No reader reads a missing/empty required key silently. Guard: test imports/executes configuration loader with fixture missing key. It expects a `ConfigurationError`. Known bad sample: fixture missing `DB_PASSWORD`; if loader returns None/"" instead, test fails. This test is called by FATAL pre-commit hook. But is this "known bad sample" or "test case"? It proves guard red when code is bad. We need distinguish.

2. All production readers go through unified loader or are enumerated and covered. Guard: grep/static check for `.env`/`.env.local` hardcoded reads outside allowlist; known bad sample: add a temp file/module that opens `.env` directly; pre-commit hook must fail. This is in pre-commit.

3. No duplicate plaintext credential file in repo. Guard: find files matching secret names / compare hashes? Known bad sample: create `.env.local` byte-identical; pre-commit hook fails. But if `.env.local` is gitignored, pre-commit only sees staged files? Pre-commit hook can run arbitrary script that scans working tree. It can catch untracked ignored files. But pre-commit runs before commit; can scan. However, if file is ignored, it may not be in commit, but guard can still scan. Need decide if we want to fail pre-commit if `.env.local` exists. That might be annoying if it exists. But if we delete it, guard can ensure no. Known bad sample: `cp .env .env.local` -> hook fails. This is in pre-commit.

4. Credential file is not in git history/objects. Guard: `git rev-list --objects --all | grep` / `git log --all --name-only` etc. Known bad sample: create a temp commit with secret filename? Hard to do in pre-commit. But can test guard by pointing to known bad fixture? Maybe pre-commit hook can run `git grep` across history? It is expensive. But leak surface already sealed. Need maybe not in scope. But Q5 for chosen D: maybe criteria include "no secret in tracked content". Guard: pre-commit scans staged diff for known secret keys/values? Known bad sample: stage a file containing `SECRET_KEY=...`; hook fails. This is in pre-commit. But scanning for secret values? Could use key names? If values high entropy. Need.

5. Deletion detection: If ignored credential file missing, startup preflight red. Known bad sample: rename file, run CLI; exit nonzero. Pre-commit guard: test harness with missing file expects failure. In pre-commit.

6. Recovery: If file missing, runbook rehydrates from provider. Is this a criterion? Could be a documented command that checks keys non-empty after recovery. But not automatic. Maybe "done" includes a `make restore-secrets`? But that's not in pre-commit. The discipline says assertions not on auto path don't exist. Documentation alone is not assertion. Could have pre-commit assert runbook file exists and contains required keys? That's weak. Better not make recovery a guard; it's operational.

7. Restart blocker: For D, changes to read path? We don't change read path, so no restart needed? D adds precheck in loader; to take effect, restart needed. But I has unrelated pending restart blocker. So D won't be effective until restart. This is important. If we choose D, it doesn't require changing how read? It adds precheck to loader; imports use loader. Need restart web service. The restart is blocked. So D cannot be "done" until restart. But maybe CLI takes effect immediately. Need mention. This might make D half? If restart blocked, the web service continues with old code; precheck not active. But CLI is daily pipeline? The daily pipeline may run new code. The long-running web service maybe not. Need include in Q5: stop condition not done? Hmm.

Q5: "做完" for chosen option. Since optimization no done, but this is not optimization? It's fix. Need give stop condition? They ask "做完长什么样". We can give stop conditions and release criteria. Also "优化类任务没有完成，只有停止" maybe apply to Q4? We can say for D, stop when guard is in pre-commit and startup precheck is active in both CLI and web after restart. But if web restart blocked, the stop condition includes "blocked by I; until then only half". That's important.

Q6: Review facts A-J. Which most likely self-test wrong? Which doing most unearned work? Need analyze.

A: "泄漏面已封" based on git cat-file -t not valid, filename 0 in history, remote empty. Potential self-test error: `git cat-file -t` on object names? They may not know exact object names? "现在那两个对象 `git cat-file -t` 返回 Not a valid" maybe if they didn't run `git fsck --unreachable`? History rewrite may leave objects in reflog, packfiles, `git fsck --lost-found`, `git reflog expire --expire=now --all && git gc --prune=now`. If not gc'd, objects may still exist in `.git` as unreachable. But "git cat-file -t" says not valid if not referenced? Actually `git cat-file -t <sha>` works for any object in object database, even unreachable, as long as not pruned. If returns invalid, object not in object DB or SHA wrong. But history can contain file content in other blobs? They checked filename 0. Remote empty. Could be false sense: local `.git` may have backups, reflog, packfiles, `.git/lost-found`, editor swap, backups. Also `git clean -Xf` doesn't remove `.git`, but leak already. Most likely self-test error? Maybe C: "逐字节相同" based on same size and sha256 prefix? "同 sha256 前缀" not full hash? They said same sha256 prefix; if only prefix, not proof byte-identical. But they also said "逐字节相同" and "same 1733 bytes, same sha256 prefix". Need full hash to be sure. That could be self-test error. Also B: `git clean` no hooks from official docs; likely correct. C: same sha256 prefix not full. D: guard test不在自动通路; likely correct. E: unified loader only reads main file; likely. F: 9 stale assertions; count may be off. G: no precheck; likely. H: all secrets reobtainable; maybe not verified for all 15? That's an assumption, not self-test. I: restart prerequisite; likely. J: rule documented; likely.

Which one doing most unearned work? H "all 15 secrets reobtainable from provider console, hours, non-disaster" is carrying the entire decision to avoid A/B and accept D. If H is wrong (some secret not reobtainable or rotation requires coordinated downtime / invalidates tokens / recovery > RTO), then D (detect+recover, no local backup) is insufficient; A/B prevention becomes necessary. Also A "leak sealed" supports rejecting B/A? Actually if leak not sealed, A/B still don't fix leak? Wait A moves out of repo but if secret already in history, leak remains. Leak sealed is critical to not needing history rewrite? But threat is deletion. If A is false, leak threat returns, and priority changes to history rewrite/rotation, not deletion. But H is most unearned for choosing D. C "zero resilience copy" supports deleting; if C false (not byte-identical? maybe `.env.local` has extra keys? They said key sets same; if not, it might be intentional fallback? But less).

Question: "哪一条最可能是我自测错了的？以及：哪一条正在做最多的「未挣得的功」（即：如果它错了，我的整个倾向就会翻）？" Need differentiate: Most likely self-test error = C because full hash not given, or A because no gc/prune? Let's evaluate.

A: They did history rewrite, `git cat-file -t` not valid, filename 0, remote empty. Could still leak through:
- Reflog or unreachable objects not pruned. If `git cat-file -t` says invalid, object gone? If they ran gc, okay. They didn't mention `git reflog expire --expire=now --all` and `git gc --prune=now`. If not, old commits may still be in reflog, and `git log -g` could show. But they said history filename 0 times? If reflog exists, `git log --all --name-only` might not include reflog? `--all` includes refs, not reflog. So "history里该文件名出现0次" may miss reflog/unreachable. `git cat-file -t` on the blob would still work if unreachable object exists; if invalid, maybe pruned. But old commits could reference a different blob? They said two objects. Need check `git fsck --unreachable`. So A is a common self-test error: not proving no unreachable objects, reflog, packfiles, backups. But remote empty means no remote leak. Local leak? "泄漏面已封" maybe local only. If file was in git history, rewriting removes from refs but not necessarily from disk. If an attacker has local access, they can recover. But threat model? Multi-user shared worktree; other users may have clones? No remote. But local .git reflog could be read. So A might be self-test wrong. Which is most likely? They measured `git cat-file -t` invalid—if they didn't prune, cat-file would still find unreachable. So maybe they did prune. But they didn't mention `git fsck --unreachable` or `git reflog`. Hard to know.

C: They say "同 1733 字节、同 sha256 前缀" not full sha256. If only prefix, byte-identical not proven. But they also say "键集合与非空键集合都相同". Could be enough? Not fully. Most likely self-test error due to prefix. But the impact of C error? If `.env.local` is not byte-identical, maybe it has different values or extra keys; deleting it could break something. But if they did key set same and size same and hash prefix same, likely identical. The "prefix" wording is suspicious. However, "逐字节相同" maybe they computed full hash but only reported prefix? The text: "同 1733 字节、同 sha256 前缀；键集合与非空键集合都相同" It says same sha256 prefix, not full. That's a measurable weakness. But is it most likely? Hmm.

D: The guard test not in automatic path. They may have checked the hook's点名清单. Could be correct.

E: They claim 2026-09-26 attempt rolled back because didn't migrate unified entry. Could be inferred from commit message? Might be wrong. But not self-test.

F: 9 stale assertions. Count likely error. But not critical.

G: "全仓没有凭据预检" could be self-test wrong because there might be one in deployment script not grep. But they said measured. Less.

H: "约15条秘密，全部可从服务商控制台重新取得（小时级），非灾难" This is a big assumption. They may not have actually tested reobtaining all 15. Some may be OAuth refresh tokens, API tokens with no console, TLS private keys, signing keys, webhook secrets where rotation requires coordinated updates. This is most unearned work. If H false, D is insufficient; need A/F prevention and backups. So Q6 answer: Most likely self-test error: C (hash prefix not full) or A (unreachable objects/reflog). Most unearned work: H. Need decide which to put for "most likely self-test wrong". We can mention both: A and C are candidates; I'd pick A? Let's reason.

The user asks "上面 A–J 里，哪一条最可能是我自测错了的？" They want one. We need judge. A is about security leak sealed. They used `git cat-file -t` invalid, filename 0, remote empty. A common mistake: history rewrite doesn't remove objects from local repo until `git reflog expire --expire=now --all` and `git gc --prune=now`. They didn't mention. `git cat-file -t` on the old blob would still return blob if object exists as unreachable. If it returns invalid, maybe they did prune. But they said "现在那两个对象 git cat-file -t 返回 Not a valid object name". If they ran gc, yes. But they didn't mention `git fsck --unreachable` or checking `.git/logs`. Also `git log --all --name-only` doesn't include reflog. So A could be wrong if reflog has old commits. But if cat-file invalid, old blobs pruned; reflog commits may still reference missing blobs? Git allows? Reflog entries point to commits; if blobs pruned, commit objects may still exist? If commit exists, cat-file -t commit works. They checked two objects maybe blobs? If old commit still in reflog, the blob may be pruned but commit can exist. `git log -g` could show file name? The tree references blob; if blob pruned, tree may be missing? Git can have missing objects? Usually gc prunes unreachable, but if reflog keeps commit reachable, it won't prune its blobs. So if blob invalid, reflog doesn't keep it. So maybe A is fine. But they didn't check `.git/lost-found`, backups, editor swap, OS shadow copies. But "泄漏面已封" is about git history/remote. Local disk copies? The file itself still exists. If threat is leak, local file is secret by design. So okay.

C: "同 sha256 前缀" is explicitly incomplete. But they also said "逐字节相同". If they only used prefix, that's a self-test error. However, same size and same key sets and same hash prefix (if prefix is long) is very strong. But not proof. The question says "⛔ 非推测" facts. They claim "逐字节相同" but evidence is "同 sha256 前缀". That is a mismatch. I'd call that the most likely self-test error. But the impact of C error is lower than H. Q6 asks two separate: most likely self-test wrong; most unearned work. So we can answer: Most likely self-test error = C (or A if they didn't prune). Most unearned = H. Maybe mention A as second. Need be precise.

Let's also consider B: "git clean doesn't trigger hooks" from official docs. Could be wrong if there is a hook like `post-checkout`? No, clean no hook. Correct.

D: "guard test不在唯一自动通路" likely correct. But maybe pre-commit hook could run all tests; if guard test is in repo but not listed, it doesn't run. Correct.

E: "≥12 modules import loader" might be wrong if some import for typing only. But not self-test.

F: "9处陈旧断言" count. Could be wrong if some are comments not assertions. But "stale assertions" maybe not all enforced. Not critical.

G: "没有任何凭据预检" could be wrong if an import-time check exists in loader but not named precheck. They might have grep. But they measured.

H: Most unearned. Need say: H is not a code fact; it's an operational guarantee. If any of 15 keys not reobtainable or rotation requires coordinated downtime, D's "non-disaster" premise collapses. Then you need prevention (A/F) and backups. This is doing the most work.

Q1 more detailed: The options space missing:
- F: **tracked indirection (symlink/junction) to out-of-tree secret**. This is the cheap A. Need no migration. But must test on Windows: `core.symlinks`, Developer Mode, Git checkout, tools. Known bad sample: create symlink, run `git clean -Xf` in test repo, assert target outside remains and reader can read via path. Also run `git checkout -- path` / `git reset --hard` to see if symlink survives. Multi-session? If symlink tracked, any checkout may recreate. If target missing, link broken. Need ensure target outside repo tree not in `git clean` set. This is root for clean deletion.
- G: **untracked but not ignored** (unignore) only defends against `git clean -Xf`, not `-f`/`-fdx`; half fix. Should mention as not recommended by itself.
- H: **tracked placeholder + local modification with skip-worktree/assume-unchanged**. Cheap no migration, not in clean deletion set, but secret remains in repo tree and other git commands can wipe/leak; half fix. Not recommended.
- I: **nested git repo/fake .git** to make outer clean skip; brittle and likely not root; not recommended.
- J: **filesystem ACL deny delete**? Not root, can break rotation, not recommend.
- K: **secret manager/Windows Credential Manager + runtime shim**. Could be root of secret storage, but readers need integration; if shim presents same path? Maybe not cheap.

Need answer "我漏了哪个形状吗？" We can say yes, F is the main missing shape. If you want cheap A without migration, the shape is "in-tree path is a tracked link, secret target outside tree." Not exactly A but its root property. Also maybe "unignore" is a cheap non-root.

Q2: D complete vs half. Need structure:
- D can be complete if it is scoped as "detect + recover", not "prevent". But your phrasing "启动预检硬失败 + 仓库外冗余副本" is half or worse:
  - Hard fail all keys = new single point.
  - Out-of-repo flat copy conflicts J.
  - No per-key requiredness.
  - No coverage of all readers.
  - No recovery drill.
- Correct failure semantics:
  - At startup, check required keys only; missing required => fail closed (nonzero exit for CLI, readiness fail for service; process may stay up to expose health but not serve).
  - Missing optional => loudly degraded, health endpoint/metric, no silent skip.
  - Never log values; log key names, file path, remediation.
  - Do not fail on import for unrelated CLI commands; preflight at command execution or service start.
  - For long-running web, if it's already running and file deleted, don't kill; health remains? Maybe next restart fails. If key rotation needs reload, do controlled restart.
- Copy vs J: The provider console is the backup. If need local backup, use encrypted secret manager/DPAPI, single source, access-controlled, not a second `.env`; and treat it as a copy with rotation coupling. But since H says non-disaster, skip local copy. D's "survive deletion" is really "detect and rehydrate", not "survive without action." If you want survive without action, you must accept a copy; then J conflict resolved by making copy encrypted and not a file copy. But maybe not worth.

Q3: Correct disposition:
- Delete `.env.local` today. It has zero resilience and violates J. The guard's tracked-state fallback is not active today and is part of the rolled-back B; don't keep a file to satisfy a future design not in effect. If you later do B, create the fallback then, with tests and loader migration. If you do D and need out-of-repo backup, move a single encrypted copy outside, not leave `.env.local` in repo. If you do F, no second copy. So: delete, update any stale assertions that mention it, and ensure guard's ignored-state only asserts main file exists (or better, asserts preflight knows how to recover). Do not keep it for the guard.

Q4: Choice:
- I choose **D' (corrected D) + maybe F if proven**? Need decide final. The question: "既然 ... A/B 的迁移是不是过度工程？你会选哪一个？" I'd say: A/B migration is overengineering now, given H. Choose D' as primary. But if you can prove F cheaply, F is a cheap root prevention and should be considered before D? Let's think. The user likely expects "D is half fix" maybe? Or "A is root but overkill; D is only half; missing cheap A is tracked symlink". The final choice could be **F + D'**? Let's assess tradeoffs.

- D' alone: prevents silent degradation, but file can still be deleted by `git clean -Xf`. If the daily pipeline runs `git clean -Xf` at start, it would delete file every day, causing daily precheck failures and re-fetch. If `git clean -Xf` is a rare manual command, D is fine. If it's part of automation, D is not enough. The problem says "剩下的威胁是「被删除」，且它很便宜：一条命令 git clean -Xf 会连带删除它." It doesn't say it's automated. But "多人多会话共用同一棵工作树" makes accidental clean plausible. H says loss non-disaster, so D might be acceptable. However, if you can prevent deletion cheaply with F, why not? Because F introduces symlink complexity and potential half fix. But if proven, F dominates D for this threat. We can recommend: **Choose D' as baseline; evaluate F as an optional cheap root guard. If F passes the Windows/Git known-bad clean test, use F instead of D for the deletion threat; keep D' for missing-file/rotation.** But Q4 asks "你会选哪一个" singular. We can say: I would not choose A/B. I would choose **D'**, and I would not add F unless the symlink test proves it on this exact Windows/Git setup; if it does, F is the cheap A you were missing and I'd pair F with D'. But the decision: D' is the practical choice; F is the missing option.

Maybe we can say: **Primary: F if proven; fallback: D'.** But they want decisive. Let's infer from disciplines: "半个修复比没有修复更误导" and "修好一个长期故障，会移除一条依赖这个故障的隐性路径". F (tracked symlink) might be a half fix if not all tools follow symlink or Git checkout breaks. D' is a complete design for detect+recover. A/B overengineering. So I'd choose D' as complete, not F, unless F is fully proven. But Q1 specifically asks for cheap A root. We can say: The only cheap root shape is F. Whether to choose it depends on proof. For Q4, I choose D' because it is less coupled and matches H; F is a candidate optimization with stop condition. But if F is proven, it's better than D for the deletion threat. Hmm.

Let's read Q4: "既然（i）泄漏面已封、（ii）丢失只是「重取 15 条 key、小时级」、（iii）A/B 都要迁移 ~60 个读者并要求重启 —— A/B 的迁移是不是过度工程（第 8 条纪律）？你会选哪一个？并给出一个可证伪的条件：在什么输入/什么观察下，你的选择会被证明是错的？" They likely want: A/B migration is overengineering; choose D (检测+可活). But Q2 says D may be half. We can refine: choose corrected D, not the naive D. The falsifiable condition: if any secret not reobtainable or clean runs automatically, then D wrong.

Need Q5: For chosen D', criteria. Need make them concrete with known bad samples and auto path.

Let's design exact criteria table:

Assumption: Chosen D' = preflight at unified config loader + no plaintext duplicate; recovery from provider. No A/B migration. Maybe no out-of-repo copy. If we include optional F, criteria differ. Let's focus on D'.

Criteria:
1. **Single loader coverage**: Every production read of credential keys goes through the unified loader or an allowlisted adapter. Guard: static test `tests/guard_no_direct_env_reads.py` scans for `open(...env...)`, `dotenv`, `os.environ[...]`? Actually environment variables may be okay. It checks paths `.env`, `.env.local` outside loader. Known bad sample: create `pkg/evil.py` with `open(r"C:\...\.env")`; pre-commit hook must fail. Lives in FATAL pre-commit hook. If not in hook, doesn't exist.
2. **Required-key preflight red on missing/empty**: Test invokes loader/preflight against fixture with missing required key; expects `CredentialPreflightError` (or nonzero CLI). Known bad sample: fixture missing `DB_PASSWORD`; if loader returns empty string, test fails. This test lives in pre-commit. Also runtime: CLI and web startup call same preflight; web readiness fails. The existence of runtime call is asserted by static test in pre-commit.
3. **No silent skip**: Test with file missing; preflight must not return success. Known bad sample: delete temp `.env`; if loader silently skips, test red. Pre-commit.
4. **Optional keys loud but nonfatal**: Test with missing optional key; preflight returns degraded status and emits a redacted warning/health field; test asserts status. Known bad sample: fixture missing optional key; if no warning, test red. Pre-commit.
5. **No duplicate plaintext copies in repo**: Guard scans tracked+untracked+ignored files in repo for files with same content as main credential or names `.env.local`; known bad sample: `cp .env .env.local`; pre-commit must fail. Lives pre-commit.
6. **No secret values in git objects**: Guard scans staged diff for known secret keys/values? Known bad sample: stage `SECRET=abc`; pre-commit must fail. But if secret values unknown to hook? It can compare to current credential file values. If any value from current credential file appears in staged diff, fail. Known bad sample: stage a line containing one value; hook fails. Lives pre-commit.
7. **Restart/reload effectiveness**: For web service, after code change, readiness must fail if required key missing. This is runtime, but a pre-commit guard can assert the startup path calls preflight. The actual runtime test is an integration test run by the daily pipeline? But discipline says only pre-commit automatic. The daily pipeline is automatic? The problem states "一个每日流水线 + 一个命令行交互"; maybe daily pipeline is an automatic path too? But hard discipline says unique automatic path is pre-commit. Hmm. It says "该仓库唯一的自动通路是一个 FATAL 的 pre-commit 钩子". So daily pipeline maybe not considered? Wait they said "一个每日流水线 + 一个命令行交互" in environment. Then hard discipline 1 says "该仓库唯一的自动通路是一个 FATAL 的 pre-commit 钩子". This might mean within repo's guard/test automation, only pre-commit. The daily pipeline may not run tests? It is a pipeline, but maybe not a hook. The discipline says unique auto path for assertions is pre-commit. So we should put guards there. For runtime preflight, it's not an assertion in repo; it's production behavior. But its test can be in pre-commit. The actual runtime call will happen when service starts. But if no restart, not active. So stop condition: service restart must have occurred or scheduled; until then D is only for CLI.
8. **Recovery runbook**: Not a guard, but maybe a pre-commit check that the set of required keys in code matches the provider list? That's hard. Could be a checklist item. But Q5 asks "判据". We can include "Every required key has an owner and provider console path in `secrets.required.yaml`; guard compares loader's required keys to this list. Known bad sample: add required key to loader not in list; pre-commit fails." This is in pre-commit. This supports recovery.

Need "每条都能拿一个已知坏样本喂进去必须变红". For each guard, specify known bad sample. Also "住在哪条通路上": all in FATAL pre-commit hook, except runtime preflight itself lives in application startup; its existence/wiring asserted by pre-commit. Must explicitly say: a one-off check command is not enough; if not invoked by `.git/hooks/pre-commit` (or the repo's pre-commit config that the hook calls), it doesn't count.

Maybe also include "clean deletion known bad sample": Since D doesn't prevent, we need a guard that detects missing file at startup. Known bad sample: `git clean -Xf` in a disposable clone/worktree? Wait dangerous. Use a temp copy: create temp repo with fake credential file; run `git clean -Xf`; then start CLI; must exit nonzero. This is an integration test in pre-commit? It can be run in temp dir. It proves the detection works. But it doesn't prevent deletion. For D, that's the point.

If we choose F, guard: `git clean -Xf` must not remove target and reader still works. Known bad sample: if target is inside repo, clean removes it; test red. Need test in disposable temp repo. Lives pre-commit? Pre-commit can run integration test on a temp repo. But it might be slow. Could be allowed.

Q6: Need final.

Let's also consider "机制冻结": new gates/hooks need trigger. We should mention: Adding all these guards requires trigger; but we have triggers: known rollback, no precheck, guard not on auto path. So okay.

Need maybe mention "第4条纪律: 修好长期故障会移除依赖故障的隐性路径". For D: If we add hard fail, we remove silent degradation path. Some processes may rely on missing keys and silent skip to run in degraded mode. Need identify those and either mark optional or accept outage. This is important. For Q2/Q4.

Also "代理量当锚点会双向错" (Q5 guards?): e.g., using file existence as proxy for credentials valid. File exists but keys empty/missing. D should check required keys non-empty, not just file exists. Also file missing but env vars provide values? Need ensure X in both directions. The current guard asserts file exists only when ignored; that's a proxy that is wrong both ways: file exists doesn't mean keys present; file missing doesn't mean credentials unavailable if env vars set. D must check effective config, not file presence. Good point.

Also "存在 ≠ 有意": The `.env.local` duplicate might be an accidental artifact, not designed fallback. Don't infer design. The guard's two states may be sediment. Need mention in Q3.

Let's structure final answer:

Start with "裁决摘要" maybe:
- Q1: 漏了 F: tracked indirection to out-of-tree secret (symlink/junction/pointer) — cheap A-like. Also unignore is half-only, skip-worktree is half/dangerous. Main missing shape is F.
- Q2: Naive D is half. Corrected D' can be complete for detect+recover if per-key semantics, no plaintext copy. Hard fail all keys is new SPOF. Out-of-repo redundant copy conflicts J unless encrypted/secret-manager or replaced by provider recovery. Correct failure semantics: required fail closed; optional loud degraded; CLI command-scoped; web readiness.
- Q3: Delete `.env.local`. Don't keep for guard. If doing D backup, move single encrypted copy outside; if doing B, create then; today zero benefit.
- Q4: A/B migration is overengineering given H. Choose D' (or F if proven). Falsifiable: if any secret not reobtainable within RTO, or `git clean -Xf` is automated/frequent, or restart blocked prevents D from active, then D' wrong and need F/A.
- Q5: Criteria table with guard, known bad sample, auto path.
- Q6: Most likely self-test error: C (hash prefix not full) or A (unreachable/reflog not checked). Most unearned: H. If H wrong, decision flips.

Need be careful: Q1 asks "有没有一种便宜的办法，能拿到 A 的根除性质（文件根本不在被删集合里）、又不需要迁移那 ~60 个读者？" Answer: Yes, F. Explain how:
- Real secret at `C:\secrets\app.env` outside repo tree, ACL restricted.
- In repo, at old path, a **tracked symlink** `.env` -> `C:\secrets\app.env` (or if directory, tracked symlink to file). Since `.env` is tracked, `git clean -Xf` cannot delete it. Since target is outside, clean cannot delete target. Readers still open `.env` and follow symlink. No migration.
- Caveats: Windows symlink requires privilege/Developer Mode; Git must have `core.symlinks=true`; if `core.symlinks=false`, checkout creates a plain text file containing target, breaking readers. Multi-session shared worktree: symlink is shared; target ACL must allow. Also some tools may resolve link and log path? Fine. Must test known bad: in disposable repo, create tracked symlink to outside target, run `git clean -Xf`, assert target exists and reader reads value; then run `git reset --hard`/`git checkout` and assert symlink remains. If not, F is a half fix.
- Alternative if symlink impossible: move secret outside and create a **tracked stub/loader**? That's migration. Or use **Windows directory junction** but Git tracking issue. Maybe mention junction if symlink not possible but must be proven; don't assume.

Also mention "unignore" as cheap but not root:
- If you remove file from `.gitignore`, `git clean -Xf` won't delete it because -X deletes ignored only. But `git clean -f`/`-fdx` will. It pollutes status. Not A. Half fix.

Also mention "skip-worktree" as cheap but dangerous:
- Track empty placeholder, locally put secret, `git update-index --skip-worktree`. `git clean` won't delete. But `git reset --hard`, `git checkout`, `git stash`, `git add -f` can wipe/leak. Also multi-session shared index. Not recommended.

Q2 details:
- Is D self-contained? D can be complete only if you define threat as "missing file is detected and rehydrated". But your D as stated is not:
  - hard fail all keys -> new SPOF
  - out-of-repo copy -> J conflict
  - no per-key requiredness
  - no coverage of all readers
  - no recovery drill
- Correct failure semantics:
  - Required keys: fail closed at **operation boundary**. For web: readiness false / no traffic; process can stay up for health. For CLI: nonzero before command side effects.
  - Optional keys: degraded but loud; health endpoint + warning with key names; no silent.
  - Never import-time hard fail for unrelated CLI commands? Actually config loader imported by modules; if precheck at import time, even `--help` fails. Better explicit `preflight()` called by service start and command entry.
  - Redact values; log key name, source file, action.
- Copy vs J:
  - J says don't use file copies. A backup is a copy. The only reconciliation: if deletion is non-disaster, don't keep local copy; provider is the copy. If you need local copy, make it a secret-manager entry/DPAPI-encrypted blob, not a second plaintext `.env`; single access-controlled copy; rotation procedure updates both. But then you are accepting expanded exposure; only if RTO demands. Since H says hours, don't.

Q3:
- Delete `.env.local`. Reasons: zero resilience, duplicate rotation, violates J, guard's fallback only for inactive tracked-state. If you later do B, create fallback then and migrate loader. If you do D backup, move a single encrypted copy out, not `.env.local`. The guard's ignored-state should not require it.

Q4:
- A/B overengineering? A is root prevention, not optimization, but cost/benefit: 60 readers + restart + half-fix risk vs non-disaster loss. Yes, overengineered for current threat. B especially: recreating rolled-back half fix; high risk unless you migrate unified loader and all readers. Choose D' (corrected) as primary. If F proven, F can replace D's prevention gap. But I'd not do A/B.
- Falsifiable condition: 
  - Observation: any of the 15 secrets cannot be reissued in <RTO without invalidating clients / requires coordinated downtime; or
  - `git clean -Xf` is invoked by automation/another user weekly/daily; or
  - D's precheck cannot be activated because web restart remains blocked and the web process is the consumer that matters; or
  - A secret is actually leaked (A false) or history rewrite unverified (reflog/unreachable objects).
  If any, switch to F/A + rotation and backups.

Q5:
Need table. Let's draft concise.

Assumptions for Q5: I present for D' (corrected D). If choosing F, add F guard.

Criteria table columns: 判据, 已知坏样本, 通路.

1. Effective required keys non-empty at startup.
   - Guard: `preflight_required` checks effective config (after loader/env overrides) for all required keys; exits nonzero/readiness false. Known bad: temp env with `DB_PASSWORD=""` or file missing. Must red. Auto path: runtime service/CLI startup; pre-commit runs unit test that calls preflight against bad fixture and asserts nonzero. If not in pre-commit hook, not exist.
2. No silent skip.
   - Guard: loader missing file raises; known bad: delete temp credential file; if loader returns `{}` and modules continue, test red. Pre-commit.
3. Optional keys loud but nonfatal.
   - Guard: missing optional key returns degraded + warning; known bad: omit `SENTRY_DSN`; if no degraded status, red. Pre-commit.
4. All production readers covered.
   - Guard: static scan for direct `.env`/`.env.local` reads outside allowlist. Known bad: add `evil.py` opening `.env`; hook red. Pre-commit.
5. No duplicate plaintext secret files in repo.
   - Guard: scan working tree (including ignored) for files matching secret values or `.env.local` with same hash as main. Known bad: `cp .env .env.local`; hook red. Pre-commit.
6. No secret values staged/committed.
   - Guard: compare staged diff to current credential values; known bad: stage `SECRET_KEY=<actual>`; hook red. Pre-commit.
7. Required-key inventory matches provider recovery list.
   - Guard: `secrets.required.yaml` enumerates each required key and provider. Known bad: add required key in loader not in yaml; hook red. Pre-commit. This supports H.
8. Restart/reload effectiveness.
   - Guard: pre-commit asserts web startup path calls preflight before serving. Known bad: remove call; static test red. Actual runtime: after restart, stop condition. If restart blocked, D is half for web.
9. Clean deletion drill.
   - Guard: temp repo integration: place fake secret, run `git clean -Xf`, start CLI/preflight, expect nonzero. Known bad: if preflight still succeeds, red. Pre-commit (or daily if allowed? But per discipline, pre-commit).
10. No reliance on file existence as proxy.
   - Guard: tests with file exists but required key empty, and file missing but all required keys provided via env/secret manager (if supported). Both must be handled correctly. Known bad: file exists empty -> preflight green; red. Pre-commit.

Need maybe not too many. But Q5 asks "无论你选哪个". We can give criteria for chosen D'. Maybe 6 criteria enough.

Need explicitly say: Each guard must be invoked by the FATAL pre-commit hook. A standalone script not called by hook = nonexistent. The runtime preflight is not a pre-commit hook, but its test/wiring is. The actual runtime preflight is an automatic runtime path; if you don't count it, then only the pre-commit assertion exists. We must be explicit: "判据 X 住 runtime + pre-commit wiring; 判据 Y 住 pre-commit." For the hard discipline, I can say: "所有可复跑判据都必须在 pre-commit 中被点名执行；否则按第1条视为不存在。运行时的 preflight 是产品行为，不是本仓断言；它的存在由 pre-commit 的 wiring test 断言。"

Q6:
- Most likely self-test error: C. Because "同 sha256 前缀" is not full hash; cannot claim byte-identical. Need `sha256sum` full. Also A is second: history rewrite without `git reflog expire --expire=now --all && git gc --prune=now` and `git fsck --unreachable` can leave objects; `git log --all` misses reflog. But if cat-file invalid, maybe okay. Which is "most likely"? I'll say C is the most likely measurement error; A is the most likely security-relevant measurement gap. The question asks "哪一条最可能是我自测错了的？" I can answer "C, unless you actually have full sha256; if you only have prefix, that's a self-test gap. A is a close second if you didn't prune reflog/unreachable." That covers.
- Most unearned: H. It is operational assumption doing all the work. If false, decision flips from D to F/A/backup. Also "all secrets reobtainable in hours" not proven by code; need a table per secret with owner, provider, rotation procedure, dependency. Until then, D is not justified. 
- Maybe also mention E is doing work? If E wrong (unified loader actually reads `.env.local`), B might be less costly. But H dominates.

Need final in Chinese, with headings Q1-Q6. Keep moderate length. Desired oververbosity 5. We can be thorough but not insane. The final should be around maybe 3000-5000 Chinese chars? We have enough.

Let's refine specific technical points.

**Git clean behavior**:
- `git clean -Xf` deletes only ignored files. If path is tracked, it won't delete. If path is a tracked symlink, it won't delete. If target outside, clean won't touch. This is the key.
- Need note: If the symlink itself is ignored and untracked, clean deletes it; so must be tracked. If tracked symlink's target is outside, secret not in repo. But the symlink path is in repo. The commit contains only link target string, no secret. This is A's root property for clean deletion.
- Windows: Git for Windows may not create symlinks unless `core.symlinks=true` and Developer Mode/admin. If not, it creates a plain file containing target. That would break readers. So must test. If symlink not viable, maybe use **NTFS junction for directory**? But Git can't track junction as symlink? Actually Git for Windows can track symlinks only if core.symlinks true. Junctions are not symlinks? They are reparse points. Git may treat as directory? Not track. So don't rely.
- Another cheap root: **Move secret to a file outside repo and use a hardlink at old path, and keep old path tracked?** Let's examine if this could avoid symlink privilege. Suppose old path is tracked as empty file. You delete it and create a hardlink to outside secret at old path. The old path is tracked (index has empty blob). Working tree file now has secret content; Git sees modification. You can `git update-index --skip-worktree -- .env` to hide. `git clean` doesn't delete because tracked. But `git checkout` may overwrite. Not root for git operations. Worse. Not recommend.
- Could use **NTFS hardlink with old path untracked but not ignored**. `git clean -Xf` won't delete because not ignored. But `git clean -f` will. Not root. If old path tracked? Then leak risk. So no.

**D hard fail semantics**:
- Need define "required" per key. Maybe a manifest:
  ```yaml
  required: [DB_PASSWORD, JWT_SECRET]
  optional: [SENTRY_DSN]
  ```
- Preflight reads effective config: loader + `.env.local` override + hardcoded candidates? Actually if some readers hardcode absolute paths, preflight must use the same resolution order. If not, it may false-positive/false-negative. This is "代理量双向错": file existence as proxy. Need check effective values.

**Out-of-repo backup**:
- If H says reobtainable, no local backup. But if you keep one, it's a secret copy. J says don't use file copies. Reconcile by:
  - Use provider as backup.
  - Or use OS credential manager / secret manager; not a file copy.
  - Or encrypted with DPAPI/age/GPG; ACL restricted; not in repo; single copy; rotation runbook updates it. But still a copy; only if RTO < reobtain time.
- The current `.env.local` is a plaintext byte-identical copy in same deletion domain. Zero.

**Q5 guards known bad samples**:
Need ensure "guard拿已知坏样本喂一遍，证明它会红" means for each guard, we must run with bad sample and see guard fail. I'll phrase "坏样本：...；若守卫仍绿，则守卫坏". That's standard.

Let's write final.

Potential final structure:

```
先给裁决：
Q1: 漏了 F：tracked indirection (symlink/junction) to out-of-tree secret. 这是你要的便宜 A。另有两个半形状：unignore、skip-worktree。C 确实不可能。E 不是设计。
Q2: 你说的 D 是半个。D' 才完整...
...
```

Need be concise but complete.

Let's draft Q1 in detail.

Q1:
- 选项空间漏了 F: **“路径在仓库内，真实文件在仓库外，路径本身是 tracked 间接层”**。
  - 例：真实文件 `C:\secrets\app.env`；仓库内 `.env` 是 tracked symlink 指过去。读者仍读 `.env`。`git clean -Xf` 不删 tracked `.env`，也删不到外部 target。无需迁移 60 读者。
  - 前提：Windows symlink 可用、Git `core.symlinks=true`、checkout 不把它降级成文本；工具打开 `.env` 会 follow。必须用已知坏样本测：临时仓库，tracked symlink 指向外部，执行 `git clean -Xf`，断言 target 仍在且读取成功；再 `git reset --hard`/`git checkout` 测 symlink 是否保留。若失败，F 是半修复。
  - 如果 symlink 不可用，另一个便宜但非根除的是：把该文件从 `.gitignore` 拿掉（`git clean -Xf` 不删未忽略文件），但 `git clean -f`/`-fdx` 仍删，且污染 status ⇒ 只做一半，不建议。
  - 不推荐 skip-worktree/hardlink 到外部：clean 可能不删，但 reset/checkout/stash/add 会擦掉或泄漏，且多会话共享索引更危险。

Q2:
- D 不是自成一体的完整设计，是半个。原因...
- (a) hard fail all keys -> new SPOF. Correct: required fail closed, optional loud degraded, command-scoped, web readiness not crash loop. Redact.
- (b) J conflict: provider is backup. If must local, encrypted/secret manager single copy, not second .env. H says non-disaster so no local plaintext backup.

Q3:
- Delete `.env.local`. It doesn't satisfy guard today. Guard's fallback only for tracked-state design that was rolled back. If later B, create then. If D backup, move encrypted out, not leave.

Q4:
- A/B overengineering given H. Choose D' primary. If F proven, F is cheap root and can replace D's prevention gap; I'd not do A/B. Falsifiable condition: H false / clean automated / restart blocked / F proven. If any, choice flips.

Q5:
- Table.

Let's create table in final. Need ensure not too wide. Use bullet list.

```
判据 1：Required keys effective non-empty.
Guard: preflight_required.
坏样本: temp file missing DB_PASSWORD or empty.
通路: runtime service/CLI start + pre-commit unit test asserting it fails. If not in pre-commit, not exist.
...
```

Maybe 6 criteria enough. Let's include the most important.

Q5 table:

1. **缺失文件/键必须红**：preflight 检查 effective required keys。坏样本：删临时文件或置空 `DB_PASSWORD`。通路：runtime startup；pre-commit 跑 fixture 断言非零/readiness false。
2. **可选键降级但响亮**：坏样本：缺 `SENTRY_DSN`，若 health 无 degraded 或日志无 key name，红。通路：pre-commit 测 health/warning；runtime health。
3. **所有读者覆盖**：静态扫描直接读 `.env`/`.env.local` 和硬编码绝对路径。坏样本：新增 `evil.py` 打开 `.env`。通路：FATAL pre-commit。
4. **仓库内无重复明文**：扫描 tracked+untracked+ignored 中与主文件同 hash 的副本。坏样本：`cp .env .env.local`。通路：FATAL pre-commit。
5. **staged diff 无秘密值**：比较 staged diff 与当前凭据值。坏样本：stage `SECRET_KEY=<实际值>`。通路：FATAL pre-commit。
6. **清理删除演练**：临时仓库放假凭据，跑 `git clean -Xf`，再跑 preflight，必须红。坏样本：若 preflight 仍绿，守卫坏。通路：FATAL pre-commit（如果太慢，至少每日？但按纪律，不在 pre-commit = 不存在）。
7. **恢复清单存在**：每个 required key 有 owner/provider/rotation。坏样本：loader 加 required key 但 yaml 无条目。通路：FATAL pre-commit。
8. **wiring 断言**：web startup 调 preflight before serve。坏样本：删调用，静态测试红。通路：FATAL pre-commit。实际生效需重启；I 未清前只算 CLI 完成。

Need mention "代理量双向错": Don't use file existence as guard. Use effective required keys. In criteria 1, include file exists but empty; file missing but env provides values. Good.

Q6:
- Most likely self-test error: C. "sha256 前缀" not full; if only prefix, cannot say byte-identical. Also A second: if no `git reflog expire --expire=now --all && git gc --prune=now` and `git fsck --unreachable`, old objects can remain; `git log --all` misses reflog. 
- Most unearned: H. It's operational assumption. If any key not reobtainable in hours or rotation breaks clients, D insufficient; switch to F/A + encrypted backup. Also if `git clean -Xf` is automated, D's detection-only may be unacceptable.

Need final not too long but covers. Let's compose in Chinese with clear headings. Ensure direct answers. Use "⛔" maybe.

Let's write final.
