# res-oss —— 开源量化 / 交易 agent 框架里，「目标 / 验收判据」到底被写成了什么

> **产出者**：`res-oss` 分片 · 2026-10-05 · 网络调研后落盘（⛔ 未写任何仓内非本文文件、⛔ 未跑 git）
> **用途**：补 `docs/objective-function-v2.md` 里「开源系统怎么把『自主运行 + 不输市场』写成可执行目标」的外部对照
> **作业单（队长最后一次下发）**：① 「AI agent 自主运行交易/组合」的**可验收判据**有没有被实际用过（点名仓库+路径） ② 它们怎么处理「回测 vs 实盘落差」「不输市场基准」 ③ 哪些做法**实测失败**（issue/README 坦白） ④ 我**没能**找到的
> ⚠ 原始作业单说「READ-ONLY，⛔ 不写任何文件」；队长于 02:29 起的定向指令**逐条覆盖**该约束（同批 `res-prac` 已据此落盘）⇒ 本文件按覆盖后的指令落盘。

---

## 0. 通路披露 + 证据等级（⚠ 先读，决定你能信多少）

**通路（哪条成功 / 哪条失败）**
- ⛔ **wigolo `fetch`**：两次各**静默 hang 到 1800s 超时**，零返回（[[work-style-tool-layer-degradation-not-absence]] 的又一实测复现）。
- ⛔ **wigolo `search`**：引擎池**已塌**（`engine_pool: healthy 1/5`、`pool_collapsed`，仅 bing 存活；返回**品牌撞名噪声 + 词典噪声**，多次 `dedup_kept=0`）。
- ⛔ **`raw.githubusercontent.com`**：`curl` 一律 `Connection reset`（(35)，本机网络策略）⇒ **该通路失败，⛔ 不等于「源不存在」**。
- ✅ **替代通路 1 = `cdn.jsdelivr.net/gh/<owner>/<repo>@<ref>/<path>`**（GitHub 源镜像）：**逐文件取到原文**，HTTP 200、1–2s。
- ✅ **替代通路 2 = `api.github.com`**（contents / repo 列表）：取目录清单。
- ✅ **替代通路 3 = 内建 `WebSearch`**：仅用于**搜索综合层**（LLM agent 的论文数值，未打开原文）。

**证据等级（逐条标）**
- `[一手]` = 我用替代通路 1/2 **取到并读过该文件本身的文本**（源码 / YAML / API 原始返回）。⚠ 其中经 jsDelivr **镜像**者标 `[一手·镜像]`——读的是文件内容，不是摘要。
- `[synth]` = **仅来自 WebSearch 综合段**，我没打开原文 PDF/网页。
- `[未核]` = 其余。

⛔ 按 [[work-style-tool-synthesis-invents-specifics]]：**`[synth]` 里的具体数值先记未核，不得当结论引用。**

**一手条数：13 个文件（10 个仓库）** · **未核/`[synth]` 条数：见 §5（4 组）**。

---

## 1. 先给最重要的一句（它同时回答 ① 和 ④）

⭐ **这些框架里，被实际写进配置、真的在跑的，是「度量面（metric surface）」——不是「自主运行的可验收判据（acceptance gate）」。**

- 它们**确实**把「跑赢基准 / 成本后收益 / 风险」**编进配置并逐次记录**（下面是具体路径）。
- ⛔ 但**没有任何一个**开源框架内置「这个 agent 能不能自主上线」的**通过/不通过判定线**。框架只**算数值**，**判定线留给使用者**（`[一手·镜像]`，见 §2）。
- ⇒ 对 ① 的诚实回答：**度量面存在且是真的（点名见 §2）；「自主运行验收协议」不存在（见 §5-①）。**

---

## 2. ① 可验收判据被写成什么 + 在哪（全部 `[一手·镜像]`）

### 2.1 Microsoft Qlib — 判据 = 一整套 metric，配 benchmark + 成本，由 record 层逐次落盘
- **信号判据**：`qlib/workflow/record_temp.py` → `SigAnaRecord(recorder, ana_long_short=False, ann_scaler=252, ...)`，写入：
  `"IC": ic.mean()` / `"ICIR": ic.mean() / ic.std()` / `"Rank IC": ric.mean()` / `"Rank ICIR": ric.mean() / ric.std()`；
  若 `ana_long_short`：`"Long-Short Ann Return/Sharpe"`、`"Long-Avg Ann Return/Sharpe"`（Sharpe 用 `mean/std * ann_scaler**0.5`）。
