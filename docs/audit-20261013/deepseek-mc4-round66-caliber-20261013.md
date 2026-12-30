# DeepSeek 咨询（2026-10-13 · 第 66 轮）：MC-4 两套冲突判决口径 ⇒ 假阴性？+ r64-vs-r16 怎么判

> ⚠ 触发：即将对 r64-vs-r16（4-seed pilot·无预注册）出判决，而两套冻结口径方向相反 ⇒ 动手前问。
> ⚠ 结论**未落地** —— 本页只是提问与答复，动作另记。

## 我的提问（全文）

> ⭐ MC-4 第 66 轮。只问一件：**本仓存在【两套互相冲突的冻结判决口径】，其中一方更严 ⇒ 有没有已经/将要产生【假阴性】；以及 r64-vs-r16 这一对（无预注册·4-seed）该怎么判。**
> 
> 【A. 两套口径（我逐字从盘上读的）】
> · §8.2 混配比线：`docs/mc4-analysis-plan-20261010.json` 与 `...-BB0-...json` + 官方门 `scripts/mc4_decision_gate.py`。
>   口径 = `paired_t_ci`：**胜 ⟺ 95% 下界 L > δ_min(=0.015)**；三值 胜/负/不可区分；
>   ⭐ 门 `:502` **k<5 ⇒ 胜降为「不可区分」**（顾问 Q2：k≤4 只算 pilot）。
>   ⚠ 门 `:465/468` **逐字**把 `max(2σ,δ_min)` 标为「**仅作诊断显示，⛔ 不参与判决**」。出处 = 顾问第 28 轮。
> · 蒸馏放大线：`docs/mc4-distill-v2-scale71-prereg-20261012.md` §3 + `docs/audit-20261012/deepseek-mc4-round54-scaleup-20261012.md:16`
>   **逐字**「**本线 WIN 口径 = 4 seed 配对 macro ≥ +1.5pp 且 Δ > max(2σ,1.5pp)**」。
>   ⇒ 两条线口径**方向相反**（一个禁用 max(2σ,1.5)，一个正靠它）。
> 
> 【B. 我实测的实例】
> 蒸馏 v2 pilot：4-seed 配对 grand Δ = **+0.6366pp**，σ=1.078（n=12，逐尺 cf5 +0.78 / cf6 +0.87 / cf7 +0.26）。
> · 按放大线口径：0.6366 ≤ max(2×1.078, 1.5) = 2.156 ⇒ **未达 WIN**（= 当时我落盘的结论）。
> · 按门口径：L = 0.6366 − t(11)=2.201 × 1.078/√12 = 0.6366 − 0.685 = **−0.048** < δ_min ⇒ **也 fail**。
> ⇒ 此实例**两口径同向·无翻**。⚠ 但我**只查了这一个实例**。
> 
> 【C. 我的怀疑（请逐条推翻或确认；⛔ 别顺着我）】
> · D1：放大线口径**更严**（要【点估计】> 2σ，而非【CI 下界】> δ_min）⇒ 用严口径**系统性地**可能把真增益判成
>   「未达 WIN」= **假阴性**（用户指令② 正是要我找这个）。
> · D2：但两条线可能**故意不同** —— 放大线那套是「**是否继续递归放大**」的**停止规则**，
>   ⛔ 不是确认性 WIN（准则30：优化类任务只写停止条件）⇒ 也许根本不该统一。
> · D3：r64-vs-r16（rank 消融：同一 71 条语料，r=64 vs r=16，4 seed）**无预注册**
>   （两份 plan 都是 §8.2 臂·seeds=20261021-25；prereg 只覆盖放大臂**自身**）⇒ 无官方口径。
>   我已倾向：**描述性判**（真问题 = 退化「r16 随 sign(t) · r64 随 sign(te_ex)」**是否跨 seed 复现**）
>   + 两法并列，**结论 = 非增益**（两口径同向；k=4 两法都不可能得「胜」）⇒ ⛔ 不事后挑口径。
> · D4：我怀疑真缺陷不是「哪套口径对」，而是「**一刀切口径跨线复用**」—— 两条线回答**不同问题**，
>   却共用「WIN」这个词 ⇒ 一处读错就串味。
> 
> ════ 请逐条裁（⛔ 别顺着我；宁可说「你问错了」）════
> 【Q1】放大线的 `Δ > max(2σ,1.5)` 是**停止规则**还是**确认性 WIN 口径**？二者若混用，会在**哪个方向**上产生假阴性？
> 【Q2】**已经存在**的负判决里（我能枚举的：蒸馏 v2 pilot 未达 WIN · 3B 数据侧六败 · rank64 非增益），
>       有哪一条**在更宽口径下会翻正**？请给**可复跑的判据**（⛔ 不给「大概不会」）。
> 【Q3】r64-vs-r16 无预注册·4-seed，该怎么判才**不违反「⛔ 不事后挑口径」**？给**唯一**做法（⛔ 不说「看情况」）。
> 【Q4】若①与②必须统一：**谁改谁**、在**出数前还是出数后**、要**冻什么**？给「1 文件 + 1 断言」级清单。
> 【Q5】⚠ 什么**可观测信号**证明「统一口径这件事本身就是错的」（= 该保留两套）？⛔ 不要「如果效果不好」。
> 
> ════ 共同约束 ════
> · 结论不随口径变就不该事后挑口径（加了开关=制造事后挑口径的空间）· 可见阈值会被优化掉 ·
>   代理量当锚点双向错 · 约束粒度不得粗于事实粒度 · 优化类任务只写停止条件 ·
>   一条不在通路上（且没被喂靶）的断言=不存在 · 先读它自己声明的规矩再下断言 · 半个修复比没有修复更误导。

### 结论（`content`）

下面逐条裁。先给总判：**D1 不成立为“无条件更严”**；D2 方向对一半；D3 基本对，但“两法并列”不能并列成两套可判胜；D4 是根因，但还差一层：要冻结的是 `问题→决策名→口径→动作` 的映射，不是只争阈值。

---

## Q1：`Δ > max(2σ,1.5)` 是停止规则还是确认性 WIN？

**按它自己的文本：它是该蒸馏放大线声明的 `WIN` 口径。**  
所以不能说“它只是诊断”。它白纸黑字写 `本线 WIN 口径 = ...`。

**按任务类别：如果这条线是“是否继续递归放大”的优化类决策，它应该是停止/继续规则，不是确认性 WIN。**  
所以这里的问题是**命名和角色混用**：操作上是 `SCALE_CONTINUE / SCALE_STOP`，文本上却叫 `WIN`。

混用时假阴性的方向，不能一句“更严”带过。令：

- 停止规则阈值：`T_s = max(2σ, 0.015)`  
  按你给的算法，`σ=1.078` 是 SD。
- 确认口径阈值：`L > 0.015`，等价于点估计要超过  
  `T_c = 0.015 + t_{0.975,n-1} * σ / sqrt(n)`

假阴性，即：确认口径通过，但停止规则不通过，发生在：

```text
T_c < Δ ≤ T_s
```

这要求 `T_s > T_c`。只有这个区间存在时，把停止规则当 WIN 才会产生假阴性。  
若 `T_s < T_c`，方向反过来：会产生假阳性。

你这个 pilot 的数字：

- `T_s = max(2×1.078, 1.5) = 2.156pp`
- `T_c = 1.5 + 2.201×1.078/√12 = 1.5 + 0.685 = 2.185pp`

所以在这里：**停止规则反而比确认口径松 0.029pp，不是更严。**  
因此 D1 的“放大线口径更严”在这个实例上不成立。pilot 两法都 fail，不是因为停止规则更严导致的假阴性。

---

## Q2：已存在的负判决里，哪一条在更宽口径下会翻正？

在你给的**可核数据**里：**没有一条能翻成任一声明过的 WIN。**

逐一：

### 1）蒸馏 v2 pilot

