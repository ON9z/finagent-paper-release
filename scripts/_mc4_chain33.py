# -*- coding: utf-8 -*-
"""chain33：等 chain31 ⇒ 程序评测驱动冒烟(3 条) ⇒ base 地板评测(clean,rebind 100) ⇒ P2 F1 风险规则复评。"""
from __future__ import annotations
import json,pathlib,subprocess,time
ROOT=pathlib.Path(r"C:/Users/<USER>\finagent"); TMP=ROOT/"logs/tmp/_mc4"
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain33.log"
def log(m):
    with LOG.open("a",encoding="utf-8") as f: f.write(f"{time.strftime('%H:%M')} {m}\n")
def run(name,args,out):
    log(f"RUN {name}")
    with out.open("w",encoding="utf-8",errors="replace") as f:
        r=subprocess.run([PYV,"-u","-X","utf8"]+args,cwd=str(ROOT),stdout=f,stderr=subprocess.STDOUT)
    log(f"END {name} rc={r.returncode}")
    return r.returncode
def main():
    log("START")
    t0=time.time()
    while True:
        try:
            if "CHAIN31_DONE" in (TMP/"_chain31.log").read_text(encoding="utf-8",errors="replace"): break
        except Exception: pass
        if time.time()-t0>9000: log("WARN chain31 timeout"); break
        time.sleep(20)
    log("CHAIN31_SEEN")
    rc=run("smoke3",["scripts/_mc4_prog_eval_student.py","--adapter","","--faces","clean,rebind",
        "--limit","3","--out","logs/tmp/_mc4/_prog_eval_smoke3.jsonl"],TMP/"_prog_eval_smoke3.log")
    smoke_ok=False
    try: smoke_ok="SUMMARY" in (TMP/"_prog_eval_smoke3.log").read_text(encoding="utf-8",errors="replace")
    except Exception: pass
    log(f"SMOKE ok={smoke_ok}")
    if not smoke_ok:
        log("ABORT smoke failed"); return 1
    run("base_faceA",["scripts/_mc4_quote_eval.py","--adapter","","--tasks",
        "logs/tmp/_mc4/_faceA_code_tasks.jsonl","--arms","open","--schema","code",
        "--out","logs/tmp/_mc4/_base_faceA.jsonl"],TMP/"_base_faceA.log")
    run("base_eval",["scripts/_mc4_prog_eval_student.py","--adapter","","--faces","clean,rebind",
        "--out","logs/tmp/_mc4/_prog_eval_base.jsonl"],TMP/"_prog_eval_base.log")
    run("f1_risk",["scripts/_mc4_eval_p2_student.py","--adapter","logs/tmp/_mc4/_adapter_p2_f1",
        "--tasks","logs/tmp/_mc4/mc4_p2_f1/test/eval_tasks.jsonl","--risk-rule",
        "--out","logs/tmp/_mc4/_eval_p2_f1_risk.jsonl"],TMP/"_eval_p2_f1_risk.log")
    log("CHAIN33_DONE")
    return 0
if __name__=="__main__": raise SystemExit(main())
