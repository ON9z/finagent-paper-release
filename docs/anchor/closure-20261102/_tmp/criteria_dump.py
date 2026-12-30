# -*- coding: utf-8 -*-
"""把 77 条 open 的判据句导出来，供「判据是不是只读命令」逐条分类。"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import re

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
spec = importlib.util.spec_from_file_location("bs", ROOT / "scripts" / "backlog_status.py")
bs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bs)
d = bs.parse()

MARK = "本线三段式声明"
SENT = re.compile(r"[^。；\n]{6,260}[。；]")
PRE = ("前提", "卡点", "阻塞", "卡在", "要等", "依赖", "受制于")
WHO = ("归用户", "归你", "等你", "待裁", "归 team-lead", "归主会话", "谁能解", "用户裁", "主会话")
CRI = ("判据", "可复跑", "完成条件", "停止条件", "做完判据", "验收")
BOILER = "两次改判据"
QS = re.compile(r"可复制短句[^。\n]{0,80}?\S+：[^。\n]{4,140}？")

rows = []
for sec in d["sections"]:
    for it in sec["items"]:
        if bs._is_third_state(it) or it["done"]:
            continue
        st = it["status"]
        sents = [x.strip() for x in SENT.findall(st) if BOILER not in x]
        p = sum(any(k in x for k in PRE) for x in sents)
        w = sum(any(k in x for k in WHO) for x in sents)
        c = sum(any(k in x for k in CRI) for x in sents)
        mine = MARK in st
        q = QS.search(st)
        bucket = "上报" if q else ("已挂起" if (p and w and c) else "UNBUCKETED")
        # 判据句：优先取本笔块里的「判据：…」
        crit = ""
        if mine:
            blk = st[st.rfind(MARK):]
            m = re.search(r"判据：(.+?)(?:。可复制短句|。⛔|。$)", blk)
            crit = m.group(1) if m else ""
        if not crit:
            hits = [x for x in sents if any(k in x for k in CRI)]
            crit = hits[-1] if hits else ""
        rows.append({"id": it["id"], "bucket": bucket, "mine": mine,
                     "p": p, "w": w, "c": c, "crit": crit, "q": q.group(0) if q else ""})

out = ROOT / "docs" / "anchor" / "closure-20261102" / "_tmp" / "criteria.json"
out.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
from collections import Counter
print("N", len(rows), Counter(r["bucket"] for r in rows))
print("mine", sum(1 for r in rows if r["mine"]), "nomine", sum(1 for r in rows if not r["mine"]))
print("nomine ids", " ".join(r["id"] for r in rows if not r["mine"]))
print("挂起 mine/nomine", sum(1 for r in rows if r["bucket"] == "已挂起" and r["mine"]),
      sum(1 for r in rows if r["bucket"] == "已挂起" and not r["mine"]))
