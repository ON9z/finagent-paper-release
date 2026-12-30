# -*- coding: utf-8 -*-
"""chain20：等 v8 落盘 ⇒ 四面评测 ⇒ 遗忘表。"""
from __future__ import annotations
import pathlib,subprocess,time
ROOT=pathlib.Path(r"C:/Users/<USER>\finagent"); TMP=ROOT/"logs/tmp/_mc4"
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain20.log"
def log(m):
    with LOG.open("a",encoding="utf-8") as f: f.write(m+"\n")
def main():
    t0=time.time()
    while True:
        try:
            if "adapter 落盘" in (TMP/"_train_v8.log").read_text(encoding="utf-8",errors="replace"): break
        except Exception: pass
        if time.time()-t0>4*3600: log("WARN v8 timeout"); break
        time.sleep(20)
    log(f"V8_MULTIFACE {time.strftime('%H:%M')}")
    with (TMP/"_v8_multiface.log").open("w",encoding="utf-8",errors="replace") as f:
        subprocess.run([PYV,"-u","-X","utf8","scripts/_mc4_v8_eval.py","--adapter",
            "logs/tmp/_mc4/_adapter_quote_v8","--out","logs/tmp/_mc4/_v8_multiface.jsonl"],
            cwd=str(ROOT),stdout=f,stderr=subprocess.STDOUT)
    log(f"CHAIN20_DONE {time.strftime('%H:%M')}")
    return 0
if __name__=="__main__": raise SystemExit(main())
