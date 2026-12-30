# -*- coding: utf-8 -*-
"""`_record_trade_memory` 的 order_id 回查守卫：**恒真的那半个合取** + **零行为变化的证明**。

## 缺陷（账本 `A107`）

`src/agent/trading_daemon.py::TradingDaemon._record_trade_memory` 里逐字原来是：

```python
if row and row[1]:
    fill_qty = row[1]
    fill_price = row[0] / row[1]
```

**① ⭐ `row and` 那半个合取【恒真】** —— 聚合查询的 `fetchone()` **总是**返回非空元组
（⭐ 本文件第 1 条**实测**：零行时是 `(None, None)`，而 `bool((None, None))` 是 `True`）
⇒ ⚠ 那半个**从不否决** ⇒ 读者会以为有**两道**守卫，实际只有 `row[1]` 一道。
（本仓 `work-style-vacuous-criterion-census` 同族：**可被空满足的判据**。）

**② ⛔ 而它同时盖住**：`SUM(amount)` 为 `None` 而 `SUM(quantity)` 有值时，
`row[0] / row[1]` 抛 `TypeError` ⇒ 被下面那行 `except` 吞掉 ⇒ **静默退回信号价**
（正是该函数 docstring 第 2 点要消灭的「把『卖在最低点』这类问题记轻了」）。

## ⭐⭐ 本文件的核心：**零行为变化**必须被【证明】，⛔ 不是被【声称】

⚠ 我第一版把 `row[0] is not None` 塞进同一个 `and`，并**声称**零行为变化 —— ⛔ **那是错的**
（由邻会话 `<USER>-f5` 用行号打穿）：`fill_qty` 在进块**之前**已被赋成**信号量**，
而这一块**先赋 `fill_qty` 再做除法** ⇒ ⭐ 「守卫拦下」与「执行完再被 `except` 吞」
**写出的记忆内容不同**（`:2473` 把 `量:{fill_qty}` 写进正文）。

⇒ ⭐ **所以本文件用【差分测试】**：**同一批输入**喂**旧写法**与**新写法**，
断言 `(fill_qty, fill_price)` **逐字相同** —— ⛔ 不靠我论证。

## ⛔ 边界（⛔ 别越界）

下面那行 `except` 自带逐字「回查失败退回信号价, **不阻断**」⇒ **声明有意**
⇒ ⛔ 本文件**不**要求它出声，⛔ 也**不**要求它 `raise`。
"""
from __future__ import annotations

import pathlib
import re
import sqlite3
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

_ROOT = pathlib.Path(__file__).resolve().parent.parent
_DAEMON = _ROOT / "src" / "agent" / "trading_daemon.py"

_QUERY = ("SELECT SUM(amount), SUM(quantity) FROM sim_trades "
          "WHERE order_id=?")


def _old_block(row, price, quantity):
    """⭐ **旧写法**（逐字照抄改动前的两个分支，⛔ 不许「顺手修一下」）。"""
    fill_price, fill_qty = price, quantity
    try:
        if row and row[1]:
            fill_qty = row[1]
            fill_price = row[0] / row[1]
    except Exception:
        pass
    return fill_qty, fill_price


def _new_block(row, price, quantity):
    """✅ **新写法**（逐字照抄现状）。⚠ 它与 `_old_block` 只差那个 `if row[0] is not None:`。"""
    fill_price, fill_qty = price, quantity
    try:
        if row and row[1]:
            fill_qty = row[1]
            if row[0] is not None:
                fill_price = row[0] / row[1]
    except Exception:
        pass
    return fill_qty, fill_price


def _memdb(rows):
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE sim_trades (order_id TEXT, amount REAL, quantity REAL)")
    c.executemany("INSERT INTO sim_trades VALUES (?,?,?)", rows)
    return c


# ─────────────────── ① 机制：`row and` 恒真（判它「可被空满足」的依据） ───────────────────

def test_aggregate_fetchone_is_never_a_falsy_tuple():
    """⭐ **正对照**：证明「`row and` 恒真」这个判断**本身是真的**（⛔ 不是我以为的）。

    ⚠ 没有这一条，下面「它可被空满足」的论证就**建在一个我没验过的前提上**。
    """
    row = _memdb([]).execute(_QUERY, ("nope",)).fetchone()
    assert row is not None, "⛔ 聚合查询零行时返回了 None ⇒ 我的前提错了"
    assert isinstance(row, tuple) and len(row) == 2
    assert bool(row) is True, "⛔ (None, None) 被判成假 ⇒ 我的前提错了"
    assert row == (None, None)


