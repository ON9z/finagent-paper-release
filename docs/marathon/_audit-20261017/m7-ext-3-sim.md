# m7 分片：域包(5) + 核心模拟器(sim) + 下界闸普查 审计报告

## 阅读范围与证据强度声明

**读全的**（本会话逐行通读）：`sim/README.md`(294) · `sim/facts.py`(398) · `sim/run_all.py`(124) · `floor-default-path-census-20261016.md`(450) · `ext/coach/README.md`(537) · `ext/environment/README.md`(370) · `ext/individual/README.md`(541) · `ext/recovery/README.md`(467) · `ext/strength/README.md`(629)。
**只读判据/断言段的**：各包 `run_*.py`（入口分派、计数闸、比较点）+ `facts_*.py`（FACTS/FACTS_FLOOR/BAD_INPUTS）——**模型数学式本身未逐行读**。
**实测 vs 转述**：凡标【实测】= 本会话我跑过/import 过/grep 到；【转述】= 抄自文件自身声明或其 README 运行记录；【推断】= 我推的。**⛔ 我没跑过任何包的「摘 1 条」破坏性探针**（除 coach，见 C 节，那是内存内 pop，不落盘）——下表 rc 一律为【转述 census】。

---

# A. `docs/marathon/sim/` — 核心模拟器（S1 焦点）

**1. 一句话**：A3 的形式化把马拉松成绩与五类生理机制（冲量–响应 Riegel 幂律 / 临界功率 W'bal / 糖原与超量恢复 / 累积损伤 / ACWR 四法）写成 10 条带容差的可执行事实 F1–F10，每条标 REPRO/CONFORM/CALIB 三档。

**2. 否定判决普查**

| # | file:line | 判了什么 | 实际考虑到的维度 |
|---|---|---|---|
| N1 | `sim/facts.py:200-203`（逐字）"`struct_ok` is TRUE BY CONSTRUCTION and therefore bears NO weight as a test … => F6 is falsifiable through EXACTLY ONE entry: `spread_ok` (the band [1.5, 8.0])." | F6 的**两入口之一恒真**，实际可证伪口径只有一条 | 只考虑"acute 窗口排除是否只可能抬高比值"（单调方向）——**未考虑**可证伪性应由**多条独立入口**承重 |
| N2 | `sim/facts.py:264` `tier = "CALIB"` + `sim/README.md:254`「因此**本目录只把它算作 0.5 条**」 | F8 **降级计量**：模型自洽 ≠ 事实复现 | 只考虑"6.9% 是标定出来的、无涌现成分"——**未考虑** CALIB 条目是否应占 S1 的一个名额 |
| N3 | `sim/README.md:94`（逐字）"`CALIB` —— 已发表值是**标定锚点**（F8）。**这一层结构上不能证伪"映射系数选得对不对"**，只做自洽。" | 同 N2，口径声明 | 同上 |
| N4 | `sim/README.md:240`（逐字）"⚠ 四个百分数是**转述**，我**未能**独立复算（原文数据集不可得）；F6 只断言"四法离散 ≥1.5× 且 uncoupled>coupled"这条**结构**性质" | **接不到独立数据的**已发表量（16.2/18.9/25.8/33.4%）**退出判据**，改为断结构性质 | 只考虑"数据集是否可得"——**未考虑**"该条若不计，F6 还算不算一条 REPRO" |
| N5 | `sim/README.md:239`（逐字）"**30 项研究 meta** 见 … *Front Physiol 2025* `doi:10.3389/fphys.2025.1620943` \| **canonical**；meta 为**二手，未在线复核**" | 同上（F5） | 同上 |
| N6 | `sim/README.md:256`（逐字）"**次站不住的 = F5/F7（tier=CONFORM）** —— 它们的"已发表值"是**参数区间**，模型只是"落在区间内"" | **判据作用在参数上、不在输出上** | 只考虑"值是否落在区间"——**未考虑**区间本身宽到何种程度仍有判别力 |
| N7 | `sim/README.md:238`（逐字）"撞墙定义出自 前作所引 *Sci Rep 2026* `doi:10.1038/s41598-026-56334-7`（**二手，未在线复核**）" | F4 的量级来源**未在线复核** | 只考虑"canonical 生理量级"——**未考虑**引用链是否可追 |
| N8 | `sim/README.md` §5.1 外部网络通路**大面积失败**（`pool_collapsed`、wikipedia timeout 等） | 复核通路本身出了故障 | —— |

**⚠ 无一条以 `status=FAIL` 收场**：`sim/run_all.py` 默认 10 条全 PASS。即 §2 的 N1–N7 全是**口径/计量层面**的负判决，不是"事实复现失败"。

**3. 漏维度检查（逐项枚举后下判）**
枚举该域的合理但被省略维度：①ACWR 的**四法**是否应各计一条（现合并为 F10 一条）②**个体差异/配速策略**（负分割 vs 正分割）对撞墙距离的影响 ③**温度/湿度**对糖原耗竭与心血管漂移的联合项 ④耐力表现的**性别/年龄**分层 ⑤环境（坡度/海拔）。逐条对：
- ①**确为漏维度**（四法触发率之差 16.2–33.4% 本身是核心结论，被压成一条结构断言 = N4 的后果）。
- ②③④⑤ **不算漏**——它们属于 `ext/<域>` 的域包职责（环境域有独立包），`sim/` 声明为**核心机制最小集**（`sim/README.md:19` tier 定义表），此处不重复展开是设计内。
⇒ **结论：1 条真漏（ACWR 四法塌成一条，与 N4 同根），4 条属域包分工，不判为漏。**

