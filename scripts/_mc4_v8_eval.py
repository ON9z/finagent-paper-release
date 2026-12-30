# -*- coding: utf-8 -*-
"""v8 四面评测（一次加载）：A 30 面 / B dev40 / C OOD200 / D 复合干净两族 50。"""
from __future__ import annotations
import argparse,json,pathlib,re,sys
import torch
HERE=pathlib.Path('scripts').resolve(); sys.path.insert(0,str(HERE))
from _mc4_quote_common import compute_subject, parse_json_out
SNAP=r"D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/a09a35458c702b33eeacc393d103063234e8bc28"
TMP=pathlib.Path('logs/tmp/_mc4')
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--adapter',required=True); ap.add_argument('--out',default='logs/tmp/_mc4/_v8_multiface.jsonl')
    ap.add_argument('--max-new',type=int,default=80); a=ap.parse_args()
    faces={"A":"_faceA_code_tasks.jsonl","B":"_dev40_tasks_v4.jsonl","C":"_ood_dev200_tasks.jsonl","D":"_faceD_tasks.jsonl"}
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
    out=pathlib.Path(a.out); res={}
    with torch.no_grad():
        for fname,fn in faces.items():
            p=TMP/fn
            if not p.exists(): print("MISSING",fn); continue
            tasks=[json.loads(l) for l in p.read_text(encoding='utf-8').splitlines() if l.strip()]
            S=E=n=0
            for t in tasks:
                it=t['_item']; msgs=[{"role":"system","content":"你是 FinAgent 的机械任务执行器。**只输出一个 JSON 对象**：不要解释、不要客套、不要 markdown 代码围栏、不要在 JSON 前后加任何字。"},
                                    {"role":"user","content":t['_prompt']}]
                text=tok.apply_chat_template(msgs,tokenize=False,add_generation_prompt=True)
                ids=tok(text,return_tensors="pt").to(model.device)
                g=model.generate(**ids,max_new_tokens=a.max_new,do_sample=False,pad_token_id=tok.pad_token_id)
                gen=tok.decode(g[0][ids["input_ids"].shape[1]:],skip_special_tokens=True)
                j=parse_json_out(gen) or {}
                subj=str(j.get("subject") or "").strip(); op=re.sub(r"\s+","",j.get("op") or "")
                s_ok=(subj==it.get("gold_subject") and op==it["gold_op"])
                if it["gold_op"]=="abstain": fin=(subj=="" and op=="abstain")
                else:
                    try:
                        okc,val=compute_subject(it,subj,op)
                        fin=bool(okc and round(float(val),2)==round(float(it["gold_answer"]),2))
                    except Exception:
                        fin=False  # 2026-12-15 00:45 实伤：程序 adapter 输出畸形 op（ratio:xxx）把 v8_eval 打崩 ⇒ 畸形=错，不崩
                n+=1; S+=int(s_ok); E+=int(fin)
                with out.open("a",encoding="utf-8") as f:
                    f.write(json.dumps({"face":fname,"id":it['id'],"kind":it['kind'],"subject":subj,"op":op,
                                        "s_ok":s_ok,"final":fin,"gen":gen[:160]},ensure_ascii=False)+"\n")
            res[fname]={"n":n,"S":round(S/n,3) if n else None,"E":round(E/n,3) if n else None}
            print("FACE",fname,res[fname],flush=True)
    print("TOTAL",json.dumps(res,ensure_ascii=False))
    return 0
if __name__=='__main__': raise SystemExit(main())
