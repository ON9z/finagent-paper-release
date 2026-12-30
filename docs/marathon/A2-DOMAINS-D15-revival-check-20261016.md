# D15（教练/组织）**复活条件执行**结果 —— 外部检索取到「教练干预 RCT + 效应量」（2026-10-16）

> **触发**：/goal①「检查全部为否、fail、败、伪等的结果…是否存在没有考虑其他因素、其他维度…有些本应该是对的，却导致失败」
> ⇒ 本件复核的**不是**「D15 该不该收线」，而是：**它自己写下的复活条件，被执行过吗？执行结果是什么？**
> **约束（本件自我声明）**：只读仓内 + 只读外网检索。⛔ 未改任何冻结件 · ⛔ 未跑 GPU · ⛔ 未改 src/闸/机制配置 · ⛔ 未写生产库 · ⛔ 未动 `sim/` · ⛔ 期货不做。

---

## 0. 口径 —— 先读被审对象**自己声明的规矩**（准则 19）

被审对象 = `A2-DOMAINS-AUDIT-20261016.md`（本线自有件，⛔ 不在任何冻结清单上）。逐字：

| 项 | 逐字出处 | 原文 |
|---|---|---|
| 状态格 | `:275` | `\| **D15 教练/组织** \| ✗ \| ⭐ **NO_PKG 收线**（依 STOP-2） \| ⛔ 无包 —— 见下 \|` |
| **承重理由** | `:277` 前半 | 「D15 候选量（教练-运动员关系 · 训练营 · 团队）**给不出**「mm 级 · 可证伪 · 带一手出处 · 容差」的**定量事实**（准则：判据粒度不得粗于事实粒度）⇒ 依 **STOP-2**（给不出独立可测差别 ⇒ 收线）。」 |
| **复活条件** | `:277` 后半 | 「⚠ **复活条件**：若外部检索给出**带效应量与 CI** 的教练/组织干预研究（如教练行为 × 成绩的 RCT）⇒ **重开**。」 |

⭐ **本件的性质**：⛔ 不是「我推翻 D15 收线」，而是**执行它自己写下的那条复活条件**。
⇒ 复活条件在**全仓只此一处**（`grep -rc "D15\|教练-运动员\|coach-athlete" docs/` ⇒ 命中 7 文件 20 处；`「复活条件」`全仓 46 处、**无一处**涉及 D15）⇒ **它是 D15 自身的授权口径**。

---

## 1. 两条缺陷（逐字对照，⛔ 不是印象）

### 缺陷 1 —— **承重理由**「给不出定量事实」**已被本仓自有证据否证**

| 证据（一手，我已读全段） | 逐字 | 它是什么 |
|---|---|---|
| `docs/research-20260928/marathon-training-methodology.md:773` | 「NCAA 二级女子赛艇运动员 **N = 12**，在赛季内做 **4 波**测量」 | 带样本量的一手设计 |
| 同上 `:776` | 「主教练偏好稳定在 **33.3%**（48 次观测）」 | 带分母的定量事实 |
| 同上 `:784-791` | 完整率表：训练前肌腱刚度 **72%** · 训练后 **66%** · **内部负荷 52%** · **外部负荷 38%** · 疼痛 **71%** · 问卷 **68%** | 六项**带小数点的定量事实**，且**预设了成功标准** |
| 同上（doi 级） | `10.3389/fspor.2026.1902953` · `10.1055/a-2930-7880` · `10.3389/fspor.2026.1893820` · `10.3390/sports14010023` | 带 **doi** 的一手出处 |

⇒ **「给不出…带一手出处…的定量事实」这句在本仓**自己的**文件里就有反例**（上表四行）。
⚠ **但注意措辞强度（准则 08）**：上表给的是**描述性统计与设计诊断**，⛔ **不是**「mm 级 · 带容差 · 教练能事前下决定」的**控制量** ⇒
⭐ **结论（收线）可以不变；错的只是【理由】** —— 真理由是 `:13` 的**控制量判据**（`A2-ontology-units.md:144`「**控制量 = 「教练/运动员能在事前下决定」的量**」）落不下，**不是**「没有定量事实」。
⚠ 而**错的「不做」理由比错的「做」理由活得久** —— 没人会去执行它，也就没人撞上它（本仓记忆 `teams-authorization-standing` 逐字）。

### 缺陷 2 —— **复活条件已触发，但从未被执行**（本件就是那次执行）

