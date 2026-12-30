# -*- coding: utf-8 -*-
"""`rollback_300438.py` 的**幂等**回归锁（账本 `#64`）。

## 为什么有它 —— 原版的失效链（我读码复核，⛔ 未运行它）

`amount = sum(...) if trades else 19832.67` —— ⚠ **那个硬编码兜底之所以存在，
是因为脚本【自己已经把 trades 删了】**。于是：

| 第几次跑 | `trades` | `amount` | `DELETE` 命中 | 现金 |
|---|---|---|---|---|
| 第 1 次 | 有 | 从成交算 | 命中 | +amount ✓ |
| ⛔ 第 2 次 | **空** | **硬编码 19832.67** | **0 行** | **再 +19832.67** |

⇒ ⭐ **每手动重跑一次就凭空加一次钱**，而结尾 `print("✅ 回滚完成")` **无条件**执行
（`AUDIT_BRIEF.md` §6：判据恒真 —— 答不出它在什么输入下会不报成功）。

⚠⚠ **为什么不能用「生产库现金没变」来验**：那需要运行它 ⇒ **那是在写生产库**（⛔ 禁止）。
⇒ 本测试**自建一个同构的小库、放真行进去**，再断言「跑两次，现金只加一次」。

## 双向夹逼（缺一不可）

1. **dry-run 不动**：不加 `--apply` ⇒ 现金与行数**都不变**
2. **第一次删得准**：现金 `+amount`、持仓没了、违规订单/成交没了
3. ⭐ **第二次【必须不变量】**：再跑一次 `--apply` ⇒ 现金**与第一次之后完全相同**
   ⛔ **这一条是锁的核心** —— 它正是原版会红的地方
4. **缺成交时不猜**：订单还在但成交已缺、且没给 `--amount` ⇒ 拒跑（⛔ 不回到硬编码兜底）

⭐ **已知坏版本会红**：把幂等闸去掉 ⇒ 断言 3 立刻红（现金被加了第二次）。
"""
from __future__ import annotations

import importlib.util
import re
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
AMOUNT = 19832.67


