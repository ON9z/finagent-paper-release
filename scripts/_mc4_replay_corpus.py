# -*- coding: utf-8 -*-
"""v8 replay 语料（顾问 Q1）：未掉面 w=1，掉面样本 w=3；总≤原 1.5×（超出按比例）。"""
from __future__ import annotations
import argparse,json,pathlib,sys
HERE=pathlib.Path('scripts').resolve(); REPO=HERE.parent
sys.path.insert(0,str(HERE)); sys.path.insert(0,str(REPO/'evals'))
from run import build_prompt
from _mc4_quote_common import render_user_v4
TMP=REPO/'logs/tmp/_mc4'
def load(p): return [json.loads(l) for l in pathlib.Path(p).read_text(encoding='utf-8').splitlines() if l.strip()]
def face_items(face):
    out=[]
    if face=='A':
        for it in load(TMP/'_quote_train.jsonl'):
            op=it['gold_op']
            if op=='read':
                g=it['cands'][it['gold_spans'][0]]; op='read:'+g['field']
            out.append({"id":it['id'],"kind":it['kind'],"code":it['code'],"question":it['question'],
                        "cands":it['cands'],"gold_subject":it['code'],"gold_op":op,"gold_answer":it['gold_answer']})
    elif face=='B':
        for t in load(TMP/'_quote_battery_train.jsonl'):
            out.append({"id":t['id'],"kind":t['kind'],"code":t['code'],"question":t['question'],"cands":t['cands'],
                        "gold_subject":'' if t['gold_op']=='abstain' else t['code'],"gold_op":t['gold_op'],"gold_answer":t['gold_answer']})
    elif face=='C':
        for t in load(TMP/'_hard_train400_tasks.jsonl'):
            it=dict(t['_item'])
            if it['kind'] in ('vol','vol20'):
                cs=sorted([c for c in it['cands'] if c['field']=='close' and c['code']==it['code']],key=lambda c:c['date'])[-10:]
                oth=[c for c in it['cands'] if c['field']=='close' and c['code']!=it['code']][:1]
                it['cands']=cs+oth
                for i,c in enumerate(it['cands']): c['cid']=i
            out.append({"id":it['id'],"kind":it['kind'],"code":it['code'],"question":it['question'],
                        "cands":it['cands'],"gold_subject":it['code'],"gold_op":it['gold_op'],"gold_answer":it['gold_answer']})
    elif face=='D':
        for t in load(TMP/'_v7_train400_tasks.jsonl'):
            it=dict(t['_item'])
            if it['kind'] in ('rv_ratio','ret_minus_vol'):
                cs=sorted([c for c in it['cands'] if c['field']=='close' and c['code']==it['code']],key=lambda c:c['date'])[-2:]
                oth=[c for c in it['cands'] if c['field']=='close' and c['code']!=it['code']][:1]
                it['cands']=cs+oth
                for i,c in enumerate(it['cands']): c['cid']=i
            out.append({"id":it['id'],"kind":it['kind'],"code":it['code'],"question":it['question'],
                        "cands":it['cands'],"gold_subject":it['code'],"gold_op":it['gold_op'],"gold_answer":it['gold_answer']})
    return out
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--boost',default=''); ap.add_argument('--out',default='logs/tmp/_mc4/quote_corpus_v8r')
    a=ap.parse_args(); boost=set(x for x in a.boost.split(',') if x)
    base=[]
    for f in ('A','B','C','D'): base.extend(face_items(f))
    for t in load(TMP/'_distill_verified_tasks.jsonl'):
        it=t['_item']; base.append({"id":it['id'],"kind":it['kind'],"code":it['code'],"question":it['question'],
            "cands":it['cands'],"gold_subject":it['code'],"gold_op":it['gold_op'],"gold_answer":it['gold_answer']})
    seen=set(); uniq=[]
    for it in base:
        k=(it['question'],it['code'])
        if k in seen: continue
        seen.add(k); uniq.append(it)
    # 扩展样本只在 base 之后追加；cap 只裁扩展，不裁底稿（顾问：总≤1.5×）
    cap=int(len(uniq)*1.5); room=max(0,cap-len(uniq))
    pools=[]
    for f in boost: pools.extend(face_items(f))
    extra=[]
    if pools:
        reps=room//len(pools)+1
        for r in range(reps):
            for it in pools:
                extra.append(dict(it))
                if len(extra)>=room: break
            if len(extra)>=room: break
    items=uniq+extra
    OUT=pathlib.Path(a.out); OUT.mkdir(parents=True,exist_ok=True)
    tr=[];pr=[];ys=[]
    for it in items:
        idx=len(tr)
        tid=it['id'] if idx<len(uniq) else it['id']+('_r%d'%idx)
        tt={"id":tid,"type":"format","input":render_user_v4(it),
            "criteria":{},"skeleton_id":"sk_quote_v4","slots":{"kind":it['kind']}}
        tr.append(tt); pr.append({"id":tt['id'],"prompt":build_prompt(tt)})
        ys.append({"id":tt['id'],"y_hard":json.dumps({"subject":it['gold_subject'],"op":it['gold_op']},ensure_ascii=False)})
    def dump(p,rows): p.write_text("".join(json.dumps(x,ensure_ascii=False)+"\n" for x in rows),encoding='utf-8')
    dump(OUT/'tasks.jsonl',tr); dump(OUT/'train_prompts.jsonl',pr); dump(OUT/'y_hard.jsonl',ys)
    print('replay corpus',len(tr),'boost',sorted(boost),'base',len(uniq),'cap',cap)
    return 0
if __name__=='__main__': raise SystemExit(main())