- 放大线：`Δ=0.6366 ≤ max(2.156,1.5)` ⇒ fail。
- 门口径：`L=0.6366−0.685=−0.048 < 0.015` ⇒ fail。
- 即使把 δ_min 降到 0，用双侧 95% 下界，`L=−0.048<0` ⇒ 仍 fail。
- 只有改成“点估计 > 0”或“单侧 95% 下界 > 0”，才会变成描述性正：  
  `L_one-sided = 0.6366 − 1.796×1.078/√12 = 0.078 > 0`。  
  但这不是任何已声明 WIN 口径，事后采用就是挑口径。

**结论：pilot 不翻正为 WIN。**

### 2）3B 数据侧六败

你只给了“六败”，没给每条的 paired deltas。**不能判。** 可复跑判据如下：

对每条失败记录，取原始配对差 `d_i`，注意必须是同一 seed/ruler 的 treatment−control：

```python
n = len(d)
Δ = mean(d)
s = stdev(d, ddof=1)
L = Δ - t.ppf(0.975, n-1) * s / sqrt(n)

gate_win = (L > 0.015) and (k_seeds >= 5)
stop_win = (Δ > max(2*s, 0.015))
```

如果 `gate_win` 或 `stop_win` 为真，才有翻正候选。注意：若 `k_seeds < 5`，官方门 `:502` 会把胜降为不可区分，所以即使 `L>0.015` 也不是 WIN。

### 3）rank64 非增益

同样：没数字，不能判。  
但有一点已可判：**无预注册**。所以它本来就不该产生确认性 WIN。  
即使解除 `k<5`，也只是“可以算”，不是“有权判胜”。要翻正，必须同时满足：

- 有原始 paired deltas；
- 有一个**事前冻结**的适用口径；
- 按该口径重算为 WIN。

目前三者不齐。  
所以：**不能列任何一条为已翻正。** 其他两条若不跑上述公式，就是未判定，不是“大概不会”。

---

## Q3：r64-vs-r16 无预注册·4-seed，唯一该怎么判？

**唯一不违反“不事后挑口径”的做法：不判 WIN/LOSS，只做探索性描述。**

具体：

1. 该对比标记为 `exploratory / no confirmatory decision`。
2. 主读出不是汇总 Δ 的 WIN，而是你真正关心的退化是否跨 seed 复现：
   - 对每个 seed 定义一个事前写清楚的布尔量 `B_s`：  
     `B_s = 1` 当且仅当该 seed 上出现“r16 随 sign(t)、r64 随 sign(te_ex)”的退化模式。
   - 统计 `m = Σ_s B_s`，`s=1..4`。
3. 描述性判词只允许：
   - `m=4`：退化模式 4/4 seed 复现，但这是描述性，不是 WIN。
   - `m<4`：未复现。
4. 两套阈值只放附表，作为旁证，不产生“胜/负”判决。
5. 工程结论只能写：`NO_CONFIRMATORY_GAIN`。

如果你硬要给二元结论，唯一安全结论是：**非确认增益。**  
不能说“两法并列所以两法都可判胜”；那仍然给事后挑口径留门。

---

## Q4：若①与②必须统一：谁改谁、出数前还是出数后、冻什么？

**②改。**  
官方确认口径① `paired_t_ci` 不动。蒸馏放大线的 `Δ > max(2σ,1.5)` 改成 `SCALE_CONTINUE / SCALE_STOP`。  
若蒸馏线也要确认性 WIN，则必须显式引用①：`paired_t_ci`、`δ_min=0.015`、`k>=5`、`L>δ_min`。

**时间：下一轮出数前。**  
当前已出数的 pilot、3B 六败、rank64 不能事后翻案；只能加注“这是 legacy 命名/停止规则，不是确认性 WIN”。

### 1 文件 + 1 断言

**文件：** `docs/mc4-decision-criteria-registry-20261013.json`

至少冻结：

```json
{
  "distill-v2-scale71": {
    "question": "continue recursive scale-up?",
    "decision": "SCALE_CONTINUE_STOP",
    "criterion": "delta_pp > max(2*sigma, 0.015)",
    "win_label": false
  },
  "distill-v2-confirmatory": {
    "question": "confirmatory gain?",
    "decision": "WIN_LOSS_INCONCLUSIVE",
    "criterion": "paired_t_ci",
    "delta_min": 0.015,
    "min_k": 5
  },
  "rank-r64-vs-r16": {
    "question": "descriptive rank degeneration?",
    "decision": "NO_CONFIRMATORY_GAIN",
    "criterion": null
  }
}
```

**断言：** 放在 `scripts/mc4_decision_gate.py` 返回 `WIN` 之前，必须实际执行：

```python
assert result.label != "WIN" or (
    result.criterion == "paired_t_ci"
    and result.k >= 5
    and result.L > 0.015
)
```

如果 `criterion == "scale_stop"`，则只允许返回 `SCALE_CONTINUE / SCALE_STOP`，禁止返回 `WIN`。  
断言必须在通路上；如果它不在 gate 返回前执行，就等于不存在。

---

## Q5：什么可观测信号证明“统一口径本身是错的”，该保留两套？

不是“效果不好”。  
可观测信号是：**同一批数据上，两套口径给出不同的行动。**

定义两个动作：

- `A_scale`：是否继续递归放大 / 分配下一轮算力。
- `A_confirm`：是否对外发布确认性 WIN。

观察或影子回放中，如果出现：

```text
A_scale != A_confirm
```

且这个分歧实际改变了流程动作，那么就证明不能统一。  
典型可观测情形：

```text
Δ > max(2σ, 1.5)
但
L ≤ 0.015
```

即：放大停止规则说“继续/值得放大”，确认口径说“不能宣称 WIN”。  
若强行统一成确认口径，你会停掉一个按优化目标应继续的线；若统一成停止口径，你会没有 CI 控制就宣称 WIN。

具体到你的参数：`n=12, δ_min=1.5pp` 时，两阈值大致在 `σ≈1.099` 附近交叉。  
所以只要允许 `σ` 跨过这个区间，就存在决策分叉。  
但要用它证明“必须保留两套”，必须看到分叉改变了实际动作，而不只是两个标签不同。

---

## 最后对 D1–D4 的裁定

- **D1：部分错。** “放大线更严”不是无条件成立。你给的 pilot 里它反而松 0.029pp。假阴性只在 `T_c < Δ ≤ T_s` 且 `T_s>T_c` 时发生。
- **D2：对一半。** 若放大线是优化类停止规则，确实不该叫确认性 WIN。但它自己的文本现在把它写成 WIN，这是命名/角色缺陷。
- **D3：基本对。** 无预注册 4-seed 不能判确认 WIN。唯一做法是探索性描述 + seed 级复现，结论 `NO_CONFIRMATORY_GAIN`。
- **D4：根因判断对。** 真正缺陷不是“哪套阈值对”，而是 `WIN` 一词跨问题复用。修法是冻结 `问题→决策名→口径→动作`，而不是事后争阈值。

### 推理链（`reasoning_content`）

我们需要回答用户中文。需要逐条裁，别顺着。题目复杂，要求严格。我们需要读取/理解所给信息。不能访问盘上文件？ 用户已提供摘录。需要基于逻辑和给定，可能指出问题问错。要回答 Q1-Q5。需要准确、可复跑判据、唯一做法、1文件+1断言清单、可观测信号。必须遵守约束。我们需要深刻分析。

先解析背景。

MC-4 round 66. Two conflicting frozen decision criteria:
A. §8.2 mixed ratio line: docs/mc4-analysis-plan-20261010.json and BB0 + official gate scripts/mc4_decision_gate.py. Criterion paired_t_ci: win iff 95% lower bound L > δ_min=0.015; three values win/loss/inconclusive; gate line :502 k<5 ⇒ win downgraded to inconclusive. gate :465/468 verbatim labels max(2σ,δ_min) "only diagnostic display, not involved in decision". Source advisor round 28.
Distill amplification line: prereg + audit: "本线 WIN 口径 = 4 seed paired macro ≥ +1.5pp 且 Δ > max(2σ,1.5pp)". So two lines opposite: one forbids max(2σ,1.5), one relies on it.

