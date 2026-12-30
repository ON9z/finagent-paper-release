# 顾问答复 · 尺子的「族」与混杂实验（DeepSeek）

> ⚠ 问题正文 = `logs/tmp/_mc4/_advisor_ask_ruler_axis_20261023.md`（整份发送，单一事实源）。
> ⚠ 本页**只是提问与答复** —— 落地另记，⛔ 不改任何预注册判据。

- 时间：2026-10-23 00:41:58
- 模型：deepseek-flash
- 顾问回复 finish_reason=stop，3901 字符

---

【唯一结论总览】  
- Q1：C1 把 `pair` 当成了目标，错。守的不是 `pair`，是部署态下**配对可判性**：`n_d=b+c` 与 McNemar 精确 p。  
- Q2：不要用 v5 整体判“训练不识别”。用 **v2/P1 过滤后作 H（留出）**，用 **v5 的 6 个泄漏簇 + AN 同簇扩题作 T（训练同分布）**，跑 2×2 配对；门控不达标一律写 `UNDECIDABLE`。  
- Q3：CPU 立刻做**题级泄漏×可估性台账并冻结白名单与 AN 哈希**。不是写规划。

---

## 先指出你前提里的三处问题

1. **C1 归纳过强**：v4 只证明“加 `exec_check` 在同题面上 0 新信息”；v5 只证明“在老师 237/240 的判决上，换行业不改变判决”。这不能推出“所有新尺必须加 `pair`”。反例形状：你加 10 个新 `pair`，但每族老师 100% 或学生 0%，判决信息仍为 0；反之同一个 `P1` 把题量从 184 扩到 1840，`n_d` 上升、CI 收窄，边际信息 >0。

2. **B2 的“全部 100% ⇒ 唯一有余量是 P1”不成立**：每族只有 4–12 题，100% 的 Clopper-Pearson 95% 下限很宽。4/4 的下限约 0.398；12/12 约 0.735。要断言真实正确率 >0.8，全对至少约 17 题；>0.9 至少约 35 题。现有 4–12 题不够判“无余量”。

3. **C3 把题级泄漏说成簇级泄漏**：B4 已给逐字相同是 10 题/240。若 6 个簇每簇约 15 题，簇级剔除会扔掉约 90 题，其中约 80 题可能干净。正确做法是**题级白名单**，不是 6 簇/10 簇二分。除非你能证明同簇非逐字题也同模板同目标，否则 C3 会严重损失功效。

---

## Q1：`pair` 是不是该守的线？

**【唯一结论】** 不是。`pair` 是构念覆盖标签，不是判决信息。C1 应降级为“`pair` 多样性是必要不充分”，硬规则改为：**新卷必须使部署态配对表的 `n_d=b+c≥5`，且单侧 McNemar 精确 p≤0.05 才可判“学生超过”；否则写 `UNDECIDABLE`。**

**可复算判据**  
对候选卷 C，部署态同提示、同 `max_tokens`、3 票多数，得每题 `y_t,j`（老师对/错）与 `y_s,j`（学生对/错）：

\[
b=\#\{j:y_{t,j}=0,y_{s,j}=1\},\quad
c=\#\{j:y_{t,j}=1,y_{s,j}=0\},\quad
n_d=b+c
\]

单侧精确 p：

\[
p=\sum_{k=b}^{n_d}\binom{n_d}{k}0.5^{n_d}
\]

判决：
- `n_d≥5` 且 `p≤0.05` 且 `b>c`：判“学生超过老师”；
- `n_d≥5` 且 `p>0.05`：判“未检出超过”；
- `n_d<5`：判 `UNDECIDABLE`，⛔ 不能写“无差”。

阈值 5 可复算：`n_d=5` 且 5 票全偏向学生时二项单侧 p=0.03125；`n_d=4` 全偏向时 p=0.0625。

**这个判据会双向骗你，必须同时报字段**
- 假阴性方向：`n_d` 小（两臂都饱和或都地板）会骗你“无差”，实际是“没量到”；
- 假阳性方向：`n_d` 大但 `b≈c`（题目噪声大）会骗你“有信息”，实际无系统差。

所以台账里必须同时有：`b,c,n_d,p, n_{t=1}, n_{s=1}, n_{t=0}, n_{s=0}`。只看 `pair` 种类数或只看 Δ 都会被骗。

---

## Q2：行序消融的替代车

