# -*- coding: utf-8 -*-
from __future__ import annotations
import ctypes, datetime, json, pathlib, re, subprocess
ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
def sh(cmd):
    p = subprocess.run(cmd, cwd=ROOT, shell=True, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "").strip()
def n(s): return 0 if not s else len(s.splitlines())

print("== A95 memory ==")
class MS(ctypes.Structure):
    _fields_=[("dwLength",ctypes.c_ulong),("dwMemoryLoad",ctypes.c_ulong),
              ("ullTotalPhys",ctypes.c_ulonglong),("ullAvailPhys",ctypes.c_ulonglong),
              ("ullTotalPageFile",ctypes.c_ulonglong),("ullAvailPageFile",ctypes.c_ulonglong),
              ("ullTotalVirtual",ctypes.c_ulonglong),("ullAvailVirtual",ctypes.c_ulonglong),
              ("ullAvailExtendedVirtual",ctypes.c_ulonglong)]
m=MS(); m.dwLength=ctypes.sizeof(MS)
ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
print(f"avail_MB={m.ullAvailPhys/1048576:.1f} total_MB={m.ullTotalPhys/1048576:.1f} load={m.dwMemoryLoad}%")

print("\n== A139 fake kind ==")
d = ROOT/"logs/tmp/_mc4/_ruler_runs"
files = sorted(d.glob("*.json")) if d.exists() else []
fake=0; nowarn=0
for f in files:
    try: j=json.loads(f.read_text(encoding="utf-8"))
    except Exception: continue
    s=json.dumps(j, ensure_ascii=False)
    k=j.get("kind") if isinstance(j,dict) else None
    if isinstance(k,str) and k and not re.match(r"^(hard_ruler|mc4|arm|R_|L\d)", k):
        fake+=1
        if "engine_label_warning" not in s: nowarn+=1
print("files", len(files), "fake_kind", fake, "no_warning", nowarn)

print("\n== A140 0.0 ==")
p = pathlib.Path("<EXCLUDED_DATA_ROOT>/_mc4_archive_20261101/v5_experiment_20261026/ARM_VERDICT_V5.json")
print("exists", p.exists())
if p.exists():
    j=json.loads(p.read_text(encoding="utf-8"))
    print("K_measured", j.get("K_measured"))
    print("vs_teacher", j.get("vs_teacher"))

print("\n== 53 S1/S2 ==")
rc,out = sh('ls scripts/*failopen* scripts/*money* 2>/dev/null')
print(out)
print("failopen_census exists", (ROOT/"scripts/failopen_census.py").exists())

print("\n== A141 hook wiring ==")
for pat in ("−12","margin","σ"):
    rc,out = sh(f'grep -c "{pat}" .githooks/pre-commit 2>/dev/null')
    print(pat, out)

print("\n== A146/A147/A149/A161 hook wiring ==")
for pat in ("906","ICC","分桶","13/14"):
    rc,out = sh(f'grep -c "{pat}" .githooks/pre-commit 2>/dev/null')
    print(pat, out)

print("\n== A177 白名单 in ledger ==")
rc,out = sh('grep -c "白名单" docs/backlog-master-20260917.md')
print("ledger hits", out)
rc,out = sh('grep -rn "WHITELIST\|whitelist" scripts/gate_g*.py 2>/dev/null | head -5')
print(out[:300])

print("\n== A87 calendar ==")
rc,out = sh('grep -rn "2026-12-31" src/utils/trading_calendar.py src/*/trading_calendar.py 2>/dev/null | head -6')
print(out[:500])
rc,out = sh('grep -rln "466" docs --include=*.md | head -5')
print("466 files", out[:300])

print("\n== A144 seed arms ==")
rc,out = sh('ls logs/tmp/_mc4/_ruler_runs/ | grep -ci "seed"')
print("seed-named products", out)
rc,out = sh('grep -rln "不同 seed" logs/tmp/_mc4/*.json 2>/dev/null | head -3')
print(out[:300])

print("\n== K3 PBO ==")
rc,out = sh('grep -rln "PBO\|CPCV" scripts/ --include=*.py | head -6')
print(out[:400])
rc,out = sh('ls docs/ 2>/dev/null | grep -i "k3\|pbo" | head -5')
print(out[:300])

print("\n== 45 pead ==")
rc,out = sh('python -X utf8 scripts/pead_check_closure.py 2>&1 | tail -5; echo RC=$?')
print(out[:600])

print("\n== W29 completeness ==")
rc,out = sh('python -X utf8 scripts/_check_qfq_completeness.py --days 20 2>&1 | tail -6; echo RC=$?')
print(out[:800])