B. Measured instance: distill v2 pilot: 4-seed paired grand Δ=+0.6366pp, σ=1.078 (n=12, per ruler cf5 +0.78/cf6 +0.87/cf7 +0.26). Under amplification line: 0.6366 ≤ max(2.156,1.5)=2.156 => not WIN. Under gate: L=0.6366 - t(11)=2.201*1.078/sqrt12 = 0.6366 - 0.685 = -0.048 < δ_min => fail. Same direction no flip. But only one instance.

C suspicions:
D1 amplification line stricter (point estimate >2σ, not CI lower > δ_min) => stricter systematically may false negative. User instruction② find false negative.
D2 but two lines may intentionally differ — amplification line is stopping rule for recursive scale-up, not confirmatory WIN (criterion 30: optimization tasks only write stop condition) => maybe shouldn't unify.
D3 r64-vs-r16 rank ablation same 71 corpus, r=64 vs r=16, 4 seed, no prereg (both plans §8.2 arm seeds=20261021-25; prereg only covers amplification arm itself) => no official criterion. Leaning: descriptive, real question = degeneration "r16 follows sign(t), r64 follows sign(te_ex)" cross-seed reproduce? + two methods side by side, conclusion = non-gain (both criteria same direction; k=4 both cannot win) => don't cherry-pick.
D4 suspect real defect not which criterion right, but one-size-fits-all criterion reused across lines — two lines answer different questions, share word WIN => misread.

Need answer Q1-Q5.

We need decide if D1-D4 confirmed/refuted. Need maybe Q1: The distill line's `Δ > max(2σ,1.5)` is stopping rule or confirmatory WIN criterion? User says prereg §3 + audit line says "本线 WIN 口径 = ..." so by its own declared rules, it's WIN criterion, not merely stopping. But criterion 30 says optimization tasks only write stopping conditions. Need reconcile: If it calls WIN, then for that line it's a WIN criterion; if line is optimization/scale-up, then WIN is being used as stop/go gate. Mixing with confirmatory gate would induce false negatives in stricter direction: point > 2σ threshold vs CI lower > δ_min. But the magnitudes: max(2σ,1.5pp) with σ is SE? They define σ=1.078 maybe standard deviation of paired macro? Δ > 2σ (not 2SE?) Wait careful. In B, amplification line: Δ > max(2σ,1.5pp). They compute 2×1.078 = 2.156. Gate: L = Δ - t * σ/√n. If σ is standard deviation? They divide by sqrt(12). The gate uses paired_t_ci with L = mean - t * s/√n. The amplification line uses Δ > max(2σ,1.5pp), where σ maybe per-seed/ruler std? If σ=1.078 is standard deviation across 12? Then threshold 2σ = 2.156 pp, much larger than 2*SE = 0.622. Thus much stricter. But if σ is SE? They say σ=1.078 (n=12), gate computes σ/√12. So σ is sample SD. Distill line uses 2σ not 2SE? It says "4 seed 配对 macro ≥ +1.5pp 且 Δ > max(2σ,1.5pp)" maybe σ is standard error? But they compute 2×1.078 = 2.156; yes treating σ as SD. Need not fix.

Q1 asks: Is amplification line's `Δ > max(2σ,1.5)` a stopping rule or confirmatory WIN criterion? "二者若混用，会在哪个方向上产生假阴性？" We need say: According to its own text "本线 WIN 口径", it is a WIN criterion for that line. But if the line is optimization/recursive scale-up, its proper role should be a stop/go rule; then calling it WIN is a category error. Mixing: if a confirmatory-like analysis uses this stopping rule as WIN, because threshold point estimate > max(2SD,1.5) is generally stricter than CI lower > δ_min? Need prove direction. It can produce false negatives (fail to declare true positive) when true effect δ > δ_min but point estimate not > 2σ; especially low n/high variance. But not universally? Need examine. For confirmatory paired_t_ci, win iff L > δ_min. For stopping rule, win iff Δ > max(2σ,1.5). Which is stricter? Not always: if σ small, threshold max(2σ,1.5) = 1.5pp, δ_min=1.5pp? Wait δ_min=0.015=1.5pp. Gate win L > δ_min=1.5pp. Stopping win Δ > max(2σ,1.5). If σ very small (<0.75pp), threshold 1.5, same nominal but point estimate >1.5 vs L>1.5. Since L = Δ - t*SE < Δ, stopping is less strict? Actually if threshold 1.5, stop win requires Δ>1.5; gate requires L>1.5 => Δ > 1.5 + t*SE, stricter. So stopping can be looser if σ small. If σ large, threshold 2σ, compared gate L >1.5. Example σ=1.078, n=12, SE=0.311, t=2.201, gate needs Δ > 1.5 +0.685=2.185. Stopping needs Δ >2.156. Almost same. Wait user computed gate fail for Δ=0.636, not relevant. For δ_min=1.5, gate threshold on Δ = δ_min + t*SE = 1.5+0.685=2.185. Stopping threshold 2σ=2.156. So stopping slightly looser in this instance! But user D1 says stricter. Need be careful: They compare `Δ > max(2σ,1.5)` vs `L > δ_min`. With n=12, σ=1.078, stopping threshold Δ>2.156; gate threshold Δ>2.185 (for δ_min=1.5). So stopping is not stricter here. However if gate line maybe δ_min=0.015 = 1.5pp, yes same. So D1's claim "放大线口径更严" may be false in this instance. Wait they said "按门口径：L=... < δ_min ⇒ fail" with δ_min perhaps 0.015? Yes 1.5pp. L=-0.048 <1.5 fail. The threshold for gate Δ is δ_min + t*s/√n =1.5+0.685=2.185. Stopping threshold =2.156. So stopping is slightly less strict (requires 2.156 vs 2.185). But both fail. So D1 may be wrong. Need answer Q1 direction: mixing stopping rule as confirmatory WIN can produce false negatives relative to? If stopping rule `Δ > max(2σ,1.5)` vs gate `L > 1.5`: Which direction? Need derive. Let n=4 seeds? But n=12? They say n=12 (4 seed × 3 rulers). t maybe df=11. Stopping uses 2σ where σ is SD across 12? Gate uses t * s/√n. Threshold compare:
Stop requires Δ > max(2σ, δ_min).
Gate requires Δ > δ_min + t_{n-1} s/√n.
With δ_min=1.5. If 2σ > δ_min, stop threshold =2σ. Gate threshold = δ_min + t s/√n. Since s=σ? If same σ. Which is larger depends: 2σ vs δ_min + t σ/√n. For n=12, t/√n =2.201/3.464=0.635. Gate threshold =1.5+0.635σ. Stop=2σ. Stop stricter if 2σ > 1.5+0.635σ => 1.365σ >1.5 => σ>1.099. For σ=1.078, stop slightly looser. For n=4 (if 4-seed paired macro with σ across 4), t/√4=t3/2=1.591; gate threshold=1.5+1.591σ; stop=2σ; stop stricter if 2σ>1.5+1.591σ =>0.409σ>1.5 =>σ>3.67. So for typical σ<3.67, stop is looser than gate. Hmm. But user's D1 says stricter. Need not agree. But Q1 asks "二者若混用，会在哪个方向上产生假阴性？" If stop rule used as confirmatory WIN, it can be either stricter or looser depending σ,n,δ_min. Need give exact condition. False negative relative to gate when stop threshold > gate threshold, i.e. max(2σ,δ_min) > δ_min + t_{n-1} s/√n. If s=σ. Equiv 2σ > δ_min + t σ/√n and 2σ>δ_min. If σ large enough. If stop threshold lower, it can cause false positives relative to gate. But "假阴性" specifically: true positive under correct gate (L>δ_min) but stop fails (Δ ≤ max(2σ,δ_min)). This happens when Δ > δ_min + t s/√n but Δ ≤ max(2σ,δ_min). That requires max(2σ,δ_min) > δ_min + t s/√n, i.e. 2σ > δ_min + t s/√n (assuming 2σ > δ_min). For n=12, σ>1.099. In user's instance σ=1.078 just below; not false negative by this comparison. But they failed both. However if n=4, t3/2=1.591, need σ>3.67. Usually not. So stop rule is often looser than gate, so mixing it as WIN would tend to false positives, not false negatives, for δ_min=1.5 and n=4/12? Wait if n=12, t/√n=0.635, stop threshold 2σ vs gate threshold 1.5+0.635σ. For σ=1.078, stop 2.156, gate 2.185; stop looser. For σ=2, stop 4, gate 2.77; stop stricter. So depends.

