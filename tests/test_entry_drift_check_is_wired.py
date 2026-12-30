# -*- coding: utf-8 -*-
r"""⭐ 闸：总账「入口漂移检查器」(`scripts/entry_drift_check.py`) 必须**真的会红**、**真的接线**。

## 它盯的病（账本 `A39` 修法 ①，该行自陈的**推荐**方案）

> 「🔴🔴 **总账入口是【文档首版时的快照】—— 文档后来长了，入口没长**」

## ⚠ 本文件里最该被记住的一条：**「取错格」的回归锁**

⚠ 本器**第一次跑就中了**：它的 `_ROW` 正则已经用 `(.*)\|\s*$` **吃掉了尾竖线**，
   而 `rows()` 里照抄了本仓别处「**含**尾竖线」的口径 `cells[-2]` ⇒ ⭐ 取到的是**中间格**
   ⇒ 症状 = **每一行都「声明 0」**，⚠ **而 `MIN_ROWS` 那道下界断言照样过**
   （它只数**行数**，不校**格对不对**）。
⇒ ⭐ `test_middle_cell_token_is_not_counted` 就是给这一个形状上的锁：
   **记号写在中间格 ⇒ ⛔ 不许被算成声明数**。

⚠ 只读；⛔ 不写账本、⛔ 不碰生产库。全部用 `tmp_path` 上的合成账本。
"""
from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import entry_drift_check as E  # noqa: E402


def _mk(tmp_path, rows: str, docs: dict):
    """造一份合成账本 + 合成文档。`rows` = 表格行文本。"""
    led = tmp_path / "ledger.md"
    led.write_text("# 喂靶账本\n\n| 文档 | 是什么 | 待裁项 |\n|---|---|---|\n" + rows, encoding="utf-8")
    for rel, body in docs.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    return led.read_text(encoding="utf-8")


DOC3 = "待裁 A\n\n待办 B\n\n未核 C\n"          # 3 处标记


# ── 方向一（已知好）：声明数 ≥ 标记数 ⇒ 判 ok ⛔ 不许假红 ─────────────────────
def test_ok_row_is_not_flagged(tmp_path):
    txt = _mk(tmp_path,
              "| `docs/a.md` | 说明 | **X1**（甲）· **X2**（乙）· **X3**（丙） |\n",
              {"docs/a.md": DOC3})
    r = [x for x in E.analyze(txt, tmp_path) if x["path"] == "docs/a.md"][0]
    assert r["state"] == "ok", (
        "⛔ 声明 3 == 标记 3 却判成 %r ⇒ ⚠ 双向判据把【相等】也判成漂移了" % r["state"])


# ── 方向二（已知坏）：声明数 < 标记数 ⇒ 必须判 behind（= A39 的病）───────────
def test_behind_row_is_flagged(tmp_path):
    txt = _mk(tmp_path,
              "| `docs/a.md` | 说明 | **X1**（甲） |\n",
              {"docs/a.md": DOC3})
    r = [x for x in E.analyze(txt, tmp_path) if x["path"] == "docs/a.md"][0]
    assert r["state"] == "behind", "⛔ 声明 1 < 标记 3 却没红 ⇒ 抓不到 A39 那个病"
    assert r["declared"] == 1 and r["n_marks"] == 3


# ── ⭐⭐ 回归锁：记号在【中间格】⛔ 不许被算进声明数（= 我实测中的那个 bug）───
def test_middle_cell_token_is_not_counted(tmp_path):
    # ⚠ 这一行的【中间格】里写着两个 X 记号，末格是指针散文 ⇒ 声明数必须是 0
    txt = _mk(tmp_path,
              "| `docs/a.md` | 这里有 **X7** 和 **X8** 两个记号 | 见本文件 :3721「死任务普查」 |\n",
              {"docs/a.md": DOC3})
    r = [x for x in E.analyze(txt, tmp_path) if x["path"] == "docs/a.md"][0]
    assert r["declared"] == 0, (
        "⛔ 中间格的记号被算成了声明数 ⇒ ⭐ 这正是本器第一次跑时中的那个「取错格」bug"
        "（正则吃掉了尾竖线而 rows() 照抄了含尾竖线的 [-2] 口径）")
    assert r["state"] == "pointer"


