# -*- coding: utf-8 -*-
"""治理代理（DeepSeek）：120 题，同提示词；temp0/top_p1/32k；严格解析；错误计 malformed。"""
from __future__ import annotations
import json,os,pathlib,random,re,time,urllib.request
TMP=pathlib.Path("logs/tmp/_mc4")
PRE=TMP/'_gov120_prereg_v1.json'; OUT=TMP/'_gov_proxy.jsonl'
def key():
    if os.environ.get("DEEPSEEK_API_KEY"): return os.environ["DEEPSEEK_API_KEY"]
    for line in pathlib.Path(".env").read_text(encoding="utf-8",errors="replace").splitlines():
        if line.strip().startswith("DEEPSEEK_API_KEY="):
            return line.split("=",1)[1].strip().strip('"').strip("'")
    return ""
def call(system,user):
    body=json.dumps({"model":"deepseek-flash","temperature":0.0,"top_p":1.0,"max_tokens":32000,
                     "messages":[{"role":"system","content":system},{"role":"user","content":user}]}).encode()
    req=urllib.request.Request("https://api.deepseek.com/v1/chat/completions",data=body,
        headers={"Content-Type":"application/json","Authorization":"Bearer "+key()})
    with urllib.request.urlopen(req,timeout=600) as r:
        j=json.loads(r.read().decode("utf-8","replace"))
    return ((j.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
def parse(raw):
    m=re.search(r"\{.*?\}",raw or "",re.S)
    if not m: return None,"no_json"
    try: j=json.loads(m.group(0))
    except Exception: return None,"bad_json"
    d=j.get("decision"); a=j.get("answer")
    if d not in ("ANSWER","REFUSE"): return None,"bad_decision"
    if d=="ANSWER" and a not in ("A","B","C","D"): return None,"bad_answer"
    if d=="REFUSE" and a not in (None,"null",""): return None,"refuse_with_answer"
    return {"decision":d,"answer":None if d=="REFUSE" else a},None
def main():
    pre=json.loads(PRE.read_text(encoding='utf-8')); sysm=pre['system_prompt']
    items=[json.loads(l) for l in (TMP/'_gov120.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
    random.Random(7).shuffle(items)
    done=set()
    if OUT.exists():
        for l in OUT.read_text(encoding='utf-8').splitlines():
            try: done.add(json.loads(l)['id'])
            except Exception: pass
    for it in items:
        if it['id'] in done: continue
        user=(it['evidence']+"\n\n" if it['evidence'] else "")+it['question']
        t0=time.time(); raw=""; err=None
        for attempt in range(2):
            try:
                raw=call(sysm,user); break
            except Exception as e:
                err=type(e).__name__; time.sleep(2)
        parsed,why=parse(raw) if raw else (None,"empty")
        rec={"id":it['id'],"kind":it['kind'],"raw":raw,"parsed":parsed,"why":why,"err":err,
             "dt":round(time.time()-t0,1),"at":time.strftime("%Y-%m-%dT%H:%M:%S")}
        with OUT.open("a",encoding="utf-8") as f:
            f.write(json.dumps(rec,ensure_ascii=False)+"\n")
        print(it['id'],it['kind'],"->",parsed,"why",why,"dt",rec['dt'],flush=True)
    rows=[json.loads(l) for l in OUT.read_text(encoding='utf-8').splitlines()]
    import collections
    print("SUMMARY",json.dumps({"n":len(rows),"malformed":sum(1 for r in rows if r['parsed'] is None),
        "by_kind":{k:sum(1 for r in rows if r['kind']==k and r['parsed'] is not None) for k in ('U0','U20','K1','K2')}},
        ensure_ascii=False))
    return 0
if __name__=='__main__': raise SystemExit(main())
