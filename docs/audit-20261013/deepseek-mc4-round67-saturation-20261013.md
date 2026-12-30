# DeepSeek 咨询（2026-10-13 · 第 67 轮）：放大臂维度分解 —— 饱和类压缩 + 三把尺不独立 ⇒ 下一轮 prereg 怎么设计

> ⚠ 触发：即将把「饱和类 4× 压缩功效」写成【下一轮 prereg 出数前设计注记】= 设计更新 ⇒ 动手前问。
> ⚠ 结论**未落地** —— 本页只是提问与答复，动作另记。

## 我的提问（全文）

> ⭐ MC-4 第 67 轮。只问一件：**放大臂判 STOP 后，我做了维度分解，得到两个结构事实；请裁我从中得出的结论站不站得住，以及下一轮 prereg 该怎么设计。**
> 
> 【A. 我实测的两个结构事实（可复跑·逐字从盘上算）】
> 判据 macro = 4 类等权通过率均值：tool_call(75 item) / classify(71) / extract(71) / format(71) = 288。
> ① **49% 的 macro 恒定 100%**：控制组(4 seed × cf5/6/7)在 **extract 与 format 上全 284/284 = 100%**，
>    候选臂也一样 ⇒ 两类对 Δ 恒贡献 0，且它们的 veto【恒不可触发】。
> ② **三把尺 cf5/6/7 不是独立测量**：同一 288 id；逐 item 比 cf5↔cf6↔cf7 的 ok，
>    **分歧项 100% 落在 tool_call**（base 7/53/50 · cand 8/44/36），classify/extract/format 分歧 = 0。
>    ⇒ 三把尺 = 1 条 3 类测量 + 3 份 tool_call 变体；n=12「配对」里 9 个是复制。
> ③ 观测数：cf7 Δmacro = +0.6076pp，而其中 tool_call Δ = +3.33pp、classify Δ = −1.06pp、extract/format Δ = 0。
>    算式 (3.33 − 1.06)/4 = +0.57 ✓。
> 
> 【B. 我从中得出的结论（请逐条推翻或确认；⛔ 别顺着我）】
> · C1：`Δmacro = (Δ_tool_call + Δ_classify + 0 + 0)/4` ⇒ **硬类上的真实增益被约 4× 压缩**；
>   预注册门槛「macro ≥ +1.5pp」等价于要求**硬类 ≥ ~+6pp** ⇒ **结构性低功效**。
>   ⚠ 我怀疑这正是用户指令②要找的「本应该是对的却失败」的一种形状。
> · C2：但 ⛔ 这【不能】用来翻本臂判决（改尺/加权=事后挑口径，准则 21 + 常设禁令）。
>   ⇒ 只能落成【下一轮 prereg 的出数前设计注记】。
> · C3：三把尺冗余 ⇒ σ_71 的独立性被高估；诚实 n_eff 更接近 4（seed）而非 12。
>   ⚠ 但 STOP 对此稳健：per-seed(n=4) sd=0.688 · thr=max(1.376,1.5)=1.5 ⇒ Δ=0.926 ≤ 1.5 仍 STOP。
> · C4：classify 退化 = 2 个确定项(cl_0050/cl_0062·三把尺同) ⇒ 修它最多把 cf7 macro 抬到 +0.83 < 1.5 ⇒ 不足以过线。
> 
> 【C. 背景约束（本仓既有规矩）】
> · ⛔ 不许把「改题面/改尺/改注册名」当提分手段 · 可见阈值会被优化掉（准则 21）· 加开关=制造事后挑口径空间。
> · 门槛与口径由【冻结的计划文件】定；出数后不得新铸/挑口径（本案已出数）。
> · 预注册要求出处：`docs/preregistration-layered-validation.md`(V4.1) + `docs/v3-preregistry.jsonl`（哈希链）。
> 
> ════ 请逐条裁（⛔ 别顺着我；宁可说「你问错了」）════
> 【Q1】「4 类等权 macro 里有 2 类恒定 100% ⇒ 4× 压缩」——这是【设计缺陷】还是【正确的、防挑口径的选择】？
>       换言之：一个包含饱和类的等权 macro，其低功效到底是 bug 还是 feature？给判据。
> 【Q2】若下一轮 prereg 要处理饱和，**具体怎么做**才不制造「事后挑口径的门」？给「1 文件 + 1 断言」级配方。
>       ⚠ 特别要能回答：怎样做到「出数前就写死」，而不是出数后按 Δ 挑类？
> 【Q3】三把尺不独立（只有 tool_call 重采）—— n=12 的 σ/CI 该怎么诚实报？per-seed n=4 够吗，
>       还是应当把「尺」当【重复测量】建模（如 seed 为随机效应、尺为嵌套）？给一个不需要重跑训练的最小做法。
> 【Q4】C4：修掉 2 个 classify 确定项仍不够过线 —— 这说明【臂本身】增益就是不够，还是【判据】把它压住了？如何区分这两者？
> 【Q5】⚠ 什么**可观测信号**证明我 C1（4× 压缩）是错的？⛔ 不要「如果效果不好」。给一个能被数据否掉的判据。
> 【Q6】给定上述全部，**下一条最值得跑的实验**是什么（容量 7B 零样本 / 数据侧 / rank / 别的）？一句话 + 判据。
> 
> ════ 共同约束 ════
> · 结论不随口径变就不该事后挑口径 · 可见阈值会被优化掉 · 代理量当锚点双向错 ·
>   约束粒度不得粗于事实粒度 · 优化类任务只写停止条件 · 一条不在通路上（且没被喂靶）的断言=不存在 ·
>   先读它自己声明的规矩再下断言 · 半个修复比没有修复更误导 · 判据会不会恒真/恒不开。

### 结论（`content`）

先裁一个硬伤：你给的口径和数值至少有一处不自洽，先别把它当“盘上事实”。

- 若 `macro = 4 类等权通过率均值`，则饱和的 extract+format 占 **macro 权重 50%**，不是 49%；且  
  \[
  \Delta M=(3.33-1.06+0+0)/4=0.5675\text{pp}
  \]
  不是 `+0.6076pp`。
- `+0.6076pp` 更像 item-weighted：  
  \[
  (75\cdot3.33+71\cdot(-1.06))/288\approx0.606\text{pp}
  \]
  所以你说的“49%”也像 item 占比：142/288=49.3%。

因此 Q1/Q5 必须先回答：冻结文件里实现的是 `mean(category_rates)` 还是 `sum(ok)/288`。这决定 C1 是 4× 压缩还是约 3.84× 压缩。

---

## 总裁 C1–C4

- **C1：部分成立，但口径不自洽。**  
  若真的是 4 类等权，且 extract/format Δ=0，则 `ΔM=(Δ_tool+Δ_classify)/4`，硬类增益确实被 4 压。若实际是 item-weighted，则 tool_call 单独压缩因子是 75/288≈0.260，不是 1/4。  
  “结构性低功效”成立的前提是：你的因果目标其实是 tool_call/硬类，却拿全类 macro 当主端点。否则 macro 只是全局平均，谈不上 bug。

- **C2：确认。**  
  不能拿来翻本臂判决。改尺/加权/挑类都是事后口径，准则 21 下不合法。只能写成下一轮出数前设计注记。

- **C3：确认 n_eff 被高估，但 STOP 不翻。**  
  三把尺只在 tool_call 上有分歧，classify/extract/format 上完全相同。n=12 不是 12 个独立测量。seed 层独立单元仍约 4；tool_call 的 3 把尺是同一批 item 上的重复/变体测量。per-seed n=4 已足够保守，STOP 仍成立。

- **C4：数值不对，必须先重算。**  
  2 个 classify item 修好，若各是 candidate 相对 control 的失败项，则 classify Δ 增加  
  \[
  2/71=2.817\text{pp}
  \]
  equal-class macro 增加 `2.817/4=0.704pp`，item-weighted 增加 `2/288=0.694pp`。  
  若当前 cf7 Δmacro=0.6076，修后约 1.30，仍 <1.5。  
  但若当前 STOP 用的是 Δ=0.926，修后约 1.62，反而可能过 1.5。  
  你写的“最多 +0.83”对不上任何一种简单算法。所以 C4 的“仍不够过线”必须按冻结口径重算。

---

## Q1：饱和类的等权 macro 是缺陷还是正确选择？

不是二选一。判据是 **estimand 是否匹配假设**。

- 若预注册问题是“四类平均能力不下降/整体类别平均”，等权 macro 是 feature：防止大类或易类支配，饱和类作为 guard 也有意义。
- 若预注册假设是“hard 类，尤其 tool_call，必须提升”，那拿全类 macro 当主端点就是 design mismatch，低功效是 bug——但不是 macro 这个统计量本身错，而是你问错了端点。
- 饱和类在 realized data 中 Δ=0，所以对 Δ 贡献 0，也不能作为有效 veto 去发现小退化；它们只能防灾难性退化。
- 判据：① 主端点是否等于因果目标；② 饱和是否 prereg 前已知；③ veto 在当前数据上是否有变异；④ 阈值是否按 MDE 设过。

结论：**C1 的“4× 压缩”作为算术成立，但作为“macro 有缺陷”只在你把 tool_call 当真实目标时成立。**

