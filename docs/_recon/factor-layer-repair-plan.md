# 因子层「缺陷连锁」设计优化 — 侦察与可执行方案

- 作者：因子层专项研究员（recon-factor-sides）
- 日期：2026-09-24
- 状态：**只读侦察 + 方案**。本文件是本次唯一被写的文件。⛔ 未改任何源码/测试，⛔ 未做 git 写操作，⛔ 未跑写库脚本。
- 读取 DB 一律 `mode=ro` + `PRAGMA busy_timeout=5000`。

---

## 0. 复算前置（⛔ 不信转述，全部现测）

lead 给的「已核实现状」我逐条复算了一遍，**结果全部一致**，但有一处要补正：

```
$ "C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" scripts/check_summary_consistency.py
factor_library 原子因子 = 44
维度分布(加总应=44) = {'其他': 1, '基本面': 12, '板块': 2, '量价技术': 13, '分析师': 4, '资金流': 7, '估值': 5}  合计=44
状态分布(原子) = live0 observing5 dead28 untested11  (合计应=44)
wired(非原子配置/时机) = ['dividend_lowvol', 'panic_extreme']  (计 2)
登记簿总数 = 46  (应= 44 + 2)
✅ 一致性检查 PASS: 维度/状态/子分类三组加总全部自洽
```
⇒ `FACTORS=44` ✔ · `dead 28 / observing 5 / untested 11 / wired 2` ✔ · `live=0` ✔ · 登记簿 46 = 44+2 ✔
⇒ 一致性检查**当前 PASS**（这条很重要：它是下面 P1 必须同步改的那个闸门）。

**补正一处**：`factor_registry.py:27` 逐字自称「`factor_registry.state` **没有任何行为消费者**」——
**实测不成立**，有 2 处读取（见 §4）。这一行是会误导人的（它会让下一个人以为改 state 绝对安全）。

---

## 1. 四问逐条判定

### Q1 「判决层单侧正向」——**部分成立，但位置找错了**

#### 1.1 逐行读 `_verdict`：11 个闸门里到底几个是单侧的？

读法：`Read src/agent/factor_backtester.py`（offset 930/limit 140，2026-09-24 12:5x）+ `grep -n` 定位。

| # | 闸门 | 行号 | 判据原文 | 单侧? |
|---|---|---|---|---|
| 1 | test 超额>0且\|t\|>=2 | `:961` | `te_ex > 0 and abs(te_t) >= 2` | **✗ 单侧（正）** |
| 2 | 动态成本后净超额显著为正 | `:966-968` | `te_net > 0 and te_net_t >= 2` | **✗ 单侧（正）** |
| 3 | train/test 同号 | `:969` | `(te_ex>0)==(tr_ex>0)` | ✔ 对称（自参照） |
| 4 | 子区间符号一致>=0.75 | `:972`，实现 `:1289-1306` | 与**全样本超额符号**相同的分块占比 | ✔ 对称（自参照） |
| 5 | 置换 p<0.05 | `:974`，实现 `:1308-1330` | `abs(pm.mean()) >= abs(obs_mean)`（`:1328`） | ✔ **双侧**（有 `abs`） |
| 6 | vs 最强单分量有增量 | `:977` | 仅组合跑 | n/a |
| 7 | DSR>=0.95 | `:984`，实现 `:274-296` | `_norm_cdf((sr - expected_max)/sqrt(sr_var))`，`sr = te_ex/te_std`（`:980`） | **✗ 事实上单侧**：`sr<0` ⇒ 分子极负 ⇒ prob≈0 ⇒ 恒 FAIL |
| 8 | 覆盖>=20% | `:987` | `cov >= 0.20` | ✔ 中性 |
| 9 | 缺失机制随机 | `:990` | 市值/行业/ST 无系统偏倚 | ✔ 中性 |
| 10 | 数据契约 | `:993` | 时点宇宙/价格/有限性 | ✔ 中性 |
| 11 | 容量闸门 | `:997` | 选中股中位日成交额 >= 1e7 | ✔ 中性 |

**⇒ 11 个闸门里 3 个是「只认正超额」（gate1/2/7）**，其余对称或中性。lead 的前提**方向正确、数量偏大**（不是「gate1+gate2」，还有 gate7）。

#### 1.2 ⚠ 但「单侧」**不**等于「反向侧只能判 FAIL」——因为符号在**输入端**是可选的

```python
# src/agent/factor_backtester.py:1191-1194
if direction == "high":
    mask = (rk >= 1.0 - selection).values
else:
    mask = (rk <= selection).values          # ← 做多低值组
```
`backtest(direction=...)`（`:1400-1403`）把方向作为**入参**。`FACTOR_DIRECTION`（`factor_library.py:1041-1067`）
44 个里 **8 个声明 `low`**（`turnover_zscore/gap/pe_ttm/pb/size/ps_ttm/pcf_ncf/debt_to_asset/analyst_rating/holder_change/max_ret_20/idio_vol/idio_skewness/accrual_proxy/asset_growth/equity_growth`）。
仓库里也有反向调用的先例：`scripts/backtest_holder_change.py:40` 用 `direction="low"`。

⇒ **一个反向侧因子可以直接靠 `direction` 参数被测成正超额**。所以 `_verdict` 的单侧性**不是**「只能判 FAIL」的充分原因。

#### 1.3 ⚠ 真正的单侧在**测试协议**，不在判决器 —— 这是**量出来的**

```
$ python -c "...读 reverify_factors.json..."
rows: 42     direction counts: {'low': 15, 'high': 27}
factors with BOTH directions tested: []      ← 零
n factors total: 14
```
`reverify_factors.json`（42 行 = 14 因子 × h5/10/20，09-12 产物，`DEAD_EVIDENCE` 的证据出处）
**每个因子只跑了它声明的那个方向，同时跑过两个方向 = 0 个。**
例外只有板块族：`scripts/_scratch_sector_missed.py:55,68,135` 是 `for direction in ("high","low")`，**两个方向都跑过**。

#### 1.4 「44 个里几个的价值在反向侧」——**量出来的答案（分层，不合并）**

**(a) 有证据的「反向/回避」真值：1 个**

| 因子 | 声明方向 | 旧口径实测（09-10） | **本轮现行口径实测**（2026-09-24，见 §1.4c） | registry 态 |
|---|---|---|---|---|
| `sector_rel_ret` | high | 做多板块内胜者 **−1.5% net**（size 中性化完全不缩水 −1.525%→−1.571%）、**NWt −8.4**、危机越深越强(ir −0.95)、越窄越强(sel=0.05 → −2.10% NWt −8.30) | `high` **−1.215% t=−2.607**（显著负）/ `low` **+0.351% t=+1.340**（不显著） | **`dead`** |

