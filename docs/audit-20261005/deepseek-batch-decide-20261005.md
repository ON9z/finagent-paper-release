# DeepSeek 咨询（2026-10-05）：8 条长期待裁的判决（批）

> ⚠ 提问已**抽象化**（⛔ 无内部路径 / id / 凭据）。
> ⚠ 触发条件：用户长期授权「遇裁决/设计 ⇒ 先分析 → 问顾问 → 深想 → 执行到底」。

## 我的提问（全文）

> 我在维护一个 A 股量化研究/仿真系统（本地 SQLite + 研究脚本，仿真账户，**不接实盘**）。手上有 8 个长期悬着的「待裁」条目，每条都卡在**一个判决**上（技术前置件多数已就绪）。请你**逐条**给：① 推荐选项 ② 判据（可证伪、能复跑） ③ 理由 ④ 风险与反方。⛔ 别给「应该进一步评估」这种不可判的话；答不出就明说「信息不足，需要先量 X」并给出量的命令形状。
> 
> 背景约束（对所有条目都成立）：
> - 该系统有一条**机制冻结**规矩：除「人类明确指令 / 可复现的任务阻塞 / 安全或数据一致性事故」三类解冻事件外，**不新增守门机制、不新增自动化、不生成新的待办条目**。所以「加一道自动校验/自动化」默认**不是**可选答案，除非你能论证它属于上述三类之一。
> - 该系统「只增不改」的记录表里，每条记录只有**一个状态格**，格首一个字符表示状态。
> - 数据层是 SQLite；生产库只读；回测/研究脚本可自由跑。
> 
> ---
> 
> **Q1（阈值重估）**：系统里有一个「容量阈值」常量，被一份**证伪登记册**判定为「**该假设本身就是错的**」（不是「参数没调好」，是假设错）。现在有人建好了一个**只读的**测具（读已完成交易的实际成交额与冲击成本，估一个替代值），内存前置条件也已满足。问：该不该用这个测具**重估**这个常量？「假设本身错」这个判定，会不会因为「重估» 这个动作而**失效**？请给判据：什么观测出现才算「重估是值得的」，什么观测出现就是「不该重估」。
> 
> **Q2（通路死活的判决）**：某条「记录买入侧事件」的学习通道，其**计数**随时间变化：0 → 5 → 1 → 1（三个不同口径并排）。已查明的机制是：一个清理例程会删掉 `outcome='pending'` 的买入记录。该通道同时被一个上游因素耦合（选股/下单通路当前**是关着的** ⇒ 本来就不会有新买入）。选项：(A) 去修「记录买入」的写入侧；(B) 接受现状并写明「什么条件下它才会非空」；(C) 先只加一条可跑判据（`n_buy>0` 才算通道活）。问：选哪个？如果选 B/C，请给出「触发条件」的可证伪写法。
> 
> **Q3（对齐 vs 接受）**：一个 LLM 解析器给公告打「对股价的影响」标签，输出「中性」的比例：65.2% → 59.1%（n≈198）。继续调系统提示词，还是接受「多数公告对股价确实是中性的」并停下？判据是什么？⚠ 注意：这个解析器的输出**当前只喂一个很窄的消费者**。
> 
> **Q4（判据口径重切）**：一个数据完备性判据原本写「约 2230 行」和「约 6890 行」两个分支。实测今天两个都不对：长期基线是**每日约缺 190 行**（复权表 vs 不复权表同一交易日），而最近两天（09-29/09-30）另缺约 930 行。⇒ 判据口径需要重切。问：重切的口径该怎么写，才能同时**抓住**「新增的 930 那类异常」而**不**把「长期存在的 190」误报成异常？请给可复跑的口径形状。
> 
> **Q5（多层不一致：先定比对层）**：同一个概念在三处各有记录：(i) 一个**因子名**集合（32 项，带证据字符串）；(ii) 一个**数据源名**集合（6 项）；(iii) 一个 JSON 登记簿（32 项因子）。三处**语义层级不同**（因子名 vs 源名）、无同步、无一致性校验。有人说「先把它们对齐」。问：「对齐」之前必须先定义什么？「三处一致」这句话在什么口径下才**有定义**？给一个可证伪的写法。⚠ 该模块自述边界是 `record-only`（只登记，不做判断）。
> 
> **Q6（子系统去留）**：一条「新闻/消息学习链路」。已完成：(a) 消费者盘点 ⇒ 共 4 类消费者（一个盘中新闻事件闸 · 一个简报抓取 · 一个关键词/情感规则抽取 · 一个记忆库 COUNT）；(b) 与一个**独立**的新闻持仓分叉项目的合并评估 ⇒ 结论是**不需合并**（互补）。未决：(c) 这条链路的**去留** —— 三个候选：保留现状 / 合并 / **降级为只读参考、不喂学习层**。问：选哪个？判据是什么？⚠ 表里已有约 3300 行数据且仍在增长。
> 
> **Q7（建不建 PIT 表）**：行业分类字段和 ST 标记字段，当前都只有**当前快照**（无历史 PIT）。后果：回测中性化时用的是「今天的行业」，而回测跨 10 年 ⇒ **前视**。已确认：(i) 有一个外部源**实测可用**，但覆盖稀疏（「一股一行」，且只有 7/11 只从 2021 起才有）；(ii) 代码里现在用 `name LIKE '%ST%'` 判 ST（显然是快照判据）。两个候选修法：**建一张带生效日的历史表**，或**换列/加 flag**（已被判「不解 PIT」）。问：(a) 建表是不是**唯一**真修法？(b) 在「外部源覆盖稀疏」这个前提下，建表**真的**能修掉前视吗，还是只是把前视从「当前快照」换成「稀疏历史 + 大量回退到快照」？(c) 如果建表，生效日之前的 as-of 怎么办（接受快照 / NaN / 换源）？给判据。
> 
> **Q8（LLM 名单进池 vs 旁路）**：有一个 LLM 生成的**名单**（选股建议）。两个候选：(a) 把名单**当作一个信号**并入既有的信号池（与其它信号同权/同流程）；(b) **旁路** —— 不进池，只在池之后做一层加权/过滤。问：(a)/(b) 怎么选？判据是什么？⚠ 这个决定会**传导到订单**。

### 结论（`content`）

下面逐条裁决。默认把“可跑判据”写成研究脚本/人工查询，不接入生产守门；若要接生产告警，按机制冻结规矩另判是否属于数据一致性事故。

---

## Q1（容量阈值重估）

① **推荐选项**：用只读测具跑，但**不覆盖旧常量、不改旧状态格**；只把它作为“新假设”的证据。若判据通过，追加一条新记录：新假设、适用范围、失效条件。旧“假设本身错”的登记保留。

② **判据**：  
值得重估当且仅当同时满足：
- 已完成交易样本 `outcome='done'` 足够，覆盖旧阈值上下各至少约 30 笔，总样本 ≥200；有关键字段：成交额、ADV、波动、冲击成本。
- 分段/阈值回归能给出稳定断点 `C'`，按日期 bootstrap 后 `C'` 的 95% CI 不包含旧阈值。
- 按时间切 holdout，新阈值对冲击成本的 MAE 比旧阈值改善 ≥20%，且 bootstrap 改善 CI >0。
- 旧证伪登记册里的反例，在新假设下不再构成反例。

不该重估：
- 冲击 vs 规模是平滑单调，没有稳定断点；
- 断点 CI 很宽，或按日期 bootstrap 后改善消失；
- 样本集中在旧阈值一侧；
- 新值解释不了旧反例。

命令形状：
```sql
SELECT trade_id, date, symbol, notional, adv20, vol, impact_bps, outcome
FROM fills
WHERE outcome='done' AND date BETWEEN :start AND :end;
```
```python
# 按 date 分块 bootstrap；先切 train/holdout；拟合分段回归或分位阈值
# 输出：breakpoint, CI, holdout MAE(old), holdout MAE(new)
```

③ **理由**：证伪的是“假设”，不是“数值没调好”。重估动作本身不会让旧判定失效；只有新假设通过检验，才能新增记录，不能直接改旧状态。

④ **风险与反方**：实际成交额是结果变量，存在选择偏差；冲击成本可能被少数异常日驱动。反方是：若测具能稳定预测 OOS 冲击，不重估是浪费信息。但“重估”不等于“旧假设恢复”。

---

## Q2（记录买入侧通道死活）

① **推荐选项**：**B**。接受现状，写明通道何时才应非空。A 不修，C 不单独作为判活条件。

② **判据/触发条件**：  
定义：
- `U_t=1`：选股/下单通路 open；
- `E_t`：从 `U` 开启后产生的买入事件数，按写入时刻统计，状态含 `pending/filled/rejected`，但 `pending` 若会被清理，则优先查 `filled/rejected` 或审计日志。

可证伪写法：
- 通道非空条件：`U_t=1` 且出现至少一次买入意图后的 1 个交易日内，`E_t>0`。
- 证伪：`U_t=1` 且出现买入意图后 1 个交易日 `E_t=0`，则“记录买入通道正常”被证伪。
- `U_t=0` 时 `E_t=0` **不构成证伪**，只标记“因上游关闭不可观测”。

命令形状：
```sql
SELECT count(*)
FROM buy_events
WHERE created_at >= :upstream_open_time
  AND outcome IN ('pending','filled','rejected');
```
若 `pending` 被清理：
```sql
SELECT count(*) FROM buy_events
WHERE created_at >= :upstream_open_time
  AND outcome IN ('filled','rejected');
```

