# -*- coding: utf-8 -*-
"""`_ledger_edit.py update-cell` —— **先证它会拒绝坏输入，再让它碰真账本**。

## 为什么有这条（2026-09-26 的「永动机」结论）

本仓那次审计产出了 **75 条 `action=update_cell`**（其中 62 条至今仍被算作未收口）。
⚠ 而账本唯一的合法工具此前**只有 `append` / `insert-row`** ⇒ ⭐ **那些处方【结构上无法执行】**
⇒ ⚠ 手写编辑被明令禁止 ⇒ ⭐ **它们只能积着** ⇒ ⭐ **下一轮重新调查、再产出一次审计**。

⇒ 所以 `update-cell` 是**消费那批积压的执行器**。⚠ 而它比 `append` **危险**：
**它【替换】末格 ⇒ 原文会被丢掉**（`append` 是追加，原文保留）。

## 它必须拒绝什么（⚠ 每条都在**副本**上验，⛔ 不碰真账本）

| 输入 | 为什么必须拒 |
|---|---|
| 含裸竖线 `U+007C` | 会触发 `test_ledger_cell_counts`（本仓红线）|
| 含内部换行 | 会把**一个账本行切成两行**（⚠ 而「格数不变」那道断言**看不见**它）|
| 会**翻转该行的收口判定** | 那是一次**决策**，⛔ 不是顺手 |
| 行不存在 / 不以 `|` 结尾 | 没有可替换的末格 |

⚠ 并断言 **dry-run 默认不写**（因为它是破坏性的）。
"""
from __future__ import annotations

import importlib.util
import pathlib
import sqlite3  # noqa: F401  (kept out of import-time side effects; not used)
import sys

import pytest

_ROOT = pathlib.Path(__file__).resolve().parent.parent


