# 组合搜索 + 数学×因子效应报告 (run_combo_search)

> 生成 2026-09-08 | h=20 | 5 因子 × 12 干预 | dt_inst_net 2路+3路组合

引擎: 权重型干预(叠加在预计算超额序列上, 扫参不回测, 免费)。三护栏: 拒 boundary / 拒 keep<0.30 / 拒 maxDD 恶化>0.02(相对 baseline)。

## 1路: 5因子 × 12干预 效应全表

| 因子 | 干预 | 维度 | tuned | 判定 | sharpe | t_nw | net | maxDD | keep |
|---|---|---|---|---|---|---|---|---|---|
| dt_inst_net | dd_off | 市场状态 | 0.02 | boundary | 0.5996 | 4.150 | 0.057070 | 0.0921 | 0.146 |
| dt_inst_net | de_risk | 市场状态 | 12.0 | boundary | 0.4369 | 4.657 | 0.028710 | 0.0827 | 0.409 |
| dt_inst_net | ma_filter | 市场状态 | 115.0 | plateau | 0.5114 | 6.379 | 0.044867 | 0.0641 | 0.551 |
| dt_inst_net | vol_target | 市场状态 | 0.4 | boundary | 0.3728 | 6.114 | 0.054718 | 0.6580 | 1.0 |
| dt_inst_net | vol_band | 市场状态 | 0.1 | boundary | 0.8511 | 4.979 | 0.093059 | 0.0741 | 0.071 |
| dt_inst_net | kelly | 因子自身 | 0.05 | plateau | 0.4539 | 6.931 | 0.018334 | 0.0589 | 0.789 |
| dt_inst_net | own_vol_target | 因子自身 | 0.0875 | plateau | 0.3680 | 6.828 | 0.034472 | 0.6415 | 0.992 |
| dt_inst_net | own_dd_off | 因子自身 | 0.05 | boundary | 0.9531 | 6.592 | 0.076298 | 0.0173 | 0.117 |
| dt_inst_net | own_ma | 因子自身 | 20.0 | boundary | 0.5626 | 6.754 | 0.046833 | 0.1041 | 0.505 |
| dt_inst_net | ema_filter | 市场状态 | 20.0 | boundary | 0.4950 | 6.030 | 0.043183 | 0.1033 | 0.519 |
| dt_inst_net | state_switch | 市场状态 | 20.0 | boundary | 0.5150 | 5.669 | 0.047453 | 0.1337 | 0.426 |
| dt_inst_net | shrink_kelly | 因子自身 | 0.0 | boundary | 0.4617 | 6.915 | 0.072839 | 0.2761 | 0.786 |
| size | dd_off | 市场状态 | 0.02 | boundary | -0.0604 | -0.387 | -0.002407 | 0.1031 | 0.145 |
| size | de_risk | 市场状态 | 12.0 | boundary | -0.0061 | -0.057 | -0.000160 | 0.1378 | 0.409 |
| size | ma_filter | 市场状态 | 20.0 | plateau | 0.2376 | 2.548 | 0.011465 | 0.1310 | 0.516 |
| size | vol_target | 市场状态 | 0.4 | boundary | 0.2648 | 3.444 | 0.022180 | 0.3552 | 1.0 |
| size | vol_band | 市场状态 | 0.1357 | plateau | 0.2969 | 2.294 | 0.015204 | 0.1122 | 0.289 |
| size | kelly | 因子自身 | 0.05 | boundary | 0.5393 | 5.588 | 0.027272 | 0.0631 | 0.63 |
| size | own_vol_target | 因子自身 | 0.05 | plateau | 0.2748 | 3.598 | 0.017003 | 0.3356 | 0.992 |
| size | own_dd_off | 因子自身 | 0.1375 | peak | 0.5982 | 3.492 | 0.036115 | 0.0820 | 0.143 |
| size | own_ma | 因子自身 | 20.0 | boundary | 0.6407 | 5.985 | 0.031761 | 0.0876 | 0.476 |
| size | ema_filter | 市场状态 | 20.0 | plateau | 0.2304 | 2.457 | 0.010682 | 0.0997 | 0.515 |
| size | state_switch | 市场状态 | 143.2143 | peak | 0.2450 | 2.305 | 0.010743 | 0.1393 | 0.49 |
| size | shrink_kelly | 因子自身 | 0.0 | boundary | 0.4292 | 4.382 | 0.040632 | 0.2323 | 0.614 |
| analyst_upside | dd_off | 市场状态 | 0.02 | boundary | -0.2577 | -1.545 | -0.008033 | 0.1689 | 0.145 |
| analyst_upside | de_risk | 市场状态 | 12.0 | boundary | -0.1490 | -1.326 | -0.003183 | 0.2021 | 0.409 |
| analyst_upside | ma_filter | 市场状态 | 67.5 | plateau | 0.0040 | 0.042 | 0.000129 | 0.2835 | 0.528 |
| analyst_upside | vol_target | 市场状态 | 0.4 | boundary | 0.0365 | 0.520 | 0.002075 | 0.5181 | 1.0 |
| analyst_upside | vol_band | 市场状态 | 0.2518 | plateau | 0.0540 | 0.733 | 0.001611 | 0.2061 | 0.869 |
| analyst_upside | kelly | 因子自身 | 0.05 | boundary | 0.3642 | 3.479 | 0.013154 | 0.0540 | 0.466 |
| analyst_upside | own_vol_target | 因子自身 | 0.05 | plateau | 0.0236 | 0.330 | 0.001238 | 0.5502 | 0.992 |
| analyst_upside | own_dd_off | 因子自身 | 0.05 | boundary | 0.7870 | 4.692 | 0.023985 | 0.0064 | 0.077 |
| analyst_upside | own_ma | 因子自身 | 20.0 | boundary | 0.5675 | 6.569 | 0.015184 | 0.0490 | 0.485 |
| analyst_upside | ema_filter | 市场状态 | 73.3929 | plateau | 0.0016 | 0.017 | 0.000052 | 0.1690 | 0.533 |
| analyst_upside | state_switch | 市场状态 | 69.2857 | plateau | 0.0231 | 0.226 | 0.000756 | 0.2414 | 0.444 |
| analyst_upside | shrink_kelly | 因子自身 | 1.0 | boundary | 0.2793 | 2.890 | 0.015052 | 0.1542 | 0.459 |
| insider_net | dd_off | 市场状态 | 0.1218 | peak | 0.0283 | 0.362 | 0.000702 | 0.0970 | 0.566 |
| insider_net | de_risk | 市场状态 | 4.5 | peak | -0.0073 | -0.108 | -0.000116 | 0.0939 | 0.855 |
| insider_net | ma_filter | 市场状态 | 250.7143 | plateau | 0.0580 | 0.697 | 0.001438 | 0.0799 | 0.565 |
| insider_net | vol_target | 市场状态 | 0.4 | boundary | -0.0248 | -0.412 | -0.001243 | 0.3808 | 1.0 |
| insider_net | vol_band | 市场状态 | 0.2696 | plateau | -0.0041 | -0.065 | -0.000111 | 0.0979 | 0.909 |
| insider_net | kelly | 因子自身 | 0.05 | boundary | 0.1378 | 1.539 | 0.003234 | 0.0499 | 0.413 |
| insider_net | own_vol_target | 因子自身 | 0.1375 | plateau | -0.0275 | -0.452 | -0.001459 | 0.4344 | 0.992 |
| insider_net | own_dd_off | 因子自身 | 0.05 | boundary | 0.5174 | 3.102 | 0.013132 | 0.0359 | 0.107 |
| insider_net | own_ma | 因子自身 | 20.0 | boundary | 0.3130 | 4.186 | 0.008519 | 0.0737 | 0.498 |
| insider_net | ema_filter | 市场状态 | 250.0 | boundary | 0.0419 | 0.501 | 0.001042 | 0.0940 | 0.55 |
| insider_net | state_switch | 市场状态 | 229.4643 | plateau | 0.0442 | 0.496 | 0.001132 | 0.0771 | 0.501 |
| insider_net | shrink_kelly | 因子自身 | 1.0 | boundary | 0.0709 | 0.789 | 0.003651 | 0.2776 | 0.409 |
| smart_analyst | dd_off | 市场状态 | 0.02 | boundary | 0.3994 | 3.528 | 0.021238 | 0.0526 | 0.146 |
| smart_analyst | de_risk | 市场状态 | 12.0 | boundary | 0.3022 | 4.009 | 0.010508 | 0.0937 | 0.409 |
| smart_analyst | ma_filter | 市场状态 | 115.0 | plateau | 0.2720 | 4.545 | 0.014315 | 0.1040 | 0.551 |
| smart_analyst | vol_target | 市场状态 | 0.05 | boundary | 0.1760 | 3.608 | 0.003083 | 0.0956 | 1.0 |
| smart_analyst | vol_band | 市场状态 | 0.1 | boundary | 0.4597 | 3.342 | 0.020720 | 0.0426 | 0.071 |
| smart_analyst | kelly | 因子自身 | 0.5375 | plateau | 0.2967 | 5.767 | 0.027753 | 0.2886 | 0.689 |
| smart_analyst | own_vol_target | 因子自身 | 0.05 | boundary | 0.1638 | 3.419 | 0.009451 | 0.2450 | 0.992 |
| smart_analyst | own_dd_off | 因子自身 | 0.05 | boundary | 0.6114 | 5.579 | 0.030504 | 0.0117 | 0.093 |
| smart_analyst | own_ma | 因子自身 | 20.0 | boundary | 0.4099 | 7.397 | 0.019490 | 0.1664 | 0.512 |
| smart_analyst | ema_filter | 市场状态 | 225.3571 | plateau | 0.2766 | 4.601 | 0.013956 | 0.0871 | 0.553 |
| smart_analyst | state_switch | 市场状态 | 208.9286 | plateau | 0.3171 | 5.054 | 0.015902 | 0.1015 | 0.509 |
| smart_analyst | shrink_kelly | 因子自身 | 0.0 | boundary | 0.2983 | 5.858 | 0.029640 | 0.2823 | 0.685 |