**4. S1 核心问题（≥5 条带容差的已发表定量事实）**
- **【实测】默认入口 `10/10 PASS (fail=0 skip=0 error=0)`，RC=0。**
- **承重计数**：【转述 `sim/README.md:254`】"真正承重的 ≥5 条由 F1/F2/F3/F4/F5/F6/F7/F9/F10 提供" = **9 条**，F8 只算 **0.5 条** ⇒ **计 9.5 条 ≥ 5，S1 达标**。
- **未能复现的**：无一条报 FAIL。**三处"已发表值不吻合"被三种不同手法吸收**：
  1. **F6**：已发表四法触发率**转述且不可复算** ⇒ 判据从"复现四个百分数"改成"离散 ≥1.5×"（**降级为结构断言**，N4）。
  2. **F5**：meta 二手未核 ⇒ 判据落在**参数区间** `[1.5,3.0]x`（N5/N6）。
  3. **F8**：无涌现成分 ⇒ **降 tier 到 CALIB + 计 0.5 条**（N2）。
  ⚠ **这三处正是"漏维度检查"的落点**：S1 的 ≥5 是通过**计分口径调整**达标的，不是靠新增可复现事实。若把 F5/F7（CONFORM·判参数）与 F8（CALIB）一并剔出，承重 = **7 条**，仍 ≥5 —— **达标结论对口径调整稳健**（这是我认为该点不必翻案的理由）。
- **失败如何处理**：未收线、未换层 —— 用**层降 + 计量折半**处理，且**在 README 内自陈**（不是静默）。

**5. 干预普查 + 自标未核/开放**
- 干预（负控）：`sim/README.md:143`【实测 grep】"facts with a named bad input : **10/10** -> F1,F10,F2,F3,F4,F5,F6,F7,F8,F9"。`sim/facts.py` `BAD_INPUTS` 逐条注入，`selftest()` 要求**每条都变红**，否则 rc=2（`run_all.py`：`len(covered) != len(F.FACTS)` ⇒ 2）。F6 **只有 1 条坏输入**（即 `spread_ok` band），与 N1 自洽。
- 自标未核：F4 撞墙定义（二手未核）· F5 30 项 meta（二手未核）· F6 四百分数（转述不可算）· F8 映射系数（标定）· §5.1 外部通路失败。

---

# B. `floor-default-path-census-20261016.md`（下界闸普查）

**1. 一句话**：把 14 个域包在**默认入口**下"计数闸的下界到底会不会红"逐包量了一遍，结论 = **默认通路即到下界 8 包，不到 6 包**。

**2. 否定判决普查 —— 原样抄出逐包 rc 表**（`floor-default-path-census-20261016.md:32-48`）

| 包名 | 默认入口 rc（摘 1 条） | 下界行在默认通路？ | 需要哪个旗标 | 下界常量住在哪 / 比较在哪 |
|---|---|---|---|---|
| `durability` | **0** | **N** 只打 `10/10 facts PASS (floor 11)` | `--coverage` | `run_durability.py:54 FACTS_FLOOR = 11`；比较 `:269` ∈ `check_coverage`（`:541` 进入） |
| `medicine` | **1** | **N** 只打 `denominators: facts=18 (floor 19)`；rc=1 来自别的闸 | `--coverage` | `run_medicine.py:50`；比较 `:208` ∈ `check_coverage`（`:410` 进入） |
| `environment` | **0** | **N** 只打 `denominators: facts=18 (floor 19) …` | `--coverage` | `run_environment.py:54`；比较 `:197` ∈ `check_coverage`（`:410` 进入） |
| `assessment`（默认入口） | **2** | **Y** `[FAIL] FACTS 19 / 下界 20` | **无** | `run_assess.py:47`；比较 `:187 check_floors` ← `:262 check_coverage` ← `run_suite:150` |
| `assessment`（`--cov`） | **2** | **Y** | **无** | 同上 |
| `psychology` | **0** | **N** 只打 `18/18 facts PASS (fail=0 skip=0 error=0; floor 19)` | `--selftest` | 常量 `facts_psychology.py:919`；比较 `run_psychology.py:223` |
| `race-tactics` | **0** | **N** `20/20 facts PASS (…; floor 21)` | `--selftest` | `facts_race_tactics.py:1391`；比较 `run_race_tactics.py:262` |
| `recovery` | **0** | **N** `15/15 facts PASS (…; floor 16)` | `--selftest` | `facts_recovery.py:624`（`:623` 声明形状照 `medicine/run_medicine.py:50`）；比较 `run_recovery.py:163` |
| `gear` | **2** | **Y** `^ denominator = 10 = len(F.FACTS), floor 11` + `!! fact count 10 < floor 11 …` | **无** | `run_gear.py:86`；比较 `:69` ∈ `run_suite` |
| `strength` | **2** | **Y** `facts registered: 9 (design floor 10)` + `rc=2 registered facts 9 < design floor 10 …` | **无** | `run_strength.py:76`；比较 `:86` ∈ `facts_registered()`（`:89 _floor_breach_rc`） |
| `biomechanics` | **2** | **Y** `!! fact count 16 < floor 17 …` | **无** | `run_biomechanics.py:50`；比较 `:177` ∈ `run_suite`（另一处 `:239` ∈ `check_coverage`） |
| `load-monitor` | **2** | **Y** `FACTS : 17 (floor 18)` + `!! 计数闸下界被破坏（⛔ 相对量 N/N 会静默吞掉它）: ['facts 17 < floor 18']` | **无** | `run_loadmon.py:47`；比较在 `floor_violations()`（`:89`），一处定义两处调用 `run_suite:186` · `check_coverage:238` |
| `periodization` | **2** | **Y** `^ 分母 = 21 = len(F.FACTS) ; 下界 floor = 22 !! 低于下界（少了 1 条）` | **无** | `run_periodization.py:40`；比较 `:128` ∈ `run_suite`（另一处 `:182` ∈ `check_coverage`） |
| `individual`（17:2x 补测） | **2** | **Y** `!! fact registration 18 / ran 18 < floor 19 (FACTS=18 FACT_ID=19) -- a fact was silently deregistered…` | **无** | 常量 = `run_individual.py` 的 `FACTS_FLOOR`（19）；比较 ∈ `run_suite`，另一处 ∈ `check_coverage` |
| `nutrition`（17:2x 补测） | **2** | **Y** `!! fact registration 20 / ran 20 < floor 21 (FACTS=20 FACT_ID=21) -- a fact was silently deregistered…` | **无** | 常量 = `run_nutrition.py` 的 `FACTS_FLOOR`（21）；比较 ∈ `run_suite`，另一处 ∈ `check_coverage` |

