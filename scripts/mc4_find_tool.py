# -*- coding: utf-8 -*-
"""**先问「谁已经产生过这个数」** —— 按关键词检索本仓已有的量具/产出脚本。

## 为什么要有这件（2026-10-29 实伤 ×4）

一晚之内我**四次**重造了已经存在的尺子：
  ① `_strict_recount.py` 的正确用法（默认 `--tasks` 是 v3，被它自己的 id 断言拦下）
  ② 两份记忆写着「待办」，而对应实验**四天前就裁决完**
  ③ `mc4_eta_model.py` 里 2026-10-28 已写好 L 档爬升规律与根因（分配器按尺寸分档被长行撑坏），
     我在 §81.7 写成「根因未定」
  ④ `_noise_band.py` 已产出 seed 噪声带，我却手算 95% 区间
⛔ 所以复发性缺陷**不是文风**，是「不去查已有产出」。这条规则早就写在 CLAUDE.md 里，
   但它**不在任何自动通路上**（记忆：一条不在自动通路上的断言 = 不存在）⇒ 本件是给它一条通路。

## 设计约束（⛔ 不许违背）

- **派生，不手维护**：摘要直接读每个脚本**自己的模块 docstring 第一句**，不另存一份索引文件。
  手维护的索引会静默过期，而过期的索引比没有索引更坏。
- **只读**：不 import 被检脚本（很多脚本 import torch），只做 AST 解析。
- **「没找到」必须与「跑挂了」可区分**：零命中 ⇒ 出口码 1（而 0 = 有命中，2 = 参数错）。
  ⚠ 这条是本仓的老毛病：空输出看起来像「不存在」。

用法：
    python -X utf8 scripts/mc4_find_tool.py 速度 eta 秒/千token
    python -X utf8 scripts/mc4_find_tool.py --all           # 列出全部（看清这个域叫什么名字）
"""
from __future__ import annotations

import argparse
import ast
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
ROOTS = (REPO / "scripts", REPO / "logs/tmp/_mc4")
MAXDEPTH = 2


def first_sentence(doc: str) -> str:
    """取 docstring 的第一句实义内容（跳过纯符号行）。"""
    for line in doc.splitlines():
        s = line.strip().lstrip("*⭐⚠⛔✅— ").strip()
        if len(s) >= 6:
            return s[:120]
    return ""


def usage_line(doc: str) -> str:
    """取「用法」后的第一条命令行（若写了）。"""
    lines = doc.splitlines()
    for i, line in enumerate(lines):
        if "用法" in line:
            for nxt in lines[i + 1:i + 6]:
                t = nxt.strip()
                if t.startswith(("python", "python3", "$")):
                    return t[:110]
    return ""


def collect() -> list[dict]:
    out = []
    for root in ROOTS:
        if not root.exists():
            continue
        for p in sorted(root.rglob("*.py")):
            if len(p.relative_to(root).parts) > MAXDEPTH:
                continue
            try:
                src = p.read_text(encoding="utf-8", errors="replace")
                doc = ast.get_docstring(ast.parse(src)) or ""
            except Exception:
                doc = ""  # 解析不了也要列出来，只是没有摘要
            rel = p.relative_to(REPO).as_posix()
            out.append({"path": rel, "doc": doc,
                        "head": first_sentence(doc), "usage": usage_line(doc)})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("kws", nargs="*", help="关键词；任一命中即算（文件名的权重更高）")
    ap.add_argument("--all", action="store_true", help="不筛，列出全部（用于「先列名字」）")
    ap.add_argument("--top", type=int, default=12)
    a = ap.parse_args()

    if not a.kws and not a.all:
        ap.error("要么给关键词，要么给 --all")

    rows = collect()
    if a.all:
        for r in rows:
            print("%-58s %s" % (r["path"], r["head"]))
        print("\n共 %d 件（⚠ 这是【名字清单】，⛔ 不是「只有这些」——摘要取不到的文件 head 为空）" % len(rows))
        return 0

    kws = [k.lower() for k in a.kws]
    hits = []
    for r in rows:
        name = r["path"].lower()
        body = r["doc"].lower()
        score, breadth = 0, 0
        for k in kws:
            if k in name:
                score += 3
                breadth += 1
            elif k in body:
                score += 1
                breadth += 1
        if score:
            hits.append((breadth, score, r))
    # ⭐ 先按「命中几个不同关键词」，再按权重和。
    #    ⛔ 只按权重和排会被单个高频词刷榜（2026-10-29 自证 2 实伤：`_noise_band.py` 命中 2 词
    #       却排在 6 个只命中 1 词的文件之后，被 --top 截掉）。
    hits.sort(key=lambda t: (-t[0], -t[1], t[2]["path"]))

    if not hits:
        print("⚠ 零命中。⛔ 这【不】等于「本仓没有这件工具」——")
        print("   先 `--all` 把这一域的名字列出来再看（记忆：grep 只在你猜对词时有效）。")
        return 1

    for breadth, score, r in hits[:a.top]:
        print("[词%d/分%d] %s" % (breadth, score, r["path"]))
        if r["head"]:
            print("     %s" % r["head"])
        if r["usage"]:
            print("     %s" % r["usage"])
    print("\n命中 %d 件（显示前 %d）。⭐ 动工前先读命中件**自己的文件头**：它写着它的判据与失效条件。"
          % (len(hits), min(a.top, len(hits))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