# ── ⭐⭐ 方向五：**放松**方向（声明 > 标记）⛔ 不许落进 ok ────────────────────
def test_ahead_row_is_flagged_not_silently_ok(tmp_path):
    """⭐⭐ 这一条是**审计预登记**的落地约束（`AUDIT-S2` 的 D9 逐字）：

    > 「它自荐的 ① …… 在**放松**方向会失明（**条目被挂上又关掉时计数仍不变**）
    >   ⇒ 若将来落地，该判据须**双向**（准则 05）」

    ⚠ 我第一版**只做了 `declared < actual` 一个方向**，`declared > actual` 直接落进 `ok`
      ⇒ ⭐ **正是它预警的那个盲区**。本测试把它钉住。
    """
    # 声明 3 项，而文档里只剩 1 处标记 ⇒ 入口多列了（条目已被关掉）
    txt = _mk(tmp_path,
              "| `docs/a.md` | 说明 | **X1**（甲）· **X2**（乙）· **X3**（丙） |\n",
              {"docs/a.md": "待裁 A\n"})
    r = [x for x in E.analyze(txt, tmp_path) if x["path"] == "docs/a.md"][0]
    assert r["state"] == "ahead", (
        "⛔ 声明 3 > 标记 1 却落进了 %r ⇒ ⭐ 单向判据，对【放松】方向失明（准则 05）" % r["state"])
    assert r["declared"] == 3 and r["n_marks"] == 1


# ── 方向三（入口条件）：⛔ 解析塌了必须有第三态，⛔ 不许读成「没有漂移」───────
def test_entry_condition_floor_fires(tmp_path, monkeypatch):
    """⭐ 下界：入口行解析不出来 ⇒ `main()` 必须回 3（⚠ ⛔ 不是 0）。"""
    led = tmp_path / "ledger.md"
    led.write_text("# 空账本\n\n没有表格\n", encoding="utf-8")
    monkeypatch.setattr(E, "LEDGER", led)
    monkeypatch.setattr(E, "DOCS_ROOT", tmp_path)
    rc = E.main()
    monkeypatch.undo()
    assert rc == 3, "⛔ 「本器自己算不出来」被回成了 0 ⇒ 空输出被当成通过"


# ── 方向四：真的落后 ⇒ `main()` 回 2（⚠ ⛔ 不是 0，也⛔ 不是崩溃）──────────
def test_main_returns_two_on_drift(tmp_path, monkeypatch):
    # ⚠ 必须凑够 `MIN_ROWS` 行 —— 否则先被**下界**拦下（rc=3），测不到 rc=2
    txt = _mk(tmp_path,
              "| `docs/a.md` | 说明 | **X1**（甲） |\n"
              "| `docs/b.md` | 说明 | **X1**（甲）· **X2**（乙）· **X3**（丙）· **X4**（丁） |\n"
              "| `docs/c.md` | 说明 | 见本文件 :3721 |\n",
              {"docs/a.md": DOC3, "docs/b.md": DOC3, "docs/c.md": DOC3})
    led = tmp_path / "ledger.md"
    led.write_text(txt, encoding="utf-8")
    monkeypatch.setattr(E, "LEDGER", led)
    monkeypatch.setattr(E, "DOCS_ROOT", tmp_path)
    rc = E.main()
    monkeypatch.undo()
    assert rc == 2


# ── 校准：⛔ 防我把「词表是并集」这件事改掉（改了下面对真账本的读数会全变）────
def test_marker_vocabulary_is_the_union():
    ms = E.markers()
    for w in E.A39_WORDS:
        assert w in ms, "⛔ A39 点名的词 %r 不在词表里" % w
    bs = E._load_bs()
    for w in bs.OPEN_MARKS:
        assert w in ms, "⛔ OPEN_MARKS 里的 %r 不在词表里（并集被改窄了）" % w
