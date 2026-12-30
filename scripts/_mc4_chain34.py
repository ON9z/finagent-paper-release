# -*- coding: utf-8 -*-
"""chain34：等 chain33 ⇒ base 的 D 面（raw）⇒ 套规则层看地板。"""
from __future__ import annotations
import pathlib,subprocess,time
ROOT=pathlib.Path(r"C:/Users/<USER>\finagent"); TMP=ROOT/"logs/tmp/_mc4"
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain34.log"
def log(m):
    with LOG.open("a",encoding="utf-8") as f: f.write(f"{time.strftime('%H:%M')} {m}\n")
def main():
    log("START")
    t0=time.time()
    while True:
        try:
            if "CHAIN33_DONE" in (TMP/"_chain33.log").read_text(encoding="utf-8",errors="replace"): break
        except Exception: pass
        if time.time()-t0>9000: log("WARN chain33 timeout"); break
        time.sleep(20)
    log("CHAIN33_SEEN")
    with (TMP/"_base_faceD.log").open("w",encoding="utf-8",errors="replace") as f:
        subprocess.run([PYV,"-u","-X","utf8","scripts/_mc4_quote_eval.py","--adapter","",
            "--tasks","logs/tmp/_mc4/_faceD_tasks.jsonl","--arms","open","--schema","code",
            "--out","logs/tmp/_mc4/_base_faceD.jsonl"],cwd=str(ROOT),stdout=f,stderr=subprocess.STDOUT)
    log("CHAIN34_DONE")
    return 0
if __name__=="__main__": raise SystemExit(main())
