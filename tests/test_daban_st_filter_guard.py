# -*- coding: utf-8 -*-
"""`daban_opportunity()` 的「去 ST / 新股」过滤器守卫 (2026-09-20)。

## 为什么单独立一个文件

`tests/test_observation_date_guard.py` 守的是「静默丢一天」(日期取错 + 吞异常)。
本文件守的是**另一个类别**: 「守卫挡 A, 上游给的是 B ⇒ 守卫从未触发」
([[work-style-guard-wrong-missing-value]])。

## 实测背景(只读核实, 2026-09-20)

`limitup_pool_ths` 的 `is_st` / `is_new` **全表 88,029 行恒为 0**; `raw_json` 里 THS
原样返回布尔 `False`(抽样 300/300); 池内名称含 `'ST'` 的行数 = **0**。
对照: `limitup_pool_mairui` 池有 **35 行**真 ST(如 `SST佳通` / `XR*ST莲`)。

⇒ **THS 端点自己就预过滤了 ST**, `src/analysis/short_term_sentiment.py` 那行
`not r[6] and not r[7]` **当前一只也去不掉**。今天无害(结果正确), 但:
  · 它**买走注意力** —— 读代码的人以为这里在防 ST;
  · 真正的风险是**将来**: 一旦给涨停池加 mairui 回退(含 ST 行), 这行会**突然
    成为唯一防线**, 而它此前**没有任何测试证明它会过滤**。

## 因此本文件的判据是**合成行**, 不读生产数据

⚠ 若拿生产库当输入, 这个断言会**恒绿** —— 库里根本没有 `is_st=1` 的行,
「过滤掉了 0 只」和「正确过滤了 0 只」不可区分。这就是恒绿陷阱本身。
故 fixture 造 `is_st=1` / `is_new=1` 的行, 断言它们**必须被剔除**。

★ 自证规矩(`work-style-guard-must-fail-on-known-bad`): `test_guard_is_not_vacuous`
  在**测试内部**把过滤器从源码里删掉, 用同一批断言再跑一遍, 断言必须红。
  这样「守卫不空转」这件事是被**永久强制**的, 而不是靠人工记得去验。
"""
from __future__ import annotations

import importlib.util
import sqlite3
import sys

import pytest

_D = "2026-09-15"


def _mod():
    from src.analysis import short_term_sentiment as m
    return m


def _make_db(tmp_path, rows, name="daban.db"):
    """只有 `limitup_pool_ths` 的小库。**绝不碰生产库**(10.85 GB)。

    `name` 可换: 同一个测试里造第二个库时不能复用文件名(否则 `table already exists`)。
    """
    p = tmp_path / name
    c = sqlite3.connect(str(p))
    c.execute("CREATE TABLE limitup_pool_ths (trade_date TEXT, code TEXT, name TEXT, "
              "limit_up_time TEXT, seal_money REAL, continue_day_cnt INTEGER, "
              "limit_up_reason TEXT, is_st INTEGER, is_new INTEGER)")
    c.executemany("INSERT INTO limitup_pool_ths VALUES (?,?,?,?,?,?,?,?,?)", rows)
    c.commit()
    c.close()
    return str(p)


@pytest.fixture
def db_with_synthetic_st(tmp_path, monkeypatch):
    """三行: 正常 / ST / 新股。**合成行** —— 生产库里 is_st 恒 0, 造不出这个场景。"""
    m = _mod()
    rows = [
        (_D, "600001", "正常股", "09:33", 1.2e8, 1, "测", 0, 0),
        (_D, "600002", "ST退化", "09:34", 1.0e8, 1, "测", 1, 0),   # is_st=1
        (_D, "600003", "新股N", "09:35", 1.1e8, 1, "测", 0, 1),    # is_new=1
    ]
    monkeypatch.setattr(m, "DB", _make_db(tmp_path, rows))
    return m


# ── 核心: 过滤器必须真的过滤 ─────────────────────────────────────────────

