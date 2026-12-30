# land-B —— 「LLM + 因子 5 层」设计线 落地审计

- 审计日：2026-10-05 ｜ 只读（⛔ 未改任何文件、⛔ 未写库、⛔ 未打印任何凭据值）
- 仓 HEAD：`96535e0d`（`git log --oneline -1`）
- 解释器：`C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe`（裸 `python`=3.14 无 pandas）
- 判据口径（铁律 2）：**文档只算「它声明了什么」；「落地没有」一律在代码/数据里量**。每条「已落/未落」都带①当时跑的命令②真实输出片段。
- 「查不到」一律写成「查不到 + 卡在哪条通路」，⛔ 不写成「不存在」。

---

## Q1 —— 五层分别是什么（逐字 + 出处）

主设计文档 `docs/design-llm-factor-5layer-20260923.md` 的**§五 = v15 定稿**（§一~§四是演进史，已被 §五取代）。**当前有效的五层表在 `:287-291`**（另一处 `:157-161` 是 §五 的更早排版，措辞一致）：

| 层 | 逐字（`:287-291`） | 定位 |
|---|---|---|
| ① 语法 | 「AST + FSA（**动态阈值：先量现存骨架分布**）」 | 门禁（研究准入）|
| ② 语义 | 「Alpha-R1 top-k 排序」 | **仅优先级，不淘汰** |
| ③ 统计 | 「相关/互信息聚类 + 正交残差 IC」 | 门禁（研究准入）|
| ④ 组合 | 「**可成交量折算后**边际夏普 + 最差折」 | 门禁（研究准入）|
| ⑤ 逻辑代理 | 「方向符号 + 条件 IC + 跨市场一致」 | 分层；**单调性仅警告** |

表外还有两条**贯穿层**（同一权威表 `:162-163`）：
- 🕐 **时间门禁**：「post-cutoff 前向影子，**三值判决**，**单位 = 观测数**」= ⭐ **唯一生产准入**。
- 🔬 **统计校正**：「Purged K-Fold + DSR + BH-FDR」= **辅助防过拟合**（⚠ **不防泄露**）。

`:256` 逐字补一句定性：「**唯一未证伪生产准入 = 时间门禁；D5 为其执行层【前置过滤器】（非替代）**」。

> 关键结构：**①/② 是「研究准入/优先级」；③④ 是「研究准入」；⑤ 是「分层准入」；「时间门禁」是唯一生产准入。** 措辞差异是本条设计最容易被误读的地方 —— 下面 Q2 逐层核。

**红队结论（`:92` 区）**：v15 的「LLM 出因子表达式」不是新建，是**替换**一条已有且已评审的管线；且被逐字指出「**语义是最弱的腿（7.42pp）**」（`:90`，论文消融 `w/o Factor Semantics` 仍有 40.45%/35.67%）。即：**最"新"的两层（①语法 FSA、②语义）恰是被证据削得最狠的两层**。

---

## Q2 —— 逐层落地状态（✅/🟡/⛔）+ 证据

### 总表

| 层 | 状态 | 落在哪个文件 | 判据 |
|---|---|---|---|
| ① 语法（AST 部分） | 🟡 部分 | `src/agent/factor_generator.py`：`ast_scan_sandbox` / `ast_scan_future` / `validate_contract` | AST 黑名单+未来函数存在且生效（见下） |
| ① 语法（**FSA / 动态阈值**） | ⛔ **无代码** | —— | 全 `src/`+`scripts/` 零命中 |
| ② 语义（Alpha-R1 top-k） | ⛔ **无代码** | —— | 全 `src/`+`scripts/` 零命中 |
| ③ 统计 | ✅ 有代码 | `factor_backtester.py`（相关/DSR/正交残差）、`family_wise.py` | 见下 |
| ④ 组合 | ✅ 有代码 | `factor_backtester.py`（`vs_best_single` 增量闸）、`param_tuner.py`/`constraint_judge.py`（成本/折） | 见下 |
| ⑤ 逻辑代理 | 🟡 半 | `constraint_judge.py`：`_gate5_signflip`（跨环境符号）/ `_gate1_incremental` / `_gate6_mechanism` | 见下 |
| 🕐 时间门禁 | 🟡 **纯模块，零生产消费者** | `src/agent/forward_shadow_gate.py` | 消费者只 tests（见下） |
| 🔬 统计校正 | ✅ 有代码 | `factor_backtester.py`（DSR gate）、`family_wise.py`（Bonferroni k=288） | 见下 |
| 🔧 D5 执行闸 | ⛔ **纯模块，零生产消费者** | `src/simulation/d5_execution_gate.py` | 见下 |

