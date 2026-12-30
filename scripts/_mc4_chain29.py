# -*- coding: utf-8 -*-
"""chain29：蒸馏 A/B（过滤 vs 不过滤，同 164 种子）→ 各自 fresh100 三臂 → SUMMARY。"""
from __future__ import annotations
import pathlib,subprocess,time
ROOT=pathlib.Path(r"C:/Users/<USER>\finagent"); TMP=ROOT/"logs/tmp/_mc4"
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain29.log"
def log(m):
    with LOG.open("a",encoding="utf-8") as f: f.write(m+"\n")
def run(name,args,out):
    log(f"{name} {time.strftime('%H:%M')}")
    with out.open("w",encoding="utf-8",errors="replace") as f:
        subprocess.run([PYV,"-u","-X","utf8"]+args,cwd=str(ROOT),stdout=f,stderr=subprocess.STDOUT)
def main():
    log(f"START {time.strftime('%H:%M')}")
    for tag,corpus in (("FILTERED","v9_ab_filtered"),("UNFILTERED","v9_ab_unfiltered")):
        run(f"{tag}_SFT", ["scripts/mc4_qlora_train.py","--corpus",f"logs/tmp/_mc4/{corpus}",
            "--out",f"logs/tmp/_mc4/_adapter_ab_{tag.lower()}","--raw-corpus","--target-raw",
            "--config","full","--seq","1024","--epochs","1"], TMP/f"_train_ab_{tag.lower()}.log")
        run(f"{tag}_EVAL", ["scripts/_mc4_prog_eval.py","--adapter",f"logs/tmp/_mc4/_adapter_ab_{tag.lower()}",
            "--items","logs/tmp/_mc4/_prog_eval100_rebind.jsonl","--out",f"logs/tmp/_mc4/_ab_{tag.lower()}_rebind.jsonl"],
            TMP/f"_ab_{tag.lower()}_rebind.log")
        run(f"{tag}_EVAL_CLEAN", ["scripts/_mc4_prog_eval.py","--adapter",f"logs/tmp/_mc4/_adapter_ab_{tag.lower()}",
            "--items","logs/tmp/_mc4/_prog_eval100.jsonl","--out",f"logs/tmp/_mc4/_ab_{tag.lower()}_clean.jsonl"],
            TMP/f"_ab_{tag.lower()}_clean.log")
    log(f"CHAIN29_DONE {time.strftime('%H:%M')}")
    return 0
if __name__=="__main__": raise SystemExit(main())
