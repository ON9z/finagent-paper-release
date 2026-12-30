# -*- coding: utf-8 -*-
"""chain10：等 chain9 ⇒ P2 v1 全量 31 条 ⇒ P2 grounded（引用+禁编造+拒确定性）31 条。"""
from __future__ import annotations
import pathlib, subprocess, time
ROOT=pathlib.Path(r"C:/Users/<USER>\finagent"); TMP=ROOT/"logs/tmp/_mc4"
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain10.log"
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
            if "CHAIN9_DONE" in (TMP/"_chain9.log").read_text(encoding="utf-8",errors="replace"): break
        except Exception: pass
        if time.time()-t0>3600: log("WARN chain9 timeout"); break
        time.sleep(20)
    run("P2_V1_31", ["scripts/_mc4_eval_p2_student.py","--adapter","logs/tmp/_mc4/_adapter_p2_full",
        "--out","logs/tmp/_mc4/_eval_p2_full31.jsonl"], TMP/"_eval_p2_full31.log")
    run("P2_GROUNDED_31", ["scripts/_mc4_eval_p2_student.py","--adapter","logs/tmp/_mc4/_adapter_p2_full",
        "--grounded","--out","logs/tmp/_mc4/_eval_p2_grounded31.jsonl"], TMP/"_eval_p2_grounded31.log")
    log(f"CHAIN10_DONE {time.strftime('%H:%M')}")
    return 0
if __name__=="__main__":
    raise SystemExit(main())