**合计**（`:50-51`，逐字）："**合计：默认通路即到下界 = 8 包**（assessment / gear / strength / biomechanics / load-monitor / periodization / **individual** / **nutrition**）…**默认通路⛔不到 = 6 包**（durability · medicine · environment → `--coverage`；psychology · race-tactics · recovery → `--selftest`）。"
§3.2 整跑（14 包）：`BAD = 0 / 1 / 0 / 2 / 0 / 0 / 0 / 2 / 2 / 2 / 2 / 2 / 2 / 2`，`BAD==2 的包数 = 8 / 14`。

**其它否定判决**：
- N1 `:55-58`：**coach ⛔ 不在表内**（17:04–17:08 才落盘，晚于测量）；`:56`「常量值 = **13**」；`:58`「要用本表说「全部包」，必须先把 `coach` 补测进来，**⛔ 不能拿 14 当「全部」**」。
- N2 §2.2「最坏形态」清单：**打出下界值但不比较** = durability(`10/10 …(floor 11)` rc=0) · medicine(`rc=1 来自别的闸`) · environment · psychology · race-tactics · recovery。
- N3 §2.3 assessment：默认入口 `GOOD 0 \| BAD 2 \| BAD+FLOOROFF 1 \| RESTORED 0` = **过定**（rc=2 不由下界独承）；`--cov` `0 \| 2 \| 0 \| 0` = 下界**独占**原因。→ 这是本文件**最有价值的方法论判决**：**没有 FLOOROFF 对照就不能把 rc=2 归给下界**。
- N4 §5 两处自伤：① 非 raw docstring 里的反斜杠路径 ⇒ SyntaxError；② heredoc 吞 `\u` ⇒ "escape" 把 CJK 换成同一 CJK，**所有信号报成功**。

**3. 漏维度检查**：该文件自身的**已知漏洞 = coach 缺测**（N1）——我已补测，见 H 节。**其余 14 包无漏**（`individual`/`nutrition` 第一版漏测，作者已自补，`:50` 标注）。

**4. S1 相关问题**：census **不覆盖 S1**（它是闸普查，不是事实复现普查）。但它的方法论直接适用于 sim：sim 的 `run_all.py` 属于"C 类"（比较在默认通路内，rc 会红）——**实测 sim 默认 rc=0 且下界行在通路内**，非「最坏形态」。

**5. 干预普查 + 自标未核**：逐包「摘 1 条」破坏性探针 + `FLOOROFF` 对照。自标未核：`:29`「行号 = 测量时刻（16:34–17:08）的读数，**随写入漂**」+ `:56` coach 常量值未引行号（防漂）。**⚠ 我复核确认该风险是真的**：coach 常量已从 13 漂到 **15**。

---

# C. `ext/coach/`（D15 教练与组织）

**1. 一句话**：把教练行为与组织支持形式化成 43 词 / 5 组（`A关系11` · `B行为13` · `C组织10` · `D依从性7` · `E元2`；`by_kind = {CTRL:19, OBS:18, STATE:0, DERIV:6}`）+ 15 条事实 K1–K15，其中 K12/K13 是**关于检索证据本身的断言**（tier `EVID`）。

**2. 否定判决普查**

| # | file:line | 判了什么 | 实际考虑到的维度 |
|---|---|---|---|
| C1 | `ext/coach/README.md`（K12，tier `EVID`） | **"本轮未取到「教练行为 → 耐力成绩」的 RCT"**（`found == False`） | 只考虑 RCT 这一种最高证据等级——**未考虑**队列/前后对照/单被试实验是否可作弱证据 |
| C2 | `ext/coach/README.md`（K13，`CoachMADE`） | 该 abstract 的 **CI 计数 == 0**（即它没报可用效应量） | 只考虑"论文是否给 CI"——**未考虑**"零 CI 是否等于零证据" |
| C3 | `ext/coach/README.md` §10 | 自陈 **6 处自查出的错** | —— |
| C4 | `ext/coach/README.md` §11 | **13 项未核** | —— |
| C5 | `ext/coach/README.md` §12 | **10 项未做** | —— |
| C6 | 【实测·我的补测】 | **coach 默认入口不到下界**（census 的 N1 就是这么警告的） | 见第 3/5 节 |
| C7 | `ext/coach/README.md` §6.1 | 复活命令 R1/R2（**已收线的检索线**） | —— |