def test_real_query_returns_the_none_sum_shape():
    """✅ 用**真的 SQL**（⛔ 不是手搓元组）造出 `(None, 300.0)` —— 证明这个形状可达。"""
    row = _memdb([("o1", None, 300.0), ("o1", None, 0.0)]).execute(_QUERY, ("o1",)).fetchone()
    assert row == (None, 300.0), f"期望 (None, 300.0)，实测 {row!r}"


# ─────────────────── ② ⭐⭐ 差分：新旧写法必须逐字同结果 ───────────────────

# ⚠⚠ **边界来源必须写明**（2026-09-27，邻会话 `<USER>-f5` 的提醒）：
#   ⭐ **下面这 8 个边界全是【假想的】** —— ⛔ **不是**从数据分布来的。
#   ⇒ ⚠ 差分测试**只**证明「**被喂到的这批输入**上两版相等」⇒ ⛔ 它**挡不住「边界没枚举到」的格子**。
#   ⭐ 而更根本的一条：**若边界是从 `_old_block` 的实现反推的，它测不出「两版都错」的格子。**
#
#   ⇒ ⭐ 独立来源的那一条，我**量过了**（只读 `mode=ro`，2026-09-27）：
#     `sim_trades` 按 `order_id` 分组后 **342 组**，
#       `SUM(quantity) IS NULL` = **0** · `= 0` = **0** · `< 0` = **0**
#       `SUM(amount)   IS NULL` = **0** · `= 0` = **0** · `< 0` = **0**
#     ⇒ ⭐ **真实数据里【一个边界值都没有】**（全为正、非空）——
#       ⚠ 这与账本 `A107` 自己记的「**当前不可达**」一致。
#   ⇒ ⭐ **所以这份测试的定位要写清**：它证明的是
#       「**本改动在【这些形状】上逐字等于旧版**」，⛔ **不是**「它覆盖了真实分布」；
#       ⭐ 它防的是 `A107` 记的那个未来形态（「**换列/换表就会张开**」）。
#   ⚠ 复跑：`SELECT COUNT(*), SUM(SUM(quantity) IS NULL), SUM(SUM(quantity)=0) FROM sim_trades
#      WHERE order_id IS NOT NULL GROUP BY order_id`（⚠ 数值会随库增长而变，⛔ 别把 342 当常量）。
_CASES = [
    (None,              "row 为 None（聚合其实不会给，防御）"),
    ((None, None),      "零行"),
    ((None, 300.0),     "⭐ 被除数 NULL、除数有值（本条要治的那个）"),
    ((1500.0, 70.0),    "健康"),
    ((0.0, 70.0),       "被除数为 0"),
    ((1500.0, 0.0),     "⭐ 除数为 0.0 —— 旧写法的真值判定在这【拦下】"),
    ((1500.0, None),    "除数为 NULL"),
    ((-5.0, 2.0),       "负数被除数"),
    # ⚠ 下面几条是**失败模式**（⛔ 不是数据 —— 真实库里一个都没有，见上方注释）：
    ((float("nan"), 70.0),  "被除数是 NaN（NaN 为真 ⇒ 两版都进）"),
    ((1500.0, float("nan")), "除数是 NaN"),
    ((),                "空元组（`row[1]` 会 IndexError ⇒ 两版都被 except 吞）"),
    ((1500.0,),         "长度 1 的元组（同上）"),
    ((None,),           "长度 1 且为 None"),
]