反向（做多板块内输家）**不显著**（t=+1.34，现行口径实测）—— 即**只有单边短腿有信息**。
出处：`docs/falsified-registry.md:111`（B4 ★）、`docs/factor-lifecycle-audit.md:128-130`（#198），
现行口径双方向数 = 本轮新测（§1.4c）。

**(b) 声明的正方向**显著为负**⇒ 反向是候选：2 个（但见下，实测否掉了「翻转可救」）**

| 因子 | h=20 声明方向实测 | registry 态 |
|---|---|---|
| `main_net_flow` | ex **−0.75%** t **−3.56** net −0.97% net_t −4.57 | **`dead`** |
| `super_large_flow` | ex **−0.83%** t **−3.63** net −1.00% net_t −4.40 | **`dead`** |

**(c) ⚠⚠ 本轮新测：把方向翻过来**救不了** —— 这两个因子的价值**只在短腿**（同进程同口径双方向测量）

```
$ python - <<'PY'   (fb._increment_trial_count 置为 no-op, 不落盘; 一次 _load_qfq, 同数据窗口同成本分档)
DSR_N_TRIALS(现行)=44  BASE_COST=0.001  SPLIT_TUNE=0.7

super_large_flow     low   h=20  ex=-0.002645  t=-1.566  net=-0.004878  net_t=-2.883  FAIL (511s)
super_large_flow     high  h=20  ex=-0.006733  t=-2.312  net=-0.008492  net_t=-2.914  FAIL (260s)
sector_rel_ret       low   h=20  ex=+0.003509  t=+1.340  net=+0.001237  net_t=+0.473  FAIL (100s)
sector_rel_ret       high  h=20  ex=-0.012150  t=-2.607  net=-0.013809  net_t=-2.958  FAIL (267s)
main_net_flow        low   h=20  ex=+0.000680  t=+0.356  net=-0.002586  net_t=-1.362  FAIL (414s)
```

**读法（这三行是本轮最有价值的产出）**：

| 因子 | `high`（声明方向） | `low`（反向） | 结构判定 |
|---|---|---|---|
| `sector_rel_ret` | **−1.215%  t=−2.607**（显著负） | +0.351% t=+1.340（**不显著**） | **⭐ 教科书级单边短腿**：信息**只在胜者侧**，输者侧≈0 |
| `super_large_flow` | **−0.673%  t=−2.312**（显著负） | −0.264% t=−1.566（负） | **双边**：两条尾巴都跑输 ⇒ 价值在「两边极值都回避」 |
| `main_net_flow` | −0.75% t=−3.56 ⚠旧口径 | **+0.068% t=+0.356**（≈0） | **单边短腿** |

**⚠⚠ 这张表直接推翻了 lead 假设的那条修法（「把方向翻过来」）**：
- `sector_rel_ret`：`high` t=−2.607 **显著负**但 gate1 要正 ⇒ FAIL；`low` t=+1.34 **不显著** ⇒ **也 FAIL**。
  **两个方向都判 FAIL，且失败的原因不同** ⇒ 「单侧闸门」**不是**它被判死的唯一原因。
- `super_large_flow` / `main_net_flow`：同上。
⇒ **结论：这三个因子的价值**结构性地**只能从回避侧兑现**，而「回避」在当前回测器里
**没有对应的形状**（§1.4e）。这不是闸门问题，是**形状问题**。

**口径声明（必须随数字走）**：
- 上表 5 行是本轮**同一进程、同一次 `_load_qfq`、同一成本分档、同一 `SPLIT_TUNE=0.7`** 跑出来的
  ⇒ `super_large_flow` 与 `sector_rel_ret` 的**双方向都是同口径配对**，可**直接相减/比较**。
- ⚠ **但 `main_net_flow high` 那一格仍是旧口径**（`reverify_factors.json`，09-12，`DSR T=165`）
  ⇒ 那一格**不可**与我的 `low` 配对。⛔ 不要用它算「双边排除」幅度。
- ⚠ **口径差异是实质性的、不是噪声**：`super_large_flow high` 我这次 t=**−2.312**，
  而 09-12 的 `reverify_factors.json` 记的是 t=**−3.634**。**同因子同方向差 1.32 个 t**
  ⇒ **引用旧数会系统性高估**（这正是 `work-style-instrument-calibration-first` 的实例）。

**(d) 「方向反」但**不显著**（|t|<2，只是点估计为负 ⇒ **不能叫反向 alpha**）：4 个（研究轨 v2 表）**

`updown_vol_ratio` −1.87（最强反号）· `operating_margin` −1.28 · `accrual_proxy` −0.69 · `max_ret_20` −0.56
—— 出处 `factor_library.py:481-483`。它们 registry 态全是 **`untested`**（不是 dead）。
⚠ `factor_library.py:483` 自己已经写了这条待办：「若这批因子有价值，价值在「反向/回避」侧，
而按用户永久批评②**反向必须单独计价**，不能被 `dead` 一并埋掉」。

⚠ **本轮补测了其中最强反号者，反向同样是 ≈0**：
```
updown_vol_ratio  low  h=20  ex=+0.000691  t=+0.259  net=-0.002081  net_t=-0.782  FAIL (102s)
```
⇒ **「v2 t=−1.87 ⇒ 反向可能有价值」这条推测，实测不成立**（反向 t=+0.26）。
⇒ ⛔ **不要因为这 4 个的 t 是负的就把它们当反向候选**；在拿到反向实测前，它们只是「未测」。

**(e) ⭐ 形状缺口（本方案的核心判因，且是本轮新定位的）**

`src/agent/factor_backtester.py:1199-1204` 里 `excess` 的构造是**唯一**的形状：
```python
top_ret  = sel["fwd_ret"].mean()      # 选中组(一个十分位)
bench_ret = g["fwd_ret"].mean()       # 全宇宙
row = {"excess": top_ret - bench_ret, ...}
```
⇒ 回测器**只能表达「做多某个十分位」**，**无法表达「持有宇宙/篮子、排除一个集合」**。
`grep -rniE "def .*overlay|exclusion|exclude_mask|universe_minus" src/ scripts/ --include=*.py` ⇒ **零命中**
（只有 `src/utils/calendar.py:119` 的注释与 `scripts/_dsr_mafilter.py:39` 的局部变量名 `overlays`，均无关）。
`backtest_composite`（`:1459`）的 `weights ∈ {-1,0,1}` 作用在**合成得分**上，**不是**组合权重 ⇒ 也不是这个形状。

