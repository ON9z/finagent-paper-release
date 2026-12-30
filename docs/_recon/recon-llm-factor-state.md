# 侦察报告：「LLM＋因子共同选股」设计线的真实落地状态

> **侦察时刻**：2026-09-24 02:23 +0800 · **仓库 HEAD**：`13dbd07`（2026-09-23 13:18:50 +0800）
> **侦察员**：只读侦察（未改任何文件 · 未 git add/commit/push · 未跑写库脚本 · DB 全程 `mode=ro` + timeout）
>
> ## ⚠⚠ 首要告知：**本报告【不】被 gitignore 忽略** —— 一次 `git add -A` 就会把它提交进去
>
> lead 要我确认「`_recon/` 若被忽略就明说」。**实测答案是：没有被忽略。**
> ```
> $ git check-ignore -v docs/_recon/recon-llm-factor-state.md   ⇒ 无输出, exit=1   （文件未被忽略）
> $ git status --porcelain --ignored=matching -- docs/_recon/    ⇒ ?? docs/_recon/   （?? = 未跟踪, ⛔ 不是 !! 忽略）
> ```
> ⚠⚠ **而我【第一遍读错了】**：开工时（02:2x）我跑 `git check-ignore -v docs/_recon/` 得到过一行匹配
> （`.gitignore:138`），于是**在报告初版的这个位置写下了「本报告不会进 git」**。
> ⚠ **第二遍复核推翻了它** —— 见 §六 第 5 条（含：该行的异常、以及我为什么不能解释它）。
> ⇒ ⭐ **本报告 32KB、含大量内部路径/计数/未提交件清单**；`docs/_digest/` 之所以被专门忽略，理由逐字是
> 「**含本项目内部细节与历史对话内容**……**一律不入 git**」（`.gitignore:34-35`）。
> ⇒ **我按只读约束不动 `.gitignore`**（那是配置变更，越界）⇒ **提请 lead 裁决**：是否加一条 `docs/_recon/`。
> （`docs/_digest/` **确实**被忽略 —— `.gitignore:35` 实测匹配，见 §1.2。）

---

## 一、判因：它「消失了没有」？—— 没有消失，是**从未进入 git**

### 1.1 核心判因：这整条设计线的 **11 个落地件全部是 untracked**

```
$ git status --porcelain -- <11 个落地件>
?? docs/d1-knowledge-cutoff-20260924.md
?? docs/d5-execution-gate-spec.md
?? docs/design-llm-factor-5layer-20260923.md
?? docs/sandbox-whitelist-draft-20260924.md
?? scripts/wl_audit_metrics.py
?? src/agent/forward_shadow_gate.py
?? src/agent/sandbox_whitelist_audit.py
?? src/simulation/d5_execution_gate.py
?? tests/test_d5_execution_gate.py
?? tests/test_forward_shadow_gate.py
?? tests/test_sandbox_whitelist_audit.py
```
**11/11 全是 `??`**，且 `git log --oneline -- <每个文件>` **逐个返回空**（4 个非测试模块全测过）。

**时间线对齐**（每条都是本会话实测 mtime / `git log`）：
| 项 | 时刻 |
|---|---|
| HEAD `13dbd07`（最后一次提交） | **2026-09-23 13:18:50** |
| `docs/design-llm-factor-5layer-20260923.md` mtime | 2026-09-23 23:28 |
| `docs/d5-execution-gate-spec.md` mtime | 2026-09-23 23:52 |
| `docs/d1-knowledge-cutoff-20260924.md` mtime | 2026-09-24 00:52 |
| `docs/sandbox-whitelist-draft-20260924.md` mtime | 2026-09-24 01:46 |

⇒ ⭐ **整条线诞生于最后一次 commit 之后 10~12 小时**（13:18 → 23:28~01:46），**且全部未提交**。

**⚠ 这解释了「怎么突然消失了」**：任何「按 git 看项目状态」的通路（`git log` / `git show` / 远端 / 别的 clone / 别的 worktree）**看到的都是 09-23 13:18 的世界** —— 那里面**这条线一行都不存在**。它只活在**这一个工作区的未跟踪文件**里。⚠ 而本项目**已有**「按 git 看会看不到」的前科（记忆 `env-deepseek-feedback-repo`：`find` 只在项目内搜会看不到它）。

### 1.2 第二个「消失」：设计文档引用的**证据页**被搬出仓库，而**引文没跟着改**

设计文档与代码 docstring 引用 3 个 `docs/_digest/` 下的证据页：
- `docs/design-llm-factor-5layer-20260923.md:32` → `docs/_digest/stress-5layer.md`
- `docs/d5-execution-gate-spec.md:3` → `docs/_digest/verify-d5-exec.md`
- `src/agent/forward_shadow_gate.py:28` / `:51` → `docs/_digest/verify-temporal-gate.md`

