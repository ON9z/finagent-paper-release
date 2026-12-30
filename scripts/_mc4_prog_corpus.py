# -*- coding: utf-8 -*-
"""A/B 语料：A=五关全过的程序；B=同种子的旧（v9）程序，1:1 同源配对。
输出 mc4_prog_ab_A/raw.jsonl 与 mc4_prog_ab_B/raw.jsonl（训练器 --raw-corpus 读 raw.jsonl）。
"""
from __future__ import annotations
import argparse,json,pathlib,sys
HERE=pathlib.Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
from _mc4_prog_common import build_user,raw_system
TMP=pathlib.Path('logs/tmp/_mc4')
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--gate',default='logs/tmp/_mc4/_prog30_gate.jsonl')
    ap.add_argument('--seeds',default='logs/tmp/_mc4/_prog30_seeds.jsonl')
    ap.add_argument('--old',default='logs/tmp/_mc4/_distill_verified.jsonl')
    ap.add_argument('--outA',default='logs/tmp/_mc4/mc4_prog_ab_A')
    ap.add_argument('--outB',default='logs/tmp/_mc4/mc4_prog_ab_B')
    a=ap.parse_args()
    seeds={json.loads(l)['id']:json.loads(l) for l in pathlib.Path(a.seeds).read_text(encoding='utf-8').splitlines() if l.strip()}
    gate=[json.loads(l) for l in pathlib.Path(a.gate).read_text(encoding='utf-8').splitlines() if l.strip()]
    old={json.loads(l)['id']:json.loads(l) for l in pathlib.Path(a.old).read_text(encoding='utf-8').splitlines() if l.strip()}
    A=[];B=[];unpaired=[]
    for g in gate:
        if not g.get('pass'): continue
        it=seeds.get(g['id'])
        if not it: continue
        prog=g.get('prog_full') or g.get('prog') or ''
        o=old.get(g['id'],{}).get('program')
        if not o: unpaired.append(g['id']); continue
        prompt=build_user(it['question'],it['sources'])
        A.append({"id":g['id'],"prompt":prompt,"target":prog})
        B.append({"id":g['id'],"prompt":prompt,"target":o})
    # 输入截断审计（D6 复发防线）：prompt+target 必须 ≤1016（seq 1024，留 8）；两臂取 max 同步剔除，保持配对
    from transformers import AutoTokenizer
    SNAP=r"D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/a09a35458c702b33eeacc393d103063234e8bc28"
    tok=AutoTokenizer.from_pretrained(SNAP)
    SYS_TXT=raw_system()
    def full_len(prompt,target):
        msgs=[{"role":"system","content":SYS_TXT},{"role":"user","content":prompt},{"role":"assistant","content":target}]
        full=tok.apply_chat_template(msgs,tokenize=False,add_generation_prompt=False)
        return len(tok(full,add_special_tokens=False).input_ids)
    keepA=[];keepB=[];dropped=[]
    for xa,xb in zip(A,B):
        la=full_len(xa['prompt'],xa['target']); lb=full_len(xb['prompt'],xb['target'])
        if max(la,lb)<=1016: keepA.append(xa); keepB.append(xb)
        else: dropped.append((xa['id'],la,lb))
    print('LEN_FILTER dropped',len(dropped),'max pair len',max([max(la,lb) for _,la,lb in dropped],default=0))
    A,B=keepA,keepB
    for d,rows in ((a.outA,A),(a.outB,B)):
        p=pathlib.Path(d); p.mkdir(parents=True,exist_ok=True)
        (p/'raw.jsonl').write_text("\n".join(json.dumps(r,ensure_ascii=False) for r in rows)+"\n",encoding='utf-8')
    print(json.dumps({"A":len(A),"B":len(B),"unpaired":len(unpaired),"len_dropped":len(dropped),"system":raw_system()[:40]},ensure_ascii=False))
    # B 臂污染剂量（G1 静态）：记录 B 有写死/无写死的条数
    try:
        from _mc4_prog_gate import g1
        dose_b=[len(g1(xb['target'],seeds[xb['id']])) for xb in B]
        import collections as _C
        print("B_DOSE",json.dumps({"with_hits":sum(1 for d in dose_b if d>0),"n":len(dose_b),
            "hit_kinds":dict(_C.Counter(k.split(':')[0] for xb,d in zip(B,dose_b) if d for k in g1(xb['target'],seeds[xb['id']])))}))
    except Exception as e:
        print("B_DOSE_ERR",type(e).__name__,str(e)[:80])
    # 同源配对自证：两臂 prompt 必须逐字相同
    same=sum(1 for x,y in zip(A,B) if x['prompt']==y['prompt'] and x['id']==y['id'])
    print("PAIRED_PROMPTS",same,"/",min(len(A),len(B)))
    return 0
if __name__=='__main__': raise SystemExit(main())
