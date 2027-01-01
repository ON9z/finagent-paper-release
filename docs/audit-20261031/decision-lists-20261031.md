# 三份可直接执行的清单（2026-10-31 · backlog 侦查 lane 第三轮）

> **本文件性质**：只读侦查的报告件。⛔ 未改任何账本格、⛔ 未改代码、⛔ 未写生产库、⛔ 未 commit。
> **解释器**：以下所有 rc 均指
> `C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe`（下称 **Python311**）。
> ⚠ 3.14.6 缺 sqlalchemy，导入 `src.agent` 即炸，本文件一次都没用它。
> **生产库连接**：一律 `file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro`（只读 URI）。
> **计数口径**：文中每个数标 `[实测]` / `[转述]` / `[未核]`；`[实测]` = 本次命令现算且 rc=0。

---

## §⑩ `amihud_illiq` 记录冲突的对账

### ⑩.0 一句话判决

**两个数不是同一个量。** 同因子、同方向、同 selection、同中性化，但 **h 不同（20 vs 5）、样本起点不同（2016-01-04 vs 2018-01-01）、数据快照不同**。
⇒ 按 `work-style-two-denominators-both-correct`，这**不是符号冲突**，是**两个量**；两边都不必判错。
⚠ 但第二处**文档自己的 h 标签写错了**（它标 h=20，实际代码路径跑的是 h=5）—— 错的是标签，不是那个数。

### ⑩.1 两处出处（逐字）

**A（正值 +0.013258）** —— 库表行，一手：

```sql
-- 只读：Python311 rc=0
SELECT id,horizon_days,selection,created_at,status FROM factor_hypotheses WHERE id=28;
-- → (28, 20, 0.1, '2026-10-28 23:38:11', 'pending')
```

- 出处：`<EXCLUDED_DATA_ROOT>/database/market_data.db` · 表 `factor_hypotheses` · **主键 `id=28`**
- `factor='amihud_illiq'` · `name='高Amihud非流动性(流动性第二维溢价)'` · `direction='high'` · `selection=0.1` · `horizon_days=20` · `status='pending'`
- 值：`metrics.test.excess_net_per_horizon = 0.013258231362959371` `[实测]`（rc=0）
- 同行的 `metrics.test.excess_t = 2.307234681661837`（毛 t）、`excess_net_t = 1.6411253565373987`（净 t）
- 写入者：夜间 `factor_researcher` 假设流水线（LLM 提案 → `_backtest_one` → INSERT），`created_at=2026-10-28 23:38:11` `[实测]`

**B（负值 −0.003760）** —— 文档内联的原始日志，二手：

- 出处：`C:/Users/<USER>/finagent/docs/evidence-20260920-researched-factors-current.md:49`（同值复见 `:62`）
- 逐字：`[amihud_illiq dir=high] verdict=FAIL test_t=1.134235304543486 net=-0.003759855574826694 cov=0.9981829015184175`
- 产生它的命令（该文件 §一 逐字）：`python -X utf8 -m scripts.run_researched_factors`，2026-09-20 01:03:36 → 01:23:02，`df shape=(11170344, 50)  since=2018-01-01  selection=0.1`
- 该批 **11 个因子 net 全负**，amihud 是其中一行 —— 这就是「把它算进整批负值」的那一处 `[实测：文件:49/62 原文]`
- 值本身**本次未复跑** ⇒ `[转述]`

### ⑩.2 两行对照表

| 轴 | A：`factor_hypotheses` id=28 | B：`evidence-20260920…md:49` |
|---|---|---|
| **值** | `test.excess_net_per_horizon` = **+0.013258231362959371** `[实测]` | `net` = **−0.003759855574826694** `[转述]` |
| **字段语义** | 动态成本后、每 h 日一期的净超额 | **同名同义**字段（`scripts/run_researched_factors.py:108` 读的就是 `excess_net_per_horizon`）`[实测：代码]` |
| **h** | **20**（DB 列 `horizon_days=20`）`[实测]` | **5**（代码路径推定，见下）`[实测：代码]`；⚠ 文档 §五① 自标「h=20」**与代码路径不符** |
| **样本起点** | 2016-01-04（`metrics.available_since`；`full.n_dates=2597`）`[实测]` | 2018-01-01（文件 §一 逐字）`[实测：文件]` |
| **样本量** | full n_dates 2597 · test n_dates 780 · test n_eff 50（split 0.5/0.7）`[实测]` | df 11,170,344 行 × 50 列（全文，未拆 train/test 的 n_dates）`[转述]` |
| **selection** | 0.10 | 0.10（`--selection` 默认值）`[实测：代码]` |
| **direction** | high | high `[实测：文件]` |
| **中性化** | `sector,size` | `sector,size`（`backtest_generated` 默认 `DEFAULT_NEUTRALIZE`）`[实测：代码]` |
| **成本** | 动态成本：`cost_model = {base 0.001, illiq 0.001, cap 0.0075}` **＋** 印花税时段分档（`STAMP_DUTY_CUTOFF=2023-08-28`，前 `BASE_COST_PRE=0.0015`）`[实测：DB + 代码]` | **同一组常量**（`git show 223d823e` 逐字：`ROUNDTRIP_COST=0.0015` · `BASE_COST=0.001` · `BASE_COST_PRE=0.0015` · `ILLIQ_COST=0.001` · `COST_CAP=0.0075` · `STAMP_DUTY_CUTOFF=2023-08-28`）`[实测：代码]`；⚠ 那次运行时加载的**确**是这份文件 `[未核]` |
| **se / t 口径** | `excess_t` 为 NW t（同结果里另有 `excess_t_naive`；比值≈3.87），净 t = `excess_net_t=1.641` `[实测]` | 只有 `test_t=1.134`（毛）与 `net=`（无 net_t）`[转述]` |
| **多重检验 T** | `verdict.trial_count = 45`，DSR = 0.8452 | `T=44`（文件逐字 `T=44`）`[实测：文件]` |
| **数据快照** | 2026-10-28 的面板（2026-10-30 的库） | 2026-09-20 的面板（11,170,344 × 50）`[转述]` |
| **判决** | FAIL（`net_t>=2` 与 `DSR>=0.95` 两门挂）`[实测]` | FAIL（4 门挂）`[转述]` |