**实测**：
```
$ ls docs/_digest/
ls: cannot access 'docs/_digest/': No such file or directory
$ find . -type d -name "_digest"        # 无输出
$ git log --oneline --all -- 'docs/_digest*'   # 无输出（从未被跟踪）
$ git check-ignore -v docs/_digest/
.gitignore:35:docs/_digest/	docs/_digest/
```
**但它们没丢** —— 实测搬到了仓库外：
```
$ find /c/Users/<USER> -maxdepth 5 -name "verify-temporal-gate.md" ...
/c/Users/<USER>/.claude/projects/C--Users-<USER>/digest-20260923/stress-5layer.md
/c/Users/<USER>/.claude/projects/C--Users-<USER>/digest-20260923/verify-d5-exec.md
/c/Users/<USER>/.claude/projects/C--Users-<USER>/digest-20260923/verify-temporal-gate.md
```
该目录 **18 个文件**、目录 mtime **2026-09-23 23:34**（含 `verify-arch-layer.md` / `verify-honest-eval.md` / `verify-llm-factor.md` / `learn-agent-architecture.md` / `pin-cutoff-d1.md` 等）。

⇒ ⚠⚠ **两件事同时成立**：① 设计里所有证据引文**指向一个已不存在的路径**（且该路径被 gitignore，所以 git 也帮不上忙）；
② 「`docs/_digest/` 处置」这笔老账（设计 §5.12 自己列的）**已执行了『搬走』，但引文一个字都没改**。
⇒ **判据**：这属于「**换了位置 ≠ 更新了引用**」；任何按文档去找证据的人**当场撞空**，而**撞空的样子是"文件不存在"，不是"这里有个错"**。

### 1.3 结论一句

**不是「做完了又消失」，是「做了但从未落进任何可被 git 看见的介质」+「证据页搬走了而引用没改」。**
⛔ 不能说「这条线不存在」—— 11 个件在工作区里、67 个测试**实测全过**（见 §2.4）。**它存在，只是不可通过 git 到达。**

---

## 二、逐项盘点（`文件:行号` + 何时用什么命令读的 + 为什么）

### 2.1 v15 §五 的设计骨架（`docs/design-llm-factor-5layer-20260923.md:251-378`）

读法：`grep -n "^#" 该文件` 先取全部标题（定位 §五 在 251 行），再 `Read offset=251 limit=145` 读全节；另读 `:200-244` 取 §4.4（v7 的 D1–D5 未决清单，v15 未覆盖的部分）。
**为什么**：⚠ lead 明示「§五 = v15 定稿，§一~§四是演进史，别把演进史当现状」⇒ 先靠标题切出 §五 边界，避免误引 §一/§三/§四。

§五 的形态（原文结构，非我的解释）：
```
D1 钉 cutoff（B 可哈希）
 + B 为前向影子唯一生成来源（24 个月样本外立即可用；真前向从当前积累，串联不替代）
 + A/C 仅研究日志
 + 人类审查（承认污染，不解决）
 + 研究分层（①③门禁 · ②仅优先级 · ④折算后 · ⑤分层，单调性仅警告）
 + D5 执行层门禁
 + 时间门禁（唯一生产准入，三值）
 + 统计校正（辅助防过拟合）
 + 架构防泄露（尝试，不作准入）
```

**⚠ 「Step 0–4」不在 §五里** —— 实测 `grep -n "Step 0\|Step 3.5" docs/design-llm-factor-5layer-20260923.md` **无输出**。
Step 0–4 的真实出处在 `docs/backlog-master-20260917.md:234`（A52 行内），是 **`learn-agent` 的分步建议 + 用户 09-23 21:0x 裁决**。⚠ **lead 给我的问题里把「D1…D5 与 Step 0–4」并列成同一份设计的两个编号系 —— 实测它们是两个来源**（见 §5「我认为 lead 有错的地方」第 2 条）。

### 2.2 六个落地件 ↔ 设计项 的对应（读法见下）

| 设计项 | 落地件 | 我是何时用什么命令读的 | 为什么这么读 |
|---|---|---|---|
| **D1**（钉 `C_upper`） | `docs/d1-knowledge-cutoff-20260924.md`（**只有文档**） | `ls -la docs/d1-*` 取 mtime → `Read` 全 96 行 | §5.12 说 D1 落地形式是「判据页」；要确认**是否存在常量文件**（它 §四 自己声明「没造常量文件」） |
| **D5**（执行层门禁） | `src/simulation/d5_execution_gate.py`（132 行）+ `tests/test_d5_execution_gate.py` | `for f in ...; git log --oneline -5 -- $f` → `Read` 全 132 行 | 先核 git 历史（准则 0：先核是否已做完）⇒ 空 ⇒ 转 Read |
| **白名单（三名单+审计）** | `src/agent/sandbox_whitelist_audit.py`（277 行）+ `scripts/wl_audit_metrics.py`（211 行）+ `factor_generator.py::_wl_probe` | `grep -rn "sandbox_whitelist_audit\|wl_audit" --include=*.py src/ scripts/ tests/` 定消费者 → `Read` 两个全文件 → `sed -n '430,455p' factor_generator.py` 读调用点上下文 | 要回答「接线了几处」+「消费者是谁」，grep 定面、Read 定体 |
| **前向影子** | `src/agent/forward_shadow_gate.py`（175 行）+ `tests/` | `Read` 全 175 行（含末尾「本模块未做」清单） | 它 docstring 自带「未做」清单，是它**自己声明的规矩**（准则 19：先读它自己声明的） |
| **`score_source` / 0.5** | `src/agent/orchestrator.py:81-82` / `:1161-1165` | `grep -n "score_source\|AI_SELECT_FALLBACK" orchestrator.py` → `Read :60-99` + `:1140-1184` | 记忆说「拆了 0.5」，**要现测**它拆成了什么（准则 2：转述必须复算） |
| **D2/D3/D4 探针 + CMMD** | ⛔ **无落地件** | `ls scripts/ \| grep -iE "probe\|d2\|d3\|d4\|cmmd"` + 在 docs 里 grep D2/D3/D4/CMMD | 要区分「只有文档」与「有件但我没找到」 |

