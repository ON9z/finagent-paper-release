# -*- coding: utf-8 -*-
"""chain9：等 chain8（dev 电池）⇒ 确认集学生评测（150，open 单臂）⇒ 确认分析（McNemar/闸门）。"""
from __future__ import annotations
import pathlib, subprocess, time
ROOT=pathlib.Path(r"C:/Users/<USER>\finagent"); TMP=ROOT/"logs/tmp/_mc4"
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain9.log"
def log(m):
    with LOG.open("a",encoding="utf-8") as f: f.write(m+"\n")
def run(name,args,out):
    log(f"{name} {time.strftime('%H:%M')}")
    with out.open("w",encoding="utf-8",errors="replace") as f:
        subprocess.run([PYV,"-u","-X","utf8"]+args,cwd=str(ROOT),stdout=f,stderr=subprocess.STDOUT)
def main():
    t0=time.time()
    while True:
        try:
            if "CHAIN8_DONE" in (TMP/"_chain8.log").read_text(encoding="utf-8",errors="replace"): break
        except Exception: pass
        if time.time()-t0>5400:
            log("WARN chain8 未见 DONE，90 分钟后继续"); break
        time.sleep(20)
    run("CONFIRM_STUDENT", ["scripts/_mc4_quote_eval.py","--adapter","logs/tmp/_mc4/_adapter_quote_v3",
        "--tasks","logs/tmp/_mc4/_battery_confirm_tasks.jsonl","--arms","open",
        "--out","logs/tmp/_mc4/_battery_confirm_student.jsonl"], TMP/"_battery_confirm_student.log")
    # 分析用系统 python 也行；这里用 venv 保证 _mc4_quote_common 可导入
    run("CONFIRM_ANALYSIS", ["scripts/_mc4_battery_confirm.py",
        "--proxy","logs/tmp/_mc4/_battery_proxy.jsonl",
        "--student","logs/tmp/_mc4/_battery_confirm_student.jsonl"], TMP/"_battery_confirm_analysis.log")
    log(f"CHAIN9_DONE {time.strftime('%H:%M')}")
    return 0
if __name__=="__main__":
    raise SystemExit(main())
