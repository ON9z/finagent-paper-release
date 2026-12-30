# -*- coding: utf-8 -*-
"""选股面学生评测：--adapter ''（base）或 adapter 路径；50 题；输出 jsonl + SUMMARY。"""
from __future__ import annotations
import argparse,json,pathlib,sys,time
HERE=pathlib.Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
from _mc4_select_common import SYS,build_user,parse_picks,score
SNAP=r"D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/a09a35458c702b33eeacc393d103063234e8bc28"
TMP=pathlib.Path('logs/tmp/_mc4')
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--adapter',default=''); ap.add_argument('--out',default='logs/tmp/_mc4/_select_eval.jsonl')
    ap.add_argument('--max-new',type=int,default=500); ap.add_argument('--limit',type=int,default=0)
    a=ap.parse_args()
    import torch
    from transformers import AutoTokenizer,BitsAndBytesConfig,AutoModelForCausalLM
    items=[json.loads(l) for l in (TMP/'_select50.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
    if a.limit: items=items[:a.limit]
    tok=AutoTokenizer.from_pretrained(SNAP)
    if tok.pad_token is None: tok.pad_token=tok.eos_token
    model=AutoModelForCausalLM.from_pretrained(SNAP,device_map={"":0},
        quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.bfloat16,bnb_4bit_use_double_quant=True))
    if a.adapter:
        from peft import PeftModel
        model=PeftModel.from_pretrained(model,a.adapter)
    model.eval(); out=pathlib.Path(a.out); t0=time.time()
    exc=[]; rics=[]
    with torch.no_grad():
        for it in items:
            msgs=[{"role":"system","content":SYS},{"role":"user","content":build_user(it)}]
            text=tok.apply_chat_template(msgs,tokenize=False,add_generation_prompt=True)
            ids=tok(text,return_tensors="pt").to(model.device)
            g=model.generate(**ids,max_new_tokens=a.max_new,do_sample=False,pad_token_id=tok.pad_token_id)
            gen=tok.decode(g[0][ids["input_ids"].shape[1]:],skip_special_tokens=True)
            codes={r['code'] for r in it['pool']}
            picks,why=parse_picks(gen,codes)
            sc=score(it,picks) if picks else {"ok":False}
            rec={"id":it['id'],"date":it['date'],"picks":picks,"parse_err":why,"score":sc,"raw":gen[:400]}
            if sc.get('ok'):
                exc.append(sc['excess'])
                if sc.get('rankic') is not None: rics.append(sc['rankic'])
            with out.open('a',encoding='utf-8') as f: f.write(json.dumps(rec,ensure_ascii=False)+"\n")
            print(it['id'],'ok' if sc.get('ok') else 'BAD',picks,sc.get('excess'),f"{time.time()-t0:.0f}s",flush=True)
    n=len(items); mean_exc=round(sum(exc)/len(exc),3) if exc else None
    mean_ric=round(sum(rics)/len(rics),3) if rics else None
    print("SUMMARY",json.dumps({"adapter":a.adapter or "base","n":n,"valid":len(exc),"mean_excess":mean_exc,"mean_rankic":mean_ric,"secs":round(time.time()-t0)}))
    return 0
if __name__=='__main__': raise SystemExit(main())
