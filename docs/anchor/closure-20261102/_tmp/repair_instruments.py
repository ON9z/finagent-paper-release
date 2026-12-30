# -*- coding: utf-8 -*-
"""修量具：先列出域里的名字，再判。⛔ 不写库。"""
from __future__ import annotations

import ast
import json
import pathlib
import re
import sqlite3

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")


def ro(path):
    c = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    c.execute("PRAGMA query_only=1")
    return c


# ---------- A) 找 llm_call_log 到底在哪张库/有哪些列 ----------
print("### A) llm_call_log 定位")
cands = [
    "<EXCLUDED_DATA_ROOT>/database/market_data.db",
    "<EXCLUDED_DATA_ROOT>/database/simulation.db",
    "<EXCLUDED_DATA_ROOT>/database/memory.db",
    "<EXCLUDED_DATA_ROOT>/database/learning.db",
    "<EXCLUDED_DATA_ROOT>/database/llm_calls.db",
    "<EXCLUDED_DATA_ROOT>/database/agent.db",
]
found = []
for p in cands:
    fp = pathlib.Path(p)
    if not fp.exists():
        continue
    try:
        c = ro(p)
        tabs = [r[0] for r in c.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%llm%'")]
        for t in tabs:
            cols = [r[1] for r in c.execute(f'PRAGMA table_info("{t}")')]
            found.append((p, t, cols))
        c.close()
    except Exception as e:  # noqa: BLE001
        print("ERR", p, e)
for p, t, cols in found:
    print(f"{p} :: {t} :: {cols}")

# market_data.db 全部表名（看它把调用记录放哪）
try:
    c = ro("<EXCLUDED_DATA_ROOT>/database/market_data.db")
    tabs = sorted(r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'"))
    c.close()
    print("market_data.db 表数", len(tabs))
    print([t for t in tabs if re.search(r"llm|call|api|token", t, re.I)])
except Exception as e:  # noqa: BLE001
    print("ERR market", e)

# ---------- B) SCHEDULE / EVENT_BUDGET_MIN 的真定义 ----------
print("\n### B) 27 号的真实定义")
hits = []
for p in ROOT.rglob("*.py"):
    try:
        s = p.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        continue
    if "EVENT_BUDGET_MIN" in s:
        for i, line in enumerate(s.splitlines(), 1):
            if re.search(r"^\s*(SCHEDULE|EVENT_BUDGET_MIN)\s*[:=]", line):
                hits.append((str(p).replace("\\", "/"), i, line.strip()[:120]))
for h in hits:
    print(h)

# ---------- C) CONFIGS 的真定义 ----------
print("\n### C) A153 CONFIGS")
p = ROOT / "scripts" / "mc4_qlora_train.py"
s = p.read_text(encoding="utf-8", errors="ignore")
for i, line in enumerate(s.splitlines(), 1):
    if re.search(r"CONFIGS?\s*[:=]|^\s*(probe|full)\s*[:=]", line):
        print(i, line.strip()[:140])

# ---------- D) A139 正控：谓词会不会恒假 ----------
print("\n### D) A139 正控")
base = pathlib.Path(r"<EXCLUDED_DATA_ROOT>/_mc4_archive_20261101/_ruler_runs")
files = sorted(base.glob("*.json"))
kinds = {}
for f in files:
    try:
        j = json.loads(f.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        continue
    k = j.get("kind")
    kinds[repr(k)] = kinds.get(repr(k), 0) + 1
print("文件", len(files), "distinct kind 前 12:", sorted(kinds.items(), key=lambda x: -x[1])[:12])
# 正控：把谓词喂给一个已知「假 kind 且无警告」的合成对象，必须报 True
syn = {"kind": "engine_x", "note": "no warning key"}
pred = lambda j: isinstance(j.get("kind"), str) and not re.search(r"[\u4e00-\u9fff]", j["kind"]) and "engine_label_warning" not in j
print("POSITIVE_CONTROL pred(synthetic fake) =", pred(syn), "(必须 True)")
print("NEGATIVE_CONTROL pred(kind=中文) =", pred({"kind": "引擎A", "engine_label_warning": 1}), "(必须 False)")

# ---------- E) A143 正控：grep 模式本身能不能命中 ----------
print("\n### E) A143 正控")
def cnt(pat, roots=("docs", "src", "scripts"), exts=(".md", ".py")):
    n = 0
    fs = set()
    for root in roots:
        for f in pathlib.Path(ROOT / root).rglob("*"):
            if not f.is_file() or f.suffix not in exts:
                continue
            sx = str(f).replace("\\", "/")
            if any(x in sx for x in ("audit", "backlog-master", "anchor-handoff")):
                continue
            try:
                n += len(re.findall(pat, f.read_text(encoding="utf-8", errors="ignore")))
            except OSError:
                continue
    return n
print("A143 原式 'K-906 *过|F-fin *过' =", cnt(r"K-906 *过|F-fin *过"))
print("A143 正控 'K-906' 裸 =", cnt(r"K-906"))
print("A143 正控 '906' 裸 =", cnt(r"906"))

# ---------- F) W41 正控 ----------
print("\n### F) W41 正控")
print("目标 'list_score_available_before' =", cnt(r"list_score_available_before", ("src", "scripts"), (".py",)))
print("正控 'score_available' =", cnt(r"score_available", ("src", "scripts"), (".py",)))
print("正控 'def ' =", cnt(r"def ", ("src", "scripts"), (".py",)))

# ---------- G) 52 第二腿：pending_orders 表在不在 ----------
print("\n### G) 52 第二腿")
for db in ("market_data.db", "simulation.db"):
    p = f"<EXCLUDED_DATA_ROOT>/database/{db}"
    if not pathlib.Path(p).exists():
        print(db, "不存在"); continue
    c = ro(p)
    tabs = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%order%'")]
    print(db, "order 类表 =", tabs)
    for t in tabs:
        try:
            print("  ", t, "行数 =", c.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0])
        except Exception as e:  # noqa: BLE001
            print("  ", t, "ERR", e)
    c.close()

# ---------- H) A26 另外两腿 ----------
print("\n### H) A26 另两腿")
env = ROOT / ".env"
if env.exists():
    for line in env.read_text(encoding="utf-8", errors="ignore").splitlines():
        if line.startswith("IWENCAI_API_KEY"):
            k, _, v = line.partition("=")
            print("IWENCAI_API_KEY 存在 · 值长度 =", len(v.strip()))
        elif line.startswith("DEEPSEEK_API_KEY"):
            k, _, v = line.partition("=")
            print("DEEPSEEK_API_KEY 存在 · 值长度 =", len(v.strip()), "（⛔ 不打印值）")
else:
    print(".env 不存在")