### ① 语法层 —— AST 有，FSA 无

```
$ grep -rniE "alpha-r1|alphar1|frequent.?subtree|频繁子|动态阈值|FSA" src/ scripts/
src/agent/trading_daemon.py:1513:  # (ATR动态阈值 + 账户差异化3%/5% ...)   ← 执行层无关命中
scripts/_evidence_20260924_MASTER.txt:1038..1113: ...（α 引文，是「资料」不是「代码」）
```
⇒ **① 的 FSA（频繁子树/动态阈值）在实现里 0 命中**。唯一命中是 `trading_daemon.py` 的 ATR 阈值（下单，与因子语法无关）与一份**引文**文本。

AST 那半是真的且生效：`factor_generator.py` 有 `ast_scan_future`（未来函数）+ `validate_contract`（输出契约）。实测（见 Q3）`generation_audit.jsonl` 里 `reject_stage` 有 `future_function:1` / `output_contract:1` ⇒ **这两道闸真拦过人**（不是死码）。

### ② 语义层 —— 零代码

同上 grep，`Alpha-R1` 在 `src/`/`scripts/` **零命中**（只在 `_evidence_*.txt` 引文里出现）。⇒ ⛔ **未落地**。红队「最该做且最先被削」的判断与「最没落地」重合。

### ③/④/🔬 —— 有代码

- `factor_backtester.py::_verdict`（`:1109`）把 DSR（去膨胀，`:1155`）、覆盖（`:1158`）、数据契约（`:1164`）、容量（`:1168`）做进单判决。
- 组合增量：`vs_best_single`（`:1146-1148`，仅组合存在时追加）。
- `family_wise.py:187/232` 逐字：「Bonferroni(k=288, 见 `constraint_judge`); 28 因子基础库/param_tuner 的置换 p 尚未入注册表」⇒ **BH/FDR 类家族校正存在**（但自陈 28 因子基础库未入注册表 = 半覆盖）。

### ⑤ 逻辑代理 —— 半

`src/agent/constraint_judge.py` 有 `_gate1_incremental`(439) / `_gate2_aux`(467) / `_gate3_keep`(501, bootstrap CI) / `_gate4_pbo`(538) / `_gate5_signflip`(561, **跨环境符号翻转, fail-closed**) / `_gate6_mechanism`(599)。消费者：`constraint_robustness.py:35`、`factor_env_map.py:185/539`（有真实引用）。
⇒ ⑤ 的「跨市场/跨环境符号一致」有代码；「单调性仅警告」是否符合需另读（未逐字核，见 Q6）。

### 🕐 时间门禁 —— 纯模块，零生产消费者

`src/agent/forward_shadow_gate.py` 自陈 docstring「**纯函数，不接生产路径**」；文件自带「未做」清单（`:164-175`）；消费者实测：

```
$ grep -rln "forward_shadow_gate|d5_execution_gate" src/ scripts/
src/simulation/d5_execution_gate.py
scripts/prereg_due_sentinel.py        ← 逐字检查：:11 只是【docstring 引了那句话】
tests/...（仅测试）
```
⇒ **⛔ 生产消费者 = 0**。设计说它是「唯一生产准入」，而代码里它**没接进任何生产路径**（`接线≠生效`：此处连"接线"都没有）。D5 同理（`d5_execution_gate.py` 纯模块，`sigma_eta` 无默认=未标定，零生产消费者）。

> ⚠ **一句话**：设计里 **①② 是唯一"新"东西 → 恰恰零代码**；**⑤/时间门禁/D5 是"生产准入" → 恰恰没接生产**。已落地的（③④🔬/AST 半）基本都是**旧有机制**。

---

## Q3 —— 到底产出了没有（分母齐）

