"""因子总结一致性检查 — 把「两道算术对账」变成可重跑流程。

背景 (09-16): 因子总结里 3 处数字错误的根因是没做交叉验证:
  - 「量价 21 死」混了「历史证伪数」vs「当前 factor_library 因子数」(21 vs 8)
  - 「dead=26」把 wired=2(非原子配置/时机角色)错误减进 33 原子因子
  - 5 个新增因子未登记(seed 后再没重跑) → 实库 dead=23 vs 代码意图 28
本脚本把不变量变成可重跑命令, 任何一道不过 = 退出码非 0。

不变量(全部实测, 非推断):
  1. 维度加总 == 因子总数 (子分类加总 == 父分类)
  2. 状态加总: live+observing+dead+**untested** == 原子因子总数; wired == 非原子(配置/时机)数
  3. dead 因子 == DEAD_EVIDENCE 因子(全有证据, 无「铁律默认」残留)
     ⚠ 09-19 拆态后此条**更准**: 旧的「铁律默认」现在归 `untested`(不是 dead),
       故 `dead` 集合 ≡ 有死因证据的集合(判过 FAIL 的), 不再混入未测因子。
       `untested` 是「入库但没过闸」—— 它**不是**「已证伪」, 不受本条约束。
  4. factor_registry 与 factor_library 无缺失(新增因子未登记 = missing 非空)

用法: python scripts/check_summary_consistency.py
退出码: 0 = 全部自洽; 1 = 有矛盾(打印明细)
"""

from __future__ import annotations

import os
import sqlite3
import sys
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")
# 脚本在 scripts/ 下, 需把仓库根加进 sys.path 才能 import src.*
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.agent.factor_library import FACTORS
from src.agent.factor_registry import (
    DB,
    DEAD,
    FILTER,
    LIVE,
    OBSERVING,
    UNTESTED,
    WIRED,
    DEAD_EVIDENCE,
    ROLE,
)

