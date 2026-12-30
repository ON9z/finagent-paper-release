# -*- coding: utf-8 -*-
"""⭐ 探针 · 候选#1「grep -E 的 `.` 按【字节】还是按【字符】」—— 默认 env 下的静默漏匹配。

**只读**：不写任何文件（夹具走 stdin，⛔ 不落临时文件）。

口径（可复跑）：**GNU grep 的 `.` 在【locale 未设 / LC_ALL=C】时按【字节】**，
`LC_ALL=C.UTF-8` 时按【字符】。本机 `env | grep -cE '^(LANG|LC_)'` == **0**
⇒ 默认走**字节**语义 ⇒ 跨 CJK 的 `.{0,N}` 静默漏匹配，而**空输出/低计数看起来像「不存在」**。

双向夹逼（⛔ 只验一个方向 ⇒ 探针可能恒真）：
  · **松弛方向**：`C.UTF-8` 必须**多**命中（证明 `.` 确实按字符走）；
  · **收紧方向**：`C` 必须**少**命中，且漏掉的那一行 = **已知长间隔样本**（逐行点名，⛔ 不只看总数）。

⛔ 若两 locale 数相同 ⇒ 本探针恒真 ⇒ 打印 `[VACUOUS]` 并 `rc=2`（⛔ 不静默通过）。

用法：`python -X utf8 scripts/_probe_locale_dot_20261016.py`
"""
from __future__ import annotations

import os
import pathlib
import shlex
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 仓内**既有**判据原文（docs/audit-20261011/falseneg-audit-20261011.md:2271「逐件应 0」）
PAT = r"因子.{0,6}(死亡|已死|判死|FAIL|证伪|无alpha|无效)|因子失效"

# 已知长间隔样本：间隔 = 6 个 CJK 字 = 18 字节 > 6 ⇒ 字节语义下**必须漏**
FIXTURE = "因子已经完完全全死亡\n因子已死\n因子A死亡\n"

VERDICT_GLOB = "docs/audit-staleness-20260925/deepseek-*verdict*.md"


def _env(lc: str | None) -> dict:
    e = dict(os.environ)
    for k in ("LC_ALL", "LANG", "LC_CTYPE"):
        e.pop(k, None)
    if lc:
        e["LC_ALL"] = lc
    # ⚠ 2026-10-16 实伤：本机 MSYS/Git-Bash 会把 `.{0,6}(` 这类参数**当路径/花括号展开**
    #   （实测报 `grep: 因子.6(…): No such file or directory` 且 **rc=2 → 我把它读成 0 行**）
    #   ⇒ 关掉 argv 转换；且**必须检查 rc**（见下）否则「打不开文件」与「0 命中」长得一样。
    e["MSYS_NO_PATHCONV"] = "1"
    e["MSYS2_ARG_CONV_EXCL"] = "*"
    return e


def _run(argv: list[str], inp: str | None, lc: str | None) -> subprocess.CompletedProcess:
    """⚠ 一律经 `bash -c` + `shlex.quote`：MSYS 的运行时会给**native 程序的 argv** 做通配/花括号
    展开（实测把 `.{0,6}(` 拆成 `因子.6(…)` ⇒ 被当文件名 ⇒ `No such file or directory`，
    ⚠ 而 rc=2 若被忽略就**长得像 0 命中**）⇒ 把模式关进 shell 引号里，并**检查 rc**。"""
    p = subprocess.run(["sh", "-c", " ".join(shlex.quote(x) for x in argv)],
                       input=inp, capture_output=True, text=True,
                       encoding="utf-8", cwd=REPO, env=_env(lc))
    if p.returncode not in (0, 1):          # 0=有命中 · 1=无命中 · ⛔ 其余一律是**工具故障**
        raise RuntimeError("grep 异常 rc=%s · argv=%s · stderr=%s"
                           % (p.returncode, argv, (p.stderr or "").strip()[:200]))
    return p


def grep(pat: str, args: list[str], inp: str | None = None, lc: str | None = None) -> str:
    """⛔ 不用 `grep -c`（它给 stdin 加 `(standard input):` 前缀 ⇒ 解析会静默塌成 0）；数行。"""
    p = _run(["grep", "-E", pat] + args, inp, lc)
    return str(len([ln for ln in (p.stdout or "").splitlines() if ln.strip()]))


def grep_lines(pat: str, args: list[str], inp: str | None = None, lc: str | None = None) -> list[str]:
    p = _run(["grep", "-nE", pat] + args, inp, lc)
    return [ln for ln in (p.stdout or "").splitlines() if ln.strip()]


def _assert_pipe() -> None:
    """⭐ 前置自检：证明**管道真的接通了**。⛔ 不做出这一步 ⇒ 下面所有「0 命中」都判不了
    （本机实测：从 python 里 spawn `bash -c cat` **收不到 stdin**（rc=1、空输出），`sh -c` 正常
     —— 「工具没接到料」与「内容里没有」长得一模一样）。"""
    probe = "__PIPE_SENTINEL__\n"
    p = subprocess.run(["sh", "-c", "cat"], input=probe, capture_output=True,
                       text=True, encoding="utf-8")
    if p.stdout != probe:
        raise RuntimeError("⛔ 管道未接通：`sh -c cat` 回显 = %r ⇒ 本次所有计数都不可信，停"
                           % (p.stdout or "")[:40])


