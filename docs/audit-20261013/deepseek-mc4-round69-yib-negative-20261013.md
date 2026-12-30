# DeepSeek 咨询（2026-10-13 · 第 69 轮）：(乙)-b 负结果真伪 + 下一杠杆

> ⚠ 触发：即将更新【下一杠杆裁决/设计】。⚠ 结论**未落地** —— 本页只是提问与答复，动作另记。

## 我的提问（全文）

> ⭐ MC-4 第 69 轮。只问一件：**(乙)-b 结构化蓝图轨迹的负结果（总闸 DROP / 靶上却 +5）是真结果还是伪阴性？下一杠杆取哪条？** 请逐条裁，⛔ 别顺着我。
> 
> 【A. 本轮实测 · (乙)-b pilot 判决（s20261011 · 训+评 cf5/6/7 全跑完）】
> Δ_yi = -10.3009 pp（cf5 -10.7639 / cf6 -10.7639 / cf7 -9.3750；单 seed s20261011）
>   veto(任一 Δ_sub≤-1.5) = tool_call -20.8889 / classify -15.4930 / format -4.2254；extract +0.0000（71/71 保住）
>   ⇒ 冻结件 §3 判决 = DROP（(乙) 在 s11 无正信号 ⇒ ⛔ 不扩 4 seed）
>   同臂 12 真缺口（cf5/6/7 合计解数≤3）：base 2/36 → (乙)-b 7/36（Δ解 +5）
>     其中 ★新解 cf4_to_0030 0/3→2/3 · cf4_to_0032 0/3→2/3 · cf4_to_0033 0/3→2/3；↓丢 cf4_to_0005 2/3→1/3
>   红判据 G（cl_tsign gold=中性 · 12 条）：base 3/12 → (乙)-b 6/12（Δ +3）⇒ pre-reg §4 = BETWEEN（带内）
> 
> 【B. 回归形状 · 已核确定性】
> 35 条回归（base✓→cand✗）在 cf5 与 cf6 上【逐条逐字节相同】⇒ 确定性、非噪声：
>   classify 标签错 ×12（开仓→加仓×4 · 价量→事件面×2 · 拒绝↔通过×2 · 下降→震荡×2 · 震荡→上升×1 · 看多→看空×1）
>   tool_call 缺必填参数 ×11（channel×8 · days×2 · category×1）· 期望不调用工具却调用 ×5 · 工具错 ×3（get_recent_news→search_news）
>   format 键 'pct' 类型错 ×3（期望 number 实得 str）· tool_call 参数值截断 ×1（'002027'→'0027'）
> 
> 【C. 归因 · 三条已核 + 一条已排除】
> (C1) 原样输出探针：
> 原样输出探针（逐字复刻 mc4_probe_eval.gen_reply：SYSTEM/build_prompt/贪心/MAX_NEW=256 · bf16 base+运行期Δ）· 6 条：
>   · `_trace` 【确实在推理时吐出】（6/6）—— 但**答案在前、`_trace` 在后**
>   · **⛔ 无截断**：gen_tokens=23–57（max=256）· hit_cap=False · ends_with_brace=True（6/6）
>     ⇒ **截断假说被实测证伪**（pre-reg §5 自己登记的截断风险，未发生）
>   · `_trace` = **与答案自洽的事后合理化，不是计算**：cf4_to_0050 答案 tool=search_news 且 trace=「工:search_news」；
>     cf4_cl_0001 答案 label=加仓 且 trace=「判:加仓」；cf4_cl_0065 trace=「门:题面; →结:看多」（`门:题面` 是**退化的假门**，没算 |t|<1）
>   · 每条 prompt 都【印着工具表】gold 工具确在其中（cf4_to_0050 gold=get_recent_news 与 search_news **都在**表中）；
>     cf4_cl_0065 的**题面逐字写着**「规则：|t| < 1 ⇒「中性」；否则 te_ex>0⇒「看多」, <0⇒「看空」」⇒ ⛔ 不是尺子缺陷，是规则跟随失败
> (C2) 语料自审：
> 语料自审（(乙)-b 生成器 · 871 条）：`_trace` 与 gold 【不冲突】—— trace「工:<名>」与 gold tool 不符 = **0 条**；
>   仅 3 条 args={} 时 trace 写「参:无」（良性别名）。⇒ ⛔ 不是「语料把答案教错」
> (C3) loss 覆盖面（稀释）：
> loss 覆盖面（读 mc4_qlora_train.py）：`encode()`=`json.dumps(row['answer'])`，而 `answer`=`y_hard`（:87）；
>   遮罩=「system+user+`<|im_start|>assistant\n` 全 -100；loss=JSON+`<|im_end|>`」⇒ **loss 覆盖 `_trace`**。
>   dry-run loss-tok：**(乙)-b 23/64 vs base 6/16**（≈4×）⇒ **answer token 占梯度的份额被 trace 稀释到 ~1/4**。
>   ⭐ 已核：若把 trace【从 loss 里遮掉】= **无操作**（推理 prompt 里没有 trace ⇒ 遮掉后模型根本见不到它）；
>     「trace 放 prompt（输入侧脚手架）」这条路 round-64 已闭。⇒ 唯一未测的修法 = **给 answer token 加权（降 trace 权重）**。
> 
> 【D. 步2 外网/文献】
> 步2（外网/文献，全部 engine-extracted 片段，非综合）：
>   · arXiv 2602.21786v1 (D-COT)：CoT 蒸馏【常致小模型 overthinking】⇒ **性能退化 + token 消耗上升**。
>   · arXiv 2609.09707v1 (Token-Trimming)：SFT 对**全部 target token 施加均匀交叉熵**，而不同 token 学习信号不等 ⇒ 均匀处理欠优。
>   · arXiv 2605.11651v4 (Hide to See)：**reasoning-prefix masking** 有助蒸馏。
>   · arXiv 2605.02028v2（旧）：机制 = **模仿非执行**。· arXiv 2605.21127v2（旧）：轨迹塌陷，须另报轨迹结构指标。
> 
> 【E. 我（步3 二次思考）倾向、请推翻】
> · 我把 (乙)-b 的负读成【**真·权重级退化**】：探针证明无截断、trace 是自洽合理化（模仿），语料不与 gold 冲突 ⇒ −10.3pp 是训练把答案分布改坏了（工具选错/漏参/标签翻/pct 变字符串），与 D-COT「小模型 overthinking→退化」一致。
> · ⚠ 但**靶在动**：12 真缺口 base 2→7/36（+5，含 ★新解 to_0030/0032/0033）· G 门 3→6/12。
> · ⭐ **我的自我怀疑（准则29 判据粒度）**：我用 §3【总闸】(Δ_yi≤−1.5) 判 DROP，而这个杠杆的**设计靶**是那 6 题规则可算缺口 + G 门。总闸对「靶向杠杆」是否**失明**（把 bulk 的伤当全部）？⇒ 该不该给 (乙) 一类【靶向杠杆】单列判据，还是「总闸 DROP 就是最终、靶上 +5 不足以翻案」？
> 
> ═══════ 请逐条裁（⛔ 别顺着我；宁可说「你问错了」）═══════
> 【Q1】(乙)-b 的 DROP 判决对不对？**负结果是真的（权重级）还是伪阴性（还有未隔离因子）**？给**唯一结论**。
>   ⚠ 我已核/已排的四条见 §C（截断=证伪 · 语料=无冲突 · trace=模仿 · 稀释=真但遮掉=无操作）。若你判「伪」，请指出**我漏的那条通路**是什么、如何用一个输入证它。
> 【Q2】(乙) 是否已被**两条独立通路关闭**（r64 输入侧脚手架 + r68 输出侧轨迹）⇒ 该登记为【已闭轴】？还是「唯一未测的 answer-加权修法」值得一跑？（一句话裁 + 判据）
> 【Q3】(乙)-b 在**它自己的靶**上为正（12 缺口 +5 · G +3），总闸却 DROP ⇒ 这是【真负】(总闸为准) 还是【判据粒度错】(该给靶向杠杆单列口径)？给判据区分「靶向杠杆」与「靠靶挑口径（事后挑口径）」。
> 【Q4】(甲)(乙) 后的**下一杠杆**：(丙) 外置验器 / 锁 v3 / 把 rank 正分量单独立成训练杠杆 / 7B 支 / **别的**？一句话 + 判据。（⛔ 别用「如果效果好」。）
> 【Q5】给所选杠杆一个【可证伪判据】(能被**一个输入**弄红)。
> 【Q6】若最终就是【锁 v3】：写出本子线【停止条件】(优化类只写停止条件)，并说清它与「用户指令②还在查否定」如何并存。
> 
> ════ 共同约束 ════
> · 结论不随口径变就不该事后挑口径 · 可见阈值会被优化掉(准则21) · 代理量当锚点双向错(准则16) ·
>   判据粒度不得粗于事实粒度(准则29) · 优化类任务只写停止条件 · 一条不在通路(且没喂靶)的断言=不存在 ·
>   先读它自己声明的规矩 · 判据会不会恒真/恒不开 · 轮次号大≠更权威（以被喂全那轮为准）· 未核就写未核。

---

## 顾问答复

(content)

先读规矩：冻结件 §3 的总闸是 veto；pre-reg §4 的 BETWEEN 是二级读数。准则29 只要求另报靶向指标，不等于靶上 +5 能翻总闸。下面逐条裁。

## Q1 — 真结果还是伪阴性？
**唯一结论：真负，DROP 对，不是伪阴性。**  
负是权重级/优化级退化，不是截断、语料、尺子、噪声造成的假象。

