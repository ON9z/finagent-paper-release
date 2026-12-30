# -*- coding: utf-8 -*-
"""v9 门控的 corrupt/rebind 题：扰动证据（新金标）与语义不变重绑定（金标不变）。"""
from __future__ import annotations
import json,math,pathlib
TMP=pathlib.Path('logs/tmp/_mc4')
items=[json.loads(l) for l in (TMP/'_prog_eval100.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
def gold_of(kind,src):
    if kind in ('ret20',):
        cs=sorted([s for s in src if s['field']=='close'],key=lambda s:s['date'])
        return round((cs[-1]['value']/cs[0]['value']-1)*100,2)
    if kind=='vol':
        cs=sorted([s for s in src if s['field']=='close'],key=lambda s:s['date'])
        ps=[s['value'] for s in cs]; rs=[ps[i]/ps[i+1]-1 for i in range(len(ps)-1)]
        mu=sum(rs)/len(rs); return round(math.sqrt(sum((x-mu)**2 for x in rs)/(len(rs)-1))*math.sqrt(252)*100,2)
    if kind=='pe_premium':
        pe=[s['value'] for s in src if s['field']=='pe_ttm'][0]; med=[s['value'] for s in src if s['field']=='pe_ttm_median'][0]
        return round((pe/med-1)*100,2)
    if kind=='peg':
        pe=[s['value'] for s in src if s['field']=='pe_ttm'][0]; g=[s['value'] for s in src if s['field']=='profit_growth'][0]
        return round(pe/g,2)
    return None
cor=[]; reb=[]
for it in items:
    src=[dict(s) for s in it['sources']]
    # rebind：所有题都做（代码改写、值不变）
    old=it['code']; new=("9"+old[1:]) if old[0]!='9' else ("8"+old[1:])
    q=it['question'].replace(old,new)
    rs=[dict(s) for s in it['sources']]
    for s in rs:
        if s.get('code')==old: s['code']=new
    reb.append({"id":it['id']+"_r","kind":it['kind'],"code":new,"date":it['date'],
                "question":q,"gold":it['gold'],"sources":rs})
    if it['kind'] in ('ret20','vol'):
        cs=sorted([s for s in src if s['field']=='close'],key=lambda s:s['date'])
        cs[-1]['value']=round(cs[-1]['value']*1.05,2)
        g=gold_of(it['kind'],src)
    elif it['kind'] in ('pe_premium','peg'):
        pe=[s for s in src if s['field']=='pe_ttm'][0]; pe['value']=round(pe['value']*1.2,4)
        g=gold_of(it['kind'],src)
    else:
        continue   # dupont 题面内嵌数值：不扰动（避免题面-证据矛盾）
    cor.append({"id":it['id']+"_c","kind":it['kind'],"code":it['code'],"date":it['date'],
                "question":it['question'],"gold":g,"sources":src,"old_gold":it['gold']})
(TMP/'_prog_eval100_corrupt.jsonl').write_text("\n".join(json.dumps(x,ensure_ascii=False) for x in cor)+"\n",encoding='utf-8')
(TMP/'_prog_eval100_rebind.jsonl').write_text("\n".join(json.dumps(x,ensure_ascii=False) for x in reb)+"\n",encoding='utf-8')
print('corrupt',len(cor),'rebind',len(reb))