But maybe they compare "stricter" in sense point estimate vs CI lower with same threshold 1.5: stop requires Δ>1.5, gate requires L>1.5. For fixed threshold, point >1.5 is less strict than L>1.5 (since L<Δ). But stop uses 2σ which can be >1.5. So not simply. Need answer carefully: D1 as written is not established; "更严" is not universally true. Need compute exact crossover. The false-negative direction: If stopping rule is applied as confirmatory WIN, false negatives occur only in region `δ_min + t s/√n < Δ ≤ max(2σ, δ_min)` (assuming paired_t_ci correct). That requires high dispersion relative to n. For the pilot n=12, σ=1.078, threshold stop 2.156, gate threshold 2.185; no such region; stop is 0.029pp looser, not stricter. For n=4, if σ same 1.078, stop threshold 2.156, gate threshold=1.5+3.182? Wait df=3 t=3.182; t/√4=1.591; gate threshold=1.5+1.591*1.078=3.215. Stop is much looser. So false positives risk. But their n=12? They say 4-seed paired grand, n=12 (3 rulers). For 4 seeds paired macro maybe n=4? The prereg says 4 seed paired macro. But they used n=12 per ruler. Need maybe not overfocus.

Q1 also asks if stopping rule vs confirmatory WIN. The line's own text says "本线 WIN 口径 = ..." so by "先读它自己声明的规矩", for that line it is a WIN criterion, not merely stopping. But the meta-rule "优化类任务只写停止条件" suggests if this line is optimization/scale-up, then calling it WIN is a naming defect; its operational use is stop/go. Answer: it is *declared* WIN for distill scale-up, but if the task class is optimization, it should be treated as stop rule. Mixing: using stop rule to report confirmatory WIN (or vice versa) creates false negatives/positives depending threshold. For this exact pair, the false-negative risk is not from "stricter" universally; need condition. If one must state direction: treating stop rule as confirmatory WIN will produce false negatives only when stop threshold > CI threshold; false positives when stop threshold < CI threshold. For n=12, σ=1.078, δ=1.5, stop threshold 2.156 < gate threshold 2.185, so it would not create false negative in the region; it is marginally more permissive. But because both fail at Δ=0.636, no false negative there. Need maybe say D1 not confirmed.

Q2: "已经存在的负判决里（我能枚举的：蒸馏 v2 pilot 未达 WIN · 3B 数据侧六败 · rank64 非增益），有哪一条在更宽口径下会翻正？请给可复跑的判据（⛔ 不给『大概不会』）。"

We need identify which negative decisions would flip under wider criterion. We only have data for distill v2 pilot. 3B data side six failures and rank64 non-gain no numeric details. We cannot compute. Need answer: Based on given numbers, only candidate is distill v2 pilot? Under wider gate? Let's see: Under gate paired_t_ci, win iff L > δ_min=1.5pp. For pilot Δ=0.6366, L=-0.048. To flip positive under any "wider" criterion? If wider means lower δ_min? The gate's δ_min=0.015 = 1.5pp. If δ_min were 0, L=-0.048 <0 still fail. If one-sided p? Not win. If criterion is just point estimate >0? Then Δ=0.6366>0, would flip to "positive" descriptively. But official gate with δ_min=0? No. Under amplification line, fail. So "在更宽口径下会翻正" — if wider = point estimate positive and no multiplicity? It would be positive but not WIN. But "负判决" likely "未达 WIN" not "negative". Need distinguish: Distill v2 pilot fails both declared WIN criteria; cannot flip to WIN under any criterion that enforces positive lower bound >0 (L=-0.048). It could flip to "descriptive improvement" (Δ>0) but not confirmatory WIN. 3B六败 and rank64 non-gain: no numeric evidence. We cannot give "大概不会"; we can give exact runnable判据: For each, recompute from raw paired deltas. The condition for a negative under gate to flip under the "wider" alternative (amplification line? Actually amplification may be wider for small σ? Need define) is:
- Gate-negative but amplification-WIN: exists if `Δ > max(2σ,1.5)` and `L ≤ 1.5`. Since amplification threshold can be lower than gate threshold when `2σ < 1.5 + t s/√n` and `max(...) < Δ`. For n=12, threshold stop < gate if σ<1.099. So a result with Δ between stop threshold and gate threshold would be gate-negative but amplification-positive. For pilot Δ=0.636, no.
- Gate-positive but amplification-negative: if Δ > L? condition `L>1.5` and `Δ ≤ max(2σ,1.5)`; requires `max > Δ`, but since L>1.5 implies Δ>1.5+tSE, possible if 2σ large.
But Q2 asks negative decisions flip positive under wider criterion. Need enumerate:
1. Distill v2 pilot: under any confirmatory criterion with δ_min=1.5 and α=0.05 paired CI, no: L=-0.048. Under δ_min=0? no. Under wider one-sided 95%? One-sided lower? They computed two-sided? paired_t_ci 95% lower L = mean - t_{0.975,11} SE. One-sided 95% lower would mean - t_{0.95,11} SE = 0.6366 - 1.796*0.311=0.078? Wait SE=1.078/√12=0.3112. t95 one-sided df11=1.796; L=0.6366 -0.5589=0.0777 >0. So under one-sided 95% vs 0, it flips to positive. But δ_min=1.5, still fail. If "wider" means one-sided and δ_min=0, yes. But official uses δ_min=1.5. Need mention exact: To flip WIN at δ_min=1.5, need L>1.5; current Δ is 0.6366, impossible unless reduce σ/n or δ_min. Need Δ > 2.185 for gate (n=12). So no.
Under amplification line, threshold 2.156; current 0.636. No.
Under another wider "point >0 and no threshold" yes.
2. 3B data six failures: need raw values. Cannot assert. Re-runnable判据: for each, compute `paired_delta.json` from run manifests: Δ_i = metric(seed_i,treatment)-metric(seed_i,control); Δ = mean; s = sd; n = number paired units. Gate flip if `Δ - t_{0.975,n-1} s/√n > 0.015` (or >δ_min). If checking amplification flip: `Δ > max(2s,0.015)`. Provide command/script? We can specify file/field. Need maybe use official gate script with flags? We don't know CLI. But can say run `scripts/mc4_decision_gate.py --line §8.2 --input <raw paired deltas> --delta-min 0.015` and `--criterion amplification`? But if script doesn't support? We can give an assertion formula. "可复跑判据" means exact formula and input file. We can state: for each candidate, load `<run_dir>/paired_deltas.json` (or the file the gate already reads), recompute with `t.ppf(0.975, n-1)`. Flip under wider criterion only if `mean - t*std/sqrt(n) > δ_min` (for gate) or `mean > max(2*std,1.5pp)` (for distill line). Since only pilot numbers supplied, only that one is computable; it does not flip to WIN. 3B六败/rank64 require data; if no raw paired deltas with seeds/rulers, they are unevaluable, not exonerated.

But user asks "有哪一条在更宽口径下会翻正？" We can answer: 在你给出的可核数据中，没有。唯一可算的蒸馏 v2 pilot 在门槛 δ_min=1.5pp 的两套口径下都不翻；甚至在 δ_min=0、双侧95%下也不翻（L=-0.048）。只有把口径改成“点估计>0”或“单侧95% vs 0”才会翻成描述性正，但这不是任一声明 WIN 口径。其他两条无法从你提供的信息判定；要判必须跑公式，不能“大概不会”。 So maybe no known negative flips. But be careful: They ask "有哪一条在更宽口径下会翻正？" If "更宽口径" maybe gate line vs distill line. Distill line might be wider for σ=1.078? We computed stop threshold 2.156 vs gate 2.185, so distill line is slightly wider. But pilot Δ=0.636, no. 3B六败 maybe could flip if amplification threshold wider; unknown. Need say "不能列任何一条为已翻正；可复跑判据如下." That satisfies.