### 第 0 层（`factor_generator`）

```
$ ls generated_factors/survived/     → (空)
$ ls generated_factors/rejected/ | wc -l   → 11
$ wc -l generated_factors/generation_audit.jsonl   → 11
reject_stage 分布 = {'backtest':8, 'future_function':1, 'output_contract':1, 'sandbox_runtime':1}
generation_state.json: total_attempts=11, pending=0
```
⇒ **分母**：候选 11 → **存活 0**（survived/ 空）→ 11 全 rejected。

### 第 1 层（`factor_researcher`）+ 桥接（`factor_hypotheses`）

```
$ sqlite3 market_data.db "select status,count(*) from factor_hypotheses group by status"
('rejected@gen:backtest', 8) ('rejected@gen:future_function', 1)
('rejected@gen:output_contract', 1) ('rejected@gen:sandbox_runtime', 1)
('rejected@res:A1', 6)
total = 17
```
⇒ **分母**：17 行，**100% rejected**，`survived`/`promoted_to_layer1`/`pending` **各 0**。

### 登记簿（`factor_registry`）

```
$ sqlite3 ... "select state,count(*) from factor_registry group by state"
dead=32, observing=5, untested=11, wired=2 ;  live=0 ;  total=50
```
⇒ **live = 0**。2 个 wired = `dividend_lowvol` / `panic_extreme`（**非 LLM 产出，是既有配置/时机因子**，见 skill `:64` 与 `orphan` 说明）。

### 闭环闭环了吗

`generated_factors/survived/`(空) → `factor_hypotheses`(17 全 rejected) → `factor_registry`(live=0, wired 是旧因子)。
⇒ **合起来：LLM 闭环至今产出「进入实盘/被 WIRED」的因子 = 0**。产出物全是**否决信号**，与 skill `:16` 自陈「当前阶段产出主要是『证伪』」一致。

> ⚠ 顺带（非本条判据，仅记）：`generated_factors/` 根目录躺着 11 个 `.tmp_*.parquet.runner.py` 沙箱临时脚本（Sep 20）—— 已被 `#205` 立项「从不回收」。另有一个 882 MB 的 `df.parquet`。

---

## Q4 —— A1–A5 反作弊闸：声明 vs 实现 vs 生效（含喂靶）

**声明位置**：`.claude/skills/factor-researcher.md:121` 逐字「**抗作弊 A1-A5 (已落地并测试通过)**」。

| 闸 | 声明 | 实现（位置） | 喂靶（实测红） |
|---|---|---|---|
| A1 多闸门判决 | `_verdict()` | `factor_backtester.py:1109` | ✅ 见下 |
| A2 事前理由预注册 | rationale 标签 | `factor_researcher.py:742` | 未喂靶（流程步骤） |
| A3 判决展示 | report 打 ✅/❌ | `factor_researcher.py:676 / :760-764` | 未喂靶（流程步骤） |
| A4 作弊+新颖性筛查 | `_screening()` | `factor_researcher.py:266` | ✅ 见下 |
| A5 研究纪律 prompt | — | `factor_researcher.py:498-501` | 未喂靶（prompt 文本） |

**铁律 3 的「喂已知坏样本」实测**：

A4 `_screening()` 直喂三种已知坏样本：
```
$ python -X utf8 -c "...from src.agent.factor_researcher import _screening..."
duplicate_submit -> REJECT | 与已试 [1] past 完全相同(重复提交)
horizon_cherrypick -> REJECT | 与已试 [2] past 仅持有期不同(h60 vs h20), 疑似翻 horizon 赌运气
dir_flip -> REJECT | 与已试 [3] past 仅方向相反(low vs high), 疑似翻方向救活失败结果
```
⇒ **A4 对着已知坏样本确实变红**（类别级，非形状级）。

A1 `_verdict()` 直喂已知坏样本：
```
$ python -X utf8 -c "...from src.agent.factor_backtester import _verdict..."
EMPTY res -> verdict: FAIL | n_gates: 10 | failed: 7
NEG-excess -> verdict: FAIL | n_gates: 10 | failed: 5
```
⇒ **A1 对着已知坏样本确实变红**。

