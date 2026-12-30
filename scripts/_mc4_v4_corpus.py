# -*- coding: utf-8 -*-
"""v4 语料：code-pointer target（subject+op），短目标；语料来自 _quote_battery_train.jsonl（125）。"""
from __future__ import annotations
import json, pathlib, sys
HERE=pathlib.Path('scripts').resolve(); REPO=HERE.parent
sys.path.insert(0,str(HERE)); sys.path.insert(0,str(REPO/'evals'))
from run import build_prompt
from _mc4_quote_common import compute_subject, render_user_v4
TMP=REPO/'logs/tmp/_mc4'; OUT=TMP/'quote_corpus_v4'
def dump(p,rows): p.write_text("".join(json.dumps(x,ensure_ascii=False)+"\n" for x in rows),encoding='utf-8')
def main():
    items=[json.loads(l) for l in (TMP/'_quote_battery_train.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
    bad=0; tasks=[]; prompts=[]; ys=[]
    for it in items:
        op=it['gold_op']; subj='' if op=='abstain' else it['code']
        if op!='abstain':
            ok,v=compute_subject(it,subj,op)
            if not ok or round(float(v),2)!=round(float(it['gold_answer']),2):
                bad+=1
                if bad<=5: print('SELFCHECK_BAD',it['id'],v,it['gold_answer'])
        t={"id":it['id'],"type":"format","input":render_user_v4(it),"criteria":{},
           "skeleton_id":"sk_quote_v4","slots":{"kind":it['kind']}}
        tasks.append(t); prompts.append({"id":t['id'],"prompt":build_prompt(t)})
        ys.append({"id":t['id'],"y_hard":json.dumps({"subject":subj,"op":op},ensure_ascii=False)})
    OUT.mkdir(parents=True,exist_ok=True)
    dump(OUT/'tasks.jsonl',tasks); dump(OUT/'train_prompts.jsonl',prompts); dump(OUT/'y_hard.jsonl',ys)
    print('v4 corpus',len(tasks),'selfcheck_bad',bad)
    return 0
if __name__=='__main__': raise SystemExit(main())
