# -*- coding: utf-8 -*-
"""**被引用的 `docs/_digest/X.md` 必须真的在** —— 否则那条依据读不到。

## 为什么立这道闸（⭐ 这是 2026-09-27 实测出来的）

`docs/_digest/` 里有 **3 处生产源码 + 1 处测试 + 24 行账本**按 `docs/_digest/X.md` 引用那些报告，
⭐ 而其中三处是**阈值依据**：
- `src/simulation/d5_execution_gate.py:28` —— 引 `verify-d5-exec.md` 说「本项目内不可点识别」
- `src/agent/forward_shadow_gate.py:28` —— 引 `verify-temporal-gate.md` 说「12 个月窗口 FNR = 83–95%」
- `tests/test_bat_files_are_ascii_only.py:9` —— 引 `A30-bat-parse.md` 的实测

⚠ **实测**：`docs/_digest/` 目录**当时不存在**（`git log -- docs/_digest` = **0 笔提交**
⇒ 它从没进过版本库），**18 份产出实际躺在仓外**
`~/.claude/projects/…/digest-20260923/` ⇒ ⭐ **那些引用全部解析不到** ⇒
**下一个人读源码时看不到依据** ⇒ 只能重推一遍，或盲信那个阈值。
✅ 本笔已把 18 份**拷回它自己声明的路径**（⛔ 源目录原样留着；⚠ 该目录已 gitignore ⇒ 不进 git）。

## ⚠ 一个诚实的说明：为什么「已 gitignore」不等于「这道闸多余」

`.gitignore:32-35` 逐字说这个目录「**一律不入 git**」，理由正当（是从 transcript 抽的原文）。
⚠ 它同时说「**可随时由 `_measure_repetition.py` 一族重新生成，不是需要留存的产物**」——
⭐ **而那半句在本笔实测的范围内【对不上】**：`_measure_repetition.py` 是**量我自己重复度**的
（docstring 逐字），而 `verify-*.md` 是**独立只读队员做的分析**（`tests/test_bat_files_are_ascii_only.py:9`
自己写着「由独立只读队员做」）⇒ ⛔ **它们不是那个脚本的产物，重新生成不了。**
⇒ ⭐ **所以这道闸守的是：`docs/_digest/` 可以【不进 git】，但⛔ 不能【不存在】——
因为它已经被源码当依据引用了。**

⚠ 只读；⛔ 不生成、不删除任何文件。
"""
from __future__ import annotations

import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIGEST = ROOT / "docs" / "_digest"
PAT = re.compile(r"docs/_digest/([A-Za-z0-9_.\-]+\.[a-z]+)")

# ⚠ 占位符（⚠ 我自己在账本/锚点/本文件里写的示例，⛔ 不是真引用）
# ⚠⚠ 2026-09-27 夜：**本闸第一次【红】就是被它自己抓到的** ——
#   缺失的那个「文件」是 **`X.md`**，而它是我**写文章时的占位符**（🌰「16 个 `docs/_digest/X.md` 引用」）。
#   ⇒ ⭐ **根因两条，都已修**：
#     ① `X.md` 不在本表里（⚠ 大小写不同的占位符我没列全）；
#     ② ⭐⭐ **本文件的 docstring 自己就写了 `docs/_digest/X.md`** ⇒ **自指** ——
#        即本仓那条「**生成物不许落在它自己扫描的命名空间里**」的同型错误 ✓
#   ⇒ ✅ 修法 = ① 补 `X.md`（⚠ 并**显式**抬高上界，见下）② 扫描时**排除本文件自身** ✓
PLACEHOLDERS = {"xxx.md", "xxx.m", "yyy.md", "zzz.md", "X.md"}
# ⚠ 上界：这张表是**静默放行通道**（扫描时整体跳过）⇒ 必须显式地小（⚠ 见下面那条反向断言）
# ⚠ 2026-09-27：4 → **5**（⭐ 按本闸自己的设计，加名字就必须**显式**抬这个上界 ⇒ 那一步会被看见）
MAX_PLACEHOLDERS = 5

