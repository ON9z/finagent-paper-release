# -*- coding: utf-8 -*-
"""chain15：等 chain14 ⇒ v4 跑小增速 PEG 95 题 ⇒ 配对闸门。"""
from __future__ import annotations
import pathlib,subprocess,time
ROOT=pathlib.Path(r"C:/Users/<USER>\finagent"); TMP=ROOT/"logs/tmp/_mc4"
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain15.log"
def log(m):
    with LOG.open("a",encoding="utf-8") as f: f.write(m+"\n")
def main():
    t0=time.time()
    while True:
        try:
            if "CHAIN14_DONE" in (TMP/"_chain14.log").read_text(encoding="utf-8",errors="replace"): break
        except Exception: pass
        if time.time()-t0>5400: log("WARN chain14 timeout"); break
        time.sleep(15)
    log(f"V4_PEG {time.strftime('%H:%M')}")
    with (TMP/"_v4_peg.log").open("w",encoding="utf-8",errors="replace") as f:
        subprocess.run([PYV,"-u","-X","utf8","scripts/_mc4_quote_eval.py","--adapter",
            "logs/tmp/_mc4/_adapter_quote_v4","--tasks","logs/tmp/_mc4/_peg_hard100_tasks.jsonl",
            "--arms","open","--schema","code","--out","logs/tmp/_mc4/_v4_peg.jsonl"],
            cwd=str(ROOT),stdout=f,stderr=subprocess.STDOUT)
    log(f"PEG_CONFIRM {time.strftime('%H:%M')}")
    with (TMP/"_peg_confirm.log").open("w",encoding="utf-8",errors="replace") as f:
        subprocess.run([PYV,"-u","-X","utf8","scripts/_mc4_peg_confirm.py"],cwd=str(ROOT),stdout=f,stderr=subprocess.STDOUT)
    log(f"CHAIN15_DONE {time.strftime('%H:%M')}")
    return 0
if __name__=="__main__": raise SystemExit(main())