### baseline(无叠加)

| 因子 | sharpe | t_nw | net | maxDD | keep |
|---|---|---|---|---|---|
| dt_inst_net | 0.3754 | 6.219 | 0.028134 | 0.4057 | 1.0 |
| size | 0.2715 | 3.504 | 0.012240 | 0.1941 | 1.0 |
| analyst_upside | 0.0349 | 0.494 | 0.001065 | 0.3137 | 1.0 |
| insider_net | -0.0295 | -0.487 | -0.000784 | 0.2303 | 1.0 |
| smart_analyst | 0.1612 | 3.293 | 0.008270 | 0.2306 | 1.0 |

## dt_inst_net 2路+3路 组合搜索

枚举 286 个子集(C(12,2)+C(12,3)) → 过护栏 79 → 拒绝 201 个(keep<0.30) + 6 个(maxDD恶化>0.02)。带 † 的子集含 boundary 干预(边界陷阱叠进去)。

| # | 子集 | 维度 | sharpe | t_nw | net | maxDD | keep |
|---|---|---|---|---|---|---|---|
| 1 | ma_filter×own_vol_target×own_ma† | 市场状态×因子自身×因子自身 | 0.7583 | 8.852 | 0.076196 | 0.0890 | 0.305 |
| 2 | own_vol_target×own_ma×shrink_kelly† | 因子自身×因子自身×因子自身 | 0.7265 | 9.924 | 0.140185 | 0.2061 | 0.413 |
| 3 | ma_filter×own_ma† | 市场状态×因子自身 | 0.6640 | 6.250 | 0.063508 | 0.0870 | 0.305 |
| 4 | own_vol_target×state_switch×shrink_kelly† | 因子自身×市场状态×因子自身 | 0.6575 | 8.609 | 0.127560 | 0.2077 | 0.351 |
| 5 | ma_filter×vol_target×own_ma† | 市场状态×市场状态×因子自身 | 0.6560 | 6.081 | 0.124382 | 0.1739 | 0.305 |
| 6 | kelly×own_ma×shrink_kelly† | 因子自身×因子自身×因子自身 | 0.6392 | 7.317 | 0.057722 | 0.0546 | 0.413 |
| 7 | ma_filter×own_vol_target×state_switch† | 市场状态×因子自身×市场状态 | 0.6382 | 7.586 | 0.062638 | 0.1381 | 0.341 |
| 8 | kelly×own_ma† | 因子自身×因子自身 | 0.6359 | 7.289 | 0.028647 | 0.0770 | 0.416 |
| 9 | ma_filter×own_vol_target×shrink_kelly† | 市场状态×因子自身×因子自身 | 0.6346 | 8.571 | 0.120239 | 0.2345 | 0.468 |
| 10 | own_ma×shrink_kelly† | 因子自身×因子自身 | 0.6320 | 6.941 | 0.110169 | 0.1031 | 0.413 |
| 11 | vol_target×kelly×own_ma† | 市场状态×因子自身×因子自身 | 0.6282 | 7.110 | 0.056037 | 0.1540 | 0.416 |
| 12 | ma_filter×ema_filter×shrink_kelly† | 市场状态×市场状态×因子自身 | 0.6256 | 6.339 | 0.121463 | 0.1098 | 0.341 |
| 13 | vol_target×own_ma×shrink_kelly† | 市场状态×因子自身×因子自身 | 0.6213 | 6.720 | 0.214534 | 0.1930 | 0.413 |
| 14 | own_vol_target×own_ma† | 因子自身×因子自身 | 0.6212 | 9.232 | 0.060796 | 0.1882 | 0.505 |
| 15 | ma_filter×kelly×ema_filter† | 市场状态×因子自身×市场状态 | 0.6169 | 6.741 | 0.030515 | 0.0721 | 0.341 |
| 16 | vol_target×own_vol_target×own_ma† | 市场状态×因子自身×因子自身 | 0.6161 | 8.837 | 0.116423 | 0.3739 | 0.505 |
| 17 | ma_filter×own_vol_target×ema_filter† | 市场状态×因子自身×市场状态 | 0.6006 | 7.477 | 0.058045 | 0.1818 | 0.401 |
| 18 | ema_filter×state_switch×shrink_kelly† | 市场状态×市场状态×因子自身 | 0.5993 | 5.999 | 0.116502 | 0.1282 | 0.34 |
| 19 | state_switch×shrink_kelly† | 市场状态×因子自身 | 0.5937 | 6.063 | 0.114209 | 0.1038 | 0.351 |
| 20 | vol_target×state_switch×shrink_kelly† | 市场状态×市场状态×因子自身 | 0.5877 | 5.934 | 0.225085 | 0.2041 | 0.351 |

## top 组合 坐标下降联合调优

| 子集 | before sharpe/maxDD/keep | after sharpe/maxDD/keep | 调后参数 |
|---|---|---|---|
| ma_filter×own_vol_target×own_ma | 0.7583/0.0890/0.305 | 0.7603/0.0849/0.305 | ma_filter=96.0, own_vol_target=0.0875, own_ma=20.0 |
| own_vol_target×own_ma×shrink_kelly | 0.7265/0.2061/0.413 | 0.7302/0.2061/0.413 | own_vol_target=0.0875, own_ma=20.0, shrink_kelly=0.9 |
| ma_filter×own_ma | 0.6640/0.0870/0.305 | 0.6858/0.0646/0.314 | ma_filter=96.0, own_ma=43.0 |
| own_vol_target×state_switch×shrink_kelly | 0.6575/0.2077/0.351 | 0.6660/0.3364/0.363 | own_vol_target=0.085, state_switch=43.0, shrink_kelly=1.0 |
| ma_filter×vol_target×own_ma | 0.6560/0.1739/0.305 | 0.6817/0.1293/0.314 | ma_filter=96.0, vol_target=0.4, own_ma=43.0 |
| kelly×own_ma×shrink_kelly | 0.6392/0.0546/0.413 | 0.6395/0.0546/0.413 | kelly=0.05, own_ma=20.0, shrink_kelly=0.7 |
| ma_filter×own_vol_target×state_switch | 0.6382/0.1381/0.341 | 0.6526/0.1850/0.3 | ma_filter=324.0, own_vol_target=0.12, state_switch=20.0 |
| kelly×own_ma | 0.6359/0.0770/0.416 | 0.6359/0.0770/0.416 | kelly=0.05, own_ma=20.0 |
| ma_filter×own_vol_target×shrink_kelly | 0.6346/0.2345/0.468 | 0.6349/0.2278/0.468 | ma_filter=115.0, own_vol_target=0.085, shrink_kelly=0.2 |
| own_ma×shrink_kelly | 0.6320/0.1031/0.413 | 0.6338/0.1031/0.413 | own_ma=20.0, shrink_kelly=0.9 |

