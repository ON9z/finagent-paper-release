# -*- coding: utf-8 -*-
"""chain28：F1 风险定向 1 轮（同 prompt 加风险句）→ 31 条评测 → SUMMARY。"""
from __future__ import annotations
import pathlib,subprocess,time
ROOT=pathlib.Path(r"C:/Users/<USER>\finagent"); TMP=ROOT/"logs/tmp/_mc4"
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain28.log"
def log(m):
    with LOG.open("a",encoding="utf-8") as f: f.write(m+"\n")
def run(name,args,out):
    log(f"{name} {time.strftime('%H:%M')}")
    with out.open("w",encoding="utf-8",errors="replace") as f:
        subprocess.run([PYV,"-u","-X","utf8"]+args,cwd=str(ROOT),stdout=f,stderr=subprocess.STDOUT)
def main():
    log(f"START {time.strftime('%H:%M')}")
    run("F1B_SFT", ["scripts/mc4_qlora_train.py","--corpus","logs/tmp/_mc4/mc4_p2_f1b/train",
        "--out","logs/tmp/_mc4/_adapter_p2_f1b","--config","full","--seq","1024","--epochs","2","--target-raw"],
        TMP/"_train_p2_f1b.log")
    run("F1B_EVAL", ["scripts/_mc4_eval_p2_student.py","--adapter","logs/tmp/_mc4/_adapter_p2_f1b",
        "--tasks","logs/tmp/_mc4/mc4_p2_f1b/test/eval_tasks.jsonl","--out","logs/tmp/_mc4/_eval_p2_f1b.jsonl"],
        TMP/"_eval_p2_f1b.log")
    log(f"CHAIN28_DONE {time.strftime('%H:%M')}")
    return 0
if __name__=="__main__": raise SystemExit(main())
