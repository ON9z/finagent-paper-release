# -*- coding: utf-8 -*-
"""A/B 判决：paired McNemar（rebind 主判据 · clean 次）+ 分族 + 四面回归（A 臂 vs v8r+guard 参考）。"""
from __future__ import annotations
import json,math,pathlib,sys,collections
TMP=pathlib.Path('logs/tmp/_mc4')
def mcnemar(b,c):
    n=b+c
    if n==0: return 1.0
    k=min(b,c)
    p=sum(math.comb(n,i) for i in range(0,k+1))/(2**n)*2
    return min(1.0,p)
def load(p):
    return {json.loads(l)['id']:json.loads(l) for l in pathlib.Path(p).read_text(encoding='utf-8').splitlines() if l.strip()}
def face_acc(rows,face):
    ok=sum(1 for r in rows if r['faces'].get(face,{}).get('ok')); n=sum(1 for r in rows if face in r['faces'])
    return ok,n
def main():
    A=load(TMP/'_prog_eval_A.jsonl'); B=load(TMP/'_prog_eval_B.jsonl')
    ids=[i for i in A if i in B]
    out={"n_paired":len(ids)}
    for face in ('date','rebind','clean','corrupt'):
        aa=[A[i]['faces'].get(face,{}).get('ok') for i in ids]
        bb=[B[i]['faces'].get(face,{}).get('ok') for i in ids]
        both=[(x,y) for x,y in zip(aa,bb) if x is not None and y is not None]
        b=sum(1 for x,y in both if x and not y); c=sum(1 for x,y in both if y and not x)
        out[face]={"A_ok":sum(bool(x) for x,_ in both),"B_ok":sum(bool(y) for _,y in both),"n":len(both),
                   "b_A_only":b,"c_B_only":c,"p":round(mcnemar(b,c),6),
                   "A_rate":round(sum(bool(x) for x,_ in both)/max(1,len(both)),4),
                   "B_rate":round(sum(bool(y) for _,y in both)/max(1,len(both)),4)}
    # 合取面（推荐主判据）：一条题四个面全对才算「泛化」
    faces=('clean','rebind','date','corrupt')
    def allok(rec):
        return all(rec['faces'].get(f,{}).get('ok') for f in faces if f in rec['faces'])
    ids2=[i for i in ids if all(f in A[i]['faces'] and f in B[i]['faces'] for f in faces)]
    aa=[allok(A[i]) for i in ids2]; bb=[allok(B[i]) for i in ids2]
    b=sum(1 for x,y in zip(aa,bb) if x and not y); c=sum(1 for x,y in zip(aa,bb) if y and not x)
    out['conjunction']={"A_ok":sum(aa),"B_ok":sum(bb),"n":len(ids2),"b_A_only":b,"c_B_only":c,
                        "p":round(mcnemar(b,c),6),"A_rate":round(sum(aa)/max(1,len(ids2)),4),"B_rate":round(sum(bb)/max(1,len(ids2)),4)}
    # 分族
    fam=collections.defaultdict(lambda:[0,0,0])
    for i in ids:
        k=A[i]['kind']
        fam[k][0]+=bool(A[i]['faces'].get('rebind',{}).get('ok')); fam[k][1]+=bool(B[i]['faces'].get('rebind',{}).get('ok')); fam[k][2]+=1
    out['by_kind_rebind']={k:{"A":round(v[0]/max(1,v[2]),3),"B":round(v[1]/max(1,v[2]),3),"n":v[2]} for k,v in sorted(fam.items())}
    # 四面回归
    p=TMP/'_progA_multiface.jsonl'
    if p.exists():
        rows=[json.loads(l) for l in p.read_text(encoding='utf-8').splitlines()]
        ref={"A":1.0,"B":1.0,"C":1.0,"D":1.0}
        reg={}
        for face in 'ABCD':
            rr=[r for r in rows if r['face']==face]
            if not rr: continue
            acc=sum(1 for r in rr if r.get('final'))/len(rr)
            reg[face]={"acc":round(acc,3),"ref":ref[face],"drop_pp":round((acc-ref[face])*100,1),"pass":acc>=ref[face]-0.02}
        out['four_face_A_arm']=reg
    print(json.dumps(out,ensure_ascii=False,indent=1))
    return 0
if __name__=='__main__': raise SystemExit(main())
