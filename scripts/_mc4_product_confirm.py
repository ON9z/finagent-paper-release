# -*- coding: utf-8 -*-
"""产品 40：学生 v4 vs i问财（同题同证据）配对：A_s/A_p、分族、McNemar、闸门。"""
from __future__ import annotations
import hashlib,json,math,pathlib,sys
TMP=pathlib.Path("logs/tmp/_mc4")
def load(p): return {json.loads(l)['id']:json.loads(l) for l in pathlib.Path(p).read_text(encoding='utf-8').splitlines() if l.strip()}
def binom(b,c):
    n=b+c
    if n==0: return 1.0
    k=min(b,c)
    return min(1.0,2*sum(math.comb(n,i)*0.5**n for i in range(k+1)))
def main():
    pre=json.loads((TMP/'_product40_prereg_v1.json').read_text(encoding='utf-8'))
    if hashlib.sha256((TMP/'_product40.jsonl').read_bytes()).hexdigest()!=pre['sha256_battery']:
        print('⛔ 题集 hash 不符'); return 2
    gold={k:float(v['gold']) for k,v in load(TMP/'_product40.jsonl').items()}
    prod=load(TMP/'_product40_teacher.jsonl'); stud=load(TMP/'_v4_product40.jsonl')
    ids=sorted(set(gold)&set(prod)&set(stud))
    b=c=As=Ap=0; byk={}
    for i in ids:
        p_ok=bool(prod[i].get('strict')); s_ok=bool(stud[i]['arms']['open']['final'])
        As+=s_ok; Ap+=p_ok
        b+=int(s_ok and not p_ok); c+=int(p_ok and not s_ok)
        k=stud[i]['kind']; byk.setdefault(k,[0,0,0]); byk[k][0]+=s_ok; byk[k][1]+=p_ok; byk[k][2]+=1
    n=len(ids); d=(As-Ap)/n if n else 0
    print('paired',n,'student',As,'product',Ap,'Delta',round(d,3),'b',b,'c',c,'p',round(binom(b,c),5))
    for k,(s,p,m) in sorted(byk.items()): print(f'  {k:12s} student {s}/{m} product {p}/{m}')
    Vp=byk.get('vol',[0,0,0])[1]; Vs=byk.get('vol',[0,0,0])[0]
    print('vol student',Vs,'product',Vp,'/8')
    product_out = (Ap<=24) or (Vp<=2)
    claim = (d>=0.10) and binom(b,c)<0.05
    print('PRODUCT_UNUSABLE' if product_out else 'PRODUCT_OK', '| CLAIM', 'PASS' if claim else 'FAIL')
    return 0
if __name__=='__main__': raise SystemExit(main())
