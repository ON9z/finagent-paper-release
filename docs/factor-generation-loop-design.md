# 因子生成闭环（自建 RD-Agent 精神）— 设计文档

> 立项日期 2026-09-12。立项 B：情绪题材发动机 + RD-Agent 因子工厂的「因子生成」半部。
> 情绪题材发动机（立项 A）已单独落地（`short_term_sentiment.py` 情绪温度 0-100 + 观察层落库）。

## 1. 背景与目标

### 1.1 为什么立项

`factor_researcher`（LLM 研究员化）当前的死结：**LLM 只能引用 28 个预写原子因子**（`factor_library.FACTORS`），
或用它们做组合（`compute_composite`）。当这 28 个因子 27 死、A4 新颖性闸门拦掉「重排已死因子」后，
研究员**没有可生成的新东西** → 空转（[[finagent-factor-evolution-unidle]] 的根因 = 作用对象不存在）。

RD-Agent（微软）本体的价值就是补这个「生成」环节：LLM 提假设 → 写因子代码 → 回测 → IC 反馈 → 迭代。
但 RD-Agent 本体在我们环境**不可行**（官方仅支持 Linux + Docker 硬性必需跑隔离容器 + Python 3.10，
本机 Windows 11 Home + Python 3.11 + 无 Docker）。见 2026-09-12 spike。

**本立项 = 自建「因子生成闭环」的轻量版**：借用 RD-Agent 的「假设→写码→回测→反馈」循环骨架，
但回测/闸门用 FinAgent 自有 `factor_backtester` + PBO/permutation/Bonferroni/deadzone 全套（防过拟合），
沙箱用 subprocess+timeout（非 Docker），LLM 用已有 DeepSeek。零 Docker、零 HF、纯 Python 3.11。

### 1.2 定位

- **研究轨 record-only**，observe-first 人审半自动。生成的新因子**不自动接线**到信号槽/执行账本。
- 与 `factor_researcher` 是**互补**：researcher 在 28 积木内做组合/条件化，generator 在 28 积木外
  写新原子因子（新经济逻辑）。generator 产出候选 → 进 `factor_hypotheses` 注册表 → 走既有六关审判。
- 不追求 SOTA 全自动，先做「生成→回测→人审」最小闭环。

## 2. 核心闭环

```
① 假设      DeepSeek 读数据字典 + 近况(语义/情绪温度/已死结论) → 提 N 条「新经济逻辑」假设
② 写码      每条假设 → DeepSeek 写 compute(df) -> Series 的 Python 代码(可引用原始列, 非 28 积木)
③ 沙箱执行   subprocess + timeout + AST 黑名单 + 进程树杀 跑代码 → 得因子值序列 fv(与 df 同 index)
④ 未来检测   动态扰动测试 + 静态 AST 黑名单 拦 look-ahead(未来函数)
⑤ 回测+闸门  FactorBacktester.backtest_generated(fv, ...) → 全套闸门判决 verdict
⑥ 反馈       verdict + IC + 失败原因 回喂 DeepSeek → 下一轮修正(相位 2, 只喂 train 段)
⑦ 人审       survive 候选落盘 factor_hypotheses, --approve/--reject/--dead 人工裁决
```

## 3. 组件与数据流

新增/改动（全部研究轨，不碰执行账本）：

| 组件 | 类型 | 职责 |
|---|---|---|
| `src/agent/factor_generator.py` | 新 | 生成闭环编排：读数据字典→调 LLM 写码→沙箱跑→未来函数检测→调 backtest_generated→状态机/审计/落盘→反馈 |
| `src/agent/factor_backtester.py` | 改 | 加 `backtest_generated(fv, name, since, ...)` 方法（复用 `_backtest_series`+`_finalize`+`_verdict`） |
| `scripts/run_factor_generation.py` | 新 | CLI 入口（`--n 5 --rounds 3`），人审前的手动/半自动入口 |
| `factor_library.py` 数据字典 | 改 | 加 `raw_columns()`：把 `_load_qfq` 的 df 列名 + 含义暴露给 LLM（现在是 28 因子的 inputs，缺原始列词典） |

数据流：`_load_qfq` 的 df（长格式 qfq 宽表，~6800 股 × 10 年）→ 写一次 parquet → 每因子 subprocess
读 parquet 算 `fv` → 父进程做未来函数检测 + `backtest_generated(fv)` → 判决落盘。

## 4. 关键设计决策

### 4.1 数据字典（LLM 能引用什么）