Q3: r64-vs-r16 no prereg·4-seed, how to judge without violating no post-hoc criterion selection? Give unique method (not "看情况"). Need decide. User leans descriptive + two methods side by side + conclusion = non-gain. We need perhaps confirm or refute. Need propose唯一做法. Since no prereg, cannot make confirmatory WIN. Official gate requires prereg? They say no official口径. The only valid unique method: Treat as exploratory/descriptive; do not issue WIN/LOSS. Pre-specify? But "无预注册" and already have data. To avoid post-hoc cherry-picking, freeze the readout before computing? Too late? Maybe can use "blind decision rule": Use the same gate §8.2? But that would be post-hoc choosing if not preregistered. Since no prereg, no confirmatory decision. The unique做法: report both criteria side-by-side, no winner; primary endpoint = pre-specified? But no pre-spec. The real question is degeneration cross-seed reproducibility. Need define exact: For each seed and ruler? The claim "r16 follows sign(t), r64 follows sign(te_ex)"—this is mechanistic. The ablation question is whether rank affects which signal is used. We can judge: For each seed, compute sign agreement: `sign(r16 - base?)`? Wait "r16 随 sign(t) · r64 随 sign(te_ex)" means perhaps rank affects treatment effect direction? Need infer. They mention rank消融: same 71 corpus, r=64 vs r=16, 4 seed. "真问题 = 退化『r16 随 sign(t) · r64 随 sign(te_ex)』是否跨 seed 复现". So they want test whether that pattern reproduces across seeds. Unique method: Use sign test across 4 seeds? But n=4, p min? If 4/4 same sign, one-sided sign test p=1/16=0.0625 >0.05; cannot win. If require all 4 seeds show pattern and no seed contradicts, then descriptive. But "唯一做法": pre-specify a "non-inferiority"? Hmm.

Need answer Q3: Since no prereg, the only non-post-hoc way is to not use WIN/LOSS. Freeze the analysis as descriptive: primary quantity = per-seed paired difference r64 - r16 (or the degeneration sign) on the same 71 instructions, with all seeds/rulers listed. Decision rule: report point estimate, paired CI, and seed-level signs; declare "no confirmatory gain" unless a preregistered criterion exists. But that is kind of "看情况"? We need give unique. Could say: Use the existing official §8.2 gate as *descriptive reporting only*, not as decision, because it's not preregistered for this contrast. The唯一判断 for "non-gain" is: if the 95% paired CI for Δ(r64-r16) includes 0 or lies below δ_min? Wait no prereg. But we can still compute. To avoid post-hoc, do not choose δ_min after seeing data. But official δ_min=1.5pp is already in plan for §8.2 arms. Is it applicable? The rank ablation uses same 71 corpus but not in prereg. Could use δ_min=1.5pp from §8.2? But that's a post-hoc transfer. User says two plans are §8.2 arm seeds; prereg only covers amplification arm itself. So no official. If we use δ_min=0.015 anyway, k=4 so win impossible (gate k<5 downgrades). Thus conclusion non-gain. But that might be using a criterion not pre-registered. To avoid cherry-picking, we can say: Because no prereg, no criterion can yield WIN. So the only allowed decision is "not a confirmatory WIN"; report two prespecified? Wait none. Report both gates? That still side-by-side. The unique method: 
1. Freeze endpoint and contrast now: Δ_seed = metric(r64) - metric(r16) on same 71 instructions, per seed, no ruler selection; aggregate = arithmetic mean over 4 seeds. 
2. Do not call WIN/LOSS. 
3. For audit, compute and report both: (a) paired_t_ci with δ_min=1.5pp, k=4 -> cannot WIN by gate :502; (b) amplification threshold Δ > max(2σ,1.5pp) -> cannot WIN if Δ? unknown. But no decision.
4. The only conclusion permitted: "descriptive non-confirmatory; no gain claim." If the sign degeneration reproduces in all 4 seeds, report that as a descriptive mechanistic signal, not WIN. 
This is unique and avoids post-hoc. We can state: If forced to give a binary "gain/non-gain", use the most conservative intersection: "non-gain" because neither method can yield WIN under k=4 and no prereg. But wait if both methods could yield WIN? k=4 gate downgrades; amplification line may allow WIN with 4 seeds? It says 4 seed paired macro ≥ +1.5pp and Δ > max(2σ,1.5pp). It doesn't have k<5 downgrade? It is for 4 seeds itself. But not preregistered for rank ablation. So no. The safe unique: "Not eligible for WIN; descriptive only." That aligns.

But user asks "该怎么判才不违反『⛔ 不事后挑口径』？给唯一做法". So answer: 唯一做法 = 不判 WIN/LOSS；判「是否跨 seed 复现退化」用 seed-level sign consistency，并预先冻结为：4/4 同向才说“复现”，否则“未复现”；计算两法只作旁证，结论始终非确认增益。 Need maybe define sign consistency exactly: For each seed s, compute `d_s = metric_r16(s) - metric_r64(s)`? Need sign(t) and sign(te_ex) maybe. Without exact variables, can say: Primary = per-seed indicator `I_s = 1` if the sign of the r16-vs-r64 difference is predicted by `t` and the r64-vs-r16 difference by `te_ex` (or whichever exact degeneration claim is frozen in a file before reading outcomes). Since no prereg, freezing now after seeing data? But the user already saw data? They mention leaning. To avoid post-hoc, maybe we can freeze a "readout spec" now but data already known. That's not prereg. However the only non-post-hoc is to not select a criterion. If we freeze after seeing data, it's post-hoc. But for exploratory, it's allowed if labeled exploratory. So unique: label exploratory, no confirmatory inference. That is safe.

Q4: If ① and ② must be unified: who changes whom, before or after data, what to freeze? Give "1 file + 1 assertion" checklist.

We need identify ① and ②? ① likely §8.2 gate? ② distill amplification line? User says "若①与②必须统一：谁改谁..." In prompt, A mentions §8.2 and distill. ①/② maybe two口径? We can map: ① = §8.2 official gate `paired_t_ci`; ② = distill scale-up line `Δ > max(2σ,1.5pp)`. Need decide who changes whom. Based on criteria: optimization tasks only write stopping conditions; confirmatory WIN should use CI lower bound; stopping rule should not be named WIN. So distill line should change: do not call `Δ > max(2σ,1.5pp)` WIN; rename to `CONTINUE/STOP` or `scale-up gate`. If a confirmatory distill WIN is needed, use `paired_t_ci` with preregistered δ_min (maybe 1.5pp) and k≥5. The official gate §8.2 should not adopt stopping rule. So ② changes to ①? Actually ① is official gate; ② is stopping rule. So "②改：把 WIN 改为 SCALE_CONTINUE/STOP；若需确认性结论，引用①的 paired_t_ci，不把 max(2σ,1.5) 当判决." Who changes whom: distill line changes, official gate unchanged. Before or after data: before next readout; cannot retro-fix current pilot? For current pilot, after data, can only relabel as stop rule, not confirmatory WIN. To freeze: 1 file: e.g. `docs/mc4-criteria-registry-20261013.json` (or update prereg) with mapping line->question->criterion->name. 1 assertion: in `scripts/mc4_decision_gate.py` add assertion that any result whose criterion is `scale_stop` cannot emit `WIN`, or if line is optimization, return `STOP`/`CONTINUE`; and confirmatory WIN requires `criterion=paired_t_ci` and `k>=5` and `L>δ_min`. Need "1 文件 + 1 断言"级清单. Could give:
- File: `docs/mc4-decision-criteria-registry-20261013.json` (or .yaml) fields:
  `line_id`: `distill-v2-scale71`; `question`: `continue recursive scale-up?`; `decision_name`: `CONTINUE_STOP`; `criterion`: `Δ > max(2σ,1.5pp)`; `not_a_win`: true.
  `line_id`: `distill-v2-confirmatory`; `question`: `is confirmatory gain?`; `criterion`: `paired_t_ci`; `delta_min`: 0.015; `min_k`: 5; `win_name`: `WIN`.
  `line_id`: `rank-ablation-r64-r16`; `question`: `descriptive`; `decision_name`: `NO_CONFIRMATORY_WIN`; `criterion`: `none`.
