# 11 个研究轨因子 · **现行口径**回测证据（2026-09-20）

> **为什么落这份文件**：原始日志在 `logs/researched_factors_20260920.log`，
> **而 `.gitignore:51` 全局忽略 `*.log`** ⇒ **日志不在库里**。
> 同类先例：09-12 那份 `generated_factors/researched_run.log` **也一直不在库里**
> （同样被忽略），只有内联进代码的部分留了下来。
> ⇒ 按 [[work-style-finish-then-read-user]]「产出放在被 ignore 目录 = 看着已交付实则不在库里」，
> **把原始日志内联 + 解读落成 `docs/` 证据**。画像结论另落 `src/agent/factor_library.py`（与 `FACTORS` 同一事实源）。

## 一、怎么跑的

```
命令   python -X utf8 -m scripts.run_researched_factors
时刻   2026-09-20 01:03:36 启动 → 01:23:02 完成（11/11）
日志   logs/researched_factors_20260920.log（4634 B）
数据   df shape=(11170344, 50)  since=2018-01-01  selection=0.1
输入列 change_pct, amount, volume, eps_diluted, ocfps, bvps,
       asset_growth, equity_growth, current_ratio, quick_ratio, operating_margin  ← 11 列全在 ✓
```

**口径（与 09-12 那次的差别，逐条列出）**：

| 轴 | 09-12（旧口径） | **09-20（本跑）** | 方向 |
|---|---|---|---|
| DSR 的 T | **184–194**（**已被 09-17 修掉的全局单调计数器**，逐行不同） | **44**（09-20 改后的常量） | 放松 |
| 成本 | 09-05 修复版 | **09-16 印花税时段分档**（`BASE_COST_PRE=0.0015`） | 收紧 |
| 引擎 | 同 `backtest_generated`→`_backtest_series` | 同左（真引擎，含可买性/出场修正） | — |

**⚠ 按 `work-style-flip-same-caliber`**：两个口径都变过 ⇒ 两次的数值**只能叫「口径变化」，不是「翻转」**。

## 二、副作用核验（完全可归因）

```
<EXCLUDED_DATA_ROOT>/database/factor_trial_count.json   基线 396 @09-19 01:02:37  →  407 @09-20 01:20:53
                    ⇒ +11 = 正好本跑的 11 个因子，**零其他写入** ✓
```
（该计数器是 #173「僵尸计数器」：**写者活、读者死**，无行为消费者，故写入无害。
 本跑**没有**绕开它 —— 绕开会改调用链，风险大于收益。）

## 三、原始日志（全文内联，逐字）

