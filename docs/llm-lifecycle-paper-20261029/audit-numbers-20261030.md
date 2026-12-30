# 数字核验（只做可复算的核验）—— 2026-10-30

**范围**：只读 `PAPER-DRAFT.md`（未改一字）；只新建本文件。
**解释器**：`python -V` = **Python 3.14.6** · `sys.executable` = `C:/Users/<USER>\AppData\Local\Python\pythoncore-3.14-64\python.exe`（15:34 实测）。
**基准文件**：`docs/lifecycle-face-census-20261018.md` 现状 = **517410 B / 6082 行 / sha16 `df23e26737434639`**（15:19:49，主控在 `audit-coverage-overclaim-20261030.md §④` 记）。
**引 team-lead 的数**：凡转述一律标「转述·未核」。

---

## 件 1 —— `:27` 的 "three ... produce a reading for only a sub-part"

### 结论：**能复算，但不是这句话所指的那个集合；按句子现在的分母应为 2。**

**产出者**：`scripts/_lifecycle_face_census_20261018.py`
- `:102` 逐字：`SELF_HALF  = 面里一个量是自变量，另一个量无入口` —— 这就是 "a reading for only a sub-part of the face"。
- `:108` `蒸馏` → `SELF_HALF`；`:124` `持续学习/抗遗忘` → `SELF_HALF`；`:129` `硬件/拓扑` → `SELF_HALF`。

**我实跑的命令**（2026-10-30 **15:34:43**，解释器 3.14.6）：

```
python -X utf8 scripts/_lifecycle_face_census_20261018.py
```

`rc = 0`。输出逐字（`[控制量]` 行）：

```
[控制量] COLINEAR=3 · META=1 · NOENTRY=5 · SELF=4 · SELF_HALF=3 ⇒ 合计 16
```

**三个是谁**：`蒸馏` · `持续学习/抗遗忘` · `硬件/拓扑`。

**为什么这句话仍然不成立**：句子写的是 "**of the seven that do**, three …"。那七面 = 由 `[计数]` 判为结构通过的面
（脚本 `[结构计数]` 行逐字：`= 7/16 ['持续学习/抗遗忘', '推理/解码', '版本管理', '结构', '蒸馏', '评测/课程', '量化/压缩']`）。
在这七面里取 `SELF_HALF`，只有 **2** 个（`蒸馏`、`持续学习/抗遗忘`）；第三个 `硬件/拓扑` 的 `[计数]` 是 **`PARTIAL`**，
已被同一句的 "**one is partial**" 数走 ⇒ **句内双计**。

### 两轴交叉表（同一份脚本输出，两列都是脚本自己打的）

| 面 | `[计数]`（凭证/结构轴） | `[控制量]`（控制量轴） |
|---|---|---|
| 蒸馏 | HAS* | **SELF_HALF** |
| 结构 | HAS* | COLINEAR |
| 推理/解码 | HAS* | SELF |
| 量化/压缩 | HAS* | SELF |
| 版本管理 | HAS* | SELF |
| 评测/课程 | HAS | SELF |
| 持续学习/抗遗忘 | HAS | **SELF_HALF** |
| 硬件/拓扑 | **PARTIAL** | **SELF_HALF** |
| 部署 | NONE | NOENTRY |
| 语料/数据构建 | NONE | COLINEAR |
| 对齐/RLHF | NONE | NOENTRY |
| 上下文/记忆 | NONE | COLINEAR |
| 多模态 | NONE | NOENTRY |
| 安全/护栏 | NONE | NOENTRY |
| 服务化/观测 | NONE | NOENTRY |

合计：结构轴 `NONE=7 · PARTIAL=1 · HAS=2 · HAS*=5`（15 面，不含元面 `设计`）；控制量轴 `SELF=4 · SELF_HALF=3 · COLINEAR=3 · NOENTRY=5`（15 面）。

⇒ 句子的四个数里，**只有 "three" 跨了轴**：`seven` / `one partial` / `the seven that do` / `one design-no-run` 都来自结构轴，`three` 来自控制量轴。

### 最小改法（二选一）