关键点：  
- C1 已证伪截断，且 `_trace` **在答案之后**。因果 LM 里，后置 `_trace` 不能给答案 token 提供计算条件；训练它最多提供辅助梯度/正则，不能当答案的 scratchpad。  
- C2 排除语料教错；C3 显示 loss 覆盖 trace，answer 份额被稀释。  
- B 的 35 条回归在 cf5/cf6 逐字节相同，说明是确定性权重破坏，不是采样噪声。  
- 靶上 +5 / G +3 是带内正信号，但不足以证明“蓝图轨迹在计算”；更像是辅助正则的局部副作用或选择效应。

你 C3 里那句“遮掉 trace = 无操作”我判为**未核/表述可疑**：若指推理 prompt 里没有 trace，那只证明 trace 不作为输入；若指 token-mean CE，遮掉 trace 会改变分母和 answer token 的有效权重。未给 reduction 公式前，不能写成已核。  
但即便这个点未核，也不把原 pilot 改判为伪阴性：原 (乙)-b 配置的负结果是真的。

## Q2 — (乙) 是否已闭轴？answer-加权值得跑吗？
**裁：后置 trace 版 (乙) 应登记为已闭轴；answer-加权不值得作为下一杠杆。**  
理由：答案在前、`_trace` 在后，后置 trace 不参与答案计算。给 answer 加权最多是降低辅助正则强度，把模型往 base 推，不会把后置 trace 变成前置计算。  
若有人坚持跑 answer-加权，判据应是：在 s20261011 同 eval 上，若 `cf4_cl_0065` 仍不能输出“中性”，则 (乙) 轴彻底闭；不需要扩 seed。

## Q3 — 靶上为正、总闸 DROP，是判据粒度错吗？
**裁：总闸 DROP 是最终，真负；靶上 +5 可记录，但不能翻案。**  
区分“靶向杠杆单列”与“靠靶挑口径”：

- 合法靶向单列：训练前 pre-reg 明确该杠杆 primary endpoint 是固定靶（12 缺口/G 门），总闸只作 guardrail；若总闸红，结论只能是“靶向有效/guardrail 红”，不是 PASS。
- 靠靶挑口径：总闸红后，才从 12 缺口里挑 3 条新解，忽略 35 条回归、veto、extract 之外的崩坏，宣布成功。

你这里 pre-reg §4 已有 G 门 BETWEEN，所以靶上 +5 可以记为二级证据；但 §3 总闸优先，DROP 不改。

## Q4 — 下一杠杆取哪条？
**取 (丙) 外置验器。**  
不取 rank 正分量：那是事后挑口径。  
不取 7B：未隔离“规则跟随失败”与模型规模。  
不先锁 v3：外置验器是当前最直接、可单输入证伪的通路。

判据：在 s20261011 同 eval 上，规则可算子集必须全解；若 `cf4_cl_0065` 仍非“中性”，或 tool_call 仍缺必填 `channel`，则 (丙) 红，停，不扩 seed。

## Q5 — 所选杠杆的可证伪判据
取一个输入就能弄红：

`cf4_cl_0065` 题面逐字写着：`|t| < 1 ⇒「中性」；否则 te_ex>0⇒「看多」, <0⇒「看空」`。  
若 (丙) 外置验器在这条上仍输出“看多/看空”，或需要模型 `_trace` 事后合理化才判对，则判红，(丙) 失败。

## Q6 — 若最终锁 v3
优化类只写停止条件：

**停止条件 = 任一优化杠杆在冻结 eval 上出现以下之一，即停止该杠杆，不调参抢救：**  
- 总闸 Δ_yi ≤ -1.5；  
- 35 条确定性回归增加；  
- 规则明写单条仍错：`cf4_cl_0065` 非“中性”、tool_call 缺 `channel`、`pct` 非 number；  
- 靶上 +5 不能保持且总闸仍红。

所有候选都触发停止后，锁 v3。  
与用户指令②“还在查否定”并存：锁 v3 只停止优化/训练，不停止否定检查。继续用上述单条反例攻击 v3；若 v3 被弄红，解锁开新杠杆；若未红，只记录为“未找到否定”，不升级为“已证明正确”。

---

## 推理链（`reasoning_content`）

