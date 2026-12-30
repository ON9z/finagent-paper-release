# -*- coding: utf-8 -*-
"""蒸馏 A/B 语料：同一 164 种子，A=执行验证过滤后的程序；B=不过滤（原始第一候选）。"""
from __future__ import annotations
import json,pathlib,re
TMP=pathlib.Path('logs/tmp/_mc4')
ver={json.loads(l)['id']:json.loads(l) for l in (TMP/'_distill_verified.jsonl').read_text(encoding='utf-8').splitlines()}
seeds={json.loads(l)['id']:json.loads(l) for l in (TMP/'_distill_seeds200.jsonl').read_text(encoding='utf-8').splitlines()}
raw={json.loads(l)['id']:json.loads(l) for l in (TMP/'_distill_gen.jsonl').read_text(encoding='utf-8').splitlines()}
def prompt(s): return f"问题：{s['question']}\\n\\nrows：\n{json.dumps(s['sources'],ensure_ascii=False)}"
A=[]; B=[]
for i,v in ver.items():
    if v.get('abstain') or not v.get('program'): continue
    s=seeds.get(i); g=raw.get(i)
    if not s or not g: continue
    m=re.search(r"\[.*\]",g.get('raw') or "",re.S); cands=[]
    if m:
        try: cands=json.loads(m.group(0))
        except Exception: cands=[]
    first=next((c.get('program') for c in cands if isinstance(c,dict) and c.get('program')),None)
    if not first: continue
    A.append({"id":i,"prompt":prompt(s),"target":v['program']})
    B.append({"id":i+"_u","prompt":prompt(s),"target":first})
for name,rows in (("v9_ab_filtered",A),("v9_ab_unfiltered",B)):
    d=TMP/name; d.mkdir(exist_ok=True)
    (d/'raw.jsonl').write_text("\n".join(json.dumps(x,ensure_ascii=False) for x in rows)+"\n",encoding='utf-8')
    print(name,len(rows))
print('identical programs in A/B:',sum(1 for a,b in zip(A,B) if a['target']==b['target']))
