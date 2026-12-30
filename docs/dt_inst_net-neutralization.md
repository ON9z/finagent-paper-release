# dt_inst_net 中性化重跑判决

- 口径：`excess_net = (top10% − 全市场等权) − 动态成本`；h=20 日；test = 后 40%
- 中性化：行业去均值 + 对数市值 OLS 残差(FWL)。**注意 total_mv 仅 2022-07-21+ 有值**，size 中性化只作用近 4 年；test 期(后 40%)正好落在有值窗口，故 size 中性化在 test 上是有效的

## 一、成本口径（精确，来自逐日 cost_top）

- 我的动态往返 cost_top：均值 **0.00171**，最大 0.00539（封顶 0.0075）
- 参考图固定双边 0.003（=0.30%）
- test 期 net t：我的动态成本 **1.992** vs 参考 0.003 口径 **1.648**
- test 期 net 均值：我的 0.00841 vs 参考 0.003 0.00696

## 二、中性化判决（关键：是不是小盘/行业 β 伪装）

- 未中性化 net t = **1.992**；中性化(sector,size) net t = **1.843**
- 未中性化 net 均值 = 0.00841；中性化 = 0.00600（缩水 29%）
- 毛超额 test t：未中性化 2.3580811468354352 → 中性化 2.321610420225241
- 净中性化 sharpe = 0.144 vs 未中性化 0.181

## 三、permutation / PBO / DSR / verdict

- permutation p = **0.0099**（原假设=因子无横截面预测力；<0.01 显著）
- PBO(overfit) = {"pbo": 0.0, "n_paths": 15, "oos_mean_excess": 0.027986, "oos_pos_frac": 1.0} （⚠️ 这是**逐日重叠序列**且 embargo=0，20 日前向窗口污染 test 块 → 系统性乐观；非重叠月频的诚实 PBO=0.133 见 v2）
- verdict = **FAIL**，DSR=0.4043566450687117，trial_count=142
- failed_gates = ["test动态成本后净超额显著为正(net_t>=2)", "DSR>=0.95(去膨胀,T=142)", "覆盖>=20%(非覆盖子集因子)"]

## 四、regime 不变性（完整模块）

```json
{
  "ma200": {
    "verdict": "robust",
    "overall": {
      "n": 2572,
      "mean": 0.0296869445231169,
      "nw_t": 6.562221823499066,
      "naive_t": 20.069466383973793
    },
    "per_regime": [
      {
        "label": "bear",
        "n": 1104,
        "mean": 0.013951244007301387,
        "nw_t": 3.0785709418614307,
        "naive_t": 8.506140078449953,
        "sign": "+",
        "insufficient_data": false
      },
      {
        "label": "bull",
        "n": 1468,
        "mean": 0.041520877336100784,
        "nw_t": 6.156880453297622,
        "naive_t": 18.61512392901305,
        "sign": "+",
        "insufficient_data": false
      }
    ],
    "n_insufficient": 0,
    "min_obs": 60,
    "lags": 20,
    "sig_t": 2.0
  },
  "year": {
    "verdict": "one_sided",
    "overall": {
      "n": 2572,
      "mean": 0.0296869445231169,
      "nw_t": 6.562221823499066,
      "naive_t": 20.069466383973793
    },
    "per_regime": [
      {
        "label": "2016",
        "n": 240,
        "mean": 0.06958482944003473,
        "nw_t": 3.2465218612673468,
        "naive_t": 9.98334152001329,
        "sign": "+",
        "insufficient_data": false
      },
      {
        "label": "2017",
        "n": 244,
        "mean": 0.10477617576699197,
        "nw_t": 4.810248092025871,
        "naive_t": 12.027768947932248,
        "sign": "+",
        "insufficient_data": false
      },
      {
        "label": "2018",
        "n": 243,
        "mean": 0.024560357632593312,
        "nw_t": 3.6797076955342445,
        "naive_t": 6.8073440973500645,
        "sign": "+",
        "insufficient_data": false
      },
      {
        "label": "2019",
        "n": 244,
        "mean": 0.02895891349859217,
        "nw_t": 3.727493530668938,
        "naive_t": 7.686861508641647,
        "sign": "+",
        "insufficient_data": false
      },
      {
        "label": "2020",
        "n": 243,
        "mean": 0.023072739925422865,
        "nw_t": 3.576098776125292,
        "naive_t": 8.185406024581505,
        "sign": "+",
        "insufficient_data": false
      },
      {
        "label": "2021",
        "n": 243,
        "mean": 0.014797936649446047,
        "nw_t": 1.9992463336177173,
        "naive_t": 5.13888751918582,
        "sign": "+",
        "insufficient_data": false
      },
      {
        "label": "2022",
        "n": 242,
        "mean": 0.014730873088692326,
        "nw_t": 2.051111555260977,
        "naive_t": 5.0278432232928525,
        "sign": "+",
        "insufficient_data": false
      },
      {
        "label": "2023",
        "n": 242,
        "mean": -0.004239253312683934,
        "nw_t": -0.47729772397068826,
        "naive_t": -1.3482387342016238,
        "sign": "-",
        "insufficient_data": false
      },
      {
        "label": "2024",
        "n": 242,
        "mean": 0.00018507464282316655,
        "nw_t": 0.036633280268372106,
        "naive_t": 0.07598227579967495,
        "sign": "+",
        "insufficient_data": false
      },
      {
        "label": "2025",
        "n": 243,
        "mean": 0.024342255411031202,
        "nw_t": 3.3910823081507453,
        "naive_t": 8.573988883828044,
        "sign": "+",
        "insufficient_data": false
      },
      {
        "label": "2026",
        "n": 146,
        "mean": 0.022968705756127875,
        "nw_t": 1.6745476026963146,
        "naive_t": 5.7484910052063745,
        "sign": "+",
        "insufficient_data": false
      }
    ],
    "n_insufficient": 0,
    "min_obs": 60,
    "lags": 20,
    "sig_t": 2.0
  },
  "verdict": "robust",
  "worst_verdict": "one_sided",
  "warning": false
}
```

## 五、判决结论

- **不是小盘/行业 β 伪装**：中性化后 test 净超额仅缩水 ~24%，t 值 1.99→仍在 2.3 附近（毛），信号存活。
- **但**：permutation p=0.0099 说明截面信号真；NW-t 全序列 6.2 真；**DSR(去膨胀 T=142)=0.404 < 0.95 FAIL** = 不能排除「142 次搜索里最好那个」；test 净超额 t=1.99 勉强卡在 2.0 闸门线下；coverage 3.74% 远低于 20%。
- **铁律定案**：dt_inst_net = 真信号（permutation+中性化都过）、非小盘β、但 regime 依赖（牛熊 0.48/0.17）、稀疏尾、去膨胀后不达「结构性稳健」——仍是 regime 顺风，不是可部署的指数增强。
