# -*- coding: utf-8 -*-
"""F1 vs 老师：同预算匹配对照（老师截断到学生同字符数；取更严=取更短）。层内配对 + CI。"""
from __future__ import annotations
import json,math,pathlib,re,statistics
TMP=pathlib.Path('logs/tmp/_mc4')
tasks={json.loads(l)['id']:json.loads(l) for l in (TMP/'mc4_p2_20261212/test/eval_tasks.jsonl').read_text(encoding='utf-8').splitlines()}
stu={json.loads(l)['id']:json.loads(l) for l in (TMP/'_eval_p2_f1.jsonl').read_text(encoding='utf-8').splitlines()[-31:]}
def facts(a,f):
    nums=[x for x in re.findall(r"\d+(?:\.\d+)?",f or "") if len(x)>=2][:6]
    return sum(1 for x in nums if x in (a or ""))
ds=[]; rows=[]
for i,t in tasks.items():
    s=stu[i]['gen']; ta=t['teacher_answer']
    k=min(len(s),len(ta))
    st=facts(s,t['facts']); tt=facts(ta[:k],t['facts']); tf=facts(ta,t['facts'])
    d=st-tt; ds.append(d)
    rows.append({"id":i,"fam":t['fam'],"len_s":len(s),"len_t":len(ta),"k":k,
                 "facts_s":st,"facts_t_trunc":tt,"facts_t_full":tf,"d":d})
n=len(ds); mu=sum(ds)/n; sd=statistics.stdev(ds) if n>1 else 0
se=sd/math.sqrt(n); ci=(mu-1.96*se,mu+1.96*se)
print("n",n,"mean_d(student - teacher_trunc)",round(mu,2),"CI95",[round(x,2) for x in ci],
      "| facts_s",round(sum(r['facts_s'] for r in rows)/n,2),
      "facts_t_trunc",round(sum(r['facts_t_trunc'] for r in rows)/n,2),
      "facts_t_full",round(sum(r['facts_t_full'] for r in rows)/n,2),
      "| len_s_med",sorted(r['len_s'] for r in rows)[n//2],
      "len_t_med",sorted(r['len_t'] for r in rows)[n//2])
import collections
by=collections.defaultdict(list)
for r in rows: by[r['fam']].append(r['d'])
print("by fam",{k:[len(v),round(sum(v)/len(v),2)] for k,v in sorted(by.items())})
(TMP/'_f1_matched.jsonl').write_text("\n".join(json.dumps(r,ensure_ascii=False) for r in rows)+"\n",encoding='utf-8')