### 2.3 逐项现状

**① D1 —— 只有文档，且它【故意】不落常量**
`docs/d1-knowledge-cutoff-20260924.md:78-80` 逐字：
> ⛔ **没有造一个"`C_upper` 常量文件"** —— ⚠ **因为时间门禁【还没实现】**
> ✅ **落地形式 = 本页**：**下一轮实现门禁时，判据在这里**

`C_upper = 2024-09-17`（本地 `qwen2.5-3b-instruct-q4_k_m.gguf`，三方 SHA-256 逐字一致，`d1-*.md:34-42`）。
⚠ 该页 §五 第 3 条自己推翻「一个常量」的设想：`C_upper` 的**族由配置决定**（`orchestrator.py:258` `provider=llm_cfg.get("provider", "deepseek")`）⇒ **不许硬编码**。
**代码里实测零处硬编码**：`grep -rln "2024-09-17\|C_upper" --include=*.py scripts/ src/ evals/` ⇒ **只命中 `src/agent/forward_shadow_gate.py`，且仅出现在 docstring**（`ShadowInput.c_upper` 无默认值，`:69-72` 空即抛）。

**② D5 —— 已落代码，纯函数，未接生产，且【跑不了真实数据】**
`src/simulation/d5_execution_gate.py:81` `d5_gate()` · `:111` `d5_pass_from_sharpe()` · `:125` `is_scale_protection_triggered()`。
`:59-68` `__post_init__` 默认拒绝：`v_tradable>0` / `sigma_eta>0` / `0<p_max≤1`。
⚠ **`sigma_eta` 无默认值**（`:63-66` 不传即抛）⇒ **没有标定值 ⇒ 这个模块在真实数据上根本跑不起来**，且这是**有意的**（`:27-31`）。
文档侧 `docs/d5-execution-gate-spec.md` 203 行，§十 = v2；§十 的 10.1「`P_max` 不得暴露给 LLM 段」是**规格新增**（非代码）。

**③ 白名单审计 —— 已接线，但【0 样本】= 生产上从未执行过**
`src/agent/sandbox_whitelist_audit.py:161` `audit()` · `:250` `audit_nonblocking()`（独立守护线程 join 500ms）。
**接线点实测恰好 1 处**：`src/agent/factor_generator.py:33` import → `:396` 调用 → `:447` `rec["wl_audit"] = self._wl_probe(code)`。
`:440-446` 注释逐字说明位置在 **schema 闸门之后**、且「**不改变下面任何 continue —— 纯粹落一个字段**」✔（纯赋值，无控制流）。
消费方 `scripts/wl_audit_metrics.py:44`（唯一读 `wl_audit` 字段的地方）。

**④ 前向影子 —— 只落了「三值判决」这一块，其余全是 docstring 里的「未做」**
`src/agent/forward_shadow_gate.py:127` `judge()`（三值 PASS/UNDECIDED/REJECT）· `:79` `calendar_floor_obs()` · `:92` `min_obs_required()`。
`:164-175` **它自己的「未做」清单**：① 数据接入 ② 悲观填充 ③ 涨停日不计观测 ④ >15%/>30% 剔除 ⑤ **D5 的挂载点** —— 并逐字写「⚠ **本模块当前对线上行为的影响 = 零**（未接线）」。

**⑤ D2/D3/D4 探针 + CMMD —— ⛔ 无任何代码**
`docs/design-llm-factor-5layer-20260923.md:337-338` 自述：CMMD「**不可运行**」· D2/D3「依赖 `ai_select` ⇒ 三表仍 0 行 ⇒ **探针侧为空**」· `:218` D4（守卫）「**同样漏了**」。
实测 `ls scripts/ | grep -iE "d2|d3|d4|cmmd|probe"` ⇒ **无 D2/D3/D4/CMMD 脚本**（列出的 `_probe_*.py` 全是别的域的）。

**⑥ Step 0–4（来源 = `backlog-master:234`，用户 09-23 21:0x 裁决）**
| Step | 判据（原文） | 实测状态 |
|---|---|---|
| **0** 影子通道 | LLM 同时出①股票名单②因子表达式，落**新表**；判据 = 新表有行 **且** `recommendations_json` 逐字节不变 | ⛔ **未做** —— 实测无 `forward_shadow` 表（`no such table`）· 无表达式表 |
| **1** `fact_checker` 进 LLM 路径 | 喂编造代码 `999999` 必须红 | ⛔ **未做** —— 实测三处调用点 `:1621`（在 `_stage_act` 内 `cross_validate_signal`）· `:1994`（`_stage_reflect` 内 `calibrate_confidence`）· `:2471`（briefing）**无一处落在 `_stage_ai_select`（`:1116-1177`）里** |
| **2** **干掉 0.5 常量** | 不同 prompt 必须产出**不同分数向量** | ⛔ **未做** —— 见 §2.3⑦ |
| **3** B 线表达式走既有审判台 | 不新造评判机制 | ⛔ **已改判不做** —— 用户 09-24 02:0x 裁决「不做表达式层」（`backlog-master:83`），理由「前提变了」 |
| **3.5** 合并口径 | LLM 名单作为**一个信号**进既有池 | ⏳ **待裁**（`backlog-master:188` E 项明列「Step 3.5 口径」待用户裁决） |
| **4** 开开关 🔴 | 交易路径，需点头 | ⛔ **未开** —— `orchestrator.py:64` `AI_SELECT_ENABLED = False`，`:1299` 用它短路调用 |