## 规律总结

### 1. 放大器非发生器（含 2 个新增弱/死因子的第五次坐实）

insider_net（减持反转，基线 sharpe **-0.03**）和 analyst_upside（基线 0.035）是这次纳入的弱/死因子。
能把它们 sharpe 抬到 0.5-0.79 的只有 own_dd_off / own_ma，但这两个 5 因子全 boundary（keep 塌到 7-14%）。
没有任何干预能把死因子救活成「稳健平台」——数学只能放大已有 alpha，不能凭空造 alpha。

### 2. 市场状态维 vs 因子自身维：作用对象截然不同（核心规律）

- **市场状态维**（dd_off/de_risk/ma_filter/ema_filter/state_switch/vol_band）在因子间**分裂**：
  - 帮**稀疏事件因子**（dt_inst_net、smart_analyst、insider_net）：ma_filter 把 dt 0.375→0.511、
    smart_analyst 0.161→0.272、insider_net -0.03→0.058。
  - 伤**稠密 β 因子**（size、analyst_upside）：ma_filter 把 size 0.272→0.238、analyst 0.035→0.004；
    dd_off 直接把 size 打成 -0.06、analyst 打成 -0.26。
  - **为什么**：事件因子 alpha（机构席位买入）是趋势追随型，集中在平稳上升段；小盘溢价和分析师上调是
    逆周期型，alpha 恰恰长在回撤/低点里——市场过滤把它们最强的时段切掉了。
- **因子自身维**（kelly/own_ma/own_dd_off）在因子间**更均匀**：kelly 对 5 因子全正
  （dt 0.454 / size 0.539 / analyst 0.364 / insider 0.138 / smart 0.297），因为「因子自身近期盈亏的
  动量」跟因子类型无关。但这一族也最容易退化（own_dd_off、own_ma 5 因子全 boundary）。

### 3. 高 sharpe = 样本缩水，不是 alpha（护栏的物理意义）

每个把 sharpe 抬过 0.6 的干预，代价都是 keep 塌到 30% 以下：

| 干预 | sharpe | keep |
|---|---|---|
| own_dd_off (dt) | 0.953 | **0.117** |
| vol_band (dt) | 0.851 | **0.071** |
| own_dd_off (analyst) | 0.787 | **0.077** |
| dd_off (dt) | 0.600 | **0.146** |

「看平台不看尖峰」+ keep 护栏，是唯一能把这些假高 sharpe 挡在观察层外的机制。

### 4. 尺度不变陷阱（vol_target / own_vol_target）

波动率目标类干预按波动率缩放仓位 → 均值和波动同涨 → sharpe（尺度不变量）纹丝不动，但 maxDD 普遍
恶化（dt vol_target 0.406→**0.658**，own_vol_target 0.406→**0.642**）。它们靠「sharpe 看着没坏」
骗过贪心，只有互补指标 maxDD 能抓住——这就是贪心叠加必须带「maxDD 恶化 >0.02 拒绝」护栏的原因。

### 5. 组合搜索 top 全是 boundary 陷阱（Part C 的直接证据）

dt_inst_net 2/3 路枚举 286 个子集，79 个过护栏。**按 sharpe 排名的前 20 名，全部含 boundary 干预**
（own_ma/own_dd_off/shrink_kelly 等），keep 压在 0.30-0.41 的护栏线上。真正的结构赢家
ma_filter×kelly（0.572，keep 0.468，robust plateau）只排第 ~21 名。

**这就是「最严标准」要加多重检验闸门的直接证据**：裸 sharpe 排名会选中 boundary 陷阱，是护栏 +
boundary 标记把诚实赢家捞出来的。在 286 个组合里挑「最好」，比在 12 个单干预里挑，假阳性率高一个量级。

### 6. 唯一结构赢家不变，且必是跨维度

ma_filter（市场状态）× kelly（因子自身）是唯一非 boundary、robust plateau 的组合。1+1>2 只来自
**跨两个正交维度**，不来自同维度叠加（同维度叠加只是把「关」的时间窗乘起来，keep 塌、maxDD 未必好）。

### 7. 「不同数学」不改结论（P4 三个新数学的定论）

- ema_filter / state_switch（趋势过滤的不同平滑）≈ ma_filter，同一族、同一因子分裂模式。
- shrink_kelly（kelly 的方差收缩变体）degenerate：5 因子全 boundary（tuned 卡在 0 或 1），无信息。
- 结论：效应由**维度**（市场 vs 自身）和**因子类型**（事件 vs 稠密 β）决定，不由具体平滑公式决定。

### 附：smart_analyst 是 dt_inst_net 的「窄表亲」

smart_analyst（龙虎榜机构买入 × 分析师看多，覆盖 2.98%）基线 0.161，是 dt_inst_net（覆盖 3.72%）
的窄版表亲：同属稀疏事件因子，干预效应模式几乎同构（ma_filter 帮、dd_off 帮但 keep 塌、kelly 帮）。
基线更弱但方向一致，说明「机构真金白银 × 分析师背书」的交互没有比单因子 dt_inst_net 更强，反而因
覆盖更窄而更弱——广发「聪明钱×分析师」双确认交互未放大最强单因子。

## 其余 4 因子 2路+3路 组合搜索(补满, 2026-09-09)

与 dt_inst_net 同级: 枚举 C(12,2)+C(12,3) → 三护栏 → 坐标下降。单扫 tuned 参数与 dt_inst_net 同一套(读 _combo_search.json), 保证跨因子可比。

### size(baseline sharpe=0.2715 maxDD=0.1941)

枚举 286 → 过护栏 21 (拒keep 241 / 拒maxDD 24)。

| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |
|---|---|---|---|---|---|---|---|
| 1 | own_vol_target×own_ma×shrink_kelly† | 0.8716 | 7.326 | 0.101270 | 0.0677 | 0.326 | 0.8716/0.0677 |
| 2 | kelly×own_ma† | 0.7925 | 6.240 | 0.043776 | 0.0187 | 0.334 | 0.7925/0.0187 |
| 3 | vol_target×kelly×own_ma† | 0.7748 | 6.106 | 0.079833 | 0.0331 | 0.334 | 0.7748/0.0331 |
| 4 | kelly×own_ma×shrink_kelly† | 0.7730 | 6.018 | 0.081831 | 0.0296 | 0.326 | 0.7730/0.0296 |
| 5 | own_vol_target×own_ma† | 0.7570 | 7.563 | 0.045144 | 0.0960 | 0.476 | 0.7570/0.0960 |
| 6 | vol_target×own_vol_target×own_ma† | 0.7448 | 7.518 | 0.084008 | 0.1877 | 0.476 | 0.7448/0.1877 |
| 7 | kelly×own_vol_target×own_ma† | 0.7392 | 5.832 | 0.077525 | 0.0311 | 0.334 | 0.8986/0.2029 |
| 8 | vol_target×own_ma×shrink_kelly† | 0.6898 | 5.432 | 0.136157 | 0.0870 | 0.326 | 0.6898/0.0870 |

### analyst_upside(baseline sharpe=0.0349 maxDD=0.3137)

枚举 286 → 过护栏 42 (拒keep 209 / 拒maxDD 35)。

| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |
|---|---|---|---|---|---|---|---|
| 1 | own_vol_target×own_ma† | 0.5590 | 6.491 | 0.025419 | 0.0841 | 0.485 | 0.5734/0.0967 |
| 2 | vol_target×own_ma† | 0.5588 | 6.555 | 0.027602 | 0.0967 | 0.485 | 0.5588/0.0967 |
| 3 | vol_band×own_ma† | 0.5544 | 6.084 | 0.014316 | 0.0916 | 0.429 | 0.5809/0.0916 |
| 4 | vol_target×own_vol_target×own_ma† | 0.5535 | 6.496 | 0.046175 | 0.1646 | 0.485 | 0.5670/0.1885 |
| 5 | vol_target×vol_band×own_ma† | 0.5472 | 6.020 | 0.027493 | 0.1772 | 0.429 | 0.5701/0.1772 |
| 6 | vol_band×own_vol_target×own_ma† | 0.5470 | 6.054 | 0.023617 | 0.1774 | 0.429 | 0.5872/0.1772 |
| 7 | vol_target×kelly×own_vol_target† | 0.3906 | 3.774 | 0.046963 | 0.1900 | 0.466 | 0.3982/0.1475 |
| 8 | vol_target×kelly×shrink_kelly† | 0.3865 | 3.700 | 0.048033 | 0.2110 | 0.459 | 0.3957/0.1877 |

