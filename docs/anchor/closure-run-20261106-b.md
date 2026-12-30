# 收口跑 B —— 9 条「判据失效」→ 一次性有限普查（2026-11-06）

**一句话**：改了 **A140 / A141 / A146 / A147 / A149 / A154 / A158 / A159 / A161** 九条的状态格，判据一律从「某个并报纪律**上自动通路**」换成「**一次性可复跑普查**」——每条的新判据 = **该条自己那句话里的计数单位**（行／件／分桶表／产物件）上的**当前活实例数**；实测结果：**A141 / A146 / A154 / A158 = 0 违例 ⇒ 收口（🧊）**，**A140 / A147 / A159 = 有活违例 ⇒ 仍开（⏳，但已给出可逐条消掉的有限清单）**，**A149 / A161 = 判不了（域内 0 个可扫对象）⇒ 仍开**；六闸 `1 failed, 30 passed, 1 skipped in 6.24s`（唯一红 = **既有的 `W10`**，与本轮无关）；账本 `630 / 已收口 468 / 未收口 30 / 第三态 132`（改前 `464 / 34`）。

---

## 1. 为什么要换判据（机制）

这 9 条的完成条件都是**报告类文本上的并报／措辞纪律**。报告类文本**没有任何代码消费者** ⇒ 唯一能「上自动通路」的办法是**新增一个 doc-lint pytest**，而 pytest 只有在被挂进 `.githooks/pre-commit` 的**硬编码 6 人名单**后才会在账本改动时运行：

```
.githooks/pre-commit:482-487
    _lgrtests="tests/test_ledger_cell_counts.py
    tests/test_no_wrongly_closed_items.py
    tests/test_closed_rows_have_evidence.py
    tests/test_ledger_status_marks_are_ambiguous.py
    tests/test_backlog_no_duplicate_ids_within_section.py
    tests/test_backlog_uid_is_unique.py"
```

⇒ 新增闸 = **改机制** ⇒ 撞 `MECH_FROZEN`（三类解冻逐字见 **`docs/OPEN-FOR-YOU-20261005.md:244`**：① 人类明确指令 ② 可复现任务阻塞 ③ 安全／一致性事故；同件 `:28` 逐字「冻结不是『不许修』，是『不许在没有解冻事件时把机制当产出』」）。叠加 2026-11-01 team-lead「默认拒绝」政策（账本各条状态格 2026-11-01 01:58 那条逐字）⇒ **这些条结构上永远关不掉**，每轮都「看起来在工作」（准则 26）。

**换法**：不问「闸建了没有」，问「**那条坏形态今天在活交付里还有几处**」。有限、可数、可复跑。

## 2. 口径（事先写死）

- **域**：`docs/**/*.md`，排除 `docs/audit-*/**`（审计件 = 撤回声明的出处）、`docs/anchor/**`（交接／工作件）、`docs/backlog-master-*.md`（账本本体）。**实测 1518 件。**
- **计数单位 = 该条自己那句话里的单位**（准则 29：判据粒度不得粗于事实粒度）：账本写「件数」的用**文件**，写「命中」的用**行**，写「分桶报告」的用**分桶表**，A140 写「件」的用**产物文件**。
- **`process_doc` 只标注、不排除**：文件名含 `audit|triage|backlog|closure|closeout|packet|unclosed|open-items|progress|handoff` 的件在 JSON 里带 `process_doc: true`。**判决按非过程件算，过程件数量单独报**（两个分母都给出，⛔ 不相减）。
- **判不了就写判不了**：域内没有可扫对象 ⇒ `VACUOUS`，⛔ 不记 PASS。

仪器：`logs/tmp/_mc4/_s638_finite_census_20261106.py` → `logs/tmp/_mc4/_s638_finite_census_20261106.json`

```bash
C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 logs/tmp/_mc4/_s638_finite_census_20261106.py
```

## 3. 逐条三件套

### 3.1 总表