**⑦ ⭐ `score_source` / 0.5 —— 结论：值**仍是 0.5**，「拆」拆的是**可观测性**不是**分数**」
`src/agent/orchestrator.py:81-82`：
```python
AI_SELECT_FALLBACK_SCORE = 0.5
AI_SELECT_FALLBACK_TAG = "fallback_no_llm_score"   # ⚠ 与"LLM 赋分"必须可区分
```
`:1161` `"confidence": AI_SELECT_FALLBACK_SCORE` · `:1165` `"combined_score": AI_SELECT_FALLBACK_SCORE` · `:1163` `"score_source": AI_SELECT_FALLBACK_TAG`。
`:78-79` 逐字自述本次改动范围：
> ⇒ 本次只做**最小改正**（不提分、不改排序、不动交易路径）：**具名 + 标源 + 落日志**。
> ⚠ **真正的"给 LLM 赋分"是另一步**（需先定义 LLM 输出的分数 schema），**不在本次**。

⇒ ⭐ **对「0.5 还是不是硬编码」的准确回答**：**是**，仍是常量 0.5（只是从字面量变成了具名常量）；**09-23 的「拆 0.5」= 拆开『LLM 赋的 0.5』与『兜底填的 0.5』在数据里的同形**，**不是**「改用真实 LLM 分数」。
⚠⚠ **而 `score_source` 实测 【0 个消费者】**：
```
$ grep -rn "score_source\|AI_SELECT_FALLBACK_TAG" --include=*.py src/ scripts/ tests/ | grep -v orchestrator.py
（无输出）
```
全仓唯一出现处 = `orchestrator.py:1163`（写入）。
⇒ **D4（守卫「未标 `score_source` 的分数 ⇒ 视为未知」）没有任何实现** —— 字段写了、**没人读**，正是本项目自己那条硬规矩的形状（`work-style-guard-must-fail-on-known-bad`「**零消费者 = 死代码且注释会说谎**」）。

---

## 三、证据（命令 + 输出关键行）

**E1 — 落库 / 未落库（§1.1）**
`git status --porcelain -- <11 件>` ⇒ **11 行全 `??`**（输出见 §1.1）· `git log --oneline -5 -- <4 个非测试模块>` ⇒ **4 次全空**。

**E2 — 「wl_audit 样本数」（lead 特别点名要查的量）**
```
$ ls -la generated_factors/generation_audit.jsonl
-rw-r--r-- 1 <USER> 197609 7403 Sep 12 23:00 generated_factors/generation_audit.jsonl
$ wc -l generated_factors/generation_audit.jsonl
11
```
```
$ python -c "...json.loads 每行..."
total_records = 11
with_wl_audit = 0
statuses = ['rejected'] × 11
```
```
$ python scripts/wl_audit_metrics.py
记录总数      : 11
  v1 可入分母 : 0   （规则① = 深度>1 一律拒）
  v2 可入分母 : 0   （规则① = 只拒【根是 import 别名】的深链）
  v1 判不了(None): 0   <- ⚠ 验证器自身失败, 已从所有分母剔除
  v2 判不了(None): 0
── ① 误杀率 ──
  [v1] 分母=survived(PASS/NARROW): 无样本 (0/0)  <- ⚠ 不是 0.0%, 是【测不出来】
  [v2] 分母=survived(PASS/NARROW): 无样本 (0/0)
── ③ 拒绝原因分布 ──
  [v1] （无）   [v2] （无）
── 决策闸门 ──
  [v1] ⛔ 样本 0 < 50 ⇒ **不做第二阶段决策**（照实等，不凑数）
  [v2] ⛔ 样本 0 < 50 ⇒ **不做第二阶段决策**（照实等，不凑数）
EXIT=1
```
⇒ ⭐ **样本数 = 0**（准确说：**有取证的记录 = 0**，因为 11 条记录**全在模块诞生之前**，每条都无 `wl_audit` 字段）。
**为什么是 0**：`generation_audit.jsonl` mtime **Sep 12 23:00**，而 `sandbox_whitelist_audit.py` 的落地记录是 **09-24 01:46** ⇒ **差 12 天** ⇒ **接线之后，生成管线一次都没再跑过**。
⚠ **且没有任何调度会替它跑**：`grep -rn "import factor_generator\|from src.agent.factor_generator" --include=*.py src/ scripts/ tests/` ⇒ **全仓唯一命中 `scripts/run_factor_generation.py:20`** —— 一个**手工 CLI**，不在调度里。
⇒ ⚠⚠ **结构性问题（不是"等一等就有"）**：闸门写死「<50 样本 ⇒ 不决策」，而**样本的产出来源是一个没有任何调度的手工命令** ⇒ 只要没人手跑，**这个闸门会永远停在「不决策」那一支，而它每一秒都看起来在工作**（同族准则 13「准入≠清理」/ 准则 18「单向守卫」）。
⚠ 另：`generated_factors/survived/` 实测 **0 个文件**、`rejected/` **11 个文件** ⇒ 分母里那个 `survived(PASS/NARROW)` **在当前样本上恒为空**。

