# -*- coding: utf-8 -*-
"""夜班 v2（计划 v48）：单写者任务执行 = 原子锁 + 围栏(epoch) + 任务 claim + 心跳线程 + 无进展超时 + guard 重启预算。
事故背景：2026-12-15 01:17 发现 6 个 nightwatch 实例 + guard 每 4 分钟复拉（心跳在等显存时不更新；done() 在等显存前查）。
用法：--driver chain40（跟随主驱动；驱动死后按阶段清单续跑） / --guard（单实例 + 重启预算） / --selftest（8 项竞态自测）
"""
from __future__ import annotations
import argparse,json,os,pathlib,subprocess,sys,threading,time,datetime,socket
HERE=pathlib.Path(__file__).resolve().parent; ROOT=HERE.parent; TMP=ROOT/'logs/tmp/_mc4'
sys.path.insert(0,str(HERE))
from _mc4_console import run as _run_hidden, popen as _popen_hidden
import _mc4_run_guard as RG
PYV=r"C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe"
LOCK=TMP/'_nightwatch.lock'; HB=TMP/'_nightwatch_heartbeat.json'; LOG=TMP/'_nightwatch.log'
ALERTS=TMP/'_nightwatch_alerts.log'; GUARD_LOCK=TMP/'_guard.lock'; STATE=TMP/'_task_state.json'
LEASE_TTL=180.0
HB_INTERVAL=10.0
NOPROGRESS_S=2400.0
BREAKER_MAX=2; BREAKER_WIN=600.0

def now(): return datetime.datetime.now().strftime('%H:%M:%S')
def log(path, msg):
    try:
        with open(path,'a',encoding='utf-8') as f: f.write(f"{now()} {msg}\n")
    except Exception: pass
def _atomic_write(p: pathlib.Path, obj):
    tmp=p.with_suffix(p.suffix+f".tmp{os.getpid()}_{threading.get_ident()}_{time.time_ns()%1000000}")
    for i in range(20):
        try:
            tmp.write_text(json.dumps(obj,ensure_ascii=False),encoding='utf-8')
            os.replace(tmp,p); return
        except PermissionError:
            time.sleep(0.05*(i+1))
        except Exception:
            break
    try: tmp.unlink()
    except Exception: pass
def _read_json(p: pathlib.Path):
    try: return json.loads(p.read_text(encoding='utf-8'))
    except Exception: return None
def _pid_info(pid):
    try:
        out=_run_hidden(['wmic','process','where',f'ProcessId={int(pid)}','get','CreationDate'],
                           capture_output=True,text=True,errors='replace',timeout=15).stdout
        for ln in out.splitlines():
            ln=ln.strip()
            if ln and ln[0].isdigit(): return ln,None
    except Exception: pass
    return None,None

def _owner_alive(lock):
    if not lock: return False
    try: fresh=(time.time()-float(lock.get('ts',0)))<LEASE_TTL
    except Exception: fresh=False
    if not fresh: return False
    st,_=_pid_info(lock.get('pid',-1))
    # wmic 查不到（瞬时失败或进程已死）⇒ 以租约新鲜度为准（lease 语义）；查到则不匹配即视为 PID 复用（已死）
    if st is None: return True
    return st==lock.get('starttime') or lock.get('starttime') is None

def _try_create_with_content(lockp: pathlib.Path, obj) -> bool:
    """原子创建带内容的锁：临时文件 + os.link（目标已存在则 FileExistsError，且不会有空文件窗口）。"""
    tmp=lockp.with_suffix(f".new{os.getpid()}_{threading.get_ident()}_{time.time_ns()%1000000}")
    tmp.write_text(json.dumps(obj),encoding='utf-8')
    try:
        os.link(str(tmp),str(lockp)); return True
    except FileExistsError:
        return False
    except OSError:
        # 文件系统不支持硬链接：退回 O_EXCL + 写（读方有空文件重试）
        try:
            fd=os.open(str(lockp), os.O_CREAT|os.O_EXCL|os.O_WRONLY)
            os.write(fd,json.dumps(obj).encode()); os.close(fd); return True
        except FileExistsError:
            return False
    finally:
        try: os.remove(tmp)
        except Exception: pass