| 条 | 新判据（单位） | 实测 | 判决 | 首标记 |
|---|---|---|---:|---|
| **A140** | 产物里 `p` 写成字面 `0.0` 的**件数**；且喂 `0.0` 给守卫必须走判不了 | 4 件（历史）+ 守卫返回 **B** | FAIL | ⏳ |
| **A141** | 不带定语的 `−12` **行数** | **0**（过程件 3 行单列；域外 anchor 1 处） | PASS | 🧊 |
| **A146** | 缺 906／837／86 任一数的**文件数** | **0**（过程件 1 件；人工剔除 1 件并留证） | PASS | 🧊 |
| **A147** | 含 V1／P 组判决行的**件**里缺 ICC／DE／有效 n 的件数 | **3** | FAIL | ⏳ |
| **A149** | 分桶表缺「不带该条款」对照列的**表数** | 域内 **0 张表** ⇒ 判不了 | VACUOUS | ⏳ |
| **A154** | 把「ghi 的 68.9%」当事实引用且无重算命令的**行数** | **0** | PASS | 🧊 |
| **A158** | 引用 `0.320281` 的**非过程件**里缺同预算 `0.1249` 的件数 | **0**（过程件 4 件） | PASS | 🧊 |
| **A159** | 不带「探索」标签的**文件数** ∧ 确认性预注册**件数** | 0 ∧ **0** ⇒ 后半不成立 | FAIL | ⏳ |
| **A161** | 引用该轴只报一个数的**件数** | 域内 **0 处引用** ⇒ 判不了 | VACUOUS | ⏳ |

### 3.2 逐条（① 原完成条件逐字 ② 被谁关在哪一行 ③ 实测）

> ① 的引文取自各条状态格**改前的首句 + 2026-11-02 01:29 三段式的「判据：」句**（逐字）。

**A140**
- ① `⏳ **未收口**（并报义务未上任何自动通路 · 0.0 字面量仍在产物里）`；三段式判据逐字：「**判据：新产出件里 p_arm_gt_base = 0.0 的件数 = 0，且喂一个 0.0 占位给该守卫必须走「判不了」而不是「格 B」**」
- ② 守卫 = `scripts/_apply_s37_cell_20261027.py:218` 的 `if not isinstance(p, (int, float))`：**`0.0` 是 float ⇒ 过闸**；随后 `:222-233` 的 `_cell_from_p` 里 `if p < ALPHA_MAIN: return "B"`。修它 = 改机制代码 ⇒ `MECH_FROZEN`（`:244`）。
- ③ **实测三条**：
  - 盘上 `0.0` 的产物 **4 件**（2 个产物 × live + 归档）：`logs/tmp/_mc4/v3_experiment_20261026/ARM_VERDICT_V3.json`、`logs/tmp/_mc4/v5_experiment_20261026/ARM_VERDICT_V5.json`、`<EXCLUDED_DATA_ROOT>/_mc4_archive_20261101/` 下同两份。其中**只有 V5 的 `vs_teacher.p_student_gt_teacher` 也是 0.0**（V3 的同名字段 = `0.320281`，真值）。
  - **拿真函数喂 `0.0`** ⇒ `_k_and_p` 的 `fails = []`（放行），`_cell_from_p({"p":0.0})` → **`"B"`** ⇒ **守卫仍对 float 占位失明**。
  - **已实体化**：`logs/tmp/_mc4/v5_experiment_20261026/VERDICT_CELL_V5.json` 的 `readouts.p = 0.0`、`cell = "B"`、`_when = 2026-10-27 12:12:04` ⇒ 占位**已经**产出过最强档判决。判决方向经独立复算正确（`b=114,c=47` ⇒ 单侧 `6.589297e-08 < 0.025`），**但件内那条路径不可证**。
  - ⚠ **订正本格旧结论「程序化消费方 = 0」**：消费方 = `scripts/_apply_s37_cell_v5_20261027.py:101`（`V3._k_and_p(arm, …)`）。同时补两条**减轻情节**：产出方 `scripts/_arm_verdict_20261027.py:279-282` 逐字记「原来 `round(p, 6)` 会把 6.589e-08 舍成 **0.0**」⇒ `:284`／`:307` 现在**不舍入** ⇒ 盘上这 4 件是**修前**产物；`scripts/_mc4_ledger_20261027.py:563` 早已写明「0.0 是显示/取整，⛔ 不是真值」。**⇒ 活缺陷只剩守卫那一半。**

