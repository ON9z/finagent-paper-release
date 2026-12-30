# -*- coding: utf-8 -*-
"""chain32（program 蒸馏 A/B 全链，预注册规则机械执行）：
等 pilot 30 种子生成 → 五关 → ≥24/30? → 扩 180 种子（复用 pilot 结果）→ 五关 → 前错清单
→ A/B 语料（同源配对）→ 训 A → 评测 A(clean,rebind) → 训 B → 评测 B → 四面回归(A) → SUMMARY。
任一闸不过：写 SUMMARY 并停（不训练）。
"""
from __future__ import annotations
import json,pathlib,subprocess,time
ROOT=pathlib.Path(r"C:/Users/<USER>\finagent"); TMP=ROOT/"logs/tmp/_mc4"
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"; LOG=TMP/"_chain32.log"
def log(m):
    with LOG.open("a",encoding="utf-8") as f: f.write(f"{time.strftime('%H:%M')} {m}\n")
def run(name,args,out=None):
    log(f"RUN {name}")
    with (out or (TMP/f"_{name}.log")).open("w",encoding="utf-8",errors="replace") as f:
        r=subprocess.run([PYV,"-u","-X","utf8"]+args,cwd=str(ROOT),stdout=f,stderr=subprocess.STDOUT)
    log(f"END {name} rc={r.returncode}")
    return r.returncode
def gate_summary(path):
    rows=[json.loads(l) for l in pathlib.Path(path).read_text(encoding='utf-8').splitlines() if l.strip()]
    p=sum(1 for r in rows if r.get('pass'))
    return p,len(rows)
def main():
    log("START")
    # 1) 等 pilot 生成
    t0=time.time()
    while True:
        try:
            p=TMP/'_prog30_gen.jsonl'
            n=sum(1 for l in p.read_text(encoding='utf-8').splitlines() if l.strip())
            if 'GEN_DONE' in (TMP/'_prog30_gen.log').read_text(encoding='utf-8',errors='replace') and n>=30: break
        except Exception: pass
        if time.time()-t0>4*3600: log("ABORT pilot gen timeout"); return 2
        time.sleep(30)
    log("PILOT_GEN_DONE")
    # 2) pilot 五关
    run("pilot_gate",["scripts/_mc4_prog_pilot.py","--gate"])
    p,n=gate_summary(TMP/'_prog30_gate.jsonl')
    log(f"PILOT_GATE {p}/{n}")
    if p<24:
        (TMP/'_chain32_SUMMARY.json').write_text(json.dumps({"stage":"pilot","pass":p,"n":n,"decision":"STOP_NO_EXPAND"},
            ensure_ascii=False),encoding='utf-8'); return 0
    # 3) 扩 180 种子（所有有 rows 的种子；pilot 30 条直接复用）
    seeds_all=[json.loads(l) for l in (TMP/'_distill_seeds200.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
    seeds_all=[s for s in seeds_all if s.get('sources')]
    (TMP/'_prog180_seeds.jsonl').write_text("\n".join(json.dumps(s,ensure_ascii=False) for s in seeds_all)+"\n",encoding='utf-8')
    with (TMP/'_prog180_gen.jsonl').open('w',encoding='utf-8') as fo:
        for l in (TMP/'_prog30_gen.jsonl').read_text(encoding='utf-8').splitlines():
            if l.strip(): fo.write(l+"\n")
    run("expand_gen",["scripts/_mc4_prog_pilot.py","--gen","--seeds-file","logs/tmp/_mc4/_prog180_seeds.jsonl",
        "--out","logs/tmp/_mc4/_prog180_gen.jsonl"])
    run("expand_gate",["scripts/_mc4_prog_pilot.py","--gate","--seeds-file","logs/tmp/_mc4/_prog180_seeds.jsonl",
        "--out","logs/tmp/_mc4/_prog180_gen.jsonl"])
    p,n=gate_summary(TMP/'_prog180_gate.jsonl')
    log(f"EXPAND_GATE {p}/{n}")
    if p<0.8*n:
        (TMP/'_chain32_SUMMARY.json').write_text(json.dumps({"stage":"expand","pass":p,"n":n,"decision":"STOP_GATE_LT80"},
            ensure_ascii=False),encoding='utf-8'); return 0
    # 4) A/B 语料（同源配对）
    run("corpus",["scripts/_mc4_prog_corpus.py","--gate","logs/tmp/_mc4/_prog180_gate.jsonl",
        "--seeds","logs/tmp/_mc4/_prog180_seeds.jsonl"])
    # 5) 前错清单
    rc=run("checklist",["scripts/_mc4_prog_checklist.py","--seeds","logs/tmp/_mc4/_prog180_seeds.jsonl",
        "--gate","logs/tmp/_mc4/_prog180_gate.jsonl"])
    if rc!=0:
        log("ABORT checklist FAIL")
        (TMP/'_chain32_SUMMARY.json').write_text(json.dumps({"stage":"checklist","decision":"STOP_CHECKLIST_FAIL"},
            ensure_ascii=False),encoding='utf-8'); return 0
    # 6) 训 A → 评测 A
    run("train_A",["scripts/mc4_qlora_train.py","--corpus","logs/tmp/_mc4/mc4_prog_ab_A",
        "--out","logs/tmp/_mc4/_adapter_prog_A","--config","full","--seq","1024","--epochs","1","--raw-corpus","--target-raw"])
    run("eval_A",["scripts/_mc4_prog_eval_student.py","--adapter","logs/tmp/_mc4/_adapter_prog_A",
        "--faces","clean,rebind,date,corrupt","--out","logs/tmp/_mc4/_prog_eval_A.jsonl"])
    # 7) 训 B → 评测 B
    run("train_B",["scripts/mc4_qlora_train.py","--corpus","logs/tmp/_mc4/mc4_prog_ab_B",
        "--out","logs/tmp/_mc4/_adapter_prog_B","--config","full","--seq","1024","--epochs","1","--raw-corpus","--target-raw"])
    run("eval_B",["scripts/_mc4_prog_eval_student.py","--adapter","logs/tmp/_mc4/_adapter_prog_B",
        "--faces","clean,rebind,date,corrupt","--out","logs/tmp/_mc4/_prog_eval_B.jsonl"])
    # 8) 四面回归（A 臂）
    run("face_A",["scripts/_mc4_v8_eval.py","--adapter","logs/tmp/_mc4/_adapter_prog_A",
        "--out","logs/tmp/_mc4/_progA_multiface.jsonl"])
    log("CHAIN32_DONE")
    (TMP/'_chain32_SUMMARY.json').write_text(json.dumps({"stage":"done","decision":"SEE_EVAL_LOGS"},ensure_ascii=False),encoding='utf-8')
    return 0
if __name__=="__main__": raise SystemExit(main())
