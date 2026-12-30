# -*- coding: utf-8 -*-
"""chain22：v9 四臂门控（clean/corrupt/rebind/基线）—— 一个驱动，训完即评，不再断链。"""
from __future__ import annotations
import pathlib,subprocess,time
ROOT=pathlib.Path(r"C:/Users/<USER>\finagent"); TMP=ROOT/"logs/tmp/_mc4"
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain22.log"
def log(m):
    with LOG.open("a",encoding="utf-8") as f: f.write(m+"\n")
def run(name,args,out):
    log(f"{name} {time.strftime('%H:%M')}")
    with out.open("w",encoding="utf-8",errors="replace") as f:
        subprocess.run([PYV,"-u","-X","utf8"]+args,cwd=str(ROOT),stdout=f,stderr=subprocess.STDOUT)
def main():
    log(f"START {time.strftime('%H:%M')}")
    base=["scripts/_mc4_prog_eval.py","--adapter","logs/tmp/_mc4/_adapter_v9"
          if False else "logs/tmp/_mc4/_adapter_v9"]
    run("V9_CLEAN", ["scripts/_mc4_prog_eval.py","--adapter","logs/tmp/_mc4/_adapter_v9",
        "--items","logs/tmp/_mc4/_prog_eval100.jsonl","--out","logs/tmp/_mc4/_v9_prog_clean.jsonl"],
        TMP/"_v9_prog_clean.log")
    run("V9_CORRUPT", ["scripts/_mc4_prog_eval.py","--adapter","logs/tmp/_mc4/_adapter_v9",
        "--items","logs/tmp/_mc4/_prog_eval100_corrupt.jsonl","--out","logs/tmp/_mc4/_v9_prog_corrupt.jsonl"],
        TMP/"_v9_prog_corrupt.log")
    run("V9_REBIND", ["scripts/_mc4_prog_eval.py","--adapter","logs/tmp/_mc4/_adapter_v9",
        "--items","logs/tmp/_mc4/_prog_eval100_rebind.jsonl","--out","logs/tmp/_mc4/_v9_prog_rebind.jsonl"],
        TMP/"_v9_prog_rebind.log")
    run("BASELINE", ["scripts/_mc4_prog_baseline.py"], TMP/"_prog_baseline.log")
    log(f"CHAIN22_DONE {time.strftime('%H:%M')}")
    return 0
if __name__=="__main__": raise SystemExit(main())
