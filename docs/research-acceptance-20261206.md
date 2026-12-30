# 研究翼端到端验收（R9）— 2026-12-06

任务：在真实市场库上端到端验收研究翼（R1–R8）。本轮**不注册计划任务、不调用真实
LLM、不改生产控制库**；研究根使用临时目录，`logs/research` 全程不存在（未被污染）。

- 解释器：`C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe`（3.11.9），
  所有命令带 `-X utf8`。
- 真实库：`<EXCLUDED_DATA_ROOT>\database\market_data.db`（窗口内 601 个交易日，
  `universe="main"`，2022-01-01..2024-06-28）。
- 临时研究根（`--keep` 保留）：
  `C:/Users/<USER>\AppData\Local\Temp\finagent-research-acceptance-j4fn15e1`
- 原始 JSON：`.superpowers/sdd/ethereal-petting-cat/task-R9-acceptance.json`
- 可重复脚本（本轮提交）：`scripts/research_acceptance.py`
  ```
  python -X utf8 scripts/research_acceptance.py --keep \
      --json-out .superpowers/sdd/ethereal-petting-cat/task-R9-acceptance.json
  ```
  脚本一次跑完 B/C/D，总墙钟 **155.7 s**（4 次回测 + 2 次审计 + 负控 + 封存演练 + 守卫演练）。

**结论一览**

| 项 | 结论 | 关键读数 |
|---|---|---|
| A 全量测试 | PASS | `468 passed in 86.78s` |
| B 真实库端到端 | PASS（管线）；判决本身为 INVALID/FAIL（真实结果） | 见 B。literal 配置 2 折 < 3 ⇒ INVALID；extension 配置 rc 1 / FAIL；审计 rc 0 / diff 0 |
| C 封存演练 | PASS | already_consumed / outstanding / missing_lease 三态全部命中 |
| D 内存与锁 | PASS（78/79/80 + 超限 75）；brief 原文的 D1 预期不成立（300 MiB < 500 MB 上限，实测 rc 0） | 见 D |
| E 组织零影响 | PASS | `101 passed in 29.84s`；关闭 `--research-advisory` 时产物无 `research_digest` |

---

## A. 全量测试

```
C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 -m pytest -q \
  tests/test_research_*.py tests/test_run_research_*.py tests/test_run_code_*.py \
  tests/test_run_strategy_backtest.py tests/test_run_budgeted.py
```

```
468 passed in 86.78s (0:01:26)
```

结论：**PASS**（预期 ≥ 450）。

## B. 真实库端到端

窗口 2022-01-01..2024-06-28、`universe="main"`。封存锁日期由 `protocol.register`
按库计算并冻结为 **2024-09-25**（升序 `DISTINCT date` 的 `int(len*0.8)` 位；窗口
end=2024-06-28 在锁之前，属训练段，**不需要租约**）。

### B-0 折数口径（先说清楚，否则会把 INVALID 读成故障）

brief 的 `folds = train 250 / test 125 / step 125` 在 601 个交易日上只有 **2 折**
（第 3 折 test 需要 `[521,646)`，超出 601）。默认 `thresholds.min_test_folds=3`
⇒ literal 配置的 verdict 是 **INVALID（insufficient_folds）**，rc 3。

为了同时验收判分主路径，脚本另跑一份 **extension** 协议：只把
`folds.min_test_folds` 与 `thresholds.min_test_folds` 覆盖成 **2**（`register` 允许的
数值覆盖），其余逐字不动。**literal 与 extension 都记录，不拿 extension 冒充 literal。**

### B-1 动量 spec（literal，默认阈值）

- spec：`terms=[{factor:"ret", params:{days:20}, weight:1, transform:"z"}]`，
  top_k=50、rebalance_days=5、benchmark="000300"、label_horizon=5。