**B 的 h=5 是本次一手复核的代码结论**（不是抄第二轮的）：

```
git show 223d823e:scripts/run_researched_factors.py   # 09-19 版 = 09-20 跑的那一版（之后无提交）
  :97   bt = FactorBacktester(args.db)                # 未传 horizon
  :108  res = bt.backtest_generated(fv, name, args.since, direction=direction, selection=args.selection)
git show 223d823e:src/agent/factor_backtester.py
  :1045 def __init__(self, db_path: str = DB, horizon: int = 5):
  # backtest_generated 内 h = horizon or self.horizon ⇒ h = 5
```

⇒ 文档 §五① 那句「`amihud_illiq` 掉出『窄而真』（h=20）」的 **h=20 标签是错的**；它比对的两个数其实是 **h=5 vs 旧口径**，不是 h=20。
⚠ 这与 `docs/decision-capacity-floor-20260922.md:340` 的第二轮实测结论一致（它用四档复现：**h=5 才负**，h=20 是 +0.01324）`[转述]`。

### ⑩.3 同族还有两个数（别再把它们混进来）

| 读数 | 出处 | 口径 | 状态 |
|---|---|---|---|
| **+0.01324** | `docs/decision-capacity-floor-20260922.md:340` | h=20 · since=2016-01-04 | `[转述]`；与 A 的 +0.013258 差 **1.8e-05** ⇒ 互为交叉印证 |
| **−0.0024** | `docs/falsified-registry.md:87`；`docs/_digest/e2aba827.md:1247` | h=5 · since=2016-01-04 | `[转述]`；与 B 的 −0.00376 同号不同窗（差 0.0014） |

⇒ amihud 的净超额是一个 **h 曲面**，不是单一符号：h=5 负、h=20 正、h=60 正（B1：net +5.07%、DSR 0.968）。**只报一行数就是漏掉 horizon 这个主变量。**

### ⑩.4 还缺什么才能判

1. **B 的 `horizon_days` 从未被打印**（那份日志只有 `test_t/net/cov`）。本次用 `git show 223d823e` 的代码路径定到 h=5 —— 这是**代码推定**，不是那次运行的直接读数。要变成直接读数，需重跑 `python -m scripts.run_researched_factors --only amihud_illiq` 并让它打印 `horizon_days`（⚠ 会 +1 到 `factor_trial_count.json` 并耗内存，本 lane 未跑）。
2. **A 的样本起点没有落进 metrics 的日期字段**，只有 `available_since=2016-01-04` 与 `n_dates=2597`。旁证：库内 `stock_daily_qfq` 自 2016-01-04 起共 **2628** 个交易日 `[实测]`，2597 = 2628 − 31（h=20 的尾部截断 + 早期 NaN），与 since=2016 相符。
3. 若要把两个数**放在同一张表里**，必须先统一 h 与 since；否则它们只能各自陈述。

### ⑩.5 本节怎么算我错

> ⚠ **状态指针（2026-10-31 14:5x 追加）**：①③ 已在 **§⑩.6 关闭**（实测反证都不成立）；② 仍开。

- **① 我把「文档标签」当成了「运行参数」。** 我用 `git show` 证明的是 **09-19 版代码**的默认 h=5；若 09-20 运行时环境里有别处 monkeypatch / 环境变量改过 horizon，我的结论会错。**反证法**：查 `git show 223d823e:scripts/run_researched_factors.py` 全文，除 `--since/--selection/--only/--db` 外无 horizon 入口；但**没有查环境变量与 sitecustomize**。
- **② 我拿 `n_dates` 反推 since。** 2597 与 2628 的差可以是「尾部截断」也可以是「别的起点恰好同长度」。**能让我错的输入**：若某次运行 `since=2016-01-04` 但面板被 `_load_qfq` 的 `close>0` 过滤掉更多早期行，`n_dates` 会偏小，而我仍会读成「相符」。
- **③ 我把 B 的值标了 `[转述]`。** 如果文件 `:49` 的数在某次编辑中被手改过（而非原样内联日志），我的对照表就建立在一个坏样本上。**未核**：没核对 `logs/researched_factors_20260920.log`（该文件被 `.gitignore` 忽略，可能已不存在）。

### ⑩.6 2026-10-31 14:5x 一手复核：**原生日志就在盘上**，⑩.5 的 ①③ 关闭

⭐ **前提纠正**：⑩.5③ 说「该文件可能已不存在」——**错**。实测 `logs/researched_factors_20260920.log` **在盘上**（4,634 B，mtime `Sep 20 01:22`；同名 `.err` **0 B**）。⇒ B 的每一个数都能从**原始日志**直读，不再依赖证据文档的转录。