def _load_mod():
    spec = importlib.util.spec_from_file_location("_rb", ROOT / "rollback_300438.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ⛔⛔ **2026-09-26 事故后加的闸（见 docs/incident-20260926-prod-write-by-selftest.md）**
# 我为验证本条，曾把【原版脚本】当"已知坏样本"跑 —— ⚠ 而**原版把库路径硬编码在函数体内**
# （`sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\\...")`）⇒ ⭐ monkeypatch `m.DB` **完全没生效** ⇒
# **脚本连上生产库并跑了 3 次，给 portfolio_2 凭空加了 59498.01。**
# ⇒ 所以本文件**在跑任何东西之前**先做这条【静态】断言：库路径必须走【变量】。
# ⭐ 静态 = 证明这闸有效也**不需要运行那个脚本**（我不会再拿它去碰真库）。
_HARDCODED = re.compile(r"""sqlite3\.connect\(\s*r?["']""")


def _assert_db_path_is_indirect(path):
    src = Path(path).read_text(encoding="utf-8")
    assert not _HARDCODED.search(src), (
        "⛔⛔ %s 把库路径【硬编码】进了 sqlite3.connect() ⇒ monkeypatch 模块常量**不会生效** "
        "⇒ 本测试会【打到生产库】。⛔ 先把它改成模块级 DB 常量再测。" % path)


def test_script_reads_db_through_a_variable():
    """⭐ 先测闸本身：它必须在【已知坏样本】上变红（⛔ 静态复现，不运行任何脚本）。

    ⚠⚠ **第一条版本我拿 `git show HEAD:` 当坏样本 —— 那是错的**：
    我把修复提交之后，`HEAD` **就变成好版本了** ⇒ 这条测试**随即变红**
    （⛔ 不是它抓到了缺陷，是【我的基线自己漂走了】）。
    ⇒ ✅ 改成**内嵌字面量**：⛔ 不依赖 git、⛔ 不会随提交漂移。
    """
    KNOWN_BAD = (
        '# 原版 rollback_300438.py 的写法（逐字，取自 git 历史）\n'
        'def main():\n'
        '    import sqlite3\n'
        '    c = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\\database\\market_data.db")\n'
    )
    assert _HARDCODED.search(KNOWN_BAD), \
        "⚠ 闸在【内嵌坏样本】上不红 ⇒ 它不承重，等于没守东西"
    with pytest.raises(AssertionError):
        _assert_db_path_is_indirect_text(KNOWN_BAD)

    # ✅ 正向那一半：当前版本必须【通过】（它走模块级 DB 常量）
    _assert_db_path_is_indirect(ROOT / "rollback_300438.py")


def _assert_db_path_is_indirect_text(src):
    assert not _HARDCODED.search(src), "硬编码路径"


@pytest.fixture()
def mod(tmp_path, monkeypatch):
    _assert_db_path_is_indirect(ROOT / "rollback_300438.py")   # ⛔ 跑之前先验，不通过就直接失败
    m = _load_mod()
    db = tmp_path / "t.db"
    c = sqlite3.connect(db)
    c.executescript("""
        CREATE TABLE sim_portfolios (id INTEGER PRIMARY KEY, name TEXT, cash REAL);
        CREATE TABLE sim_positions (id INTEGER PRIMARY KEY, portfolio_id INTEGER, symbol TEXT,
                                    total_qty INTEGER, available_qty INTEGER,
                                    avg_cost REAL, current_price REAL);
        CREATE TABLE sim_orders (id INTEGER PRIMARY KEY, symbol TEXT, direction TEXT,
                                 quantity INTEGER, status TEXT, placed_at TEXT);
        CREATE TABLE sim_trades (id INTEGER PRIMARY KEY, symbol TEXT, quantity INTEGER,
                                 amount REAL, executed_at TEXT);
    """)
    c.execute("INSERT INTO sim_portfolios VALUES (2,'portfolio_2',100000.0)")
    c.execute("INSERT INTO sim_positions VALUES (7,2,'300438',300,300,10.0,12.0)")
    c.execute("INSERT INTO sim_orders VALUES (11,'300438','BUY',300,'filled','2026-08-14T15:05:01')")
    c.execute("INSERT INTO sim_trades VALUES (21,'300438',300,?, '2026-08-14T15:05:02')", (AMOUNT,))
    # ⚠ 一条【不该被碰】的旁证行
    c.execute("INSERT INTO sim_orders VALUES (12,'600519','BUY',100,'pending','2026-09-01T10:00:00')")
    c.commit()
    c.close()
    monkeypatch.setattr(m, "DB", str(db))
    monkeypatch.delenv("FINAGENT_SCHEDULED", raising=False)
    # ⛔ 运行期再夹一道：patch 完必须真的指向临时库（⛔ 不能只信静态检查）
    assert str(m.DB) == str(db) and "FinAgentData" not in str(m.DB), \
        "⛔ 被测模块的 DB 仍指向生产路径 ⇒ 拒绝运行"
    m._db = str(db)
    return m


def _cash(mod):
    c = sqlite3.connect(mod._db)
    v = c.execute("SELECT cash FROM sim_portfolios WHERE name='portfolio_2'").fetchone()[0]
    c.close()
    return v


def _counts(mod):
    c = sqlite3.connect(mod._db)
    o = c.execute("SELECT COUNT(*) FROM sim_orders WHERE symbol='300438'").fetchone()[0]
    t = c.execute("SELECT COUNT(*) FROM sim_trades WHERE symbol='300438'").fetchone()[0]
    p = c.execute("SELECT COUNT(*) FROM sim_positions WHERE symbol='300438'").fetchone()[0]
    c.close()
    return o, t, p


def _run(mod, argv, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["rollback_300438.py"] + argv)
    return mod.main()


def test_dry_run_changes_nothing(mod, monkeypatch):
    """① 不加 --apply ⇒ 现金与行数都不许变。"""
    assert _run(mod, [], monkeypatch) == 0
    assert _cash(mod) == 100000.0, "⛔ dry-run 动了现金"
    assert _counts(mod) == (1, 1, 1), "⛔ dry-run 删了行"


def test_first_apply_rolls_back_once(mod, monkeypatch):
    """② 第一次 --apply ⇒ 现金 +amount，违规记录清空，旁证行原样。"""
    assert _run(mod, ["--apply"], monkeypatch) == 0
    assert _cash(mod) == pytest.approx(100000.0 + AMOUNT)
    assert _counts(mod) == (0, 0, 0)
    c = sqlite3.connect(mod._db)
    assert c.execute("SELECT COUNT(*) FROM sim_orders WHERE symbol='600519'").fetchone()[0] == 1, \
        "⛔ 旁证行（别的标的）被误删"
    c.close()


def test_second_apply_is_a_noop(mod, monkeypatch):
    """⭐③【本测试的核心】再跑一次 --apply ⇒ 现金必须【与第一次之后完全相同】。

    ⛔ 这一条就是原版会红的地方：它会再 +19832.67（硬编码兜底 + 无条件 UPDATE）。
    """
    _run(mod, ["--apply"], monkeypatch)
    after_first = _cash(mod)
    assert after_first == pytest.approx(100000.0 + AMOUNT)

    _run(mod, ["--apply"], monkeypatch)
    assert _cash(mod) == after_first, \
        "⛔⛔ 第二次运行又加了钱（%.4f → %.4f）—— 这正是 #64 的脚枪形态" % (
            after_first, _cash(mod))
    assert _cash(mod) == pytest.approx(100000.0 + AMOUNT), "现金被加了不止一次"
    assert _counts(mod) == (0, 0, 0)


def test_third_and_fourth_also_noop(mod, monkeypatch):
    """③b 幂等必须【单调稳定】，不是「只有第二次恰好为 0」。"""
    _run(mod, ["--apply"], monkeypatch)
    base = _cash(mod)
    for i in range(3):
        _run(mod, ["--apply"], monkeypatch)
        assert _cash(mod) == base, "第 %d 次重跑改了现金" % (i + 2)


def test_refuses_to_guess_amount(mod, monkeypatch):
    """④ 成交已缺、订单还在、没给 --amount ⇒ 必须拒跑（⛔ 不回到硬编码兜底）。"""
    c = sqlite3.connect(mod._db)
    c.execute("DELETE FROM sim_trades WHERE symbol='300438'")
    c.commit()
    c.close()
    with pytest.raises(SystemExit):
        _run(mod, ["--apply"], monkeypatch)
    assert _cash(mod) == 100000.0, "⛔ 被拒的那次竟然动了现金"


def test_explicit_amount_is_honoured(mod, monkeypatch):
    """④b 显式给 --amount 才允许（且金额用人的，不是脚本猜的）。"""
    c = sqlite3.connect(mod._db)
    c.execute("DELETE FROM sim_trades WHERE symbol='300438'")
    c.commit()
    c.close()
    assert _run(mod, ["--apply", "--amount", "1234.5"], monkeypatch) == 0
    assert _cash(mod) == pytest.approx(100000.0 + 1234.5)


def test_scheduled_gate_still_blocks(mod, monkeypatch):
    """⑤ 原有的 FINAGENT_SCHEDULED 闸必须保留。"""
    monkeypatch.setenv("FINAGENT_SCHEDULED", "1")
    with pytest.raises(SystemExit):
        _run(mod, ["--apply"], monkeypatch)
    assert _cash(mod) == 100000.0