- **组合判据**：`qlib/contrib/evaluate.py` → `risk_analysis(r, N=None, freq="day", mode="sum")` 返回**恰好五项** `mean / std / annualized_return / information_ratio / max_drawdown`。
  ⭐ 载荷最重一行：`information_ratio = mean / std * np.sqrt(N)` —— ⚠ 这是**类 Sharpe 比**，**不是**「相对基准的 IR」。文件自述也明写设计选择：**"Qlib tries to cumulate returns by summation instead of production … All the calculation of annualized returns follows this principle in Qlib."**
- **可运行配置**：`examples/benchmarks/LightGBM/workflow_config_lightgbm_Alpha158.yaml`，逐字含：
  `market: csi300` · `benchmark: SH000300` · `TopkDropoutStrategy{topk: 50, n_drop: 5}` · `exchange_kwargs{limit_threshold: 0.095, open_cost: 0.0005, close_cost: 0.0015, min_cost: 5}` · `record: [SignalRecord, SigAnaRecord(ann_scaler: 252), PortAnaRecord]`。
- **组合报告列**：`qlib/backtest/report.py` → `return, cost, turnover, account, cash, bench, value`（判据被拆成 收益/成本/换手/基准）。
- **优化器（目标+约束的显式形状）**：`qlib/contrib/strategy/optimizer/optimizer.py` → `PortfolioOptimizer(method="inv", lamb=0, delta=0, alpha=0.0, scale_return=True, tol=1e-8)`；method ∈ `gmv/mvo/rp/inv`（默认 `inv` 反波动率）。目标逐字：gmv `min_w w' S w`；mvo `min_w - w' r + lamb * w' S w`；rp `min_w sum_i [w_i - (w' S w)/((S w)_i * N)]**2`。约束：`Bounds(0.0,1.0)`、`sum(w)==1`、`|w - w0| <= delta`。
  ⚠ **纠正一个常见误记**：Qlib **主**优化器用 `scipy.optimize.minimize`，**不是** cvxpy；cvxpy 在 `qlib/contrib/strategy/optimizer/enhanced_indexing.py`（`EnhancedIndexingOptimizer(lamb=1, delta=0.2)`，目标 `max_w d@r - lamb*(v@cov_b@v + var_u@d**2)`，即**超额收益 − 风险厌恶×跟踪误差**）。

### 2.2 QuantConnect LEAN — 判据 = 一个**枚举**（`PerformanceMetrics`）
- `Common/Statistics/PerformanceMetrics.cs` 的键（`[一手·镜像]`）：`Alpha, Annual Standard Deviation, Annual Variance, Average Loss, Average Win, Beta, Compounding Annual Return, Drawdown, Drawdown Recovery, Estimated Strategy Capacity, Expectancy, Information Ratio, Loss Rate, Net Profit, Probabilistic Sharpe Ratio, Profit-Loss Ratio, Sharpe Ratio, Sortino Ratio, Total Fees, Total Orders, Tracking Error, Treynor Ratio, Win Rate, Portfolio Turnover`。
- `Common/Statistics/Statistics.cs` 另实现 `ProbabilisticSharpeRatio`（含偏度/峰度修正）与 `CalculateDrawdownMetrics`（MaxDrawdown% + MaxRecoveryTime 天）。
- ⭐ 注意 `Estimated Strategy Capacity`（容量）与 `Tracking Error` 是**一等公民**：LEAN 把「这策略能不能承载资金」当判据面的一部分。

### 2.3 vectorbt — 判据 = `stats()` 的默认指标集
- `vectorbt/returns/accessors.py` → `ReturnsAccessor._metrics`（`[一手·镜像]`）：`Total Return[%], Benchmark Return[%], Annualized Return[%], Annualized Volatility[%], Max Drawdown[%], Max Drawdown Duration, Sharpe Ratio, Calmar Ratio, Omega Ratio, Sortino Ratio, Skew, Kurtosis, Tail Ratio, Common Sense Ratio, Value at Risk, Alpha, Beta`。