def main() -> int:
    _assert_pipe()
    n_lc = str(sum(1 for k in os.environ if k.startswith(("LANG", "LC_"))))
    print("=" * 78)
    print("⭐ 探针 #1：`.` 的字节/字符语义（默认 env 下 locale 变量个数 = %s）" % n_lc)
    print("=" * 78)
    if n_lc != "0":
        print("⚠ 本机 locale 变量非 0 ⇒ 默认语义可能不是字节 ⇒ 下面的对照需重读")

    # ── 夹具：两个方向 ──────────────────────────────────────────────────────
    c_def = grep(PAT, ["-"], FIXTURE)
    c_utf = grep(PAT, ["-"], FIXTURE, lc="C.UTF-8")
    lines_c = grep_lines(PAT, ["-"], FIXTURE)
    lines_u = grep_lines(PAT, ["-"], FIXTURE, lc="C.UTF-8")
    print("[夹具] 默认(字节) 命中 = %s 行 · LC_ALL=C.UTF-8(字符) 命中 = %s 行" % (c_def, c_utf))
    print("       逐行 · 默认    : %s" % (lines_c or "无"))
    print("       逐行 · C.UTF-8 : %s" % (lines_u or "无"))
    if c_def == c_utf:
        print("⛔ [VACUOUS] 两个 locale 命中数相同 ⇒ 本探针恒真，判**不可用**")
        return 2
    print("✅ 松弛方向：C.UTF-8 多命中 %d 行（`. 确实按字符）" % (int(c_utf) - int(c_def)))
    # 收紧方向：漏掉的那一行**逐字**是长间隔样本
    miss = [ln for ln in lines_u if ln not in lines_c]
    if miss and "完完全全" in miss[0]:
        print("✅ 收紧方向：字节语义漏掉的正是长间隔样本（间隔 6 CJK = 18 字节 > 6）")
    else:
        print("⚠ 收紧方向未落在预期样本上：%s" % miss)
        return 2

    # ── 仓内真实判据：16 个 verdict 件（原文「逐件应 0」）───────────────────
    files = sorted(str(p) for p in pathlib.Path(REPO).glob(VERDICT_GLOB))
    tot_c = tot_u = 0
    detail = []
    for f in files:
        a, b = grep(PAT, [f]), grep(PAT, [f], lc="C.UTF-8")
        tot_c += int(a or 0)
        tot_u += int(b or 0)
        if a != b:
            detail.append((f, a, b))
    print("\n[仓内判据] `%s` 逐件应 0 —— 文件 %d 个" % (VERDICT_GLOB, len(files)))
    if not files:
        print("⛔ [VACUOUS] 文件 0 个 ⇒ 这一节没喂到料（rc=2，⛔ 不当作「已通过」）")
        return 2
    print("       合计：默认(字节) = %d · C.UTF-8(字符) = %d" % (tot_c, tot_u))
    if tot_c != tot_u:
        print("⛔ 两 locale 判决**不一致**的文件：%s" % detail)
    else:
        print("       ⇒ 今天**无假绿**；但该判据在字节语义下对「间隔 >2 CJK 字」的违规"
              "**结构性失明**（夹具已证）⇒ 属**潜伏洞**，⛔ 不是「当前错」")

    # ── 语料级：docs/**/*.md（⚠ 带**非空对照**，否则 0/0 分不清「没有」与「没喂到」）──
    CORPUS = sorted(str(p.relative_to(REPO)).replace("\\", "/")
                    for p in pathlib.Path(REPO).glob("docs/**/*.md"))
    CTRL = r"^.{0,30}?[0-9]{2}:[0-9]{2}"          # 对照：已知会命中的跨 CJK 型

    def corpus(pat: str, lc: str | None) -> int:
        # ⚠ 一次 grep 扫完（逐文件 spawn = 数百~数千次进程，实测 >120s 跑不完）
        p = subprocess.run(["sh", "-c", "grep -rhE %s docs --include=*.md | wc -l" % shlex.quote(pat)],
                           capture_output=True, text=True, encoding="utf-8",
                           cwd=REPO, env=_env(lc))
        return int((p.stdout or "0").strip() or 0)

    for label, pat in (("判据型", PAT), ("对照型(已知有料)", CTRL)):
        n_def, n_u = corpus(pat, None), corpus(pat, "C.UTF-8")
        tag = "⛔ [VACUOUS] 对照 0 ⇒ 本节判不了" if (label.startswith("对照") and n_def == 0) else ""
        print("[语料 %-16s] docs/**/*.md（%d 件）· 默认 = %d · C.UTF-8 = %d（差 %d）%s"
              % (label, len(CORPUS), n_def, n_u, n_u - n_def, tag))
    print("\n判据 = 任何 shell/CI 里的 `grep -E '… .{0,N} …'` 若跨 CJK，"
          "要么加 `LC_ALL=C.UTF-8`，要么把间隔改成**字符类**锚点（稳定短语）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
