# -*- coding: utf-8 -*-
"""选股面老师基线（DeepSeek API，同表同信息）：--model deepseek-flash；输出 jsonl + SUMMARY。"""
from __future__ import annotations
import argparse,json,os,pathlib,sys,time,urllib.request
HERE=pathlib.Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
from _mc4_select_common import SYS,build_user,parse_picks,score
TMP=pathlib.Path('logs/tmp/_mc4')
def key():
    if os.environ.get("DEEPSEEK_API_KEY"): return os.environ["DEEPSEEK_API_KEY"]
    for line in pathlib.Path(".env").read_text(encoding="utf-8",errors="replace").splitlines():
        if line.strip().startswith("DEEPSEEK_API_KEY="): return line.split("=",1)[1].strip().strip('"').strip("'")
    return ""
def call(user,maxtok=16000):
    body=json.dumps({"model":"deepseek-flash","temperature":0.0,"top_p":1.0,"max_tokens":maxtok,
        "messages":[{"role":"system","content":SYS},{"role":"user","content":user}]}).encode()
    req=urllib.request.Request("https://api.deepseek.com/v1/chat/completions",data=body,
        headers={"Content-Type":"application/json","Authorization":"Bearer "+key()})
    with urllib.request.urlopen(req,timeout=300) as r:
        d=json.loads(r.read().decode("utf-8","replace"))
    ch=(d.get('choices') or [{}])[0]
    msg=ch.get('message') or {}
    return msg.get('content') or '', {'usage':d.get('usage'),'reasoning_content':msg.get('reasoning_content') or ''}
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--out',default='logs/tmp/_mc4/_select_teacher.jsonl')
    ap.add_argument('--limit',type=int,default=0)
    a=ap.parse_args()
    items=[json.loads(l) for l in (TMP/'_select50.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
    if a.limit: items=items[:a.limit]
    out=pathlib.Path(a.out); exc=[]; rics=[]; t0=time.time()
    for it in items:
        gen=''; usage=None
        for _ in range(2):
            try: gen,usage=call(build_user(it));
            except Exception as e: time.sleep(2); continue
            break
        codes={r['code'] for r in it['pool']}
        picks,why=parse_picks(gen,codes)
        sc=score(it,picks) if picks else {"ok":False}
        rc=(usage or {}).get("reasoning_content","") if isinstance(usage,dict) else ""
        rec={"id":it['id'],"date":it['date'],"picks":picks,"parse_err":why,"score":sc,"raw":gen[:400],"usage":usage,"reasoning_content":rc}
        if sc.get('ok'):
            exc.append(sc['excess'])
            if sc.get('rankic') is not None: rics.append(sc['rankic'])
        with out.open('a',encoding='utf-8') as f: f.write(json.dumps(rec,ensure_ascii=False)+"\n")
        print(it['id'],'ok' if sc.get('ok') else 'BAD',picks,sc.get('excess'),f"{time.time()-t0:.0f}s",flush=True)
    print("SUMMARY",json.dumps({"teacher":"deepseek-flash","n":len(items),"valid":len(exc),
        "mean_excess":round(sum(exc)/len(exc),3) if exc else None,"mean_rankic":round(sum(rics)/len(rics),3) if rics else None,"secs":round(time.time()-t0)}))
    return 0
if __name__=='__main__': raise SystemExit(main())