③ **理由**：0→5→1→1 已由“清理 pending + 上游关闭”解释。C 的 `n_buy>0` 在上游关闭时会永久误报；A 修写入侧没有证据，反而可能新增机制。

④ **风险与反方**：B 可能掩盖真正的写入侧故障。若 `U=1` 后 `E=0`，应转 A。若只是要人工看一眼，写成只读查询即可，不要加自动 gate。

---

## Q3（LLM 公告中性比例）

① **推荐选项**：**接受“多数公告确实中性”，停止继续调 prompt**。除非下游窄消费者有可测漏报。

② **判据**：  
65.2% → 59.1%，n≈198，差 6.1pp，标准误约 4.8pp，z≈1.25，不显著。  
继续调 prompt 当且仅当：
- 有 gold 标注，按事件窗口 `|CAR|` 或人工标“非中性”；
- 非中性 recall 提升 ≥10pp，且 precision 不下降超过 5pp；
- 或该窄消费者的决策/回测指标 OOS 有超过噪声的改善。

若消费者只对少数非中性触发，且改 prompt 后触发集合与收益/风险指标无显著差异，就接受。

命令形状：
```python
# 抽 200 条公告，人工或事件窗口标中性/非中性
# 算 confusion matrix: precision, recall, neutral_share
```

③ **理由**：只有比例，没有标签；样本小，差异不显著；消费者又很窄。继续调 prompt 更像过拟合。

④ **风险与反方**：中性可能是“垃圾桶标签”，漏掉真实影响。反方是：如果消费者对非中性 precision 极敏感，应先量 precision/recall，而不是继续调比例。

---

## Q4（数据完备性判据重切）

① **推荐选项**：重切为“同日复权 vs 不复权缺口”的**稳健基线残差**，不要再用绝对 2230/6890 当主判据。

② **判据/口径形状**：  
对每个交易日 `d`：

```text
gap(d) = count(unadj, d) - count(adj, d)
base(d) = median(gap(d-60..d-1))       # 或同 weekday 中位
mad(d) = 1.4826 * median(|gap(i)-base(d)|)
excess(d) = gap(d) - base(d)
异常 = excess(d) > max(500, 5*mad(d))
```

这样：
- 长期每日缺约 190：`gap≈190`，`excess≈0`，不报。
- 09-29/09-30 另缺约 930：若总缺口约 1120，则 `excess≈930`，报；若总缺口约 930，则 `excess≈740`，仍报。

命令形状：
```python
df['gap'] = df['n_unadj'] - df['n_adj']
df['base'] = df['gap'].shift(1).rolling(60, min_periods=20).median()
df['mad'] = df['gap'].shift(1).rolling(60, min_periods=20).apply(
    lambda x: (x - x.median()).abs().median()
) * 1.4826
df['excess'] = df['gap'] - df['base']
flag = (df['excess'] > np.maximum(500, 5*df['mad']))
```

可保留一条安全底线：`n_adj>0 and n_unadj>0`，只防全空，不用于抓 930。

③ **理由**：190 是结构性口径差，不该混进异常阈值；930 是相对基线的新增缺失。分开后才能抓住新异常而不误报长期问题。

④ **风险与反方**：上市数量增长会让 gap 基线漂移；需按星期/季节或滚动窗口校正。反方是绝对行数更简单，但会把长期 190 一直报成异常。

---

## Q5（多层不一致：先定比对层）

① **推荐选项**：先不叫“对齐”。先定义**映射 schema**：谁是因子层、谁是源层、谁是登记层，主键、外键、基数、权威来源。定义不了，就是信息不足，不能做语义对齐。

② **可证伪写法**：  
设：
- `F`：因子名集合，32 项；
- `S`：数据源名集合，6 项；
- `R`：JSON 登记簿，32 项。

先声明：
- `R.factor_name ∈ F`；
- `R.sources ⊆ S`；
- 若声明 `S` 是完备源集合，则 `union(R.sources) == S`；
- 若声明 `R` 与 `F` 一一对应，则 `set(R.factor_name) == F` 且无重复 key。

“三处一致”只能定义为上述断言通过。**不能说 `F == S`**，因为因子名和源名不同语义层。

命令形状：
```python
F = set(load_factor_names())
S = set(load_source_names())
R = load_json('registry.json')

assert len(R) == 32
assert set(r['factor_name'] for r in R) == F
assert all(set(r.get('sources', [])) <= S for r in R)
# 若声明 S 完备：
assert set().union(*(set(r.get('sources', [])) for r in R)) == S
```

若 JSON 里连 `sources` 字段都没有，先量：
```python
print(sorted(R[0].keys()))
```
没有映射字段，就不能定义“一致”。

③ **理由**：该模块边界是 `record-only`，只能登记引用关系，不能判断“这个源是否适合这个因子”。一致性只能在声明的 join 口径下定义。

④ **风险与反方**：强行对齐会把源名当因子名，制造假一致。反方是：如果某处明显是 source of truth，应先指定它，再查 dangling refs。

---

## Q6（新闻/消息学习链路去留）

① **推荐选项**：合并已被否，所以选 **降级为只读参考、不喂学习层** 作为默认。只有通过价值判据，才回到“保留现状”。

② **判据**：  
做 ablation：同一回测区间、股票池、成本，比较“学习层使用新闻特征” vs “不使用，只读参考”。  
保留现状当且仅当：
- 至少一个决策型消费者有 OOS 正增量：例如盘中新闻事件闸触发后的组合指标/IC/净 Sharpe 改善，block bootstrap 95% CI >0；
- 新闻时间戳 ≤ 决策时间，无前视；
- 4 类消费者有明确 owner 和可复跑查询。

若只影响 briefing、关键词抽取、COUNT，或指标 CI 包含 0，就降级。

可证伪触发：连续 60 个交易日，新闻学习特征对组合权重/订单无增量贡献，且 CI 包含 0，则降级判定成立。

③ **理由**：3300 行且增长不等于学习价值。降级不删数据，风险低，保留参考；避免未验证特征传导到订单。

④ **风险与反方**：可能丢掉盘中事件 alpha。反方是：若 ablation 证明有效，应保留。合并不做，因为互补结论已定。

---

## Q7（建不建 PIT 表）

① **推荐选项**：  
(a) **建带生效日的历史表是现有两候选里唯一可能正确的 schema 方向；但建表本身不是充分真修法**。换列/加 flag 若仍取当前快照，不是 PIT。  
(b) 在外部源覆盖稀疏前提下，建表**不能完全修掉前视**，只是把“始终用今天快照”变成“部分历史 + 大量缺失/回退”。若回退到快照，残余前视仍在。  
(c) 生效日之前：严格 PIT 下用 **NaN/UNKNOWN**；或缩短回测到覆盖区间；或换源。不要默认接受当前快照。ST 可保守处理：缺失时排除或当 ST，并报告影响。

② **判据**：  
对回测中每个股票-日，做 as-of 查询：
```sql
SELECT d.date, d.symbol,
       (SELECT effective_date
        FROM industry_pit p
        WHERE p.symbol = d.symbol
          AND p.effective_date <= d.date
        ORDER BY p.effective_date DESC
        LIMIT 1) AS pit_date
FROM backtest_universe d;
```
统计：
- `coverage_hist = pit_date is not null 比例`；
- `fallback_rate = 无历史而回退当前快照比例`。

严格 PIT 要求：`coverage_hist ≥ 95%` 且 `fallback_rate = 0`。  
若 coverage 远低，尤其 10 年回测只有 7/11 只从 2021 起，不能声称已修前视。

ST 同理：若没有历史 name/ST 源，`name LIKE '%ST%'` 就是当前快照判据，不能用于 10 年回测。

③ **理由**：PIT 要求每个决策时点只用当时可知信息。稀疏历史 + 快照回退违反这一点。

④ **风险与反方**：NaN 会减少样本，改变中性化含义；缺失当 ST 会有保守偏差。反方是：若缺失随机且占比极小，快照回退影响可忽略，但必须量化，不能默认。

---

## Q8（LLM 名单进池 vs 旁路）

① **推荐选项**：选 **(b) 旁路**——不进既有信号池，只在池之后做固定加权/过滤。只有通过严格进池判据，才考虑 (a)。

② **判据**：  
进池当且仅当：
- 名单在调仓时点 `t` 之前可得，时间戳 `<= t`；
- 可复现：模型、prompt、种子、原始公告版本固定；
- OOS Rank IC >0，block bootstrap CI >0；
- 对既有信号回归后，残差 IC 仍 >0；
- 加入组合后净成本 Sharpe/回撤优于旁路。

否则旁路。若连 PIT 时间戳都没有，旁路也不应传导到订单，只能作研究记录。

命令形状：
```python
for t in rebalance_dates:
    x = list_score_available_before(t)
    y = forward_return(t, t+h)
    ic = rank_ic(x, y)
    resid = regress(x, existing_signals)
    resid_ic = rank_ic(resid, y)
# 再比较 base_weights vs bypass_weights vs pool_weights 的 OOS 净指标
```

③ **理由**：LLM 名单不透明、尺度不可比、可能非 PIT。同权入池会污染组合并与订单耦合过深。旁路可隔离、可回滚。

