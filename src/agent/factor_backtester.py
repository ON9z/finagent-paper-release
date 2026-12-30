"""因子回测器 — 把一条「因子假设」(单因子或组合) 变成诚实的历史回测指标。

输入(一条假设): 因子名+参数(或组合分量+权重) + 方向(做多高值/低值) + 选股比例 + 持有期。
输出: 超额收益/IC/IC_IR/t值/胜率/样本量, 按 train(前70%)/test(后30%) 分列,
      另附: 子区间稳定性 + 置换检验 p 值(组合还附 vs_best_single 增量)。

数据口径铁律(Phase 2 P0): 收盘后信号(t日收盘算因子) → 次日开盘执行(t+1 open 入场),
      持有到 t+h 收盘出场。组合路径复用同一口径。

护栏(对应 [[finagent-event-driven-dead-20260829]] 的反过拟合铁律 + 数据三假alpha):
  1. 时点宇宙: 只算当时可交易的 A 股(剔 ETF/基金 5%/1% 前缀), 退市票按 delist_date 剔除。
  2. 数据覆盖: 因子 available_since 之前的区间不计算(否则 turnover=0 伪影)。
  3. 可执行性: 入场日(next open)若涨停(板别感知)则剔除——买不进的一字/封死涨停不算收益。
  4. 交易日对齐: 前向收益按全局交易日历, 不用 raw shift(停牌断档会错位)。
  5. 无泄露: 因子计算只用过去(因果, 见 factor_library); 横截面 rank 只在自己当日。
  6. 出场可执行(缺陷3a): 出场日跌停(一字/收盘跌停)无法卖出 → 顺延到首个可卖日收盘, 不再假设能卖。
  7. 动态摩擦(缺陷3b+F1): 成交额分层往返成本(小成交额股成本更高), 成本闸门=动态成本后净超额显著为正(net t>=2)。
  8. train/test 时间切分 + IC_IR/t 值 + 子区间稳定性 + 置换检验(防过拟合/多重检验)。
  9. 覆盖率哨兵: 逐日「可交易宇宙中因子值非空占比」平均 < 20% = 覆盖子集因子, 判决降级(不冒充全宇宙 alpha)。
 10. 缺失机制审计(#1): 覆盖子集是否系统性偏倚(市值/行业/ST)按日审计, 偏倚即降级(gate 9)。
     中性化(#2): 可选 neutralize='sector,size' 报行业/市值中性化后风险调整 alpha(报告项, 不硬改判决)。
 11. 数据契约预检(#3): 回测前核对「声明的数据不变量」(时点宇宙/价格健全/因子有限),
     任一违反=数据bug硬闸降级(gate 10)。只查声明规则, 未声明缺陷(覆盖/缺失机制)由 gate8/9 兜底。

口径: 入场=信号日 t 的下一个交易日开盘价 open[t+1](T+1 现实), 出场=第 t+h 交易日收盘 close[t+h]。
      fwd_ret = close[t+h]/open[t+1] - 1。基准=当日全市场等权均值 fwd_ret(等权市场组合)。

⚠️ 数据本体严格 · 前向收益对齐契约(铁律, 勿破):
      excess / excess_net[t] 是「按建仓日 t 索引的**前向 h 日**收益」, 收益在窗口 [t+1, t+h] 才实现,
      在 t 时点**尚未发生**。任何把它当时间序列消费的下游(滚动均值/方差/kelly/回撤/权重), 必须
      用 net.shift(h) 对齐(shift(h) 后 net[t-h] 的窗口 [t-h+1, t] 恰在 t 收盘走完=真已实现)。
      用 .shift(1) 是 look-ahead(偷看 net[t-1]..net[t-1], 其实现在 t-1+h)。参考 param_tuner._prep_inputs。
"""

from __future__ import annotations

import json
import math
import os
import sqlite3
import sys
import time
import logging
from datetime import date

import numpy as np
import pandas as pd

from src.agent import factor_library as fl
from src.agent import finance_pit_factors
from src.agent import regime_invariance as ri
from src.agent import backtest_overfit as bo
from src.analysis.limit_up import limit_pct
from src.utils.st_filter import (  # ⭐ 总账 #201：ST 判定单一事实源
    LIMITED_PIT, LIMITED_PIT_NOTE, is_st_name,
)

logger = logging.getLogger(__name__)

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# 双边摩擦(往返一次): 印花税 0.05% 卖(2023-08 后, 此前 0.1%) + 佣金 ~0.025%*2=0.05% + 过户费 ~0.002%
# → 单次往返 ≈ 0.10%(现)/0.15%(2023 前)。取 0.15% 覆盖全回测期(2016-2023 印花税 0.1% 更高)。
ROUNDTRIP_COST = 0.0015

# ── 缺陷3b: 成交额分层动态成本(Amihud 2002 非流动性 + 中国 size 解释 45-65% 流动性溢价 NAJEF 2020) ──
# 小成交额(小市值)股票真实往返成本远高于大盘股。模型:
#   cost_i = base_cost(date) + ILLIQ_COST * median_amount_day / amount_i, 封顶 COST_CAP
# base_cost 按印花税时段分档(#60, 09-16): 2023-08-28 前印花税 0.1%(卖)→往返≈0.15%; 之后减半 0.05%→≈0.10%。
# 旧 BASE=0.001 统一套全期, 对 2016-2023(~70%样本)低估 ~5bp。ILLIQ=0.001(中位成交额 +0.10% 冲击 → 往返~0.20%),
# 极端微盘封顶 0.75%。
# 09-05 修正: 原 BASE=0.002/ILLIQ=0.002/CAP=0.015 是注释算术(≈0.10%)与实际常量(0.2%)对不上的 bug,
# 且把印花税按高估口径误算 → 系统性高估 ~2×。按真实 A 股费用(印花税 0.05% 卖单边)重校。
# 09-16 修正: 印花税 0.1%→0.05% 是 2023-08-28 时点减半, 非全期 0.05%; BASE 改时段分档(见 STAMP_DUTY_CUTOFF)。
STAMP_DUTY_CUTOFF = "2023-08-28"  # 印花税减半时点(财政部 2023-08-27 公告, 28 起 0.1%→0.05%)
BASE_COST = 0.001                 # 2023-08-28 后往返底价(印花税 0.05%+佣金 0.05%+过户费≈0.10%)
BASE_COST_PRE = 0.0015            # 2023-08-28 前往返底价(印花税 0.1%+佣金 0.05%+过户费≈0.15%)
ILLIQ_COST = 0.001
COST_CAP = 0.0075


# ══════════════════════════════════════════════════════════════════════════
# 成本/中性化**口径签名**（单一事实源）—— 修 #107
# ══════════════════════════════════════════════════════════════════════════
# 判据: **凡改变 `excess_net` 数值的输入, 都必须进签名**。否则缓存键/断点续跑
#   会把「旧口径算出来的结果」当成「新口径的结果」直接复用 = 静默 stale。
#
# 修前是**两份各自漂移的不完整签名**(09-17 复核订正③实测):
#   · `param_tuner._recipe_suffix()`    含 5 项, **漏** BASE_COST_PRE / STAMP_DUTY_CUTOFF
#     ⇒ 改印花税分档后 npz 缓存**不失效**, 继续供旧成本的 excess_net。
#   · `reverify_nw_t._caliber_key()`    含 6 项, **漏** ROUNDTRIP_COST / DEFAULT_NEUTRALIZE
#     / dynamic_cost / cost_scale（其 docstring 自认「#366 已知边界」）。
#   · `reverify_split_0.7._caliber_key()` 自述「与 reverify_nw_t 同构」⇒ 同漏。
#
# 曾经的教训形状(`work-style-flip-same-caliber`): 两个消费者各自复制一份判据 ⇒ 必然漂移。
# 本函数是那个「一份判据」。
COST_CALIBER_FIELDS = (
    "BASE_COST_PRE", "BASE_COST", "STAMP_DUTY_CUTOFF",
    "ILLIQ_COST", "COST_CAP", "ROUNDTRIP_COST",
    "DEFAULT_NEUTRALIZE", "SPLIT_TUNE",
)


def cost_caliber_signature(dynamic_cost: bool = True,
                           cost_scale: float = 1.0) -> tuple:
    """当前成本/中性化口径的**权威签名**（有序 tuple）。

    `dynamic_cost=False` 时 `excess_net` 走 `ROUNDTRIP_COST` 静态成本（见 `_backtest_series`），
    `cost_scale` 是同乘系数（#260 敏感性重判）⇒ 两者都**改变数值**, 必须进签名。
    这两个是**每次调用的参数**而非常量, 所以由调用方传进来（默认值 = 全仓现行用法）。

    任何缓存键 / 断点续跑签名**都必须**用它, 不许再各写一份。
    """
    return tuple(getattr(_this_module(), k) for k in COST_CALIBER_FIELDS) + (
        bool(dynamic_cost), float(cost_scale))


def cost_caliber_hash(dynamic_cost: bool = True, cost_scale: float = 1.0) -> str:
    """签名的短哈希(8 hex) —— 供 npz 之类的**缓存键**使用。"""
    import hashlib
    canon = "|".join(str(x) for x in cost_caliber_signature(dynamic_cost, cost_scale))
    return hashlib.sha256(canon.encode()).hexdigest()[:8]


def _this_module():
    import sys
    return sys.modules[__name__]

# ── 覆盖率哨兵(rule.doc 缺陷5: 人审只看逻辑不看数据量) ──
# 横截面覆盖率 = 每个交易日「可交易宇宙中因子值非空」的占比(逐日再平均)。
# 覆盖 < 20% = 覆盖子集因子(如研报目标价只覆盖大盘/特定行业), 其 PASS 只在子集内成立,
# 不可外推到全宇宙, 必须降级/标注, 否则会拿「覆盖子集内相对超额」冒充全宇宙 alpha。
COVERAGE_MIN = 0.20

# ── 盲区①稀疏窄通道: 覆盖 3%~20% 且覆盖子集无偏、容量够、其余闸门全过 → NARROW(非 FAIL)。
# 稀疏信号(如机构净流入只覆盖大盘流动性好的子集)的 alpha 在子集内可能成立, 只是不可外推
# 全市场 —— 窄通道是给「稀疏但结构过硬的信号」留的机制, 不是降门槛。
#
# ⚠ 0.05 → 0.03（2026-09-24 用户裁决）—— **依据与边界必须一并读**：
#   · **5% 从来【没有标定过】**（`docs/decision-coverage-floor-20260919.md:23` 逐字
#     「地板定在 5% 是从未标定过的」· `:249` 同）⇒ 它是**任意切点**。
#   · **3% 也【不是统计推导】** —— 它由**实测反推**：`smart_analyst high h=5` 覆盖率 **3.0818%**
#     （差 0.08pp）· 净 **t_nw=2.292** · DSR 过 · gate9/11 过 · **唯一失败门=覆盖率**。
#     经验基础 = **净 t_nw 与 DSR**，⛔ 不是统计公式。
#   · 决定前的标定依据 = **全 33 因子覆盖率分布**（同页 §3d 实测）⇒ **5%→3% 多放行 2 个因子的覆盖**
#     （`dt_inst_net` 3.83% / `smart_analyst` 3.08%），**不减任何对象**；⚠ 其中真翻成 NARROW 的见 §3d。
#   · 3% **与代码既有告警带的下界一致**（曾为 `0.03`，见下方 `_COVERAGE_REREVIEW_*`）⇒ 内部一致。
#   ⚠⚠ **审查条款（到期必须重评，⛔ 不许静默固化）**：有效期至 **2027-03-31**，或
#     **下一个 NARROW 因子通过时间门禁**，**先到者**；⚠ 且若 **3–5% 区间无第二个显著因子**出现，
#     **同样重评**。
#   ⚠ **不成立意味着什么**：若 `smart_analyst h5` 被**前向影子 / 时间门禁证伪**，本地板的**经验基础
#     即消失** ⇒ **退回 5% 或重新标定**（⛔ 不是"已经改了所以保留 3%"）。
#   ⚠ **下界仍在**：**< 2.5% 的显著因子照样被卡** —— 本地板只放到 3%，不是取消。
COVERAGE_SPARSE_MIN = 0.03

# ── 三段切分(时间顺序, 防伪 OOS) ───────────────────────────────────────────
# 单一事实源: 全系统三处切分共用这一套常量。本模块是基座(不 import param_tuner/constraint_judge,
# 避免循环导入), param_tuner/constraint_judge 从这里引用。
#   train    = 前 50%: param_tuner 扫参段(选参数只看这里, 防伪 OOS)
#   tune     = 50~70%: 选抗过拟合参数(PBO 在此算; 最小版本暂跳过)
#   validate = 后 30%: constraint_judge 验证段 == 本模块 _summarize_rows 的 test 段(verdict gate 读这里)
# 伪 OOS 根因: 扫参在全序列做 → 选参数时看过 validate 段 → 验证段被污染。时间顺序切分(非随机),
# rolling/shift 均向后看 → train 段内无前视。三处切分必须一致, 否则 "test" 在不同模块指不同段
# (factor_backtester 的 test 原为 0.6 后 40%, 与 constraint_judge 的 0.7 后 30% 是两套口径 → 泄漏)。
SPLIT_TRAIN = 0.50   # param_tuner 扫参段(前 50% 时间)
SPLIT_TUNE = 0.70    # train+tune / validate 边界(后 30% 验证)

# ── 容量/流动性闸门(gate 11, #4): 信号股必须够大能装下真金 ──
# 动态成本(Amihud)惩罚「小成交额→高冲击」, 但 COST_CAP=0.75% 封顶后, 成交额 ¥100万 vs ¥500万
# 的微盘股同吃 0.75% 上限 → 成本模型分辨不出「根本买不进/出不来」的尾部。容量闸门给一个硬下限:
# 选中的股票中位日成交额必须 >= ¥1000万, 否则即便扣费后净为正, 也是无法部署的微盘幻想
# (¥50万仓位 = 该股日成交额 5%, 一次买卖就推价 5%+)。amount 单位=元(实测 600519 日额 ~23亿元,
# 全宇宙 09-09 中位 ~¥8000万, 559/4099 只 < ¥1000万)。
#   ⚠⚠ 2026-10-16 18:41 订正（⛔ **未改常量值，只标注推导**）—— 上句括号里「¥50万仓位 = 该股日成交额 5%」
#   **已被本仓自己逐字判为错**：`docs/falsified-registry.md:156`(C13★) 逐字「**假设本身错**: 「¥50万仓位=
#   该股日成交额5%」把**账户总资金**当**单票金额**(实际分散几十只每只2~5万, 占1000万成交额仅 **0.25%**)」。
#   ⇒ ⚠ **本注释上面那句定量依据是错的**（配置反推：单票 ¥12,500 猎豹 / ¥33,333 鳄鱼 ⇒ 占 1000 万仅
#   **0.125% / 0.33%**，⛔ 不是 5%）。
#   ⛔ **常量值仍不得改** —— 账本 `docs/backlog-master-20260917.md:4008`(`W59`，2026-10-05) 逐字
#   「**(甲) ⛔ 不重估** … **(乙) ⛔ 不覆盖 `CAPACITY_MIN_AMOUNT`**」；其判据来源 = 外部复核
#   `docs/audit-20261005/deepseek-batch-decide-20261005.md` Q1 ①③ 逐字「**不覆盖旧常量、不改旧状态格**」
#   「**不能直接改旧状态**」。⭐ 重开条件(`W59`⑥ 逐字) = `exec_fills >= 200` 且 `slippage_bps` 非空 >= 200；
#   ⚠ 2026-10-16 18:38 只读实测 **`exec_fills = 0`** ⇒ **闸未开**。
#   ⚠ 影响面实测 = **0**：「被这道闸拦住」的因子 **0 个**（42 因子普查，`docs/decision-capacity-floor-20260922.md` §7.7）；
#   且 amihud 的 `capacity_med_amount` 四档 **1,554.9~1,879.0 万元全部过闸**（§7.6 / §7.9(d)）⇒
#   「amihud 被容量墙误杀」这句**不成立**（⛔ 别据它去改常量）。
CAPACITY_MIN_AMOUNT = 1.0e7

# #3 中性化默认跑(红队反证): 默认对每条假设做行业+市值中性化, 报风险调整后 alpha。
# 若原 PASS 在中性化后翻号/不显著, 说明 alpha 主要来自行业/市值 β 而非结构性信号。
DEFAULT_NEUTRALIZE = "sector,size"

# 置换检验: 两阶段, 只有 test |t| 超过此门槛才跑(否则直接标"未达置换门槛")
PERM_T_THRESHOLD = 1.5
# 置换次数: 100 → 1000(#217)。p 粒度 = 1/(N_PERM+1), 100 时下限 0.0099 封顶, 会误判
# 真显著因子不显著(跨因子 Bonferroni 0.05/28≈0.0018 远低于 0.0099, family_wise 会失效)。
# 1000 给到 0.001 粒度, 足以支撑 BH/Bonferroni 三档。
N_PERM = 1000
# 固定 seed(#217): np.random.permutation 无 seed → p 不可复现, family_wise 存/读的 p 是随机快照。
PERM_SEED = 20260911

# ── A6 搜索级闸门: Deflated Sharpe Ratio(DSR) + 累计候选计数 T ──────────
# 反「多重检验自欺」(Bailey & López de Prado 2014): 在同一宇宙上搜了 N 条假设后,
# 纯噪声因子也会有 E[max t] ≈ sqrt(2 ln N) 的「伪显著」极值(爬榜者最易踩的坑)。
# DSR 把观测 Sharpe 按 N 去膨胀, 只有显著高于「N 次试验的期望极值」才算真技能。
# T 持久化到磁盘跨 session 累计 —— 搜索越久, 门槛越高(诚实搜索的核心)。
# 注: 当前每个 backtest 计 1 次试验; 网格搜索的相关试验理想上应去重(留作后续)。

_TRIAL_COUNT_PATH = os.path.join(os.path.dirname(DB), "factor_trial_count.json")
_DSR_MIN_PROB = 0.95  # DSR >= 0.95 才判「真技能概率足够高」

