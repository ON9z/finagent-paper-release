# -*- coding: utf-8 -*-
"""`data_freshness_stale` 的判据（账本 `#79`）。

## 缺陷

`/api/health` 里原来只看「`days_old > 2`」⇒ **周一必然误报 −20**：
周一早上 `MAX(date)` 是上周五 ⇒ `days_old = 3 > 2` ⇒ 固定扣分（长假同理）。
⭐ 实测（只读跑 `_load_cache()`，模拟未来 8 个周一）：**8/8 全部触发**。

## ⚠⚠ 修的时候有个「照字面写就造出【永不触发】」的坑

`prev_trading_day(d)` 的语义是「**on or before** d」⇒ ⭐ **在周一它返回周一自己**
⇒ 与 `today` 比永远不陈旧 ⇒ ⛔ **把「每周一误报」换成「永远不报」——还更坏**。
⇒ ✅ 必须传 `today - 1 天`。

⚠ 本文件专门把**那个坑**也钉住（见 ②）：⛔ 不许出现 `prev_trading_day(today)` 这种写法。

## ⚠ 为什么判据必须**双向**

只断言「周一不再扣分」是**单向**的 —— ⭐ 一个「永远返回 False」的实现也能通过。
⇒ ④ 专门断言**真停更仍然扣分**（本仓教训：单向断言对「放松」方向失明）。
"""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from src.web_server import data_freshness_stale
from src.utils.calendar import get_calendar


@pytest.fixture(scope="module")
def cal():
    return get_calendar()


def _mondays(n=8) -> list[date]:
    out, d = [], date.today()
    while len(out) < n:
        d += timedelta(days=1)
        if d.weekday() == 0:
            out.append(d)
    return out


def _first_trading_monday(cal, n=8) -> date:
    """⭐ 取【第一个**是交易日的**周一】—— ⚠ 周一**可能是假期**。

    ## ⚠⚠ 为什么要有这个函数（2026-09-29 实测的一次假红）
    `_mondays(1)[0]` 是「今天之后的**下一个**周一」，而它**不一定是交易日**：
    ⭐ 实测 `2026-10-05`（周一）落在**国庆假期**内 ⇒ `cal.is_trading_day(...)` = **False**，
    而 `prev_trading_day(2026-10-05)` 正确地返回 **2026-09-30**（假期前最后一个交易日）。
    ⇒ ⚠ 于是 `test_naive_prev_trading_day_forms_are_both_wrong` 的
      `assert naive_expect == m` **在 [2026-09-29, 2026-10-05] 这段日子里必然红** ——
    ⭐ **而那不是 `#79` 的回归**（`#79` 早已 ✅）⇒ 是一次**日期相关**的**假红**。

    ⚠⚠ 而**假红比不红更坏**：本仓 `A109` 逐字「本仓【没有】一道『提交前必须全套绿』的强制」
    ⇒ 一条**会周期性变红**的锁，会训练人**忽略它** ⇒ ⭐ 它保护的那条真缺陷下次红时也没人看 ✓

    ## ⚠ 入口条件自证（准则 10：「没跑」不等于「通过」）
    ⚠ 若未来 N 个周一**全是假期** ⇒ **抛错**，⛔ 不静默返回一个非交易日
    （⛔ 否则断言会以一条**难懂的**失败呈现，而读的人不知道该怀疑哪个前提）。
    """
    for m in _mondays(n):
        if cal.is_trading_day(m):
            return m
    raise AssertionError(
        "⚠ 未来 %d 个周一【全是假期】⇒ 本测试的前提不成立 ⇒ ⛔ 这不是「通过」" % n)


# ── ① ⭐ 周一（及长假后）不再误报 ──────────────────────────────────────
@pytest.mark.parametrize("n", [8])
def test_mondays_are_not_flagged_when_data_is_current(cal, n):
    """⭐ 未修时会红：8 个周一在旧口径下 **8/8** 都扣 20。"""
    bad = []
    for m in _mondays(n):
        latest = cal.prev_trading_day(m - timedelta(days=1))    # 上周最后一个交易日
        stale, why = data_freshness_stale(latest, m, cal)
        if stale:
            bad.append((m, latest, why))
    assert not bad, "⛔ 周一仍被误判为陈旧（#79 未修）：%r" % bad[:3]