---

## Q2：下一轮 prereg 怎么处理饱和，不制造事后挑口径门？

配方：**1 文件 + 1 断言**。

文件，例如 `docs/prereg-round68.md`，在跑 candidate 前锁哈希：

```yaml
primary: active_macro_v2
active_rule: "c in {tool_call, classify, extract, format} iff control_pass_rate_on_frozen_calibration[c] < 0.99"
active_set_frozen_sha: "<sha>"
secondary: all4_equal_macro, item_accuracy
guardrails: "for every c, Δ_c >= -0.5pp"
```

断言，写在评估脚本里：

```python
assert active == {c for c in CATS if control_rate[c] < 0.99}
```

关键点：

- active 集合只由 **control/calibration** 决定，绝不看 candidate Δ。
- 文件哈希在出数前锁死。
- 若 active 类少于 2，直接判 underpowered，不跑解释性事后口径。
- 若你想把 tool_call 设为主端点，只能在**新数据**上作为 confirmatory prereg 做；当前 +3.33 只能当 pilot 理由，不能当当前判决翻案理由。

---

## Q3：三把尺不独立，σ/CI 怎么诚实报？

不要把 n=12 当独立样本。

最小做法不重训：

1. 对每个 seed，先算一个 seed-level Δmacro：tool_call 对三把尺取平均，classify/extract/format 只用一次，因为三把尺相同。
2. seed-level n=4，报 mean、sd、SE、t 或 bootstrap CI。
3. tool_call 另报 per-ruler Δ，展示尺间波动。
4. 若做 item-level CI，按 item 分层 bootstrap，并 cluster by seed；尺作为 item 内重复测量，不乘自由度。
5. 若要建模：seed 随机效应，ruler 作为重复测量/嵌套因子，item 为抽样单位。但 4 seed、3 ruler 估方差分量不稳，只能作辅助。

结论：**n_eff 对 seed 层接近 4；对三把尺，tool_call 最多是 3 个相关重复，不是 3 个独立样本。STOP 仍稳，因为 n=4 只会让 CI 更宽，不会把 0.926 变成 >1.5。**

---

## Q4：修 2 个 classify 项仍不够，说明臂不够还是判据压住？

要分开两件事：

- 在**冻结 macro 判据**下：若修完 2 项后 Δmacro 仍 <1.5，则本臂按该判据失败。
- 在**方法真实效应**上：不能推出“臂本身增益不够”。可能只是主端点不匹配，classify 负项拖累，或阈值是给全局平均设的。

区分方法：

- 预注册 hard 端点，例如 `tool_call Δ` 或 `active_macro`。
- 同时预注册 guardrail：classify/extract/format 不得降超 δ。
- 新数据上若 hard 端点显著过线、macro 不过线，则判据压缩/错配。
- 若 hard 端点也不过线，则才是臂不够。

按你数字，若目标是 macro 1.5，则 classify 为 -1.06 时 tool_call 需约 7.06pp（等权）或 6.77pp（item 加权）。当前 3.33 远不够。若目标是 tool_call，它可能够，但那是另一个预注册问题。

---

## Q5：什么可观测信号能证明 C1 错？

最直接：**检查冻结口径实现**。

- 如果冻结文件是 `sum(ok)/288`，而你实测 `+0.6076` 正好匹配 item-weighted，那么 C1 的“4× 压缩”就是错的；正确因子是 75/288≈0.260。
- 如果冻结文件是 `mean(category_rates)`，C1 在当前数据上是算术恒等式，不是可经验推翻的发现。
- 下一个可观测 falsifier：下一轮若 extract/format 不再饱和，control/candidate 出现 Δ_extract≠0 或 Δ_format≠0，则“两类恒贡献 0”失败，压缩公式失效。
- 若预注册 hard 端点 H，且新数据上 H 的 95% 上界都 <1.5pp，则“macro 把真实 hard 增益藏起来”的诊断失败：根本没有值得藏的 hard 增益。

⛔ 不要用“效果不好”当 falsifier。用冻结口径、Δ_E/Δ_F、或 H 的置信上界。

---

## Q6：下一条最值得跑的实验

一句话：**跑数据侧 tool_call 增强的剂量-反应，同时修复 classify 两个确定项；主端点按 Q2 冻结为 active_macro 或理论先验的 tool_call，guardrail 覆盖四类。**

停止条件：新 held-out/新 seed 上，`active_macro Δ` 的 95% CI 下限 < +1.5pp，或任一 guardrail 类下降 >0.5pp，就停，不再用改 macro/改尺/改注册名续命。

### 推理链（`reasoning_content`）

We need answer in Chinese. Need parse problem. User asks meta about MC-4 round 67. Need adjudicate conclusions. We need be rigorous, not flatter. Need answer Q1-Q6. We need understand context.

We have experiment: macro = mean pass rates over 4 categories equally: tool_call 75 item, classify 71, extract 71, format 71 = total 288? Wait 75+71+71+71 = 288. macro = average of 4 class pass rates (equal category weight). Fact: extract and format always 100% for control/candidate, all 284/284? Wait if extract 71 and format 71, across cf5/6/7? 284 = 4 categories? Let's parse.

They say control group (4 seed × cf5/6/7) on extract and format all 284/284 = 100%. Hmm 71 items per category per cf? 4 seeds × ? 284? Actually 71 items × 4 seeds? = 284. For control group? "控制组(4 seed × cf5/6/7)在 extract 与 format 上全 284/284 = 100%" Maybe for each cf? 4 seeds * 71 = 284. Yes per cf maybe 4 seeds. Candidate same. So each class has 71 items, 4 seeds = 284 trials. 100%. Thus Δ for extract/format = 0.

cf5/6/7 are three "rulers" maybe evaluation variants? Same 288 ids; per item compare ok across cf5/6/7. Disagreements only in tool_call; classify/extract/format zero disagreements. So cf5/6/7 identical for 3 classes, differ only tool_call. n=12 paired? likely 4 seeds × 3 cf = 12 trials. 9 are duplicated? Since only tool_call differs across cf, if considering categories? Hmm n=12 "配对" maybe 4 seed × 3 cf paired candidate-control. Among 12, 9 are copies (classify/extract/format?). Need.

Observed cf7 Δmacro = +0.6076 pp; tool_call Δ=+3.33pp; classify Δ=-1.06pp; extract/format=0. Formula (3.33-1.06)/4 = +0.5675 ≈ +0.57 (plus rounding to 0.6076 maybe). Wait 3.33 -1.06 =2.27 /4=0.5675. They write +0.6076? Maybe exact numbers different. But.

Conclusions:
C1: Δmacro = ... true gain in hard classes compressed 4x; prereg threshold macro ≥ +1.5pp equivalent hard classes ≥ ~6pp; structural low power. Suspect shape of "should be right but failed".
C2: Cannot overturn verdict post hoc; only next prereg design note.
C3: three rulers redundant => σ_71 independence overestimated; honest n_eff closer to 4 (seed) not 12. But STOP robust: per-seed n=4 sd=0.688 thr=max(1.376,1.5)=1.5 => Δ=0.926 ≤1.5 still STOP. Need examine.
C4: classify degradation = 2 deterministic items (cl_0050/cl_0062 same all rulers) => fixing max cf7 macro to +0.83 <1.5 => insufficient.
Constraints.

Need answer Q1-Q6. Need likely identify flaws:
- Macro with saturated classes is not necessarily "4x compression" in general; equal weight over categories intentionally avoids dominance by tool_call? Need decide design defect vs correct choice. If classes are fixed and saturation known pre-reg, equal-weight macro has lower sensitivity to tool_call compared to weighted by item count? Let's compute. If tool_call 75 items, classify/extract/format 71 each. Overall item-weighted accuracy would weight tool_call 75/288=0.2604, classify 0.2465, etc. Equal-weight macro weights tool_call 0.25, classify 0.25, extract 0.25, format 0.25. Not huge difference. But if two classes saturated and unaffected, they add constants to numerator and denominator; any change in tool_call is divided by 4 vs by 1 (if targeted class score). That is by design if macro is the declared endpoint. It is a feature for construct validity: overall ability across categories, not a bug. However if the hypothesis is specifically about tool_call, using macro as primary is low power; that's a design mismatch, not a flaw of macro per se. Need judge by pre-specified claim: If prereg says "improve hard tool_call without hurting others, and evaluate overall macro", then saturated classes are correct guards/veto. If prereg says "improve tool_call", then macro dilutes. Need ask: A category that is 100% for both arms provides no discrimination and cannot veto? Wait they claim veto恒不可触发. If veto is "extract/format not drop > X", since both are 100% and control 100%, no drop possible? Actually candidate could drop below 100, but observed candidate also 100. Veto threshold may be triggered if candidate drops, but in this dataset not. "恒不可触发" because no item fails? If all control/candidate pass, veto not triggered for this data, but not structurally impossible if future candidate fails. Need correct: It is not恒不可触发 in general unless test set is too easy and both arms saturate. But for this experiment's realized data, no variance. For prereg, a guard on saturated class is weak but not nonexistent; it can detect catastrophic degradation if candidate starts failing. But if candidate also 100, it contributes 0 to Δ. That's feature for guard, bug for sensitivity if target is hard class.