LLM 写码时可见的 df 列（= `_load_qfq` 产出的宽表列，已在 `factor_library` 的 inputs 里出现）：
价格/量价 `close open high low volume amount turnover change_pct pre_close close_nom`；
估值 `pe_ttm pb ps_ttm pcf_ncf`；规模 `total_mv circ_mv float_shares`；行业 `industry`；
机构事件 `inst_net insider_net block_wp block_amt block_inst_net`；资金流 `main_net super_large`；
基本面 `roe_avg roa net_margin revenue_growth profit_growth debt_to_asset`；
研报 `analyst_score analyst_tp upgrade`。

**无泄露铁律（写进 prompt，违规拦下）**：时间序列一律 `.rolling/.shift` 只用过去（因果），横截面
统计只在同一天内；禁全样本 mean/std 回填。静态 AST 黑名单 + 动态未来函数检测（见 4.4）双重兜底。

### 4.2 生成接口

LLM 只写函数体，签名固定：`def compute(df: pd.DataFrame) -> pd.Series`，返回与 df 同 index 的因子值。
返回值 NaN = 该 (code,date) 不进横截面（与现有因子语义一致）。参数化暂不开放（MVP 固定无参），
避免「换参数调优」这条已被证伪的过拟合路。

### 4.3 安全沙箱（非 Docker，防误不防敌）

**威胁模型（写死，不再含糊）**：代码来自我们自己的 DeepSeek（可信模型 + 研究轨 record-only），
**不是外部不可信输入**。沙箱的目标是**防误写盘、防资源耗尽、防挂死/拖垮父进程**，不是防一个刻意
想逃逸的恶意模型。**本沙箱不是安全边界**——它不承诺挡住「故意绕过的代码」。若未来引入外部不可信
代码（用户上传、第三方 agent），必须升级到真隔离（容器/独立账号/真网络隔离），届时另立安全边界。

最低加固（P1 落地，与「防误」定位成比例）：

- **进程隔离 + 进程树杀**：`subprocess.run([PY, "-c", runner], timeout=120, capture_output=True)`。
  超时/崩溃后，除杀直接子进程外，追加 `taskkill /PID <pid> /T /F`（`/T` 杀整棵进程树，防生成代码
  spawn 出的孙子进程漏杀）。可选增强：Windows Job Object（`ctypes` 直调 `CreateJobObject` +
  `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`，无需 pywin32），关闭 job 时内核级强杀整树。P1 用 taskkill 兜底，
  Job Object 作为加固项。
- **超时 + 资源限额**：timeout=120s。Job Object 可加 `JOB_OBJECT_LIMIT_PROCESS_MEMORY`（如 4GB）
  与 CPU 限额。P1 至少保证 timeout；内存限额走 Job Object 增强。
- **数据只读 + 输出契约**：df 以 parquet 写临时文件，子进程只读。子进程把 `fv` 写回**指定结果文件
  路径**，父进程按**输出契约**校验后才采用：① 能被 `pd.read_*` 读回 ② `fv.index` 与 df 逐位对齐
  （同长度、同 (code,date) 顺序）③ dtype 为 float ④ NaN 占比 < 阈值（如 99%，超阈值=因子无覆盖，
  直接 reject）⑤ 值有限（无 inf/极大值）。契约任一违反 → 该候选记为「代码 bug」reject，不 crash 父进程。
- **干净环境（无凭证）**：子进程环境不注入 `.env` 的 TUSHARE_TOKEN/DEEPSEEK_API_KEY/同花顺 key，
  不传 DB 路径/账户数据。scope 里只有 np/pd/df（parquet 只读）。**子进程没有可泄露的东西**。
- **网络隔离（AST 黑名单，非防火墙）**：静态 `compile()` → 遍历 AST，黑名单 `import socket/requests/
  urllib/http/client/httpx/aiohttp`、`subprocess/os.system/popen`、`pathlib/shutil/os.remove` 等。
  发现即拒。这是「防误写了网络调用」级别，不是「防恶意绕过」——与防误定位一致；真防火墙按进程 ACL
  是过度工程，不做。**数据敏感级别=低**（只有市场日线），即便连网也无敏感可泄露。

### 4.4 未来函数检测（look-ahead，动态 + 静态）

生成的代码是黑盒，不能像手写因子那样静态 `shift(h)` 审计（[[finagent-shift-audit]]），故加两层：

- **静态 AST 黑名单（便宜第一线）**：拒绝 `shift(-k)/pct_change(periods=-k)/diff(periods=-k)`（负数
  周期=取未来）、`iloc[::-1]` 倒序、`fillna(method='bfill')` 后向填充等明显「用未来」写法。
