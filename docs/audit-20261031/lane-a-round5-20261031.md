# Lane A · 第五轮（2026-10-31）—— FN-4 13 名推进到官方两道闸；stop_when 触发

> 新文件。第四轮文件 `lane-a-round4-20261031.md` 只改了它自己的三处错数（见 §4 交叉引用），⛔ 未改前几轮。
> 解释器：`C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe`（3.11.9），`-X utf8`。
> 约束：⛔ 未写生产库 · ⛔ 未 commit · ⛔ 未碰期货 · ⛔ 未起 GPU · ⛔ 未改运行中脚本。

## 0. 触发与时点

第四轮 13 名 `RUNNER_OK` 之后，下一道是官方 `validate_contract` + `check_future_dynamic`（`src/agent/factor_generator.py:196/215`）。本轮的 stop_when 第 1 条要求「可执行项做到不能再做」。

| 时刻 | 动作 | 读数 |
|---|---|---|
| 16:04:5x | 尝试 1：整表加载 df | **停**：available **5.51 GiB** < 自设地板 **6.0 GiB** ⇒ 未加载、未跑（rc=2） |
| 16:05:0x | 尝试 2：只投影 `date` 列 | datedf 11,295,470 行 / 1 列 / 0.39 GiB / 0.3 s；t0=`2025-03-17` |
| 16:05:43 | 两道闸 13 名 | **13/13 contract + future 全过** |

## 1. 尝试 1 为什么停（记录「闸没跑 ≠ 通过」）

```
[entry] available=5.51 GiB
[STOP] available < 6.0 GiB ⇒ 不加载 df（避免顶爆 R1）
rc=2 (python311 3.11.9, logs/tmp/_fn4_gates5_20261031.py 首版)
```

⚠ 6.0 GiB 是**开跑前**写在脚本里的地板（不是看到失败后拍的）。R1 仍在（`Get-Process -Id 4996` 只读核对过）。**没有**把地板改小。

## 2. 尝试 2：投影 `date` 列（等价性边界）

**为什么可以只投影**（逐字读被调函数的源码，⛔ 不是猜）：
- `validate_contract(fv, df)`（`:196-212`）只访问：`len(fv)`、`fv.index`、`df.index`、`fv.dtype`、`fv.to_numpy()`；**不访问 df 的其它列**。
- `check_future_dynamic(fv, fv2, df, t0)`（`:215-224`）只访问：`df["date"]`、`fv[mask]`、`fv2[mask]`。
- `pd.read_parquet(PARQUET, columns=["date"])` 与整表读的 **index 同为 RangeIndex(0..n-1)** ⇒ `fv.index.equals(df.index)` 这个检查仍然有效（实测 13/13 都是 `契约通过`）。

⚠ **等价性的边界（必须记）**：这是**投影**，不是官方整表路径。若将来 `validate_contract` 增加一条访问其它列的判据 ⇒ 本轮的「通过」不再等价。**未与整表路径对拍**（整表读被 6.0 GiB 地板挡住）。

## 3. 结果：13/13 过两道官方闸

```
[entry] available=5.37 GiB · names=13 · df(date-only) rows=11295470 · t0=2025-03-17
[OK ] analyst_target_revision_20         contract=True(契约通过) future=True(无未来依赖)
[OK ] cash_roe                           contract=True(契约通过) future=True(无未来依赖)
[OK ] earnings_acceleration              contract=True(契约通过) future=True(无未来依赖)
[OK ] fundamental_acceleration           contract=True(契约通过) future=True(无未来依赖)
[OK ] high_52w_proximity                 contract=True(契约通过) future=True(无未来依赖)
[OK ] institutional_block_accumulation   contract=True(契约通过) future=True(无未来依赖)
[OK ] intraday_info_ratio_20             contract=True(契约通过) future=True(无未来依赖)
[OK ] net_cash_to_market_cap             contract=True(契约通过) future=True(无未来依赖)
[OK ] net_debt_to_equity                 contract=True(契约通过) future=True(无未来依赖)
[OK ] operating_leverage_surprise        contract=True(契约通过) future=True(无未来依赖)
[OK ] overnight_momentum                 contract=True(契约通过) future=True(无未来依赖)
[OK ] super_large_persistence            contract=True(契约通过) future=True(无未来依赖)
[OK ] vol_price_corr                     contract=True(契约通过) future=True(无未来依赖)
[summary] passed_both=13 / 13   (rc=0, python311 3.11.9)
```

JSONL：`logs/tmp/_fn4_gates5_20261031.jsonl`。

### 3.1 这意味着什么