# ── ② ⭐⭐ 钉住那个坑：naive 写法在【两种形状】上怎么失败 ───────────────
def test_naive_prev_trading_day_forms_are_both_wrong(cal):
    """⭐⭐ 这条把「照字面改」的**两种**失败方式都量出来 —— 它们**不一样**。

    ⚠⚠ **我第一版这条断言写错了，记下来**：我照取证分身的措辞写成
    「naive 写法下**永远不陈旧**」⇒ ⭐ **实测红**。
    原因是**我把分身的形状安到了另一个形状上**：

    | 形状 | 周一的表现 |
    |---|---|
    | 保持 `days_old > 2`，只把日期换成 `expect` | ⭐ `days_old` **恒 0** ⇒ **永不触发**（分身那条 ✓）|
    | 改成 `latest < expect` | ⭐ **仍然触发** ⇒ **等于没修**（我实测的）|

    ⇒ ⚠ 教训：**转述一条「naive 写法会坏」的结论时，必须连【是哪个形状】一起转** ——
    否则下一个人会拿另一个形状去验，然后得出相反的结论（就像我这样）。
    """
    m = _first_trading_monday(cal)
    # ⚠ 入口条件自证（准则 10）：⭐ 取到的这个周一**必须真是交易日** ——
    #   ⛔ 否则本测试会以一条难懂的失败呈现，而读的人不知道该怀疑哪个前提
    #   （⚠ 2026-09-29 实测过一次：下一个周一是 2026-10-05，在国庆假期内 ⇒ 假红）
    assert cal.is_trading_day(m), (
        "⚠ 取到的周一 %s 不是交易日 ⇒ 本测试的前提不成立 ⇒ ⛔ 别把这条红当成 #79 的回归" % m)
    latest = cal.prev_trading_day(m - timedelta(days=1))     # 周一的前一个交易日
    naive_expect = cal.prev_trading_day(m)                   # ⛔ 错误写法：on-or-before

    # ① 语义：naive 写法在周一拿到的是【周一自己】
    assert naive_expect == m, (
        "⚠ 日历语义变了（prev_trading_day 不再返回 d 自己）⇒ 复核本测试与函数 docstring")

    # ② 形状 A（保持 days_old > 2 的壳）⇒ 恒 0 ⇒ 永不触发
    assert (m - naive_expect).days == 0, "⭐ 形状 A：days_old 恒 0 ⇒ 永不触发"
    assert not ((m - naive_expect).days > 2)

    # ③ 形状 B（改成 latest < expect）⇒ 周一仍然触发 ⇒ 等于没修
    assert latest < naive_expect, (
        "⭐ 形状 B：naive 写法下周一**仍然**被判陈旧 ⇒ 等于没修（不是「永不触发」）")

    # ④ ✅ 正确锚点 + 形状 B ⇒ 修好
    correct_expect = cal.prev_trading_day(m - timedelta(days=1))
    assert correct_expect == latest
    assert not (latest < correct_expect)

    # ⑤ ⭐⭐ **第 4 格**（取证分身补的）：正确锚点 + 形状 A ⇒ ⛔ **就是原缺陷**
    #    ⚠ 这一格最危险，因为它的表现**不是「永不触发」，而是「没修、且没有任何新症状」**。
    #    ⚠ 而且它**在生产里真的有路径**：`data_freshness_stale` 的 `except` 兜底
    #      返回的就是 `(days_old > 2, …)` ⇒ 日历取不到时走的就是这一格。
    #    ⭐ 不钉住它的话，下一个人读到「形状 A ⇒ 永不触发」，
    #      会拿【正确锚点】去配形状 A，以为得到安全的 no-op —— 拿回来的是原 bug。
    assert (m - correct_expect).days > 2, (
        "⛔ 第 4 格变了：正确锚点下 `days_old` 竟然不 > 2 ⇒ 复核本测试与函数 docstring")


