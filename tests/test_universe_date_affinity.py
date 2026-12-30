"""`stocks` 的日期列必须写 **ISO**，不能写 `YYYYMMDD`（总账 A29，2026-09-23 修）。

## 机制（**已实证**，不是推测）

`stocks.list_date` / `delist_date` 建表时声明为 **`DATE`**，而 SQLite 由声明类型里
含 "DATE" 判定 ⇒ **NUMERIC 亲和性**。

⇒ 存**数字样字符串** `'20260923'` 会被**转成 INTEGER**；
  存 `'2026-08-20'`（带横线、非数字样）保持 TEXT。

## 后果（实测于生产库）

| 列 | integer 行数 |
|---|---|
| `list_date` | **564** |
| `delist_date` | **100**（全是 1/5 开头 ETF）|

而 `get_universe()` 的谓词是 `delist_date >= ?` —— SQLite 里 **`INTEGER >= TEXT` 恒假**
（存储类序，不是日期比较）⇒ **这些行被静默剔除**；反向 `list_date <= ?` 里
**`INTEGER <= TEXT` 恒真** ⇒ **多收**。

⇒ 净效果：**同一个 ETF 进不进宇宙，取决于它的日期存成什么类型** = **任意**。

## ⚠ 本文件守的是什么

守 **`src/data/universe.py` 的两处写库**不许再用 `YYYYMMDD`。
⚠ 而 `today_str`（YYYYMMDD）**另有 3 处合法用途**（`fetch_universe()` / `_backfill_daily()`）
⇒ 本文件**只**断言那两处 `execute()`，**不许**把 `today_str` 整个删掉
（那会打断另外两个消费者 —— 正是「半个修复」）。
"""

from __future__ import annotations

import ast
import pathlib as P
import sqlite3
import sys

import pytest

ROOT = P.Path(__file__).resolve().parent.parent
UNIV = ROOT / "src" / "data" / "universe.py"


# ─────────────── 机制自证：亲和性确实会把 YYYYMMDD 变 integer ───────────────

def test_mechanism_numeric_affinity_converts_yyyymmdd_to_integer() -> None:
    """**本文件的机制自证**：拿两条已知输入喂 SQLite，证明亲和性确实这么干。

    ⚠ 没有这一条，「必须写 ISO」就只是一句口号 —— 无法证明它**真的**会出事。
    """
    def kind(decl: str, val: str) -> str:
        c = sqlite3.connect(":memory:")
        c.execute(f"CREATE TABLE t(d {decl})")
        c.execute("INSERT INTO t VALUES(?)", (val,))
        return c.execute("SELECT typeof(d) FROM t").fetchone()[0]

    # ⚠ 与生产同形：声明 DATE ⇒ NUMERIC 亲和性
    assert kind("DATE", "20260923") == "integer", "DATE 列没把 YYYYMMDD 转成整数？机制变了"
    assert kind("DATE", "2026-09-23") == "text", "DATE 列把 ISO 转成了别的类型？"
    # ⚠ 反向：声明 TEXT 时不该转 —— 证明这不是"SQLite 总是转"
    assert kind("TEXT", "20260923") == "text", "TEXT 列也转了？那本判据的前提不成立"


def test_comparison_order_is_the_real_damage() -> None:
    """**损害的直接证明**：`INTEGER >= TEXT` 恒假 ⇒ 整数行被 `delist_date >= ?` 剔除。"""
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE t(d)")
    c.execute("INSERT INTO t VALUES(20260820)")     # 整数（旧写法产生的）
    c.execute("INSERT INTO t VALUES('2026-08-20')")  # 文本（正确写法）
    kept = c.execute("SELECT typeof(d) FROM t WHERE COALESCE(d,'')='' OR d >= ?",
                     ("2016-01-01",)).fetchall()
    assert kept == [("text",)], (
        f"预期只有文本行通过（整数行被静默剔除），实得 {kept}")


# ─────────────── 回归锁：universe.py 的两处写库不许用 YYYYMMDD ───────────────

def _stock_write_arg_names(src: str) -> list[tuple[str, list[str]]]:
    """用 **AST**（不是正则）找 `execute()` 里 SQL 含 `stocks` 的调用，取**参数变量名**。

    ⚠ 用 AST 而非 grep：注释里出现 `INSERT INTO stocks` 是常见的
      （本文件改完就多了一段说明性注释）⇒ 正则会把注释算成真调用。
    """
    tree = ast.parse(src)
    out = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        f = node.func
        if not (isinstance(f, ast.Attribute) and f.attr == "execute"):
            continue
        if not node.args:
            continue
        sql = node.args[0]
        if not (isinstance(sql, ast.Constant) and isinstance(sql.value, str)):
            continue
        if "stocks" not in sql.value:
            continue
        names: list[str] = []
        if len(node.args) > 1 and isinstance(node.args[1], ast.Tuple):
            for e in node.args[1].elts:
                if isinstance(e, ast.Name):
                    names.append(e.id)
                elif isinstance(e, ast.Constant):
                    names.append(repr(e.value))
                else:
                    names.append("<expr>")
        out.append((sql.value.strip().split("\n")[0][:70], names))
    return out


def test_universe_stock_writes_use_iso_not_yyyymmdd() -> None:
    """**回归锁**：写 `stocks` 的两处 `execute()` 不许把 `today_str` 当日期传。

    ⚠ 若有人回退成 `today_str` ⇒ 本断言立刻红。
    """
    src = UNIV.read_text(encoding="utf-8", errors="replace")
    writes = _stock_write_arg_names(src)
    # ⚠ 防空满足：找不到任何写库调用 ⇒ 提取器坏了，不是"没有"
    assert writes, "AST 没提取到任何写 stocks 的 execute() ⇒ 提取器坏了（不是『没有』）"

    offenders = [(sql, names) for sql, names in writes if "today_str" in names]
    assert not offenders, (
        "这些写 `stocks` 的调用传了 `today_str`（YYYYMMDD）⇒ DATE 列的 NUMERIC 亲和性"
        "会把它存成 INTEGER ⇒ `get_universe` 静默剔除/多收：\n"
        + "\n".join(f"  {s}  args={n}" for s, n in offenders)
        + "\n⇒ 改用 `today_iso`（`target_date.isoformat()`）。")

    # ⚠ 反向：ISO 变量**必须真的被用上**（否则"改成没传"也能过）
    assert any("today_iso" in names for _, names in writes), (
        "没有任何写库调用用 `today_iso` ⇒ 修法没落到写入侧（可能只是删掉了参数）")


def test_today_str_still_feeds_its_other_consumers() -> None:
    """⚠ **反向守卫**：`today_str` 的另外两个消费者必须**仍在**（防「半个修复」）。

    `fetch_universe(today_str)` 与 `_backfill_daily(..., today_str)` 要的就是 `YYYYMMDD`
    —— 若有人为了修本缺陷把 `today_str` 整个换成 ISO，会**打断这两个**。
    """
    src = UNIV.read_text(encoding="utf-8", errors="replace")
    assert "fetch_universe(today_str)" in src, (
        "`fetch_universe(today_str)` 不见了 ⇒ 有人把 today_str 整体改成了 ISO（会打断 API 调用）")
    assert "strftime(\"%Y%m%d\")" in src, (
        "`today_str` 的 YYYYMMDD 定义不见了 ⇒ 上面那个消费者拿不到正确格式")


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
