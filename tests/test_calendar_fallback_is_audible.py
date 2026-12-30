# -*- coding: utf-8 -*-
"""交易日历降级为兜底时必须**可查 + 可见**（账本 `#127` 的第 4 个成员）。

## 缺陷：降级是【设计】，但它原来是**静默**的

`TradingCalendar.load()` 的 docstring 逐字：
「Load trading calendar from **local cache → akshare (timeout) → fallback**」
⇒ ⭐ **三级降级是声明的设计** ⇒ ⛔ **不报缺陷**（本仓准则 19：先读工件自己声明的规矩）。

⚠ **但 `_generate_fallback()` 原来【完全是静的】** —— 无 logger、无 print、无标志
（本模块当时**一个 logger 都没有**）⇒ ⭐ **调用方分不出「用的是真日历」还是「周一~周五都算交易日」**。

⭐ 后果不是抽象的：**兜底把【节假日】当交易日** ⇒ `is_trading_day` / `prev_trading_day` /
`add_trading_days` 的**每一个消费者**在节假日上拿到**错的答案**，而**没有任何信号**。
⚠ 本仓自己就在用：`src/web_server.py::data_freshness_stale`（`#79`）拿 `prev_trading_day` 判「上一个交易日」。

## ⛔ 本文件【不改行为】

降级是声明的 ⇒ 只断言两件：**① 标志可查 · ② warning 可见**（并反向断言不误报）。
"""
from __future__ import annotations

import json
import logging
from datetime import date

import pytest

from src.utils import calendar as cal_mod


def _fresh(monkeypatch, tmp_path, *, cache_ok: bool):
    """造一个全新的 TradingCalendar，并把它逼到「兜底」那条路上。"""
    f = tmp_path / "cal.json"
    if cache_ok:
        # 造一份【合法】缓存 —— 只放一个真交易日，其余靠兜底不参与
        f.write_text(json.dumps({"dates": ["2026-09-24"]}), encoding="utf-8")
    monkeypatch.setattr(cal_mod, "CALENDAR_CACHE_FILE", f)
    # ⚠ 断掉第 2 级（akshare）—— ⛔ 不发网络：让 _fetch_akshare 直接失败
    monkeypatch.setattr(cal_mod.TradingCalendar, "_fetch_akshare",
                        lambda self, timeout=None: False)
    c = cal_mod.TradingCalendar()
    return c


# ── ⓪ ⭐ 正对照：先证明探测器看得见这个 logger ─────────────────────────
def test_probe_can_see_this_logger(caplog):
    """⚠ 没有这一条，下面那些断言绿了也说明不了什么（可能是「仪器看不见」）。

    ⭐ 本模块原来**一个 logger 都没有** ⇒ 我新加的是 stdlib `logging.getLogger(__name__)`
    ⇒ ⭐ `caplog` **应当**看得见 —— 但这是**要证的**，⛔ 不是假定的
    （⚠ 本仓有反例：`trading_daemon` 用 structlog，`caplog` 恒空）。
    """
    with caplog.at_level(logging.WARNING, logger=cal_mod.__name__):
        cal_mod._logger.warning("PROBE-CONTROL-牌")
    assert any("PROBE-CONTROL-牌" in r.getMessage() for r in caplog.records), (
        "⛔ 探针看不见这个 logger ⇒ 本文件其余断言全部无效")


# ── ① ⭐ 降级 ⇒ 标志置 True（未修时没有这个属性 ⇒ 会红）───────────────
def test_fallback_sets_the_flag(monkeypatch, tmp_path, caplog):
    c = _fresh(monkeypatch, tmp_path, cache_ok=False)
    with caplog.at_level(logging.WARNING, logger=cal_mod.__name__):
        c.load()
    assert c.is_fallback is True, "⛔ 降级了却没有标志 ⇒ 调用方查不到"
    # ⭐ 兜底的行为本身没变（周一~周五算交易日）
    assert c.is_trading_day(date(2026, 9, 24)) is True   # 周四


