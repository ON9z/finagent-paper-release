# -*- coding: utf-8 -*-
"""chain19：等 v7 落盘 + v2 代理 ⇒ v7 评测复合 v2 ⇒ 配对闸门。"""
from __future__ import annotations
import pathlib,subprocess,time
ROOT=pathlib.Path(r"C:/Users/<USER>\finagent"); TMP=ROOT/"logs/tmp/_mc4"
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain19.log"
def log(m):
    with LOG.open("a",encoding="utf-8") as f: f.write(m+"\n")
def wait(marker, path, timeout):
    t0=time.time()
    while True:
        try:
            if marker in path.read_text(encoding="utf-8",errors="replace"): return True
        except Exception: pass
        if time.time()-t0>timeout: return False
        time.sleep(15)
def main():
    ok1=wait("adapter 落盘", TMP/"_train_v7.log", 3600)
    ok2=wait("SUMMARY", TMP/"_composite100_v2_proxy.log", 3600)
    log(f"V7_EVAL {time.strftime('%H:%M')} train_ok={ok1} proxy_ok={ok2}")
    with (TMP/"_v7_composite.log").open("w",encoding="utf-8",errors="replace") as f:
        subprocess.run([PYV,"-u","-X","utf8","scripts/_mc4_quote_eval.py","--adapter",
            "logs/tmp/_mc4/_adapter_quote_v7","--tasks","logs/tmp/_mc4/_composite100_v2_tasks.jsonl",
            "--arms","open","--schema","code","--out","logs/tmp/_mc4/_v7_composite.jsonl"],
            cwd=str(ROOT),stdout=f,stderr=subprocess.STDOUT)
    with (TMP/"_composite_confirm.log").open("w",encoding="utf-8",errors="replace") as f:
        subprocess.run([PYV,"-u","-X","utf8","scripts/_mc4_composite_confirm.py"],cwd=str(ROOT),stdout=f,stderr=subprocess.STDOUT)
    log(f"CHAIN19_DONE {time.strftime('%H:%M')}")
    return 0
if __name__=="__main__": raise SystemExit(main())