# ── Gate 7 DSR 去膨胀的试验次数 N（09-17 修 #8）───────────────────────────────
# 原实现用 `_read_trial_count()` —— 一个**全局单调计数器**：每次 `backtest()/backtest_generated()/
# backtest_composite()` 都 +1，落盘 `factor_trial_count.json`，**只增不减**（实测已到 386）。
# 后果: 同一因子、同一口径, 判决取决于「历史上累计跑过多少次回测」而不是它自己。
# 实测 #366「统一基线」同一份文件内 **98 行有 98 个不同的 T**（286→386）→ 第 1 行与第 99 行
# 在不同多重检验阈值下判决; sr=0.55/n_eff=60 时 T=50 → DSR 0.9516(**PASS**) vs T=386 → 0.8323(FAIL)。
# **判决可仅因评测顺序翻转** —— 属 flip-rules §0/§7 的「同一口径翻转」定义，但根因是评测
# artifact 而非数据延伸。这是**判决非确定性**，比口径变化更严重。
#
# 现固定为**假设族大小**：搜索空间是「库里这些因子」，不是「历史上跑过多少次」。
# 该值必须与 `factor_library.FACTORS` 同步 —— 有回归测试守着
# （`tests/test_dsr_trial_count.py::test_constant_matches_library`），改库不改进来会挂测试。
#
# ⚠ 备选口径：若按「每格 (因子 × horizon) 都算一次搜索」，族大小 = len(FACTORS) × 3（#366 的
# 实际扫描格数）。本常量取「总因子数」；改口径只需改这一行，且必须同步重跑受影响的判决定论。
# 二者都**远小于**原漂移值 386 —— 即原实现对因子**过度惩罚**。
#
# ── 09-19 33 → 44（登记 11 个研究轨因子）───────────────────────────────────
# 触发: `factor_library.FACTORS` 33 → 44（11 个研究轨因子从库外脚本迁入并登记）。
# **这不是「口径变化」，是「修正一个一直偏低的下界」** —— 那 11 个因子早就在
# `scripts/run_researched_factors.py` 里被搜索过了，搜索行为**已发生**，33 从来就是错的。
#
# 🔬 **零翻转的实测依据（改前已验，不是事后找补）**：
#   ① **翻转窗口只有 +0.00997 宽，且与 n_obs 无关** —— 实算: 33→44 只在
#      DSR@33 ∈ [0.95, 0.959972) 内才可能翻号；DSR@33 ≥ 0.959972 的因子**无论样本量多少都不翻**。
#      （`amihud_illiq` h=60 的 DSR@33=0.968 ≥ 0.959972 ⇒ 安全；见 docs/falsified-registry.md:108）
#      ⚠⚠ **2026-09-26 订正(数字本身)**：上界的正确值是 **0.960740**(33→44 窗口宽 0.010740)，
#         ⛔ 不是 0.959972。⭐ 机制已定位: 0.959972 被 g(43)−g(33) 精确复现到 6 位小数
#         ⇒ 当时上界的 trial 数写成了 43(应为 44)。⚠ 该数仅出现在本段, 不影响任何判决。
#         ⚠ 而结论头不变: 0.968 >= 0.960740 ⇒ amihud h=60 仍**安全**(方向不受影响)。
#   ② **DSR 从不是任何已测判决的唯一失败闸门** —— `docs/evidence-20260919-p08.md:209-214` 实测:
#      #366 的 99 行里「DSR 为唯一失败闸门」的行数 = **0**，每行至少还有 1 个与 T 无关的失败闸门。
#      ⇒ DSR 取**任何值**都不改变那 99 行的最终判决（该论证与 T 的取值无关，故对 33→44 同样成立）。
#   ③ 唯一 DSR 通过的行 `smart_analyst high h=5` 的唯一失败闸门是覆盖率（也与 T 无关）⇒ 同样不翻。
#   ④ 闸名字符串嵌 T（`DSR>=0.95(去膨胀,T=N)`），但 `failed_gates` 的全部消费者都是**打印/存储/
#      传递**（factor_generator:478 存、factor_researcher:716 打、migrate_357_bridge 迁移），
#      **无一处按闸名字符串做逻辑分支** ⇒ 新旧闸名不可比不造成任何行为差异。
# ── 09-26 44 → 48（竞赛池 A13 补登 4 个因子）─────────────────────────────
# 触发: `factor_library.FACTORS` 44 → 48（`bm_ttm`/`sp_ttm`/`bm_lf`/`ev_ebit_lyr` 补登）。
# ⚠ **是不是「搜索已发生」？** 是 —— 这 4 个是**竞赛平台侧池子正在用的因子**
#   (`v_bm_ttm`/`v_sp_ttm`/`v_ev_ebit_lyr`/`v_bm_lf`)，即**平台已经对它们做过一次选择**
#   ⇒ 与 09-19 那 11 个研究轨因子同理：搜索行为已发生，44 是**偏低的下界**。
#   ⚠ 但其中 3 个与本库已有因子**同源**（`bm_ttm`≈1/`pb`、`sp_ttm`=1/`ps_ttm`、
#     `bm_lf` 与 `bm_ttm` 同属 PB 假设）⇒ ⭐ **若按「独立假设」计数，这个族大小应为 45 而非 48**。
#     ⭐⭐ **2026-09-30：用户点名授权后【已按独立假设计数】** ⇒ 本常量改为
#     `fl.independent_factor_count()`（= `len(FACTORS)` − 非独立登记数 = **45**）。
#     ⚠ 那张登记表在 `factor_library.NON_INDEPENDENT_FACTORS`，⭐ 每条都引了该因子
#     **自己的 description** 作为依据 —— ⚠ **判据是【假设同源】，⛔ 不是「重合度阈值」**：
#     照外部顾问提的「≥0.95 聚类」会把 `bm_lf`（重合度仅 **0.8261**）**漏掉** ⇒ 给出 46 ⛔ 与事实不符。
#     ⚠ DSR 的 `n_trials` 定义逐字是「同一宇宙累计搜索的**独立假设数**」⇒ ⭐ 45 才是它的正确输入。
#
# 🔬 **零翻转的实测依据（⛔ 不是照抄 09-19 的结论，是本次重算的）**：
#   ① **翻转窗口实测 = DSR@44 ∈ [0.950000, 0.953383)**，宽 **0.003383**。
#      两端都是**跑真函数**得到的（`_deflated_sharpe` 逐点扫描，⛔ 不是代数推导）：
#      上界 = Φ(Φ⁻¹(0.95) + g(48) − g(44))，其中 g(N)=(1−γ)·Φ⁻¹(1−1/N)+γ·Φ⁻¹(1−1/(N·e))。
#      ⚠ **与 `n_obs` 无关**（n_obs=20/60/240 实测上界 = 0.953383/0.953382/0.953381，同口径复现）。
#   ② **记录在案的行里 0 行落在窗口内** —— 两条独立通路：
#      (a) `scripts/_reverify_after_20260919.json` 全 42 行：窗口内 **0** 行；
#          「DSR 是**唯一**失败闸门」的行也是 **0**；该表 DSR 最大值 **0.810033**（远低于 0.95）。
#      (b) 全仓 `scripts/**`+`docs/**` 的 json 扫一遍（93 个文件、88 个 DSR 数值）：
#          窗口内 **0** 个；>=0.9 的只有一个值 **0.9594**（> 上界 ⇒ 不会翻）。
#      ⚠ **范围限制（照实记）**：只覆盖 **JSON 产物**；写在 `.md` 正文/日志里的 DSR 值**未纳入**。
#   ③ 结构上限：翻号必须同时满足「DSR@44 落在 0.0034 宽的窗口内」**且**「DSR 是唯一失败闸门」
#      ⇒ 即使 (a)(b) 有遗漏，任何其它闸门失败的行**都不可能**因本改动翻号。
#
# ⚠⚠ **顺带订正上文 ①（09-19 那行）的一个数**：它写「上界 = 0.959972」，
#   而按同一函数实测该值应为 **0.960740**（33→44 窗口宽 0.010740）。⭐ **机制已定位（非猜测）**：
#   `0.959972` 被 `g(43) − g(33)` **精确复现到 6 位小数** ⇒ 当时把上界的 trial 数写成了 **43**
#   （应为 44）。⚠ 该数**只出现在本注释那一处**（全仓 grep `0.959972` 仅两行命中，均在本段），
#   ⛔ 故不影响任何判决，本轮只订正数字本身、保留原文。
# ── 2026-10-31 冻结为字面量（用户裁决「DSR 的 n_trials 冻结为批次常量」）─────────────
# ⛔ **不要再改回 `fl.independent_factor_count()`**。
#
# **病因（实测，⛔ 不是推断）**：它原先是 `fl.independent_factor_count()` —— 一个**活值**，
#   库一长它就跟着动，而**没有任何人裁决过**：
#     · 2026-10-18 00:31 的 as-of 记录（`docs/dsr-trials-asof.jsonl`）：**T=45**，48 因子 / 3 非独立；
#     · 2026-10-31 14:3x 本机 3.11.9 实测：`independent_factor_count()` = **56**，**61 因子 / 5 非独立**。
#   ⇒ 同一个因子、同一份数据，10-18 跑出的 `T=45` 与 10-31 跑出的 `T=56` **判决不可比**，
#     而两个数都是「对的」—— 这就是不可复现：**口径自己在动**。
#   ⚠ 本仓自己的规则早就写着（`docs/dsr-trials-asof.jsonl` 的 `note` 逐字）：
#     「判决件里的 `T=` 应与同年本条一致，否则该判决件是跨口径的」—— 而 10-18 至今的
#     任何一次运行都在**违反它**（同年两值）。
#
# **为什么钉 56 而⛔ 不是回到记录里的 45**：56 是**今天代码实际在用的值** ⇒ 本改动
#   **零判决变化**（今天跑，改前改后都是 T=56）；而改成 45 会**放松**膨胀惩罚
#   （T 越小 DSR 越高）= 把 FAIL 往 PASS 方向推，那是一个**需要独立证据**的方向，⛔ 不能顺带做。
#   ⭐ 口径事件本身已按 `scripts/record_dsr_trials_asof.py --force` 追加一条 2026 记录（T=56）。
#
# **迁移规则（谁要动这个数，照这做）**：
#   ① ⚠ **先改本行，再跑** `python -X utf8 scripts/record_dsr_trials_asof.py --force`。
#      ⛔ **顺序不能反** —— 记录器的 `snapshot()` 逐字是 `"T": int(fb.DSR_N_TRIALS)`（`:56`），
#      它**读的就是本行**。先记录后改 ⇒ 记录里写的是**旧值**，且会把
#      `test_frozen_constant_matches_current_year_record` 弄**红**。
#      （2026-10-31 订正：旧版 ① 写的是反的，见 `fn4-backtest-ntrials-prereg-20261031.md` §8）
#   ② `tests/test_dsr_trial_count.py::test_frozen_constant_matches_current_year_record` 会
#      **红着提醒**（当前年无记录 / 常量与该年最新记录不等）；
#   ③ 改这一行必须在台账记「为什么这次该动」—— ⛔ 不许让库的增长替你做这个决定。
#   ⚠ **本规则只能防「改了常量没重记」**，⛔ 抓不到「库长了但没人重估」——
#      记录里的 `T` 是常量的回声。要抓后者得看记录里的 `independent_factor_count` 字段。
DSR_N_TRIALS = 61   # 冻结字面量 = 2026-10-31 第二条 as-of 记录；= 56(库内独立) + 5(FN-4 的 k_ind)
# ⛔ **`61` 在这里与 `len(FACTORS)=61` 是【巧合】，⛔ 不是恒等式** —— 库内独立数仍是 56
#    （`61 因子 − 5 非独立`）。谁拿本常量去除以「库里 61 个因子」，都会算出「登记表是空的」这个**错误结论**。
# ⚠ 口径变更依据：`docs/audit-20261031/fn4-backtest-ntrials-prereg-20261031.md` §3 步骤 1（新 T = 56 + k_ind）
#    + `docs/audit-20261031/fn4-ntrials-classification-20261031.md` §4（k_ind = 5：8 非独立 / 3 独立 / 2 判不了按独立计）。
#    方向：抬 T ⇒ 只收紧（B(56)=2.319407 → B(61)=2.351516，+1.3844%）。


def _read_trial_count() -> int:
    try:
        with open(_TRIAL_COUNT_PATH, "r", encoding="utf-8") as f:
            return int(json.load(f).get("trial_count", 0))
    except (FileNotFoundError, ValueError, OSError):
        return 0


def _increment_trial_count() -> int:
    n = _read_trial_count() + 1
    try:
        os.makedirs(os.path.dirname(_TRIAL_COUNT_PATH), exist_ok=True)
        with open(_TRIAL_COUNT_PATH, "w", encoding="utf-8") as f:
            json.dump({"trial_count": n}, f)
    except OSError:
        pass
    return n


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _norm_ppf(p: float) -> float:
    """标准正态分位数(反 CDF)。Acklam 算法, 自包含无 scipy, 精度 ~1e-9。"""
    # 系数(Peter Acklam, 1999)
    a = [-3.969683028665376e+01, 2.209460984245205e+02,
         -2.759285104469687e+02, 1.383577518672690e+02,
         -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02,
         -1.556989798598866e+02, 6.680131188771972e+01,
         -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01,
         -2.400758277161838e+00, -2.549732539343734e+00,
         4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01,
         2.445134137142996e+00, 3.754408661907416e+00]
    plow, phigh = 0.02425, 0.97575
    if p <= 0.0:
        return -8.0
    if p >= 1.0:
        return 8.0
    if p < plow:  # 下尾
        q = math.sqrt(-2.0 * math.log(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
               ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0)
    if p <= phigh:  # 中央区
        q = p - 0.5
        r = q * q
        return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / \
               (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1.0)
    q = math.sqrt(-2.0 * math.log(1.0 - p))  # 上尾
    return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
            ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0)


def _deflated_sharpe(sr: float, n_obs: int, skew: float | None, kurt: float | None,
                     n_trials: int, sr_benchmark: float = 0.0) -> float | None:
    """Deflated Sharpe Ratio(Bailey & López de Prado 2014, eq 8)。

    sr: 每期(per-horizon)Sharpe = 均值/标准差。n_obs = 观测数(下注次数)。
    skew/kurt: 超额序列的第三/第四标准化矩(正态 skew=0, kurt=3)。
    n_trials: 同一宇宙累计搜索的独立假设数(>=1, 越大期望极值越高 → 门槛越严)。
    返回 P(true SR > benchmark) ∈ [0,1]; 数据不足返回 None(判 FAIL)。
    """
    if n_obs < 2 or n_trials < 1 or sr is None or skew is None or kurt is None:
        return None
    sr_var = (1.0 - skew * sr + (kurt - 1.0) / 4.0 * sr ** 2) / (n_obs - 1.0)
    if sr_var <= 0:
        return None
    if n_trials <= 1:
        expected_max = sr_benchmark  # 首次试验无多重检验膨胀
    else:
        emc = 0.5772156649015329  # Euler-Mascheroni 常数
        expected_max = sr_benchmark + math.sqrt(sr_var) * (
            (1.0 - emc) * _norm_ppf(1.0 - 1.0 / n_trials)
            + emc * _norm_ppf(1.0 - 1.0 / (n_trials * math.e))
        )
    return _norm_cdf((sr - expected_max) / math.sqrt(sr_var))


def _asof_join_fundamental(df: pd.DataFrame, fund: pd.DataFrame) -> pd.DataFrame:
    """季频基本面 as-of join(点-in-time): 每 (code,date) 取 avail_date ≤ date 的最新报告指标。

    pandas 3.0 的 merge_asof(by=) 要求 on 列全局单调(跨 code 不满足) → 手动按 code searchsorted。
    fund 列 = code, report_date, avail_date, 及指标; df 需有 date(str YYYY-MM-DD)。
    """
    num_cols = [c for c in fund.columns if c not in ("code", "report_date", "avail_date")]
    if not num_cols:
        return df
    # 预分组: code -> 按 avail_date 升序的报告组
    fg_map = {c: g.sort_values("avail_date") for c, g in fund.groupby("code", sort=False)}
    int_date = df["date"].str.replace("-", "").astype(int).to_numpy()
    out_num = {fc: np.full(len(df), np.nan) for fc in num_cols}
    out_rd = np.full(len(df), None, dtype=object)
    for code, g in df.groupby("code", sort=False):
        fg = fg_map.get(code)
        if fg is None or fg.empty:
            continue
        avail = fg["avail_date"].str.replace("-", "").astype(int).to_numpy()
        pos_idx = g.index.to_numpy()
        idx = np.searchsorted(avail, int_date[pos_idx], side="right") - 1
        valid = idx >= 0
        if not valid.any():
            continue
        pos = pos_idx[valid]
        take = idx[valid]
        vals = fg[num_cols].to_numpy()[take]
        for j, fc in enumerate(num_cols):
            out_num[fc][pos] = vals[:, j]
        out_rd[pos] = fg["report_date"].to_numpy()[take]
    # ⚠ 原地写(⛔ 不 `df = df.copy()`): 本函数四个调用点全是 `df = _asof_join_fundamental(df, ...)`
    #   立即重绑定 ⇒ 复制一份纯属浪费。实测 df 此时 ~2.5GB, 那一次 .copy() 就吃掉 2.5GB ——
    #   它是该函数实测 +5.4GB 跳变的主因(整条 `_load_qfq` 峰值 11.9GB/本机天花板 11.4GB 的判死点)。
    # ⚠ 逐列赋值后**立即 del**: pandas 3.0 的 `df[c] = ndarray` 会**拷贝**(实测: 赋完改原数组 df 不跟),
    #   若把全部临时数组留到赋值结束, 瞬态峰值 = 临时(18列 1.7GB) + 新列(1.7GB) = 3.4GB;
    #   赋完即 del 后 ≈ max(临时, 新列) ≈ 1.8GB。
    for fc in num_cols:
        df[fc] = out_num[fc]
        del out_num[fc]
    df["report_date"] = out_rd
    return df


def _asof_join_analyst(df: pd.DataFrame, ar: pd.DataFrame) -> pd.DataFrame:
    """研报评级 as-of join(点-in-time): 每 (code,date) 取 signal_date ≤ date 的最新研报共识, 前向填充。

    ar 列 = code, signal_date, 及指标列(analyst_score/analyst_tp); df 需有 date(str YYYY-MM-DD)。
    signal_date 已在 _load_qfq 里把 report_date(盘后) 经 _available_date 映射到首个 > report_date 的
    交易日(盘后→次日, 无 look-ahead)。
    稀疏 → 评级水平/目标价在下一份研报前保持(横截面因子, 同 fundamental as-of 口径)。
    """
    num_cols = [c for c in ar.columns if c not in ("code", "report_date", "signal_date")]
    if not num_cols:
        return df
    amap = {c: g.sort_values("signal_date") for c, g in ar.groupby("code", sort=False)}
    int_date = df["date"].str.replace("-", "").astype(int).to_numpy()
    out = {fc: np.full(len(df), np.nan) for fc in num_cols}
    for code, g in df.groupby("code", sort=False):
        ag = amap.get(code)
        if ag is None or ag.empty:
            continue
        avail = ag["signal_date"].str.replace("-", "").astype(int).to_numpy()
        pos_idx = g.index.to_numpy()
        idx = np.searchsorted(avail, int_date[pos_idx], side="right") - 1
        valid = idx >= 0
        if not valid.any():
            continue
        pos = pos_idx[valid]
        take = idx[valid]
        vals = ag[num_cols].to_numpy()[take]
        for j, fc in enumerate(num_cols):
            out[fc][pos] = vals[:, j]
    # ⚠ 同 `_asof_join_fundamental`: 原地写 + 赋完即 del(两个调用点均为 `df = _asof_join_analyst(df, ...)`)。
    for fc in num_cols:
        df[fc] = out[fc]
        del out[fc]
    return df


def _report_avail(rd: str) -> str:
    """报告期 → 法定披露截止后的可用日(点-in-time 铁律, 防用未来财报=泄露)。

    A股法定披露截止: 一季报4/30、半年报8/31、三季报10/31、年报次年4/30。
    信号日 t 只能用「报告期+法定截止」已过去的报告(否则用尚未披露的财报=泄露)。
    """
    if not rd or len(rd) < 10:
        return rd
    y, m = rd[:4], rd[5:7]
    if m == "03":
        return f"{y}-04-30"
    if m == "06":
        return f"{y}-08-31"
    if m == "09":
        return f"{y}-10-31"
    if m == "12":
        return f"{int(y) + 1}-04-30"
    return rd


# PIT 口径单一事实源(#317): 盘后事件因子显式声明 PIT 处理 mode, 禁止静默绕过。
#   mode="event" — 加载层 _available_date 把事件日映射到「次日」(side="right"), 因子侧不 shift(1)。
#                 事件日可为非交易日(周末/节假日公告顺延)。适用: 研报评级/评级变化/增减持/股东户数。
#   mode="ratio" — 加载层保持事件日原值, 因子侧 shift(1) 同时做「盘后→次日 PIT 延迟」+「分子/分母同窗口对齐」
#                 (#312 窗口修复)。前提: 事件日恒为交易日(#317 P3 核实: 龙虎榜/大宗 0 非交易日)。
#                 适用: dt_inst_net(龙虎榜) / block_premium / block_inst_net(大宗)。
PIT_MODE_EVENT = "event"
PIT_MODE_RATIO = "ratio"


def _available_date(event_dates: np.ndarray, trading_dates: np.ndarray,
                    mode: str = PIT_MODE_EVENT) -> np.ndarray:
    """盘后事件可用日(PIT 铁律·单一事实源): 按 mode 返回事件进入信号的时间。

    mode="event" (默认): 首个严格大于事件日的交易日(盘后→次日)。盘后披露(研报评级/评级变化/增减持/
      股东户数)在事件日收盘后才可知, 最早次日交易日才能进信号(与 entry_lag=1「t 收盘算因子」对齐)。
      event_dates 为 datetime64[ns], trading_dates 为全局交易日(np.array of str YYYY-MM-DD);
      searchsorted side="right" 取「首个 > 事件日」, 事件日落空在末交易日之后 → clamp 末位。
    mode="ratio": 比率类因子(dt_inst_net/block_*)专用, 返回事件日原值——PIT 延迟由因子侧 shift(1)
      同时承担「盘后→次日延迟」+「分子/分母同窗口对齐」(#312), 在此重映射会与 shift(1) 双重延迟。
      前提: 事件日恒为交易日(#317 P3 核实龙虎榜/大宗 0 非交易日); 若未来事件日含非交易日须改用 event。
    """
    if mode == PIT_MODE_RATIO:
        return event_dates  # 显式声明: PIT 由 factor 侧 shift(1) 承担, 不在此重映射
    if mode != PIT_MODE_EVENT:
        raise ValueError(f"_available_date 未知 mode={mode!r} (须为 'event' 或 'ratio')")
    pos = np.searchsorted(trading_dates.astype("datetime64[ns]"), event_dates, side="right")
    pos = np.minimum(pos, len(trading_dates) - 1)
    return trading_dates[pos]


def _drop_rows_after_delist(df: pd.DataFrame) -> pd.DataFrame:
    """只保留 `date < delist` 的行。掩码**全 True 时原样返回同一个对象**（省掉一次整帧 take）。

    ⚠ 2026-10-17（第二处 OOM 修复）。原写法是 `df = df[df["date"] < df["delist"]]`，
    而 pandas 的布尔取值 = `take` ⇒ 会按块 consolidate，把全 float 的 59 列整帧
    **重新分配成一个 (59, 11M) 的 2-D 块**（实测 ≈4.9 GiB）。而本过滤**当前一行都不删**
    （`date >= delist` 的行在源 `stock_daily_qfq` 里就不存在）⇒ 这 4.9GB 是纯浪费，
    且它正是 10-14/15/16 三天 `factor_pnl rebuild` 连续 OOM 的**现场**：
    `_ArrayMemoryError: Unable to allocate 4.86~4.89 GiB for an array with shape
    (59, 11050394 / 11114468)`（`web_server.stdout.2026-10-1{4,5,6}.log:5672` 附近）。

    ⛔ 这不是「假设数据干净」：掩码**每次都算、每次都检查** —— 一旦真有行要删，
    就逐字走原来的 take（`tests/test_drop_rows_after_delist.py` 用**有行可删**的样本
    断言它真的删，防止这条分支退化成永远不执行）。
    ⚠ 全 True 时返回原对象是安全的：`_load_qfq` 返回的帧由调用方独占，没有第二个引用。

    ⚠⚠ **实测收益要说准**（2026-10-17 全表 11,243,303 行，`take` 与 `new` **背靠背成对**跑）：
      整进程峰值 **8,609 vs 8,596MB**、段增量 **+2,084 vs +2,093MB** ⇒ **稳态峰值基本不变**（±13MB）。
      ⭐ 真正的收益是**去掉了一次 4.9GB 的连续分配**（= 上面那三行崩溃日志里点名的那个数组）
      —— 连续大块分配对**碎片和瞬时压力**最敏感，⛔ 而「总 RSS 有余量」并不保证它一定能分配出来。
      ⇒ 这条改动**不是**用来降峰值的；⛔ 别拿它当 OOM 的主修复（主修复是 `_backtest_series` 的两处裁列）。
    """
    m = (df["date"] < df["delist"]).to_numpy()
    if m.all():
        return df
    return df.loc[m]