# ── ② ⭐ 降级 ⇒ 必须**出声**（未修时无任何输出 ⇒ 会红）─────────────────
def test_fallback_is_audible(monkeypatch, tmp_path, caplog):
    c = _fresh(monkeypatch, tmp_path, cache_ok=False)
    with caplog.at_level(logging.WARNING, logger=cal_mod.__name__):
        c.load()
    msgs = [r.getMessage() for r in caplog.records]
    assert any("兜底" in m and "节假日" in m for m in msgs), (
        "⛔ 降级了却没有出声（或没说清「不含节假日」）⇒ 与「用的真日历」不可区分。实得：%r" % msgs)


# ── ③ ⭐ 反向：缓存读到了 ⇒ ⛔ 不许置标志、⛔ 不许报兜底 ─────────────────
def test_successful_cache_does_not_warn(monkeypatch, tmp_path, caplog):
    c = _fresh(monkeypatch, tmp_path, cache_ok=True)
    with caplog.at_level(logging.WARNING, logger=cal_mod.__name__):
        c.load()
    assert c.is_fallback is False, "⛔ 读到缓存却置了兜底标志 —— 那这个标志就没意义了"
    msgs = [r.getMessage() for r in caplog.records]
    assert not any("兜底" in m for m in msgs), "⛔ 正常路径报了兜底：%r" % msgs


# ── ④ ⭐ 默认值：新建的实例标志必须是 False（⛔ 别让属性不存在）──────────
def test_flag_exists_before_any_load(monkeypatch, tmp_path):
    """⚠ 若只在兜底分支里置位而不在 `__init__` 初始化，那 `c.is_fallback` 会 **AttributeError**
    ⇒ ⭐ 调用方「查一下」这件事本身就变成异常。本仓准则：**默认值要让查询是安全的**。"""
    c = cal_mod.TradingCalendar()
    assert hasattr(c, "is_fallback"), "⛔ 属性不存在 ⇒ 调用方查询会炸"
    assert c.is_fallback is False


# ── ⑤ ⛔ 边界锁：本模块必须**真的**有它用的那个 logger（对照我上一轮的错）──
def test_logger_name_is_defined_in_this_module():
    """⚠⚠ 我上一轮在 `limitup_pool_mairui.py` 里写过 `logger.warning`，**而那个模块没有 `logger`**
    ⇒ ⚠ 会**只在失败路径上**抛 `NameError` ⇒ ⭐ **把静默失败变成崩溃**，而正常运行时完全看不出。

    ⚠ 判据是形状（这个名字在模块里定义/导入过）—— ⛔ 挡不住「换个不存在的名字」。
    """
    import ast
    import pathlib
    src = pathlib.Path(__file__).resolve().parent.parent / "src" / "utils" / "calendar.py"
    tree = ast.parse(src.read_text(encoding="utf-8"))
    defined = set()
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            defined.add(n.name)
        elif isinstance(n, ast.Assign):
            for x in n.targets:
                if isinstance(x, ast.Name):
                    defined.add(x.id)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                defined.add((a.asname or a.name).split(".")[0])
    fn = next(n for n in ast.walk(tree)
              if isinstance(n, ast.FunctionDef) and n.name == "_generate_fallback")
    # ⚠⚠ 我第一版**漏了【函数自己的局部名】**（参数 + 函数内赋值）⇒ 实测红：
    #   它把 `start` / `today` / `years_back` 这些**局部量**报成「模块里没有的名字」。
    #   ⭐ 而那是**我的仪器口径太浅**，⛔ 不是代码有问题（准则：先问测试错还是生产错）。
    local = set()
    a = fn.args
    for grp in (a.args, a.posonlyargs, a.kwonlyargs):
        for x in grp:
            local.add(x.arg)
    if a.vararg:
        local.add(a.vararg.arg)
    if a.kwarg:
        local.add(a.kwarg.arg)
    for n in ast.walk(fn):
        if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store,)):
            local.add(n.id)
        elif isinstance(n, (ast.comprehension,)):
            for x in ast.walk(n.target):
                if isinstance(x, ast.Name):
                    local.add(x.id)
    used = {x.id for x in ast.walk(fn) if isinstance(x, ast.Name)}
    builtins_ok = {"self", "int", "date", "timedelta", "True", "False", "None"}
    unknown = sorted(n for n in used
                     if n not in defined and n not in local and n not in builtins_ok)
    assert not unknown, "⛔ `_generate_fallback` 用了本模块没有的名字 %r ⇒ 会 NameError" % unknown