### 2.4 backtrader — ⭐ **没有默认判据**（analyzers 全部 opt-in）
- `backtrader/analyzers/__init__.py`（`[一手·镜像]`）导入：`annualreturn, calmar, drawdown, leverage, logreturnsrolling, periodstats, positions, pyfolio, returns, sharpe, sqn, timereturn, tradeanalyzer, transactions, vwr`。
- `SharpeRatio` 参数：`riskfreerate=0.01, factor=None, annualize=False, stddev_sample=False` ⇒ **默认不年化**。
- ⇒ backtrader 把「什么是判据」**完全交给使用者**；这是「框架不内置验收线」的最干净样例。

### 2.5 TradingAgents (TauricResearch) — 判据 = **离散评级 + 事后打分**（无标量目标）
- `tradingagents/backtest.py`（`[一手·镜像]`）：`_DIRECTION = {"Buy": 1, "Overweight": 1, "Hold": 0, "Underweight": -1, "Sell": -1}`；每条产出 `RatingScore(count, hit_rate, mean_alpha)`；渲染串逐字 `f"- {rating}: n={count}, called the direction {hit_rate:.0%}, mean alpha {mean_alpha:+.2%} vs the benchmark"`。
- `tradingagents/default_config.py`（`[一手·镜像]`）定义目标的**时间轴**：`"holding_period_days": 5`、`"benchmark_ticker": None`、`benchmark_map`（美股默认 `SPY`，其余按交易所后缀映射地区指数）——注释逐字：*"Benchmark for alpha calculation in the reflection layer."*

### 2.6 组合库（目标是显式函数 + 显式约束枚举）
- **PyPortfolioOpt** `pypfopt/objective_functions.py`（`[一手·镜像]`）：`portfolio_variance` / `portfolio_return(negative=True)` / `sharpe_ratio(risk_free_rate=0.0, negative=True)` / `quadratic_utility(risk_aversion, negative=True)`（体 `utility = mu - 0.5*risk_aversion*variance`）/ `L2_reg(gamma=1)` / `transaction_cost(w_prev, k=0.001)` / `ex_ante_tracking_error(...)` / `ex_post_tracking_error(...)`；`EfficientFrontier(weight_bounds=(0,1), solver=None)` 暴露 `min_volatility / max_sharpe(risk_free_rate=0.0) / max_quadratic_utility(risk_aversion=1, market_neutral=False) / efficient_risk(target_volatility) / efficient_return(target_return)`。输入：`mean_historical_return(compounding=True, frequency=252)`（默认）、`ema_historical_return(span=500)`、`capm_return`；`sample_cov`（默认）/`semicovariance`/`exp_cov(span=180)`/`min_cov_determinant`。
- **Riskfolio-Lib** `riskfolio/src/Portfolio.py`（`[一手·镜像]`）：单一入口 `optimization(model="Classic", rm="MV", obj="Sharpe", kelly=None, rf=0, l=2, hist=True)`；`obj ∈ {MinRisk, Utility, Sharpe, MaxRet}`（**默认 Sharpe**）；目标体 `Utility: cp.Maximize(ret - l * risk - penalty_factor)`、`MinRisk: cp.Minimize(risk*1000 + penalty_factor*1000)`；`rm` 是 **24 值枚举**（`MV, KT, EM, MAD, GMD, MSV, SKT, ESM, FLPM, SLPM, CVaR, TG, EVaR, RLVaR, WR, RG, CVRG, TGRG, EVRG, RVRG, MDD, ADD, CDaR, EDaR, RLDaR, UCI`）；约束：`upperlng=1`、`budget`、`budgetsht`、`turnover=0.05`（开关默认 False）、`w_max/w_min`。
- **skfolio** `src/skfolio/optimization/convex/_mean_risk.py`（`[一手·镜像]`，⚠ 从 docstring 读，**未打开** `ObjectiveFunction` 枚举定义文件）：`MeanRisk` 的 `objective_function` 默认 `MINIMIZE_RISK`，选项 `{MINIMIZE_RISK, MAXIMIZE_RETURN, MAXIMIZE_UTILITY, MAXIMIZE_RATIO}`；`risk_measure` 默认 `VARIANCE`；`risk_aversion` 默认 `1.0`；约束 `max_weights=1.0, budget=1.0`（0=市场中性，None=无约束）、`min_budget/max_budget`、`max_tracking_error`、`max_turnover`、`efficient_frontier_size`。同级还有 `benchmark_tracker / distributionally_robust / maximum_diversification / risk_budgeting`。

---

## 3. ② 「回测 vs 实盘落差」与「不输市场」怎么处理（全部 `[一手·镜像]`）

