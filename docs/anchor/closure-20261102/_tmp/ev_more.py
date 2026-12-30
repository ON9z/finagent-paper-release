# -*- coding: utf-8 -*-
from __future__ import annotations
import datetime, pathlib, re, subprocess
ROOT=pathlib.Path(r"C:/Users/<USER>/finagent")
def sh(c):
    p=subprocess.run(c,cwd=ROOT,shell=True,capture_output=True,text=True,encoding="utf-8",errors="replace")
    return p.returncode,(p.stdout or "").strip()
def n(s): return 0 if not s else len(s.splitlines())
hook=(ROOT/".githooks/pre-commit").read_text(encoding="utf-8",errors="replace")

print("== hook pattern counts ==")
for pat in ("−12","ICC","分桶","13/14","906","_scan_nature_claims","defect_claim","作用域"):
    print(pat, hook.count(pat))

print("\n== A20 defect_claim_gate tests ==")
print(sh('grep -rln "defect_claim_gate" tests/ 2>/dev/null'))
print("gate py:", (ROOT/"scripts/defect_claim_gate.py").exists())

print("\n== A41 scan tool ==")
print((ROOT/"scripts/_scan_nature_claims.py").exists())
print(sh('python -X utf8 scripts/_scan_nature_claims.py 2>&1 | tail -4'))

print("\n== A66 25 items ==")
p=ROOT/"docs/session-findings-20260924.md"
print("exists",p.exists())
if p.exists():
    t=p.read_text(encoding="utf-8",errors="replace")
    print("len",len(t),"处置 count",t.count("处置"),"未处置 count",t.count("未处置"))

print("\n== A114 作用域 in guidelines ==")
print(sh('grep -rln "作用域" ~/.claude/projects/C--Users-<USER>/memory/*.md 2>/dev/null | wc -l'))
print(sh('grep -c "作用域" CLAUDE.md 2>/dev/null'))

print("\n== 115 COOLDOWN ==")
print("COOLDOWN src:", sh('grep -rn "COOLDOWN" src/ --include=*.py | wc -l')[1])
print("COOLDOWN tests:", sh('grep -rln "COOLDOWN" tests/ 2>/dev/null')[1])
print("_UTIL_TOL tests:", sh('grep -rln "_UTIL_TOL" tests/ 2>/dev/null')[1])

print("\n== 123 script counts ==")
for pat in ("readiness","money_flow","backfill"):
    print(pat, sh(f'ls scripts/ | grep -c "{pat}"')[1])

print("\n== O4 concept board ==")
print(sh('grep -rln "_concept_board_progress\|concept_board" scripts/ --include=*.py | head -8'))
p=ROOT/"scripts/_concept_board_progress.py"
print("mtime", datetime.datetime.fromtimestamp(p.stat().st_mtime) if p.exists() else "missing")

print("\n== 16 cadence config ==")
print(sh('grep -rn "cadence" src/ config* *.yaml *.yml 2>/dev/null | head -5'))

print("\n== 60 gh ==")
print(sh('gh auth status 2>&1 | head -3'))

print("\n== 95 seven items ==")
print(sh('grep -c "①\|②\|③\|④\|⑤\|⑥\|⑦" docs/backlog-master-20260917.md'))

print("\n== A68 completion definition ==")
import importlib.util,sys
sp=importlib.util.spec_from_file_location("b", r"C:/Users/<USER>/finagent/scripts/backlog_status.py")
m=importlib.util.module_from_spec(sp); sys.argv=["b"]; sp.loader.exec_module(m)
d=m.parse(); items=[x for s in d["sections"] for x in s["items"]]
def st(i): return [x for x in items if x["id"]==i][0]["status"]
print("A68 做完:", st("A68").count("做完"), "完成判据:", st("A68").count("完成判据"))
print("A66 做完:", st("A66").count("做完"))

print("\n== A70/A71 立项/预注册 ==")
print(sh('ls docs/ | grep -i "prereg\|预注册" | head -5'))
print("A70 预注册:", st("A70").count("预注册"), "A71 立项:", st("A71").count("立项"))

print("\n== A134 external source ==")
print(sh('grep -rln "delisting_return\|退市收益" src/ scripts/ --include=*.py | head -5'))

print("\n== A177 Gate G ==")
print(sh('grep -rn "Gate G\|gate_g" scripts/ --include=*.py | head -5'))
print(sh('grep -rln "追加行" scripts/ --include=*.py | head -5'))

print("\n== 27 AST ==")
import ast
src=(ROOT/"src/agent/scheduler.py").read_text(encoding="utf-8")
tree=ast.parse(src)
for node in tree.body:
    if isinstance(node,ast.Assign):
        for t in node.targets:
            if isinstance(t,ast.Name) and t.id in ("SCHEDULE","EVENT_BUDGET_MIN"):
                print(t.id, len(node.value.elts) if isinstance(node.value,(ast.List,ast.Tuple)) else len(node.value.keys))