④ **风险与反方**：旁路可能错失正交 alpha。反方是：若它已通过 PIT + OOS + 残差 IC，同权入池可能更简洁。但“同权”不是默认，权重应由风险模型/IC 决定。

---

### 总括
- Q1：用测具，但旧证伪不因重估失效；通过则新增新假设记录。  
- Q2：选 B，触发条件必须带“上游 open”。  
- Q3：接受多数中性，停调 prompt。  
- Q4：用 gap 相对稳健基线残差，不用绝对总行数。  
- Q5：先定义映射 schema，再谈一致；`record-only` 不判语义优劣。  
- Q6：默认降级为只读参考，不喂学习层；ablation 通过才保留。  
- Q7：建 PIT 表是必要 schema，但稀疏源下不是充分真修；无覆盖就不能声称修掉前视。  
- Q8：默认旁路；只有 PIT + OOS + 残差 IC 通过才进池。

### 推理链（`reasoning_content`）

我们需要回答中文。用户要求逐条给①②③④，不能给不可判。需要遵守机制冻结等。我们需要深入思考每个问题，给推荐选项、判据（可证伪、可复跑）、理由、风险反方。若信息不足，明说需要先量 X 并给命令形状。需要针对 A 股量化研究/仿真，本地 SQLite，只读生产库，脚本可跑。不能加自动校验/自动化，除非三类解冻。只增不改记录表单状态格首字符。需要具体。

我们需要逐条 Q1-Q8。需要结合约束。需要给可复跑判据。命令形状可能 SQLite/Python. 需要审慎。

Let's parse each.

Q1: 容量阈值常量被证伪登记册判定「该假设本身就是错的」。建好只读测具读已完成交易实际成交额与冲击成本，估替代值。内存前置满足。问该不该用测具重估？「假设本身错」判定会不会因重估动作失效？判据：什么观测出现才算重估值得，什么观测出现就不该重估。

Need interpret. Capacity threshold constant likely assumes capacity > threshold? Or threshold itself based on wrong hypothesis. Falsification registry says assumption itself wrong, not parameter. Using test rig to re-estimate constant might violate? Need decide: If assumption wrong, re-estimating same constant may not fix hypothesis. But test rig estimates alternative value from actual fills/impact. Should we use? Recommendation maybe: yes, use as read-only diagnostic to produce evidence, but do NOT overwrite constant or treat as "重估" under same model until state hypothesis. The falsification "假设本身错" does not expire by re-estimation; it's a statement about relation/model. Re-estimation action doesn't invalidate falsification unless the falsification was conditional on parameter? Need判据. We need say: use test rig if its output can discriminate between two hypotheses: H0 original capacity threshold predicts impact/cost independent? H1 wrong? Need concrete observations. Maybe threshold constant is capacity threshold for strategy: if actual completed trades show impact cost stays below model at volumes above threshold, then threshold assumption wrong in direction? Wait if assumption itself wrong, re-estimating constant maybe not meaningful because if hypothesis is wrong, no single constant captures. Need criteria:
- Worth re-estimating if completed trades contain enough variation in participation/order size to estimate a monotonic or threshold relationship; e.g., regress impact cost on trade amount/ADV, and find a stable breakpoint/quantile with confidence interval; out-of-sample (by date) validates; the old threshold lies outside CI; replacing constant reduces prediction error of realized impact by X% (e.g., >30% MAE) on holdout.
- Not worth if: impact vs size not monotonic, no stable breakpoint; residuals dominated by time/liquidity/volatility; confidence interval of new threshold includes old or too wide; or sample only below old threshold (no observations above to falsify); or the falsification registry's counterexample remains unexplained (new value cannot classify those cases).
- The "assumption itself wrong" judgment remains valid unless the registry entry was specifically "the constant value is wrong" not "assumption". Re-estimation doesn't erase it. To retire/change status, need a new hypothesis with scope and falsifier, not a new number. If record table only one status char, can't add status; maybe append new record, not alter old. Mechanism freeze: read-only test rig doesn't add gate. Fine.
Need include commands shape: SQL/Python to extract completed trades with notional, ADV, impact cost, date, symbol. Example SQL:
SELECT trade_id, date, symbol, side, notional, adv20, impact_bps, outcome FROM fills WHERE outcome='done' AND date BETWEEN ...;
Then Python: fit segmented regression/quantile breakpoint; bootstrap by date; holdout.
Need maybe define observation: If after re-estimation, old threshold outside 95% CI and holdout MAE improves; if not, don't.

Q2: learning channel recording buy-side events counts 0→5→1→1 (three口径). Mechanism: cleanup deletes outcome='pending' buy records. Upstream factor coupled: selection/order channel currently closed => no new buys. Options A fix write side; B accept and write condition when non-empty; C only add runnable criterion n_buy>0 to consider channel alive. Need choose. Constraint: mechanism freeze no new gate/automation unless three events. C adding runnable criterion maybe a gate? "先只加一条可跑判据" might be new gate? But maybe not if just read-only query? Need choose B? Let's think. Channel count 0→5→1→1 due to cleanup deleting pending, and no new buys because upstream closed. The channel isn't dead? It records buy side events but cleans pending. If upstream closed, cannot expect non-empty. Fixing write side won't help because no buys? Unless the 5 were created when upstream open. The counts 1 maybe non-pending? Need decide. Options: A fix write side: not indicated if write side broken; actual mechanism is cleanup deletes pending and upstream closed. So A likely wrong. B accept现状并写明「什么条件下它才会非空」. C add n_buy>0 as alive: would false negative while upstream closed; but if we need a criterion to avoid false alarms, condition should include upstream open. Since mechanism freeze forbids new gate, B is preferred: no new automation, document trigger. If need judge, define: channel is considered alive iff (upstream_buy_path_open=1) AND (new buy intent/order events exist) AND within next T (e.g., 5 trading days) n_buy_pending+done>0. But if cleanup deletes pending after N minutes, need measure before cleanup? Hmm. Need give falsifiable trigger: "在选股/下单通路状态为 open 且当日至少产生 ≥1 个买入委托/信号 的条件下，若 T+1 收盘后查询 buys 中 created_at>=通路开启时刻 且 outcome in ('pending','filled','rejected') 的记录数=0，则判定记录买入通道失效；否则通道活." But cleanup deletes pending, so pending may vanish; need include filled/rejected or audit log. If cleanup deletes only pending, filled/rejected remain. If no fills due to closed path. Need maybe count event at write time before cleanup. But no new automation. For B, write condition in doc: "触发条件：当 upstream closed 时，该通道允许为 0；当 upstream open 且出现首笔 buy intent 后的 1 个交易日内，若 outcome 非 pending 的 buy 记录仍为 0，则非空假设被证伪." C's n_buy>0 alone is not valid because condition not met. Could recommend B, with optional read-only query C? The option C says "先只加一条可跑判据 (n_buy>0 才算通道活)" but under mechanism freeze, adding gate? It is a judgment criterion, maybe not automation. But n_buy>0 as alive would be false alarm due to upstream closed. We can reject C as written, propose B plus a runnable query but not gate. Need answer.

Need note record table one status char. If writing condition, maybe append a new record in registry? But "只增不改", each record one status格. We can add new record? The freeze says no new待办. But Q2 asks decision. Hmm. We can say B: accept, and in existing record's note? But record table only one status char. Maybe cannot append notes? The system has records with one status cell; maybe details elsewhere? We can say if必须落库，只增一条非待办说明记录? But freeze no new待办. Need avoid adding automation. Maybe just document in research note.

Q3: LLM parser tags announcement impact "neutral" proportion 65.2% → 59.1% (n≈198). Continue prompt tuning or accept majority neutral and stop? Parser output only feeds one very narrow consumer. Need decide. Since consumer narrow, accept probably. Need judge: Need measure consumer sensitivity and label accuracy. If narrow consumer only uses non-neutral labels or threshold? Need ask what consumer is. We can give判据: If downstream consumer's decisions/orders/backtest PnL/risk metrics are invariant under flipping neutral vs non-neutral within parser error, then accept. If neutral rate change from 65.2 to 59.1 (difference 6.1 pp, n=198, standard error sqrt(p(1-p)/n) ≈ sqrt(.65*.35/198)=3.4%; difference se ≈ sqrt(p1(1-p1)/n1 + p2(1-p2)/n2) if n same ~4.8%; 6.1pp not statistically significant (z~1.27). So no evidence prompt change improved. Also only narrow consumer. Recommendation: accept "多数中性" and stop unless a measurable downstream failure. But need not "information不足"? We have n. We can compute. Need maybe if consumer only uses non-neutral labels, focus on precision/recall for non-neutral. If non-neutral count n≈70-81, not huge. Need judge: prompt tuning worth only if (i) held-out labeled sample (human or 事件研究) shows non-neutral recall improves by >=10pp with precision not drop >5pp; (ii) downstream consumer's trigger/positions changes in a way that improves backtest objective out-of-sample; (iii) neutral share is outside expected base rate from independent event-study labels. Not worth if no labeled gold, no downstream metric moves, or difference within CI. Need include command shape: sample 200 announcements, label by event window abnormal return threshold e.g. |CAR| <2% neutral, compute confusion matrix. But if no gold, need first量. Since current only narrow consumer, accept. But user says don't say further evaluate. We can say recommend accept and freeze; judgement to reopen: if downstream consumer has false negative due to missing non-neutral. Need maybe "接受多数中性并停下" as recommendation. Risk: hidden material non-neutral misclassified; prompt overfitting; neutral category may be dumping ground. Reverse: continuing prompt tuning may chase noise and no consumer benefit.

