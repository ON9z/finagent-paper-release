# DeepSeek 咨询（2026-10-09）：H0=τ_a=0 的**参数化 bootstrap/LRT** 实现形状

> ⚠ 提问已**抽象化**（⛔ 不含凭据、⛔ 不含真实路径/标识符）。
> ⚠ 触发：本仓常设流程「更新设计/实现形状 ⇒ 我的思考→外网/文献→二次思考→顾问→终思考」。

## 我的提问（全文）

> ⭐ 直接给结论 + 可执行形状（要能照着写代码）。写清「动手条件 / 停手条件 / 什么观察算我错了」。
> 
> 【场景】单人-单机 A 股量化系统（未上线）。有一个**因子评价层**：
>   每日 t，把股票按某**轴 a**（行业 / 市值五分位 / 流动性五分位 / 时间 regime）分成 G 个**组** g；
>   在**每组内**算一个 Spearman IC：O_{g,t} = rankcorr(因子值 f_{i,t}, h 日前向收益 r_{i,t→t+h}｜i∈g)。
>   ⇒ 得到 G×T 的「组内日 IC 矩阵」O（T≈660 日，G≈3–33，因轴不同）。
>   轴级 omnibus 检验 H0: τ_a = 0（组**随机效应**的 SD 为零，即「组间 IC 无差异」）。
> 
> 【现实现（"非参"版，已部署）】
>   · 组均值 μ_g = mean_t O_{g,t}；组方差 var_g = NW-HAC(lag=h−1) 估于 O_{·,g}（Bartlett 权）；
>   · 权重 w_g = 1/var_g；Q = Σ_g w_g (μ_g − μ_w)²，μ_w = 加权均值；C = Σw − Σw²/Σw；
>   · MoM：τ̂² = max(0, (Q − (G−1))/C)；τ̂ = sqrt(τ̂²)。
>   · **null（非参日块 bootstrap）**：把每组的 O 序列**平移到公共均值 μ_w**（强制 H0），再按**日块**
>     （块长 L 数据驱动 ≥ h）**循环重抽样**，**每个样本重估【均值与 NW-HAC 权重】**后重算 Q*；
>     p = (1 + #{Q* ≥ Q})/(B+1)，B≈1200。
>   · ⚠ 该引擎**已保**同日跨组相关（**同一个日索引向量**同时索引全 G 组 ⇒ 一天同时贡献各组；
>     H0 强制只是逐组**常数平移**，不改相关）⇒ 我已实测：真 liquidity 轴跨组相关 ≈0.85，
>     按日重排 f ⇒ ≈0.004，随机**固定**分组 ⇒ ≈0.98。
>   · ⚠ 实测问题：**liquidity 轴 Qnull95 ≈ 2.4–3.3**，而**同 G=5 的 size 轴 ≈ 9.4–11.5**（差 3–4×）；
>     χ²(G−1) p95 对 G=5 ≈ 9.5。⇒ 疑 liquidity 的组 IC 跨组相关更高 ⇒ 真 null 更紧（**已查清方向**）。
> 
> 【为什么要问你 —— v4 E3 的正解我**未实现**】
>   设计书明写：轴级 omnibus **⛔ 不用 Q 的渐近 p**，要用 **τ_a 的 parametric bootstrap / LRT**
>   （保 day FE + 多隶属 + h 日重叠）。我读了 3 篇摘要（**只摘要**）：
>   ① boundary 问题 ⇒ LRT 极限分布不连续 ⇒ 标准临界值 **size distortion**；
>   ② 「多个方差分量同时为零 ⇒ parametric bootstrap（先前无现成 LRT）」；
>   ③ 方差分量 LRT 的 null 是 **chi-bar-square（卡方混合）**，⭐ 且「极限分布**依赖随机效应间的相关**」。
> 
> 【我拟的实现形状 —— 请批判，⛔ 别顺着我说】
>   · H1 模型：O_{g,t} = μ_t(day FE) + γ_{a,g} (组随机效应, ~N(0,τ_a²), 组内跨 t 恒定) + ε_{g,t}
>     （ε = 组内日 IC 的**抽样噪声**）。
>   · H0：τ_a=0 ⇒ O_{g,t} = μ_t + ε_{g,t}。
>   · 参数化 bootstrap：① H0 下估计 μ̂_t（每日跨组加权均值）与噪声 σ̂²_{g,t}；② 模拟 O*_{g,t}=μ̂_t+ε*；
>     ③ 同款重估权重、重算统计量；④ p = (1+#{stat*≥stat_obs})/(B+1)。
> 
> 【问题】
> 【Q1】⭐⭐⭐ 上面这个参数化 DGP **对不对**？请给**具体配方**：H0 下 μ̂_t 怎么估（跨组加权均值？还是逐组残差？）、
>       σ̂²_{g,t} 怎么来（见 Q3）、**h 日重叠的 MA(h−1) 时间依赖**怎么注入（见 Q4）。
>       若配方不止一种，给**推荐** + 判据。
> 【Q2】⭐ 统计量该用哪个：① 现 Q（χ²-ish 但在边界） ② **LRT**（chi-bar-square，但权重含 nuisance 的 w_g）
>       ③ MoM 的 τ̂²>0。文献②说「多个分量同时为零无现成 LRT」⇒ 我是否该**统一走 parametric bootstrap**、
>       ⛔ 不依赖任何 LRT 的渐近/混合分布？请正面裁。
> 【Q3】⭐⭐ 组内 IC 的**抽样噪声方差**怎么模？
>       ① 参数式（Fisher-z 近似）：Var(O_{g,t}) ≈ 1/(N_{g,t}−1)（N=当日组内股票数）；
>       ② 残差式：用 H0 拟合后的残差估 σ̂²_{g,t}。
>       ⚠ 我的担心：用 ② 会把**真实组间异质性**误吸收进噪声 ⇒ 偏保守（null 变宽、真效应检不出）；
>       用 ① 若 Fisher 近似在 G 小 / N 小 / 组内 f 有并列秩时失真 ⇒ 可能反保守。**该用哪个？要不要混合？**
> 【Q4】⭐⭐ **h 日重叠**（相邻交易日的 h 日前向收益窗口重叠 ⇒ O_{·,t} 与 O_{·,t+1} 有 MA(h−1) 自相关）
>       在**参数化**模拟里怎么注？① 直接对 ε 做 AR/MA 拟合后模拟；② 日块循环（把残差按块搬运）；
>       ③ 不注入、只把 σ 乘一个由 ACF 定的膨胀因子 m∈[1,h]。
>       ⚠ 若不注入，Q* 会不会**偏窄** ⇒ 反保守？本仓实测组均值 ACF1≈0.79、m_infl≈3.4。
> 【Q5】⚠ 参数化 bootstrap 与 block bootstrap **给出不同答案**时该信谁、为什么？
>       有没有**标准实现**可直接对照（R: `RLRsim`/`pbkrtest`/`varComp`；Python: `statsmodels` VarianceComponents 之类）？
>       ⭐ 本仓特有的「**多隶属/重叠**」（一股可属多组）**不在那 3 篇覆盖内** —— 这会不会让参数化 DGP 失效？
> 【Q6】⚠ 什么观察**证明我按你判的做是错的**？给**可观测信号**（⛔ 别给「出问题就回滚」）。
> 
> ════ 共同约束 ════
> · ⛔ 不接受「要天天盯」· ⛔ 不接受「靠人自觉」· ⛔ 不许静默降级 · ⛔ 不许造数。
> · 本项目的可引用反制（若相关请引用）：
>   「未核就写未核：不许把「判不了」写成结论」·「代理量当锚点会双向错：能直接量就别用代理」
>   「喂靶必须先喂**已知会红的**样本，证明它真会红」·「一个不在自动通路上的断言 = 不存在」
>   「优化类任务没有完成，只有停止」·「阈值不能给被约束方看见」。

### 结论（`content`）

## 总判（先给结论）

1. **你拟的 DGP 只有写成“日整行向量”才可能对。**  
   `O*_{g,t}=μ_t+ε*_{g,t}` 若 `ε*_{g,t}` 跨 g 独立抽，**错**：会抹掉同日跨组相关、多隶属、liquidity 轴的高相关，Qnull 会被推向 χ²，liquidity 的 Qnull95 会从 2.4–3.3 跳到 ~9.5。这个跳变就是红灯。

2. **推荐落地：半参数日向量块 bootstrap。**  
   H0 只参数化/估计 `μ_t` 和“去组效应”；残差 `ε_t` 当成 G 维向量，用日块循环重采样，保留同期跨组相关 + MA(h−1)。不要逐组独立抽 ε。

3. **统计量：统一走 bootstrap 零分布。**  
   可以用现成 Q，也可以用 LRT，但**不许查 χ²/chi-bar-square 渐近 p**。MoM 的 `τ̂²>0` 不能直接当检验。

4. **σ²：不要直接用 H0 残差方差，会吸收真实 τ。**  
   推荐：Fisher/设计基方差做尺度，残差日向量块提供相关结构。N 小/并列严重时改置换/精确方差。

5. **h 日重叠：日块，L≥h，不要只乘膨胀因子。**  
   不注入可能反保守，也可能因丢跨组相关而保守，方向取决于哪项主导；必须用校准判，不靠猜。

6. **多隶属/重叠：组层参数化 DGP 容易失效。**  
   要么个股层模拟，要么用日向量块重采样 O。标准 R/Python 方差分量包不覆盖你这个同日跨组相关 + 多隶属 + MA 重叠。

---

## Q1：参数化 DGP 对不对？具体配方

### 判定

**只有满足下面两个条件才算对：**
- `ε*_t = (ε*_{1,t},...,ε*_{G,t})` 是 **G 维向量**，保留 `Cov(ε_{g,t}, ε_{h,t})`；
- 时间上保留 `O_{·,t}` 与 `O_{·,t+1}` 的 MA(h−1)/块依赖。

否则你写的 `ε*_{g,t}` 逐组独立抽，**不对**。

### 推荐配方：半参数 H0 bootstrap

输入：`O[T,G]`，`N[T,G]`，`h`，`B`。

1. **估日 FE `μ_t`**  
   每日用可用组等权均值：  
   `μ_t = mean_{g∈A_t} O_{g,t}`  
   若要用 GLS，可用 `w_g=1/var_g`，但 Q 对公共日效应均值不敏感，`μ_t` 估法不是核心。判据：模拟出的跨组共同成分 ACF/方差接近观测。

2. **去日 FE、去组常数，强制 H0**  
   `E_{g,t}=O_{g,t}-μ_t`  
   `Ebar_g = mean_t E_{g,t}`  
   `E0_{g,t}=E_{g,t}-Ebar_g`  
   这一步去掉组随机效应 `γ_g` 的常数项。

3. **Fisher 尺度标准化**  
   Spearman IC 在 H0 下近似：  
   `σ_{g,t}=1/sqrt(N_{g,t}-1)`  
   若走 Fisher-z：`σ_z=1/sqrt(N_{g,t}-3)`。  
   `Z_{g,t}=E0_{g,t}/σ_{g,t}`

4. **日块循环重采样行向量**  
   块长 `L≥h`，且按 ACF 数据驱动。  
   每次 bootstrap 生成索引 `idx(1..T)`，同一 `idx(t)` 同时索引所有 g。  
   `O*_{g,t}=μ_t + σ_{g,t} Z_{g,idx(t)}`  
   或简化不显式 σ：  
   `O*_{g,t}=O_{g,idx(t)} - Ebar_g + μ_w`

5. **每次重估权重和统计量**  
   用同款 `NW-HAC(lag=h-1)` 重估 `w_g*`，重算 `Q*` 或 LRT*。  
   `p=(1+#{stat*≥stat_obs})/(B+1)`。

### 纯参数化版本

若坚持纯参数化：  
`ε_t ~ N(0, Σ)`，`Σ` 从 H0 残差 `E0_t` 估，且给 `ε_t` 加 MA(h−1) 或 VAR(1)。  
但 G≈33 时 `Σ` 不稳，且多隶属下 `Σ` 不是简单组层相关。**推荐半参数日块，不推荐纯组层参数化。**

---

## Q2：统计量用哪个？

**正面裁：统一走 parametric/semiparametric bootstrap，不依赖 LRT 渐近/chi-bar-square。**  
统计量可选，但零分布必须由同一个保相关+重叠的 DGP 生成。

| 统计量 | 用法 | 判定 |
|---|---|---|
| 现 Q | 可直接复用，bootstrap 给零分布 | 推荐先落地。Q 不是 χ²，别查渐近 p |
| LRT | 若你能写完整 H1 协方差 `Σ + MA`，可用 | 可用，但 LRT 的 chi-bar 混合权重依赖随机效应相关，不能查表 |
| MoM `τ̂²>0` | 只是点估计 | **不能直接检验**。H0 下 `P(τ̂²>0)` 不是 α |

若只选一个：**Q + 半参数日向量块 bootstrap**。  
若设计书强推 LRT：**LRT + 同一套 bootstrap**，但不要省 `Σ_cross` 和 MA。

---

## Q3：组内 IC 抽样噪声方差怎么模？

### 结论

**推荐混合：Fisher/设计基做尺度，残差日块做相关。**  
不要直接用 H0 残差方差 `σ̂²_{g,t}` 当噪声，因为它会把真实 `γ_g` 吸收进噪声，null 变宽，偏保守。

### 配方

- Spearman IC 在 H0 下：  
  `σ²_{g,t} ≈ 1/(N_{g,t}-1)`
- 若用 Fisher-z：  
  `Var(z) ≈ 1/(N_{g,t}-3)`，模拟 z 后再 `tanh` 回 O。
- 标准化残差：  
  `Z_{g,t}=E0_{g,t}/σ_{g,t}`
- 日块重采样 `Z` 的行，再乘回 `σ_{g,t}`。

### 判据

- 在已知 H0、同 N 分布的合成数据上，理论 `σ²` 与置换经验方差比中位数应在 [0.8, 1.25]。
- 若 `N<20` 或并列率 >10% 的 `(g,t)` 占比 >5%，Fisher 不可靠，改 jackknife/置换估 `σ²_{g,t}`。
- 不要用残差式直接估边际方差；残差式只用于估相关结构。

---

## Q4：h 日重叠怎么注入？

### 结论

**推荐日块循环重采样残差行，L≥h，且 L 由 ACF 数据驱动。**  
不要只乘一个膨胀因子 `m`；那会改变分子但不改变 HAC 权重重估，Q 分布会错。

### 可执行块长

```text
K = min(20, floor(T/4))
acf = autocorr(mean_g E0[t,g], K)
L = max(h, ceil(1 + 2*sum_{k=1}^K (1-k/(K+1))*acf[k]), 2)
L = min(L, floor(T/4))
```

你实测 ACF1≈0.79、m_infl≈3.4，所以 `L` 不能只取 1，也不能只取 h；至少 `max(h, ~8–17)`，然后用校准确认。

### 不注入的后果

- 若 HAC 权重没抓住真实自相关，观测 Q 被高估，Q* 偏小，**反保守**。
- 若模拟独立跨组，丢高跨组相关，liquidity Q* 偏大，**偏保守/功效低**。
- 所以方向不唯一，必须用已知 H0 校准。可观测红灯：模拟 O* 的组均值 ACF1 与观测差 >0.1，或 m_infl 比不在 [0.8,1.25]。

---

## Q5：parametric bootstrap 与 block bootstrap 冲突信谁？

**优先信保留同日跨组相关 + 多隶属 + 时间重叠的那个。**  
通常是日向量 block bootstrap。参数化 bootstrap 只有在显式模拟了 `Σ_cross`、MA(h−1)、多隶属映射时才可竞争。

标准实现：
- R `RLRsim` / `pbkrtest`：方差分量 LRT/RLRT 的模拟检验，假设简单 LMM，不覆盖你的同日跨组相关 + 多隶属 + MA。
- R `varComp`：估方差分量，不是边界检验。
- Python `statsmodels.VarianceComponents`：ANOVA 方差分量估计，不覆盖。

多隶属/重叠会让组层参数化 DGP 失效，因为 `O_{g,t}` 和 `O_{h,t}` 共享股票，相关来自股票层。除非你在个股层模拟 `f/r` 并重算 O，否则用半参日向量块。

---

## Q6：什么观察证明你按我判的做是错的？

这些必须进自动测试/CI，不是靠人盯。阈值只放测试脚本，不给策略调参方看。

1. **H0 size 校准失败**  
   生成已知 `τ=0`、保 `ρ_cross≈0.85`、`ACF1≈0.79` 的数据，跑 200 次，α=0.05。  
   若拒绝率 >0.10 或 <0.01 ⇒ 零分布错。

2. **已知会红样本不红**  
   生成已知 `τ>0`，使理论 power≈0.8。  
   若你的检验拒绝率 <0.5 ⇒ 功效不足，配方错。

3. **跨组相关被破坏**  
   模拟 `O*` 的跨组相关矩阵与 H0 残差 `E0` 的跨组相关矩阵比。  
   最大绝对差 >0.10 或 Frobenius 差 >0.20 ⇒ DGP 丢相关，错。

4. **时间依赖被破坏**  
   模拟 `O*` 的组均值 ACF1 与观测差 >0.10，或 m_infl 比不在 [0.8,1.25] ⇒ Q4 错。

5. **σ 校准失败**  
   Fisher 理论日方差与置换经验方差比中位数不在 [0.8,1.25] ⇒ Q3 错。

6. **权重不稳定**  
   `w_g*` 的 90% 区间跨度 >10 倍观测 `w_g` ⇒ Q 统计量不稳，需换 LRT 或改估计。

7. **liquidity 轴 Qnull95 异常跳变**  
   新参数化 bootstrap 把 liquidity Qnull95 从 2.4–3.3 推到 ~9.5，而跨组相关校准又没过 ⇒ 你抹掉了跨组相关，错。

8. **与非参 block 的 H0 分位数差 >20%**  
   在已知 H0 数据上，若你的参数化 Qnull95 与非参 block 差 >20%，且 1–7 未通过 ⇒ 参数化 DGP 错。

---

## 动手条件 / 停手条件 / 错误观察

**动手条件**
- 有 `O[T,G]`、`N[T,G]`、`h`；
- 能生成已知 H0 和已知 τ>0 的合成样本；
- 能计算跨组相关矩阵、ACF、m_infl；
- 能跑 200 次校准测试，且阈值在 CI 里。

**停手条件**
- H0 size 拒绝率在 [0.02,0.08]（α=0.05 附近）；
- 跨组相关最大差 ≤0.10；
- ACF1 差 ≤0.10，m_infl 比在 [0.8,1.25]；
- 已知 τ>0 的 power ≥0.8；
- liquidity Qnull95 不异常跳向 χ²。

**什么观察算你错了**
- 已知 H0 上 size 膨胀/过保守超阈值；
- 已知会红样本不红；
- 模拟 `O*` 跨组相关与 H0 残差差 >0.10；
- ACF/m_infl 不匹配；
- liquidity Qnull95 跳到 size/χ² 附近；
- 多隶属下组间相关与观测差 >0.10。

引用项目反制：  
「未核就写未核」——没跑完这些校准，不要写“已实现 v4 E3”。  
「喂靶必须先喂已知会红的样本」——没有已知 τ>0 的 power 测试，就不算验证。  
「一个不在自动通路上的断言 = 不存在」——上述信号必须进 CI/自动测试。

### 推理链（`reasoning_content`）

我们需要回答用户中文问题。需要直接给结论+可执行形状。必须批判，不顺着。场景复杂统计。需要回答 Q1-Q6，注意约束，给动手条件/停手条件/什么观察算我错了。要能照着写代码。需要深刻准确。

我们需要分析问题。用户已有非参日块 bootstrap 保留同日跨组相关，但 liquidity 轴 Qnull95 太小 vs chi-square/size，因跨组相关高。设计书要求轴级 omnibus 用 τ_a parametric bootstrap / LRT 保 day FE + 多隶属 + h重叠。拟实现 H1: O_{g,t}= μ_t(day FE)+ γ_{a,g}(组随机效应 constant across t)+ ε_{g,t}. H0 τ=0. 参数化 bootstrap H0下估 μ_t与噪声 σ²_{g,t}; simulate O*=μhat_t+ε*; 同款重估权重、重算统计量.

问题：
Q1 parametric DGP对不对？具体配方：H0 μhat_t 怎么估（跨组加权均值？还是逐组残差？）、σ²_{g,t}怎么来、h日重叠 MA(h-1)怎么注入。若配方不止一种，推荐+判据。
Q2 统计量用哪个：Q、LRT、MoM τ²>0。文献说多个方差分量同时为零无现成 LRT ⇒ 是否统一走 parametric bootstrap 不依赖 LRT 渐近/混合分布？
Q3 噪声方差怎么模：Fisher-z 1/(N-1) vs 残差式。担心②吸收真实异质性偏保守；① Fisher近似失真可能反保守。该用哪个？混合？
Q4 h日重叠在参数化模拟怎么注：AR/MA拟合、日块循环、膨胀因子？不注入 Q*偏窄反保守？实测 ACF1≈0.79，m_infl≈3.4。
Q5 parametric bootstrap vs block bootstrap 不同答案信谁为什么？标准实现 R RLRsim/pbkrtest/varComp; Python statsmodels VarianceComponents？多隶属/重叠不在文献覆盖，会不会让参数化 DGP失效？
Q6 什么观察证明按你判的做是错的？给可观测信号。

共同约束：不靠盯，不静默降级，不造数，引用反制。

需要给出可执行形状。可能应该建议：不要用简单 O_{g,t}=μ_t+γ_g+ε_{g,t} 独立跨 t 参数 bootstrap，因忽略同日跨组相关、σ_{g,t}估计、重叠。应使用分层/混合模型或直接基于日块 bootstrap but under H0? 用户实测非参 block bootstrap 保相关，但 H0 平移逐组常数不改相关。为什么 Qnull95 太小？因为跨组相关高导致 Q 分布更紧？ 非参日块应该保相关。liquidity Qnull95 2.4-3.3 vs size 9.4-11.5，chi-square p95 9.5。若跨组相关高，Q 的正加权方差会小？实际上 Q=Σ w_g(μ_g-μ_w)^2。若组均值高度相关，则加权组均值 μ_w 与 μ_g 差变小，Q 小。非参 block bootstrap 应该重现这种相关。但设计书要求 τ parametric bootstrap/LRT. 参数化 DGP 若假设 ε_{g,t} 独立跨组，会同日跨组相关丢失，会导致 Q*更大，p更小？ 实际 null 可能更宽？ Wait liquidity 真 null Q 分布小因为跨组相关高；参数独立模拟会 Q*接近 chi-square ~9.5，observed Q maybe 类似？ p会偏大？ Hmm.

用户拟 DGP H0: μ_t + ε_{g,t}. 如果 ε 独立跨组，丢失同日跨组相关。这将使 Q* 的期望等于 chi-square? 但 Q 的权重依赖 var_g = HAC of O_{g,t}; 如果模拟独立跨组但保留时间相关，组均值 μ_g=mean_t μ_t + mean ε_g. μ_t common cancels in (μ_g-μ_w). 组均值方差取决于 ε_g 时间相关。跨组相关不影响加权均值方差？ Q分布 depends cross-group covariance of μ_g. 如果独立，Q ~ χ²_{G-1} (with estimated weights). 如果正相关，μ_g deviations common, but contrasts after weighted mean have variance involving (I - 1w') Σ (I - w1'), off-diagonal positive reduces contrast variance, Q smaller. 非参保正相关得到小 Qnull95. 参数独立会得到 χ² p95≈9.5，对 liquidity observed Q 若也小，则 p大，检不出；对 size observed? Need.

设计书要求 parametric bootstrap/LRT 保 day FE + 多隶属 + h 日重叠. 要保同日跨组相关，DGP需要模拟跨组相关结构，比如 ε_t 向量 (G) 有协方差 Σ_t 或交换? 参数化 H0 下估计每日跨组残差协方差，但 G≈3-33, T=660, 可以。H0 下模型 O_{g,t}= μ_t + ε_{g,t}; ε_t 可以有任意跨组协方差 Σ_t? 若允许组间相关，则 H1 γ_g 的识别? 如果 ε_t 跨组相关包括公共因子，μ_t day FE 吸收跨组共同成分。H0 残差中的跨组相关结构可以保留。参数 bootstrap 应该重采样/模拟 ε*_t 从残差向量保留同期跨组相关。否则失效。Q1 配方应明确：H0 μ_t 用跨组加权均值，但权重需 H0 或 H1? 在 H0 下估计 μ_t，通常 GLS/加权最小二乘。每日观测 O_t (G维)，H0: O_t = μ_t 1 + ε_t. 若 ε_t 协方差 Σ_t (跨组+同日) 已知，GLS μ_t = (1'Σ_t^{-1}1)^{-1}1'Σ_t^{-1}O_t。 但 Σ_t 难估每日。可 pooled Σ（跨组相关）? 权重 w_g? 现有 Q 用组均值 μ_g和 HAC var_g, 忽略跨组协方差. 参数 bootstrap 应模拟 O*_{g,t}= μ̂_t + ε*_{g,t}，其中 ε* 从 H0残差按日整行重采样/残差 wild bootstrap，以保留同日跨组相关、时间依赖。这就是非参日块 bootstrap 吗？ 但非参已有把 O 平移到公共均值，再按日块循环重抽样同一日索引。那正是保留同日跨组相关和时间块。为什么还要参数化？ 区别：非参用 observed O 平移，权重重估；参数化用 μ_t 日 FE + 残差重采样。如果 μ_t 不是公共均值而是每日跨组均值，非参 H0 是逐组常数平移 μ_w，只去掉组均值差异，保留每日 common μ_t? 现有非参把每组 O 序列平移到公共均值 μ_w：O^*_{g,t}=O_{g,t} - μ_g + μ_w。这去掉了组均值差异，但保留每日波动和组间相关。H0 下 μ_t(day FE) 未被显式估计，但保留原序列的每日共同成分。其实如果 H0 真 τ=0，组均值不同可能是噪声，平移后 O* 保留日间共同 μ_t 和残差。非参 block bootstrap 重抽样日期块，O*_{g,date block}=O_{g,block} - μ_g + μ_w，同一 date block 同时索引所有组，保留跨组相关和时间依赖。这已经保 day FE? 它不估计 μ_t，但 O 的每日共同成分被保留。参数化 H0 若估 μ_t 为每日跨组加权均值，再模拟残差，可能更正确。但非参可能已经足够且不需要噪声模型。然而设计书要求 τ_a parametric bootstrap/LRT. 用户问批判拟实现。

关键：轴级 omnibus H0: τ_a=0，组随机效应 SD 为零。H1 模型 O_{g,t}=μ_t+γ_{a,g}+ε_{g,t}。这里 γ_{a,g} 组内跨 t 恒定。若 H0 下，组均值 μ_g=mean_t O_{g,t} 的方差 = Var(mean_t ε_{g,t})。如果 ε_{g,t} 有同日跨组相关，则组均值之间相关。Q 统计量用 var_g 估 Var(mean_t ε_{g,t})? NW-HAC on O_{g,t} gives variance of mean? Wait var_g = NW-HAC(lag=h-1)估于 O_{·,g}，可能估的是 long-run variance of O_{g,t}，用于均值 μ_g 的方差? 如果 μ_g=mean_t O_{g,t}，则 Var(μ_g)= (1/T^2) Σ_{s,t} Cov(O_s,O_t) = long-run variance / T. 他们可能 var_g = long-run variance? Q=Σ w_g (μ_g-μ_w)^2, w_g=1/var_g。若 var_g 是 mean 的方差，则 Q ~ χ². 但 nonparam bootstrap 重估权重。

拟参数化 bootstrap：H0下估计 μ_t 与噪声 σ²_{g,t}; 模拟 O*=μ_t+ε*; 同款重估权重、重算统计量。若 ε* 独立跨组，丢跨组相关，Q* null 分布变宽（更接近 χ²），对 liquidity observed Q 小，p大，失去功效。因此必须模拟 ε* 保留跨组相关。配方：不是独立抽 ε*_{g,t} ~ N(0, σ²_{g,t})，而是按日整行从 H0 残差中重采样/循环残差向量 e_t=(O_{1t}-μ̂_t,...,O_{Gt}-μ̂_t)，或拟合 VAR/MA 跨组结构。推荐半参数残差日块 wild bootstrap：O*_{g,t}=μ̂_t + e^*_{g,t}，其中 e^* 通过日块循环重采样 H0 残差行，保留同期跨组相关和 MA(h-1)。这与非参 block bootstrap 类似但 H0 估 μ_t 而非逐组平移。注意 H0 残差 e_{g,t}=O_{g,t}-μ̂_t。若 μ̂_t 是跨组加权均值，则每日残差行加权和为零（若权重用同一），会人为引入跨组负相关/约束。如果 H0 真没有 γ_g，μ_t 是共同日效应，用跨组均值估计 μ_t 会扣除样本平均，残差跨组相关结构扭曲。更好的 H0 μ_t 估计：用全部 G 的简单平均？ 加权？ 因为 H0 下 μ_t 是共同均值，任意一致估计均可；但残差跨组协方差估计会因估计 μ_t 而 rank deficient。Bootstrap 需要模拟 O* 时可加回 μ̂_t；残差重采样行，若残差行和为0，则模拟的每日跨组均值也等于 μ̂_t，H0成立。这没问题，但跨组协方差估计有奇异。对于 Q 统计量基于组均值，公共 μ_t 抵消，所以 μ_t 估计不影响 μ_g差异？ μ_g=mean_t(μ_t+γ_g+ε)=mean μ_t+γ_g+mean ε。Q 只依赖 γ_g+mean ε 的差异，公共 mean μ_t 抵消。因此 H0 下 μ_t 估计对 Q 无关。残差时间动态和跨组相关重要。若用逐组残差 O_{g,t}-mean_t? Hmm.

Q1 配方推荐：
- 不要写独立 ε_{g,t} ~ N(0, σ²_{g,t}) 的参数化 bootstrap。这是错的（丢失同日跨组相关、可能丢失异方差/重叠）。
- 推荐分层半参数日向量 bootstrap（parametric in mean, nonparametric in residual vector）：
  1. 对每轴 a，输入矩阵 O (T×G)。先处理缺失：组内 N 不足? 不能静默；定义有效日集合。
  2. H0 下拟合日 FE：μ̂_t = 加权跨组均值，权重可用 H1 的 w_g 或简单等权。但为了 Q 不受 μ_t影响，建议等权或全局 GLS 权重？ 需要确定。如果各组噪声方差不同，最优权重 w_g=1/var_g。H0 下 μ_t 估计可用 w_g 加权平均：μ̂_t = Σ_g w_g O_{g,t}/Σ w_g。但 w_g 来自 H1? 对于 Q 统计量，μ_t 抵消，不影响组均值差异？ Actually μ̂_t 加回后，O*_{g,t}=μ̂_t+resampled residual. 组均值 μ*_g = mean μ̂_t + mean e*_g. mean μ̂_t 公共，Q 只依赖 mean e*_g 差异。所以 μ_t估计选择不影响 Q 的估计？ 如果残差 e=O-μ̂_t，则 mean_t e_g = μ_g - mean μ̂_t. Q 依赖 μ_g-μ_w，与 μ̂_t的公共 mean抵消，但 μ̂_t每日值影响残差的时间序列和跨组相关？ e_g,t = O_g,t - μ_t. 如果 μ_t是每日加权平均，它减去了每日跨组共同成分，可能改变残差跨组相关（去掉一个共同因子）。但 Q 的组均值差异的方差取决于残差时间序列的平均。减去每日公共成分会移除一个在所有组共同的成分，而共同成分在 μ_g中也是公共的，对 Q 无影响。所以移除共同成分不影响 Q 的 contrast 分布，但可能影响组均值方差估计? 对于模拟，若 μ_t被完全移除，残差行可能负相关；重采样后 Q 只依赖组残差均值差异，共同成分不影响。所以可以。
  3. 残差矩阵 E (T×G): E_{g,t}=O_{g,t}-μ̂_t。若 O 有缺失，按可用组。
  4. 时间依赖：用日块循环重采样整个残差行。块长 L ≥ h，建议 L 数据驱动，但参数化中可用 moving block bootstrap of residuals。块长可用 Politis-White 或固定 L=h? 用户实测 ACF1 0.79，m_infl 3.4，h 可能? 如果 h 日前向收益，MA(h-1) 理论上最多 h-1 滞后，但 IC 序列可能有更长记忆。块长 L 应≥h且覆盖 ACF 显著 lags。可自动：L = max(h, min(T/4, ceil(1+2Σ_{k=1}^{K} ρ_k?))) 或 Politis-White. 但需可执行。推荐用 stationary bootstrap 或 circular block 重采样残差行，块长 L = max(h, L_PW)，用 H0 残差估计。这样保留同日跨组相关和 MA(h-1)。
  5. 模拟 O^*_{g,t}=μ̂_t + E^*_{g,t}（E* 来自日块循环重采样行。若块重采样长度 T，需要拼接保留时间顺序？ Circular block bootstrap: 从随机起点取连续 L 行，拼接至 T。这样每个模拟序列保留块内时间依赖和跨组相关，但块间边界断开。也可用 phase scrambling? 对 MA(h-1)，日块足够。
  6. 在 O* 上重估 w_g^*（NW-HAC lag=h-1）和 Q* (或 LRT/MoM) 与 observed 同款。p=(1+#{stat*≥stat_obs})/(B+1)。B=1200/至少 9999? 现有 1200，若 p要小需更多。可先 1999。
- 如果坚持参数化似然，则需指定 ε_t 的协方差：ε_t ~ N(0, Σ)，Σ 可跨组相关且 Toeplitz/HAC MA(h-1)。估计 Σ 从 H0残差；模拟 ε_t 从 N(0, Σ̂) 并注入 MA? 但 G 大时 Σ 维数高，T=660，G=33，Σ 33x33 可估，但时间 MA 需 Kronecker? 可 VAR. 推荐半参数日向量块，避免估计高维 Σ_t。

Q2 统计量：
应区分检验统计量和零分布。Q 是似然比/score? 对于随机效应方差分量，LRT统计量是 -2 log L ratio，在边界零分布是 chi-bar-square，多分量混合依赖相关。但用户现有 Q 是 MoM/加权平方和，不是 LRT。可以用任何统计量，只要零分布由 parametric bootstrap 在 H0 下生成并保持与观测相同计算。因此推荐：统一走 parametric/semiparametric bootstrap，统计量可选 Q 或 MoM τ̂² 或 LRT。但不要依赖 χ²/chi-bar 渐近 p。为了功效和稳定，建议用 LRT/REML 似然比或 MoM Q? 需要正面裁。
- 如果已经用 Q 作为统计量，parametric bootstrap 可以直接给 Q 的 null。Q 在 H0 下不是 χ² 因跨组相关和权重估计，但 bootstrap 校正。Q 的优点：无需拟合混合模型，计算快，与非参一致。缺点：权重 var_g 估计不稳定，尤其 G 小，可能统计量不是充分，功效低。
- LRT 需要为 H1 写似然并估计 τ²。H1: O_{g,t}=μ_t+γ_g+ε。若 ε 有 MA(h-1) 和跨组相关，完整似然复杂。若简化 ε 独立同方差，LRT 会因模型错设 size 错。 parametr bootstrap under same DGP 可校正，但 DGP 错设则不行。多个方差分量同时零的 LRT 有边界问题，但单轴只有一个方差分量 τ_a²? 用户说轴级 omnibus H0: τ_a=0，G 个组随机效应，方差分量只有一个 τ_a²。但 chi-bar-square 混合 0.5χ²_0+0.5χ²_1? 对于单个方差分量在边界，LRT ~ 0.5χ²_0+0.5χ²_1。文献③说极限依赖随机效应间相关? 可能多分量。用户轴级只一个 τ_a，不是多个？ 但 H1 可能有多个轴? 设计书说多个方差分量同时为零? 需注意。这里 G 组不是多个方差分量，是一个随机效应（组）的方差。H0 τ_a=0。LRT 的 null 是 chi-bar-square 0.5χ²_0+0.5χ²_1 如果独立同方差。但跨组相关（ε_t 同期）会让组均值相关，LRT 极限依赖相关，因此标准临界值不对。Parametric bootstrap 可以。
- 统计量选择：推荐用 **profile likelihood ratio / REML LRT** 作为主统计量，若你能正确写出 H0/H1 的协方差（至少保留跨组同期相关和时间 MA）。否则用 Q 作为 MoM 统计量，因为现有代码成熟，且 parametric bootstrap 不需要正确渐近。统一走 bootstrap。如果为了功效，LRT 更好但实现复杂。正面裁：是的，应该统一走 parametric/semiparametric bootstrap，不用 LRT 渐近 p，也不依赖 chi-bar 混合。统计量可用 Q 或 LRT，但 null 必须由保相关+重叠的模拟生成。若只能选一个：选 Q + 半参数日块 H0 bootstrap（不是独立参数 ε），因为可以直接复用现有 Q，且能保跨组相关；如果一定要参数化，则 LRT + 完整 Σ 建模。
- MoM τ̂²>0 不适合作为检验统计量？ MoM τ̂²=max(0,Q-(G-1)/C)。由于 max(0,·) 在零处有原子，作为检验统计量单调变换 Q? 如果 Q<G-1 则0，其他 τ²=(Q-(G-1))/C。统计量 τ̂²>0 等价于 Q>G-1，但丢失 Q 大小? τ² 是 Q 的线性变换，C 权重估计可能变化。用 Q 更好，因为 MoM τ² 与 Q 单调（给定 C），但 C 随机。LRT 通常更有效。

Q3 噪声方差：
组内 IC O_{g,t}=rankcorr(f_i, r_i | i∈g). Under H0 组随机效应 τ=0，O_{g,t} 仍有抽样噪声，且不同日 N_{g,t} 不同。Fisher-z 近似 Var(z)≈1/(N-3)，O 是 Spearman，Var(O)≈1/(N-1)? 对于 Spearman 在 null 下 var≈1/(N-1)。若 N 小（<30），Fisher 近似差，Spearman 分布离散、有并列。残差式 σ²_{g,t} 从 H0 拟合残差估，若 τ>0，残差包含 γ_g，而 γ_g 是组内跨 t 恒定，残差时间序列的方差会包含 γ_g²? 如果用 O_{g,t}-μ̂_t（日 FE）残差，γ_g 不随 t 变化，所以残差中 γ_g 部分会被 time mean? 如果 μ̂_t 是每日跨组均值，γ_g 在残差中随时间恒定，是组均值差异。残差的样本方差 across t 包含 γ_g²。因此用残差方差会吸收真实组间异质性，导致 H0 模拟的噪声过大，Q* null 过宽，偏保守（降低功效）。但如果是用 H0 约束 τ=0，正确噪声应从组内某个无 γ 的估计，比如 Fisher-z 基于 N_{g,t}，或从 H1 残差? 在 H0 下，若 τ=0，残差方差就是噪声；但观测中 τ 可能>0，为了在 H0 下模拟必须去掉 γ_g。可以用残差去组均值？ 对每个 g，中心化 O_{g,t} 减 mean_t? 那去掉 γ_g 也去掉长期噪声。但噪声日方差需要跨组? Hmm.
推荐：使用 **外生/设计基噪声方差** Fisher-z 近似作为主，按 N_{g,t} 和并列秩校正，必要混合。理由：噪声是已知函数于组内样本数，不应从观测 O 的跨时方差估计，因为那会与随机效应混淆。具体：
- 若 N_{g,t} ≥ 30 且无严重并列，σ²_{g,t}=1/(N_{g,t}-3) for Fisher z of Pearson? For Spearman, Var_S ≈ (1+ρ²/2?)/ (N-1)? Under null ρ_S var = 1/(N-1). 用 rank IC O 直接，Var(O|H0) ≈ 1/(N_{g,t}-1)。 Fisher-z 变换：z=atanh(O)，Var(z)≈1/(N-3)，然后逆变换模拟？ 模拟 O* 时可以在 z 尺度加噪声：z*=atanh(μ_z,t)+ε_z*, 再 tanh。但 μ_t 是 O 尺度。更方便：O*_{g,t}=μ̂_t + e*; 其中 e* 从标准化残差重采样，乘以 σ_{g,t}。σ_{g,t}=1/sqrt(N_{g,t}-1)。但如果用日块重采样 H0 残差，残差已经包含噪声和时间相关，不需要显式 σ。若参数化独立 ε，则需要 σ。混合策略：用 Fisher-z 作为噪声形状/尺度，用残差日块提供跨组/时间相关。
- 残差式仅用于估计时间相关/跨组相关结构，不用于估计边际方差。即标准化残差 e_{g,t}/σ_{g,t}，然后日块重采样标准残差，再乘 σ_{g,t}。这混合了①和②：尺度来自 Fisher，相关来自残差。这是推荐。
- 对于 N 小或并列严重：Spearman null 方差表/置换校正。可对每个 (g,t) 用组内股票因子秩与收益秩的置换分布估计 σ²_{g,t}？ 但每天每组可能 N 小，蒙特卡洛不稳定。可用精确方差公式：Var(Spearman) under null with ties? 公式复杂。可上界：Var(S) = (N+1)/(12?)? 实际 rank corr. 若并列，用 Kendall? 但因子评价层已定。判据：如果 N_{g,t}<20 或并列比例>20%，Fisher 近似不可靠，标记该日该组为低置信，bootstrap 中可用更保守的方差（如 1/(N_{g,t}-3) 上界）或排除？不能静默降级。必须记录覆盖率。动手条件：计算每个 (g,t) 的 N 和并列率；若 ≥95% 的 N≥30 且并列<5%，用 Fisher 主。否则改进：用 jackknife/permutation 估 σ²_{g,t}。
- 不要用 H0 残差方差直接作为 σ²，因为会吸收 τ。若必须残差式，先去组均值（within-group time center?）? 在 H0 下 γ_g 是常数，残差 O_{g,t}-μ̂_t 的跨 t 方差包含 γ_g²，如果先对每个 g 减组时间均值，再估方差，会去掉 γ_g，但也去掉噪声的长期成分。但噪声的长期成分就是导致组均值方差的部分，不能去。Fisher 直接估日噪声，不包含 γ。

Q4 h 日重叠：
在参数化模拟里注入 MA(h-1)。选项：
① 拟合 AR/MA：对残差 e_{g,t} 或日向量拟合 MA(h-1) 或 VAR。但 h 可能已知，前向收益重叠导致 MA(h-1)，但 IC 序列可能还受因子自相关影响。可以直接用 **日块循环重采样残差行**，块长 L≥h，保留 MA(h-1)。这是推荐。优点：不需要拟合参数，保跨组相关。块长 L 应至少 h；若 ACF1=0.79，L 应更大。用 Politis-White 自动选 L，下限 h，上限 T/4? 可执行：计算 H0 残差行/组均值 ACF 到 max_lag=min(T/4, 20)，用 Politis-White 截断；L_PW = ceil( (2/3?)? 需公式。Stationary bootstrap 的 expected block length = 1/p。可选 L = max(h, ceil(1+2Σ_{k=1}^{K} ρ_k))? 这不是标准。可以简单用 L = max(h, 2*ceil(ACF1/(1-ACF1))?) 若 AR(1) ACF1=ρ，integrated autocorrelation m=(1+ρ)/(1-ρ)≈8.5 for ρ=0.79. 用户 m_infl≈3.4. 块长 L 可设为 ceil(2*m) ≈17. 但前向 h 可能 5/10/20。需要可执行。推荐：L = max(h, L_PW, ceil(T^{1/3}))? 不要拍脑袋。
- 如果不注入：Q* 偏窄还是偏宽？ 需要分析。现有 Q 统计量基于组均值 μ_g，其方差受时间序列自相关影响。如果模拟 ε 独立同分布（不注入 MA），则组均值 μ*_g 的方差被低估? 因为正自相关使均值方差更大（m_infl>1）。所以 Q* null 分布偏窄（小），observed Q 容易超过，p 偏小，反保守（size 膨胀）。但 Q 的权重 w_g=1/var_g 在每次重估 NW-HAC，如果 O* 独立，NW-HAC 估的 var_g 较小，w_g 较大，Q* 可能？ Q 标准化了，独立模拟下 Q* ~ χ²，而真实正相关下 Q 可能更小（因跨组相关）？ 需分开：时间正相关使每个组均值方差增大，若权重按 HAC 估也增大，Q 是标准化的，可能接近 χ²。但若观测 Q 的权重用 HAC 已校正时间相关，则时间相关主要影响 Q 分布形状。不注入 MA，重估权重会估出 var_g 小，但 μ_g 波动也小，Q* 可能仍 χ²。真实时间相关下 Q 的分布可能更宽? 用户实测 liquidity Qnull95 小，不是大。但 Q4 问若不注入 Q* 会不会偏窄 ⇒ 反保守？ 用户实测 ACF1≈0.79, m_infl≈3.4。如果模拟独立，组均值方差低估 m_infl 倍，但 NW-HAC 权重在模拟中也低估? Q = Σ (μ_g-μ_w)^2 / var_g。如果 μ_g 方差低估 m，var_g 也低估 m，比例不变。所以 Q* 分布可能不变？ 但 var_g 估的是 long-run variance，若独立则估短-run，比例 Q 的分布可能接近 χ²。真实 Q 若跨组相关高，Q 小。不注入 MA 可能使 Q* 偏大（χ²），而观测 Q 可能因跨组相关小，所以 p大，保守。但 Q4 担心偏窄反保守，需要准确回答。
Let's derive: Q = Σ w_g (μ_g-μ_w)^2. w_g=1/var_g where var_g is NW-HAC long-run variance of O_{g,t}? If var_g estimates T*Var(μ_g). Then Q under H0 with independent across g but time correlated has distribution approximately χ²_{G-1} if var_g consistent. So time dependence cancels if weight uses HAC. If simulation omits time dependence and re-estimates HAC on white noise, also Q* ~ χ². So no size distortion? But if H0 simulation uses parametric ε independent and weights re-estimated, Q* null ~ χ² regardless of time dependence? Wait if observed O has time dependence but we use NW-HAC, Q already standardized. Null distribution of Q under H0 with time dependence and cross-group dependence may still not χ² due cross-group. Time dependence alone maybe Q~χ² if weights estimated with HAC. But NW-HAC with lag h-1 may not fully capture ACF1=0.79 if h small. If h=1? Hmm. If not injecting MA, the simulated Q* uses independent residuals but re-estimates HAC; because residuals independent, HAC estimate has high variance and maybe Q* null differs. But main issue cross-group.
The user says 本仓实测组均值 ACF1≈0.79、m_infl≈3.4. If not inject, Q* may be too narrow? Let's think: If ε_t positively autocorrelated, mean over T has variance m times larger. The observed μ_g deviations are larger. But Q weights var_g from NW-HAC should also be m times larger, so Q same. However NW-HAC lag=h-1; if h small and autocorrelation beyond lag h-1, var_g underestimates, Q inflated (observed). In simulation without MA, Q* smaller? Actually observed Q inflated due underestimated var_g, so p small (反保守). If simulation also independent, var_g* estimates white noise variance (smaller than true m? but simulated variance is σ², so var_g*≈σ²; μ* variance≈σ²/T; Q*≈χ²). Observed Q with true autocorr: μ_g variance≈mσ²/T, var_g with lag h-1 maybe catches some, if not enough, denominator too small, Q inflated. So p small. Thus no injection can be anti-conservative if HAC lag insufficient. If HAC lag sufficient, Q~χ². So inject MA to match both numerator and denominator. Recommendation: don't use inflation factor alone because it changes Q distribution non-trivially and weights re-estimated. Use block resampling of residual rows with L≥h and ≥ estimated dependence. Or fit MA(h-1) and simulate; if HAC lag=h-1, MA(h-1) is enough for theoretical overlap. But IC ACF1=0.79 suggests beyond MA(h-1)? Actually h 日前向收益重叠导致 O_t 和 O_{t+h-1} 重叠，MA(h-1) 截尾。若 h=5，MA(4) 理论上滞后>4 为0。但 ACF1=0.79, m_infl=3.4 可能 h 大? If h=10, MA(9) 可有 ACF1 high. m_infl for MA(q) with q=9 maybe ~? If equal weights, m= (1+2Σ(1-k/q)ρ_k)/... Not sure. So use L≥h.
- 选项③ inflation factor: 只乘 σ 不改变自相关，HAC 权重重估会不匹配，不推荐。除非你固定权重不重估，且只用近似。会造错。

Q5 parametric vs block bootstrap 不同信谁：
- 两者回答同一零假设的不同模拟。若冲突，先判断哪个 DGP 更接近 H0 下的真实数据结构。Block bootstrap 是半参数，保留观测的跨组相关、异方差、时间依赖，但 H0 强制方式（平移）可能不精确； parametric bootstrap 若模型正确可更高效，但若 ε 模型错（独立、同方差、无重叠、多隶属）则失效。
- 本仓多隶属/重叠：一股可属多组，导致 O_{g,t} 之间不是简单独立噪声，跨组相关可能由同一股票重叠引起。参数化 DGP 若假设 ε 独立或简单 Σ 可能失效。日向量 block bootstrap 天然保留观测到的跨组相关和重叠结构，只要 H0 强制不破坏它。因此若冲突，优先信 **能保留同日跨组相关和多隶属的 block bootstrap**，但要用正确 H0 强制（估计日 FE 或平移）和重估权重。参数化 bootstrap 仅在通过已知红样本校准（size 接近 nominal、power 合理）时才信。
- 标准实现：R RLRsim 用于检验方差分量（LRT/RLRT），pbkrtest PBmodcomp, varComp, lme4 bootMer; Python statsmodels MixedLM 没有边界方差分量 LRT 的 bootstrap? statsmodels VarianceComponents 是 ANOVA 方差分量估计，不是检验。但这些都不处理同日跨组相关、MA 重叠、多隶属。不能直接照搬。可参考 RLRsim 的模拟思路：在 H0 模型下模拟响应，重估模型，计算 LRT。但你的模型需要自定义。
- 多隶属/重叠：如果一股属于多组，组内 IC 不是独立观测，组间相关由共享股票导致。参数化 DGP 若从个股层面生成？ 更好的参数化 bootstrap 应该在个股层面生成因子/收益？ 但太复杂。半参数日向量 block 保留组间相关。因此回答：会失效如果参数化忽略多隶属；除非你在 DGP 中显式建模个股到组的映射并模拟个股收益/因子。推荐半参数。

Q6 可观测信号证明按你判的做是错的：
需要给可观测信号，不要「出问题回滚」。要能自动通路。例如：
- 用已知红样本/安慰剂校准：在 H0 合成数据上，检验 p 值均匀。若 nominal α=0.05 的拒绝率在 100 个 H0 数据集上 >0.10 或 <0.01（保守），则零分布错。具体可执行：生成已知 τ=0 的多组 O，保跨组相关 ρ=0.85 和时间 ACF1=0.79，跑你的 parametric bootstrap；若 95% 分位与观测 Qnull95 相差 >20% 或 KS p<0.01，则错。
- 用已知会红的样本：合成 τ>0 的组效应，效应大小使 LRT power 0.8；若你的 p 在 80% 样本不 <0.05，则错（功效不足）。
- 检查残差行协方差：模拟 O* 的跨组相关矩阵与 H0 观测残差相关矩阵差异。若 Frobenius 范数或最大元素差 >0.05/0.1，则丢相关，错。
- 检查 ACF：模拟 O* 的组均值 ACF1 与观测 H0 残差 ACF1 差 >0.1，或 m_infl 差 >20%，则时间依赖注入错。
- 检查 σ²：Fisher 近似校准：在 H0 下对每个 (g,t) 用置换因子秩与收益秩估计 Spearman 方差，与 1/(N-1) 比；若系统偏差 >20% 或覆盖区间不含1，则 Q3 错。
- 检查多隶属：若一股属多组，模拟 O* 的组间相关矩阵应保留；若模拟的组间相关与观测的组间相关（在 H0 残差）差 >0.1，则错。
- 检查权重：重估 w_g 的分布：若 w_g* 的 p95/p05 比观测 w_g 大 5 倍或小 5 倍，Q 统计量不稳定，错。
- 检查 p 值 vs 非参 block：若两者在已知 H0 上拒绝率差异 >0.03，且无法归因于 DGP 错设，则错。
- 自动通路：将这些作为测试套件/CI，不是日常盯。

需要给出「动手条件 / 停手条件 / 什么观察算我错了」。可组织。

还要直接给结论 + 可执行形状。需要可能包括伪代码。

注意用户要求「⭐ 直接给结论 + 可执行形状（要能照着写代码）。写清「动手条件 / 停手条件 / 什么观察算我错了」。」 所以回答应结构清晰，先总结论，然后 Q1-Q6。每个给配方/判据。最后动手/停手/错误观察。

需要确保不造数，引用反制。可以引用「未核就写未核」「喂靶必须先喂已知会红的样本」「一个不在自动通路上的断言 = 不存在」等。

需要批判拟实现。主要批判点：
1. 拟 H1 模型 O=μ_t+γ_g+ε 若 ε 独立跨组，错，会丢同日跨组相关和多隶属，导致 Q null 与 liquidity 真 null 不同。必须把 ε_t 当 G 维向量，保同期协方差。
2. H0 下 μ̂_t 不是关键，因为 Q 对公共日效应不变；但残差必须按日整行处理。不要逐组独立估 σ。
3. σ² 不要直接用 H0 残差方差，会吸收 τ。推荐 Fisher/设计基尺度 + 残差相关结构。
4. h 重叠用日块/MA，不用简单膨胀。
5. 统一 bootstrap，不依赖 LRT 渐近。
6. 统计量推荐 Q 或 REML LRT？ Need decide. I think recommend: 主检验统计量用 **MoM Q** 还是 **LRT**? Design says use τ_a parametric bootstrap/LRT. User asks Q2. We can say: 若目标是轴级 omnibus 且现有 Q 已实现，推荐用 Q 作为统计量 + 参数化/半参数 H0 bootstrap；不要用 Q 的渐近 p，也不要用 MoM τ²>0 作为最终 p。LRT 可作为次选，但必须写完整协方差，否则不如 Q。文献②说多个方差分量无现成 LRT，但你这轴级只有一个 τ_a，不是多个；不过如果你同时检验多个轴，那是多个方差分量，确实不要依赖标准 LRT。统一走 bootstrap 是正确裁。
But design explicitly says parametric bootstrap / LRT. Could use LRT statistic with parametric bootstrap. Need maybe say: 如果必须遵循设计书，统计量用 REML LRT（不是 Q），零分布由 parametric bootstrap 保 day FE+多隶属+h重叠生成；不要查 chi-bar 表。但如果你不打算写 H1 REML 的 Σ，那就用 Q，别假装 LRT。正面裁：推荐 **半参数 H0 bootstrap + Q** 先落地；同时并行实现 REML LRT 作为对照，若两者在已知红样本上 size/power 一致则选 LRT（功效更高）。但不能只靠 LRT 渐近。

Need give concrete formulas.

Let's define notation:
- O matrix T×G. Some missing due N_{g,t}=0. Need handle missing. For H0 μ_t, if some groups missing, use available groups. For residual, missing remains missing. In simulation, preserve missing pattern? If N_{g,t}=0, O missing; simulation should also missing. Resampling rows with missing pattern? Better use observed residual rows and missing mask; if a group missing at t, e missing. When resampling, carry missing mask with row? If block resampling rows, missing pattern preserved. But if dates resampled, N_{g,t} changes; for Fisher σ, need N at resampled date. Could use row-specific N vector. If circular block, carry N row too. Then O*_{g,t}=μ̂_t + e*_{g,t} where e* is resampled from standardized residual and scaled by σ_{g,date}? Hmm.
Simpler: For H0 bootstrap, we don't need σ if we resample residual rows. We resample observed H0 residuals E_t (G vector) from original dates. Then O*_t = μ̂_t + E_{s(t)} (or block). This automatically preserves N? Not exactly because μ̂_t at new date and residual from old date has noise scale for old N, not new N. But if we resample dates, the N_{g,date} pattern should be carried with residual. Since μ̂_t is common, O*_{g,t}=μ̂_t + E_{g,s(t)}. The noise scale is from old date s, but the assigned new date t has possibly different N. In Q, weights use O* time series; μ_t common cancels. For组均值差异, only mean of E over resampled dates matters; N pattern not crucial? But if N varies, heteroskedasticity matters. Better: resample date indices s(t) and set O*_{g,t}=μ̂_t + E_{g,s(t)} * (σ_{g,t}/σ_{g,s(t)})? This scales noise to new date. σ from Fisher based on N. This is hybrid. Or resample residuals in time order with same date indices: circular block bootstrap of residual rows and also carry original N row; then O* at new time t uses μ̂_t + E_{s(t)} but the residual's heteroskedasticity corresponds to original date s, not new t. To preserve time assignment, maybe simulate at original dates: For each bootstrap, resample blocks of dates and create O* at those original dates t_s, then Q computed over T resampled dates; μ_t is irrelevant. Actually Q uses μ_g=mean over resampled O*. If we resample dates with replacement, we can just resample H0-centered O* = O - μ_g + μ_w? That's existing nonparam. Parametric with μ_t: O*_{t}=μ̂_t + E_{s(t)}. The new time index t is artificial; N pattern not tied. Q only uses组均值 and HAC over sequence, but if we compute HAC, time order matters. We can set O* sequence by concatenating resampled blocks; the date of each element is s, so μ̂_s + E_s? Wait H0 residual E_s = O_s - μ̂_s. If we resample E_s, to form O* at that resampled position, we can add μ̂_s (the original day FE) or any common μ. Since Q contrasts, common μ values over resampled sequence affect only mean, but time HAC of O* includes μ_s variation. If we add μ̂_s, we preserve day FE variation. If we add μ̂_t artificial, we mix. Better: O* is generated as μ̂_{s}+E_{s} for resampled original dates s. Then O* equals original O at resampled dates? That is just nonparam block bootstrap of O after H0? Wait H0 residual E=O-μ̂. O*=μ̂+E=O. If we resample E and add same μ̂_s, O*=O_s. So it's just resampling O rows. To impose H0 τ=0, we need remove组效应. Existing nonparam does O - μ_g + μ_w. Parametric H0 should remove组效应 by using residuals E=O-μ̂_t (which includes组均值差异? Let's see: μ̂_t common. E_{g,t}=O_{g,t}-μ̂_t = γ_g + ε_{g,t} + (μ_t-μ̂_t). The组均值 of E_g = γ_g + mean ε_g. If τ>0, E contains γ_g. To simulate H0, we must remove γ_g, e.g., center E_g by its time mean? But that removes组均值差异 which includes noise mean. Under H0,组均值差异就是 noise mean, should be preserved? Wait H0 τ=0, γ_g=0, but observed组均值差异 due to noise. In bootstrap null, we need simulate from estimated null distribution. If we use H0 model τ=0, the组均值 differences are from mean ε_g. We should simulate ε with the same time dependence, not remove组均值. If we estimate ε residuals under H0 by O - μ̂_t, those residuals include observed mean ε_g. If we resample them, we preserve observed组均值差异, which under H0 is okay? But if true τ>0, residuals include γ_g, so bootstrap null will be contaminated by true组效应, making null wider (conservative). To force H0, we need remove组 effects estimated under H1? Existing nonparam subtracts μ_g and adds μ_w, removing all组均值 differences. That forces H0 exactly but also removes noise mean. In bootstrap null, it's okay to condition on zero组均值? The null distribution should have组均值 differences from noise mean, not zero. Removing them may make null too narrow (anti-conservative?) Let's think. Under H0, μ_g - μ_w = mean ε_g - weighted mean. Its variance is determined by time dependence and cross-group correlation. If we subtract μ_g, we set组均值 differences to zero, then block resampling creates some differences from resampled mean ε. The distribution of resampled组均值 differences has variance equal to Var(mean ε_g) but centered at 0. So it's correct if stationary. Removing observed mean doesn't bias variance, just centers. For parametric bootstrap, we can similarly center residuals by组 to force H0. But if residual time dependence, centering each组 removes mean, slightly reduces variance by factor (T-1)/T. Negligible. So H0 simulation can use residuals E_{g,t} - mean_t E_{g,·}? Wait to force H0 τ=0, we need remove组-specific constant γ_g. The H1 γ_g is constant across t. Under H0,组 mean difference is noise, not constant effect. But in finite sample, any组 mean difference looks constant across t. To simulate null, we can center each组's residual time series to zero: E_{g,t} - \bar E_g. Then resample blocks. This removes any组 constant. That is equivalent to existing nonparam O - μ_g + μ_w. So H0 parametric DGP: e_{g,t}=O_{g,t} - μ̂_t - (\bar O_g - \bar μ?) Actually simpler: form H0 residual after removing day FE and group means: e_{g,t}=O_{g,t} - μ̂_t - (mean_t(O_{g,t}-μ̂_t)). Then simulate O*_{g,t}=μ̂_t + e*_{g,t}. But if we remove group means, the simulated组均值 differences come only from resampled mean of e*. Since e* has zero mean per组, resampled mean has variance ~σ²/T. This matches null conditional on no组 effect. Good.
Wait existing nonparam: O^*_{g,t}=O_{g,t} - μ_g + μ_w. This removes组 means and adds common μ_w. It also leaves day FE μ_t - μ_g? Actually O_{g,t}=μ_t+γ_g+ε. Subtract μ_g=mean_t μ_t+γ_g+mean ε_g, add μ_w. O^*=μ_t - mean μ_t + ε_{g,t}-mean ε_g + μ_w. It preserves day FE deviations. So H0 residual e=ε - mean ε. Simulating O* with day FE μ_t? If we add μ̂_t, we need estimate μ_t. But Q cancels common day FE mean, but HAC uses time variation of μ_t. Does μ_t variation affect Q? Q uses组均值 μ_g only, not time series of μ_t except through var_g estimation? var_g = NW-HAC on O_{g,t} includes μ_t variation. If μ_t is common across groups, it contributes to var_g but cancels in组均值 differences. In Q, w_g=1/var_g. If var_g includes common μ_t variance, all groups get larger var_g, weights smaller, Q smaller. That's important. Existing nonparam preserves μ_t variation. Parametric DGP should include day FE μ_t when simulating O* so that var_g estimates include common day variation. If we simulate O*=μ̂_t+e*, with e* resampled, we preserve μ_t. But if e* centered by组, okay.
So Q1 H0 μ̂_t: estimate day FE robustly. Since Q uses O_{g,t} time series for var_g, μ_t common variation matters. Use weighted cross-group mean μ̂_t = Σ_g w_g O_{g,t}/Σw_g with w_g from H1? But if H0, weights maybe equal? The common μ_t is same for all; any consistent estimate. For residual, e=O-μ̂_t. To force H0, remove组 means from e: e_{g,t} = O_{g,t} - μ̂_t - \bar e_g, where \bar e_g = T^{-1}Σ_t(O_{g,t}-μ̂_t). Then simulate O*_{g,t}=μ̂_t + e*_{g,t}. This preserves day FE μ_t and zero组效应. This is good.
But if μ̂_t uses O itself, then \bar e_g relates to μ_g. Q contrast unaffected by common μ_t mean. Fine.
Weights for μ̂_t: use w_g=1/var_g from observed? Since μ_t common, optimal weights if ε heteroskedastic. Use H0 weights maybe equal? To avoid circular, use weights from H1 Q? But μ_t estimation error adds common noise to all groups? If weights not equal, μ̂_t error has cross-group correlation? It's common, cancels in contrasts. So not critical. Recommend: μ̂_t = 简单等权 mean over available groups for stability, or GLS with w_g. To avoid using H1 weights twice, use equal weights. But if some groups have huge variance, equal mean noisy. GLS better.判据：比较 μ̂_t 的方差和残差行和；若加权导致残差行人为相关，改用等权。 Since Q contrast, choose equal weight for simplicity and no silent dependence on w_g. Hmm.

Q3: If using block resampling of residuals, σ² is implicit. But if we standardize residuals to new N, need σ. We can avoid explicit σ by resampling residual rows from original dates and carrying μ_t. Since Q uses var_g from O* time series, heteroskedasticity preserved by resampled rows. Missing pattern? If we resample rows, original N pattern travels with residual. But new time index t artificial; HAC uses sequence order of resampled blocks. The μ̂_t added should be for original date? If we resample residuals E_s and add μ̂_s, O*=O_s (minus group means). Actually after centering group means, O*_{s}=μ̂_s+e_s = O_s - \bar e_g. That is existing nonparam. So no explicit σ needed. This is nonparam block bootstrap. But user wants parametric. Hybrid: use residuals and block, no σ. Then Q3 answer: If you do日向量块残差重采样，不需要单独 σ_{g,t}；σ 由残差经验分布提供。若必须参数化独立 ε，则用 Fisher 尺度 + 残差相关。推荐前者。

Q4: same.

Q5: conflict.

Need maybe propose concrete algorithm:

Algorithm A (推荐，半参数 H0 bootstrap, 保相关+重叠):
Input: O_{g,t}, N_{g,t}, h, B.
1. For each g, compute μ_g = mean_t O_{g,t} maybe weighted.
2. Estimate day FE μ̂_t. To force H0 and preserve day FE:
   - Let available groups A_t. Use weights w_g^0 from observed H1 Q? But for H0, maybe equal weights. μ̂_t = mean_{g∈A_t} O_{g,t} (or weighted).
   - Compute H0 residual with group means removed: e_{g,t} = O_{g,t} - μ̂_t - \bar e_g, where \bar e_g = mean_{t} (O_{g,t} - μ̂_t) over available.
   This yields e with zero group mean and no group random effect.
3. Time block length L: L = max(h, L_PW(ACF of e), 2) with L≤T/4. Or use stationary bootstrap with expected block length L. For h overlap, L≥h. If ACF1=0.79, L_PW likely ~10-20. 可执行：计算 e 的组平均 a_t = mean_g e_{g,t}; ACF up to K=min(20,T//4); L = max(h, ceil(1+2*sum_{k=1}^K (1-k/(K+1))*acf[k])); 这是 Politis-White? Actually PW optimal block length for bootstrap mean: b_opt = (2 G^2 / (d?))? Hard. We can give simpler: L = max(h, ceil(1+2*sum_{k=1}^{K} acf_k)) with K where acf_k significant. For AR1 ρ=0.79, sum=0.79+0.62+...≈3.8, L≈8.6. Good. m_infl≈3.4, L≈7.8. Maybe.
4. For b=1..B:
   - Generate index sequence s(1..T) by circular block bootstrap of rows: repeatedly choose start uniformly 1..T, take L consecutive row indices modulo T, until length T. This preserves row vector cross-group correlation and within-block time dependence.
   - O*_{g,t}=μ̂_t + e_{g,s(t)}? Wait if we use s(t) for residual, and μ̂_t for new time t, day FE from new t. But for HAC time dependence, sequence order t is block of s, so residual time dependence preserved. μ̂_t should be a common sequence; if we add μ̂_t (new index t) not μ̂_{s(t)}, then common day FE is scrambled independent of residual. Since Q contrast unaffected by μ_t mean but var_g includes μ_t variance. If μ̂_t has its own autocorrelation, scrambling it may affect var_g. Better set O*_{g,t}=μ̂_{s(t)} + e_{g,s(t)} = O_{g,s(t)} - \bar e_g. This is just block bootstrap of H0-adjusted O rows. Then day FE and residual keep same time alignment as original. This is existing nonparam. Yes.
   - But if we resample s(t) blocks, O*_{g,t}=O_{g,s(t)} - \bar O_{g} + \bar O_w? That forces H0 by removing group means. This is exactly nonparam. The parametric version with μ̂_t is essentially the same. Hmm.
Actually existing nonparam already does this:平移每组到公共均值 μ_w: O^*=O - μ_g + μ_w. Equivalent to O - \bar O_g + common. It preserves day FE and residuals aligned. So why need parametric? The only difference is H0 μ_t estimation and noise σ. The existing nonparam may be sufficient and already preserves cross-group correlation. The problem is Qnull95 for liquidity too small? But that's not p? Wait Qnull95 is 95th percentile of Q under null from bootstrap. If liquidity Qnull95≈2.4-3.3, and chi-square p95≈9.5. That means under H0 simulation, Q* is much smaller. If observed Q for liquidity? If observed Q also small, p maybe okay. The concern: same G=5 size axis Qnull95≈9.4-11.5. The null distribution depends on cross-group correlation; high correlation shrinks Q. That is expected. The design wants parametric bootstrap/LRT maybe to handle boundary? Maybe existing nonparam is actually correct for cross-group correlation. But user asks implement v4 E3 parametric. We need critique.

Maybe the real issue: H0 "τ_a=0" means组随机效应 SD zero. Under H0,组间 IC 无差异. But if cross-group correlation high,组均值 differences are small even if τ=0? Q distribution small. The nonparam block bootstrap平移 groups to common mean and resamples days. It preserves cross-group correlation. So Qnull95 small for liquidity is correct. Size axis Qnull95≈9.5 because cross-group correlation low. So existing非参 may be fine. Why design says use parametric bootstrap/LRT? Because Q asymptotic p not valid due boundary? But nonparam bootstrap with Q can be valid. However H0 forcing by translating each group to common mean may not preserve the correct null when cross-group correlation high? It does. The problem: Qnull95 for liquidity too small means high cross-group correlation. That is a feature, not bug. But user says "疑 liquidity 的组 IC 跨组相关更高 ⇒ 真 null 更紧（已查清方向）". So maybe they already know. They want v4 E3正解: parametric bootstrap/LRT. We need answer whether拟参数化 DGP correct. It may be wrong because independent ε loses cross-group correlation; if they implement as written, they'll get Qnull95≈χ², not liquidity true null. So we should say: your DGP as written is probably wrong if ε drawn independently across g. Must draw ε_t as vector with cross-group covariance. But if you instead use residual row block, it reduces to existing nonparam. So maybe the correct parametric DGP must model cross-group covariance and day FE, not independent.

Need discuss LRT chi-bar-square dependence on random effects correlation. In your model, ε_{g,t} can have cross-group correlation. The LRT null distribution for τ=0 depends on this correlation. Therefore cannot use chi-bar tables. Parametric bootstrap must simulate ε with estimated cross-group correlation. If you simulate independent, LRT null wrong.

Q1 specific:
- H0 model: O_{g,t}=μ_t+ε_{g,t}; ε_t ~ G-vector with mean 0, covariance Σ_t or Σ and MA(h-1). H0 μ_t: GLS with Σ_t^{-1}. If Σ_t approximated by pooled cross-group covariance Σ, μ̂_t = (1'Σ^{-1}1)^{-1}1'Σ^{-1}O_t. But since Q contrasts, equal weights often fine. Recommendation: estimate μ_t by cross-group weighted mean with weights w_g from observed H1 Q? Actually GLS weights are w_g=1/Σ_{gg} if Σ diagonal; with cross-group correlation, GLS weights differ. But μ_t common, Q invariant to μ_t mean but not to var_g estimation. To preserve common day FE in O*, use observed day mean. I'd say: for H0 simulation, μ̂_t = simple mean across non-missing groups. If you want GLS, use w_g=1/var_g (H1) but don't let missing pattern create negative correlations. The判据: simulated common component should match observed cross-sectional mean's ACF and variance; if not, adjust.
- σ²_{g,t}: If you simulate independent ε, use Fisher-z null variance σ²_{g,t}=1/(N_{g,t}-1) for Spearman. If you simulate residual rows, no explicit σ. If hybrid, standardize residuals by σ_{g,t}^{Fisher}, resample rows, rescale.
- MA: simulate ε_t as MA(h-1) with multivariate innovations? For each g, ε_{g,t}=Σ_{k=0}^{h-1} θ_k η_{g,t-k}, with innovations cross-group correlated. But h overlap theoretical MA(h-1) with equal weights? Actually if h日前向收益 r_{t→t+h}=Σ_{j=1}^h ret_{t+j}, then O_t=rankcorr(f_t, Σ_{j=1}^h ret_{t+j}). O_t and O_{t+k} share h-k return days for k<h. The dependence is not simple MA(h-1) with innovations; it's overlapping sums. But can be approximated by MA(h-1). To inject exactly, simulate daily returns? Too complex. Block resampling residual rows with L≥h is robust. If parametric, fit MA(h-1) per group and cross-group innovation covariance. But G large. Recommend block.

Q2: statistics:
- Q is a quadratic form with estimated weights. Under H0 with cross-group correlation, not χ². Bootstrap can calibrate.
- LRT: if you implement H1 with τ_a², H0 τ=0. For one variance component, LRT null is chi-bar-square 0.5χ²_0+0.5χ²_1 under independent normal; but with cross-group correlation and estimated weights, no. Multiple variance components simultaneously zero: mixture of chi-squares with weights depending on correlations. No closed form. So bootstrap.
- MoM τ̂²>0: It's a point estimate, not a test. Testing τ²>0 using τ̂²>0 has size ~0.5 if no correction? Actually under H0, MoM τ̂²=max(0,Q-(G-1))/C, so P(τ̂²>0)=P(Q>G-1)≈0.5 for χ². Not valid. So don't use as test statistic without bootstrap. Q better.
- 正面裁：统一走 parametric/semiparametric bootstrap。统计量选择：若已有 Q 代码且不想写 REML，选 Q；若你能写 H1 REML 并显式建模 Σ+MA，选 LRT；两者都用同一 bootstrap 零分布。不要查 chi-bar/χ² p。不要用 MoM τ²>0 直接判。

Q3:
- 推荐混合：Fisher-z 作为尺度先验，残差日向量块作为相关结构。具体：对每个 (g,t)，σ_{g,t}^2 = 1/(N_{g,t}-1) (Spearman null) 或 z 尺度 1/(N-3)。标准化 e_{g,t}= (O_{g,t}-μ̂_t-\bar e_g)/σ_{g,t}。日块重采样标准化残差行。O*_{g,t}=μ̂_t + σ_{g,t} e^*_{g,t}。但注意如果日块重采样的是标准化残差行，σ_{g,t} 随新 t 变化，我们 rescale。这样既避免残差方差吸收 τ，又保留相关。判据：在 H0 合成数据（τ=0，N 分布同实际）上，O 的边际方差与 Fisher 近似匹配；若 KS 检验 p<0.01，改用置换校正。
- 如果 N 小/并列严重：用置换/精确方差表。动手条件：计算并列率；若 >10% 或 N<20 占比>5%，不要用 Fisher 主，改用 jackknife/permutation。停手条件：在校准 H0 上 Fisher 方差与经验方差比在 [0.8,1.25] 内且覆盖 95%。观察错误：经验/理论方差比 >1.5 或 <0.67 在 liquidity 轴。

Q4:
- 推荐日块循环重采样残差行，L=max(h, L_dep)。不要只乘膨胀因子。若必须参数化，拟合 MA(h-1) 且用跨组相关创新，或对残差行用 VAR/MA。判据：模拟 O* 的组均值 ACF 与观测 H0 残差 ACF 差 <0.1，m_infl 差 <20%。不注入会导致 HAC 权重与分子不匹配，若 HAC lag 不足，Q* 偏窄，反保守；若跨组相关高，独立模拟会使 Q* 偏大，偏保守。具体方向取决于哪项主导，所以不要猜，用校准。
- 实测 ACF1=0.79, m_infl=3.4 ⇒ L 至少 h，且不能小于能覆盖 m_infl 的块长。可用 L=max(h, ceil(m_infl*2))? 3.4*2=7. 若 h 大取 h. 若 h=5, L=10; h=20, L=20.

Q5:
- 冲突时信谁：先信保留 **同日跨组相关 + 多隶属 + 时间重叠** 的那个。通常是日向量 block bootstrap。参数化若独立则不信。如果参数化显式模拟个股到组映射、跨组协方差、MA，则可信，且功效更高。
- 标准实现：RLRsim/pbkrtest 检方差分量，但假设独立/嵌套/简单 LMM，不处理同日跨组相关、多隶属、MA。statsmodels VarianceComponents 估计方差分量，不检验边界。不能直接对照。可对照它们的 API 思路，不可照搬分布。
- 多隶属：一股属多组 ⇒ 组间 IC 相关来自共享股票，且噪声不是独立。参数化 DGP 若从组层独立生成，失效。要么在个股层生成 f/r 并重算 O，要么用半参数行重采样。推荐后者。

Q6:
- 列出可观测信号。需要具体阈值。例如：
  1. 已知红样本：生成 H0 τ=0 数据（保 ρ=0.85, ACF1=0.79）。跑 200 次，α=0.05 拒绝率应在 [0.02,0.08] 若 nominal 0.05。若 >0.10 反保守，若 <0.01 过保守，则错。
  2. 已知效应样本：合成 τ=0.1? 需要定义效应大小。使 LRT 渐近 power 0.8。若你的检验在 100 次中 <50 次拒绝，则功效不足，错。但需要已知会红样本。可以给：在 O 上加 γ_g ~ N(0,τ²)，τ 取使 Q 期望超过 p95 2倍。若 p<0.05 比例 <0.8，则错。
  3. 相关保持：模拟 O* 的跨组相关矩阵与 H0 残差 E 的跨组相关矩阵；最大绝对差 >0.1 或 Frobenius >0.2，则 DGP 丢相关。
  4. ACF 保持：模拟 O* 组均值 ACF1 与观测差 >0.1 或 m_infl 比 <0.8 或 >1.25，则时间依赖注入错。
  5. σ 校准：Fisher 理论日方差与经验置换方差比的中位数不在 [0.8,1.25]，则 Q3 错。
  6. 权重稳定：w_g* 的 90% 区间跨度 >10 倍观测 w_g，则 Q 统计量不稳。
  7. 多隶属：若一股属多组，模拟 O* 的组间相关中由共享股票产生的部分与观测差 >0.1，则参数化失效。
  8. 与非参 block 的 H0 分位数：在已知 H0 数据上，Qnull95 差 >20% 且你的参数化未通过上述校准，则错。
- 这些必须在自动通路（CI/测试脚本）中，否则不存在。

Need also mention "阈值不能给被约束方看见" maybe not relevant. Could mention thresholds in校验脚本内部，不给策略调参者。

Need ensure final answer not too long? Desired oververbosity 5. But complex. We can be thorough but concise. Maybe use headings and bullet lists. Need "直接给结论 + 可执行形状". We can start with bold conclusions.

Let's craft final.

Maybe include a "总判" section:
- 拟 DGP 不完整；若 ε_{g,t} 独立抽，错。
- 正确形状：H0 残差按日整行（G-vector）处理；用日块循环重采样残差行；μ_t 可用跨组均值；σ 用 Fisher 尺度做标准化，不直接用残差方差；L≥h 且由 ACF 定。统一 parametric/semiparametric bootstrap，不用渐近 p。统计量 Q 或 LRT 均可，但零分布必须同一 DGP bootstrap。多隶属用半参数行重采样，参数化需个股层模拟。

Then Q1-Q6.

Let's flesh Q1 with pseudo-code.

Q1 pseudo-code:
```
# input O[T,G], N[T,G], h, B
# 1. day FE
mu_t = nansum_g w_g O[t,g] / nansum_g w_g   # w_g = 1/var_g_obs or 1
# 2. H0 residual: remove day FE and group constant
E[t,g] = O[t,g] - mu_t
Ebar[g] = nanmean_t E[t,g]
E0[t,g] = E[t,g] - Ebar[g]
# 3. standardized residual if using Fisher
sigma[t,g] = 1/sqrt(N[t,g]-1)  # Spearman; if z scale use 1/sqrt(N-3)
Z[t,g] = E0[t,g] / sigma[t,g]
# 4. block length
L = max(h, L_acf, 2)
# 5. bootstrap
for b:
  idx = circular_block_indices(T, L)
  for t,g:
     Ostar[t,g] = mu_t + sigma[t,g] * Z[idx[t], g]   # if rescale
     # or simpler Ostar[t,g] = O[idx[t],g] - Ebar[g] + mu_w
  compute w_g* = 1/NW-HAC(Ostar[:,g], lag=h-1)
  Qstar = ...
```
But if we use `mu_t + sigma[t,g]*Z[idx[t],g]`, the residual comes from idx but rescaled to new t. This preserves cross-group correlation because same idx row. Preserves time dependence because idx block. Good.
If missing: use nan; if Z missing, keep missing; Q computed on available. But resampling rows with missing pattern? If Z idx missing for group at new t, Ostar missing. That may change N pattern. Better use original N for sigma at t, but Z from idx may be missing if original row idx had missing. If new t group is not missing but idx row missing, then Ostar missing artificially. To avoid, restrict to dates where all groups? Not always. Could impute? Cannot造数. Maybe resample only complete rows? But G up to 33, missing rare? Need handle. If missing, use available groups per row and preserve row missing mask? If new t has group available but idx row missing, we can't generate. Could set missing; then Q uses fewer. That's okay if missing pattern random. But could bias. Alternative: for each group independently? no loses cross. For missing, use per-group residual pool but same date index where available. Complex. We can mention: 缺失日必须显式建模；不能静默填。推荐只对完整行做日块重采样，或按缺失掩码层。若缺失>1%，需要单独处理。 
Maybe not overcomplicate.

Q2: maybe give table.

Q3: hybrid formula:
- Spearman null Var ≈ 1/(N-1). For Fisher z, Var(z)≈1/(N-3). Since O is Spearman, use 1/(N-1). If using z transform, simulate z then inverse.
- Mixed: scale from Fisher, correlation from residual row block.
- 判据: H0置换校准. If N小/并列, use permutation variance per (g,t) or grouped.

Q4: block length formula:
```
K = min(20, floor(T/4))
acf = autocorr(mean_g E0[t,g], K)
L = max(h, ceil(1 + 2*sum_{k=1}^K (1-k/(K+1))*acf[k]), 2)
L = min(L, floor(T/4))
```
If m_infl=3.4, L maybe around 8. Use L≥h. If h=20, L=20.
Not inject: can be anti-conservative if HAC lag < dependence; can be conservative if cross-group correlation omitted. So don't use.

Q5: standard implementations not enough.

Q6: signals.

Need also mention "动手条件 / 停手条件 / 什么观察算我错了" maybe at end:
- 动手条件：已有 H0 残差行矩阵、N、h；能跑 200 次 H0 校准；能计算跨组相关和 ACF；有已知红样本生成器。
- 停手条件：H0 校准的拒绝率在 [0.02,0.08] for α=0.05；相关/ACF 误差阈值通过；Qnull95 与非参 block 差 <20%；否则停。
- 什么观察算我错了：上述信号。

Need be careful with "thresholds cannot be seen by constrained party" maybe mention keep thresholds in CI not exposed.

Let's also address "LRT 极限分布依赖随机效应间相关" — yes, because ε_t cross-group correlation changes信息矩阵 and null distribution. So parametric bootstrap must simulate that correlation. If independent, LRT size wrong.

Need maybe mention "boundary problem": For τ=0, LRT statistic has 0.5χ²_0+0.5χ²_1 for one variance component. But if multiple axes simultaneously, chi-bar-square mixture weights depend on covariance. So no standard table. Bootstrap.

Need maybe mention "MoM τ̂²>0" not a test. Under H0 P(τ̂²>0)≈0.5, so cannot use >0 as rejection.

Need maybe mention "Qnull95 liquidity 2.4-3.3 vs size 9.4-11.5" — this is expected if cross-group correlation high. The correct null distribution should track observed cross-group correlation. Your parametric DGP if independent will make liquidity Qnull95 jump toward size/χ², which is a red flag. Use this as calibration: if your new parametric bootstrap changes liquidity Qnull95 from 2.4-3.3 to ~9.5, you've destroyed the cross-group correlation and are wrong.

Let's include that as key.

Need maybe mention "多隶属/重叠" — If a stock belongs to multiple groups, then组内 IC O_{g,t} and O_{h,t} share stocks. The cross-group covariance can be positive/negative. Parametric DGP at group level cannot derive it unless you model stock-level. So if you don't want to model stock-level, use row block bootstrap. If you must parametric, simulate at stock level: for each t, generate factor ranks and returns with group memberships? That is heavy but possible: nonparametric bootstrap of stocks within day? But H0 τ=0 means no group effect; you can resample stock-level (f,r) pairs within group? Hmm. Actually O_{g,t} computed from stocks. To parametric bootstrap under H0, you could permute factor values across stocks within each group? That breaks cross-group? The existing nonparam at O level is easier. Multi-membership means O rows not independent; row block preserves.

Need maybe propose "known red sample" generator:
- H0 red? Actually "喂靶必须先喂已知会红的样本，证明它真会红" means to validate test, generate data with known τ>0 and see p < 0.05. So include.

Need maybe mention "未核就写未核" — if you can't test, mark unverified, don't claim.

Let's structure final:

```
总判：
1. 你的 DGP 只有写成 O*_t = μ_t + ε*_t, ε*_t 是 G 维且保 Σ_cross + MA 才可能对；写成逐 g 独立抽 ε*_{g,t} 是错的。
2. 推荐落地：半参数日向量块 bootstrap。参数化只参数化均值/H0，残差用日块重采样。统计量先用 Q，零分布 bootstrap；LRT 作为对照，不查 chi-bar。
3. σ：Fisher 做尺度，残差行块做相关；不直接用 H0 残差方差。
4. h 重叠：日块 L≥h，不用膨胀因子。
5. 多隶属：参数化组层 DGP 失效；用行块或个股层模拟。
```

Then Q1-Q6.

Let's write Q1 in detail.

Q1:
- 对的必要条件：ε* 必须保留 Cov(ε_{g,t}, ε_{h,t}) 和 MA(h-1)。否则错。
- 推荐配方 (半参数):
  1. μ̂_t: 每日可用组等权均值；若要 GLS，用 w_g=1/var_g，但 Q 对公共 μ_t 的均值不敏感；判据：μ̂_t 的 ACF 和方差与观测跨组均值一致。
  2. E=O-μ̂_t; 去组常数 E0=E-mean_t E; 标准化 Z=E0/σ_{g,t}^{Fisher}.
  3. 日块循环重采样 Z 的行；O*_{g,t}=μ̂_t+σ_{g,t} Z^*_{g,t}。如果不想显式 σ，O*=O_{idx}-mean_g O + common。
  4. 每次重估 w_g^* 和统计量。
- 若纯参数化：ε_t ~ N(0, Σ) with Σ 从 E0 估，且 ε_t 有 MA(h-1) 或 VAR; μ_t GLS. 但 G 大时 Σ 不稳定，推荐半参数。

Q2:
- 统一 bootstrap yes. 统计量推荐 Q if existing; LRT if full likelihood. MoM τ²>0 不能直接检验.
- Table.

Q3:
- 推荐混合. Formula. 判据.

Q4:
- 推荐日块/MA. 不注入后果: 取决于 HAC 权重，可能反保守也可能保守；用校准判定。实测 ACF1=0.79 ⇒ L至少 h，且通过 ACF 校准。

Q5:
- 信半参数 block if conflict. Standard implementations don't cover.

Q6:
- Signals with thresholds.

Finally "动手/停手/错误观察" summarize.

Need ensure not too verbose but enough. Desired oververbosity 5. We can be around 2000-3000 Chinese chars? Actually complex. Maybe 4000-5000. Fine.

Let's draft final in Chinese.

Need mention "阈值不能给被约束方看见" maybe in Q6: thresholds in CI, not exposed.

Let's produce final.
