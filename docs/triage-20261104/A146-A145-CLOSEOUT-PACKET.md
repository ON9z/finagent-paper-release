# A146 / A141 / A161 / A158 / A145 —— 收口包（只读审计 + 提案）

> 本件是**唯一写入**：`docs/triage-20261104/A146-A145-CLOSEOUT-PACKET.md`。
> 未改任何其它文件、未跑训练/GPU/API、未跑任何 `git` 写命令。
> 本件自身也遵守 A146：K 尺 = **906 行 / 837 唯一题面 / 86 唯一 skeleton**（下文所有 906 均按此行数口径读）。

## §0 我跑了什么（命令逐字）

**时刻**（`date "+%Y-%m-%d %H:%M:%S %z (%A)"` 的输出，逐字）：

```
2026-11-04 12:58:45 +0800 (Wednesday)
```

**工作目录**：`C:/Users/<USER>/finagent`

**账本行读取**（`docs/backlog-master-20260917.md` 每行是一条巨型单行，用 `awk` 取整行后 `fold -w 180`）：

```bash
for n in 2971 2975 2976 2988 2991; do
  echo "##### LINE $n #####"
  awk -v n=$n 'NR==n' docs/backlog-master-20260917.md | fold -w 180
done
```

**A146 发现域**（`docs/` + 仓根 `*.md`，排除 `docs/audit-20*`、`docs/backlog-master-*`、`docs/anchor/`、`docs/_digest/`、`docs/_recon/`）：

```bash
grep -rlP --include=*.md '(?<![0-9])906(?![0-9])' docs *.md 2>/dev/null \
  | grep -vP '^docs/(audit-20|backlog-master-|anchor/|_digest/|_recon/)' | sort
```

⇒ **88 个文件**（[实测]）。其中含字面 `K-906`/`K 906` 的 **49 个**。

**A146 的 n-用法扫描**（%TEMP% 下的只读脚本，非仓内文件；正则只认中文/符号形态，英文形态靠人读补）：

```python
pats = [r"(?<![0-9])[nNK]\s*=\s*906(?![0-9])",
        r"(?<![0-9])\d+\s*/\s*906(?![0-9])|(?<![0-9])906\s*/\s*\d+",
        r"(?<![0-9])906\s*(道题|道|题面|题|行|条|个)",
        r"分母[^。\n]{0,8}906",
        r"(在|按)\s*906\s*(题|道|行|上|里|中)?",
        r"K\s*(行|rows?)[^。\n]{0,6}906|906\s*K\b"]
```

**A141 发现**：

```bash
grep -rnP --include=*.md '(?<![0-9])[−\-－]\s*12(?![0-9])' docs *.md 2>/dev/null \
  | grep -vP '^docs/(audit-20|backlog-master-|anchor/|_digest/|_recon/)' | wc -l
# ⇒ 680（[实测]；这是候选集，⛔ 不是「把 −12 当 D 组能力差」的计数）
grep -rnP --include=*.md '(D\s*组|无行业槽)[^\n]{0,80}(−|-|－)\s*12|(−|-|－)\s*12[^\n]{0,80}(D\s*组|无行业槽)' ...
```

**A161 发现**：`13/14` / `8/14` / `92.9%` / `57.1%` / `落后 8` 全量 grep（排除同上四个目录），逐条人读。

**A158 发现**：

```bash
grep -rnP --include=*.md '0\.320281|格\s*D[^\n]{0,60}0\.32|p\s*=\s*0\.32' docs *.md 2>/dev/null \
  | grep -vP '^docs/(audit-20|backlog-master-|anchor/|_digest/|_recon/|triage-)'
```

⇒ **2 行**（[实测]）。

**A145 发现**：

```bash
grep -rlP --include=*.md '没量过|没有量过|未量过|没测过|没有测过' docs *.md 2>/dev/null \
  | grep -vP '^docs/(audit-20|backlog-master-|anchor/|_digest/|_recon/)' | wc -l
# ⇒ 57 个文件 / 122 行（[实测]；账本记的是旧口径 69 命中）
```

**口径声明**：凡我本人跑命令/读文件得到的标 `[实测]`；凡引用账本或别的件里的数标 `[转述]`。下文每个分类都注明依据。

---

## §1 A146 —— 报告件必须并报 906 / 837 / 86

### 1.1 账本判据（逐字，`docs/backlog-master-20260917.md:2976`）

> **判据 / 触发**：把 906 当「n」写进功效／置信区间／独立样本量时。
> **补救**：报告固定并报 906 / 837 / 86；「去重率」只作诊断，⛔ 不当新基线。
> **数源**：**复算**（本轮读 JSON：906 / 837 / 69 / `{2:69}` / 86 / 86）。

2026-11-02 01:29 的三段式声明（同行，逐字）：

> 判据：报告件里缺任一数的件数 = 0（⚠ 906 粗 grep 590 命中是候选集，⛔ 不是把 906 当 n 的计数）。

**三个数的语义**（来自 `docs/audit-20261031/k906-measurement-layer-20261031.md`，逐字）：

> K 行数 | 906
> K **唯一题面** | **837**
> **唯一 skeleton** | **86**（K 集与全量**都是 86**）

⚠ 同行还写着：`783/837 与 714/837 这两个数不得当新分母`。本件所有提案只**追加并报**，不重算判决、不换分母。

### 1.2 发现域与计数（[实测]）

- 含 `906` 的在范围文件：**88** 个。
- 含字面 `K-906` 的：**49** 个。
- 被判 **VIOLATION**（在一行里把 906 用作 n / 分母 / 题数，且全件无 837 与 skeleton-86）：**38 个文件**。
- **OK**（并报了三个数）：**3 个文件**。
- **NOT-IN-SCOPE**：账本 2 个 + 其余 45 个（906 不是 K 尺的 n：路径名、章节号、金额、账户名次、工具个数、子集 484/508 等，逐条列出）。
- ⚠ **38 是下界，不是计数**：扫描正则只认中文与符号形态，英文形态（`on the 906-item K set`、`the 906 denominator`）是我**人读补进来的**（`PAPER-DRAFT`、`PAPER-OUTLINE`、`GAPS`、`DRAFT-SECTION-MARATHON`、`FAILURE-MODES`、`LIFECYCLE-MAP`）。英文论文里可能还有未识别形态。