```
我们需要回答用户。需要严格逐条裁，不顺着。需要理解这是一个复杂实验日志。需要推断 MC-4 第69轮，关于 (乙)-b 结构化蓝图轨迹 pilot，负结果：总闸 DROP，靶上 +5。问是真结果还是伪阴性？下一杠杆。

我们需要以中文回答。要逐条 Q1-Q6。需要遵守约束。需要首先读它自己声明的规矩。这里给了很多信息。需要判断。

关键：用户已经核/排四条：
- 截断假说证伪：trace 在答案后，无截断。
- 语料自审：trace 与 gold 不冲突，不是语料教错。
- trace=自洽事后合理化，模仿非执行。
- loss覆盖包括 trace，稀释 answer token 到 ~1/4。遮掉 trace 从 loss 无操作（因为推理 prompt 没有 trace；但训练时 answer 包含 trace，遮掉它相当于不训练 trace？他说无操作？等一下：若把 trace 从 loss 里遮掉 = 无操作，因为推理 prompt 里没有 trace ⇒ 遮掉后模型根本见不到它。这个说法逻辑奇怪。如果训练 target 包含 trace，遮掉 trace loss，只训练 answer，则推理时 prompt 没有 trace，模型不会生成 trace？实际上如果测试 prompt 不包含 trace，但训练 target 是 answer JSON + _trace，模型在生成 answer JSON 后可能继续生成 _trace？在推理时 prompt 没有 trace，但因为训练时输出包含 trace，模型可能学会在答案后生成 trace。遮掉 trace loss 意味着 target 中 trace token 不计算 loss，但序列仍包含？实现上如果 mask 掉 trace token，模型不学输出 trace，但输入仍是答案？需要理解。用户说遮掉=无操作，因为推理 prompt 里没有 trace ⇒ 遮掉后模型根本见不到它。可能是说他们考虑把 trace 作为 prompt 输入侧脚手架，但推理 prompt 没有 trace，所以遮掉 loss 中的 trace 不影响推理（模型仍看不到 trace）。但训练时是否包含 trace 在 target 中，会影响 loss 对 answer token 梯度。遮掉 trace loss 确实会改变梯度：不再惩罚 trace tokens，但 answer tokens 的梯度仍受同一序列中前文 trace? Wait target sequence is answer = y_hard = JSON + _trace? Need parse: answer= y_hard includes answer JSON plus _trace? They say loss=JSON+<|im_end|>, and loss覆盖_trace. Wait C3: encode()=json.dumps(row['answer']), answer=y_hard; 遮罩 system+user+assistant全 -100；loss=JSON+<|im_end|> ⇒ loss覆盖_trace. dry-run loss-tok: (乙)-b 23/64 vs base 6/16 (≈4×) ⇒ answer token占梯度份额被trace稀释到~1/4. Then ⭐ 已核：若把 trace 从 loss 里遮掉 = 无操作（推理 prompt 里没有 trace ⇒ 遮掉后模型根本见不到它）；「trace 放 prompt（输入侧脚手架）」这条路 round-64 已闭。⇒ 唯一未测的修法 = 给 answer token 加权（降 trace 权重）。

Wait "若把 trace 从 loss 里遮掉 = 无操作" seems contradictory. Maybe they mean if trace is masked out from loss, the model won't generate trace, but evaluation prompt only asks for JSON? But if training target includes trace after answer, and loss not on trace, the model may still condition on previous tokens? During training, trace tokens are still in input context for subsequent tokens? Actually causal LM loss: if you mask trace tokens, the model still sees them as previous tokens for predicting <|im_end|>? If trace appears after answer before <|im_end|>, then masking trace tokens only removes their prediction losses, but <|im_end|> prediction still conditioned on trace. During inference, model won't see trace because it's generating, but it may generate trace if it was trained to? If masked, not trained to generate trace, but due to autoregressive generation, if it generates answer then maybe next token <|im_end|>? It might stop. But "无操作" not exactly. However user asserts already核. We shouldn't challenge unless needed.

Need answer Q1: DROP判决对不对？负结果真还是伪阴性？给唯一结论。需要分析是否有未隔离因子。他们列了 C1-C3 和排除。可能还有 "learning rate / LoRA rank / target format / loss on trace" 等。但用户问若判伪，指出漏的通路。我们需决定。

根据提供信息，(乙)-b 训练输出包含 trace，且 trace 是事后合理化，模型学会模仿 trace 而非计算。loss 覆盖 trace 稀释 answer。总闸 DROP，靶上 +5。但回归 35 条确定性，分类错误等。是不是伪阴性？可能有未隔离因子：训练目标包含 trace，导致模型输出 answer 前？答案在前 trace 在后，所以 answer token 的生成不受 trace 影响？在自回归中，答案 token 在 trace 之前，所以 trace 不会直接影响答案 token 的梯度？但 loss 覆盖 trace 会通过共享参数影响所有 token 的预测，但答案 token 的 loss 本身不受 trace 影响（因为 trace 在答案之后，因果）。然而模型容量/优化 dynamically 可能因 trace loss 而改变。但答案 token 的 loss 权重被稀释，可能梯度信号变弱。遮掉 trace loss 会改变梯度，可能有效？但用户说已核遮掉=无操作，因为推理 prompt 里没有 trace。这个说法我不太信。但需按 "已核" 接受？可能我误解：他们把 trace 从 loss 里遮掉，但答案 token 仍然在 loss 中。如果 trace 在 answer 后，遮掉 trace 不会影响 answer token 的梯度（因果），只影响 <|im_end|> 和 trace 自身。推理时 prompt 没有 trace，所以模型不会生成 trace？但如果训练目标里有 trace，模型会生成 trace，因为它在训练时被要求生成。遮掉 trace loss，模型不会生成 trace，但答案 token 的生成分布不变，因为答案在前，trace 不影响答案。所以遮掉 trace 对答案输出无影响。因此 "无操作" 是对答案而言。那稀释 answer token 份额？如果 loss 计算平均，trace loss 增加分母，确实会稀释 answer token 的梯度权重。但遮掉 trace loss 后，分母变小，answer token 权重增加，应该不是无操作。除非训练使用 sum loss 而非 mean，或者 LoRA 更新只看总梯度？但通常 mean。Dry-run loss-tok (乙)-b 23/64 vs base 6/16，说明 answer token 数？64 总 token，23 answer token? 4x. 如果 mean over tokens，trace tokens 占 41/64，梯度中 answer 权重 23/64=36%。遮掉 trace，answer 权重 23/23=100%，但总 loss 可能变小，学习率需调？不是无操作。用户说已核遮掉=无操作，可能他们的实现中 mask trace 后 answer 仍然见到? 需要小心。

也许用户的核心问题： (乙)-b 是 "结构化蓝图轨迹" - 训练模型输出 _trace 作为答案的一部分。负结果 DROP。但靶上 +5。问下一杠杆。可能是要判断判据粒度。总闸是平均 Δ_yi，靶是 12 缺口。总闸对靶向杠杆失明吗？

我们需要建立立场。可能答案：
Q1: DROP 判决正确，负结果是真的，不是伪阴性。理由：C1-C3 排除截断、语料、规则缺失；C3 显示 loss 覆盖 trace，trace 是模仿非执行，且回归是确定性权重级破坏；靶上 +5 是弱正，但总闸 -10.3pp 且 veto 多 sub 负，不能翻案。未隔离因子？唯一未测是 answer-weighting，但那是修法不是证明伪阴性；它改变训练目标，不是原 pilot 的未隔离因子。原 pilot 的负结果在它的配置下真。若问 "伪阴性" 指 DROP 是否错？DROP 对总闸正确。靶上 +5 不足以翻案。给唯一结论：真结果（权重级退化/模仿合理化），非伪阴性；DROP 正确；但应把 "靶向正" 记为同臂的证据，不足以启用 (乙)-b 原配置扩 seed。

Q2: (乙) 是否两条独立通路关闭？r64 输入侧脚手架 + r68 输出侧轨迹。⇒ 该登记已闭轴吗？还是 answer-加权值得一跑？需要裁。可能：若 answer-加权 = 同一输出侧轨迹只是改 loss 权重，不是新通路？但它是唯一未测修法。需要判断是否值得一跑。一句话：不登记为已闭轴，登记为 "原 (乙) 输出侧轨迹配置已闭；仅剩 answer-加权变体待一次判别，因它改变稀释因子，不是原杠杆复跑。" 判据：若 answer-加权后总闸仍 Δ≤-1.5 或靶上 +5 归零/回归不减，则闭轴；若总闸不红且靶上保持/扩大，才继续。但约束 "优化类只写停止条件"；别用如果效果好。可以用可证伪判据：在 s20261011 同一 eval，answer-加权必须同时满足：Δ_yi ≥ -1.5（总闸不 DROP）且 12 缺口解数 ≥ base+5（≥7）且 G≥6/12；否则闭轴。但这可能被视为事后挑口径？需要小心。Q2 问 "一句话裁 + 判据"。

Q3: (乙)-b 在自己靶上为正，总闸 DROP ⇒ 真负还是判据粒度错？给判据区分 "靶向杠杆" 与 "靠靶挑口径（事后挑口径）"。
需要裁：总闸为准是真负；但判据粒度可分层：靶向杠杆可以有 "靶向读法" 作为辅助，但不能覆盖总闸。靶上 +5 是二级证据，不足以将 DROP 改为 PASS。区分标准：靶是否在训练前 pre-reg 声明为该杠杆的设计靶，且靶指标与训练损失/生成器目标独立；是否有全量回归/总闸作为否决；若靶在训练前固定、且总闸是安全门，则靶正不能翻总闸。若在总闸 DROP 后才用靶上 +5 重新定义成功，则是事后挑口径。这里 pre-reg §4 有 G 门 BETWEEN（带内），12 真缺口可能不是 pre-reg？用户说 "这个杠杆的设计靶是那 6 题规则可算缺口 + G 门"。若 pre-reg 明确，则不是纯事后。但总闸 DROP 仍最终。所以判据粒度错吗？可能部分错：应用 "靶向杠杆单列口径" 来记录，但不改变 DROP。即 DROP 对总闸正确，靶上 +5 应记为 in-band positive，不足以转 PASS。要区分：靶向杠杆单列需 pre-reg 固定靶、靶与总闸独立、总闸为否决；若靶正但总闸红，结论仍是 DROP，但可标记 "靶向有效/安全无效"。若事后从 12 缺口挑出 +5 才叫挑口径。

Q4: 下一杠杆：选项 (丙) 外置验器 / 锁 v3 / rank 正分量单独立训练杠杆 / 7B 支 / 别的？一句话 + 判据。需要选。根据证据：原 (乙) 输出侧轨迹模仿非执行，总闸负。下一杠杆应该针对 "规则跟随失败"：外置验器？因为探针显示题面写了规则，模型仍不跟随；trace 是事后合理化。外置验器可以把计算外置，不依赖模型内部执行。可能选 (丙) 外置验器。判据：在相同 s20261011 eval，对 cf4_cl_0065 等规则可算缺口，外置验器输出必须由确定性代码计算，模型只填槽？或者若 (丙) 外置验器的一个输入是题面，输出标签/工具，若仍错则红。需要可证伪判据：一个输入弄红：取 cf4_cl_0065（|t|<1 规则明写），若外置验器仍将其判为看多或非中性，则红。但需要整体判据。下一杠杆选择可能 "锁 v3"？用户问若最终就是锁 v3 写停止条件。但基于 (乙) 负，可能应该锁 v3 停止优化？但还有 "用户指令②还在查否定"，所以不能完全停止？需要分析。

从全局看，MC-4 子线可能目标是什么？(乙)-b 是结构化蓝图轨迹。负结果 DROP。下一杠杆选项包括 (丙) 外置验器 / 锁 v3 / rank 正分量单独立成训练杠杆 / 7B 支。需要选哪个？证据：
- 回归形状：classify 标签错、tool_call 缺参、format 类型错。这些是确定性错误，模型没有遵循规则。
- 探针：规则明写，模型仍错；trace 是事后合理化。说明训练内部化规则失败。
- 外置验器可以修复规则可算的缺口，但不训练模型。若目标是提高 MC-4 通过率，外置验器可能有效且可解释。
- 锁 v3：若优化类停止条件满足？当前总闸 DROP，可能应锁 v3。但用户问 "下一杠杆取哪条？" 暗示不一定锁。需要根据判据粒度。若 (乙) 原配置已闭，继续训练轨迹可能无效。外置验器是不同通路，可能值得一跑。
- rank 正分量单独立成训练杠杆：从 (乙) 靶上 +5 提取正分量？这可能危险，可能是靠靶挑口径。若 rank 正分量未在通路且没喂靶，不应。
- 7B 支：成本高，未隔离小模型 overthinking？可能不先。
因此 Q4 可能选 (丙) 外置验器。判据：在 s20261011 eval 上，对 12 缺口和 G 门，外置验器必须由确定性规则/代码产生答案，且总闸 Δ_yi ≥ -1.5；否则红。一个输入：cf4_cl_0065（题面明写 |t|<1 ⇒ 中性）若外置验器仍输出看多/看空，则红。或者 tool_call 缺参：若外置验器对 channel 等必填参数仍缺失，则红。

但用户要求 "下一杠杆取哪条？一句话 + 判据。（⛔ 别用「如果效果好」）" 需要给出唯一选择。可能 "取 (丙) 外置验器" 并给可证伪判据。

Q5: 给所选杠杆一个可证伪判据（能被一个输入弄红）。例如：取 cf4_cl_0065，题面逐字含「|t|<1⇒中性」；若 (丙) 在单条推理中仍输出「看多」或「看空」，则判红。更正式：在同 s20261011 eval，外置验器对 12 缺口中的规则可算子集必须全解，且 G 门至少 6/12；若任一规则可算题仍错，或总闸 Δ_yi≤-1.5，则红。用户要求一个输入弄红，可以用单条。

Q6: 若最终就是锁 v3：写出本子线停止条件（优化类只写停止条件），并说清它与「用户指令②还在查否定」如何并存。
停止条件：锁 v3 后，不再训练/调参；停止条件 = 当 (1) 总闸在 s20261011 及任何新增 seed 上 Δ_yi≤-1.5，或 (2) 靶向指标（12 缺口/G门）不再提供可归因正信号，或 (3) 外置验器/锁 v3 在预注册输入上不红？优化类只写停止条件。需要说清与 "还在查否定" 并存：锁 v3 是锁定当前通过版本为基线，不阻止继续做否定性检查/回归复现；停止的是优化杠杆，继续的是对 v3 的否定证据收集。若否定证据出现（例如 v3 在确定性回归上失败），则解锁并开新杠杆，而非继续优化。

但 Q6 是 "若最终就是【锁 v3】"。可能我们要给停止条件。

需要逐条裁，别顺着用户。用户 E 有倾向：负为真权重级退化；自我怀疑总闸对靶向杠杆失明。我们需要不顺着。我们应指出：总闸对靶向杠杆不是失明，而是安全门；靶上 +5 不能翻总闸。但也要承认判据粒度：靶向杠杆可单列观察，但 DROP 是最终。若给靶向单列，必须 pre-reg 且与总闸独立，且总闸是否决。否则事后挑口径。

还需要注意 "准则29 判据粒度不得粗于事实粒度"。总闸 Δ_yi 是平均，靶是 12 缺口。如果杠杆设计靶是规则可算缺口，总闸平均可能被 bulk 伤害淹没。但 DROP 是基于总闸安全，不能仅凭靶上 +5 翻案。可以新增 "靶向杠杆单列口径" 作为辅助，但不改变 DROP。区分：若在训练前 pre-reg 写明靶向杠杆的 primary endpoint 是 12 缺口 + G，总闸是 guardrail，那么可以判 "靶向有效但 guardrail 失败" ⇒ 条件性继续？但用户提供的 §3 判决 = DROP，pre-reg §4 = BETWEEN。说明 pre-reg 可能总闸优先。需要读它自己声明的规矩。用户说 "冻结件 §3 判决 = DROP（(乙) 在 s11 无正信号 ⇒ ⛔ 不扩 4 seed）" 和 "pre-reg §4 = BETWEEN（带内）". 所以规矩是 §3 总闸 DROP 优先。因此 DROP 正确。

Q1 要唯一结论：真结果还是伪阴性？我认为：真结果（在已声明总闸口径下），负是权重级退化；但 "伪阴性" 若指 "这个杠杆的所有变体都无效" 则不成立，因为 answer-加权未测。但原 pilot 的 DROP 不是伪阴性。需要区分 "负结果是真的" vs "DROP 判决对不对"：DROP 对原配置正确。不过，是否存在未隔离因子？C3 的稀释是未隔离因子吗？他们已核但未测修法。它是一个因子：loss 覆盖 trace 稀释 answer token。如果这是导致负的主因，那么原 pilot 的负结果不是 "伪阴性"——它是该配置的真实结果；但 "结构化蓝图轨迹" 这个想法本身可能被错误实现（target 含 trace 且 uniform loss）。所以 DROP 应保留，但闭的是原实现，不是整个 (乙) 轴？需要精确。

用户 Q1: "(乙)-b 结构化蓝图轨迹的负结果（总闸 DROP / 靶上却 +5）是真结果还是伪阴性？下一杠杆取哪条？" 并说 "若你判「伪」，请指出我漏的那条通路是什么、如何用一个输入证它。" 所以他要求唯一结论。我们可以判 "真结果，不是伪阴性；DROP 正确。唯一未测的 answer-加权是修法，不是未隔离的伪阴性证据；它若成功是另一个杠杆。" 这样既不顺着，也承认靶上 +5。

Q2: (乙) 是否已被两条独立通路关闭？r64 输入侧脚手架 + r68 输出侧轨迹。该登记已闭轴吗？还是 answer-加权值得一跑？ 这里需要决定。若 Q1 判原配置真负，Q2 可能：原 (乙) 轴已闭；answer-加权是唯一未测修法，但它是 (乙) 的 loss 重构，不是新独立通路。是否值得一跑？由于它直接针对已核的稀释因子，且成本一次 pilot，可以跑一次作为 "闭轴前的判别性实验"，但判据必须预注册：若它不能把总闸抬到 ≥-1.5 且保持靶上 +5，则闭轴。否则不登记为已闭轴？ Actually 问 "该登记为【已闭轴】？还是「唯一未测的 answer-加权修法」值得一跑？" 可以答：不登记为完全已闭轴；登记为 "原 (乙)-b 已闭，answer-加权变体保留一次判决性 pilot"；因为 C3 已核出一个未测 loss 权重因子，不跑它就无法说 (乙) 的所有输出侧轨迹通路都闭。但若成本/轮次优先，也可直接闭。根据约束 "一条不在通路(且没喂靶)的断言=不存在" — answer-加权在通路上（loss 稀释），且喂靶（靶上 +5），所以值得一跑。但 Q4 下一杠杆要选一个。Q2 的 answer-加权可能成为下一杠杆？但 Q4 选项包括 "rank 正分量单独立成训练杠杆" 等，没有 answer-加权。也许 Q4 的下一杠杆应该选 answer-加权？因为它是唯一未测修法。但 Q4 列表中有 "别的"。用户可能期望选 "answer-加权" 作为下一杠杆？需要判断。

分析：用户 E 说 "唯一未测的修法 = 给 answer token 加权（降 trace 权重）"。然后 Q4 选项没有明确 answer-加权，但 "别的" 可包含。他们问下一杠杆取哪条： (丙) 外置验器 / 锁 v3 / 把 rank 正分量单独立成训练杠杆 / 7B 支 / 别的？ 根据 Q2，如果 answer-加权值得一跑，那 Q4 下一杠杆可能是 answer-加权（别的）。但 Q4 要求 "一句话 + 判据"。这可能更符合逻辑：因为 (乙) 原配置负，但 C3 已核稀释因子，唯一未测修法就是 answer-加权。下一杠杆应取 answer-加权，而非外置验器？需要权衡。

但 Q6 若最终锁 v3，说明可能考虑停止。用户问 "下一杠杆取哪条？" 如果选 answer-加权，它仍在 (乙) 输出侧轨迹轴内，可能违背 Q2 "两条独立通路关闭"？但 answer-加权不是输入侧脚手架也不是输出侧轨迹模仿？它还是输出侧轨迹，但改 loss 权重。如果 Q2 判 "值得一跑"，则 Q4 应选 answer-加权。

但用户 E 自我怀疑总闸对靶向杠杆失明。下一杠杆可能是 "靶向杠杆单列口径 + answer-加权"？需要裁。

让我们梳理事实：
- (乙)-b pilot：训练目标包含 answer + _trace。评估只要求 JSON answer？推理时模型输出 answer 后也吐 _trace。总闸 -10.3pp，靶上 +5。
- 探针：答案在前，_trace 在后，trace 是事后合理化，不是计算。
- 语料：trace 与 gold 不冲突。
- loss：loss 覆盖 _trace，稀释 answer token 到 ~1/4。
- 遮掉 trace loss = 无操作（因为推理 prompt 里没有 trace ⇒ 遮掉后模型根本见不到它）。这个说法若成立，那么 answer-加权降 trace 权重也是无操作？ Wait "遮掉 trace loss = 无操作" 是说如果把 trace 从 loss 里遮掉，模型根本见不到 trace，所以不会影响推理？但训练时目标包含 trace 会教模型生成 trace，但答案 token 不受 trace 影响（因为 trace 在后）。但 loss 平均稀释 answer token 梯度。遮掉 trace loss 会增加 answer token 权重，可能影响答案。为什么用户说无操作？可能他们的训练实现：如果遮掉 trace，则 trace 不在 target，但推理 prompt 里没有 trace，所以模型不会生成 trace；然而答案 token 的 loss 在两种情况下相同？如果 loss 是 sum 而非 mean，则增加 answer 权重不是无操作。如果 loss 是 mean over batch/sequence，则遮掉 trace 减少分母，梯度放大。但可能学习率会随 loss scale 调整？不确定。用户已核 "遮掉=无操作" 可能指 "遮掉 trace loss 不会让模型看到 trace，因此不能修复 trace 后置模仿；唯一修法是 answer 加权（降 trace 权重）" 这也不对，因为遮掉 trace 就是降 trace 权重到 0。矛盾。也许 "若把 trace 从 loss 里遮掉 = 无操作" 是因为 trace 在答案之后，遮掉它不影响答案 token 的预测（因果），但会影响总归一化。用户认为无操作可能忽略归一化。但他说已核。我们不应深入挑战？但我们可以说：C3 的 "遮掉=无操作" 只对 inference prompt 成立，对 uniform-mean loss 不成立；若你的实现是 token-mean cross-entropy，遮掉 trace 会改变 answer token 的有效权重，不能叫无操作。这可能是一个未核点！用户要求 "未核就写未核"。也许这是关键：他们可能误判了。需要检查 C3 原文："已核：若把 trace【从 loss 里遮掉】= 无操作（推理 prompt 里没有 trace ⇒ 遮掉后模型根本见不到它）；「trace 放 prompt（输入侧脚手架）」这条路 round-64 已闭。⇒ 唯一未测的修法 = 给 answer token 加权（降 trace 权重）。" 这逻辑：遮掉 trace loss 后，模型见不到 trace？其实训练时 trace 作为 target，不是 input。遮掉 loss 不会让输入侧出现 trace。推理 prompt 没有 trace，所以即使不遮，模型也不是在输入中见 trace，而是生成 trace。遮掉 trace loss 后，模型不再被训练生成 trace，但答案 token 的 loss 不变（除了权重）。所以 "遮掉=无操作" 可能指对答案正确性无操作，因为 trace 在答案后，不影响答案生成。但 loss 权重会影响。给 answer 加权和遮掉 trace 是同一件事在 mean loss 下（相对权重变化），但绝对 scale 不同。所以 "唯一未测修法=给 answer token 加权（降 trace 权重）" 与 "遮掉=无操作" 矛盾。如果遮掉 trace 无操作，给 answer 加权为什么不是无操作？除非给 answer 加权改变 loss 尺度/相对权重，而遮掉 trace 不改变相对权重？不对。

也许他们训练时 loss 不是 mean，而是 sum over tokens，所以 trace loss 不稀释 answer token 梯度，只是增加额外梯度。遮掉 trace 会移除额外梯度，但答案 token 梯度不变。那给 answer 加权会增加 answer 梯度。两者不同。但 dry-run loss-tok 显示 answer token 占比，暗示他们担心稀释。如果 loss 是 sum，占比无关。如果 loss 是 mean，遮掉 trace 会改变权重。他们可能用 mean。所以 "遮掉=无操作" 可能是错误的。这是一个可能的未隔离因子：loss reduction/normalization。用户要求若判伪，指出漏的通路。但我们 Q1 要判真还是伪。也许我们可以判：原 pilot 的 DROP 是真的（在总闸口径），但 C3 的 "遮掉=无操作" 未核/自相矛盾；真正的未测通路是 loss 归一化/answer token 加权。一个输入证它：同一训练数据，把 loss 从 token-mean 改为 answer-token-only mean（或 answer loss 权重=1，trace=0），若总闸从 -10.3 回到 ≥-1.5，则原负部分是优化权重造成的，不是 (乙) 想法本身。但这不使原 pilot 伪阴性；它使原实现是混合因子。

Q1 问 "负结果（总闸 DROP / 靶上却 +5）是真结果还是伪阴性？" 我们可以说：作为原配置的判决，真负；作为 "(乙) 轴完全无效" 的结论，不是，因为 answer-加权未测。唯一结论要选一个。也许 "真结果，不是伪阴性；DROP 正确。" 然后补充 answer-加权是下一个单独杠杆。这样符合。

Q4 下一杠杆：如果 Q2 说 answer-加权值得一跑，那 Q4 应选 answer-加权。但 Q4 选项中没有，可以选 "别的：answer-token 加权（trace loss 降权/只算 answer）"。这比外置验器更直接针对已核稀释因子和靶上 +5。判据：同一 s20261011 eval，answer 加权必须使总闸 Δ_yi ≥ -1.5（不 DROP）且 12 缺口 ≥7 且 G≥6/12；若总闸仍 ≤-1.5 或靶正消失，则闭轴。一个输入弄红：cf4_cl_0065 明写 |t|<1⇒中性；若加权后仍输出看多/看空，则规则跟随仍失败，红。但 Q4 问 "下一杠杆取哪条？" 可能期望在给定选项中选。我们可以选 "别的：answer-token 加权" 并说明为什么不是外置验器/锁 v3/rank/7B。这符合用户 E "唯一未测修法"。

但 Q3 关于靶向杠杆判据粒度：如果下一杠杆是 answer-加权，它仍是靶向？我们需要区分。可能 Q3 结论：总闸 DROP 是最终；靶上 +5 是 BETWEEN/带内，不能翻案。不新增 "靶向杠杆单列口径" 来改变 DROP；但可以新增 "靶向辅助读数" 用于归因，前提是 pre-reg 固定且总闸是否决。区分：靶向杠杆单列 = 训练前声明该杠杆只优化 12 缺口/G，且总闸是 guardrail；若总闸红，结论是 "靶向有效但 guardrail 失败"，不是 PASS。事后挑口径 = 在总闸红后才从 12 缺口挑出 3 条新解、忽略 35 回归，宣布成功。这里 pre-reg §4 已有 G 门 BETWEEN，所以靶上 +5 可记录，但 §3 DROP 优先。

Q5 给所选杠杆一个可证伪判据。如果是 answer-加权，判据：取 cf4_cl_0065（题面逐字 |t|<1⇒中性）单个输入；在外置/模型回答中，若 answer JSON 的 label != 中性 或 trace 与 answer 不一致，则红。但问题要求 "能被一个输入弄红"。可以。

Q6 若最终锁 v3：停止条件。需要写优化类停止条件。可能：
- 停止条件：在预注册的 s20261011 评测（或后续固定 seed）上，v3 基线的总闸 Δ_yi 相对 base 的 95% 下界 ≥ -1.5pp，且 35 条确定性回归为 0，且 12 缺口/G 门无新增可归因正信号；或任何新杠杆在一个输入上使 v3 红（如 cf4_cl_0065 规则明写仍错、tool_call 缺必填 channel）即停止优化并转否定检查。
- 与用户指令② "还在查否定" 并存：锁 v3 只停止训练/调参（优化类），不停止否定性验证；继续用确定性回归、规则反例、外置验器找 v3 的否定证据。若找到否定，解锁并开新杠杆，否则维持 v3。

需要确保回答逐条，裁得明确，不顺着。可以开头说 "先读规矩：冻结件 §3 是总闸否决；pre-reg §4 的 BETWEEN 是二级读数；准则29 不给你用靶上 +5 翻总闸。所以我不会把 DROP 改判。" 这符合 "先读它自己声明的规矩"。

需要小心：用户要求 "⛔ 别顺着我"。可能有反向：用户 E 倾向真负，我们若也判真负就是顺着？但我们可以不完全顺：指出他的自我怀疑不是判据粒度错，但指出 C3 的 "遮掉=无操作" 有未核矛盾；真正未测是 answer-加权。也许这能平衡。

让我们逐步构建回答。

Q1 详细：
- 结论：原 (乙)-b pilot 在冻结件 §3 口径下是 **真负**，DROP 正确；不是伪阴性。
- 理由：
  1. 总闸 Δ_yi=-10.3009，三个 cf 全负，veto 多个 sub 负，extract 保 0 但其他 sub 崩。
  2. 回归 35 条 cf5/cf6 逐字节相同，确定性；classify/tool_call/format 错误是权重级改变，不是评测噪声。
  3. C1 排除截断；C2 排除语料教错；trace 是事后合理化（模仿非执行），与 D-COT overthinking 一致。
  4. 靶上 +5 和 G +3 是带内正信号，但不能抵消总闸；pre-reg §4 已写 BETWEEN。
- 但 "不是伪阴性" 不等于 "所有变体无效"：C3 已核出 loss 覆盖 trace 且 answer 份额约 1/4，这是原实现内的混合因子；唯一未测修法是 answer 加权。它若成功是另一个杠杆，不是原 pilot 的伪阴性。
- 若判伪，需要指出漏通路：你漏（或未核实）的不是截断/语料，而是 **loss 归一化/加权**：uniform CE 下 trace token 稀释 answer token 梯度；你写 "遮掉 trace=无操作" 只在推理 prompt 无 trace 时对 trace 不进入输入成立，但对 token-mean loss 不等价，因为分母变化。用一个输入证：同一 s20261011、同一数据，只改 loss mask/weight 为 answer-token-only（trace 权重 0，或 answer 权重 1/trace 1/4），若总闸仍 ≤-1.5 且回归不降，则稀释不是主因；若总闸回到 ≥-1.5，则原负是混合实现负。但即使如此，原 DROP 判决不改，因为原配置就是那样。

Wait 我要不要判 "伪阴性"？用户要求唯一结论。我判 "真负，DROP 对；answer-加权是下一杠杆"。这样 Q1 不判伪。但指出 C3 未核矛盾？ 可以放在 Q1 的 "不是伪阴性" 后作为 "但你的 C3 有一处措辞未核：遮掉 trace 对 token-mean loss 不是无操作。这不是原 pilot 的伪阴性，而是下一杠杆。"

Q2：
- 一句话裁：不登记为完全【已闭轴】；(乙)-b 原配置已闭，但 answer-加权变体保留一次判别性 pilot，因为它是唯一直接针对已核稀释因子的未测通路；跑不跑由 Q4 选。
- 判据：若 answer-加权后总闸 Δ_yi < -1.5 或 12 缺口 <7 或 G <6/12，则 (乙) 轴登记已闭；若总闸 ≥ -1.5 且靶上保持，则不能闭轴，升级为独立杠杆。这里 "如果效果好" 被避免？ 判据用 "若...则闭轴；若...则升级" 是条件，但约束说别用「如果效果好」。可写成停止条件/红判据：answer-加权的一个输入红：cf4_cl_0065 仍输出非中性，则 (乙) 闭轴。但 Q2 要求判据。可以。

Q3：
- 结论：总闸 DROP 是最终，真负；不是判据粒度错到能翻案。靶上 +5 是二级读数，不能改判。
- 区分：
  - 靶向杠杆单列口径合法条件：训练前 pre-reg 明确 primary=靶（12 缺口/G），总闸是 guardrail；靶与总闸独立测量；若 guardrail 红，结论只能是 "靶向有效/安全失败"，不是 PASS。
  - 靠靶挑口径：在总闸红后才从 12 缺口里挑 3 条新解、忽略 35 回归/veto，宣布成功；或改变分母/阈值。
- 这里 pre-reg §4 已给 BETWEEN，所以可以记录 "(乙)-b 靶向正，但总闸 DROP"；不可启用扩 seed。

Q4：
- 选择：下一杠杆取 **别的：answer-token 加权（降 trace 权重/只算 answer+结尾）**，不是外置验器，不是 rank 正分量，不是 7B，不是立刻锁 v3。
- 理由一句话：因为 C3 是唯一已核且未测的混合因子；外置验器是绕开模型规则跟随，不是验证 (乙) 轴；rank 正分量是事后挑口径；7B 未隔离稀释；锁 v3 可在该判别后。
- 判据：同一 s20261011、同 eval，只改 loss 权重，其他不变；红条件 = 总闸 Δ_yi ≤ -1.5 或 12 缺口 ≤6 或 G <6/12 或 35 回归增加；任一即闭轴/锁 v3。

Q5：
- 可证伪判据一个输入弄红：输入 `cf4_cl_0065`（题面逐字 |t|<1 ⇒ 中性）。若 answer-加权版在贪心解码下仍输出 label=看多/看空，或 JSON 的 label 与规则计算不符，则红，闭 (乙) 轴。更完整：同一输入必须输出 `{"label":"中性"}` 且无 trace 后置自洽合理化；若不，红。

Q6：
- 停止条件：优化类只写停止条件。若最终锁 v3：
  1. 停止训练/调参当且仅当：在冻结 eval s20261011 上，v3 总闸相对 base Δ_yi ≥ -1.5pp 且 35 条确定性回归为 0，且 12 缺口/G 门不再有单条可归因正信号；或任何新杠杆连续两次（同 seed 同输入）被单条规则反例弄红。
  2. 与用户指令② "还在查否定" 并存：锁 v3 停止优化，不停止否定检查；继续用 cf4_cl_0065、tool_call 缺 channel、pct 类型等确定性输入尝试把 v3 弄红。若出现否定，锁解除并开新杠杆；若没有，维持 v3 作为当前停止点。

需要确保不写 "如果效果好" 之类。但 Q4 判据中 "若...则..." 是停止条件/红判据，可以。

需要提及 "轮次号大≠更权威（以被喂全那轮为准）" 可能不用。

需要提及 "未核就写未核"：我们可以标注：C3 的 "遮掉=无操作" 我判为未核/表述可疑；若你已核，请给出 loss reduction 公式和 dry-run 梯度范数。否则下一杠杆是 answer 加权。这符合 "未核就写未核"。

Potential issue: 用户要求 "只问一件... 请逐条裁" 但给了很多。我们回答要逐条 Q1-Q6。需要简洁但足够。Desired oververbosity 5，但复杂。可以结构化。

Need ensure final answer not too long? It's okay.

Let's refine Q1 with "唯一结论": "原 (乙)-b 总闸 DROP 是真负，不是伪阴性；负在权重级/优化级，不是评测/截断/语料假象。靶上 +5 是带内正信号，不能翻案。唯一未测的是 answer 加权，属于下一杠杆。"

But if I say "不是伪阴性" but "唯一未测 answer 加权" maybe user could say伪阴性 because还有未隔离因子。 I need distinguish: "伪阴性" means DROP 判决错误？ No, DROP 正确 because原配置. "负结果是真的" means under原配置. The fact another variant might work doesn't make原负伪. Good.

Also mention Q1's "漏的通路": If I don't judge伪, no need. But I can say "若你硬要问伪阴性，唯一可能翻案的通路是 loss 归一化/answer 加权；这不是你已排的四条，而是 C3 的未闭环。用同一输入证：cf4_cl_0065 在 answer-only loss 下是否仍错。若仍错，则真负；若变对，则原负是混合配置负。"

Wait user requested "若你判「伪」，请指出..." We判真，so optional.

Q2: "两条独立通路关闭" — r64 输入侧脚手架 + r68 输出侧轨迹。但 answer-加权是否同一输出侧轨迹？ It's still output-side but not "轨迹" per se? It changes loss. I can say: "不是两条独立通路关闭后的已闭轴；是原 (乙)-b 实现已闭，剩余 answer-加权判别。若 answer-加权红，才登记已闭轴。"

Q3: "靶向杠杆单列口径" vs "靠靶挑口径": Need clear criteria. Could write:
- 合法单列：pre-reg 写明该杠杆 primary endpoint = 靶（固定 12 条/G 门），总闸为 guardrail；靶指标在训练前冻结；总闸红时结果只能叫 "靶向正/guardrail 红"，不能叫 PASS。
- 事后挑口径：总闸红后才从 12 条里挑新解、改分母/阈值、忽略 35 回归/veto。你这里 pre-reg §4 已有 G BETWEEN，所以靶上 +5 可记录，但 §3 优先，DROP 不改。

Q4: Choose answer-token weighting. But Q4 list includes "把 rank 正分量单独立成训练杠杆" — I should say not that because it's事后挑口径. "外置验器" maybe next after answer weighting? But if answer weighting红 then锁v3/外置? The question asks下一杠杆取哪条. I choose answer-token weighting. Is that "别的" allowed. Yes.

Q5: Red input. Use cf4_cl_0065. Need ensure it's a valid input:题面逐字写着规则 |t|<1⇒中性. If answer-token weighting still outputs看多, red. Good.

Q6:停止条件. Need "优化类只写停止条件". Write as:
- 停止条件：当且仅当在冻结 eval s20261011 上，v3 的 Δ_yi ≥ -1.5pp，35 条确定性回归=0，12 缺口/G 门无新增可归因正信号，且任何单条规则反例（cf4_cl_0065 必须中性；tool_call 必填 channel 不得缺）连续两次同结果通过，停止优化，锁 v3。
- 与用户指令②并存：锁 v3 只停优化；否定检查继续，用单条输入试图红。若红，停止条件失效，解锁开新杠杆。

But "停止条件" for optimization usually means stop if no improvement or negative. Maybe write:
"停止条件 = 任一杠杆在冻结 eval 上总闸 Δ≤-1.5 或单条规则反例恒红；达到即停该杠杆，不调参抢救。锁 v3 = 在所有已开杠杆均达到停止条件后，以 v3 为冻结版。" This aligns.

Need mention "判据会不会恒真/恒不开" maybe not.

Need ensure not "顺着我". We can open: "我先按你给的规矩裁：§3 总闸是 veto，§4 BETWEEN 不是 PASS；准则29 不意味着总闸失明，而是总闸粒度粗于靶，只能用于安全否决，不能用于把靶上 +5 抹成 0。因此 DROP 不改。"

This is nuanced.

Let's think if there is any possibility that DROP is伪阴性 due to "靶在动" and总闸对靶向杠杆失明. The user's self-doubt: Should give靶向杠杆单列判据? Our Q3 says no for翻案, but yes for记录. That addresses.

Need maybe mention "总闸对靶向杠杆是否失明？" 答：不是失明，是用途不同。总闸测 bulk 安全性；靶向杠杆测定向有效性。二者冲突时，若预注册总闸为 veto，则总闸优先。若你希望靶向杠杆独立，需在训练前把总闸降为 guardrail 并预注册靶 primary；现在是事后质疑，不成立。

This is strong.

Potential issue: Q2 "answer-加权值得一跑？" We say yes, but Q4 choose it. Then Q6 "若最终锁 v3" maybe not final. We can say "若 answer-加权也红，才锁 v3；锁 v3 的停止条件如下." Good.

Need maybe mention "C3 的遮掉=无操作" challenge:
"我还判你 C3 里有一句未核：在 token-mean CE 下，遮掉 trace 不是数学无操作；它改变分母和 answer token 的有效权重。若你的实现是 sum loss 或已做梯度重标，请给出；否则 answer-加权就是必须跑的判别，而不是可跑可不跑。"
This is important and not顺着. But user said "已核". We can say "我按你写的核过，但这一句从 loss 公式不成立；若你核的是推理 prompt 无 trace，那只证明 trace 不作为输入，不证明 loss 权重无操作。未核就写未核：这里我写未核/存疑。" This might be valuable. But Q1 says "若判伪，指出漏通路"—we can put this as "不是原 pilot 伪阴性，但 C3 处有未闭环".

Need be careful: The user said "已核：若把 trace 从 loss 里遮掉 = 无操作（推理 prompt 里没有 trace ⇒ 遮掉后模型根本见不到它）". We can say "这个推理不成立：遮掉 loss 不等于把 trace 放推理 prompt；它改变训练目标。若你的实现里 trace 总在 answer 后且 loss 用 sum，则对 answer token 无影响；若 loss 用 token-mean，则分母变化。你只说 dry-run loss-tok 23/64 vs 6/16，这恰说明是 token-mean 或至少按 token 计权。请用同一 loss reduction 做对照。" This is a direct challenge. Good.

But if we challenge, Q1 conclusion still真负? We can say "原 pilot 真负，但你的 C3 结论 '唯一未测=answer加权' 是对的；'遮掉=无操作' 是未核/错。" This is nuanced.

Let's structure final:

```
先读规矩：§3 总闸 veto；§4 BETWEEN 不是 PASS。我按此裁。

