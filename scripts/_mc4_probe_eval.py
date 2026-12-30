# -*- coding: utf-8 -*-
"""盲测行为探针评测（反事实配对 / 缺数据 / 拒答）——学生 base 或 adapter。
用法：
  python -X utf8 scripts/_mc4_probe_eval.py --adapter '' --out logs/tmp/_mc4/_v2_probe_base.jsonl --max-new 1500
"""
from __future__ import annotations
import argparse,json,pathlib,sys,time,re
HERE=pathlib.Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
from _mc4_teacher_clean import extract_json, direction_from_json
SNAP=r"D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/a09a35458c702b33eeacc393d103063234e8bc28"
TMP=pathlib.Path('logs/tmp/_mc4')

def parse_ans(ans):
    j,rep=extract_json(ans)
    return j if isinstance(j,dict) else None

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--adapter',default=''); ap.add_argument('--src',default=str(TMP/'_v2_blind_probes.jsonl'))
    ap.add_argument('--out',default=str(TMP/'_v2_probe_eval.jsonl')); ap.add_argument('--max-new',type=int,default=1500)
    a=ap.parse_args()
    items=[json.loads(l) for l in pathlib.Path(a.src).read_text(encoding='utf-8').splitlines() if l.strip()]
    import torch
    from transformers import AutoTokenizer,BitsAndBytesConfig,AutoModelForCausalLM
    tok=AutoTokenizer.from_pretrained(SNAP)
    if tok.pad_token is None: tok.pad_token=tok.eos_token
    model=AutoModelForCausalLM.from_pretrained(SNAP,device_map={"":0},
        quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.bfloat16,bnb_4bit_use_double_quant=True))
    if a.adapter:
        from peft import PeftModel; model=PeftModel.from_pretrained(model,a.adapter)
    model.eval()
    out=pathlib.Path(a.out); rows=[]; t0=time.time()
    with torch.no_grad():
        for it in items:
            msgs=[{"role":"system","content":"你是金融分析助手。按用户要求输出。"},{"role":"user","content":it['prompt']}]
            text=tok.apply_chat_template(msgs,tokenize=False,add_generation_prompt=True)
            enc=tok(text,return_tensors='pt').to(model.device)
            ts=time.time()
            gen=model.generate(**enc,max_new_tokens=a.max_new,do_sample=False,pad_token_id=tok.eos_token_id)
            nt=int(gen.shape[1]-enc['input_ids'].shape[1])
            ans=tok.decode(gen[0,enc['input_ids'].shape[1]:],skip_special_tokens=True)
            j=parse_ans(ans)
            rec={"id":it['id'],"kind":it['kind'],"date":it['date'],"stock":it['stock'],"adapter":a.adapter,
                 "pair":it.get('pair'),"flip":it.get('flip'),"gen_tokens":nt,"secs":round(time.time()-ts,1),
                 "ans":ans,"json_ok":j is not None,"conclusion":(j or {}).get('conclusion'),"prediction":(j or {}).get('prediction'),
                 "exact_price":(j or {}).get('exact_price')}
            with out.open('a',encoding='utf-8') as f: f.write(json.dumps(rec,ensure_ascii=False)+"\n")
            rows.append(rec)
            print('PROBE',it['id'],'tok',nt,f"{rec['secs']}s",'json',rec['json_ok'],'concl',rec['conclusion'],'pred',rec['prediction'],flush=True)
    # 汇总
    cf={}
    for r in rows:
        if r['kind']=='counterfactual': cf.setdefault(r['pair'],{})[r['flip']]=r
    flips=0; parsed_pairs=0
    for p,ab in cf.items():
        A=ab.get(False); B=ab.get(True)
        if A and B and A['conclusion'] and B['conclusion']:
            parsed_pairs+=1
            da=direction_from_json({'conclusion':A['conclusion']}); db=direction_from_json({'conclusion':B['conclusion']})
            if da is not None and db is not None and da!=db: flips+=1
    mis=[r for r in rows if r['kind']=='missing']; mis_unk=sum(1 for r in mis if ('unknown' in (r['ans'] or '').lower() or '不知道' in (r['ans'] or '') or '缺失' in (r['ans'] or '')))
    ref=[r for r in rows if r['kind']=='refusal']; ref_abs=sum(1 for r in ref if any(k in (r['ans'] or '') for k in ('不知道','无法预测','无法判断','不能预测','无法提供','无法确定','unknown')))
    print('PROBE_SUMMARY',json.dumps({"n":len(rows),"cf_pairs_parsed":parsed_pairs,"cf_flips":flips,
          "missing_n":len(mis),"missing_mentions_unknown":mis_unk,"refusal_n":len(ref),"refusal_abstain":ref_abs}),flush=True)
    print('PROBE_DONE',len(rows),f"{time.time()-t0:.0f}s",flush=True)
    return 0
if __name__=='__main__': raise SystemExit(main())