### insider_net(baseline sharpe=-0.0295 maxDD=0.2303)

枚举 286 → 过护栏 106 (拒keep 153 / 拒maxDD 27)。

| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |
|---|---|---|---|---|---|---|---|
| 1 | ma_filter×vol_band×own_ma† | 0.3981 | 3.861 | 0.009232 | 0.0409 | 0.305 | 0.3981/0.0409 |
| 2 | ma_filter×vol_target×own_ma† | 0.3812 | 3.800 | 0.016594 | 0.0810 | 0.319 | 0.3823/0.0630 |
| 3 | ma_filter×own_vol_target×own_ma† | 0.3745 | 3.730 | 0.017399 | 0.0810 | 0.319 | 0.3869/0.0630 |
| 4 | ma_filter×own_ma† | 0.3728 | 3.723 | 0.008698 | 0.0409 | 0.319 | 0.3740/0.0317 |
| 5 | vol_target×own_ma×ema_filter† | 0.3659 | 3.630 | 0.015943 | 0.0902 | 0.309 | 0.3659/0.0902 |
| 6 | ma_filter×own_ma×ema_filter† | 0.3619 | 3.525 | 0.008480 | 0.0546 | 0.303 | 0.3619/0.0546 |
| 7 | own_vol_target×own_ma×ema_filter† | 0.3600 | 3.564 | 0.016776 | 0.0902 | 0.309 | 0.3700/0.0902 |
| 8 | own_ma×ema_filter† | 0.3584 | 3.556 | 0.008386 | 0.0451 | 0.309 | 0.3584/0.0451 |

### smart_analyst(baseline sharpe=0.1601 maxDD=0.2306)

枚举 286 → 过护栏 72 (拒keep 192 / 拒maxDD 22)。

| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |
|---|---|---|---|---|---|---|---|
| 1 | own_ma×shrink_kelly† | 0.4717 | 7.774 | 0.045070 | 0.1794 | 0.375 | 0.4720/0.1788 |
| 2 | vol_target×own_ma×shrink_kelly† | 0.4645 | 6.939 | 0.016091 | 0.0677 | 0.375 | 0.4645/0.0677 |
| 3 | vol_target×kelly×own_ma† | 0.4557 | 6.635 | 0.015300 | 0.1082 | 0.377 | 0.4691/0.1108 |
| 4 | vol_target×own_ma† | 0.4041 | 6.750 | 0.006641 | 0.0429 | 0.509 | 0.4063/0.2131 |
| 5 | vol_target×own_vol_target×own_ma† | 0.3974 | 6.604 | 0.007292 | 0.0482 | 0.509 | 0.4076/0.0850 |
| 6 | own_vol_target×own_ma† | 0.3937 | 7.229 | 0.021574 | 0.1880 | 0.509 | 0.3937/0.1880 |
| 7 | ma_filter×kelly×ema_filter | 0.3648 | 5.318 | 0.034012 | 0.2104 | 0.392 | 0.4180/0.1442 |
| 8 | ma_filter×vol_target×kelly† | 0.3509 | 5.679 | 0.012928 | 0.1081 | 0.454 | 0.3860/0.0677 |


## 已证伪因子 2路+3路 组合搜索(补满, 2026-09-09)

把 5 观察因子之外的全部 23 个已证伪(死)因子补上同一套组合搜索: 回测 → 12 干预单扫 tune → 2/3路枚举 → 三护栏 → 坐标下降。方向=各因子 description 声明的原始 alpha 假设。

**结论预期(放大器非发生器 iron law)**: 死因子原始 net≈0 均值噪声, 仓位权重型干预 ∈[0,2] 只能放大/切时段, 不能凭空造 alpha; 任何 2/3路组合「看似复活」只可能是 regime 集中 (keep 缩到 1/3 以下 + †boundary)。下面逐因子核实。

### ret(baseline sharpe=-0.4024 maxDD=0.8436)

枚举 286 → 过护栏 38 (拒keep 248 / 拒maxDD 0)。

| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |
|---|---|---|---|---|---|---|---|
| 1 | vol_target×own_ma† | -0.0802 | -1.162 | -0.000849 | 0.0978 | 0.48 | -0.0796/0.3187 |
| 2 | vol_target×own_vol_target×own_ma† | -0.0900 | -1.346 | -0.001679 | 0.1656 | 0.48 | -0.0792/0.5674 |
| 3 | de_risk×vol_target×own_vol_target† | -0.1273 | -1.516 | -0.001791 | 0.2128 | 0.41 | -0.1118/0.6659 |
| 4 | own_vol_target×own_ma† | -0.1307 | -1.851 | -0.007430 | 0.4051 | 0.48 | -0.1138/0.4163 |
| 5 | de_risk×vol_target×state_switch† | -0.1309 | -1.455 | -0.001091 | 0.1119 | 0.394 | -0.1214/0.2652 |
| 6 | de_risk×vol_target×ema_filter† | -0.1315 | -1.473 | -0.001086 | 0.0558 | 0.401 | -0.1145/0.1433 |
| 7 | de_risk×ma_filter×vol_target† | -0.1346 | -1.522 | -0.001102 | 0.1036 | 0.408 | -0.1230/0.3404 |
| 8 | de_risk×vol_target† | -0.1355 | -1.538 | -0.001108 | 0.1295 | 0.41 | -0.1266/0.4381 |

### rel_ret(baseline sharpe=-0.4029 maxDD=0.8384)

枚举 286 → 过护栏 40 (拒keep 245 / 拒maxDD 1)。

| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |
|---|---|---|---|---|---|---|---|
| 1 | vol_target×own_ma×ema_filter† | 0.0650 | 0.633 | 0.000763 | 0.0758 | 0.302 | 0.0702/0.3402 |
| 2 | own_ma×ema_filter† | 0.0593 | 0.566 | 0.002146 | 0.1942 | 0.302 | 0.0593/0.1942 |
| 3 | own_vol_target×own_ma×ema_filter† | 0.0593 | 0.566 | 0.004292 | 0.3579 | 0.302 | 0.0593/0.3579 |
| 4 | vol_target×own_ma† | -0.0328 | -0.418 | -0.000391 | 0.1079 | 0.484 | -0.0317/0.3605 |
| 5 | vol_target×own_vol_target×own_ma† | -0.0328 | -0.418 | -0.000783 | 0.2084 | 0.484 | -0.0317/0.6245 |
| 6 | own_vol_target×own_ma† | -0.0642 | -0.782 | -0.004641 | 0.5622 | 0.484 | -0.0642/0.5622 |
| 7 | de_risk×vol_target×own_vol_target† | -0.1122 | -1.171 | -0.002108 | 0.1526 | 0.411 | -0.0916/0.6151 |
| 8 | de_risk×vol_target×ema_filter† | -0.1145 | -1.176 | -0.001108 | 0.0994 | 0.402 | -0.0954/0.3098 |

### turnover_avg(baseline sharpe=-0.5029 maxDD=0.9422)

枚举 286 → 过护栏 40 (拒keep 245 / 拒maxDD 1)。

| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |
|---|---|---|---|---|---|---|---|
| 1 | vol_target×own_ma† | -0.1063 | -1.355 | -0.001540 | 0.1212 | 0.487 | -0.0987/0.4461 |
| 2 | vol_target×own_vol_target×own_ma† | -0.1063 | -1.355 | -0.003080 | 0.2337 | 0.487 | -0.0987/0.7414 |
| 3 | own_vol_target×own_ma† | -0.1282 | -1.529 | -0.010482 | 0.6303 | 0.487 | -0.1282/0.6303 |
| 4 | vol_target×own_vol_target×state_switch† | -0.4093 | -4.202 | -0.013403 | 0.5804 | 0.485 | -0.4041/0.5551 |
| 5 | de_risk×vol_target×own_vol_target† | -0.4109 | -3.831 | -0.010993 | 0.4361 | 0.409 | -0.3544/0.5580 |
| 6 | vol_target×state_switch† | -0.4118 | -4.211 | -0.006856 | 0.3475 | 0.485 | -0.4118/0.3475 |
| 7 | vol_target×ema_filter×state_switch† | -0.4129 | -4.197 | -0.006893 | 0.3268 | 0.476 | -0.4126/0.3810 |
| 8 | de_risk×vol_target† | -0.4135 | -3.853 | -0.005580 | 0.2347 | 0.41 | -0.3562/0.3652 |