### 1.3 逐条分类表（每个 906 命中文件的归类）

#### A. VIOLATION（38）

| # | 文件:行 | 用法 | 行内锚点（逐字，补丁插在锚点之后） |
|---:|---|---|---|
| 1 | `docs/goal-10sections-coverage-20261027.md:93` | 题数/门槛 | `K 层：906 题 · 老师 **783** · 底模 **744** · 显著门槛 **802** · 稳妥 **808**` |
| 2 | `docs/llm-lifecycle-marathon-20261028.md:55` | 题数 | `**工具约定层**（K 层 906 题）` |
| 3 | `docs/llm-lifecycle-paper-20261029/PAPER-STATUS-20261031.md:982` | 题数×臂 | `× 906 题 × 10 臂` |
| 4 | `docs/llm-lifecycle-paper-20261029/PAPER-DRAFT.md:1058` | 分母（英文） | `on the frozen K set of 906 items` |
| 5 | `docs/llm-lifecycle-paper-20261029/PAPER-OUTLINE.md:290` | 分母（英文） | `on the 906 K-set items` |
| 6 | `docs/llm-lifecycle-paper-20261029/GAPS.md:412` | 分母（英文） | `on the frozen K set (906 items)` |
| 7 | `docs/llm-lifecycle-paper-20261029/DRAFT-SECTION-MARATHON.md:46` | 分母（英文） | `on the 906-item K set, 744 vs 783` |
| 8 | `docs/llm-lifecycle-paper-20261029/FAILURE-MODES.md:106` | 分母 | `K 集 906 上 \`744 vs 783\`` |
| 9 | `docs/llm-lifecycle-paper-20261029/LIFECYCLE-MAP.md:90` | 分母 | `K 集 906 上 744 vs 783` |
| 10 | `docs/mc4-round-next-prereg-20261027.md:15` | 预注册 n | `格 **B**（K=906 单侧精确 McNemar，α′=0.025）` |
| 11 | `docs/mc4-status-snapshot-20261027.md:18` | 分母 | `K=906 学生 **850** / 老师 **783**` |
| 12 | `docs/research-marathon-llm-lifecycle-20261102.md:42` | 分母 | `均 /906` |
| 13 | `docs/research/lifecycle-d1-execution-20261101.md:24` | 题数/id | `教师**工具选择**被接受的 906 个 id` |
| 14 | `docs/research/lifecycle-marathon-formalization-20261031.md:190` | **功效** | `**K-906（n=906）**` |
| 15 | `docs/research/marathon-20261102/EVAL-VALIDITY-20261102.md:9` | n | `K 层（n=906，冻结主判据）` |
| 16 | `docs/research/marathon-20261102/PAPER-SECTION-ruler-validity-20261102.md:8` | n | `K 层（n=906，冻结主判据）` |
| 17 | `docs/research/marathon-20261102/PREREG-COMPUTE-FACE-20261102.md:191` | 分母 | `（另一对 20/906 = 2.21%）` |
| 18 | `docs/research/marathon-20261102/PROGRESS.md:1516` | n | `K = 906   teacher maj3 在 K 上 = 783` |
| 19 | `docs/research/marathon-20261102/method-three-principles.md:41` | n | `` `n = 906`、`teacher_ok = 783` `` |
| 20 | `docs/research/marathon-20261102/scripts/_s11_block.md:83` | 分母 | `K 集 906 道里 **508 道（56.1%）**` |
| 21 | `docs/research/marathon-20261102/scripts/_s12_block.md:31` | 分母 | `**845/906**` |
| 22 | `docs/research/marathon-20261103/COST-FACE-LIKE-ACCURACY-20261103.md:20` | 分母 | `**783 / 906 = 86.42%**` |
| 23 | `docs/research/marathon-20261103/DEFECT-PROBE-BASE-MISMATCH-20261103.md:49` | 题数 | `复算 K-906 那 906 道` |
| 24 | `docs/research/marathon-20261103/DUPLICATE-PROMPT-AND-RULER-BOUNDARY-20261103.md:48` | 题数 | `K-906 = 老师工具选对的 906 道` |
| 25 | `docs/research/marathon-20261103/INDUSTRY-DISTRACTOR-TOOL-20261103.md:8` | 子池分母 | `在 **K-906 的 508 道**上算的` |
| 26 | `docs/research/marathon-20261103/K-SET-IS-TEACHER-SELECTED-20261103.md:1` | 题数 | `老师工具选对的 906 道` |
| 27 | `docs/research/marathon-20261103/LIFECYCLE-MATRIX-20261104.md:198` | 分母 | `95/906 = 10.49%` |
| 28 | `docs/research/marathon-20261103/PAPER-ASSEMBLED-DRAFT-20261104.md:638` | 题数 | `` `K_SET_906_20261026.json`，906 道 `` |
| 29 | `docs/research/marathon-20261103/PAPER-MANIFEST-20261103.md:509` | 分母 | `全 906 共 710/906` |
| 30 | `docs/research/marathon-20261103/PAPER-SECTION-L-limitations-20261103.md:17` | 题数 | `不得**外推到全 906 道` |
| 31 | `docs/research/marathon-20261103/PAPER-SECTION-M-methods-20261103.md:11` | 题数 | `` `K_SET_906_20261026.json`，906 道 `` |
| 32 | `docs/research/marathon-20261103/PAPER-SECTION-S12-surpass-verdict-20261103.md:13` | 分母 | `（851 vs 783 / 906）` |
| 33 | `docs/research/marathon-20261103/PAPER-SKELETON-20261103.md:128` | 分母 | `**95/906 = 10.49%**` |
| 34 | `docs/research/marathon-20261103/PAPER-SUBMISSION-CANDIDATE-20261104.md:405` | 题数 | `` `K_SET_906_20261026.json`，906 道 `` |
| 35 | `docs/research/marathon-20261103/REACH-TABLE-20261103.md:62` | 题数 | `` `K_SET_906_20261026.json`（906 道）`` |
| 36 | `docs/research/marathon-20261103/TEACHER-312-ERROR-COMPOSITION-20261103.md:13` | 子池分母 | `K-906 的 508 道` |
| 37 | `docs/research/marathon-20261103/TEACHER-PROTOCOL-FLOOR-20261103.md:20` | 分母 | `**95/906 = 10.49%**` |
| 38 | `docs/research/marathon-20261103/TEACHER-SAMEPROT-FLOOR-20261103.md:16` | 分母 | `**40/906 = 4.42%**` |

