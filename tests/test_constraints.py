"""Unit tests for A-share trading constraints."""

import pytest
from src.analysis.limit_up import limit_pct
from src.simulation.constraints import (
    check_board_lot,
    check_price_limit,
    check_circuit_breaker,
    _detect_market_from_symbol,
    _get_price_limit_pct_for_symbol,
    validate_order,
)


# ─────────────────────────────────────────────────────────────────────────────
# 跨实现一致性检查的夹具（⚠ 2026-09-28 加）
#
# ⭐ 为什么要这条：仓里有**两份**涨跌停幅度实现 ——
#   `analysis.limit_up.limit_pct`（回测侧）与
#   `simulation.constraints._get_price_limit_pct_for_symbol`（生产侧）。
#   它们分叉过**三次**，每次都是「改了 A 没改 B」：
#     ① 2026-08-29 只有 constraints 修了「ST 抢在板块前缀之前」的顺序
#     ② 2026-09-28 limit_up + factor_backtester 才发现同一个 bug（活了一个月）
#     ③ 2026-09-28 交叉核对抓到 `689`（科创板 CDR）只有 limit_up 有
#   ⇒ ⭐ 光靠「枚举板块代码」抓不住 —— 枚举永远漏。改成**要求两侧一致** ⇒ 谁漏谁红。
#
# ⚠ 名单要**覆盖每一个分支**（这是给 check 的输入，不是答案）：主板/创业板/科创/CDR/北交所
#   + ETF 段（5/1 前缀，走主板 10%）。
# ─────────────────────────────────────────────────────────────────────────────
_LIMIT_CODES = [
    "600519", "600000", "601318", "600030",   # 沪主板
    "000001", "002415", "000858",             # 深主板 / 中小板
    "300750", "300010", "301236", "302132",   # 创业板（含注册制 301/302）
    "688981", "688066", "688111",             # 科创板
    "689009",                                  # ⭐ 科创板 CDR —— 三次分叉里漏的就是它
    "920002", "830799", "430047",             # 北交所（92 / 8 / 4 段）
    "510300", "159915",                       # ETF 段（走主板规则）
]


def _agreement_mismatches(fn_a, fn_b):
    """逐 code × is_st ∈ {0,1,2} 比较两实现，返回不一致清单。

    ⭐ 这是**发现机制**（⛔ 不是枚举答案）: 将来任一侧再漏一段、或新增一个板块代码，
      只要两侧不一致就会出现在返回清单里 ⇒ ⛔ 不需要先猜到是哪一段。
    """
    out = []
    for code in _LIMIT_CODES:
        mkt = _detect_market_from_symbol(code)
        for st in (0, 1, 2):
            a = fn_a(code, st)
            b = fn_b(code, mkt, st) * 100.0
            if abs(a - b) > 1e-9:
                out.append((code, st, a, b))
    return out


def _old_limit_pct(code, is_st=0):
    """⚠ 喂靶样本 —— `limit_up.limit_pct` 在 2026-09-28 修复**之前**的形状。"""
    if is_st:
        return 5.0
    if code.startswith(("30", "68", "689")):
        return 20.0
    if code.startswith(("8", "4", "92")):
        return 30.0
    return 10.0


def _old_constraints(symbol, market, is_st=0):
    """⚠ 喂靶样本 —— `constraints` 在 2026-09-28 修复**之前**的形状（漏 689）。"""
    s = symbol.strip()
    if s.startswith(("300", "301", "302")):
        return 0.20
    if s.startswith("688"):
        return 0.20
    if market == "BJ":
        return 0.30
    if is_st >= 1:
        return 0.05
    return 0.10


class TestDetectMarket:
    def test_shanghai_main(self):
        assert _detect_market_from_symbol("600519") == "SH"

    def test_shenzhen_main(self):
        assert _detect_market_from_symbol("000001") == "SZ"

    def test_chi_next(self):
        assert _detect_market_from_symbol("300750") == "SZ"

    def test_star_market(self):
        assert _detect_market_from_symbol("688981") == "SH"

    def test_beijing(self):
        assert _detect_market_from_symbol("830799") == "BJ"

    def test_shanghai_etf(self):
        """ETF fix: 5xxxxx and 1xxxxx now correctly classified."""
        assert _detect_market_from_symbol("510050") == "SH"

    def test_shenzhen_etf(self):
        assert _detect_market_from_symbol("159915") == "SZ"


class TestBoardLot:
    def test_valid_lot(self):
        valid, qty = check_board_lot(300, board_lot=100)
        assert valid
        assert qty == 300

    def test_invalid_rounds_down(self):
        valid, qty = check_board_lot(250, board_lot=100)
        assert not valid
        assert qty == 200

    def test_below_minimum(self):
        valid, qty = check_board_lot(50, board_lot=100)
        assert not valid
        assert qty == 0