**E3 — 消费者审计（三个模块逐一）**
```
$ grep -rn "forward_shadow_gate|ShadowInput|d5_gate|D5Input|is_scale_protection" --include=*.py src/ scripts/ tests/ | grep -v <模块自身>
⇒ 命中【全部】在 tests/ 里（含一条"故意会红"的护栏 tests/test_forward_shadow_gate.py:150）
$ grep -rn "sandbox_whitelist_audit|audit_nonblocking|wl_audit" --include=*.py ... | grep -v <模块自身>
⇒ 生产侧仅 factor_generator.py:33/396/447（接线）· 消费方仅 scripts/wl_audit_metrics.py
```
⇒ **`forward_shadow_gate` 与 `d5_execution_gate`：生产消费者 = 0**（只有自己的测试）。**白名单：生产接线 1 处 + 消费 1 处**。
⚠ 两者各自**带一条"故意会红"的护栏**：`tests/test_forward_shadow_gate.py:150` `test_module_has_no_production_consumer_AS_DESIGNED`（`:163` `assert not hits`）· `tests/test_d5_execution_gate.py:151`（同形）⇒ **"未接线"这件事是被测试锁住的，不是遗忘** —— 与文档「故意不接」一致 ✔。

**E4 — 测试真跑（不是转述文档里的数）**
```
$ python -m pytest tests/test_forward_shadow_gate.py tests/test_d5_execution_gate.py tests/test_sandbox_whitelist_audit.py -q
67 passed in 0.37s
$ 逐文件 --collect-only | grep -c "::"
tests/test_forward_shadow_gate.py : 13
tests/test_d5_execution_gate.py   : 13
tests/test_sandbox_whitelist_audit.py : 41
```
⇒ **67 个测试实测全过**。⚠ **与文档的差**：`design-*.md` 写前向影子「12 测试」、`d5-execution-gate-spec.md:136` 写 D5「13 项」、`sandbox-whitelist-draft §六.3` 写「41 项」。
**现测 = 13 / 13 / 41** ⇒ **前向影子已从 12 变 13**（`backlog-master:78` 自己记了这次 +1：1092→1093；而 `design-*.md` 的「12 测试」**没跟着改** = 文档漂移）。

**E5 — 数据库侧（全程 `mode=ro` + `timeout=15`）**
```
factor_hypotheses   = 17        forward_shadow   = ERR no such table
factor_registry     = 46        ai_select_signals= ERR no such table
pre_gate_signals    = 4026
strategy_signals    = 35
gate_rejections     = 3320
factor_hypotheses status: rejected@gen:backtest 8 · rejected@res:A1 6 · rejected@gen:future_function 1
                          · rejected@gen:output_contract 1 · rejected@gen:sandbox_runtime 1
factor_registry state: dead 28 · untested 11 · observing 5 · wired 2
pre_gate_signals: strategy_name='ai_select' -> 0
strategy_signals: strategy_name='ai_select' -> 0
```
⚠⚠ **`design-*.md:214` / `:338` 与 `backlog-master:218` 写的「`ai_select` 三表仍 0 行」—— 实测【不成立】。**
三表（A26 行 `:218` 自己点名的 `pre_gate_signals`/`strategy_signals`/`gate_rejections`）**实测分别 4026 / 35 / 3320 行**。
**正确的说法**：**表里有行**，**`ai_select` 那一路的行 = 0**（因为 `AI_SELECT_ENABLED=False`）。
⚠ **结论方向不变**（「无数据可探」✔ —— ai_select 子集确实是 0），**但数字写错了**。
⚠ **诚实边界**：我只测了**当前时刻**的值，**测不到 09-23 22:4x 写那句话时的值** ⇒ 「当时是不是真的 0 行」**未核**（见 §4）。

**E6 — `AI_SELECT_ENABLED` 确实在短路**
```
orchestrator.py:64: AI_SELECT_ENABLED = False
orchestrator.py:1299: if AI_SELECT_ENABLED and regime in ("STRONG_BULL","STRONG_BEAR") and self._tools_enabled():
orchestrator.py:1301:     ai_sigs = self._stage_ai_select(context, regime)
```
⇒ `_stage_ai_select`（`:1116`）**在生产上从不被调用** ⇒ `:1161-1165` 那三个字段**在生产上从不写出**。⚠ 这让「0.5 是否仍硬编码」在**当前配置下是个"摸不到"的问题**：**改不改它，线上行为都不变**（准则 14 的极端情形）。

**E7 — 24 个月样本外测试（决定表第 5 行）「立即可用」但【无任何代码】**
```
$ grep -rln "2024-09-17|C_upper" --include=*.py --include=*.json scripts/ src/ evals/
src/agent/forward_shadow_gate.py     # ⚠ 仅 docstring 引用，无默认值
```
⇒ **没有任何脚本实现这个测试**。`evals/run.py` **不是**它 —— `:400` 逐字显示它是 **L0/L1 蒸馏评估**（「量过本地 `qwen2.5-3b-instruct`（72% vs flash 97%）」），属**已裁决的蒸馏线**（记忆 `finagent-distillation-verdict-not-yet`），⛔ 与「24 个月样本外」不是同一件。
⇒ ⭐ **「立即可用」≠「已用」**：能力在（模型本地、`C_upper` 已钉），**但没有一行代码去跑**。