| 项 | 一手读数（逐字） | 结论 |
|---|---|---|
| B 的 net | 原生日志 `:7` 与 `:20` 两处逐字 `net=-0.003759855574826694` | 与 `evidence-20260920-…md:49`/`:62` **完全一致** ⇒ **B 的值由 `[转述]` 升为 `[实测：原始日志]`**；「被手改过」的反证不成立 |
| B 的 since | 原生日志 `:2` `[researched_factors] df shape=(11170344, 50)  since=2018-01-01 selection=0.1 only=None` | **2018-01-01 是一手读数**（原先只是证据文档 §一 的自述） |
| B 的 T | 原生日志 11 行判决串每行都带 `DSR>=0.95(去膨胀,T=44)` | **T=44 是一手读数** |
| 数据清洗 | 原生日志 `:1` `_load_qfq: 2599 行 close 送转断点(|ret|>30%) 置 NaN` | 此前未记 ⇒ 补录（⚠ **⛔ 不要与 A 的 `n_dates=2597` 混**：2599 是**被置 NaN 的行数**，2597 是**交易日数**，两者都是「259x」但**不是同一个量**） |

**⑩.5① 关闭** —— horizon 的两条覆写通道实测都不存在：

1. `find . -name sitecustomize.py`（排除 `.git/`）⇒ **0 命中**；`importlib.util.find_spec('sitecustomize')` 在 **Python 3.11.9** 与 **Python 3.14.6** 两个解释器上**都是 `NONE`**。
2. `git show 223d823e:scripts/run_researched_factors.py` 全文对 `environ|getenv|setdefault|horizon|HORIZON` **只有 1 处命中**：`:112` 的 `excess_net_per_horizon`（**值字段名，不是参数**）。
3. `__init__` 体逐字 `self.horizon = horizon`（**无条件赋值，无环境覆写**）。

⇒ 「09-20 那次若被 monkeypatch / 环境变量改过 horizon」这个反例，**在可达的两条通道上都不成立**。

**仍未升级的一条（照实记）**：**horizon 本身从来没被打印过**（原生日志全文 29 行（`wc -l`），`grep -ic horizon` = **0**，rc=1）。⇒ **h=5 仍然是代码推定**，依据是 `backtest_generated(self, fv, name, since, direction, selection, horizon=None, …)`（`:1383-1384`，调用方 `:108` 不传）+ `h = horizon or self.horizon`。⭐ **本笔不把它写成直读**。要变成直读只有一条路：重跑 `--only amihud_illiq` 并让它打印 `horizon_days`（会 +1 到 `factor_trial_count.json`、吃内存，**本 lane 未跑**）。

**⑩.5② 不变** —— A 侧「用 `n_dates` 反推 since」的歧义仍在；本笔没有新的 A 侧读数。

⚠ **因此，⑩ 的待裁事项一条没变、证据链更硬**：要动的仍然只是 `docs/evidence-20260920-researched-factors-current.md` §五① 那个 **h 标签**（`h=20` → `h=5`），**数值一个都不改**。⛔ 未获点名，本笔未动该文件。

---

## §⑪ `python -m src.agent.factor_registry annotate` 的写面清单（dry-run 推导）

### ⑪.0 一句话

**影响 40 行 / 1 个表（`factor_registry`）· 0 行 `factor_interventions`。** 其中 **22 行 note 内容会变**（13 行是 `NULL → 死因全文`），**18 行内容不变但 `updated_at` 会被刷成今天**。
⚠ 该子命令**没有 dry-run 开关**；以下是**按代码写入路径推导**的结果，**未实跑**（`annotate` 一次都没执行）。

### ⑪.1 代码路径（逐字）

`C:/Users/<USER>/finagent/src/agent/factor_registry.py`：

```python
# :653-654  CLI 只有这一条路，没有 --dry-run / --yes
elif args and args[0] == "annotate":
    print(f"annotated={annotate_dead()}", flush=True)

# :444-473  annotate_dead()
for f, ev in DEAD_EVIDENCE.items():
    row = c.execute("SELECT state FROM factor_registry WHERE factor=?", (f,)).fetchone()
    if not row or row[0] != DEAD:
        continue                                  # ① 非 dead 一律跳过
    c.execute("UPDATE factor_registry SET note=?, updated_at=? WHERE factor=?",
              (ev, _today_iso(), f))              # ② 无条件覆盖 note + 刷新时间
    has = c.execute("SELECT 1 FROM factor_interventions WHERE factor=? LIMIT 1", (f,)).fetchone()
    if not has:
        c.execute("INSERT INTO factor_interventions (factor,state_from,state_to,who,why) "
                  "VALUES (?,?,?,?,?)", (f, None, DEAD, "evidence", ev))   # ③ 仅当零干预时补一条
    n += 1
```

**必须点出的两处与 docstring 不符**：

1. docstring 说「只更新 `state='dead'` 且 **note 仍是「铁律默认」** 的因子」——**代码里没有 note 条件**。它会把 **40 行全部**重写（含 18 行 note 已经等于死因全文的）。⇒ 实际写面 = 40，不是「只剩默认文案的那几行」。
2. `_init_db()`（`:279-284`）执行 `executescript(SCHEMA)`；表已存在时是 no-op DDL，但**若表缺失会建表**（本库 63 行都在，不触发）。

### ⑪.2 写面总数（推导，未实跑）

