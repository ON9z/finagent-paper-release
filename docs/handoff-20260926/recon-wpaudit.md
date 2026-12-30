# recon-wpaudit —— H1(=#34) pre-commit 钩子死锁 核验报告

只读取证。⛔ 未编辑任何源码/配置,⛔ 未 git add / commit / checkout,⛔ 未建 worktree,⛔ 未打印任何凭据。
运行过的唯一命令是 `scripts/audit_write_paths.py --no-save`(只读模式,理由见 §(f))。

## 0. 哪半实测 / 哪半读码(先声明,免误读)

| 结论 | 强度 |
|---|---|
| `_load_prev` 仍只读 HEAD、无 index 分支 | **实测**(读源码 + `git log -S` 计数) |
| `git show :<relpath>` 本仓可用、rc 有区分力 | **实测**(rc=0 / 负对照 rc=128 / blob sha 比对) |
| ⑧ 分支的三步恢复法缺 `--no-verify` | **实测**(逐字读 `.githooks/pre-commit` 全部 8 个 `COMMIT BLOCKED`) |
| ⑧ 分支可达(情形 P: 含 .py) | **实测** —— 但**是队长的现场证据,不是我的**;我的那一半只是控制流静态推演,**两者吻合** |
| 情形 L(不含 .py)= 真非终止循环 | **静态推演 + 旁证**(45 次快照单文件提交),**未端到端实跑** |
| 处方判据 `--no-diff` 看 rc | **实测(源码即证)**: rc 恒 0;且它会写快照文件 |
| 「`git add` 后 `:` 形态返回新内容」 | ⛔ **未核**(需写 index) |

## 1. 现状: 仍在(未修)

- 源码 `scripts/audit_write_paths.py:_load_prev`(:502-506)仍写死 `HEAD:`;
  `git log -S 'f":{SNAPSHOT'`(索引形态)**0 命中**,`-S 'f"HEAD:{SNAPSHOT'` **1 命中**;
  `:496-513` 区域历史上只被 2 个提交碰过(`19de3fe` / `35e969c`)⇒ 自建基线以来没动过。
- `.githooks/pre-commit` 的 diff 分支(行 299-319)仍缺 `--no-verify`。
- 账本同判:`docs/backlog-master-20260917.md` H1 行(:2002)=「未修」、#34 行(:2280)=「开」。
- `docs/backlog-dupe-map-20260924.md`(:94 `| H1–H3 | 34–36 |`)证实 **H1 与 #34 是同一缺陷** ✓。
- 顺带排除「钩子不生效」:`git config --get core.hooksPath` = `.githooks`,`.git/hooks/pre-commit` 不存在 ⇒ 钩子是活的,无影子副本。

## 2. docstring 原文(逐字,`scripts/audit_write_paths.py:_load_prev` :497-499)

```
"""读上次快照(优先 HEAD 提交版本, 保证 diff 基准 = HEAD 而非被本地落盘污染的工作区文件)。
无 HEAD 基准(首次提交前)返回 None, 由调用方 fail-loud 提示「无基准, diff 跳过」。
⚠ 绝不回退工作区文件: 否则 HEAD 无快照时自己比自己, diff 恒空=自欺(假阴性)。"""
```

**它到底禁了什么**:**字面上只禁「回退工作区文件」** —— 全文没有 index / staged / `git show :path` 任何字样
⇒ 处方的「读 index 不违反该 docstring」**字面成立** ✓。
⚠ 但同一段末尾的 ⚠ 句给了**理由**(「自己比自己 ⇒ diff 恒空 ⇒ 假阴性」),而**索引介质在同一个方向上也会自欺** —— 见 §7.3。

## 3. `_load_prev` 现在怎么取基准(原文,5 条出口)

- :502-506 唯一取基准处:
  `subprocess.run(["git", "show", f"HEAD:{SNAPSHOT.relative_to(ROOT).as_posix()}"], … cwd=ROOT, timeout=10)`
- :507-508 `if out.stdout is None: raise RuntimeError(…)`
  —— ⚠ 这个 `raise` **不在** :511 `except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError)` 的捕获类内
  ⇒ 逃出 `main` ⇒ rc=1 ⇒ hook 落「scanner crashed」支(设计如此,只记一笔)。
- :509-510 `if out.returncode == 0 and out.stdout.strip(): return json.loads(out.stdout)` —— 成功**且非空**才返回。
- :511-512 三类异常 ⇒ `pass` ⇒ :513 `return None` ⇒ `main` rc=3(无基准)。
- 取不到(rc≠0 或空)⇒ 落空 ⇒ :513 `return None`(同上)。

