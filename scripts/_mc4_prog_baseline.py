# -*- coding: utf-8 -*-
"""模板/表面基线：每族取训练金标中位数作为常数预测，在 fresh100 上的 exact。"""
from __future__ import annotations
import json,statistics,pathlib
TMP=pathlib.Path('logs/tmp/_mc4')
items=[json.loads(l) for l in (TMP/'_prog_eval100.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
bys={}
for it in items: bys.setdefault(it['kind'],[]).append(it['gold'])
med={k:statistics.median(v) for k,v in bys.items()}
ok=n=0
for it in items:
    n+=1; ok+=int(round(float(med[it['kind']]),2)==round(float(it['gold']),2))
print("BASELINE",json.dumps({"n":n,"ok":ok,"rate":round(ok/n,3),"medians":med},ensure_ascii=False))