| 项 | 数 | 依据 |
|---|---|---|
| `DEAD_EVIDENCE` 键数 | **45** | `[实测]` Python311 import 现读 |
| 其中 `factor_registry.state='dead'` | **40** | `[实测]` 只读连库 |
| 其中 `state='filter'`（**跳过**） | **5**：`gap` / `debt_to_asset` / `main_net_flow` / `super_large_flow` / `sector_rel_ret` | `[实测]` |
| **`factor_registry` UPDATE 行数** | **40** | `[实测]`（推导：代码 ② 对每个 dead 都执行） |
| **`factor_interventions` INSERT 行数** | **0**（40 个因子每个已有 ≥1 条干预） | `[实测]` |
| 当前 `factor_interventions` 最大 id | **72**（共 72 行） | `[实测]` |
| note 内容真变 | **22** | `[实测]` |
| 其中 NULL → 死因全文 | **13**（全部是 `fpit_*`） | `[实测]` |
| note 不变但 `updated_at` 被刷新 | **18** | `[实测]` |
| 返回值 | `annotated=40` | 代码 ④ `n` 的计数与 UPDATE 行数相同 |

**影响 40 行 / 1 个表。** 回滚只需还原 `factor_registry` 的 `note`+`updated_at`；`factor_interventions` 本次推导为 0 插入，但仍给出「按 id 水位切除」的回滚以防实跑时状态已变。

### ⑪.3 明细（40 行全列；新值 = `DEAD_EVIDENCE[factor]` 全文，定义在 `factor_registry.py:127` 起）

| 主键 `factor` | state | `since` | 旧 `updated_at` | note 变化 | 既有干预数 |
|---|---|---|---|---|---|
| analyst_rating | dead | 2026-09-10 | 2026-09-26T22:47:33 | 78字 → 495字 | 1 |
| block_inst_net | dead | 2026-09-16 | 2026-09-26T22:47:33 | 内容不变(65字) | 1 |
| block_premium | dead | 2026-09-16 | 2026-09-26T22:47:33 | 内容不变(77字) | 1 |
| bm_lf | dead | 2026-09-26 | 2026-10-09T12:40:43 | 内容不变(180字) | 1 |
| bm_ttm | dead | 2026-09-26 | 2026-10-09T12:40:43 | 内容不变(201字) | 1 |
| close_pos | dead | 2026-09-10 | 2026-09-26T22:47:33 | 34字 → 106字 | 1 |
| ev_ebit_lyr | dead | 2026-09-26 | 2026-10-09T12:40:44 | 内容不变(201字) | 1 |
| fpit_ap_days | dead | 2026-10-31 | 2026-10-31T05:11:17 | NULL → 239字 | 2 |
| fpit_cash_ratio | dead | 2026-10-31 | 2026-10-31T05:11:17 | NULL → 230字 | 2 |
| fpit_fin_exp_ratio | dead | 2026-10-31 | 2026-10-31T05:11:17 | NULL → 246字 | 2 |
| fpit_icf_ratio | dead | 2026-10-31 | 2026-10-31T05:11:17 | NULL → 229字 | 2 |
| fpit_intang_ratio | dead | 2026-10-31 | 2026-10-31T05:11:17 | NULL → 235字 | 2 |
| fpit_inv_income_dep | dead | 2026-10-31 | 2026-10-31T05:11:17 | NULL → 235字 | 2 |
| fpit_ncf_ratio | dead | 2026-10-31 | 2026-10-31T05:11:17 | NULL → 238字 | 2 |
| fpit_nonop_dep | dead | 2026-10-31 | 2026-10-31T05:11:17 | NULL → 243字 | 2 |
| fpit_sale_exp_ratio | dead | 2026-10-31 | 2026-10-31T05:11:17 | NULL → 215字 | 2 |
| fpit_sq_np_yoy | dead | 2026-10-31 | 2026-10-31T05:11:17 | NULL → 244字 | 2 |
| fpit_sq_rev_yoy | dead | 2026-10-31 | 2026-10-31T05:11:17 | NULL → 263字 | 2 |
| fpit_sue | dead | 2026-10-31 | 2026-10-31T05:11:17 | NULL → 247字 | 2 |
| fpit_wc_ratio | dead | 2026-10-31 | 2026-10-31T05:11:17 | NULL → 229字 | 2 |
| holder_change | dead | 2026-09-16 | 2026-09-26T22:47:33 | 内容不变(74字) | 1 |
| moneyflow_surge | dead | 2026-09-10 | 2026-09-26T22:47:33 | 内容不变(67字) | 1 |
| net_margin | dead | 2026-09-10 | 2026-09-26T22:47:33 | 内容不变(36字) | 1 |
| pb | dead | 2026-09-10 | 2026-09-26T22:47:33 | 内容不变(105字) | 1 |
| pcf_ncf | dead | 2026-09-10 | 2026-10-01 16:38:59 | 内容不变(261字) | 2 |
| pe_ttm | dead | 2026-09-10 | 2026-09-26T22:47:33 | 内容不变(56字) | 1 |
| profit_growth | dead | 2026-09-10 | 2026-09-26T22:47:33 | 内容不变(41字) | 1 |
| ps_ttm | dead | 2026-09-10 | 2026-10-01 16:38:59 | 内容不变(261字) | 2 |
| rating_upgrade | dead | 2026-09-10 | 2026-09-26T22:47:33 | 93字 → 411字 | 1 |
| rel_ret | dead | 2026-09-10 | 2026-09-26T22:47:33 | 25字 → 104字 | 1 |
| ret | dead | 2026-09-10 | 2026-09-26T22:47:33 | 27字 → 129字 | 1 |
| ret_vol | dead | 2026-09-10 | 2026-09-26T22:47:33 | 27字 → 99字 | 1 |
| revenue_growth | dead | 2026-09-10 | 2026-09-26T22:47:33 | 内容不变(115字) | 1 |
| roa | dead | 2026-09-10 | 2026-09-26T22:47:33 | 内容不变(36字) | 1 |
| roe | dead | 2026-09-10 | 2026-09-26T22:47:33 | 内容不变(53字) | 1 |
| sector_ret | dead | 2026-09-16 | 2026-09-26T22:47:33 | 内容不变(125字) | 1 |
| sp_ttm | dead | 2026-09-26 | 2026-10-09T12:40:43 | 内容不变(182字) | 1 |
| turnover_avg | dead | 2026-09-10 | 2026-09-26T22:47:33 | 25字 → 97字 | 1 |
| turnover_zscore | dead | 2026-09-10 | 2026-09-26T22:47:33 | 34字 → 134字 | 1 |
| vol_ratio | dead | 2026-09-10 | 2026-09-26T22:47:33 | 50字 → 125字 | 1 |

