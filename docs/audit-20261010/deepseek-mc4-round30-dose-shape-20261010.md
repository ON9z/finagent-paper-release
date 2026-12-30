# DeepSeek 咨询（2026-10-10 · 第 30 轮）：Dolly 回放剂量的落地形状（`--dolly-label-tok 1210` 实测做不到）

> ⚠ 触发：用户逐字要「剂量加 `--dolly-label-tok 1210` 模式，按 token 预算选行重建并重新冻结」；
> 我按最小改动实现后**实测结构上够不到目标**（曲线阶梯+非单调，±10% 带内**无解**）⇒ 形状必须换 ⇒ 动手前问。
> ⚠ 结论**未落地** —— 本页只是提问与答复，动作另记。

## 我的提问（全文）

> ⭐ MC-4，接第 29 轮（B 臂落地形状）。这轮**更窄**：只问一件 —— **"按 token 预算选行"这个剂量口径该长什么样**。
> 
> 【A. 现状·一句话】§8.2 的 B 臂 = C0（330 行 / label_tok **6857**）逐字 + Dolly 回放。doc `:435/:455/:149`
>     三处都写「~15% **tokens**」的通用/回放切片。用户先要「17 行」，再要「26 行（真 15% tokens）」，
>     再（本轮）逐字要「加 `--dolly-label-tok 1210` 模式，**按 token 预算选行**重建并重新冻结」。
>     ⚠ B/B0 两条臂的**读数至今为零**（`arms/B`、`arms/B0` 目录不存在）⇒ 看数前改口径，合法。
> 
> 【B. 我实测到的四件事实（⛔ 全是当场量的，脚本 `logs/tmp/_mc4/_dose_curve.py`，输出可复跑）】
> 
> （1）**"行数 ⇒ token 占比"是不稳定映射，已三次实抽证明**。池 = Dolly 非 holdout 且不超 seq 的
>     **12,228 行**（15,011 里丢 89 行超长）。池 label_tok/行 = **均值 75.2 · 中位 45 · p90 172 · max 891**
>     ⇒ **重尾**。三次真抽：58 行→4135 tok（71.3/行）· 17 行→783（46.1/行）· 26 行→2049（**78.8/行**）。
>     同一目标反推行数：按 26 行那次需 15.4 行、按 17 行那次需 26.2 行 ⇒ **差 1.7×**。
> 
> （2）⭐ **我按"最小改动"做的那个模式【结构上够不到目标】**。做法：**冻结的分层抽规则一字不改**
>     （`per[c] = int(D * rows_c / N)` + 顶部补齐到 D，再对每类 `random.Random(seed).sample(...)`，
>     最后 `picked[:D]`），只把 **行数 D 由预算反解**：扫 D=1..200，取 |Σlabel_tok − 1210| 最小。
>     实测这条 **D ⇒ Σlabel_tok 曲线是【阶梯 + 非单调】的**：
>       · 单步最大跳 **+454**（D=21→996，D=22→**1450**，一步**跳过整条 ±10% 带**）；
>       · 200 个 D 里 **39 次** Σ 反而**变小**（因为每换一个 D 就是一次**全新抽样**，不是累加）；
>       · **落在 1210±10%（1089–1331）内的 D：【一个都没有】**；最接近 D=21 → 996，**差 214（17.7%）**。
>     ⇒ ⛔ 失败的不是我的扫法，是「**让行数变、抽出新样本**」这个形状**在原理上控制不了 token**。
> 
> （3）⭐ **第二件结构事实：按"行数占比"折算的 token 配额，对【长行类别】在算术上装不下**。
>     池按类别（行数 / token 总量 / 均值 tok/行）：
>       brainstorming 1762 / 137677 / 78 · classification 2134 / 77118 / **36** · closed_qa 1715 / 69361 / **40**
>       · creative_writing 693 / 132561 / **191** · general_qa 2187 / 263749 / 121 · open_qa 3737 / 239057 / 64
>     行数占比 vs token 占比差到 **2×**（classification：行 17.5% 但 token 只占 8.4%）。
>     ⇒ creative_writing 的 token 配额 = 1210 × (693/12228) = **68.5 tok**，而它**单行均值就是 191**
>     ⇒ **配额装不下哪怕一行**。（我试的"配额填"实现里，id 序那一版为它抓了**一行 399 tok**，
>     占掉总预算的 **32%**。）
> 
> （4）**B0 对照的硬约束**（⛔ 改剂量时必须保住）：B0 = 同一批 prompt、response 在同类别内**环状移位 1**
>     ⇒ B0 的 response **多重集与 B 逐字相同** ⇒ **label_tok 完全相等**（比"容差内匹配"强）。
>     实测 58/17/26 三次都是 `B == B0`（如 26 行 = 2049 = 2049）。任何新选行规则都必须保住这条。
> 
> 【C. 我试过的候选（⛔ 若全错请直接给第四条）】
> 
> · **C1 保冻结规则、D 反解** = 上面 (2)。**实测不可行**（±17.7% 是做不到的下限）。⛔ 我不打算用它。
> · **C2 改成"按 token 配额分层填"**：把 1210 tok 按【行数占比】分给六类，类内按预注册顺序
>   （id 序 或 seed 洗牌序）累加直到该类配额，得到 corpus。实测：**id 序 → 1164 tok（差 −46，3.8%）· 26 行**；
>   **seed 洗牌序 → 791 tok（差 −419，32%）· 19 行**（洗牌序一撞到长行就提前停）。⚠ 但 (3) 说它的配额形状本身有问题。
> · **C3 改成"按 token 质量占比分层填"**：配额 ∝ 各类别的 **token 总量占比**（brainstorming 15.0% ·
>   classification 8.4% · closed_qa 7.5% · creative_writing 14.4% · general_qa 28.7% · open_qa 26.0%），
>   类内同 C2。⚠ 我没有实测这一条。
> · **C4 接受近似**：就取"最大不超过 1210 的那个 D"（= D=21 / 996 tok = C0 的 **14.5%**）。
>   ⚠ 巧合：这个数恰好贴合 **"回放占 MC-4 部分的 15%"** 这一读法（15% × 6857 = **1029**）。
> 
> 【D. 我自己的怀疑（请逐条裁或推翻）】
> 
> · **D1 目标数本身可能有两读**：doc 的 "~15% tokens" 是 ⒜ 占**总**混合语料 15% ⇒ 回放 = 1210
>   （用户给的正是 1210）· 还是 ⒝ 占 **MC-4 部分** 15% ⇒ 回放 = **1029**？两读差 18%。
> · **D2 "token 精确"未必是"更好"**：池重尾 ⇒ 在 ~1200 tok 这个**小**预算上，精确 = 让 1–2 行巨长的样本
>   支配整个回放切片（C2 实测：1 行 399 tok = 预算的 32%）。⚠ 这看起来像"把剂量做准了、把**多样性**做没了"。
> · **D3 会不会我把问题搞复杂了**：也许正解是**放弃"行数"这个旋钮**，直接把剂量定义成
>   「一个**固定的、预注册的** 1210-token 切片」并让它**与类别分布无关**（例如全池按 id 序累加到 1210），
>   只用一条规则、无配额、无扫描。
> 
> ════ 请逐条裁（⛔ 别顺着我；宁可说"你问错了"）════
> 
> 【Q1】**该用哪个形状？** 请点名 C1–C4 之一，或给第四条，并给**可执行判据**（⛔ 不要说"看情况"、
>       ⛔ 不要"两种都行"）。判据请写成：给定池 + seed ⇒ 唯一的行集合。
> 【Q2】目标数：**1210 还是 1029**？判据 = 你按 doc 三处原文（`~15% tokens` / `~15% 通用指令回放` /
>       `B（通用/回放切片 ~15%）`）判它相对**什么**取 15%。若你认为两读都不对，请给正确分母。
> 【Q3】D2 的反问：在 ~1200 tok 的小预算 + 重尾池下，**"token 精确"和"类别多样"哪个该优先**？
>       若你选精确，请给一条**防"单行吃掉 1/3 预算"的上限**（并说它与"精确"冲突时怎么办）。
> 【Q4】这套改动要在**读数仍为零**时重新冻结计划并换旁挂哈希。请明说：**除了重新冻结，还必须同时改什么**
>       （例如 doc 是否要标"行数口径已作废"、B0 配对断言要不要加一条、要不要把三次行数冻结写进 prior_freezes）？
> 【Q5】⚠ 什么观察能证明**"费这个劲把剂量做到 token 精确"这件事本身就是错的**？给**可观测信号**。
> 
> ════ 共同约束 ════
> · ⛔ 不接受「要天天盯」·⛔ 不接受「靠人自觉」·⛔ 不许静默降级 ·⛔ 不许造数。
> · 可引用反制：「可见的阈值会被优化掉」·「代理量当锚点会双向错」·「半个修复比没有修复更误导」·
>   「判据的粒度不得粗于事实的粒度」·「优化类任务没有『完成』，只有『停止』」·
>   「在变化前后读数相同的证据，判不了这次变化」·「一条不在自动通路上的断言 = 不存在」·
>   「照你看见过的那一次失败造的守卫，只在那个方向上有效」·「先读它自己声明的规矩，再下断言」。

### 结论（`content`）

【总判】  
Q1：不选 C1–C4。给 **C5 = D3 的硬化版**：取消“行数”旋钮，取消类别配额，改成 **token 预算上限 + 单行上限 + 全局确定性选行**。  
Q2：**1210**。分母是 B 臂总 token = C0 + 回放：`r/(6857+r)=0.15 ⇒ r=1210`。1029 是 `15%×6857`，即“回放 : C0 = 15:100”，不是“回放占 B 臂 15%”。  
Q3：**单行上限/防支配优先于 token 精确**。不追精确 1210；精确会在大重尾小预算下把 1 行变成 1/3 预算。  
Q4：重新冻结之外，必须同时改 doc、CLI/config、旁挂哈希、B0 构造与断言、prior_freezes、CI 测试。  
Q5：只有 B/B0 读数非零后才有判据。若同 `label_tok` 不同单行分布导致下游差大于剂量差，则“token 精确”本身是错的代理。

---

## Q1：该用哪个形状？——C5，不是 C1–C4

**点名：C5。**  
它的形状是：

> 给定池 + seed，先过滤掉单行超过 `R=121` 的行；按 `sha256(seed:row_id)` 全局排序；从头贪心取行，只当 `sum + row.label_tok <= 1210` 时收入；直到取完。最终实际 `label_tok = sum`。行数、类别分布都是输出，不是输入。

伪代码：

```text
T = 1210
R = 121                         # 10% * T，防单行吃掉 >10% 预算
eligible = rows where label_tok <= R
order = sort(eligible, by sha256(f"{seed}:{row_id}"), then row_id)
S = []
sum = 0
for r in order:
    if sum + r.label_tok <= T:
        S.append(r)
        sum += r.label_tok
    if sum == T:
        break
if sum < T - R:                 # < 1089
    abort freeze                # 不许静默降级
```

可执行判据：  
**给定池、seed、T=1210、R=121，`S` 唯一。**  
`S` 的 `label_tok` 落在 `[1089, 1210]`。若达不到下界，冻结失败，不换规则、不补行、不手调。

为什么不是 C1–C4：