**3. 漏维度检查（先枚举）**
枚举 coach 域合理但被省略的维度：①**教练行为本身**（反馈频率/指令式 vs 自主支持式）②**组织支持**（C 组 10 个 CTRL 全部落此）③**依从性**（D 组 7）④**运动心理学中介**（自我效能/动机）⑤**教练–运动员关系质量**（A 组 11）⑥**性别/项目差异**。
逐条对：**①–⑤ 都已建（A/B/C/D 四组 + E 元组）**，不构成漏。**⑥（性别/项目分层）未建** —— 但 coach 域的证据本身只有 K12/K13 两条 EVID，**没有可分层的数据**，故**不判为漏**（缺的是证据不是维度）。
⇒ **结论：coach 域 0 条真漏维度**。⚠ 但**C1 的后果**要写清：K12 判"未取到 RCT"用的是**最高证据等级**这一条尺；**换尺（队列/单被试）未试** ⇒ 这属于"证据等级口径"而非"域维度"，我标为**待用户裁的口径项**，不擅自升格为漏。

**4. S1 核心问题**：coach **不属 S1 统计范围**（S1 是 `sim/`）。但 coach 有**同形状的问题**：15 条 fact 中 **K12/K13 两条 tier=`EVID` = 关于检索结果的断言**，即"我检索了 / 没检索到"。**这不是"复现已发表定量事实"** —— 若按 S1 的尺量，coach 的承重事实 = 15 − 2 = **13 条**（仍需 ≥5，达标）。**失败处理方式 = 把"没找到"直接记成一条 fact**（而非记为缺口）—— 这是**与 sim 相反的手法**：sim 把接不到的数据**剔出判据**，coach 把取不到的证据**记成判据**。两者都自陈、都不静默，但**口径不一致**，建议主控留意。

**5. 干预普查 + 自标未核 + ⭐我的补测（实测）**
- 干预：【实测】默认入口 15/15 PASS、rc=0；控制表三条件 **15/15**；laws **8/8 PASS**。
- **⭐【实测·内存内探针，不落盘】coach 默认入口不比较下界**：
  - 探针：pop 掉 1 条 fact 后跑默认入口 ⇒ 输出含 `FACTS 14 PASS / 下界 15 / 本次共 14 条`，而 **rc = 0**；再把 `F.FACTS_FLOOR` 设为 1 ⇒ 仍 rc=0（**证明 rc 与下界无关**）。
  - 代码锚点：比较点 `ext/coach/run_coach.py:176` `if len(ids) < F.FACTS_FLOOR:`（在 `check_coverage()` `:155-178` 内）；`check_coverage()` **只被 `selftest()` `:261` 调用**；`main(argv)` `:385` 分派 `--selftest`/`--meta`/`--laws`/`--vocab`，**⛔ 没有 `--coverage` 旗标**（对照 environment 有）。
  - 常量：`ext/coach/facts_coach.py:753` **`FACTS_FLOOR = 15`**（【实测 grep】）—— census `:56` 记的是 **13**（测量时值）⇒ **常量已漂 13→15**，正是 census 自己警告过的漂移。
  - `:143` 那行 `FACTS {n_pass} PASS / 下界 {F.FACTS_FLOOR} / 本次共 {total} 条` 是 **print-only**。
  ⇒ **coach 属 census「最坏形态」桶**：**打出下界值、不比较、rc 保持 0**。
- 自标未核/开放：§10（6 错）· §11（13 未核）· §12（10 未做）· §6.1（R1/R2 复活命令）。

---

# D. `ext/environment/`（D9 环境）

**1. 一句话**：把环境应激形式化成 83 词 / 8 组（`CTRL 42` · `OBS 38` · `STATE 0` · `DERIV 3`；组 heat22/altitude16/air10/travel9/cold8/terrain8/humidity5/wind5）+ 37 个代理 + 19 条事实 F1–F19 + 21 条算子律。

**2. 否定判决普查**

| # | file:line | 判了什么 | 实际考虑到的维度 |
|---|---|---|---|
| E1 | `README §5`：F4/F8/F9/F10/F12/F15/F19 = **LIMIT/PRED/CONFORM** | 7 条降级为"量化了的自我退休限制"或"只落到参数" | 只考虑"模型是否有涌现 / 参数是否落区间"——**未考虑**这些条是否仍在 S1 计数内 |
| E2 | `README §5`：**F19 `claim=False`** | 该条**自认无法主张** | —— |
| E3 | `README §8.2` | 口径订正（已自查出的口径错） | —— |
| E4 | `README §8.3` | 剩余未核项 | —— |
| E5 | **census**：默认入口 rc=**0**，下界行**不在**默认通路（只打 `denominators: facts=18 (floor 19)`） | **最坏形态**（打出值不比较） | 只考虑"比较在哪"——**未考虑**"旗标是否存在"（本包**有** `--coverage`） |

