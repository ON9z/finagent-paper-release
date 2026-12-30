# 证据 · `analyze screen` 的 (a) 权重随预设走 + (b) 技术指标补齐（2026-09-19）

承接同日 [pe/pb 打分方向修复](evidence-20260919-pe-direction-fix.md)（那个是**方向**反了）。
本批修的是**权重**与**数据供给**两件事 —— 它们互相咬合，所以一起做。

---

## (a) 权重随预设走

### 修的三个子缺陷

| # | 缺陷 | 实测/判据 |
|---|---|---|
| a1 | `_compute_composite_score` 用**写死的常量权重** `pe .25 + pb .15 + chg .25 + turn .10 + amt .10 + rsi .15`，对 5 个预设**一模一样** | `momentum` / `oversold_bounce` / `small_cap` **都没有 pe/pb 闸，却有 40% 的分数来自 pe+pb** —— 一个「动量」筛选器四成权重在考便不便宜 |
| a2 | `oversold_bounce` **闸与打分自相矛盾** | 闸是 `rsi_max: 35`，而打分项 `1 - \|rsi-55\|/55` 在 [0,35] 内**给 rsi=35 最高分** ⇒ 名为「超卖反弹」的预设把**最不超卖**的排第一。旧版实测 `rsi10=0.594 < rsi30=0.648` |
| a3 | **方向散落在每个分支里各写一遍** | 正是 pe/pb 那个 bug 的温床：注释写 `lower is better`、代码写 `ascending=True`，两处独立文档都写对而代码写反 |

### 改法

抽两张表：
- `_FACTOR_ASCENDING` —— **方向的唯一事实源**（因子的性质，与预设无关）；
- `_PRESET_WEIGHTS` —— **权重是预设的选择**，每项 `(权重, 计分方式)`，计分方式只有
  `"rank"`（方向查上面那张表）与 `"rsi_sweet"`（RSI≈55 最优）两种。
- 每个预设 dict 显式带 `"weights"`；自定义 `filters` 落到 `_DEFAULT_WEIGHTS`。
- **未登记方向的因子 ⇒ `raise KeyError`**，不猜。

### ⚠ 一个必须说清的自我纠正

我最初把「按实际可用因子**重归一化**」当成**正确性修复**。想清楚后是错的：
`used`（权重和）只取决于「哪些列存在」，**对每一行是同一个常数** ⇒ 除以它是单调变换
⇒ **不改变排序**。它修的是**量纲** —— 缺列的预设此前最高分只有 ~0.66，而 CLI 会把
`Score` **打印给用户看**（`analyze_commands.py:239`）⇒ 不同预设的分数不可比。
**排序不受影响这件事必须说清楚**，否则后人会以为它是正确性修复而去「优化」它。

### 守卫自证（6/6，拿 HEAD 版当已知坏版本）

```
断言                          旧版      新版      说明(旧)
------------------------------------------------------------------------------
预设自带 weights                FAIL    通过      模块没有 _PRESET_WEIGHTS
权重和=1                       FAIL    通过      模块没有 _PRESET_WEIGHTS/_DEFAULT_WEIGHTS
momentum 不受 pe/pb 影响        FAIL    通过      pe/pb 翻转改变了 momentum 分数
oversold 越超卖越好              FAIL    通过      rsi10=0.594 vs rsi30=0.648
缺列时归一化                      FAIL    通过      min=0.233 max=0.660（缺 rsi_14 时）
未登记方向 raise                 FAIL    通过      静默跳过、不 raise
------------------------------------------------------------------------------
旧版挂 6 条（须 > 0） · 新版挂 0 条（须 == 0）
```

复现：`scripts/_verify_screen_weights.py`（会自己 `git show` 出旧版模块）。

---

## (b) 技术指标补齐

### 缺陷：**四个技术闸从未生效过**

`screen_stocks` 把每个闸都写成 `if ... in df.columns:`，而 `analyze screen` 拼出的 df
**只有** `code/close/change_pct/volume/amount/turnover/pe_ttm/pb/total_mv/circ_mv/name/market/industry_sw_l1`
—— **没有 `sma_20` / `sma_60` / `rsi_14`** ⇒ 条件不满足就**静默跳过**。

（第一次测这条时我**测错了**：我自己往 df 里加了那三列，等于把 guard 喂成 True，
所以第一轮报「无跳过」。改成「按 `analyze_commands.py` 一列不加地重拼」才测出来。）

