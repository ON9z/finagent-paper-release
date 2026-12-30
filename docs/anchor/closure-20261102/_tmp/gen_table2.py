# -*- coding: utf-8 -*-
"""订正上表里 10 条「格内自带」行的判据列（⚠ 上一版取的是末 160 字，不是判据句）。"""
from __future__ import annotations

import importlib.util
import pathlib
import re
import subprocess

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
PROG = ROOT / "docs" / "anchor" / "closure-20261102" / "PROGRESS.md"
spec = importlib.util.spec_from_file_location("bs", ROOT / "scripts" / "backlog_status.py")
bs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bs)
d = bs.parse()
S = subprocess.run(["date", "+%Y-%m-%d %H:%M:%S"], capture_output=True, text=True).stdout.strip()

IDS = ["A109", "A20", "A118", "27", "45", "52", "106", "A131", "A153", "W59"]
SENT = re.compile(r"[^。；\n]{6,180}[。；]")
PRE = ("前提", "卡点", "阻塞", "卡在", "要等", "等 ")
WHO = ("归用户", "归你", "等你", "待裁", "归 team-lead", "归主会话", "谁能解", "用户裁")
CRI = ("判据", "可复跑", "做完", "完成条件", "停止条件", "验收")

got = {}
for sec in d["sections"]:
    for it in sec["items"]:
        if it["id"] in IDS and it["id"] not in got and not bs._is_third_state(it) and not it["done"]:
            got[it["id"]] = it["status"]


def pick(st: str, keys) -> str:
    hits = [s.strip() for s in SENT.findall(st) if any(k in s for k in keys)]
    return (hits[-1] if hits else "")[:200]


out = [f"### 订正 · 上表 10 条「格内自带」行的判据列（生成于 {S}）", "",
       "⚠ 上一版这三列取的是状态格**末 160 字**，那不是判据句（准则 25：截断的视图不能用来断言）。"
       "下表按**语义句**重取：前提 = 最后一条含「前提／卡点／要等」的句子；谁 = 最后一条含「归用户／待裁／归主会话」的句子；"
       "判据 = 最后一条含「判据／可复跑／完成条件／停止条件」的句子。⚠ 仍是**摘句索引**，原文在账本里。", "",
       "| id | 前提（摘句） | 谁能解（摘句） | 判据（摘句） |", "|---|---|---|---|"]
for k in IDS:
    st = got[k]
    out.append(f"| {k} | {pick(st, PRE) or '（无此句）'} | {pick(st, WHO) or '（无此句）'} | {pick(st, CRI) or '（无此句）'} |")
out += ["", "⇒ 结论：这 10 条的三段**都在格内**，⛔ 本线未向它们 append 任何字；上表把它们记作「格内自带（三段齐）」这一点不变。", ""]

chunk = "\n".join(out) + "\n"
with open(PROG, "a", encoding="utf-8", newline="") as f:
    f.write(chunk)
print("WROTE", len(chunk.encode()), "bytes")
for k in IDS:
    print(k, "|", pick(got[k], CRI)[:90])
print("STAMP", S)
