# -*- coding: utf-8 -*-
"""「随机探索」的**池子必须真的是全宇宙**（⚠ 新立项 2026-09-27，⚠ 账本里原【零命中】）。

## 缺陷（⚠ 一个自称「疫苗」的机制，只覆盖 5.8%）

`src/agent/trading_daemon.py` 的「Random exploration（机制5）」原来这样取池：

    SELECT code FROM stocks LIMIT 500        # ⚠ 无 ORDER BY

⚠ SQLite 无 `ORDER BY` 时按 **rowid 顺序**返回 ⇒ ⭐ **每次拿到的都是同一批 500 只**
⇒ 而 `dual_portfolio.random_exploration_signal` 的 docstring 逐字自称
⭐ **「This is the 'vaccine' against over-fitting.」**
⇒ ⚠ **疫苗的池子只覆盖 500 / 8617 ≈ 5.8%** ⇒ ⭐ **94.2% 的宇宙是盲区** —— ⛔ **而它「每一秒都看起来在工作」**。

⭐ 实测（2026-09-27，只读，⛔ 非推断）：`stocks` 全量 **8617** · 原池 **500** ·
⭐ **无 `ORDER BY` 时两次 `LIMIT 10` 取到的是同样 10 只（True）**。

⚠ 同块另两处（一并修）：连接**无 `timeout`** · `except Exception: pass` **裸静默**（⭐ 同 `#131` 形状）。

## 判据

> **凡「随机取样」的 SQL，⛔ 不许用「无 `ORDER BY` 的 `LIMIT`」当随机** —— ⭐ 那是**固定序**，不是随机。
> ⭐ **正解**：**传全量给 `random.choice`**（⛔ 不是在 SQL 里再抽一次 —— ⚠ 那会把随机分两段、
>   且让【池子大小】隐式决定中签概率）。
"""
import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "agent" / "trading_daemon.py"


def _src() -> str:
    return SRC.read_text(encoding="utf-8")


def _block_lines():
    """`(首行, 末行)` —— 「Random exploration」那块的行区间。

    ⛔ **不要 `ast.parse(截出来的片段)`** —— 片段从注释中间截起 ⇒ **SyntaxError**，
    而那个红**看起来像"代码坏了"**（⚠ 我第一次就是这么误读的）。
    ✅ 正解：**解析整文件**，再**按行号**过滤。
    """
    lines = _src().split("\n")
    start = next(i for i, l in enumerate(lines, 1) if "Random exploration" in l)
    end = start
    for i in range(start, min(start + 60, len(lines))):
        if lines[i - 1].strip().startswith("except") and "e" in lines[i - 1]:
            end = i
            break
    return start, end


def _block_sql():
    """该区间内所有【SQL 字符串常量】。"""
    a, b = _block_lines()
    tree = ast.parse(_src())                    # ⭐ 整文件
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) \
                and a <= getattr(n, "lineno", -1) <= b \
                and re.search(r"\bFROM\s+stocks\b", n.value, re.I):
            out.append((n.lineno, n.value))
    return out


def test_exploration_pool_query_has_no_bare_limit():
    """⭐ 核心：取池那条 SQL **⛔ 不许有裸 `LIMIT`**（⚠ 无 `ORDER BY` 的 LIMIT = 固定序）。"""
    stmts = _block_sql()
    assert stmts, "⛔ 找不到取池那条 SQL —— 结构变了，请更新本测试"
    for ln, q in stmts:
        if re.search(r"\bLIMIT\b", q, re.I):
            assert re.search(r"\bORDER\s+BY\b", q, re.I), (
                "⛔ %d 行的取池 SQL 用了【无 ORDER BY 的 LIMIT】⇒ 固定序、⛔ 不是随机: %r" % (ln, q))


def test_exploration_failure_is_not_silent():
    """⚠ 反向：`except` ⛔ 不许是裸 `pass`（⭐ 同 `#131`：失败与「本来就没信号」不可区分）。"""
    lines = _src().split("\n")
    a, b = _block_lines()
    blk = "\n".join(lines[a - 1:b])
    assert re.search(r"except\s+Exception\s+as\s+\w+", blk), \
        "⛔ 这块的 except 没有捕获异常对象 ⇒ 无法留痕"
    assert not re.search(r"except\s+Exception\s*:\s*\n\s*pass", blk), \
        "⛔ 仍是裸 pass（静默）"


def test_exploration_connection_sets_timeout():
    """⚠ 同族的第三处：那段内联 sqlite 连接必须能等锁。

    ⚠ 模式**⛔ 不要写 `connect\\([^)]*timeout=`** —— 路径里的 `get_data_dir()` 自带一个 `)`
    ⇒ `[^)]*` 会停在那儿 ⇒ **匹配不到**（⚠ 我第一版就栽在这，而它报的是"连接没设 timeout" ⇒ **看起来像代码错**）。
    """
    lines = _src().split("\n")
    a, b = _block_lines()
    blk = "\n".join(lines[a - 1:b])
    assert re.search(r"connect\(.*?timeout\s*=", blk, re.S), "⛔ 连接没设 timeout"


def test_the_measured_blind_spot_is_real():
    """⭐ **自证**：拿「无 ORDER BY 的 LIMIT」当随机的错法，用真实库量一遍 ⇒ 必须暴露固定序。

    ⚠ 只读（`mode=ro`）· ⚠ 取不到库就跳过（⛔ 不让本测试成为「必须连生产库」）。
    """
    import sqlite3
    db = Path(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
    if not db.exists():
        import pytest
        pytest.skip("无生产库（⚠ 本测试是自证用，不是必跑项）")
    con = sqlite3.connect("file:%s?mode=ro" % db.as_posix(), uri=True)
    try:
        n = con.execute("SELECT COUNT(*) FROM stocks").fetchone()[0]
        a = [r[0] for r in con.execute("SELECT code FROM stocks LIMIT 10").fetchall()]
        b = [r[0] for r in con.execute("SELECT code FROM stocks LIMIT 10").fetchall()]
        assert a == b, "⚠ 居然不是固定序？那本条的定性要重核"
        assert n > 10 * len(a), "⚠ 库太小，本自证无意义"
    finally:
        con.close()