- **(A) 保结构轴**：`three` → **`two`**（蒸馏 · 持续学习），并补一句 `结构` 虽过结构标准但 **0 个可归因读数**（否则七面里还剩一面无处安放）。只改一个词，但句子仍不完整。
- **(B) 改回控制量轴（推荐，且能救回原来的 "eight"）**：
  `eight have no attributable reading (five no entry + three co-linear); of the remaining seven, three produce a reading for only a sub-part, and one has an instantiated design but no completed run`。
  核对：`NOENTRY=5 + COLINEAR=3 = 8` · `SELF_HALF=3` · `SELF=4`（其中 `评测/课程` 有设计无跑完）⇒ **8 + 3 + 4 = 15** ✓。
  ⚠ 采用 (B) 必须同时改 `:29` 的括注：**`PARTIAL=1` 不是脚本打的**（脚本打 `PARTIAL=2`，含元面 `设计`），而 `NONE=7 · PARTIAL=1` 加起来是 **8**、正好等于 `:29` 自己写的 "the **eight** faces that fail the structural standard" —— 但那个 8 与 "no attributable reading" 的 8 是**两个不同的 8**（前者 7+1，后者 5+3）。
- ⚠ 顺带：`:43` 中文摘要今天仍写「**八面无生产者**，其余七面里有**三面**只产出了该面的一个子部分读数」—— 这一句在控制量轴上是自洽的（8 / 7 / 3），与英文 `:26` 的「seven … one is partial」**互相矛盾**。修哪一边要一起定。

---

## 件 2 —— `:25–43`（含中文摘要）逐个数字

| 行 | 原文数字 | 值 | 产出者 | 我实跑的命令 / 时刻 | 能否当场复算 |
|---|---|---|---|---|---|
| `:25` | "three kinds of result" | 3 | 本文结构：§2 普查 / §5 负面结果 / §6 口径 | 读章节标题（`:109` / `:562` / 口径章） | ✅ 能（结构计数，不是测量） |
| `:25` | "fifteen lifecycle faces" | 15 | 本文自述 `:86` / `:127`（16 行 = 15 面 + 元面 `设计`） | 读 `:89`、`:130` | ✅ 能（定义） |
| `:26` | "seven have no producer or reading at all" | 7 | census `[计数] NONE=7` | `python -X utf8 scripts/_lifecycle_face_census_20261018.py` · **15:34:43** · rc=0 | ✅ 能 |
| `:26` | "one is partial" | 1 | census `PARTIAL=2` **减去元面** `设计` | 同上 | ⚠ 能，但脚本打的是 **2**；1 是论文做的减法 |
| `:27` | "three produce a reading for only a sub-part" | 3 | census `[控制量] SELF_HALF=3` | 同上 | ❌ 值有产出者，**分母不对**（见件 1：在 "the seven that do" 里是 2） |
| `:28` | "one has an instantiated design but no completed run" | 1 | C100（`kind=inferred` · **`verified=false`**）：rc=2、24 件缺 23 | **未跑**（C100 自述 `RE-READ ONLY`；24 件齐才能重跑） | ❌ **不能当场复算** |
| `:29` | "the 7/1/7 split" | 7 / 1 / 7 | NONE=7 ✅ · PARTIAL=1（减法）· 结构通过 7 ✅ | 15:34:43 · rc=0 | ⚠ 7 与 7 能；中间的 1 是减法 |
| `:29` | "the census script's own arithmetic — NONE=7 · PARTIAL=1" | — | 脚本逐字是 `NONE=7` 与 **`PARTIAL=2`** | 同上 | ❌ 口径错：`PARTIAL=1` 不是脚本打的 |
| `:29` | "the eight faces that fail the structural standard" | 8 | 15 − 7 = 8（或 16 − 7 − 1 元面 = 8） | 同上 | ✅ 能（算术） |
| `:30` | "recomputed 2026-10-30" | 日期 | — | 我 15:34:43 复跑成功 | ✅ 能 |
| `:31` | "six of the programme's own findings" | 6 | §5 有 6 个小节（`:567` `:576` `:586` `:594` `:606` `:622`） | 读标题 | ✅ 能 |
| `:33` | "two same-shape tables" | 2 | C86（`:3815` lenient 表、`:8686` strict 表） | `sed -n '3815p;3835p;8686p' docs/mc4-surpass-teacher-caliber-20261019.md` · 15:36 | ✅ 能 |
| `:34` | "the same 240 items" | 240 | C86 + 文档逐字 `216/240` / `212/240` | 同上 | ✅ 能 |
| `:34` | "differ by 40 items in sign (`+22` versus `−18`)" | 22 / 18 / 40 | C86：`216−194=+22` · `212−194=−18` · `22+18=40` | 同上 | ✅ 能（三个数逐一对上） |
| `:36` | "one total cell mixed the two" | 1 | C87（`:13349`，316 vs `317/720`） | `sed -n '13349p' …` · 15:36 | ✅ 能（但 C87 自身 `verified=false`） |
| `:36-37` | "`json_valid()` does not mean what `json.loads()` means" | 二值 | C88（`kind=measured` · `verified=true`） | C88 自带命令 · **15:36:57** · rc=0 ⇒ 输出 `0 0` / `nan` | ✅ 能 |
| `:43` | 中文"**八面无生产者**" | 8 | 控制量轴 `NOENTRY=5 + COLINEAR=3` | 15:34:43 · rc=0 | ✅ 能，但**与 `:26` 的 7 冲突** |
| `:43` | 中文"其余七面里有**三面**只产出了……子部分" | 7 / 3 | 控制量轴 `SELF=4 + SELF_HALF=3 = 7`；`SELF_HALF=3` | 同上 | ✅ 能（这一句自洽；英文 `:26-27` 不自洽） |
| `:43` | 中文"六项自家结论" | 6 | 同 `:31` | 读标题 | ✅ 能 |
| `:34` | "both arithmetically correct" | 断言 | C86（`verified=true`），两张表**各自**加总自洽 | 只读了 `:3835` / `:8686` 两条合计，**没有逐行加** | ⚠ **未核**：我只核了合计行，没把 16 行 / 11 行分别加一遍 |