# ⚠ 本文件自身（⭐ 它的 docstring 会**举例**写占位符 ⇒ 自指 ⇒ 必须排除，⛔ 不加进 PLACEHOLDERS）
SELF_NAME = pathlib.Path(__file__).name

# ⚠ 下界：被引用的 _digest 文件名（去重）不得少于这个
#   （2026-09-27 实测 16 个 · 去掉占位符 14 个 ⇒ 取 10 留余量）
MIN_REFS = 10
MIN_TRACKED = 1200          # ⚠ 已跟踪文件数（实测 1687）


def _scan() -> tuple[dict[str, list[str]], int, int]:
    """返回 ({被引用的文件名: [引用它的路径…]}, 扫过的文本文件数, 已跟踪文件数)。"""
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True,
                         encoding="utf-8", errors="replace", timeout=120)
    # ⚠ timeout 的理由见 tests/test_deploy_freshness_gate.py::_rc 的说明
    #   （⛔ 无它 ⇒ 子进程挂住 = 整套 pytest 永久挂起且不报错；本文件在 pre-commit 常跑名单里）
    tracked = [ln for ln in out.stdout.splitlines() if ln.strip()]
    refs: dict[str, list[str]] = {}
    visited = 0
    for rel in tracked:
        p = ROOT / rel
        if p.suffix.lower() not in (".py", ".md", ".bat", ".sh", ".json", ".txt"):
            continue
        # ⭐ 排除本文件自身：⚠ 它的 docstring **举例**写占位符 ⇒ 自指 ⇒ 会产生假阳性
        #   （⚠ 本闸第一次红就是这个原因；⛔ 别把本文件名加进 PLACEHOLDERS —— 那是掩盖）
        if p.name == SELF_NAME:
            continue
        try:
            txt = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        visited += 1
        for m in PAT.finditer(txt):
            if m.group(1) in PLACEHOLDERS:
                continue
            refs.setdefault(m.group(1), []).append(rel)
    return refs, visited, len(tracked)


def test_census_is_not_vacuous():
    """⭐ 下界：引用必须扫得到 —— ⛔「没扫到」不等于「没有引用」。"""
    refs, visited, tracked = _scan()
    assert tracked >= MIN_TRACKED, (
        "⛔ 已跟踪文件只数到 " + str(tracked) + " 个（下界 " + str(MIN_TRACKED) + "）"
        "⇒ ⭐ 很可能是 `git ls-files` 没跑起来（⛔ 不是「仓变小了」），本闸的通过无意义")
    assert visited > 0, "⛔ 一个文本文件都没扫到"
    assert len(refs) >= MIN_REFS, (
        "⛔ 只找到 " + str(len(refs)) + " 个被引用的 _digest 文件名（下界 " + str(MIN_REFS) + "）"
        "⇒ ⭐ 要么引用被删光了（那是大事），要么扫描器坏了")


def test_every_cited_digest_file_exists():
    """⭐ 核心断言：**每一个被引用的 `docs/_digest/X.md` 都必须在盘上**。"""
    refs, _v, _t = _scan()
    missing = {n: sorted(set(w)) for n, w in refs.items() if not (DIGEST / n).is_file()}
    assert not missing, (
        "⛔ 有 " + str(len(missing)) + " 个被引用的 `docs/_digest/` 文件【不存在】：\n  "
        + "\n  ".join("%s  ← 被 %s 引用" % (n, ", ".join(w[:3])) for n, w in sorted(missing.items()))
        + "\n⇒ ⭐ 后果：**引用它的源码读起来像「有依据」，而那个依据打不开** ——"
          "下一个人只能重推一遍，或盲信那个阈值。\n"
          "⇒ ⭐ 三条路（⛔ 不许静默）：⑴ 把产出放回该路径（⚠ 该目录已 gitignore ⇒ 不会进 git）；"
          "⑵ 若产出真的没了 ⇒ **改引用**（把源码里那句依据改成自己自足的说法）；"
          "⑶ 确认是占位符 ⇒ 加进本文件的 `PLACEHOLDERS` ✓")


