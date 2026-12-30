# -*- coding: utf-8 -*-
r"""交接件的 markdown 表格必须**矩形** —— 格内不许有【裸/转义竖线】。

⚠ **本 docstring 用了 r 前缀，不是为了好看**：它是**解释那个坑的文字**，而它自己含一个
反斜杠 + 竖线的序列 ⇒ 不加 r 前缀时 Python 会打 `DeprecationWarning`。
⭐ 本仓记忆 `work-style-verify-script-mechanics` 已记过同族的**更坏**版本
（反斜杠 + 数字 → 八进制控制字符 ⇒ **静默吃字**）⇒ 判据：**凡是描述转义的文字，一律加 r 前缀**。

⚠⚠ **而我在写这一段时【又踩了一次同族的坑】，记下来**：我第一版在这段里**字面写出了
三个引号组成的那个前缀**（就是「r 加三个引号」）⇒ ⭐ **它当场把本 docstring 提前结束了**
（`SyntaxError: invalid character '：'`）。⇒ ⭐ **与「格内竖线撑坏表格」是【同一个形状】**：
**描述一个定界符的文字里出现了那个定界符** ⇒ 而本文件存在的理由正是抓这个形状。
⇒ 判据：**写「哪个字符危险」的时候，⛔ 别把那个字符按原样写进去**（用名字或占位符）。

## 缺陷（⚠ 我 2026-09-26 当天在同一天里踩了【多次】，且没有机械闸）

**形状**：markdown 表格用 `|` 分隔；⭐ 而在**解释这个坑的那句话里**写一个竖线
（`\|` 或裸 `|`）⇒ 该行**多出一列** ⇒ 表格**渲染错位**，而**文本看着完全正常**。

⚠ 本仓**账本**有守卫（`tests/test_ledger_cell_counts.py`），⛔ **但 `docs/HANDOFF-*.md` 没有** ——
⭐ 而交接件正是**每次会话第一个被读**的东西（错了会让下一个窗口基于错位的表做判断）。

⭐ 本仓自己的教训（HANDOFF §1 第 17 条逐字）：
> 「**工具是唯一挡得住的**」—— 我当天**已经**写过「写完『解释某个坑』的句子，立刻查这句本身
> 会不会触发同一个坑」，**然后照样又踩了一次**（就在 §1 的表格里）。

## ⚠ 为什么【不】做成全仓守卫

⚠ 我实测（朴素检查，2026-09-26）：`docs/*.md` 里 **72 处 / 31 个文件**列数不一致 ——
⛔ **但那个数【不可靠】**：朴素分列会把**代码块里的 `\\|`**、**ASCII 图**、**故意不等宽的表**一起算进来
（⚠ 我没有逐处核过）⇒ ⭐ **不能当成 72 个 bug，更不能立成全仓闸**（立了立刻红 ⇒ **死闸**，
而本仓规矩是「守卫必须能【准入】，否则它会被人绕开或忽略」）。

⇒ ✅ 所以**只锁交接件**（`docs/HANDOFF*.md`）—— 它们满足两个条件：
  ① **我反复在那上面写**；② **当前是干净的**（本测试可证明它一开始是绿的 ⇒ 不是死闸）。

## ⚠ 已知的、故意的例外

**代码块（\fence）里的内容不参与判断** —— 本测试只看**顶格的表格行**（以 `|` 开头）。
"""

from __future__ import annotations

import pathlib
import re

import pytest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
# ⚠⚠ 2026-09-26 夜 扩过一次：原先只锁 `docs/HANDOFF*.md`，
#   ⭐ 而当天我在 `docs/pending-decisions-*.md` 上**又撑坏了三行**（第 6 次同形状）
#   —— 那个文件**当时没有守卫**。⇒ 判据来自本仓准则 17（「这条逻辑作用在几个地方？」）：
#   ⭐ 真正该锁的是【这一整类：交给下一个窗口的件】，⛔ 不是「我当时刚写的那一个文件」。
#   ⚠ 扩之前先量过：那四个文件当时【都是干净的】⇒ 不是死闸（可证明它起手是绿的）。
# ⚠⚠ 2026-10-07 第三次扩（⭐ 判据来自账本 `A79` 自己的判据②：「活消费者 ⊇ 三类」）：
#   原面 = `HANDOFF*.md` + `pending-decisions-*.md`（只覆盖「三类决策页」里的第③类）
#   ⇒ 加上 `decision-*.md`(12) 与 `decisions-*.md`(2) ⇒ 与 `docs/_decision-pages-index.md`
#   第①节那三条 glob（12+2+3）**对齐**。
#   ⚠ **扩之前先量过爆炸半径**（本仓规矩：立了立刻红 = 死闸）—— 实测 20 个文件里
#   **2 个当时就是非矩形**，两个都已当场修好（`decision-capacity-floor-20260922.md`
#   的 `|t|` 是**闸门名的一部分**、`decisions-pending-20260919.md` 的是 `\|`）
#   ⇒ 现在起手是绿的 ⇒ **不是死闸**。⚠ 上一条同款注释记的「当时都是干净的」已过期，
#   本行是 2026-10-07 的现量，⛔ 不要拿它当永久事实。
_TARGETS = sorted(list(_ROOT.glob("docs/HANDOFF*.md"))
                  + list(_ROOT.glob("docs/decision-*.md"))
                  + list(_ROOT.glob("docs/decisions-*.md"))
                  + list(_ROOT.glob("docs/pending-decisions-*.md")))