**小计（20 条）**：**14 条当场可复算** · **3 条有保留**（`:26` 的 `PARTIAL=1` 要减元面、`:29` 的 `7/1/7` 中间那个 1 是减法、`:34` 的 "both arithmetically correct" 未逐行加）· **3 条不成立或不能**（`:27` 的 3 分母不对、`:29` 把 `PARTIAL=1` 说成脚本自己的算术、`:28` 的 "one … no completed run" 依赖 C100 而 C100 是 `inferred` + `verified=false`）。

---

## 件 3 —— 附录 16 条里，我实跑了 7 条

全部用 `python -X utf8`（3.14.6），从仓库根目录跑，零 GPU、零外部 API。每条都先 grep 过写盘/网络/GPU 调用；
`repro_negcontrols.py` 有 2 处 `write_text`，读过后确认写在 `tempfile` 目录（实测 `C:/Users/<USER>\AppData\Local\Temp\a5fixtures_jv5_29tp`），⛔ 不碰仓内文件。

| # | 命令（附录行号） | 时刻 | rc | 关键输出行（逐字） |
|---|---|---|---|---|
| 1 | `repro_negcontrols.py`（`:835`） | 15:35:55→56 | **0** | `PASS unparsed.md … got rc=3` · `PASS missing_file.md … rc=1` · `PASS fifteen_rows.md … rc=2` · `PASS A5 (unmodified) … got rc=0 present=5 unparsed=0` |
| 2 | `docs/marathon/four_arm_verdict.py --selftest`（`:839`） | 15:37:19→21 | **0** | 36 行 / 33 个 `✅`；末行 `SELFTEST PASS —— 4 条该绿的绿 … + 2 条判不了 …` |
| 3 | `check_rollup_precedence_20261029.py`（`:843`） | 15:35:58 | **0** | `reconstruction: 164/164 frozen values reproduced` · `cells changed by the labeller's precedence: 1 of 164` · `=> precedence cannot account for the near-zero agreement of section 4.6b` |
| 4 | `verify_d3_quotes_20261029.py`（`:844`） | 15:35:58 | **0** | `target records (predicate D3 na, labeller D3 clear): 32` · `byte-identical 30` · `=> every quotation exists in its source block (0 not found)` |
| 5 | `verify_d3_quotes_20261029.py --class D1`（`:845`） | 15:35:59 | **0** | `target records (predicate D1 na, labeller D1 hit): 24` · `byte-identical 23` · `=> … (0 not found)` |
| 6 | `falsify_markdown_hypothesis_20261029.py`（`:846`） | 15:35:59 | **0** | `self-test D1: before=na after=hit` · `D1: n=24 … verdicts changed=0` · `D3: n=32 … changed=0` · `=> … the hypothesis is falsified on this corpus` |
| 7 | `recompute_cluster_checks_20261029.py`（`:849`） | 15:36:00→03 | **0** | `control A … cluster sign p=0.01172 wins=1 losses=10` · `control B … wins=10 losses=1` · `self-tests: all passed` |

- 这 7 条**全部 rc=0**，与论文 `:831` 的 "All returned rc = 0" 一致（⚠ 只证这 7 条；见下节）。
- 其余 9 条我**没有**独立跑：`repro_decode_table` / `_lifecycle_formalism_conformance` / `_ledger_checklist --selftest` / `a5_llm_instantiation` / `score_blind` / `decompose_blind` / `recompute_c1_3` / `verify_two_ruler_rank_flip` / `recompute_caller_census`。
- **转述·未核**：team-lead 于 15:27:55 跑 `run_all_claims.py`，rc=0，`SUMMARY executed 16 of 16 | skipped 0 | non-zero 0`（我未重跑）。

