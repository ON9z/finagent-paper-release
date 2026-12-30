# 因子 33 清单 + 翻号口径澄清（2026-09-16 实测）

> 承接「44→33」核查：`factor_library.FACTORS` = **33 原子**（实测），`factor_registry` = 35（33+2 wired）。
> 「44」的确切算法已不可考（对话压缩丢失），但 33+11(jsonl)、35+9(NW-t重跑)、33+6+5 都能凑出 44。
> 结论不变：**33 原子是唯一可信的「因子数」，11/6/9 是三个独立层，不该混入。**

## 一、33 因子清单（实测）

`direction` 从 `scripts/reverify_nw_t.DIRECTION` 取；`state` 从 `factor_registry` 表取；`?`=direction 未登记。

| factor | direction | state | unit | inputs | available_since | params_default |
|---|---|---|---|---|---|---|
| ret | high | dead | ratio | close | 2016-01-04 | days=5 |
| rel_ret | high | dead | ratio | close | 2016-01-04 | days=10 |
| sector_ret | **?** | dead | ratio | close,industry | 2016-01-04 | days=20 |
| sector_rel_ret | **?** | dead | ratio | close,industry | 2016-01-04 | days=10 |
| turnover_avg | high | dead | percent | turnover | 2016-01-04 | days=5 |
| turnover_zscore | low | dead | zscore | turnover | 2016-01-04 | days=20 |
| vol_ratio | high | dead | ratio | volume | 2016-01-04 | days=5 |
| close_pos | high | dead | ratio | close,high,low | 2016-01-04 | days=20 |
| ret_vol | high | dead | ratio | close,change_pct | 2016-01-04 | days=20 |
| gap | low | dead | ratio | open,pre_close | 2016-01-04 | — |
| pe_ttm | low | dead | multiple | pe_ttm | 2016-01-04 | — |
| pb | low | dead | multiple | pb | 2016-01-04 | — |
| size | low | **observing** | 万元 | total_mv | 2016-01-04 | — |
| ps_ttm | low | dead | multiple | ps_ttm | 2025-08-01 | — |
| pcf_ncf | low | dead | multiple | pcf_ncf | 2025-08-01 | — |
| dt_inst_net | high | **observing** | ratio | inst_net,amount | 2016-01-04 | days=10 |
| insider_net | high | **observing** | percent | insider_net | 2016-01-04 | days=20 |
| block_premium | **?** | dead | percent | block_wp,block_amt | 2016-01-04 | days=10 |
| block_inst_net | **?** | dead | ratio | block_inst_net,amount | 2016-01-04 | days=10 |
| main_net_flow | high | dead | percent | main_net | 2016-01-04 | days=5 |
| super_large_flow | high | dead | percent | super_large | 2016-01-04 | days=5 |
| roe | high | dead | percent | roe_avg | 2016-04-30 | — |
| roa | high | dead | percent | roa | 2016-04-30 | — |
| net_margin | high | dead | percent | net_margin | 2016-04-30 | — |
| revenue_growth | high | dead | percent | revenue_growth | 2016-04-30 | — |
| profit_growth | high | dead | percent | profit_growth | 2016-04-30 | — |
| debt_to_asset | low | dead | percent | debt_to_asset | 2016-04-30 | — |
| analyst_rating | low | dead | score | analyst_score | 2016-01-04 | — |
| analyst_upside | high | **observing** | ratio | analyst_tp,close_nom | 2016-01-04 | — |
| rating_upgrade | high | dead | count | upgrade | 2016-01-04 | days=5 |
| moneyflow_surge | high | dead | zscore | main_net | 2016-01-04 | days=20 |
| smart_analyst | high | **observing** | mixed | inst_net,amount,analyst_score | 2016-01-04 | days=10 |
| holder_change | **?** | dead | ratio | holder_change | 2016-01-04 | — |

- 状态：dead=28 / observing=5 / wired=2(不在 FACTORS，是信号源) / live=0。
- **5 个 direction 未登记**（sector_ret / sector_rel_ret / block_premium / block_inst_net / holder_change）——它们是
  `reverify_nw_t.DIRECTION`（09-07）之后新增的因子，需从 description 补 direction 才可重跑。
- **horizon 无固定值**：`params_default` 是因子参数（days），不是持有期。持有期统一 h=5/10/20 三档（压力测试 h=20）。

## 二、口径澄清（三口径正交，V4.1flash 修订版都未澄清）

「翻号」有三个正交口径，两个现有脚本 + 一个已验的历史：