- **动态扰动测试（主检测，通用）**：选切点 `t0`（如样本末年前一天），把 df 在 `t0` 之后的所有列加
  噪声（或 shuffle 乱序）；同一 `compute` 在扰动后 df 上重算 `fv'`；若 `fv` 在 `t0` 之前的取值与
  `fv'` 不同 → 因子在 t0 前的值依赖 t0 后的数据 → **未来函数** → 直接 reject。成本 = compute 多跑
  一次（秒级），可接受。

扰动测试通过 + 静态黑名单通过 → 才进回测。

### 4.5 回测接入（复用闸门，零新造）+ golden test

`FactorBacktester` 加一个方法（同模块可访问 `_backtest_series`）：

```python
def backtest_generated(self, fv, name, since, direction="high", selection=0.10,
                       horizon=None, neutralize=DEFAULT_NEUTRALIZE) -> dict:
    h = horizon or self.horizon
    trial_index = _increment_trial_count()
    df = self._data()["df"]
    r, raw, audit, contract = self._backtest_series(df, fv, since, direction, selection, h,
                                                    entry_lag=1, neutralize=neutralize)
    if len(r) == 0:
        return {"factor": name, "error": "无足够样本(覆盖太短?)"}
    return self._finalize(r, raw, {"factor": name, "generated": True, "direction": direction,
        "selection": selection, "horizon_days": h, "available_since": since,
        "trial_index": trial_index, "neutralize": neutralize}, audit=audit, contract=contract)
```

判决 `_verdict()` 原样跑全闸门：覆盖 ≥20%、DSR、容量 gate11、缺失机制、数据契约、test/net NW-t≥2、
permutation p、PBO/CPCV、regime symmetry。**生成的因子享受与手写因子完全相同的审判**（防过拟合核心）。

**尝试次数纳入多重检验（已有机制，无需新造）**：`_verdict()` 的 gate 7（DSR 去膨胀）已读
`_read_trial_count()`（全局文件计数器 `_TRIAL_COUNT_PATH`），`backtest()`/`backtest_composite()` 每次
调 `_increment_trial_count()`。`backtest_generated` 同样 increment → **生成因子自动计入总尝试数 T**，
DSR 去膨胀随 T 收紧，天然防「试 N 次挑最好」的过拟合。

**golden test（新路径忠实性验证）**：`_backtest_series` 是纯函数（`df.copy()` 不污染调用方、不读不写
全局状态、确定性），`_finalize` 除 `_verdict` 读全局 `n_trials` 外也确定性。故可做 golden test：
28 个现有因子分别走 `backtest(factor)`（现路径）与 `backtest_generated(compute_factor(df,factor))`
（新路径），断言两条路径的核心指标逐位一致：`test.excess_per_horizon`、`test.excess_t`、
`test.excess_net_per_horizon`、`test.excess_net_t`、`full.coverage`、`p_value_permuted`、
`missing_audit`、`data_contract`、`stability.sign_consistent_frac`。唯一不同是 `dsr`/`trial_count`/
gate-7 字符串（受全局计数器 T 影响，每次 increment 会抖）——golden test 排除这三个字段。通过即证明
新路径「忠实复用」而非「另起炉灶降门槛」。

### 4.6 新颖性闸门（防「换个写法重复已有因子」）

回测前算与「28 现有因子 + 所有已生成因子（含 rejected 库）」的 `|spearman 相关|`，三档：

- **≥0.95 → 硬拦**（「旧因子马甲」，直接 reject 并记入 rejected 库）。
- **0.80–0.95 → 灰区**：标记 `redundant_risk=high`，仍可回测但在 verdict 旁显式标「高度相关已有因子
  X（|r|=0.87）」，人审重点看它是否真提供增量经济逻辑，默认倾向 reject。
- **<0.80 → 放行**（视为候选新逻辑）。

这条对应 RD-Agent 公认缺陷「生成大量高相关冗余因子」，必须从源头掐。灰区不硬拦是因为「同一逻辑的
稳健变体」（如换中性化/换持有期）可能值得保留，但必须人审可见。

### 4.7 反馈闭环（相位 2，只喂 train，守 holdout）

回测后把每条 `verdict` + `train.excess_per_horizon` + 失败闸门名 组织成紧凑文本回喂 LLM。
**只传 `train` 段指标**，不传 test/holdout 段——防止 LLM 在迭代中把测试集当训练目标反复试（RD-Agent
原生缺陷「在测试集上网格搜索」的变体）。test/holdout 段只在最终人审时评一次。

