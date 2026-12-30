# -*- coding: utf-8 -*-
"""#97 守卫: 融券余额**不许用 0.0 冒充「不知道」**。

## 背景

东财 `RPTA_RZRQ_LSHJ` **没有融券字段**。`margin_fetcher.py:69` 原来写
`short_balance: 0.0  # 无融券, 用 0 占位` —— 把「源没给」写成了「是零」。
后果（实库实测）: 09-02~09-15 连续 10 天 `short_balance=0.0` / `total_balance=NULL`,
融券余额被伪造成崩塌到 0；更坏的是 `0.0` 让下游 `is None` 守卫**全部失效**
（守卫以为拿到了真实数据 —— 这正是「伪造值比缺值更毒」的含义）。

## ⚠ 本条在总账里的状态需要订正

总账 §③「已修分类订正」把 #97 列为「✅ **完全修复**（有回归测试）」，
但**全仓 `tests/` 里零处引用 `short_balance`**（2026-09-20 实测 `grep -rln`）。
⇒ 代码与数据两处根因**确实修了**，**回归测试不存在**。本文件补上缺的那一半。

## 三层

  L1 **解析层**: 东财源没有融券字段 ⇒ 必须产出 `None`, **不许** 0.0
  L2 **写入层**: 列清单不许「静默省略」列（省略 = 读者分不清「源没有」和「忘了写」）
  L3 **数据层**: 跨字段不变式 `融券=0 而 总额≠融资额` 是**自相矛盾** ⇒ 零基线, 非零即 FAIL
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

DB = "<EXCLUDED_DATA_ROOT>/database/market_data.db"
SRC = ROOT / "src" / "data" / "margin_fetcher.py"


# ── L1: 解析层 —— 源没有的字段必须是 None ──────────────────────────────────

def test_fetcher_does_not_hardcode_zero_for_short_balance():
    """`margin_fetcher` 源码里**不许**再出现 `short_balance` 被写成 0 字面量。

    ⚠ 守的是**类别**（」没字段 ⇒ 不要编数」），所以用 AST 找 `short_balance: 0.0`
      这种常量赋值, 而不是 grep 字符串 —— grep 会被注释/日志里的字面量误伤。
    """
    import ast

    tree = ast.parse(SRC.read_text(encoding="utf-8"))
    offenders = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            for k, v in zip(node.keys, node.values):
                if isinstance(k, ast.Constant) and k.value == "short_balance":
                    if isinstance(v, ast.Constant) and v.value == 0:
                        offenders.append(node.lineno)
    assert not offenders, (
        f"margin_fetcher.py 第 {offenders} 行仍把 short_balance 写成常量 0 "
        f"—— 「未知」被伪造成「是零」，下游 `is None` 守卫会全部失效")


def test_fetcher_declares_short_balance_none():
    """正向断言: 东财源路径必须**显式**写 `short_balance: None`。"""
    import ast

    tree = ast.parse(SRC.read_text(encoding="utf-8"))
    found = False
    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            for k, v in zip(node.keys, node.values):
                if (isinstance(k, ast.Constant) and k.value == "short_balance"
                        and isinstance(v, ast.Constant) and v.value is None):
                    found = True
    assert found, "东财路径没有显式把 short_balance 写成 None(未知) ⇒ #97 的根因修复丢了"


# ── L2: 写入层 —— 列清单不许静默省略 ───────────────────────────────────────

def test_store_to_db_column_list_is_explicit_about_total_balance():
    """`store_to_db` 的 INSERT 若省略 `total_balance`, 必须在**同一处**说明为什么。

    `margin_trading.total_balance` 是表里真实存在的列。INSERT 只列 4 列时它落到 NULL ——
    这本身可以是对的（东财源确实给不出），但**不能是静默的**: 读者要能分清
    「源没有这个字段」与「写的时候忘了」。
    """
    src = SRC.read_text(encoding="utf-8")
    i = src.find("INSERT OR IGNORE INTO margin_trading")
    assert i != -1, "找不到 store_to_db 的 INSERT（结构变了，请更新本守卫）"
    block = src[max(0, i - 900):i + 300]
    assert "total_balance" in block, (
        "INSERT 列清单省略了 total_balance, 而附近没有任何说明 —— "
        "「源给不出」与「忘了写」对读者不可区分")


# ── L3: 数据层 —— 跨字段不变式（零基线） ───────────────────────────────────

# 融券余额 = 0 而 两融总额 ≠ 融资余额 ⇒ 自相矛盾（总额 = 融资 + 融券）。
# 实测基线（2026-09-20, 全表 2,602 行）: **0** ⇒ 可当硬不变式。
CONTRADICTION_SQL = """
    SELECT COUNT(*) FROM margin_trading
     WHERE short_balance = 0.0
       AND total_balance IS NOT NULL AND margin_balance IS NOT NULL
       AND ABS(total_balance - margin_balance) > 1.0
"""


def _ro_conn():
    if not Path(DB).exists():
        pytest.skip(f"生产库不在本机: {DB}")
    try:
        return sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    except sqlite3.Error:
        pytest.skip("生产库打不开(只读)")


def test_contradiction_query_catches_the_fabrication():
    """自证: 种一个 `融券=0 但总额≠融资` 的行, 查询必须抓到。"""
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE margin_trading "
                "(date TEXT, margin_balance REAL, short_balance REAL, total_balance REAL)")
    con.executemany("INSERT INTO margin_trading VALUES (?,?,?,?)", [
        ("2026-09-10", 2.96e12, 0.0, 2.99e12),   # 融券=0 但总额≠融资 ⇒ 矛盾, 必须抓
        ("2026-09-11", 2.96e12, 2.96e10, 2.99e12),  # 正常
        ("2026-09-12", 2.96e12, None, None),        # 未知 ⇒ 不抓（不是伪造）
    ])
    assert con.execute(CONTRADICTION_SQL).fetchone()[0] == 1
    con.close()


def test_production_margin_has_no_fabricated_zero():
    """生产库: `short_balance = 0.0` 一行都不该有（实测基线 0）。

    负值也不该有 —— 融券余额不可能为负。
    """
    con = _ro_conn()
    try:
        n_zero = con.execute(
            "SELECT COUNT(*) FROM margin_trading WHERE short_balance = 0.0").fetchone()[0]
        n_neg = con.execute(
            "SELECT COUNT(*) FROM margin_trading WHERE short_balance < 0").fetchone()[0]
        n_contra = con.execute(CONTRADICTION_SQL).fetchone()[0]
        total = con.execute("SELECT COUNT(*) FROM margin_trading").fetchone()[0]
    finally:
        con.close()
    assert n_neg == 0, f"融券余额出现负值 {n_neg} 行"
    assert n_contra == 0, (
        f"{n_contra} 行自相矛盾(融券=0 而总额≠融资额) —— 疑似又出现伪造 0.0")
    assert n_zero == 0, (
        f"short_balance=0.0 有 {n_zero} 行 / 全表 {total} 行 —— "
        f"「不知道」又被写成了「是零」；下游 `is None` 守卫会因此失效")
