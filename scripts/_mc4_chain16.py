# -*- coding: utf-8 -*-
"""chain16：等 chain15 ⇒ 训 v6（164 蒸馏验证）⇒ OOD-dev 评测 ⇒ 对 v4 闸门。"""
from __future__ import annotations
import pathlib,subprocess,time
ROOT=pathlib.Path(r"C:/Users/<USER>\finagent"); TMP=ROOT/"logs/tmp/_mc4"
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain16.log"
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
            if "CHAIN15_DONE" in (TMP/"_chain15.log").read_text(encoding="utf-8",errors="replace"): break
        except Exception: pass
        if time.time()-t0>7200: log("WARN chain15 timeout"); break
        time.sleep(15)
    run("V6_SFT", ["scripts/mc4_qlora_train.py","--corpus","logs/tmp/_mc4/quote_corpus_v6",
        "--out","logs/tmp/_mc4/_adapter_quote_v6","--config","full","--seq","1024","--epochs","1","--target-raw"],
        TMP/"_train_v6.log")
    run("V6_OODDEV", ["scripts/_mc4_quote_eval.py","--adapter","logs/tmp/_mc4/_adapter_quote_v6",
        "--tasks","logs/tmp/_mc4/_ood_dev200_tasks.jsonl","--arms","open","--schema","code",
        "--out","logs/tmp/_mc4/_v6_ooddev.jsonl"], TMP/"_v6_ooddev.log")
    run("V6_GATE", ["scripts/_mc4_v5_gate.py","logs/tmp/_mc4/_v6_ooddev.jsonl","logs/tmp/_mc4/_v4_ooddev.jsonl"],
        TMP/"_v6_gate.log")
    log(f"CHAIN16_DONE {time.strftime('%H:%M')}")
    return 0
if __name__=="__main__": raise SystemExit(main())