- **C1**：已实测结构性失败。让 D 变就是重新抽样，D→Σlabel_tok 阶梯 + 非单调，不能控 token。
- **C2**：按行数占比分 token 配额，形状本身错。classification 行占 17.5% 但 token 只占 8.4%；creative_writing 会被压到装不下一行。
- **C3**：比 C2 对，但仍是“类别 token 配额”硬目标。creative_writing 的 token-mass 配额约 `1210×132561/919523≈174.4 tok`，仍低于其均值 191；每类非空就要 overshoot，允许 overshoot 又控不住总预算。不要把它当硬约束。
- **C4**：996 是 C1 扫描的产物，不是 token 预算规则；相对 1210 差 17.7%，不采纳。只有当你确认目标其实是 1029，C4 才接近，但 Q2 已判 1210。

---

## Q2：目标数 1210 还是 1029？——1210

按 doc 三处语义：  
`~15% tokens` / `~15% 通用指令回放` / `B（通用/回放切片 ~15%）`  
这里“切片”是 B 臂的组成部分，所以 15% 应相对 **B 臂总 token**，不是相对 C0。

设回放 token 为 `r`：

```text
r / (6857 + r) = 0.15
r = 0.15 * 6857 / 0.85 = 1210.06
```

所以取 **1210**。  
`1210 / (6857 + 1210) = 15.0%`。  
而 `1029 = 0.15 × 6857`，对应的是“回放是 C0 的 15%”，不是“回放切片占 B 的 15%”。doc 三处没有写“占 C0 15%”，所以 1029 不成立。

除非原文明确有“相对 C0 / 占 MC-4 部分”的字样，否则分母是 `C0 + replay`，答 1210。

---

## Q3：token 精确 vs 类别多样？——防单行支配优先

在 ~1200 tok 小预算 + 重尾池下，**不要追 token 精确相等**。  
优先级应是：

1. **单行不得吃掉 >10% 预算**：`R=121`。
2. **总预算不得超 1210**：贪心只加 fit 的行。
3. **实际和记录为输出**：允许 `[1089,1210]`。
4. 类别配额不进选行规则；类别分布是诊断量，不是约束。

若“精确 1210”与 `R=121` 冲突：  
**保 R，放弃精确。**  
例如为了硬凑 1210 必须加入一行 399 tok，那就不要它。加入后单行占 32%，这就是 D2 说的“剂量准了，多样性没了”。  
若最终 `<1089`，冻结失败，不许静默接受。

如果你坚持要类别覆盖，最多加一条“每类至少 1 行”的 floor，但它必须写在自动选行器里，且必须允许该行超过类配额。不要做 token-mass 类别硬配额。

---

## Q4：重新冻结之外还必须同时改什么？

必须同时改，不然就是半个修复：

1. **doc 作废行数口径**  
   在 §8.2、`:435/:455/:149` 明确写：  
   - Dolly 回放剂量由 `label_tok` 预算定义，不由行数定义；  
   - 行数只是输出；  
   - 旧“17 行 / 26 行 / 58 行”不是剂量口径；  
   - 目标公式：`r/(6857+r)=0.15 ⇒ r=1210`；  
   - 新规则：`T=1210, R=121, sha256-greedy-under-v1`。

2. **CLI/config 硬改**  
   - 启用 `--dolly-label-tok 1210`；  
   - 增加 `--dolly-token-rule sha256-greedy-under-v1`；  
   - 增加 `--dolly-row-cap 121`；  
   - `--dolly-rows` 若用于 B，直接 fail，不许静默覆盖。

3. **旁挂哈希重算**  
   B/B0 旧哈希作废。新哈希必须包含：  
   `T=1210`、`R=121`、seed、规则版本、池过滤条件、选中 row_id 列表、实际 `label_tok`。  
   因为 B/B0 读数仍为零，现在改是合法冻结，不是事后挑数。

4. **B0 构造与断言必须改**  
   B0 的“同类别环状移位”必须解释为：  
   **在 B 已选中的同类别行列表内移位**，不是在全池同类别内移位。  
   否则任意子集都会破坏 response 多重集等价。  
   自动断言至少包括：  
   - prompt 多重集相同；  
   - response 多重集逐字相同；  
   - `label_tok(B) == label_tok(B0)`；  
   - 每行 token 长度多重集相同。  
   一条不在 CI/自动通路上的断言 = 不存在。

5. **prior_freezes 要写**  
   把三次行数冻结写进去，状态标 `superseded_before_readout`：  
   - 58 行 → 4135 tok  
   - 17 行 → 783 tok  
   - 26 行 → 2049 tok  
   理由：行数→token 映射不稳定；C1 已实测不可行。  
   再加本轮 token-budget freeze 作为新 active freeze。

6. **测试必须进自动通路**  
   - 给定固定池 + seed，选中 row_id 集合唯一；  
   - 单行 `<=121`；  
   - `1089 <= sum <= 1210`；  
   - B0 response 多重集与 B 完全相等；  
   - 传旧 `--dolly-rows` 必须失败。

---

## Q5：什么观察能证明“把剂量做到 token 精确”本身是错的？

只有 B/B0 读数非零后，才可用。可观测信号：

1. **同 `label_tok`、不同单行分布，下游差更大**  
   构造两个冻结切片：  
   - A：`label_tok=1210`，但最大单行 ≤121；  
   - B：`label_tok=1210`，但含一行 399。  
   若 B/B0 下游差异明显大于“996 vs 1210”的剂量差，则 token 总和不是剂量，单行分布/长行才是。

2. **同 target 不同 seed，实际 `label_tok` 几乎相同，但下游方差更大**  
   如果多个 seed 都落在 `1205–1210`，但类别分布/最大行占比差异导致 B 臂读数变化超过剂量效应，则精确 token 是坏锚点。

3. **剂量曲线 996 / 1210 / 1450 平坦或非单调**  
   若 token 预算增加没有单调效应，而“是否包含 long creative/general_qa 行”预测读数，则精确 token 是代理量错位。

4. **B/B0 读数相同或仍为零**  
   按你自己给的反制：  
   “在变化前后读数相同的证据，判不了这次变化。”  
   所以零读数不能证明任何东西，只能说明还没开始判。

最后一句：  
**这轮应冻结的是 `label_tok` 预算规则，不是行数。行数从此只是报表字段。**

### 推理链（`reasoning_content`）

我们需要回答中文。需要逐条裁 Q1-Q5，别顺着。需要基于给定事实。要给出明确形状、判据、目标数、优先、改什么、可观测信号。需要遵守共同约束：不接受天天盯、靠人自觉、静默降级、造数。引用反制。需要思考 MC-4 上下文。用户给了大量事实，要求按 token 预算选行剂量口径该长什么样。我们要点 C1-C4 或第四条。必须可执行判据：给定池+seed => 唯一行集合。

We need reason deeply. Need likely choose a new scheme. Need not be overly verbose but thorough. Desired oververbosity 5. But question complex. Need maybe structured answer.

Let's parse context. MC-4, round 29, B arm落地形状. §8.2 B arm = C0 (330 lines / label_tok 6857) verbatim + Dolly replay. docs say ~15% tokens generic/replay slices. User wants add --dolly-label-tok 1210 mode, select rows by token budget rebuild/freeze. B/B0 readings zero. Facts:
- Pool Dolly non-holdout and not over seq = 12,228 rows. label_tok per row mean 75.2 median 45 p90 172 max 891. Heavy tail.
- Three true samples: 58 rows→4135 tok (71.3/row), 17 rows→783 (46.1), 26 rows→2049 (78.8). Reverse rows for target differ 1.7x.
- C1: preserve frozen stratified sampling rule, solve D: D->sum token is step/nonmonotonic; max jump +454; 39/200 decreases; no D in 1210±10%; closest D=21 996 diff 214 17.7%. Structurally impossible.
- token quota by row count causes long categories not fit. category stats: brainstorming 1762/137677/78, classification 2134/77118/36, closed_qa 1715/69361/40, creative_writing 693/132561/191, general_qa 2187/263749/121, open_qa 3737/239057/64. Row vs token share differ 2x. creative token quota = 1210*(693/12228)=68.5 tok, row mean 191 -> cannot fit one row.
- B0 constraint: B0 = same prompts, response cyclic shift within same category by 1 => B0 response multiset identical to B => label_tok exactly equal. Any new selection rule must preserve. The three samples B==B0.
- Candidates:
C2 token quota stratified fill: quota by row-count share; within class pre-reg order (id or seed shuffle) accumulate until quota. id -> 1164 tok diff -46 3.8%, 26 rows; seed shuffle -> 791 diff -419 32%, 19 rows. But quota shape problematic.
C3 token mass share quotas, within same. Not tested.
C4 accept approximate: max not exceed 1210 D=21/996 = 14.5% C0. Coincides with 15% of MC-4 part: 15%*6857=1029.

Doubts:
D1 target read: doc "~15% tokens" is (a) of total mixed corpus 15% => replay=1210 (user given 1210), or (b) of MC-4 part 15% => replay=1029? diff 18%.
D2 token exact may not be better due heavy tail. D3 maybe abandon row count knob, define dose as fixed pre-registered 1210-token slice independent of class distribution (e.g., all pool by id order until 1210), one rule no quota no scan.

Need answer. Need decide. Let's consider what's correct.

We need infer doc三处原文: `~15% tokens`, `~15% 通用指令回放`, `B（通用/回放切片 ~15%）`. They all say ~15% generic/replay slice. Context §8.2 B arm = C0 (330 lines / label_tok 6857) verbatim + Dolly replay. MC-4? Let's reconstruct. Maybe training mixture: C0 is something? B arm = C0 verbatim + Dolly replay. doc says ~15% tokens generic/replay slice. C0 label_tok 6857. If B = C0 + Dolly replay, and Dolly replay is generic/replay slice ~15%? The user says "doc :435/:455/:149 三处都写「~15% tokens」的通用/回放切片." Could mean Dolly replay slice should be ~15% of the total mixture? If C0 6857 tokens, then 15% of MC-4 part = 1029; total mixture = C0 + replay = 6857 + 1210 = 8067, replay share = 15.0%. Ah! 1210 / (6857+1210) = 1210/8067 = 15.0%. 1029 / (6857+1029)=1029/7886=13.05%. User says "user first wants 17 rows, then 26 rows (真 15% tokens), then this round asks --dolly-label-tok 1210". So they already computed 1210 likely as 15% of total including replay: x/(6857+x)=0.15 => x = 0.15*6857/0.85 = 1210.0. Yes 1210 = 15% of total mixture (C0 + Dolly replay), i.e., replay is 17.65% of C0? Let's compute: 1210 / 6857 = 17.65%; 1210/(6857+1210)=15.0%. Doc says "通用/回放切片 ~15%" likely of total mixture, not of MC-4 part. If "占 MC-4 部分的 15%" would be weird: MC-4 part? C0 is MC-4? Dolly replay is not MC-4? "回放占 MC-4 部分的 15%" = 1029. But if doc says "B（通用/回放切片 ~15%）" and B arm = C0 + replay, then B's replay slice ~15% of B? Usually "B（通用/回放切片 ~15%）" means B has generic/replay slice ~15% of B. So 1210 is correct. Q2: choose 1210. Need justify denominator = C0 label_tok + replay label_tok (total B arm training tokens), not C0 alone. Because "15% tokens" with replay slice percentage in mixture: x/(C0+x)=0.15. Given C0=6857 => x=1210. If it were of C0, doc would say "C0 的 15%" or "MC-4 部分的 15%". Also user already gave 1210; doc three phrases not specify denominator, but "切片 ~15%" in a mixture means share of mixture. Need mention if want strict: 1210 is 15.0% of 8067; 1029 is 13.0% of B if chosen, and 15.0% of C0. Which reading matches "通用/回放切片 ~15%"? The slice is component, so share of total. Thus Q2: 1210. Need maybe caveat: if doc explicitly says "占总混合语料" vs "占 MC-4 部分"? The user says first read maybe total mixed corpus 15% => replay=1210. Actually x/(C0+x)=15% gives 1210; x=15%*C0 gives 1029. Wait "占 MC-4 部分 15%" => 1029. "占 C0 部分 15%" => 1029. "总混合语料 15%" => 1210 if total includes x. Yes.