反馈只传**结构化数字 + 闸门名**，不传原始收益序列（防 LLM 从数字里过拟合「猜数字」而非「提经济逻辑」）。

### 4.8 人审 + 状态机 + 审计 + rejected 库（P1 就落盘）

每条候选全程走状态机并留痕（P1 起就落盘，避免 P2 返工）：

```
proposed → sandboxed → futurechecked → backtested → {rejected | survived} → {approved | dead}
```

- **审计日志** `generation_audit.jsonl`：每候选一行 = 尝试序号(trial_index)、时间戳、prompt 摘要、
  代码 sha256、沙箱/未来函数/回测结果、verdict、失败闸门名。
- **rejected 库** `generated_factors/rejected/`：被新颖性闸门或回测闸门拦下的因子代码（按 sha256 存），
  供未来新颖性比对（换写法重复同一死逻辑 = 命中 rejected 库，直接拒）。
- **状态文件** `generation_state.json`：当前轮/候选/尝试总数快照（幂等续跑、崩溃可恢复）。
- **人审**：survive 候选落 `factor_hypotheses`（status=proposed），`--approve/--reject/--dead` 人工裁决。
  **不自动 promote**，不自动接线。approve 候选进观察层 tracking（`factor_pnl_tracker`），OOS 满 2 月
  再走六关审判。

## 5. MVP 分阶段

| 阶段 | 内容 | 交付 |
|---|---|---|
| **P1（最小闭环）** | 单因子：LLM 写码 → 沙箱(AST 黑名单+输出契约+taskkill 进程树杀) → 未来函数检测 → `backtest_generated` → 状态机+审计日志+rejected 库 → 人审。golden test 验证新路径忠实。不做反馈迭代 | `factor_generator.py` + `backtest_generated` + `raw_columns()` + 状态机/审计/rejected 库 + golden test 脚本 + CLI |
| **P2（反馈迭代）** | 多轮：train 段 verdict 回喂，LLM 沿存活方向深化。holdout 只人审评一次。每轮 N 上限 + 总轮数上限（预算耗尽即停） | 反馈 prompt + `--rounds N` + holdout 隔离 + 预算闸 |
| **P3（可选）** | 幸存因子自动注册观察层 tracking + 与 researcher 组合条件化打通 | 观察层接线 |

## 6. 风险与边界

- **过拟合（RD-Agent 原生缺陷）**：用「生成→回测→人审」+ 全闸门（PBO/permutation/DSR 去膨胀按总
  尝试 T/deadzone/NARROW/覆盖）+ golden test + holdout 隔离 + 新颖性相关闸门兜底。生成的因子与手写
  因子同审判，不降门槛。
- **未来函数**：静态 AST 黑名单 + 动态扰动测试 + 数据契约 gate 三层兜底。
- **LLM 代码安全**：subprocess + timeout + taskkill 进程树杀 + 干净环境（无凭证）+ AST 黑名单，见 4.3。
  **明确声明非安全边界**（防误不防敌）。
- **数据口径**：无泄露铁律写进 prompt + shift(h) 审计 + 数据契约 gate 兜底。
- **成本**：每因子一次 LLM 写码 + 一次 subprocess 回测（~秒级）。批量 N=5 一轮 ~1-2 分钟，可控。

## 7. 明确不做（本轮）

- 不装 RD-Agent 本体 / Docker / WSL2 / Linux（沙箱用 subprocess+taskkill，非容器）。
- 不做全自动 SOTA（人审必留，observe-first 是 FinAgent 铁律）。
- 不做分钟线因子（数据墙，[[finagent-minute-data-infeasible]]）。
- 不做参数化生成（换参数=换持有期/换方向这条过拟合路已证伪）。
- 不把生成结果自动接线执行账本/信号槽。
- **不做真安全边界**（低权限用户/真网络隔离/容器）——P1 前提是「只跑自家 DeepSeek 代码、防误不防敌」；
  低权限用户是 P2 加固项，真隔离只在引入外部不可信代码时才立。

## 8. 关联

- [[finagent-factor-evolution-unidle]]（空转根因 = 作用对象不存在，本立项补生成侧）
- [[finagent-pbo-cpcv-gate]] / [[finagent-permutation-resampling-fix]] / [[finagent-constraint-judge-p3]]
  （闸门，本立项复用不新造）
- [[finagent-similar-projects-research]]（RD-Agent 借鉴，须套自有闸门）
- [[finagent-shift-audit]]（look-ahead 审计，生成因子同样过）
- [[finagent-family-wise-multiple-testing]]（尝试次数/DSR 去膨胀，生成路径同样计入）
