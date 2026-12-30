# -*- coding: utf-8 -*-
"""chain42：等 A/B 管线 analyze（conjunction）⇒ 显存回落 ⇒ 选股面学生基线（base、v8r）⇒ DONE。"""
from __future__ import annotations
import pathlib,subprocess,time,sys
HERE=pathlib.Path(__file__).resolve().parent; ROOT=HERE.parent; TMP=ROOT/'logs/tmp/_mc4'
sys.path.insert(0,str(HERE))
import _mc4_run_guard as RG
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain42.log"
def log(m):
    with LOG.open("a",encoding="utf-8") as f: f.write(f"{time.strftime('%H:%M')} {m}\n")
def run(name,args,out):
    log(f"RUN {name}")
    with out.open("w",encoding="utf-8",errors="replace") as f:
        r=subprocess.run([PYV,"-u","-X","utf8"]+args,cwd=str(ROOT),stdout=f,stderr=subprocess.STDOUT)
    log(f"END {name} rc={r.returncode}")
    return r.returncode
def main():
    log("START")
    t0=time.time()
    while True:
        try:
            if 'conjunction' in (TMP/'_ab_analyze.log').read_text(encoding='utf-8',errors='replace'): break
        except Exception: pass
        if time.time()-t0>8*3600: log("ABORT analyze timeout"); return 2
        time.sleep(30)
    log("AB_ANALYZE_SEEN")
    RG.wait_gpu_free(limit_mb=1500,timeout=3600,poll=15,log=log)
    run("select_base",["scripts/_mc4_select_eval.py","--adapter","","--out","logs/tmp/_mc4/_select_base.jsonl"],TMP/"_select_base.log")
    RG.wait_gpu_free(limit_mb=1500,timeout=3600,poll=15,log=log)
    run("select_v8r",["scripts/_mc4_select_eval.py","--adapter","logs/tmp/_mc4/_adapter_quote_v8r","--out","logs/tmp/_mc4/_select_v8r.jsonl"],TMP/"_select_v8r.log")
    log("CHAIN42_DONE")
    return 0
if __name__=="__main__": raise SystemExit(main())