Q1: Which shape? Need evaluate C1-C4 and propose fourth. We need decide.

C1 impossible.
C2 uses row-count share quotas, but fact (3) shows quotas for long classes too small. C2 id order achieved 1164 close but arbitrary. Not good.
C3 uses token mass share quotas. But we need think. If quota by token mass share, then category token quotas sum to 1210. Within each class, accumulate until quota. For creative_writing token quota = 1210 * 132561 / total tokens? Need total tokens sum. Let's compute total tokens: 137677+77118+69361+132561+263749+239057 = let's sum: 137677+77118=214795; +69361=284156; +132561=416717; +263749=680466; +239057=919523. Total label_tok pool = 919,523. Creative token quota = 1210 * 132561/919523 = 174.4 tok. Still less than one row mean 191, but maybe can fit one row? Since median maybe lower? creative_writing 693 rows, mean 191; many rows >174. Quota cannot fill exactly with one row? If within class accumulate until quota, if first row > quota, you either exceed or skip? If "until quota" maybe include first row and exceed. Need handle. C3 quota for creative 174 tok; if use id order, might pick one row maybe 100? If seed shuffle, might pick >174. But the structural issue less severe than row-count quotas? Fact (3) says row-count quota for creative = 68.5 tok, impossible. Token-mass quota = 174.4, still often less than mean. But if selection per class stops before exceeding quota, creative may get zero tokens, violating category coverage. If includes one row, it may exceed quota. This is the fundamental issue: with small budget and heavy tails, exact category token quotas cannot ensure nonempty each category and exact total. We need a shape that handles heavy tail and B0 exact equality.

D3 suggests fixed pre-registered 1210-token slice independent of category distribution (e.g., all pool by id order accumulate to 1210). This is simple, deterministic, token exact (up to row overshoot if not exact; if need exactly 1210 impossible with indivisible rows unless use row-level label_tok can sum exactly maybe not). But if all pool by id order, category distribution arbitrary; may not represent categories. But maybe dose question only about generic/replay slice, not category distribution; Dolly pool itself is generic. Category diversity might not be required? However B0 pairing: B0 = same prompts, response cyclic shift within same category. If B selection includes rows from categories? B0 needs same prompts and response multiset. Any selected rows can be paired with shifted responses within same category, as long as for each selected row there is a shifted row in selected set? Wait B0 definition: B0 = same batch prompts, response in same category cyclic shift by 1. To construct B0, for each selected row (prompt from original, response from next row in same category), if B's selected rows are arbitrary subset, we need the next row's response. The response multiset of B0 equals response multiset of B only if the set of selected rows is closed under cyclic shift? Let's analyze. They say "B0 = 同一批 prompt、response 在同类别内环状移位 1 ⇒ B0 的 response 多重集与 B 逐字相同 ⇒ label_tok 完全相等." This is true if B selection is a set of complete categories? Wait if B has selected rows indices S. B0 for each prompt i in S uses response from i+1 mod n_c (within category). The multiset of responses in B0 is {response(i+1): i in S}. The multiset of responses in B is {response(i): i in S}. These are equal iff S is invariant under shift? Actually if S is any subset, shifting indices maps S to S+1. Multiset of responses over S+1 equals responses over S only if S+1 = S as multiset? For arbitrary S, not equal. Example category has 3 rows, S={1}. B response r1, B0 response r2, not equal. So to preserve B==B0 label_tok, B must select entire categories? Or selection must be closed under the cyclic shift. They stated "实测 58/17/26 三次都是 B == B0" maybe because their selection within each category is something? Wait if B selected rows by stratified sample, B0 uses same prompts and shifted responses. The response multiset equality is not generally true unless selected rows per category is all rows? Let's check: If B selection S_c per category. B0 response multiset = {resp_i+1 for i in S_c}. B response multiset = {resp_i for i in S_c}. For equality of multiset of label_tok (not exact responses?) They said label_tok equal. Label_tok equality requires sum of token lengths of responses over S_c equals sum over S_c+1. This is not generally true for arbitrary subset, but for a cyclic shift of entire category, if S_c is all rows, yes. If S_c is not invariant, generally not equal. But they claim three samples B == B0. How? Perhaps B0 uses "response in same category cyclic shift by 1" for each selected prompt, but then B0's set of responses may be a permutation of B's responses if B selection S_c is also shifted? Wait if B has selected prompts S_c, B0 has same prompts S_c but responses from next row. The multiset of B0 responses is shift(S_c). For it to equal shift? It equals B responses if shift(S_c)=S_c as multiset. This is not true for small random sample generally. But maybe B0 construction is: take B's selected rows, and for each category, shift responses among selected rows? "同类别内环状移位 1" could mean within the selected set? If B has selected rows per category, B0 uses same prompts but response assigned from next selected row in that category (cyclic among selected), so response multiset exactly same. Ah yes. Then any selection works, as long as at least one row per category? If category has selected count m, cyclic shift within selected rows preserves multiset. If m=0 no issue. If m=1, shift maps response to itself, also preserves. So B0 can be built after selection, independent. The hard constraint: any new selection rule must allow B0 to be constructed by cyclic shift within selected rows per category. That is always possible if B0 construction uses selected set, not full category. But maybe original B0 definition used full category? The user says "response 在同类别内环状移位 1" not "在选中集合内". But then equality only if full category or specially chosen. They emphasize "B0 = 同一批 prompt、response 在同类别内环状移位 1 ⇒ B0 的 response 多重集与 B 逐字相同". This implies they define shift within the selected batch's same-category rows, not full category. So any selection rule that preserves per-category grouping works. If we choose all-pool by id order, categories may have counts; B0 can shift within selected rows of each category. So constraint is just: selection must be deterministic and produce per-category selected lists; B0 is generated by cyclic shift within those lists, not by resampling. Alternatively, if B0 uses full-category next row, then selected set must be all rows? But then impossible with token budget. They say three samples B==B0, so likely B0 generated from selected rows. We need mention: new rule can be any, but B0 construction must explicitly be "within B's selected rows per category", and assert multiset equality; do not use full-pool neighbor. This is a crucial Q4 change: update B0 pairing assertion/implementation.

Now shape. We need choose C1-C4 or fourth. Let's reason from requirements.

We need "按 token 预算选行" dose口径. The goal: define B arm = C0 verbatim + Dolly replay slice with label_tok target ~15% of total B (1210). Need selection rule deterministic: given pool+seed => unique row set. Need handle heavy tail, avoid single long row dominating, maintain category diversity maybe, exact token? Need B0 equality.

C1 no.
C2 no due row-count quota.
C3 maybe better than C2 but still quota issue. Could fix by token quotas and per-category max cap? But exact token across categories with heavy tails is tricky. Need maybe use "token-budgeted stratified reservoir" with quotas and caps. But Q1 wants one shape. D3 suggests all-pool id order. But does that satisfy diversity? If no category diversity requirement, it's simplest. However user has category distribution data; likely they care about B arm matching Dolly category distribution? The doc says "通用/回放切片" maybe Dolly replay should be representative of Dolly. C3 token mass share would match token distribution of Dolly. But with 1210 tokens, exact representation across six categories is statistically impossible due to heavy tails: some categories have low mean? Wait token mass share quotas: classification 8.4% = 101.6 tokens, closed_qa 7.5%=90.8, brainstorming 15%=181.5, creative 14.4%=174.4, general 28.7%=347.3, open 26%=314.6. These are all at least ~90 tokens. Row means: classification 36, closed_qa 40, brainstorming 78, creative 191, general 121, open 64. For long-mean creative quota 174 < mean 191, but maybe can select one row around 174. For general 347 can select 2-3 rows. So C3 is feasible to have nonempty all categories if we allow overshoot per category? But exact total 1210? You can choose rows within each category to approximate quotas. But exact sum might not be exactly 1210. The user asks "token 预算选行" maybe not necessarily exact sum? They want `--dolly-label-tok 1210` mode, target budget. Could be "accumulate until reaching at least budget"? Need define.

Alternative fourth: "预算制、按 token 质量分层、类内确定性排序、类间带上下限，最后用最小超预算/欠预算的裁剪？" Need deterministic unique row set.

Let's think of robust algorithm for small token budget with heavy tails and diversity. We want B0 exact label_tok equality. We can select rows by deterministic rule. Need maybe not exact 1210 because rows indivisible. But can define dose as "first time cumulative label_tok >= target" then record actual label_tok, not force exact. However user wants token precise. But fact D2 says exact may harm diversity. Need answer Q3: in small budget + heavy tail, which priority? I think "类别多样" should be primary, token exact secondary? But the question says "按 token 预算选行" dose. If exact token is the goal, heavy tail makes it undesirable. We need decide.

Common constraint: "判据的粒度不得粗于事实的粒度" - if token budget target is 1210 but rows are indivisible and heavy tail, exact token is not a natural granularity. Need define dose by token budget as a threshold with overshoot cap? Maybe choose row set by "token-budgeted deterministic sample with per-row cap and category coverage". But if exact conflicts with diversity, we must not silently degrade. Need explicit rule.

Let's consider Q5: observable signal proving this effort is wrong. Maybe if different seeds/orderings produce wildly different category composition/token concentration while same label_tok, then token-exact dose is not controlling what matters. Or if B0/B readout shows no difference despite token difference? The constraint says "在变化前后读数相同的证据，判不了这次变化" meaning zero readings cannot validate. But Q5 asks what observation can prove "费这个劲把剂量做到 token 精确" is wrong. Signals:
- At target ~1210, across seeds/orders, one or two rows account for >50% of label_tok, and category coverage is zero for some categories in >X% of selections. Then exact token is optimizing a summary that hides collapse in effective sample size.
- Downstream metrics (e.g., replay efficacy) are flat or non-monotonic over actual label_tok range that includes same token totals but different composition; if 996 vs 1210 vs 1450 produce indistinguishable B-axis readouts (but need readings nonzero). But zero readings cannot judge.
- If the selected set's token count can be exactly matched by many different sets with disjoint categories, and their eval differences are larger than dose differences, then token count is not the causal variable.
- If B0 pairing equality holds but B/B0 readouts equal by construction? Hmm.

Need answer Q4: Besides re-freezing, what must change simultaneously:
- Mark doc row-count口径作废: §8.2 / :435/:455/:149 should state "Dolly replay dose is defined by label_tok budget, not row count; row counts are outputs."
- Update CLI: `--dolly-label-tok 1210` (target) and maybe `--dolly-token-rule` + seed; remove/disable `--dolly-rows` for B? Or if keep, mark deprecated and fail if both set? Need no silent downgrade. If old row-count configs exist, fail fast.
- Update frozen hash/manifest: new旁挂哈希 for selection rule including algorithm version, target, seed, pool filter, sort key, category quota/cap. Re-freeze B/B0 before any reads. Since readings zero, can do.
- B0 pairing assertion: change to assert B0 response multiset equals B's response multiset exactly (same label_tok, same per-row tokens multiset) when constructed by cyclic shift within B's selected rows per category. If any category has zero selected rows? Then okay. If using category quotas, ensure nonempty categories. Also assert prompt multiset same, only response source shifted. And assert no row crosses category in shift.
- Add prior_freezes entry for three row-count attempts? The question: "要不要把三次行数冻结写进 prior_freezes?" I think yes, record them as invalidated/deprecated with reason (row-count mapping unstable, C1 impossible). But not as active prior? "prior_freezes" likely records previous freeze events. Should include: freeze attempts with row counts 58/17/26 and their label_tok, status "superseded before any readout; row-count口径作废". This prevents someone resurrecting them and provides audit. But don't use as evidence. Also include the sample facts? Maybe yes.
- Update arm registry: B and B0 hashes change; keep old hashes as dead/never-run? Since zero readings, no need rerun old.
- Update tests: automated test that given pool+seed returns exact expected row IDs; assert sum label_tok within specified threshold/cap; assert B0 equality; assert no single row > cap if cap; assert category coverage if required. Must be in automatic path (not manual).
- Update doc denominators: define 1210 as x/(6857+x)=15%; if any doc says "15% of C0" correct. Add formula.
- If choose C3 or fourth, update category quota formula.