Q4: Data completeness criterion originally "约2230行" and "约6890行" two branches. Actual: long-term baseline daily about missing 190 rows (adjusted vs unadjusted same trading day), recent two days (09-29/09-30) additionally missing about 930 rows. Need re-cut criterion to catch new 930 anomaly not report long-term 190. Need give reproducible shape. Need know tables. We can propose: compare counts per date between adjusted and unadjusted tables; compute delta_d = count_unadj(date) - count_adj(date). Baseline missing 190 daily. New anomaly = delta_d - median(delta past N days, excluding last k) > threshold, e.g. > 3*MAD or > baseline + 500. But need catch 930. Since long-term 190, recent extra 930. Total delta for 09-29/09-30 maybe 190+930=1120? The statement: "长期基线是每日约缺190行（复权表 vs 不复权表同一交易日），而最近两天另缺约930行." Could mean in addition to 190, total 1120. Need criterion: per date residual after subtracting rolling baseline. Use robust z-score: baseline_d = median(delta[d-60:d-1]) or median all non-recent; residual = delta_d - baseline_d; flag if residual > max(500, 5*MAD_baseline). Or if daily missing count > 2*baseline and > baseline+300. Need avoid false positives from normal 190. Could use ratio: missing_ratio = (n_unadj - n_adj)/n_unadj; baseline ~? Need rows total? Unknown. Use absolute residual.

Need maybe original branches "约2230行" and "约6890行" are counts of rows? Wait "约 2230 行" and "约 6890 行" two branches. Could be expected total rows? Hmm. Data completeness criterion written "约 2230 行" and "约 6890 行" two branches. Actual today both wrong: long-term baseline daily missing 190 rows (adjusted vs unadjusted same trading day), and最近两天另缺约930. So criterion should not check total row count absolute, instead check per-date differential between two tables. Catch new 930: e.g., compare adjusted vs non-adjusted row count per date. Long-term missing 190 is structural, so use as baseline. New anomaly: delta_d - rolling median delta > 500 (or > 3*MAD) for last 2 days. Also maybe compare coverage of universe: missing = non_adjusted_syms EXCEPT adjusted_syms per date. Baseline 190 is known symbols? New 930 maybe same? Need shape.

Reproducible SQL:
WITH d AS (
 SELECT date,
        COUNT(*) FILTER (WHERE table='unadj') AS n_unadj,
        COUNT(*) FILTER (WHERE table='adj') AS n_adj
 FROM (SELECT date, 'unadj' AS table FROM daily_unadj UNION ALL SELECT date, 'adj' FROM daily_adj)
 GROUP BY date
),
delta AS (
 SELECT date, n_unadj - n_adj AS missing, n_unadj, n_adj FROM d
),
base AS (
 SELECT date, missing,
        median(missing) OVER (ORDER BY date ROWS BETWEEN 60 PRECEDING AND 1 PRECEDING) AS base_med,
        mad? 
 FROM delta
)
SELECT date, missing, base_med, missing-base_med AS excess
FROM base
WHERE date >= date('now','-10 days')
  AND (missing - base_med) > 500; -- or > 3*1.4826*MAD
Need SQLite median? No built-in median unless extension. Can use AVG or custom. Python easier. We can give command shape in Python/pandas.

Need maybe "口径形状": For each交易日期 d:
- n_adj(d), n_unadj(d); gap(d)=n_unadj(d)-n_adj(d).
- baseline(d)=median(gap(d-60..d-1)) (or previous 20 same weekday? If weekday effects). Since daily 190, simple median.
- anomaly if gap(d) >= baseline(d) + max(300, 5*MAD_prev) or gap(d) >= 2*baseline(d) and gap(d)-baseline(d) >= 500. For 09-29/09-30, excess ~930 => flagged. Long-term excess ~0 => not.
- Also require date's n_unadj not near zero. Maybe if market closed skip.
- Report only excess not total. Do not use absolute 2230/6890. If total rows needed, use two-level: structural gap baseline and excess anomaly. This is a read-only research script, no new gate.

Need mention 09-29/09-30 if current date? We don't know year. Use date strings. The criterion should be runnable.

Q5: Same concept in three places: factor name set (32 with evidence strings); data source name set (6); JSON registry (32 factors). Semantic levels differ (factor name vs source name), no sync/no consistency check. Someone says align first. Ask: before "align" must define what? Under what definition does "three consistent" have meaning? Give falsifiable writing. Module boundary is record-only (only register, no judgment).

Need think. Three sets are not same universe; factor names vs data source names. Need define "alignment" as mapping relation: each registry factor must declare source(s) from data source set; each factor name set must be subset of registry factor names? Evidence strings maybe link to source. Semantic levels: factor, source, registry entry. Before aligning, define the relation schema: what entity each list is (factor ID, source ID, registry record), the join key, cardinality (factor->sources many-to-many? registry->factor 1:1?), and the direction of consistency: e.g., every registry factor has exactly one name in factor set? every source referenced exists in source set? Since module record-only, "consistency" can only mean referential integrity, not correctness. "三处一致" only defined relative to a declared mapping:
- Let F = factor names from evidence list (32).
- S = data source names (6).
- R = JSON registry records (32).
- Define key: R[i].factor_name ∈ F; R[i].source_name ∈ S or R[i].sources ⊆ S.
- Define expected cardinality: |R|=|F|, R factor names unique and equal F; each R's source refs resolve to S.
Then "三处一致" means: projection of R onto factor_name equals F, and projection of R onto source_name(s) is subset of S (or equals S if source set intended complete). But factor vs source cannot equal; only cross-level referential consistency.
Need before align: define which list is authoritative for each level, and mapping cardinality. If module record-only, cannot decide semantic equivalence, only declare keys and constraints. If not defined, "align" is undefined.

Falsifiable writing: 
1. Read F (32), S (6), R (32).
2. Assert set(R.factor) == set(F) and no duplicate factor keys; if not, list symmetric difference.
3. Assert for every r in R, all r.source_refs ⊆ S; if r.source_refs empty allowed? Define. If source set intended complete, assert union(R.source_refs) == S.
4. Assert each F has exactly one R? If |R|=|F|.
Then "三处一致" true iff these predicates pass. It doesn't mean factor names equal source names. Commands: Python json, sqlite? The lists maybe in code. Provide pseudo.

Need mention risk: 32 vs 6 not comparable; forcing one-to-one alignment creates false merges. Record-only boundary: don't let alignment rewrite; only produce mapping table or report? But freeze no new automation. Since existing task? The question asks what must define before align. We can say "先定义键和方向；否则不能做". Recommendation maybe: do not "align" all three; define a join schema and check only referential integrity. If no owner/authority, information insufficient. Need maybe not "further evaluate" but answer.

Q6: News/message learning chain. Completed: (a) consumer inventory 4 classes: intraday news event gate, briefing scrape, keyword/sentiment rule extraction, memory COUNT. (b) merge evaluation with independent news holding fork project: no merge needed (complementary). Undecided (c) chain fate: keep / merge / downgrade to read-only reference not feeding learning layer. Table has ~3300 rows and growing. Need choose. Options: keep现状 / merge / downgrade. Since merge ruled out by (b). So choose between keep and downgrade. Need judge. Consumer inventory: one intraday news event gate (could affect trading? In simulation maybe), briefing scrape, keyword/sentiment rule extraction, memory COUNT. "不喂学习层" means remove from learning layer, keep read-only reference. Need decide. We need判据. Since no merge. Recommendation? Need infer from system: mechanism freeze, no new automation, record-only? News learning chain has consumers including event gate and sentiment rule extraction. If it feeds learning layer, maybe risk data leakage? But no info on performance. Need decide. Could say downgrade to read-only reference unless there is a demonstrated, measured downstream consumer that uses its output in a way that improves out-of-sample objective and has PIT correctness. Because table growing and 4 consumers; but one is COUNT, one briefing scrape, one event gate, one sentiment extraction. If no evidence that feeding learning layer improves decisions, and chain has data quality issues? But not given. We need not invent. Need maybe choose "降级为只读参考、不喂学习层" as default under mechanism freeze? Let's analyze.

User wants "判据是什么？⚠ 表里已有约3300行数据且仍在增长." They likely expect a verdict. Since merge already no. Need decide keep vs downgrade. The chain is "新闻/消息学习链路" and has consumers. "降级为只读参考、不喂学习层" means keep data for reference but stop feeding learning. Is that a mechanism change? It removes automation, not adds. Allowed. Need judge: If any consumer can change orders/positions/backtest signals, then it is feeding learning/trading. Need prove it adds value. If not, downgrade. Since table grows, not a reason to keep active. But 3300 rows small. Need maybe "保留现状" if all 4 consumers are read-only/non-decision and no learning layer? Wait candidate says "降级为只读参考、不喂学习层" implies currently it feeds learning layer. Need determine if learning layer uses it to generate features/signals. If it does and affects orders, then need evidence. If it only feeds memory COUNT and briefing, maybe already read-only. The question: "一条「新闻/消息学习链路」... 未决 (c) 这条链路的去留 —— 三个候选：保留现状 / 合并 / 降级为只读参考、不喂学习层。" So likely current chain feeds learning. Need choose. 
Could choose "保留现状" if consumers are real and merge not needed. But need判据. Maybe because there are 4 consumers and data growing, not dead. But "学习链路" may introduce overfitting leakage? Need not.

