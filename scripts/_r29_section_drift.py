# -*- coding: utf-8 -*-
r"""轮 29 · 章节引用【历史漂移】检测（只读、可复跑）—— 消掉 §2 面 B 的**选择效应**。

## 病灶（顾问 2026-10-02 指出，我复核后采纳）

面 B 只覆盖了【带括号标签】的 3 条（可自动比对"期望标题"）。**15 条无标签的恰恰最可能断**
（写引用的人自己没在意）—— 它们**坏掉也永远不会被面 B 抓到**。⇒ 面 B 的 `0 断` 只能支撑
「没有越界 / 没有已编码标签冲突」，⛔ **不能**支撑「这条通路是干净的」。

## 通路（顾问给的招，⭐ 我改了一处）

对每条引用 `docs/x.md §N`，找出【**引入该引用的那个 commit**】，从那个 commit 的 `docs/x.md`
里取出 §N **当时的标题**，与**当前**标题比较：

  `old == now`  ⇒ 从引入至今标题没变过 ⇒ 可暂时关掉
  `old != now`  ⇒ ⭐ **候选静默漂移** ⇒ 只审这些
  `old 取不到`  ⇒ 该 commit 里没有这一节（或找不到引入点）⇒ 进人工审

⚠⭐ **我改的那一处**：顾问给的 `awk` 把 `§N` 当【第 N 个 heading】数
（`/^#{1,6} /{i++} i==n{print;exit}`）。而本仓的 `§N` 是【**标题自己写的编号**】
（`## 7. L2 约束本体` 被引成 `§7`）—— 两者在标题数与编号不等时会**指到不同的节**。
⇒ ⛔ 不用那个 awk，**复用同目录已校准的 `_r29_section_cite_audit.headings()`**（并共用它的喂靶）。

## ⛔ 本器只报不改
"""
from __future__ import annotations

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
sys.path.insert(0, str(ROOT / "scripts"))
import _r29_section_cite_audit as A  # noqa: E402  （★ 复用它已喂靶的 CITE 与 headings）

CITE = A.CITE


def git(*args: str) -> bytes:
    return subprocess.run(["git"] + list(args), cwd=ROOT, capture_output=True).stdout


def head_at(commit: str, doc: str, sec: str) -> str | None:
    """取 commit 时刻 `doc` 里编号 `sec` 的标题；取不到返回 None。"""
    blob = git("show", "%s:%s" % (commit, doc))
    if not blob:
        return None
    return A.headings(blob.decode("utf-8", "ignore")).get(sec)


def main() -> int:
    files = subprocess.run(["git", "ls-files"] + [d + "/**/*" for d in A.SCAN_DIRS],
                           cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
    files = [f for f in files if pathlib.Path(f).suffix in (".py", ".md", ".json", ".sh", ".bat")]
    # ⛔ 同 `_r29_section_cite_audit`：自排除 `_r29_*`，否则本器扫到自己 docstring 里的示例引用。
    files = [f for f in files if not pathlib.Path(f).name.startswith("_r29_")]

    cites = []          # (文件, 行号, doc, sec, label, 命中原文)
    for f in files:
        try:
            txt = (ROOT / f).read_bytes().decode("utf-8", "ignore")
        except OSError:
            continue
        for i, line in enumerate(txt.splitlines(), 1):
            for m in CITE.finditer(line):
                cites.append((f, i, m.group("doc"), m.group("sec"),
                              (m.group("label") or "").strip(), m.group(0)))
    assert cites, "⛔ 一条引用都没扫到 ⇒ 通路坏了"

    # ── ⭐ 喂靶：拿一条【已知没漂移】的引用验通路 ────────────────────────────
    # `dynamic-constraint-evolution.md §7` 的引入 commit 必然存在，且其 §7 标题
    # 应仍含「L2 约束本体」（否则说明本器把编号读错了）。
    _c = git("log", "--format=%H", "-S", "dynamic-constraint-evolution.md §7",
             "--", "src/agent/constraint.py")
    assert _c.strip(), "⛔ 喂靶失败：连已知引用的引入 commit 都找不到 ⇒ 通路坏了"
    _first = _c.decode().splitlines()[-1]
    _h = head_at(_first, "docs/dynamic-constraint-evolution.md", "7")
    assert _h and "L2" in _h, "⛔ 喂靶失败：历史 §7 取到 %r ⇒ 编号口径错了" % _h
    print("✅ 喂靶: %s 的 §7 历史上 = %r ✓" % (_first[:8], _h))

    print("=" * 100)
    print("分母: 章节引用 %d 条（面 B 同分母）" % len(cites))
    print("=" * 100)

    same, drift, unknown = [], [], []
    for f, i, doc, sec, label, raw in cites:
        cur = A.headings((ROOT / doc).read_bytes().decode("utf-8", "ignore")).get(sec)
        # ⚠⭐ 用【文件里命中的原文】做 -S，⛔ 不用 `doc + " §" + sec` 重拼 ——
        #   本仓有 `` `docs/x.md` §7.9 ``（反引号夹在 `.md` 与 `§` 之间）⇒ 重拼串对不上 ⇒
        #   7 条被误判成「找不到引入 commit」（2026-10-02 自捉，先怀疑量具后确认）
        out = git("log", "--format=%H", "-S", raw, "--", f)
        commits = out.decode().splitlines()
        if not commits:
            unknown.append((f, i, doc, sec, "找不到引入 commit", cur))
            continue
        intro = commits[-1]                      # git log 新→旧 ⇒ 末行 = 最早 = 引入
        old = head_at(intro, doc, sec)
        rec = (f, i, doc, sec, "%s..%s" % ((old or "∅")[:34], (cur or "∅")[:34]), intro[:8])
        if old is None:
            unknown.append(rec)
        elif cur is not None and old == cur:
            same.append(rec)
        else:
            drift.append(rec)

    for name, rows, note in (("未漂移 old==now", same, "可暂时关掉"),
                             ("⭐ 候选漂移 old!=now", drift, "只审这些"),
                             ("未判（取不到历史）", unknown, "进人工审")):
        print("\n## %s：%d 条  —— %s" % (name, len(rows), note))
        for f, i, doc, sec, extra, c in rows:
            print("   %-44s:%-4d %s §%-4s  %s  (%s)" % (f, i, pathlib.Path(doc).name, sec, extra, c))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
