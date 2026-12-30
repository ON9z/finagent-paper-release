# -*- coding: utf-8 -*-
"""v5 闸门：OOD-dev 上 S/E/faith，与 v4 配对 McNemar，按预注册闸门判定。"""
from __future__ import annotations
import json,math,pathlib,sys
TMP=pathlib.Path("logs/tmp/_mc4")
def load(p): return {json.loads(l)['id']:json.loads(l) for l in pathlib.Path(p).read_text(encoding='utf-8').splitlines() if l.strip()}
def binom_one_sided(b,c):
    n=b+c
    if n==0: return 1.0
    return sum(math.comb(n,i)*0.5**n for i in range(b,n+1))
def stats(rows):
    n=len(rows); S=E=faith_r=faith_n=0
    for r in rows:
        a=r['arms']['open']; S+=int(a.get('span_exact')); E+=int(a.get('final'))
    return S/n,E/n
def main():
    v5p=sys.argv[1]; v4p=sys.argv[2]
    v5=load(v5p); v4=load(v4p); ids=sorted(set(v5)&set(v4)); n=len(ids)
    S5,E5=stats([v5[i] for i in ids]); S4,E4=stats([v4[i] for i in ids])
    b=sum(1 for i in ids if v5[i]['arms']['open']['final'] and not v4[i]['arms']['open']['final'])
    c=sum(1 for i in ids if v4[i]['arms']['open']['final'] and not v5[i]['arms']['open']['final'])
    p=binom_one_sided(b,c); d=(E5-E4)
    print(f"n={n} v5 S={S5:.3f} E={E5:.3f} | v4 S={S4:.3f} E={E4:.3f} | Delta={d:+.3f} b={b} c={c} p={p:.5f}")
    gate=(E5>=0.90 and d>=0.05 and p<0.05)
    print("GATE", "PASS" if gate else "NOT PASSED")
    return 0
if __name__=='__main__': raise SystemExit(main())