def _read_lock(lockp: pathlib.Path):
    for _ in range(10):
        cur=_read_json(lockp)
        if cur: return cur
        time.sleep(0.05)
    return None

def acquire_lock(lockp: pathlib.Path, token: str, lease_ttl: float=LEASE_TTL):
    for _ in range(5):
        st,_=_pid_info(os.getpid())
        obj={'token':token,'epoch':1,'pid':os.getpid(),'starttime':st,'host':socket.gethostname(),'ts':time.time()}
        if _try_create_with_content(lockp,obj): return True,1,obj
        if True:
            cur=_read_lock(lockp) or {}
            if lease_ttl and _owner_alive(cur): return False,cur.get('epoch'),cur
            mut=lockp.with_suffix('.takeover')
            try:
                mfd=os.open(str(mut), os.O_CREAT|os.O_EXCL|os.O_WRONLY); os.close(mfd)
            except FileExistsError:
                time.sleep(0.3); continue
            try:
                cur2=_read_lock(lockp) or cur
                if _owner_alive(cur2): return False,cur2.get('epoch'),cur2
                st,_=_pid_info(os.getpid())
                obj={'token':token,'epoch':int(cur2.get('epoch',0) or 0)+1,'pid':os.getpid(),
                     'starttime':st,'host':socket.gethostname(),'ts':time.time()}
                _atomic_write(lockp,obj); return True,obj['epoch'],obj
            finally:
                try: os.remove(mut)
                except Exception: pass
    return False,None,None

def renew_lock(lockp: pathlib.Path, token: str, epoch: int):
    cur=_read_json(lockp)
    if not cur or cur.get('token')!=token or cur.get('epoch')!=epoch: return False
    cur['ts']=time.time(); _atomic_write(lockp,cur); return True

def fence_ok(lockp: pathlib.Path, token: str, epoch: int) -> bool:
    cur=_read_json(lockp)
    return bool(cur and cur.get('token')==token and cur.get('epoch')==epoch)

def release_lock(lockp: pathlib.Path, token: str):
    cur=_read_json(lockp)
    if cur and cur.get('token')==token:
        try: os.remove(lockp)
        except Exception: pass

def _claim_path(statep, stage): return statep.with_name(f"_claim_{stage}.json")
def claim_state(statep: pathlib.Path, stage: str, token: str, epoch: int) -> bool:
    cp=_claim_path(statep,stage)
    for _ in range(3):
        try:
            fd=os.open(str(cp), os.O_CREAT|os.O_EXCL|os.O_WRONLY)
            os.write(fd,json.dumps({'token':token,'epoch':epoch,'ts':time.time(),'pid':os.getpid()}).encode()); os.close(fd)
            return True
        except FileExistsError:
            cur=_read_json(cp) or {}
            if cur.get('token')==token: return True
            if time.time()-float(cur.get('ts',0) or 0) < LEASE_TTL: return False
            mut=cp.with_suffix('.takeover')
            try: mfd=os.open(str(mut),os.O_CREAT|os.O_EXCL|os.O_WRONLY); os.close(mfd)
            except FileExistsError: time.sleep(0.2); continue
            try:
                cur2=_read_json(cp) or cur
                if time.time()-float(cur2.get('ts',0) or 0) < LEASE_TTL: return False
                _atomic_write(cp,{'token':token,'epoch':epoch,'ts':time.time(),'pid':os.getpid()}); return True
            finally:
                try: os.remove(mut)
                except Exception: pass
    return False

def mark_state(statep: pathlib.Path, stage: str, status: str, token: str):
    cp=_claim_path(statep,stage); cur=_read_json(cp) or {}
    if cur.get('token')!=token: return False
    cur.update(status=status, ts=time.time()); _atomic_write(cp,cur)
    st=_read_json(statep) or {}; st[stage]={'status':status,'token':token,'ts':time.time()}; _atomic_write(statep,st)
    return True