### turnover_zscore(baseline sharpe=-0.4273 maxDD=0.6099)

枚举 286 → 过护栏 27 (拒keep 257 / 拒maxDD 2)。

| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |
|---|---|---|---|---|---|---|---|
| 1 | vol_target×own_ma† | -0.2406 | -4.586 | -0.001603 | 0.1522 | 0.524 | -0.2004/0.3728 |
| 2 | vol_target×own_vol_target×own_ma† | -0.2406 | -4.586 | -0.003206 | 0.2821 | 0.524 | -0.2004/0.6153 |
| 3 | de_risk×vol_target×ema_filter† | -0.2515 | -3.426 | -0.001241 | 0.0526 | 0.301 | -0.2415/0.1051 |
| 4 | de_risk×vol_target† | -0.2564 | -4.166 | -0.001147 | 0.0903 | 0.411 | -0.2564/0.0903 |
| 5 | de_risk×vol_target×own_vol_target† | -0.2569 | -4.171 | -0.002299 | 0.1380 | 0.411 | -0.2553/0.3783 |
| 6 | de_risk×ema_filter† | -0.2737 | -3.992 | -0.003379 | 0.1517 | 0.301 | -0.2669/0.0954 |
| 7 | de_risk×own_vol_target×ema_filter† | -0.2737 | -3.992 | -0.006758 | 0.2822 | 0.301 | -0.2656/0.1820 |
| 8 | de_risk×own_vol_target† | -0.2849 | -4.845 | -0.006430 | 0.3767 | 0.411 | -0.2825/0.3734 |

### vol_ratio(baseline sharpe=-0.4969 maxDD=0.8520)

枚举 286 → 过护栏 38 (拒keep 247 / 拒maxDD 1)。

| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |
|---|---|---|---|---|---|---|---|
| 1 | vol_target×own_ma† | -0.1704 | -2.566 | -0.002032 | 0.3729 | 0.494 | -0.1704/0.3729 |
| 2 | vol_target×own_vol_target×own_ma† | -0.1971 | -3.202 | -0.004385 | 0.6797 | 0.494 | -0.1697/0.6674 |
| 3 | own_ma×ema_filter† | -0.2121 | -2.677 | -0.006544 | 0.2480 | 0.31 | -0.2121/0.2480 |
| 4 | own_vol_target×own_ma×ema_filter† | -0.2190 | -2.825 | -0.013093 | 0.4668 | 0.31 | -0.2099/0.4468 |
| 5 | vol_target×own_ma×ema_filter† | -0.2254 | -3.381 | -0.002810 | 0.1248 | 0.31 | -0.2197/0.4173 |
| 6 | ma_filter×vol_target×state_switch† | -0.3614 | -5.016 | -0.004638 | 0.2151 | 0.33 | -0.3522/0.4157 |
| 7 | ma_filter×state_switch† | -0.3675 | -4.745 | -0.011637 | 0.4512 | 0.33 | -0.3664/0.3026 |
| 8 | ma_filter×own_vol_target×state_switch† | -0.3679 | -4.810 | -0.022185 | 0.6794 | 0.33 | -0.3637/0.5215 |

### close_pos(baseline sharpe=-0.0409 maxDD=0.6287)

枚举 286 → 过护栏 51 (拒keep 233 / 拒maxDD 2)。

| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |
|---|---|---|---|---|---|---|---|
| 1 | vol_target×own_ma×ema_filter† | 0.3140 | 3.041 | 0.003067 | 0.0177 | 0.307 | 0.3167/0.1019 |
| 2 | ma_filter×vol_target×own_ma† | 0.3126 | 3.091 | 0.003038 | 0.0249 | 0.324 | 0.3152/0.0937 |
| 3 | own_ma×ema_filter† | 0.2643 | 2.531 | 0.007122 | 0.0836 | 0.307 | 0.2695/0.1194 |
| 4 | ma_filter×own_ma† | 0.2476 | 2.398 | 0.006707 | 0.0643 | 0.324 | 0.2528/0.0635 |
| 5 | own_vol_target×own_ma×ema_filter† | 0.2313 | 2.246 | 0.011485 | 0.1695 | 0.307 | 0.2477/0.2314 |
| 6 | ma_filter×own_vol_target×own_ma† | 0.2102 | 2.069 | 0.010510 | 0.1246 | 0.324 | 0.2374/0.1247 |
| 7 | vol_target×own_ma† | 0.1860 | 2.449 | 0.001787 | 0.1587 | 0.496 | 0.1862/0.4232 |
| 8 | de_risk×vol_target×own_vol_target† | 0.1642 | 1.903 | 0.002483 | 0.0365 | 0.409 | 0.1646/0.1125 |

### ret_vol(baseline sharpe=-0.2947 maxDD=0.7621)

枚举 286 → 过护栏 44 (拒keep 242 / 拒maxDD 0)。

| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |
|---|---|---|---|---|---|---|---|
| 1 | ma_filter×vol_target×own_ma† | 0.2628 | 2.548 | 0.002977 | 0.0285 | 0.304 | 0.2678/0.1002 |
| 2 | ma_filter×own_vol_target×own_ma† | 0.2356 | 2.203 | 0.013199 | 0.1285 | 0.304 | 0.2356/0.1285 |
| 3 | ma_filter×own_ma† | 0.2298 | 2.091 | 0.007743 | 0.0703 | 0.304 | 0.2298/0.0703 |
| 4 | vol_target×own_ma×ema_filter† | 0.2204 | 2.106 | 0.002488 | 0.0391 | 0.313 | 0.2533/0.0815 |
| 5 | own_ma×ema_filter† | 0.1868 | 1.674 | 0.006230 | 0.1243 | 0.313 | 0.2136/0.1154 |
| 6 | own_vol_target×own_ma×ema_filter† | 0.1860 | 1.690 | 0.010231 | 0.1910 | 0.313 | 0.2176/0.1237 |
| 7 | vol_target×own_ma† | 0.1178 | 1.444 | 0.001298 | 0.0303 | 0.492 | 0.1183/0.1120 |
| 8 | vol_target×own_vol_target×own_ma† | 0.1077 | 1.343 | 0.002050 | 0.0600 | 0.492 | 0.1184/0.2156 |

### gap(baseline sharpe=-0.1045 maxDD=0.8361)

枚举 286 → 过护栏 36 (拒keep 250 / 拒maxDD 0)。

| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |
|---|---|---|---|---|---|---|---|
| 1 | vol_target×own_vol_target×own_ma† | -0.0028 | -0.097 | -0.000400 | 0.2415 | 0.468 | -0.0028/0.2415 |
| 2 | vol_target×own_ma | -0.0075 | -0.266 | -0.000537 | 0.1541 | 0.468 | -0.0075/0.1541 |
| 3 | vol_target×ema_filter×state_switch | -0.0227 | -0.678 | -0.001898 | 0.2111 | 0.344 | -0.0189/0.6249 |
| 4 | vol_target×own_vol_target×state_switch† | -0.0254 | -0.901 | -0.003495 | 0.4477 | 0.509 | -0.0221/0.8204 |
| 5 | own_vol_target×own_ma† | -0.0277 | -0.917 | -0.008164 | 0.6538 | 0.468 | -0.0276/0.7284 |
| 6 | ma_filter×vol_target×state_switch | -0.0298 | -1.004 | -0.002211 | 0.1675 | 0.439 | -0.0165/0.4943 |
| 7 | vol_target×state_switch | -0.0315 | -1.139 | -0.002172 | 0.2606 | 0.509 | -0.0282/0.5942 |
| 8 | own_vol_target×ema_filter×state_switch† | -0.0362 | -1.048 | -0.012405 | 0.7065 | 0.344 | -0.0341/0.7694 |

### pe_ttm(baseline sharpe=-0.0387 maxDD=0.4484)

枚举 286 → 过护栏 47 (拒keep 239 / 拒maxDD 0)。

| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |
|---|---|---|---|---|---|---|---|
| 1 | vol_target×own_vol_target×own_ma† | 0.4520 | 5.038 | 0.009377 | 0.0723 | 0.508 | 0.4592/0.3003 |
| 2 | vol_target×own_ma† | 0.4440 | 4.971 | 0.006126 | 0.0373 | 0.508 | 0.4451/0.1373 |
| 3 | own_vol_target×own_ma† | 0.4308 | 4.979 | 0.024018 | 0.2776 | 0.508 | 0.4308/0.2776 |
| 4 | vol_target×kelly×own_vol_target† | 0.3406 | 2.978 | 0.011231 | 0.0386 | 0.398 | 0.3406/0.0386 |
| 5 | vol_target×kelly×shrink_kelly† | 0.3383 | 2.977 | 0.012668 | 0.0842 | 0.392 | 0.3384/0.0842 |
| 6 | vol_target×kelly† | 0.3359 | 2.974 | 0.006254 | 0.0193 | 0.398 | 0.3359/0.0193 |
| 7 | kelly×own_vol_target×shrink_kelly† | 0.3225 | 2.797 | 0.054897 | 0.3034 | 0.392 | 0.3229/0.3034 |
| 8 | kelly×own_vol_target† | 0.3200 | 2.792 | 0.027087 | 0.1181 | 0.398 | 0.3200/0.1181 |

### pb(baseline sharpe=-0.0169 maxDD=0.3252)

枚举 286 → 过护栏 43 (拒keep 239 / 拒maxDD 4)。

| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |
|---|---|---|---|---|---|---|---|
| 1 | vol_target×own_vol_target×own_ma† | 0.4132 | 4.876 | 0.007580 | 0.0439 | 0.528 | 0.4132/0.0439 |
| 2 | vol_target×own_ma† | 0.4080 | 4.867 | 0.004785 | 0.0229 | 0.528 | 0.4080/0.0229 |
| 3 | own_vol_target×own_ma† | 0.3764 | 4.459 | 0.019821 | 0.1718 | 0.528 | 0.3764/0.1718 |
| 4 | kelly×own_vol_target×shrink_kelly† | 0.3020 | 2.791 | 0.045099 | 0.2696 | 0.452 | 0.3026/0.2713 |
| 5 | kelly×own_vol_target† | 0.3000 | 2.791 | 0.022272 | 0.2017 | 0.458 | 0.3000/0.2017 |
| 6 | vol_target×kelly×own_vol_target† | 0.2951 | 2.781 | 0.008428 | 0.0724 | 0.458 | 0.2965/0.3238 |
| 7 | vol_target×kelly×shrink_kelly† | 0.2891 | 2.719 | 0.008863 | 0.0649 | 0.452 | 0.2896/0.0650 |
| 8 | vol_target×kelly† | 0.2874 | 2.719 | 0.004379 | 0.0468 | 0.458 | 0.2874/0.0468 |

### ps_ttm(baseline sharpe=-0.1567 maxDD=0.1310)

枚举 286 → 过护栏 86 (拒keep 171 / 拒maxDD 29)。

| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |
|---|---|---|---|---|---|---|---|
| 1 | de_risk×own_ma×state_switch† | 0.5160 | 1.723 | 0.013711 | 0.0000 | 0.325 | 0.5403/0.0017 |
| 2 | vol_target×own_ma×state_switch† | 0.5152 | 1.645 | 0.036247 | 0.0000 | 0.325 | 0.5703/0.0033 |
| 3 | own_ma×state_switch† | 0.5151 | 1.644 | 0.018182 | 0.0000 | 0.325 | 0.5386/0.0017 |
| 4 | ma_filter×own_ma×state_switch† | 0.5151 | 1.644 | 0.018182 | 0.0000 | 0.325 | 0.5399/0.0017 |
| 5 | vol_band×own_ma×state_switch† | 0.5151 | 1.644 | 0.018182 | 0.0000 | 0.325 | 0.5386/0.0017 |
| 6 | own_vol_target×own_ma×state_switch† | 0.5151 | 1.660 | 0.035262 | 0.0000 | 0.325 | 0.5593/0.0035 |
| 7 | own_ma×ema_filter×state_switch† | 0.5151 | 1.644 | 0.018182 | 0.0000 | 0.325 | 0.5151/0.0000 |
| 8 | de_risk×ma_filter×own_ma† | 0.5060 | 1.737 | 0.013117 | 0.0014 | 0.345 | 0.5089/0.0016 |

### pcf_ncf(baseline sharpe=-0.1872 maxDD=0.1197)

枚举 286 → 过护栏 84 (拒keep 174 / 拒maxDD 28)。

| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |
|---|---|---|---|---|---|---|---|
| 1 | de_risk×own_ma×state_switch† | 0.5002 | 1.518 | 0.012518 | 0.0039 | 0.329 | 0.5164/0.0039 |
| 2 | de_risk×ma_filter×own_ma† | 0.4927 | 1.550 | 0.012079 | 0.0039 | 0.365 | 0.4931/0.0041 |
| 3 | own_vol_target×own_ma×state_switch† | 0.4914 | 1.456 | 0.030994 | 0.0102 | 0.329 | 0.5382/0.0102 |
| 4 | own_ma×state_switch† | 0.4911 | 1.454 | 0.015651 | 0.0051 | 0.329 | 0.5046/0.0051 |
| 5 | ma_filter×own_ma×state_switch† | 0.4911 | 1.454 | 0.015651 | 0.0051 | 0.329 | 0.5046/0.0051 |
| 6 | vol_target×own_ma×state_switch† | 0.4911 | 1.454 | 0.031303 | 0.0102 | 0.329 | 0.5455/0.0079 |
| 7 | vol_band×own_ma×state_switch† | 0.4911 | 1.454 | 0.015651 | 0.0051 | 0.329 | 0.5046/0.0051 |
| 8 | own_ma×ema_filter×state_switch† | 0.4911 | 1.454 | 0.015651 | 0.0051 | 0.329 | 0.4946/0.0051 |

### main_net_flow(baseline sharpe=-0.2443 maxDD=0.6171)

枚举 286 → 过护栏 45 (拒keep 241 / 拒maxDD 0)。

| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |
|---|---|---|---|---|---|---|---|
| 1 | ma_filter×vol_target×own_ma† | 0.1456 | 1.426 | 0.001276 | 0.0651 | 0.326 | 0.1743/0.2697 |
| 2 | ma_filter×own_vol_target×own_ma† | 0.1315 | 1.317 | 0.006037 | 0.2656 | 0.326 | 0.1447/0.3286 |
| 3 | vol_target×own_ma×ema_filter† | 0.1291 | 1.254 | 0.001104 | 0.0826 | 0.325 | 0.1967/0.2192 |
| 4 | own_vol_target×own_ma×ema_filter† | 0.1197 | 1.176 | 0.005373 | 0.3590 | 0.325 | 0.1558/0.2869 |
| 5 | ma_filter×own_ma×ema_filter† | 0.0984 | 0.951 | 0.002442 | 0.2308 | 0.305 | 0.1183/0.1518 |
| 6 | ma_filter×own_ma† | 0.0960 | 0.967 | 0.002392 | 0.2118 | 0.326 | 0.1151/0.1881 |
| 7 | own_ma×ema_filter† | 0.0811 | 0.807 | 0.001994 | 0.2001 | 0.325 | 0.1485/0.1581 |
| 8 | de_risk×vol_target×own_vol_target† | 0.0709 | 0.807 | 0.000805 | 0.0909 | 0.409 | 0.0709/0.0909 |

### super_large_flow(baseline sharpe=-0.5948 maxDD=0.7754)

枚举 286 → 过护栏 41 (拒keep 245 / 拒maxDD 0)。

| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |
|---|---|---|---|---|---|---|---|
| 1 | ma_filter×vol_target×own_ma† | -0.1517 | -1.544 | -0.001065 | 0.0422 | 0.304 | -0.1039/0.5183 |
| 2 | ma_filter×own_ma† | -0.1572 | -1.500 | -0.003108 | 0.1713 | 0.304 | -0.1335/0.3349 |
| 3 | ma_filter×own_vol_target×own_ma† | -0.1573 | -1.501 | -0.006219 | 0.3199 | 0.304 | -0.1335/0.5659 |
| 4 | de_risk×vol_target×own_vol_target† | -0.2412 | -2.576 | -0.002569 | 0.1554 | 0.409 | -0.2263/0.5986 |
| 5 | de_risk×own_vol_target×state_switch† | -0.2483 | -2.595 | -0.007362 | 0.4304 | 0.393 | -0.2483/0.4304 |
| 6 | de_risk×vol_target×ema_filter† | -0.2487 | -2.606 | -0.001413 | 0.0546 | 0.4 | -0.2279/0.3014 |
| 7 | de_risk×own_vol_target×ema_filter† | -0.2496 | -2.636 | -0.007359 | 0.2958 | 0.4 | -0.2471/0.2872 |
| 8 | de_risk×vol_target×state_switch† | -0.2503 | -2.584 | -0.001434 | 0.0850 | 0.393 | -0.2337/0.3827 |

