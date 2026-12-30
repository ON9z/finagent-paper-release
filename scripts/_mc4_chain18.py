# -*- coding: utf-8 -*-
"""chain18：等 chain17 ⇒ 训 v6s（128 短蒸馏）⇒ OOD-dev 评测 ⇒ 对 v4 闸门（描述）。"""
from __future__ import annotations
import pathlib,subprocess,time
ROOT=pathlib.Path(r"C:/Users/<USER>\finagent"); TMP=ROOT/"logs/tmp/_mc4"
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain18.log"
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
            if "CHAIN17_DONE" in (TMP/"_chain17.log").read_text(encoding="utf-8",errors="replace"): break
        except Exception: pass
        if time.time()-t0>5400: log("WARN chain17 timeout"); break
        time.sleep(15)
    run("V6S_SFT", ["scripts/mc4_qlora_train.py","--corpus","logs/tmp/_mc4/quote_corpus_v6s",
        "--out","logs/tmp/_mc4/_adapter_quote_v6s","--config","full","--seq","1024","--epochs","1",
        "--target-raw"], TMP/"_train_v6s.log")
    run("V6S_OODDEV", ["scripts/_mc4_quote_eval.py","--adapter","logs/tmp/_mc4/_adapter_quote_v6s",
        "--tasks","logs/tmp/_mc4/_ood_dev200_tasks.jsonl","--arms","open","--schema","code",
        "--out","logs/tmp/_mc4/_v6s_ooddev.jsonl"], TMP/"_v6s_ooddev.log")
    run("V6S_GATE", ["scripts/_mc4_v5_gate.py","logs/tmp/_mc4/_v6s_ooddev.jsonl","logs/tmp/_mc4/_v4_ooddev.jsonl"],
        TMP/"_v6s_gate.log")
    log(f"CHAIN18_DONE {time.strftime('%H:%M')}")
    return 0
if __name__=="__main__": raise SystemExit(main())