def _join_pit_columns(df: pd.DataFrame, pit: pd.DataFrame) -> pd.DataFrame:
    """把 `finance_pit` 的报告期因子 as-of join 进日频面板（**只加列**，⛔ 不动既有列）。

    ⚠ 本函数是这**一段逻辑的唯一实现**（2026-10-31 从 `_load_qfq` 内联块原样提出来，一字未改）：
      两个调用点 —— `_load_qfq`（建面板时）与 `FactorBacktester.attach_pit`（面板建好后按需补）。
      提出来的原因 = 建面板过程中帧正处于 merge 瞬态峰值，13 列**堆在那一刻**要多付一份瞬态；
      在面板建好、瞬态已释放之后再加，只付常驻。
    ⚠ 每列代价实测 **8.2 B/行**（`logs/tmp/_probe_pit_join_cols_20261031.py`，1,000,000 行合成；
      理论 8.0 B/行 float64）⇒ 在 11,217,234 行的面板上 13 列 ≈ **+1.17 GB 常驻**。
    """
    if not len(pit):
        return df
    if len(pit):
        # ⚠⚠ **`report_date` 必须原样还回去**（2026-10-31 实测，⛔ 不是防御性编程）：
        #   `_asof_join_fundamental` 末尾无条件 `df["report_date"] = out_rd`（本帧的报告期）。
        #   而 `finance_pit` **结构性缺 Q4/年报**（每个 as_of 只返回最新一期，年报只有 3 月底前
        #   披露的才被 3 月快照抓到）⇒ 在 4–10 月那段时间里，fi 已可用年报而 pit 还停在 Q3
        #   ⇒ pit 帧给出的 report_date **与 fi 的不同**。实测（每 5 个交易日抽样，2,577,758 行）
        #   有 **25,704 行**会被改写，其中 **pit 更旧 20,707 / pit 更新 4,997** ——
        #   ⚠ 两个方向都有：后一半是 fi 尚未取到该期而 pit 已取到（⛔ 不是前视，两侧各自都合法）。
        #   ⇒ 若不还原，上面 18 个既有基本面因子拿到的 `report_date` 会被**另一条数据源**改写
        #   ⇒ 既有无回测结论的可复现性被静默破坏。⚠ 本块只许**加列**，⛔ 不许改任何既有列。
        #   ⇒ 语义边界（照实记）：`report_date` 此后只描述 `fundamental_indicators` 那一族列；
        #     `fpit_*` 三列各自的报告期**不外露**，且它**两个方向都可能与 `report_date` 不同**：
        #     多数是 pit 更旧（缺 Q4/年报），但实测还有 4,997/25,704 是 **pit 更新**
        #     （fi 尚未取到该期而 pit 已取到）⇒ ⛔ 不可假定「fpit 只会更旧」。
        _rd_before = df["report_date"].copy() if "report_date" in df.columns else None
        df = _asof_join_fundamental(df, pit)
        if _rd_before is not None:
            _diff = int((_rd_before.notna() & df["report_date"].notna()
                         & (_rd_before != df["report_date"])).sum())
            _both = _rd_before.notna() & df["report_date"].notna()
            _older = int((_both & (df["report_date"] < _rd_before)).sum())
            # ⚠ 两个方向都要报：只报「pit 更旧」会让人以为差异全来自 pit 缺 Q4/年报，
            #   而实测还有 **pit 更新**的那一半（fi 尚未取到、pit 已取到）—— 2026-10-31 抽样实测
            #   25,704 行差异里 pit 更旧 20,707 / pit 更新 4,997。⛔ 单方向的告警会把后一半读成 0。
            _newer = int((_both & (df["report_date"] > _rd_before)).sum())
            if _diff:
                print("⚠ [finance_pit] %d/%d 行的 `report_date` 与 fi 帧不同"
                      "（pit 更旧 %d 行 = fi 已有更新一期而 pit 没有【多为 pit 缺 Q4/年报】；"
                      "pit 更新 %d 行 = 反向，fi 尚未取到而 pit 已取到）"
                      "⇒ 已整体还原为 fi 口径；`fpit_*` 三列描述的是**各自**那一期"
                      % (_diff, len(df), _older, _newer), flush=True)
            df["report_date"] = _rd_before          # ⚠ 还原：只加列，⛔ 不动既有列
        del _rd_before
    return df


# ── 列裁剪（R0b）：`columns=set(...)` 只 join产出这些列的家族 ──────────────────
# 「价格核心列」= **回测引擎自身**要读的列（与因子输入无关 ⇒ 任何 columns 都必须加载）：
#   · `_add_calendar_aligned_forward`: date/code/open/change_pct/pre_close/close
#   · `_sellable_exit_close`: code/close/change_pct/is_st
#   · 可买性闸门: open/pre_close（entry_gap）
#   · 动态成本: amount；中性化: total_mv/industry；容量闸门: amount
#   · `_data_contract` U1 价量自洽: amount/volume
# ⚠ `close_nom` **无条件**在核心集里：没有它，U1 的 ref 会退回 qfq close、U3 整条被跳过
#   ⇒ 裁剪臂的 data_contract 比全量臂**静默变弱**（判决口径不一致）。它的代价是一次
#   `stock_daily` 的整表 join；用 4000MB cap 换契约不变（Fix round 2 · F2）。
PRICE_CORE_COLUMNS: frozenset[str] = frozenset({
    "open", "close", "pre_close", "change_pct", "volume", "amount", "total_mv",
    "close_nom",
})

# 每个 join / 读表**家族产出的列**（`_need()` 守卫与 `src.research.inputs` 共用）。
# ⚠ `price` 的顺序 = 下面 `_load_qfq` 基础 SELECT 的历史顺序（columns=None 时逐字不变）。
FAMILY_OUTPUTS: dict[str, tuple[str, ...]] = {
    "price": ("open", "high", "low", "close", "pre_close", "change_pct",
              "turnover", "volume", "amount", "total_mv", "circ_mv", "pe_ttm", "pb"),
    "close_nom": ("close_nom",),
    "valuation_baostock": ("ps_ttm", "pcf_ncf", "pb_bs"),
    "inst_net": ("inst_net",),
    "block": ("block_wp", "block_amt", "block_inst_net"),
    "money_flow": ("main_net", "super_large", "large"),
    "insider": ("insider_net",),
    "ths": ("ths_ebit_lyr", "ths_book_lf", "ths_total_debt_lyr", "ths_cash_lyr"),
    # ⚠ 后三列不是注册因子的输入（见 src/research/panel.py 的「明确不支持」），
    #   但 `_load_qfq` 历史上一并产出 ⇒ 家族清单按**产出**写全。
    "fundamental": ("roe_avg", "roe_weighted", "roa", "net_margin", "operating_margin",
                    "revenue_growth", "profit_growth", "equity_growth", "asset_growth",
                    "debt_to_asset", "current_ratio", "quick_ratio", "eps_diluted",
                    "bvps", "ocfps", "deducted_net_profit", "total_assets", "cfo_to_assets"),
    "finance_pit": tuple(finance_pit_factors.COLUMNS),
    "analyst": ("analyst_score", "analyst_tp"),
    "rating_change": ("upgrade", "downgrade"),
    "holder_change": ("holder_change",),
}


