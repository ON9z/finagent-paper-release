# -*- coding: utf-8 -*-
"""A143 按 team-lead 给的「判决件」定义重跑。只读。

判决件 = ① 文件里有一条【陈述该结论成立】的句子（不是引用判据、不是转述摘要）
       ② 该文件是对外陈述面：论文草稿 / docs/audit-* / docs/anchor/handoff/* / 账本本身
⛔ 不算：判据句自身、_tmp/apply_*.py、apply_b*.py、快照副本、items/*.md 的引用
"""
from __future__ import annotations

import pathlib
import re

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
LEDGER = ROOT / "docs" / "backlog-master-20260917.md"

# ① 圈定域（名字先列出来）
domains = []
domains += [p for p in (ROOT / "docs").glob("audit-*") if p.is_dir()]
h = ROOT / "docs" / "anchor" / "handoff"
if h.is_dir():
    domains += [p for p in h.glob("*") if p.is_file()]
domains += [LEDGER]
# 论文草稿：文件名含 paper/draft 的 docs 件 + docs/paper 目录
papers = [p for p in (ROOT / "docs").rglob("*.md")
          if re.search(r"paper|draft|论文", p.name, re.I) and "_tmp" not in str(p)]
pp = ROOT / "docs" / "paper"
if pp.is_dir():
    papers += [p for p in pp.rglob("*") if p.is_file() and p.suffix in (".md", ".tex")]

files = []
for d in domains:
    if d.is_file():
        files.append(d)
    else:
        files += [p for p in d.rglob("*") if p.is_file() and p.suffix in (".md", ".txt", ".tex")]
files += papers
files = sorted(set(files))
print("域内文件数 =", len(files))
for f in files[:20]:
    print("   ", str(f).replace("\\", "/").split("/finagent/")[-1])
if len(files) > 20:
    print(f"    … 另 {len(files)-20} 个")

# ② 句子级匹配
PAT = re.compile(r"K-906|F-fin")
PASS = re.compile(r"过|通过")
HASM = re.compile(r"margin|σ|sigma|±|标准差|余量")
hits = []
for f in files:
    try:
        t = f.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        continue
    # 句子切分：中文句号/分号/换行/表格竖线
    sents = re.split(r"[。；\n|]", t)
    for s in sents:
        if PAT.search(s) and PASS.search(s):
            s2 = s.strip()
            if not s2:
                continue
            hits.append((str(f).replace("\\", "/").split("/finagent/")[-1], s2[:180], bool(HASM.search(s2))))

print("\n命中句 =", len(hits))
off = [x for x in hits if not x[2]]
for x in hits:
    print(f"  [{'有margin/σ' if x[2] else '⛔无'}] {x[0]} :: {x[1]}")
print("\n不达标的件数（同句不带 margin/σ）=", len(off))

# ③ 正控：拿一条合成句喂同一个判据
syn = "K-906 过 —— 判决成立"
print("正控（应判不达标）= ", bool(PAT.search(syn) and PASS.search(syn) and not HASM.search(syn)))
syn2 = "K-906 过（margin +0.14σ）"
print("负控（应判达标）= ", bool(PAT.search(syn2) and PASS.search(syn2) and HASM.search(syn2)))