⇒ **没有任何分支读 index 或工作区**,与缺陷描述一致。

## 4. (c) `git show :<relpath>` 在本仓能不能用: 能(只读实测)

- `git status --porcelain` **全空** ⇒ 没有已 staged 路径可用(与 lead 预判一致)。
- 改用**已提交文件**做无副作用探测(⛔ **未 `git add` 任何东西**):
  - `git show :docs/write-path-audit.snapshot.json` ⇒ **rc=0**
  - 负对照 `git show :no/such/file.json` ⇒ **rc=128** ⇒ rc 有区分力,不是恒 0
  - `git rev-parse :<path>` = `git rev-parse HEAD:<path>` = `c9c9641481e75075bc3eb96e078dbf82c316e46d`
  - `git show :<path> | wc -c` = **25700**(非空);git 2.54.0.windows.1
- ⇒ 机制上「索引优先 + HEAD 兜底」在本仓**可实现**(`:` 形态取的就是 index 里的 blob)。
- 顺手消掉一个假疑点:工作区快照 26188 B / 489 行,blob 25700 B ⇒ 差 488 ≈ 行数 ⇒ **CRLF(工作区) vs LF(blob)**,
  ⛔ 不是「文件与索引不一致」(`git status` 全空已证);`json.loads` 对两者等价。

## 5. (d) `.githooks/pre-commit` 全部分支(8 个 `COMMIT BLOCKED`)

| 分支(行号附注) | 恢复步骤要点(原文) | `--no-verify` |
|---|---|---|
| 大规模删除(56-64) | `Then re-run with:  git commit --no-verify  (after verifying)` | **有** |
| 围栏(90-98) | `Fix: add or delete ONE fence there, then re-run: python scripts/fence_check.py --strict` | 无(可修类) |
| 文档数字(139-147) | `Fix the docs above, then commit again.` | 无(可修类) |
| evals 两向夹逼(174-188) | `三种可能…a) 改契约⇒同步 fixture b) 判据改严 c) 改松` + `本地复现…` | 无 ⚠(b 档「判据被改严」可能**不可修** ⇒ 该支没有出路,建议另立一条) |
| 快照与 .py 同批(211-218) | `correct: commit the snapshot alone (--no-verify), then the code through this hook.` | **有** |
| rc==3 无基准(243-255) | `git commit --no-verify -m 'chore(audit): refresh write-path baseline'` | **有** |
| rc≠0 扫描器崩(280-296) | `git commit --no-verify` + `and re-run the scanner afterwards` | **有** |
| **diff 非空(299-319)** | `python scripts/audit_write_paths.py --no-diff   # refresh snapshot baseline` / `git add docs/write-path-audit.snapshot.json` / `git commit again` | ⛔ **缺** |

⇒ 处方 ② 指认正确:**⑧ 是唯一「把自己再推回同一分支且不给路」的那一支** ✓。
文件头(行 12)有全局 `Bypass any block with: git commit --no-verify`,但**失败时打印的消息里没有它**。

## 6. (e) 可达性 —— 分两种情形,结论不同

触发条件(控制流):staged 含 `\.(py|json|ya?ml|toml|ini|conf)$`(199-202 闸) ∧ 快照**未**同批(否则 211 先拦) ∧ rc=0 ∧ diff 非空。

### 情形 P(改动含 `.py`)—— 走得到,但**不会永久死锁**
- 队长的现场证据(提交 `#116`)已实测:⑧ 触发;照它的三步做完 ⇒ staged = .py + 快照
  ⇒ **⑤(ALONE,行 211)在扫描器(行 227)之前触发** ⇒ 二跳。**这与我的静态推演逐字吻合** ✓。
- ⚠ 我的补充:⑤ 的消息**自带 `--no-verify`** ⇒ 第二跳有出路 ⇒ **「刷新快照那次提交永远过不了」在 P 下不成立**,
  准确说法是「⑧ 打印的三步走不通 + 多一跳」。
- ⚠ 但二跳有个副作用:若用户就在 ⑤ 那里跑 `git commit --no-verify`(而 .py 仍 staged),
  则该 commit **同时**绕过写面闸与 09-18 的大规模删除守卫(这是 §5 之外的另一条,别当已结论)。