We can set decision rule: Keep only if each of the 4 consumers has a named owner, a PIT query, and a measurable downstream use; and an ablation experiment (turn off feed to learning layer) shows no degradation? Wait to keep feeding learning, it should improve performance. Since no automated gate, we can run offline ablation: compare backtest with/without news features on same period, same universe, out-of-sample. If adding news features improves objective (e.g., IC, Sharpe net of costs) beyond noise (block bootstrap CI >0) and no lookahead (news timestamp <= decision time) then keep. If not, downgrade to read-only reference. Given only 3300 rows and growing, likely insufficient for learning; but maybe 3300 news events over years. Need not. We can recommend downgrade because no evidence of learning value and one consumer is just COUNT; but we don't know ablation. User wants a verdict; if information insufficient, say need量 X. But they explicitly say if can't answer say info不足 and command. We can give conditional verdict: Recommend downgrade to read-only reference unless the ablation passes. That's a decision with判据. But they asked "选哪个？" We can say "先判为降级为只读参考（不喂学习层）；只有满足以下判据才回到保留现状." This is decisive. Need risk/reverse: may lose event gate alpha; reverse if ablation shows value. Merge no because already no merge.

Need include "表已有3300行且仍在增长" — not a reason to keep active; can continue ingest read-only. Need avoid adding automation. Downgrading removes coupling, not adding gate. If they worry about future use, archive and document query.

Q7: PIT table for industry and ST. Current snapshots; backtest neutralization uses today's industry over 10 years => lookahead. External source available but sparse: "一股一行", only 7/11 stocks from 2021. Code uses `name LIKE '%ST%'` snapshot. Two candidates: build historical table with effective date, or change column/add flag (already judged not solve PIT). Questions:
(a) Is building table唯一真修法?
(b) Under sparse external source, does building table really fix lookahead or just change current snapshot to sparse history + lots fallback to snapshot?
(c) If build, how to handle as-of before effective date (accept snapshot / NaN / change source)? Give criteria.

Need answer. Need think carefully. For PIT, any historical data used at time t must be knowable at t. If external source only 7/11 stocks from 2021, for others and before 2021, you don't have historical. Building table with effective dates for available records and fallback to current snapshot for unavailable dates still uses future info for those dates. So it doesn't fully fix. It can fix partially for covered stocks/dates. Is it唯一真修法? To eliminate lookahead for all stocks/dates, need actual PIT history or avoid using the field when unavailable. Alternatives:
- For industry: use index membership? Or build your own PIT by recording daily snapshots going forward; for historical, may need vendor. "换列/加 flag" doesn't fix.
- For ST: use historical daily name/ST status from daily data if available? If only current snapshot, no. Could infer from historical daily price limits? ST has 5% limit vs 10%, but not exact; can use price limit as proxy PIT from daily prices. Or use 涨跌停幅度 to detect ST? That's PIT from market data. Or use exchange announcements. But question likely expects: building table is necessary but not sufficient; with sparse coverage, it only partially fixes. The true fix is either obtain full PIT or change research design: restrict backtest to covered universe/periods, or treat unavailable as NaN and exclude from neutralization, not fallback to snapshot. For ST, if historical daily data has name? Maybe daily table has name? They said current snapshot only. Could reconstruct ST from `name` changes? If no history, no. Use PIT flag from daily `name` if daily table stores name at date? It says current snapshot only. So no.