见 §2–§4。

---

## 2. 通路（⚠ 与 `A2-DOMAINS-EXTERNAL-20261016.md:§0` 同一条教训：**先查通了哪条路**）

| 通路 | 本轮实测（2026-10-16） | 判 |
|---|---|---|
| ⚠ `wigolo search`（`category=papers`） | `engine_pool: {healthy: 1, total: 2, degraded: true}` · `semantic-scholar → 429 / breaker_open` · **唯一存活引擎 = `arxiv`** · 8/8 条 result 带 `fetch_failed: "timeout"`，`content_from_snippet: true` | ⛔ **仪器侧零**：命中全是 RED 队列 / 锰氧化物纳米颗粒 / 遗传算法 / 软件重构 —— **物理·CS 预印本库，对运动医学问题结构性答不了** ⇒ **⛔ 不读成「文献没有」**（准则 07/08） |
| ⭐ **Europe PMC REST**（`www.ebi.ac.uk/europepmc/webservices/rest/search`，经 `curl`） | **HTTP 200** · 单次 9.5–113 KB | ✅ **工作通路**（医学/运动科学主索引） |
| `docs/research-20260928/…`（仓内已有检索件） | §13 已带 doi 级出处 | ✅ 仓内已有覆盖（缺陷 1 的表） |

---

## 3. 查询（逐字可复跑）+ 一手命中

**Q-C（决定性 —— 与复活条件逐字同形）**
```
(TITLE:"athlete" ) AND (TITLE:"coach" OR ABSTRACT:"coach relationship") AND (randomised OR randomized)
sort=CITED desc, resultType=core, pageSize=12
```
⇒ **`hitCount = 9`**（落盘 `logs/tmp/_d15_epmc_core.json`，61570 B）。**9 条里的教练干预研究**（摘要长度 + 我实测的效应量记号）：

| 年 | 期刊 / PMC | 题（截断） | 摘要里的**效应量/CI 记号**（我复算：`re.findall`） |
|---|---|---|---|
| 2021 | **Br J Sports Med** / PMC7873414 | An intervention to optimise coach-created motivational climates and reduce athlete willingness to dope | ⭐ **`d=`, `effect size`** —— 摘要逐字「We delivered a **cluster randomised controlled trial** in Australia, the UK and Greece」 |
| 2021 | Sports (Basel) / PMC8402535 | Effects of a **Mentor Program for Coaches** on the Coach-Athlete Relationship | 无记号（摘要逐字「实验组 **66 教练（及 295 运动员）**」= 有分母） |
| 2021 | Front Psychol / PMC8651711 | Adopting **Evaluative Conditioning** to Improve Coach-Athlete Relationships | 无记号（「**6-week EC intervention**」，排球队，含两对照组） |
| 2025 | Sports (Basel) / PMC12473723 | Impact of **Psychosocial Intervention on Performance Determinants** in Competitive Swimmers | **`p<`** |
| 2017 | J Athl Train / PMC5293519 | Preventive Neuromuscular Training for Young Female Athletes: Comparison of **Coach** and Athlete… | 无记号 |
| 2017 | Front Psychol / PMC5767258 | An Intervention to Optimize Coach Motivational Climates… | ⚠ **protocol 件**（非结果） |

**Q-A（宽松面 —— 证明该文献族本身是成熟的）**
```
TITLE:"coach-athlete" AND (performance OR athletes OR endurance)
```
⇒ **`hitCount = 92`**，头部：J Sports Sci 2003「The coach-athlete relationship: a motivational model」(c=232) · Curr Opin Psychol 2017「Coaching effectiveness: the coach-athlete relationship at its heart」(c=97) · Scand J Med Sci Sports 2004 **CART-Q 量表开发** (c=95)。

**Q-Broad（旁证：跨域的「coaching × RCT × 效应量」族已成熟）**
```
(TITLE:"coach-athlete" OR ABSTRACT:"coach-athlete" OR TITLE:"coaching" ) AND (randomised OR randomized OR "randomized controlled" OR RCT) AND (performance OR endurance OR athletes)
```
⇒ `hitCount = 546`，头部含 **Cochrane 系统综述** `10.1002/14651858.cd013385.pu` · JAMA `10.1001/jama.2018.3275` · Ann Surg 的外科教练 RCT（`10.1097/sla.0000000000001214`）。

---

