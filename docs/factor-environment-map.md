# 全因子环境分解 (L1 描述层全铺)

> spec §12 P5 · 持有期 h=20 · 逐因子 4 干预轴 NW-t 分解。
> record-only 描述层, 不 gate 任何东西(干预须走 L3 六关审判)。
> ⚠ `none(数据不足)` = 有效 regime < 2 ⇒ 该轴**没测成**（`analyze()` 兜底写 `none`），⛔ 不是「测过且无信号」（判据：`verdict_basis == 'insufficient_regimes'`）。

| 因子 | 方向 | 机制 | n | 全样本NWt | trend | drawdown | volatility | breadth | 最差轴 |
|---|---|---|---|---|---|---|---|---|---|
| ret | high | 价格动量 | 2573 | -5.47 | robust | one_sided | robust | robust | **one_sided** |
| rel_ret | high | 相对动量 | 2568 | -5.56 | robust | one_sided | robust | robust | **one_sided** |
| sector_ret | high | 板块动量 | 2558 | -0.61 | one_sided | one_sided | one_sided | none | **one_sided** |
| sector_rel_ret | high | 板块内相对强弱 | 2568 | -6.85 | robust | one_sided | robust | robust | **one_sided** |
| turnover_avg | high | 流动性 | 2578 | -7.03 | robust | robust | robust | robust | **robust** |
| turnover_zscore | low | 流动性 | 2569 | -5.64 | robust | robust | one_sided | robust | **one_sided** |
| vol_ratio | high | 流动性 | 2578 | -7.84 | robust | robust | robust | robust | **robust** |
| close_pos | high | 价格动量 | 2578 | +0.18 | one_sided | one_sided | one_sided | one_sided | **one_sided** |
| ret_vol | high | 质量动量 | 2558 | -3.98 | one_sided | one_sided | one_sided | robust | **one_sided** |
| gap | low | 隔夜跳空 | 2578 | -4.71 | robust | one_sided | robust | robust | **one_sided** |
| pe_ttm | low | 估值 | 2578 | -0.77 | none | one_sided | one_sided | none | **one_sided** |
| pb | low | 估值 | 2578 | -0.47 | none | none | one_sided | none | **one_sided** |
| size | low | 市值 | 2578 | +4.09 | robust | one_sided | one_sided | robust | **one_sided** |
| ps_ttm | low | 估值 | 251 | -0.74 | none(数据不足) | none(数据不足) | none(数据不足) | none | **none** |
| pcf_ncf | low | 估值 | 251 | -0.91 | none(数据不足) | none(数据不足) | none(数据不足) | one_sided | **one_sided** |
| dt_inst_net | high | 机构事件 | 2574 | +6.26 | robust | robust | one_sided | robust | **one_sided** |
| insider_net | high | 产业资本 | 2575 | -2.93 | one_sided | one_sided | one_sided | robust | **one_sided** |
| block_premium | high | 机构事件 | 2573 | -0.60 | none | one_sided | none | none | **one_sided** |
| block_inst_net | high | 机构事件 | 2573 | -0.93 | none | none | none | none | **none** |
| main_net_flow | high | 资金流 | 2578 | -0.36 | one_sided | none | sign_flip | one_sided | **sign_flip** |
| super_large_flow | high | 资金流 | 2578 | -9.22 | robust | one_sided | robust | robust | **one_sided** |
| roe | high | 基本面质量 | 2499 | -0.52 | none | one_sided | none | none | **one_sided** |
| roa | high | 基本面质量 | 2499 | -0.43 | none | one_sided | none | none | **one_sided** |
| net_margin | high | 基本面质量 | 2499 | -3.17 | one_sided | one_sided | one_sided | one_sided | **one_sided** |
| revenue_growth | high | 成长 | 2499 | -1.57 | one_sided | one_sided | one_sided | none | **one_sided** |
| profit_growth | high | 成长 | 2499 | -1.05 | one_sided | none | one_sided | none | **one_sided** |
| debt_to_asset | low | 杠杆 | 2499 | -3.29 | robust | one_sided | one_sided | robust | **one_sided** |
| analyst_rating | low | 分析师 | 2578 | -3.28 | one_sided | one_sided | one_sided | robust | **one_sided** |
| analyst_upside | high | 分析师 | 2578 | +0.81 | none | none | one_sided | none | **one_sided** |
| rating_upgrade | high | 分析师 | 2578 | +1.07 | none | one_sided | none | none | **one_sided** |
| moneyflow_surge | high | 资金流 | 2564 | -10.51 | robust | robust | robust | robust | **robust** |
| smart_analyst | high | 交互(机构×分析师) | 2573 | +3.09 | one_sided | one_sided | one_sided | one_sided | **one_sided** |
| holder_change | low |  | 2588 | -3.18 | one_sided | one_sided | one_sided | one_sided | **one_sided** |
| max_ret_20 | low |  | 2579 | -1.76 | none | one_sided | none | one_sided | **one_sided** |
| idio_vol | low |  | 2579 | +0.10 | none | none | none | none | **none** |
| idio_skewness | low |  | 2579 | -0.22 | none | one_sided | none | none | **one_sided** |
| amihud_illiq | high | 流动性 | 2579 | +1.84 | none | one_sided | one_sided | none | **one_sided** |
| updown_vol_ratio | high | 资金流 | 2579 | -3.92 | one_sided | one_sided | one_sided | robust | **one_sided** |
| accrual_proxy | low | 基本面质量 | 2509 | -2.49 | one_sided | one_sided | one_sided | one_sided | **one_sided** |
| asset_growth | low | 成长 | 2509 | -2.26 | one_sided | one_sided | one_sided | one_sided | **one_sided** |
| equity_growth | low | 成长 | 2509 | -1.78 | one_sided | one_sided | none | none | **one_sided** |
| current_ratio | high |  | 2509 | -2.95 | robust | one_sided | one_sided | one_sided | **one_sided** |
| quick_ratio | high |  | 2509 | -3.16 | robust | one_sided | one_sided | one_sided | **one_sided** |
| operating_margin | high | 基本面质量 | 2509 | -3.62 | robust | one_sided | one_sided | one_sided | **one_sided** |
| bm_ttm | high | 估值 | 2591 | -0.54 | none | none | one_sided | none | **one_sided** |
| sp_ttm | high | 估值 | 2591 | -0.47 | none | one_sided | one_sided | none | **one_sided** |
| bm_lf | high | 估值 | 1092 | -1.00 | none | none | one_sided | one_sided | **one_sided** |
| ev_ebit_lyr | low | 估值 | 1089 | -1.80 | none | one_sided | one_sided | one_sided | **one_sided** |