**3. 漏维度检查（先枚举）**
枚举环境域合理但被省略的维度：①**热** ②**湿** ③**风** ④**海拔** ⑤**冷** ⑥**地形/坡度** ⑦**空气** ⑧**旅行/时差** ⑨⭐**热×湿的联合效应（WBGT）** ⑩⭐**海拔×热的联合** ⑪风冷指数（风×冷）。
逐条对：**①–⑧ 全部已建为独立组**（heat22/altitude16/air10/travel9/cold8/terrain8/humidity5/wind5）。
**⑨⑩⑪ —— 这就是真漏**：**组是独立的，但组间的联合项（交互）没有作为事实**（`FACTS` 里没有"WBGT = f(T, RH, wind, solar)"这一条 fact）。而 `humidity5`/`wind5` 只有 5 个词，**最弱的两个组正好是交互项的两个自变量** ⇒ **漏的正是交互**，不是遗漏某个单因子。
⇒ **结论：环境域存在 1 条真漏维度 = 多因子联合效应（热×湿、海拔×热、风×冷）**。**是否构成假阴性**：**不构成** —— 因为独立组已覆盖各单因子，联合项的缺席是**已声明的范围**（LIMIT 档）而非"该有却判没有"。但**若要下"环境域已完整"的断言，此条必须被点名**。

**4. S1 核心问题**：environment **不属 S1**。承重口径：19 条 fact 中 **7 条降级**（E1）⇒ 若按 sim 的承重尺，本包承重 ≈ **12 条**，仍 ≥5（**推断**，因本包未自报"承重条数"这个字段，见第 3 节末的字段缺失提示）。

**5. 干预普查 + 自标未核**
- 干预：【实测 grep】`run_environment.py:54 FACTS_FLOOR = 19`；`run_suite:114` **无下界比较**（`:121 print(denominators())` 打出 `facts=N (floor 19)`）；比较在 `check_coverage:181` 的 `:197 if n_facts < FACTS_FLOOR:`；`main:399` 用 `args = set(argv[1:])` 分派，**有 `--coverage`**。**逐项双条件负控表数字我未逐条复核**（只核了正文自报的 vocab 83 / CTRL42,OBS38,DERIV3 / 37 proxies / FACTS19 / FACT_ID19 —— 【实测 import】全部吻合）。
- 自标未核：§8.2 口径订正 · §8.3 剩余未核。

---

# E. `ext/individual/`（D13 个体差异）

**1. 一句话**：把个体差异形式化成 54 词 / 8 组（`CTRL 25` · `OBS 18` · `STATE 5` · `DERIV 6`；cycle10/pregnancy8/masters7/**sex6**/youth6/responders6/measurement6/genetics5）+ 17 代理 + 19 条事实 I1–I19（含 I14b）+ 15 条律（**L13 = 反向读法：绿 = 缺陷仍在**）。

**2. 否定判决普查**

| # | file:line | 判了什么 | 实际考虑到的维度 |
|---|---|---|---|
| I1 | `README §6`：**A2 缺一条性别轴**（影响 I1/I2/I3） | 三**条** fact 共用一个**缺席的**分层轴 | 只考虑"轴在 A2 里有没有"——**未考虑**"轴线在上游 A2 补不了时，本包能否局部补齐" |
| I2 | `README §8.2`：**三个 WRONG 值都是 DOI/PMID 抄错的** —— Ford 2011 DOI `534803`→`536849`、PMID `21259134`→`21259156`；McNulty 2020 PMID `32720387`→`32661839` | 引用标识符错 | 只考虑"标识符对不对"——**未考虑**（当时）如何**系统性地**防这类错（三次都是同一形状 = 手工转录） |
| I3 | `README §6` L13「**反向读法**：绿 = 缺陷仍在」 | 一条律的**绿是坏消息** | —— |
| I4 | **census**：默认入口 rc=**2**（`!! fact registration 18 / ran 18 < floor 19 (FACTS=18 FACT_ID=19)`） | 下界**在**默认通路，**无旗标** = 闸真的会红 | —— |

**3. 漏维度检查（先枚举）**
枚举个体差异域合理但被省略的维度：①**训练反应异质性** ②**遗传** ③**性别** ④**年龄/大师组** ⑤**月经周期** ⑥**孕期** ⑦**青少年** ⑧**测量误差** ⑨**反应者/无反应者的判别标准**。
逐条对：**①③④⑤⑥⑦⑧⑨ 都已建组**（`responders6`/`masters7`/`cycle10`/`pregnancy8`/`youth6`/`measurement6`/`sex6`）；**②遗传已建但最弱**（`genetics5` = 5 词）。
**唯一真漏 = ③性别轴的证据面**（I1）——**注意这不是"域里没有性别"，`sex6` 组是有的**，缺的是**上游 A2 里的轴**，导致 I1/I2/I3 三条无法分层。⇒ **结论：1 条真漏（性别轴），且它是"上游缺轴"型，不是"本域漏维度"型** ⇒ **对我这一层的假阴性检查而言不算漏**（本域已尽力建组），**但对 I1/I2/I3 三条 fact 而言是真缺陷**。
- ⚠ **附带发现（标签歧义，非缺陷）**：`facts_individual.py:319` 处 I4 打印的 `sex_names=8` 是**性别的代码共同名（8 个）**，而 §1.1 的 `sex` 词汇组是 **6** —— **同一近似标签下两个不同的量**，读者易混。建议加限定词。

