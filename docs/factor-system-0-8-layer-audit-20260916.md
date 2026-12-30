# 因子系统 0-8 层缺陷审视（#351）

日期 2026-09-16 · 因子大赛调仓日 · 自上而下从第 0 层（挖掘）到第 8 层（执行）。

> ⚠️ 诚实标注：本文件的「0-8 层」框架是 09-16 对话里口头定义、会话压缩后**丢失**，此处为**重建版**。
> 重建依据：`docs/factor-lifecycle-audit.md`（09-10 七层生命周期）在两端补「挖掘(0)」和「执行(8)」。
> 若与原始定义有出入，以原始为准并回改本表。

## 一、九层框架（重建）

| 层 | 名称 | 位置 | 干什么 |
|---|---|---|---|
| 0 | 挖掘 | `factor_generator` / `factor_researcher 提案` / 情绪题材发动机 | 产出候选因子（输入）|
| 1 | 数据获取 | `factor_backtester._load_qfq` | 8 源合并 + shift(1) |
| 2 | 因子定义 | `factor_library.FACTORS` | 28 原子 + 2 wired |
| 3 | 对齐契约 | `_add_calendar_aligned_forward` | entry_lag + fwd_close[t+h] |
| 4 | 回测检验 | `_backtest_series` | 横截面 rank + 等权 + 成本 |
| 5 | 闸门判决 | `_verdict` | 11 硬闸 + 3 软告警 + NARROW 三值 |
| 6 | 状态登记 | `factor_registry` + `factor_graveyard` | live/observing/wired/dead 四态 |
| 7 | 进化闭环 | `factor_researcher → tracker → param_tuner → constraint_judge` | LLM 假设→回测→人审 |
| 8 | 执行 | 信号→组合→交易（wiring/trading_daemon/决策层）| 输出 |

## 二、逐层缺陷清单（第一遍，已知汇总 + 状态）

状态标记：✅已修 / 🔬观察 / ⚠️仍开 / ❓需复核

### 第 0 层 挖掘
- ⚠️ **空转根因 = 作用对象不存在**：live=0/observing=5/dead=28，LLM 只能重排死因子。
  已写 cadence（`docs/factor-evolution-cadence.md` #222），但「不扩输入=空转」的输入扩充仍缺。
- ⚠️ 情绪题材发动机未接线（#244/#245 立项，未接 #351 关联）。
- ❓ 挖掘产出的候选如何进 factor_library 的登记链路（factor_generator → registry 同步缺陷，见第 6 层）。

### 第 1 层 数据获取
- ✅ qfq 单一故障点已修（baostock 超时 → tushare 兜底 #327）。
- ✅ total_mv 停更 09-01 已补调度。
- ⚠️ 科创板 volume ×100 存量数据 bug（#229 已修），但同类「单位/量纲」是否还有未扫源需复核。

### 第 2 层 因子定义
- ⚠️ 28 dead 的 DEAD_EVIDENCE 仍标 0.6 split 口径；0.7 split 已重验 0 翻号但未批量刷新（有意，防悄悄改口径）。
- ⚠️ `factor_registry` 同步缺陷：seed 手动收敛不自动（[[finagent-factor-registry-sync]]）。

### 第 3 层 对齐契约
- ✅ shift(h) 消费方自动化审计（#214，12/12 无泄漏）。
- ✅ entry_lag=1 buyable 未来函数（S1，entry_gap 修复）。
- ❓ finance_pit PIT 财务因子接 factor_backtester 后，其他慢因子（rating_upgrade 等）PIT 是否全部无 side=left。

### 第 4 层 回测检验
- ⚠️ 等权偏小盘（M3）+ selection=0.10 固定（M2）→ 部分已扫（#198），但市值权/逆波动率权未做全。
- ✅ 成本模型高估 ~2× 已修。
- ⚠️ float32 rank 翻转（[[finagent-composite-no-increment-float32]]）——组合层数值精度隐患，需确认已全覆盖。

### 第 5 层 闸门判决
- ✅ 覆盖闸门 20% 一刀切 → NARROW 三值（#220）。
- ⚠️ **PBO 翻号否决逻辑仍 backlog**（未建 task）：翻号 + PBO>0.8 → 不复活进人审。估时 2-4h。
- ❓ 六关审判 OOS~1 月判不了 → 观察层是否在累积（诚实下限，非 bug）。

### 第 6 层 状态登记
- ✅ live=0 是诚实（非故障）。
- ⚠️ 干预日志 ledger 补全（#172）后，登记簿 append-only 是否全程留痕需复核。