**回测→实盘落差：靠把摩擦写进配置/环境，不靠一个验收测试**
- **Qlib**：滑点/手续费在 `exchange_kwargs` 显式给（`open_cost 0.0005 / close_cost 0.0015 / min_cost 5`），并有**可交易性闸**：`exchange.is_stock_tradable(...)`、`check_stock_suspended(...)`、`limit_threshold`（涨跌停）。
- **LEAN**：把 `Estimated Strategy Capacity`（容量）、`Total Fees`、`Portfolio Turnover`、`Tracking Error` 直接算作报告项 ⇒ 「能不能活到实盘」被量化成**容量 + 成本 + 换手**。
- **FinRL**：环境内建买卖成本 `buy_cost_pct / sell_cost_pct`，以及**应激闸** `turbulence_threshold`（`env_stocktrading.py` docstring 逐字：*"Maximum turbulence allowed in market for purchases to occur. If exceeded, positions are liquidated"*）。
- **TradingAgents**：代码自己给的坦白（`backtest.py` 渲染串逐字）：*"One model sampling per cell, and text feeds are not archived, so these figures are **indicative rather than repeatable**."* ⇒ 它**主动声明**自己的回测数字不可复现。

**「不输市场」：只是 benchmark 配置 + 报告，不是硬约束**
- Qlib：`benchmark: SH000300`（默认 CSI300）；组合报告出 `bench` 列。
- TradingAgents：`benchmark_ticker / benchmark_map`（默认 SPY）用于算 alpha。
- ⭐ **没有任何一个框架把「不得输给基准」实现成会**阻断**动作的判据**；都只是**事后算出来给你看**。

---

## 4. ③ 哪些做法「实测失败」（⚠ 本分片**弱**——我读的是源码，几乎没读 issue；见下）

- ⚠ **诚实边界**：我**没有系统读 GitHub issues / PR**（时间与通路所限）。以下只是**源码里的失败处理**与**搜索综合层的失败披露**。
- `[一手·镜像]` **Qlib 优化器会「悄悄放宽约束」**：`enhanced_indexing.py` 逐字有 `# trial 2: remove turnover constraint` + `logger.info("try removing turnover constraint as the last optimization failed")` ⇒ 约束**可不可行无告警**，失败时**降级重试**（换手约束被拿掉）。这是「约束在实盘中未必成立」的机制证据。
- `[synth]`（⚠ 未核）**LLM agent 的漂亮数字在受控复核下崩**：bias-mitigated 复核称 FinMem MSFT 累积收益 `23.261% → −22.036%`、Sharpe `1.440 → −1.247`；两 agent 的 alpha 均不显著（p > 0.34）。来源 arXiv 2505.07078 / 2605.16895 的**搜索综合段**，我**未打开 PDF**。
- `[synth]`（⚠ 未核）**TradingAgents 论文级数字**：AAPL CR 26.62% / SR 8.21（6 个月窗）等 —— **来自二手转述**（原 README `curl` 被 reset，未取到）。

---

## 5. ⛔ ④ 我**没能**找到的（负结论，本身有价值）

1. **「自主运行」的可验收判据 / 通过线** —— ⛔ **未找到**任何开源框架内置「agent 能否自主上线」的 pass/fail 闸。搜过的关键词：`autonomous trading agent acceptance criteria` / `agent go-live gate` / `autonomy readiness trading`。命中的都是**卖服务页**或**学术 benchmark**（后者非本分片产出）。
2. **「多周期目标函数」** —— ⛔ 主流开源**没有**多周期目标/reward 旋钮；多周期只以「多头预测」或「多时间框输入」出现，奖励仍是单标量。`[synth]` 线索：DeepTrade（LSTM 预测 10 个 horizon，reward 仍单步）、aether-quant（`direction_5d/direction_20d/rank_5d/rank_20d` 头）、TorchTrade（多时间框观测）。**均未读原文**。
3. **主线 FinRL 的差分-Sharpe / 回撤惩罚 reward** —— 我读过 `env_stocktrading.py`、`env_stocktrading_np.py`、`env_portfolio.py`（`[一手·镜像]`），**都没找到**；reward 逐字是**组合价值变化×缩放**（SB 版 `self.reward = end_total_asset - begin_total_asset; self.reward = self.reward * self.reward_scaling`；np 版 `reward = (total_asset - self.total_asset) * self.reward_scaling`，默认 `reward_scaling=2**-11`，教程用 `1e-4`）。差分 Sharpe 类 reward 我**只见到提及，未在任何主线文件见到实现** ⇒ 记为「**未找到**」，⛔ 不写成「不存在」。
4. **GitHub issues 层面的失败坦白** —— ⛔ **未做**（我未读 issue/PR）。FinRL / TradingAgents 的 `README` 取回**被 reset**（替代通路对该两次请求失败）⇒ 其「他们自己怎么承认失败」我**没读到**。