---

## 四、未核清单（⛔ 不把「判不了」写成结论）

| # | 项 | 卡点 | 我做到哪一步 |
|---|---|---|---|
| **U1** | `ai_select` 三表**在 09-23 22:4x 时**是否真的 0 行 | 只读 DB 无历史快照，`pre_gate_signals` 无「写入时刻」以外的版本信息 | 只测到**当前**4026/35/3320。⚠ 无法证伪「当时是 0」 |
| **U2** | 设计 §5.7「探针侧为空」的**上游**「A/C 仅研究日志」是否有落点 | 无 `研究日志` 表/文件被明确点名 | 未找。⚠ 只在文档里见过这句话 |
| **U3** | `docs/_digest/` 搬迁是**谁**、**按什么授权**做的 | 我只查到目录 mtime（09-23 23:34）与 18 个文件名 | ⚠ 搬迁**动作的作者与依据未核**。⚠ 我**没有**发现任何记录这次搬迁的文档 |
| **U4** | `backlog-master` 里「全量 1134 passed」等全量测试数 | 未跑全量（成本高，且侦察只读不宜长时间占用） | **未核**。⚠ 只跑了本线的 3 个文件（67 passed） |
| **U5** | 前向影子的**数据侧**「输入不存在」的完整面 | 只查了 `forward_shadow` 表不存在 + `factor_hypotheses` 17 条 | ⚠ 未穷举「有没有别的表可以当前向观测源」（**不能声称"没有"**） |
| **U6** | `qwen2.5-3b` **实际可路由**与否（影响 `C_upper` 有效性） | `llm_client.py:70` 配了 `ollama` provider；`route_model` 是否会把任何任务路由到它 | ⚠ 未核 `llm_router.py` 的完整路由表（`d1-*.md` §五第3条已做过一次，我未复算） |
| **U7** | 11 个 untracked 件**是否有意**不提交 | 无 commit message / 无记录说明 | ⚠ **未核**。只测到「未提交」这个事实，**不推断意图** |
| **U8** | `.gitignore` 是否还忽略**别的**本次相关件 | 只 check 了 `_recon/` 与 `_digest/` | ⚠ 未逐条核 `.gitignore` 全表 |

---

## 五、本清单：设计 → 落地件 → 状态 → 下一步

