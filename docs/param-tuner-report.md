# V3 自动调参报告 (param_tuner)

> 生成 2026-09-08 | 因子 dt_inst_net | h=20

引擎把「手动看曲线调参」固化为算法: 回测一次 → 逐干预 tune(粗扫→平台/尖峰/边界三分类
→局部加密+收敛判定)→贪心叠加+增量归因→多因子交集平台区。干预是叠加在预计算超额序列上的仓位权重,
扫参数免费, 所以「扫→看→调→再看」能快速迭代。

## 静态性能指标(金融数据层面 — 不随权重叠加变化)

动态指标(sharpe/maxDD/t_nw/net/keep)是加权 P&L 序列的性质, 随叠加变; 静态指标是因子篮子
本身的性质, 回测一次就定。调参前先看静态: 覆盖<20% / 缺失偏ST>2x / 缺失偏市值<0.6或>1.6 /
缺失集中单一行业>0.5 都是红旗(与 factor_backtester gate8/9 同阈值), 红旗因子叠加什么数学都是假阳。

| 因子 | 覆盖率 mean(min/σ) | 广度 mean(min) | IC mean(IR) | 缺失偏倚 市值/ST/行业 |
|---|---|---|---|---|
| dt_inst_net | 0.0374(0.0126/0.0131) | 16.4(5) | -0.0064(-0.055) | 0.908/1.12/0.089 |

## 逐因子调参结果(12 干预)

| 因子 | 干预 | 维度 | 最优参数 | 判定 | 平台占比 | sharpe | t_nw | net | maxDD | keep | 收敛 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| dt_inst_net | dd_off | market | 0.02 | boundary | 0.111 | 0.5996 | 4.15 | 0.05707 | 0.0921 | 0.145 | - |
| dt_inst_net | de_risk | market | 12.0 | boundary | 0.111 | 0.4344 | 4.643 | 0.028467 | 0.0827 | 0.41 | - |
| dt_inst_net | ma_filter | market | 115.0 | plateau | 0.444 | 0.5107 | 6.368 | 0.044815 | 0.0641 | 0.547 | ✓ |
| dt_inst_net | vol_target | market | 0.4 | boundary | 0.444 | 0.3716 | 6.112 | 0.05441 | 0.658 | 1.0 | - |
| dt_inst_net | vol_band | market | 0.1 | boundary | 0.111 | 0.8511 | 4.979 | 0.093059 | 0.0741 | 0.07 | - |
| dt_inst_net | kelly | own | 0.05 | plateau | 1.0 | 0.4518 | 6.918 | 0.018196 | 0.0593 | 0.79 | ✓ |
| dt_inst_net | own_vol_target | own | 0.0875 | plateau | 0.889 | 0.3671 | 6.832 | 0.034311 | 0.6415 | 0.992 | ✗ |
| dt_inst_net | own_dd_off | own | 0.05 | boundary | 0.333 | 0.9531 | 6.592 | 0.076298 | 0.0173 | 0.117 | - |
| dt_inst_net | own_ma | own | 20.0 | boundary | 0.111 | 0.5626 | 6.754 | 0.046833 | 0.1041 | 0.502 | - |
| dt_inst_net | ema_filter | market | 20.0 | boundary | 1.0 | 0.4949 | 6.029 | 0.043179 | 0.1033 | 0.516 | - |
| dt_inst_net | state_switch | market | 20.0 | boundary | 0.556 | 0.515 | 5.669 | 0.047453 | 0.1337 | 0.424 | - |
| dt_inst_net | shrink_kelly | own | 0.0 | boundary | 1.0 | 0.4598 | 6.909 | 0.07233 | 0.2761 | 0.787 | - |

## 多候选保留 + 收敛判定(用户 09-07 规格)

平台/尖峰在候选邻域加密再扫(代替旧固定黄金二分), 用收敛标准(Sharpe<0.02 且 maxDD<0.5%)判断
参数是否已收敛; 平台内保留 3 候选(最优/平台中心/最小干预), 观察期可盯 3 个而非 1 个。

| 因子 | 干预 | tuned | 收敛 | 候选(2-3) |
|---|---|---|---|---|
| dt_inst_net | ma_filter | 115.0 | ✓ | 115.0(最优(tiebreak)) / 94.6429(平台中心) / 142.1429(最小干预(keep最高)) |
| dt_inst_net | kelly | 0.05 | ✓ | 0.05(最优(tiebreak)) / 0.2938(平台中心) |

## 数学 × 因子 → 效应矩阵(不同数学对不同因子的影响)

行=12 干预(数学), 列=因子, 格=Δsharpe/ΔmaxDD(相对 baseline, maxDD 负=回撤改善)。
*=边界陷阱(护栏拒, 样本缩水) †=keep<30%。

| 干预 | dt_inst_net |
|---|---|
| dd_off | +0.23/-0.31* |
| de_risk | +0.06/-0.32* |
| ma_filter | +0.14/-0.34 |
| vol_target | -0.00/+0.25* |
| vol_band | +0.48/-0.33* |
| kelly | +0.08/-0.35 |
| own_vol_target | -0.01/+0.24 |
| own_dd_off | +0.58/-0.39* |
| own_ma | +0.19/-0.30* |
| ema_filter | +0.12/-0.30* |
| state_switch | +0.14/-0.27* |
| shrink_kelly | +0.09/-0.13* |

## 最优叠加(保留 baseline + 可选叠加层)

| 因子 | baseline | 叠加层 | final |
|---|---|---|---|
| dt_inst_net | sharpe=0.3744 t_nw=6.219 net=0.027985 maxDD=0.4057 keep=1.0 | ma_filter×kelly | sharpe=0.571 t_nw=6.903 net=0.02683 maxDD=0.0767 keep=0.465 |

### 增量归因

- dt_inst_net +ma_filter: sharpe +0.1363 (累积 0.5107), maxDD -0.3416, keep 0.547
- dt_inst_net +kelly: sharpe +0.0603 (累积 0.571), maxDD +0.0126, keep 0.465

### 拒绝的边界陷阱(贪心护栏)

以下干预被判 `boundary`(单调逼近参数边界)或叠加后 keep 缩水, 被贪心叠加拒绝——
它们是样本缩水/窄 regime 窗口, 不是稳健平台:

- dt_inst_net: dd_off(boundary), de_risk(boundary), vol_target(boundary), vol_band(boundary), own_vol_target(maxDD +0.236), own_dd_off(boundary), own_ma(boundary), ema_filter(boundary), state_switch(boundary), shrink_kelly(boundary)

## 多因子交集平台区(落实 regime 铁律)


## 观察期纪律

- 本报告是**观察层配置**(非实盘): 叠加层在纸面观察 1-3 月, 确认与回测一致才可进执行轨。
- 三分类读法: `plateau`=参数不敏感(安全, 可跨 regime); `peak`=窄尖峰(regime 敏感, 观察期
  重点盯它是否随 regime 翻转); `boundary`=最优在参数边界(单调逼近, 警惕样本缩水陷阱, 看 keep)。
- 铁律: 数学干预是放大器不是发生器; 只接受结构性因子(如 dt_inst_net)的稳健平台提升。

关联 [[finagent-param-tuning-round2]] [[finagent-module-factor-grid]] [[finagent-regime-dependence-verdict]] [[finagent-pbo-cpcv-gate]]。

图: `docs/plots/param_tuner_{curves,stack_curves,attribution}.png`。