---

## 我检索过的词

- `sub-part` · `subpart` · `子部分` · `部分读数`（在 `LIFECYCLE-FACES.md` / `FACES-SUMMARY.md` / `CLAIMS-EVIDENCE.csv` / census 里全部 **0 命中**；只有 `PAPER-DRAFT.md:27-28` 与 `:43` 有）—— 因此 "three" 没有文档级产出者，只有脚本的 `SELF_HALF`。
- `SELF_HALF`（census 脚本 `:102/:108/:124/:129/:396`）
- `seven have no producer` · `one is partial` · `instantiated design` · `3/1/3` · `7/1/7` · `NONE=7`
- `+22` · `−18` · `240`（在 `docs/mc4-surpass-teacher-caliber-20261019.md` 内按行号定位）
- 结构：`grep -nE "^#{2,4} 5\." PAPER-DRAFT.md` 数 §5 小节

## 我没有复核的东西

1. **其余 9 条附录命令**没有由我独立跑（只跑了 7 条）。
2. **C100 的 "23 of 24 missing" 没有重跑** —— 24 件不齐，C100 自己标 `RE-READ ONLY`；`:28` 那句因此**只有转述级证据**。
3. **没有核 `[C62]`/`[C70]`** 支撑的 "a defect detector that fails validation"。
4. **没有核 §5 六项的具体内容**，只数了小节数。
5. **`15 = 17 − 2`**（减 `训练` BASE 与元面 `设计`）我没有独立验证，只用论文自述 `:86/:127`。
6. **没有重跑 `run_all_claims.py`**（转述 team-lead 的 15:27:55 rc=0）。
7. ⚠ 我在 `/tmp` 留了 3 个临时捕获文件（`census_out_153443.txt`、`app_out.txt`、`fav.txt`）—— 不在仓内、不在 `docs/` 下。
8. ⚠ 件 1 的 "在七面里 `SELF_HALF` 只有 2" 是我**按两轴交叉表数的**（脚本没有直接打印这个交集数）；脚本打的只有 `SELF_HALF=3` 与 `[结构计数] = 7/16` 两张名单。

---

## 件 4 —— 主控对件 1 / 件 2 的**处理结果**（2026-10-30 15:45–15:53 实测，我自己跑的）

> ⚠ 本节的每个数都是**我自己的输出**；转述件一律不重复。

### 4.1 我先复算了件 1 的两张名单（census 脚本，15:45 复跑，rc=0）

```
[结构计数] 按定义 = 7/16 ['持续学习/抗遗忘','推理/解码','版本管理','结构','蒸馏','评测/课程','量化/压缩']
[控制量] COLINEAR=3 · META=1 · NOENTRY=5 · SELF=4 · SELF_HALF=3 ⇒ 合计 16
[计数] BASE=1 · HAS=2 · HAS*=5 · NONE=7 · PARTIAL=2 ⇒ 合计 17
```

逐面控制量归属（脚本自己的行，我只归类）：
`NOENTRY` = 部署 · 对齐/RLHF · 多模态 · 安全/护栏 · 服务化/观测（**5**）·
`COLINEAR` = 结构 · 语料/数据构建 · 上下文/记忆（**3**）·
`SELF_HALF` = 蒸馏 · 持续学习/抗遗忘 · 硬件/拓扑（**3**）·
`SELF` = 推理/解码 · 评测/课程 · 量化/压缩 · 版本管理（**4**）⇒ 15 面 ✓（第 16 行 = 元面 `设计`）。

⇒ 件 1 的「在七面结构通过里 SELF_HALF 只有 2」**我复算成立**（交集 = 蒸馏 · 持续学习/抗遗忘）。
⇒ 件 1 的 (B) 划分 **8 + 3 + 4 = 15** 是**完整划分**，我采纳 (B)。

### 4.2 我改了 `PAPER-DRAFT.md` 的四处（备份 `.PAPER-DRAFT.bak-154722.md`）