| # | 设计项（出处） | 落地件（`文件:行号`） | 状态 | 下一步 |
|---|---|---|---|---|
| 1 | **D1 钉 `C_upper`** | `docs/d1-knowledge-cutoff-20260924.md`（**无代码**，⛔ 故意无常量文件 `:78-80`） | 🟡 **只有文档** | 实现时间门禁时**从该页派生**；⚠ 每次运行重解析「当前可路由 provider 集合」取最晚 `C_upper`（`:95` 判据） |
| 2 | **D5 判据① 参与率** | `d5_execution_gate.py:89-95` `d5_gate` ① | 🟢 **已落**（纯函数） | ⚠ 定位 = **规模保护**（`:125`）；**不暴露给 LLM**（规格 §10.1，⚠ **代码未强制**） |
| 3 | **D5 判据② 冲击成本** | `:97-100`（公式里只有 `sigma_eta`） | 🟢 **已落**；🔴 **但 `sigma_eta` 无标定值 ⇒ 真实数据跑不了** | 标定（规格 §10.4 给了回归式）；⚠ 标不出就长期接受「无值」 |
| 4 | **D5 判据③ 折算后边际夏普** | `:111` `d5_pass_from_sharpe` | 🟢 **已落**（⚠ 只接受「已算好的数」，组合层不在 D5 里 `:113-115`） | 组合层另做 |
| 5 | **D5 判据④ 拒绝率监控 + 观察池出口** | ⛔ **无代码** | 🔴 **只有文档**（规格 §二 + §10.3） | 需先有「因子族 × 周」的拒绝率序列 ⇒ 依赖 #9 |
| 6 | **D5 接线生产** | ⛔ 无（护栏测试锁住 `test_d5_execution_gate.py:151`） | 🔴 **故意未接**（交易路径，需点名授权） | ⏸ 等 #9（无处可挂） |
| 7 | **白名单三名单 + 审计器** | `sandbox_whitelist_audit.py:73/82/86`（名单 A/D/C）· `:161` `audit` · `:250` `audit_nonblocking` | 🟢 **已落** | 名单 A「合理全集」未定（草案 §五 第 1 项） |
| 8 | **白名单接线（第一阶段：只记录）** | `factor_generator.py:33`→`:396`→`:447`（**恰好 1 处**，纯赋值） | 🟡 **已接线，⚠ 0 样本 = 生产上从未执行** | ⚠ **需一次手工 `python -m scripts.run_factor_generation --count N`**；⚠ 且**没有任何调度会替它跑** |
| 9 | **前向影子：三值判决核心** | `forward_shadow_gate.py:127` `judge` · `:79` `calendar_floor_obs` · `:92` `min_obs_required` | 🟢 **已落**（13 测试过） | — |
| 10 | **前向影子：数据接入 / 悲观填充 / 涨停不计观测 / 剔除 / D5 挂载点** | ⛔ **无代码**（模块 `:164-175` 自己逐条列「未做」） | 🔴 **只有文档** | ⚠ **输入侧不存在**（无 `forward_shadow` 表）⇒ **先解决"接谁"** |
| 11 | **时间门禁（唯一生产准入）本体** | 🟡 只有判决核（#9），**无准入流程/无落库/无阈值来源实现** | 🟡 **部分** | 阈值 = `max(MinBTL, 24月折算)`；⚠ 需 `score_source`/前向观测序列 |
| 12 | **D2 探针（文本-分数解耦）** | ⛔ **无代码** | 🔴 **只有文档** | 前置 = `ai_select` 有行 ⇒ 依赖 #14 |
| 13 | **D3 探针（memory-only 基线相关）** | ⛔ **无代码** | 🔴 **只有文档** | 同上 |
| 14 | **D4 守卫**（未标 `score_source` ⇒ 视为未知） | 🟡 字段已写 `orchestrator.py:1163`，**⛔ 消费者 = 0** | 🔴 **写了没人读**（= 死代码形状） | 需要真正的 default-deny 消费者，⛔ 不是再加一个字段 |
| 15 | **CMMD 探针** | ⛔ **无代码** | 🔴 **文档自述不可运行**（`design:337`，仅 B 满足双模型条件） | 进研究日志待条件 |
| 16 | **Step 0 影子通道（新表）** | ⛔ 无表（`forward_shadow` 不存在）；`factor_hypotheses` 17 条是**假设**表不是**表达式**表 | 🔴 **未做** | ⚠ 需先定「新表 schema」 |
| 17 | **Step 1 `fact_checker` 进 LLM 选股路径** | 调用点 `:1621`/`:1994`/`:2471`（**均不在** `_stage_ai_select:1116-1177`） | 🔴 **未做** | 判据 = 喂编造代码 `999999` 必须红 |
| 18 | **Step 2 干掉 0.5 常量** | `orchestrator.py:81/1161/1165` | 🔴 **未做**（值仍是 `0.5`；09-23 只做了「具名+标源+落日志」`:78-79`） | 判据 = 不同 prompt 产出**不同分数向量**；⚠ 是「共同选股」成立的前提 |
| 19 | **Step 3 B 线表达式走既有审判台** | ⛔ 无 | ⛔ **已改判不做**（用户 09-24 02:0x，`backlog-master:83`） | ⏸ 关掉 |
| 20 | **Step 3.5 合并口径** | ⛔ 无 | ⏳ **待裁**（`backlog-master:188` E 项） | 需用户裁决口径 |
| 21 | **Step 4 开 `AI_SELECT_ENABLED`** | `orchestrator.py:64` = `False` | 🔴 **未开**（交易路径，需点名） | ⏸ 待 #18 + 用户点头 |
| 22 | **24 个月样本外测试** | ⛔ **无代码**（`evals/run.py` 是蒸馏评估，#E7） | 🔴 **能力在、没人跑** | ⚠ 定位 = **只否证不证实**（决定表第 5 行） |

**汇总（按件计数，⛔ 不是按重要性）**：
🟢 已落（可运行）= **4 件**（#2 #3 #4 #7）+ 判决核 1 件（#9）
🟡 部分 / 已接线未生效 = **4 件**（#1 #8 #11 #14）
🔴 只有文档 / 未做 / 写了没人读 = **12 件**（#5 #6 #10 #12 #13 #15 #16 #17 #18 #21 #22 + #20 待裁）
⛔ 已改判不做 = **1 件**（#19）

---

## 六、我认为 lead（你）给的判断有错的地方（附实测）

**① 「`wl_audit` 样本数为 0 ⇒ 接线了但从未被调用」—— 前半对，后半要改写。**
**实测**：样本 = 0 ✔（`with_wl_audit = 0 / 11`）。**但「从未被调用」不准确** —— `_wl_probe` **被调用过一次（手工）**，`backlog-master:101` 逐字记了：「✅ 准则09『接线≠生效』补完：此前只验了『调用点文本存在』，**没真跑过** ⇒ **现真跑 `FactorGenerator._wl_probe`**」。
⇒ **正确的说法是**：**`_wl_probe` 从未【在生产/真实生成流程中】被调用**（该流程无调度、自 12 天前起没跑过），**不是"函数从未执行"**。
⚠ 这个区别有后果：**不能据此说"接线坏了"** —— 接线是好的，**缺的是"跑"这件事的触发者**。

**② 「LLM＋因子共同选股」的设计（v15 §五）与「Step 0–4」不是同一份设计。**
**实测**：`grep -n "Step 0\|Step 3.5" docs/design-llm-factor-5layer-20260923.md` ⇒ **无输出**。
**Step 0–4 的真实出处 = `docs/backlog-master-20260917.md:234`（A52 行）**，是 `learn-agent` 的分步建议 + **用户 09-23 21:0x 的裁决**（「改判为『LLM 出因子表达式』，但**保留（LLM＋因子）共同选股**」）。
⇒ ⚠ 两套编号（`D1…D5` 是**门禁层次**，`Step 0–4` 是**施工顺序**）**不是一回事**，且 **Step 0–4 里没有任何一项以 `D1…D5` 为前置**。
⚠ **而更要紧的一条**：**「LLM 出因子表达式」这句话，v15 文档里【根本没有】**（`backlog-master:83` 实测 `grep -c "表达式" design-*.md` = **0**）⇒ **它是【用户裁决】，⛔ 不是文档条款** —— 报告里若把它写成「设计文档要求」，就是给一个**没有文档依据**的要求安上了出处。