- Assertion: In gate script, before returning any `WIN`, assert `meta.criterion == "paired_t_ci" and meta.delta_min == 0.015 and k >= 5 and L > delta_min`; if `criterion == "scale_stop"`, return `STOP`/`CONTINUE`, never `WIN`. Or a single assertion: `assert not (result["label"] == "WIN" and result["criterion"] != "paired_t_ci")`. Also maybe if line in optimization, `assert "WIN" not in allowed_labels`. We need mention "出数前" for future, "出数后" only relabel. For current data, cannot retroactively unify; freeze registry before next readout. If must unify now, do it as an amendment with effective date after round 66, not applied retroactively to r64/r16 or pilot. Because after data, changing criterion to flip is post-hoc. So answer: ②改②? Actually distill line changes. Before next data. Freeze file and assertion. Do not change historical labels except add `legacy_label`? Maybe "出数后不要重判；只加转录注释". The question asks "若①与②必须统一：谁改谁、在出数前还是出数后、要冻什么？" We say: Official confirmatory口径①不动；②改为 stop rule / 或改为引用①作为 WIN。必须在出数前冻；当前已出数的只能保留原判 + 标注口径类型，不能事后翻案。 Freeze: registry mapping + gate assertion.

Need also address D4: one-size-fits-all criterion across lines. Confirm: Yes, root defect is criterion-name reuse. Two lines answer different questions: confirmatory vs scale-up stop. The word WIN is overloaded. Need not unify if questions differ. But if unified label, map question to criterion.

Q5: What observable signal proves "unifying criteria itself is wrong" (= should keep two sets)? User says don't say "if effect bad". Need identify observable signal. Need think.