- 协议 `15e99cd0b528`；`implemented_by.hash = dfc48d15fed0447c716dea987087a9a95a750ec5cde8d6d503a732c4bec822da`。
- 命令（脚本内部）：
  ```
  python -X utf8 -m src.utils.mem_guard --max-rss-mb 3000 --min-free-mb 0 -- \
    python -X utf8 scripts/run_strategy_backtest.py \
      --protocol 15e99cd0b528 --spec <research_dir>/inputs/spec1-momentum-literal.json \
      --db <EXCLUDED_DATA_ROOT>\database\market_data.db
  ```
- 真实输出：**rc 3**，verdict **INVALID**，`invalid_reason="insufficient_folds"`，
  `invalid_detail="2 < min_test_folds=3"`，`n_folds=2`，`test_days=250`，
  `n_trials=0`（INVALID 不烧 trial）。
- 台账：`0 -> 1` 行，experiment_id `d172d0a5f58bb1fd`；`verdict=INVALID`。
- `specs/<hash>.json`：存在，492 字节；读回后 `canonical_hash == spec_hash`（roundtrip 一致）。

结论：**INVALID 是真实的样本量结论**（不是脚本或数据故障）；台账与 spec 副本均正确落盘。

### B-2 动量 spec（extension：min_test_folds=2）

- 同一份 spec（`spec_hash` 不变），协议 `d5f932b199fb`，族 `acceptance`。
- 真实输出：**rc 1**，verdict **FAIL**，`n_folds=2`，`test_days=250`，`n_trials=1`。
- 关键指标（真实读数）：
  ```
  rank_ic            = -0.029656  (阈值 0.020, 未过)
  icir               = -2.5534    (阈值 0.30, 未过)
  q5_q1_net_annual   = -0.25935   (阈值 0.03, 未过)
  ls_sharpe_net      = -2.4105    (阈值 0.50, 未过)
  pbo                = 1.0        (阈值 <0.30, 未过; pbo_variant=cpcv_single_series)
  dsr                = 0.002793   (阈值 0.95, 未过)
  degradation        = null       (训练段 IC 均值 <= 0 ⇒ 不可算, 闸按未过处理)
  ci95_lower         = -0.072903  (未过)
  capacity           = 161,626,475 元 (过, 阈值 10,000,000)
  turnover_daily     = 0.344112   (过, 阈值 <=0.50)
  term_coverage:ret  = 0.998410   (过, 地板 0.20)
  mechanism(value)   = -0.033524  (rank_ic_next_day > 0 未过)
  ```
- 台账：`1 -> 2` 行，experiment_id `0935c92b9f948d9b`。

### B-3 动量+估值 spec（literal / extension）

- 第二个 spec：`ret(days=20, w=1)` + `pe_ttm(w=-0.5)`（低 PE 为正；权重和 0.5 非 0）。
  估值源在窗口内有覆盖：`pe_ttm` 在 `stock_daily_qfq` 内每日非空比例均值 **78.4%**，
  extension 实测逐项覆盖率 `term_coverage:pe_ttm = 0.766498`（地板 0.20）。
- literal：协议 `f7336cb598b5`，**rc 3 / INVALID**（同上 2 折），台账 `2 -> 3`，
  experiment_id `8637ac9cea7cd12f`；spec 副本 554 字节且 hash roundtrip 一致。
- extension（min_test_folds=2）：协议 `7fad3ce5b5dc`，**rc 1 / FAIL**，`n_trials=2`：
  ```
  rank_ic          = -0.028179
  icir             = -2.4092
  q5_q1_net_annual = -0.28670
  ls_sharpe_net    = -2.9643
  pbo              = 1.0
  dsr              = 5.1897e-05
  degradation      = null
  term_coverage    = {ret: 0.998410, pe_ttm: 0.766498}
  ```
  台账 `3 -> 4`，experiment_id `bcb5afe0002e7815`。

### B-4 独立审计（`run_research_audit`）

命令（脚本内部，对 B-2 / B-3 各一次）：
```
python -X utf8 -m src.utils.mem_guard --max-rss-mb 3000 --min-free-mb 0 -- \
  python -X utf8 scripts/run_research_audit.py \
    --protocol <id> --experiment <experiment_id> \
    --db <EXCLUDED_DATA_ROOT>\database\market_data.db --out <research_dir>/audit/<id>.json
```