Now Q1 shape. Need pick one. Let's design a fourth. What would be robust and executable? We can propose C3 modified? User asks "若全错请直接给第四条". We can propose "C5: Token-mass stratified deterministic fill with per-category floors/caps and exact budget as threshold, not row count; final selection by one deterministic priority queue under token-mass quotas, with hard per-row cap? But hard per-row cap may conflict with exact. Need specify.

Let's define a clear algorithm. Need given pool+seed => unique row set.

We need decide target 1210. Need category diversity? D2 asks priority. I lean: In ~1200 tok heavy-tail pool, category diversity should be primary; token exact should be a band, not exact point. But Q1 asks dose by token budget; can define "target budget 1210, accept ±10% band? But user earlier tried D within 1210±10%, none. If we change selection, can hit band. Need avoid exact row token sum? We can select rows until cumulative label_tok >= 1210? Then actual may overshoot by at most max row 891, terrible. Better use per-category quotas and choose combos to approximate. But exact may be impossible; we can optimize within quotas.

Maybe propose "C5: 预注册的 token-mass 分层、类内按 seed 洗牌序，逐行累加；类配额 = 按 token 质量占比，但每个类别至少 1 行，且类内单行不得使该类超过配额 + 该类中位数的 1.5 倍? Then stop when total >= target or next row would exceed total target + overshoot cap; final trim by deterministic removal of lowest-priority row? This is complicated.

Maybe simpler: D3: abandon row count and category quotas; define dose as fixed 1210-token slice by deterministic global order (e.g., seed-shuffled pool), accumulate until >=1210, then if overshoot > cap, skip? But skipping breaks order. If just all pool by id order, it's unique. But category distribution arbitrary; could be all one category. Dolly pool by id order might be correlated with category; maybe not representative. But the question's concern about category diversity suggests they care. Fact (3) indicates category quotas problematic. D3 asks "maybe正解是放弃行数旋钮，直接把剂量定义成固定预注册的1210-token切片并让它与类别分布无关（例如全池按id序累加到1210），只用一条规则、无配额、无扫描." Is that likely correct? Let's evaluate.

The B arm is C0 + Dolly replay. The purpose of replay is to mitigate forgetting/generic instruction following. The dose should perhaps be a token budget of generic instructions, not a representative sample of Dolly categories. If we want exactly 15% tokens, we just need 1210 tokens from Dolly; category distribution is not a required target unless doc says. The user's earlier attempts to preserve stratified category distribution caused structural failures. If the doc only says "通用/回放切片 ~15% tokens", it does not mandate Dolly category balance. So D3 might be the correct minimal fix. Choose D3 as C5? But need avoid single long row dominating? If global id order hits a 891-token row, that's 74% of budget; diversity bad. We can add a per-row cap? But D3 says no quota. Could use "global deterministic order by id, but skip rows with label_tok > cap"? That's a cap, one rule. But if cap excludes creative_writing long rows, category distribution changes. But no category quota. Need decide.

Maybe choose "C4: accept approximate max <= target" because it exactly matches "budget not exceed", simple, deterministic, preserves frozen rule? C4 uses D=21 with frozen stratified sampling? It gives 996 tok, 14.5% of C0? Wait C4: "就取最大不超过1210的那个D (= D=21 / 996 tok = C0的14.5%)". This uses C1 scan with frozen rule. It is not token exact; it's approximate. But it preserves category quotas by row-count? Actually C1 uses frozen stratified sampling rule, row counts per category proportional to D*rows_c/N. For D=21, category counts small, maybe some categories 1-6. It yielded 996 tok. It avoids new selection rule? It still selects new sample, but uses D=21. It has no D in ±10%; closest D=21 996. 996 is 14.5% of C0 (6857), 12.3% of total (6857+996). If target 1210, it's 17.7% low. Not acceptable if target is 1210. C4 only if accept approximate. User asks "该用哪个形状？" Could answer C4? But D1 target maybe 1029; then C4 D=21 996 is within 3.2% of 1029. Ah! Interesting. If target read is 1029 (15% of C0), then C4 D=21 996 is very close (diff -33, 3.2%). The user noted coincidence. Maybe the correct target is 1029, and C1 C4 is acceptable. But Q2 asks decide 1210 or 1029. Let's re-evaluate doc phrases.

They said doc `:435/:455/:149` three places: 「~15% **tokens**」的通用/回放切片. "B 臂 = C0（330 行 / label_tok 6857）逐字 + Dolly 回放。" So B arm has two parts: C0 verbatim and Dolly replay. The Dolly replay slice is "通用/回放切片 ~15%". If it's 15% of B arm total, then replay = 1210. If it's 15% of C0? That would mean replay = 15% of MC-4? But phrase "通用/回放切片 ~15%" likely describes the slice's proportion in B. In mixture training, an arm B might be C0 plus generic/replay slice at 15%. Usually if you have an arm with "replay 15%", it means 15% of the training mixture is replay. So 1210. The user says "用户先要「17 行」，再要「26 行（真 15% tokens）」" Wait 26 rows -> 2049 tok. 2049/(6857+2049)=23.0%, not 15%. 2049/6857=29.9%. How is 26 rows "真 15% tokens"? Hmm let's compute: Maybe C0 label_tok is not 6857? They say §8.2 B arm = C0 (330 rows / label_tok 6857) verbatim + Dolly replay. doc three places write ~15% tokens generic/replay slice. User first wants "17行", then "26行（真15% tokens）". 26 rows yielded 2049 tok. 15% of what is 2049? 2049 / 0.15 = 13,660. That could be total mixed corpus? C0 6857 + replay 2049 = 8906, not 13,660. 2049 / 6857 = 29.9%. 17 rows 783; 783/6857=11.4%; 783/(6857+783)=10.2%. 26 rows 2049; 2049/(6857+2049)=23.0%. Hmm maybe "26 行（真 15% tokens）" refers to 15% of Dolly pool? 26 rows *? No. Let's recalc: Pool 12,228 rows, total label_tok 919,523. 15% of pool tokens = 137,928. Not 2049. Maybe "真 15% tokens" of something else? Wait C0 is 330 lines / label_tok 6857. 15% of C0 = 1028.55. 26 rows=2049, not. 15% of total if total includes C0 and replay? If replay = 2049, total = 8906, share = 23.0%. Not 15. If target 1210, 26 rows is 69% over. Maybe the "26行" was from a previous attempt to get 15% of something else? User says "用户先要「17 行」，再要「26 行（真 15% tokens）」" Maybe 17 rows -> 783, 26 rows -> 2049. 2049 is 15% of 13,660. What is 13,660? Maybe C0 is 330 lines, label_tok 6857; Dolly replay target 15% of **total training tokens across all arms?** Not enough info. But then current user asks add `--dolly-label-tok 1210` mode. So they already corrected to 1210. Why 1210? 1210/(6857+1210)=15.0%. So yes.

But wait 26 rows 2049: 2049/(6857+2049)=23.0%; 2049/(6857)=29.9%. How could that be "真 15% tokens"? Maybe C0 label_tok is actually 13,660? No they explicitly C0 6857. Maybe 26 rows target was 15% of **Dolly pool after some filter**? 15% of 13,660. Not.

Maybe there's a typo? Let's not dwell.

D1: doc says "~15% tokens" maybe relative to **C0?** If replay should be 15% of C0, then 1029. But then why 1210? Because if you want replay to be 15% of total, you need 1210. The user says "用户给的正是 1210". They ask judge relative to什么. Need infer from doc phrases. "~15% 通用指令回放" "B（通用/回放切片 ~15%）". In B arm, the slice is a component. Typically "B（通用/回放切片 ~15%）" means B consists of 85% C0 and 15% replay. So replay is 15% of B. Thus 1210. If it meant 15% of C0, the parenthetical would be "C0 的 15%" not "B 的 15%". So Q2 answer 1210. Need mention 1029 is 15% of C0 alone, i.e., replay:C0 = 15:100, not slice share in B. The doc's denominator is total B tokens (C0 + replay). Since C0=6857, solve r/(6857+r)=0.15 → r=1210.0. If doc actually said "相对于 C0" then 1029, but三处原文不支持. So Q2: 1210.

Now Q1 with target 1210. C4 D=21 gives 996, too low. C2 id gives 1164 (diff -46, 3.8%) 26 rows. C3 might get closer. But C2's quota shape problematic. Could we use C3 token-mass quotas and deterministic fill to get near 1210? Let's simulate mentally. Token-mass quotas per category as above. Within category, deterministic id order or seed shuffle. Need accumulate until quota. If we include rows while cumulative <= quota, then sum maybe less; if next row would exceed, stop. That gives under quotas per category. Total could be below 1210 by up to sum of next row lengths. But maybe close. If instead fill until >= quota, total may exceed. We can choose rule: for each category, take rows in order until adding next row would exceed quota; stop. Then total ≤1210. But many categories may have unused quota due to indivisible rows. For example classification quota 101.6, rows mean 36, can fill ~3 rows sum 108 maybe exceed; stop at 72? Actually if next row 36, 3 rows=108 >101.6, take 2 rows=72, leaving 29.6. closed_qa quota 90.8, mean 40, take 2 rows=80, leaving 10.8. brainstorming quota 181.5, mean 78, take 2 rows=156 or 3=234 >; leave 25.5. creative quota 174.4, mean 191: if first row <174, take one; if >174, take none? That yields 0 or ~150. general quota 347.3, mean 121, take 2 rows=242 or 3=363 >; leave 105. open quota 314.6, mean 64, take 4 rows=256 or 5=320 >; leave 58. Total under could be ~200-300. Not exact. If allow overshoot per category by one row, total may exceed by similar. Could then adjust globally.

Maybe better algorithm: Since target 1210 is small, we can solve exact/optimal selection with constraints: deterministic pre-registered objective and tie-break. Given pool+seed, choose row set S such that |sum label_tok - 1210| minimized, subject to category diversity (e.g., at least one row from each category if possible) and per-row cap? But user earlier tried scanning D with frozen rule; that was nonmonotonic because new sample each D. We can instead optimize over row subsets? That's combinatorial. But with pre-registered deterministic algorithm, we can do greedy: Start with one row per category (deterministic smallest? or seed-shuffled first). Then fill remaining budget by adding rows in global deterministic order, skipping rows > remaining? This is simple and controls diversity. Let's design.