> 每一行的 `new = 锚点 + S`（中文件）或 `锚点 + S_en`（英文件），见 1.4。

#### B. OK（3）

| 文件 | 依据（逐字） |
|---|---|
| `docs/research/marathon-lifecycle-spec-20261101.md:1136` | `K-906 实测三层：**906 行 → 837 个不同题面 → 86 个 skeleton**` |
| `docs/open-items-execution-20261101.md:331` | `可数载体（906/837/86）` + `K_rows=906` · `K_unique_content=837`（⚠ 86 只点名未给值，可选补） |
| `docs/triage-20261104/BACKLOG-TRIAGE-20261104.md:214` | 逐字引用了 `K_rows=906 · K_unique_content=837` 与 `86 个 skeleton` |

#### C. NOT-IN-SCOPE：账本（2）

| 文件 | 理由 |
|---|---|
| `docs/mc4-experiment-ledger-20261027.md` | 实验账本（A141 自己的数源件），按范围排除 |
| `docs/mc4-experiment-ledger-20261028-eta-correction.md` | 实验账本；且 `:12309` 已并报三层 `906→837`、skeleton `86`（OK） |

#### D. NOT-IN-SCOPE：906 不是 K 尺的 n（45）

全部已按行内上下文分类（[实测] 逐文件读过首个 906 上下文）；**没有一条**把 K 尺 906 写进 n：

| 理由 | 文件 |
|---|---|
| 代码行号 / 章节号 / 论文页码 | `docs/OPEN-FOR-YOU-20261005.md`（`:906` 行号）、`docs/factor-architecture-v2-20260918.md`（`:906` 行号）、`docs/goal1-negverdict-audit-20261016.md`（`A5:900-906`）、`docs/marathon/ext/medicine/README.md`（`AJSM 2007;35(6):897–906`） |
| 金额 / 行数 / 价格（含千分位） | `docs/evidence-20260919-mechanism-audit.md`（`57,906,786` 行）、`docs/futures-cup-RESEARCH-R120-BIGMOVE-NEXTDAY-20261010.md`（`+22,906`）、`docs/futures-cup-RESEARCH-R69-SKIP-DAYS-20261010.md`（`2,906`）、`docs/param-tuner-combo-report.md`（`-4.906`）、`docs/pead-result-20261002.md`（`+1.906%`） |
| 收益率 / 比例 / 版本号 | `docs/futures-cup-STATE.md`（`0.906%`）、`docs/mc4-exam-v4-design-20261019.md`（`0.906`） |
| 期货大赛账户名次 / 研究编号 | `docs/futures-cup-RESEARCH-R107-NO-TRADE-DOMINATES-20261010.md`（`906/1057` 名次）、`docs/futures-cup-RUNBOOK-20261010.md`（`R906`）、`docs/futures-cup-STRATEGY-v14-20261009.md`（`R906`） |
| 仅作 K-906 标签 / 作用域声明（无 n 主张） | `docs/marathon/A5-llm-instantiation.md`、`docs/mc4-negative-result-audit-20261027.md`、`docs/mc4-next-round-prereg-DRAFT-20261031.md`、`docs/research/marathon-20261102/scripts/_s13_block.md`、`docs/research/marathon-20261103/ADDENDUM-H1-control-bucket-20261103.md`、`docs/research/marathon-20261103/COST-TOTAL-TOKENS-20261103.md`、`docs/research/marathon-20261103/FINDING-INDUSTRY-GAP-IS-8-MAPPINGS-20261104.md`、`docs/research/marathon-20261103/FINDING-V7EXP-EXAMV4-20261103.md`、`docs/research/marathon-20261103/INDUSTRY-GRADER-INCONSISTENCY-20261103.md`、`docs/research/marathon-20261103/INDUSTRY-NET-BY-TEACHER-CALIBER-20261103.md`、`docs/research/marathon-20261103/INDUSTRY-TERM-TO-L1-20261103.md`、`docs/research/marathon-20261103/PREREG-COMPOSED-FACE-20261103.md`、`docs/research/marathon-20261103/PREREG-W250-BUDGET-20261103.md`、`docs/research/marathon-20261103/PROMPT-DEDUP-NET-ROBUSTNESS-20261103.md`、`docs/research/marathon-20261103/REACH-18FACE-ONEDIR-20261103.md`、`docs/research/marathon-20261103/REACH-PROTOCOL-20261103.md`、`docs/research/marathon-20261103/REACH-TABLE-ADDENDUM-20261103b.md`、`docs/research/marathon-20261103/S110O-COST-AXIS-20261103.md` |
| 仅路径 `K_SET_906_20261026.json`（无可读 n） | `docs/research/marathon-20261103/DEFINITION-SURPASS-V20261104.md`、`docs/research/marathon-20261103/FINDING-HEADROOM-SET-STRUCTURE-20261104.md`、`docs/research/marathon-20261103/FINDING-INDUSTRY-ARM-MATRIX-20261104.md`、`docs/research/marathon-20261103/FINDING-INDUSTRY-CONTRACT-HARM-IS-ONE-FAMILY-20261104.md`、`docs/research/marathon-20261103/PREREG-INSTRUCTION-FOLLOWING-PAIR-20261104.md`、`docs/research/marathon-20261103/QUEUE-20261104.md` |
| 子集分母 484/508（⛔ 不是 906 分母） | `docs/research/marathon-20261103/INDUSTRY-VOCAB-41-20261103.md`、`docs/research/marathon-20261103/NEGATIVE-RESULT-AUDIT-20261104.md`、`docs/research/marathon-20261103/U-SUBSET-SENSITIVITY-20261103.md` |
| 「906 共 13 个具名工具」（工具计数，⛔ 非 n） | `docs/research/marathon-20261103/PAPER-SECTION-ABS-and-C-20261103.md`、`docs/research/marathon-20261103/PAPER-SECTION-I-introduction-20261103.md`、`docs/research/marathon-20261103/PAPER-SECTION-RW-related-work-20261103.md` |
| 集合基数 `|K|=906`（⛔ 非功效/CI/独立样本量） | `docs/research/marathon-20261103/PREREG-SAME-PROMPT-STUDENT-ON-TEACHER-CONTRACT-20261104.md` |

