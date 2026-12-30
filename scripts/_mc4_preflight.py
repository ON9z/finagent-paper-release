# -*- coding: utf-8 -*-
"""preflight 硬门（计划 v63/v64）：任何动作前先跑，实测当前状态，不凭记忆。
检查：GPU 使用/进程、队列 pending 数（要求 ≥2 或明确空）、queue daemon 存活、DeepSeek/batch 进程、
当天 i问财账本（各账号）、freeze 文件。
用法：python -X utf8 scripts/_mc4_preflight.py [--json]
返回：0=全过；1=有 FAIL（打印原因）
"""
from __future__ import annotations
import argparse,json,pathlib,subprocess,sys,time
HERE=pathlib.Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
ROOT=HERE.parent; TMP=ROOT/'logs/tmp/_mc4'
from _mc4_gpu_queue import load_queue,load_state,is_done

def _run(cmd,timeout=15):
    try:
        return subprocess.run(cmd,capture_output=True,text=True,timeout=timeout,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0x08000000),stdin=subprocess.DEVNULL).stdout
    except Exception: return ''

def gpu_info():
    o=_run(['nvidia-smi','--query-gpu=memory.used,utilization.gpu','--format=csv,noheader,nounits'])
    try:
        p=[x.strip() for x in o.strip().splitlines()[0].split(',')]
        return int(p[0]),int(p[1])
    except Exception: return -1,-1

def pending_count(qp=TMP/'_gpu_queue.jsonl',sp=TMP/'_gpu_queue_state.json'):
    try:
        q=load_queue(qp); st=load_state(sp)
        pend=[j for j in q if not is_done(j,st) and st.get('attempts',{}).get(j['name'],0)<=int(j.get('retries',1))]
        return len(pend),[j['name'] for j in pend[:5]]
    except Exception as e: return -1,[str(e)]

def proc_alive(marker):
    o=_run(['wmic','process','where',"name='python.exe'",'get','commandline'])
    return any(marker in ln for ln in o.splitlines())

def ledgers():
    out={}
    for p in sorted(TMP.glob(f'_iw_chat_quota_{time.strftime("%Y-%m-%d")}*.json')):
        try:
            d=json.loads(p.read_text(encoding='utf-8'))
            used=int(d.get('used',0)); du=int(d.get('deep_used',0))
            out[p.stem]={'used':used,'deep_used':du,'fast_rem':int(d.get('fast_limit',200))-(used-du),'deep_rem':int(d.get('deep_limit',20))-du}
        except Exception: pass
    return out

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--json',action='store_true'); a=ap.parse_args()
    mem,util=gpu_info(); pend,names=pending_count(); daemon=proc_alive('_mc4_gpu_queue.py')
    ds=proc_alive('_mc4_ds_collect.py'); batch=proc_alive('_mc4_select_teacher_rich.py')
    fr=(TMP/'_v2_freeze_v1.json').exists()
    led=ledgers()
    fails=[]; warns=[]
    if mem<0: fails.append('gpu_query_failed')
    if mem<=1500 and pend<=0: fails.append(f'GPU_IDLE_NO_PENDING(mem={mem})')
    if mem<=1500 and pend>0: warns.append(f'GPU_IDLE_BUT_PENDING({pend})——等队列拉起')
    if mem>1500 and pend==0: warns.append('GPU_BUSY_PENDING_EMPTY——作业完成前需补队列≥2')
    if not daemon: fails.append('QUEUE_DAEMON_DEAD')
    if pend>=0 and pend<2: warns.append(f'PENDING_LT2({pend})')
    if not fr: warns.append('FREEZE_MISSING')
    res={'ts':time.strftime('%Y-%m-%dT%H:%M:%S'),'gpu_mem_mb':mem,'gpu_util':util,'pending':pend,'pending_names':names,
         'daemon':daemon,'ds_collect_alive':ds,'batch2_alive':batch,'freeze':fr,'ledgers':led,'fails':fails,'warns':warns,
         'verdict':'FAIL' if fails else ('WARN' if warns else 'PASS')}
    if a.json: print(json.dumps(res,ensure_ascii=False))
    else:
        print(f"PREFLIGHT {res['verdict']} gpu={mem}MiB/{util}% pending={pend} daemon={daemon} ds={ds} batch={batch} freeze={fr}")
        for k,v in led.items(): print('  ledger',k,v)
        for f in fails: print('  FAIL',f)
        for w in warns: print('  WARN',w)
    return 1 if fails else 0
if __name__=='__main__': raise SystemExit(main())