> ⚠ **一处 doc/code 数字不齐（记录，非否决）**：skill 写「11 闸门」；`_verdict` **docstring 编号列表只列到 10**（且**漏了「容量闸门」**，它被排在编号末但代码里是第 10 个 append）；**代码对单因子=10 闸、对组合=11 闸**（`vs_best_single` 是条件追加 `:1146`）。⇒ 「11」= **组合**口径；单因子口径是 10。**docstring 的编号列表与代码的 append 序列不是逐条对齐的**。这是文档漂移，不是缺陷，但会让「11 闸门」的复核者数错。

**A1–A5 是否真的在跑（生效 ≠ 存在）**：A1 经 `_verdict` 被 `:1593`/`:1709` 调用（真通路）；A4 `_screening` 经 `run()` 调用。**A2/A3/A5 未逐条喂靶**（见 Q6 未核）。

---

## Q5 —— dec_28 的顺序建议，本仓照做了吗

**dec_28 出处**：`docs/audit-staleness-20260925/deepseek-factor-llm-loop-20260928.md` §(3) 逐字（在 `backlog-master:2846` 的 `#163` 行里也有同一份）：
> 「**1. 批评者/预检层（收益高成本低，先做）→ 2. 元控制/实验设计层 → 3. `param_tuner`（只设计搜索空间/变换/先验，⛔ 绝不直接看 validate 选值）→ 4. 组合权重（后做）→ ⛔ 5. 最终审判【保持机械】**」

它的「**最该先做的一件事**」= **三条对照**（① 正控：已知 A 股因子应有正确符号且 `abs(t)>2`；② 合成正控；③ 负控：打乱横截面收益）——可区分「闭环不行」vs「真没 alpha」。

**实测（本仓做了什么）**：

1. **三条对照 —— 部分做，且结果落盘**（`backlog-master:2846`，逐字）：
   - ① **正控：跑了**。口径先冻结 `since=2018-01-01 · horizon=20 · selection=0.10` ⇒ **「通过 0 / 5」**（`短期反转 ret` t=1.119 / `规模 size` 1.759 / `价值 bm_ttm` −1.050 / `低换手` −1.078 / `非流动性` 1.668）。逐字结论：「**评估器没坏**」（`size` 精确复现历史记录的 `~1.8`；`docs/_digest/e2aba827.md:1004` 逐字「由 PASS 翻 FAIL」）。
   - ③ **负控：进行中 1/3** —— 「打乱后 `abs(t)=1.278`，而真因子 `ret` 是 `1.119` ⇒ **信号与噪声同量级**」。
   - ② **合成正控：逐字「没做」**。
   ⇒ 本仓**把 dec_28 的「最该先做」当了真**（这是它最该被表扬的一点），但**三条只完成 1 条 + 1 条进行中，合成正控未做**。

2. **顺序本身（批评者层先做 etc.）—— ⛔ 未按序做，且未见「新建批评者/预检层」的证据**：
   - 全 `src/agent/` grep `批评者|预检层|critic|precheck`：**无因子闭环专用的批评者模块**（命中全是 `logger.critical` / `learning_officer._self_critique` —— 后者是**交易复盘**域，非因子 LLM 闭环）。
   - A4 `_screening()`（最接近"预检层"的东西）**建于 09-19，早于 dec_28(09-28)** ⇒ 不是响应 dec_28 而建。
   - `param_tuner.py` 存在（mtime **Sep 28 15:19**，与 dec_28 同日），但它**在 dec_28 之前就有**（它是 `constraint_judge` 的既存依赖，`constraint_judge.py:51 import param_tuner`）⇒ 不能算「照 dec_28 建」。
   - 「5. 最终审判保持机械」= ✅ 已符合（`_verdict` + `constraint_judge` 是机械判决，非 LLM 定夺）。
   ⇒ **结论：本仓执行了 dec_28 的「最该先做的一件事」（正控），但没有按它的 1→5 顺序新建各层**；顺序建议**基本未作为施工序执行**（批评者层未建、组合权重层无新动作证据）。