> ⚠ 上表「仅作标签」一行里，`_s13_block.md:15` 的 `greedy K-906 分数 = r2 877 > v6 851 > n3 846` 是**分数**不是 n（与 A146 的 906 数值巧合无关）；`DEFINITION-SURPASS-V20261104.md` 的 `906` 只出现在路径里。

### 1.4 补丁（提案，编号 P146-1 … P146-38）

统一追加句（中文件）：

```
S = ⚠ A146 并报：`K_rows` **906** · `K_unique_content` **837** · `unique_skeleton` **86**；**906 是行数，⛔ 不是独立题数**；去重率只作诊断、⛔ 不当新基线。
```

统一追加句（英文件）：

```
S_en = ⚠ A146 reporting note: K set = 906 rows, 837 unique prompts, 86 unique skeletons; 906 is a row count, not an independent-item count.
```

每条 `new = 上表锚点 + S`（英文件 + `S_en`），插在锚点之后、同一行内：

1. **P146-1** `docs/goal-10sections-coverage-20261027.md:93` — old：`K 层：906 题 · 老师 **783** · 底模 **744** · 显著门槛 **802** · 稳妥 **808**` → new：同文 + `S`
2. **P146-2** `docs/llm-lifecycle-marathon-20261028.md:55` — old：`**工具约定层**（K 层 906 题）` → new：同文 + `S`
3. **P146-3** `docs/llm-lifecycle-paper-20261029/PAPER-STATUS-20261031.md:982` — old：`× 906 题 × 10 臂` → new：同文 + `S`
4. **P146-4** `docs/llm-lifecycle-paper-20261029/PAPER-DRAFT.md:1058` — old：`on the frozen K set of 906 items` → new：同文 + `S_en`
5. **P146-5** `docs/llm-lifecycle-paper-20261029/PAPER-OUTLINE.md:290` — old：`on the 906 K-set items` → new：同文 + `S_en`
6. **P146-6** `docs/llm-lifecycle-paper-20261029/GAPS.md:412` — old：`on the frozen K set (906 items)` → new：同文 + `S_en`
7. **P146-7** `docs/llm-lifecycle-paper-20261029/DRAFT-SECTION-MARATHON.md:46` — old：`on the 906-item K set, 744 vs 783` → new：同文 + `S_en`
8. **P146-8** `docs/llm-lifecycle-paper-20261029/FAILURE-MODES.md:106` — old：`K 集 906 上 \`744 vs 783\`` → new：同文 + `S`
9. **P146-9** `docs/llm-lifecycle-paper-20261029/LIFECYCLE-MAP.md:90` — old：`K 集 906 上 744 vs 783` → new：同文 + `S`
10. **P146-10** `docs/mc4-round-next-prereg-20261027.md:15` — old：`格 **B**（K=906 单侧精确 McNemar，α′=0.025）` → new：同文 + `S`
11. **P146-11** `docs/mc4-status-snapshot-20261027.md:18` — old：`K=906 学生 **850** / 老师 **783**` → new：同文 + `S`
12. **P146-12** `docs/research-marathon-llm-lifecycle-20261102.md:42` — old：`均 /906` → new：同文 + `S`
13. **P146-13** `docs/research/lifecycle-d1-execution-20261101.md:24` — old：`教师**工具选择**被接受的 906 个 id` → new：同文 + `S`
14. **P146-14** `docs/research/lifecycle-marathon-formalization-20261031.md:190` — old：`**K-906（n=906）**` → new：同文 + `S`（⚠ 功效算例仍用 906，按补救句「去重率只作诊断」，⛔ 不改 62.3 的 MDE）
15. **P146-15** `docs/research/marathon-20261102/EVAL-VALIDITY-20261102.md:9` — old：`K 层（n=906，冻结主判据）` → new：同文 + `S`
16. **P146-16** `docs/research/marathon-20261102/PAPER-SECTION-ruler-validity-20261102.md:8` — old：`K 层（n=906，冻结主判据）` → new：同文 + `S`
17. **P146-17** `docs/research/marathon-20261102/PREREG-COMPUTE-FACE-20261102.md:191` — old：`（另一对 20/906 = 2.21%）` → new：同文 + `S`
18. **P146-18** `docs/research/marathon-20261102/PROGRESS.md:1516` — old：`K = 906   teacher maj3 在 K 上 = 783` → new：同文 + `S`
19. **P146-19** `docs/research/marathon-20261102/method-three-principles.md:41` — old：`` `n = 906`、`teacher_ok = 783` `` → new：同文 + `S`
20. **P146-20** `docs/research/marathon-20261102/scripts/_s11_block.md:83` — old：`K 集 906 道里 **508 道（56.1%）**` → new：同文 + `S`
21. **P146-21** `docs/research/marathon-20261102/scripts/_s12_block.md:31` — old：`**845/906**` → new：同文 + `S`
22. **P146-22** `docs/research/marathon-20261103/COST-FACE-LIKE-ACCURACY-20261103.md:20` — old：`**783 / 906 = 86.42%**` → new：同文 + `S`
23. **P146-23** `docs/research/marathon-20261103/DEFECT-PROBE-BASE-MISMATCH-20261103.md:49` — old：`复算 K-906 那 906 道` → new：同文 + `S`
24. **P146-24** `docs/research/marathon-20261103/DUPLICATE-PROMPT-AND-RULER-BOUNDARY-20261103.md:48` — old：`K-906 = 老师工具选对的 906 道` → new：同文 + `S`
25. **P146-25** `docs/research/marathon-20261103/INDUSTRY-DISTRACTOR-TOOL-20261103.md:8` — old：`在 **K-906 的 508 道**上算的` → new：同文 + `S`
26. **P146-26** `docs/research/marathon-20261103/K-SET-IS-TEACHER-SELECTED-20261103.md:1` — old：`老师工具选对的 906 道` → new：同文 + `S`
27. **P146-27** `docs/research/marathon-20261103/LIFECYCLE-MATRIX-20261104.md:198` — old：`95/906 = 10.49%` → new：同文 + `S`
28. **P146-28** `docs/research/marathon-20261103/PAPER-ASSEMBLED-DRAFT-20261104.md:638` — old：`` `K_SET_906_20261026.json`，906 道 `` → new：同文 + `S`
29. **P146-29** `docs/research/marathon-20261103/PAPER-MANIFEST-20261103.md:509` — old：`全 906 共 710/906` → new：同文 + `S`
30. **P146-30** `docs/research/marathon-20261103/PAPER-SECTION-L-limitations-20261103.md:17` — old：`不得**外推到全 906 道` → new：同文 + `S`
31. **P146-31** `docs/research/marathon-20261103/PAPER-SECTION-M-methods-20261103.md:11` — old：`` `K_SET_906_20261026.json`，906 道 `` → new：同文 + `S`
32. **P146-32** `docs/research/marathon-20261103/PAPER-SECTION-S12-surpass-verdict-20261103.md:13` — old：`（851 vs 783 / 906）` → new：同文 + `S`
33. **P146-33** `docs/research/marathon-20261103/PAPER-SKELETON-20261103.md:128` — old：`**95/906 = 10.49%**` → new：同文 + `S`
34. **P146-34** `docs/research/marathon-20261103/PAPER-SUBMISSION-CANDIDATE-20261104.md:405` — old：`` `K_SET_906_20261026.json`，906 道 `` → new：同文 + `S`
35. **P146-35** `docs/research/marathon-20261103/REACH-TABLE-20261103.md:62` — old：`` `K_SET_906_20261026.json`（906 道）`` → new：同文 + `S`
36. **P146-36** `docs/research/marathon-20261103/TEACHER-312-ERROR-COMPOSITION-20261103.md:13` — old：`K-906 的 508 道` → new：同文 + `S`
37. **P146-37** `docs/research/marathon-20261103/TEACHER-PROTOCOL-FLOOR-20261103.md:20` — old：`**95/906 = 10.49%**` → new：同文 + `S`
38. **P146-38** `docs/research/marathon-20261103/TEACHER-SAMEPROT-FLOOR-20261103.md:16` — old：`**40/906 = 4.42%**` → new：同文 + `S`

