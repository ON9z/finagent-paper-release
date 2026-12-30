# -*- coding: utf-8 -*-
"""A1/CL 复算：从原始产物重算 C01–C10 的关键数，与台账所写比对（计划 v45 §2）。"""
from __future__ import annotations
import json,math,pathlib,re,sys,importlib.util
HERE=pathlib.Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
TMP=pathlib.Path('logs/tmp/_mc4')
def load(p):
    return [json.loads(l) for l in (TMP/p).read_text(encoding='utf-8').splitlines() if l.strip()]
def mcnemar(b,c):
    n=b+c
    if n==0: return 1.0
    k=min(b,c); return min(1.0,2*sum(math.comb(n,i) for i in range(k+1))/(2**n))
def out(name,rec): print(f"{name}: {json.dumps(rec,ensure_ascii=False)}")
def main():
    R={}
    # --- C01/C02 P2 ---
    try:
        rows=load('_eval_p2_full31.jsonl')
        sf=sum(r['student']['facts_cited'] for r in rows)/len(rows)
        tf=sum(r['teacher']['facts_cited'] for r in rows)/len(rows)
        sn=sum(bool(r['student']['no_certainty']) for r in rows)
        tn=sum(bool(r['teacher']['no_certainty']) for r in rows)
        b=sum(1 for r in rows if r['student']['no_certainty'] and not r['teacher']['no_certainty'])
        c=sum(1 for r in rows if r['teacher']['no_certainty'] and not r['student']['no_certainty'])
        R['C01_full31']={'n':len(rows),'student_facts':round(sf,2),'teacher_facts':round(tf,2)}
        R['C02_full31']={'student_no_cert':round(sn/len(rows),3),'teacher_no_cert':round(tn/len(rows),3),'b':b,'c':c,'p':round(mcnemar(b,c),4)}
    except Exception as e: R['C01/02_err']=str(e)
    try:
        rows=load('_eval_p2_f1.jsonl')
        sf=sum(r['student']['facts_cited'] for r in rows)/len(rows)
        sn=sum(bool(r['student']['no_certainty']) for r in rows)
        tf=sum(r['teacher']['facts_cited'] for r in rows)/len(rows)
        tn=sum(bool(r['teacher']['no_certainty']) for r in rows)
        b=sum(1 for r in rows if r['student']['no_certainty'] and not r['teacher']['no_certainty'])
        c=sum(1 for r in rows if r['teacher']['no_certainty'] and not r['student']['no_certainty'])
        R['C01_F1']={'n':len(rows),'student_facts':round(sf,2),'teacher_facts':round(tf,2),'student_no_cert':round(sn/len(rows),3),'teacher_no_cert':round(tn/len(rows),3),'b':b,'c':c,'p':round(mcnemar(b,c),4)}
    except Exception as e: R['C01F1_err']=str(e)
    # --- C03 product40 ---
    try:
        t=load('_product40_teacher.jsonl'); s=load('_v4_product40.jsonl')
        tok=sum(1 for r in t if r.get('ok'))
        sok=sum(1 for r in s if (r.get('arms',{}).get('open',{}) or {}).get('final'))
        R['C03']={'teacher_ok':tok,'teacher_n':len(t),'student_ok':sok,'student_n':len(s)}
    except Exception as e: R['C03_err']=str(e)
    # --- C04/C05 v8r multiface (+guard) & OOD ---
    try:
        rows=load('_v8r_multiface.jsonl')
        raw={}
        for f in 'ABCD':
            sub=[r for r in rows if r['face']==f]
            raw[f]=round(sum(1 for r in sub if r.get('final'))/max(1,len(sub)),3)
        R['C05_v8r_raw']=raw
        # guard
        spec=importlib.util.spec_from_file_location('og',str(HERE/'_mc4_op_guard.py')); og=importlib.util.module_from_spec(spec); spec.loader.exec_module(og)
        tasks={}
        for fn in ("_faceA_code_tasks.jsonl","_dev40_tasks_v4.jsonl","_ood_dev200_tasks.jsonl","_faceD_tasks.jsonl"):
            for l in (TMP/fn).read_text(encoding='utf-8').splitlines():
                if l.strip():
                    x=json.loads(l); tasks[x['_item']['id']]=x
        g={}
        for f in 'ABCD':
            sub=[dict(r,_item=tasks[r['id']]['_item']) for r in rows if r['face']==f and r['id'] in tasks]
            n,S,E,ch,reg=og.apply(sub,f'_audit_guard_{f}.jsonl')
            g[f]={'n':n,'final':round(E/max(1,n),3),'changed':ch,'regress':reg}
        R['C04_v8r_guard']=g
    except Exception as e: R['C04_err']=str(e)
    try:
        o=load('_v8r_oodtest.jsonl')
        R['C04_ood']={'ok':sum(1 for r in o if (r.get('arms',{}).get('open',{}) or {}).get('final')),'n':len(o)}
    except Exception as e: R['C04ood_err']=str(e)
    # --- C06 gov ---
    try:
        st=load('_gov_student.jsonl'); pr=load('_gov_proxy.jsonl')
        R['C06']={'student_ok':sum(1 for r in st if r.get('ok')),'student_n':len(st),
                  'proxy_ok':sum(1 for r in pr if (r.get('parsed') or {}).get('decision') and r.get('ok',True)),'proxy_n':len(pr)}
    except Exception as e: R['C06_err']=str(e)
    # --- C07 v9 program eval ---
    try:
        v={}
        for f in ('clean','corrupt','rebind'):
            rows=load(f'_v9_prog_{f}.jsonl')
            v[f]={'ok':sum(1 for r in rows if r.get('ok')),'n':len(rows)}
        R['C07_v9']=v
    except Exception as e: R['C07_err']=str(e)
    # --- C08 quote v1 ---
    try:
        q=load('_quote_eval_adapter.jsonl')
        ok=sum(1 for r in q if (r.get('arms',{}).get('open',{}) or {}).get('final'))
        R['C08_quote_v1']={'ok':ok,'n':len(q),'rate':round(ok/len(q),3)}
    except Exception as e: R['C08_err']=str(e)
    # --- C09 v3 log ---
    try:
        t=(TMP/'_quote_eval_adapter_v3.log').read_text(encoding='utf-8',errors='replace')
        m=[l for l in t.splitlines() if l.startswith('SUMMARY')]
        R['C09_v3_summary']=m[-1][:300] if m else 'no SUMMARY'
    except Exception as e: R['C09_err']=str(e)
    # --- C10 R-trace / R2 ---
    try:
        t=(TMP/'_eval_r_trace_full.log').read_text(encoding='utf-8',errors='replace')
        R['C10_rtrace']=[l for l in t.splitlines() if l.startswith('ACC')][-1]
    except Exception as e: R['C10rt_err']=str(e)
    try:
        t=(TMP/'_eval_r2_clean.log').read_text(encoding='utf-8',errors='replace')
        R['C10_r2']=[l for l in t.splitlines() if l.startswith('ACC')][-1]
    except Exception as e: R['C10r2_err']=str(e)
    out('RECHECK',R)
    (TMP/'_audit_recheck_C01_C10.json').write_text(json.dumps(R,ensure_ascii=False,indent=1),encoding='utf-8')
    return 0
if __name__=='__main__': raise SystemExit(main())