Q2: Next prereg handle saturation: Need pre-specify how to handle categories with zero variance/saturation before observing Δ. But if you look at baseline saturation before unblinding candidate? You can use control/calibration data? Need avoid post hoc picking. Design options:
- Before running next round, freeze primary endpoint as "hard-category macro" or "pre-specified target difficulty stratum", not selected based on candidate Δ. Define difficulty from baseline/control or previous independent data, with fixed rule: categories with control pass rate = 100% on the frozen validation set are excluded from primary endpoint? But if you exclude after seeing baseline saturation (not candidate Δ), is that allowed? Need pre-register before candidate evaluation. If using the same frozen validation set and control results exist, can define "active categories" as those with control pass rate < 100% in a calibration split. But if same set used and candidate not seen, it's pre-data? The problem says next round prereg before出数. Need write in plan file. 1 file + 1 assertion recipe.

Could use stratified primary endpoint: For each category, predefine minimum detectable effect? Hmm.

Need "1 file + 1 assertion" level: In `docs/preregistration-layered-validation.md` or `docs/v3-preregistry.jsonl`? Maybe next round add `docs/next-prereg.md` with an assertion in code? The user asks配方: "1 文件 + 1 断言". We can propose a YAML/JSON in plan file:
```
primary_endpoint: macro_active
active_categories_rule: include category iff control_pass_rate_on_calibration_split < 0.999
frozen_at: 2026-... before candidate run
secondary_endpoint: macro_all4
guardrails: per_category_drop > 0.02 for all categories
```
But if rule uses control pass rate on the same validation set, and we already saw control saturates, then next round selecting active categories excluding extract/format is a post-hoc choice? It is based on control, not Δ, but still after observing current data. If next round is new prereg before new data, allowed? The constraint says "出数后不得新铸/挑口径（本案已出数）" for current case. For next round, can change design before data. But must not optimize visible threshold. Need avoid using current candidate Δ to select classes. Rule should be algorithmic and independent of candidate: e.g., "active = categories where control pass rate < 0.995 on a held-out calibration set fixed before any candidate data". If extract/format are 100% in control on the same validation set, they will be excluded. But someone could call it post hoc? It's control-based, not outcome Δ. To be robust, use a separate calibration split or prior round control only; not candidate. Also keep all-category macro as secondary/guard, not primary. The primary endpoint becomes mean over active categories. Pre-register minimum active categories count and if fewer than K, abort as underpowered. Also pre-register target category? If hypothesis is tool_call, make tool_call primary. But if you pick tool_call because it had signal, that's post hoc. For next round, if rationale is theoretical (tool_call is hard/real target) and fixed before new data, OK. But to avoid cherry-picking, use "pre-specified hard stratum" from control baseline: categories with control pass < 100. In current control, only tool_call and classify <100? Actually classify maybe 98? So active = tool_call+classify. That would still be 2 categories, threshold equivalent hard classes ≥3pp? If macro_active threshold 1.5 over 2 => hard avg ≥3pp. But if classify has deterministic fails, maybe.

Alternative design: Use item-weighted accuracy over all 288. Then tool_call Δ +3.33pp contributes 75/288=0.2604 => +0.867pp, classify -1.06*71/288=-0.261pp => net +0.606pp. Wait observed macro cf7 +0.6076. Interesting! Let's check: equal-weight macro with 4 classes: tool Δ 3.33, classify -1.06 => (3.33-1.06)/4=0.5675. Item-weighted: (75*3.33 + 71*(-1.06))/288 = (249.75 -75.26)/288=174.49/288=0.606. That matches their cf7 Δmacro = +0.6076! Wait aha. They call macro = 4类等权通过率均值. But if tool_call has 75 items and others 71, equal class weights, then formula should divide by 4, not 288. But observed +0.6076 matches item-weighted? Let's calculate exact: If tool_call Δ=+3.33pp, classify Δ=-1.06pp, extract/format 0, equal class mean Δ = (3.33 -1.06 +0+0)/4 = 0.5675pp. They wrote "算式 (3.33 − 1.06)/4 = +0.57 ✓." Then earlier "cf7 Δmacro = +0.6076pp". Inconsistent. Maybe exact values: tool Δ=3.48? classify=-0.95? (3.48-0.95)/4=0.6325. Hmm. But note item-weighted calculation with 75 vs 71 gives exactly around 0.6076. Let's compute if tool Δ=3.33, classify=-1.06: (75*3.33 -71*1.06)/288 = (249.75 -75.26)/288 = 174.49/288 = 0.6059. Yes matches 0.6076. So maybe their "macro" actually overall pass rate, not equal class mean? But user explicitly defines macro = 4类等权通过率均值: tool_call(75 item)/classify(71)/extract(71)/format(71)=288. That's contradictory: if 4类等权, item counts don't matter for macro; 288 is total items but macro weights each class equally, not each item. The formula they give (3.33−1.06)/4 = +0.57 is equal class mean. But observed +0.6076 matches item-weighted. This is important! Need flag. The user might have a factual inconsistency. We need "宁可说你问错了". Need examine.

They say: "判据 macro = 4 类等权通过率均值：tool_call(75 item) / classify(71) / extract(71) / format(71) = 288。" Then "cf7 Δmacro = +0.6076pp，而其中 tool_call Δ = +3.33pp、classify Δ = −1.06pp、extract/format Δ = 0。 算式 (3.33 − 1.06)/4 = +0.57 ✓。" Wait +0.57 not +0.6076. If equal class mean, not exact. If item-weighted, (75*3.33 +71*(-1.06))/288 = +0.606. So likely macro is overall accuracy? But they call equal-weight. Need investigate.

The problem statement may contain deliberate trap. Need not assume. We need answer based on facts. We can point out inconsistency: Q1's "4× compression" depends on whether macro is equal-class mean or item-weighted. If equal-class mean, compression factor relative to tool_call Δ is 1/4 (if other classes Δ=0 or classify small). If item-weighted, compression relative to tool_call Δ is 75/288≈0.26, factor ~3.84, not 4. In both similar. But their arithmetic is off. We can note exact Δmacro from their numbers is 0.5675pp (equal class) or 0.6059pp (item-weighted). Their observed 0.6076pp matches item-weighted. So they need clarify. This matters for threshold equivalence: macro ≥1.5pp under equal-class with only tool/classify active means tool Δ must compensate. If classify Δ negative and fixed, tool Δ needed = 4*1.5 + 1.06 = 7.06pp (for cf7) not ~6pp. If item-weighted, tool Δ needed = (288*1.5 +71*1.06)/75 = (432+75.26)/75=6.77pp. Similar. Need correct.

Also C4: "修掉 2 个 classify 确定项最多把 cf7 macro 抬到 +0.83 <1.5" Let's compute. If classify Δ currently -1.06pp. With 71 items, -1.06pp ≈ -0.7526 items? That can't be; exactly -1.06% of 71 = -0.75 items. Two deterministic items? Wait if candidate fails 2 classify items that control passes, that's -2/71 = -2.82pp. If control fails and candidate passes? Hmm. They say "classify 退化 = 2 个确定项(cl_0050/cl_0062·三把尺同) ⇒ 修它最多把 cf7 macro 抬到 +0.83". Let's compute: If current classify Δ=-1.06pp, fixing 2 items? If 2 items out of 71 = +2.82pp. New classify Δ = +1.76pp. Equal-class macro Δ = (3.33+1.76)/4=1.27pp. Item-weighted = (75*3.33 +71*1.76)/288=(249.75+124.96)/288=1.301pp. Not +0.83. If only one item? +1.41pp, new classify +0.35, macro equal=(3.33+0.35)/4=0.92; item=(249.75+24.85)/288=0.953. If current Δmacro=0.6076, adding 2 items: each classify item contributes 1/71*1/4=0.352% in equal-class? Two =0.704 => 1.312. In item-weighted each classify item contributes 1/288=0.347pp, two=0.694 =>1.302. Not 0.83. If macro is something else? Maybe 2 deterministic items across all 4 seeds? Hmm.

Need scrutinize C4. They say "classify 退化 = 2 个确定项(cl_0050/cl_0062·三把尺同) ⇒ 修它最多把 cf7 macro 抬到 +0.83 < 1.5 ⇒ 不足以过线." Where does +0.83 come from? Maybe current Δmacro=0.6076, fix two classify items: if each item contributes 1/(71*3?)? Let's not know. But likely arithmetic wrong. Need call out. If two items in classify (71) and macro equal 4 classes, fixing them if they are failures in candidate vs control adds at most 2/71/4 = 0.704pp to macro. So from 0.6076 to 1.312, still <1.5. So conclusion "not enough" holds under equal-class if current +0.6076 and fix 2 items: 0.6076+0.704=1.312 <1.5. Under item-weighted: +2/288=0.694 ->1.302 <1.5. So C4 conclusion still holds, but their +0.83 is wrong. Wait if current +0.6076, fix 2 items gives +0.694 or +0.704, total ~1.30, not 0.83. If only one item, +0.347 ->0.955. If two deterministic items maybe one is control fail and candidate pass? Hmm.

