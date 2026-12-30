# -*- coding: utf-8 -*-
"""chain12：等 v4 adapter 落盘 ⇒ dev40 评测（S/E）⇒ fresh50 评测（S/E/选行失败，闸门）。"""
from __future__ import annotations
import pathlib, subprocess, time
ROOT=pathlib.Path(r"C:/Users/<USER>\finagent"); TMP=ROOT/"logs/tmp/_mc4"
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain12.log"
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
            if "adapter 落盘" in (TMP/"_train_quote_v4.log").read_text(encoding="utf-8",errors="replace"): break
        except Exception: pass
        if time.time()-t0>3600: log("WARN train timeout"); break
        time.sleep(15)
    base=["scripts/_mc4_quote_eval.py","--adapter","logs/tmp/_mc4/_adapter_quote_v4","--arms","open","--schema","code"]
    run("V4_DEV40", base+["--tasks","logs/tmp/_mc4/_dev40_tasks_v4.jsonl","--out","logs/tmp/_mc4/_v4_dev40.jsonl"], TMP/"_v4_dev40.log")
    run("V4_FRESH50", base+["--tasks","logs/tmp/_mc4/_fresh50_tasks.jsonl","--out","logs/tmp/_mc4/_v4_fresh50.jsonl"], TMP/"_v4_fresh50.log")
    run("V4_GATE_DEV", ["scripts/_mc4_v4_gate.py","logs/tmp/_mc4/_v4_dev40.jsonl"], TMP/"_v4_gate_dev.log")
    run("V4_GATE_FRESH", ["scripts/_mc4_v4_gate.py","logs/tmp/_mc4/_v4_fresh50.jsonl"], TMP/"_v4_gate_fresh.log")
    log(f"CHAIN12_DONE {time.strftime('%H:%M')}")
    return 0
if __name__=="__main__": raise SystemExit(main())
