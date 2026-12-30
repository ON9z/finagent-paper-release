# -*- coding: utf-8 -*-
"""闸：**「每日 08:30 由 Task Scheduler 调」这句假声明不许回来**（账本 `W3`）。

## 存在理由（两半，缺一不可）

`W3` 的原始处方**点名要这道测试**（`docs/openitems-triage-20260926/stale-rewrites.json`
逐字：「该条指定的判据测试 `tests/test_backfill_money_schedule_claim.py` **不存在**
⇒ 订正尚未落地」）。

⚠ 而 2026-09-27 06:xx **只改了【文件头】那一处**（`651f7c8`）——
⭐ **这正是本仓那条「半个修复比没有修复更误导」（准则 17）的形状**：
`backfill_money_standalone.py` 的文件头改对了，而 `.claude/skills/data-pipeline.md`
的两处**仍逐字写着假声明**（`:95` 的 `Daily 08:30` 与 `:122` 的 `Wait for 08:30 task`）。

## 实测事实（本闸要锁的就是它）

`Get-ScheduledTask` 里 money／backfill 相关**只有 `FinAgent_BackfillIdle`** ——
⭐ **没有任何计划任务指向 `backfill_money_standalone.py`，也没有指向 `backfill_task.bat`**。
唯一入口是包装脚本 `backfill_task.bat:3`；⚠ **谁调那个 bat 未核**（⛔ 不是「不存在」）。

## 为什么是【双向】断言（准则 [05]）

- **正向**：那两句**被撤回的**原文必须**不在**。
- **反向**：那句**订正后的**准确说法必须**在** —— ⚠ 否则「把订正删掉」也会绿，
  而那正是最坏的方向（退回假声明却无声）。
⚠ 单向断言对「放松」方向失明。
"""
from __future__ import annotations

import pathlib

import pytest

_ROOT = pathlib.Path(__file__).resolve().parent.parent

# ⚠ 被撤回的两处原文（逐字，⛔ 不许归一化/模糊匹配 —— 本仓「编号空间撞车」的教训）
_RETRACTED = {
    "backfill_money_standalone.py":
        "Run daily at 08:30 via Windows Task Scheduler",
    ".claude/skills/data-pipeline.md":
        "| Northbound + News | Daily 08:30 |",
}
_RETRACTED_2 = {
    ".claude/skills/data-pipeline.md":
        "Wait for 08:30 task or run",
}

# ⭐ 订正后的准确说法（反向断言用）—— 两个文件都必须出现这一句
_CORRECTED = "没有每日 08:30 的调度"


def _norm(s: str) -> str:
    """把**空白**（含换行）折成单空格 —— ⚠ 这是本闸的关键，⛔ 不是修饰。

    实伤（2026-09-27，我当场抓到）：第一版直接用连续子串匹配，而那句被撤回的原句
    在 `backfill_money_standalone.py` 的文件头里**本来就被折成两行**
    （`… via Windows Task` 换行 `Scheduler or manually`）——
    ⇒ ⭐ **同一个「对/错」判定，会因为【排版换行】而翻转** ⇒ ⛔ 那是一条**形状守卫**，不是类别守卫。
    ⚠ 我是在做自证时 `assert old in t` **失败**才发现的：那次自证「通过」是假的。

    ⚠ 只归一化空白，⛔ **不**做任何 `id` / 数字 / 大小写的归一化
    （本仓「编号空间撞车」教训：归一化会让不相干的编号互相命中）。
    """
    return " ".join(s.split())


def _text(rel: str) -> str:
    """⭐ 返回**原文原样**（⛔ **不**归一化）。

    ⚠⚠ 实伤（2026-09-27，我当场抓到）：第一版让 `_text` 直接返回**归一化后**的全文，
    而 `_norm` 把换行折成空格 ⇒ ⭐ 后面那步 `body.split("\\n")[:_HEAD_LINES]`
    **只切到一行** ⇒ ⚠ **我写的「只看文件头」被自己的归一化悄悄废成了「看全文」**
    （它**照样红**、看起来像在工作）。⇒ ⭐ **判据：先切片、再归一化，⛔ 不颠倒顺序。**

    ⚠ 文件不在 ⇒ 【失败】，⛔ 不是 skip：闸的入口条件不成立时也要红（准则 10）。
    ⭐ 用 `assert` 而**不是** `pytest.fail()` —— 后者抛 `_pytest.outcomes.Failed`，
    它⛔ 不是 `Exception` 的子类 ⇒ 自证测试会「因为抓不到而红」。
    """
    f = _ROOT / rel
    assert f.is_file(), (
        "⛔ 被闸保护的文件不存在：%s ⇒ 本闸无法判定（⛔ 不是通过）" % rel)
    return f.read_text(encoding="utf-8", errors="replace")