> 旧值全文没有贴在这里（40 条、最长 261 字）。**回滚不依赖本表的文本**：下面的回滚流程自己现拍快照。

### ⑪.4 回滚方案（三步，可真空跑）

**第 1 步 · 跑前拍快照**（Python311，读生产库，**不写**）：

```python
import sys, sqlite3, json
sys.path.insert(0, r'C:/Users/<USER>\finagent')
from src.agent import factor_registry as fr
DB = r'<EXCLUDED_DATA_ROOT>\database\market_data.db'
con = sqlite3.connect(DB)
states = dict(con.execute("SELECT factor,state FROM factor_registry").fetchall())
fs = [f for f in fr.DEAD_EVIDENCE if states.get(f) == 'dead']          # 现算，不硬编码 40
snap = {f: list(con.execute("SELECT note,updated_at FROM factor_registry WHERE factor=?", (f,)).fetchone())
        for f in fs}
snap['__max_intervention_id__'] = con.execute("SELECT COALESCE(MAX(id),0) FROM factor_interventions").fetchone()[0]
json.dump(snap, open(r'C:/Users/<USER>\finagent\logs\tmp\annotate_snapshot_20261031.json', 'w', encoding='utf-8'),
          ensure_ascii=False)
print('snapshot_rows', len(fs), 'max_iid', snap['__max_intervention_id__'])
```

**第 2 步 · 实跑**（⚠ 本 lane 没跑，留给有授权的人）：

```bat
C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe -X utf8 -m src.agent.factor_registry annotate
```

**第 3 步 · 回滚**（把第 1 步的快照原样写回，并按 id 水位切掉新干预）：

```python
import sqlite3, json
DB = r'<EXCLUDED_DATA_ROOT>\database\market_data.db'
snap = json.load(open(r'C:/Users/<USER>\finagent\logs\tmp\annotate_snapshot_20261031.json', encoding='utf-8'))
mx = snap.pop('__max_intervention_id__')
con = sqlite3.connect(DB)
for f, (note, up) in snap.items():
    con.execute("UPDATE factor_registry SET note=?, updated_at=? WHERE factor=?", (note, up, f))
con.execute("DELETE FROM factor_interventions WHERE id > ?", (mx,))
con.commit()
bad = 0
for f, (note, up) in snap.items():
    n, u = con.execute("SELECT note,updated_at FROM factor_registry WHERE factor=?", (f,)).fetchone()
    bad += (n != note or u != up)
print('rollback_mismatch', bad, 'deleted_interventions', con.execute(
      "SELECT COUNT(*) FROM factor_interventions WHERE id > ?", (mx,)).fetchone()[0])
# 期望输出：rollback_mismatch 0 deleted_interventions 0
```

**回滚的边界**：这会把 `note`/`updated_at` 恢复成快照那一刻的样子。**若在实跑与回滚之间还有别的写者改了这些行，回滚会连带覆盖它的改动** —— 所以回滚必须在「确认没有别的写者」的窗口内做。

### ⑪.5 本节怎么算我错

- **① 我把「代码路径」当成了「运行时行为」。** 我读的是盘上的 `factor_registry.py`；若 `python -m src.agent.factor_registry` 解析到的是**另一个同名模块**（`sys.path` 顺序 / 已安装副本 / `__pycache__` 旧字节码），我的 40 行推导就作用在错的对象上。**能让我错的输入**：`python -c "import src.agent.factor_registry as m; print(m.__file__)"` 打出非仓内路径。本次**未跑**这句。
- **② 我的 `DEAD_EVIDENCE` 是 import 出来的，不是解析源码。** import 会执行模块顶层（`logger = get_logger(...)`、`from src.agent.factor_backtester import DB`）。若顶层有副作用改过字典（本次没有），或 `git` 工作树与磁盘不一致，我读到的是**运行中的**那份而不是**文件里的**那份。
- **③ 我说「0 行 INSERT」只在当前这一刻成立。** 只要在实跑前有新的 dead 因子被 `record_verdict` 写成「有状态迁移但无干预行」，`has` 判据就会放行 —— 我的 40/0 是**快照**，不是不变量。