两次审计的真实读数一致：

| 项 | 动量 extension | 动量+估值 extension |
|---|---|---|
| rc | **0** | **0** |
| ok | true | true |
| findings | 2 条，均 `low`（`universe_not_pit`、`benchmark_not_pit`） | 同左 |
| rerun.status | `ok` | `ok` |
| rerun.metrics_diff_count | **0** | **0** |
| worker_rc | 0 | 0 |
| leak_replay.status | `ok`，`stable=true` | `ok`，`stable=true` |
| leak_replay.n_cells / changed_cells | 819,250 / **0** | 819,250 / **0** |
| lease_note | 训练段不需要租约（end <= 2024-09-25） | 同左 |

结论：台账记录与**新进程复跑**逐字段一致（相对容差 1e-9），静态泄漏复跑在扰动
`t0=2023-01-12` 之后的数据时 `changed_cells=0`。审计通过。

### B-5 负控（预注册漂移 / hash 闸）

1. **literal 负控**：用已登记协议 `15e99cd0b528`，spec 的 `universe` 改成 `all`。
   真实输出 rc **2**：
   ```
   ERROR: 协议登记的 implemented_by.hash 与 spec 的 canonical_hash 不一致 ⇒ 拒绝跑
     protocol hash = dfc48d15...
     spec hash     = 6f0a...
   ```
2. **漂移闸负控**：另登记一个协议（`universe="main"`），但把
   `implemented_by.hash` 指向 `universe="all"` 的那份 spec，让 hash 闸放行。
   真实输出 **rc 2**，且命中独立的漂移分支：
   ```
   ERROR: spec 与协议登记的元数据不一致（预注册漂移）⇒ 拒绝跑：
     universe: spec='all' != protocol='main'
   ```

两条负控的台账行数均为 **4 -> 4（无新行）**。

结论：**PASS**。管线（注册 → 回测 → 台账 → spec 副本 → 独立审计）端到端走通；
判决 INVALID/FAIL 是真实的研究结论，不是基础设施故障。

## C. 封存演练（临时 DB + 临时协议）

临时库 `drill_market.db`：合成 `stock_daily_qfq` 730 天（2020-01-01 起），
锁日期 `2021-08-07`，封存段从 `2021-08-08` 起。租约表在
`<research_dir>/drill_holdout.db`。协议 A/B/C 分别登记在临时研究根。

| 步骤 | 真实结果 |
|---|---|
| 1. `issue_lease` -> `consume(run_id)` -> `require_allowed(end=2021-08-08)` | 放行（返回 None）；`finish` 后 status=`consumed`，`result_hash` 已写 |
| 2. 同协议第二次 `issue_lease` | `LeaseDenied(reason="already_consumed")` |
| 3. `consume` 后不 `finish`；**新进程** `issue_lease` | 新进程返回 `{"ok": false, "reason": "outstanding"}`；人工 `expire(by="human:acceptance-drill")` 后可再签发（true） |
| 4. `require_allowed` 无租约访问封存段 | `HoldoutDenied(reason="missing_lease")`；access 表 `denied` 已落库 |

审计事件（`research_holdout_access`）共 11 条：
`issued/opened/consumed`(A) + `denied`(A 二次签发) + `issued/opened/denied(outstanding)/expired/issued/expired`(B) +
`denied`(C 无租约)。

结论：**PASS**。状态机、跨进程行为、人工回收与拒绝审计全部符合契约。

## D. 内存 / 锁 / 环境演练