**③ 「前向影子有没有生产消费者？（文档说『故意不接』）」—— 对，但"故意"是**被测试锁住**的，比"文档说"强。**
**实测**：`tests/test_forward_shadow_gate.py:150-165` 有一条**故意会红**的护栏：`assert not hits`，`:164` 消息逐字「⚠ 前向影子门禁被接进了这些文件：{hits} ⇒ 它是【行为变更】，**必须先拿用户点头**（总账决定表第 2/6 行）」。
`tests/test_d5_execution_gate.py:151` 有同形一条。
⇒ 「故意不接」**不只是文档声明，是一条会在有人接线时变红的活判据** ✔ —— 这比"文档这么写"强一个量级，报结论时应当升级措辞。

**④ 补一条你**没问、但我认为最该报**的：这条线的**排序风险**不在"没做完"，在"**没有任何东西会推动它前进**"。**
三条独立实测指向同一件事：
- 白名单审计的**样本产出源**（`scripts/run_factor_generation.py`）**不在调度里**、**唯一的 import 点**（全仓 1 处）；
- 时间门禁的**输入表**（`forward_shadow`）**不存在**；
- 前向影子的**数据接入**（`forward_shadow_gate.py:167`）**未做**。
⇒ ⭐ **这三条合起来的形状是**：**闸门几乎都造好了（且测试很硬），但【闸门的输入】一条都不存在，而【产出输入的那一步】没有任何定时器。** ⇒ 若无人工介入，**#8/#11/#14 会长期停在"看起来在工作"**（准则 18/13 的同族形状）。
⚠ **而这不是"没做完"** —— 是**"做完了也不会有事发生"**，两者处置不同。

**⑤ ⚠⚠ 我在本报告里写错过一句，且是【关于本报告自己】的一句 —— 已订正，此处留证。**
**初版（02:23）我在抬头写**：「⚠ **本文件所在目录 `docs/_recon/` 被 `.gitignore:138` 忽略** ⇒ 本报告**不会**进 git。」
**复核（02:24）推翻**：文件**未被忽略**（`check-ignore` 该文件 exit=1 · `git status` = `??`）。
**我的错法**：我拿**一次性的、带尾斜杠的目录级**读数（`docs/_recon/`）去替**文件级**结论，**没有再拿文件本身复核一遍** —— 同族：准则 16（代理量当锚点）/ 准则 07（否定结论必须换通路复核）。
**⚠ 而那次目录级读数本身我至今解释不了，如实记录**（⚠ 不编机制）：
```
（同一次原子快照内，.gitignore md5 = e3e925a6922d7aa49ffc54c3e67f986c 前后一致 ⇒ ⛔ 不是并发写）
$ md5sum .gitignore  ⇒ e3e925a6...   ·  wc -l ⇒ 140
$ awk 'NR==138' .gitignore  ⇒  []          （第 138 行 = 空行）
$ git check-ignore -v docs/_recon/            ⇒  .gitignore:138:<TAB>docs/_recon/    exit=0   ← ⚠ 异常
$ git check-ignore -v docs/_recon             ⇒  （无输出）                          exit=1
$ git check-ignore -v docs/_recon/<本文件名>  ⇒  （无输出）                          exit=1
$ git status --porcelain --ignored=matching -- docs/_recon/  ⇒  ?? docs/_recon/
```
⇒ **异常点**：`exit=0` 那行报的是 `.gitignore` **第 138 行**，而**第 138 行是空行**（`[]`）—— 空行在 gitignore 里**不构成模式**。
⚠ **我连跑 3 次，exit 全为 0**（稳定，非竞态）⇒ **这是一个我无法解释的读数**，**故不据此下任何断言**。
✅ **可复现且可据以行动的只有文件级读数**：`?? docs/_recon/` ⇒ **未忽略** ⇒ **本报告会被 git 收走**。
⚠ **另**：`git check-ignore -v docs/_digest/` **与** `awk 'NR==35' .gitignore` → `docs/_digest/` **两处一致** ⇒
§1.2 关于 `_digest` 被忽略的结论**成立**（⚠ 我把它与 `_recon` 分开核过，⛔ 没有用一个的读数去推另一个）。

---

## 七、一句话回答 lead 的问题

**「它消失了没有」** —— ⛔ **没有**（11 个件在工作区、67 测试实测全过）；
**是「从未进入 git」**（11/11 untracked，HEAD 比这批文件早 10~12 小时）+ **「证据页搬出仓库而引文没改」**（3 个引文指向已不存在的 `docs/_digest/`，真身在 `~/.claude/projects/C--Users-<USER>/digest-20260923/`）。
**「现在在哪一步」** —— 🟢 已落 5 件（D5 三判据 + 白名单 + 前向影子判决核）· 🟡 已接线未生效 4 件 · 🔴 只有文档/未做 12 件 · ⛔ 改判不做 1 件。
**「继续完成」的最短路径**（按依赖，⛔ 不是按重要性）：**先补「产出输入的那一步」**（`#8` 手跑一次生成 → 让审计有样本；`#16` 定新表 schema → 让前向影子有落点），**再谈闸门**。
