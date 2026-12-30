# MC-4 scale71 放大臂判决门槛 = 作用域漂移（2026-10-13）

> 来源：指令②「检查全部为否/fail/败/伪的结果……是否存在没有考虑其他因素、其他维度……本应该对的却失败」。
> 顾问：第 56 轮（`docs/audit-20261012/deepseek-mc4-round56-stopthreshold-20261013.md`，逐字在册）。

## 结论（一句话）

scale71 预注册 §3 的判决门槛 `Δ_71 <= max(2σ_71, 1.5) ⇒ STOP` 把 **round-26 为「4-seed」写的 2σ 噪声带**，
照搬到 **n=12（4 seed × 3 把相關尺）** 的格集上 —— 公式没改、**被量的对象改了** ⇒ 门槛被相关尺的分歧灌大。
顾问第 56 轮判为 **作用域漂移（不正确）**。

## 字段（供聚合）

```
finding            : scale71_stop_when_uses_round26_seed_2sigma_on_12_correlated_seed_x_ruler_cells
status             : CONFIRMED（顾问第 56 轮 Q1 唯一结论 = 不正确/作用域漂移）
true_caliber       : round-28 ratified `paired_t_ci, L > δ_min`（非 round-26 的 `mean > 2σ`）
official_gate_confirms: YES —— `scripts/mc4_decision_gate.py:9`「唯一官方入口」· `:465-468` 自己把 `max(2σ,δ_min)` 降为「诊断、⛔ 不参与判决」
verdict_impact     : NONE —— 本案实测 Δ=0.6366pp，§3 与配对-t 两口径【都判 not-WIN】
correction_candidate: 下一轮 prereg 判决**走官方门** `mc4_decision_gate.py --policy`（须先为该臂冻结一份 policy）；⛔ §3 不得只抽 2σ 而丢配对下界要件
repro              : logs/tmp/_mc4/verdict_scale71.py（§3，权威）· sidehang_scale71.py（配对-t，旁挂）
selfproof          : logs/tmp/_mc4/_selfproof_sidehang.py（四项全中 + 双向）
```

## 证据（逐字出处）

| 件 | path:line | 逐字 |
|---|---|---|
| scale71 冻结 §3 | `docs/mc4-distill-v2-scale71-prereg-20261012.md` §3 | `σ_71 = sd(Δ_{s,r}, ddof=1)`；`if Δ_71 <= max(2*σ_71, 1.5) or veto: STOP` |
| §3 的来源标注 | 同上 `:51` | 「`stop_when`（**顾问第 54 轮 Q5 给出的形状，逐字落地**）」 |
| 2σ 的**出处** | `docs/audit-20261010/deepseek-mc4-round26-method-20261010.md:344` | 「Use mean±std from **4 seeds**…（明说 CI 版 'less stringent than 2s' 故选 2σ）」 |
| round-26 完整判据 | 同上 `:474` | 「no victory unless **paired Δ lower 95% bound > 0** AND `mean Δ_macro > max(2σ_Δ, 1.5pp)`」 |
| ratified 估计量 | `docs/audit-20261010/deepseek-mc4-round28-pairing-20261010.md:142` | 「estimator = paired_t_ci, alpha=0.05…**胜：L > δ_min**」 |
| 预注册 §5 自引 | 同上预注册件 `:83` | 「`000721` 在 **cf 尺**上用 `δ_min=1.5pp macro`」 |

⇒ 锐化①：round-26 `:474` 要求 **两合取**（配对下界 >0 **且** mean>2σ）；§3 **只抽了 2σ、丢了配对下界要件**。

## 更强的证据：本仓【官方门】自己就把 2σ 降级了（⛔ 非仅顾问意见）

`scripts/mc4_decision_gate.py`（自称「第 28 轮顾问裁定后的【**唯一官方入口**】」`--policy <冻结计划>`）：

| path:line | 逐字 |
|---|---|
| `:9` | 「第 28 轮顾问裁定后的【唯一官方入口】= `--policy <冻结的计划文件>`」 |
| `:11` | 「判决三值：**胜** `L > δ_min` · **负** `U < −δ_min` · **不可区分**」 |
| `:465-468` | 「`floor = max(2 * dstd_mac, dmin)`　⚠ 仅作【诊断显示】，**⛔ 判决用 δ_min**（计划里写死的）…⛔ 不参与判决」 |

⇒ 即：**本仓官方门早已把 `max(2σ,δ_min)` 逐字降为「诊断、⛔ 不参与判决」，判决只认 δ_min。**
⚡ **预注册件内部自相矛盾**：§5（`:83`）说 cf 尺口径 = `δ_min=1.5pp`，而 §3/§6 的判决用 `max(2σ,1.5)`。
⇒ 本臂**未走**官方门（仓里只有两份 2026-10-10 的 policy，**无 scale71 policy**）；判决走自造 `verdict_scale71.py`。

## 本案读数（12 差复算，已核）

- 12 个配对差（pilot，从结果文档 §4b-2 转录）：mean = **+0.6366pp**，`sd(ddof=1)` = **1.1259**
  （pilot 文件写 1.078 = ddof=0，档不同）
- §3 门槛 = `max(2×1.1259, 1.5)` = **2.2519pp**
- 同批 12 差按 round-28 配对-t：`SE = 1.1259/√12 = 0.3250`，单侧下界 `L = +0.0529pp`
- 三条目标：round-32 设计目标 = **1.5pp**；§3 门槛 **2.25pp**；配对-t L **+0.05pp**
- ⚠ **本案 Δ=0.6366pp ⇒ 三条规则都判 not-WIN** ⇒ **本发现不改本案判决**。

## 自证（准则 05/10：双向夹逼）

`_selfproof_sidehang.py` 输出（逐字）：
```
① pilot 12 差: mean=+0.6367✅  sd1=1.1259✅  thr=2.2519✅  L=+0.0529✅
② 全同 1.6：sd1=0 thr=1.5000(落地板) ⇒ 两口径一致（无离散时 2σ 不生效）
③ 半 0 半 3.0：mean=1.5 ⇒ §3 thr=3.13(STOP) / round-28 L=0.69(不可区分) ⇒ 有离散时分离
```
⇒ 分歧**只在有离散时出现**（②合流、③分离 = 双向都对）。

## 处置（顾问第 56 轮 Q3 = 选 (b)）

1. ⛔ **冻结件（正文 + sha256）一个字不改**；正式判决仍**逐字**执行 §3（`verdict_scale71.py`）。
2. ✅ **旁挂**一份 round-28 配对-t 分析作**非判决参考**（`sidehang_scale71.py`，文件头明标「⛔ 非判决」）。
3. ✅ 记为**下一轮 prereg 的订正候选**（上方 `correction_candidate` 字段）。

## 方向（顾问第 56 轮 Q4）

该测试**结构上功效不足**：真实效应若只到 round-32 设计目标 1.5pp，§3 门槛 2.25pp 仍判 not-WIN。
⇒ 下一步**唯一正解方向** = 「判决估计量本该用 round-28 配对-t、δ_min 预注册为门槛」，
⛔ **不是**「先去找更大效应源」（效应大到 >2.25pp 也能过，但那只是掩盖规则错、不证明规则对）。
