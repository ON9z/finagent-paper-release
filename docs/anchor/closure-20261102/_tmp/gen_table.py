# -*- coding: utf-8 -*-
"""生成 77 行桶表（追加到 PROGRESS.md）。⚠ 只读账本，只追加自己的文件。"""
from __future__ import annotations

import importlib.util
import pathlib
import re
import subprocess

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
LEDGER = ROOT / "docs" / "backlog-master-20260917.md"
PROG = ROOT / "docs" / "anchor" / "closure-20261102" / "PROGRESS.md"
spec = importlib.util.spec_from_file_location("bs", ROOT / "scripts" / "backlog_status.py")
bs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bs)
d = bs.parse()

S = subprocess.run(["date", "+%Y-%m-%d %H:%M:%S"], capture_output=True, text=True).stdout.strip()
PARTS = subprocess.run(
    ["C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe", "-X", "utf8",
     "scripts/backlog_status.py"], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8"
).stdout.splitlines()[0]

MARK = "本线三段式声明"
items = []
for sec in d["sections"]:
    for it in sec["items"]:
        if bs._is_third_state(it) or it["done"]:
            continue
        items.append(it)
assert len(items) == 77, len(items)

rows = []
nb = nc = 0
for it in items:
    st = it["status"]
    i = st.rfind(MARK)
    if i >= 0:
        blk = st[i:]
        m1 = re.search(r"前提：(.+?)；谁能解：", blk)
        m2 = re.search(r"谁能解：(.+?)；判据：", blk)
        m3 = re.search(r"判据：(.+?)(?:。可复制短句|。⛔|$)", blk)
        pre = (m1.group(1) if m1 else "")[:150]
        who = (m2.group(1) if m2 else "")[:60]
        cri = (m3.group(1) if m3 else "")[:150]
        m4 = re.search(r"可复制短句：「(.+?)」", blk)
        sent = m4.group(1) if m4 else ""
        bucket = "(c) 上报用户" if sent else "(b) 已挂起"
        ev = "本格 2026-11-02 本线段"
        if sent:
            nc += 1
        else:
            nb += 1
    elif it["id"] == "A38":
        pre = "方向已裁、口径未定（口径属研究口径 ⇒ 归用户）"
        who = "用户"
        cri = ""
        sent = "A38：LLM 前移按哪个口径落地？"
        bucket = "(c) 上报用户"
        nc += 1
        ev = "本格 2026-11-01 08:46 块（⛔ 本线未 append）"
    elif it["id"] == "W29":
        pre = "修法 (a) 方向已实测正确（947 只 267 s · 82.5×），但「把一次事务并进生产件」= 另一次决定"
        who = "用户（本条属 team-lead 的 D1 线，⛔ 本线不碰）"
        cri = ""
        sent = "W29：要不要把「取数阶段 0 写锁 + 最后一次事务」并进 backfill_qfq_daily.py 生产件？"
        bucket = "(c) 上报用户"
        nc += 1
        ev = "本格 2026-11-02 00:55 块（⛔ 本线未 append）"
    else:
        pre = "（格内自带三段，⛔ 本线未 append）"
        who = "见格内"
        cri = st[-160:].replace("|", "／").replace("\n", " ")
        sent = ""
        bucket = "格内自带（三段齐）"
        ev = "本格既有块"
    rows.append((it["id"], bucket, pre, who, cri, sent, ev))

out = [f"### 77 条 open 的落桶表（生成于 {S}，只读账本现算）", "",
       f"- 现算读数：{PARTS}",
       "- 闸：6 个账本闸 31 passed · RC=0（Python311，见同日 GATE_AT 段）",
       f"- 本表覆盖：本线三段式 {sum(1 for r in rows if r[1].startswith('(b)') or r[1].startswith('(c)'))} 条"
       f"（其中 (b) {nb} · (c) {nc}）＋ 格内自带 {sum(1 for r in rows if r[1]=='格内自带')} 条 = {len(rows)}",
       "- ⚠ 本表是**索引**：每条的一句话取自该格自己的末块（截断 150 字），原文在账本里，⛔ 不要拿本表当原文。", "",
       "| # | id | 桶 | 前提（截断） | 谁能解 | 判据 ／ 可复制短句（截断） | 证据 |",
       "|---|---|---|---|---|---|---|"]
for n, (i_, b_, p_, w_, c_, s_, e_) in enumerate(rows, 1):
    cell = c_ + (f" ／「{s_}」" if s_ else "")
    out.append(f"| {n} | {i_} | {b_} | {p_} | {w_} | {cell} | {e_} |")
out.append("")

chunk = "\n".join(out) + "\n"
with open(PROG, "a", encoding="utf-8", newline="") as f:
    f.write(chunk)
print("WROTE", len(chunk.encode()), "bytes")
print("b=", nb, "c=", nc, "cell=", sum(1 for r in rows if r[1] == "格内自带"))
print("STAMP", S)
