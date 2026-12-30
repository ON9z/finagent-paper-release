# -*- coding: utf-8 -*-
"""持久 GPU 队列守护（计划 v52）：队列文件 `_gpu_queue.jsonl` + 守护进程。
- 每 30 s：若 GPU 空闲（<1500 MiB）且有 pending 作业 → 起下一个（Popen，日志落 log）。
- 幂等：done 检查（file:/log_has:）通过则跳过；失败重试 ≤ retries；超时终止；告警 `_gpu_queue_alerts.log`。
- 队列空 + GPU 空闲 ⇒ 写告警（不静默）+ 心跳 `_gpu_queue_heartbeat.json`。
- 自测 --selftest：空队列告警 / 幂等跳过 done / 重试上限 / GPU 忙等待。
"""
from __future__ import annotations
import argparse,json,os,pathlib,subprocess,sys,time
ROOT=pathlib.Path(__file__).resolve().parent.parent; TMP=ROOT/'logs/tmp/_mc4'
from _mc4_console import run as _run_hidden, popen as _popen_hidden
QUEUE=TMP/'_gpu_queue.jsonl'; STATE=TMP/'_gpu_queue_state.json'; HB=TMP/'_gpu_queue_heartbeat.json'
ALERTS=TMP/'_gpu_queue_alerts.log'; LOG=TMP/'_gpu_queue.log'
def now(): return time.strftime('%H:%M:%S')
def log(msg,path=LOG):
    with open(path,'a',encoding='utf-8') as f: f.write(f"{now()} {msg}\n")