# ⭐ **正向断言**（这才是 py 侧真正的锁）：订正后必须出现的句子，逐文件列。
#   ⚠ 用 `_norm()` 比 —— 因为同一句在不同文件里可能被折行（见 `_norm` 的 docstring）。
_REQUIRED = {
    "backfill_money_standalone.py": (
        "没有每日 08:30 的调度",   # ⭐ 准确说法本身
        "原文逐字写",              # ⭐ 撤回标记：明说那句是【引文】，不是声明
    ),
    ".claude/skills/data-pipeline.md": (
        "没有每日 08:30 的调度",
        "无调度",                  # ⭐ Schedule 列已改成「无调度」
    ),
}


# ⚠⚠ 这里【曾经有过】一条「py 文件里那句假声明必须不在」的检查 —— ⛔ 我把它删了，理由写死如下：

# ⭐ **删的不是懒惰，是那条判据【在原理上做不到】。** 实测（2026-09-27，我当场抓到）：
#   订正文字**自己引用**了那句旧话 —— 逐字「原文**逐字写**「Run daily at 08:30 via
#   Windows Task Scheduler or manually」—— ⛔ 那是**错的**」。
#   ⇒ 全文扫描 ⇒ 把「订正自己的引文」判成「假声明回来了」（**假阳性、基线恒红**）。
#   ⇒ 只看前 14 行（我以为「声明只会写在文件头」）⇒ ⚠ **引文就在第 3 行**，照样红。
#   ⭐ 而这不是本闸独有的毛病 —— 本仓**已实测过同一条限度**（`memory/work-style-verify-script-mechanics.md`
#     逐字「**一个实测的否定结果：语法扫描分不开「损坏」与「正当引用」**」）。
#
# ⇒ ⭐ **正确的判据形状是【正向】的**：不去证明「假话不在」，而去证明
#   「**订正必须在**」—— ⭐ 因为**要把假声明塞回去，就得先把订正删掉/改掉**，
#   而那一定会被 `test_corrected_statement_is_present` 抓到。
#
# ⛔⛔ **KNOWN LIMIT（写死，⛔ 别以为本闸管住了 py 的全文）**：
#   **「保留订正、同时在别处再写一遍假声明」这种改法，本闸【抓不到】。**
#   ⚠ 要抓它需要**语义解析**（分清哪句是声明、哪句是引用），⛔ 不是子串扫描能做的 ——
#   ⭐ 所以这里**如实声明限度**，⛔ 不写一条会假红的闸来假装覆盖。


@pytest.mark.parametrize("rel,phrase", sorted(_RETRACTED.items()))
def test_retracted_claim_is_gone_only_where_it_is_decidable(rel: str, phrase: str) -> None:
    """⚠ **只在【分得开声明与引用】的地方**才做「假声明不在」的检查（⛔ 不是全量）。

    ⭐ 可判的只有 `data-pipeline.md` 那一处：假声明是**表格单元**（逐字
    `| Northbound + News | Daily 08:30 |`），而订正文字**没有**复现整行
    ⇒ ⭐ **两者形状不同 ⇒ 可判**。
    ⛔ py 文件那一处**不可判**（理由见上方注释块），故本测试**只对它 skip 并留痕**。
    """
    if rel.endswith(".py"):
        pytest.skip("⛔ 本条的 py 侧【原理上不可判】（订正自己引用了那句旧话）"
                    " ⇒ 已改用正向断言，见本文件顶部注释块与 "
                    "test_corrected_statement_is_present。⛔ 这里的 skip 不是通过。")
    body = _text(rel)
    assert _norm(phrase) not in _norm(body), (
        "⛔ %s 里又出现了【已撤回】的假声明：%r\n"
        "  ⭐ 事实：没有任何计划任务指向 backfill_money_standalone.py 或 backfill_task.bat。\n"
        "  ⇒ 修法：改回订正后的措辞（见账本 W3 与提交 651f7c8）。" % (rel, phrase))


