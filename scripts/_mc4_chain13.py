# -*- coding: utf-8 -*-
"""chain13：等 v3 fresh50 收尾 ⇒ v4 跑产品40（学生侧，GPU；不发 i问财）。"""
from __future__ import annotations
import pathlib, subprocess, time
ROOT=pathlib.Path(r"C:/Users/<USER>\finagent"); TMP=ROOT/"logs/tmp/_mc4"
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain13.log"
def log(m):
    with LOG.open("a",encoding="utf-8") as f: f.write(m+"\n")
def main():
    t0=time.time()
    while True:
        try:
            if "SUMMARY" in (TMP/"_v3_fresh50_span.log").read_text(encoding="utf-8",errors="replace"): break
        except Exception: pass
        if time.time()-t0>1800: log("WARN v3 timeout"); break
        time.sleep(15)
    log(f"V4_PRODUCT40 {time.strftime('%H:%M')}")
    with (TMP/"_v4_product40.log").open("w",encoding="utf-8",errors="replace") as f:
        subprocess.run([PYV,"-u","-X","utf8","scripts/_mc4_quote_eval.py","--adapter",
            "logs/tmp/_mc4/_adapter_quote_v4","--tasks","logs/tmp/_mc4/_product40_tasks.jsonl",
            "--arms","open","--schema","code","--out","logs/tmp/_mc4/_v4_product40.jsonl"],
            cwd=str(ROOT),stdout=f,stderr=subprocess.STDOUT)
    log(f"CHAIN13_DONE {time.strftime('%H:%M')}")
    return 0
if __name__=="__main__": raise SystemExit(main())
