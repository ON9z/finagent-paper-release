# 组合选择 CPCV 过拟合体检 (run_combo_pbo)

> 生成 2026-09-28 | dt_inst_net h=20 | n=2583 | pbo_single(6块取2测, embargo=20, C(6,2)=15路径)

口径: 把每条候选策略的**完整长度每日 P&L**(net×w, 空仓=0)喂进单策略 CPCV。PBO=15 条重切路径里「OOS 超额≤0 或 IS/OOS 翻号」的占比, 越接近 1 越像过拟合。

| 候选 | PBO | OOS均值超额 | OOS正占比 | keep |
|---|---|---|---|---|
| baseline(裸因子) | 0.00 | 0.023600 | 1.00 | 1.0 |
| ma_filter(115)×kelly(0.05) [结构赢家] | 0.00 | 0.009447 | 1.00 | 0.435 |
| ma_filter×kelly×ema_filter †boundary | 0.00 | 0.035492 | 1.00 | 0.346 |
| ma_filter×ema_filter×shrink_kelly †boundary | 0.00 | 0.035384 | 1.00 | 0.346 |
| kelly×own_vol_target×state_switch †boundary | 0.00 | 0.054435 | 1.00 | 0.338 |
| own_vol_target×state_switch×shrink_kelly †boundary | 0.00 | 0.054293 | 1.00 | 0.338 |
| kelly×ema_filter×state_switch †boundary | 0.00 | 0.032920 | 1.00 | 0.326 |
| ema_filter×state_switch×shrink_kelly †boundary | 0.00 | 0.032846 | 1.00 | 0.326 |
| ma_filter×own_vol_target×state_switch †boundary | 0.00 | 0.026718 | 1.00 | 0.34 |
| kelly×state_switch †boundary | 0.00 | 0.033145 | 1.00 | 0.338 |
| kelly×state_switch×shrink_kelly †boundary | 0.00 | 0.066160 | 1.00 | 0.338 |
| state_switch×shrink_kelly †boundary | 0.00 | 0.033074 | 1.00 | 0.338 |

## 结论

(见对话中的判定: 结构赢家 vs 组合胜者的 PBO 对比, 决定是否把 CPCV 设为组合候选闸门)
