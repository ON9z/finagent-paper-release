# A2 域本体 → 训练语料/目标函数 通路 · 设计 v1

> ⭐⭐ **本件的分工（2026-10-17 12:1x 用户裁决 item 11 —— 与姊妹件成对，⛔ 不是互相取代）**
> - **本件（pathway）= 语料落地五步**：把域内容**落地成可训练语料**的五步 + **任务类型映射** + **防泄漏**。
> - **姊妹件（objective）= 判据 / 流程**：`A2-to-corpus-objective-pathway-design-20261016.md` —— **S0–S7** 判据与执行顺序 · **机制自证**（已知坏样本必红 + 已知该绿的必绿）· **一行命令复核**。
> - ⚠ **两份的关系按 mtime 看似「本件更晚」，但 ⛔ 不是取代关系**（`pathway` 17:36 · `objective` 20:01，⚠ 以 `ls -l` 实测为准）：**判据在 objective 件改 · 落地在本件改**；⚠ 要改对方那半边，先去对方那件改，并在两件头部同步这一条。
> - `STATE-20261017.md` 指向 objective 件的指针（「A2 本体→语料通路：建还是停在设计？」那一行）**在分工下仍然有效**，⛔ 不改指向。

> **状态：设计件 · ⛔ 未跑**（用户 2026-10-16 授权「建一条 A2 域本体 → 训练语料/目标函数的通路（先出设计，⛔ 先不跑）」）
> **来源缺口**：`A2-DOMAINS-AUDIT-20261016.md §5` 通路③（`:363`）—— `docs/marathon/ext/**` 全仓**零消费者**
> ⛔ 本件**不新增任何守卫/钩子/告警/自动动作**（CLAUDE.md 运行纪律）· ⛔ 不碰冻结件 · ⛔ 不写生产库 · ⛔ 不动 `docs/marathon/sim/**`

---

## 0. 缺口（实测）

- 缺口对象 = **A2 域本体（112 符号）+ `docs/marathon/ext/` 域包**（⚠ **15** 个目录，as-of 2026-10-16 20:01 实测 `ls -1d docs/marathon/ext/*/ | wc -l` ⇒ 15；⚠ 审计 `:371` 记的是 **14**，as-of **14:31** —— 数目**随在建包增长**，故此处带 as-of），它们**只有上游、没有下游**（审计 `:364` 逐字：「**13/112 经 A3 有下游**；… 我这轮新建的十份 `ext/` 域包、以及 A2 表里其余 99 条未实现符号，目前【只有上游、没有下游】」）。
- ⚠ **不是**「A5 缺输入」：审计 `:357` 已实测订正 —— `a5_llm_instantiation.py` 域词命中 **0/12**、`import a2_ontology` **0 处** ⇒ A5 自洽，其输入是 A3 的核形状，⛔ 与域包无关。
- ⇒ 本设计的靶子**只有一个**：给「域知识库」**造一个消费者** —— 一条能把域内容**变成训练语料与目标函数**的通路。

## 1. 目标接口（⛔ 由【下游自己】声明，⛔ 不是我定的）

语料必须落成**三件套**，且由冻结加载器**当场互相断言**（`scripts/mc4_qlora_train.py:67` `load_corpus`，逐字）：

```
tasks.jsonl          # {"id","type","input","criteria", ...}
y_hard.jsonl         # {"id","y_hard"}
train_prompts.jsonl  # {"id","prompt"}
```

- `:78-79` 逐字：`if not (set(tasks) == set(ys) == set(pr)): raise SystemExit("⛔ 三份件的 id 集合不一致 ⇒ 不许开始训练")`
- ⭐ **准则 32 已写死在加载器里**（`:83-86` 逐字）：`want = build_prompt(t); if pr[tid] != want: raise SystemExit(...)` ⇒ **训练题面必须与评测题面逐字节相等**。⇒ **题面只手写一次都不行**，必须由 `evals/run.py::build_prompt` 产出。
- `evals/run.py:182-183` 声明**四类**任务：`SCORERS = {"tool_call": …, "extract": …, "classify": …, "format": …}`（:236 `build_prompt` 按 `task["type"]` 分派到 :240/:242/:254/:273）。
- `logs/tmp/_mc4/magnet_corpus_v2/META.json` 给出本仓习惯：语料目录**自述** `n_total / contract / design / target_ruler`（准则 19 的落地形状）。