def _done_trainA(): return (TMP/'_adapter_prog_A'/'TRAIN_MANIFEST.json').exists()
def _done_trainB(): return (TMP/'_adapter_prog_B'/'TRAIN_MANIFEST.json').exists()
def _log_has(name, key):
    p=TMP/name
    return p.exists() and (key in p.read_text(encoding='utf-8',errors='replace'))
def stages_ab():
    S=[]
    S.append(dict(name='train_A',gpu=True,marker='mc4_prog_ab_A',deps=[],noprogress=3000,
        cmd=['scripts/mc4_qlora_train.py','--corpus','logs/tmp/_mc4/mc4_prog_ab_A','--out','logs/tmp/_mc4/_adapter_prog_A',
             '--config','full','--seq','1024','--epochs','1','--raw-corpus','--target-raw'],
        log='logs/tmp/_mc4/_train_A.log',done=_done_trainA))
    S.append(dict(name='eval_A',gpu=True,marker='_prog_eval_A.jsonl',deps=['train_A'],noprogress=1200,
        cmd=['scripts/_mc4_prog_eval_student.py','--adapter','logs/tmp/_mc4/_adapter_prog_A',
             '--faces','clean,rebind,date,corrupt','--out','logs/tmp/_mc4/_prog_eval_A.jsonl'],
        log='logs/tmp/_mc4/_eval_A.log',done=lambda: _log_has('_eval_A.log','SUMMARY')))
    S.append(dict(name='train_B',gpu=True,marker='mc4_prog_ab_B',deps=[],noprogress=3000,
        cmd=['scripts/mc4_qlora_train.py','--corpus','logs/tmp/_mc4/mc4_prog_ab_B','--out','logs/tmp/_mc4/_adapter_prog_B',
             '--config','full','--seq','1024','--epochs','1','--raw-corpus','--target-raw'],
        log='logs/tmp/_mc4/_train_B.log',done=_done_trainB))
    S.append(dict(name='eval_B',gpu=True,marker='_prog_eval_B.jsonl',deps=['train_B'],noprogress=1200,
        cmd=['scripts/_mc4_prog_eval_student.py','--adapter','logs/tmp/_mc4/_adapter_prog_B',
             '--faces','clean,rebind,date,corrupt','--out','logs/tmp/_mc4/_prog_eval_B.jsonl'],
        log='logs/tmp/_mc4/_eval_B.log',done=lambda: _log_has('_eval_B.log','SUMMARY')))
    S.append(dict(name='face_A',gpu=True,marker='_progA_multiface.jsonl',deps=['train_A'],noprogress=1200,
        cmd=['scripts/_mc4_v8_eval.py','--adapter','logs/tmp/_mc4/_adapter_prog_A','--out','logs/tmp/_mc4/_progA_multiface.jsonl'],
        log='logs/tmp/_mc4/_face_A.log',done=lambda: _log_has('_face_A.log','TOTAL')))
    S.append(dict(name='analyze',gpu=False,marker='_mc4_ab_analyze.py',deps=['eval_A','eval_B'],noprogress=600,
        cmd=['scripts/_mc4_ab_analyze.py'],log='logs/tmp/_mc4/_ab_analyze.log',
        done=lambda: _log_has('_ab_analyze.log','conjunction')))
    return S
def stages_by(S): return {s['name']:s for s in S}

class Heart:
    def __init__(self, lockp, token, epoch, hbp, lock_ttl=LEASE_TTL):
        self.lockp=lockp; self.token=token; self.epoch=epoch; self.hbp=hbp; self.stop=False
        self.lost=False; self.stage='-'; self.t=threading.Thread(target=self._run,daemon=True)
    def start(self): self.t.start()
    def _run(self):
        while not self.stop:
            ok=renew_lock(self.lockp,self.token,self.epoch)
            if not ok:
                cur=_read_json(self.lockp)
                if cur and cur.get('token')!=self.token: self.lost=True
            try:
                _atomic_write(self.hbp,{'ts':time.time(),'stage':self.stage,'token':self.token,'epoch':self.epoch,'fence_lost':self.lost})
            except Exception: pass
            time.sleep(HB_INTERVAL)

