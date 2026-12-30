"""T8 三次验收：**卖出手数规则** —— 口径以**交易所原文**为准（用户 2026-09-25 裁决 #8）。

## ⚠⚠ 这个文件改过两次期望值，两次都是**我的口径错**，如实记录

| 版 | 口径 | 「持仓 150 卖 50」 | 怎么错的 |
|---|---|---|---|
| ① | 对 SELL **完全不查**手数 | 放行 | ⛔ 太宽 —— 那是 T8 的原缺陷 |
| ② | 用户口述 4 条 + 我加的 `q > odd_h`「至少含 1 手」 | **拒** | ⛔ **过度限制**：`q > odd_h` 在交易所规则里**不存在**，是我推断出来的 |
| ③ | **交易所原文**（本版） | **准** | ✅ |

⚠ 还撤回了第二处同源错误：原写「科创板 `inc==1` ⇒ 任意整数皆可」，而原文是
「单笔申报数量应当**不小于 200 股**」⇒ **1150 股卖 1 股是废单**。已加独立格子。

## 权威原文（2026-09-25 实取）

  · **深交所投资者服务部**（`investor.szse.cn/institute/rules/t20230706_601604.html`）逐字：
    「卖出股票时，**余额不足100股部分，应当一次性申报卖出**。」
  · **证监会吉林监管局**（`csrc.gov.cn/jilin/c105397/c1267916/content.shtml`）逐字：
    「申报卖出时，单笔申报数量应当**不小于200股**，超过200股的部分，可以以1股为单位递增。
     **余额不足200股时，应当一次性申报卖出**，如，199股需一次性申报卖出。」

⭐ 规则约束的是【余额不足 `lot` 的那一部分】必须**一次性**卖出，⛔ **不是**「必须含整手」。
"""
from __future__ import annotations

import pytest

from src.simulation.constraints import check_sell_lot

# ⚠ 用户 #8 的验收逐字：3股全卖；150 卖 50/100/150 可；卖 120 拒
CASES = [
    # (持仓, 卖出, 期望, 说明)
    (150, 150, True,  "全卖（持仓非整手也允许）"),
    (150, 100, True,  "整手；零股 50 留下（之后可一次性卖）"),
    (150,  50, True,  "⭐ **一次性卖出那不足 100 股的 50** —— 原文允许（上一版误拒）"),
    (150, 120, False, "零股被拆（卖 20 留 30）"),
    (150,  20, False, "零股被拆（卖 20 留 30）"),
    (150, 250, False, "超持仓"),
    (150,   0, False, "数量为 0"),
    (1230, 130, True,  "1 手 + 恰好那 30 股零股"),
    (1230, 230, True,  "2 手 + 恰好那 30 股零股"),
    (1230,  30, True,  "⭐ 只卖那 30 股零股 —— 原文允许（上一版误拒）"),
    (1230, 100, True,  "整手（零股留下）"),
    (1230, 120, False, "零股部分不符（20 ≠ 30）"),
    (1230,  20, False, "零股被拆（卖 20 留 10）"),
    (100,  100, True,  "全部卖出"),
    (100,   50, False, "无零股可卖却报非整手"),
    (100,   10, False, "同上"),
    (50,    50, True,  "持仓不足 100 ⇒ 可一次性全卖"),
    (50,    30, False, "持仓不足 100 时，那 50 必须**一次性**卖完，⛔ 不许拆"),
    (3,      3, True,  "⭐ 送股 3 股：全卖（用户验收逐字）"),
    (3,      1, False, "3 股零股不许拆开卖"),
]


def test_verbatim_rule_matrix():
    """⭐ 逐格对账（双向 —— 允许的与拒绝的都在表里）。"""
    bad = []
    for held, qty, want, why in CASES:
        ok, reason = check_sell_lot(qty, held, symbol="600519")
        if ok != want:
            bad.append((held, qty, want, ok, reason, why))
    assert not bad, "以下格子与规则不符:\n" + "\n".join(
        f"  持仓{h} 卖{q} 期望{want} 实得{ok}  {why}  ← {r}" for h, q, want, ok, r, why in bad)


@pytest.mark.parametrize("held,qty", [(150, 150), (150, 100), (150, 50), (1230, 130), (1230, 30)])
def test_allowed_cases_explicit(held, qty):
    """⚠ 逐条点名「允许」的那几格（含**上一版误拒**的那两格）。"""
    ok, reason = check_sell_lot(qty, held, symbol="600519")
    assert ok is True, f"持仓{held} 卖{qty} 被误拒: {reason}"


@pytest.mark.parametrize("held,qty", [(150, 120), (150, 20), (100, 50), (50, 30)])
def test_rejected_cases_explicit(held, qty):
    """⚠ 逐条点名「拒绝」的那几格 —— 它们**都是真的拆零股**（⛔ 不是"没有整手"）。"""
    ok, reason = check_sell_lot(qty, held, symbol="600519")
    assert ok is False and reason, f"持仓{held} 卖{qty} 竟然放行"


def test_user_acceptance_literal():
    """⭐ 用户 #8 验收逐字：3股全卖；150 卖 50/100/150 可；卖 120 拒。"""
    assert check_sell_lot(3, 3, symbol="600519")[0] is True
    for q in (50, 100, 150):
        assert check_sell_lot(q, 150, symbol="600519")[0] is True, f"150 卖 {q} 被拒"
    assert check_sell_lot(120, 150, symbol="600519")[0] is False


# ── 科创板 688 / 北交所：单笔下限 200 / 100，⛔ 不是"任意整数皆可" ──────────────

@pytest.mark.parametrize("qty,want", [(200, True), (201, True), (1150, True), (150, False),
                                      (100, False), (1, False), (50, False), (99, False)])
def test_star_market_min_200(qty, want):
    """⭐ **原文**（证监会吉林监管局逐字）：「申报卖出时，单笔申报数量应当不小于200股…
    余额不足200股时，应当一次性申报卖出」。

    ⚠ 本函数**替换**了旧版 `test_star_market_has_no_odd_lot` —— 那版断言
    「688 卖 1/50/99 股合法」，来源是**我自己的推断**（"科创板无零股概念"），
    ⛔ **与原文相反**：688 卖 1 股在交易所是**废单**。
    """
    ok, reason = check_sell_lot(qty, 1150, symbol="688017")
    assert ok is want, f"688 卖 {qty}（持仓 1150）期望 {want}，得 {ok} ← {reason}"


def test_star_market_balance_below_min():
    """⚠ 反向夹逼：持仓**不足 200** ⇒ 允许一次性全卖（⛔ 别把下限做成"永远卖不掉"）。"""
    ok, reason = check_sell_lot(150, 150, symbol="688017")
    assert ok is True, f"688 持仓 150 全卖被拒: {reason}"
    assert check_sell_lot(100, 150, symbol="688017")[0] is False, "100<200 且非全卖 ⇒ 应拒"


def test_bse_min_100():
    """⚠ **未核**：北交所那条**未取到原文**，按科创板同构**推断**（下限 100、1 股递增）。"""
    assert check_sell_lot(100, 1150, symbol="830799")[0] is True
    assert check_sell_lot(99, 1150, symbol="830799")[0] is False
    assert check_sell_lot(50, 50, symbol="830799")[0] is True     # 余额不足 ⇒ 一次性全卖


def test_no_symbol_defaults_to_main_board():
    """⚠ `symbol=None` 时按主板算（⛔ 不要因为拿不到 symbol 就一律放行）。"""
    assert check_sell_lot(120, 150)[0] is False
    assert check_sell_lot(50, 150)[0] is True