⇒ **「避开的尾巴很差」这类因子只能判 FAIL，根因是形状缺失，不是闸门单侧。**

**(f) ⭐⭐ 把 6 个测量放在一起看：本项目的「反向侧」**从来不是**「反着做多的 alpha」**

| 因子 | `high`（声明方向） | `low`（反向） | 反向是正 alpha 吗 |
|---|---|---|---|
| `sector_rel_ret` | t=−2.607 **显著负** | t=+1.340 | ❌ 不显著 |
| `super_large_flow` | t=−2.312 **显著负** | t=−1.566 | ❌ 负 |
| `main_net_flow` | t=−3.56（旧口径） | t=+0.356 | ❌ ≈0 |
| `updown_vol_ratio` | t=−1.87（未显著） | t=+0.259 | ❌ ≈0 |

⇒ **4/4 的反向做多腿都不显著（|t| < 2，且点估计 ≈0 或为负）**。
⇒ **结论（本轮最强的一条）：「反向」在本项目的**唯一**可兑现形态是「**回避/排除**」，
不是「反着做多长仓」**。这直接把 Q2 的方案空间**收窄到排除叠加层一种**，
并把 §2.2 方案 B（翻方向）**在实测层面排除**。

**⇒ Q1 判定：`_verdict` 单侧 = 【设计如此 + 一处真缺口】的混合**
- gate1/2/7 单侧：是**有意**的（这个系统只能做多，判「能不能做多」）。
- 真缺口是**两层**，且**都在 `_verdict` 之外**：
  1. **测试协议单侧**（每因子只测一个方向，0/14 双测）⇒ 反向侧**没被量过**，不是「量过判 FAIL」。
  2. **形状缺口**：`excess = 选中组均值 − 全宇宙均值`（`:1199-1204`）**只能表达「做多某个十分位」**，
     **不能表达「持有宇宙/篮子、排除某个集合」** ⇒ 单边短腿信息「只能判 FAIL」是**形状造成的，不是闸门造成的**。
     `grep -rniE "def .*overlay|exclusion|exclude_mask" src/` **零命中** ⇒ 这个形状在仓库里不存在。

---

### Q2 「反向/回避」侧该怎么计价 —— **唯一未决的真问题**

#### 2.0 先给一个**精确的算术**（代数推导 + 数值验证，不是文献转述）

设参照组 = 全宇宙（与现有 `bench_ret` 同口径），排除最差/最好的 k 比例，`n` = 宇宙数：

```
mean(rest) = (n·mean(all) − k·mean(top)) / (n − k)
excess_excl = mean(rest) − mean(all) = −(k/(n−k)) · (mean(top) − mean(all)) = −(k/(n−k)) · excess_high
```
数值验证（`np.random.default_rng(0)`，n=1000，k 取 5/10/20/30%）：
```
k=5%  exc_high=+0.00844 exc_excl=-0.000444 pred=-0.000444 ratio=-0.0526  -k/(n-k)=-0.0526
k=10% exc_high=+0.00899 exc_excl=-0.000998 pred=-0.000998 ratio=-0.1111  -k/(n-k)=-0.1111
k=20% exc_high=+0.00058 exc_excl=-0.000145 pred=-0.000145 ratio=-0.2500  -k/(n-k)=-0.2500
k=30% exc_high=+0.00033 exc_excl=-0.000142 pred=-0.000142 ratio=-0.4286  -k/(n-k)=-0.4286
```
**双边排除（排除 top k 与 bottom k，`sector_rel_ret`/`super_large_flow` 属这一类）**：
```
excess_excl_2sided = −(k/(n−2k)) · [ excess_high + excess_low ]
```
数值验证同上（可由单边式叠加得，逐项吻合）。

**两条推论（这是本方案的地基）：**
1. **幅度衰减 `k/(n−k)`**：k=10% ⇒ **1/9**。⇒ 「避开最差的 10%」的收益率**不是** decile 负超额的镜像，而是它的九分之一。
2. **⚠ 显著性：只有「单边 + 全宇宙参照」时 `NW t` 才恒等不变**。
   逐日序列严格成比例 ⇒ `std` 同比例缩放 ⇒ **NW t 完全不变**（NW 校正对尺度不变）。
   ⇒ 单边 overlay 的 `|t|` = 同 k 的 decile `|t|`（**恒等，可用作实现自证**，见 §2.2 方案 A 判据①）。
   ⚠⚠ **双边 overlay 不适用**：其逐日序列正比于 `(excess_high_daily + excess_low_daily)`，
   而**两条腿的日序列我并没有** ⇒ **它的 t 不可由任何单腿的 t 推出，必须实测**。
   ⇒ 结论修正：该形状**不产生新 alpha**（它是个 re-expression），gate1 的 `|t|>=2` 对**单边**是白送的；
   对**双边**则不是。**唯一对两者都成立的真判据 = gate2 的 `net>0`**，
   而 overlay 的成本结构**与 decile 完全不同**（只换边界，不换整仓）⇒ **必须实测 overlay 换手率**。

#### 2.1 业内怎么计价（**实测可达的文献，非凭记忆**）

> ⚠ 环境实况（避免下一个人重复撞）：`wigolo search` 池 **healthy 1/5**，Bing 只回**词典释义页**；
> `include_domains` 一加就 0 命中（`include_domains_over_filter`）。**英文检索基本不可用**。
> ✅ 唯一可用通路 = **arXiv API over https**（`fetch_page.py`，HTTP 200）。
> 中文卖方金工**未再试**（lead 已说 6 条通路全封，不重复撞）。

| 出处（现拉现核） | 逐字要点 | 对本项目的用法 |
|---|---|---|
| **arXiv:1811.12166**（Hisano/Sornette/Mizuno，J Big Data 7, 22 (2020)） | 「Negative screening is one method to avoid interactions with inappropriate entities. For example, **financial institutions keep investment exclusion lists** ... They create their investment exclusion lists ... to keep their portfolios **profitable** as well as green.」 | **「排除清单」(investment exclusion list) 是业内标准形态** —— 排除是**独立的计价对象**，不是「因子死了」。 |
| **arXiv:2606.29194**（Agora） | caveat 逐字：「single-seed run, **short-side concentrated signal**, intended for **long-short**.」 | **短腿集中的信号被明写为「只适用 long-short」** ⇒ 与我的实测（§1.4c）同向：long-only 无法取得该值。 |
| **arXiv:2608.27076** | 「Alternative data ... contributing more strongly on the **short side** than the long」 | 同一现象的第二处独立佐证。 |

