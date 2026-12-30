# -*- coding: utf-8 -*-
"""`get_dragon_tiger` 与 akshare 的**契约**：关键字名 + 入参类型。

## 缺陷（2026-09-22，两层，实测）
`src/data/sources/akshare_client.py` 的 `get_dragon_tiger` 调
`ak.stock_lhb_detail_em(date=date)`。而 akshare **1.18.79** 的签名是
`stock_lhb_detail_em(start_date='20230403', end_date='20230417')` —— **没有 `date`**。

**两层**：
1. **关键字名错** ⇒ 每次必抛 `TypeError: got an unexpected keyword argument 'date'`，
   被 `except` 吞掉 ⇒ **`dragon_tiger` 静默零行**（实测：09-21 连续两次采集都是 0，
   而日志里只有一行 `Failed to fetch dragon-tiger data`）。
2. **入参类型错**（**被第 1 层完全遮住，修掉第 1 层才暴露**）：本方法注解写 `str`，
   但**实际调用方**（`src/data/market/dragon_tiger.py:108` ← `pipeline` 的 `target_date`）
   传的是 **`datetime.date` 对象**；akshare 内部做 `start_date[:4]`
   ⇒ `TypeError: 'datetime.date' object is not subscriptable`
   （traceback 落在 `akshare/stock_feature/stock_lhb_em.py:27`，**已经进了 akshare 才炸**）。

## 这个测试怎么证明它有效（`work-style-guard-must-fail-on-known-bad`）
**不联网**：把 `ak.stock_lhb_detail_em` 换成一个记录 kwargs 的假函数。
- 旧代码（`date=`）⇒ 假函数签名不接受 `date` ⇒ 第 1 个用例红。
- 只修了第 1 层（`start_date=<date 对象>`）⇒ 第 2 个用例断言「传进来的必须是**字符串**」红。
⇒ **两层各自都有一个用例守着**，不会「修一层就算完」。

⚠ 首版我做的「双向自证」用的是**字符串**入参 ⇒ **没复现生产真实的 `date` 对象**，
所以它没抓到第二层。**测试入参类型必须与生产一致** —— 这正是本文件要固定下来的东西。
"""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import pandas as pd
import pytest

_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT))

import src.data.sources.akshare_client as ac  # noqa: E402


class _Recorder:
    """记录被调用的关键字与类型；返回空 DataFrame（不关心数据处理，只关心契约）。"""

    def __init__(self):
        self.calls: list[dict] = []

    def __call__(self, **kw):
        self.calls.append(kw)
        return pd.DataFrame()


@pytest.fixture
def patched(monkeypatch):
    rec = _Recorder()
    import akshare as ak
    monkeypatch.setattr(ak, "stock_lhb_detail_em", rec, raising=False)
    return rec


def _client():
    return ac.AKShareClient(cache_enabled=False)


def test_called_with_start_end_not_date(patched):
    """第 1 层：关键字必须是 `start_date`/`end_date`，不能是 `date`。"""
    _client().get_dragon_tiger(dt.date(2026, 9, 21))
    assert patched.calls, "根本没有调用 akshare（说明在更早处就抛了）"
    kw = patched.calls[0]
    assert "date" not in kw, (
        "又用回了 `date=` —— akshare 1.18.79 的签名是 (start_date, end_date)，"
        "传 date 会 TypeError 并被 except 吞掉，dragon_tiger 会静默零行")
    assert "start_date" in kw and "end_date" in kw, "缺少 start_date/end_date: %r" % (kw,)


def test_dates_must_be_yyyymmdd_strings(patched):
    """第 2 层：传进 akshare 的必须是**字符串** `YYYYMMDD`，不能是 date/datetime 对象。

    这一层原先被第 1 层遮住；只修第 1 层会把
    `TypeError: 'datetime.date' object is not subscriptable` 暴露出来。
    """
    _client().get_dragon_tiger(dt.date(2026, 9, 21))
    kw = patched.calls[0]
    for k in ("start_date", "end_date"):
        v = kw[k]
        assert isinstance(v, str), (
            "%s 传的是 %s ⇒ akshare 内部做 `[:4]` 会 TypeError"
            % (k, type(v).__name__))
        assert len(v) == 8 and v.isdigit(), "%s 必须是 YYYYMMDD 字符串，实得 %r" % (k, v)
        assert v == "20260921", "%s 值错：%r" % (k, v)


@pytest.mark.parametrize("arg", [dt.date(2026, 9, 21), dt.datetime(2026, 9, 21, 15, 0),
                                 "20260921", "2026-09-21"])
def test_accepts_all_real_world_input_forms(patched, arg):
    """**生产里真实出现过的入参形态都要能吃下**（date 对象是最要紧的那个）。"""
    _client().get_dragon_tiger(arg)
    assert patched.calls, "入参 %r 下没有调用 akshare" % (arg,)
    kw = patched.calls[0]
    assert kw["start_date"] == "20260921" and kw["end_date"] == "20260921", kw
