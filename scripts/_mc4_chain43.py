# -*- coding: utf-8 -*-
"""chain43（计划 v48 §4.4）：等 chain42 完 ⇒ 若 A/B=A 胜 ⇒ A adapter 回归(hard150/product40/OOD-test200)
⇒ 选股面第三点 _adapter_p2_f1 ⇒ _chain43_SUMMARY.json。截止 05:30 不启长任务。"""
from __future__ import annotations
import json,pathlib,subprocess,time,sys,datetime
HERE=pathlib.Path(__file__).resolve().parent; ROOT=HERE.parent; TMP=ROOT/'logs/tmp/_mc4'
sys.path.insert(0,str(HERE))
import _mc4_run_guard as RG
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain43.log"
def log(m):
    with LOG.open("a",encoding="utf-8") as f: f.write(f"{time.strftime('%Y-%m-%d %H:%M')} {m}\n")
def run(name,args,out):
    log(f"RUN {name}")
    with out.open("w",encoding="utf-8",errors="replace") as f:
        r=subprocess.run([PYV,"-u","-X","utf8"]+args,cwd=str(ROOT),stdout=f,stderr=subprocess.STDOUT)
    log(f"END {name} rc={r.returncode}")
    return r.returncode
def parse_analyze():
    try:
        t=(TMP/'_ab_analyze.log').read_text(encoding='utf-8',errors='replace')
        i=t.index('{'); j=t.rindex('}')
        return json.loads(t[i:j+1])
    except Exception:
        return None
def main():
    log("START")
    t0=time.time()
    while True:
        try:
            if 'CHAIN42_DONE' in (TMP/'_chain42.log').read_text(encoding='utf-8',errors='replace'): break
        except Exception: pass
        if time.time()-t0>5*3600: log("ABORT chain42 timeout"); return 2
        time.sleep(30)
    log("CHAIN42_SEEN")
    out={"chain42":True}
    A=parse_analyze() or {}
    conj=A.get('conjunction') or {}
    ff=A.get('four_face_A_arm') or {}
    a_win=bool(conj and conj.get('p',1)<0.05 and conj.get('A_rate',0)>conj.get('B_rate',0)
               and ff and all(v.get('pass') for v in ff.values()))
    out.update({"a_win":a_win,"conjunction":conj,"four_face_A_arm":ff})
    log(f"VERDICT a_win={a_win} conj={conj}")
    now=datetime.datetime.now()
    cutoff=now.replace(hour=5,minute=30,second=0,microsecond=0)
    if a_win and now<cutoff:
        for nm,tasks in (("hard150","logs/tmp/_mc4/_hard150_tasks.jsonl"),
                         ("product40","logs/tmp/_mc4/_product40_tasks.jsonl"),
                         ("ood200","logs/tmp/_mc4/_ood_test200_tasks.jsonl")):
            RG.wait_gpu_free(limit_mb=1500,timeout=1800,poll=15,log=log)
            run(f"A_{nm}",["scripts/_mc4_quote_eval.py","--adapter","logs/tmp/_mc4/_adapter_prog_A",
                "--tasks",tasks,"--arms","open","--schema","code","--out",f"logs/tmp/_mc4/_progA_{nm}.jsonl"],
                TMP/f"_A_reg_{nm}.log")
    else:
        log("SKIP A regression (not a_win or past cutoff)")
    if datetime.datetime.now()<cutoff:
        RG.wait_gpu_free(limit_mb=1500,timeout=1800,poll=15,log=log)
        run("select_p2f1",["scripts/_mc4_select_eval.py","--adapter","logs/tmp/_mc4/_adapter_p2_f1",
            "--out","logs/tmp/_mc4/_select_p2f1.jsonl"],TMP/"_select_p2f1.log")
    else:
        log("SKIP select_p2f1 (past cutoff)")
    out["done_ts"]=datetime.datetime.now().isoformat(timespec='seconds')
    (TMP/'_chain43_SUMMARY.json').write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
    log("CHAIN43_DONE")
    return 0
if __name__=="__main__": raise SystemExit(main())
