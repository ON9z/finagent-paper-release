# -*- coding: utf-8 -*-
r"""⭐ 闸：`_ledger_edit.py insert-row` 的格数判据，必须拿【该表的分隔行】当权威 —— ⛔ 不是锚点行。

## 为什么有它（账本 `A99` 的残端）

⭐ 同侪的工具 `scripts/_check_ledger_row.py` 的 docstring **逐字点名了自己的缺口**：
> 「⚠ 本工具是**手动**的（⛔ 不在 `pre-commit` 里）⇒ ⭐ **它没有任何机制强制这一点**」

⚠ 而**制造那些行的**正是 `_ledger_edit.py` —— 它当时 **0 处**引用那份工具
⇒ ⭐ 那句话**不在任何通路上**（本仓明训：**一条存在但不在自动通路上的断言 = 不存在**）。

## ⚠⚠ 合并时当场抓到的一处【假红炸穿】（⚠ 这是本文件最该被记住的一件）

`table_width_of` 返回的是**同侪的 `_cells()` 口径**（`strip("|")` ⇒ `| a | b |` = **2**），
而 `_ledger_edit.py` 原来用的是 `line.split("|")`（**4**）⇒ ⭐ **实测差 2（3 vs 5）**。
⛔ 若直接把两个数比大小 ⇒ **每一次 insert 都会假红**。
⇒ ⭐ 本文件的方向一（已知好）就是钉住这件事：**宽度两侧必须同尺**。

## ⚠⚠ 方向二（重量爆炸半径时当场看见的）

锚点若是【**表头行**】—— 它自己的分隔行**在它下面** ⇒ `table_width_of` 往回找会取到
**上一张表** ⇒ ⛔ 假红。⭐ 实测（2026-09-30）：账本 **138 张表 / 925 数据行**里，
「数据行宽 ≠ 本表宽」= **0** ⇒ 对数据行锚点零假红；⚠ 表头行是**另一类**，必须单独放行
（准则 18：照「见过的那一次」造的守卫是**单向**的）。

⚠ 只读 + 只在 `tmp_path` 上写，⛔ 不碰真账本、⛔ 不碰生产库。
"""
from __future__ import annotations

import argparse
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import _ledger_edit as LE  # noqa: E402

# ── 喂靶账本（⭐ 合成，⛔ 不是真账本）────────────────────────────────────────
GOOD = "\n".join([
    "# 喂靶账本（临时）",
    "",
    "| **T1** | 喂靶 | ⏳ 开 |",
    "| --- | --- | --- |",
    "| **T2** | 锚点 | ⏳ 开 |",
    "",
])
# ⚠ 锚点行【自己】就是坏的：4 格，而本表分隔行声明 3 格
BAD_ANCHOR = "\n".join([
    "# 喂靶账本（临时）",
    "",
    "| **T1** | 喂靶 | ⏳ 开 |",
    "| --- | --- | --- |",
    "| **T2** | 锚点 | 多了一格 | ⏳ 开 |",
    "",
])
# ⚠ 整张表【没有分隔行】⇒ 权威宽度判不了（⛔ 不是「没问题」）
NO_SEP = "\n".join([
    "# 喂靶账本（临时）",
    "",
    "| **T2** | 锚点 | ⏳ 开 |",
    "",
])
ROW3 = "| **T9** | 新条 | ⏳ 开 |"
ROW4 = "| **T9** | 新条 | 喂靶 | ⏳ 开 |"


def _run(tmp_path, ledger_text, row, after, monkeypatch, capsys=None):
    """⭐ 走**真的** `cmd_insert_row`（⛔ 不是只测那个 helper）。"""
    led = tmp_path / "ledger.md"
    led.write_text(ledger_text, encoding="utf-8")
    txt = tmp_path / "row.md"
    txt.write_text(row, encoding="utf-8")
    monkeypatch.setattr(LE, "LEDGER", led)
    a = argparse.Namespace(text_file=str(txt), after=after, expect=None,
                           object=None, allow_duplicate=False)
    try:
        rc = LE.cmd_insert_row(a)
    finally:
        monkeypatch.undo()
    return rc, led.read_text(encoding="utf-8")


# ── 方向一（已知好）：⭐ 必须**真的写进去** ──────────────────────────────────
def test_good_data_row_anchor_is_accepted_and_written(tmp_path, monkeypatch):
    rc, after_text = _run(tmp_path, GOOD, ROW3, "| **T2**", monkeypatch)
    assert rc == 0
    assert "**T9**" in after_text, "⛔ 没写进去 ⇒ 捕获的 rc 是假的"
    # ⚠ 两侧同尺：本表 3 格 ⇒ 新行也 3 格，⛔ 不是 5
    assert len(LE.CR._cells("| **T2** | 锚点 | ⏳ 开 |")) == 3
    assert len(LE.CR._cells(ROW3)) == 3


# ── 方向二（已知坏）：⭐ 锚点行自己坏 ⇒ 必须红 ───────────────────────────────
def test_bad_anchor_row_fires(tmp_path, monkeypatch):
    with pytest.raises(SystemExit) as ei:
        _run(tmp_path, BAD_ANCHOR, ROW4, "| **T2**", monkeypatch)
    msg = str(ei.value)
    assert "锚点行自己就是坏的" in msg, "⛔ 换了个理由红 ⇒ 拦的不是那一类\n" + msg
    assert "分隔行" in msg


# ── 方向三：表头行锚点 ⛔ 不许假红 ──────────────────────────────────────────
def test_header_row_anchor_is_not_a_false_red(tmp_path, monkeypatch, capsys):
    rc, txt = _run(tmp_path, GOOD, ROW3, "| **T1**", monkeypatch)
    out = capsys.readouterr().out
    assert rc == 0, "⛔ 表头行锚点被误拦 ⇒ 这是个单向守卫"
    assert "表头行" in out and "代理" in out, "⛔ 放行了却没出声（静默降级）"
    assert "**T9**" in txt


# ── 方向四：判不了 ⇒ ⚠ 出声 + 退回代理，⛔ 不写成「没问题」 ──────────────────
def test_undecidable_width_warns_does_not_claim_ok(tmp_path, monkeypatch, capsys):
    rc, txt = _run(tmp_path, NO_SEP, ROW3, "| **T2**", monkeypatch)
    out = capsys.readouterr().out
    assert rc == 0
    assert "判不了" in out and "不等于" in out, "⛔ 把判不了写成通过 ⇒ 正是本仓最忌的那件事"
    assert "**T9**" in txt


# ── 方向五（入口条件）：⛔ 读不到同侪工具 ⇒ 必须**拒绝执行**，⛔ 不静默降级 ──
def test_entry_condition_peer_tool_missing_refuses(tmp_path, monkeypatch):
    monkeypatch.setattr(LE, "ROOT", tmp_path)   # ⚠ 那里没有 scripts/_check_ledger_row.py
    with pytest.raises(SystemExit) as ei:
        LE._load_cr()
    monkeypatch.undo()
    assert "拒绝执行" in str(ei.value), "⛔ 入口条件不成立时它没红 ⇒ 「没跑」被当成「通过」"


# ── 校准：⛔ 防我把「同尺」这件事改回去（判据坏了下面全绿也没意义）──────────
def test_caliber_is_the_peer_one_not_raw_split():
    line = "| --- | --- | --- |"
    assert len(LE.CR._cells(line)) == 3, "⛔ 同侪口径变了 ⇒ 上面所有断言的前提没了"
    assert len(line.split("|")) == 5, "⚠ 本文件假定差 2；若这句红 ⇒ 请重量爆炸半径"