## 面板回归 (跨因子 regime 效应普适性)

- 面板行数: 566 (剔除 n<60 桶)
- R²(仅因子身份): 0.6208 · R²(+轴+桶): 0.6715 · **ΔR²(环境增量解释力): 0.0507**
- 加权(n)对照: **ΔR²_w = 0.0473**(与等权差 0.0034); 以 ΔR²_w 为准判档
- 分解(加权): **ΔR²_axis = 0.0007**(哪个轴在起作用) + **ΔR²_bucket = 0.0466**(轴内部哪个桶); 等权 0.0061 + 0.0446
- 结论: **环境效应中等(部分普适)**
- 桶系数(相对参考桶 `trend:bear`):
  - trend:bull: +0.0953 (se=0.0299)
  - drawdown:危机: -0.0482 (se=0.0184)
  - drawdown:调整: -0.0013 (se=0.0184)
  - drawdown:高位: +0.0858 (se=0.0182)
  - volatility:高波: -0.0858 (se=0.0184)
  - volatility:中波: +0.0020 (se=0.0184)
  - volatility:低波: +0.0862 (se=0.0182)
  - breadth:普跌: -0.0141 (se=0.0181)
  - breadth:普涨: +0.0130 (se=0.0181)
  - breadth:中性: +0.0352 (se=0.0181)
  - leverage:低杠杆: -0.0115 (se=0.0305)
  - leverage:中杠杆: -0.0146 (se=0.0305)
  - leverage:高杠杆: +0.0429 (se=0.0305)
- ⚠ 轴 vs 桶已分解(嵌套 axis:label 哑变量, #218): ΔR²_axis=0.0061(哪个轴在起作用) + ΔR²_bucket=0.0446(轴内部哪个桶); 加权 ΔR²_axis_w=0.0007 + ΔR²_bucket_w=0.0466
- ⚠ 异方差: 桶样本 n 从 60 到 500+ 不等, 等权 OLS 会被小桶噪声虚抬; 加权(n)对照 ΔR²_w=0.0473, 两者差 0.0034
- ⚠ 持有期单点: 仅 h=20 规范持有期; bucket 级 IR 丢日频信息 → 可能低估环境效应

## 注记(数据气候 + NWt 口径)

- **数据气候**: ps_ttm, pcf_ncf, bm_lf, ev_ebit_lyr 史短(n<2000, 10 年回补只落部分), 早期 regime 桶贡献不足; 面板已按桶 n<60 剔除, 但覆盖不均仍影响桶系数。
- **NWt 负值三重含义**: 高换手因子(ret/rel_ret/turnover_avg/vol_ratio)的负全样本 NWt 可能是净超额口径下成本拖累(毛 α 非零), 非「无溢价」; 若 FACTOR_DIRECTION 标反, 负值实为「方向反了」而非「死」。负 NWt ≠ 已死, 须逐因子拆这三重。