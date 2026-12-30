# -*- coding: utf-8 -*-
"""补跑：16 的四条 SELECT / W26 的日志串 / A118 的 git 两条。只读。"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import re
import sqlite3
import subprocess

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
spec = importlib.util.spec_from_file_location("bs", ROOT / "scripts" / "backlog_status.py")
bs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bs)
d = bs.parse()

cell = {}
for sec in d["sections"]:
    for it in sec["items"]:
        if it["id"] in ("16", "W26", "A118", "52", "A109"):
            cell.setdefault(it["id"], it["status"])

print("=== 16 格内 SELECT ===")
s16 = [x.strip() for x in re.findall(r"SELECT[^;；\n]{5,300}", cell.get("16", ""))]
for i, q in enumerate(s16, 1):
    print(f"  [{i}] {q[:260]}")

if s16:
    c = sqlite3.connect("file:/<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro", uri=True)
    c.execute("PRAGMA query_only=1")
    for q in s16:
        for date in ("2026-10-08", "2026-10-15"):
            qq = q.replace("{date}", date).replace("<date>", date)
            try:
                r = c.execute(qq, fetch=None) if hasattr(c, "execute") else None
            except Exception as e:  # noqa: BLE001
                print("   ERR", date, qq[:90], "→", e)
    c.close()

print("\n=== W26 日志串 ===")
pat = re.compile(r"空 webhook|空webhook")
hits = []
for base in ("logs", "<EXCLUDED_DATA_ROOT>/logs"):
    p = pathlib.Path(base)
    if not p.exists():
        continue
    for f in p.rglob("*"):
        if not f.is_file() or f.suffix not in (".log", ".txt", ".json", ".md"):
            continue
        try:
            t = f.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if pat.search(t):
            hits.append(str(f))
            for m in pat.finditer(t):
                ln = t[: m.start()].count("\n") + 1
                print("  HIT", str(f).replace("\\", "/")[-90:], ln, t.splitlines()[ln - 1][:120])
print("  W26 命中文件 =", len(hits))

print("\n=== A118 git 可用性 ===")
for args in (["rev-parse", "--is-inside-work-tree"],
             ["log", "-1", "--format=%h %ad", "-S", "textonly-fixes"]):
    r = subprocess.run(["git", "-C", str(ROOT)] + args, capture_output=True, text=True)
    print("  git", " ".join(args), "→ rc =", r.returncode, "|", (r.stdout or r.stderr).strip()[:160])

print("\n=== 52 / A109 的真实判据句 ===")
for k in ("52", "A109"):
    st = cell.get(k, "")
    sents = [x.strip() for x in re.split(r"[。；\n]", st) if "判据" in x or "完成条件" in x]
    print(f"  {k}:", sents[-3:])