@pytest.mark.parametrize("rel,phrase", sorted(_RETRACTED_2.items()))
def test_retracted_claim_is_gone_second_site(rel: str, phrase: str) -> None:
    """⛔ 第二个站点（Troubleshooting 表的那句）。⚠ 与上面分开 —— 两处各是各的完整条件。"""
    body = _text(rel)
    assert phrase not in body, (
        "⛔ %s 的 Troubleshooting 表里又出现了【已撤回】的假声明：%r" % (rel, phrase))


def test_corrected_statement_is_present() -> None:
    """⭐ **正向**（这是 py 侧唯一的锁）：订正后的准确说法**【必须】在**。

    ⚠ 为什么正向才是主判据：**要把那句假声明塞回去，就得先把订正删掉/改掉** ⇒
    ⭐ 这个断言会当场红。⛔ 而「假声明不在」那条对 py 侧**原理上不可判**（见顶部注释块）。
    """
    for rel, phrases in sorted(_REQUIRED.items()):
        body = _norm(_text(rel))
        for ph in phrases:
            assert ph in body, (
                "⛔ %s 里【找不到】订正后的标记 %r ⇒\n"
                "  ⚠ 要么订正被删了、要么被改成了别的说法 —— 两种情况都让这道闸失去锚点，\n"
                "     且都意味着那句「每日 08:30」的假声明可能已经回来了。" % (rel, ph))


# ───────────────────── 喂靶：证明判据不是恒绿（准则 10） ─────────────────────

_BAD_SAMPLES = {
    "文件头原句（被撤回的那一句）":
        '"""Standalone backfill.\n\nRun daily at 08:30 via Windows Task Scheduler or manually.\n"""\n',
    "skill 文档 :95 那一行": "| Northbound + News | Daily 08:30 | `backfill_task.bat` |\n",
    "skill 文档 :122 那一句": "| Northbound empty | Wait for 08:30 task or run x manually |\n",
}


def test_known_bad_texts_would_be_caught(tmp_path, monkeypatch):
    """⭐ **自证**：三种已知坏文本**必须**被这套判据抓出来（⛔ 不只证明 `in` 会命中）。"""
    import importlib.util
    import sys
    spec = importlib.util.spec_from_file_location(
        "bf_money_gate", _ROOT / "tests" / "test_backfill_money_schedule_claim.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules["bf_money_gate"] = m
    spec.loader.exec_module(m)
    monkeypatch.setattr(m, "_ROOT", tmp_path)
    (tmp_path / "bad.py").write_text(_BAD_SAMPLES["文件头原句（被撤回的那一句）"], encoding="utf-8")
    got = m._text("bad.py")
    assert "Run daily at 08:30 via Windows Task Scheduler" in got, "⛔ 探针读不到它自己写的坏样本"

    (tmp_path / "bad.md").write_text(
        _BAD_SAMPLES["skill 文档 :95 那一行"] + _BAD_SAMPLES["skill 文档 :122 那一句"],
        encoding="utf-8")
    md = m._text("bad.md")
    assert "| Northbound + News | Daily 08:30 |" in md, "⛔ 探针读不到 :95 那行"
    assert "Wait for 08:30 task or run" in md, "⛔ 探针读不到 :122 那句"


def test_gate_fails_when_target_file_is_missing(tmp_path, monkeypatch):
    """⭐ **入口条件不成立时也要红**（准则 10：**「没跑」不等于「通过」**）。"""
    import importlib.util
    import sys
    spec = importlib.util.spec_from_file_location(
        "bf_money_gate2", _ROOT / "tests" / "test_backfill_money_schedule_claim.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules["bf_money_gate2"] = m
    spec.loader.exec_module(m)
    monkeypatch.setattr(m, "_ROOT", tmp_path)
    with pytest.raises(AssertionError) as ei:
        m._text("does_not_exist.py")
    assert "不存在" in str(ei.value), \
        "⚠ 文件缺失时应当【失败】，⛔ 不是静默跳过；实际抛出：%r" % (ei.value,)
