# -*- coding: utf-8 -*-
"""复合 v2 配对：学生 v7 vs 代理（按题面位数严格）+ 分族 + McNemar + 闸门。"""
from __future__ import annotations
import json,math,pathlib,re
TMP=pathlib.Path("logs/tmp/_mc4")
def load(p): return {json.loads(l)['id']:json.loads(l) for l in pathlib.Path(p).read_text(encoding='utf-8').splitlines() if l.strip()}
def binom_one(b,c):
    n=b+c
    return 1.0 if n==0 else sum(math.comb(n,i)*0.5**n for i in range(b,n+1))
def main():
    gold={i:float(v['gold']) for i,v in load(TMP/'_composite100_v2.jsonl').items()}
    prec={i:(int(re.search(r"保留\s*(\d)\s*位",v['question']).group(1)) if re.search(r"保留\s*(\d)\s*位",v['question']) else 2)
          for i,v in load(TMP/'_composite100_v2.jsonl').items()}
    pr=load(TMP/'_composite100_v2_proxy.jsonl'); st=load(TMP/'_v7_composite.jsonl')
    ids=sorted(set(gold)&set(pr)&set(st)); b=c=As=Ap=0; by={}
    for i in ids:
        p_ok=pr[i].get('pred') is not None and round(pr[i]['pred'],prec[i])==round(gold[i],prec[i])
        s_ok=bool(st[i]['arms']['open']['final'])
        As+=s_ok; Ap+=p_ok; b+=int(s_ok and not p_ok); c+=int(p_ok and not s_ok)
        k=st[i]['kind']; by.setdefault(k,[0,0,0]); by[k][0]+=s_ok; by[k][1]+=p_ok; by[k][2]+=1
    n=len(ids); d=(As-Ap)/n if n else 0
    print(f"paired {n} student {As} proxy {Ap} Delta {d:+.3f} b {b} c {c} p {binom_one(b,c):.6f}")
    for k,(s,p,m) in sorted(by.items()): print(f"  {k:13s} student {s}/{m} proxy {p}/{m}")
    print("GATE","PASS" if (d>=0.10 and binom_one(b,c)<0.05 and As/n>=0.95) else "NOT PASSED")
    return 0
if __name__=='__main__': raise SystemExit(main())
