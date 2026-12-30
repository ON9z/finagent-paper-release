# -*- coding: utf-8 -*-
"""`_fetch_day()` 分页完整性断言 —— 「半采静默落库」守卫 (2026-09-20)。

## 缺陷

`src/data/market/limitup_pool_ths.py` 的 `_fetch_day()` 翻页时, `total` 从第一页起
就已知, 但**只在页内**比 `len(out) >= total`; 翻页**结束后从不校验**。于是分页中途
某页返回 **200 + 空 `item`**(限频/截断的典型形状)时, 循环先撞上 `if not items: break`
就**静默提前收工**, 半天数据被原子地写进去、**看起来完全正常**。

「看起来正常」是关键: 单日 100 行是个**完全合理的行数** —— 实测库里共 1410 个交易日,
恰好 100 行的有 5 天, 95-99 行的有 **39 天**。半采结果与真实结果在同一量纲上不可区分。

**为什么缺口只在取数侧**: `_write()` 是一次 `executemany` + 一次 `commit` ⇒ 单日写入
**是原子的** ⇒ 「写到一半崩掉」只留 0 行(结构性安全, 已被存在性检查挡住)。
所以「落一半」只能来自取数侧, 也就是本文件守的这一处。

⚠ 今天**尚未触发**(恰好 100 行的只有 5/1410)。这不是「没有缺陷」, 是「还没触发」——
   而 95-99 行有 39 天说明它离触发只差几行。

## 本文件守的**类别**(不是某个写法的形状)

  ①「分页中途断了」 ⇒ 必须抛, 且**该日一行都不写**
  ②「无法证明取全」   ⇒ 也必须抛(不能把「不知道几行」当成「0 行」)
  ③ 合法场景不得误杀: 多页取全 / 恰好一页满 / 单页不足 / 合法空日

★ 自证规矩(`work-style-guard-must-fail-on-known-bad`): `test_guard_is_not_vacuous`
  在**测试内部**把断言从源码里删掉, 用**同一批合成半采态**再跑一遍, 必须看到
  「静默返回 100 行」复现 —— 这样「断言不空转」是被**永久强制**的。

⚠ 本文件**绝不**碰生产库(`<EXCLUDED_DATA_ROOT>\\database\\market_data.db`, 10.85 GB)。
  所有用例都在**内存/合成对象**上跑, 连 `tmp_path` 小库都不需要 —— `_fetch_day()` 是
  纯函数(只吃 client 返回的 dict), `collect()` 的落库侧用 monkeypatch 记调用。
"""
from __future__ import annotations

import importlib.util
import sys
from datetime import date

import pytest

_D = date(2024, 10, 8)   # 库里单日最大的一天(716 行), 现实存在的多页日


def _mod():
    from src.data.market import limitup_pool_ths as m
    return m


def _items(n: int, start: int = 0):
    return [{"ticker": f"6000{(start + i) % 10000:04d}", "name": f"股{start + i}",
             "limit_up_time": "09:35", "continue_day_cnt": 1,
             "seal_money": 1.0e8, "limit_up_reason": "测"} for i in range(n)]


class _PagedClient:
    """按页脚本返回。`pages` 是每页的 (item 数, pagination.total 或 None)。"""

    def __init__(self, pages):
        self.pages = pages
        self.requested: list[int] = []

    def limit_up_pool(self, date_ms=None, page=1, size=100, **kw):
        self.requested.append(page)
        n, total = self.pages[page - 1]
        r = {"item": _items(n, start=100 * (page - 1))}
        if total is not None:
            r["pagination"] = {"total": total}
        return r


# ── ①③ 半采必须被拒 ──────────────────────────────────────────────────────

def test_half_fetch_with_total_is_rejected():
    """**核心用例**: 第2页 200+空 item(仍带 total=250) ⇒ 必须抛, 不得静默收工。"""
    m = _mod()
    c = _PagedClient([(100, 250), (0, 250)])
    with pytest.raises(m.IncompleteFetchError) as ei:
        m._fetch_day(c, _D)
    assert "250" in str(ei.value) and "100" in str(ei.value), "异常没带上 total/实得数"
    assert c.requested == [1, 2], "应该真的去翻了第 2 页(证明这是分页中途断, 不是首屏空)"


def test_half_fetch_without_pagination_is_rejected():
    """第2页连 `pagination` 都没有 ⇒ 无法证明取全 ⇒ 也必须抛(判据②)。"""
    m = _mod()
    c = _PagedClient([(100, 250), (0, None)])
    with pytest.raises(m.IncompleteFetchError):
        m._fetch_day(c, _D)


def test_full_page_without_pagination_is_rejected():
    """首屏就拿满一整页却没有 `total` ⇒ 可能还有下一页 ⇒ 不得当「取全」放行。"""
    m = _mod()
    c = _PagedClient([(100, None)])
    with pytest.raises(m.IncompleteFetchError):
        m._fetch_day(c, _D)


