"""统一因子登记簿 + 干预日志 — 因子生命状态的单一事实源。

背景 (2026-09-10, #5): 因子的「生/死/接线/观察」状态散落在四处 ——
  - factor_graveyard.py  DEAD_BUY_SOURCES(死信号源, 只有挡不挡, 无「为什么/谁/何时」)
  - docs/effective-factor-wiring.json(静态快照, 09-07 冻结, 不随时间更新)
  - docs/observation-tracker-config.json(观察层 **12 条**(factor×variant×horizon), 只有观察集, 无全量状态)
  - factor_library.py 的描述文字里(「已降级为死」散在 docstring)
没有一处能回答「这个因子现在什么状态、谁在哪天为什么把它调成这个状态」。本模块把
「当前状态」和「状态迁移历史」收口成两张表, 干预是 append-only 审计轨迹。

五状态语义 (与 regime 铁律对齐, 见 [[finagent-regime-dependence-verdict]]):
  live       — 作为信号源接线并产生交易/决策(当前 A 股截面 alpha 无, 预留)。
  observing  — 观察层 record-only 记账(未接线, 待 OOS 判决)。
  wired      — 已接线但属配置/时机角色(红利底仓/恐慌时机), 非截面选股信号。
  dead       — **已证伪**(判过 FAIL / 生死簿 / 闸门拦截)。必配 `DEAD_EVIDENCE` 死因 ——
               受 `check_summary_consistency` 的不变量「dead == DEAD_EVIDENCE」约束。
  untested   — **未测**(入库但从未在当前口径下过闸)。09-19 新增第 5 态。
               ⚠ 拆分理由: 「未测」与「已证伪」是**两件事**, 原先挤在 `dead` 里
               (旧语义自述「已证伪; **也是**未证明结构性前的默认态」) ⇒ 未测因子
               会被报表/读者读成死因子, 撞用户**永久批评②**(「一概归死」)。
               见 [[finagent-factor-registry-sync]] · [[work-style-forward-looking]]。

铁律(09-19 修订): 凡未显式登记为 live/observing/wired/dead 的因子, 一律视为 **untested**
—— 任何「稳健」来源默认是 regime 顺风, 直到证明结构性。

⚠ **旧铁律(≤09-18)是「一律视为 dead」** —— 改名不名改行为, 理由是**实测**:
  ~~`factor_registry.state` **没有任何行为消费者**~~ ⚠⚠ **2026-09-25 订正：这句【不完整、是错的】** ——
  它漏了一个**确实存在的消费者**（由核验分片实测指出、我复核）：
    · ⛔ **`scripts/_spike_dead_symmetry.py:196`**（✅ 2026-10-16 实测行号与谓词；⚠ 旧引 `:192` / `if st == "dead"` 已过期，那版盘上已不存在）：
      `if st in (fr.DEAD, fr.FILTER) and (…)` ⇒ **它按 `state ∈ {dead, filter}`
      筛因子进「死结论 regime 不对称」周报** ⇒ ⚠ **把因子移出 `dead` 会【静默摘掉它的复验】**
      —— ⛔ **这正是本轮加第 6 态时必须同步放宽那里**的原因（`.spike` 已改：`st in (DEAD, FILTER)`）。
  下列三条**仍然成立**（原文保留）：
    · `dead_factors()`(researcher:924) 读的是 `factor_hypotheses.verdict=FAIL`, **不读本表**;
    · `check_summary_consistency.py` 只做**算术对账**(加总 / dead==DEAD_EVIDENCE);
    · `factor_graveyard.DEAD_BUY_SOURCES` / `data_source_registry` 的 "dead" 是**另两套**(无关)。
  ⇒ 旧新默认**都不被接线**, 变的只是**语义准确度**。故这不是「安全方向松动」的行为后果,
    而是把一个**混用的口径**拆成两个可分辨的口径(病根「口径混用不标注」)。
  ⚠ **教训（写给下一个改 state 的人）**：「某字段没有消费者」这种**全域否定**，
    必须**按消费面枚举**（grep 三种位置：定义处 / 别名处 / 消费者处），
    ⛔ 不能凭「我记得只有这几处」。本次就是**枚举漏了一处** ⇒ 险些在改 state 时静默摘掉一条周报。
"""

from __future__ import annotations

import sqlite3
import json
import pathlib
from datetime import date, datetime, timedelta

from src.agent.factor_backtester import DB as MARKET_DB
from src.utils.logging_config import get_logger

logger = get_logger(__name__)

DB = MARKET_DB  # 与 factor_hypotheses 同库(market_data.db)

# ── G-6（用户 2026-10-18 批准）：判决 12 个月有效期 ──────────────────────────
# 裁决逐字：「所有因子判决加 12 个月有效期，到期重判」。
#
# ## 为什么落成**旁挂 JSONL** 而不是给 `factor_registry` 加列
# ① 加列 = 对这个 **10.85 GB 生产库**做 DDL，而本机制只对**新判决**生效
#    （⛔ 不许事后改口径：老判决不会被追认有效期）；
# ② 本仓已有同形状的先例：`docs/dsr-trials-asof.jsonl`（G-3）、
#    `docs/observation-tracker-config.json`（观察层）—— **append-only 旁挂**，
#    读写都不经过生产库 schema。
# ⚠ 因此**老判决一行都没有** —— 这不是漏做，是裁决的作用域。扫描件会把
#   「日志里没有」与「已过期」分开报（⛔ 不许混成一个数）。
EXPIRY_MONTHS = 12
EXPIRY_LOG = "docs/verdict-expiry.jsonl"