**可选补丁（不计数）**：`docs/open-items-execution-20261101.md:331` 的 `可数载体（906/837/86）` 只点名 86 未给值 → 在 `K_unique_content=837` 后补 `· unique_skeleton=86`。

### 1.5 我确定不了的

1. **「报告件」的边界**：账本只写「报告件」三字，未定义是否含**论文草稿/预注册/研究笔记**。我按补救句的字面（凡把 906 当 n 的报告都算）执行，因此把 2026-11-03/04 的论文栈全数列为 VIOLATION；若口径只指**判决件**（verdict artifact），则其中大部分应降为 NIS。这一条会改变 38 这个数。
2. **并报是否足以满足判据**：判据说「报告固定并报」，我提案的是**追加一句**；若要求「功效/CI 必须按 837 或 86 重算」，则 P146-14 等不仅是加句，还要重算 MDE——但补救句同时写着「去重率只作诊断，⛔ 不当新基线」，两者冲突，我按**不重算**提案。
3. **英文形态的完整性**：我的机械扫描只认中文/符号形态；英文论文里可能还有 `906-item`、`906 denominator` 之外的写法未被枚举（已人读补 6 个，⛔ 不保证穷尽）。

---

## §2 A141 —— `−12` 必须带「含口径罚分」

### 2.1 账本判据（逐字，`:2971`）

> **判据 / 触发**：报告出现 `−12`；任何「学生在 D 组落后」的表述。
> **补救**：凡写 `−12` 必须带「含口径罚分」定语；能力差写 `−29`；p3/q6 这一对证明「只差一句」能翻转 20 题。

账本自己列了 5 处（2026-11-03 19:14 重读）：`goal-10sections:99` · 同件 `:115` · `mc4-status-snapshot:21` · 同件 `:31` · `docs/anchor/handoff/002205.md:14`。

2026-11-02 的判据句（逐字）：

> 在 audit 件／账本／anchor-handoff 之外的现行 docs 里，不带该定语的 −12 命中 = 0（⚠ 粗 grep 只产候选集，须逐条人读）。

### 2.2 发现与分类

- `−12` 原始候选（在范围）：**680 行**（[实测]，候选集，⛔ 非计数）。
- `D 组|无行业槽` 与 `−12` 同文件共现：**6 个文件**（[实测]）。
- 逐条人读后，**与 D 组口径相关**的命中全部在下表。