We need "给定池+seed => 唯一行集合". Algorithm:
1. Target T = 1210 label_tok.
2. Pool filtered, categories present.
3. Pre-registered seed creates a deterministic permutation within each category. Or use id order. Need choose one. To avoid "seed shuffle order made C2 bad", use id order? But id order may be arbitrary. Seed shuffle is more random but can hit long rows. Id order is deterministic but may not be random. For scientific pairing, a fixed seed order is okay if pre-registered. But C2 seed shuffle got 791 due to long rows? Wait C2 seed shuffle within class quotas by row count; it stopped when hitting long rows. If using token-mass quotas and allow skip rows that would exceed remaining? Hmm.
4. Category floors: take the first row from each category in deterministic order (e.g., by seed-shuffled order) to ensure diversity. That uses 6 rows, maybe ~? If first row can be long, total might already exceed 1210? Max 891, six rows could be >1210. Need cap? If a category's first row is 891, taking it uses 74% budget. D2 concern. We can set per-row cap C, e.g., cap = min(200? or T/6? maybe 200). But if we cap, we may skip many long rows. Is that acceptable? Dolly replay should be generic; excluding very long rows reduces dose of long-form instructions. But if target is token budget, long rows are efficient. However D2 says diversity. Need balance.

Maybe define per-row cap = 15% of target? T=1210, 15% = 181.5. This is exactly creative mean. If cap 181, we exclude rows >181. Pool p90=172, so cap 200 excludes ~10% long rows. This prevents single row >1/6 budget. But it biases against long-form categories. But category floors can still include one creative row ≤181. The max row 891 excluded. This is a clear rule. Then fill remaining budget by global deterministic order among eligible rows, maybe stratified by token-mass quotas? If cap 200, exact sum 1210 may be harder but possible with many rows. We can select by greedy: while total < T, take next row in pre-registered order; if adding exceeds T + overshoot? Actually if cap 200, overshoot at most 200. We can accept final total in [T, T+199]. But exact 1210? If we want not exceed, we might leave under. Could use dynamic programming to exactly hit 1210 with eligible rows? 12k rows, target 1210, exact subset sum possible but overkill. Deterministic DP tie-break is unique: sort rows by deterministic priority, then choose lexicographically? But selecting exact subset sum with many combinations, need tie-break. Could do DP to minimize |sum-T| then maximize category diversity? But then given pool+seed unique if tie-break by sorted IDs. This is executable but more complex. But "按 token 预算选行" could be solved as knapsack: minimize absolute deviation from T subject to per-category floors and per-row cap, tie-break by lexicographic ID. That gives exact-ish and unique. But is that overengineering? The user wants "该长什么样". We can propose a simple deterministic rule.

Maybe there is a known good approach: "token-budgeted sampling by taking rows in a fixed random permutation until budget is reached, then if last row overshoots, replace with the largest row that fits from remaining? This is deterministic? Could be. But B0 constraint.

Let's step back. The user likely expects us to judge candidates and maybe say "C3 is correct, not C4; target 1210; diversity first; add cap; update doc; signal: if any category gets zero rows under token-mass quotas then exact token is wrong." But need not overcomplicate.

Let's analyze each candidate:
C1 fails structurally.
C2 row-count quota fails because quotas don't match token mass. C3 corrects to token mass. But (3) says creative token quota 174 < mean 191. However if using token-mass quotas, creative quota is 14.4% of 1210 = 174, which is less than mean but not impossible: some creative rows are shorter. But the category has median? We don't know median. Mean 191, max? Could be many short. It might get one row. But if quota is 174, and you stop before exceeding, you might get zero if first row >174. If you allow one row overshoot, you get ~191. This is okay. The issue (3) specifically said "creative_writing 的 token 配额 = 1210 × (693/12228) = 68.5 tok" for row-count quota. C3 quota is token mass = 174.4, not 68.5. So C3 solves that arithmetic issue. But does C3 ensure exact 1210? No. But the target is a budget, not exact. C3 is a reasonable shape: token quotas proportional to token mass, not row count. Within category deterministic order, accumulate until adding next would exceed quota? Then total may be under. Could then do a final global top-up from remaining rows by deterministic order until target, but that may distort token-mass. Or allow overshoot per category and then trim? Hmm.

Maybe we can propose C3 as base, with modifications:
- Quota ∝ token mass (C3).
- Each category gets a **floor of one row** if quota < min row? Wait if token quota < some row, we still select one row; this means actual category token share can exceed quota. That's necessary to avoid zero diversity.
- Each category gets a **cap** = quota + max(quota*10%, median_c?) or target/6? To prevent one category eating budget.
- Fill each category by deterministic seed order until next row would exceed its cap; if category has zero selected, take the smallest row in that category (deterministic tie) to satisfy floor.
- After all categories, if total < target, add from remaining rows in deterministic global order, but no category can exceed cap? If total > target + overshoot, remove lowest-priority row from the most over-quota category? This gets complicated.

Maybe answer Q1 as "C3，但要加两个补丁：类内选到配额时不是按行数，而是按 token 配额；每类至少一行；单行不得超过 min(目标/6, 200) 或 15% 预算。若冲突，类别多样性优先，token 准确退化为预算带 [T, T+cap]。" But Q1 asks exact one candidate. Could say "C3 的修正版 = C5". Need give executable判据.

Let's formulate C5 cleanly:
- Input: filtered Dolly pool P, seed s, target T=1210.
- Precompute row deterministic priority: sort by (category, H(seed, id) or id?) within category; global priority by H(seed, id).
- Compute category token mass weights w_c = sum label_tok in c / total label_tok.
- Compute quota q_c = T * w_c.
- Apply per-row cap R = 200 (or T/6=201.67) to exclude long rows from initial fill. Maybe R = ceil(T / 6) = 202? Since 6 categories, equal share ≈202. This prevents any one row >1/6 budget. But some categories mean >202? creative mean 191 <202. Good. Max 891 excluded. This is nice! T/6 = 201.67. So cap 202. This ensures no single row can dominate more than ~1/6 of budget. It also aligns with category count. But if a category only has rows >202, floor would need overshoot. Creative mean 191, so some <=202. General mean 121. Good.
- For each category c in fixed order (e.g., alphabetical or doc order), take rows in pre-registered within-category order while cumulative + next ≤ q_c + overshoot allowance? Hmm exact quotas.
Maybe simpler: Use quotas q_c. For each category, take rows in order until cumulative > q_c (i.e., include the first row that crosses quota). This yields actual s_c ≥ q_c, with overshoot < row cap R. Then total S = sum s_c. Since sum q_c = T, total S ∈ [T, T + 6*R] maybe up to 1210+1212=2422, too high. But overshoot per category at most R=202, six categories could add 1212. Not good. If instead take until cumulative ≤ q_c (stop before exceeding), total S ≤ T, under by at most 6*R=1212, could be zero. Need better.

We can fill globally with quotas as target, not hard per-category stop. Use a priority queue: each category has desired share. At each step, pick the category with largest (selected_tok - quota) deficit? Actually we want allocate T tokens proportionally to token mass, with per-row cap, floor one row. This is like apportionment. We can select rows one by one: start with one row per category (smallest eligible? deterministic). Then while total < T - R maybe, pick next row from category with largest remaining quota (q_c - selected_tok) and add if selected_tok + row_tok ≤ q_c + R? This is deterministic. Final total close to T. This is more complex but executable.

Alternatively, use exact DP. Given pool 12k, target 1210, per-row cap 200, we can solve subset sum to exactly/nearest T with constraints: at least one per category. But DP with categories and tie-break is doable. The rule: choose subset S that minimizes |sum - T|, then maximizes number of categories present, then maximizes minimum category token share? Then tie-break lexicographically by sorted row IDs. This is unique. But is it too much? It may select arbitrary rows that exactly sum but not representative. Also with per-row cap, exact 1210 likely possible. But B0 equality holds. This is a "shape": token-budget knapsack with pre-registered objective. However the user's C1 already did scan D; they might not want another complex optimization. The common constraint "优化类任务没有完成，只有停止" warns against optimization. Maybe avoid knapsack.

D3's message: maybe正解 is to abandon row knob and category distribution. Just fixed pre-registered 1210-token slice. That avoids optimization and quotas. But then what about D2 diversity? If the slice is global id order, it may include long rows but is just the first 1210 tokens of a deterministic shuffle. If we use seed shuffle global order, it's a random token slice. The category distribution will be whatever. This is simple and honest: the dose is a token budget, not a category quota. It also exactly preserves B0. It may include one 891 row; but that's part of the pool. If we care about diversity, we could set a per-row cap as part of the slice rule (e.g., skip rows >200). But D3 says no quota, one rule. A per-row cap is one rule. Is it needed? D2 says exact token may kill diversity. If we use global shuffle and accumulate until >=1210, a single 891 row + others could happen. But across one seed, maybe. To prevent, add cap. But then not "与类别分布无关"? It is still category-agnostic, just excludes long rows. That biases against long-form. But maybe acceptable if the purpose is generic replay, not long-form.

What would the user likely prefer? They are dealing with MC-4, arms, freezing. They want a dose口径. They have B/B0 zero readings. They ask "按 token 预算选行"这个剂量口径该长什么样. They provided facts showing stratified quotas problematic. They suspect D3: abandon row count and category distribution. I think the correct answer might be: **D3 is right**: define dose as a fixed, pre-registered token slice, not row count or category quotas. But need choose order. Which order? "全池按 id 序累加到 1210" is one rule. But id order is not random; could be biased by dataset construction. Better: use a fixed seed to shuffle the entire pool, then take rows in that order until cumulative label_tok >= 1210, with a per-row cap? But if you take until >=, actual may overshoot. To avoid overshoot, use "take next row if it fits in remaining budget; otherwise skip it and continue" until no more? That can leave under. Or "take rows until adding next would exceed target; stop" yields under. If you want exactly 1210, impossible with arbitrary row lengths. But you can define dose as "first cumulative ≥1210" and record actual. That's a token budget with overshoot. With max 891, overshoot up to 891. Not great. If skip rows > cap, overshoot ≤ cap. Set cap = 200. Then slice = first rows in pre-registered global order with label_tok ≤ 200, accumulate until >=1210. Actual ∈ [1210, 1409]. This is a simple token-budget rule, no quotas, no scan, deterministic, prevents single row dominance. Category distribution is whatever falls in the global order; no quotas. This seems a good "fourth" that satisfies D2 and D3. It also avoids C2/C3 quota arithmetic. It uses token budget directly. The only issue: if target 1210, and cap 200, final overshoot up to 200. Is that acceptable? "按 token 预算" usually means not exceed? Could use "accumulate while ≤1210; stop before exceed" then actual ≤1210, under by <200. Either under or over. Which is better? For dose control, maybe aim at budget, allow ±cap/2? We can define final total in [T - R, T + R] and record. But user asked "剂量口径该长什么样", not necessarily exact. We can say exact equality is not a valid requirement at row granularity; the dose is a **token-budget interval** with pre-registered overshoot cap. But Q1 asks executable judgment: given pool+seed => unique row set. Yes: filter rows with label_tok ≤ R (e.g., 202); sort by H(seed, id); take in order while cumulative < T; stop before exceeding T? That gives unique set and total ≤T. Or take until cumulative ≥T then if overshoot > R? Actually if each row ≤R and stop when adding next would exceed T, total ∈ (T-R, T]. This never exceeds budget. It may be under by up to R. For T=1210, R=202, total in (1008,1210]. That's within ±10%? 1008 is 16.7% below? 1210-202=1008, 16.7% below. If we allow overshoot, total in [1210, 1412), 16.7% above. Either. Could choose R = 121 (10% of T). Then total in (1089,1210] or [1210,1331). This meets ±10% band. R=121 excludes rows >121. But creative mean 191, many creative rows excluded. But no category quotas. This might bias away from long-form. Is that okay? The user earlier tried ±10% band and no D. But with cap 121, can hit band. However excluding >121 rows means p90=172 excluded, losing top 10% longest. That changes Dolly distribution. But D2 says diversity vs exact. Maybe cap = T/6 = 202 is more balanced. The target band ±10% is 1089-1331. If we stop before exceed T, under by at most 202 -> min 1008 (16.7% below) outside ±10. If we allow stop after exceed, max 1412 (16.7% above). To guarantee ±10%, need R=121. That is a choice. Which is better? The user's C1 failed to get any D in ±10%. If we use cap 121 and stop before exceed, actual in [1089,1210]? Let's check: if cumulative before last is < T and adding next row ≤121 would exceed T, we stop, so total > T - R = 1089. Yes within ±10% below. Good. If we take until ≥ T, total < T+R = 1331. Either. So cap R = floor(0.1*T)=121 ensures token budget within ±10%. But it excludes rows >121. Is that acceptable? It may exclude many general_qa/creative rows. But the dose is token budget; if you want diversity, maybe use category floors. But D3 says no quotas. Hmm.

