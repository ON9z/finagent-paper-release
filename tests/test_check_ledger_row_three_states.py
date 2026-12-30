# -*- coding: utf-8 -*-
r"""`scripts/_check_ledger_row.py` 的**三态**判据（账本 `A100`，同侪先报的假红）。

## 治什么

⚠ 原版把期望格数**写死在常量 `4`**，判据 = `n != 4`。⭐ 而实测（2026-09-26）：
· 账本的表格**有多种宽度**（按分隔行：`{2:21, 3:76, 4:34, 5:6, 7:1}`）⇒ ⚠ **约 72% 的行不是 4 格**
  ⇒ ⛔ 对它们**一律假红**（同侪报的那半）；
· ⚠⚠ **更坏的另一半**：⭐ **判据只看格数，而格数可以恰好不变** ——
  `| A | B|C | D |`（4 格 + 1 个裸 `|`）⇒ **n 仍是 4** ⇒ ⛔ **漏报**，
  ⭐ 而那正是这个工具**存在的理由**（⚠ 它自己的 docstring 就警告「碎片**恰好**就是真状态格 ⇒ 看起来对」）。

## ⛔⛔ 本文件把 KNOWN LIMIT **断言成测试**（⚠ 不是假装能抓）

⭐ 「内容**中间**的裸 `|` 若恰好保持格数」⇒ **工具看不见**。⚠ 这一条**写成断言**，
所以将来若有人「修」成看起来能抓的样子（⚠ 例如误报「一定有问题」），本文件会红。
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

import pytest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
_SRC = _ROOT / "scripts" / "_check_ledger_row.py"


def _load():
    spec = importlib.util.spec_from_file_location("clr_test", _SRC)
    m = importlib.util.module_from_spec(spec)
    sys.modules["clr_test"] = m
    spec.loader.exec_module(m)
    return m


# 一条【合法】的 3 格行 / 4 格行（⚠ 内容里没有裸竖线）
ROW3 = "| **1** | **D1 模型** | ⭐ 选 B（本地 qwen2.5-3b GGUF）|"
ROW4 = "| **A100** | 描述 | ⭐ 意见 | ⏳ 待办 |"


# ── ① ⭐ 假红已修：合法的 3 格行，只要给对宽度就通过 ─────────────────────
def test_legit_three_cell_row_passes_when_width_is_given():
    m = _load()
    assert m.check(ROW3, 3) == m.EXIT_OK, "⛔ 合法 3 格行仍被报红 ⇒ A100 的假红没修好"


def test_the_old_hardcoded_four_would_have_red_flagged_it():
    """⭐ **自证**（准则 10）：证明「写死 4」**确实**是本条假红的成因。

    ⚠ 老判据逐字 = `n != 4`。⭐ 拿它喂**同一条**合法 3 格行 ⇒ 必须红 ⇒ 证明修复真的改变了行为。
    """
    m = _load()
    n = len(m._cells(ROW3))
    assert n == 3, "⚠ 前提不成立：这条夹具不是 3 格"
    assert (n != 4) is True, "⚠ 老判据对它**不**报红 ⇒ 本条的成因说明要重写"
    assert m.check(ROW3, 4) == m.EXIT_MISMATCH, "⚠ 给错宽度时它应当红（⚠ 那是用的人给错了，不是它自己猜）"


# ── ② ⭐⭐ 「判不了」必须是独立的一态（⛔ 不是通过）────────────────────────
def test_unknown_width_is_undecidable_not_success():
    """⛔⛔ **本仓最忌的形状**：把「我不知道」说成「没问题」。

    ⚠ 原版只有 0/1 ⇒ 而它**永远**拿 4 去比 ⇒ 「判不了」这件事**根本表达不出来**。
    """
    m = _load()
    rc = m.check(ROW3)                       # ⚠ 不给 expect、不给 ledger
    assert rc == m.EXIT_UNDECIDABLE, "⛔ 判不了却返回 %r ⇒ 与「通过」不可区分" % rc
    assert rc != m.EXIT_OK, "⛔ 返回 0 = 把「判不了」说成了「通过」"
    assert rc != m.EXIT_MISMATCH, "⚠ 也不该混成「不符」—— 三态必须可分辨"
    assert len({m.EXIT_OK, m.EXIT_MISMATCH, m.EXIT_UNDECIDABLE}) == 3


# ── ③ ⭐ 两个方向分开报（多格 ≠ 少格）──────────────────────────────────
def test_more_cells_and_fewer_cells_are_reported_differently(capsys):
    m = _load()
    m.check("| A | B|C | D | E |", 4)          # 多格
    out_more = capsys.readouterr().out
    m.check("| A | B | C |", 4)                # 少格
    out_less = capsys.readouterr().out
    assert "多格" in out_more, "⚠ 多格没被单独报出来：%r" % out_more[-200:]
    assert "少格" in out_less, "⚠ 少格没被单独报出来：%r" % out_less[-200:]
    assert "裸 `|`" in out_more, "⚠ 多格那条没说清疑似成因"


# ── ④ ⭐ 从账本推宽度（⭐ 推荐用法）────────────────────────────────────
def test_table_width_derived_from_the_ledger_separator_row(tmp_path):
    m = _load()
    led = tmp_path / "l.md"
    led.write_text("# 表 A\n\n| a | b | c |\n|---|---|---|\n| 1 | 2 | 3 |\n\n"
                   "# 表 B\n\n| a | b | c | d |\n|---|---|---|---|\n| 1 | 2 | 3 | 4 |\n",
                   encoding="utf-8")
    t = led.read_text(encoding="utf-8")
    assert m.table_width_of(t, "| 1 | 2 | 3 |") == 3
    assert m.table_width_of(t, "| 1 | 2 | 3 | 4 |") == 4
    assert m.table_width_of(t, "| 不存在 |") is None, "⚠ 找不到时应返回 None（⛔ 不是猜一个数）"


def test_derived_width_makes_a_real_ledger_row_decidable():
    """⭐ 端到端：拿**真账本**里一条 3 格行 + 真账本，推宽度 ⇒ 必须判成通过。"""
    m = _load()
    led = _ROOT / "docs" / "backlog-master-20260917.md"
    if not led.is_file():
        pytest.skip("账本不在")
    line = next((l for l in led.read_text(encoding="utf-8").split("\n")
                 if l.startswith("| **") and len(m._cells(l)) == 3), None)
    assert line, "⚠ 账本里找不到 3 格行 ⇒ 夹具前提不成立"
    w = m.table_width_of(led.read_text(encoding="utf-8"), line.strip()[:40])
    assert w == 3, "⚠ 推出来的宽度不是 3：%r" % w
    assert m.check(line + "\n", w) == m.EXIT_OK


# ── ⑤ ⭐⭐ KNOWN LIMIT：**断言它抓不到**（⛔ 不是假装能抓）──────────────────
def test_the_count_preserving_bare_pipe_is_a_KNOWN_LIMIT():
    """⛔⛔ **本条故意断言「它看不见」** —— ⚠ 若将来有人把它「修」成会报，这里会红。

    ⚠ 理由：`| A | B|C | D |`（4 格 + 中间一个裸 `|`）的**格数仍是 4**
    ⇒ ⭐ **任何「数格数」的判据都分不出它与 `| A | B | C | D |`**。
    ⭐ 要真判它需要**与已知正确的参照比对**（或语义解析）⇒ ⛔ 不在本工具的能力里。
    """
    m = _load()
    dirty = "| A | B|C | D |"
    clean = "| A | B | C | D |"
    assert len(m._cells(dirty)) == len(m._cells(clean)) == 4, "⚠ 前提变了：格数不再相同"
    assert m.check(dirty, 4) == m.EXIT_OK, (
        "⚠ 本工具**应当**看不见它（KNOWN LIMIT）—— ⚠ 若它现在能报，⭐ 说明判据变了，"
        "请把这条测试与 docstring 的 KNOWN LIMIT 一起改，⛔ 别只改一边")
    # ⭐ 但它**必须**在通过的输出里提醒这个限度（⛔ 不让读者以为「通过 = 一定干净」）
    import io, contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        m.check(clean, 4)
    assert "KNOWN LIMIT" in buf.getvalue(), (
        "⛔ 通过时没提醒 KNOWN LIMIT ⇒ 读者会以为「通过 = 干净」")