### 情形 L(改动**不含** `.py`,但含 config/json/yaml/toml/ini/conf)—— ⭐ **真的非终止循环**
- ⑤ 的触发条件是 `grep -E '\.py$'` ⇒ 无 .py 时**不触发** ⇒ 扫描器照跑;
  而 `_load_prev` 只读 HEAD ⇒ 刷新后的快照**不在 HEAD** ⇒ diff **仍非空** ⇒ **原样再打印同一段三步** ⇒ 照它做永远过不去。
- **旁证**:快照单文件提交共 **45** 次(`git log -- docs/write-path-audit.snapshot.json | wc -l`),
  最近三次 `--stat` 均 `1 file changed`(`eccdc7a` / `341cc2a` / `222bf4b`,pyfiles=0)。
  这类提交按构造**必然**落到 ⑧ ⇒ 那 45 次只能靠 `--no-verify`(来自行 12 或
  `docs/task-board.md` 的「写路径审计钩子死锁」四步流程,其步骤③逐字写着 `git commit --no-verify`)通过
  ⇒ **⑧ 打印的三步在真实使用中确实不够用**。
- **L 的可构造入口(本仓现存)**:`docs/observation-layer-config.json` 与 `docs/observation-tracker-config.json`
  各含 1 个 `place_order` 字符串(step7_config_refs 扫描面;`SNAPSHOT` 自身被 :266 排除)
  ⇒ 增删该字符串即改变 `config_refs` 维 ⇒ diff 非空。⚠ 该维 key **不含行号** ⇒ 纯位移不触发。
- ⇒ **处方 ① 只治情形 L;情形 P 下 ① 不起作用**(⑤ 在扫描器之前就拦了,与 `_load_prev` 无关)。

## 7. (f) 判据能否区分

### 7.1 处方那条判据 ⛔ 完全不能区分,而且**它会写盘**
- `--no-diff` ⇒ `args.no_diff=True` ⇒ 整个 `if not args.no_diff`(:644-673)被跳过 ⇒ `no_baseline` **恒 False**
  ⇒ `main` 末行 `return 3 if no_baseline else 0` ⇒ **rc 恒 0**,与「改没改写面」无关;
  且 `--no-diff` 同时**抑制了 diff 打印** ⇒ 连 `[+-]` 行都看不到。
  ⇒「改后 rc=0」**不是证据**(未改时同样 0)⇒ 判据**恒真**。
- ⚠ **处方未提的风险**:`--no-diff` **不是只读命令** —— `main` 里 `if not args.no_save:` 会
  `SNAPSHOT.write_text(...)`(:700-701)。在**共享工作树**里跑它 = 改一个 tracked 文件。只读形式是 `--no-save`。

### 7.2 实测(本报告唯一一次运行)
`python -X utf8 scripts/audit_write_paths.py --no-save` ⇒ **rc=0**,`^  [+-] ` 行数 = **0**,
DIFF 段打印 `(无变化)`;跑完 `git status --porcelain` 仍全空(快照未被写)。
- 运行理由:`--no-save` 下唯一写面(:700-701)被关闭;脚本无任何 DB 连接(grep 只有 :502 的 `git show`)
  ⇒ 纯只读 ⇒ 可跑。
⇒ 这给出 (f) 追问的**未改基线**:干净树 = rc 0 + 零 diff 行。

### 7.3 有区分力的判据(我给的设计,**未跑**)
两向夹逼只有组合式:
- ⓐ 改一处 `.py` 写面、**不** stage 快照 ⇒ `--no-save` 应打印 `[+-]` 行 —— **PASS 侧**(未修时也应如此,只作基线)。
- ⓑ **把刷新后的快照 `git add`(只进索引、不提交)再跑 `--no-save`** ⇒ 修好后应为「无变化」,
  **未修时应仍打印 `[+-]` 行** —— **FAIL 侧,只有它能区分**。
- ⛔ ⓑ 需要写 index ⇒ 按规矩 2 我没做 ⇒ **「修好后 ⓑ 变绿」我只做静态论证**(基线 blob 从 HEAD 换成 index,
  而 index 可被 `git add` 前移而无需 commit ⇒ 死锁条件消失),**未实证 `:` 形态在 add 之后返回新内容**。