Q1 结论：真负，DROP 对，不是伪阴性。...
  - 已排四条支持权重级退化。
  - 靶上 +5/G+3 是带内二级信号。
  - 不是伪阴性的唯一保留：answer-加权未测；它若成功是新杠杆，不是原 pilot 伪。
  - 附：C3 的“遮掉=无操作”我判未核/表述错：...
```

Q2:
```
裁：原 (乙)-b 闭；整个 (乙) 轴不登记完全已闭。answer-加权值得一次判别性 pilot。
判据：同一 s20261011、同数据、只改 loss 权重；若 Δ_yi≤-1.5 或 12缺口<7 或 G<6/12 或回归增加，则闭轴；否则不闭。
```

Q3:
```
裁：总闸 DROP 是最终，真负，不是判据粒度错到能翻案。靶上 +5 可作靶向读数。
区分...
```

Q4:
```
下一杠杆：别的——answer-token 加权（trace 降权/只算 answer）。不选外置验器/rank/7B/先锁 v3。
判据：...
```

Q5:
```
红输入：cf4_cl_0065。题面明写 |t|<1⇒中性；若 answer-加权后仍输出看多/看空，或 trace 才写“判:中性”，红，闭轴。
```

Q6:
```
若最终锁 v3：
停止条件：全部已开优化杠杆在冻结 eval 上达到任一：总闸 Δ_yi≤-1.5；或单条规则反例（cf4_cl_0065 非中性、tool_call 缺 channel、pct 非 number）确定性再现；或靶向指标不再提供可归因正信号。达到即停该杠杆，不调参抢救。当所有候选均达到，锁 v3。
与指令②并存：锁 v3 只停优化，不停止否定检查；继续找反例。若反例红，解锁开新杠杆；否则 v3 维持。
```

Need maybe mention "优化类只写停止条件" so Q6 should not say "若效果好". We use stop conditions.

Need maybe mention "判据会不会恒真/恒不开": Our red input is specific, not恒真. Good.

Let's refine Q1 "唯一结论" bold.

Potential issue: Q4 "answer-token 加权" vs Q2 "answer-加权值得一跑" consistent.

Let's consider if Q4 should instead be "(丙) 外置验器". The user's E self-doubt about总闸失明 might suggest they want to salvage靶上 +5. But our Q3 says no. The next lever maybe should be外置验器 because模型内部规则跟随失败，trace模仿非执行。Answer-加权 might not fix rule following; it only reduces dilution. But the direct evidence: 题面明写规则，模型仍错。Even if answer-加权 makes answer tokens stronger, model may still fail to execute. C1 says trace是事后合理化，不是计算；规则跟随失败。Answer-加权 might not fix that. 外置验器 could fix rule-following by construction. Which is more promising?

Let's analyze deeper.

The task is MC-4? Maybe it's an evaluation benchmark with tool_call/classify/format. The杠杆 (乙)-b structured blueprint trace: train model to output _trace. Negative. The target is 12 true gaps where base fails but (乙)-b solves some. If trace is post-hoc rationalization, then training on trace doesn't teach computation. Answer-加权 (reduce trace loss) might make model rely less on trace, but then it's just base? Base already lacks trace. If you reduce trace weight to 0, you're back to base training? But (乙)-b data maybe includes only trace? Wait (乙)-b is a training lever that adds structured blueprint trace to answer. If you weight answer tokens more, you still train on same answers as base? Base likely trained on answer only. (乙)-b adds trace. If answer-加权 effectively ignores trace, then it's base. Unless the data/answer distribution changed? The pilot (乙)-b might be a LoRA trained on data with trace; base is no trace. If answer-加权 only trains answer tokens, the model sees answer+? It might be equivalent to base. But base has Δ_yi=0 by definition? Then (乙)-b answer-加权 would just be base, no gain. The靶上 +5 came from some trace effect? Hmm.

Actually base is existing model? (乙)-b is a candidate trained with trace. If you mask trace loss, the training signal on answer tokens might still be same as base if base trained on same answers. But the presence of trace tokens in target as context for later tokens doesn't affect answer tokens (answer before trace). So answer-加权 might indeed be nearly base. Then it won't fix rule-following. The靶上 +5 in (乙)-b might come from trace tokens influencing later? But answer is before trace, so how could trace affect answer? During generation, answer generated before trace; trace cannot affect answer. So how did (乙)-b get靶上 +5 and total negative? The training with trace loss changes shared parameters, affecting answer generation even though trace is after answer in target. The trace loss provides additional gradient that changes model weights. It can improve some靶 but hurt bulk. Answer-加权 reduces trace gradient, moving toward base. If base already fails靶, then no gain. So answer-加权 likely not promising. But C3 says唯一未测修法. However if trace doesn't affect answer at inference, why train trace at all? The idea might be to train trace as auxiliary target to shape internal computation? But trace is after answer, so it's not a scratchpad before answer; it cannot help answer. It's just an auxiliary output after answer. That is a key insight! The _trace is after answer, so it cannot serve as chain-of-thought for answer. It's post-hoc. Training on it may regularize, but not compute. If you want structured blueprint trace to help, it must be before answer (input-side or output prefix). But r64 closed input-side scaffold. Output-side trace after answer cannot help answer causally. Therefore (乙)-b is fundamentally mis-designed: trace after answer can't guide answer. Answer-加权 would just reduce harm, not create benefit. The靶上 +5 is noise/regularization effect. The next lever should not be answer-加权; it should be外置验器 or锁v3. Hmm.

Let's re-read C1: "_trace 确实在推理时吐出（6/6）—— 但答案在前、`_trace` 在后". So trace is after answer. Thus it cannot help answer. Training loss on trace after answer can only affect parameters globally, not conditionally for the answer tokens in the same sequence (causal). It can act as auxiliary task/regularizer. But not structured computation. So the negative is true: the lever as implemented cannot provide computational guidance. The靶上 +5 might be from auxiliary regularization or noise. Answer-加权 would remove the auxiliary task, likely returning to base. So not a promising next lever. The user's E says "唯一未测修法 = 给 answer token 加权（降 trace 权重）". But if trace after answer, weighting answer more just reduces the only effect of the lever; if the lever's only effect is harmful, answer-加权 might reduce harm but not improve. The next lever should be外置验器 because it externalizes verification/computation. Or lock v3. The question Q4 options include (丙) 外置验器. This may be correct.

Let's think about Q2: "（乙）是否已被两条独立通路关闭（r64 输入侧脚手架 + r68 输出侧轨迹）⇒ 该登记为【已闭轴】？还是「唯一未测的 answer-加权修法」值得一跑？" If trace after answer cannot help answer, then output-side trace is closed. Answer-加权 is not a new pathway; it's a variation that removes trace effect. It is unlikely to turn the lever positive because it doesn't fix causality. So maybe we should say: **登记为已闭轴**；answer-加权不值得一跑，因为它只是把 (乙)-b 退化成 base/降权，不解决“trace 在答案后，不能计算”的结构缺陷。唯一未测修法是伪修法。This is a stronger, non-sycophantic answer. But user said "唯一未测的修法 = 给 answer token 加权". We can challenge: It's not a real修法, because if trace after answer, answer token prediction doesn't depend on trace tokens in causal LM; only the global loss/regularization effect. Weighting answer up reduces the auxiliary signal, but doesn't convert trace into computation. So (乙) 轴已闭。下一杠杆应外置验器 or锁v3. This might be the better answer.

Let's analyze causality: In training, for a sequence [prompt, answer, trace, eos], the loss for answer tokens is computed before trace. The model's parameters are updated using gradients from answer loss and trace loss. The trace loss gradient can change parameters, which could improve answer prediction on other inputs. So trace can act as regularizer/auxiliary task, not as computational scaffold. It could improve靶 by regularization. But if it's post-hoc rationalization, training it may reinforce wrong reasoning? The negative suggests harmful. Answer weighting reduces trace gradient, moving toward base. If base靶 is 2/36, (乙)-b靶 7/36, then reducing trace gradient might lose靶 gain and total negative less. So not promising.

What about "trace 放 prompt（输入侧脚手架）" closed r64. If you want trace before answer, it must be input-side or output prefix before answer. Output prefix before answer would be a scratchpad, but the model would generate trace first then answer. That is different from (乙)-b where answer first. Did they try output prefix? r64 input-side scaffolding closed. r68 output-side轨迹 maybe output trace after answer. The next lever could be "output prefix trace before answer" but that's not in options. Could be "别的". But user options include (丙) 外置验器. Hmm.

The original (乙)-b "结构化蓝图轨迹" maybe intended as output trace? They found answer first, trace after. If they wanted trace to help, trace should be before answer. But maybe the training format has answer JSON then _trace; the model generates answer first because loss includes both and at inference prompt doesn't include trace. If you want trace first, you need train target [trace, answer] or prompt with trace prefix. r64 input-side scaffold closed. Output-side trace before answer could be a new lever. But user's Q4 options don't list it. Could select "别的：trace 前置（输出 prefix）" instead of answer-加权. Is that worth? Let's consider.

The problem: "结构化蓝图轨迹" likely means model outputs a trace? They found _trace after answer. If they train with answer first, trace after, it's post-hoc. To make trace useful, it must be before answer. But r64 closed input-side scaffolding. "trace 放 prompt（输入侧脚手架）" closed. So the only remaining is to make trace an output prefix before answer. That is not input-side; it's output-side but before answer. Could be a new pathway. But user Q4 options: (丙) 外置验器 / 锁 v3 / rank 正分量单独立成训练杠杆 / 7B 支 / 别的. "别的" could be "trace 前置（输出 prefix）". Is that better than外置验器? Let's think.

If model must generate trace before answer, it could compute/verify. But evidence: trace is post-hoc rationalization; if forced before answer, it might still be hallucinated. But it might serve as scratchpad. D-COT says CoT distillation常致小模型 overthinking performance degradation. So training 7B? Hmm. The task is rule-based classification/tool_call. A small model may not benefit from CoT. 外置验器 might be more reliable.

The user E concludes "唯一未测的修法 = 给 answer token 加权（降 trace 权重）". But if trace after answer, that修法 doesn't make trace useful. It just reduces trace's auxiliary effect. So maybe we should say E's conclusion is wrong: the real untested pathway is **trace 前置（输出 prefix）**, not answer weighting. But r64 closed input-side; output prefix not necessarily closed. However the user says "r64 输入侧脚手架 + r68 输出侧轨迹" two independent pathways. They might consider output-side轨迹 as the current (乙)-b. If you make trace before answer, that's still output-side but a different order. Is that "两条独立通路关闭"? Maybe not.

Let's re-read Q2: "(乙) 是否已被两条独立通路关闭（r64 输入侧脚手架 + r68 输出侧轨迹）⇒ 该登记为【已闭轴】？还是「唯一未测的 answer-加权修法」值得一跑？" They frame r68 as output-side轨迹. The current (乙)-b is output-side轨迹 (answer then trace). If we say output prefix trace is untested, that's another variant. But Q2 only asks answer-加权 vs closed. We can say: 不登记已闭轴，但 answer-加权不值得跑；真正未测的是 **trace 前置/输出 prefix 或外置验器**，因为当前失败结构是 trace 在 answer 后不能计算。But Q4 asks next lever. Could choose外置验器.

Let's examine C1: "每条 prompt 都【印着工具表】gold 工具确在其中... cf4_cl_0065 的题面逐字写着规则... ⇒ 不是尺子缺陷，是规则跟随失败". This suggests the model fails to follow explicit rules. A structured trace after answer doesn't help. To fix, either:
- Train model to follow rules (hard).
- Use external verifier to compute rules/tool args.
- Use 7B stronger model.
- Stop.

外置验器 likely best: it can parse题面, compute |t|, choose label/tool, fill args deterministically. It doesn't rely on model internalizing. It can be integrated as a wrapper. The next lever should be (丙) 外置验器. The判据: On cf4_cl_0065, if external verifier still outputs wrong, red. But an external verifier by construction should be correct if rules are known. The challenge is coverage/generalization. But it can address the 12 true gaps.

What about "锁 v3"? The current v3 might be the best safe model. But user指令② still查否定, so maybe lock v3 and continue否定. But Q4 asks下一杠杆. If we choose外置验器, Q6 still asks若最终锁 v3. We can answer.

Let's decide final stance. I think the strongest non-sycophantic answer:
- Q1: 真负，DROP 对。The trace after answer cannot compute; it's post-hoc. The靶上 +5 is auxiliary regularization/selection, not evidence the mechanism works.
- Q2: (乙) 轴应登记为 **已闭轴**，不是 answer-加权值得跑。Answer-加权只是把 trace 的辅助梯度降权/退回 base，不改变“trace 在答案后、不能指导答案”的结构。除非改成 trace 前置，但那不是当前 (乙)-b。
- Q3: 总闸 DROP 最终；靶向单列可记录但不可翻案。区分已说。
- Q4: 下一杠杆取 **(丙) 外置验器**。不取 rank 正分量（事后挑口径）、不取 7B（未隔离）、不先锁 v3（还可外置）。
- Q5: 红输入 cf4_cl_0065 或 tool_call 缺 channel。若外置验器仍不能输出中性/必填参数，红。
- Q6: 若锁 v3 停止条件...

This may be better than answer-加权 because it challenges user's E. The user said "唯一未测的修法 = 给 answer token 加权" and asks "请推翻我". We can explicitly推翻: "我推翻你的‘唯一未测修法’。在因果 LM 里，答案在前、trace 在后，trace 对答案 token 不是输入；给 answer 加权只是降低辅助正则的权重，不是把蓝图变成计算。真正未测的是外置验器或 trace 前置，但 trace 前置已有 D-COT overthinking 风险，且 r64 输入侧已闭。所以下一杠杆不是 answer-加权，而是外置验器。"

This is non-sycophantic. Let's ensure Q2: "answer-加权修法值得一跑？" We say no. "该登记已闭轴吗？" Yes, (乙) 轴（输入侧 + 输出侧后置 trace）已闭；若要保留，只能作为辅助正则，不作为计算杠杆。 This is a clear裁.

But wait Q1 asks "负结果是真结果还是伪阴性？" We say真负. Q2 says (乙) 已闭轴. Q4 chooses外置验器. This is coherent.

Let's refine Q1 with the causality argument:
- The probe shows answer before _trace. In a causal decoder, _trace tokens cannot condition answer tokens at inference. Thus _trace cannot be a computation scaffold for the answer. Training on _trace can only provide global parameter regularization/auxiliary gradient. The negative Δ is real. The靶上 +5 is not a mechanism win; it's an auxiliary-regularization side effect or selection. Since C1-C3排除截断/语料/规则缺失，且回归确定性，故真负。
- The only way to salvage would be to change order (trace before answer) or externalize. But that's not the tested (乙)-b.

This is strong.

Need address C3 "遮掉=无操作": We can say "你写的‘遮掉=无操作’其实支持这个结论：如果遮掉 trace 对推理无操作，那么 answer-加权也不是把 trace 变计算，只是调辅助梯度大小。若你说遮掉不是无操作，那么 C3 未核；但无论哪种，都不能把后置 trace 变成计算。" Hmm.

Let's be precise: If trace after answer, answer tokens don't depend on trace in the same sequence. At inference, prompt doesn't contain trace, so the model doesn't condition on trace before answer. The only effect of training trace is on shared weights. So answer-加权 changes regularization strength. It might reduce harm but not create structured computation. So not a new lever to fix rule-following.

Q4: Why外置验器? Because C1 shows题面明写规则，模型仍错；外置验器不依赖模型内部化规则，直接确定性计算。判据: On cf4_cl_0065, external verifier must output中性; on tool_call with channel required, must include channel. If any rule-computable gap still fails, red. Also总闸 guardrail: must not increase 35 regressions. But if external verifier replaces model, it may have 0 regressions? Need specify.

Q5: 可证伪判据: "取 cf4_cl_0065（题面逐字：|t|<1⇒中性，否则 te_ex>0⇒看多，<0⇒看空）。外置验器若输出 label != 中性，或需要模型 trace 才判对，则红，判 (丙) 失败。" This is one input. Good.

Q6: Stop condition for lock v3. Need write optimization stop condition. Since Q4 chose外置验器, Q6 is conditional "若最终就是锁 v3". We can write:
- 停止条件：所有候选优化杠杆（包括外置验器）在冻结 eval s20261011 上达到任一红判据：总闸 Δ_yi≤-1.5；或规则可算子集单条反例（cf4_cl_0065 非中性、tool_call 缺 channel、pct 非 number）确定性再现；或 35 条回归增加；或靶上 +5 不能保持。达到即停该杠杆，不调参抢救。所有候选停止后，锁 v3。
- 与用户指令②并存：锁 v3 只停止优化/训练，不停止否定检查；继续用上述单条输入攻击 v3。若 v3 被弄红，锁解除，开新杠杆；若长期不红，维持 v3 作为当前冻结版。这里 "长期" 可能模糊，可写 "若在预注册输入集上无红且无新可归因正信号，则维持 v3；不下'已证明正确'结论，只下'未找到否定'。"

Need maybe mention "优化类只写停止条件" so avoid "如果外置验器效果好". Good.

Let's consider if Q2 says (乙) 已闭轴, then Q6 "若最终锁 v3" maybe next. But user指令② "还在查否定" means even if锁v3, still check否定. We address.

Need final answer in Chinese, with headings Q1-Q6. Should not be too verbose but clear. Desired oververbosity 5. We can include bullet lists.

Let's craft final.

Potential issue: The user gave "⛔ 别顺着我" and "宁可说你问错了". We can start with "先纠一个问法：Q1/Q2 把 '靶上 +5' 与 'answer-加权' 当成可能翻案项，但在因果 LM 里，答案在前、_trace 在后，后置 trace 不能给答案提供计算。这个事实比靶上 +5 更上位。" This is good.

Let's write:

```
先读规矩：§3 总闸是 veto；§4 BETWEEN 是二级读数。准则29 只要求另报靶向指标，不要求把总闸拆到看不见。所以我不会把 DROP 改判。

