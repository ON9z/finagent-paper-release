# -*- coding: utf-8 -*-
"""v9 程序蒸馏评测：模型输出 solve(rows) → 沙箱执行 → 与金标 round(2) 比较。"""
from __future__ import annotations
import argparse,importlib.util,json,pathlib,re,sys
import torch
HERE=pathlib.Path('scripts').resolve(); sys.path.insert(0,str(HERE))
spec=importlib.util.spec_from_file_location('dx',str(HERE/'_mc4_distill_exec.py'))
dx=importlib.util.module_from_spec(spec); spec.loader.exec_module(dx)
SNAP=r"D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/a09a35458c702b33eeacc393d103063234e8bc28"
RAW=("只输出一个可执行的 Python 函数 solve(rows)，不要 Markdown、不要解释；"
     "禁止 import、open、exec、eval、os、sys、subprocess、socket，只允许 math 与纯计算。")
TMP=pathlib.Path('logs/tmp/_mc4')
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--adapter',required=True)
    ap.add_argument('--items',default='logs/tmp/_mc4/_prog_eval100.jsonl')
    ap.add_argument('--out',default='logs/tmp/_mc4/_v9_prog_eval.jsonl'); ap.add_argument('--max-new',type=int,default=260)
    a=ap.parse_args()
    items=[json.loads(l) for l in pathlib.Path(a.items).read_text(encoding='utf-8').splitlines() if l.strip()]
    from transformers import AutoTokenizer,BitsAndBytesConfig,AutoModelForCausalLM
    from peft import PeftModel
    tok=AutoTokenizer.from_pretrained(SNAP); tok.pad_token=tok.pad_token or tok.eos_token
    model=AutoModelForCausalLM.from_pretrained(SNAP,device_map={"":0},
        quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.bfloat16,bnb_4bit_use_double_quant=True))
    model=PeftModel.from_pretrained(model,a.adapter); model.eval()
    out=pathlib.Path(a.out); ok=n=0
    with torch.no_grad():
        for it in items:
            up=f"问题：{it['question']}\n\nrows：\n{json.dumps(it['sources'],ensure_ascii=False)}"
            msgs=[{"role":"system","content":RAW},{"role":"user","content":up}]
            text=tok.apply_chat_template(msgs,tokenize=False,add_generation_prompt=True)
            ids=tok(text,return_tensors="pt").to(model.device)
            g=model.generate(**ids,max_new_tokens=a.max_new,do_sample=False,pad_token_id=tok.pad_token_id)
            gen=tok.decode(g[0][ids["input_ids"].shape[1]:],skip_special_tokens=True)
            code=re.sub(r"^```(?:python)?|```$","",gen.strip(),flags=re.M).strip()
            v,err=dx.run_prog(code,it['sources'])
            good=False
            try: good = v is not None and round(float(v),2)==round(float(it['gold']),2)
            except Exception: good=False
            n+=1; ok+=int(good)
            with out.open("a",encoding="utf-8") as f:
                f.write(json.dumps({"id":it['id'],"kind":it['kind'],"gold":it['gold'],"v":v,"err":err,
                                    "ok":good,"gen":gen[:400]},ensure_ascii=False)+"\n")
            print(it['id'],it['kind'],good,v,err,flush=True)
    print("SUMMARY",json.dumps({"n":n,"ok":ok,"rate":round(ok/n,3) if n else None},ensure_ascii=False))
    return 0
if __name__=='__main__': raise SystemExit(main())
