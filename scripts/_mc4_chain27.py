# -*- coding: utf-8 -*-
"""chain27（复测 RT8–RT11）：解剖三探针（GPU）→ 治理重算 → LLM 选股评分。"""
from __future__ import annotations
import pathlib,subprocess,time
ROOT=pathlib.Path(r"C:/Users/<USER>\finagent"); TMP=ROOT/"logs/tmp/_mc4"
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain27.log"
def log(m):
    with LOG.open("a",encoding="utf-8") as f: f.write(m+"\n")
def run(name,args,out):
    log(f"{name} {time.strftime('%H:%M')}")
    with out.open("w",encoding="utf-8",errors="replace") as f:
        subprocess.run([PYV,"-u","-X","utf8"]+args,cwd=str(ROOT),stdout=f,stderr=subprocess.STDOUT)
def main():
    log(f"START {time.strftime('%H:%M')}")
    run("RT9_ANATOMY_R", ["scripts/_mc4_anatomy_r.py","--tag","retest","--adapter",
        "logs/tmp/_mc4/_adapter_r_trace_full","--per-type","3","--out","logs/tmp/_mc4/_retest_anatomy_r.json"],
        TMP/"_retest_anatomy_r.log")
    run("RT9_EARLY_EXIT", ["scripts/_mc4_early_exit.py","--tag","retest","--adapter",
        "logs/tmp/_mc4/_adapter_r_trace_full","--per-type","3","--layers","26,27,28",
        "--out","logs/tmp/_mc4/_retest_early_exit.json"], TMP/"_retest_early_exit.log")
    run("RT10_PATCH", ["scripts/_mc4_anatomy_patch.py","--per-type","1","--out",
        "logs/tmp/_mc4/_retest_patch.json"], TMP/"_retest_patch.log")
    run("RT8_GOV", ["scripts/_mc4_gov_score.py"], TMP/"_retest_gov.log")
    run("RT11_AGENT", ["scripts/_mc4_agent_eval.py"], TMP/"_retest_agent.log")
    log(f"CHAIN27_DONE {time.strftime('%H:%M')}")
    return 0
if __name__=="__main__": raise SystemExit(main())