⇒ **业内共识 = 「排除/回避」是一个**独立的可计价对象**（exclusion list），不是「正向 alpha 的失败品」**。
本项目缺的正是把它**计价**的那个形状。

#### 2.2 三个可执行方案（每个附判据 + 会不会撞已知死路）

**方案 A（推荐）— 新增 `backtest_exclusion()` 形状：把回避计成「排除叠加层」**

- 做什么：在 `FactorBacktester` 加 `backtest_exclusion(factor, params, exclude_frac=k, reference=None, horizon, ...)`：
  `mask_excl = rk >= 1−k`（单边）或 `rk<=k | rk>=1−k`（**双边**）；`excess = mean(rest) − mean(reference) − cost_overlay`；
  另报 `turnover_overlay`（被排除集合的进出换手）与 `cost_overlay`。
  复用 `_backtest_series`（`:1116`）的循环，**不另写第二份逐日选股实现**（`reverify_factors.py:52` 的 `backtest_column` 就是被新写成漂移源而废弃的，前车之鉴）。
- **判据（双向夹逼，必须都过）**：
  ① `reference=全宇宙` 时，`NWt_excl` 必须与同因子同 k 的 decile `NWt` **数值相等**（§2.0 推论 2）。**不等 ⇒ 实现有 bug**。
  ② `excess_excl_net > 0` **且** 实测（非假设）`turnover_overlay × 成本 < excess_excl_gross`。
      ⛔ 不许用「t 显著」当通过判据 —— t 是白送的，用它等于什么都没验。
- **会不会撞已知死路**：
  - ✅ 不撞「日频量价已死」：它**不声称新 alpha**，只是 re-expression + 成本改善。
  - ✅ 不撞「GBDT/LSTM 方向预测」：纯解析形状。
  - ⚠ **会撞「没有作用对象」** —— 这是本项目复发次数最多的死法（`falsified-registry.md:193`）。
    实测证据：`scripts/_scratch_sector_overlap.py` 的结论是 `sector_rel_ret` 过滤器对红利低波篮子 **0/8 冗余**
    （篮子天然在输者侧，全市场分位 8%~43%）⇒ **对现篮子无作用对象**。
- **载体要求（写死）**：方案 A 只对**「载体本身会被排除」**的因子/篮子组合有效。
  ⇒ 对 `sector_rel_ret`，现系统内**无载体**（红利低波刻意零动量）；
  ⇒ 对 `main_net_flow`/`super_large_flow`（追高马甲），**载体天然存在**（追高股遍布全市场，不需新建池）。

**方案 B（已被我实测否决，⛔ 不建议）— 只把 `direction` 翻过来**

- **实测（4 个因子，反向做多腿 4/4 不显著）**：`sector_rel_ret low` t=+1.340 · `super_large_flow low` t=−1.566 ·
  `main_net_flow low` t=+0.356 · `updown_vol_ratio low` t=+0.259（§1.4f 表）。
  ⇒ **「反向做多」在本项目没有任何一个因子成立** ⇒ 方案 B 在实测层面出局。
- 而且「44 因子 × 2 方向全扫」会把搜索面翻倍而 `DSR_N_TRIALS` 固定 44（`:215`）
  ⇒ **制造 2 倍的假发现面**，直接撞多重检验纪律。⛔ 不建议做自动双向扫描。
- ✅ 正确做法：只为**已测出显著负号**的因子做**定向**测量，并把该定向测量**显式记为一条新假设**
  （走 `src/agent/preregistry.py` 预注册，而不是让它静默混进既有假设数）。

**方案 C（不建议）— 把 `_verdict` 改成双向（`abs(excess)`）**

- 后果①：负 alpha 因子会被读成 **PASS**，直接撞用户永久批评②的**反面**（把回避当正向 alpha）。
- 后果②：**破坏 `dead == DEAD_EVIDENCE` 不变量**（`check_summary_consistency.py:126-133`）——
  一批 dead 会「以负号复活」，把 registry 的 dead 集合污染成不可审计。
- ⛔ 不做。

#### 2.3 方案 A 的**载体优先序**（把「有没有作用对象」前置成闸门）

按「排除后会不会真的剔掉东西」排序，这是落地前**必须先量**的一步：

| 序 | 因子 | 排除的集合 | 载体 | 现成证据 |
|---|---|---|---|---|
| 1 | `main_net_flow` / `super_large_flow` | **双边极值**（两种尾巴都跑输，§1.4c） | 全市场选股/持仓**天然有** | 本轮新测：`super_large_flow` 同口径双方向 t=−2.31/−1.57 ⇒ 只剩回避可表 |
| 2 | `sector_rel_ret` | 板块内近期胜者 | ❌ 红利低波天然在输者侧 ⇒ **0/8 冗余** | `_scratch_sector_overlap.py` + `falsified-registry.md:111`；本轮新测双方向 t=−2.61/+1.34 确认单边短腿 |
| 3 | 高杠杆（`debt_to_asset` high） | 高杠杆股 | 未测 | `DEAD_EVIDENCE`：「高杠杆 h20 −0.82% t=−4.76 **只能当过滤器/排除项**」——**原文就这么写的，但没接线** |

⇒ **P0 落地点 = 序 1**（唯一「有载体 + 已测出显著负号 + 双边」的对象）。

#### 2.3.1 用本轮实测数**估算**排除叠加层的量级（⚠ 估算，不是测量）

用 §1.4c 的**同口径**数（h=20，每期）：

| 对象 | 形状 | 公式 | 代入 | 毛超额/期 | 折年（≈12 期） |
|---|---|---|---|---|---|
| `sector_rel_ret` | 单边排除 top 10% | `−(1/9)·excess_high` | `−(1/9)(−1.215%)` | **+0.135%** | ≈ **+1.6%/年** |
| `sector_rel_ret` | 双边排除 10%+10% | `−(0.125)·(ex_high+ex_low)` | `−0.125·(−0.864%)` | **+0.108%** | ≈ **+1.3%/年** |
| `super_large_flow` | 双边排除 10%+10% | 同上 | `−0.125·(−0.937%)` | **+0.117%** | ≈ **+1.4%/年** |

