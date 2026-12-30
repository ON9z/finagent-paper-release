# DeepSeek 顾问 · MC-1 落点（第四次）（2026-10-08）

> 提问脚本 `scripts/_ask_deepseek_mc1_landing2_20261008.py`（⛔ 未含任何凭据）。
> ⚠ 为什么要第四次：上一轮 Q1=(a) 裁「取 `verdict.direction_signal`」，
> 但实库实测出**两个参照系已真的分开**（`id=1`：行 `direction='low'` vs 登记 `'high'`）
> ⇒ `direction_signal` 单独不足以判 `as_registered` / `reversed_significant`。
> 另带去：14/17 行的 factor 无登记方向 · 一条因子多行 · 今天 17 行全缺 `direction_signal`（零对象）。

## 问

问 DeepSeek（MC-1 落点 · 第四次）。你刚裁 Q1=(a)：权威源 = `factor_hypotheses.metrics` 只读，
`factor_library` 暴露派生访问器，内部走 `family_wise.verdict_str`，**取 `verdict.direction_signal`**；
历史行/裸串行/缺键 ⇒ 一律 `None`。⛔ 请各选一个，不要视情况。

我去实库把它量了一遍，发现**这一步不足以**判出 `as_registered` / `reversed_significant`，
而且还有三处你没覆盖。下面全部一手（只读连接 `file:...?mode=ro`，17 行全读）。

═══ 实测（2026-10-08，`factor_hypotheses` 全 17 行）═══
M1 ⭐ **`direction_signal` 的参照系 ≠ `as_registered` 的参照系。**
   · `direction_signal` 由 `_verdict` 按 `sign(te_ex)` 产出，而 `te_ex` 是**被检验的那个方向**的超额；
     被检验的方向 = `factor_hypotheses.direction`（LLM 提的，`_check_common` 只校验它是 high/low，
     ⛔ **不校验它等于 `FACTOR_DIRECTION[factor]`** —— 我读了 :125-145，没有这道校验）。
   · 而 `as_registered` 按字面要相对 **`FACTOR_DIRECTION`（先验登记方向）** 判。
   · ⚠ **实测已发生过**：`id=1` 的因子 `rel_ret`，行里 `direction='low'`，而
     `FACTOR_DIRECTION['rel_ret']='high'` ⇒ **两个参照系真的分开了**。
     ⚠ 分母：17 行里只有 **3 行**的 factor 在 `FACTOR_DIRECTION` 里（`rel_ret`/`turnover_zscore`/`ret_vol`），
     其中 **1 行**不同 ⇒ ⭐ 按本仓「一个实例只够提假设、不够定类」的规矩：
     **能说「已发生」，⛔ 不能说「系统性」**（分母 3 太小）。但它⛔ **不是潜伏**。
M2 ⚠ **14/17 行的 factor 根本不在 `FACTOR_DIRECTION` 里**（`composite` 6 行 + 生成因子 8 行）。
   ⇒ 对它们「**as_registered**」**无定义**（没有「登记方向」可比）。
M3 ⚠ **一条因子可有多行**：`accrual_quality` 有 2 行（`id=7` 与 `id=13`，都 direction=high，
   `test_t` 分别 −0.159 与 +1.943）。⇒ 访问器按 factor 取数时必须选一条，规则未定。
M4 ⭐ **今天 17 行【全部】缺 `direction_signal`**（它今天才进代码）⇒ 按你 Q2=(a)，
   **每一行都回 `None`** ⇒ 访问器**今天零对象**（⚠ 「建好了」≠「有对象」，本仓刚在别处栽过这个）。
   但：**8 行**在 `metrics` 顶层带着历史量 `test_excess` + `test_t`（如 `id=16`：test_t=−2.674、
   test_excess=−0.00336）—— 它们**能被 MC-2 的定义直接复算**出方向。
M5 顺带订正一条旧注释：`factor_researcher.py:1030` 说「实库 8/17 是裸串」——
   **今天 0 条裸串**（14 行有 metrics：11 行 `verdict` 是 dict、3 行无 `verdict` 键）。
   ⚠ 不是那条注释错了，是**行集变了**（[[work-style-point-in-time-vs-state]]）。
   ⚠ 另：`metrics` 本身有**两种形状** —— 行 1-6 是旧形（`test` 是 dict、带 `_migration` 键），
     行 7-17 是**扁平**形（`test` 不是 dict、`test_excess`/`test_t` 提升到顶层）。