def _expiry_of(judged: date, months: int = EXPIRY_MONTHS) -> date:
    """判决日 + N 个月。按日历月推进（月末夹逼），⛔ 不用 365 天近似。"""
    y, m = divmod(judged.month - 1 + months, 12)
    year, month = judged.year + y, m + 1
    # 月末夹逼：1/31 + 1 月 = 2/28（该年 2 月的最后一天），不是 3/3
    nxt = date(year + (month // 12), (month % 12) + 1, 1)
    last_day = (nxt - timedelta(days=1)).day
    return date(year, month, min(judged.day, last_day))

# ── 六状态(09-19 由四态拆出 untested; 09-25 拆出 filter) ────────────────────
LIVE = "live"
OBSERVING = "observing"
WIRED = "wired"
DEAD = "dead"
UNTESTED = "untested"   # 09-19 新增: 入库但从未在当前口径下过闸(≠ 已证伪)
# ⚠⚠ 2026-09-25 新增第 6 态 —— **为正/负两本账在机器可读层提供落点**。
#
# ## 为什么（账本 `W58`，原 `P0-G-1`；用户 09-25 点名授权）
# 原五态 `live/observing/wired/dead/untested` **没有任何一个能表达
# 「作为【负向过滤器】可执行」** ⇒ 每一条 B 栏的负向结论（`sector_rel_ret` 板块内胜者、
# 低开排除、高杠杆排除、资金流净流出规避、游资拥挤规避…）**都被迫落进 `dead`**
# ⇒ 撞用户**永久批评②**（「一概归死」：反向/回避/理解层/窄而真都必须单独计价）。
# ⚠ 而 `untested` 这个态**本来就是为同一条批评（①「一概归死」）拆出来的**（见 `:23` 铁律）
# —— 同一个论证对「负向」同样成立，故补这一态。
#
# ## 语义（⛔ 与 `dead` 的区别是【用法】不是【方向】）
# `filter` = **作为排除/回避过滤器可用**（负向证据成立 ⇒ 可用于「不做某类」），
# ⛔ **不是**「正向可交易 α」。
# ⚠ **准入判据（⛔ 不许凭印象填）**：该因子的 `DEAD_EVIDENCE` 文案里**记了方向**
# （如「做多…单调负」「显著跑输 t=−4.76」）⇒ 才可落 `filter`；
# **只写「无 alpha / 已证伪」而不记方向的，不许落 `filter`** —— 那正是 W58 要治的病。
#
# ## ⛔ 零行为变更
# 落实时**没有任何因子**处在此态 ⇒ `STATES` 加一项**不改任何既有判定**；
# `check_summary_consistency.py` 的不变量已同步为 `dead ∪ filter == DEAD_EVIDENCE`
# ⇒ 零行时**逐字等价于旧式**。⚠ **把因子从 `dead` 挪进 `filter` 是【写生产库】⇒ 需用户逐条点名。**
FILTER = "filter"
STATES = (LIVE, OBSERVING, WIRED, DEAD, UNTESTED, FILTER)


# ── 有证据的证伪结论(把「铁律默认 dead」升级成「有据可查的证伪」) ───────────────
# 证据出处 = factor_library.py 各因子描述内嵌的【回测08-31/09-02证伪】 + reverify_factors.json
# + 记忆里的证伪专题。凡不在此表且未显式登记的因子仍走「铁律默认 dead」。

# ── 证伪口径免责声明(0.6 split → 0.7 split) ───────────────────────────────
# 28 条 DEAD_EVIDENCE 均在 factor_backtester._summarize_rows 原 0.6 切分(test=后 40%)下证伪。
# 2026-09-16 切分升级为三段(train 50%/tune 20%/validate 30%), test 段变为后 30%。
# 09-16 已定向重验 0.7 split(scripts/reverify_split_0.7.py, 10 因子 h=20):
#   5 边缘死(pe_ttm/pb/rating_upgrade/debt_to_asset/sector_rel_ret) 全 dead_hold 无翻号;
#   5 observing(dt_inst_net/size/analyst_upside/insider_net/smart_analyst) 全 FAIL 无升级。
#   → 0 翻号 0 复活, 0.6→0.7 收紧未制造假复活。DEAD 在 0.7 split 下仍成立。
# (注记中性, 不写「方向保留」——那是结论, 重验后未变)
DEAD_SPLIT_NOTE = "0.6 split 下证伪; 0.7 split 已重验(09-16 10因子全FAIL 0翻号), 边缘死维持。"

DEAD_EVIDENCE: dict[str, str] = {
    # ── 量价技术(21 死, 见 [[finagent-gap-factor-dead]]) ──
    # ⚠ 2026-10-31 三尺度复核（h=5/10/20 · direction 照抄 FACTOR_DIRECTION · 预注册
    #   `logs/tmp/_dead7_prereg_20261031.md` · 报告 `docs/audit-20261031/dead-family-8-retest-20261031.md`）：
    #   8/8 判「同样成立」（无「可能过早」）⇒ 家族标签死因在三个尺度上都站得住。
    #   ⭐ 但量到标签没写的事：**7 个在登记方向上是显著负**（h=5 八行全负、六行｜t｜≥2；
    #   24/24 行净 t 全负）⇒ 死因应写成【显著负】而⛔ 不是「无 alpha」（同 main_net_flow 口径）。
    #   ⛔ 反转是事后的、7 个因子高度相关（非 7 份独立证据）、未过 trial/DSR ⇒ 不得据此主张反转有效。
    "ret": "量价技术 21 死之一(日线价格动量无 alpha)。⚠ 2026-10-31 三尺度复核: 毛 t=−3.23/−3.08/−2.31(h5/10/20) 三档全负 ⇒ 死因不是「无 alpha」而是【显著负】, 该记方向。⛔ 反转未预注册、未过多重检验。",
    "rel_ret": "量价技术 21 死之一(相对强弱无 alpha)。⚠ 2026-10-31 三尺度复核: 毛 t=−2.43/−2.32/−1.74 三档全负 ⇒ 【显著负】(h5/h10 过 2), 非「无 alpha」。",
    "ret_vol": "量价技术 21 死之一(风险调整动量无 alpha)。⚠ 2026-10-31 三尺度复核: 毛 t=−2.34/−1.88/−1.24 三档全负(h5 过 2) ⇒ 方向为负, 幅度随 h 衰减。",
    "close_pos": "量价技术 21 死之一(N日高低区间位置/趋势强弱无 alpha)。⚠ 2026-10-31 三尺度复核: 毛 t=−2.90/−2.63/−2.08 三档全负且全过 2 ⇒ 【显著负】, 非「无 alpha」。",
    "turnover_avg": "量价技术 21 死之一(换手水平无 alpha)。⚠ 2026-10-31 三尺度复核: 毛 t=−2.35/−2.47/−2.36 三档全负且全过 2 ⇒ 【显著负】, 非「无 alpha」。",
    "turnover_zscore": "量价技术 21 死之一(量能异动 z-score 无 alpha)。⚠ 2026-10-31 三尺度复核: 毛 t=−0.36/+0.11/+0.27 ≈ 0（本组唯一与「无 alpha」字面相符的一个）, 但扣成本后净 t=−6.44/−3.63/−2.15 全负。",
    "vol_ratio": "量比=幻觉(放量信号无 alpha)。⚠ 2026-10-31 三尺度复核: 毛 t=−1.80/−2.36/−1.92 三档全负(h10 过 2) ⇒ 方向为负, 非「无 alpha」。见 [[finagent-gap-factor-dead]]。",
    "gap": "开盘跳空低吸=落刀(接飞刀, 无 alpha)。⚠ 2026-09-25 补记方向与用法：**低开作【排除项】可用**（同 debt_to_asset 的高杠杆排除），⛔ 但本条文案原先没写 → 与本表 debt_to_asset/sector_rel_ret 的写法不一致（B16 实测）。⚠ 2026-10-31 三尺度复核(direction=low): 毛 t=−3.48/−3.14/−2.36 三档全负且全过 2 ⇒ 【显著负】。⚠ 本笔只测了「按登记方向做多空」, ⛔ 没有测「当排除项」这个用法 —— 那句补记仍未被证实也未被推翻。见 [[finagent-gap-factor-dead]]。",
    # ── 估值(value=小市值马甲, 估值全死) ──
    "pe_ttm": "估值全死: 低PE test -0.34% t=-2.1, 价值=小市值马甲(desc 08-31 FAIL)。",
    "pb": "估值全死: 低PB test -0.31% t=-2.1 反转 sfc=0.5, 价值=小市值马甲(desc 08-31 FAIL)。"
          "见 [[finagent-pandaai-5yr-value-only]]。",
    "ps_ttm": "估值全死(value 已证伪)。⚠ 2026-10-01 订正(账本 W75)：原文「源仍仅 1 年(baostock)」**已被实测证伪** —— `valuation_baostock_hist` 的 ps_ttm/pcf_ncf 与 pb **覆盖完全相同**：11,270,883 行 · 2016-01-04 起 (逐列非空计数实测)。⚠ 且**不放宽窗口**：同表同宽窗的兄弟 bm_ttm/sp_ttm 已于 2026-09-26 实测 FAIL×3、逐 horizon 净 t 全为负 ⇒ 放宽救不回该族。",
    "pcf_ncf": "估值全死(value 已证伪)。⚠ 2026-10-01 订正(账本 W75)：原文「源仍仅 1 年(baostock)」**已被实测证伪** —— `valuation_baostock_hist` 的 ps_ttm/pcf_ncf 与 pb **覆盖完全相同**：11,270,883 行 · 2016-01-04 起 (逐列非空计数实测)。⚠ 且**不放宽窗口**：同表同宽窗的兄弟 bm_ttm/sp_ttm 已于 2026-09-26 实测 FAIL×3、逐 horizon 净 t 全为负 ⇒ 放宽救不回该族。",
    # ── ⭐ 2026-09-26 补 · 竞赛池 4 因子（账本 `A13`；⚠ 这是 `C-5(A)` 的前置那一步）──
    #   ⭐ **为什么必须先补这里**：`seed()` 的规则逐字是
    #   「有 `DEAD_EVIDENCE` 的直接落 **dead**；无证据的留 untested」（本文件 `:317`），
    #   而 `dead` 的**准入条件**就是「必配 `DEAD_EVIDENCE`」（`:15`）+ 文案里**记了方向**（`:74`）。
    #   ⇒ ⭐ 所以「把这 4 个落成 `dead`」的正确做法**不是改 `seed()`**，而是**补上它们该有的死因** ✅
    #   ⚠ 二级理由（为什么必须落 `dead` 而不是 `untested`）：
    #     `scripts/_spike_dead_symmetry.py:196` 逐字 `if st in (fr.DEAD, fr.FILTER)` ⇒ 它按 `state ∈ {dead, filter}`
    #     （⚠ 2026-10-16 实测订正：旧引 `:192` / `if st == "dead"` 已是残影，盘上不存在该行该谓词）
    #     筛因子进「死结论 regime 不对称」周报 ⇒ ⚠ **落 `untested` 会静默摘掉它们的复验**
    #     （⭐ 本文件 `:29-31` 自己就警告过这件事）。
    #   ⭐ 证据出处（⚠ 一行一行的数，⛔ 不是转述队友小结）：`logs/_a13_contest_pool_run.log`
    #     · 逐 horizon 的**净 t 全为负** ⇒ **未测得正 alpha（方向为负，不显著）**，⛔ 不是「已证反向」
    #     · 3 个与**已有因子**逐日 top-10% 选股高度重合 ⇒ ⭐ **同一假设换名**，非新增搜索维度
    "bm_ttm": "竞赛池: FAIL×3, 逐 horizon **净 t 全为负**(h5 −2.219 / h10 −1.111 / h20 −0.645)"
              " ⇒ **未测得正 alpha（方向为负，不显著）**; ⭐ 且与已有 `pb` 逐日 top-10% 选股重合 **0.9728**(Jaccard 0.9312)"
              " ⇒ **非新假设**。见 `logs/_a13_contest_pool_run.log`。",
    "sp_ttm": "竞赛池: FAIL×3, **净 t 全为负**(h5 −2.646 / h10 −1.474 / h20 −0.959) ⇒ **未测得正 alpha（方向为负，不显著）**;"
              " ⭐ 且与已有 `ps_ttm` 重合 **0.9980**(Jaccard 0.9980) ⇒ **非新假设**。"
              "见 `logs/_a13_contest_pool_run.log`。",
    "bm_lf": "竞赛池: FAIL×3, **净 t 全为负**(h5 −2.130 / h10 −1.405 / h20 −1.295) ⇒ **未测得正 alpha（方向为负，不显著）**;"
             " ⭐ 且与 `bm_ttm` 重合 **0.8261**(Jaccard 0.4655) ⇒ **非新假设**。"
             "见 `logs/_a13_contest_pool_run.log`。",
    "ev_ebit_lyr": "竞赛池: FAIL×3, **净 t 全为负**(h5 −2.052 / h10 −1.299 / h20 −1.153) ⇒ **未测得正 alpha（方向为负，不显著）**;"
                   " ⚠ 平台侧 `v_ev_ebit_lyr` 定义**未核** ⇒ 本仓是**同族近似**，⛔ 不是等价复现"
                   "（⭐ 所以它**没有**重合度那一半的证据）。见 `logs/_a13_contest_pool_run.log`。",
    # ── 基本面(白马拥挤 / 增速噪声) ──
    "roe": "白马拥挤: high 贴摩擦, low(劣质)不可做空, 无正 alpha(desc 08-31 证伪)。",
    "roa": "同 roe 白马拥挤, 无正 alpha(desc 08-31 证伪)。",
    "net_margin": "同 roe 白马拥挤, 无正 alpha(desc 08-31 证伪)。",
    "revenue_growth": "10 年证伪 t≈0(h5/10/20=0.36/0.15/-0.01, sfc=0.5, 净-0.45%): 08-31 的 "
                      "PASS 是覆盖缺口假阳。见 [[finagent-10yr-backfill-reverify]]。",
    "profit_growth": "利润增速无 alpha(基数效应/一次性损益噪声, desc 08-31 证伪)。",
    "debt_to_asset": "做多低杠杆仅 +0.1% 无 alpha; 高杠杆 h20 -0.82% t=-4.76 只能当过滤器/排除项, "
                     "不是信号(desc 08-31)。",
    # ── 研报评级(analyst 家族) ──
    "analyst_rating": "研报评级(评级共识分水平)。"
                      "⚠ **死因三面互不等·未对账(2026-10-16 审计 §3.8; 原文案「无有效指标」已删)**："
                      "① 本簿旧文案「10 年重验『无样本』(覆盖不足), 无有效指标」; "
                      "② `docs/factor-resurrection-registry.json`(2026-10-16 12:07)重判「死于【覆盖闸】(⛔ 非 α≈0)」, "
                      "`death_category` 由 `truly_dead` 改 `data_defect`; "
                      "③ 记忆 [[finagent-analyst-rating-factor]] 实测根因 = `rank(pct=True)` **并列选空 bug**"
                      "(最低分并列占比 54% > selection ⇒ 选 0 只; 09-05 已改 `method=\"first\"`), "
                      "修后为「真结果但负显著」(h5/10/20 净 t=−11.94/−10.96/−10.84)。"
                      "⚠ 三者不是同一句话: 「无有效指标」这一**否定结论形状**未被 ②③ 支持。"
                      "见 [[finagent-analyst-rating-factor]]。",
    "rating_upgrade": "评级上调(评级变化事件 · 巨潮 `rating_change` 调高): 覆盖极稀疏(**0.42%**)"
                      "+前视修正后不显著(会员溢价 t1.84→0.71); "
                      "10 年重验 FAIL@h5/10/20(t=1.04/-0.37/-3.06, h20 显著负 -0.51%)。"
                      "⚠ **三处记录互不等·未对账(2026-10-16 审计 §3.2)**：本簿(10 年重验 t=1.04/−0.37/−3.06) · "
                      "因子自产物(事件研究全网叠加纯净集 679: +0.59% **t=2.77**, 见 [[finagent-analyst-rating-factor]]) · "
                      "`docs/factor-resurrection-registry.json`。⚠ 原文『仅回撤轴单桶正 t≈2.3<Bonferroni』系从 `roe` 误复制。"
                      "见 [[finagent-reverify-all-factors]]。",
    # ── 资金流(追高马甲 / 突变≠水平) ──
    "main_net_flow": "主力净流入水平=追高马甲, ⚠ 2026-09-25 更正口径：**不是「无 alpha」，头部实测是【显著负 α】(t=−3.56)** → 该记的是方向不是空结论；**回避用法已落地**（`chase_filters._check_money_flow_chase`, B5/`#30`）。见 [[finagent-moneyflow-factor-dead]]。",
    "super_large_flow": "超大单净流入同族, ⚠ 2026-09-25 更正口径：**不是「资金流死」，实测 ex −0.83% / t −3.63 =【显著负】** → 同 main_net_flow，该记方向。"
                        "⚠⚠ **2026-10-31 订正（用户逐字点名）：原句「回避用法在跑（`chase_filters._check_money_flow_chase`, B18）」是假的** —— "
                        "① 该函数**唯一 SQL** 是 `SELECT main_net FROM money_flow_daily`（`chase_filters.py:150`），**不读 `super_large`**；"
                        "② B18 的处方是**超大单净流出规避**（`docs/falsified-registry.md:125`），而 `#30` 的判据是 `_mf_mean > 8.0` = **净流入追高** ⇒ **方向相反**。"
                        "⇒ **超大单通道级的回避用法未实现**。⚠ 活着的流出闸是 `#27 主力净流出`（`chase_filters.py:111-120`），但它读**父集** `main_net`（Sina 口径下 `large = main - super_large`），"
                        "⛔ 不能算作 B18 已落地。见 [[finagent-moneyflow-factor-dead]]。",
    "moneyflow_surge": "广发 P0 资金流突变 t≈0(突变≠水平, 也死)。见 [[finagent-industry-prosperity-dead]]。",
    # ── 板块(分组轮动全死 / 板块动量=放大器) ──
    "sector_ret": "板块等权动量广播到个股无 alpha: 双向×三 horizon 全 FAIL, net 全负/≈0, "
                  "train/test 异号(回测 09-10 FAIL)。见 [[finagent-sector-index-precious-metals]]。",
    "sector_rel_ret": "板块内相对强弱=强短周期反转, 双探针均证伪: 做多板块内胜者单调负"
                      "(-0.69%/-1.02%/-1.47%) + 行业内中性动量 spread -1.253%(11年10年负), "
                      "价值=负向过滤器非正 alpha 源(回测 09-10 FAIL)。见 [[finagent-sector-index-precious-metals]]。",
    # ── 大宗交易(机构 alpha 是龙虎榜通道特有, 大宗域 12 回测全 FAIL) ──
    "block_premium": "大宗溢价 12 回测全 FAIL, 机构 alpha 是龙虎榜通道特有非大宗。见 [[finagent-blocktrade-domain-dead]]。",
    "block_inst_net": "大宗机构净买入同大宗交易域, 12 回测全 FAIL。见 [[finagent-blocktrade-domain-dead]]。",
    # ── 股东户数(数据墙: 缺 27% 无披露) ──
    "holder_change": "股东户数变化 #268 回测 FAIL, 缺 27% 无披露(覆盖缺口非信号)。见 [[finagent-holder-change-dead]]。",
    # ── ⭐ 2026-10-31 补 · 13 个 PIT 单季基本面因子（账本 `A3` 步骤 3；两轮全 FAIL）──
    #   ⭐ **为什么走「补 DEAD_EVIDENCE」而不是手改状态格**：本文件 `:143-147` 的既有先例
    #     （A13 竞赛池 4 因子）逐字写着 —— `dead` 的准入条件就是「必配 `DEAD_EVIDENCE`」，
    #     所以「把它们落成 dead」的正确做法**不是改 seed()、也不是直接 UPDATE 状态格**，
    #     而是**补上它们该有的死因**，再由 `record_verdict("FAIL")` 走审计路径迁移。
    #   ⭐ 证据（一行一行的数，⛔ 不是转述）：
    #     · `logs/tmp/_fpit_bt_results_20261031.jsonl`（默认口径, 13 行）
    #     · `logs/tmp/_fpit_bt_results_exfin_20261031.jsonl`（剔除金融口径, 13 行）
    #   ⭐ 口径：`_load_qfq` + `attach_pit(columns="all")` · selection=0.10 · h=20 · neutralize="sector,size"
    #     ⚠ 剔金融那一轮的规则写在 `logs/tmp/_fpit_prereg_exfin_20261031.md`（04:43:35 写盘, 04:43:57 起跑）
    #   ⭐ 判决：**13/13 两轮全 FAIL**，`max|t|=1.378`；剔金融只把 |t| 挪动 ≤0.180 且**方向不一致**
    #     （|t| 变大 7 / 变小 6）⇒ **口径不是它们 FAIL 的原因**。
    #     全文 `docs/audit-20261031/fpit-13-first-backtest-20261031.md`（§0–§9）。
    #   ⚠ 措辞纪律：这两行读数是 **`test_t` / `net` / `coverage`**；`p` 在结果件里是 **null**
    #     （⇒ 置换 p 那一门**判不了**，⛔ 不写成「p 大」）。故下面只断「未测得正 alpha」，
    #     ⛔ 不断「已证反向」（除 `fpit_ap_days` 外没有一条 |t| 过 2）。
    "fpit_ap_days": "PIT 单季基本面(finance_pit as-of)。2026-10-31 **两轮全 FAIL**: 默认口径 test t=−1.365 · 剔金融 t=−1.357（direction=high, 覆盖 0.913→0.909, net −0.356%/−0.356%）⇒ 未达 |t|≥2 且动态成本后净超额为负 ⇒ **未测得正 alpha**。见 `docs/audit-20261031/fpit-13-first-backtest-20261031.md`。",
    "fpit_cash_ratio": "PIT 单季基本面(finance_pit as-of)。2026-10-31 **两轮全 FAIL**: 默认口径 test t=−0.589 · 剔金融 t=−0.569（direction=high, 覆盖 0.965→0.941, net −0.286%/−0.287%）⇒ **未测得正 alpha**；另**子区间符号不一致**。见 `docs/audit-20261031/fpit-13-first-backtest-20261031.md`。",
    "fpit_fin_exp_ratio": "PIT 单季基本面(finance_pit as-of)。2026-10-31 **两轮全 FAIL**: 默认口径 test t=+0.277 · 剔金融 t=+0.279（direction=low, 覆盖 0.941→0.936, net −0.258%/−0.258%）⇒ **未测得正 alpha**；另 **train/test 异号 + 子区间符号不一致**。见 `docs/audit-20261031/fpit-13-first-backtest-20261031.md`。",
    "fpit_icf_ratio": "PIT 单季基本面(finance_pit as-of)。2026-10-31 **两轮全 FAIL**: 默认口径 test t=−1.024 · 剔金融 t=−1.143（direction=low, 覆盖 0.951→0.927, net −0.314%/−0.318%）⇒ **未测得正 alpha**；另**子区间符号不一致**。见 `docs/audit-20261031/fpit-13-first-backtest-20261031.md`。",
    "fpit_intang_ratio": "PIT 单季基本面(finance_pit as-of)。2026-10-31 **两轮全 FAIL**: 默认口径 test t=+0.074 · 剔金融 t=+0.095（direction=low, 覆盖 0.958→0.934, net −0.225%/−0.245%）⇒ **未测得正 alpha**；另 **train/test 异号**。见 `docs/audit-20261031/fpit-13-first-backtest-20261031.md`。",
    "fpit_inv_income_dep": "PIT 单季基本面(finance_pit as-of)。2026-10-31 **两轮全 FAIL**: 默认口径 test t=+0.487 · 剔金融 t=+0.445（direction=low, 覆盖 0.465→0.463, net −0.209%/−0.211%）⇒ **未测得正 alpha**；⚠ 覆盖仅 46.5%（样本本就不足）。见 `docs/audit-20261031/fpit-13-first-backtest-20261031.md`。",
    "fpit_ncf_ratio": "PIT 单季基本面(finance_pit as-of)。2026-10-31 **两轮全 FAIL**: 默认口径 test t=−0.055 · 剔金融 t=+0.001（direction=low, 覆盖 0.915→0.891, net −0.250%/−0.250%）⇒ **未测得正 alpha**；⚠ 两轮 t **异号** ⇒ 连方向都不稳。见 `docs/audit-20261031/fpit-13-first-backtest-20261031.md`。",
    "fpit_nonop_dep": "PIT 单季基本面(finance_pit as-of)。2026-10-31 **两轮全 FAIL**: 默认口径 test t=−0.033 · 剔金融 t=+0.008（direction=low, 覆盖 0.536→0.533, net −0.255%/−0.254%）⇒ **未测得正 alpha**；⚠ 剔金融后 t **翻号** ⇒ 对是否含金融股敏感。见 `docs/audit-20261031/fpit-13-first-backtest-20261031.md`。",
    "fpit_sale_exp_ratio": "PIT 单季基本面(finance_pit as-of)。2026-10-31 **两轮全 FAIL**: 默认口径 test t=−0.275 · 剔金融 t=−0.289（direction=low, 覆盖 0.926→0.921, net −0.250%/−0.252%）⇒ **未测得正 alpha**。见 `docs/audit-20261031/fpit-13-first-backtest-20261031.md`。",
    "fpit_sq_np_yoy": "PIT 单季基本面(finance_pit as-of)。2026-10-31 **两轮全 FAIL**: 默认口径 test t=+1.198 · 剔金融 t=+1.378（direction=high, 覆盖 0.729→0.708, net −0.131%/−0.119%）⇒ **未测得正 alpha**（本族最大 |t|，仍 <2）；另**缺失机制非随机**。见 `docs/audit-20261031/fpit-13-first-backtest-20261031.md`。",
    "fpit_sq_rev_yoy": "PIT 单季基本面(finance_pit as-of)。2026-10-31 **两轮全 FAIL**: 默认口径 test t=+1.233 · 剔金融 t=+1.357（direction=high, 覆盖 0.886→0.863, net −0.130%/−0.120%）⇒ **未测得正 alpha**；另 **train/test 异号 + 子区间符号不一致** ⇒ 正的那一点点也在训练段之外。见 `docs/audit-20261031/fpit-13-first-backtest-20261031.md`。",
    "fpit_sue": "PIT 单季基本面(finance_pit as-of)。2026-10-31 **两轮全 FAIL**: 默认口径 test t=−0.693 · 剔金融 t=−0.540（direction=high, 覆盖 0.705→0.688, net −0.250%/−0.243%）⇒ **未测得正 alpha**；另 **train/test 异号 + 子区间符号不一致**。见 `docs/audit-20261031/fpit-13-first-backtest-20261031.md`。",
    "fpit_wc_ratio": "PIT 单季基本面(finance_pit as-of)。2026-10-31 **两轮全 FAIL**: 默认口径 test t=+0.064 · 剔金融 t=+0.085（direction=high, 覆盖 0.946→0.941, net −0.282%/−0.280%）⇒ **未测得正 alpha**（t≈0，无任何信号迹象）。见 `docs/audit-20261031/fpit-13-first-backtest-20261031.md`。",
}


# ── 非原子因子角色(显式登记, 不是 orphan 兜底) ───────────────────────────────
# wired 因子不在 factor_library.FACTORS(非截面选股), 而是「配置/时机」角色。
# 显式声明 role, 让 check_summary_consistency 能验证「orphan == 有 role 的 wired」,
# 而非「orphan == 未分类残留」。未来新增配置/时机角色须在此登记 role, 否则对账报缺。
ROLE: dict[str, str] = {
    "dividend_lowvol": "config/timing(红利低波防御底仓, 非截面选股)",
    "panic_extreme": "config/timing(恐慌极值反向时机, 非截面选股)",
}


# ── DB 表 ────────────────────────────────────────────────────────────────────
SCHEMA = """
CREATE TABLE IF NOT EXISTS factor_registry (
    factor     TEXT PRIMARY KEY,
    state      TEXT NOT NULL,              -- live/observing/wired/dead
    since      TEXT NOT NULL,              -- 进入该状态的日期(YYYY-MM-DD)
    note       TEXT,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS factor_interventions (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    factor     TEXT NOT NULL,
    state_from TEXT,                       -- 迁移前状态(NULL=首录)
    state_to   TEXT NOT NULL,
    who        TEXT NOT NULL,              -- 干预者(seed/manual/cli/模块名)
    why        TEXT NOT NULL,              -- 为什么(证据/理由, 必填)
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
"""


def _init_db() -> sqlite3.Connection:
    c = sqlite3.connect(DB)
    c.execute("PRAGMA busy_timeout=5000")
    c.executescript(SCHEMA)
    c.commit()
    return c


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _today_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


# ── 核心 API ────────────────────────────────────────────────────────────────

def register(factor: str, state: str, who: str, why: str,
             note: str | None = None, *, human_approved: bool = False) -> bool:
    """登记/迁移一个因子的状态, 并追加一条干预记录(append-only)。

    - state 必须在 STATES 内。
    - 若状态不变, 只刷新 note, 不追加干预(避免同状态噪音)。
    - 返回 True 表示发生真实迁移(追加了干预), False 表示无状态变化。
    - **迁入 live 必须走人工通道**: ``human_approved=True`` 只由
      ``record_verdict(..., approve=True)`` 与 ``scripts/factor_promotion.py
      promote`` 传入。原始 ``register``/CLI 直接置 live 会被拒绝 —— 契约 §1
      只给了 PASS→live 一条人工通道, 而「死→活」是本项目最贵的错误方向。
    """
    if state not in STATES:
        raise ValueError(f"非法状态 {state!r}(应 {STATES})")
    if not why or not why.strip():
        raise ValueError("干预必须给出 why(理由/证据), 见「谁/为什么/何时」审计铁律")
    c = _init_db()
    try:
        row = c.execute("SELECT state FROM factor_registry WHERE factor=?", (factor,)).fetchone()
        old = row[0] if row else None
        if state == LIVE and old != LIVE and not human_approved:
            raise ValueError(
                "⛔ register 不能直接置 live: 升 live 只有人工通道 —— "
                "record_verdict(..., approve=True) 或 "
                "scripts/factor_promotion.py promote")
        now = _now()
        if old == state:
            c.execute("UPDATE factor_registry SET note=?, updated_at=? WHERE factor=?",
                      (note, _today_iso(), factor))
            c.commit()
            return False
        c.execute(
            "INSERT INTO factor_registry (factor,state,since,note,updated_at) "
            "VALUES (?,?,?,?,?) "
            "ON CONFLICT(factor) DO UPDATE SET state=excluded.state, since=excluded.since, "
            "note=excluded.note, updated_at=excluded.updated_at",
            (factor, state, now, note, _today_iso()))
        c.execute(
            "INSERT INTO factor_interventions (factor,state_from,state_to,who,why) VALUES (?,?,?,?,?)",
            (factor, old, state, who, why))
        c.commit()
        logger.info("因子登记簿 %s: %s -> %s (who=%s) %s", factor, old, state, who, why)
        return True
    finally:
        c.close()


def state(factor: str) -> dict | None:
    """读单因子当前状态(含 since/note), 无记录返回 None。"""
    c = _init_db()
    try:
        row = c.execute("SELECT factor,state,since,note,updated_at FROM factor_registry WHERE factor=?",
                        (factor,)).fetchone()
        if not row:
            return None
        return {"factor": row[0], "state": row[1], "since": row[2],
                "note": row[3], "updated_at": row[4]}
    finally:
        c.close()


def states() -> dict[str, dict]:
    """全量当前状态 {factor: {state,since,note,updated_at}}。"""
    c = _init_db()
    try:
        rows = c.execute("SELECT factor,state,since,note,updated_at FROM factor_registry "
                         "ORDER BY factor").fetchall()
        return {r[0]: {"state": r[1], "since": r[2], "note": r[3], "updated_at": r[4]}
                for r in rows}
    finally:
        c.close()


def interventions(factor: str | None = None, limit: int = 200) -> list[dict]:
    """append-only 干预历史(新→旧)。factor=None 返回全部。"""
    c = _init_db()
    try:
        if factor:
            rows = c.execute(
                "SELECT factor,state_from,state_to,who,why,created_at FROM factor_interventions "
                "WHERE factor=? ORDER BY id DESC LIMIT ?", (factor, limit)).fetchall()
        else:
            rows = c.execute(
                "SELECT factor,state_from,state_to,who,why,created_at FROM factor_interventions "
                "ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [{"factor": r[0], "state_from": r[1], "state_to": r[2],
                 "who": r[3], "why": r[4], "created_at": r[5]} for r in rows]
    finally:
        c.close()


# ── 种子: 从现有分散知识一次性收敛 ────────────────────────────────────────────

def seed() -> dict[str, int]:
    """把散落四处的现状收敛进登记簿(幂等: 同状态不重复写干预)。

    来源:
      wired      — effective-factor-wiring.json(红利底仓/恐慌时机, 09-07)
      observing  — observation-tracker-config.json(12 条观察, 09-08 起; 09-19 起可由
                   `factor_pnl_tracker.add_observation` **追加**新 cohort, append-only)
      untested   — 铁律默认(凡未证明结构性的原子因子一律 untested; **09-19 前写 dead**)
      dead       — 仅当该因子**已有 `DEAD_EVIDENCE`** 时直接落 dead(不靠默认)
    返回 {state: 写入的因子数}。
    """
    counts = {s: 0 for s in STATES}
    # 已接线(配置/时机角色, 非截面信号)
    wired = {
        "dividend_lowvol": "红利低波防御底仓, 已接线执行轨(季度主调仓+月度硬触发), 位置正确。"
                           "见 [[finagent-dividend-lowvol-defensive]] / effective-factor-wiring.json。",
        "panic_extreme": "恐慌极值反向时机, C2 已接线执行轨(510300, 现金20%, 持20交易日)。"
                         "见 [[finagent-panic-rebalance-c2]] / effective-factor-wiring.json。",
    }
    # 观察层(record-only, 未接线)
    observing = {
        "dt_inst_net": "机构净流入, NW-t 存活但 DSR<0.95+覆盖<20% 双闸 FAIL, 观察层 record-only。",
        "size": "小市值 β 非 α(regime 顺风), 观察层基线对照。",
        "analyst_upside": "覆盖陷阱+假阳, 观察层基线对照。",
        "insider_net": "h20 已死, 观察层保留作对照基线。",
        "smart_analyst": "dt_inst_net 窄表亲, 观察层前向验证同构性。",
    }
    for f, why in wired.items():
        if register(f, WIRED, "seed", f"[seed 收敛] {why}", note=why):
            counts[WIRED] += 1
    for f, why in observing.items():
        if register(f, OBSERVING, "seed", f"[seed 收敛] {why}", note=why):
            counts[OBSERVING] += 1

    # 铁律默认(09-19 修订): factor_library 里所有未显式登记的原子因子 → **untested**。
    # ⚠ 旧版一律写 dead —— 拆分理由见模块 docstring: 「未测」与「已证伪」是两件事,
    #   混在一个状态里会让未测因子被报表读成死因子(撞用户永久批评②)。
    # 有 DEAD_EVIDENCE 的直接落 dead; 无证据的留 untested。
    # 批量写 registry 行(不写逐条干预, 避免 N 条噪音; 默认态记在 note)。
    from src.agent import factor_library as fl
    c = _init_db()
    try:
        existing = {r[0] for r in c.execute("SELECT factor FROM factor_registry").fetchall()}
        now = _now()
        for name in fl.FACTORS:
            if name in existing:
                continue
            _ev = DEAD_EVIDENCE.get(name)
            _st = DEAD if _ev else UNTESTED
            _note = _ev or ("未测: 已入库但从未在当前口径下过闸(09-19 登记)。"
                            "旧版此处写「铁律默认 dead」, 拆出 untested 就是为了不让"
                            "未测因子被读成死因子。见 [[work-style-forward-looking]]。")
            c.execute(
                "INSERT OR IGNORE INTO factor_registry (factor,state,since,note,updated_at) "
                "VALUES (?,?,?,?,?)",
                (name, _st, now, _note, _today_iso()))
            counts[_st] += 1
        c.commit()
    finally:
        c.close()
    annotate_dead()  # 幂等: 给「已落 dead 但 note 仍是默认」的补上死因(补 note + 干预记录)
    return counts


def annotate_dead() -> int:
    """把「铁律默认 dead」升级为「有证据的证伪」: 用 DEAD_EVIDENCE 填充 note, 并补一条干预记录。

    - 只更新 state='dead' 且 note 仍是「铁律默认」的因子, 不碰 wired/observing。
    - 干预记录 who='evidence'(与 seed 区分), 让每个死因可追溯。
    - 返回升级的因子数。
    """
    c = _init_db()
    n = 0
    try:
        for f, ev in DEAD_EVIDENCE.items():
            row = c.execute("SELECT state FROM factor_registry WHERE factor=?", (f,)).fetchone()
            if not row or row[0] != DEAD:
                continue  # 非 dead(如已接线/观察)不标死因
            c.execute("UPDATE factor_registry SET note=?, updated_at=? WHERE factor=?",
                      (ev, _today_iso(), f))
            has = c.execute("SELECT 1 FROM factor_interventions WHERE factor=? LIMIT 1", (f,)).fetchone()
            if not has:
                c.execute(
                    "INSERT INTO factor_interventions (factor,state_from,state_to,who,why) "
                    "VALUES (?,?,?,?,?)", (f, None, DEAD, "evidence", ev))
            n += 1
        c.commit()
    finally:
        c.close()
    return n


# ── L3 判决(三值) → 登记簿状态(四值) 的**唯一映射** ──────────────────────────
# 背景(总账 #33 / 记忆 [[finagent-357-bridge-done]]): `factor_backtester._verdict` 产
# PASS/NARROW/FAIL, 登记簿用 live/observing/wired/dead —— 两套词汇**不映射**, 故 NARROW
# 从未落库, 契约 §1 的「A-flip 唯一自动路径 NARROW→FAIL」结构性零对象。
#
# 语义(照抄契约 §1「不自动复活、不自动降级」):
#   FAIL   → dead       自动。降级 = 安全方向, 不设人工闸。
#   NARROW → observing  自动。窄而真是**观察层**(record-only, 未接线), 既不埋掉也不接线。
#   PASS   → observing  自动 + **挂人工**。升 live 必须显式 approve —— 「FAIL→PASS 永不自动」
#           (死→活 = 过拟合红旗, 契约 §1)。缺了人工闸的 PASS→live 是本项目最贵的错误方向。
VERDICT_PASS = "PASS"
VERDICT_NARROW = "NARROW"
VERDICT_FAIL = "FAIL"
VERDICTS = (VERDICT_PASS, VERDICT_NARROW, VERDICT_FAIL)

VERDICT_TO_STATE: dict[str, str] = {
    VERDICT_FAIL: DEAD,
    VERDICT_NARROW: OBSERVING,
    VERDICT_PASS: OBSERVING,          # 未 approve 时的落点(安全侧)
}
# PASS + approve 才允许的升级目标
VERDICT_PASS_APPROVED_STATE = LIVE

# 映射的**可达性**注记(09-19 实测, 见 docs/evidence-20260919-factor-defects.md §F2):
#   109 条已跑结果(10 split + 99 NW-t)中 verdict=NARROW 出现 **0 次**;
#   仅 1/109 行满足「唯一失败门=覆盖门」的必要条件(仍 FAIL, 因覆盖 < 5% 地板)。
#   ⇒ 本映射当前是**零对象**的桥: 它修的是词汇缺口, 不产生即时行为变化。
#   ⚠ 2026-09-25 订正: 原写「真正的上游阻塞是覆盖地板 COVERAGE_SPARSE_MIN, 须先决策」——
#   ⛔ **该决策已于 2026-09-25 02:07 落地**(`fbfe5a1`): `factor_backtester.py:150` 已是 `0.03`,
#   常量上方 :140-149 是完整裁决记录 + 审查条款(有效期 2027-03-31)。⇒ 本条注释已过期, 保留原文备查。
NARROW_OBJECTS_OBSERVED = 0


def record_expiry(factor: str, verdict: str, state: str, who: str,
                  months: int = EXPIRY_MONTHS, log_path: str | None = None) -> dict:
    """给**新判决**写一条 12 个月有效期（append-only JSONL）。⛔ 不改判决、⛔ 不写库。

    返回 `{ok, judged_on, expires_at, months, skipped?}`；写失败时 `{ok: False, reason}`。
    ⚠ **同 (factor, verdict, judged_on) 重复调用 = no-op**（重跑判决命令不会堆重复行）。
    """
    judged = date.today()
    exp = _expiry_of(judged, months)
    rec = {"factor": factor, "verdict": verdict, "state": state,
           "judged_on": judged.isoformat(), "expires_at": exp.isoformat(),
           "months": months, "who": who}
    p = pathlib.Path(log_path or EXPIRY_LOG)
    try:
        if p.exists():
            with p.open(encoding="utf-8") as f:
                for ln in f:
                    if not ln.strip():
                        continue
                    try:
                        old = json.loads(ln)
                    except json.JSONDecodeError:
                        continue          # ⚠ 坏行不阻断；扫描件另有坏行计数
                    if (old.get("factor") == factor and old.get("verdict") == verdict
                            and old.get("judged_on") == judged.isoformat()):
                        return {"ok": True, "skipped": "同日同判决已记", **rec}
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return {"ok": True, **rec}
    except Exception as e:      # ⛔ 不吞: 记进返回值, 判决本身不受影响
        return {"ok": False, "reason": f"{type(e).__name__}: {e}", **rec}


def record_verdict(factor: str, verdict: str, who: str, why: str,
                   approve: bool = False, note: str | None = None, *,
                   direction: str | None = None, horizon: int | None = None,
                   expected: dict | None = None, is_context: dict | None = None,
                   kind: str = "factor") -> dict:
    """把一次 L3 判决落到登记簿(走 `register` 的审计路径)。

    `approve=True` 只对 PASS 有意义(把落点从 observing 提到 live)。
    对 FAIL/NARROW 传 approve=True 是**无效**的 —— 返回 `approve_ignored=True`,
    因为契约 §1 只给了 PASS→live 一条人工通道, 其余升级/复活一律不自动。

    ── G-7(用户 2026-10-18 批准)──
    PASS / NARROW 判决**同时**追加到 `factor_pnl_tracker` 的观察名单(纸面账本,
    隔离执行轨)。落点是本函数 —— 它是**唯一的**判决落库入口(CLI `verdict` 也走它),
    因此「自动」= 不依赖人再跑一条命令, ⛔ 不是「在 backtester 里加钩子」。

    ── G-6(用户 2026-10-18 批准)──
    每次判决**同时**追加一条 `docs/verdict-expiry.jsonl`(判决日 + 12 个月),
    由 `scripts/verdict_expiry_scan.py` 定期扫。⚠ 只对**新判决**生效 ——
    老判决**一行都没有**(⛔ 不许事后改口径), 扫描件会把「无记录」与「已过期」分开报。

    ⚠ 缺 `direction` 时**不写**, 并在返回值里写明 `ok=False, reason=...` ——
      ⛔ 不许猜方向(猜出来的观察条目会污染前向对账), ⛔ 也不许静默跳过(判不了 ≠ 通过)。
    ⚠ `expected=None` 是默认: 不写点预测 ⇒ 不占 `_MAX_EXPECTED_ENTRIES` 配额。
    ⛔ 本桥只写观察层, ⛔ 不碰 execution_track / 两个账户账本。
    """
    if verdict not in VERDICTS:
        raise ValueError(f"非法判决 {verdict!r}(应 {VERDICTS})")
    approve_ignored = bool(approve and verdict != VERDICT_PASS)

    state = VERDICT_TO_STATE[verdict]
    needs_human = verdict == VERDICT_PASS and not approve
    if verdict == VERDICT_PASS and approve:
        state = VERDICT_PASS_APPROVED_STATE

    parts = [f"L3 判决 {verdict}"]
    if needs_human:
        parts.append("⚠ PASS 待人工审批升 live(不自动复活)")
    if verdict == VERDICT_NARROW:
        parts.append("窄通道 = 观察层, 不接线不自动升级")
    if note:
        parts.append(note)
    full_why = f"{why} | " + "; ".join(parts)

    migrated = register(factor, state, who, full_why,
                        human_approved=state == LIVE)

    # ── G-6: 新判决 → 12 个月有效期(append-only 旁挂, ⛔ 不改判决/不写库) ──
    expiry = record_expiry(factor, verdict, state, who)

    # ── G-7: PASS/NARROW → 观察名单(append-only, 隔离执行轨) ────────────────
    obs: dict = {"attempted": False, "ok": None, "reason": None}
    if verdict in (VERDICT_PASS, VERDICT_NARROW):
        if not direction:
            obs = {"attempted": True, "ok": False,
                   "reason": "缺 direction ⇒ 不写观察名单(⛔ 不猜方向; 补上 direction 后重跑即可)"}
        else:
            try:
                from src.agent import factor_pnl_tracker as fpt
                r = fpt.add_observation(
                    factor, direction, kind, full_why,
                    horizon=horizon, expected=expected, trigger=verdict,
                    is_context={"verdict": verdict, **(is_context or {})}, who=who)
                obs = {"attempted": True, **r}
            except Exception as e:          # ⛔ 不吞异常: 记下来, 判决本身已落库
                obs = {"attempted": True, "ok": False,
                       "reason": f"add_observation 抛异常: {type(e).__name__}: {e}"}
    else:
        obs = {"attempted": False, "ok": None, "reason": "FAIL ⇒ 不进观察名单(只落 dead)"}

    return {
        "factor": factor, "verdict": verdict, "state": state,
        "migrated": migrated, "needs_human": needs_human,
        "approve_ignored": approve_ignored, "why": full_why,
        "observation": obs, "expiry": expiry,
    }


# ── 报告 ────────────────────────────────────────────────────────────────────

def report() -> str:
    """markdown 分组报告(按状态)。"""
    st = states()
    by_state = {s: [] for s in STATES}
    for f, d in st.items():
        by_state.setdefault(d["state"], []).append((f, d))
    lines = ["# 因子登记簿 (factor_registry)", ""]
    lines.append(f"登记因子数: {len(st)} | 干预记录: {len(interventions(limit=10**6))}")
    lines.append("")
    # ⚠ 2026-10-16 补 `FILTER` —— 这个 dict 原先只有 5 个键，而循环走的是 6 个 `STATES`
    # ⇒ `label[FILTER]` 抛 KeyError。它**一直没炸**，只因为 `filter` 恒为 0 行（登记簿默认
    # `by_state.get(s, [])` 返回 `[]` 不报错，缺的键要到 `label[s]` 那一行才炸）——
    # 即「隐患被一个默认值挡着」（准则 20）。2026-10-16 首次有 4 个因子落 `filter` 时暴露。
    label = {LIVE: "live 接线(信号源)", OBSERVING: "observing 观察层",
             WIRED: "wired 接线(配置/时机)", DEAD: "dead 已证伪(有死因)",
             UNTESTED: "untested 未测(入库没过闸)",
             FILTER: "filter 负向证据成立(可用作排除/回避过滤器, ⛔ 非正向 α)"}
    for s in STATES:
        rows = by_state.get(s, [])
        lines.append(f"## {label[s]} ({len(rows)})")
        for f, d in sorted(rows):
            note = f" — {d['note']}" if d.get("note") else ""
            lines.append(f"- **{f}** `{d['state']}` since {d['since']}{note}")
        lines.append("")
    return "\n".join(lines)


# ── CLI ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys

    args = sys.argv[1:]
    if args and args[0] == "seed":
        print(seed(), flush=True)
    elif args and args[0] == "annotate":
        print(f"annotated={annotate_dead()}", flush=True)
    elif args and args[0] == "register":
        # python -m src.agent.factor_registry register <factor> <state> <who> <why...>
        if len(args) < 5:
            print("用法: register <factor> <state> <who> <why...>", flush=True)
            raise SystemExit(2)
        f, st, who = args[1], args[2], args[3]
        why = " ".join(args[4:])
        try:
            changed = register(f, st, who, why)
        except ValueError as exc:
            print(f"ERROR: {exc}", flush=True)
            raise SystemExit(2)
        print("migrated" if changed else "no-op(same state)", flush=True)
    elif args and args[0] == "verdict":
        # python -m src.agent.factor_registry verdict <factor> <PASS|NARROW|FAIL> <who> [--approve] <why...>
        if len(args) < 5:
            print("用法: verdict <factor> <PASS|NARROW|FAIL> <who> [--approve] <why...>", flush=True)
            raise SystemExit(2)
        f, vd, who = args[1], args[2], args[3]
        rest = list(args[4:])
        appr = "--approve" in rest
        rest = [x for x in rest if x != "--approve"]
        # G-7：可选上下文 —— 给了 direction 才会写观察名单（⛔ 不给就不猜）
        _dir = _hz = None
        if "--direction" in rest:
            i = rest.index("--direction")
            _dir = rest[i + 1] if i + 1 < len(rest) else None
            del rest[i:i + 2]
        if "--horizon" in rest:
            i = rest.index("--horizon")
            _hz = int(rest[i + 1]) if i + 1 < len(rest) else None
            del rest[i:i + 2]
        r = record_verdict(f, vd, who, " ".join(rest) or "(无)", approve=appr,
                           direction=_dir, horizon=_hz)
        if r["approve_ignored"]:
            print(f"⚠ approve 对 {vd} 无效(契约 §1: 只 PASS→live 有人工通道), 已忽略", flush=True)
        print(f"{f}: {vd} -> {r['state']}"
              + ("  ⚠ 待人工审批升 live" if r["needs_human"] else "")
              + ("" if r["migrated"] else "  (no-op: 同状态)"), flush=True)
        _o = r["observation"]
        if _o.get("attempted"):
            print("观察名单: " + ("已追加" if _o.get("ok") else f"未写 — {_o.get('reason')}"),
                  flush=True)
        _e = r["expiry"]
        print("有效期: " + (f"至 {_e['expires_at']}（{_e['months']} 个月"
                          + ("，同日同判决已记" if _e.get("skipped") else "") + "）"
                          if _e.get("ok") else f"未记 — {_e.get('reason')}"), flush=True)
    else:
        print(report(), flush=True)