---

## §⑫ 记忆孤儿两栏清单

### ⑫.0 口径与计数（本次现算，未引用旧数）

- 记忆目录：`C:/Users/<USER>/.claude/projects/C--Users-<USER>/memory/`
- **「孤儿」判据**：顶层 `*.md`（排除 `MEMORY.md` / `MEMORY-FULL-INDEX.md` / `MEMORY-INDEX-B.md`）中，**文件名（含 `.md`）既不出现在 `MEMORY.md`、也不出现在 `MEMORY-FULL-INDEX.md`** 的那些。
  - ⚠ 用「文件名整体子串」而**不是** markdown 链接目标 —— 因为 `MEMORY-FULL-INDEX.md` 是**纯名单**（反引号包文件名，不是 `x <!-- link target not shipped -->`），它自己的页头逐字写「本文件是它们的唯一索引」。若按严格链接目标算，FULL-INDEX 的链接目标数 = **0**，会把 450 个文件都误判成孤儿 `[实测]`。
- 计数 `[实测]`（Python311 rc=0）：

| 量 | 数 |
|---|---|
| 顶层事实 `.md` 文件 | **668** |
| 不在 `MEMORY.md`（子串） | 450 |
| **不在两者中任一**（= 孤儿） | **20** |
| 20 个里在 `MEMORY-INDEX-B.md` 中已出现 | **19** |
| 20 个里三份索引**都没有** | **1** |
| `MEMORY-FULL-INDEX.md` 自身页头声明的总数 / 生成时刻 | 604 / 文件 mtime `2026-10-26T22:17:51` `[实测]` |

⇒ 主因是 **`MEMORY-FULL-INDEX.md` 自 2026-10-26 22:17 之后没再生成**（604 → 668），不是「内容丢了」。19/20 已在 B 层索引里，只是没进 A 层与全量索引。

### ⑫.1 A 栏 —— 可删（1 个）

| 文件 | 一句话理由 |
|---|---|
| `work-style-same-shape-two-calibers-both-correct.md` | 与 `work-style-twin-table-needs-its-own-caliber.md` 是**同一课**（同一个 `mc4-surpass-teacher-caliber` 实例、同一组 216/212 与 +22/−18），后者 1566→2206 字节、是**严格超集**（多出「一张表里一格混了口径」的变体与三值闸规则）⇒ 删这条不丢信息。 |

⚠ 判断依据是**读全文比对**，不是按名字猜：两条字节数 1566 / 2206，`difflib` 比 0.275，A 的每条 `How to apply` 都能在 B 里找到对应项。`[实测]`

⚠ **删它要连坐**：这一条**在 `MEMORY-INDEX-B.md` 里有条目**（本次实测 `inB=B`）⇒ 删文件必须同步删 B 索引那一行，否则留下指向空文件的断链。本 lane ⛔ 不删任何文件。

### ⑫.2 B 栏 —— 需补链接（19 个）

> 共同理由：**内容仍有效**，只是 `MEMORY-FULL-INDEX.md` 生成于 2026-10-26，之后新增的文件没被收录；19 个中有 18 个已在 `MEMORY-INDEX-B.md`。补法 = 重跑 `scripts/gen_memory_index.py`，或手工在 `MEMORY.md` 加一行指针。

| 文件 | 一句话理由（读开头后写的） |
|---|---|
| `deepseek-flash-reasoning-tokens-eat-max-tokens.md` | reasoning_tokens 吃掉 `max_tokens` ⇒ 空串被误判成「模型答错」，是 2026-10-27 老师基线的实伤，仍会再犯。 |
| `finagent-mc4-conflict-subset-is-37-20261029.md` | 「84 题契约缺口」必须拆 37+47 的实测分层，直接支撑当前评测口径。 |
| `finagent-predicate-d1d4-killed-by-blind-20261029.md` | D1–D4 词表经 41 块盲标的四值一致性（≈0 但四类失败不同），是判据有效性的活证据。 |
| `finagent-ratfmt-v3-consumed-never-20261030.md` | `ratfmt_v3 = 216/240` 早已命中最高档却 0 消费，是「产物在但没人读」的实例。 |
| `finagent-structural-aid-is-one-sided-20261027.md` | K 集 162 道失败按工具自身 required/default 重判，改写了「+38/+9」结论，必须可查。 |
| `finagent-v5-axis-attribution-20261026.md` | v2/v3/v5 语料四轴归属，防止把 v3 成绩记到 v5 头上；**三份索引都没它**。 |
| `work-style-constant-needs-its-own-label-line.md` | 从生产者 import 的是「值」不是「语义」，语义只在定义行注释里（80% vs 90% 功效实伤）。 |
| `work-style-correction-must-land-in-next-message.md` | 认下的错会在几分钟后原样发给下一个人；是跨轮行为约束。 |
| `work-style-count-gate-vs-test-gate.md` | 「≥50%」是绝对计数闸还是假设检验闸，决定功效不足该怎么读。 |
| `work-style-decide-vs-act-must-see-the-same-object.md` | 守卫在行动时重新查目标 ⇒ 作用在另一个对象上；watchdog 实伤。 |
| `work-style-diff-then-classify.md` | `A != B` 要先量长度差/首个分歧点/前缀关系，否则把截断误判成异文。 |
| `work-style-empty-group-is-not-a-tie.md` | 空组被算成 d=0 即平局，簇数和平数各 +1 而表面正常。 |
| `work-style-equivalence-is-measured-not-diffed.md` | 判「同一判据」必须在同一输入集上各跑一遍，不能读 diff。 |
| `work-style-explanation-field-is-not-the-verdict-field.md` | `ok` 是多数票、`why` 是最后一票 ⇒ 按 `why` 归因量错了票。 |
| `work-style-harness-bg-reap-use-detached.md` | harness 会收割后台 shell；长跑须 DETACHED_PROCESS，且不许自己重启被收任务。 |
| `work-style-plausible-mechanism-must-be-quantified.md` | 有解释力的机制必须先量贡献（0/24→0/24 即作废），否则会被反复当「部分原因」。 |
| `work-style-sign-convention-is-per-column.md` | 同一张表各列符号约定可不同，判前读那一列自己的定义句。 |
| `work-style-threshold-needs-its-comparison-basis.md` | 只写阈值不写比较基准 ⇒「触发/不触发」都合规，两个方向都不能断言。 |
| `work-style-twin-table-needs-its-own-caliber.md` | 同形双表异口径，拿另一张的合计当 `required` 会把对的表判 RED；也是 A 栏那条的保留版。 |

