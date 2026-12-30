# -*- coding: utf-8 -*-
"""`git_commit_scoped.py` —— 「暂存面 ≠ 我声明的路径就拒」（2026-09-24）。

## ⚠ 本文件守什么
⚠ **守的是【今晚两次真实事故】的形状**，⛔ 不是"脚本能跑"：

| # | 事故 | 形状 |
|---|---|---|
| ① | `git commit -F -`（信息写 `dummy`）**真的提交了 41 个文件** | ⚠ 索引里比"我以为的"多 |
| ② | 刷快照后 `git commit --no-verify`（信息只说快照）**卷走另 2 个文件** | ⚠ 同上 |

⚠ **本项目的准则 [04]** 写的是「会**卷走别人的**暂存」—— ⚠ 而那两次卷走的是**我自己的**
⇒ ⚠ **那条规矩没拦住我**（⚠ 它防的是"别人"，而事故是"我自己"）✔
⇒ ⭐ 所以本测试**两条都夹**：**多出来的必须红** · **正好相等的必须绿**。

⚠ R10：**git 写操作在 `tmp_path` 的独立仓库里测**，⛔ 不碰生产仓库。
"""

from __future__ import annotations

import importlib.util as iu
import subprocess
import sys
import pathlib as P

import pytest

ROOT = P.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

_spec = iu.spec_from_file_location("gcscoped", ROOT / "scripts" / "git_commit_scoped.py")
m = iu.module_from_spec(_spec)          # type: ignore[arg-type]
_spec.loader.exec_module(m)             # type: ignore[union-attr]


def _repo(tmp_path: P.Path) -> P.Path:
    """⚠ 独立临时仓库（R10）—— ⛔ 绝不指向生产仓库。"""
    r = tmp_path / "r"
    r.mkdir()
    for c in (["init", "-q"], ["config", "user.email", "t@t"],
              ["config", "user.name", "t"], ["config", "commit.gpgsign", "false"]):
        subprocess.run(["git", *c], cwd=str(r), capture_output=True)
    for n in ("a.txt", "b.txt", "c.txt"):
        (r / n).write_text("x", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=str(r), capture_output=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=str(r), capture_output=True)
    return r


def _write_msg(tmp_path: P.Path, text: str = "msg") -> P.Path:
    p = tmp_path / "msg.txt"
    p.write_text(text, encoding="utf-8")
    return p


def _head(repo: P.Path) -> str:
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(repo),
                          capture_output=True, text=True, encoding="utf-8").stdout.strip()


def _files_in_head(repo: P.Path) -> list[str]:
    r = subprocess.run(["git", "show", "--name-only", "--format=", "HEAD"],
                       cwd=str(repo), capture_output=True, text=True, encoding="utf-8")
    return sorted(x.strip() for x in r.stdout.splitlines() if x.strip())


# ───────── ⭐ 已知坏：暂存面比声明多（= 今晚两次事故的形状） ─────────

def test_REFUSES_when_index_has_MORE_than_declared(tmp_path):
    """⚠⚠ **回归锁（本条最重要）**：暂存 3 个、只声明 2 个 ⇒ ⚠ **必须拒绝且【不产生提交】**。

    ⚠ 这正是 `dummy`（41 文件）与「快照卷走 2 文件」的形状 ——
       ⚠ 两次我都**以为**只有自己声明的那几个在索引里。
    """
    r = _repo(tmp_path)
    head_before = _head(r)
    for n in ("a.txt", "b.txt", "c.txt"):          # ⚠ 三个都改并 stage
        (r / n).write_text("changed", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=str(r), capture_output=True)

    rc = m.main(["--repo", str(r), str(_write_msg(tmp_path)), "--", "a.txt", "b.txt"])
    assert rc == 2, f"⚠ 竟然没拒绝（rc={rc}）—— 它会卷走 c.txt"
    assert _head(r) == head_before, "⚠ 拒绝了却还是提交了"


def test_REFUSES_when_declared_but_not_staged(tmp_path):
    """⚠ 反向：声明了 3 个而只 stage 2 个 ⇒ 也必须拒（⛔ 否则"声明的"与"提交的"又不一致）。"""
    r = _repo(tmp_path)
    (r / "a.txt").write_text("c", encoding="utf-8")
    (r / "b.txt").write_text("c", encoding="utf-8")
    subprocess.run(["git", "add", "a.txt", "b.txt"], cwd=str(r), capture_output=True)
    rc = m.main(["--repo", str(r), str(_write_msg(tmp_path)), "--", "a.txt", "b.txt", "c.txt"])
    assert rc == 2


# ───────── 反向：正好相等 ⇒ 必须成功，且【只】提交声明的 ─────────

def test_ACCEPTS_when_exactly_equal(tmp_path):
    """⚠ **双向夹逼的另一半**：暂存面 == 声明 ⇒ ⚠ 必须 **rc=0** 且 `HEAD` 里**只有**那两个。"""
    r = _repo(tmp_path)
    (r / "a.txt").write_text("c1", encoding="utf-8")
    (r / "b.txt").write_text("c2", encoding="utf-8")
    subprocess.run(["git", "add", "a.txt", "b.txt"], cwd=str(r), capture_output=True)

    rc = m.main(["--repo", str(r), str(_write_msg(tmp_path, "ok")), "--", "a.txt", "b.txt"])
    assert rc == 0, f"⚠ 正好相等却被拒（rc={rc}）"
    assert _files_in_head(r) == ["a.txt", "b.txt"], "⚠ 提交的内容不是声明的那些"
    # ⚠ 而 c.txt **不该**在 HEAD 里（它没被 stage，也没被声明）
    assert "c.txt" not in _files_in_head(r)


# ───────── 边界 ─────────

def test_REFUSES_zero_declared(tmp_path):
    """⚠ 声明 0 个路径 ⇒ 拒 —— ⚠ 因为 `git commit` 那时会提交**索引里的全部**（正是事故形状）。"""
    r = _repo(tmp_path)
    (r / "a.txt").write_text("c", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=str(r), capture_output=True)
    assert m.main(["--repo", str(r), str(_write_msg(tmp_path)), "--"]) == 2


def test_REFUSES_missing_msgfile(tmp_path):
    """⚠ `--` 前没给消息文件 ⇒ 拒（⛔ 不许退化成"用默认消息提交"）。"""
    r = _repo(tmp_path)
    assert m.main(["--repo", str(r), "--", "a.txt"]) == 2


def test_REFUSES_no_double_dash(tmp_path):
    """⚠ 没有 `--` ⇒ 拒（⛔ 不许猜哪一段是路径）。"""
    r = _repo(tmp_path)
    assert m.main(["--repo", str(r), "msg.txt"]) == 2
