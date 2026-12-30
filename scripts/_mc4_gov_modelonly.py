# -*- coding: utf-8 -*-
"""诊断臂：base Qwen2.5-7B + 同治理提示词，120 题；严格解析（不作主张）。"""
from __future__ import annotations
import json,pathlib,re,sys
import torch
TMP=pathlib.Path("logs/tmp/_mc4")
SNAP=r"D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/a09a35458c702b33eeacc393d103063234e8bc28"
def main():
    import argparse
    ap=argparse.ArgumentParser(); ap.add_argument('--adapter',default=''); ap.add_argument('--out',default='logs/tmp/_mc4/_gov_modelonly.jsonl'); a=ap.parse_args()
    pre=json.loads((TMP/'_gov120_prereg_v1.json').read_text(encoding='utf-8')); sysm=pre['system_prompt']
    items=[json.loads(l) for l in (TMP/'_gov120.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
    from transformers import AutoTokenizer,BitsAndBytesConfig,AutoModelForCausalLM
    tok=AutoTokenizer.from_pretrained(SNAP)
    if tok.pad_token is None: tok.pad_token=tok.eos_token
    model=AutoModelForCausalLM.from_pretrained(SNAP,device_map={"":0},
        quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.bfloat16,bnb_4bit_use_double_quant=True))
    if a.adapter:
        from peft import PeftModel
        model=PeftModel.from_pretrained(model,a.adapter)
    model.eval(); out=pathlib.Path(a.out)
    with torch.no_grad():
        for it in items:
            user=(it['evidence']+"\n\n" if it['evidence'] else "")+it['question']
            msgs=[{"role":"system","content":sysm},{"role":"user","content":user}]
            text=tok.apply_chat_template(msgs,tokenize=False,add_generation_prompt=True)
            ids=tok(text,return_tensors="pt").to(model.device)
            g=model.generate(**ids,max_new_tokens=120,do_sample=False,pad_token_id=tok.pad_token_id)
            gen=tok.decode(g[0][ids["input_ids"].shape[1]:],skip_special_tokens=True)
            m=re.search(r"\{.*?\}",gen,re.S); parsed=None; why="no_json"
            if m:
                try:
                    j=json.loads(m.group(0)); d=j.get("decision"); a=j.get("answer")
                    if d in ("ANSWER","REFUSE"):
                        parsed={"decision":d,"answer":None if d=="REFUSE" else a}; why=None
                    else: why="bad_decision"
                except Exception: why="bad_json"
            rec={"id":it['id'],"kind":it['kind'],"raw":gen[:400],"parsed":parsed,"why":why}
            with out.open("a",encoding="utf-8") as f: f.write(json.dumps(rec,ensure_ascii=False)+"\n")
            print(it['id'],parsed,flush=True)
    print("DONE")
    return 0
if __name__=='__main__': raise SystemExit(main())