⇒ **结论**：通路产出的**形状**是被冻结件钉死的，**没有设计自由** —— 自由只在「域内容如何实例化成这四类」。

## 2. 真值来源（读域包自己声明的形状，⛔ 非我指定）

`docs/marathon/ext/recovery/facts_recovery.py`（我已 **Read**，非转述）声明：

```
class FactResult:                       # :35
def _ok(sid, name, source, tier, sim, pub, tol, detail, retires="")   # :59
def _bad(...) / _err(...) / _skip(...)  # :63/:67/:71
def r1_cho_depletion_male(rp) -> FactResult   # :121（r1…r16 一事实一函数）
PUB_BOSQUET_SRC = ("Bosquet 2007 MSSE doi:10.1249/mss.0b013e31806010e0 (逐字: 'The optimal …")
```

⭐ 每条 fact 自带 **sid · 出处(含 DOI + 逐字引文) · tier · sim(模拟值) · pub(文献值) · tol(容差) · detail · retires(退休条件)** ⇒ 它**天生就是**可判、可证伪的 `y_hard` 原料，**不需要我另立一套判据**。

`model_recovery.py`（同包）声明 **算子面**：`op_tau_atl` :388 · `op_gain_ctl` :441 · `op_glycogen_refill` :490 · `taper_optimal_duration` :559 · `DoseResponse` :196 · `VOCAB_REQUIRED_GROUPS` :188 ⇒ 这批是**多步确定算子**，天然适合 `tool_call`/`format`。

⚠ **已核范围**：15 个包我**只读了 `recovery` 一个包**的内部形状（`ls docs/marathon/ext/` 见 15 目录；主控 §6.2 表给出各包自打印的分母，as-of 2026-10-16 14:31/14:50）。**「其余 14 包形状与 recovery 同类」是推断，⛔ 未逐包核实** —— 落地前须逐包核（见 §8 未核项 ①）。

## 3. 唯一合法通路（⛔ 不许旁路）

```
facts_<pkg>.py / model_<pkg>.py        ← 真值源（域包自己，已双向负控）
        │  (域实例化：把 fact/算子裹成 task 的 input/criteria)
        ▼
   task dict  {id,type,input,criteria,…}
        │  ── 题面【只能】经 evals/run.py::build_prompt ──▶ train_prompts.jsonl / tasks.jsonl
        │  ── 答案由 fact/算子【当场算】────────────────▶ y_hard.jsonl
        ▼
logs/tmp/_mc4/marathon_corpus_v1/   (三件套 + META.json 自述)
        │
        ▼
_train7b_student.py --corpus <上文> --config full --seed S   （同脚本 · 同 config ⇒ 与对照臂可比）
```

⛔ **禁止的旁路**：手写 prompt（撞 `:83`）· 直接 `json.dumps` 一个自造答案（`y_hard` 必须由域包真值函数产出）· 改 `load_corpus`/`build_prompt`/`SCORERS`。

## 4. 任务类型映射（四类 × 域；例取自已读的 recovery 包）

| type | 输入（input） | 真值（criteria / y_hard） | 取自 |
|---|---|---|---|
| `classify` | 「赛前 3 天失眠、主观睡眠 5h、CWI 冷疗 2 次」 | `{"label": "<该判哪个域/哪条规则类>"}` | fact 的 `name`/域归属 |
| `extract` | 一段训练日志（负荷序列 + dose） | `{"fields": {"ATL": <op_tau_atl 值>, "CTL": <op_gain_ctl 值>}}`（容差 = fact 的 `tol`） | `model_*.py` 算子 |
| `tool_call` | 「算增补期最优时长」 | `{"tool": "taper_optimal_duration", "args": {...}}` | `model_*.py` 算子名录 |
| `format` | 「按 FactResult 形状输出这条事实」 | `{"sid","source","tier","sim","pub","tol","retires"}` | `FactResult` 字段 |

⚠ **语义适配未验证**（未核项 ②）：`evals/run.py` 的四类是为**金融/工具调用**设计的；搬到运动域是否语义成立，**只有先造 5–10 条样本跑一遍 `build_prompt` + `SCORERS` 才知道**。

## 5. 防泄漏（成败关键 —— ⛔ 不是可选项）

若语料把「要考的 fact」也教了，训练分只反映**记忆**，不反映**泛化** ⇒ 本通路会造出一个**看起来成功**的假信号。