| 口径 | 脚本 | 翻号定义 | 已跑 |
|---|---|---|---|
| NW-t | `reverify_nw_t.py` | 旧裸 t 显著→新 NW t 不显著 | 9 条(live 3×3) |
| 0.7 split | `reverify_split_0.7.py` | 0.6→0.7 迁移死→活 | 10 条(5 obs+5 边缘死) |
| **成本** | (#59/#61) | 成本高估→修正翻号 | 42 条 F1，09-05 已验 |

**关键**：用户关切「成本模型系统性改动」对应的翻号是**成本口径**，而 V4.1flash 建议读的两脚本是 NW-t/0.7 split
口径，都不是成本口径。成本口径 09-05 已验过一轮（factor_library description 里大量「【09-05 成本模型修正后重验】」）。

## 三、边际因子识别（用户判据：净超额∈[-0.5%,0.5%] 或 |净超额t|∈[1.5,2.5]）

基于 `_split07_rerun_results.jsonl`（10 因子，h=20，0.7 split）实测。**字段澄清**：每因子 4 个指标
`test_excess`(扣费前超额)/`test_excess_t`(扣费前t)/`test_net`(扣费后净超额)/`test_net_t`(扣费后t)。
判据里的「净超额」= `test_net`，「t」= `test_net_t`（扣费后 t——决定 verdict 的是它，非扣费前）。

| 因子 | 净超额(test_net) | 净超额t(test_net_t) | 边际? |
|---|---|---|---|
| dt_inst_net | +0.695% | 1.499 | ❌ (t 1.499<1.5 且净超额 0.695>0.5, 双侧超) |
| size | +1.815% | 1.915 | ✅ (t∈[1.5,2.5]) |
| analyst_upside | +0.635% | 1.411 | ❌ (t 1.411<1.5 且净超额 0.635>0.5) |
| insider_net | -0.061% | -0.151 | ✅ (净超额∈[-0.5,0.5]) |
| smart_analyst | +0.676% | 1.535 | ✅ (t∈[1.5,2.5]) |
| pe_ttm | -0.233% | -0.402 | ✅ (净超额∈[-0.5,0.5]) |
| pb | -0.299% | -0.613 | ✅ (净超额∈[-0.5,0.5]) |
| rating_upgrade | +0.651% | 0.654 | ❌ (超边界) |
| debt_to_asset | -0.205% | -1.053 | ✅ (净超额∈[-0.5,0.5]) |
| sector_rel_ret | -1.395% | -2.971 | ❌ (负显著) |

**6 个边际因子**（size/insider_net/smart_analyst/pe_ttm/pb/debt_to_asset）。
⚠ 之前误报 8 个——错用 `test_excess_t`(扣费前t) 冒充「NW-t」，把 dt_inst_net(t_net=1.499)/
analyst_upside(t_net=1.411) 误判进边际；扣费后 t 双双 <1.5 掉出。

## 四、重跑范围最终判断（+5bp 算术近似，非真实成本重跑）

- 边际因子 = **6 个**（§三），全部已跑 0.7 split（0 翻号，这是 split 口径）。
- **+5bp 算术近似**（BASE_COST_PRE−BASE_COST=0.05%，2023-08 前印花税分档，均匀平移）：6 边际因子
  净超额全部 |net| ≥ 6.1bp（最近 insider_net −6.1bp 且已负），+5bp 后 **0/6 翻号**。⚠ **算术近似非
  实测**：t=mean/SE 非线性、ILLIQ 项 per-stock（低流动性实际更高）、每日成本差异均未算；真实成本重跑
  待 #362 后补（#366 一并重跑 23 dead）。
- **结论修正**：「重跑冗余」不再借 split 口径 0 翻号论证，而是**+5bp 算术近似 0 翻号**。但 +5bp
  只是分档修正量级；若未来成本模型再大改（如 ±2×），需重跑成本口径（#308 已挂）。
- 真正缺的不是「重跑」，而是：
  1. **三维 A/B/C diff 机制**（现有脚本只测 A=verdict 翻转，未测 B=符号/C=显著性）。
  2. **#357 桥接**（jsonl→表结构性修复，已完成）。

## 五、P0 剩余项

- [ ] B/C 非零规则写死（见 `docs/factor-flip-abc-rules.md`）
- [ ] A 的 NARROW→FAIL 扩展（成本上调场景，前瞻）
- [ ] #357 迁移方案（jsonl→factor_hypotheses，含字段映射+枚举统一）
- [ ] 补 5 个 direction 未登记因子