### ⑫.3 本节怎么算我错

- **① 我用「文件名子串」当「已链接」。** 一个文件可能在 `MEMORY.md` 的**说明文字**里被顺带提了一句（例如「见 xxx.md」），我就判它「非孤儿」，但它并没有可点击的索引行。**能让我错的输入**：某个孤儿名恰好作为另一个条目的脚注出现 —— 本次用「含 `.md` 的全名」降低了这种概率，但没有逐个去重。
- **② 我把索引的「陈旧」当成了「遗漏」。** `MEMORY-FULL-INDEX.md` 页头自己写着「由 `scripts/gen_memory_index.py` 生成，不要手改」。若该脚本按设计只收录「生成时存在」的文件，那么这 20 个不是「漏」，而是「下一次生成的输入」—— **处置动作应是重跑生成器，而不是手工补 20 行**。这一条会改变整个清单的执行方式，我把它标在这里而不是埋在结论里。
- **③ A 栏的「可删」只基于文本覆盖，没查引用。** 我确认了 B 覆盖 A 的内容，但**没有查别的记忆/文档是否用 `[[work-style-same-shape-two-calibers-both-correct]]` 反向链接它**。若有反向链接，删掉会留下断链。**未核**。
- **④ 668 这个分母依赖「顶层、非递归」。** 目录下有 `archive/` 子目录，我按 `MEMORY-FULL-INDEX.md` 的同一口径（非递归 `glob`）排除了它；若口径应含子目录，总数与孤儿数都会变。

---

## 附：本次所有命令的 rc

| 节 | 命令 | 解释器 | rc |
|---|---|---|---|
| ⑩ | 只读查 `factor_hypotheses id=28` + `json.loads(metrics)` | Python311 | **0** |
| ⑩ | `git show 223d823e:scripts/run_researched_factors.py` / `:src/agent/factor_backtester.py` | git | **0**（git 自身） |
| ⑪ | import `factor_registry` + 只读连库推导 40/22/13/0 | Python311 | **0** |
| ⑫ | 记忆目录 glob + 两份索引子串比对 | Python311 | **0** |
| ⑪ | `python -m src.agent.factor_registry annotate` | Python311 | **未跑**（任务禁止） |

**标了 `[未核]` 的位置共 3 处**：⑩ 表「B 运行时是否加载 `223d823e` 那份文件」（常量本身已逐字核）、⑫ 的「A 栏反向链接」、⑩.5① 的「环境变量 / sitecustomize 是否改过 horizon」。
（另有 2 处写成「未跑」而非 `[未核]`：`annotate` 实跑、`run_researched_factors --only` 复跑。）

---

# §⑬ 执行记录（2026-10-31 14:49–14:53 · 用户逐字点名「⑩⑪⑫」）

> 用户逐字：`⑪ annotate 写生产库（40 行 / 1 张表）；⑫ 重跑 scripts/gen_memory_index.py ⑩ 改 docs/evidence-20260920-…md §五① 那个 h 标签（h=20→h=5，数值一个不动）`
> 三者**全部执行完毕**。下表每一行都是 `rc` 一手读数，解释器一律 **Python 3.11.9**。

## ⑬.1 ⑫ 记忆索引重跑 —— ✅ 完成

| 步 | 命令 / 结果 |
|---|---|
| 备份 | `cp MEMORY.md .bak-20261031-1455-MEMORY.md`（23,978 B）· `cp MEMORY-FULL-INDEX.md .bak-20261031-1455-MEMORY-FULL-INDEX.md`（140,885 B）⇒ ⚠ 文件名含 `.bak-`，被生成器 `:79` 的排除规则挡在统计之外 |
| 跑 | `python311 -X utf8 scripts/gen_memory_index.py` ⇒ **rc=0** · `记忆文件 668 个 / MEMORY.md 点名 470 / 未点名 198` |
| 写 | `MEMORY-FULL-INDEX.md` 全量重写（页头 `记忆文件总数：668` · `点名 470` · `未被点名 198`）· `MEMORY.md` 的 MARKER 两行刷新为 `198 / 668` |
| **双向核** | `diff` 备份 vs 新版 = **7 行**，全部是 MARKER 两行由 `:91-92` 移到文件末尾并改数（`197/604 → 198/668`）；**其余正文 0 行变化** `[实测]` |
| **孤儿计数（双向）** | 重算：顶层事实 `.md` **668** · 不在 `MEMORY.md` 且不在 `MEMORY-FULL-INDEX.md` 的 = **0**（跑前 20）· 三份索引都没有的 = **0**（跑前 1） `[实测 rc=0]` |
| ⛔ 没做的 | ⑫.1 的 **A 栏 1 个文件没删**（`work-style-same-shape-two-calibers-both-correct.md`）—— 用户点名的是「重跑生成器」，⛔ 不是「删文件」；删它还要同步删 `MEMORY-INDEX-B.md` 那一行，**仍需单独点名** |

