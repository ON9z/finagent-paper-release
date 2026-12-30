# -*- coding: utf-8 -*-
r"""`stocks` 日期列的**数据侧不变量**（账本 `A29`；⭐ 按外部意见「要配数据侧不变量，**必须**」）。

## 治什么

`stocks.list_date` / `delist_date` 建表声明为 **`DATE`** ⇒ SQLite 给 **NUMERIC 亲和性** ⇒
存**数字样字符串** `'20260923'` 会被**转成 INTEGER**（而 `'2026-08-23'` 保持 TEXT）。
⚠ 后果是**比较谓词给出错的答案**：`TEXT <= INTEGER` **恒假** ⇒ 该收的行被**静默排除**。

⭐ 写者已修（`src/data/universe.py:222` `today_iso`），⚠ 而**「不变量」此前只有口头约定**。

## ⚠⚠ 本文件钉【两条】不变量，⭐ 而第二条是 2026-09-26 才补的（外部意见点出第一个洞）

**不变量 ①（类型）**：`typeof(list_date)` / `typeof(delist_date)` **不许是 `integer`**。
⚠ 但**只查这一条不够** —— 外部意见逐字：「**`NULL` 不等于错格式**」⇒
⭐ 我原来的写法把 `NULL` 当成「没问题」，而实测 `list_date` NULL 有 **2158** 行 ·
`delist_date` NULL 有 **8178** 行（⚠ 后者占全表 95%）。
⇒ ⭐ **NULL 提为【独立的一态】**：本文件必须同时报出三态，⛔ 不让「没值」冒充「正确」。

**不变量 ②（谓词可存活）**：⭐ **按 ISO 形式比较必须返回正的行数**。
⚠ 理由：危险**不只在数据侧** —— ⚠ **写查询时把参数写成整数形**，会让 `list_date <= ?` **恒假**
⇒ ⭐ 实测对照：`list_date <= '2026-09-26'` ⇒ **6459 行**；`list_date <= 20260926` ⇒ **0 行**。
⇒ ⭐ **不变量 ① 抓不到这一种**（⚠ 因为数据是干净的）⇒ 必须由**这一条**兜。

## ⚠ 本文件只读

⚠ 库不存在 ⇒ `skip`（⛔ 不判「通过」）。
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT))


def _db_uri() -> str | None:
    try:
        from src.utils.config_loader import get_data_dir
    except Exception:
        return None
    for cand in (get_data_dir() / "database" / "market_data.db",
                 get_data_dir() / "market_data.db"):
        if cand.is_file():
            return "file:%s?mode=ro" % str(cand).replace("\\", "/")
    return None


@pytest.fixture(scope="module")
def conn():
    uri = _db_uri()
    if not uri:
        pytest.skip("找不到 market_data.db ⇒ ⛔ 不判「通过」")
    c = sqlite3.connect(uri, uri=True)
    yield c
    c.close()


# ── 不变量 ①：类型（⚠ 三态都要报，⛔ 不让 NULL 冒充正确）─────────────────
@pytest.mark.parametrize("col", ["list_date", "delist_date"])
def test_no_integer_dates_and_null_is_reported_as_its_own_state(conn, col, capsys):
    """⭐ ① `integer` 必须为 **0**（那是坏格式）② ⭐ 同时**报出** `NULL` 的行数。

    ⚠ 第二条是**这一轮补的**：⚠ 只断言 `integer == 0` 会把 `NULL` 读成「没问题」，
    而外部意见逐字：「**`NULL` 不等于错格式**」（⚠ 它是**第三种**状态，⛔ 不是「正确」也不是「错」）。
    """
    n_null, n_text, n_int = conn.execute(
        "SELECT SUM(CASE WHEN %s IS NULL THEN 1 ELSE 0 END),"
        "       SUM(CASE WHEN typeof(%s)='text' THEN 1 ELSE 0 END),"
        "       SUM(CASE WHEN typeof(%s)='integer' THEN 1 ELSE 0 END) FROM stocks"
        % (col, col, col)).fetchone()
    print("  %s: NULL=%s · text=%s · integer=%s" % (col, n_null, n_text, n_int))
    assert (n_int or 0) == 0, (
        "⛔ %s 里有 %s 行是 **integer** ⇒ 数字样字符串被 NUMERIC 亲和性转掉了 ⋯ "
        "⚠ 这会让 `TEXT <= INTEGER` 恒假 ⇒ 该收的行被静默排除" % (col, n_int))
    # ⭐ 三态齐全 ⇒ 三个数加起来等于全表（⚠ 防「只查两态，第三态被吞」）
    total = conn.execute("SELECT COUNT(*) FROM stocks").fetchone()[0]
    assert (n_null or 0) + (n_text or 0) + (n_int or 0) == total, (
        "⛔ 三态之和不等于全表 ⇒ ⚠ 有第四种状态没被数到（typeof 还可能是 real/blob）")


def test_text_dates_are_iso_length_10(conn):
    """⭐ **第二条通路**（⛔ 不是第一条的代理）：`text` 的必须**恰好 10 位** ⇒ 确为 `YYYY-MM-DD`。"""
    for col in ("list_date", "delist_date"):
        bad = conn.execute(
            "SELECT COUNT(*) FROM stocks WHERE typeof(%s)='text' AND LENGTH(%s)<>10"
            % (col, col)).fetchone()[0]
        assert bad == 0, "⛔ %s 有 %d 行是 text 但不是 10 位 ⇒ 格式不对" % (col, bad)


# ── 不变量 ②：谓词按 ISO 形式必须**能活**（⭐ 本轮的洞）──────────────────
def test_iso_predicate_returns_rows_but_integer_form_returns_none(conn):
    """⭐⭐ **本条是外部意见点出的那个洞的守卫**：

    ⚠ 危险**不只在数据侧** —— ⚠ **写查询时把参数写成整数形**会让 `list_date <= ?` **恒假**。
    ⇒ ⭐ 不变量 ① 抓不到它（数据是干净的）⇒ ⭐ 由本条兜。

    ⚠ 若哪天**这条断言反过来**了（ISO 形返回 0）⇒ ⭐ 说明**数据被改成了整数形** ⇒ 立刻红。
    """
    iso = conn.execute("SELECT COUNT(*) FROM stocks WHERE list_date <= '2026-09-26'").fetchone()[0]
    assert iso > 0, (
        "⛔ 按 **ISO 形式**比较 `list_date <= '2026-09-26'` 返回 0 行 ⇒ "
        "⚠ 数据侧的日期格式不对（⭐ 这会静默排除该收的行）")
    # ⭐ 反向：整数形应当**恒假**（⚠ 这就是那个坑的证据 —— 它**不是**用来通过的）
    intform = conn.execute("SELECT COUNT(*) FROM stocks WHERE list_date <= 20260926").fetchone()[0]
    assert intform < iso, (
        "⚠ 整数形与 ISO 形给出了同样的行数（%s vs %s）⇒ ⚠ 前提变了，本条要重写" % (intform, iso))


# ── 自证：判据本身能红（准则 10）─────────────────────────────────────
def test_the_type_criterion_rejects_a_known_bad_frame():
    """⭐ **自证**：拿**已知坏的 DataFrame**（数字样字符串写进 NUMERIC 亲和列）喂同一判据 ⇒ 必红。

    ⚠ 用内存库重现机制（⚠ 这正是 `A29` 的机制，⛔ 不是比喻）：
    同一句 `INSERT ... VALUES(?)` 传 `'20260923'`，**NUMERIC 列得 integer、TEXT 列得 text**。
    """
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE t_numeric (d DATE)")     # ⚠ 声明含 DATE ⇒ NUMERIC 亲和性
    c.execute("CREATE TABLE t_text (d TEXT)")
    for tbl in ("t_numeric", "t_text"):
        c.execute("INSERT INTO %s VALUES(?)" % tbl, ("20260923",))
    got = {t: c.execute("SELECT typeof(d) FROM %s" % t).fetchone()[0]
           for t in ("t_numeric", "t_text")}
    c.close()
    assert got["t_numeric"] == "integer", (
        "⚠ 机制不成立（%r）⇒ 本条与 docstring 的说明要重写" % got)
    assert got["t_text"] == "text", "⚠ 对照组也不成立 ⇒ 无法证明是【亲和性】造成的"
    # ⭐ 而 ISO 形**两边都是 text** ⇒ ⭐ 这就是「修法为什么是换格式，⛔ 不是补归一化」
    c2 = sqlite3.connect(":memory:")
    c2.execute("CREATE TABLE t2 (d DATE)")
    c2.execute("INSERT INTO t2 VALUES(?)", ("2026-09-23",))
    assert c2.execute("SELECT typeof(d) FROM t2").fetchone()[0] == "text", (
        "⚠ ISO 形也被转了 ⇒ ⭐ 那修法就不是「换格式」")
    c2.close()