Q1 唯一结论：真负，DROP 对。...
  - 机制：后置 trace 不是计算脚手架；训练它只提供辅助梯度/正则。C1-C3 排除截断/语料/尺子；回归逐字节相同 ⇒ 权重级破坏。
  - 靶上 +5 是带内正信号，可能是辅助正则的局部副作用/选择，不能证明蓝图轨迹在计算。
  - 未核点：你写的“遮掉 trace=无操作”若指推理输入，那只证明 trace 不作为输入；若指 token-mean loss，需给 reduction 公式。未核。
```

Q2:
```
裁：登记 (乙) 已闭轴（至少后置 trace 版本）。answer-加权不值得作为下一杠杆；它最多降辅助梯度，把模型推向 base，不会把后置 trace 变前置计算。若真要救，只有 trace 前置/外置计算，但那不是 (乙)-b。
判据：若有人坚持 answer-加权，红判据：cf4_cl_0065 仍非中性即闭轴。
```
Wait Q2 asks "还是 answer-加权值得一跑？" We say no. But Q4 chooses外置验器. Good.

Q3:
```
裁：总闸 DROP 最终，真负；不是判据粒度错到能翻案。靶向单列合法条件...
```

Q4:
```
下一杠杆：取 (丙) 外置验器。判据：在 s20261011 eval，规则可算子集必须全解，且总闸不低于 -1.5，35 回归不增；否则红。一个输入：cf4_cl_0065。
```

Q5:
```
红输入：cf4_cl_0065...
```

Q6:
```
若最终锁 v3：停止条件...
```

Need ensure Q4 "判据" and Q5 not duplicate too much. Q4 one sentence + judge. Q5 one input.

Let's write Q4 judge:
"判据：同 s20261011、同 eval，外置验器必须让 cf4_cl_0065 输出 `{"label":"中性"}`，且 12 缺口规则可算子集全解；若任一规则明写题仍错，或 35 回归增加，则红，不进入扩 seed。"
This uses one input? Q5 can be that.

Q6 stop conditions:
"停止条件：任一优化杠杆在冻结 eval 上出现以下之一即停，不调参抢救：总闸 Δ_yi≤-1.5；35 回归增加；规则明写单条仍错（cf4_cl_0065 非中性、tool_call 缺 channel、pct 非 number）。所有候选都触发停止后，锁 v3。与指令②并存：锁 v3 不停止否定检查；继续用这些单条反例攻击 v3。若 v3 被弄红，解锁开新杠杆；若未红，只记录为‘未找到否定’，不升级为‘已证明正确’。"
This is good.

Need maybe mention "优化类只写停止条件" so no "若效果好".

Let's also mention "7B 支" not chosen because未隔离稀释? Actually we didn't choose. In Q4, we can say "不选 rank 正分量/7B/锁 v3；rank 是事后挑口径，7B 未隔离规则跟随失败，锁 v3 可在 (丙) 红后。" This is extra.

Let's final. Use Chinese. Keep moderate length. Ensure no contradictions: Q2 says answer-加权不值得跑; Q1 says "唯一未测 answer-加权" but we challenge. In Q1, we can say "C3 的 answer-加权是未测，但不是翻案通路；我把它降为辅助正则调参，不作为 Q4 下一杠杆。" Good.

Let's produce final answer.
```