| 文件:行 | 原文（逐字） | 分类 |
|---|---|---|
| `docs/goal-10sections-coverage-20261027.md:99` | `无行业槽的 **402 题**学生 **89.1% vs 92.0%，净 −12**` | **VIOLATION** |
| `docs/goal-10sections-coverage-20261027.md:115` | `无行业槽 402 题 **−12**` | **VIOLATION** |
| `docs/mc4-status-snapshot-20261027.md:21` | `**无行业槽 402 题 −12**` | **VIOLATION** |
| `docs/mc4-status-snapshot-20261027.md:31` | `D 组学生对老师净 −12。` | **VIOLATION** |
| `docs/mc4-round-next-prereg-20261027.md:18` | `D 组（无行业槽 402 题）表面 **−12**，剔掉 \`pr4_p3\`（老师 0%）后 **−29**` | **VIOLATION（判定待裁）**：字面缺「含口径罚分」，但「表面」+ 同句 −29 已给出实质；账本 5 处名单未含此件 |
| `docs/anchor/handoff/002205.md:14` | `D 组（无行业槽）402 题 · **学生 89.1% 老师 92.0%，净 −12**` | **NOT-IN-SCOPE**（anchor-handoff，按本包范围排除；⚠ 账本自己把它算在 5 处内） |
| `docs/mc4-experiment-ledger-20261027.md:219,1126,1288,1166` | 账本原句，含 `:1166`「不是表面上的 -12」 | **NOT-IN-SCOPE**（账本） |
| 其余 680 行 | 绝大多数是普通负数（`−12%`、`−12 题` 在别的面） | **NOT-IN-SCOPE**（⛔ 未逐条人读 680 行；这是本条的残余风险） |

### 2.3 补丁（P141-1 … P141-5）

1. **P141-1** `docs/goal-10sections-coverage-20261027.md:99` — old：`学生 **89.1% vs 92.0%，净 −12**` → new：`学生 **89.1% vs 92.0%，净 −12**（⚠ **含口径罚分**；能力差 = 净口径 **−29**：剔 \`pr4_p3\` 20 题后 382 题 341 vs 370）`
2. **P141-2** `docs/goal-10sections-coverage-20261027.md:115` — old：`无行业槽 402 题 **−12**` → new：`无行业槽 402 题 **−12**（⚠ **含口径罚分**；能力差 = 净口径 **−29**）`
3. **P141-3** `docs/mc4-status-snapshot-20261027.md:21` — old：`**无行业槽 402 题 −12**` → new：`**无行业槽 402 题 −12（含口径罚分；能力差 = 净口径 −29）**`
4. **P141-4** `docs/mc4-status-snapshot-20261027.md:31` — old：`D 组学生对老师净 −12。` → new：`D 组学生对老师净 −12（含口径罚分；能力差 = 净口径 −29）。`
5. **P141-5** `docs/mc4-round-next-prereg-20261027.md:18` — old：`表面 **−12**，剔掉` → new：`表面 **−12（含口径罚分）**，剔掉`（只加定语，不动后面的 −29）

**可选**：`docs/anchor/handoff/002205.md:14` 同样补「含口径罚分；能力差 = 净口径 −29」——但这在本次范围之外，需你另批。

### 2.4 我确定不了的

1. **账本的 5 处名单与我的 5 处不是同一组**：账本含 `anchor/002205:14`、不含 `mc4-round-next-prereg:18`；我按范围排除前者、又发现后者。哪一份是「现行清单」无法从账本判定。
2. **「表面」是否算等价定语**：若算，P141-5 应取消；若不算，则它是第 5 处 VIOLATION。账本自己没有裁决过这个词。
3. 680 行候选里是否还有别的 D 组 −12，我**没有逐行读完**（准则 29：粗 grep 只产候选集）。

---

## §3 A161 —— 该轴必须并报 语义 13/14 · 字面 8/14

### 3.1 账本判据（逐字，`:2991`）

> **判据 / 触发**：任何「学生在这条轴上不会 / 加大训练数据把这 8 题补上 / 该轴代表能力差距」的结论。
> **补救**：引用这条轴时必须**并报两个数**（语义 13/14 · 字面 8/14），⛔ 不许只引一个数；跨轴比较老师时同样并报。

### 3.2 发现与分类

grep 了 `13/14`、`8/14`、`92.9%`、`57.1%`、`落后 8`（在范围，排除 audit/账本/anchor/triage）：

| 命中 | 分类 | 理由 |
|---|---|---|
| `docs/triage-20261104/BACKLOG-TRIAGE-20261104.md:650,675` | **NOT-IN-SCOPE（条目跟踪）** | 它引的是 A161 的**判据句**，不是轴的读数 |
| `docs/mc4-experiment-ledger-20261028-eta-correction.md:1109` | **NOT-IN-SCOPE（账本）** | `落后 8 题`（`b=17 c=25`，单侧 `p=0.918`）——账本自己判为**正确用法** |
| `docs/llm-lifecycle-paper-20261029/LIFECYCLE-FACES.md:211` | **NOT-IN-SCOPE** | 逐字引 `mc4_arm_index.py` 的 d1 行 `对老师 51/96 落后 8 题`；是**面级状态行**，不是「该轴能力差」结论，且该件正在等 D2、明确不填数 |
| `docs/AUTONOMOUS-BRIEF-20260926.md:4877` | **NOT-IN-SCOPE** | 「LR 落后 8 个月」——不同对象 |
| `docs/OPEN-FOR-YOU-20261005.md:83` | **NOT-IN-SCOPE** | 「落后 8 条」——版本条目，不同对象 |
| `13/14` / `8/14` 其余全部命中（futures-cup、exam_v5 `admissible < 8/14`、seed `12/13/14`、`K11–K14 13/144` 等） | **NOT-IN-SCOPE** | 全部是别的分母/别的轴；逐条读过首个上下文（[实测]） |

**结论：在范围内 VIOLATION = 0**（[实测] + 逐条人读）。账本 `A161` 自己记的「`落后 8 题` 只有 1 处且是正确用法」在范围内仍成立；我多找到的 `LIFECYCLE-FACES:211` 是引索引状态行，不触发判据。

