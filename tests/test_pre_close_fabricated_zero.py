# -*- coding: utf-8 -*-
"""`resolve_pre_close` 的回归锁（账本 `N6`）—— **绝不用 0 代替缺失值**。

## 缺陷

`DailyPipeline.fetch_market_data._store_one` 的写行里逐字：

    pre_close=float(r.get("pre_close", 0) or 0),

`or 0` 把三种情况**全塌成 0**：① 键缺失 ② 值是 `None` ③ 值真的是 0
⇒ ⭐ **「缺失」被写成了伪造值 0**。

## 为什么这条真的成立（一手实测，只读）

    stock_daily 11,608,890 行
      pre_close <= 0 :  760        close <= 0 :  0
    ⇒ close<=0 早已被 `if close <= 0: return False` 挡掉 ⇒ **这一列的 0 不是行情**。

⚠ 而代码里**原来那句注释**（`#104` 留下的）逐字写着
「只改 turnover（上面 open/high/low/… **源头总是给值**, 不扩大面）」
⇒ ⭐ **那个前提对 `pre_close` 已被上面那 760 行推翻**。

## ⛔ 本文件同时锁住【不许扩大面】

处方的原文是「及同块 open/high/low/amount/**volume**」都改成「<=0 即缺失」。
⚠ **对 volume/amount 那是错的**：实测 `volume<=0` 的 1017 行全部是
`open == high == low == close` 且 `volume == amount == 0.0` —— **停牌的指纹**，
每个交易日约 12–14 只 ⇒ 0 是**事实**，⛔ 不是缺失。
⭐ 且本模块**自己已裁过**：`resolve_turnover` docstring 第 5 条逐字
「`volume == 0`（停牌）⇒ **原样保留源值**（含 0.0 —— 真 0 换手是对的……）」。

⇒ 判据取**语义**（这一列的 0 可能是什么），⛔ 不取字面值形状（「是不是 <= 0」）。
    代价：判据不能一把尺子量所有列 —— ⚠ 但这正是
    `work-style-guard-wrong-missing-value` 那条教训要的。
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from src.data.pipeline import resolve_pre_close, resolve_turnover

_SRC = Path(__file__).resolve().parent.parent / "src" / "data" / "pipeline.py"


# ── ① ⭐ 已知坏样本：0 必须变成 None（未修时这条会红）──────────────────
def test_fabricated_zero_becomes_none():
    """⭐ 喂【已知坏值】0 ⇒ 必须 `None`。

    ⚠ 这一条就是「未修会不会也红」的判据：老代码等价于 `float(x or 0)`
    ⇒ 传 0 得到 **0** ⇒ 本断言必红。见 ③ 的反向对照。
    """
    assert resolve_pre_close(0) is None, "⛔ 0 被当成了合法收盘价（N6 未修）"
    assert resolve_pre_close(0.0) is None
    assert resolve_pre_close(-1.5) is None, "负价也不是合法值"
    assert resolve_pre_close("0") is None, "字符串 '0' 同样要挡"


# ── ② ⭐ 双向：真值必须原样透传（⛔ 别把闸收太紧）─────────────────────
def test_real_value_passes_through():
    assert resolve_pre_close(10.5) == 10.5
    assert resolve_pre_close("10.5") == 10.5, "源给字符串要能转"
    assert resolve_pre_close(1e-9) == 1e-9, "极小正值也是正值"


# ── ③ ⭐ 这一条证明 ① 不是恒真 ────────────────────────────────────────
def test_old_inline_expression_would_have_returned_zero():
    """⭐ 把**老表达式**原样跑一遍 ⇒ 它给出 0 ⇒ 证明 ① 确实在量一个改变。

    ⚠ 本仓教训「断言必须双向夹逼」+「拿已知坏样本喂一遍证明它会红」：
    没有这一条，① 的绿也可能是「断言恒真」。
    """
    def _old(raw):                      # 逐字复制被删掉的表达式
        return float(raw or 0)

    assert _old(0.0) == 0.0, "老表达式对 0 给 0 —— 这正是缺陷本体"
    assert _old(None) == 0.0, "老表达式把 None 也塌成 0"
    assert resolve_pre_close(0.0) != _old(0.0), (
        "⛔ 新旧对 0 的行为相同 ⇒ 这条修复没有改变任何东西")


# ── ④ 缺键/None/取不到数值 ⇒ None，且⛔ 不抛 ───────────────────────────
@pytest.mark.parametrize("raw", [None, "", "abc", "nan", float("nan")])
def test_unusable_input_is_none_and_does_not_raise(raw):
    assert resolve_pre_close(raw) is None


# ── ⑤ ⛔⛔ 反向锁：不许顺手把 volume/amount 也改成 None ────────────────
def test_suspended_volume_zero_is_still_kept_as_zero():
    """⭐ 本模块**自己裁过**：停牌的 `volume=0` ⇒ 保留 0.0（真 0 换手是对的）。

    ⚠ 这条是**防「顺手扩大面」的闸**：如果哪天有人把 `resolve_turnover` 的
    第 5 条删掉、改成一律 None，这里会红 —— 而那个改动会**抹掉「今天没成交」
    与「不知道有没有成交」的区别**（前者是事实，后者是未知）。
    """
    assert resolve_turnover(0, 0.0, None) == 0.0, (
        "⛔ 停牌被写成了 NULL —— 事实被降级成未知")


# ── ⑥ ⭐ 静态锁：这个 helper 真的被【写行】用了（⛔ 零消费者=死代码）──
def test_helper_is_actually_wired_into_the_write_path():
    """⭐ 「抽了函数但没接进去」= 白改 —— 静态核调用点。

    ⚠ 本仓教训「接了线但从未被看见」/「守卫需自证 · 零消费者=死代码」：
    单测全绿也不代表生产路径改到了。⇒ 这里直接读源码，断言：
      ① 写行里出现 `pre_close=_pc`
      ② 那一行**不再**出现老表达式 `pre_close=float(`
    """
    src = _SRC.read_text(encoding="utf-8")
    assert "pre_close=_pc" in src, "⛔ 写行没有用 resolve_pre_close 的结果"
    assert not re.search(r"pre_close\s*=\s*float\(", src), (
        "⛔ 写行里还留着老的 `pre_close=float(...)` 表达式")
    assert "_pc = resolve_pre_close(r.get(\"pre_close\"))" in src, (
        "⛔ 调用点的取数方式变了 —— 复核一下是不是又塌回 `or 0` 了")


def test_fallback_write_path_is_also_locked():
    """⭐ **第二路** `stock_daily` 写者（`src/data/market/stocks.py`）也必须锁住。

    ⚠ 为什么必须一起改（本仓准则：**半个修复比没有修复更误导**）：
    `stocks.py` 是 **fallback** 写路径。若它仍写 0，那么主路径修好之后，
    **只要 fallback 触发一次**，0 就又被写回去 ⇒ 主路径的修复被静默抹掉，
    而「主路径已修」这个结论看起来仍然成立。

    ⭐ 它原来的写法是 `pre_close=_safe_float(row.get("pre_close"))`，
    而 `safe_float` 对 `None`/`"--"` 给 None、**对 `0.0` 原样给 0.0**
    ⇒ 同一缺陷的第二个介质。
    """
    src = (_SRC.parents[2] / "src" / "data" / "market" / "stocks.py").read_text(encoding="utf-8")
    assert "resolve_pre_close(row.get(\"pre_close\"))" in src, (
        "⛔ fallback 写路径没有接 resolve_pre_close")
    assert not re.search(r"pre_close\s*=\s*_safe_float\(", src), (
        "⛔ fallback 写路径还留着老的 `pre_close = _safe_float(...)` —— "
        "它会把 0.0 原样透传")
    assert not re.search(r"pre_close=_safe_float\(", src), (
        "⛔ fallback 的 INSERT 分支还留着老的 `pre_close=_safe_float(...)`")
