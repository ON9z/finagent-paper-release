# -*- coding: utf-8 -*-
"""文件/代码面证据批（只读）。"""
from __future__ import annotations
import json, os, pathlib, re, subprocess, sys
ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
def sh(cmd):
    p = subprocess.run(cmd, cwd=ROOT, shell=True, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "").strip()
def grep(pat, paths, extra=""):
    rc, out = sh(f'git grep -n -- {extra} "{pat}" -- {paths} 2>/dev/null')
    return rc, out
def count_lines(s): return 0 if not s else len(s.splitlines())

print("== A109 pre-commit ==")
t = (ROOT/".githooks/pre-commit").read_text(encoding="utf-8", errors="replace")
print("lines", len(t.splitlines()))
names = re.findall(r"tests/[\w/\.\-]+\.py", t)
print("named test files", len(names), "unique", len(set(names)))
print("has full pytest tests/ :", bool(re.search(r"pytest\s+(?:-q\s+)?tests/?\s*$", t, re.M)))
print("pytest invocation lines", len([l for l in t.splitlines() if "pytest" in l]))

print("\n== A26 ==")
print(sh('grep -n "^AI_SELECT_ENABLED" src/agent/orchestrator.py'))
keys = []
for line in (ROOT/".env").read_text(encoding="utf-8", errors="replace").splitlines():
    m = re.match(r"\s*([A-Za-z0-9_]+)\s*=", line)
    if m: keys.append(m.group(1))
print("env keys", len(keys), "IWENCAI?", [k for k in keys if "IWENCAI" in k.upper()])
print("keys:", ",".join(keys))

print("\n== A62 sigma_eta ==")
rc,out = sh('grep -rn "sigma_eta" src/ --include=*.py')
print("hits src:", count_lines(out)); print(out[:600])

print("\n== 4 seed() ==")
rc,out = sh('grep -rn "seed()" src/ --include=*.py')
print("hits:", count_lines(out)); print(out[:500])

print("\n== 14 futures_minute ==")
rc,out = sh('grep -rln "futures_minute" --include=*.py .')
print("files:", count_lines(out)); print(out[:800])

print("\n== T4 ==")
print(sh('grep -n "FAST_TRACK_READ_ONLY" src/simulation/paper_broker.py'))

print("\n== W41 ==")
rc,out = sh('grep -rn "list_score_available_before" src/ scripts/ --include=*.py')
print("hits:", count_lines(out))

print("\n== N5 ==")
rc,out = sh('grep -rln "factor.environment.map\|factor_environment_map\|factor-environment-map" src/ scripts/ tests/ --include=*.py')
print("files:", count_lines(out)); print(out[:600])

print("\n== N6 or 0 ==")
rc,out = sh('grep -rn "or 0" --include=*.py src/ scripts/ tests/')
print("lines:", count_lines(out))

print("\n== A143 K-906 过 ==")
rc,out = sh('grep -rn "K-906 过" docs --include=*.md')
print("hits:", count_lines(out)); print(out[:600])

print("\n== A154 68.9% ==")
rc,out = sh('grep -rl "68\.9%" docs scripts src tests')
print("files:", count_lines(out)); print(out[:600])

print("\n== A161 13/14 ==")
for p in ("13/14","8/14"):
    rc,out = sh(f'grep -rn "{p}" docs --include=*.md')
    print(p, "hits", count_lines(out))

print("\n== A141 -12 ==")
rc,out = sh('grep -rn "−12" docs --include=*.md')
print("hits:", count_lines(out))

print("\n== A146 906 ==")
for p in ("906","837","86"):
    rc,out = sh(f'grep -rln "\b{p}\b" docs --include=*.md')
    print(p, "files", count_lines(out))

print("\n== W62 generated_at ==")
rc,out = sh('grep -rn "generated_at" scripts/mechanism_self_service.py')
print("hits:", count_lines(out))

print("\n== #80 stuck-running ==")
rc,out = sh('grep -rn "stuck.running\|stuck_running" src/ scripts/ --include=*.py')
print("hits:", count_lines(out)); print(out[:400])

print("\n== A137 DEAD_EVIDENCE ==")
rc,out = sh('grep -rln "DEAD_EVIDENCE" docs scripts --include=*.md --include=*.py --include=*.json')
print("files:", count_lines(out)); print(out[:600])

print("\n== W26 webhook ==")
rc,out = sh('grep -rn "空 webhook\|webhook" logs/ --include=*.log -l')
print("log files:", count_lines(out))

print("\n== 24 cost json ==")
p = ROOT/"scripts/_cost_rerun_results.json"
print("exists", p.exists(), "mtime", __import__("datetime").datetime.fromtimestamp(p.stat().st_mtime))
j = json.loads(p.read_text(encoding="utf-8"))
print("downstream_gate_W59", j.get("downstream_gate_W59"))

print("\n== W10 env in git ==")
print(sh('git rev-list --all --objects | grep -c "\.env$"'))

print("\n== A118 hashes ==")
for h in ("530ca03","651f7c8"):
    print(h, sh(f'git cat-file -t {h}'))

print("\n== A178 orchestrator ==")
p = ROOT/"src/agent/orchestrator.py"
print("mtime", __import__("datetime").datetime.fromtimestamp(p.stat().st_mtime))
print(sh('git log -1 --format="%h %ad %s" --date=short -- src/agent/orchestrator.py'))

print("\n== 27 schedule ==")
rc,out = sh('grep -n "EVENT_BUDGET_MIN\|^SCHEDULE" src/agent/scheduler.py | head -5')
print(out)
