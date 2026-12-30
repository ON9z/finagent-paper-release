# -*- coding: utf-8 -*-
"""J1（计划 v52）：用真训练器 + --bf16-frozen + 梯度检查点 对 1 条真实 CoT 样本跑 1 步，测 seq 3072/4096 训练显存。
判据：PASS=进程 rc=0 且日志出现 opt_step 1/1；FAIL=OOM/异常。记录峰值显存（nvidia-smi 轮询）。
"""
from __future__ import annotations
import json,pathlib,subprocess,sys,time
ROOT=pathlib.Path(__file__).resolve().parent.parent; TMP=ROOT/'logs/tmp/_mc4'
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"
TRACE=TMP/'_trace_fin_20261212.jsonl'
def build(sid, d):
    rows={json.loads(l)['id']:json.loads(l) for l in TRACE.read_text(encoding='utf-8').splitlines() if l.strip()}
    r=rows[sid]
    d.mkdir(parents=True,exist_ok=True)
    rec={"id":"seqtest_"+sid,"prompt":r["question"],"target":(r.get("reasoning") or "")+"\n"+(r.get("content") or "")}
    (d/'raw.jsonl').write_text(json.dumps(rec,ensure_ascii=False)+"\n",encoding='utf-8')
def gpu_mb():
    try:
        o=subprocess.run(['nvidia-smi','--query-gpu=memory.used','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=10).stdout
        return int(o.strip().splitlines()[0])
    except Exception: return -1
def run(seq,sid,timeout=900):
    d=TMP/f'seqtest{seq}'; build(sid,d)
    out=TMP/f'_adapter_seqtest{seq}'; log=TMP/f'_seqtest_{seq}.log'
    cmd=[PYV,'-u','-X','utf8',str(ROOT/'scripts/mc4_qlora_train.py'),'--corpus',str(d),'--out',str(out),
         '--config','full','--seq',str(seq),'--epochs','1','--raw-corpus','--target-raw','--bf16-frozen']
    t0=time.time(); peak=0; rc=None
    with log.open('w',encoding='utf-8',errors='replace') as f:
        p=subprocess.Popen(cmd,cwd=str(ROOT),stdout=f,stderr=subprocess.STDOUT)
        while p.poll() is None:
            peak=max(peak,gpu_mb())
            if time.time()-t0>timeout:
                p.kill(); break
            time.sleep(2)
        rc=p.poll()
    txt=log.read_text(encoding='utf-8',errors='replace')
    oom=('CUDA out of memory' in txt) or ('OutOfMemoryError' in txt) or ('out of memory' in txt.lower())
    ok=(rc==0 and ('opt_step 1/1' in txt) and not oom)
    return {"seq":seq,"sample":sid,"rc":rc,"oom":oom,"peak_gpu_mb":peak,"secs":round(time.time()-t0,1),
            "pass":bool(ok),"log":str(log)}
def main():
    res=[]
    for seq,sid in ((4096,'eq_008'),(3072,'eq_7039')):
        r=run(seq,sid); res.append(r); print(json.dumps(r,ensure_ascii=False),flush=True)
        (TMP/'_seq_capacity.json').write_text(json.dumps({"results":res},ensure_ascii=False,indent=1),encoding='utf-8')
    print('SEQTESTS_DONE',flush=True)
if __name__=='__main__': main()
