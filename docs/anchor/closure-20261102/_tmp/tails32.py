# -*- coding: utf-8 -*-
"""32 条 REST 的【末块】摘录（⚠ 只是窗口，用于定位；下结论前按需读全）。"""
from __future__ import annotations

import importlib.util
import json
import pathlib

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
spec = importlib.util.spec_from_file_location("bs", ROOT / "scripts" / "backlog_status.py")
bs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bs)
d = bs.parse()

rows = json.loads((ROOT / "docs" / "anchor" / "closure-20261102" / "_tmp" / "coverage.json").read_text(encoding="utf-8"))
# coverage.json 是上一版（含第三态）—— 用 _is_third_state 现算 REST
want = []
for s in d["sections"]:
    for it in s["items"]:
        if bs._is_third_state(it) or it["done"]:
            continue
        st = it["status"]
        if "本线三段式声明" in st:
            continue
        want.append(it)

N = 620
for it in want:
    st = it["status"]
    print("=====", it["id"], "len", len(st))
    print("HEAD|", st[:90].replace("\n", " "))
    print("TAIL|", st[-N:].replace("\n", " "))
