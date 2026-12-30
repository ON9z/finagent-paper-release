# -*- coding: utf-8 -*-
r"""`_data()` 尾部宇宙过滤去掉冗余 `.copy()` 的回归锁（准则 10：守卫要能自证会红）。

## 守什么
`src/agent/factor_backtester.py` 的 `FactorBacktester._data()` 末尾原来是
    `df = df[df["date"] < df["delist"]].copy()`
2026-10-10 实测：此刻 df 已 58 列 / 实测 5,386MB，而 `df[mask]` **本身就是一份独立帧**
(pandas 3.0 CoW)，那句 `.copy()` 把整个 5.4GB 帧**再复制一份** ⇒ 单进程实测：
带 `.copy()` 的版本**被杀**(整条 `_data()` 峰值 ~12.2GB)，去掉后存活(峰值 rss 5,911MB)。

## 本文件判什么(三条，前两条互为反面 —— 准则 05 双向夹逼)
  ① **等值**：`df[m]` 与 `df[m].copy()` 逐格相等 ⇒ 去掉 `.copy()` ⛔ 不可能改变结果。
  ② **独立**：改 `df[m]` 的结果，**源 df 不得跟着变** —— 这正是那句 `.copy()` 本想买到的东西；
     若某天 pandas 改成返回视图，本条会红(那才是真需要 `.copy()` 的时候)。
  ③ **正对照**：本文件查"独立"的手法(改结果→看源)必须**能识别出共享** —— 拿一个别名样本喂它，
     它必须报"共享"。⛔ 否则 ② 是恒真的空断言。

⚠ 另加一条**位置锁**(inspect 取 `_data` 源码)：那行过滤语句里⛔ 不得再出现 `.copy()`。
   ⚠ 它只锁"这行没被改回去"，**不是**内存/语义的证明 —— 证明在 ①②③ 与实测 JSON 里。
"""
from __future__ import annotations

import inspect
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, r"C:/Users/<USER>\finagent")

from src.agent.factor_backtester import FactorBacktester  # noqa: E402


def _frame(n: int = 12) -> pd.DataFrame:
    """构造一份与 `_data()` 尾部同形的帧：算数列 + 一列 date + 一列 delist(同形可比较列)。"""
    rng = np.random.default_rng(0)
    return pd.DataFrame({
        "code": [f"{i % 3:06d}" for i in range(n)],
        "date": pd.date_range("2024-01-01", periods=n).strftime("%Y-%m-%d"),
        "close": rng.normal(size=n),
        "total_mv": rng.normal(size=n),
        "delist": ["9999-12-31"] * (n - 2) + ["2024-01-05", "2024-01-06"],
    })


def _mask_of(df: pd.DataFrame) -> np.ndarray:
    return (df["date"] < df["delist"]).to_numpy()


def test_mask_result_equals_copy_result():
    """① `df[m]` 与 `df[m].copy()` 逐格相等 ⇒ 删掉 `.copy()` 结果不变。

    ⚠ 这条对【删 vs 不删】是**同值**的 —— 它证明的是「删了不会改结果」，
       ⛔ 不证明「删了省内存」（那是实测 JSON 的事）。
    """
    df = _frame(40)
    m = _mask_of(df)
    assert 0 < int(m.sum()) < len(m), "掩码须既非全真也非全假，否则本条退化(在另一方向失明)"
    a = df[m]
    b = df[m].copy()
    pd.testing.assert_frame_equal(a, b)          # 值 + dtype + index + 列序


def test_mask_result_is_independent_of_source():
    """② 改结果不改源 ⇒ `df[m]` 已是独立帧，那句 `.copy()` 是冗余的。

    ⚠ 若 pandas 某版本起让 `df[mask]` 返回**视图**，本条变红 —— 那时才真的需要 `.copy()`。
    """
    df = _frame(40)
    m = _mask_of(df)
    src_before = df["close"].to_numpy().copy()
    res = df[m]                                  # ⛔ 不加 .copy()（= 被跟踪的那份实现）
    assert len(res) > 0
    res.iloc[0, res.columns.get_loc("close")] = -999.0
    assert res.iloc[0]["close"] == -999.0, "写入结果帧本身失败 ⇒ 本检查的前提不成立"
    np.testing.assert_array_equal(df["close"].to_numpy(), src_before)   # 源未被动过


def test_independence_probe_can_detect_sharing():
    """③ 正对照：把「改结果→看源」这条手法喂给**已知共享**的样本，它必须报共享。

    ⛔ 若这条不再红，说明 ② 用的手法恒真（测不出任何东西）⇒ 本文件失效，须重做。
    """
    a = pd.DataFrame({"x": [1.0, 2.0, 3.0]})
    b = a                                        # 别名 = 已知共享
    b.iloc[0, 0] = 9.0
    shared_detected = a.iloc[0, 0] == 9.0
    assert shared_detected, "⛔ 连已知共享的样本都测不出来 ⇒ ② 的独立性断言恒真、无意义"


def test_shipped_data_tail_has_no_redundant_copy():
    """位置锁：宇宙过滤⛔ 不得再挂 `.copy()`。

    ⚠ 这是**文本锁**，只保证「没被改回去」，⛔ 不是内存或语义的证明。

    ⭐ **2026-10-31 搬锁（按本测试自己给的处置）**：本锁原来在 `_data()` 源码里搜
    `df[df["date"] < df["delist"]]` 那行 —— 而 2026-10-17 的 OOM 修复已把过滤搬进
    `_drop_rows_after_delist()`，于是本锁报「判据对象已改名/移动，本锁失效须重做」，
    **红了 14 天**（空转的锁每跑一次都报同一个错，读起来像环境问题）。
    ⇒ 新锁**锁两个东西**，缺一不可：
      ① `_data()` **仍在调它** —— ⭐ 搬走后没人调 = 过滤**整个消失**，比 `.copy()` 更严重，
         而旧锁恰好对这个方向**失明**（`hits` 为空只报「须重做」）；
      ② 那个函数的**掩码分支里**⛔ 不得再挂 `.copy()`（保留原判据）。
    """
    import src.agent.factor_backtester as fb
    data_src = inspect.getsource(FactorBacktester._data)
    assert "_drop_rows_after_delist(df)" in data_src, (
        "⛔ `_data()` 不再调用 `_drop_rows_after_delist(df)` —— 宇宙过滤要么被内联搬走、"
        "要么整个消失了。⛔ 不要只看这条红就改断言：先确认过滤还在不在。")
    fn = getattr(fb, "_drop_rows_after_delist", None)
    assert fn is not None, "⛔ `_drop_rows_after_delist` 不存在 —— 判据对象已改名/删除，本锁须重做"
    fn_src = inspect.getsource(fn)
    # 掩码判据本身还在（⛔ 防「函数留着、判据被换成恒 True」）
    assert re.search(r'df\["date"\]\s*<\s*df\["delist"\]', fn_src), \
        "⛔ 掩码判据 `df[\"date\"] < df[\"delist\"]` 不在该函数里了"
    # 只扫**代码行**（跳过注释/docstring）：注释里出现 `.copy()` 是在讲历史，不必变红
    bad = [ln.strip() for ln in fn_src.splitlines()
           if ln.strip() and not ln.strip().startswith("#") and ".copy()" in ln]
    assert not bad, (
        "⛔ 宇宙过滤又挂回 `.copy()` 了（实测：带它峰值 ~12.2GB 被杀，不带 5,911MB 存活）。"
        "原文=%r" % bad)