def test_new_block_is_behavior_identical_to_old_on_every_boundary():
    """⭐⭐ **本文件的核心断言**：逐情形对拍 ⇒ `(fill_qty, fill_price)` **逐字相同**。

    ⚠ 这一条比我口头声称「零行为变化」强一个量级 —— ⭐ 它**可复跑**，且**不依赖我的论证**。
    ⚠ 而它也正是我上一版**缺的那一条**（我上一版只断言「守卫拦下了」，⛔ 没断言拦下之后的值）。
    """
    diffs = []
    for row, why in _CASES:
        for price, qty in ((23.27, 500.0), (0.0, 100.0)):
            o = _old_block(row, price, qty)
            n = _new_block(row, price, qty)
            # ⚠⚠ **必须用 `repr()` 比，⛔ 不能用 `==`** —— 我把边界扩到含 `NaN` 之后
            #   这条测试**假红**了：diff 表里明明是 `(nan, nan)` vs `(nan, nan)`（⭐ 一模一样），
            #   ⛔ 而 `nan != nan` 在 Python 里**恒为真** ⇒ ⭐ **用 `==` 比元组，一遇 NaN 就永远报差异**。
            #   ⭐ 而这条假红**长得和真红一模一样**（同一条 assert、同一张表）——
            #     ⚠ 我差点据此去「修」一个没坏的地方。
            #   ⇒ `repr()` 还顺带更严：它分得清 `0.0` 与 `-0.0`（`==` 认为它们相等）。
            if repr(o) != repr(n):
                diffs.append((row, price, qty, why, o, n))
    assert not diffs, (
        "⛔ 新旧写法结果不同 ⇒ ⛔ 不是零行为变化（下表 = row, price, qty, 说明, 旧, 新）:\n"
        + "\n".join(map(str, diffs)))


def test_new_block_never_raises_and_fixes_the_none_sum_case():
    """⚠ **收紧的反向**：新写法对那条 `(None, 300.0)` 必须
    ① ⛔ 不再走到除法（因此 ⛔ 不再产生那个被吞掉的 `TypeError`）；
    ② ⭐ **但 `fill_qty` 仍照旧被赋值** —— 这正是「零行为变化」与「顺手收紧」的分界。"""
    o_qty, o_price = _old_block((None, 300.0), 23.27, 500.0)
    n_qty, n_price = _new_block((None, 300.0), 23.27, 500.0)
    assert o_qty == n_qty == 300.0, (
        f"⛔ fill_qty 变了 ⇒ 记忆正文的 `量:` 会不一样（旧 {o_qty} vs 新 {n_qty}）")
    assert o_price == n_price == 23.27


def test_old_block_would_raise_without_the_swallowing_except():
    """⛔ **已知坏对照**：旧写法在那条分支上**真的会抛** —— ⭐ 只是被 `except` 吞了。

    ⚠ 若这一条不红，说明 `(None, 300.0)` 根本不触发除法 ⇒ 那本条的整个论证都要重来。
    """
    try:
        _ = (None) / 300.0
        raise AssertionError("⛔ 期望 TypeError")
    except TypeError:
        pass


# ─────────────────── ③ 回归锁：源码里那条守卫必须真的在做判断 ───────────────────

def test_source_has_the_second_guard():
    """静态锁：源码必须含 `if row[0] is not None:`（那个**真·第二道守卫**）。

    ⚠ 本测试**故意是静态的** —— 那函数在 `TradingDaemon` 上、要起守护进程才跑得到；
    **语义**已由上面那组差分测试在纯内存里测掉了。⇒ 这里只锁「它没被改回去」。
    """
    src = _DAEMON.read_text(encoding="utf-8")
    i = src.index("SELECT SUM(amount), SUM(quantity) FROM sim_trades")
    # ⚠ 窗口要【够宽】—— 我加的注释有几十行，第一版用 `src[i:i+2600]` 时
    #   那个真·第二道守卫被推到了窗口【之外】⇒ ⛔ 静态锁假红（⚠ 而**假红**和**真红**
    #   在这里长得一样 ⇒ 差点被我读成「守卫没加上」）。
    #   ⭐ 判据：静态锁的窗口**不能靠估字符数** —— 取到【文件末尾】或到下一个函数。
    seg = src[i:]
    # ⚠⚠ **必须跳过注释行** —— 我第一版用 `re.search(r"if\s+row\b[^\n]*:", seg)`
    #   ⇒ ⛔ 它匹配到了**那段解释性注释里【逐字引用】的旧写法** ⇒ **假红**
    #   （本仓 `work-style-grep-hit-may-be-a-comment`：**命中 ≠ 代码存在**）。
    #   ⇒ 收紧成：**只认以 `if ` 开头的行**（注释行以 `#` 开头）。
    code = [ln.strip() for ln in seg.splitlines() if ln.strip().startswith("if ")]
    assert code, "⛔ 从 SQL 到文件末尾找不到任何 if（⛔ 已排除注释行）"
    assert any("row[0] is not None" in ln for ln in code), (
        "⛔ 第二道守卫（`row[0] is not None`）不见了 ⇒ `SUM(amount)` 为 None 时会静默退回信号价:\n  "
        + "\n  ".join(code[:8]))
