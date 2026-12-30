# -*- coding: utf-8 -*-
"""fresh50 上 v4（code schema）vs v3（span schema）配对：b/c、McNemar、S/E。"""
from __future__ import annotations
import json,math,pathlib,sys
def load(p): return {json.loads(l)['id']:json.loads(l) for l in pathlib.Path(p).read_text(encoding='utf-8').splitlines() if l.strip()}
def binom(b,c):
    n=b+c
    if n==0: return 1.0
    k=min(b,c)
    return min(1.0,2*sum(math.comb(n,i)*0.5**n for i in range(k+1)))
def main():
    v4=load(sys.argv[1]); v3=load(sys.argv[2]); ids=sorted(set(v4)&set(v3))
    b=c=0; S4=S3=E4=E3=0
    for i in ids:
        f4=v4[i]['arms']['open']['final']; f3=v3[i]['arms']['open']['final']
        S4+=int(v4[i]['arms']['open']['span_exact']); S3+=int(v3[i]['arms']['open']['span_exact'])
        E4+=int(f4); E3+=int(f3)
        b+=int(f4 and not f3); c+=int(f3 and not f4)
    n=len(ids)
    print("paired",n,"v4 S",round(S4/n,3),"E",round(E4/n,3),"| v3 S",round(S3/n,3),"E",round(E3/n,3))
    print(f"b={b} c={c} mcnemar_p={binom(b,c):.5f}")
    return 0
if __name__=="__main__": raise SystemExit(main())