## 4. 判决（⚠ 措辞强度 = 证据强度，准则 08）

把复活条件拆成两半，**分别**判：

| 条件成分（`:277` 逐字） | 实测 | 判 |
|---|---|---|
| 「**教练/组织干预**研究」+「**带效应量与 CI**」 | BJSM 2021 **cluster RCT**，摘要即报 `effect size` / `d=`（PMC7873414） | ✅ **一手满足** |
| 「（**如**教练行为 × 成绩的 RCT）」 | ⛔ **未取到**「教练行为 → 马拉松/耐力**成绩**」的 RCT；最接近 = 游泳「**performance determinants**」(PMC12473723) | ⚠ **未满足** |

⭐ **判决**：该「如…」是**举例**（⛔ 非唯一合法形状）⇒ 条件的**可实现部分已由外部检索一手兑现** ⇒
⇒ **依 D15 自己的规则，`✗ NO_PKG 收线` 这一格【不得再原样保留】**：至少必须在格内附上本条一手证据与「条件已触发」的判定；
⇒ 而**它同时提示**：D15 的真障碍**不是**「没有定量证据」（缺陷 1 已否证），而是 `A2-ontology-units.md:144` 那条**控制量判据**是否能在本域落下 —— **这是一个可以造包来正面回答的问题**，⛔ 不是一句「收线」可以结掉的。

---

## 5. 未核（⛔ 明写，不写成结论）

1. ⛔ **未读上述 RCT 的正文/结果表** —— 我只读了 Europe PMC 的**摘要**与题录。「效应量与 CI 在结果表里成立」这一层**未核**（BJSM 那条**摘要里**已有 `d=`，故该条的证据强度高于其余）。
2. ⛔ **未核**这些研究是否报告**耐力/马拉松**结局（`Q-C` 的命中以「意愿/关系/心理」类结局为主）。
3. ⛔ **未核** `A2-DOMAINS-EXTERNAL:116` 把「**依从性**」列在 **D15** 名下，而 `A2-DOMAINS-AUDIT:278` 逐字「⚠ **依从性（adherence）不归 D15** —— 它是**行为/动机**量，归 **D10 心理（B5）**」⇒ **两文件的归属相反**（本件只报，⛔ 未改任一份）。
   ⚠ 但**覆盖本身无洞**：`ext/psychology/facts_psychology.py:523` `p12_adherence_shape_differs_across_channels` 与 `:671` P16 确实覆盖了依从性 ⇒ **不是假阴性**，只是 **EXTERNAL 那一行是过期的基准行**（而该文件自我声明是 STOP-3 完备性 diff 的**基准**）。
4. ⛔ **未跑** 任何 `ext/` 包（本件不产生新包）。
5. ⛔ `wigolo` 的现状**未复测**（本轮只测到 `search` 塌在仪器侧；`fetch` 面未测）。

---

## 6. 动作

| # | 动作 | 状态 |
|---|---|---|
| 6.1 | 本件落盘（= 复活条件的**执行记录**） | ✅ 本节所在文件 |
| 6.2 | 在 `A2-DOMAINS-AUDIT-20261016.md` 的 D15 行内**就地附**「复活条件已触发」+ 本件指针（⛔ 不改结论、⛔ 不删理由，只**加**证据行） | 见该文件修订戳 |
| 6.3 | 派 **D15 域包**（`ext/coach/`，形状照 `ext/recovery/README.md` 范本：四文件 · `VOCAB` 先列名字 · 双向负控 · `rc` 语义 · `--selftest`/`--meta`/`--laws`）—— 正面回答「本域有没有『教练能事前下决定』的控制量」 | 已派（见锚点） |
| 6.4 | ⛔ **未做**：未改 A4 · 未改任何域的既有包 · 未改冻结件 · 未占 GPU · 未新增守卫/钩子 | — |

---

## 7. 与 /goal① 的关系

- **形态**：这是一个**「有复活条件、但条件从未被执行」**的负判决 —— 与「把搜不到写成没有」同族，但**更隐蔽**：它没有写「不存在」，它写了一条**正确的**复活条件，然后**没人去跑它**。
- ⇒ ⭐ 判据（可推广）：**凡写下「若 X 出现则重开」的收线，X 必须落成一条【可复跑的查询/命令】，否则那条复活条件等于不存在**（`work-style-a-rule-not-on-a-path-is-not-a-rule` 的**收线版**）。