# ── ③ 合法场景不得误杀 ────────────────────────────────────────────────────

def test_legit_three_pages_accepted():
    """250 行分 3 页取全 ⇒ 正常返回 250。"""
    m = _mod()
    c = _PagedClient([(100, 250), (100, 250), (50, 250)])
    assert len(m._fetch_day(c, _D)) == 250


def test_legit_exactly_one_full_page_accepted():
    """边界: total=100 且恰好一页满 ⇒ 是合法的(不能被「拿满一整页」误杀)。

    ⚠ 这条是两条判据的**边界交点**: 判据① 只在 `total` **缺失**时才据「满页」拒绝;
       total 明确等于 100 时, 100 行就是全量。库里恰好 100 行的日子有 5 天。
    """
    m = _mod()
    c = _PagedClient([(100, 100)])
    assert len(m._fetch_day(c, _D)) == 100


def test_legit_short_single_page_accepted():
    """单页不足且无 total(库里中位数 56 行) ⇒ 就是全部, 不得抛。"""
    m = _mod()
    c = _PagedClient([(56, None)])
    assert len(m._fetch_day(c, _D)) == 56


def test_legit_empty_day_accepted():
    """合法空日(total=0) ⇒ 返回 [] 交给 collect() 报「[空]」, 不得抛。"""
    m = _mod()
    c = _PagedClient([(0, 0)])
    assert m._fetch_day(c, _D) == []


# ── 语义: 半采是「瞬态」还是「源端洞」 ───────────────────────────────────

def test_incomplete_is_transient_not_permanent_hole():
    """半采**不得**被 `_is_permanent_hole()` 判成 5003 源端洞。

    5003 = 源端不可恢复, 会落进 holes 台账**从此不再尝试**; 而半采是瞬态(限频/截断),
    必须记进 skipped 且**可重跑**。若两者混淆 ⇒ 一次网络抖动会把好日子永久拉黑。
    """
    m = _mod()
    assert m._is_permanent_hole(m.IncompleteFetchError("2024-10-08: 半采")) is False


# ── 端到端: 半采时该日一行都不写 ─────────────────────────────────────────

def test_collect_writes_nothing_on_half_fetch(monkeypatch):
    """`collect()` 在半采时必须抛, 且**一次 `_write` 都不发生**(该日一行不落)。"""
    m = _mod()
    written: list[tuple] = []
    monkeypatch.setattr(m, "_acquire_lock", lambda: True)
    monkeypatch.setattr(m, "_release_lock", lambda: None)
    monkeypatch.setattr(m, "_client", lambda: _PagedClient([(100, 250), (0, 250)]))
    monkeypatch.setattr(m, "_write", lambda iso, rows: (written.append((iso, rows)), len(rows))[1])

    with pytest.raises(m.IncompleteFetchError):
        m.collect("2024-10-08")
    assert written == [], f"半采却写了库: {[w[0] for w in written]}"


# ── 自证: 断言本身不空转 ─────────────────────────────────────────────────

def test_guard_is_not_vacuous(monkeypatch):
    """**把断言从源码里删掉, 同一批合成半采态必须复现「静默返回 100 行」。**

    这是本文件存在的理由: 证明上面的 `pytest.raises` 测的**确实是那两条断言**,
    而不是「合成 client 恰好不返回数据」这类恒绿假象。

    ⚠ 突变用字符串替换 ⇒ 源码一旦重排, 替换会**静默失效**, 本测试就退化成它自己要防的
      那种空转守卫。故**先断言 needle 真的在源码里**(两条都要), 再断言替换真的发生。
    """
    m = _mod()
    src = open(m.__file__, encoding="utf-8").read()
    needles = [
        "if total_raw is None and len(out) >= PAGE_SIZE:",
        "if total_raw and len(out) < total_raw:",
    ]
    for nd in needles:
        assert nd in src, (
            f"找不到断言 {nd!r} —— 源码已重排, 本守卫的突变注入点需要更新。"
            "**不要**直接删掉这条断言, 否则本测试会退化成恒绿空转守卫。")

    mutated = src
    for nd in needles:
        mutated = mutated.replace(nd, "if False:")
    assert mutated != src, "突变没生效"

    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "mutant_ths.py"
        p.write_text(mutated, encoding="utf-8")
        spec = importlib.util.spec_from_file_location("_ths_pagination_mutant", str(p))
        mut = importlib.util.module_from_spec(spec)
        sys.modules["_ths_pagination_mutant"] = mut
        spec.loader.exec_module(mut)

        rows = mut._fetch_day(_PagedClient([(100, 250), (0, 250)]), _D)

    assert len(rows) == 100, (
        f"移除了断言却拿到 {len(rows)} 行(期望 100 = 半采复现) ⇒ "
        "上面的断言测的不是那两条断言, 守卫是空的")