class TestCircuitBreaker:
    def test_cannot_buy_at_limit_up(self):
        allowed, reason = check_circuit_breaker(True, False, "BUY")
        assert not allowed

    def test_cannot_sell_at_limit_down(self):
        allowed, reason = check_circuit_breaker(False, True, "SELL")
        assert not allowed

    def test_can_sell_at_limit_up(self):
        allowed, reason = check_circuit_breaker(True, False, "SELL")
        assert allowed

    def test_normal_trading_allowed(self):
        allowed, reason = check_circuit_breaker(False, False, "BUY")
        assert allowed


class TestPriceLimit:
    def test_main_board_10pct(self):
        result = check_price_limit("600519", 10.0, 10.0, "SH")
        assert result["limit_pct"] == 0.10

    def test_chi_next_20pct(self):
        result = check_price_limit("300750", 10.0, 10.0, "SZ")
        assert result["limit_pct"] == 0.20

    def test_star_market_20pct(self):
        result = check_price_limit("688981", 50.0, 50.0, "SH")
        assert result["limit_pct"] == 0.20

    def test_st_stock_5pct(self):
        result = check_price_limit("600000", 5.0, 5.0, "SH", is_st=1)
        assert result["limit_pct"] == 0.05

    # ─────────────────────────────────────────────────────────────────────
    # ⚠ 2026-09-28 补（`D-ST-2` / 689 漏判）—— 上面四条只枚举到 主板/创业板/科创(688)/主板ST
    #   ⇒ **`689`（科创板 CDR）与「非主板 ST」两类从未被枚举** ⇒ 两个真缺陷都从枚举缝里漏过。
    #   ⭐ 后两条是本组的关键: 它们**不靠枚举**，而是要求两个实现逐 code 逐 is_st 一致
    #     ⇒ 将来任一侧再漏一段（比如新增板块代码），它会红，⛔ 不需要我先猜到那一段。
    # ─────────────────────────────────────────────────────────────────────

    def test_star_cdr_20pct(self):
        """⭐ 689xxx = 科创板 CDR（如 689009 九号公司）⇒ 20% 板。

        【历史缺陷】`constraints._get_price_limit_pct_for_symbol` 原写 `"688"` 单值
        ⇒ 689 落到主板分支 ⇒ 返回 0.10（is_st 时 0.05）。⚠ 该函数此前**没有任何 689 用例**。
        【判据不是规则文档，是它自己的行情】689009 `high/pre_close` 多日恰为 **+20.0%**
        （2020-11-05 61.353/51.128 · 2020-11-20 83.073/69.229 · 2025-02-21 +19.6%）；
        校准组 = 已知 10% 板五只（600519/600036/000001/601318/600030）`max|chg|` 全 ≤10.04
        ⇒ **10% 被排除**。
        """
        result = check_price_limit("689009", 50.0, 50.0, "SH")
        assert result["limit_pct"] == 0.20, "689xxx 是科创板 CDR, 应为 20% 而非主板 10%"

    def test_st_stock_keeps_board_limit_on_non_mainboard(self):
        """⭐ **非主板 ST 不吃 5%**（D-ST-2 的核心）。

        创业板/科创板 ST 仍是 20%、北交所 ST 仍是 30% —— 只有**主板** ST 才是 5%。
        【历史缺陷】`limit_up.limit_pct` 与 `factor_backtester._limit_pct_by_code` 都把
        「ST ⇒ 5.0」放在**板块前缀之前/覆盖它** ⇒ 非主板 ST 被按 5% 算
        （实测面板: 非主板 ST **67 只 / 142,730 行**受影响）。
        """
        assert check_price_limit("300010", 5.0, 5.0, "SZ", is_st=1)["limit_pct"] == 0.20
        assert check_price_limit("688066", 10.0, 10.0, "SH", is_st=1)["limit_pct"] == 0.20
        assert check_price_limit("920002", 15.0, 15.0, "BJ", is_st=1)["limit_pct"] == 0.30

    def test_implementations_agree_everywhere(self):
        """⭐⭐ **发现机制**（⛔ 不是枚举）: 两个 limit 实现必须逐 code 逐 is_st 完全一致。

        仓里有**两份**实现 —— `analysis.limit_up.limit_pct`（回测侧）
        与 `simulation.constraints._get_price_limit_pct_for_symbol`（生产侧）。
        它们**分叉**过三次（2026-08-29 ST 顺序 · 2026-09-28 ST 覆盖板块 · 689 段），
        每次都是「改了 A 没改 B」。本测试把「改一处」变成**当场红**。
        """
        assert _agreement_mismatches(limit_pct, _get_price_limit_pct_for_symbol) == []

    def test_agreement_check_is_not_vacuous(self):
        """⚠ 下界（准则: 「数出来的」闸必须断言下界，否则塌到 1 也全绿）。"""
        assert len(_LIMIT_CODES) * 3 >= 60, "比较组数下限被破坏 ⇒ 上面的 agree 形同虚设"

    def test_agreement_check_fails_on_known_bad(self):
        """⚠ 喂靶（双向）: 两个实现**各自**退回修复前的形状, 这个检查都必须红。

        ⚠ 且断言红的是**少数**（⛔ 不是全红）—— 全红通常意味着喂的是**语法级**破坏，
        那样「红过」什么也证明不了。
        """
        n = len(_LIMIT_CODES) * 3

        # 方向①: limit_pct 退回旧版（ST 无条件 5.0，抢在板块前缀前）
        mm1 = _agreement_mismatches(_old_limit_pct, _get_price_limit_pct_for_symbol)
        assert mm1, "喂了已知坏的 limit_pct, 检查却全绿 ⇒ 这个检查是哑的"
        assert 0 < len(mm1) < n, f"红的条数 {len(mm1)}/{n} 不像语义破坏（疑似语法级）"
        assert any(st >= 1 for _, st, _, _ in mm1), "旧版的核心错误在 ST 分支, 必须命中"

        # 方向②: constraints 退回旧版（`"688"` 单值，漏 689）
        mm2 = _agreement_mismatches(limit_pct, _old_constraints)
        assert mm2, "喂了已知坏的 constraints, 检查却全绿 ⇒ 这个检查是哑的"
        assert 0 < len(mm2) < n, f"红的条数 {len(mm2)}/{n} 不像语义破坏（疑似语法级）"
        assert ("689009", 0) in [(c, s) for c, s, _, _ in mm2], \
            "旧版漏的正是 689 段 ⇒ 这个检查必须能抓到它（否则 2026-09-28 那个缺陷将来还会复发）"

    def test_backtester_gate_actually_uses_st_aware_limit(self):
        """⭐ 闭环（[wired-but-never-seen]）: 回测可买性闸门**真的**吃到了市场感知的幅度。

        ⚠ 上面几条只证明 `limit_up.limit_pct` 算对了 —— ⛔ **不证明**消费它的那一行
        （`factor_backtester._limit_pct_by_code` 的 `np.where`）把 `is_st=1` 传下去了。
        实测: 旧 `np.where(is_st, 5.0, ...)` 与新版在下面 6 行里有 **3 行不同**
        （300010/688066 5.0→20.0 · 920002 5.0→30.0）⇒ 这个修复确实改了输出，⛔ 不是空转。
        """
        import numpy as np
        import pandas as pd
        from src.agent.factor_backtester import _limit_pct_by_code

        df = pd.DataFrame({
            "code": ["600519", "300010", "688066", "689009", "920002", "000001"],
            "is_st": [False, True, True, False, True, True],
        })
        got = [float(x) for x in _limit_pct_by_code(df)]
        assert got == [10.0, 20.0, 20.0, 20.0, 30.0, 5.0], got
        # ⚠ 反向: 旧形状必须**不同**（否则这次修复是空的）
        lut = {c: limit_pct(c, 0) for c in pd.unique(df["code"])}
        old = np.where(df["is_st"], 5.0, df["code"].map(lut).to_numpy())
        assert int((old != np.array(got)).sum()) == 3, \
            "旧形状与新形状应当只在 3 个非主板 ST 行上不同"


class TestValidateOrder:
    def test_valid_buy_order(self):
        result = validate_order(
            order_params={"symbol": "600519", "direction": "BUY",
                          "price": 10.0, "quantity": 100, "market": "SH"},
            position=None,
            stock_info={"pre_close": 10.0, "is_st": 0},
        )
        assert result["valid"]

    def test_st_stock_blocked(self):
        result = validate_order(
            order_params={"symbol": "600000", "direction": "BUY",
                          "price": 10.0, "quantity": 100, "market": "SH"},
            position=None,
            stock_info={"pre_close": 10.0, "is_st": 1},
        )
        assert not result["valid"]

    def test_board_lot_rejected(self):
        result = validate_order(
            order_params={"symbol": "600519", "direction": "BUY",
                          "price": 10.0, "quantity": 50, "market": "SH"},
            position=None,
            stock_info={"pre_close": 10.0, "is_st": 0},
        )
        assert not result["valid"]