Maybe the correct answer is not D3 but C3 with token-mass quotas and a per-row cap. Let's evaluate with facts. The pool has six categories. If we use global order with cap 121, we might by chance select only general_qa/open_qa if they appear first. But if we use seed shuffle, it's random sample of eligible rows. The expected category distribution will be proportional to eligible row counts, not token mass. Since cap 121 excludes long rows, eligible row counts by category? Creative 693 with mean 191, many >121 excluded. So creative underrepresented. That might be bad if Dolly replay should include creative writing. But maybe for generic replay, not critical.

C3 token-mass quotas explicitly ensures token share by category. It might better represent Dolly token distribution. But it's more complex. Which is more aligned with doc? Doc says "通用/回放切片 ~15% tokens". It doesn't mention category balance. The original C0 maybe has category distribution? The B arm = C0 + Dolly replay. If C0 is some MC-4 corpus with categories? The replay should maybe be generic, not matched. The doc's "通用/回放切片" suggests just a slice of generic instructions. It doesn't require Dolly category distribution. So D3 is simpler and less likely to have hidden quotas. The user's fact (3) shows category quotas are hard; maybe the correct response is "don't impose category quotas". Yes.

But Q1 asks "该用哪个形状？请点名 C1–C4 之一，或给第四条". We can give fourth: **C5 = D3 + per-row overshoot cap**. Or say "C4 is closest but wrong; take D3". Need point name. Let's decide final answer: Q1: choose **C5 (D3 modified)**. Not C1-C4. Define: token-budget slice, no category quotas, no row-count scan. Rule: filter pool to rows with label_tok ≤ R (R = floor(0.1*T) = 121? or T/6=202? Need choose one). Use deterministic global order by H(seed, id) or id. Accumulate rows until adding next would exceed T; stop. If total < T - R, continue? Actually algorithm: iterate rows in order; if total + row_tok ≤ T, add; else skip. Continue until no rows left or total + min_row > T? This is like greedy fill under budget. It will get close to T if many small rows. But if we skip a large row, we might fill with later smaller rows, achieving closer to T. This is better than stopping. Rule: take rows in pre-registered order; add row if it fits in remaining budget; otherwise skip and continue. Stop when total == T or end. This yields total ≤T, and if there are enough small rows, it can get within min_row of T. But min_row could be 1. It may select many rows later, changing order. Is that deterministic? Yes. But it may select a weird set that is not a contiguous slice. The user said "选行", not necessarily contiguous. This is a greedy subset-sum under budget. It can hit exactly 1210 if possible. It avoids overshoot. It still may include a 121 row (10% budget). It uses one rule, no quotas, no scan? It scans all rows once, but that's fine. It has per-row cap R=121 to prevent >10% budget. If a row >121, skip. This ensures no single row >10% budget. It also ensures total ≤1210. If total < 1210 (because no more rows fit), record actual. But with 12k rows, there will be many small rows, so likely total very close to 1210. This is a concrete algorithm:
- T=1210.
- R=121 (floor(0.1*T)).
- Filter eligible rows: label_tok ≤ R.
- Deterministic order: sort by (H(seed, id), id) globally. (No category stratification.)
- Greedy fill: for each row in order, if current_sum + label_tok ≤ T, include it; else skip.
- Stop when current_sum == T or end.
- The selected row set is unique given pool+seed+T+R.
This is category-agnostic, token-budget exact (or within <1? Actually if not exact, under by < min remaining row? It could be under by up to min row length -1, likely 1-10). It prevents single row eating >10%. It doesn't enforce diversity, but random seed order will sample from categories proportional to eligible row counts. If you want category coverage, you could add floor one per category, but that would be quota. The question D2 asks if diversity should be priority. With this rule, diversity is not guaranteed but likely present due to random order and many rows. But if a category has no eligible rows under R=121, it may be absent. Creative mean 191; does creative have rows ≤121? Likely yes (median maybe? unknown). If not, creative absent. We don't know. Could set R = T/6 = 202 to not exclude too many. But then single row can be 16.7% of budget, not 1/3. D2 specifically "防单行吃掉1/3预算" — T/3=403. R=202 prevents >1/6. Good. But if R=202, greedy fill under T yields total > T - R = 1008, which is 16.7% below. But with many small rows, greedy can fill closer. It can skip a 202 row and fill with smaller later. So final likely near 1210. The cap R only limits individual row, not final under. So choose R=202 or 200. That prevents single row >~1/6. It doesn't guarantee ±10% but likely. If we want guarantee, we can say final recorded actual must be within [T-R, T]; if not, fail (no silent downgrade). With R=202, [1008,1210]. That's 16.7% below. If we want ±10%, set R=121. But then excludes more rows. Which is better? The question Q3: "若你选精确，请给一条防'单行吃掉1/3预算'的上限（并说它与'精确'冲突时怎么办）". So if we choose precise, give cap. We can choose cap = 10% of target = 121. Then if conflict, cap wins, exact may become under by up to 121 (10%). That is acceptable. If cap=202, conflict allows 16.7% under. The target doc says ~15%, not exact. But user wants token budget. I'd set cap = min(0.10*T, T/6) = 121. Because 10% budget is a common guard. It prevents single row >10%. It also keeps final under/over within 10% if we stop before exceed. Greedy fill under T with cap 121 will end > T - 121 if there are rows that fit? Actually if there is at least one row ≤121 remaining, we can fill until no row fits. The final remaining budget < min eligible row? If min row >1, could be up to 120. So final ∈ [1090,1210] if min row ≤121. There will be many small rows. So within 10%. Good. This is a clear rule: T=1210, R=121, greedy fill under budget. It may not select exactly 1210 but within 10% under. If exact 1210 impossible due subset sum, it's the best deterministic under cap? Greedy not optimal but deterministic. Could use DP to hit exact but overkill. Greedy is fine.

But does this preserve B0? Yes, any selected rows can be grouped by category; B0 shifts responses within selected rows per category. Need assert.

Now Q3: Which priority? With this C5, we prioritize **token budget exactness as a hard budget (not exceed) and diversity as a guardrail via per-row cap**, but we do **not** impose category quotas. So diversity in the sense of not dominated by one row, not category balance. If forced to choose between exact token and category diversity, choose **diversity guardrail (cap) over exact equality**. The cap prevents single row >10% budget. If exact 1210 cannot be reached under cap, accept the largest sum ≤1210 (or within 10% band) and record actual; do not relax cap to hit exact. This avoids D2. Need state: "exact" is replaced by "budget ceiling + overshoot cap". If target 1210 and cap 121, final actual in [1089,1210] if possible; if not, fail freeze (or accept? No silent downgrade). Actually if min row >1, final could be 1209? Wait if remaining budget 5 and no row ≤5, final could be 1205, still >1089. It's fine. If total <1089, that means no more eligible rows fit, impossible with many rows. So should not happen. If it does, fail.

But Q1 asks "给定池+seed ⇒ 唯一行集合". Our greedy fill with global hash order and cap is unique. Need specify hash order: e.g., sort by `hashlib.sha256(f"{seed}:{row_id}".encode()).hexdigest()` then row_id. This is deterministic across machines. Or use `random.Random(seed).shuffle` on sorted IDs. Must specify. No reliance on Python hash seed. Good.

