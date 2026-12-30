# -*- coding: utf-8 -*-
"""chain14：等 v5pilot 落盘 ⇒ v5 OOD-dev 评测 ⇒ v4 OOD-dev 基线 ⇒ v5 闸门。"""
from __future__ import annotations
import pathlib,subprocess,time
ROOT=pathlib.Path(r"C:/Users/<USER>\finagent"); TMP=ROOT/"logs/tmp/_mc4"
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain14.log"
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
            if "adapter 落盘" in (TMP/"_train_v5pilot.log").read_text(encoding="utf-8",errors="replace"): break
        except Exception: pass
        if time.time()-t0>3600: log("WARN train timeout"); break
        time.sleep(15)
    T="logs/tmp/_mc4/_ood_dev200_tasks.jsonl"
    base=["scripts/_mc4_quote_eval.py","--tasks",T,"--arms","open","--schema","code"]
    run("V5_OODDEV", base+["--adapter","logs/tmp/_mc4/_adapter_quote_v5pilot","--out","logs/tmp/_mc4/_v5_ooddev.jsonl"], TMP/"_v5_ooddev.log")
    run("V4_OODDEV", base+["--adapter","logs/tmp/_mc4/_adapter_quote_v4","--out","logs/tmp/_mc4/_v4_ooddev.jsonl"], TMP/"_v4_ooddev.log")
    run("V5_GATE", ["scripts/_mc4_v5_gate.py","logs/tmp/_mc4/_v5_ooddev.jsonl","logs/tmp/_mc4/_v4_ooddev.jsonl"], TMP/"_v5_gate.log")
    log(f"CHAIN14_DONE {time.strftime('%H:%M')}")
    return 0
if __name__=="__main__": raise SystemExit(main())
