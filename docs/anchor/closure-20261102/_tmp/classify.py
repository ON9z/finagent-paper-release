# -*- coding: utf-8 -*-
"""对 77 条 open 做【三段齐全性】初筛：
   前提（卡点/阻塞/卡在）· 谁能解（归用户/归 team-lead/等条件/等你/待裁）· 判据（可复跑命令/读数）。
⚠ 只打印【候选】句子（每类取最后一次出现），分类由人读原文确认 —— 这是索引，不是判决。
"""
from __future__ import annotations

import re
import sys

sys.path.insert(0, r"C:/Users/<USER>/finagent/scripts")
import backlog_status as m  # noqa: E402

CATS = {
    "前提": ["卡点", "阻塞", "卡在", "前提", "受阻", "blocked"],
    "谁能解": ["归用户", "归 team-lead", "归主会话", "等条件", "等你", "待裁", "归你", "谁"],
    "判据": ["可复跑", "判据", "python -X utf8", "SELECT", "做完判据", "复跑"],
}

SEP = re.compile(r"[。；\n]")


def last_snip(st: str, keys, width: int = 200) -> str:
    best = ""
    for sent in SEP.split(st):
        if any(k in sent for k in keys):
            best = sent
    return best.strip()[-width:]


d = m.parse()
out = []
for sec in d["sections"]:
    for it in sec["items"]:
        st = it.get("status", "") or ""
        if it.get("done") or it.get("status_from") != "header":
            continue
        out.append((it["id"], m._lead_mark(st), len(st), st))

for iid, lead, ln, st in out:
    flags = []
    snips = {}
    for cat, keys in CATS.items():
        s = last_snip(st, keys)
        snips[cat] = s
        flags.append(cat if s else "-")
    row = "".join("Y" if f == c else "." for f, c in zip(flags, CATS))
    print(f"### {iid} lead={lead} len={ln} 齐全={row}")
    for cat in CATS:
        if snips[cat]:
            print(f"  [{cat}] {snips[cat]}")
    print()