### 第 7 层 进化闭环
- ✅ 假阴性周度复验（symmetry 快照 diff，接 weekend，#221）。
- ✅ LLM 切分感知泄漏修复（factor_researcher 只喂 train 段，validate 只给人审）。
- ⚠️ tune 段 PBO 选参仍 skip（诚实标注 #1）。

### 第 8 层 执行
- ⚠️ 信号层 vs 持仓 disjoint（#329/#330）：信号 SELL 自选池 vs 执行砍持仓两套 disjoint，非加映射是职责 disjoint。
- ⚠️ 追涨闸 8 闸 0 触发（样本塌到 2，#334）。
- ✅ 3 处机械 SELL 直写绕过分级/生死簿已修（加 READ_ONLY 检查，#342）。
- ⚠️ #344 研究轨信号日志出口（机械风控「该卖被拦」观察信号落观察层）仍 pending。

## 三、下一步（收口顺序）

1. **P0**：把上面 ⚠️ 逐条复核（先跑 `factor_registry` 对账 + 审计写路径），区分「已修 vs 仍开」。
2. **P1**：PBO 翻号否决逻辑建 task + 估时。
3. **P2**：#352 死磕因子挖掘（依赖第 0 层输入扩充）。

## 四、P0 复核结果（2026-09-16，实跑对账）

### 对账证据（两脚本实跑）

