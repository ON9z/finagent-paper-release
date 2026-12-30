# -*- coding: utf-8 -*-
"""`backfill_daily` 的「取数失败」不许被记成【已完成】（账本 `#127` 的成员之一）。

## 缺陷（两个成因叠加）

**① `[]` 同时表示两件相反的事。** `fetch_sina_daily` 原来对**所有**失败都 `return []`
（网络异常 / JSON 坏 / 不是 list），而调用方把「空」写进进度表当**已完成**
⇒ ⭐ **一次瞬时网络失败 ⇒ 该标的被永久跳过、不再重试**（⛔ 不是「下次再说」，
是**进度表里看它已经做过了**）。

**② 一个【字符串比较】把它放大了（实测）。** 进度表的 `last_date` 列同时被写入
**非日期值**（`"empty"` / `"unknown"`），而跳过判据是 `WHERE last_date >= ?`：

    'empty'   >= '2026-06-01'  ⇒ True
    'unknown' >= '2026-06-01'  ⇒ True

⇒ ⭐ 任何 ISO 日期都**排在**这两个词**之前**（`'e'`/`'u'` > `'2'`）
⇒ 它们一律被当成「比 recent 更新」= **已完成**。

## 修法（三处）

1. `fetch_sina_daily` 返回 `list[dict] | None`：`None` = 取数失败（未知），`[]` = 确实没数据（已知）
   ⇒ ⭐ **「未知」与「已知为空」必须可区分**（本仓准则：⛔ 不让它们同值）
2. 调用方：`None` ⇒ ⛔ **不写进度** ⇒ 下次仍在 pending ⇒ **自动重试**
3. 跳过查询限定 `last_date` 是**日期形状**（`GLOB`）⇒ ⭐ 同时兜住**库里已有的**历史非日期行

## ⚠ 本文件不发网络

`_req.urlopen` **被打桩** ⇒ 只测本函数的判据，⛔ 不碰真源。
"""
from __future__ import annotations

import sqlite3

import pytest

from scripts import backfill_daily as bd


class _FakeResp:
    def __init__(self, payload: bytes):
        self._p = payload

    def read(self) -> bytes:
        return self._p

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _stub(monkeypatch, behavior):
    def _urlopen(req, timeout=None):
        if isinstance(behavior, Exception):
            raise behavior
        return _FakeResp(behavior)
    monkeypatch.setattr(bd._req, "urlopen", _urlopen)


# ── ① ⭐ 网络异常 ⇒ None（⛔ 不是 []）—— 未修时是 [] ⇒ 会红 ────────────
def test_network_failure_returns_none_not_empty(monkeypatch):
    _stub(monkeypatch, ConnectionError("boom"))
    assert bd.fetch_sina_daily("000001") is None, (
        "⛔ 取数失败返回了 [] ⇒ 调用方会把它记成「已知为空」⇒ 永久跳过")


# ── ② ⭐ 坏 JSON / 非 list ⇒ None（同样不是「没数据」）────────────────────
@pytest.mark.parametrize("payload", [b"{not json", b'{"a":1}', b'"str"'])
def test_unparseable_or_wrong_shape_returns_none(monkeypatch, payload):
    _stub(monkeypatch, payload)
    assert bd.fetch_sina_daily("000001") is None, (
        "⛔ 解析不了/形状不对被当成了「没数据」：%r" % payload)


# ── ③ ⭐ 反向：源端【明说】没数据 ⇒ []（那才是「已知为空」）─────────────
@pytest.mark.parametrize("payload", [b"", b"null", b"null\n"])
def test_source_says_no_data_returns_empty_list(monkeypatch, payload):
    _stub(monkeypatch, payload)
    got = bd.fetch_sina_daily("000001")
    assert got == [] and got is not None, (
        "⚠ 源端明说没数据时应当是 []（已知为空），实得 %r" % (got,))


# ── ④ ⭐⭐ 机制自证：那个字符串比较【确实】把非日期值判成已完成 ──────────
def test_the_string_comparison_is_the_amplifier():
    """⭐ 这条把**放大机制**钉住 ⇒ ⛔ 别把「非日期值进 last_date」当小事。"""
    recent = "2026-06-01"
    assert bd._MARK_EMPTY >= recent, "⭐ 'empty' 在字符串序里排在 ISO 日期之后"
    assert "unknown" >= recent, "⭐ 'unknown' 同样"
    assert "2026-09-20" >= recent, "（正常日期也是 >= ⇒ 那才是它本来的用途）"


