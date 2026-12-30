# -*- coding: utf-8 -*-
"""`is_fallback` 的**消费者侧** —— 它必须有【真的被消费到输出里】的路径。

## 缺陷（⚠ 这是我自己当天造的，同日被审计分片从两个方向同时指出）

2026-09-26 我给 `TradingCalendar` 加了 `is_fallback` 标志 + 一条 warning，**并在 docstring 里
点名了它的消费者就是本函数**（`src/utils/calendar.py` 逐字：
「⚠ 具体到本仓自己的用法：`src/web_server.py::data_freshness_stale`（`#79`）就是拿
`prev_trading_day` 判『上一个交易日』的」）。

⛔ **而我【没有接】** —— 实测量过：`is_fallback` 当时**零生产消费者**，
⭐ 唯一的「读者」是它**自己的测试**（`tests/test_calendar_fallback_is_audible.py`）。

⇒ ⭐ 这正是本仓准则 09（**接线 ≠ 生效**）与「**零消费者 = 死代码**」的形态 ——
⚠ 而我在**同一天的 HANDOFF §1 第 27 条里引用过这条规矩**，⛔ **同时自己犯了它**。
（两个独立审计分片各指出一次：`audit-process.md` 命中 ⑤「零消费者的接线」·
`audit-cascade.md` 命中 ①「`#127④` 点名的那个消费者（`#79`）读不到它的标志」。）

## ⚠⚠ 而修法有一版是【更坏的】—— 记下来

我第一版把「兜底」并入「日历取不到」⇒ **直接退回天数口径**。⛔ **那会在每次降级时
拿【已知会误报的旧口径】换掉【大部分时候是对的】日历**：

| 情形 | 兜底日历 | 天数口径（`days_old > 2`） |
|---|---|---|
| **普通周一**（无节假日） | ✅ **对**（兜底与真日历在近几天一致）| ⛔ **必然误报** —— `days_old = 3 > 2`，⭐ 那正是 `#79` 修掉的 −20 |
| **长假后的周一** | ⛔ 错（把节假日当交易日 ⇒ 「上一交易日」算错）| ⚠ 也报（但理由不同） |

⇒ ⭐ **兜底日历只在【节假日附近】错**，⛔ 不是整体失能 ⇒ **正解是【标注】，⛔ 不是【替换】**。

## 所以本文件钉住三件

① ⭐ **那条真会误报的具体日子**（⚠ 自证：把已知会坏的样本喂一遍）；
② ✅ **降级必须出现在【返回的原因串】里**（那是人读的那一项）—— 且**双向**：日历正常时⛔不许出现；
③ ✅ **判据仍是日历口径**（⛔ 不许被静默换成天数口径）。
"""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from src.utils.calendar import TradingCalendar, get_calendar
from src.web_server import data_freshness_stale

# ⭐ 2026-09-28 是【中秋节假期后的第一个周一】：09-25(周五) 是假期，09-26/27 是周末
#   ⇒ ⭐ 真实「上一个交易日」= **09-24**，而兜底日历会说是 **09-25**（它把周五当交易日）。
_AFTER_HOLIDAY_MONDAY = date(2026, 9, 28)
_DAY_BEFORE_THE_MONDAY = date(2026, 9, 27)
_REAL_LAST_TRADING_DAY = date(2026, 9, 24)      # ⭐ 本仓日历实测：09-24 是交易日
_FALLBACK_WOULD_SAY = date(2026, 9, 25)         # ⚠ 兜底日历会把周五当交易日


@pytest.fixture(scope="module")
def real():
    c = get_calendar()
    if getattr(c, "is_fallback", False):
        pytest.skip("⚠ 本机的真日历自己就是兜底 ⇒ 本文件的前提不成立（⛔ 不伪绿）")
    return c


@pytest.fixture(scope="module")
def fallback():
    """⭐ 造一个**真的兜底**日历（只按周一~周五，不含节假日）。"""
    c = TradingCalendar()
    c._generate_fallback()
    assert c.is_fallback is True, "⚠ 夹具没造出兜底日历 ⇒ 下面全部无效"
    return c


# ── ① ⭐⭐ 自证：那条【具体会误报】的日子 —— 两个日历在同一天给出不同的「上一交易日」──
def test_the_degraded_calendar_really_disagrees_on_the_holiday_monday(real, fallback):
    """⭐⭐ **这条是本文件的靶**：把「已知会坏」的输入喂一遍，量出**分歧真的存在**。

    ⚠ 没有这一条，下面那些断言绿了也说明不了什么 —— 可能是我在防一个不存在的问题。
    """
    assert real.prev_trading_day(_DAY_BEFORE_THE_MONDAY) == _REAL_LAST_TRADING_DAY, (
        "⚠ 真日历的答案变了（09-24 不再是上一交易日？）⇒ 复核本测试与被钉住的日期")
    assert fallback.prev_trading_day(_DAY_BEFORE_THE_MONDAY) == _FALLBACK_WOULD_SAY, (
        "⚠ 兜底日历没按预期把 09-25(周五) 当交易日 ⇒ 夹具或日历语义变了")
    assert (real.prev_trading_day(_DAY_BEFORE_THE_MONDAY)
            != fallback.prev_trading_day(_DAY_BEFORE_THE_MONDAY)), (
        "⛔ 两个日历在这天**没有分歧** ⇒ 本文件要防的东西不存在了，请复核它还有没有意义")