### moneyflow_surge(baseline sharpe=-0.2817 maxDD=0.5385)

枚举 286 → 过护栏 42 (拒keep 242 / 拒maxDD 2)。

| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |
|---|---|---|---|---|---|---|---|
| 1 | de_risk×ma_filter×vol_target† | -0.1261 | -3.511 | -0.000503 | 0.0260 | 0.434 | -0.1169/0.0333 |
| 2 | de_risk×vol_target×state_switch† | -0.1298 | -3.146 | -0.000556 | 0.0479 | 0.358 | -0.1197/0.0401 |
| 3 | de_risk×vol_target×ema_filter† | -0.1307 | -3.608 | -0.000520 | 0.0155 | 0.438 | -0.1201/0.0516 |
| 4 | de_risk×vol_target† | -0.1331 | -3.757 | -0.000518 | 0.0258 | 0.46 | -0.1227/0.0773 |
| 5 | de_risk×vol_target×own_vol_target† | -0.1337 | -3.772 | -0.001040 | 0.1106 | 0.46 | -0.1234/0.0733 |
| 6 | de_risk×ma_filter† | -0.1673 | -4.907 | -0.001819 | 0.0722 | 0.434 | -0.1539/0.0899 |
| 7 | de_risk×ma_filter×own_vol_target† | -0.1673 | -4.906 | -0.003637 | 0.1417 | 0.434 | -0.1539/0.1752 |
| 8 | de_risk×ma_filter×ema_filter† | -0.1675 | -4.881 | -0.001834 | 0.1219 | 0.427 | -0.1519/0.1214 |

### roe(baseline sharpe=-0.0734 maxDD=0.5378)

枚举 286 → 过护栏 48 (拒keep 236 / 拒maxDD 2)。

| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |
|---|---|---|---|---|---|---|---|
| 1 | ma_filter×vol_target×own_ma† | 0.4775 | 3.567 | 0.004379 | 0.0200 | 0.31 | 0.4775/0.0200 |
| 2 | vol_target×kelly×shrink_kelly† | 0.4323 | 3.834 | 0.012266 | 0.0240 | 0.372 | 0.4323/0.0240 |
| 3 | vol_target×kelly† | 0.4310 | 3.902 | 0.006009 | 0.0124 | 0.388 | 0.4310/0.0124 |
| 4 | vol_target×kelly×own_vol_target† | 0.4309 | 3.901 | 0.012018 | 0.0248 | 0.388 | 0.4437/0.0248 |
| 5 | ma_filter×own_ma† | 0.4305 | 3.300 | 0.011572 | 0.0674 | 0.31 | 0.4305/0.0674 |
| 6 | ma_filter×own_vol_target×own_ma† | 0.4290 | 3.287 | 0.023027 | 0.1319 | 0.31 | 0.4382/0.1238 |
| 7 | kelly×own_vol_target† | 0.3604 | 3.303 | 0.026242 | 0.0928 | 0.388 | 0.3800/0.0853 |
| 8 | kelly×shrink_kelly† | 0.3580 | 3.209 | 0.026499 | 0.0904 | 0.372 | 0.3580/0.0904 |

### roa(baseline sharpe=-0.0661 maxDD=0.5145)

枚举 286 → 过护栏 55 (拒keep 229 / 拒maxDD 2)。

| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |
|---|---|---|---|---|---|---|---|
| 1 | ma_filter×own_ma† | 0.4645 | 3.708 | 0.012819 | 0.0659 | 0.307 | 0.4645/0.0659 |
| 2 | ma_filter×own_vol_target×own_ma† | 0.4625 | 3.687 | 0.025412 | 0.1298 | 0.307 | 0.4651/0.1204 |
| 3 | ma_filter×vol_target×own_ma† | 0.4596 | 3.663 | 0.004363 | 0.0205 | 0.307 | 0.4596/0.0205 |
| 4 | ma_filter×vol_target×kelly† | 0.4549 | 3.677 | 0.005860 | 0.0230 | 0.317 | 0.4720/0.1194 |
| 5 | ma_filter×kelly×shrink_kelly† | 0.4493 | 3.533 | 0.032377 | 0.1527 | 0.317 | 0.4493/0.1527 |
| 6 | ma_filter×kelly† | 0.4488 | 3.527 | 0.016173 | 0.0757 | 0.317 | 0.4488/0.0757 |
| 7 | ma_filter×kelly×own_vol_target† | 0.4488 | 3.527 | 0.032345 | 0.1529 | 0.317 | 0.4685/0.1169 |
| 8 | ma_filter×vol_target×shrink_kelly† | 0.3926 | 3.030 | 0.007555 | 0.0323 | 0.317 | 0.3929/0.1000 |

### net_margin(baseline sharpe=-0.2110 maxDD=0.4593)

枚举 286 → 过护栏 34 (拒keep 248 / 拒maxDD 4)。

| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |
|---|---|---|---|---|---|---|---|
| 1 | vol_target×own_ma† | 0.1654 | 1.731 | 0.001024 | 0.0438 | 0.51 | 0.1654/0.0438 |
| 2 | vol_target×own_vol_target×own_ma† | 0.1643 | 1.702 | 0.001989 | 0.0860 | 0.51 | 0.1658/0.0860 |
| 3 | own_vol_target×own_ma† | 0.1468 | 1.557 | 0.005234 | 0.2461 | 0.51 | 0.1490/0.2461 |
| 4 | de_risk×ma_filter×vol_target† | 0.0848 | 0.730 | 0.000362 | 0.0287 | 0.408 | 0.0848/0.0287 |
| 5 | de_risk×vol_target×own_vol_target† | 0.0842 | 0.741 | 0.000687 | 0.0697 | 0.422 | 0.0842/0.0697 |
| 6 | de_risk×vol_target×ema_filter† | 0.0763 | 0.666 | 0.000324 | 0.0390 | 0.413 | 0.0763/0.0390 |
| 7 | de_risk×vol_target† | 0.0747 | 0.658 | 0.000315 | 0.0264 | 0.423 | 0.0747/0.0264 |
| 8 | de_risk×vol_target×state_switch† | 0.0579 | 0.477 | 0.000259 | 0.0247 | 0.361 | 0.0873/0.0406 |

### revenue_growth(baseline sharpe=-0.1113 maxDD=0.3308)

枚举 286 → 过护栏 81 (拒keep 205 / 拒maxDD 0)。

| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |
|---|---|---|---|---|---|---|---|
| 1 | vol_target×own_ma×ema_filter† | 0.6008 | 4.839 | 0.003391 | 0.0061 | 0.314 | 0.6008/0.0061 |
| 2 | ma_filter×vol_target×own_ma† | 0.5666 | 4.593 | 0.003223 | 0.0105 | 0.319 | 0.6012/0.0072 |
| 3 | ma_filter×own_ma×ema_filter† | 0.5460 | 4.517 | 0.009556 | 0.0212 | 0.308 | 0.5528/0.0305 |
| 4 | own_ma×ema_filter† | 0.5407 | 4.482 | 0.009487 | 0.0255 | 0.314 | 0.5407/0.0255 |
| 5 | own_vol_target×own_ma×ema_filter† | 0.5406 | 4.454 | 0.018808 | 0.0509 | 0.314 | 0.5407/0.0509 |
| 6 | ma_filter×own_ma† | 0.5173 | 4.323 | 0.009028 | 0.0475 | 0.319 | 0.5449/0.0228 |
| 7 | ma_filter×own_vol_target×own_ma† | 0.5170 | 4.296 | 0.017892 | 0.0923 | 0.319 | 0.5449/0.0456 |
| 8 | vol_target×own_ma† | 0.3341 | 3.444 | 0.001974 | 0.0255 | 0.518 | 0.3341/0.0255 |

