# -*- coding: utf-8 -*-
"""chain24：等 chain23 ⇒ M1 消融（v8 去掉复合 400 条）训练 ⇒ A 面（rule-off）评测 ⇒ SUMMARY。"""
from __future__ import annotations
import pathlib,subprocess,time
ROOT=pathlib.Path(r"C:/Users/<USER>\finagent"); TMP=ROOT/"logs/tmp/_mc4"
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain24.log"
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
            if "CHAIN23_DONE" in (TMP/"_chain23.log").read_text(encoding="utf-8",errors="replace"): break
        except Exception: pass
        if time.time()-t0>5400: log("WARN chain23 timeout"); break
        time.sleep(15)
    run("M1_SFT", ["scripts/mc4_qlora_train.py","--corpus","logs/tmp/_mc4/quote_corpus_v8nc",
        "--out","logs/tmp/_mc4/_adapter_v8nc","--config","full","--seq","1024","--epochs","1","--target-raw"],
        TMP/"_train_v8nc.log")
    run("M1_A_EVAL", ["scripts/_mc4_quote_eval.py","--adapter","logs/tmp/_mc4/_adapter_v8nc",
        "--tasks","logs/tmp/_mc4/_faceA_code_tasks.jsonl","--arms","open","--schema","code",
        "--out","logs/tmp/_mc4/_v8nc_A.jsonl"], TMP/"_v8nc_A.log")
    log(f"CHAIN24_DONE {time.strftime('%H:%M')}")
    return 0
if __name__=="__main__": raise SystemExit(main())