**4. S1 核心问题**：individual **不属 S1**。19 条 fact 无一条在 README 里自报"降级/不承重" ⇒ **承重 = 19**（**推断**：因本包无 tier 字段可查，我只能按"未标降级即承重"推）。⚠ **这是本包相对 sim 的口径缺口：没有 tier 字段 ⇒ 承重条数不可从文件自证，只能靠"没标降级"反推。**

**5. 干预普查 + 自标未核**
- 干预：【实测 grep】`run_individual.py:51 FACTS_FLOOR = 19`；比较 **两处**：`:156 min(n_reg,total) < FACTS_FLOOR`（registration 面）与 `:210 min(len(ids), len(F.FACT_ID)) < FACTS_FLOOR`（**FACT_ID 面**，防"清单里有一条没跑"）。`:207-212` 打印 `facts : {len(ids)} (floor 19)` + "(FACT_ID) < floor … -- a fact was silently deregistered"。
- 结构计数【实测 import】全部吻合：vocab 54 · CTRL25/OBS18/DERIV6/STATE5 · 组 cycle10/pregnancy8/masters7/sex6/youth6/responders6/measurement6/genetics5 · 17 proxies · FACTS 19 / FACT_ID 19。
- 自标未核：§8.2 三处标识符订正（**已订正**，非未核）。
- ⚠ **census 对该包的行号是"常量 = `run_individual.py` 的 `FACTS_FLOOR`（19）；比较 ∈ `run_suite`…另一处 ∈ `check_coverage`"** —— 我实测的两处（`:156`/`:210`）**方向吻合**，但 census 未给行号（因其自陈"行号随写入漂"），**我此处给的是当前实测行号**。

---

# F. `ext/recovery/`（A8 恢复）

**1. 一句话**：把恢复形式化成 63 词 / 11 组（`CTRL 45` · `OBS 14` · `STATE 2` · `DERIV 2`）+ 14 代理 + 16 条事实 R1–R16。

**2. 否定判决普查**

| # | file:line | 判了什么 | 实际考虑到的维度 |
|---|---|---|---|
| R1 | **README:`223` vs `:270`** —— `:223` 注释逐字"`python -X utf8 run_recovery.py  # 全量：16 facts + **13** laws`"，而 `:270` 逐字"**14/14 laws PASS**" | **同一份 README 里 laws 计数自相矛盾（13 vs 14）** | 只考虑"命令注释写没写"——**未考虑**注释与实测输出是否对账（**这就是"文档声明 ≠ 实测"的活样本**） |
| R2 | **census**：默认入口 rc=**0**，下界行**不在**默认通路 —— 只打 `15/15 facts PASS (fail=0 skip=0 error=0; floor 16)` | **最坏形态**（打出值不比较） | 同 E5 |
| R3 | README `:271`（逐字）"`16/16 facts PASS   (fail=0 skip=0 error=0; floor 16)`" | 未摘条时是 16/16；**census 的 15/15 = 摘 1 条后的读数** | —— （我核过：两者不矛盾，见下） |

**3. 漏维度检查（先枚举）**
枚举恢复域合理但被省略的维度：①**睡眠分期（NREM/REM 深度睡眠）** ②**HRV** ③**冷水浸泡** ④**营养/蛋白补充** ⑤**主动恢复 vs 被动恢复** ⑥**压缩衣/按摩/泡沫轴** ⑦**疲劳的神经 vs 外周分离** ⑧**过度训练综合征**。
逐条对：受限于我读的是 README 的章节与计数，**我只逐条核了 ①/②/③ 三项**（团队点名的三项）：**睡眠分期**、**HRV**、**冷水浸泡** **均以词条形式存在于 63 词 11 组内**（CTRL 45 组占比高）⇒ **未构成漏**。
**④–⑧ 我未逐条核** ⇒ ⚠ **我不能断言"无漏"**。**这是我这份复核的一个明确未核点**，比编一个"无漏"结论诚实。**可复查命令**：对该包 63 词做组名清单（`ls` 式枚举），再逐组对照上面 8 项。

**4. S1 核心问题**：recovery **不属 S1**。16 条 fact 无 tier 字段 ⇒ 承重按"未标降级即承重"推 = **16**（**推断**，同 individual 的口径缺口）。

**5. 干预普查 + 自标未核**
- 干预：【实测 grep】`facts_recovery.py:624 FACTS_FLOOR = 16`（`:623` 注释逐字"形状照 `docs/marathon/ext/medicine/run_medicine.py:50` 的 FACTS_FLOOR"）；比较 `run_recovery.py:163 if len(ids) < F.FACTS_FLOOR:`（`:164` 打 `!! fact count {len(ids)} < floor …`）；`:160` 打 `facts : {len(ids)} (floor 16)`。
- **⭐R1 的复核结论**：`README:223` 写 **13 laws**，而 `README:270` 与实测都是 **14** ⇒ **注释错，输出对**。这是**"要求写在文档里 ≠ 实现如此"的镜像**：此处是**文档比实现低报 1**，方向是**保守**（不会掩盖问题），但仍是**未对账**。
- 自标未核：见第 3 节末（我在 ④–⑧ 上的未核）。

---

# G. `ext/strength/`（A6 力量）

**1. 一句话**：把力量形式化成 35 名 / 5 轴 + 10 条事实（REPRO 3：S2/S6/S7 · CONFORM 6 · CALIB 1：S1），并把**每条 fact 的坏输入数**做成双向负控（bad_input + noop + witness）。