# ── 维度分类(单一事实源) ──────────────────────────────────────────────────────
# 与 factor_library.FACTORS 一一对应; 新增因子须在此登记维度, 否则下面 self-check 报 orphan。
DIMENSIONS: dict[str, str] = {
    # 量价技术(13; 09-19 +5 研究轨)
    "ret": "量价技术", "rel_ret": "量价技术", "turnover_avg": "量价技术",
    "turnover_zscore": "量价技术", "vol_ratio": "量价技术", "close_pos": "量价技术",
    "ret_vol": "量价技术", "gap": "量价技术",
    "max_ret_20": "量价技术", "idio_vol": "量价技术", "idio_skewness": "量价技术",
    "amihud_illiq": "量价技术", "updown_vol_ratio": "量价技术",
    # 板块(2)
    "sector_ret": "板块", "sector_rel_ret": "板块",
    # 估值/规模(9; 09-26 +4 竞赛池)
    "pe_ttm": "估值", "pb": "估值", "size": "估值", "ps_ttm": "估值", "pcf_ncf": "估值",
    # 09-26 补（A13 竞赛池）：四个都是价格/账面倍数 ⇒ 同一「估值」维度。
    # ⚠ 依据 = 各自 description 自己点名的机制（价值/便宜），⛔ 不是为凑齐而填。
    "bm_ttm": "估值", "sp_ttm": "估值", "bm_lf": "估值", "ev_ebit_lyr": "估值",
    # 资金流/事件(7)
    "dt_inst_net": "资金流", "insider_net": "资金流", "block_premium": "资金流",
    "block_inst_net": "资金流", "main_net_flow": "资金流", "super_large_flow": "资金流",
    "moneyflow_surge": "资金流",
    # 基本面(12; 09-19 +6 研究轨)
    "roe": "基本面", "roa": "基本面", "net_margin": "基本面", "revenue_growth": "基本面",
    "profit_growth": "基本面", "debt_to_asset": "基本面",
    "accrual_proxy": "基本面", "asset_growth": "基本面", "equity_growth": "基本面",
    "current_ratio": "基本面", "quick_ratio": "基本面", "operating_margin": "基本面",
    # 2026-10-31 补（finance_pit 丙）：三个 `fpit_*` 的数据源是 `finance_pit` 财报 EAV，
    # ⚠ 维度依据 = 各自 description 自己点名的机制（营收增速 / 销售费用率 / 现金比率），
    #   ⛔ 不是「因为名字里有财务」而凑类。⇒ 同「基本面」。
    "fpit_sq_rev_yoy": "基本面", "fpit_sale_exp_ratio": "基本面", "fpit_cash_ratio": "基本面",
    # 2026-10-31 补（finance_pit 丙 · 第二批 10 个）：维度的判据是**各自 description 自己点名的机制**，
    # ⛔ 不是「名字里带 fpit / 财务」而凑类。逐个对照：
    #   单季归母净利同比(盈利动量) · 财务费用率(利息负担) · 投资收益依赖度(盈余质量) ·
    #   营业外依赖度(盈余质量) · 净营运资本/总资产(短期流动性) · 应付账款周转天数(营运资金占用) ·
    #   无形资产/总资产(资产结构) · 投资活动现金流(扩张强度) · 筹资活动现金流(外部融资依赖) ·
    #   标准化预期外盈余(盈余意外/PEAD)
    #   —— 十项全是**财报科目派生**, 与既有 `roe`/`current_ratio`/`accrual_proxy` 同域 ⇒ 同「基本面」。
    "fpit_sq_np_yoy": "基本面", "fpit_fin_exp_ratio": "基本面",
    "fpit_inv_income_dep": "基本面", "fpit_nonop_dep": "基本面",
    "fpit_wc_ratio": "基本面", "fpit_ap_days": "基本面",
    "fpit_intang_ratio": "基本面", "fpit_icf_ratio": "基本面",
    "fpit_ncf_ratio": "基本面", "fpit_sue": "基本面",
    # 分析师(4)
    "analyst_rating": "分析师", "analyst_upside": "分析师", "rating_upgrade": "分析师",
    "smart_analyst": "分析师",
    # 其他(1)
    "holder_change": "其他",
}


def _registry_states() -> dict[str, str]:
    c = sqlite3.connect(DB)
    try:
        return {r[0]: r[1] for r in c.execute("SELECT factor, state FROM factor_registry").fetchall()}
    finally:
        c.close()


