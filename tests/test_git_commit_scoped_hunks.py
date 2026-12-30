# -*- coding: utf-8 -*-
"""`git_commit_scoped.py` 的**内容级闸** `--expect-hunks`（2026-09-26 事故③）。

## 它防什么

该脚本原来只比**路径集合**。而「同一文件被两个会话并发编辑」时：
⭐ **路径集合完全相等**，⛔ 但内容里混进了**别人的 hunk**
⇒ ⚠ 那道闸**结构性看不见**它。

实测两次（另一会话 `<USER>-18` 的记录 + 我复核）：
**14:29 卷走 49 个 hunk** · **12:24 卷走我的 1 个 hunk**
（提交 `23dae4e` 显示「2 增 2 删」，而作者预期「1 增 1 删」）。

## ⚠⚠ 本文件的规矩：**git 写操作一律在【临时仓库】里做**

⭐ 这是该脚本 docstring 自己写的（R10）：所以每个用例都在 `tmp_path` 里
`git init`，并用它自己的 `--repo` 参数指过去。
⛔ **绝不在本仓库上跑这些用例** —— 那会真的动到共享索引。

## ⚠ 它不是 ownership 证明

它只发现「hunk 数变了」。对方恰好改出**同样数量**的 hunk ⇒ 本检查看不见。
⇒ 一道**便宜的早期告警**，⛔ 不是「谁写的」的判据。
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "git_commit_scoped.py"
PY = sys.executable


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=str(repo), check=True,
                   capture_output=True, text=True, encoding="utf-8", errors="replace")


def _run(repo: Path, *args: str) -> tuple[int, str]:
    """跑被测脚本；⚠ 全程 `--repo <tmp>` ⇒ 绝不动真仓库。"""
    r = subprocess.run([PY, "-X", "utf8", str(SCRIPT), "--repo", str(repo), *args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout or "") + (r.stderr or "")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    d = tmp_path / "r"
    d.mkdir()
    _git(d, "init", "-q", ".")
    _git(d, "config", "user.email", "t@t")
    _git(d, "config", "user.name", "t")
    (d / "shared.md").write_text("a1\na3\n", encoding="utf-8")
    _git(d, "add", "-A")
    _git(d, "commit", "-qm", "base")
    (d / "msg.txt").write_text("msg\n", encoding="utf-8")
    return d


def _stage_two_hunks(repo: Path) -> None:
    """⭐ 造**真实发生过的那次**的形状：同一文件里两个互不相邻的 hunk。

    ⚠ 取真实形状而不是合成形状 —— 准则是「拿你看见过的那一次失败造守卫」，
    真实样本比合成样本更能证明它会红。
    """
    (repo / "shared.md").write_text("a1\nA78段\na3\n#116段\n", encoding="utf-8")
    _git(repo, "add", "--", "shared.md")


def _hunks(repo: Path, path: str) -> int:
    r = subprocess.run(["git", "diff", "--cached", "--unified=0", "--", path],
                       cwd=str(repo), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return sum(1 for ln in r.stdout.splitlines() if ln.startswith("@@"))


def test_fixture_really_has_two_hunks(repo):
    """⚠ 先证明【靶子成立】—— 若这一步不成立，下面 ① 的绿就是假的。"""
    _stage_two_hunks(repo)
    assert _hunks(repo, "shared.md") == 2, "⛔ 靶子没造成两个 hunk"


# ── ① ⭐ 已知坏样本（真实那次）：只声明 1 个 hunk ⇒ 必须拒 ──────────────
def test_declared_one_hunk_but_two_staged_is_refused(repo):
    _stage_two_hunks(repo)
    rc, out = _run(repo, "--expect-hunks", "shared.md:1", "msg.txt", "--", "shared.md")
    assert rc == 2, "⛔ 混进了别人的 hunk 却放行 —— 事故③ 未拦住。输出：\n%s" % out
    assert "hunk 数" in out, out
    assert "2" in out and "1" in out, "⛔ 没说清「声明几个、实际几个」：\n%s" % out


# ── ② ✅ 反向：两个都知道 ⇒ 必须放行（⛔ 别把闸做成「有多个 hunk 就拒」）──
def test_declared_two_hunks_is_allowed(repo):
    _stage_two_hunks(repo)
    rc, out = _run(repo, "--expect-hunks", "shared.md:2", "msg.txt", "--", "shared.md")
    assert rc == 0, "⛔ 正常提交被误拦：\n%s" % out


# ── ③ ⭐⭐ 不传 ⇒ 行为与从前【逐字相同】（这是它不破坏别人的全部理由）──
def test_without_the_flag_behaviour_is_unchanged(repo):
    _stage_two_hunks(repo)
    rc, _ = _run(repo, "msg.txt", "--", "shared.md")
    assert rc == 0, "⛔ 不传 --expect-hunks 时行为变了 —— 那会让所有人的旧调用挂掉"


# ── ④ ⭐ 原有那道【路径级】闸没被削弱 ────────────────────────────────
def test_path_level_gate_still_refuses_extra_paths(repo):
    _stage_two_hunks(repo)
    (repo / "extra.py").write_text("x\n", encoding="utf-8")
    _git(repo, "add", "--", "extra.py")
    rc, out = _run(repo, "msg.txt", "--", "shared.md")      # ⛔ 没声明 extra.py
    assert rc == 2, "⛔ 路径级闸被削弱了：\n%s" % out
    assert "多" in out


# ── ⑤ ⚠ 声明了没 stage 的路径 ⇒ 也拒（声明要自洽）────────────────────
def test_expect_hunks_for_undeclared_path_is_refused(repo):
    _stage_two_hunks(repo)
    rc, out = _run(repo, "--expect-hunks", "shared.md:2", "msg.txt", "--", "shared.md")
    assert rc == 0
    # 换一个：声明里没这个路径
    (repo / "g.md").write_text("g\n", encoding="utf-8")
    _git(repo, "add", "--", "g.md")
    rc2, out2 = _run(repo, "msg.txt", "--expect-hunks", "g.md:1", "--", "shared.md")
    assert rc2 == 2, "⛔ --expect-hunks 指向了未声明的路径却放行：\n%s" % out2


# ── ⑥ ⚠ 参数形态错了要拒，⛔ 别静默当成路径 ────────────────────────────
@pytest.mark.parametrize("bad", ["shared.md", "shared.md:x"])
def test_malformed_expect_hunks_is_refused(repo, bad):
    _stage_two_hunks(repo)
    rc, out = _run(repo, "--expect-hunks", bad, "msg.txt", "--", "shared.md")
    assert rc == 2, "⛔ 形态错却没拒：%r\n%s" % (bad, out)


# ══════════════════════════════════════════════════════════════════════════
# ⑦ ⛔⛔ 2026-09-27 **结构性的一条**：提交必须取【索引】，⛔ 不是【工作树】
#
# ## 它防什么（⚠ 同侪 `<USER>-f5` 定位，**我复现**后改的）
#   `git commit -- <pathspec>` 提交的是**【工作树】里这些路径的当前内容**，⛔ **不是索引**
#   ⇒ ⭐ **上面所有内容级闸查的是【索引】，而提交取的是【工作树】—— 两个对象不同**
#   ⇒ ⭐ **`--expect-hunks` / `--expect-lines` 对它【结构上】拦不住**：
#     索引 1 个 hunk（我的）⇒ 闸放行 ⇒ ⚠ 而提交把**工作树上未暂存的别人的**也带走。
#
# ⭐ **这一条同时解释了两起事故**（`27d559a` 我扫走它的行 `14` · `62b5cd9` 它扫走我的 `A117`）。
#
# ## 修法
#   ⛔ 提交不带路径 ⇒ `git commit -F <msgfile>` = **提交索引** ⇒ ⭐ 闸与提交终于看同一个对象。
#   ⚠ 「那卷走别人的【文件】怎么办」⇒ ⭐ **上面那道【路径集合】闸已经拦它**（它跑在提交之前）。
# ══════════════════════════════════════════════════════════════════════════

def test_commit_takes_the_index_not_the_working_tree(repo):
    """⭐⭐ **本组核心**：索引 1 个 hunk、工作树 2 个 ⇒ **提交只许带走索引那 1 个。**

    ⚠ 拿【真实发生过的形状】造样本（⚠ 与本文件其余用例同法）：
    一个人 stage 了一处，另一个人在**同一文件**上还有**未暂存**的一处。
    """
    # 索引: 第 1 行（我 stage 的）
    (repo / "shared.md").write_text("A1\na3\n", encoding="utf-8")
    _git(repo, "add", "--", "shared.md")
    # 工作树: 再多一处（**未** stage —— 模拟"别人的在飞"）
    (repo / "shared.md").write_text("A1\na3\nC3\n", encoding="utf-8")

    assert _hunks(repo, "shared.md") == 1, "前提：索引里应恰好 1 个 hunk"

    rc, out = _run(repo, "--expect-hunks", "shared.md:1", "msg.txt", "--", "shared.md")
    assert rc == 0, f"⛔ 应放行（索引确实是 1 个）:\n{out}"

    # ⭐ 断言提交里【只有索引那一个】
    r = subprocess.run(["git", "show", "--unified=0", "HEAD", "--", "shared.md"],
                       cwd=str(repo), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    added = [ln for ln in r.stdout.splitlines()
             if ln.startswith("+") and not ln.startswith("+++")]
    assert len(added) == 1, (
        "⛔⛔ 提交带走了【未暂存】的那半 ⇒ `git commit` 取的是工作树。\n"
        f"      实际带走的行 = {added}\n{r.stdout[:600]}")
    assert "C3" not in r.stdout, "⛔ 未暂存的 C3 进了提交 ⇒ 正是本组要防的"


def test_path_level_gate_still_catches_extra_staged_paths(repo):
    """⚠ **反向**：去掉路径参数后，「**索引里多了没声明的路径**」仍必须被拦。

    ⭐ 这条证明「保闸」这个取舍是安全的 —— 事故①（卷走别人的文件）**没有**被放回来。
    """
    (repo / "extra.md").write_text("x\n", encoding="utf-8")
    _git(repo, "add", "-A")                      # ⚠ 把 extra.md 也 stage 了，但**不声明**它
    rc, out = _run(repo, "msg.txt", "--", "shared.md")
    assert rc == 2, f"⛔ 索引里多了没声明的路径却没拦:\n{out}"
    assert "extra.md" in out
