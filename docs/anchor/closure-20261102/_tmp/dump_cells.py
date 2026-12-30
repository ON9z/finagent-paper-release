# -*- coding: utf-8 -*-
"""只读：把指定 id（按节+出现序 uid 区分）的状态格原文写入文件，供人读。"""
import importlib.util
import sys
import pathlib

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
OUT = ROOT / "docs" / "anchor" / "closure-20261102" / "_tmp"
WANT = [a for a in sys.argv[1:] if not a.startswith("--")]
spec = importlib.util.spec_from_file_location("b", ROOT / "scripts" / "backlog_status.py")
m = importlib.util.module_from_spec(spec)
sys.argv = ["b"]
spec.loader.exec_module(m)
d = m.parse()
for sec in d["sections"]:
    for it in sec["items"]:
        if it["id"] in WANT:
            safe = it["uid"].replace("/", "_").replace(":", "_")
            p = OUT / f"cell_{safe}.txt"
            p.write_text(it["status"], encoding="utf-8")
            print(f"{it['uid']} -> {p.name}  ({len(it['status'])} chars)")