def _inconsistent_rows(txt: str) -> list[tuple[int, int, int]]:
    """返回 [(行号, 表头列数, 该行列数), …] —— ⚠ 只看【顶格】的表格行（模块 docstring 说明理由）。"""
    bad: list[tuple[int, int, int]] = []
    hdr: int | None = None
    for i, line in enumerate(txt.split("\n"), 1):
        s = line.strip()
        if s.startswith("|") and set(s) <= set("|-: "):
            continue                      # 分隔行（|---|）⇒ 不改变 hdr
        if s.startswith("|"):
            n = len(s.split("|")) - 2
            if hdr is None:
                hdr = n
            elif n != hdr:
                bad.append((i, hdr, n))
        else:
            hdr = None                    # 表结束 ⇒ 下一张表重新取表头
    return bad


# ── ⓪ ⚠ 前置：得先有文件可查（⛔ 防「零对象 ⇒ 空满足 ⇒ 假绿」）────────────
def test_there_is_at_least_one_target_to_check():
    """⚠ 本仓的规矩：**「某类 0」必须写「无对象」还是「不适用」** —— 空 glob 会让下面全部真空通过。"""
    assert _TARGETS, (
        "⛔ 一个目标文件都没有（HANDOFF*.md / pending-decisions-*.md） ⇒ 本文件全部空满足 ⇒ 复核：(a) 文件被改名/搬走了？"
        " (b) 还是 glob 写错了？")


# ── ① ✅ 现实：交接件的表格现在是矩形的 ───────────────────────────────
@pytest.mark.parametrize("p", _TARGETS, ids=lambda p: p.name)
def test_handoff_tables_are_rectangular(p):
    bad = _inconsistent_rows(p.read_text(encoding="utf-8"))
    assert not bad, (
        "⛔ %s 里有 %d 行与所在表的表头列数不符（⚠ 多半是格内的 `\\|`/裸 `|`）：%r\n"
        "   ⭐ 修法：把那个竖线从格内去掉（改写成「…（A 或 B）…」这类说法），⛔ 不要靠加反斜杠绕"
        % (p.name, len(bad), bad[:5]))


# ── ② ⭐⭐ 自证：拿【已知会坏的样本】喂一边，它必须红 ─────────────────────
def test_the_checker_really_flags_a_known_bad_sample():
    """⚠⚠ 没有这一条，① 绿了也说明不了什么（可能是**仪器看不见**任何东西）。

    ⚠ 用**内嵌字面量**，⛔ 不是 `HEAD:` —— 本仓明确规定：一提交，`HEAD` 就变成好版本了
    ⇒ 拿它当坏样本的守卫会**自己漂走**（我当天实测过一次）。
    """
    good = "| a | b |\n|---|---|\n| 1 | 2 |\n"
    bad = "| a | b |\n|---|---|\n| 1 | `x\\|y` |\n"      # ⭐ 格内一个转义竖线 ⇒ 3 列
    assert _inconsistent_rows(good) == [], "⚠ 好样本被误报了 ⇒ 本检查过严"
    flagged = _inconsistent_rows(bad)
    assert flagged and flagged[0][2] == 3, (
        "⛔ 已知坏样本没被标出来 ⇒ ① 那条断言是装饰，不是锁。实得：%r" % flagged)


# ── ③ ⚠ 边界：代码块里的竖线【不算】（否则会误伤正常的 shell 示例）────────
def test_pipes_inside_indented_code_blocks_are_not_flagged():
    """⚠ 只有**顶格**的 `|` 才当表格行 —— 缩进的代码块（`grep a\\|b` 之类）**必须**放过。

    ⚠ 判据来源：本文件的实际用途是「别让表格破相」，⛔ 不是「禁止文档里出现竖线」。
    """
    txt = "    $ grep -n \"a\\|b\" f.py\n    $ ps aux | grep python\n"
    assert _inconsistent_rows(txt) == [], "⛔ 代码块里的竖线被当成表格了 ⇒ 会误伤正常写法"
