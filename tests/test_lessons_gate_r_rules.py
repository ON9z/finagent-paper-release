"""`lessons_gate._r_rules` —— R 规则抽取的回归测试（09-19）。

存在理由（**注入侧比事实源多**，与 `work-style-silent-drop-confident-total` 同族）:
  09-19 实测：`lessons_gate` 注入 **17 条** R 规则，而事实源（`docs/task-board.md`
  的 `## 使用规则（硬）` 章节）**只有 13 条**。多出的 4 条来自 1231-1237 的
  「写作 vs 实际」**对照表**，其中一条字面写着「**这条已被删除**」。
  ⇒ 脚本**存在理由**是「让 R 规则日常可见」，却又混进 4 条不是规则的东西。

★ 本测试同时锁死**第一版修法的失败**（自证时抓到）：
  第一版改「跳过围栏内所有行」⇒ 实测 **13 条全丢**，因为
  **R1-R13 本身就在围栏里**（`## 使用规则（硬）` 整段是代码块），
  而对照表**也在围栏里** ⇒ **围栏不是判别式，章节才是**。
  下面的 `test_fence_is_not_the_discriminator` 就是这一条的哨兵。
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "lessons_gate", Path(__file__).resolve().parent.parent / "scripts" / "lessons_gate.py")
lg = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(lg)


def _rules(text: str):
    return lg._r_rules(text.splitlines())


# ── 正例：事实源章节里的规则都要抽到 ────────────────────────────────────
def test_fact_source_section_extracted():
    got, fell_back = _rules(
        "## 使用规则（硬）\n"
        "```\n"
        "R1 甲规则内容足够长\n"
        "R2 乙规则内容足够长\n"
        "```\n"
        "\n## 别的章节\n"
        "R3 丙规则内容足够长\n"
    )
    assert [r for r, _ in got] == ["R1", "R2"], "只应取事实源章节内的规则"
    assert fell_back is False


# ── ★ 核心回归：对照表（引用）不得被当成规则注入 ─────────────────────────
def test_quoted_table_in_later_section_is_not_injected():
    """**已知坏样本**：后面章节里的同号「引用行」——修前被注入（17 vs 13）。"""
    got, _ = _rules(
        "## 使用规则（硬）\n"
        "```\n"
        "R3 无论耗时长短 —— 只要可逆就直接做。\n"
        "R8 「保守」用在结论上：不可逆 ⇒ 必须验证后才说。\n"
        "```\n"
        "\n"
        "## 某次审计的记录\n"
        "```\n"
        "R3  写「能立即做的（<5min）」  实际「无论耗时长短」\n"
        "R8  写「『果断』用在行动上」   **这条已被删除**\n"
        "```\n"
    )
    ids = [r for r, _ in got]
    assert ids == ["R3", "R8"], f"对照表被误当规则注入 — got={ids}"
    assert not any("已被删除" in t for _, t in got), "注入了字面写「已被删除」的行"


def test_fence_is_not_the_discriminator():
    """★ 第一版修法的哨兵：「跳过围栏内所有行」会**把事实源一起丢掉**。

    本用例里事实源与引用**都在围栏内** ⇒ 任何「围栏感知」的实现在这里都会 FAIL。
    这条锁死「判别式必须是章节」。
    """
    got, _ = _rules(
        "## 使用规则（硬）\n"
        "```\n"
        "R1 甲规则内容足够长\n"
        "```\n"
    )
    assert [r for r, _ in got] == ["R1"], "围栏内的事实源被丢弃了（第一版修法的失败形态）"


# ── fail-loud：章节改名不得静默给 0 条 ───────────────────────────────────
def test_missing_section_falls_back_loudly():
    got, fell_back = _rules(
        "## 工作规则（标题真的被改了）\n"
        "```\n"
        "R1 甲规则内容足够长\n"
        "```\n"
    )
    assert fell_back is True, "章节缺失时必须报告已退回全文件扫描"
    assert [r for r, _ in got] == ["R1"], "退回后也必须给出规则，绝不静默 0 条"


# ── 同号只留首次（规则表是集合，后出现的同号行是引用）──────────────────
def test_duplicate_id_keeps_first():
    got, _ = _rules(
        "## 使用规则（硬）\n"
        "R1 原始正文\n"
        "R1 后来的引用\n"
    )
    assert got == [("R1", "原始正文")], f"同号未去重或未保首个 — got={got}"


# ── 真实 task-board：注入数必须等于事实源条数 ────────────────────────────
def test_real_task_board_matches_source_of_truth():
    """真实看板：注入的 R 规则数 == `## 使用规则` 章节里的条数（09-19 实测 13）。"""
    tb = Path(__file__).resolve().parent.parent / "docs" / "task-board.md"
    if not tb.exists():
        pytest.skip("task-board 不存在")
    lines = tb.read_text(encoding="utf-8", errors="replace").splitlines()
    got, fell_back = lg._r_rules(lines)
    assert fell_back is False, "真实看板里应能找到 `## 使用规则` 章节"
    # 独立重数：整份文件里「首现」的 R 号集合
    seen, expect = set(), []
    for line in lines:
        m = __import__("re").match(r"^(R\d+)\s+(\S.*)$", line)
        if m and m.group(1) not in seen:
            seen.add(m.group(1))
            expect.append(m.group(1))
    assert [r for r, _ in got] == expect, f"注入 {len(got)} 条 vs 首现 {len(expect)} 条"
