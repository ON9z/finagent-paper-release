# -*- coding: utf-8 -*-
"""v8 统一语料：30 面 + 电池 + 硬变体 + 蒸馏 + 复合；统一 instruction；target={subject,op}。"""
from __future__ import annotations
import json,pathlib,sys
HERE=pathlib.Path('scripts').resolve(); REPO=HERE.parent
sys.path.insert(0,str(HERE)); sys.path.insert(0,str(REPO/'evals'))
from run import build_prompt
from _mc4_quote_common import render_user_v4
TMP=REPO/'logs/tmp/_mc4'; OUT=TMP/'quote_corpus_v8'
def load(p): return [json.loads(l) for l in pathlib.Path(p).read_text(encoding='utf-8').splitlines() if l.strip()]
def item_of_30face(it):
    # _quote_train.jsonl item：read 需从金标 span 取字段
    op=it['gold_op']
    if op=='read':
        g=it['cands'][it['gold_spans'][0]]; op='read:'+g['field']
    return {"id":it['id'],"kind":it['kind'],"code":it['code'],"question":it['question'],
            "cands":it['cands'],"gold_subject":it['code'],"gold_op":op,"gold_answer":it['gold_answer']}
def truncate(it):
    if it['kind'] in ('rv_ratio','ret_minus_vol'):
        subj=sorted([c for c in it['cands'] if c['field']=='close' and c['code']==it['code']],
                    key=lambda c:c['date'])[-2:]
        oth=[c for c in it['cands'] if c['field']=='close' and c['code']!=it['code']][:1]
        it=dict(it); it['cands']=subj+oth
        for i,c in enumerate(it['cands']): c['cid']=i
    return it
def main():
    items=[]
    for t in load(TMP/'_quote_train.jsonl'): items.append(item_of_30face(t))
    for t in load(TMP/'_quote_battery_train.jsonl'):
        items.append({"id":t['id'],"kind":t['kind'],"code":t['code'],"question":t['question'],"cands":t['cands'],
                      "gold_subject":'' if t['gold_op']=='abstain' else t['code'],"gold_op":t['gold_op'],"gold_answer":t['gold_answer']})
    for t in load(TMP/'_hard_train400_tasks.jsonl'):
        it=dict(t['_item'])
        if it['kind'] in ('vol','vol20'):      # 训练提示截短：只留该股 10 根 + 1 条异股
            cs=sorted([c for c in it['cands'] if c['field']=='close' and c['code']==it['code']],
                      key=lambda c:c['date'])[-10:]
            oth=[c for c in it['cands'] if c['field']=='close' and c['code']!=it['code']][:1]
            it['cands']=cs+oth
            for i,c in enumerate(it['cands']): c['cid']=i
        items.append({"id":it['id'],"kind":it['kind'],"code":it['code'],"question":it['question'],
            "cands":it['cands'],"gold_subject":it['code'],"gold_op":it['gold_op'],"gold_answer":it['gold_answer']})
    for t in load(TMP/'_distill_verified_tasks.jsonl'):
        it=t['_item']; items.append({"id":it['id'],"kind":it['kind'],"code":it['code'],"question":it['question'],
            "cands":it['cands'],"gold_subject":it['code'],"gold_op":it['gold_op'],"gold_answer":it['gold_answer']})
    for t in load(TMP/'_v7_train400_tasks.jsonl'):
        it=truncate(t['_item']); items.append({"id":it['id'],"kind":it['kind'],"code":it['code'],"question":it['question'],
            "cands":it['cands'],"gold_subject":it['code'],"gold_op":it['gold_op'],"gold_answer":it['gold_answer']})
    # 去重：问题+代码
    seen=set(); uniq=[]
    for it in items:
        k=(it['question'],it['code'])
        if k in seen: continue
        seen.add(k); uniq.append(it)
    OUT.mkdir(parents=True,exist_ok=True); tr=[];pr=[];ys=[]
    for it in uniq:
        tt={"id":it['id'],"type":"format","input":render_user_v4(it),"criteria":{},"skeleton_id":"sk_quote_v4","slots":{"kind":it['kind']}}
        tr.append(tt); pr.append({"id":tt['id'],"prompt":build_prompt(tt)})
        ys.append({"id":tt['id'],"y_hard":json.dumps({"subject":it['gold_subject'],"op":it['gold_op']},ensure_ascii=False)})
    def dump(p,rows): p.write_text("".join(json.dumps(x,ensure_ascii=False)+"\n" for x in rows),encoding='utf-8')
    dump(OUT/'tasks.jsonl',tr); dump(OUT/'train_prompts.jsonl',pr); dump(OUT/'y_hard.jsonl',ys)
    import collections
    print('v8 union',len(tr),collections.Counter(x['slots']['kind'] for x in tr))
    return 0
if __name__=='__main__': raise SystemExit(main())