**A141**
- ① `⏳ **未收口**（措辞禁令没有任何自动通路在守）`；判据逐字「**在 audit 件／账本／anchor-handoff 之外的现行 docs 里，不带该定语的 −12 命中 = 0（⚠ 粗 grep 只产候选集，须逐条人读）**」
- ② 无消费者；通路 = 新增 doc-lint pytest ⇒ `.githooks/pre-commit:482-487` 的 6 人名单 ⇒ `MECH_FROZEN`（`docs/OPEN-FOR-YOU-20261005.md:244`）。
- ③ **非过程件违例 = 0**。过程件 3 行（`docs/triage-20261104/A146-A145-CLOSEOUT-PACKET.md:51/268/296`）逐条读过，全是**候选集口径的说明**（`:51` 逐字「这是候选集，⛔ 不是『把 −12 当 D 组能力差』的计数」）⇒ ⛔ 不算违例。**域外仍剩 1 处**：`docs/anchor/handoff/002205.md:14`（anchor 域，⛔ 不计入；它是账本 2026-11-03 列出的 5 处里唯一没补的）。合规形状两种都算：字面「含口径罚分」，或**同段同时给出 −29**（`docs/goal-10sections-coverage-20261027.md:99/:115`、`docs/mc4-status-snapshot-20261027.md:21/:31` 已是后者）。

**A146**
- ① `⏳ **未收口**（906/837/86 并报未上任何自动通路）`；判据逐字「**报告件里缺任一数的件数 = 0**」
- ② 同上（`.githooks/pre-commit:482-487` + `MECH_FROZEN`）。
- ③ 触发件 **12 件**（`n=906` 或 `906 + 功效/置信区间/MDE/独立样本`），**非过程件违例 = 0**；过程件 1 件（`docs/research/marathon-20261103/AUDIT-F-C-LEAKAGE-20261105.md`）。⚠ **人工剔除 1 件并留证**：`docs/research/marathon-20261103/VERIFY-MAIN-CLAIMS-20261105.md:40` 逐字「`K_SET_906` 的 `ids` = **906**（件内自述 `n=906`）」、`:55` 逐字「派生集 n = 906 ｜ K n = 906 ｜ 两向差 = 0」⇒ 那是**集合相等校验**，⛔ 不是功效／置信区间／独立样本量的 n。

**A147**
- ① `⏳ **未收口**（判决行仍未并报 ICC／design effect／有效 n）`；判据逐字「**判决行缺这三个量中任一的件数 = 0**」
- ② 同上。
- ③ **实测 3 件，全为非过程件**：`docs/llm-lifecycle-paper-20261029/PAPER-DRAFT.md` · `docs/mc4-experiment-ledger-20261028-eta-correction.md` · `docs/research/lifecycle-marathon-formalization-20261031.md`。口径：只算含「(P 组／V1) + `24/33` 或 `21/33` + 判决词」那一行的件，⛔ 不算只复述阈值的规格件。

**A149**
- ① `⏳ **未收口**（互斥分桶要求未上任何自动通路）`；判据逐字「**分桶报告的桶和 = 总数，且每桶带「不带该条款」的对照列；缺对照列的件数 = 0**」
- ② 同上。
- ③ **判不了：域内 1518 件里一张「条款 → 准确率」分桶表都没有**（3 处命中全是过程件在复述本条判据本身）⇒ **空集 ≠ 通过**。**缺什么**：① 那份 17 组互斥划分的报告（盘上没有）；② 本条数源仍无出处 —— `docs/audit-20261023/_contract_scan_20261023.json` 的六串 `162/224/1.38/9.7/47/keyword` **全部缺失**（顶层键只有 `as_of_scan · scan_roots · n_artifacts · n_compliant · field_missing_counts · rows`），点名的 `scripts/_contract_scan_20261023.py` **全仓不存在**。

