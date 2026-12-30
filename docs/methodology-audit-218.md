# 方法学审计 #218 — 面板轴/桶分解 + secular CI + gate4 切点 + 缓存键

> 2026-09-11 · 四小项收口, 全部是「诚实标注/软闸/失效缓存」类缺陷, 非新实验。
> 目标: 消除描述层与审判层里「点估计无 CI / 任意硬切点 / 缓存静默 stale」的缺口。

## 1. 面板轴/桶分解(`factor_env_map.panel`)

**缺陷**: 桶哑变量用全局 `label`(低/高/bull/bear/...), 但桶标签是轴专属的 —— `trend:高` 与
`volatility:高` 撞成同一列, 只能报总 ΔR², 无法回答「是哪个轴在起作用, 还是轴内部哪个桶」。

**改**: 桶哑变量改嵌套 `axis:label`(消碰撞), 加中间模型(因子+轴), 把总 ΔR² 拆成:
- `ΔR²_axis   = r2_axis   − r2_factor`  (哪个轴在起作用)
- `ΔR²_bucket = r2_full   − r2_axis`    (轴内部哪个桶)
- 加权(n)对照同拆 `ΔR²_axis_w` / `ΔR²_bucket_w`; 报告与 caveat 同步更新。

**验证**: 合成面板 labeff(2.0)≫axeff(0.1) → `ΔR²_bucket_w=0.855 ≫ ΔR²_axis_w=0.002`, 分解方向正确。

## 2. secular 衰减 CI(`factor_env_map.secular`)

**缺陷**: 峰值α/当前α/衰减因子(decay=cur/peak)全是点估计, 无 CI; `_secular_verdict` 的 0.3/0.6
阈值是启发式标签, 但「重定价候选 vs 部分衰减」的判决单点就下, 不稳。

**改**: `_block_bootstrap_decay`(块长=持有期 20d, 200 次 block bootstrap, 对齐 rolling 变窗口径)
→ decay 的 5-95% 分位 CI; CI 跨 0.3/0.6 阈值 → 该行标 `⚠` boundary(衰减分档不确定, 勿据单点下判决)。

**验证**: 自检④过(dt_inst_net decay=0.17 重定价候选 / size 活)。

## 3. gate4 PBO 切点(`constraint_judge._gate4_pbo`)

**缺陷**: `pass = pbo <= 0.5` 硬 fail → 候选被 T0。0.5 是任意切点, 且 `pbo_single` 是非标单策略
CPCV 变体(`backtest_overfit` 自标「软信号 observe-first」), 无理论校准的 null 分布。

**改**: 软闸 —— 恒 `pass=True` + `soft:True`; `pbo>0.5` 时给 `warning`(建议人审, 不自动 fail)。
硬判决交给 gate1/2/3/5/6 + 全局 Bonferroni(k=288)。

**验证**: 合成 OOS 全负序列 → `pbo=1.0, pass=True, warning 触发`; `constraint_judge` 自检全过。

## 4. npz 缓存键成本配方(`param_tuner._backtest_factor`)

**缺陷**: 键 `_rawseries_{factor}_{direction}_h{h}` 不含成本模型常数, 而 BASE/ILLIQ/CAP/ROUNDTRIP
直接进 `excess_net` —— 改常数不失效旧缓存 = 静默 serve stale。

**改**: 加 `_r{recipe}`, `_recipe_suffix()` = sha256(BASE_COST:ILLIQ_COST:COST_CAP:ROUNDTRIP_COST:
DEFAULT_NEUTRALIZE) 前 8 hex(`6e220a82`)。首次 miss 重算一次(懒加载, 无害)。

## 残留(已知, 未改, 超范围)

- `scripts/_combo_dead_factors.py:76` 有**独立**缓存键 `_rawseries_{name}_h{H}.npz`(无 direction、
  无 recipe), 一次性分析脚本, 未纳入本次审计项。
- 成本配方只覆盖「成本/中性化常数」; 因子 **compute 逻辑**或选股比例(`0.10` 字面量)的变化不在键内
  —— 那要源码 hash 才彻底, 由显式 fix 脚本留痕(见 [[finagent-s1-entry-gap-fix]] 口径漂移记录)。

## 验证汇总

- `factor_env_map` / `constraint_judge` / `param_tuner` 三文件 py_compile 过。
- `python -m src.agent.factor_env_map selftest` 4/4 过(含 secular CI 反例锚)。
- `python -m src.agent.constraint_judge selftest` 全过(vol_target→T0 / ma_filter→T0 / Bonferroni k=288)。
- 定向检查: 面板分解方向正确 + gate4 软闸(warning 触发)。