```text
_load_qfq: 2599 行 close 送转断点(|ret|>30%) 置 NaN
[researched_factors] df shape=(11170344, 50)  since=2018-01-01 selection=0.1 only=None
[researched_factors] 列: ['change_pct', 'amount', 'volume', 'eps_diluted', 'ocfps', 'bvps', 'asset_growth', 'equity_growth', 'current_ratio', 'quick_ratio', 'operating_margin']
  [max_ret_20         dir=low ] verdict=FAIL    test_t=-0.5577172281201276 net=-0.003810091459953212 cov=0.9981829015184175 fail=['test超额>0且|t|>=2', 'test动态成本后净超额显著为正(net_t>=2)', '子区间符号一致>=0.75', '置换p<0.05', 'DSR>=0.95(去膨胀,T=44)']
  [idio_vol           dir=low ] verdict=FAIL    test_t=0.6364533459323521 net=-0.0029411452746950263 cov=0.9981829015184175 fail=['test超额>0且|t|>=2', 'test动态成本后净超额显著为正(net_t>=2)', '置换p<0.05', 'DSR>=0.95(去膨胀,T=44)']
  [idio_skewness      dir=low ] verdict=FAIL    test_t=1.8008574223436027 net=-0.0012897748832325462 cov=0.9981829015184175 fail=['test超额>0且|t|>=2', 'test动态成本后净超额显著为正(net_t>=2)', 'DSR>=0.95(去膨胀,T=44)']
  [amihud_illiq       dir=high] verdict=FAIL    test_t=1.134235304543486 net=-0.003759855574826694 cov=0.9981829015184175 fail=['test超额>0且|t|>=2', 'test动态成本后净超额显著为正(net_t>=2)', '置换p<0.05', 'DSR>=0.95(去膨胀,T=44)']
  [updown_vol_ratio   dir=high] verdict=FAIL    test_t=-1.8695103907673318 net=-0.004411825516399775 cov=0.9982183010319444 fail=['test超额>0且|t|>=2', 'test动态成本后净超额显著为正(net_t>=2)', 'DSR>=0.95(去膨胀,T=44)']
  [accrual_proxy      dir=low ] verdict=FAIL    test_t=-0.6900311246370572 net=-0.002917351167948987 cov=0.9962894804087747 fail=['test超额>0且|t|>=2', 'test动态成本后净超额显著为正(net_t>=2)', '置换p<0.05', 'DSR>=0.95(去膨胀,T=44)']
  [asset_growth       dir=low ] verdict=FAIL    test_t=-0.3649575177831928 net=-0.003167812041160938 cov=0.9680532164750654 fail=['test超额>0且|t|>=2', 'test动态成本后净超额显著为正(net_t>=2)', '子区间符号一致>=0.75', '置换p<0.05', 'DSR>=0.95(去膨胀,T=44)']
  [equity_growth      dir=low ] verdict=FAIL    test_t=-0.08383458619950644 net=-0.0028678827644508242 cov=0.9617569861446654 fail=['test超额>0且|t|>=2', 'test动态成本后净超额显著为正(net_t>=2)', '子区间符号一致>=0.75', '置换p<0.05', 'DSR>=0.95(去膨胀,T=44)']
  [current_ratio      dir=high] verdict=FAIL    test_t=0.7439083941117002 net=-0.002513629973981974 cov=0.9770167023752816 fail=['test超额>0且|t|>=2', 'test动态成本后净超额显著为正(net_t>=2)', 'train/test同号', '子区间符号一致>=0.75', '置换p<0.05', 'DSR>=0.95(去膨胀,T=44)']
  [quick_ratio        dir=high] verdict=FAIL    test_t=0.6203744939619201 net=-0.0025990972364330644 cov=0.9770167023752816 fail=['test超额>0且|t|>=2', 'test动态成本后净超额显著为正(net_t>=2)', 'train/test同号', '子区间符号一致>=0.75', '置换p<0.05', 'DSR>=0.95(去膨胀,T=44)']
  [operating_margin   dir=high] verdict=FAIL    test_t=-1.2807157773990339 net=-0.0035027930645491635 cov=0.979394861731019 fail=['test超额>0且|t|>=2', 'test动态成本后净超额显著为正(net_t>=2)', '置换p<0.05', 'DSR>=0.95(去膨胀,T=44)']

=== 研究产出因子回测汇总 ===
    max_ret_20         low  FAIL    t=-0.5577172281201276 net=-0.003810091459953212 cov=0.9981829015184175
    idio_vol           low  FAIL    t=0.6364533459323521 net=-0.0029411452746950263 cov=0.9981829015184175
    idio_skewness      low  FAIL    t=1.8008574223436027 net=-0.0012897748832325462 cov=0.9981829015184175
    amihud_illiq       high FAIL    t=1.134235304543486 net=-0.003759855574826694 cov=0.9981829015184175
    updown_vol_ratio   high FAIL    t=-1.8695103907673318 net=-0.004411825516399775 cov=0.9982183010319444
    accrual_proxy      low  FAIL    t=-0.6900311246370572 net=-0.002917351167948987 cov=0.9962894804087747
    asset_growth       low  FAIL    t=-0.3649575177831928 net=-0.003167812041160938 cov=0.9680532164750654
    equity_growth      low  FAIL    t=-0.08383458619950644 net=-0.0028678827644508242 cov=0.9617569861446654
    current_ratio      high FAIL    t=0.7439083941117002 net=-0.002513629973981974 cov=0.9770167023752816
    quick_ratio        high FAIL    t=0.6203744939619201 net=-0.0025990972364330644 cov=0.9770167023752816
    operating_margin   high FAIL    t=-1.2807157773990339 net=-0.0035027930645491635 cov=0.979394861731019

存活 0/11(PASS/NARROW)。全 FAIL 则继续坐实「免费公开单因子无结构性横截面 alpha」。
```

## 四、与 09-12 旧口径逐因子对照

| 因子 | 旧 t | **现行 t** | Δ | 现行失败闸门数 | 解读 |
|---|---|---|---|---|---|
| `amihud_illiq`     | **+2.07** | **+1.13** | **−0.93** | 4 | ⚠ **掉出「仅败成本」**：现行下原始超额也不显著 |
| `idio_skewness`    | +1.79 | +1.80 | +0.01 | **3** | 未变 |
| `current_ratio`    | +0.07 | **+0.74** | **+0.67** | 5 | ⚠ **无信号 → 弱正向** |
| `quick_ratio`      | +0.05 | **+0.62** | **+0.57** | 5 | ⚠ **无信号 → 弱正向** |
| `idio_vol`         | +0.54 | +0.64 | +0.09 | 4 | 未变（单变量不显著；FM 回归控变量后仍最强）|
| `equity_growth`    | −0.27 | −0.08 | +0.19 | **6（最多）** | 未变（含 train/test 异号）|
| `asset_growth`     | −0.44 | −0.37 | +0.08 | 5 | 未变 |
| `max_ret_20`       | −0.13 | **−0.56** | −0.43 | 5 | 反向**更强** |
| `accrual_proxy`    | −0.16 | **−0.69** | −0.53 | 5 | 反向**更强** |
| `operating_margin` | −1.26 | −1.28 | −0.02 | 3 | 未变 |
| `updown_vol_ratio` | −1.52 | **−1.87** | −0.35 | 3 | 反向**最强** |