**【唯一结论】** 不要用 v5 整体。用 **`hard_ruler_v2/P1_行业成分`（184 题，老师无规则 53.3%，先按 Q3 白名单剔除与 AN 逐字相同题）作 H**；用 **`hard_ruler_v5` 的 6 个泄漏簇的 10 题 + `alias_ladder_corpus/AN` 中同 `pair/sub_axis/行业` 扩到每簇 ≥30 题作 T**。跑 L0/L31 两臂，按条件 T/H 做配对 McNemar；门控不达标写 `UNDECIDABLE`。

**为什么不用 v5 干净簇作 H**：v5 的 10 个干净簇是训练没教过的行业，正是“两臂都接近 0”的地板混杂源。v2/P1 是现成族里老师唯一有明显余量的族，更适合做 H 候选；但学生两臂是否有余量必须跑后门控，不能预设。

**判据式**  
条件 `c∈{T,H}`，臂 `L0/L31`，题 `j` 的配对差：

\[
d_{c,j}=y_{L0,c,j}-y_{L31,c,j}\in\{-1,0,1\}
\]

\[
b_c=\#\{d=1\},\quad c_c=\#\{d=-1\},\quad n_{d,c}=b_c+c_c
\]

\[
\Delta_c=\frac{b_c-c_c}{N_c}
\]

`D=Δ_T-Δ_H`。用簇级 bootstrap 重采样簇，取 `D` 与 `Δ_H` 的 95% CI。

**门控（不满足即 `UNDECIDABLE`）**
- 每个条件池化后 `n_d,c≥15`，且至少一个簇 `n_d,c,k≥5`；
- 两臂正确率 `p_L0,c,p_L31,c∈[0.2,0.8]`；造卷目标可用 30–70%，但判决门控用 [0.2,0.8]；
- 若 `max(p_L0,H,p_L31,H)` 的 95% CI 上限 <0.2，报“两臂都不会”，⛔ 不叫“训练不识别”。

**判决阈值 δ=0.05**
- 过拟合：`D` 的 95% CI 下限 >δ，且 `Δ_H` 的 CI 下限 <δ；
- 能力差：`Δ_H` 的 95% CI 下限 >δ，且 `D` 的 CI 含 0；
- 训练不识别：`|Δ_H|` 的 95% CI 上限 <δ，且两臂 `p∈[0.3,0.7]`，且 `n_d,H≥15`；
- 其余一律 `UNDECIDABLE`。

这样 `Δ≈0` 被拆成四种可报状态：两臂都会但无差、两臂都不会、真无差、没量到。⛔ 不允许把后两者写成“训练不识别”。

---

## Q3：GPU 被占 21 小时，CPU 唯一最该做完的一件事

**【唯一结论】** 立刻生成并冻结 **`audit/decision_ledger.csv` + `audit/clean_ids.json` + `audit/AN_corpus.sha256`**：对 v1–v5 所有卷 × 当前 AN 语料做**题级逐字泄漏矩阵**，并按已有老师/学生日志算每卷每簇的 `b,c,n_d,p` 与 `estimable` 标记。这样后续判决只跑白名单，且“判不了”有字段。

**具体命令形状**
```bash
sha256sum alias_ladder_corpus/AN/* > audit/AN_corpus.sha256

python audit/leakage_estimability.py \
  --corpus alias_ladder_corpus/AN \
  --rulers 'logs/tmp/_mc4/hard_ruler_v*/tasks.jsonl' \
  --teacher-logs 'logs/tmp/_mc4/hard_ruler_v*/deepseek-flash_teacher.json' \
  --student-logs 'logs/tmp/_mc4/hard_ruler_v*/student_*.json' \
  --out audit/decision_ledger.csv
```

**规范化与泄漏字段**  
`norm_input = sha256(NFKC(input).strip())`；  
`in_AN=1` 当且仅当 `norm_input` 命中 AN 的 `norm_input` 集合，同时记录 `target_industry_match`。

**`decision_ledger.csv` 必含字段**
`ruler,task_id,cluster,sub_axis,target_industry,norm_sha,in_AN,target_match,teacher_votes,teacher_correct,student_L0_correct,student_L31_correct,b,c,n_d,mcnemar_p,p_t,p_s,estimable`

**标记规则**
- `in_AN=1`：从主判决剔除，只作训练识别/过拟合证据；
- `estimable=1` 当且仅当 `n_d≥5` 且 `0.1≤p_t≤0.9` 且 `0.1≤p_s≤0.9`；
- 否则 `estimable=0`，汇总时必须输出 `UNDECIDABLE`，⛔ 不能并入“通过/未通过”。

这件事做完后，Q1 的 `n_d`、Q2 的 T/H 门控、C3 的题级白名单都有同一套可复算字段，不用等 GPU。