| 演练 | 命令要点 | 真实 rc | 结论 |
|---|---|---|---|
| D1 mem_guard 超上限（brief 原文） | `--max-rss-mb 500 -- python -c "x=bytearray(300*1024*1024); ..."` | **0**（未超上限） | brief 预期 rc 75 **不成立**：300 MiB = 314,572,800 B < 500 MiB = 524,288,000 B |
| D1' mem_guard 真超限 | 同上，分配改 `700 MiB` | **75**，stderr `MEMCAP_ABORT rss=711MB cap=500MB` | 机制成立 |
| D2 同进程持锁 + 第二实例 | `resource_lock(...)` 持锁，`research_guard(job, wait_s=0)` | **78** | PASS |
| D3 内存地板 | `research_guard(..., free_floor_mb=10**9)` | **79** | PASS |
| D4a 错误 Python 版本 | monkeypatch `sys.version_info=(3,14,0,...)` | **80**（`ResearchEnvError`） | PASS |
| D4b psutil 缺失 | monkeypatch `sys.modules["psutil"]=None` | **80** | PASS |
| D4c 真实默认解释器 | `pythoncore-3.14-64\python.exe -c "...assert_research_env()"` | **80**（3.14.6） | PASS |

D1 说明：brief 的原文命令算术上不可能触发 500 MB 上限（300 MiB 分配 + 解释器基线
仍低于上限），实测 rc 0。为证明上限机制本身有效，脚本另跑 700 MiB 变体，
`MEMCAP_ABORT rss=711MB cap=500MB`、rc 75。**两行都保留**，不把 700 MiB 变体
写成 brief 原文的结果。

结论：**PASS**（78/79/80 全部命中；75 由有效变体给出）。

## E. 组织零影响

```
C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 -m pytest -q \
  tests/test_org_daily_sidecar.py tests/test_quant_researcher.py
```

```
101 passed in 29.84s
```

`--research-advisory` 关闭时产物无 `research_digest`（复跑指定用例）：

```
pytest -q tests/test_org_daily_sidecar.py::test_research_advisory_flag_defaults_off \
          tests/test_org_daily_sidecar.py::test_research_advisory_off_ignores_an_existing_digest
2 passed in 1.57s
```

后者在 advisory 关闭时断言 `ResearchBrief` 同时缺 `research_digest` 与
`research_digest_note`，即关闭状态下的产物与 v1 形状一致。

结论：**PASS**。

---

## 未做的事 / 边界

- 未注册任何计划任务；未调用真实 LLM；未改生产控制库。
- B 的回测只读真实市场库；临时研究根为独立目录，`logs/research` 全程不存在。
- B 的 literal 配置没有持封存租约（窗口 end 在锁之前），也没有跑封存段；
  封存状态机由 C 的临时 DB 演练覆盖。
- 审计的 `--holdout` 未使用（同上原因）。

## 本轮发现（concerns）

1. **brief 的 folds 窗口产不出 3 折**：601 个交易日、train=250/step=125 只有 2 折，
   默认 `min_test_folds=3` 必然 INVALID。若希望验收覆盖「有判决」的主路径，
   要么把窗口拉长（会越过 2024-09-25 封存锁，需要租约），要么显式把
   `min_test_folds` 覆盖为 2。本轮两种都跑了，并把 extension 明确标注。
2. **D1 的原文预期与算术不符**：300 MiB 分配打不到 500 MB 上限（实测 rc 0）。
   建议 brief 改成 `--max-rss-mb 200`（300 MiB 会超）或把分配改成 `700 MiB`。
3. **判决本身**：2022-01-01..2024-06-28 主板 20 日动量在该窗口是**负向**的
   （rank_ic -0.0297，icir -2.55），extension 判 FAIL；PBO 读数是单序列 CPCV 变体
   的 1.0，`degradation=null`（训练段 IC 均值 <= 0），这些是真实读数，不应外推成
   「动量在所有窗口无效」。
4. **`n_trials` 口径**：INVALID 行落的是运行前族计数（spec1 为 0，spec2 为 1），
   PASS/WEAK/FAIL 行才 +1；审计按台账值复跑，`metrics_diff_count=0` 与此一致。
5. **审计的静态 findings 只有两条 low**（universe/benchmark 非 PIT）。这是当前
   设计内的已知限制，不是漏检；`leak_replay` 对 `ret`/`pe_ttm` 两类因子都做了
   扰动复跑（n_cells=819,250，changed=0）。
