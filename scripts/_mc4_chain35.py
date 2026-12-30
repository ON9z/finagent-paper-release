# -*- coding: utf-8 -*-
"""chain35：等 chain34 ⇒ base 的 date 面（100 题）——量「写死日期」这条捷径的地板。"""
from __future__ import annotations
import pathlib,subprocess,time
ROOT=pathlib.Path(r"C:/Users/<USER>\finagent"); TMP=ROOT/"logs/tmp/_mc4"
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain35.log"
def log(m):
    with LOG.open("a",encoding="utf-8") as f: f.write(f"{time.strftime('%H:%M')} {m}\n")
def main():
    log("START")
    t0=time.time()
    while True:
        try:
            if "CHAIN34_DONE" in (TMP/"_chain34.log").read_text(encoding="utf-8",errors="replace"): break
        except Exception: pass
        if time.time()-t0>9000: log("WARN chain34 timeout"); break
        time.sleep(15)
    log("CHAIN34_SEEN")
    with (TMP/"_prog_eval_base_date.log").open("w",encoding="utf-8",errors="replace") as f:
        subprocess.run([PYV,"-u","-X","utf8","scripts/_mc4_prog_eval_student.py","--adapter","",
            "--faces","date","--out","logs/tmp/_mc4/_prog_eval_base_date.jsonl"],
            cwd=str(ROOT),stdout=f,stderr=subprocess.STDOUT)
    log("CHAIN35_DONE")
    return 0
if __name__=="__main__": raise SystemExit(main())
