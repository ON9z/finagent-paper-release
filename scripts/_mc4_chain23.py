# -*- coding: utf-8 -*-
"""chain23：等 chain22 ⇒ F1 训练（48×2ep, seq1024, 短目标）⇒ P2 31 评测 ⇒ SUMMARY。"""
from __future__ import annotations
import pathlib,subprocess,time
ROOT=pathlib.Path(r"C:/Users/<USER>\finagent"); TMP=ROOT/"logs/tmp/_mc4"
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain23.log"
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
            if "CHAIN22_DONE" in (TMP/"_chain22.log").read_text(encoding="utf-8",errors="replace"): break
        except Exception: pass
        if time.time()-t0>1800: log("WARN chain22 timeout"); break
        time.sleep(15)
    log(f"F1_SFT {time.strftime('%H:%M')}")
    run("F1_SFT", ["scripts/mc4_qlora_train.py","--corpus","logs/tmp/_mc4/mc4_p2_f1/train",
        "--out","logs/tmp/_mc4/_adapter_p2_f1","--config","full","--seq","1024","--epochs","2","--target-raw"],
        TMP/"_train_p2_f1.log")
    run("F1_EVAL", ["scripts/_mc4_eval_p2_student.py","--adapter","logs/tmp/_mc4/_adapter_p2_f1",
        "--out","logs/tmp/_mc4/_eval_p2_f1.jsonl"], TMP/"_eval_p2_f1.log")
    log(f"CHAIN23_DONE {time.strftime('%H:%M')}")
    return 0
if __name__=="__main__": raise SystemExit(main())