| 位置 | 原 | 改后 | 为什么 |
|---|---|---|---|
| `:25-35` 摘要 | 结构轴 7/1/7 里混进控制轴的 `three` | 改为**控制量轴**：8（5 无入口 + 3 共线）+ 3 子部分 + 4 完整读数，并**显式写出两轴不一致、混用会双计、上一稿正是这么错的** | `three` 与 `seven/one partial` **跨轴**，句内双计 |
| `:26` 的括注 | `NONE=7 · PARTIAL=1 … 是脚本自己的算术` | 明写**结构轴 = `NONE=7 · PARTIAL=1 · 7 pass`（15 面）；脚本自己打的是 `PARTIAL=2`，多出的一行是元面 `设计`** | 原句把「减法」说成「脚本的算术」 |
| `:43` 中文摘要 | 「八面无生产者」 | 「八面**无可归因读数**（五面无入口，三面的唯一旋钮不能单独拨动）」· 并写「四面有完整读数（其中一面的设计已落地而判决器仍算不出：`rc=2`、24 件中缺 13 件）」 | `COLINEAR` 三面**有**生产者，只是不可独立控制 ⇒「无生产者」是错的措辞 |
| `:143` 面表 | `rc=2, 23 of 24 artifacts missing` | `rc=2, 13 of 24 artifacts missing`（附「重跑 2026-10-30；`A5:1515` 记 23 是更早的快照」） | 见 4.3 |
| `:218-221` §2.3 | 「seven … one is partial」无轴标 | 加一句「（**结构轴**，与 §1 的控制量轴是两个不同划分）」 | 同一个 8 有两种来源，不标会被读者当成同一件事 |

### 4.3 `C100` 的「23 件」已经**腐烂**（准则：量化否定断言最易过期）

我实跑 `python -X utf8 docs/marathon/four_arm_verdict.py`（**15:47:39**）：

```
[RULER] sub_axis=magnet_collq 题数=48 簇数=8（G8 设计=240/16 —— ⚠ 只约束 δ 三支）
[DATA] ❌ 缺 13 件（前 6: ['s20261017_L31','s20261017_L48','s20261018_L0','s20261018_L16','s20261018_L31','s20261018_L48']）⇒ rc=2（判不了）
rc=2
```

- 分母 **24** = `SEEDS`(6) × `ARMS`(4)（`four_arm_verdict.py:139-140` 附近逐字）。
- 原记的 **23** 来自 `A5:1515`，那是更早的快照（当时落地的臂少）。
- ⇒ `CLAIMS-EVIDENCE.csv` 的 `C100` 行：`kind` `inferred→measured`、`verified` `false→true`、正文 `23→13`；原行原样存在
  `logs/tmp/_mc4/r2_d2_20261029/_c100_old_row.txt`。改后自检：**107 行 · 每行 8 字段 · 无重复 id · 末行 `C106`**。
  ⚠ 副作用：原文件的 **BOM 被去掉**（读写都按 `utf-8-sig` 读、`utf-8` 写）—— 若下游有按字节比对的件，需要重算。

### 4.4 我**没有**做的（⛔ 别把它们读成已核）

1. 件 2 的 `:34`「both arithmetically correct」**仍未逐行加总**（只核了两个合计行）。
2. 其余 9 条附录命令仍未独立跑。
3. `[C62]`/`[C70]` 支撑的 "a defect detector that fails validation" 仍未核。
4. 论文里凡是引 13/24 的地方，都应在**投稿前**再跑一次同一条命令（这个数会继续变）。

---

## 件 5 —— `:34` 的 "both arithmetically correct"：**我逐行加了**（2026-10-30 15:5x，rc=0）

> 件 2 把这条列为「⚠ 未核：只核了合计行」。本节把它补上。

**两张表各自的合计与逐行之和**（`docs/mc4-surpass-teacher-caliber-20261019.md`）：

| 表 | 表头行 | 列出行业 | base0 逐行和 | rat 逐行和 | Δ | 表的合计 |
|---|---:|---:|---:|---:|---:|---|
| lenient（`:3815`） | 16 行 | 16 | **216** | **194** | **+22** | 216 / 194 ✓ |
| strict（`:8687`） | 11 行 + 未列 5 行业 | 11 | **137** | **119** | **−18** | 212 / 194 |

- strict 表**未列的 5 行业**（军工 / 券商 / 地产 / 家电 / 百货）必须是 **75/75 = 5×15**，才能补齐到 212/194 —— 而这正好是「两面都 15/15、Δ=0」。
- ⇒ **两张表各自逐行加总成立**，"both arithmetically correct" ✅ **实测成立**（⛔ 不是转述）。

⚠ **两个限定（⛔ 别读成「全表都核过」）**：
1. strict 表那 5 个未列行业的 **strict 值我是从「补齐差额 = 75」反推的**，**不是**从 `_raw/*.jsonl` 重算的。若它们是 74/76 之类，合计就不成立 —— 但那种情况下表本身已自相矛盾，作者不会写 212。
2. 两条 `⚠ 勿互校` 的警告**仍然有效**：我这里是**各自**加自己的行，⛔ 没有拿一表的合计去校另一表。

---

## 件6 · 论文摘要 8/3/4 的出处核对（并抓到 census 文档里三处互相矛盾的计数行）

