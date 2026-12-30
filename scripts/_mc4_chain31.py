# -*- coding: utf-8 -*-
"""chain31：等 chain30（v8r hard150）⇒ v8r 跑 product40（产品面，v4 基线 40/40）⇒ DONE。"""
from __future__ import annotations
import pathlib,subprocess,time
ROOT=pathlib.Path(r"C:/Users/<USER>\finagent"); TMP=ROOT/"logs/tmp/_mc4"
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain31.log"
def log(m):
    with LOG.open("a",encoding="utf-8") as f: f.write(m+"\n")
def main():
    log(f"START {time.strftime('%H:%M')}")
    t0=time.time()
    while True:
        try:
            if "CHAIN30_DONE" in (TMP/"_chain30.log").read_text(encoding="utf-8",errors="replace"): break
        except Exception: pass
        if time.time()-t0>9000: log("WARN chain30 timeout"); break
        time.sleep(20)
    log(f"CHAIN30_SEEN {time.strftime('%H:%M')}")
    with (TMP/"_v8r_product40.log").open("w",encoding="utf-8",errors="replace") as f:
        subprocess.run([PYV,"-u","-X","utf8","scripts/_mc4_quote_eval.py","--adapter",
            "logs/tmp/_mc4/_adapter_quote_v8r","--tasks","logs/tmp/_mc4/_product40_tasks.jsonl",
            "--arms","open","--schema","code","--out","logs/tmp/_mc4/_v8r_product40.jsonl"],
            cwd=str(ROOT),stdout=f,stderr=subprocess.STDOUT)
    log(f"CHAIN31_DONE {time.strftime('%H:%M')}")
    return 0
if __name__=="__main__": raise SystemExit(main())