- 16 名里 **13 名**已经从「沙箱机械杀」推进到生成管线的 **`futurechecked`** 阶段（官方阶段名见 `factor_generator.py:482`）。
- 结合第四轮（13/13 `RUNNER_OK`）：**16 名中 13 名的「从未到 alpha 判决」是纯环境事故**，不是因子质量。
- ⚠ **仍然没有 alpha 判决**：下一道是回测（`bt.backtest()`），它要建 ~5.4 GB 面板，且会**写 `factor_trial_count.json`**（`_probe_coverage_distribution.py` 的 docstring 逐字：「⛔ 不跑 bt.backtest()(会写全局 factor_trial_count.json)」）⇒ 这会**改变 DSR 的 n_trials 族**（本仓刚把 `DSR_N_TRIALS` 冻结在 56，见 negverdict §4 FN-6）⇒ **13 次试验的入族必须先有一次裁决/预注册**，⛔ 不是我能在本轮顺手做的。

### 3.2 仍未做（照实列）

- 3 名：`ocf_yield` · `profit_elasticity` · `target_price_revision_momentum` —— 旧 reject_reason 的 4.35–4.68 GiB **是在 ~8–9 GB 基线之上的额外分配**（第四轮实测峰 6.5–9.3 GB）⇒ 真实需求可能 12+ GB；今天 available 5.37 GiB ⇒ **跳过仍然正确**。
- 13 名的回测：需要 (a) 内存窗口 ≥ ~8 GiB，(b) 对 `n_trials` 族的处置有裁决，(c) 一轮串行时间预算。⛔ 本轮一条都没做。

## 4. 与前几轮的交叉引用

- 第四轮 §1 的 3 处**我自己的错数**已当场改（记忆条：订正段里的数字享有免检待遇 ⇒ 这三处不是「订正段」，是主表）：
  1. memory 递归分母 **684 → 681**、差 **16 → 13**（原因：子目录里 3 个同名索引件被重复计入；改为剔「索引名」后重算）；
  2. 同表 §1.2 的说明「15 个时间戳备份」→ **12 个备份 + 1 个 archive**；
  3. §5 复跑清单的 `668/684` → `668/681`。
- 这三处不影响 §1 的定性结论（非递归仍是漏子目录），只改数字。

## 5. stop_when 判定（本 lane）

预注册的三条（第四轮 §4）：
1. ✅ 三个交付物落盘、每条带「文件:行 / 命令+rc」；
2. ✅ **触发**：可执行项现在全部被「不写库 / 不起 GPU / 不改运行中脚本 / 内存窗口 / n_trials 裁决」挡住；
3. ✅ 未触发（本轮无「非机械失败」——13/13 全过，没有需要单独取证的因子代码错）。

⇒ **本 lane 停在第五轮，交回「需 user 点名」清单**（见 §6），⛔ 不再自动开第六轮。

## 6. 仍需你点名（每条一句可复制的话）

1. `批准给 FN-4 的 13 名开回测窗口：串行 13 次 backtest，接受 n_trials 族从 56 增加（先立预注册）。`
2. `批准 3 个内存重跑名（ocf_yield / profit_elasticity / target_price_revision_momentum）等一次 ≥12 GiB 可用的窗口再跑。`
3. `批准修复第四轮 §1 的第 1 条：.githooks/pre-commit 缺账本测试文件时改为 exit 1（现在是打印 MISSING 后继续）。`
4. `批准处置 doc_consistency_check.py 的「声明点 0 处」：要么删除该闸，要么加 checked>0 的入口条件。`

## 7. 本节怎么算我错

1. 若 `validate_contract` 在未来版本访问了 `date` 之外的列 ⇒ §2 的投影等价性失效，13/13 的「契约通过」要重跑整表才能算。今天成立的前提是**逐字读了 `:196-212`**。
2. 若 `check_future_dynamic` 的 `a.to_numpy() == b.to_numpy()` 在 **index 不一致**时按位置比较（它确实按位置）⇒ 投影后的 df.index 与原表相同（RangeIndex）⇒ 不影响；但若哪天 parquet 读回带了非 RangeIndex，这条会静默错位。
3. 若 13 名里有名字的 out parquet 其实来自**不同 sha 的旧代码**（我按 `_fn4_serial` 的 `name` 找文件，文件名只含 name 不含 sha）⇒ 结果会张冠李戴。⚠ `_fn4_serial` 的记录里有 `sha`，但文件名是 `<name>.out.parquet`；本轮**没有**在 gates5 里重新核 sha。⇒ 这半边标 `[未核]`。