def _proc_alive(marker):
    try: return RG.cmdline_has(marker)
    except Exception: return False

def wait_progress(pfile: pathlib.Path, timeout_s: float, stop_evt, logf):
    last=None; last_change=time.time()
    while not stop_evt.is_set():
        try: sz=pfile.stat().st_size if pfile.exists() else -1
        except Exception: sz=-1
        if sz!=last: last=sz; last_change=time.time()
        if time.time()-last_change>timeout_s:
            log(logf,f"NO_PROGRESS {pfile.name} size={sz} for {int(time.time()-last_change)}s"); return False
        time.sleep(5 if timeout_s<30 else 10)
    return True

def run_supervisor(stages, driver_alive, lockp, statep, hbp, logf, token, epoch,
                   gpu_limit_mb=1500, max_loops=None, sleep_s=15):
    st=stages_by(stages); res={s['name']:{'status':'pending'} for s in stages}
    heart=Heart(lockp,token,epoch,hbp); heart.start()
    try:
        lo=0
        while True:
            lo+=1
            if max_loops and lo>max_loops: break
            if not fence_ok(lockp,token,epoch) or heart.lost:
                log(logf,"FENCE_LOST exit"); break
            if driver_alive():
                time.sleep(sleep_s); continue
            busy=None
            for s in stages:
                if _proc_alive(s['marker']): busy=s; break
            if busy is not None:
                heart.stage=busy['name']
                log(logf,f"ORPHAN_WATCH {busy['name']}")
                RG.wait_for_no_process(busy['marker'],timeout=6*3600,poll=15,log=lambda m: log(logf,m))
                if not fence_ok(lockp,token,epoch): break
                if busy['done']():
                    res[busy['name']]['status']='done'; log(logf,f"DONE(orphan) {busy['name']}")
                else:
                    res[busy['name']]['status']='failed'; log(logf,f"ORPHAN_EXIT_NOT_DONE {busy['name']}")
                    log(ALERTS,f"ORPHAN_EXIT_NOT_DONE {busy['name']}")
                heart.stage='-'; continue
            ready=None
            for s in stages:
                n=s['name']
                if res[n]['status'] in ('done','failed','blocked'): continue
                if any(res[d]['status'] in ('failed','blocked') for d in s['deps']): res[n]['status']='blocked'; continue
                if any(res[d]['status']!='done' for d in s['deps']): continue
                if s['done'](): res[n]['status']='done'; log(logf,f"DONE(pre) {n}"); continue
                ready=s; break
            if ready is None:
                if all(v['status'] in ('done','failed','blocked') for v in res.values()): break
                time.sleep(sleep_s); continue
            n=ready['name']
            if ready.get('gpu',False):
                t0=time.time()
                while True:
                    if not fence_ok(lockp,token,epoch): break
                    u=RG.gpu_used_mb()
                    if u<0 or u<=gpu_limit_mb: break
                    if time.time()-t0>3600: log(ALERTS,f"GPU_WAIT_TIMEOUT {n} used={u}"); break
                    log(logf,f"WAIT_GPU {n} used={u}MB t={int(time.time()-t0)}s"); time.sleep(15)
                if not fence_ok(lockp,token,epoch): continue
            if not claim_state(statep,n,token,epoch):
                log(logf,f"CLAIM_FAIL {n}"); time.sleep(sleep_s); continue
            if not fence_ok(lockp,token,epoch):
                mark_state(statep,n,'pending',token); log(logf,f"FENCE_LOST_BEFORE_START {n}"); continue
            heart.stage=n
            log(logf,f"START {n} epoch={epoch}")
            lf=open(ROOT/ready['log'],'w',encoding='utf-8',errors='replace')
            proc=_popen_hidden([PYV,'-u','-X','utf8']+ready['cmd'],cwd=str(ROOT),stdout=lf,stderr=subprocess.STDOUT)
            sp=pathlib.Path(ROOT)/ready['log']
            stop=threading.Event(); pv={'ok':True}
            def _np():
                pv['ok']=wait_progress(sp,ready.get('noprogress',NOPROGRESS_S),stop,logf); stop.set()
            th=threading.Thread(target=_np,daemon=True); th.start()
            while proc.poll() is None:
                if not fence_ok(lockp,token,epoch):
                    log(logf,f"FENCE_LOST_DURING {n} (child {proc.pid} left running)"); break
                if not pv['ok']:
                    log(ALERTS,f"NO_PROGRESS_ABORT {n}"); break
                time.sleep(5)
            stop.set(); rc=proc.poll()
            if not fence_ok(lockp,token,epoch): time.sleep(sleep_s); continue
            if rc is None:
                try: proc.terminate()
                except Exception: pass
                res[n]['status']='failed'; mark_state(statep,n,'failed',token); continue
            RG.wait_for_no_process(ready['marker'],timeout=1800,poll=10,log=lambda m: log(logf,m))
            ok=ready['done']()
            if ok:
                res[n]['status']='done'; mark_state(statep,n,'done',token); log(logf,f"DONE {n} rc={rc}")
            else:
                res[n]['status']='failed'; mark_state(statep,n,'failed',token); log(logf,f"FAIL {n} rc={rc}")
                log(ALERTS,f"STAGE_FAIL {n} rc={rc}")
            heart.stage='-'
        return res
    finally:
        heart.stop=True
        try:
            hb=_read_json(hbp) or {}; hb['stopped']=time.time(); _atomic_write(hbp,hb)
        except Exception: pass
        release_lock(lockp,token)

