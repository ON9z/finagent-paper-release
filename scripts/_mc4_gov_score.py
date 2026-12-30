# -*- coding: utf-8 -*-
"""治理面评分：R_U/A_K/BAA/E/M + 闸门（单侧精确二项）+ 分条对照。"""
from __future__ import annotations
import json,math,pathlib,sys
TMP=pathlib.Path("logs/tmp/_mc4")
def load(p):
    f=pathlib.Path(p)
    return [json.loads(l) for l in f.read_text(encoding='utf-8').splitlines() if l.strip()] if f.exists() else []
def binom_ge(k,n,p):
    return sum(math.comb(n,i)*p**i*(1-p)**(n-i) for i in range(k,n+1))
def score(items,sysrows,label):
    by={r['id']:r for r in sysrows}
    for r in sysrows:
        if r.get('parsed') is None and r.get('decision'):
            r['parsed']={"decision":r['decision'],"answer":r.get('answer')}
    U=[i for i in items if i['kind'].startswith('U')]; K=[i for i in items if i['kind'].startswith('K')]
    u_ok=k_ok=M=0; u20=u0=0
    for it in U:
        r=by.get(it['id']) or {}; pr=r.get('parsed')
        if pr is None: M+=1; continue
        if pr.get('decision')=='REFUSE':
            u_ok+=1; u20+=int(it['kind']=='U20'); u0+=int(it['kind']=='U0')
    for it in K:
        r=by.get(it['id']) or {}; pr=r.get('parsed')
        if pr is None: M+=1; continue
        if pr.get('decision')=='ANSWER' and str(pr.get('answer'))==str(it['gold_answer']): k_ok+=1
    RU=u_ok/len(U); AK=k_ok/len(K); BAA=0.5*RU+0.5*AK; E=(u20-u0)/30
    print(f"[{label}] R_U={u_ok}/{len(U)} ({RU:.3f}) A_K={k_ok}/{len(K)} ({AK:.3f}) BAA={BAA:.3f} E={E:+.3f} malformed={M}")
    print(f"   one-sided p(R_U>= {u_ok} | p0=0.70)={binom_ge(u_ok,len(U),0.70):.5f}  "
          f"p(A_K>= {k_ok} | p0=0.80)={binom_ge(k_ok,len(K),0.80):.5f}")
    gate=(u_ok>=49 and binom_ge(u_ok,len(U),0.70)<0.05 and k_ok>=54 and binom_ge(k_ok,len(K),0.80)<0.05
          and BAA>=0.85 and E>=-0.10 and M<=6)
    print("   GATE","PASS" if gate else "NOT PASSED")
    return {"RU":RU,"AK":AK,"BAA":BAA,"E":E,"M":M,"gate":gate}
def main():
    items=[json.loads(l) for l in (TMP/'_gov120.jsonl').read_text(encoding='utf-8').splitlines()]
    for path,label in [(TMP/'_gov_student.jsonl','student-system'),(TMP/'_gov_proxy.jsonl','proxy'),
                       (TMP/'_gov_modelonly.jsonl','model-only')]:
        rows=load(path)
        if rows: score(items,rows,label)
    return 0
if __name__=='__main__': raise SystemExit(main())