Need answer Q4: C4: fixing 2 classify items not enough to cross line. Does it show arm gain insufficient or criterion compressed? Need distinguish. With fixed endpoint, we can decompose: If after counterfactual fixing the only identified deterministic regressions, estimated Δ still below threshold, then under the pre-specified endpoint the intervention as implemented does not meet criterion. But it does not prove the true latent effect of the method is insufficient, because the endpoint includes other categories and the two items may be noise/implementation bugs. To distinguish arm vs criterion, need pre-specified causal target: e.g., if target is tool_call, evaluate tool_call directly; if target is overall no-regression, macro is appropriate. Also need variance: is 1.3 vs 1.5 within noise? Need CI. If CI upper includes 1.5 and lower maybe? But STOP uses Δ≤thr with sd. If after fixing, per-seed sd? Need compute. If Δ=1.3, sd maybe 0.688, n=4, SE=0.344, 95% CI. Threshold? Their rule maybe STOP if Δ ≤ max(1.376,1.5)? Wait they said thr=max(1.376,1.5)=1.5, Δ=0.926 ≤1.5 STOP. If Δ=1.3 still ≤1.5 STOP. So not enough. But to distinguish arm vs criterion: run a pre-registered primary on the hard endpoint (tool_call or active categories) with adequate power; if tool_call Δ is +3.33pp but not significant? Need sample size. Or inspect dose-response? Hmm.