⚠⚠ **这三行是估算，不是可交付结论**，理由有二：
1. `excess` 是**相对全宇宙等权**的；真实载体（现有篮子/候选池）不是全宇宙 ⇒ 公式里的参照要换，量级会变。
2. **成本没算进去**。decile 的成本可反解：`sector_rel_ret high` 毛 −1.215% / 净 −1.381% ⇒ 成本 ≈ **0.166%/期**；
   overlay 成本**应当低得多**（只换边界），但**低多少必须实测** —— 这正是 P2 的判据②。
⇒ **+0.135% 的毛额 vs 「未知但可能 ~0.02–0.05%」的 overlay 成本 ⇒ 净额可能为正，但这是待验假设，不是结论。**

---

### Q3 `wired 2` 个不在 `FACTORS` 里 —— **【设计如此】，不是缺陷**

- **定义**：`src/agent/factor_registry.py:14` 逐字「`wired` — **已接线但属配置/时机角色**(红利底仓/恐慌时机), **非截面选股信号**」。
- **两个是谁**：`dividend_lowvol`（红利低波防御底仓）+ `panic_extreme`（恐慌极值反向时机）。
  两者都在 `ROLE`（`:122-125`）**显式登记 role**，且**真的接线**（`grep -rln "dividend_lowvol\|panic_extreme" src/` =
  `allocation_backtester.py` / `dividend_lowvol_selector.py` / `execution_pipeline.py` / `panic_rebalance.py` /
  `structural_validator.py` / `analysis/panic_extreme.py` / `orchestrator.py`）。
- **设计意图由两个不变量强制**（`scripts/check_summary_consistency.py:113-124`）：
  ```
  wired_names != orphan                        → 报错「wired 混进了原子因子?」
  wired_names - set(ROLE)                      → 报错「wired 因子缺 role 声明(应显式 config/timing, 非 orphan 兜底)」
  ```
  ⇒ 「`wired` 恰好 = 非原子孤儿」是被**断言**的，不是碰巧。
- **⚠ 一个应当被看见的事实**：`wired` 是**唯一反映「生产里真的在跑」的态**——因为 `live = 0`。
  也就是说：**这个因子库里真正在生产的只有两个「非截面」因子**（一个防御底仓、一个反向时机）。
- **⭐ 对本轮问题最重要的先例**：`panic_extreme` = **「恐慌极值**反向**时机」** 已经是 `wired`。
  ⇒ **仓库里已经有一条「反向侧因子如何计价」的活样板**：不是走 `_verdict`，而是
  **走 `constraint_judge` 六关（`src/agent/constraint_judge.py`）+ 执行轨叠加层 + `wired` 状态**。
  §2.2 方案 A 应当是**这条样板的一般化**，而不是新造一套。

---

### Q4 连锁：改 X 会连带影响什么（**消费方普查，全部实测 grep，非回忆**）

普查命令：
```
grep -rn "factor_registry\|fr.states" src/ --include=*.py | grep -v src/agent/factor_registry.py
grep -rn "from src.agent.factor_registry import\|import factor_registry" src/ scripts/ tests/ --include=*.py
grep -rn "DEAD_EVIDENCE\|record_verdict\|direction_flip" src/ scripts/ tests/ --include=*.py
```

| # | 消费方 | 读什么 | 行为后果 | 改 state 会不会被影响 |
|---|---|---|---|---|
| 1 | `scripts/check_summary_consistency.py:110-112` | 全表 `state` | **算术不变量** `atomic = live+observing+dead+untested == n` | ⚠ **会 FAIL** —— 加第 6 态**必须同步改这一行**，否则一致性检查直接红 |
| 2 | `scripts/check_summary_consistency.py:126-133` | `dead` 集合 | 不变量 `dead == DEAD_EVIDENCE` | ⚠ **会 FAIL** —— 把带 `DEAD_EVIDENCE` 的因子移出 `dead` 必须**同时**从 `DEAD_EVIDENCE` 摘掉，否则报「有证据但非dead」 |
| 3 | `src/agent/factor_pnl_tracker.py:186-190` | `states()` | `add_observation()` 把该因子**改写成 `observing`**，再读回自校验 | 🚨 **真连锁**：新态会被**静默覆盖成 `observing`**。要加新态**必须同时改 `add_observation`**（只对 `untested/dead` 改写，或拒绝改写新态） |
| 4 | `scripts/_spike_dead_symmetry.py:130,147,192` | `states()` | ① 标「登记态」列 ② `flagged` 的**门槛是 `st=="dead"`** | ✔ **实测不会让该报表变空**（见下 4.1）。⚠ 但被移出的因子会**掉出这份周度监视**（唯一监视） |
| 5 | `scripts/reverify_nw_t.py:41` | 注释引用 observing 作为单一事实源 | 非行为读取 | ✔ 无 |
| 6 | `factor_registry.record_verdict`（`:373`） | — | `VERDICT_TO_STATE` 映射 | ⚠ **生产零调用方**：`grep` 只命中 `tests/test_factor_registry_verdict.py`（11 处）。⇒ verdict→state 桥**从未在生产跑过**，NARROW/PASS 不会自动落库 |
| 7 | `src/agent/factor_graveyard.py` | **另一套**（按 `source` 名挡 BUY） | 与 registry **无关** | ✔ 改 registry **不影响它**（`grep factor_registry src/agent/factor_graveyard.py` 零命中） |
| 8 | 决策/交易路径（`trading_daemon.py` / `constraint_judge.py` / `orchestrator.py`） | — | — | ✔ **零读取**：`grep -rn "factor_registry" src/` 只命中 #3 一处。⇒ 改 state **不改变交易行为** |

#### 4.1 「会不会让某个下游静默变空」—— **实测：不会**（这条我原本也以为是风险，量完否掉了）

```
$ python -c "...snapshot + registry 交叉..."
current flagged (dead & asymmetric/contradict): 2
   ('rating_upgrade', 'symmetric_none', 'one_sided_pos')
   ('roe', 'symmetric_none', 'one_sided_pos')
snapshot factors not in registry: []
registry dead NOT in snapshot: ['holder_change']
```
- 当前 `flagged` 只有 `rating_upgrade` / `roe`（dd 轴 `one_sided_pos`），**与反向侧因子无关**。
- `sector_rel_ret` 的 grade 是 `symmetric_neg`（`∈ _SYMMETRIC`，**不在** `_ASYMMETRIC`）
  ⇒ **它今天本来就不在 flagged 里** ⇒ 移出 `dead` **不改变** flagged 列表。
