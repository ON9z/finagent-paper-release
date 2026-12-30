# DeepSeek 咨询（2026-10-12）MC-4 第五十一轮：三条杠杆全失败 + 「只按工具名匹配」实测之后，下一根训练杠杆的唯一形状

> ⚠ 触发：用户长期授权「蒸馏、训练模型一定要做、一定要成功、长期做且不断进步（利用一切手段进行研究、我全部同意、无需询问）」；本轮 = §16–§21 收官（v3/v4/v4u/v5 全测 + §19 名字匹配机制）之后，**要裁训练侧的唯一形状**（决策五步第 4 步）。
> ⚠ 第 50 轮顾问裁的「合并两工具」已被本项目**裁决为否**（§21）⇒ 本轮**只问训练侧**。
> ⚠ 结论**未落地** —— 本页只是提问与答复，落地另记。

- 时间：2026-10-12 11:45:56
- 模型：deepseek-flash
- 顾问回复 finish_reason=stop，2360 字符

---

## Q1 唯一目标类：A（工具名混淆，归 `tool_call`）

**判据公式**：一次训练臂记为 `K=1`。靶 `j` 的宏平均期望增益：
\[
E_j=\frac{1}{4}\sum_{c\in\{tool\_call,classify,extract,format\}}
\frac{F_{c,j}}{N_c}\cdot \frac{p_j}{K_j}
\]
字段：`F_{c,j}`=cf7 后 20 行残败中属靶 `j` 且可被该靶修复的行数；`N_c`=该类 cf7 评测总行数；`p_j`=历史直接探针修复率；`K_j`=训练臂数。`extract/format` 已钉 100%，`F=0`。

代入可冻结值：
- A：`F_tool,A=5`（`iwencai_news` 5 行，争议 1 剔除），`p_A=1.0`，因换名探针 `search_news→news_feed` 后 `iwencai` 5/5。
- B：`F_tool,B=7`，但 cf7 题面从句已把 `related_limit/news_limit/news_days` 大幅搬动，训练边际小，`p_B≈0.2`。
- C：`F_classify,C=5`，无机制探针，`p_C≈0.2`。
- D：`F_tool,D=2`，`p_D≈0.2`。

同属 `tool_call` 时 `N_tool` 抵消：`A:5×1.0=5`，`B:7×0.2=1.4`，`D:2×0.2=0.4`；C 至多 `5×0.2=1.0`。故唯一靶 = **A**。

---

## Q2 唯一训练干预：选 **(B) 最小对课程**

**落地形状**：新臂 `v6`，从零重训，全新 QLoRA adapter。  
语料 = `v3` 原 800 行逐字保留 + `minpair_news_120`，总 920 行。  
`minpair_news_120` = 60 对最小对：12 个新闻族骨架 × 5 个新措辞 × 2 极。

骨架：`个股新闻 / 宏观新闻 / 行业新闻 / 财报新闻 / 政策新闻 / 突发新闻 / 研报新闻 / 问财新闻 / 财经快讯 / 公司公告新闻 / 市场情绪新闻 / 舆情新闻`。  
每对只翻“问财”线索位，其余 token 尽量对齐：
- 正例：含“问财”∧新闻意图，金标 `search_iwencai(channel='news', query='<标的>')`
- 负例：同骨架删“问财”，金标 `search_news(query='<标的>')`

训练格式保留完整 tool schema，候选必须同时含 `search_news` 与 `search_iwencai`，**不删竞争名**。  
超参：`r16/α32/dropout0.05/seq1024/lr1e-4/epochs=3/grad_accum=16/max_steps=150`，4 seed。  
评测尺：`cf4…cf7` 逐字冻结，`cf7` 题面不动，WIN 阈值仍宏平均 `+1.5pp`。  
**不动评测尺**。

---

## Q3 分开两句的探针：一个数 + 一个对照

取 `iwencai_news` 5 行，固定候选 schema 不变，跑两版：
- `p^+`：保留“问财”
- `p^-`：删除“问财”，其余最小改动

指标：
\[
\Delta_{iw}=\frac{1}{5}\sum_{i=1}^5 \mathbf{1}[\text{pred}(p^+_i)=search\_iwencai]
-\frac{1}{5}\sum_{i=1}^5 \mathbf{1}[\text{pred}(p^-_i)=search\_iwencai]
\]

**预测值**：
- 若“学会用问财线索”为真：`p^+` → `search_iwencai` **5/5**；`p^-` → `search_news` **5/5**；\(\Delta_{iw}=1.0\)。
- 若“只是候选名有没有 news”为真：`p^+` 和 `p^-` 都 → `search_news` **5/5**；`p^+` 的 `search_iwencai` **0/5**；\(\Delta_{iw}=0.0\)。
- 当前底模预测：`p^+` **0/5**，`p^-` **0/5**，\(\Delta_{iw}=0.0\)。

---

## Q4 唯一下一步 + `stop_when`

**下一步动作**：跑 `v6`，即 Q2 的最小对课程从零重训臂，4 seed，完整评 `cf4…cf7`，解析字段 `tool_name/channel/query`。

**`stop_when(v6)` 命中任一即停 v6 线，不追加最小对或描述语料，保留 v3**：
1. `mean_{4seed} Δ_macro(cf5..cf7) ≤ +0.50pp`，或 95% bootstrap CI 下界 ≤ 0；
2. Q3 探针 \(\Delta_{iw} ≤ +2/5\)；
3. 双向夹逼净增 `fix_iwencai - regress_search_news ≤ 0`；
4. 最后 20 步 `train_loss` 不降且 `grad_norm < 0.05`。

若同时满足 `mean Δ_macro ≥ +1.5pp` 且 \(\Delta_{iw} ≥ +4/5\) 且 `search_news` 回退 ≤ `1/15`，停止调参，冻结 `v6` 为新基线。
