# -*- coding: utf-8 -*-
"""chain30：等 F1 四面评测收尾 ⇒ 当前最佳 v8r 跑 hard150（路由面，v4 基线 0.98）⇒ DONE。"""
from __future__ import annotations
import pathlib,subprocess,time
ROOT=pathlib.Path(r"C:/Users/<USER>\finagent"); TMP=ROOT/"logs/tmp/_mc4"
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain30.log"
def log(m):
    with LOG.open("a",encoding="utf-8") as f: f.write(m+"\n")
def main():
    log(f"START {time.strftime('%H:%M')}")
    t0=time.time()
    while True:
        try:
            t=(TMP/"_f1_multiface.log").read_text(encoding="utf-8",errors="replace")
            e=(TMP/"_f1_multiface.err").read_text(encoding="utf-8",errors="replace")
            if "TOTAL" in t or "Traceback" in t or ("Error" in e and e.strip()): break
        except Exception: pass
        if time.time()-t0>7200: log("WARN f1face timeout"); break
        time.sleep(15)
    log(f"F1FACE_DONE {time.strftime('%H:%M')}")
    with (TMP/"_v8r_hard150.log").open("w",encoding="utf-8",errors="replace") as f:
        subprocess.run([PYV,"-u","-X","utf8","scripts/_mc4_quote_eval.py","--adapter",
            "logs/tmp/_mc4/_adapter_quote_v8r","--tasks","logs/tmp/_mc4/_hard150_tasks.jsonl",
            "--arms","open","--schema","code","--out","logs/tmp/_mc4/_v8r_hard150.jsonl"],
            cwd=str(ROOT),stdout=f,stderr=subprocess.STDOUT)
    log(f"CHAIN30_DONE {time.strftime('%H:%M')}")
    return 0
if __name__=="__main__": raise SystemExit(main())