## ⑬.2 ⑩ h 标签订正 —— ✅ 完成（数值一个没动）

- 文件：`docs/evidence-20260920-researched-factors-current.md`（**git 跟踪中**）。
- **改了几处 = §⑪ 的同一问法**：`grep -inE "h\s*[=＝]\s*20|h20|horizon\s*[=＝]?\s*20"` 枚举出**恰好 3 处**，**3 处全改**（准则 17：只改一处 = 留下看不见的污染）：
  - `:94` §五① 标题 `（h=20）` → `（h=5）`
  - `:100` 与 B1 对比句 `本表是 h=20` → `本表是 h=5`
  - `:116` §六 第一条 `h=20 单因子等权 top-decile` → `h=5 …`
- 另加 `:122-131` 一条 **订正记录**（写明改法 + 一手链条 + 反证 + 「仍是代码推定、不是直读」的边界）。
- **复核**：`grep -cE "h\s*[=＝]\s*20"` 现为 **1**，唯一命中就是订正记录自己引用的旧标签；`git diff --numstat` = `14 3`（3 行标签 + 11 行订正记录，无其他改动）。

## ⑬.3 ⑪ `annotate` 写生产库 —— ✅ 完成，**九项全绿，与跑前推导逐项相等**

**① 只读预检**（`logs/tmp/_annotate_preflight_20261031.py`，rc=0）—— 先把 §⑪.5① 的 `[未核]` 关掉：

- `MODULE_FILE = C:/Users/<USER>\finagent\src\agent\factor_registry.py` ⇒ **解析到仓内那份**，不是安装副本；
- `DB = <EXCLUDED_DATA_ROOT>\database\market_data.db`；
- `factor_registry` **63** 行 · `DEAD_EVIDENCE` **45** 键 · 会 UPDATE **40** · 跳过 **5**（全 `state='filter'`）· 不在表内 **0**；
- note 内容会变 **22**（其中 NULL→全文 **13**）· 内容不变 **18**；
- **会 INSERT 干预 = 0** · `factor_interventions` **72 行 / max_id 72**。

**② 快照**（`logs/tmp/_annotate_snapshot_20261031.py`，rc=0）：40 行 `(note, updated_at)` + `__max_intervention_id__=72` ⇒ `logs/tmp/annotate_snapshot_20261031.json`（5,774 B）。⚠ 行数**现算**（`states.get(f)=='dead'`），⛔ 不硬编码 40。

**③ 实跑**：`python311 -X utf8 -m src.agent.factor_registry annotate` ⇒ **rc=0 · `annotated=40`**。

**④ 跑后核验**（`logs/tmp/_annotate_verify_20261031.py`，rc=0 · `VERDICT_ALL_GREEN: True`）—— 每条都双向：

| # | 断言 | 实测 |
|---|---|---|
| 1 | `factor_registry` 行数不变 | **63**（跑前 63） |
| 2 | note 内容变化数 | **22** == 预检 22 |
| 3 | note 内容不变数 | **18** == 预检 18 |
| 4 | 40 行 note ≠ `DEAD_EVIDENCE` 的 | **0** |
| 5 | 40 行 `updated_at` 不是今天的 | **0** |
| 6 | 仍为 NULL 的 note | **0**（13 个 `fpit_*` 全部填上） |
| 7 | **反向**：其余 23 行里有 `updated_at` 是今天的 | **0** ⇒ 更新面确实只落在 40 行 |
| 8 | `factor_interventions` | **72 行 / max_id 72**（与跑前一致） |
| 9 | 新增干预（id > 72） | **0** |

**⑤ 半闭口径（准则：缺口可以只闭一半，但要说出哪一半没闭）**

- **闭了**：13/13 个 `fpit_*` 的 `note=NULL` **全部填上**；40 个 dead 行的 note 现在**逐字等于** `DEAD_EVIDENCE`。
- **没闭**：`DEAD_EVIDENCE` 的 45 条里仍有 **2 条** note ≠ 证据全文 —— `gap` 与 `debt_to_asset`，两者 `state='filter'`，`annotate_dead()` 的 `if row[0] != DEAD: continue`（`:456`）**按设计跳过**。⚠ ⛔ **不是漏跑**；也不该用死因文案去覆盖一条 `filter` 行的 note。
- ⇒ `negverdict-fn-audit` 的 **FN-5「24/45 条 note 与代码不一致」现值 = 2/45**（不是 0，也不是「已解决」）。

**⑥ 回滚**：快照在盘上，`§⑪.4` 第 3 步可直接跑。⛔ 本轮**未回滚**（无异常）。

**⑦ 本轮没做的**：⛔ 未 commit · ⛔ 未跑 `run_researched_factors --only amihud_illiq` · ⛔ 未改任何冻结语料 / 训练器 · ⛔ 未动 `factor_interventions`。