- ⇒ **「静默变空」不成立**。✅ 但**换成另一件真事**：移出 `dead` 后它**不再被这份周度报表复验**
  ⇒ **失去唯一的持续监视**（这是 `work-style-tier-not-delete` 的同族：分层可以，掉监视不行）。
  ⇒ 补救：迁移时**必须**把它**同时**登记进替代监视面（`factor_pnl_tracker` 观察层，或报表加显示新态）。

#### 4.2 顺带查出的 4 处**口径/文字缺陷**（不在 lead 的四问里，但同源）

| # | 位置 | 问题 | 实测 |
|---|---|---|---|
| a | `scripts/_spike_dead_symmetry.py:211-212` | 逐字说「unregistered 因子(`sector_ret`/`sector_rel_ret`/`block_premium`/`block_inst_net`)**未入登记簿**, 视为铁律默认 dead」 | ⛔ **stale**：实测四个**都是 `dead`**（`SELECT state FROM factor_registry` ⇒ 全 `('dead',)`；且四个都在 `DEAD_EVIDENCE` 里）。**状态列↔正文不同步** |
| b | `reverify_factors.json`（42 行） | 是 `DSR T=165` 口径的产物 | 现行常量 `DSR_N_TRIALS = 44`（`:215`）。⇒ **引用该文件必须标口径**。⚠ 好消息：该文件的 `failed_gates` 里 DSR 从不是唯一失败门 ⇒ T 变不改判决（`:204-214` 的零翻转实测依据） |
| c | `src/agent/factor_registry.py:27` | 逐字「`factor_registry.state` **没有任何行为消费者**」 | ⛔ **不准确**：有 1 处**报表行为**消费者（`_spike_dead_symmetry.py:192` 的 `st=="dead"` 门槛）+ 1 处自校验读回（`factor_pnl_tracker.py:188`） |
| d | `factor_registry.py:93-94`（`debt_to_asset` 的 `DEAD_EVIDENCE`） | 「高杠杆 h20 −0.82% t=−4.76 **只能当过滤器/排除项**, 不是信号」 | ✅ **原文已经写对了**，但**没有任何机制承载「排除项」** ⇒ 这是 §2 方案 A 的第 3 个候选对象，属**已写下的待办** |

#### 4.3 ⚠ 一处**证据与措辞不符**（我实测后新发现的）

`DEAD_EVIDENCE["main_net_flow"]` 逐字「主力净流入水平=追高马甲, **无 alpha**」、
`DEAD_EVIDENCE["super_large_flow"]`「**同族, 资金流死**」。

而证据（`reverify_factors.json`，h=20）是 **ex −0.75% / t −3.56** 与 **ex −0.83% / t −3.63** ——
**不是「无 alpha」，是「显著负 alpha」**。两者是不同的对象：
- 「无 alpha」⇒ 结论「没用」；
- 「显著负」⇒ 结论「**有方向性信息，但只能从回避侧兑现**」。

⇒ 这条正是 `negative-claim-gate` 要防的形态：**把方向性发现格式化成空结论，于是回避价值被一起埋掉**。
`factor_library.py:481-483` 对研究轨因子已经识别了这一点，但 **`main_net_flow`/`super_large_flow` 这两条没有**。

---

## 2. 建议的落地顺序（每步附判据 + 反向自证）

### P0 —（零代码改动）把「载体」量出来，再决定动不动

**为什么先做这个**：本项目「反向侧」失败的全部历史都是**死在载体上**（`sector_rel_ret` 0/8 冗余、
`amihud` 无载体、连板无载体），不是死在统计上。**先量载体，避免又一次「造好形状没作用对象」。**

- 动作：对 §2.3 序 1 的 `main_net_flow`/`super_large_flow`（双边），在**现行口径**下测：
  「双边排除 k=10% 后，**现有持仓/候选池里真被剔掉几只**」。
- 判据（双向）：**被剔掉的只数 > 0**（否则无载体 ⇒ 停），且被剔名单与现存 `回避闸`（若有）不重复。
- 成本：一个只读探针脚本（仿 `_scratch_sector_overlap.py` 的形态）。

### P1 — registry 加第 6 态 `filter`（**语义层**，不碰判决器）

- 改动面：`factor_registry.py` 的 `STATES`（`:53`）+ `seed()`（`:250-311`）+ `VERDICT_TO_STATE`（`:357-363`）；
  `check_summary_consistency.py:110-112` 的加总式 + `:126-133` 的 dead 不变量。
- 迁移对象（**只有 1 个有充分证据**）：`sector_rel_ret`（NWt −8.4 负向过滤器）。
  ⚠ **迁移必须连带**：从 `DEAD_EVIDENCE` 摘出（否则 #2 不变量红）。
- **判据（缺一不可，且必须双向）**：
  1. `python scripts/check_summary_consistency.py` 退出码 0（**同时**要有一次「故意漏改加总式」的**已知坏样本**运行，证明它会红 —— `work-style-guard-must-fail-on-known-bad`）。
  2. `pytest tests/test_add_observation.py tests/test_factor_registry_verdict.py` 全绿；
     并**新增 1 条**：对 `filter` 态因子调 `add_observation` 后，态**不得**被静默改成 `observing`（防 #3 连锁）。
  3. `_spike_dead_symmetry.py` 跑一次，确认 `sector_rel_ret` **没有掉出任何监视**（报表体现新态）。
- ⚠ **不要顺手把「方向反」的 4 个（|t|<2）一起迁** —— 它们**没有**反向证据，迁过去就是把 `dead` 换了名字，撞 `negative-claim-gate`。

### P2 — 新增 `backtest_exclusion()` 形状（**机制层**，本方案的主体）

- 见 §2.2 方案 A。**必须先做 P0**（载体），否则又是一个没作用对象的形状。
- **自证（这条是本方案唯一的技术硬要求）**：
  ① 单边 + `reference=全宇宙` 时，`NWt_excl` 与同 k 的 decile `NWt` **数值相等**（§2.0 推论 2）。
     这是**天然的双向夹逼**：实现错一点它就不等。
  ② 喂一个**已知会失败的样本**（例如参照组=被排除组自身 ⇒ `excess` 恒 0 ⇒ 必须报「恒零，非 PASS」），证明它不会空满足。
- **不许做的事**：⛔ 不许把 «overlay 的 t 显著» 当通过判据（t 是白送的）；
  ⛔ 不许在 overlay 上套用 gate8 覆盖 / gate11 容量的**原口径**（它们是 decile 形状的量，overlay 需要各自的类比量）。