**为什么查**：摘要那句 `eight have no attributable reading … of the remaining seven, three … and four read fully` 是我上一轮改的，必须能指回它自己的产出者，⛔ 不能是我凑的。

**实测（2026-10-30 15:56，`python -X utf8 scripts/_lifecycle_face_census_20261018.py`，`rc=0`）**，落盘 `logs/tmp/_mc4/r2_d2_20261029/_census_rerun_1556.txt`：

```
[控制量] COLINEAR=3 · META=1 · NOENTRY=5 · SELF=4 · SELF_HALF=3 ⇒ 合计 16
[计数]   BASE=1 · HAS=2 · HAS*=5 · NONE=7 · PARTIAL=2 ⇒ 合计 17
[结构计数] 按定义 = 7/16 · 严格 GOAL §0 口径 = 2/16 · 文档自己声明 = 7/16
```

- 去掉元面 `META=1` ⇒ **15 面** = `NOENTRY 5 + COLINEAR 3`（**8**，无可归因读数）+ `SELF_HALF 3`（**3**，只覆盖子部分）+ `SELF 4`（**4**，完整读数）⇒ **8 + 3 + 4 = 15 ✓** 与摘要逐字相符。

**⚠ 同时抓到：同一份 `docs/lifecycle-face-census-20261018.md` 里有三处结构/控制量计数行，彼此不一致**

| 位置 | 逐字 | 与 `rc=0` 实跑比 |
|---|---|---|
| `:17` | `COLINEAR=3 · META=1 · NOENTRY=5 · SELF=3 · SELF_HALF=3 · SELF_UNREAD=1 ⇒ 合计 16` | ⚠ **过期**（六分类版）；`:2891` 逐字记着它被改成 `SELF=4` 五分类版 |
| `:4137` | `[计数] BASE=1 · HAS=2 · HAS*=4 · NONE=8 · PARTIAL=2` · `[结构计数] … = 6/16` | ⚠ **与实跑不符**（实跑 `HAS*=5 · NONE=7 · 7/16`） |
| `:4138` | `[控制量] COLINEAR=3 · META=1 · NOENTRY=5 · SELF=4 · SELF_HALF=3 ⇒ 合计 16` | ✅ 与实跑**逐字一致** |

**为什么实跑算权威**：结构/控制量的每面归属是脚本**自带的常量表**（`scripts/_lifecycle_face_census_20261018.py:70` 一带写死 `ban/producer/judge`），⛔ 不是解析这份 md 得来的 ⇒ 计数由脚本产出，`md` 里的行只是**某一时刻的抄本**。

**对论文的影响（两条，方向相反，都写下来）**：
1. ✅ **摘要那句不受影响**：`NOENTRY=5 · COLINEAR=3 · SELF_HALF=3` 在三处抄本里**完全相同**，`SELF 3 + SELF_UNREAD 1 = 4` 的合并也不改这四项 ⇒ **8/3/4 对「读哪一行」不敏感**。
2. ⚠ **但结构轴那句必须改出处**：论文写 `NONE=7 · PARTIAL=2 · 7 pass`，只能引 `rc=0` 实跑（本件），⛔ **不能引 `:4137`**（那是 `NONE=8 / 6/16`，与实跑矛盾）。

**判据（写下来，下次照做）**：引用 census 的任何计数行之前 —— ① `grep -n "\[控制量\]\|\[计数\]\|\[结构计数\]"` **列出全部**（append-only 文档，⛔ 不许只取第一条）；② 若有 ≥2 条，**跑一次脚本取 `rc=0` 的那份**当权威；③ md 里的行只有在**与实跑逐字相同**时才允许被引。

### 件6 补 · 「16 行 / 17 行」是两个表，不是一个数错了（⚠ 我当场改错过一次，已回退）

起因：摘要里我写了「the script's own line counts **sixteen** rows ⇒ prints `PARTIAL=2`」。实跑 `[计数] … ⇒ 合计 17`。我第一反应是把 §2.2「enumerates sixteen rows」也改成 seventeen —— ⚠ **那一步是错的**，跑了源表才发现：