# ── ② ⭐ 那条分歧会造成什么：兜底日历下，**当前的数据被判成陈旧（假警报）**──
def test_the_disagreement_produces_a_false_stale_under_the_degraded_calendar(real, fallback):
    """⚠ ⭐ 这是**危害的量化**：数据其实是最新的（= 09-24，真的上一交易日），
    而兜底日历会判它**陈旧** —— ⭐ 正是 `#79` 修掉的那个 −20，从未修的这条路又回来了。

    ⛔ 本测试**不断言这条假警报被消除**（⚠ 我们**没有**改判决 —— 见 ③ 的理由）；
    ✅ 它断言的是：**同一个输入，两个日历给出不同的判决** ⇒ 所以「用了哪个日历」必须可见。
    """
    ok, why_ok = data_freshness_stale(_REAL_LAST_TRADING_DAY, _AFTER_HOLIDAY_MONDAY, real)
    fb, why_fb = data_freshness_stale(_REAL_LAST_TRADING_DAY, _AFTER_HOLIDAY_MONDAY, fallback)
    assert not ok, "⚠ 真日历下 09-24 应算最新：%r" % why_ok
    assert fb, "⚠ 兜底日历下应当出现那条假警报（否则这里没什么可防的）：%r" % why_fb


# ── ③ ✅ 判据仍是【日历口径】，⛔ 不许被静默换成天数口径 ──────────────────
def test_the_verdict_still_comes_from_the_calendar_not_the_day_count(fallback):
    """⭐⭐ 这条把**我第一版的错误修法**钉住。

    ⚠ 我一度让「兜底 ⇒ 退回天数口径」。⛔ 那更坏：**普通周一**在兜底日历下是**对的**
    （兜底与真日历在近几天一致），而天数口径在普通周一**必然误报** `days_old = 3 > 2`
    ⇒ ⛔ 那一改 = 每次降级时都拿**已知会误报的旧口径**换掉**大部分时候是对的**日历。

    ⭐ 判据：**兜底日历下，普通周一（数据最新）⛔ 不许被判陈旧。**
    """
    monday = date(2026, 10, 12)                     # ⚠ 普通周一（非节假日）
    friday_before = date(2026, 10, 9)
    assert fallback.is_trading_day(friday_before), "⚠ 夹具前提：周五是工作日"
    stale, why = data_freshness_stale(friday_before, monday, fallback)
    assert not stale, (
        "⛔ 普通周一被判陈旧 ⇒ 判据被换成了天数口径（那正是我第一版的错，也是 `#79` 的原缺陷）：%r" % why)
    assert (monday - friday_before).days == 3, "⚠ 前提：这天 `days_old == 3 > 2`（旧口径必然误报）"


# ── ④ ✅⭐ 降级必须出现在【原因串】里；⚠ 且双向：正常时⛔ 不许出现 ──────────
def test_degradation_is_visible_in_the_reason_and_absent_when_healthy(real, fallback):
    """⭐ 这是 `is_fallback` **真的被消费到输出里**的那条路径（准则 09 的判据）。

    ⚠ **双向**：只断言「降级时出现」是单向的 —— 一个「永远带上这句」的实现也能通过，
    而那会让正常路径也看起来像降级（⛔ 把噪声当信号）。
    """
    _, why_fb = data_freshness_stale(_REAL_LAST_TRADING_DAY, _AFTER_HOLIDAY_MONDAY, fallback)
    assert "降级" in why_fb and "兜底" in why_fb, (
        "⛔ 用了兜底日历，而原因串里看不出 —— `is_fallback` 又成了零消费者的接线：%r" % why_fb)

    _, why_ok = data_freshness_stale(_REAL_LAST_TRADING_DAY, _AFTER_HOLIDAY_MONDAY, real)
    assert "降级" not in why_ok and "兜底" not in why_ok, (
        "⛔ 日历正常却报了降级 ⇒ 这个信号失效了（正常与降级又不可区分）：%r" % why_ok)


# ── ⑤ ⚠ 回归：`except` 那一支【不变】（真取不到 ⇒ 仍退回天数口径，⛔ 不是静默）──
def test_the_exception_path_still_falls_back_and_says_why():
    """⚠ `docstring` 的「失败方向（故意的）」：日历取不到时退回天数口径，⛔ 不是「不报」。
    ⭐ 本条只补一句：**原因串要说出【为什么】**（原来那支只写「N 天未更新」，看不出是降级）。"""
    class _Broken:
        def prev_trading_day(self, d):
            raise RuntimeError("日历坏了")

    today = date(2026, 9, 26)
    assert data_freshness_stale(today - timedelta(days=5), today, _Broken())[0] is True, (
        "⛔ 日历坏掉时守卫静默失能了（应退回天数口径）")
    assert data_freshness_stale(today - timedelta(days=1), today, _Broken())[0] is False, (
        "⛔ 退回口径太宽")
    why = data_freshness_stale(today - timedelta(days=5), today, _Broken())[1]
    assert "日历不可用" in why, "⚠ 退回旧口径时没说出原因 ⇒ 与「正常判陈旧」不可区分：%r" % why


# ── ⑥ ⚠ 形状锁：消费者必须在【生产文件】里，⛔ 不是在测试里 ─────────────
def test_the_flag_is_read_by_production_code_not_only_by_tests():
    """⚠ 形状法（源码里有这个读取）—— ⛔ 挡不住「换个写法再犯」，但能挡住**把接线删掉**。

    ⭐ 判据：本仓当时**零生产消费者**（`is_fallback` 只出现在 `calendar.py` 的定义/置位
    和它自己的测试里）⇒ 本条把「`web_server.py` 也读它」这件事钉住。
    """
    import pathlib
    src = (pathlib.Path(__file__).resolve().parent.parent
           / "src" / "web_server.py").read_text(encoding="utf-8")
    assert "is_fallback" in src, (
        "⛔ `src/web_server.py` 不再读 `is_fallback` ⇒ 它又变成只被测试读的零消费者接线")
