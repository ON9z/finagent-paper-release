# 文献腿：H0=τ_a=0（边界方差分量）的检验 —— 参数化 bootstrap 是否被支持

- 日期：2026-10-09
- 问题（对应设计书 `docs/factor-heterogeneity-design-20261009.md` §1.2 模型 + §1.4 树③ + `:35` E3 + `:253` 未接项）
  **轴级 omnibus 检 H0: τ_a = 0，其 null 分布是不是非标准？参数化 bootstrap / LRT 是不是被文献支持的作法？**
  ⚠ 同一问也决定 §7 liquidity null 开放项的判路（参数化引擎不依赖 block-bootstrap 的 null 构造）。
- 方法：wigolo `search`（`category=papers`，**arxiv 引擎可用**；池降级 healthy 1–2/7，semantic-scholar 429、duckduckgo/wikipedia/marginalia/mojeek 全 breaker-open）+ `fetch` 读 arXiv 摘要页。
  ⚠ 上一窗「通路塌」的是**另一问**（null 是否须保跨组相关，见下「仍未核」）—— 本笔是 τ_a/boundary 这一问，**通路已开**。

## 核过的三篇（**只读摘要**，⛔ 未读全文/PDF）

### ① arXiv:2507.19603 — "Uniform Critical Values for Likelihood Ratio Tests in Boundary Problems"（Cavaliere, McCloskey, Pedersen, Rahbek; 2025-07-25; econ.EM）
逐字：「Limit distributions of likelihood ratio statistics are well-known to be **discontinuous in the presence of nuisance parameters at the boundary of the parameter space, which lead to size distortions when standard critical values are used for testing.**」
⇒ **边界问题 ⇒ LRT 极限分布不连续 ⇒ 用标准临界值会有 size distortion**。提出「uniformly correct asymptotic size」的临界值构造。
**对本仓**：检 H0: τ_a=0（方差在**边界** 0 上）**正是一个边界问题** ⇒ 任何拿 χ² 临界值当参照的作法（含 §7 `:254` 的 χ²(4)≈9.5 对照）**在原理上就错了** —— 与 §7 实测「liquidity null 紧 3–4×」方向一致。

### ② arXiv:2604.25744 — "Testing linear combinations of multiple variance components"（Stringer & Negrea; 2026-04-28; stat.ME）
逐字：「We test the hypothesis that **simultaneous linear contrasts of multiple variance components equal zero** in a Gaussian variance components model **via a parametric bootstrap**.」；「a method for efficient optimization and **sampling under the null hypothesis** that certain linear combinations of variance components equal zero」；「A special case ... is a test for **multiple variance components simultaneously equalling zero, for which a likelihood ratio test was not previously available.**」
⇒ **参数化 bootstrap（在 null 下重采样）是检验方差分量线性组合的既定作法**；⭐ 且**多个方差分量同时为零时，先前并无现成 LRT** ⇒ 该用**参数化 bootstrap**，⛔ 别指望朴素 LRT 有现成分布。
**对本仓**：**直接支持**设计书 E3（「轴级 omnibus = τ_a 的参数化 bootstrap / LRT，⛔ 不用 Q 的渐近 p」）。⚠ 若本仓要**同时**检多轴 τ_a，本条提示：以 parametric bootstrap 为主。

### ③ arXiv:1712.08567 — "Likelihood ratio test for variance components in nonlinear mixed effects models"（Baey, Cournède, Kuhn; 2017-12-22; stat.ME）
逐字：「it remains to **test the nullity of the variances of a given subset of random effects**」；「We prove that the asymptotic distribution of the test is a **chi-bar-square distribution, that is to say a mixture of chi-square distributions, and we identify the corresponding weights.**」；⭐「the limiting distribution **depends on the presence of correlations between the random effects** but not on the linear or nonlinear structure of the mixed effects model.」；「no general variance components testing procedure has been fully investigated yet」（截至 2017）。
⇒ null 分布 = **卡方混合（chi-bar-square）**，权重可识别；⭐ **极限分布依赖随机效应之间的相关结构**。
**对本仓**：①⛔「χ²(4) 单点」作参照**原理错**（应是与 0 处卡方混合类的分布）；②⭐ **相关结构会改 null** —— 这与 §7 `:254` 三选一里「疑=跨组相关更高 ⇒ 真 null 更紧」**思想同源**。
⚠ **不过度断言（E5 教训）**：1712 说的「correlations between the **random effects**」⛔ **不等于**本仓的「**跨组 IC 序列相关**」—— 只能说**思想同源**，⛔ 非等价。

## 结论（摘要级，⛔ 未读全文）

1. ✅ **E3 的作法被文献支持**：方差分量在**边界**（τ_a=0）上的检验 → null 非标准 → **参数化 bootstrap / 边界感知临界值**是正确路线（①②③一致）。
2. ✅ **χ² 作参照在原理上错**（①③）：null 是**卡方混合**且**权重依赖相关结构** —— 与 §7 实测（liquidity null 紧、χ²(4)≈9.5 是错参照）**方向一致**，**是机制层解释**，⛔ 不是新证据（那是实测的事）。
3. ⚠ **实现提示（②）**：多轴 τ_a 同时检时，**以 parametric bootstrap 为主**（无现成 LRT）。
4. ⛔ **本笔不改任何裁决**：E3「未接」状态不变；§7 的 [0.03,0.07] 判据**仍开**、4 格 liquidity 拒绝**仍按候选读**。文献支持的是**方法论**，⛔ 不是已跑出的 FPR 数。

## 仍未核（⛔ 不写成「没有文献」）

- **null 是否须保跨组相关**这一问的**外部文献**：本窗定向查「cross-sectional dependence / wild cluster bootstrap」**未命中**（Cameron-Gelbach-Miller 等不在 arxiv）⇒ **仍记未核**。⚠ 该问**顾问腿（DeepSeek）已同判**（`docs/audit-20261009/deepseek-null-construction-20261009.md`），但**外部文献腿仍缺**。
- **多隶属 / h 日重叠**这一**本仓特有结构**的方差分量检验：三篇均未直接处理 ⇒ **域缺口仍在**（须自己造 + 喂靶校准，准则 10）。
- **经典边界-LRT 文献**（Self & Liang 1987；Stram & Lee 1994；Crainiceanu & Ruppert 2004）：**我据先验知道它们相关**，但本窗 arxiv 未 surface ⇒ ⛔ **标「未核」，⛔ 不当已引**。

## 出处（citation_id）
- 2507.19603 → fetch `3250a4596ad5`
- 2604.25744 → fetch `6ae1715a1b44`
- 1712.08567 → fetch `f8eb8292e041`
- 搜索引擎诚实记录：`engines_used=["arxiv"]`（第一次查含 bing，返 5 条剑桥词典=品牌碰撞垃圾 ⇒ 已弃）；池 `degraded: true`。