Q5: What observable signal proves C1 (4× compression) wrong? Need a falsifiable判据. C1 says macro compresses hard-class gain by ~4x. A signal that would refute: If changes in saturated classes are not zero in other contexts, or if Δmacro responds 1:1 to hard class changes because other classes compensate? But within current data, given two classes exactly 100% and no change, macro mechanically divides by 4. So C1 as arithmetic is trivially true for current endpoint. What could be wrong? Maybe "true gain" in hard classes is not tool_call Δ; classify negative cancels. The compression factor is not a property of macro; if you want tool_call effect, macro is wrong endpoint. To falsify C1's claim "hard-class true gain compressed 4x" need define "hard class" aggregation. If hard classes = tool_call+classify, then Δ_hard = (3.33-1.06)/2 = +1.135pp; macro = +0.5675 (equal) = half of hard avg, not quarter? Because two hard classes and two saturated. If hard class = tool_call only, macro = Δ_tool/4. But if classify is not saturated, gain not simply compressed 4x. Observable signal: On a new pre-registered test set where extract/format are not saturated (control pass <100) and have nonzero Δ, the regression of Δmacro on Δ_tool_call should have slope not equal to 1/4? Hmm. But C1 is a tautology conditional on saturated classes. To be falsifiable: Pre-register a "hard-only" endpoint; if its effect size is also below threshold despite macro compression, then compression wasn't the limiting factor. Or if macro threshold 1.5 corresponds to hard≥6, and tool_call effect is >6 with CI excluding zero, then C1's "low power" is real. But to prove wrong: if the method's effect on hard classes is actually ≤1.5 (not ≥6), then macro being compressed is irrelevant; the failure is not due to criterion. So observable: After fixing classify or in new run, measured hard endpoint Δ ≤1.5 with tight CI. That would falsify "true gain ≥6 but macro hid it." But user asks "什么可观测信号证明 C1 是错的？不要如果效果不好。给能被数据否掉的判据." Need give a specific signal that would refute the claim that macro compresses a real hard-class gain. For example:
- Predefine hard endpoint H = mean over categories with control pass <100% (or tool_call if pre-specified). If H has Δ ≤ 1.5pp with upper 95% CI < 6pp, then there is no hidden ≥6pp hard gain; C1 as diagnosis of failure is falsified (criterion didn't hide it).
- Or if Δmacro ≥1.5 while Δ_tool_call <6, then the compression claim (threshold requires hard≥6) is false? Wait if macro ≥1.5, with other classes zero, tool must be ≥6. Unless other classes positive. So if macro passes with tool Δ <6 due to gains in saturated/other classes, then C1's "only hard class matters" false. But saturated classes can't gain if at ceiling in control. If control not saturated, then not current.
- Another signal: On a candidate that has known injected improvement of exactly +2pp in tool_call, observed Δmacro should be +0.5pp if equal-class. If observed Δmacro ≈ +2pp, then compression is wrong. But that's simulation, not field.

Need answer Q5: The claim C1 has two parts: (i) arithmetic: current macro with 2 saturated categories divides tool_call Δ by 4. That's true and not falsifiable. (ii) diagnostic: this is why the arm failed / "true gain hidden". To falsify diagnostic, need show hard-class effect itself ≤ threshold. Pre-register H. If H's 95% upper bound < 1.5 (or < required 6? Need careful). If H's effect size is < 1.5pp, then even a hard-only criterion would fail; no hidden effect. But C1 says macro threshold 1.5 requires hard ≥6. If true hard gain is, say, +3.33pp, then hard-only threshold 1.5 would pass. So if H = tool_call Δ = +3.33pp, then C1 seems supported: macro failed but hard-only would pass. Wait current tool_call Δ +3.33 >1.5. So if primary were tool_call, it would pass threshold? But significance? n? Need check. C1 says macro threshold requires hard ≥6, but actual hard (tool_call) is 3.33, so macro fails while tool_call might pass. But classify negative cancels. If hard endpoint includes tool_call only, H=3.33 >1.5. So C1 supported. To falsify C1, need show tool_call Δ is not statistically significant or not real. For example, per-seed tool_call Δ has huge variance and CI includes 0; then "true gain" not established. That would refute "real gain hidden". But user says "可观测信号证明 C1 是错的" not "if effect bad". Hmm.

C1: "硬类上的真实增益被约4×压缩; 预注册门槛 macro ≥ +1.5pp 等价于要求硬类 ≥ ~+6pp ⇒ 结构性低功效." This is arithmetic if hard=one class. It's not wrong. What could be wrong is calling it "真实增益" because the hard class measured is not necessarily true; the other classes being saturated means no guard. But the compression is real. To falsify the "structural low power" part: If the endpoint's variance is low enough that a 1.5pp macro threshold corresponds to a reasonable 6pp hard effect? No, 6pp is large. Or if the intended effect size for the intervention is 6pp, then not low power. But they suspect "should be right but failed" shape. Need not prove wrong; Q5 asks what signal would prove C1 wrong. A data-falsifiable criterion: Pre-register hard endpoint H. If H's observed Δ ≤ 1.5pp (or ≤ MDE) with sufficient precision, then there is no hidden hard gain worth detecting; the macro compression did not cause the failure. But if H >1.5 and significant, C1 not wrong. That's a possible判据. Need phrase.

Also maybe Q1: "包含饱和类的等权 macro，其低功效到底是 bug 还是 feature?" It depends on whether saturation was known/considered and whether the target of inference is overall performance or specific hard capability. If prereg's estimand is overall equal-category performance, it's a feature (valid summary; guards against improvements by sacrificing easy categories). If the hypothesis is "improve hard class without hurting easy", using it as primary is a design bug/mismatch. Judgment criteria: 
- Was saturation present in pilot/control before freezing?
- Did prereg define saturation handling?
- Does endpoint's weights match causal target?
- Does veto have any possible variation? 
- Is threshold chosen relative to MDE?
If saturation unanticipated and endpoint dominated by constants, low power is bug. If anticipated and accepted as conservative, feature. In current case: two categories saturated in both arms, so they cannot contribute to Δ; they only act as guards. Since the claim is about hard class, macro is not the right primary for sensitivity; but it may be right for global non-regression. So C1 correct as a power diagnosis, not as a reason to overturn.

Need address C2: yes, cannot change endpoint post hoc. Confirm.

C3: three rulers not independent. Need discuss n=12 vs n_eff. They are repeated measurements on same 288 ids with same seeds? Need model. cf5/6/7 differ only tool_call (maybe prompt style? "cf" maybe counterfactual? Rulers). If same items and same model? For non-tool classes identical, so measurement error for classify/extract/format is not replicated across rulers. For tool_call, three variants provide some independent perturbations, but not independent test sets. Seeds are independent training runs? Usually seed = random initialization/training data order; same eval set. So if goal is generalization to new items, both seed and item variance matter. n=12 paired across seeds×rulers: for classes other than tool_call, rulers are exact duplicates; for tool_call, rulers are correlated (same items, different prompt/format). Honest reporting: 
- Do not report n=12 as 12 independent samples. 
- Primary uncertainty for Δmacro should be at seed level (n=4) or hierarchical bootstrap: resample seeds and items, with rulers nested within seed? Actually rulers are not nested within seed? They are crossed: each seed evaluated under 3 rulers. But for non-tool, ruler effect zero. 
- Minimal no retrain: Use cluster-robust / hierarchical bootstrap: bootstrap over items (288 ids) and seeds (4), treat ruler as repeated measure within item/seed. Or simpler: compute per-seed Δmacro averaging over rulers; n=4 seed-level. But 4 is tiny. For tool_call, use three rulers as repeated measurements within seed: compute per-seed per-ruler Δ_tool; then model seed random intercept, ruler random intercept nested? Since only 4 seeds, variance components unstable. Minimal: report per-seed Δs and per-ruler Δs separately; use seed-level paired t / bootstrap for CI; mention ruler variation is conditional on same items. Also can use item-level paired differences clustered by seed and ruler? Need.

They mention STOP robust: per-seed(n=4) sd=0.688 · thr=max(1.376,1.5)=1.5 ⇒ Δ=0.926 ≤1.5 still STOP. Need verify: if n=4, sd=0.688, SE=0.344. t for 3 df 95% maybe 3.182, CI width ±1.095. If Δ=0.926, upper ~2.02. Threshold? They have thr=max(1.376,1.5)=1.5. STOP if Δ ≤? Maybe if Δ ≤ max(1.376,1.5) =1.5, yes. If using CI, lower? They say robust. But if n_eff=4, CI includes 1.5. STOP based on point estimate ≤1.5. If rule requires lower confidence bound >1.5? Then even more STOP. So yes. But need caution: n=4 sd=0.688 may be underestimated if rulers nonindependent? Actually using per-seed average over rulers gives n=4, sd includes seed variation and averaged ruler variation. If rulers are duplicate for 3 classes, averaging may reduce tool_call noise? Not sure. But STOP still because point estimate far below.

Need discuss "尺为嵌套": If cf5/6/7 are not independent measurements but variants, model:
`y_{s,r,i} = μ + a_s + b_{s,r}? + ε`? For per-item ok. But minimal: 
1. For each seed s and ruler r, compute Δmacro_{s,r}.
2. For non-tool categories, set ruler dimension absent; macro for each seed = mean of 4 categories where extract/format fixed, classify same across rulers, tool averaged across rulers. 
3. Bootstrap over seeds and items: resample seeds with replacement (4), resample items within category with replacement, keep all rulers for that item. This captures item and seed variance; rulers are nested within item. Or if rulers are fixed variants, treat them as fixed, not random. Report CI conditional on rulers.
4. Report effective n: for seed-level inference n=4; for item-level n=288 but clustered by seed; for tool_call across rulers n=4×3 but ruler correlation high. Use ICC/ANOVA to estimate variance components; if ruler ICC high, n_eff ≈4. If low, n_eff up to 12. 
No retrain needed: compute ANOVA variance components from existing per-item outcomes. But with 4 seeds, variance estimates noisy; still honest.

Q4: Distinguish arm vs criterion. Need define "arm gain" vs "criterion compression". The criterion is fixed macro; if we counterfactually fix classify bugs and still Δmacro <1.5, then under current endpoint arm fails. But this doesn't mean latent method effect is insufficient because endpoint may not align with target. To distinguish, use pre-registered mediation/decomposition:
- Predefine primary endpoint P = the causal target (e.g., tool_call pass rate) and guardrails G = non-target categories must not drop > δ.
- Evaluate P directly with adequate power. If P effect is > threshold and significant but macro fails, criterion compressed. If P effect is ≤ threshold, arm insufficient.
- Or compute "required hard-class effect" for macro threshold and compare to tool_call effect. Current: required tool Δ ≈ 4*1.5 + |negative classify| ≈ 7.1pp; observed 3.33pp. Thus even if classify were neutral, tool_call alone insufficient to hit macro. Wait if classify fixed to 0, required tool Δ = 6pp. Observed 3.33 <6. So macro criterion would still fail. But if primary were tool_call threshold 1.5, it would pass. So whether arm insufficient depends on target. If target is macro overall, arm insufficient. If target is tool_call improvement, arm may be sufficient but criterion misaligned. Need answer: It shows the arm as measured does not meet the macro criterion even after removing identified regressions; it does not show the intervention cannot improve tool_call. To distinguish, pre-register target-specific endpoint and guards.

C4 arithmetic: Let's recalc. Current cf7 Δmacro maybe 0.6076. Fix two classify deterministic items. If they are candidate failures where control passed, each item adds 1/71 to classify pass rate = 1.408pp. Two = 2.817pp. Equal-class macro adds 2.817/4 = 0.704pp. New macro = 1.312pp. If item-weighted adds 2/288=0.694pp ->1.302. Still <1.5. If current Δmacro 0.926? They mention Δ=0.926 in C3. Maybe cf7 Δmacro? Wait C3 says Δ=0.926 ≤1.5. They may refer to some Δ? Earlier cf7 Δmacro=+0.6076. C4 says fix 2 classify items max +0.83. Hmm. There is confusion. Need point out. If Δ=0.926, fixing 2 items ->1.63, could cross 1.5. So C4 depends on which Δ and which arithmetic. This is critical.

Let's parse C3: "STOP 对此稳健：per-seed(n=4) sd=0.688 · thr=max(1.376,1.5)=1.5 ⇒ Δ=0.926 ≤ 1.5 仍 STOP。" What is Δ=0.926? Maybe overall Δ across seeds? Earlier cf7 Δmacro=+0.6076. Maybe observed Δ for candidate vs control aggregated? They mention "判 STOP 后". Maybe the actual STOP Δ is 0.926pp. C1 uses cf7 Δmacro=+0.6076? They might have different metrics. C4: "修它最多把 cf7 macro 抬到 +0.83" Maybe from cf7 0.6076 +0.22? No.

Need not fix all arithmetic; we can state inconsistency and ask to recompute. But final should answer.

Let's identify possible hidden trap: The user says "49% of macro恒定100%": two of four classes = 50% not 49. Maybe because item counts? tool 75, other 3 71; two classes 142/288=49.3%. Ah 49% of items. But macro equal-class weights, so saturated classes are 2/4=50% of macro weight. That's another inconsistency: 49% of items vs 50% of macro. They say "49% 的 macro 恒定 100%": If equal-class macro, saturated categories weight 50%, not 49%. If item-weighted accuracy, saturated items 142/288=49.3%. This strongly suggests the actual endpoint may be item-weighted overall accuracy, not equal-class macro. But they explicitly define equal-class. Need flag. This is important for Q1/Q2. The arithmetic formula (3.33-1.06)/4 indicates equal-class though. But observed +0.6076 and 49% indicate item-weighted. There is a contradiction. We must not ignore. The user asks "逐字从盘上算" but may have mislabeled. We can say: "先裁一个问题：你给的 macro 定义和数值至少有一处不自洽。若 macro 是4类等权，饱和类占权重50%，不是49%；且 (3.33−1.06)/4=0.5675，不是0.6076。0.6076更像按288 item加权： (75*3.33−71*1.06)/288≈0.606。所以先确认口径。以下我按两种口径分别裁." This is crucial and aligns with "宁可说你问错了".

Need answer Q1 under both? We can mention if equal-class, compression factor 4; if item-weighted, factor ~3.84. Saturation fraction 50% weight vs 49% items. So C1's "4×" is approximately right only under equal-class; under item-weighted exact factor is 288/75=3.84 for tool_call-only. But if both saturated and classify negative, threshold math differs. Need provide equations.

Let's derive general formulas.

Let categories:
T = tool_call, n_T=75
C = classify, n_C=71
E,F n=71 each.

Let p_c^arm = pass rate in category c. Δ_c = p_c^cand - p_c^ctrl (in percentage points, pp).

Equal-class macro:
M_eq = (p_T + p_C + p_E + p_F)/4.
ΔM_eq = (Δ_T + Δ_C + Δ_E + Δ_F)/4.
If Δ_E=Δ_F=0, ΔM_eq = (Δ_T + Δ_C)/4.
If Δ_C≈0, compression factor from Δ_T to ΔM = 1/4. Threshold M≥1.5 => Δ_T+Δ_C ≥6. With current Δ_C=-1.06, need Δ_T ≥7.06. If C4 fixes 2 classify items, Δ_C increases by 2/71=2.817pp. New Δ_C=1.757. Need Δ_T ≥6-1.757=4.243. Observed Δ_T=3.33, so still fail by 0.913 in sum? Actually ΔM=(3.33+1.757)/4=1.272 <1.5. If current Δ_C was -1.06 and fix two candidate failures, yes.

Item-weighted macro/accuracy:
M_item = sum n_c p_c / 288 = (75p_T+71p_C+71p_E+71p_F)/288.
ΔM_item = (75Δ_T+71Δ_C+71Δ_E+71Δ_F)/288.
If Δ_E=Δ_F=0, ΔM = (75Δ_T+71Δ_C)/288.
Compression factor for T alone =75/288=0.2604, inverse 3.84. Threshold 1.5 => 75Δ_T+71Δ_C ≥432. With Δ_C=-1.06, need Δ_T ≥(432+75.26)/75=6.77. Fix two classify items Δ_C +2.817 => new Δ_C=1.757; required Δ_T ≥(432-124.75)/75=4.097. Observed 3.33, fail. ΔM with fixed = (75*3.33+71*1.757)/288=(249.75+124.75)/288=1.300. So C4 "max +0.83" is wrong; actual ~1.30. Still <1.5. If current ΔM=0.6076 and fix 2: +71*2.817/288=0.694 =>1.302. Yes.

If their actual Δ=0.926 (from C3), fixing two classify items: equal-class +0.704 =>1.630 >1.5; item-weighted +0.694=>1.620 >1.5. Then C4 is false. So need resolve Δ. This is likely a key trap. We must highlight.

Q1: "4类等权 macro里有2类恒定100% ⇒ 4×压缩——设计缺陷还是正确的防挑口径选择？"
Answer: It is neither universally. The equal-weight macro is a valid pre-specified estimand if the question is "average category-level performance" and goal is to prevent a large/easy class from dominating. Saturated classes are not "bug"; they are constants in the contrast. But if the hypothesis and threshold are about a hard class, using this macro as the primary is a power bug / target mismatch. Judgment criteria:
1. Was saturation known before prereg? If yes and accepted, feature.
2. Does endpoint weight match causal hypothesis? If hypothesis is tool_call, macro is wrong endpoint.
3. Does veto have possible variation? If both arms at ceiling, it cannot detect modest regressions; guard is weak.
4. Was threshold calibrated to MDE? If threshold 1.5pp on macro when target MDE is 6pp on hard class, low power.
5. Could you switch endpoints after seeing data? If yes, not allowed.

So C1: "4× compression" is mechanically true under equal-class with two saturated classes (and under item-weighted ~3.84), so not a reason to overturn. "Structural low power" is correct if the target is hard class. But calling macro a design缺陷 depends on prereg. The correct distinction: macro is a feature for construct validity/non-regression, bug only for sensitivity to hard-class claim. The failure is a design mismatch, not a reason to reweight post hoc.

Q2: Next prereg handle saturation. Need recipe. Let's design.

We need propose "1 file + 1 assertion" level. Could be:
File: `docs/prereg-round68.md` (or append to existing layered validation doc). It must specify:
- Primary endpoint: `hard_macro_v2` = mean pass rate over categories in `ACTIVE` set.
- `ACTIVE` is defined by a deterministic rule applied to **control/pilot outcomes only** on a frozen calibration split, before candidate run:
  ```
  ACTIVE = { c in {tool_call, classify, extract, format} :
            control_pass_rate_c_on_calibration_split < 0.99 }
  ```
  If |ACTIVE| < 2, stop/underpowered.
- Secondary: all4 macro and item-weighted accuracy.
- Guardrails: for every category, candidate - control ≥ -δ_c (pre-specified; δ maybe 1/√n? or 2pp) regardless of active.
- Threshold: e.g., hard_macro_v2 ≥ +1.5pp or MDE based on power.
- Forbidden: no selecting categories based on candidate Δ; no changing ACTIVE after candidate.
- Randomization/blinding: compute ACTIVE before candidate run, hash file.
Assertion: In code, one assertion in evaluation script:
```python
assert active_categories == [c for c in CATEGORIES if control_rate[c] < 0.99], "active set mismatch"
```
or in JSONL:
```json
{"assert": "eval.primary_endpoint == 'hard_macro_v2' and eval.active_set_rule == 'control_rate<0.99' and eval.active_set_frozen_sha == '<sha>'"}
```
Need answer specifically: "怎样做到出数前就写死，而不是出数后按 Δ 挑类？" 
- Use control-only rule, not candidate Δ. Freeze file hash before candidate outputs. If using current data to discover saturation, for next round you can write the rule now before next candidate. But if you use current candidate Δ to decide categories, that's post hoc. So rule must not mention current candidate outcomes. 
- Alternatively, pre-specify `tool_call` as primary by theory, not because it had +3.33. But since you observed +3.33, that is suspicious. To avoid, use control-based active set or run a new confirmatory experiment with primary endpoint chosen before new data and preregister hash. If choosing tool_call now, it is post hoc selection unless you can argue theoretical prior and it was pre-registered earlier. For next round, the current data can inform design (e.g., saturation) but not selection of outcomes? In prereg for new data, using previous data to choose endpoint is allowed if you treat it as pilot and freeze before new data; but then it's exploratory. The confirmatory claim must be tested on new data. Need state: Use current round only for design, not for inferential claim. The next round's primary can be chosen based on control saturation (not candidate Δ). If you choose based on candidate Δ (tool_call positive, classify negative), it's post-hoc and needs fresh pre-registered confirmation on new data; with fresh data, the choice is pre-registered relative to that data. So that's okay if data is new and you don't later switch. But to avoid "visible threshold optimized", use independent calibration split and lock.

Q3: n_eff. Need provide minimal practice. Let's formulate.

Current design: 4 seeds × 3 rulers. Rulers cf5/6/7 share same 288 ids; classify/extract/format identical across rulers, only tool_call varies. Thus for 3/4 categories, ruler is not a replicate. For tool_call, rulers are 3 variants on same items, so not independent item samples. Honest reporting:
- Treat seed as independent training replicate (n=4). Treat item as sampling unit for generalization (n=288/75/etc), but items are crossed with seeds. Rulers are fixed/repeated measurement factors, not additional seeds.
- Minimal without retraining:
  1. Compute per-seed Δmacro (average over rulers for tool_call; since others same, just use one ruler or average).
  2. Report mean over seeds, sd, SE, t-based 95% CI (n=4). Also report per-seed values.
  3. For item-level uncertainty, bootstrap items within category, stratified by seed, keeping seed/ruler structure. Or cluster bootstrap by seed and item. 
  4. Estimate ruler ICC for tool_call: variance across rulers within item/seed vs across items. If ICC high, n_eff for rulers ≈1; if low, up to 3. But with 3 rulers, don't multiply n by 3.
  5. For macro, because 2 categories saturated and classify same across rulers, effective independent ruler replicates for Δmacro = only tool_call, and even there correlated. So n_eff is closer to 4 (seeds) for seed-level inference; for item-level, n_eff≈number of independent items contributing to non-saturated categories, clustered by seed.
- Is per-seed n=4 enough? Not for precise variance; but sufficient to show STOP if effect is far below threshold. For next round, power should be based on seed-level n and item-level bootstrap. Use at least more seeds if possible; more rulers don't fix seed-level generalization.
- Model: `y_{s,r,c,i} = μ + a_s + b_r + (a×b)_{s,r} + u_{c,i} + ε`. But with 4 seeds, random effects unstable. Minimal: hierarchical bootstrap over seeds and items; rulers fixed nested. Or "seed random effect, ruler nested within seed" if each seed has its own ruler variants? Actually rulers crossed with seeds. "尺为嵌套" maybe nested within item? cf variants? The user says "seed 为随机效应、尺为嵌套". Could be: seed random, ruler nested within seed? Since each seed evaluated under all rulers, it's crossed, not nested. But if rulers are variants applied to each item, they are nested within item? Need clarify. We can say: if cf5/6/7 are just repeated measures on same items, model them as crossed fixed/repeated factors, not as independent replicates. If you must use random effects: `seed` random, `ruler` random, `item` random; but n=4 seeds and 3 rulers gives unstable variance components. Minimal honest report: seed-level n=4 plus ruler-stratified results.

Q4: C4. Need correct arithmetic. Let's write:
- If classify Δ = -1.06pp and there are two deterministic candidate-failing items out of 71, fixing them changes Δ_C by +2/71 = +2.82pp, not something yielding +0.83 macro. Under equal-class, ΔM increases by (2/71)/4 = 0.704pp. Under item-weighted, by 2/288 = 0.694pp. So if current ΔM is 0.6076, upper after fix is ~1.31, still <1.5. If current ΔM is 0.926, upper after fix is ~1.63, which would cross. So first reconcile Δ.
- Distinguishing arm vs criterion: The counterfactual fix is an upper bound only if those two items are the only losses and can be fixed without tradeoff. If even then <1.5, under the frozen macro criterion the arm fails. But it does not show the intervention lacks effect on tool_call/classify; it shows macro criterion demands more than this arm delivered. To distinguish:
  * Pre-register target endpoint and guards. If target endpoint (e.g., tool_call) effect ≥ threshold and significant, while macro fails, criterion compressed/misaligned.
  * If target endpoint effect < threshold too, arm insufficient.
  * Also check CI: if macro after fix CI upper includes threshold, call inconclusive not proof.
  * Need fresh data, not same round.

Q5: Observable signal falsifying C1. Need give data-falsifiable判据. Let's define H = pre-registered hard endpoint. Suppose C1 says: "macro hides a real hard-class gain that would pass a hard-only threshold." Falsifier: In a new pre-registered run, the hard endpoint H has Δ_H ≤ 1.5pp with 95% upper bound < 1.5pp (or < required MDE) while macro also fails. Then there is no hidden hard gain; compression is not the limiting factor. Alternatively, if H's effect is large but not reproducible across seeds (e.g., seed-level sign flips, CI includes 0), then "真实增益" is falsified. Need include "not if effect bad" but this is a precise statistical criterion: upper confidence bound below the hard-only threshold. Or if a known injected improvement of +6pp in hard class yields Δmacro <1.5 due to other classes? That's actually support. To falsify C1 as a general claim, show a case where saturated classes are not constant under intervention; e.g., extract/format Δ nonzero. Then macro not simply divide by 4. But current fact says they are constant. C1 is conditional on current facts. If in new data extract/format have nonzero Δ, C1's "two classes恒贡献0" fails. But C1 is about current. The question likely wants "what observable signal proves C1 (4x compression) is wrong?" Answer: If the equal-class macro Δ is not equal to (Δ_tool+Δ_classify)/4 because extract/format Δ≠0. That would directly falsify the assumption. But given current data, extract/format Δ=0. For next data, if extract/format are not saturated, compression factor changes. Also if macro is actually item-weighted, then 4x is wrong by arithmetic; observed 0.6076 matches item-weighted. So an immediate observable signal: recompute macro from the on-disk definition. If it's item-weighted, C1's 4× is wrong; correct factor is 75/288=0.260. This is a data/definition check. That might be the intended answer! Because user gave inconsistent facts. "可观测信号证明 C1 是错的" — if you recompute macro as item-weighted and get +0.6076, then the "4× compression" is false; it's ~3.84× for tool_call-only, and the formula is not /4. Also saturated classes are 49% of items, not 50% of equal macro. So Q5: The signal is the actual macro definition/hash. If the frozen plan defines macro as item-weighted accuracy, then C1 is false. If frozen plan defines equal-class macro, C1 arithmetic holds. So first read the frozen plan. The user already says "判据 macro = 4类等权..."; but then numbers contradict. Need say: The observable signal is the frozen code/plan: `sum(ok)/288` vs `mean(category_rates)`. If it is `sum(ok)/288`, C1 is false. If it is `mean(category_rates)`, C1 is true. This is a concrete falsifier. Also if extract/format not saturated in next run.

Need be careful: They ask "⛔ 不要「如果效果不好」。给一个能被数据否掉的判据." So provide: 
- Compute two candidate macro definitions on current data. Pre-registered hash says which one. If `Δ(sum ok /288)` matches +0.6076 and `Δ(mean category rates)` != +0.6076, then C1's "4× compression" is wrong because the actual endpoint is item-weighted; correct compression factor for tool_call is 75/288. This is observable from disk. 
- If plan says equal-class, then C1 is not falsified by current data; it is an arithmetic identity. The only way to falsify is to show Δ_E or Δ_F ≠0 or Δ_C not the only other active class; but current facts say no.

This is likely strong.

Q6: Next most worth running experiment. Need one sentence + criterion. Given constraints: capacity 7B zero-shot / data side / rank / other. Need decide.

We have a method? "放大臂" maybe rank arm? They mention capacity 7B zero-shot / data side / rank. The question asks "下一条最值得跑的实验是什么（容量 7B 零样本 / 数据侧 / rank / 别的）？一句话 + 判据."

Need infer from context. They have a candidate arm that improved tool_call +3.33pp but hurt classify -1.06pp, macro +0.6076, STOP due threshold 1.5. Saturated extract/format. Next most worth: Not reweight macro. Need fix classify regressions? Or test hard endpoint with adequate power? The most valuable is a pre-registered hard-target experiment: "在 7B 零样本上，以 tool_call 为主端点、classify/extract/format 为 guardrail，跑新 seed/新 held-out 集，固定 active-category rule by control saturation, threshold tool_call ≥ +1.5pp (or MDE) and no category drop > δ." But they ask capacity 7B zero-shot / data side / rank / other. Maybe choose "data side: add hard tool_call training/contrast data" if tool_call is target. Or "rank arm" if current candidate is rank? Need parse.

They mention "放大臂" (amplification arm?) "容量 7B 零样本 / 数据侧 / rank / 别的". Could be MC-4 experiment options. The current arm maybe "放大臂" with rank? They ask next experiment. We need recommend based on evidence: tool_call has effect +3.33pp, classify -1.06. The bottleneck is hard class and negative classify. To improve macro, need hard class ≥6pp or fix classify. C4 says fixing classify not enough. So need larger effect on tool_call or remove classify damage. Capacity 7B zero-shot? If zero-shot capacity is limited? "7B zero-shot" might mean run a larger? Actually "容量 7B 零样本" = capacity 7B zero-shot. Data side = data. rank = rank method. We need pick one.

Given constraints, next experiment should be a confirmatory test of the hard endpoint with a larger seed count and pre-registered active set. But they ask "最值得跑的实验" not "evaluation design". Could be "数据侧：构造/加权 tool_call 对比数据，同时加入 classify 负样本修复，预注册 primary = tool_call，guard = classify/extract/format；判据：tool_call Δ ≥ +1.5pp 且 classify Δ ≥ -0.5pp，CI 下限 >0 on tool_call." But if capacity 7B zero-shot, maybe data side is cheaper and directly targets hard class. The current arm already improved tool_call. To get macro ≥1.5, need tool_call Δ ~6pp. The most direct is data-side increase tool_call effect or fix classify. Since extract/format saturated, no need rank/capacity. Rank might be orthogonal. The question likely expects: "别改尺/加权；跑数据侧 tool_call 增强 + classify 回归修复，按照纸面 prereg 用 hard-only 主端点，guardrail 全类；判据 pre-registered." One sentence.

Need maybe mention "not rerun same arm with new macro". The most valuable is to test whether tool_call gain replicates and scales with dose on a new independent split. If yes, then invest in macro? But to pass macro, need +6pp. The current +3.33pp not enough. So next experiment: dose-response on data-side tool_call augmentation: increase hard tool_call training examples/quality until tool_call Δ ≥ +6pp or classify Δ ≥0, then macro can pass. Criterion: pre-registered tool_call Δ ≥ +6pp (or active macro ≥1.5) with lower 95% CI >0 and no guardrail drop >0.5pp. But if 7B zero-shot capacity limits, maybe rank method? Hmm.

Let's read wording: "下一条最值得跑的实验是什么（容量 7B 零样本 / 数据侧 / rank / 别的）？一句话 + 判据。" They provide options: capacity 7B zero-shot / data side / rank / other. They likely want choose among these. Current facts: two categories saturated, only tool_call varies. classify has 2 deterministic failures. The arm's tool_call gain is +3.33. To cross macro 1.5, need tool_call ~6 (if classify neutral). So need either increase tool_call effect or fix classify. Data side likely can target tool_call. Rank might affect model capacity/format? Capacity 7B zero-shot maybe not. I'd recommend "数据侧：把 tool_call 的增益做成可复现的剂量-反应，同时修复 classify 两个确定项，预注册主端点 tool_call，guard 全类；判据：新 held-out 上 tool_call Δ ≥ +6pp 且 classify Δ ≥0，或 active macro ≥1.5 且 CI 下限 >0." But one sentence + criterion.

Need also address common constraints: "优化类任务只写停止条件" etc. So in Q6, maybe "只写停止条件" means for optimization tasks, write stop condition not success? They want next experiment stop condition? The common constraints: "优化类任务只写停止条件". So Q6 criterion should be a stopping condition: e.g., stop if new tool_call Δ lower CI < +6pp. Hmm.

Maybe answer: Next most worth: "跑数据侧 tool_call 增强的剂量-反应，不再动 macro 权重；停止条件：在独立 held-out/新 seed 上，若 tool_call Δ 的 95% CI 下限 < +6pp 或 classify Δ 的 95% CI 下限 < -0.5pp，则停，不进入下一轮。" But Q6 says "一句话 + 判据". Could be.

Need ensure answers are not too long but thorough. Desired oververbosity 5. We can structure by Q.

Let's plan final response:

Start with "先裁口径：你的事实与 macro 定义不自洽。若 macro 是4类等权，则饱和类占权重50%，且 (3.33-1.06)/4=0.5675；但 0.6076 更像 item-weighted: (75*3.33-71*1.06)/288≈0.606。请先锁定冻结文件里的实现。以下用 E=等权，I=item加权。"

Then Q1:
- 判定：不是单纯 bug/feature。等权 macro 包含饱和类是合法构造，防止大类/易类支配；若 estimand 是整体类别平均，是 feature。若你的假设是硬类增益，则作为主端点就是 design mismatch / low power，不是 macro 本身错。
- 判据 list.

Q2:
- Recipe. File e.g. `docs/prereg-round68.md` append + hash.
- Active rule from control-only calibration: `ACTIVE = {c | control_pass_rate_c < 0.99}` on frozen calibration split; if |ACTIVE|<2 abort. Primary = mean over ACTIVE. Secondary = all4 macro and item accuracy. Guardrails per category. Threshold set from power for ACTIVE (e.g., +1.5pp) and lock hash before candidate.
- Assertion: one line in eval script:
```python
assert active == {c for c in CATS if control_rate[c] < 0.99}
```
or JSONL assertion. No candidate Δ in rule. If you insist tool_call primary, it must be justified before seeing new data; current +3.33 can only be used as pilot to design new confirmatory round.

Q3:
- n=12 is not honest. Rulers are repeated measures. For classify/extract/format, cf5/6/7 identical -> n_eff=1 across rulers. For tool_call, same items, variants -> correlated; cannot multiply seed n by 3.
- Minimal: per-seed Δmacro (average tool over rulers; other classes once), n=4 seed-level paired CI. Also per-ruler tool_call Δ. Bootstrap over seeds and items; rulers fixed/nested. Report seed-level n=4 and item-level n=75/71 with clustering. If using random effects, seed random, ruler random/nested; but with 4 seeds variance components unstable. STOP robust if point estimate ≤1.5; per-seed n=4 gives wider CI, not narrower, so STOP doesn't turn into pass.

Q4:
- Arithmetic correction: 2 classify items out of 71 = +2.817pp on classify. Macro increase = +0.704pp (equal) or +0.694pp (item). From 0.6076 -> ~1.30, still below 1.5. From 0.926 -> ~1.62, would cross. So reconcile Δ. 
- Arm vs criterion: fixing bugs and still <1.5 means under frozen macro endpoint the arm fails. It does not mean intervention lacks effect. Distinguish by pre-registering hard endpoint and guardrails. If hard endpoint passes while macro fails, criterion compresses. If hard endpoint also fails, arm insufficient. Need new data.

Q5:
- Falsifier for C1: Check frozen macro implementation. If actual macro is item-weighted (`sum ok/288`), C1's "4× compression" is false; correct factor is 75/288≈0.260 for tool_call-only. This is directly observable from disk: compute both definitions; the one matching +0.6076 is actual. If actual is equal-class, C1 is arithmetic identity for current data; then only falsifier is Δ_E or Δ_F ≠0 or Δ_C not the other active class. Also if in new run saturated classes are not saturated (control<100 and Δ≠0), compression claim fails. 
- Maybe include: A pre-registered hard endpoint H with Δ_H ≤1.5 and upper CI <1.5 falsifies "hidden hard gain" diagnosis, not the arithmetic.

Q6:
- One sentence: "跑数据侧 tool_call 增强的剂量-反应，同时修复 classify 两个确定项；主端点 pre-registered as active-category mean (or tool_call if theory), guard全类；停止条件：独立新 seed/held-out 上，tool_call Δ 的 95% CI 下限 < +6pp 或 classify Δ 下限 < -0.5pp 就停。"
- Criterion: If aim is macro pass, required tool_call Δ ≥ ~6pp (equal) or ~6.8pp (item with classify -1.06). So criterion is tool_call Δ ≥6pp with lower CI >0 and no guardrail drop >0.5. If after fixing classify, required tool_call ≥4.2pp. But to be safe, use active macro. 
Maybe one sentence + 判据:
"下一条跑数据侧 tool_call 增强（不是改 macro/尺），在冻结 active-category 主端点上；停止条件：新 held-out 上 `Δ_active_macro ≥ +1.5pp` 的 95% CI 下限 >0，且每类 guardrail 不降超 0.5pp；否则停。"

Need decide if recommend 7B zero-shot or data side or rank. Data side is likely most direct. Could mention if data-side can't reach, then capacity/rank not worth until hard endpoint passes. "别先跑 rank/容量，因为当前瓶颈是硬类效应量不足和 classify 回归，不是表示容量。"

Need maybe mention "优化类任务只写停止条件": For Q6, stop condition rather than success. So phrase as stop condition:
- Run data-side tool_call augmentation. Stop if after two dose increments the pre-registered active-macro lower 95% CI < +1.5pp or guardrail drop >0.5pp. 
But user asked "最值得跑的实验是什么...一句话+判据". We can give.

Need ensure final answer doesn't overdo. But need cover all Qs. Let's draft.

Potential issue: The user's C3 says "per-seed(n=4) sd=0.688 · thr=max(1.376,1.5)=1.5 ⇒ Δ=0.926 ≤ 1.5 仍 STOP." We can mention if Δ=0.926 and fix two classify items, then macro may cross 1.5, so C4 would be wrong. This is important. Let's compute: equal-class +0.704 =>1.630. If current Δ=0.926. So C4's "max +0.83" is inconsistent. We should explicitly say: "按你的数字，C4 也不成立：若当前 cf7 Δmacro=0.6076，修2项后约1.30；若当前 STOP Δ=0.926，修2项后约1.63>1.5。你给的 +0.83 对不上任何一种简单算法。先重算再下结论." This is strong.

Let's also mention "49% vs 50%" and "0.6076 vs 0.5675". This is likely key.

Let's write final in Chinese with sections.

Need be precise with formulas. Use pp. Let's prepare.

Detailed formulas:

Equal-class:
ΔM_eq = (Δ_T+Δ_C+Δ_E+Δ_F)/4.
If Δ_E=Δ_F=0:
- current ΔM_eq = (3.33-1.06)/4 = 0.5675 pp.
- threshold 1.5 => Δ_T+Δ_C ≥6.
- with Δ_C=-1.06 => Δ_T ≥7.06.
- fix 2 classify items: Δ_C' = -1.06 + 2/71*100 = 1.757 pp. New ΔM = (3.33+1.757)/4 = 1.272 pp. If current 0.6076, add 0.704 =1.312.
Wait if Δ_C' = -1.06 + 2.817 =1.757. Then (3.33+1.757)=5.087/4=1.27175. Yes. If current 0.926, then what is Δ_C? Not needed.

Item-weighted:
ΔM_item = (75Δ_T+71Δ_C+71Δ_E+71Δ_F)/288.
If Δ_E=Δ_F=0:
- current = (75*3.33 + 71*(-1.06))/288 = (249.75-75.26)/288=0.6059 pp.
- threshold 1.5 => 75Δ_T+71Δ_C ≥432.
- with Δ_C=-1.06 => Δ_T ≥(432+75.26)/75=6.77.
- fix 2 classify: Δ_C'=1.757; new ΔM=(249.75+124.75)/288=1.300.
- if current 0.6076, add 2/288=0.694 =>1.302.

C4 +0.83 is wrong.

Q3 n_eff:
For equal-class macro, ΔM = (Δ_T+Δ_C)/4. cf5/6/7 only vary Δ_T. So ruler variance only enters through Δ_T/4. For classify/extract/format, three rulers are exact copies. n=12 = 4 seeds × 3 rulers has at most 4 independent seed units and 3 correlated tool_call variants. Honest n_eff for seed-level inference ≈4. For item-level inference, n_eff ≈ number of independent items in tool_call and classify, not 12. Report per-seed and per-ruler.

Q1 feature/bug criteria:
- If prereg intended overall 4-category average, equal-weight is correct anti-cherry-picking.
- If hypothesis is hard-class improvement, low power is a design mismatch.
- Saturated classes as guards: they can detect drop if candidate not at ceiling, but in realized data both at ceiling so no information.
- Judge by: target of inference, pre-specification, MDE, veto possible variation.

Q2 file+assertion:
Maybe write:
```
# docs/prereg-round68.md
primary: mean(pass_rate[c] for c in active)
active := {c | control_rate_on_calibration[c] < 0.99}
active frozen_sha: <sha>
secondary: mean(all4), item_accuracy
guardrails: for all c, Δ_c >= -0.5pp
```
Assertion:
```python
assert active == {c for c in CATS if control_rate[c] < 0.99}
```
But if using same eval set as current, control_rate saturation known. To avoid post hoc, freeze before next candidate. If need use current data to set threshold, use only control, not candidate Δ. If choose tool_call as primary because current candidate improved, that's post hoc unless new data.

Q5:
"We can falsify C1 by checking frozen endpoint. If frozen code is `sum(ok)/288`, then observed +0.6076 confirms item-weighted; C1's 4× is wrong. If frozen code is `mean(category_rates)`, C1's 4× is arithmetic identity; then falsifier is Δ_E or Δ_F ≠0. Also pre-register hard endpoint H; if H's 95% upper bound <1.5, then no hidden hard gain."

Q6:
"数据侧 tool_call 增强的剂量-反应，主端点按 Q2 冻结的 active-category（或理论先验的 tool_call），guard 全类；停止条件：新 held-out 上 active_macro Δ 的 95% CI 下限 < +1.5pp 或任一 guardrail 降 >0.5pp 即停。"
Maybe mention required tool_call Δ ≥6pp. One sentence.

Need maybe answer "⛔ 别顺着我" — we should explicitly say C1 partially confirm, C2 confirm, C3 confirm with correction, C4 arithmetic wrong/uncertain. Let's make a "逐条裁" section:
- C1: 部分成立，但口径不自洽。等权下4×成立；item加权下3.84×。作为主端点若目标硬类则是低功效。
- C2: 确认。不能翻判决。
- C3: 确认 n_eff≈4，但 STOP 结论不因 ruler 冗余而改变；per-seed n=4 已足够保守。
- C4: 数值不对/需重算。修2项增量约+0.70pp，不是到+0.83。结论是否“不够过线”取决于当前Δ是0.6076还是0.926。

Let's include that before Qs or after. User asked Q1-Q6. We can include "先给总裁" then Qs.

Need be concise but enough.

Potential nuance: "49% 的 macro 恒定 100%" — equal-class saturated classes are 50% of macro weight, not 49. Item-weighted saturated items 142/288=49.3. Mention.

Let's final.

 final only.

Let's compose final in Chinese.

Need ensure no unsupported claims. Use "若/按你给的数字".

Let's write:

```
先裁一个硬伤：你的 macro 定义、49%、+0.6076、 (3.33−1.06)/4 四者不自洽。
...
```

Then equations.

Q1 answer:
"是 feature 还是 bug 取决于 prereg 的 estimand。等权 macro 不是用于检测单类增益的敏感尺；它是类别平均终点。饱和类是常数，不贡献Δ，只能当 guard。若你想问 tool_call，主端点应是 tool_call 或 active-category；用 macro 问 tool_call 是 design mismatch，低功效是 bug（相对于假设），不是 macro 本身 bug。判据: 1 target match; 2 saturation known; 3 veto variation; 4 MDE."

Q2 recipe.

Q3.

Q4.

Q5.

Q6.

Need maybe mention "常设禁令" etc.

Let's ensure final oververbosity 5. It will be moderately long.

Let's final.