If two lines answer different questions, unifying them would be wrong if their decision theoretic loss functions differ. Observable signal: There exists a result where `CONTINUE/STOP` and `WIN` must differ: e.g., a result that should continue scale-up (Δ > max(2σ,1.5) false? Wait continue if Δ > threshold? Actually stopping rule maybe if not reached threshold, stop? Need define. Suppose a result has point estimate large but CI lower ≤δ_min due to high variance. For optimization, you might continue/scale more because expected value high, but confirmatory WIN not yet. If unified to confirmatory WIN, you'd stop despite signal. Observable: `Δ > max(2σ,1.5)` but `L ≤ δ_min` (or vice versa) occurs. If such a result exists, one criterion says scale-continue, the other says not-WIN. Then keeping two sets is necessary to avoid false stop/false confirm. More generally, the observable signal is a non-empty set of outcomes where the two questions' optimal decisions differ; not merely labels. Specifically:
- If `Δ > max(2σ,1.5)` and `L ≤ δ_min`: scale-stop says go (or continue), confirmatory says fail. This is a "continue but not confirm" state. For optimization, you may want to allocate more runs; for confirmation, you cannot claim. If unified to confirmatory, you lose resource allocation signal. 
- If `L > δ_min` but `Δ ≤ max(2σ,1.5)`: confirmatory says WIN, stop says no-go? Wait if stop rule is threshold for continuing, then if Δ ≤ threshold, stop; confirmatory says yes. That state "confirm but stop" may be contradictory? If confirmatory WIN, you wouldn't need scale? But scale-up line might be about recursive distillation, not same question. Another observable: the two criteria have different thresholds; there are data points in between. But need "证明统一本身是错的" — not just different labels. Need show the decisions are not monotone transform of same quantity because objectives differ. Observable: a scheduled action changes depending on criterion: e.g., batch allocation, run continuation, release decision. If the action differs for same data, unifying forces a wrong action relative to the line's declared objective. The signal must be pre-specified: In a dry-run over historical MC4 outcomes, count cases where `stop_decision != confirm_decision`. If count >0 and the stop_decision is the one used to allocate compute, then unification would have changed compute allocation. That proves keeping separate roles (not necessarily separate thresholds) is required. But user asks "什么可观测信号证明『统一口径这件事本身就是错的』（= 该保留两套）？" We can answer: You need observe a "decision-relevant divergence" between the two questions, not just label divergence. Define:
  `D = 1{ scale_stop(Δ,σ,n) != confirm_win(L,δ_min) }` and `A = action that differs (continue/freeze/release)`. If `D=1` on any case where the scale line's action is used (continue recursive amplification) and the confirm line's action is used (external claim), then unifying would cause a wrong action in at least one context. If all historical/prospective cases have `D=0` for all feasible (Δ,σ,n) in the relevant range, then separate criteria are unnecessary. But there are always feasible ranges? Need compute. For n=12, δ=1.5, threshold crossover at σ=1.099; below that stop is looser; above stop stricter. So divergence exists for σ ≠ 1.099. Thus if σ varies, two criteria are mathematically not equivalent. But is that enough? It shows you cannot unify thresholds without changing decisions. But "该保留两套" maybe because questions differ, not just thresholds. Observable signal: a case with high variance and large point estimate: `Δ > max(2σ,1.5)` but `L ≤ δ_min`. For example Δ=2.2, σ=1.0, n=12: stop says yes (2.2>2.0), confirm L=2.2-0.635=1.565>1.5 actually win. Need find divergence. Let's derive examples.

For n=12, δ=1.5. Stop threshold T_s=max(2σ,1.5). Confirm threshold T_c=1.5 + 2.201σ/√12 =1.5+0.635σ. Compare:
- Stop stricter than confirm if T_s > T_c and T_s >1.5. For σ>1.099, T_s=2σ >1.5+0.635σ. So if Δ between T_c and T_s: confirm WIN but stop no? Example σ=1.5: T_s=3.0, T_c=2.453. Δ=2.6: confirm WIN (L=2.6-0.953=1.647>1.5), stop not (2.6≤3.0). This is "confirm but not continue" (maybe if stop threshold is for continuing, you'd stop despite confirmed gain? But if already confirmed, maybe you don't need recursive? Actually scale-up line might be about whether to recursively amplify; if confirmatory WIN but stop says no, maybe you stop because effect not >2σ? Hmm).
- Stop looser than confirm if σ<1.099, T_s=1.5 (or 2σ if σ>0.75) < T_c. For σ=1.0: T_s=2.0, T_c=2.135. Δ=2.1: stop says yes, confirm not. This is "continue but not confirm" — likely the key. For σ=1.078, T_s=2.156, T_c=2.185; Δ=2.17: stop yes, confirm no. So there exists a narrow band. Thus if you unify to confirmatory, you would stop a scale-up that passes stop rule; if unify to stop, you'd confirm without CI lower >δ_min. The observable signal is any run in that band. The pilot Δ=0.636 not in band. But future can be. To prove unification wrong, you need observe that the action you take in that band differs and one action violates the line's declared objective. But maybe user wants "not 'if effect bad'". We can give precise observable: "在历史或影子运行中，出现至少一个 pair 使得 `scale_stop=CONTINUE` 且 `confirm=NOT_WIN`，并且该 pair 的预算/继续决策实际由 scale_stop 驱动；或者 `confirm=WIN` 且 `scale_stop=STOP`，且外部发布由 confirm 驱动。若这种分叉从未影响任何 action，统一不统一只是命名。若影响 action，则必须保留两个决策函数（可以共享底层数据，不共享 WIN 标签）。" This is observable.

But Q5 wording: "⚠ 什么可观测信号证明「统一口径这件事本身就是错的」（= 该保留两套）？⛔ 不要「如果效果不好」。" We can answer: The signal is not effect; it's an action conflict. Predefine two actions: `A_scale` = run more recursive amplification / freeze for next round; `A_confirm` = issue external WIN/LOSS. Observe a case where the optimal action under the line's objective differs: e.g., `A_scale=continue` while `A_confirm=not_win`. If you unify, either you continue without confirmatory control (overclaim) or you stop despite scale signal (lost true positive). The existence of a single decision-relevant conflict in a dry-run over the full parameter grid (not necessarily happened yet) is enough mathematically; but "可观测" means on actual runs? Could be parameter grid. They ask observable signal. We can say: Run a dry-run over the frozen analysis records; compute `conflict = (scale_continue != confirm_win)`. If conflict occurs in any record whose action was actually taken, that proves unification would have changed action. If none, no evidence to keep two sets. Additionally, if the two criteria are mathematically non-equivalent over the allowed parameter space (which they are), then any demand to unify thresholds must specify which action to sacrifice; that's a policy choice not a data signal. But to prove "must keep two sets", need action conflict. 
Maybe also signal: "同一结果在两条线上被引用于不同决策：例如 pilot 被标为未达 WIN 但被用作继续放大（or not）." The pilot: under amplification line not WIN, but maybe stop rule says stop? If it was used as stop, then calling it WIN is wrong. If it was used to decide whether to continue recursive amplification, the label should be CONTINUE/STOP. If you unified to confirmatory WIN, you'd never continue with Δ=0.636; if actual policy did continue, conflict. Need not speculate.

Q1-Q5 need answer directly. Also maybe address D1-D4? The user asks "请逐条裁" and Q1-Q5. We should include a short "D1-D4 裁" before Q answers? The final should be structured. Desired oververbosity 5: moderately detailed. But prompt complex, need enough. We can do sections.

Need ensure not顺着. We need challenge assumptions. Key points:
- D1: not confirmed; "更严" is not universal. With n=12, σ=1.078, δ=1.5, stop threshold 2.156, gate threshold 2.185; stop is slightly looser. So false-negative claim needs exact condition. The pilot no flip.
- D2: likely correct in role, but its own text calls it WIN; so if it's optimization, the defect is naming. It should be stop/go, not confirmatory WIN. But "根本不该统一" only if questions/actions differ. If they differ, keep separate labels.
- D3: largely correct: no prereg => no confirmatory WIN. But "两法并列" can still create post-hoc space if you later pick one. Unique: report one primary? Since no prereg, primary is "no confirmatory decision"; for mechanistic degeneration use seed-level sign consistency as exploratory. Don't say two法并列 as if both eligible for WIN; label as descriptive only.
- D4: correct but incomplete: root defect is overloading "WIN" and undefined decision role; not "which threshold is right". Need criterion registry mapping question→decision label→threshold→action.

Need answer Q1: 
- The string `Δ > max(2σ,1.5pp)` in distill prereg is declared as "本线 WIN 口径". So per its own rules, it is not merely diagnostic; it is the decision rule for that line. But if the line is optimization/scale-up, criterion 30 says it should be written as stop condition. So the correct裁定: operationally it is a scale/stop gate; nominally it is misnamed as WIN. 
- Mixing with confirmatory gate: If used as confirmatory WIN, false negative relative to `paired_t_ci` only when stop threshold > CI threshold. Formula:
  Let `T_s = max(2σ, δ_min)` (with σ = SD used in prereg; if σ is SE, replace accordingly). Let `T_c = δ_min + t_{1-α/2,n-1} σ/√n` (for paired_t_ci). A true positive under confirmatory but stop-fail exists when `T_c < Δ ≤ T_s`. Requires `T_s > T_c`. For n=12, δ=1.5, t=2.201, crossover `2σ > 1.5 + 0.635σ` ⇒ σ>1.099. For n=4, crossover σ>3.67. If σ below crossover, mixing is not false-negative; it can be false-positive. In pilot σ=1.078, so no false negative from this pair; stop threshold is 0.029pp looser. But both fail anyway.
Need mention if σ in stop rule is standard error rather than SD, then compare `2σ_SE` vs `t σ_SE`? If σ is SE, stop threshold =2SE, gate threshold=δ+t SE; for n=12, 2SE vs 1.5+2.201SE; stop much looser. But given they multiply by 1.078 as SD, assume SD.

Q2:
- Enumerate:
  * 蒸馏 v2 pilot: under gate: L=-0.048, fail at δ_min=1.5. Under stop: Δ=0.6366 ≤2.156, fail. Under δ_min=0 two-sided fail; under one-sided 95% vs 0 L=0.0777 >0, so flips only if "wider" means one-sided vs zero. Not any declared WIN. So no.
  * 3B data six failures: cannot be judged from provided info. Need raw paired deltas. Provide exact判据:
    For each failure i: load its paired deltas `d_ij` over seeds/rulers. Compute `Δ=mean(d)`, `s=sd(d,ddof=1)`, `n=len(d)`. Gate flip if `Δ - t.ppf(0.975,n-1)*s/sqrt(n) > 0.015` (with k≥5? If k<5, gate :502 forces inconclusive, so no WIN; but if checking wider, use δ maybe). Stop flip if `Δ > max(2*s,0.015)`. If either condition not met, no flip. If raw d not available, verdict "unevaluable".
  * rank64: same; also no prereg so not eligible for WIN regardless. Under gate k=4 => cannot WIN. Under stop maybe could pass, but no prereg. So no confirmatory flip.
- Conclusion: No known negative flips to WIN under the two declared口径. Only possible "flip" is semantic descriptive positive for pilot if you abandon δ_min and use point>0/one-sided vs0; that would be post-hoc, not allowed.

Q3:
- Unique做法: Because no prereg, do not make WIN/LOSS. Declare exploratory. Freeze the primary descriptive question now? But if already seen, label as exploratory. The唯一 allowed decision: "no confirmatory gain" (or "not eligible for WIN"). Compute two criteria only as descriptive side-by-side. For mechanistic degeneration, use seed-level sign consistency: freeze `I_s` per seed; report `m=#{I_s=1}` out of 4. If m=4, say "复现（描述性，4/4）"; if m<4, "未复现"; never call WIN. This is unique and avoids post-hoc criterion. If forced binary, "非增益/无确认增益". But wait if m=4 sign test p=0.0625, not significant at 0.05. So even 4/4 cannot be confirmatory. That's fine. 
- Should we use two法 side by side? Not as decision. If you "两法并列, conclusion non-gain", it might still be okay if both are labeled descriptive. But to avoid post-hoc, state no criterion selection. The唯一做法 is "no confirmatory decision; one descriptive readout (seed sign reproducibility) + raw per-seed deltas; both thresholds only in appendix." 
- Provide exact: `m = Σ_s 1[sign(r16_s - r64_s) == sign(t_s)? ...]` but variables unclear. We can phrase with placeholders: "把退化陈述写成逐 seed 的布尔量 `B_s`，不选 ruler，不用汇总 Δ 判 WIN。`B_s` 的定义必须在看 seed 结果前冻结（若已看，则标 exploratory）。" But user wants unique. We'll state.

Q4:
- Who changes whom: ② (distill scale-up line) changes; ① (official §8.2 gate) remains the only confirmatory WIN. ②'s `Δ > max(2σ,1.5pp)` is renamed `SCALE_CONTINUE` or `SCALE_STOP`; if a confirmatory distill WIN is needed, use `paired_t_ci` with preregistered δ_min and k≥5.
- Before data: for future rounds, before next readout. Current round: cannot retroactively apply; only annotate historical labels as legacy/misnamed; no flipping.
- Freeze: 1 file + 1 assertion.
  File: `docs/mc4-decision-criteria-registry-20261013.json` with mapping:
```
{
 "distill-v2-scale71": {"question":"continue recursive scale-up?","decision":"SCALE_CONTINUE/STOP","criterion":"delta > max(2sigma, 0.015)","win_label":false},
 "distill-v2-confirmatory": {"question":"confirmatory gain?","decision":"WIN/LOSS/INCONCLUSIVE","criterion":"paired_t_ci","delta_min":0.015,"min_k":5},
 "rank-r64-vs-r16": {"question":"descriptive rank degeneration?","decision":"NO_CONFIRMATORY_WIN","criterion":null}
}
```
Need 1 assertion:
```
assert result.label != "WIN" or (result.criterion == "paired_t_ci" and result.k >= 5 and result.L > 0.015)
```
and maybe if `criterion == "scale_stop"` then label in {"SCALE_CONTINUE","SCALE_STOP"}. That's one assertion. They asked "1 文件 + 1 断言级清单" so give exactly.

Q5:
- Observable signal proving unification wrong: Not "effect bad". It's a decision-action divergence. Predefine two actions:
  `A_scale` from scale line: continue/freeze/allocate more compute.
  `A_confirm` from confirmatory line: declare WIN/fail.
  Observe at least one record (historical or dry-run over frozen parameter grid) where `A_scale != A_confirm` and the differing action is actually consumed by the process. E.g., `Δ > max(2σ,1.5)` but `L ≤ δ_min`: scale says continue, confirm says not WIN. If you unify to confirm, you would stop a line that its declared optimization objective says continue; if unify to scale, you would claim WIN without CI control. That proves the two are not redundant. If no such decision-relevant conflict occurs in the allowed space, unification is a naming cleanup, not wrong.
  Also mention mathematical non-equivalence: thresholds cross at σ=1.099 for n=12, δ=1.5; so there exist allowed states with conflict. But to prove wrong for your process, need action conflict, not just threshold difference.

Need also maybe address "一条不在通路上（且没被喂靶）的断言=不存在" — We should not rely on unused assertions. Our recommendations should be on path: gate script assertion actually executed before returning labels; registry actually read by gate. Mention "断言必须放在返回 WIN 前，且 registry 被 gate 读取；否则不存在."

Need maybe mention "可见阈值会被优化掉" — If thresholds visible and used as optimization target, they'll be gamed. For stop rule, maybe okay? For confirmatory, keep hidden? But not asked. Could mention in Q4: freeze registry, but confirmatory δ_min remains 1.5; if scale line uses same threshold visible, it may be optimized; that's another reason not to call it WIN.

Need maybe mention "代理量当锚点双向错" — Avoid using σ as proxy? Not necessary.

Need maybe mention "约束粒度不得粗于事实粒度" — r64-vs-r16 no prereg: don't aggregate to line-level WIN; per-seed sign.

Need maybe mention "半个修复比没有修复更误导" — Don't just rename one place; update gate assertion and registry.

Let's produce final in Chinese with sections. Should be concise but complete. Desired oververbosity 5. We can write:

开头裁定 D1-D4:
D1 不成立/条件性：更严不是无条件的。
D2 方向对一半：按它自己文本是 WIN，但角色应是 stop；混用会假阴/假阳 depending.
D3 对：无预注册不能 WIN；但"两法并列"要降为描述，不能并列成两套可判胜。
D4 对：根因是 WIN 词复用，不是哪套阈值。

Then Q1-Q5.

Need ensure Q1 direction: "假阴性" direction maybe answer: If stop rule is stricter than confirm, false negatives occur when point estimate passes confirm but fails stop; i.e., high σ large n? Wait high σ. Formula. State no false negative in pilot. If stop rule is looser, mixing as WIN causes false positives. So "混用，会在哪个方向上产生假阴性？" Answer: 只在 `T_s > T_c` 的区间，即高离散/足够 n/大 σ；若 `T_s < T_c`，方向相反是假阳性。 In Q1, "放大线的 `Δ > max(2σ,1.5)` 是停止规则还是确认性 WIN 口径？" We can say: 它自己声明是 WIN；但按任务类别应是停止规则。 If forced one: **操作上应判为停止规则；文本上现在是确认性 WIN 口径，且这就是缺陷。** 
Maybe user asks "是停止规则还是确认性 WIN 口径？" We can answer: "两条都不是按你二选一：文本上是 WIN 口径；功能上（若用于递归放大）是停止规则。混用才出问题。" Good.

Q2: "有哪一条在更宽口径下会翻正？" We can say "可核数据：没有。3B六败/rank64 不能判，需跑判据。" Provide formulas. Maybe for rank64, if using gate, k=4 => :502 downgrades, so cannot win even if L>δ. Under wider "gate without k<5"? If remove k<5, maybe could. But no prereg. Need mention: If "更宽" includes removing k<5, rank64 could potentially pass? But no numbers. The可复跑判据: for rank64 compute L; but even if L>1.5, official gate would say inconclusive due k<5. To flip under wider "ignore k<5", need L>1.5. But not allowed because no prereg. Hmm.

Q3 unique method: We need be decisive. "唯一做法：不判 WIN/LOSS。将 r64-vs-r16 标为 exploratory；主读出为逐 seed 的退化布尔 `B_s`；m=4 说复现（描述性），否则未复现。两套阈值只进附表，不产生结论。若必须给工程结论，写 `NO_CONFIRMATORY_GAIN`。"
This is clear.

Q4: "谁改谁" — ②改。 "出数前" — 下一轮出数前；当前只加注不翻案。 "冻什么" — file+assertion.

Q5: "可观测信号" — action conflict. Provide example formula and crossover.

Need maybe include exact numbers:
- Gate threshold on Δ for pilot: δ_min + t*SE = 1.5 + 2.201*(1.078/√12) = 1.5 +0.685 = 2.185pp. Stop threshold =2.156pp. So stop slightly looser by 0.029pp. Pilot Δ=0.6366. 
- One-sided 95% vs 0: L1=0.6366 -1.796*0.311=0.078. Mention only if wider to zero.

Let's craft final.

Need be careful with notation: δ_min=0.015 = 1.5pp. In formulas use pp.

Potential issue: In Q1, if σ in stop rule is standard deviation across 12, but gate uses s/√n. If stop rule uses `2σ` where σ is standard error, then threshold is much smaller and stop rule looser. But user's computation uses 2×1.078 so treat as SD. We'll state "按你给出的算法，σ=1.078 当 SD。"

Need mention "k<5" in Q2: 3B data six failures maybe k? Not given. If k<5, gate cannot WIN regardless. But "更宽口径" maybe removing k<5. We can say "若所谓更宽包括解除 k<5，rank64 仍无预注册，不能因解除就翻；3B六败需重算 L."

Let's produce final in Chinese. Ensure no extra caveats too long. Use bullet lists.

Need maybe include "可复跑判据" as code snippets? Can include pseudo-Python. The user wants "⛔ 不给大概不会". We'll provide exact formula.

Let's write:

```
Q2 判据:
for each failure:
  d = ...
  n = len(d)
  Delta = mean(d)
  s = stdev(d, ddof=1)
  L = Delta - t.ppf(0.975, n-1)*s/sqrt(n)
  stop = Delta > max(2*s, 1.5)
  gate = (L > 1.5) and (k >= 5)  # k=seed count? if n=12, k=4? 
```
Need distinguish n and k. Gate :502 uses k seeds? They say k<5. In pilot k=4 seeds? But n=12 (3 rulers). Gate k maybe number of seeds. So include `k_seeds`. If k_seeds<5, gate win impossible. For flip under wider, maybe ignore k. But formula:
`gate_win = (L > 0.015) and (k_seeds >= 5)`.
`stop_win = (Delta > max(2*s, 0.015))` (assuming s is SD; if s is SE, use 2*s).
Then enumerate known:
- pilot: d mean=0.6366, s=1.078, n=12, k=4. L=-0.048; stop=0.6366>2.156 false. gate_win false due L and k. No flip.
- 3B: no d. Run formula. If gate_win or stop_win true, only then candidate. But note no prereg? 3B maybe has prereg? They say can enumerate "3B 数据侧六败" likely from official? We don't know. If it has official gate, can flip under stop if stop threshold lower. But need data.
- rank: k=4 => gate_win false by :502 even if L>1.5. Stop could true, but no prereg => not WIN. So no confirmatory flip.
```

For Q5, maybe "dry-run over frozen parameter grid" is observable? They said "可观测信号" — we can say "在影子运行或历史回放中，出现 `scale_decision != confirm_decision` 且该分歧改变预算/发布动作。" That is observable.

Let's final.
