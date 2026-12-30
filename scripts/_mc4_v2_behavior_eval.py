# -*- coding: utf-8 -*-
"""学生行为门（Axis2）评测：用 v2 全维度模板（13 维 + weights + evidence + counter_evidence + data_quality）的题目
测学生（base 或 adapter）输出是否满足行为要求（json_ok / 13 维 / 权重和 100 / 证据日期 / cot 步数）。
输入题目来自 `_rich_teacher_out_v2.jsonl`（teacher=iw 的 prompt，按 id 去重）。
用法：
  python -X utf8 scripts/_mc4_v2_behavior_eval.py --adapter '' --ids v2_retail_single_1,v2_pro_json_1 --max-new 1200 --out logs/tmp/_mc4/_v2_beh_base_smoke.jsonl
  python -X utf8 scripts/_mc4_v2_behavior_eval.py --adapter logs/tmp/_mc4/_adapter_v9 --ids ... --out ...
"""
from __future__ import annotations
import argparse,json,pathlib,sys,time
HERE=pathlib.Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
SNAP=r"D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/a09a35458c702b33eeacc393d103063234e8bc28"
TMP=pathlib.Path('logs/tmp/_mc4')
SRC=TMP/'_rich_teacher_out_v2.jsonl'

def load_items(src=None):
    p=pathlib.Path(src) if src else SRC
    seen={}
    for l in p.read_text(encoding='utf-8').splitlines():
        if not l.strip(): continue
        r=json.loads(l)
        if r.get('err') is not None: continue
        if 'prompt' not in r: continue
        if r.get('teacher') not in (None,'iw'): continue
        if 'ans' in r and not r.get('ans'): continue
        if r['id'] not in seen: seen[r['id']]=r
    return seen

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--adapter',default='')
    ap.add_argument('--ids',default='')
    ap.add_argument('--max-new',type=int,default=1200)
    ap.add_argument('--out',default=str(TMP/'_v2_beh_eval.jsonl'))
    ap.add_argument('--limit',type=int,default=0)
    ap.add_argument('--src',default='')
    a=ap.parse_args()
    from _mc4_select_teacher_rich import audit
    items=load_items(a.src or None)
    if a.ids:
        ids=[x.strip() for x in a.ids.split(',') if x.strip()]
    else:
        ids=sorted(items.keys())
    if a.limit: ids=ids[:a.limit]
    todo=[(i,items[i]) for i in ids if i in items]
    print('ITEMS',len(todo),flush=True)
    import torch
    from transformers import AutoTokenizer,BitsAndBytesConfig,AutoModelForCausalLM
    tok=AutoTokenizer.from_pretrained(SNAP)
    if tok.pad_token is None: tok.pad_token=tok.eos_token
    model=AutoModelForCausalLM.from_pretrained(SNAP,device_map={"":0},
        quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.bfloat16,bnb_4bit_use_double_quant=True))
    if a.adapter:
        from peft import PeftModel
        model=PeftModel.from_pretrained(model,a.adapter)
    model.eval()
    out=pathlib.Path(a.out); t0=time.time(); rows=[]
    with torch.no_grad():
        for iid,it in todo:
            msgs=[{"role":"system","content":"你是金融分析助手。按用户要求输出。"},
                  {"role":"user","content":it['prompt']}]
            text=tok.apply_chat_template(msgs,tokenize=False,add_generation_prompt=True)
            enc=tok(text,return_tensors='pt').to(model.device)
            ts=time.time()
            gen=model.generate(**enc,max_new_tokens=a.max_new,do_sample=False,pad_token_id=tok.eos_token_id)
            ntoks=int(gen.shape[1]-enc['input_ids'].shape[1])
            ans=tok.decode(gen[0,enc['input_ids'].shape[1]:],skip_special_tokens=True)
            au=audit(ans,it.get('date') or '','memo')
            import hashlib as _hl
            rec={"id":iid,"adapter":a.adapter,"date":it.get('date'),"horizon":it.get('horizon'),"kind":it.get('kind'),
                 "prompt_len":len(it['prompt']),"prompt_sha1":_hl.sha1(str(it['prompt']).encode('utf-8')).hexdigest()[:16],
                 "gen_tokens":ntoks,"hit_max_new":bool(ntoks>=a.max_new),"max_new":a.max_new,
                 "loader":{"quant":"4bit NF4 double_quant","compute_dtype":"bfloat16","do_sample":False,
                           "adapter":a.adapter,"seed":"deterministic_greedy"},
                 "secs":round(time.time()-ts,1),
                 "ans":ans,"audit":au,"total_secs":round(time.time()-t0,1)}
            with out.open('a',encoding='utf-8') as f: f.write(json.dumps(rec,ensure_ascii=False)+"\n")
            rows.append(rec)
            print('BEH',iid,'gen_tok',ntoks,'hit_max',rec['hit_max_new'],f"{rec['secs']}s",'json',au.get('json_ok'),'wsum',au.get('weights_sum'),
                  'dims',au.get('n_dims'),'fields',au.get('fields_ok'),'steps',au.get('cot_steps'),'len',len(ans),flush=True)
    for k in ('json_ok','weights_ok','dims_keys_match','fields_ok','score_range_ok','delta_ok'):
        n=sum(1 for r in rows if r['audit'].get(k))
        print(f'BEH_SUMMARY {k} {n}/{len(rows)}',flush=True)
    n_hit=sum(1 for r in rows if r.get('hit_max_new'))
    print(f'BEH_SUMMARY hit_max_new {n_hit}/{len(rows)}',flush=True)
    print('BEH_DONE',len(rows),f"{time.time()-t0:.0f}s",flush=True)
    return 0
if __name__=='__main__': raise SystemExit(main())
