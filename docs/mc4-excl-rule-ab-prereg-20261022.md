# 预注册：`exclusion_rule` 放进 prompt 的配对 A/B（2026-10-22）

> ⚠ **本文件的判据在跑之前写死。跑完之后**只许**对照，⛔ 不许改判据、⛔ 不许改阈值、
> ⛔ 不许加「事后挑口径」的开关**（[[work-style-a-switch-is-an-after-the-fact-choice]]）。

## 0. 为什么做

`docs/llm-lifecycle-negative-verdict-census-20261022.md` 第 15 条记着一件事：
尺子每题都带 `exclusion_rule`（240/240，151 字符，值全同），而 `evals/run.py:236 build_prompt`
**从不读它** ⇒ 那条「为什么不用 `query_iwencai_stocks`」**一次也没进模型看到的 prompt**。

⚠ 但那一格**只到了「未核」**：第 15 条逐字写着
「⛔ **不能估**「补上这句能修多少题」—— 那要重训/重跑，本轮**没做**（**未核**）。」

本件补的是**其中便宜的那一半**：**不重训**，直接把那句放进 prompt，看**同一个模型**的选择会不会变。

## 1. 本件**不**测什么（先说清，⛔ 免得事后越读）

- ⛔ **不测学生**（`train-qlora` 那套 adapter）。本件用的是 **API 上的 DeepSeek**（`ROUTES['research']`）。
  ⇒ 结论**只在「这一模型 × 这 40 题」上成立**，⛔ 不能外推到蒸馏学生，⛔ 不能外推到全部 359 条 A2。
- ⛔ **不改任何冻结件**：`evals/run.py` 只 `import`；`hard_ruler_v3/tasks.jsonl` 只读。
- ⛔ **不重判已有结果**：臂 A 是重跑的，⛔ 不是拿 04:35 那份 27/40 凑配对（同日同参，但**重跑**才没有
  「provider 中途换模型」这个混杂）。

## 2. 设计

| 项 | 值 |
|---|---|
| 题 | `logs/tmp/_mc4/hard_ruler_v3/tasks.jsonl`，`[::6][:40]`（与 04:35 那次**同一批 40 条**） |
| 臂 A（基线） | `R.SYSTEM` + `R.build_prompt(task)` —— 原装，一字不改 |
| 臂 B（加规则） | 同上 + `\n\n[补充规则]\n` + **该题自己的** `exclusion_rule` 字段值（逐字，151 字符） |
| 模型 | `ROUTES['research']`（provider/base/model/key_env，⛔ 不另抄；只打 `len(key)`，⛔ 不打值） |
| 解码 | `temperature=0.0`，`max_tokens=R.MAX_TOKENS` |
| 判据 | `R.SCORERS[type]`（原装，⛔ 不改） |
| 配对 | 逐题同 `id`，McNemar 计数 `b` = A 错 B 对 · `c` = A 对 B 错 |

## 3. 判据（跑之前写死）

**仪器闸（任何一条不过 ⇒ 停，`rc=3`，⛔ 不出结论）**

- **P2a**：每条臂 B 的 prompt 里该题 `exclusion_rule` 值出现**恰好 1 次**，臂 A 里出现 **0 次**。
- **P2b**：`len(B) - len(A) == len(SEP) + len(rule)` 逐题成立。
- **P2c**：`call_fail == 0` 且 `empty == 0`（⚠ 否则配对表有洞，McNemar 不成立）。

**主判据（P1）**：`b - c`

| 结果 | 读法 |
|---|---|
| `b - c ≥ 8` | **该句在这一模型上是可修的杠杆**（那 13 条基线错里至少 8 条能被它翻过来） |
| `3 ≤ b - c ≤ 7` | **判不了**（方向对但幅度不足；要更多题或更多模型） |
| `b - c ≤ 2` | **该句在模型层面不是杠杆** —— ⛔ 那么「把它写进语料再重训」的收益就要重新估 |

**附带（只描述，⛔ 不作判据）**：`b`、`c`、两臂各自 `x/40`、以及**失败项的工具名分布**（A 臂预期全是
`query_iwencai_stocks`，见 census `:344`）。

**精确检验**：双侧精确二项（`b ~ Binom(b+c, 0.5)`）；⚠ 同时把 `b+c` 一起报 —— `b+c` 小的时候
p 的**地板**高（`2^-(b+c)`），⛔ 不许只报 p 不报 `b+c`（[[work-style-mc-floor-vs-threshold]]）。

## 4. 停条件（⛔ 不是完成条件）

- 外部调用**总计 ≤ 82 次**（40 + 40 + 2 次重试余量）；超了 ⇒ 停并报告。
- **静默时段**：工作日北京时间 09–12 / 14–18 **不开跑**。
- 任一仪器闸红 ⇒ 停。

## 5. 落盘

- 结果：`logs/tmp/_mc4/_ruler_runs/excl_rule_ab_<YYYYmmdd_HHMM>.json`（含两臂逐题 `ok/why/ans_head`）。
- 读数只从**那份 json** 复算（⛔ 不从日志抄）。
