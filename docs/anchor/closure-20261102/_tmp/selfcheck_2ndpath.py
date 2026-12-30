# -*- coding: utf-8 -*-
"""抽样负控的第二条通路（2026-11-02）。

准备审的 4 条「仍成立」，它们的**第一条通路**各自只看了【一个域】：
  A41  : `ls scripts | grep -i nature`（按**文件名**找）+ 两个文件内 grep
  A143 : `.githooks` 与 `scheduler.py` 内 grep margin/σ
  N5   : `grep -rl factor_env_map --include=*.py src`（只在 src 内）
  14   : `grep -rl futures_minute --include=*.py src`（只在 src 内）

第二条通路刻意**不共享**上面任何一个域或匹配方式：
  · 名字 vs 内容：A41 改成按**内容**扫全仓，且查它是否被**任何调度/钩子/测试**点过名
  · 两个文件 vs 全仓：A143 改成全仓扫「判决行 / margin 强制」的载体
  · 文本 grep vs AST：N5/14 改成 AST 取 Name/Attribute/Import + 字符串字面量，且**范围是整仓**

⛔ 只读。⛔ 不写账本。⛔ 0 API / 0 GPU。
"""
from __future__ import annotations

import ast
import pathlib
import re
import sys

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "evals_s3_20261102"}
TEXT_EXT = {".py", ".sh", ".bash", ".yml", ".yaml", ".bat", ".ps1", ".md", ".json", ".toml", ".cfg", ".ini"}


def walk(exts=None):
    for p in ROOT.rglob("*"):
        if not p.is_file():
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if exts and p.suffix.lower() not in exts:
            continue
        yield p


def read(p: pathlib.Path):
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return None


def content_scan(labels):
    """labels: [(标签, 正则)] —— 全仓按【内容】扫，不看文件名。"""
    print("=" * 78)
    print("【A41 / A143】全仓内容扫描（第一个通路只看了文件名或两个文件）")
    print("=" * 78)
    hits = {k: [] for k, _ in labels}
    nfiles = 0
    for p in walk(TEXT_EXT):
        t = read(p)
        if t is None:
            continue
        nfiles += 1
        rel = p.relative_to(ROOT).as_posix()
        for k, rx in labels:
            for m in rx.finditer(t):
                ln = t.count("\n", 0, m.start()) + 1
                line = t.splitlines()[ln - 1].strip() if ln - 1 < len(t.splitlines()) else ""
                hits[k].append((rel, ln, line[:160]))
    print(f"扫过 {nfiles} 个文本文件\n")
    for k, _ in labels:
        print(f"── {k}：{len(hits[k])} 处")
        seen = set()
        for rel, ln, line in hits[k]:
            key = (rel, ln)
            if key in seen:
                continue
            seen.add(key)
            print(f"   {rel}:{ln}: {line}")
        print()
    return hits


def ast_scan(name, note):
    """全仓 AST：取 Name / Attribute / Import / 字符串字面量。"""
    print("=" * 78)
    print(f"【{name}】全仓 AST 扫描（第一个通路只在 src/ 内做文本 grep）—— {note}")
    print("=" * 78)
    rows = []
    bad = []
    nf = 0
    for p in walk({".py"}):
        t = read(p)
        if t is None:
            continue
        nf += 1
        rel = p.relative_to(ROOT).as_posix()
        try:
            tree = ast.parse(t)
        except SyntaxError:
            bad.append(rel)
            continue
        for node in ast.walk(tree):
            kind = None
            if isinstance(node, ast.Name) and node.id == name:
                kind = "Name"
            elif isinstance(node, ast.Attribute) and node.attr == name:
                kind = "Attribute"
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                mods = [a.name for a in node.names] + [getattr(node, "module", "") or ""]
                if any(name in (m or "") for m in mods):
                    kind = "Import"
            elif isinstance(node, ast.Constant) and isinstance(node.value, str) and name in node.value:
                kind = "StringLiteral"
            if kind:
                rows.append((rel, getattr(node, "lineno", 0), kind))
    print(f"扫过 {nf} 个 .py（解析失败 {len(bad)}）\n")
    for rel, ln, kind in sorted(set(rows)):
        print(f"   {rel}:{ln}  [{kind}]")
    print(f"\n   合计 {len(set(rows))} 处；涉及文件 {len({r[0] for r in rows})} 个")
    print()
    return rows


def main() -> int:
    labels = [
        ("A41 _scan_nature_claims 被点名", re.compile(r"_scan_nature_claims")),
        ("A41 nature 内容命中（不限文件名）", re.compile(r"nature_claim|nature claims|性质断言|nature\b", re.I)),
        ("A143 判决行 载体", re.compile(r"判决行|verdict[ _-]?line|margin.*(强制|闸|gate)", re.I)),
    ]
    content_scan(labels)
    ast_scan("factor_env_map", "N5 零消费者")
    ast_scan("futures_minute", "14 无消费者")
    return 0


if __name__ == "__main__":
    sys.exit(main())