Need answer (a): No, not唯一. Unique true fix for lookahead is to use only information available at decision time: either (1) full historical PIT source; (2) reconstruct PIT from archival daily snapshots if you have them; (3) if field unavailable, set to missing and handle missingness without future info; (4) redesign backtest to avoid field. Building table is the schema for any of these, but not sufficient. If "换列/加 flag" means adding ST flag computed from current name, it's still snapshot, not PIT; rejected correctly.
(b): With sparse external source, building table indeed only changes lookahead from "always today's snapshot" to "historical where available; fallback to today's snapshot elsewhere". Fallback is still lookahead. The amount of lookahead can be quantified: fraction of stock-days where as-of record is actually historical vs fallback. Need criteria. To claim fix, require coverage >X% for backtest universe/dates (e.g., >95% stock-days and all dates in period) and no fallback from future. If not, cannot claim PIT. Maybe use coverage metrics:
- For each stock-date in backtest, find latest external row with effective_date <= date. If none, mark missing. coverage_hist = count(has_hist)/total. fallback_rate = count(fallback_to_snapshot)/total. If fallback_rate >0, remaining lookahead exists.
- For 7/11 from 2021, coverage maybe low. For 10-year backtest, likely <5%. Not enough.
(c): If build, as-of before effective date: Should not accept current snapshot (that's lookahead). Options:
- NaN/missing and exclude from neutralization / use industry-neutral only for covered dates or treat as unknown bucket. For ST, missing flag could mean "not ST"? But if historical unknown, using current "not ST" is lookahead. Better set ST flag to NaN and exclude ST-sensitive filters? But if strategy must know ST to avoid? For backtest, if you don't know, you can't filter. You can choose conservative: if missing, treat as ST? That avoids lookahead? Treating unknown as ST is conservative but may bias. Need decide.
- Change source to full PIT vendor.
- Accept snapshot only if you can prove that for that field and period, snapshot equals historical (e.g., industry stable? Not true). Not acceptable generally.
Criteria: Use NaN if coverage<阈值 and downstream can handle missing; or exclude those stock-days; or replace source. Do not fallback to snapshot if goal is no lookahead. For ST, if missing and rule is exclusion, treating missing as ST (exclude) is conservative but not lookahead? It uses assumption "unknown => unsafe" not future. But may reduce universe. If rule is neutralization, missing industry => assign "unknown" industry, not current. For backtest robustness, run two bounds: missing_as_unknown vs exclude. If results differ materially, need data. 
Need include command shape: SQL to compute coverage:
For each date d and symbol s in backtest, SELECT max(effective_date) <= d FROM industry_pit WHERE symbol=s; if null mark missing. Compute coverage by year.
Also for ST: use daily prices to infer ST? Command shape. But maybe enough.

Need answer (a) maybe "建表是必要但不充分的 schema；唯一真修法是 PIT 数据覆盖 + as-of join 且无未来回退." 
(b) "不能真正修掉，除非覆盖满足阈值; otherwise only partial."
(c) "生效日之前：不采用当前快照作为历史；采用 NaN/unknown，或缩短回测区间/换源；ST 可保守缺失=排除/ST，但需报告影响."

Q8: LLM generated list (stock selection suggestions). Two candidates: (a) treat list as signal into existing signal pool same weight/process; (b) bypass—not in pool, only after pool as weighting/filter. Decision transmits to orders. Need choose based on judge. Need think. LLM list is generated from? Likely not point-in-time? Need consider. If LLM trained on future? If generated using current data? For backtest? The list may be a signal. Should it enter pool? The answer likely: Bypass, not in pool, unless it satisfies signal pool admission criteria: PIT timestamp, reproducible, has IC/backtest, no leakage, stable, coverage, capacity. Because LLM名单 is opaque, likely text model with potential lookahead, not same-scale, not calibrated. Putting into pool with same weight may contaminate and affect orders. Bypass as post-pool overlay lets you isolate effect and gate. But mechanism freeze? Bypass is not new automation? It's a research design. Need choose. However if it's a valid signal, maybe same process. Need judge: If list is generated ex ante at decision time, has a timestamp <= order time, is reproducible/deterministic (or seed/model version recorded), has coverage and horizon, and standalone IC/Sharpe after costs positive on OOS; and its correlation with existing signals < threshold; and same portfolio construction can size it, then (a). Otherwise (b) or discard. Since LLM名单 likely not PIT and opaque, recommend (b) bypass as overlay/ablation, not same-weight pool, until criteria. Need be decisive: choose (b) now. Criteria:
- Pool admission test: For each rebalance date t, list available by t (timestamp <= t cut). Backtest from t to t+h. Compute rank IC vs forward returns, long-short decile, turnover, costs. Compare to pool. Need positive OOS and not explained by existing factors (regress list score on existing signals; residual IC > 0). If yes, can enter pool with a weight estimated by risk model, not equal. 
- Bypass if: timestamp after decision, coverage unstable, no OOS, high correlation, or only useful as filter/overlay. Bypass criteria: After existing pool forms portfolio, apply list as a tilt/filter; measure incremental effect via ablation. Since it transmits to orders, require pre-registered rule, fixed weights, no discretionary changes. 
Need mention if bypass after pool can also transmit to orders; but it doesn't contaminate signal pool and is easier to rollback. Need risk: Bypass may ignore valuable orthogonal signal; treating LLM as special may avoid integration. Reverse: if it passes pool tests, bypass leaves alpha on table. Need command shape: For each date, join list with forward returns; compute IC; regress on existing factors; OOS split. Example SQL/pseudocode.

Need overall: Each Q has ①②③④. We need format clearly. Desired oververbosity 5, but user asks detailed. Need be concise but thorough. We can use headings Q1-Q8 and bullet ①推荐选项 ②判据 ③理由 ④风险与反方. Need not too long? But 8 questions, likely long. We can produce maybe 3000-5000 Chinese chars. Need ensure all components.

Need also mention mechanism freeze: no new gates/automation unless. For each, if adding criterion, note read-only, not gate. The system record table one status char: for Q1/Q2 maybe mention append new record not overwrite. But maybe not all.

Let's build each carefully.

Let's design Q1 answer:

① 推荐：用只读测具做一次“假设检验/定标”，但不要以“重估常量”名义覆盖常量，也不要把证伪登记册状态改成已解决。若测具输出满足判据，写一条新记录：新假设 H'（形式、适用范围、失效条件），旧记录保持。若不满足，保留证伪判定并停止重估。 
② 判据：
- 样本：已完成交易 outcome='done'，至少 N>=200（或覆盖旧阈值上下各>=30 笔），有实际成交额、冲击成本、日期、标的、ADV/波动。
- 拟合：冲击成本 ~ f(成交额/ADV, 波动, 市场状态) 或分段/阈值回归。重估值得 iff (i) 存在稳定断点/分位，bootstrap by date CI 不跨旧阈值；(ii) holdout（按时间切）新阈值的 MAE/Brier 比旧阈值改善 >=20-30%，且方向一致；(iii) 旧阈值附近样本可复现高冲击/拒单/滑点，而不是被少数异常日驱动。
- 不值得 iff：样本集中在旧阈值一侧、断点 CI 太宽、按日期 bootstrap 后改善消失、残差由市场波动/流动性解释、新值无法解释证伪登记册里的反例。
Commands:
SQL: select trade_id,date,symbol,notional,adv20,vol,impact_bps,outcome from fills where outcome='done' ...
Python: bootstrap by date, segmented regression, holdout.
③ 理由：证伪的是假设，不是数值；新数值只有在构成新假设时才可代替。重估动作本身不会让旧判定失效，因为“假设错”是模型陈述；但如果测具测的是不同假设且通过检验，需要新增记录，旧记录仍成立。 
④ 风险反方：只读测具可能有幸存/选择偏差；实际成交额是结果不是可外生容量；重估可能过拟合近期冲击成本。反方：如果测具能稳定预测 OOS 冲击，不重估是浪费；但不要改状态。

Need mention "假设本身错"失效? Answer: 不会因动作失效；只有出现新证据证明原证伪条件不成立，或新假设覆盖旧范围并重新定义证据，才需要新增/归档，不能直接改旧状态。

Q2:
① 推荐 B。A 不修，C 不作为独立判活条件。 
② 判据：通道活的条件必须包含上游开闸。可证伪写法：定义 U_t = 选股/下单通路是否 open；B_t = 从 U 开启后产生的买入事件数（意图/订单/成交，按写入时刻或含非 pending 状态）。若 U_t=1 且当日/下一交易日 B_t=0，则“记录买入通道正常”被证伪；若 U_t=0，则 B_t=0 不构成证伪，只标记为“因上游关闭不可观测”。若 U_t=1 且 B_t>0，则通道活。查询：
SELECT count(*) FROM buy_events WHERE created_at >= :upstream_open_time AND outcome IN ('pending','filled','rejected');
但 pending 会被清理，所以用 filled/rejected 或审计日志；若只有 pending，需在清理前读。 
③ 理由：现状计数波动由清理 + 上游关闭解释；A 修写入侧没有证据，可能引入新机制；C 的 n_buy>0 在上游关闭时会永久误报。 
④ 风险：B 可能掩盖写入侧真坏了；如果上游开启后 B 仍为0，就应转 A。反方：若急需监控，可把条件写成 read-only 查询，不加自动 gate。

Q3:
① 推荐：接受“多数中性”并停止调 prompt，除非下游窄消费者有可测漏报。 
② 判据：65.2% vs 59.1%, n≈198, diff 6.1pp, se ~4.8pp, 不显著。值得继续 iff 有 gold 标注（事件窗口 CAR/人工）显示非中性 recall 提升 >=10pp 且 precision 不降 >5pp，或下游消费者动作/回测指标 OOS 改善超过噪声。反之，若消费者只对少数非中性触发，且改变 prompt 后触发集合与收益/风险指标无显著差异，接受。 
命令形状：抽 200 条，按 |CAR|(t-1,t+1) 阈值标中性；算混淆矩阵；或对下游触发做 ablation。 
③ 理由：窄消费者 + 统计不显著 + 只有比例无标签；继续调是过拟合。
④ 风险：中性可能是垃圾标签，漏掉真实影响；prompt 对未测类别偏差。反方：若消费者对非中性 precision 敏感，需先量 precision/recall。

Q4:
① 推荐：重切为“同日复权 vs 不复权缺口”的稳健基线残差，而非绝对总行数。 
② 判据形状：
- 对每个交易日 d：gap(d)=count(unadj,d)-count(adj,d)。
- baseline(d)=median(gap(d-60..d-1))（或同 weekday 中位）；mad(d)=MAD。
- 异常 iff gap(d) - baseline(d) > max(300, 5*1.4826*mad) 且 gap(d) > baseline(d)*2；或 excess > 500。 
- 长期 190：gap≈190, excess≈0 => 不报。09-29/09-30：excess≈930 => 报。
SQL/Python shape:
```
df['gap'] = n_unadj - n_adj
base = df['gap'].shift(1).rolling(60, min_periods=20).median()
mad = (df['gap'].shift(1).rolling(60).apply(lambda x: (x-x.median()).abs().median()))
flag = (gap-base > np.maximum(300,5*1.4826*mad)) & (gap > 2*base)
```
Also output excess = gap-base, date, n_unadj,n_adj. 
③ 理由：190 是结构性口径差，不该混入异常阈值；930 是相对基线的新增缺失。 
④ 风险：若整体上市数量增长，gap 基线漂移；需按季节/星期/市场状态。反方：绝对行数可抓表全空；保留最低 n_adj>0 即可作为安全/一致性检查（属于安全例外）。

Need note if adding script is read-only research, not gate.

Q5:
① 推荐：先不叫“对齐”；先定义主键/外键/基数/权威层级。若定义不了，信息不足，不能做。如果必须动，只做 record-only 的引用完整性检查，不做语义合并。 
② 判据/可证伪写法：
定义 F=32因子名，S=6源名，R=32 registry。定义映射：
- key: R.factor_name; R.sources ⊆ S.
- 断言1: set(R.factor_name)==set(F) 且 |R|==|F|。
- 断言2: ∀r∈R, r.sources⊆S；若 S 是完备源集合，则 ∪r.sources=S。
- 断言3: F 中每项至少被一个 R 引用；S 中每项至少被一个 R 引用（若声明为完备）。
“三处一致” = 这些断言通过。不能说 F=S；因子名和源名不同层。命令形状：Python 读 JSON/csv，输出 symmetric difference 和 dangling refs。
③ 理由：语义层级不同，一致性只能在映射 schema 下定义；record-only 边界只能登记引用关系，不能判断源是否适合因子。 
④ 风险：强行一对一会把源名当因子名，制造假一致；反方：若某处是权威，需明确谁是 source of truth。

Q6:
① 推荐：合并已被否，所以选“降级为只读参考、不喂学习层”作为默认。只有通过价值判据才回到保留现状。 
② 判据：做 ablation：同一回测区间/股票池/成本，比较学习层使用新闻特征 vs 不使用（或只读旁路）。保留现状 iff 至少一个决策型消费者在 OOS 上有正增量：例如事件闸触发后的收益/IC/Sharpe 净成本改善，block bootstrap 95% CI >0；且 PIT 时间戳 <= 决策时间，覆盖/延迟可接受，4 类消费者有明确 owner 和查询。若只影响 briefing/COUNT 或指标不显著，降级。 
触发条件可证伪：若连续 60 个交易日，新闻学习特征对订单/组合权重无贡献（增量收益 CI 包含 0），则降级判定成立。 
③ 理由：3300 行增长不等于学习价值；降级不删数据，风险低，保留参考；避免未验证特征传导订单。 
④ 风险：可能丢掉盘中事件的 alpha；反方：若 ablation 证明有效，应保留。合并不做因为互补结论已定。

Need maybe "消费者盘点" includes 4 consumers. We can say event gate is decision consumer; others read-only/reference. If event gate is decision and has value, keep. But we choose downgrade default. Could be challenged. Maybe more nuanced: If the intraday news event gate actually affects orders, then it's a decision consumer; keep only if it passes PIT+ablation. If not, downgrade. That's a conditional decision but decisive default.

Q7:
① (a) 不唯一。建 PIT 表是必要 schema，但真修法是“as-of join + 无未来回退 + 覆盖阈值/缺失处理”。若做不到，缩短回测/换源/不用该字段。 (b) 在稀疏源下，建表不能完全修掉，只是把前视替换为“部分历史 + 缺失回退；若回退快照则仍有前视”。 (c) 生效日前：默认 NaN/unknown，不能接受当前快照；ST 可保守缺失当 ST/排除，并报告影响；或换源。 
② 判据：
- 覆盖率：对回测每个股票-日，能取到 effective_date<=d 的历史记录比例 ≥ 阈值（例如 industry ≥95%，ST ≥95%）。若低于阈值，不能声称 PIT 修复。
- 前视泄漏率：fallback_to_snapshot 比例 =0（若目标是严格 PIT）；若 >0，明确残余前视。
- 结果敏感性：missing_as_unknown vs missing_as_conservative vs 原始快照，回测指标差异。若差异大且无 PIT 数据，判信息不足。
Commands:
SQL:
```
SELECT d.date, d.symbol,
       (SELECT effective_date FROM industry_pit p
        WHERE p.symbol=d.symbol AND p.effective_date<=d.date
        ORDER BY p.effective_date DESC LIMIT 1) AS pit_date
FROM backtest_universe d;
```
统计 pit_date is null by year.
ST: 用日线涨跌停幅度推断 ST? Or check name history if available:
```
SELECT date, symbol, name FROM daily_name_history ...
```
If only current, no.
③ 理由：PIT 要求每个决策时点只用当时可知信息；外部源稀疏+快照回退违反。 
④ 风险：NaN 会减少样本/改变中性化含义；把未知当 ST 有保守偏差。反方：若缺失随机且占比小，快照回退影响可忽略，但需量化。

Need answer (a) "建表是不是唯一真修法?" We can say for the code architecture, yes you need a table/join keyed by effective date to implement PIT, but building alone is not sufficient. However "换列/加 flag" from current snapshot is not PIT. If no table, you can use wide daily snapshot table too; it's still a PIT table semantically. So "建一张带生效日的历史表" is the minimal correct schema. But not unique if you already have daily snapshots. The true fix is PIT data. Need phrase.

Q8:
① 推荐：选 (b) 旁路/池后加权过滤，暂不并入信号池同权。 
② 判据：进池 iff 名单在每次调仓时 t 之前可得（timestamp<=t），可复现（模型/提示/种子/原始公告版本固定），覆盖稳定，OOS 独立预测力：Rank IC > 0 且 block bootstrap CI >0；对既有信号回归后残差 IC >0；加入组合后净成本 Sharpe/回撤改善优于旁路。否则旁路。旁路判据：只作为 after-pool tilt/filter，固定规则、固定权重，ablation 对比无名单组合；若它只改变少数订单且无法证明增量，则不进入订单。 
命令形状：
```
for date in rebalance_dates:
  join list on date<=t with forward returns t+1..t+h
  compute rank_ic, residual_ic after existing signals
  portfolio = base_weights; if bypass: w' = f(w, list); compare OOS net metrics
```
③ 理由：LLM 名单 opaque、可能非 PIT、尺度不可比；同权入池会污染组合并与订单耦合太深。旁路可隔离、可回滚。 
④ 风险：旁路可能错失正交 alpha；若名单已通过 PIT+OOS+残差 IC，同权入池可能更简洁。反方：同权入池可能让 LLM 噪声被风险模型稀释，但也会产生不可解释暴露。

Need ensure each has ①②③④. We can structure. Use Chinese. Need mention "信息不足" where applicable: Q5 if no authority/key; Q7 if coverage unknown; Q3 if no gold; Q6 if no ablation; Q1 if sample insufficient. But user asked don't give "应该进一步评估"; we can say "信息不足，需要先量 X" with command shape. We can embed in判据. Need not overdo.

Need maybe address mechanism freeze in each? For Q1: read-only测具 not新增守门. Q2: C would be gate? We reject. Q4: script read-only. Q7: building table might be new automation? But Q7 asks if build PIT table; that's a data infrastructure change. Under freeze, is it allowed? It might be "可复现的任务阻塞" because lookahead blocks backtest validity. We can say if建表，属于修复数据一致性/阻塞，允许；但不要加自动校验. Q8: bypass affects orders, but simulation only; no live. Need note.

Need also "只增不改记录表" for Q1/Q2 maybe. For Q1, do not modify old status char; append new record. For Q2, B maybe document condition not new status. For Q5, don't rewrite lists. For Q7, building table is new table, not modifying record table.

Let's refine Q1 with more concrete判据. Suppose capacity threshold constant is C. Test rig estimates C_hat from actual fills. The falsification registry says "the hypothesis itself is wrong". We need decide if re-estimate. We can define hypothesis H: "For orders above C, impact/cost exceeds acceptable / capacity limit". If H is wrong, no C can fix. The test rig can estimate an alternative value under H'? Need criteria:
- Re-estimate worth if the test rig can estimate a dose-response function and show there is a level/region where impact changes; if the function is continuous and no threshold, then replacing C with C_hat is not justified. In that case the false assumption remains and re-estimation is not worth.
- If the test rig shows a stable threshold at C' (e.g., segmented regression breakpoint) and C' is in sample, then it supports a new hypothesis "capacity threshold exists at C' under condition X", not the old one. Worth to record new H'.
- If test rig shows no threshold (e.g., impact increases smoothly with size), then "capacity threshold" assumption remains false; don't re-estimate.
This is good. Need mention "假设本身错" does not expire; only if the old falsification's counterexamples are reclassified by new hypothesis and no longer counterexamples. But action doesn't invalidate.

Q2: Need define counts 0→5→1→1 three口径. The cleanup deletes pending. Upstream closed. So B. Need "触发条件可证伪写法": Let U be upstream path open. Let E be buy event row created while U open. The channel is alive if E>0 within T after U open or first buy signal. If U open and E=0 for T, then channel dead. If U closed, no judgment. We can say n_buy>0 alone is not valid because when U=0, n_buy=0 is expected. The trigger condition for non-empty: "当选股/下单通路 open 且产生至少 1 个买入意图后的 1 个交易日内，buy_events 中 created_at >= 意图时间 且 outcome in ('filled','rejected') 的记录数 >0；否则记录买入通道不满足非空条件。" But pending cleanup: if filled/rejected absent, maybe pending existed then deleted. Need audit log. If no audit, measure immediately before cleanup? No automation. Could query `buy_events` with `outcome='pending'` before cleanup. But cleanup routine deletes; maybe scheduled. We can say trigger must be evaluated at write-time or include a non-deleted status. If only pending and cleanup deletes, channel cannot be judged after the fact; need audit log? But adding audit log might be mechanism? It's a data consistency fix? Hmm. The question asks if choose B/C. B says accept and写明 what conditions it will non-empty. We can write condition without adding. 
Maybe: "通道非空条件：上游开闸后，任何一次买入信号/订单被写入时，在清理例程运行前，`SELECT COUNT(*) FROM buy_events WHERE outcome='pending' AND created_at>=signal_time` >0。若只能在清理后查，则用 `outcome IN ('filled','rejected')`；若两种都查不到，不能证明写入侧坏，只能说明记录不可追溯。" This is good.

Q3: Statistical calculation. n≈198. p1=0.652, p2=0.591. Difference = 0.061. SE for p1 = sqrt(0.652*0.348/198)=sqrt(0.2269/198=0.001146)=0.03385. p2 SE = sqrt(0.591*0.409/198)=sqrt(0.2417/198=0.001221)=0.03494. SE diff = sqrt(0.001146+0.001221)=sqrt(0.002367)=0.04865. z=1.25. 95% CI diff [-0.034,0.156]. Not significant. So accept. Need maybe if n differs? They said 65.2%→59.1% (n≈198). Assume n same. Good.

Q4: Need maybe specify threshold constants. We can write:
```
gap_d = n_unadj_d - n_adj_d
base_d = median(gap_{d-60..d-1})
mad_d = 1.4826 * median(|gap_i - base_d|)
excess_d = gap_d - base_d
flag_new = excess_d > max(500, 5*mad_d)
flag_baseline = abs(excess_d) <= max(300, 3*mad_d)
```
If 09-29/09-30 excess≈930, flag. Long-term 190 excess≈0, no. If the recent days total gap ≈1120, excess ≈930. If total gap is 930 while baseline 190, excess=740. Still >500. Good.
Need maybe if "另缺约930" means gap=190+930=1120. We can say if "另缺" means total gap=1120, excess=930; if total gap=930, excess=740, still flag with >500. If not, adjust threshold 500. Good.

Q5: Need maybe "可复跑命令形状" with Python:
```
F = set(load_factor_names()); S = set(load_source_names()); R = load_json()
assert len(R)==32
assert set(r['factor'] for r in R)==F
assert all(set(r.get('sources',[])) <= S for r in R)
if declared_complete_sources: assert union(sources)==S
```
If not defined, cannot run. "信息不足，需要先量 X": need量 authority and cardinality. Command shape to dump:
```
python -c "import json; R=json.load(open('registry.json')); print(len(R), sorted({r['factor']...}))"
```
But they already know 32. Need define.

Q6: Maybe need mention "消费者盘点 4 类" if one is memory COUNT, one briefing scrape, one keyword/sentiment extraction, one intraday event gate. We can classify decision vs reference. The intraday event gate may affect orders. The keyword/sentiment rule extraction may feed learning. Briefing scrape maybe read-only. COUNT is monitoring. To keep feeding learning, need at least one decision consumer with value. If not, downgrade. We can choose downgrade. Need trigger condition for non-empty? Not needed. But user asks判据. We'll give ablation.

Q7: Need maybe answer "建表是不是唯一真修法?" We can say:
- 对于行业：要修前视，必须有 as-of PIT 维表或每日快照；建表是唯一能正确表达 PIT 的 schema。换列/加 flag 若仍来自当前快照，不修。
- 对于 ST：除了 PIT 表，还可从历史涨跌停限制/公告重建 ST flag；若不可得，不能用当前 name LIKE。 
So "唯一" depends on source. If no source, no真修法，只能改研究设计。
Need (b) coverage sparse: building table only partial. Need quantify:
```
coverage_by_year = stock_days_with_pit / stock_days
fallback_rate = stock_days_with_pit_date < d / total
```
If fallback_rate >0, residual lookahead. If coverage <95%, cannot claim fixed.
(c) as-of before effective: 
- Strict PIT: NaN/unknown. For industry neutralization: assign "UNKNOWN" bucket and do not neutralize? Or exclude stock-days. For ST: if missing, conservative "exclude" (treat as ST) or "include as not ST" would be lookahead? Actually if unknown, treating as ST excludes, conservative. But if ST rule is to avoid ST, excluding unknown may reduce universe but no future info. If rule is to include non-ST, treating unknown as ST excludes. If missing as not ST could include future ST, not lookahead? Wait using "not ST" when unknown is an assumption, not future info. But if current snapshot says not ST and historical was ST, using current not ST is lookahead. If we set unknown as not ST, we're not using current, just assuming not ST. That may be wrong but not lookahead. However for ST avoidance, assuming not ST would include historically ST stocks, which is not lookahead but violates strategy rule? Actually if at time t you don't know it's ST, but in reality it was ST; if you include it, you're simulating a trade in ST stock you might have avoided if you knew. But if you didn't have data, you wouldn't know. It's not lookahead, it's missing data. For conservative backtest, treat unknown as ST/exclude. 
Need criteria: choose NaN if downstream can handle; conservative if must have binary; never fallback to current snapshot. Also run sensitivity.

Q8: Need maybe mention LLM list could be generated after seeing returns? If it's generated using an LLM with knowledge cutoff? For backtest, if you ask LLM today to pick stocks for past dates, it may leak future. If you use historical generated lists stored at time, PIT. Need criteria. Bypass if no PIT. Since decision transmits to orders, need strict. 
Maybe recommendation: (b) bypass, and even then only in simulation if PIT and ablation pass. If no PIT, don't touch orders at all. But user says simulation only, no live. Still orders in sim. 
Need judge: 
- If list is PIT, reproducible, has OOS residual alpha, then (a) can be justified as a signal with weight. But not same weight; weight by covariance/IC. 
- If not, (b) as overlay/filter, not in pool. 
- If no PIT, neither; use only as research note. But options only (a)/(b). We can say choose (b) and if PIT fails, bypass must not reach orders. 
Need risk: LLM list may be overfit to current narratives; bypass may still transmit orders, so require fixed rule.

Need maybe include a final summary table? Could be nice. But user asked逐条. We can just answer.

Need ensure not violate "不新增守门机制、不新增自动化、不生成新的待办条目". Our answers should avoid saying add automated check. We can say "只读脚本/人工判据，不接入守门". If Q4 asks "判据口径重切", it's a data quality criterion. Is that a new gate? It might be a new automated check. Under freeze, adding new check is not allowed unless blocked/safety. Data completeness issue is data consistency? Recent missing 930 might be data consistency accident. Could be allowed. We can note "如果只是研究脚本，不是生产守门，不算新增守门；若要接入生产告警，需按数据一致性事故解冻". Good.

Need maybe use "可复跑" commands. We can include SQL/Python snippets. Not too long but enough.

Let's draft.

Detailed Q1:

① 推荐：用只读测具；但输出只作为“新假设证据”，不覆盖旧常量、不改旧状态格。若判据通过，追加一条新记录：新假设/适用范围/失效条件；否则保留“假设错”。
② 判据:
- 数据: N>=200, 覆盖旧阈值上下.
- 拟合: impact_bps ~ size/adv + vol + market; segmented regression. 值得 iff: breakpoint CI excludes old C; OOS by date MAE improves >=20%; bootstrap by date 95% CI of improvement >0; old C's counterexamples no longer counterexamples under new hypothesis.
- 不该: no breakpoint; CI wide; improvement disappears OOS; only few days; old counterexamples remain.
Commands:
```
SELECT ... FROM fills WHERE outcome='done' AND date BETWEEN ...
```
Python:
```
for b in bootstrap_dates: fit piecewise; store breakpoint, mae
```
③ 理由...
④ 风险...

Q2:
① B.
② Trigger:
```
U_t = upstream_buy_path_open
E_t = count(buy_events where created_at>=U_open_time and outcome in ('pending','filled','rejected'))
非空条件：U_t=1 且触发过至少一次买入意图后 T=1 交易日内 E_t>0。
证伪：U_t=1 且 E_t=0 连续 T 日（或一个买入意图后1日）=> 记录买入通道失效。
U_t=0 => E_t=0 不可证伪。
```
If pending deleted:
```
SELECT count(*) FROM buy_events WHERE outcome IN ('filled','rejected') AND created_at>=:open;
```
or audit before cleanup.
③ reason...
④ risk...

Q3:
① 接受，停调 prompt.
② 判据: statistical not significant; if no gold, accept. Reopen if downstream ablation...
Commands.
③ reason...
④ risk...

Q4:
① 重切为 gap 残差.
② 口径:
```
gap_d = n_unadj_d - n_adj_d
base_d = median(gap_{d-60..d-1})
mad_d = 1.4826*median(|gap_i-base_d|)
excess_d = gap_d - base_d
flag = excess_d > max(500, 5*mad_d)
```
Long-term 190 excess~0; 09-29/09-30 excess~930 flagged. Also include n_adj>0 safety.
Commands.
③ reason...
④ risk...

Q5:
① 先定义映射 schema; 不叫对齐; 若定义不了，信息不足.
② 定义 F,S,R; assertions; "三处一致" = set(R.factor)==F and all sources⊆S and if S完备 union=R sources. Not F=S.
Commands.
③ reason...
④ risk...

Q6:
① 降级为只读参考，不喂学习层。合并已否。
② 判据: ablation. 保留 iff OOS incremental >0 CI; PIT; owner. 降级 if no decision consumer improvement, or only COUNT/briefing. Trigger: 60日无增量=>降级.
Commands: compare backtest with news features vs without; block bootstrap.
③ reason...
④ risk...

Q7:
① (a) 建表不是唯一但必要 schema; 真修法是 PIT as-of + no fallback. (b) sparse => partial, fallback snapshot still lookahead. (c) before effective: NaN/unknown or exclude/conservative, not current snapshot; or换源.
② 判据: coverage >=95% and fallback=0 for strict; else cannot claim. Commands SQL as-of coverage.
③ reason...
④ risk...

Q8:
① 选 (b) 旁路. 
② 进池判据: PIT, reproducible, OOS IC, residual IC, net improvement. If pass, (a) with estimated weight not same weight. Otherwise bypass only; if no PIT, not to orders.
Commands.
③ reason...
④ risk...

Need maybe mention "订单传导" in Q8: Because transmits to orders, require pre-registered rule and kill switch? But no new automation. Hmm.

Need maybe include "信息不足" for Q1 sample? We can say if N<200 or no impact cost variation, info insufficient, first量. But we still recommend.

Need maybe include "机制冻结" in Q4 Q7: "这些是研究脚本/数据修复，不新增守门；若接入生产告警需按数据一致性事故." Good.

Let's ensure no "应该进一步评估" phrasing. We can say "判据如下；不满足就不做". That's fine.

Need maybe use Chinese punctuation. The final answer should be not overly long but detailed. Desired oververbosity 5. Given 8 questions, maybe around 4000-6000 Chinese chars. We can keep bullets concise.

Let's write final. Use headings. Ensure each Q has ①-④. Use code blocks for commands. Avoid too much fluff.

Potential issue: Q4 "约 2230 行" and "约 6890 行" branches. Maybe our gap criterion ignores original branches. We can mention "不要再用 2230/6890 作为主判据；若保留，只作粗 sanity，如 n_adj>0 且 n_unadj>0." Good.

Q5: "三处一致" if semantic levels differ, maybe define relation "R.factor ∈ F" and "R.source ∈ S". Need if factor name set has evidence strings, maybe evidence strings reference source? The question says factor name集合（32项，带证据字符串）; data source name集合（6项）; JSON登记簿（32项因子）. So F has evidence strings, S source names. R factors. We can define R.sources? If JSON registry may not have sources? We don't know. We can say before align must define whether R has source field; if not, no mapping. Need "信息不足，需要先量 X" if registry schema unknown. Command shape: dump keys of JSON:
```
python -c "import json; R=json.load(open('reg.json')); print(sorted(R[0].keys()))"
```
But maybe too much. We can include.

Q6: "已完成消费者盘点... 4 类消费者" The intraday event gate could be decision consumer. If it actually affects orders, ablation. Our default downgrade may be too aggressive if event gate works. But we can phrase: "选降级，除非盘中事件闸能通过 ablation；不能仅因3300行保留." That's decisive conditional.

Q7: Need answer (a) "建表是不是唯一真修法?" Maybe say "在现有两候选里，是的，建 PIT 表是唯一可能正确的方向；但建表本身不是充分真修法。换列/加 flag 若仍取当前快照，不是修法。" This addresses. But then (b) says sparse => not enough. Good.

Need maybe mention "ST 用 name LIKE '%ST%'" current snapshot. If build historical table, need effective date. If external source only 7/11 from 2021, for 10-year backtest coverage low. So cannot fix fully. If strict PIT, use only 2021+ for 7 stocks? But universe incomplete. Better: change research design: restrict to covered universe/period, or mark missing. For ST, maybe use daily price limit as PIT proxy. We can mention as alternative source but not required.

Let's craft final text.

Need maintain "①推薦選項" etc. We'll write in Chinese.

Let's start final.
