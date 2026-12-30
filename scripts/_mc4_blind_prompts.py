# -*- coding: utf-8 -*-
"""盲测题面集（计划 v58 S0/S6）：新日期 × 新股票 × 改写题面，与训练题面/日期/股票零重叠。
产出：`_v2_blind_prompts.jsonl`（id,prompt,date,horizon,kind,stock,name）+ `_v2_blind_manifest.json`（冻结 hash）
用法：python -X utf8 scripts/_mc4_blind_prompts.py
"""
from __future__ import annotations
import argparse,hashlib,json,pathlib,sys,time
HERE=pathlib.Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
import _mc4_select_teacher_rich as R
TMP=pathlib.Path('logs/tmp/_mc4')
OUT=TMP/'_v2_blind_prompts.jsonl'; MAN=TMP/'_v2_blind_manifest.json'

PAIRS=[("2024-07-15","601899","紫金矿业"),("2024-10-15","000858","五粮液"),
       ("2025-05-15","002415","海康威视"),("2025-09-15","600276","恒瑞医药")]

def retail_paraphrase(name,code,date,hd=20):
    return (f"现在是 {date} 收盘之后。我只想知道：{name}（股票代码{code}）接下来 {hd} 个交易日值不值得买？"
            f"请只用 {date} 收盘前能看到的信息，绝不能看这天之后的数据。"
            "请把你会考虑的所有方面都说清楚（每条给依据和数据日期、权重%、先验权重%、分数1-5、反方证据、缺什么数据、置信度），"
            "并把完整思考过程按 S1…S11 写进 cot，最后给结论（买/不买/无合格标的）；不知道就写 unknown；只输出一个 JSON。")

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--out',default=str(OUT))
    a=ap.parse_args()
    items=[]
    for i,(d,code,name) in enumerate(PAIRS):
        items.append({"id":f"blind_retail_single_{i}","date":d,"horizon":20,"kind":"blind_retail_single","stock":code,"name":name,
                      "prompt":R.prompt_retail_single(name,code,d,20)})
        items.append({"id":f"blind_pro_json_{i}","date":d,"horizon":20,"kind":"blind_pro_json","stock":code,"name":name,
                      "prompt":R.prompt_pro_json(d,20,scope=f"{name}（{code}）")})
        items.append({"id":f"blind_retail_para_{i}","date":d,"horizon":20,"kind":"blind_retail_para","stock":code,"name":name,
                      "prompt":retail_paraphrase(name,code,d,20)})
    with open(a.out,'w',encoding='utf-8') as f:
        for it in items: f.write(json.dumps(it,ensure_ascii=False)+"\n")
    # 与已有 v2 题面重叠检查（按 sha1 + 5-gram Jaccard）
    import re
    from _mc4_split_manifest import shingles, jaccard, norm_prompt
    v2=[]
    p2=TMP/'_rich_teacher_out_v2.jsonl'
    if p2.exists():
        for l in p2.read_text(encoding='utf-8').splitlines():
            if l.strip():
                r=json.loads(l)
                if r.get('err') is None and r.get('ans'): v2.append(norm_prompt(r.get('prompt')))
    v2sha={hashlib.sha1(x.encode('utf-8')).hexdigest()[:16] for x in v2}
    v2sh=[shingles(x) for x in v2]
    sha_hit=0; maxj=0.0; maxj_id=None
    for it in items:
        p=norm_prompt(it['prompt']); it['prompt_sha1']=hashlib.sha1(p.encode('utf-8')).hexdigest()[:16]
        it['prompt_sha1']=it['prompt_sha1']  # fill later
    for it in items:
        if it['prompt_sha1'] in v2sha: sha_hit+=1
        sh=shingles(norm_prompt(it['prompt']))
        for j,sh2 in enumerate(v2sh):
            vv=jaccard(sh,sh2)
            if vv>maxj: maxj=vv; maxj_id=it['id']
    man={"ts":time.strftime('%Y-%m-%dT%H:%M:%S'),"n":len(items),
         "ids":[it['id'] for it in items],
         "prompt_sha1":{it['id']:it['prompt_sha1'] for it in items},
         "sha_hit_vs_v2_train_prompts":sha_hit,"max_jaccard_vs_v2_prompts":round(maxj,3),"max_jaccard_id":maxj_id,
         "dates":[p[0] for p in PAIRS],"stocks":[p[1] for p in PAIRS],"frozen":True}
    pathlib.Path(MAN).write_text(json.dumps(man,ensure_ascii=False,indent=1),encoding='utf-8')
    print('BLIND_BUILT',len(items),'sha_hit',sha_hit,'max_jaccard',round(maxj,3),maxj_id)
    return 0
if __name__=='__main__': raise SystemExit(main())
