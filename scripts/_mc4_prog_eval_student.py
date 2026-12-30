# -*- coding: utf-8 -*-
"""学生程序执行评测：给 (问题, rows) → 学生输出 solve 程序 → 沙箱执行 → 与金标比。
三面：clean（原题）/ rebind（代码改名，金标不变）/ corrupt（目标行缩放，金标同步重算）。
"""
from __future__ import annotations
import argparse,json,pathlib,sys,time
HERE=pathlib.Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
from _mc4_prog_common import build_user,extract_prog,raw_system
from _mc4_prog_gate import dx,_close
SNAP=r"D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/a09a35458c702b33eeacc393d103063234e8bc28"

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--adapter',default='')
    ap.add_argument('--tasks',default='logs/tmp/_mc4/_progeval100.jsonl')
    ap.add_argument('--faces',default='clean,rebind')
    ap.add_argument('--max-new',type=int,default=320)
    ap.add_argument('--limit',type=int,default=0)
    ap.add_argument('--out',default='logs/tmp/_mc4/_prog_eval_student.jsonl')
    ap.add_argument('--prompt-format',choices=['new','v9'],default='new',help='v9=按 v9 训练语料的字面 \\n\\n 提示与旧 system')
    a=ap.parse_args()
    import torch
    from transformers import AutoTokenizer,BitsAndBytesConfig,AutoModelForCausalLM
    items=[json.loads(l) for l in pathlib.Path(a.tasks).read_text(encoding='utf-8').splitlines() if l.strip()]
    if a.limit: items=items[:a.limit]
    faces=[f for f in a.faces.split(',') if f]
    T0=time.time()
    tok=AutoTokenizer.from_pretrained(SNAP)
    if tok.pad_token is None: tok.pad_token=tok.eos_token
    model=AutoModelForCausalLM.from_pretrained(SNAP,device_map={"":0},
        quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.bfloat16,bnb_4bit_use_double_quant=True))
    if a.adapter:
        from peft import PeftModel
        model=PeftModel.from_pretrained(model,a.adapter)
    model.eval()
    if a.prompt_format=='v9':
        sysm=("只输出一个可执行的 Python 函数 solve(rows)，不要 Markdown、不要解释；"
              "禁止 import、open、exec、eval、os、sys、subprocess、socket，只允许 math 与纯计算。")
        def _user(q,rows): return f"问题：{q}\\n\\nrows：\n"+json.dumps(rows,ensure_ascii=False)
    else:
        sysm=raw_system()
        def _user(q,rows): return build_user(q,rows)
    out=pathlib.Path(a.out); acc={f:[0,0] for f in faces}; acck={}
    with torch.no_grad():
        for it in items:
            rec={"id":it['id'],"kind":it['kind'],"faces":{}}
            for f in faces:
                q={'clean':it['question'],'rebind':it['question_rebind'],'corrupt':it['question_corrupt'],'date':it['question_date']}[f]
                rows={'clean':it['sources'],'rebind':it['rows_rebind'],'corrupt':it['rows_corrupt'],'date':it['rows_date']}[f]
                gold={'clean':it['gold'],'rebind':it['gold_rebind'],'corrupt':it['gold_corrupt'],'date':it['gold_date']}[f]
                msgs=[{"role":"system","content":sysm},{"role":"user","content":_user(q,rows)}]
                text=tok.apply_chat_template(msgs,tokenize=False,add_generation_prompt=True)
                ids=tok(text,return_tensors="pt",truncation=True,max_length=1800).to(model.device)
                g=model.generate(**ids,max_new_tokens=a.max_new,do_sample=False,pad_token_id=tok.pad_token_id)
                gen=tok.decode(g[0][ids["input_ids"].shape[1]:],skip_special_tokens=True)
                prog=extract_prog(gen)
                v,err=dx.run_prog(prog,rows) if prog else (None,'empty')
                ok = v is not None and gold is not None and _close(v,gold)
                rec["faces"][f]={"ok":ok,"value":v,"gold":gold,"err":err,"raw":gen[:300],"prog":prog[:800]}
                acc[f][0]+=bool(ok); acc[f][1]+=1
                k=(it['kind'],f); acck.setdefault(k,[0,0]); acck[k][0]+=bool(ok); acck[k][1]+=1
            with out.open('a',encoding='utf-8') as fh: fh.write(json.dumps(rec,ensure_ascii=False)+'\n')
            print(rec['id'],it['kind'],{f:rec['faces'][f]['ok'] for f in faces},f"{time.time()-T0:.0f}s",flush=True)
    print("SUMMARY",json.dumps({"adapter":a.adapter or "base","faces":{f:{"ok":v[0],"n":v[1],"acc":round(v[0]/max(1,v[1]),4)} for f,v in acc.items()},
        "by_kind":{f"{k[0]}:{k[1]}":round(v[0]/max(1,v[1]),3) for k,v in sorted(acck.items())},"secs":round(time.time()-T0)}))
    return 0
if __name__=='__main__': raise SystemExit(main())
