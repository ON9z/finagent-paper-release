# -*- coding: utf-8 -*-
"""**只提交我声明的那些路径** —— 暂存面比声明多一个就拒（2026-09-24 建）。

## 为什么有它（**当晚两次实测事故**）

| # | 事故 | 机制 |
|---|---|---|
| ① | ⚠ 我为抓钩子全文跑了条 `git commit -F -`（内容只写 `dummy`）⇒ **它真的提交了**（41 个文件，⛔ 信息是垃圾） | ⚠ **`git commit` 提交的是【索引里的全部】**，⛔ 不是"我以为的那几个" |
| ② | ⚠ 刷写完快照后我跑 `git commit --no-verify`（信息只说快照）⇒ **卷走了另外 2 个文件** | ⚠ 我**忘了先把它们 unstage** |

⚠ **两次都不是"手滑"** —— ⚠ 是**同一个机制**：**索引是共享状态，而 `git commit` 不问你意图**。
⚠ 本项目准则 [04] 早就写着「`add` 之后不带路径提交会**卷走别人的暂存**」——
⚠ 而那两次卷走的是**我自己的**，⛔ 所以那條规矩**没有拦住我**（⚠ 它写的是"别人的"）。

## 它做什么

1. 读 `git diff --cached --name-only`（**索引里的全部**）
2. 与调用方**声明的路径**做**集合相等**比较
3. ⛔ **不相等 ⇒ 打印差集并拒绝**（exit 2），⛔ 不提交
4. ✅ 相等 ⇒ `git commit -F <msgfile>` —— ⚠⚠ **⛔ 不带路径**（见下）

   ⛔⛔ **2026-09-27 改：这里原来是「显式带路径」，而那正是本工具【结构性的洞】**（同侪 `<USER>-f5` 定位，我复现）：
   `git commit -- <pathspec>` 提交的是**【工作树】里这些路径的当前内容**，⛔ **不是索引**
   ⇒ ⭐ **上面两道内容级闸查的是【索引】，而提交取的是【工作树】—— 两个不是同一个对象**
   ⇒ ⚠ **`--expect-hunks` / `--expect-lines` 对它【结构上】拦不住**（⭐ 它一次性解释了当天全部四次「扫走别人的 hunk」）。
   ⇒ ⭐ **改成提交【索引】** ⇒ 闸与提交**终于看同一个对象**。
   ⚠ 「那卷走别人的【文件】怎么办」（下面事故①）⇒ ⭐ **上面第 2 条那道【路径集合】闸已经拦它**（它跑在提交之前）。
   ⭐ 即：**路径参数是【为防事故①加的】，而它恰好废掉了内容级闸** —— 两害相权，保闸。
   ⚠ 详细论证与复现见文件尾部 `git commit` 调用点上方那段注释。

⚠ **默认拒绝**：⛔ 不提供 `--allow-extra` 逃生口 —— ⚠ 那正是两次事故的入口。

## ⚠⚠ 2026-09-26 事故③：**路径集合相等，内容却是两个人的**

上面那两次（① 卷走 41 个文件 · ② 卷走自己 unstage 忘掉的 2 个）**都是路径级的**，
所以本脚本拦得住。⭐ **但还有第三种形状，它拦不住**：

| # | 事故 | 路径集合 | 内容 |
|---|---|---|---|
| ③ | **同一文件被两个会话并发编辑**，一方 `git add <那个文件>` ⇒ **把对方的 hunk 一并 stage** | ⚠ **完全相等**（就那一个路径）| ⛔ **是两个人的** |

⚠ 实测两次（另一会话 `<USER>-18` 记录 + 我复核）：**14:29 卷走 49 个 hunk** ·
**12:24 卷走我的 1 个 hunk**（提交显示「2 增 2 删」，而作者预期的是「1 增 1 删」）。
⭐ 根因：**本脚本比的是【路径集合】，对【同一文件内的他人内容】结构性失明。**

## ✅ 新增：`--expect-hunks <path>:<n>`（**可选**，可重复）

调用方**声明每个路径预期有几个 hunk**；本脚本用
`git diff --cached --unified=0 -- <path>` 数实际 hunk 数，**不等即拒**。
⭐ 上面那次事故里，作者预期 1 个、实际 2 个 ⇒ ⚠ **这条会当场拦下**。

⚠ **为什么做成可选而不是强制**：⛔ 强制会让**所有人**的旧调用形式立刻失败，
而「提交全挂」会被想办法绕过 —— 本仓 pre-commit 三道守卫**每道都自己给处方**，
就是为了不被绕。⇒ ⭐ **不传 ⇒ 行为与从前【逐字相同】**（零破坏）。

⚠ **它不是万能的**（⛔ 别当成 ownership 证明）：它只能发现「hunk 数变了」。
对方若恰好也改出**同样数量**的 hunk，本检查**看不见**。
⇒ 它是一道**便宜的早期告警**，⛔ 不是「谁写的」的判据。

用法:
    git add <paths...>                                  # 先 stage
    python scripts/git_commit_scoped.py msg.txt -- a.py b.py
    # 想加内容级闸（推荐：凡改【共享文件】时都加）：
    python scripts/git_commit_scoped.py msg.txt \
        --expect-hunks docs/backlog-master-20260917.md:1 -- docs/backlog-master-20260917.md
    # ⭐ 更严的一道（2026-09-27 加，同侪 `<USER>-f5` 提出）：**行号集合**。
    #   ⚠ 比上一条严在：**同一条被改两次 ⇒ 只出 1 个 hunk** ⇒ 只比【条数】会假绿。
    python scripts/git_commit_scoped.py msg.txt \
        --expect-lines docs/backlog-master-20260917.md:2408,2793 -- docs/backlog-master-20260917.md
    ⚠ 两个开关都是**可选**的：⛔ 不传 ⇒ 行为与从前逐字相同。

## ⛔⛔ N 必须【由意图导出】，⛔ 不许【由测量填回】

    ① 先写：我这一轮【打算改】哪几处（用符号名或行号，由我的意图产生）
    ② 由那份清单得出 N
    ③ 填进 --expect-hunks / --expect-lines
    ④ 跑 —— ⭐ 若它报「实际 != 声明」⇒ 那正是它在工作（有人混进来了）

⚠ 顺序反过来 ⇒ 本闸退化成一个 print 语句，而它【每一秒都看起来在工作】。
⚠ 2026-09-27 实测：**两个会话同一天各犯一次** —— 一次是**没跑它**，
  ⚠ 另一次（我）是**跑了、但喂的是【量到的】值**（`--expect-lines` 填成 `git diff` 量出来的集合
  ⇒ 「声明 == 实际」**恒真**）⇒ ⭐ **闸看起来在工作，实际什么都没挡**。
⚠ 这个「N 从哪来」本段是本类闸的**用法**，而最初的 docstring **只写了「传什么」** ——
  ⭐ 那就是上面两次都栽的**直接原因**（⚠ 工具的说明缺了半句，人就会用错它）。

⚠⚠ **一条限度（⛔ 别把它当 ownership 证明）**：它只知道【集合不等】、⛔ **不知道【谁写的】**；
  ⭐ 而**「别人的未提交改动被扫进我的提交」这件事，事后【无法】从历史里看回来**
  （一旦被烘进去，就不再出现在任何 diff 里）⇒ ⭐ **这类闸的效力只能【当场】证明，⛔ 不能事后追认。**
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def staged(repo: Path) -> list[str]:
    r = subprocess.run(["git", "diff", "--cached", "--name-only"], cwd=str(repo),
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return sorted(x.strip() for x in (r.stdout or "").splitlines() if x.strip())


def hunk_count(repo: Path, path: str) -> int:
    """该路径【已暂存】的 hunk 数。

    `--unified=0` 让每个改动块各自成一个 `@@`（⛔ 不合并相邻块）⇒ 计数才有意义。
    ⚠ 二进制文件没有 `@@` ⇒ 返回 0（此时本检查对它无话可说，照实如此）。
    """
    r = subprocess.run(["git", "diff", "--cached", "--unified=0", "--", path],
                       cwd=str(repo), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return sum(1 for ln in (r.stdout or "").splitlines() if ln.startswith("@@"))


def hunk_lines(repo: Path, path: str) -> list[int]:
    """该路径【已暂存】的 hunk 的【起始行号】列表（升序，可能重复 ⇒ 用集合比）。

    ⚠⚠ **为什么除了【条数】还要【行号】**（2026-09-27 加；同侪 `<USER>-f5` 提出，我采纳）：
    ⭐ **同一条被改两次 ⇒ 只出 1 个 hunk** ⇒ ⚠ **只比条数会【假绿】**
    （⚠ 而 `--unified=0` 下**行号仍然分得开**，所以行号集合看得见它）。
    ⚠ 而且它顺带解掉一个日常困扰：⭐ **你声明不出条数，是因为你改了同一文件的多处** ——
      行号集合下那几处是【逐个列出来的】，⭐ 你能一眼看出**哪几个是自己的**。

    ⚠ 限度（照实）：⛔ **二进制文件没有 `@@`** ⇒ 返回 `[]` ⇒ 此时本检查对它**无话可说**
    （⭐ 这与 `hunk_count` 的限度同源，⛔ 不是新洞）。
    """
    r = subprocess.run(["git", "diff", "--cached", "--unified=0", "--", path],
                       cwd=str(repo), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out: list[int] = []
    for ln in (r.stdout or "").splitlines():
        if ln.startswith("@@"):
            m = re.match(r"@@ -(\d+)", ln)
            if m:
                out.append(int(m.group(1)))
    return out


def main(argv: list[str]) -> int:
    # ⚠ `--repo` 让本脚本能在【临时仓库】里被测（R10：git 写操作必须在 worktree/clone 里测）
    repo = ROOT
    if argv and argv[0] == "--repo":
        repo, argv = Path(argv[1]).resolve(), argv[2:]
    if "--" not in argv:
        print("用法: git_commit_scoped.py [--repo DIR] <msgfile> -- <path>...", file=sys.stderr)
        return 2
    i = argv.index("--")
    if i == 0:
        print("⚠ 缺 msgfile（`--` 前必须给一个消息文件）", file=sys.stderr)
        return 2
    msgfile, declared = argv[0], sorted(argv[i + 1:])

    # ⚠⚠ 2026-09-26 加：**可选**的内容级闸（见模块 docstring「事故③」）。
    #    解析 `--expect-hunks <path>:<n>`（可重复，可出现在 `--` 前或后）。
    #    ⛔ 不传 ⇒ 下面这段整个跳过 ⇒ 行为与从前逐字相同（零破坏）。
    expect: dict[str, int] = {}
    expect_lines: dict[str, list[int]] = {}
    rest: list[str] = []
    j = 0
    while j < len(argv):
        a = argv[j]
        if a == "--expect-hunks":
            j += 1
            if j >= len(argv) or ":" not in argv[j]:
                print("⛔ --expect-hunks 需要 `<path>:<n>` 形式", file=sys.stderr)
                return 2
            p, _, n = argv[j].rpartition(":")
            try:
                expect[p] = int(n)
            except ValueError:
                print(f"⛔ --expect-hunks 的 hunk 数不是整数: {n!r}", file=sys.stderr)
                return 2
        elif a == "--expect-lines":
            # ⚠⚠ 2026-09-27 加（同侪提出、我实现）：**可选**的【行号集合】闸。
            #    ⭐ 它补的是 `--expect-hunks` 的假绿面：**同一条改两次 ⇒ 只出 1 个 hunk**。
            #    格式 `<path>:<n1,n2,...>`（可重复，可出现在 `--` 前或后）。
            #    ⛔ 不传 ⇒ 整段跳过 ⇒ 行为与从前逐字相同。
            j += 1
            if j >= len(argv) or ":" not in argv[j]:
                print("⛔ --expect-lines 需要 `<path>:<n1,n2,...>` 形式", file=sys.stderr)
                return 2
            p, _, ns = argv[j].rpartition(":")
            try:
                expect_lines[p] = sorted({int(x) for x in ns.split(",") if x.strip()})
            except ValueError:
                print(f"⛔ --expect-lines 的行号不是整数: {ns!r}", file=sys.stderr)
                return 2
        else:
            rest.append(a)
        j += 1
    if expect or expect_lines:      # ⚠⚠ 2026-09-27：两个开关【任一】出现都要重定位 `--`
        # ⚠ `--expect-hunks` 可以出现在 `--` 的**任一侧**（我都支持），
        #   所以这里把它摘掉后**重新定位 `--`**：`--` 前是 msgfile、后是路径。
        #   ⚠ 我第一版写成 `rest[0]` 当 msgfile —— ⛔ 那在 `--expect-hunks` 位于
        #   `--` **之前**时会把 `'--'` 当成消息文件（实测踩到，已在临时仓库里验过）。
        if "--" not in rest:
            print("⛔ 解析 --expect-hunks 后找不到 `--`", file=sys.stderr)
            return 2
        k = rest.index("--")
        if k == 0:
            print("⚠ 缺 msgfile（`--` 前必须给一个消息文件）", file=sys.stderr)
            return 2
        msgfile, declared = rest[0], sorted(rest[k + 1:])
    if not declared:
        print("⛔ 声明了 0 个路径 —— ⚠ 拒绝（那正是 `git commit` 卷走全部的形状）", file=sys.stderr)
        return 2

    st = staged(repo)
    extra = sorted(set(st) - set(declared))      # ⚠ 索引里【多】出来的
    missing = sorted(set(declared) - set(st))    # ⚠ 声明了却没 stage

    if extra or missing:
        print("=" * 66)
        print("⛔ COMMIT REFUSED: 暂存面 ≠ 我声明的路径")
        print(f"  索引里共 {len(st)} 个 · 我声明 {len(declared)} 个")
        if extra:
            print(f"\n  ⚠ 索引里【多】出来 {len(extra)} 个（⛔ 会被卷走）:")
            for p in extra[:20]:
                print(f"      + {p}")
            if len(extra) > 20:
                print(f"      … 另 {len(extra) - 20} 个")
        if missing:
            print(f"\n  ⚠ 声明了但【没 stage】的 {len(missing)} 个:")
            for p in missing[:20]:
                print(f"      - {p}")
        print("\n  ⇒ 修：`git reset HEAD -- <多出来的>` 或补 `git add <缺的>`，再跑一次。")
        print("=" * 66)
        return 2

    # ── ⚠⚠ 内容级闸（只在调用方显式给了 --expect-hunks 时生效）──────────────
    #    ⭐ 目的：发现「路径集合相等、但内容里混进了别人的 hunk」（docstring 事故③）。
    if expect:
        bad: list[tuple[str, int, int]] = []
        for p in sorted(expect):
            if p not in set(declared):
                print(f"⚠ --expect-hunks 里的 {p!r} 不在声明的路径里 ⇒ 拒（声明要自洽）",
                      file=sys.stderr)
                return 2
            actual = hunk_count(repo, p)
            if actual != expect[p]:
                bad.append((p, expect[p], actual))
        if bad:
            print("=" * 66)
            print("⛔ COMMIT REFUSED: 某个路径的【hunk 数】与声明不符")
            print("   ⚠ 最常见的成因是【同一个文件被两个写者改过】——")
            print("     那种情况路径集合会完全相等，所以上面那道闸**结构性看不见**它。")
            print("   ⚠⚠ 但⛔ 别据此就断定「多出来的都是别人的」：")
            print("     ⭐ 它只知道【数对不上】，不知道【谁写的】——")
            print("     你自己在同一文件里改了 N 处，同样会数对不上（⚠ 我建这条闸当天就被自己绊住）。")
            for p, want, got in bad:
                print(f"\n  ⚠ {p}")
                print(f"      你声明 {want} 个 hunk，索引里实际 {got} 个"
                      + (f"（多 {got - want} 个）" if got > want else "（少 ⇒ 你漏 stage 了）"))
            print("\n  ⇒ 先看清楚多出来的是什么：")
            for p, _, _ in bad:
                print(f"      git diff --cached --unified=0 -- {p}")
            print("  ⇒ 是你的就改 --expect-hunks 的数并【在提交信息里署名对方】；")
            print("     不是你的就把它退回：git reset HEAD -- <那个文件>（⚠ 会连你自己的也退，")
            print("     所以更稳的做法是先把你的那段取出来、退干净、再单独 add 回去）。")
            print("=" * 66)
            return 2

    # ── ⚠⚠ 内容级闸之二：【行号集合】（只在给了 --expect-lines 时生效）──────────
    #    ⭐ 补的是上面那道闸的【假绿面】：**同一条被改两次 ⇒ 只出 1 个 hunk**
    #      ⇒ 只比条数会放行（⚠ 而 `--unified=0` 下行号分得开）。
    if expect_lines:
        bad2: list[tuple[str, list[int], list[int]]] = []
        for p in sorted(expect_lines):
            if p not in set(declared):
                print(f"⚠ --expect-lines 里的 {p!r} 不在声明的路径里 ⇒ 拒（声明要自洽）",
                      file=sys.stderr)
                return 2
            actual = sorted(set(hunk_lines(repo, p)))
            if actual != sorted(set(expect_lines[p])):
                bad2.append((p, sorted(set(expect_lines[p])), actual))
        if bad2:
            print("=" * 66)
            print("⛔ COMMIT REFUSED: 某个路径的【已暂存 hunk 行号集合】与声明不符")
            print("   ⚠⚠ 这比只比【条数】严：⭐ 同一条被改两次时条数不变，而行号集合看得出来。")
            print("   ⚠ 但⛔ 它【仍然】只知道【集合不等】，不知道【谁写的】——")
            print("     多出来的那些行号，可能是别人的 hunk，也可能是你自己改了别处。")
            for p, want, got in bad2:
                print(f"\n  ⚠ {p}")
                print(f"      你声明 {want}")
                print(f"      实际     {got}")
                extra = [x for x in got if x not in want]
                missing = [x for x in want if x not in got]
                if extra:
                    print(f"      ⭐ 多出来的行号 = {extra}  ⇒ 先看清它们是什么：")
                    print(f"          git diff --cached --unified=0 -- {p} | grep -E '^@@ -({'|'.join(map(str, extra))})'")
                if missing:
                    print(f"      ⚠ 少了你声明的 = {missing}  ⇒ 你可能漏 stage 了")
            print("\n  ⇒ 是你的就改 --expect-lines 并【在提交信息里署名对方】；")
            print("     不是你的就按上面那条路退回。")
            print("=" * 66)
            return 2

    # ⛔⛔ 2026-09-27 **去掉 `-- <paths>`** —— ⭐ 这是本工具【结构性】的一个洞（同侪 `<USER>-f5` 定位，我**复现**后改）。
    #
    # ## 为什么（⚠ 我实测，⛔ 不是推断）
    #   `git commit -- <pathspec>` 提交的是**【工作树】里这些路径的当前内容**，⛔ **不是索引**。
    #   ⇒ ⭐ **上面两道内容级闸查的是【索引】，而提交取的是【工作树】—— 两个不是同一个对象。**
    #   ⚠ 于是 `--expect-hunks` / `--expect-lines` 对它**【结构上】拦不住**：
    #     索引里 1 个 hunk（我的）⇒ 闸放行 ⇒ ⚠ 而提交把工作树上的【第 2 个】（别人的在飞）也带走。
    #   ⭐ 复现（临时仓库，可重跑）：索引 1 个 hunk / 工作树 2 个 ⇒ `git commit -- f.txt` ⇒
    #     **进来 2 个**（两个改动都在新提交里）。
    #
    # ## 改法（⭐ 同侪提的，我采纳）
    #   ⛔ **不带路径** ⇒ `git commit -F <msgfile>` = **提交【索引】** ⇒ ⭐ 闸与提交**终于看同一个对象**。
    #   ⚠ 那「卷走别人的文件」怎么办（本文件 docstring 事故①）？⇒ ⭐ **上面那道【路径集合】闸已经拦它**
    #     （「暂存面 ≠ 我声明的路径」⇒ 拒），而它**跑在提交之前** ⇒ ⛔ 不需要靠路径参数来防。
    #   ⭐ 即：**路径参数是【为防事故①加的】，而它恰好废掉了内容级闸** —— 两害相权，保闸。
    #
    # ⚠ 限度照旧：⭐ 它仍然只保证「**索引 == 我声明的**」，⛔ **不保证「索引里的都是我写的」**
    #   （⚠ 那需要 hunk 级 stage，本工具不做）。
    r = subprocess.run(["git", "commit", "-F", str(msgfile)],
                       cwd=str(repo), text=True, encoding="utf-8", errors="replace")
    return r.returncode


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