def _load_qfq(c, pit_columns="all", columns: set[str] | None = None,
              sample_every: int = 1) -> pd.DataFrame:
    """全市场 qfq 日频面板（可列裁剪 / 日采样）。

    ``columns=None``（默认）⇒ **逐字**保留 2026-12 之前的行为（全部家族、全部列）。
    ``columns=set(...)`` ⇒ 只 join 产出这些列的家族；:data:`PRICE_CORE_COLUMNS` 总是加载；
    不请求的家族**完全不读表**（⛔ 不是读完再丢）。
    ``sample_every=n>1`` ⇒ 只保留每 n 个交易日中的 1 天（日期子集下推到 SQL，供新颖性筛查）。

    ⚠ 采样模式**不跑** |日收益|>30% 的送转断点守卫（它需要相邻交易日；采样后相邻行相隔
      n 个交易日，用 30% 阈值会把正常 n 日波动误判成断点）。这是 screening 专用的近似面板，
      只用于相关级冗余排序，⛔ 不产生任何判决。
    """
    if sample_every is None:
        sample_every = 1
    sample_every = int(sample_every)
    if sample_every < 1:
        raise ValueError(f"sample_every 须 >=1，得到 {sample_every}")
    needed = None if columns is None else (set(columns) | PRICE_CORE_COLUMNS)

    def _need(*names: str) -> bool:
        return needed is None or any(n in needed for n in names)

    # ── sample_every: 交易日子集（temp 表 ⇒ 避开 SQLite 变量个数上限）─────────────
    _sample_clause = ""
    _all_dates: list[str] = []
    if sample_every > 1:
        _all_dates = [r[0] for r in c.execute(
            "SELECT DISTINCT date FROM stock_daily_qfq WHERE close>0 ORDER BY date")]
        c.execute("DROP TABLE IF EXISTS temp._r0b_sample_dates")
        c.execute("CREATE TEMP TABLE _r0b_sample_dates (date TEXT PRIMARY KEY)")
        c.executemany("INSERT INTO _r0b_sample_dates(date) VALUES (?)",
                      [(d,) for d in _all_dates[::sample_every]])
        _sample_clause = " AND date IN (SELECT date FROM temp._r0b_sample_dates)"

    # ⚠ 分块读（chunksize），⛔ 不是整表一次读。整表读会先 cursor.fetchall() 出 1.15e7 个 tuple
    #   （15 列 ⇒ ~9.2GB 瞬态）⇒ 本函数实测峰值 11.3GB，压在本机 11.4GB 天花板上，**临界抖动**：
    #   同参数三次跑，一次过(峰值10,718MB) / 被杀两次(11,316 / 11,383MB)。分块后峰值 ~1.8GB
    #   （实测 logs/tmp/_gate9full/qfqfix4_*.json、_qfq_dtype_probe.py）。
    # ⚠⚠ 必须显式 pin dtype：total_mv/pe_ttm/pb/circ_mv 在 tushare 回补起点(2022-07)之前**整段为空**，
    #   若某分块恰好整段落进这个空窗(50k 块实测复现)，该列被推断成 `object` ⇒ concat 时拖垮整列
    #   （数值因子静默退化）。pin 成整表读的 dtype 后与整表读逐列一致（权威 = 单列整表读）。
    _qfq_cols = [x for x in FAMILY_OUTPUTS["price"] if _need(x)]
    _chunks = list(pd.read_sql_query(
        "SELECT code,date" + ((", " + ", ".join(_qfq_cols)) if _qfq_cols else "") +
        " FROM stock_daily_qfq WHERE close>0"
        # 股票宇宙: 剔 ETF/基金(5/1 前缀)。R0b：下推到 SQL ⇒ 省掉下面原来那次
        # 「读全表再 `df[~startswith]`」的**整帧复制**（11.9M 行 × 9 列 ≈ 1.3GB 瞬态）。
        # 行集合与 pandas 的 `~df["code"].str.startswith(("5","1"))` 逐行相同。
        " AND substr(code,1,1) NOT IN ('5','1')" +
        _sample_clause +
        " ORDER BY code,date",
        c, chunksize=200_000,
        dtype={k: "float64" for k in _qfq_cols}))
    if _chunks:
        df = pd.concat(_chunks, ignore_index=True)
    else:
        # 零结果（空窗口/空库）：返回**带列名**的空帧，而不是让 pd.concat([]) 抛
        # 「No objects to concatenate」。列名/顺序 = 正常路径。
        df = pd.DataFrame({
            "code": pd.Series(dtype="str"),
            "date": pd.Series(dtype="str"),
            **{k: pd.Series(dtype="float64") for k in _qfq_cols},
        })
        df = df[["code", "date", *_qfq_cols]]
    # ⚠ ETF/基金过滤已在 SQL 里完成（见上）；⛔ 不要再在这里做一次整帧过滤/复制。
    # ── |ret|>30% 守卫: 堵 close 序列送转断点污染 ──
    # qfq 前复权在送转/转板日 close 序列跳变(前一日近零→当日正常), 导致 close-based 收益
    # 在该日爆 ±200400%(实测 920227 等北交所/大额送转股)。change_pct 已在 DB 侧置 NULL
    # (fix_qfq_changepct.py), 但 close 序列仍含断点, 任何用 close 算 ret_* 的因子会在断点日
    # 得到假大值。这里把「组内 close 日收益 |r|>30%」的行(送转断点, 非新股首日)的 close 置
    # NaN, 让 ret_* 在断点日变 NaN 而非假值。注: 多日动量(ret_5d/20d)窗口若跨越断点仍会污染,
    # 活因子(dt_inst_net/size/insider_net/analyst_upside)均不读 close 收益, 不受影响。
    if sample_every == 1:
        _grp = df.groupby("code", sort=False)["close"]
        _prev_close = _grp.shift(1)
        _daily_ret = df["close"] / _prev_close - 1
        _broken = _daily_ret.abs() > 0.30
        _broken &= _prev_close.notna()  # 豁免新股首日(无前收)
        if _broken.any():
            df.loc[_broken, "close"] = np.nan
            print(f"_load_qfq: {int(_broken.sum())} 行 close 送转断点(|ret|>30%) 置 NaN", flush=True)
    else:
        # 见 docstring：采样后的「相邻行」相隔 n 个交易日，30% 阈值不再度量送转断点。
        print(f"_load_qfq: sample_every={sample_every} ⇒ 跳过 |日收益|>30% 断点守卫"
              "（screening 近似面板，不产生判决）", flush=True)
    # 未复权 close(供 analyst_upside 分母): 目标价 max_price 是未复权, 与 qfq close(前复权)相减
    # 会高估高股息/早期年份上行空间(复权口径错配, 09-04 修复, 见 [[finagent-analyst-upside-coverage]])。
    if _need("close_nom"):
        nom = pd.read_sql_query(
            "SELECT code, date, close AS close_nom FROM stock_daily WHERE 1=1" +
            _sample_clause, c)
        df = df.merge(nom, on=["code", "date"], how="left")
        del nom
    # 估值: pe_ttm/pb/total_mv/circ_mv 现直接来自 stock_daily_qfq(tushare daily_basic 回补,
    # 4 年 2022-07-21+, 见 backfill_market_cap.py), 取代旧 valuation_baostock_hist(仅 1 年)。
    # ps_ttm/pcf_ncf 仍只有 baostock 源, 继续左连接补上。
    # ⚠ 2026-09-26 实测订正(竞赛池 A13): 本表**不是**「仅 1 年」—— 按年计数
    #   `pb`/`ps_ttm` 自 2016 起**每年非空行数 = 该年总行数**(2016: 703,658/703,658),
    #   date 范围 2016-01-04 ~ 2026-09-23, 11,270,883 行 ⇒ `AVAILABLE_SINCE["valuation_baostock"]
    #   = "2025-08-01"` 已过期。⭐ **2026-10-09 已订正**为 "2016-01-04"(用户逐字裁「A11 订正 AVAILABLE_SINCE」;
    #   实测爆炸半径 = 2 个因子 ps_ttm/pcf_ncf ⇒ 见 factor_library 该键处注释)。⚠ 下面那句「本轮不改旧键」
    #   是 2026-09-26 的**当轮约束**, 现已由 10-09 裁决取代(⛔ 保留为历史)。
    #   旧文(⛔ 未删): 「⛔ 本轮**不改那个旧键**(它同时喂 `ps_ttm`/`pcf_ncf` 两个已有因子,
    #   改它会改已有因子); 新增键 `valuation_baostock_hist` 供新因子用, 见 factor_library。」
    # `pb AS pb_bs`: 与 stock_daily_qfq.pb(tushare) **同 (code,date) 双源对账**实测
    #   MAPE 2.66%、21% 的行差 >1% ⇒ 是**近似**而非同一序列, 故两者都留在表里各用各名。
    _val_cols = [x for x in FAMILY_OUTPUTS["valuation_baostock"] if _need(x)]
    if _val_cols:
        _val_expr = {"ps_ttm": "ps_ttm", "pcf_ncf": "pcf_ncf", "pb_bs": "pb AS pb_bs"}
        val = pd.read_sql_query(
            "SELECT symbol AS code, date, " + ", ".join(_val_expr[x] for x in _val_cols) +
            " FROM valuation_baostock_hist WHERE 1=1" + _sample_clause, c)
        df = df.merge(val, on=["code", "date"], how="left")
        del val
    # 龙虎榜机构席位净买入额(元): 按 (date,code) 聚合机构专用席位 net, 稀疏(仅龙虎榜股有值,
    # 其余 NaN)。供 dt_inst_net 因子(资金承接/出货信号, 新家族)使用。
    if _need("inst_net"):
        inst = pd.read_sql_query(
            "SELECT date, code, SUM(net) AS inst_net FROM dragon_tiger_seat "
            "WHERE seat_type='机构'" + _sample_clause + " GROUP BY date, code", c)
        df = df.merge(inst, on=["code", "date"], how="left")  # PIT mode="ratio"(见 _available_date)
        del inst
    # 大宗交易(block_trades): 场外议价成交, 15:00-15:30 收盘后成交、晚间披露 → factor 里 shift(1)。
    # 折溢价率 premium_ratio(%): 正=溢价(买方高于收盘吸筹), 负=折价(卖方接受折价套现)。
    # 与龙虎榜(机构席位盘中)/增减持(股东公告)同属「稀疏机构事件」家族, 但通道独立(场外协议价)。
    # 只取 A 股(前缀 0/3/6: 主板/创业板/科创), 排除 1=转债/基金 5=ETF 2/9=B股。源表有重复行
    # (同笔交易双插入, 09-10 侦察 44,074 行≈7.6% 重复), 先按全字段去重; 再按 (code,date) 聚合
    # deal_amt 加权折溢价率。block_wp=折溢价率×成交额(分子), block_amt=成交额(分母), 供因子
    # _block_premium 做滚动加权平均。
    _block_cols = [x for x in FAMILY_OUTPUTS["block"] if _need(x)]
    if _block_cols:
        bt = pd.read_sql_query(
            "SELECT date, code, deal_price, premium_ratio, deal_amt, buyer_name, seller_name "
            "FROM block_trades WHERE premium_ratio IS NOT NULL AND deal_amt > 0 "
            "AND substr(code,1,1) IN ('0','3','6')" + _sample_clause, c)
        if len(bt):
            bt = bt.drop_duplicates()
            bt["block_wp"] = bt["premium_ratio"] * bt["deal_amt"]
            # 机构专用净买入: 机构专用作为买方 = 机构承接(净买入+), 作为卖方 = 机构出货(净买入-)。
            # 与 dt_inst_net(龙虎榜机构席位) 同构, 但通道独立(场外议价 vs 盘中竞价披露)。
            bt["inst_buy"] = np.where(bt["buyer_name"].str.contains("机构专用", na=False),
                                      bt["deal_amt"], 0.0)
            bt["inst_sell"] = np.where(bt["seller_name"].str.contains("机构专用", na=False),
                                       bt["deal_amt"], 0.0)
            bt_agg = (bt.groupby(["code", "date"], sort=False)
                      .agg(block_amt=("deal_amt", "sum"), block_wp=("block_wp", "sum"),
                           block_inst_buy=("inst_buy", "sum"), block_inst_sell=("inst_sell", "sum"))
                      .reset_index())
            bt_agg["block_inst_net"] = bt_agg["block_inst_buy"] - bt_agg["block_inst_sell"]
            df = df.merge(bt_agg[["code", "date", *_block_cols]],
                          on=["code", "date"], how="left")  # PIT mode="ratio"(见 _available_date)
            del bt, bt_agg
    # 主力资金流向(占比%, 已按东财口径对账): 主力净流入/超大单/大单。盘后即知, 无 look-ahead
    # (与龙虎榜不同, 无需 shift)。medium/small 混源(新浪=0/东财=真值)不可靠, 不用。
    _mf_cols = [x for x in FAMILY_OUTPUTS["money_flow"] if _need(x)]
    if _mf_cols:
        mf = pd.read_sql_query(
            "SELECT symbol AS code, date, " + ", ".join(_mf_cols) +
            " FROM money_flow_daily WHERE 1=1" + _sample_clause, c)
        df = df.merge(mf, on=["code", "date"], how="left")
        del mf
    # 全局交易日序列(单一事实源): 供各盘后事件家族 _available_date() 映射可用日复用,
    # 禁止各家族自实现 searchsorted side 语义(见 #317 三套口径统一)。
    # ⚠ sample_every>1 时 df 只含 1/n 的交易日 ⇒ PIT 事件映射必须用**全交易日历**
    #   （否则 ann_date 会被映射到 5 天后的采样日，改变 as-of 语义）。columns=None/1 时逐字不变。
    if sample_every > 1:
        trading_dates = np.array(sorted(_all_dates))
    else:
        trading_dates = np.array(sorted(df["date"].unique()))
    # 股东增减持(独立库 insider_trades.db, web_server 持 market_data.db 写锁故分离)。
    # 事件按公告日 ann_date 映射到可用日(首个 > 公告日交易日=_available_date, 盘后→次日);
    # 净 signed change_ratio(%): IN增持=+, DE减持=-。factor 侧 _insider_net 已不 shift(1)。
    insider_db = r"<EXCLUDED_DATA_ROOT>\database\insider_trades.db"
    if _need("insider_net") and os.path.exists(insider_db):
        c.execute(f"ATTACH DATABASE '{insider_db}' AS insider")
        # ⚠ insider_trades 的键是 ann_date（不是 date）⇒ 不能套 `_sample_clause`；
        #   它是事件表，左连接回采样后的 df，不会把行数放大。
        ins = pd.read_sql_query(
            "SELECT code, ann_date, in_de, change_ratio FROM insider.insider_trades "
            "WHERE change_ratio IS NOT NULL", c)
        if len(ins):
            ins["signed"] = np.where(ins["in_de"].astype(str).str.upper() == "IN",
                                     ins["change_ratio"], -ins["change_ratio"])
            dt_ann = pd.to_datetime(ins["ann_date"]).values
            ins["date"] = _available_date(dt_ann, trading_dates, mode=PIT_MODE_EVENT)
            ins_agg = (ins.groupby(["code", "date"], sort=False)["signed"]
                       .sum().rename("insider_net").reset_index())
            df = df.merge(ins_agg, on=["code", "date"], how="left")
            del ins, ins_agg
    # ── 竞赛池 A13: ths 年报数据(EBIT/净资产/总负债/现金) 的 PIT as-of join ──────────
    # ⚠⚠ 本块的两个口径决定都是**实测**出来的, 不是选的, 见下。
    #
    # ① ⛔ **`ths_*.report_date_ms` 绝不能当公告日** —— 它系统性晚约 1 年。
    #    实测(2026-09-26, 两条独立通路):
    #      · 表内: 600519 行标 `2024 Q4`(`parent_holder_net_profit` = **862.28 亿** = 茅台
    #        2024 年报归母净利真值) 的 `report_date_ms` = **2026-04-17**;
    #        同表行标 `2023 Q4` = 747.34 亿 = 茅台 2023 年报真值, report_date_ms = 2025-04-03。
    #        ⇒ **标签与数值都对得上真值, 唯一对不上的是 report_date_ms**。
    #      · 跨表: 它逐条等于 `fundamental_indicators`(code, **下一 fiscal 年** 同期)的 `pub_date`
    #        (600519 跨 12 个连续季度精确吻合, 如 ths(2024Q2).report_date_ms = 2025-08-13
    #         = fund(report_date=2025-06-30).pub_date)。
    #    ⇒ 唯一可用的 PIT 锚 = **`fundamental_indicators.pub_date`**, 键 = (ticker, 报告期末日);
    #      实测命中率 **95.4%**(44,650/46,819)。⛔ 不用 ths 自己的日期列。
    #
    # ② ⚠ **只取年报(Q4), 因为 `operating_profit` 是【年内累计】值**: 实测 600519 2024 年
    #    Q1/Q2/Q3/Q4 = 331.6 / 575.5 / 840.0 / 1196.9 亿(单调递增) ⇒ 若用「最新一季」的累计值
    #    当 EBIT, EV/EBIT 会在一年内跳约 4 倍, 把**报告期年龄**当成**便宜程度**。
    #    用最近一份**年报** 正是 `lyr` = "last year reported" 的含义。
    #
    # ③ ⚠ **无 `pub_date` 的年报行整行丢弃**(⛔ 不回退 `_report_avail`): 本文件 `_accrual_bs`
    #    的 docstring 已记载 `_report_avail` 是 09-12 被证伪的 look-ahead 源(逾期披露的坏公司
    #    被法定截止日口径提前「知道」)。丢弃 ⇒ as-of join 自然退回上一份**真已公告**的年报,
    #    宁可陈旧也 ⛔ 不引入未来函数。⚠ 代价: 年报行 pub_date 非空率约 83.6%。
    #    (`AND t.operating_profit IS NOT NULL` 同理且必要: 若保留「无 ths 数据」的晚期年报行,
    #     它会 as-of 遮住早期**有**数据的年报行 ⇒ 因子在最新一年整段变 NaN。)
    #
    # ④ ⚠ `total_debt` **是总负债不是有息负债**: 实测会计恒等式
    #    `(assets_total − total_debt − holder_equity_total)/assets_total` 的 p5/p50/p95
    #    全 = 0.0000(n=56,277) ⇒ `total_debt ≡ 总负债`。⇒ 本处 EV 是
    #    `EV = 市值 + 总负债 − 现金`(含应付账款等经营性负债), ⛔ **不是**教科书的
    #    「市值 + 有息负债 − 现金」。对金融股该比值无意义。见 factor_library 的 description。
    #
    # ⑤ ⚠ 覆盖窗口(实测): ths_income 可用期 = **2021Q3 ~ 2025Q2**(矩阵: 2021 Q3 3,284 行起;
    #    2025 Q3 仅 9 行), Q1 覆盖仅约 55%(1,806/3,300) ⇒ 这**不是** 10 年因子。
    #    故新因子 available_since 取 2021-09-30。
    #
    # 顺序: 本块在下面那份季频 join **之前** ⇒ 它会先把 df["report_date"] 写成**年报**日期,
    #       随后季频 join 再把它恢复成季频语义 ⇒ 对既有列零影响(仅本块新列留在 df 上)。
    if _need(*FAMILY_OUTPUTS["ths"]):
        ann = pd.read_sql_query(
            "SELECT f.code AS code, f.report_date AS report_date, f.pub_date AS pub_date, "
            "       t.operating_profit AS ths_ebit_lyr, "
            "       t.holder_equity_total AS ths_book_lf, "
            "       t.total_debt AS ths_total_debt_lyr, t.cash AS ths_cash_lyr "
            "FROM fundamental_indicators f JOIN ("
            "  SELECT i.ticker AS code, "
            "         date(i.period_end_ms/1000 + 28800, 'unixepoch') AS report_date, "
            "         i.operating_profit, b.holder_equity_total, b.total_debt, b.cash "
            "  FROM ths_income_statements i "
            "  LEFT JOIN ths_balance_sheets b "
            "    ON b.ticker = i.ticker AND b.period_end_ms = i.period_end_ms"
            ") t ON t.code = f.code AND t.report_date = f.report_date "
            "WHERE substr(f.report_date, 6, 5) = '12-31' "
            "  AND f.pub_date IS NOT NULL AND f.pub_date != '' "
            "  AND t.operating_profit IS NOT NULL", c)
        if len(ann):
            ann["avail_date"] = (pd.to_datetime(ann["pub_date"])
                                 + pd.Timedelta(days=1)).dt.strftime("%Y-%m-%d")
            ann = ann.drop(columns=["pub_date"])
            df = _asof_join_fundamental(df, ann)
        del ann
    # 基本面指标(fundamental_indicators, 季频): 报告期→可用日(avail_date)后 as-of join。
    # 点-in-time 铁律(同龙虎榜 shift(1) 同源): 信号日 t 只能见「披露日已过去」的报告。
    # 优先用真实披露日 pub_date(zzshare finance_indicator 回填, 盘后公告 → +1 自然日, as-of join
    # 只对交易日比较故周末/节假日自动顺延到下一交易日); 无 pub_date 回退法定披露截止(_report_avail)。
    # 真实披露日比截止日更准: 早披露者早可用(不漏早披露 alpha), 晚披露者(逾期)晚可用(堵未来函数泄露)。
    _fund_cols = [x for x in FAMILY_OUTPUTS["fundamental"] if _need(x)]
    if _fund_cols:
        # 09-24 追加(供 accrual_bs 应计因子): 总资产/扣非净利/经营现金流回报率。
        # ⚠ 单位标度(已实测复核, 非转述)——写者 field map 声明与实际存储**不一致**:
        #   total_assets / deducted_net_profit: 元(声明一致);
        #   cfo_to_assets: 写者声明「资产的经营现金流量回报率(%)」, **实际存的是比例(小数)**。
        #   两条独立通路实测: ① 与 cfo_to_np×roa/100 的恒等式比值 = 0.980(#1);
        #   ② 与「ocfps×股数(股数由 total_mv/close 独立反解)/total_assets」比值 = 0.949
        #   → 而 ÷100 口径同一比较 = 0.0095 ⇒ 差 100 倍, 单位判别无歧义(#2)。
        #   (同族 cfo_to_np/cfo_to_sales 亦为小数; 而 roa/net_margin 确为百分数 ⇒ 同表内混用。)
        #   ⇒ 任何用 cfo_to_assets 的因子**不得**再 ÷100, 但它与 roa 一类**不可直接相加**。
        fund = pd.read_sql_query(
            "SELECT code, report_date, pub_date, " + ", ".join(_fund_cols) +
            " FROM fundamental_indicators", c)
        if len(fund):
            fund["avail_date"] = fund.apply(
                lambda r: (pd.to_datetime(r["pub_date"]) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
                          if pd.notna(r["pub_date"]) else _report_avail(r["report_date"]),
                axis=1)
            # pub_date 已折算进 avail_date, 从 fund 丢掉; 否则 _asof_join_fundamental 的
            # num_cols(除 code/report_date/avail_date 外全当数值)会把日期串当 float 塞数组崩溃。
            fund = fund.drop(columns=["pub_date"])
            df = _asof_join_fundamental(df, fund)
        del fund
    # `finance_pit` 派生因子(丙 · 2026-10-31 · A3 步骤 3): 用 zzshare PIT 载荷里**既有 29 列没有**的
    # 科目造三个新因子(fpit_sq_rev_yoy / fpit_sale_exp_ratio / fpit_cash_ratio)。
    # ⚠ 单独一次 join(⛔ 不并进上面那个 `fund`): 两条 PIT 锚来自**不同源**
    #   (上面是 fundamental_indicators.pub_date, 这里是 finance_pit 载荷自带的 pubDate),
    #   并进去等于让 pit 行被另一个源的披露日裁决 —— 口径混淆, 且一旦出错会波及全部 18 个既有基本面因子。
    # ⚠ 实测两者对拍 146,647/146,649 完全相同(另 2 条 pit 更晚 = 保守) ⇒ 分开 join 不引入系统差。
    # ⚠ 内存: 3 列 × ~12.9M 行 ≈ +310MB 常驻 + 同量瞬态(实测 df 已 58 列/5.4GB) —— 见该模块 docstring。
    # ⚠ `pit_columns` 只影响**进日频面板的列**，⛔ 不影响 `load_pit_panel` 本身（那是报告期级 153k 行，很便宜）。
    #   缺省 "all" = 13 列全进（⛔ 与 2026-10-31 之前的行为逐字相同）。
    if needed is None:
        _pit_sel = pit_columns
        _do_pit = True
    elif pit_columns == "all":
        _pit_sel = [x for x in finance_pit_factors.COLUMNS if x in needed]
        _do_pit = bool(_pit_sel)
    else:
        _pit_sel = list(pit_columns)   # 显式 pit_columns = 显式请求
        _do_pit = bool(_pit_sel)
    if _do_pit:
        _pit = finance_pit_factors.load_pit_panel(c)
        if _pit_sel != "all":
            _want = [x for x in _pit_sel if x in _pit.columns]
            _pit = _pit[["code", "report_date", "avail_date", *_want]] if _want else _pit.iloc[0:0]
        df = _join_pit_columns(df, _pit)
        del _pit
    # 研报评级/目标价(analyst_rating, tushare report_rc): 稀疏机构事件, 盘后发布 → report_date 映射到
    # 首个 > report_date 的交易日(signal_date=次交易日, 盘后→次日可用, 无 look-ahead, 与基本面+1天同源),
    # 再 as-of join 前向填充(评级水平/目标价
    # 在下一份研报前保持)。同日多券商取共识均值。稀疏 → 无研报覆盖的股票 analyst_* 为 NaN(不进横截面)。
    if _need("analyst_score", "analyst_tp"):
        ar = pd.read_sql_query(
            "SELECT code, report_date, rating_score, max_price, min_price "
            "FROM analyst_rating", c)
        if len(ar):
            ar = ar.dropna(subset=["rating_score", "max_price"], how="all")
            ar = (ar.groupby(["code", "report_date"], as_index=False)
                   .agg(analyst_score=("rating_score", "mean"),
                        analyst_tp=("max_price", "mean"))
                   .sort_values(["code", "report_date"]))
            dt_rep = pd.to_datetime(ar["report_date"]).values
            ar["signal_date"] = _available_date(dt_rep, trading_dates, mode=PIT_MODE_EVENT)
            df = _asof_join_analyst(df, ar)
        del ar
    # 研报评级变化(调高/调低)事件: report_date(盘后) → signal_date(首个>report_date交易日=次日),
    # 次日开盘可买(factor 的 forward 收益=open[t+1] 天然对齐, 无需 shift)。供 rating_upgrade 因子
    # (analyst revision drift 稀疏机构事件, 同 dt_inst_net 家族)。无事件=0(非缺失)。
    if _need("upgrade", "downgrade"):
        rc = pd.read_sql_query(
            "SELECT code, report_date, rating_change FROM analyst_rating "
            "WHERE rating_change IN ('调高','调低')", c)
        if len(rc):
            dt_rc = pd.to_datetime(rc["report_date"]).values
            rc["date"] = _available_date(dt_rc, trading_dates, mode=PIT_MODE_EVENT)
            rc["upgrade"] = (rc["rating_change"] == "调高").astype(int)
            rc["downgrade"] = (rc["rating_change"] == "调低").astype(int)
            rc_agg = (rc.groupby(["code", "date"], as_index=False)
                      .agg(upgrade=("upgrade", "sum"), downgrade=("downgrade", "sum")))
            df = df.merge(rc_agg, on=["code", "date"], how="left")
            df["upgrade"] = df["upgrade"].fillna(0)
            df["downgrade"] = df["downgrade"].fillna(0)
            del rc, rc_agg
    # 股东户数变化(holder_number, 季频报告+交易所最新户数快照): ann_date(公告日)=PIT 锚。
    # 户数减少=筹码集中(主力吸筹看多), 增加=筹码分散。同日多份披露(年报+当月快照)按 (code,ann_date)
    # 保留 max end_date(最新 as-of)去重, 按 ann_date 排序算 pct change, ann_date(盘后)→signal_date
    # (首个>ann_date交易日=次日)再 as-of join 前向填充(变化在下一份披露前保持)。
    if _need("holder_change"):
        hold = pd.read_sql_query(
            "SELECT code, ann_date, end_date, holder_num FROM holder_number", c)
        if len(hold):
            hold = hold[hold["ann_date"].str.len() == 8].dropna(subset=["holder_num"])
            hold = hold.sort_values(["code", "ann_date", "end_date"])
            hold = hold.drop_duplicates(["code", "ann_date"], keep="last")
            hold["holder_change"] = hold.groupby("code", sort=False)["holder_num"].pct_change()
            # 伪变化清洗: (1) 占位符记录(户数<100: IPO前网下配售/战略投资者个位数)造成 +几万%~+几亿% 的
            # 「IPO 首披」假分散 → 置 NaN; (2) 户数误记为股数(亿级户数, 物理不可能)等 → 截断 ±50%。
            # 截断不改变 ±50% 内 97% 真实信号的横截面排序, 只把伪变化压到边界(排名上限)。
            prev_num = hold.groupby("code", sort=False)["holder_num"].shift(1)
            hold.loc[(prev_num < 100) | (hold["holder_num"] < 100), "holder_change"] = np.nan
            hold["holder_change"] = hold["holder_change"].clip(-0.5, 0.5)
            hold = hold.dropna(subset=["holder_change"])
            if len(hold):
                dt_h = pd.to_datetime(hold["ann_date"], format="%Y%m%d", errors="coerce").to_numpy()
                hold = hold.copy()
                hold["signal_date"] = _available_date(dt_h, trading_dates, mode=PIT_MODE_EVENT)
                hold = hold[["code", "signal_date", "holder_change"]]
                df = _asof_join_analyst(df, hold)
        del hold
    return df


def _load_st_codes(c) -> set:
    """ST 代码集 —— ⭐ 名字**前缀**口径（总账 #201 单一事实源）。

    ⚠ 原写法 `name LIKE '%ST%'`（任意位置）= 324 行，比前缀口径多 6 行
    （「ST 出现在名字中间」的）⇒ 会让**回测**与**实盘选池**差 6 只，故统一。
    """
    return {r[0] for r in c.execute("SELECT code, name FROM stocks").fetchall()
            if is_st_name(r[1])}


def _load_delist(c) -> dict:
    """code -> delist_date(str); 退市当日及以后剔除。"""
    out = {}
    for code, d in c.execute(
            "SELECT code, delist_date FROM stocks WHERE delist_date IS NOT NULL AND delist_date!=''"):
        if d:
            out[code] = str(d)[:10]
    return out


def _load_industry(c) -> dict:
    """code -> 申万一级行业(industry_sw_l1), 空/None 归 '未知'。供中性化 + 缺失机制审计。"""
    return {r[0]: (r[1] or "未知") for r in c.execute(
        "SELECT code, industry_sw_l1 FROM stocks").fetchall()}


def _global_trading_dates(df: pd.DataFrame) -> list[str]:
    """全局交易日序 = 数据里出现过的全部 date(升序)。"""
    return sorted(df["date"].unique().tolist())


def _add_calendar_aligned_forward(df: pd.DataFrame, horizon: int, entry_lag: int = 1,
                                  inplace: bool = False):
    """给 df 加 entry_open/entry_chg/entry_gap 与 fwd_close, 交易日历对齐。

    entry_lag=1(默认): 收盘后信号(t 收盘算因子)→ 次日开盘(t+1)入场, 现有所有因子的口径。
    entry_lag=0: 开盘即知信号(如 gap 低开, open/pre_close 集合竞价 09:25 已定)→ 当日开盘入场。
    entry_gap = 入场日开盘跳空(open/pre_close-1), 开盘即知, 供入场侧可买性判断(避开全日 change_pct 未来函数)。

    用全局 date 位置索引 self-merge: (code,pos) -> (code,pos+entry_lag) 的 open/change_pct/pre_close、
    -> (code,pos+h) 的 close。取未来行要 pos 减偏移, 即 entry["pos"] -= entry_lag、fwd["pos"] -= horizon。
    停牌导致某股某 pos+h 无行 → NaN → 该观测自然剔除, 不误对齐到更远的交易日。

    ⚠️ 对齐契约: fwd_close/entry_open 落在「源行 pos」上, 即 fwd_close[pos] = close[pos+h]。
      所以由此派生的 fwd_ret(以及横截面聚合后的 excess/excess_net)是**前向 h 日**收益、按建仓日索引;
      消费方做时间序列运算时须 shift(h), 不是 shift(1)。见模块 docstring「前向收益对齐契约」。

    inplace（2026-10-10 加；**默认 False ⇒ 全部既有调用点逐字节不变**）:
      False ⇒ 先 `df = df.copy()` 再把 `pos` 写到副本上 ⇒ **调用方传进来的帧不被改**。
      True  ⇒ **跳过那次整帧复制**，`pos` 直接写进**调用方传入的那个帧**
              ⇒ ⛔ 调用方必须保证该帧是**私有副本**、且**调用后不再读它**（否则被 `pos` 污染）。
              ⚠ 只该用在「刚 mask/copy 出一份、随即重绑定」的调用点（如 `_backtest_series`）。
      ⚠ 本参数**不是**「删掉那句 copy」：删掉是**无条件**写调用方（`scripts/k3_pbo_only.py` 那种
         「调用后复用原帧」的点会被静默污染）；本参数把这件事变成**显式选择**。
    """
    dates = _global_trading_dates(df)
    pos = {d: i for i, d in enumerate(dates)}
    if not inplace:
        df = df.copy()
    df["pos"] = df["date"].map(pos)

    entry = df[["code", "pos", "open", "change_pct", "pre_close"]].rename(
        columns={"open": "entry_open", "change_pct": "entry_chg",
                 "pre_close": "entry_pre_close"})
    entry["pos"] = entry["pos"] - entry_lag   # 源行 pos+entry_lag 的 open 落到 pos 上
    fwd = df[["code", "pos", "close"]].rename(columns={"close": "fwd_close"})
    fwd["pos"] = fwd["pos"] - horizon  # 源行 pos+h 的 close 落到 pos 上

    out = df.merge(entry, on=["code", "pos"], how="left")
    # R0b 内存：两个中间帧与（在 inplace/所有权转移路径下的）输入帧在这里都已消费完。
    # 不删它们的话，`out` 第二次 merge + `entry_gap` 算术时会同时背着
    # 输入(~1.0GB) + entry(~0.47GB) + fwd(~0.31GB) + 两份 out(~3GB) ≈ 3.4GB。
    del df, entry
    out = out.merge(fwd, on=["code", "pos"], how="left")
    del fwd
    out["entry_gap"] = out["entry_open"] / out["entry_pre_close"] - 1.0
    return out


def _limit_pct_by_code(df: pd.DataFrame) -> np.ndarray:
    """涨跌停幅度列 —— 按**唯一 code** 映射，**不逐行调用**。

    ⚠ 2026-09-19 修（py-spy 实测定位）：
      原写法 `np.where(df["is_st"], 5.0, [limit_pct(cd, 0) for cd in df["code"]])`
      而 `limit_pct` **只依赖 code 前缀**（30/68/689→20.0, 8/4/92→30.0, else→10.0），
      **与行无关** —— 却在整个面板上**逐行调用**。
      实测（`_data()["df"]`，一次加载后同进程比较）：
        shape=(11168365, 50)   唯一 code 仅 5809 个
        旧(逐行 listcomp) 10.15s  →  新(唯一code映射) 1.139s   **9×**
        `np.array_equal(old, new)` = **True**（逐元素完全相同）
      ⇒ 11,168,365 次调用里有 11,162,556 次是**纯粹重复**。
      ⚠ 这条路径喂的是**可买性闸门**（一字涨停排除）⇒ **那次性能改动**必须逐元素等价，
        已用 array_equal 验证（⚠ 该结论只对 2026-09-19 那次成立，见下）。
    ⚠⚠ 2026-09-28 修（`D-ST-2`）—— 数值语义**被有意改掉**（⛔ 不是"更快"）:
      原写 `np.where(df["is_st"], 5.0, ...)` —— `is_st` 时**无条件 5.0** ⇒
      **非主板 ST**（创业板/科创板/北交所）被按 5% 算，而真值 20%/20%/30% ⇒
      可买性闸门（`self` 下方 `lim_frac = (lim-0.3)/100`）**过严**，把大量本可买的
      入场日剔掉。实测面板: 非主板 ST **67 只 / 142,730 行**受影响。
      ⭐ 正解 = 走已改成市场感知的 `limit_pct(c, 1)`（板块优先，主板 ST 才 5%）
      ⇒ 与 `constraints._get_price_limit_pct_for_symbol` **同形状**（仓内已裁决过的形状）。
      ⚠ 与它成对的是 `src/analysis/limit_up.py:limit_pct` 的 ST 分支（同日一起改）；
      只改一处 ⇒ 等于把看得见的偏换成看不见的偏。
    """
    lut = {c: limit_pct(c, 0) for c in pd.unique(df["code"])}
    st_lut = {c: limit_pct(c, 1) for c in pd.unique(df["code"])}
    return np.where(df["is_st"],
                    df["code"].map(st_lut).to_numpy(),
                    df["code"].map(lut).to_numpy())


def _sellable_exit_close(df: pd.DataFrame, horizon: int) -> pd.Series:
    """出场日跌停后滞(缺陷3a): 若 pos+h 日跌停(一字/收盘跌停, change_pct <= -(limit-0.3)),
    该日无法卖出, 顺延到其后首个可卖(非跌停)交易日的收盘价; 顺延无尽头(停牌/跌停至数据尾)则 NaN。

    与入场侧 buyable(entry_chg < limit-0.3 判涨停不可买) 镜像对称。同时天然覆盖「pos+h 日停牌」
    情形(该股在 pos+h 无行 → searchsorted 落到下一个交易日)。
    """
    lim = _limit_pct_by_code(df)          # 09-19: 逐行→按唯一code映射, 9x
    sellable = df["change_pct"].fillna(0) > -(lim - 0.3)
    out = np.full(len(df), np.nan)
    for code, g in df.groupby("code", sort=False):
        g = g.sort_values("pos")
        pos = g["pos"].to_numpy()
        close = g["close"].to_numpy()
        sell = sellable.loc[g.index].to_numpy()
        n = len(g)
        # next_sell[i] = 首个 j>=i 且 sell[j] 的索引, 无则 n
        next_sell = np.full(n, n, dtype=int)
        nxt = n
        for i in range(n - 1, -1, -1):
            if sell[i]:
                nxt = i
            next_sell[i] = nxt
        j0 = np.searchsorted(pos, pos + horizon)  # 该股首个交易日 >= 全局 pos+horizon
        valid = j0 < n
        exit_idx = np.where(valid, next_sell[np.minimum(j0, n - 1)], n)
        ok = exit_idx < n
        out[g.index[ok]] = close[exit_idx[ok]]
    return pd.Series(out, index=df.index)


def _spearman(a: np.ndarray, b: np.ndarray) -> float:
    """向量 Spearman 秩相关, NaN 已剔除。"""
    a = pd.Series(a).rank().values
    b = pd.Series(b).rank().values
    if len(a) < 3 or a.std() == 0 or b.std() == 0:
        return np.nan
    return float(np.corrcoef(a, b)[0, 1])


def _neutralize_cross(g: pd.DataFrame, spec: str) -> pd.Series:
    """横截面中性化(单日 g, 已只含非空 f): 去行业均值 + 去对数市值线性成分, 返回残差。

    #2 中性化报告项: 若 alpha 主要来自行业 tilt 或市值 tilt, 中性化后超额会显著缩水/翻号。
    行业中性=业内去均值(去行业因子); 市值中性=对 log(total_mv) 做一元 OLS 取残差(去市值因子)。
    行业+市值联合中性用 Frisch-Waugh-Lovell(先各自去行业均值, 再对行业残差回归市值残差),
    避免顺序中性在「行业与市值相关」(银行偏大盘/医药偏小盘)时留下交叉残差。
    无市值数据者不扣(保持行业中性值), 避免中性化静默缩样本。
    """
    f = g["f"].astype(float)
    ind = g["industry"].fillna("未知")
    want_sector = "sector" in spec and "industry" in g.columns
    want_size = "size" in spec and "total_mv" in g.columns
    if want_sector and want_size:
        u_f = f - f.groupby(ind).transform("mean")           # f 对行业残差
        logmv = np.log(g["total_mv"].where(g["total_mv"] > 0))
        u_s = logmv - logmv.groupby(ind).transform("mean")   # 市值对行业残差
        valid = u_s.notna()
        if valid.sum() > 10 and u_s.loc[valid].std() > 0:
            x = u_s.loc[valid].values
            y = u_f.loc[valid].values
            b = np.cov(x, y)[0, 1] / np.var(x)
            return u_f - b * u_s.fillna(0.0)
        return u_f
    if want_sector:
        return f - f.groupby(ind).transform("mean")
    if want_size:
        logmv = np.log(g["total_mv"].where(g["total_mv"] > 0))
        valid = logmv.notna() & f.notna()
        if valid.sum() > 10 and logmv.loc[valid].std() > 0:
            x = logmv.loc[valid].values
            y = f.loc[valid].values
            b = np.cov(x, y)[0, 1] / np.var(x)
            a = y.mean() - b * x.mean()
            return f - (a + b * logmv).fillna(0.0)
        return f
    return f


def _missing_audit_day(g: pd.DataFrame, miss: pd.Series) -> dict:
    """单日缺失机制(#1): 缺失 vs 非缺失 在市值/ST/行业上的偏倚。返回单日指标供跨日聚合。

    size_ratio = 缺失股平均市值 / 非缺失股平均市值(1=无偏倚, <1=缺失偏小盘)。
    st_ratio   = 缺失股 ST 占比 / 非缺失股 ST 占比(>1=缺失更偏 ST)。
    industry_top_missing_rate = 缺失集中度: 缺失股中占比最高行业的份额(>0.5=缺失集中单一行业)。
    """
    out = {}
    n_miss = int(miss.sum()); n_pres = int((~miss).sum())
    if n_miss == 0 or n_pres == 0:
        return out  # 无缺失/全缺失 → 无偏倚可算
    if "total_mv" in g.columns:
        logmv = np.log(g["total_mv"].where(g["total_mv"] > 0))
        lm_m = logmv[miss].mean(); lm_p = logmv[~miss].mean()
        if pd.notna(lm_m) and pd.notna(lm_p) and lm_m != lm_p:
            out["size_ratio"] = float(np.exp(lm_m - lm_p))
    if "is_st" in g.columns:
        st_m = float(g.loc[miss, "is_st"].mean()); st_p = float(g.loc[~miss, "is_st"].mean())
        if st_p > 0:
            out["st_ratio"] = st_m / st_p
        elif st_m > 0:
            out["st_ratio"] = 10.0
    if "industry" in g.columns:
        ind = g["industry"].fillna("未知")
        miss_share = ind[miss].value_counts(normalize=True)
        if len(miss_share):
            out["industry_top"] = miss_share.idxmax()
            out["industry_top_missing_rate"] = float(miss_share.max())
    return out


def _aggregate_missing_audit(audit_rows: list) -> dict:
    """跨日聚合缺失机制指标: 逐日指标取均值(市值比/ST比), 行业集中度取均值。"""
    if not audit_rows:
        return {}
    a = pd.DataFrame(audit_rows)
    out = {}
    if "size_ratio" in a:
        sr = a["size_ratio"].dropna()
        if len(sr):
            out["size_ratio_mean"] = float(sr.mean())
            out["size_ratio_p10"] = float(sr.quantile(0.1))
            out["size_ratio_p90"] = float(sr.quantile(0.9))
    if "st_ratio" in a:
        st = a["st_ratio"].dropna()
        if len(st):
            out["st_ratio_mean"] = float(st.mean())
    if "industry_top_missing_rate" in a:
        out["industry_top_missing_rate"] = float(a["industry_top_missing_rate"].mean())
        m = a["industry_top"].mode()
        out["industry_top"] = str(m.iloc[0]) if len(m) else None
    return out


def _missing_mechanism_ok(audit: dict, coverage: float | None) -> tuple[bool, str]:
    """#1 缺失机制闸门(gate 9): 覆盖子集若系统性偏倚(市值/行业/ST), 则 PASS 只在该子集成立, 降级。

    覆盖 >= 80% 时缺失影响可忽略(跳过); 否则任一偏倚超阈值 → 非随机 → FAIL。
    """
    if coverage is not None and coverage >= 0.80:
        return True, "覆盖≥80%缺失可忽略"
    if not audit:
        return True, "无审计数据"
    sr = audit.get("size_ratio_mean")
    if sr is not None and (sr < 0.6 or sr > 1.6):
        return False, f"缺失偏市值({sr:.2f}x)"
    st = audit.get("st_ratio_mean")
    if st is not None and st > 2.0:
        return False, f"缺失偏ST({st:.1f}x)"
    ir = audit.get("industry_top_missing_rate")
    if ir is not None and ir > 0.5:
        return False, f"缺失集中行业({audit.get('industry_top')}:{ir:.0%})"
    return True, "缺失随机"


def _unit_scale_check(df: pd.DataFrame) -> list[dict]:
    """#259 单位标度硬闸: 查「数据标度陷阱」(量纲/单位错) — 这类 bug 让假 alpha 看起来真
    (如科创板 volume 已股却×100 → 100x → 量比假放量)、真信号看起来假 (如 total_mv 存成元 →
    size 量级错)。四个不变量, 全用「明显一个量级错才 fail」的宽阈值, 避免真数据误伤:

      U1 价量自洽: 成交额(元)/成交量 ≈ 未复权收盘 close_nom(VWAP)。成交量单位可能为「股」或
         「手(=100股)」, 故同时按股(amount/volume)与手(amount/volume/100)两种口径取小偏离——
         任一吻合即自洽(并报告探测到的单位); 两个口径都偏 ~99% 才是 ×100 量纲 bug(如 #229 科创板
         volume 已股却×100)。09-12 实测库内 volume 实为「股」而非登记簿声明的「手」。
      U2 市值单位: total_mv 应落在 [1e3, 1e9] 万元(A 股总市值 ~5000万~2.5万亿)。存成元(×1e4)
         上限爆 1e9, 存成亿元(÷1e4)下限跌破 1e3。
      U3 复权口径: 前复权 qfq 以最新日为锚, 故最新日 qfq close ≈ close_nom(应≈0 偏差)。
         显著偏离 = 复权口径错配(拿 nom 当 qfq 或反之)。
      U4 价格量级: close_nom 落在 A 股合理区间 [0.01, 5000] 元。

    缺列自动跳过(不崩、不误报)。返回 [{contract, pass, detail}]。
    """
    checks = []
    n = len(df)
    # U1 价量自洽(VWAP≈close_nom): 只对 amount>0 且 volume>0 且 close_nom>0 的行算。
    # 单位不可知: 股(amount/volume)与手(amount/volume/100)都试, 取较小偏离, 报告探测单位。
    ref = "close_nom" if "close_nom" in df.columns else "close"
    if {"amount", "volume", ref} <= set(df.columns):
        a = df["amount"].to_numpy(dtype=float, na_value=np.nan)
        v = df["volume"].to_numpy(dtype=float, na_value=np.nan)
        c = df[ref].to_numpy(dtype=float, na_value=np.nan)
        m = (a > 0) & (v > 0) & (c > 0)
        if m.sum() > 0:
            dev_gu = np.abs(a[m] / v[m] / c[m] - 1)            # 假设 volume=股
            dev_shou = np.abs(a[m] / (v[m] * 100) / c[m] - 1)  # 假设 volume=手
            dev = np.minimum(dev_gu, dev_shou)
            med = float(np.nanmedian(dev))
            frac_bad = float((dev > 0.30).mean())
            unit = "股" if float(np.nanmedian(dev_gu)) <= float(np.nanmedian(dev_shou)) else "手"
            checks.append({"contract": f"单位: 价量自洽(VWAP≈{ref})",
                           "pass": bool(med < 0.15),
                           "detail": f"中位偏离 {med:.2%}(探测单位={unit}, ref={ref}), "
                                     f"偏离>30% {frac_bad:.1%} (×100/单位错→~99%)"})
    # U2 市值单位(万元)
    if "total_mv" in df.columns:
        tv = df["total_mv"].to_numpy(dtype=float, na_value=np.nan)
        valid = tv[(~np.isnan(tv)) & (tv > 0)]
        if len(valid):
            frac_out = float(((valid < 1e3) | (valid > 1e9)).mean())
            checks.append({"contract": "单位: total_mv 万元量级[1e3,1e9]",
                           "pass": bool(frac_out < 0.30),
                           "detail": f"超界 {frac_out:.1%} (元=×1e4 爆上限, 亿元=÷1e4 破下限)"})
    # U3 复权口径(最新日 qfq≈nom)
    # ⚠ 缺列/无有效行时**显式写 skipped**（pass=True 但可读）：静默不 append 会让
    #   裁剪臂的 checks 列表比全量臂短，读起来像「跑过且通过」。F2 已把 close_nom
    #   放进 PRICE_CORE_COLUMNS，正常路径不会走到 skipped。
    if {"close", "close_nom"} <= set(df.columns):
        latest = df["date"].max()
        m = (df["date"] == latest) & (df["close"] > 0) & (df["close_nom"] > 0)
        if m.sum() > 0:
            dev = (df.loc[m, "close"] / df.loc[m, "close_nom"] - 1).abs()
            med = float(np.nanmedian(dev))
            checks.append({"contract": "单位: 复权口径(最新日 qfq≈nom)",
                           "pass": bool(med < 0.05),
                           "detail": f"最新日 qfq/nom 中位偏离 {med:.2%} (前复权锚最新日, 应≈0)"})
        else:
            checks.append({"contract": "单位: 复权口径(最新日 qfq≈nom)", "pass": True,
                           "detail": "skipped: 最新日没有 close/nom 的有效行"})
    else:
        checks.append({"contract": "单位: 复权口径(最新日 qfq≈nom)", "pass": True,
                       "detail": "skipped: close_nom 未加载（面板未请求该列）"})
    # U4 价格量级(元, 用未复权 close_nom 才是有界的真实价格)
    pcol = "close_nom" if "close_nom" in df.columns else "close"
    if pcol in df.columns:
        c = df[pcol].to_numpy(dtype=float, na_value=np.nan)
        valid = c[~np.isnan(c)]
        if len(valid):
            frac_out = float(((valid < 0.01) | (valid > 5000)).mean())
            checks.append({"contract": f"单位: 价格量级 {pcol}[0.01,5000]元",
                           "pass": bool(frac_out < 0.01),
                           "detail": f"超界 {frac_out:.1%}"})
    return checks


def _data_contract(df: pd.DataFrame, since: str, fvals=None) -> dict:
    """#3 数据契约预检(AlphaSchema「data contracts + leakage rules」× QuantDinger「manifest」借鉴)。

    回测前声明并核对「数据不可违反的不变量」, 作为第一道防线(非唯一防线——覆盖/缺失机制这类
    「未声明的缺陷」由 gate8/gate9 的测量式审计兜底, 见 coverage_min/coverage_std/missing_audit)。

    硬闸只查「数据 bug」类不变量: 时点宇宙/价格健全/因子有限/单位标度。
    不查「无前视因果性」——那由 factor_library 因果纪律保证(机械验证需逐日截断重算, 代价过高,
    属「未声明」层)。available_since 是覆盖起点声明而非因果边界: 因子在其前有值≠泄露(如 ret 动量
    的 qfq 数据起点早于声明起点), 故「声明前有值」只作信息项, 不当硬闸。

    入参 df 须已带列: date/delist/close/open/f。返回 {checks, notes, all_pass, note}。

    fvals（2026-10-17 加；默认 None ⇒ 读 `df["f"]`，**既有调用点逐字节不变**）:
      与 df **同长、同位置顺序**的因子值数组。存在的理由只有一个 —— 让调用方**不必**
      为了喂本函数而把 `f` 写进「还没按 since 过滤」的那一份帧（写它就得先整帧复制一份，
      在本仓 5.4GB 的 panel 上就是一次 5.4GB 的分配）。⛔ 本参数不改变任何判据：
      两个分支最终喂给 C2/C3/信息项的都是同一句 `to_numpy(dtype=float, na_value=nan)`。
    """
    n = len(df)
    checks = []
    # C1 时点宇宙: 退市股按 delist_date 剔除后无残留(声明 + 核对)
    c1 = bool((df["date"] < df["delist"]).all())
    checks.append({"contract": "时点宇宙(无退市后残留)", "pass": c1,
                   "detail": f"残留 {int((~(df['date'] < df['delist'])).sum())}/{n} 行"})
    if fvals is None:
        fvals = df["f"].to_numpy(dtype=float, na_value=np.nan)
    else:
        fvals = np.asarray(fvals, dtype=float)
        if len(fvals) != n:
            raise ValueError(f"_data_contract: fvals 长度 {len(fvals)} != df 行数 {n}")
    sub = (df["date"] >= since).to_numpy() & ~np.isnan(fvals)
    # C2 价格健全: 覆盖子集内 close/open 无负值/无 inf(NaN=停牌缺失, 交下游 fwd_ret.notna 过滤)
    close_a = df["close"].to_numpy(dtype=float, na_value=np.nan)
    open_a = df["open"].to_numpy(dtype=float, na_value=np.nan)
    bad_px = int((sub & ((close_a < 0) | (open_a < 0) | np.isinf(close_a) | np.isinf(open_a))).sum())
    checks.append({"contract": "价格健全(无负值/inf)", "pass": bad_px == 0,
                   "detail": f"违规 {bad_px} 行"})
    # C3 因子有限: 覆盖子集内因子值无 inf(NaN=缺失, 由 gate8/9 覆盖审计管)
    bad_fv = int((sub & np.isinf(fvals)).sum())
    checks.append({"contract": "因子值有限(无inf)", "pass": bad_fv == 0,
                   "detail": f"违规 {bad_fv} 行"})
    # C4 单位标度(#259): 价量自洽/total_mv万元/复权口径/价格量级 — 量纲错属数据 bug(×100 体积
    # 让假 alpha 看起来真), 与 C1-C3 同级硬闸。缺列自动跳过。
    checks.extend(_unit_scale_check(df))
    # 信息项(不硬闸): 因子在声明 available_since 前有值 → 数据起点早于声明起点(声明可能过期,
    # 回测未用满可用历史; 也可能是有意覆盖截断)。属覆盖类观察, 交人判断。
    pre = (df["date"] < since).to_numpy()
    pre_rows = int((~np.isnan(fvals) & pre).sum())
    notes = []
    if pre_rows:
        notes.append(f"因子数据起点早于声明 available_since {pre_rows} 行(声明可能过期, 有更多历史未用)")
    # ⚠⚠ 2026-09-26 加（账本 `#112` / `#148`）：**行业列的时点泄漏必须【出现在输出里】，
    #   而不只是活在那两个消费方的 docstring 里。**
    #
    #   ## 事实（一手核过）
    #   `_load_industry()` 逐字 `SELECT code, industry_sw_l1 FROM stocks` —— **当前快照**，
    #   `stocks` 无生效日列、全库无行业历史表（实测：唯一含 industry 的表是
    #   `sector_performances`，那是【业绩】不是【分类历史】）⇒ ⭐ **无 PIT**。
    #   而 `DEFAULT_NEUTRALIZE = "sector,size"` ⇒ ⭐ **它喂的是每一个因子**的中性化，不只是
    #   `sector_ret`/`sector_rel_ret`（那两个消费方的 docstring 逐字已自认这点）。
    #
    #   ## 为什么是 note ⛔ 不是硬闸
    #   与该字段既有裁决一致（记忆 `finagent-factor-backtester-audit-neutralize` 逐字
    #   「**中性化当报告项不当硬闸** …… 只报告不硬改判决」）⇒ ⭐ 所以这里的正确动作是
    #   **让它可见**，⛔ 不是据此判 FAIL。
    #
    #   ## ⚠ 本 note 的**限度**（⛔ 别读成「已量化危害」）
    #   ⭐ 泄漏的**方向与量级我未核** —— 行业重分类通常不随价格发生，所以它**未必**构成
    #   正向前视；本条只声明「**分组用的是当前快照**」这个事实 + 「未知」桶的实际占比。
    #   ⚠ 「未知」占比是真问题的一半：`_neutralize_cross` 用 `fillna("未知")` 把它当**一个正常组**
    #   去均值，而这些是 3,414/8,617 只**彼此无关**的股票（实测：NULL 1863 + '待分类' 1551）
    #   ⇒ ⭐ 对这个桶的「行业中性化」**接近于做一个全市场去均值**。⚠ 这一层是**新观察**，
    #   既有守卫 `industry_top_missing_rate` **测不到它** —— 那个守卫测的是「**缺失股中**
    #   占比最高行业的份额」（见其 docstring），⛔ 不是「某个桶占**整个截面**多少」。
    if "industry" in df.columns:
        # R0b 内存：⛔ 不要先 `to_numpy(dtype=object)` 整帧再 `[sub]` —— 11.9M 行会被
        #   逐行转成 Python str（~700MB 瞬态），而这里只需要 sub 子集的「未知」占比。
        #   直接按布尔掩码取 Series，口径/数值不变（Arrow 字符串比较 == "未知"）。
        sub_ind = df["industry"][sub]
        if len(sub_ind):
            unk = float((sub_ind == "未知").mean())
            notes.append(
                f"行业中性化用【当前快照】(无 PIT): stocks.industry_sw_l1 无生效日; "
                f"本次覆盖子集里 '未知' 桶占 {unk:.1%}"
                + (f"; 该桶 ≥{unk:.0%} 时「行业中性」接近于全市场去均值" if unk >= 0.3 else ""))
    hard = all(c["pass"] for c in checks)
    return {"checks": checks, "notes": notes, "all_pass": hard,
            "note": "硬闸=数据bug(时点宇宙/价格/因子非有限/单位标度); 覆盖类未声明缺陷由 gate8/9 测量审计兜底"}


def _verdict(res: dict) -> dict:
    """多闸门单判决(AAR「几何平均计分」的教训): 任一闸门不过 → 整体 FAIL。

    避免「只盯单指标(如 test 超额)」的爬榜式自欺。闸门:
      1. test 超额 > 0 且 |t| >= 2(有统计意义)
      2. test 超额 > 双边摩擦(ROUNDTRIP_COST, 扣费后仍正)
      3. train 与 test 超额同号(样本外不反转)
      4. 子区间符号一致率 >= 0.75(非单段运气)
      5. 置换 p < 0.05(非横截面噪声); 未达置换门槛(t<1.5)记 FAIL
      6. (仅组合)vs 最强单分量增量 > 0(组合有增量, 单因子跳过此闸门)
      7. DSR >= 0.95(去膨胀: 观测 Sharpe 需显著高于「累计搜索 T 次后的期望极值」)
      8. 覆盖 >= 20%(覆盖子集因子的 PASS 不可外推; 全样本逐日覆盖率均值)
      9. 缺失机制随机(覆盖子集无系统偏倚: 市值/行业/ST)
     10. 数据契约(时点宇宙/价格健全/因子有限/单位标度, 任一违反=数据bug)

    返回 {"verdict": PASS|FAIL, "failed_gates": [...], "dsr": float|None,
          "trial_count": int, "gates": [{gate,pass}], "direction_signal": +1|-1|None}。

    ⭐ 2026-10-08（用户签字的冻结面②订正案，见 docs/anchor/MECH-FROZEN.md 第六次解冻）:
    `direction_signal` 是**测量字段** —— ⛔ 不参与任何闸门、⛔ 不改变 PASS/FAIL, 上面 11 道闸一字未改。
    它 = 该因子在 test 上**实测**的方向(|te_t|>=2 时按 sign(te_ex) 给 ±1, 否则 None)。
    ⚠ 与 `res["direction"]`(先验方向, 来自 FACTOR_DIRECTION)**不是一回事**: 那是「我们赌的方向」,
    这是「数据说话的方向」。权威源只此一处 ⇒ 下游(MC-1/报告层/脚本)只消费, ⛔ 不各自重新推导。
    """
    te = res.get("test", {}) or {}
    tr = res.get("train", {}) or {}
    gates = []
    te_ex = te.get("excess_per_horizon", 0.0) or 0.0
    te_t = te.get("excess_t", 0.0) or 0.0
    gates.append(("test超额>0且|t|>=2", te_ex > 0 and abs(te_t) >= 2))
    # ⭐ 2026-10-08 MC-2(用户签字的冻结面②订正案): 新增【测量字段】direction_signal。
    # ⛔ 不改上面那道闸、⛔ 不改任何闸 —— 只把「数据说的方向」显式记下来(闸① 的逻辑是单边的,
    #   一个**显著为负**的因子在判决上无法与「不显著」区分; 本字段把这个区别记成可机读的值)。
    # 边界按定义锁死: |t| = 2 算显著(用 >=); te_ex == 0 时**不宣布方向**(None, ⛔ 不默认成 -1)。
    # 权威源 = 与闸① 同一个输入(te_ex / te_t), **只在这里算这一次**。
    direction_signal = None
    if abs(te_t) >= 2:
        if te_ex > 0:
            direction_signal = 1
        elif te_ex < 0:
            direction_signal = -1
    # 缺陷3b + F1: 成本闸门 = 动态成本后净超额显著为正(net t>=2)。旧版只看 net>0, 会放过
    # 「毛显著(t>=2)但净不显著」的因子(如 analyst_upside 净+0.114% t1.11), 见 [[finagent-net-gate-significance-flaw]]。
    te_net = te.get("excess_net_per_horizon")
    te_net_t = te.get("excess_net_t")
    gates.append(("test动态成本后净超额显著为正(net_t>=2)",
                  te_net is not None and te_net > 0
                  and te_net_t is not None and te_net_t >= 2))
    gates.append(("train/test同号", (te_ex > 0) == ((tr.get("excess_per_horizon", 0.0) or 0.0) > 0)))
    stab = res.get("stability", {}) or {}
    sfc = stab.get("sign_consistent_frac")
    gates.append(("子区间符号一致>=0.75", sfc is not None and sfc >= 0.75))
    pv = res.get("p_value_permuted")
    gates.append(("置换p<0.05", pv is not None and pv < 0.05))
    vs = res.get("vs_best_single")
    if vs is not None:
        gates.append(("vs最强单分量有增量", (vs.get("increment", 0.0) or 0.0) > 0))
    # Gate 7 (A6): DSR 去膨胀 —— 累计搜索 T 次后, 观测 Sharpe 是否仍显著高于噪声期望极值
    te_std = te.get("excess_std")
    sr = (te_ex / te_std) if te_std else None
    n_trials = DSR_N_TRIALS   # 固定族大小, 不再用全局单调计数器(见常量处 09-17 修 #8 说明)
    dsr = _deflated_sharpe(sr, te.get("n_eff", te.get("n_dates", 0)), te.get("excess_skew"),
                           te.get("excess_kurt"), n_trials)
    gates.append((f"DSR>=0.95(去膨胀,T={n_trials})", dsr is not None and dsr >= _DSR_MIN_PROB))
    # Gate 8 (覆盖率哨兵): 覆盖子集因子的 PASS 不可外推
    cov = (res.get("full", {}) or {}).get("coverage")
    gates.append(("覆盖>=20%(非覆盖子集因子)", cov is not None and cov >= COVERAGE_MIN))
    # Gate 9 (#1 缺失机制审计): 覆盖子集系统性偏倚(市值/行业/ST) → 降级
    g9_ok, g9_note = _missing_mechanism_ok(res.get("missing_audit") or {}, cov)
    gates.append(("缺失机制随机(覆盖子集无系统偏倚)", g9_ok))
    # Gate 10 (#3 数据契约): 声明的不变量(时点宇宙/价格健全/因子有限)任一违反=数据bug
    dc = res.get("data_contract") or {}
    gates.append(("数据契约(时点宇宙/价格健全/因子有限)", bool(dc.get("all_pass", True))))
    # Gate 11 (#4 容量/流动性): 信号股中位日成交额 >= 硬下限, 否则微盘幻想无法部署真金。
    # 用 full(全样本)口径, 与 coverage 一致 —— 容量是因子本身的属性, 不看 test 切分。
    cap = (res.get("full", {}) or {}).get("capacity_med_amount")
    gates.append(("容量闸门(选中股中位日成交额>=1000万)", cap is not None and cap >= CAPACITY_MIN_AMOUNT))
    failed = [name for name, ok in gates if not ok]
    # 盲区①稀疏窄通道: 覆盖 5%~20% 且除覆盖闸门外全过、覆盖子集无偏(gate9)、容量够(gate11)
    # → NARROW(非 FAIL)。不是降门槛 —— 覆盖 <20% 的 alpha 确实不可外推全市场; 只是把它从
    # 「死」改成「窄而真」的候选, 交人审走子集宇宙独立验证(observe-first, 不自动升级)。
    # ⚠ 2026-09-24 订正（地板 5%→3%）：原写「dt_inst_net 覆盖 3.7% < 5% 下界, 仍 FAIL」——
    #   **3.7% > 3% ⇒ 它的覆盖【现在】落在窄通道区间内**。✅ **但它仍不翻 NARROW，理由变了**：
    #   实测 `scripts/_nw_t_rerun_results.jsonl` 里它三个 horizon 的 `failed_gates` **都含
    #   `DSR>=0.95(去膨胀)`** ⇒ **除覆盖外【有】别的失败门** ⇒ NARROW 四条件不满足。
    #   ⇒ ⭐ 记忆 `finagent-factor-evolution-unidle.md:17` 那条「**窄通道不复活 regime 顺风因子**」
    #     **仍然成立**，⛔ 只是**成立的理由**从「被 5% 地板卡住」换成了「**DSR 不过**」。
    #   ⇒ 本次改动的**真实影响面 = 恰好 1 个对象**（`smart_analyst high h=5`）。
    narrow_note = None
    if cov is not None and COVERAGE_SPARSE_MIN <= cov < COVERAGE_MIN:
        other_failed = [n for n in failed if n != "覆盖>=20%(非覆盖子集因子)"]
        if (not other_failed and g9_ok
                and cap is not None and cap >= CAPACITY_MIN_AMOUNT):
            narrow_note = (f"窄通道候选: 覆盖 {cov:.0%} < {COVERAGE_MIN:.0%}, alpha 仅在覆盖子集内成立、"
                           f"不可外推全市场; 需在子集宇宙内独立验证 + 独立容量账本 + 高换手预算。")
    # 盲区①地板重评(机制, 非注释): 覆盖落在**地板之下**但 DSR 通过(真技能) → 地板可能偏高,
    # 该「窄而真」候选被地板误杀(当前判 FAIL)。告警促人审重评 COVERAGE_SPARSE_MIN。
    # ⚠ 2026-09-24 改：原式为 `0.03 <= cov < COVERAGE_SPARSE_MIN`（硬编码 3% 下界）。
    #   地板 0.05→0.03 后，该式退化成 `0.03 <= cov < 0.03` = **恒空**（一条恒假守卫）。
    #   ⇒ 改为 **`cov < COVERAGE_SPARSE_MIN`（去掉那个同样没有出处的 3% 下界）**：
    #     语义不变（「被地板误杀 且 DSR 通过」），**不再是恒空**，且**比原来更一般**
    #     （原来会漏掉 < 3% 的真技能候选）。⛔ 不引入任何新阈值。
    if (cov is not None and cov < COVERAGE_SPARSE_MIN
            and dsr is not None and dsr >= _DSR_MIN_PROB):
        logger.warning(
            f"覆盖 {cov:.1%} 在地板 {COVERAGE_SPARSE_MIN:.0%} 之下且 DSR={dsr:.2f} 通过 → 触发"
            f"NARROW 地板重评(该因子或为「窄而真」被地板误杀, 需基于窄而真因子真实覆盖分布重评 "
            f"COVERAGE_SPARSE_MIN；审查条款见其定义处)")
    # regime 不变性软告警(非闸门): 双轨(MA200牛熊/逐年) 任一出 sign_flip/one_sided/fading 即 warning。
    # 只告警+建议降权, 不自动改判决(observe-first, 见 [[finagent-regime-dependence-verdict]])。
    rs = res.get("regime_stability") or {}
    regime_warning = rs.get("warning")
    # V3 PBO 软告警(observe-first): 过拟合概率高 → 建议降权, 不改判决(同 regime_warning)。
    # 见 [[negative-claim-gate]]: 不升硬闸, 先观察 N 因子 PBO 分布再定门槛。
    ov = res.get("overfit") or {}
    overfit_warning = None
    if isinstance(ov, dict) and ov.get("pbo") is not None:
        if ov["pbo"] > 0.5:
            overfit_warning = (f"PBO={ov['pbo']} (CPCV 过拟合概率高: 多数重切路径超额在样本外"
                               f"翻号/≤0, 单次 70/30 切分可能漏判)")
    # #3 中性化红队反证(软告警, 非闸门): 判决 PASS 但行业/市值中性化后 alpha 翻号或不显著 → 该 alpha
    # 极可能来自暴露(小盘/行业 tilt), 而非可持仓的纯选股能力。只告警不改判决(observe-first)。
    neutralize_warning = None
    ne = res.get("neutralized_test_excess")
    nt = res.get("neutralized_test_t")
    if ne is not None or nt is not None:
        if (ne is None or ne <= 0) or (nt is None or abs(nt) < 2):
            neutralize_warning = (f"中性化后风险调整 alpha 未站稳: excess={ne}, t={nt}。"
                                  f"PASS 的原始 alpha 可能主要来自 {res.get('meta', {}).get('neutralize')} 暴露, "
                                  f"非纯选股能力(见 [[finagent-nw-t-regime-harness]])。")
    # 负面结论闸门: FAIL ≠ 「已死」。提醒下「已死」前确认源空间/维度穷举(见 [[negative-claim-gate]])。
    claim_note = None
    if failed:
        claim_note = ("FAIL 是「本窗口/本方向/本数据源」结论, 非「已死」。下「已死」前确认: "
                      "①该因子底层数据域是否还有别的源没试(见 src/utils/negative_claim_gate.SOURCE_REGISTRY); "
                      "②是否测了多持有期多方向; ③覆盖缺口是否系统性(gate8/9 已查)。")
    verdict = "PASS" if not failed else ("NARROW" if narrow_note else "FAIL")
    return {"verdict": verdict,
            "failed_gates": failed,
            "dsr": dsr,
            "trial_count": n_trials,
            "gates": [{"gate": n, "pass": ok} for n, ok in gates],
            "direction_signal": direction_signal,
            "claim_note": claim_note,
            "narrow_note": narrow_note,
            "regime_warning": regime_warning,
            "overfit_warning": overfit_warning,
            "neutralize_warning": neutralize_warning}


def _series_t(values: np.ndarray, lags: int | None) -> tuple[float, float]:
    """逐日超额序列的显著性: 返回 (NW t, naive t)。

    NW t 校正重叠窗口自相关(09-07 实测 h=5/10/20 裸 t 夸大 2.0x/2.5x/3.9x, 见
    [[finagent-regime-dependence-verdict]]); naive t 保留作透明对照。lags=None 时退化 naive。
    """
    v = np.asarray(values, dtype=float)
    n = len(v)
    sd = v.std(ddof=1)
    naive = float(v.mean() / sd * np.sqrt(n)) if sd > 0 else 0.0
    if lags is None or n < 2 or sd == 0:
        return naive, naive
    nw_t, _ = ri.newey_west_t(v, lags)
    return float(nw_t), naive


def _n_eff(values: np.ndarray, lags: int | None) -> int:
    """重叠窗口序列的有效样本数 n_eff = n·g0/s, 与 newey_west_t 同源保证一致。

    DSR 去膨胀用名义 n_dates 会低估自相关带来的过度自信; n_eff 把「有效下注次数」缩到真实
    独立样本数(09-07 实测 h=20 时 n_eff/n 低到 6.5%)。lags=None 时 n_eff = n。
    """
    v = np.asarray(values, dtype=float)
    n = len(v)
    if lags is None or n < 2:
        return n
    _, var_mean = ri.newey_west_t(v, lags)  # 复用同源 HAC 方差(含 MAX_LAG 钳制)
    if not var_mean or var_mean != var_mean or var_mean <= 0:
        return n  # 负/零/NaN 长程方差 → 退回名义 n(保守下限)
    n_eff = float(v.var()) / var_mean  # v.var()=g0=Σc²/n; n_eff = n·g0/s = g0/var_mean
    return max(int(round(n_eff)), 1)


class FactorBacktester:
    def __init__(self, db_path: str = DB, horizon: int = 5, pit_columns="all",
                 columns: set[str] | None = None, sample_every: int = 1):
        self.db_path = db_path
        self.horizon = horizon
        # ⚠ "all" = `finance_pit` 的 13 列全都 join 进面板（⛔ 与 2026-10-31 之前的行为逐字相同）。
        #   传 tuple/空 tuple ⇒ 只 join 那几列 / 一列都不 join（建面板更快更省，见 `attach_pit`）。
        self._pit_columns = pit_columns
        # R0b 列裁剪 / 日采样：None + 1 ⇒ **逐字**回到 2026-12 之前的行为。
        self._columns = None if columns is None else set(columns)
        self._sample_every = int(sample_every)
        if self._sample_every < 1:
            raise ValueError(f"sample_every 须 >=1，得到 {sample_every}")
        self._cache = {}
        # F3：组合回测期间持有面板（`vs_best_single` 复用同一份），结束后释放。
        self._hold_panel = 0
        # 验收计数：本实例真正构建面板的次数（缓存命中不增）。
        self._data_builds = 0

    def _data(self):
        _key = (None if self._columns is None else frozenset(self._columns),
                self._sample_every)
        if "df" in self._cache and self._cache.get("cache_key") == _key:
            return self._cache
        self._data_builds += 1
        c = sqlite3.connect(self.db_path); c.execute("PRAGMA busy_timeout=5000")
        df = _load_qfq(c, pit_columns=self._pit_columns,
                       columns=self._columns, sample_every=self._sample_every)
        st_codes = _load_st_codes(c)
        delist = _load_delist(c)
        ind = _load_industry(c)
        c.close()
        df["is_st"] = df["code"].isin(st_codes)
        df["delist"] = df["code"].map(delist).fillna("9999-12-31")
        df["industry"] = df["code"].map(ind).fillna("未知")
        # ⚠⛔ 不要在这里 `.copy()`（2026-10-10 实测删）：此刻 df 已 58 列 / 实测 5,386MB，
        #   而 `df[mask]` 本身**就已经是一份独立的帧**（pandas 3.0 CoW：掩码取值 = take，
        #   非视图）⇒ 再 `.copy()` 是把整个 5.4GB 帧**再复制一份**。
        #   实测（单进程、同一脚本、唯一变量是这个 .copy()）：
        #     带 .copy() = 死在 `df[mask]` 之后（rss 5,917 时被杀，整条 `_data()` 峰值 ~12.2GB）
        #     去掉      = 存活，整条峰值 rss 5,911MB（logs/tmp/_gate9full/tailstep_*）
        #   ⚠ 本过滤当前**一行都不剔除**（全面板 11,217,234 == 11,217,234，非抽样）——
        #     退市日之后的价格行在源 `stock_daily_qfq` 里就不存在（`_load_delist` 的 439 个 code
        #     有 254 个命中面板，但 `date >= delist` 的行实测 = 0）⇒ 去掉 .copy() 零语义风险。
        df = _drop_rows_after_delist(df)
        self._cache = {"df": df, "st_codes": st_codes, "cache_key": _key}
        return self._cache

    def release_panel(self) -> None:
        """释放缓存的面板；下一次 ``_data()`` 会按需重建（R0b）。

        用途：研究者先用「1/5 交易日 × 全部家族」的面板做新颖性筛查，再用
        **另一个**裁剪实例做判决回测。两块面板不应同时常驻 —— 回测前调一次本方法。
        ⚠ 只释放 ``df``；``st_codes`` 等小对象保留。语义不变（重建同一份数据）。
        """
        self._cache.pop("df", None)

    def _release_after_composite(self) -> None:
        """组合回测结束：放下 hold 计数；裁剪实例在最后一个 hold 结束时释放面板。

        F3：`backtest_composite` 在 `vs_best_single` 期间持有同一份面板（否则每个分量
        `self.backtest` 都会因 one-shot 释放而重建 ⇒ `_data()` 多次）。验收断言
        `_data_builds == 1`。
        """
        self._hold_panel = max(0, self._hold_panel - 1)
        if self._columns is not None and self._hold_panel == 0:
            self.release_panel()

    def attach_pit(self, columns="all") -> pd.DataFrame:
        """面板建好之后，按需把 `finance_pit` 的因子列 as-of join 进去（⛔ 不重建面板）。

        ⚠ 为什么要有这一条：13 列若在 `_load_qfq` **内部** join，会**叠加在建面板的 merge 瞬态峰值上**
          —— 2026-10-31 04:16 实测：面板建到 rss=**7.55 GB** 仍未返回，被 2.0 GB 水位线杀。
          `_data()` 返回之后帧已收敛，此时再加只付**常驻**（实测 8.2 B/行/列）。
        ⚠ 只加列：`report_date` 由 `_join_pit_columns` 原样还回 fi 口径（同 `_load_qfq` 内那条路）。
        ⚠ 已经存在同名列 ⇒ 视为已接上，直接返回（避免重复 join 白吃一份瞬态）。
        """
        data = self._data()
        df = data["df"]
        want_all = columns == "all"
        have = [x for x in finance_pit_factors.COLUMNS if x in df.columns]
        if want_all and len(have) == len(finance_pit_factors.COLUMNS):
            return df
        c = sqlite3.connect(self.db_path)
        c.execute("PRAGMA busy_timeout=5000")
        try:
            pit = finance_pit_factors.load_pit_panel(c)
        finally:
            c.close()
        if not want_all:
            want = [x for x in columns if x in pit.columns]
            pit = pit[["code", "report_date", "avail_date", *want]] if want else pit.iloc[0:0]
        df = _join_pit_columns(df, pit)
        self._cache["df"] = df
        return df

    # ── 共享骨架 ────────────────────────────────────────────────────────────

    def _backtest_series(self, df: pd.DataFrame, fv: pd.Series, since: str,
                         direction: str, selection: float, h: int,
                         sellable_exit: bool = True, dynamic_cost: bool = True,
                         entry_lag: int = 1, neutralize: str | None = None,
                         cost_scale: float = 1.0):
        """给定因子值 Series(与 df 同 index), 从对齐前向收益到逐日横截面选股。

        sellable_exit(缺陷3a): 出场日跌停顺延到首个可卖日收盘(默认真实口径, 不再假设跌停日能卖)。
        dynamic_cost(缺陷3b): 成交额分层动态成本(小成交额股成本更高), excess_net = 扣除后净超额。
        neutralize(#2): 'sector,size' 之类, 逐日对因子做行业/市值中性化, 报风险调整后 alpha(报告项)。
        cost_scale(#260): 成本整体缩放(BASE/ILLIQ/CAP 同乘), 供成本敏感性重判——成本高估(旧 ~2×)会
          把薄 alpha 误杀成假阴性, ±50% 重跑看净超额是否对成本稳健。

        返回 (r, raw, audit, contract):
          r        = DataFrame[date,excess,top_ret,bench_ret,ic,n_sel,n_all,cost_top,excess_net,
                               (+excess_neutral/excess_net_neutral 当 neutralize)], 按 date 升序
          raw      = {date: (sel_mask, fwd_ret_array)} 供置换检验(当日内乱序, 用毛收益测信号强度)
          audit    = 缺失机制聚合 dict(市值/ST/行业偏倚), 供 gate 9
          contract = 数据契约预检 dict(时点宇宙/数据起点/价格健全/因子有限), 供 gate 10
        """
        # ⚠⚠ 2026-10-17 修 OOM（换掉了原来的 `df = df.copy(); df["f"] = ...`）：
        #   旧写法在 5.4GB panel 上要多做**两次整帧 copy**（本函数开头一次 + `date>=since` 后一次）。
        #   实测（真实库子集、每个变体**独立进程**、只量本函数段内的 RSS 增量；`scripts/_probe_backtester_oomfix_rss.py`）：
        #     437,190 行：旧 +555MB / 只删 copy +281MB（1.97×）
        #   3,587,553 行（四态，同一台机同一天，逐级加改动）：
        #     旧（2 次整帧 copy）          +5,223MB
        #     ① 去掉两处 copy（全 58 列）  +2,660MB
        #     ② + 末端裁列 58→7            +1,406 / +1,560MB（两次独立运行，RSS 抖动 ~10%）
        #     ③ + 序言裁列 58→10（本处）    **+668MB**   ← 旧/新 = **7.8×**
        #   ⇒ **全表已实测**（2026-10-17，面板 11,243,303 行 × 58 列；`--cut 999999` 注入的是
        #      `code < '999999'`，而加载行数与全表 `COUNT(*)` 都是 11,243,303 ⇒ 就是全表）。
        #      **独立进程跑了 4 次**：`_backtest_series` 段增量 **+2,084 ~ +2,692MB**；
        #      **整进程峰值 7,911 / 8,596 / 8,609 / 8,610MB**（⚠ **单次读数不可信** —— RSS 在同机
        #      不同进程间抖动 ~700MB，分配器不归还 OS ⇒ 要用**背靠背成对**跑比，别跨时段比单次）
        #      ⇒ 规划值取 **≈8,600MB**，本机 16,065MB 上余量 ≈ **7.5GB** ✓，四次都 r=1638 行、无 OOM。
        #      ⚠ 事前外推（段 2,093MB / 峰 8,400MB）落在实测区间内，但**段增量一度偏低 29%**
        #        ⇒ 外推只给量级，⛔ 别当实测。
        #      本机 `psutil.virtual_memory().total` = **16,065MB**（= 15.7 GiB = 16.85 GB **十进制**；
        #      ⚠ 记忆 `finagent-factorpnl-rebuild-oom-fix` 里写的「16.8GB」是同一个数换了单位）
        #      ⛔ 全量一律用 **MB** 比，别在 GiB/GB 之间换（差 7.4%，正落在这种判断的边界上）。
        #      ⚠ 旧版在 11.24M 行上按 186 B/行 估计段增量 ≈16GB > 16,065MB ⇒ 与 09-24 的 OOM 现场
        #        （`Unable to allocate 4.43 GiB`、Free=46MB）**同向吻合**（⛔ 旧版未做全量实测）。
        #   那两句 copy 的**唯一作用**是「别把 `f` 写进调用方的帧」
        #   （`backtest()` 传进来的是 `self._data()["df"]` 这份**缓存帧**；`scripts/k3_pbo_only.py`
        #   传 `df_raw` 且**调用后复用**）⇒ 契约必须保住，⛔ 不能靠「删掉 copy」来省内存。
        #   ⇒ 改成**先过滤、再在过滤出来的那份上写 `f`**。保住契约的是 pandas 3.0（实测 3.0.5）
        #      的 **CoW 恒定开启**：对任何派生帧的写入都会先复制共享块 ⇒ 父帧不可能被改到。
        #      ⚠ 这条**不是靠读文档断言的**，是行为实测：`test_backtest_series_does_not_pollute_input_frame`
        #      在 **keep 全 True**（最容易被当成"同一份"）的情形下断言 `panel.equals(快照)` 通过。
        #   ⇒ `_data_contract` 需要「未过滤帧 + f」才能查 `date < since` 的前视 ⇒ 走它的 `fvals=`
        #      参数，由它自己算掩码（⛔ 不为喂它而把 `f` 写进调用方的帧）。
        fvals = fv.to_numpy(dtype=float, na_value=np.nan)
        contract = _data_contract(df, since, fvals=fvals)  # #3 数据契约预检(在 date>=since 过滤前, 才能查前视)
        # ⚠⚠ 2026-10-17 列裁剪 (II)：`_data_contract` 之后，本函数**从头到尾只读下面这 10 列**。
        #   逐列出处：`_add_calendar_aligned_forward` 读 date/code/open/change_pct/pre_close/close；
        #   `_sellable_exit_close` 读 code/close/change_pct + `_limit_pct_by_code` 的 code/is_st；
        #   末段循环读 date/f/fwd_ret/cost/amount/total_mv/is_st/industry。
        #   ⇒ 与行过滤**合并成一次 `.loc[mask, cols]`**（分两步做会多分配一份中间帧）。
        #   实测（3,587,553 行子集，逐步探针跑两次）：③ 原本是全函数**第二大**的分配 **+1,093MB**；
        #   只取 10/58 列后降到 **+168 / +237MB**（两次运行；RSS 抖 ~10%，同一探针
        #   `_probe_backtester_steps.py`）。⚠ 逐步探针的全函数总计 +707MB 与
        #   `_probe_backtester_oomfix_rss.py` 的 +668MB 是**两把尺子**（前者从「预置 fv 后」起、
        #   累加步内瞬时；后者独立进程量 peak-base），差 6% 属正常，⛔ 别当成矛盾。
        #   ⚠ 用 `if c in df.columns` 逐个筛，是为了不在**列更少的调用方帧**上抛 KeyError
        #      （`_missing_audit_day` 本来就用 `"total_mv" in g.columns` 容忍缺列 ⇒ 这里同一种宽容）。
        FWD_COLS = ("code", "date", "open", "close", "pre_close", "change_pct",
                    "is_st", "amount", "total_mv", "industry")
        cols = [c for c in FWD_COLS if c in df.columns]
        keep = (df["date"] >= since).to_numpy()
        df = df.loc[keep, cols]
        df["f"] = fvals[keep]

        # ⚠ inplace=True（2026-10-10；2026-10-17 更新前提）：上面 `df = df[keep]` 已 mask 出一份
        #   **独立帧**，`df` 是本函数私有对象、其后只被重绑定 ⇒ 让 `_add_calendar_aligned_forward`
        #   就地写 `pos`，省一次整帧复制。
        #   ⛔ `_add_calendar_aligned_forward` **自己**那句 copy 不能删 —— 别处（k3_pbo_only 等）
        #   要「调用后复用原帧」；本处省内存靠的是 inplace 参数，⛔ 不是靠改那个函数的默认值。
        # R0b 内存：**转移所有权**再调用 —— 先 `del` 调用方的局部绑定，实参只由形参持有
        # ⇒ `_add_calendar_aligned_forward` 在第一次 merge 后 `del df` 就能真正释放这份
        # 输入帧；否则调用方的局部会一直背到函数返回（同 `backtest()` 里 `data.pop("df")`）。
        _align_owned = [df]
        del df
        df = _add_calendar_aligned_forward(_align_owned.pop(), h, entry_lag, inplace=True)
        del _align_owned
        if sellable_exit:
            df["fwd_close"] = _sellable_exit_close(df, h)
        df["fwd_ret"] = df["fwd_close"] / df["entry_open"] - 1.0

        lim = _limit_pct_by_code(df)      # 09-19: 逐行→按唯一code映射, 9x
        # 量纲对齐: lim 是百分数(10.0=10%), entry_gap 是分数(0.10=10%), 必须 /100 对齐。
        # 原 bug: entry_gap(分数) 与 (lim-0.3)(百分数) 比较恒成立 → 一字涨停开盘(0.10<9.7)
        # 仍判可买, S1「一字涨停开盘排除」的可买性闸门被静默击穿 → 涨停开盘按开盘价成交 = 幻影前向收益。
        lim_frac = (lim - 0.3) / 100.0
        if entry_lag == 0:
            # 当日开盘入场: 用开盘跳空(开盘即知)判可买, 不用全日 change_pct(收盘才知=未来函数)。
            # 排除一字跌停(做多低开时错杀过滤器)与一字涨停(开盘已封死买不进)。
            g = df["entry_gap"]
            buyable = g.notna() & (g > -lim_frac) & (g < lim_frac)
        else:
            # S1 修复(09-10): 旧版用 entry_chg(入场日全日涨跌幅, 收盘才知=未来函数)判涨停不可买,
            # 双向偏误——①开盘一字涨停、盘中开板、收盘非涨停→被判可买(乐观, 实际开盘买不进);
            # ②开盘非涨停、盘中封板、收盘涨停→被判不可买(保守, 实际开盘能买)。改用开盘即知的
            # entry_gap(open/pre_close-1, 09:25 竞价已定): 一字涨停开盘(gap≈+lim)正确排除;
            # 跌停开盘(gap 深负)不排除(有卖盘可买, 做多信号本就允许低开)。NaN entry_gap(停牌/送转
            # 断点 pre_close 缺失)保守排除(旧版 fillna(0) 把缺失误判为可买)。
            buyable = df["entry_gap"].notna() & (df["entry_gap"] < lim_frac)
        # ⚠ 2026-10-17 去掉这里那句 `.copy()`（同 10-10 在 `_data()` 删掉的那处，同一理由）：
        #   而这句 copy 是**第二次**整帧复制（~5.1GB）。语义不变，省一次整帧分配。
        #   ⚠ 判据不是「读起来该不该 copy」，是「它的父帧还有没有别人持有」——此处 `df` 只被本函数
        #      重绑定，且上游已 `df[keep]` 出独立帧 ⇒ 无。
        # ⚠⚠ 2026-10-17 同一步**再裁列**（`scripts/_probe_backtester_steps.py` 实测驱动）：
        #   在 3,587,553 行子集上逐步量 RSS，本步是全函数**最大的一次瞬时分配 +1,296MB**
        #   （③`df[keep]` +1,093 · ⑤对齐 +450 · ⑥可卖出场 +419 · ⑧可买性 +418）。
        #   而下面那个 `for d, g in df.groupby("date")` 循环体只读 **7 列**
        #   （`date/f/fwd_ret/amount/total_mv/is_st/industry`，另加本步之后才算的 `cost`）——
        #   58 列里有 51 列在这里就死了。⇒ 用 `.loc[mask, KEEP]` 一次完成「行过滤 + 列裁剪」，
        #   只分配那 7 列（实测见 10-17 的 stepsprobe 前后对照）。
        #   ⛔ 改 KEEP 前必须核对三处消费方：`_missing_audit_day`（按 `"total_mv" in g.columns` 之类
        #      **有/无**决定算不算 size/st/industry 偏倚 —— 少一列会**静默**少一个审计指标）、
        #      `_neutralize_cross`（`industry` + `total_mv`）、以及循环体里的 `sel[...]`。
        #      ⚠ 这三处的静默退化正是 `_probe_backtester_oomfix_equiv.py` 逐格比 `audit` 在守的东西。
        # ⚠ 掩码走 `.to_numpy()`：`.loc` 收到 **Series** 会按 index 对齐，而调用方传进来的帧
        #   可能带非唯一 index（`k3_pbo_only.py` 那条路径拼过帧）⇒ 对齐会抛
        #   `cannot reindex on an axis with duplicate labels`。转成 ndarray 后是**纯位置**语义，
        #   与旧写法 `df[boolean_series]` 在 index 正常时逐行相同（等价性探针逐格比过）。
        # ⚠ KEEP 按**存在列**过滤：调用方帧可能只有 7 列的一个子集（`_data_contract` /
        #   `_missing_audit_day` 本来就用「有/无」决定算不算审计项）。直接 `.loc[..., KEEP]`
        #   在缺列时抛 KeyError，与上游的宽容口径不一致。
        _KEEP_WANT = ["date", "f", "fwd_ret", "amount", "total_mv", "is_st", "industry"]
        KEEP = [c for c in _KEEP_WANT if c in df.columns]
        # R0b 内存：行过滤**之前**就把循环不再读的列就地丢掉（对齐后约 10 列 × 10.2M 行，
        # 其中 `code` 这个字符串列 ~140MB）。这样下面 `.loc[mask, KEEP]` 只分配 7 列，
        # 不再与「完整对齐帧」同时常驻 —— psutil + 主线程栈采样把峰值定位到
        # `take/reindex_indexer`（对齐帧 + KEEP 新帧同时活着）。语义：这些列**此后无人读**
        # （`_sellable_exit_close` / `_limit_pct_by_code` / `buyable` 都已在这一行之前算完）。
        _drop_before_loop = [c for c in df.columns if c not in KEEP]
        if _drop_before_loop:
            df.drop(columns=_drop_before_loop, inplace=True)
        df = df.loc[(df["fwd_ret"].notna() & buyable).to_numpy(), KEEP]

        if dynamic_cost:
            amt = df["amount"].where(df["amount"] > 0)
            daily_med = df.groupby("date")["amount"].transform("median")
            # 印花税时段分档(#60): df["date"] 是 YYYY-MM-DD str(字典序==时间序), 直接比较。
            base = np.where(df["date"] < STAMP_DUTY_CUTOFF, BASE_COST_PRE, BASE_COST)
            df["cost"] = (base * cost_scale + ILLIQ_COST * cost_scale * (daily_med / amt)).clip(upper=COST_CAP * cost_scale)
        else:
            df["cost"] = ROUNDTRIP_COST

        rows = []
        audit_rows = []
        raw = {}
        for d, g in df.groupby("date", sort=False):
            if len(g) < 30:
                continue
            n_uni = len(g)  # 可交易宇宙(含因子缺失的股票)
            audit_rows.append(_missing_audit_day(g, g["f"].isna()))  # #1 缺失机制(全宇宙)
            g = g[g["f"].notna()]
            n_cov = len(g)  # 因子值非空的覆盖子集
            if n_cov < 30:
                continue
            cov = n_cov / n_uni  # 横截面覆盖率
            # method="first" 并列取首序: 保证恰好选 selection 比例, 避免离散因子(如 analyst_rating
            # 最小值并列占比 54% > selection)在 method="average" 下平均分位越过边界→每天选空→"无样本"。
            rk = g["f"].rank(pct=True, method="first")
            if direction == "high":
                mask = (rk >= 1.0 - selection).values
            else:
                mask = (rk <= selection).values
            sel = g[mask]
            if len(sel) < 5:
                continue
            top_ret = sel["fwd_ret"].mean()
            bench_ret = g["fwd_ret"].mean()
            cost_top = sel["cost"].mean()
            ic = _spearman(g["f"].values, g["fwd_ret"].values)
            row = {
                "date": d, "excess": top_ret - bench_ret, "top_ret": top_ret,
                "bench_ret": bench_ret, "ic": ic, "n_sel": len(sel), "n_all": n_cov,
                "cov": cov,
                "cost_top": cost_top, "excess_net": (top_ret - cost_top) - bench_ret,
                # 容量闸门(gate 11): 选中股中位日成交额(元), 供跨日聚合判可部署性
                "sel_amount_med": sel["amount"].where(sel["amount"] > 0).median(),
            }
            if neutralize:  # #2 中性化残差选股(同一非空宇宙), 报风险调整后 alpha
                fn = _neutralize_cross(g, neutralize)
                rk_n = fn.rank(pct=True, method="first")
                mask_n = (rk_n >= 1.0 - selection).values if direction == "high" else (rk_n <= selection).values
                sel_n = g[mask_n]
                if len(sel_n) >= 5:
                    top_ret_n = sel_n["fwd_ret"].mean()
                    cost_top_n = sel_n["cost"].mean()
                    row["excess_neutral"] = top_ret_n - bench_ret
                    row["excess_net_neutral"] = (top_ret_n - cost_top_n) - bench_ret
                    row["n_sel_neutral"] = len(sel_n)
            rows.append(row)
            raw[str(d)] = (mask, g["fwd_ret"].values)

        r = pd.DataFrame(rows).sort_values("date").reset_index(drop=True) if rows else pd.DataFrame()
        audit = _aggregate_missing_audit(audit_rows)
        return r, raw, audit, contract

    @staticmethod
    def _summ(x: pd.DataFrame, lags: int | None = None) -> dict:
        if len(x) == 0:
            return {}
        excess = x["excess"].values
        ic = x["ic"].dropna().values
        std = excess.std(ddof=1)
        t, t_naive = _series_t(excess, lags)  # NW t(重叠窗口校正) + 裸 t 透明对照
        n_eff = _n_eff(excess, lags)          # 有效样本数(供 DSR 去膨胀, 见 _verdict)
        ic_ir = ic.mean() / ic.std(ddof=1) if len(ic) > 1 and ic.std(ddof=1) > 0 else 0.0
        # 第三/第四标准化矩(正态 skew=0, kurt=3), 供 A6 DSR 去膨胀用
        if std > 0 and len(excess) > 3:
            z = (excess - excess.mean()) / std
            skew = float(np.mean(z ** 3))
            kurt = float(np.mean(z ** 4))
        else:
            skew = kurt = None
        out = {
            "n_dates": int(len(x)),
            "n_eff": int(n_eff),
            "n_stock_days": int(x["n_sel"].sum()),
            "excess_per_horizon": float(excess.mean()),
            "excess_t": float(t),
            "excess_t_naive": float(t_naive),
            "excess_std": float(std) if std > 0 else None,
            "excess_skew": skew,
            "excess_kurt": kurt,
            "ic_mean": float(np.nanmean(ic)) if len(ic) else None,
            "ic_ir": float(ic_ir),
            "coverage": float(x["cov"].mean()) if "cov" in x else None,
            "win_rate": float(x["win"].mean()) if "win" in x else None,
            "top_ret": float(x["top_ret"].mean()),
            "bench_ret": float(x["bench_ret"].mean()),
            "cost_top": float(x["cost_top"].mean()) if "cost_top" in x else None,
            "excess_net_per_horizon": float(x["excess_net"].mean()) if "excess_net" in x else None,
        }
        # F1 修复: 净超额显著性 — 净序列 t 值, 供 gate2 判「净显著」而非仅「净>0」
        # (旧版只算净均值, 会放过「毛显著净不显著」因子, 见 [[finagent-net-gate-significance-flaw]])
        if "excess_net" in x:
            en = x["excess_net"].values
            tn, tn_naive = _series_t(en, lags)
            out["excess_net_t"] = float(tn)
            out["excess_net_t_naive"] = float(tn_naive)
        # #1 时间覆盖率稳定性: 覆盖均值>20% 但某子区间归零 → 仍有覆盖伪影
        if "cov" in x and len(x) > 1:
            out["coverage_min"] = float(x["cov"].min())
            out["coverage_std"] = float(x["cov"].std(ddof=1))
        # #4 容量闸门(gate 11): 选中股中位日成交额的跨日均值(元), 供 _verdict 判可部署性
        if "sel_amount_med" in x and x["sel_amount_med"].notna().any():
            out["capacity_med_amount"] = float(x["sel_amount_med"].mean())
        # #2 中性化后风险调整 alpha(报告项): 行业/市值中性化残差选股的超额与 t 值
        if "excess_neutral" in x:
            en = x["excess_neutral"].values
            tn, tn_naive = _series_t(en, lags)
            out["excess_neutral_per_horizon"] = float(en.mean())
            out["excess_neutral_t"] = float(tn)
            out["excess_neutral_t_naive"] = float(tn_naive)
            out["excess_net_neutral_per_horizon"] = float(x["excess_net_neutral"].mean())
        return out

    @staticmethod
    def _stability(r: pd.DataFrame, k: int = 4) -> dict:
        """子区间稳定性: 把逐日超额按时间切成 k 段, 报每段均值 + 符号一致性。

        符号一致性 = 与「全样本超额符号」相同的分块占比(1.0=全程同号稳健, 0.25=被单段运气驱动)。
        若某因子只在单个子区间赚钱(其余全亏), 说明是碰运气不是稳健 alpha。
        """
        n = len(r)
        if n < k * 2:
            return {"chunks": [], "sign_consistent_frac": None}
        chunks = []
        for i in range(k):
            c = r.iloc[int(n * i / k):int(n * (i + 1) / k)]
            if len(c):
                chunks.append(round(float(c["excess"].mean()), 5))
        overall_sign = 1 if r["excess"].mean() > 0 else (-1 if r["excess"].mean() < 0 else 0)
        match = sum(1 for x in chunks if (x > 0) == (overall_sign > 0))
        return {"chunks": chunks, "sign_consistent_frac": round(match / k, 2)}

    @staticmethod
    def _permutation_pvalue(raw: dict, n_perm: int = N_PERM, seed: int = PERM_SEED) -> float | None:
        """置换检验: 当日内乱序因子标签, 破坏「因子秩→收益」关系但保留收益的时间结构。

        原假设 = 因子无横截面预测力。统计量 = 逐日(top组收益 - 全体均值)的样本均值。
        p = 乱序后 |统计量| >= 观测 |统计量| 的占比。返回 None 表示样本不足。

        重采样单位(点验确认 #217): raw = {date: (mask, 当日全截面 fwd_ret)}, ret 是**单日横截面**,
        不是时间序列。np.random.permutation(ret)[mask] = 当日收益随机重配到股票(等价于乱序因子标签),
        破坏「因子秩→收益」但逐日独立、时间结构完整保留 —— 是**正确的横截面置换**, 非时间 naive shuffle。
        seed 固定保证 p 可复现(family_wise 存/读 p 依赖同一快照)。
        """
        if not raw or len(raw) < 20:
            return None
        obs = np.array([float(ret[mask].mean() - ret.mean()) for mask, ret in raw.values()])
        obs_mean = float(obs.mean())
        rng = np.random.default_rng(seed)
        cnt = 0
        for _ in range(n_perm):
            pm = np.array([float(rng.permutation(ret)[mask].mean() - ret.mean())
                           for mask, ret in raw.values()])
            if abs(pm.mean()) >= abs(obs_mean):
                cnt += 1
        return round((cnt + 1) / (n_perm + 1), 4)

    def _summarize_rows(self, r: pd.DataFrame, raw: dict, p_value_permuted: float | None = None,
                        lags: int | None = None) -> dict:
        """train/test 切分 + 稳定性 + 置换 p 值, 组装成指标 dict。lags = NW 滞后阶(持有期 h)。"""
        if len(r) == 0:
            return {"error": "无足够样本(数据覆盖太短?)"}
        r = r.copy()
        r["win"] = (r["excess"] > 0).astype(int)
        split = int(len(r) * SPLIT_TUNE)
        tr, te = r.iloc[:split], r.iloc[split:]
        out = {
            "full": self._summ(r, lags),
            # ⚠ `"train"` 实际覆盖 **前 70%(train 50% + tune 20%)**, 不是"前 50%"。
            # 键名沿用是为了兼容既有 6 处消费方(factor_researcher ×2 / scripts ×3 / _verdict)。
            # [50%,70%) 这一段"tune"目前**无任何消费者**(param_tuner 只扫前 50%,
            # tune 段 PBO 选参属诚实标注的未做项) → 提防把 `"train"` 误读成拟合段。
            # 口径以机器可读字段为准: 见下方 split_train / split_test。
            "train": self._summ(tr, lags),
            "test": self._summ(te, lags),
            "stability": self._stability(r),
            # 切分口径随结果一起落盘 → 跨期比较前可直接核对(修 #113: 原来只有注释说明)
            "split_train": SPLIT_TRAIN,
            "split_test": SPLIT_TUNE,
        }
        if p_value_permuted is not None:
            out["p_value_permuted"] = p_value_permuted
        return out

    def _finalize(self, r, raw, meta: dict, audit: dict | None = None,
                  contract: dict | None = None) -> dict:
        """组装最终返回 dict: 基础指标 + (可选)置换 p 值 + 缺失机制审计 + 数据契约 + 中性化报告。

        lags = 持有期 h 作 NW 滞后阶(重叠窗口自相关校正, 见 _series_t); 另跑 regime 不变性检查。
        """
        h = int(meta.get("horizon_days") or self.horizon or 5)
        res = self._summarize_rows(r, raw, lags=h)
        res.update(meta)
        # 新: regime 不变性检查(NW t 双轨: MA200 牛熊 + 逐年)。软告警, 不硬闸(observe-first)。
        try:
            res["regime_stability"] = ri.check_regime_stability(r, lags=h)
        except Exception as e:  # regime 检查绝不回滚回测本身
            res["regime_stability"] = {"error": f"regime 检查失败: {e}"}
        # V3 Module 1: CPCV 单策略过拟合概率(PBO 变体)。软信号(observe-first), 不进硬闸门。
        # 用净超额序列(扣费后真能交易), 无净则退回毛超额。见 docs/v3-math-physics-intervention.md。
        try:
            _ov = r["excess_net"].values if "excess_net" in r else r["excess"].values
            # A55 修复：**必须显式传 embargo=h**（2026-09-24）。
            # 理由（与本函数 docstring `:1363` 同一条原理）：`excess[t]` 是【按建仓日 t 索引的前向 h 日收益】
            # ⇒ 相邻观测的标签【重叠 h 日】⇒ CPCV 的 train/test 必须隔开 **h**，⛔ 不能用默认的 ~1% 样本。
            # 实测（n=2554 ≈ 交易日数）：默认 25 日对 h≤20 够用，但 **h=60 会泄漏 34 日**（需 ≥59）。
            # 范本在仓里：`scripts/run_combo_pbo.py` 就是 `pbo_single(pnl, ..., embargo=H)`。
            # ⚠ 本项是**软信号**（observe-first，不进硬闸）⇒ 改动只影响告警值，不影响任何判决。
            # ⚠⚠ **诚实边界（2026-09-24 独立分片实测）**：这条对齐**在数值上不可测**。
            #   · h=60 的 emb25 vs emb60 高功效配对（1500 次 DGP）：mean ΔPBO = **−0.00030**
            #     （SE 0.00125 ⇒ **t = −0.24**，不可判）；而输出是 `round(...,3)` + 15 条路径
            #     ⇒ **最小非零步长 0.0667，效应比它小 200 倍**。
            #   · 真实生产序列 `dt_inst_net h=20` 上，embargo 从 0 到 60 **七个取值的输出完全相同**。
            #   · 泄漏量的闭式 = `max(0, h−1−embargo)`（h=60/emb25 ⇒ 34 天；emb59 ⇒ 0），
            #     该式由枚举 `cpcv_paths` 的每条路径独立复核过，两条通路一致。
            #   ⇒ ⭐ 这是【**原则性对齐**】（与 `run_combo_pbo.py` 范本、与本函数 docstring `:1363`
            #     记的重叠校正原理一致），⛔ **不是「测得收益的修复」** ——
            #     ⚠ 读这条注释的人**不要**以为 PBO 因此变了。
            res["overfit"] = bo.pbo_single(_ov, embargo=h)
        except Exception as e:  # PBO 失败绝不回滚回测本身
            res["overfit"] = {"error": f"PBO 计算失败: {e}"}
        # 置换两阶段: test |t| 过门槛才跑
        te = res.get("test", {})
        if te and abs(te.get("excess_t", 0)) >= PERM_T_THRESHOLD:
            res["p_value_permuted"] = self._permutation_pvalue(raw)
        res["net_of_friction"] = round(ROUNDTRIP_COST, 4)  # 静态参考值(缺陷3b 后实际成本见 cost_top)
        res["cost_model"] = {"base": BASE_COST, "illiq": ILLIQ_COST, "cap": COST_CAP}
        # #1 缺失机制审计: 覆盖子集是否系统性偏倚(市值/行业/ST), 供 gate 9 判降级
        res["missing_audit"] = audit or {}
        # #3 数据契约预检: 声明的不变量核对结果, 供 gate 10 判降级(数据bug)
        res["data_contract"] = contract or {}
        # ⭐ 总账 #201（2026-10-09 用户逐字裁「as_of+limited_pit 做」）：ST 判定走的是
        #   `_load_st_codes`（本模块 :723，`st_filter.is_st_name` 的**当前**名字前缀）
        #   ⇒ 拿它倒推**历史** ST 有前视/幸存者偏差（ST 是时间区间属性：会摘帽/退市/代码复用）
        #   ⇒ ⭐ 本结果的 ST 口径**只能标 `limited_pit`**，⛔ 不得声称「历史 ST 准确」。
        #   ⚠ 这不是可选项：`_load_st_codes` 是**全部**回测（单因子 + 组合）共用的 panel 来源
        #   ⇒ 每条 `_finalize` 结果都受限。真值源见 `#112`；形状见顾问 2026-09-28 裁定。
        res[LIMITED_PIT] = LIMITED_PIT_NOTE
        # #2 中性化报告: 行业/市值中性化后风险调整 alpha(报告项, 不硬改判决)
        if meta.get("neutralize"):
            tn = res.get("test", {})
            res["neutralized_test_excess"] = tn.get("excess_neutral_per_horizon")
            res["neutralized_test_t"] = tn.get("excess_neutral_t")
        res["verdict"] = _verdict(res)
        return res

    # ── 单因子 ─────────────────────────────────────────────────────────────

    def backtest(self, factor: str, params: dict | None = None, direction: str = "high",
                 selection: float = 0.10, horizon: int | None = None,
                 available_since: str | None = None, entry_lag: int = 1,
                 neutralize: str | None = DEFAULT_NEUTRALIZE,
                 cost_scale: float = 1.0) -> dict:
        """跑一条单因子假设。返回指标 dict。

        direction: 'high' 做多因子高值组(动量), 'low' 做多低值组(反转)。
        selection: 选股比例(0~1), 0.10=顶/底 10%。
        neutralize: 逗号分隔 'sector,size' 之类, 报行业/市值中性化后风险调整 alpha(报告项)。
        默认 'sector,size'(#3 红队反证默认跑), 传 None 关闭(如纯组合/基准对照)。
        cost_scale: 成本缩放(±50% 敏感性重判 #260), 默认 1.0。
        """
        h = horizon or self.horizon
        trial_index = _increment_trial_count()  # A6: 每条假设 = 一次搜索, 计入累计 T
        data = self._data()
        since = available_since or fl.FACTORS[factor]["available_since"]

        if self._columns is not None and self._hold_panel == 0:
            # R0b：**裁剪实例是一次性的**（researcher 每条假设一个实例）。
            # 把面板的**唯一**引用作为实参传进去：`_backtest_series` 开头
            # `df = df.loc[keep, cols]` 一重绑定，旧帧就在那一刻失去最后一个引用
            # ⇒ 后续对齐/可卖出场/中性化的瞬态不再背着一份 ~1.5GB 的全帧。
            # ⛔ 不要先赋给局部变量再传：局部会一直活到调用返回。
            # F3：`_hold_panel>0`（组合的 vs_best_single 期间）不进这条 —— 面板要复用。
            fv = fl.compute_factor(data["df"], factor, params)
            r, raw, audit, contract = self._backtest_series(
                data.pop("df"), fv, since, direction, selection, h,
                entry_lag=entry_lag, neutralize=neutralize, cost_scale=cost_scale)
        else:
            df = data["df"]
            fv = fl.compute_factor(df, factor, params)
            r, raw, audit, contract = self._backtest_series(df, fv, since, direction, selection, h,
                                                            entry_lag=entry_lag, neutralize=neutralize,
                                                            cost_scale=cost_scale)
        if len(r) == 0:
            return {"factor": factor, "params": params, "error": "无足够样本(数据覆盖太短?)"}
        return self._finalize(r, raw, {
            "factor": factor, "params": params or {}, "direction": direction,
            "selection": selection, "horizon_days": h, "available_since": since,
            "trial_index": trial_index, "neutralize": neutralize,
        }, audit=audit, contract=contract)

    def backtest_generated(self, fv, name, since, direction="high", selection=0.10,
                           horizon=None, neutralize=DEFAULT_NEUTRALIZE) -> dict:
        """跑一条「生成因子」假设(立项B 因子生成闭环)。

        与 backtest() 唯一区别: fv 是已算好的因子值 Series(与 df 同 index, 生成代码已在沙箱里算好),
        不复用 fl.compute_factor(生成因子未登记进 FACTORS)。其余走 _backtest_series + _finalize +
        _verdict 同款全闸门, **零新造**——生成因子与手写因子享受完全相同的审判(防过拟合核心)。
        同样 _increment_trial_count(): 生成因子计入总尝试 T, gate7 DSR 去膨胀随 T 收紧(见设计 4.5)。

        fv.index 必须与 self._data()['df'].index 逐位对齐(长度 + (code,date) 顺序), 由调用方(沙箱
        输出契约)保证; 此处用 fv.values 按位置塞进 df, 与 compute_factor 返回 Series 的用法一致。
        """
        h = horizon or self.horizon
        trial_index = _increment_trial_count()  # A6: 每条生成假设 = 一次搜索, 计入累计 T
        data = self._data()
        df = data["df"]
        r, raw, audit, contract = self._backtest_series(df, fv, since, direction, selection, h,
                                                        entry_lag=1, neutralize=neutralize)
        if len(r) == 0:
            return {"factor": name, "error": "无足够样本(覆盖太短?)"}
        return self._finalize(r, raw, {
            "factor": name, "generated": True, "direction": direction,
            "selection": selection, "horizon_days": h, "available_since": since,
            "trial_index": trial_index, "neutralize": neutralize,
        }, audit=audit, contract=contract)

    # ── 组合(Phase 2) ─────────────────────────────────────────────────────

    def backtest_composite(self, components: list[dict], weights: list[int],
                           direction: str = "high", selection: float = 0.10,
                           horizon: int | None = None,
                           neutralize: str | None = DEFAULT_NEUTRALIZE,
                           nan_zero: bool = False) -> dict:
        """跑一条组合假设。components=[{factor,params}], weights ∈ {-1,0,1}。

        额外输出 vs_best_single: 组合 test 超额 - 最强单分量 test 超额(增量), 增量不显著 = 组合无意义。
        neutralize: 同 backtest, 报中性化后风险调整 alpha(报告项)。默认 'sector,size' 红队反证。
        nan_zero: 缺失分量填 0(中性), 使稠密+稀疏信号可叠加(默认 False = NaN 传播坍缩)。
        """
        h = horizon or self.horizon
        trial_index = _increment_trial_count()  # A6: 组合本身也是一次搜索
        # F3：组合 + vs_best_single 全程**持有**同一份面板 ⇒ `_data()` 只构建 1 次。
        # 分量回测 `self.backtest` 看到 `_hold_panel>0` 就不会走 one-shot 的 pop 分支。
        self._hold_panel += 1
        data = self._data()
        since = fl.composite_available_since(components)

        if self._columns is not None:
            # 组合期间不 pop：面板留给下面的 vs_best_single 复用；函数结束时统一释放。
            fv = fl.compute_composite(data["df"], components, weights, nan_zero=nan_zero)
            r, raw, audit, contract = self._backtest_series(
                data["df"], fv, since, direction, selection, h,
                neutralize=neutralize)
        else:
            df = data["df"]
            fv = fl.compute_composite(df, components, weights, nan_zero=nan_zero)
            r, raw, audit, contract = self._backtest_series(df, fv, since, direction, selection, h,
                                                            neutralize=neutralize)
        if len(r) == 0:
            self._release_after_composite()
            return {"components": components, "weights": weights, "error": "无足够样本(数据覆盖太短?)"}

        res = self._finalize(r, raw, {
            "factor": "composite", "components": components, "weights": weights,
            "direction": direction, "selection": selection, "horizon_days": h,
            "available_since": since, "n_components": sum(1 for w in weights if w != 0),
            "trial_index": trial_index, "neutralize": neutralize,
        }, audit=audit, contract=contract)

        # vs_best_single: 每个分量单独回测(方向 = 权重符号: +1→high, -1→low), 取 test 超额最强
        best = None
        for comp, w in zip(components, weights):
            if w == 0:
                continue
            single = self.backtest(comp["factor"], comp.get("params"),
                                   direction="high" if w == 1 else "low",
                                   selection=selection, horizon=h)
            te = single.get("test", {}).get("excess_per_horizon")
            if te is None:
                continue
            if best is None or te > best["excess"]:
                best = {"factor": comp["factor"], "params": comp.get("params", {}),
                        "direction": "high" if w == 1 else "low", "excess": te}
        if best is not None:
            comp_excess = res.get("test", {}).get("excess_per_horizon", 0.0)
            res["vs_best_single"] = {
                "best_factor": best["factor"], "best_direction": best["direction"],
                "best_test_excess": best["excess"],
                "composite_test_excess": comp_excess,
                "increment": round(comp_excess - best["excess"], 5),
            }
            res["verdict"] = _verdict(res)  # vs_best_single 落地后重算多闸门判决
        self._release_after_composite()
        return res

    # ── 相关矩阵(供 researcher prompt 引导 LLM 避开冗余组合) ────────────────

    def correlation_pairs(self, threshold: float = 0.7, every: int = 1) -> list[tuple[str, str, float]]:
        """7 原子因子(默认参数)的高相关对, 用于喂 LLM。

        ``every>1`` ⇒ 先按行等距抽样再算（R0b）：这条输出**只进 LLM prompt 的冗余提示**，
        不是闸门；1/5 交易日面板上再取 1/5 行 ⇒ 每个因子仍覆盖所有交易日里的一部分。
        默认 ``every=1`` ⇒ 既有行为逐字不变。
        """
        df = self._data()["df"]
        # R0b：⛔ 不要无条件 `df = df[cond]` —— 面板从 available_since 起时 cond 全 True，
        #   一次整帧复制白白多背 1.4GB（1/5 面板）/ 5.4GB（全量面板）。
        #   `cond.all()` 是廉价 C 扫描；只有真的需要过滤时才复制（行集合/顺序不变）。
        cond = df["date"] >= fl.FACTORS["ret"]["available_since"]
        if not bool(cond.all()):
            df = df[cond]
        if every and int(every) > 1:
            df = df.iloc[::int(every)]
        return fl.factor_corr_pairs(df, threshold)

    def factor_series(self, factor: str, params: dict | None = None) -> pd.Series:
        """给定因子的值序列(与 df 同 index), 供新颖性检验 / 相关分析。"""
        return fl.compute_factor(self._data()["df"], factor, params)

    def composite_series(self, components: list[dict], weights: list[int],
                         nan_zero: bool = False) -> pd.Series:
        """**组合的取值序列**（与 df 同 index），供组合的新颖性/相关级检验。

        ⚠ 2026-09-26 加（账本 `#114`）：⭐ **组合那条分支以前不过「相关级」新颖性闸门，
        因为当时认为「没有组合序列的入口」—— 而那个判断是错的**：
        `factor_library.compute_composite` **本来就是那个入口**
        （`backtest_composite` 的 `:18` 一直在用它）。
        ⚠ 我当时的依据是「grep `composite_series` / `combo_series` = 空」——
        ⭐ **按【猜的名字】grep 得到的零命中，不是「没有」**（本仓通则：grep 要覆盖定义处/别名处）。
        ⇒ 本方法就是这个薄包装：⛔ 不重算逻辑，只把 `fl.compute_composite` 接到 `bt` 上。
        """
        return fl.compute_composite(self._data()["df"], components, weights, nan_zero=nan_zero)

    def default_factor_frame(self) -> pd.DataFrame:
        """默认参数下全部因子的 DataFrame(列=因子名), 供相关矩阵 / 新颖性闸门。"""
        return fl.compute_all_factors(self._data()["df"])


def _permutation_self_test() -> None:
    """合成数据验证置换检验(#217): 真信号 p 小 / 纯噪声 p 大 / 同 seed 可复现。"""
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    rng = np.random.default_rng(0)
    # 真信号: 因子值与收益正相关(top 20% 组收益系统性更高)
    raw_sig = {}
    for d in range(300):
        n = 400
        f = rng.standard_normal(n)
        ret = 0.006 * f + 0.02 * rng.standard_normal(n)
        mask = f >= np.quantile(f, 0.8)
        raw_sig[str(d)] = (mask, ret)
    # 纯噪声: 因子值与收益无关(随机选 20%)
    raw_noise = {}
    for d in range(300):
        n = 400
        ret = 0.02 * rng.standard_normal(n)
        mask = rng.random(n) < 0.2
        raw_noise[str(d)] = (mask, ret)
    p_sig1 = FactorBacktester._permutation_pvalue(raw_sig)
    p_sig2 = FactorBacktester._permutation_pvalue(raw_sig)
    p_noise = FactorBacktester._permutation_pvalue(raw_noise)
    assert p_sig1 is not None and p_sig1 < 0.05, f"真信号应 p<0.05, 得 {p_sig1}"
    assert p_sig1 == p_sig2, f"同 seed 应可复现, 得 {p_sig1} vs {p_sig2}"
    assert p_noise is not None and p_noise > 0.05, f"纯噪声应 p>0.05, 得 {p_noise}"
    print(f"✅ 置换自检过: 真信号 p={p_sig1}(<0.05, 同 seed 可复现) / 纯噪声 p={p_noise}(>0.05)")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        _permutation_self_test()
        raise SystemExit(0)
    import json
    bt = FactorBacktester(horizon=5)
    print("== 单因子 smoke ==")
    for name, p, d in [("ret", {"days": 5}, "high"), ("rel_ret", {"days": 20}, "low")]:
        t0 = time.time()
        res = bt.backtest(name, p, direction=d)
        print(f"[{name} {p} {d}] 耗时{time.time()-t0:.1f}s "
              f"test超额={res['test'].get('excess_per_horizon',0):+.4f} "
              f"stability={res.get('stability',{}).get('chunks')}")
    print("\n== 组合 smoke: rel_ret(20)反转 + turnover_zscore(20)低吸 等权 ==")
    t0 = time.time()
    comp = bt.backtest_composite(
        [{"factor": "rel_ret", "params": {"days": 20}},
         {"factor": "turnover_zscore", "params": {"days": 20}}],
        [1, 1], direction="high")
    print(f"耗时{time.time()-t0:.1f}s")
    print(json.dumps(comp, ensure_ascii=False, indent=2, default=str))