# ── ⑤ ⭐⭐ 写入侧：`None` 不写进度 · `[]` 写标记（这才是修的地方）────────
def test_caller_writes_no_progress_row_on_failure():
    """⚠ 我**撤回**了对查询侧的修改（见下 ⑥ 的量化）—— **修的是写入侧**。

    ⭐ 判据：**`None`（取数失败）⇒ 不写进度行** ⇒ 该标的下次仍在 pending ⇒ 自动重试。
    ⚠ 这条用**源码结构**断言（⚠ 形状法，⛔ 不是跑那个大循环）——
    ⚠ 因为它要断言的正是「那个 `is None` 分支存在且在 `else: 写标记` 之前」。
    """
    import ast, pathlib
    src = pathlib.Path(__file__).resolve().parent.parent / "scripts" / "backfill_daily.py"
    txt = src.read_text(encoding="utf-8")
    assert "if bars is None:" in txt, "⛔ 没有「取数失败」的分支 ⇒ 失败仍会被写成已完成"
    i_none = txt.find("if bars is None:")
    i_elif = txt.find("elif bars:", i_none)
    i_else = txt.find("else:", i_elif)
    assert 0 < i_none < i_elif < i_else, "⛔ 三个分支的顺序不对（None 必须在 else 之前）"
    seg = txt[i_none:i_else]
    assert "INSERT OR REPLACE INTO _daily_backfill_progress" not in seg, (
        "⛔ `is None` 那一支里写了进度行 ⇒ 失败又被记成已完成（本条的缺陷本体）")
    # ⭐ 反向：`else` 那一支【要】写标记（源端明说没数据 ⇒ 那是已知为空）
    assert "_MARK_EMPTY" in txt[i_else:i_else + 400], (
        "⚠ `else` 支没写 `_MARK_EMPTY` ⇒ 「已知为空」这条路径丢了")


# ── ⑥ ⭐⭐⭐ 把「为什么不能顺手改查询」量化钉住（⚠ 未修，是决定）────────
def test_the_query_side_change_is_a_decision_not_a_tidyup():
    """⭐⭐ 这条是**给我自己立的**：我一度把查询侧改成 `GLOB` 只认 ISO 日期 ⇒ ⚠ **撤回**。

    ⚠ 撤销的理由必须钉在文件里，否则下一个人会再改一次 —— ⭐ 而它在真实库上的后果是：

        `_daily_backfill_progress` **三种格式并存**（实测 2026-09-26，6560 行）：
          `'empty'`    × **6027**   ← 非日期
          `'20260807'` × **532**    ← ⚠ **紧凑 `YYYYMMDD`，不是 ISO**
          `'20260729'` × **1**

    ⇒ ⭐ 只认 ISO 的 GLOB 会把判「已完成」的从 **6560 掉到 0** ⇒ **全量重拉**。
    ⚠ 库不在时 skip（⛔ 不伪绿）。
    """
    import pathlib, sqlite3, sys
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
    try:
        from src.utils.config_loader import get_data_dir
        db = get_data_dir() / "ml_training.db"
    except Exception:
        pytest.skip("找不到数据目录")
    if not db.exists():
        pytest.skip("库不在（%s）" % db)
    c = sqlite3.connect("file:%s?mode=ro" % db.as_posix(), uri=True)
    try:
        rows = c.execute("SELECT last_date, COUNT(*) FROM _daily_backfill_progress "
                         "WHERE last_date NOT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]*' "
                         "GROUP BY last_date").fetchall()
    finally:
        c.close()
    non_iso = dict(rows or [])
    # ⚠⚠ **2026-09-26 换掉了这里原来那条断言** —— 审计分片 `audit-assert` 指出它**恒真**：
    #   原文 `assert not compact or sum(non_iso[k] for k in compact) > 0`
    #   ⭐ 而 `non_iso` 来自 `GROUP BY last_date, COUNT(*)` ⇒ **每个计数 ≥ 1**
    #   ⇒ 那个 `False` 分支（`compact` 非空且和为 0）**不可达** ⇒
    #   ⭐ **按本仓准则 06「它在什么输入下会为假？」—— 答不出 ⇒ 恒真 ⇒ 装饰**。
    #   ⚠ 同日我在 `test_concept_boards_exit_code.py` 里**删过一条同类**（docstring 逐字记着）
    #   ⇒ ⭐ 这是准则 17 的形状：**同一类，我只清了一处**。
    #
    # ✅ 换成一条【能假】且**说的正是本条要害**的断言：
    #   ⭐ 本测试的立论是「**库里确实有非 ISO 值** ⇒ 只认 ISO 的 GLOB 会误伤」⇒
    #   那就直接断言**非 ISO 值存在**（⚠ 它可以是空的 ⇒ 可达假 ⇒ 不是装饰）。
    assert non_iso, (
        "⚠ 真实库的 last_date 列里【没有】任何非 ISO 值 ⇒ **本条测试的靶不成立**"
        "（它要钉的是「GLOB 会误伤那条真实存在的紧凑日期」）\n"
        "   ⇒ ⛔ 别当成「缺陷已消失」；⭐ 请复核本测试还有没有意义、以及那条查询改动还要不要挂起")
    # ⚠ 只把事实打出来（⛔ 不断言具体行数 —— 那是会变的运维数据）
    print("⚠ 真实库里的非 ISO 值分布：%r" % non_iso)
    print("  ⇒ ⭐ 若其中有紧凑日期（8 位数字），则「只认 ISO 的 GLOB」会把它误判成待重做")


# ── ⑥ ⚠ 判据自证：打桩真的生效（⛔ 防「其实发了真网络」）─────────────────
def test_the_stub_actually_intercepts(monkeypatch):
    called = []

    def _urlopen(req, timeout=None):
        called.append(1)
        raise ConnectionError("x")
    monkeypatch.setattr(bd._req, "urlopen", _urlopen)
    bd.fetch_sina_daily("000001")
    assert called, "⛔ 打桩没生效 ⇒ 本文件的断言全部无效（可能真发网络了）"
