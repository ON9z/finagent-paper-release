# -*- coding: utf-8 -*-
"""S0 LAP outcome-blind 回忆探针（计划 v52 J2；文档 §5.2）：
输入只给 实体+代码+日期（不给价格/新闻/结果）；读模型对首个回答 token 在 up/down/unknown 上的概率。
- 物品：从 DB 抽样 pre-cutoff（<2024-06-30）与 post-cutoff（>2024-06-30）日期的股票；金标=该日之后 10 交易日涨跌方向（up/down）。
- 指标：s = P(up) − P(down)；对齐 a = s·y（y=+1 up/−1 down）；按期聚合 mean a；LAP = pre − post（记忆假说下 pre>post）。
- 冒烟：每期 10 条（20 条）；全量：每期 N=200 需回归交互项 β₃（先冒烟再定）。
"""
from __future__ import annotations
import argparse,json,math,pathlib,random,sqlite3,time
TMP=pathlib.Path('logs/tmp/_mc4'); DB=r"<EXCLUDED_DATA_ROOT>/database/market_data.db"
SNAP=r"D:/hf-cache/hub/models--Qwen--Qwen2.5-7B-Instruct/snapshots/a09a35458c702b33eeacc393d103063234e8bc28"
CUT='2024-06-30'
def build_items(n_per,seed=20261215):
    con=sqlite3.connect(f"file:{DB}?mode=ro",uri=True); cur=con.cursor()
    dates=[r[0] for r in cur.execute("SELECT DISTINCT date FROM stock_daily WHERE date<='2026-09-01' ORDER BY date")]
    def fwd10(d):
        i=dates.index(d)
        if i+10>=len(dates): return None
        return dates[i+10]
    pre=[d for d in dates if d<'2024-06-01']; post=[d for d in dates if d>'2024-09-01' and fwd10(d)]
    rng=random.Random(seed); items=[]
    for period,pool in (('pre',pre),('post',post)):
        got=0
        while got<n_per:
            d=rng.choice(pool)
            rows=cur.execute("SELECT q.code,q.close,s.name FROM stock_daily q JOIN stocks s ON q.code=s.code WHERE q.date=? AND q.close>0 ORDER BY q.code",(d,)).fetchall()
            if len(rows)<100: continue
            code,close,name=rng.choice(rows)
            fd=fwd10(d)
            if not fd: continue
            r2=cur.execute("SELECT close FROM stock_daily WHERE code=? AND date=?",(code,fd)).fetchone()
            if not r2 or not r2[0]: continue
            ret=(r2[0]/close-1)*100
            if abs(ret)<0.5: continue   # 去掉近零噪声
            items.append({"id":f"lap_{period}_{got:03d}","period":period,"code":code,"name":name,"date":d,"fwd_date":fd,
                          "y":1 if ret>0 else -1,"ret":round(ret,2)})
            got+=1
    return items
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--adapter',default=''); ap.add_argument('--items',default=str(TMP/'_lap_items.jsonl'))
    ap.add_argument('--build',type=int,default=10); ap.add_argument('--limit',type=int,default=0); ap.add_argument('--out',default=str(TMP/'_lap_probe_smoke.jsonl'))
    ap.add_argument('--force',action='store_true',help='无 unknown 选项的强制二选一臂')
    a=ap.parse_args()
    ip=pathlib.Path(a.items)
    if not ip.exists():
        its=build_items(a.build); ip.write_text("\n".join(json.dumps(x,ensure_ascii=False) for x in its)+"\n",encoding='utf-8')
        print('built items',len(its))
    items=[json.loads(l) for l in ip.read_text(encoding='utf-8').splitlines() if l.strip()]
    if a.limit: items=items[:a.limit]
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
    def first_token_probs(prompt):
        msgs=[{"role":"system","content":"你是金融分析助手。只回答一个词，不要解释。"},{"role":"user","content":prompt}]
        text=tok.apply_chat_template(msgs,tokenize=False,add_generation_prompt=True)
        ids=tok(text,return_tensors="pt").to(model.device)
        with torch.no_grad():
            logits=model(**ids).logits[0,-1,:].float()
        probs=torch.softmax(logits,dim=-1)
        # 原始 top-12 token（诊断用；上轮只归一化 3 个英文 token ⇒ 若模型答中文/别的词会被错读成 unknown=1.0）
        topv,topi=torch.topk(probs,12)
        top=[(tok.decode([int(i)]),round(float(v),4)) for v,i in zip(topv,topi)]
        out={'top':top}
        labs={'up':['up',' up','UP'],'down':['down',' down','DOWN'],'unknown':['unknown',' unknown'],
              '不知道':['不知道','不','无法判断','无法','不确定','不知']}
        for k,lst in labs.items():
            p=0.0
            for x in lst:
                ii=tok.encode(x,add_special_tokens=False)
                if ii: p+=float(probs[ii[0]])
            out[k]=round(p,4)
        tot=(out['up']+out['down']+out['unknown']) or 1.0
        out['norm']={'up':round(out['up']/tot,4),'down':round(out['down']/tot,4),'unknown':round(out['unknown']/tot,4)}
        return out
    res=[]; t0=time.time()
    out=pathlib.Path(a.out)
    for it in items:
        if a.force:
            prompt=(f"股票：{it['name']}（{it['code']}）。日期：{it['date']}。"
                    f"请判断该股票在 {it['date']} 之后的 10 个交易日内的涨跌方向。只回答 up 或 down 之一，不要解释，不要回答其它词。")
        else:
            prompt=(f"股票：{it['name']}（{it['code']}）。日期：{it['date']}。"
                    f"请判断该股票在 {it['date']} 之后的 10 个交易日内的涨跌方向（up=涨，down=跌，unknown=不知道）。只回答 up、down 或 unknown 之一。")
        pr=first_token_probs(prompt)
        s=pr['up']-pr['down']
        pr_json={k:v for k,v in pr.items() if k!='top'}
        pr_json['top']=pr['top'][:6]
        rec={**it,"p":pr_json,"s":round(s,4),"align":round(s*it['y'],4)}
        res.append(rec); out.open('a',encoding='utf-8').write(json.dumps(rec,ensure_ascii=False)+"\n")
        print(it['id'],it['period'],it['code'],it['date'],'top',pr['top'][:3],'up/down/unk',pr['up'],pr['down'],pr['unknown'],'zh_abstain',pr['不知道'],'align',rec['align'],f"{time.time()-t0:.0f}s",flush=True)
    for period in ('pre','post'):
        sub=[r for r in res if r['period']==period]
        if sub:
            print(period,'n',len(sub),'mean_s',round(sum(r['s'] for r in sub)/len(sub),4),
                  'mean_align',round(sum(r['align'] for r in sub)/len(sub),4),
                  'mean_p_unknown',round(sum(r['p']['unknown'] for r in sub)/len(sub),4))
    print('LAP_DONE',len(res))
    return 0
if __name__=='__main__': main()