### profit_growth(baseline sharpe=-0.1352 maxDD=0.3570)

枚举 286 → 过护栏 52 (拒keep 233 / 拒maxDD 1)。

| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |
|---|---|---|---|---|---|---|---|
| 1 | ma_filter×own_vol_target×own_ma† | 0.5380 | 4.349 | 0.019253 | 0.0406 | 0.309 | 0.5601/0.0528 |
| 2 | ma_filter×own_ma† | 0.5253 | 4.198 | 0.010020 | 0.0204 | 0.309 | 0.5467/0.0264 |
| 3 | own_vol_target×own_ma×ema_filter† | 0.5124 | 4.058 | 0.018823 | 0.0727 | 0.306 | 0.5124/0.0727 |
| 4 | own_ma×ema_filter† | 0.5016 | 3.934 | 0.009798 | 0.0367 | 0.306 | 0.5016/0.0367 |
| 5 | ma_filter×vol_target×own_ma† | 0.4904 | 3.698 | 0.003758 | 0.0057 | 0.309 | 0.5474/0.0528 |
| 6 | vol_target×own_ma×ema_filter† | 0.4723 | 3.525 | 0.003683 | 0.0105 | 0.306 | 0.5011/0.0559 |
| 7 | own_vol_target×own_ma† | 0.3262 | 3.254 | 0.011388 | 0.2171 | 0.526 | 0.3262/0.2171 |
| 8 | vol_target×own_vol_target×own_ma† | 0.3227 | 3.109 | 0.004157 | 0.0759 | 0.526 | 0.3227/0.0759 |

### debt_to_asset(baseline sharpe=-0.1941 maxDD=0.4156)

枚举 286 → 过护栏 80 (拒keep 205 / 拒maxDD 1)。

| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |
|---|---|---|---|---|---|---|---|
| 1 | ma_filter×own_ma† | 0.2071 | 1.754 | 0.003296 | 0.0635 | 0.309 | 0.2298/0.0556 |
| 2 | ma_filter×own_vol_target×own_ma† | 0.2061 | 1.748 | 0.006530 | 0.1255 | 0.309 | 0.2298/0.1095 |
| 3 | own_vol_target×own_ma† | 0.1673 | 1.856 | 0.005044 | 0.1604 | 0.495 | 0.1681/0.1604 |
| 4 | vol_band×own_ma† | 0.1636 | 1.758 | 0.002513 | 0.0670 | 0.472 | 0.1709/0.0577 |
| 5 | vol_band×own_vol_target×own_ma† | 0.1628 | 1.751 | 0.004986 | 0.1325 | 0.472 | 0.1709/0.1134 |
| 6 | kelly×shrink_kelly† | 0.1205 | 1.190 | 0.004875 | 0.1146 | 0.355 | 0.1205/0.1146 |
| 7 | kelly×own_vol_target×shrink_kelly† | 0.1201 | 1.186 | 0.009716 | 0.2332 | 0.355 | 0.1205/0.2332 |
| 8 | vol_band×kelly×shrink_kelly† | 0.1199 | 1.130 | 0.005072 | 0.1208 | 0.322 | 0.1274/0.0987 |

### analyst_rating(baseline sharpe=-0.2324 maxDD=0.4007)

枚举 286 → 过护栏 40 (拒keep 245 / 拒maxDD 1)。

| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |
|---|---|---|---|---|---|---|---|
| 1 | vol_target×own_ma† | 0.2494 | 3.206 | 0.001078 | 0.0269 | 0.499 | 0.2494/0.0269 |
| 2 | vol_target×own_vol_target×own_ma† | 0.2494 | 3.206 | 0.002157 | 0.0533 | 0.499 | 0.2494/0.0533 |
| 3 | own_vol_target×own_ma† | 0.1964 | 2.503 | 0.004740 | 0.1453 | 0.499 | 0.1964/0.1453 |
| 4 | vol_target×kelly×shrink_kelly† | 0.1116 | 0.979 | 0.001690 | 0.0874 | 0.31 | 0.1116/0.0874 |
| 5 | vol_target×kelly† | 0.1077 | 0.959 | 0.000806 | 0.0282 | 0.318 | 0.1077/0.0282 |
| 6 | vol_target×kelly×own_vol_target† | 0.1077 | 0.959 | 0.001612 | 0.0563 | 0.318 | 0.1077/0.0563 |
| 7 | vol_target×shrink_kelly† | 0.0790 | 0.706 | 0.000868 | 0.0395 | 0.31 | 0.0796/0.0429 |
| 8 | vol_target×own_vol_target×shrink_kelly† | 0.0790 | 0.706 | 0.001737 | 0.0797 | 0.31 | 0.0796/0.0861 |

### rating_upgrade(baseline sharpe=0.0212 maxDD=0.3131)

枚举 286 → 过护栏 64 (拒keep 199 / 拒maxDD 23)。

| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |
|---|---|---|---|---|---|---|---|
| 1 | ma_filter×vol_target×shrink_kelly† | 0.2332 | 2.120 | 0.004220 | 0.0319 | 0.302 | 0.2334/0.1213 |
| 2 | ma_filter×shrink_kelly† | 0.2132 | 1.899 | 0.017158 | 0.2283 | 0.302 | 0.2132/0.2283 |
| 3 | ma_filter×vol_band×shrink_kelly† | 0.2132 | 1.899 | 0.017158 | 0.2283 | 0.302 | 0.2132/0.2283 |
| 4 | ma_filter×kelly† | 0.1975 | 1.776 | 0.016779 | 0.2283 | 0.302 | 0.2022/0.0637 |
| 5 | ma_filter×vol_band×kelly† | 0.1975 | 1.776 | 0.016779 | 0.2283 | 0.302 | 0.2022/0.0637 |
| 6 | ma_filter×vol_target×kelly† | 0.1664 | 1.564 | 0.003691 | 0.0700 | 0.302 | 0.2047/0.2555 |
| 7 | vol_band×own_ma† | 0.1296 | 3.035 | 0.019408 | 0.0930 | 0.495 | 0.1296/0.0930 |
| 8 | own_vol_target×own_ma† | 0.1280 | 2.985 | 0.038347 | 0.1821 | 0.495 | 0.1280/0.1821 |

## 已证伪因子 单数学效应矩阵(方法论第1层: 单数学→推断, 09-09)

12 干预逐单扫到 23 死因子(读 npz 缓存, 不回测), 产出 Δsharpe 矩阵 + verdict/keep。
关键数字(从 _single_math_effects.json 直接核对):

- **基线**: 22/23 负基线(super_large_flow -0.595 最差), 唯一正 rating_upgrade +0.021(≈0)。
- **翻正多的干预 = 集中器**: kelly(18)/own_dd_off(18)/own_ma(13) 翻正最多, 但全是
  boundary/peak + keep 塌缩 5-15% = 挖噪声/regime 集中, 非结构。
- **诚实翻正(负→正 & plateau & keep>=0.30)仅 10 例, 全平凡**:
  | 因子 | 基线 | 干预 | 翻正后 sharpe | keep |
  |---|---|---|---|---|
  | pb | -0.017 | shrink_kelly | +0.176 | 0.452 |
  | roe | -0.073 | state_switch | +0.061 | 0.513 |
  | profit_growth | -0.135 | kelly | +0.059 | 0.416 |
  | pe_ttm | -0.039 | ema_filter | +0.034 | 0.53 |
  | close_pos | -0.041 | state_switch/ema_filter/ma_filter | +0.024~0.029 | ~0.5 |
  | analyst_rating | -0.232 | shrink_kelly | +0.023 | 0.31 |
  | pb | -0.017 | ema_filter | +0.005 | 0.53 |
  全部是「基线本就≈0 → 翻正后仍在噪声量级(<0.18)」的平凡翻正, 无有意义 alpha。
- **own_vol_target 翻正 0 个** = sharpe 尺度不变量坐实(纯风险缩放改不了符号)。

**结论(与 2/3 组合两层一致)**: 死因子原始 net≈0 均值噪声, 任何单一数学都无法把它翻成
有意义的正 sharpe; 唯一能「翻正」的路径要么是 keep 塌缩挖噪声(boundary/peak), 要么是
平凡地贴着 0 翻正。再次坐实「放大器非发生器」iron law, 粒度细化到单数学层。
