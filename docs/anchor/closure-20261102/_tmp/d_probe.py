# -*- coding: utf-8 -*-
"""只读：按 id 打出账本里每一个匹配行的 状态/是否 done/第三态，用于 D2/D5 逐条判。"""
import importlib.util
import sys
import pathlib

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
spec = importlib.util.spec_from_file_location("b", ROOT / "scripts" / "backlog_status.py")
m = importlib.util.module_from_spec(spec)
sys.argv = ["b"]
spec.loader.exec_module(m)

d = m.parse()
IDS = ["A11", "A97", "W48", "W52", "#202", "#201", "#213", "24", "45",
       "A56", "A38", "A70", "W59", "U8", "1", "6", "52", "W72", "A131",
       "106", "A135", "A62", "A132", "W29", "A108"]
want = {i.upper() for i in IDS}
n = 0
for sec in d["sections"]:
    for it in sec["items"]:
        if it["id"].upper() in want:
            n += 1
            st = it["status"] or ""
            print(f"{it['id']:>7} | {sec['title'][:14]:<14} | lead={st[:10]!r:<14} "
                  f"done={str(it['done']):<5} from={it['status_from']:<8} third={m._is_third_state(it)} "
                  f"| {it['desc'][:60]}")
print(f"--- matched {n} rows; state_of:")
import collections
c = collections.Counter()
for sec in d["sections"]:
    for it in sec["items"]:
        c[m._state_of(it["status"] or "")] += 1
print(dict(c))