### P3 — 把 P2 接到决策轨（**只有 P0 载体 > 0 才做**）

- 形态照抄 `panic_extreme` 的既有样板：`constraint_judge` 六关 + `wired`/`filter` 态 + 执行轨叠加层。
- ⛔ **不接 `_verdict`**：回避叠加层不是「一条能过 11 闸的选股因子」，硬套只会得到 FAIL，
  然后再一次被读成「死了」（即用户永久批评②的复发）。

---

## 3. 我认为 lead 的判断有错的地方（附实测）

1. **「`_verdict` 要 `excess>0`/`net>0` ⇒ 「避开的尾巴很差」这类只能判 FAIL」** —— **归因位置错了**。
   单侧的闸门是 3 个（gate1/2/7，行号见 §1.1），但**符号在输入端可选**（`direction`，8/44 声明 `low`），
   且仓库有 `direction="low"` 的调用先例。⇒ 若按 lead 的定位去改 `_verdict`，会落到 §2.2 方案 C（我判定应否决）。

   ⚠ **这条我本轮用实测把它做实了**（原来是推断）：`sector_rel_ret` 在**同口径**下
   `high` t=−2.607 **显著负** ⇒ gate1 FAIL；`low` t=+1.340 **不显著** ⇒ gate1 **也** FAIL。
   **两个方向都 FAIL**。⇒ 「单侧闸门」**不是**它被判死的充分原因——
   就算把 gate1 改成 `abs(excess)`，`low` 那条腿 `t=1.34` 仍然不过 `|t|>=2`。
   **所以「改闸门」这条修法在实测面前是无效的**；有效的是**加形状**（§2.2 方案 A）。

2. **「量：44 个因子里有几个的价值在反向侧」** —— 这个问题**在现有证据下不可直接答**，
   因为 **42 行证据文件里 0 个因子被双方向测过**（§1.3 实测）。
   我给的是**分层答案**（§1.4），并明确区分「有证据的反向真值(1)」「显著负号候选(2)」「只是点估计为负(4)」——
   ⛔ 把后两类说成「反向侧有价值」就是过度声称。
   ⚠ **另加一条 lead 没提的**：反向侧的**载体验证**（`sector_rel_ret` 对现篮子 **0/8 冗余**）与统计显著性**同等重要**，
   因为本项目「反向侧」的历史失败**全部死在载体上，不是死在统计上**（§2.3）。

3. **「`factor_registry.state` 无行为消费者」**（这条 lead 是从 registry docstring 转述的）——
   实测有 2 处（§4.2c）。其中 `_spike_dead_symmetry.py` 的是**报表行为**，会真实改变输出内容。
   ⇒ 改 state 前必须把这两处过一遍。

4. **lead 给的「`wired 2`」判断本身正确** —— 但它**低估了这 2 个的重要性**：
   它们不是「2 个例外」，而是**唯一在生产的两个因子**（`live=0`），
   且 `panic_extreme` **本身就是反向侧因子的活样板**。⇒ §2 的答案应在**这条既有样板里找**，而不是新造一套。

---

## 4. 未核清单（⛔ 判不了的**不写成结论**）

| # | 未核项 | 卡点 | 影响 |
|---|---|---|---|
| 1 | ~~`sector_rel_ret` 现行口径的 decile 超额与反向~~ | ✅ **本轮已补测**（§1.4c：high t=−2.607 / low t=+1.340，同进程同口径） | 已闭环 |
| 2 | **`super_large_flow`/`sector_rel_ret` 的双边排除净额与换手** | `backtest_exclusion` 形状**不存在** ⇒ 无法测。§2.3.1 的三行只是**公式估算**（且参照是「全宇宙」而非真实载体） | P2 的通过与否**目前判不了** |
| 3 | `main_net_flow high` 的**同口径配对** | 我的 `low`（t=+0.356）与 09-12 的 `high`（t=−3.56，T=165）**不同口径**，且这次批测量里 `main_net_flow` 只跑了 low | ⛔ **不可**用它算 `main_net_flow` 的双边幅度；补测需再 ~7min/例 |
| 4 | ~~`updown_vol_ratio low`（研究轨「方向反」最强反号者）~~ | ✅ **本轮已补测**：`ex=+0.069% t=+0.259` ⇒ **反向也是 ≈0**（§1.4d/§1.4f） | 已闭环。⚠ 另 3 个（`operating_margin`/`accrual_proxy`/`max_ret_20`）**仍未做反向实测**，但同族 4/4 已测者全为 ≈0 ⇒ 先验很低 |
| 5 | 口径差异的**幅度**（`super_large_flow high` 我测 t=−2.312 vs 09-12 记 t=−3.634） | 已知差异存在（**本轮实测**），**未定位**是窗口/成本分档/引擎修正哪一项造成 | ⚠ 引用 `reverify_factors.json` 任何数字都会**系统性高估**；`DEAD_EVIDENCE` 的整个证据链建立在该文件上 |
| 6 | `_scratch_sector_missed.py` / `_scratch_sector_overlap.py` 的**原始输出** | 两个脚本都在，**落盘输出都不在**（`grep -rln "lookback 窗口扫描"` 零命中） | 「反向 ≈0」「0/8 冗余」只有**摘要级**证据（`docs/factor-lifecycle-audit.md:128-130` / `falsified-registry.md:111,193`） |
| 7 | 中文卖方金工对「负向因子计价」的写法 | lead 已实测 6 条通路全封；我**未重复撞** | §2.1 只有英文 arXiv 3 篇 |
| 8 | `wigolo search` 能否恢复 | 池 `healthy 1/5`，Bing 只回**词典释义页**，`include_domains` 一加即 0 命中 | 英文**关键词**检索不可用；本轮可用通路只有 **arXiv API over https** |
| 9 | 44 因子**全量**反向侧普查 | 成本实测 **100–511s/例**、RSS 峰值 **~10GB**（有被 harness 守卫杀的风险，见 `finagent-bg-task-kill-gotcha`） | ⛔ **且我判定不该做**：搜索面翻倍而 `DSR_N_TRIALS` 固定 44 ⇒ 造假发现面（§2.2 方案 B） |
| 10 | P1 的 6 态迁移**对 `factor_pnl_tracker` 的实际行为** | 只读侦察**未跑**任何写路径（`add_observation` 会写 config + registry） | §4 表 #3 的「静默覆盖」是**读码推断**，**未用已知坏样本实测** |