### 3.3 补丁

无（0 条）。

### 3.4 我确定不了的

1. **「该轴」的边界**：`落后 8 题` 是**面级** D1-vs-老师差；A161 说的是这 8 题里含 5 道纯否定题的语义冲突。`LIFECYCLE-FACES:211` 引的是面级差，若你把「引用 8 这个数」也算触发，则它升为 1 条 VIOLATION（补丁：`51/96 落后 8 题（⚠ 其中 5 道纯否定题：学生语义 13/14 · 字面 8/14）`）。
2. 我只扫了 `13/14`、`8/14`、`92.9%`、`57.1%`、`落后 8` 五种字面；若有件改写成 `13/14 = 92.9%` 之外的形式（例如只写 `5/5`、`8/9`），本次 grep 抓不到。

---

## §4 A158 —— v3 格 D 判决句固定三句

### 4.1 账本判据（逐字，`:2988`）

> **判据 / 触发**：引用 v3 格 D 的 `p=0.32`／「未达标」时。
> **补救**：判决句固定三句 —— ① vs 老师（含预算不对称）② vs 自身 A/A ③ 集中度（哪个族、多少题）。

### 4.2 发现与分类

`0.320281` / `格 D … 0.32` / `p=0.32` 在范围内只有 **2 行**（[实测]）：

| 文件:行 | 原文（逐字） | 分类 |
|---|---|---|
| `docs/goal-10sections-coverage-20261027.md:101` | `v3 = 格 D（p=0.32）。四格逐位复算 676/107/68/55；口径不敏感（raw vs 多数票）。` | **VIOLATION**：只有 ④ 四格，无 ①预算不对称、无 ②A/A、无 ③集中度 |
| `docs/mc4-status-snapshot-20261027.md:17` | `**格 D**（p=0.32，未达 §37 门槛）` | **VIOLATION**：三句全缺 |
| `docs/analysis-arm-prereg-20261022.md:250`（`p=0.328`） | 资金面 Fisher 检验 | **NOT-IN-SCOPE**：不同实验 |
| `docs/distill-deployment-truth-verdict-20261021.md:7435`（`p=0.3235`） | 跨格子集 | **NOT-IN-SCOPE**：不同对象（`p=0.3235` 是独占子集，不是格 D 的 0.320281） |
| `docs/audit-20261031/llm-negverdict-1023-1031-20261031.md:97-107` | 审计件（三句模板的出处） | **NOT-IN-SCOPE**（audit 件） |

### 4.3 补丁（P158-1、P158-2）

固定三句（取自账本行，逐字语义）：

```
① vs 老师：p=0.32 是**预算不对称**（老师 3 票多数 vs 学生 1 次贪心）下「没测出差异」，⛔ 不能读「两者一样强」；
② vs 自身 A/A：1095 题 884→941（net +57, p=1.6e-12）· K 744→790（net +46）；
③ 集中度：`schema` 族 n=84（p=0.0214）、独占子集 n=39（p=0.3235）；`C1_industry_name` 131 题 0→48（修 48 坏 0）。
```

1. **P158-1** `docs/goal-10sections-coverage-20261027.md:101` — old：`v3 = 格 D（p=0.32）。` → new：`v3 = 格 D（p=0.32）。① vs 老师：p=0.32 是**预算不对称**（老师 3 票多数 vs 学生 1 次贪心）下「没测出差异」，⛔ 不能读「两者一样强」；② vs 自身 A/A：1095 题 884→941（net +57, p=1.6e-12）· K 744→790（net +46）；③ 集中度：\`schema\` 族 n=84（p=0.0214）、独占子集 n=39（p=0.3235）；\`C1_industry_name\` 131 题 0→48（修 48 坏 0）。`
2. **P158-2** `docs/mc4-status-snapshot-20261027.md:17` — old：`**格 D**（p=0.32，未达 §37 门槛）` → new：`**格 D**（p=0.32，未达 §37 门槛）。① 预算不对称：老师 3 票多数 vs 学生 1 次贪心 ⇒ 只能读「没测出差异」；② vs 自身 A/A：1095 884→941（net +57, p=1.6e-12）· K 744→790（net +46）；③ 集中度：\`schema\` 族 n=84（p=0.0214）、\`C1_industry_name\` 131 题 0→48。`

### 4.4 我确定不了的

1. **「判决件」是否含状态表**：`mc4-status-snapshot` 是状态快照，不是判决件；我按「引用即触发」把它算进去了。若口径只指判决件本体，则只剩 1 条。
2. **三句必须逐字还是同义**：账本给的是语义清单，不是固定字符串；我按语义写，未逐字照抄 `:97-107` 的原文（该件在审计目录，且其原句有 `n_paired=906` 等字段）。
3. **p=0.0214 / n=84 / n=39 的口径**：这三个数来自账本 `:2988`（[转述]），我**没有**回到 `ARM_VERDICT_V3.json` 复算（本轮零 API/零 GPU，且账本已标「已核」）。

---

## §5 A145 —— 「量化损失」的独立测量已存在

### 5.1 账本判据（逐字，`:2975`）

> **判据 / 触发**：任何「损失没量过」／「无法比较」的否定断言。
> **补救**：引用写「已有独立测量（单 seed、单量级）」；⛔ 再说「不存在」；泛化问题另立。

规范数（逐字）：`同一件、同一 adapter、同一 decoding，bf16 167 vs nf4 145（N=203，差 22）`。

### 5.2 发现与分类

`没量过|没有量过|未量过|没测过|没有测过` 在范围内：**57 个文件 / 122 行**（[实测]；账本旧口径 69 命中）。逐个人读后的相关命中：

