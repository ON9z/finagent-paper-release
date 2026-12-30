# -*- coding: utf-8 -*-
"""chain39：等 chain38 ⇒ v9 adapter 在新四面仪器上的复测（v9 提示格式，逐字复刻）。"""
from __future__ import annotations
import pathlib,subprocess,time
ROOT=pathlib.Path(r"C:/Users/<USER>\finagent"); TMP=ROOT/"logs/tmp/_mc4"
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain39.log"
def log(m):
    with LOG.open("a",encoding="utf-8") as f: f.write(f"{time.strftime('%H:%M')} {m}\n")
def main():
    log("START")
    t0=time.time()
    while True:
        try:
            if "CHAIN38_DONE" in (TMP/"_chain38.log").read_text(encoding="utf-8",errors="replace"): break
        except Exception: pass
        if time.time()-t0>3600: log("WARN chain38 timeout"); break
        time.sleep(10)
    log("CHAIN38_SEEN")
    with (TMP/"_prog_eval_v9.log").open("w",encoding="utf-8",errors="replace") as f:
        subprocess.run([PYV,"-u","-X","utf8","scripts/_mc4_prog_eval_student.py",
            "--adapter","logs/tmp/_mc4/_adapter_v9","--faces","clean,rebind,date,corrupt",
            "--prompt-format","v9","--out","logs/tmp/_mc4/_prog_eval_v9.jsonl"],
            cwd=str(ROOT),stdout=f,stderr=subprocess.STDOUT)
    log("CHAIN39_DONE")
    return 0
if __name__=="__main__": raise SystemExit(main())