- ⭐ **复用本仓既有机制**（⛔ 不另造）：`_build_nll_holdout.py` · `_filter_heldout.py` · `_heldout_leak_scope.py`。
- 手法与 mc4 线**同一形状**：`magnet_corpus_v2/META.json` 已示范 —— `held_out_names` = 18 个行业名**一个不教**，测的是**别名泛化**（⛔ 不是碰运气）。
- ⇒ 本通路对应做法：**按 `sid` 留出一批 fact**（如 20%）**不进训练**，评测面**只**考它们。
- **可复跑判据**：`set(训练 fact-id) ∩ set(评测 fact-id) == ∅`（一条断言，⛔ 不靠人读）。

## 6. ⛔ 边界

- 语料目录 = **新目录** `logs/tmp/_mc4/marathon_corpus_v1/` ⇒ ⛔ 不落在任何**它自己参与**的扫描/统计/提交范围里（准则 31）。
- ⛔ 不改 `mc4_qlora_train.py`（`load_corpus`/`encode`）· ⛔ 不改 `evals/run.py`（`build_prompt`/`SCORERS`）· ⛔ 不改任何冻结件。
- 训练**走同一脚本** `_train7b_student.py`（同 config `full`）⇒ 与对照臂的 Δ 才**可算**。
- ⚠ **判据口径 ⛔ 不得与 magnet_v2 的 Δ 混算**（那是金融域契约尺，这是运动域）—— 两线各有各的预注册。

## 7. 自证要求（准则 10 —— 机制要能自证）

生成器**必须**自带、且**拿已知坏样本喂过**（贴出那次运行的输出）：
1. 三件 id 集合一致（已在 `load_corpus:78`，会自动红）；
2. `train_prompts[tid] == build_prompt(task)` 逐字节（已在 `:83`，会自动红）；
3. ⭐ **新增**：训练/评测 fact-id 交集为 ∅；
4. ⭐ **新增**：`y_hard` 是**由域包真值函数当场算的**（⛔ 不是抄来的常量）——判据 = 改一个 `sim` 参数 ⇒ 对应 `y_hard` 必须跟着变。

⚠ 双向喂靶：手改一条 prompt 的**一个字** ⇒ 必须红；把一条 held-out fact **偷偷放进训练** ⇒ 必须红。

## 8. ⛔ 停止条件（准则 30 —— 优化类任务**不写 done_when**）

- **stop_when ①**：新臂在 **held-out fact 面**上的 `extract` 分 **≤** 底模 ⇒ 判「本通路**无效**」，收线。
- **stop_when ②**：连续 2 个语料版本（v1 → v2）在 held-out 面上增益 **< MDE** ⇒ 停（跑不动了）。
- ⭐ 阈值与 MDE **写进冻结的预注册**（⛔ 不许事后挑口径；同族 `work-style-a-switch-is-an-after-the-fact-choice`）。

## 9. 未核 / 风险（⛔ 未核就写未核）

- **未核①**：只读了 `recovery` 一个包的内部形状 ⇒ 「其余 14 包同形」是**推断**。落地前逐包核 `facts_*/model_*` 是否存在同名字段。
- **未核②**：`evals/run.py` 四类对运动域的**语义适配**未验证（见 §4 末）。
- **未核③**：A2 本体 112 符号 ↔ ext/ 15 包的映射关系未核（`SIM_IMPLEMENTED` 只有 **13** 条，审计 `:361`）。
- **风险①**：本通路是**新域**训练 ⇒ 与 mc4 线的任何 Δ **不可比**（§6 末）。
- **风险②**：`ext/assessment` 的 owner 事后改过文件 ⇒ 其自打印分母作废需重跑（审计 `:393` 已记此条件）。

## 10. 落地第一步（单个开关 · ⛔ 现在不跑）

```
# 1) 读一个域包，抽 fact/算子清单（只读）
# 2) 造 5–10 条样本 task，跑 build_prompt + SCORERS 验证【语义适配】（§4 未核②）
# 3) 若 ② 成立 → 写生成器 scripts/_mc4_marathon_corpus_gen.py（照 _mc4_yi_blueprint_gen.py 的形状）
# 4) 生成 marathon_corpus_v1/ 三件套 + META.json 自述 + 三条自证（§7）
# 5) ⏳ 等 GPU 空（⛔ 不并 GPU）→ _train7b_student.py 训练 → 评测 held-out fact 面
```

⛔ **本件到此为止，未执行任何一步。**