def test_st_row_is_excluded(db_with_synthetic_st):
    """**核心用例**: `is_st=1` 的行必须被剔除。

    修复前/退化后(过滤器被删) ⇒ 这行会进 `n_total` 与 `opportunities`
    ⇒ 断言 FAIL。生产库里 is_st 恒 0, 所以**只有合成行**能测出这件事。
    """
    d = db_with_synthetic_st.daban_opportunity(_D)
    codes = {o["code"] for o in d["opportunities"]}
    assert "600002" not in codes, "is_st=1 的行没被剔除 ⇒ 过滤器空转"
    # fixture = 正常 / ST / 新股 三行 ⇒ 被滤掉 **2** 行(不是 1 行), 剩 1 行
    assert d["n_total"] == 1, f"n_total 应为 1(3 行去 ST+新股 各 1), 实得 {d['n_total']}"


def test_new_stock_row_is_excluded(db_with_synthetic_st):
    """`is_new=1` 的行同样必须被剔除。"""
    d = db_with_synthetic_st.daban_opportunity(_D)
    codes = {o["code"] for o in d["opportunities"]}
    assert "600003" not in codes, "is_new=1 的行没被剔除 ⇒ 过滤器空转"
    assert "600001" in codes, "正常行被误杀"


def test_both_flags_set_is_excluded(db_with_synthetic_st, tmp_path, monkeypatch):
    """两个标志同时为 1(既 ST 又新股)也必须剔除 —— 防「用 and 写成了 xor」。"""
    m = db_with_synthetic_st
    p = _make_db(tmp_path, [(_D, "600009", "ST新股", "09:33", 1e8, 1, "测", 1, 1),
                            (_D, "600001", "正常股", "09:36", 1e8, 1, "测", 0, 0)],
                 name="two_flags.db")
    monkeypatch.setattr(m, "DB", p)
    d = m.daban_opportunity(_D)
    assert {o["code"] for o in d["opportunities"]} == {"600001"}


def test_filter_does_not_eat_normal_rows(db_with_synthetic_st):
    """反向断言: 别把「全都滤掉」当成过滤成功。"""
    d = db_with_synthetic_st.daban_opportunity(_D)
    assert d["n_total"] >= 1, "正常行也被滤掉了 —— 过滤器方向反了"


# ── 自证: 守卫本身不空转 ─────────────────────────────────────────────────

def test_guard_is_not_vacuous(tmp_path, monkeypatch):
    """**把过滤器从源码里删掉, 同一批断言必须红。**

    这是本文件存在的理由: 证明上面的断言测的**确实是过滤器**, 而不是
    「库里恰好没有 ST 行」这种恒绿假象。

    ⚠ 突变用字符串替换 ⇒ 源码一旦重排, 替换会**静默失效**, 本测试就变成了
      它自己要防的那种空转守卫。故**先断言替换真的发生了**。
    """
    m = _mod()
    src = open(m.__file__, encoding="utf-8").read()
    needle = "rows = [r for r in rows if not r[6] and not r[7]]"
    assert needle in src, (
        "找不到过滤器那一行 —— 源码已重排, 本守卫的突变注入点需要更新。"
        "**不要**直接删掉这条断言, 否则本测试会退化成恒绿空转守卫。")

    mutated = src.replace(needle, "pass  # 突变: 过滤器被移除")
    assert mutated != src, "突变没生效"

    p = tmp_path / "mutant.py"
    p.write_text(mutated, encoding="utf-8")
    spec = importlib.util.spec_from_file_location("_sts_mutant", str(p))
    mut = importlib.util.module_from_spec(spec)
    sys.modules["_sts_mutant"] = mut
    spec.loader.exec_module(mut)

    monkeypatch.setattr(mut, "DB", _make_db(tmp_path, [
        (_D, "600001", "正常股", "09:33", 1.2e8, 1, "测", 0, 0),
        (_D, "600002", "ST退化", "09:34", 1.0e8, 1, "测", 1, 0),
    ]))

    d = mut.daban_opportunity(_D)
    codes = {o["code"] for o in d["opportunities"]}
    assert "600002" in codes, (
        "移除了过滤器却仍然看不到 ST 行 ⇒ 上面的断言测的不是过滤器, 守卫是空的")
