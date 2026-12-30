# 外部顾问答复 · domain=research · provider=deepseek · model=deepseek-v4-flash · 2026-12-16

> ⚠ 触发：外部顾问咨询（五步流程第 4 步）。⚠ 结论**未落地** —— 本页只是提问与答复，动作另记。

## 我的提问（全文）

> # 顾问复核：校准包/κ-α/DB覆盖（2026-12-16）
> 
> 请直接挑错，最多 6 条，能短则短。只依据下文，不足答未核。
> 
> 我们做了：
> 1. 30 题人工校准包（5层×6：normal/paraphrase/counterfactual/missing_refusal/cross2026），与冻结135盲测按(stock,date)和prompt_sha零重叠；A/B模型输出尚未生成，模板空；标注指南：人工双盲、PGRS 5项0-4、标签A胜/B胜/平、双人+仲裁；人工间 Krippendorff alpha(nominal)≥0.70；LLM judge vs 仲裁 κ≥0.60、macro-F1≥0.70、acc≥0.75。
> 2. 提示词沿用现有 `R.pit_pack`（raw close默认；PE/PB用 qfq 表的 raw/qfq 比例近似；as-of复权因子未证）；已标 pit_note「非PIT-clean训练数据」。
> 3. 计算脚本 `_mc4_judge_kappa.py` 实现 Cohen κ、Krippendorff alpha nominal（coincidence矩阵，Do/De）、macro-F1/acc/混淆矩阵；selftest含已知平衡8/10一致例子 alpha≈0.62。
> 4. 本地DB审计（stock_daily 13.1M 2016-2026、finance_pit 760k 2005-2026-08、money_flow 11.7M、analyst_rating 942k；finance_pit 600519/000858 2023只有Q1-Q3无年报；stock_daily_qfq_adj仅2026-11起）；当前v3语料仍 horizon20 20/5题。
> 
> 问题：
> A. 校准包/指南/κ-α设计有没有会污染主评测、让α失真或让judge校准无效的错误？
> B. 校准 prompts 用未完全PIT-clean的 pit_pack（PE/PB近似）是否可接受？应隔离/重新生成/只作judge校准不用于PIT评分？
> C. 30题每层6、类别A/B/平，人工α≥0.70与judge κ≥0.60+macroF1≥0.70+acc≥0.75是否有逻辑/统计问题？类别不平衡/平局过多怎么办？
> D. DB覆盖审计的horizon近似上界有什么误读风险？扩多horizon语料最小可行步骤是什么（不伪造覆盖）？
> E. 还漏哪些必须写进指南/预注册的细节？

---

## 顾问答复

1. **【A 时序/盲法】** A/B 输出未生成、模板空，现在谈不上人工双盲与仲裁；且只按 `(stock,date)+prompt_sha` 去重不防近重复/同事件泄漏。应先冻结模型版本、prompt、生成参数和 A/B 随机顺序，生成后再做题目随机化、近重复审计、双标与仲裁。

2. **【A judge 校准】** 30 题同时做人工 α 和 LLM judge 校验；若用同 30 题调 judge prompt/阈值再报 κ、macro-F1，就是同集自验，校准无效。judge 规则须先锁定；30 题只能报校准结果及 CI，另留独立验证集，或明确“不调参、只校准”。是否已有独立验证集：未核。

3. **【B PIT】** PE/PB 用 qfq 的 raw/qfq 比例近似、as-of 复权因子未证，且 `stock_daily_qfq_adj` 仅 2026-11 起，不能算 PIT-clean。必须隔离/重生成；非 PIT 包最多作非 PIT 压力测试，不可作 PIT 主评分，也不应作 PIT judge 最终验收依据；若作 judge 校准须单独分层且注明不可迁移。

4. **【C 统计】** 30 题、5 层每层 6、3 类标签，不足以稳定验收 α≥0.70、κ≥0.60+macro-F1≥0.70+acc≥0.75；平局/拒答集中会抬高 acc、压低 κ/macro-F1，稀类 F1 可无定义或为 0。须报混淆矩阵、每类 support、95%CI，预锁唯一主指标与最小每类样本；平局单列并扩样/分层扩样，不能只看全局阈值。

5. **【D DB/horizon】** 全局日期上界不等于逐 `(stock,date,horizon)` 覆盖；`finance_pit` 缺年报已反证。horizon20 要同时核 prompt 日 as-of 特征可得性与之后 20 交易日标签可得性（停牌/ST/退市、复权、披露滞后）；2026-08 后、2026-11 前不能外推。最小步骤：冻结 horizon 定义→逐股逐日算资格和未来窗口→只留特征+标签完整项→按 horizon/层报计数与排除原因→缺财务走 missing/refusal、不补填；各 horizon 独立抽样并去重，不伪造覆盖。

6. **【E 预注册】** 文中未给：PGRS 五项 0–4 锚点、missing_refusal 判据、平局定义、A/B 顺序随机与封装、模型/judge prompt 版本、仲裁/排除/重标规则、近重复与 cross2026 时点泄漏规则、多 horizon 分层多重比较、阈值与 CI 事前锁定。缺这些就不可复现且易事后调参。
