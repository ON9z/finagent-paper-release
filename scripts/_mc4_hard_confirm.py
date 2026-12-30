# -*- coding: utf-8 -*-
"""难度电池配对：学生 v4 vs 代理；Δ、by-kind、McNemar、闸门。"""
from __future__ import annotations
import json,math,pathlib
TMP=pathlib.Path("logs/tmp/_mc4")
def load(p): return {json.loads(l)['id']:json.loads(l) for l in pathlib.Path(p).read_text(encoding='utf-8').splitlines() if l.strip()}
def binom(b,c):
    n=b+c
    return 1.0 if n==0 else min(1.0,2*sum(math.comb(n,i)*0.5**n for i in range(min(b,c)+1)))
def main():
    gold={i:float(v['gold']) for i,v in load(TMP/'_hard150.jsonl').items()}
    pr=load(TMP/'_hard150_proxy.jsonl'); st=load(TMP/'_v4_hard150.jsonl')
    ids=sorted(set(gold)&set(pr)&set(st)); b=c=As=Ap=0; by={}
    for i in ids:
        p=bool(pr[i].get('ok')); s=bool(st[i]['arms']['open']['final'])
        As+=s; Ap+=p; b+=int(s and not p); c+=int(p and not s)
        k=st[i]['kind']; by.setdefault(k,[0,0,0]); by[k][0]+=s; by[k][1]+=p; by[k][2]+=1
    n=len(ids); d=(As-Ap)/n if n else 0
    print("paired",n,"student",As,"proxy",Ap,"Delta",round(d,3),"b",b,"c",c,"p",round(binom(b,c),6))
    for k,(s,p,m) in sorted(by.items()): print(f"  {k:12s} student {s}/{m} proxy {p}/{m}")
    print("GATE", "PASS" if (d>=0.10 and binom(b,c)<0.05 and As/n>=0.90) else "NOT PASSED")
    return 0
if __name__=='__main__': raise SystemExit(main())