Let's refine C5:
- T = 1210 (label_tok).
- R = floor(0.10 * T) = 121. (Or if you want T/6=201? Need choose. I think 10% is a good guard. It also matches ±10% band from C1. Let's use R=121.)
- Eligible = rows with label_tok ≤ R.
- Order = deterministic permutation of eligible rows by `sha256(f"{seed}:{row_id}")`; tie by row_id.
- Initialize S=∅, sum=0.
- For row in order:
  - if sum + row.label_tok ≤ T: add row; sum += row.label_tok.
  - else skip.
- If sum < T - R (i.e., <1089): abort freeze (insufficient eligible fill; no silent downgrade).
- Record actual sum; dose is actual sum, not row count.
- No category quotas. Category composition is an output, not a constraint.

This is a "fourth" C5. It is not C1-C4. It uses token budget directly, no row-count scan, no category quotas. It is deterministic and unique. It prevents single row >10%. It may underfill by up to 10%. If exact 1210 is achieved, great. If not, actual is within [1089,1210]. But wait greedy fill might not achieve within 121 of T if it skips rows and later cannot fill? With many small rows (min maybe 1), it can. But if min row >1, remaining < min row, so under < min row. If min row ≤121, under <121. So yes, if there are rows of length 1, exact. So final sum > T - min_eligible_row. Since min_eligible_row ≤121, final > T - 121 = 1089. Good. So guarantee.

Is there a risk that greedy fill selects many rows and category diversity? It might select hundreds of tiny rows. But that's fine. It may not match token mass distribution; it samples uniformly by row from eligible rows, so token distribution is row-count weighted, not token-mass weighted. But D3 says no category distribution. It will select rows randomly from eligible pool, so categories with more rows get more. That's okay.

But wait, if we filter rows >121, we exclude long rows. The target 1210 tokens. The pool has many rows mean 75.2. Eligible rows ≤121 roughly 75%? p90=172, so maybe 70% eligible. There will be plenty. The selected set might have ~16 rows if average 75. Actually 1210/75=16.1 rows. Similar to earlier 17 rows. Good. It will not have a single 399 row. This addresses D2. But if doc wants 15% tokens, we exclude long rows, so the slice is not representative of Dolly token distribution. Is that acceptable? It is a "generic/replay slice" not a faithful Dolly sample. If the goal is generic instruction replay, maybe okay. But if the goal is to represent Dolly, it's biased. The user's fact (3) shows token-mass quotas would include long rows. But D2 warns exact token on heavy tail makes long rows dominate. The correct trade-off? I think for a replay slice, diversity of instructions is more important than matching token mass. So excluding >10% budget rows is justified. But we must document it: "dose is a token-budgeted uniform row sample, not a token-mass-weighted Dolly replica." That is a change in meaning. Is that allowed? The doc says "~15% tokens" not "Dolly token distribution". So yes.

What about B0? If some category has zero selected rows, B0 shift within selected rows per category works. If a category has one row, shift maps to itself. So B0 response multiset equals B exactly. Wait if a category has one selected row, B0 uses same response? "环状移位 1" in a list of length 1 gives same. So label_tok equal. Good.

Now Q4: Besides re-freeze, must change:
- Doc: mark row-count口径作废. In §8.2 and three refs, replace "~15% tokens" with formula and target 1210; explicitly say row count is output not input. Add note: old 58/17/26 row freezes are invalid for dose control.
- CLI/config: add `--dolly-label-tok 1210` and `--dolly-token-rule sha256-greedy-v1 --dolly-row-cap 121 --seed ...`. If `--dolly-rows` passed with B, hard fail (no silent override). Record actual label_tok in manifest.
- Hashing:旁挂哈希 must include selection rule parameters and selected row IDs? The arm hash should change. Since readings zero, re-freeze B/B0. B0 hash must be derived from B selected rows and shift, not from old full-category neighbor.
- B0 assertion: add automated assert: B0 prompt IDs == B prompt IDs; B0 response multiset == B response multiset exactly (same label_tok and per-row token multiset); shift is within selected rows per category. If any selected row's category shift target not in selected set, fail. This is a new assertion. Because if implementation shifts within full category, equality breaks.
- prior_freezes: yes, write three row-count freezes as `status: superseded_before_readout`, reason: row-count→token unstable; C1 structurally impossible. Also record this freeze as v? The new freeze replaces them. Do not delete; keep audit.
- Arm registry: B/B0 hashes updated; old hashes marked never_read. Since B/B0 dirs don't exist, no data. But if any configs reference old, fail.
- Tests: automated unit test with a fixture pool to assert deterministic unique selection, cap, sum, B0 equality. Must run in CI, not manual.
- Metrics: record actual label_tok, row count, category counts, max row share, min/max row tokens, overshoot/underfill. But not as a target; just diagnostics.

Q5: What observation proves this effort wrong? Need observable signal. We can propose: If within the token-budget band [1089,1331], the downstream B/B0 readouts (e.g., retention vs C0) are flat/noise, and swapping two slices with same actual label_tok but different max-row share/category composition produces differences larger than dose differences, then token精确 is not controlling the effect. More concretely:
- Compare three frozen slices: A=996 (C4), B=1164 (C2 id), C=1210 (C5). If B/B0 readouts difference between 996 and 1210 is within seed noise, while category composition or max-row share differences explain more variance, then exact token is not the causal dose. 
- If any single row >10% budget correlates with worse replay than same-token slice without it, then exact token at row granularity is wrong; the cap is the active variable.
- If B0 equality assertion passes but B and B0 readouts are identical/zero, cannot judge (per common constraint). Need nonzero readings.
- If changing seed changes selected rows but actual label_tok stays within ±1%, while category distribution changes drastically and downstream metric changes by more than dose effect, then token total is a bad dose proxy.
- If increasing token budget from 996 to 1210 to 1450 yields non-monotonic/noisy replay effect, and the effect is dominated by whether creative_writing/general_qa long rows are present, then exact token is wrong.

Also "什么观察能证明费这个劲把剂量做到 token 精确本身就是错的" — I can say: An A/B where you hold **actual label_tok constant** (e.g., two different row sets both exactly 1210) but one has max row ≤121 and one has a 399-token row; if downstream B/B0 metrics differ by more than the difference between 1089 and 1210, then the token total is not the dose; row-size distribution/cap is. Or if two slices with different token totals (e.g., 996 vs 1210) but same row-size/category profile produce indistinguishable readouts, then exactness is overkill. Need nonzero readings.

Common constraints: Mention "在变化前后读数相同的证据，判不了这次变化" — so if B/B0 readings are zero/equal, cannot conclude. Need read B/B0 first? But Q5 asks what observation would prove wrong. We can say only after nonzero readouts.

Now let's ensure answers are直接. We need maybe format:

【总判】
Q1: 不选 C1-C4。给 C5：`label_tok` 预算制、全局确定性哈希序、贪心不超预算、单行上限 10%。
Q2: 1210。公式 r/(6857+r)=0.15 => r=1210.0。1029 是 15% of C0，不是 slice share in B.
Q3: 多样性 guardrail 优先于精确。若冲突，保 cap 不保精确；精确降级为“不超预算且落在 [1089,1210]”，并记录 actual。具体 cap=121。
Q4: 重新冻结同时必须改 doc, CLI/config, hash, B0 assertion, prior_freezes, tests, registry.
Q5: observable signals.

Need maybe address D1-D3 explicitly. User asked "请逐条裁或推翻". We should answer D1, D2, D3. Maybe integrate:
- D1: 1210 correct. 1029 wrong denominator.
- D2: yes, token exact is坏的 at this scale. In C5, cap wins.
- D3: largely correct; I adopt as C5 with cap. But not exactly "全池按 id 序"—use seed hash order and cap, not id order, because id order may be correlated; and cap to prevent single row. No quotas.

Need also maybe say C3 not chosen because it still imposes category quotas; if you want category balance, C3 is the least wrong among C2/C3, but it doesn't solve indivisibility. C4 not chosen because 996 is 17.7% below 1210 and uses row-scan via frozen rule; not a token-budget rule. C2 not chosen. C1 not chosen.

Let's craft C5 algorithm precisely:
```
T = 1210
R = floor(0.10*T) = 121
eligible = {row | label_tok(row) <= R}
order = sorted(eligible, key=lambda r: (sha256(f"{seed}:{r.id}").hexdigest(), r.id))
S = []
sum = 0
for r in order:
    if sum + r.label_tok <= T:
        S.append(r); sum += r.label_tok
    if sum == T: break
if sum < T - R: FAIL freeze
```
Given pool+seed => unique S. Actual dose = sum. Row count is output. Category distribution is output. B0: group S by category, for each category list `c_rows` sorted by the same global order? B0 uses same prompts, response from next in `c_rows` cyclic. Then response multiset equal. Need assert.

Potential issue: Greedy fill with hash order and skip if doesn't fit might select a row later that is not in original order? It does select in order, skipping. That's fine. It may not be a contiguous slice. The user's C1 was nonmonotonic because each D resampled. Here we fix order once. The token sum is monotonic in T? Not needed. For a given T, unique. If T changes, the selected set can be non-nested (because different cap R? If R depends on T, changing T changes eligible set and order? Actually R changes, so not comparable. But we only freeze one T. That's okay. If we want dose curve, define T fixed. No scan.

Wait R depends on T=1210. If someone wants different T, R changes. That's okay. But for dose-response analysis, you might want different T. But this round is only one target. Could define R = 121 as fixed 10% of nominal. If T changes, cap changes. Fine.

But if R=121, eligible excludes rows >121. The pool has max 891. Does that bias? Yes. But we are defining a different dose: uniform over short rows. If doc says Dolly replay should be generic instructions, maybe okay. But if they later want to vary T, the eligible pool changes, making dose comparison confounded. To avoid, set R as a fixed absolute cap, e.g., 200, independent of T. Then for any T, same eligible pool. But Q3 asks防单行吃掉1/3预算 at ~1200. If T varies, cap 200 is ≤16.7% at 1200. For T=1210, 200 is 16.5%. That's okay. If T smaller, cap could be >1/3. But MC-4 target fixed. We can set R = 200 as pre-registered absolute. Then final under might be up to 200 (16.5%). The target is ~15%, not exact. Hmm.

Maybe better: R = 121 to guarantee 10% band. But if T changes, R changes. To avoid confound, we can say R = 121 for this freeze only; if later dose curve, use fixed R=200? The user asks "按 token 预算选行这个剂量口径该长什么样" maybe general. Could define cap as `R = min(200, floor(0.10*T))`? For T=1210, 121. For larger T, 200. That's a rule. But if T changes, eligible set changes. It's okay.

Let's not overcomplicate. Use R=121 for T=1210. It's a clear guard.

Now, does greedy fill under T with R=121 guarantee no single row >10%? Yes. If exact 1210 not possible, actual could be 1209.9. It will be within [1089,1210] because min eligible row ≤121? Actually if min eligible row >1, remaining < min eligible row. Since min eligible row ≤121 (there are rows ≤121), remaining < min eligible row ≤121. So sum > T - min_eligible_row ≥ T - 121. Yes. So within 10% below. Good.

But wait if there are no eligible rows at all? Then fail. There are.

Now Q3: "若你选精确，请给一条防单行吃掉1/3预算的上限（并说它与精确冲突时怎么办）". We are not choosing exact; we choose budget+cap. So we can say: I do not choose exact equality. Priority: cap/diversity > exact. If exact 1210 conflicts with cap, cap wins; accept largest sum ≤1210, record actual; if actual <1089, abort freeze. This is a clear answer.

Now Q4: "除了重新冻结，还必须同时改什么" — Let's list:
1. Doc: §8.2, :435/:455/:149: replace row-count language with token-budget language. Mark row-count口径作废. Add formula for 1210. State row counts are outputs. State cap R=121 and actual sum recorded.
2. Config/CLI: `--dolly-label-tok 1210` active; `--dolly-rows` deprecated/fail if used for B. Add `--dolly-token-rule sha256-greedy-v1` and `--dolly-row-cap 121` maybe.
3. Hash/manifest: new旁挂哈希 includes rule version, seed, T, R, pool filter, actual sum, row IDs. Old B/B0 hashes marked dead/never-run.
4. B0: update construction and assertion. B0 must be generated by cyclic shift within B's selected rows per category, not full category. Assert prompt multiset same, response multiset exactly equal, label_tok equal, per-row token multiset equal. If category has 1 row, shift self. This is an automated assertion.
5. prior_freezes: add three row-count freezes (58,17,26) as superseded_before_readout with reason. Add new freeze entry for token-budget rule.
6. Tests: CI test with synthetic pool to verify determinism, cap, sum band, B0 equality. Also test that old row-count config fails.
7. Arm registry: B/B0 dirs not exist; no need delete. But if any references, update.

Q5: Observable signals:
- Nonzero B/B0 readouts. Compare two slices with same actual label_tok but different max-row share (e.g., 1210 with cap 121 vs 1210 with a 399 row). If downstream effect differs more than the effect between 996 and 1210, then token total is not the causal dose; row-size distribution/cap is.
- Compare seeds at same target: if actual label_tok variation <1% but category/max-row distribution variation causes downstream variance > dose effect between 1089 and 1331, then token exact is not controlling.
- If increasing token dose from 996 to 1210 to 1450 yields flat/noisy non-monotonic readout, while presence/absence of long creative/general rows predicts readout, then exact token is not worth it. But need nonzero readings; zero readings can't judge.
- If B0 equality assertion passes but B and B0 readouts are identical, the experiment is blind to this change (per constraint "在变化前后读数相同的证据，判不了这次变化").

Need maybe mention "可见阈值会被优化掉": If you publish cap=121, someone might select rows just under to game token count? But selection is fixed, not optimized. Still, cap is a threshold. The counter is "可见的阈值会被优化掉" — in our context, if the cap is visible and someone hand-picks rows, they could pick many 121-token rows to hit budget with fewer rows? But the rule is automated deterministic, so not gameable. But if we use cap as a target, an optimizer could fill with max-size rows under cap. Our greedy fill under hash order doesn't optimize. Good.

"代理量当锚点会双向错" — token total as proxy for generic replay dose can be wrong both ways; our cap acknowledges.

"半个修复比没有修复更误导" — don't keep row-count knobs partially.

"判据的粒度不得粗于事实的粒度" — row indivisibility and heavy tail mean exact token at row granularity is too粗? Actually token target is finer than row granularity. We define budget ceiling and cap.

"优化类任务没有完成，只有停止" — we stop at deterministic rule, no scanning/optimizing.

"在变化前后读数相同的证据，判不了这次变化" — zero readings.

"一条不在自动通路上的断言 = 不存在" — B0 assertion in CI.

"照你看见过的那一次失败造的守卫，只在那个方向上有效" — C1 failure guard only for row-count scan; our cap guards single row.

"先读它自己声明的规矩，再下断言" — read doc phrases.

We can incorporate some.

Now let's consider if we should instead choose C3. The user's C3 is token-mass quota. Is there a chance the expected answer is C3? Let's evaluate the user's questions. They ask "该用哪个形状？请点名 C1–C4 之一，或给第四条". They provided C3 untested. They suspect D3. They ask Q3 "token精确和类别多样哪个该优先". If I answer C5 no category quotas, I'm saying category diversity is not a priority, only anti-domination. But Q3 asks "类别多样" which in context might mean category distribution. My answer: neither exact nor stratified category diversity; choose anti-domination guard. But they ask "若你选精确...". I can say "我选预算上限+单行上限，不选 token 精确；类别配额不进规则." That might be acceptable.

But is C5 valid for "按 token 预算选行"? Yes. It selects rows by token budget. It doesn't use row count. It is deterministic. It prevents single row dominance. It doesn't enforce category diversity, but the user's D3 suggests that. The only risk is that it excludes long rows, so the Dolly replay slice is not representative. But the doc says "通用/回放切片" not "Dolly 分层切片". So okay.

What about target 1210? If we use C5 with cap 121, actual sum ≤1210. It might be 1209. If target is 1210, okay. If target is 1029, we'd set T=1029, R=102. But Q2 says 1210.

Let's maybe mention: If after doc audit you find the phrase actually says "占 C0 15%" not "占 B 15%", then switch T to 1029 and rerun same rule. But based on given三处, 1210. The user asked "若你认为两读都不对，请给正确分母." We give 1210 with formula. No ambiguity? We can say "正确定义是 r/(6857+r)=0.15，所以 r=1210.0；不是 r=0.15*6857." This is clear.

Now let's maybe compute exact numbers to include:
- Total B = 6857 + 1210 = 8067. 1210/8067 = 0.1500. 1029/7886 = 0.1305.
- 1029 = 15% of C0. So if doc meant "C0 的 15%", then 1029. But phrases "B（通用/回放切片 ~15%）" indicate slice share of B. So 1210.
- Cap R=floor(0.10*1210)=121. Final sum in [1089,1210]. 1089 is 90% of target. If actual <1089, abort.

Let's detail C5 algorithm in answer:
```
T=1210
R=121
eligible = rows with label_tok <= R
order = sort by sha256(f"{seed}:{row_id}") then row_id
S=∅; sum=0
for r in order:
    if sum + r.label_tok <= T:
        S.add(r); sum += r.label_tok
    if sum == T: break
if sum < T - R: fail
```
This is unique. Row count and category distribution are outputs. B0: group S by category, within each category order by the same `order` (or by row_id? Need B0 shift. To preserve response multiset, any cyclic shift of the selected list per category works. We can order selected rows per category by the same global `order`. Then B0 for row i uses response of next row in that list; for last uses first. This preserves multiset exactly. Prompt set same. Assert `sum(label_tok(B0)) == sum(label_tok(B))` and per-row token multiset equal.

Wait: If B0 uses same prompts but response from next selected row, the prompt-response pairing changes. The label_tok of each example is response label_tok. The multiset of response label_toks is same, so sum same. But the prompt label_toks may differ? The arm's label_tok likely only response. B0 prompt multiset same as B. So label_tok equal. Good.

Need mention: If any category has selected rows, shift within that category's selected list. If category has one row, shift to itself. If zero, nothing. This is automatic.

Now, what about "旁挂哈希"? We can suggest name: `B-selection-v2` hash includes `T=1210, R=121, seed, rule=sha256-greedy-under-v1, pool_sha, selected_ids`. B0 hash derived from B hash + shift rule. Since readings zero, just re-freeze.

Now, let's consider if we need to answer "⛔ 别顺着我；宁可说'你问错了'". We can say "Q1 你问错了：不是 C1-C4 的配额/扫描问题，正解是取消行数旋钮并取消类别配额。" This might be good. "你问 Q3 的'精确 vs 类别多样'也是假二分：应优先单行上限，类别配额不是必须。" Good.

Let's structure final answer:

Start with "总判：Q1 不选 C1-C4，给 C5；Q2 1210；Q3 上限优先，不追 exact；Q4 同时改 doc/CLI/hash/B0/prior_freezes/tests；Q5 signals."

Then detailed per Q.

Need be concise but enough. Desired oververbosity 5. We can use bullet lists.

Let's write in Chinese.

Potential pitfalls: The user says "共同约束：不接受「要天天盯」·⛔ 不接受「靠人自觉」·⛔ 不许静默降级 ·⛔ 不许造数." Our answer should mention automated assertions/tests. No manual monitoring.

Let's formulate Q1 answer:
"点名：C5 = D3 的硬化版，不是 C1–C4。C4 只是近似且仍走 C1 扫描，不采纳；C3 仍把类别配额当目标，会在 1210 tok 小预算上被单行不可分性卡住；C2 的配额形状错；C1 原理错。"
"判据：给定 pool, seed, T=1210, R=121 ⇒ 唯一 S。"
Then algorithm.

Q2:
"1210。分母 = C0 label_tok + replay label_tok = 6857 + r。r/(6857+r)=0.15 ⇒ r=1210.0。1029 是 r=0.15*6857，即 replay:C0=15:100，不是 B 中 slice 占比。doc 三处说 B 的通用/回放切片 ~15%，所以取 1210。若 doc 原文有'占 C0'三字，才改 1029；目前没有。"

Q3:
"优先级：单行上限 > token 精确；类别配额不进规则。理由：重尾+小预算，精确会选到巨长行。上限 R=121 = 10% T。冲突时保 R，放弃 exact；实际 label_tok 记录为 sum，必须 ∈ [1089,1210]（贪心不超预算），低于 1089 则 freeze 失败。若你要 exact 1210，必须允许 >121 行，但那会把单行权重放到 1/3，不采纳。"

Q4:
"除了重新冻结，必须同时改："
- doc: mark row-count作废; formula; actual sum; cap.
- CLI/config: `--dolly-label-tok 1210`; `--dolly-token-rule sha256-greedy-under-v1`; `--dolly-row-cap 121`; `--dolly-rows` fail.
- hash: new旁挂哈希 include rule params and selected IDs; old B/B0 hashes dead.
- B0: construction shift within selected rows per category; automated assertion response multiset exactly equal.
- prior_freezes: yes, add three row-count freezes as superseded_before_readout; add new freeze.
- tests/CI: determinism, cap, sum band, B0 equality; old config fails.
- registry: update arm hashes; no silent fallback.

Q5:
"可观测信号（需 B/B0 读数非零）："
- Same actual label_tok, different max-row share (1210 with cap 121 vs 1210 with a 399 row) → downstream difference > dose difference between 996 and 1210. Then token total not dose.
- Seed variation: actual sum within 1%, but category/max-row distribution varies; downstream variance > dose effect. Then exact token wrong.
- Dose curve 996/1210/1450 flat or nonmonotonic, and readout predicted by presence of long rows/category, not sum. Then exact token is overfitting proxy.
- If B/B0 readouts identical/zero, cannot conclude (per constraint).

Need maybe mention "可见阈值会被优化掉": If someone can hand-pick rows, cap=121 is gameable. But our rule is automated hash order; no optimization. If manual override allowed, cap becomes target. We can mention: "cap 必须写进自动选行器，不允许人工替换；否则可见阈值会被优化掉."

Now let's ensure no contradictions: In Q1 algorithm, we use greedy fill under T. It may select many rows. It does not enforce category diversity. If a category has zero selected rows, B0 shift within selected rows per category still works. But if we want to assert B0 response multiset equals B, and a category has zero rows, no issue. If category has selected rows, shift. Good.

What about "B0 = 同一批 prompt、response 在同类别内环状移位 1 ⇒ B0 的 response 多重集与 B 逐字相同". Our B0 uses shift within selected rows, not full category. Is that a change? Yes, and we must explicitly change B0 construction. The user's fact (4) says B0 = same prompts, response in same category cyclic shift 1. If they meant within selected rows, then our C5 preserves. If they meant within full category, then our C5 would break equality unless selected set is all rows. But they said three samples B==B0, so their B0 likely already shifts within selected rows. We can say "B0 的'同类别'必须解释为'B 已选同类别行'，不是全池同类别。若原实现是全池，必须改；否则任何子集都过不了等价断言." This is important for Q4. Let's include.

Now, should we mention C3? We can say "C3 比 C2 接近正确，但仍把类别 token 配额当硬目标；在小预算+重尾下，配额和单行不可分冲突，会需要人为 floor/overshoot。若你们坚持类别分布，C3 是基线，但必须加每类至少一行和单行 cap，且最终仍记录实际 sum。它不是我的第一选。" This addresses candidate evaluation.

Let's write final answer elegantly.

Need maybe include formulas:
- C0 = 6857.
- T = 0.15/(0.85)*6857? Actually solve: r/(6857+r)=0.15 => r = 0.15*6857/(1-0.15) = 1028.55/0.85 = 1210.058. So 1210.
- 1029 = 0.15*6857.
- 1210/8067 = 15.0%.

Let's also mention "~15%" allows rounding; 1210 is exact rounded.

Now, let's consider if the user might expect C3 because they gave token mass shares. But our answer can explicitly reject C3: "C3 的 token-mass 配额解决了 C2 的 68.5 tok 不可能，但没解决单行不可分和重尾。creative_writing 配额 174 tok 仍低于均值 191；若强制每类非空，就要 overshoot；若允许 overshoot，总预算又漂。所以不把类别配额放进选行规则。" This is a good justification.

What about C4? "C4 的 996 是 C1 扫描的产物，不是 token 预算规则的产物；且若目标是 1210，差 17.7% 超过 ~15% 的尺度。不采纳."

Now, let's ensure final answer doesn't say "看情况". It gives clear judgments.

Let's draft final.

Potential final structure:

```
【总判】
Q1: C5 ...
Q2: 1210 ...
Q3: 上限优先 ...
Q4: ...
Q5: ...
```

Then a section "C5 可执行判据" with pseudocode.

Then "D1-D3 裁决" maybe integrate. The user asked "请逐条裁或推翻" for D1-D3. We can include a short section:
- D1: 裁 1210.
- D2: 成立；所以 C5 不追 exact，R=121。
- D3: 基本成立；但改成 seed-hash order + cap，不是 id 序。

Let's write.

Need be careful with "label_tok" vs "tokens". Use label_tok.

Now, let's consider if the greedy fill under T with cap R=121 could select exactly T if possible. It might not select if it skips a row that would fit later? It only adds if fits. This is deterministic. It doesn't optimize. It might leave some budget unused even if a later combination could fill exactly. But that's okay; it's a rule. The user wants "按 token 预算选行" not "solve knapsack". If they want exact, they could use DP. But we choose not exact. The actual sum will be recorded. If sum < 1089, fail. With many rows, it will likely be close.

But wait: If we iterate in hash order and add if fits, we might end with sum 1205 and remaining 5, but there might be a row of length 5 later? It would have added if encountered. If all rows exhausted, no more. The order includes all eligible rows. So it will add any row ≤ remaining when encountered. If remaining 5 and there is a row of length 5 later, it will add. So final remaining is less than the minimum row length encountered after the last addition? Actually if there is any eligible row with length ≤ remaining, it will be added when encountered. Since it processes all rows, at the end, no remaining row has length ≤ remaining. Thus remaining < min(eligible row length). Since min eligible ≤121, remaining < min ≤121. So sum > T - 121 = 1089. Good. So it guarantees.

Now, what about B0 assertion: If B has selected rows, B0 response multiset equals B. But if we use cyclic shift within category's selected list ordered by global hash, the multiset of responses is same. Yes.

Now, let's mention "旁挂哈希" includes `selected_ids` sorted by id, not by order? Both. Include rule params and selected IDs. The hash should be stable.

Now, let's write final answer in Chinese with clear bullets.

We need not include too much code, but pseudocode is useful.

Let's produce final.
