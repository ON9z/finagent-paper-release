# -*- coding: utf-8 -*-
"""小增速 PEG：学生 v4 vs 代理配对（round2 strict）+ 闸门（Δ≥0.15、b−c≥15、p<0.05、学生≥0.95）。"""
from __future__ import annotations
import json,math,pathlib
TMP=pathlib.Path("logs/tmp/_mc4")
def load(p): return {json.loads(l)['id']:json.loads(l) for l in pathlib.Path(p).read_text(encoding='utf-8').splitlines() if l.strip()}
def binom_one(b,c):
    n=b+c
    return 1.0 if n==0 else sum(math.comb(n,i)*0.5**n for i in range(b,n+1))
def main():
    gold={i:float(v['gold']) for i,v in load(TMP/'_peg_hard100.jsonl').items()}
    pr=load(TMP/'_peg_hard100_proxy.jsonl'); st=load(TMP/'_v4_peg.jsonl')
    ids=sorted(set(gold)&set(pr)&set(st)); b=c=As=Ap=0; fails=[]
    for i in ids:
        p=bool(pr[i].get('ok')); s=bool(st[i]['arms']['open']['final'])
        As+=s; Ap+=p; b+=int(s and not p); c+=int(p and not s)
        if p!=s: fails.append((i,p,s,pr[i].get('pred'),gold[i]))
    n=len(ids); d=(As-Ap)/n if n else 0
    print(f"paired {n} student {As} proxy {Ap} Delta {d:+.3f} b {b} c {c} p {binom_one(b,c):.6f}")
    for f in fails[:10]: print("  DIFF",f)
    print("GATE","PASS" if (d>=0.15 and b-c>=15 and binom_one(b,c)<0.05 and As/n>=0.95) else "NOT PASSED")
    return 0
if __name__=='__main__': raise SystemExit(main())