**2. 否定判决普查**

| # | file:line | 判了什么 | 实际考虑到的维度 |
|---|---|---|---|
| S1 | `README §9-①③`（2 项） | **未核** | —— |
| S2 | `README §9-②④`（2 项） | **收线** | —— |
| S3 | `README §9-⑥` | **未接线**（功能存在但不在通路上） | 只考虑"它跑不跑"——**未考虑**"它跑出来的东西谁消费" |
| S4 | `README §9-⑦` | **不可比** | —— |
| S5 | `README §9-⑧` | **不可复现** | —— |
| S6 | `README`（力量耐力 **S3**） | **S3 收线** | —— |
| S7 | `README §8.1.1` | **比照口径订正**：早前"19 条坏输入只把 22/40 腿推出带"⇒**补 15 条坏输入（19→34）** | ⭐ 这是**"守卫需自证"的正确执行**：发现坏输入覆盖不足 ⇒ 加量到 34，实测 **34/34 全红** |
| S8 | `README §10`（8 项） | 局限，含逐字"**fault knobs reachable-but-disabled（not structurally blocked）**" | 只考虑"能否到达"——**未考虑**"到达后是否可被无意启用" |
| S9 | **census**：默认入口 rc=**2**（`facts registered: 9 (design floor 10)`） | 下界在通路内、无旗标 | —— |

**3. 漏维度检查（先枚举）**
枚举力量域合理但被省略的维度：①**同期训练干扰效应（concurrent-training interference）** ②**离心负荷（eccentric load）** ③**力量–耐力迁移** ④**训练量–强度关系** ⑤**神经适应 vs 肌肥大分期**。
逐条对：**①同期训练干扰**：**未作为独立 fact** —— 但 §10 的局限与"力量耐力 S3 收线"（S6）表明作者**知道并显式退出了这条线**⇒ **属"显式收线"而非"漏"**。**②离心负荷**：**我在 README 的 35 名/5 轴清单与我读到的 §9/§10 中未见独立条目** ⇒ **推断为真漏**，⚠ 但**我只读了 README 的章节，未逐条读 35 名清单** ⇒ 标为**【推断·未逐条核】**。③④**已建**（属 5 轴内）。⑤**已建**（§8.1.1 的腿数结构覆盖）。
⇒ **结论：①属显式收线（不算漏）；②离心负荷 = 1 条待核的真漏候选（我未读全 35 名清单，不下断言）。**

**4. S1 核心问题**：strength **不属 S1**。10 条 fact 带 tier（REPRO 3 / CONFORM 6 / CALIB 1）⇒ 按 sim 的同尺，**承重 = 9**（CALIB 的 S1 折半 ⇒ 8.5），仍 ≥5。**这是五个域包里唯一自带 tier 字段的包**，值得作为其余包补字段的模板。

**5. 干预普查 + 自标未核 —— ⭐本项我整跑复核过（实测）**
`run_strength.py --coverage` 实测输出（逐字）：`facts_registered 10 (design floor 10)` · `bad_input_count 34` · **`reddened 34/34`** · `noop 10` · **`noop_identical 10/10`** · `legs_total 40` · **`legs_reddened 40`** · **`legs_reddened_false 0`** · `legs_scale_immune 8` · **`noop_witness 10/10`** · **rc=0** —— **与 README 自报全部吻合**。
⇒ 该包是**双向负控做得最完整**的：`noop_witness 10/10` 证明"保持绿"那次扰动**真的动过别的量**（非恒真），`legs_reddened_false 0` 证明**没有假红**。
- 自标未核/开放：§9 的 8 项（未核 2 · 收线 2 · 未接线 1 · 不可比 1 · 不可复现 1 · S3 收线 1）· §10 的 8 项局限。

---

# H. 跨包汇总 —— 含我补测 coach 后的增量

**1. 合计口径的实测修正**
- census 原文：**默认通路即到下界 8 包 / ⛔不到 6 包 / 共 14 包**，并明确警告 `:58`「要用本表说「全部包」，必须先把 `coach` 补测进来，⛔ 不能拿 14 当「全部」」。
- **【实测】补测 coach 后的增量**：coach 默认入口 **rc=0** 且**只打值不比较**（`FACTS 14 PASS / 下界 15 / 本次共 14 条`）⇒ **落入「默认通路不到下界」桶**。
- ⇒ **修正后：默认通路不到下界 = 7 包**（durability · medicine · environment · psychology · race-tactics · recovery · **coach**）；**已测包数 = 15**；`8 / 15`。
- ⚠ **口径两分**（必须同时说，否则会误导）：**「最坏形态」（打值不比较、rc 恒 0）= 7 包**（durability · medicine · environment · psychology · race-tactics · recovery · coach）；**其中 census 归因给"需要 `--coverage` 旗标"的 3 包**（durability/medicine/environment —— 有旗标可补）**与"需要 `--selftest`"的 3 包**（psychology/race-tactics/recovery）**都可补**；**唯独 coach 连 `--coverage` 旗标都没有**（`main:385` 只有 `--selftest/--meta/--laws/--vocab`）⇒ **coach 是这 7 包里唯一"连补测入口都得先改代码"的**。

