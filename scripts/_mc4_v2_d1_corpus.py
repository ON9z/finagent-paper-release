# -*- coding: utf-8 -*-
"""D1 蒸馏语料构建（v2 全维度 13 维模板）：把 i问财/DeepSeek 老师的 JSON 答案拆成
「题面 + 只输出某维度 JSON / weights 对」的 step-level 样本（advisor: D1 只蒸 S5–S7 的指标→分数→权重映射）。
- 系统提示 = 行为门评测用的同一句（train/eval 同题面）。
- 逐样本用 tokenizer 实测长度；超过 seq 的样本丢弃并计数（⛔ 不截断答案）。
- 输出：<out>/raw.jsonl（mc4_qlora_train.py --raw-corpus --target-raw 直接可读）
用法：
  python -X utf8 scripts/_mc4_v2_d1_corpus.py --out logs/tmp/_mc4/v2_d1_raw --seq 1792
"""
from __future__ import annotations
import argparse,json,pathlib,re,time
HERE=pathlib.Path(__file__).resolve().parent
TMP=pathlib.Path('logs/tmp/_mc4')
SNAP=r"D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/a09a35458c702b33eeacc393d103063234e8bc28"
SYS="你是金融分析助手。按用户要求输出。"

def parse_json(ans):
    if not ans: return None
    m=re.search(r'\{',ans)
    if not m: return None
    dec=json.JSONDecoder()
    try:
        j,_=dec.raw_decode(ans[m.start():])
        return j if isinstance(j,dict) else None
    except Exception: return None

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--src',default=str(TMP/'_v2_teacher_clean.jsonl'))
    ap.add_argument('--out',default=str(TMP/'v2_d1_raw')); ap.add_argument('--seq',type=int,default=1792)
    ap.add_argument('--max-records',type=int,default=0); ap.add_argument('--kinds',default='memo')
    ap.add_argument('--include-ineligible',action='store_true',help='默认只用 cleaner eligible_for_D1=True 的记录')
    ap.add_argument('--split',default='train',help='只取 split manifest 中该 split 的记录（默认 train）')
    ap.add_argument('--allow-non-train',action='store_true')
    a=ap.parse_args()
    split_man={}
    smp=TMP/'_v2_split_manifest.json'
    if smp.exists():
        split_man=json.loads(smp.read_text(encoding='utf-8')).get('records',{})
    from _mc4_select_teacher_rich import DIMS
    from transformers import AutoTokenizer
    tok=AutoTokenizer.from_pretrained(SNAP)
    def nt(s): return len(tok(s,add_special_tokens=False).input_ids)
    seen={}
    raw_rows=[json.loads(l) for l in pathlib.Path(a.src).read_text(encoding='utf-8').splitlines() if l.strip()]
    if raw_rows and 'status' in raw_rows[0]:
        # 清洗后文件：只用 eligible（或显式 include）
        for r in raw_rows:
            if not a.include_ineligible and not r.get('eligible_for_D1'): continue
            if not a.include_ineligible and r.get('pool') not in ('sft',): continue
            if r.get('kind') not in a.kinds.split(','): continue
            if '资金流数据缺失' in (r.get('prompt') or ''): continue
            if split_man and not a.allow_non_train:
                sp=(split_man.get(r['id']) or {}).get('split')
                if sp!=a.split: continue
            j=r.get('clean')
            if not isinstance(j,dict): continue
            seen[r['id']]=({"id":r['id'],"date":r.get('date'),"horizon":r.get('horizon'),"kind":r.get('kind'),"prompt":r.get('prompt')},j)
    else:
        for l in raw_rows:
            r=l
            if r.get('err') is not None or not r.get('ans'): continue
            if r.get('kind') not in a.kinds.split(','): continue
            if r['id'] in seen: continue
            j=parse_json(r['ans'])
            if not j or not isinstance(j.get('dims'),dict): continue
            seen[r['id']]=(r,j)
    ids=sorted(seen)
    if a.max_records: ids=ids[:a.max_records]
    out=pathlib.Path(a.out); out.mkdir(parents=True,exist_ok=True)
    from collections import Counter
    rows=[]; dropped=0; dbd=Counter()
    stats={'records':len(ids),'dims_ok':0,'dim_samples':0,'w_samples':0,'dropped_oversize':0,'tok_min':10**9,'tok_max':0}
    for rid in ids:
        r,j=seen[rid]
        stats['dims_ok']+=1
        base_prompt=r['prompt']
        dims=j['dims']
        for d in DIMS:
            if d not in dims: continue
            p=base_prompt+f"\n\n【只输出 dims 中「{d}」这一项的 JSON 对象，不要其它文字】"
            t=json.dumps(dims[d],ensure_ascii=False)
            lt=nt(p)+nt(t)+nt(SYS)+20
            if lt>a.seq: stats['dropped_oversize']+=1; dbd['dim_'+str(seen[rid][0].get('horizon'))]+=1; continue
            rows.append({"id":f"{rid}__dim__{d}","system":SYS,"prompt":p,"target":t})
            stats['dim_samples']+=1; stats['tok_min']=min(stats['tok_min'],lt); stats['tok_max']=max(stats['tok_max'],lt)
        if isinstance(j.get('weights'),dict) and isinstance(j.get('prior_weight'),dict):
            p=base_prompt+"\n\n【只输出 weights 与 prior_weight 两个对象（JSON）：{\"weights\":...,\"prior_weight\":...}】"
            t=json.dumps({"weights":j['weights'],"prior_weight":j['prior_weight']},ensure_ascii=False)
            lt=nt(p)+nt(t)+nt(SYS)+20
            if lt>a.seq: stats['dropped_oversize']+=1; dbd['w_'+str(r.get('horizon'))]+=1
            else:
                rows.append({"id":f"{rid}__weights","system":SYS,"prompt":p,"target":t})
                stats['w_samples']+=1; stats['tok_min']=min(stats['tok_min'],lt); stats['tok_max']=max(stats['tok_max'],lt)
    (out/'raw.jsonl').write_text("\n".join(json.dumps(x,ensure_ascii=False) for x in rows)+"\n",encoding='utf-8')
    stats['total_samples']=len(rows); stats['seq']=a.seq; stats['ts']=time.strftime('%Y-%m-%dT%H:%M:%S')
    stats['split_filter']=a.split
    stats['dist_records_horizon']={str(seen[i][0].get('horizon')):sum(1 for x in rows if x['id'].startswith(i+'__')) for i in ids}
    stats['dropped_by_kind']=dict(dbd)
    (out/'BUILD_STATS.json').write_text(json.dumps(stats,ensure_ascii=False,indent=1),encoding='utf-8')
    import hashlib
    man={"ts":stats['ts'],"src":str(a.src),"out":str(a.out),"seq":a.seq,"system":SYS,
         "system_sha1":hashlib.sha1(SYS.encode('utf-8')).hexdigest()[:12],"raw_sha256":hashlib.sha256((out/'raw.jsonl').read_bytes()).hexdigest()[:16],
         "sample_ids":[x['id'] for x in rows],"stats":stats,
         "rule_version":"d1_build_v2_20261215"}
    (TMP/'_v2_d1_manifest.json').write_text(json.dumps(man,ensure_ascii=False,indent=1),encoding='utf-8')
    print('D1_BUILD',json.dumps(stats,ensure_ascii=False))
    return 0
if __name__=='__main__': raise SystemExit(main())
