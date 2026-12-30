# -*- coding: utf-8 -*-
"""集成债闸 —— ⭐ **提交有没有落在【集成线】之外**（= 「债」的成因那一半）。

## 为什么是这条（2026-09-30 立；⭐ 形状由外部复核给，⚠ 我第一版查反了方向）

**病史**：默认分支曾落后 **169** 个提交，活全停在一个侧枝上（枝名却写着 `0922` 而装着 8 天的活）⇒
⭐ 债**线性增长**：169 → 231 → 522 → 699 → **1591 → 1618** ✓

⭐⭐ **判据 = 对每个本地分支 `b`（除集成线 `I`）断言 `git rev-list --count I..b == 0`**
· ⚠ **方向不能反**：⚠ 我第一版看的是 `b..I`（**集成线有而该分支没有的**），
  ⭐ **那是反的** —— 要抓的是「**该分支有而集成线没有的**」⇒ `I..b` ✓
· ⭐ **事故时**：`I=master`、`b=nightly/20260922-fixes` ⇒ `master..nightly` = **1618** ⇒ ⭐ **红** ✓
· ⭐ **今天**：`I=develop`、`b=master` ⇒ `develop..master` = **0** ⇒ ⭐ **绿** ✓
  （⚠ 而 `master` 落后 `develop` 39 个提交是**预期的** —— ⭐ 那正是这条闸**要抓的反面**：
   **「落后」正常，「分支含集成线所无的提交」才是债**）✓

## ⛔ 相邻守卫（⚠ 写清关系，⛔ 禁止写成「已有人守」）

· 相邻：`scripts/check_pending.py:448` `check_deploy_staleness`（它守「**跑着的代码是否最新**」= **后果**）
· 本条守：**提交是否落在集成线之外**（= **成因**）
· ⭐ **关系 = 相邻但不覆盖、不推出**：前者绿 **不推出** 本条绿；本条绿 **不推出** 前者绿 ✓
· ⛔ **禁止表述**：「已有部署新鲜度守卫，所以集成债有人守」✓

## ⚠ 两个有意的取舍（⛔ 不是漏写）

1. **集成线是【声明】的，⛔ 不是猜的**（`INTEGRATION_REF`）—— ⚠ 闸看不见「名字的语义」，
   只能看见**被显式声明的角色** ✓
2. **集成线不存在 ⇒ 红，⛔ 不是静默通过**（本仓明训：「**没跑 ≠ 通过**」）✓
"""
from __future__ import annotations

import subprocess
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent

# ⭐ 集成线（= 活必须落进去的那条线）。⚠ 改它是一次**决定**，⛔ 不是顺手改。
INTEGRATION_REF = "refs/heads/develop"


def _git(*args: str) -> str:
    # ⚠ timeout 的理由见 tests/test_deploy_freshness_gate.py::_rc 的说明
    #   （⛔ 无它 ⇒ 子进程挂住 = 整套 pytest 永久挂起且不报错；本文件在 pre-commit 常跑名单里）
    return subprocess.run(["git", "-C", str(ROOT), *args],
                          capture_output=True, text=True, encoding="utf-8",
                          timeout=120).stdout.strip()


def stranded(branches: dict[str, int]) -> list[tuple[str, int]]:
    """⭐ 纯函数（⚠ 抽出来就是为了能【喂靶】）：给定 {分支: I..分支 计数} ⇒ 落债的那些。

    ⚠ **判「计数 ≠ 0」而⛔ 不是「> 0」** —— ⭐ 因为**取不到计数时调用方给 `-1`**，
      而 `-1 > 0` 是假 ⇒ ⚠ 那样它会被**静默当成「不落债」**（⭐ 正是「没跑到 ≠ 通过」那个坑）。
    ⚠ 本仓 2026-09-30 实伤：我第一版写的就是 `> 0`，⭐ **是我自己的喂靶用例把它抓出来的** ✓
    ⚠ 只判**计数 ≠ 0** 的 ⇒ ⛔ 不在这里判「集成线在不在」（那是调用方的事，见 `test_*`）。"""
    return sorted(((b, n) for b, n in branches.items() if n != 0), key=lambda z: -z[1])


def test_integration_ref_is_declared_and_exists():
    """⛔ 集成线**必须显式存在** —— ⚠ 取不到 ⇒ 红（「没跑到」≠「通过」）。"""
    ref = _git("rev-parse", "--verify", INTEGRATION_REF)
    assert ref, (
        "⛔ 集成线 %s 不存在/取不到 ⇒ ⭐ 本条**不能通过**（⚠ 「没跑到」≠「通过」）\n"
        "   若集成线换了名字 ⇒ ⭐ 那是一次**决定**：先改 `INTEGRATION_REF` 并写进提交信息。" % INTEGRATION_REF)


def test_no_branch_holds_commits_the_integration_line_lacks():
    """⭐ 主判据：每个本地分支都不许含集成线所无的提交。"""
    heads = [h for h in _git("for-each-ref", "--format=%(refname)", "refs/heads/").split("\n") if h.strip()]
    # ⭐⭐ 下界断言（2026-09-30 加，⚠ 重跑 v5 一手指出：「主判据没有下界断言，
    #    空的分支表也会通过」）—— ⭐ 本仓明训：**一个「数出来的」闸必须断言下界**，
    #    否则它塌到 0 也全绿，而**它自己不知道** ✓
    assert heads, (
        "⛔ 读到 **0 个本地分支** ⇒ ⭐ 这是【读失败】，⛔ 不是「没落债」\n"
        "   ⚠ git 取不到时 `for-each-ref` 返回空串 ⇒ 若不断言，本条会**静默通过**（「没跑到 ≠ 通过」）")
    counts = {}
    for b in heads:
        if b == INTEGRATION_REF:
            continue
        out = _git("rev-list", "--count", "%s..%s" % (INTEGRATION_REF, b))
        counts[b] = int(out) if out.isdigit() else -1     # ⚠ 取不到 ⇒ -1 ⇒ 会红（⛔ 不静默当 0）
    bad = stranded(counts)
    assert not bad, (
        "⛔ 有分支含【集成线 %s 所无】的提交 ⇒ 活落在集成线之外（= 「债」的成因）：\n  %s\n"
        "   ⭐ 处置：把那些提交合进集成线（或确认它们本就该在别处）—— ⛔ 别把它们留着不管。"
        % (INTEGRATION_REF, "\n  ".join("%s ⇒ %d 个" % (b, n) for b, n in bad)))


# ── ⭐ 喂靶（本仓准则 10 / 「喂靶必须双向」）────────────────────────────────────
def test_feed_target_both_ways():
    """⭐ 既喂【已知该红的】，也喂【已知该绿的】—— ⚠ 只喂一侧等于没喂。"""
    # ⭐ 事故的真实形状（⚠ 逐字取自账本 A43 首记）：master..nightly = 1618
    assert stranded({"refs/heads/nightly/20260922-fixes": 1618}) == \
        [("refs/heads/nightly/20260922-fixes", 1618)], "⛔ 事故形状必须判红"
    # ⭐ 今天的真实形状：develop..master = 0
    assert stranded({"refs/heads/master": 0}) == [], "⛔ 今天的形状必须判绿"
    # ⚠ 边界：取不到计数（-1）⇒ ⛔ 也必须红（不是「当 0」）
    assert stranded({"refs/heads/x": -1}) == [("refs/heads/x", -1)], "⛔ 取不到 ⇒ 必须红"
    # ⚠ 混合：只报落债的那条
    assert stranded({"refs/heads/master": 0, "refs/heads/side": 3}) == [("refs/heads/side", 3)]