---

## 5. 命令与产出（可复算）

```bash
# 0) 一致性（唯一有退出码的闸门）
"C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe" scripts/check_summary_consistency.py

# 1) 证据文件的方向覆盖（§1.3）
python -c "import json;d=json.load(open('reverify_factors.json',encoding='utf-8'));..."
    # → rows:42  direction counts:{'low':15,'high':27}  双测因子:[]

# 2) registry 现状（只读）
python -c "import sqlite3;c=sqlite3.connect('file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro',uri=True);..."
    # → dead 28 / untested 11 / observing 5 / wired 2, 总 46

# 3) 反方向实测（本轮新测；trial 计数器已置 no-op ⇒ 不写 factor_trial_count.json）
python - <<'PY'
import sys, time; sys.path.insert(0,'.')
import src.agent.factor_backtester as fb
fb._increment_trial_count = lambda: 0          # 只读测量: 不落盘
bt = fb.FactorBacktester()
CASES = [("super_large_flow","low",20), ("super_large_flow","high",20),
         ("sector_rel_ret","low",20),   ("sector_rel_ret","high",20),
         ("updown_vol_ratio","low",20)]
print(f"DSR_N_TRIALS(现行)={fb.DSR_N_TRIALS} BASE_COST={fb.BASE_COST} SPLIT_TUNE={fb.SPLIT_TUNE}")
for f,d,h in CASES:
    r = bt.backtest(f, None, direction=d, horizon=h); te = r['test']
    print(f"{f:18s} {d:5s} h={h} ex={te['excess_per_horizon']} t={te['excess_t']} "
          f"net={te['excess_net_per_horizon']} net_t={te['excess_net_t']} "
          f"verdict={r['verdict']['verdict']}")
PY
# → 见 §1.4c（5 例耗时 511+260+100+267s，`updown_vol_ratio` 未回）

# 4) 排除叠加层的算术（§2.0 的数值验证 —— 单边/双边两式）
python -c "...pred = -(k/(n-k))*exc_high; 比对 exc_excl ..."   # → 4 个 k 全部逐位吻合

# 5) 死结论 regime 对称性 / flagged 现状（§4.1）
python -c "...docs/dead-factor-regime-symmetry.snapshot.json + factor_registry..."
    # → flagged = ['rating_upgrade','roe'], 与反向侧无关 ⇒ 不会静默变空
```

**本轮实际执行的耗时（全部实测，非估计）**：
- 单例（`main_net_flow low`）：**413s**（含 `_load_qfq`）
- 批测量 5 例**逐例**：511s（首例含载入）/ 260s / 100s / 267s / 102s = **1240s ≈ 20.7 min**，RSS 峰值 **~10GB**
⇒ 单例均摊 ≈ **250s**。**44 因子全量双向普查 ≈ 3.7–5.5 小时 + 10GB RSS**
⛔ 这个成本本身就是「44 因子全量双向普查」不该做的直接理由（§2.2 方案 B）。

---

## 6. 一页结论

1. **Q1**：`_verdict` 有 3/11 个闸门只认正超额（gate1/2/7）——**属实**；但反向侧之所以**只能判 FAIL**，
   不在判决器，在**两处上游**：① 测试协议（0/14 因子双方向测过）② 回测形状（`excess` 只能表达「做多一个十分位」，
   **无 exclusion 形状**）。⭐ **且本轮用实测证否了「改闸门/翻方向」这条修法**：
   `sector_rel_ret` 同口径 `high` t=−2.607（显著负）⇒ FAIL、`low` t=+1.340（不显著）⇒ **也** FAIL。
   ⇒ 量出的反向侧对象：**有证据 1 个**（`sector_rel_ret`，`dead`）、
   **显著负号候选 2 个**（`main_net_flow`/`super_large_flow`，`dead`；其中 `super_large_flow` 是**双边**）、
   **仅点估计为负 4 个**（研究轨，`untested`）。
   ⭐⭐ **且本轮把「反向做多」整条路测死了**：4 个因子的反向腿 **4/4 不显著**（t=+1.34/−1.57/+0.36/+0.26）
   ⇒ **本项目的「反向侧」唯一可兑现形态 = 回避/排除，不是反着做多**（§1.4f）。
2. **Q2**：业内标准形态 = **investment exclusion list（负面筛选）**，即「排除」是**独立计价对象**（arXiv:1811.12166）；
   而短腿集中的信号被明写为「只适用 long-short」（arXiv:2606.29194）。
   **可执行方案** = 新增 `backtest_exclusion()` 排除叠加层。
   精确算术：单边 `excess_excl = −(k/(n−k))·excess_high`（k=10% ⇒ 幅度 **1/9**，**t 恒等**）；
   双边 `excess_excl = −(k/(n−2k))·(ex_high+ex_low)`（**t 不可推、必须实测**）。
   ⇒ **唯一真判据 = 扣费后净额 + 实测 overlay 换手**（t 对单边是白送的，对双边不是）。
   量级**估算**（⚠ 非测量，参照=全宇宙）：`sector_rel_ret` 单边排除 10% ≈ **+0.135%/期**（≈+1.6%/年），
   `super_large_flow` 双边排除 10%+10% ≈ **+0.117%/期**。
   ⛔ 不撞日频量价/GBDT 死路（不声称新 alpha），⚠ **会撞「没有作用对象」** ⇒ **P0 必须先量载体**。
3. **Q3**：`wired 2` = **设计如此**，由 `ROLE` + `check_summary_consistency.py:113-124` 两条不变量强制；
   且 `wired` 是**唯一在生产的状态**（`live=0`），`panic_extreme` 就是**反向侧因子的活样板**。
4. **Q4**：改 registry state 的**真实连锁只有 3 处**（加总不变量、dead 不变量、`add_observation` 静默覆盖）；
   **无任何交易/决策路径读它**。「下游静默变空」**实测不成立**（flagged 仍是 `rating_upgrade`/`roe`）；
   真风险是**被移出的因子掉出唯一的周度监视**。
5. **本轮另抓出 4 处文字/口径缺陷**（§4.2）：`_spike_dead_symmetry.py:211-212` 的 stale note、
   `reverify_factors.json` 的 T=165 口径、`factor_registry.py:27` 的「无消费者」陈述、
   以及 **`main_net_flow`/`super_large_flow` 把「显著负 alpha」写成了「无 alpha」**（§4.3，最应优先订正）。