# ── ③ ⭐ 反向：真陈旧必须扣分（⛔ 别把误报换成漏报）────────────────────
def test_genuinely_stale_data_is_flagged(cal):
    """⚠⚠ 2026-10-05 订正 —— 这一格原来只夹【一个方向】，且拿一个**日历耦合的量**当**绝对量**。

    ⭐ 实测（本仓日历 `is_fallback=False`）：2026-10-01..10-07 全休市 ⇒
      `prev_trading_day(10-04) = 09-30`，而 `today - 5 天` ∈ {09-30, 10-01, 10-02, 10-03}
      ⇒ 全都 `>= 上一交易日` ⇒ **它本来就不该判陈旧** ⇒ 这一格在长假窗口里恒红
      （实测 10-01..10-08 红，**10-09 自愈**）。
    ⛔ 生产谓词没错（「最新 == 上一交易日」本来就该算新鲜）⇒ 是**测试过时**，
      与 `c898c23f` 同一类（拿与日历无关的假设去量一个与日历有关的量）。
    ⇒ ⭐ 改法（保意图 + 去掉日历耦合）：用**相对上一交易日**派生；⭐ 并补一格
      【等于上一交易日 ⇒ 不陈旧】，把**放松方向**也夹住 ——
      单向断言对放松方向失明（准则 05），而这一格当初红掉的正是放松方向。
    """
    today = date.today()
    expect = cal.prev_trading_day(today - timedelta(days=1))
    prev2 = cal.prev_trading_day(expect - timedelta(days=1))    # 再往前一个交易日
    for latest, label, want in [
        (prev2, "只差一个交易日", True),
        (expect - timedelta(days=5), "比上一交易日还早 5 天", True),
        (today - timedelta(days=30), "差一个月", True),
        (expect, "就是上一交易日（新鲜侧，反向格）", False),
    ]:
        stale, why = data_freshness_stale(latest, today, cal)
        assert bool(stale) == want, (
            "⛔ 陈旧判定反了（%s）：latest=%s 期望陈旧=%s 实得=%s ⇒ %r"
            % (label, latest, want, stale, why))


# ── ④ ⭐ 正常（最新 == 上一交易日）⇒ 不扣 ─────────────────────────────
def test_current_data_is_not_flagged(cal):
    today = date.today()
    latest = cal.prev_trading_day(today - timedelta(days=1))
    stale, why = data_freshness_stale(latest, today, cal)
    assert not stale, "⛔ 正常数据被误判：%r" % why


# ── ⑤ ⚠ 日历坏掉时必须**退回旧口径**，⛔ 不是「不报」────────────────────
def test_calendar_failure_falls_back_to_the_day_count_not_to_silence():
    """⭐ 失败方向是**故意**选的：⛔ 退回「不报」会让守卫静默失能。

    ⚠ 用一件没有 `prev_trading_day` 的对象冒充日历 ⇒ 走 `except` 分支。
    """
    class _Broken:
        def prev_trading_day(self, d):
            raise RuntimeError("日历坏了")

    today = date(2026, 9, 26)
    # 差 5 天 ⇒ 旧口径也认为陈旧 ⇒ 必须报
    stale, why = data_freshness_stale(today - timedelta(days=5), today, _Broken())
    assert stale, "⛔ 日历坏掉时守卫**静默失能**了（应退回天数口径）：%r" % why
    # 差 3 天⇒ 旧口径仍报（⚠ 这正是它在周一误报的那条口径，失败时才用它）
    stale3, _ = data_freshness_stale(today - timedelta(days=3), today, _Broken())
    assert stale3, "⛔ 退回口径没生效"
    # 差 1 天 ⇒ 旧口径不报
    stale1, _ = data_freshness_stale(today - timedelta(days=1), today, _Broken())
    assert not stale1, "⛔ 退回口径太宽"