### 改法

`StockRepo.get_qfq_ohlcv_window(end, trading_days=120)` 取窗口 →
`analyze_commands._technical_snapshot()` 用 **canonical 实现**
（`src/analysis/technical.py::compute_sma / compute_rsi`）算 → merge 回 df。

### 三条诚实规则（每条漏掉都会造出「看起来对的错数字」）

1. **必须按 code 分组**再算 —— `compute_rsi` 用 `ewm(adjust=False)`，
   在拼接帧上算会让**上一只股票的尾部污染下一只的头部**；
2. **历史不够 ⇒ NaN，绝不保留短窗口凑出来的假指标** —— `compute_sma` 内部是
   `min_periods=1`，只有 3 天历史的股票也会得到一个「sma_60」（=3 天均值），
   那会让 `close > sma_60` 被假值骗过；NaN 在比较里恒 False ⇒ 保守剔除；
3. **只给「最后一根就是 asof」的股票** —— 停牌股在窗口里最后一行是它**更早**的交易日，
   拿那天的均线去比 asof 的 close 是**跨日期错配**。

### ⚠ 自己的死代码（自查抓到）

第一版写了 `if len(g) < RSI_MIN_BARS(15): rsi_14 = NaN`。但能进循环的 code 必然已有
≥ `SMA_MIN_BARS`(20) 根 ⇒ **该分支不可达**（死代码，「缺消费者=死代码，注释会持续说谎」）。
已删除，改为一个**不变量测试** `test_sma_min_bars_covers_rsi_warmup`：
若日后把 `SMA_MIN_BARS` 降到 15 以下，测试会红，提醒把 RSI 判补回来。

### 连锁效应（实测，2026-09-18 全市场）

| 预设 | 补指标前通过 | 补后 | 变化 | 闸是否真生效 |
|---|---|---|---|---|
| `momentum` | 1,202 | **614** | −588 | ✅ |
| **`oversold_bounce`** | **3,963** | **105** | **−3,858** | ✅ |
| `high_quality` | 269 | **100** | −169 | ✅ |
| `value` | 536 | 536 | 0 | —（本无技术闸，**不该变**）|
| `small_cap` | 1,926 | 1,926 | 0 | —（同上）|

**`oversold_bounce` 此前放进 3,963 只、其中 97.4% 不该通过 ⇒ 它实际上等于「没有过滤」。**

指标覆盖率：`sma_20` 6,837 / `sma_60` 6,758 / `rsi_14` 6,837（输入 6,879 行）。

复现：`scripts/_verify_screen_technicals.py`。

---

## 已知的代价与缺口（**明说，不藏**）

1. **`_technical_snapshot` 要 ~25–30s**（SQL 取窗口 7.9s / 845,773 行 + 逐 code 算 16.6s / 7,198 只）
   —— 对 CLI 是明显的体验退化。**没有加缓存**：该窗口能被后续回补改写（本批刚修的
   `stock_daily_qfq` 污染就是历史日被回写），按 `asof` 做缓存会**引入过期风险**，
   而「状态代时长」正是本项目反复踩的病。留作后续优化（只算每组最后一根即可大幅降本）。
2. **没有「接线」回归测试**：本缺陷的根因在 `analyze_commands.py` **没有提供数据**，
   属**接线**缺陷，纯单测（对 `screening.py`）抓不到 —— 旧 `screen_stocks` 的过滤逻辑
   本身是对的。现有守卫是 ①`_technical_snapshot` 的三条诚实规则单测 + ②上面的端到端实测数字。
   **若有人日后删掉那次 merge，测试不会红。**这是**已知缺口**。
   缓解：取不到指标时 CLI 会**响亮打印警告**（不静默降级），使该失效在输出里可见。
3. **⚠ 指标源本身带伤**：`stock_daily_qfq` 已知有 **2,504 行**跨代码污染
   （见 `finagent-qfq-crosscode-corruption`），其中 **2026-09-09 的 19 行落在 120 交易日的
   MA/RSI 窗口内** ⇒ 那 19 只的均线/RSI 有轻微偏差。修复后再重算即可消除。

## 验证

```
pytest -q  →  530 passed in 40.27s     （本批前 527）
analyze screen --preset {momentum,value,oversold_bounce,high_quality,small_cap} 全部跑通
```
