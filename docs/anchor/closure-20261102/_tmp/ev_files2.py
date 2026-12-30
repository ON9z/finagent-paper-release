# -*- coding: utf-8 -*-
from __future__ import annotations
import json, pathlib, re, subprocess, datetime
ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
def sh(cmd):
    p = subprocess.run(cmd, cwd=ROOT, shell=True, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "").strip()
def n(s): return 0 if not s else len(s.splitlines())

print("== A62 call sites ==")
print(sh('grep -rn "sigma_eta=" src/ --include=*.py'))
print("def/usage in src:", sh('grep -rn "sigma_eta" src/ --include=*.py')[1].count("\n")+1)

print("\n== 14 src only ==")
rc,out = sh('grep -rln "futures_minute" src/ --include=*.py')
print("src files:", n(out)); print(out[:400])
rc,out = sh('grep -rln "futures_minute" scripts/ --include=*.py')
print("scripts files:", n(out)); print(out[:600])

print("\n== N6 counts ==")
for cmd in ('grep -rn "or 0" --include=*.py src/ scripts/ tests/', 'grep -ro "or 0" --include=*.py src/ scripts/ tests/'):
    rc,out = sh(cmd); print(cmd, "->", n(out))
rc,out = sh('grep -rn "or 0" --include=*.py src/ | wc -l'); print("src only lines", out)

print("\n== A146 plain ==")
for p in ("906","837"):
    rc,out = sh(f'grep -rln "{p}" docs --include=*.md'); print(p,"files",n(out))

print("\n== A147 ICC ==")
for p in ("ICC","design effect","有效 n"):
    rc,out = sh(f'grep -rln "{p}" docs --include=*.md'); print(p,"files",n(out))

print("\n== A148 enum ==")
rc,out = sh('grep -rn "enum" scripts/mc4_ruler*.py scripts/*ruler*.py 2>/dev/null')
print("hits:", n(out)); print(out[:400])

print("\n== A149 分桶 ==")
rc,out = sh('grep -rln "分桶" docs --include=*.md'); print("files", n(out)); print(out[:300])

print("\n== A177 白名单 ==")
rc,out = sh('grep -rn "白名单" docs/backlog-master-20260917.md scripts/*.py 2>/dev/null | head -12')
print(out[:900])

print("\n== A137 DEAD_EVIDENCE ==")
rc,out = sh('grep -rln "DEAD_EVIDENCE" docs scripts --include=*.md --include=*.py --include=*.json')
print("files", n(out)); print(out[:500])

print("\n== W26 webhook logs ==")
rc,out = sh('grep -rln "webhook" logs/ 2>/dev/null | head -8')
print("files", n(out)); print(out[:400])

print("\n== 24 cost json ==")
p = ROOT/"scripts/_cost_rerun_results.json"
print("exists", p.exists(), "mtime", datetime.datetime.fromtimestamp(p.stat().st_mtime))
j = json.loads(p.read_text(encoding="utf-8"))
print("W59", json.dumps(j.get("downstream_gate_W59"), ensure_ascii=False)[:200])

print("\n== W10 env in git ==")
print(sh('git rev-list --all --objects | grep -c "[.]env$"'))
print(sh('git ls-files | grep -c "[.]env$"'))

print("\n== A118 hashes ==")
for h in ("530ca03","651f7c8"):
    print(h, sh(f'git cat-file -t {h}'))

print("\n== A178 orchestrator ==")
p = ROOT/"src/agent/orchestrator.py"
print("mtime", datetime.datetime.fromtimestamp(p.stat().st_mtime))
print(sh('git log -1 --format="%h %ad %s" --date=short -- src/agent/orchestrator.py'))

print("\n== A133 queue product ==")
for p in ("logs/tmp/_mc4/_ruler_runs/s20261019_n1rule3_arm-R_nf4.json",):
    q = ROOT/p; print(p, q.exists(), datetime.datetime.fromtimestamp(q.stat().st_mtime) if q.exists() else "")

print("\n== W72 ollama ==")
print(sh('curl -s -o /dev/null -w "%{http_code}" --max-time 3 http://localhost:11434/api/tags'))

print("\n== 60 gh ==")
print(sh('gh auth status 2>&1 | head -4'))

print("\n== A95 mem ==")
print(sh('python -X utf8 -c "import ctypes" 2>/dev/null; '))
