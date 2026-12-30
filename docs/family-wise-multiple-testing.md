# 全局多重检验总账 (family-wise)

累计回测 **17** 条, 其中 **0** 条过了 |t|>=1.5 预筛并掷置换骰子(产生 p 值), 期望假阳性 ≈ **0.0** 条。当前 verdict=PASS 的 **0** 条, 分布在 **0** 个 (因子×方向) 家族。

**暂无带 p 值的假设** —— 回测器尚未对任何已注册假设掷置换骰子(须 test |t|>=1.5 才跑置换)。本总账已就位, 待 factor_hypotheses 注册表积累带 p 的假设后自动产出跨因子 BH 判决。

### 口径与 caveat
- 只统计掷过置换骰子的假设(metrics 含 `p_value_permuted`); rejected/作弊拦截/composite 不进家族。
- **范围边界**: 本总账只覆盖 `factor_hypotheses`(LLM 研究员化注册表)。约束干预侧有独立全局 Bonferroni(k=288, 见 `constraint_judge`); 28 因子基础库/param_tuner 的置换 p 尚未入注册表(后续 #211 扩展点)。
- **observe-first**: 本总账只 flag, 不自动降级 PASS, 人审定夺。