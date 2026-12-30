# -*- coding: utf-8 -*-
"""chain40：A/B 训练与评测（语料已建成 123 对；清单已 PASS）。
train A → eval A(四面) → train B → eval B(四面) → 四面回归(A) → 判读。"""
from __future__ import annotations
import pathlib,subprocess,time
ROOT=pathlib.Path(r"C:/Users/<USER>\finagent"); TMP=ROOT/"logs/tmp/_mc4"
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain40.log"
def log(m):
    with LOG.open("a",encoding="utf-8") as f: f.write(f"{time.strftime('%H:%M')} {m}\n")
def run(name,args,out=None):
    log(f"RUN {name}")
    with (out or (TMP/f"_{name}.log")).open("w",encoding="utf-8",errors="replace") as f:
        r=subprocess.run([PYV,"-u","-X","utf8"]+args,cwd=str(ROOT),stdout=f,stderr=subprocess.STDOUT)
    log(f"END {name} rc={r.returncode}")
    return r.returncode
def main():
    log("START")
    run("train_A",["scripts/mc4_qlora_train.py","--corpus","logs/tmp/_mc4/mc4_prog_ab_A",
        "--out","logs/tmp/_mc4/_adapter_prog_A","--config","full","--seq","1024","--epochs","1","--raw-corpus","--target-raw"])
    run("eval_A",["scripts/_mc4_prog_eval_student.py","--adapter","logs/tmp/_mc4/_adapter_prog_A",
        "--faces","clean,rebind,date,corrupt","--out","logs/tmp/_mc4/_prog_eval_A.jsonl"])
    run("train_B",["scripts/mc4_qlora_train.py","--corpus","logs/tmp/_mc4/mc4_prog_ab_B",
        "--out","logs/tmp/_mc4/_adapter_prog_B","--config","full","--seq","1024","--epochs","1","--raw-corpus","--target-raw"])
    run("eval_B",["scripts/_mc4_prog_eval_student.py","--adapter","logs/tmp/_mc4/_adapter_prog_B",
        "--faces","clean,rebind,date,corrupt","--out","logs/tmp/_mc4/_prog_eval_B.jsonl"])
    run("face_A",["scripts/_mc4_v8_eval.py","--adapter","logs/tmp/_mc4/_adapter_prog_A",
        "--out","logs/tmp/_mc4/_progA_multiface.jsonl"])
    run("analyze",["scripts/_mc4_ab_analyze.py"],TMP/"_ab_analyze.log")
    log("CHAIN40_DONE")
    return 0
if __name__=="__main__": raise SystemExit(main())