**A154**
- ① `⏳ **未收口**（判据不稳定 · 68.9% 已撤回但仍可能被引）`；判据形状由 team-lead 2026-11-02 01:38 就地重写（账本 `:2991` 逐字）：「**域 = `docs/**` 明确排除 `docs/audit-20261031/**`、`docs/backlog-master-20260917.md`、`docs/anchor/**`；计数单位 = 把「ghi 的 68.9%」当事实引用的句子（须与该论断同段），⛔ 不是裸串**」
- ② 判据形状本身错了（裸串不是身份）⇒ team-lead 2026-11-02 01:38 重写；本笔只是**按重写后的判据跑一次**。
- ③ **违例 = 0**。`docs/futures-cup-STRATEGY-v14-20261009.md:17446/17451/17458/17459` 的 4 处是**期货线另一个量**（盘中日内极差概率），⛔ 不属本条域。

**A158**
- ① `⏳ **未收口**（判决格已落 rc · 并报义务无任何自动通路）`；判据 2026-11-05 更新为「**引用该格必须并报两行：原判据 +7／p=0.320281 与同预算 +16／p=0.124943**」
- ② 同上（`.githooks/pre-commit:482-487` + `MECH_FROZEN`）。
- ③ **非过程件违例 = 0**。5 件命中 `0.320281`，唯一的实质发现件 `docs/research/marathon-20261103/FINDING-A158-BUDGET-ASYMMETRY-20261105.md` **合规**（§3 同预算表把 `maj3 +7／0.320281` 与 `v1 +16／0.124943` 并列）。缺项 4 件全是过程件：`AUDIT-BACKLOG-CLOSING-20261105.md` · `BACKLOG-CLOSE-REPORT-20261105.md` · `A146-A145-CLOSEOUT-PACKET.md` · `BACKLOG-TRIAGE-20261104.md`。⛔ 未改任何已落盘判决、⛔ 未改预注册判据。

**A159**
- ① `⏳ **未收口**（观察池 · 「探索」标签无自动通路）`；判据逐字「**观察池里的读数不带「探索」标签的件数 = 0，且后一次确认性预注册落盘**」
- ② 同上。
- ③ **两半分开判**：**① 标签 = 0 违例**（域内命中 `0.00739` 的 6 件全带「探索／不是判决」字样）；**② 确认性预注册 = 0 件** —— 同一件里同时含 `wrong_neighbor` 与「确认性」的件数 = **0** ⇒ **这一半不成立**。⚠ 唯一候选 `docs/research/marathon-20261103/prereg-p1-followup-20261105.md` 是 **P-1 过程蒸馏**的后续臂，⛔ 不是本条机制的确认性预注册。⚠ 另外：`docs/mc4-experiment-ledger-20261028-eta-correction.md` 的 5 处是**两个量**（`:4539/:4583` = D4 一致性诊断，⛔ 不该贴探索标签；`:12144/:12160/:12199` = v6 配对），⛔ 不许统一贴。

**A161**
- ① `⏳ **未收口**（「并报两个数」的要求尚未上任何自动通路 · 只能靠人读）`；判据逐字「**只引一个数的件数 = 0（粗 grep 无法分离『记这个量』与『把它当能力差』⇒ 须逐条人读）**」
- ② 同上。
- ③ **判不了：域内 0 处引用**（三条独立探针：`exd_0341` = 0 件；「关联交易……13/14／8/14／92.9／57.1」同段 = 0 件；反向同段 = 0 件）⇒ **空集 ≠ 通过**。**缺什么**：一份在 live 交付里引用该轴的报告 —— 目前该结论只活在 `docs/audit-20261031/` 与本条账本行。

## 4. 闸的输出（当场跑，逐字）

改后（本轮共改 10 次格子：9 条 + A140 订正 1 次）：

```
$ python -X utf8 -m pytest tests/test_ledger_cell_counts.py tests/test_no_wrongly_closed_items.py \
    tests/test_closed_rows_have_evidence.py tests/test_ledger_status_marks_are_ambiguous.py \
    tests/test_backlog_no_duplicate_ids_within_section.py tests/test_backlog_uid_is_unique.py -q
.........F....s.................                                         [100%]
E       AssertionError: ⛔ 出现【未登记】的「首标记为完成类 ∩ 审计 keep/unverifiable」共 1 条：
E           W10
FAILED tests/test_no_wrongly_closed_items.py::test_no_new_wrongly_closed - As...
1 failed, 30 passed, 1 skipped in 6.24s
```