| 文件:行 | 原文（逐字） | 分类 |
|---|---|---|
| `docs/llm-lifecycle-negative-verdict-census-20261022.md:4141` | `**表示层已量化，行为差一个都没测**：…**六个字段全 = \`None\`**` | **VIOLATION**：同一件 `:226`（C7）已订正「`量化/压缩 = 缺对拍` 是**我的读法错**」，但本节（`§27.1`）又写回对象级否定 |
| `docs/lifecycle-face-census-20261018.md:1291` | `⇒ 这一面当前状态 = **缺对拍**：⛔ 不是「量化无害」，是**没测**。` | **OK（已订正）**：同件 `:1406-1472 §复核⑮` 逐字推翻 `本仓从未产出量化对比读数`，并列出 `M_bf16 167 vs M_nf4 145`；本件自声明 append-only、⛔ 不改原文。⚠ **残余风险**：只读 `:1291` 这一段的人看不到订正（账本 remedy 未要求加指针） |
| `docs/llm-lifecycle-paper-20261029/GAPS.md:42` | A3 同时引原句与 `2026-10-29 订正` | **OK** |
| `docs/research/_lane-lifecycle-20261031/quantization.md:100` | `「量化在 1095 上的真实效应」= 未测…本文件只覆盖 203 题面` | **OK**（作用域正确：1095 未测、203 已测） |
| `docs/research/lifecycle-marathon-formalization-20261031.md:500` | `量化在 1095 上的真实效应 | 不存在该测量` | **OK**（1095 作用域，n≥1000） |
| `docs/mc4-experiment-ledger-20261028-eta-correction.md:14193` | 同上，1095 作用域 | **NOT-IN-SCOPE**（账本）且 OK |
| `docs/audit-20261010/mc4-q4-arm-20261010.md:120` | `不存在量化误差`（F32 layer norm） | **NOT-IN-SCOPE**（audit 件；且对象不同——层内 dtype，不是 bf16/nf4 对比） |
| `docs/mc4-surpass-teacher-caliber-20261019.md:21572` | `只有 1 次底模读数…没测` | **NOT-IN-SCOPE**（对象是「底模读数次数」，不是量化对比） |
| 其余 113 行 | 期货线 / 索引 / 别的面 | **NOT-IN-SCOPE**（未逐行读完；见 5.4） |

### 5.3 补丁（P145-1）

1. **P145-1** `docs/llm-lifecycle-negative-verdict-census-20261022.md:4141` —
   old：`**表示层已量化，行为差一个都没测**：`
   new：`**表示层已量化；⚠ 行为差已有独立测量（单 seed、单量级）：bf16 \`M_bf16\` 167 vs nf4 \`M_nf4\` 145（N=203，差 22）**；`
   同句后面 `六个字段全 = \`None\`` **保留不动**（那才是字段级缺陷），并把末列的解封条件
   old：`同一 adapter 在 bf16 与 NF4 下各跑**同一把尺**（需 GPU ≥2 次推理）`
   new：`该测量**已做**（bf16 167 vs nf4 145，N=203）；真正未核的是**泛化**（单 seed、单量级、两件 N 自相矛盾）`

**可选（P145-2，不计数）**：`docs/lifecycle-face-census-20261018.md:1291` 后追加一行指针：
`> ⚠ 上句已被 §复核⑮（:1406-1472）订正为假：存量有三份读数，`M_bf16` 167 vs `M_nf4` 145（N=203）。`

### 5.4 我确定不了的

1. **57 个文件 / 122 行里我只逐条读了上表 9 条**；其余 113 行按关键词上下文判为 NIS，但**未逐行读完**（准则 25/29）。若其中有改写成「从未量过 / 无法比较 / 没有对照」的，本次 grep 抓不到。
2. **`lifecycle-face-census:1291` 算不算 VIOLATION**：文件自己声明 append-only 且已有订正；但判据说「⛔ 不再写『不存在』」，而那一行**仍然写着**。我按「同件已订正」判 OK——若按「字面仍在」判，它是第 2 条，补丁即 P145-2。
3. **`negative-verdict-census:4141` 的「行为差」与 167/145 是否同一对象**：我按 `§复核⑮` 与账本的定义判为同一对象（同 adapter、同尺、N=203）；但该节列的是**六个 `delta_*` 字段**（训练侧/运行期/merge 等不同变量），其中 `delta_train_f16` 那一项是否被 167/145 覆盖，账本未逐项点名——**未核**。

---

## §6 汇总

| 条目 | 判据（账本行） | 范围内 VIOLATION | 提案补丁 | 主要阻塞 |
|---|---|---:|---:|---|
| **A146** | 报告件里缺 906/837/86 任一数的件数 = 0 | **38 个文件** | **38**（+1 可选） | 「报告件」是否含论文草稿/预注册未定义；英文形态扫描不穷尽 |
| **A141** | 不带「含口径罚分」的 −12 命中 = 0 | **4 明确 + 1 待裁** | **5** | 账本 5 处名单与我发现的 5 处不是同一组；「表面」是否算定语未裁 |
| **A161** | 只引一个数的件数 = 0 | **0** | **0** | 面级 `落后 8 题` 是否算「该轴」引用 |
| **A158** | 判决件里缺三句中任一句的件数 = 0 | **2** | **2** | 状态表算不算「判决件」；三句是否必须逐字 |
| **A145** | 引用该结论必须写「已有独立测量」、⛔ 不再写「不存在」 | **1** | **1**（+1 可选） | 预-订正快照算不算；六字段与 167/145 的逐项对应未核 |

**总数**：范围内 VIOLATION **45 个**（A146 38 + A141 5 + A161 0 + A158 2 + A145 1）。其中 A141 的 5 含 1 条**判定待裁**（`mc4-round-next-prereg:18`，按字面算 VIOLATION；若「表面」被认作等价定语则降为 4）。提案补丁 **46 条**，另有 3 条可选不计入（`open-items-execution:331` 补 86 值、`anchor/handoff/002205:14` 补定语、`face-census:1291` 加订正指针）。

⚠ **本件的数全部是候选集的产物**：A146 的 38 是**中文/符号形态**的下界；A141 的 680 行只人读了 6 个共现文件；A145 的 122 行只人读了 9 条。⛔ 不要把它们当「全量计数」。
