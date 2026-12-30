# -*- coding: utf-8 -*-
"""chain25（复测批）：等 chain24 ⇒ RT1/RT2/RT3/RT4/RT5 重跑 ⇒ SUMMARY。"""
from __future__ import annotations
import pathlib,subprocess,time
ROOT=pathlib.Path(r"C:/Users/<USER>\finagent"); TMP=ROOT/"logs/tmp/_mc4"
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain25.log"
def log(m):
    with LOG.open("a",encoding="utf-8") as f: f.write(m+"\n")
def run(name,args,out):
    log(f"{name} {time.strftime('%H:%M')}")
    with out.open("w",encoding="utf-8",errors="replace") as f:
        subprocess.run([PYV,"-u","-X","utf8"]+args,cwd=str(ROOT),stdout=f,stderr=subprocess.STDOUT)
def main():
    t0=time.time()
    while True:
        try:
            if "CHAIN24_DONE" in (TMP/"_chain24.log").read_text(encoding="utf-8",errors="replace"): break
        except Exception: pass
        if time.time()-t0>7200: log("WARN chain24 timeout"); break
        time.sleep(15)
    R=["scripts/_mc4_eval_r_student.py","--adapter","logs/tmp/_mc4/_adapter_r_trace_full",
       "--arm","trace","--set","test","--max-new","800"]
    run("RT1_RTRACE", R+["--out","logs/tmp/_mc4/_retest_r_trace.jsonl"], TMP/"_retest_r_trace.log")
    run("RT2_R3", ["scripts/_mc4_eval_r_student.py","--adapter","logs/tmp/_mc4/_adapter_r34",
        "--arm","trace","--set","test","--type","R3","--max-new","800","--out","logs/tmp/_mc4/_retest_r3.jsonl"],
        TMP/"_retest_r3.log")
    run("RT2_R4", ["scripts/_mc4_eval_r_student.py","--adapter","logs/tmp/_mc4/_adapter_r34",
        "--arm","trace","--set","test","--type","R4","--max-new","800","--out","logs/tmp/_mc4/_retest_r4.jsonl"],
        TMP/"_retest_r4.log")
    run("RT3_R2", ["scripts/_mc4_eval_r_student.py","--adapter","logs/tmp/_mc4/_adapter_r2_clean",
        "--arm","trace","--set","test","--type","R2","--max-new","800","--out","logs/tmp/_mc4/_retest_r2.jsonl"],
        TMP/"_retest_r2.log")
    run("RT4_QUOTE_V1", ["scripts/_mc4_quote_eval.py","--adapter","logs/tmp/_mc4/_adapter_quote_v1",
        "--tasks","logs/tmp/_mc4/_quote_eval_tasks.jsonl","--schema","span","--arms","open",
        "--out","logs/tmp/_mc4/_retest_quote_v1.jsonl"], TMP/"_retest_quote_v1.log")
    run("RT5_QUOTE_V3", ["scripts/_mc4_quote_eval.py","--adapter","logs/tmp/_mc4/_adapter_quote_v3",
        "--tasks","logs/tmp/_mc4/_quote_eval_tasks_v2.jsonl","--schema","span","--arms","open",
        "--out","logs/tmp/_mc4/_retest_quote_v3.jsonl"], TMP/"_retest_quote_v3.log")
    log(f"CHAIN25_DONE {time.strftime('%H:%M')}")
    return 0
if __name__=="__main__": raise SystemExit(main())