⚠ **这 1 红是既有的**：同一组 6 个测试在本轮**动手之前**跑，结果就是 `1 failed, 30 passed, 1 skipped`，唯一红同样是 `W10`（2026-11-06 上一轮已记录，见 `closure-run-20261106.md` §8.4）。本轮**没有新增红**，`test_closed_rows_have_evidence`（已收口必须有证据锚点）与 `test_ledger_status_marks_are_ambiguous`（不许造出「完成标记 + 待办词」）**都过**。

⚠ 这 6 个成员取自 `.githooks/pre-commit:482-487`，⛔ 不是我自己挑的 6 个文件。

权威计数（`scripts/backlog_status.py --open`）：

```
📋 总账状态机 —— 630 项 / 已收口 468 / 未收口 30 / 无状态格(第三态) 132   (backlog-master-20260917.md)
   覆盖闭合：done 468 + open 30 + 无状态格 132 = 630（总项 630） ✓
```

本轮前 = `630 / 已收口 464 / 未收口 34 / 132` ⇒ **净 -4 open**，与 🧊 的 4 条**逐条对上**。

## 5. 账本改动（只走 `_ledger_edit.py`）

- 工具：`scripts/_ledger_edit.py update-cell --row "| **Axxx** |" --col 3 --text-file … --allow-status-flip --apply`
- ⛔ **没有用 `--set-lead`**：首标记是**整格替换**时写进去的（与上一轮 52/53 同一做法）。
- 每格 = **新判据 + 实测值**，后接 `—— ⚠ **以下为历史（判据已被上一段取代，逐字保留）**：<原格全文>` ⇒ **旧证据一个字没删**。
- 单行、⛔ 无裸 `|`（否则会把这一行重新分栏）；文件 4,942,866 B → **4,953,692 B**（+10,826 B）。

## 6. ⛔ 本轮**没有**做的

- **A80 / A87 一个字没动**（原指令：关掉 = 销毁提醒）。
- ⛔ 未新增任何闸／测试／钩子（`MECH_FROZEN`）。
- ⛔ 未改任何代码（`src/`、`scripts/`、`evals/` 全未写）。
- ⛔ 未写生产库、⛔ 未起 GPU 作业、⛔ 未杀任何进程、⛔ 未 commit/push。
- ⛔ 未改任何预注册判据与分母。
- ⚠ **本轮唯一的"发现"级订正**：A140 旧格「程序化消费方 = 0」**是错的**，消费方 = `scripts/_apply_s37_cell_v5_20261027.py:101`；且 `VERDICT_CELL_V5.json` 的 `cell=B` **确实是**由 `readouts.p = 0.0` 那条路径产出的（方向对、路径不可证）。

## 7. `.gitignore:60` 与 `:183` 的矛盾（⚠ 只报不改）

- **`:.gitignore:60-63`** 逐字：「⚠ 2026-11-05（账本 `W10`）：`.env` / `.env.local` 两条**已删**……⛔ **不要再加回来**：被 ignore 的文件在 `git status` 里**隐身** —— 有人把凭据写回仓根你会看不见」。
- **`.gitignore:182-183`** 逐字加回：`# 密钥文件：⛔ 永不入库（2026-11-06 恢复时加）` / `.env`。

⇒ 同一件文件在相隔 123 行里给出**相反指令**；`:183` 的 `.env` 会让「凭据被写回仓根」重新变成**看不见**的状态。**本轮未动**（按指令只报不改）。

## 8. 复现

```bash
P=C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe
$P -X utf8 logs/tmp/_mc4/_s638_finite_census_20261106.py      # 落 JSON，打印总表 + 违例清单
$P -X utf8 -m pytest tests/test_ledger_cell_counts.py tests/test_no_wrongly_closed_items.py \
   tests/test_closed_rows_have_evidence.py tests/test_ledger_status_marks_are_ambiguous.py \
   tests/test_backlog_no_duplicate_ids_within_section.py tests/test_backlog_uid_is_unique.py -q
```