3. **dec_28 的分歧被本仓自己掀翻一处**：`#163` 逐字记 —— 「**这推翻了上一轮外部的『更像 (b)』判断**」：用户 09-16 原话「『输入不足』是**待验证假设（非已确认根因）**」，而 `#352`（第 0 层输入扩充）**至今没做** ⇒ 「判 fail 需要一个前提【输入已足够】，而那个前提从未成立」。即：**dec_28 的 (a)/(b) 判断，本仓已用一手原话反证为「不可判，因前提未成立」**。

---

## Q6 —— 未核 / 查不到（⛔ 不写成「不存在」）

| # | 项 | 卡在哪条通路 |
|---|---|---|
| U1 | ~~**合成正控**到底跑没跑~~ ⇒ ✅ **已跑**（2026-10-05 20:01→20:11，rc=0，ρ 扫 5 点 + 双自检全绿）· 落盘 `F4-synthetic-positive-control-20261005.txt`（文末带一次逐字订正）。⚠ ⭐ 但它的读数**⛔ 不能**用来裁 (甲)/(乙) —— 理由 = `LLM-AGENT-LANDING-VERDICT-20261005.md` §3-F4 ④ | ⚠ 已由 F4 直接回答，⛔ 不再是未核 |
| U2 | ~~**负控**最终结论（1/3→?）~~ ⇒ ✅ **已跑完 3/3 + 汇总**（2026-10-05 20:26→20:45，rc=0）· 落盘 `F4-negcontrol-20261005.txt` + `logs/tmp/_negcontrol_rounds.jsonl`。**9 轮打乱全部 &#124;t&#124; < 2**（max **1.663**）⇒ 超线 **0/3**；三只真因子复现 09-28 值（相对 Δ **2.9–3.0%**，同号）。⚠ **汇总自带限定**：9 个零抽样期望假阳性 **≈ 0.41** ⇒ ⭐ 看到 0 个**⛔ 不构成**「FDR 已校准」 | ⚠ 已由 F4 直接回答，⛔ 不再是未核 |
| U3 | **A2/A3/A5** 是否真生效 | 只核了「代码存在 + 位置」；**未喂靶、未跑 `--report` 看 A3 输出**。未核（存在≠生效） |
| U4 | 「**单调性仅警告**」（⑤ 表）在代码里的落点 | 需逐字核 `constraint_judge` 是否真的把单调性降级为警告。未核 |
| U5 | **`ai_select` 表** | 探测 `market_data.db` 里 `no such table: ai_select`。⇒ ⛔ **不写"不存在"**：它可能在**别的库**（本仓有多库）。卡在「我没枚举全部库」 |
| U6 | dec_28 §(4) 的 8GB 路由方案（API/本地路由/7B Q4）**是否落地** | grep 到 `llm_router.TASK_TIERS` 把 `factor_researcher/generator` 全路由到 **T2/deepseek**（无 local/ollama 落地）；`llm_client` 有 `ollama` provider 但 `route_model` 从不返回 'ollama' ⇒ **本地模型 0 业务消费者**。⚠ 这一条**部分核了**，但「是否曾计划过本地路由」未穷尽。半核 |
| U7 | `docs/_recon/llm-factor-space.md`、`learn-llm-agent-factor-20260924.md` | **本轮未读**（时间预算）。⇒ 任何「本域已完成 X」的断言都**不以这两份为据**。未核 |

---

## 附：方法论备注（供复核者）

1. **铁律 7 遵守**：`backlog-master-20260917.md` 的 `#163` 行 = 26,910 字符。全部经 Python 按下标切片读取，⛔ 未整行 grep/dump。
2. **否定结论换通路**：Q2 的「①FSA/②语义 零代码」用**两条**：① 关键词 grep（`alpha-r1|FSA|频繁子|动态阈值`）② 逐文件读 `factor_generator.py` 的公开函数名。两路一致。⚠ 但按准则 24，**grep 只在我猜对词时有效** ⇒ 此否定**限于「上述词」**，不等于「任何语义门控都不存在」。
3. **分母**：Q3 每个数都给了分母（候选 11 / 桥接 17 / 登记 50 / live 0）。
4. **一处自纠**：喂 A1 时我数到 10 闸，而 skill/docstring 说 11 —— 已在上文定性为「单因子 10 / 组合 11 + docstring 漏列容量闸」的**口径差**，⛔ 不当作缺陷上报。