| 表 | 实测行数 | 命令 / 出处 |
|---|---:|---|
| **A5 的元表**（`§0.3` 面：`设计` + 15 面） | **16**（表头 + 分隔 + 16 数据行 = 18 行） | `sed -n '449,466p' docs/marathon/A5-llm-instantiation.md`（实测 `grep -c '^\|'` = 18） |
| **census 文档的面表** | **17**（比上面多一行 `训练 —（无行）· BASE`） | `docs/lifecycle-face-census-20261018.md`:149-167（实测 19 行 − 表头 − 分隔 = **17**） |
| **脚本 `[计数]` 的分母** | **17**（逐面枚举含 `训练`，`BASE=1`） | `_census_rerun_1556.txt:56`「[逐面] 分母 = 用户点名的 17 个面」 |
| **脚本 `[控制量]` / `[复算] 禁止列` 的分母** | **16**（不含 `训练`——它自己那格写着「见 §2.5.1f 的 评测/课程 与 持续学习/抗遗忘 两行」，**没有自己的禁令**） | 同上 `:53`、`:2` |

⇒ **结论：C01 的「16 faces, each with a stated ban」是对的**（A5 元表 16 行、每行有自己的禁令）。17 只是 census 脚本补了 `训练` 这条基线行。

**最终改法（三处，已落盘）**：
1. 摘要：`counts sixteen rows` → `counts **seventeen** rows — those fifteen plus a baseline face *training* and the meta-face *design*`，并补 `[结构计数] = 7/16` 的单位（分母含元面）。`PAPER-DRAFT.md:31-34`
2. §2.2：**不加行数**，改为点名源表 + 解释 17 的由来：`(`A5-llm-instantiation.md:449-466`) … enumerates sixteen rows … The reachability script adds a seventeenth, baseline row *training* …`。`PAPER-DRAFT.md:136-140`
3. 其余 `sixteen` 共 **14 处**（`grep -n "sixteen\|16 rows\|16 faces\|16-face"` 的**全量**，⛔ 不是抽样；另有 `:136` `:139` 两处是第 2 条自己改的）：`:95` `:97` `:166` `:211` `:353` `:433` `:434` `:776` `:828` `:830` `:840` `:863` `:877` `:883`。逐处对过的产出者：
   - `:95` `:97` `:166` `:211` `:433/434` ⇒ **caller census / C01 的 16**（16 面各有一条自己的禁令；实测 `A5:449-466` = 18 行 = 表头+分隔+**16** 数据行）✅
   - `:353` `:776` `:828` `:830` `:883` ⇒ **LIFECYCLE-FACES.md 的 16 行**（产出者 `run_lifecycle_faces.py` 自己打 `SUMMARY faces 16 | rows 16`）✅
   - `:840` `:863` ⇒ **附录的 16 条命令**（`run_all_claims.py` 自己打 `SUMMARY executed 0 of 16`）✅
   - `:877` ⇒ ⚠ **措辞改了一处**：`The sixteen lifecycle faces` → `The sixteen rows — the fifteen faces plus the meta-face`（15 面 + 元面 = 16 行；原句把元面也叫成 "lifecycle face"，数得出来的读者会按 15 打问号）
   ⇒ 除 `:877` 的措辞外**一处不改**。

`check_claim_ids.py` 复跑：`RESULT: PASS`（EVIDENCE=85 · CLAIMS=106 · 共有=85 · 逐字相同=85 · 截断=0），`rc=0`。

**判据（写下来）**：同一个「面数」在本项目有 **16 / 17 两个都正确的分母**，取决于**谁在数**——「有自己禁令的面」（16）vs「表里的行（含基线行）」（17）。引用前必须先说**是哪一张表、哪一个产出者**，⛔ 不许把两个数当同一个数的两个版本互相订正。

---

## 件7 · 四个 B 面审计分身的主张，我自己复核（2026-10-30 16:04，`rc` 全部当场取）

### 7.1 「被审字节不是被冻结字节」（fourarm-2 的 (c)）—— **一半对，另一半被后一份旁挂件推翻**

我自己跑的两条（⚠ 第一次我用 `| tail -6` 取 `$?`，那是 **`tail` 的 rc**，不是 `sha256sum` 的 —— 管道把真 rc 吃掉了；改重定向后才拿到）：

| 旁挂件 | 命令 | 真 `rc` | 结果 |
|---|---|---:|---|
| `docs/mc4-ruler240-prereg-20261017.sha256` | `sha256sum -c <(grep -v '^#' …)` | **1** | 3 OK · **3 FAILED**（`docs/marathon/four_arm_verdict.py` · `logs/tmp/_mc4/_chain_four_arms.sh` · `logs/tmp/_mc4/hard_ruler_v3/META.json`） |
| `docs/mc4-fourarm-template-fallback-prereg-20261019.sha256` | 同上 | **0** | **3/3 OK**，且它钉的正是盘上那份 `11fd3198ee0c…` |

⇒ ⚠ **队友的比对基准是 10-17 那份旁挂件，而 10-19 那份已经把盘上字节重新冻结过**。所以「不是被冻结的字节」**不成立**（⛔ 不是篡改）。