def gpu_used():
    try:
        o=_run_hidden(['nvidia-smi','--query-gpu=memory.used','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=10).stdout
        return int(o.strip().splitlines()[0])
    except Exception: return -1
def load_queue(p=QUEUE):
    if not pathlib.Path(p).exists(): return []
    return [json.loads(l) for l in pathlib.Path(p).read_text(encoding='utf-8').splitlines() if l.strip()]
def load_state(p=STATE):
    try: return json.loads(pathlib.Path(p).read_text(encoding='utf-8'))
    except Exception: return {"done":{},"attempts":{}}
def save_state(st,p=STATE):
    tmp=pathlib.Path(str(p)+'.tmp'); tmp.write_text(json.dumps(st,ensure_ascii=False),encoding='utf-8'); os.replace(tmp,p)
def is_done(job,st):
    if job['name'] in st.get('done',{}): return True
    dc=job.get('done');
    if not dc: return False
    if dc.startswith('file:'):
        return pathlib.Path(dc[5:]).exists()
    if dc.startswith('log_has:'):
        _,path,key=dc.split(':',2)
        p=pathlib.Path(path)
        return p.exists() and key in p.read_text(encoding='utf-8',errors='replace')
    return False
def _effective_timeout(job, timeout=None):
    """训练/评测类作业的时间上限下限保护：避免沿用短 timeout 再被 8h 杀掉。"""
    to = timeout if timeout is not None else job.get('timeout_s', 7200)
    cmd = ' '.join(str(x) for x in (job.get('cmd') or []))
    if 'mc4_qlora_train.py' in cmd:
        return max(int(to), 86400)   # 训练至少 24h 上限（实际可更早完成；monitor 仍在）
    if 'mc4_v3_schema_eval.py' in cmd:
        return max(int(to), 14400)   # 生成/评测型至少 4h
    return int(to)

def run_job(job, timeout=None):
    lg=job.get('log') or str(TMP/f"_gq_{job['name']}.log")
    with open(lg,'w',encoding='utf-8',errors='replace') as f:
        p=_popen_hidden(job['cmd'],cwd=str(ROOT),stdout=f,stderr=subprocess.STDOUT)
        t0=time.time(); to=_effective_timeout(job, timeout)
        while p.poll() is None:
            if time.time()-t0>to:
                p.kill(); return None,'timeout'
            time.sleep(2)
        return p.returncode,None

def refill(qp, sp):
    """队列无 pending 时自动补货：① _gpu_backlog.jsonl 取第一条未做的；② 自动生成：尚未做过 LAP 强制探针的 adapter。"""
    q=load_queue(qp); st=load_state(sp)
    pending=[j for j in q if not is_done(j,st) and st['attempts'].get(j['name'],0)<=int(j.get('retries',1))]
    if pending: return None
    # ① backlog
    bp=TMP/'_gpu_backlog.jsonl'
    if bp.exists():
        bl=[json.loads(l) for l in bp.read_text(encoding='utf-8').splitlines() if l.strip()]
        for i,j in enumerate(bl):
            if is_done(j,st) or st['attempts'].get(j['name'],0)>int(j.get('retries',1)): continue
            rest=bl[:i]+bl[i+1:]
            bp.write_text("\n".join(json.dumps(x,ensure_ascii=False) for x in rest)+"\n",encoding='utf-8')
            with pathlib.Path(qp).open('a',encoding='utf-8') as f: f.write(json.dumps(j,ensure_ascii=False)+"\n")
            return j['name']
    # ② auto-generate: adapters without LAP force probe
    items=str(TMP/'_lap_items_100.jsonl')
    for d in sorted((TMP).glob('_adapter_*')):
        if not (d/'adapter_config.json').exists(): continue
        nm=d.name
        if 'seqtest' in nm: continue
        if (TMP/f'_lap_probe_force_{nm[9:]}.jsonl').exists(): continue
        short=nm[9:].replace('quote_','')
        if any(TMP.glob(f'_lap_probe_force_*{short}*.jsonl')): continue
        jid='lap_force_'+nm[9:]
        if st['attempts'].get(jid,0)>0 or st['done'].get(jid): continue
        j={"name":jid,"cmd":["C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe","-u","-X","utf8","scripts/_mc4_lap_probe.py",
            "--adapter","logs/tmp/_mc4/"+nm,"--items",items,"--force","--out",f"logs/tmp/_mc4/_lap_probe_force_{nm[9:]}.jsonl"],
           "log":f"logs/tmp/_mc4/_lap_probe_force_{nm[9:]}.log","done":f"log_has:logs/tmp/_mc4/_lap_probe_force_{nm[9:]}.log:LAP_DONE",
           "timeout_s":3600,"retries":1}
        with pathlib.Path(qp).open('a',encoding='utf-8') as f: f.write(json.dumps(j,ensure_ascii=False)+"\n")
        return jid
    return None

def step(qp,sp,hbp,alertp,logp,gpu_fn,run_fn,timeout=None):
    """单次循环（可测）。返回 'idle'|'ran'|'empty'|'busy'。"""
    q=load_queue(qp); st=load_state(sp)
    if gpu_fn()>1500: return 'busy'
    nxt=None
    for j in q:
        if is_done(j,st): continue
        if st['attempts'].get(j['name'],0)>int(j.get('retries',1)): continue
        nxt=j; break
    if nxt is None:
        # 队列空（全部 done 或 failed）
        pending=[j for j in q if not is_done(j,st) and st['attempts'].get(j['name'],0)<=int(j.get('retries',1))]
        if not q or not pending:
            log(f"QUEUE_EMPTY_GPU_IDLE（pending={len(pending)}）",alertp)
        if not q: log('QUEUE_EMPTY_GPU_IDLE',alertp)
        return 'empty'
    name=nxt['name']; st['attempts'][name]=int(st['attempts'].get(name,0))+1; save_state(st,sp)
    log(f"START {name} attempt={st['attempts'][name]}",logp)
    rc,err=run_fn(nxt,timeout)
    if is_done(nxt,st) or rc==0:
        st['done'][name]={'rc':rc,'ts':time.time()}; save_state(st,sp); log(f"DONE {name} rc={rc} err={err}",logp)
    else:
        log(f"FAIL {name} rc={rc} err={err} attempts={st['attempts'][name]}",logp)
        if st['attempts'][name]>int(nxt.get('retries',1)): log(f"FAILED_FINAL {name}",alertp)
    return 'ran'
def selftest():
    import tempfile
    d=pathlib.Path(tempfile.mkdtemp(prefix='gq_')); res={}
    qp=d/'q.jsonl'; sp=d/'s.json'; hp=d/'h.json'; ap=d/'a.log'; lp=d/'l.log'
    # 1) 空队列告警
    qp.write_text('',encoding='utf-8')
    r=step(qp,sp,hp,ap,lp,gpu_fn=lambda:0,run_fn=lambda j,t:(0,None))
    # 2) 幂等：done file 存在 → 跳过
    okf=d/'ok.flag'; okf.write_text('x')
    qp.write_text(json.dumps({"name":"already","cmd":["x"],"done":"file:"+str(okf)})+"\n",encoding='utf-8')
    try: sp.unlink()
    except Exception: pass
    r2=step(qp,sp,hp,ap,lp,gpu_fn=lambda:0,run_fn=lambda j,t:(0,None))
    # 3) 重试上限：永远失败
    qp.write_text(json.dumps({"name":"bad","cmd":["x"],"retries":1})+"\n",encoding='utf-8')
    try: sp.unlink()
    except Exception: pass
    ran=0
    def fail_run(j,t):
        nonlocal ran; ran+=1; return (1,None)
    for _ in range(4):
        step(qp,sp,hp,ap,lp,gpu_fn=lambda:0,run_fn=fail_run)
    # 4) GPU 忙等待
    qp.write_text(json.dumps({"name":"gpu_job","cmd":["x"]})+"\n",encoding='utf-8')
    try: sp.unlink()
    except Exception: pass
    r4=step(qp,sp,hp,ap,lp,gpu_fn=lambda:4000,run_fn=lambda j,t:(0,None))
    res={'1_empty_alert': 'QUEUE_EMPTY' in ap.read_text(encoding='utf-8'),
         '2_idempotent_skip': (not load_state(sp).get('done')) or (load_state(sp)['done'].get('already') is None and 'done' in load_state(sp)) ,
         '3_retry_cap': ran==2 and 'FAILED_FINAL bad' in ap.read_text(encoding='utf-8'),
         '4_gpu_busy_wait': r4=='busy'}
    # 修正 2：幂等跳过 = attempts 没有 already
    try:
        st=json.loads(sp.read_text(encoding='utf-8'))
    except Exception: st={}
    # 重新做一次纯幂等检查
    qp.write_text(json.dumps({"name":"already","cmd":["x"],"done":"file:"+str(okf)})+"\n",encoding='utf-8')
    step(qp,sp,hp,ap,lp,gpu_fn=lambda:0,run_fn=fail_run)
    res['2_idempotent_skip'] = 'already' not in load_state(sp).get('attempts',{})
    ok=all(res.values()); print('GPU_QUEUE_SELFTEST','PASS' if ok else 'FAIL',res)
    return 0 if ok else 1
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--selftest',action='store_true'); ap.add_argument('--interval',type=int,default=30)
    a=ap.parse_args()
    if a.selftest: return selftest()
    log('GPU_QUEUE_DAEMON START')
    while True:
        try:
            hb={'ts':time.time(),'gpu_mb':gpu_used()}
            HB.write_text(json.dumps(hb),encoding='utf-8')
            rid=refill(QUEUE,STATE)
            if rid: log(f'REFILL {rid}')
            elif gpu_used()<1500 and not load_queue(QUEUE): log('QUEUE_AND_BACKLOG_EMPTY',ALERTS)
            step(QUEUE,STATE,HB,ALERTS,LOG,gpu_used,run_job)
        except Exception as e:
            log(f'ERR {type(e).__name__}: {e}')
        time.sleep(a.interval)
if __name__=='__main__': raise SystemExit(main())