**存活 0/11；verdict 零翻号。** ⇒ 与 `factor-defects` 的「42 行跨三口径 0 翻号」结论**同向**。

## 五、三条解读（都基于上表，不外推）

**① `amihud_illiq` 掉出「窄而真」（h=5）**
旧口径 t=2.07「原始超额显著、只败成本」；现行 **t=1.13 不再显著**
⇒ **那次「显著」是旧口径的产物** —— 与 `factor-defects` 的发现同向
（旧重实现有前视 `entry_chg` + 缺 `_sellable_exit_close` ⇒ 收益序列被抹平 ⇒ 虚高）。

⚠⚠ **但不能据此推翻 `docs/falsified-registry.md:108` 的 B1**：那条是 **h=60 净 PASS**
（t=3.40 / net **+5.07%** / DSR 0.968，分年 11 年 9正2负）。**本表是 h=5 ⇒ 两个不同 horizon，不可互推。**

⇒ **单列待办**：`amihud_illiq` 在**现行口径 + h=60** 下重测，才能判 B1 是否仍成立。

**② `current_ratio` / `quick_ratio` 双双从 ~0.05 升到 ~0.62–0.74**
同族（流动/速动比率）**一起动**；且**现行口径只会更严**（成本收紧）⇒
变化更可能来自**真引擎的可买性/出场修正**（旧重实现把极端值抹平了）。
**仍不显著（<2），但值得纳入下一次观察。**

**③ 方向反的一类（4 个）全部变强或持平**
`max_ret_20` −0.13→−0.56 · `accrual_proxy` −0.16→−0.69 · `updown_vol_ratio` −1.52→−1.87
⇒ **若这批因子有价值，价值在「反向/回避」侧** —— 按用户永久批评②，**反向必须单独计价**，
不能被 `dead` 一并埋掉。

## 六、口径边界（诚实标注）

- 本次跑的是 **h=5 单因子等权 top-decile**（`selection=0.1`），**不是组合、不是多 horizon**。
- **`--since 2018-01-01`**，非全历史。
- **单变量** ⇒ 本表**不能**回答「控市值/行业后是否显著」——
  `idio_vol` 就是反例（单变量 t=0.64，FM 回归控变量后 IC t=−9.08）。
- 归因到「真引擎修正」是**推断**（②），未做单变量实验证明；如需坐实，应像 `factor-defects` 那样
  **只改一项**重跑对比。
- ⚠ **2026-10-31 订正（h 标签，三处同改；数值一个没动）**：本文件此前把**本次运行**的 horizon 标成 `h=20`
  —— 现已改为 **`h=5`**（改的位置：§五① 标题 · §五① 下方与 B1 的对比句 · 本条上方 §六 第一条）。
  **一手链条**（`git show 223d823e`）：`scripts/run_researched_factors.py:108` 调用
  `bt.backtest_generated(fv, name, args.since, direction=…, selection=…)` **不传 horizon** ⇒
  `backtest_generated(..., horizon=None)` ⇒ 函数体首行 `h = horizon or self.horizon` ⇒
  `__init__(db_path: str = DB, horizon: int = 5)`（同文件 `:1045`）⇒ **实际跑的是 h=5**。
  **反证已排除**：仓内 `sitecustomize.py` 0 命中；`importlib.util.find_spec('sitecustomize')` 在
  Python 3.11.9 与 3.14.6 上**都是 `NONE`**；入口脚本对环境变量读取 **0 处**。
  ⚠ **仍未升级为直读**：原始日志 `logs/researched_factors_20260920.log`（29 行）`grep -ic horizon` = **0**
  ⇒ 「h=5」是**代码推定**，⛔ 不是那次的打印值。要变成直读只能重跑并让它打印 `horizon_days`。
  详见 `docs/audit-20261031/decision-lists-20261031.md` §⑩.6。

关联：[[finagent-factor-synthesis-series]]（FM 回归 11 因子）· [[finagent-reverify-all-factors]]
· [[work-style-flip-same-caliber]]（跨口径只能叫口径变化）