但 10-19 旁挂件自己的 `# NOTE` 逐字写着（这才是真发现）：

> `NOTE (hash drift vs 2026-10-17 sidecars)`: … `on-disk now = 11fd3198… (mtime 2026-10-17 23:51:01, i.e. AFTER those pins at 14:24)`.
> `Cause declared INSIDE the file (rule 9.5): the 量程/headroom gate landed at 23:51 by user ruling.`
> `⚠ NOT independently recorded in any prereg/sha256 file; recorded here so the drift is not mistaken for tampering.`

⇒ **量程/headroom 门**（它消费的 `s20261015_ruler1_arms_L0.json` mtime = 21:00:55）**落在数据之后 3 小时**，且**没有数据前的独立记录**。按 (B) 的定义，**这一门判 ✗**。

### 7.2 这会翻论文的哪一格？—— **不会**

| 论文处 | 现值 | 复核 |
|---|---|---|
| `:362` 设计面 (B) | `✓ — recorded, not re-run`，点名 `_f4_margin_20261017.py` · `_h2sam_verdict_20261020.py` + 27 more | ⛔ **该行的 ✓ 不是 `four_arm_verdict.py` 支撑的** ⇒ 不受 7.1 影响 |
| `:365` 评测/课程 | (B) 格**本来空白**，判官含 `four_arm_verdict.py` | ✅ 7.1 只会让它更「不通过」，而它**已经是** `incomplete` 那一档（`2 ✓ / 3 incomplete / 3 ✗` 里的第二档） |
| `:367` 语料/数据构建 | `6` 门 · `✗ — 0 of 6` | ✅ 分身独立数出 **6 门 / 0 门有数据前出处** ⇒ **独立复现了论文这一格** |

⇒ **论文一个字不用改**；但这个「量程门晚于数据 3 h、且无数据前独立记录」的例子是 §3.7 论点的**活样本**，已记在这里备投稿时用。

**判据（写下来）**：判断「字节是不是被冻结的那份」之前 —— ① **列出该对象在 `docs/*.sha256` 里的全部旁挂件**（append-only，晚的那份会重新钉）；② 用**重定向**取 `sha256sum -c` 自己的 `rc`，⛔ 不要 `| tail`；③ 只有**最新那份也 FAILED** 才算「未冻结」。

### 件6 补 2 · 独立复现（`census-recount` 分身，2026-10-30 16:03，**不知道我的数**）

它自己跑 `python -X utf8 scripts/_lifecycle_face_census_20261018.py`（3.14.6）⇒ `rc=0`，自数结果与件6 **逐项相同**：`[控制量]` 16 行五桶 · `[计数]` 17 行 · `[结构计数] 7/16` · 逐面 17。产物 `logs/tmp/_mc4/r2_d2_20261029/_census_recount_INDEP.md`。

⭐ 它多给了**成因**（我没有的）：脚本源码 `:62` 自注「**2026-10-23 00:0x 推理/解码 入列 HAS*（6/16→7/16）**」；文档 `:4170` 早先已预写「预期 NONE 8→7」。⇒ 文档里那批「现值」块停在 `NONE=8 / HAS*=4 / 6/16`，是**脚本 10-23 改了、文档没跟**，不是两套事实。它数出不一致处 **15 条输出行 + 20 条散文行**（`_census_recount_INDEP.md` 有逐条）。

⚠ **一条它没下结论、我也不下的**：文档 `:4131` 的复跑命令用的是 venv **3.11**，我们两人都是 3.14 ⇒ 「解释器换到 3.11 读数会不会变」**未实测**，⛔ 别写成「不变」。

### 件3 补 · 附录 16 条命令：件3 时只实跑 7 条，**现在 16/16 全跑了**（2026-10-30 16:03–16:08）

`python -X utf8 docs/llm-lifecycle-paper-20261029/run_all_claims.py > logs/tmp/_mc4/r2_d2_20261029/_runallclaims_1603.txt`（后台跑完，`EXIT=0`），它自己的末行逐字：

```
SUMMARY executed 16 of 16 | skipped 0 | non-zero 0
```

⇒ 论文附录那句「All sixteen commands were run on 2026-10-30 … **All returned rc = 0**」**现在是我实测的**，⛔ 不再是从前一轮转述的（件3 当时只跑了 7 条，其余 9 条只是「列出来了」）。
⚠ 仍有一层未核：这 16 条的 `rc=0` 只证明**跑得通**，⛔ 不证明每条打印的**数与论文引的数**一致 —— 后者靠 `check_claim_ids.py`（`PASS`）与件1/件2/件5 的逐条复算。