═══ 请你裁（各选一个）═══
Q1（参照系）：访问器怎么判 `as_registered` / `reversed_significant`？
   (a) **同时读两样**：`factor_hypotheses.direction`（被检方向）+ `FACTOR_DIRECTION[name]`（登记方向），
       两者不同 ⇒ 把 `direction_signal` 的符号**翻转**后再判（因为 high/low 互为反向腿）；
       ⇒ 与「as_registered」的字面一致；代价 = 多一个依赖（`FACTOR_DIRECTION`），且 M2 的 14 行无定义。
   (b) **忽略参照系**：直接把 `direction_signal=+1` 当 `as_registered`（= 你上一轮的写法）；
       ⇒ 代价：`id=1` 那一行会被判**反**（实测它 low 而登记 high）。
   (c) **改写语义**：把 `as_registered` 重新定义为「**按被检验方向**有正超额」⇒ 无需 `FACTOR_DIRECTION`；
       ⚠ 但这样「registered」这个词就名不副实（它是 LLM 的提议，不是登记）。
   (d) 别的（请点名）。
Q2（M2：14/17 行的 factor 没有登记方向）：
   (a) 回 `None`（= 无定义，⛔ 不冒充）；
   (b) 拿 `factor_hypotheses.direction` 当「登记方向」（⇒ `as_registered` 几乎恒真，等于无信息）；
   (c) 别的（请点名）。
Q3（M3：一条因子多行，谁是权威）：
   (a) `id` 最大的那一行（= 最近一次）；(b) 像 `dead_factors()` 那样按 (factor, direction) 聚合；
   (c) 别的（请点名）。
Q4（M4：今天零对象 ⇒ 要不要用历史 `test_excess`/`test_t` 复算）：
   (a) **不**复算，**如实零对象**（等生成循环再跑；⚠ 与「建好了 ≠ 有对象」这条规矩一致）；
   (b) 在访问器里**读取时**用 MC-2 的同一定义复算（`|test_t|>=2` ⇒ `sign(test_excess)`），
       把 8 行历史行点亮；⚠ 代价 = 那 8 行是**回算的**，⛔ 不是生产者写的，口径可能与 MC-2 落库那批不同源；
   (c) **回填进 `metrics`**（⚠ 那是**写生产库** ⇒ 按本仓规矩须用户点名，我倾向不走）；
   (d) 别的（请点名）。


## 答（逐字，⛔ 未改一字）

裁如下（各选一个，不视情况）：

**Q1：选 (a)。**  
访问器必须同时读 `factor_hypotheses.direction` 和 `FACTOR_DIRECTION[name]`。  
规则：  
- 若 `name` 不在 `FACTOR_DIRECTION` ⇒ 见 Q2。  
- 取 `s = verdict.direction_signal`；缺键/裸串/历史行 ⇒ `None`。  
- 若 `row.direction == FACTOR_DIRECTION[name]`，则 `s_reg = s`；  
- 若不同，因 high/low 互为反向腿，`s_reg = -s`。  
- `s_reg == +1` ⇒ `as_registered`；`s_reg == -1` ⇒ `reversed_significant`。  

不能选 (b)，否则 `id=1` 那种 low 被检、high 登记的行会判反。也不能选 (c)，那会把“registered”改成“LLM 提议方向”，名不副实。

**Q2：选 (a)。**  
14/17 行 factor 不在 `FACTOR_DIRECTION` 里 ⇒ `as_registered` / `reversed_significant` 一律 `None`。  
不拿 `factor_hypotheses.direction` 冒充登记方向；那是 LLM 提议，不是先验登记。

**Q3：选 (a)。**  
同一 factor 多行时，取 `id` 最大的那一行作为当前权威。  
若该行缺 `verdict.direction_signal`，就回 `None`，**不回退旧行**。  
`dead_factors()` 那种按 `(factor, direction)` 聚合是另一个用途；历史轨迹若要暴露，另开 API，不混进这个访问器。

**Q4：选 (a)。**  
不复算，不读历史 `test_excess` / `test_t` 去点亮 8 行。  
访问器只认 `metrics.verdict.direction_signal`；缺就是 `None`。  
“建好了 ≠ 有对象”，今天 17/17 对 `as_registered` / `reversed_significant` 都应如实零对象。  
不选 (b)，因为那是读取时二次生产，口径可能与 MC-2 落库不同源；更不选 (c)，那要写生产库。

综合落点：今天该访问器对 `as_registered` / `reversed_significant` 全 `None`；`id=1` 不判反；`accrual_quality` 只看 `id=13`；14 行无登记方向也 `None`。
