# MC-4 放大臂（distill_v2_scale71）判决读数 —— 2026-10-13 2026-10-13 05:39

臂 = `logs/tmp/_mc4/distill_v2_scale71_arm`（4 seed × cf5/6/7 = 12 产物，**12/12 齐**）
控制 = `logs/tmp/_mc4/sweep_v3`。判决脚本 = `logs/tmp/_mc4/verdict_scale71.py`（§3 权威 · **逐字冻结**）。

## 权威口径（§3 冻结 stop_when）

| 量 | 值 |
|---|---|
| **Δ_71**（n=12 配对差均值） | **+0.9259 pp** |
| **σ_71**（ddof=1） | **1.019** |
| **thr = max(2σ, 1.5)** | **2.0372 pp** |
| **veto = any(Δ_sub ≤ −1.5pp)** | **无** |
| Δ_71 ≤ thr ? | **True** |
| **⇒ 判决** | **STOP / NOT WIN**（⛔ 不再生成第 72 条 · ⛔ 不递归放大 · ⛔ 不按新 Δ 重算 N_total） |
| WIN 口径 | Δ_71≥+1.5 且 >max(2σ,1.5) 且无 veto ⇒ **NOT WIN** |

**per-seed（cf5/6/7 均值）**：s20261011 +0.0000 · s20261012 +0.8102 · s20261013 +1.5046 · s20261014 +1.3889 pp
**per-ruler（4 seed 均值）**：cf5 +1.0417 · cf6 +1.1285 · cf7 +0.6076 pp
**per-type Δ_sub**：tool_call **+4.5556** · classify **−1.0563** · extract 0.0000（对照全 0 ⇒ 恒不可触发）· format 0.0000（同）

## 副判（round-28 配对-t · ⛔ 非判决 · census finding_21）

| 量 | 值 |
|---|---|
| n | 12 |
| Δ_71 | +0.9259 pp |
| σ(ddof=1) | 1.0186 |
| SE | 0.2940 |
| **单侧 95% 下界 L** | **+0.3978 pp** ⇒ 胜(L > δ_min=1.5) ? **False** |
| 双侧 95% 界 | **[+0.2787, +1.5731] pp** |
| **round-28 判** | **不可区分** |
| 两口径差 | 2σ 门槛 2.0372 − 配对-t 下界 0.3978 = **1.6394 pp** |

⚠ **两口径分歧已记录为【下一轮 prereg 订正候选】**：判决估计量应统一到 round-28 配对-t（σ 被**相关尺**灌大 ⇒ 2σ 门槛高于配对-t 下界）。⛔ **本轮冻结件一个字不改**。

## 解释口径（⚠ 必读）

- ⚠ **本测试结构性功效不足**（`deepseek-mc4-round56-stopthreshold-20261013.md` Q4）⇒ **STOP ≠ 「41 条杠杆无效」**；STOP = 本放大臂**未达 WIN 阈值**，⛔ 不是对 71 条样本价值的否定。
- ⭐ 两口径**一致**（2σ 与配对-t 都判 NOT WIN）⇒ 本 STOP **稳健**，⛔ 非口径造成的假 STOP。
- ⭐ 效应**方向为正**（Δ_71=+0.93，配对-t 单侧下界 **+0.40 > 0**）—— 即**有正向效应但未达实际显著性 δ_min=1.5**。

## 复跑

```
C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 logs/tmp/_mc4/verdict_scale71.py
C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 logs/tmp/_mc4/sidehang_scale71.py
```