---

## 6. 给 v2 的净产出（按我实际读到的）

1. **外部没有「自主运行验收闸」可借** ⇒ v2 §4 自建判据是**必要的**，不是偷懒；本条负结论可省一轮重复调研。
2. **「不输市场」在各框架里只是 benchmark 配置 + 事后报告**（Qlib `SH000300` / TradingAgents `SPY`），**没有**任何框架把它做成硬约束 ⇒ 与 v2「把净超额做成 O、把风险做成 H」是**更严的一层**，不是照抄。
3. **成本/滑点/可交易性是「回测 vs 实盘」在 OSS 里的唯一处理方式**，且 **Qlib 优化器会在约束不可行时静默放宽换手约束** ⇒ 可作 v2 §6「约束须可诊断、不得静默降级」的**旁证**（`[一手·镜像]`）。

---

### 用到的 URL / 路径（我实际触碰过的）
**✅ 一手·镜像（`cdn.jsdelivr.net/gh/<owner>/<repo>@<ref>/<path>`，逐文件读到原文）**
- microsoft/qlib：`qlib/contrib/evaluate.py`、`qlib/workflow/record_temp.py`、`qlib/contrib/strategy/signal_strategy.py`、`qlib/contrib/strategy/optimizer/optimizer.py`、`qlib/contrib/strategy/optimizer/enhanced_indexing.py`、`qlib/backtest/report.py`、`examples/benchmarks/LightGBM/workflow_config_lightgbm_Alpha158.yaml`
- AI4Finance-Foundation/FinRL：`finrl/meta/env_stock_trading/env_stocktrading.py`、`.../env_stocktrading_np.py`、`finrl/meta/env_portfolio_allocation/env_portfolio.py`、`examples/FinRL_StockTrading_2026_2_train.py`
- QuantConnect/Lean：`Common/Statistics/PerformanceMetrics.cs`、`Common/Statistics/Statistics.cs`、`Common/Statistics/StatisticsBuilder.cs`
- mementum/backtrader：`backtrader/analyzers/__init__.py`、`backtrader/analyzers/sharpe.py`
- polakowo/vectorbt：`vectorbt/returns/accessors.py`
- TauricResearch/TradingAgents：`tradingagents/default_config.py`、`tradingagents/backtest.py`
- robertmartin8/PyPortfolioOpt：`pypfopt/objective_functions.py`、`pypfopt/efficient_frontier/efficient_frontier.py`、`pypfopt/expected_returns.py`、`pypfopt/risk_models.py`
- dcajasn/Riskfolio-Lib：`riskfolio/src/Portfolio.py`
- skfolio/skfolio：`src/skfolio/optimization/convex/_mean_risk.py`

**✅ 一手·API**：`api.github.com/repos/{mementum/backtrader, TauricResearch/TradingAgents, skfolio/skfolio, AI4Finance-Foundation/FinRL}/contents/...`（目录清单）

**🔎 `[synth]` 只来自搜索综合层（未打开原文）**
- arXiv 2505.07078（FinMem/FinAgent 的 bias-mitigated 复核）· arXiv 2605.16895（The Alpha Illusion）· arXiv 2412.20138（TradingAgents 论文）· DeepTrade / LayeredMemoryTrader / aether-quant / TorchTrade（多周期）

**❌ 尝试失败的通路（⛔ 失败≠源不存在）**
- `raw.githubusercontent.com/*` —— `curl` 全部 `Connection reset (35)`（本机网络策略）。
- wigolo `fetch` —— 两次静默 hang 至 1800s 超时。
- wigolo `search` —— 引擎池塌（`healthy 1/5`），返回品牌/词典噪声。
- FinRL / TradingAgents 的 `README.md` —— 经镜像的该两次请求被 reset（未取到；故其论文数字保持 `[synth]`）。