def test_guard_fails_on_known_bad(tmp_path, monkeypatch):
    """⭐⭐ 自证：拿【已知坏样本】喂核心断言 ⇒ 必须真的红。

    ⚠ 做法：把 `DIGEST` 指向一个空目录（⛔ 不碰任何真文件、不删任何东西）
      ⇒ 所有被引用的名字都会「不存在」⇒ 断言必须抛。
    """
    me = __import__("sys").modules[__name__]
    monkeypatch.setattr(me, "DIGEST", tmp_path / "空目录")
    try:
        test_every_cited_digest_file_exists()
    except AssertionError as e:
        assert "不存在" in str(e), "⛔ 红了但不是因为核心断言：%s" % str(e)[:80]
        return
    raise AssertionError("⛔⛔ 目标目录全空却【没红】= 空满足！")


def test_guard_passes_when_everything_is_there(tmp_path, monkeypatch):
    """⭐⭐ 反向夹逼：**文件都在时必须绿** —— ⛔ 否则这道闸就是「恒红」，没人会看它。

    ⚠ 做法：把 `DIGEST` 指向一个临时目录，**把被引用的名字全部造出来**（空文件）
      ⇒ 断言必须**不抛**。⭐ 这证明它红的**唯一**原因是「缺文件」。
    """
    me = __import__("sys").modules[__name__]
    refs, _v, _t = _scan()
    assert refs, "⛔ 前提不成立：一个引用都没扫到"
    d = tmp_path / "digest"
    d.mkdir()
    for n in refs:
        (d / n).write_bytes(b"")           # ⭐ 只要「在」就行（本闸查的是存在性）
    monkeypatch.setattr(me, "DIGEST", d)
    test_every_cited_digest_file_exists()   # ⚠ 不抛才算过


def test_placeholder_list_cannot_be_inflated():
    """⭐⭐ 反向断言：`PLACEHOLDERS` ⛔ **不许被灌水** —— 那是这道闸唯一的静默通道。

    ⚠ 机制：`_scan()` 会把占位符表里的名字**在扫描时就跳过**
      ⇒ ⭐ 谁往那张表里加一个**真被引用的名字**，那份缺失就**永远不会红**。
    ⇒ ⭐ 判据 = **表必须是【一张显式的小表】**（`<= MAX_PLACEHOLDERS`）。
      要加名字 ⇒ 先改这个上界 ⇒ ⭐ **那一步是显式的、会被看见的**。
    """
    assert len(PLACEHOLDERS) <= MAX_PLACEHOLDERS, (
        "⛔ `PLACEHOLDERS` 有 " + str(len(PLACEHOLDERS)) + " 项（上界 " + str(MAX_PLACEHOLDERS) + "）\n"
        "⇒ ⚠ 这张表里的名字在扫描时被**整体跳过** ⇒ 它是一道**静默放行通道**。\n"
        "⇒ ⭐ 若你确实要加：先确认**那个名字不是被源码/账本真当依据引用的**；"
        "⚠ 然后**显式**把 `MAX_PLACEHOLDERS` 一起改大 —— ⛔ 别只加名字。")


def test_placeholder_guard_fails_on_known_bad(monkeypatch):
    """⭐⭐ 自证（上面那条）：把占位符表**灌水**（加一个真被引用的名字）⇒ 必须真的红。

    ⚠ 做法：`PLACEHOLDERS` 设成一个**远大于上界**的集合（⛔ 不碰真文件）。
    """
    me = __import__("sys").modules[__name__]
    # ⚠ 喂靶的规模**按上界现算**（⛔ 不写死 5）—— ⭐ 否则上界一抬，这条自证就变成假绿
    #   （⚠ 本笔正是这么发现的：我把 `MAX_PLACEHOLDERS` 从 4 抬到 5 之后，它当场红了 ✓）
    over = set("k%d.md" % i for i in range(MAX_PLACEHOLDERS + 1))
    monkeypatch.setattr(me, "PLACEHOLDERS", over)
    try:
        test_placeholder_list_cannot_be_inflated()
    except AssertionError as e:
        assert "静默放行通道" in str(e), "⛔ 红了但不是因为核心断言：%s" % str(e)[:80]
        return
    raise AssertionError("⛔⛔ 占位符表被灌到 5 项却【没红】= 那道反向断言恒真！")