def _load():
    spec = importlib.util.spec_from_file_location("LE", _ROOT / "scripts" / "_ledger_edit.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)          # ⚠ 只 import，⛔ 不调 main
    return m


@pytest.fixture
def led(tmp_path, monkeypatch):
    """⭐ 把模块级 `LEDGER` 指向**临时副本** —— ⭐ 这正是「模块级常量」换来的可测性。

    ⚠ 副本必须**包含一条可改的行**（3 格、末格是状态格），否则量不到要量的东西。
    """
    m = _load()
    f = tmp_path / "ledger.md"
    f.write_text(
        "# 总账\n"
        "\n"
        "| 编号 | 事项 | 状态 |\n"
        "|---|---|---|\n"
        "| **A1** | 甲 | ⏳ 待办 |\n"
        "| **A2** | 乙 | 🚧 进行中 |\n",
        encoding="utf-8")
    monkeypatch.setattr(m, "LEDGER", f)
    return m, f


def _txt(tmp_path, s):
    p = tmp_path / "in.txt"
    p.write_text(s, encoding="utf-8")
    return str(p)


class _A:
    def __init__(self, row, text_file, apply=False, allow_status_flip=False, set_lead=None,
                 col=None):
        # ⚠ `col` 是 2026-09-26 加的（账本工具 `update-cell --col N`）——
        #   生产代码开始读 `a.col`，而本桩当时没跟上 ⇒ **3 条测试红**（`AttributeError` @ :255）。
        #   ⭐ 默认必须是 `None`：那是 argparse 的真实缺省，也是「不传 = 末格 = 原行为」的那条路径。
        #   ⚠ 教训：**往一个被测试桩替代的对象上【新读一个属性】⇒ 桩会**响亮**失效（AttributeError、测试变红）—— ⚠ **「静默」的是【我的验证动作】：红在那里而我没跑那个文件、没跑全套**** ——
        #   加参数时要顺手 `grep` 谁在用桩调它（本仓：改一处要问「这条逻辑作用在几个地方」）。
        self.row, self.text_file = row, text_file
        self.apply, self.allow_status_flip, self.set_lead = apply, allow_status_flip, set_lead
        self.col = col


# ── ① ⚠ 裸竖线 ⇒ 必须拒（⛔ 不是"写进去再靠别的守卫拦"）──────────────────
def test_refuses_bare_pipe(led, tmp_path):
    m, f = led
    before = f.read_text(encoding="utf-8")
    with pytest.raises(SystemExit):
        m.cmd_update_cell(_A("| **A1**", _txt(tmp_path, "状态 | 又一根竖线")))
    assert f.read_text(encoding="utf-8") == before, "⛔ 被拒了却还是改了文件"


# ── ② ⚠ 内部换行 ⇒ 必须拒（⭐ 它会把一个账本行切成两行）────────────────────
def test_refuses_internal_newline(led, tmp_path):
    m, f = led
    before = f.read_text(encoding="utf-8")
    with pytest.raises(SystemExit):
        m.cmd_update_cell(_A("| **A1**", _txt(tmp_path, "第一行" + chr(10) + "第二行")))
    assert f.read_text(encoding="utf-8") == before


# ── ③ ⚠ 会翻转收口判定 ⇒ 必须拒（⚠ 除非显式 --allow-status-flip）──────────
def test_refuses_status_flip_without_the_flag(led, tmp_path):
    """⭐ **双向**（⚠ 我第一版这条写错了：我以为 🚧→⏳ 也算翻转 —— 它不算，两个都是未收口）。

    ⚠ 只断言「翻转会被拒」是**单向**的：一个「什么都拒」的实现也能通过。
    ⇒ 所以另一半是：**不翻转的编辑必须放行**。
    """
    m, f = led
    before = f.read_text(encoding="utf-8")

    # ① ⚠ 未收口 -> 已收口 ⇒ 必须拒（那是一次【决策】，⛔ 不是顺手）
    with pytest.raises(SystemExit):
        m.cmd_update_cell(_A("| **A2**", _txt(tmp_path, "✅ 我把它收口了，没有 --allow-status-flip")))
    assert f.read_text(encoding="utf-8") == before, "⛔ 被拒了却还是改了"

    # ② ⭐ 反向：🚧 -> ⏳ ⇒ **不翻**（两个同属未收口）⇒ ⛔ 不该拒
    assert m.cmd_update_cell(_A("| **A2**", _txt(tmp_path, "⏳ 还是待办，只是换了措辞"))) == 0


# ── ④ ⚠ 行不存在 ⇒ 必须拒 ────────────────────────────────────────────────
def test_refuses_unknown_row(led, tmp_path):
    m, f = led
    before = f.read_text(encoding="utf-8")
    with pytest.raises(SystemExit):
        m.cmd_update_cell(_A("| **ZZZ__nope__**", _txt(tmp_path, "随便")))
    assert f.read_text(encoding="utf-8") == before


# ── ⑤ ⭐ 默认 dry-run ⇒ ⛔ 一行都不改（因为它是【破坏性】的）───────────────
def test_dry_run_writes_nothing(led, tmp_path):
    m, f = led
    before = f.read_text(encoding="utf-8")
    assert m.cmd_update_cell(_A("| **A1**", _txt(tmp_path, "⏳ 换了措辞但没 --apply"))) == 0
    assert f.read_text(encoding="utf-8") == before, "⛔ dry-run 改了文件"


# ── ⑥ ⭐ 正常路径：--apply 真的替换，且【只】改那一行的末格 ────────────────
def test_apply_replaces_only_that_rows_last_cell(led, tmp_path):
    m, f = led
    assert m.cmd_update_cell(_A("| **A1**", _txt(tmp_path, "⏳ 已复核：数字漂了，改现算"), apply=True)) == 0
    t = f.read_text(encoding="utf-8")
    assert "已复核：数字漂了" in t
    assert "| **A2** | 乙 | 🚧 进行中 |" in t, "⛔ 动到了别的行"
    assert t.count("| **A1** ") == 1


# ── ⑦ ⚠ 边界锁：本文件的夹具必须指向 tmp（⛔ 不是真账本）──────────────────
def test_fixture_points_at_tmp_not_the_real_ledger(led):
    m, f = led
    assert "backlog-master" not in str(f), "⛔ 夹具指向了真账本 ⇒ 复核本文件会不会改到它"
    assert str(f).startswith(str(pathlib.Path(f).parent))
