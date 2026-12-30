# -*- coding: utf-8 -*-
"""`A136` 落地：`_ledger_edit` 必须与 `backlog_status.parse()` 读**同一格**（表头点名的状态列）。

## 缺陷形状（2026-10-31 实测，不是推断）

`_guards()` 无条件拿**末格**当状态格；而 `parse()` 自 `A93` 起按**表头点名的状态列**取。
⇒ 同一份账本**两把尺子**，且**双向都错**：

| 方向 | 形状 | 后果 |
|---|---|---|
| **多报**（假红） | 往**证据格**写 `⛔` 当强调符 | 末格的 `_is_done` 由 True 塌成 False ⇒ 判成「翻转收口判定」⇒ 合法编辑被拒 |
| **漏报**（静默） | 往**真状态格**写字（`--col 2`） | 比的是**没变的末格** ⇒ 没翻转 ⇒ **静默放行** |

⚠ 账本里 `状态格 ≠ 末格` 的行 = **6 行**（三列表 `# | 状态 | 证据`），而 `A136` 前身
正是「在那一张表的证据格里加了个 ⛔，判决被静默翻回未收口」。

## 本文件怎么证（准则 05：断言必须**双向**夹逼）

只证「现在对了」是**单向**的 —— 一个**什么都不比较**的实现也能通过。
⇒ 每条都同时断言 **旧路的错** 与 **新路的对**。

⚠ 另有一条**防漂移**闸：`status_index_for_line()` 是 `parse()` 表头状态机的**回放版**，
两名副本迟早漂移（准则 17）。⇒ 拿**真账本**逐行对拍 `parse()` **自己**的每一次判定。
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

import pytest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
LEDGER = _ROOT / "docs" / "backlog-master-20260917.md"


def _load():
    spec = importlib.util.spec_from_file_location("LE_A136", _ROOT / "scripts" / "_ledger_edit.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)          # ⚠ 只 import，⛔ 不调 main
    return m


# ⚠ 夹具必须**同时**有两张表：① 状态格 = 末格（账本里绝大多数）；
#   ② 状态格 = 第 2 格 ≠ 末格（本缺陷那 6 行的形状）。少一张，本文件的「双向」就只测了一半。
_FIXTURE = (
    "# 总账\n"
    "\n"
    "## 甲节\n"
    "\n"
    "| 编号 | 事项 | 状态 |\n"
    "|---|---|---|\n"
    "| **A1** | 甲 | ⏳ 待办 |\n"
    "| **A2** | 乙 | ✅ 已收口 |\n"
    "\n"
    "## 乙节\n"
    "\n"
    "| # | 状态 | 证据 |\n"
    "|---|---|---|\n"
    "| 1 | ✅ 已收口 | 见 logs/a1.txt |\n"
    "| 2 | ✅ 已收口 | 见 logs/a2.txt |\n"
    "| 3 | ⏳ 待裁 | 见 logs/a3.txt |\n"
)
_L6, _L13, _L14, _L15 = 6, 13, 14, 15      # 上面夹具里几行的下标（0 起）


@pytest.fixture
def led(tmp_path, monkeypatch):
    m = _load()
    f = tmp_path / "ledger.md"
    f.write_text(_FIXTURE, encoding="utf-8")
    monkeypatch.setattr(m, "LEDGER", f)
    return m, f


class _A:
    def __init__(self, row, text_file, apply=False, allow_status_flip=False, set_lead=None,
                 col=None, allow_ambiguous_mark=False):
        self.row, self.text_file = row, text_file
        self.apply, self.allow_status_flip, self.set_lead = apply, allow_status_flip, set_lead
        self.col, self.allow_ambiguous_mark = col, allow_ambiguous_mark


def _txt(tmp_path, s, name="in.txt"):
    p = tmp_path / name
    p.write_text(s, encoding="utf-8")
    return str(p)


# ── ① ⭐ 位置本身：两张表上「状态格是哪一格」 ───────────────────────────────
def test_status_cell_location_comes_from_the_header(led):
    m, f = led
    text = f.read_text(encoding="utf-8")
    BS = m.BS
    # 甲表：表头 `| 编号 | 事项 | 状态 |` ⇒ `_cells()` 口径 2，`split("|")` 口径 3（= 末格）
    assert BS.status_index_for_line(text, _L6) == (2, "header")
    assert m._status_idx(text, _L6) == 3
    # 乙表：表头 `| # | 状态 | 证据 |` ⇒ `_cells()` 口径 1，`split("|")` 口径 2（**不是**末格）
    assert BS.status_index_for_line(text, _L13) == (1, "header")
    assert m._status_idx(text, _L13) == 2

    # ⚠ 前提断言（准则 06：这个判据在什么输入下会为假？）——
    #   若夹具没覆盖「状态格 ≠ 末格」，下面所有「双向」测试都会**恒真**。
    n13 = len(text.split("\n")[_L13].split("|"))
    assert m._status_idx(text, _L13) != n13 - 2, "⛔ 夹具没覆盖「状态格 ≠ 末格」⇒ 本文件全部失效"
    assert m._status_idx(text, _L6) == len(text.split("\n")[_L6].split("|")) - 2


# ── ② ⚠ 多报：往**证据格**写字 ⇒ 旧路假红、新路放行 ────────────────────────
def test_evidence_cell_write_was_a_false_alarm_on_the_old_path(led):
    m, _ = led
    old = "| 1 | ✅ 已收口 | 见 logs/a1.txt |"
    new = "| 1 | ✅ 已收口 | ⛔ 见 logs/a1.txt |"     # ⚠ `⛔` 只当强调符
    # 前提：作者关心的那一格（状态格 = 第 2 格）**一字未变**
    assert old.split("|")[2] == new.split("|")[2]
    assert m.BS._is_done(old.split("|")[2]) is True
    # ⚠ 而**末格**的 `_is_done` 塌了 —— 这正是旧路「多报」的燃料
    assert m.BS._is_done(old.split("|")[-2]) is True
    assert m.BS._is_done(new.split("|")[-2]) is False

    with pytest.raises(SystemExit, match="翻转"):
        m._guards(new, old, False)                 # ← 旧路：假红（这就是缺陷）
    m._guards(new, old, False, status_idx=2)       # ← 新路：放行


# ── ③ ⚠ 漏报：往**真状态格**写字 ⇒ 旧路静默放行、新路拦下 ───────────────────
def test_real_status_cell_flip_was_silently_allowed_on_the_old_path(led):
    m, _ = led
    old = "| 2 | ✅ 已收口 | 见 logs/a2.txt |"
    new = "| 2 | ⏳ 待裁 | 见 logs/a2.txt |"
    # 前提：末格**一字未变** ⇒ 旧路比的就是两个相等的格子
    assert old.split("|")[-2] == new.split("|")[-2]
    assert m.BS._is_done(old.split("|")[2]) is True
    assert m.BS._is_done(new.split("|")[2]) is False

    assert m._guards(new, old, False) == "done=True (旧 done=True)", "⛔ 旧路竟然拦住了？夹具前提变了"
    with pytest.raises(SystemExit, match="翻转"):
        m._guards(new, old, False, status_idx=2)   # ← 新路：拦下（这就是修复）


# ── ④ ⭐ 端到端：证据格编辑（带 ⛔）在真命令行上**必须能过** ────────────────
def test_update_cell_evidence_cell_is_accepted_end_to_end(led, tmp_path):
    m, f = led
    assert m.cmd_update_cell(
        _A("| 1 |", _txt(tmp_path, "⛔ 见 logs/a1.txt（订正：只在证据格）"),
           apply=True, col=3)) == 0
    txt = f.read_text(encoding="utf-8")
    assert "| ⛔ 见 logs/a1.txt（订正：只在证据格） |" in txt
    assert "| 1 | ✅ 已收口 |" in txt, "⛔ 改到状态格了"


# ── ⑤ ⚠ 端到端：真状态格翻转 ⇒ 必须被拒，且**文件一个字都不改** ─────────────
def test_update_cell_status_cell_flip_is_refused_end_to_end(led, tmp_path):
    m, f = led
    before = f.read_text(encoding="utf-8")
    with pytest.raises(SystemExit, match="翻转"):
        m.cmd_update_cell(_A("| 2 |", _txt(tmp_path, "⏳ 待裁（重新打开）"),
                             apply=True, col=2))
    assert f.read_text(encoding="utf-8") == before, "⛔ 被拒了却还是改了文件"


# ── ⑥ ⭐ `--set-lead` 只能落在**状态格**上（旧实现只认「末格」）──────────────
def test_set_lead_must_target_the_status_cell(led, tmp_path):
    m, f = led
    # ① 落在【证据格】（末格）⇒ 拒（旧实现在这一行上**恰好**允许，而它改的是证据）
    with pytest.raises(SystemExit, match="set-lead"):
        m.cmd_update_cell(_A("| 3 |", _txt(tmp_path, "见 logs/a3.txt"),
                             apply=True, col=3, set_lead="✅"))
    assert "| 3 | ⏳ 待裁 | 见 logs/a3.txt |" in f.read_text(encoding="utf-8")
    # ② 落在【真状态格】（第 2 格）⇒ 放行，并真的写进去（旧实现在这里**结构上做不到**）
    assert m.cmd_update_cell(_A("| 3 |", _txt(tmp_path, "✅ 已处置", "in2.txt"),
                                apply=True, col=2, set_lead="✅")) == 0
    assert "| 3 | ✅ 已处置 | 见 logs/a3.txt |" in f.read_text(encoding="utf-8")


# ── ⑦ ⚠ 同一形状的**第二处**：歧义闸也必须读状态格（准则 17：改一处 ≠ 治好一类）──
def test_ambiguous_mark_guard_reads_the_status_cell(led):
    m, _ = led
    old = "| 3 | ⏳ 待裁 | 见 logs/a3.txt |"
    new = "| 3 | ✅ 待裁 | 见 logs/a3.txt |"        # 造出「✅ + 待裁」
    with pytest.raises(SystemExit, match="歧义"):
        m._refuse_ambiguous_mark(new, old, False, status_idx=2)   # ← 新路：读第 2 格 ⇒ 拒
    m._refuse_ambiguous_mark(new, old, False)                     # ← 旧路：读末格 ⇒ **一次也拒不了**

    # 反向（准则 05 的另一半）：正经收口（格内文字同步改成「已处置」）⇒ 不该拒
    m._refuse_ambiguous_mark("| 3 | ✅ 已处置 | 见 logs/a3.txt |", old, False, status_idx=2)


# ── ⑧ ⭐ 真账本上**每一张点名了状态列的表**：状态格必须是**表头那一列** ─────────
def test_every_table_that_names_a_status_column_reads_that_column():
    """⚠ 防漂移闸（⑨）只覆盖 `parse()` 读的条目行 —— 而**不是条目**的行（如 `3a`/`3b`，
    id 正则 `^#?[A-Z]?\\d+$` 不收它）也在 `_ledger_edit` 的编辑范围内。
    ⇒ 这里**换一把尺子**：从 markdown 的**表格结构**（表头 + 分隔行 + 连续数据行）
      独立枚举，逐行断言「读到的格 = 表头点名的那一列（行宽不等时回退末格）」。

    ⭐ 这条路**不经过 `parse()` 的状态机** ⇒ 与 ⑨ 是两条独立通路（准则 07）。
    """
    m = _load()
    text = LEDGER.read_text(encoding="utf-8")
    lines = text.split("\n")
    checked, wrong = 0, []
    for i, ln in enumerate(lines):
        if not ln.startswith("|"):
            continue
        c = m.BS._cells(ln)
        j = m.BS._header_status_col(c)
        if j is None:
            continue
        nxt = m.BS._cells(lines[i + 1]) if i + 1 < len(lines) else []
        if not m.BS._is_header_row(c, nxt):
            continue
        n = len(c)
        for k in range(i + 2, len(lines)):
            if not lines[k].startswith("|"):
                break
            cc = m.BS._cells(lines[k])
            if m.BS._is_sep(cc):
                continue
            checked += 1
            exp = (j, "header") if len(cc) == n else (len(cc) - 1, "fallback")
            got = m.BS.status_index_for_line(text, k)
            if got != exp:
                wrong.append((k + 1, exp, got, c[:3]))
    assert checked >= 300, "⛔ 只查到 %d 行 —— 这条闸塌了，⛔ 别把它当绿" % checked
    assert not wrong, (
        "⛔ %d/%d 行读到的**不是**表头点名的那一列：\n%s" % (len(wrong), checked,
        "\n".join("   :%d 应为 %r，实得 %r（表头 %r）" % w for w in wrong[:10])))
    print("\n[real-tables] 逐行检查 %d 行（点名状态列的表）· 0 例外" % checked)


# ── ⑨ ⚠⚠ 防漂移：回放版 vs `parse()` **自己**，在**真账本**上逐行对拍 ─────────
def test_replay_agrees_with_parse_on_the_real_ledger():
    """⭐ 两名副本迟早漂移。⇒ 拿真账本，比 `parse()` **实际做出的**每一次判定。

    ⚠ 锚点取 `parse()` 循环变量 `_li`（用 `sys._getframe(1)`）—— ⛔ 不是「我猜它在第几行」。
    """
    m = _load()
    BS = m.BS
    text = LEDGER.read_text(encoding="utf-8")
    # ⚠ 前提：`parse()` 用 `splitlines()`，回放版用 `split("\n")` ⇒ 行号口径必须一致，
    #   否则本测试在**量两个不同的对象**（而它会看起来全绿）。
    #   ⚠ 实测（2026-10-31）：两者**长度差 1**（5074 vs 5075）只是**结尾换行**造成的尾部空串 ——
    #     所以⛔ 不能拿「长度相等」当判据（那会恒假），必须**逐行**比、且只允许尾部空串。
    _a = text.splitlines()
    _b = text.split("\n")
    if _b and _b[-1] == "":
        _b = _b[:-1]
    _first_diff = next((k for k in range(min(len(_a), len(_b))) if _a[k] != _b[k]), None)
    assert _first_diff is None and len(_a) == len(_b), (
        "⛔ `splitlines()` 与 `split(chr(10))` 的行号口径不一致（首个不同行 = %r，长度 %d vs %d）"
        " ⇒ 把「parse 的 _li」拿去索引 `split(chr(10))` 会**错位**，本测试恒绿而无效"
        % (_first_diff, len(_a), len(_b)))

    calls: list[tuple[int, tuple]] = []
    orig = BS._status_index

    def spy(cells, hdr_idx, hdr_n):
        r = orig(cells, hdr_idx, hdr_n)
        li = sys._getframe(1).f_locals.get("_li")
        calls.append((li, r))
        return r

    BS._status_index = spy
    try:
        d = BS.parse()
    finally:
        BS._status_index = orig

    assert d.get("total", 0) > 0, "⛔ parse() 没解析出任何条目 —— 本测试没在量东西"
    assert len(calls) >= 500, \
        "⛔ 只回放了 %d 行（账本 %d 项）—— 这条闸塌了，⛔ 别把它当绿" % (len(calls), d.get("total"))
    assert all(li is not None for li, _ in calls), "⛔ 取不到行号 ⇒ 锚点失效，本测试恒绿"

    bad = [(li, r, BS.status_index_for_line(text, li))
           for li, r in calls
           if BS.status_index_for_line(text, li) != r]
    assert not bad, (
        "⛔ `status_index_for_line` 与 `parse()` 的表头状态机**漂移**了 %d/%d 行：\n%s"
        % (len(bad), len(calls),
           "\n".join("   :%d parse=%r replay=%r" % b for b in bad[:10])))
    print("\n[anti-drift] 对拍 %d 行（账本总项 %d）· 0 漂移" % (len(calls), d["total"]))