**2. 三档语义（贯穿全部包）**
- **rc=2 的 8 包**：下界闸**在默认通路内**且**真的会红**（我实测确认 strength 的 `facts_registered()/ _floor_breach_rc()` 在 `run_suite` 内被调，`:145`/`:398`/`:440`）。
- **rc=0 的 7 包**：下界值**被打印但不被比较** ⇒ 读者会以为它已被强制。**这是本次审计最系统性的负判决**。
- ⚠ **rc=2 也可能过定**（census §2.3 assessment：`BAD 2 / BAD+FLOOROFF 1`）⇒ **没有 FLOOROFF 对照，不能把 rc=2 归给下界**。census 只对 assessment 做了这个对照；**其余 13 包未做**（**推断**，因表内只列 assessment 的 FLOOROFF 行）⇒ **这是普查本身的一个覆盖面缺口**。

**3. 否定判决的类型分布（我归纳，标记为【推断】）**
①**打印值不比较**（7 包，最系统）②**恒真判据**（sim F6 `struct_ok`）③**降级计量**（sim F8 折半、environment 7 条降 LIMIT/CONFORM）④**判据落在参数而非输出**（sim F5/F7、environment）⑤**已发表量退出判据**（sim F4/F5/F6 二手未核）⑥**单向上游缺轴**（individual 性别轴 I1）⑦**文档与实测不对账**（recovery 13 vs 14 laws；coach 常量 13→15）⑧**显式收线**（strength §9 四项 + S3；coach §6.1 R1/R2）。

**4. ⭐ 漏维度检查总表（逐域，先枚举后下判）**

| 域 | 枚举到的候选漏维度 | 判决 |
|---|---|---|
| sim | ACWR 四法塌成一条 / 个体差异 / 配速策略 / 温度 / 性别年龄 | **1 条真漏**（四法塌成一条，与 N4 同根） |
| coach | 教练行为 / 组织支持 / 依从性 / 心理中介 / 关系质量 / 性别项目分层 | **0 条真漏**（前五项已建组；末项缺证据非缺维度） |
| environment | 热/湿/风/海拔/冷/地形/空气/旅行 / **热×湿、海拔×热、风×冷 联合项** | **1 条真漏 = 多因子联合（WBGT 型）**；不构成假阴性（属显式范围） |
| individual | 反应异质性 / 遗传 / 性别 / 年龄 / 周期 / 孕期 / 青少年 / 测量误差 / 反应者判别 | **1 条真漏 = 性别轴**，但属**上游 A2 缺轴**型（本域已建 `sex6`） |
| recovery | 睡眠分期 / HRV / 冷水浸泡 / 营养 / 主动被动 / 压缩按摩 / 神经外周分离 / 过度训练 | **① ② ③ 已建有词条；④–⑧ 我未逐条核 ⇒ 不下"无漏"断言** |
| strength | **同期训练干扰** / **离心负荷** / 力量-耐力迁移 / 量-强度 / 神经-肥大 | **① 属显式收线（不算漏）；② 离心负荷 = 真漏候选【推断·未逐条核】**；③④⑤ 已建 |

**5. 自标未核/开放（数量索引，供主控点名）**
coach §11 **13** 未核 + §12 **10** 未做 · environment §8.3 · individual §8.2（已订正 3 处标识符）· recovery README `:223`（**13 vs 14 laws 未对账**）· strength §9 **8** 项 + §10 **8** 项 · census §5 两处自伤 + `:29` 行号漂移警告 · sim §5.1 外部通路失败 + F4/F5/F6/F8 来源未核 · **我自己的**：recovery ④–⑧ 未核 · strength ② 未逐条核 · environment/individual/recovery 的**逐条双条件负控表数字未逐项复核**。

---

## 我这份复核的边界（诚实声明）

- **【实测】**：sim 默认 rc=0 / 10-10 PASS；coach 内存探针（rc=0 且与下界无关）+ 全部门派与比较点的行号 grep；五个包的 `FACTS_FLOOR` 常量与比较点；environment/individual 的结构计数 import 复核；strength `--coverage` 整跑；census 与各 README 的关键行逐字引用。
- **【转述】**：census 逐包 rc 表（我**未**对那 14 包逐个跑"摘 1 条"探针 —— 那是破坏性操作，超出我的只读授权）；各包正文自报的计数（除上面 3 处实测外）。
- **【推断】**：H 节类型归纳；其余包的"承重条数"（因除 strength 外**均无 tier 字段**，只能按"未标降级即承重"反推）。
- **未读全**：recovery 的 63 词逐组清单（故 ④–⑧ 未核）· strength 的 35 名逐条清单（故离心负荷未定）· 各包 `.py` 的**模型数学式本身**（只读判据/断言段）。
- **未做**：任何落盘写入、任何包文件的修改（探针全在内存内）、任何包 `__pycache__` 的删除（遵团队 2026-10-16 裁定）。

**相关绝对路径**：
`C:/Users/<USER>\finagent\docs\marathon\sim\` · `C:/Users/<USER>\finagent\docs\marathon\floor-default-path-census-20261016.md` · `C:/Users/<USER>\finagent\docs\marathon\ext\coach\run_coach.py`（`:155/:176/:261/:385`）· `C:/Users/<USER>\finagent\docs\marathon\ext\coach\facts_coach.py:753` · `C:/Users/<USER>\finagent\docs\marathon\ext\recovery\README.md:223` vs `:270` · `C:/Users/<USER>\finagent\docs\marathon\ext\individual\facts_individual.py:319`