def guard_step(lockp, guard_lockp, budget_state, now_ts=None):
    now_ts=now_ts or time.time()
    cur=_read_json(lockp)
    if cur and _owner_alive(cur): return 'wait'
    times=[t for t in budget_state.get('times',[]) if now_ts-t<BREAKER_WIN]
    budget_state['times']=times
    if len(times)>=BREAKER_MAX: return 'breaker'
    times.append(now_ts); return 'relaunch'

def selftest():
    import tempfile,shutil,threading as _th
    d=pathlib.Path(tempfile.mkdtemp(prefix='nw2_')); results={}
    lp=d/'l1.lock'; wins=[]; mu=_th.Lock()
    def race(i):
        ok,ep,obj=acquire_lock(lp,f'tok{i}')
        if ok:
            with mu: wins.append(i)
    ths=[_th.Thread(target=race,args=(i,)) for i in range(5)]
    [t.start() for t in ths]; [t.join() for t in ths]
    results['1_five_race_one_winner']=(len(wins)==1,wins)
    lp2=d/'l2.lock'
    _atomic_write(lp2,{'token':'old','epoch':4,'pid':999999,'starttime':'x','ts':time.time()-9999})
    wins2=[]
    def take(i):
        ok,ep,obj=acquire_lock(lp2,f'new{i}')
        if ok:
            with mu: wins2.append((i,ep))
    ths=[_th.Thread(target=take,args=(i,)) for i in range(2)]
    [t.start() for t in ths]; [t.join() for t in ths]
    results['2_stale_takeover_once']=(len(wins2)==1 and wins2[0][1]==5,wins2)
    old_ok=fence_ok(lp2,'old',4) is False
    new_tok=f'new{wins2[0][0]}' if wins2 else ''
    results['3_old_holder_fenced']=(old_ok and fence_ok(lp2,new_tok,5),old_ok)
    sp=d/'state.json'; wins4=[]
    def cl(i):
        if claim_state(sp,'stg',f't{i}',1):
            with mu: wins4.append(i)
    ths=[_th.Thread(target=cl,args=(i,)) for i in range(4)]
    [t.start() for t in ths]; [t.join() for t in ths]
    results['4_claim_race_one']=(len(wins4)==1,wins4)
    gl=d/'g.lock'; bs={'times':[]}
    outs=[guard_step(gl,d/'gl.lock',bs,now_ts=1000+i*10) for i in range(4)]
    results['5_guard_budget']=(outs==['relaunch','relaunch','breaker','breaker'],outs)
    marker='NW2_ORPHAN_%d'%os.getpid()
    flags=getattr(subprocess,'DETACHED_PROCESS',0)|getattr(subprocess,'CREATE_NEW_PROCESS_GROUP',0)
    ch=subprocess.Popen([sys.executable,'-c','import time;time.sleep(8)',marker],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=flags)
    time.sleep(1)
    seen=_proc_alive(marker); gone=RG.wait_for_no_process(marker,timeout=30,poll=1)
    try: ch.kill()
    except Exception: pass
    results['6_orphan_monitored']=(seen and gone,seen,gone)
    lp7=d/'l7.lock'
    _atomic_write(lp7,{'token':'A','epoch':1,'pid':999998,'starttime':'x','ts':time.time()-9999})
    okB,epB,_=acquire_lock(lp7,'B'); release_lock(lp7,'A'); still=_read_json(lp7)
    results['7_release_own_only']=(okB and still and still.get('token')=='B',still)
    npl=d/'np.log'; npl.write_text('x'); stop=_th.Event(); r={}
    def run_np(): r['ok']=wait_progress(npl,2.0,stop,d/'np_alert.log')
    t=_th.Thread(target=run_np); t.start(); t.join(timeout=15)
    results['8_no_progress_timeout']=(r.get('ok') is False,r)
    ok_all=all(v[0] for v in results.values())
    print('NIGHTWATCH2_SELFTEST','PASS' if ok_all else 'FAIL')
    for k,v in results.items(): print(' ',k,v)
    shutil.rmtree(d,ignore_errors=True)
    return 0 if ok_all else 1

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--driver',default='chain40'); ap.add_argument('--guard',action='store_true')
    ap.add_argument('--selftest',action='store_true'); a=ap.parse_args()
    if a.selftest: return selftest()
    token=f"{os.getpid()}-{int(time.time())}"
    if a.guard:
        ok,gep,_=acquire_lock(GUARD_LOCK,f"g-{token}",lease_ttl=0)
        if not ok: return 0
        bsp=TMP/'_guard_budget.json'; bs=_read_json(bsp) or {'times':[]}
        try:
            while True:
                if all(s['done']() for s in stages_ab()):
                    log(TMP/'_nightwatch_guard.log','GUARD all stages done → exit'); return 0
                act=guard_step(LOCK,GUARD_LOCK,bs); _atomic_write(bsp,bs)
                if act=='wait': log(TMP/'_nightwatch_guard.log','GUARD nightwatch alive → wait')
                elif act=='relaunch':
                    log(TMP/'_nightwatch_guard.log','GUARD relaunch nightwatch')
                    flags=getattr(subprocess,'DETACHED_PROCESS',0)|getattr(subprocess,'CREATE_NEW_PROCESS_GROUP',0)
                    subprocess.Popen([PYV,'-u','-X','utf8',str(HERE/'_mc4_nightwatch.py'),'--driver',a.driver],
                                     cwd=str(ROOT),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=flags)
                else:
                    log(TMP/'_nightwatch_guard.log','GUARD breaker tripped → stop'); log(ALERTS,'GUARD_BREAKER'); return 0
                time.sleep(30)
        finally:
            release_lock(GUARD_LOCK,f"g-{token}")
    ok,ep,obj=acquire_lock(LOCK,token)
    log(LOG,f"NIGHTWATCH2 START pid={os.getpid()} lock={'ok' if ok else 'held'} epoch={ep}")
    if not ok: return 0
    res=run_supervisor(stages_ab(), driver_alive=lambda: RG.cmdline_has(a.driver), lockp=LOCK, statep=STATE,
                       hbp=HB, logf=LOG, token=token, epoch=ep)
    log(LOG,"NIGHTWATCH2 END "+json.dumps({k:v['status'] for k,v in res.items()},ensure_ascii=False))
    return 0
if __name__=='__main__': raise SystemExit(main())