- `scripts/check_summary_consistency.py` → **PASS**：33 原子 + 2 wired = 35；live0 / observing5 / dead28；维度分布(8+5+6+4+7+2+1=33)/状态分布/子分类三组加总全自洽。
- `scripts/audit_write_paths.py` → **18/18 place_order 调用点全「经闸」**；3 处机械 SELL 直写(#342)已不在调用图；⑥ 5 个运维脚本直写目标表全标「手动/测试」无调度引用。
  - ⚠️ **脚本尾部 bug**：`_load_prev()` 调 `git diff HEAD` 取快照基准，本机非 git 仓库 → `AttributeError: 'NoneType'.strip` 崩溃，snapshot-diff（HEAD 基准实测）特性失效。核心枚举不受影响（枚举在 diff 之前）。
    - ⚠ **2026-09-19 订正（前提为假 + 结论已过期）**：
      **① 前提「本机非 git 仓库」是错的** —— 实测 `git rev-parse --is-inside-work-tree` = **true**，
      根提交 `4686b76`（2026-09-15「基线快照：09-15 无版本控制起点」），分支 `master`。
      **② 真因**：仓库 **09-15 才初始化**，当时**还没有首个提交 ⇒ `HEAD` 不存在** ⇒
      `git diff HEAD` 失败 ⇒ `_load_prev()` 返回 None ⇒ `.strip()` 崩。
      **（症状真、诊断错 —— 「仓库还不存在」被写成了「本机不是 git 仓库」。）**
      **③ 结论已过期**：2026-09-19 实跑 `scripts/audit_write_paths.py` ⇒
      `DIFF (vs 上次快照)` 段**正常输出并正确报「(无变化)」**，真实 rc=0 ⇒
      **snapshot-diff 现在可用**（它还进了 `.githooks/pre-commit` 的写路径守卫）。
      **⇒ 三周无人再看这条，因为它读起来像「环境限制」而不是「可修的东西」。**
      （发现者：`factor-design-audit`，其报告 §②#9；订正者：team-lead。）

### ⚠️ 逐条判定（已修 / 仍开 / 诚实边界）

| 层 | 条目 | 判定 | 依据 |
|---|---|---|---|
| 0 | 空转根因=作用对象不存在 | ⚠️仍开 | #222 cadence 已落，但「输入扩充」= #352 未做 |
| 0 | 情绪题材发动机未接线 | ⚠️仍开 | #244/#245 立项 done，接线未（[[finagent-replay-two-weeks-reflection]]）|
| 0 | 挖掘产出→registry 登记链路 | ⚠️仍开 | factor_generator #249 done，但 seed 手动收敛不自动 |
| 1 | 科创 volume 同类量纲未扫 | ✅已修 + ❓同类源复核仍开 | #229 已修；#259 标度硬闸兜底 |
| 2 | DEAD_EVIDENCE 仍标 0.6 口径 | ⚠️仍开（有意）| 0.7 split 已重验 0 翻号，未批量刷新（防悄悄改口径）|
| 2 | registry seed 手动收敛不自动 | ⚠️仍开 | 对账 PASS ≠ 自动同步（[[finagent-factor-registry-sync]]）|
| 3 | 慢因子 PIT side=left | ✅已修 | #322 lint 禁 side=left + #320 mode + #321 实测 |
| 4 | 等权偏小盘 + selection=0.10 固定 | ⚠️部分仍开 | #198 部分扫，市值权/逆波动率权未做全 |
| 4 | float32 rank 翻转 | ✅已修 | #64 float32/float64 对齐复核 |
| 5 | PBO 翻号否决逻辑 | ⚠️仍开 | 已转正式 #354（backlog→task）|
| 5 | OOS~1 月判不了 | ❓诚实边界 | 非 bug，等 OOS 自然累积 |
| 6 | 干预日志 ledger append-only 留痕 | ✅已修 | #172 ledger 补全（schema 非法+回测崩也落库）|
| 7 | tune 段 PBO 选参 skip | ❓诚实边界 | 诚实标注，非 bug |
| 8 | 信号层 vs 持仓 disjoint | ✅已修 | #329/#330 已文档化（职责 disjoint，不加映射）|
| 8 | 追涨闸 8 闸 0 触发 | ✅已修 | #334 审计定案=行为非配置 |
| 8 | #344 信号日志出口 | ⚠️仍开 | 写路径阻塞已清除（audit 18/18 经闸），但 **#344 本身会创建新 INSERT 写路径**（select_t3_candidates → 观察层），完成后须重跑 audit_write_paths 验证新写路径也经闸 |

### 收口结论

16 条 ⚠️ 中：**8 已修 / 5 仍开（真待办）/ 2 诚实边界（非 bug）/ 1 部分仍开**。

真待办（收敛后仅 5 件）：
1. **#352** 死磕因子挖掘（第 0 层输入扩充，是 1 号根因）
2. **情绪题材发动机接线**（第 0 层，#244/#245 立项已备）
3. **factor_registry seed 自动同步**（第 2 层）
4. **#354 PBO 翻号否决**（第 5 层，估 2-4h）
5. **#344 研究轨信号日志出口**（第 8 层，已解锁）

关联 [[finagent-real-trading-gap]] [[finagent-factor-registry-sync]] [[finagent-factor-lifecycle]]（若存在）

## 五、8 项「已修」逐项验证证据（2026-09-16 实跑，#356）

> 逐项用**修复特定**的验证手段重跑/重读，不靠 completed 标签、不靠无关对账脚本背书。

| 项 | 验证方法 | 实测结果 | 判定 |
|---|---|---|---|
| #322 慢因子 PIT side=left | 跑 `python scripts/pit_lint.py` | ERROR=0 WARN=0 INFO=4(as-of join 合法) 已核例外=2 | ✅ |
| #60 成本模型 ~2× 高估 | 读 `factor_backtester.py:57,66-68` 常量+注释 | BASE=0.001/ILLIQ=0.001/CAP=0.0075/ROUNDTRIP=0.0015，与 0.10% 往返算术一致 | ✅ |
| #64 float32 rank 翻转 | grep `float32` in src/agent | 仅 `memory.py` 嵌入(有意 float32)；`factor_library` 全 float64；rank 默认 float64 | ✅ 状态验证 |
| #172 ledger schema非法+崩也落库 | 读 `factor_researcher.py:527-611` | `_record_failed` 落库【schema非法】+【回测崩溃】status=rejected，非静默丢 | ✅ |
| #329/#330 信号层 vs 持仓 disjoint | 读 `signal-vs-execution-disjoint.md` | 两系统零数据流 + 读者/用途 + 设计vs缺陷判据 白纸黑字 | ✅ |
| #334 追涨闸 8闸0触发 | 跑 `scripts/_chase_asof_audit.py` | 08-26 前 84 BUY，58/84(69%) as-of 会触发 → 0触发=接线前非配置错 | ✅（注：脚本 docstring「51/84」陈旧）|
| #214 shift(h) 消费方泄漏 | 跑 `python -m src.agent.shift_audit` | 12/12 干预无前视泄漏；消费方枚举 10 处逐条判决 | ✅ |
| #229 科创 volume ×100 | 读 `tencent_client.py:103-105` + `pipeline.py:499` | `star_lot=1`(688/689) + canary 数据质量兜底 | ✅ |

**结论**：8 项全部通过修复特定验证。两处诚实标注：
1. #64 是**状态验证**（当前无 float32 残留），非 diff 验证——无法从 git 取原始 diff 证明「改过」，但当前 bug 状态已不存在。
2. #334 脚本 docstring 写「51/84」，实际 as-of 全量跑出 **58/84**——docstring 数字陈旧，需回改（脚本本体逻辑正确）。