def main() -> int:
    errors: list[str] = []

    factors = set(FACTORS)
    n = len(factors)

    # ── 1. 维度加总 == 总数 ──
    undim = factors - set(DIMENSIONS)
    orphan_dim = set(DIMENSIONS) - factors
    if undim:
        errors.append(f"维度缺失(新增因子未分类): {sorted(undim)}")
    if orphan_dim:
        errors.append(f"维度孤儿(已删因子仍留维度): {sorted(orphan_dim)}")
    # ⚠ 09-19 修: 原为 `DIMENSIONS[f]` —— 新增因子未分类时**先 KeyError 崩掉**,
    #   而不是把它 append 进 errors(上面两行已经 append 了!) ⇒ 用户看到 traceback
    #   而非「维度缺失(新增因子未分类): [...]」那条清晰消息。**守卫被自己的下游击穿**:
    #   这个 self-check 从没被喂过「新增因子未分类」的已知坏版本, 所以没人发现它会崩。
    #   ⇒ 改 `.get(f, \"未分类\")`: 未知维度落进独立的「未分类」桶, 加总仍 == n,
    #   报告照常输出, 错误走 errors 列表(而非异常)。
    dim_cnt = Counter(DIMENSIONS.get(f, "未分类") for f in factors)
    if sum(dim_cnt.values()) != n:
        errors.append(f"维度加总 {sum(dim_cnt.values())} != 因子总数 {n}: {dict(dim_cnt)}")

    # ── 2. 状态加总 == 总数 ──
    reg = _registry_states()
    missing = sorted(factors - set(reg))
    if missing:
        errors.append(f"factor_library 有 {len(missing)} 因子未登记进 factor_registry: {missing}")
    orphan = set(reg) - factors
    st = Counter(reg.get(f, "?") for f in factors)
    # ⚠ 2026-09-25：加第 6 态 `FILTER` 必须**同时**进这个加总 —— 否则将来真有因子落进
    #   `filter` 时，本式会**假报**「原子状态加总 != n」（症状会指向错的地方）。
    atomic = st[LIVE] + st[OBSERVING] + st[DEAD] + st[UNTESTED] + st[FILTER]
    if atomic != n:
        errors.append(f"原子状态加总 live{st[LIVE]}+observing{st[OBSERVING]}+dead{st[DEAD]}"
                      f"+untested{st[UNTESTED]}+filter{st[FILTER]}={atomic} != {n}")
    # wired 必须全部是「非原子」(不在 factor_library), 且 orphan 应恰为 wired
    wired_names = {f for f, s in reg.items() if s == WIRED}
    if wired_names != orphan:
        errors.append(f"wired({sorted(wired_names)}) != 非原子孤儿({sorted(orphan)}) — wired 混进了原子因子?")
    # wired 必须显式声明 role(非 orphan 兜底): 未分类残留 vs 已分类为 config/timing
    missing_role = wired_names - set(ROLE)
    if missing_role:
        errors.append(f"wired 因子缺 role 声明(应显式 config/timing, 非 orphan 兜底): {sorted(missing_role)}")

    # ── 3. dead ∪ filter == DEAD_EVIDENCE (全有证据, 无「铁律默认」残留) ──
    # ⚠ 2026-09-25 改：加第 6 态 `FILTER`（账本 `W58`/原 `P0-G-1`，用户点名授权）。
    #   语义：`filter` = **作为排除/回避过滤器可用**（负向证据成立、可用于「不做某类」），
    #   ⛔ **不是正向可交易 α**。⇒ 「有证伪证据」这个集合现在**由两态共同承载**。
    # ⚠ **零行 `FILTER` 时本式逐字等价于旧式**（`{…} | set()` == 旧 `dead_names`）⇒ 零行为变更。
    # ⛔ 两个方向的差集都报：**有证据但两态都不是**（漏登记）· **在两态却无证据**（铁律默认残留）。
    dead_names = {f for f, s in reg.items() if s == DEAD}
    filter_names = {f for f, s in reg.items() if s == FILTER}
    covered = dead_names | filter_names
    if covered != set(DEAD_EVIDENCE):
        only_evidence = sorted(set(DEAD_EVIDENCE) - covered)
        only_covered = sorted(covered - set(DEAD_EVIDENCE))
        errors.append(
            f"dead|filter 与 DEAD_EVIDENCE 不对齐: 有证据但两态都不是={only_evidence}, "
            f"在dead/filter但无证据(铁律默认残留)={only_covered}")
    # ⛔ 曾想加一条「同因子不许同时在两态」——**删掉了**：`dead_names & filter_names` 对 dict
    #   **天然恒空**（一个键只能取一个 state）⇒ 那是**空泛判据**（准则 06：它永不触发）。
    #   ⚠ 真要做这件事得去查【表里的行数 vs 因子数】（重复行），不是一个集合交。

    # ── 报告 ──
    print(f"factor_library 原子因子 = {n}")
    print(f"维度分布(加总应={n}) = {dict(dim_cnt)}  合计={sum(dim_cnt.values())}")
    print(f"状态分布(原子) = live{st[LIVE]} observing{st[OBSERVING]} dead{st[DEAD]} "
          f"untested{st[UNTESTED]} filter{st[FILTER]}  (合计应={n})")
    print(f"wired(非原子配置/时机) = {sorted(wired_names)}  (计 {len(wired_names)})")
    print(f"登记簿总数 = {len(reg)}  (应= {n} + {len(wired_names)})")
    print()

    if errors:
        print("❌ 一致性检查 FAIL:")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("✅ 一致性检查 PASS: 维度/状态/子分类三组加总全部自洽")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
