# -*- coding: utf-8 -*-
"""chain17：等 chain16 ⇒ 重跑 v5 OOD-dev（上次它与 trainer 抢卡被杀）⇒ 对 v4 闸门。"""
from __future__ import annotations
import pathlib,subprocess,time
ROOT=pathlib.Path(r"C:/Users/<USER>\finagent"); TMP=ROOT/"logs/tmp/_mc4"
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain17.log"
def log(m):
    with LOG.open("a",encoding="utf-8") as f: f.write(m+"\n")
def main():
    t0=time.time()
    while True:
        try:
            if "CHAIN16_DONE" in (TMP/"_chain16.log").read_text(encoding="utf-8",errors="replace"): break
        except Exception: pass
        if time.time()-t0>7200: log("WARN chain16 timeout"); break
        time.sleep(15)
    log(f"V5_OODDEV_RETRY {time.strftime('%H:%M')}")
    with (TMP/"_v5_ooddev.log").open("w",encoding="utf-8",errors="replace") as f:
        subprocess.run([PYV,"-u","-X","utf8","scripts/_mc4_quote_eval.py","--adapter",
            "logs/tmp/_mc4/_adapter_quote_v5pilot","--tasks","logs/tmp/_mc4/_ood_dev200_tasks.jsonl",
            "--arms","open","--schema","code","--out","logs/tmp/_mc4/_v5_ooddev.jsonl"],
            cwd=str(ROOT),stdout=f,stderr=subprocess.STDOUT)
    with (TMP/"_v5_gate.log").open("w",encoding="utf-8",errors="replace") as f:
        subprocess.run([PYV,"-u","-X","utf8","scripts/_mc4_v5_gate.py",
            "logs/tmp/_mc4/_v5_ooddev.jsonl","logs/tmp/_mc4/_v4_ooddev.jsonl"],cwd=str(ROOT),stdout=f,stderr=subprocess.STDOUT)
    log(f"CHAIN17_DONE {time.strftime('%H:%M')}")
    return 0
if __name__=="__main__": raise SystemExit(main())