- ⚠ 静态推演里处方未提的代价(标注: **推断**):① 让基线=索引后,**先 stage 刷新后的快照**即可让 diff 恒空
  (索引里的快照正是从当前工作区生成的)—— 那正是 docstring ⚠ 句命名的「自己比自己 ⇒ 假阴性」,只是介质从工作区换成索引。
  对**含 .py** 的提交,⑤ 守住了这道门;对**不含 .py**(情形 L),⑤ 不触发 ⇒ 快照会与该改动**同批**落地且无人复核。
  ⇒ ① 用一个**看得见的循环**换了一个**看不见的放松**
  ⇒ 建议 ① 与 ② 同批做,并**同时**把 ⑤ 的条件从 `\.py$` 放宽到「同批含任何被扫描类型」。

## 8. 未核项(含原因)

1. `git add` 之后 `git show :<path>` 返回新内容 —— 需写 index(规矩 2)⇒ 未核;只核到「语法可用 + 索引项存在 + 与 HEAD 同 blob」。
2. 「修好后 ⓑ 判据变绿」—— 需写 index ⇒ 未核(仅静态论证)。
3. 情形 L 的**端到端实跑**(真改 config 再提交)—— 需 commit/写盘 ⇒ 未核;用控制流静态推演 + 45 次快照提交作旁证。
4. ⑧ 分支历史上被真人走到过的**直接**日志 —— 钩子不落日志,无法回查 ⇒ 未核
   (⚠ 现由队长的 `#116` 现场证据补上「可达」这一条,强度=一手但非我实测)。
5. `.githooks/pre-commit` 自述「keep this file ASCII-only」(行 31)却实测 **25 行含中文**(共 322 行,首个中文行 69)
   ⇒ ⛔ **未判定其作用域**(该 NOTE 写在「大规模删除守卫」段内,是否约束全文件 = 修饰语问题)⇒ 登记,**不并入 H1**。

## 9. 我推翻的处方或描述

1. **推翻「刷新快照的那次提交永远过不了」的全称性** —— 只在**不含 `.py`** 的改动(情形 L)上成立(真非终止循环);
   含 .py 时 ⑤ 会插进来并自带 `--no-verify` ⇒ 只是「打印的三步不完整 + 多一跳」,不是无出路。
2. **推翻「跑 `audit_write_paths.py --no-diff` ⇒ 看 rc」这条验证法** —— rc **恒 0**
   (`no_baseline` 只在 `not --no_diff` 时置位),且该命令**会写快照文件**(共享工作树里会污染 tracked 文件)。
   有区分力的那半必须用 `--no-save` + 一次 `git add`(后者我未做,只给设计)。
3. **部分推翻「① 不违反 docstring」的引申** —— 字面不违反 ✓,但它**同一句给出的理由**(自欺/假阴性)在索引介质下**同样成立**
   ⇒ ① 应与「放宽 ⑤ 的 `.py` 条件」同批落地,否则 L 路径只是把循环换成了静默放松。

## 10. 附加说明(与 H1 无关)

- ⚠⚠ **本文件所在目录 `docs/handoff-20260926/` 并没有被 gitignore**(我一开始据 `git check-ignore` 的**目录+尾斜杠**形态判反了,现订正)。
  四种通路里三条判「未忽略」:`git check-ignore docs/handoff-20260926/recon-wpaudit.md` ⇒ **rc=1**;
  `git check-ignore docs/handoff-20260926`(无斜杠)⇒ **rc=1**;`git status --porcelain` ⇒ **`?? docs/handoff-20260926/`**;
  **决定性**通路 `git add -A --dry-run -- docs/handoff-20260926/` ⇒ **会加入 4 个文件**(我这份 + `recon-cboard.md` / `recon-daemon.md` / `recon-ws.md`)。
  仅「带尾斜杠」那一种形态报 rc=0,而它指向的 `.gitignore:161` 实测是**空行**(`docs/handoff-20260925/` 才在 :58 被忽略)
  ⇒ 该形态的输出**不可作判据**(本仓既有教训:判「会不会进库」只认 `git add -A --dry-run`)。
  ⇒ ⚠ 结论:任何会话一次 `git add -A` / `add .` 就会把这 **4 份 recon 报告**卷进仓库(与 09-25 那次交接报告被卷入库同型)。
  我**未改** `.gitignore`(不在我的授权面内)⇒ 处置归你。
- 相关既有材料:`docs/task-board.md`「🔒 写路径审计钩子死锁」四步流程(已含 `--no-verify`);
  `docs/evidence-20260919-defect-guardian.md` 的 `#34/H1` 行(前次复核已记残留 (a)(b)(c),(b) 即本次这条)。
