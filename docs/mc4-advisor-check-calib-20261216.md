# 顾问复核：校准包/κ-α/DB覆盖（2026-12-16）

请直接挑错，最多 6 条，能短则短。只依据下文，不足答未核。

我们做了：
1. 30 题人工校准包（5层×6：normal/paraphrase/counterfactual/missing_refusal/cross2026），与冻结135盲测按(stock,date)和prompt_sha零重叠；A/B模型输出尚未生成，模板空；标注指南：人工双盲、PGRS 5项0-4、标签A胜/B胜/平、双人+仲裁；人工间 Krippendorff alpha(nominal)≥0.70；LLM judge vs 仲裁 κ≥0.60、macro-F1≥0.70、acc≥0.75。
2. 提示词沿用现有 `R.pit_pack`（raw close默认；PE/PB用 qfq 表的 raw/qfq 比例近似；as-of复权因子未证）；已标 pit_note「非PIT-clean训练数据」。
3. 计算脚本 `_mc4_judge_kappa.py` 实现 Cohen κ、Krippendorff alpha nominal（coincidence矩阵，Do/De）、macro-F1/acc/混淆矩阵；selftest含已知平衡8/10一致例子 alpha≈0.62。
4. 本地DB审计（stock_daily 13.1M 2016-2026、finance_pit 760k 2005-2026-08、money_flow 11.7M、analyst_rating 942k；finance_pit 600519/000858 2023只有Q1-Q3无年报；stock_daily_qfq_adj仅2026-11起）；当前v3语料仍 horizon20 20/5题。

问题：
A. 校准包/指南/κ-α设计有没有会污染主评测、让α失真或让judge校准无效的错误？
B. 校准 prompts 用未完全PIT-clean的 pit_pack（PE/PB近似）是否可接受？应隔离/重新生成/只作judge校准不用于PIT评分？
C. 30题每层6、类别A/B/平，人工α≥0.70与judge κ≥0.60+macroF1≥0.70+acc≥0.75是否有逻辑/统计问题？类别不平衡/平局过多怎么办？
D. DB覆盖审计的horizon近似上界有什么误读风险？扩多horizon语料最小可行步骤是什么（不伪造覆盖）？
E. 还漏哪些必须写进指南/预注册的细节？
