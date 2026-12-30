# -*- coding: utf-8 -*-
"""chain38：等 gov-F1 ⇒ gov-v8r ⇒ base 的 corrupt 面（补齐地板）。"""
from __future__ import annotations
import pathlib,subprocess,time
ROOT=pathlib.Path(r"C:/Users/<USER>\finagent"); TMP=ROOT/"logs/tmp/_mc4"
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain38.log"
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
            t=(TMP/'_gov_modelonly_f1.log').read_text(encoding="utf-8",errors="replace")
            if "DONE" in t: break
        except Exception: pass
        if time.time()-t0>3600: log("WARN govf1 timeout"); break
        time.sleep(10)
    log("GOVF1_SEEN")
    run("gov_v8r",["scripts/_mc4_gov_modelonly.py","--adapter","logs/tmp/_mc4/_adapter_quote_v8r",
        "--out","logs/tmp/_mc4/_gov_modelonly_v8r.jsonl"],TMP/"_gov_modelonly_v8r.log")
    run("base_corrupt",["scripts/_mc4_prog_eval_student.py","--adapter","","--faces","corrupt",
        "--out","logs/tmp/_mc4/_prog_eval_base_corrupt.jsonl"],TMP/"_prog_eval_base_corrupt.log")
    log("CHAIN38_DONE")
    return 0
if __name__=="__main__": raise SystemExit(main())
